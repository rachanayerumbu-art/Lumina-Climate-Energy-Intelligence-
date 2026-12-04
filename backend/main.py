import json
import sys
from pathlib import Path
from typing import Any, Optional

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from sqlalchemy.orm import Session

from backend import db_models
from backend.business_database import (
    Base as BusinessBase,
    engine as business_engine,
    get_db as get_business_db,
)
from backend.business_setup import get_business_energy_summary
from backend.core.config import (
    ALLOWED_ORIGINS,
    APP_NAME,
    APP_VERSION,
    DEBUG,
)
from backend.models import BusinessProfile
from backend.database import (
    check_database_connection,
    get_conn,
    init_db,
)
from backend.routers import meter, waste
from backend.services.optimizer import apply_tariff_config, simulate_optimization
from backend.services.recommendation_engine import rank_recommendations
from backend.ai.agent import (
    ask_energy_advisor,
    ask_recommendation_advisor,
)
from backend.wattwise.schemas import TariffConfig
from backend.wattwise.main import (
    MODULE_DIR as bill_detective_module_dir,
    app as bill_detective_app,
)


# --------------------------------------------------
# Common request validation
# --------------------------------------------------

class APIModel(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        allow_inf_nan=False,
    )


# --------------------------------------------------
# FastAPI application
# --------------------------------------------------

app = FastAPI(
    title=APP_NAME,
    description=(
        "Energy optimization, AI advisory, business setup, "
        "meter analysis, and explainable energy waste detection."
    ),
    version=APP_VERSION,
    debug=DEBUG,
)


# --------------------------------------------------
# CORS configuration
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# Existing team routers
# --------------------------------------------------

app.include_router(meter.router)
app.include_router(waste.router)


# --------------------------------------------------
# Optimization request models
# --------------------------------------------------

class Appliance(APIModel):
    name: str
    quantity: int = Field(ge=1)
    power_watts: float = Field(ge=0)
    hours_per_day: float = Field(ge=0, le=24)
    optimized_hours_per_day: Optional[float] = Field(
        default=None, ge=0, le=24
    )
    days_per_month: int = Field(default=30, ge=1, le=31)
    duty_cycle: float = Field(default=1.0, ge=0, le=1)
    is_essential: bool = False


class OptimizationRequest(APIModel):
    appliances: list[Appliance] = Field(min_length=1)
    tariff_per_kwh: Optional[float] = Field(default=None, ge=0)
    tariff_config: Optional[TariffConfig] = None
    business_id: Optional[str] = None
    investment_cost: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_tariff_source(self):
        if (self.tariff_per_kwh is None) == (self.tariff_config is None):
            raise ValueError("Provide either tariff_per_kwh or tariff_config.")
        if (
            self.tariff_config is not None
            and self.business_id is not None
            and self.tariff_config.business_id != self.business_id
        ):
            raise ValueError("The configured tariff must belong to the selected business.")
        return self


class AdvisorRequest(OptimizationRequest):
    question: str = Field(min_length=1, max_length=2000)
    context: Optional[dict[str, Any]] = None

    @field_validator("context")
    @classmethod
    def limit_context_size(cls, value):
        if value is not None and len(json.dumps(value, ensure_ascii=False)) > 12000:
            raise ValueError("Advisor context must be no larger than 12000 characters.")
        return value


class CandidateAction(APIModel):
    action_id: str
    appliance_name: str
    recommended_hours_per_day: float = Field(ge=0, le=24)
    investment_cost: float = Field(ge=0)
    title: str
    explanation: str
    safe_for_essential: bool = False


