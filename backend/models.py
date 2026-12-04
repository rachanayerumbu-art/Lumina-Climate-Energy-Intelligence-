from pydantic import BaseModel, Field
from typing import List, Optional, Literal, Dict, Any


class Reading(BaseModel):
    timestamp: str
    energy_kwh: float


class DataQualityIssue(BaseModel):
    row: Optional[int] = None
    issue: str
    severity: Literal["error", "warning"] = "error"
    value: Optional[Any] = None
    detail: str = ""
    excluded_from_analysis: bool = True


class UploadResponse(BaseModel):
    upload_id: int
    filename: str
    reading_type: str
    total_records: int
    valid_records: int
    invalid_records: int
    duplicate_records: int
    missing_readings: int
    missing_intervals: int = 0
    irregular_intervals: bool = False
    meter_resets: int = 0
    data_source: str = "uploaded"
    date_range: Optional[Dict[str, Optional[str]]] = None
    warnings: List[str]
    preview: List[Dict[str, Any]]
    data_quality: List[Dict[str, Any]]


class AnalyzeRequest(BaseModel):
    upload_id: int
    opening_time: str = Field(default="08:00", description="Business opening time in HH:MM format")
    closing_time: str = Field(default="22:00", description="Business closing time in HH:MM format")
    operating_days: List[str] = Field(
        default=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        description="Operating days (3-letter abbreviations: Mon..Sun)"
    )
    closed_days: List[str] = Field(
        default=["Sun"],
        description="Expected closed days (3-letter abbreviations: Mon..Sun)"
    )
    tariff_rate: Optional[float] = Field(
        default=None,
        description="Optional flat electricity tariff rate supplied by Bill Detective / Tariff module"
    )
    currency: str = Field(default="USD", description="Currency code for display when tariff is supplied")
    start_date: Optional[str] = Field(default=None, description="Optional inclusive filter start date (YYYY-MM-DD)")
    end_date: Optional[str] = Field(default=None, description="Optional inclusive filter end date (YYYY-MM-DD)")
    force_new_analysis: bool = Field(
        default=False,
        description="When false, reuses existing analysis for the same upload and configuration instead of creating duplicates"
    )


class ConsumptionSummary(BaseModel):
    upload_id: int
    analysis_id: Optional[int] = None
    total_kwh: float
    avg_per_interval: float
    peak_period: str
    lowest_period: str
    peak_timestamp: Optional[str] = None
    peak_timestamp_kwh: Optional[float] = None
    lowest_timestamp: Optional[str] = None
    lowest_timestamp_kwh: Optional[float] = None
    business_hours_avg: float
    after_hours_avg: float
    business_hours_total_kwh: float = 0.0
    after_hours_total_kwh: float = 0.0
    observed_days: int = 0
    valid_intervals_analyzed: int = 0
    date_range: Optional[Dict[str, Optional[str]]] = None
    data_source: str = "uploaded"


class WasteFinding(BaseModel):
    title: str
    category: str
    severity: Literal["low", "medium", "high", "critical"]
    description: str
    evidence: str
    detection_method: str
    recommendation: str
    energy_impact_kwh: Optional[float] = None
    cost_impact: Optional[float] = None
    estimated_monthly_cost: Optional[float] = None
    confidence: float
    evidence_quality: Literal["high", "medium", "low"] = "medium"
    measurement_basis: Optional[Dict[str, Any]] = None
    supporting_periods: List[str] = Field(default_factory=list)


class WasteReport(BaseModel):
    upload_id: Optional[int] = None
    analysis_id: Optional[int] = None
    findings: List[WasteFinding]
    after_hours_kwh: float
    estimated_essential_baseline_kwh: float = 0.0
    estimated_avoidable_after_hours_kwh: float = 0.0
    anomaly_count: int
    limitations: List[str] = Field(default_factory=list)
    summary: str


class Appliance(BaseModel):
    name: str
    quantity: int = Field(gt=0)
    power_watts: float = Field(gt=0)
    hours_per_day: float = Field(ge=0, le=24)
    days_per_month: int = Field(ge=1, le=31)
    duty_cycle: float = Field(default=1.0, ge=0, le=1)
    is_essential: bool = True


class BusinessProfile(BaseModel):
    business_name: str
    business_category: str
    location: str
    operating_hours_per_day: float = Field(ge=0, le=24)
    working_days_per_month: int = Field(ge=1, le=31)
    monthly_budget: float = Field(gt=0)
    appliances: List[Appliance] = Field(default_factory=list)
