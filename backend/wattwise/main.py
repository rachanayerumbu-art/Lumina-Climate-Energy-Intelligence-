from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .calculations import calculate_appliances, calculate_tariff, reconcile_consumption
from .database import connect, initialize_database
from .schemas import (
    BillAnalysisRequest,
    BillAnalysisResponse,
    BillHistoryResponse,
    ConsumptionReconciliationRequest,
    ConsumptionReconciliationResponse,
    TariffConfig,
)


MODULE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = MODULE_DIR.parent / "data" / "wattwise.sqlite3"


def create_app(database_path: str | Path | None = None) -> FastAPI:
    db_path = Path(database_path or os.environ.get("WATTWISE_DATABASE_PATH", DEFAULT_DATABASE))
    initialize_database(db_path)
    application = FastAPI(
        title="Energy intelligence for shops and small enterprises",
        description="Business-specific electricity tariff management and transparent bill reconciliation.",
        version="1.0.0",
    )
    application.mount("/static", StaticFiles(directory=MODULE_DIR / "static"), name="static")

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(MODULE_DIR / "static" / "index.html")

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.post("/tariff/configure", response_model=TariffConfig)
    def configure_tariff(config: TariffConfig) -> TariffConfig:
        with connect(db_path) as connection:
            connection.execute(
                """
                INSERT INTO tariffs (business_id, config_json, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(business_id) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (config.business_id, config.model_dump_json()),
            )
        return config

    @application.get("/tariff/configure", response_model=TariffConfig)
    def get_tariff(business_id: str = Query(min_length=1, max_length=100)) -> TariffConfig:
        with connect(db_path) as connection:
            row = connection.execute(
                "SELECT config_json FROM tariffs WHERE business_id = ?", (business_id.strip(),)
            ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=404,
                detail=f"No tariff is configured for business '{business_id}'. Configure one before analyzing bills.",
            )
        return TariffConfig.model_validate_json(row["config_json"])

    @application.post("/bill/analyze", response_model=BillAnalysisResponse)
    def analyze_bill(request: BillAnalysisRequest) -> BillAnalysisResponse:
        with connect(db_path) as connection:
            tariff_row = connection.execute(
                "SELECT config_json FROM tariffs WHERE business_id = ?", (request.business_id,)
            ).fetchone()
        if tariff_row is None:
            raise HTTPException(
                status_code=404,
                detail=f"No tariff is configured for business '{request.business_id}'. Configure one before analyzing bills.",
            )
        tariff = TariffConfig.model_validate_json(tariff_row["config_json"])

        appliance_estimate: float | None = None
        appliance_breakdown: list[dict[str, Any]] = []
        appliance_source: str | None = None
        if request.appliances is not None:
            appliance_estimate, appliance_breakdown = calculate_appliances(request.appliances)
            appliance_source = "appliance_details"
        elif request.appliance_energy_kwh is not None:
            appliance_estimate = request.appliance_energy_kwh
            appliance_source = "external_energy_engine"

        meter_reading_units = None
        if request.previous_meter_reading is not None and request.current_meter_reading is not None:
            meter_reading_units = round(
                request.current_meter_reading - request.previous_meter_reading, 3
            )

        if request.units_consumed is not None:
            actual_consumption = request.units_consumed
            consumption_source = "bill_units"
        elif meter_reading_units is not None:
            actual_consumption = meter_reading_units
            consumption_source = "meter_readings"
        elif (
            request.meter_analysis is not None
            and request.meter_analysis.measured_units_consumed_kwh is not None
        ):
            actual_consumption = request.meter_analysis.measured_units_consumed_kwh
            consumption_source = "meter_analysis"
        else:
            actual_consumption = None
            consumption_source = "missing"

        estimate_consumption = actual_consumption
        estimate_source = consumption_source
        if estimate_consumption is None and appliance_estimate is not None:
            estimate_consumption = appliance_estimate
            estimate_source = "appliance_estimate"

        tariff_calculation = (
            calculate_tariff(estimate_consumption, tariff)
            if estimate_consumption is not None
            else None
        )
        estimated_bill = (
            tariff_calculation.estimated_bill_amount if tariff_calculation is not None else None
        )
        difference = (
            round(request.actual_bill_amount - estimated_bill, 2)
            if estimated_bill is not None
            else None
        )
        percentage_difference = (
            round(difference / estimated_bill * 100, 2)
            if difference is not None and estimated_bill is not None and estimated_bill != 0
            else None
        )

        missing_information: list[str] = []
        warnings: list[str] = []
        if estimate_consumption is None:
            missing_information.append(
                "Consumption in kWh, both meter readings, or an appliance energy estimate is needed to estimate the bill."
            )
        elif actual_consumption is None:
            missing_information.append(
                "Billed or meter-measured consumption was not supplied; the bill estimate uses appliance-estimated consumption instead."
            )
        if request.previous_meter_reading is None or request.current_meter_reading is None:
            missing_information.append(
                "Both meter readings were not supplied, so a meter-reading cross-check is unavailable."
            )
        if request.actual_fixed_charges is None:
            missing_information.append(
                "Actual fixed charges were not supplied; only the configured tariff fixed charge is included in the estimate."
            )
        if request.actual_other_charges is None:
            missing_information.append(
                "Actual other bill charges were not supplied; only configured additional charges, tax, and surcharge are included in the estimate."
            )
        if request.units_consumed is not None and meter_reading_units is not None:
            if abs(request.units_consumed - meter_reading_units) > 0.5:
                warnings.append(
                    "Entered billed units differ from the meter-reading difference. Billed units were used for the bill estimate; verify the bill period and readings."
                )
        if request.meter_analysis is not None:
            if request.meter_analysis.findings:
                warnings.append(
                    "Meter-analysis findings are supporting evidence only; they do not independently establish a billing error."
                )
            meter_units = request.meter_analysis.measured_units_consumed_kwh
            comparison_units = (
                request.units_consumed
                if request.units_consumed is not None
                else meter_reading_units
            )
            if (
                meter_units is not None
                and comparison_units is not None
                and abs(meter_units - comparison_units) > 0.5
            ):
                warnings.append(
                    "Meter-analysis units differ from the bill or meter-reading consumption. Verify that sources cover the same billing dates."
                )
        if estimated_bill == 0:
            warnings.append(
                "The estimated bill is zero, so percentage difference is unavailable."
            )

        if estimated_bill is None:
            discrepancy_explanation = (
                "A bill estimate could not be calculated because no usable consumption estimate was supplied. "
                "Enter billed units, both meter readings, or appliance energy data."
            )
        elif difference is None:
            discrepancy_explanation = "An estimated bill is available, but the actual bill amount is required for comparison."
        elif estimated_bill == 0:
            discrepancy_explanation = (
                f"The estimated bill is {tariff.currency} 0.00 and the actual bill is "
                f"{tariff.currency} {request.actual_bill_amount:.2f}. The absolute difference is "
                f"{tariff.currency} {difference:.2f}; a percentage cannot be calculated from a zero estimate. "
                "Check whether fixed charges, taxes, or other bill items are included in the tariff."
            )
        elif abs(difference) < 0.01:
            discrepancy_explanation = (
                "The actual and estimated bill amounts are approximately aligned for the configured tariff and supplied consumption."
            )
        else:
            direction = "higher" if difference > 0 else "lower"
            discrepancy_explanation = (
                f"The actual bill is {tariff.currency} {abs(difference):.2f} ({abs(percentage_difference or 0):.2f}%) "
                f"{direction} than the estimate. Taxes, surcharges, billing-period differences, meter adjustments, "
                "rounding, and unconfigured charges may explain the gap; a difference alone does not prove a billing error."
            )

        appliance_reconciliation = None
        if appliance_estimate is not None and appliance_source is not None:
            appliance_reconciliation = reconcile_consumption(
                actual_consumption,
                appliance_estimate,
                appliance_source,
                appliance_breakdown,
            )

        result = BillAnalysisResponse(
            analysis_id=0,
            business_id=request.business_id,
            billing_period=request.billing_period,
            currency=tariff.currency,
            actual_bill_amount=request.actual_bill_amount,
            estimated_bill_amount=estimated_bill,
            difference_amount=difference,
            percentage_difference=percentage_difference,
            actual_consumption_kwh=actual_consumption,
            consumption_source=consumption_source,
            bill_estimate_consumption_kwh=estimate_consumption,
            bill_estimate_consumption_source=estimate_source,
            meter_reading_consumption_kwh=meter_reading_units,
            actual_fixed_charges=request.actual_fixed_charges,
            actual_other_charges=request.actual_other_charges,
            tariff_calculation=tariff_calculation,
            appliance_reconciliation=appliance_reconciliation,
            meter_analysis_evidence=request.meter_analysis,
            missing_information=missing_information,
            warnings=warnings,
            discrepancy_explanation=discrepancy_explanation,
        )
        with connect(db_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO bill_analyses
                    (business_id, billing_period, request_json, result_json)
                VALUES (?, ?, ?, ?)
                """,
                (
                    request.business_id,
                    request.billing_period,
                    request.model_dump_json(),
                    result.model_dump_json(),
                ),
            )
            result = result.model_copy(update={"analysis_id": cursor.lastrowid})
            connection.execute(
                "UPDATE bill_analyses SET result_json = ? WHERE id = ?",
                (result.model_dump_json(), cursor.lastrowid),
            )
        return result

    @application.post(
        "/bill/reconcile", response_model=ConsumptionReconciliationResponse
    )
    def reconcile_bill(
        request: ConsumptionReconciliationRequest,
    ) -> ConsumptionReconciliationResponse:
        if request.appliances is not None:
            estimated, breakdown = calculate_appliances(request.appliances)
            source = "appliance_details"
        else:
            estimated = request.appliance_energy_kwh or 0
            breakdown = []
            source = "external_energy_engine"
        return ConsumptionReconciliationResponse(
            business_id=request.business_id,
            reconciliation=reconcile_consumption(
                request.actual_units_consumed, estimated, source, breakdown
            ),
        )

    @application.get("/bill/history", response_model=BillHistoryResponse)
    def bill_history(
        business_id: str = Query(min_length=1, max_length=100),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> BillHistoryResponse:
        with connect(db_path) as connection:
            rows = connection.execute(
                """
                SELECT result_json FROM bill_analyses
                WHERE business_id = ?
                ORDER BY id DESC LIMIT ?
                """,
                (business_id.strip(), limit),
            ).fetchall()
        return BillHistoryResponse(
            business_id=business_id.strip(),
            analyses=[json.loads(row["result_json"]) for row in rows],
        )

    return application


app = create_app()
