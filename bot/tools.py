from __future__ import annotations

import json

from .vault import Vault

READ_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_tree",
            "description": "List the file tree of the vault.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the text content of a file in the vault.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Vault-relative path, e.g. 'Journal/2025-06-01.md'",
                    }
                },
                "required": ["path"],
            },
        },
    },
]


def dispatch_read_tool(name: str, arguments: dict, vault: Vault, tree_max_entries: int) -> str:
    if name == "list_tree":
        return vault.tree(max_entries=tree_max_entries).render()
    if name == "read_file":
        path = arguments.get("path", "")
        file = vault.read(path)
        return json.dumps({"path": file.path, "content": file.content})
    raise ValueError(f"unknown read tool: {name}")
