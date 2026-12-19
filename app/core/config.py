"""Application configuration settings.

Centralized configuration management using Pydantic settings.
Loads configuration from environment variables with secure defaults.
"""

import os
from typing import List, Optional

from pydantic import validator
from dotenv import load_dotenv, dotenv_values
# Production-safe precedence: real environment variables (Render) win over
# the local .env file. Never override live environment variables.
load_dotenv(override=False)
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Environment
    ENV: str = "development"
    DEBUG: bool = False
    PORT: int = 8080
    
    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./smartpyq.db"
    
    # Security
    JWT_SECRET: str = ""
    JWT_ACCESS_EXPIRE_SECONDS: int = 86400  # 24 hours
    JWT_REFRESH_EXPIRE_SECONDS: int = 2592000  # 30 days
    JWT_ALGORITHM: str = "HS256"
    
    # Password hashing
    PASSWORD_HASH_ALGORITHM: str = "argon2"
    
    # CORS and Security
    ALLOWED_HOSTS: str = "localhost,127.0.0.1"
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    
    # AI APIs
    GEMINI_API_KEY: Optional[str] = None
    # Pin a Gemini model explicitly; when unset the service picks the first
    # model this key can actually use (new keys reject 2.x/1.5 models).
    GEMINI_MODEL: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    # Free fallback provider (OpenRouter, OpenAI-compatible).
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "openrouter/free"
    
    # YouTube video learning. The Data API key adds duration and language and
    # allows official caption download for videos owned by the key's project.
    # It never grants caption access to arbitrary public videos.
    YOUTUBE_API_KEY: Optional[str] = None

    # Supabase
    SUPABASE_URL: Optional[str] = None
    SUPABASE_ANON_KEY: Optional[str] = None
    SUPABASE_PUBLISHABLE_KEY: Optional[str] = None  # New naming convention
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None
    SUPABASE_SECRET_KEY: Optional[str] = None        # New naming convention
    SUPABASE_JWKS_URL: Optional[str] = None
    SUPABASE_STORAGE_BUCKET: str = "question-papers"
    # Saved AI study reports live in their own private bucket.
    SUPABASE_REPORT_BUCKET: str = "study-reports"
    USE_SUPABASE_STORAGE: bool = False

    # Durable study report jobs (database-backed queue and worker)
    REPORT_JOBS_ENABLED: bool = True
    REPORT_JOB_POLL_SECONDS: float = 5.0
    # Time-limited download links for saved reports.
    REPORT_URL_TTL_SECONDS: int = 900
    
    # File Storage
    FIREBASE_BUCKET: Optional[str] = None
    FIREBASE_CREDENTIALS_PATH: Optional[str] = None
    AWS_S3_BUCKET: Optional[str] = None
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_REGION: str = "us-east-1"
    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_PATH: str = "./storage"
    LOCAL_STORAGE_URL: str = "http://localhost:8000/files"
    SIGNED_URL_TTL_SECONDS: int = 300  # 5 minutes
    MAX_FILE_SIZE: int = 52428800  # 50MB in bytes
    # Reject uploads whose file carries no readable text (blank photos,
    # signatures, scans of empty pages). Disable with UPLOAD_TEXT_CHECK=false.
    UPLOAD_TEXT_CHECK: bool = True
    # OCR (RapidOCR/ONNX) needs ~150-300MB resident on top of the app's
    # baseline, which OOM-kills a 512MB container (Render free tier) and
    # dies mid-request. Opt-in so low-RAM hosts skip it entirely.
    ENABLE_OCR: bool = False
    # Vision-model OCR: sends one page image to Gemini/OpenAI and gets the
    # transcription (math as LaTeX) back. No local model, so it runs on the
    # 512MB free instance where RapidOCR is OOM-killed. Enabled only when the
    # matching API key is configured; see app/services/vision_ocr.py.
    ENABLE_VISION_OCR: bool = True
    VISION_OCR_PROVIDER: str = "auto"  # auto | gemini | openai
    VISION_OCR_MODEL: Optional[str] = None  # overrides the provider default
    VISION_OCR_TIMEOUT_SECONDS: int = 45
    VISION_OCR_MAX_IMAGE_SIDE: int = 1600
    
    # Redis and Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    
    # Email (SMTP)
    SMTP_SERVER: str = "localhost"
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_USE_TLS: bool = True
    FROM_EMAIL: str = "noreply@smartpyq.com"
    FROM_NAME: str = "Smart PYQ"
    SUPPORT_EMAIL: str = "support@smartpyq.com"
    FRONTEND_URL: str = "http://localhost:5173"
    
    # Dev mode: log OTP to console instead of sending email
    DEV_EMAIL_LOG_OTP: bool = True
    
    # Demo account: seeded and enabled in development by default. In
    # production it must be turned on explicitly (ENABLE_DEMO_ACCOUNT=true).
    # None = auto (ON in development, OFF in production); see demo_account_enabled.
    ENABLE_DEMO_ACCOUNT: Optional[bool] = None
    
    # Monitoring
    SENTRY_DSN: Optional[str] = None
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_BURST: int = 100
    
    # File Upload
    MAX_FILE_SIZE_MB: int = 50
    ALLOWED_FILE_TYPES: str = "pdf,jpg,jpeg,png,webp"
    
    # Cache TTL (seconds)
    CACHE_TTL_SHORT: int = 300  # 5 minutes
    CACHE_TTL_MEDIUM: int = 1800  # 30 minutes
    CACHE_TTL_LONG: int = 3600  # 1 hour
    
    # Pagination
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    
    @validator("GEMINI_API_KEY", pre=True)
    def clean_gemini_key(cls, v):
        return _pick_api_key(v, "GEMINI_API_KEY")

    @validator("OPENAI_API_KEY", pre=True)
    def clean_openai_key(cls, v):
        return _pick_api_key(v, "OPENAI_API_KEY")

    @validator("OPENROUTER_API_KEY", pre=True)
    def clean_openrouter_key(cls, v):
        return _pick_api_key(v, "OPENROUTER_API_KEY")

    @validator("DEBUG", pre=True)
    def parse_debug(cls, v):
        """Parse DEBUG from string to boolean."""
        if isinstance(v, str):
            return v.lower() in ("true", "1", "yes", "on")
        return v
    
    @validator("ALLOWED_HOSTS", "CORS_ORIGINS", "ALLOWED_FILE_TYPES")
    def parse_comma_separated(cls, v):
        """Parse comma-separated strings."""
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v
    
    @validator("DATABASE_URL")
    def validate_database_url(cls, v):
        """Validate database URL format."""
        allowed_prefixes = ("postgresql://", "postgresql+asyncpg://", "sqlite://", "sqlite+aiosqlite://")
        if not v.startswith(allowed_prefixes):
            raise ValueError(f"DATABASE_URL must start with one of: {allowed_prefixes}")
        return v
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "allow"
        case_sensitive = True


