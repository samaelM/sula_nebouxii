from __future__ import annotations

import base64
import json
from dataclasses import dataclass

from openai import OpenAI

from .config import BotConfig
from .plan import Plan
from .tools import READ_TOOLS, dispatch_read_tool
from .vault import Vault

SYSTEM_PROMPT = """You are an assistant operating on an Obsidian vault through tools.
You may explore the vault with `list_tree` and `read_file` only.
When you have enough information, respond with ONLY a JSON object, no markdown fences:
{
  "reply": "text to send back to the user in Discord chat",
  "actions": [
    {"type": "write", "path": "Folder/Note.md", "content": "full file content"},
    {"type": "delete", "path": "Folder/Note.md"}
  ]
}
Rules:
- "actions" may be empty; use "write" only when the user asked for a file to be created/updated.
- Paths are vault-relative. Never reference files outside the vault.
- Keep "reply" concise and suitable for Discord. Use Markdown the user asked for a summary or note.
- If the user's request cannot be fulfilled, explain in "reply" and use no actions."""


@dataclass(frozen=True)
class Attachment:
    filename: str
    text: str | None = None
    image_data: bytes | None = None
    media_type: str = "image/png"


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned[:4].lower() == "json":
            cleaned = cleaned[4:]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


class LLMClient:
    def __init__(self, config: BotConfig):
        self.config = config
        self._client: OpenAI | None = None

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            if not self.config.llm_api_key:
                raise RuntimeError("LLM_API_KEY is not set")
            self._client = OpenAI(
                api_key=self.config.llm_api_key, base_url=self.config.llm_base_url
            )
        return self._client

    def _user_content(self, prompt: str, attachments: list[Attachment]) -> list[dict]:
        parts: list[dict] = [{"type": "text", "text": prompt}]
        for attachment in attachments:
            if attachment.image_data:
                parts.append(
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{attachment.media_type};base64,"
                            f"{base64.b64encode(attachment.image_data).decode()}"
                        },
                    }
                )
            elif attachment.text:
                parts.append(
                    {
                        "type": "text",
                        "text": f"--- attached file: {attachment.filename} ---\n{attachment.text}",
                    }
                )
        return parts

    def run(
        self,
        vault: Vault,
        prompt: str,
        attachments: list[Attachment] | None = None,
    ) -> Plan:
        attachments = attachments or []
        messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
        user_content = (
            self._user_content(prompt, attachments)
            if any(a.image_data for a in attachments)
            else prompt
            + "".join(
                f"\n\n--- attached file: {a.filename} ---\n{a.text}"
                for a in attachments
                if a.text
            )
        )
        messages.append({"role": "user", "content": user_content})

        for _ in range(self.config.llm_max_tool_rounds):
            response = self.client.chat.completions.create(
                model=self.config.llm_model,
                messages=messages,
                tools=READ_TOOLS,
            )
            choice = response.choices[0]
            message = choice.message
            if message.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": message.content or "",
                        "tool_calls": [
                            {
                                "id": call.id,
                                "type": "function",
                                "function": {
                                    "name": call.function.name,
                                    "arguments": call.function.arguments,
                                },
                            }
                            for call in message.tool_calls
                        ],
                    }
                )
                for call in message.tool_calls:
                    try:
                        arguments = json.loads(call.function.arguments or "{}")
                        result = dispatch_read_tool(
                            call.function.name, arguments, vault, self.config.tree_max_entries
                        )
                    except Exception as error:
                        result = json.dumps({"error": str(error)})
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "content": result[: self.config.max_file_bytes],
                        }
                    )
                continue
            if choice.finish_reason == "length":
                return Plan(reply="The response was too long; try a narrower request.", actions=())
            return Plan.parse(_extract_json(message.content or "{}"))

        return Plan(
            reply="I could not finish exploring the vault within the tool-call limit.",
            actions=(),
        )
