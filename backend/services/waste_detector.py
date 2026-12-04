import pandas as pd
import numpy as np
from typing import List, Optional, Dict, Any, Tuple
from backend.services.pattern_analyzer import compute_business_after_detailed


def _evidence_quality(sample_count: int) -> str:
    if sample_count >= 24:
        return "high"
    if sample_count >= 5:
        return "medium"
    return "low"


def _format_periods(timestamps: pd.Series, limit: int = 8) -> List[str]:
    formatted = [pd.Timestamp(t).strftime("%Y-%m-%d %H:%M") for t in timestamps]
    if len(formatted) <= limit:
        return formatted
    return formatted[:limit] + [f"... (+{len(formatted) - limit} more intervals)"]


def detect_waste_detailed(
    series_df: pd.DataFrame,
    opening: str,
    closing: str,
    operating_days: List[str],
    closed_days: List[str],
    tariff_rate: Optional[float] = None,
) -> Tuple[List[Dict[str, Any]], float, int, Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    limitations: List[str] = []

    if series_df is None or series_df.empty:
        limitations.append("No valid meter readings available in the selected range.")
        return [], 0.0, 0, {
            "estimated_essential_baseline_kwh": 0.0,
            "estimated_avoidable_after_hours_kwh": 0.0,
            "limitations": limitations,
        }

    s = series_df.sort_values("timestamp").reset_index(drop=True)
    total_kwh = float(s["energy_kwh"].sum())
    observed_days = max(1, int(s["timestamp"].dt.date.nunique()))
    tr = float(tariff_rate) if (tariff_rate is not None and tariff_rate > 0) else None
    if tr is None:
        limitations.append("No electricity tariff supplied; cost estimates omitted (connect Rachana's Tariff module or enter a rate).")

    biz_res = compute_business_after_detailed(s, opening, closing, operating_days, closed_days)
    after_df = biz_res["after_df"]
    after_total = biz_res["after_total"]
    biz_avg = biz_res["biz_avg"]

    estimated_essential_baseline_kwh = 0.0
    estimated_avoidable_kwh = 0.0

    # A. After-hours energy consumption (distinguishing essential continuous baseline vs excess)
    if after_total > 0 and len(after_df) > 0:
        after_vals = after_df["energy_kwh"]
        if len(after_vals) >= 4:
            # Lower quartile represents steady essential load (e.g. refrigeration, security)
            baseline_per_interval = float(after_vals.quantile(0.25))
            estimated_essential_baseline_kwh = min(after_total, baseline_per_interval * len(after_df))
            estimated_avoidable_kwh = max(0.0, after_total - estimated_essential_baseline_kwh)
            baseline_note = (
                f"Estimated continuous essential baseload (25th-percentile floor ~{round(baseline_per_interval, 2)} kWh/interval, "
                f"e.g. refrigeration/security) accounts for ~{round(estimated_essential_baseline_kwh, 2)} kWh; "
                f"remaining ~{round(estimated_avoidable_kwh, 2)} kWh above that baseline is potential avoidable waste."
            )
        else:
            estimated_essential_baseline_kwh = 0.0
            estimated_avoidable_kwh = after_total
            baseline_note = (
                "Fewer than 4 after-hours intervals observed; essential refrigeration/security baseline "
                "could not be statistically separated from avoidable load."
            )
            limitations.append("Few after-hours intervals (<4): essential vs avoidable baseline split is approximate.")

        share_pct = round((after_total / total_kwh) * 100, 1) if total_kwh > 0 else 0.0
        severity = "high" if (share_pct >= 25.0 or (biz_avg > 0 and biz_res["after_avg"] > 0.5 * biz_avg)) else "medium"
        measured_cost = round(after_total * tr, 2) if tr else None
        est_monthly_cost = round((after_total / observed_days) * 30.0 * tr, 2) if tr else None
        potential_monthly_savings_cost = (
            round((estimated_avoidable_kwh / observed_days) * 30.0 * tr, 2) if (tr and estimated_avoidable_kwh > 0) else None
        )

        periods = _format_periods(after_df["timestamp"], limit=8)
        sample_readings = [
            f"{pd.Timestamp(r['timestamp']).strftime('%Y-%m-%d %H:%M')}: {round(float(r['energy_kwh']), 2)} kWh"
            for _, r in after_df.head(5).iterrows()
        ]

        findings.append({
            "title": "After-hours electricity consumption detected",
            "category": "after_hours",
            "severity": severity,
            "description": (
                f"Measured {round(after_total, 2)} kWh ({share_pct}% of total) outside {opening}-{closing} "
                f"over {observed_days} day(s). {baseline_note}"
            ),
            "evidence": (
                f"{len(after_df)} intervals outside configured operating hours ({opening}-{closing} on {', '.join(operating_days)}) "
                f"averaged {round(biz_res['after_avg'], 2)} kWh/interval (max {round(float(after_vals.max()), 2)} kWh). "
                f"Sample readings: {'; '.join(sample_readings)}."
            ),
            "detection_method": (
                "Operating-hours schedule mask plus 25th-percentile baseload separation to avoid misclassifying "
                "continuous essential equipment (refrigerators, security) as waste."
            ),
            "recommendation": (
                "Audit non-essential lighting, signage, display warmers, HVAC, and office equipment after closing. "
                "Keep essential loads (refrigeration, security) on dedicated circuits."
            ),
            "energy_impact_kwh": round(estimated_avoidable_kwh if len(after_vals) >= 4 else after_total, 2),
            "cost_impact": measured_cost,
            "estimated_monthly_cost": est_monthly_cost,
            "confidence": 0.88 if len(after_df) >= 8 else 0.7,
            "evidence_quality": _evidence_quality(len(after_df)),
            "supporting_periods": periods,
            "measurement_basis": {
                "measured_after_hours_kwh": round(after_total, 2),
                "estimated_essential_baseline_kwh": round(estimated_essential_baseline_kwh, 2),
                "potential_savings_kwh": round(estimated_avoidable_kwh, 2),
                "measured_period_cost": measured_cost,
                "estimated_monthly_cost": est_monthly_cost,
                "potential_monthly_savings_cost": potential_monthly_savings_cost,
                "actual_verified_savings_kwh": None,
                "note": "Potential savings are estimates above essential baseload and are not guaranteed until verified post-action.",
            },
        })

    # B. Unusual consumption spikes (robust median + IQR & MAD; works on sparse data without noise false positives)
    vals = s["energy_kwh"]
    spike_count = 0
    if len(vals) < 5:
        limitations.append(
            f"Sparse dataset ({len(vals)} valid interval(s)): statistical spike detection requires at least 5 intervals."
        )
    else:
        med = float(vals.median())
        q1, q3 = float(vals.quantile(0.25)), float(vals.quantile(0.75))
        iqr = q3 - q1
        mad = float((vals - med).abs().median())
        mad_sigma = 1.4826 * mad

        if iqr > 0:
            stat_upper = max(q3 + 1.5 * iqr, med + 3.0 * mad_sigma)
        elif mad_sigma > 0:
            stat_upper = med + 3.0 * mad_sigma
        elif vals.std() > 0:
            stat_upper = float(med + 2.5 * vals.std())
        else:
            stat_upper = float(vals.max()) + 1.0

        # Guard against small normal fluctuations around low baselines
        upper = max(stat_upper, med * 1.35 + 0.25)
        spikes = s[vals > upper]
        if len(spikes) > 0:
            spike_count = len(spikes)
            spike_total = float(spikes["energy_kwh"].sum())
            spike_excess = float((spikes["energy_kwh"] - med).clip(lower=0).sum())
            measured_spike_cost = round(spike_total * tr, 2) if tr else None
            est_monthly_excess_cost = round((spike_excess / observed_days) * 30.0 * tr, 2) if tr else None
            periods = _format_periods(spikes["timestamp"], limit=8)
            spike_details = ", ".join(
                f"{pd.Timestamp(r['timestamp']).strftime('%Y-%m-%d %H:%M')} ({round(float(r['energy_kwh']), 2)} kWh)"
                for _, r in spikes.head(6).iterrows()
            )
            findings.append({
                "title": "Unusual consumption spikes detected",
                "category": "spike",
                "severity": "high" if (len(spikes) >= 3 or float(spikes["energy_kwh"].max()) > med * 3.0) else "medium",
                "description": (
                    f"{len(spikes)} interval(s) exceeded the robust baseline threshold ({round(upper, 2)} kWh vs median {round(med, 2)} kWh)."
                ),
                "evidence": f"Measured spike intervals: {spike_details}. Excess above median baseline: {round(spike_excess, 2)} kWh.",
                "detection_method": "Robust Median + IQR / MAD anomaly detection (max(Q3 + 1.5*IQR, median + 3*MAD)).",
                "recommendation": (
                    "Review operational logs during spike timestamps (simultaneous high-draw startups, restocking/defrost cycles, or extra equipment). "
                    "Do not assume appliance fault without sub-meter or inspection evidence."
                ),
                "energy_impact_kwh": round(spike_excess, 2),
                "cost_impact": measured_spike_cost,
                "estimated_monthly_cost": est_monthly_excess_cost,
                "confidence": 0.82 if len(vals) >= 24 else 0.72,
                "evidence_quality": _evidence_quality(len(vals)),
                "supporting_periods": periods,
                "measurement_basis": {
                    "measured_spike_total_kwh": round(spike_total, 2),
                    "estimated_excess_above_median_kwh": round(spike_excess, 2),
                    "potential_savings_kwh": round(spike_excess, 2),
                    "measured_period_cost": measured_spike_cost,
                    "estimated_monthly_cost": est_monthly_excess_cost,
                    "actual_verified_savings_kwh": None,
                    "note": "Spike excess is compared to historical median and may reflect legitimate peak activity.",
                },
            })

    # C. Continuous consumption on closed days & overnight baseline evaluation
    closed_set = {d.strip()[:3].capitalize() for d in (closed_days or []) if d and d.strip()}
    closed_df = s[s["timestamp"].dt.day_name().str[:3].isin(closed_set)]
    if not closed_set:
        limitations.append("No closed days configured; closed-day continuous load check skipped.")
    elif len(closed_df) == 0:
        limitations.append(
            f"Dataset contains no readings on configured closed day(s) ({', '.join(sorted(closed_set))}); closed-day analysis could not be evaluated."
        )
    else:
        closed_total = float(closed_df["energy_kwh"].sum())
        if closed_total > 0:
            closed_avg = float(closed_df["energy_kwh"].mean())
            # Compare closed-day avg against typical overnight low baseload (20th percentile of all readings)
            overnight_df = s[(s["timestamp"].dt.hour >= 0) & (s["timestamp"].dt.hour < 6)]
            ref_baseload = (
                float(overnight_df["energy_kwh"].quantile(0.25))
                if len(overnight_df) >= 3
                else float(s["energy_kwh"].quantile(0.2))
            )
            est_essential_closed = min(closed_total, ref_baseload * len(closed_df))
            est_excess_closed = max(0.0, closed_total - est_essential_closed)
            is_elevated = (biz_avg > 0 and closed_avg > 0.4 * biz_avg) or (ref_baseload > 0 and closed_avg > 1.6 * ref_baseload)

            measured_closed_cost = round(closed_total * tr, 2) if tr else None
            est_monthly_closed_cost = round((closed_total / observed_days) * 30.0 * tr, 2) if tr else None
            closed_periods = _format_periods(closed_df["timestamp"], limit=6)

            findings.append({
                "title": "Elevated consumption on closed days" if is_elevated else "Continuous baseline load on closed days",
                "category": "continuous",
                "severity": "high" if (biz_avg > 0 and closed_avg > 0.6 * biz_avg) else ("medium" if is_elevated else "low"),
                "description": (
                    f"Recorded {round(closed_total, 2)} kWh across {len(closed_df)} interval(s) on closed day(s) "
                    f"({', '.join(sorted(closed_set))}), averaging {round(closed_avg, 2)} kWh/interval vs "
                    f"overnight reference floor {round(ref_baseload, 2)} kWh/interval."
                ),
                "evidence": (
                    f"Closed-day intervals averaged {round(closed_avg, 2)} kWh (peak {round(float(closed_df['energy_kwh'].max()), 2)} kWh). "
                    f"Estimated essential baseline: ~{round(est_essential_closed, 2)} kWh; excess above floor: ~{round(est_excess_closed, 2)} kWh."
                ),
                "detection_method": "Closed-day schedule filter compared against overnight lower-quartile baseload floor.",
                "recommendation": (
                    "Verify whether lighting, HVAC, or display equipment operated as if open on closed days; "
                    "if only refrigeration and security are expected, confirm daytime closed-day draw matches overnight floor."
                    if is_elevated
                    else "Load appears consistent with continuous essential equipment (refrigeration/security). Confirm no non-essential circuits remain active."
                ),
                "energy_impact_kwh": round(est_excess_closed if is_elevated else closed_total, 2),
                "cost_impact": measured_closed_cost,
                "estimated_monthly_cost": est_monthly_closed_cost,
                "confidence": 0.8 if len(closed_df) >= 8 else 0.65,
                "evidence_quality": _evidence_quality(len(closed_df)),
                "supporting_periods": closed_periods,
                "measurement_basis": {
                    "measured_closed_day_kwh": round(closed_total, 2),
                    "estimated_essential_baseline_kwh": round(est_essential_closed, 2),
                    "potential_savings_kwh": round(est_excess_closed, 2),
                    "measured_period_cost": measured_closed_cost,
                    "estimated_monthly_cost": est_monthly_closed_cost,
                    "actual_verified_savings_kwh": None,
                    "note": "Continuous baseline may be essential equipment (e.g. commercial refrigerators).",
                },
            })

    # D. Unexpected consumption increases across days
    daily = s.copy()
    daily["date"] = daily["timestamp"].dt.date
    day_stats = daily.groupby("date").agg(kwh=("energy_kwh", "sum"), intervals=("energy_kwh", "count"))
    if len(day_stats) < 2:
        limitations.append("Fewer than 2 days of valid data: day-over-day increase analysis requires >= 2 days.")
    else:
        # Only compare days with reasonably comparable interval counts (>= 50% of median intervals/day)
        med_intervals = float(day_stats["intervals"].median())
        comparable = day_stats[day_stats["intervals"] >= max(1.0, 0.5 * med_intervals)]
        if len(comparable) >= 2:
            day_totals = comparable["kwh"]
            med_day = float(day_totals.median())
            prev_totals = day_totals.shift(1)
            pct_changes = day_totals.pct_change()
            flagged_days = []
            for d_idx in day_totals.index:
                pct = pct_changes.loc[d_idx]
                prev_val = prev_totals.loc[d_idx]
                cur_val = float(day_totals.loc[d_idx])
                if pd.notna(pct) and pct > 0.35 and (cur_val - float(prev_val)) >= 2.0:
                    flagged_days.append((str(d_idx), float(prev_val), cur_val, float(pct) * 100.0))

            if flagged_days:
                excess_sum = sum(max(0.0, cur - prev) for _, prev, cur, _ in flagged_days)
                comparisons_str = "; ".join(
                    f"{d}: {round(cur, 2)} kWh vs prior day {round(prev, 2)} kWh (+{round(pct, 1)}%)"
                    for d, prev, cur, pct in flagged_days
                )
                measured_inc_cost = round(excess_sum * tr, 2) if tr else None
                findings.append({
                    "title": "Unexpected day-over-day consumption increase",
                    "category": "increase",
                    "severity": "high" if any(pct > 75 for _, _, _, pct in flagged_days) else "medium",
                    "description": (
                        f"{len(flagged_days)} day(s) recorded >35% higher consumption than the preceding day "
                        f"(median daily load: {round(med_day, 2)} kWh)."
                    ),
                    "evidence": f"Daily comparisons: {comparisons_str}.",
                    "detection_method": "Day-over-day percentage and absolute delta comparison across comparable-coverage days (>35% and >=2 kWh).",
                    "recommendation": (
                        "Check schedule changes, extended operating hours, weather/cooling load, or high-draw equipment usage on flagged days. "
                        "Inspect circuits if unexplained, without assuming equipment failure absent sub-meter evidence."
                    ),
                    "energy_impact_kwh": round(excess_sum, 2),
                    "cost_impact": measured_inc_cost,
                    "estimated_monthly_cost": None,
                    "confidence": 0.74 if len(comparable) >= 4 else 0.62,
                    "evidence_quality": _evidence_quality(len(comparable) * 12),
                    "supporting_periods": [d for d, _, _, _ in flagged_days],
                    "measurement_basis": {
                        "measured_delta_kwh": round(excess_sum, 2),
                        "potential_savings_kwh": round(excess_sum, 2),
                        "measured_period_cost": measured_inc_cost,
                        "actual_verified_savings_kwh": None,
                        "note": "Day-over-day increases may correspond to higher customer traffic or weather.",
                    },
                })

    if not findings:
        findings.append({
            "title": "No significant waste indicators exceeded thresholds",
            "category": "info",
            "severity": "low",
            "description": "Measured electricity consumption stayed within configured operating hours and statistical baselines.",
            "evidence": f"Analyzed {len(s)} valid intervals totaling {round(total_kwh, 2)} kWh across {observed_days} day(s).",
            "detection_method": "Combined schedule-mask, robust IQR/MAD spike, closed-day baseline, and day-over-day checks.",
            "recommendation": "Continue monitoring and verify operating schedule settings match actual store hours.",
            "energy_impact_kwh": 0.0,
            "cost_impact": None,
            "estimated_monthly_cost": None,
            "confidence": 0.7 if len(s) >= 24 else 0.55,
            "evidence_quality": _evidence_quality(len(s)),
            "supporting_periods": [],
            "measurement_basis": {
                "measured_total_kwh": round(total_kwh, 2),
                "potential_savings_kwh": 0.0,
                "actual_verified_savings_kwh": None,
            },
        })

    return findings, after_total, spike_count, {
        "estimated_essential_baseline_kwh": round(estimated_essential_baseline_kwh, 2),
        "estimated_avoidable_after_hours_kwh": round(estimated_avoidable_kwh, 2),
        "limitations": limitations,
    }


def detect_waste(
    series_df: pd.DataFrame,
    opening: str,
    closing: str,
    operating_days: List[str],
    closed_days: List[str],
    tariff_rate: Optional[float] = None,
) -> Tuple[List[Dict[str, Any]], float, int]:
    findings, after_total, spike_count, _ = detect_waste_detailed(
        series_df, opening, closing, operating_days, closed_days, tariff_rate
    )
    return findings, after_total, spike_count
