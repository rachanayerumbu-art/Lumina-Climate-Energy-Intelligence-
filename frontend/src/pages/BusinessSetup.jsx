import React, { useState } from 'react'
import { api, setSelectedBusinessId } from '../services/api.js'
import './BusinessSetup.css'

const INITIAL_BUSINESS = {
  business_name: '',
  business_category: 'Grocery',
  location: '',
  operating_hours_per_day: 12,
  working_days_per_month: 30,
  monthly_budget: '',
}

const INITIAL_APPLIANCE = {
  name: '',
  quantity: 1,
  power_watts: '',
  hours_per_day: 1,
  days_per_month: 30,
  duty_cycle: 1,
  is_essential: true,
}

function getErrorMessage(error) {
  return error.response?.data?.detail || error.message || 'The request failed.'
}

export default function BusinessSetup() {
  const [business, setBusiness] = useState(INITIAL_BUSINESS)
  const [appliances, setAppliances] = useState([])
  const [appliance, setAppliance] = useState(INITIAL_APPLIANCE)
  const [editingIndex, setEditingIndex] = useState(null)
  const [summary, setSummary] = useState(null)
  const [savedBusinessId, setSavedBusinessId] = useState('')
  const [lookupId, setLookupId] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)

  const payload = () => ({
    ...business,
    operating_hours_per_day: Number(business.operating_hours_per_day),
    working_days_per_month: Number(business.working_days_per_month),
    monthly_budget: Number(business.monthly_budget),
    appliances: appliances.map((item) => ({
      ...item,
      quantity: Number(item.quantity),
      power_watts: Number(item.power_watts),
      hours_per_day: Number(item.hours_per_day),
      days_per_month: Number(item.days_per_month),
      duty_cycle: Number(item.duty_cycle),
    })),
  })

  const changeBusiness = (event) => {
    const { name, value } = event.target
    setBusiness((current) => ({ ...current, [name]: value }))
    setSummary(null)
  }

  const changeAppliance = (event) => {
    const { name, value, type, checked } = event.target
    setAppliance((current) => ({
      ...current,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }

  const addAppliance = (event) => {
    event.preventDefault()
    setError('')
    const item = {
      ...appliance,
      name: appliance.name.trim(),
      quantity: Number(appliance.quantity),
      power_watts: Number(appliance.power_watts),
      hours_per_day: Number(appliance.hours_per_day),
      days_per_month: Number(appliance.days_per_month),
      duty_cycle: Number(appliance.duty_cycle),
    }

    if (!item.name || item.quantity <= 0 || item.power_watts <= 0) {
      setError('Enter an appliance name, positive quantity, and positive power.')
      return
    }
    if (item.hours_per_day < 0 || item.hours_per_day > 24) {
      setError('Hours per day must be between 0 and 24.')
      return
    }
    if (item.days_per_month < 1 || item.days_per_month > 31) {
      setError('Days per month must be between 1 and 31.')
      return
    }
    if (item.duty_cycle < 0 || item.duty_cycle > 1) {
      setError('Duty cycle must be between 0 and 1.')
      return
    }

    setAppliances((current) =>
      editingIndex === null
        ? [...current, item]
        : current.map((existing, index) => (index === editingIndex ? item : existing))
    )
    setEditingIndex(null)
    setAppliance(INITIAL_APPLIANCE)
    setSummary(null)
  }

  const calculateEnergy = async () => {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const requestPayload = payload()
      if (!Number.isFinite(requestPayload.monthly_budget) || requestPayload.monthly_budget <= 0) {
        throw new Error('Enter a positive monthly electricity budget before calculating energy.')
      }
      const response = await api.businessEnergySummary(requestPayload)
      setSummary(response.data)
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setLoading(false)
    }
  }

  const saveBusiness = async () => {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const requestPayload = payload()
      if (!Number.isFinite(requestPayload.monthly_budget) || requestPayload.monthly_budget <= 0) {
        throw new Error('Enter a positive monthly electricity budget before saving the business.')
      }
      const response = await api.saveBusiness(requestPayload)
      const id = response.data.business_id
      setSavedBusinessId(String(id))
      setLookupId(String(id))
      setSelectedBusinessId(String(id))
      setMessage(`Business saved with ID ${id}.`)
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setLoading(false)
    }
  }

  const loadBusiness = async (event) => {
    event.preventDefault()
    if (!/^[1-9]\d*$/.test(lookupId) || !Number.isSafeInteger(Number(lookupId))) {
      setError('Enter a positive whole-number business ID.')
      return
    }

    setLoading(true)
    setError('')
    setMessage('')
    try {
      const response = await api.getBusiness(Number(lookupId))
      const saved = response.data
      setBusiness({
        business_name: saved.business_name,
        business_category: saved.business_category,
        location: saved.location,
        operating_hours_per_day: saved.operating_hours_per_day,
        working_days_per_month: saved.working_days_per_month,
        monthly_budget: saved.monthly_budget,
      })
      setAppliances(saved.appliances.map(({ id, ...item }) => item))
      setSavedBusinessId(String(saved.business_id))
      setSelectedBusinessId(String(saved.business_id))
      setSummary(null)
      setMessage(`Loaded business ${saved.business_id}.`)
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="container business-setup-page">
      <section className="card">
        <div className="card-header">
          <div>
            <h2>Business Setup & Energy Calculation</h2>
            <p className="subtitle">Enter business details and appliance usage to estimate monthly energy consumption.</p>
          </div>
          {savedBusinessId && <span className="pill ok">Saved business #{savedBusinessId}</span>}
        </div>

        <div className="form-grid">
          <div className="field">
            <label htmlFor="business-name">Business Name</label>
            <input id="business-name" name="business_name" required value={business.business_name} onChange={changeBusiness} />
          </div>
          <div className="field">
            <label htmlFor="business-category">Business Category</label>
            <select id="business-category" name="business_category" value={business.business_category} onChange={changeBusiness}>
              {['Grocery', 'Restaurant', 'Salon', 'Office', 'Other'].map((category) => (
                <option key={category}>{category}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="business-location">Location</label>
            <input id="business-location" name="location" required value={business.location} onChange={changeBusiness} />
          </div>
          <div className="field">
            <label htmlFor="business-hours">Operating Hours Per Day</label>
            <input id="business-hours" name="operating_hours_per_day" type="number" min="0" max="24" value={business.operating_hours_per_day} onChange={changeBusiness} />
          </div>
          <div className="field">
            <label htmlFor="working-days">Working Days Per Month</label>
            <input id="working-days" name="working_days_per_month" type="number" min="1" max="31" value={business.working_days_per_month} onChange={changeBusiness} />
          </div>
          <div className="field">
            <label htmlFor="monthly-budget">Monthly Electricity Budget</label>
            <input id="monthly-budget" name="monthly_budget" type="number" min="0.01" step="0.01" required value={business.monthly_budget} onChange={changeBusiness} />
            <small>The budget is saved without a currency code. Optimization comparisons require you to confirm a matching tariff currency.</small>
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <div>
            <h2>Appliances</h2>
            <p className="subtitle">Add appliance power and usage details for the energy estimate.</p>
          </div>
        </div>

        <form onSubmit={addAppliance}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="appliance-name">Appliance Name</label>
              <input id="appliance-name" name="name" required value={appliance.name} onChange={changeAppliance} />
            </div>
            <div className="field">
              <label htmlFor="appliance-quantity">Quantity</label>
              <input id="appliance-quantity" name="quantity" type="number" min="1" value={appliance.quantity} onChange={changeAppliance} />
            </div>
            <div className="field">
              <label htmlFor="appliance-power">Power (Watts)</label>
              <input id="appliance-power" name="power_watts" type="number" min="0.01" step="0.01" required value={appliance.power_watts} onChange={changeAppliance} />
            </div>
            <div className="field">
              <label htmlFor="appliance-hours">Hours Per Day</label>
              <input id="appliance-hours" name="hours_per_day" type="number" min="0" max="24" step="0.5" value={appliance.hours_per_day} onChange={changeAppliance} />
            </div>
            <div className="field">
              <label htmlFor="appliance-days">Days Per Month</label>
              <input id="appliance-days" name="days_per_month" type="number" min="1" max="31" value={appliance.days_per_month} onChange={changeAppliance} />
            </div>
            <div className="field">
              <label htmlFor="appliance-duty-cycle">Duty Cycle (0 to 1)</label>
              <input id="appliance-duty-cycle" name="duty_cycle" type="number" min="0" max="1" step="0.1" value={appliance.duty_cycle} onChange={changeAppliance} />
            </div>
            <label className="business-essential">
              <input name="is_essential" type="checkbox" checked={appliance.is_essential} onChange={changeAppliance} />
              Essential appliance
            </label>
          </div>
          <button type="submit">{editingIndex === null ? 'Add Appliance' : 'Update Appliance'}</button>
          {editingIndex !== null && (
            <button type="button" className="secondary" onClick={() => { setEditingIndex(null); setAppliance(INITIAL_APPLIANCE) }}>
              Cancel Edit
            </button>
          )}
        </form>

        {appliances.length === 0 ? (
          <div className="empty business-empty">No appliances added yet.</div>
        ) : (
          <div className="business-appliance-list">
            {appliances.map((item, index) => (
              <div className="business-appliance-row" key={`${item.name}-${index}`}>
                <span>{item.name} — {item.quantity} × {item.power_watts} W</span>
                <span>{item.hours_per_day} h/day, {item.days_per_month} days/month</span>
                <div>
                  <button type="button" className="secondary" onClick={() => { setAppliance({ ...item }); setEditingIndex(index) }}>Edit</button>
                  <button type="button" className="secondary" onClick={() => { setAppliances((current) => current.filter((_, i) => i !== index)); setSummary(null) }}>Remove</button>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="business-actions">
          <button type="button" disabled={loading || appliances.length === 0} onClick={calculateEnergy}>
            {loading ? 'Working...' : 'Calculate Energy'}
          </button>
          <button type="button" className="blue-btn" disabled={loading || !business.business_name.trim() || !business.location.trim()} onClick={saveBusiness}>
            Save Business
          </button>
        </div>

        <form className="business-load-form" onSubmit={loadBusiness}>
          <div className="field">
            <label htmlFor="business-id">Load Saved Business by ID</label>
            <input id="business-id" type="number" min="1" value={lookupId} onChange={(event) => setLookupId(event.target.value)} />
          </div>
          <button type="submit" className="secondary" disabled={loading || !lookupId}>Load Business</button>
        </form>

        {error && <div className="alert err" role="alert">{error}</div>}
        {message && <div className="alert info" role="status">{message}</div>}

        {summary && (
          <div className="business-summary">
            <h2>Monthly Energy Summary</h2>
            <p className="business-total">{summary.total_monthly_energy_kwh} kWh</p>
            <p className="subtitle">Total monthly consumption for {summary.business_name}</p>
            <div className="business-energy-grid">
              {summary.appliance_breakdown.map((item, index) => (
                <div className="business-energy-card" key={`${item.appliance_name}-${index}`}>
                  <strong>{item.appliance_name}</strong>
                  <span>{item.quantity} unit(s)</span>
                  <b>{item.monthly_energy_kwh} kWh</b>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </main>
  )
}
