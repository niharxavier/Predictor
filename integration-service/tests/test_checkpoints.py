"""On-disk recovery tests using only synthetic IDs and temporary files."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app.services.checkpoints import CheckpointConflict, LocalCheckpoints


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "jobs.sqlite"
        self.store = LocalCheckpoints(self.path)
        self.store.create("alice", "job")

    def reopen(self):
        self.store = LocalCheckpoints(self.path)
        return self.store.load("alice", "job")

    def test_resume_after_every_boundary(self):
        steps = [
            ("initialize", None), ("ontology", "project"), ("graph", "graph-id"),
            ("create", "sim"), ("prepare", None), ("start", None), ("run", None),
            ("generate_report", "report"), ("fetch_report", None),
        ]
        for step, output in steps:
            with self.subTest(step=step):
                saved = self.reopen()
                self.assertEqual(saved.next_step, step)
                self.assertEqual(saved.status, "pending" if step == "initialize" else "running")
                self.store.advance("alice", "job", saved.next_step, output_id=output)
        done = self.reopen()
        self.assertEqual((done.status, done.next_step), ("complete", None))
        self.assertEqual((done.project_id, done.graph_id, done.simulation_id, done.report_id),
                         ("project", "graph-id", "sim", "report"))
        with self.assertRaises(CheckpointConflict):
            self.store.fail("alice", "job", "fetch_report")
        self.assertEqual(self.reopen(), done)

    def test_same_job_id_is_scoped_to_owner(self):
        self.assertIsNone(self.store.load("bob", "job"))
        with self.assertRaises(CheckpointConflict):
            self.store.advance("bob", "job", "initialize")
        self.store.create("bob", "job")
        self.store.advance("bob", "job", "initialize")
        self.assertEqual(self.reopen().status, "pending")
        self.assertEqual(self.store.load("bob", "job").status, "running")

    def test_stale_writer_cannot_replace_id_or_reset_progress(self):
        self.store.advance("alice", "job", "initialize")
        stale = LocalCheckpoints(self.path)
        old = stale.load("alice", "job")
        self.store.advance("alice", "job", "ontology", output_id="first")
        with self.assertRaises(CheckpointConflict):
            stale.advance("alice", "job", old.next_step, output_id="second")
        with self.assertRaises(CheckpointConflict):
            stale.create("alice", "job")
        saved = self.reopen()
        self.assertEqual((saved.next_step, saved.project_id), ("graph", "first"))

    def test_failed_checkpoint_stays_terminal(self):
        self.store.advance("alice", "job", "initialize")
        self.store.fail("alice", "job", "ontology")
        saved = self.reopen()
        self.assertEqual((saved.status, saved.next_step), ("failed", None))
        with self.assertRaises(CheckpointConflict):
            self.store.advance("alice", "job", "ontology", output_id="late")
        self.assertEqual(self.reopen(), saved)

    def test_invalid_output_or_skipped_step_cannot_move_cursor(self):
        with self.assertRaises(ValueError):
            self.store.advance("alice", "job", "initialize", output_id="unexpected")
        self.store.advance("alice", "job", "initialize")
        with self.assertRaises(ValueError):
            self.store.advance("alice", "job", "ontology", output_id=" ")
        with self.assertRaises(CheckpointConflict):
            self.store.advance("alice", "job", "graph", output_id="early")
        self.assertEqual(self.reopen().next_step, "ontology")

    def test_aborted_write_recovers_previous_step_and_id(self):
        self.store.advance("alice", "job", "initialize")
        before = self.reopen()
        db = sqlite3.connect(self.path)
        try:
            db.execute("""CREATE TRIGGER abort_checkpoint AFTER UPDATE ON checkpoints
                          BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END""")
        finally:
            db.close()
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.advance("alice", "job", "ontology", output_id="uncommitted")
        self.assertEqual(self.reopen(), before)
