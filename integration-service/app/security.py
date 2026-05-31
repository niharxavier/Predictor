"""
Supabase JWT verification for FastAPI.

Verifies asymmetric (ES256/RS256) JWTs issued by Supabase Auth using the
project's published JWKS endpoint. The JWKS is fetched once and cached in
memory; rotation is supported by re-fetching on signature failures.

Usage in a route:
    from fastapi import Depends
    from app.security import require_user, AuthedUser

    @router.get("/me")
    async def me(user: AuthedUser = Depends(require_user)):
        return {"user_id": user.id, "email": user.email}
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from typing import Optional

import httpx
import jwt
from fastapi import Header, HTTPException, status
from jwt import PyJWKClient

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AuthedUser:
    id: str            # Supabase auth.users.id (uuid)
    email: Optional[str]
    raw_claims: dict


class _JWKSCache:
    """Wraps PyJWKClient with a manual TTL so we re-fetch when keys rotate."""

    def __init__(self, jwks_url: str, ttl_seconds: int = 3600):
        self._jwks_url = jwks_url
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._client: Optional[PyJWKClient] = None
        self._loaded_at: float = 0.0

    def get_signing_key(self, token: str):
        # If cache empty or stale, rebuild.
        now = time.time()
        if self._client is None or (now - self._loaded_at) > self._ttl:
            with self._lock:
                if self._client is None or (time.time() - self._loaded_at) > self._ttl:
                    self._client = PyJWKClient(self._jwks_url, cache_keys=True)
                    self._loaded_at = time.time()
        assert self._client is not None
        return self._client.get_signing_key_from_jwt(token)

    def force_refresh(self):
        with self._lock:
            self._client = None
            self._loaded_at = 0.0


_cache: Optional[_JWKSCache] = None


def _get_cache() -> _JWKSCache:
    global _cache
    if _cache is None:
        supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
        if not supabase_url:
            raise RuntimeError("SUPABASE_URL is not set; cannot verify JWTs.")
        jwks_url = f"{supabase_url}/auth/v1/.well-known/jwks.json"
        _cache = _JWKSCache(jwks_url)
    return _cache


def _decode(token: str) -> dict:
    """Verify signature, exp, iat, aud. Returns the decoded claims."""
    cache = _get_cache()
    try:
        signing_key = cache.get_signing_key(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            # Supabase tokens use the literal audience "authenticated".
            audience="authenticated",
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as e:
        # One retry path: maybe the keys rotated. Force-refresh and try again.
        logger.warning("JWT decode failed (%s); refreshing JWKS and retrying", e)
        cache.force_refresh()
        signing_key = cache.get_signing_key(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            options={"require": ["exp", "iat", "sub"]},
        )


def require_user(
    authorization: Optional[str] = Header(default=None),
) -> AuthedUser:
    """FastAPI dependency: extract + verify the Supabase JWT, return AuthedUser."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )
    token = authorization.split(" ", 1)[1].strip()

    try:
        claims = _decode(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.PyJWTError as e:
        logger.warning("JWT verification failed: %s", e)
        raise HTTPException(status_code=401, detail="Invalid token")

    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Token has no subject")

    return AuthedUser(
        id=user_id,
        email=claims.get("email"),
        raw_claims=claims,
    )


def fetch_provider_tokens_from_session(access_token: str) -> dict:
    """Call Supabase Auth's /user endpoint with the user's access token.

    Useful when the frontend has *just* completed Google OAuth and we want the
    provider_token / provider_refresh_token Supabase received but did not
    embed in the JWT. Returns the full user object; provider tokens live under
    `app_metadata` or `user_metadata` depending on flow stage.
    """
    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    if not supabase_url or not anon_key:
        raise RuntimeError("Supabase env not configured.")
    resp = httpx.get(
        f"{supabase_url}/auth/v1/user",
        headers={
            "Authorization": f"Bearer {access_token}",
            "apikey": anon_key,
        },
        timeout=10.0,
    )
    resp.raise_for_status()
    return resp.json()
