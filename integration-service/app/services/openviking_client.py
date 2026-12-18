"""
OpenViking Client Service
Manages interaction with OpenViking context database.

Multi-tenant: build a per-user client via ``OpenVikingClient.for_user(user_id)``
so the user's stored key + identity are carried on SDK calls, and the local-file
fallback is namespaced under the user's ov_user_id (so users never collide on
disk even when the OpenViking SDK is unavailable). The no-arg form is used by
health checks and falls back to the shared namespace.
"""

import logging
import re
from typing import List, Dict, Any, Optional
import os
from pathlib import Path

logger = logging.getLogger(__name__)


class ContextReadError(RuntimeError):
    """Safe to expose to the job owner without leaking paths or provider details."""

    def __init__(self):
        super().__init__("Could not read prediction context")


class OpenVikingClient:
    """Client for OpenViking context database"""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        account_id: Optional[str] = None,
        ov_user_id: Optional[str] = None,
    ):
        """Initialize OpenViking client.

        Args:
            base_url: OpenViking base URL (defaults to env OPENVIKING_BASE_URL).
            api_key: per-user OpenViking key (X-API-Key). None for health checks.
            account_id: shared OpenViking account (identity header).
            ov_user_id: the user's OpenViking user id (identity header + on-disk
                namespace for the local-file fallback).
        """
        self.base_url = base_url or os.getenv("OPENVIKING_BASE_URL", "http://localhost:1933")
        self.api_key = api_key
        self.account_id = account_id
        self.ov_user_id = ov_user_id
        # Per-user workspace so OpenViking namespaces this user's data.
        self.workspace_root = (
            f"viking://user/{ov_user_id}" if ov_user_id else "viking://user"
        )

        # Try to import OpenViking SDK
        try:
            from openviking import AsyncClient
            self.client = AsyncClient(base_url=self.base_url, api_key=api_key)
            self.sdk_available = True
            logger.info("OpenViking SDK initialized")
        except ImportError:
            logger.warning("OpenViking SDK not available, using HTTP client")
            self.client = None
            self.sdk_available = False

    @classmethod
    def for_user(cls, user_id: str) -> "OpenVikingClient":
        """Build a client scoped to a user using their stored OpenViking key.

        Raises RuntimeError if the user has not been provisioned (no row in
        openviking_keys) — the caller should ensure /bootstrap ran first.
        """
        # Lazy import to avoid a hard Supabase dependency at module load.
        from app.services import supabase_client

        row = supabase_client.get_openviking_key(user_id)
        if not row:
            raise RuntimeError(
                f"User {user_id} has no OpenViking key; call /api/users/me/bootstrap first."
            )
        return cls(
            api_key=row["user_key"],
            account_id=row["account_id"],
            ov_user_id=row["ov_user_id"],
        )

    def _local_dir(self, ctx_type: str) -> Path:
        """Local-fallback storage dir, namespaced per user when known."""
        base = Path("./data/openviking")
        if self.ov_user_id:
            base = base / self.ov_user_id
        return base / ctx_type

    async def _store(self, ctx_type: str, doc_id: str, path: str, content: str) -> str:
        """Write a document via the SDK if available, else to a local file."""
        if self.sdk_available and self.client:
            try:
                await self.client.write(path, content)
                logger.info(f"Stored {ctx_type} at {path}")
                return path
            except Exception as e:
                logger.error(f"Failed to store {ctx_type}: {e}")
                raise
        local_path = self._local_dir(ctx_type) / f"{doc_id}.md"
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_text(content, encoding="utf-8")
        logger.info(f"Stored {ctx_type} locally at {local_path}")
        return path

    async def store_email(self, email_data: Dict[str, Any]) -> str:
        """Store email in the user's OpenViking namespace."""
        email_id = email_data.get("id", "unknown")
        path = f"{self.workspace_root}/emails/{email_id}.md"
        content = f"""# {email_data.get('subject', 'No Subject')}

**From**: {email_data.get('from', 'Unknown')}
**To**: {email_data.get('to', 'Unknown')}
**Date**: {email_data.get('date', 'Unknown')}
**Labels**: {', '.join(email_data.get('labels', []))}

---

{email_data.get('body', '')}
"""
        return await self._store("emails", email_id, path, content)

    async def store_slack_message(self, message_data: Dict[str, Any]) -> str:
        """Store Slack message in the user's OpenViking namespace."""
        channel_id = message_data.get("channel", "unknown")
        ts = message_data.get("ts", "unknown").replace(".", "_")
        doc_id = f"{channel_id}_{ts}"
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
        return await self._store("slack", doc_id, path, content)

    async def store_notion_page(self, page_data: Dict[str, Any]) -> str:
        """Store Notion page in the user's OpenViking namespace."""
        page_id = page_data.get("id", "unknown")
        path = f"{self.workspace_root}/notion/{page_id}.md"
        content = f"""# {page_data.get('title', 'Untitled')}

**Page ID**: {page_id}
**Last Edited**: {page_data.get('last_edited_time', 'Unknown')}
**Created**: {page_data.get('created_time', 'Unknown')}

---

{page_data.get('content', '')}
"""
        return await self._store("notion", page_id, path, content)

    async def store_calendar_event(self, event_data: Dict[str, Any]) -> str:
        """Store Google Calendar event in the user's OpenViking namespace."""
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
        return await self._store("calendar", event_id, path, content)

    async def store_drive_file(self, file_data: Dict[str, Any]) -> str:
        """Store a Google Drive file in the user's OpenViking namespace."""
        file_id = file_data.get("id", "unknown")
        path = f"{self.workspace_root}/drive/{file_id}.md"
        content = f"""# {file_data.get('name', 'Untitled')}

**File ID**: {file_id}
**Type**: {file_data.get('mimeType', 'Unknown')}
**Modified**: {file_data.get('modified', 'Unknown')}
**Link**: {file_data.get('link', 'N/A')}

---

{file_data.get('content', '')}
"""
        return await self._store("drive", file_id, path, content)

    async def store_voice_transcript(self, transcript_data: Dict[str, Any]) -> str:
        """Store voice transcript in the user's OpenViking namespace."""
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
        return await self._store("voice", transcript_id, path, content)

    async def prediction_documents(self, source: str) -> dict[str, str]:
        """Read a scoped SDK listing without treating a provider error as an empty result."""
        if not self.ov_user_id or not re.fullmatch(r"[A-Za-z0-9_-]+", self.ov_user_id):
            raise ContextReadError()
        if source not in ("emails", "calendar", "drive", "slack", "notion", "voice"):
            raise ContextReadError()
        root = f"{self.workspace_root}/{source}/"
        pending = [root.rstrip("/")]
        documents = {}
        visited = set()
        try:
            while pending:
                folder = pending.pop()
                if folder in visited:
                    continue
                visited.add(folder)
                try:
                    entries = await self.client.list(folder)
                except FileNotFoundError:
                    if folder == root.rstrip("/"):
                        return {}
                    raise
                for entry in entries:
                    uri = entry.get("uri") or entry["path"]
                    if not uri.startswith(folder + "/"):
                        raise ContextReadError()
                    relative = uri[len(root):].rstrip("/")
                    # Reject ambiguous URI components before any SDK read.
                    if any(part in ("", ".", "..") or re.search(r"[\\%?#\x00-\x1f]", part)
                           for part in relative.split("/")):
                        raise ContextReadError()
                    if entry.get("isDir") or entry.get("is_dir"):
                        pending.append(root + relative)
                    elif uri.endswith(".md"):
                        body = entry.get("content")
                        if body is None:
                            body = await self.client.read(uri)
                        if not isinstance(body, str):
                            raise ContextReadError()
                        documents[relative] = body
        except Exception:
            raise ContextReadError() from None
        return documents

    async def search_context(
        self,
        query: str,
        filters: Optional[List[str]] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Search for relevant context in the user's OpenViking namespace."""
        if self.sdk_available and self.client:
            try:
                search_paths = []
                if filters:
                    for filter_type in filters:
                        search_paths.append(f"{self.workspace_root}/{filter_type}")
                else:
                    search_paths.append(self.workspace_root)

                results: List[Dict[str, Any]] = []
                for search_path in search_paths:
                    result = await self.client.search(
                        path=search_path, query=query, limit=limit
                    )
                    results.extend(result)
                logger.info(f"Found {len(results)} results for query: {query}")
                return results[:limit]
            except Exception as e:
                logger.error(f"Search failed: {e}")
                return []
        logger.warning("Search not available without OpenViking SDK")
        return []

    async def get_all_context(
        self, context_types: Optional[List[str]] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Retrieve all of the user's context for the given types."""
        if not context_types:
            context_types = ["emails", "slack", "notion", "calendar", "voice"]

        all_context: Dict[str, List[Dict[str, Any]]] = {}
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
                local_path = self._local_dir(context_type)
                if local_path.exists():
                    files = list(local_path.rglob("*.md"))
                    all_context[context_type] = [
                        {"path": str(f), "content": f.read_text(encoding="utf-8")}
                        for f in files
                    ]
                else:
                    all_context[context_type] = []
        return all_context
