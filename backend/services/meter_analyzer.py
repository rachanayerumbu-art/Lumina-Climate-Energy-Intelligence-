import pandas as pd
import numpy as np
from typing import Optional, Dict, Any


def build_series(df: pd.DataFrame, val_col: str, reading_type: str, issues=None) -> pd.DataFrame:
    df = df.copy()
    df = df[df["parsed_ts"].notna()]
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df[df[val_col].notna() & np.isfinite(df[val_col])]
    df = df[df[val_col] >= 0]
    df = df.sort_values("parsed_ts").drop_duplicates(subset=["parsed_ts"], keep="first")

    if reading_type == "cumulative":
        df["energy_kwh"] = df[val_col].diff()
        # Exclude initial NaN and negative differences (meter resets, flagged by validator)
        df = df[df["energy_kwh"].notna() & (df["energy_kwh"] >= 0)]
    else:
        df["energy_kwh"] = df[val_col]

    df = df.dropna(subset=["energy_kwh"])
    df["timestamp"] = df["parsed_ts"]
    return df[["timestamp", "energy_kwh"]].reset_index(drop=True)


def filter_date_range(
    df_series: pd.DataFrame,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    if df_series is None or df_series.empty:
        return df_series
    s = df_series.copy()
    dates = s["timestamp"].dt.date
    if start_date:
        sd = pd.to_datetime(start_date).date()
        s = s[dates >= sd]
        dates = s["timestamp"].dt.date
    if end_date:
        ed = pd.to_datetime(end_date).date()
        s = s[dates <= ed]
    return s.reset_index(drop=True)


def analyze(df_series: pd.DataFrame) -> Optional[Dict[str, Any]]:
    if df_series is None or df_series.empty:
        return None

    s = df_series.copy().sort_values("timestamp").reset_index(drop=True)
    s["hour"] = s["timestamp"].dt.hour
    s["date"] = s["timestamp"].dt.date.astype(str)

    total = float(s["energy_kwh"].sum())
    avg_interval = float(s["energy_kwh"].mean())
    observed_days = int(s["date"].nunique())

    daily = s.groupby("date").agg(kwh=("energy_kwh", "sum"), intervals=("energy_kwh", "count")).reset_index()
    daily_list = [
        {"date": r["date"], "kwh": round(float(r["kwh"]), 3), "intervals": int(r["intervals"])}
        for _, r in daily.iterrows()
    ]

    hourly = s.groupby("hour").agg(kwh=("energy_kwh", "sum"), avg_kwh=("energy_kwh", "mean"), intervals=("energy_kwh", "count")).reset_index()

    full_hours = {h: {"kwh": 0.0, "avg_kwh": 0.0, "intervals": 0} for h in range(24)}
    for _, r in hourly.iterrows():
        h = int(r["hour"])
        full_hours[h] = {
            "kwh": round(float(r["kwh"]), 3),
            "avg_kwh": round(float(r["avg_kwh"]), 3),
            "intervals": int(r["intervals"]),
        }

    hourly_full = [{"hour": h, "label": f"{h:02d}:00", "kwh": full_hours[h]["kwh"], "intervals": full_hours[h]["intervals"]} for h in range(24)]
    dist_list = [{"hour": h, "label": f"{h:02d}:00", "avg_kwh": full_hours[h]["avg_kwh"], "intervals": full_hours[h]["intervals"]} for h in range(24)]

    # Peak and lowest computed strictly from hours that actually contain valid readings
    peak_row = hourly.loc[hourly["kwh"].idxmax()]
    low_row = hourly.loc[hourly["kwh"].idxmin()]
    peak_period = f"{int(peak_row['hour']):02d}:00"
    lowest_period = f"{int(low_row['hour']):02d}:00"

    peak_ts_row = s.loc[s["energy_kwh"].idxmax()]
    low_ts_row = s.loc[s["energy_kwh"].idxmin()]

    return {
        "total_kwh": round(total, 3),
        "avg_per_interval": round(avg_interval, 3),
        "peak_period": peak_period,
        "lowest_period": lowest_period,
        "peak_timestamp": pd.Timestamp(peak_ts_row["timestamp"]).strftime("%Y-%m-%d %H:%M"),
        "peak_timestamp_kwh": round(float(peak_ts_row["energy_kwh"]), 3),
        "lowest_timestamp": pd.Timestamp(low_ts_row["timestamp"]).strftime("%Y-%m-%d %H:%M"),
        "lowest_timestamp_kwh": round(float(low_ts_row["energy_kwh"]), 3),
        "observed_days": observed_days,
        "valid_intervals_analyzed": len(s),
        "date_range": {
            "min_date": str(s["date"].min()),
            "max_date": str(s["date"].max()),
        },
        "daily": daily_list,
        "hourly": hourly_full,
        "hourly_distribution": dist_list,
        "df": s,
    }
