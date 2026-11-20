"""Application settings, loaded from environment variables (and a local .env file).

Every secret comes from the environment. Nothing sensitive has a real default, and
production refuses to start with the development JWT secret.
"""

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-insecure-secret-change-me-0123456789"


class Settings(BaseSettings):
    # env_ignore_empty: `GOOGLE_CLIENT_ID=` (empty) means "use the default", not "".
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True
    )

    # --- App ---
    environment: Literal["development", "test", "production"] = "development"
    app_name: str = "DocChat API"
    log_level: str = "INFO"
    # Origins allowed to call the API directly with cookies (comma-separated in env).
    # Not needed when the frontend proxies /api to the backend (the default setup).
    # NoDecode: read the raw string (pydantic-settings would otherwise demand JSON).
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    # Where users land after Google sign-in.
    frontend_url: str = "http://localhost:3000"

    # --- Background jobs ---
    # "celery": separate worker via Redis (default). "inline": run jobs inside the API
    # process: no worker, no Redis. Use "inline" on free hosting with a single service.
    background_mode: Literal["celery", "inline"] = "celery"

    # --- Database / queue ---
    # psycopg 3 works for both the async API engine and the sync Celery worker engine.
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/docchat"
    redis_url: str = "redis://localhost:6379/0"

    # --- File storage (S3-compatible: MinIO locally, S3 or R2 in production) ---
    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_access_key_id: str = "minioadmin"
    s3_secret_access_key: str = "minioadmin"
    s3_bucket: str = "docchat"
    s3_region: str = "us-east-1"

    # --- Auth ---
    jwt_secret: str = DEV_JWT_SECRET
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    # Local/same-site: "lax" + secure=False. Frontend and API on different sites: "none" + True.
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None
    # Must exactly match an "Authorized redirect URI" in the Google Cloud console.
    google_redirect_uri: str = "http://localhost:3000/api/auth/google/callback"

    # --- Rate limits (requests per minute) ---
    auth_rate_limit_per_minute: int = 10
    ask_rate_limit_per_minute: int = 10

    # --- Usage limits (per user, per UTC day) ---
    daily_question_limit: int = 50
    daily_upload_limit: int = 20
    demo_daily_question_limit: int = 20
    demo_daily_upload_limit: int = 3
    max_upload_mb: int = 20

    # --- Demo mode ---
    # Each "Try demo" click gets a private copy of the sample collection; copies older
    # than this are deleted.
    demo_ttl_hours: int = 24
    seed_demo_on_bootstrap: bool = True

    # --- AI: answer generation ---
    # "fake" returns a canned answer without any API call (tests / offline dev).
    llm_provider: Literal["anthropic", "openai", "fake"] = "anthropic"
    anthropic_model: str = "claude-sonnet-5-5"
    openai_model: str = "gpt-5-mini"
    # Any OpenAI-compatible server: Groq, Google Gemini, OpenRouter, a local Ollama...
    # e.g. https://api.groq.com/openai/v1  (empty = OpenAI itself)
    openai_base_url: str | None = None
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    llm_max_tokens: int = 1024
    # How many previous question/answer pairs the model sees for follow-up questions.
    chat_history_turns: int = 3

    # --- AI: embeddings, chunking and retrieval (run locally, no API key) ---
    # "fake" = deterministic hashing embedder for tests; no model download.
    embedding_provider: Literal["local", "fake"] = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"
    model_cache_dir: str | None = None
    # CPU threads per model; 1 keeps memory and CPU low on small (free) instances.
    model_threads: int | None = None
    # Passages embedded at once. Memory grows fast with this (each passage is up to 512
    # tokens): 16 is fine with 1 GB+, use 4 on 512 MB instances (Render free).
    embed_batch_size: int = 16
    # Turn off the re-ranker to save ~100 MB of RAM (results are then ordered by fusion only).
    reranker_enabled: bool = True
    # bge-small reads at most 512 tokens per chunk, so chunks stay safely under that.
    chunk_size_tokens: int = 450
    chunk_overlap_tokens: int = 60
    retrieval_candidates: int = 20  # from each of vector + keyword search
    retrieval_top_k: int = 6  # chunks sent to the LLM after re-ranking
    # Cross-encoder scores below this mean "not about the question at all".
    rerank_min_score: float = -6.0

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Accept "a,b" (comma-separated) or '["a", "b"]' (JSON)."""
        if isinstance(value, str):
            if value.strip().startswith("["):
                return json.loads(value)
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("database_url", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: object) -> object:
        """Accept the plain URLs hosts hand out (postgres://, postgresql://)."""
        if isinstance(value, str):
            for prefix in ("postgres://", "postgresql://"):
                if value.startswith(prefix):
                    return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        if self.environment == "production":
            if self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < 32:
                raise ValueError("Set JWT_SECRET to a random value of 32+ characters.")
            if self.cookie_samesite == "none" and not self.cookie_secure:
                raise ValueError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true.")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
