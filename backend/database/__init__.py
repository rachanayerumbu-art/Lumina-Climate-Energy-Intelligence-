import sqlite3
from typing import Any

from .. import meter_database as _meter_database
from .base import Base
from .connection import (
    SessionLocal,
    check_database_connection,
    engine,
    get_db,
)


DB_PATH = _meter_database.DB_PATH


def _sync_meter_database_path() -> None:
    _meter_database.DB_PATH = DB_PATH


def get_conn() -> sqlite3.Connection:
    _sync_meter_database_path()
    return _meter_database.get_conn()


def init_db() -> None:
    _sync_meter_database_path()
    _meter_database.init_db()


def compute_config_hash(
    opening_time: str,
    closing_time: str,
    operating_days: list[str],
    closed_days: list[str],
    start_date: str | None,
    end_date: str | None,
    tariff_rate: float | None,
) -> str:
    return _meter_database.compute_config_hash(
        opening_time,
        closing_time,
        operating_days,
        closed_days,
        start_date,
        end_date,
        tariff_rate,
    )


def list_uploads(limit: int = 25) -> list[dict[str, Any]]:
    _sync_meter_database_path()
    return _meter_database.list_uploads(limit)


__all__ = [
    "Base",
    "DB_PATH",
    "SessionLocal",
    "check_database_connection",
    "compute_config_hash",
    "engine",
    "get_conn",
    "get_db",
    "init_db",
    "list_uploads",
]
