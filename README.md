# WattWise AI

WattWise AI brings business-level appliance estimates together with meter-data analysis, explainable waste detection, optimization, and an AI energy advisor for shops and small enterprises.

## Team contributions

These attributions follow the repository's existing module notes and integration contract:

| Area | Documented contribution |
| --- | --- |
| Business Setup and appliance energy calculations | Maithri |
| Meter-data analysis and waste detection | Rachitha |
| Optimization and AI Advisor | Poojashree |
| Bill Detective and Tariff Management | Rachana (separate standalone application) |

## What is included

### Business Setup and monthly energy estimates

Enter business details and appliance characteristics, then calculate estimated monthly appliance consumption. The calculator uses:

```text
power_watts * quantity * hours_per_day * days_per_month * duty_cycle / 1000
```

The result is kWh. This calculation does not assume an electricity tariff or convert energy into a bill amount. Business profiles and appliances can also be saved and retrieved through the API.

### Meter analysis and waste detection

The meter module accepts interval-consumption CSVs (`timestamp,energy_kwh`), cumulative meter CSVs (`timestamp,reading_kwh`), and I-BLEND power logs. It reports data-quality issues such as missing or invalid readings, duplicate timestamps, irregular intervals, and meter resets. Valid readings can be filtered by date and analyzed for total and average consumption, peak and lowest periods, daily and hourly patterns, and business-hours versus after-hours use. Upload history and validation details are stored in SQLite.

The waste module provides explainable findings for after-hours consumption and unusual spikes, with supporting readings, evidence quality, limitations, and recommendations. It estimates an essential after-hours baseline when there are enough readings; it does not identify a specific faulty appliance from aggregate meter data. Potential savings are not verified savings: verification requires post-action meter readings. Cost estimates require a tariff supplied by the caller; no local or Karnataka-specific tariff is assumed.

### Optimization and AI Advisor

The optimization API calculates baseline and optimized consumption and ranks proposed actions using appliance details, a caller-supplied tariff, investment cost, and monthly budget. Essential-appliance safety is represented in the request data. The AI Advisor explains the calculated results and recommendations rather than replacing their calculations. Gemini responses require `GEMINI_API_KEY`; without it, the advisor uses a deterministic fallback.

## Architecture

- `backend/main.py` is the integrated FastAPI application. It serves Business Setup, meter, waste, optimization, and advisor routes.
- `frontend/` is the Vite dashboard. Its navigation includes Meter Analysis & Waste and Business Setup pages. Its Vite configuration proxies API requests to the backend on port 8000.
- Root-level `src/` and `package.json` provide a separate Business Setup frontend retained from the original project. It calls the backend directly.
- `backend/wattwise/` is a separate Bill Detective and Tariff Management application. It is not mounted in `backend.main:app` or connected to the integrated dashboard. See [backend/README.md](./backend/README.md) for its setup and API details.

The repository therefore contains two frontend applications. Run one Vite development server at a time: both use port 5173 by default, and the integrated API allows the local frontend origins on that port.

The dashboard currently provides Business Setup and Meter Analysis & Waste pages. Optimization and AI Advisor are available as backend API routes; there are no corresponding dashboard pages. Business profiles are not automatically passed into meter analysis: meter schedules and any tariff inputs are supplied separately. [INTEGRATION.md](./INTEGRATION.md) records module contracts and integration intent; the route list below reflects the current API implementation.

## Integrated API routes

FastAPI's interactive API documentation is available at `http://localhost:8000/docs` when the integrated backend is running.

| Module | Routes |
| --- | --- |
| Business Setup | `POST /energy/summary`, `POST /business`, `GET /business/{business_id}` |
| Meter | `POST /api/meter/upload`, `GET /api/meter/uploads`, `GET /api/meter/upload/{upload_id}`, `POST /api/meter/analyze`, `GET /api/meter/summary`, `GET /api/meter/patterns` |
| Waste detection | `POST /api/waste/detect`, `GET /api/waste/findings`, `GET /api/waste/report` |
| Optimization | `POST /optimization/simulate`, `POST /optimization/recommendations` |
| AI Advisor | `POST /advisor/ask`, `POST /advisor/recommendations` |
| Health | `GET /api/health` |

## Dependencies and environment

Use `backend/requirements.txt` for the integrated backend. It includes FastAPI, Uvicorn, SQLAlchemy, Pydantic 2.9.2, pandas, NumPy, multipart upload support, `python-dotenv`, and the AI and test dependencies. Each frontend has its own `package.json`: use `frontend/package.json` for the dashboard and the root `package.json` for the separate Business Setup UI.

The integrated AI Advisor reads these optional environment variables:

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Enables Gemini responses. If unset, the advisor uses its deterministic fallback. |
| `GEMINI_MODEL` | Selects the Gemini model; defaults to `gemini-2.5-flash`. |

Set credentials in your local environment; do not put secret values in source control or this README.

## Run the integrated application

Use Python 3.10 or later, Node.js, and npm.

### 1. Install backend dependencies

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

On macOS or Linux, activate the environment with:

```sh
source .venv/bin/activate
```

### 2. Start the integrated API

From the repository root:

```sh
python -m uvicorn backend.main:app --reload --port 8000
```

The API is at `http://localhost:8000`; its interactive documentation is at `http://localhost:8000/docs`.

### 3. Start the dashboard

In a second terminal:

```sh
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). The dashboard proxies its API requests to `http://localhost:8000`.

### Run the separate root-level Business Setup frontend

Alternatively, from the repository root, install the root package dependencies and start that Vite app:

```sh
npm install
npm run dev
```

This serves the Business Setup UI in root-level `src/`. Do not run it at the same time as the `frontend/` Vite app unless you also configure the alternate port and corresponding backend CORS origin.

## Tests and frontend builds

Run the Python tests from the repository root:

```sh
python -m pytest -v
```

Build the integrated dashboard from `frontend/` with `npm run build`. The root-level frontend also provides `npm run build` and `npm run lint` when run from the repository root.

## Separate Bill Detective and Tariff application

`backend/wattwise/` has its own FastAPI app and SQLite database; it is not mounted in the integrated API. To run it instead of the integrated backend, from the `backend/` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn wattwise.main:app --reload
```

The service uses port 8000 by default, so do not run it at the same time as the integrated backend on that port. Its database defaults to `backend/data/wattwise.sqlite3`; `WATTWISE_DATABASE_PATH` can select another path. See [backend/README.md](./backend/README.md) for its tariff and bill-analysis behavior and API.

Run its test suite from the `backend/` directory with:

```powershell
python -m unittest discover -s tests -v
```
