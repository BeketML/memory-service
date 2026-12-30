from __future__ import annotations

from datetime import datetime

FACTS_TITLE = "## Known facts about this user"
MEMORIES_TITLE = "## Relevant from memory"
TURNS_TITLE = "## Recent conversation context"


def _fmt_date(ts) -> str:
    if ts is None:
        return ""
    if isinstance(ts, datetime):
        return ts.strftime("%Y-%m-%d")
    return str(ts)[:10]


def fact_line(fact: dict) -> str:
    text = fact.get("canonical_text", "")
    updated = _fmt_date(fact.get("updated_at") or fact.get("valid_from"))
    return f"- {text} (as of {updated})" if updated else f"- {text}"


def memory_line(memory: dict) -> str:
    return f"- {memory.get('canonical_text', '')}"


def turn_line(turn: dict) -> str:
    text = turn.get("raw_text", "")[:300]
    date = _fmt_date(turn.get("turn_ts"))
    return f"- [{date}] {text}" if date else f"- {text}"


def format_context(facts: list[dict], memories: list[dict], turns: list[dict]) -> str:
    sections = [
        "\n".join([title, *map(line, items)])
        for title, line, items in (
            (FACTS_TITLE, fact_line, facts),
            (MEMORIES_TITLE, memory_line, memories),
            (TURNS_TITLE, turn_line, turns),
        )
        if items
    ]
    return "\n\n".join(sections)


def build_citations(memories: list[dict]) -> list[dict]:
    return [
        {
            "turn_id": str(memory.get("source_turn_id") or memory.get("memory_id", "")),
            "score": round(float(memory.get("score", 0.0)), 4),
            "snippet": memory.get("canonical_text", "")[:200],
        }
        for memory in memories
    ]
