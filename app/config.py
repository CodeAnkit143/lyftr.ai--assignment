import os
from typing import Optional


class Settings:
    def __init__(self):
        self.DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:////data/app.db")
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
        self.WEBHOOK_SECRET: str = os.getenv("WEBHOOK_SECRET", "")

        # Validate required settings
        if not self.WEBHOOK_SECRET:
            raise ValueError("WEBHOOK_SECRET environment variable must be set")


settings = Settings()