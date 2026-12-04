import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional


TIMESTAMP_FORMATS = (
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%m/%d/%Y %H:%M",
    "%Y/%m/%d %H:%M",
)


def parse_timestamp(val):
    if pd.isna(val):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null", "nat"):
        return None
    # Reject bare numbers in standard CSV timestamp parsing (I-BLEND unix timestamps are converted beforehand)
    try:
        float(s)
        return None
    except ValueError:
        pass
    for fmt in TIMESTAMP_FORMATS:
        try:
            return pd.to_datetime(s, format=fmt)
        except Exception:
            continue
    try:
        parsed = pd.to_datetime(s, errors="coerce")
        return None if pd.isna(parsed) else parsed
    except Exception:
        return None


def _is_missing_cell(val) -> bool:
    if val is None or pd.isna(val):
        return True
    if isinstance(val, str) and val.strip().lower() in ("", "nan", "none", "null", "na", "n/a"):
        return True
    return False


def validate(df: pd.DataFrame, reading_type: str = "interval") -> Dict[str, Any]:
    if df is None or df.empty:
        raise ValueError("Empty CSV file: no records found.")

    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    col_lower_map = {c.lower(): c for c in df.columns}

    if "timestamp" not in col_lower_map:
        raise ValueError("Missing required 'timestamp' column.")
    if col_lower_map["timestamp"] != "timestamp":
        df = df.rename(columns={col_lower_map["timestamp"]: "timestamp"})

    val_col = "energy_kwh" if reading_type == "interval" else "reading_kwh"
    if val_col not in df.columns:
        if val_col in col_lower_map:
            df = df.rename(columns={col_lower_map[val_col]: val_col})
        else:
            other_col = "reading_kwh" if reading_type == "interval" else "energy_kwh"
            if other_col in col_lower_map:
                expected_label = "Cumulative meter readings" if other_col == "reading_kwh" else "Interval consumption"
                raise ValueError(
                    f"Missing '{val_col}' column for {reading_type} data. "
                    f"Found '{other_col}' instead — switch data type to '{expected_label}'."
                )
            raise ValueError(f"Missing required '{val_col}' column for {reading_type} data.")

    issues: List[Dict[str, Any]] = []
    invalid_row_indices = set()

    df["parsed_ts"] = df["timestamp"].apply(parse_timestamp)
    invalid_ts_mask = df["parsed_ts"].isna()

    for idx in df[invalid_ts_mask].index:
        invalid_row_indices.add(int(idx))
        issues.append({
            "row": int(idx) + 2,
            "issue": "invalid_timestamp",
            "severity": "error",
            "value": None if pd.isna(df.loc[idx, "timestamp"]) else str(df.loc[idx, "timestamp"]),
            "detail": "Timestamp could not be parsed; row excluded from analysis.",
            "excluded_from_analysis": True,
        })

    # Classify reading values cleanly without double-reporting missing vs non-numeric
    parsed_values = []
    missing_val_count = 0
    non_numeric_count = 0
    negative_count = 0

    for idx in df.index:
        raw_val = df.loc[idx, val_col]
        if _is_missing_cell(raw_val):
            missing_val_count += 1
            parsed_values.append(np.nan)
            invalid_row_indices.add(int(idx))
            issues.append({
                "row": int(idx) + 2,
                "issue": "missing_value",
                "severity": "error",
                "value": None,
                "detail": f"Missing '{val_col}' reading; row excluded from analysis.",
                "excluded_from_analysis": True,
            })
            continue

        try:
            num_val = float(raw_val)
            if not np.isfinite(num_val):
                raise ValueError("Non-finite value")
        except (ValueError, TypeError):
            non_numeric_count += 1
            parsed_values.append(np.nan)
            invalid_row_indices.add(int(idx))
            issues.append({
                "row": int(idx) + 2,
                "issue": "non_numeric",
                "severity": "error",
                "value": str(raw_val),
                "detail": f"Non-numeric '{val_col}' value '{raw_val}'; row excluded from analysis.",
                "excluded_from_analysis": True,
            })
            continue

        parsed_values.append(num_val)
        if num_val < 0:
            negative_count += 1
            invalid_row_indices.add(int(idx))
            issues.append({
                "row": int(idx) + 2,
                "issue": "negative_reading",
                "severity": "error",
                "value": num_val,
                "detail": f"Negative meter reading ({num_val} kWh) is invalid; row excluded from analysis.",
                "excluded_from_analysis": True,
            })

    df["value"] = pd.Series(parsed_values, index=df.index, dtype="float64")

    # Duplicate timestamps (keep first valid occurrence, flag subsequent duplicates)
    valid_ts_mask = df["parsed_ts"].notna()
    dup_subsequent = valid_ts_mask & df["parsed_ts"].duplicated(keep="first")
    dup_count = int(dup_subsequent.sum())
    for idx in df[dup_subsequent].index:
        invalid_row_indices.add(int(idx))
        issues.append({
            "row": int(idx) + 2,
            "issue": "duplicate_timestamp",
            "severity": "error",
            "value": str(df.loc[idx, "timestamp"]),
            "detail": "Duplicate timestamp; first valid occurrence retained and duplicate excluded.",
            "excluded_from_analysis": True,
        })

    # Unusually large readings (statistical warning; retained unless physically non-finite)
    positive_vals = df.loc[(df["value"].notna()) & (df["value"] >= 0), "value"]
    large_count = 0
    if len(positive_vals) >= 4:
        q1, q3 = positive_vals.quantile(0.25), positive_vals.quantile(0.75)
        iqr = q3 - q1
        if iqr > 0:
            upper = q3 + 3.0 * iqr
        elif positive_vals.std() > 0:
            upper = positive_vals.mean() + 4.0 * positive_vals.std()
        else:
            upper = positive_vals.max() * 2.0

        large_mask = (df["value"] > upper) & df["value"].notna()
        for idx in df[large_mask].index:
            large_count += 1
            issues.append({
                "row": int(idx) + 2,
                "issue": "unusually_large",
                "severity": "warning",
                "value": float(df.loc[idx, "value"]),
                "detail": f"Reading ({round(float(df.loc[idx, 'value']), 3)} kWh) exceeds statistical upper bound ({round(float(upper), 3)} kWh); retained for spike analysis.",
                "excluded_from_analysis": False,
            })

    # Cumulative meter reset detection (negative diff between consecutive valid cumulative readings)
    meter_resets = 0
    if reading_type == "cumulative":
        valid_cum = df[(~df.index.isin(invalid_row_indices)) & df["parsed_ts"].notna() & df["value"].notna()].copy()
        valid_cum = valid_cum.sort_values("parsed_ts")
        if len(valid_cum) >= 2:
            prev_idx = None
            for idx, row in valid_cum.iterrows():
                if prev_idx is not None:
                    diff = float(row["value"]) - float(valid_cum.loc[prev_idx, "value"])
                    if diff < 0:
                        meter_resets += 1
                        issues.append({
                            "row": int(idx) + 2,
                            "issue": "meter_reset",
                            "severity": "warning",
                            "value": float(row["value"]),
                            "detail": (
                                f"Possible meter reset or rollover: cumulative reading dropped from "
                                f"{round(float(valid_cum.loc[prev_idx, 'value']), 3)} to {round(float(row['value']), 3)} kWh "
                                f"(diff {round(diff, 3)} kWh). Negative interval excluded."
                            ),
                            "excluded_from_analysis": True,
                        })
                prev_idx = idx

    # Missing intervals & irregular sampling check
    ts_sorted = df.loc[valid_ts_mask & (~df.index.isin(invalid_row_indices)), "parsed_ts"].sort_values()
    if len(ts_sorted) < 2:
        ts_sorted = df.loc[valid_ts_mask, "parsed_ts"].drop_duplicates().sort_values()

    missing_intervals = 0
    irregular_intervals = False
    if len(ts_sorted) >= 2:
        diffs = ts_sorted.diff().dropna()
        positive_diffs = diffs[diffs > pd.Timedelta(0)]
        if len(positive_diffs) > 0:
            med = positive_diffs.median()
            unique_diffs = positive_diffs.unique()
            if len(unique_diffs) > 1:
                # Check if variation exceeds 10% of median interval
                rel_dev = ((positive_diffs - med).abs() / med).max()
                if rel_dev > 0.1:
                    irregular_intervals = True
                    issues.append({
                        "row": None,
                        "issue": "irregular_intervals",
                        "severity": "warning",
                        "value": f"median {med}",
                        "detail": f"Sampling intervals vary across {len(unique_diffs)} distinct step sizes (median {med}).",
                        "excluded_from_analysis": False,
                    })

            gaps = positive_diffs[positive_diffs > 1.5 * med]
            prev_ts_series = ts_sorted.shift(1)
            for idx in gaps.index:
                missing_intervals += 1
                gap_start = prev_ts_series.loc[idx]
                gap_end = ts_sorted.loc[idx]
                issues.append({
                    "row": int(idx) + 2,
                    "issue": "missing_interval",
                    "severity": "warning",
                    "value": str(gap_end),
                    "detail": f"Time gap of {gaps.loc[idx]} between {gap_start} and {gap_end} (expected ~{med}).",
                    "excluded_from_analysis": False,
                })

    total = len(df)
    invalid_count = len(invalid_row_indices)
    valid_count = max(0, total - invalid_count)

    # Detect simulated vs uploaded source label
    data_source = "uploaded"
    if "data_source" in col_lower_map:
        ds_col = col_lower_map["data_source"]
        if df[ds_col].astype(str).str.lower().str.contains("simulated").any():
            data_source = "simulated"

    warnings: List[str] = []
    if int(invalid_ts_mask.sum()) > 0:
        warnings.append(f"{int(invalid_ts_mask.sum())} invalid timestamp(s) excluded.")
    if missing_val_count > 0:
        warnings.append(f"{missing_val_count} missing reading value(s) excluded.")
    if non_numeric_count > 0:
        warnings.append(f"{non_numeric_count} non-numeric reading(s) excluded.")
    if negative_count > 0:
        warnings.append(f"{negative_count} negative reading(s) excluded.")
    if dup_count > 0:
        warnings.append(f"{dup_count} duplicate timestamp(s) excluded (kept first occurrence).")
    if meter_resets > 0:
        warnings.append(f"{meter_resets} cumulative meter reset(s) detected; negative differences excluded.")
    if missing_intervals > 0:
        warnings.append(f"{missing_intervals} missing time interval gap(s) detected.")
    if irregular_intervals:
        warnings.append("Irregular sampling intervals detected across timestamps.")
    if large_count > 0:
        warnings.append(f"{large_count} unusually large reading(s) flagged for review (retained for spike analysis).")

    date_range = None
    if len(ts_sorted) > 0:
        date_range = {
            "min_date": ts_sorted.min().strftime("%Y-%m-%d"),
            "max_date": ts_sorted.max().strftime("%Y-%m-%d"),
        }

    return {
        "total": total,
        "valid": valid_count,
        "invalid": invalid_count,
        "duplicate": dup_count,
        "missing_values": missing_val_count,
        "missing_intervals": missing_intervals,
        "missing_readings": missing_val_count + missing_intervals,
        "irregular_intervals": irregular_intervals,
        "meter_resets": meter_resets,
        "data_source": data_source,
        "date_range": date_range,
        "warnings": warnings,
        "issues": issues,
        "invalid_row_indices": sorted(invalid_row_indices),
        "df": df,
        "val_col": val_col,
    }
