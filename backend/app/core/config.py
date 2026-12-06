from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """SYNTERA Configuration Settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core Application
    APP_NAME: str = "SYNTERA"
    APP_TITLE: str = "SYNTERA — Multi-Agent Data Quality Intelligence Framework"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = Field(default="development", description="Runtime environment")
    LOG_LEVEL: str = Field(default="INFO", description="Logging level")
    DEBUG: bool = Field(default=True, description="Debug mode")

    # Database
    DATABASE_URL: str = Field(
        default="sqlite:///./syntera.db",
        description="SQLAlchemy database URL (SQLite default fallback, PostgreSQL in production)",
    )

    # LLM Settings
    LLM_PROVIDER: str = Field(default="openai", description="LLM provider: openai, anthropic, mock")
    LLM_API_KEY: str = Field(default="", description="API key for selected LLM provider")
    LLM_MODEL: str = Field(default="gpt-4o-mini", description="Model identifier")
    TEMPERATURE: float = Field(default=0.1, description="Sampling temperature for cognitive reasoning")

    # Storage Settings
    STORAGE_PATH: str = Field(default="./storage", description="Base path for file storage")

    # Workflow Guardrails
    MAX_REPAIR_ITERATIONS: int = Field(
        default=3,
        description="Maximum autonomous repair loops before escalating to human",
    )
    MAX_UPLOAD_SIZE_MB: int = Field(
        default=100,
        description="Maximum allowed upload size in megabytes",
    )

    # Centralized Quality Assessment Thresholds (Phase 2)
    MISSING_WARNING_THRESHOLD: float = Field(
        default=5.0,
        description="Column missing percentage warning threshold (%)",
    )
    MISSING_HIGH_THRESHOLD: float = Field(
        default=20.0,
        description="Column missing percentage high severity threshold (%)",
    )
    DUPLICATE_WARNING_THRESHOLD: float = Field(
        default=1.0,
        description="Dataset duplicate row percentage warning threshold (%)",
    )
    OUTLIER_WARNING_THRESHOLD: float = Field(
        default=3.0,
        description="Column outlier percentage warning threshold (%)",
    )
    HIGH_CARDINALITY_THRESHOLD: int = Field(
        default=50,
        description="Categorical unique values warning threshold",
    )
    SKEWNESS_THRESHOLD: float = Field(
        default=1.0,
        description="Absolute skewness warning threshold",
    )
    IDENTIFIER_UNIQUENESS_THRESHOLD: float = Field(
        default=0.95,
        description="Uniqueness ratio to flag potential identifier columns",
    )
    CORRELATION_THRESHOLD: float = Field(
        default=0.60,
        description="Absolute correlation coefficient to record strong relationships",
    )

    # Network / CORS
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:5173", "http://localhost:3000"],
        description="Allowed CORS origin domains",
    )
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    @property
    def storage_dir(self) -> Path:
        p = Path(self.STORAGE_PATH)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def datasets_dir(self) -> Path:
        p = self.storage_dir / "datasets"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def versions_dir(self) -> Path:
        p = self.storage_dir / "versions"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def reports_dir(self) -> Path:
        p = self.storage_dir / "reports"
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
