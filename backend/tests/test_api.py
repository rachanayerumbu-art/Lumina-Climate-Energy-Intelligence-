import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from wattwise.main import create_app


class BillDetectiveAPITests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database_path = Path(self.temp_dir.name) / "test.sqlite3"
        self.client = TestClient(create_app(database_path))

    def tearDown(self):
        self.client.close()
        self.temp_dir.cleanup()

    def save_flat_tariff(self, business_id="corner-grocery"):
        return self.client.post(
            "/tariff/configure",
            json={
                "business_id": business_id,
                "tariff_type": "flat",
                "flat_rate_per_kwh": 6,
                "fixed_monthly_charge": 30,
                "additional_charges": [{"name": "Meter fee", "amount": 10}],
            },
        )

    def test_tariff_configuration_is_saved_per_business(self):
        response = self.save_flat_tariff()
        second_business = self.client.post(
            "/tariff/configure",
            json={
                "business_id": "nearby-cafe",
                "tariff_type": "flat",
                "flat_rate_per_kwh": 9,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(second_business.status_code, 200)
        self.assertEqual(response.json()["currency"], "INR")
        self.assertEqual(
            self.client.get("/tariff/configure?business_id=corner-grocery").json()[
                "flat_rate_per_kwh"
            ],
            6,
        )
        self.assertEqual(
            self.client.get("/tariff/configure?business_id=nearby-cafe").json()[
                "flat_rate_per_kwh"
            ],
            9,
        )
        self.assertEqual(
            self.client.get("/tariff/configure?business_id=another-shop").status_code,
            404,
        )

    def test_missing_tariff_has_clear_error(self):
        response = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "unconfigured-shop",
                "billing_period": "Nov 2026",
                "actual_bill_amount": 1200,
                "units_consumed": 150,
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertIn("No tariff is configured", response.json()["detail"])

    def test_bill_analysis_uses_units_and_persists_history(self):
        self.save_flat_tariff()
        response = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "corner-grocery",
                "billing_period": "Nov 2026",
                "actual_bill_amount": 1000,
                "units_consumed": 100,
                "actual_fixed_charges": 30,
                "actual_other_charges": 10,
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["actual_consumption_kwh"], 100)
        self.assertEqual(result["estimated_bill_amount"], 640)
        self.assertEqual(result["difference_amount"], 360)
        self.assertEqual(result["percentage_difference"], 56.25)
        self.assertEqual(result["consumption_source"], "bill_units")
        self.assertIn("does not prove a billing error", result["discrepancy_explanation"])

        history = self.client.get("/bill/history?business_id=corner-grocery")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json()["analyses"]), 1)
        self.assertEqual(
            history.json()["analyses"][0]["analysis_id"], result["analysis_id"]
        )

    def test_readings_and_meter_analysis_are_used_when_bill_units_missing(self):
        self.save_flat_tariff()
        response = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "corner-grocery",
                "billing_period": "Oct 2026",
                "actual_bill_amount": 500,
                "previous_meter_reading": 3200,
                "current_meter_reading": 3270,
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["actual_consumption_kwh"], 70)
        self.assertEqual(response.json()["consumption_source"], "meter_readings")

    def test_meter_analysis_mismatch_is_reported_as_supporting_evidence(self):
        self.save_flat_tariff()
        response = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "corner-grocery",
                "billing_period": "Dec 2026",
                "actual_bill_amount": 500,
                "units_consumed": 70,
                "meter_analysis": {
                    "measured_units_consumed_kwh": 82,
                    "findings": ["Interval meter export"],
                },
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["consumption_source"], "bill_units")
        self.assertTrue(
            any("Meter-analysis units differ" in warning for warning in response.json()["warnings"])
        )

    def test_appliance_energy_can_estimate_a_bill_without_measured_units(self):
        self.save_flat_tariff()
        response = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "corner-grocery",
                "billing_period": "Jun 2026",
                "actual_bill_amount": 1000,
                "appliance_energy_kwh": 60,
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertIsNone(result["actual_consumption_kwh"])
        self.assertEqual(result["bill_estimate_consumption_source"], "appliance_estimate")
        self.assertEqual(result["estimated_bill_amount"], 400)
        self.assertIsNone(result["appliance_reconciliation"]["difference_units_kwh"])

    def test_missing_consumption_and_zero_estimated_bill_are_safe(self):
        self.client.post(
            "/tariff/configure",
            json={
                "business_id": "zero-shop",
                "tariff_type": "flat",
                "flat_rate_per_kwh": 0,
            },
        )
        missing = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "zero-shop",
                "billing_period": "Sep 2026",
                "actual_bill_amount": 0,
            },
        )
        self.assertIsNone(missing.json()["estimated_bill_amount"])
        self.assertIsNone(missing.json()["difference_amount"])
        self.assertIn("Consumption in kWh", missing.json()["missing_information"][0])

        zero = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "zero-shop",
                "billing_period": "Aug 2026",
                "actual_bill_amount": 20,
                "units_consumed": 0,
            },
        )
        self.assertEqual(zero.json()["estimated_bill_amount"], 0)
        self.assertEqual(zero.json()["difference_amount"], 20)
        self.assertIsNone(zero.json()["percentage_difference"])

    def test_appliance_energy_reconciliation_and_double_count_guard(self):
        self.save_flat_tariff()
        request = {
            "business_id": "corner-grocery",
            "billing_period": "Jul 2026",
            "actual_bill_amount": 1000,
            "units_consumed": 75,
            "appliances": [
                {
                    "name": "Display chiller",
                    "quantity": 1,
                    "power_w": 400,
                    "hours_per_day": 10,
                    "operating_days_per_month": 30,
                    "duty_cycle": 0.5,
                }
            ],
        }
        response = self.client.post("/bill/analyze", json=request)
        self.assertEqual(response.status_code, 200, response.text)
        reconciliation = response.json()["appliance_reconciliation"]
        self.assertEqual(reconciliation["estimated_appliance_consumption_kwh"], 60)
        self.assertEqual(reconciliation["difference_units_kwh"], 15)
        self.assertEqual(reconciliation["percentage_difference"], 25)

        request["appliance_energy_kwh"] = 60
        self.assertEqual(self.client.post("/bill/analyze", json=request).status_code, 422)

    def test_external_engine_reconciliation_endpoint(self):
        response = self.client.post(
            "/bill/reconcile",
            json={
                "business_id": "corner-grocery",
                "actual_units_consumed": 75,
                "appliance_energy_kwh": 60,
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        reconciliation = response.json()["reconciliation"]
        self.assertEqual(reconciliation["appliance_calculation_source"], "external_energy_engine")
        self.assertEqual(reconciliation["difference_units_kwh"], 15)
        self.assertEqual(reconciliation["appliance_breakdown"], [])

    def test_invalid_tariffs_and_bill_inputs_return_validation_errors(self):
        invalid_slab = self.client.post(
            "/tariff/configure",
            json={
                "business_id": "bad-shop",
                "tariff_type": "slab",
                "slabs": [
                    {"up_to_kwh": 100, "rate_per_kwh": 5},
                    {"up_to_kwh": 50, "rate_per_kwh": 8},
                    {"up_to_kwh": None, "rate_per_kwh": 10},
                ],
            },
        )
        self.assertEqual(invalid_slab.status_code, 422)
        self.assertIn("strictly increasing", invalid_slab.text)

        self.save_flat_tariff()
        invalid_readings = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "corner-grocery",
                "billing_period": "May 2026",
                "actual_bill_amount": 500,
                "previous_meter_reading": 120,
                "current_meter_reading": 100,
            },
        )
        self.assertEqual(invalid_readings.status_code, 422)

    def test_invalid_appliance_and_unknown_fields_are_rejected(self):
        self.save_flat_tariff()
        invalid = self.client.post(
            "/bill/analyze",
            json={
                "business_id": "corner-grocery",
                "billing_period": "Apr 2026",
                "actual_bill_amount": 500,
                "units_consumed": 10,
                "appliances": [
                    {
                        "name": "Freezer",
                        "quantity": 1,
                        "power_w": 100,
                        "hours_per_day": 25,
                        "operating_days_per_month": 30,
                    }
                ],
            },
        )
        self.assertEqual(invalid.status_code, 422)

        unknown = self.client.post(
            "/tariff/configure",
            json={
                "business_id": "extra-field-shop",
                "tariff_type": "flat",
                "flat_rate_per_kwh": 5,
                "unrecognized_value": True,
            },
        )
        self.assertEqual(unknown.status_code, 422)


if __name__ == "__main__":
    unittest.main()
