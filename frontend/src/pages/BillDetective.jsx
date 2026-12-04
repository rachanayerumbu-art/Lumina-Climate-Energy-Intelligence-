import React, { useState } from 'react'
import { api, getSelectedBusinessId, setSelectedBusinessId } from '../services/api.js'

const EMPTY_TARIFF = {
  currency: 'INR',
  tariff_type: 'flat',
  flat_rate_per_kwh: '',
  slabs: [],
  fixed_monthly_charge: '0',
  additional_charges: [],
  surcharge_percent: '0',
  tax_percent: '0',
}

const EMPTY_BILL = {
  billing_period: '',
  actual_bill_amount: '',
  units_consumed: '',
  previous_meter_reading: '',
  current_meter_reading: '',
  actual_fixed_charges: '',
  actual_other_charges: '',
  meter_analysis_units: '',
  meter_finding: '',
}

const newAppliance = () => ({
  name: '',
  quantity: '',
  power_w: '',
  hours_per_day: '',
  operating_days_per_month: '',
  duty_cycle_percent: '',
})

const newSlab = () => ({ up_to_kwh: '', rate_per_kwh: '' })
const newCharge = () => ({ name: '', amount: '' })

function getErrorMessage(error) {
  const detail = error.response?.data?.detail
  return Array.isArray(detail)
    ? detail.map((item) => item.msg).join('; ')
    : detail || error.message || 'The request failed.'
}

function optionalNumber(value, label) {
  const raw = String(value ?? '').trim()
  if (!raw) return undefined
  const number = Number(raw)
  if (!Number.isFinite(number) || number < 0) {
    throw new Error(`${label} must be a valid non-negative number.`)
  }
  return number
}

function requiredNumber(value, label) {
  const number = optionalNumber(value, label)
  if (number === undefined) throw new Error(`${label} is required.`)
  return number
}

function money(value, currency) {
  if (value === null || value === undefined) return 'Not available'
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value)
  } catch {
    return `${currency} ${Number(value).toFixed(2)}`
  }
}

function quantity(value, digits = 2) {
  if (value === null || value === undefined) return 'Not available'
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: digits })
}

function Metric({ label, value, tone = '' }) {
  return (
    <div className={`stat ${tone}`.trim()}>
      <div className="lbl">{label}</div>
      <div className="val">{value}</div>
    </div>
  )
}

function ComparisonBars({ values, formatValue }) {
  const maxValue = Math.max(1, ...values.map((item) => item.value ?? 0))
  return (
    <div className="bill-comparison-bars">
      {values.map((item) => (
        <div className="bill-comparison-row" key={item.label}>
          <span>{item.label}</span>
          <div className="bill-comparison-track">
            <span
              className={item.estimate ? 'estimate' : ''}
              style={{
                width: item.value === null || item.value === undefined
                  ? '0%'
                  : `${Math.max(item.value > 0 ? 1 : 0, (item.value / maxValue) * 100)}%`,
              }}
            />
          </div>
          <strong>{formatValue(item.value)}</strong>
        </div>
      ))}
    </div>
  )
}

