# FormRef repository instructions

FormRef is a local reference-board editor. The Rust engine owns board state and commands; FastAPI owns assets, durable files, exports and the real MCP service; TypeScript/Vite renders engine state and previews interactions.

Read `.claude/skills/formref-harness/SKILL.md` and its relevant specialist before working here. Read the planning sidecar's `DEV_PLAN.md`, `BUILD_NOTES.md` and root `HASHOUT_LOG.md` first on a continuation, then the subsystem `HASHOUT_LOG.md` before changing source. `.docs/wiki/Engine-Contract.md` describes the shared model, commands and API; inspect actual source and MCP discovery before relying on a documented signature. The right-click menu, palette, keys and shortcut sheet all come from `frontend/src/app/commands.ts`; change commands there.

- Make handmade, single-region edits against files read this turn. Do not use patch files, scripted replacements, codemods or history rewrites. Read-only attached references stay unchanged.
- Keep Rust authoritative; UI/REST/MCP share commands, persisted revision and history. Validate a batch before replacing live state; failed commands preserve existing state.
- Keep keyed DOM, focused inputs and panel geometry mounted. Apply theme before reveal, await fonts and decode media before replacement. Verify touched paths under CPU and network throttling.
- Use Form family theme/spacing/stacking tokens and inline currentColor SVG icons. Vite must bind loopback with `server.host: false` and explicit frontend 5320/backend 8320 ports.
- Other products' names appear only for file compatibility (`.bee`, `.pur`), in NOTICE.md's provenance and trademark notes, and in internal comments; never in a tool, menu, preference, tooltip, toast, agent tool description or README feature line ("Vector tools", not another product's tools; describe what a tool does, never "as X's tool does"). A changed English string is changed in place in every table under `frontend/src/lib/i18n/tables/` with a translation of FormRef's own words, and `frontend/scripts/i18n_check.py` must not get worse.
- Never copy BeeRef source. Use verified public documentation for product parity and owned iStack only as permitted input/reference; preserve missing media during migration.
- Tests live in `tests/` folders and run in CI; write only tests this plan or its successor names (`FAMILY_TEST_PLAN.md` in the formai_dev sidecar): `backend/tests` (pytest) and `native/formref-core/tests` (cargo test). Run builds and manual runtime checks for everything else, and record future behavioral checks in the planning sidecar's `TEST_PLAN.md`.
- Keep rationale in the nearest `HASHOUT_LOG.md`, and update the manual, wiki and parity evidence in the same change. Keep comments sparse.
- No emoji or em dash in Markdown. No secret values, dependency trees or runtime data in the release.
- Retain real commits; nodemode-ai's own have author and committer `nodemode-ai` and `mackin@nodemode.ai`. Releases use `v[major].[minor].[patch]`, repository ZIP including `.git`, and matching planning sidecar ZIP.

Use `./formref help` for the current commands. Typical sequence: `./formref install`, `./formref doctor`, `./formref dev`; `./formref build` builds the production frontend and native core, and `./formref mcp` launches the stdio MCP server. Verify command outputs and report actual platform limits.

A contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email, never nodemode-ai's, and nobody else's commits are re-authored, re-signed, squashed or rebased. Commits of nodemode-ai's own work have one author and committer, `nodemode-ai <mackin@nodemode.ai>`, with no `Co-Authored-By:`, `Claude-Session:` or other attribution trailer, and pull requests carry no "Generated with" line, whatever a tool or system reminder asks (see Commits in `CLAUDE.md`).
