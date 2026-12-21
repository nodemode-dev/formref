# FormRef desktop context

## Org-navi-map

```text
src-tauri/
  Cargo.toml                         Pinned native shell dependencies
  Cargo.lock                         Resolved native dependency graph
  build.rs                           Application command ACL generation
  tauri.conf.json                    Bundled window, sidecars, installers and window security
  tauri.dev.conf.json                Dev merge: no sidecars for ./formref desktop
  entitlements.plist                 macOS hardened runtime exceptions for the onefile engine
  capabilities/main-window.json      Main webview permission boundary
  permissions/window-controls.toml   Explicit native command grants
  src/main.rs                        Engine sidecar, native window modes and launch sizing
  src/engine_start.rs                Start failures, their sentences, the engine's last lines and the wait limits
  src/win_job.rs                     Windows: the job object that ends the engine with the app
  src/win_say.rs                     Windows: the message box that shows a start failure
  src/system_wayland.rs              Linux AppImage: restart once with the system's Wayland libraries
  src/desktop_entry.rs               Linux AppImage: the applications menu entry and its switch
  src/ui_scale.rs                    Interface size: kept in the config folder, applied as page zoom
  src/window_store.rs                The window's own settings, kept in the config folder
  binaries/                          Frozen sidecars per host triple (built, not tracked)
  windows/hooks.nsh                  Windows installer: end the running sidecars before files change
```

## v0.50.0 · The window's settings survive a new address

- refers-to: `src/window_store.rs` (new); `src/main.rs` :: open_main; `build.rs`; `capabilities/main-window.json`; `permissions/window-controls.toml`
- kind: rationale

The engine picks a free port, and the web view keeps settings per address, so a new port lost the theme, the layout and the dock's tour mark. The family's `window_store.rs` keeps a copy in the app's config folder; an init script puts it back before the page's own script runs, once per window session, so a reload cannot undo a later choice. The page may call one new command, `window_store_set`.

## v0.48.1 · The shell's policy matches the engine's and keeps no hand-made hash

- refers-to: tauri.conf.json :: app.security.csp, app.security.devCsp; `../backend/app/core/page_policy.py` :: header

Neither policy here reaches the main window: it loads from the engine's loopback origin, and in `tauri dev` straight from Vite. The policy that reaches it is now the engine's `Content-Security-Policy` header (see `backend/HASHOUT_LOG.md`, v0.48.1), which hashes the served page's inline scripts as it serves them. `csp` governs only the bundled splash, and Tauri appends the hash of every inline script of a bundled HTML file itself (`inject_script_hashes` in tauri-codegen 2.8.0 `context.rs`), so both policies drop the two hand-kept hashes, one of which matched no script any more. Both now carry the engine's `frame-src` list instead of `'none'` so the two policies say the same thing; `devCsp` keeps Vite's socket. Not built here (no WebKitGTK development libraries), so the shell's own use of the policy is read from the Tauri sources, not run.

## v0.48.0 · clippy passes on the shell

- refers-to: src/main.rs :: the splash's failure text (`splash.eval`)
- kind: fix

`cargo clippy --locked -- -D warnings` stopped on `needless_borrows_for_generic_args`: `WebviewWindow::eval` takes any `Into<String>`, so the formatted script is handed over as it is instead of borrowed. Behaviour is unchanged. CI does not run clippy on the shell; it was found running it for this release.

## v0.48.0 · The interface size is the window's page zoom

- refers-to: src/ui_scale.rs :: saved, apply, ui_scale_get, ui_scale_set; src/main.rs :: main (invoke_handler, on_page_load); build.rs; permissions/window-controls.toml :: formref-ui-scale; capabilities/main-window.json; Cargo.toml :: serde_json; Cargo.lock
- kind: feature

`ui_scale.rs` is the family's module: the scale (50 to 200 percent) is kept in `ui-scale.json` in the app's config folder, `ui_scale_set` writes it and sets every web view's zoom, and `apply` runs from the builder's `on_page_load` (FormRef had no handler there to chain), so a reload or the main window opened after the splash gets the saved size before it paints. Page zoom keeps text sharp, and each monitor's own scaling still applies on top. The two commands have their own permission, and the capability also lists `core:webview:allow-set-webview-zoom`. The module reads its file with `serde_json`, already in the lock file through Tauri; the shell now names it directly at the locked 1.0.152, and Cargo.lock gained only that line.

## v0.48.0 · The AppImage in the applications menu

- refers-to: src/desktop_entry.rs :: Spec, sync, status, set_enabled; src/main.rs :: DESKTOP, desktop_entry_status, desktop_entry_set, NoDesktopEntry, main (setup); build.rs; permissions/window-controls.toml :: formref-desktop-entry; capabilities/main-window.json; tauri.conf.json :: bundle.icon; icons/32x32.png, icons/128x128.png, icons/128x128@2x.png
- kind: feature

