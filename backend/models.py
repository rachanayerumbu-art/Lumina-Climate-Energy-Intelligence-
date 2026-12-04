
from pydantic import BaseModel, Field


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
    appliances: list[Appliance] = Field(default_factory=list)
