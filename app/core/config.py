from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import List, Optional


class Settings(BaseSettings):
    GROQ_API_KEY: str
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    CHROMA_DB_PATH: str = "chroma_db"
    CHROMA_COLLECTION_NAME: str = "resume_collection"
    RETRIEVAL_TOP_K: int = 3
    RETRIEVAL_DISTANCE_THRESHOLD: float = 1.60
    MAX_CONVERSATION_TURNS: int = 5
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50
    DOCUMENTS_DIR: str = "data/documents"
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_DOCUMENT_EXTENSIONS: List[str] = [".pdf", ".docx", ".txt", ".md"]
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    APP_TITLE: str = "NexaMind"
    APP_DESCRIPTION: str = "NexaMind — Your Intelligent AI Knowledge Assistant"
    APP_VERSION: str = "1.0"

    # Database
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/nexamind"
    TESTING: bool = False

    # Security & Authentication
    SECRET_KEY: str = "nexamind-super-secret-key-for-local-dev-must-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    OTP_EXPIRE_MINUTES: int = 10
    EMAIL_VERIFY_EXPIRE_HOURS: int = 24
    MAX_OTP_ATTEMPTS: int = 5
    ENVIRONMENT: str = "development"

    # Providers
    EMAIL_PROVIDER: str = "development"
    SMS_PROVIDER: str = "development"
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: str = "no-reply@nexamind.ai"
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_PHONE_NUMBER: Optional[str] = None

    # Seed User (Legacy Data Owner)
    SEED_USER_EMAIL: str = "demo@nexamind.ai"
    SEED_USER_PASSWORD: str = "NexaMindDemo2026!"
    SEED_USER_NAME: str = "Demo User"
    SEED_DEMO_DATA: bool = True

    # Rate limiting (per client IP, per minute)
    RATE_LIMIT_AUTH_PER_MIN: int = 10
    RATE_LIMIT_CHAT_PER_MIN: int = 30

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v):
        """Hosts like Render/Heroku give 'postgres://' or 'postgresql://'; SQLAlchemy needs the psycopg driver."""
        if isinstance(v, str):
            if v.startswith("postgres://"):
                v = "postgresql+psycopg://" + v[len("postgres://"):]
            elif v.startswith("postgresql://"):
                v = "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    def validate_production(self) -> None:
        """Refuses to start in production with insecure defaults."""
        if not self.is_production:
            return
        problems = []
        if len(self.SECRET_KEY) < 32 or "local-dev" in self.SECRET_KEY or "change_this" in self.SECRET_KEY:
            problems.append("SECRET_KEY must be a unique random string of 32+ characters")
        if self.EMAIL_PROVIDER == "development":
            problems.append("EMAIL_PROVIDER must be 'smtp' in production")
        if self.SMS_PROVIDER == "development":
            problems.append("SMS_PROVIDER must be 'twilio' in production")
        if self.SEED_DEMO_DATA:
            problems.append("SEED_DEMO_DATA must be false in production (no demo user)")
        if self.DATABASE_URL.startswith("sqlite"):
            problems.append("DATABASE_URL must be PostgreSQL in production")
        if problems:
            raise ValueError("INSECURE PRODUCTION CONFIGURATION: " + "; ".join(problems))

    def validate_environment(self) -> None:
        """
        Validates required environment configuration at application startup.
        Fails safely if critical keys are missing or invalid placeholders.
        """
        if not self.GROQ_API_KEY or self.GROQ_API_KEY.strip() in [
            "",
            "your_groq_api_key_here",
            "YOUR_GROQ_API_KEY_HERE",
            "gsk_your_groq_api_key_here"
        ]:
            raise ValueError(
                "CRITICAL CONFIGURATION ERROR: GROQ_API_KEY environment variable is missing or unconfigured. "
                "Please set GROQ_API_KEY in your .env file."
            )
        if not self.TESTING:
            self.validate_production()

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_environment()
    return settings
