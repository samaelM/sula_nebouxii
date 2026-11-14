from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class BotConfig:
    vaults: dict[str, str]
    channels: dict[str, str]
    tree_max_entries: int = 500
    max_file_bytes: int = 200_000
    llm_max_tool_rounds: int = 8
    discord_token: str = field(default_factory=lambda: os.environ.get("DISCORD_TOKEN", ""))
    llm_api_key: str = field(default_factory=lambda: os.environ.get("LLM_API_KEY", ""))
    llm_base_url: str = field(
        default_factory=lambda: os.environ.get("LLM_BASE_URL", "https://api.mistral.ai/v1")
    )
    llm_model: str = field(
        default_factory=lambda: os.environ.get("LLM_MODEL", "mistral-small-latest")
    )
    llm_vision_model: str = field(
        default_factory=lambda: os.environ.get("LLM_VISION_MODEL", "mistral-small-latest")
    )

    def vault_name_for_channel(self, channel_id: int) -> str | None:
        return self.channels.get(str(channel_id))

    def vault_path(self, name: str) -> Path | None:
        raw = self.vaults.get(name)
        return Path(raw).resolve() if raw else None


def load_config(path: str | os.PathLike[str] = "config.json") -> BotConfig:
    config_path = Path(path)
    raw: dict = {}
    if config_path.exists():
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    return BotConfig(
        vaults=raw.get("vaults", {}),
        channels=raw.get("channels", {}),
        tree_max_entries=int(raw.get("tree_max_entries", 500)),
        max_file_bytes=int(raw.get("max_file_bytes", 200_000)),
        llm_max_tool_rounds=int(raw.get("llm_max_tool_rounds", 8)),
    )
