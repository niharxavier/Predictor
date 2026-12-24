"""
Prediction Router
Runs the full MiroFish pipeline in the background and exposes status/results.

Every route requires a valid Supabase JWT. Simulations are scoped to the caller
and persisted in the Supabase `simulations` table (not in-memory), so they are
isolated per user and survive restarts. Context is read from the caller's
OpenViking namespace.
"""

import asyncio
from contextlib import contextmanager, suppress
from time import perf_counter_ns
from hashlib import sha256
from itertools import islice
import logging
import os
from pathlib import Path
import re
import stat
from typing import List, Literal, Optional, get_args

from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.security import AuthedUser, require_user
from app.services import supabase_client
from app.services.supabase_client import JobConflict
from app.services.mirofish_client import MiroFishClient
from app.services.openviking_client import ContextReadError, OpenVikingClient
from app.services.retrieval import evidence_excerpt, rank_documents

logger = logging.getLogger(__name__)
router = APIRouter()

# DB status values are pending|running|complete|failed. The frontend polls for
# "completed", so translate on the way out.
_STATUS_OUT = {"complete": "completed"}

# Hold references to detached pipeline tasks so they aren't garbage-collected
# mid-run (asyncio only keeps weak refs to tasks).
_BG_TASKS: set = set()


def _out_status(db_status: str) -> str:
    return _STATUS_OUT.get(db_status, db_status)


ContextSource = Literal["emails", "calendar", "drive", "slack", "notion", "voice"]
_CONTEXT_SOURCES = get_args(ContextSource)
_LOCAL_ROOT = Path("data/openviking")


