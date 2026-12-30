from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.retrieval import qdrant
from src.retrieval.embedder import Embedding

EMBEDDING = Embedding(dense=[0.1], sparse_indices=[1], sparse_values=[1.0], colbert=[[0.1]])


def fake_client(monkeypatch, payload=None):
    points = [SimpleNamespace(id="m1", score=0.9, payload=payload)] if payload else []
    client = SimpleNamespace(query_points=AsyncMock(return_value=SimpleNamespace(points=points)))
    monkeypatch.setattr(qdrant, "get_qdrant_client", lambda: client)
    return client


async def test_search_without_scope_returns_nothing(monkeypatch):
    """Without user_id and session_id, the search must not see everybody's memories."""
    client = fake_client(monkeypatch)
    assert await qdrant.hybrid_search(EMBEDDING, user_id=None, session_id=None, limit=5) == []
    client.query_points.assert_not_awaited()


async def test_user_filter_and_source_turn(monkeypatch):
    client = fake_client(monkeypatch, {"memory_id": "m1", "source_turn_id": "t1"})
    (hit,) = await qdrant.hybrid_search(EMBEDDING, user_id="u1", session_id=None, limit=5)
    assert hit["source_turn_id"] == "t1"

    conditions = client.query_points.await_args.kwargs["query_filter"].must
    assert {c.key: c.match.value for c in conditions} == {"active": True, "user_id": "u1"}
