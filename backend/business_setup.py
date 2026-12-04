
if __package__:
    from .models import Appliance, BusinessProfile
    from .energy_calculator import (
        calculate_appliance_energy,
        calculate_total_energy
    )
else:
    from models import Appliance, BusinessProfile
    from energy_calculator import (
        calculate_appliance_energy,
        calculate_total_energy
    )


def create_business(data: dict) -> BusinessProfile:
    return BusinessProfile(**data)


def add_appliance(
    business: BusinessProfile,
    appliance: Appliance
) -> BusinessProfile:
    business.appliances.append(appliance)
    return business


def remove_appliance(
    business: BusinessProfile,
    appliance_name: str
) -> BusinessProfile:
    business.appliances = [
        appliance
        for appliance in business.appliances
        if appliance.name.lower() != appliance_name.lower()
    ]
    return business


def update_appliance(
    business: BusinessProfile,
    appliance_name: str,
    updated_data: dict
) -> BusinessProfile:
    for index, appliance in enumerate(business.appliances):
        if appliance.name.lower() == appliance_name.lower():
            updated_data = {
                **appliance.model_dump(),
                **updated_data
            }
            business.appliances[index] = Appliance(**updated_data)
            return business

    raise ValueError(f"Appliance '{appliance_name}' not found")


def get_business_energy_summary(business: BusinessProfile) -> dict:
    appliance_breakdown = []

    for appliance in business.appliances:
        energy = calculate_appliance_energy(appliance)

        appliance_breakdown.append({
            "appliance_name": appliance.name,
            "quantity": appliance.quantity,
            "monthly_energy_kwh": energy
        })

    return {
        "business_name": business.business_name,
        "total_monthly_energy_kwh": calculate_total_energy(
            business.appliances
        ),
        "appliance_breakdown": appliance_breakdown
    }
