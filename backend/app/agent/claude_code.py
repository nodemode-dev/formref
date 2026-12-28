import os
import secrets
import threading
import time
from pathlib import Path

from ..core import android
from ..core.config import ROOT, settings
from . import agent_extra, agent_lookup, terminal
from .service import TOKEN_FOLDER, agents

agent_extra.register(agent_lookup)
FILES: dict[str, list[Path]] = {}
BESIDE = ".formref-tab"
PASTE = ("\x1b[200~", "\x1b[201~")

OVERRIDES = {kind: (f"FORMREF_{kind.upper()}_BIN",) for kind in agent_extra.TITLES}
SETTINGS = {kind: f"{kind}_bin" for kind in agent_extra.TITLES}
OTHERWISE = {kind: "give its path in the Agent panel" for kind in SETTINGS}
NOTE =("You are Claude Code running in the terminal dock inside FormRef, the reference board app open on this computer. "
        "Work on boards with the formref_tab MCP server's tools: start with list_boards or get_board to learn ids, "
        "and use get_board_image to look at the board before and after a change. They act on the board open in the window, "
        "the person sees every change happen, and each change is one undo step. Respect locked items.")
_cache: dict = {"at": 0.0, "value": None}


def _pref(key: str) -> str:
    value = agents.settings().get(key)
    return value.strip() if isinstance(value, str) else ""


def setting(kind: str) -> str | None:
    return _pref(SETTINGS[kind]) if kind in SETTINGS else None


def child_env(path: str | None = None, extra: dict | None = None) -> dict:
    return agent_lookup.child_env(path, base=terminal.base_env(), extra=extra, front=[] if os.name == "nt" else [ROOT], shell_timeout=10.0)


def located(kind: str, fresh: bool = False) -> agent_lookup.Found:
    if android.on_android():
        return agent_lookup.Found(kind, agent_lookup.PROGRAMS[kind]["title"])
    found = agent_lookup.find(kind, setting=setting(kind), override_vars=OVERRIDES.get(kind, ()), shell_timeout=10.0, fresh=fresh)
    return agent_lookup.check(found, child_env(found.path), 15.0, fresh)


def said(found: agent_lookup.Found) -> str:
    return agent_lookup.sentence(found, agent_lookup.install(found.program), OTHERWISE.get(found.program, ""))


def _runnable(path: str) -> bool:
    p = Path(path).expanduser()
    return p.is_file() and os.access(p, os.X_OK)


def cli() -> str | None:
    return located("claude").path


def info(fresh: bool = False) -> dict:
    if not fresh and _cache["value"] is not None and time.time() - _cache["at"] < 60:
        return _cache["value"]
    _cache["value"], _cache["at"] = agent_lookup.answer(located("claude", fresh), agent_lookup.install("claude"), OTHERWISE["claude"]), time.time()
    if android.on_android():
        _cache["value"]["said"] = android.TERMINAL
    return _cache["value"]


def issue() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    path = agents.token_file(token, {"mcpServers": {"formref_tab": {"type": "http", "url": terminal.API_URL + "/mcp", "headers": {"x-formref-inapp": token}}}})
    agents.tokens.add(token)
    return token, path


def revoke(token: str) -> None:
    agents.revoke(token)
    for gone in FILES.pop(token, []):
        try:
            gone.unlink()
            if gone.parent.name == BESIDE:
                gone.parent.rmdir()
        except OSError:
            pass


def _private_file(path: Path, text: str) -> Path:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def note_file(token: str, text: str = NOTE) -> str:
    folder = settings.data_dir / TOKEN_FOLDER
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = _private_file(folder / f"note-{secrets.token_hex(8)}.txt", text)
    FILES.setdefault(token, []).append(path)
    return str(path)


def spaced(word: str) -> bool:
    return any(c in word for c in " \t")


def plain(path: str) -> str:
    return agent_lookup.short_name(path) if spaced(path) else path


