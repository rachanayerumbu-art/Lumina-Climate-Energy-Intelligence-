
from models import Appliance, BusinessProfile
from business_setup import (
    add_appliance,
    remove_appliance,
    update_appliance,
    get_business_energy_summary
)


def test_business_setup_operations():

    business = BusinessProfile(
        business_name="Demo Grocery Shop",
        business_category="Grocery",
        location="Mangaluru",
        operating_hours_per_day=12,
        working_days_per_month=30,
        monthly_budget=8000,
        appliances=[
            Appliance(
                name="Refrigerator",
                quantity=2,
                power_watts=250,
                hours_per_day=24,
                days_per_month=30,
                duty_cycle=0.5
            )
        ]
    )

    # Add appliance
    ac = Appliance(
        name="AC",
        quantity=1,
        power_watts=1500,
        hours_per_day=8,
        days_per_month=30
    )

    add_appliance(business, ac)
    assert len(business.appliances) == 2

    # Update appliance
    update_appliance(business, "AC", {"hours_per_day": 6})
    assert business.appliances[1].hours_per_day == 6

    # Remove appliance
    remove_appliance(business, "AC")
    assert len(business.appliances) == 1

    # Check energy summary
    summary = get_business_energy_summary(business)

    assert summary["total_monthly_energy_kwh"] == 180.0
    assert len(summary["appliance_breakdown"]) == 1
