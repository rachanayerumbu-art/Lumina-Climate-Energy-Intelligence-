import React, { useEffect, useState } from 'react'
import {
  api,
  getLatestOptimization,
  getSelectedBusinessId,
} from '../services/api.js'

const MODULES = [
  {
    title: 'Business Setup & Energy Calculation',
    description: 'Save a business profile and calculate monthly appliance energy use.',
  },
  {
    title: 'Bill Detective & Tariff Management',
    description: 'Configure tariffs, analyze bills, and compare billed and estimated units.',
  },
  {
    title: 'Meter Data & Waste Detection',
    description: 'Upload meter data, review validation, and analyze consumption and waste findings.',
  },
  {
    title: 'Optimization Lab & AI Advisor',
    description: 'Compare calculated scenarios, rank explicit actions, and ask about saved evidence.',
  },
]

function getErrorMessage(error) {
  const detail = error.response?.data?.detail
  return Array.isArray(detail)
    ? detail.map((item) => item.msg).join('; ')
    : detail || error.message || 'The request failed.'
}

function SummaryStat({ label, value, note = '' }) {
  return (
    <div className="stat">
      <div className="lbl">{label}</div>
      <div className="val">{value ?? 'Not available'}</div>
      {note && <div className="sub">{note}</div>}
    </div>
  )
}

