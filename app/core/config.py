from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    SECRET_KEY: str = "dev-secret-key-change-in-production-32ch"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days

    DATABASE_URL: str = "sqlite:///./hotvoice.db"

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""

    EXPO_PUSH_URL: str = "https://exp.host/--/api/v2/push/send"

    VOICE_SIMILARITY_THRESHOLD: float = 0.82
    SCAM_MIN_REPORTS: int = 2

    UPLOAD_DIR: str = "./uploads"
    MAX_PHOTO_SIZE_MB: int = 5
    MAX_AUDIO_SIZE_MB: int = 10

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
Path(settings.UPLOAD_DIR + "/photos").mkdir(parents=True, exist_ok=True)
Path(settings.UPLOAD_DIR + "/audio").mkdir(parents=True, exist_ok=True)
