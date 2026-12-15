import io
import warnings
import xml.etree.ElementTree as ET
from PIL import Image
from . import android
from .config import settings
from .store import store


def raster_path(asset_id):
    """Where the window's drawing of an SVG asset is kept on Android (resvg's WebAssembly build draws it there)."""
    store.asset_info(asset_id)
    return store.assets_dir / "raster" / f"{asset_id}.png"


def _svg_size(asset_id):
    info, data = store.asset_bytes(asset_id)
    if info["mime"] != "image/svg+xml":
        raise ValueError(android.WINDOW_BROKEN)
    return store.check_svg(data)


def raster_state(asset_id):
    """The size the window draws an SVG asset at, and whether that drawing is kept already."""
    width, height = _svg_size(asset_id)
    return {"asset_id": asset_id, "width": width, "height": height, "ready": raster_path(asset_id).is_file()}


def keep_raster(asset_id, png):
    """Keeps the window's PNG of an SVG asset at the size resvg_py would draw it (a drawing a pixel off is resized)."""
    width, height = _svg_size(asset_id)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(png)) as image:
                if image.format != "PNG" or image.width * image.height > settings.max_image_pixels:
                    raise ValueError(android.WINDOW_BROKEN)
                if image.size != (width, height):
                    output = io.BytesIO()
                    image.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS).save(output, "PNG")
                    png = output.getvalue()
    except (OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError(android.WINDOW_BROKEN) from exc
    path = raster_path(asset_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    store.atomic_write(path, png)
    return {"asset_id": asset_id, "width": width, "height": height, "ready": True}


def svg_png(data, asset_id=None):
    """A checked SVG (no external references, see store.check_svg) as PNG at its own size, drawn by resvg, which needs no system library."""
    if asset_id and android.on_android() and not android.available("resvg_py"):
        path = raster_path(asset_id)
        if path.is_file():
            return path.read_bytes()
    android.need("resvg_py")
    import resvg_py
    width, height = store.check_svg(data)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = ET.tostring(ET.fromstring(data), encoding="unicode")
    try:
        return bytes(resvg_py.svg_to_bytes(svg_string=text, width=width, height=height))
    except Exception as exc:
        raise ValueError("Registered image cannot be decoded.") from exc


def original_image(asset_id):
    info, data = store.asset_bytes(asset_id)
    if not info["mime"].startswith("image/"):
        raise ValueError("Referenced asset is not an image.")
    if info["mime"] == "image/svg+xml":
        data = svg_png(data, asset_id)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.width * image.height > settings.max_image_pixels:
                    raise ValueError("Image exceeds the 64 megapixel limit.")
                image.seek(0)
                return image.convert("RGBA")
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Image exceeds the 64 megapixel limit.") from exc
    except (OSError, SyntaxError) as exc:
        raise ValueError("Registered image cannot be decoded.") from exc


PREVIEW_EDGES = (256, 512, 1024, 2048)


def preview(asset_id: str, edge: int) -> bytes | None:
    """A WebP no longer than `edge` on its long side, resampled with Lanczos and cached beside the asset; None when the original should be served (SVG, animated, or already that small)."""
    info = store.asset_info(asset_id)
    if edge not in PREVIEW_EDGES or not info.get("mime", "").startswith("image/") or info["mime"] in {"image/svg+xml", "image/gif"}:
        return None
    width, height = int(info.get("width") or 0), int(info.get("height") or 0)
    if width and height and max(width, height) <= edge:
        return None
    cache = store.assets_dir / "previews" / f"{asset_id}_{edge}.webp"
    if cache.is_file():
        return cache.read_bytes()
    _, data = store.asset_bytes(asset_id)
    with Image.open(io.BytesIO(data)) as probe:
        if getattr(probe, "n_frames", 1) > 1:
            return None
    image = original_image(asset_id)
    if max(image.size) <= edge:
        return None
    image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    image.save(out, "WEBP", quality=88, method=4)
    cache.parent.mkdir(parents=True, exist_ok=True)
    with store.lock:
        store.atomic_write(cache, out.getvalue())
    return out.getvalue()
