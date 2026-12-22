"""
MiroFish Client Service
Implements the full MiroFish multi-step API pipeline.
"""

import asyncio
import logging
import httpx
import io
import os
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

MIROFISH_BASE = "http://localhost:5001"
TIMEOUT = httpx.Timeout(300.0, connect=10.0)


class MiroFishClient:
    """Client for the MiroFish prediction engine."""

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = (base_url or os.getenv("MIROFISH_BASE_URL", MIROFISH_BASE)).rstrip("/")

    # ------------------------------------------------------------------
    # Step 1 – generate ontology from a text document
    # ------------------------------------------------------------------
    async def generate_ontology(self, context_text: str, query: str) -> str:
        """
        POST /api/graph/ontology/generate (multipart)
        Returns project_id.
        """
        file_content = context_text.encode("utf-8")
        files = {"files": ("context.txt", io.BytesIO(file_content), "text/plain")}
        data = {
            "simulation_requirement": query,
            "project_name": f"Prediction: {query[:60]}",
        }
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base_url}/api/graph/ontology/generate",
                files=files,
                data=data,
            )
            if r.is_error:
                raise RuntimeError(
                    f"Ontology generation HTTP {r.status_code}: {r.text}"
                )
            body = r.json()
        if not body.get("success"):
            raise RuntimeError(f"Ontology generation failed: {body.get('error')}")
        project_id = body["data"]["project_id"]
        logger.info(f"Ontology generated, project_id={project_id}")
        return project_id

    # ------------------------------------------------------------------
    # Step 2 – build knowledge graph (async task)
    # ------------------------------------------------------------------
    async def build_graph(self, project_id: str) -> str:
        """
        POST /api/graph/build → returns task_id.
        Polls /api/graph/task/{task_id} until complete.
        Returns graph_id.
        """
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base_url}/api/graph/build",
                json={"project_id": project_id},
            )
            if r.is_error:
                raise RuntimeError(f"Graph build start HTTP {r.status_code}: {r.text}")
            body = r.json()
        if not body.get("success"):
            raise RuntimeError(f"Graph build start failed: {body.get('error')}")
        task_id = body["data"]["task_id"]
        logger.info(f"Graph build started, task_id={task_id}")

        graph_id = await self._poll_task(task_id, label="graph build")
        logger.info(f"Graph built, graph_id={graph_id}")
        return graph_id

    # ------------------------------------------------------------------
    # Step 3 – create simulation
    # ------------------------------------------------------------------
    async def create_simulation(self, project_id: str, graph_id: str) -> str:
        """
        POST /api/simulation/create → returns simulation_id.
        """
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base_url}/api/simulation/create",
                json={"project_id": project_id, "graph_id": graph_id},
            )
            if r.is_error:
                raise RuntimeError(f"Simulation create HTTP {r.status_code}: {r.text}")
            body = r.json()
        if not body.get("success"):
            raise RuntimeError(f"Simulation create failed: {body.get('error')}")
        sim_id = body["data"]["simulation_id"]
        logger.info(f"Simulation created, simulation_id={sim_id}")
        return sim_id

    # ------------------------------------------------------------------
    # Step 4 – prepare simulation (generates agent profiles & config)
    # ------------------------------------------------------------------
    async def prepare_simulation(self, simulation_id: str) -> None:
        """
        POST /api/simulation/prepare → polls until ready.
        """
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base_url}/api/simulation/prepare",
                json={"simulation_id": simulation_id},
            )
            if r.is_error:
                raise RuntimeError(f"Simulation prepare HTTP {r.status_code}: {r.text}")
            body = r.json()
        if not body.get("success"):
            raise RuntimeError(f"Simulation prepare failed: {body.get('error')}")
        data = body["data"]
        if data.get("already_prepared"):
            logger.info("Simulation already prepared")
            return
        task_id = data.get("task_id")
        if task_id:
            await self._poll_task(task_id, label="simulation prepare")
        logger.info(f"Simulation {simulation_id} prepared")

    # ------------------------------------------------------------------
    # Step 5 – start simulation
    # ------------------------------------------------------------------
    async def start_simulation(self, simulation_id: str, *, platform: str, max_rounds: int) -> None:
        """
        POST /api/simulation/start
        """
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base_url}/api/simulation/start",
                json={"simulation_id": simulation_id, "platform": platform, "max_rounds": max_rounds},
            )
            if r.is_error:
                raise RuntimeError(f"Simulation start HTTP {r.status_code}: {r.text}")
            body = r.json()
        if not body.get("success"):
            raise RuntimeError(f"Simulation start failed: {body.get('error')}")
        logger.info(f"Simulation {simulation_id} started")

    # ------------------------------------------------------------------
    # Stop / cleanup
    # ------------------------------------------------------------------
    async def stop_simulation(self, simulation_id: str) -> None:
        """POST /api/simulation/stop — terminate the runner subprocess.

        The reddit/twitter runner stays alive in wait-for-commands mode after
        its rounds finish, so we explicitly stop it once the report is done to
        avoid orphaned processes piling up.
        """
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base_url}/api/simulation/stop",
                json={"simulation_id": simulation_id},
            )
            if r.is_error:
                raise RuntimeError(f"Simulation stop HTTP {r.status_code}: {r.text}")
        logger.info(f"Simulation {simulation_id} stopped")

    # ------------------------------------------------------------------
    # Status & results
    # ------------------------------------------------------------------
    async def get_run_status(self, simulation_id: str) -> Dict[str, Any]:
        """GET /api/simulation/{simulation_id}/run-status"""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(
                f"{self.base_url}/api/simulation/{simulation_id}/run-status"
            )
            r.raise_for_status()
            return r.json()

    async def generate_report(self, simulation_id: str) -> str:
        """
        POST /api/report/generate → polls until done → returns report_id.
        """
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(
                f"{self.base_url}/api/report/generate",
                json={"simulation_id": simulation_id},
            )
            r.raise_for_status()
            body = r.json()
        if not body.get("success"):
            raise RuntimeError(f"Report generate failed: {body.get('error')}")
        data = body["data"]
        report_id = data["report_id"]
        task_id = data.get("task_id")
        if task_id and not data.get("already_generated"):
            await self._poll_task(task_id, label="report generate")
        logger.info(f"Report ready: {report_id}")
        return report_id

    async def get_report(self, report_id: str) -> Dict[str, Any]:
        """GET /api/report/{report_id}"""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(f"{self.base_url}/api/report/{report_id}")
            r.raise_for_status()
            body = r.json()
        return body.get("data", {})

    async def get_report_by_simulation(self, simulation_id: str) -> Optional[Dict[str, Any]]:
        """GET /api/report/by-simulation/{simulation_id}"""
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                r = await client.get(
                    f"{self.base_url}/api/report/by-simulation/{simulation_id}"
                )
                if r.status_code == 404:
                    return None
                r.raise_for_status()
                body = r.json()
            return body.get("data")
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Detail / agents / graph (for the Agents + Causality Tree views)
    # ------------------------------------------------------------------
    async def get_simulation_detail(self, simulation_id: str) -> Dict[str, Any]:
        """GET /api/simulation/{simulation_id} → simulation state (incl. graph_id)."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(f"{self.base_url}/api/simulation/{simulation_id}")
            r.raise_for_status()
            body = r.json()
        return body.get("data", {})

    async def get_simulation_profiles(
        self, simulation_id: str, platform: str = "reddit"
    ) -> Dict[str, Any]:
        """GET /api/simulation/{simulation_id}/profiles → {platform, count, profiles}."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(
                f"{self.base_url}/api/simulation/{simulation_id}/profiles",
                params={"platform": platform},
            )
            r.raise_for_status()
            body = r.json()
        return body.get("data", {})

    async def get_graph_data(self, graph_id: str) -> Dict[str, Any]:
        """GET /api/graph/data/{graph_id} → {nodes, edges, node_count, edge_count}."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.get(f"{self.base_url}/api/graph/data/{graph_id}")
            r.raise_for_status()
            body = r.json()
        return body.get("data", {})

    # ------------------------------------------------------------------
    # Internal: poll a MiroFish task until completed or failed
    # ------------------------------------------------------------------
    async def _poll_task(
        self,
        task_id: str,
        label: str = "task",
        interval: float = 5.0,
        max_wait: float = 1800.0,
    ) -> Any:
        """Poll /api/graph/task/{task_id} until done. Returns result."""
        elapsed = 0.0
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            while elapsed < max_wait:
                await asyncio.sleep(interval)
                elapsed += interval
                r = await client.get(f"{self.base_url}/api/graph/task/{task_id}")
                if r.status_code == 404:
                    raise RuntimeError(f"{label} task {task_id} not found")
                r.raise_for_status()
                body = r.json()
                task = body.get("data", {})
                status = task.get("status", "")
                progress = task.get("progress", 0)
                message = task.get("message", "")
                logger.info(f"[{label}] {status} {progress}% – {message}")
                if status == "completed":
                    result = task.get("result", {})
                    # graph_id lives inside result for build tasks
                    return result.get("graph_id") or result
                if status == "failed":
                    raise RuntimeError(f"{label} task failed: {task.get('error', task.get('message'))}")
        raise TimeoutError(f"{label} did not complete within {max_wait}s")
