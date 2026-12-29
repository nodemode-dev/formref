import asyncio
from contextlib import asynccontextmanager
import ipaddress
import logging
import mimetypes
import re
from urllib.parse import urlparse
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse, PlainTextResponse
from starlette.middleware.cors import CORSMiddleware
from .core import android, engine_log, keys, origins, outbox, page_policy, startup
from .core.window_key import WindowKeyGuard
from .core.config import ROOT, VERSION, notices_path, settings
from .core.engine import broker, EngineError
from .core.extensions import registry
from .core.store import MissingBoard, RevisionConflict
from .routers.boards import router
from .routers.agent import router as agent_router
from .routers.clip import router as clip_router
from .routers.cloud import router as cloud_router
from .routers.terminal import router as terminal_router
from .routers.window import router as window_router
from .routers.window_store import router as window_store_router
from .routers.android_window import router as android_window_router
from .routers.commands import PollWatch, router as commands_router
from .routers.searches import router as searches_router
from .routers.practice import router as practice_router
from .routers.demos import router as demos_router
from .agent.service import agents
from .agent import agent_lookup, terminal
from .mcp_server import mcp as mcp_server

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/wasm", ".wasm")

mcp_server.settings.stateless_http = True
mcp_server.settings.json_response = True
MCP_HTTP = mcp_server.streamable_http_app()
_mcp_runs: list = []

def _mcp_run():
    """A session manager runs once, so a second start in the same process (Android, after a stop or a failed start) gets a new one."""
    if _mcp_runs:
        mcp_server._session_manager = None
        MCP_HTTP.routes[0].endpoint.session_manager = mcp_server.streamable_http_app().routes[0].endpoint.session_manager
    _mcp_runs.append(True)
    return mcp_server.session_manager.run()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("formref")

@asynccontextmanager
async def lifespan(app):
    engine_log.join()
    try:
        held = startup.hold(settings.data_dir)
    except startup.Busy as err:
        log.error("%s", err)
        raise
    log.info("FormRef %s using %s", VERSION, settings.data_dir)
    if android.on_android():
        outbox.clear()
    if not keys.started() and not keys.on_android():
        try:
            keys.start()
        except keys.SecretsError as err:
            log.error("keys: %s", err)
    try:
        terminal.start(asyncio.get_running_loop())
        async with _mcp_run():
            yield
        terminal.close_all()
        broker.close()
    finally:
        if held:
            startup.let_go(settings.data_dir)

app = FastAPI(title="FormRef", version=VERSION, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?|(chrome|moz)-extension://[a-z0-9-]+)$", allow_credentials=False, allow_methods=["GET", "POST", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "X-FormRef-Clip-Token"], expose_headers=["Content-Disposition", "X-FormRef-Scale", "X-FormRef-Width", "X-FormRef-Height", "X-FormRef-Skipped", "X-FormRef-Skipped-Names"])

SIGN_IN_RETURNS = {("GET", "/api/cloud/google/callback")}
MODEL_IMPORT = re.compile(r"/api/models/[^/]+/import")

@app.middleware("http")
async def local_access(request: Request, call_next):
    host = urlparse("http://" + request.headers.get("host", "")).hostname
    if host not in {"localhost", "127.0.0.1", "::1"}:
        return JSONResponse(status_code=403, content={"detail": "FormRef accepts loopback hosts only."})
    if request.client:
        try:
            local = ipaddress.ip_address(request.client.host).is_loopback
        except ValueError:
            local = False
        if not local:
            return JSONResponse(status_code=403, content={"detail": "FormRef accepts local clients only."})
    origin = request.headers.get("origin")
    if not origin and request.headers.get("sec-fetch-site", "").strip().lower() == "cross-site" and (request.method, request.url.path) not in SIGN_IN_RETURNS:
        return JSONResponse(status_code=403, content={"detail": "Origin is not an allowed local application."})
    if origin and not origins.allowed(origin, request.headers.get("host", ""), request.url.path):
        return JSONResponse(status_code=403, content={"detail": "Origin is not an allowed local application."})
    length = request.headers.get("content-length")
    if length:
        limit = settings.max_model_bytes if request.method == "POST" and MODEL_IMPORT.fullmatch(request.url.path) else outbox.LIMIT if android.on_android() and request.url.path == "/api/android/outbox" else settings.max_upload_bytes
        try:
            if int(length) > limit + 1024 * 1024:
                return JSONResponse(status_code=413, content={"detail": f"Request exceeds the {limit // (1024 * 1024)} MiB upload limit."})
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid request content length."})
    client = request.headers.get("x-formref-client")
    if client and (android.on_android() or request.method not in {"GET", "HEAD", "OPTIONS"}) and request.url.path != "/api/health" and not request.url.path.startswith("/api/agent"):
        if not agents.allows(client):
            agents.refuse(request.headers.get("x-formref-agent"), request.method, request.url.path)
            return JSONResponse(status_code=403, content={"detail": "Outside agents are off. Turn them on in FormRef under Agent settings, or start the turn from FormRef's agent panel.", "code": "outside_agents_off"})
        body = await request.body() if request.url.path.endswith("/commands") else b""
        summary = agents.review(request.method, request.url.path, body)
        if summary and not await agents.confirm(client, summary):
            return JSONResponse(status_code=403, content={"detail": f"The person using FormRef declined this change ({summary}) Nothing was changed. Ask them before trying it again.", "code": "declined"})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

app.add_middleware(PollWatch)
app.add_middleware(WindowKeyGuard)

@app.exception_handler(MissingBoard)
async def missing_board(request, exc):
    return JSONResponse(status_code=404, content={"detail": str(exc)})

@app.exception_handler(RevisionConflict)
async def revision_conflict(request, exc):
    return JSONResponse(status_code=409, content={"detail": str(exc), "code": "revision_conflict"})

@app.exception_handler(EngineError)
async def engine_error(request, exc):
    code = 503 if exc.code.startswith("engine_") else 409 if "locked" in str(exc).lower() else 422
    return JSONResponse(status_code=code, content={"detail": str(exc), "code": exc.code})

@app.exception_handler(android.NotOnAndroid)
async def not_on_android(request, exc):
    return JSONResponse(status_code=501, content={"detail": str(exc), "code": "not_on_android"})

@app.exception_handler(keys.SecretsError)
async def keys_unusable(request, exc):
    return JSONResponse(status_code=503, content={"detail": f"Saved keys cannot be used: {exc}", "code": "keys_unusable"})

@app.exception_handler(ValueError)
async def bad_input(request, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc)})

