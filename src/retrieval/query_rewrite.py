from __future__ import annotations

import json
import logging
import re

from src.extraction.llm import call_llm

logger = logging.getLogger(__name__)

_MULTIHOP_PATTERNS = re.compile(
    r"\b(with|who has|and|both|also|connecting|linked|related)\b",
    re.IGNORECASE,
)


def _needs_rewrite(query: str) -> bool:
    return bool(_MULTIHOP_PATTERNS.search(query)) or len(query) > 80


async def expand_query(query: str) -> list[str]:
    if not _needs_rewrite(query):
        return [query]

    system = (
        "You are a query expansion assistant. Given a recall query, write 2-3 "
        "specific sub-queries that would help find relevant memories. Each "
        "sub-query should be short and targeted. "
        'Return ONLY a JSON object in this format: {"queries": ["...", "..."]}'
    )
    try:
        raw = await call_llm(system, f"Query: {query}", max_tokens=256)
        return [query, *_parse_queries(raw)[:2]]
    except Exception as exc:
        logger.warning("Query rewrite failed, using the original query: %s", exc)
        return [query]


def _parse_queries(raw: str) -> list[str]:
    """Accept both an object with a list and a bare list.

    OpenAI JSON mode can return only an object, other providers can return a list.
    """
    data = json.loads(raw)
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list)), [])
    return [q.strip() for q in data if isinstance(q, str) and q.strip()]
