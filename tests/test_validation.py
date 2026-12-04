import pandas as pd
import pytest
from backend.services.data_validator import validate


def test_valid_interval():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00"],
        "energy_kwh": [2.5, 3.2],
    })
    r = validate(df, "interval")
    assert r["valid"] == 2
    assert r["invalid"] == 0
    assert r["duplicate"] == 0


def test_valid_cumulative():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00", "2026-12-01 10:00"],
        "reading_kwh": [120.5, 122.1, 125.0],
    })
    r = validate(df, "cumulative")
    assert r["valid"] == 3
    assert r["invalid"] == 0
    assert r["meter_resets"] == 0


def test_duplicate_timestamps():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 08:00", "2026-12-01 09:00"],
        "energy_kwh": [2.5, 3.2, 2.8],
    })
    r = validate(df, "interval")
    assert r["duplicate"] == 1
    assert any(it["issue"] == "duplicate_timestamp" for it in r["issues"])


def test_missing_values():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00"],
        "energy_kwh": [2.5, None],
    })
    r = validate(df, "interval")
    assert r["invalid"] == 1
    assert r["missing_values"] == 1
    assert any(it["issue"] == "missing_value" for it in r["issues"])


def test_invalid_timestamps():
    df = pd.DataFrame({
        "timestamp": ["not-a-date", "2026-12-01 09:00"],
        "energy_kwh": [2.5, 3.2],
    })
    r = validate(df, "interval")
    assert r["invalid"] == 1
    assert any(it["issue"] == "invalid_timestamp" for it in r["issues"])


def test_non_numeric_reading():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00"],
        "energy_kwh": ["abc", 3.2],
    })
    r = validate(df, "interval")
    assert r["invalid"] == 1
    assert any(it["issue"] == "non_numeric" for it in r["issues"])


def test_negative_reading():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00"],
        "energy_kwh": [-1.2, 3.2],
    })
    r = validate(df, "interval")
    assert r["invalid"] == 1
    assert any(it["issue"] == "negative_reading" for it in r["issues"])


def test_meter_reset_flagged():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00", "2026-12-01 10:00"],
        "reading_kwh": [120.5, 100.0, 102.4],
    })
    r = validate(df, "cumulative")
    assert r["meter_resets"] == 1
    assert any(it["issue"] == "meter_reset" for it in r["issues"])


def test_missing_and_irregular_intervals():
    df = pd.DataFrame({
        "timestamp": [
            "2026-12-01 08:00",
            "2026-12-01 09:00",
            "2026-12-01 12:00",
            "2026-12-01 13:00",
        ],
        "energy_kwh": [2.0, 2.2, 2.4, 2.1],
    })
    r = validate(df, "interval")
    assert r["missing_intervals"] == 1
    assert r["irregular_intervals"] is True


def test_empty_csv():
    df = pd.DataFrame()
    with pytest.raises(ValueError):
        validate(df, "interval")


def test_incorrect_columns():
    df = pd.DataFrame({"time": ["2026-12-01 08:00"], "watts": [500]})
    with pytest.raises(ValueError):
        validate(df, "interval")
