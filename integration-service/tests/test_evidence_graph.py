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