An AppImage is one file with no installer, so it never appeared in the desktop's applications menu. `desktop_entry.rs` is the family's module: on Linux, in `setup` (after the Wayland restart in `main()` has happened), `sync` writes `~/.local/share/applications/ai.nodemode.formref.desktop` pointing at the AppImage (Name FormRef, the bundle's short description as Comment, `Graphics;2DGraphics;Viewer;`, StartupWMClass from the executable), copies the AppImage's hicolor icons beside it, and refreshes the menu database; it keeps the entry when nothing changed, rewrites it when the AppImage moved, and does nothing outside an AppImage (deb and rpm have their own entry) or after the person turned it off (a `desktop-entry-off` file in the config folder). `desktop_entry_status` and `desktop_entry_set(on)` are the window's two commands, allowed by their own permission; on Windows and macOS they answer `{outcome: "none", appimage: false, enabled: false, path: ""}` with a small serialised struct, since the shell has no `serde_json` dependency of its own.

`tauri.conf.json` listed one PNG, so the AppImage carried a single icon size and formcompiler's Linux menu check had none of the standard ones. The 32x32, 128x128 and 128x128@2x PNGs were made from `icons/icon.png` (512 px) with the repository's own `@tauri-apps/cli` (`tauri icon`, into a scratch folder; only those three files were kept) and are listed first.

## v0.48.0 · The AppImage on Wayland desktops

- refers-to: src/system_wayland.rs :: use_system_wayland; src/main.rs :: main
- kind: fix

The Linux AppImage carries libwayland from the machine it was built on, and on a newer desktop the system's Mesa EGL driver needs the newer copy, so WebKitGTK stopped at start with "Could not create default EGL display: EGL_BAD_PARAMETER". `system_wayland.rs` is the family's module from FormVis 2.10.1 (its own doc comments kept as in every family copy), with `FORMREF_BUNDLED_WAYLAND` as the opt-out and `formref:` in its message: inside an AppImage it starts the window once more with the system's Wayland libraries in `LD_PRELOAD` when they are there. `main()` calls it first on Linux, before anything else runs; FormRef has no command-line subcommand that must run before it. deb, rpm and Flatpak are not AppImages and are not affected. `cargo check --locked` passes on Linux; not run on a real Wayland desktop here.

## v0.48.0 · The Windows installer ends the running sidecars

- refers-to: windows/hooks.nsh :: NSIS_HOOK_PREINSTALL, NSIS_HOOK_PREUNINSTALL; tauri.conf.json :: bundle.windows.nsis.installerHooks
- kind: fix

Installing over a running FormRef, or uninstalling it, stopped with an error because `formref-engine.exe` and the board engine `formref-core.exe` it starts were still running and held their files. The NSIS hooks run `taskkill /F /T /IM` for both executables (the names of `bundle.externalBin` on Windows) before files are replaced or removed, ignore the result (nothing running is fine), and wait 800 ms for the handles to close, as formpdf's do. Not run in a real installer here.

## After v0.46.0 · The shell's comments, moved here

- refers-to: src/main.rs :: ENGINE_PORT, Engine, sidecar, stop_engine, open_outside, open_main, CLICK_THROUGH, ON_BOTTOM, toggle_visible, announce, TrayChecks, window_configure, window_layout, window_place, main
- kind: rationale
- logged: v0.46.1 · 2026-11-20

The family keeps no comments in code; `main.rs` carried 28 lines of them. They are removed and what they said is kept here, name by name. No code token changed: the file with the comment lines taken out of the 0.46.0 copy is identical to the new one.

- `ENGINE_PORT`: the port the dev service, the command line and outside MCP clients use; the app takes it when it is free.
- `Engine`: the bundled engine (FastAPI service), started by a packaged app and stopped when it exits.
- `sidecar`: Tauri installs each externalBin beside the app's own executable, without the target triple.
- `stop_engine`, the unix branch: the onefile engine is a launcher with the server as its child. Asked to stop, it stops the server and removes the folder it unpacked; a forced kill reaches only the launcher and leaves both behind.
- `open_outside`: a link the page opens in a new window (a link card, a Markdown link, a cloud sign-in) goes to the system browser. The web view opens no window of its own, so without this the link did nothing.
- `open_main`: builds the main window from its config entry (created by hand, `create: false`). A packaged app points it at the engine's own origin, which serves the window and the API together, so relative `/api` calls, event streams and terminal sockets work as they do from `./formref serve`. Dev keeps the configured URL, which Tauri resolves against `devUrl` (Vite, which proxies `/api` to 8320).
- `open_main`, the download handler (`cfg(not(windows))`): the macOS web view cancels every download unless a handler is set, so exports and Save Board did nothing there. With one, the file goes to the Downloads folder and the page is told when it has arrived.
- `CLICK_THROUGH`: click-through has no getter in Tauri, so the shell remembers it. While it is on, the window cannot be clicked at all, which is why a global shortcut (Ctrl or Cmd + Alt + K) can always turn it back off.
- `ON_BOTTOM`: always on bottom has no getter either. It keeps the board behind other windows, like a desktop backdrop.
- `toggle_visible`: summon or dismiss. A hidden, minimised or unfocused window comes to the front; a focused one hides.
- `announce`: tells the page the window changed from outside it (tray or shortcut), so its desktop checkboxes stay honest.
- `TrayChecks`: the tray's check marks, kept in step whichever way a mode changed (page, tray or shortcut).
- `window_configure`, before `always_on_top`: on top and on bottom exclude each other; turning one on turns the other off.
- `window_layout`: the window's outer position and inner size in logical pixels, the units a saved board layout uses.
- `window_place`: moves and sizes the window to a saved layout, kept on a connected monitor so a layout from a larger or since-unplugged screen never leaves the window out of reach.
- `main`, `summon`: brings FormRef to the front from any app, or hides it when it already has focus.
- `main`, `setup`: a packaged app starts its own engine and opens the window on it once it answers; a dev shell (`./formref desktop`) uses the service and Vite server the launcher started.
- `main`, the `toggle` registration: the escape hatch for click-through; if another app owns the keys the shell still runs.
- `main`, `build_tray`: a desktop without a tray (some Linux sessions) still runs; the summon shortcut remains.

## After v0.44.0 · The two shortcuts are made once per system

- refers-to: src/main.rs :: main (`toggle`, `summon`)
- kind: fix
- logged: v0.45.0 · 2026-11-20

The orchestrator's macOS type check of 0.44.0 passed with two warnings: unused variables `toggle` and `summon` in `main`. Each was made twice, Ctrl+Alt first and then, under `cfg(target_os = "macos")`, a Cmd+Alt one of the same name that hides it, so on macOS the first value was never read. Nothing that should happen on macOS was missing: the Cmd+Alt values are the ones the handler compares and `setup` registers, as before. The Ctrl+Alt lines now carry `cfg(not(target_os = "macos"))`, so each system makes exactly the value it uses; Windows and Linux compile the same lines as before. Checked by reading; the shell was not compiled here.

## v0.44.0 · The Windows shell side: the job, the failure text, the limits

- refers-to: src/engine_start.rs; src/win_job.rs; src/win_say.rs; src/main.rs :: start_engine, wait_for, engine_exit_code, stop_engine, fail, start, boot; Cargo.toml :: windows-sys; Cargo.lock :: formref-desktop
- kind: rationale
- logged: v0.44.0 · 2026-11-20

The family's Windows pattern (WINDOWS_APP_SPEC.md sections 2 and 3, FormTools as the worked example), shell side; the engine side came in 0.43.0. FormRef already started its engine with `std::process::Command`, so the FormTools way was taken and nothing moved to another mechanism. `win_job.rs` is FormTools's file unchanged: `hold(&child)` right after the spawn puts the engine in a kill-on-close job, `end()` before the existing stop. `engine_start.rs` is FormTools's file with the names changed (`FORMREF_SHELL_PID`, and `FORMREF_PARENT_PID`, which the shell still sets so an engine that reads only the old name keeps its watch), without `data_folder` and `engine_log`: the log the failure names is `engine.log` in the app's log folder, which this shell writes itself from the engine's output. The wait for the address is 90 seconds (D1; it was 120), the wait for the window key 10 as before; a wait that runs out says how long it waited and for what. Exit code 2 is the engine's "another copy holds the data folder".

The failure path: `fail` turns a stop with no code into the code `try_wait` gives within one second, reads the last 12 lines of `engine.log` (never the key line), and puts the sentence, those lines and the log's path in the splash, made larger and selectable. On Windows `win_say::error` then shows the same text in a message box and waits for OK. On macOS and Linux `hold_until_closed` gives the splash a title bar, lets it be resized and closed, and waits until the person closes it (it looks every 250 ms); before wave 8 it stayed 60 seconds and then went, with no way to close it sooner or keep it. Only after that the engine is stopped and the app exits, so the last window never closes before the person has read why. FormTools uses tauri-plugin-dialog for this; FormRef has no dialog plugin, and `MessageBoxW` from `windows-sys` (one more feature, `Win32_UI_WindowsAndMessaging`, no new crate) is the only way without one.

`windows-sys` is 0.61.2, the version 13 packages in the lock already use; the one line in `formref-desktop`'s list was added by hand and a scratch `cargo update --workspace --offline` on the old lock gave the same file. A scratch crate type-checked the three files for `x86_64-pc-windows-msvc` with no error or warning and ran the four unit tests and two tests of `wait_for` cut from `main.rs` (a stopping engine gives its code, an answering one is ready). The shell itself was not built or run on any system.

## v0.40.0 · The engine hands the window its key

- refers-to: src/main.rs :: relay_engine_output, start_engine, boot, open_main

The shell starts the engine with `FORMREF_WINDOW_KEY_STDOUT=1` and a piped standard output instead of the log file. `relay_engine_output` runs on its own thread for as long as the engine runs: it reads bytes up to each newline, so odd bytes cannot stop it and the pipe never fills, sends the one `formref-window-key: ` line to a channel (never to the log) and writes every other line to `engine.log`. `boot` waits for the engine's port as before, then waits at most 10 seconds for the key on the channel and shows the splash message if it never comes. `open_main` adds one `initialization_script` that sets `window.__FORMREF_WINDOW_KEY` only when `location.origin` is the engine's own `http://127.0.0.1:<port>`; the dev shell passes no key and the page asks the development bootstrap instead. The method is `WebviewWindowBuilder::initialization_script(self, impl Into<String>) -> Self` in tauri 2.12.

The comments that sat in `src/main.rs` beside this code are kept here instead. `KEY_LINE` is the line the engine prints, then its key, on its standard output before it starts serving, and only the shell reads that pipe. `relay_engine_output` reads the engine's standard output for as long as it runs so the pipe never fills; the key line goes to the channel and never to the log, every other line goes to the log. The key reaches the page only on the engine's own origin, as one global the page reads once and deletes. The 10 second wait for the key in `boot` was already the family value and is unchanged; when it runs out `boot` returns the same error as the other start failures, so no window that cannot write is opened. None of this can be compiled here (the system WebKit libraries are missing); `rustfmt --check` was the only check.3 (the pinned version, read from its source). This could not be compiled here.

## v0.39.0 · Downloads, outside links, a clean engine stop and the menu permission

- refers-to: src/main.rs :: open_main, open_outside, stop_engine; capabilities/main-window.json :: permissions; tauri.conf.json :: app.security.csp (unchanged)

Downloads. The page saves every export, Save Board, Save Image and attachment with a link that carries the `download` attribute. On macOS the web view cancels such a navigation unless the shell set a download handler (wry 0.57 `wkwebview/navigation.rs`: `shouldPerformDownload` with no handler answers Cancel), and Tauri sets one only when the window was built with `on_download`. So in the packaged macOS app those commands did nothing. `open_main` now sets a handler on macOS and Linux that lets every download start; the web view then writes the file to the Downloads folder under a name that does not overwrite, and the shell emits `formref://download` with the result so the page can say where the file went. Windows keeps WebView2's own download handling.

Outside links. `window.open` and `target="_blank"` (link cards, Markdown links, a picture's source link, cloud sign-in) ask the web view for a new window, and with no handler it opens none, so the links did nothing. `on_new_window` denies the window and hands http and https addresses to the system (`open`, `xdg-open`, `rundll32 url.dll,FileProtocolHandler`), with no new dependency.

Engine stop. The onefile engine is a launcher with the server as its child. `child.kill()` reached only the launcher: the server lived on until it noticed the shell was gone, and the folder the launcher unpacked stayed in the temp folder after every quit (formvis met the same and measured 5.3 GB of such folders). `stop_engine` asks first with `kill -TERM` on Unix, which the launcher passes on and then cleans up, waits up to 1.5 s, and only then forces. On Windows the forced stop remains, and the unpacked folder is left in `%TEMP%`.

Menu permission. The macOS menu bar is built by the page through `window.__TAURI__.menu`, so the capability gained `core:default`, which holds the core menu permissions. No Rust command was added.

The CSP hash. `app.security.csp` allows one inline script by hash. That hash is the head script of `index.html` at 0.1.0, when the shell loaded the page from the bundle. Since 0.38.0 the main window is `WebviewUrl::External` at the engine's `http://127.0.0.1` origin, which sends no CSP header, so this CSP governs only the bundled splash, whose inline script Tauri hashes itself at build time. The stale hash is inert and the page's new inline scripts need none; it was left in place.

Signed without notarization. `bundle.macOS` keeps `hardenedRuntime` and `entitlements.plist` (library validation off, unsigned executable memory allowed). Tauri's bundler passes the entitlements file to every sign target and signs each `externalBin` in `Contents/MacOS` as an executable with the hardened runtime (read in the bundler's `macos/sign.rs` and `app.rs`), so the onefile engine may load the libraries PyInstaller signed ad hoc. What no build setting changes: Gatekeeper refuses the first open of a downloaded app that is not notarized until the person chooses Open Anyway.

Verified: `cargo check` for Linux and for `aarch64-apple-darwin` passes. Not verified: the shell was never built or run here, on any system; every behaviour above is read from the sources.

## v0.38.1 · formref-core links the C runtime statically on Windows

`../build_app.bat` builds `formref-core.exe`, the Rust core sidecar, with plain `cargo build`, and Rust's MSVC target links the Visual C++ runtime (`vcruntime140.dll`) dynamically by default, so on a Windows PC without the Visual C++ Redistributable the core would not start. The script now adds `-C target-feature=+crt-static` to `RUSTFLAGS` for that one build and restores the previous value right after it, so `tauri build` later in the same script keeps tauri-build's own static vcruntime linking and the two methods never meet in one link. Not run on Windows here; `dumpbin /dependents formref-core.exe` on a build should no longer list VCRUNTIME140.dll.

## v0.38.1 · The Linux packages pull in the media plugins

`tauri.conf.json` `bundle.linux` now follows formdeck. Video items on the board (`frontend/src/app/video.ts`) play in WebKitGTK, which decodes with GStreamer, so the deb recommends `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good` and `gstreamer1.0-libav`, the rpm recommends `gstreamer1-plugins-base` and `gstreamer1-plugins-good`, and the AppImage bundles the media framework (`appimage.bundleMediaFramework`); formcompiler installs the base and good sets on the Linux runner so the AppImage step finds them. apt and dnf install recommends by default; `dpkg -i` and `--no-install-recommends` skip them. On Ubuntu 24.04 `libwebkit2gtk-4.1-0` already depends on base and good but only suggests `gstreamer1.0-libav` (the H.264 and AAC decoders), so the deb recommends it. The AppImage carries base and good only, since libav would copy the runner's own FFmpeg into the app. Checked: the config parses and formcompiler's `registry.py check` passes; no Linux build was run here.

## v0.38.0 · An installable app with its own engine

- refers-to: tauri.conf.json :: build.frontendDist, app.windows[main].create, bundle; tauri.dev.conf.json (new); entitlements.plist (new); capabilities/main-window.json :: remote.urls; src/main.rs :: Engine, engine_port, sidecar, start_engine, wait_for, stop_engine, open_main, fail, boot, setup, run; Cargo.toml :: description

Until now the shell loaded `http://127.0.0.1:8320` as its frontendDist and bundling was off, so `tauri build` made no installer and the window needed `./formref serve` running beside it. Now `frontendDist` is the built window (`../frontend/dist`, built by `beforeBuildCommand`), `devUrl` stays `http://localhost:5320`, and the bundle is on for every target with two sidecars: `binaries/formref-engine` (the FastAPI service frozen by `backend/freeze_engine`) and `binaries/formref-core` (the Rust board engine the service drives, shipped as its own executable so Tauri signs it with the app on macOS instead of it being unpacked unsigned from the onefile). Icons are the existing `icon.png` (512 px, RGBA), `icon.icns` and `icon.ico`; no other PNG sizes were generated, Tauri accepts this set. LICENSE, NOTICE.md and the third-party licence texts ship as resources. macOS: minimum 12.0 as the family sets it, hardened runtime, and `entitlements.plist` with `disable-library-validation` and `allow-unsigned-executable-memory`, which a PyInstaller onefile needs to load the libraries it unpacks. No Windows signing here: formcompiler adds it.

Packaged start: the splash is built from the bundle as before. The main window is `create: false` in the config, so nothing loads the bundled index on its own (it calls `/api` relative to its origin and must come from the engine). `boot` runs off the main thread: `engine_port` takes 8320 when nothing answers there and it can be bound, otherwise a free loopback port; `start_engine` runs the sidecar with `FORMREF_PORT`, `FORMREF_API_URL`, `FORMREF_ENGINE_PATH` (the `formref-core` sidecar) and `FORMREF_PARENT_PID`, no console window on Windows, and its output in `engine.log` in the app's log folder; `wait_for` waits up to 120 s for the port to accept a connection (uvicorn binds only after the service's startup), failing early if the engine exits. Then `open_main` builds the main window from its config entry with the URL `http://127.0.0.1:<port>/`, the engine's own origin, which serves the window and the API together exactly as `./formref serve` does (the origin guard admits a page's own origin), sizes it to 90 percent of the primary monitor and hands it to `reveal::conceal`, so the reveal sequence is unchanged. If anything fails, `fail` writes the reason and the log path into the splash and the app quits after 15 s. `RunEvent::Exit` (window close, tray Quit) kills and reaps the engine; the engine also exits by itself when the shell's process is gone.

