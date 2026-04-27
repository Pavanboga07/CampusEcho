"""
config.py — Centralized settings using pydantic-settings.
All values read from .env file automatically.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # App
    APP_SECRET_KEY: str = "dev-secret-key-change-in-production"
    APP_ENV: str = "development"

    # AI Provider — "gemini" or "ollama"
    AI_PROVIDER: str = "gemini"

    # Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # Ollama (local LLM — switch to this on powerful PC)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1"

    # Email
    GMAIL_USER: str = ""
    GMAIL_APP_PASSWORD: str = ""
    EMAIL_FROM_NAME: str = "Orchid College Notifications"

    # Telegram
    TELEGRAM_BOT_TOKEN: str = ""

    # College
    COLLEGE_NAME: str = "Nagesh Karagji Orchid College of Engineering"
    COLLEGE_SHORT_NAME: str = "NKOCOE"
    DEPARTMENT: str = "AIDS"


@lru_cache()
def get_settings() -> Settings:
    """Returns cached settings instance. Call this everywhere."""
    return Settings()
