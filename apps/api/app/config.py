from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Reads the monorepo root .env first, then a local apps/api/.env override if present.
    model_config = SettingsConfigDict(
        env_file=("../../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "meridian-hr"
    environment: str = "development"
    debug: bool = False

    # Runtime connection — a NON-superuser role so Postgres RLS actually applies
    # (superusers bypass RLS even under FORCE). See ADR-0002.
    database_url: str = "postgresql+asyncpg://app_rt:app_rt@localhost:5432/app"
    # Owner/superuser connection for Alembic DDL. Empty ⇒ falls back to database_url.
    database_migrate_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    # The non-superuser runtime role migrations create + grant. Prod overrides both.
    db_runtime_role: str = "app_rt"
    db_runtime_password: str = "app_rt"  # noqa: S105 — dev default, overridden in prod
    redis_url: str = "redis://localhost:6379/0"

    # Dev default (≥32 bytes for HS256) — MUST be overridden in prod via env
    jwt_secret: str = "dev-only-secret-change-me-32-bytes-min!"  # noqa: S105
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_seconds: int = 604800
    cookie_secure: bool = False
    refresh_cookie_name: str = "refresh_token"
    refresh_cookie_path: str = "/api/v1/auth"
    # Self-service register is a dev convenience — turn OFF in production (tenants
    # provision users). Gates POST /auth/register.
    registration_enabled: bool = True

    # Both spellings of the dev web origin — the browser treats localhost and
    # 127.0.0.1 as DIFFERENT origins, and a mismatch fails login with a CORS 400.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    trust_proxy: bool = False
    rate_limit_enabled: bool = True
    global_rate_limit: str = "300/minute"

    sentry_dsn: str = ""
    log_level: str = "INFO"

    # ── Object storage (S3 API — MinIO in dev/on-prem) ──
    storage_backend: str = "s3"
    s3_endpoint_url: str = "http://localhost:9000"
    # Host the browser/phone can reach — presigned URLs are signed against this
    s3_public_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "meridian-hr"
    s3_access_key_id: str = "minioadmin"
    s3_secret_access_key: str = "minioadmin"  # noqa: S105 — dev default, overridden in prod
    s3_region: str = "us-east-1"
    s3_presign_ttl_seconds: int = 900
    max_upload_mb: int = 25

    # ── AI knowledge base (agentic RAG) ──
    # Off by default: fresh clones and `task check` need no API keys.
    ai_enabled: bool = False
    # While true, inference runs on external free-tier APIs — only sanitized/public
    # content should enter the AI corpus. Point the LLM base URLs at a local model
    # (e.g. Ollama) and flip this off for a zero-egress on-prem deployment.
    ai_external_mode: bool = True
    ai_index_interval_minutes: int = 10

    # ── LLM + embeddings (OpenAI-compatible; swap base URLs for on-prem/Ollama) ──
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "ai_corpus"
    # Query-time chat fallback chain: primary key → fallback key → embedding provider.
    # Providers below default to Groq + Gemini free tiers; override the base URLs to
    # point at any OpenAI-compatible endpoint (local Ollama, vLLM, Azure, …).
    groq_api_key: str = ""
    groq_api_key_2: str = ""
    gemini_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_chat_model: str = "llama-3.3-70b-versatile"
    gemini_openai_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    gemini_chat_model: str = "gemini-2.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    # Collection vector size (MRL truncation) — changing it requires POST /ai/reindex
    embedding_dimensions: int = 768
    # Free-tier embeddings are bound by tokens-per-minute, not requests: a big batch
    # 429s no matter how it's retried. ~24 chunks × ~1500 chars stays under the TPM
    # cap; 30s between batches keeps the sustained rate legal. A 200-page PDF
    # (≈390 chunks) indexes in ~8 min — fine for the beat.
    embedding_batch_size: int = 24
    embedding_batch_delay_seconds: float = 30.0
    llm_timeout_seconds: float = 60.0
    llm_max_tokens: int = 1024
    rag_chunk_max_chars: int = 1500
    rag_retrieval_top_k: int = 12
    rag_rerank_top_n: int = 5
    # Cosine-similarity floor: hits below this are noise (an unrelated document
    # retrieved only because top-k always returns k) and are dropped before the
    # LLM sees them. Relevant hits ≈ 0.5–0.75; junk ≈ 0.2–0.4.
    rag_min_score: float = 0.42
    # Kill switch — reranker is English-trained; disable if non-Latin queries degrade
    rag_rerank_enabled: bool = True
    # Devanagari-script queries answer via the embedding-model provider first —
    # the default chat model drifts scripts otherwise.
    rag_devanagari_prefer_gemini: bool = True
    # Devanagari queries skip the (English-trained) reranker — measured to hurt
    # ordering. Set false after switching to a multilingual FLASHRANK_MODEL.
    rag_rerank_skip_devanagari: bool = True
    flashrank_model: str = "ms-marco-TinyBERT-L-2-v2"
    # Relative to apps/api; pre-seed this dir for offline/air-gapped installs
    flashrank_cache_dir: str = "./var/flashrank"

    # ── Text-to-SQL over registered data sources ──
    # Kill switch independent of ai_enabled.
    ai_sql_enabled: bool = True
    ai_sql_row_limit: int = 50
    ai_sql_statement_timeout_ms: int = 5000

    # ── External data sources ──
    # Encrypts stored data-source passwords (Fernet). Dev default is stretched
    # from this passphrase; production MUST set a generated Fernet key.
    datasource_encryption_key: str = "dev-only-datasource-key-change-me"  # noqa: S105
    datasource_connect_timeout_seconds: int = 5

    # ── Directory auth — stub for dev/CI, ldap in production ──
    auth_backend: str = "stub"
    # "username:password" entries, comma-separated (stub backend only)
    auth_stub_users: str = "dev.user:DevPassw0rd!"
    ldap_server_url: str = ""
    ldap_use_ssl: bool = True
    # Direct-bind template for username logins, e.g. "EXAMPLE\\{username}"
    ldap_user_dn_template: str = ""
    ldap_bind_dn: str = ""
    ldap_bind_password: str = ""
    ldap_search_base: str = ""
    ldap_timeout_seconds: int = 5

    email_backend: str = "console"
    email_from: str = "noreply@example.com"
    # Base URL the reset link points at (the web app)
    web_base_url: str = "http://localhost:5173"

    password_reset_max_age_seconds: int = 3600

    # ── Document expiry engine ──
    # Reminder ladder (days before expiry). The scanner also emits an "expired"
    # step (rule_step 0). Dispatches are idempotent per (document, step, channel).
    expiry_reminder_days: str = "90,60,30,15,7,1"
    # Beat cadence for scan_expiries, in minutes (daily = 1440).
    expiry_scan_interval_minutes: int = 1440

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def expiry_reminder_ladder(self) -> list[int]:
        return sorted(
            {int(d.strip()) for d in self.expiry_reminder_days.split(",") if d.strip()},
            reverse=True,
        )

    @property
    def effective_migrate_url(self) -> str:
        """Owner URL for Alembic; falls back to the runtime URL when unset."""
        return self.database_migrate_url or self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
