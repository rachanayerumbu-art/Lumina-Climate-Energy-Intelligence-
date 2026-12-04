import React from 'react'

export default function WasteFindingCard({ f, currency = 'USD' }) {
  const basis = f.measurement_basis || {}

  return (
    <div className={`finding ${f.severity}`}>
      <div className="finding-head">
        <div className="finding-title">{f.title}</div>
        <div className="badges">
          <span className={`badge ${f.severity}`}>{f.severity}</span>
          <span className="badge neutral">{f.category}</span>
          <span className="badge neutral">Confidence {Math.round(f.confidence * 100)}%</span>
          <span className="badge neutral">Evidence: {f.evidence_quality || 'medium'}</span>
        </div>
      </div>

      <div className="finding-body">
        <p>{f.description}</p>
        <p>
          <strong>Evidence:</strong> {f.evidence}
        </p>
        <p>
          <strong>Detection Method:</strong> {f.detection_method}
        </p>
        <p>
          <strong>Recommended Action:</strong> {f.recommendation}
        </p>

        {f.supporting_periods?.length > 0 && (
          <p style={{ color: 'var(--muted)', fontSize: 12 }}>
            <strong>Supporting Periods:</strong> {f.supporting_periods.join(', ')}
          </p>
        )}

        <div className="impact-grid">
          <div className="impact-item">
            <div className="lbl">Estimated Potential Impact</div>
            <div className="val" style={{ color: 'var(--amber)' }}>
              {f.energy_impact_kwh != null ? `${f.energy_impact_kwh} kWh` : 'Not calculable'}
            </div>
          </div>

          {basis.estimated_essential_baseline_kwh != null && (
            <div className="impact-item">
              <div className="lbl">Est. Essential Baseline</div>
              <div className="val" style={{ color: 'var(--blue)' }}>
                {basis.estimated_essential_baseline_kwh} kWh
              </div>
            </div>
          )}

          <div className="impact-item">
            <div className="lbl">Measured Period Cost</div>
            <div className="val">
              {f.cost_impact != null ? `${currency} ${f.cost_impact}` : 'Tariff not supplied'}
            </div>
          </div>

          <div className="impact-item">
            <div className="lbl">Est. Monthly Cost (30d)</div>
            <div className="val" style={{ color: 'var(--accent)' }}>
              {f.estimated_monthly_cost != null
                ? `${currency} ${f.estimated_monthly_cost}`
                : 'Tariff / span N/A'}
            </div>
          </div>

          <div className="impact-item">
            <div className="lbl">Actual Verified Savings</div>
            <div className="val" style={{ color: 'var(--muted)', fontWeight: 500 }}>
              Not yet verified
            </div>
          </div>
        </div>

        {basis.note && (
          <p style={{ marginTop: 8, fontSize: 11.5, color: 'var(--muted)' }}>
            <em>Transparency note: {basis.note}</em>
          </p>
        )}
      </div>
    </div>
  )
}
