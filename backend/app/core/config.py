from dataclasses import dataclass
import os
import sys
from pathlib import Path

ROOT = Path(os.environ["FORMREF_ROOT"]).resolve() if os.environ.get("FORMREF_ROOT") else Path(getattr(sys, "_MEIPASS", "")).resolve() if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[3]
VERSION = "0.50.1"
NOTICES_NAME = "THIRD-PARTY-NOTICES.txt"


def notices_path() -> Path:
    """The full third-party licence texts: beside the frozen engine's files, or at the repository root from source."""
    return ROOT / NOTICES_NAME

@dataclass(frozen=True)
class Settings:
    data_dir: Path
    engine_path: Path
    max_upload_bytes: int = 64 * 1024 * 1024
    max_archive_bytes: int = 256 * 1024 * 1024
    max_model_bytes: int = 256 * 1024 * 1024
    max_image_pixels: int = 64_000_000
    max_export_pixels: int = 32_000_000
    max_export_edge: int = 8192

settings = Settings(
    data_dir=Path(os.environ.get("FORMREF_DATA_DIR", str(Path.home() / ".formref" / "data"))).expanduser().resolve(),
    engine_path=Path(os.environ.get("FORMREF_ENGINE_PATH", str(ROOT / "native" / "formref-core" / "target" / "release" / ("formref-core.exe" if os.name == "nt" else "formref-core")))).expanduser().resolve(),
)
