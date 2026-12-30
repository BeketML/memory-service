from __future__ import annotations

from collections.abc import Callable

from src.assembly.budget import count_tokens
from src.assembly.formatter import (
    FACTS_TITLE,
    MEMORIES_TITLE,
    TURNS_TITLE,
    fact_line,
    memory_line,
    turn_line,
)
from src.config import settings


def _take(items: list[dict], line: Callable[[dict], str], title: str, budget: int) -> tuple[list[dict], int]:
    """Take items in order while they fit. Return them and the tokens that they use.

    The cost includes the section title and the text around each item, because
    they are also a part of the context.
    """
    selected: list[dict] = []
    used = 0
    for item in items:
        cost = count_tokens(line(item) + "\n")
        if not selected:
            cost += count_tokens(title + "\n\n")
        if used + cost <= budget:
            selected.append(item)
            used += cost
    return selected, used


def assemble_context(
    tier1_facts: list[dict],
    tier2_memories: list[dict],
    tier3_recent: list[dict],
    max_tokens: int,
    relevance_floor: float | None = None,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Greedy token-budget assembly.

    Returns (selected_tier1, selected_tier2, selected_tier3).
    Priority: stable facts → query-relevant → recent context.
    """
    if relevance_floor is None:
        relevance_floor = settings.relevance_floor

    facts, used = _take(tier1_facts, fact_line, FACTS_TITLE, int(max_tokens * settings.tier1_budget_fraction))
    budget = max_tokens - used

    # A stable fact is already in the context, so its copy from the search is not necessary.
    seen_keys = {fact.get("key", "") for fact in facts}
    candidates = []
    for memory in tier2_memories:
        key = memory.get("key", memory.get("memory_id", ""))
        if memory.get("score", 0.0) >= relevance_floor and key not in seen_keys:
            seen_keys.add(key)
            candidates.append(memory)
    memories, used = _take(candidates, memory_line, MEMORIES_TITLE, budget)
    budget -= used

    turns, _ = _take(tier3_recent, turn_line, TURNS_TITLE, budget)
    return facts, memories, turns
