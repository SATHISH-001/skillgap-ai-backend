from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

    APP_NAME: str = "SkillGap AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite:///./skillgap.db"
    AUTO_SEED: bool = True
    AUTO_CREATE_TABLES: bool = True

    JWT_SECRET_KEY: str = INSECURE_DEFAULT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 3650  # stay signed in until logout
    OTP_EXPIRE_MINUTES: int = 10

    # Email (leave SMTP_HOST empty in development: codes are printed in the backend log)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    RESET_TOKEN_EXPIRE_MINUTES: int = 30

    MAX_UPLOAD_SIZE_MB: int = 5
    STORAGE_DIR: str = "storage"

    # Google OAuth
    GOOGLE_CLIENT_IDS: str = ""

    # GitHub OAuth
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    # The backend's own callback, registered in the GitHub OAuth app: https://<host>/api/v1/auth/github/callback
    GITHUB_REDIRECT_URI: str = ""
    # Exact app addresses the backend may redirect to after GitHub sign-in (comma separated)
    OAUTH_RETURN_URIS: str = "http://localhost:8081/oauth/github,skillgap://oauth/github"

    # Aptitude test site (single sign-on through Firebase)
    APTITUDE_URL: str = ""  # e.g. https://testskill.web.app
    FIREBASE_SERVICE_ACCOUNT_FILE: str = ""  # path to the service account JSON; keep it out of git

    # AI Configuration
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = ""
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    USE_SEMANTIC_MATCHING: bool = False

    REQUIRE_VERIFIED_RESOURCES: bool = False
    REQUIRE_REVIEWED_QUESTIONS: bool = False
    RATE_LIMIT_ENABLED: bool = True
    CORS_ORIGINS: str = "http://localhost:8081,http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()