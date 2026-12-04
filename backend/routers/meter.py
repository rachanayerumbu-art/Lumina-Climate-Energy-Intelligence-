import io
import json
import pandas as pd
from typing import Optional, Annotated
from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from backend.database import get_conn, compute_config_hash, list_uploads
from backend.services.data_validator import validate
from backend.services.meter_analyzer import build_series, filter_date_range, analyze
from backend.services.pattern_analyzer import compute_business_after_detailed
from backend.models import AnalyzeRequest

router = APIRouter(prefix="/api/meter", tags=["meter"])

# Active session cache backed by SQLite persistence
STATE = {
    "upload_id": None,
    "analysis_id": None,
    "series": None,
    "filtered_series": None,
    "analysis": None,
    "validation": None,
    "filename": None,
    "reading_type": "interval",
    "data_source": "uploaded",
    "config": None,
    "findings": None,
    "after_hours_kwh": 0.0,
    "waste_meta": {},
}


def _is_num(v) -> bool:
    try:
        float(v)
        return True
    except Exception:
        return False


def _load_series_from_db(upload_id: int):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,))
    up = c.fetchone()
    if not up:
        conn.close()
        return None, None
    c.execute(
        "SELECT timestamp, energy_kwh FROM readings WHERE upload_id = ? AND is_valid = 1 ORDER BY id ASC",
        (upload_id,),
    )
    rows = c.fetchall()
    conn.close()
    if not rows:
        return dict(up), pd.DataFrame(columns=["timestamp", "energy_kwh"])
    df = pd.DataFrame([dict(r) for r in rows])
    df["parsed_ts"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df[df["parsed_ts"].notna() & df["energy_kwh"].notna()].copy()
    reading_type = up["reading_type"] or "interval"
    # Readings table stores processed interval energy_kwh for interval/iblend, or raw reading_kwh for cumulative
    val_col = "energy_kwh"
    series = build_series(df, val_col, reading_type)
    return dict(up), series


@router.post("/upload", summary="Upload and validate a meter CSV file")
async def upload(
    file: UploadFile = File(...),
    reading_type: str = Query("interval", description="Data format: 'interval', 'cumulative', or 'iblend'"),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files (.csv) are supported.")

    content = await file.read()
    if not content or not content.strip():
        raise HTTPException(status_code=400, detail="Empty CSV file.")

    try:
        df = pd.read_csv(io.BytesIO(content))
    except UnicodeDecodeError:
        try:
            df = pd.read_csv(io.BytesIO(content), encoding="latin-1")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid CSV encoding: {e}")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CSV file: {e}")

    if df.empty:
        raise HTTPException(status_code=400, detail="Empty CSV file: no data rows found.")

    norm_type = (reading_type or "interval").strip().lower()
    if norm_type == "iblend":
        df.columns = [str(c).strip() for c in df.columns]
        power_col = next((c for c in df.columns if "power" in c.lower()), None)
        ts_col = next((c for c in df.columns if c.lower() == "timestamp"), None)
        if power_col is None or ts_col is None:
            raise HTTPException(
                status_code=400,
                detail="I-BLEND format requires 'timestamp' (Unix epoch) and 'Power' columns.",
            )
        df = df.copy()
        df["_raw_ts"] = pd.to_numeric(df[ts_col], errors="coerce")
        valid_ts = pd.to_datetime(df["_raw_ts"], unit="s", utc=True, errors="coerce")
        df["timestamp"] = valid_ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).dt.strftime("%Y-%m-%d %H:%M")
        df = df.sort_values("_raw_ts").reset_index(drop=True)
        secs = df["_raw_ts"].diff().median()
        if pd.isna(secs) or secs <= 0:
            secs = 900
        df["energy_kwh"] = pd.to_numeric(df[power_col], errors="coerce") * float(secs) / 3600.0 / 1000.0
        df["data_source"] = "simulated"
        df = df[["timestamp", "energy_kwh", "data_source"]]
        effective_type = "interval"
    elif norm_type in ("interval", "cumulative"):
        effective_type = norm_type
    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported reading_type. Choose 'interval', 'cumulative', or 'iblend'.",
        )

    try:
        res = validate(df, effective_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    preview = df.head(10).fillna("").to_dict(orient="records")

    # Persist upload, readings, and validation issues in SQLite
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        """INSERT INTO uploads (
            filename, reading_type, record_count, valid_count, invalid_count,
            duplicate_count, missing_readings, missing_intervals, meter_resets,
            data_source, warnings_json, preview_json
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            file.filename,
            effective_type,
            res["total"],
            res["valid"],
            res["invalid"],
            res["duplicate"],
            res["missing_readings"],
            res["missing_intervals"],
            res["meter_resets"],
            res["data_source"],
            json.dumps(res["warnings"]),
            json.dumps(preview),
        ),
    )
    upload_id = c.lastrowid

    invalid_set = set(res["invalid_row_indices"])
    issue_by_row = {}
    for it in res["issues"]:
        if it["row"] is not None:
            issue_by_row.setdefault(it["row"], []).append(it["issue"])
        c.execute(
            """INSERT INTO validation_issues (
                upload_id, row_number, issue_type, severity, value, detail, excluded_from_analysis
            ) VALUES (?,?,?,?,?,?,?)""",
            (
                upload_id,
                it["row"],
                it["issue"],
                it["severity"],
                None if it["value"] is None else str(it["value"]),
                it["detail"],
                1 if it["excluded_from_analysis"] else 0,
            ),
        )

    val_col = res["val_col"]
    for i, row in res["df"].iterrows():
        row_num = int(i) + 2
        ts_val = row.get("parsed_ts")
        ts_str = ts_val.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(ts_val) else str(row.get("timestamp", ""))
        raw_val = row.get(val_col)
        num_val = float(raw_val) if (pd.notna(raw_val) and _is_num(raw_val)) else None
        is_valid = 0 if int(i) in invalid_set else 1
        row_issue = ",".join(issue_by_row.get(row_num, [])) or None
        c.execute(
            """INSERT INTO readings (upload_id, row_number, timestamp, energy_kwh, raw_value, is_valid, issue)
               VALUES (?,?,?,?,?,?,?)""",
            (upload_id, row_num, ts_str, num_val, num_val, is_valid, row_issue),
        )

    conn.commit()
    conn.close()

    series = build_series(res["df"], res["val_col"], effective_type, res["issues"])

    STATE["upload_id"] = upload_id
    STATE["analysis_id"] = None
    STATE["series"] = series
    STATE["filtered_series"] = series
    STATE["validation"] = res
    STATE["filename"] = file.filename
    STATE["reading_type"] = effective_type
    STATE["data_source"] = res["data_source"]
    STATE["analysis"] = None
    STATE["findings"] = None
    STATE["after_hours_kwh"] = 0.0
    STATE["waste_meta"] = {}

    return {
        "upload_id": upload_id,
        "filename": file.filename,
        "reading_type": effective_type,
        "total_records": res["total"],
        "valid_records": res["valid"],
        "invalid_records": res["invalid"],
        "duplicate_records": res["duplicate"],
        "missing_readings": res["missing_readings"],
        "missing_intervals": res["missing_intervals"],
        "irregular_intervals": res["irregular_intervals"],
        "meter_resets": res["meter_resets"],
        "data_source": res["data_source"],
        "date_range": res["date_range"],
        "warnings": res["warnings"],
        "preview": preview,
        "data_quality": res["issues"],
    }


@router.get("/uploads", summary="List uploaded meter datasets from SQLite history")
async def get_uploads(limit: Annotated[int, Query(ge=1, le=100)] = 20):
    return {"uploads": list_uploads(limit=limit)}


@router.get("/upload/{upload_id}", summary="Retrieve a previously uploaded dataset and its validation report")
async def get_upload_detail(upload_id: int):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM uploads WHERE id = ?", (upload_id,))
    up = c.fetchone()
    if not up:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Upload {upload_id} not found.")
    c.execute("SELECT * FROM validation_issues WHERE upload_id = ? ORDER BY id ASC", (upload_id,))
    issues = [
        {
            "row": r["row_number"],
            "issue": r["issue_type"],
            "severity": r["severity"],
            "value": r["value"],
            "detail": r["detail"],
            "excluded_from_analysis": bool(r["excluded_from_analysis"]),
        }
        for r in c.fetchall()
    ]
    conn.close()

    _, series = _load_series_from_db(upload_id)
    date_range = None
    if series is not None and not series.empty:
        date_range = {
            "min_date": series["timestamp"].min().strftime("%Y-%m-%d"),
            "max_date": series["timestamp"].max().strftime("%Y-%m-%d"),
        }

    STATE["upload_id"] = upload_id
    STATE["series"] = series
    STATE["filtered_series"] = series
    STATE["filename"] = up["filename"]
    STATE["reading_type"] = up["reading_type"] or "interval"
    STATE["data_source"] = up["data_source"] or "uploaded"

    return {
        "upload_id": up["id"],
        "filename": up["filename"],
        "reading_type": up["reading_type"] or "interval",
        "total_records": up["record_count"],
        "valid_records": up["valid_count"],
        "invalid_records": up["invalid_count"],
        "duplicate_records": up["duplicate_count"],
        "missing_readings": up["missing_readings"] or 0,
        "missing_intervals": up["missing_intervals"] or 0,
        "meter_resets": up["meter_resets"] or 0,
        "data_source": up["data_source"] or "uploaded",
        "date_range": date_range,
        "warnings": json.loads(up["warnings_json"] or "[]"),
        "preview": json.loads(up["preview_json"] or "[]"),
        "data_quality": issues,
    }


@router.post("/analyze", summary="Analyze consumption patterns for an uploaded meter dataset")
async def analyze_endpoint(req: AnalyzeRequest):
    if STATE["series"] is not None and STATE["upload_id"] == req.upload_id:
        series = STATE["series"]
        data_source = STATE.get("data_source", "uploaded")
    else:
        up, series = _load_series_from_db(req.upload_id)
        if up is None:
            raise HTTPException(status_code=404, detail=f"No uploaded data found for upload_id={req.upload_id}.")
        data_source = up.get("data_source", "uploaded")
        STATE["upload_id"] = req.upload_id
        STATE["series"] = series
        STATE["filename"] = up.get("filename")
        STATE["reading_type"] = up.get("reading_type", "interval")
        STATE["data_source"] = data_source

    if series is None or series.empty:
        raise HTTPException(status_code=400, detail="No valid readings available to analyze.")

    try:
        filtered = filter_date_range(series, req.start_date, req.end_date)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid date range filter: {e}")

    a = analyze(filtered)
    if a is None:
        raise HTTPException(status_code=400, detail="No valid readings fall within the selected date range.")

    biz_res = compute_business_after_detailed(
        a["df"], req.opening_time, req.closing_time, req.operating_days, req.closed_days
    )
    a["business_hours_avg"] = round(biz_res["biz_avg"], 3)
    a["after_hours_avg"] = round(biz_res["after_avg"], 3)
    a["business_hours_total_kwh"] = round(biz_res["biz_total"], 3)
    a["after_hours_kwh"] = round(biz_res["after_total"], 3)
    a["business_vs_after"] = biz_res["comparison"]
    a["upload_id"] = req.upload_id
    a["data_source"] = data_source

    summary_payload = {
        "upload_id": req.upload_id,
        "total_kwh": a["total_kwh"],
        "avg_per_interval": a["avg_per_interval"],
        "peak_period": a["peak_period"],
        "lowest_period": a["lowest_period"],
        "peak_timestamp": a["peak_timestamp"],
        "peak_timestamp_kwh": a["peak_timestamp_kwh"],
        "lowest_timestamp": a["lowest_timestamp"],
        "lowest_timestamp_kwh": a["lowest_timestamp_kwh"],
        "business_hours_avg": a["business_hours_avg"],
        "after_hours_avg": a["after_hours_avg"],
        "business_hours_total_kwh": a["business_hours_total_kwh"],
        "after_hours_total_kwh": a["after_hours_kwh"],
        "observed_days": a["observed_days"],
        "valid_intervals_analyzed": a["valid_intervals_analyzed"],
        "date_range": a["date_range"],
        "data_source": data_source,
    }
    patterns_payload = {
        "daily": a["daily"],
        "hourly": a["hourly"],
        "hourly_distribution": a["hourly_distribution"],
        "business_vs_after": a["business_vs_after"],
    }

    cfg_hash = compute_config_hash(
        req.opening_time,
        req.closing_time,
        req.operating_days,
        req.closed_days,
        req.start_date,
        req.end_date,
        req.tariff_rate,
    )

    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "SELECT id, config_hash FROM analyses WHERE upload_id = ? ORDER BY id DESC LIMIT 1",
        (req.upload_id,),
    )
    existing = c.fetchone()

    reused_existing = False
    if existing and not req.force_new_analysis:
        analysis_id = existing["id"]
        reused_existing = (existing["config_hash"] == cfg_hash)
        c.execute(
            """UPDATE analyses
               SET config_hash=?, opening_time=?, closing_time=?, operating_days=?, closed_days=?,
                   start_date=?, end_date=?, tariff_rate=?, total_kwh=?, after_hours_kwh=?,
                   summary_json=?, patterns_json=?
               WHERE id=?""",
            (
                cfg_hash,
                req.opening_time,
                req.closing_time,
                ",".join(req.operating_days),
                ",".join(req.closed_days),
                req.start_date,
                req.end_date,
                req.tariff_rate,
                a["total_kwh"],
                a["after_hours_kwh"],
                json.dumps(summary_payload),
                json.dumps(patterns_payload),
                analysis_id,
            ),
        )
    else:
        c.execute(
            """INSERT INTO analyses (
                upload_id, config_hash, opening_time, closing_time, operating_days, closed_days,
                start_date, end_date, tariff_rate, total_kwh, after_hours_kwh, anomaly_count,
                summary_json, patterns_json
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                req.upload_id,
                cfg_hash,
                req.opening_time,
                req.closing_time,
                ",".join(req.operating_days),
                ",".join(req.closed_days),
                req.start_date,
                req.end_date,
                req.tariff_rate,
                a["total_kwh"],
                a["after_hours_kwh"],
                0,
                json.dumps(summary_payload),
                json.dumps(patterns_payload),
            ),
        )
        analysis_id = c.lastrowid

    conn.commit()
    conn.close()

    summary_payload["analysis_id"] = analysis_id
    a["analysis_id"] = analysis_id
    STATE["analysis_id"] = analysis_id
    STATE["filtered_series"] = filtered
    STATE["analysis"] = a
    STATE["config"] = req.model_dump()

    return {
        "status": "ok",
        "upload_id": req.upload_id,
        "analysis_id": analysis_id,
        "reused_existing_analysis": reused_existing,
        "summary": summary_payload,
    }


