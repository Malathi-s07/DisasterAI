from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "DisasterAI"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8080

    # AI & Hardware
    DEVICE: str = "auto"
    YOLO_MODEL_NAME: str = "yolo26n.pt"
    FLOOD_SEG_MODEL_NAME: str = "yolo26n-seg.pt"
    ALLOW_MODEL_DOWNLOAD: bool = True
    CONFIDENCE_THRESHOLD: float = 0.25

    # Upload & storage limits
    MAX_IMAGE_BYTES: int = 15_728_640
    MAX_VIDEO_BYTES: int = 52_428_800
    MAX_META_BYTES: int = 5_242_880
    DATA_DIR: str = "/tmp/disasterai_data"

    # Optional external LLM settings
    LLM_ENABLED: bool = False
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = ""

    @property
    def data_path(self) -> Path:
        p = Path(self.DATA_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
