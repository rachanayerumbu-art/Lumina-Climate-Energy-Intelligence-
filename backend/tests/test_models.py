
from models import Appliance, BusinessProfile


def test_appliance_validation():
    appliance = Appliance(
        name="Refrigerator",
        quantity=2,
        power_watts=250,
        hours_per_day=24,
        days_per_month=30,
        duty_cycle=0.5
    )

    assert appliance.name == "Refrigerator"
    assert appliance.quantity == 2
    assert appliance.duty_cycle == 0.5


def test_business_profile_validation():
    business = BusinessProfile(
        business_name="Demo Grocery Shop",
        business_category="Grocery",
        location="Mangaluru",
        operating_hours_per_day=12,
        working_days_per_month=30,
        monthly_budget=8000
    )

    assert business.business_name == "Demo Grocery Shop"
    assert business.monthly_budget == 8000
    assert business.appliances == []
