import json
import re

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..agent import providers, relay
from ..agent.service import agents
from ..core import keys, window_key
from ..core.config import settings
from ..core.store import store

router = APIRouter(prefix="/api")


class Turn(BaseModel):
    board_id: str = Field(min_length=1, max_length=96)
    message: str = Field(min_length=1, max_length=20000)
    runner: str = ""


class Session(BaseModel):
    open: list[str] = Field(default_factory=list, max_length=64)
    active: str = ""


@router.get("/agent/runners")
async def runner_list():
    return {"runners": await agents.available(), "settings": agents.settings()}


@router.get("/agent/settings")
def agent_settings():
    return {**agents.settings(), "second_window_claim": window_key.STATE["secondClaim"]}


@router.post("/agent/settings")
def save_agent_settings(patch: dict, request: Request):
    if request.headers.get("x-formref-client"):
        raise HTTPException(status_code=403, detail="Only the person in the FormRef window can change these settings.")
    window_key.require(request)
    return agents.save(patch)


def _window_settings(request: Request) -> None:
    if request.headers.get("x-formref-client"):
        raise HTTPException(status_code=403, detail="Only the person in the FormRef window can change these settings.")
    window_key.require(request)


@router.get("/agent/providers")
def provider_settings(request: Request):
    _window_settings(request)
    keys.adopt()
    data = agents.providers()
    return {"providers": data, "keys": providers.key_views(data), "where": providers.where_kept(), "presets": [p.id for p in providers.PRESETS]}


@router.post("/agent/providers")
def save_provider_settings(body: dict, request: Request):
    _window_settings(request)
    data = agents.save_providers(body.get("providers"))
    return {"providers": data, "keys": providers.key_views(data), "where": providers.where_kept(), "presets": [p.id for p in providers.PRESETS]}


class ProviderKey(BaseModel):
    key: str = Field(min_length=1, max_length=4096)


@router.post("/agent/providers/{pid}/key")
def provider_key_set(pid: str, body: ProviderKey, request: Request):
    _window_settings(request)
    providers.key_set(pid, body.key)
    return {"keys": providers.key_views(agents.providers()), "where": providers.where_kept()}


@router.delete("/agent/providers/{pid}/key")
def provider_key_clear(pid: str, request: Request):
    _window_settings(request)
    providers.key_clear(pid)
    return {"keys": providers.key_views(agents.providers()), "where": providers.where_kept()}


@router.get("/agent/providers/{pid}/models")
async def provider_models(pid: str, request: Request):
    _window_settings(request)
    chosen = providers.find(agents.providers(), pid)
    if chosen is None:
        raise HTTPException(status_code=404, detail="There is no such provider.")
    return {"models": await providers.models(chosen)}


@router.post("/agent/turns")
async def start_turn(body: Turn):
    store.get(body.board_id)
    return _told(relay.Relay(agents.turn(body.board_id, body.message, body.runner)), 0)


@router.get("/agent/turns/{turn_id}/events")
async def follow_turn(turn_id: str, request: Request, after: int = Query(0, ge=0)):
    _window_settings(request)
    found = relay.RELAYS.get(turn_id)
    if found is None:
        raise HTTPException(status_code=404, detail="That turn is no longer known to this session.")
    return _told(found, after)


def _told(turn: relay.Relay, after: int) -> StreamingResponse:
    async def stream():
        async for n, event in turn.follow(after):
            yield f"id: {n}\nevent: " + event["type"] + "\ndata: " + json.dumps(event, ensure_ascii=False) + "\n\n"
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class Answer(BaseModel):
    allow: bool
    whole_turn: bool = False


@router.post("/agent/confirm/{confirm_id}")
def answer_confirm(confirm_id: str, body: Answer):
    return {"answered": agents.answer(confirm_id, body.allow, body.whole_turn)}


@router.post("/agent/turns/{turn_id}/stop")
def stop_turn(turn_id: str):
    return {"stopped": agents.stop(turn_id)}


@router.post("/agent/turns/{turn_id}/undo")
def undo_turn(turn_id: str):
    return agents.undo_turn(turn_id)


KEY_PART = re.compile(r"^(mod\+)?(shift\+)?(alt\+)?[^+\s]{1,12}$|^(mod\+)?(shift\+)?(alt\+)?\+$")


class Preferences(BaseModel):
    keys: dict[str, list[str]] = Field(default_factory=dict)


def read_preferences() -> dict:
    try:
        saved = json.loads((settings.data_dir / "preferences.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    keys = saved.get("keys") if isinstance(saved, dict) else None
    return {"keys": keys if isinstance(keys, dict) else {}}


@router.get("/preferences")
def get_preferences():
    return read_preferences()


@router.put("/preferences")
def put_preferences(body: Preferences):
    if len(body.keys) > 200:
        raise ValueError("Too many shortcut overrides.")
    for command, combos in body.keys.items():
        if not re.fullmatch(r"[a-z0-9-]{1,48}", command) or len(combos) > 4 or not all(isinstance(c, str) and KEY_PART.fullmatch(c) for c in combos):
            raise ValueError(f"Invalid shortcut for {command}.")
    store.atomic_write(settings.data_dir / "preferences.json", json.dumps({"keys": body.keys}).encode())
    return {"keys": body.keys}


@router.get("/session")
def get_session():
    try:
        saved = json.loads((settings.data_dir / "session.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {"open": [], "active": ""}
    known = {b["id"] for b in store.list_boards()}
    open_ids = [i for i in saved.get("open", []) if i in known]
    active = saved.get("active", "") if saved.get("active", "") in open_ids else (open_ids[0] if open_ids else "")
    return {"open": open_ids, "active": active}


@router.put("/session")
def put_session(body: Session):
    for board_id in body.open:
        store.checked_id(board_id)
    if body.active and body.active not in body.open:
        raise ValueError("The active board must be one of the open boards.")
    store.atomic_write(settings.data_dir / "session.json", json.dumps({"open": body.open, "active": body.active}).encode())
    return {"open": body.open, "active": body.active}
