
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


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