"""
Configuration for the AI Communication Improvement Platform Flask backend.
Uses environment variables; see .env.example for required keys.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from backend directory
_env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(_env_path)


class Config:
    """Base configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production")
    ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = os.environ.get("FLASK_DEBUG", "1").lower() in ("1", "true", "yes")

    # MySQL
    MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
    MYSQL_USER = os.environ.get("MYSQL_USER", "speakstride")
    MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "speakstride")

    # For SQLAlchemy (optional): mysql+pymysql://user:pass@host:port/dbname
    @property
    def SQLALCHEMY_DATABASE_URI(self):
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )

    # Raw MySQL connection string for running SQL files (no SQLAlchemy)
    @property
    def MYSQL_URI(self):
        return (
            f"mysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )

    # JWT
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = int(os.environ.get("JWT_ACCESS_TOKEN_EXPIRES", 3600))
    JWT_REFRESH_TOKEN_EXPIRES = int(os.environ.get("JWT_REFRESH_TOKEN_EXPIRES", 604800))

    # Public URL of the web app (password reset / verify links in emails)
    FRONTEND_BASE_URL = os.environ.get("FRONTEND_BASE_URL", "http://localhost:5173").rstrip("/")

    PASSWORD_RESET_TOKEN_MINUTES = int(os.environ.get("PASSWORD_RESET_TOKEN_MINUTES", "60"))
    EMAIL_VERIFICATION_TOKEN_HOURS = int(os.environ.get("EMAIL_VERIFICATION_TOKEN_HOURS", "48"))

    # Optional SMTP (if MAIL_SERVER is empty, auth emails are logged only)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "").strip()
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "").strip()
    MAIL_FROM = os.environ.get("MAIL_FROM", "noreply@localhost").strip()
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "1").lower() in ("1", "true", "yes")
    MAIL_USE_SSL = os.environ.get("MAIL_USE_SSL", "0").lower() in ("1", "true", "yes")

    # MFA — MFA_EMAIL_ENABLED=1 sends sign-in (and setup/disable) codes via email instead of only TOTP
    MFA_EMAIL_ENABLED = os.environ.get("MFA_EMAIL_ENABLED", "0").lower() in ("1", "true", "yes")
    MFA_EMAIL_CODE_MINUTES = int(os.environ.get("MFA_EMAIL_CODE_MINUTES", "10"))

    # Upload / storage (local for dev)
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", str(Path(__file__).parent / "uploads"))
    MAX_VIDEO_SIZE_MB = int(os.environ.get("MAX_VIDEO_SIZE_MB", "100"))
    MAX_VIDEO_DURATION_SECONDS = int(os.environ.get("MAX_VIDEO_DURATION_SECONDS", "180"))
    ALLOWED_VIDEO_EXTENSIONS = {"mp4", "webm", "mov"}

    # CAPTCHA (hCaptcha — optional; leave blank to disable in dev)
    CAPTCHA_SECRET_KEY = os.environ.get("CAPTCHA_SECRET_KEY", "").strip()
    CAPTCHA_SITE_KEY = os.environ.get("CAPTCHA_SITE_KEY", "").strip()

    # CORS — comma-separated origins allowed to send credentials
    # Example: http://localhost:5173,https://app.speakstride.com
    CORS_ORIGINS = [
        o.strip()
        for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]

    # Account lockout settings
    LOGIN_MAX_FAILED_ATTEMPTS = int(os.environ.get("LOGIN_MAX_FAILED_ATTEMPTS", "5"))
    LOGIN_LOCKOUT_MINUTES = int(os.environ.get("LOGIN_LOCKOUT_MINUTES", "15"))
    LOGIN_IP_RATE_LIMIT = int(os.environ.get("LOGIN_IP_RATE_LIMIT", "20"))  # per 15 min
    REGISTER_IP_RATE_LIMIT = int(os.environ.get("REGISTER_IP_RATE_LIMIT", "10"))  # per 15 min
    FORGOT_IP_RATE_LIMIT = int(os.environ.get("FORGOT_IP_RATE_LIMIT", "5"))  # per 15 min

    # Secure cookies (set True in production behind HTTPS)
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0").lower() in ("1", "true", "yes")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    ENV = "production"


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
