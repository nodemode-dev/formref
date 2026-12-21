# Architecture

FormRef is a Rust board engine driven by a Python service, with a TypeScript window on top and shells for the desktop and Android. The window, the Agent panel, the MCP server and the command line all change a board through the same engine, so there is one authoritative copy of each board.

## Top-level folders

| Folder | What it holds |
| --- | --- |
| `native/` | The Rust board engine, `native/formref-core/` |
| `backend/` | The FastAPI service (`backend/app/`), its tests, requirements, and `backend/formref_android.py` |
| `frontend/` | The window: `frontend/src/app/` (commands, menus, gestures, features), `frontend/src/ui/` (panels, menus, icons), `frontend/src/lib/` (API, types, languages), `frontend/src/dock/`, and the window smoke tests in `frontend/tests/window/` |
| `src-tauri/` | The desktop shell and installers |
| `android/` | The Android shell ([[Android]]) |
| `clipper/` | The browser clipper extension ([[Clipper]]) |
| `setup/` | The Android build and the notices scripts |
| `agents/` | `agents/manifest.json`, the generated summary for agents |
| `.claude/skills/` | The `formref-harness` skill, mirrored to `.agents/skills/` |
| `docs/` | The README images |

## Layers

| Layer | Source | Responsibility |
| --- | --- | --- |
| Rust core | `native/formref-core/src/` | Board schema, geometry, commands, layout, history and JSON-lines protocol |
| Python service | `backend/app/` | Asset ingest, durable boards, import/export, HTTP, revision events and MCP tools |
| Browser frontend | `frontend/src/` | Mounted keyed views, pointer previews, selection/camera and command dispatch |
| Agent service | `backend/app/agent/` | Claude Code, Codex, Cursor and model provider turns with FormRef's MCP attached; see [Agent](Agent.md) |
| Android shell | `android/`, `setup/build_android`, `backend/formref_android.py` | The same engine and window inside an Android app, with the Rust engine as `libformref_core.so`; see `android/README.md` |
| Browser clipper | `clipper/` | Extension that saves images, text, links and pages through the token-gated `/api/clip` routes; see [Browser clipper](Clipper.md) |
| Project harness | `.claude/skills/formref-harness/` | Subsystem knowledge, constraints and failure recovery |

[Engine contract](Engine-Contract.md) is the detailed common model. A board has items, connections, viewport, background and revision. Items share validated geometry and extensible data. Images refer to registered original assets; notes/tasks/cards keep editable content. Connections refer to actual item IDs.

## How a command flows

1. A menu item, a key, the right-click menu or the palette names a command in `frontend/src/app/commands.ts`; the command sends one engine command to the service.
2. The service (`backend/app/`) passes it to the Rust engine process, which validates it, applies it, advances the board's revision and records history; the service persists the board atomically and sends a revision event to every open window.
3. An agent's MCP tool call (stdio or HTTP) goes through the same service and engine, after the outside-agents check; the Agent panel's runners call the same tools ([[Agents-and-MCP]]).
4. The desktop shell (`src-tauri/`) starts the frozen service, which starts the engine; on Android Chaquopy starts the service and the engine runs as `libformref_core.so`.

## The engine process

The native executable reads one UTF-8 JSON request per line and writes one corresponding JSON response per line; diagnostics go to stderr. Python maintains the engine process and routes shared operations to it. UI and MCP therefore mutate the same authoritative state rather than maintaining competing board copies.

Gestures preview in place while the pointer moves, then commit one engine command. Atomic batch commands validate a complete candidate before replacing live state. Failures preserve previous state; successful changes advance revision and can be read back or reversed through history. Service writes persist atomically.

The UI follows the Form family's theme set (the family's 26 and 13 more looks in the Preferences list in `frontend/index.html`; FORM-DARK and FormRef's tan accent `#c9a27a` for new users, text on the accent black or white by contrast), semantic surfaces and one stacking scale. Keyed item nodes and fixed chrome avoid destructive container renders; fonts and saved theme are established before app reveal.

Rust source is split into `model.rs`, `geometry.rs`, `commands.rs`, `session.rs`, `lib.rs` and `main.rs`. The backend's live store and MCP schemas are authoritative when implementation details change; update contract and documentation alongside public changes.

## Related

[[Engine-Contract]] · [[Shell]] · [[Agents-and-MCP]] · [[Android]] · [[Development-Workflow]]
