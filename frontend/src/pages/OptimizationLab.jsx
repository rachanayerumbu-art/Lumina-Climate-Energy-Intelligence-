import React, { useEffect, useState } from 'react'
import {
  api,
  getSelectedBusinessId,
  saveLatestOptimization,
  setSelectedBusinessId,
} from '../services/api.js'

const ALL_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

const EMPTY_APPLIANCE = {
  name: '',
  quantity: '',
  power_watts: '',
  hours_per_day: '',
  optimized_hours_per_day: '',
  days_per_month: '',
  duty_cycle: '',
  is_essential: false,
}

const EMPTY_ACTION = {
  appliance_name: '',
  recommended_hours_per_day: '',
  investment_cost: '',
  title: '',
  explanation: '',
  safe_for_essential: false,
}

function getErrorMessage(error) {
  const detail = error.response?.data?.detail
  return Array.isArray(detail)
    ? detail.map((item) => item.msg).join('; ')
    : detail || error.message || 'The request failed.'
}

function readNumber(value, label, required = false) {
  if (value === '' || value === null || value === undefined) {
    if (required) throw new Error(`${label} is required.`)
    return undefined
  }

  const number = Number(value)
  if (!Number.isFinite(number)) throw new Error(`${label} must be a valid number.`)
  return number
}

function buildAppliances(appliances) {
  if (appliances.length === 0) throw new Error('Add an appliance or load a saved business first.')

  return appliances.map((appliance, index) => {
    const label = `Appliance ${index + 1}`
    const name = appliance.name.trim()
    if (!name) throw new Error(`${label} needs a name.`)

    const item = {
      name,
      quantity: readNumber(appliance.quantity, `${label} quantity`, true),
      power_watts: readNumber(appliance.power_watts, `${label} power`, true),
      hours_per_day: readNumber(appliance.hours_per_day, `${label} hours per day`, true),
      is_essential: appliance.is_essential,
    }
    const optimizedHours = readNumber(appliance.optimized_hours_per_day, `${label} optimized hours`)
    const daysPerMonth = readNumber(appliance.days_per_month, `${label} days per month`)
    const dutyCycle = readNumber(appliance.duty_cycle, `${label} duty cycle`)

    if (optimizedHours !== undefined) item.optimized_hours_per_day = optimizedHours
    if (daysPerMonth !== undefined) item.days_per_month = daysPerMonth
    if (dutyCycle !== undefined) item.duty_cycle = dutyCycle
    return item
  })
}

function ResultStat({ label, value, unit = '' }) {
  return (
    <div className="stat">
      <div className="lbl">{label}</div>
      <div className="val">{value === null || value === undefined ? '—' : `${value}${unit}`}</div>
    </div>
  )
}

function formatCost(value, currency) {
  if (value === null || value === undefined) return 'Not available'
  return currency ? `${currency} ${value}` : `${value} tariff units`
}

