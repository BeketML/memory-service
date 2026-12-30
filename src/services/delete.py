from __future__ import annotations

import logging

from src.retrieval.qdrant import delete_by_filter
from src.storage.postgres.database import get_session
from src.storage.postgres.repos import sessions as sess_repo
from src.storage.postgres.repos import users as user_repo

logger = logging.getLogger(__name__)


async def delete_session(session_id: str) -> None:
    async with get_session() as session:
        await sess_repo.delete_session(session, session_id)

    # PostgreSQL also deletes the memories that came from the turns of this session
    # (memories.source_turn has ON DELETE CASCADE). The index must do the same.
    await delete_by_filter({"session_id": session_id})

    logger.info("Deleted session %s", session_id)


async def delete_user(user_id: str) -> None:
    async with get_session() as session:
        await user_repo.delete_user(session, user_id)

    # No error handling here: if the index still holds the user's memories, the
    # caller must not get a success. The operation is idempotent, so it can retry.
    await delete_by_filter({"user_id": user_id})

    logger.info("Deleted user %s", user_id)