def _plain_directory(path: Path) -> bool:
    # Reject Windows junctions as well as symbolic links.
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        raise ContextReadError() from None
    return stat.S_ISDIR(info.st_mode) and not (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _markdown_files(folder: Path):
    if not _plain_directory(folder):
        return
    def failed_walk(error):
        raise ContextReadError() from None

    for directory, children, names in os.walk(folder, onerror=failed_walk):
        current = Path(directory)
        children[:] = [name for name in children if _plain_directory(current / name)]
        for name in names:
            if not name.endswith(".md"):
                continue
            path = current / name
            try:
                info = path.lstat()
            except OSError:
                raise ContextReadError() from None
            if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                yield path


class PredictionRequest(BaseModel):
    query: str
    context_filters: Optional[List[ContextSource]] = None
    simulation_rounds: int = Field(default=10, strict=True, gt=0)
    platform: Literal["reddit", "twitter", "parallel"] = "reddit"
    use_relevant_context_only: bool = True


class PredictionResponse(BaseModel):
    simulation_id: str
    status: str
    estimated_time_seconds: Optional[int] = None
    message: str


def _body_digest(text: str) -> bytes:
    return sha256(text.strip().encode("utf-8")).digest()


def _local_documents(folder: Path):
    for path in sorted(_markdown_files(folder)):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            raise ContextReadError() from None
        yield path.relative_to(folder).as_posix(), text


def _unique_documents(documents, emitted: set[bytes]):
    """Suppress duplicate bodies before they can consume a selection slot."""
    seen = set()
    for source_id, text in documents:
        if not text.strip():
            continue
        digest = _body_digest(text)
        if digest in seen or digest in emitted:
            continue
        seen.add(digest)
        yield source_id, text


def _sources(ov_user_id, filters):
    if not ov_user_id or not re.fullmatch(r"[A-Za-z0-9_-]+", ov_user_id):
        raise ValueError("Invalid context namespace")
    sources = _CONTEXT_SOURCES if filters is None else tuple(dict.fromkeys(filters))
    if any(source not in _CONTEXT_SOURCES for source in sources):
        raise ValueError("Unknown context source")
    return sources


def _collect_local_context(
    ov_user_id: str, query: str, filters: Optional[list], *, use_relevant_context_only: bool = True
) -> str:
    """Read the user's locally-stored OpenViking markdown and format as text.

    Falls back gracefully when the user has not ingested anything yet. Reads
    only from the caller's namespaced directory so context never leaks between
    users.
    """
    context_types = _sources(ov_user_id, filters)
    data_root = _LOCAL_ROOT / ov_user_id
    if context_types and not all(_plain_directory(p) for p in (_LOCAL_ROOT.parent, _LOCAL_ROOT, data_root)):
        context_types = ()
    groups = ((source, _local_documents(data_root / source)) for source in context_types)
    return _format_context(query, groups, use_relevant_context_only)


async def _prediction_context(ov_user_id, request, storage):
    if storage.ov_user_id != ov_user_id:
        raise ContextReadError()
    if not storage.sdk_available:
        return _collect_local_context(
            ov_user_id, request.query, request.context_filters,
            use_relevant_context_only=request.use_relevant_context_only,
        )
    groups = []
    for source in _sources(ov_user_id, request.context_filters):
        documents = await storage.prediction_documents(source)
        groups.append((source, sorted(documents.items())))
    return _format_context(request.query, groups, request.use_relevant_context_only)


def _format_context(query, groups, use_relevant_context_only):
    MAX_PER_FILE = 2000
    MAX_TOTAL = 50000
    MAX_FILES_PER_TYPE = 15

    header = f"# Personal Context for: {query}\n\n"[:MAX_TOTAL]
    remaining = MAX_TOTAL - len(header)
    parts = [header]
    emitted = set()
    for ctx_type, rows in groups:
        prefix = ("\n\n" if len(parts) > 1 else "") + f"\n=== {ctx_type.upper()} ===\n"
        if remaining <= len(prefix):
            continue
        documents = _unique_documents(rows, emitted)
        if use_relevant_context_only:
            selected = rank_documents(query, documents, MAX_FILES_PER_TYPE)
        else:
            selected = islice(documents, MAX_FILES_PER_TYPE)

        for source_id, body in selected:
            label = f"[source: {ctx_type}/{quote(source_id)}]\n"
            limit = min(MAX_PER_FILE, remaining - len(prefix) - len(label))
            if limit <= 0:
                break
            excerpt = evidence_excerpt(query, body, limit) if use_relevant_context_only else body[:limit]
            emitted.add(_body_digest(body))
            parts.extend((prefix, label, excerpt))
            remaining -= len(prefix) + len(label) + len(excerpt)
            prefix = "\n"

    if len(parts) == 1:
        fallback = f"""# Personal Context for: {query}

No connected personal data was available for this user yet.

Use the scenario below as the complete context for a smoke-test prediction:

## Scenario
The user asked: "{query}"

## Relevant entities
- User: the person making the decision.
- Goal: the desired outcome implied by the user's question.
- Plan: the concrete action the user is considering.
- Time commitment: the effort, schedule, and consistency required.
- Skill growth: the capability the user may improve by following the plan.
- Opportunity outcome: possible academic, career, interview, or personal results.
- Tradeoff: competing priorities such as time, motivation, burnout, or missed alternatives.

## Relationships
- The user is considering the plan.
- The plan supports the goal when done consistently.
- Time commitment influences skill growth.
- Skill growth influences opportunity outcome.
- Tradeoff may reduce consistency or change the outcome.

## Prediction task
Simulate likely consequences, second-order effects, risks, and practical recommendations for the user's question.
"""
        return fallback[:MAX_TOTAL]

    return "".join(parts)


_RUN_TIMEOUT_SECONDS = 600
_MAX_STATUS_POLLS = 120


async def _wait_for_completion(mf: MiroFishClient, sim_id: str) -> None:
    """Permit reporting only after the requested runner confirms completion."""
    try:
        # Bound elapsed time as well as attempts, including stalled HTTP requests.
        async with asyncio.timeout(_RUN_TIMEOUT_SECONDS):
            for attempt in range(_MAX_STATUS_POLLS):
                if attempt:
                    await asyncio.sleep(5)
                try:
                    response = await mf.get_run_status(sim_id)
                except httpx.RequestError:
                    continue

                if not isinstance(response, dict) or response.get("success") is not True:
                    raise RuntimeError("Invalid simulation status")
                data = response.get("data")
                if not isinstance(data, dict) or data.get("simulation_id") != sim_id:
                    raise RuntimeError("Invalid simulation status")
                state = data.get("runner_status")
                if state == "completed":
                    return
                if state in ("failed", "stopped"):
                    raise RuntimeError(f"Simulation {state}")
                if state not in ("idle", "starting", "running", "paused", "stopping"):
                    raise RuntimeError("Invalid simulation status")
    except TimeoutError:
        raise TimeoutError("Simulation timed out") from None
    raise TimeoutError("Simulation timed out")


def _safe_failure(exc: BaseException) -> str:
    # Upstream errors can echo the prompt, source text or a whole response.
    if isinstance(exc, JobConflict):
        return "Job state conflict"
    if isinstance(exc, ContextReadError):
        return "Could not read prediction context"
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return "Simulation timed out"
    if isinstance(exc, httpx.HTTPError):
        return "Simulation service request failed"
    if isinstance(exc, RuntimeError) and exc.args in (
        ("Simulation failed",), ("Simulation stopped",), ("Invalid simulation status",),
    ):
        return exc.args[0]
    return "Prediction stage failed"


@contextmanager
def _stage(job_id: str, name: str):
    """Emit one monotonic duration per attempt, without exception text or tracebacks."""
    started = perf_counter_ns()
    outcome, error = "ok", "-"
    try:
        yield
    except asyncio.CancelledError:
        outcome = "cancelled"
        raise
    except Exception as exc:
        outcome, error = "failed", _safe_failure(exc)
        raise
    finally:
        elapsed = (perf_counter_ns() - started) / 1_000_000
        logger.log(
            logging.ERROR if outcome == "failed" else logging.INFO,
            "prediction job=%s stage=%s outcome=%s duration_ms=%.3f error=%s",
            job_id, name, outcome, elapsed, error,
        )


async def _run_pipeline(simulation_id: str, user_id: str, ov_user_id: str, request: PredictionRequest):
    """Full MiroFish pipeline executed in the background for one user."""
    sim_id = None
    claimed = False
    try:
        with _stage(simulation_id, "initialize"):
            supabase_client.update_simulation(
                simulation_id, user_id=user_id, expected_status="pending",
                status="running", updated_at=supabase_client.utcnow_iso(),
            )
            claimed = True
            mf = MiroFishClient()

        with _stage(simulation_id, "context"):
            try:
                storage = OpenVikingClient.for_user(user_id)
            except Exception:
                raise ContextReadError() from None
            context_text = await _prediction_context(ov_user_id, request, storage)

        with _stage(simulation_id, "ontology"):
            project_id = await mf.generate_ontology(context_text, request.query)
        with _stage(simulation_id, "graph"):
            graph_id = await mf.build_graph(project_id)
        with _stage(simulation_id, "create"):
            sim_id = await mf.create_simulation(project_id, graph_id)
            supabase_client.update_simulation(
                simulation_id, user_id=user_id, expected_status="running",
                mirofish_simulation_id=sim_id,
                updated_at=supabase_client.utcnow_iso(),
            )

        with _stage(simulation_id, "prepare"):
            await mf.prepare_simulation(sim_id)
        with _stage(simulation_id, "start"):
            await mf.start_simulation(
                sim_id, platform=request.platform, max_rounds=request.simulation_rounds
            )
        with _stage(simulation_id, "run"):
            await _wait_for_completion(mf, sim_id)
        with _stage(simulation_id, "generate_report"):
            report_id = await mf.generate_report(sim_id)
        with _stage(simulation_id, "fetch_report"):
            report_data = await mf.get_report(report_id)

        with _stage(simulation_id, "complete"):
            supabase_client.update_simulation(
                simulation_id, user_id=user_id, expected_status="running",
                status="complete",
                result=report_data,
                updated_at=supabase_client.utcnow_iso(),
            )
    except JobConflict:
        # A stale worker must never mark another worker's job as failed.
        return
    except Exception as exc:
        if not claimed:
            return
        # A failed database write must not leak a traceback from the detached task.
        with suppress(Exception), _stage(simulation_id, "persist_failure"):
            supabase_client.update_simulation(
                simulation_id, user_id=user_id, expected_status="running",
                status="failed",
                error=_safe_failure(exc),
                updated_at=supabase_client.utcnow_iso(),
            )
    finally:
        if sim_id:
            with suppress(Exception), _stage(simulation_id, "cleanup"):
                await mf.stop_simulation(sim_id)


@router.post("", response_model=PredictionResponse)
async def create_prediction(
    request_data: PredictionRequest,
    user: AuthedUser = Depends(require_user),
):
    """Create a new life prediction for the authenticated user."""
    ov_row = supabase_client.get_openviking_key(user.id)
    if not ov_row:
        raise HTTPException(
            status_code=409,
            detail="User not provisioned. Call POST /api/users/me/bootstrap first.",
        )

    sim = supabase_client.insert_simulation(user.id, request_data.query)
    simulation_id = sim.get("id")
    if not simulation_id:
        raise HTTPException(status_code=500, detail="Failed to create simulation record")

    # Detach the pipeline so the HTTP response returns (and the connection
    # closes) immediately. A Starlette BackgroundTask holds the request open for
    # the whole multi-minute pipeline, which makes the frontend's /backend proxy
    # time out with a 500 even though the run is proceeding fine.
    task = asyncio.create_task(
        _run_pipeline(simulation_id, user.id, ov_row["ov_user_id"], request_data)
    )
    _BG_TASKS.add(task)
    task.add_done_callback(_BG_TASKS.discard)

    return PredictionResponse(
        simulation_id=simulation_id,
        status="running",
        estimated_time_seconds=600,
        message=(
            "Simulation pipeline started. "
            "This takes several minutes — polling for updates…"
        ),
    )


@router.get("/{simulation_id}/status")
async def get_simulation_status(
    simulation_id: str,
    user: AuthedUser = Depends(require_user),
):
    sim = supabase_client.get_simulation(simulation_id, user.id)
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")
    return {
        "simulation_id": simulation_id,
        "status": _out_status(sim["status"]),
        "message": sim.get("error") or "",
        "current_round": None,
        "total_rounds": None,
        "progress_percent": None,
        "created_at": sim["created_at"],
        "updated_at": sim["updated_at"],
    }


@router.get("/{simulation_id}/results")
async def get_simulation_results(
    simulation_id: str,
    user: AuthedUser = Depends(require_user),
):
    sim = supabase_client.get_simulation(simulation_id, user.id)
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")
    if sim["status"] != "complete":
        raise HTTPException(status_code=202, detail="Simulation not yet complete")
    return {
        "simulation_id": simulation_id,
        "query": sim.get("query", ""),
        "status": "completed",
        "report": sim.get("result") or {},
        "agents": [],
        "timeline": [],
        "context_used": {},
    }


@router.get("/list")
async def list_simulations(user: AuthedUser = Depends(require_user)):
    sims = supabase_client.list_simulations(user.id)
    return {
        "simulations": [
            {
                "simulation_id": s["id"],
                "query": s.get("query", ""),
                "status": _out_status(s["status"]),
                "created_at": s["created_at"],
                "updated_at": s["updated_at"],
            }
            for s in sims
        ]
    }


def _owned_mirofish_sim(simulation_id: str, user: AuthedUser) -> str:
    """Return the caller-owned simulation's MiroFish id, or raise 404/409."""
    sim = supabase_client.get_simulation(simulation_id, user.id)
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")
    mf_sim = sim.get("mirofish_simulation_id")
    if not mf_sim:
        raise HTTPException(status_code=409, detail="Simulation is not ready yet")
    return mf_sim


@router.get("/{simulation_id}/agents")
async def get_simulation_agents(
    simulation_id: str,
    user: AuthedUser = Depends(require_user),
):
    """Agent personas for the caller's simulation (powers the Agents view)."""
    mf_sim = _owned_mirofish_sim(simulation_id, user)
    try:
        data = await MiroFishClient().get_simulation_profiles(mf_sim)
    except Exception as e:
        logger.error(f"[{simulation_id}] agents fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Failed to load agents")
    return {
        "simulation_id": simulation_id,
        "count": data.get("count", 0),
        "agents": data.get("profiles", []),
    }


@router.get("/{simulation_id}/graph")
async def get_simulation_graph(
    simulation_id: str,
    user: AuthedUser = Depends(require_user),
):
    """Knowledge graph (entities + relationships) for the Causality Tree view."""
    mf_sim = _owned_mirofish_sim(simulation_id, user)
    mf = MiroFishClient()
    try:
        detail = await mf.get_simulation_detail(mf_sim)
        graph_id = detail.get("graph_id")
        if not graph_id:
            raise HTTPException(status_code=409, detail="No graph for this simulation")
        data = await mf.get_graph_data(graph_id)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[{simulation_id}] graph fetch failed: {e}")
        raise HTTPException(status_code=502, detail="Failed to load graph")
    return {
        "simulation_id": simulation_id,
        "graph_id": graph_id,
        "nodes": data.get("nodes", []),
        "edges": data.get("edges", []),
    }
