"""Language model providers for the Agent panel (CONTRACTS.md C2): the suite's presets and providers of your own, kept
as `providers` in the agent settings file, keys in the family's key store (core/keys.py), sent only to their own
provider's address. A turn talks to the chosen model with FormRef's MCP tools on the wire that provider speaks:
chat completions, OpenAI's Responses API, or Anthropic's Messages API."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import httpx

from ..core import keys
from ..core.config import VERSION

ANTHROPIC_VERSION = "2023-06-01"
MAX_TOKENS = 4096
PLAIN_ID = re.compile(r"^[A-Za-z0-9-]{1,48}$")
OPENCODE_LEGACY = "https://opencode.ai/zen/v1"
OPENCODE_MODELS = "https://opencode.ai/inference/v1/models"
OPENCODE_MESSAGES = "https://opencode.ai/inference/anthropic/v1/messages"
WHERE = "the Agent panel's provider settings"


@dataclass(frozen=True)
class Preset:
    id: str
    name: str
    base_url: str
    local: bool


PRESETS = (
    Preset("opencode-zen", "OpenCode", "https://opencode.ai/inference/openai/v1", False),
    Preset("opencode-go", "OpenCode Go", "https://opencode.ai/zen/go/v1", False),
    Preset("anthropic", "Anthropic", "https://api.anthropic.com/v1", False),
    Preset("openai", "OpenAI", "https://api.openai.com/v1", False),
    Preset("xai", "xAI", "https://api.x.ai/v1", False),
    Preset("google", "Google", "https://generativelanguage.googleapis.com/v1beta/openai", False),
    Preset("openrouter", "OpenRouter", "https://openrouter.ai/api/v1", False),
    Preset("ollama", "Ollama", "http://127.0.0.1:11434/v1", True),
    Preset("lmstudio", "LM Studio", "http://127.0.0.1:1234/v1", True),
)


class ProviderError(ValueError):
    pass


def preset(pid: str) -> Preset | None:
    return next((p for p in PRESETS if p.id == pid), None)


def key_ref(pid: str) -> str:
    return f"provider:{pid}"


def _entry(p: Preset) -> dict:
    return {"id": p.id, "kind": "preset", "name": p.name, "base_url": p.base_url, "model": "", "key_ref": key_ref(p.id)}


def _allowed(base: str, local: bool) -> bool:
    return base.startswith("https://") or (local and base.startswith("http://"))


def loopback(base: str) -> bool:
    return bool(re.match(r"^http://(127\.0\.0\.1|localhost|\[::1\])(:|/|$)", base))


def _local(p: dict) -> bool:
    known = preset(str(p.get("id")))
    return p.get("kind") == "custom" or bool(known and known.local)


def normalised(raw: object) -> dict:
    data = raw if isinstance(raw, dict) else {}
    seen: list[str] = []
    out: list[dict] = []
    for p in data.get("list") or []:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        known = preset(pid)
        if not PLAIN_ID.match(pid) or pid in seen or (p.get("kind") != "custom" and not known):
            continue
        seen.append(pid)
        row = {"id": pid, "kind": "custom", "name": str(p.get("name") or "").strip()[:80], "base_url": str(p.get("base_url") or "").strip().rstrip("/"),
               "model": str(p.get("model") or "").strip()[:200], "key_ref": key_ref(pid)}
        if known:
            row["kind"], row["name"] = "preset", known.name
            legacy = pid == "opencode-zen" and row["base_url"] == OPENCODE_LEGACY
            if (not known.local and not legacy) or not row["base_url"]:
                row["base_url"] = known.base_url
        out.append(row)
    out.extend(_entry(p) for p in PRESETS if p.id not in seen)
    active = str(data.get("active") or "")
    return {"active": active if any(p["id"] == active for p in out) else PRESETS[0].id, "list": out}


def check(data: dict) -> None:
    for p in data["list"]:
        if p["base_url"] and not _allowed(p["base_url"], _local(p)):
            raise ProviderError(f"{p['name']}'s address must start with https:// (or http:// for a provider on your own computer or network).")
        if p["kind"] == "custom" and not p["name"]:
            raise ProviderError("A provider of your own needs a name.")


def from_ollama(ollama_url: str, ollama_model: str, runner: str) -> dict:
    """The provider setting for a FormRef that had only the Ollama runner (0.48 and earlier): its address and model move
    into the Ollama preset, and a panel that ran Ollama keeps running it."""
    data = normalised({})
    row = next(p for p in data["list"] if p["id"] == "ollama")
    url = (ollama_url or "").strip().rstrip("/")
    if url:
        row["base_url"] = url if url.endswith("/v1") else url + "/v1"
    row["model"] = (ollama_model or "").strip()
    if runner == "ollama":
        data["active"] = "ollama"
    return data


def find(data: dict, pid: str | None = None) -> dict | None:
    want = pid or data.get("active")
    return next((p for p in data["list"] if p["id"] == want), None)


def where_kept() -> str:
    try:
        said = keys.where()["message"]
    except keys.SecretsError as err:
        return f"Keys cannot be used right now: {err}"
    return f"{said} A key is sent only to the address of its own provider."


def key_set(pid: str, value: str) -> None:
    if not PLAIN_ID.match(pid):
        raise ProviderError(f"{pid!r} is not a provider id.")
    value = value.strip()
    if not value or any(c.isspace() for c in value) or len(value) > 4096:
        raise ProviderError("That does not look like a key.")
    try:
        keys.put(key_ref(pid), value)
    except keys.SecretsError as err:
        raise ProviderError(f"The key was not saved: {err}") from None


def key_clear(pid: str) -> None:
    if not PLAIN_ID.match(pid):
        raise ProviderError(f"{pid!r} is not a provider id.")
    try:
        keys.delete(key_ref(pid))
    except keys.SecretsError as err:
        raise ProviderError(f"The key was not removed: {err}") from None


def key(pid: str) -> str:
    try:
        return keys.get(key_ref(pid)) or ""
    except keys.SecretsError as err:
        raise ProviderError(f"The saved key cannot be opened: {err}") from None


def key_views(data: dict) -> list[dict]:
    out = []
    for p in data["list"]:
        try:
            (present, last4), error = keys.summary(key_ref(p["id"])), None
        except keys.SecretsError as err:
            present, last4, error = False, "", f"The saved key cannot be opened: {err}"
        out.append({"id": p["id"], "present": present, "last4": last4 or None, **({"error": error} if error else {})})
    return out


def _usable(p: dict) -> tuple[str, str]:
    base = p.get("base_url") or ""
    if not base or not _allowed(base, _local(p)):
        raise ProviderError(f"{p['name']} has no usable address; set it in {WHERE}.")
    found = key(p["id"])
    if found and not base.startswith("https://") and not loopback(base):
        raise ProviderError(f"FormRef sends {p['name']}'s key only over https or to this device; change the address to https://.")
    return base, found


def _legacy_zen(p: dict) -> bool:
    return p["id"] == "opencode-zen" and p.get("base_url") == OPENCODE_LEGACY


async def _request(p: dict, method: str, path: str, body: dict | None = None, timeout: float = 180.0) -> dict:
    base, found = _usable(p)
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": f"formref/{VERSION}"}
    if p["id"] == "anthropic" or path.endswith("/messages"):
        headers["anthropic-version"] = ANTHROPIC_VERSION
    if found:
        if p["id"] == "anthropic":
            headers["x-api-key"] = found
        else:
            headers["Authorization"] = f"Bearer {found}"
            if path == OPENCODE_MESSAGES:
                headers["x-api-key"] = found
    url = path if path.startswith("https://") else base + path
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout), trust_env=not loopback(base), follow_redirects=False) as client:
            response = await client.request(method, url, headers=headers, json=body)
    except httpx.HTTPError as exc:
        raise ProviderError(f"{p['name']} could not be reached: {type(exc).__name__}") from None
    if response.status_code >= 400:
        try:
            err = response.json().get("error")
            message = err.get("message") if isinstance(err, dict) else err
        except ValueError:
            message = None
        said = str(message or response.text[:240])
        raise ProviderError(f"{p['name']} answered {response.status_code}: {said.replace(found, '[key]') if found else said}")
    try:
        return response.json()
    except ValueError:
        raise ProviderError(f"{p['name']} answered with something that is not JSON.") from None


_models: dict[str, list[dict]] = {}


def _says_anthropic(entry: dict) -> bool:
    api = entry.get("api")
    if entry.get("recommended_api") == "messages" or (isinstance(api, dict) and "messages" in api):
        return True
    return any("anthropic" in str(entry.get(k) or "").lower() for k in ("owned_by", "provider", "type", "format"))


async def models(p: dict) -> list[dict]:
    path = OPENCODE_MODELS if p["id"] == "opencode-zen" and not _legacy_zen(p) else "/models"
    body = await _request(p, "GET", path, timeout=20.0)
    rows = (body.get("data") or body.get("models") or []) if isinstance(body, dict) else []
    out: dict[str, dict] = {}
    for m in rows if isinstance(rows, list) else []:
        if not isinstance(m, dict):
            continue
        mid = str(m.get("id") or m.get("name") or "").removeprefix("models/")
        if mid:
            out[mid] = {"id": mid, "messages": p["id"] == "anthropic" or _says_anthropic(m)}
    listed = sorted(out.values(), key=lambda m: m["id"])
    _models[p["base_url"]] = listed
    return listed


async def wire(p: dict, model: str) -> str:
    if p["id"] == "anthropic":
        return "messages"
    if p["id"] != "opencode-zen":
        return "chat-completions"
    if model.startswith("gpt-"):
        return "responses"
    listed = _models.get(p["base_url"])
    if listed is None:
        try:
            listed = await models(p)
        except ProviderError:
            listed = []
    return "messages" if any(m["id"] == model and m["messages"] for m in listed) else "chat-completions"


def _args(raw: object) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(str(raw or "{}"))
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


class Conversation:
    """One Agent panel turn with a provider: step() asks the model, answer() hands back what the tools said."""

    def __init__(self, p: dict, system: str, question: str, tools: list[dict]) -> None:
        if not p.get("model"):
            raise ProviderError(f"Choose a model for {p['name']} in {WHERE} first.")
        self.p = p
        self.system = system
        self.question = question
        self.tool_specs = tools
        self.wire = ""
        self.items: list[dict] = []
        self.tools: list[dict] = []

    async def _begin(self) -> None:
        self.wire = await wire(self.p, self.p["model"])
        specs = self.tool_specs
        if self.wire == "chat-completions":
            self.tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["schema"]}} for t in specs]
            self.items = [{"role": "system", "content": self.system}]
        elif self.wire == "responses":
            self.tools = [{"type": "function", "name": t["name"], "description": t["description"], "parameters": t["schema"]} for t in specs]
        else:
            self.tools = [{"name": t["name"], "description": t["description"], "input_schema": t["schema"]} for t in specs]
        self.items.append({"role": "user", "content": self.question})

    async def step(self) -> tuple[str, list[dict]]:
        if not self.wire:
            await self._begin()
        p = self.p
        if self.wire == "chat-completions":
            reply = await _request(p, "POST", "/chat/completions", {"model": p["model"], "messages": self.items, "tools": self.tools})
            message = ((reply.get("choices") or [{}])[0]).get("message")
            if not isinstance(message, dict):
                raise ProviderError(f"{p['name']} gave no answer.")
            self.items.append(message)
            calls = [{"id": c.get("id"), "name": (c.get("function") or {}).get("name"), "args": _args((c.get("function") or {}).get("arguments"))} for c in message.get("tool_calls") or []]
            return str(message.get("content") or ""), [c for c in calls if c["id"] and c["name"]]
        if self.wire == "responses":
            reply = await _request(p, "POST", "/responses", {"model": p["model"], "instructions": self.system, "input": self.items, "tools": self.tools})
            output = [o for o in reply.get("output") or [] if isinstance(o, dict)]
            self.items.extend(output)
            calls = [{"id": o.get("call_id"), "name": o.get("name"), "args": _args(o.get("arguments"))} for o in output if o.get("type") == "function_call"]
            text = "\n".join(c.get("text", "") for o in output if o.get("type") == "message" for c in o.get("content") or [] if isinstance(c, dict))
            return text, [c for c in calls if c["id"] and c["name"]]
        path = OPENCODE_MESSAGES if p["id"] == "opencode-zen" and not _legacy_zen(p) else "/messages"
        reply = await _request(p, "POST", path, {"model": p["model"], "max_tokens": MAX_TOKENS, "system": self.system, "messages": self.items, "tools": self.tools})
        content = [c for c in reply.get("content") or [] if isinstance(c, dict)]
        self.items.append({"role": "assistant", "content": content})
        calls = [{"id": c.get("id"), "name": c.get("name"), "args": c.get("input") or {}} for c in content if c.get("type") == "tool_use"]
        text = "\n".join(c.get("text", "") for c in content if c.get("type") == "text")
        return text, [c for c in calls if c["id"] and c["name"]]

    def answer(self, results: list[tuple[dict, str]]) -> None:
        if self.wire == "chat-completions":
            self.items.extend({"role": "tool", "tool_call_id": c["id"], "content": text} for c, text in results)
        elif self.wire == "responses":
            self.items.extend({"type": "function_call_output", "call_id": c["id"], "output": text} for c, text in results)
        else:
            self.items.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": c["id"], "content": text} for c, text in results]})
