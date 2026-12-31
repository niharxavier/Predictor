"""Loaded only by the isolated staging container. Never return provider payloads."""
import asyncio
import os

import httpx
from fastapi import Depends, HTTPException


def owner_allowed(email):
    owner = os.environ.get("STAGE_OWNER", "").strip()
    return bool(owner and email and owner.casefold() == email.casefold())


async def google_read(connector, name):
    await connector.authenticate()
    service = connector.service
    if name == "gmail":
        request = service.users().messages().list(
            userId="me", maxResults=1, fields="messages(id)")
    elif name == "drive":
        request = service.files().list(
            pageSize=1, q="trashed=false", fields="files(id)")
    elif name == "calendar":
        request = service.events().list(
            calendarId="primary", maxResults=1, fields="items(id)")
    else:
        raise ValueError("Unknown source")
    # Empty accounts are valid. Only check API access, never fetch bodies.
    data = await asyncio.to_thread(request.execute, num_retries=0)
    key = {"gmail": "messages", "calendar": "items", "drive": "files"}[name]
    return isinstance(data, dict) and "error" not in data and isinstance(data.get(key, []), list)


async def model_read(client):
    base = os.environ["LLM_BASE_URL"].rstrip("/")
    if httpx.URL(base).scheme != "https":
        raise ValueError("HTTPS required")
    response = await client.post(
        base + "/chat/completions",
        headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]},
        json={"model": os.environ["LLM_MODEL_NAME"], "max_tokens": 32,
              "messages": [{"role": "user", "content": "Reply with exactly PREDICTOR_OK"}]},
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip() == "PREDICTOR_OK"


async def check(operation):
    try:
        return await asyncio.wait_for(operation, 18) is True
    except Exception:
        return False


def create_app():
    from app.main import app
    from app.security import require_user
    from app.connectors.gmail import GmailConnector
    from app.connectors.calendar import CalendarConnector
    from app.connectors.drive import DriveConnector
    from app.services import google_tokens, supabase_client

    @app.post("/api/staging/check")
    async def probe(user=Depends(require_user)):
        if not owner_allowed(user.email):
            raise HTTPException(403, "Staging owner required")
        try:
            row = await asyncio.to_thread(supabase_client.get_openviking_key, user.id)
            provisioned = bool(row and row.get("ov_user_id") == user.id)
        except Exception:
            provisioned = False
        try:
            credentials = await asyncio.to_thread(
                google_tokens.get_user_google_credentials, user.id)
        except Exception:
            credentials = None

        async def google(cls, name):
            if credentials is None:
                return False
            return await google_read(cls(credentials=credentials), name)

        async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
            async def healthy(host):
                response = await client.get(host + "/health")
                return response.status_code == 200

            results = await asyncio.gather(
                check(google(GmailConnector, "gmail")),
                check(google(DriveConnector, "drive")),
                check(google(CalendarConnector, "calendar")),
                check(healthy("http://openviking:1933")),
                check(healthy("http://mirofish-backend:5001")),
                check(model_read(client)),
            )
        names = ("Gmail", "Drive", "Calendar", "OpenViking", "MiroFish", "LLM")
        return {"Supabase provisioning": provisioned, **dict(zip(names, results))}

    return app
