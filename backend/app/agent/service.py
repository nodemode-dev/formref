import asyncio
import ipaddress
import json
import os
import re
import secrets
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from ..core import android, seal
from ..core.config import ROOT, settings
from ..core.store import store
from . import agent_lookup, providers, runners

API_URL = os.environ.get("FORMREF_API_URL", "http://127.0.0.1:8320").rstrip("/")
DEFAULTS = {"runner": "claude", "ollama_url": "http://127.0.0.1:11434", "ollama_model": "", "outside_agents": False, "model": "", "confirm_changes": True, "claude_folder": "", "claude_bin": "", "claude_first_message": "", "codex_bin": "", "cursor_bin": "", "antigravity_bin": "", "grok_bin": "", "opencode_bin": "", "ollama_bin": ""}
MAX_STEPS = 12
SNAPSHOT_KEYS = ("items", "connections", "settings", "title", "background")
BULK = 10
CONFIRM_SECONDS = 300
MOVES = {"transform": "Move or resize", "pack": "Pack", "sort": "Sort and lay out", "distribute": "Distribute", "align": "Align", "snap": "Snap", "normalize": "Resize"}
TOKEN_FOLDER = "AgentTokens"
ASKED = tuple((method, re.compile(pattern), words) for method, pattern, words in (
    ("POST", r"/api/boards", "create a board"),
    ("POST", r"/api/boards/[^/]+/commands", "change a board"),
    ("POST", r"/api/boards/[^/]+/(undo|redo)", "undo or redo a change on a board"),
    ("POST", r"/api/boards/[^/]+/background", "change a board's background"),
    ("POST", r"/api/boards/[^/]+/items/.+", "change an item on a board"),
    ("POST", r"/api/assets", "add a picture or a file"),
    ("POST", r"/api/capture", "capture a web page"),
    ("POST", r"/api/models/[^/]+/download", "download a model"),
    ("POST", r"/api/templates/[^/]+/use", "create a board from a template"),
    ("POST", r"/api/trash/.+/restore", "restore something from the trash"),
    ("POST", r"/api/commands/[^/]+/run", "run a FormRef command"),
    ("PUT", r"/api/session", "change which boards are open"),
))
ANSWERS = ("deny", "always")


def asked(method: str, path: str) -> str:
    return next((words for m, pattern, words in ASKED if m == method and pattern.fullmatch(path)), "make a change")


def loopback_url(value) -> bool:
    if not isinstance(value, str) or value != value.strip() or "\\" in value or any(ord(c) < 33 for c in value):
        return False
    try:
        parts = urlsplit(value)
        parts.port
    except ValueError:
        return False
    if parts.scheme != "http" or parts.username is not None or parts.password is not None or not parts.hostname:
        return False
    if parts.hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(parts.hostname).is_loopback
    except ValueError:
        return False


def _agent_folder() -> Path:
    from .programs import workdir

    return workdir()


