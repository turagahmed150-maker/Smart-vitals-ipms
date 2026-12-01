// Smart Vitals dashboard (R5, R8, R10). Plain JavaScript, no libraries.
// Every request goes to /api/... on the dashboard server, which forwards it to the API with the login token.
"use strict";

const VITALS = [
  { key: "heart_rate", label: "Heart rate", unit: "bpm", digits: 0 },
  { key: "spo2", label: "SpO₂", unit: "%", digits: 1 },
  { key: "systolic_bp", label: "Systolic BP", unit: "mmHg", digits: 0 },
  { key: "diastolic_bp", label: "Diastolic BP", unit: "mmHg", digits: 0 },
  { key: "temperature", label: "Temperature", unit: "°C", digits: 1 },
  { key: "glucose", label: "Blood glucose", unit: "mg/dL", digits: 0 },
];
const LABEL = Object.fromEntries(VITALS.map(v => [v.key, v]));
const SHAPE = { Normal: "●", Warning: "▲", Critical: "◆", Incomplete: "○" };   // status is never colour alone
const REFRESH_MS = 5000;

const state = { me: null, patients: [], selected: null, alertCount: null, timer: null };
const $ = id => document.getElementById(id);

// ----- small helpers ---------------------------------------------------------------------
function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function fmt(value, digits) { return value === null || value === undefined ? "—" : Number(value).toFixed(digits); }
function time(iso) { return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }); }
function dateTime(iso) { return new Date(iso).toLocaleString([], { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }); }
function chip(status) {
  if (!status) return `<span class="chip muted">No readings</span>`;
  return `<span class="chip s-${esc(status)}"><span class="shape" aria-hidden="true">${SHAPE[status] || ""}</span>${esc(status)}</span>`;
}
function riskChip(p) { return `<span class="chip risk-${p.risk_level}">${esc(p.risk)} risk</span>`; }

async function api(path, options = {}) {
  const response = await fetch("/api/" + path, {
    ...options, credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  if (response.status === 401) { showLogin(); throw new Error("logged out"); }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail ? (typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail)) : response.statusText);
  return body;
}

// Plain-English reasons (the "explain each alert" feature fills in the model's reasons).
function reasonText(r) {
  const v = LABEL[r.vital];
  if (r.source === "threshold")
    return `Limit: ${v.label} ${fmt(r.value, v.digits)} ${v.unit} is ${r.side} ${fmt(r.limit, v.digits)}`;
  if (r.source === "model") return `Model: ${r.status}`;
  if (r.source === "explain")   // what-if: the model's score with this one vital back at the patient's usual value
    return `${v.label} ${fmt(r.value, v.digits)} ${v.unit} (usual ${fmt(r.usual, v.digits)}): score ${r.score.toFixed(2)} → ${r.score_without.toFixed(2)} if usual`;
  if (r.source === "explain_combined")
    return `No single vital explains it: a combination (score ${r.score.toFixed(2)})`;
  if (r.source === "incomplete")
    return `Only ${r.present} of ${r.expected} vital signs arrived, so the model was not used`;
  return JSON.stringify(r);
}

// ----- login -----------------------------------------------------------------------------
function showLogin() {
  clearInterval(state.timer);
  state.me = null; state.selected = null; state.alertCount = null;
  $("app").hidden = true; $("userbox").hidden = true; $("banner").hidden = true; $("login").hidden = false;
}

$("loginform").addEventListener("submit", async event => {
  event.preventDefault();
  $("loginerror").textContent = "";
  const response = await fetch("/login", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: $("username").value.trim(), password: $("password").value }),
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) { $("loginerror").textContent = body.detail || "Login failed"; return; }
  $("password").value = "";
  start();
});

$("logout").addEventListener("click", async () => { await fetch("/logout", { method: "POST" }); showLogin(); });

async function start() {
  try { state.me = await api("me"); } catch { return; }
  $("login").hidden = true; $("app").hidden = false; $("userbox").hidden = false;
  const clinician = state.me.role === "clinician";
  $("whoami").textContent = `${state.me.username} · ${clinician ? "Clinician" : "Patient"}`;
  $("inbox").hidden = !clinician;
  $("patients-title").textContent = clinician ? "My patients" : "My record";
  await refresh();
  if (!clinician && state.patients.length) select(state.patients[0].patient_id);
  clearInterval(state.timer);
  state.timer = setInterval(refresh, REFRESH_MS);
}