class RecommendationRequest(APIModel):
    appliances: list[Appliance] = Field(min_length=1)
    candidate_actions: list[CandidateAction] = Field(min_length=1)
    tariff_per_kwh: Optional[float] = Field(default=None, ge=0)
    tariff_config: Optional[TariffConfig] = None
    business_id: Optional[str] = None
    monthly_budget: float = Field(
        ge=0,
        description="Maximum upfront investment for proposed actions; distinct from the electricity budget.",
    )

    @model_validator(mode="after")
    def validate_tariff_source(self):
        if (self.tariff_per_kwh is None) == (self.tariff_config is None):
            raise ValueError("Provide either tariff_per_kwh or tariff_config.")
        if (
            self.tariff_config is not None
            and self.business_id is not None
            and self.tariff_config.business_id != self.business_id
        ):
            raise ValueError("The configured tariff must belong to the selected business.")
        return self


class RecommendationAdvisorRequest(RecommendationRequest):
    question: str = Field(min_length=1, max_length=2000)
    context: Optional[dict[str, Any]] = None

    @field_validator("context")
    @classmethod
    def limit_context_size(cls, value):
        if value is not None and len(json.dumps(value, ensure_ascii=False)) > 12000:
            raise ValueError("Advisor context must be no larger than 12000 characters.")
        return value


# --------------------------------------------------
# Home endpoint
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "message": "WattWise AI Energy Intelligence API is running",
        "status": "healthy",
    }


@app.get("/bill-detective", include_in_schema=False)
def bill_detective_dashboard() -> FileResponse:
    return FileResponse(
        bill_detective_module_dir / "static" / "index.html"
    )


# --------------------------------------------------
# Business Setup and Energy Summary
# --------------------------------------------------

@app.post("/energy/summary", tags=["business"])
def energy_summary(business: BusinessProfile):
    return get_business_energy_summary(business)


# --------------------------------------------------
# Save Business Profile
# --------------------------------------------------

@app.post("/business", tags=["business"])
def save_business(
    business: BusinessProfile,
    db: Session = Depends(get_business_db),
):
    db_business = db_models.Business(
        business_name=business.business_name,
        business_category=business.business_category,
        location=business.location,
        operating_hours_per_day=business.operating_hours_per_day,
        working_days_per_month=business.working_days_per_month,
        monthly_budget=business.monthly_budget,
    )

    db.add(db_business)
    db.flush()

    for appliance in business.appliances:
        db.add(
            db_models.Appliance(
                name=appliance.name,
                quantity=appliance.quantity,
                power_watts=appliance.power_watts,
                hours_per_day=appliance.hours_per_day,
                days_per_month=appliance.days_per_month,
                duty_cycle=appliance.duty_cycle,
                is_essential=appliance.is_essential,
                business_id=db_business.id,
            )
        )

    db.commit()
    db.refresh(db_business)

    return {
        "message": "Business saved successfully!",
        "business_id": db_business.id,
        "business_name": db_business.business_name,
        "appliances_saved": len(db_business.appliances),
    }


# --------------------------------------------------
# Retrieve Business Profile
# --------------------------------------------------

@app.get("/business/{business_id}", tags=["business"])
def get_business(
    business_id: int,
    db: Session = Depends(get_business_db),
):
    business = (
        db.query(db_models.Business)
        .filter(db_models.Business.id == business_id)
        .first()
    )

    if business is None:
        raise HTTPException(
            status_code=404,
            detail="Business not found",
        )

    return {
        "business_id": business.id,
        "business_name": business.business_name,
        "business_category": business.business_category,
        "location": business.location,
        "operating_hours_per_day": business.operating_hours_per_day,
        "working_days_per_month": business.working_days_per_month,
        "monthly_budget": business.monthly_budget,
        "appliances": [
            {
                "id": appliance.id,
                "name": appliance.name,
                "quantity": appliance.quantity,
                "power_watts": appliance.power_watts,
                "hours_per_day": appliance.hours_per_day,
                "days_per_month": appliance.days_per_month,
                "duty_cycle": appliance.duty_cycle,
                "is_essential": appliance.is_essential,
            }
            for appliance in business.appliances
        ],
    }


# --------------------------------------------------
# Existing team health endpoint
# --------------------------------------------------

