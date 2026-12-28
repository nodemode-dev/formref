# Releases

Use `./formref help` for current dispatcher commands, then install/doctor/build through that dispatcher. A release must build Rust, typecheck/bundle the frontend, import/run the backend and serve the production app. Run an actual stdio MCP discovery plus a reversible board edit/readback.

Confirm portable import/export, restart persistence and the user workflows touched by the release. UI verification includes cold reload under CPU and network throttling; explicitly state when a platform or hardware check was not run. Keep implementation evidence separate from researched competitor capability.

Versions use `v` followed by three dotted integers, such as `v0.1.0`. Frontend/backend/native version metadata, compile branch and deliverable names agree. nodemode-ai commits its own work, releases included, with author and committer `nodemode-ai` and `mackin@nodemode.ai`, retaining the existing history. A contributor, and any chat or agent working for one, commits under the contributor's own name and GitHub email, and nobody else's commits are re-authored, re-signed, squashed or rebased.

## The release flow

FormRef builds nothing for release in this repository; CI in `.github/workflows/ci.yml` runs the checks only. Since v0.38.0 the desktop shell bundles its own interface and starts its frozen engine, and `build_app` (macOS, Linux) and `build_app.bat` (Windows) freeze the engine and run `tauri build`, which is what formcompiler (`nodemode-dev/formcompiler`) runs.

1. **The work.** Work branches land on `main` through pull requests, each merged with a merge commit ([[Development-Workflow]], `.docs/BRANCHING.md`).
2. **The release commit.** The last commit of the series is `chore(release): X.Y.Z`. It changes every version site at once (below) and adds the release's section to `CHANGELOG.md`.
3. **The pull request.** The owner's `fpush` (or `formpr`) signs the commits, opens the pull request and merges it with a merge commit when CI passes. Never squash.
4. **The build.** The owner runs `formai-build`. It offers formref when the version on `main` is new and, once confirmed, creates or moves `compile_vX.Y.Z` to main's head and starts formcompiler's release. Nobody pushes a `compile_v*` branch by hand. formcompiler's watch also runs every hour.
5. **The gate and the builds.** formcompiler waits for `ci.yml` to pass on that exact commit and checks the branch name against the version in `src-tauri/tauri.conf.json`. It builds macOS (Apple silicon and Intel), Linux x64 (AppImage, deb, rpm) and Windows x64 (installer, MSI and zip), and the experimental Android extra (`setup/build_android "$FORMCOMPILER_VERSION"`, see [[Android]]); an experimental extra that fails does not block the release.
6. **Publish.** formcompiler drafts `formref-vX.Y.Z` on its release page; the owner reviews it and publishes it.

Signing identities (Apple, Windows, the Android release key `FORMAI_ANDROID_*`) live only in formcompiler. `src-tauri/tauri.conf.json` configures no updater, so the desktop app does not check for updates.

## Version sites

The v0.49.0 release commit (`git show --stat 8141350`) changed these, and every release changes the same set:

| File | What changes |
| --- | --- |
| `src-tauri/tauri.conf.json` | `version` (formcompiler and the Android build read it here) |
| `src-tauri/Cargo.toml`, `src-tauri/Cargo.lock` | The desktop shell crate |
| `native/formref-core/Cargo.toml`, `native/formref-core/Cargo.lock` | The board engine |
| `frontend/package.json`, `frontend/package-lock.json` | `version` |
| `frontend/index.html` | The version shown by the window |
| `backend/app/core/config.py` | The service's version |
| `clipper/manifest.json` | The browser clipper's version |
| `README.md` | The version badge and the `Status: Live - vX.Y.Z` badge |
| `CHANGELOG.md` | The release's section, newest first, with Added, Changed, Fixed and what is not available, written for the people who use the app |

## Release state

The download index (generated 2026-12-16 at 6:04 PM Eastern) lists v0.49.0 with macOS (arm64 and x86_64 DMGs), Linux x64 (AppImage, deb, rpm), Windows x64 (installer, MSI and zip) and an Android arm64 APK. The APK came from the experimental job and has not been checked on a physical device.

## Before the release commit

Dependency caches, runtime user data and secret values never go into the repository. The planning documents ship in the planning sidecar, not in this tree.

Pictures in the demo boards (`frontend/public/demos/`) carry the credit and terms their own source states. When a picture is added or replaced, its row in `NOTICE.md` and in `frontend/public/demos/CREDITS.md`, and the credit in its card's Text and URL fields on the board, change together.

Native OS window integration and hosted services must be checked on their actual platforms before parity can be claimed. This local release does not gain those capabilities merely from command names, schemas or repository scaffolding.

## Related

[[Development-Workflow]] · [[Android]] · [[Getting-Started]]
