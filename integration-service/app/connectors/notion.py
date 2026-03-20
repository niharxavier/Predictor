"""
Notion Connector
Fetches pages from Notion API
"""

import logging
from typing import List, Dict, Any, Optional
import os

logger = logging.getLogger(__name__)


class NotionConnector:
    """Connector for Notion API"""

    def __init__(self):
        """Initialize Notion connector"""
        self.api_key = os.getenv("NOTION_API_KEY")
        self.client = None

    async def authenticate(self):
        """Authenticate with Notion API"""
        try:
            from notion_client import AsyncClient

            if not self.api_key:
                raise ValueError("NOTION_API_KEY not configured")

            self.client = AsyncClient(auth=self.api_key)
            logger.info("Notion authentication successful")

        except Exception as e:
            logger.error(f"Notion authentication failed: {e}")
            raise

    async def fetch_pages(
        self,
        database_ids: Optional[List[str]] = None,
        include_archived: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Fetch pages from Notion

        Args:
            database_ids: List of database IDs (None = search all accessible pages)
            include_archived: Whether to include archived pages

        Returns:
            List of page data dictionaries
        """
        if not self.client:
            await self.authenticate()

        try:
            all_pages = []

            if database_ids:
                # Fetch from specific databases
                for db_id in database_ids:
                    pages = await self._fetch_database_pages(db_id, include_archived)
                    all_pages.extend(pages)
            else:
                # Search all accessible pages
                pages = await self._search_all_pages(include_archived)
                all_pages.extend(pages)

            logger.info(f"Fetched {len(all_pages)} pages from Notion")
            return all_pages

        except Exception as e:
            logger.error(f"Failed to fetch Notion pages: {e}")
            raise

    async def _fetch_database_pages(
        self,
        database_id: str,
        include_archived: bool
    ) -> List[Dict[str, Any]]:
        """Fetch pages from a specific database"""
        try:
            response = await self.client.databases.query(
                database_id=database_id,
                filter={} if include_archived else {"property": "Archived", "checkbox": {"equals": False}}
            )

            pages = []
            for page in response.get('results', []):
                page_data = await self._parse_page(page)
                pages.append(page_data)

            return pages

        except Exception as e:
            logger.error(f"Failed to fetch database {database_id}: {e}")
            return []

    async def _search_all_pages(self, include_archived: bool) -> List[Dict[str, Any]]:
        """Search all accessible pages"""
        try:
            filter_params = {"filter": {"value": "page", "property": "object"}}
            if not include_archived:
                filter_params["filter"]["archived"] = False

            response = await self.client.search(**filter_params)

            pages = []
            for page in response.get('results', []):
                page_data = await self._parse_page(page)
                pages.append(page_data)

            return pages

        except Exception as e:
            logger.error(f"Failed to search pages: {e}")
            return []

    async def _parse_page(self, page: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Notion page into structured data"""
        page_id = page['id']

        # Get page title
        title = self._extract_title(page)

        # Get page content (blocks)
        content = await self._get_page_content(page_id)

        return {
            'id': page_id,
            'title': title,
            'content': content,
            'created_time': page.get('created_time'),
            'last_edited_time': page.get('last_edited_time'),
            'url': page.get('url'),
            'properties': page.get('properties', {})
        }

    def _extract_title(self, page: Dict[str, Any]) -> str:
        """Extract title from page properties"""
        properties = page.get('properties', {})

        # Try to find title property
        for prop_name, prop_value in properties.items():
            if prop_value.get('type') == 'title':
                title_array = prop_value.get('title', [])
                if title_array:
                    return ''.join([t.get('plain_text', '') for t in title_array])

        return 'Untitled'

    async def _get_page_content(self, page_id: str) -> str:
        """Get page content as markdown"""
        try:
            response = await self.client.blocks.children.list(block_id=page_id)
            blocks = response.get('results', [])

            # Convert blocks to markdown
            content_parts = []
            for block in blocks:
                block_text = self._block_to_markdown(block)
                if block_text:
                    content_parts.append(block_text)

            return '\n\n'.join(content_parts)

        except Exception as e:
            logger.error(f"Failed to get page content: {e}")
            return ''

    def _block_to_markdown(self, block: Dict[str, Any]) -> str:
        """Convert Notion block to markdown"""
        block_type = block.get('type')

        if block_type == 'paragraph':
            return self._rich_text_to_plain(block['paragraph'].get('rich_text', []))

        elif block_type == 'heading_1':
            text = self._rich_text_to_plain(block['heading_1'].get('rich_text', []))
            return f"# {text}"

        elif block_type == 'heading_2':
            text = self._rich_text_to_plain(block['heading_2'].get('rich_text', []))
            return f"## {text}"

        elif block_type == 'heading_3':
            text = self._rich_text_to_plain(block['heading_3'].get('rich_text', []))
            return f"### {text}"

        elif block_type == 'bulleted_list_item':
            text = self._rich_text_to_plain(block['bulleted_list_item'].get('rich_text', []))
            return f"- {text}"

        elif block_type == 'numbered_list_item':
            text = self._rich_text_to_plain(block['numbered_list_item'].get('rich_text', []))
            return f"1. {text}"

        elif block_type == 'to_do':
            text = self._rich_text_to_plain(block['to_do'].get('rich_text', []))
            checked = block['to_do'].get('checked', False)
            checkbox = "[x]" if checked else "[ ]"
            return f"{checkbox} {text}"

        elif block_type == 'code':
            text = self._rich_text_to_plain(block['code'].get('rich_text', []))
            language = block['code'].get('language', '')
            return f"```{language}\n{text}\n```"

        else:
            # Default: try to extract text
            if block_type in block:
                rich_text = block[block_type].get('rich_text', [])
                return self._rich_text_to_plain(rich_text)

        return ''

    def _rich_text_to_plain(self, rich_text: List[Dict[str, Any]]) -> str:
        """Convert Notion rich text to plain text"""
        return ''.join([rt.get('plain_text', '') for rt in rich_text])
