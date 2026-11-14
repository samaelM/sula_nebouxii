from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .security import display_path, safe_path

IGNORED_DIRS = {".obsidian", ".trash", ".git", "__pycache__", ".DS_Store"}


@dataclass(frozen=True)
class VaultFile:
    path: str
    content: str


@dataclass(frozen=True)
class VaultTree:
    root: str
    entries: list[str]

    def render(self) -> str:
        return "\n".join(self.entries) or "(vault is empty)"


class Vault:
    """All filesystem access for one vault. Every path is jailed to the vault root."""

    def __init__(self, name: str, root: Path, max_file_bytes: int = 200_000):
        self.name = name
        self.root = root.resolve()
        self.max_file_bytes = max_file_bytes

    def _resolve(self, relative: str) -> Path:
        return safe_path(self.root, relative)

    def exists(self) -> bool:
        return self.root.is_dir()

    def tree(self, max_entries: int = 500) -> VaultTree:
        entries: list[str] = []

        def walk(directory: Path, prefix: str) -> None:
            if len(entries) >= max_entries:
                return
            children = sorted(directory.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
            for index, child in enumerate(children):
                if len(entries) >= max_entries:
                    entries.append(f"{prefix}… (truncated)")
                    return
                if child.name in IGNORED_DIRS:
                    continue
                last = index == len(children) - 1
                branch = "└─ " if last else "├─ "
                entries.append(f"{prefix}{branch}{child.name}")
                if child.is_dir():
                    walk(child, prefix + ("   " if last else "│  "))

        walk(self.root, "")
        return VaultTree(root=self.root.name, entries=entries)

    def read(self, relative: str) -> VaultFile:
        target = self._resolve(relative)
        if not target.is_file():
            raise FileNotFoundError(f"not a file: {display_path(self.root, target)}")
        if target.stat().st_size > self.max_file_bytes:
            raise ValueError(f"file too large: {display_path(self.root, target)}")
        return VaultFile(
            path=display_path(self.root, target),
            content=target.read_text(encoding="utf-8", errors="replace"),
        )

    def read_bytes(self, relative: str) -> tuple[str, bytes]:
        target = self._resolve(relative)
        if not target.is_file():
            raise FileNotFoundError(f"not a file: {display_path(self.root, target)}")
        return display_path(self.root, target), target.read_bytes()

    def write(self, relative: str, content: str) -> str:
        target = self._resolve(relative)
        suffix = target.suffix.lower()
        if suffix not in {".md", ".txt", ".canvas", ".json", ".csv"}:
            raise ValueError(f"unsupported file type for writes: {suffix or '(none)'}")
        if target.exists() and target.is_dir():
            raise IsADirectoryError(f"target is a directory: {display_path(self.root, target)}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return display_path(self.root, target)

    def delete(self, relative: str) -> str:
        target = self._resolve(relative)
        if not target.exists():
            raise FileNotFoundError(f"no such file: {display_path(self.root, target)}")
        if target.is_dir():
            raise IsADirectoryError("deleting directories is not allowed")
        target.unlink()
        return display_path(self.root, target)

    def exists_path(self, relative: str) -> bool:
        return self._resolve(relative).exists()
