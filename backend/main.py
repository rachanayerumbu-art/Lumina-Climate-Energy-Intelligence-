
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from backend.database import init_db, get_conn
from backend.routers import meter, waste

from backend.services.optimizer import simulate_optimization
from backend.services.recommendation_engine import rank_recommendations

from backend.ai.agent import (
    ask_energy_advisor,
    ask_recommendation_advisor,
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
    title="WattWise AI - Energy Intelligence API",
    description=(
        "Energy optimization, AI advisory, meter analysis, "
        "and explainable energy waste detection."
    ),
    version="2.0.0",
)


# --------------------------------------------------
# CORS configuration
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
    tariff_per_kwh: float = Field(ge=0)
    investment_cost: float = Field(default=0, ge=0)


class AdvisorRequest(OptimizationRequest):
    question: str = Field(min_length=1, max_length=2000)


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
    tariff_per_kwh: float = Field(ge=0)
    monthly_budget: float = Field(ge=0)


class RecommendationAdvisorRequest(RecommendationRequest):
    question: str = Field(min_length=1, max_length=2000)


# --------------------------------------------------
# Home endpoint
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "WattWise AI Energy Intelligence API is running",
        "status": "healthy",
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
            tariff_per_kwh=request.tariff_per_kwh,
            investment_cost=request.investment_cost,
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
            tariff_per_kwh=request.tariff_per_kwh,
            monthly_budget=request.monthly_budget,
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
            tariff_per_kwh=request.tariff_per_kwh,
            investment_cost=request.investment_cost,
        )

        response = ask_energy_advisor(
            question=request.question,
            calculation_results=verified_results,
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
            tariff_per_kwh=request.tariff_per_kwh,
            monthly_budget=request.monthly_budget,
        )

        response = ask_recommendation_advisor(
            question=request.question,
            recommendation_results=verified_results,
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
# Initialize existing SQLite database
# --------------------------------------------------

init_db()
