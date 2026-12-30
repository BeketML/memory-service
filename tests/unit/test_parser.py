import json

from src.extraction.parser import make_fallback_candidate, parse_candidates

CITY = {"type": "fact", "key": "Location.City", "value": "Berlin", "confidence": 0.9}


def test_accepts_object_list_and_text_around_json():
    for raw in (
        json.dumps({"memories": [CITY]}),
        json.dumps([CITY]),
        f"Here is the result: {json.dumps([CITY])} Done.",
    ):
        (candidate,) = parse_candidates(raw)
        assert (candidate.key, candidate.value) == ("location.city", "Berlin")
        assert candidate.canonical_text == "Berlin"  # falls back to the value


def test_bad_fields_are_normalized():
    raw = json.dumps([{**CITY, "type": "rumour", "confidence": 7, "stance": "angry", "operation": "x"}])
    (candidate,) = parse_candidates(raw)
    assert candidate.type == "event"
    assert candidate.confidence == 1.0
    assert candidate.stance is None
    assert candidate.operation == "add"


def test_useless_items_are_skipped():
    items = [{**CITY, "operation": "noop"}, {**CITY, "key": ""}, {**CITY, "value": " "}, "text"]
    assert parse_candidates(json.dumps(items)) == []
    assert parse_candidates("not json") == []


def test_fallback_keeps_the_start_of_the_turn():
    candidate = make_fallback_candidate("x" * 1000, "0123456789")
    assert candidate.key == "event.turn_01234567"
    assert len(candidate.value) == 300
    assert candidate.confidence == 0.3
