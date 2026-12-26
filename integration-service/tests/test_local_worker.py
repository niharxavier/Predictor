"""Replay synthetic jobs against a temporary SQLite file."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import Mock, patch

from app.services.checkpoints import LocalCheckpoints
from app.services.local_worker import RetryableStepError, run_local, submit_local


PAYLOAD = {"query": "SYNTHETIC_DEADLINE", "simulation_rounds": 10}
IDS = {"ontology": "project", "graph": "graph-id", "create": "runner",
       "generate_report": "report"}


class LocalWorkerTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "local.sqlite"
        self.store = LocalCheckpoints(self.path)
        self.calls = Counter()
        self.delays = []

    def execute(self, saved):
        self.calls[saved.next_step] += 1
        return IDS.get(saved.next_step)

    def test_replay_after_reopen_runs_once(self):
        job = submit_local(self.store, "alice", "key", PAYLOAD, self.execute)
        reopened = LocalCheckpoints(self.path)
        replay = submit_local(reopened, "alice", "key", dict(reversed(list(PAYLOAD.items()))),
                              self.execute)
        self.assertEqual(job, replay)
        self.assertEqual(reopened.load("alice", job).status, "complete")
        self.assertEqual(self.calls, Counter("ontology graph create prepare start run "
                                             "generate_report fetch_report".split()))
        self.assertNotIn(b"SYNTHETIC_DEADLINE", self.path.read_bytes())

    def test_simultaneous_duplicates_launch_one_worker(self):
        barrier = Barrier(8)

        def submit(_):
            barrier.wait(timeout=10)
            return submit_local(self.store, "alice", "key", PAYLOAD, self.execute)

        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(submit, range(8)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(self.calls["generate_report"], 1)
        self.assertEqual(self.calls["fetch_report"], 1)
        self.assertEqual(self.store.load("alice", ids[0]).status, "complete")

    def test_changed_payload_rejected_and_owner_scoped(self):
        job, _ = self.store.submit("alice", "key", PAYLOAD)
        with self.assertRaises(ValueError):
            self.store.submit("alice", "key", dict(PAYLOAD, simulation_rounds=20))
        other, _ = self.store.submit("bob", "key", PAYLOAD)
        fresh, _ = self.store.submit("alice", "new", PAYLOAD)
        self.assertEqual(len({job, other, fresh}), 3)
        self.assertIsNone(self.store.load("bob", job))

    def test_failed_insert_rolls_back_key(self):
        with patch.object(self.store, "_insert", side_effect=RuntimeError()), self.assertRaises(RuntimeError):
            self.store.submit("alice", "key", PAYLOAD)
        job, created = LocalCheckpoints(self.path).submit("alice", "key", PAYLOAD)
        self.assertTrue(created)
        self.assertEqual(self.store.load("alice", job).status, "pending")

    def test_each_step_has_its_own_budget(self):
        def flaky(saved):
            output = self.execute(saved)
            if saved.next_step in ("graph", "run") and self.calls[saved.next_step] < 3:
                raise RetryableStepError()
            return output

        job = submit_local(self.store, "alice", "key", PAYLOAD, flaky, wait=self.delays.append)
        self.assertEqual(self.delays, [0.25, 0.5, 0.25, 0.5])
        self.assertEqual(self.store.load("alice", job).status, "complete")
        self.assertEqual(self.calls["generate_report"], 1)

    def test_exhaustion_survives_reopen_and_duplicate(self):
        job, _ = self.store.submit("alice", "key", PAYLOAD)
        fail = Mock(side_effect=RetryableStepError())
        with self.assertRaises(InterruptedError):
            run_local(self.store, "alice", job, fail, wait=Mock(side_effect=InterruptedError()))
        reopened = LocalCheckpoints(self.path)
        result = run_local(reopened, "alice", job, fail, wait=self.delays.append)
        self.assertEqual(result.status, "failed")
        self.assertEqual(self.delays, [0.5])
        self.assertEqual(submit_local(reopened, "alice", "key", PAYLOAD, fail), job)
        self.assertEqual(fail.call_count, 3)

    def test_last_reserved_attempt_cannot_be_replayed(self):
        job, _ = self.store.submit("alice", "key", PAYLOAD)
        self.store.advance("alice", job, "initialize")
        saved = self.store.load("alice", job)
        for attempt in (1, 2, 3):
            self.assertEqual(self.store.reserve_attempt(saved, 3), attempt)
        result = run_local(LocalCheckpoints(self.path), "alice", job, self.execute)
        self.assertEqual(result.status, "failed")
        self.assertFalse(self.calls)

    def test_unclassified_error_is_never_retried(self):
        fail = Mock(side_effect=TimeoutError())
        with self.assertRaises(TimeoutError):
            submit_local(self.store, "alice", "key", PAYLOAD, fail, wait=self.delays.append)
        job = submit_local(self.store, "alice", "key", PAYLOAD, fail)
        self.assertEqual(self.store.load("alice", job).status, "failed")
        self.assertEqual(fail.call_count, 1)
        self.assertFalse(self.delays)

    def test_missing_output_id_fails_without_retry(self):
        invalid = Mock(return_value=None)
        with self.assertRaises(ValueError):
            submit_local(self.store, "alice", "key", PAYLOAD, invalid)
        job = submit_local(self.store, "alice", "key", PAYLOAD, invalid)
        self.assertEqual(self.store.load("alice", job).status, "failed")
        self.assertEqual(invalid.call_count, 1)
