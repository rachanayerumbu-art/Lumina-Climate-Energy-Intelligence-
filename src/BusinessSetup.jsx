import "./BusinessSetup.css";
import { useState } from "react";

function BusinessSetup() {
  const [business, setBusiness] = useState({
    business_name: "",
    business_category: "Grocery",
    location: "",
    operating_hours_per_day: 12,
    working_days_per_month: 30,
    monthly_budget: 8000,
  });

  const [appliances, setAppliances] = useState([]);
  const [editingIndex, setEditingIndex] = useState(null);
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const [appliance, setAppliance] = useState({
    name: "",
    quantity: 1,
    power_watts: "",
    hours_per_day: 1,
    days_per_month: 30,
    duty_cycle: 1,
    is_essential: true,
  });

  function handleBusinessChange(event) {
    const { name, value } = event.target;

    setBusiness({
      ...business,
      [name]: value,
    });
  }

  function handleApplianceChange(event) {
    const { name, value, type, checked } = event.target;

    setAppliance({
      ...appliance,
      [name]: type === "checkbox" ? checked : value,
    });
  }

  function addAppliance(event) {
  event.preventDefault();

  if (!appliance.name.trim()) {
  alert("Please enter an appliance name.");
  return;
}

if (Number(appliance.quantity) <= 0) {
  alert("Quantity must be greater than zero.");
  return;
}

if (Number(appliance.power_watts) <= 0) {
  alert("Power must be greater than zero.");
  return;
}

if (
  Number(appliance.hours_per_day) < 0 ||
  Number(appliance.hours_per_day) > 24
) {
  alert("Hours per day must be between 0 and 24.");
  return;
}

if (
  Number(appliance.days_per_month) < 1 ||
  Number(appliance.days_per_month) > 31
) {
  alert("Days per month must be between 1 and 31.");
  return;
}

if (
  Number(appliance.duty_cycle) < 0 ||
  Number(appliance.duty_cycle) > 1
) {
  alert("Duty cycle must be between 0 and 1.");
  return;
}

  const applianceData = {
    ...appliance,
    quantity: Number(appliance.quantity),
    power_watts: Number(appliance.power_watts),
    hours_per_day: Number(appliance.hours_per_day),
    days_per_month: Number(appliance.days_per_month),
    duty_cycle: Number(appliance.duty_cycle),
  };

  if (editingIndex !== null) {
    setAppliances(
      appliances.map((item, index) =>
        index === editingIndex ? applianceData : item
      )
    );
    setEditingIndex(null);
  } else {
    setAppliances([...appliances, applianceData]);
  }

  setSummary(null);

  setAppliance({
    name: "",
    quantity: 1,
    power_watts: "",
    hours_per_day: 1,
    days_per_month: 30,
    duty_cycle: 1,
    is_essential: true,
  });
}

  function deleteAppliance(index) {
    setAppliances(appliances.filter((_, i) => i !== index));
    setSummary(null);
  }

  async function calculateEnergy() {
    setLoading(true);
    setError("");
    setSummary(null);

    const payload = {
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
    };

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/energy/summary",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        }
      );

      if (!response.ok) {
        throw new Error("Unable to calculate energy consumption.");
      }

      const data = await response.json();
      setSummary(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="business-setup">
      <h1>Business Setup</h1>
      <p>Enter your business details and electricity-consuming appliances.</p>

      <h2>Business Details</h2>




<div className="business-grid">
  <div className="form-group">
    <label>Business Name</label>
    <input
      name="business_name"
      placeholder="Business Name"
      value={business.business_name}
      onChange={handleBusinessChange}
    />
  </div>

  <div className="form-group">
    <label>Business Category</label>
    <select
      name="business_category"
      value={business.business_category}
      onChange={handleBusinessChange}
    >
      <option>Grocery</option>
      <option>Restaurant</option>
      <option>Salon</option>
      <option>Office</option>
      <option>Other</option>
    </select>
  </div>

  <div className="form-group">
    <label>Location</label>
    <input
      name="location"
      placeholder="Location"
      value={business.location}
      onChange={handleBusinessChange}
    />
  </div>

  <div className="form-group">
    <label>Operating Hours Per Day</label>
    <input
      type="number"
      name="operating_hours_per_day"
      min="0"
      max="24"
      value={business.operating_hours_per_day}
      onChange={handleBusinessChange}
    />
  </div>

  <div className="form-group">
    <label>Working Days Per Month</label>
    <input
      type="number"
      name="working_days_per_month"
      min="1"
      max="31"
      value={business.working_days_per_month}
      onChange={handleBusinessChange}
    />
  </div>

  <div className="form-group">
    <label>Monthly Electricity Budget (₹)</label>
    <input
      type="number"
      name="monthly_budget"
      min="1"
      value={business.monthly_budget}
      onChange={handleBusinessChange}
    />
  </div>
</div>


<h2>Appliance Details</h2>

<form onSubmit={addAppliance}>
  <div className="appliance-grid">
    <div className="form-group">
      <label>Appliance Name</label>
      <input
        name="name"
        placeholder="e.g. Refrigerator"
        value={appliance.name}
        onChange={handleApplianceChange}
        required
      />
    </div>

    <div className="form-group">
      <label>Quantity</label>
      <input
        name="quantity"
        type="number"
        min="1"
        value={appliance.quantity}
        onChange={handleApplianceChange}
      />
    </div>

    <div className="form-group">
      <label>Power (Watts)</label>
      <input
        name="power_watts"
        type="number"
        min="1"
        placeholder="e.g. 250"
        value={appliance.power_watts}
        onChange={handleApplianceChange}
        required
      />
    </div>

    <div className="form-group">
      <label>Hours Per Day</label>
      <input
        name="hours_per_day"
        type="number"
        min="0"
        max="24"
        step="0.5"
        value={appliance.hours_per_day}
        onChange={handleApplianceChange}
      />
    </div>

    <div className="form-group">
      <label>Days Per Month</label>
      <input
        name="days_per_month"
        type="number"
        min="1"
        max="31"
        value={appliance.days_per_month}
        onChange={handleApplianceChange}
      />
    </div>

    <div className="form-group">
      <label>Duty Cycle (0 to 1)</label>
      <input
        name="duty_cycle"
        type="number"
        min="0"
        max="1"
        step="0.1"
        value={appliance.duty_cycle}
        onChange={handleApplianceChange}
      />
    </div>
  </div>

 <button type="submit">
  {editingIndex !== null ? "Update Appliance" : "Add Appliance"}
</button>
</form>

      <h2>Added Appliances</h2>


{appliances.map((item, index) => (
  <div className="appliance-item" key={index}>
    <span>
      {item.name} — {item.quantity} × {item.power_watts} W
    </span>

    <button
      type="button"
      onClick={() => {
        setAppliance({ ...item });
        setEditingIndex(index);
      }}
    >
      Edit
    </button>

    <button
      type="button"
      onClick={() => deleteAppliance(index)}
    >
      Delete
    </button>
  </div>
))}


      <button
        type="button"
        onClick={calculateEnergy}
        disabled={loading || appliances.length === 0}
      >
        {loading ? "Calculating..." : "Calculate Energy"}
      </button>

      {error && <p style={{ color: "red" }}>{error}</p>}


{summary && (
  <div className="energy-summary">
    <h2>Monthly Energy Summary</h2>

    <div className="total-energy-card">
      <p>Total Monthly Consumption</p>
      <h1>{summary.total_monthly_energy_kwh} kWh</h1>
    </div>

    <h3>Appliance-wise Consumption</h3>

    <div className="energy-breakdown">
      {summary.appliance_breakdown.map((item, index) => (
        <div className="energy-card" key={index}>
          <h3>{item.appliance_name}</h3>
          <p>{item.quantity} unit(s)</p>
          <h2>{item.monthly_energy_kwh} kWh</h2>
          <p>Monthly consumption</p>
        </div>
      ))}
    </div>
  </div>
)}

    </div>
  );
}

export default BusinessSetup;
