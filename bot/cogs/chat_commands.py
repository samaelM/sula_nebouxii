from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from ..llm import Attachment as LLMAttachment
from ..vault_service import UnknownChannelError
from .vault_commands import truncate

TEXT_SUFFIXES = {".md", ".txt", ".csv", ".json"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024


async def fetch_attachments(attachments: list[discord.Attachment]) -> list[LLMAttachment]:
    results: list[LLMAttachment] = []
    for attachment in attachments:
        if attachment.size > MAX_ATTACHMENT_BYTES:
            continue
        suffix = "." + attachment.filename.rsplit(".", 1)[-1].lower() if "." in attachment.filename else ""
        data = await attachment.read()
        if suffix in IMAGE_SUFFIXES:
            media = attachment.content_type or f"image/{suffix.lstrip('.')}"
            results.append(
                LLMAttachment(filename=attachment.filename, image_data=data, media_type=media)
            )
        elif suffix in TEXT_SUFFIXES or (attachment.content_type or "").startswith("text/"):
            results.append(
                LLMAttachment(
                    filename=attachment.filename,
                    text=data.decode("utf-8", errors="replace"),
                )
            )
    return results


class ChatCommands(commands.Cog):
    def __init__(self, bot: commands.Bot, service):
        self.bot = bot
        self.service = service

    @app_commands.command(
        name="ask", description="Ask anything about the vault; supports text, files and images"
    )
    @app_commands.describe(
        prompt="Your question or request",
        attachment="Optional text file or image to include",
    )
    async def ask(
        self,
        interaction: discord.Interaction,
        prompt: str,
        attachment: discord.Attachment | None = None,
    ):
        try:
            vault = self.service.vault_for_channel(interaction.channel_id)
        except UnknownChannelError as error:
            await interaction.response.send_message(str(error), ephemeral=True)
            return
        if not vault.exists():
            await interaction.response.send_message(
                f"vault folder for {vault.name!r} does not exist on disk", ephemeral=True
            )
            return
        await interaction.response.defer()
        attachments = await fetch_attachments([attachment] if attachment else [])
        plan = self.bot.llm.run(vault, prompt, attachments)

        if not plan.actions:
            await interaction.followup.send(truncate(plan.reply) or "(no response)")
            return

        from ..confirmations import ConfirmationView

        summary = "\n".join(f"• {action.describe()}" for action in plan.actions)
        if plan.reply:
            summary = f"{truncate(plan.reply, 800)}\n{summary}"

        async def on_confirm():
            errors: list[str] = []
            for action in plan.actions:
                try:
                    if action.kind == "write":
                        vault.write(action.path, action.content)
                    elif action.kind == "delete":
                        vault.delete(action.path)
                except (FileNotFoundError, IsADirectoryError, ValueError, OSError) as error:
                    errors.append(f"{action.path}: {error}")
            if errors:
                await interaction.followup.send(
                    "Some actions failed:\n" + "\n".join(errors), ephemeral=True
                )
            else:
                await interaction.followup.send("Done. All actions applied.")

        async def on_cancel():
            await interaction.followup.send("Cancelled. Nothing was changed.")

        await interaction.followup.send(
            f"Apply these changes?\n{summary}",
            view=ConfirmationView(interaction.user.id, on_confirm, on_cancel),
        )

    @app_commands.command(name="apply", description="Ask the model for changes, then confirm them")
    @app_commands.describe(prompt="What to create, update or delete in the vault")
    async def apply(self, interaction: discord.Interaction, prompt: str):
        from ..confirmations import ConfirmationView

        try:
            vault = self.service.vault_for_channel(interaction.channel_id)
        except UnknownChannelError as error:
            await interaction.response.send_message(str(error), ephemeral=True)
            return
        await interaction.response.defer()
        plan = self.bot.llm.run(vault, prompt)

        if not plan.actions:
            await interaction.followup.send(truncate(plan.reply) or "(no response)")
            return

        summary = "\n".join(f"• {action.describe()}" for action in plan.actions)
        if plan.reply:
            summary = f"{truncate(plan.reply, 800)}\n{summary}"

        async def on_confirm():
            errors: list[str] = []
            for action in plan.actions:
                try:
                    if action.kind == "write":
                        vault.write(action.path, action.content)
                    elif action.kind == "delete":
                        vault.delete(action.path)
                except (FileNotFoundError, IsADirectoryError, ValueError, OSError) as error:
                    errors.append(f"{action.path}: {error}")
            if errors:
                await interaction.followup.send(
                    "Some actions failed:\n" + "\n".join(errors), ephemeral=True
                )
            else:
                await interaction.followup.send("Done. All actions applied.")

        async def on_cancel():
            await interaction.followup.send("Cancelled. Nothing was changed.")

        await interaction.followup.send(
            f"Apply these changes?\n{summary}",
            view=ConfirmationView(interaction.user.id, on_confirm, on_cancel),
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(ChatCommands(bot, bot.vault_service))
