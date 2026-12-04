import json
from typing import Optional, Annotated
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse
from backend.services.waste_detector import detect_waste_detailed
from backend.services.meter_analyzer import filter_date_range, analyze
from backend.database import get_conn
from backend.routers import meter as meter_mod

router = APIRouter(prefix="/api/waste", tags=["waste"])


@router.post("/detect", summary="Run explainable rule-based energy waste detection")
async def detect(
    opening_time: Annotated[str, Query()] = "08:00",
    closing_time: Annotated[str, Query()] = "22:00",
    operating_days: Annotated[str, Query()] = "Mon,Tue,Wed,Thu,Fri,Sat",
    closed_days: Annotated[str, Query()] = "Sun",
    tariff_rate: Annotated[Optional[float], Query()] = None,
    upload_id: Annotated[Optional[int], Query()] = None,
    start_date: Annotated[Optional[str], Query()] = None,
    end_date: Annotated[Optional[str], Query()] = None,
):
    target_upload_id = upload_id or meter_mod.STATE.get("upload_id")
    a = meter_mod.STATE.get("analysis")

    if a is not None and (upload_id is None or meter_mod.STATE.get("upload_id") == upload_id):
        series_df = a["df"]
        if start_date or end_date:
            series_df = filter_date_range(series_df, start_date, end_date)
    elif target_upload_id is not None:
        up, series = meter_mod._load_series_from_db(target_upload_id)
        if up is None or series is None or series.empty:
            raise HTTPException(status_code=400, detail="Run analysis first")
        series_df = filter_date_range(series, start_date, end_date)
        a = analyze(series_df)
        if a is None:
            raise HTTPException(status_code=400, detail="No valid readings in selected range")
        series_df = a["df"]
    else:
        raise HTTPException(status_code=400, detail="Run analysis first")

    od = [d.strip() for d in operating_days.split(",") if d.strip()]
    cd = [d.strip() for d in closed_days.split(",") if d.strip()]
    tr = tariff_rate if (tariff_rate is not None and tariff_rate > 0) else None

    findings, after_total, spike_count, meta = detect_waste_detailed(
        series_df, opening_time, closing_time, od, cd, tr
    )

    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "SELECT id FROM analyses WHERE upload_id = ? ORDER BY id DESC LIMIT 1",
        (target_upload_id,),
    )
    row = c.fetchone()
    analysis_id = row["id"] if row else None
    if analysis_id:
        c.execute(
            "UPDATE analyses SET after_hours_kwh=?, anomaly_count=?, tariff_rate=? WHERE id=?",
            (round(after_total, 3), spike_count, tr, analysis_id),
        )
        c.execute("DELETE FROM waste_findings WHERE analysis_id = ?", (analysis_id,))
        for f in findings:
            c.execute(
                """INSERT INTO waste_findings (
                    analysis_id, title, category, severity, description, evidence,
                    detection_method, recommendation, energy_impact, cost_impact,
                    estimated_monthly_cost, confidence, evidence_quality,
                    measurement_basis_json, supporting_periods_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    analysis_id,
                    f["title"],
                    f["category"],
                    f["severity"],
                    f["description"],
                    f["evidence"],
                    f["detection_method"],
                    f["recommendation"],
                    f.get("energy_impact_kwh"),
                    f.get("cost_impact"),
                    f.get("estimated_monthly_cost"),
                    f["confidence"],
                    f.get("evidence_quality", "medium"),
                    json.dumps(f.get("measurement_basis") or {}),
                    json.dumps(f.get("supporting_periods") or []),
                ),
            )
        conn.commit()
    conn.close()

    meter_mod.STATE["findings"] = findings
    meter_mod.STATE["after_hours_kwh"] = after_total
    meter_mod.STATE["waste_meta"] = meta

    return {
        "upload_id": target_upload_id,
        "analysis_id": analysis_id,
        "findings": findings,
        "after_hours_kwh": round(after_total, 2),
        "estimated_essential_baseline_kwh": meta["estimated_essential_baseline_kwh"],
        "estimated_avoidable_after_hours_kwh": meta["estimated_avoidable_after_hours_kwh"],
        "anomaly_count": spike_count,
        "limitations": meta["limitations"],
    }


def _load_findings_from_db(upload_id: Optional[int] = None):
    conn = get_conn()
    c = conn.cursor()
    if upload_id is not None:
        c.execute("SELECT * FROM analyses WHERE upload_id = ? ORDER BY id DESC LIMIT 1", (upload_id,))
    else:
        c.execute("SELECT * FROM analyses ORDER BY id DESC LIMIT 1")
    a_row = c.fetchone()
    if not a_row:
        conn.close()
        return None, []
    c.execute("SELECT * FROM waste_findings WHERE analysis_id = ? ORDER BY id ASC", (a_row["id"],))
    rows = c.fetchall()
    conn.close()
    parsed = []
    for r in rows:
        parsed.append({
            "title": r["title"],
            "category": r["category"],
            "severity": r["severity"],
            "description": r["description"],
            "evidence": r["evidence"],
            "detection_method": r["detection_method"],
            "recommendation": r["recommendation"],
            "energy_impact_kwh": r["energy_impact"],
            "cost_impact": r["cost_impact"],
            "estimated_monthly_cost": r["estimated_monthly_cost"],
            "confidence": r["confidence"],
            "evidence_quality": r["evidence_quality"] or "medium",
            "measurement_basis": json.loads(r["measurement_basis_json"] or "{}"),
            "supporting_periods": json.loads(r["supporting_periods_json"] or "[]"),
        })
    return dict(a_row), parsed


@router.get("/findings", summary="Return identified energy waste findings")
async def findings(upload_id: Annotated[Optional[int], Query()] = None):
    f = meter_mod.STATE.get("findings")
    if f is not None and (upload_id is None or meter_mod.STATE.get("upload_id") == upload_id):
        return {
            "upload_id": meter_mod.STATE.get("upload_id"),
            "findings": f,
            "limitations": meter_mod.STATE.get("waste_meta", {}).get("limitations", []),
        }
    a_row, db_findings = _load_findings_from_db(upload_id)
    if a_row and db_findings:
        return {"upload_id": a_row["upload_id"], "findings": db_findings, "limitations": []}
    raise HTTPException(status_code=400, detail="No findings available. Run POST /api/waste/detect first.")


@router.get("/report", summary="Generate downloadable analysis and waste detection report")
async def report(
    upload_id: Annotated[Optional[int], Query()] = None,
    format: Annotated[str, Query(description="Return 'json' (includes text + structured data) or 'txt' file download")] = "json",
):
    a = meter_mod.STATE.get("analysis")
    f = meter_mod.STATE.get("findings")
    after_hours = meter_mod.STATE.get("after_hours_kwh", 0.0)
    meta = meter_mod.STATE.get("waste_meta", {})
    filename = meter_mod.STATE.get("filename", "meter_data.csv")
    data_source = meter_mod.STATE.get("data_source", "uploaded")

    if (not a or not f) or (upload_id is not None and meter_mod.STATE.get("upload_id") != upload_id):
        a_row, db_findings = _load_findings_from_db(upload_id)
        if not a_row or not db_findings:
            raise HTTPException(status_code=400, detail="No analysis or findings available.")
        summary_data = json.loads(a_row["summary_json"] or "{}")
        a = summary_data
        f = db_findings
        after_hours = a_row["after_hours_kwh"] or 0.0
        filename = f"upload_{a_row['upload_id']}"

    lines = [
        "WattWise AI - Meter Data Analysis & Energy Waste Report",
        "=" * 56,
        f"Source File: {filename} ({data_source})",
        f"Total Measured Consumption: {a.get('total_kwh', 0)} kWh",
        f"Average per Interval: {a.get('avg_per_interval', 0)} kWh",
        f"Peak Hour: {a.get('peak_period', '-')} | Lowest Hour: {a.get('lowest_period', '-')}",
        f"Business Hours Avg: {a.get('business_hours_avg', 0)} kWh | After-Hours Avg: {a.get('after_hours_avg', 0)} kWh",
        f"Measured After-Hours Consumption: {round(float(after_hours), 2)} kWh",
    ]
    if meta:
        lines.append(
            f"Estimated Essential Baseline (e.g. refrigeration/security): "
            f"{meta.get('estimated_essential_baseline_kwh', 0)} kWh"
        )
        lines.append(
            f"Potential Avoidable After-Hours Excess (not guaranteed savings): "
            f"{meta.get('estimated_avoidable_after_hours_kwh', 0)} kWh"
        )
    lines.append("")
    lines.append("Detected Findings:")
    lines.append("-" * 56)
    for idx, finding in enumerate(f, start=1):
        lines.append(f"{idx}. {finding['title']} [{finding['severity'].upper()} | confidence {round(finding['confidence'] * 100)}%]")
        lines.append(f"   Category: {finding['category']} | Evidence quality: {finding.get('evidence_quality', 'medium')}")
        lines.append(f"   Summary: {finding['description']}")
        lines.append(f"   Evidence: {finding['evidence']}")
        lines.append(f"   Method: {finding['detection_method']}")
        lines.append(f"   Recommended Action: {finding['recommendation']}")
        if finding.get("energy_impact_kwh") is not None:
            lines.append(f"   Estimated Energy Impact: {finding['energy_impact_kwh']} kWh")
        if finding.get("cost_impact") is not None:
            lines.append(f"   Measured Period Cost: {finding['cost_impact']}")
        if finding.get("estimated_monthly_cost") is not None:
            lines.append(f"   Estimated Monthly Cost (30-day extrapolation): {finding['estimated_monthly_cost']}")
        lines.append("")

    if meta.get("limitations"):
        lines.append("Data & Analysis Limitations:")
        for lim in meta["limitations"]:
            lines.append(f"- {lim}")

    text_report = "\n".join(lines)
    if format.lower() == "txt":
        return PlainTextResponse(
            content=text_report,
            headers={"Content-Disposition": "attachment; filename=wattwise_waste_report.txt"},
        )

    return {
        "report": text_report,
        "structured": {
            "filename": filename,
            "data_source": data_source,
            "summary": {
                "total_kwh": a.get("total_kwh"),
                "avg_per_interval": a.get("avg_per_interval"),
                "peak_period": a.get("peak_period"),
                "lowest_period": a.get("lowest_period"),
                "business_hours_avg": a.get("business_hours_avg"),
                "after_hours_avg": a.get("after_hours_avg"),
                "after_hours_kwh": round(float(after_hours), 2),
                "estimated_essential_baseline_kwh": meta.get("estimated_essential_baseline_kwh"),
                "estimated_avoidable_after_hours_kwh": meta.get("estimated_avoidable_after_hours_kwh"),
            },
            "findings": f,
            "limitations": meta.get("limitations", []),
        },
    }
