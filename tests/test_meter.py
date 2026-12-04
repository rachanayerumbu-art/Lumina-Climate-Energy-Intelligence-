import pandas as pd
from backend.services.data_validator import validate
from backend.services.meter_analyzer import build_series, filter_date_range, analyze


def test_cumulative_difference():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00", "2026-12-01 10:00"],
        "reading_kwh": [120.5, 122.1, 125.6],
    })
    r = validate(df, "cumulative")
    series = build_series(r["df"], r["val_col"], "cumulative", r["issues"])
    assert len(series) == 2
    assert abs(series.iloc[0]["energy_kwh"] - 1.6) < 1e-9
    assert abs(series.iloc[1]["energy_kwh"] - 3.5) < 1e-9


def test_meter_reset_excluded_from_energy():
    df = pd.DataFrame({
        "timestamp": ["2026-12-01 08:00", "2026-12-01 09:00", "2026-12-01 10:00"],
        "reading_kwh": [120.5, 100.0, 102.5],
    })
    r = validate(df, "cumulative")
    series = build_series(r["df"], r["val_col"], "cumulative", r["issues"])
    # Negative diff (100.0 - 120.5) must not appear; only 102.5 - 100.0 = 2.5 remains
    assert len(series) == 1
    assert abs(series.iloc[0]["energy_kwh"] - 2.5) < 1e-9


def test_sparse_data_analysis():
    df = pd.DataFrame({"timestamp": ["2026-12-01 08:00"], "energy_kwh": [2.5]})
    r = validate(df, "interval")
    series = build_series(r["df"], r["val_col"], "interval", r["issues"])
    a = analyze(series)
    assert a["total_kwh"] == 2.5
    assert a["peak_period"] == "08:00"
    assert a["lowest_period"] == "08:00"
    assert a["observed_days"] == 1


def test_date_range_filtering():
    df = pd.DataFrame({
        "timestamp": [
            "2026-12-01 09:00",
            "2026-12-02 09:00",
            "2026-12-03 09:00",
        ],
        "energy_kwh": [2.0, 4.0, 6.0],
    })
    r = validate(df, "interval")
    series = build_series(r["df"], r["val_col"], "interval", r["issues"])
    filtered = filter_date_range(series, start_date="2026-12-02", end_date="2026-12-02")
    a = analyze(filtered)
    assert len(filtered) == 1
    assert a["total_kwh"] == 4.0
    assert a["date_range"] == {"min_date": "2026-12-02", "max_date": "2026-12-02"}
