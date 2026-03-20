"""
Slack Connector
Fetches messages from Slack API
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import os

logger = logging.getLogger(__name__)


class SlackConnector:
    """Connector for Slack API"""

    def __init__(self):
        """Initialize Slack connector"""
        self.bot_token = os.getenv("SLACK_BOT_TOKEN")
        self.user_token = os.getenv("SLACK_USER_TOKEN")
        self.client = None

    async def authenticate(self):
        """Authenticate with Slack API"""
        try:
            from slack_sdk.web.async_client import AsyncWebClient

            if not self.bot_token:
                raise ValueError("SLACK_BOT_TOKEN not configured")

            self.client = AsyncWebClient(token=self.bot_token)

            # Test authentication
            response = await self.client.auth_test()
            logger.info(f"Slack authentication successful for team: {response['team']}")

        except Exception as e:
            logger.error(f"Slack authentication failed: {e}")
            raise

    async def fetch_messages(
        self,
        channels: Optional[List[str]] = None,
        days_back: int = 30,
        include_threads: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Fetch messages from Slack

        Args:
            channels: List of channel IDs (None = all channels)
            days_back: How many days back to fetch
            include_threads: Whether to fetch thread replies

        Returns:
            List of message data dictionaries
        """
        if not self.client:
            await self.authenticate()

        try:
            # Get channels if not specified
            if not channels:
                channels_list = await self.client.conversations_list(
                    types="public_channel,private_channel,mpim,im"
                )
                channels = [ch['id'] for ch in channels_list['channels']]

            logger.info(f"Fetching messages from {len(channels)} channels")

            # Calculate oldest timestamp
            oldest = (datetime.now() - timedelta(days=days_back)).timestamp()

            all_messages = []

            for channel_id in channels:
                try:
                    # Get channel info
                    channel_info = await self.client.conversations_info(channel=channel_id)
                    channel_name = channel_info['channel'].get('name', channel_id)

                    # Fetch messages
                    result = await self.client.conversations_history(
                        channel=channel_id,
                        oldest=oldest,
                        limit=100
                    )

                    messages = result.get('messages', [])

                    for msg in messages:
                        # Get user info
                        user_name = await self._get_user_name(msg.get('user'))

                        message_data = {
                            'channel': channel_id,
                            'channel_name': channel_name,
                            'user': msg.get('user', 'unknown'),
                            'user_name': user_name,
                            'text': msg.get('text', ''),
                            'ts': msg.get('ts'),
                            'timestamp': datetime.fromtimestamp(float(msg.get('ts', 0))).isoformat(),
                            'thread_ts': msg.get('thread_ts'),
                            'reply_count': msg.get('reply_count', 0)
                        }

                        all_messages.append(message_data)

                        # Fetch thread replies if requested
                        if include_threads and msg.get('thread_ts') and msg.get('reply_count', 0) > 0:
                            thread_messages = await self._fetch_thread(
                                channel_id,
                                msg['thread_ts'],
                                channel_name
                            )
                            all_messages.extend(thread_messages)

                except Exception as e:
                    logger.error(f"Failed to fetch messages from channel {channel_id}: {e}")

            logger.info(f"Fetched {len(all_messages)} messages from Slack")
            return all_messages

        except Exception as e:
            logger.error(f"Failed to fetch Slack messages: {e}")
            raise

    async def _fetch_thread(
        self,
        channel_id: str,
        thread_ts: str,
        channel_name: str
    ) -> List[Dict[str, Any]]:
        """Fetch thread replies"""
        try:
            result = await self.client.conversations_replies(
                channel=channel_id,
                ts=thread_ts
            )

            messages = result.get('messages', [])
            thread_messages = []

            for msg in messages[1:]:  # Skip first message (parent)
                user_name = await self._get_user_name(msg.get('user'))

                thread_messages.append({
                    'channel': channel_id,
                    'channel_name': channel_name,
                    'user': msg.get('user', 'unknown'),
                    'user_name': user_name,
                    'text': msg.get('text', ''),
                    'ts': msg.get('ts'),
                    'timestamp': datetime.fromtimestamp(float(msg.get('ts', 0))).isoformat(),
                    'thread_ts': thread_ts,
                    'is_reply': True
                })

            return thread_messages

        except Exception as e:
            logger.error(f"Failed to fetch thread {thread_ts}: {e}")
            return []

    async def _get_user_name(self, user_id: Optional[str]) -> str:
        """Get user display name from user ID"""
        if not user_id:
            return 'Unknown'

        try:
            result = await self.client.users_info(user=user_id)
            user = result.get('user', {})
            return user.get('real_name') or user.get('name') or user_id
        except:
            return user_id