// ----- refresh loop ----------------------------------------------------------------------
async function refresh() {
  try {
    state.patients = await api("patients");
    renderPatients();
    if (state.me.role === "clinician") await renderInbox();
    if (state.selected) await renderDetail(state.selected, false);
    $("live").textContent = "● Live"; $("live").classList.remove("stale");
  } catch (error) {
    if (error.message !== "logged out") { $("live").textContent = "● Offline: " + error.message; $("live").classList.add("stale"); }
  }
}

function renderPatients() {
  $("patientlist").innerHTML = state.patients.map(p => `
    <li><button class="patient" type="button" data-id="${esc(p.patient_id)}" aria-current="${p.patient_id === state.selected}">
      <span class="row"><strong>${esc(p.patient_id)}</strong>${riskChip(p)}</span>
      <span class="row">${chip(p.last_status)}${p.open_alerts ? `<span class="badge" title="Open alerts">${p.open_alerts} alert${p.open_alerts > 1 ? "s" : ""}</span>` : ""}</span>
      <span class="when">${p.last_reading_at ? "Last reading " + time(p.last_reading_at) : "Waiting for first reading"}</span>
    </button></li>`).join("");
  document.querySelectorAll(".patient").forEach(b => b.addEventListener("click", () => select(b.dataset.id)));
}

function select(id) {
  state.selected = id;
  renderPatients();
  renderDetail(id, true);
}

async function renderInbox() {
  const alerts = await api("alerts");
  const open = alerts.filter(a => !a.acknowledged_at);
  $("inboxcount").innerHTML = open.length ? `<span class="badge">${open.length} open</span>` : "";
  if (state.alertCount !== null && open.length > state.alertCount) {
    const newest = open[0];
    $("banner").hidden = false;
    $("banner").textContent = `◆ New Critical alert: ${newest.patient_id} at ${time(newest.measured_at)}. ${sortedReasons(newest).slice(0, 3).map(reasonText).join(" · ")}`;
  }
  state.alertCount = open.length;
  // The inbox shows open alerts only; acknowledged ones stay in each patient's own alert history.
  $("alertlist").innerHTML = open.slice(0, 30).map(a => alertCard(a, true)).join("") || `<li class="muted">No open alerts.</li>`;
  bindAlertButtons($("alertlist"));
}

// Order reasons for a busy clinician: clinician-set limits first, then the model's top reasons.
function sortedReasons(a) {
  const rank = { threshold: 0, model: 1, explain: 2, explain_combined: 2, incomplete: 3 };
  return [...a.reasons].sort((x, y) => (rank[x.source] ?? 4) - (rank[y.source] ?? 4));
}

function alertCard(a, short = false) {
  const reasons = sortedReasons(a), shown = short ? reasons.slice(0, 3) : reasons;
  const more = reasons.length - shown.length;
  const vitals = VITALS.filter(v => a.vitals[v.key] !== null && a.vitals[v.key] !== undefined)
    .map(v => `${v.label} ${fmt(a.vitals[v.key], v.digits)}`).join(" · ");
  return `<li class="alert ${a.acknowledged_at ? "acked" : ""}">
    <div class="top"><button class="linkish" type="button" data-open="${esc(a.patient_id)}">${esc(a.patient_id)}</button>
      <span class="small muted">${dateTime(a.measured_at)}</span></div>
    ${a.late ? `<span class="flag">Arrived late (measured ${dateTime(a.measured_at)}, received ${time(a.created_at)})</span>` : ""}
    <div class="vitals">${esc(vitals)}</div>
    <ul class="reasons">${shown.map(r => `<li>${esc(reasonText(r))}</li>`).join("")}
      ${more > 0 ? `<li class="muted">+${more} more: open the patient</li>` : ""}</ul>
    ${a.acknowledged_at ? `<span class="small muted">Acknowledged by ${esc(a.acknowledged_by)} at ${time(a.acknowledged_at)}</span>`
      : state.me.role === "clinician" ? `<div><button class="btn small" type="button" data-ack="${a.alert_id}">Acknowledge</button></div>` : ""}
  </li>`;
}

function bindAlertButtons(root) {
  root.querySelectorAll("[data-ack]").forEach(b => b.addEventListener("click", async () => {
    b.disabled = true;
    await api(`alerts/${b.dataset.ack}/acknowledge`, { method: "POST" });
    $("banner").hidden = true;
    refresh();
  }));
  root.querySelectorAll("[data-open]").forEach(b => b.addEventListener("click", () => select(b.dataset.open)));
}

