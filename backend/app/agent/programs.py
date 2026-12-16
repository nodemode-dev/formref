import json
import os
import secrets
import subprocess
import threading
import time
from pathlib import Path

import httpx

from ..core.config import settings
from . import agent_lookup, claude_code, providers, terminal
from .service import agents

REPORTED = ("claude", "codex", "opencode", "grok", "cursor", "antigravity", "ollama")
INSTALL = {kind: agent_lookup.install(kind) for kind in REPORTED}
TITLES = {"codex": "Codex", "opencode": "OpenCode", "grok": "Grok Build", "cursor": "Cursor", "antigravity": "Antigravity", "ollama": "Ollama"}
TAB_ENTRY = "formref_tab"
TOKEN_VAR = "FORMREF_AGENT_TOKEN"
URL_VAR = "FORMREF_MCP_URL"
HEADER = "x-formref-inapp"
FOLDER = "AgentTabs"
TAB_FILES = {"antigravity": Path(".agents") / "mcp_config.json", "grok": Path(".mcp.json"), "opencode": Path("opencode.json")}
OLLAMA_PROBE = 2.0
OLLAMA_WAIT = 15.0
STATUS_SECONDS = 60
_cache: dict = {"at": 0.0, "value": None}


def _claude_signed_in(path: str) -> bool | None:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return True
    try:
        data = json.loads(agent_lookup.run([path, "auth", "status"], claude_code.child_env(path), 15.0).stdout or "")
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return bool(data.get("loggedIn")) if isinstance(data, dict) and "loggedIn" in data else None


def status(fresh: bool = False) -> dict:
    if not fresh and _cache["value"] is not None and time.time() - _cache["at"] < STATUS_SECONDS:
        return _cache["value"]
    out = {}
    for kind in REPORTED:
        found = claude_code.located(kind, fresh)
        signed = _claude_signed_in(found.path) if kind == "claude" and found.state == "runs" else None
        out[kind] = agent_lookup.answer(found, INSTALL[kind], claude_code.OTHERWISE.get(kind, "")) | {"signedIn": signed, "install": INSTALL[kind], "title": found.title}
    address = ollama_entry().get("base_url") or ""
    if address and ollama_answers(address):
        out["ollama"]["server"] = address
        if not out["ollama"]["installed"]:
            out["ollama"]["said"] = f"An Ollama server answers at {address}. Choose Model provider in the Agent panel, then Ollama, to use its models."
    _cache["value"], _cache["at"] = out, time.time()
    return out


def ollama_entry() -> dict:
    return providers.find(agents.providers(), "ollama") or {}


def ollama_answers(address: str) -> bool:
    try:
        with httpx.Client(timeout=OLLAMA_PROBE, trust_env=not providers.loopback(address), follow_redirects=False) as client:
            return client.get(address.rstrip("/") + "/models").status_code == 200
    except httpx.HTTPError:
        return False


def ollama_model(path: str, env: dict) -> str | None:
    chosen = ollama_entry().get("model")
    if chosen:
        return chosen
    try:
        out = agent_lookup.run([path, "list"], env, OLLAMA_WAIT)
    except (OSError, subprocess.SubprocessError, agent_lookup.CommandLineRefused):
        return None
    rows = [line.split()[0] for line in (out.stdout or "").splitlines()[1:] if line.strip()]
    return rows[0] if rows else None


