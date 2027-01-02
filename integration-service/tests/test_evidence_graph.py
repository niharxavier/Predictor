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

    def test_late_extension_respects_both_clocks(self):
        effective = SEEN + timedelta(days=1)
        learned = effective + timedelta(days=1)
        tick = timedelta(microseconds=1)
        old = replace(OFFER, id="old", kind="fact", label="deadline",
                      value="2026-12-25", excerpt="Due Dec 25")
        new = replace(old, id="new", value="2026-12-29", source_id="emails/2",
                      excerpt="Extended to Dec 29", valid_from=effective, observed_at=learned)
        proof = replace(new, id="proof", kind="relationship", label="supersedes",
                        subject="new", target="old", value=None)
        self.graph.add("a", [old, new, proof])
        self.graph.add("b", [old])
        graph = EvidenceGraph(self.path)

        def at(valid, known):
            return graph.snapshot("a", valid_at=valid, known_at=known)

        self.assertEqual(at(effective, SEEN - tick), [])
        self.assertEqual(at(effective, learned - tick), [old])
        self.assertEqual(at(effective - tick, learned), [old])
        self.assertEqual(at(effective.astimezone(timezone.utc), learned), [new])
        self.assertEqual(graph.snapshot("b", valid_at=effective, known_at=learned), [old])
        self.assertCountEqual(graph.records("a"), [old, new, proof])

    def test_snapshot_preserves_disputes_and_filters_invisible_links(self):
        end = SEEN + timedelta(hours=1)
        old = replace(OFFER, id="old", kind="fact", label="deadline", value="Friday")
        other = replace(old, id="other", state="conflicting", source_id="emails/2",
                        value="Monday", excerpt="Due Monday", valid_until=end,
                        observed_at=SEEN + timedelta(minutes=1))
        link = replace(other, id="link", kind="relationship", value=None, state="known",
                       label="supersedes", subject="other", target="old",
                       valid_until=None, observed_at=SEEN)
        self.graph.add("a", [old, other, link])
        self.assertEqual(self.graph.snapshot("a", valid_at=SEEN, known_at=SEEN), [old])
        self.assertEqual(self.graph.snapshot("a", valid_at=SEEN, known_at=end),
                         [link, old, other])
        self.assertEqual(self.graph.snapshot("a", valid_at=end, known_at=end), [old])

    def test_snapshot_requires_scope_and_aware_times(self):
        naive = SEEN.replace(tzinfo=None)
        for owner, valid, known in (("", SEEN, SEEN), ("a", naive, SEEN), ("a", SEEN, naive)):
            with self.assertRaises(ValueError):
                self.graph.snapshot(owner, valid_at=valid, known_at=known)

    def test_supersession_requires_visible_confirmation_from_replacement_source(self):
        later = SEEN + timedelta(hours=1)
        old = replace(OFFER, id="old", kind="fact", label="deadline", value="Friday")
        new = replace(old, id="new", value="Monday", source_id="emails/2",
                      excerpt="Extended to Monday", observed_at=later)
        proof = replace(new, id="proof", kind="relationship", label="supersedes",
                        value=None, subject="new", target="old")
        note = replace(proof, id="note", label="references", target="proof")
        for owner, edge in (("inferred", replace(proof, state="inferred")),
                            ("unrelated", replace(proof, source_id="emails/3")),
                            ("confirmed", proof)):
            self.graph.add(owner, [old, new])
            self.assertEqual(self.graph.snapshot(owner, valid_at=later, known_at=later),
                             [new, old])
            self.graph.add(owner, [note, edge])
            expected = [new] if owner == "confirmed" else [new, note, old, edge]
            self.assertEqual(self.graph.snapshot(owner, valid_at=later, known_at=later),
                             expected)

    def _deadline(self, key, date, subject="offer", state="known", link_state="known"):
        claim = replace(OFFER, kind="fact", label="deadline", id=key, value=date,
                        source_id=f"emails/{key}", excerpt=f"Due {date}", state=state,
                        observed_at=SEEN + timedelta(hours=1) if key == "new" else SEEN)
        link = replace(claim, kind="relationship", label="has_deadline", id=f"link-{key}",
                       value=None, subject=subject, target=key, state=link_state)
        return [claim, link]

    def test_newer_deadline_flags_both_until_confirmed(self):
        old = self._deadline("old", "2026-12-25")
        new = self._deadline("new", "2026-12-29")
        later = new[0].observed_at
        batch = [OFFER, *old, *new]
        self.graph.add("a", batch)
        self.graph.add("b", [OFFER, *old])

        def facts(owner, when):
            return {r.id: r.state for r in self.graph.snapshot(
                owner, valid_at=later, known_at=when) if r.kind == "fact"}

        self.assertEqual(facts("a", SEEN), {"old": "known"})
        disputed = {"old": "conflicting", "new": "conflicting"}
        self.assertEqual(facts("a", later), disputed)
        self.assertEqual(facts("b", later), {"old": "known"})
        self.assertCountEqual(self.graph.records("a"), batch)
        confirmed = later + timedelta(hours=1)
        proof = replace(new[1], id="proof", label="supersedes", subject="new",
                        target="old", observed_at=confirmed, excerpt="Replaces Dec 25")
        self.graph.add("a", [proof])
        self.assertEqual(facts("a", confirmed), {"new": "known"})
        self.assertEqual(facts("a", later), disputed)

    def test_deadline_conflicts_require_confirmed_links_and_distinct_values(self):
        batch = [OFFER, replace(OFFER, id="second"),
                 *self._deadline("old", "Friday"), *self._deadline("copy", "Friday"),
                 *self._deadline("new", "Monday", "second"),
                 *self._deadline("maybe", "Tuesday", state="uncertain"),
                 *self._deadline("guess", "Wednesday", state="inferred"),
                 *self._deadline("weak", "Thursday", link_state="inferred")]
        self.graph.add("a", batch)
        later = SEEN + timedelta(hours=2)
        self.assertCountEqual(self.graph.snapshot("a", valid_at=later, known_at=later), batch)

    def test_supersession_cannot_retire_another_offers_deadline(self):
        old = self._deadline("old", "Friday")
        new = self._deadline("new", "Monday", "second")
        proof = replace(new[1], id="proof", label="supersedes", subject="new", target="old")
        batch = [OFFER, replace(OFFER, id="second"), *old, *new, proof]
        self.graph.add("a", batch)
        later = new[0].observed_at
        self.assertCountEqual(self.graph.snapshot("a", valid_at=later, known_at=later), batch)

    def test_unconfirmed_associations_cannot_authorize_replacement(self):
        old = self._deadline("old", "Friday", link_state="inferred")
        new = self._deadline("new", "Monday", link_state="uncertain")
        proof = replace(new[1], id="proof", label="supersedes", subject="new",
                        target="old", state="known")
        batch = [OFFER, *old, *new, proof]
        self.graph.add("a", batch)
        later = new[0].observed_at
        self.assertCountEqual(self.graph.snapshot("a", valid_at=later, known_at=later), batch)

    def test_confirmed_deletion_preserves_other_support_history_and_owner(self):
        first = self._deadline("first", "Friday")
        second = self._deadline("second", "Friday")
        # Both the reference to the fact and its dependent link cite other sources.
        reference = replace(first[1], source_id="calendar", id="ref")
        note = replace(reference, id="note", target="ref", label="references")
        batch = [OFFER, *first, *second, reference, note]
        for owner in ("a", "b"):
            self.graph.add(owner, batch)
        gone = SEEN + timedelta(hours=2)
        for _ in range(2):
            self.graph.confirm_deletion("a", first[0].source_id, observed_at=gone)
        graph = EvidenceGraph(self.path)
        before = gone - timedelta(microseconds=1)
        self.assertCountEqual(graph.snapshot("a", valid_at=gone, known_at=before), batch)
        self.assertCountEqual(graph.snapshot("a", valid_at=gone, known_at=gone),
                              [OFFER, *second])
        self.assertCountEqual(graph.snapshot("b", valid_at=gone, known_at=gone), batch)
        self.assertCountEqual(graph.records("a"), batch)

    def test_failed_read_keeps_evidence_until_successful_retry(self):
        source = OFFER.source_id
        self.graph.ingest("a", source, OFFER.excerpt, lambda *_: [OFFER])
        self.graph.mark_read_failed("a", source)
        graph = EvidenceGraph(self.path)
        self.assertEqual(graph.failed_sources("a"), [source])
        self.assertEqual(graph.failed_sources("b"), [])
        self.assertEqual(graph.snapshot("a", valid_at=SEEN, known_at=SEEN), [OFFER])
        with self.assertRaises(ValueError):
            graph.ingest("a", source, "different", lambda *_: [OFFER])
        self.assertEqual(graph.failed_sources("a"), [source])
        self.assertFalse(graph.ingest("a", source, OFFER.excerpt, self.fail))
        self.assertEqual(graph.failed_sources("a"), [])

    def test_restored_source_reextracts_once_without_reviving_old_records(self):
        source = OFFER.source_id
        gone = SEEN + timedelta(days=1)
        back = gone + timedelta(days=1)
        restored = replace(OFFER, id="restored", observed_at=back)
        self.graph.ingest("a", source, OFFER.excerpt, lambda *_: [OFFER])
        self.graph.mark_read_failed("a", source)
        self.graph.confirm_deletion("a", source, observed_at=gone)
        self.assertEqual(self.graph.failed_sources("a"), [])
        with self.assertRaises(ValueError):
            self.graph.ingest("a", source, OFFER.excerpt,
                              lambda *_: [replace(OFFER, id="stale")])
        calls = []

        def extract(_, text, revision):
            calls.append(revision)
            return [restored]

        self.assertTrue(self.graph.ingest("a", source, OFFER.excerpt, extract))
        self.graph.confirm_deletion("a", source, observed_at=gone)
        self.assertFalse(self.graph.ingest("a", source, OFFER.excerpt, extract))
        self.assertEqual(calls, [2])
        self.assertEqual(self.graph.snapshot("a", valid_at=back, known_at=gone), [])
        self.assertEqual(self.graph.snapshot("a", valid_at=back, known_at=back), [restored])
        self.assertCountEqual(self.graph.records("a"), [OFFER, restored])

    def test_deleted_conflicting_source_no_longer_disputes_survivor(self):
        old = self._deadline("old", "Friday")
        new = self._deadline("new", "Monday")
        self.graph.add("a", [OFFER, *old, *new])
        gone = SEEN + timedelta(days=1)
        self.graph.confirm_deletion("a", new[0].source_id, observed_at=gone)
        self.assertCountEqual(self.graph.snapshot("a", valid_at=gone, known_at=gone),
                              [OFFER, *old])

    def test_deletion_rejects_stale_or_ambiguous_observations(self):
        self.graph.add("a", [OFFER])
        for at in (SEEN - timedelta(microseconds=1), SEEN.replace(tzinfo=None)):
            with self.assertRaises(ValueError):
                self.graph.confirm_deletion("a", OFFER.source_id, observed_at=at)
        self.assertEqual(self.graph.snapshot("a", valid_at=SEEN, known_at=SEEN), [OFFER])

    def test_subgraph_scopes_two_hops_cycles_and_citations(self):
        event = replace(OFFER, id="call", kind="event", label="interview", value="Panel")
        link = replace(OFFER, id="meet", kind="relationship", label="includes",
                       subject="offer", target="call", value=None)
        cycle = replace(link, id="back", subject="call", target="offer")
        due, edge = self._deadline("date", "Friday", "call")
        other = replace(OFFER, id="other", value="Different Co")
        beyond = replace(link, id="beyond", subject="date", target="other")
        self.graph.add("a", [OFFER, event, link, cycle, due, edge, other, beyond])
        self.graph.add("b", [replace(OFFER, value="Private Co")])
        clocks = dict(valid_at=SEEN, known_at=SEEN)
        self.assertEqual(self.graph.rank_roots("a", "Example", **clocks), ["offer"])
        self.assertEqual(self.graph.rank_roots("b", "Example", **clocks), [])
        view = self.graph.subgraph("a", "offer", **clocks)
        self.assertCountEqual(view.records, [OFFER, event, link, cycle, due, edge])
        self.assertIn(("emails/date", "Due Friday"), view.citations)
        self.assertFalse(view.truncated)
        self.assertCountEqual(self.graph.subgraph("a", "offer", hops=1, **clocks).records,
                              [OFFER, event, link])
        self.assertEqual(self.graph.subgraph("b", "call", **clocks).records, ())
        for invalid in (dict(hops=3), dict(limit=0), dict(limit=51)):
            with self.assertRaises(ValueError):
                self.graph.subgraph("a", "offer", **clocks, **invalid)

    def test_budget_keeps_complete_edges_and_warns_about_conflicts(self):
        old = self._deadline("old", "Friday")
        new = self._deadline("new", "Monday")
        self.graph.add("a", [OFFER, *old, *new])
        at = new[0].observed_at
        clocks = dict(valid_at=at, known_at=at)
        view = self.graph.subgraph("a", "offer", limit=4, **clocks)
        self.assertTrue(view.truncated)
        self.assertEqual(len(view.records), 3)
        self.assertEqual({r.state for r in view.records if r.kind == "fact"}, {"conflicting"})
        edge, = [r for r in view.records if r.kind == "relationship"]
        self.assertIn(edge.target, {r.id for r in view.records})
        self.assertFalse(self.graph.evidence_current(view, **clocks))
        self.assertEqual(self.graph.subgraph("a", "offer", limit=2, **clocks).records, (OFFER,))

    def test_edit_invalidates_only_dependent_answer(self):
        other = replace(OFFER, id="other", source_id="other", value="Different Co")
        self.graph.add("a", [OFFER, other, *self._deadline("other-date", "Monday", "other")])
        later = SEEN + timedelta(days=1)

        def extract(source, text, revision):
            key = str(revision)
            claim, edge = self._deadline(key, text)
            batch = [replace(r, source_id=source, excerpt=text,
                             observed_at=SEEN if revision == 1 else later) for r in (claim, edge)]
            if revision == 2:
                batch.append(replace(batch[1], id="proof", label="supersedes",
                                     subject="2", target="1"))
            return batch

        self.graph.ingest("a", "mail", "Friday", extract)
        clocks = dict(valid_at=later, known_at=later)
        views = [self.graph.subgraph("a", root, **clocks) for root in ("offer", "other")]
        self.assertFalse(self.graph.ingest("a", "mail", "Friday", self.fail))
        self.assertTrue(all(self.graph.evidence_current(v, **clocks) for v in views))
        self.graph.ingest("a", "mail", "Extended to Tuesday", extract)
        self.assertEqual([self.graph.evidence_current(v, **clocks) for v in views], [False, True])
        self.assertTrue(self.graph.evidence_current(views[0], valid_at=later, known_at=SEEN))
        current = self.graph.subgraph("a", "offer", **clocks)
        self.assertIn(("mail", "Extended to Tuesday"), current.citations)
        self.assertNotIn(("mail", "Friday"), current.citations)
        self.graph.mark_read_failed("a", "mail")
        self.assertFalse(self.graph.evidence_current(current, **clocks))
        self.assertTrue(self.graph.evidence_current(views[1], **clocks))
        self.graph.confirm_deletion("a", "mail", observed_at=later)
        self.assertEqual(self.graph.subgraph("a", "offer", **clocks).records, (OFFER,))
        self.assertFalse(self.graph.evidence_current(current, **clocks))

    def test_link_reaches_citation_without_a_lexical_match(self):
        from app.services.retrieval import rank_documents

        other = replace(OFFER, id="other", value="Elsewhere", source_id="other",
                        excerpt="Elsewhere offer")
        batch = [OFFER, other, *self._deadline("due", "Friday"),
                 *self._deadline("unrelated", "Monday", "other")]
        self.graph.add("a", batch)
        query = "Example"
        docs = {r.source_id: r.excerpt for r in batch}
        self.assertEqual(rank_documents(query, docs.items()), [(OFFER.source_id, OFFER.excerpt)])
        clocks = dict(valid_at=SEEN, known_at=SEEN)
        root, = self.graph.rank_roots("a", query, **clocks)
        view = self.graph.subgraph("a", root, **clocks)
        self.assertEqual(view.citations, ((OFFER.source_id, OFFER.excerpt),
                                          ("emails/due", "Due Friday")))
        self.assertEqual(self.graph.rank_roots("a", "unknown", **clocks), [])
        missing = self.graph.subgraph("a", "unknown", **clocks)
        self.assertFalse(self.graph.evidence_current(missing, **clocks))
