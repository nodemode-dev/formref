import base64
import hashlib
import re
from pathlib import Path

from . import android

INLINE_SCRIPT = re.compile(rb"<script(?P<attrs>[^>]*)>(?P<body>.*?)</script\s*>", re.IGNORECASE | re.DOTALL)
SOURCE_ATTR = re.compile(rb"\ssrc\s*=", re.IGNORECASE)
LOOPBACK_HOST = re.compile(r"(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?")
EMBED_FRAMES = ("https://www.youtube-nocookie.com", "https://player.vimeo.com", "https://open.spotify.com", "https://w.soundcloud.com", "https://maps.google.com", "https://www.google.com", "https://www.openstreetmap.org")
_hashes: dict[Path, tuple[tuple[int, int], tuple[str, ...]]] = {}


def script_hashes(path: Path) -> tuple[str, ...]:
    stat = path.stat()
    stamp = (stat.st_mtime_ns, stat.st_size)
    cached = _hashes.get(path)
    if cached and cached[0] == stamp:
        return cached[1]
    html = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    found = tuple(dict.fromkeys(
        "'sha256-" + base64.b64encode(hashlib.sha256(match.group("body")).digest()).decode() + "'"
        for match in INLINE_SCRIPT.finditer(html)
        if match.group("body") and not SOURCE_ATTR.search(match.group("attrs"))
    ))
    _hashes[path] = (stamp, found)
    return found


def header(path: Path, host: str) -> str:
    sockets = f" ws://{host}" if LOOPBACK_HOST.fullmatch(host) else ""
    # On Android pdf.js, ONNX Runtime Web and resvg run as WebAssembly in the window (core/android.py); on a computer
    # the engine does that work, so the desktop policy stays without it.
    wasm = ("'wasm-unsafe-eval'",) if android.on_android() else ()
    return "; ".join((
        "default-src 'self'",
        "script-src " + " ".join(("'self'",) + wasm + script_hashes(path)),
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "media-src 'self' blob:",
        "font-src 'self'",
        f"connect-src 'self'{sockets} ipc: http://ipc.localhost",
        "frame-src " + " ".join(EMBED_FRAMES),
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'none'",
    ))
