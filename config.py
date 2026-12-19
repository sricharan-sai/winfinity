import os
import socket
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _mysql_port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _resolve_database_uri() -> tuple[str, str]:
    explicit_url = os.getenv("DATABASE_URL", "").strip()
    if explicit_url:
        backend = "MySQL" if explicit_url.startswith("mysql") else "SQLite" if explicit_url.startswith("sqlite") else "Custom"
        return explicit_url, backend

    db_type = os.getenv("DB_TYPE", "auto").strip().lower()
    mysql_host = os.getenv("MYSQL_HOST", "127.0.0.1").strip()
    mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user = os.getenv("MYSQL_USER", "root").strip()
    mysql_password = os.getenv("MYSQL_PASSWORD", "")
    mysql_db = os.getenv("MYSQL_DB", "capacity_connect").strip()

    mysql_uri = (
        f"mysql+pymysql://{mysql_user}:{mysql_password}"
        f"@{mysql_host}:{mysql_port}/{mysql_db}?charset=utf8mb4"
    )
    sqlite_path = BASE_DIR / "database" / "capacity_connect.db"
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    sqlite_uri = f"sqlite:///{sqlite_path.as_posix()}"

    if db_type == "mysql":
        return mysql_uri, "MySQL"
    if db_type == "sqlite":
        return sqlite_uri, "SQLite"

    # auto mode: prefer MySQL when server is reachable on configured host/port
    if mysql_password or os.getenv("MYSQL_HOST"):
        if _mysql_port_open(mysql_host, mysql_port):
            return mysql_uri, "MySQL"

    return sqlite_uri, "SQLite (MySQL-compatible schema)"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "capacity-connect-dev-secret-change-in-production-2026")
    SQLALCHEMY_DATABASE_URI, DB_BACKEND_LABEL = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    UPLOAD_FOLDER = str(BASE_DIR / "static" / "uploads")
    MATERIALS_FOLDER = str(BASE_DIR / "static" / "uploads" / "materials")
    AVATARS_FOLDER = str(BASE_DIR / "static" / "uploads" / "avatars")
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "50")) * 1024 * 1024

    ALLOWED_MATERIAL_EXTENSIONS = {"pdf", "ppt", "pptx", "mp4", "webm", "mov", "doc", "docx"}
    ALLOWED_AVATAR_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True

    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() in ("1", "true", "yes")
