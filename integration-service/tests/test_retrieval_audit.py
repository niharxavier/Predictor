"""Measure warm local retrieval and check every emitted excerpt for ownership."""

from math import ceil
from pathlib import Path
import re
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import unittest
from unittest.mock import patch

from app.routers import prediction
from scripts.retrieval_benchmark import compare, load_inbox


OWNERS = ("alice", "bob")
MODES = ("filename", "ranked")
PASSES = 10


def marked(owner, body):
    # The marker is absent from the queries, so it cannot change lexical scores.
    return f"{body} __owner_{owner}__"


def checked_ids(context, owner, documents):
    """The frozen inbox has one line per body. Check even results below rank five."""
    for other in OWNERS:
        if other != owner and f"__owner_{other}__" in context:
            raise AssertionError("Cross-user evidence in collector output")
    lines = context.split("=== EMAILS ===\n", 1)[-1].splitlines()
    if not lines or len(lines) % 2:
        raise AssertionError("Incomplete evidence records")
    ids = []
    for label, body in zip(lines[::2], lines[1::2]):
        match = re.fullmatch(r"\[source: (emails/\d{3}\.md)\]", label)
        if not match or match[1] not in documents:
            raise AssertionError("Unexpected source ID")
        if body != marked(owner, documents[match[1]]):
            raise AssertionError("Body does not match the owner's source")
        ids.append(match[1])
    return tuple(ids)


class RetrievalAudit(unittest.TestCase):
    def test_detect_foreign_body_below_top_five(self):
        rows, _ = load_inbox()
        context = "\n".join(
            f"[source: {key}]\n{marked('bob' if i == 5 else 'alice', body)}"
            for i, (key, body) in enumerate(rows[:6])
        )
        with self.assertRaisesRegex(AssertionError, "Cross-user"):
            checked_ids(context, "alice", dict(rows))

    def test_two_user_retrieval(self):
        rows, questions = load_inbox()
        documents = dict(rows)
        cases = list(compare(rows, questions))
        self.assertEqual(len(cases), 20)
        root = Path(self.enterContext(TemporaryDirectory())) / "store"
        self.enterContext(patch.object(prediction, "_LOCAL_ROOT", root))
        for owner in OWNERS:
            for key, body in rows:
                path = root / owner / key
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(marked(owner, body), encoding="utf-8")

        samples = {mode: [] for mode in MODES}
        misses = {mode: set() for mode in MODES}
        excerpts = 0
        # One untimed pass. Alternate order to balance cache and scheduling effects.
        for sweep in range(PASSES + 1):
            for number, (query, target, baseline, ranked) in enumerate(cases, 1):
                for owner in OWNERS:
                    for mode in (MODES if sweep % 2 else MODES[::-1]):
                        start = perf_counter_ns()
                        context = prediction._collect_local_context(
                            owner, query, ["emails"], use_relevant_context_only=mode == "ranked"
                        )
                        elapsed = perf_counter_ns() - start
                        ids = checked_ids(context, owner, documents)
                        top = ids[:5]
                        self.assertEqual(top, ranked if mode == "ranked" else baseline)
                        if sweep:
                            samples[mode].append(elapsed / 1_000_000)
                            excerpts += len(ids)
                            if target not in top:
                                misses[mode].add(number)

        for mode, times in samples.items():
            self.assertEqual(len(times), PASSES * len(OWNERS) * len(cases))
            p95 = sorted(times)[ceil(0.95 * len(times)) - 1]
            print(f"{mode}: {len(cases) - len(misses[mode])}/20 hits@5, "
                  f"misses={sorted(misses[mode])}, n={len(times)}, "
                  f"median={median(times):.3f} ms, p95={p95:.3f} ms")
        print(f"Verified {excerpts} timed excerpts, 0 foreign results")
        self.assertGreaterEqual(len(cases) - len(misses["ranked"]), 18)
