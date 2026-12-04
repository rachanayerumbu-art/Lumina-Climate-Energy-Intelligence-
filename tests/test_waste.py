import pandas as pd
from backend.services.data_validator import validate
from backend.services.meter_analyzer import build_series
from backend.services.waste_detector import detect_waste, detect_waste_detailed


def test_after_hours_detection():
    # 2026-12-01 is Tuesday
    df = pd.DataFrame({
        "timestamp": [
            "2026-12-01 10:00",
            "2026-12-01 23:00",
            "2026-12-02 00:00",
            "2026-12-02 01:00",
            "2026-12-02 02:00",
        ],
        "energy_kwh": [3.0, 1.5, 0.4, 0.4, 1.8],
    })
    r = validate(df, "interval")
    series = build_series(r["df"], r["val_col"], "interval", r["issues"])
    findings, after, spikes = detect_waste(series, "08:00", "22:00", ["Mon", "Tue", "Wed"], ["Sun"], 0.2)
    assert abs(after - 4.1) < 1e-6
    ah = [f for f in findings if f["category"] == "after_hours"][0]
    assert ah["cost_impact"] is not None
    assert ah["estimated_monthly_cost"] is not None
    assert ah["measurement_basis"]["estimated_essential_baseline_kwh"] > 0


def test_missing_tariff_omits_cost():
    df = pd.DataFrame({"timestamp": ["2026-12-01 23:00"], "energy_kwh": [5.0]})
    r = validate(df, "interval")
    series = build_series(r["df"], r["val_col"], "interval", r["issues"])
    findings, after, spikes, meta = detect_waste_detailed(
        series, "08:00", "22:00", ["Mon", "Tue"], ["Sun"], None
    )
    assert after == 5.0
    ah = [f for f in findings if f["category"] == "after_hours"][0]
    assert ah["cost_impact"] is None
    assert ah["estimated_monthly_cost"] is None
    assert any("tariff" in lim.lower() for lim in meta["limitations"])


def test_consumption_spikes_and_sparse_data():
    vals = [1.0] * 9 + [20.0]
    ts = [f"2026-12-01 {i:02d}:00" for i in range(10)]
    df = pd.DataFrame({"timestamp": ts, "energy_kwh": vals})
    r = validate(df, "interval")
    series = build_series(r["df"], r["val_col"], "interval", r["issues"])
    findings, after, spikes = detect_waste(series, "00:00", "23:00", ["Tue"], ["Sun"], 0.1)
    assert spikes == 1
    assert any(f["category"] == "spike" for f in findings)

    # Sparse data (<5 intervals) should NOT fabricate spikes and should report limitation
    sparse_df = df.head(3)
    r2 = validate(sparse_df, "interval")
    s2 = build_series(r2["df"], r2["val_col"], "interval", r2["issues"])
    f2, _, sp2, meta2 = detect_waste_detailed(s2, "00:00", "23:00", ["Tue"], ["Sun"], None)
    assert sp2 == 0
    assert not any(f["category"] == "spike" for f in f2)
    assert any("sparse" in lim.lower() for lim in meta2["limitations"])


def test_day_over_day_increase_and_closed_day():
    # 2026-12-06 is Sunday (closed day), 2026-12-07 is Monday
    df = pd.DataFrame({
        "timestamp": [
            "2026-12-05 10:00", "2026-12-05 11:00",
            "2026-12-06 10:00", "2026-12-06 11:00",
            "2026-12-07 10:00", "2026-12-07 11:00",
        ],
        "energy_kwh": [2.0, 2.0, 3.5, 3.5, 6.0, 6.0],
    })
    r = validate(df, "interval")
    series = build_series(r["df"], r["val_col"], "interval", r["issues"])
    findings, _, _ = detect_waste(series, "08:00", "22:00", ["Mon", "Sat"], ["Sun"], 0.15)
    assert any(f["category"] == "continuous" for f in findings)
    assert any(f["category"] == "increase" for f in findings)
