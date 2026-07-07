import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "AutoIntel Motors API"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./autointel_dev.db")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-change-in-production-8f3a92")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours
    CORS_ORIGINS: list[str] = ["*"]  # tightened via env in production


settings = Settings()
