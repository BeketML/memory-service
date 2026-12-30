from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest

from src.services import delete


@pytest.fixture(autouse=True)
def no_services(monkeypatch):
    @asynccontextmanager
    async def get_session():
        yield None

    monkeypatch.setattr(delete, "get_session", get_session)
    monkeypatch.setattr(delete.sess_repo, "delete_session", AsyncMock())
    monkeypatch.setattr(delete.user_repo, "delete_user", AsyncMock())
    monkeypatch.setattr(delete, "delete_by_filter", AsyncMock())


async def test_index_is_cleaned_with_the_database():
    await delete.delete_session("s1")
    delete.delete_by_filter.assert_awaited_with({"session_id": "s1"})
    await delete.delete_user("u1")
    delete.delete_by_filter.assert_awaited_with({"user_id": "u1"})
