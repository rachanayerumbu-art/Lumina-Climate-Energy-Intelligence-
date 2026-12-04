from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend import db_models
from backend.business_database import (
    Base as BusinessBase,
    engine as business_engine,
    get_db as get_business_db,
)
from backend.business_setup import get_business_energy_summary
from backend.database import init_db, get_conn
from backend.models import BusinessProfile
from backend.routers import meter, waste

app = FastAPI(
    title="WattWise AI – Meter Analysis & Waste Detection API",
    description=(
        "Rachitha's module for WattWise AI: CSV meter ingestion, data-quality validation, "
        "consumption pattern analysis, and explainable rule-based energy waste detection."
    ),
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meter.router)
app.include_router(waste.router)


@app.post("/energy/summary", tags=["business"])
def energy_summary(business: BusinessProfile):
    return get_business_energy_summary(business)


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
        raise HTTPException(status_code=404, detail="Business not found")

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


@app.get("/api/health", tags=["system"], summary="Health check endpoint")
async def health():
    conn = get_conn()
    conn.execute("SELECT 1")
    conn.close()
    return {"status": "ok", "module": "meter_analysis_and_waste_detection", "database": "sqlite_ready"}


init_db()
BusinessBase.metadata.create_all(bind=business_engine)
