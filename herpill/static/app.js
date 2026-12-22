// HerPill interface. It only draws screens and keeps her data in localStorage.
// Medical facts, risk levels, matching and AI calls live on the server, in Python.
"use strict";

const KEY = "herpill";
const DISCLAIMER = "Information only, not medical advice. Talk to your doctor or pharmacist.";
const EMPTY = { meds: [], wants: {}, checkins: [], consent: false };
const SECTIONS = [["forWomen", "For women specifically"], ["contraceptive", "Interactions with your contraceptive"],
  ["pregnancy", "Pregnancy"], ["breastfeeding", "Breastfeeding"]];
const QUESTIONS = [["sleep", "How did you sleep?", "moon", "Very poor", "Very good"],
  ["headaches", "How strong were your headaches?", "brain", "None", "Very strong"],
  ["mood", "How was your mood?", "smile", "Very low", "Very good"]];
const FLAG_ICON = { none: "circle-check", discuss: "message-circle", important: "triangle-alert", "no-data": "circle-help" };

let db = { drugs: [] };
let state = load();
let visit = 0;                      // a late answer must not draw over a newer screen
const screen = document.getElementById("screen");

// ---------- helpers ----------
function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY)) || {};
    const next = { ...structuredClone(EMPTY), ...saved };
    if (!Array.isArray(next.meds) || !Array.isArray(next.checkins)) return structuredClone(EMPTY);
    return next;
  } catch { return structuredClone(EMPTY); }
}
function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); }
  catch { toast("Your browser did not let us save this. It will be lost when you close the page."); }
}
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const icon = (name) => `<svg aria-hidden="true"><use href="/static/icons.svg#${name}"/></svg>`;
const drugById = (id) => db.drugs.find((d) => d.id === id);
const ids = () => state.meds.map((m) => m.id);
const has = (id) => ids().includes(id);
const isoDay = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
const plusDays = (iso, days) => { const d = new Date(iso + "T12:00"); d.setDate(d.getDate() + days); return d; };
const pretty = (date) => date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
const footnote = () => `<p class="footnote">${icon("info")}<span>${DISCLAIMER}</span></p>`;
const loading = (text) => `<div class="card loading" role="status">${icon("loader-circle")}${text}</div>`;
const source = (s) => s ? `<span class="source">${icon("link")}Source: ${s.url ? `<a href="${esc(s.url)}" rel="noopener" target="_blank">${esc(s.name)}</a>` : esc(s.name)}</span>`
  : `<span class="source missing">${icon("link")}Source to be added</span>`;
const badge = (level, label) => `<span class="badge ${level}">${icon(FLAG_ICON[level] || "info")}${esc(label)}</span>`;

function toast(text) {
  const box = document.getElementById("toast");
  box.textContent = text; box.classList.add("show");
  clearTimeout(toast.timer); toast.timer = setTimeout(() => box.classList.remove("show"), 3200);
}
async function api(path, body) {
  const options = body instanceof FormData ? { method: "POST", body }
    : body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  let response;
  try { response = await fetch(path, { ...options, signal: AbortSignal.timeout(75000) }); }
  catch { throw new Error("We could not reach HerPill. Check your connection and try again."); }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}
// Fill a part of the screen with a server answer; show loading, then the result or an error with a retry.
async function fill(selector, text, request, draw) {
  const mine = visit, box = screen.querySelector(selector);
  if (!box) return;
  box.innerHTML = loading(text);
  try {
    const data = await request();
    if (mine === visit) draw(box, data);
  } catch (error) {
    if (mine !== visit) return;
    box.innerHTML = `<div class="card"><p>${esc(error.message)}</p><button class="btn quiet">Try again</button></div>`;
    box.querySelector("button").onclick = () => fill(selector, text, request, draw);
  }
}
function addMed(id) {
  if (has(id)) return toast("This one is already on your list.");
  state.meds.push({ id, started: isoDay(new Date()) });
  save(); toast(`${drugById(id).name} added. We'll check in on day 3 and day 7.`);
  location.hash = "#/";
}
const flagCard = (f, extra = "") => `<div class="card flag ${f.level}"><div class="row">${badge(f.level, f.label)}${extra}</div>
  <h3>${esc(f.title)}</h3><p>${esc(f.text)}</p>${f.level === "no-data" ? "" : source(f.source)}</div>`;

