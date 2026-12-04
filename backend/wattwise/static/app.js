const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const businessInput = $("#business-id");
const statusMessage = $("#status-message");
const tariffForm = $("#tariff-form");
const billForm = $("#bill-form");
let tariffConfigured = false;

function showStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("error", isError);
  statusMessage.hidden = false;
  statusMessage.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function hideStatus() {
  statusMessage.hidden = true;
  statusMessage.textContent = "";
  statusMessage.classList.remove("error");
}

async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg).join("; ")
      : data.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return data;
}

function numberValue(selector, { required = false } = {}) {
  const raw = $(selector).value.trim();
  if (raw === "") {
    if (required) throw new Error("Complete the required numeric fields.");
    return undefined;
  }
  const value = Number(raw);
  if (!Number.isFinite(value) || value < 0) {
    throw new Error("Enter a valid non-negative number in each completed numeric field.");
  }
  return value;
}

function money(value, currency) {
  if (value === null || value === undefined) return "Not available";
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return `${currency} ${Number(value).toFixed(2)}`;
  }
}

function quantity(value, digits = 2) {
  if (value === null || value === undefined) return "Not available";
  return `${Number(value).toLocaleString(undefined, {
    maximumFractionDigits: digits,
  })}`;
}

function setTariffState(configured) {
  tariffConfigured = configured;
  const state = $("#tariff-state");
  state.textContent = configured ? "Tariff saved" : "Not configured";
  state.classList.toggle("configured", configured);
}

function addSlabRow(slab = {}) {
  const row = document.createElement("div");
  row.className = "dynamic-row slab-row";
  const limitLabel = document.createElement("label");
  limitLabel.textContent = "Upper limit (kWh)";
  const limit = document.createElement("input");
  limit.type = "number";
  limit.min = "0.001";
  limit.step = "0.001";
  limit.className = "slab-limit";
  limit.placeholder = "No upper limit";
  if (slab.up_to_kwh !== null && slab.up_to_kwh !== undefined) limit.value = slab.up_to_kwh;
  limitLabel.append(limit);
  const rateLabel = document.createElement("label");
  rateLabel.textContent = "Rate per kWh";
  const rate = document.createElement("input");
  rate.type = "number";
  rate.min = "0";
  rate.step = "0.001";
  rate.className = "slab-rate";
  rate.placeholder = "Enter rate";
  if (slab.rate_per_kwh !== undefined) rate.value = slab.rate_per_kwh;
  rateLabel.append(rate);
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "button-remove";
  remove.textContent = "Remove";
  remove.setAttribute("aria-label", "Remove tariff slab");
  remove.addEventListener("click", () => row.remove());
  row.append(limitLabel, rateLabel, remove);
  $("#slab-list").append(row);
}

function addChargeRow(charge = {}) {
  const row = document.createElement("div");
  row.className = "dynamic-row";
  const nameLabel = document.createElement("label");
  nameLabel.textContent = "Charge name";
  const name = document.createElement("input");
  name.className = "charge-name";
  name.maxLength = 80;
  name.placeholder = "e.g. Meter fee";
  name.value = charge.name || "";
  nameLabel.append(name);
  const amountLabel = document.createElement("label");
  amountLabel.textContent = "Amount per billing period";
  const amount = document.createElement("input");
  amount.type = "number";
  amount.min = "0";
  amount.step = "0.01";
  amount.className = "charge-amount";
  amount.placeholder = "0.00";
  if (charge.amount !== undefined) amount.value = charge.amount;
  amountLabel.append(amount);
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "button-remove";
  remove.textContent = "Remove";
  remove.setAttribute("aria-label", "Remove additional charge");
  remove.addEventListener("click", () => row.remove());
  row.append(nameLabel, amountLabel, remove);
  $("#charge-list").append(row);
}

