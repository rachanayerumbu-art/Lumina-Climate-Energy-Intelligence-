
from models import Appliance
from energy_calculator import (
    calculate_appliance_energy,
    calculate_total_energy
)


def test_appliance_energy_calculation():
    refrigerator = Appliance(
        name="Refrigerator",
        quantity=2,
        power_watts=250,
        hours_per_day=24,
        days_per_month=30,
        duty_cycle=0.5
    )

    assert calculate_appliance_energy(refrigerator) == 180.0


def test_total_energy_calculation():
    appliances = [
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
        )
    ]

    assert calculate_total_energy(appliances) == 540.0
