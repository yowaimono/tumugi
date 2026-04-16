from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    db_path: str = ""
    cors_origin: str = "http://localhost:5173"
    storage_root: str = ""

    amap_key: str = ""

    mock_tif_path: str = ""
    mock_scan_interval_seconds: int = 60 * 60 * 12
    mock_scan_run_on_startup: bool = False
    mock_scan_issue_probability: float = 0.01
    mock_scan_detections_min: int = 1
    mock_scan_detections_max: int = 5

    mcp_servers_json: str = ""

    pdf_backend: str = "reportlab"
    pandoc_bin: str = ""
    pandoc_pdf_engine: str = ""
    pandoc_extra_args: str = ""

    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: str = ""

    jwt_secret: str = ""
    jwt_issuer: str = "tumugi"
    jwt_access_ttl_seconds: int = 60 * 60 * 24

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[1] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        env_prefix="TUMUGI_",
    )

    @property
    def base_dir(self) -> Path:
        return Path(__file__).resolve().parents[1]

    @property
    def resolved_db_path(self) -> str:
        if self.db_path:
            return self.db_path
        return str(self.base_dir / "tumugi.db")

    @property
    def database_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.resolved_db_path}"

    @property
    def resolved_storage_root(self) -> Path:
        if self.storage_root:
            return Path(self.storage_root)
        return self.base_dir / "storage"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
