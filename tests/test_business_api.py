import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.business_database import Base
from backend.main import app, get_business_db


@pytest.fixture
def business_client(tmp_path):
    database_path = (tmp_path / "business_test.sqlite3").as_posix()
    test_engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=test_engine)
    TestSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_business_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_business_db, None)
        test_engine.dispose()


@pytest.fixture
def business_payload():
    return {
        "business_name": "API Test Shop",
        "business_category": "Grocery",
        "location": "Mangaluru",
        "operating_hours_per_day": 12,
        "working_days_per_month": 30,
        "monthly_budget": 8000,
        "appliances": [
            {
                "name": "LED",
                "quantity": 2,
                "power_watts": 10,
                "hours_per_day": 5,
                "days_per_month": 30,
                "duty_cycle": 1,
                "is_essential": True,
            }
        ],
    }


def test_energy_summary_endpoint(business_client, business_payload):
    response = business_client.post("/energy/summary", json=business_payload)

    assert response.status_code == 200
    assert response.json()["total_monthly_energy_kwh"] == 3.0
    assert response.json()["appliance_breakdown"][0]["appliance_name"] == "LED"


def test_business_save_and_retrieve_endpoints(business_client, business_payload):
    saved = business_client.post("/business", json=business_payload)

    assert saved.status_code == 200
    business_id = saved.json()["business_id"]

    retrieved = business_client.get(f"/business/{business_id}")

    assert retrieved.status_code == 200
    assert retrieved.json()["business_name"] == business_payload["business_name"]
    assert retrieved.json()["appliances"][0]["name"] == "LED"


def test_saved_business_profile_can_be_recomputed(business_client, business_payload):
    saved = business_client.post("/business", json=business_payload)
    assert saved.status_code == 200

    business_id = saved.json()["business_id"]
    profile = business_client.get(f"/business/{business_id}")
    assert profile.status_code == 200

    summary = business_client.post("/energy/summary", json=profile.json())

    assert summary.status_code == 200
    assert summary.json()["total_monthly_energy_kwh"] == 3.0


def test_missing_business_returns_not_found(business_client):
    response = business_client.get("/business/999")

    assert response.status_code == 404
