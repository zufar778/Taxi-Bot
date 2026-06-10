import os
# pyrefly: ignore [missing-import]
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    BOT_TOKEN: str = "8664675957:AAEizLofaNNsH4M59a3aiBs9JEdyj7pk6_k"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/taxibot"
    REDIS_URL: str = "redis://localhost:6379/0"
    
    SECRET_KEY: str = "supersecretkeyforadminpanelauthtokengeneration"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"  # default plain password for admin login
    
    # Webhook vs Polling configuration
    USE_WEBHOOK: bool = False
    WEBHOOK_HOST: str = "https://example.com"
    WEBHOOK_PATH: str = "/bot"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