function RecommendationGroup({ title, items, emptyMessage, currency }) {
  return (
    <section>
      <h3>{title}</h3>
      {items.length === 0 ? (
        <div className="empty">{emptyMessage}</div>
      ) : (
        <ul className="actions-list">
          {items.map((item) => (
            <li key={item.action_id}>
              <strong>{item.title}</strong> — {item.appliance_name}
              <div className="sub">
                Saves {item.monthly_energy_saved_kwh} kWh and {formatCost(item.monthly_cost_savings, currency)} per month;
                investment amount {item.investment_cost}; payback {item.payback_months ?? 'not calculated'} months.
              </div>
              <div className="sub">{item.explanation}</div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export default function OptimizationLab() {
  const [businessId, setBusinessId] = useState(() => getSelectedBusinessId())
  const [businessProfile, setBusinessProfile] = useState(null)
  const [businessName, setBusinessName] = useState('')
  const [operatingHours, setOperatingHours] = useState(null)
  const [tariffConfig, setTariffConfig] = useState(null)
  const [latestBill, setLatestBill] = useState(null)
  const [budgetCurrencyConfirmed, setBudgetCurrencyConfirmed] = useState(false)
  const [appliances, setAppliances] = useState([])
  const [candidateActions, setCandidateActions] = useState([])
  const [tariff, setTariff] = useState('')
  const [investmentCost, setInvestmentCost] = useState('')
  const [investmentBudget, setInvestmentBudget] = useState('')
  const [meterUploads, setMeterUploads] = useState([])
  const [meterUploadId, setMeterUploadId] = useState('')
  const [meterOpening, setMeterOpening] = useState('')
  const [meterClosing, setMeterClosing] = useState('')
  const [meterOperatingDays, setMeterOperatingDays] = useState([])
  const [meterSummary, setMeterSummary] = useState(null)
  const [meterFindings, setMeterFindings] = useState([])
  const [question, setQuestion] = useState('')
  const [simulation, setSimulation] = useState(null)
  const [recommendationResults, setRecommendationResults] = useState(null)
  const [advisorResponse, setAdvisorResponse] = useState(null)
  const [loading, setLoading] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    let active = true
    api.uploads()
      .then((response) => {
        if (active) setMeterUploads(Array.isArray(response.data.uploads) ? response.data.uploads : [])
      })
      .catch((requestError) => {
        if (active) setError(`Could not load meter uploads: ${getErrorMessage(requestError)}`)
      })
    const handleSelectedBusiness = (event) => {
      if (event.detail) setBusinessId(String(event.detail))
    }
    window.addEventListener('wattwise:selected-business-changed', handleSelectedBusiness)
    return () => {
      active = false
      window.removeEventListener('wattwise:selected-business-changed', handleSelectedBusiness)
    }
  }, [])

  const clearResults = () => {
    setSimulation(null)
    setRecommendationResults(null)
    setAdvisorResponse(null)
  }

  const perform = async (operation, callback) => {
    setLoading(operation)
    setError('')
    setMessage('')
    try {
      await callback()
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setLoading('')
    }
  }

  const loadBusiness = (event) => {
    event.preventDefault()
    return perform('business', async () => {
      const idText = businessId.trim()
      const id = Number(idText)
      if (!/^[1-9]\d*$/.test(idText) || !Number.isSafeInteger(id)) {
        throw new Error('Enter a positive whole-number business ID.')
      }

      const response = await api.getBusiness(id)
      const saved = response.data
      setTariffConfig(null)
      setLatestBill(null)
      setCandidateActions([])
      setBusinessProfile(saved)
      setBusinessName(saved.business_name)
      setOperatingHours(saved.operating_hours_per_day)
      setAppliances(saved.appliances.map((item) => ({
        name: item.name,
        quantity: String(item.quantity),
        power_watts: String(item.power_watts),
        hours_per_day: String(item.hours_per_day),
        optimized_hours_per_day: '',
        days_per_month: String(item.days_per_month),
        duty_cycle: String(item.duty_cycle),
        is_essential: Boolean(item.is_essential),
      })))
      setSelectedBusinessId(String(saved.business_id))
      setBusinessId(String(saved.business_id))
      setBudgetCurrencyConfirmed(false)
      let warnings = []
      try {
        const tariffResponse = await api.getBillDetectiveTariff(String(saved.business_id))
        setTariffConfig(tariffResponse.data)
        setTariff('')
      } catch (tariffError) {
        setTariffConfig(null)
        if (tariffError.response?.status === 404) {
          warnings.push('No saved Bill Detective tariff exists for this business; enter a manual flat rate below.')
        } else {
          throw tariffError
        }
      }
      try {
        const historyResponse = await api.billHistory(String(saved.business_id), 20)
        setLatestBill(historyResponse.data.analyses?.[0] || null)
      } catch (historyError) {
        warnings.push(`Bill history could not be loaded: ${getErrorMessage(historyError)}`)
        setLatestBill(null)
      }
      clearResults()
      setMessage([
        `Loaded saved business #${saved.business_id}: ${saved.business_name}.`,
        ...warnings,
      ].join(' '))
    })
  }

  const updateAppliance = (index, field, value) => {
    setAppliances((current) => current.map((item, itemIndex) =>
      itemIndex === index ? { ...item, [field]: value } : item
    ))
    clearResults()
  }

  const updateAction = (index, field, value) => {
    setCandidateActions((current) => current.map((item, itemIndex) =>
      itemIndex === index ? { ...item, [field]: value } : item
    ))
    clearResults()
  }

  const basePayload = () => {
    const appliancesPayload = buildAppliances(appliances)
    if (tariffConfig) {
      return {
        appliances: appliancesPayload,
        business_id: tariffConfig.business_id,
        tariff_config: tariffConfig,
      }
    }
    const tariffPerKwh = readNumber(tariff, 'Tariff per kWh', true)
    if (tariffPerKwh < 0) throw new Error('Tariff per kWh cannot be negative.')
    return {
      appliances: appliancesPayload,
      tariff_per_kwh: tariffPerKwh,
      ...(businessId ? { business_id: businessId } : {}),
    }
  }

  const simulationPayload = () => {
    const payload = basePayload()
    payload.appliances.forEach((appliance) => {
      if (
        appliance.is_essential
        && appliance.optimized_hours_per_day !== undefined
        && appliance.optimized_hours_per_day < appliance.hours_per_day
      ) {
        throw new Error(`Do not reduce hours for essential appliance "${appliance.name}" in a generic scenario. Review a safety-approved action instead.`)
      }
    })
    const investment = readNumber(investmentCost, 'Investment cost')
    if (investment !== undefined) {
      if (investment < 0) throw new Error('Investment cost cannot be negative.')
      payload.investment_cost = investment
    }
    return payload
  }

  const recommendationsPayload = () => {
    const payload = basePayload()
    const budget = readNumber(investmentBudget, 'Action investment budget', true)
    if (budget < 0) throw new Error('Action investment budget cannot be negative.')
    if (candidateActions.length === 0) throw new Error('Add at least one candidate action.')

    payload.monthly_budget = budget
    payload.candidate_actions = candidateActions.map((action, index) => {
      if (!action.appliance_name) throw new Error(`Candidate action ${index + 1} needs an appliance.`)
      if (!action.title.trim()) throw new Error(`Candidate action ${index + 1} needs a title.`)
      if (!action.explanation.trim()) throw new Error(`Candidate action ${index + 1} needs an explanation.`)

      const hours = readNumber(action.recommended_hours_per_day, `Candidate action ${index + 1} hours`, true)
      const investment = readNumber(action.investment_cost, `Candidate action ${index + 1} investment`, true)
      if (investment < 0) throw new Error(`Candidate action ${index + 1} investment cannot be negative.`)
      return {
        action_id: `candidate-${index + 1}`,
        appliance_name: action.appliance_name,
        recommended_hours_per_day: hours,
        investment_cost: investment,
        title: action.title.trim(),
        explanation: action.explanation.trim(),
        safe_for_essential: action.safe_for_essential,
      }
    })
    return payload
  }

  const buildAdvisorContext = () => ({
    ...(businessProfile ? {
      business: {
        business_id: businessProfile.business_id,
        business_name: businessProfile.business_name,
        business_category: businessProfile.business_category,
        location: businessProfile.location,
        operating_hours_per_day: businessProfile.operating_hours_per_day,
        working_days_per_month: businessProfile.working_days_per_month,
        monthly_budget: businessProfile.monthly_budget,
      },
    } : {}),
    ...(latestBill ? {
      latest_bill: {
        billing_period: latestBill.billing_period,
        currency: latestBill.currency,
        actual_bill_amount: latestBill.actual_bill_amount,
        estimated_bill_amount: latestBill.estimated_bill_amount,
        difference_amount: latestBill.difference_amount,
        actual_consumption_kwh: latestBill.actual_consumption_kwh,
      },
    } : {}),
    ...(meterSummary ? {
      meter: {
        upload_id: meterSummary.upload_id,
        total_kwh: meterSummary.total_kwh,
        date_range: meterSummary.date_range,
        findings: meterFindings.slice(0, 10).map((finding) => ({
          title: finding.title,
          severity: finding.severity,
          recommendation: finding.recommendation,
          description: String(finding.description || '').slice(0, 300),
        })),
      },
    } : {}),
  })

  const loadMeterEvidence = () => perform('meter', async () => {
    const uploadId = Number(meterUploadId)
    if (!Number.isSafeInteger(uploadId) || uploadId <= 0) {
      throw new Error('Select an existing meter upload.')
    }
    if (!meterOpening || !meterClosing || meterOperatingDays.length === 0) {
      throw new Error('Enter the actual opening and closing times and select at least one operating day.')
    }

    const closedDays = ALL_DAYS.filter((day) => !meterOperatingDays.includes(day))
    await api.analyze({
      upload_id: uploadId,
      opening_time: meterOpening,
      closing_time: meterClosing,
      operating_days: meterOperatingDays,
      closed_days: closedDays,
    })
    const [summaryResponse, detectionResponse] = await Promise.all([
      api.summary(uploadId),
      api.detect({
        upload_id: uploadId,
        opening_time: meterOpening,
        closing_time: meterClosing,
        operating_days: meterOperatingDays.join(','),
        closed_days: closedDays.join(','),
      }),
    ])
    setMeterSummary(summaryResponse.data)
    setMeterFindings(Array.isArray(detectionResponse.data.findings) ? detectionResponse.data.findings : [])
    setMessage(`Loaded actual meter analysis and ${detectionResponse.data.findings?.length || 0} findings for upload #${uploadId}.`)
  })

  const draftScheduleScenarios = () => {
    if (operatingHours === null || operatingHours === undefined) {
      setError('Load a saved business first to use its operating-hours value.')
      return
    }
    const scenarios = appliances
      .filter((item) => !item.is_essential && Number(item.hours_per_day) > Number(operatingHours))
      .map((item) => ({
        appliance_name: item.name,
        recommended_hours_per_day: String(operatingHours),
        investment_cost: '',
        title: `Review ${item.name} hours against business operating hours`,
        explanation: `Scenario only: compare ${item.name} usage with the saved ${operatingHours}-hour business day. Confirm the real schedule before applying; investment cost is not assumed.`,
        safe_for_essential: false,
      }))
    if (scenarios.length === 0) {
      setMessage('No non-essential appliance currently exceeds the saved business operating-hours value.')
      return
    }
    setCandidateActions((current) => [...current, ...scenarios])
    clearResults()
    setMessage(`Drafted ${scenarios.length} editable schedule scenario(s). Enter actual investment costs, if any, before ranking.`)
  }

  const runSimulation = () => perform('simulation', async () => {
    const response = await api.simulateOptimization(simulationPayload())
    setSimulation(response.data.results)
    setRecommendationResults(null)
    setAdvisorResponse(null)
    saveLatestOptimization({
      kind: 'simulation',
      business_id: businessId || null,
      business_name: businessName || null,
      created_at: new Date().toISOString(),
      results: response.data.results,
    })
  })

  const rankActions = () => perform('recommendations', async () => {
    const response = await api.optimizationRecommendations(recommendationsPayload())
    setRecommendationResults(response.data.results)
    setSimulation(null)
    setAdvisorResponse(null)
    saveLatestOptimization({
      kind: 'recommendations',
      business_id: businessId || null,
      business_name: businessName || null,
      created_at: new Date().toISOString(),
      results: response.data.results,
    })
  })

  const askAboutOptimization = () => perform('advisor', async () => {
    if (!question.trim()) throw new Error('Enter a question for the Energy Advisor.')
    const response = await api.askAdvisor({
      ...simulationPayload(),
      question: question.trim(),
      context: buildAdvisorContext(),
    })
    setAdvisorResponse(response.data.advisor)
  })

  const askAboutRecommendations = () => perform('advisor-recommendations', async () => {
    if (!question.trim()) throw new Error('Enter a question for the Energy Advisor.')
    const response = await api.askRecommendationAdvisor({
      ...recommendationsPayload(),
      question: question.trim(),
      context: buildAdvisorContext(),
    })
    setAdvisorResponse(response.data.advisor)
  })

  return (
    <main className="container optimization-page">
      <section className="card">
        <div className="card-header">
          <div>
            <h2>Optimization Lab & AI Advisor</h2>
            <p className="subtitle">Use measured profile inputs and user-proposed actions; results come from the existing calculation services.</p>
          </div>
          {businessName && <span className="pill ok">Business: {businessName}</span>}
        </div>
        <form className="business-load-form" onSubmit={loadBusiness}>
          <div className="field">
            <label htmlFor="optimization-business-id">Load appliances from saved Business Setup ID</label>
            <input
              id="optimization-business-id"
              type="number"
              min="1"
              step="1"
              value={businessId}
              onChange={(event) => setBusinessId(event.target.value)}
            />
          </div>
          <button type="submit" className="secondary" disabled={Boolean(loading)}>
            {loading === 'business' ? 'Loading...' : 'Load Business'}
          </button>
        </form>
        {businessProfile && (
          <div className="stat">
            <div className="lbl">Saved Business Setup energy budget</div>
            <div className="val">{businessProfile.monthly_budget}</div>
            <div className="sub">
              Currency is not stored with this budget. Operating time: {businessProfile.operating_hours_per_day} hours/day, {businessProfile.working_days_per_month} days/month.
            </div>
          </div>
        )}
        {tariffConfig && (
          <div className="alert info" role="status">
            Using the saved {tariffConfig.tariff_type} tariff in {tariffConfig.currency} for business #{tariffConfig.business_id}.
          </div>
        )}
        {latestBill && (
          <div className="alert info" role="status">
            Latest saved bill ({latestBill.billing_period}): actual {latestBill.currency} {latestBill.actual_bill_amount}; tariff estimate {latestBill.estimated_bill_amount === null ? 'not available' : `${latestBill.currency} ${latestBill.estimated_bill_amount}`}.
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Appliances and calculation inputs</h2>
            <p className="subtitle">Use the saved Bill Detective tariff when available; otherwise provide a tariff per kWh explicitly.</p>
          </div>
        </div>
        <div className="optimization-rows">
          {appliances.map((appliance, index) => (
            <div className="optimization-row" key={`appliance-${index}`}>
              <div className="form-grid">
                <label className="field">
                  Appliance name
                  <input value={appliance.name} onChange={(event) => updateAppliance(index, 'name', event.target.value)} />
                </label>
                <label className="field">
                  Quantity
                  <input type="number" min="1" value={appliance.quantity} onChange={(event) => updateAppliance(index, 'quantity', event.target.value)} />
                </label>
                <label className="field">
                  Power (watts)
                  <input type="number" min="0" step="any" value={appliance.power_watts} onChange={(event) => updateAppliance(index, 'power_watts', event.target.value)} />
                </label>
                <label className="field">
                  Current hours per day
                  <input type="number" min="0" max="24" step="any" value={appliance.hours_per_day} onChange={(event) => updateAppliance(index, 'hours_per_day', event.target.value)} />
                </label>
                <label className="field">
                  Optimized hours per day (optional)
                  <input type="number" min="0" max="24" step="any" value={appliance.optimized_hours_per_day} onChange={(event) => updateAppliance(index, 'optimized_hours_per_day', event.target.value)} />
                </label>
                <label className="field">
                  Days per month (optional)
                  <input type="number" min="1" max="31" value={appliance.days_per_month} onChange={(event) => updateAppliance(index, 'days_per_month', event.target.value)} />
                </label>
                <label className="field">
                  Duty cycle (0–1, optional)
                  <input type="number" min="0" max="1" step="any" value={appliance.duty_cycle} onChange={(event) => updateAppliance(index, 'duty_cycle', event.target.value)} />
                </label>
              </div>
              <label className="optimization-checkbox">
                <input
                  type="checkbox"
                  checked={appliance.is_essential}
                  onChange={(event) => updateAppliance(index, 'is_essential', event.target.checked)}
                />
                Essential appliance
              </label>
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  setAppliances((current) => current.filter((_, itemIndex) => itemIndex !== index))
                  clearResults()
                }}
              >
                Remove appliance
              </button>
            </div>
          ))}
        </div>
        <div className="form-grid">
          {tariffConfig ? (
            <div className="field">
              <span>Bill Detective tariff</span>
              <div className="sub">
                {tariffConfig.tariff_type === 'flat'
                  ? `${tariffConfig.currency} ${tariffConfig.flat_rate_per_kwh} per kWh`
                  : `${tariffConfig.currency} progressive slab tariff`}
              </div>
            </div>
          ) : (
            <label className="field">
              Manual flat tariff per kWh
              <input type="number" min="0" step="any" value={tariff} onChange={(event) => { setTariff(event.target.value); clearResults() }} />
              <small>Cost results use tariff units because no currency is supplied.</small>
            </label>
          )}
          <label className="field">
            Investment cost (optional)
            <input type="number" min="0" step="any" value={investmentCost} onChange={(event) => { setInvestmentCost(event.target.value); clearResults() }} />
          </label>
          <label className="field">
            Action investment budget (for recommendation ranking)
            <input type="number" min="0" step="any" value={investmentBudget} onChange={(event) => { setInvestmentBudget(event.target.value); clearResults() }} />
            <small>This is separate from the saved monthly electricity budget. Use the same amount unit for investments and this limit.</small>
          </label>
        </div>
        {businessProfile && tariffConfig && (
          <label className="optimization-checkbox">
            <input
              type="checkbox"
              checked={budgetCurrencyConfirmed}
              onChange={(event) => setBudgetCurrencyConfirmed(event.target.checked)}
            />
            I confirm the saved electricity budget uses {tariffConfig.currency}
          </label>
        )}
        <div className="optimization-actions">
          <button type="button" className="secondary" onClick={() => { setAppliances((current) => [...current, { ...EMPTY_APPLIANCE }]); clearResults() }}>
            Add appliance
          </button>
          <button type="button" disabled={Boolean(loading)} onClick={runSimulation}>
            {loading === 'simulation' ? 'Calculating...' : 'Simulate optimization'}
          </button>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Candidate actions</h2>
            <p className="subtitle">Enter or draft actions to evaluate. The backend calculates savings and excludes essential-appliance changes unless you explicitly confirm they are safe.</p>
          </div>
        </div>
        {businessProfile && (
          <button type="button" className="secondary" onClick={draftScheduleScenarios}>
            Draft editable non-essential schedule scenarios
          </button>
        )}
        <div className="optimization-rows">
          {candidateActions.map((action, index) => (
            <div className="optimization-row" key={`action-${index}`}>
              <div className="form-grid">
                <label className="field">
                  Appliance
                  <select value={action.appliance_name} onChange={(event) => updateAction(index, 'appliance_name', event.target.value)}>
                    <option value="">Select an appliance</option>
                    {appliances.map((item, applianceIndex) => (
                      <option key={`${item.name}-${applianceIndex}`} value={item.name}>
                        {item.name || `Appliance ${applianceIndex + 1}`}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  Recommended hours per day
                  <input type="number" min="0" max="24" step="any" value={action.recommended_hours_per_day} onChange={(event) => updateAction(index, 'recommended_hours_per_day', event.target.value)} />
                </label>
                <label className="field">
                  Investment cost
                  <input type="number" min="0" step="any" value={action.investment_cost} onChange={(event) => updateAction(index, 'investment_cost', event.target.value)} />
                </label>
                <label className="field">
                  Action title
                  <input value={action.title} onChange={(event) => updateAction(index, 'title', event.target.value)} />
                </label>
                <label className="field">
                  Explanation
                  <input value={action.explanation} onChange={(event) => updateAction(index, 'explanation', event.target.value)} />
                </label>
              </div>
              <label className="optimization-checkbox">
                <input
                  type="checkbox"
                  checked={action.safe_for_essential}
                  onChange={(event) => updateAction(index, 'safe_for_essential', event.target.checked)}
                />
                Confirm this action is safe for an essential appliance
              </label>
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  setCandidateActions((current) => current.filter((_, itemIndex) => itemIndex !== index))
                  clearResults()
                }}
              >
                Remove action
              </button>
            </div>
          ))}
        </div>
        <div className="optimization-actions">
          <button type="button" className="secondary" onClick={() => { setCandidateActions((current) => [...current, { ...EMPTY_ACTION }]); clearResults() }}>
            Add candidate action
          </button>
          <button type="button" disabled={Boolean(loading)} onClick={rankActions}>
            {loading === 'recommendations' ? 'Ranking...' : 'Rank against investment budget'}
          </button>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Meter evidence for optimization</h2>
            <p className="subtitle">Select a real uploaded dataset and provide its actual business schedule. Findings are used as context, not converted into appliance actions automatically.</p>
          </div>
        </div>
        <div className="form-grid">
          <label className="field">
            Existing meter upload
            <select
              value={meterUploadId}
              onChange={(event) => {
                setMeterUploadId(event.target.value)
                setMeterSummary(null)
                setMeterFindings([])
              }}
            >
              <option value="">Select an upload</option>
              {meterUploads.map((upload) => (
                <option key={upload.id} value={upload.id}>
                  #{upload.id} — {upload.filename} ({upload.analysis_count} saved analyses)
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Actual opening time
            <input type="time" value={meterOpening} onChange={(event) => setMeterOpening(event.target.value)} />
          </label>
          <label className="field">
            Actual closing time
            <input type="time" value={meterClosing} onChange={(event) => setMeterClosing(event.target.value)} />
          </label>
        </div>
        <fieldset className="optimization-days">
          <legend>Actual operating days for this meter analysis</legend>
          <div className="form-grid">
            {ALL_DAYS.map((day) => (
              <label className="optimization-checkbox" key={day}>
                <input
                  type="checkbox"
                  checked={meterOperatingDays.includes(day)}
                  onChange={(event) => setMeterOperatingDays((current) => (
                    event.target.checked
                      ? [...current, day]
                      : current.filter((value) => value !== day)
                  ))}
                />
                {day}
              </label>
            ))}
          </div>
        </fieldset>
        <button type="button" disabled={Boolean(loading)} onClick={loadMeterEvidence}>
          {loading === 'meter' ? 'Analyzing...' : 'Load meter summary and waste findings'}
        </button>
        {meterSummary && (
          <div className="card">
            <h3>Meter upload #{meterSummary.upload_id}</h3>
            <p>{meterSummary.total_kwh} kWh measured across the analyzed period.</p>
            <p className="sub">Peak period: {meterSummary.peak_period}; low period: {meterSummary.lowest_period}.</p>
            {meterFindings.length === 0 ? (
              <p className="sub">The analysis returned no waste findings.</p>
            ) : (
              <ul className="actions-list">
                {meterFindings.map((finding, index) => (
                  <li key={`${finding.title}-${index}`}>
                    <strong>{finding.title}</strong> ({finding.severity})
                    <div className="sub">{finding.description}</div>
                    <div className="sub">Recorded recommendation: {finding.recommendation}</div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Ask the Energy Advisor</h2>
            <p className="subtitle">The advisor explains calculations returned by the backend; it does not replace them.</p>
          </div>
        </div>
        <label className="field">
          Your question
          <input
            maxLength="2000"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about your optimization or candidate actions"
          />
        </label>
        <div className="optimization-actions">
          <button type="button" className="secondary" disabled={Boolean(loading)} onClick={askAboutOptimization}>
            {loading === 'advisor' ? 'Asking...' : 'Ask about optimization'}
          </button>
          <button type="button" disabled={Boolean(loading)} onClick={askAboutRecommendations}>
            {loading === 'advisor-recommendations' ? 'Asking...' : 'Explain recommendations'}
          </button>
        </div>
      </section>

      {error && <div className="alert err" role="alert">{error}</div>}
      {message && <div className="alert info" role="status">{message}</div>}

      {simulation && (
        <section className="card">
          <div className="card-header"><h2>Optimization results</h2></div>
          <p className="subtitle">
            {simulation.cost_currency
              ? `Cost figures use the configured ${simulation.cost_currency} Bill Detective tariff.`
              : 'Cost figures use the supplied tariff units; no currency was provided.'}
          </p>
          <div className="grid">
            <ResultStat label="Baseline monthly energy" value={simulation.baseline_monthly_kwh} unit=" kWh" />
            <ResultStat label="Optimized monthly energy" value={simulation.optimized_monthly_kwh} unit=" kWh" />
            <ResultStat label="Energy saved" value={simulation.energy_saved_kwh} unit=" kWh" />
            <ResultStat label="Savings percentage" value={simulation.savings_percentage} unit="%" />
            <ResultStat label="Baseline monthly cost" value={formatCost(simulation.baseline_monthly_cost, simulation.cost_currency)} />
            <ResultStat label="Optimized monthly cost" value={formatCost(simulation.optimized_monthly_cost, simulation.cost_currency)} />
            <ResultStat label="Monthly cost savings" value={formatCost(simulation.monthly_cost_savings, simulation.cost_currency)} />
            <ResultStat label="Payback period" value={simulation.payback_months} unit={simulation.payback_months == null ? '' : ' months'} />
          </div>
          {businessProfile && tariffConfig && budgetCurrencyConfirmed && (
            <div className="grid">
              <div className="stat">
                <div className="lbl">Saved monthly electricity budget</div>
                <div className="val">{tariffConfig.currency} {businessProfile.monthly_budget}</div>
                <div className="sub">Currency match confirmed by you.</div>
              </div>
              <div className="stat">
                <div className="lbl">Baseline versus electricity budget</div>
                <div className="val">
                  {simulation.baseline_monthly_cost <= businessProfile.monthly_budget ? 'Within budget' : 'Above budget'}
                </div>
                <div className="sub">{formatCost(simulation.baseline_monthly_cost, tariffConfig.currency)} modeled baseline.</div>
              </div>
              <div className="stat">
                <div className="lbl">Optimized versus electricity budget</div>
                <div className="val">
                  {simulation.optimized_monthly_cost <= businessProfile.monthly_budget ? 'Within budget' : 'Above budget'}
                </div>
                <div className="sub">{formatCost(simulation.optimized_monthly_cost, tariffConfig.currency)} modeled optimized cost.</div>
              </div>
            </div>
          )}
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Appliance</th><th>Current hours/day</th><th>Optimized hours/day</th><th>Baseline kWh</th><th>Optimized kWh</th><th>Saved kWh</th></tr>
              </thead>
              <tbody>
                {simulation.appliance_breakdown.map((item, index) => (
                  <tr key={`${item.appliance}-${index}`}>
                    <td>{item.appliance}</td>
                    <td>{item.original_hours_per_day}</td>
                    <td>{item.optimized_hours_per_day}</td>
                    <td>{item.baseline_kwh}</td>
                    <td>{item.optimized_kwh}</td>
                    <td>{item.energy_saved_kwh}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {recommendationResults && (
        <section className="card">
          <div className="card-header"><h2>Recommendation results</h2></div>
          <p className="subtitle">
            Ranked results use your separate action-investment budget ({recommendationResults.monthly_budget}); this is not the saved monthly electricity budget.
          </p>
          <RecommendationGroup title="Within action-investment budget" items={recommendationResults.recommendations} emptyMessage="No proposed actions fit the supplied action-investment budget." currency={recommendationResults.cost_currency} />
          <RecommendationGroup title="Outside action-investment budget" items={recommendationResults.outside_budget_options} emptyMessage="No outside-budget options were returned." currency={recommendationResults.cost_currency} />
        </section>
      )}

      {advisorResponse && (
        <section className="card">
          <div className="card-header">
            <h2>Advisor response</h2>
            <span className="pill">{advisorResponse.source}</span>
          </div>
          <p>{advisorResponse.answer}</p>
        </section>
      )}
    </main>
  )
}
