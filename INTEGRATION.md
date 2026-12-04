# WattWise AI â€“ Module Integration Contract (`INTEGRATION.md`)

**Module:** Rachitha â€” Meter Data Analysis & Energy Waste Detection
**Module Boundaries:**
- **Owns:** CSV meter ingestion, data-quality validation, consumption pattern analysis, SQLite meter/analysis persistence, and rule-based waste detection.
- **Does NOT own:** Business profile / appliance CRUD (Maithri), electricity tariff calculation engines (Rachana), or AI optimization planning (Poojashree).

---

## 1. Integration with Maithri (Business Setup & Energy Calculation)

Instead of duplicating business profile tables, Rachitha's module accepts operating-hours configuration directly as API inputs on `POST /api/meter/analyze` and `POST /api/waste/detect`.

### Proposed Input Contract (from Maithri's Business Profile)
```json
{
  "upload_id": 1,
  "opening_time": "08:00",
  "closing_time": "22:00",
  "operating_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
  "closed_days": ["Sun"],
  "start_date": "2026-12-01",
  "end_date": "2026-12-07",
  "tariff_rate": null,
  "force_new_analysis": false
}
```
- **How Maithri connects:** When a user selects a business profile in the combined app, Maithri's frontend/service passes `opening_time`, `closing_time`, `operating_days`, and `closed_days` into `POST /api/meter/analyze` and `POST /api/waste/detect`.
- **What Maithri can consume:** `GET /api/meter/summary?upload_id={id}` returns `total_kwh`, `business_hours_avg`, `after_hours_avg`, and `observed_days` to benchmark against Maithri's appliance-level estimates.

---

## 2. Integration with Rachana (Bill Detective & Tariff Management)

Rachitha's module does not compute slabbed/TOU utility bills. It accepts an optional flat/effective `tariff_rate` (and `currency` label) supplied by Rachana's Tariff service.

### Proposed Tariff Input & Consumption Output Contract
- **Input to Rachitha:** Pass `tariff_rate` (e.g., `0.18`) to `POST /api/meter/analyze` and `POST /api/waste/detect?tariff_rate=0.18`. If `tariff_rate` is omitted or `null`, Rachitha omits cost calculations rather than guessing rates.
- **Output from Rachitha for Rachana's Bill Detective:**
  - `GET /api/meter/summary?upload_id={id}`:
    ```json
    {
      "upload_id": 1,
      "analysis_id": 1,
      "total_kwh": 269.42,
      "avg_per_interval": 1.613,
      "peak_period": "14:00",
      "lowest_period": "03:00",
      "business_hours_avg": 2.68,
      "after_hours_avg": 0.41,
      "business_hours_total_kwh": 225.12,
      "after_hours_total_kwh": 44.3,
      "observed_days": 7,
      "valid_intervals_analyzed": 167,
      "date_range": { "min_date": "2026-12-01", "max_date": "2026-12-07" },
      "data_source": "simulated"
    }
    ```
  - `GET /api/meter/patterns?upload_id={id}` returns `hourly` (`0..23`), `daily`, `hourly_distribution`, and `business_vs_after` arrays so Rachana can apply Time-of-Use (TOU) slabs per hour if needed.

---

## 3. Integration with Poojashree (Optimization Lab & AI Advisor)

Poojashree's module consumes structured waste findings, evidence quality, and potential-vs-verified metrics to generate optimization schedules or AI recommendations.

### Proposed Output Contract (to Poojashree)
- **Endpoint:** `GET /api/waste/findings?upload_id={id}` or `GET /api/waste/report?upload_id={id}&format=json`
- **Structured Finding Schema:**
  ```json
  {
    "title": "After-hours electricity consumption detected",
    "category": "after_hours",
    "severity": "medium",
    "description": "Measured 44.3 kWh (16.4% of total) outside 08:00-22:00 over 7 day(s)...",
    "evidence": "83 intervals outside configured operating hours...",
    "detection_method": "Operating-hours schedule mask plus 25th-percentile baseload separation...",
    "recommendation": "Audit non-essential lighting, signage, display warmers...",
    "energy_impact_kwh": 14.42,
    "cost_impact": 7.97,
    "estimated_monthly_cost": 34.17,
    "confidence": 0.88,
    "evidence_quality": "high",
    "supporting_periods": ["2026-12-01 00:00", "2026-12-01 01:00"],
    "measurement_basis": {
      "measured_after_hours_kwh": 44.3,
      "estimated_essential_baseline_kwh": 29.88,
      "potential_savings_kwh": 14.42,
      "measured_period_cost": 7.97,
      "estimated_monthly_cost": 34.17,
      "potential_monthly_savings_cost": 11.12,
      "actual_verified_savings_kwh": null,
      "note": "Potential savings are estimates above essential baseload and are not guaranteed until verified post-action."
    }
  }
  ```

---

## 4. Shared Error & Health Conventions

- `GET /api/health` returns `{"status": "ok", "module": "meter_analysis_and_waste_detection", "database": "sqlite_ready"}`.
- Validation or state errors return standard HTTP `400` / `404` JSON payloads with `{"detail": "<clear explanation>"}`.
