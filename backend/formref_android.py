"""FormRef's engine on Android, started by the app (Engine.kt) through Chaquopy in its own process.

start() serves the same FastAPI app as the desktop on 127.0.0.1 with the data in the app's own storage. The board
engine (formref-core, Rust) is carried in the APK as lib/arm64-v8a/libformref_core.so and started from the app's
native library folder, the only place Android lets an app run a program from. The window, the notices and the licence
files are staged in the formref_res package. What has no Android build answers through app/core/android.py."""

import importlib
import logging
import os
import socket
import threading
import time
from pathlib import Path

START_LIMIT = 120.0
CORE = "libformref_core.so"
_HELD: dict = {}


def _free_port(port: int = 0) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if port:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", port))
        return probe.getsockname()[1]


def _steady_port(folder: Path) -> int:
    """The port of the last start when it is free, else a new one, kept for the next start: a WebView keeps settings by address."""
    folder.mkdir(parents=True, exist_ok=True)
    kept = folder / "window-port.txt"
    try:
        port = int(kept.read_text(encoding="utf-8"))
        if 1024 <= port <= 65535:
            return _free_port(port)
    except (OSError, ValueError):
        pass
    port = _free_port()
    try:
        kept.write_text(str(port), encoding="utf-8")
    except OSError:
        pass
    return port


def _environment(home: str, native_dir: str, port: int) -> Path:
    data = Path(home) / "FormRef"
    data.mkdir(parents=True, exist_ok=True)
    resources = Path(importlib.import_module("formref_res").__file__).resolve().parent
    os.environ["HOME"] = home
    os.environ["FORMREF_PLATFORM"] = "android"
    os.environ["FORMREF_DATA_DIR"] = str(data)
    os.environ["FORMREF_PORT"] = str(port)
    os.environ["FORMREF_API_URL"] = f"http://127.0.0.1:{port}"
    os.environ["FORMREF_ENGINE_PATH"] = str(Path(native_dir) / CORE)
    if not (resources / "frontend" / "dist" / "index.html").is_file():
        raise RuntimeError("the window's files are not in this build")
    os.environ["FORMREF_ROOT"] = str(resources)
    return data


def _noting(app, failure: list[BaseException]):
    async def noted(scope, receive, send):
        try:
            await app(scope, receive, send)
        except BaseException as err:
            if scope["type"] == "lifespan":
                failure.append(err)
            raise

    return noted


def _reason(failure: list[BaseException], port: int) -> str:
    if not failure:
        return "no reason given"
    if isinstance(failure[0], SystemExit):
        return f"exit code {failure[0].code}, most likely because port {port} could not be opened"
    return f"{type(failure[0]).__name__}: {failure[0]}"


def start(home: str, native_dir: str, secret_key=None) -> str:
    """Starts the engine on 127.0.0.1 in this process and answers its address and the window key, one per line.
    secret_key: the data key FormSecretKey.load unwrapped with the Android Keystore. It stays in this process; it is
    never put in os.environ or handed to another program."""
    if alive():
        return _HELD["address"]
    if _HELD.get("thread"):
        _HELD["thread"].join(10)
    _HELD.clear()
    if secret_key is None:
        raise RuntimeError("the app gave the engine no data key from the Android Keystore, so saved keys cannot be opened")
    port = _steady_port(Path(home) / "FormRef")
    data = _environment(home, native_dir, port)
    if not Path(os.environ["FORMREF_ENGINE_PATH"]).is_file():
        raise RuntimeError(f"the board engine {CORE} is not in this build")

    import uvicorn

    from app.core import keys

    keys.start(android_key=bytes(secret_key))
    from app import mcp_server
    from app.agent import service, terminal
    from app.core import window_key
    from app.main import app

    for module in (mcp_server, service, terminal):
        module.API_URL = os.environ["FORMREF_API_URL"]
    log = logging.getLogger("formref")
    failure: list[BaseException] = []
    server = uvicorn.Server(uvicorn.Config(_noting(app, failure), host="127.0.0.1", port=port, loop="asyncio", http="h11", ws="wsproto",
                                           lifespan="on", log_level="info", access_log=False, timeout_graceful_shutdown=3))

    def serve() -> None:
        try:
            server.run()
        except BaseException as err:
            failure.append(err)
            log.exception("the engine stopped on an error")

    thread = threading.Thread(target=serve, name="formref-engine", daemon=True)
    thread.start()
    deadline = time.monotonic() + START_LIMIT
    while not server.started:
        if failure or not thread.is_alive():
            thread.join(5)
            raise RuntimeError(f"the engine stopped before it served: {_reason(failure, port)}")
        if time.monotonic() > deadline:
            server.should_exit = True
            raise RuntimeError(f"the engine did not start within {int(START_LIMIT)} seconds")
        time.sleep(0.05)
    log.info("android engine serving on 127.0.0.1:%s with data in %s", port, data)
    _HELD.update(server=server, thread=thread, data=data, address=f"http://127.0.0.1:{port}\n{window_key.KEY}")
    return _HELD["address"]


def window_script() -> str:
    """The script that keeps the window's settings, made fresh for each new WebView and added before loadUrl."""
    if not _HELD.get("address"):
        return ""
    from app.core import window_store

    return window_store.script(_HELD["data"], _HELD["address"].split("\n", 1)[0])


def alive() -> bool:
    thread = _HELD.get("thread")
    server = _HELD.get("server")
    return bool(thread and thread.is_alive() and server and not server.should_exit)


def stop() -> None:
    server = _HELD.get("server")
    if server is not None:
        server.should_exit = True
    _HELD.pop("address", None)
