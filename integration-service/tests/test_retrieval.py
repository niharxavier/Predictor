"""Run from integration-service with python -m unittest discover -s tests."""

import unittest

from app.services.retrieval import rank_documents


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
