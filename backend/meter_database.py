import sqlite3
import os
import json
import hashlib
import os
from typing import Optional, Dict, Any, List

from .core.config import DATABASE_PATH

DB_PATH = os.fspath(DATABASE_PATH)


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _table_columns(c, table_name: str) -> set:
    c.execute(f"PRAGMA table_info({table_name})")
    return {row["name"] for row in c.fetchall()}


def _ensure_column(c, table_name: str, column_name: str, column_def: str):
    if column_name not in _table_columns(c, table_name):
        c.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS uploads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT,
        reading_type TEXT DEFAULT 'interval',
        record_count INTEGER,
        valid_count INTEGER,
        invalid_count INTEGER,
        duplicate_count INTEGER,
        missing_readings INTEGER DEFAULT 0,
        missing_intervals INTEGER DEFAULT 0,
        meter_resets INTEGER DEFAULT 0,
        data_source TEXT DEFAULT 'uploaded',
        warnings_json TEXT DEFAULT '[]',
        preview_json TEXT DEFAULT '[]',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    _ensure_column(c, "uploads", "reading_type", "TEXT DEFAULT 'interval'")
    _ensure_column(c, "uploads", "missing_readings", "INTEGER DEFAULT 0")
    _ensure_column(c, "uploads", "missing_intervals", "INTEGER DEFAULT 0")
    _ensure_column(c, "uploads", "meter_resets", "INTEGER DEFAULT 0")
    _ensure_column(c, "uploads", "data_source", "TEXT DEFAULT 'uploaded'")
    _ensure_column(c, "uploads", "warnings_json", "TEXT DEFAULT '[]'")
    _ensure_column(c, "uploads", "preview_json", "TEXT DEFAULT '[]'")

    c.execute("""CREATE TABLE IF NOT EXISTS readings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        upload_id INTEGER,
        row_number INTEGER,
        timestamp TEXT,
        energy_kwh REAL,
        raw_value REAL,
        is_valid INTEGER,
        issue TEXT,
        FOREIGN KEY(upload_id) REFERENCES uploads(id)
    )""")
    _ensure_column(c, "readings", "row_number", "INTEGER")
    _ensure_column(c, "readings", "raw_value", "REAL")

    c.execute("""CREATE TABLE IF NOT EXISTS validation_issues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        upload_id INTEGER,
        row_number INTEGER,
        issue_type TEXT,
        severity TEXT,
        value TEXT,
        detail TEXT,
        excluded_from_analysis INTEGER DEFAULT 1,
        FOREIGN KEY(upload_id) REFERENCES uploads(id)
    )""")

    # Migrate legacy analyses table if it had UNIQUE(upload_id)
    c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='analyses'")
    existing_sql_row = c.fetchone()
    if existing_sql_row and "UNIQUE(upload_id)" in (existing_sql_row["sql"] or ""):
        c.execute("ALTER TABLE analyses RENAME TO analyses_legacy")
        existing_analyses = c.execute("SELECT id, upload_id, total_kwh, after_hours_kwh, anomaly_count, created_at FROM analyses_legacy").fetchall()
    else:
        existing_analyses = None

    c.execute("""CREATE TABLE IF NOT EXISTS analyses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        upload_id INTEGER,
        config_hash TEXT,
        opening_time TEXT DEFAULT '08:00',
        closing_time TEXT DEFAULT '22:00',
        operating_days TEXT DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat',
        closed_days TEXT DEFAULT 'Sun',
        start_date TEXT,
        end_date TEXT,
        tariff_rate REAL,
        total_kwh REAL,
        after_hours_kwh REAL,
        anomaly_count INTEGER DEFAULT 0,
        summary_json TEXT,
        patterns_json TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(upload_id) REFERENCES uploads(id)
    )""")
    _ensure_column(c, "analyses", "config_hash", "TEXT")
    _ensure_column(c, "analyses", "opening_time", "TEXT DEFAULT '08:00'")
    _ensure_column(c, "analyses", "closing_time", "TEXT DEFAULT '22:00'")
    _ensure_column(c, "analyses", "operating_days", "TEXT DEFAULT 'Mon,Tue,Wed,Thu,Fri,Sat'")
    _ensure_column(c, "analyses", "closed_days", "TEXT DEFAULT 'Sun'")
    _ensure_column(c, "analyses", "start_date", "TEXT")
    _ensure_column(c, "analyses", "end_date", "TEXT")
    _ensure_column(c, "analyses", "tariff_rate", "REAL")
    _ensure_column(c, "analyses", "summary_json", "TEXT")
    _ensure_column(c, "analyses", "patterns_json", "TEXT")

    if existing_analyses is not None:
        for row in existing_analyses:
            c.execute(
                """INSERT INTO analyses (id, upload_id, total_kwh, after_hours_kwh, anomaly_count, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (row["id"], row["upload_id"], row["total_kwh"], row["after_hours_kwh"], row["anomaly_count"], row["created_at"]),
            )
        c.execute("DROP TABLE analyses_legacy")

    c.execute("""CREATE TABLE IF NOT EXISTS waste_findings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        analysis_id INTEGER,
        title TEXT,
        category TEXT,
        severity TEXT,
        description TEXT,
        evidence TEXT,
        detection_method TEXT,
        recommendation TEXT,
        energy_impact REAL,
        cost_impact REAL,
        estimated_monthly_cost REAL,
        confidence REAL,
        evidence_quality TEXT DEFAULT 'medium',
        measurement_basis_json TEXT,
        supporting_periods_json TEXT DEFAULT '[]',
        FOREIGN KEY(analysis_id) REFERENCES analyses(id)
    )""")
    _ensure_column(c, "waste_findings", "estimated_monthly_cost", "REAL")
    _ensure_column(c, "waste_findings", "evidence_quality", "TEXT DEFAULT 'medium'")
    _ensure_column(c, "waste_findings", "measurement_basis_json", "TEXT")
    _ensure_column(c, "waste_findings", "supporting_periods_json", "TEXT DEFAULT '[]'")

    conn.commit()
    conn.close()


def compute_config_hash(
    opening_time: str,
    closing_time: str,
    operating_days: List[str],
    closed_days: List[str],
    start_date: Optional[str],
    end_date: Optional[str],
    tariff_rate: Optional[float],
) -> str:
    payload = {
        "opening_time": opening_time,
        "closing_time": closing_time,
        "operating_days": sorted(operating_days),
        "closed_days": sorted(closed_days),
        "start_date": start_date or "",
        "end_date": end_date or "",
        "tariff_rate": tariff_rate,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def list_uploads(limit: int = 25) -> List[Dict[str, Any]]:
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        """SELECT u.*,
                  (SELECT COUNT(*) FROM analyses a WHERE a.upload_id = u.id) AS analysis_count
           FROM uploads u
           ORDER BY u.id DESC
           LIMIT ?""",
        (limit,),
    )
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    for r in rows:
        r["warnings"] = json.loads(r.pop("warnings_json") or "[]")
        r["preview"] = json.loads(r.pop("preview_json") or "[]")
    return rows


init_db()
