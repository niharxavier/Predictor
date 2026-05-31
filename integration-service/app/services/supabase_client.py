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

from supabase import Client, create_client

logger = logging.getLogger(__name__)

_client: Optional[Client] = None


def get_client() -> Client:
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
    _client = create_client(url, key)
    logger.info("Supabase service-role client initialized")
    return _client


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