def _get_analysis_from_state_or_db(upload_id: Optional[int] = None):
    a = STATE.get("analysis")
    if a and (upload_id is None or STATE.get("upload_id") == upload_id):
        return a, None

    conn = get_conn()
    c = conn.cursor()
    if upload_id is not None:
        c.execute("SELECT * FROM analyses WHERE upload_id = ? ORDER BY id DESC LIMIT 1", (upload_id,))
    else:
        c.execute("SELECT * FROM analyses ORDER BY id DESC LIMIT 1")
    row = c.fetchone()
    conn.close()
    if not row:
        return None, None
    return None, dict(row)


@router.get("/summary", summary="Get electricity consumption summary")
async def summary(upload_id: Annotated[Optional[int], Query()] = None):
    a, db_row = _get_analysis_from_state_or_db(upload_id)
    if a:
        return {
            "upload_id": a.get("upload_id", STATE.get("upload_id")),
            "analysis_id": a.get("analysis_id", STATE.get("analysis_id")),
            "total_kwh": a["total_kwh"],
            "avg_per_interval": a["avg_per_interval"],
            "peak_period": a["peak_period"],
            "lowest_period": a["lowest_period"],
            "peak_timestamp": a.get("peak_timestamp"),
            "peak_timestamp_kwh": a.get("peak_timestamp_kwh"),
            "lowest_timestamp": a.get("lowest_timestamp"),
            "lowest_timestamp_kwh": a.get("lowest_timestamp_kwh"),
            "business_hours_avg": a["business_hours_avg"],
            "after_hours_avg": a["after_hours_avg"],
            "business_hours_total_kwh": a.get("business_hours_total_kwh", 0.0),
            "after_hours_total_kwh": a.get("after_hours_kwh", 0.0),
            "observed_days": a.get("observed_days", 0),
            "valid_intervals_analyzed": a.get("valid_intervals_analyzed", 0),
            "date_range": a.get("date_range"),
            "data_source": a.get("data_source", "uploaded"),
        }
    if db_row and db_row.get("summary_json"):
        data = json.loads(db_row["summary_json"])
        data["analysis_id"] = db_row["id"]
        return data
    raise HTTPException(status_code=400, detail="No analysis available. Run POST /api/meter/analyze first.")


@router.get("/patterns", summary="Get hourly, daily, and business-vs-after-hours consumption patterns")
async def patterns(upload_id: Annotated[Optional[int], Query()] = None):
    a, db_row = _get_analysis_from_state_or_db(upload_id)
    if a:
        return {
            "daily": a["daily"],
            "hourly": a["hourly"],
            "hourly_distribution": a["hourly_distribution"],
            "business_vs_after": a.get("business_vs_after", []),
        }
    if db_row and db_row.get("patterns_json"):
        return json.loads(db_row["patterns_json"])
    raise HTTPException(status_code=400, detail="No analysis available. Run POST /api/meter/analyze first.")
