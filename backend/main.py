from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.database import init_db, get_conn
from backend.routers import meter, waste

app = FastAPI(
    title="WattWise AI – Meter Analysis & Waste Detection API",
    description=(
        "Rachitha's module for WattWise AI: CSV meter ingestion, data-quality validation, "
        "consumption pattern analysis, and explainable rule-based energy waste detection."
    ),
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meter.router)
app.include_router(waste.router)


@app.get("/api/health", tags=["system"], summary="Health check endpoint")
async def health():
    conn = get_conn()
    conn.execute("SELECT 1")
    conn.close()
    return {"status": "ok", "module": "meter_analysis_and_waste_detection", "database": "sqlite_ready"}


init_db()