// ---------- My Meds ----------
const ART = `<svg class="art" viewBox="0 0 220 200" role="img" aria-label="A medicine box with a heart and pills">
  <ellipse cx="110" cy="182" rx="82" ry="9" fill="#c4eeea"/><path d="M52 62 70 44h98l-18 18z" fill="#fff"/><path d="m150 62 18-18v112l-18 20z" fill="#f07"/>
  <rect x="52" y="62" width="98" height="114" rx="4" fill="#8ae0db"/><rect x="64" y="82" width="74" height="60" rx="8" fill="#fff"/>
  <path d="M101 130c-34-20-17-40-4-34 3 1 4 4 4 4s1-3 4-4c13-6 30 14-4 34z" fill="#f07"/><rect x="64" y="153" width="46" height="6" rx="3" fill="#fff"/>
  <g transform="rotate(-28 42 160)"><rect x="14" y="149" width="54" height="22" rx="11" fill="#fff"/><path d="M41 149h16a11 11 0 0 1 0 22H41z" fill="#d6005f"/></g>
  <circle cx="182" cy="170" r="14" fill="#fff"/><path d="m174 176 16-12" stroke="#8ae0db" stroke-width="4" stroke-linecap="round"/>
  <path d="M30 80v16m-8-8h16M190 24v14m-7-7h14" stroke="#5cc9c2" stroke-width="5" stroke-linecap="round"/></svg>`;

function medsScreen() {
  if (!state.meds.length) {
    screen.innerHTML = `<div class="empty"><div class="wordmark">HerPill</div>${ART}<h1>No medications yet</h1>
      <p class="lead">Add what you take to see what research says, and doesn't say, about it for women.</p>
      <a class="btn main" href="#/scan">${icon("scan-line")}Scan your first medication</a>
      <button class="btn" id="demo">${icon("sparkles")}Try demo profile</button></div>`;
    screen.querySelector("#demo").onclick = () => {
      const today = isoDay(new Date());
      state.meds = ["coc", "amoxicillin", "sertraline"].map((id) => ({ id, started: today }));
      save(); route();
    };
    return;
  }
  screen.innerHTML = `<div class="wordmark">HerPill</div><h1>My Meds</h1><p class="lead">Tap a medication to see what is known for women.</p>
    ${state.meds.map((m) => { const d = drugById(m.id); return `<div class="card row">
      <a class="link-card grow" href="#/drug/${d.id}"><span class="pill-icon">${icon("pill")}</span><span class="grow"><h3>${esc(d.name)}</h3>
      <span class="small">${esc(d.category)} · added ${pretty(plusDays(m.started, 0))}</span></span></a>
      <button class="icon-btn" data-remove="${d.id}" aria-label="Remove ${esc(d.name)} from the list">${icon("trash-2")}</button></div>`; }).join("")}
    <a class="btn main" href="#/combination">${icon("layers")}Check my combination</a>
    <a class="btn" href="#/summary">${icon("stethoscope")}Doctor summary</a>
    <a class="btn quiet" href="#/scan">${icon("plus")}Add another medication</a>${footnote()}`;
  screen.querySelectorAll("[data-remove]").forEach((b) => b.onclick = () => {
    const d = drugById(b.dataset.remove);
    if (!confirm(`Remove ${d.name} from this list? This only changes the list in the app.`)) return;
    state.meds = state.meds.filter((m) => m.id !== d.id);
    save(); route();
  });
}