class Agents:
    def __init__(self):
        self.tokens: set[str] = set()
        self.turns: dict[str, dict] = {}
        self.processes: dict[str, asyncio.subprocess.Process] = {}
        self.stopped: set[str] = set()
        self.cli_turns = 0
        self.cli_active: list[str] = []
        self.token_files: dict[str, Path] = {}
        self.refusals = 0
        self.refusal: dict = {}
        self.token_turn: dict[str, str] = {}
        self.queues: dict[str, asyncio.Queue] = {}
        self.pending: dict[str, dict] = {}
        self.approved: set[str] = set()

    @property
    def path(self):
        return settings.data_dir / "agent.json"

    def stored(self) -> dict:
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        return saved if isinstance(saved, dict) else {}

    def settings(self) -> dict:
        found = seal.effective(self.stored())
        out = {**DEFAULTS, **{k: v for k, v in found.items() if k in DEFAULTS}, "seal": found["seal"], "seal_broken": found["seal_broken"]}
        if not loopback_url(out["ollama_url"]):
            out["ollama_url"] = DEFAULTS["ollama_url"]
        return out

    def token_file(self, token: str, body: dict) -> str:
        folder = settings.data_dir / TOKEN_FOLDER
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = folder / f"mcp-{secrets.token_hex(8)}.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(body))
        self.token_files[token] = path
        return str(path)

    def revoke(self, token: str) -> None:
        self.tokens.discard(token)
        path = self.token_files.pop(token, None)
        if path is not None:
            try:
                path.unlink()
            except OSError:
                pass

    def providers(self) -> dict:
        stored = self.stored()
        if isinstance(stored.get("providers"), dict):
            return providers.normalised(stored["providers"])
        found = self.settings()
        data = providers.from_ollama(found["ollama_url"], found["ollama_model"], found["runner"])
        self._write({**stored, "providers": data, **({"runner": "provider"} if found["runner"] == "ollama" else {})})
        return data

    def save_providers(self, raw) -> dict:
        data = providers.normalised(raw)
        providers.check(data)
        self._write({**self.stored(), "providers": data})
        return data

    def _write(self, values: dict) -> None:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        store.atomic_write(self.path, json.dumps(values, indent=1).encode())

    def save(self, patch: dict) -> dict:
        stored = self.stored()
        sealing = any(key in patch for key in seal.SEALED)
        current = {**DEFAULTS, **{k: v for k, v in stored.items() if k in DEFAULTS}}
        if isinstance(stored.get("providers"), dict):
            current["providers"] = stored["providers"]
        if sealing:
            current.update({k: v for k, v in self.settings().items() if k in seal.SEALED})
        for key, value in patch.items():
            if key not in DEFAULTS:
                raise ValueError(f"Unknown agent setting {key}.")
            if key in ("outside_agents", "confirm_changes") and not isinstance(value, bool):
                raise ValueError(f"{key} must be true or false.")
            if key == "runner" and value not in ("claude", "codex", "cursor", "provider", "ollama"):
                raise ValueError("runner must be claude, codex, cursor or provider.")
            if key in ("ollama_url", "ollama_model", "model", "claude_folder", "claude_first_message") + seal.PATHS and not isinstance(value, str):
                raise ValueError(f"{key} must be text.")
            if key == "ollama_url" and not loopback_url(value):
                raise ValueError("ollama_url must be a loopback address.")
            current[key] = value
        if sealing:
            current = seal.sign(current)
        elif seal.FIELD in stored:
            current[seal.FIELD] = stored[seal.FIELD]
        self._write(current)
        return self.settings()

    def allows(self, client: str) -> bool:
        if client in self.tokens:
            return True
        return bool(self.settings()["outside_agents"])

    def refuse(self, agent: str | None, method: str, path: str) -> None:
        name = "".join(c for c in (agent or "") if c.isprintable())[:64].strip()
        self.refusal = {"id": uuid.uuid4().hex, "agent": name, "what": asked(method, path), "answers": list(ANSWERS), "always": "all", "expires": None, "held": False}
        self.refusals += 1

    async def available(self) -> list[dict]:
        rows = []
        for key, spec in runners.CLI.items():
            if android.on_android():
                rows.append({"id": key, "label": spec["label"], "available": False, "path": "", "note": android.PROGRAMS})
                continue
            found = await asyncio.to_thread(runners.located, key)
            runs = found.state == "runs"
            rows.append({"id": key, "label": spec["label"], "available": runs, "path": found.path or "", "note": "" if runs else runners.said(found)})
        chosen = providers.find(self.providers())
        ready = bool(chosen and chosen["model"] and chosen["base_url"])
        note = "" if ready else f"Choose a model for {chosen['name'] if chosen else 'a provider'} under Model provider below."
        rows.append({"id": "provider", "label": "Model provider", "available": ready, "path": f"{chosen['name']} · {chosen['model']}" if ready else "", "note": note})
        return rows

    def snapshot(self, board_id: str) -> dict:
        board = store.get(board_id)["board"]
        return {k: board.get(k) for k in SNAPSHOT_KEYS}

    def undo_turn(self, turn_id: str) -> dict:
        turn = self.turns.get(turn_id)
        if not turn:
            raise ValueError("That turn is no longer known to this session.")
        state = store.get(turn["board_id"])
        for _ in range(100):
            if {k: state["board"].get(k) for k in SNAPSHOT_KEYS} == turn["before"]:
                return {"restored": True, "state": state}
            if not state["can_undo"]:
                break
            state = store.mutate(turn["board_id"], history="undo")
        return {"restored": {k: state["board"].get(k) for k in SNAPSHOT_KEYS} == turn["before"], "state": state}

    def stop(self, turn_id: str) -> bool:
        self.stopped.add(turn_id)
        self._close_pending(turn_id)
        process = self.processes.get(turn_id)
        if process and process.returncode is None:
            process.terminate()
        return True

    def review(self, method: str, path: str, body: bytes) -> str | None:
        """Describe a deletion or bulk move that needs the person's yes, or None."""
        parts = path.strip("/").split("/")
        if parts[:2] != ["api", "boards"] or len(parts) < 3:
            return None
        if method == "DELETE" and len(parts) == 3:
            return "Delete this whole board."
        if method != "POST" or len(parts) != 4 or parts[3] != "commands":
            return None
        try:
            command = json.loads(body or b"{}").get("command")
            items = {item["id"]: item for item in store.get(parts[2])["board"]["items"]}
        except Exception:
            return None
        return self._risky(command, items)

    def _risky(self, command, items: dict) -> str | None:
        if not isinstance(command, dict):
            return None
        kind = command.get("type")
        ids = [i for i in command.get("ids") or [] if isinstance(i, str)] if isinstance(command.get("ids"), list) else []
        if kind == "batch" and isinstance(command.get("commands"), list):
            return " ".join(filter(None, (self._risky(part, items) for part in command["commands"]))) or None
        if kind == "remove" and ids:
            names = [items[i].get("title") or items[i]["kind"] for i in ids[:5] if i in items]
            more = f" and {len(ids) - 5} more" if len(ids) > 5 else ""
            return f"Remove {len(ids)} item{'s' if len(ids) != 1 else ''}: {', '.join(names)}{more}."
        if kind in MOVES and len(ids) >= BULK:
            return f"{MOVES[kind]} {len(ids)} items at once."
        return None

    async def confirm(self, client: str, summary: str) -> bool:
        """Hold a risky write from a panel turn until the person answers in the Agent panel."""
        turn_id = self.token_turn.get(client)
        queue = self.queues.get(turn_id or "")
        if queue is None or turn_id in self.approved or not self.settings()["confirm_changes"]:
            return True
        confirm_id = uuid.uuid4().hex
        future = asyncio.get_running_loop().create_future()
        self.pending[confirm_id] = {"future": future, "turn_id": turn_id}
        await queue.put({"type": "confirm", "id": confirm_id, "summary": summary, "seconds": CONFIRM_SECONDS})
        try:
            return await asyncio.wait_for(future, CONFIRM_SECONDS)
        except asyncio.TimeoutError:
            await queue.put({"type": "confirm_closed", "id": confirm_id, "allowed": False, "reason": "No answer in five minutes, so it was declined."})
            return False
        finally:
            self.pending.pop(confirm_id, None)

    def answer(self, confirm_id: str, allow: bool, whole_turn: bool) -> bool:
        entry = self.pending.get(confirm_id)
        if not entry or entry["future"].done():
            return False
        if allow and whole_turn:
            self.approved.add(entry["turn_id"])
        entry["future"].set_result(allow)
        return True

    def _close_pending(self, turn_id: str):
        for entry in list(self.pending.values()):
            if entry["turn_id"] == turn_id and not entry["future"].done():
                entry["future"].set_result(False)

    async def turn(self, board_id: str, message: str, runner: str):
        config = self.settings()
        runner = runner or config["runner"]
        turn_id = uuid.uuid4().hex
        token = secrets.token_hex(16)
        self.turns[turn_id] = {"board_id": board_id, "before": self.snapshot(board_id), "runner": runner}
        self.tokens.add(token)
        self.token_turn[token] = turn_id
        queue = self.queues[turn_id] = asyncio.Queue()
        prompt = f"The open board id is {board_id}.\n\n{message}"
        yield {"type": "start", "turn_id": turn_id, "runner": runner}

        async def pump():
            try:
                source = self._provider(turn_id, prompt, token, "ollama" if runner == "ollama" else None) if runner in ("provider", "ollama") else self._cli(turn_id, runner, prompt, token, config)
                async for event in source:
                    await queue.put(event)
            except Exception as exc:
                await queue.put({"type": "error", "message": str(exc)})
            finally:
                await queue.put(None)

        task = asyncio.create_task(pump())
        try:
            while (event := await queue.get()) is not None:
                yield event
        finally:
            if not task.done():
                self.stop(turn_id)
                task.cancel()
            self._close_pending(turn_id)
            self.tokens.discard(token)
            self.token_turn.pop(token, None)
            self.queues.pop(turn_id, None)
            self.approved.discard(turn_id)
            self.processes.pop(turn_id, None)
        after = self.snapshot(board_id)
        yield {"type": "done", "turn_id": turn_id, "changed": after != self.turns[turn_id]["before"], "stopped": turn_id in self.stopped}

    async def _cli(self, turn_id, runner, prompt, token, config):
        if android.on_android():
            raise ValueError(android.PROGRAMS)
        found = await asyncio.to_thread(runners.located, runner)
        if found.state != "runs":
            raise ValueError(runners.said(found))
        binary = found.path
        base = {k: v for k, v in os.environ.items() if k != "FORMREF_WINDOW_KEY_STDOUT"}
        env = agent_lookup.child_env(binary, base=base, extra={"FORMREF_API_URL": API_URL, "FORMREF_AGENT_TOKEN": token}, shell_timeout=10.0)
        mcp_file = self.token_file(token, {"mcpServers": {"formref": runners.mcp_server(token, API_URL)}}) if runner == "claude" else ""
        folder = ROOT if runner == "claude" else await asyncio.to_thread(_agent_folder)
        self.cli_turns += 1
        self.cli_active.append(turn_id)
        try:
            cmd = await asyncio.to_thread(runners.launch, runner, binary, prompt, env, config["model"], mcp_file, token, Path(folder))
            piped = runners.piped(runner, prompt)
            process = await asyncio.create_subprocess_exec(*cmd, cwd=str(folder), env=env, stdin=asyncio.subprocess.PIPE if piped else asyncio.subprocess.DEVNULL,
                                                           stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, limit=8 * 1024 * 1024)
            self.processes[turn_id] = process
            if piped:
                try:
                    process.stdin.write(piped.encode("utf-8"))
                    await process.stdin.drain()
                except (BrokenPipeError, ConnectionResetError):
                    pass
                process.stdin.close()
            async for raw in process.stdout:
                for event in runners.parse(runner, raw.decode("utf-8", "replace").strip()):
                    yield event
            code = await process.wait()
            if code and turn_id not in self.stopped:
                tail = (await process.stderr.read()).decode("utf-8", "replace").strip()[-800:]
                yield {"type": "error", "message": f"{runners.CLI[runner]['label']} exited with code {code}. {tail}"}
        finally:
            self.cli_turns -= 1
            self.cli_active.remove(turn_id)
            runners.forget(token)

    async def _provider(self, turn_id, prompt, token, pid=None):
        from .. import mcp_server
        chosen = providers.find(self.providers(), pid)
        if chosen is None:
            raise ValueError("Choose a model provider in the Agent panel first.")
        listed = await mcp_server.mcp.list_tools()
        tools = [{"name": t.name, "description": t.description or "", "schema": t.inputSchema} for t in listed]
        talk = providers.Conversation(chosen, runners.SYSTEM, prompt, tools)
        marker = mcp_server.CLIENT_TOKEN.set(token)
        try:
            for _ in range(MAX_STEPS):
                if turn_id in self.stopped:
                    return
                text, calls = await talk.step()
                if text:
                    yield {"type": "text", "text": text}
                if not calls:
                    return
                results = []
                for call in calls:
                    yield {"type": "tool", "name": call["name"], "args": call["args"], "id": call["id"]}
                    try:
                        result = await mcp_server.mcp.call_tool(call["name"], call["args"])
                        content = result[0] if isinstance(result, tuple) else result
                        said = "\n".join(getattr(part, "text", "") for part in content) if isinstance(content, list) else json.dumps(content, default=str)
                        ok = True
                    except Exception as exc:
                        said, ok = str(exc), False
                    yield {"type": "tool_result", "id": call["id"], "ok": ok, "summary": runners._short(said)}
                    results.append((call, said[:20000]))
                talk.answer(results)
            yield {"type": "error", "message": f"Stopped after {MAX_STEPS} steps."}
        finally:
            mcp_server.CLIENT_TOKEN.reset(marker)


agents = Agents()
