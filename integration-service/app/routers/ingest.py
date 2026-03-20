"""
Data Ingestion Router
Endpoints for ingesting data from external sources
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Request
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import logging

from app.connectors.gmail import GmailConnector
from app.connectors.slack import SlackConnector
from app.connectors.notion import NotionConnector
from app.connectors.calendar import CalendarConnector

logger = logging.getLogger(__name__)

router = APIRouter()


class EmailIngestRequest(BaseModel):
    """Request to ingest emails"""
    max_results: int = 100
    query: Optional[str] = None  # Gmail search query (e.g., "is:unread" or "from:boss@company.com")
    days_back: Optional[int] = 30


class SlackIngestRequest(BaseModel):
    """Request to ingest Slack messages"""
    channels: Optional[List[str]] = None  # Specific channel IDs, or None for all
    days_back: Optional[int] = 30
    include_threads: bool = True


class NotionIngestRequest(BaseModel):
    """Request to ingest Notion pages"""
    database_ids: Optional[List[str]] = None  # Specific databases, or None for all accessible
    include_archived: bool = False


class CalendarIngestRequest(BaseModel):
    """Request to ingest calendar events"""
    calendar_ids: Optional[List[str]] = None  # Specific calendars, or None for primary
    days_back: int = 30
    days_forward: int = 30


class IngestResponse(BaseModel):
    """Response from ingestion"""
    status: str
    message: str
    items_ingested: int
    errors: List[str] = []


@router.post("/email", response_model=IngestResponse)
async def ingest_emails(
    request_data: EmailIngestRequest,
    background_tasks: BackgroundTasks,
    req: Request
):
    """
    Ingest emails from Gmail

    This endpoint fetches emails from Gmail and stores them in OpenViking.
    Requires Gmail API credentials to be configured.
    """
    try:
        ov_client = req.app.state.ov_client
        gmail = GmailConnector()

        # Fetch emails
        logger.info(f"Fetching up to {request_data.max_results} emails...")
        emails = await gmail.fetch_emails(
            max_results=request_data.max_results,
            query=request_data.query,
            days_back=request_data.days_back
        )

        # Store in OpenViking
        stored_count = 0
        errors = []

        for email in emails:
            try:
                await ov_client.store_email(email)
                stored_count += 1
            except Exception as e:
                logger.error(f"Failed to store email {email.get('id')}: {e}")
                errors.append(f"Email {email.get('id')}: {str(e)}")

        return IngestResponse(
            status="success" if stored_count > 0 else "partial_failure",
            message=f"Ingested {stored_count} emails from Gmail",
            items_ingested=stored_count,
            errors=errors
        )

    except Exception as e:
        logger.error(f"Email ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/slack", response_model=IngestResponse)
async def ingest_slack(
    request_data: SlackIngestRequest,
    background_tasks: BackgroundTasks,
    req: Request
):
    """
    Ingest messages from Slack

    This endpoint fetches messages from Slack channels and stores them in OpenViking.
    Requires Slack bot token to be configured.
    """
    try:
        ov_client = req.app.state.ov_client
        slack = SlackConnector()

        # Fetch messages
        logger.info(f"Fetching Slack messages from channels...")
        messages = await slack.fetch_messages(
            channels=request_data.channels,
            days_back=request_data.days_back,
            include_threads=request_data.include_threads
        )

        # Store in OpenViking
        stored_count = 0
        errors = []

        for message in messages:
            try:
                await ov_client.store_slack_message(message)
                stored_count += 1
            except Exception as e:
                logger.error(f"Failed to store Slack message: {e}")
                errors.append(str(e))

        return IngestResponse(
            status="success" if stored_count > 0 else "partial_failure",
            message=f"Ingested {stored_count} Slack messages",
            items_ingested=stored_count,
            errors=errors
        )

    except Exception as e:
        logger.error(f"Slack ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/notion", response_model=IngestResponse)
async def ingest_notion(
    request_data: NotionIngestRequest,
    background_tasks: BackgroundTasks,
    req: Request
):
    """
    Ingest pages from Notion

    This endpoint fetches pages from Notion and stores them in OpenViking.
    Requires Notion API key to be configured.
    """
    try:
        ov_client = req.app.state.ov_client
        notion = NotionConnector()

        # Fetch pages
        logger.info(f"Fetching Notion pages...")
        pages = await notion.fetch_pages(
            database_ids=request_data.database_ids,
            include_archived=request_data.include_archived
        )

        # Store in OpenViking
        stored_count = 0
        errors = []

        for page in pages:
            try:
                await ov_client.store_notion_page(page)
                stored_count += 1
            except Exception as e:
                logger.error(f"Failed to store Notion page: {e}")
                errors.append(str(e))

        return IngestResponse(
            status="success" if stored_count > 0 else "partial_failure",
            message=f"Ingested {stored_count} Notion pages",
            items_ingested=stored_count,
            errors=errors
        )

    except Exception as e:
        logger.error(f"Notion ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar", response_model=IngestResponse)
async def ingest_calendar(
    request_data: CalendarIngestRequest,
    background_tasks: BackgroundTasks,
    req: Request
):
    """
    Ingest events from Google Calendar

    This endpoint fetches calendar events and stores them in OpenViking.
    Requires Google Calendar API credentials to be configured.
    """
    try:
        ov_client = req.app.state.ov_client
        calendar = CalendarConnector()

        # Fetch events
        logger.info(f"Fetching calendar events...")
        events = await calendar.fetch_events(
            calendar_ids=request_data.calendar_ids,
            days_back=request_data.days_back,
            days_forward=request_data.days_forward
        )

        # Store in OpenViking
        stored_count = 0
        errors = []

        for event in events:
            try:
                await ov_client.store_calendar_event(event)
                stored_count += 1
            except Exception as e:
                logger.error(f"Failed to store calendar event: {e}")
                errors.append(str(e))

        return IngestResponse(
            status="success" if stored_count > 0 else "partial_failure",
            message=f"Ingested {stored_count} calendar events",
            items_ingested=stored_count,
            errors=errors
        )

    except Exception as e:
        logger.error(f"Calendar ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def get_ingestion_status():
    """Get status of data ingestion connectors"""
    import os

    status = {
        "gmail": {
            "configured": bool(os.getenv("GMAIL_CLIENT_ID")),
            "status": "ready" if os.getenv("GMAIL_CLIENT_ID") else "not_configured"
        },
        "slack": {
            "configured": bool(os.getenv("SLACK_BOT_TOKEN")),
            "status": "ready" if os.getenv("SLACK_BOT_TOKEN") else "not_configured"
        },
        "notion": {
            "configured": bool(os.getenv("NOTION_API_KEY")),
            "status": "ready" if os.getenv("NOTION_API_KEY") else "not_configured"
        },
        "calendar": {
            "configured": bool(os.getenv("GOOGLE_CALENDAR_CREDENTIALS_FILE")),
            "status": "ready" if os.getenv("GOOGLE_CALENDAR_CREDENTIALS_FILE") else "not_configured"
        }
    }

    return status
