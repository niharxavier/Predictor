"""Compare top-five source IDs on the frozen development inbox, entirely offline."""

from hashlib import sha256
import json
from pathlib import Path

from app.services.retrieval import rank_documents

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/inbox_v1.json"
DIGEST = "c77543a6babf198ac54880e34de9de683185122b48306964a1a276cef5c5a093"


def load_inbox():
    raw = FIXTURE.read_text(encoding="utf-8")
    if sha256(raw.encode()).hexdigest() != DIGEST:
        raise ValueError("Frozen inbox changed. Version new cases separately.")
    data = json.loads(raw)
    return tuple(data["documents"].items()), data["questions"]


def compare(documents, questions):
    """Only the scorer sees the labels. Both selectors see the same immutable rows."""
    rows = tuple(documents)
    baseline = tuple(key for key, _ in sorted(rows)[:5])
    for question in questions:
        query = question["query"]
        ranked = tuple(key for key, _ in rank_documents(query, rows, limit=5))
        yield query, question["expected"], baseline, ranked


def main():
    results = list(compare(*load_inbox()))
    for index, (query, expected, baseline, ranked) in enumerate(results, 1):
        print(f"{index:02}  filename={int(expected in baseline)}  "
              f"ranked={int(expected in ranked)}  {expected}  {query}")
    for name, column in (("Filename", 2), ("Ranked", 3)):
        hits = sum(row[1] in row[column] for row in results)
        print(f"{name} hits@5: {hits}/{len(results)}")


if __name__ == "__main__":
    main()
