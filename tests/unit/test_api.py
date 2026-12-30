"""HTTP layer without the lifespan: no database, no Qdrant, no models."""
from unittest.mock import AsyncMock

import httpx
import pytest

from src.api.routes import recall, sessions, users
from src.config import settings
from src.main import app

QUERY = {"query": "city", "session_id": "s1", "user_id": "u1"}


@pytest.fixture
async def client():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_token_is_checked(client, monkeypatch):
    monkeypatch.setattr(settings, "memory_auth_token", "secret")
    monkeypatch.setattr(recall, "recall", AsyncMock(return_value={"context": "", "citations": []}))

    assert (await client.post("/recall", json=QUERY)).status_code == 401
    for token, status in (("wrong", 401), ("secret", 200)):
        response = await client.post("/recall", json=QUERY, headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == status


async def test_invalid_body_gives_400(client):
    assert (await client.post("/recall", json={"query": " "})).status_code == 400


async def test_internal_error_text_is_not_returned(client, monkeypatch):
    monkeypatch.setattr(recall, "recall", AsyncMock(side_effect=RuntimeError("password=123")))
    response = await client.post("/recall", json=QUERY)
    assert response.status_code == 503
    assert "password" not in response.text


async def test_incomplete_deletion_is_not_a_success(client, monkeypatch):
    broken = AsyncMock(side_effect=RuntimeError("qdrant is down"))
    monkeypatch.setattr(users, "delete_user", broken)
    monkeypatch.setattr(sessions, "delete_session", broken)
    assert (await client.delete("/users/u1")).status_code == 503
    assert (await client.delete("/sessions/s1")).status_code == 503