// ----- one patient -----------------------------------------------------------------------
async function renderDetail(id, fresh) {
  const [patient, readings, alerts, limits] = await Promise.all([
    api(`patients/${id}`), api(`patients/${id}/readings?limit=120`), api(`patients/${id}/alerts`), api(`patients/${id}/thresholds`),
  ]);
  if (state.selected !== id) return;
  // Only redraw when something changed, so a chart being hovered does not flicker every 5 seconds.
  const sig = JSON.stringify([id, readings.length && readings[readings.length - 1].reading_id, readings.length,
    alerts.map(a => a.acknowledged_at), limits]);
  if (!fresh && sig === state.sig) return;
  state.sig = sig;
  const vitals = VITALS.filter(v => v.key !== "glucose" || patient.diabetic);
  const limitOf = Object.fromEntries(limits.map(l => [l.vital, l]));
  const last = readings[readings.length - 1];
  const clinician = state.me.role === "clinician";
  const editing = document.activeElement && document.activeElement.closest && document.activeElement.closest("#thresholdform");
  const openDetails = [...document.querySelectorAll("#detail details[open]")].map(d => d.dataset.name);

  const tiles = vitals.map(v => {
    const value = last ? last[v.key] : null, l = limitOf[v.key];
    const over = value !== null && value !== undefined && l && ((l.low !== null && value < l.low) || (l.high !== null && value > l.high));
    return `<div class="tile ${over ? "over" : ""}"><div class="label">${v.label}${over ? " · past limit" : ""}</div>
      <div class="value">${fmt(value, v.digits)}<span class="unit">${v.unit}</span></div></div>`;
  }).join("");

  const html = `
    <div class="card">
      <div class="head"><div><h2>${esc(patient.patient_id)} · ${esc(patient.display_name)}</h2>
        <div class="facts">${riskChip(patient)}<span class="chip">${esc(patient.conditions)}</span>
          ${patient.diabetic ? `<span class="chip">Glucose monitored</span>` : ""}</div></div>
        <div class="small muted">Latest: ${last ? chip(last.status) + " at " + time(last.measured_at) : "no readings yet"}</div></div>
      <div class="tiles">${tiles}</div>
    </div>
    <div class="card">
      <div class="head"><h2>Vital-sign trends</h2>
        <div class="legend"><span><span class="sym">●</span>Normal</span><span><span class="sym">▲</span>Warning</span>
          <span><span class="sym">◆</span>Critical</span><span class="lim">- - - alert limit</span><span>gap = no reading</span></div></div>
      <div id="charts" class="charts"></div>
      <details data-name="table" ${openDetails.includes("table") ? "open" : ""}><summary>Show the readings as a table</summary>
        <div class="tablewrap">${readingsTable(readings.slice(-25).reverse(), vitals)}</div></details>
    </div>
    <div class="card"><h2>Alerts for this patient</h2>
      <p class="muted small">"Score → if usual": the model's score for its answer, and what it becomes when that one vital is put back to this patient's usual value. A big drop means that vital drove the alert.</p>
      <ol class="inboxlist" id="patientalerts">${alerts.map(a => alertCard(a)).join("") || `<li class="muted">No alerts.</li>`}</ol></div>
    <div class="card" id="thresholdcard">${thresholdForm(vitals, limitOf, clinician)}</div>`;

  if (editing && !fresh) {   // do not wipe a form the clinician is typing in
    $("charts").innerHTML = ""; drawCharts(vitals, readings, limitOf);
    return;
  }
  $("detail").innerHTML = html;
  drawCharts(vitals, readings, limitOf);
  bindAlertButtons($("patientalerts"));
  if (clinician) $("thresholdform").addEventListener("submit", saveThresholds);
}

function readingsTable(rows, vitals) {
  if (!rows.length) return `<p class="muted">No readings yet.</p>`;
  return `<table><thead><tr><th>Measured</th><th>Status</th>${vitals.map(v => `<th>${v.label} (${v.unit})</th>`).join("")}<th>Notes</th></tr></thead>
    <tbody>${rows.map(r => `<tr><td>${time(r.measured_at)}</td><td>${chip(r.status)}</td>
      ${vitals.map(v => `<td>${fmt(r[v.key], v.digits)}</td>`).join("")}
      <td>${esc([r.late ? "late" : "", ...r.edge_flags].filter(Boolean).join(", "))}</td></tr>`).join("")}</tbody></table>`;
}