// ---------- Scan ----------
function scanScreen() {
  screen.innerHTML = `<h1>Scan</h1><p class="lead">Photograph the name on a package or prescription.</p>
    <div id="photo"><div class="tiles"><label class="tile main">${icon("camera")}Take photo<input type="file" accept="image/*" capture="environment"></label>
      <label class="tile">${icon("upload")}Upload image<input type="file" accept="image/*"></label></div>
      <p class="small" style="margin-top:12px">${db.ai ? "The photo goes to our AI service to read the name. HerPill does not keep it." : "The photo is read on the HerPill server and is not kept."} Cover your name and address first.</p></div>
    <div id="found"></div>
    <h2>Choose from list</h2><label><span class="small">Search by name or ingredient</span><input class="field" id="search" type="search" autocomplete="off"></label>
    <div id="list" style="margin-top:12px"></div>${footnote()}`;
  screen.querySelectorAll("input[type=file]").forEach((input) => input.onchange = () => { if (input.files[0]) recognise(input.files[0]); input.value = ""; });
  const search = screen.querySelector("#search");
  search.oninput = () => { clearTimeout(search.timer); drawList(search.value); };
  drawList("");
}
function drawList(query) {
  const box = screen.querySelector("#list"), q = query.trim().toLowerCase();
  const found = db.drugs.filter((d) => [d.name, d.activeIngredient, d.category, ...d.aliases].some((t) => t.toLowerCase().includes(q)));
  const line = (d) => `<div class="card row"><span class="grow"><h3>${esc(d.name)}</h3><span class="small">${esc(d.category)}</span></span>
    ${has(d.id) ? `<span class="small">On your list</span>` : `<button class="text-btn" data-add="${d.id}" aria-label="Add ${esc(d.name)}">Add</button>`}</div>`;
  const wire = () => box.querySelectorAll("[data-add]").forEach((b) => b.onclick = () => addMed(b.dataset.add));
  if (found.length) { box.innerHTML = found.map(line).join(""); wire(); return; }
  const nothing = `<div class="card">This medication is not in our verified database yet.</div>`;
  box.innerHTML = nothing;
  const mine = visit;
  screen.querySelector("#search").timer = setTimeout(async () => {        // maybe it is a spelling mistake: ask the KNN model
    try {
      const match = await api("/api/match-name", { text: q });
      if (mine !== visit || !match.drugId || screen.querySelector("#search").value.trim().toLowerCase() !== q) return;
      box.innerHTML = `<p class="small">Did you mean this one? Compare it with your package.</p>${line(drugById(match.drugId))}`; wire();
    } catch { box.innerHTML = nothing; }
  }, 350);
}
function recognise(file) {
  const preview = URL.createObjectURL(file);
  const form = new FormData(); form.append("photo", file);
  screen.querySelector("#found").scrollIntoView({ block: "nearest" });
  fill("#found", "Reading the package…", () => api("/functions/v1/identify-medication", form), (box, data) => {
    const drug = drugById(data.match.drugId), image = `<img class="preview" alt="Your photo" src="${preview}">`;
    if (drug) {
      const sure = data.match.how === "exact" && data.confidence >= 0.7;
      box.innerHTML = `<div class="card">${image}<p class="small">${sure ? "We found" : "This looks like"}</p><h2 style="margin:0">${esc(drug.name)}</h2>
        <p class="small">Active ingredient: ${esc(drug.activeIngredient)}${data.mode === "ai" && data.productName ? `<br>Read from the photo: ${esc(data.productName)}` : ""}</p>
        <p>Does this match the name on your package?</p>
        <button class="btn main" id="yes">${icon("check")}Yes, add it</button><button class="btn quiet" id="no">No, choose from the list</button></div>`;
      box.querySelector("#yes").onclick = () => addMed(drug.id);
    } else {
      const text = data.mode === "unavailable" ? "Photo reading is not available right now." : data.readable
        ? "This medication is not in our verified database yet." : "We could not read a name in this photo. Try a closer, brighter one.";
      box.innerHTML = `<div class="card">${image}<h3>${text}</h3>${data.productName ? `<p class="small">Read from the photo: ${esc(data.productName)}</p>` : ""}
        <button class="btn" id="no">Choose from the list</button></div>`;
    }
    box.querySelector("#no").onclick = () => { box.innerHTML = ""; screen.querySelector("#search").focus(); };
  });
}

