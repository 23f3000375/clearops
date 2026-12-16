"""Strict pydantic-settings configuration for ClearOps Phase 7 Unified Production Deployment."""

from __future__ import annotations

from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "ClearOps Unified Enterprise AI Platform"
    version: str = "7.0.0"
    environment: str = Field(default="production", validation_alias="ENVIRONMENT")
    database_url: str = Field(default="sqlite:///./clearops_unified.db", validation_alias="DATABASE_URL")
    jwt_secret: str = Field(
        default="clearops-phase7-unified-prod-secret-rotate-in-cloud-2026",
        validation_alias="JWT_SECRET",
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=720, validation_alias="JWT_EXPIRE_MINUTES")
    gemini_api_key: str = Field(default="", validation_alias="GEMINI_API_KEY")
    gemini_api_key_backup: str = Field(default="", validation_alias="GEMINI_API_KEY_BACKUP")
    gemini_model: str = Field(default="gemini-flash-latest", validation_alias="GEMINI_MODEL")
    openrouter_api_key: str = Field(default="", validation_alias="OPENROUTER_API_KEY")
    openrouter_api_key_backup: str = Field(default="", validation_alias="OPENROUTER_API_KEY_BACKUP")
    openrouter_model: str = Field(default="openai/gpt-oss-20b", validation_alias="OPENROUTER_MODEL")
    demo_mode: bool = Field(default=True, validation_alias="DEMO_MODE")
    allowed_origins: str = Field(default="*", validation_alias="ALLOWED_ORIGINS")
    rate_limit_rpm: int = Field(default=60, ge=5, le=10000, validation_alias="RATE_LIMIT_RPM")
    auto_approve_ceiling_inr: float = Field(default=25000.0, validation_alias="AUTO_APPROVE_CEILING_INR")
    llm_timeout_seconds: float = Field(default=20.0, validation_alias="LLM_TIMEOUT_SECONDS")

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_postgres_scheme(cls, val: str) -> str:
        raw = str(val or "").strip()
        if not raw:
            return "sqlite:///./clearops_unified.db"
        if raw.startswith("postgres://"):
            return "postgresql://" + raw[len("postgres://") :]
        return raw

    @property
    def cors_origin_list(self) -> List[str]:
        raw = (self.allowed_origins or "*").strip()
        if not raw or raw == "*":
            return ["*"]
        return [item.strip() for item in raw.split(",") if item.strip()]


settings = Settings()