def _pick_api_key(value, name: str):
    """Ignore placeholder API keys (for example a stale shell variable).

    A real environment variable wins over ``.env`` by design. When that
    variable is only a placeholder, fall back to the value in ``.env``. A
    placeholder with no real fallback becomes None, so provider availability
    is reported honestly instead of trying a dead credential on every call.
    """
    if not isinstance(value, str):
        return value
    cleaned = value.strip().strip('"').strip("'")
    placeholders = ("your", "change", "placeholder", "sk-your", "example")
    if len(cleaned) >= 20 and not any(cleaned.lower().startswith(p) for p in placeholders):
        return cleaned
    try:
        file_value = (dotenv_values(".env").get(name) or "").strip().strip('"').strip("'")
    except Exception:
        file_value = ""
    if (
        file_value
        and len(file_value) >= 20
        and not any(file_value.lower().startswith(p) for p in placeholders)
    ):
        return file_value
    return None


# Global settings instance
settings = Settings()


def demo_account_enabled() -> bool:
    """Whether the demo account may be seeded and used.
    
    Defaults: ON in development, OFF in production. Override in production
    with ENABLE_DEMO_ACCOUNT=true.
    """
    if settings.ENABLE_DEMO_ACCOUNT is None:
        return settings.ENV != "production"
    return bool(settings.ENABLE_DEMO_ACCOUNT)


def validate_production_settings():
    """Validate critical settings at startup for production environments."""
    import sys
    
    if settings.ENV == "production":
        errors = []
        
        # JWT_SECRET must not be empty or placeholder
        placeholder_secrets = {
            "", "your-super-secret-jwt-key-change-in-production",
            "your_super_secret_jwt_key_change_in_production_min_32_chars",
            "CHANGE_ME", "secret", "changeme",
        }
        if settings.JWT_SECRET in placeholder_secrets or len(settings.JWT_SECRET) < 32:
            errors.append("JWT_SECRET is missing, empty, or a placeholder. Set a strong secret in production.")
        
        # DATABASE_URL should not be SQLite in production
        if "sqlite" in settings.DATABASE_URL:
            errors.append("DATABASE_URL uses SQLite. Use PostgreSQL for production.")
        
        # CORS must not include localhost in production. A warning, not an
        # error: localhost entries are harmless (browsers on other machines
        # can't use them) and a hard exit here previously bricked deploys
        # when the frontend origin alone was missing.
        all_origin_sources = (
            settings.ALLOWED_ORIGINS if isinstance(settings.ALLOWED_ORIGINS, list) else [settings.ALLOWED_ORIGINS]
        ) + (
            settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else [settings.CORS_ORIGINS]
        )
        if not any('vercel.app' in str(o) or 'http' in str(o) and 'localhost' not in str(o) for o in all_origin_sources):
            errors.append("No production frontend origin found in ALLOWED_ORIGINS/CORS_ORIGINS/FRONTEND_URL.")
        
        # SUPABASE_SECRET_KEY should not be exposed to frontend
        if settings.SUPABASE_SERVICE_ROLE_KEY and len(settings.SUPABASE_SERVICE_ROLE_KEY) < 10:
            errors.append("SUPABASE_SERVICE_ROLE_KEY appears invalid.")
        
        if errors:
            for err in errors:
                print(f"PRODUCTION CONFIG ERROR: {err}", file=sys.stderr)
            print("Fix the above errors before starting in production.", file=sys.stderr)
            sys.exit(1)


# Derived settings
class DerivedSettings:
    """Settings derived from base settings."""
    
    @property
    def is_development(self) -> bool:
        return settings.ENV == "development"
    
    @property
    def is_production(self) -> bool:
        return settings.ENV == "production"
    
    @property
    def database_url_async(self) -> str:
        """Get async database URL for SQLAlchemy."""
        return settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")
    
    @property
    def allowed_file_extensions(self) -> List[str]:
        """Get list of allowed file extensions."""
        return [f".{ext}" for ext in settings.ALLOWED_FILE_TYPES]
    
    @property
    def max_file_size_bytes(self) -> int:
        """Get maximum file size in bytes."""
        return settings.MAX_FILE_SIZE_MB * 1024 * 1024


derived_settings = DerivedSettings()