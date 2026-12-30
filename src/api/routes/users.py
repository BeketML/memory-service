from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from src.services.delete import delete_user

logger = logging.getLogger(__name__)
router = APIRouter()


@router.delete("/users/{user_id}", status_code=204)
async def delete_user_route(user_id: str) -> Response:
    try:
        await delete_user(user_id)
    except Exception as exc:
        logger.exception("Failed to delete user %s: %s", user_id, exc)
        raise HTTPException(status_code=503, detail="Deletion is not complete, retry") from exc
    return Response(status_code=204)
