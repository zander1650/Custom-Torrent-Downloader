from __future__ import annotations

from fastapi import APIRouter, Request

from ..config import Settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings(request: Request):
    return request.app.state.app.settings


@router.put("")
def put_settings(body: Settings, request: Request):
    request.app.state.app.update_settings(body)
    return body
