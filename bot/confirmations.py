from __future__ import annotations

import discord


class ConfirmationView(discord.ui.View):
    def __init__(self, author_id: int, on_confirm, on_cancel, timeout: float = 120.0):
        super().__init__(timeout=timeout)
        self.author_id = author_id
        self._on_confirm = on_confirm
        self._on_cancel = on_cancel
        self.result: bool | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "Only the person who invoked the command can confirm this.", ephemeral=True
            )
            return False
        return True

    async def _finish(self, interaction: discord.Interaction, confirmed: bool) -> None:
        self.result = confirmed
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(view=self)
        self.stop()
        if confirmed:
            await self._on_confirm()
        else:
            await self._on_cancel()

    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.green)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finish(interaction, True)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.red)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finish(interaction, False)

    async def on_timeout(self) -> None:
        if self.result is None:
            await self._on_cancel()