def beside(folder: Path, token: str, *paths: str) -> list[str]:
    home = folder / BESIDE
    home.mkdir(mode=0o700, exist_ok=True)
    out = []
    for path in paths:
        source = Path(path) if Path(path).is_absolute() else folder / path
        copy = _private_file(home / f"{secrets.token_hex(8)}{source.suffix}", source.read_text(encoding="utf-8"))
        FILES.setdefault(token, []).append(copy)
        out.append(os.path.join(BESIDE, copy.name))
    return out


def windows_words(path: str, mcp_file: str, token: str, folder: Path, text: str = NOTE) -> tuple[str, str, str]:
    note = note_file(token, text)
    path, mcp_file, note = plain(path), plain(mcp_file), plain(note)
    if spaced(mcp_file) or spaced(note):
        mcp_file, note = beside(folder, token, mcp_file, note)
    return path, mcp_file, note


def type_when_ready(session: terminal.Session, text: str, limit: float = 45.0) -> None:
    def wait() -> None:
        started, seen, still = time.time(), "", 0.0
        while session.alive and time.time() - started < limit:
            time.sleep(0.3)
            now = session.scrollback()[-2000:]
            still = still + 0.3 if now and now == seen else 0.0
            seen = now
            if still >= 1.5:
                terminal.write(session.id, PASTE[0] + text + PASTE[1] + "\r")
                return
    threading.Thread(target=wait, name=f"first-message-{session.id}", daemon=True).start()


def workdir() -> Path:
    raw = _pref("claude_folder") or os.environ.get("FORMREF_AGENT_DIR", "").strip()
    folder = Path(raw).expanduser() if raw else settings.data_dir / "Agent"
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise ValueError(f"Claude Code cannot start in {folder}: {e.strerror or e}. Choose another folder in the Agent panel.") from None
    return folder


def argv(path: str, prompt: str | None, resume: str | None, mcp_file: str, note: str | None = None) -> list[str]:
    cmd = [path, "--mcp-config", mcp_file, "--allowedTools", "mcp__formref_tab"] + (["--append-system-prompt-file", note] if note else ["--append-system-prompt", NOTE])
    if resume:
        cmd += ["--resume", resume]
    if prompt:
        cmd.append(prompt)
    return agent_lookup.start_argv(cmd)


def launch(path: str, prompt: str | None, resume: str | None, mcp_file: str, token: str, folder: Path) -> tuple[list[str], str | None]:
    try:
        return argv(path, prompt, resume, mcp_file), None
    except agent_lookup.CommandLineRefused:
        if not agent_lookup.windows():
            raise
    path, mcp_file, note = windows_words(path, mcp_file, token, folder)
    try:
        return argv(path, prompt, resume, mcp_file, note), None
    except agent_lookup.CommandLineRefused:
        if not prompt:
            raise
    return argv(path, None, resume, mcp_file, note), prompt


def status() -> dict:
    tab = next((s.describe() for s in terminal.SESSIONS.values() if s.kind == "claude"), None)
    chosen = _pref("claude_bin")
    note = f"{chosen} is not a program FormRef can run, so it uses the one found on this computer." if chosen and not _runnable(chosen) else ""
    return info(fresh=True) | {"folder": str(workdir()), "terminal": tab, "binNote": note, "firstMessage": _pref("claude_first_message")}


def open_tab(prompt: str | None = None, cols: int | None = None, rows: int | None = None, fresh: bool = False, resume: str | None = None) -> dict:
    running = next((s for s in terminal.SESSIONS.values() if s.kind == "claude" and s.alive), None)
    if running is not None and not fresh and not resume:
        if prompt:
            terminal.write(running.id, prompt + "\r")
        return running.describe()
    found = info(fresh=True)
    if not found["installed"]:
        raise ValueError(found["said"])
    prompt = prompt or _pref("claude_first_message") or None
    title = "Claude Code (resumed)" if resume else "Claude Code"
    token, mcp_file = issue()
    try:
        folder = workdir()
        cmd, later = launch(found["path"], prompt, resume, mcp_file, token, folder)
        session = terminal.open_session(str(folder), cols or 100, rows or 30, title, cmd, child_env(found["path"]), "claude")
    except BaseException:
        revoke(token)
        raise
    session.on_close.append(lambda: revoke(token))
    if later:
        type_when_ready(session, later)
    return session.describe()
