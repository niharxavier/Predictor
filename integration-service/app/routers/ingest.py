"""
Data Ingestion Router
Endpoints for ingesting data from external sources into OpenViking.

Every route requires a valid Supabase JWT. Fetched documents are stored under
the caller's OpenViking namespace (per-user key/identity), and each run is
recorded in the Supabase `ingestion_jobs` table.

Google sources (Gmail/Calendar/Drive) now fetch with per-user credentials
resolved from the caller's Supabase-stored Google tokens (`oauth_tokens`),
refreshing the access token as needed. Slack/Notion still use the legacy
single-account/file path.
"""

import logging
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.security import AuthedUser, require_user
from app.services import supabase_client, google_tokens
from app.services.openviking_client import OpenVikingClient
from app.connectors.gmail import GmailConnector
from app.connectors.slack import SlackConnector
from app.connectors.notion import NotionConnector
from app.connectors.calendar import CalendarConnector
from app.connectors.drive import DriveConnector

logger = logging.getLogger(__name__)
router = APIRouter()


class EmailIngestRequest(BaseModel):
    max_results: int = 100
    query: Optional[str] = None
    days_back: Optional[int] = 30


class SlackIngestRequest(BaseModel):
    channels: Optional[List[str]] = None
    days_back: Optional[int] = 30
    include_threads: bool = True


class NotionIngestRequest(BaseModel):
    database_ids: Optional[List[str]] = None
    include_archived: bool = False


class CalendarIngestRequest(BaseModel):
    calendar_ids: Optional[List[str]] = None
    days_back: int = 30
    days_forward: int = 30


class DriveIngestRequest(BaseModel):
    max_results: int = 50


class IngestResponse(BaseModel):
    status: str
    message: str
    items_ingested: int
    errors: List[str] = []


def _require_provisioned(user: AuthedUser) -> OpenVikingClient:
    """Ensure the user has an OpenViking key, returning a per-user client."""
    if not supabase_client.get_openviking_key(user.id):
        raise HTTPException(
            status_code=409,
            detail="User not provisioned. Call POST /api/users/me/bootstrap first.",
        )
    return OpenVikingClient.for_user(user.id)


def _google_credentials(user: AuthedUser):
    """Resolve the caller's Google credentials, or 409 if not connected."""
    try:
        return google_tokens.get_user_google_credentials(user.id)
    except google_tokens.GoogleNotConnectedError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/email", response_model=IngestResponse)
