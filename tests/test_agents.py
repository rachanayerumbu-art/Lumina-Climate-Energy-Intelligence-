
from backend.ai.agent import (
    ask_energy_advisor,
    ask_recommendation_advisor,
    create_fallback_response,
    create_recommendation_fallback,
)


def test_fallback_response_contains_verified_savings():
    results = {
        "energy_saved_kwh": 90,
        "monthly_cost_savings": 720,
        "savings_percentage": 20,
        "payback_months": 1.39,
    }

    response = create_fallback_response(
        "How much will I save?",
        results,
    )

    assert response["source"] == "rule_based_fallback"
    assert "90 kWh" in response["answer"]
    assert "720 in supplied tariff currency units" in response["answer"]
    assert "1.39 months" in response["answer"]


def test_missing_api_key_uses_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    results = {
        "energy_saved_kwh": 90,
        "monthly_cost_savings": 720,
        "savings_percentage": 20,
        "payback_months": 1.39,
    }

    response = ask_energy_advisor(
        "Explain my savings",
        results,
    )

    assert response["source"] == "rule_based_fallback"
    assert "720 in supplied tariff currency units" in response["answer"]
def test_recommendation_fallback_contains_verified_savings():
    results = {
        "monthly_budget": 1000,
        "recommendation_count": 1,
        "recommendations": [
            {
                "action_id": "A1",
                "title": "Reduce AC operating hours",
                "monthly_energy_saved_kwh": 45,
                "monthly_cost_savings": 360,
                "investment_cost": 0,
                "payback_months": None,
            }
        ],
        "outside_budget_options": [],
    }

    response = create_recommendation_fallback(
        "Which action should I take?",
        results,
    )

    assert response["source"] == "rule_based_fallback"
    assert "Reduce AC operating hours" in response["answer"]
    assert "45 kWh" in response["answer"]
    assert "360 in supplied tariff currency units" in response["answer"]


def test_fallback_advisor_uses_saved_business_and_meter_context():
    response = create_fallback_response(
        "How should I reduce energy?",
        {
            "energy_saved_kwh": 10,
            "monthly_cost_savings": 0,
            "savings_percentage": 5,
            "payback_months": None,
        },
        {
            "business": {
                "business_name": "Corner Shop",
                "monthly_budget": 500,
            },
            "meter": {
                "findings": [{
                    "title": "After-hours usage",
                    "recommendation": "Review equipment left running after closing.",
                }],
            },
        },
    )

    assert response["source"] == "rule_based_fallback"
    assert response["context_used"] is True
    assert "Corner Shop" in response["answer"]
    assert "does not specify its currency" in response["answer"]
    assert "After-hours usage" in response["answer"]


def test_recommendation_advisor_uses_fallback_without_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    results = {
        "monthly_budget": 1000,
        "recommendation_count": 0,
        "recommendations": [],
        "outside_budget_options": [],
    }

    response = ask_recommendation_advisor(
        "What should I improve?",
        results,
    )

    assert response["source"] == "rule_based_fallback"
    assert "budget" in response["answer"].lower()