"""
Gmail Connector
Fetches emails from Gmail API
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import os
import base64
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


class GmailConnector:
    """Connector for Gmail API"""

    def __init__(self, credentials=None):
        """Initialize Gmail connector.

        Args:
            credentials: a google.oauth2.credentials.Credentials for the
                current user (multi-tenant path). When provided, the connector
                uses it directly and skips all file/CLI fallbacks.
        """
        self.credentials = credentials
        self.credentials_file = os.getenv(
            "GMAIL_CREDENTIALS_FILE",
            "./credentials/gmail_credentials.json"
        )
        self.token_file = os.getenv(
            "GMAIL_TOKEN_FILE",
            "./credentials/gmail_token.json"
        )
        self.service = None

    async def authenticate(self):
        """Authenticate with Gmail API"""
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
                self.service = build('gmail', 'v1', credentials=self.credentials)
                logger.info("Gmail authenticated with per-user credentials")
                return

            SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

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

            self.service = build('gmail', 'v1', credentials=creds)
            logger.info("Gmail authentication successful")

        except Exception as e:
            logger.error(f"Gmail authentication failed: {e}")
            raise

    async def fetch_emails(
        self,
        max_results: int = 100,
        query: Optional[str] = None,
        days_back: Optional[int] = 30
    ) -> List[Dict[str, Any]]:
        """
        Fetch emails from Gmail

        Args:
            max_results: Maximum number of emails to fetch
            query: Gmail search query (e.g., "is:unread", "from:boss@company.com")
            days_back: How many days back to search

        Returns:
            List of email data dictionaries
        """
        if not self.service:
            await self.authenticate()

        try:
            # Build query with date filter
            if days_back:
                date_filter = f"after:{(datetime.now() - timedelta(days=days_back)).strftime('%Y/%m/%d')}"
                if query:
                    query = f"{query} {date_filter}"
                else:
                    query = date_filter

            # List messages
            results = self.service.users().messages().list(
                userId='me',
                q=query,
                maxResults=max_results
            ).execute()

            messages = results.get('messages', [])
            logger.info(f"Found {len(messages)} emails")

            # Fetch full message details
            emails = []
            for msg in messages:
                try:
                    message = self.service.users().messages().get(
                        userId='me',
                        id=msg['id'],
                        format='full'
                    ).execute()

                    email_data = self._parse_message(message)
                    emails.append(email_data)

                except Exception as e:
                    logger.error(f"Failed to fetch message {msg['id']}: {e}")

            logger.info(f"Successfully fetched {len(emails)} emails")
            return emails

        except Exception as e:
            logger.error(f"Failed to fetch emails: {e}")
            raise

    def _parse_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Gmail message into structured data"""
        headers = message['payload'].get('headers', [])

        def get_header(name: str) -> str:
            for header in headers:
                if header['name'].lower() == name.lower():
                    return header['value']
            return ''

        # Extract body
        body = self._get_body(message['payload'])

        # Parse date
        date_str = get_header('Date')
        try:
            from email.utils import parsedate_to_datetime
            parsed_date = parsedate_to_datetime(date_str)
            date = parsed_date.isoformat()
        except:
            date = date_str

        return {
            'id': message['id'],
            'thread_id': message['threadId'],
            'subject': get_header('Subject'),
            'from': get_header('From'),
            'to': get_header('To'),
            'cc': get_header('Cc'),
            'date': date,
            'body': body,
            'labels': message.get('labelIds', []),
            'snippet': message.get('snippet', '')
        }

    def _get_body(self, payload: Dict[str, Any]) -> str:
        """Extract email body from payload"""
        if 'body' in payload and payload['body'].get('data'):
            return base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8')

        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    if 'data' in part['body']:
                        return base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                elif part['mimeType'] == 'text/html':
                    if 'data' in part['body']:
                        html = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                        # Convert HTML to plain text (basic)
                        from html.parser import HTMLParser

                        class HTMLToText(HTMLParser):
                            def __init__(self):
                                super().__init__()
                                self.text = []

                            def handle_data(self, data):
                                self.text.append(data)

                            def get_text(self):
                                return ''.join(self.text)

                        parser = HTMLToText()
                        parser.feed(html)
                        return parser.get_text()

        return ''
