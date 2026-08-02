from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://studybuddy:studybuddy@localhost:5432/studybuddy"

    openai_api_key: str = ""
    chat_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"

    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 60 * 24 * 7

    daily_token_quota: int = 200_000
    # Ceiling across every user combined. The per-user quota limits one
    # student; this limits the bill.
    global_daily_token_quota: int = 1_000_000
    # When set, signup requires this code. Leave empty to allow open signup.
    invite_code: str = ""
    signups_per_hour_per_ip: int = 5
    max_upload_mb: int = 25
    chunk_size: int = 1000
    chunk_overlap: int = 150
    retrieval_k: int = 6

    cors_origins: str = "http://localhost:3000"

    environment: str = "development"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"production", "prod"}

    def validate_for_production(self) -> None:
        """Refuse to start a production deployment with unsafe defaults."""
        if not self.is_production:
            return

        problems = []
        if self.jwt_secret == "change-me-in-production" or len(self.jwt_secret) < 32:
            problems.append(
                "JWT_SECRET must be set to at least 32 characters "
                "(generate one with: openssl rand -hex 32)"
            )
        if not self.openai_api_key:
            problems.append("OPENAI_API_KEY must be set")
        if any(origin == "*" for origin in self.cors_origin_list):
            problems.append("CORS_ORIGINS must name explicit origins, not '*'")

        if problems:
            raise RuntimeError("Unsafe production configuration:\n- " + "\n- ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
