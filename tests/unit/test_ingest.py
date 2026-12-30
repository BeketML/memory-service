import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from src.services import ingest

TURN = {
    "session_id": "s1",
    "user_id": "u1",
    "messages": [{"role": "user", "content": "I moved to Berlin"}],
    "turn_ts": datetime(2025, 3, 15, tzinfo=UTC),
    "metadata": {},
}


@pytest.fixture
def events(monkeypatch):
    """Replace every external dependency and record the order of the calls."""
    log = []

    class Session:
        @asynccontextmanager
        async def begin_nested(self):
            yield

    @asynccontextmanager
    async def get_session():
        yield Session()
        log.append("commit")

    async def upsert(memory_id, embedding, payload):
        log.append(("index", memory_id, payload["source_turn_id"]))

    async def patch(memory_id, payload):
        log.append(("patch", memory_id, payload))

    monkeypatch.setattr(ingest, "get_session", get_session)
    monkeypatch.setattr(ingest.user_repo, "upsert_user", AsyncMock())
    monkeypatch.setattr(ingest.sess_repo, "upsert_session", AsyncMock())
    monkeypatch.setattr(ingest.turn_repo, "insert_turn", AsyncMock(return_value="turn-1"))
    monkeypatch.setattr(ingest.mem_repo, "get_active_memories", AsyncMock(return_value=[]))
    monkeypatch.setattr(ingest, "reconcile_candidate", AsyncMock(return_value=("new", "old")))
    monkeypatch.setattr(ingest, "embed", AsyncMock())
    monkeypatch.setattr(ingest, "upsert_memory", upsert)
    monkeypatch.setattr(ingest, "patch_payload", patch)
    monkeypatch.setattr(ingest, "delete_by_filter", AsyncMock())
    monkeypatch.setattr(ingest.mem_repo, "is_active", AsyncMock(return_value=True))
    memory = {"type": "fact", "key": "location.city", "value": "Berlin"}
    monkeypatch.setattr(ingest, "call_llm", AsyncMock(return_value=json.dumps({"memories": [memory]})))
    return log


async def test_index_is_updated_after_the_commit(events):
    assert await ingest.ingest_turn(**TURN) == "turn-1"
    assert events[:4] == ["commit", "commit", ("patch", "old", {"active": False}), ("index", "new", "turn-1")]


async def test_memory_that_was_replaced_during_embedding_is_hidden(events, monkeypatch):
    monkeypatch.setattr(ingest.mem_repo, "is_active", AsyncMock(return_value=False))
    await ingest.ingest_turn(**TURN)
    assert events[-1] == ("patch", "new", {"active": False})


async def test_memory_that_was_deleted_during_embedding_is_removed(events, monkeypatch):
    monkeypatch.setattr(ingest.mem_repo, "is_active", AsyncMock(return_value=None))
    await ingest.ingest_turn(**TURN)
    ingest.delete_by_filter.assert_awaited_once_with({"memory_id": "new"})


async def test_index_failure_does_not_lose_the_turn(events, monkeypatch):
    monkeypatch.setattr(ingest, "embed", AsyncMock(side_effect=RuntimeError("embeddings are down")))
    assert await ingest.ingest_turn(**TURN) == "turn-1"
    assert events.count("commit") == 2


async def test_llm_failure_stores_a_fallback_event(events, monkeypatch):
    monkeypatch.setattr(ingest, "call_llm", AsyncMock(side_effect=RuntimeError("timeout")))
    await ingest.ingest_turn(**TURN)
    candidate = ingest.reconcile_candidate.await_args.args[1]
    assert candidate.type == "event"
    assert "Berlin" in candidate.value
