# WattWise AI â€“ Meter Data Analysis & Energy Waste Detection

**Module Owner:** Rachitha (Meter Data Analysis and Energy Waste Detection)
**Project:** WattWise AI â€“ Energy Intelligence for Shops and Small Enterprises

## Overview

This module enables small businesses (grocery stores, restaurants, cafes, and retail shops) to upload smart-meter or manual meter CSV logs, audit data quality transparently, analyze electricity consumption patterns, and detect explainable energy waste without fabricating metrics or savings.

## Key Capabilities

1. **Meter CSV Upload & Format Support**
   - **Format A (Interval Consumption):** `timestamp,energy_kwh`
   - **Format B (Cumulative Meter Readings):** `timestamp,reading_kwh` (computes consecutive differences and flags meter resets instead of reporting negative kWh)
   - **I-BLEND Power Logs (Bonus):** `timestamp,Power (W)` (Unix epoch timestamps converted to kWh intervals)
   - Displays filename, record counts, 10-row preview, and saved upload history.

2. **Transparent Data Validation (`backend/services/data_validator.py`)**
   - Detects missing values, duplicate timestamps, invalid timestamp formats, non-numeric readings, negative readings, unusually large readings, missing time intervals, irregular sampling intervals, and cumulative meter resets.
   - Records every data-quality issue in SQLite (`validation_issues` & `readings`) and surfaces explanations in the UI without silently deleting data.

3. **Consumption Pattern Analysis (`backend/services/meter_analyzer.py`, `pattern_analyzer.py`)**
   - Total kWh, average per interval, peak & lowest periods (hour + timestamp), business-hours vs. after-hours averages, daily totals, and hourly distribution.
   - Supports inclusive `start_date` / `end_date` filtering.

4. **Explainable Rule-Based Waste Detection (`backend/services/waste_detector.py`)**
   - **After-hours consumption:** Separates estimated continuous essential baseload (25th-percentile floor, e.g. refrigeration/security) from potential avoidable excess.
   - **Unusual spikes:** Robust Median + IQR / MAD detection that avoids false positives on sparse or noisy data.
   - **Continuous closed-day load:** Evaluates closed-day consumption against overnight baseline floors.
   - **Day-over-day increases:** Compares comparable-coverage days (>35% and >=2 kWh) without assuming appliance faults without equipment-level evidence.
   - Cost and 30-day monthly estimates are calculated **only** when a valid electricity tariff is supplied.

5. **Interactive Dark-Navy Dashboard (`frontend/`)**
   - Upload & validation summary, schedule/date-range/tariff controls, 4 Recharts visualizations (hourly line, daily bar, hourly average distribution, business vs. after-hours comparison), explainable finding cards, and downloadable `.txt` / `.json` reports.

## Project Structure

```text
Lumina-Climate-Energy-Intelligence-/
â”œâ”€â”€ backend/
â”‚   â”œâ”€â”€ main.py
â”‚   â”œâ”€â”€ database.py
â”‚   â”œâ”€â”€ models.py
â”‚   â”œâ”€â”€ routers/
â”‚   â”‚   â”œâ”€â”€ meter.py
â”‚   â”‚   â””â”€â”€ waste.py
â”‚   â””â”€â”€ services/
â”‚       â”œâ”€â”€ data_validator.py
â”‚       â”œâ”€â”€ meter_analyzer.py
â”‚       â”œâ”€â”€ pattern_analyzer.py
â”‚       â””â”€â”€ waste_detector.py
â”œâ”€â”€ frontend/
â”‚   â”œâ”€â”€ index.html
â”‚   â”œâ”€â”€ package.json
â”‚   â”œâ”€â”€ vite.config.js
â”‚   â””â”€â”€ src/
â”‚       â”œâ”€â”€ App.jsx
â”‚       â”œâ”€â”€ main.jsx
â”‚       â”œâ”€â”€ style.css
â”‚       â”œâ”€â”€ services/api.js
â”‚       â”œâ”€â”€ pages/WasteDetection.jsx
â”‚       â””â”€â”€ components/
â”‚           â”œâ”€â”€ MeterUpload.jsx
â”‚           â”œâ”€â”€ ConsumptionChart.jsx
â”‚           â”œâ”€â”€ WasteFindingCard.jsx
â”‚           â””â”€â”€ WasteSummary.jsx
â”œâ”€â”€ sample_data/
â”‚   â”œâ”€â”€ sample_meter_data.csv
â”‚   â”œâ”€â”€ after_hours_consumption.csv
â”‚   â”œâ”€â”€ cumulative_meter_sample.csv
â”‚   â”œâ”€â”€ validation_issues_sample.csv
â”‚   â”œâ”€â”€ grocery_store_simulated.csv
â”‚   â”œâ”€â”€ clothing_shop_simulated.csv
â”‚   â”œâ”€â”€ small_cafe_simulated.csv
â”‚   â””â”€â”€ iblend_sample.csv
â”œâ”€â”€ tests/
â”‚   â”œâ”€â”€ test_validation.py
â”‚   â”œâ”€â”€ test_meter.py
â”‚   â”œâ”€â”€ test_waste.py
â”‚   â””â”€â”€ test_api.py
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ INTEGRATION.md
â”œâ”€â”€ README.md
â””â”€â”€ .gitignore
```

## Installation & Running Locally

### 1. Install Backend Dependencies
```bash
pip install -r requirements.txt
```

### 2. Start the FastAPI Backend
```bash
python -m uvicorn backend.main:app --reload --port 8000
```
- Backend API: `http://localhost:8000`
- Swagger Documentation: `http://localhost:8000/docs`

### 3. Install & Start the React Frontend
```bash
cd frontend
npm install
npm run dev
```
- Dashboard URL: `http://localhost:5173`

## Uploading Sample Data

1. Open `http://localhost:5173`.
2. Select the matching CSV format:
   - Use **Interval Consumption (Format A)** for `sample_data/sample_meter_data.csv`, `sample_data/after_hours_consumption.csv`, `sample_data/grocery_store_simulated.csv`, or `sample_data/validation_issues_sample.csv`.
   - Use **Cumulative Meter Readings (Format B)** for `sample_data/cumulative_meter_sample.csv` (demonstrates consecutive diffing + meter reset flagging).
   - Use **I-BLEND Power Log** for `sample_data/iblend_sample.csv`.
3. Click **Upload & Validate CSV** to review data-quality checks and the 10-row preview.
4. Adjust operating hours, operating/closed days, date range, and optional tariff rate, then click **Analyze & Detect Waste**.

## Running Automated Tests

```bash
python -m pytest -v
```

## Known Limitations

- **Single-meter aggregate granularity:** Without sub-meter or appliance-level telemetry, the engine cannot attribute spikes or baseload to a specific named appliance.
- **Essential vs. avoidable split:** Estimating essential refrigeration/security baseload via the 25th-percentile overnight/after-hours floor is an approximation and requires at least 4 after-hours intervals.
- **30-day monthly cost projection:** Extrapolated linearly from observed days when a flat tariff is provided; actual bills depend on time-of-use slabs and fixed charges (owned by Rachana's Tariff module).
- **Verified savings:** Post-action verified savings are always reported as unverified until post-intervention meter readings are uploaded and compared.
