from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
APP_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    database_path: Path = DATA_DIR / "maryward.db"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/oauth/google/callback"
    google_token_path: Path = DATA_DIR / "google_token.json"
    gmail_address: str = ""
    gmail_app_password: str = ""
    notify_email: str = ""
    notify_name: str = "Inspectoría Mary Ward"
    tz: str = "America/Santiago"
    daily_email_hour: int = 7
    daily_email_minute: int = 0
    colegio: str = "Colegio Bicentenario Mary Ward"


settings = Settings()
DATA_DIR.mkdir(parents=True, exist_ok=True)
