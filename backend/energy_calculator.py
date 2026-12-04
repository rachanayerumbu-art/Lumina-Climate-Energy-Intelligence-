
if __package__:
    from .models import Appliance
else:
    from models import Appliance


def calculate_appliance_energy(appliance: Appliance) -> float:
    """
    Calculate monthly electricity consumption in kWh.
    """

    energy = (
        appliance.power_watts
        * appliance.quantity
        * appliance.hours_per_day
        * appliance.days_per_month
        * appliance.duty_cycle
    ) / 1000

    return round(energy, 2)


def calculate_total_energy(appliances: list[Appliance]) -> float:
    """
    Calculate total monthly electricity consumption
    for all appliances.
    """

    total = sum(
        calculate_appliance_energy(appliance)
        for appliance in appliances
    )

    return round(total, 2)