async def ingest_emails(
    request_data: EmailIngestRequest,
    user: AuthedUser = Depends(require_user),
):
    """Ingest emails from Gmail into the caller's namespace."""
    ov_client = _require_provisioned(user)
    creds = _google_credentials(user)
    job = supabase_client.insert_ingestion_job(user.id, "gmail", status="running")
    job_id = job.get("id")
    try:
        gmail = GmailConnector(credentials=creds)
        emails = await gmail.fetch_emails(
            max_results=request_data.max_results,
            query=request_data.query,
            days_back=request_data.days_back,
        )
        stored, errors = 0, []
        for email in emails:
            try:
                await ov_client.store_email(email)
                stored += 1
            except Exception as e:
                errors.append(f"Email {email.get('id')}: {str(e)}")

        supabase_client.update_ingestion_job(
            job_id,
            status="complete",
            items_processed=stored,
            error="; ".join(errors) if errors else None,
            finished_at=supabase_client.utcnow_iso(),
        )
        return IngestResponse(
            status="success" if stored > 0 else "partial_failure",
            message=f"Ingested {stored} emails from Gmail",
            items_ingested=stored,
            errors=errors,
        )
    except Exception as e:
        logger.error(f"Email ingestion failed: {e}")
        supabase_client.update_ingestion_job(
            job_id, status="failed", error=str(e),
            finished_at=supabase_client.utcnow_iso(),
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/slack", response_model=IngestResponse)
async def ingest_slack(
    request_data: SlackIngestRequest,
    user: AuthedUser = Depends(require_user),
):
    """Ingest messages from Slack into the caller's namespace."""
    ov_client = _require_provisioned(user)
    job = supabase_client.insert_ingestion_job(user.id, "slack", status="running")
    job_id = job.get("id")
    try:
        slack = SlackConnector()
        messages = await slack.fetch_messages(
            channels=request_data.channels,
            days_back=request_data.days_back,
            include_threads=request_data.include_threads,
        )
        stored, errors = 0, []
        for message in messages:
            try:
                await ov_client.store_slack_message(message)
                stored += 1
            except Exception as e:
                errors.append(str(e))

        supabase_client.update_ingestion_job(
            job_id,
            status="complete",
            items_processed=stored,
            error="; ".join(errors) if errors else None,
            finished_at=supabase_client.utcnow_iso(),
        )
        return IngestResponse(
            status="success" if stored > 0 else "partial_failure",
            message=f"Ingested {stored} Slack messages",
            items_ingested=stored,
            errors=errors,
        )
    except Exception as e:
        logger.error(f"Slack ingestion failed: {e}")
        supabase_client.update_ingestion_job(
            job_id, status="failed", error=str(e),
            finished_at=supabase_client.utcnow_iso(),
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/notion", response_model=IngestResponse)
async def ingest_notion(
    request_data: NotionIngestRequest,
    user: AuthedUser = Depends(require_user),
):
    """Ingest pages from Notion into the caller's namespace."""
    ov_client = _require_provisioned(user)
    job = supabase_client.insert_ingestion_job(user.id, "notion", status="running")
    job_id = job.get("id")
    try:
        notion = NotionConnector()
        pages = await notion.fetch_pages(
            database_ids=request_data.database_ids,
            include_archived=request_data.include_archived,
        )
        stored, errors = 0, []
        for page in pages:
            try:
                await ov_client.store_notion_page(page)
                stored += 1
            except Exception as e:
                errors.append(str(e))

        supabase_client.update_ingestion_job(
            job_id,
            status="complete",
            items_processed=stored,
            error="; ".join(errors) if errors else None,
            finished_at=supabase_client.utcnow_iso(),
        )
        return IngestResponse(
            status="success" if stored > 0 else "partial_failure",
            message=f"Ingested {stored} Notion pages",
            items_ingested=stored,
            errors=errors,
        )
    except Exception as e:
        logger.error(f"Notion ingestion failed: {e}")
        supabase_client.update_ingestion_job(
            job_id, status="failed", error=str(e),
            finished_at=supabase_client.utcnow_iso(),
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar", response_model=IngestResponse)
async def ingest_calendar(
    request_data: CalendarIngestRequest,
    user: AuthedUser = Depends(require_user),
):
    """Ingest events from Google Calendar into the caller's namespace."""
    ov_client = _require_provisioned(user)
    creds = _google_credentials(user)
    job = supabase_client.insert_ingestion_job(user.id, "calendar", status="running")
    job_id = job.get("id")
    try:
        calendar = CalendarConnector(credentials=creds)
        events = await calendar.fetch_events(
            calendar_ids=request_data.calendar_ids,
            days_back=request_data.days_back,
            days_forward=request_data.days_forward,
        )
        stored, errors = 0, []
        for event in events:
            try:
                await ov_client.store_calendar_event(event)
                stored += 1
            except Exception as e:
                errors.append(str(e))

        supabase_client.update_ingestion_job(
            job_id,
            status="complete",
            items_processed=stored,
            error="; ".join(errors) if errors else None,
            finished_at=supabase_client.utcnow_iso(),
        )
        return IngestResponse(
            status="success" if stored > 0 else "partial_failure",
            message=f"Ingested {stored} calendar events",
            items_ingested=stored,
            errors=errors,
        )
    except Exception as e:
        logger.error(f"Calendar ingestion failed: {e}")
        supabase_client.update_ingestion_job(
            job_id, status="failed", error=str(e),
            finished_at=supabase_client.utcnow_iso(),
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/drive", response_model=IngestResponse)
async def ingest_drive(
    request_data: DriveIngestRequest,
    user: AuthedUser = Depends(require_user),
):
    """Ingest recent Google Drive files into the caller's namespace."""
    ov_client = _require_provisioned(user)
    creds = _google_credentials(user)
    job = supabase_client.insert_ingestion_job(user.id, "drive", status="running")
    job_id = job.get("id")
    try:
        drive = DriveConnector(credentials=creds)
        files = await drive.fetch_files(max_results=request_data.max_results)
        stored, errors = 0, []
        for f in files:
            try:
                await ov_client.store_drive_file(f)
                stored += 1
            except Exception as e:
                errors.append(f"File {f.get('id')}: {str(e)}")

        supabase_client.update_ingestion_job(
            job_id,
            status="complete",
            items_processed=stored,
            error="; ".join(errors) if errors else None,
            finished_at=supabase_client.utcnow_iso(),
        )
        return IngestResponse(
            status="success" if stored > 0 else "partial_failure",
            message=f"Ingested {stored} Drive files",
            items_ingested=stored,
            errors=errors,
        )
    except Exception as e:
        logger.error(f"Drive ingestion failed: {e}")
        supabase_client.update_ingestion_job(
            job_id, status="failed", error=str(e),
            finished_at=supabase_client.utcnow_iso(),
        )
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def get_ingestion_status(user: AuthedUser = Depends(require_user)):
    """Report per-user connector status + config.

    Google sources (gmail/calendar/drive) are "connected" when the caller has
    Google tokens stored. Slack/Notion still reflect server-side config.
    """
    import os

    google_connected = supabase_client.get_oauth_tokens(user.id, "google") is not None
    connectors = {
        "gmail": {"configured": True, "connected": google_connected,
                  "status": "ready" if google_connected else "not_connected"},
        "calendar": {"configured": True, "connected": google_connected,
                     "status": "ready" if google_connected else "not_connected"},
        "drive": {"configured": True, "connected": google_connected,
                  "status": "ready" if google_connected else "not_connected"},
        "slack": {"configured": bool(os.getenv("SLACK_BOT_TOKEN")), "connected": False,
                  "status": "ready" if os.getenv("SLACK_BOT_TOKEN") else "not_configured"},
        "notion": {"configured": bool(os.getenv("NOTION_API_KEY")), "connected": False,
                   "status": "ready" if os.getenv("NOTION_API_KEY") else "not_configured"},
    }
    return {"google_connected": google_connected, "connectors": connectors}
