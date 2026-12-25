# Agents and MCP

How agents reach FormRef: the MCP server and its two transports, how each client connects, the terminal dock, and the rules that keep the person in charge. `agents/manifest.json` is the generated summary: 47 MCP tools (13 that only read, 6 that wait for the person's Allow), two transports (stdio and HTTP), the `formref-harness` skill and the dock. The tool list itself is on [[MCP]]; the in-app Agent panel is on [[Agent]].

## Layout

| Path | What lives there |
| --- | --- |
| `backend/app/mcp_server.py` | The MCP server: the board tools, resources and the `organize_references` prompt |
| `backend/app/main.py` | Mounts the same server over streamable HTTP inside the service |
| `backend/app/agent/` | The Agent panel's runners (Claude Code, Codex, Cursor, model providers), the dock's agent programs, settings and consent |
| `backend/app/agent_manifest.py`, `backend/app/cli.py` | `./formref agents sync`, which writes `agents/manifest.json` and the command reference |
| `frontend/src/dock/` | The family's shared dock module (`CONTRACT.md`, `MANIFEST.json`) |
| `frontend/src/app/terminal.ts`, `frontend/src/ui/termux.ts` | FormRef's side of the dock, and the Termux tab on Android |
| `.mcp.json`, `.codex/config.toml`, `.cursor/mcp.json` | The repository's MCP registration |
| `.claude/skills/formref-harness/` | The skill, mirrored to `.agents/skills/` |

## Transports

| Transport | Address | Notes |
| --- | --- | --- |
| stdio | `./formref run mcp` (`mcp` is the same); in the installed app its engine, `formref-engine run mcp` | `--check` prints the name, version and tool count as one line of JSON and ends. Starts its own loopback service when none is running and stops it when the client goes. `FORMREF_API_URL` names the service, `FORMREF_PYTHON` the interpreter |
| HTTP | http://127.0.0.1:8320/mcp | Served by the running service (or the desktop app's own); loopback only |

Original files given to the tools by path must sit under `FORMREF_MCP_IMPORT_DIR` (default `~/.formref/imports`); base64 is accepted too.

## Connecting each client

| Client | How |
| --- | --- |
| Claude Code | `.mcp.json` in this repository; `./formref claude` starts it with FormRef's tools only |
| Codex | `.codex/config.toml` in this repository (the folder must be trusted in Codex) |
| Cursor | `.cursor/mcp.json` in this repository |
| Grok Build | Reads this repository's `.mcp.json` as Claude Code does; the dock's Grok Build tab gets a folder of its own with the entry |
| OpenCode | The dock's OpenCode tab gets a folder of its own with an opencode.json holding the entry, removed when the tab closes |
| Antigravity | Give it the same `formref` entry in `~/.gemini/config/mcp_config.json`, or in an mcp_config.json in a workspace's .agents folder; the dock's Antigravity tab sets this up for itself |

Outside this repository, register the absolute path of the `formref` launcher with the argument `mcp`, or the HTTP address. FormRef has no `agents install` command: each client is set up in its own settings.

## The dock

The terminal dock (Ctrl+J, Cmd+J on a Mac) opens at the bottom or on the right. Its tabs: Chat, Terminal, Claude Code, Codex, OpenCode, Grok Build, Cursor, Antigravity and Ollama, each program only when it is installed; a missing one has an Install button that runs its maker's install command in a terminal tab. An Ollama tab runs the model chosen for the Ollama provider. On Android the dock has a Termux tab instead, which starts Claude Code, Codex, OpenCode or Grok Build inside Termux ([[Android]]).

## The rules

1. Outside agents are refused with 403 `outside_agents_off` until the person allows them, in the prompt the window shows or with the "Allow outside agents" box in the Agent panel. FormRef's own `./formref open` and `./formref import` count as outside agents.
2. Only the FormRef window can change that choice; the saved choice is sealed, and a file edited outside FormRef goes back to Ask.
3. The Agent panel asks before an agent working in it removes items, deletes the board, or moves 10 or more items in one step. Agents in the terminal dock or started outside FormRef are not asked about.
4. After changing a tool, the skill or the dock, run `./formref agents sync`; `--check` fails while anything is out of date.

## Related

[[MCP]] · [[Agent]] · [[Architecture]]
