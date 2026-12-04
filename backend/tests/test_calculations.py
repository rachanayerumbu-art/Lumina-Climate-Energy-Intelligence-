import unittest

from wattwise.calculations import calculate_appliances, calculate_tariff, reconcile_consumption
from wattwise.schemas import ApplianceInput, TariffConfig


class TariffCalculationTests(unittest.TestCase):
    def test_flat_tariff(self):
        tariff = TariffConfig(
            business_id="corner-grocery",
            tariff_type="flat",
            flat_rate_per_kwh=6.25,
        )

        result = calculate_tariff(120, tariff)

        self.assertEqual(result.energy_charge, 750)
        self.assertEqual(result.estimated_bill_amount, 750)
        self.assertEqual(result.slab_breakdown[0].units_kwh, 120)

    def test_progressive_slab_tariff(self):
        tariff = TariffConfig(
            business_id="corner-grocery",
            tariff_type="slab",
            slabs=[
                {"up_to_kwh": 50, "rate_per_kwh": 5},
                {"up_to_kwh": 150, "rate_per_kwh": 8},
                {"up_to_kwh": None, "rate_per_kwh": 10},
            ],
        )

        result = calculate_tariff(120, tariff)

        self.assertEqual(result.energy_charge, 810)
        self.assertEqual([slab.units_kwh for slab in result.slab_breakdown], [50, 70, 0])
        self.assertEqual([slab.amount for slab in result.slab_breakdown], [250, 560, 0])

    def test_fixed_additional_surcharge_and_tax_charges(self):
        tariff = TariffConfig(
            business_id="corner-grocery",
            tariff_type="flat",
            flat_rate_per_kwh=2,
            fixed_monthly_charge=50,
            additional_charges=[{"name": "Meter fee", "amount": 20}],
            surcharge_percent=10,
            tax_percent=5,
        )

        result = calculate_tariff(100, tariff)

        self.assertEqual(result.subtotal_before_percent_charges, 270)
        self.assertEqual(result.surcharge_amount, 27)
        self.assertEqual(result.tax_amount, 13.5)
        self.assertEqual(result.estimated_bill_amount, 310.5)

    def test_zero_consumption_still_applies_fixed_charge(self):
        tariff = TariffConfig(
            business_id="corner-grocery",
            tariff_type="flat",
            flat_rate_per_kwh=6,
            fixed_monthly_charge=25,
        )

        result = calculate_tariff(0, tariff)

        self.assertEqual(result.energy_charge, 0)
        self.assertEqual(result.estimated_bill_amount, 25)


class ApplianceCalculationTests(unittest.TestCase):
    def test_appliance_energy_and_reconciliation(self):
        appliances = [
            ApplianceInput(
                name="Display chiller",
                quantity=1,
                power_w=400,
                hours_per_day=10,
                operating_days_per_month=30,
                duty_cycle=0.5,
            )
        ]

        estimated, breakdown = calculate_appliances(appliances)
        result = reconcile_consumption(75, estimated, "appliance_details", breakdown)

        self.assertEqual(estimated, 60)
        self.assertEqual(result.difference_units_kwh, 15)
        self.assertEqual(result.percentage_difference, 25)
        self.assertIn("does not establish a fault", result.explanation)

    def test_zero_appliance_estimate_has_no_percentage(self):
        result = reconcile_consumption(10, 0, "external_energy_engine", [])

        self.assertIsNone(result.percentage_difference)
        self.assertIn("zero", result.explanation)


if __name__ == "__main__":
    unittest.main()
