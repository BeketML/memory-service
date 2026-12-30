import pytest

from src.assembly import tiers
from src.assembly.formatter import build_citations, format_context


@pytest.fixture(autouse=True)
def one_token_per_word(monkeypatch):
    monkeypatch.setattr(tiers, "count_tokens", lambda text: len(text.split()))


def fact(key, words):
    return {"key": key, "canonical_text": " ".join(["w"] * words)}


def memory(key, score, words=2):
    return {"key": key, "score": score, "canonical_text": " ".join(["w"] * words)}


def test_stable_facts_use_at_most_half_of_the_budget():
    # The title has 6 words, a line has a dash and the text: 6 + 5 fits in 12, one more line does not.
    selected, _, _ = tiers.assemble_context([fact("a", 4), fact("b", 4)], [], [], max_tokens=24)
    assert [f["key"] for f in selected] == ["a"]


def test_low_scores_and_duplicates_are_dropped():
    _, selected, _ = tiers.assemble_context(
        [fact("city", 1)], [memory("city", 0.9), memory("pet", 0.8), memory("noise", 0.1)], [], max_tokens=100
    )
    assert [m["key"] for m in selected] == ["pet"]


@pytest.mark.parametrize("max_tokens", range(5, 80, 5))
def test_context_never_exceeds_the_budget(max_tokens):
    facts = [{**fact(f"f{n}", 3), "updated_at": "2025-03-15"} for n in range(5)]
    memories = [memory(f"m{n}", 0.9, 4) for n in range(5)]
    turns = [{"raw_text": "one two three", "turn_ts": "2025-03-15"}]
    context = format_context(*tiers.assemble_context(facts, memories, turns, max_tokens))
    assert len(context.split()) <= max_tokens


def test_empty_input_gives_empty_context():
    assert format_context([], [], []) == ""


def test_citation_points_to_the_source_turn():
    (citation,) = build_citations(
        [{"memory_id": "m1", "source_turn_id": "t1", "score": 0.81234, "canonical_text": "text"}]
    )
    assert citation == {"turn_id": "t1", "score": 0.8123, "snippet": "text"}
