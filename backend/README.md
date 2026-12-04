# WattWise AI — Bill Detective & Tariff Management

A standalone FastAPI and SQLite module for configuring business-specific electricity tariffs, estimating bills, and reconciling billed units against appliance energy. The bundled dashboard is plain HTML, CSS, and JavaScript served by the API.

> **Integration boundary:** The repository was empty when this module was started. No shared application framework, database schema, appliance engine, meter-analysis API, or team API contract was available. This module therefore defines version 1 of a self-contained JSON contract; it does not claim that the other WattWise modules are already connected.

## What it does

- Saves and retrieves an independent flat or progressive-slab tariff for each `business_id`.
- Includes configured fixed monthly charges, named additional charges, surcharge, and tax in bill estimates.
- Analyzes an actual bill using bill units, meter-reading differences, meter-analysis measurements, or—when none of those is available—an explicitly identified appliance-energy estimate.
- Calculates signed bill differences as `actual bill - estimated bill`; percentage difference is relative to the estimated bill and is omitted when the estimate is zero or unavailable.
- Reconciles appliance estimates against measured/billed units without recalculating a total already supplied by an external energy engine.
- Records bill analyses in SQLite and exposes recent business-specific history.
- Displays inputs, calculation method, tariff breakdown, missing information, assumptions, and neutral explanations in a responsive dashboard.

## Project files

- `wattwise/main.py` — FastAPI application, API routes, and analysis orchestration.
- `wattwise/schemas.py` — Strict request and response models and input validation.
- `wattwise/calculations.py` — Tariff, appliance energy, and reconciliation calculations.
- `wattwise/database.py` — SQLite schema initialization and connections.
- `wattwise/static/` — Dashboard HTML, styles, and browser-side API client.
- `tests/` — Calculation and API tests.
- `requirements.txt` — Runtime dependencies.
- `data/` — Created at runtime for the default SQLite database; database files are git-ignored.

## Run locally

Use Python 3.10 or later.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn wattwise.main:app --reload
```

Open `http://127.0.0.1:8000/`. OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

The default database is `backend/data/wattwise.sqlite3`. Set `WATTWISE_DATABASE_PATH` to use another SQLite file. The database is initialized automatically and is not committed.

## Integrated backend foundation

The integrated API in `main.py` preserves the optimization, advisor, business, meter, and waste routes:

```powershell
python -m uvicorn main:app --reload
```

Run this command from the `backend` directory with Python 3.11 or newer. Configuration is loaded from `.env`; by default the SQLAlchemy and meter databases share `backend/wattwise.db`. The integrated app exposes `/`, `/health`, and `/docs`, and permits the Vite origins `http://localhost:5173` and `http://localhost:5174`.

## Tariff calculation

For a flat tariff, energy charge is `units × flat_rate_per_kwh`.

For a slab tariff, rates are progressive. Each rate applies only to the units in that range; the final slab must have `up_to_kwh: null` so all consumption is covered.

```text
subtotal = energy charge + fixed monthly charge + configured additional charges
surcharge = subtotal × surcharge_percent / 100
tax = subtotal × tax_percent / 100
estimated bill = subtotal + surcharge + tax
```

Tax and surcharge are each calculated against the same pre-percentage subtotal; they are not compounded on each other. Monetary totals are rounded to two decimal places. Tariff values are supplied per business—there is no assumed utility rate. `currency` is a configurable three-letter code and defaults to `INR`.

## Bill and appliance reconciliation

The consumption source is selected in this order:

1. `units_consumed` from the bill.
2. The difference between both supplied meter readings.
3. `meter_analysis.measured_units_consumed_kwh`.
4. If measured consumption is absent, appliance-estimated consumption is used to calculate an estimated bill and is explicitly labeled as an estimate.
5. If none is provided, bill estimate and differences remain `null`; the response lists what is missing.

When both bill units and meter readings are present, bill units remain the comparison input and a material mismatch is reported as a warning.

Appliance details use:

```text
quantity × power_w × hours_per_day × operating_days_per_month × duty_cycle / 1000
```

`duty_cycle` is a ratio from `0` to `1` (for example, `0.5` for 50%). An external energy engine can instead supply `appliance_energy_kwh`. A request containing both sources is rejected to avoid double-counting. A percent difference is `null` when the estimated bill or appliance consumption baseline is zero.

## API endpoints

All endpoints are served from the same origin; the static dashboard calls these routes directly.

