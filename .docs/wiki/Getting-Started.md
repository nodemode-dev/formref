# Getting Started

From the extracted `formref/` root, run:

```bash
./formref install
./formref doctor
./formref dev
```

Open the frontend at `http://localhost:5320`. The backend is `http://127.0.0.1:8320`; `/api/health` confirms it is responding. Both services bind loopback. Use `./formref help` for current commands and `./formref build` before production serving or packaging.

The toolchain needs Node 20.19 or 22.12 and later, Python 3.12 or later and Rust 1.82 or later (the desktop shell needs Rust 1.90 or later and the Tauri prerequisites). The repository dispatcher coordinates them; an installation failure should identify its specific missing dependency. Do not assume an installer for another Form app provides this project's engine or Python environment.

## Every command

| Command | What it does |
| --- | --- |
| `./formref install` | Builds the Rust core, creates the service's virtual environment and installs the frontend packages (`formref_oc_install`) |
| `./formref` or `./formref dev` | The service on 127.0.0.1:8320 and the web UI on http://localhost:5320 together |
| `./formref backend`, `./formref frontend` | One side only |
| `./formref core` | Rebuilds the Rust board engine |
| `./formref build`, `./formref serve` | Builds the window, and serves the built window from the service |
| `./formref desktop` | The desktop window from source; `./formref desktop build` is `./build_app` |
| `./build_app` (`--web`, `--open`, `--clean`) | Builds the installable desktop app on this computer; `--web` stops after the web build |
| `./formref mcp` | The MCP server on stdio ([[Agents-and-MCP]]) |
| `./formref claude` | Claude Code in this terminal with FormRef's tools |
| `./formref open <board>`, `./formref import <folder>` | Show a board in the running app; turn a folder of pictures into a board |
| `./formref agents sync [--check]` | Mirror the skill and write `agents/manifest.json` and the command reference |
| `./formref i18n check`, `i18n review`, `i18n apply` | Translation coverage, review sheets, and reviewed wording back in ([[Languages]]) |
| `./formref clipper [--new]` | Prints the browser clipper's folder and pairing token; `--new` makes a new token ([[Clipper]]) |
| `./formref doctor`, `./formref help` | Checks, and the usage text |

## Windows

```bat
formref_oc_install.bat
formref.bat
```

`formref.bat` takes `install`, `dev`, `backend`, `frontend`, `core`, `build`, `serve`, `mcp`, `open`, `import`, `agents`, `clipper` and `desktop`; `build_app.bat` builds the installable app.

## Download the app

People who only want to use FormRef download it: the README's Download table links the macOS, Windows and Linux builds on formai.tools (https://formai.tools/get/formref/macos, and the same address ending in windows or linux). Every build is compiled and released from formcompiler.

## The Android APK

formcompiler's experimental Android job builds `formref-<version>-android-arm64.apk` for Android 14 or later on 64-bit Arm (`arm64-v8a`); the v0.49.0 APK is in the download index beside the desktop files. Install it by opening it on the device and allowing installs from that source. It has not been checked on a physical device. To build it yourself, see [[Android]].

## First board

With no board open FormRef shows Home: create a board, open a board file, or open one of the three demo boards or the starter board (each opens as a new board). FormRef does not create a board by itself, and closing the last tab returns to Home.

Drop or import images, create content from the board toolbar, then select items to transform or edit the inspector. Changes pass through the Rust engine and persist automatically; use Undo/Redo to reverse a board operation. Export a portable package to move the board with its media.

For agent editing, keep the backend running and register the absolute repository command `formref mcp` as a stdio MCP server in the client. The repository skill teaches the workflows after the server is connected. [MCP](MCP.md) covers setup and recovery. The [[User-Manual]] covers every menu and panel.

`./build_app` (or `build_app.bat`) makes the installers on the computer it runs on; the installed app starts its own engine, so `./formref serve` is not needed beside it. Released builds come from formcompiler ([[Releases]]).
