---
name: verification
description: How FormRef work is proven. Load before handing back any UI, agent or service change, for the throttled Chromium procedure, layout-shift capture, live service checks and what may be claimed afterwards.
---

# Verification

"Looks fine" is not a result. State one of: verified under throttling, verified without throttling and why, or not verified.

## Service

Boot on a scratch data folder so real boards are never touched: `FORMREF_DATA_DIR=[scratch] backend/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8320` from `backend/`, after `npm run build` in `frontend/` (the service serves `frontend/dist`). Check `GET /api/health`. Drive REST with a small script; read results back with `GET /api/boards/[id]`.

## Browser

Chromium through Playwright, launched with `--no-proxy-server` for loopback. Before navigation add a layout-shift observer that records each entry's value and source nodes. Throttle through CDP: `Emulation.setCPUThrottlingRate` 4 and `Network.emulateNetworkConditions` at 150 ms latency, 400 kbit/s down. Wait for `load` and for `#save-status` to read `Saved locally` (the board event stream never goes idle, so do not wait for network idle). Then exercise every path the change touched and read the shifts at the moment of change, not only at the end.

Expected: zero shifts on cold load and reload, including with docks collapsed and several tabs; the only shift during an agent turn is the board content the agent was asked to move. Any other shift names its source node; fix it before hand-back.

Whenever a command, menu entry or `enabled` check changed, also right-click empty canvas with nothing selected and with only a note selected, and capture `pageerror`. In v0.4.9 a check that called the throwing `selectedImages()` stopped the right-click menu opening unless an image was selected, and only a full sweep two releases later found it. Probes that need content must seed it: a fresh data folder starts with no board, on Home.

## Windows without a Windows PC

Wine runs the real Windows engine, which is how issue #26 was reproduced and its fix seen. Use Wine 11 or newer (Wine 9 lacks a C function NumPy needs) with a clean environment and its own prefix.

1. Cross-compile the core: `cargo build --release --locked --target x86_64-pc-windows-gnu`.
2. Take Windows Python 3.12 from its NuGet package and the pinned `win_amd64` wheels, then run PyInstaller with the options in `backend/freeze_engine.bat`. `--selfcheck` must exit 0.
3. Start the engine as the shell does, from a program with no console (`pythonw.exe`), with creation flag `0x08000000`, stdout piped and `FORMREF_WINDOW_KEY_STDOUT=1` for the window key. Set `FORMREF_NO_SHELL=1` instead of `FORMREF_SHELL_PID`: Wine lacks the call behind `os.getppid`.
4. List visible windows with `EnumWindows` every few milliseconds while boards, the agent status, a terminal tab, Chat and an Agent panel turn run. Count every console window ever seen, not only those open at the end. The count must be zero.

Closing a console window ends its program on Windows but not under Wine. A Wine result is reported as Wine, never as Windows.

## MCP

Use the official SDK client over stdio (`StdioServerParameters` with this backend's interpreter and `-m app.mcp_server`), list tools, call one mutating tool, and read the board back over REST.

## Recording

Commit bodies state what ran and what did not. Untested runners or platforms are named as untested, never implied.