### `POST /tariff/configure`

Create or replace the tariff for a business. Example flat tariff:

```json
{
  "business_id": "corner-grocery",
  "currency": "INR",
  "tariff_type": "flat",
  "flat_rate_per_kwh": 6.25,
  "fixed_monthly_charge": 125,
  "additional_charges": [{"name": "Meter fee", "amount": 35}],
  "surcharge_percent": 0,
  "tax_percent": 0
}
```

For a slab tariff, omit `flat_rate_per_kwh`, set `"tariff_type": "slab"`, and provide ordered `slabs`, each with `rate_per_kwh`. For example:

```json
"slabs": [
  {"up_to_kwh": 100, "rate_per_kwh": 4.5},
  {"up_to_kwh": 250, "rate_per_kwh": 6.25},
  {"up_to_kwh": null, "rate_per_kwh": 7.5}
]
```

Rates and example amounts above are illustrative request examples only, not defaults.

### `GET /tariff/configure?business_id=corner-grocery`

Returns the saved tariff. Returns `404` when that business has no tariff yet.

### `POST /bill/analyze`

Analyzes and saves a bill. `actual_bill_amount` and `billing_period` are required; consumption inputs and bill-charge breakdown fields are optional.

```json
{
  "business_id": "corner-grocery",
  "billing_period": "Nov 2026",
  "actual_bill_amount": 1540,
  "units_consumed": 220,
  "previous_meter_reading": 8300,
  "current_meter_reading": 8520,
  "actual_fixed_charges": 125,
  "actual_other_charges": 60,
  "appliance_energy_kwh": 198,
  "meter_analysis": {
    "measured_units_consumed_kwh": 218,
    "findings": ["Meter export covers the same billing dates"]
  }
}
```

`appliance_energy_kwh` is optional and represents an already-calculated monthly total from an existing energy engine. Alternatively, pass `appliances` with `name`, `quantity`, `power_w`, `hours_per_day`, `operating_days_per_month`, and optional `duty_cycle`; do not pass both.

The response includes `actual_bill_amount`, `estimated_bill_amount`, `difference_amount`, `percentage_difference`, consumption sources, optional `tariff_calculation` and `appliance_reconciliation`, missing information, warnings, and a human-readable explanation. Each analysis receives an `analysis_id`.

### `POST /bill/reconcile`

Performs appliance-to-meter/bill unit reconciliation without saving a bill. Requires `business_id` and either `appliances` or `appliance_energy_kwh`; `actual_units_consumed` is optional. Uses the same appliance input shape and rejects both appliance sources together.

### `GET /bill/history?business_id=corner-grocery&limit=50`

Returns the latest analyses for the requested business. `limit` is between 1 and 200.

### `GET /health`

Returns `{"status":"ok"}` when the application is running.

Invalid payloads return FastAPI's structured `422` validation response. Analysis without a configured business tariff returns `404`; tariff and bill records are isolated by `business_id`.

## Team-module integration contract

These are extension points, not assertions that teammate modules currently exist:

- **Business profile and appliance energy:** Send Maithri's precomputed monthly total as `appliance_energy_kwh`. This module treats that value as authoritative and does not recalculate appliance rows for that request. If the engine only provides device attributes, send `appliances` instead.
- **Meter analysis:** Send Rachitha's measured units and findings under `meter_analysis`. When bill units and readings are absent, `measured_units_consumed_kwh` is accepted as the bill-analysis consumption input; otherwise it is supporting evidence only. Findings are never treated as proof of a fault.
- **Optimization Lab / AI Advisor:** Use the validated `tariff_calculation`, `estimated_bill_amount`, reconciliation values, and source labels from `/bill/analyze`. The API does not calculate savings or recommendations.
- **Units and source labels:** Energy is kWh, device power is W, duty cycle is a 0–1 ratio, and currency is an ISO-style three-letter code. `actual_consumption_kwh` is measured/entered data; appliance estimates are separately labeled.
- **Persistence:** This standalone version uses its own SQLite file. If the team later adopts a shared database or route prefix, adapt the persistence and mounting layer rather than creating duplicate tariff or analysis tables.

## Tests

```powershell
cd backend
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The tests cover flat and progressive tariffs, fixed and additional charges, taxes/surcharges, zero use, missing tariff/consumption, bill comparisons, appliance energy, external-engine reconciliation, persistence/history, and invalid requests.
