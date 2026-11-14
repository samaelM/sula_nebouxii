# Obsidian Vault Discord Bot

A Discord bot backed by an LLM that reads and writes Obsidian vaults through slash commands.

## Features

- `/tree` — print the vault file tree
- `/read <path>` — print a file's content
- `/write <path> <prompt> [attachment]` — LLM drafts a note from a prompt (and optional source file), you confirm before anything is written
- `/delete <path>` — delete a file, with confirmation
- `/ask <prompt> [attachment]` — ask anything about the vault (e.g. "when did Diego go to Hawaii?"); accepts text files and images as input; if the model proposes vault changes, you confirm them with buttons
- `/apply <prompt>` — explicitly ask for vault changes, reviewed and confirmed before execution

## Safety model

- **Explicit vaults only** — the bot only touches vaults listed under `vaults` in `config.json`.
- **Per-channel mapping** — each Discord channel maps to exactly one vault (`channels`); unmapped channels get an error.
- **Path jail** — every path is resolved and verified to stay inside the vault root (`bot/security.py`); `..`, absolute paths, and traversal tricks are rejected.
- **Write restrictions** — writes only allow text note formats (`.md`, `.txt`, `.canvas`, `.json`, `.csv`); directory deletion is refused.
- **Confirmation first** — no write or delete happens without an explicit Confirm button click by the command invoker; cancels and timeouts change nothing.
- **Read-only LLM tools** — during exploration the model can only call `list_tree` and `read_file`; changes are returned as a plan that the bot executes only after user confirmation.

## Modularity

```
main.py                 entrypoint, wiring only
bot/
  config.py            config loading (dataclasses, no globals)
  security.py          pure path-jail logic
  vault.py             all vault filesystem access, jailed
  vault_service.py     channel -> vault resolution
  llm.py               OpenAI-compatible client, tool loop, plan output
  tools.py             read-only LLM tool schemas + dispatch
  plan.py              parsed LLM plan (reply + actions)
  confirmations.py     Discord confirmation view
  cogs/
    vault_commands.py   /tree /read /write /delete
    chat_commands.py    /ask /apply, attachment handling
```

Each module has a single responsibility and no cross-imports of side effects; the vault, vault service, and LLM client are injected into the cogs.

## Setup

1. Create a Discord application, add a bot, enable **no** privileged intents (slash commands only), and copy the token.
2. Get an OpenAI-compatible API key (default config targets the Mistral API).
3. ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   cp config.example.json config.json
   ```
4. Fill `.env` (`DISCORD_TOKEN`, `LLM_API_KEY`, optionally `LLM_BASE_URL`/`LLM_MODEL`).
5. Edit `config.json`:
   - `vaults`: name → absolute path of each Obsidian vault
   - `channels`: Discord channel ID → vault name
6. Invite the bot to your server with the `applications.commands` and `bot` scopes.
7. `python main.py`

Channel IDs: enable Developer Mode in Discord, right-click a channel → Copy Channel ID.

## Notes

- Attachments: images are passed to a vision-capable model; text/markdown/csv/json files are inlined into the prompt.
- The LLM never deletes or writes directly; it only proposes actions, which the bot gates behind confirmation.
