
from backend.services.optimizer import simulate_optimization


def test_basic_optimization():
    appliances = [
        {
            "name": "Air Conditioner",
            "quantity": 1,
            "power_watts": 1500,
            "hours_per_day": 10,
            "optimized_hours_per_day": 8,
            "days_per_month": 30,
            "duty_cycle": 1.0,
        }
    ]

    result = simulate_optimization(
        appliances=appliances,
        tariff_per_kwh=8,
        investment_cost=1000,
    )

    assert result["baseline_monthly_kwh"] == 450
    assert result["optimized_monthly_kwh"] == 360
    assert result["energy_saved_kwh"] == 90
    assert result["monthly_cost_savings"] == 720
    assert result["payback_months"] == 1.39


def test_no_savings_means_no_payback():
    appliances = [
        {
            "name": "Fan",
            "quantity": 1,
            "power_watts": 75,
            "hours_per_day": 10,
            "optimized_hours_per_day": 10,
            "days_per_month": 30,
            "duty_cycle": 1.0,
        }
    ]

    result = simulate_optimization(
        appliances=appliances,
        tariff_per_kwh=8,
        investment_cost=500,
    )

    assert result["energy_saved_kwh"] == 0
    assert result["payback_months"] is None