function thresholdForm(vitals, limitOf, clinician) {
  const rows = vitals.map(v => {
    const l = limitOf[v.key] || {};
    const who = l.updated_by && l.updated_by !== "default" ? `changed by ${esc(l.updated_by)} ${l.updated_at ? dateTime(l.updated_at) : ""}` : "default";
    return `<div class="trow"><label for="lo-${v.key}">${v.label} (${v.unit})</label>
      <input id="lo-${v.key}" name="${v.key}.low" type="number" step="any" value="${l.low ?? ""}" data-orig="${l.low ?? ""}" placeholder="none" aria-label="${v.label} lower limit" ${clinician ? "" : "disabled"}>
      <input name="${v.key}.high" type="number" step="any" value="${l.high ?? ""}" data-orig="${l.high ?? ""}" placeholder="none" aria-label="${v.label} upper limit" ${clinician ? "" : "disabled"}>
      <span class="who">${who}</span></div>`;
  }).join("");
  return `<h2>Alert thresholds</h2>
    <p class="muted small">${clinician ? "A reading past one of these limits raises a Critical alert, even if the model says otherwise. Leave a box empty for no limit." : "Set by your clinician."}</p>
    <form id="thresholdform" class="thresholds">
      <div class="trow small muted"><span>Vital sign</span><span>Alert below</span><span>Alert above</span><span></span></div>
      ${rows}
      ${clinician ? `<div><button class="btn" type="submit">Save thresholds</button> <span id="thresholdmsg" class="small"></span></div>` : ""}
    </form>`;
}

async function saveThresholds(event) {
  event.preventDefault();
  // Send only the vitals whose limits were changed, so the audit log records real changes only.
  const inputs = [...event.target.querySelectorAll("input[name]")], body = {};
  const changed = new Set(inputs.filter(i => i.value !== i.dataset.orig).map(i => i.name.split(".")[0]));
  for (const i of inputs) {
    const [vital, side] = i.name.split(".");
    if (!changed.has(vital)) continue;
    body[vital] = body[vital] || {};
    body[vital][side] = i.value === "" ? null : Number(i.value);
  }
  const msg = $("thresholdmsg");
  if (!changed.size) { msg.textContent = "No changes to save"; msg.className = "small muted"; return; }
  try {
    await api(`patients/${state.selected}/thresholds`, { method: "PUT", body: JSON.stringify(body) });
    document.activeElement.blur();
    await renderDetail(state.selected, true);
    $("thresholdmsg").textContent = "✓ Saved"; $("thresholdmsg").className = "small ok";
  } catch (error) {
    msg.textContent = "Not saved: " + error.message; msg.className = "small error";
  }
}

// ----- trend charts (one small chart per vital sign, one y-axis each) ----------------------
const SVG = "http://www.w3.org/2000/svg";
function el(name, attrs = {}, parent) {
  const node = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (parent) parent.appendChild(node);
  return node;
}

function drawCharts(vitals, readings, limitOf) {
  const box = $("charts");
  for (const v of vitals) {
    const wrap = document.createElement("figure");
    wrap.className = "chart"; wrap.style.margin = "0";
    const l = limitOf[v.key] || {};
    const latest = [...readings].reverse().find(r => r[v.key] !== null);
    wrap.innerHTML = `<h3>${v.label} <span class="muted small">${v.unit}${latest ? " · latest " + fmt(latest[v.key], v.digits) : ""}</span></h3>`;
    wrap.appendChild(lineChart(v, readings, l));
    box.appendChild(wrap);
  }
}

