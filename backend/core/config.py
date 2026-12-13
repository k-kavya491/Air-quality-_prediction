import os
from dotenv import load_dotenv
load_dotenv()
class Settings:
    INFLUX_URL = os.getenv("INFLUX_URL", "http://localhost:8086")
    INFLUX_TOKEN = os.getenv("INFLUX_TOKEN")
    INFLUX_ORG = os.getenv("INFLUX_ORG", "airsense")
    INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "aqi_readings")
    POSTGRES_URL = os.getenv("POSTGRES_URL")
    WAQI_TOKEN = os.getenv("WAQI_TOKEN")
    OWM_KEY = os.getenv("OWM_KEY")
    OPENAQ_KEY = os.getenv("OPENAQ_KEY")
    TOMTOM_API_KEY = os.getenv("TOMTOM_API_KEY")
    GOOGLE_MAPS_KEY = os.getenv("GOOGLE_MAPS_KEY")
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    ALERT_FROM_EMAIL = os.getenv("ALERT_FROM_EMAIL", "noreply@airsense.app")
    FRONTEND_ORIGINS = os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174,"
        "http://localhost:5175,http://127.0.0.1:5175"
    ).split(",")
settings = Settings()
