"""Application settings, directory paths, and structured logging configuration."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
PREDICTIONS_DATA_DIR = DATA_DIR / "predictions"
MODELS_ARTIFACT_DIR = DATA_DIR / "models"
REPORTS_OUTPUT_DIR = DATA_DIR / "reports"

load_dotenv(BACKEND_DIR / ".env")


class Settings(BaseSettings):
    """Environment-driven settings for HengSeng AI backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "HengSeng AI Backend"
    environment: str = Field(default="development", alias="ENVIRONMENT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # API Keys (never hardcoded)
    apify_api_token: str = Field(default="", alias="APIFY_API_TOKEN")
    exa_api_key: str = Field(default="", alias="EXA_API_KEY")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")

    # Apify Actor IDs & JSON input templates (must be configured by user; never invented)
    apify_lihkg_actor_id: str = Field(default="", alias="APIFY_LIHKG_ACTOR_ID")
    apify_telegram_hk_actor_id: str = Field(default="", alias="APIFY_TELEGRAM_HK_ACTOR_ID")
    apify_telegram_kr_actor_id: str = Field(default="", alias="APIFY_TELEGRAM_KR_ACTOR_ID")
    apify_naver_actor_id: str = Field(default="", alias="APIFY_NAVER_ACTOR_ID")

    apify_lihkg_input_json: str = Field(default="{}", alias="APIFY_LIHKG_INPUT_JSON")
    apify_telegram_hk_input_json: str = Field(default="{}", alias="APIFY_TELEGRAM_HK_INPUT_JSON")
    apify_telegram_kr_input_json: str = Field(default="{}", alias="APIFY_TELEGRAM_KR_INPUT_JSON")
    apify_naver_input_json: str = Field(default="{}", alias="APIFY_NAVER_INPUT_JSON")

    # Models
    finbert_model_name: str = Field(default="ProsusAI/finbert", alias="FINBERT_MODEL_NAME")
    gemini_model_name: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL_NAME")

    # Database
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/hengseng_ai",
        alias="DATABASE_URL",
    )

    # CORS for React JS frontend
    cors_origins_raw: str = Field(
        default="http://localhost:3000,http://localhost:5173",
        alias="CORS_ORIGINS",
    )

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins_raw.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    for directory in (
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        PREDICTIONS_DATA_DIR,
        MODELS_ARTIFACT_DIR,
        REPORTS_OUTPUT_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
    return Settings()


def setup_logging(level: str | None = None) -> logging.Logger:
    """Configure root logging with consistent formatting."""
    settings = get_settings()
    log_level = (level or settings.log_level or "INFO").upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    return logging.getLogger("hengseng_ai")


def ensure_package_init() -> None:
    """Ensure required data directories exist."""
    for directory in (
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        PREDICTIONS_DATA_DIR,
        MODELS_ARTIFACT_DIR,
        REPORTS_OUTPUT_DIR,
    ):
        os.makedirs(directory, exist_ok=True)
