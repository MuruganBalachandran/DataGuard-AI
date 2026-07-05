"""
Application configuration.
All settings are loaded from environment variables (.env file) using pydantic-settings.
Keeping config centralized here avoids hardcoded secrets/paths scattered across the codebase.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # --- App ---
    APP_NAME: str = "DataGuard AI"
    ENV: str = "development"
    DEBUG: bool = True

    # --- Database ---
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/dataguard"

    # --- File storage ---
    UPLOAD_DIR: str = "datasets/uploads"
    MAX_UPLOAD_SIZE_MB: int = 50
    ALLOWED_EXTENSIONS: tuple = (".csv", ".xlsx", ".xls")

    # --- AI (Gemini) ---
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-flash"
    AI_ENABLED: bool = True

    # --- Validation thresholds ---
    OUTLIER_IQR_MULTIPLIER: float = 1.5
    DATA_FRESHNESS_DAYS: int = 365

    # --- Logging ---
    LOG_DIR: str = "logs"
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
