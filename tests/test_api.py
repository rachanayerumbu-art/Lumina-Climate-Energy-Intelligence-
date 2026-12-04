
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


# ============================================================
# OPTIMIZATION AND AI ADVISOR TESTS
# ============================================================

def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_optimization_endpoint():
    payload = {
        "appliances": [
            {
                "name": "AC",
                "quantity": 1,
                "power_watts": 1500,
                "hours_per_day": 10,
                "optimized_hours_per_day": 8,
                "days_per_month": 30,
                "duty_cycle": 1.0,
            }
        ],
        "tariff_per_kwh": 8,
        "investment_cost": 1000,
    }

    response = client.post("/optimization/simulate", json=payload)

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["results"]["energy_saved_kwh"] == 90


def test_recommendations_endpoint():
    payload = {
        "appliances": [
            {
                "name": "Lighting",
                "quantity": 10,
                "power_watts": 20,
                "hours_per_day": 12,
                "days_per_month": 30,
                "duty_cycle": 1.0,
            }
        ],
        "candidate_actions": [
            {
                "action_id": "A1",
                "appliance_name": "Lighting",
                "recommended_hours_per_day": 10,
                "investment_cost": 0,
                "title": "Reduce lighting hours",
                "explanation": "Switch off unused lights.",
            }
        ],
        "tariff_per_kwh": 8,
        "monthly_budget": 500,
    }

    response = client.post(
        "/optimization/recommendations",
        json=payload,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["results"]["recommendation_count"] == 1


def test_invalid_optimization_input():
    payload = {
        "appliances": [],
        "tariff_per_kwh": 8,
        "investment_cost": 1000,
    }

    response = client.post("/optimization/simulate", json=payload)

    assert response.status_code == 422


def test_energy_advisor_endpoint(monkeypatch):
    def fake_advisor(question, calculation_results):
        return {
            "answer": "Your estimated monthly savings are ₹720.",
            "source": "gemini",
        }

    monkeypatch.setattr(
        "backend.main.ask_energy_advisor",
        fake_advisor,
    )

    payload = {
        "appliances": [
            {
                "name": "AC",
                "quantity": 1,
                "power_watts": 1500,
                "hours_per_day": 10,
                "optimized_hours_per_day": 8,
                "days_per_month": 30,
                "duty_cycle": 1.0,
            }
        ],
        "tariff_per_kwh": 8,
        "investment_cost": 1000,
        "question": "How much can I save?",
    }

    response = client.post("/advisor/ask", json=payload)

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["advisor"]["source"] == "gemini"


def test_recommendation_advisor_endpoint(monkeypatch):
    def fake_recommendation_advisor(
        question,
        recommendation_results,
    ):
        return {
            "answer": "Reducing lighting hours is your first priority.",
            "source": "gemini",
            "recommendation_results": recommendation_results,
        }

    monkeypatch.setattr(
        "backend.main.ask_recommendation_advisor",
        fake_recommendation_advisor,
    )

    payload = {
        "appliances": [
            {
                "name": "Lighting",
                "quantity": 10,
                "power_watts": 20,
                "hours_per_day": 12,
                "days_per_month": 30,
                "duty_cycle": 1.0,
            }
        ],
        "candidate_actions": [
            {
                "action_id": "A1",
                "appliance_name": "Lighting",
                "recommended_hours_per_day": 10,
                "investment_cost": 0,
                "title": "Reduce lighting hours",
                "explanation": "Switch off unused lights.",
            }
        ],
        "tariff_per_kwh": 8,
        "monthly_budget": 500,
        "question": "Which action should I take?",
    }

    response = client.post(
        "/advisor/recommendations",
        json=payload,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["advisor"]["source"] == "gemini"
    assert (
        response.json()["advisor"]["recommendation_results"]
        ["recommendation_count"] == 1
    )


def test_negative_tariff_is_rejected():
    payload = {
        "appliances": [
            {
                "name": "AC",
                "quantity": 1,
                "power_watts": 1500,
                "hours_per_day": 10,
            }
        ],
        "tariff_per_kwh": -8,
        "investment_cost": 1000,
    }

    response = client.post(
        "/optimization/simulate",
        json=payload,
    )

    assert response.status_code == 422


def test_blank_advisor_question_is_rejected():
    payload = {
        "appliances": [
            {
                "name": "AC",
                "quantity": 1,
                "power_watts": 1500,
                "hours_per_day": 10,
                "optimized_hours_per_day": 8,
            }
        ],
        "tariff_per_kwh": 8,
        "investment_cost": 1000,
        "question": "   ",
    }

    response = client.post(
        "/advisor/ask",
        json=payload,
    )

    assert response.status_code == 422


def test_nan_power_value_is_rejected():
    from pydantic import ValidationError
    from backend.main import Appliance

    try:
        Appliance(
            name="AC",
            quantity=1,
            power_watts=float("nan"),
            hours_per_day=10,
        )
        assert False, "NaN should be rejected"
    except ValidationError:
        pass


# ============================================================
# TEAM METER ANALYSIS AND WASTE DETECTION TESTS
# ============================================================

import tempfile

import pytest
from fastapi import HTTPException
from starlette.datastructures import UploadFile

from backend import database
from backend.main import health
from backend.models import AnalyzeRequest
from backend.routers import meter as meter_mod
from backend.routers import waste as waste_mod


def _run_coro(coro):
    """Run an async endpoint coroutine without creating an OS socketpair event loop."""
    try:
        while True:
            coro.send(None)
    except StopIteration as stop:
        return stop.value


def _make_upload(filename: str, content: bytes) -> UploadFile:
    spooled = tempfile.SpooledTemporaryFile(max_size=1024 * 1024)
    spooled.write(content)
    spooled.seek(0)
    return UploadFile(file=spooled, filename=filename)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    test_db = str(tmp_path / "test_wattwise.db")
    monkeypatch.setattr(database, "DB_PATH", test_db)
    database.init_db()

    meter_mod.STATE.update({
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
    })

    yield


def test_health_endpoint():
    res = _run_coro(health())

    assert res["status"] == "ok"
    assert res["database"] == "sqlite_ready"


def test_upload_invalid_file_format_and_empty():
    with pytest.raises(HTTPException) as exc1:
        _run_coro(
            meter_mod.upload(
                file=_make_upload("notes.txt", b"hello"),
                reading_type="interval",
            )
        )

    assert exc1.value.status_code == 400

    with pytest.raises(HTTPException) as exc2:
        _run_coro(
            meter_mod.upload(
                file=_make_upload("empty.csv", b""),
                reading_type="interval",
            )
        )

    assert exc2.value.status_code == 400


def test_full_end_to_end_interval_flow_and_dedup():
    csv_bytes = (
        "timestamp,energy_kwh\n"
        "2026-12-01 01:00,0.4\n"
        "2026-12-01 02:00,0.4\n"
        "2026-12-01 03:00,0.4\n"
        "2026-12-01 04:00,0.5\n"
        "2026-12-01 09:00,2.5\n"
        "2026-12-01 10:00,2.7\n"
        "2026-12-01 14:00,15.0\n"
        "2026-12-01 23:00,1.8\n"
    ).encode("utf-8")

    up_data = _run_coro(
        meter_mod.upload(
            file=_make_upload("shop.csv", csv_bytes),
            reading_type="interval",
        )
    )

    upload_id = up_data["upload_id"]

    assert up_data["total_records"] == 8
    assert up_data["valid_records"] == 8
    assert len(up_data["preview"]) == 8

    req = AnalyzeRequest(
        upload_id=upload_id,
        opening_time="08:00",
        closing_time="22:00",
        tariff_rate=0.2,
    )

    a1 = _run_coro(meter_mod.analyze_endpoint(req))
    aid1 = a1["analysis_id"]

    assert a1["status"] == "ok"

    # Repeating analysis should reuse the existing analysis.
    a2 = _run_coro(meter_mod.analyze_endpoint(req))

    assert a2["analysis_id"] == aid1
    assert a2["reused_existing_analysis"] is True

    history = _run_coro(meter_mod.get_uploads(limit=10))

    assert len(history["uploads"]) == 1
    assert history["uploads"][0]["analysis_count"] == 1

    s = _run_coro(meter_mod.summary(upload_id=upload_id))

    assert s["total_kwh"] == 23.7

    p = _run_coro(meter_mod.patterns(upload_id=upload_id))

    assert len(p["hourly"]) == 24
    assert len(p["business_vs_after"]) == 2

    d = _run_coro(
        waste_mod.detect(
            opening_time="08:00",
            closing_time="22:00",
            operating_days="Mon,Tue,Wed,Thu,Fri,Sat",
            closed_days="Sun",
            tariff_rate=0.2,
            upload_id=upload_id,
        )
    )

    assert d["anomaly_count"] >= 1
    assert len(d["findings"]) >= 1

    f = _run_coro(waste_mod.findings(upload_id=upload_id))

    assert len(f["findings"]) >= 1

    rep_json = _run_coro(
        waste_mod.report(upload_id=upload_id, format="json")
    )

    assert "WattWise AI" in rep_json["report"]
    assert rep_json["structured"]["summary"]["total_kwh"] == 23.7

    rep_txt = _run_coro(
        waste_mod.report(upload_id=upload_id, format="txt")
    )

    assert "attachment;" in rep_txt.headers.get(
        "content-disposition", ""
    )


def test_upload_cumulative_with_reset_and_db_reload():
    csv_bytes = (
        "timestamp,reading_kwh\n"
        "2026-12-01 08:00,100.0\n"
        "2026-12-01 09:00,102.5\n"
        "2026-12-01 10:00,5.0\n"
        "2026-12-01 11:00,8.0\n"
    ).encode("utf-8")

    up = _run_coro(
        meter_mod.upload(
            file=_make_upload("cum.csv", csv_bytes),
            reading_type="cumulative",
        )
    )

    assert up["meter_resets"] == 1

    upload_id = up["upload_id"]

    # Simulate backend restart by clearing in-memory state.
    meter_mod.STATE["series"] = None
    meter_mod.STATE["upload_id"] = None

    a = _run_coro(
        meter_mod.analyze_endpoint(
            AnalyzeRequest(upload_id=upload_id)
        )
    )

    assert a["summary"]["total_kwh"] == 5.5
