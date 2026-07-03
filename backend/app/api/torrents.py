from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel

router = APIRouter(prefix="/api/torrents", tags=["torrents"])


class AddMagnet(BaseModel):
    magnet: str
    save_path: str | None = None


class FilePriorities(BaseModel):
    priorities: list[int]


class TorrentOptions(BaseModel):
    sequential: bool | None = None
    download_limit_kib: int | None = None
    upload_limit_kib: int | None = None
    auto_repair: bool | None = None


def _state(request: Request):
    return request.app.state.app


def _get_or_404(state, ih: str):
    try:
        return state.tm.get(ih)
    except KeyError:
        raise HTTPException(status_code=404, detail="torrent not found")


@router.get("")
def list_torrents(request: Request):
    state = _state(request)
    return state.snapshot()


@router.post("")
def add_magnet(body: AddMagnet, request: Request):
    state = _state(request)
    if not body.magnet.startswith("magnet:"):
        raise HTTPException(status_code=400, detail="not a magnet link")
    try:
        ih = state.tm.add_magnet(body.magnet, body.save_path)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"infohash": ih}


@router.post("/file")
async def add_torrent_file(file: UploadFile, request: Request):
    state = _state(request)
    data = await file.read()
    try:
        ih = state.tm.add_torrent_bytes(data)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=f"invalid .torrent file: {e}")
    return {"infohash": ih}


@router.get("/{ih}")
def details(ih: str, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    return state.tm.details(ih)


@router.post("/{ih}/pause")
def pause(ih: str, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    state.tm.pause(ih)
    return {"ok": True}


@router.post("/{ih}/resume")
def resume(ih: str, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    state.tm.resume(ih)
    return {"ok": True}


@router.post("/{ih}/recheck")
def recheck(ih: str, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    state.tm.recheck(ih)
    return {"ok": True}


@router.post("/{ih}/reannounce")
def reannounce(ih: str, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    state.tm.reannounce(ih)
    return {"ok": True}


@router.delete("/{ih}")
def remove(ih: str, request: Request, delete_files: bool = False):
    state = _state(request)
    _get_or_404(state, ih)
    state.tm.remove(ih, delete_files)
    return {"ok": True}


@router.post("/{ih}/files")
def set_file_priorities(ih: str, body: FilePriorities, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    state.tm.set_file_priorities(ih, body.priorities)
    return {"ok": True}


@router.post("/{ih}/options")
def set_options(ih: str, body: TorrentOptions, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    state.tm.set_options(
        ih,
        sequential=body.sequential,
        download_limit_kib=body.download_limit_kib,
        upload_limit_kib=body.upload_limit_kib,
    )
    if body.auto_repair is not None:
        state.monitor.set_auto_repair(ih, body.auto_repair)
    return {"ok": True}


@router.post("/{ih}/repair")
def force_repair(ih: str, request: Request):
    state = _state(request)
    _get_or_404(state, ih)
    state.monitor.force_repair(ih)
    return {"ok": True}
