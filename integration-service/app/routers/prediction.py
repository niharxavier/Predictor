"""
Prediction router - handles life prediction requests
Orchestrates context retrieval from OpenViking and simulation via MiroFish.

Every route requires a valid Supabase JWT. Simulations are scoped to the
caller and persisted in the Supabase `simulations` table (not in-memory), so
status/results survive restarts and are isolated per user. Outbound OpenViking
calls use the caller's per-user key.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from typing import Optional, List
import logging

from app.security import AuthedUser, require_user
from app.services import supabase_client
from app.services.openviking_client import OpenVikingClient
from app.services.mirofish_client import MiroFishClient

logger = logging.getLogger(__name__)
router = APIRouter()

# DB status values are constrained to pending|running|complete|failed. The
# existing frontend polls for "completed", so we translate on the way out.
_STATUS_OUT = {"complete": "completed"}


def _out_status(db_status: str) -> str:
    return _STATUS_OUT.get(db_status, db_status)


class PredictionRequest(BaseModel):
    query: str = Field(..., description="The 'what if' question to simulate")
    context_filters: Optional[List[str]] = Field(
        default=None,
        description="Filter context by source types (emails, slack, etc.)"
    )
    simulation_rounds: int = Field(
        default=50,
        description="Number of simulation rounds"
    )
    platform: str = Field(
        default="reddit",
        description="Social platform to simulate (reddit, twitter)"
    )
    use_relevant_context_only: bool = Field(
        default=True,
        description="Whether to filter context by relevance to the query"
    )


class PredictionResponse(BaseModel):
    simulation_id: str
    status: str
    estimated_time_seconds: Optional[int] = None
    message: str


class SimulationStatusResponse(BaseModel):
    simulation_id: str
    status: str
    current_round: Optional[int] = None
    total_rounds: Optional[int] = None
    progress_percent: Optional[float] = None
    created_at: str
    updated_at: str


@router.post("/", response_model=PredictionResponse)
async def create_prediction(
    request: PredictionRequest,
    background_tasks: BackgroundTasks,
    user: AuthedUser = Depends(require_user),
):
    """
    Create a new life prediction for the authenticated user.

    1. Confirms the user has been provisioned in OpenViking.
    2. Persists a `simulations` row (status=pending) scoped to the user.
    3. Kicks off the pipeline in the background and returns the simulation id.
    """
    # Fail fast if the user hasn't bootstrapped — the background task can't
    # surface an HTTP error, so we check here where we can return 409.
    if not supabase_client.get_openviking_key(user.id):
        raise HTTPException(
            status_code=409,
            detail="User not provisioned. Call POST /api/users/me/bootstrap first.",
        )

    sim = supabase_client.insert_simulation(user.id, request.query, status="pending")
    simulation_id = sim.get("id")
    if not simulation_id:
        raise HTTPException(status_code=500, detail="Failed to create simulation record")

    background_tasks.add_task(run_simulation, simulation_id, request, user.id)

    return PredictionResponse(
        simulation_id=simulation_id,
        status="pending",
        estimated_time_seconds=request.simulation_rounds * 3,
        message="Prediction started. Use the simulation_id to check status.",
    )


async def run_simulation(simulation_id: str, request: PredictionRequest, user_id: str):
    """Background task: run the full prediction pipeline for one user."""
    try:
        supabase_client.update_simulation(
            simulation_id,
            status="running",
            updated_at=supabase_client.utcnow_iso(),
        )

        ov_client = OpenVikingClient.for_user(user_id)
        mirofish_client = MiroFishClient()

        # Step 1: Retrieve this user's relevant context from OpenViking.
        logger.info(f"[{simulation_id}] Retrieving context for query: {request.query}")
        context = await ov_client.search_context(
            query=request.query,
            filters=request.context_filters,
            use_relevance=request.use_relevant_context_only,
        )

        # Step 2: Run the MiroFish simulation.
        logger.info(f"[{simulation_id}] Starting simulation")
        result = await mirofish_client.run_prediction(
            query=request.query,
            context=context,
            rounds=request.simulation_rounds,
            platform=request.platform,
        )

        # Step 3: Persist results.
        supabase_client.update_simulation(
            simulation_id,
            status="complete",
            result=result,
            updated_at=supabase_client.utcnow_iso(),
        )
        logger.info(f"[{simulation_id}] Simulation completed")

    except Exception as e:
        logger.error(f"[{simulation_id}] Simulation failed: {e}")
        supabase_client.update_simulation(
            simulation_id,
            status="failed",
            error=str(e),
            updated_at=supabase_client.utcnow_iso(),
        )


@router.get("/{simulation_id}/status", response_model=SimulationStatusResponse)
async def get_simulation_status(
    simulation_id: str,
    user: AuthedUser = Depends(require_user),
):
    """Get the status of a running simulation (owned by the caller)."""
    sim = supabase_client.get_simulation(simulation_id, user.id)
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")

    return SimulationStatusResponse(
        simulation_id=simulation_id,
        status=_out_status(sim["status"]),
        current_round=None,
        total_rounds=None,
        progress_percent=None,
        created_at=sim["created_at"],
        updated_at=sim["updated_at"],
    )


@router.get("/{simulation_id}/results")
async def get_simulation_results(
    simulation_id: str,
    user: AuthedUser = Depends(require_user),
):
    """Get the results of a completed simulation (owned by the caller)."""
    sim = supabase_client.get_simulation(simulation_id, user.id)
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")

    if sim["status"] != "complete":
        return {
            "simulation_id": simulation_id,
            "status": _out_status(sim["status"]),
            "message": "Simulation not yet completed",
        }

    return {
        "simulation_id": simulation_id,
        "status": "completed",
        "query": sim["query"],
        "result": sim.get("result"),
    }


@router.get("/")
async def list_predictions(user: AuthedUser = Depends(require_user)):
    """List the caller's recent simulations (for the Simulations tab)."""
    sims = supabase_client.list_simulations(user.id)
    return {
        "simulations": [
            {
                "simulation_id": s["id"],
                "query": s["query"],
                "status": _out_status(s["status"]),
                "created_at": s["created_at"],
                "updated_at": s["updated_at"],
            }
            for s in sims
        ]
    }
