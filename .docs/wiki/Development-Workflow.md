# Development Workflow

How changes to FormRef are made, checked and merged. The branch model, tags and the release flow are in `.docs/BRANCHING.md` and [[Releases]]; `CONTRIBUTING.md` covers contributing from a fork; `CLAUDE.md` and `AGENTS.md` are the short rule sets for agents working here.

## Conventions

- **HASHOUT logs.** The reasons behind the code live in the living logs, anchored by file and symbol: `frontend/HASHOUT_LOG.md`, `backend/HASHOUT_LOG.md`, `native/HASHOUT_LOG.md`, `native/formref-core/HASHOUT_LOG.md`, `src-tauri/HASHOUT_LOG.md`, `android/HASHOUT_LOG.md` and `clipper/HASHOUT_LOG.md`. Read the affected log before changing a subsystem; a change whose reason is not obvious adds an entry.
- **No comments in code.** New code explains itself in the HASHOUT log, not inline; leave existing comments unless the edit touches them.
- **Surgical edits.** Change one region at a time, by hand, against the file as it is now. No codemods, scripted rewrites or patches applied wholesale.
- **One command table.** Every user action is a command in `frontend/src/app/commands.ts` and `frontend/src/app/commands/`; the menubar (`frontend/src/app/menus.ts`), the right-click menu, the palette, keys and the shortcut sheet all read it ([[Shell]]).
- **The engine contract.** Read [[Engine-Contract]] before changing a public schema, and update it in the same change.
- **Versions with dots.** `v0.49.0`, everywhere. The version sites are on [[Releases]].
- **Commits.** Conventional Commits with the version in the summary, no attribution trailer. nodemode-ai's own work is committed as `nodemode-ai <mackin@nodemode.ai>`; a contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email, and nobody else's commits are re-authored, re-signed, squashed or rebased. The last commit of a release series is `chore(release): X.Y.Z`.
- **Text.** No emoji anywhere and no em dash in markdown; CI checks tracked markdown.
- **Languages.** A new user-visible string goes into every language table in the same change; `./formref i18n check` reports coverage ([[Languages]]).
- **Agents.** After changing an MCP tool, the skill or the dock, run `./formref agents sync` ([[Agents-and-MCP]]).

## Pull requests

Branch from `main` (`feat/[topic]`, `fix/[topic]`, `docs/[topic]`, `chore/[topic]`), keep the branch short-lived, and open a pull request into `main`. Pull requests merge with a merge commit through the owner's `fpush` or `formpr`, never squashed. Packaging and releases belong to formcompiler.

## What CI checks

`.github/workflows/ci.yml` runs on pushes to `main` and `compile_v*` branches, on every pull request, and by hand. Runs on `main` and `compile_v*` are never cancelled, because formcompiler releases a commit only when CI passed on that exact commit.

| Job | What it runs |
| --- | --- |
| `frontend` | `npm ci`, `npm audit`, `npm run build` |
| `backend` | Installs the service, byte-compiles it, boots it and probes it |
| `test` | `cargo test --locked` and `cargo build --release --locked` for the board engine, the service's pytest suites (family layers, MCP, the terminal socket, boards, iStack and the clipper), `setup/notices.py --check`, and `setup/no_telemetry.py`, which fails when a telemetry package would ship or ONNX Runtime is loaded with its reports on |
| `android-start` | `setup/android_start_check` on Python 3.13 with only Android's packages: the engine starts as it would inside the app, then again after a kill |
| `window` | Builds the board engine and the window, then the window smoke test in `frontend/tests/window` with Playwright |
| `scripts` | Shell syntax of every script, and no em dash or emoji in tracked markdown |

`.github/workflows/wiki.yml` publishes `.docs/wiki/` to the GitHub wiki after a push to `main` that touches it. No APK is built here: formcompiler does that.

## Related

[[Getting-Started]] · [[Releases]] · [[Troubleshooting]]
