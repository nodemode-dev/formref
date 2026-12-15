"""What FormRef for Android cannot do, in one place (CONTRACTS.md C5). The engine runs there through Chaquopy; packages
with no Android build are left out of the APK, and each feature that needs one checks available() and answers
"Not available on Android" in FormRef's own words. The board, pictures, notes, drawing, exports to PNG and .formref,
saving and reopening all work.

Three of those features run in the window instead, loaded only on Android and only when first used: PDF pages and PDF
text with pdf.js, the U2Net and IS-Net background models with ONNX Runtime Web, and SVG pictures drawn for exports with
resvg's WebAssembly build. The engine takes their results through routers/android_window.py. What is left here has
no window-side replacement."""

import importlib.util
import os

from fastapi import HTTPException

PACKAGES = {
    "onnxruntime": "Click to select (SAM 2.1) background removal",
    "pypdfium2": "PDF export",
    "resvg_py": "SVG pictures the window has not drawn yet",
}
WINDOW_BROKEN = "The window sent something the engine cannot use. Reload FormRef and try again."
TERMINAL = ("FormRef for Android has no terminal of its own. Claude Code, Codex, OpenCode and Grok Build run in Termux: "
            "the Termux tab of the dock lists the ones it finds there and starts them.")
PROGRAMS = ("Not available on Android: Claude Code, Codex and Cursor run as programs on a computer. "
            "In the Agent panel choose Model provider instead, or start an agent in Termux from the dock.")


class NotOnAndroid(RuntimeError):
    pass


def on_android() -> bool:
    return os.environ.get("FORMREF_PLATFORM") == "android"


def available(package: str) -> bool:
    try:
        return importlib.util.find_spec(package) is not None
    except (ImportError, ValueError):
        return False


def need(package: str) -> None:
    """Raises NotOnAndroid when this Android build has no `package`; on a computer a missing package keeps its own message."""
    if on_android() and not available(package):
        raise NotOnAndroid(f"Not available on Android: {PACKAGES.get(package, package)} need a package that has no Android build. "
                           "Open the board in FormRef on a computer for this.")


def missing() -> list[dict]:
    return [{"package": name, "features": what} for name, what in PACKAGES.items() if not available(name)]


def refuse(message: str) -> None:
    if on_android():
        raise HTTPException(status_code=501, detail=message)
