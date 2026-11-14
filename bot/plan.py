from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    kind: str
    path: str
    content: str = ""

    def describe(self) -> str:
        if self.kind == "write":
            return f"**write** `{self.path}` ({len(self.content)} chars)"
        if self.kind == "delete":
            return f"**delete** `{self.path}`"
        return f"**{self.kind}** `{self.path}`"


@dataclass(frozen=True)
class Plan:
    reply: str
    actions: tuple[Action, ...]

    @classmethod
    def parse(cls, raw: dict) -> "Plan":
        reply = str(raw.get("reply", "")).strip()
        raw_actions = raw.get("actions", []) or []
        actions: list[Action] = []
        for item in raw_actions:
            kind = str(item.get("type", "")).lower()
            path = str(item.get("path", "")).strip()
            content = str(item.get("content", ""))
            if kind not in {"write", "delete"} or not path:
                continue
            actions.append(Action(kind=kind, path=path, content=content))
        return cls(reply=reply, actions=tuple(actions))
