import pytest

from src.retrieval import query_rewrite

MULTI_HOP = "What city does the user with the dog named Biscuit live in?"


def fake_llm(monkeypatch, answer):
    async def call(*args, **kwargs):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(query_rewrite, "call_llm", call)


async def test_simple_query_does_not_call_the_llm(monkeypatch):
    fake_llm(monkeypatch, AssertionError("must not be called"))
    assert await query_rewrite.expand_query("Where does she live?") == ["Where does she live?"]


@pytest.mark.parametrize("raw", ['{"queries": ["dog name", "current city"]}', '["dog name", "current city"]'])
async def test_accepts_object_and_list(monkeypatch, raw):
    fake_llm(monkeypatch, raw)
    assert await query_rewrite.expand_query(MULTI_HOP) == [MULTI_HOP, "dog name", "current city"]


@pytest.mark.parametrize("answer", [RuntimeError("timeout"), "not json", "{}"])
async def test_failure_keeps_the_original_query(monkeypatch, answer):
    fake_llm(monkeypatch, answer)
    assert await query_rewrite.expand_query(MULTI_HOP) == [MULTI_HOP]
