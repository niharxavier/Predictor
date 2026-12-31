"""
Service-role Supabase client wrapper.

The integration-service uses the service_role key to bypass RLS. This module
exposes a single shared client plus thin helpers for the tables we own:
oauth_tokens, openviking_keys, simulations, ingestion_jobs.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Optional

from postgrest import SyncPostgrestClient
from supabase import Client, create_client

from app.services.job_state import validate_transition

logger = logging.getLogger(__name__)

_client: Optional[Client | SyncPostgrestClient] = None


def get_client() -> Client | SyncPostgrestClient:
    """Return a cached service-role Supabase client. Raises if not configured."""
    global _client
    if _client is not None:
        return _client
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set."
        )
    # supabase-py 2.7 only accepts JWT keys. Opaque server keys go to the
    # same PostgREST table API in the apikey header, never as a bearer JWT.
    if key.startswith("sb_secret_"):
        _client = SyncPostgrestClient(url.rstrip("/") + "/rest/v1", headers={"apikey": key})
        _client.session.follow_redirects = False
    else:
        _client = create_client(url, key)
    logger.info("Supabase service-role client initialized")
    return _client


def utcnow_iso() -> str:
    """Current UTC time as an ISO-8601 string (for updated_at/finished_at)."""
    return datetime.now(timezone.utc).isoformat()


# ---- oauth_tokens ----------------------------------------------------------

def upsert_oauth_tokens(
    user_id: str,
    provider: str,
    access_token: str,
    refresh_token: Optional[str],
    expires_at: datetime,
    scopes: list[str],
) -> None:
    get_client().table("oauth_tokens").upsert(
        {
            "user_id": user_id,
            "provider": provider,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": expires_at.astimezone(timezone.utc).isoformat(),
            "scopes": scopes,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
        on_conflict="user_id,provider",
    ).execute()


def get_oauth_tokens(user_id: str, provider: str) -> Optional[dict]:
    resp = (
        get_client()
        .table("oauth_tokens")
        .select("*")
        .eq("user_id", user_id)
        .eq("provider", provider)
        .limit(1)
        .execute()
    )
    return resp.data[0] if resp.data else None


# ---- openviking_keys -------------------------------------------------------

def get_openviking_key(user_id: str) -> Optional[dict]:
    resp = (
        get_client()
        .table("openviking_keys")
        .select("*")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    return resp.data[0] if resp.data else None


def insert_openviking_key(
    user_id: str, account_id: str, ov_user_id: str, user_key: str
) -> dict:
    resp = (
        get_client()
        .table("openviking_keys")
        .insert(
            {
                "user_id": user_id,
                "account_id": account_id,
                "ov_user_id": ov_user_id,
                "user_key": user_key,
            }
        )
        .execute()
    )
    return resp.data[0]


# ---- simulations -----------------------------------------------------------

def insert_simulation(user_id: str, query: str) -> dict:
    resp = (
        get_client()
        .table("simulations")
        .insert({"user_id": user_id, "query": query, "status": "pending"})
        .execute()
    )
    return resp.data[0]


class JobConflict(Exception):
    """The job is missing, belongs to another user or has already advanced."""


def update_simulation(
    simulation_id: str, *, user_id: str, expected_status: str, **fields
) -> None:
    """Claim pending work once. Only a running job can advance or attach a runner."""
    if "status" in fields:
        validate_transition(expected_status, fields["status"])
    elif expected_status != "running":
        raise ValueError("Only running jobs can receive metadata")

    # Compare and write in one statement so two workers cannot both claim a job.
    resp = (
        get_client()
        .table("simulations")
        .update(fields)
        .eq("id", simulation_id)
        .eq("user_id", user_id)
        .eq("status", expected_status)
        .execute()
    )
    if not resp.data:
        raise JobConflict()


def get_simulation(simulation_id: str, user_id: str) -> Optional[dict]:
    """Fetch a simulation only if it belongs to user_id (ownership check)."""
    resp = (
        get_client()
        .table("simulations")
        .select("*")
        .eq("id", simulation_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    return resp.data[0] if resp.data else None


def list_simulations(user_id: str, limit: int = 50) -> list[dict]:
    resp = (
        get_client()
        .table("simulations")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return resp.data or []


# ---- ingestion_jobs --------------------------------------------------------

def insert_ingestion_job(user_id: str, source: str, status: str = "pending") -> dict:
    resp = (
        get_client()
        .table("ingestion_jobs")
        .insert({"user_id": user_id, "source": source, "status": status})
        .execute()
    )
    return resp.data[0]


def update_ingestion_job(job_id: str, **fields) -> None:
    get_client().table("ingestion_jobs").update(fields).eq("id", job_id).execute()
