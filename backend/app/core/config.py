from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Per-bank tunables. Override with SAFESTEP_* env vars."""

    model_config = SettingsConfigDict(env_prefix="SAFESTEP_", env_file=".env")

    database_url: str = "postgresql+asyncpg://safestep:safestep@localhost:5433/safestep"
    test_database_url: str = "postgresql+asyncpg://safestep:safestep@localhost:5433/safestep_test"
    cors_origins: list[str] = ["http://localhost:5173"]
    firebase_project_id: str | None = None
    firebase_service_account_json: SecretStr | None = None
    local_demo_auth: bool = False
    qr_secret: SecretStr | None = None
    qr_hold_seconds: int = Field(60, ge=5, le=3600)
    expire_poll_seconds: float = Field(5.0, ge=0.1, le=300.0)
    sse_heartbeat_seconds: float = Field(15.0, ge=0.5, le=120.0)

    risk_threshold: int = Field(50, ge=1, le=100)
    hold_minutes: int = Field(30, ge=30, le=120)
    unusual_amount_multiplier: float = 3.0
    large_p2p_amount: float = 500_000  # KZT
    failed_otp_min: int = 2
    max_step_up_attempts: int = 3

    @field_validator("database_url", "test_database_url", mode="before")
    @classmethod
    def async_postgres_url(cls, value: str) -> str:
        # Railway's PostgreSQL reference is a regular URI; our engine uses asyncpg.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+asyncpg://" + value[len(prefix):]
        return value
