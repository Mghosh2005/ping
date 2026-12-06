import os
from functools import lru_cache
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "PING"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    DATABASE_URL: str = "sqlite:///./ping_dev.db"
    REDIS_URL: str = ""
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    SECRET_KEY: str = "dev-ping-insecure-secret-key-change-in-production-64chars"
    TOKEN_ENCRYPTION_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    JWT_ALGORITHM: str = "HS256"

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""

    LLM_PROVIDER: str = "auto"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    EMBEDDING_PROVIDER: str = "auto"
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_DIMENSION: int = 384

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/integrations/google/callback"

    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_REDIRECT_URI: str = "http://localhost:8000/api/v1/integrations/microsoft/callback"

    UPLOAD_DIR: str = "./storage/resumes"
    MAX_RESUME_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB

    SENTRY_DSN: str = ""

    @field_validator("MAX_RESUME_SIZE_BYTES")
    @classmethod
    def validate_resume_size(cls, v: int) -> int:
        if v <= 0 or v > 20 * 1024 * 1024:
            raise ValueError("MAX_RESUME_SIZE_BYTES must be between 1 byte and 20MB")
        return v

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgres")

    @property
    def supabase_configured(self) -> bool:
        return bool(self.SUPABASE_URL and self.SUPABASE_ANON_KEY)

    @property
    def google_configured(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID and self.GOOGLE_CLIENT_SECRET)

    @property
    def microsoft_configured(self) -> bool:
        return bool(self.MICROSOFT_CLIENT_ID and self.MICROSOFT_CLIENT_SECRET)

    @property
    def celery_configured(self) -> bool:
        return bool(self.CELERY_BROKER_URL or self.REDIS_URL)

    def validate_startup(self) -> List[str]:
        warnings: List[str] = []
        if self.APP_ENV == "production":
            if "change-in-production" in self.SECRET_KEY or len(self.SECRET_KEY) < 32:
                raise RuntimeError("SECRET_KEY must be set to a strong >=32 char secret in production")
            if not self.TOKEN_ENCRYPTION_KEY:
                warnings.append("TOKEN_ENCRYPTION_KEY not explicitly set; deriving from SECRET_KEY")
        os.makedirs(self.UPLOAD_DIR, exist_ok=True)
        return warnings


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