function AnalysisReport({ result }) {
  const reconciliation = result.appliance_reconciliation
  const calculation = result.tariff_calculation
  const difference = result.difference_amount
  const sourceLabels = {
    bill_units: 'Units shown on bill',
    meter_readings: 'From meter reading difference',
    meter_analysis: 'From meter-analysis evidence',
    missing: 'No measured units supplied',
  }
  const chargeLines = calculation
    ? [
        ['Energy charges', calculation.energy_charge],
        ['Fixed charge', calculation.fixed_charge],
        ...(calculation.additional_charges.length
          ? calculation.additional_charges.map((charge) => [charge.name, charge.amount])
          : [['Additional charges', calculation.additional_charges_total]]),
        [`Surcharge (${calculation.surcharge_percent}%)`, calculation.surcharge_amount],
        [`Tax (${calculation.tax_percent}%)`, calculation.tax_amount],
      ]
    : []

  return (
    <section className="card bill-report" aria-labelledby="bill-report-heading">
      <div className="card-header">
        <div>
          <h2 id="bill-report-heading">Your bill analysis</h2>
          <p className="subtitle">{result.billing_period} · Analysis #{result.analysis_id}</p>
        </div>
        <span className="pill">{result.business_id}</span>
      </div>

      <div className="grid">
        <Metric label="Actual bill" value={money(result.actual_bill_amount, result.currency)} />
        <Metric label="Estimated bill" value={money(result.estimated_bill_amount, result.currency)} tone="blue" />
        <Metric
          label="Difference"
          value={difference === null
            ? 'Not available'
            : `${difference > 0 ? '+' : ''}${money(difference, result.currency)}`}
          tone={difference > 0 ? 'red' : difference < 0 ? 'amber' : ''}
        />
        <Metric
          label="Billed consumption"
          value={result.actual_consumption_kwh === null
            ? 'Not available'
            : `${quantity(result.actual_consumption_kwh, 3)} kWh`}
        />
      </div>

      <p className="subtitle bill-source-note">
        Consumption source: {sourceLabels[result.consumption_source] || result.consumption_source}.
        {' '}Bill estimate source: {result.bill_estimate_consumption_source}.
      </p>

      <div className="bill-chart-grid">
        <article className="card bill-inner-card">
          <h3>Bill comparison</h3>
          <p className="subtitle">Actual amount versus tariff estimate</p>
          <ComparisonBars
            values={[
              { label: 'Actual', value: result.actual_bill_amount },
              { label: 'Estimated', value: result.estimated_bill_amount, estimate: true },
            ]}
            formatValue={(value) => money(value, result.currency)}
          />
        </article>
        <article className="card bill-inner-card">
          <h3>Consumption check</h3>
          <p className="subtitle">Measured or billed units versus appliance estimate</p>
          <ComparisonBars
            values={[
              { label: 'Billed', value: result.actual_consumption_kwh },
              {
                label: 'Appliance',
                value: reconciliation?.estimated_appliance_consumption_kwh ?? null,
                estimate: true,
              },
            ]}
            formatValue={(value) => value === null || value === undefined
              ? 'Not available'
              : `${quantity(value, 3)} kWh`}
          />
        </article>
      </div>

      {(result.actual_fixed_charges !== null || result.actual_other_charges !== null) && (
        <section className="bill-result-detail">
          <h3>Actual bill charges you entered</h3>
          <p className="subtitle">Reported charges are separate from the configured tariff estimate.</p>
          <ul className="bill-detail-list">
            {result.actual_fixed_charges !== null && (
              <li><span>Actual fixed charges</span><strong>{money(result.actual_fixed_charges, result.currency)}</strong></li>
            )}
            {result.actual_other_charges !== null && (
              <li><span>Other actual charges</span><strong>{money(result.actual_other_charges, result.currency)}</strong></li>
            )}
          </ul>
        </section>
      )}

      {calculation && (
        <section className="bill-result-detail">
          <div className="card-header">
            <div>
              <h3>How the tariff estimate was calculated</h3>
              <p className="subtitle">{calculation.method}</p>
            </div>
            <strong>{money(calculation.estimated_bill_amount, result.currency)}</strong>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Tariff range</th><th>Units (kWh)</th><th>Rate / kWh</th><th>Charge</th></tr>
              </thead>
              <tbody>
                {calculation.slab_breakdown.map((slab, index) => (
                  <tr key={`slab-${index}`}>
                    <td>{slab.to_kwh === null
                      ? `${quantity(slab.from_kwh)} kWh and above`
                      : `${quantity(slab.from_kwh)}–${quantity(slab.to_kwh)} kWh`}</td>
                    <td>{quantity(slab.units_kwh, 3)}</td>
                    <td>{money(slab.rate_per_kwh, result.currency)}</td>
                    <td>{money(slab.amount, result.currency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="bill-detail-list">
            {chargeLines.map(([label, amount]) => (
              <li key={label}><span>{label}</span><strong>{money(amount, result.currency)}</strong></li>
            ))}
          </ul>
          <ul className="bill-assumptions">
            {calculation.assumptions.map((assumption, index) => <li key={index}>{assumption}</li>)}
          </ul>
        </section>
      )}

      {reconciliation && (
        <section className="bill-result-detail">
          <h3>Appliance reconciliation</h3>
          <p>{reconciliation.explanation}</p>
          <p className="subtitle">
            {reconciliation.difference_units_kwh === null
              ? 'Billed units unavailable'
              : `${reconciliation.difference_units_kwh > 0 ? '+' : ''}${quantity(reconciliation.difference_units_kwh, 3)} kWh · ${
                  reconciliation.percentage_difference === null
                    ? 'percentage unavailable'
                    : `${reconciliation.percentage_difference}%`
                }`}
          </p>
          {reconciliation.appliance_breakdown.length > 0 ? (
            <ul className="bill-detail-list">
              {reconciliation.appliance_breakdown.map((appliance, index) => (
                <li key={`${appliance.name}-${index}`}>
                  <span>{appliance.name} · {appliance.quantity} unit(s)</span>
                  <strong>{quantity(appliance.monthly_energy_kwh, 3)} kWh / month</strong>
                </li>
              ))}
            </ul>
          ) : (
            <p className="subtitle">
              Total from existing energy engine: {quantity(reconciliation.estimated_appliance_consumption_kwh, 3)} kWh / month
            </p>
          )}
        </section>
      )}

      <section className="bill-result-detail">
        <h3>What this difference means</h3>
        <p>{result.discrepancy_explanation}</p>
        <p className="subtitle">
          A difference is not automatically an error. Taxes, surcharges, billing adjustments, meter timing, rounding, and charges not included in the tariff can affect the final bill.
        </p>
      </section>

      {(result.missing_information.length > 0 || result.warnings.length > 0) && (
        <section className="bill-result-detail">
          <h3>Information gaps &amp; notes</h3>
          {result.missing_information.length > 0 && (
            <ul className="bill-assumptions">
              {result.missing_information.map((note, index) => <li key={`missing-${index}`}>{note}</li>)}
            </ul>
          )}
          {result.warnings.length > 0 && (
            <ul className="bill-assumptions bill-warnings">
              {result.warnings.map((warning, index) => <li key={`warning-${index}`}>{warning}</li>)}
            </ul>
          )}
        </section>
      )}
    </section>
  )
}

export default function BillDetective() {
  const [businessId, setBusinessId] = useState(() => getSelectedBusinessId())
  const [tariff, setTariff] = useState({ ...EMPTY_TARIFF })
  const [tariffConfigured, setTariffConfigured] = useState(false)
  const [bill, setBill] = useState({ ...EMPTY_BILL })
  const [appliances, setAppliances] = useState([])
  const [applianceEnergyKwh, setApplianceEnergyKwh] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [history, setHistory] = useState([])
  const [historyBusinessId, setHistoryBusinessId] = useState('')
  const [historyError, setHistoryError] = useState('')
  const [loading, setLoading] = useState('')
  const [status, setStatus] = useState('')
  const [statusError, setStatusError] = useState(false)

  const hasApplianceValues = appliances.some((appliance) =>
    Object.values(appliance).some((value) => String(value).trim() !== ''),
  )
  const hasExternalEnergy = applianceEnergyKwh.trim() !== ''

  const showStatus = (message, isError = false) => {
    setStatus(message)
    setStatusError(isError)
  }

  const updateBill = (field, value) => {
    setBill((current) => ({ ...current, [field]: value }))
  }

  const updateTariff = (field, value) => {
    setTariff((current) => ({ ...current, [field]: value }))
  }

  const loadHistory = async (id = businessId.trim()) => {
    setHistoryError('')
    if (!id) {
      setHistory([])
      setHistoryBusinessId('')
      return
    }
    try {
      const response = await api.billHistory(id, 20)
      setHistory(response.data.analyses)
      setHistoryBusinessId(id)
    } catch (requestError) {
      setHistory([])
      setHistoryBusinessId(id)
      setHistoryError(getErrorMessage(requestError))
    }
  }

  const clearTariff = () => {
    setTariff({ ...EMPTY_TARIFF })
    setTariffConfigured(false)
  }

  const loadTariff = async () => {
    const id = businessId.trim()
    if (!id) {
      clearTariff()
      await loadHistory('')
      return
    }
    setLoading('tariff-load')
    try {
      const response = await api.getBillDetectiveTariff(id)
      const saved = response.data
      setTariff({
        currency: saved.currency,
        tariff_type: saved.tariff_type,
        flat_rate_per_kwh: saved.flat_rate_per_kwh ?? '',
        slabs: saved.slabs.map((slab) => ({
          up_to_kwh: slab.up_to_kwh ?? '',
          rate_per_kwh: slab.rate_per_kwh,
        })),
        fixed_monthly_charge: saved.fixed_monthly_charge,
        additional_charges: saved.additional_charges.map((charge) => ({ ...charge })),
        surcharge_percent: saved.surcharge_percent,
        tax_percent: saved.tax_percent,
      })
      setTariffConfigured(true)
      await loadHistory(id)
    } catch (requestError) {
      clearTariff()
      const detail = getErrorMessage(requestError)
      if (detail.startsWith('No tariff is configured')) {
        showStatus(`No tariff saved for Business ID ${id} yet. Add your rates and save the tariff.`)
      } else {
        showStatus(detail, true)
      }
      await loadHistory(id)
    } finally {
      setLoading('')
    }
  }

  const loadSavedBusinessEstimate = async () => {
    const id = businessId.trim()
    if (!/^\d+$/.test(id) || !Number.isSafeInteger(Number(id)) || Number(id) <= 0) return

    if (hasApplianceValues) {
      showStatus('Clear the appliance rows first to load the saved Business Setup estimate.', true)
      return
    }

    setApplianceEnergyKwh('')
    try {
      const profile = await api.getBusiness(Number(id))
      const response = await api.businessEnergySummary(profile.data)
      const estimate = response.data.total_monthly_energy_kwh
      if (estimate === 0) {
        showStatus('Saved business has no usable appliance data (0 kWh/month).')
        return
      }
      setApplianceEnergyKwh(String(estimate))
      showStatus(`Estimate loaded from business #${id}: ${estimate} kWh/month`)
    } catch (requestError) {
      setApplianceEnergyKwh('')
      const detail = getErrorMessage(requestError)
      showStatus(
        detail === 'Business not found'
          ? `Business #${id} was not found. Check the Business Setup ID.`
          : `Could not load the saved business estimate: ${detail}`,
        true,
      )
    }
  }

  const loadBusiness = async () => {
    const id = businessId.trim()
    if (/^\d+$/.test(id) && Number.isSafeInteger(Number(id)) && Number(id) > 0) {
      setSelectedBusinessId(String(Number(id)))
    }
    await loadTariff()
    await loadSavedBusinessEstimate()
  }

  const saveTariff = async (event) => {
    event.preventDefault()
    setStatus('')
    setLoading('tariff-save')
    try {
      const id = businessId.trim()
      if (!id) throw new Error('Enter a Business ID before saving a tariff.')
      const currency = tariff.currency.trim().toUpperCase()
      if (!/^[A-Z]{3}$/.test(currency)) throw new Error('Enter a 3-letter currency code.')

      const additionalCharges = tariff.additional_charges.flatMap((charge, index) => {
        const name = charge.name.trim()
        const amountRaw = String(charge.amount ?? '').trim()
        if (!name && !amountRaw) return []
        if (!name || !amountRaw) throw new Error(`Complete the name and amount for additional charge ${index + 1}.`)
        return [{ name, amount: requiredNumber(amountRaw, `Additional charge ${index + 1}`) }]
      })

      const payload = {
        business_id: id,
        currency,
        tariff_type: tariff.tariff_type,
        fixed_monthly_charge: requiredNumber(tariff.fixed_monthly_charge, 'Fixed monthly charge'),
        additional_charges: additionalCharges,
        surcharge_percent: requiredNumber(tariff.surcharge_percent, 'Surcharge'),
        tax_percent: requiredNumber(tariff.tax_percent, 'Tax'),
      }

      if (tariff.tariff_type === 'flat') {
        payload.flat_rate_per_kwh = requiredNumber(tariff.flat_rate_per_kwh, 'Rate per kWh')
      } else {
        if (tariff.slabs.length === 0) throw new Error('Add at least one consumption slab.')
        payload.slabs = tariff.slabs.map((slab, index) => ({
          up_to_kwh: optionalNumber(slab.up_to_kwh, `Slab ${index + 1} upper limit`) ?? null,
          rate_per_kwh: requiredNumber(slab.rate_per_kwh, `Slab ${index + 1} rate`),
        }))
        if (payload.slabs[payload.slabs.length - 1].up_to_kwh !== null) {
          throw new Error('Leave the final slab limit empty so it covers all remaining units.')
        }
      }

      const response = await api.saveBillDetectiveTariff(payload)
      setTariffConfigured(true)
      setTariff({
        ...tariff,
        currency: response.data.currency,
      })
      showStatus(`Tariff saved for ${response.data.business_id}. This configuration will be used for future bill analyses.`)
      await loadHistory(id)
    } catch (requestError) {
      showStatus(getErrorMessage(requestError), true)
    } finally {
      setLoading('')
    }
  }

  const appliancePayload = () => {
    const result = []
    for (const [index, appliance] of appliances.entries()) {
      const values = Object.fromEntries(
        Object.entries(appliance).map(([key, value]) => [key, String(value ?? '').trim()]),
      )
      if (!Object.values(values).some(Boolean)) continue
      const required = ['name', 'quantity', 'power_w', 'hours_per_day', 'operating_days_per_month']
      if (required.some((key) => values[key] === '')) {
        throw new Error(`Complete all appliance fields in row ${index + 1}, or remove the row.`)
      }
      const duty = values.duty_cycle_percent === '' ? 100 : Number(values.duty_cycle_percent)
      if (!Number.isFinite(duty) || duty < 0 || duty > 100) {
        throw new Error(`Duty cycle in appliance row ${index + 1} must be between 0% and 100%.`)
      }
      result.push({
        name: values.name,
        quantity: requiredNumber(values.quantity, `Appliance row ${index + 1} quantity`),
        power_w: requiredNumber(values.power_w, `Appliance row ${index + 1} power`),
        hours_per_day: requiredNumber(values.hours_per_day, `Appliance row ${index + 1} hours per day`),
        operating_days_per_month: requiredNumber(values.operating_days_per_month, `Appliance row ${index + 1} days per month`),
        duty_cycle: duty / 100,
      })
    }
    return result
  }

  const billPayload = () => {
    const id = businessId.trim()
    if (!id) throw new Error('Enter a Business ID before analyzing a bill.')
    const period = bill.billing_period.trim()
    if (!period) throw new Error('Enter the billing period shown on your bill.')

    const payload = {
      business_id: id,
      billing_period: period,
      actual_bill_amount: requiredNumber(bill.actual_bill_amount, 'Actual bill amount'),
    }
    const optionalFields = [
      ['units_consumed', 'units_consumed'],
      ['previous_meter_reading', 'previous_meter_reading'],
      ['current_meter_reading', 'current_meter_reading'],
      ['actual_fixed_charges', 'actual_fixed_charges'],
      ['actual_other_charges', 'actual_other_charges'],
    ]
    optionalFields.forEach(([apiField, stateField]) => {
      const value = optionalNumber(bill[stateField], stateField.replaceAll('_', ' '))
      if (value !== undefined) payload[apiField] = value
    })

    const applianceRows = appliancePayload()
    const externalEnergy = optionalNumber(applianceEnergyKwh, 'Precomputed appliance total')
    if (externalEnergy !== undefined && applianceRows.length > 0) {
      throw new Error('Choose only one appliance source: use appliance details or the precomputed energy total, not both.')
    }
    if (externalEnergy !== undefined) payload.appliance_energy_kwh = externalEnergy
    else if (applianceRows.length > 0) payload.appliances = applianceRows

    const measured = optionalNumber(bill.meter_analysis_units, 'Measured units from meter analysis')
    const finding = bill.meter_finding.trim()
    if (measured !== undefined || finding) {
      payload.meter_analysis = {}
      if (measured !== undefined) payload.meter_analysis.measured_units_consumed_kwh = measured
      if (finding) payload.meter_analysis.findings = [finding]
    }
    return payload
  }

  const analyzeBill = async (event) => {
    event.preventDefault()
    setStatus('')
    setLoading('bill-analysis')
    try {
      const response = await api.analyzeBill(billPayload())
      setAnalysis(response.data)
      showStatus('Analysis complete. The report and inputs have been saved to bill history.')
      await loadHistory()
    } catch (requestError) {
      showStatus(getErrorMessage(requestError), true)
    } finally {
      setLoading('')
    }
  }

  const fillExample = () => {
    setBusinessId('test-shop-1')
    setTariff({
      ...EMPTY_TARIFF,
      flat_rate_per_kwh: '6',
      fixed_monthly_charge: '125',
      surcharge_percent: '5',
      tax_percent: '2',
    })
    setTariffConfigured(false)
    setBill({
      ...EMPTY_BILL,
      billing_period: 'December 2026',
      actual_bill_amount: '1800',
      units_consumed: '220',
      previous_meter_reading: '12000',
      current_meter_reading: '12220',
      actual_fixed_charges: '125',
      actual_other_charges: '35',
    })
    setAppliances([])
    setApplianceEnergyKwh('')
    showStatus('Example values added. Review them, choose Save tariff, then choose Analyze this bill.')
  }

  const changeTariffType = (tariffType) => {
    setTariff((current) => ({
      ...current,
      tariff_type: tariffType,
      slabs: tariffType === 'slab' && current.slabs.length === 0
        ? [newSlab(), newSlab()]
        : current.slabs,
    }))
  }

  return (
    <main className="container bill-detective-page">
      <section className="card">
        <div className="card-header">
          <div>
            <h2>Bill Detective &amp; Tariff Management</h2>
            <p className="subtitle">Compare a bill with your configured tariff and measured or appliance-estimated energy.</p>
          </div>
          <span className={`pill ${tariffConfigured ? 'ok' : ''}`}>
            {tariffConfigured ? 'Tariff saved' : 'Not configured'}
          </span>
        </div>
        <div className="bill-business-header">
          <div className="field">
            <label htmlFor="bill-business-id">Business ID</label>
            <input
              id="bill-business-id"
              type="text"
              maxLength="100"
              placeholder="e.g. test-shop-1"
              autoComplete="organization"
              value={businessId}
              onChange={(event) => setBusinessId(event.target.value)}
              onBlur={loadBusiness}
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  event.preventDefault()
                  loadBusiness()
                }
              }}
            />
            <small>Tariffs and bill history are saved under this ID.</small>
          </div>
          <button type="button" className="secondary" onClick={fillExample}>
            Try with example values
          </button>
        </div>
        {status && <div className={`alert ${statusError ? 'err' : 'info'}`} role={statusError ? 'alert' : 'status'}>{status}</div>}
      </section>

      <div className="bill-detective-layout">
        <div>
          <section className="card">
            <div className="card-header">
              <div>
                <h2>Your electricity tariff</h2>
                <p className="subtitle">Save rates and charges for this Business ID. No utility rate is assumed.</p>
              </div>
            </div>
            <form onSubmit={saveTariff}>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="bill-tariff-type">Tariff structure</label>
                  <select id="bill-tariff-type" value={tariff.tariff_type} onChange={(event) => changeTariffType(event.target.value)}>
                    <option value="flat">Flat rate</option>
                    <option value="slab">Progressive slabs</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="bill-currency">Currency code</label>
                  <input id="bill-currency" minLength="3" maxLength="3" required value={tariff.currency} onChange={(event) => updateTariff('currency', event.target.value)} />
                  <small>Use a 3-letter currency code.</small>
                </div>
                {tariff.tariff_type === 'flat' && (
                  <div className="field">
                    <label htmlFor="bill-flat-rate">Rate per kWh</label>
                    <input id="bill-flat-rate" type="number" min="0" step="any" required value={tariff.flat_rate_per_kwh} onChange={(event) => updateTariff('flat_rate_per_kwh', event.target.value)} />
                  </div>
                )}
              </div>

              {tariff.tariff_type === 'slab' && (
                <section className="bill-form-section">
                  <div className="card-header">
                    <div>
                      <h3>Consumption slabs</h3>
                      <p className="subtitle">Rates apply progressively to units in each range. Leave the final limit empty.</p>
                    </div>
                    <button type="button" className="secondary" onClick={() => setTariff((current) => ({ ...current, slabs: [...current.slabs, newSlab()] }))}>
                      Add slab
                    </button>
                  </div>
                  <div className="bill-dynamic-list">
                    {tariff.slabs.map((slab, index) => (
                      <div className="bill-dynamic-row" key={`slab-${index}`}>
                        <div className="field">
                          <label htmlFor={`bill-slab-limit-${index}`}>Upper limit (kWh)</label>
                          <input id={`bill-slab-limit-${index}`} type="number" min="0.001" step="any" placeholder="No upper limit" value={slab.up_to_kwh} onChange={(event) => setTariff((current) => ({ ...current, slabs: current.slabs.map((item, itemIndex) => itemIndex === index ? { ...item, up_to_kwh: event.target.value } : item) }))} />
                        </div>
                        <div className="field">
                          <label htmlFor={`bill-slab-rate-${index}`}>Rate per kWh</label>
                          <input id={`bill-slab-rate-${index}`} type="number" min="0" step="any" required value={slab.rate_per_kwh} onChange={(event) => setTariff((current) => ({ ...current, slabs: current.slabs.map((item, itemIndex) => itemIndex === index ? { ...item, rate_per_kwh: event.target.value } : item) }))} />
                        </div>
                        <button type="button" className="secondary" onClick={() => setTariff((current) => ({ ...current, slabs: current.slabs.filter((_, itemIndex) => itemIndex !== index) }))}>
                          Remove
                        </button>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              <div className="form-grid">
                <div className="field">
                  <label htmlFor="bill-fixed-charge">Fixed monthly charge</label>
                  <input id="bill-fixed-charge" type="number" min="0" step="any" required value={tariff.fixed_monthly_charge} onChange={(event) => updateTariff('fixed_monthly_charge', event.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="bill-surcharge">Surcharge (%)</label>
                  <input id="bill-surcharge" type="number" min="0" max="100" step="any" required value={tariff.surcharge_percent} onChange={(event) => updateTariff('surcharge_percent', event.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="bill-tax">Tax (%)</label>
                  <input id="bill-tax" type="number" min="0" max="100" step="any" required value={tariff.tax_percent} onChange={(event) => updateTariff('tax_percent', event.target.value)} />
                </div>
              </div>

              <section className="bill-form-section">
                <div className="card-header">
                  <div>
                    <h3>Additional monthly charges</h3>
                    <p className="subtitle">Optional charges included in the estimate.</p>
                  </div>
                  <button type="button" className="secondary" onClick={() => setTariff((current) => ({ ...current, additional_charges: [...current.additional_charges, newCharge()] }))}>
                    Add charge
                  </button>
                </div>
                <div className="bill-dynamic-list">
                  {tariff.additional_charges.map((charge, index) => (
                    <div className="bill-dynamic-row" key={`charge-${index}`}>
                      <div className="field">
                        <label htmlFor={`bill-charge-name-${index}`}>Charge name</label>
                        <input id={`bill-charge-name-${index}`} maxLength="80" value={charge.name} onChange={(event) => setTariff((current) => ({ ...current, additional_charges: current.additional_charges.map((item, itemIndex) => itemIndex === index ? { ...item, name: event.target.value } : item) }))} />
                      </div>
                      <div className="field">
                        <label htmlFor={`bill-charge-amount-${index}`}>Amount per billing period</label>
                        <input id={`bill-charge-amount-${index}`} type="number" min="0" step="any" value={charge.amount} onChange={(event) => setTariff((current) => ({ ...current, additional_charges: current.additional_charges.map((item, itemIndex) => itemIndex === index ? { ...item, amount: event.target.value } : item) }))} />
                      </div>
                      <button type="button" className="secondary" onClick={() => setTariff((current) => ({ ...current, additional_charges: current.additional_charges.filter((_, itemIndex) => itemIndex !== index) }))}>
                        Remove
                      </button>
                    </div>
                  ))}
                </div>
              </section>

              <div className="optimization-actions">
                <button type="submit" disabled={Boolean(loading)}>
                  {loading === 'tariff-save' ? 'Saving...' : 'Save tariff'}
                </button>
              </div>
            </form>
          </section>

          <section className="card">
            <div className="card-header">
              <div>
                <h2>Electricity bill details</h2>
                <p className="subtitle">Billed units take priority; meter readings or meter-analysis data can fill in when units are not available.</p>
              </div>
            </div>
            <form onSubmit={analyzeBill}>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="bill-period">Billing period</label>
                  <input id="bill-period" maxLength="100" required placeholder="e.g. Nov 2026" value={bill.billing_period} onChange={(event) => updateBill('billing_period', event.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="bill-actual-amount">Actual bill amount ({tariff.currency})</label>
                  <input id="bill-actual-amount" type="number" min="0" step="any" required value={bill.actual_bill_amount} onChange={(event) => updateBill('actual_bill_amount', event.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="bill-units">Units consumed (kWh)</label>
                  <input id="bill-units" type="number" min="0" step="any" placeholder="If shown on bill" value={bill.units_consumed} onChange={(event) => updateBill('units_consumed', event.target.value)} />
                </div>
              </div>

              <details className="bill-form-section">
                <summary>More details (optional)</summary>
                <div className="form-grid bill-details-grid">
                  <div className="field">
                    <label htmlFor="bill-previous-reading">Previous meter reading</label>
                    <input id="bill-previous-reading" type="number" min="0" step="any" value={bill.previous_meter_reading} onChange={(event) => updateBill('previous_meter_reading', event.target.value)} />
                  </div>
                  <div className="field">
                    <label htmlFor="bill-current-reading">Current meter reading</label>
                    <input id="bill-current-reading" type="number" min="0" step="any" value={bill.current_meter_reading} onChange={(event) => updateBill('current_meter_reading', event.target.value)} />
                  </div>
                  <div className="field">
                    <label htmlFor="bill-actual-fixed">Actual fixed charges</label>
                    <input id="bill-actual-fixed" type="number" min="0" step="any" value={bill.actual_fixed_charges} onChange={(event) => updateBill('actual_fixed_charges', event.target.value)} />
                  </div>
                  <div className="field">
                    <label htmlFor="bill-actual-other">Other actual bill charges</label>
                    <input id="bill-actual-other" type="number" min="0" step="any" value={bill.actual_other_charges} onChange={(event) => updateBill('actual_other_charges', event.target.value)} />
                  </div>
                </div>
              </details>

              <section className="bill-form-section">
                <div className="card-header">
                  <div>
                    <h3>Appliance energy cross-check</h3>
                    <p className="subtitle">Enter appliance details or use a precomputed total—not both.</p>
                  </div>
                  <button type="button" className="secondary" disabled={hasExternalEnergy} onClick={() => setAppliances((current) => [...current, newAppliance()])}>
                    Add appliance
                  </button>
                </div>
                <div className="bill-source-options">
                  <button
                    type="button"
                    className={hasApplianceValues || !hasExternalEnergy ? 'active' : 'secondary'}
                    aria-pressed={hasApplianceValues || !hasExternalEnergy}
                    onClick={() => {
                      setApplianceEnergyKwh('')
                      if (appliances.length === 0) setAppliances([newAppliance()])
                    }}
                  >
                    Type appliances manually
                    <small>Add each appliance separately</small>
                  </button>
                  <button
                    type="button"
                    className={hasExternalEnergy ? 'active' : 'secondary'}
                    aria-pressed={hasExternalEnergy}
                    onClick={() => {
                      setAppliances([])
                      document.getElementById('bill-appliance-energy')?.focus()
                    }}
                  >
                    Use saved business estimate
                    <small>Enter a precomputed kWh total</small>
                  </button>
                </div>
                <div className="bill-dynamic-list">
                  {appliances.map((appliance, index) => (
                    <div className="bill-dynamic-row bill-appliance-row" key={`bill-appliance-${index}`}>
                      {[
                        ['Appliance', 'name', 'text', 'e.g. LED lights'],
                        ['Quantity', 'quantity', 'number', '1'],
                        ['Power (W)', 'power_w', 'number', 'Watts'],
                        ['Hours/day', 'hours_per_day', 'number', '0–24'],
                        ['Days/month', 'operating_days_per_month', 'number', '0–31'],
                        ['Duty cycle (%)', 'duty_cycle_percent', 'number', '100'],
                      ].map(([label, field, type, placeholder]) => (
                        <div className="field" key={field}>
                          <label htmlFor={`bill-appliance-${index}-${field}`}>{label}</label>
                          <input
                            id={`bill-appliance-${index}-${field}`}
                            type={type}
                            min={type === 'number' ? '0' : undefined}
                            step={type === 'number' ? (field === 'quantity' ? '1' : 'any') : undefined}
                            maxLength={type === 'text' ? '100' : undefined}
                            placeholder={placeholder}
                            disabled={hasExternalEnergy}
                            value={appliance[field]}
                            onChange={(event) => setAppliances((current) => current.map((item, itemIndex) => itemIndex === index ? { ...item, [field]: event.target.value } : item))}
                          />
                        </div>
                      ))}
                      <button type="button" className="secondary" disabled={hasExternalEnergy} onClick={() => setAppliances((current) => current.filter((_, itemIndex) => itemIndex !== index))}>
                        Remove
                      </button>
                    </div>
                  ))}
                </div>
                <div className="field bill-external-energy">
                  <label htmlFor="bill-appliance-energy">Precomputed appliance total (kWh/month)</label>
                  <input
                    id="bill-appliance-energy"
                    type="number"
                    min="0"
                    step="any"
                    placeholder="Optional existing-engine output"
                    disabled={hasApplianceValues}
                    value={applianceEnergyKwh}
                    onChange={(event) => setApplianceEnergyKwh(event.target.value)}
                  />
                  <small>When provided, appliance details are not sent or recalculated.</small>
                </div>
              </section>

              <details className="bill-form-section">
                <summary>Meter-analysis evidence (optional)</summary>
                <p className="subtitle">Supporting data does not by itself establish an error.</p>
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="bill-meter-analysis-units">Measured units from meter analysis (kWh)</label>
                    <input id="bill-meter-analysis-units" type="number" min="0" step="any" value={bill.meter_analysis_units} onChange={(event) => updateBill('meter_analysis_units', event.target.value)} />
                  </div>
                  <div className="field">
                    <label htmlFor="bill-meter-finding">Finding or note</label>
                    <input id="bill-meter-finding" maxLength="300" value={bill.meter_finding} onChange={(event) => updateBill('meter_finding', event.target.value)} />
                  </div>
                </div>
              </details>

              <div className="optimization-actions">
                <button type="submit" disabled={Boolean(loading)}>
                  {loading === 'bill-analysis' ? 'Analyzing...' : 'Analyze this bill'}
                </button>
              </div>
            </form>
          </section>

          {analysis && <AnalysisReport result={analysis} />}
        </div>

        <aside className="card bill-history">
          <div className="card-header">
            <div>
              <h2>Bill history</h2>
              <p className="subtitle">Recent analyses saved for this Business ID.</p>
            </div>
            <span className="pill">{historyBusinessId === businessId.trim() ? history.length : 0}</span>
          </div>
          {loading === 'tariff-load' && <p className="loading">Loading tariff and history...</p>}
          {historyError && <div className="alert err" role="alert">{historyError}</div>}
          {historyBusinessId !== businessId.trim() ? (
            <p className="empty">Enter a Business ID and leave the field or press Enter to load saved analyses.</p>
          ) : history.length === 0 ? (
            <p className="empty">No analyses saved for this business yet.</p>
          ) : (
            <div className="bill-history-list">
              {history.map((item) => (
                <button
                  type="button"
                  className="bill-history-item secondary"
                  key={item.analysis_id}
                  onClick={() => setAnalysis(item)}
                >
                  <span><strong>{item.billing_period}</strong><small>Analysis #{item.analysis_id}</small></span>
                  <span><small>Actual {money(item.actual_bill_amount, item.currency)}</small><small>
                    {item.difference_amount === null
                      ? 'No estimate'
                      : `${item.difference_amount > 0 ? '+' : ''}${money(item.difference_amount, item.currency)}`}
                  </small></span>
                </button>
              ))}
            </div>
          )}
        </aside>
      </div>
    </main>
  )
}
