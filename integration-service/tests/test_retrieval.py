"""Run from integration-service with python -m unittest discover -s tests."""

import re
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.services.retrieval import rank_documents
from scripts.retrieval_benchmark import compare, load_inbox


class RetrievalTests(unittest.TestCase):
    def test_offer_beyond_legacy_cutoff(self):
        inbox = [(f"{i:02}.md", "Weekly campus news") for i in range(15)]
        offer = ("15.md", "Acorn offer deadline is Friday")
        inbox.append(offer)
        self.assertNotIn(offer, sorted(inbox)[:15])
        self.assertEqual(rank_documents("When is my ACORN offer deadline?", inbox), [offer])

    def test_query_changes_the_winner(self):
        docs = [("a", "Acorn offer"), ("b", "Acorn interview")]
        for index, query in enumerate(["offer", "interview"]):
            self.assertEqual(rank_documents(query, docs, 1), [docs[index]])

    def test_duplicates_do_not_inflate_scores(self):
        docs = [("a", "offer " * 100), ("b", "offer deadline")]
        self.assertEqual(rank_documents("offer deadline", docs, 1), [docs[1]])

    def test_ties_are_stable_across_input_orders(self):
        docs = [("a", "interview"), ("b", "interview")]
        self.assertEqual(rank_documents("Interview!", reversed(docs)), docs)

    def test_no_evidence(self):
        for query in ["", "when is my", "tuition"]:
            self.assertEqual(rank_documents(query, [("a", "my interview")]), [])


class FrozenInboxTests(unittest.TestCase):
    def test_labels_and_top_five_hits(self):
        documents, questions = load_inbox()
        ids = {key for key, _ in documents}
        labels = {case["expected"] for case in questions}
        self.assertEqual(len(documents), 32)
        self.assertEqual(len(questions), 20)
        self.assertEqual(len({case["query"] for case in questions}), 20)
        self.assertEqual(len(labels), 20)
        self.assertTrue(labels <= ids)
        results = list(compare(documents, questions))
        self.assertEqual(len(results), 20)
        self.assertEqual(results, list(compare(reversed(documents), questions)))
        for _, _, baseline, ranked in results:
            self.assertEqual(baseline, tuple(sorted(ids)[:5]))
            self.assertLessEqual(len(ranked), 5)
            self.assertTrue(set(ranked) <= ids)
        self.assertEqual(sum(target in base for _, target, base, _ in results), 3)
        self.assertGreaterEqual(sum(target in ranked for _, target, _, ranked in results), 19)

    def test_collector_matches_both_selectors(self):
        from app.routers import prediction

        documents, questions = load_inbox()
        root = Path(self.enterContext(TemporaryDirectory())) / "store"
        self.enterContext(patch.object(prediction, "_LOCAL_ROOT", root))
        for key, body in reversed(documents):
            path = root / "demo" / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
        for query, _, baseline, ranked in compare(documents, questions):
            for relevant, expected in ((False, baseline), (True, ranked)):
                with self.subTest(query=query, relevant=relevant):
                    context = prediction._collect_local_context(
                        "demo", query, ["emails"], use_relevant_context_only=relevant
                    )
                    ids = re.findall(r"^\[source: ([^\]]+)\]$", context, re.MULTILINE)
                    self.assertEqual(tuple(ids[:5]), expected)
