"""Deterministic lexical baseline for already user-scoped documents."""

import re
from collections import OrderedDict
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


def evidence_excerpt(query: str, text: str, limit: int) -> str:
    """Center a contiguous excerpt on the earliest window with most distinct hits."""
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    terms = _terms(query)
    if not terms:
        return text[:limit]

    # Keep only the latest start for each term, in occurrence order.
    latest = OrderedDict()
    best_count = start = 0
    for match in re.finditer(r"\w+", text):
        term = match.group().casefold()
        if term not in terms or len(match.group()) > limit:
            continue
        latest.pop(term, None)
        latest[term] = match.start()
        while match.end() - next(iter(latest.values())) > limit:
            latest.popitem(last=False)
        if len(latest) > best_count:
            best_count = len(latest)
            first = next(iter(latest.values()))
            start = max(0, min(len(text) - limit, (first + match.end() - limit) // 2))
            if best_count == len(terms):
                break
    return text[start:start + limit]