// ---------- Drug card ----------
function drugScreen(id) {
  const d = drugById(id);
  if (!d) { location.hash = "#/"; return; }
  const ci = d.contraceptiveInteraction;
  const facts = { forWomen: d.forWomen, contraceptive: ci.text ? [ci] : [], pregnancy: d.pregnancy ? [d.pregnancy] : [], breastfeeding: d.breastfeeding ? [d.breastfeeding] : [] };
  const labels = { none: "No significant interaction found", discuss: "Discuss with your doctor", important: "Important" };
  const section = ([key, title]) => {
    if (d.noDataFlags.includes(key)) {
      const asked = state.wants[`${id}:${key}`];
      return `<h2>${title}</h2><div class="card nodata"><h3>No data found</h3><p>${key === "forWomen" ? db.noStudies : db.noEntry}</p>
        <button class="btn quiet" data-want="${key}">${icon("megaphone")}<span>${asked ? `Thank you. Asked ${asked}×` : "I want this studied"}</span></button></div>`;
    }
    if (!facts[key].length) return "";
    return `<h2>${title}</h2><div class="card">${key === "contraceptive" && labels[ci.level] ? `<p>${badge(ci.level, labels[ci.level])}</p>` : ""}
      ${facts[key].map((s) => `<p data-text="${key}">${esc(s.text)}</p>${ci.level === "self" && key === "contraceptive" ? "" : source(s.source)}`).join("")}</div>`;
  };
  screen.innerHTML = `<a class="back" href="#/">${icon("chevron-left")}My Meds</a><h1>${esc(d.name)}</h1>
    <p class="lead">${esc(d.category)} · active ingredient: ${esc(d.activeIngredient)}</p>
    ${db.ai ? `<div id="explain"><button class="btn">${icon("sparkles")}Explain in simple words</button></div>` : ""}
    ${SECTIONS.map(section).join("")}${has(id) ? "" : `<button class="btn main" id="add">${icon("plus")}Add to my meds</button>`}${footnote()}`;
  screen.querySelector("#add")?.addEventListener("click", () => addMed(id));
  screen.querySelectorAll("[data-want]").forEach((b) => b.onclick = () => {
    const key = `${id}:${b.dataset.want}`;
    state.wants[key] = (state.wants[key] || 0) + 1; save();
    b.querySelector("span").textContent = `Thank you. Asked ${state.wants[key]}×`;
    toast("Thank you. Your request is counted on this device.");
  });
  const explain = screen.querySelector("#explain button");
  if (explain) explain.onclick = () => fill("#explain", "Finding simpler words…", () => api("/functions/v1/explain-card", { id }), (box, data) => {
    if (data.mode !== "ai") { box.innerHTML = `<div class="card small">Simple words are not available right now. The facts below come straight from our database.</div>`; return; }
    screen.querySelectorAll("[data-text]").forEach((p) => p.textContent = data.sections[p.dataset.text]);
    box.innerHTML = `<div class="card row small"><span class="grow">Reworded by AI, using only the facts in our database.</span><button class="text-btn">Show original</button></div>`;
    box.querySelector("button").onclick = () => drugScreen(id);
  });
}

// ---------- My combination ----------
function combinationScreen() {
  const spare = db.drugs.filter((d) => !has(d.id));
  screen.innerHTML = `<a class="back" href="#/">${icon("chevron-left")}My Meds</a><h1>My combination</h1><p class="lead">${ids().map((i) => esc(drugById(i).name)).join(", ") || "Your list is empty."}</p>
    ${spare.length ? `<div class="card"><label><h3>What if I add…</h3><p class="small">Nothing is saved to your list.</p>
      <select class="field" id="whatif"><option value="">Only my current list</option>${spare.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}</select></label></div>` : ""}
    <div id="flags"></div>${footnote()}`;
  const check = (extra) => fill("#flags", "Checking every pair…", () => api("/api/check", { ids: extra ? [...ids(), extra] : ids() }), (box, data) => {
    if (!data.flags.length) { box.innerHTML = `<div class="card">Add at least two medications to check how they go together.</div>`; return; }
    box.innerHTML = `<h2>${extra ? `If you added ${esc(drugById(extra).name)}` : "What we found"}</h2>` +
      data.flags.map((f) => flagCard(f, extra && f.drugs.includes(extra) ? `<span class="new">What if</span>` : "")).join("");
  });
  const select = screen.querySelector("#whatif");
  if (select) select.onchange = () => check(select.value);
  check("");
}

