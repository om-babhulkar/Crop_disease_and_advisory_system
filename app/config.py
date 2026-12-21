import os
import secrets
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _db_uri():
    if os.getenv("DATABASE_URL"):
        return os.getenv("DATABASE_URL")
    user = quote_plus(os.getenv("MYSQL_USER", "farm_user"))
    pwd = quote_plus(os.getenv("MYSQL_PASSWORD", ""))
    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    name = os.getenv("MYSQL_DATABASE", "plant_advisory")
    return f"mysql+pymysql://{user}:{pwd}@{host}:{port}/{name}?charset=utf8mb4"


class Config:
    BASE_DIR = BASE_DIR
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)  # set SECRET_KEY in .env!
    SQLALCHEMY_DATABASE_URI = _db_uri()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "uploads"))
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "8")) * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"
    AUTO_CREATE_DB = True
    # LLM / RAG
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
    LLM_MODEL = os.getenv("LLM_MODEL", "gemma3:4b")
    LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "900"))
    KNOWLEDGE_BASE_DIR = os.getenv("KNOWLEDGE_BASE_DIR", str(BASE_DIR / "knowledge_base"))
    # Mail (optional)
    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "noreply@example.com")
    RESET_TOKEN_MAX_AGE = 3600
    # Weather alerts (Open-Meteo needs no API key)
    WEATHER_ALERTS_ENABLED = os.getenv("WEATHER_ALERTS_ENABLED", "1") == "1"
    ALERT_CHECK_HOURS = float(os.getenv("ALERT_CHECK_HOURS", "3"))
    ALERT_RAIN_MODERATE_MM = float(os.getenv("ALERT_RAIN_MODERATE_MM", "15.6"))
    ALERT_RAIN_HEAVY_MM = float(os.getenv("ALERT_RAIN_HEAVY_MM", "64.5"))
    ALERT_RAIN_VERY_HEAVY_MM = float(os.getenv("ALERT_RAIN_VERY_HEAVY_MM", "115.6"))
    ALERT_WIND_KMH = float(os.getenv("ALERT_WIND_KMH", "40"))
    ALERT_HEAT_C = float(os.getenv("ALERT_HEAT_C", "40"))
    NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh")
    TWILIO_SID = os.getenv("TWILIO_SID", "")
    TWILIO_TOKEN = os.getenv("TWILIO_TOKEN", "")
    TWILIO_FROM = os.getenv("TWILIO_FROM", "")
