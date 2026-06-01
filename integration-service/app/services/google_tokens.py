"""Per-user Google OAuth credentials.

Supabase hands the browser a Google ``provider_token`` /
``provider_refresh_token`` at sign-in; the frontend posts them to
``POST /api/users/me/google-tokens`` which stores them in the ``oauth_tokens``
table. This module turns that stored row into a ready-to-use Google
``Credentials`` object, refreshing the (hourly-expiring) access token ourselves
since Supabase does not refresh provider tokens.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from app.services import supabase_client

logger = logging.getLogger(__name__)

GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"


class GoogleNotConnectedError(Exception):
    """Raised when a user has no usable Google OAuth tokens stored."""


def _parse_expiry(value: Optional[str]) -> Optional[datetime]:
    """Parse a stored timestamptz into a naive UTC datetime (what google-auth wants)."""
    if not value:
        return None
    try:
        # Postgres returns e.g. "2026-06-01T15:04:05+00:00"; tolerate trailing 'Z'.
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        logger.warning("Could not parse oauth_tokens.expires_at=%r", value)
        return None


def get_user_google_credentials(user_id: str) -> Credentials:
    """Return valid Google Credentials for ``user_id``, refreshing if expired.

    Raises:
        GoogleNotConnectedError: if no Google row exists or it lacks a
            refresh_token (so we cannot recover an expired access token).
    """
    row = supabase_client.get_oauth_tokens(user_id, "google")
    if not row:
        raise GoogleNotConnectedError(
            "No Google tokens stored. Sign in with Google to connect."
        )

    refresh_token = row.get("refresh_token")
    if not refresh_token:
        # Without a refresh token we cannot keep access alive; force re-consent.
        raise GoogleNotConnectedError(
            "Google connection is missing a refresh token; please sign in again."
        )

    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise RuntimeError("GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET not configured.")

    creds = Credentials(
        token=row.get("access_token"),
        refresh_token=refresh_token,
        token_uri=GOOGLE_TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=row.get("scopes") or None,
    )
    # Tell google-auth when the current token expires so .valid is accurate.
    creds.expiry = _parse_expiry(row.get("expires_at"))

    if not creds.valid:
        logger.info("Refreshing Google access token for user %s", user_id)
        creds.refresh(Request())
        # Persist the freshened token + expiry; keep the same refresh_token.
        new_expiry = creds.expiry or datetime.utcnow()
        supabase_client.upsert_oauth_tokens(
            user_id=user_id,
            provider="google",
            access_token=creds.token,
            refresh_token=refresh_token,
            expires_at=new_expiry.replace(tzinfo=timezone.utc),
            scopes=row.get("scopes") or [],
        )

    return creds
