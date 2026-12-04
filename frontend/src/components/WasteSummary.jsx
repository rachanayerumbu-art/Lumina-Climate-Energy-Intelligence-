import React from 'react'

export default function WasteSummary({ summary, afterHours, wasteMeta, anomalies, tariff }) {
  if (!summary) {
    return (
      <div className="empty">
        Run analysis to calculate total consumption, business vs. after-hours averages, and peak periods.
      </div>
    )
  }

  const ahVal = afterHours !== null && afterHours !== undefined ? afterHours : summary.after_hours_total_kwh
  const avoidable = wasteMeta?.estimated_avoidable_after_hours_kwh
  const essential = wasteMeta?.estimated_essential_baseline_kwh

  return (
    <div className="grid">
      <div className="stat">
        <div className="lbl">Total Measured Consumption</div>
        <div className="val">{summary.total_kwh} kWh</div>
        <div className="sub">
          {summary.valid_intervals_analyzed} intervals across {summary.observed_days} day(s)
        </div>
      </div>

      <div className="stat blue">
        <div className="lbl">Avg per Reading Interval</div>
        <div className="val">{summary.avg_per_interval} kWh</div>
        <div className="sub">
          Business avg: {summary.business_hours_avg} | After-hours avg: {summary.after_hours_avg}
        </div>
      </div>

      <div className="stat amber">
        <div className="lbl">After-Hours & Closed Usage</div>
        <div className="val">{ahVal ?? '-'} kWh</div>
        <div className="sub">
          {avoidable != null
            ? `Est. baseline: ${essential} kWh | Avoidable: ${avoidable} kWh`
            : 'Run waste detection to separate essential baseline'}
        </div>
      </div>

      <div className="stat red">
        <div className="lbl">Detected Spike Anomalies</div>
        <div className="val">{anomalies ?? '-'}</div>
        <div className="sub">
          {summary.peak_timestamp
            ? `Max interval: ${summary.peak_timestamp_kwh} kWh @ ${summary.peak_timestamp}`
            : 'Run waste detection to check spikes'}
        </div>
      </div>

      <div className="stat">
        <div className="lbl">Peak & Lowest Hour</div>
        <div className="val" style={{ fontSize: 20 }}>
          {summary.peak_period} / {summary.lowest_period}
        </div>
        <div className="sub">
          {tariff ? `Tariff applied: ${tariff}/kWh` : 'No tariff supplied (cost omitted)'}
        </div>
      </div>
    </div>
  )
}
