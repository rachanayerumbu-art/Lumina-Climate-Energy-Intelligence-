
from models import Appliance, BusinessProfile
from energy_calculator import calculate_total_energy

shop = BusinessProfile(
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
        ),
        Appliance(
            name="AC",
            quantity=1,
            power_watts=1500,
            hours_per_day=8,
            days_per_month=30
        ),
        Appliance(
            name="LED",
            quantity=6,
            power_watts=20,
            hours_per_day=12,
            days_per_month=30
        ),
        Appliance(
            name="Fan",
            quantity=3,
            power_watts=75,
            hours_per_day=10,
            days_per_month=30
        )
    ]
)

total = calculate_total_energy(shop.appliances)

print("Business:", shop.business_name)
print("Category:", shop.business_category)
print("Number of appliance types:", len(shop.appliances))
print("Total monthly consumption:", total, "kWh")

print("\nBusiness profile validation successful!")