@app.get("/api/health", tags=["system"], summary="Health check endpoint")
async def health():
    conn = get_conn()
    conn.execute("SELECT 1")
    conn.close()

    return {
        "status": "ok",
        "module": "wattwise_energy_intelligence",
        "database": "sqlite_ready",
    }


@app.get("/health", tags=["system"], summary="Application and database health")
def application_health():
    database_connected = check_database_connection()
    return JSONResponse(
        status_code=200 if database_connected else 503,
        content={
            "application": APP_NAME,
            "version": APP_VERSION,
            "status": "healthy" if database_connected else "degraded",
            "database": "connected" if database_connected else "disconnected",
        },
    )


# --------------------------------------------------
# Optimization simulation
# --------------------------------------------------

@app.post("/optimization/simulate")
def optimize(request: OptimizationRequest):
    try:
        appliances = [
            appliance.model_dump(exclude_none=True)
            for appliance in request.appliances
        ]

        results = simulate_optimization(
            appliances=appliances,
            tariff_per_kwh=request.tariff_per_kwh or 0,
            investment_cost=request.investment_cost,
        )
        if request.tariff_config is not None:
            results = apply_tariff_config(results, request.tariff_config)

        return {
            "status": "success",
            "results": results,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# --------------------------------------------------
# Budget-based recommendations
# --------------------------------------------------

@app.post("/optimization/recommendations")
def recommendations(request: RecommendationRequest):
    try:
        appliances = [
            appliance.model_dump(exclude_none=True)
            for appliance in request.appliances
        ]

        candidate_actions = [
            action.model_dump()
            for action in request.candidate_actions
        ]

        results = rank_recommendations(
            appliances=appliances,
            candidate_actions=candidate_actions,
            tariff_per_kwh=request.tariff_per_kwh or 0,
            monthly_budget=request.monthly_budget,
            tariff_config=request.tariff_config,
        )

        return {
            "status": "success",
            "results": results,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# --------------------------------------------------
# AI Energy Advisor
# --------------------------------------------------

@app.post("/advisor/ask")
def advisor(request: AdvisorRequest):
    try:
        appliances = [
            appliance.model_dump(exclude_none=True)
            for appliance in request.appliances
        ]

        verified_results = simulate_optimization(
            appliances=appliances,
            tariff_per_kwh=request.tariff_per_kwh or 0,
            investment_cost=request.investment_cost,
        )
        if request.tariff_config is not None:
            verified_results = apply_tariff_config(
                verified_results, request.tariff_config
            )

        response = ask_energy_advisor(
            question=request.question,
            calculation_results=verified_results,
            context=request.context,
        )

        return {
            "status": "success",
            "advisor": response,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# --------------------------------------------------
# AI Recommendation Advisor
# --------------------------------------------------

@app.post("/advisor/recommendations")
def recommendation_advisor(
    request: RecommendationAdvisorRequest,
):
    try:
        appliances = [
            appliance.model_dump(exclude_none=True)
            for appliance in request.appliances
        ]

        candidate_actions = [
            action.model_dump()
            for action in request.candidate_actions
        ]

        verified_results = rank_recommendations(
            appliances=appliances,
            candidate_actions=candidate_actions,
            tariff_per_kwh=request.tariff_per_kwh or 0,
            monthly_budget=request.monthly_budget,
            tariff_config=request.tariff_config,
        )

        response = ask_recommendation_advisor(
            question=request.question,
            recommendation_results=verified_results,
            context=request.context,
        )

        return {
            "status": "success",
            "advisor": response,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# --------------------------------------------------
# Initialize databases
# --------------------------------------------------

init_db()
BusinessBase.metadata.create_all(bind=business_engine)
app.mount(
    "/static",
    StaticFiles(directory=bill_detective_module_dir / "static"),
    name="bill-detective-static",
)
app.include_router(bill_detective_app.router)
