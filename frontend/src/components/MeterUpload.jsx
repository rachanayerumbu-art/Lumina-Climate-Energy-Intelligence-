import React, { useState } from 'react'
import { api } from '../services/api.js'

const FORMAT_OPTIONS = [
  {
    id: 'interval',
    label: 'Interval Consumption (Format A)',
    hint: 'Columns: timestamp, energy_kwh',
  },
  {
    id: 'cumulative',
    label: 'Cumulative Meter Readings (Format B)',
    hint: 'Columns: timestamp, reading_kwh (auto-diffs & flags resets)',
  },
  {
    id: 'iblend',
    label: 'I-BLEND Power Log',
    hint: 'Columns: timestamp (Unix), Power (W)',
  },
]

export default function MeterUpload({ onUploaded, uploadHistory = [], onSelectHistory }) {
  const [file, setFile] = useState(null)
  const [type, setType] = useState('interval')
  const [dragOver, setDragOver] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [info, setInfo] = useState(null)
  const [showIssues, setShowIssues] = useState(true)

  const handleFilePick = (picked) => {
    if (!picked) return
    setFile(picked)
    setError('')
  }

  const submit = async () => {
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const r = await api.upload(file, type)
      setInfo(r.data)
      onUploaded(r.data)
    } catch (e) {
      setError(
        e.response?.data?.detail ||
          e.message ||
          'Backend not reachable. Start FastAPI on port 8000.'
      )
    } finally {
      setLoading(false)
    }
  }

  const loadHistorical = async (uploadId) => {
    if (!uploadId) return
    setLoading(true)
    setError('')
    try {
      const r = await api.getUpload(uploadId)
      setInfo(r.data)
      onSelectHistory(r.data)
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2>1. Meter CSV Upload & Data Validation</h2>
          <p className="subtitle">
            Upload Format A (interval kWh) or Format B (cumulative readings). Invalid rows are flagged and never silently treated as valid.
          </p>
        </div>
        {uploadHistory.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span className="subtitle">History:</span>
            <select
              aria-label="Previous uploads"
              value=""
              onChange={(e) => loadHistorical(e.target.value)}
            >
              <option value="">Load saved upload...</option>
              {uploadHistory.map((u) => (
                <option key={u.id} value={u.id}>
                  #{u.id} — {u.filename} ({u.valid_count}/{u.record_count} valid)
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <div className="type-selector" role="radiogroup" aria-label="Meter CSV Format">
        {FORMAT_OPTIONS.map((opt) => (
          <div
            key={opt.id}
            role="radio"
            aria-checked={type === opt.id}
            tabIndex={0}
            className={`type-option ${type === opt.id ? 'selected' : ''}`}
            onClick={() => setType(opt.id)}
            onKeyDown={(e) => e.key === 'Enter' && setType(opt.id)}
          >
            <strong>{opt.label}</strong>
            <span>{opt.hint}</span>
          </div>
        ))}
      </div>

      <div
        className={`dropzone ${dragOver ? 'active' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          if (e.dataTransfer.files?.[0]) handleFilePick(e.dataTransfer.files[0])
        }}
      >
        <div>
          <input
            type="file"
            accept=".csv"
            onChange={(e) => handleFilePick(e.target.files[0])}
          />
          {file && (
            <p className="subtitle" style={{ marginTop: 6 }}>
              Selected: <strong style={{ color: '#e2e8f0' }}>{file.name}</strong> ({(file.size / 1024).toFixed(1)} KB)
            </p>
          )}
        </div>
        <button onClick={submit} disabled={loading || !file}>
          {loading ? 'Uploading & Validating...' : 'Upload & Validate CSV'}
        </button>
      </div>

      {error && <div className="alert err">{error}</div>}

      {info && (
        <div style={{ marginTop: 14 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
            <span className="pill ok">File: {info.filename}</span>
            <span className="pill">Type: {info.reading_type}</span>
            {info.data_source === 'simulated' && (
              <span className="pill sim">Simulated Sample Data</span>
            )}
            {info.date_range && (
              <span className="pill">
                Range: {info.date_range.min_date} to {info.date_range.max_date}
              </span>
            )}
          </div>

          <div className="val-strip">
            <div className="val-box">
              <div className="num">{info.total_records}</div>
              <div className="cap">Total Uploaded</div>
            </div>
            <div className="val-box">
              <div className="num" style={{ color: 'var(--accent)' }}>{info.valid_records}</div>
              <div className="cap">Valid Records</div>
            </div>
            <div className="val-box">
              <div className="num" style={{ color: info.invalid_records > 0 ? 'var(--red)' : 'var(--text)' }}>
                {info.invalid_records}
              </div>
              <div className="cap">Invalid / Excluded</div>
            </div>
            <div className="val-box">
              <div className="num" style={{ color: info.duplicate_records > 0 ? 'var(--amber)' : 'var(--text)' }}>
                {info.duplicate_records}
              </div>
              <div className="cap">Duplicate Timestamps</div>
            </div>
            <div className="val-box">
              <div className="num" style={{ color: info.missing_readings > 0 ? 'var(--amber)' : 'var(--text)' }}>
                {info.missing_readings}
              </div>
              <div className="cap">Missing Readings / Gaps</div>
            </div>
            {info.reading_type === 'cumulative' && (
              <div className="val-box">
                <div className="num" style={{ color: info.meter_resets > 0 ? 'var(--amber)' : 'var(--text)' }}>
                  {info.meter_resets}
                </div>
                <div className="cap">Meter Resets Flagged</div>
              </div>
            )}
          </div>

          {info.warnings?.length > 0 && (
            <div className="alert warn">
              <strong>Validation Warnings ({info.warnings.length}):</strong>
              <ul style={{ marginLeft: 18, marginTop: 4 }}>
                {info.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {info.data_quality?.length > 0 && (
            <div style={{ marginTop: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h3>Data-Quality Issues Log ({info.data_quality.length})</h3>
                <button
                  type="button"
                  className="secondary"
                  style={{ padding: '5px 10px', fontSize: 12 }}
                  onClick={() => setShowIssues((v) => !v)}
                >
                  {showIssues ? 'Hide Log' : 'Show Log'}
                </button>
              </div>
              {showIssues && (
                <div className="table-wrap" style={{ maxHeight: 220, overflowY: 'auto' }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Row</th>
                        <th>Issue</th>
                        <th>Severity</th>
                        <th>Raw Value</th>
                        <th>Action</th>
                        <th>Explanation</th>
                      </tr>
                    </thead>
                    <tbody>
                      {info.data_quality.map((dq, i) => (
                        <tr key={i}>
                          <td>{dq.row ?? 'Series'}</td>
                          <td><code>{dq.issue}</code></td>
                          <td>
                            <span className={`badge ${dq.severity === 'error' ? 'high' : 'medium'}`}>
                              {dq.severity}
                            </span>
                          </td>
                          <td>{dq.value === null || dq.value === undefined ? '—' : String(dq.value)}</td>
                          <td>{dq.excluded_from_analysis ? 'Excluded' : 'Flagged & Retained'}</td>
                          <td>{dq.detail}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {info.preview?.length > 0 && (
            <div>
              <h3>First {info.preview.length} Uploaded Records (Preview)</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      {Object.keys(info.preview[0]).map((k) => (
                        <th key={k}>{k}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {info.preview.map((r, i) => (
                      <tr key={i}>
                        {Object.values(r).map((v, j) => (
                          <td key={j}>{v === '' ? '—' : String(v)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
