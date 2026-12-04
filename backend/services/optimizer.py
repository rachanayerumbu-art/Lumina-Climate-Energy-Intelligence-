
"""
WattWise AI - Optimization Engine

Calculates baseline and optimized electricity consumption,
monthly savings, and simple investment payback.
"""

from typing import Any

from backend.wattwise.calculations import calculate_tariff
from backend.wattwise.schemas import TariffConfig


def _validate_number(
    name: str,
    value: Any,
    minimum: float = 0,
) -> float:
    """Validate numeric inputs and return them as floats."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")

    result = float(value)

    if result < minimum:
        raise ValueError(f"{name} cannot be less than {minimum}.")

    return result


def calculate_appliance_energy(
    appliance: dict,
    hours_per_day: float | None = None,
) -> float:
    """
    Calculate monthly electricity consumption for one appliance.

    Formula:
    kWh = (Watts * Quantity * Hours * Days * Duty Cycle) / 1000
    """

    name = appliance.get("name", "Unnamed appliance")

    power_watts = _validate_number(
        f"{name}: power_watts",
        appliance.get("power_watts"),
    )

    quantity = _validate_number(
        f"{name}: quantity",
        appliance.get("quantity"),
        minimum=1,
    )

    hours = _validate_number(
        f"{name}: hours_per_day",
        hours_per_day if hours_per_day is not None
        else appliance.get("hours_per_day"),
    )

    days = _validate_number(
        f"{name}: days_per_month",
        appliance.get("days_per_month", 30),
        minimum=1,
    )

    duty_cycle = _validate_number(
        f"{name}: duty_cycle",
        appliance.get("duty_cycle", 1),
    )

    if hours > 24:
        raise ValueError(f"{name}: hours_per_day cannot exceed 24.")

    if days > 31:
        raise ValueError(f"{name}: days_per_month cannot exceed 31.")

    if duty_cycle > 1:
        raise ValueError(f"{name}: duty_cycle must be between 0 and 1.")

    energy = (
        power_watts
        * quantity
        * hours
        * days
        * duty_cycle
    ) / 1000

    return round(energy, 2)


def simulate_optimization(
    appliances: list[dict],
    tariff_per_kwh: float,
    investment_cost: float = 0,
) -> dict:
    """
    Compare current appliance consumption with optimized consumption.

    Each appliance may optionally contain:
        optimized_hours_per_day

    If that field is absent, its operating hours remain unchanged.
    """

    if not appliances:
        raise ValueError("At least one appliance is required.")

    tariff = _validate_number(
        "tariff_per_kwh",
        tariff_per_kwh,
    )

    investment = _validate_number(
        "investment_cost",
        investment_cost,
    )

    baseline_total = 0.0
    optimized_total = 0.0
    appliance_results = []

    for appliance in appliances:
        name = appliance.get("name", "Unnamed appliance")

        original_hours = appliance.get("hours_per_day")

        optimized_hours = appliance.get(
            "optimized_hours_per_day",
            original_hours,
        )

        baseline_energy = calculate_appliance_energy(
            appliance,
            original_hours,
        )

        optimized_energy = calculate_appliance_energy(
            appliance,
            optimized_hours,
        )

        saved_energy = round(
            baseline_energy - optimized_energy,
            2,
        )

        baseline_total += baseline_energy
        optimized_total += optimized_energy

        appliance_results.append({
            "appliance": name,
            "original_hours_per_day": original_hours,
            "optimized_hours_per_day": optimized_hours,
            "baseline_kwh": baseline_energy,
            "optimized_kwh": optimized_energy,
            "energy_saved_kwh": saved_energy,
        })

    baseline_total = round(baseline_total, 2)
    optimized_total = round(optimized_total, 2)

    energy_saved = round(
        baseline_total - optimized_total,
        2,
    )

    baseline_cost = round(baseline_total * tariff, 2)
    optimized_cost = round(optimized_total * tariff, 2)

    monthly_savings = round(
        baseline_cost - optimized_cost,
        2,
    )

    savings_percentage = (
        round((energy_saved / baseline_total) * 100, 2)
        if baseline_total > 0
        else 0
    )

    if monthly_savings > 0 and investment > 0:
        payback_months = round(
            investment / monthly_savings,
            2,
        )
    else:
        payback_months = None

    return {
        "baseline_monthly_kwh": baseline_total,
        "optimized_monthly_kwh": optimized_total,
        "energy_saved_kwh": energy_saved,
        "savings_percentage": savings_percentage,
        "tariff_per_kwh": tariff,
        "baseline_monthly_cost": baseline_cost,
        "optimized_monthly_cost": optimized_cost,
        "monthly_cost_savings": monthly_savings,
        "investment_cost": investment,
        "payback_months": payback_months,
        "appliance_breakdown": appliance_results,
    }


def apply_tariff_config(results: dict, tariff: TariffConfig) -> dict:
    """Reprice calculated energy totals with the saved tariff configuration."""

    baseline = calculate_tariff(results["baseline_monthly_kwh"], tariff)
    optimized = calculate_tariff(results["optimized_monthly_kwh"], tariff)
    monthly_savings = round(
        baseline.estimated_bill_amount - optimized.estimated_bill_amount,
        2,
    )
    investment = results["investment_cost"]

    return {
        **results,
        "tariff_per_kwh": None,
        "tariff_config_applied": True,
        "baseline_monthly_cost": baseline.estimated_bill_amount,
        "optimized_monthly_cost": optimized.estimated_bill_amount,
        "monthly_cost_savings": monthly_savings,
        "payback_months": (
            round(investment / monthly_savings, 2)
            if monthly_savings > 0 and investment > 0
            else None
        ),
        "cost_currency": tariff.currency,
        "tariff_type": tariff.tariff_type,
        "baseline_tariff_calculation": baseline.model_dump(),
        "optimized_tariff_calculation": optimized.model_dump(),
    }
