"""
Configuration management for Integration Service
"""

import os
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # Anthropic
    anthropic_api_key: str

    # OpenViking
    openviking_base_url: str = "http://localhost:1933"
    openviking_api_key: Optional[str] = None
    openviking_workspace: str = "./data/openviking"

    # MiroFish
    mirofish_base_url: str = "http://localhost:5001"

    # Gmail
    gmail_client_id: Optional[str] = None
    gmail_client_secret: Optional[str] = None
    gmail_credentials_file: str = "./credentials/gmail_credentials.json"
    gmail_token_file: str = "./credentials/gmail_token.json"

    # Slack
    slack_bot_token: Optional[str] = None
    slack_user_token: Optional[str] = None

    # Notion
    notion_api_key: Optional[str] = None

    # Google Calendar
    google_calendar_credentials_file: str = "./credentials/calendar_credentials.json"
    google_calendar_token_file: str = "./credentials/calendar_token.json"

    # Voice
    voice_upload_dir: str = "./uploads/voice"
    max_voice_file_size: int = 50 * 1024 * 1024  # 50MB

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()