// ---------- Doctor summary ----------
function summaryScreen() {
  if (!state.meds.length) { location.hash = "#/"; return; }
  const notes = state.checkins.filter((c) => c.note);
  screen.innerHTML = `<a class="back no-print" href="#/">${icon("chevron-left")}My Meds</a><h1>Doctor summary</h1>
    <p class="lead">Prepared with HerPill on ${pretty(new Date())}. This is not a diagnosis or treatment advice.</p>
    <button class="btn main no-print" id="print">${icon("printer")}Print / Save as PDF</button>
    <h2>My medications</h2><div class="card"><ul id="meds">${state.meds.map((m) => { const d = drugById(m.id); return `<li><b>${esc(d.name)}</b> (${esc(d.activeIngredient)}), added to the app ${pretty(plusDays(m.started, 0))}</li>`; }).join("")}</ul></div>
    <h2>What the app flagged</h2><div id="flags"></div><h2>Questions for my doctor</h2><div id="questions"></div>
    ${state.checkins.length ? `<h2>How I felt</h2><div id="pattern"></div>${notes.length ? `<div class="card"><h3>My own notes</h3><ul>${notes.map((c) => `<li>Day ${c.day}: ${esc(c.note)}</li>`).join("")}</ul></div>` : ""}` : ""}${footnote()}`;
  screen.querySelector("#print").onclick = () => window.print();
  fill("#flags", "Checking…", () => api("/api/check", { ids: ids() }), (box, data) => {
    // All pairs without data share one card, so that the summary fits on one page.
    const known = data.flags.filter((f) => f.level !== "no-data"), unknown = data.flags.filter((f) => f.level === "no-data");
    box.innerHTML = known.map((f) => flagCard(f)).join("") +
      (unknown.length ? `<div class="card flag no-data pairs">${badge("no-data", "No data")}<h3>Pairs we cannot check</h3><p>${unknown.map((f) => esc(f.title)).join("; ")}. They are not in our verified database, so we cannot say whether they interact.</p></div>` : "") +
      (data.gaps.length ? `<div class="card flag no-data">${badge("no-data", "No data")}<h3>${data.gaps.map((g) => esc(g.name)).join(", ")}</h3><p>${db.noStudies}</p></div>` : "") ||
      `<div class="card">Nothing was flagged for this list.</div>`;
  });
  fill("#questions", "Preparing questions…", () => api("/functions/v1/doctor-questions", { ids: ids() }), (box, data) => {
    box.innerHTML = `<div class="card">${data.questions.length ? `<ol>${data.questions.map((q) => `<li>${esc(q)}</li>`).join("")}</ol>` : "There are no flagged items to ask about."}</div>`;
  });
  if (state.checkins.length) drawPattern();
}
const drawPattern = () => fill("#pattern", "Looking at your answers…", () => api("/functions/v1/pattern-summary", {
  checkins: state.checkins.map(({ note, ...rest }) => rest), meds: state.meds }), (box, data) => {
  box.innerHTML = `<div class="card"><p>${esc(data.summary)}</p><p class="small">This describes your answers only. It does not show what caused them.</p></div>`;
});

