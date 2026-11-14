from __future__ import annotations

from pathlib import Path, PurePosixPath


class UnsafePathError(ValueError):
    pass


def safe_path(vault_root: Path, relative: str) -> Path:
    """Resolve `relative` inside `vault_root`, refusing any escape from the vault."""
    root = vault_root.resolve()
    stripped = relative.strip().replace("\\", "/")
    if stripped.startswith(("/", "~")) or (len(stripped) > 1 and stripped[1] == ":"):
        raise UnsafePathError(f"absolute paths are not allowed: {relative!r}")
    clean = stripped.strip("/")
    if not clean:
        return root
    candidate = PurePosixPath(clean)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise UnsafePathError(f"path escapes the vault: {relative!r}")
    target = (root / candidate).resolve()
    if target != root and root not in target.parents:
        raise UnsafePathError(f"path escapes the vault: {relative!r}")
    return target


def display_path(vault_root: Path, target: Path) -> str:
    try:
        return target.resolve().relative_to(vault_root.resolve()).as_posix()
    except ValueError:
        return target.name