function addApplianceRow(appliance = {}) {
  const row = document.createElement("div");
  row.className = "appliance-row";
  const fields = [
    ["Appliance", "name", "text", "e.g. LED lights"],
    ["Qty", "quantity", "number", "1"],
    ["Power (W)", "power_w", "number", "Watts"],
    ["Hours/day", "hours_per_day", "number", "0–24"],
    ["Days/month", "operating_days_per_month", "number", "0–31"],
    ["Duty cycle (%)", "duty_cycle_percent", "number", "100"],
  ];
  for (const [labelText, key, type, placeholder] of fields) {
    const label = document.createElement("label");
    label.textContent = labelText;
    const input = document.createElement("input");
    input.type = type;
    input.dataset.field = key;
    input.placeholder = placeholder;
    if (type === "number") {
      input.min = "0";
      input.step = key === "quantity" ? "1" : "0.01";
    } else {
      input.maxLength = 100;
    }
    if (appliance[key] !== undefined) input.value = appliance[key];
    if (key === "duty_cycle_percent" && appliance.duty_cycle !== undefined) {
      input.value = Number(appliance.duty_cycle) * 100;
    }
    input.addEventListener("input", syncApplianceMode);
    label.append(input);
    row.append(label);
  }
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "remove-appliance";
  remove.textContent = "×";
  remove.setAttribute("aria-label", "Remove appliance");
  remove.addEventListener("click", () => {
    row.remove();
    syncApplianceMode();
  });
  row.append(remove);
  $("#appliance-list").append(row);
  syncApplianceMode();
}

function syncApplianceMode() {
  const externalEnergy = $("#external-appliance-energy");
  const rows = $$(".appliance-row", $("#appliance-list"));
  const externalHasValue = externalEnergy.value.trim() !== "";
  const applianceHasValue = rows.some((row) =>
    $$("input", row).some((input) => input.value.trim() !== ""),
  );

  $("#add-appliance").disabled = externalHasValue;
  externalEnergy.disabled = applianceHasValue;

  $("#use-appliance-details").classList.toggle("active", applianceHasValue || (!externalHasValue && !applianceHasValue));
  $("#use-appliance-total").classList.toggle("active", externalHasValue);

  $$(".appliance-row", $("#appliance-list")).forEach((row) => {
    $$("input, button", row).forEach((control) => {
      control.disabled = externalHasValue;
    });
  });

  if (externalHasValue || applianceHasValue) {
    const chosen = externalHasValue
      ? "Using the precomputed appliance total; appliance rows are disabled."
      : "Using appliance details; the precomputed total is disabled.";
    externalEnergy.closest(".external-energy").dataset.mode = chosen;
  } else {
    delete externalEnergy.closest(".external-energy").dataset.mode;
  }
}

function fillExampleValues() {
  hideStatus();
  businessInput.value = "test-shop-1";
  $("#current-business-name").textContent = "test-shop-1";
  $("#currency").value = "INR";
  $("#bill-currency-suffix").textContent = "INR";
  $("#tariff-type").value = "flat";
  $("#flat-rate").value = "6";
  $("#fixed-charge").value = "125";
  $("#surcharge").value = "5";
  $("#tax").value = "2";
  $("#billing-period").value = "December 2026";
  $("#actual-bill").value = "1800";
  $("#units-consumed").value = "220";
  $("#previous-reading").value = "12000";
  $("#current-reading").value = "12220";
  $("#actual-fixed").value = "125";
  $("#actual-other").value = "35";
  $("#meter-analysis-units").value = "";
  $("#meter-finding").value = "";
  $("#external-appliance-energy").value = "";
  $("#appliance-list").replaceChildren();
  updateTariffFields();
  syncApplianceMode();
  showStatus(
    "Example values added. Review them, choose Save tariff, then choose Analyze this bill.",
  );
}

