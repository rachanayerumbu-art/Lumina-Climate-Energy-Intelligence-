import React from 'react'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  Legend,
} from 'recharts'

const TOOLTIP_STYLE = {
  backgroundColor: '#0b1323',
  border: '1px solid #1e2d4a',
  borderRadius: '8px',
  color: '#e2e8f0',
  fontSize: '12px',
}

export default function ConsumptionChart({ patterns }) {
  if (!patterns || !patterns.hourly) {
    return (
      <div className="empty">
        Consumption charts will appear after running consumption analysis on valid meter data.
      </div>
    )
  }

  const { hourly, daily, hourly_distribution, business_vs_after } = patterns

  return (
    <div className="charts-grid">
      <div className="chart-card">
        <h2>Hourly Energy Consumption (Total kWh by Hour)</h2>
        <p className="chart-sub">Aggregate electricity measured across each hour of the day (00:00–23:00).</p>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={hourly}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
            <XAxis dataKey="label" stroke="#94a3b8" tick={{ fontSize: 11 }} interval={2} />
            <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} unit=" kWh" />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Line
              type="monotone"
              dataKey="kwh"
              name="Total kWh"
              stroke="#10b981"
              strokeWidth={2.5}
              dot={{ r: 3, fill: '#10b981' }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="chart-card">
        <h2>Daily Energy Consumption</h2>
        <p className="chart-sub">Total valid kWh consumed per calendar day in the selected date range.</p>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={daily}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
            <XAxis dataKey="date" stroke="#94a3b8" tick={{ fontSize: 11 }} />
            <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} unit=" kWh" />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Bar dataKey="kwh" name="Daily kWh" fill="#38bdf8" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="chart-card">
        <h2>Consumption Distribution by Hour (Average kWh/Interval)</h2>
        <p className="chart-sub">Mean load profile per hour — helps distinguish overnight baseload from daytime load.</p>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={hourly_distribution}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
            <XAxis dataKey="label" stroke="#94a3b8" tick={{ fontSize: 11 }} interval={2} />
            <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} unit=" kWh" />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Bar dataKey="avg_kwh" name="Avg kWh" fill="#3b82f6" radius={[5, 5, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="chart-card">
        <h2>Business Hours vs. After-Hours Comparison</h2>
        <p className="chart-sub">Measured total kWh and average kWh/interval inside vs. outside configured operating hours.</p>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={business_vs_after || []}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
            <XAxis dataKey="period" stroke="#94a3b8" tick={{ fontSize: 12 }} />
            <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Legend />
            <Bar dataKey="total_kwh" name="Total kWh" fill="#10b981" radius={[6, 6, 0, 0]} />
            <Bar dataKey="avg_kwh" name="Avg kWh / interval" fill="#f59e0b" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
