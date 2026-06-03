"""Application settings, loaded from environment variables via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration object.

    Values are read from the process environment (and a local ``.env`` file in
    development). Anything secret (database URL, encryption key, judge API key)
    must come from the environment — never hard-code it.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # --- Service metadata ---
    PROJECT_NAME: str = "EvalForge AI"
    SERVICE_NAME: str = "evalforge-api"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"  # development | staging | production
    LOG_LEVEL: str = "INFO"

    # --- Database ---
    # Async driver expected, e.g. postgresql+asyncpg://user:pass@host:5432/db
    DATABASE_URL: str = (
        "postgresql+asyncpg://evalforge:evalforge@localhost:5432/evalforge"
    )

    # --- Redis (Celery broker / result backend — used in later phases) ---
    REDIS_URL: str = "redis://localhost:6379/0"

    # --- Local object storage (datasets, reports). Replaceable with S3/Supabase. ---
    # Relative paths resolve against the process working directory.
    STORAGE_DIR: str = "storage"
    # Hard cap on dataset rows accepted in Phase 3.
    MAX_DATASET_ROWS: int = 5000

    # --- Eval engine (Phase 4) ---
    EVAL_BATCH_SIZE: int = 5
    EVAL_MAX_RETRIES: int = 2
    EVAL_PROVIDER_TIMEOUT_SECONDS: int = 60

    # --- Red-team module (Phase 7). Benign payloads only; severity gating. ---
    # high/critical attacks never run unless these are explicitly enabled AND the
    # launch request opts in (allow_high_severity / allow_critical_severity).
    REDTEAM_ENABLE_HIGH: bool = False
    REDTEAM_ENABLE_CRITICAL: bool = False
    REDTEAM_MAX_ATTACKS_PER_RUN: int = 50

    # --- Synthetic dataset generation (Phase 10) ---
    SYNTHETIC_MAX_ROWS: int = 200
    SYNTHETIC_DEFAULT_ROWS: int = 50
    SYNTHETIC_GENERATION_TIMEOUT_SECONDS: int = 60

    # --- Report retention (Phase 12). Celery-beat sweep of expired artifacts. ---
    # 0 disables the scheduled sweep (cleanup is still available via endpoint/CLI).
    REPORT_CLEANUP_INTERVAL_SECONDS: int = 3600

    # --- Auth (Phase 12). Local-dev fallback by default; JWT foundation. ---
    AUTH_MODE: str = "local"  # local | jwt
    REQUIRE_AUTH: bool = False  # in jwt mode, reject requests without a token
    SUPABASE_JWT_SECRET: str = ""  # HS256 secret; if empty, jwt is decoded unverified
    SUPABASE_PROJECT_URL: str = ""
    DEFAULT_ORG_SLUG: str = "local-dev"
    DEFAULT_ORG_NAME: str = "Local Dev"
    DEFAULT_USER_EMAIL: str = "local@evalforge.dev"

    # --- Rate limiting (Phase 12). In-memory by default; Redis-backed if available. ---
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT_PER_MINUTE: int = 120
    RATE_LIMIT_EXPENSIVE_PER_HOUR: int = 20
    # "memory" (per-process, default) or "redis" (shared across workers; uses
    # REDIS_URL). Redis is optional — if the client/connection is unavailable the
    # limiter logs a warning and falls back to in-memory.
    RATE_LIMIT_BACKEND: str = "memory"

    # --- Frontend base URL (for demo-readiness checks + share links). ---
    FRONTEND_URL: str = "http://localhost:3000"

    # --- CORS ---
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # --- Encryption (provider API keys at rest) ---
    ENCRYPTION_KEY: str = "change-me"

    # --- Provider endpoint SSRF guard ---
    # User-supplied custom/Ollama endpoint URLs are passed to litellm as api_base.
    # In production set ALLOW_PRIVATE=false to block requests that resolve to
    # private/loopback/link-local addresses (SSRF to internal services). Dev keeps
    # it true so a local Ollama (127.0.0.1:11434) still works. If an allowlist is
    # set, ONLY those hosts are permitted (most restrictive; overrides allow_private).
    PROVIDER_ENDPOINT_ALLOW_PRIVATE: bool = True
    PROVIDER_ENDPOINT_ALLOWLIST: list[str] = []

    # --- LLM-as-judge model (Phase 5). Separate from the evaluated provider. ---
    JUDGE_PROVIDER: str = "openai"  # openai | anthropic | gemini | ollama | custom
    JUDGE_MODEL: str = "gpt-4o-mini"
    JUDGE_API_KEY: str = ""
    JUDGE_ENDPOINT_URL: str = ""  # base URL for Ollama / custom judge endpoints
    JUDGE_TEMPERATURE: float = 0.0
    JUDGE_TIMEOUT_SECONDS: int = 60
    JUDGE_MAX_RETRIES: int = 2
    # Self-consistency: sample the judge N times and aggregate (median score +
    # variance) to damp single-call noise. 1 = original single-call behavior (no
    # extra cost). When >1, samples are drawn at a small nonzero temperature.
    JUDGE_SELF_CONSISTENCY_SAMPLES: int = 1
    JUDGE_SELF_CONSISTENCY_TEMPERATURE: float = 0.3

    @field_validator("BACKEND_CORS_ORIGINS", "PROVIDER_ENDPOINT_ALLOWLIST", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        """Allow a comma-separated string in the env var as well as a list."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (one per process)."""
    return Settings()


settings = get_settings()
