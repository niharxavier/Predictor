"""
OpenViking admin HTTP client.

Talks to the OpenViking /api/v1/admin/* endpoints using the root API key.
Used at signup time to ensure the shared account exists and to mint a per-user
USER record + API key.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


class OpenVikingAdminError(RuntimeError):
    pass


def _base_url() -> str:
    return os.getenv("OPENVIKING_BASE_URL", "http://localhost:1933").rstrip("/")


def _root_key() -> str:
    key = os.getenv("OPENVIKING_ROOT_API_KEY")
    if not key:
        raise OpenVikingAdminError("OPENVIKING_ROOT_API_KEY is not set.")
    return key


def _headers() -> dict:
    return {"X-API-Key": _root_key(), "Content-Type": "application/json"}


async def ensure_account(account_id: str, admin_user_id: str = "platform-admin") -> None:
    """Idempotently ensure a shared account exists.

    OpenViking returns 409 ALREADY_EXISTS if the account is already there; we
    treat that as success.
    """
    url = f"{_base_url()}/api/v1/admin/accounts"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            url,
            headers=_headers(),
            json={"account_id": account_id, "admin_user_id": admin_user_id},
        )
    if resp.status_code in (200, 201):
        logger.info("OpenViking account '%s' created", account_id)
        return
    if resp.status_code == 409:
        logger.debug("OpenViking account '%s' already exists", account_id)
        return
    raise OpenVikingAdminError(
        f"ensure_account({account_id}) failed: {resp.status_code} {resp.text}"
    )


async def register_user(
    account_id: str, ov_user_id: str, role: str = "user"
) -> str:
    """Register a new user in the given account and return their user_key.

    If the user already exists (409), we surface that explicitly so the caller
    can decide whether to regenerate or fail loudly.
    """
    url = f"{_base_url()}/api/v1/admin/accounts/{account_id}/users"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            url,
            headers=_headers(),
            json={"user_id": ov_user_id, "role": role},
        )
    if resp.status_code not in (200, 201):
        raise OpenVikingAdminError(
            f"register_user({ov_user_id}) failed: {resp.status_code} {resp.text}"
        )
    body = resp.json()
    user_key = body.get("result", {}).get("user_key")
    if not user_key:
        raise OpenVikingAdminError(
            f"register_user({ov_user_id}) succeeded but returned no user_key: {body}"
        )
    return user_key


async def regenerate_user_key(account_id: str, ov_user_id: str) -> str:
    """Force-rotate a user's key (used to recover from a lost key)."""
    url = f"{_base_url()}/api/v1/admin/accounts/{account_id}/users/{ov_user_id}/key"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(url, headers=_headers())
    if resp.status_code not in (200, 201):
        raise OpenVikingAdminError(
            f"regenerate_user_key({ov_user_id}) failed: {resp.status_code} {resp.text}"
        )
    body = resp.json()
    user_key = body.get("result", {}).get("user_key")
    if not user_key:
        raise OpenVikingAdminError(f"No user_key in response: {body}")
    return user_key
