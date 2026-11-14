from __future__ import annotations

import io

import discord
from discord import app_commands
from discord.ext import commands

from ..confirmations import ConfirmationView
from ..vault import Vault
from ..vault_service import UnknownChannelError, VaultService


def vault_for(interaction: discord.Interaction, service: VaultService) -> Vault:
    return service.vault_for_channel(interaction.channel_id)


def truncate(text: str, limit: int = 1900) -> str:
    return text if len(text) <= limit else text[: limit - 20] + "\n… (truncated)"


class VaultCommands(commands.Cog):
    def __init__(self, bot: commands.Bot, service: VaultService):
        self.bot = bot
        self.service = service

    async def _guard(self, interaction: discord.Interaction) -> Vault | None:
        try:
            vault = vault_for(interaction, self.service)
        except UnknownChannelError as error:
            await interaction.response.send_message(str(error), ephemeral=True)
            return None
        if not vault.exists():
            await interaction.response.send_message(
                f"vault folder for {vault.name!r} does not exist on disk", ephemeral=True
            )
            return None
        return vault

    @app_commands.command(name="tree", description="Print the vault file tree")
    async def tree(self, interaction: discord.Interaction):
        vault = await self._guard(interaction)
        if vault is None:
            return
        rendered = vault.tree(max_entries=500).render()
        await interaction.response.send_message(
            f"```\n{truncate(rendered, 1900)}\n```", ephemeral=True
        )

    @app_commands.command(name="read", description="Print the content of a vault file")
    @app_commands.describe(path="Vault-relative path, e.g. Journal/2025-06-01.md")
    async def read(self, interaction: discord.Interaction, path: str):
        vault = await self._guard(interaction)
        if vault is None:
            return
        try:
            file = vault.read(path)
        except (FileNotFoundError, ValueError) as error:
            await interaction.response.send_message(str(error), ephemeral=True)
            return
        await interaction.response.send_message(
            f"**{file.path}**\n```markdown\n{truncate(file.content, 1800)}\n```"
        )

    @app_commands.command(name="delete", description="Delete a vault file (asks confirmation)")
    @app_commands.describe(path="Vault-relative path of the file to delete")
    async def delete(self, interaction: discord.Interaction, path: str):
        vault = await self._guard(interaction)
        if vault is None:
            return
        try:
            resolved = vault.read(path).path
        except (FileNotFoundError, ValueError) as error:
            await interaction.response.send_message(str(error), ephemeral=True)
            return

        async def on_confirm():
            try:
                deleted = vault.delete(path)
            except (FileNotFoundError, IsADirectoryError, ValueError) as error:
                await interaction.followup.send(str(error), ephemeral=True)
                return
            await interaction.followup.send(f"Deleted `{deleted}`.")

        async def on_cancel():
            await interaction.followup.send("Cancelled. Nothing was deleted.")

        await interaction.response.send_message(
            f"Delete `{resolved}`?", view=ConfirmationView(interaction.user.id, on_confirm, on_cancel)
        )

    @app_commands.command(name="write", description="Write a note from a prompt (asks confirmation)")
    @app_commands.describe(
        path="Vault-relative path to write (created if missing)",
        prompt="What the note should contain",
        attachment="Optional text file whose content is used as source material",
    )
    async def write(
        self,
        interaction: discord.Interaction,
        path: str,
        prompt: str,
        attachment: discord.Attachment | None = None,
    ):
        from ..llm import Attachment as LLMAttachment
        from .chat_commands import fetch_attachments

        vault = await self._guard(interaction)
        if vault is None:
            return
        await interaction.response.defer()
        attachments = await fetch_attachments([attachment] if attachment else [])
        plan = self.bot.llm.run(
            vault,
            f"Write/update the file `{path}` in the vault. {prompt} "
            "Return exactly one write action for this path and a brief reply.",
            attachments,
        )
        writes = [a for a in plan.actions if a.kind == "write"]
        if not writes:
            await interaction.followup.send(plan.reply or "No write was produced.")
            return
        action = writes[0]
        preview = truncate(action.content, 1500)

        async def on_confirm():
            try:
                written = vault.write(action.path, action.content)
            except (ValueError, OSError) as error:
                await interaction.followup.send(str(error), ephemeral=True)
                return
            await interaction.followup.send(f"Wrote `{written}`.")

        async def on_cancel():
            await interaction.followup.send("Cancelled. Nothing was written.")

        await interaction.followup.send(
            f"Write **{len(action.content)} chars** to `{action.path}`?\n"
            f"```markdown\n{preview}\n```",
            view=ConfirmationView(interaction.user.id, on_confirm, on_cancel),
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(VaultCommands(bot, bot.vault_service))
