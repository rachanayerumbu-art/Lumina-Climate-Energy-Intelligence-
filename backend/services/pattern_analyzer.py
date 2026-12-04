import pandas as pd
from typing import List, Tuple, Dict, Any


def _parse_hhmm_minutes(time_str: str) -> int:
    parts = str(time_str).strip().split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return hour * 60 + minute


def _normalize_days(days: List[str]) -> set:
    return {d.strip()[:3].capitalize() for d in (days or []) if d and d.strip()}


def compute_business_after_detailed(
    series_df: pd.DataFrame,
    opening: str,
    closing: str,
    operating_days: List[str],
    closed_days: List[str],
) -> Dict[str, Any]:
    df = series_df.copy()
    df["minutes"] = df["timestamp"].dt.hour * 60 + df["timestamp"].dt.minute
    df["dow"] = df["timestamp"].dt.day_name().str[:3]

    open_min = _parse_hhmm_minutes(opening)
    close_min = _parse_hhmm_minutes(closing)
    op_set = _normalize_days(operating_days)
    closed_set = _normalize_days(closed_days)

    def is_business(row) -> bool:
        if row["dow"] in closed_set:
            return False
        if row["dow"] not in op_set:
            return False
        m = row["minutes"]
        if open_min < close_min:
            return open_min <= m < close_min
        if open_min > close_min:
            # Overnight operating window
            return m >= open_min or m < close_min
        return True

    df["business"] = df.apply(is_business, axis=1)
    biz = df[df["business"]].copy()
    after = df[~df["business"]].copy()

    biz_avg = float(biz["energy_kwh"].mean()) if len(biz) else 0.0
    after_avg = float(after["energy_kwh"].mean()) if len(after) else 0.0
    biz_total = float(biz["energy_kwh"].sum()) if len(biz) else 0.0
    after_total = float(after["energy_kwh"].sum()) if len(after) else 0.0

    comparison = [
        {
            "period": "Business Hours",
            "total_kwh": round(biz_total, 3),
            "avg_kwh": round(biz_avg, 3),
            "intervals": int(len(biz)),
        },
        {
            "period": "After-Hours & Closed",
            "total_kwh": round(after_total, 3),
            "avg_kwh": round(after_avg, 3),
            "intervals": int(len(after)),
        },
    ]

    return {
        "biz_avg": biz_avg,
        "after_avg": after_avg,
        "biz_total": biz_total,
        "after_total": after_total,
        "biz_df": biz,
        "after_df": after,
        "comparison": comparison,
    }


def compute_business_after(
    series_df: pd.DataFrame,
    opening: str,
    closing: str,
    operating_days: List[str],
    closed_days: List[str],
) -> Tuple[float, float, float, pd.DataFrame]:
    res = compute_business_after_detailed(series_df, opening, closing, operating_days, closed_days)
    return res["biz_avg"], res["after_avg"], res["after_total"], res["after_df"]
