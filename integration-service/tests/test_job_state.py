"""Exercise the worker and Supabase adapter against a synthetic single row."""
from itertools import product
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from app.routers import prediction as api
from app.services import supabase_client as db


class FakeTable:
    def __init__(self):
        self.row = {"id": "job", "user_id": "alice", "status": "pending"}
        self.attempts = 0

    def update(self, fields):
        self.fields = fields
        self.filters = {}
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def execute(self):
        self.attempts += 1
        if not self.filters.items() <= self.row.items():
            return SimpleNamespace(data=[])
        self.row.update(self.fields)
        return SimpleNamespace(data=[self.row.copy()])


class JobStateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.table = FakeTable()
        client = self.enterContext(patch.object(db, "get_client"))
        client.return_value.table.return_value = self.table

    def test_all_state_pairs(self):
        states = ("pending", "running", "complete", "failed")
        legal = {("pending", "running"), ("running", "complete"), ("running", "failed")}
        for current, target in product(states, repeat=2):
            with self.subTest(current=current, target=target):
                self.table.row["status"] = current
                args = dict(user_id="alice", expected_status=current, status=target)
                if (current, target) in legal:
                    db.update_simulation("job", **args)
                    self.assertEqual(self.table.row["status"], target)
                else:
                    with self.assertRaises(ValueError):
                        db.update_simulation("job", **args)
                    self.assertEqual(self.table.row["status"], current)
        self.assertEqual(self.table.attempts, 3)

    def test_unknown_states_and_terminal_metadata_rejected_before_io(self):
        for current, fields in (
            ("unknown", {"status": "running"}),
            ("running", {"status": "completed"}),  # HTTP alias only
            ("failed", {"result": "late"}),
            ("complete", {"mirofish_simulation_id": "late"}),
        ):
            with self.subTest(current=current, fields=fields), self.assertRaises(ValueError):
                db.update_simulation("job", user_id="alice", expected_status=current, **fields)
        self.assertEqual(self.table.attempts, 0)

    def test_wrong_id_or_owner_cannot_claim(self):
        for job, user in (("other", "alice"), ("job", "bob")):
            with self.assertRaises(db.JobConflict):
                db.update_simulation(job, user_id=user, expected_status="pending", status="running")
        self.assertEqual(self.table.row["status"], "pending")

    async def run_worker(self):
        await api._run_pipeline("job", "alice", "scope", api.PredictionRequest(query="Synthetic"))

    async def test_duplicate_or_stale_worker_cannot_fail_existing_job(self):
        with patch.object(api, "MiroFishClient") as client:
            for state in ("running", "complete", "failed"):
                self.table.row["status"] = state
                before = self.table.row.copy()
                with self.assertLogs(api.logger, level="ERROR") as logs:
                    await self.run_worker()
                self.assertIn("Job state conflict", logs.output[0])
                self.assertEqual(self.table.row, before)
            client.assert_not_called()
        self.assertEqual(self.table.attempts, 3)

    async def test_initialization_failure_after_claim(self):
        with patch.object(api, "MiroFishClient", side_effect=RuntimeError()), self.assertLogs(api.logger):
            await self.run_worker()
        self.assertEqual(self.table.row["status"], "failed")
        self.assertEqual(self.table.attempts, 2)

    async def test_late_report_cannot_replace_terminal_outcome(self):
        async def finish_elsewhere(report_id):
            self.table.row.update(status="failed", error="stopped")
            return {"summary": "late"}

        with (
            patch.object(api, "MiroFishClient", autospec=True) as client,
            patch.object(api.OpenVikingClient, "for_user"),
            patch.object(api, "_prediction_context", return_value="synthetic"),
            patch.object(api, "_wait_for_completion"),
            self.assertLogs(api.logger, level="ERROR"),
        ):
            worker = client.return_value
            worker.create_simulation.return_value = "sim"
            worker.get_report.side_effect = finish_elsewhere
            await self.run_worker()
            worker.stop_simulation.assert_awaited_once_with("sim")
        self.assertEqual(self.table.row["status"], "failed")
        self.assertEqual(self.table.row["error"], "stopped")
        self.assertNotIn("result", self.table.row)
        self.assertEqual(self.table.attempts, 3)
