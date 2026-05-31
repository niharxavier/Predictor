"""
Ingestion router - handles data ingestion from various sources
Ingests data into OpenViking context database.

Every route requires a valid Supabase JWT. Fetched documents are stored under
the caller's OpenViking namespace (per-user key), and each run is recorded in
the Supabase `ingestion_jobs` table.

NOTE: the source connectors (Gmail/Slack/Notion/Calendar) still read OAuth
tokens from local files keyed to a single account — the multi-tenant connector
rewrite (per-user tokens from Supabase `oauth_tokens`) is a separate follow-up.
Until then, the *storage* side is per-user but the *fetch* side is shared.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Awaitable, Callable
import logging

from app.security import AuthedUser, require_user
from app.services import supabase_client
from app.connectors.gmail import GmailConnector
from app.connectors.slack import SlackConnector
from app.connectors.notion import NotionConnector
from app.connectors.calendar import CalendarConnector
from app.services.openviking_client import OpenVikingClient

logger = logging.getLogger(__name__)
router = APIRouter()


class IngestResponse(BaseModel):
    status: str
    message: str
    items_ingested: int
    errors: Optional[List[str]] = None


async def _ingest(
    user: AuthedUser,
    source: str,
    fetch: Callable[[], Awaitable[List[Dict[str, Any]]]],
    noun: str,
) -> IngestResponse:
    """Shared pipeline: provision check → fetch → store per-user → record job."""
    if not supabase_client.get_openviking_key(user.id):
        raise HTTPException(
            status_code=409,
            detail="User not provisioned. Call POST /api/users/me/bootstrap first.",
        )

    job = supabase_client.insert_ingestion_job(user.id, source, status="running")
    job_id = job.get("id")

    try:
        items = await fetch()

        ov_client = OpenVikingClient.for_user(user.id)
        ingested = 0
        errors: List[str] = []

        for item in items:
            try:
                await ov_client.store_document(
                    content=item["content"],
                    metadata=item["metadata"],
                    source=source,
                )
                ingested += 1
            except Exception as e:
                errors.append(f"Failed to store {noun}: {str(e)}")

        if job_id:
            supabase_client.update_ingestion_job(
                job_id,
                status="complete",
                items_processed=ingested,
                error="; ".join(errors) if errors else None,
                finished_at=supabase_client.utcnow_iso(),
            )

        return IngestResponse(
            status="success",
            message=f"Ingested {ingested} {noun}s",
            items_ingested=ingested,
            errors=errors if errors else None,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"{source} ingestion failed: {e}")
        if job_id:
            supabase_client.update_ingestion_job(
                job_id,
                status="failed",
                error=str(e),
                finished_at=supabase_client.utcnow_iso(),
            )
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/email", response_model=IngestResponse)
async def ingest_emails(
    max_results: int = 100,
    query: str = "",
    days_back: int = 30,
    user: AuthedUser = Depends(require_user),
):
    """Ingest emails from Gmail."""
    connector = GmailConnector()
    return await _ingest(
        user,
        "gmail",
        lambda: connector.fetch_emails(
            max_results=max_results, query=query, days_back=days_back
        ),
        "email",
    )


@router.post("/slack", response_model=IngestResponse)
async def ingest_slack(
    channels: Optional[str] = None,
    days_back: int = 30,
    include_threads: bool = True,
    user: AuthedUser = Depends(require_user),
):
    """Ingest messages from Slack."""
    connector = SlackConnector()
    return await _ingest(
        user,
        "slack",
        lambda: connector.fetch_messages(
            channels=channels.split(",") if channels else None,
            days_back=days_back,
            include_threads=include_threads,
        ),
        "message",
    )


@router.post("/notion", response_model=IngestResponse)
async def ingest_notion(
    database_ids: Optional[str] = None,
    include_archived: bool = False,
    user: AuthedUser = Depends(require_user),
):
    """Ingest pages from Notion."""
    connector = NotionConnector()
    return await _ingest(
        user,
        "notion",
        lambda: connector.fetch_pages(
            database_ids=database_ids.split(",") if database_ids else None,
            include_archived=include_archived,
        ),
        "page",
    )


@router.post("/calendar", response_model=IngestResponse)
async def ingest_calendar(
    calendar_ids: Optional[str] = None,
    days_back: int = 30,
    days_forward: int = 30,
    user: AuthedUser = Depends(require_user),
):
    """Ingest events from Google Calendar."""
    connector = CalendarConnector()
    return await _ingest(
        user,
        "calendar",
        lambda: connector.fetch_events(
            calendar_ids=calendar_ids.split(",") if calendar_ids else None,
            days_back=days_back,
            days_forward=days_forward,
        ),
        "event",
    )
