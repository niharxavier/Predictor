"""
OAuth Authentication Routes
Handles OAuth flows for Gmail, Slack, Notion, and Google Calendar
"""

import base64
import hashlib
import logging
import secrets
import time
from typing import Optional
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
import os
import json
from pathlib import Path

logger = logging.getLogger(__name__)

router = APIRouter()

# File-based state storage (survives server restarts and --reload)
_STATE_FILE = Path(__file__).parent.parent.parent / "credentials" / "oauth_states.json"
_STATE_TTL_SECONDS = 600  # 10 minutes

def _load_states() -> dict:
    if _STATE_FILE.exists():
        try:
            return json.loads(_STATE_FILE.read_text())
        except Exception:
            return {}
    return {}

def _save_states(states: dict):
    _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    _STATE_FILE.write_text(json.dumps(states))

def _store_state(state: str, data: dict):
    states = _load_states()
    # Prune expired states while we're here
    now = time.time()
    states = {k: v for k, v in states.items() if now - v.get("created_at", 0) < _STATE_TTL_SECONDS}
    states[state] = {**data, "created_at": now}
    _save_states(states)

def _pop_state(state: str) -> dict | None:
    states = _load_states()
    data = states.pop(state, None)
    if data is not None:
        _save_states(states)
    return data


# Token storage directory
TOKEN_DIR = Path("./credentials/tokens")
TOKEN_DIR.mkdir(parents=True, exist_ok=True)


def save_tokens(user_id: str, service: str, tokens: dict):
    """Save OAuth tokens for a user and service"""
    token_file = TOKEN_DIR / f"{user_id}_{service}_tokens.json"
    with open(token_file, 'w') as f:
        json.dump(tokens, f)
    logger.info(f"Saved {service} tokens for user {user_id}")


def load_tokens(user_id: str, service: str) -> Optional[dict]:
    """Load OAuth tokens for a user and service"""
    token_file = TOKEN_DIR / f"{user_id}_{service}_tokens.json"
    if token_file.exists():
        with open(token_file, 'r') as f:
            return json.load(f)
    return None


# ============== GOOGLE (Gmail & Calendar) ==============

@router.get("/google/connect")
async def google_connect(request: Request):
    """Initiate Google OAuth flow"""
    try:
        from google_auth_oauthlib.flow import Flow

        client_id = os.getenv("GOOGLE_CLIENT_ID")
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
        redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/auth/google/callback")

        if not client_id or not client_secret:
            raise HTTPException(status_code=500, detail="Google OAuth not configured")

        # Create flow
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=[
                'https://www.googleapis.com/auth/gmail.readonly',
                'https://www.googleapis.com/auth/calendar.readonly',
                'openid',
                'https://www.googleapis.com/auth/userinfo.email'
            ],
            redirect_uri=redirect_uri
        )

        # Generate state for CSRF protection
        state = secrets.token_urlsafe(32)

        # Generate PKCE code_verifier and code_challenge manually
        code_verifier = secrets.token_urlsafe(96)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode('ascii')).digest()
        ).rstrip(b'=').decode('ascii')

        # Generate authorization URL
        authorization_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            state=state,
            prompt='consent',
            code_challenge=code_challenge,
            code_challenge_method='S256',
        )

        # Store state + code_verifier so callback can complete token exchange
        _store_state(state, {"code_verifier": code_verifier})

        logger.info(f"Redirecting to Google OAuth: {authorization_url}")
        return RedirectResponse(url=authorization_url)

    except Exception as e:
        logger.error(f"Google OAuth initiation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/google/callback")
async def google_callback(request: Request, code: str, state: str):
    """Handle Google OAuth callback"""
    try:
        from google_auth_oauthlib.flow import Flow
        import google.auth.transport.requests

        # Verify state
        state_data = _pop_state(state)
        if state_data is None:
            raise HTTPException(status_code=400, detail="Invalid state parameter")

        code_verifier = state_data.get("code_verifier")

        client_id = os.getenv("GOOGLE_CLIENT_ID")
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
        redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/auth/google/callback")

        # Create flow
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=[
                'https://www.googleapis.com/auth/gmail.readonly',
                'https://www.googleapis.com/auth/calendar.readonly',
                'openid',
                'https://www.googleapis.com/auth/userinfo.email'
            ],
            redirect_uri=redirect_uri
        )

        # Exchange code for tokens (pass code_verifier if PKCE was used)
        flow.fetch_token(code=code, code_verifier=code_verifier)
        credentials = flow.credentials

        # Get user info
        from googleapiclient.discovery import build
        service = build('oauth2', 'v2', credentials=credentials)
        user_info = service.userinfo().get().execute()
        user_email = user_info.get('email', 'unknown')
        user_name = user_info.get('name', '')

        # Save tokens
        tokens = {
            'token': credentials.token,
            'refresh_token': credentials.refresh_token,
            'token_uri': credentials.token_uri,
            'client_id': credentials.client_id,
            'client_secret': credentials.client_secret,
            'scopes': credentials.scopes,
            'user_email': user_email,
            'user_name': user_name,
        }

        # Use email as user_id (in production, use your actual user system)
        save_tokens(user_email.replace('@', '_at_'), 'google', tokens)

        logger.info(f"Google OAuth successful for {user_email}")

        # Redirect back to frontend with success
        frontend_url = os.getenv("NEXT_PUBLIC_API_URL", "http://localhost:3000")
        return RedirectResponse(url=f"{frontend_url}/?auth=google&status=success&email={user_email}")

    except Exception as e:
        logger.error(f"Google OAuth callback failed: {e}")
        frontend_url = os.getenv("NEXT_PUBLIC_API_URL", "http://localhost:3000")
        return RedirectResponse(url=f"{frontend_url}/?auth=google&status=error&message={str(e)}")