// ---------- Signal ----------
// Medications added on the same day share one check-in.
function schedule() {
  const list = [];
  for (const started of [...new Set(state.meds.map((m) => m.started))].sort())
    for (const day of db.checkinDays) {
      const due = plusDays(started, day);
      list.push({ started, day, due, done: state.checkins.some((c) => c.started === started && c.day === day),
        ready: isoDay(due) <= isoDay(new Date()), names: state.meds.filter((m) => m.started === started).map((m) => drugById(m.id).name).join(", ") });
    }
  return list;
}
function signalScreen() {
  const plan = schedule();
  const next = (day) => plan.find((c) => c.day === day && !c.done);
  screen.innerHTML = `<h1>Signal</h1><p class="lead">Notice how you feel after starting a medication.</p>
    ${plan.length ? `<h2>Check-ins</h2>${plan.map((c) => `<div class="card row"><span class="pill-icon">${icon(c.done ? "check" : "calendar-days")}</span><span class="grow"><h3>Day ${c.day}</h3><span class="small">${esc(c.names)}<br>${c.done ? "Done" : c.ready ? "Ready now" : pretty(c.due)}</span></span>
      ${c.done || c.ready ? `<a href="#/checkin/${c.started}/${c.day}">${c.done ? "Edit" : "Start"}</a>` : ""}</div>`).join("")}
      ${db.checkinDays.map((day) => next(day) && !next(day).ready ? `<a class="btn quiet" href="#/checkin/${next(day).started}/${day}">${icon("sparkles")}Simulate day ${day}</a>` : "").join("")}`
      : `<div class="card">Add a medication first. We'll ask how you feel on day 3 and day 7. <a href="#/scan">Add one</a></div>`}
    ${state.checkins.length ? `<h2>Your personal pattern</h2><div id="pattern"></div>` : ""}
    <h2>Community</h2><div id="community"></div>
    <a class="card link-card" href="#/privacy">${icon("lock")}<h3 class="grow">How we protect your data</h3>${icon("chevron-right")}</a>`;
  if (state.checkins.length) drawPattern();
  fill("#community", "Loading…", () => api("/api/community", { ids: ids() }), (box, data) => {
    box.innerHTML = `<div class="card"><div class="row" style="align-items:flex-start"><h3 class="grow">Women with a similar combination</h3><span class="badge demo">DEMO DATA</span></div>
      ${data.title ? `<p class="small">${esc(data.title)}</p>` : ""}<p style="color:#8a5200;font-weight:600">Hypothesis for researchers, not a conclusion</p>
      ${data.shown ? data.rows.map((r) => `<div class="row"><span class="grow">${esc(r.label)}</span><b>${r.percent}%</b></div><div class="bar"><i style="width:${r.percent}%"></i></div>`).join("") + `<p class="small">Based on ${data.reports} invented reports. These numbers do not show that any medication causes anything.</p>`
        : `<p>There are not enough similar reports to show yet.</p>`}
      <p class="small">Results are shown only when ${data.minReports}+ similar reports exist, so that no one can be singled out.</p>
      <label class="switch">Share my anonymized answers<input type="checkbox" role="switch" id="consent" ${state.consent ? "checked" : ""}></label>
      <p class="small">Off by default. In this demo version nothing is sent: we only remember your choice.</p></div>`;
    box.querySelector("#consent").onchange = (e) => { state.consent = e.target.checked; save(); };
  });
}
function checkinScreen(started, dayText) {
  const day = Number(dayText), item = schedule().find((c) => c.started === started && c.day === day);
  if (!item) { location.hash = "#/signal"; return; }
  const old = state.checkins.find((c) => c.started === started && c.day === day) || {};
  screen.innerHTML = `<a class="back" href="#/signal">${icon("chevron-left")}Signal</a><h1>Day ${day} check-in</h1><p class="lead">${item.ready ? "" : "Simulated for the demo. "}${esc(item.names)}</p><form>
    ${QUESTIONS.map(([key, title, ic, low, high]) => `<fieldset class="card"><legend>${icon(ic)}${title}</legend><div class="scale">${[0, 1, 2, 3, 4].map((n) => `<label><input type="radio" name="${key}" value="${n}" required ${old[key] === n ? "checked" : ""}>${n}</label>`).join("")}</div><div class="ends"><span>${low}</span><span>${high}</span></div></fieldset>`).join("")}
    <fieldset class="card"><legend>${icon("calendar-days")}Any changes in your cycle?</legend><div class="scale">${[["yes", "Yes", true], ["no", "No", false]].map(([v, t, b]) => `<label><input type="radio" name="cycle" value="${v}" required ${old.cycle === b ? "checked" : ""}>${t}</label>`).join("")}</div></fieldset>
    <label class="card" style="display:block"><h3>Anything else? (optional)</h3><p class="small">Stays on this device and appears in your doctor summary.</p><textarea class="field" name="note" rows="3" maxlength="300">${esc(old.note)}</textarea></label>
    <button class="btn main">Save check-in</button></form><p class="footnote">${icon("info")}<span>If you feel seriously unwell, contact a doctor or emergency services now. HerPill does not monitor your answers.</span></p>`;
  screen.querySelector("form").onsubmit = (event) => {
    event.preventDefault();
    const f = new FormData(event.target);
    state.checkins = state.checkins.filter((c) => !(c.started === started && c.day === day));
    state.checkins.push({ started, day, sleep: +f.get("sleep"), headaches: +f.get("headaches"), mood: +f.get("mood"), cycle: f.get("cycle") === "yes", note: f.get("note").trim() });
    save(); toast("Saved on this device."); location.hash = "#/signal";
  };
}

// ---------- Alerts and privacy ----------
function alertsScreen() {
  const rule = drugById("zolpidem").forWomen[0];
  screen.innerHTML = `<h1>Alerts</h1><p class="lead">Safety news that matters for women.</p><div class="card flag discuss"><span class="badge demo">Sample alert</span>
    <h3>Zolpidem: lower starting doses for women</h3><p>${esc(rule.text)}</p>${source(rule.source)}
    <p class="small" style="margin-top:12px">If you take it, talk to your doctor before you change anything.</p><a class="btn" href="#/drug/zolpidem">Open the zolpidem card</a></div>${footnote()}`;
}
function privacyScreen() {
  const item = (ic, title, text) => `<div class="card"><div class="row">${icon(ic)}<h3>${title}</h3></div><p style="margin-top:8px">${text}</p></div>`;
  screen.innerHTML = `<a class="back" href="#/signal">${icon("chevron-left")}Signal</a><h1>Your privacy</h1><p class="lead">Contraception, pregnancy and your cycle are sensitive. Here is what happens to this data.</p>
    ${item("lock", "It stays on your device", "Your medications, answers and notes are saved in this browser. There is no account. Anyone who can open this browser can see them.")}
    ${item("sparkles", "What leaves your device", `To check a list, the app sends medication names and scale answers to the HerPill server. The server does not save them. ${db.ai ? "An AI service receives package photos, medication names and scale answers, without your name." : "The AI service is not connected in this version."} Your free-text notes are never sent.`)}
    ${item("shield-check", "Sharing is your choice", "Sharing anonymized answers is off until you turn it on, and you can turn it off at any time. This demo version does not send them anywhere.")}
    ${item("users", "Anonymization", "Community results would never include names or exact dates, and a group appears only when it has 30 or more similar reports.")}
    ${item("heart", "We do not sell individual data", "Not to advertisers, insurers, employers or anyone else.")}
    <button class="btn quiet" id="wipe">${icon("trash-2")}Delete all my data from this device</button>`;
  screen.querySelector("#wipe").onclick = () => {
    if (!confirm("Delete your list, answers and notes from this device? This cannot be undone.")) return;
    try { localStorage.removeItem(KEY); } catch { /* storage is closed, nothing is saved there */ }
    state = structuredClone(EMPTY); toast("Everything is deleted."); location.hash = "#/";
  };
}

// ---------- navigation ----------
const ROUTES = { "": [medsScreen, "meds"], scan: [scanScreen, "scan"], signal: [signalScreen, "signal"], alerts: [alertsScreen, "alerts"], drug: [drugScreen, "meds"],
  combination: [combinationScreen, "meds"], summary: [summaryScreen, "meds"], privacy: [privacyScreen, "signal"], checkin: [checkinScreen, "signal"] };
function route() {
  visit++;
  const [name, ...params] = location.hash.replace(/^#\/?/, "").split("/");
  const [draw, tab] = ROUTES[name] || ROUTES[""];
  draw(...params);
  document.querySelectorAll("#tabs a").forEach((a) => a.dataset.tab === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  document.title = `${screen.querySelector("h1")?.textContent || "My Meds"} · HerPill`;
  scrollTo(0, 0);
}
async function start() {
  screen.innerHTML = loading("Opening HerPill…");
  try { db = await api("/api/drugs"); }
  catch (error) {
    screen.innerHTML = `<div class="card"><p>${esc(error.message)}</p><button class="btn">Try again</button></div>`;
    screen.querySelector("button").onclick = start; return;
  }
  state.meds = state.meds.filter((m) => m && drugById(m.id));
  addEventListener("hashchange", () => { route(); screen.focus({ preventScroll: true }); });
  route();
}
start();
