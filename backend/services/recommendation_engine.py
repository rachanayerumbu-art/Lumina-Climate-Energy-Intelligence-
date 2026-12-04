
"""
WattWise AI - Recommendation Engine

Evaluates proposed energy-saving actions using verified
optimizer calculations and ranks them against a business budget.

This version evaluates explicit candidate actions. It does not
pretend to know which changes are suitable without evidence.
"""

from backend.services.optimizer import apply_tariff_config, simulate_optimization
from backend.wattwise.schemas import TariffConfig


def rank_recommendations(
    appliances: list[dict],
    candidate_actions: list[dict],
    tariff_per_kwh: float,
    monthly_budget: float,
    tariff_config: TariffConfig | None = None,
) -> dict:
    """
    Evaluate and rank proposed actions.

    Each candidate action must contain:
        action_id
        appliance_name
        recommended_hours_per_day
        investment_cost
        title
        explanation

    The engine calculates savings rather than trusting savings
    figures supplied by an AI model or candidate action.
    """

    if not appliances:
        raise ValueError("At least one appliance is required.")

    if monthly_budget < 0:
        raise ValueError("Monthly budget cannot be negative.")

    appliance_lookup = {
        appliance["name"].strip().lower(): appliance
        for appliance in appliances
        if appliance.get("name")
    }

    recommended = []
    outside_budget = []

    for action in candidate_actions:
        required_fields = [
            "action_id",
            "appliance_name",
            "recommended_hours_per_day",
            "investment_cost",
            "title",
            "explanation",
        ]

        for field in required_fields:
            if field not in action:
                raise ValueError(
                    f"Candidate action is missing: {field}"
                )

        appliance_name = action["appliance_name"].strip().lower()

        if appliance_name not in appliance_lookup:
            raise ValueError(
                f"Appliance not found: {action['appliance_name']}"
            )

        appliance = appliance_lookup[appliance_name]

        # Do not recommend reducing essential appliance hours
        # unless the action explicitly confirms it is safe.
        if (
            appliance.get("is_essential", False)
            and not action.get("safe_for_essential", False)
        ):
            continue

        investment = action["investment_cost"]

        if (
            isinstance(investment, bool)
            or not isinstance(investment, (int, float))
            or investment < 0
        ):
            raise ValueError("Investment cost must be non-negative.")

        optimized_appliance = {
            **appliance,
            "optimized_hours_per_day":
                action["recommended_hours_per_day"],
        }

        result = simulate_optimization(
            appliances=[optimized_appliance],
            tariff_per_kwh=tariff_per_kwh,
            investment_cost=investment,
        )
        if tariff_config is not None:
            result = apply_tariff_config(result, tariff_config)

        monthly_savings = result["monthly_cost_savings"]
        energy_saved = result["energy_saved_kwh"]

        # Ignore actions that do not produce positive savings.
        if monthly_savings <= 0:
            continue

        item = {
            "action_id": action["action_id"],
            "title": action["title"],
            "appliance_name": action["appliance_name"],
            "explanation": action["explanation"],
            "investment_cost": investment,
            "monthly_energy_saved_kwh": energy_saved,
            "monthly_cost_savings": monthly_savings,
            "payback_months": result["payback_months"],
            "within_budget": investment <= monthly_budget,
            "recommended_hours_per_day":
                action["recommended_hours_per_day"],
        }

        if investment <= monthly_budget:
            recommended.append(item)
        else:
            outside_budget.append(item)

    # Free actions first, then shorter payback, then higher savings.
    recommended.sort(
        key=lambda item: (
            item["investment_cost"] > 0,
            item["payback_months"]
            if item["payback_months"] is not None else float("inf"),
            -item["monthly_cost_savings"],
        )
    )

    outside_budget.sort(
        key=lambda item: (
            item["payback_months"]
            if item["payback_months"] is not None else float("inf"),
            -item["monthly_cost_savings"],
        )
    )

    return {
        "monthly_budget": monthly_budget,
        "budget_kind": "upfront_action_investment",
        "cost_currency": tariff_config.currency if tariff_config else None,
        "recommendations": recommended,
        "outside_budget_options": outside_budget,
        "recommendation_count": len(recommended),
    }
