"""Finished files on their way out of FormRef for Android: the window writes them here and Android's own sheet copies them on."""
import re
import secrets
import shutil
import time
from collections.abc import AsyncIterator
from pathlib import Path

from .android import WINDOW_BROKEN
from .config import settings

LIMIT = 1024 * 1024 * 1024
NAME_BYTES = 200
KEEP_SECONDS = 24 * 3600
UNSAFE = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]+')
BATCH = re.compile(r"[a-z0-9]{8,32}")


class TooBig(ValueError):
    pass


def root() -> Path:
    return settings.data_dir / "Outbox"


def clear() -> None:
    shutil.rmtree(root(), ignore_errors=True)


def _sweep() -> None:
    old = time.time() - KEEP_SECONDS
    for entry in root().iterdir() if root().is_dir() else ():
        try:
            if entry.stat().st_mtime < old:
                shutil.rmtree(entry, ignore_errors=True)
        except OSError:
            pass


def _cut(text: str, fallback: str, room: int = NAME_BYTES) -> str:
    return text.encode("utf-8", "ignore")[:room].decode("utf-8", "ignore").strip(" .") or fallback


def _file_name(raw: str) -> tuple[str, str]:
    given = Path(UNSAFE.sub("_", raw).strip(" .") or "FormRef file")
    suffix = re.sub(r"[^A-Za-z0-9.]", "", given.suffix)[:16]
    return _cut(given.stem, "FormRef file", NAME_BYTES - len(suffix)), suffix


def _free(home: Path, stem: str, suffix: str) -> Path:
    target, number = home / f"{stem}{suffix}", 2
    while target.exists():
        target, number = home / f"{stem} ({number}){suffix}", number + 1
    return target


async def put(name: str, chunks: AsyncIterator[bytes], batch: str = "", folder: str = "") -> Path:
    """Each file gets a folder of its own, so its name stays; files of one batch share one, named `folder`."""
    if batch and not BATCH.fullmatch(batch):
        raise ValueError(WINDOW_BROKEN)
    _sweep()
    home = root() / (batch or secrets.token_hex(8))
    if folder:
        home = home / _cut(UNSAFE.sub("_", folder), "FormRef")
    home.mkdir(parents=True, exist_ok=True)
    target = _free(home, *_file_name(name))
    size = 0
    try:
        with open(target, "xb") as out:
            async for chunk in chunks:
                size += len(chunk)
                if size > LIMIT:
                    raise TooBig(f"Uploads are limited to {LIMIT // (1024 * 1024)} MiB.")
                out.write(chunk)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target
