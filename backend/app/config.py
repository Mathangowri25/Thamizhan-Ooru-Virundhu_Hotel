import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    PROJECT_NAME: str = "Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து) — Smart Restaurant & Pre-Order System"
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'smart_restaurant.db').as_posix()}",
    )
    JWT_SECRET: str = os.getenv("JWT_SECRET", "dev-smart-restaurant-secret-key-2026")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    MAX_ADMINS: int = 2
    OPERATING_START_HOUR: int = 6   # 6:00 AM
    OPERATING_END_HOUR: int = 23    # 11:00 PM
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")


settings = Settings()
