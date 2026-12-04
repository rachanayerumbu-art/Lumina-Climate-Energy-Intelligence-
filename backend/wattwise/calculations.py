from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from .schemas import ApplianceInput, ConsumptionReconciliation, SlabBreakdown, TariffCalculation, TariffConfig


def _decimal(value: float | int) -> Decimal:
    return Decimal(str(value))


def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calculate_tariff(consumption_kwh: float, tariff: TariffConfig) -> TariffCalculation:
    if consumption_kwh < 0:
        raise ValueError("Consumption cannot be negative")

    consumption = _decimal(consumption_kwh)
    energy_charge = Decimal("0")
    breakdown: list[SlabBreakdown] = []
    assumptions = [
        "Slab rates are progressive: each rate applies only to units within that slab.",
        "Configured fixed and additional charges apply once for this billing period.",
        "Surcharge and tax percentages are each applied to energy, fixed, and additional charges before percentage charges; they are not compounded on each other.",
    ]

    if tariff.tariff_type == "flat":
        rate = _decimal(tariff.flat_rate_per_kwh or 0)
        energy_charge = consumption * rate
        breakdown.append(
            SlabBreakdown(
                from_kwh=0,
                to_kwh=None,
                units_kwh=float(consumption),
                rate_per_kwh=float(rate),
                amount=_money(energy_charge),
            )
        )
        method = (
            f"Flat tariff: {consumption_kwh:g} kWh × {tariff.currency} "
            f"{float(rate):g} per kWh."
        )
    else:
        lower_bound = Decimal("0")
        for slab in tariff.slabs:
            upper_bound = _decimal(slab.up_to_kwh) if slab.up_to_kwh is not None else None
            units_in_slab = max(
                Decimal("0"),
                min(consumption, upper_bound) - lower_bound
                if upper_bound is not None
                else consumption - lower_bound,
            )
            rate = _decimal(slab.rate_per_kwh)
            charge = units_in_slab * rate
            energy_charge += charge
            breakdown.append(
                SlabBreakdown(
                    from_kwh=float(lower_bound),
                    to_kwh=float(upper_bound) if upper_bound is not None else None,
                    units_kwh=float(units_in_slab),
                    rate_per_kwh=float(rate),
                    amount=_money(charge),
                )
            )
            if upper_bound is not None:
                lower_bound = upper_bound
        method = "Progressive slab tariff: each slab rate applies to consumption within that slab."

    fixed_charge = _decimal(tariff.fixed_monthly_charge)
    additional_total = sum((_decimal(charge.amount) for charge in tariff.additional_charges), Decimal("0"))
    subtotal = energy_charge + fixed_charge + additional_total
    surcharge = subtotal * _decimal(tariff.surcharge_percent) / Decimal("100")
    tax = subtotal * _decimal(tariff.tax_percent) / Decimal("100")
    total = subtotal + surcharge + tax
    currency = tariff.currency

    return TariffCalculation(
        consumption_kwh=float(consumption),
        energy_charge=_money(energy_charge),
        fixed_charge=_money(fixed_charge),
        additional_charges_total=_money(additional_total),
        surcharge_amount=_money(surcharge),
        tax_amount=_money(tax),
        subtotal_before_percent_charges=_money(subtotal),
        estimated_bill_amount=_money(total),
        currency=currency,
        surcharge_percent=tariff.surcharge_percent,
        tax_percent=tariff.tax_percent,
        additional_charges=tariff.additional_charges,
        method=method,
        slab_breakdown=breakdown,
        assumptions=assumptions,
    )


def calculate_appliances(
    appliances: list[ApplianceInput],
) -> tuple[float, list[dict[str, Any]]]:
    breakdown: list[dict[str, Any]] = []
    total_kwh = Decimal("0")
    for appliance in appliances:
        energy = (
            Decimal(appliance.quantity)
            * _decimal(appliance.power_w)
            * _decimal(appliance.hours_per_day)
            * _decimal(appliance.operating_days_per_month)
            * _decimal(appliance.duty_cycle)
            / Decimal("1000")
        )
        total_kwh += energy
        breakdown.append(
            {
                "name": appliance.name,
                "quantity": appliance.quantity,
                "monthly_energy_kwh": float(energy.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)),
            }
        )
    return float(total_kwh.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)), breakdown


def reconcile_consumption(
    actual_consumption_kwh: float | None,
    estimated_appliance_consumption_kwh: float,
    appliance_calculation_source: str,
    appliance_breakdown: list[dict[str, Any]],
) -> ConsumptionReconciliation:
    if actual_consumption_kwh is None:
        return ConsumptionReconciliation(
            actual_consumption_kwh=None,
            estimated_appliance_consumption_kwh=estimated_appliance_consumption_kwh,
            difference_units_kwh=None,
            percentage_difference=None,
            appliance_calculation_source=appliance_calculation_source,
            appliance_breakdown=appliance_breakdown,
            explanation=(
                "Appliance consumption is available, but billed or measured units were not supplied, "
                "so a consumption gap cannot be calculated."
            ),
        )

    difference = actual_consumption_kwh - estimated_appliance_consumption_kwh
    percentage = (
        difference / estimated_appliance_consumption_kwh * 100
        if estimated_appliance_consumption_kwh > 0
        else None
    )
    if abs(difference) < 0.005:
        explanation = "Appliance-estimated and billed consumption are approximately aligned."
    else:
        explanation = (
            "Billed consumption differs from the appliance estimate. Schedules, duty cycles, "
            "unlisted loads, shared meters, and estimation or meter-reading differences may contribute; "
            "this comparison alone does not establish a fault or wasted energy."
        )
    if estimated_appliance_consumption_kwh == 0 and actual_consumption_kwh > 0:
        explanation += " The percentage difference is unavailable because the appliance estimate is zero."

    return ConsumptionReconciliation(
        actual_consumption_kwh=round(actual_consumption_kwh, 3),
        estimated_appliance_consumption_kwh=round(estimated_appliance_consumption_kwh, 3),
        difference_units_kwh=round(difference, 3),
        percentage_difference=round(percentage, 2) if percentage is not None else None,
        appliance_calculation_source=appliance_calculation_source,
        appliance_breakdown=appliance_breakdown,
        explanation=explanation,
    )
