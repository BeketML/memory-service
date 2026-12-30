from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from src.services.delete import delete_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session_route(session_id: str) -> Response:
    try:
        await delete_session(session_id)
    except Exception as exc:
        logger.exception("Failed to delete session %s: %s", session_id, exc)
        raise HTTPException(status_code=503, detail="Deletion is not complete, retry") from exc
    return Response(status_code=204)
