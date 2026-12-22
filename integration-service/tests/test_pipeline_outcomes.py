"""Run the real prediction worker against synthetic runner responses."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.routers import prediction as api
from app.services.mirofish_client import MiroFishClient


def status(state):
    return {"success": True, "data": {"simulation_id": "sim", "runner_status": state}}


class PipelineOutcomes(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = self.enterContext(patch.object(api, "supabase_client"))
        self.worker = self.enterContext(
            patch.object(api, "MiroFishClient", autospec=True)
        ).return_value
        self.worker.create_simulation.return_value = "sim"
        self.worker.generate_report.return_value = "report"
        self.worker.get_report.return_value = {"summary": "synthetic"}
        self.enterContext(patch.object(api.OpenVikingClient, "for_user"))
        self.enterContext(patch.object(api, "_prediction_context", return_value="synthetic"))
        self.enterContext(patch.object(api.asyncio, "sleep", new_callable=AsyncMock))
        self.enterContext(patch.object(api.logger, "error"))

    async def run_job(self):
        await api._run_pipeline("job", "user", "scope", api.PredictionRequest(query="Deadline?"))
        self.worker.stop_simulation.assert_awaited_once_with("sim")
        return [call.kwargs for call in self.db.update_simulation.call_args_list
                if call.kwargs.get("status") in ("complete", "failed")]

    async def check_failure(self, reason):
        updates = await self.run_job()
        self.worker.generate_report.assert_not_awaited()
        self.worker.get_report.assert_not_awaited()
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0]["status"], "failed")
        self.assertEqual(updates[0]["error"], reason)
        self.assertNotIn("result", updates[0])

    async def test_start_payload(self):
        # Keep the real start client and capture its serialized HTTP request.
        self.worker.start_simulation.side_effect = MiroFishClient("http://runner").start_simulation
        self.worker.get_run_status.return_value = status("completed")
        sent = []

        def capture(request):
            sent.append((request.method, str(request.url), json.loads(request.content)))
            return httpx.Response(200, json={"success": True})

        for settings, platform, rounds in (
            ({}, "reddit", 10),
            ({"platform": "reddit", "simulation_rounds": 50}, "reddit", 50),
            ({"platform": "twitter", "simulation_rounds": 1}, "twitter", 1),
            ({"platform": "parallel", "simulation_rounds": 7}, "parallel", 7),
        ):
            with self.subTest(settings=settings):
                sent.clear()
                client = httpx.AsyncClient(transport=httpx.MockTransport(capture))
                with patch.object(httpx, "AsyncClient", return_value=client):
                    request = api.PredictionRequest(query="Deadline?", **settings)
                    await api._run_pipeline("job", "user", "scope", request)
                self.assertEqual(sent, [
                    ("POST", "http://runner/api/simulation/start",
                     {"simulation_id": "sim", "platform": platform, "max_rounds": rounds})
                ])

    async def test_only_completion_generates_one_report(self):
        self.worker.get_run_status.side_effect = [
            status("idle"), status("starting"), httpx.ReadTimeout("temporary"),
            status("running"), status("paused"), status("completed"),
        ]
        updates = await self.run_job()
        self.assertEqual(self.worker.get_run_status.await_count, 6)
        self.worker.generate_report.assert_awaited_once_with("sim")
        self.worker.get_report.assert_awaited_once_with("report")
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0]["status"], "complete")
        self.assertEqual(updates[0]["result"], {"summary": "synthetic"})

    async def test_failed(self):
        self.worker.get_run_status.side_effect = [status("failed"), status("completed")]
        await self.check_failure("Simulation failed")
        self.assertEqual(self.worker.get_run_status.await_count, 1)

    async def test_stopped(self):
        self.worker.get_run_status.side_effect = [status("stopping"), status("stopped")]
        await self.check_failure("Simulation stopped")
        self.assertEqual(self.worker.get_run_status.await_count, 2)

    async def test_poll_limit(self):
        self.worker.get_run_status.return_value = status("running")
        await self.check_failure("Simulation timed out")
        self.assertEqual(self.worker.get_run_status.await_count, 120)

    async def test_unreachable_runner(self):
        self.worker.get_run_status.side_effect = httpx.ConnectError("unavailable")
        await self.check_failure("Simulation timed out")
        self.assertEqual(self.worker.get_run_status.await_count, 120)

    async def test_unconfirmed_completion(self):
        self.worker.get_run_status.return_value = {**status("completed"), "success": False}
        await self.check_failure("Invalid simulation status")

    async def test_wrong_simulation(self):
        response = status("completed")
        response["data"]["simulation_id"] = "other"
        self.worker.get_run_status.return_value = response
        await self.check_failure("Invalid simulation status")

    async def test_missing_state(self):
        self.worker.get_run_status.return_value = {"success": True, "data": None}
        await self.check_failure("Invalid simulation status")

    async def test_wall_clock_limit_interrupts_stalled_poll(self):
        async def stall(sim_id):
            await asyncio.Event().wait()

        self.worker.get_run_status.side_effect = stall
        with patch.object(api, "_RUN_TIMEOUT_SECONDS", 0):
            await asyncio.wait_for(self.check_failure("Simulation timed out"), timeout=1)
        self.assertEqual(self.worker.get_run_status.await_count, 1)

    async def test_completion_on_last_poll(self):
        self.worker.get_run_status.side_effect = [status("running")] * 119 + [status("completed")]
        updates = await self.run_job()
        self.assertEqual(self.worker.get_run_status.await_count, 120)
        self.worker.generate_report.assert_awaited_once_with("sim")
        self.assertEqual([update["status"] for update in updates], ["complete"])

    async def test_unknown_state(self):
        self.worker.get_run_status.return_value = status("unexpected")
        await self.check_failure("Invalid simulation status")
