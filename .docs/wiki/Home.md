# FormRef

FormRef combines an infinite image-reference board with notes, links, relationship lines, columns, tasks and nested-board cards in the Form family visual system. Its board engine is Rust, its local service is Python/FastAPI and its frontend is vanilla TypeScript/Vite. It runs in a browser, as a Tauri desktop app, and as an Android app that is still in testing; an Agent panel, a terminal dock and an MCP server let agents arrange the board through the same engine.

**Current version:** v0.51.2 · **Stack:** Rust (board engine), Python and FastAPI (service, MCP), TypeScript and Vite (window), Tauri 2 (desktop shell), Kotlin with Chaquopy (Android shell) · **Platforms:** macOS, Windows, Linux, web (browser), Android (in testing)

## Status at a glance

| Area | State |
| --- | --- |
| Boards, cards, pictures, study aids, export | Stable, released |
| Desktop apps for macOS (Apple silicon and Intel), Windows x64 and Linux x64 | Stable, built and released by formcompiler; no arm64 build for Windows or Linux |
| Agent panel, terminal dock, MCP over stdio and HTTP | Stable, released; outside agents are off until the person allows them |
| Model providers in the Agent panel | Working, since v0.49.0 |
| Vector tools | Working, off by default (Preferences > Vector tools) |
| Browser clipper | Working; loads unpacked only, no signed or store build, no Safari build |
| Google Drive and Dropbox | Working with your own app credentials; opt-in |
| Android (Android 14 or later, arm64) | **In testing.** Built by formcompiler's experimental job for each release and in the download index. Use v0.51.0 or later: earlier versions did not open their window. Two fingers move and zoom the board. It was checked on a computer that imitates Android, not on a physical device. PDF export and Click to select are not available there |
| Update checks in the desktop app | **Not built** (no updater is configured) |
| Real-time collaboration, protected sharing, PureRef `.pur` files | **Not built** |

## Where to go

| Page | What it covers |
| --- | --- |
| [[User-Manual]] | The user manual: every menu and panel, and common tasks step by step |
| [[Getting-Started]] | Install, run, every command, the download and the APK |
| [[Architecture]] | The engine, the service, the window, the shells, and how a command flows |
| [[Canvas]] | Board behavior, image geometry, Remove Background, the optional vector tools |
| [[Files]] | Saving, the portable format, exports, iStack and BeeRef, keywords and ratings in files |
| [[Shell]] | The window: command table, menus, Home, Preferences, tabs, keys |
| [[Agents-and-MCP]] | Transports, connecting each client, the dock, the rules |
| [[Agent]] | The in-app Agent panel and its runners |
| [[MCP]] | The MCP tools |
| [[Clipper]] | The browser clipper |
| [[Cloud]] | Google Drive and Dropbox |
| [[Languages]] | The interface languages and how to change a string |
| [[Engine-Contract]] | The board model, engine methods, commands and the shared HTTP and MCP contract |
| [[Android]] | The Android shell, the APK, what works and what does not |
| [[Development-Workflow]] | Conventions, CI, pull requests |
| [[Releases]] | formcompiler, the version sites, the CHANGELOG |
| [[Troubleshooting]] | Known failure modes and their fixes |

To help, report a problem or report a security issue, read `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` and `SECURITY.md` in the repository root. Third-party notices, and the credit and licence of every picture in the demo boards, are in `NOTICE.md`.

The measured scope is local reference-board work. The desktop app has always-on-top, always-on-bottom, opacity and click-through window modes, and BeeRef `.bee` boards open and export; PureRef's own project format and hosted Milanote-style collaboration are not implemented. Consult the repository parity matrix for the status of each researched behavior.

## Editing this wiki

The source of truth is `.docs/wiki/` in this repository. Edit pages there on a `docs/*` branch and merge them through a pull request. The `wiki` workflow (`.github/workflows/wiki.yml`) publishes the folder to the GitHub wiki on every push to `main` that touches `.docs/wiki/`, and can be run by hand. Direct edits in the GitHub wiki UI are overwritten at the next publish. The GitHub wiki must have one page created by hand once before the first publish; until then the workflow stops and says so. Branches and releases are in `.docs/BRANCHING.md`.

Formatting rules for every page: no emoji anywhere, no em dash (use the interpunct `·`, a comma, a colon or parentheses), versions written `v1.2.3` with dots, times in US Eastern.
