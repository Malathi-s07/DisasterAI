"""Centralized configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration with safe defaults and no hardcoded secrets."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "production", "test"] = "development"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = Field(default=8080, ge=1, le=65535)

    device: str = "auto"
    yolo_model_name: str = "yolo26n.pt"
    flood_seg_model_name: str = "yolo26n-seg.pt"
    allow_model_download: bool = True
    confidence_threshold: float = Field(default=0.25, ge=0.05, le=0.95)

    max_image_bytes: int = Field(default=15 * 1024 * 1024, gt=0)
    max_video_bytes: int = Field(default=50 * 1024 * 1024, gt=0)
    max_meta_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    data_dir: str = "/tmp/disasterai_data"

    llm_enabled: bool = False
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""

    @property
    def data_path(self) -> Path:
        """Return resolved path for temporary runtime data."""
        return Path(self.data_dir).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
