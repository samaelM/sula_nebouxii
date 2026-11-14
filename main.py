from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

from bot.config import load_config
from bot.llm import LLMClient
from bot.vault_service import VaultService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("obsidian-bot")


class ObsidianBot(commands.Bot):
    def __init__(self, config, vault_service, llm):
        intents = discord.Intents.default()
        intents.message_content = False
        super().__init__(command_prefix=commands.when_mentioned, intents=intents)
        self.config = config
        self.vault_service = vault_service
        self.llm = llm

    async def setup_hook(self):
        for module in ("bot.cogs.vault_commands", "bot.cogs.chat_commands"):
            await self.load_extension(module)
        synced = await self.tree.sync()
        log.info("synced %d application commands", len(synced))


async def main() -> None:
    load_dotenv()
    config_path = os.environ.get("CONFIG_PATH", "config.json")
    config = load_config(config_path)
    if not config.channels:
        log.warning("no channel->vault mappings in %s", Path(config_path).resolve())
    vault_service = VaultService(config)
    llm = LLMClient(config)
    bot = ObsidianBot(config, vault_service, llm)
    async with bot:
        await bot.start(config.discord_token)


if __name__ == "__main__":
    asyncio.run(main())
