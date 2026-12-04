import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url


BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE_PATH = BACKEND_DIR / "wattwise.db"

load_dotenv(BACKEND_DIR / ".env")

APP_NAME = os.getenv("APP_NAME", "WattWise AI").strip() or "WattWise AI"
APP_VERSION = os.getenv("APP_VERSION", "2.0.0").strip() or "2.0.0"
DEBUG = os.getenv("DEBUG", "false").strip().lower() in {"1", "true", "yes", "on"}

_default_database_url = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip() or _default_database_url
_database_url = make_url(DATABASE_URL)
if _database_url.get_backend_name() == "sqlite" and _database_url.database not in (
    None,
    ":memory:",
):
    DATABASE_PATH = Path(_database_url.database).expanduser().resolve()
else:
    DATABASE_PATH = DEFAULT_DATABASE_PATH

_default_origins = ["http://localhost:5173", "http://localhost:5174"]
_configured_origins = os.getenv("ALLOWED_ORIGINS", "")
ALLOWED_ORIGINS = (
    [origin.strip() for origin in _configured_origins.split(",") if origin.strip()]
    if _configured_origins.strip()
    else _default_origins
)

