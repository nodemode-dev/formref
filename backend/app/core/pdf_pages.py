"""PDF pages as images: render the pages of a PDF reference into image references laid out beside it (researched wishlist: PureRef and BeeRef cannot show PDFs)."""
import io
import json
import uuid

from . import android
from .config import settings
from .pdf_draw import serialized
from .store import MissingBoard, store

MAX_PAGES = 200


@serialized
def page_items(board_id: str, item_id: str, first: int = 1, last: int = 0, dpi: int = 150) -> dict:
    android.need("pypdfium2")
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise ValueError("PDF pages need the pypdfium2 package; run ./formref install.") from exc
    if not 36 <= dpi <= 600:
        raise ValueError("Resolution is from 36 to 600 dpi.")
    state, item, info, data = _pdf_item(board_id, item_id)
    try:
        document = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise ValueError("The PDF cannot be opened (damaged or password protected).") from exc
    try:
        total = len(document)
        first, last = _range(first, last, total)

        def rendered():
            for number in range(first, last + 1):
                page = document[number - 1]
                width_pt, height_pt = page.get_size()
                scale = dpi / 72
                pixels = width_pt * scale * height_pt * scale
                if pixels > settings.max_image_pixels:
                    scale *= (settings.max_image_pixels / pixels) ** 0.5
                bitmap = page.render(scale=scale)
                image = bitmap.to_pil()
                output = io.BytesIO()
                image.convert("RGB").save(output, "PNG", optimize=False)
                yield number, width_pt, height_pt, output.getvalue()
                page.close()

        items = _laid_out(state, item, info, rendered())
    finally:
        document.close()
    result = store.mutate(board_id, command={"type": "add", "items": items})
    return {**result, "added": [entry["id"] for entry in items], "pages": total}


def _pdf_item(board_id: str, item_id: str):
    state = store.get(board_id)
    item = next((entry for entry in state["board"]["items"] if entry["id"] == item_id), None)
    if item is None:
        raise MissingBoard("That item does not exist on this board.")
    if not item.get("asset_id"):
        raise ValueError("That item has no file.")
    info, data = store.asset_bytes(item["asset_id"])
    if info.get("mime") != "application/pdf" and not data[:5] == b"%PDF-":
        raise ValueError("That file is not a PDF.")
    return state, item, info, data


def _range(first: int, last: int, total: int) -> tuple[int, int]:
    last = total if last <= 0 else min(last, total)
    first = max(1, first)
    if first > last:
        raise ValueError(f"The PDF has {total} pages.")
    if last - first + 1 > MAX_PAGES:
        raise ValueError(f"Choose at most {MAX_PAGES} pages at a time.")
    return first, last


def _laid_out(state: dict, item: dict, info: dict, pages) -> list[dict]:
    """Image items for (page number, width pt, height pt, PNG) pages, in rows beside the PDF."""
    base = (item.get("title") or info.get("name") or "PDF").rsplit(".", 1)[0][:160]
    items, x, y, row = [], item["x"] + item["width"] + 40, item["y"], 0.0
    start_x = x
    z = max([entry["z"] for entry in state["board"]["items"]] + [0]) + 1
    for number, width_pt, height_pt, png in pages:
        asset = store.import_asset(f"{base} p{number}.png", png)
        w, h = width_pt * 96 / 72, height_pt * 96 / 72
        fit = min(1.0, 480 / max(w, h))
        w, h = w * fit, h * fit
        if x > start_x and x + w > start_x + 2400:
            x, y, row = start_x, y + row + 32, 0.0
        items.append({"id": str(uuid.uuid4()), "kind": "image", "x": x, "y": y, "width": w, "height": h, "rotation": 0, "z": z, "opacity": 1, "locked": False, "hidden": False, "group_id": None, "parent_id": None, "title": f"{base} p{number}", "text": "", "color": "#ffffff", "asset_id": asset["id"], "url": "", "data": {"pdf_page": number, "pdf_source": item["asset_id"]}})
        z += 1
        x, row = x + w + 24, max(row, h)
    return items


@serialized
def window_pages(board_id: str, item_id: str, total: int, pages: list[tuple[int, float, float, bytes]]) -> dict:
    """On Android, the same pages drawn in the window by pdf.js (core/android.py), laid out as page_items lays them out."""
    state, item, info, _data = _pdf_item(board_id, item_id)
    if not isinstance(total, int) or total < 1 or not pages:
        raise ValueError(android.WINDOW_BROKEN)
    numbers = [number for number, _w, _h, _png in pages]
    first, last = _range(min(numbers), max(numbers), total)
    if numbers != list(range(first, last + 1)):
        raise ValueError(android.WINDOW_BROKEN)
    for _number, width_pt, height_pt, png in pages:
        if not (0 < width_pt <= 14400 and 0 < height_pt <= 14400) or png[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(android.WINDOW_BROKEN)
    items = _laid_out(state, item, info, pages)
    result = store.mutate(board_id, command={"type": "add", "items": items})
    return {**result, "added": [entry["id"] for entry in items], "pages": total}


MAX_TEXT_PAGES = 2000
MAX_TEXT_CHARS = 2_000_000


@serialized
def pdf_text(asset_id: str) -> list[str]:
    """The text of each page of a PDF asset, for board search; cached beside the asset as JSON. Scanned pages without a text layer give empty strings."""
    cache = store.assets_dir / "text" / f"{asset_id}.json"
    if cache.is_file():
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    android.need("pypdfium2")
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise ValueError("PDF text needs the pypdfium2 package; run ./formref install.") from exc
    info, data = store.asset_bytes(asset_id)
    if info.get("mime") != "application/pdf" and not data[:5] == b"%PDF-":
        raise ValueError("That file is not a PDF.")
    try:
        document = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise ValueError("The PDF cannot be opened (damaged or password protected).") from exc
    pages, used = [], 0
    try:
        for index in range(min(len(document), MAX_TEXT_PAGES)):
            page = document[index]
            textpage = page.get_textpage()
            text = textpage.get_text_range()[: max(0, MAX_TEXT_CHARS - used)]
            used += len(text)
            pages.append(" ".join(text.split()))
            textpage.close()
            page.close()
    finally:
        document.close()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    return pages