function tariffPayload() {
  const businessId = businessInput.value.trim();
  if (!businessId) throw new Error("Enter a Business ID before saving a tariff.");
  const tariffType = $("#tariff-type").value;
  const slabs = [];
  if (tariffType === "slab") {
    const rows = $$(".slab-row", $("#slab-list"));
    if (!rows.length) throw new Error("Add at least one consumption slab.");
    rows.forEach((row, index) => {
      const limitRaw = $(".slab-limit", row).value.trim();
      const rateRaw = $(".slab-rate", row).value.trim();
      if (rateRaw === "") throw new Error(`Enter a rate for slab ${index + 1}.`);
      slabs.push({
        up_to_kwh: limitRaw === "" ? null : Number(limitRaw),
        rate_per_kwh: Number(rateRaw),
      });
    });
    if (slabs[slabs.length - 1].up_to_kwh !== null) {
      throw new Error("Leave the final slab limit empty so it covers all remaining units.");
    }
  }

  const charges = [];
  for (const [index, row] of $$(".dynamic-row:not(.slab-row)", $("#charge-list")).entries()) {
    const name = $(".charge-name", row).value.trim();
    const amountRaw = $(".charge-amount", row).value.trim();
    if (!name && !amountRaw) continue;
    if (!name || amountRaw === "") throw new Error(`Complete the name and amount for additional charge ${index + 1}.`);
    charges.push({ name, amount: Number(amountRaw) });
  }

  const payload = {
    business_id: businessId,
    currency: $("#currency").value.trim().toUpperCase(),
    tariff_type: tariffType,
    fixed_monthly_charge: numberValue("#fixed-charge", { required: true }),
    additional_charges: charges,
    surcharge_percent: numberValue("#surcharge", { required: true }),
    tax_percent: numberValue("#tax", { required: true }),
  };
  if (tariffType === "flat") {
    payload.flat_rate_per_kwh = numberValue("#flat-rate", { required: true });
  } else {
    payload.slabs = slabs;
  }
  return payload;
}

function appliancePayload() {
  const rows = $$(".appliance-row", $("#appliance-list"));
  const appliances = [];
  for (const [index, row] of rows.entries()) {
    const values = Object.fromEntries(
      $$("input", row).map((input) => [input.dataset.field, input.value.trim()]),
    );
    if (!Object.values(values).some(Boolean)) continue;
    const required = ["name", "quantity", "power_w", "hours_per_day", "operating_days_per_month"];
    if (required.some((key) => values[key] === "")) {
      throw new Error(`Complete all appliance fields in row ${index + 1}, or remove the row.`);
    }
    const duty = values.duty_cycle_percent === "" ? 100 : Number(values.duty_cycle_percent);
    if (duty > 100) throw new Error(`Duty cycle in appliance row ${index + 1} must be 100% or less.`);
    appliances.push({
      name: values.name,
      quantity: Number(values.quantity),
      power_w: Number(values.power_w),
      hours_per_day: Number(values.hours_per_day),
      operating_days_per_month: Number(values.operating_days_per_month),
      duty_cycle: duty / 100,
    });
  }
  return appliances;
}

async function loadTariff() {
  hideStatus();
  const businessId = businessInput.value.trim();
  if (!businessId) {
    setTariffState(false);
    return;
  }
  try {
    const config = await api(`/tariff/configure?business_id=${encodeURIComponent(businessId)}`);
    $("#current-business-name").textContent = businessId;
    $("#currency").value = config.currency;
    $("#bill-currency-suffix").textContent = config.currency;
    $("#tariff-type").value = config.tariff_type;
    $("#flat-rate").value = config.flat_rate_per_kwh ?? "";
    $("#fixed-charge").value = config.fixed_monthly_charge;
    $("#surcharge").value = config.surcharge_percent;
    $("#tax").value = config.tax_percent;
    $("#slab-list").replaceChildren();
    config.slabs.forEach((slab) => addSlabRow(slab));
    $("#charge-list").replaceChildren();
    config.additional_charges.forEach((charge) => addChargeRow(charge));
    updateTariffFields();
    setTariffState(true);
    await loadHistory();
  } catch (error) {
    setTariffState(false);
    if (!error.message.startsWith("No tariff is configured")) {
      showStatus(error.message, true);
    } else {
      clearTariffForm();
      showStatus("No tariff saved for this Business ID yet. Add your rates and save the tariff.");
    }
    await loadHistory();
  }
}

