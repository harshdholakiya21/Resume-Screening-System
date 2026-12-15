from functools import lru_cache
from typing import List
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(url: str) -> str:
    """
    Normalize DATABASE_URL for SQLAlchemy.

    - Supports local SQLite (sqlite:///...) as-is for zero-config development.
    - Normalizes Neon/PostgreSQL URLs:
      - Ensures driver prefix: postgresql+psycopg2://
      - Keeps sslmode=require (required by Neon)
      - Strips channel_binding=require (often incompatible with psycopg2)
    """
    trimmed = url.strip()
    if trimmed.startswith("sqlite"):
        return trimmed

    if trimmed.startswith("postgresql://"):
        trimmed = trimmed.replace("postgresql://", "postgresql+psycopg2://", 1)
    elif trimmed.startswith("postgres://"):
        trimmed = trimmed.replace("postgres://", "postgresql+psycopg2://", 1)

    parsed = urlparse(trimmed)
    query = parse_qs(parsed.query, keep_blank_values=True)
    host = (parsed.hostname or "").lower()

    # Neon requires SSL; other hosts (e.g. Render internal Postgres) work best with prefer by default
    if "sslmode" not in query:
        query["sslmode"] = ["require" if "neon.tech" in host else "prefer"]

    # channel_binding can break psycopg2 — pooler endpoint is preferred for serverless
    query.pop("channel_binding", None)

    flat_query = {k: v[0] if v else "" for k, v in query.items()}
    new_query = urlencode(flat_query)
    return urlunparse(parsed._replace(query=new_query))


# Backwards-compatible alias
normalize_neon_database_url = normalize_database_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Resume AI Screening"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cors_origin_regex: str = ""

    # Database — defaults to local SQLite for out-of-the-box dev; set Neon URL in .env for Postgres
    database_url: str = Field(
        default="sqlite:///./resume_ai.db",
        description="SQLAlchemy database URL (local SQLite or Neon PostgreSQL pooler)",
    )

    # Connection pool — tuned for Neon serverless + PgBouncer pooler
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_recycle: int = 300  # Recycle before Neon idle timeout closes connections
    db_pool_timeout: int = 30
    db_connect_timeout: int = 10
    db_auto_create_tables: bool = True  # Set false in production and use Alembic migrations

    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60

    openai_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"
    llm_model: str = "gpt-4o-mini"
    # OpenAI may only paraphrase PostgreSQL + dataset + matcher output (never free-form hiring advice)
    llm_grounded_only: bool = True
    # OpenAI assists resume extraction — structures verbatim resume text only (no invented facts)
    llm_extraction_enabled: bool = True
    skill_match_threshold: float = 0.75

    max_upload_size_mb: int = 10
    upload_dir: str = "./uploads"
    resume_upload_dir: str = "app/uploads/resumes"
    resume_text_preview_chars: int = 500

    # ETL — IT Companies hiring Excel ingestion
    etl_dataset_path: str = "app/datasets/IT Companies Hiring Sheet.xlsx"
    etl_batch_size: int = 500

    # MIND Tech Ontology
    mind_ontology_skills_path: str = "datasets/mind_ontology/__aggregated_skills.json"
    mind_ontology_concepts_path: str = "datasets/mind_ontology/__aggregated_concepts.json"
    ontology_infer_depth: int = 2
    ontology_auto_seed: bool = False  # seed master_skills on startup when table empty
    ontology_seed_batch_size: int = 1000

    # Recruiter-grade ontology quality gates (see app/quality/thresholds.py)
    ontology_direct_min_confidence: float = 0.72
    ontology_inferred_min_confidence: float = 0.78
    ontology_vocabulary_min_confidence: float = 0.72
    ontology_cross_domain_min_confidence: float = 0.92
    ontology_max_direct_skills: int = 40
    ontology_max_inferred_skills: int = 12
    ontology_max_total_skills: int = 48

    # Semantic matching (ontology-aware); legacy exact match if false
    use_semantic_matching: bool = True
    match_inferred_required_credit: float = 0.55
    match_inferred_score_dampen: float = 0.88

    # Structured resume benchmark dataset (54k CSVs)
    structured_resume_dataset_path: str = "datasets/resumes/structured"

    @field_validator("database_url", mode="before")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value:
            raise ValueError("DATABASE_URL must be set in .env")
        return normalize_database_url(value)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def sqlalchemy_database_url(self) -> str:
        """Alembic-compatible sync URL (same as database_url after normalization)."""
        return self.database_url

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
