"""
Google Calendar Connector
Fetches events from Google Calendar API
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import os

logger = logging.getLogger(__name__)


class CalendarConnector:
    """Connector for Google Calendar API"""

    def __init__(self, credentials=None):
        """Initialize Calendar connector.

        Args:
            credentials: a google.oauth2.credentials.Credentials for the
                current user (multi-tenant path). When provided, the connector
                uses it directly and skips all file/CLI fallbacks.
        """
        self.credentials = credentials
        self.credentials_file = os.getenv(
            "GOOGLE_CALENDAR_CREDENTIALS_FILE",
            "./credentials/calendar_credentials.json"
        )
        self.token_file = os.getenv(
            "GOOGLE_CALENDAR_TOKEN_FILE",
            "./credentials/calendar_token.json"
        )
        self.service = None

    async def authenticate(self):
        """Authenticate with Google Calendar API"""
        try:
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from google.auth.transport.requests import Request
            from googleapiclient.discovery import build
            import json
            import pickle
            from pathlib import Path

            # Multi-tenant path: per-user credentials supplied by the caller.
            if self.credentials is not None:
                self.service = build('calendar', 'v3', credentials=self.credentials)
                logger.info("Google Calendar authenticated with per-user credentials")
                return

            SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']

            creds = None

            # First: check for tokens saved by the web OAuth flow (auth.py)
            web_tokens_dir = Path(self.token_file).parent / "tokens"
            web_token_file = None
            if web_tokens_dir.exists():
                candidates = sorted(web_tokens_dir.glob("*_google_tokens.json"))
                if candidates:
                    web_token_file = candidates[0]

            if web_token_file:
                try:
                    token_data = json.loads(web_token_file.read_text())
                    creds = Credentials(
                        token=token_data.get("token"),
                        refresh_token=token_data.get("refresh_token"),
                        token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
                        client_id=token_data.get("client_id"),
                        client_secret=token_data.get("client_secret"),
                        scopes=token_data.get("scopes"),
                    )
                    logger.info(f"Loaded web OAuth tokens from {web_token_file.name}")
                except Exception as e:
                    logger.warning(f"Failed to load web OAuth tokens: {e}")
                    creds = None

            # Fallback: load pickle token (legacy CLI flow)
            if not creds:
                token_path = Path(self.token_file)
                if token_path.exists():
                    try:
                        with open(token_path, 'rb') as token:
                            creds = pickle.load(token)
                    except Exception as e:
                        logger.warning(f"Failed to load pickle token: {e}")
                        creds = None

            # If no valid credentials, authenticate
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                    # Persist refreshed token back to web token file if that's what we loaded
                    if web_token_file:
                        try:
                            token_data["token"] = creds.token
                            web_token_file.write_text(json.dumps(token_data))
                        except Exception:
                            pass
                else:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_file, SCOPES
                    )
                    creds = flow.run_local_server(port=0)

                    # Save token (pickle fallback path)
                    token_path = Path(self.token_file)
                    token_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(token_path, 'wb') as token:
                        pickle.dump(creds, token)

            self.service = build('calendar', 'v3', credentials=creds)
            logger.info("Google Calendar authentication successful")

        except Exception as e:
            logger.error(f"Calendar authentication failed: {e}")
            raise

    async def fetch_events(
        self,
        calendar_ids: Optional[List[str]] = None,
        days_back: int = 30,
        days_forward: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Fetch events from Google Calendar

        Args:
            calendar_ids: List of calendar IDs (None = primary calendar)
            days_back: How many days back to fetch
            days_forward: How many days forward to fetch

        Returns:
            List of event data dictionaries
        """
        if not self.service:
            await self.authenticate()

        try:
            # Use primary calendar if none specified
            if not calendar_ids:
                calendar_ids = ['primary']

            # Calculate time range
            time_min = (datetime.utcnow() - timedelta(days=days_back)).isoformat() + 'Z'
            time_max = (datetime.utcnow() + timedelta(days=days_forward)).isoformat() + 'Z'

            all_events = []

            for calendar_id in calendar_ids:
                try:
                    events_result = self.service.events().list(
                        calendarId=calendar_id,
                        timeMin=time_min,
                        timeMax=time_max,
                        maxResults=100,
                        singleEvents=True,
                        orderBy='startTime'
                    ).execute()

                    events = events_result.get('items', [])

                    for event in events:
                        event_data = self._parse_event(event)
                        all_events.append(event_data)

                except Exception as e:
                    logger.error(f"Failed to fetch events from calendar {calendar_id}: {e}")

            logger.info(f"Fetched {len(all_events)} calendar events")
            return all_events

        except Exception as e:
            logger.error(f"Failed to fetch calendar events: {e}")
            raise

    def _parse_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Parse calendar event into structured data"""
        # Get start/end times
        start = event.get('start', {})
        end = event.get('end', {})

        start_time = start.get('dateTime') or start.get('date')
        end_time = end.get('dateTime') or end.get('date')

        # Get attendees
        attendees = []
        for attendee in event.get('attendees', []):
            attendees.append(attendee.get('email', 'Unknown'))

        # Get creator and organizer
        creator = event.get('creator', {}).get('email', 'Unknown')
        organizer = event.get('organizer', {}).get('email', 'Unknown')

        return {
            'id': event.get('id'),
            'summary': event.get('summary', 'No Title'),
            'description': event.get('description', ''),
            'start': start_time,
            'end': end_time,
            'location': event.get('location', ''),
            'attendees': attendees,
            'creator': creator,
            'organizer': organizer,
            'status': event.get('status'),
            'html_link': event.get('htmlLink'),
            'recurrence': event.get('recurrence', [])
        }
