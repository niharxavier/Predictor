"""
Prediction Router
Runs the full MiroFish pipeline in the background and exposes status/results.
"""

import asyncio
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel

from app.services.mirofish_client import MiroFishClient

logger = logging.getLogger(__name__)
router = APIRouter()

# ── In-memory job store ────────────────────────────────────────────────────────
# { job_id: { status, message, simulation_id, report_id, report_data, created_at, updated_at } }
_jobs: Dict[str, Dict[str, Any]] = {}


def _job_update(job_id: str, **kwargs):
    _jobs[job_id].update(kwargs, updated_at=datetime.now().isoformat())


# ── Request / Response models ──────────────────────────────────────────────────
class PredictionRequest(BaseModel):
    query: str
    context_filters: Optional[list] = None
    simulation_rounds: int = 10
    platform: str = "reddit"
    use_relevant_context_only: bool = True


class PredictionResponse(BaseModel):
    simulation_id: str  # job_id used as the tracking ID for frontend
    status: str
    estimated_time_seconds: Optional[int] = None
    message: str


# ── Context helpers ────────────────────────────────────────────────────────────

def _collect_local_context(query: str, filters: Optional[list]) -> str:
    """
    Read locally stored OpenViking markdown files and format as plain text.
    Falls back gracefully if nothing is stored yet.
    """
    data_root = Path("./data/openviking")
    context_types = filters or ["emails", "calendar", "slack", "notion", "voice"]
    sections = []

    for ctx_type in context_types:
        folder = data_root / ctx_type
        if not folder.exists():
            continue
        files = sorted(folder.rglob("*.md"))[:20]  # cap per type
        if not files:
            continue
        section_lines = [f"\n=== {ctx_type.upper()} ==="]
        for f in files:
            try:
                section_lines.append(f.read_text(encoding="utf-8"))
            except Exception:
                pass
        sections.append("\n".join(section_lines))

    if not sections:
        return (
            "No personal data context available yet. "
            "Please connect Gmail or Calendar and ingest data first."
        )

    header = f"# Personal Context for: {query}\n\n"
    return header + "\n\n".join(sections)


# ── Background pipeline ────────────────────────────────────────────────────────

async def _run_pipeline(job_id: str, query: str, context_text: str):
    """Full MiroFish pipeline executed in the background."""
    mf = MiroFishClient()
    try:
        _job_update(job_id, status="running", message="Generating ontology…")
        project_id = await mf.generate_ontology(context_text, query)

        _job_update(job_id, message="Building knowledge graph…")
        graph_id = await mf.build_graph(project_id)

        _job_update(job_id, message="Creating simulation…")
        sim_id = await mf.create_simulation(project_id, graph_id)
        _job_update(job_id, simulation_id=sim_id)

        _job_update(job_id, message="Preparing agents…")
        await mf.prepare_simulation(sim_id)

        _job_update(job_id, message="Running simulation…")
        await mf.start_simulation(sim_id)

        # Poll until the simulation process finishes
        for _ in range(120):
            await asyncio.sleep(5)
            try:
                run_status = await mf.get_run_status(sim_id)
                runner = run_status.get("data", {})
                rs = runner.get("runner_status", "")
                if rs in ("completed", "stopped", "failed"):
                    break
                if rs == "not_started":
                    # give it a moment before first check
                    continue
            except Exception:
                pass

        _job_update(job_id, message="Generating report…")
        report_id = await mf.generate_report(sim_id)
        report_data = await mf.get_report(report_id)

        _job_update(
            job_id,
            status="completed",
            message="Simulation complete",
            report_id=report_id,
            report_data=report_data,
        )
        logger.info(f"[{job_id}] pipeline complete, report_id={report_id}")

    except Exception as exc:
        logger.error(f"[{job_id}] pipeline error: {exc}", exc_info=True)
        _job_update(job_id, status="failed", message=str(exc))


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("", response_model=PredictionResponse)
async def create_prediction(
    request_data: PredictionRequest,
    background_tasks: BackgroundTasks,
):
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "status": "starting",
        "message": "Collecting context…",
        "simulation_id": None,
        "report_id": None,
        "report_data": None,
        "query": request_data.query,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
    }

    context_text = _collect_local_context(
        request_data.query, request_data.context_filters
    )

    background_tasks.add_task(_run_pipeline, job_id, request_data.query, context_text)

    return PredictionResponse(
        simulation_id=job_id,
        status="running",
        estimated_time_seconds=600,
        message=(
            "Simulation pipeline started. "
            "This takes several minutes — polling for updates…"
        ),
    )


@router.get("/{job_id}/status")
async def get_simulation_status(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "simulation_id": job_id,
        "status": job["status"],
        "message": job.get("message", ""),
        "current_round": None,
        "total_rounds": None,
        "progress_percent": None,
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
    }


@router.get("/{job_id}/results")
async def get_simulation_results(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "completed":
        raise HTTPException(status_code=202, detail="Simulation not yet complete")

    report = job.get("report_data") or {}
    return {
        "simulation_id": job_id,
        "query": job.get("query", ""),
        "status": job["status"],
        "report": report,
        "agents": [],
        "timeline": [],
        "context_used": {},
    }


@router.get("/list")
async def list_simulations():
    jobs = [
        {
            "simulation_id": jid,
            "query": j.get("query", ""),
            "status": j["status"],
            "created_at": j["created_at"],
        }
        for jid, j in _jobs.items()
    ]
    return {"simulations": sorted(jobs, key=lambda x: x["created_at"], reverse=True)}
