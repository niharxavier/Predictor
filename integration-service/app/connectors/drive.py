"""
Google Drive Connector
Fetches the most-recently-modified files for a user and extracts text content.

Per-user only: built from a google.oauth2.credentials.Credentials supplied by
the caller (resolved from the user's stored Google tokens). Google-native docs
are exported to text; plain-text files are downloaded; other binaries are stored
as metadata only.
"""

import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

# Max characters of extracted text stored per file (keeps OpenViking docs sane).
MAX_CONTENT_CHARS = 50_000

# Google-native mime types we know how to export to text, and the export target.
GOOGLE_EXPORT_MIME = {
    "application/vnd.google-apps.document": "text/plain",
    "application/vnd.google-apps.presentation": "text/plain",
    "application/vnd.google-apps.spreadsheet": "text/csv",
}


class DriveConnector:
    """Connector for the Google Drive API (read-only, per-user)."""

    def __init__(self, credentials):
        """Initialize with a per-user google Credentials object."""
        self.credentials = credentials
        self.service = None

    async def authenticate(self):
        from googleapiclient.discovery import build

        if self.credentials is None:
            raise RuntimeError("DriveConnector requires per-user credentials")
        self.service = build("drive", "v3", credentials=self.credentials)
        logger.info("Google Drive authenticated with per-user credentials")

    async def fetch_files(self, max_results: int = 50) -> List[Dict[str, Any]]:
        """Fetch the most-recently-modified files and their text content."""
        if not self.service:
            await self.authenticate()

        try:
            results = self.service.files().list(
                orderBy="modifiedTime desc",
                pageSize=max(1, min(max_results, 200)),
                q="trashed = false",
                fields="files(id, name, mimeType, modifiedTime, webViewLink)",
            ).execute()
            files = results.get("files", [])
            logger.info(f"Drive: found {len(files)} files")

            out: List[Dict[str, Any]] = []
            for f in files:
                content = self._extract_content(f)
                out.append({
                    "id": f.get("id"),
                    "name": f.get("name", "Untitled"),
                    "mimeType": f.get("mimeType", ""),
                    "modified": f.get("modifiedTime", ""),
                    "link": f.get("webViewLink", ""),
                    "content": content,
                })
            logger.info(f"Drive: prepared {len(out)} files for ingestion")
            return out
        except Exception as e:
            logger.error(f"Failed to fetch Drive files: {e}")
            raise

    def _extract_content(self, f: Dict[str, Any]) -> str:
        """Best-effort text extraction; returns '' for unsupported binaries."""
        file_id = f.get("id")
        mime = f.get("mimeType", "")
        try:
            if mime in GOOGLE_EXPORT_MIME:
                data = self.service.files().export_media(
                    fileId=file_id, mimeType=GOOGLE_EXPORT_MIME[mime]
                ).execute()
            elif mime.startswith("text/") or mime in (
                "application/json",
                "application/xml",
            ):
                data = self.service.files().get_media(fileId=file_id).execute()
            else:
                # Unsupported binary (image, pdf, folder, …) — metadata only.
                return ""

            if isinstance(data, bytes):
                text = data.decode("utf-8", errors="replace")
            else:
                text = str(data)
            return text[:MAX_CONTENT_CHARS]
        except Exception as e:
            logger.warning(f"Drive: could not extract content for {file_id}: {e}")
            return ""
