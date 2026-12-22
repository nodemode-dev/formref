import ast
import asyncio
import hashlib
import json
import re
from pathlib import Path

from .agent.service import MOVES

BACKEND = Path(__file__).resolve().parent
ROOT = BACKEND.parents[1]
PATH = ROOT / "agents" / "manifest.json"
SHELL = ROOT / "src-tauri" / "tauri.conf.json"
SKILLS = ROOT / ".claude" / "skills"
GATED_TYPES = frozenset({"remove", *MOVES})
DOCK = {"present": True, "positions": ["bottom", "right"], "tabs": ["chat", "terminal", "claude", "codex", "opencode", "grok", "cursor", "antigravity", "ollama"]}
DOCK_FOLDER = ROOT / "frontend" / "src" / "dock"
LOOKUP = ROOT / "backend" / "app" / "agent" / "agent_lookup.py"
LOOKUP_HASHES = {
    "1.0.0": "252ea9bb9419d4990f174f91914f09800497bc69e98f849f5643bbf4217cc3f3",
    "1.0.1": "62667f9b68b7d101e1896ce617240424e33b7e498c560bc79d45f0ab26c77d51",
    "1.1.0": "313fcd40541199c920314516026a0b225aeb4915e9a5dc26bf51d1ba05f1da8e",
    "1.2.0": "83cce4f6826747d70ade7f0340e69602187ca27b8e386e0f913ac06b5bfd911b",
}


def dock_problems() -> list[str]:
    name = "frontend/src/dock"
    try:
        kept = json.loads((DOCK_FOLDER / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError):
        return [f"{name}/MANIFEST.json: missing or unreadable"]
    now = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in DOCK_FOLDER.iterdir() if p.is_file() and p.name != "MANIFEST.json"}
    return [f"{name}/{file}: does not match MANIFEST.json (the shared dock module changes only as a whole new version)" for file in sorted(set(kept) | set(now)) if kept.get(file) != now.get(file)]


def lookup_problems() -> list[str]:
    rel = "backend/app/agent/agent_lookup.py"
    try:
        raw = LOOKUP.read_bytes()
    except OSError:
        return [f"{rel}: missing (the shared finder for the agent programs)"]
    said = re.search(rb'^VERSION = "([^"\r\n]+)"\r?$', raw, re.M)
    version = said.group(1).decode("ascii", "replace") if said else "unknown"
    if LOOKUP_HASHES.get(version) != hashlib.sha256(raw).hexdigest():
        return [f"{rel}: does not match the hash recorded for version {version} (the shared finder changes only as a whole new version)"]
    return []


def _strings(function: ast.AST) -> list[str]:
    docstring = function.body[0].value if isinstance(function.body[0], ast.Expr) and isinstance(function.body[0].value, ast.Constant) else None
    found = []
    for node in ast.walk(function):
        if node is docstring:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.append(node.value)
        elif isinstance(node, ast.JoinedStr):
            found.append("".join(part.value if isinstance(part, ast.Constant) else "{}" for part in node.values))
    return found


def _calls(function: ast.AST) -> set[str]:
    return {node.func.id for node in ast.walk(function) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}


def approval_gated(names: list[str]) -> list[str]:
    """Tools whose calls can wait for the person's Allow: those that send a command type the gate asks about, and those that run a window command."""
    tree = ast.parse((BACKEND / "mcp_server.py").read_text(encoding="utf-8"))
    functions = {node.name: node for node in tree.body if isinstance(node, ast.AsyncFunctionDef)}
    gated = []
    for name in names:
        strings = _strings(functions[name])
        sends_command = "command" in _calls(functions[name]) and GATED_TYPES & set(strings)
        runs_window_command = any(text.startswith("/api/commands/") and text.endswith("/run") for text in strings)
        if sends_command or runs_window_command:
            gated.append(name)
    return gated


def launch() -> dict:
    bins = json.loads(SHELL.read_text(encoding="utf-8"))["bundle"]["externalBin"]
    entry = (BACKEND.parent / "formref_engine.py").read_text(encoding="utf-8")
    words = re.search(r'\(\["(\w+)", "(\w+)"\]', (BACKEND.parent / "engine_start.py").read_text(encoding="utf-8"))
    engine = next((Path(b).name for b in bins if b.endswith("-engine")), None)
    if not engine or not words or "asked = engine_start.prepare()" not in entry or "if asked or " not in entry:
        raise SystemExit("formref: backend/formref_engine.py does not answer the MCP words, or no engine is bundled.")
    return {"binary": engine, "args": list(words.groups())}


def mcp_section() -> dict:
    from . import mcp_server
    tools = asyncio.run(mcp_server.mcp.list_tools())
    names = [tool.name for tool in tools]
    transports = [name for name, present in (("stdio", 'transport="stdio"' in (BACKEND / "mcp_server.py").read_text(encoding="utf-8")), ("http", "streamable_http_app()" in (BACKEND / "main.py").read_text(encoding="utf-8"))) if present]
    return {"tools": names, "read_only": [tool.name for tool in tools if tool.annotations and tool.annotations.readOnlyHint], "approval_gated": approval_gated(names), "transports": transports, "launch": launch()}


def skills_section() -> list[dict]:
    return [{"name": folder.name, "sub_skills": [sub.parent.name for sub in sorted(folder.glob("sub-skills/*/SUB-SKILL.md"))]} for folder in sorted(SKILLS.iterdir()) if (folder / "SKILL.md").is_file()]


def manifest() -> dict:
    return {"format": "form-agent-manifest", "version": 1, "app": "formref", "mcp": mcp_section(), "skills": skills_section(), "dock": DOCK, "extensions": None}


def text() -> str:
    return json.dumps(manifest(), indent=2, ensure_ascii=False) + "\n"