# ============== SLACK ==============

@router.get("/slack/connect")
async def slack_connect(request: Request):
    """Initiate Slack OAuth flow"""
    try:
        client_id = os.getenv("SLACK_CLIENT_ID")
        redirect_uri = os.getenv("SLACK_REDIRECT_URI", "http://localhost:8000/api/auth/slack/callback")

        if not client_id:
            raise HTTPException(status_code=500, detail="Slack OAuth not configured")

        # Generate state for CSRF protection
        state = secrets.token_urlsafe(32)
        _store_state(state, {"service": "slack"})

        # Scopes needed
        scopes = [
            'channels:history',
            'channels:read',
            'groups:history',
            'groups:read',
            'im:history',
            'mpim:history',
            'users:read'
        ]

        # Build authorization URL
        authorization_url = (
            f"https://slack.com/oauth/v2/authorize?"
            f"client_id={client_id}&"
            f"scope={','.join(scopes)}&"
            f"redirect_uri={redirect_uri}&"
            f"state={state}"
        )

        logger.info(f"Redirecting to Slack OAuth")
        return RedirectResponse(url=authorization_url)

    except Exception as e:
        logger.error(f"Slack OAuth initiation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/slack/callback")
async def slack_callback(request: Request, code: str, state: str):
    """Handle Slack OAuth callback"""
    try:
        from slack_sdk.web import WebClient
        from slack_sdk.oauth import AuthorizeUrlGenerator
        from slack_sdk.oauth.token_rotation import TokenRotator
        import httpx

        # Verify state
        state_data = _pop_state(state)
        if state_data is None:
            raise HTTPException(status_code=400, detail="Invalid state parameter")

        client_id = os.getenv("SLACK_CLIENT_ID")
        client_secret = os.getenv("SLACK_CLIENT_SECRET")
        redirect_uri = os.getenv("SLACK_REDIRECT_URI", "http://localhost:8000/api/auth/slack/callback")

        # Exchange code for token
        async with httpx.AsyncClient() as client:
            response = await client.post(
                'https://slack.com/api/oauth.v2.access',
                data={
                    'client_id': client_id,
                    'client_secret': client_secret,
                    'code': code,
                    'redirect_uri': redirect_uri
                }
            )

            result = response.json()

            if not result.get('ok'):
                raise Exception(f"Slack OAuth failed: {result.get('error')}")

        # Get user info
        access_token = result['authed_user']['access_token']
        team_name = result['team']['name']
        user_id = result['authed_user']['id']

        # Save tokens
        tokens = {
            'access_token': access_token,
            'team_id': result['team']['id'],
            'team_name': team_name,
            'user_id': user_id,
            'scope': result['scope']
        }

        save_tokens(f"{team_name}_{user_id}".replace(' ', '_'), 'slack', tokens)

        logger.info(f"Slack OAuth successful for {team_name}/{user_id}")

        # Redirect back to frontend
        frontend_url = os.getenv("NEXT_PUBLIC_API_URL", "http://localhost:3000")
        return RedirectResponse(url=f"{frontend_url}/?auth=slack&status=success&team={team_name}")

    except Exception as e:
        logger.error(f"Slack OAuth callback failed: {e}")
        frontend_url = os.getenv("NEXT_PUBLIC_API_URL", "http://localhost:3000")
        return RedirectResponse(url=f"{frontend_url}/?auth=slack&status=error&message={str(e)}")


# ============== NOTION ==============