@app.exception_handler(agent_lookup.CommandLineRefused)
async def command_line_refused(request, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc), "code": "command_line_refused"})

@app.exception_handler(OSError)
async def storage_error(request, exc):
    log.error("Storage operation failed: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Local storage operation failed. Check service logs and available disk space."})

@app.get("/api/health")
def health():
    return {"status": "ok", "app": "formref", "version": VERSION, "engine": "rust", "engine_built": settings.engine_path.is_file(), "protocol": "formref-board-v1"}

NOTICES_CAP = 16 * 1024 * 1024

@app.get("/api/notices", response_class=PlainTextResponse)
def notices():
    try:
        with open(notices_path(), "r", encoding="utf-8") as handle:
            text = handle.read(NOTICES_CAP + 1)
    except OSError:
        return JSONResponse(status_code=404, content={"detail": "The third-party notices are not in this build."})
    if len(text) > NOTICES_CAP:
        return JSONResponse(status_code=500, content={"detail": "The third-party notices file is larger than expected."})
    return PlainTextResponse(text)

def _inbox(name: str):
    inbox = (settings.data_dir / "Inbox").resolve()
    found = (inbox / name).resolve()
    if not android.on_android() or found.parent != inbox or not found.is_file():
        return None
    return found

@app.get("/api/android/inbox/{name}")
def android_inbox(name: str):
    """A file another Android app handed to FormRef (VIEW or SEND), copied into the Inbox by the app; the window opens or adds it."""
    found = _inbox(name)
    if found is None:
        return JSONResponse(status_code=404, content={"detail": "That file is not in FormRef's inbox."})
    return FileResponse(found, filename=found.name)

@app.delete("/api/android/inbox/{name}")
def android_inbox_done(name: str):
    found = _inbox(name)
    if found is not None:
        found.unlink(missing_ok=True)
    return {"removed": found is not None}

@app.get("/api/capabilities")
def capabilities():
    return {"capabilities": registry.describe(), "item_kinds": ["image", "note", "document", "swatch", "link", "board", "column", "todo", "shape", "stroke", "file", "table"], "text_formats": ["plain", "markdown"], "image_sampling": {"scope": "original", "frame": 0, "coordinates": "crop-and-flip-normalized"}, "exports": list(registry.exporters), "limits": {"asset_bytes": settings.max_upload_bytes, "expanded_archive_bytes": settings.max_archive_bytes, "image_pixels": settings.max_image_pixels, "png_pixels": settings.max_export_pixels, "png_edge": settings.max_export_edge, "undo_steps": 100}, "collaboration": "local-agent-sync", "cloud_sync": False, "accounts": False, "platform": "android" if android.on_android() else "desktop", "unavailable": android.missing() if android.on_android() else []}

app.include_router(router)
app.include_router(agent_router)
app.include_router(clip_router)
app.include_router(cloud_router)
app.include_router(terminal_router)
app.include_router(window_router)
app.include_router(window_store_router)
app.include_router(android_window_router)
app.include_router(commands_router)
app.include_router(searches_router)
app.include_router(practice_router)
app.include_router(demos_router)
for mcp_route in MCP_HTTP.routes:
    app.router.routes.insert(0, mcp_route)

@app.get("/{path:path}")
def frontend(path: str, request: Request):
    if path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "API route does not exist."})
    directory = (ROOT / "frontend" / "dist").resolve()
    candidate = (directory / path).resolve()
    if not candidate.is_relative_to(directory):
        return JSONResponse(status_code=404, content={"detail": "File does not exist."})
    host = request.headers.get("host", "")
    if candidate.is_file():
        if candidate.suffix.lower() == ".html":
            return FileResponse(candidate, headers={"Content-Security-Policy": page_policy.header(candidate, host)})
        return FileResponse(candidate)
    index = directory / "index.html"
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache", "Content-Security-Policy": page_policy.header(index, host)})
    return JSONResponse(status_code=503, content={"detail": "Frontend is not built. Run ./formref build or ./formref dev."})
