"""Exercise real HTTP routing with synthetic identity, storage and worker."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import FastAPI

from app.routers import prediction as api


class PredictionAPI(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = FastAPI()
        self.app.include_router(api.router, prefix="/api/predict")
        self.app.dependency_overrides[api.require_user] = lambda: SimpleNamespace(id="alice")
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://test/api/predict/"
        )
        self.addAsyncCleanup(self.client.aclose)
        self.db = self.enterContext(patch.object(api, "supabase_client"))

    async def test_auth_required(self):
        self.app.dependency_overrides.clear()
        response = await self.client.get("job/status")
        self.assertEqual(response.status_code, 401)
        self.db.get_simulation.assert_not_called()

    async def test_missing_or_foreign_job(self):
        self.db.get_simulation.return_value = None
        for endpoint in ("status", "results"):
            response = await self.client.get("foreign/" + endpoint)
            self.assertEqual(response.status_code, 404)
            self.db.get_simulation.assert_called_with("foreign", "alice")

    async def test_invalid_run_settings_never_enqueue(self):
        self.db.get_openviking_key.return_value = {"ov_user_id": "scope"}
        self.db.insert_simulation.return_value = {"id": "job"}
        with patch.object(api, "_run_pipeline", new_callable=AsyncMock) as run:
            for field, values in (
                ("platform", ["unknown", "", None, 1]),
                ("simulation_rounds", [0, -1, 1.5, 2.0, True, "10", None]),
            ):
                for value in values:
                    with self.subTest(field=field, value=value):
                        response = await self.client.post(
                            "http://test/api/predict", json={"query": "Deadline?", field: value}
                        )
                        self.assertEqual(response.status_code, 422)
            self.db.insert_simulation.assert_not_called()
            run.assert_not_called()

    async def test_create_job(self):
        self.db.get_openviking_key.return_value = {"ov_user_id": "scope"}
        self.db.insert_simulation.return_value = {"id": "job"}
        with patch.object(api, "_run_pipeline", new_callable=AsyncMock) as run:
            response = await self.client.post("http://test/api/predict", json={"query": "Deadline?"})
            await asyncio.sleep(0)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["simulation_id"], "job")
            run.assert_awaited_once()
            self.assertEqual(run.await_args.args[:3], ("job", "alice", "scope"))

    async def test_unfinished_results_do_not_disclose_report(self):
        for state in ("pending", "running", "failed"):
            self.db.get_simulation.return_value = {"status": state, "result": "hidden"}
            response = await self.client.get("job/results")
            self.assertEqual(response.status_code, 202)
            self.assertNotIn("hidden", response.text)

    async def test_completed_contract(self):
        self.db.get_simulation.return_value = dict(
            status="complete", created_at="start", updated_at="end", result={"summary": "Friday"}
        )
        for endpoint in ("status", "results"):
            response = await self.client.get("job/" + endpoint)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["status"], "completed")
            self.assertEqual(response.json()["simulation_id"], "job")
        self.assertEqual(response.json()["report"], {"summary": "Friday"})

    async def test_invalid_sources_rejected_before_job_creation(self):
        for source in ("../bob", "/tmp", "other", "emails/subfolder"):
            with self.subTest(source=source):
                response = await self.client.post(
                    "http://test/api/predict",
                    json={"query": "Deadline?", "context_filters": ["emails", source]},
                )
                self.assertEqual(response.status_code, 422)
        self.db.insert_simulation.assert_not_called()
