from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database import engine, Base, get_db
import db_models

from models import BusinessProfile
from business_setup import get_business_energy_summary


app = FastAPI(
    title="WattWise AI",
    description="AI-powered energy management for small businesses",
    version="1.0.0"
)
Base.metadata.create_all(bind=engine)


# Allow our React frontend to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "WittWise API is running!"
    }


@app.post("/energy/summary")
def energy_summary(business: BusinessProfile):
    return get_business_energy_summary(business)
@app.post("/business")
def save_business(
    business: BusinessProfile,
    db: Session = Depends(get_db)
):
    db_business = db_models.Business(
        business_name=business.business_name,
        business_category=business.business_category,
        location=business.location,
        operating_hours_per_day=business.operating_hours_per_day,
        working_days_per_month=business.working_days_per_month,
        monthly_budget=business.monthly_budget
    )

    db.add(db_business)
    db.flush()

    for appliance in business.appliances:
        db_appliance = db_models.Appliance(
            name=appliance.name,
            quantity=appliance.quantity,
            power_watts=appliance.power_watts,
            hours_per_day=appliance.hours_per_day,
            days_per_month=appliance.days_per_month,
            duty_cycle=appliance.duty_cycle,
            is_essential=appliance.is_essential,
            business_id=db_business.id
        )

        db.add(db_appliance)

    db.commit()
    db.refresh(db_business)

    return {
        "message": "Business saved successfully!",
        "business_id": db_business.id,
        "business_name": db_business.business_name,
        "appliances_saved": len(db_business.appliances)
    }
@app.get("/business/{business_id}")
def get_business(
    business_id: int,
    db: Session = Depends(get_db)
):
    business = db.query(db_models.Business).filter(
        db_models.Business.id == business_id
    ).first()

    if business is None:
        raise HTTPException(
            status_code=404,
            detail="Business not found"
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
                "is_essential": appliance.is_essential
            }
            for appliance in business.appliances
        ]
    }