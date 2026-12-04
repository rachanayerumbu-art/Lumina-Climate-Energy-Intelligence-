import React, { useState, useEffect } from 'react'
import MeterUpload from '../components/MeterUpload.jsx'
import ConsumptionChart from '../components/ConsumptionChart.jsx'
import WasteFindingCard from '../components/WasteFindingCard.jsx'
import WasteSummary from '../components/WasteSummary.jsx'
import { api } from '../services/api.js'

const ALL_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export default function WasteDetection() {
  const [upload, setUpload] = useState(null)
  const [uploadHistory, setUploadHistory] = useState([])
  const [summary, setSummary] = useState(null)
  const [patterns, setPatterns] = useState(null)
  const [findings, setFindings] = useState([])
  const [afterHours, setAfterHours] = useState(null)
  const [wasteMeta, setWasteMeta] = useState(null)
  const [anomalies, setAnomalies] = useState(null)
  const [limitations, setLimitations] = useState([])
  const [backendOk, setBackendOk] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Schedule & integration inputs
  const [opening, setOpening] = useState('08:00')
  const [closing, setClosing] = useState('22:00')
  const [operatingDays, setOperatingDays] = useState(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'])
  const [tariff, setTariff] = useState('')
  const [currency, setCurrency] = useState('USD')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const closedDays = ALL_DAYS.filter((d) => !operatingDays.includes(d))

  const refreshHistory = async () => {
    try {
      const r = await api.uploads()
      setUploadHistory(r.data.uploads || [])
    } catch {
      // ignore if offline
    }
  }

  useEffect(() => {
    api
      .health()
      .then(() => {
        setBackendOk(true)
        refreshHistory()
      })
      .catch(() => setBackendOk(false))
  }, [])

  const handleUploadReady = (data) => {
    setUpload(data)
    setSummary(null)
    setPatterns(null)
    setFindings([])
    setAfterHours(null)
    setWasteMeta(null)
    setAnomalies(null)
    setLimitations([])
    setError('')
    if (data?.date_range) {
      setStartDate(data.date_range.min_date || '')
      setEndDate(data.date_range.max_date || '')
    } else {
      setStartDate('')
      setEndDate('')
    }
    refreshHistory()
  }

  const toggleDay = (day) => {
    setOperatingDays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    )
  }

  const runAnalysisAndDetection = async (mode = 'both') => {
    if (!upload) return
    setLoading(true)
    setError('')
    const parsedTariff = tariff && parseFloat(tariff) > 0 ? parseFloat(tariff) : null
    try {
      if (mode === 'analyze' || mode === 'both') {
        await api.analyze({
          upload_id: upload.upload_id,
          opening_time: opening,
          closing_time: closing,
          operating_days: operatingDays,
          closed_days: closedDays,
          tariff_rate: parsedTariff,
          currency,
          start_date: startDate || null,
          end_date: endDate || null,
        })
        const [s, p] = await Promise.all([
          api.summary(upload.upload_id),
          api.patterns(upload.upload_id),
        ])
        setSummary(s.data)
        setPatterns(p.data)
      }

      if (mode === 'detect' || mode === 'both') {
        const r = await api.detect({
          upload_id: upload.upload_id,
          opening_time: opening,
          closing_time: closing,
          operating_days: operatingDays.join(','),
          closed_days: closedDays.join(','),
          tariff_rate: parsedTariff,
          start_date: startDate || undefined,
          end_date: endDate || undefined,
        })
        setFindings(r.data.findings || [])
        setAfterHours(r.data.after_hours_kwh)
        setWasteMeta({
          estimated_essential_baseline_kwh: r.data.estimated_essential_baseline_kwh,
          estimated_avoidable_after_hours_kwh: r.data.estimated_avoidable_after_hours_kwh,
        })
        setAnomalies(r.data.anomaly_count)
        setLimitations(r.data.limitations || [])
      }
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setLoading(false)
    }
  }

  const downloadReport = async (fmt = 'txt') => {
    try {
      const r = await api.report(upload?.upload_id, fmt === 'json' ? 'json' : 'json')
      const content =
        fmt === 'json'
          ? JSON.stringify(r.data.structured, null, 2)
          : r.data.report
      const mime = fmt === 'json' ? 'application/json' : 'text/plain'
      const ext = fmt === 'json' ? 'json' : 'txt'
      const blob = new Blob([content], { type: mime })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `wattwise_waste_report.${ext}`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    }
  }

  return (
    <div className="container">
      <header className="topbar">
        <div className="brand-title">
          <div className="brand-mark">W</div>
          <div>
            <h1>WattWise AI — Meter Analysis & Waste Detection</h1>
            <p className="subtitle">
              Rachitha&apos;s Energy Intelligence Module for Shops & Small Enterprises
            </p>
          </div>
        </div>
        <div className="topbar-actions">
          <span className={`pill ${backendOk ? 'ok' : backendOk === false ? 'err' : ''}`}>
            {backendOk === true ? 'API Connected' : backendOk === false ? 'API Offline' : 'Checking API...'}
          </span>
          <button
            className="secondary"
            disabled={!findings.length}
            onClick={() => downloadReport('txt')}
          >
            Download Report (.txt)
          </button>
          <button
            className="secondary"
            disabled={!findings.length}
            onClick={() => downloadReport('json')}
          >
            Export JSON
          </button>
        </div>
      </header>

      <MeterUpload
        onUploaded={handleUploadReady}
        uploadHistory={uploadHistory}
        onSelectHistory={handleUploadReady}
      />

      <div className="card">
        <div className="card-header">
          <div>
            <h2>2. Operating Schedule, Date Range & Tariff Configuration</h2>
            <p className="subtitle">
              Accepts shared business hours (Maithri&apos;s module) and optional flat tariff rate (Rachana&apos;s Bill Detective module).
            </p>
          </div>
        </div>

        <div className="form-grid">
          <div className="field">
            <label htmlFor="opening-time">Opening Time</label>
            <input
              id="opening-time"
              type="time"
              value={opening}
              onChange={(e) => setOpening(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="closing-time">Closing Time</label>
            <input
              id="closing-time"
              type="time"
              value={closing}
              onChange={(e) => setClosing(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="start-date">Date Range Start</label>
            <input
              id="start-date"
              type="date"
              value={startDate}
              min={upload?.date_range?.min_date || ''}
              max={upload?.date_range?.max_date || ''}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="end-date">Date Range End</label>
            <input
              id="end-date"
              type="date"
              value={endDate}
              min={upload?.date_range?.min_date || ''}
              max={upload?.date_range?.max_date || ''}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="tariff-rate">Optional Tariff ({currency}/kWh)</label>
            <input
              id="tariff-rate"
              type="number"
              step="0.01"
              min="0"
              placeholder="e.g. 0.18 (optional)"
              value={tariff}
              onChange={(e) => setTariff(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="currency-select">Currency</label>
            <select
              id="currency-select"
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            >
              <option value="USD">USD ($)</option>
              <option value="INR">INR (Rs)</option>
              <option value="EUR">EUR (€)</option>
            </select>
          </div>
        </div>

        <div>
          <span className="subtitle">
            Operating Days (click to toggle; unselected days are treated as Closed Days: {closedDays.join(', ') || 'None'}):
          </span>
          <div className="day-chips">
            {ALL_DAYS.map((day) => {
              const isOpen = operatingDays.includes(day)
              return (
                <button
                  key={day}
                  type="button"
                  className={`day-chip ${isOpen ? 'open' : 'closed'}`}
                  onClick={() => toggleDay(day)}
                >
                  {day} ({isOpen ? 'Open' : 'Closed'})
                </button>
              )
            })}
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 16 }}>
          <button
            disabled={!upload || loading}
            onClick={() => runAnalysisAndDetection('both')}
          >
            {loading ? 'Processing...' : 'Analyze & Detect Waste'}
          </button>
          <button
            className="blue-btn"
            disabled={!upload || loading}
            onClick={() => runAnalysisAndDetection('analyze')}
          >
            Analyze Consumption Only
          </button>
          <button
            className="secondary"
            disabled={!upload || !summary || loading}
            onClick={() => runAnalysisAndDetection('detect')}
          >
            Re-run Waste Rules
          </button>
        </div>

        {loading && <p className="loading" style={{ marginTop: 10 }}>Analyzing validated meter intervals...</p>}
        {error && <div className="alert err">{error}</div>}
      </div>

      {limitations.length > 0 && (
        <div className="alert info" style={{ marginBottom: 20 }}>
          <strong>Data & Calculation Limitations:</strong>
          <ul style={{ marginLeft: 18, marginTop: 4 }}>
            {limitations.map((lim, i) => (
              <li key={i}>{lim}</li>
            ))}
          </ul>
        </div>
      )}

      <WasteSummary
        summary={summary}
        afterHours={afterHours}
        wasteMeta={wasteMeta}
        anomalies={anomalies}
        tariff={tariff ? `${currency} ${tariff}` : null}
      />

      <ConsumptionChart patterns={patterns} />

      <div className="card">
        <div className="card-header">
          <h2>3. Explainable Energy Waste Findings</h2>
          <span className="subtitle">
            Every finding includes measured evidence, statistical method, and transparent potential-vs-verified distinction.
          </span>
        </div>
        {findings.length === 0 ? (
          <div className="empty">
            No findings generated yet. Upload a meter CSV and click &ldquo;Analyze & Detect Waste&rdquo;.
          </div>
        ) : (
          findings.map((f, i) => <WasteFindingCard key={i} f={f} currency={currency} />)
        )}
      </div>

      {findings.length > 0 && (
        <div className="card">
          <div className="card-header">
            <h2>4. Prioritized Recommended Actions</h2>
            <span className="subtitle">Ready for Poojashree&apos;s Optimization Lab & AI Advisor integration</span>
          </div>
          <ul className="actions-list">
            {findings.map((f, i) => (
              <li key={i}>
                <span className={`badge ${f.severity}`} style={{ marginRight: 8 }}>
                  {f.severity}
                </span>
                <strong>{f.title}:</strong> {f.recommendation}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
