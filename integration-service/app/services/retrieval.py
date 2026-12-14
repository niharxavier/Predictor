"""Deterministic lexical baseline for already user-scoped documents."""

import re
from collections.abc import Iterable
from heapq import nsmallest


def _terms(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold())) - {
        "a", "an", "the", "is", "i", "my", "for", "when", "should", "what", "to"
    }


def rank_documents(
    query: str, documents: Iterable[tuple[str, str]], limit: int = 15
) -> list[tuple[str, str]]:
    """Rank (source ID, text) by distinct query matches, breaking ties by ID."""
    terms = _terms(query)
    if not terms or limit <= 0:
        return []

    def candidates():
        for source_id, text in documents:
            matches = len(terms.intersection(_terms(text)))
            if matches:
                yield -matches, source_id, text

    return [(source_id, text) for _, source_id, text in nsmallest(limit, candidates())]
