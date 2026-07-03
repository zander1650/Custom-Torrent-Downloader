from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("/{ih}")
def health(ih: str, request: Request):
    state = request.app.state.app
    try:
        state.tm.get(ih)
    except KeyError:
        raise HTTPException(status_code=404, detail="torrent not found")
    return {
        "diagnosis": state.monitor.get_diagnosis(ih),
        "log": state.monitor.get_log(ih),
    }