def _private(path: Path, text: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if path.read_text(encoding="utf-8") == text:
            os.chmod(path, 0o600)
            return
    except OSError:
        pass
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.chmod(path, 0o600)


def workdir() -> Path:
    folder = settings.data_dir / FOLDER
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    url = terminal.API_URL + "/mcp"
    _private(folder / ".codex" / "config.toml", f'[mcp_servers.formref_tab]\nurl = "{url}"\nenv_http_headers = {{ "{HEADER}" = "{TOKEN_VAR}" }}\n')
    _private(folder / ".cursor" / "mcp.json", json.dumps({"mcpServers": {"formref_tab": {"url": url, "headers": {HEADER: "${env:" + TOKEN_VAR + "}"}}}}, indent=2) + "\n")
    return folder


def _mcp_file(folder: Path, kind: str) -> Path:
    return folder / TAB_FILES[kind]


class TabFile(OSError):
    pass


def _servers(path: Path, kind: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}") if path.exists() else {}
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        raise TabFile(f"{path} is not an MCP servers file FormRef can read, so it was left alone and the {TITLES[kind]} tab was not opened.")
    return data


def _replace(path: Path, data: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    part = path.with_name(path.name + f".part-{os.getpid()}")
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as handle:
        handle.write(json.dumps(data, indent=2) + "\n")
    os.replace(part, path)


def write_tab_entry(folder: Path, token: str, kind: str) -> None:
    path = _mcp_file(folder, kind)
    url = terminal.API_URL + "/mcp"
    if kind == "opencode":
        _replace(path, {"$schema": "https://opencode.ai/config.json", "mcp": {TAB_ENTRY: {"type": "remote", "url": url, "enabled": True, "headers": {HEADER: token}}}})
        return
    data = _servers(path, kind)
    data.setdefault("mcpServers", {})[TAB_ENTRY] = ({"serverUrl": url} if kind == "antigravity" else {"type": "http", "url": url}) | {"headers": {HEADER: token}}
    _replace(path, data)


def remove_tab_entry(folder: Path, token: str, kind: str) -> None:
    path = _mcp_file(folder, kind)
    section = "mcp" if kind == "opencode" else "mcpServers"
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}") if kind == "opencode" else _servers(path, kind)
        entry = (data.get(section) or {}).get(TAB_ENTRY) if isinstance(data, dict) else None
        if not isinstance(entry, dict) or (entry.get("headers") or {}).get(HEADER) != token:
            return
        if kind == "opencode":
            path.unlink()
            return
        del data[section][TAB_ENTRY]
        _replace(path, data)
    except (OSError, ValueError):
        return


def tab_folder(kind: str) -> Path:
    folder = workdir() / kind / secrets.token_hex(6)
    folder.mkdir(mode=0o700, parents=True)
    return folder


def leave_tab_folder(folder: Path, token: str, kind: str) -> None:
    remove_tab_entry(folder, token, kind)
    path = _mcp_file(folder, kind)
    try:
        if path.exists() and _servers(path, kind) == {"mcpServers": {}}:
            path.unlink()
    except OSError:
        pass
    for emptied in (path.parent, folder):
        try:
            emptied.rmdir()
        except OSError:
            return


def open_tab(kind: str, cols: int = 100, rows: int = 30) -> dict:
    found = claude_code.located(kind)
    if found.state != "runs":
        found = claude_code.located(kind, fresh=True)
    if found.state != "runs":
        raise LookupError(claude_code.said(found))
    if kind == "ollama":
        env = claude_code.child_env(found.path)
        model = ollama_model(found.path, env)
        words = agent_lookup.start_argv([found.path, "run", model] if model else [found.path, "list"])
        return terminal.open_session(str(workdir()), cols, rows, TITLES[kind], words, env, kind).describe()
    filed = kind in TAB_FILES
    folder = tab_folder(kind) if filed else workdir()
    token = secrets.token_urlsafe(32)
    env = claude_code.child_env(found.path, {TOKEN_VAR: token, URL_VAR: terminal.API_URL + "/mcp"})
    argv = agent_lookup.start_argv([found.path])
    agents.tokens.add(token)
    try:
        if filed:
            write_tab_entry(folder, token, kind)
        session = terminal.open_session(str(folder), cols, rows, TITLES[kind], argv, env, kind)
    except BaseException:
        agents.revoke(token)
        if filed:
            leave_tab_folder(folder, token, kind)
        raise
    session.on_close.append(lambda: agents.revoke(token))
    if filed:
        session.on_close.append(lambda: leave_tab_folder(folder, token, kind))
    return session.describe()


NAMES = {"claude": "Claude Code", **TITLES}


def install_argv(kind: str) -> list[str]:
    words = agent_lookup.install_argv(kind)
    if not words:
        raise LookupError(f"FormRef has no install command for {NAMES.get(kind, kind)} on this computer.")
    return words


def _forget_when_done(session: terminal.Session) -> None:
    def wait() -> None:
        while session.alive:
            time.sleep(1.0)
        agent_lookup.forget()
        _cache["value"] = None
        claude_code._cache["value"] = None
    threading.Thread(target=wait, name=f"install-{session.id}", daemon=True).start()


def install_tab(kind: str, cols: int = 100, rows: int = 30) -> dict:
    title = f"Install {NAMES[kind]}"
    running = next((s for s in terminal.SESSIONS.values() if s.kind == "shell" and s.alive and s.title == title), None)
    if running is not None:
        return running.describe()
    line = agent_lookup.install(kind)
    session = terminal.open_session(str(Path.home()), cols, rows, title, install_argv(kind), terminal.base_env(), "shell")
    shown = ("PS> " if agent_lookup.windows() else "$ ") + line + "\r\n"
    session.keep(shown)
    terminal._send(session, shown)
    _forget_when_done(session)
    return session.describe() | {"install": line}
