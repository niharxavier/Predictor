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

    async def test_success_stage_timings_omit_inputs_and_report(self):
        self.worker.get_run_status.return_value = status("completed")
        self.worker.get_report.return_value = {"summary": "REPORT_BODY"}
        ticks = range(0, 30_000_000, 1_250_000)
        with (
            patch.object(api, "perf_counter_ns", side_effect=ticks),
            patch.object(api, "_prediction_context", return_value="DOCUMENT_BODY"),
            self.assertLogs("app", level="INFO") as logs,
        ):
            await api._run_pipeline("job", "user", "scope", api.PredictionRequest(query="QUERY_BODY"))
        stages = ("initialize context ontology graph create prepare start run "
                  "generate_report fetch_report complete cleanup").split()
        self.assertEqual([r.getMessage() for r in logs.records], [
            f"prediction job=job stage={name} outcome=ok duration_ms=1.250 error=-"
            for name in stages
        ])

    async def test_failed_task_does_not_log_upstream_text(self):
        # Exercise the actual poller with a task that echoes its source document.
        runner = MiroFishClient("http://runner")
        self.worker.build_graph.side_effect = runner._poll_task
        self.worker.generate_ontology.return_value = "task"
        task = {"status": "failed", "message": "DOCUMENT_BODY", "error": "DOCUMENT_BODY"}
        client = httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"data": task})
        ))
        with patch.object(httpx, "AsyncClient", return_value=client), self.assertLogs("app") as logs:
            await api._run_pipeline("job", "user", "scope", api.PredictionRequest(query="Deadline?"))
        self.assertNotIn("DOCUMENT_BODY", str(logs.output))
        self.assertIn("stage=graph outcome=failed", logs.output[-2])
        self.assertIn("stage=persist_failure outcome=ok", logs.output[-1])
        self.assertEqual(self.db.update_simulation.call_args.kwargs["error"], "Prediction stage failed")
        self.worker.create_simulation.assert_not_awaited()

    async def test_cleanup_failure_preserves_success_and_redacts_exception(self):
        self.worker.get_run_status.return_value = status("completed")
        self.worker.stop_simulation.side_effect = RuntimeError("DOCUMENT_BODY")
        with self.assertLogs("app") as logs:
            updates = await self.run_job()
        self.assertEqual([u["status"] for u in updates], ["complete"])
        self.assertIn("stage=cleanup outcome=failed", logs.output[-1])
        self.assertNotIn("DOCUMENT_BODY", str(logs.output))
        self.assertIsNone(logs.records[-1].exc_info)

    async def test_failed_error_write_is_recorded_without_traceback(self):
        self.worker.generate_ontology.side_effect = httpx.ReadTimeout("DOCUMENT_BODY")
        self.db.update_simulation.side_effect = [None, RuntimeError("DATABASE_BODY")]
        with self.assertLogs("app", level="ERROR") as logs:
            await api._run_pipeline("job", "user", "scope", api.PredictionRequest(query="Deadline?"))
        self.assertEqual(len(logs.records), 2)
        self.assertIn("stage=ontology outcome=failed", logs.output[0])
        self.assertIn("error=Simulation timed out", logs.output[0])
        self.assertIn("stage=persist_failure outcome=failed", logs.output[1])
        self.assertNotIn("_BODY", str(logs.output))

    async def test_cancelled_run_is_timed_and_still_propagates(self):
        self.worker.get_run_status.side_effect = asyncio.CancelledError()
        with self.assertLogs("app") as logs, self.assertRaises(asyncio.CancelledError):
            await self.run_job()
        self.assertIn("stage=run outcome=cancelled", logs.output[-2])
        self.assertIn("stage=cleanup outcome=ok", logs.output[-1])
        self.worker.generate_report.assert_not_awaited()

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