function lineChart(v, readings, limit) {
  const W = 360, H = 150, M = { top: 10, right: 34, bottom: 20, left: 36 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${v.label} over time` });
  const pts = readings.map(r => ({ t: new Date(r.measured_at).getTime(), v: r[v.key], r }));
  const have = pts.filter(p => p.v !== null && p.v !== undefined);
  if (have.length < 1) { el("text", { x: W / 2, y: H / 2, "text-anchor": "middle", class: "nodata" }, svg).textContent = "Waiting for readings"; return svg; }

  const lims = [limit.low, limit.high].filter(x => x !== null && x !== undefined);
  let lo = Math.min(...have.map(p => p.v), ...lims), hi = Math.max(...have.map(p => p.v), ...lims);
  const pad = (hi - lo || 1) * 0.12; lo -= pad; hi += pad;
  let t0 = Math.min(...pts.map(p => p.t)), t1 = Math.max(...pts.map(p => p.t));
  if (t1 === t0) { t0 -= 60000; t1 += 60000; }
  const x = t => M.left + (t - t0) / (t1 - t0) * (W - M.left - M.right);
  const y = val => M.top + (hi - val) / (hi - lo) * (H - M.top - M.bottom);

  for (let i = 0; i <= 3; i++) {                       // recessive grid and y ticks
    const val = lo + (hi - lo) * i / 3, yy = y(val);
    el("line", { x1: M.left, x2: W - M.right, y1: yy, y2: yy, class: "grid" }, svg);
    el("text", { x: M.left - 4, y: yy + 3, "text-anchor": "end", class: "tick" }, svg).textContent = fmt(val, v.digits === 0 ? 0 : 1);
  }
  el("line", { x1: M.left, x2: W - M.right, y1: H - M.bottom, y2: H - M.bottom, class: "axis" }, svg);
  [t0, (t0 + t1) / 2, t1].forEach((t, i) => el("text", { x: x(t), y: H - 5, "text-anchor": ["start", "middle", "end"][i], class: "tick" }, svg)
    .textContent = new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }));

  for (const [val, name] of [[limit.low, "low"], [limit.high, "high"]]) {   // the clinician's alert limits
    if (val === null || val === undefined) continue;
    el("line", { x1: M.left, x2: W - M.right, y1: y(val), y2: y(val), class: "limit" }, svg);
    el("text", { x: W - M.right + 3, y: y(val) + 3, class: "limit-label" }, svg).textContent = fmt(val, v.digits);
  }

  // The line breaks where a reading is missing, and where no readings arrived for a while
  // (more than 5 times the usual spacing, and at least a minute), so a pause is never drawn as data.
  const steps = pts.slice(1).map((p, i) => p.t - pts[i].t).filter(s => s > 0).sort((a, b) => a - b);
  const usualStep = steps.length ? steps[Math.floor(steps.length / 2)] : 0;
  const pause = Math.max(60000, usualStep * 5);
  let d = "", pen = false, lastT = null;
  for (const p of pts) {
    if (p.v === null || p.v === undefined) { pen = false; continue; }
    if (lastT !== null && p.t - lastT > pause) pen = false;
    d += (pen ? "L" : "M") + x(p.t).toFixed(1) + "," + y(p.v).toFixed(1); pen = true; lastT = p.t;
  }
  el("path", { d, class: "line" }, svg);

  for (const p of have) {                              // Warning and Critical readings get their own shape
    const cx = x(p.t), cy = y(p.v), s = p.r.status;
    if (s === "Critical") el("path", { d: `M${cx},${cy - 6}L${cx + 6},${cy}L${cx},${cy + 6}L${cx - 6},${cy}Z`, class: "dot Critical" }, svg);
    else if (s === "Warning") el("path", { d: `M${cx},${cy - 6}L${cx + 5.5},${cy + 4}L${cx - 5.5},${cy + 4}Z`, class: "dot Warning" }, svg);
  }
  if (have.length === 1) el("circle", { cx: x(have[0].t), cy: y(have[0].v), r: 4, class: "dot" }, svg);

  const cross = el("line", { y1: M.top, y2: H - M.bottom, class: "cross", visibility: "hidden" }, svg);
  const ring = el("circle", { r: 5, class: "dot", visibility: "hidden" }, svg);
  const hit = el("rect", { x: M.left, y: 0, width: W - M.left - M.right, height: H, fill: "transparent" }, svg);
  const tip = $("tooltip");
  hit.addEventListener("mousemove", event => {
    const box = svg.getBoundingClientRect();
    const tx = t0 + ((event.clientX - box.left) * W / box.width - M.left) / (W - M.left - M.right) * (t1 - t0);
    const p = have.reduce((a, b) => Math.abs(b.t - tx) < Math.abs(a.t - tx) ? b : a);
    cross.setAttribute("x1", x(p.t)); cross.setAttribute("x2", x(p.t)); cross.setAttribute("visibility", "visible");
    ring.setAttribute("cx", x(p.t)); ring.setAttribute("cy", y(p.v)); ring.setAttribute("visibility", "visible");
    tip.innerHTML = `<strong>${fmt(p.v, v.digits)} ${v.unit}</strong> · ${chip(p.r.status)}<br><span class="muted">${dateTime(p.r.measured_at)}${p.r.late ? " · arrived late" : ""}</span>`;
    tip.hidden = false;
    tip.style.left = Math.min(event.clientX + 12, window.innerWidth - 220) + "px";
    tip.style.top = event.clientY + 12 + "px";
  });
  hit.addEventListener("mouseleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); ring.setAttribute("visibility", "hidden"); });
  return svg;
}

// Start: if a login cookie is still valid, go straight in; otherwise show the login form.
api("me").then(() => start()).catch(() => showLogin());