@router.get("/notion/connect")
async def notion_connect(request: Request):
    """Initiate Notion OAuth flow"""
    try:
        client_id = os.getenv("NOTION_CLIENT_ID")
        redirect_uri = os.getenv("NOTION_REDIRECT_URI", "http://localhost:8000/api/auth/notion/callback")

        if not client_id:
            raise HTTPException(status_code=500, detail="Notion OAuth not configured. Use NOTION_API_KEY for single-user mode.")

        # Generate state for CSRF protection
        state = secrets.token_urlsafe(32)
        _store_state(state, {"service": "notion"})

        # Build authorization URL
        authorization_url = (
            f"https://api.notion.com/v1/oauth/authorize?"
            f"client_id={client_id}&"
            f"response_type=code&"
            f"owner=user&"
            f"redirect_uri={redirect_uri}&"
            f"state={state}"
        )

        logger.info(f"Redirecting to Notion OAuth")
        return RedirectResponse(url=authorization_url)

    except Exception as e:
        logger.error(f"Notion OAuth initiation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/notion/callback")
async def notion_callback(request: Request, code: str, state: str):
    """Handle Notion OAuth callback"""
    try:
        import httpx
        import base64

        # Verify state
        state_data = _pop_state(state)
        if state_data is None:
            raise HTTPException(status_code=400, detail="Invalid state parameter")

        client_id = os.getenv("NOTION_CLIENT_ID")
        client_secret = os.getenv("NOTION_CLIENT_SECRET")
        redirect_uri = os.getenv("NOTION_REDIRECT_URI", "http://localhost:8000/api/auth/notion/callback")

        # Exchange code for token
        auth_string = f"{client_id}:{client_secret}"
        encoded_auth = base64.b64encode(auth_string.encode()).decode()

        async with httpx.AsyncClient() as client:
            response = await client.post(
                'https://api.notion.com/v1/oauth/token',
                headers={
                    'Authorization': f'Basic {encoded_auth}',
                    'Content-Type': 'application/json'
                },
                json={
                    'grant_type': 'authorization_code',
                    'code': code,
                    'redirect_uri': redirect_uri
                }
            )

            result = response.json()

            if response.status_code != 200:
                raise Exception(f"Notion OAuth failed: {result}")

        # Get workspace info
        workspace_name = result.get('workspace_name', 'Unknown')
        owner_user_id = result.get('owner', {}).get('user', {}).get('id', 'unknown')

        # Save tokens
        tokens = {
            'access_token': result['access_token'],
            'workspace_id': result['workspace_id'],
            'workspace_name': workspace_name,
            'owner_user_id': owner_user_id,
            'bot_id': result['bot_id']
        }

        save_tokens(f"{workspace_name}_{owner_user_id}".replace(' ', '_'), 'notion', tokens)

        logger.info(f"Notion OAuth successful for {workspace_name}")

        # Redirect back to frontend
        frontend_url = os.getenv("NEXT_PUBLIC_API_URL", "http://localhost:3000")
        return RedirectResponse(url=f"{frontend_url}/?auth=notion&status=success&workspace={workspace_name}")

    except Exception as e:
        logger.error(f"Notion OAuth callback failed: {e}")
        frontend_url = os.getenv("NEXT_PUBLIC_API_URL", "http://localhost:3000")
        return RedirectResponse(url=f"{frontend_url}/?auth=notion&status=error&message={str(e)}")


# ============== STATUS & MANAGEMENT ==============

@router.get("/status")
async def auth_status(user_id: str = "default"):
    """Check which services are connected for a user"""
    services = {
        "google": load_tokens(user_id, "google") is not None,
        "slack": load_tokens(user_id, "slack") is not None,
        "notion": load_tokens(user_id, "notion") is not None
    }

    return {
        "user_id": user_id,
        "connected_services": services
    }


@router.get("/me")
async def get_current_user():
    """Return the connected Google user's profile info"""
    candidates = sorted(TOKEN_DIR.glob("*_google_tokens.json"))
    if not candidates:
        raise HTTPException(status_code=404, detail="No Google account connected")
    token_data = json.loads(candidates[0].read_text())
    return {
        "email": token_data.get("user_email", ""),
        "name": token_data.get("user_name", ""),
    }


@router.post("/disconnect/{service}")
async def disconnect_service(service: str, user_id: str = "default"):
    """Disconnect a service by deleting stored tokens"""
    if service not in ["google", "slack", "notion"]:
        raise HTTPException(status_code=400, detail="Invalid service")

    token_file = TOKEN_DIR / f"{user_id}_{service}_tokens.json"
    if token_file.exists():
        token_file.unlink()
        logger.info(f"Disconnected {service} for user {user_id}")
        return {"status": "success", "message": f"{service} disconnected"}
    else:
        raise HTTPException(status_code=404, detail=f"{service} not connected")
