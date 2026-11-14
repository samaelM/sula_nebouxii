from __future__ import annotations

from .config import BotConfig
from .vault import Vault


class UnknownChannelError(LookupError):
    pass


class VaultService:
    """Resolves a Discord channel to one of the explicitly configured vaults."""

    def __init__(self, config: BotConfig):
        self._config = config
        self._cache: dict[str, Vault] = {}

    def vault_for_channel(self, channel_id: int) -> Vault:
        name = self._config.vault_name_for_channel(channel_id)
        if name is None:
            raise UnknownChannelError(
                "this channel is not linked to a vault; add it to `channels` in config.json"
            )
        root = self._config.vault_path(name)
        if root is None:
            raise UnknownChannelError(f"vault {name!r} is not defined in `vaults` in config.json")
        return self._get(name, root)

    def _get(self, name: str, root) -> Vault:
        if name not in self._cache:
            self._cache[name] = Vault(
                name=name, root=root, max_file_bytes=self._config.max_file_bytes
            )
        return self._cache[name]
