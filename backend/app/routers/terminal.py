import asyncio
import json
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from ..agent import chat, claude_code, programs, terminal
from ..core import android, origins, window_key

router = APIRouter(prefix="/api", tags=["terminal"])
EXIT = json.dumps({"type": "exit"})


def _local(origin: str | None, host: str) -> bool:
    if not origins.loopback_host(host):
        return False
    return not origin or origins.allowed(origin, host)


def _window_only(request: Request, keyed: bool = True) -> None:
    if request.headers.get("x-formref-client"):
        raise HTTPException(status_code=403, detail="Terminals and Claude Code are only available in the FormRef window.")
    if keyed:
        window_key.require(request)


class Open(BaseModel):
    cols: int = Field(default=100, ge=10, le=1000)
    rows: int = Field(default=30, ge=4, le=500)
    cwd: str = ""


class ClaudeOpen(BaseModel):
    prompt: str = Field(default="", max_length=20000)
    cols: int = Field(default=100, ge=10, le=1000)
    rows: int = Field(default=30, ge=4, le=500)
    fresh: bool = False
    resume: str = Field(default="", max_length=128)


def _found(sid: str):
    try:
        return terminal.get(sid)
    except KeyError:
        raise HTTPException(status_code=404, detail="No such terminal.") from None


@router.get("/terminal")
def list_terminals(request: Request):
    _window_only(request)
    return {"terminals": [s.describe() for s in terminal.SESSIONS.values()]}


@router.post("/terminal")
def open_terminal(body: Open, request: Request):
    _window_only(request)
    android.refuse(android.TERMINAL)
    return terminal.open_session(body.cwd or None, body.cols, body.rows).describe()


@router.post("/terminal/{sid}/restart")
def restart_terminal(sid: str, request: Request):
    _window_only(request)
    _found(sid)
    return terminal.restart(sid).describe()


@router.delete("/terminal/{sid}")
def close_terminal(sid: str, request: Request):
    _window_only(request)
    terminal.close(sid)
    return {"closed": sid}


@router.get("/claudecode")
def claude_status(request: Request):
    _window_only(request)
    return claude_code.status()


@router.post("/claudecode")
def claude_open(body: ClaudeOpen, request: Request):
    _window_only(request)
    android.refuse(android.TERMINAL)
    return claude_code.open_tab(body.prompt or None, body.cols, body.rows, body.fresh, body.resume or None)


class AgentOpen(BaseModel):
    kind: Literal["codex", "opencode", "grok", "cursor", "antigravity", "ollama"]
    cols: int = Field(default=100, ge=10, le=1000)
    rows: int = Field(default=30, ge=4, le=500)


@router.get("/agent/status")
def agent_status(request: Request, fresh: bool = False):
    _window_only(request)
    return {} if android.on_android() else programs.status(fresh)


@router.post("/terminal/agent")
def agent_open(body: AgentOpen, request: Request):
    _window_only(request)
    android.refuse(android.TERMINAL)
    try:
        return programs.open_tab(body.kind, body.cols, body.rows)
    except LookupError as e:
        return JSONResponse(status_code=404, content={"detail": str(e), "code": "not_installed"})
    except programs.TabFile as e:
        return JSONResponse(status_code=409, content={"detail": str(e), "code": "tab_file"})


class AgentInstall(BaseModel):
    kind: Literal["claude", "codex", "opencode", "grok", "cursor", "antigravity", "ollama"]
    cols: int = Field(default=100, ge=10, le=1000)
    rows: int = Field(default=30, ge=4, le=500)


@router.post("/agents/install")
def agent_install(body: AgentInstall, request: Request):
    _window_only(request)
    android.refuse(android.TERMINAL)
    try:
        return programs.install_tab(body.kind, body.cols, body.rows)
    except LookupError as e:
        return JSONResponse(status_code=404, content={"detail": str(e), "code": "no_install"})


class ChatSend(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    context: str = Field(default="", max_length=20000)
    note: str = Field(default="", max_length=200)


class ChatAdopt(BaseModel):
    session: str = Field(default="", max_length=128)


@router.get("/chat")
def chat_state(request: Request):
    _window_only(request)
    return chat.state()


@router.post("/chat")
def chat_send(body: ChatSend, request: Request):
    _window_only(request)
    android.refuse(android.PROGRAMS)
    try:
        return chat.send(body.text, body.context, body.note)
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e)) from None


@router.post("/chat/cancel")
def chat_cancel(request: Request):
    _window_only(request)
    return chat.cancel()


@router.post("/chat/reset")
def chat_reset(request: Request):
    _window_only(request)
    return chat.reset()


@router.get("/chat/sessions")
def chat_sessions(request: Request):
    _window_only(request)
    return chat.sessions()


@router.post("/chat/adopt")
def chat_adopt(body: ChatAdopt, request: Request):
    _window_only(request)
    try:
        return chat.adopt(body.session)
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e)) from None
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from None


@router.get("/chat/image/{name}")
def chat_image(name: str, request: Request):
    _window_only(request, keyed=False)
    if not re.fullmatch(r"[0-9a-f]{32}\.(jpg|png|webp)", name):
        raise HTTPException(status_code=404, detail="No such image.")
    path = chat.images_dir() / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No such image.")
    return FileResponse(path)


@router.get("/chat/events")
async def chat_events(request: Request, ticket: str = ""):
    _window_only(request, keyed=False)
    if not window_key.spend(ticket):
        raise HTTPException(status_code=403, detail=window_key.REFUSED)
    q: asyncio.Queue = asyncio.Queue()
    chat.SUBSCRIBERS.add(q)

    async def stream():
        try:
            yield ": connected\n\n"
            while not await request.is_disconnected():
                try:
                    event = await asyncio.wait_for(q.get(), 15)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
        finally:
            chat.SUBSCRIBERS.discard(q)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.websocket("/terminal/{sid}/ws")
async def attach(ws: WebSocket, sid: str) -> None:
    if not _local(ws.headers.get("origin"), ws.headers.get("host", "")):
        await ws.close(code=4403)
        return
    await ws.accept()
    try:
        first = json.loads(await asyncio.wait_for(ws.receive_text(), 10))
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect):
        first = None
    if not isinstance(first, dict) or first.get("type") != "key" or not window_key.valid(first.get("key")):
        await ws.close(code=4403)
        return
    try:
        session = terminal.get(sid)
    except KeyError:
        await ws.close(code=4404)
        return
    q: asyncio.Queue = asyncio.Queue()
    session.subscribers.add(q)

    typed = first.get("frames") == "typed"

    async def notice(name: str) -> None:
        if typed:
            await ws.send_bytes(json.dumps({"type": name, "id": session.id, "kind": session.kind, "alive": session.alive}).encode("utf-8"))
        elif name == "exit":
            await ws.send_text(EXIT)

    async def outbound() -> None:
        await notice("hello")
        backlog = session.scrollback()
        if backlog:
            await ws.send_text(backlog)
        if not session.alive:
            await notice("exit")
        while True:
            text = await q.get()
            if text is None:
                await notice("exit")
            else:
                await ws.send_text(text)

    sender = asyncio.create_task(outbound())
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            if msg.get("type") == "input" and session.alive:
                terminal.write(sid, str(msg.get("data", "")))
            elif msg.get("type") == "resize":
                terminal.resize(sid, int(msg.get("cols", 80)), int(msg.get("rows", 24)))
    except (WebSocketDisconnect, KeyError):
        pass
    finally:
        sender.cancel()
        session.subscribers.discard(q)
