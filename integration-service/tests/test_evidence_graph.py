"""Synthetic evidence round trips through the local relational graph."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app.services.evidence_graph import EvidenceGraph, Record


START = datetime.fromisoformat("2026-12-20T10:00:00-05:00")
SEEN = START + timedelta(days=2, microseconds=123)
OFFER = Record("offer", "entity", "job_offer", "Example Co", "emails/1",
               "Example Co offer closes Friday.", SEEN, START)


class EvidenceGraphTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "graph.db"
        self.graph = EvidenceGraph(self.path)

    def test_linked_records_survive_reopen(self):
        deadline = replace(OFFER, id="due", kind="fact", label="deadline",
                           value="2026-12-25", valid_until=START + timedelta(days=5))
        interview = replace(OFFER, id="call", kind="event", label="interview",
                            value="2026-12-24", source_id="calendar/2",
                            excerpt="Interview on Dec 24", state="uncertain")
        link = replace(OFFER, id="edge", kind="relationship", label="has_deadline",
                       value=None, subject="offer", target="due")
        inferred = replace(link, id="related", label="related_to", target="call",
                           state="inferred", source_id="calendar/2", excerpt=interview.excerpt)
        batch = [link, OFFER, deadline, interview, inferred]
        self.graph.add("alice", batch)
        saved = EvidenceGraph(self.path).records("alice")
        self.assertCountEqual(saved, batch)
        self.assertEqual(saved, sorted(batch, key=lambda item: item.id))
        self.assertEqual(saved[0].observed_at.tzinfo, timezone.utc)

    def test_validity_and_observation_are_independent(self):
        fact = replace(OFFER, valid_until=SEEN - timedelta(hours=1))
        self.graph.add("alice", [fact])
        saved, = self.graph.records("alice")
        self.assertEqual(saved.observed_at, SEEN)
        self.assertTrue(saved.valid_at(START))
        self.assertTrue(saved.valid_at(saved.valid_until - timedelta(microseconds=1)))
        self.assertFalse(saved.valid_at(saved.valid_until))
        self.assertFalse(saved.valid_at(START - timedelta(seconds=1)))
        self.assertTrue(OFFER.valid_at(SEEN + timedelta(days=100)))

    def test_statuses_preserve_alternatives_without_overwrite(self):
        claims = [replace(OFFER, id=state, state=state, kind="fact", label="deadline",
                          value=f"2026-12-{day}", source_id=f"emails/{day}",
                          excerpt=f"Closes Dec {day}")
                  for day, state in enumerate(("known", "conflicting", "superseded"), 20)]
        self.graph.add("alice", claims)
        with self.assertRaises(sqlite3.IntegrityError):
            self.graph.add("alice", [replace(claims[0], value="changed")])
        self.assertCountEqual(self.graph.records("alice"), claims)

    def test_foreign_endpoint_rolls_back_entire_batch(self):
        self.graph.add("bob", [OFFER])
        edge = replace(OFFER, kind="relationship", id="edge", label="related_to",
                       subject="mine", target="offer", value=None)
        with self.assertRaises(sqlite3.IntegrityError):
            self.graph.add("alice", [replace(OFFER, id="mine"), edge])
        self.assertEqual(self.graph.records("alice"), [])
        self.graph.add("alice", [replace(OFFER, value="Other Co")])
        self.assertEqual(self.graph.records("bob"), [OFFER])

    def test_invalid_evidence_is_rejected(self):
        for fields in (dict(source_id=" "), dict(excerpt=""), dict(kind="mystery"),
                       dict(state="likely"), dict(valid_until=START),
                       dict(valid_until=START - timedelta(days=1)),
                       dict(observed_at=SEEN.replace(tzinfo=None)), dict(subject="x"),
                       dict(kind="relationship", value=None, target="x"), dict(value=None)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                replace(OFFER, **fields)
        with self.assertRaises(ValueError):
            self.graph.add("", [OFFER])

    def test_incremental_replay_and_reversion(self):
        calls = []

        def extract(source, text, revision):
            calls.append((source, revision))
            prefix = f"{source}/{revision}/"
            offer = replace(OFFER, id=prefix + "offer", source_id=source, excerpt=text)
            due = replace(offer, id=prefix + "due", kind="fact", label="deadline",
                          value=text.split()[-1])
            edge = replace(offer, id=prefix + "link", kind="relationship",
                           label="has_deadline", subject=offer.id, target=due.id, value=None)
            return [edge, due, offer]

        def ingest(source, text, owner="a"):
            return EvidenceGraph(self.path).ingest(owner, source, text, extract)

        for source in ("one", "two"):
            self.assertTrue(ingest(source, "Due Friday"))
        self.assertEqual(calls, [("one", 1), ("two", 1)])
        calls.clear()
        for source in ("one", "two"):
            self.assertFalse(ingest(source, "Due Friday"))
        self.assertEqual(calls, [])
        self.assertEqual(len(self.graph.records("a")), 6)
        self.assertTrue(ingest("one", "Due Monday"))
        self.assertFalse(ingest("two", "Due Friday"))
        self.assertEqual(calls, [("one", 2)])
        self.assertTrue(ingest("one", "Due Friday"))
        self.assertTrue(ingest("one", "Due Friday", "b"))
        self.assertEqual(calls[-2:], [("one", 3), ("one", 1)])
        rows = self.graph.records("a")
        self.assertEqual(len(rows), 12)
        self.assertEqual([r.value for r in rows if r.kind == "fact"],
                         ["Friday", "Monday", "Friday", "Friday"])
        self.assertEqual(len(self.graph.records("b")), 3)

    def test_failed_revision_does_not_advance_hash(self):
        def ingest(extract):
            return self.graph.ingest("a", OFFER.source_id, OFFER.excerpt, extract)

        edge = replace(OFFER, kind="relationship", id="link", value=None,
                       subject="offer", target="missing")
        with self.assertRaises(sqlite3.IntegrityError):
            ingest(lambda *_: [OFFER, edge])
        self.assertEqual(self.graph.records("a"), [])
        for invalid in (replace(OFFER, source_id="other"), replace(OFFER, excerpt="invented")):
            with self.assertRaises(ValueError):
                ingest(lambda *_: [invalid])

        def retry(source, text, revision):
            self.assertEqual(revision, 1)
            return [OFFER]
        self.assertTrue(ingest(retry))
        self.assertEqual(self.graph.records("a"), [OFFER])

    def test_empty_extraction_is_cached(self):
        self.assertTrue(self.graph.ingest("a", "notes", "hello", lambda *_: []))
        self.assertFalse(self.graph.ingest("a", "notes", "hello", self.fail))
