import pytest

from backend.services.recommendation_engine import rank_recommendations
from backend.wattwise.schemas import TariffConfig


def test_recommendations_respect_budget():
    appliances = [
        {
            "name": "Lighting",
            "quantity": 10,
            "power_watts": 20,
            "hours_per_day": 12,
            "days_per_month": 30,
            "duty_cycle": 1.0,
            "is_essential": False,
        }
    ]

    candidate_actions = [
        {
            "action_id": "A1",
            "appliance_name": "Lighting",
            "recommended_hours_per_day": 10,
            "investment_cost": 0,
            "title": "Switch off unused lights",
            "explanation": "Reduce unnecessary lighting hours.",
        },
        {
            "action_id": "A2",
            "appliance_name": "Lighting",
            "recommended_hours_per_day": 8,
            "investment_cost": 2000,
            "title": "Install automatic lighting controls",
            "explanation": "Use controls to reduce operating hours.",
        },
    ]

    result = rank_recommendations(
        appliances=appliances,
        candidate_actions=candidate_actions,
        tariff_per_kwh=8,
        monthly_budget=500,
    )

    assert result["recommendation_count"] == 1
    assert result["recommendations"][0]["action_id"] == "A1"
    assert len(result["outside_budget_options"]) == 1
    assert result["outside_budget_options"][0]["action_id"] == "A2"


def test_essential_appliance_is_not_recommended_automatically():
    appliances = [
        {
            "name": "Refrigerator",
            "quantity": 1,
            "power_watts": 250,
            "hours_per_day": 24,
            "days_per_month": 30,
            "duty_cycle": 0.5,
            "is_essential": True,
        }
    ]

    actions = [
        {
            "action_id": "A3",
            "appliance_name": "Refrigerator",
            "recommended_hours_per_day": 20,
            "investment_cost": 0,
            "title": "Reduce refrigerator hours",
            "explanation": "This should not be suggested without safety review.",
        }
    ]

    result = rank_recommendations(
        appliances=appliances,
        candidate_actions=actions,
        tariff_per_kwh=8,
        monthly_budget=500,
    )

    assert result["recommendation_count"] == 0


def test_negative_budget_is_rejected():
    with pytest.raises(ValueError):
        rank_recommendations(
            appliances=[
                {
                    "name": "Lighting",
                    "quantity": 1,
                    "power_watts": 20,
                    "hours_per_day": 10,
                    "days_per_month": 30,
                    "duty_cycle": 1.0,
                    "is_essential": False,
                }
            ],
            candidate_actions=[
                {
                    "action_id": "A1",
                    "appliance_name": "Lighting",
                    "recommended_hours_per_day": 8,
                    "investment_cost": 0,
                    "title": "Reduce lighting hours",
                    "explanation": "Save energy.",
                }
            ],
            tariff_per_kwh=8,
            monthly_budget=-100,
        )


def test_action_with_no_energy_savings_is_skipped():
    appliances = [
        {
            "name": "Lighting",
            "quantity": 1,
            "power_watts": 20,
            "hours_per_day": 10,
            "days_per_month": 30,
            "duty_cycle": 1.0,
            "is_essential": False,
        }
    ]

    actions = [
        {
            "action_id": "A1",
            "appliance_name": "Lighting",
            "recommended_hours_per_day": 10,
            "investment_cost": 0,
            "title": "Keep the same lighting hours",
            "explanation": "No change in operating hours.",
        }
    ]

    result = rank_recommendations(
        appliances=appliances,
        candidate_actions=actions,
        tariff_per_kwh=8,
        monthly_budget=500,
    )

    assert result["recommendation_count"] == 0
    assert result["recommendations"] == []


def test_essential_appliance_requires_explicit_safety_approval():
    appliances = [
        {
            "name": "Refrigerator",
            "quantity": 1,
            "power_watts": 250,
            "hours_per_day": 24,
            "days_per_month": 30,
            "duty_cycle": 0.5,
            "is_essential": True,
        }
    ]

    actions = [
        {
            "action_id": "A4",
            "appliance_name": "Refrigerator",
            "recommended_hours_per_day": 20,
            "investment_cost": 0,
            "title": "Improve refrigerator efficiency",
            "explanation": "A safety-reviewed efficiency adjustment.",
            "safe_for_essential": True,
        }
    ]

    result = rank_recommendations(
        appliances=appliances,
        candidate_actions=actions,
        tariff_per_kwh=8,
        monthly_budget=500,
    )

    assert result["recommendation_count"] == 1
    assert result["recommendations"][0]["action_id"] == "A4"


def test_recommendations_use_progressive_saved_tariff():
    result = rank_recommendations(
        appliances=[{
            "name": "Lighting",
            "quantity": 1,
            "power_watts": 1000,
            "hours_per_day": 5,
            "days_per_month": 30,
            "duty_cycle": 1,
        }],
        candidate_actions=[{
            "action_id": "A1",
            "appliance_name": "Lighting",
            "recommended_hours_per_day": 3,
            "investment_cost": 0,
            "title": "Reduce lighting hours",
            "explanation": "User-proposed schedule scenario.",
        }],
        tariff_per_kwh=0,
        monthly_budget=0,
        tariff_config=TariffConfig(
            business_id="42",
            currency="USD",
            tariff_type="slab",
            slabs=[
                {"up_to_kwh": 100, "rate_per_kwh": 1},
                {"up_to_kwh": None, "rate_per_kwh": 2},
            ],
            fixed_monthly_charge=0,
        ),
    )

    assert result["cost_currency"] == "USD"
    assert result["recommendations"][0]["monthly_cost_savings"] == 110