async function loadSavedBusinessEstimate() {
  const businessId = businessInput.value.trim();
  if (!/^\d+$/.test(businessId) || !Number.isSafeInteger(Number(businessId)) || Number(businessId) <= 0) {
    return;
  }

  const hasApplianceValues = $$(".appliance-row", $("#appliance-list")).some((row) =>
    $$("input", row).some((input) => input.value.trim() !== ""),
  );
  if (hasApplianceValues) {
    showStatus("Clear the appliance rows first to load the saved Business Setup estimate.", true);
    return;
  }

  const externalEnergy = $("#external-appliance-energy");
  externalEnergy.value = "";
  syncApplianceMode();

  try {
    const business = await api(`/business/${encodeURIComponent(businessId)}`);
    const summary = await api("/energy/summary", {
      method: "POST",
      body: JSON.stringify(business),
    });
    const estimate = summary.total_monthly_energy_kwh;
    if (estimate === 0) {
      showStatus("Saved business has no usable appliance data (0 kWh/month).");
      return;
    }

    externalEnergy.value = String(estimate);
    syncApplianceMode();
    showStatus(`Estimate loaded from business #${businessId}: ${estimate} kWh/month`);
  } catch (error) {
    externalEnergy.value = "";
    syncApplianceMode();
    const message = error.message === "Business not found"
      ? `Business #${businessId} was not found. Check the Business Setup ID.`
      : `Could not load the saved business estimate: ${error.message}`;
    showStatus(message, true);
  }
}

async function loadBusinessById() {
  await loadTariff();
  await loadSavedBusinessEstimate();
}

function clearTariffForm() {
  $("#currency").value = "INR";
  $("#bill-currency-suffix").textContent = "INR";
  $("#tariff-type").value = "flat";
  $("#flat-rate").value = "";
  $("#fixed-charge").value = "0";
  $("#surcharge").value = "0";
  $("#tax").value = "0";
  $("#slab-list").replaceChildren();
  $("#charge-list").replaceChildren();
  updateTariffFields();
}

function updateTariffFields() {
  const isSlab = $("#tariff-type").value === "slab";
  $("#flat-rate-field").hidden = isSlab;
  $("#flat-rate").required = !isSlab;
  $("#slab-fields").hidden = !isSlab;
  if (isSlab && !$("#slab-list").children.length) {
    addSlabRow();
    addSlabRow();
  }
}

async function saveTariff(event) {
  event.preventDefault();
  hideStatus();
  try {
    const config = await api("/tariff/configure", {
      method: "POST",
      body: JSON.stringify(tariffPayload()),
    });
    setTariffState(true);
    $("#bill-currency-suffix").textContent = config.currency;
    showStatus(`Tariff saved for ${config.business_id}. This configuration will be used for future bill analyses.`);
    await loadHistory();
  } catch (error) {
    showStatus(error.message, true);
  }
}

function optionalNumber(selector) {
  const value = numberValue(selector);
  return value === undefined ? undefined : value;
}

function billPayload() {
  const businessId = businessInput.value.trim();
  if (!businessId) throw new Error("Enter a Business ID before analyzing a bill.");
  const payload = {
    business_id: businessId,
    billing_period: $("#billing-period").value.trim(),
    actual_bill_amount: numberValue("#actual-bill", { required: true }),
  };
  if (!payload.billing_period) throw new Error("Enter the billing period shown on your bill.");
  const fields = [
    ["units_consumed", "#units-consumed"],
    ["previous_meter_reading", "#previous-reading"],
    ["current_meter_reading", "#current-reading"],
    ["actual_fixed_charges", "#actual-fixed"],
    ["actual_other_charges", "#actual-other"],
  ];
  for (const [key, selector] of fields) {
    const value = optionalNumber(selector);
    if (value !== undefined) payload[key] = value;
  }
  const appliances = appliancePayload();
  const externalEnergy = optionalNumber("#external-appliance-energy");
  if (externalEnergy !== undefined && appliances.length) {
    throw new Error("Choose only one appliance source: use appliance details or enter the precomputed energy-engine total, not both.");
  }
  if (externalEnergy !== undefined) payload.appliance_energy_kwh = externalEnergy;
  else if (appliances.length) payload.appliances = appliances;

  const measured = optionalNumber("#meter-analysis-units");
  const finding = $("#meter-finding").value.trim();
  if (measured !== undefined || finding) {
    payload.meter_analysis = {};
    if (measured !== undefined) payload.meter_analysis.measured_units_consumed_kwh = measured;
    if (finding) payload.meter_analysis.findings = [finding];
  }
  return payload;
}

async function analyzeBill(event) {
  event.preventDefault();
  hideStatus();
  try {
    const result = await api("/bill/analyze", {
      method: "POST",
      body: JSON.stringify(billPayload()),
    });
    renderAnalysis(result);
    $("#results-panel").hidden = false;
    $("#results-panel").scrollIntoView({ behavior: "smooth", block: "start" });
    showStatus("Analysis complete. The report and inputs have been saved to bill history.");
    await loadHistory();
  } catch (error) {
    showStatus(error.message, true);
  }
}

