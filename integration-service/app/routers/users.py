"""
Users router — multi-tenant identity endpoints.

Every request here requires a valid Supabase JWT. The two endpoints:

  GET  /api/users/me            — return the verified Supabase claims (debugging)
  POST /api/users/me/bootstrap  — idempotent: ensure the caller has an OV user
                                  + key persisted in Supabase. Called by the
                                  frontend exactly once after first sign-in.
"""

from __future__ import annotations

import logging
import os

from fastapi import APIRouter, Depends, HTTPException

from app.security import AuthedUser, require_user
from app.services import openviking_admin, supabase_client

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/me")
async def me(user: AuthedUser = Depends(require_user)):
    return {
        "id": user.id,
        "email": user.email,
    }


@router.post("/me/bootstrap")
async def bootstrap(user: AuthedUser = Depends(require_user)):
    """Provision an OpenViking user for the caller, idempotent.

    Flow:
    1. Look up openviking_keys by Supabase user_id. If present, return it.
    2. Otherwise: ensure the shared OV account exists, register a USER with
       ov_user_id = Supabase user.id, store the returned key.

    The returned `provisioned` flag tells the frontend whether this was a
    first-time bootstrap (good moment to kick off Google ingestion).
    """
    existing = supabase_client.get_openviking_key(user.id)
    if existing:
        return {
            "provisioned": False,
            "account_id": existing["account_id"],
            "ov_user_id": existing["ov_user_id"],
        }

    account_id = os.getenv("OPENVIKING_ACCOUNT_ID", "predictor")

    try:
        await openviking_admin.ensure_account(account_id)
    except openviking_admin.OpenVikingAdminError as e:
        logger.error("ensure_account failed: %s", e)
        raise HTTPException(status_code=502, detail="OpenViking account provisioning failed")

    try:
        user_key = await openviking_admin.register_user(account_id, user.id)
    except openviking_admin.OpenVikingAdminError as e:
        logger.error("register_user failed: %s", e)
        raise HTTPException(status_code=502, detail="OpenViking user provisioning failed")

    supabase_client.insert_openviking_key(
        user_id=user.id,
        account_id=account_id,
        ov_user_id=user.id,
        user_key=user_key,
    )

    return {
        "provisioned": True,
        "account_id": account_id,
        "ov_user_id": user.id,
    }
