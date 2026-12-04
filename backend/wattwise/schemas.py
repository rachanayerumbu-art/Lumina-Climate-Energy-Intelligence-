from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AdditionalCharge(APIModel):
    name: str = Field(min_length=1, max_length=80)
    amount: float = Field(ge=0, allow_inf_nan=False)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Charge name cannot be blank")
        return value


class TariffSlab(APIModel):
    up_to_kwh: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    rate_per_kwh: float = Field(ge=0, allow_inf_nan=False)


class TariffConfig(APIModel):
    business_id: str = Field(min_length=1, max_length=100)
    currency: str = Field(default="INR", min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    tariff_type: Literal["flat", "slab"]
    flat_rate_per_kwh: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    slabs: list[TariffSlab] = Field(default_factory=list)
    fixed_monthly_charge: float = Field(default=0, ge=0, allow_inf_nan=False)
    additional_charges: list[AdditionalCharge] = Field(default_factory=list)
    surcharge_percent: float = Field(default=0, ge=0, le=100, allow_inf_nan=False)
    tax_percent: float = Field(default=0, ge=0, le=100, allow_inf_nan=False)

    @field_validator("business_id")
    @classmethod
    def trim_business_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Business ID cannot be blank")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def validate_rate_structure(self) -> TariffConfig:
        if self.tariff_type == "flat":
            if self.flat_rate_per_kwh is None:
                raise ValueError("flat_rate_per_kwh is required for a flat tariff")
            if self.slabs:
                raise ValueError("slabs must be empty for a flat tariff")
            return self

        if self.flat_rate_per_kwh is not None:
            raise ValueError("flat_rate_per_kwh must be omitted for a slab tariff")
        if not self.slabs:
            raise ValueError("At least one slab is required for a slab tariff")
        if self.slabs[-1].up_to_kwh is not None:
            raise ValueError("The final slab must have up_to_kwh set to null to cover all usage")
        previous_limit = 0.0
        for slab in self.slabs[:-1]:
            if slab.up_to_kwh is None or slab.up_to_kwh <= previous_limit:
                raise ValueError("Slab limits must be strictly increasing")
            previous_limit = slab.up_to_kwh
        return self


class ApplianceInput(APIModel):
    name: str = Field(min_length=1, max_length=100)
    quantity: int = Field(ge=0)
    power_w: float = Field(ge=0, allow_inf_nan=False)
    hours_per_day: float = Field(ge=0, le=24, allow_inf_nan=False)
    operating_days_per_month: float = Field(ge=0, le=31, allow_inf_nan=False)
    duty_cycle: float = Field(default=1, ge=0, le=1, allow_inf_nan=False)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Appliance name cannot be blank")
        return value


class MeterAnalysisEvidence(APIModel):
    measured_units_consumed_kwh: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    findings: list[str] = Field(default_factory=list, max_length=20)


class BillAnalysisRequest(APIModel):
    business_id: str = Field(min_length=1, max_length=100)
    billing_period: str = Field(min_length=1, max_length=100)
    actual_bill_amount: float = Field(ge=0, allow_inf_nan=False)
    units_consumed: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    previous_meter_reading: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    current_meter_reading: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    actual_fixed_charges: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    actual_other_charges: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    appliances: list[ApplianceInput] | None = None
    appliance_energy_kwh: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    meter_analysis: MeterAnalysisEvidence | None = None

    @field_validator("business_id", "billing_period")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This value cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_meter_and_appliance_sources(self) -> BillAnalysisRequest:
        if (
            self.previous_meter_reading is not None
            and self.current_meter_reading is not None
            and self.current_meter_reading < self.previous_meter_reading
        ):
            raise ValueError("Current meter reading cannot be less than previous meter reading")
        if self.appliances is not None and self.appliance_energy_kwh is not None:
            raise ValueError(
                "Provide appliances or appliance_energy_kwh, not both, to prevent double-counting"
            )
        return self


class ConsumptionReconciliationRequest(APIModel):
    business_id: str = Field(min_length=1, max_length=100)
    actual_units_consumed: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    appliances: list[ApplianceInput] | None = None
    appliance_energy_kwh: float | None = Field(default=None, ge=0, allow_inf_nan=False)

    @field_validator("business_id")
    @classmethod
    def trim_business_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Business ID cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_appliance_source(self) -> ConsumptionReconciliationRequest:
        if self.appliances is not None and self.appliance_energy_kwh is not None:
            raise ValueError(
                "Provide appliances or appliance_energy_kwh, not both, to prevent double-counting"
            )
        if self.appliances is None and self.appliance_energy_kwh is None:
            raise ValueError("Provide appliance data or precomputed appliance_energy_kwh")
        return self


class SlabBreakdown(APIModel):
    from_kwh: float
    to_kwh: float | None
    units_kwh: float
    rate_per_kwh: float
    amount: float


class TariffCalculation(APIModel):
    consumption_kwh: float
    energy_charge: float
    fixed_charge: float
    additional_charges_total: float
    surcharge_amount: float
    tax_amount: float
    subtotal_before_percent_charges: float
    estimated_bill_amount: float
    currency: str
    surcharge_percent: float
    tax_percent: float
    additional_charges: list[AdditionalCharge]
    method: str
    slab_breakdown: list[SlabBreakdown]
    assumptions: list[str]


class ConsumptionReconciliation(APIModel):
    actual_consumption_kwh: float | None
    estimated_appliance_consumption_kwh: float
    difference_units_kwh: float | None
    percentage_difference: float | None
    appliance_calculation_source: Literal["appliance_details", "external_energy_engine"]
    appliance_breakdown: list[dict[str, float | int | str]]
    explanation: str


class BillAnalysisResponse(APIModel):
    analysis_id: int
    business_id: str
    billing_period: str
    currency: str
    actual_bill_amount: float
    estimated_bill_amount: float | None
    difference_amount: float | None
    percentage_difference: float | None
    actual_consumption_kwh: float | None
    consumption_source: Literal["bill_units", "meter_readings", "meter_analysis", "missing"]
    bill_estimate_consumption_kwh: float | None
    bill_estimate_consumption_source: Literal[
        "bill_units", "meter_readings", "meter_analysis", "appliance_estimate", "missing"
    ]
    meter_reading_consumption_kwh: float | None
    actual_fixed_charges: float | None
    actual_other_charges: float | None
    tariff_calculation: TariffCalculation | None
    appliance_reconciliation: ConsumptionReconciliation | None
    meter_analysis_evidence: MeterAnalysisEvidence | None
    missing_information: list[str]
    warnings: list[str]
    discrepancy_explanation: str


class BillHistoryResponse(APIModel):
    business_id: str
    analyses: list[BillAnalysisResponse]


class ConsumptionReconciliationResponse(APIModel):
    business_id: str
    reconciliation: ConsumptionReconciliation