function setText(selector, value) {
  $(selector).textContent = value;
}

function renderBars(selector, values, currency) {
  const chart = $(selector);
  chart.replaceChildren();
  const available = values.filter((item) => item.value !== null && item.value !== undefined);
  const maximum = Math.max(1, ...available.map((item) => item.value));
  for (const item of values) {
    const row = document.createElement("div");
    row.className = "bar-row";
    const label = document.createElement("span");
    label.className = "bar-label";
    label.textContent = item.label;
    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = `bar-fill${item.estimate ? " estimate" : ""}`;
    fill.style.width = item.value === null || item.value === undefined
      ? "0%"
      : `${Math.max(item.value > 0 ? 1 : 0, (item.value / maximum) * 100)}%`;
    track.append(fill);
    const value = document.createElement("span");
    value.className = "bar-value";
    value.textContent = item.value === null || item.value === undefined
      ? "N/A"
      : currency
        ? money(item.value, currency)
        : quantity(item.value, 3);
    row.append(label, track, value);
    chart.append(row);
  }
}

function renderTariffDetails(result) {
  const card = $("#slab-breakdown-card");
  const calc = result.tariff_calculation;
  if (!calc) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  setText("#calculation-method", calc.method);
  setText("#estimate-total", money(calc.estimated_bill_amount, result.currency));
  const breakdown = $("#slab-breakdown");
  breakdown.replaceChildren();
  const maxUnits = Math.max(1, ...calc.slab_breakdown.map((slab) => slab.units_kwh));
  calc.slab_breakdown.forEach((slab, index) => {
    const item = document.createElement("div");
    item.className = "slab-item";
    const info = document.createElement("div");
    const label = document.createElement("div");
    label.className = "slab-label";
    const range = slab.to_kwh === null
      ? `${quantity(slab.from_kwh)} kWh and above`
      : `${quantity(slab.from_kwh)}–${quantity(slab.to_kwh)} kWh`;
    const rateLabel = calc.method.startsWith("Flat tariff") ? "Flat rate" : `Slab ${index + 1}`;
    label.textContent = `${rateLabel} (${range}): ${quantity(slab.units_kwh, 3)} units at ${result.currency} ${quantity(slab.rate_per_kwh, 3)} / kWh`;
    const bar = document.createElement("div");
    bar.className = "slab-bar";
    const fill = document.createElement("span");
    fill.style.width = `${Math.max(slab.units_kwh > 0 ? 2 : 0, slab.units_kwh / maxUnits * 100)}%`;
    bar.append(fill);
    info.append(label, bar);
    const amount = document.createElement("span");
    amount.className = "slab-amount";
    amount.textContent = money(slab.amount, result.currency);
    item.title = range;
    item.append(info, amount);
    breakdown.append(item);
  });
  const charges = $("#charge-breakdown");
  charges.replaceChildren();
  [
    ["Energy charges", calc.energy_charge],
    ["Fixed charge", calc.fixed_charge],
    ...(calc.additional_charges.length
      ? calc.additional_charges.map((charge) => [charge.name, charge.amount])
      : [["Additional charges", calc.additional_charges_total]]),
    [`Surcharge (${calc.surcharge_percent}%)`, calc.surcharge_amount],
    [`Tax (${calc.tax_percent}%)`, calc.tax_amount],
  ].forEach(([labelText, amount]) => {
    const line = document.createElement("div");
    line.className = "charge-line";
    const label = document.createElement("span");
    label.textContent = labelText;
    const value = document.createElement("strong");
    value.textContent = money(amount, result.currency);
    line.append(label, value);
    charges.append(line);
  });
  const assumptions = $("#tariff-assumptions");
  assumptions.replaceChildren();
  calc.assumptions.forEach((assumption) => {
    const item = document.createElement("li");
    item.textContent = assumption;
    assumptions.append(item);
  });
}

