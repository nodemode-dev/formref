"""What the window hands the engine on Android, where pdf.js, ONNX Runtime Web and resvg's WebAssembly build do work
the engine does itself on a computer (core/android.py). Every route answers 404 off Android, so the desktop app is
unchanged."""
import asyncio

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from ..core import android, outbox
from ..core.cutout import window_cutouts
from ..core.media import keep_raster, raster_state
from ..core.models import MODELS, PINNED, model_file
from ..core.pdf_pages import MAX_PAGES, window_pages
from ..core.config import settings
from .boards import read_upload

router = APIRouter(prefix="/api/android", tags=["android"])
WINDOW_MODELS = ("object-cutout", "person-cutout", "sharp-cutout")


def _android() -> None:
    if not android.on_android():
        raise HTTPException(status_code=404, detail="Not Found")


@router.get("/models/{name}")
def model_bytes(name: str):
    """A background model's file for ONNX Runtime Web, once downloaded or bundled (U2Net and IS-Net only)."""
    _android()
    owner = next((key for key in WINDOW_MODELS if name in MODELS[key]["files"]), None)
    if name not in PINNED or owner is None:
        raise HTTPException(status_code=404, detail=android.WINDOW_BROKEN)
    path = model_file(name)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Download {MODELS[owner]['name']} first, from Background models in the inspector.")
    return FileResponse(path, media_type="application/octet-stream", headers={"Cache-Control": "no-cache"})


@router.post("/boards/{board_id}/background")
async def background(board_id: str, method: str = Form(...), ids: list[str] = Form(...), files: list[UploadFile] = File(...)):
    _android()
    if len(ids) != len(files) or len(ids) > 50:
        raise HTTPException(status_code=422, detail=android.WINDOW_BROKEN)
    made = [(item_id, await read_upload(file)) for item_id, file in zip(ids, files, strict=True)]
    return await asyncio.to_thread(window_cutouts, board_id, method, made)


@router.post("/boards/{board_id}/items/{item_id}/pdf-pages")
async def pdf_pages(board_id: str, item_id: str, total: int = Form(...), numbers: list[int] = Form(...),
                    widths: list[float] = Form(...), heights: list[float] = Form(...), files: list[UploadFile] = File(...)):
    _android()
    if not len(numbers) == len(widths) == len(heights) == len(files) or len(files) > MAX_PAGES:
        raise HTTPException(status_code=422, detail=android.WINDOW_BROKEN)
    pages = [(number, width, height, await read_upload(file)) for number, width, height, file in zip(numbers, widths, heights, files, strict=True)]
    return await asyncio.to_thread(window_pages, board_id, item_id, total, pages)


@router.get("/assets/{asset_id}/raster")
async def raster(asset_id: str):
    _android()
    return await asyncio.to_thread(raster_state, asset_id)


@router.put("/assets/{asset_id}/raster")
async def raster_keep(asset_id: str, request: Request):
    _android()
    body = await request.body()
    if len(body) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Assets are limited to 64 MiB each.")
    return await asyncio.to_thread(keep_raster, asset_id, body)


@router.post("/outbox")
async def outbox_put(request: Request, name: str = "", batch: str = "", folder: str = ""):
    _android()
    try:
        return {"path": str(await outbox.put(name, request.stream(), batch, folder))}
    except outbox.TooBig as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