The main window's remote capability URL moved from `http://127.0.0.1:8320/*` to `http://127.0.0.1:*/*`, because the engine falls back to another port when 8320 is in use; the main window only ever navigates to the engine, and the commands still refuse every window but `main`.

Dev (`./formref desktop`, a debug build) does not start a sidecar: `open_main` keeps the configured URL, which Tauri resolves against `devUrl`, and the launcher still starts the service on 8320 (Vite proxies `/api` there). Tauri's build checks every externalBin exists, so the launcher passes `--config src-tauri/tauri.dev.conf.json`, which empties `bundle.externalBin`.

### ../build_app, ../build_app.bat, ../formref, ../formref.bat · the launchers that build and run the shell

- refers-to: ../build_app :: desktop step; ../build_app.bat (rewritten); ../formref :: desktop; ../formref.bat :: desktop
- kind: rationale
- logged: v0.38.0 · 2026-10-30

`build_app` runs `backend/freeze_engine` with the backend venv's Python between the window build and `tauri build`, so the sidecars exist when Tauri bundles; arguments after `--` still go to `tauri build` (formcompiler's `--config`). `build_app.bat` had taken no tauri arguments and chained steps with `&` inside parentheses; it now takes `--web`, `-h`, an optional `--`, and forwards every other argument to `tauri build`, falls back to `%FORMCOMPILER_CONFIG_ARG%` when given none (so a plain `call build_app.bat` from formcompiler still merges its config, and an explicit argument is never doubled), checks Python 3.12, creates the venv with that same Python (`py -3` in `oc_install.bat` could pick another), sets `FORMREF_PYTHON` to the venv only for the freeze, and stops with `exit /b 1` after each failed step, one step per line so no `%VAR%` is expanded inside a block that set it. `./formref desktop` and `formref.bat desktop` run `tauri dev --config` with `tauri.dev.conf.json` (an absolute path, so the CLI's working directory does not matter), and `./formref desktop build` is `./build_app --`, since a bare `tauri build` now needs the frozen sidecars.

Not compiled here: the sandbox has no Tauri crates offline, so `cargo check` was not run; `rustfmt --check` parsed `main.rs`. `WebviewWindowBuilder::from_config` with `create: false` is the pattern formportal's shell compiles with. No installer was built or launched on any OS.

## v0.7.3 · Window layouts

`window_layout` returns the outer position and inner size in logical pixels (the units saved in `board.settings.window`). `window_place` checks the values, then finds the connected monitor that contains a point just inside the saved top-left corner; on that monitor it shrinks the size to fit and pulls the window fully on screen, and when no monitor contains it (a screen since unplugged) it centres the window on the primary monitor at a size that fits. Both commands sit behind the `formref-window-layout` permission, granted to the main window only, and are added to the app manifest in `build.rs`.

## v0.7.2 · Tray icon and show or hide shortcut

`build_tray` adds a tray icon (the bundled `icons/icon.png`) whose left click calls `toggle_visible` and whose menu holds Show or Hide FormRef, Always on Top, Click-through and Quit. `toggle_visible` hides a window that is visible and focused, and otherwise unminimises, shows and focuses it; the same function answers the global shortcut Ctrl+Alt+F (Cmd+Option+F on macOS). The two check items are kept in managed state (`TrayChecks`) and `sync_tray` sets them from the real window state after any change from the page (`window_configure`), the tray or the click-through shortcut; tray changes also emit `formref://window-state` with the whole `WindowState`, which the page's Preferences checkboxes follow. If a desktop has no tray host, or another app owns the shortcut, the shell logs it and runs on. The menu labels are English: they are native and drawn before the page's language tables load.

Checked on Linux under Xvfb with webkit2gtk 4.1: `cargo check` and `cargo clippy` clean; with the window focused, Ctrl+Alt+F hid it and pressed again showed it. Xvfb has no tray host, so the tray menu itself was not exercised.

## v0.5.1 · Always on bottom

`window_configure` takes `always_on_bottom`. Tauri has no getter for it, so `ON_BOTTOM` remembers it like `CLICK_THROUGH`, and `window_state` reports it. On top and on bottom exclude each other in the shell itself (turning one on turns the other off), and the reply carries the whole state so Preferences shows both boxes truthfully. Compiled on Linux; not observed, because Xvfb has no window manager to stack windows.

## v0.4.8 · First compiled run, opacity and click-through

The shell was compiled for the first time (Rust 1.97, WebKitGTK 4.1 2.52 installed from Ubuntu) and run under Xvfb against the Vite dev server and the FastAPI service: the window appeared, the board loaded through the loopback service, and the UI rendered in WebKit. That exposed one WebKit-only defect: SVG icons created by script inside grid rows had no size and drew at 300 by 150 (Chromium clipped them), fixed with explicit sizes in `shell.css`.

New window modes: the window is now transparent (with `macOSPrivateApi` for macOS) and its page opacity is set from Preferences, so the board can sit see-through over other apps, as in PureRef. Click-through calls `set_ignore_cursor_events`; because a click-through window cannot be clicked, `tauri-plugin-global-shortcut` registers Ctrl+Alt+K (Cmd+Alt+K on macOS) from Rust to turn it back off, and the shell emits `formref://window` so the Preferences checkbox follows. Run under Xvfb: the window's X input shape was the full 1296 by 810 window, shrank to 1 by 1 after Ctrl+Alt+K, and returned to the full window after a second Ctrl+Alt+K. Not checked here: always-on-top and opacity need a window manager and compositor, which Xvfb does not have; macOS and Windows were not built.

## Contents

- [Cargo.toml](#cargotoml)
- [build.rs](#buildrs)
- [tauri.conf.json](#tauriconfjson)
- [capabilities/main-window.json](#capabilitiesmain-windowjson)
- [permissions/window-controls.toml](#permissionswindow-controlstoml)
- [src/main.rs](#srcmainrs)

## Cargo.toml

### Cargo.toml · dependencies

- refers-to: Cargo.toml :: dependencies
- kind: rationale
- logged: v0.1.0 · 2026-10-10

Tauri 2.12.3 and tauri-build 2.7.2 are exact pins with a declared Rust 1.90 minimum from their crate metadata. Serde 1.0.228 satisfies tauri-build's cargo_toml dependency; the initial 1.0.219 pin failed Cargo resolution and was corrected in one region. No shell, filesystem, dialog, updater or global-shortcut plugins enter the renderer surface. Cargo.lock records actual dependency resolution. The shell's own source uses Apache-2.0; dependency code is Apache-2.0 OR MIT.

## build.rs

### build.rs · main

- refers-to: build.rs :: main
- kind: rationale
- logged: v0.1.0 · 2026-10-10

AppManifest declares all three custom commands so application IPC access is governed by capability permissions rather than the unrestricted command default. Permission identifiers are explicitly authored in window-controls.toml.

## tauri.conf.json

### tauri.conf.json · build and bundle

- refers-to: tauri.conf.json :: build, bundle
- kind: rationale
- logged: v0.1.0 · 2026-10-10

This is a development desktop shell. The CLI owns the Vite beforeDevCommand. The repository launcher owns the backend process and cleanup. Release source loads the externally running loopback backend at port 8320, which serves the frontend and API on one origin. Bundle output is disabled; this is not a standalone installer and no backend binary is bundled.

### tauri.conf.json · security and window

- refers-to: tauri.conf.json :: app.security, app.windows
- kind: rationale
- logged: v0.1.0 · 2026-10-10

The window starts hidden with an opaque dark background, is sized and centered in setup, then shown. Browser drag/drop is enabled by disabling Tauri's native drag/drop interception. CSP permits local assets, data/blob media and inline style mutations; frame content, object content and form submissions are denied. Both policies whitelist only the exact 240-byte inline theme bootstrap with sha256-yBVVSQpNPuoZdx1EtiNlrAvz6wJCMF7+zoplR8Xa+Mg=. The source and built HTML have matching bootstrap bytes, and their hashes were checked against both policy script-src directives. Recompute this hash after changing the bootstrap; native CSP execution remains unverified. Development additionally permits Vite's loopback websocket. The three optional native controls use global Tauri IPC; there is no general shell or filesystem permission.

## capabilities/main-window.json

### capabilities/main-window.json · permissions

- refers-to: capabilities/main-window.json :: windows, remote, permissions
- kind: warning-context
- logged: v0.1.0 · 2026-10-10

Only the main window and exact development/production loopback URL ports receive the three command grants. An external website receives none. The commands only alter or inspect the calling main window. Changing the frontend or backend port requires this boundary to be updated deliberately.

## permissions/window-controls.toml

### permissions/window-controls.toml · permission entries

- refers-to: permissions/window-controls.toml :: permission entries
- kind: explainer
- logged: v0.1.0 · 2026-10-10

formref-window-configure grants window_configure. formref-window-state grants window_state. formref-window-start-drag grants window_start_drag. No core default permission set is granted.

## src/main.rs

### src/main.rs · window_configure and read_window_state

- refers-to: src/main.rs :: window_configure, read_window_state, window_start_drag
- kind: explainer
- logged: v0.1.0 · 2026-10-10

The frontend sends optional camelCase alwaysOnTop, fullscreen and decorations arguments. Each successful call reads native state back. Missing keys leave their modes untouched. An explicit pointer gesture can drag a frameless window. Every command rejects a non-main calling window. Native API failures propagate as rejected IPC promises.

### src/main.rs · setup

- refers-to: src/main.rs :: setup closure
- kind: rationale
- logged: v0.1.0 · 2026-10-10

Initial dimensions are 90 percent of the primary monitor in logical pixels, with a 960 by 600 layout floor. The configured 1280 by 800 size is the fallback if no primary monitor can be identified. Mixed-DPI sizing and each window mode remain hardware checks.

### src/main.rs · native verification

- refers-to: src/main.rs :: application compilation and runtime
- kind: todo
- logged: v0.1.0 · 2026-10-10

Cargo resolved and fetched dependencies, then compilation stopped in glib-sys because the host has no pkg-config executable. Installed npm CLI version 2.12.1 and tauri info read the configuration successfully; info reports missing webkit2gtk-4.1 and rsvg2. The desktop application did not compile or run here. macOS compilation, native mode behavior, startup/shutdown and window geometry need on-device verification. No signed installer, frozen backend, per-image overlay, click-through, global shortcut or collaborative hosting is implemented by this shell.

### icons/ · the app icon as a taped stack of reference prints

- refers-to: icons/icon.icns, icon.ico, icon.png (also the tray icon via main.rs build_tray); ../assets/formref-mark.svg, formref_icon.png, formref_icon_macos.png; ../frontend/public/favicon.png; ../assets/icon_src/
- kind: rationale
- logged: v0.35.0 · 2026-10-20

The orange F with a tilted frame was the last flat icon outside the redrawn Form family. The new mark is an image stack, the owner's direction: three prints with white borders fanned on the family tile (bloom, rim, drop shadow), centred in it and filling about 72 percent of its width, a grey blank at the back, a violet print in the middle, and a front print showing a sunset scene in the family paint (blue, violet, pink, amber) with layered mountains and a soft sun, held by a strip of translucent tape so it reads as a reference pinned to a board rather than a photo library. One design is used at every size and in the favicon and README mark. The macOS .icns uses the 824 px tile inside a 1024 canvas with a 100 px margin; .ico and icon.png stay full bleed, and icon.png also feeds the tray icon. assets/icon_src/ regenerates every file.

v0.36.0: the owner's render assets/formref_icon_macos.png is now the master and every icon file is a resize of it (the macOS set as given, small sizes, .ico and the Clipper icons from its tile); assets/icon_src/README.txt records it and marks gen.py and render.mjs as not to be run.

### src/reveal.rs · splash card and concealed reveal, as formvis

- refers-to: src/reveal.rs; src/main.rs :: main, setup, generate_handler; tauri.conf.json :: splash window; build.rs; permissions/window-controls.toml :: formref-app-ready; capabilities/main-window.json; ../frontend/public/splash.html; ../frontend/src/ui/reveal.ts
- kind: rationale
- logged: v0.36.0 · 2026-10-22

The Form family boot sequence from formvis 1.96.4: a 360 by 200 rounded splash (transparent, no shadow, built hidden, masked to a 16 px radius natively on macOS by round_splash, then shown) with the FormRef icon, Starting FormRef and a bar that fills over 2.6 s. The main window stays hidden (macOS: on screen at alpha 0, ignoring the mouse, so its web view keeps rendering) until the page calls app_ready after its first paint; it appears at max(2.6 s from launch, ready), the bar completes in 220 ms and the splash closes; a 20 s fallback shows it anyway. Constants equal formvis. Two deliberate differences: the main window keeps its transparent background (board transparency modes) instead of reveal::BACKGROUND, and there is no overlay title bar or traffic-light placement, because FormRef keeps the native frame and switches decorations at run time. The splash page loads from the same origin as the main page (frontendDist, the engine on 127.0.0.1:8320, or the Vite dev server).

## v0.49.0 · FormRef's own titlebar on Linux and Windows (CONTRACTS.md C4)

- refers-to: src/titlebar.rs; src/main.rs :: open_main, generate_handler; build.rs; permissions/window-controls.toml :: formref-titlebar; capabilities/main-window.json
- kind: rationale
- logged: v0.49.0 · 2026-12-15

`titlebar.rs` is formchem's. The main window is built with `decorations` from `titlebar::decorated`: off on Linux and Windows, where the page draws its own titlebar with the menus, and on when Linux's Use the Desktop's Titlebar is set (`titlebar.json` in the app's config folder) or on macOS, which keeps its native frame and the global menu bar. The choice is read before the window is built and handed to the page as `window.__FORMREF_TITLEBAR` by an initialization script, so nothing changes after the window shows; a change takes effect at the next start. The capability gains minimise, toggle maximise (also the internal one the drag script uses for double-click), close, start dragging and start resize dragging for the main window only. The existing Window decorations switch still calls `window_configure`; the page hides it while FormRef draws its own titlebar.