function renderActualBillCharges(result) {
  const card = $("#actual-bill-charges");
  const charges = $("#actual-charge-breakdown");
  charges.replaceChildren();
  const actual = [
    ["Actual fixed charges", result.actual_fixed_charges],
    ["Actual other charges", result.actual_other_charges],
  ].filter(([, amount]) => amount !== null);
  if (!actual.length) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  actual.forEach(([labelText, amount]) => {
    const line = document.createElement("div");
    line.className = "charge-line";
    const label = document.createElement("span");
    label.textContent = labelText;
    const value = document.createElement("strong");
    value.textContent = money(amount, result.currency);
    line.append(label, value);
    charges.append(line);
  });
}

function renderApplianceDetails(result) {
  const card = $("#appliance-reconciliation");
  const reconciliation = result.appliance_reconciliation;
  if (!reconciliation) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  setText("#appliance-explanation", reconciliation.explanation);
  const difference = reconciliation.difference_units_kwh;
  setText(
    "#appliance-difference",
    difference === null
      ? "Billed units unavailable"
      : `${difference >= 0 ? "+" : ""}${quantity(difference, 3)} kWh · ${reconciliation.percentage_difference === null ? "percentage N/A" : `${reconciliation.percentage_difference}%`}`,
  );
  const breakdown = $("#appliance-breakdown");
  breakdown.replaceChildren();
  if (reconciliation.appliance_breakdown.length) {
    reconciliation.appliance_breakdown.forEach((appliance) => {
      const pill = document.createElement("span");
      pill.className = "appliance-pill";
      pill.textContent = `${appliance.name}: ${quantity(appliance.monthly_energy_kwh, 3)} kWh / month`;
      breakdown.append(pill);
    });
  } else {
    const pill = document.createElement("span");
    pill.className = "appliance-pill";
    pill.textContent = `Total from existing energy engine: ${quantity(reconciliation.estimated_appliance_consumption_kwh, 3)} kWh / month`;
    breakdown.append(pill);
  }
}

function renderAnalysis(result) {
  setText("#analysis-period", result.billing_period);
  setText("#metric-actual-bill", money(result.actual_bill_amount, result.currency));
  setText("#metric-estimated-bill", money(result.estimated_bill_amount, result.currency));
  setText("#metric-estimated-source", result.bill_estimate_consumption_source === "appliance_estimate"
    ? "Tariff estimate uses appliance energy"
    : "Based on configured tariff");
  const difference = $("#metric-difference");
  difference.textContent = result.difference_amount === null
    ? "Not available"
    : `${result.difference_amount > 0 ? "+" : ""}${money(result.difference_amount, result.currency)}`;
  difference.classList.toggle("positive", result.difference_amount > 0);
  difference.classList.toggle("negative", result.difference_amount < 0);
  setText("#metric-percentage", result.percentage_difference === null
    ? "Percentage difference unavailable"
    : `${result.percentage_difference > 0 ? "+" : ""}${result.percentage_difference}% of estimate`);
  setText("#metric-actual-units", result.actual_consumption_kwh === null
    ? "Not available"
    : `${quantity(result.actual_consumption_kwh, 3)} kWh`);
  setText("#metric-consumption-source", {
    bill_units: "Units shown on bill",
    meter_readings: "From meter reading difference",
    meter_analysis: "From meter-analysis evidence",
    missing: "No measured units supplied",
  }[result.consumption_source]);
  setText("#bill-chart-unit", result.currency);
  renderBars("#bill-chart", [
    { label: "Actual", value: result.actual_bill_amount },
    { label: "Estimated", value: result.estimated_bill_amount, estimate: true },
  ], result.currency);
  renderBars("#consumption-chart", [
    { label: "Billed", value: result.actual_consumption_kwh },
    {
      label: "Appliance",
      value: result.appliance_reconciliation?.estimated_appliance_consumption_kwh ?? null,
      estimate: true,
    },
  ]);
  renderActualBillCharges(result);
  renderTariffDetails(result);
  renderApplianceDetails(result);
  setText("#discrepancy-explanation", result.discrepancy_explanation);
  const notes = $("#analysis-notes");
  const missing = $("#missing-information");
  const warnings = $("#analysis-warnings");
  missing.replaceChildren();
  warnings.replaceChildren();
  result.missing_information.forEach((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    missing.append(item);
  });
  result.warnings.forEach((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    warnings.append(item);
  });
  notes.hidden = !result.missing_information.length && !result.warnings.length;
  setText("#analysis-id", `Analysis #${result.analysis_id} · ${result.business_id}`);
}