export default function Overview() {
  const [backendStatus, setBackendStatus] = useState('Checking...')
  const [businessId, setBusinessId] = useState(() => getSelectedBusinessId())
  const [business, setBusiness] = useState(null)
  const [energySummary, setEnergySummary] = useState(null)
  const [bill, setBill] = useState(null)
  const [businessError, setBusinessError] = useState('')
  const [uploads, setUploads] = useState([])
  const [meterSummary, setMeterSummary] = useState(null)
  const [meterFindings, setMeterFindings] = useState(null)
  const [meterError, setMeterError] = useState('')
  const [optimization, setOptimization] = useState(() => getLatestOptimization())

  useEffect(() => {
    let active = true
    let businessRequestSequence = 0

    api.health()
      .then((response) => {
        if (active) setBackendStatus(response.data.status || 'Unknown')
      })
      .catch(() => {
        if (active) setBackendStatus('Unavailable')
      })

    api.uploads()
      .then(async (response) => {
        if (!active) return
        const items = Array.isArray(response.data.uploads) ? response.data.uploads : []
        setUploads(items)
        const analyzed = items.find((item) => item.analysis_count > 0)
        if (!analyzed) return

        try {
          const summary = await api.summary(analyzed.id)
          if (active) setMeterSummary(summary.data)
        } catch (error) {
          if (active) setMeterError(getErrorMessage(error))
        }
        try {
          const findings = await api.findings(analyzed.id)
          if (active) setMeterFindings(Array.isArray(findings.data.findings) ? findings.data.findings : [])
        } catch (error) {
          if (active) setMeterError((current) => [current, getErrorMessage(error)].filter(Boolean).join(' '))
        }
      })
      .catch((error) => {
        if (active) setMeterError(getErrorMessage(error))
      })

    const loadBusinessData = async (idValue) => {
      const requestSequence = ++businessRequestSequence
      const idText = String(idValue || '').trim()
      if (!/^[1-9]\d*$/.test(idText) || !Number.isSafeInteger(Number(idText))) {
        if (!active || requestSequence !== businessRequestSequence) return
        setBusiness(null)
        setEnergySummary(null)
        setBill(null)
        setBusinessError(idText ? 'Selected business ID is not a positive whole number.' : '')
        return
      }

      setBusinessError('')
      try {
        const profileResponse = await api.getBusiness(Number(idText))
        if (!active || requestSequence !== businessRequestSequence) return
        const profile = profileResponse.data
        setBusiness(profile)
        const { business_id, ...energyProfile } = profile
        energyProfile.appliances = profile.appliances.map(({ id: applianceId, ...appliance }) => appliance)
        const [energyResult, historyResult] = await Promise.allSettled([
          api.businessEnergySummary(energyProfile),
          api.billHistory(String(business_id), 20),
        ])
        if (!active || requestSequence !== businessRequestSequence) return
        if (energyResult.status === 'fulfilled') {
          setEnergySummary(energyResult.value.data)
        } else {
          setBusinessError(`Energy summary unavailable: ${getErrorMessage(energyResult.reason)}`)
        }
        if (historyResult.status === 'fulfilled') {
          setBill(historyResult.value.data.analyses?.[0] || null)
        } else {
          setBusinessError((current) => [
            current,
            `Bill history unavailable: ${getErrorMessage(historyResult.reason)}`,
          ].filter(Boolean).join(' '))
        }
      } catch (error) {
        if (!active || requestSequence !== businessRequestSequence) return
        setBusiness(null)
        setEnergySummary(null)
        setBill(null)
        setBusinessError(getErrorMessage(error))
      }
    }

    loadBusinessData(businessId)
    const handleBusinessChange = (event) => {
      const id = String(event.detail || '')
      setBusinessId(id)
      loadBusinessData(id)
    }
    const handleOptimizationChange = () => setOptimization(getLatestOptimization())
    window.addEventListener('wattwise:selected-business-changed', handleBusinessChange)
    window.addEventListener('wattwise:optimization-updated', handleOptimizationChange)

    return () => {
      active = false
      window.removeEventListener('wattwise:selected-business-changed', handleBusinessChange)
      window.removeEventListener('wattwise:optimization-updated', handleOptimizationChange)
    }
  }, [])

  const snapshotMatchesBusiness = !businessId
    || !optimization?.business_id
    || String(optimization.business_id) === String(businessId)
  const optimizationResults = snapshotMatchesBusiness ? optimization?.results : null
  const savedFindings = meterFindings || []
  const billStatus = !bill
    ? 'No bill analysis saved for this business.'
    : bill.estimated_bill_amount === null
      ? 'Saved bill has no tariff estimate.'
      : `Actual ${bill.currency} ${bill.actual_bill_amount}; estimate ${bill.currency} ${bill.estimated_bill_amount}; difference ${bill.difference_amount === null ? 'not available' : `${bill.currency} ${bill.difference_amount}`}.`

  return (
    <main className="container">
      <section className="card">
        <div className="card-header">
          <div>
            <h1>WattWise AI</h1>
            <p className="subtitle">Energy and bill insights from your saved business, bill, meter, and optimization data.</p>
          </div>
        </div>
        <div className="grid">
          <SummaryStat label="Backend status" value={backendStatus} note="Live status from the existing health endpoint" />
          <SummaryStat label="Saved meter uploads" value={uploads.length} note="Count returned by the existing meter history endpoint" />
          <SummaryStat
            label="Selected business"
            value={business ? `${business.business_name} (#${business.business_id})` : 'Not selected'}
            note={businessError || 'Select or save a Business Setup profile to load its summary.'}
          />
          <SummaryStat
            label="Business appliance estimate"
            value={energySummary ? `${energySummary.total_monthly_energy_kwh} kWh/month` : null}
            note={energySummary ? `${energySummary.appliance_breakdown.length} saved appliance entries` : ''}
          />
        </div>
        {business?.monthly_budget !== undefined && (
          <p className="subtitle">
            Saved monthly electricity budget: {business.monthly_budget}. The Business Setup profile does not store a currency code.
          </p>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Bill comparison status</h2>
            <p className="subtitle">{billStatus}</p>
          </div>
        </div>
        {bill && (
          <div className="grid">
            <SummaryStat label="Billing period" value={bill.billing_period} />
            <SummaryStat label="Actual bill" value={`${bill.currency} ${bill.actual_bill_amount}`} />
            <SummaryStat label="Tariff estimate" value={bill.estimated_bill_amount === null ? 'Not available' : `${bill.currency} ${bill.estimated_bill_amount}`} />
            <SummaryStat label="Consumption source" value={bill.consumption_source} note={bill.actual_consumption_kwh === null ? 'Measured units unavailable' : `${bill.actual_consumption_kwh} kWh`} />
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Meter consumption and waste findings</h2>
            <p className="subtitle">
              {meterSummary
                ? `Latest analyzed upload #${meterSummary.upload_id}: ${meterSummary.total_kwh} kWh across its recorded period.`
                : 'No analyzed meter upload is available yet.'}
            </p>
          </div>
        </div>
        {meterError && <p className="alert info" role="status">{meterError}</p>}
        {meterSummary && (
          <div className="grid">
            <SummaryStat label="Measured consumption" value={`${meterSummary.total_kwh} kWh`} note={`Peak: ${meterSummary.peak_period}; lowest: ${meterSummary.lowest_period}`} />
            <SummaryStat label="Saved waste findings" value={meterFindings === null ? 'Not available' : savedFindings.length} />
          </div>
        )}
        {savedFindings.length > 0 && (
          <ul className="actions-list">
            {savedFindings.slice(0, 5).map((finding, index) => (
              <li key={`${finding.title}-${index}`}>
                <strong>{finding.title}</strong> ({finding.severity}) — {finding.recommendation}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Latest optimization result</h2>
            <p className="subtitle">
              {optimizationResults
                ? `Real backend ${optimization.kind} result saved ${optimization.created_at ? new Date(optimization.created_at).toLocaleString() : 'during this session'}.`
                : 'Run a simulation or rank an explicit action to show verified results here.'}
            </p>
          </div>
        </div>
        {optimizationResults && optimization.kind === 'simulation' && (
          <div className="grid">
            <SummaryStat label="Baseline energy" value={`${optimizationResults.baseline_monthly_kwh} kWh/month`} />
            <SummaryStat label="Optimized energy" value={`${optimizationResults.optimized_monthly_kwh} kWh/month`} />
            <SummaryStat label="Potential energy savings" value={`${optimizationResults.energy_saved_kwh} kWh/month`} />
            <SummaryStat
              label="Potential cost savings"
              value={optimizationResults.cost_currency
                ? `${optimizationResults.cost_currency} ${optimizationResults.monthly_cost_savings}`
                : `${optimizationResults.monthly_cost_savings} tariff units`}
            />
          </div>
        )}
        {optimizationResults && optimization.kind === 'recommendations' && (
          <div className="grid">
            <SummaryStat label="Action recommendations" value={optimizationResults.recommendation_count} />
            <SummaryStat
              label="Best listed monthly energy saving"
              value={optimizationResults.recommendations?.[0]
                ? `${optimizationResults.recommendations[0].monthly_energy_saved_kwh} kWh`
                : 'No action within the supplied investment budget'}
            />
            <SummaryStat
              label="Best listed monthly cost saving"
              value={optimizationResults.recommendations?.[0]
                ? `${optimizationResults.cost_currency || 'Unspecified currency'} ${optimizationResults.recommendations[0].monthly_cost_savings}`
                : 'Not available'}
            />
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>WattWise modules</h2>
            <p className="subtitle">Choose a module from the navigation above to enter or review your data.</p>
          </div>
        </div>
        <div className="grid">
          {MODULES.map((module) => (
            <div className="stat" key={module.title}>
              <div className="lbl">{module.title}</div>
              <p className="sub">{module.description}</p>
            </div>
          ))}
        </div>
      </section>
    </main>
  )
}
