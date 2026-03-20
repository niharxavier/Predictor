"""
OpenViking Client Service
Manages interaction with OpenViking context database
"""

import logging
from typing import List, Dict, Any, Optional
import os
from pathlib import Path

logger = logging.getLogger(__name__)


class OpenVikingClient:
    """Client for OpenViking context database"""

    def __init__(self, base_url: str = "http://localhost:1933", api_key: Optional[str] = None):
        """Initialize OpenViking client"""
        self.base_url = base_url
        self.api_key = api_key
        self.workspace_root = "viking://user"

        # Try to import OpenViking SDK
        try:
            from openviking import AsyncClient
            self.client = AsyncClient(
                base_url=base_url,
                api_key=api_key
            )
            self.sdk_available = True
            logger.info("OpenViking SDK initialized")
        except ImportError:
            logger.warning("OpenViking SDK not available, using HTTP client")
            self.client = None
            self.sdk_available = False

    async def store_email(self, email_data: Dict[str, Any]) -> str:
        """
        Store email in OpenViking

        Args:
            email_data: Email data containing id, subject, body, from, to, date

        Returns:
            URI of stored email (e.g., viking://user/emails/msg_123)
        """
        email_id = email_data.get("id", "unknown")
        path = f"{self.workspace_root}/emails/{email_id}.md"

        # Format email as markdown
        content = f"""# {email_data.get('subject', 'No Subject')}

**From**: {email_data.get('from', 'Unknown')}
**To**: {email_data.get('to', 'Unknown')}
**Date**: {email_data.get('date', 'Unknown')}
**Labels**: {', '.join(email_data.get('labels', []))}

---

{email_data.get('body', '')}
"""

        if self.sdk_available and self.client:
            try:
                # Use OpenViking SDK to store
                await self.client.write(path, content)
                logger.info(f"Stored email at {path}")
                return path
            except Exception as e:
                logger.error(f"Failed to store email: {e}")
                raise
        else:
            # Fallback: store locally
            local_path = Path(f"./data/openviking/emails/{email_id}.md")
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_text(content, encoding="utf-8")
            logger.info(f"Stored email locally at {local_path}")
            return path

    async def store_slack_message(self, message_data: Dict[str, Any]) -> str:
        """
        Store Slack message in OpenViking

        Args:
            message_data: Message data containing channel, user, text, timestamp

        Returns:
            URI of stored message
        """
        channel_id = message_data.get("channel", "unknown")
        ts = message_data.get("ts", "unknown").replace(".", "_")
        path = f"{self.workspace_root}/slack/{channel_id}/{ts}.md"

        content = f"""# Slack Message

**Channel**: {message_data.get('channel_name', channel_id)}
**User**: {message_data.get('user_name', message_data.get('user', 'Unknown'))}
**Timestamp**: {message_data.get('timestamp', 'Unknown')}

---

{message_data.get('text', '')}
"""

        if message_data.get('thread_ts'):
            content += f"\n\n**Thread**: {message_data['thread_ts']}"

        if self.sdk_available and self.client:
            try:
                await self.client.write(path, content)
                logger.info(f"Stored Slack message at {path}")
                return path
            except Exception as e:
                logger.error(f"Failed to store Slack message: {e}")
                raise
        else:
            local_path = Path(f"./data/openviking/slack/{channel_id}/{ts}.md")
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_text(content, encoding="utf-8")
            logger.info(f"Stored Slack message locally at {local_path}")
            return path

    async def store_notion_page(self, page_data: Dict[str, Any]) -> str:
        """
        Store Notion page in OpenViking

        Args:
            page_data: Page data containing id, title, content

        Returns:
            URI of stored page
        """
        page_id = page_data.get("id", "unknown")
        path = f"{self.workspace_root}/notion/{page_id}.md"

        content = f"""# {page_data.get('title', 'Untitled')}

**Page ID**: {page_id}
**Last Edited**: {page_data.get('last_edited_time', 'Unknown')}
**Created**: {page_data.get('created_time', 'Unknown')}

---

{page_data.get('content', '')}
"""

        if self.sdk_available and self.client:
            try:
                await self.client.write(path, content)
                logger.info(f"Stored Notion page at {path}")
                return path
            except Exception as e:
                logger.error(f"Failed to store Notion page: {e}")
                raise
        else:
            local_path = Path(f"./data/openviking/notion/{page_id}.md")
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_text(content, encoding="utf-8")
            logger.info(f"Stored Notion page locally at {local_path}")
            return path

    async def store_calendar_event(self, event_data: Dict[str, Any]) -> str:
        """
        Store Google Calendar event in OpenViking

        Args:
            event_data: Event data containing id, summary, start, end, attendees

        Returns:
            URI of stored event
        """
        event_id = event_data.get("id", "unknown")
        path = f"{self.workspace_root}/calendar/{event_id}.md"

        content = f"""# {event_data.get('summary', 'No Title')}

**Event ID**: {event_id}
**Start**: {event_data.get('start', 'Unknown')}
**End**: {event_data.get('end', 'Unknown')}
**Location**: {event_data.get('location', 'N/A')}
**Attendees**: {', '.join(event_data.get('attendees', []))}

---

{event_data.get('description', '')}
"""

        if self.sdk_available and self.client:
            try:
                await self.client.write(path, content)
                logger.info(f"Stored calendar event at {path}")
                return path
            except Exception as e:
                logger.error(f"Failed to store calendar event: {e}")
                raise
        else:
            local_path = Path(f"./data/openviking/calendar/{event_id}.md")
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_text(content, encoding="utf-8")
            logger.info(f"Stored calendar event locally at {local_path}")
            return path

    async def store_voice_transcript(self, transcript_data: Dict[str, Any]) -> str:
        """
        Store voice transcript in OpenViking

        Args:
            transcript_data: Transcript data containing id, text, timestamp

        Returns:
            URI of stored transcript
        """
        transcript_id = transcript_data.get("id", "unknown")
        path = f"{self.workspace_root}/voice/{transcript_id}.md"

        content = f"""# Voice Note

**ID**: {transcript_id}
**Timestamp**: {transcript_data.get('timestamp', 'Unknown')}
**Duration**: {transcript_data.get('duration', 'Unknown')} seconds
**Language**: {transcript_data.get('language', 'Unknown')}

---

{transcript_data.get('text', '')}
"""

        if self.sdk_available and self.client:
            try:
                await self.client.write(path, content)
                logger.info(f"Stored voice transcript at {path}")
                return path
            except Exception as e:
                logger.error(f"Failed to store voice transcript: {e}")
                raise
        else:
            local_path = Path(f"./data/openviking/voice/{transcript_id}.md")
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_text(content, encoding="utf-8")
            logger.info(f"Stored voice transcript locally at {local_path}")
            return path

    async def search_context(
        self,
        query: str,
        filters: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for relevant context in OpenViking

        Args:
            query: Search query
            filters: List of context types to filter (e.g., ['emails', 'slack'])
            limit: Maximum number of results

        Returns:
            List of matching context items
        """
        if self.sdk_available and self.client:
            try:
                # Use OpenViking search
                search_paths = []
                if filters:
                    for filter_type in filters:
                        search_paths.append(f"{self.workspace_root}/{filter_type}")
                else:
                    search_paths.append(self.workspace_root)

                results = []
                for search_path in search_paths:
                    result = await self.client.search(
                        path=search_path,
                        query=query,
                        limit=limit
                    )
                    results.extend(result)

                logger.info(f"Found {len(results)} results for query: {query}")
                return results[:limit]
            except Exception as e:
                logger.error(f"Search failed: {e}")
                return []
        else:
            logger.warning("Search not available without OpenViking SDK")
            return []

    async def get_all_context(
        self,
        context_types: Optional[List[str]] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Retrieve all context from specified types

        Args:
            context_types: List of context types (e.g., ['emails', 'slack'])

        Returns:
            Dictionary mapping context type to list of items
        """
        if not context_types:
            context_types = ["emails", "slack", "notion", "calendar", "voice"]

        all_context = {}

        for context_type in context_types:
            path = f"{self.workspace_root}/{context_type}"

            if self.sdk_available and self.client:
                try:
                    items = await self.client.list(path)
                    all_context[context_type] = items
                except Exception as e:
                    logger.error(f"Failed to list {context_type}: {e}")
                    all_context[context_type] = []
            else:
                # Fallback: read from local filesystem
                local_path = Path(f"./data/openviking/{context_type}")
                if local_path.exists():
                    files = list(local_path.rglob("*.md"))
                    all_context[context_type] = [
                        {"path": str(f), "content": f.read_text(encoding="utf-8")}
                        for f in files
                    ]
                else:
                    all_context[context_type] = []

        return all_context