async function loadHistory() {
  const businessId = businessInput.value.trim();
  const list = $("#history-list");
  const count = $("#history-count");
  list.replaceChildren();
  if (!businessId) {
    count.textContent = "0";
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "Enter a Business ID to see saved analyses.";
    list.append(empty);
    return;
  }
  try {
    const data = await api(`/bill/history?business_id=${encodeURIComponent(businessId)}&limit=20`);
    count.textContent = String(data.analyses.length);
    if (!data.analyses.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "No analyses saved for this business yet.";
      list.append(empty);
      return;
    }
    data.analyses.forEach((analysis) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "history-item";
      const top = document.createElement("span");
      top.className = "history-item-top";
      const period = document.createElement("span");
      period.className = "history-period";
      period.textContent = analysis.billing_period;
      const id = document.createElement("span");
      id.className = "history-date";
      id.textContent = `#${analysis.analysis_id}`;
      top.append(period, id);
      const bottom = document.createElement("span");
      bottom.className = "history-item-bottom";
      const amount = document.createElement("span");
      amount.textContent = `Actual ${money(analysis.actual_bill_amount, analysis.currency)}`;
      const difference = document.createElement("span");
      difference.className = "history-difference";
      difference.textContent = analysis.difference_amount === null
        ? "No estimate"
        : `${analysis.difference_amount > 0 ? "+" : ""}${money(analysis.difference_amount, analysis.currency)}`;
      bottom.append(amount, difference);
      button.append(top, bottom);
      button.addEventListener("click", () => {
        renderAnalysis(analysis);
        $("#results-panel").hidden = false;
        $("#results-panel").scrollIntoView({ behavior: "smooth", block: "start" });
      });
      list.append(button);
    });
  } catch (error) {
    count.textContent = "0";
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = error.message;
    list.append(empty);
  }
}

$("#tariff-type").addEventListener("change", updateTariffFields);
$("#add-slab").addEventListener("click", () => addSlabRow());
$("#add-charge").addEventListener("click", () => addChargeRow());
$("#add-appliance").addEventListener("click", () => addApplianceRow());
$("#currency").addEventListener("input", (event) => {
  $("#bill-currency-suffix").textContent = event.target.value.toUpperCase() || "INR";
});
$("#external-appliance-energy").addEventListener("input", syncApplianceMode);
$("#fill-example").addEventListener("click", fillExampleValues);
$("#use-appliance-details").addEventListener("click", () => {
  $("#external-appliance-energy").value = "";
  syncApplianceMode();
  if (!$("#appliance-list").children.length) addApplianceRow();
  $("#appliance-list").scrollIntoView({ behavior: "smooth", block: "center" });
});
$("#use-appliance-total").addEventListener("click", () => {
  $("#appliance-list").replaceChildren();
  syncApplianceMode();
  $("#external-appliance-energy").scrollIntoView({ behavior: "smooth", block: "center" });
  $("#external-appliance-energy").focus();
});
$("#menu-button").addEventListener("click", () => {
  const sidebar = $("#sidebar");
  const isOpen = sidebar.classList.toggle("open");
  $("#menu-button").setAttribute("aria-expanded", String(isOpen));
});

$$("[data-coming-soon]").forEach((button) => {
  button.addEventListener("click", () => {
    const moduleName = button.dataset.comingSoon;
    showStatus(
      `${moduleName} is not connected to this Bill Detective build yet. No demo or placeholder business data is being shown.`,
      true,
    );
    if (window.innerWidth <= 780) {
      $("#sidebar").classList.remove("open");
      $("#menu-button").setAttribute("aria-expanded", "false");
    }
  });
});

$$("[data-module='bill-detective']").forEach((button) => {
  button.addEventListener("click", () => {
    $(".main-content").scrollIntoView({ behavior: "smooth", block: "start" });
  });
});

businessInput.addEventListener("input", () => {
  const value = businessInput.value.trim();
  $("#current-business-name").textContent = value || "Enter a Business ID";
});
tariffForm.addEventListener("submit", saveTariff);
billForm.addEventListener("submit", analyzeBill);
businessInput.addEventListener("change", loadBusinessById);
businessInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    loadBusinessById();
  }
});
setTariffState(false);
syncApplianceMode();
loadHistory();
