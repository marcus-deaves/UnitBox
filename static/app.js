/* UnitBox web front end: data-driven forms over the same tool
   definitions the desktop app renders from, live runs against
   /api/run, and the engine's chart specs drawn as inline SVG
   (the desktop draws them with matplotlib; the data is the same). */
"use strict";

const $ = (sel) => document.querySelector(sel);
const PAL = { TEXT: "#f5f5f7", SECONDARY: "#bdbdc5", FAINT: "#9898a1",
              GRID: "#3d3d45", PANEL: "#26262b" };
/* Spare line colours when several chart series resolve to the same
   colour — the plot must keep them tellable apart. */
const SERIES_SPARE = ["#ffd60a", "#30d158", "#ff6482", "#bf5af2",
                      "#64d2ff"];

let META = null;
let current = null;       // {mode, item, spec}
let runTimer = null;
let runSeq = 0;
/* Save is the single gate for all persistence: runNow sends save
   (and with it, history logging) only for the one run the Save
   button triggers. Every other run is ephemeral — the tool reopens
   on its defaults and leaves no bench entry. */
let saveNextRun = false;
let view = "home";        // home | tool | history | settings
let homeScroll = 0;

async function api(path, body) {
  const opts = body === undefined ? {} :
    { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body) };
  const response = await fetch(path, opts);
  if (!response.ok) throw new Error(`HTTP ${response.status} on ${path}`);
  return response.json();
}

/* Copy that works on the plain-HTTP LAN/Tailscale addresses too:
   navigator.clipboard only exists in secure contexts, so fall back
   to a temporary textarea + execCommand. Resolves true only when
   the copy actually happened — callers flash feedback on success
   alone, never on a silent no-op. */
async function copyText(text) {
  if (navigator.clipboard?.writeText) {
    try { await navigator.clipboard.writeText(text); return true; }
    catch { /* fall through to the legacy path */ }
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  } catch { return false; }
}

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;",
       "'": "&#39;" }[c]));
}

const trunc = (s, n) => s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s;

/* Per-tool instrument type, generated from the API (chart type of a
   representative run; converters by kind). Drives the home-page
   glyph badges and the signal-type filter. */
const TOOL_GLYPHS = {
  "Body:BMI": "◷",
  "Body:BMR & TDEE": "▥",
  "Body:Body Fat": "📈",
  "Body:Ideal Weight": "◷",
  "Body:Macros": "▥",
  "Body:Protein": "ƒx",
  "Body:Sleep Cycles": "ƒx",
  "Body:Water Intake": "ƒx",
  "Body:Weight-Loss Trajectory": "∿",
  "Date:Add or Subtract Days": "ƒx",
  "Date:Age Calculator": "ƒx",
  "Date:Days Between": "ƒx",
  "Date:Time Zones": "ƒx",
  "Dev:Base Converter": "ƒx",
  "Dev:Base64 / URL Codec": "ƒx",
  "Dev:Bitwise": "ƒx",
  "Dev:CIDR / Subnet": "ƒx",
  "Dev:Character Info": "ƒx",
  "Dev:Colour Converter": "◫",
  "Dev:Cron Explainer": "ƒx",
  "Dev:Hash": "ƒx",
  "Dev:Transfer Time": "ƒx",
  "Dev:Unix Timestamp": "ƒx",
  "Engineering:Angle": "⇄",
  "Engineering:Area": "⇄",
  "Engineering:Data Storage": "⇄",
  "Engineering:Data Transfer Rate": "⇄",
  "Engineering:Density": "⇄",
  "Engineering:Energy": "⇄",
  "Engineering:Feet & inches, stone & pounds": "⇄",
  "Engineering:Flow Rate": "⇄",
  "Engineering:Force": "⇄",
  "Engineering:Frequency": "⇄",
  "Engineering:Length": "⇄",
  "Engineering:Mass": "⇄",
  "Engineering:Power": "⇄",
  "Engineering:Pressure": "⇄",
  "Engineering:Speed": "⇄",
  "Engineering:Temperature": "⇄",
  "Engineering:Time": "⇄",
  "Engineering:Torque": "⇄",
  "Engineering:Volume": "⇄",
  "Kitchen:Air Fryer Converter": "ƒx",
  "Kitchen:Baker's Percentages": "ƒx",
  "Kitchen:Grams to Cups": "ƒx",
  "Kitchen:Meal-Prep Splitter": "▥",
  "Kitchen:Oven Temperature": "ƒx",
  "Kitchen:Recipe Scaler": "ƒx",
  "Kitchen:Rice & Pasta": "ƒx",
  "Kitchen:Roast Timer": "ƒx",
  "Maths:Combinations": "ƒx",
  "Maths:Fraction": "ƒx",
  "Maths:GCD & LCM": "ƒx",
  "Maths:Linear Regression": "ƒx",
  "Maths:Percentage": "ƒx",
  "Maths:Pythagoras": "ƒx",
  "Maths:Quadratic Solver": "∿",
  "Maths:Ratio": "ƒx",
  "Maths:Section Properties": "ƒx",
  "Maths:Statistics": "📈",
  "Money:Bill Settler": "ƒx",
  "Money:Break-Even": "ƒx",
  "Money:Club Treasurer Splitter": "ƒx",
  "Money:Compound Interest": "∿",
  "Money:Credit Card Payoff": "∿",
  "Money:Currency Converter": "⇄",
  "Money:Discount & VAT": "ƒx",
  "Money:Emergency Fund": "ƒx",
  "Money:Graduate Offer Comparator": "▥",
  "Money:Inflation": "∿",
  "Money:Journey Cost": "ƒx",
  "Money:Loan Payment": "∿",
  "Money:Mortgage": "📈",
  "Money:Net Worth": "ƒx",
  "Money:Pay Rise": "▥",
  "Money:ROI & CAGR": "∿",
  "Money:Rule of 72": "ƒx",
  "Money:Salary Converter": "ƒx",
  "Money:Savings Goal": "∿",
  "Money:Stamp Duty": "ƒx",
  "Money:Student Loan Projector": "∿",
  "Money:Tip & Split": "ƒx",
  "Money:UK Take-Home Pay": "▤",
  "Money:Unit Price": "ƒx",
  "Sport:Calories Burned": "▥",
  "Sport:Elo Rating": "ƒx",
  "Sport:Fantasy Points": "ƒx",
  "Sport:Heart Rate Zones": "▥",
  "Sport:Kicking & Punting": "∿",
  "Body:One-Rep Max": "📈",
  "Sport:Pace": "▥",
  "Sport:Passer Rating": "ƒx",
  "Sport:Plate Loader": "ƒx",
  "Sport:Race Predictor": "ƒx",
  "Sport:Race Splits": "ƒx",
  "Sport:VO2 Max": "ƒx",
  "Workshop:555 Timer": "ƒx",
  "Workshop:Battery Runtime": "ƒx",
  "Workshop:Beam Bending": "∿",
  "Workshop:Bolt Torque & Preload": "ƒx",
  "Workshop:Brayton Cycle": "∿",
  "Workshop:Capacitor Code": "ƒx",
  "Workshop:Compressible Flow": "∿",
  "Workshop:Concrete Calculator": "ƒx",
  "Workshop:E-Steps Calibration": "ƒx",
  "Workshop:Electricity Cost": "ƒx",
  "Workshop:Filament & Spool": "ƒx",
  "Workshop:Flue Gas & FGR": "▤",
  "Workshop:Fuel Economy": "ƒx",
  "Workshop:Gear Ratio": "ƒx",
  "Workshop:Heat Exchanger (LMTD & NTU)": "∿",
  "Workshop:Input Shaper & PA": "ƒx",
  "Workshop:LED Resistor": "ƒx",
  "Workshop:Ohm's Law": "ƒx",
  "Workshop:Paint Calculator": "ƒx",
  "Workshop:Print Job Cost": "ƒx",
  "Workshop:RC Filter Cutoff": "ƒx",
  "Workshop:Resistor Code": "⌁",
  "Workshop:Resistors in Series / Parallel": "ƒx",
  "Workshop:Stress & Safety Factor": "◷",
  "Workshop:Thread & Tap Drill": "ƒx",
  "Workshop:Tile & Flooring Estimator": "ƒx",
  "Workshop:Voltage Divider": "ƒx",
  "Workshop:Volumetric Flow": "◷",
  "Workshop:Wire Gauge (AWG)": "ƒx",
};
const glyphKind = (g) => g === "⇄" ? "deck" : g === "ƒx" ? "calc" : "chart";

/* A tool's signal kind, derived from the server's own data — the
   hand-maintained glyph map drifted (four charted tools were marked
   calc, and One-Rep Max sat under the wrong mode). Decks are the
   engineering/currency converters; calculators with a chart
   function are charts; the rest are plain calculators. The glyph
   map now only distinguishes gauge tools (◷) from plotted ones. */
function toolKindOf(mode, item) {
  if (META.kinds[mode][item] !== "calculator") return "deck";
  return META.charts[mode].includes(item) ? "chart" : "calc";
}

function toolGlyph(mode, item) {
  const kind = toolKindOf(mode, item);
  if (kind === "deck") return "⇄";
  if (kind === "calc") return "ƒx";
  return TOOL_GLYPHS[`${mode}:${item}`] === "◷" ? "◷" : "📈";
}

const KIND_ICON = { deck: "arrow-left-right", calc: "calculator",
                    chart: "chart-line" };

/* Lucide replaces <i data-lucide> placeholders with SVG in place;
   dynamic renders call this afterwards so their icons appear. */
function refreshIcons() {
  if (window.lucide) lucide.createIcons();
}

/* Search aliases: unit/problem words people actually type, mapped
   to the tools they mean. Terms match exactly, or by prefix once
   the needle is 3+ characters. */
const ALIASES = [
  [["ohm", "ohms"], /ohm|resistor|voltage divider/i],
  [["psi", "mmhg", "tyre", "tire"], /^Pressure$/],
  [["pace"], /^Pace$|Race Splits|Race Predictor/],
  [["bmi"], /^BMI$/],
  [["hex", "rgb", "hsl"], /Colour Converter/],
  [["apr"], /Loan Payment|Mortgage|Compound Interest|Credit Card Payoff/],
  [["subnet", "cidr"], /CIDR \/ Subnet/],
  [["binary"], /Bitwise|Base Converter/],
  [["stone"], /stone & pounds/],
  [["kwh"], /^Energy$|Electricity Cost/],
  [["cups"], /Grams to Cups/],
  [["awg"], /Wire Gauge/],
];

let homeCat = null;        // active home category ("Pinned" or a mode)
let signalFilter = "all";  // all | deck | chart | calc
let lastByTool = {};       // "Mode:Item" -> latest history entry
let benchTiles = [];       // memory-strip tiles, in display order


/* ------------------------------------------------------------ views */
function show(which) {
  if (document.startViewTransition &&
      !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.startViewTransition(() => showNow(which));
    return;
  }
  showNow(which);
}

function showNow(which) {
  view = which;
  document.body.dataset.view = which;
  if (which !== "tool") {
    document.documentElement.style.setProperty("--accent", "#0a84ff");
    disposeEc();  // no live chart (or resize listener work) off-view
  }
  $("#home-view").hidden = which !== "home";
  $("#tool-view").hidden = which !== "tool";
  $("#history-view").hidden = which !== "history";
  $("#settings-view").hidden = which !== "settings";
  $("#back-btn").hidden = which === "home";
  $("#history-btn").hidden = which === "history";
  $("#settings-btn").hidden = which === "settings";
  $("#search-row").hidden = which !== "home";
  $("#mode-nav").hidden = which !== "home";
  $("#app-title").textContent =
    { history: "History", settings: "Settings" }[which] || "UnitBox";
  if (which === "home") {
    refreshBench();
    requestAnimationFrame(() => window.scrollTo(0, homeScroll));
  } else {
    window.scrollTo(0, 0);
  }
}

function buildChips() {
  const nav = $("#mode-nav");
  let html = "";
  if (META.pins.length)
    html += `<button class="chip" data-cat="Pinned">
      <span class="cdot" style="background:var(--accent)"></span>★ Pinned</button>`;
  for (const mode of META.modes)
    html += `<button class="chip" data-cat="${esc(mode)}">
      <span class="cdot" style="background:${META.accents[mode]}"></span>${esc(mode)}</button>`;
  nav.innerHTML = html;
  nav.querySelectorAll(".chip").forEach((chip) =>
    chip.addEventListener("click", () => setHomeCat(chip.dataset.cat)));
  markActiveChip();
}

function markActiveChip() {
  document.querySelectorAll("#mode-nav .chip").forEach((chip) => {
    const on = signalFilter === "all" && chip.dataset.cat === homeCat;
    chip.classList.toggle("on", on);
    chip.setAttribute("aria-pressed", String(on));
  });
}

/* Category chips switch the rack instead of scroll-jumping: one
   category on screen at a time, no 125-tool scroll. Picking a
   category also clears any signal-type filter. */
function setHomeCat(cat) {
  homeCat = cat;
  signalFilter = "all";
  document.querySelectorAll(".sig-btn").forEach((btn) => {
    btn.classList.toggle("on", btn.dataset.sig === "all");
    btn.setAttribute("aria-pressed", String(btn.dataset.sig === "all"));
  });
  markActiveChip();
  renderHome($("#search").value || "");
  window.scrollTo(0, 0);
}

/* ------------------------------------------------------------ home */
function toolRow(mode, item) {
  const pinned = META.pins.includes(`${mode}:${item}`);
  const last = lastByTool[`${mode}:${item}`];
  return `<button class="tool-row" data-mode="${esc(mode)}" data-item="${esc(item)}">
    <span class="dot" style="background:${META.accents[mode]}"></span>
    <span class="name">${esc(item)}${last
      ? `<span class="last-val">${esc(trunc(last.summary || "", 44))}</span>` : ""}</span>
    ${pinned ? '<span class="pin-star">★</span>' : ""}
    <span class="glyph"><i data-lucide="${KIND_ICON[toolKindOf(mode, item)]}"></i></span>
    <span class="chev">›</span></button>`;
}

function toolMatches(mode, item, needle) {
  if (item.toLowerCase().includes(needle) ||
      mode.toLowerCase().includes(needle)) return true;
  return ALIASES.some(([terms, re]) => re.test(item) &&
    terms.some((t) => t === needle ||
                      (needle.length >= 3 && t.startsWith(needle))));
}

function modeBlock(mode, items, needle) {
  let html = `<div class="mode-block" id="mode-${esc(mode)}"><div class="mode-head">
    <h2 style="color:${META.accents[mode]}">${esc(mode)}</h2>
    <span class="mode-sub">${esc(META.footer_subs[mode] || META.footers[mode] || "")}</span>
    </div><div class="tool-lists-grid${needle || META.groups[mode].length === 1 ? " is-single" : ""}">`;
  if (needle) {
    html += `<div><div class="tool-list">${items.map((i) => toolRow(mode, i)).join("")}</div></div>`;
  } else {
    const inMode = new Set(items);
    for (const group of META.groups[mode]) {
      const g = group.items.filter((i) => inMode.has(i));
      if (!g.length) continue;
      html += "<div>";
      if (group.heading) html += `<div class="group-head">${esc(group.heading)}</div>`;
      html += `<div class="tool-list">${g.map((i) => toolRow(mode, i)).join("")}</div></div>`;
    }
  }
  return html + "</div></div>";
}

function renderHome(filter = "") {
  /* Unpinning the last pin while the Pinned category is selected
     would otherwise land on a blank Home — fall back to the first
     category. */
  if (homeCat === "Pinned" && META && !META.pins.length) {
    homeCat = META.modes[0];
    markActiveChip();
  }
  const needle = filter.trim().toLowerCase();
  const modesEl = $("#modes");
  const meta = $("#search-meta");
  /* While searching, the bench strip and Pinned section stay hidden —
     a tool appears once, in the results, not twice. */
  $("#bench-section").hidden = Boolean(needle) || !benchTiles.length;
  if (needle) {
    let html = "";
    let matchCount = 0;
    for (const mode of META.modes) {
      const items = META.items[mode].filter(
        (item) => toolMatches(mode, item, needle));
      if (!items.length) continue;
      matchCount += items.length;
      html += modeBlock(mode, items, needle);
    }
    modesEl.innerHTML = matchCount
      ? html
      : `<p class="no-results">No tools match “${esc(filter.trim())}”. Try a shorter word, or check the spelling.</p>`;
    meta.hidden = false;
    meta.textContent = matchCount === 1
      ? `1 tool matches “${filter.trim()}”`
      : `${matchCount} tools match “${filter.trim()}”`;
    $("#pins-section").hidden = true;
  } else if (signalFilter !== "all") {
    meta.hidden = true;
    meta.textContent = "";
    $("#pins-section").hidden = true;
    let html = "";
    for (const mode of META.modes) {
      const items = META.items[mode].filter((item) =>
        toolKindOf(mode, item) === signalFilter);
      if (items.length) html += modeBlock(mode, items, "");
    }
    modesEl.innerHTML = html ||
      `<p class="no-results">No tools of this type.</p>`;
  } else if (homeCat === "Pinned") {
    modesEl.innerHTML = "";
    meta.hidden = true;
    meta.textContent = "";
    const pins = META.pins
      .map((key) => key.split(/:(.*)/s).slice(0, 2))
      .filter(([mode, item]) => META.items[mode] &&
              META.items[mode].includes(item));
    $("#pins-section").hidden = !pins.length;
    $("#pins-list").innerHTML =
      pins.map(([mode, item]) => toolRow(mode, item)).join("");
    $("#pins-list").querySelectorAll(".tool-row").forEach(bindRow);
  } else {
    meta.hidden = true;
    meta.textContent = "";
    $("#pins-section").hidden = true;
    const mode = homeCat && META.modes.includes(homeCat)
      ? homeCat : META.modes[0];
    modesEl.innerHTML = modeBlock(mode, META.items[mode], "");
  }
  modesEl.querySelectorAll(".tool-row").forEach(bindRow);
  refreshIcons();
}

/* ------------------------------------------------------ bench strip */
/* Live Memory Strip: pinned tools and recent calculations as OLED
   bays across the top of home. Tapping a bay restores that exact
   calculation (entry.inputs), like the History view does. */
function relTime(ts) {
  if (!ts) return "";
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 90) return "now";
  if (s < 3600) return `${Math.round(s / 60)}m`;
  if (s < 86400) return `${Math.round(s / 3600)}h`;
  return `${Math.round(s / 86400)}d`;
}

async function refreshBench() {
  try {
    const { history } = await api("/api/history");
    lastByTool = {};
    for (const e of history) {
      const k = `${e.mode}:${e.item}`;
      if (!lastByTool[k]) lastByTool[k] = e;
    }
    benchTiles = [];
    const seen = new Set();
    for (const key of META.pins) {
      const [mode, item] = key.split(/:(.*)/s).slice(0, 2);
      if (!META.items[mode] || !META.items[mode].includes(item)) continue;
      benchTiles.push({ mode, item, entry: lastByTool[key] || null, pinned: true });
      seen.add(key);
    }
    for (const e of history) {
      if (benchTiles.length >= 8) break;
      const k = `${e.mode}:${e.item}`;
      if (seen.has(k)) continue;
      seen.add(k);
      benchTiles.push({ mode: e.mode, item: e.item, entry: e, pinned: false });
    }
    if (!homeCat) {
      homeCat = history.length ? history[0].mode
        : (META.pins.length ? "Pinned" : META.modes[0]);
      markActiveChip();
    }
    renderBench();
    if (view === "home") renderHome($("#search").value || "");
  } catch { /* the strip is decoration — home works without it */ }
}

function renderBench() {
  const strip = $("#bench-strip");
  strip.innerHTML = benchTiles.map((t, i) => {
    const accent = META.accents[t.mode];
    return `<button class="bench-tile" data-idx="${i}">
      <span class="bt-top"><span class="dot" style="background:${accent}"></span>
      <span class="bt-name">${esc(t.item)}</span>${t.pinned
        ? '<span class="bt-pin">★</span>'
        : `<span class="bt-time">${relTime(t.entry && t.entry.ts)}</span>`}</span>
      <span class="bt-val">${t.entry
        ? esc(trunc(t.entry.summary || "", 36)) : "Pinned"}</span>
      <span class="bt-bar" style="background:${accent}"></span></button>`;
  }).join("");
  strip.querySelectorAll(".bench-tile").forEach((tile) =>
    tile.addEventListener("click", () => {
      const t = benchTiles[Number(tile.dataset.idx)];
      if (t) openTool(t.mode, t.item, t.entry ? t.entry.inputs || null : null);
    }));
  $("#bench-section").hidden = !benchTiles.length ||
    Boolean(($("#search").value || "").trim());
}

function bindRow(row) {
  row.addEventListener("click", () =>
    openTool(row.dataset.mode, row.dataset.item));
}

/* ------------------------------------------------------------ tool */
let openSeq = 0;

async function openTool(mode, item, snapshotOverride) {
  const seq = ++openSeq;
  clearTimeout(runTimer);  // a pending run belongs to the old tool
  if (view === "home") homeScroll = window.scrollY;
  const spec = await api(
    `/api/tool?mode=${encodeURIComponent(mode)}&item=${encodeURIComponent(item)}`);
  if (seq !== openSeq) return;  // a newer open superseded this one
  current = { mode, item, spec };
  const chassis = classifyCalculator(spec);
  if (chassis) $("#tool-view").dataset.chassis = chassis;
  else delete $("#tool-view").dataset.chassis;
  const accent = META.accents[mode];
  document.documentElement.style.setProperty("--accent", accent);
  $("#tool-mode").textContent = mode;
  $("#tool-mode").style.color = accent;
  $("#tool-name").textContent = item;
  const about = $("#tool-about");
  about.textContent = spec.about || "";
  about.hidden = !spec.about;
  about.classList.remove("clamped");
  if (spec.about) about.classList.add("clamped");
  const toggle = $("#about-toggle");
  toggle.hidden = true;
  toggle.textContent = "Show more";
  updatePinBtn();
  buildForm(snapshotOverride || spec.saved ||
            (spec.kind === "engineering" ? spec.saved_pair : null));
  $("#currency-actions").hidden = spec.kind !== "currency";
  show("tool");
  refreshAboutToggle();
  /* Clear every output before the new run lands, so the previous
     tool's unit, note, chart and breakdown never flash through. */
  $("#result-card").classList.add("is-empty");
  $("#result-card").classList.remove("stick");
  $("#result-headline").className = "";
  $("#result-headline").textContent = "Calculating…";
  $("#result-unit").textContent = "";
  $("#result-note").textContent = "";
  $("#chart-card").hidden = true;
  $("#chart").innerHTML = "";
  $("#breakdown-card").hidden = true;
  $("#breakdown").innerHTML = "";
  runNow();
}

/* "Show more" only earns its place when the two-line clamp really
   is hiding text — measure the rendered overflow, don't guess from
   the character count. */
function refreshAboutToggle() {
  const about = $("#tool-about");
  const toggle = $("#about-toggle");
  if (!about.textContent || about.hidden) { toggle.hidden = true; return; }
  if (!about.classList.contains("clamped") &&
      toggle.textContent === "Show less") return;  // user expanded it
  about.classList.add("clamped");
  toggle.textContent = "Show more";
  requestAnimationFrame(() => {
    if (view !== "tool") return;
    const overflows = about.scrollHeight > about.clientHeight + 1;
    toggle.hidden = !overflows;
    if (!overflows) about.classList.remove("clamped");
  });
}

function updatePinBtn() {
  const pinned = META.pins.includes(`${current.mode}:${current.item}`);
  const btn = $("#pin-btn");
  btn.textContent = pinned ? "★ Pinned" : "☆ Pin";
  btn.classList.toggle("on", pinned);
}

/* A choice renders as a segmented switch when its options are few
   and short enough to read at a glance. */
function isSegChoice(field) {
  return field.options.length <= 3 ||
    (field.options.length <= 4 &&
     field.options.every((o) => o.length <= 9));
}

/* Adaptive Instrument Console: pick the faceplate chassis from the
   spec alone — textarea tools become the full-width codec layout,
   10+ fields the numbered rack, <=3 the compact deck, else matrix. */
function classifyCalculator(spec) {
  if (spec.kind !== "calculator") return "";
  if (spec.fields.some((f) => f.type === "area")) return "codec";
  if (spec.fields.length >= 10) return "rack";
  if (spec.fields.length <= 3) return "compact";
  return "matrix";
}

function fieldEl(field, initial) {
  const wrap = document.createElement("div");
  wrap.className = "field";
  const id = `f-${field.label.replace(/\W+/g, "-")}`;
  const optional = field.optional
    ? ' <span class="optional">(optional)</span>' : "";
  let control;
  if (field.type === "choice" && isSegChoice(field)) {
    /* Short choices become a segmented hardware switch; the value
       lives in a hidden input with the same data-label, so
       collectRaw() reads it exactly like the <select> it replaces. */
    const val = field.options.includes(initial) ? initial : field.options[0];
    control = `<div class="seg-field" role="group" aria-labelledby="${id}-label">
      <input type="hidden" id="${id}" data-label="${esc(field.label)}" value="${esc(val)}">
      ${field.options.map((o) =>
        `<button type="button" class="seg-opt${o === val ? " on" : ""}" data-val="${esc(o)}" aria-pressed="${o === val}">${esc(o)}</button>`).join("")}
    </div>`;
  } else if (field.type === "choice") {
    control = `<select id="${id}" data-label="${esc(field.label)}">
      ${field.options.map((o) =>
        `<option ${o === initial ? "selected" : ""}>${esc(o)}</option>`).join("")}
      </select>`;
  } else if (field.type === "area") {
    control = `<div class="area-wrap"><div class="area-tools">
      <span class="area-count">${String(initial ?? "").length} chars</span>
      <span class="area-btns"><button type="button" class="mini-btn" data-act="paste">Paste</button><button type="button" class="mini-btn" data-act="clear">Clear</button></span></div>
      <textarea id="${id}" data-label="${esc(field.label)}"
      ${field.placeholder ? `placeholder="${esc(field.placeholder)}"` : ""}
      >${esc(initial ?? "")}</textarea></div>`;
  } else {
    const type = field.type === "date" ? "date" : "text";
    const mode = field.type === "number" ? ' inputmode="decimal"' : "";
    control = `<input id="${id}" data-label="${esc(field.label)}" type="${type}"${mode}
      value="${esc(initial ?? "")}"
      ${field.placeholder ? `placeholder="${esc(field.placeholder)}"` : ""}>`;
    if (field.type === "date")
      control += `<div class="date-chips"><button type="button" data-shift="-1">−1D</button><button type="button" data-shift="0">Today</button><button type="button" data-shift="1">+1D</button></div>`;
  }
  /* A segmented switch's input is hidden (not labelable), so its
     label is a span the group points at with aria-labelledby. */
  const isSeg = field.type === "choice" && isSegChoice(field);
  const labelHtml = isSeg
    ? `<span class="field-label" id="${id}-label">${esc(field.label)}${optional}</span>`
    : `<label for="${id}">${esc(field.label)}${optional}</label>`;
  wrap.innerHTML = labelHtml + control +
    (field.hint ? `<p class="field-hint">${esc(field.hint)}</p>` : "");
  return wrap;
}

function buildForm(saved) {
  const form = $("#tool-form");
  form.innerHTML = "";
  form.classList.remove("deck");
  $("#tool-view").classList.remove("deck-mode");
  deckDeg = 0;
  const { spec, mode, item } = current;
  if (spec.kind === "calculator") {
    if (spec.fields.length >= 10) {
      const prog = document.createElement("div");
      prog.id = "rack-progress";
      prog.className = "rack-progress";
      prog.textContent = `0 / ${spec.fields.length} FIELDS`;
      form.appendChild(prog);
    }
    for (const field of spec.fields) {
      const initial = saved && saved[field.label] !== undefined
        ? saved[field.label] : field.default;
      form.appendChild(fieldEl(field, initial));
    }
    foldOptionalFields(form, spec);
  } else if (spec.kind === "engineering" && item === META.pair_category) {
    const pairNames = spec.pairs;
    const pairSel = document.createElement("div");
    pairSel.className = "field";
    const startPair = saved && saved.pair && pairNames.includes(saved.pair)
      ? saved.pair : pairNames[0];
    pairSel.innerHTML = `<label for="pair-select">Conversion</label>
      <select id="pair-select">${pairNames.map((p) =>
        `<option ${p === startPair ? "selected" : ""}>${esc(p)}</option>`).join("")}
      </select>`;
    form.appendChild(pairSel);
    const fieldsDiv = document.createElement("div");
    fieldsDiv.id = "pair-fields";
    form.appendChild(fieldsDiv);
    const buildPairFields = () => {
      const pair = $("#pair-select").value;
      const labels = META.pair_fields[META.pair_kinds[pair]];
      fieldsDiv.innerHTML = "";
      labels.forEach((label, i) => {
        const initial = saved && saved.pair === pair
          ? (saved[`e${i}`] ?? "") : "";
        fieldsDiv.appendChild(fieldEl(
          { label, type: "number", optional: false, default: "" }, initial));
      });
      fieldsDiv.querySelectorAll("input").forEach((el) =>
        el.addEventListener("input", scheduleRun));
    };
    $("#pair-select").addEventListener("change", () => {
      /* Every pair keeps its own saved snapshot — switching pairs
         restores that pair's values, not a blank form. */
      saved = (spec.saved_pairs || {})[$("#pair-select").value] || null;
      buildPairFields();
      runNow();
    });
    buildPairFields();
  } else if (spec.kind === "engineering") {
    const units = spec.units;
    let from = units[0], to = units[1] ?? units[0];
    if (spec.default_from && units.includes(spec.default_from))
      from = spec.default_from;
    if (spec.default_to && units.includes(spec.default_to))
      to = spec.default_to;
    if (saved && units.includes(saved.from) && units.includes(saved.to)) {
      from = saved.from; to = saved.to;
    } else if (META.units_pref === "Imperial" &&
               META.imperial_first[item]) {
      [from, to] = META.imperial_first[item];
    }
    form.appendChild(fieldEl(
      { label: "Value", type: "number", optional: false, default: "" },
      saved ? saved.value ?? "" : ""));
    form.appendChild(selectField("From", units, from));
    form.appendChild(selectField("To", units, to));
    const swap = document.createElement("div");
    swap.className = "swap-row";
    swap.innerHTML = `<button type="button" class="pill-btn" id="swap-btn">Swap ⇅</button>`;
    form.appendChild(swap);
    swap.querySelector("#swap-btn").addEventListener("click", () => {
      const a = form.querySelector('[data-label="From"]');
      const b = form.querySelector('[data-label="To"]');
      [a.value, b.value] = [b.value, a.value];
      runNow();
    });
    decorateDeck(form);
  } else if (spec.kind === "currency") {
    form.appendChild(fieldEl(
      { label: "Amount", type: "number", optional: false, default: "" },
      saved ? saved.amount ?? "" : ""));
    form.appendChild(selectField("From", spec.currencies,
                                 saved?.from || "GBP"));
    form.appendChild(selectField("To", spec.currencies,
                                 saved?.to || "USD"));
    form.appendChild(fieldEl(
      { label: "Custom rate", type: "number", optional: true, default: "" },
      saved ? saved.custom ?? "" : ""));
    const swap = document.createElement("div");
    swap.className = "swap-row";
    swap.innerHTML = `<button type="button" class="pill-btn" id="swap-btn">Swap ⇅</button>`;
    form.appendChild(swap);
    swap.querySelector("#swap-btn").addEventListener("click", () => {
      const a = form.querySelector('[data-label="From"]');
      const b = form.querySelector('[data-label="To"]');
      [a.value, b.value] = [b.value, a.value];
      runNow();
    });
    decorateDeck(form);
  }
  form.querySelectorAll("input, select, textarea").forEach((el) => {
    el.addEventListener("input", scheduleRun);
    el.addEventListener("change", scheduleRun);
  });
  /* Segmented switches: buttons drive the hidden input's value. */
  form.querySelectorAll(".seg-field").forEach((seg) => {
    const hidden = seg.querySelector("input[type=hidden]");
    seg.querySelectorAll(".seg-opt").forEach((btn) =>
      btn.addEventListener("click", () => {
        hidden.value = btn.dataset.val;
        seg.querySelectorAll(".seg-opt").forEach((b) => {
          b.classList.toggle("on", b === btn);
          b.setAttribute("aria-pressed", String(b === btn));
        });
        scheduleRun();
      }));
  });
  /* Date quick chips: -1D / Today / +1D. */
  form.querySelectorAll(".date-chips").forEach((chips) => {
    const input = chips.closest(".field").querySelector("input");
    chips.querySelectorAll("button").forEach((btn) =>
      btn.addEventListener("click", () => {
        const shift = Number(btn.dataset.shift);
        const d = shift === 0 || !input.value
          ? new Date() : new Date(`${input.value}T12:00:00`);
        if (shift !== 0) d.setDate(d.getDate() + shift);
        input.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
        scheduleRun();
      }));
  });
  /* Textarea tools: live char count, paste and clear. */
  form.querySelectorAll(".area-wrap").forEach((wrapEl) => {
    const ta = wrapEl.querySelector("textarea");
    const count = wrapEl.querySelector(".area-count");
    ta.addEventListener("input", () =>
      { count.textContent = `${ta.value.length} chars`; });
    wrapEl.querySelector('[data-act="clear"]').addEventListener("click", () => {
      ta.value = "";
      count.textContent = "0 chars";
      scheduleRun();
      ta.focus();
    });
    wrapEl.querySelector('[data-act="paste"]').addEventListener("click", async () => {
      try { ta.value = await navigator.clipboard.readText(); }
      catch { ta.focus(); return; }
      count.textContent = `${ta.value.length} chars`;
      scheduleRun();
    });
  });
}

/* Long forms: optional fields fold into an OPTIONAL TRIM drawer so
   the primary bench stays uncluttered. Auto-opens when any folded
   field already holds a value. */
function foldOptionalFields(form, spec) {
  if (spec.fields.length < 6) return;
  const wraps = [...form.querySelectorAll(".field")];
  const optionalWraps = wraps.filter((w, i) => spec.fields[i] && spec.fields[i].optional);
  /* A single optional field never folds: a drawer holding one field
     costs a click and can hide a tool's primary input (Resistor
     Code's Resistance (Ω) is its only optional field, and it IS
     the input in "Value → bands" mode). */
  if (optionalWraps.length < 2) return;
  const anyFilled = optionalWraps.some((w) => {
    const c = w.querySelector("input, select, textarea");
    return c && String(c.value ?? "").trim() !== "";
  });
  const fold = document.createElement("div");
  fold.className = "optional-fold" + (anyFilled ? " open" : "");
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "optional-toggle";
  const label = () =>
    `OPTIONAL TRIM (${optionalWraps.length}) ${fold.classList.contains("open") ? "▾" : "▸"}`;
  toggle.textContent = label();
  toggle.setAttribute("aria-expanded", String(fold.classList.contains("open")));
  toggle.addEventListener("click", () => {
    fold.classList.toggle("open");
    toggle.textContent = label();
    toggle.setAttribute("aria-expanded", String(fold.classList.contains("open")));
  });
  optionalWraps[0].before(toggle);
  optionalWraps[0].before(fold);
  optionalWraps.forEach((w) => fold.appendChild(w));
}

let deckDeg = 0;

/* Precision Instrument prototype: converters get the twin-readout
   deck — big input readout, circular flip button, live output
   readout, clickable all-units grid — instead of the stacked form.
   Same fields and data-labels underneath, so collectRaw and state
   saving are untouched. */
function decorateDeck(form) {
  form.classList.add("deck");
  $("#tool-view").classList.add("deck-mode");
  form.querySelectorAll(".field").forEach((f) => f.classList.add("deck-extra"));
  form.querySelector('[data-label="Value"], [data-label="Amount"]')
    .closest(".field").classList.replace("deck-extra", "deck-in");
  form.querySelector('[data-label="From"]')
    .closest(".field").classList.replace("deck-extra", "deck-from");
  form.querySelector('[data-label="To"]')
    .closest(".field").classList.replace("deck-extra", "deck-to");
  const out = document.createElement("div");
  out.className = "deck-out";
  out.innerHTML = `<span class="deck-out-label">Result — tap to copy</span>
    <div class="deck-out-value">—</div>
    <div class="deck-out-unit"></div>`;
  out.setAttribute("role", "button");
  out.setAttribute("tabindex", "0");
  const copyOut = async () => {
    const v = out.querySelector(".deck-out-value").textContent;
    if (v && v !== "—" && await copyText(v)) {
      out.classList.add("copied");
      setTimeout(() => out.classList.remove("copied"), 600);
    }
  };
  out.addEventListener("click", copyOut);
  out.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      copyOut();
    }
  });
  form.appendChild(out);
  const note = document.createElement("p");
  note.className = "deck-note";
  form.appendChild(note);
  const flip = form.querySelector("#swap-btn");
  if (flip) {
    flip.textContent = "⇄";
    flip.setAttribute("aria-label", "Swap units");
    flip.addEventListener("click", () => {
      deckDeg += 180;
      flip.style.transform = `rotate(${deckDeg}deg)`;
    });
  }
}

function selectField(label, options, initial) {
  return fieldEl({ label, type: "choice", options, optional: false,
                   default: initial }, initial);
}

function collectRaw() {
  const { spec, item } = current;
  const form = $("#tool-form");
  const get = (label) =>
    form.querySelector(`[data-label="${CSS.escape(label)}"]`)?.value ?? "";
  if (spec.kind === "calculator") {
    const values = {};
    for (const field of spec.fields) values[field.label] = get(field.label);
    return values;
  }
  if (spec.kind === "engineering" && item === META.pair_category) {
    const pair = $("#pair-select").value;
    const labels = META.pair_fields[META.pair_kinds[pair]];
    return { pair, values: labels.map((label) => get(label)) };
  }
  if (spec.kind === "engineering") {
    return { value: get("Value"), from: get("From"), to: get("To") };
  }
  return { amount: get("Amount"), from: get("From"), to: get("To"),
           custom: get("Custom rate") };
}

function scheduleRun() {
  const sb = $("#save-btn");
  if (sb && sb.textContent !== "Save") {
    sb.textContent = "Save";
    sb.classList.remove("on");
  }
  clearTimeout(runTimer);
  runTimer = setTimeout(runNow, 250);
}

async function runNow() {
  if (!current) return null;
  const seq = ++runSeq;
  const doSave = saveNextRun;
  saveNextRun = false;
  let result;
  try {
    result = await api("/api/run", {
      mode: current.mode, item: current.item, values: collectRaw(),
      log: doSave, save: doSave });
  } catch {
    if (seq !== runSeq) return null;
    // A failed run must not strand the card on a stale result or a
    // spinner that never resolves — say so, in the card.
    renderResult({ ok: false, headline: null, unit: "", rows: [],
      note: "Couldn't reach the server — check it's running, then type to retry.",
      chart: null });
    return null;
  }
  if (seq !== runSeq) return null;  // a newer run superseded this one
  renderResult(result);
  return result;
}

/* "Enter X to calculate." is a pre-result hint — if one ever arrives
   attached to a completed result, it is stale and gets dropped. */
const ENTER_HINT = /^Enter .+ to calculate\.?$/;

function renderResult(result) {
  const card = $("#result-card");
  const headline = $("#result-headline");
  const hasResult = Boolean(result.ok && result.headline !== null);
  card.classList.toggle("is-empty", !hasResult);
  card.classList.toggle("stick", hasResult);
  if (hasResult) {
    headline.textContent = result.headline;
    const len = String(result.headline).length;
    headline.className = len > 28 ? "verylong" : len > 14 ? "long" : "";
    $("#result-unit").textContent = result.unit || "";
    $("#result-note").textContent =
      result.note && ENTER_HINT.test(result.note.trim())
        ? "" : (result.note || "");
  } else {
    headline.textContent = result.note || "Enter a value to see the result";
    headline.className = "";
    $("#result-unit").textContent = "";
    $("#result-note").textContent = "";
  }
  const prog = $("#rack-progress");
  if (prog && current.spec.kind === "calculator") {
    const vals = collectRaw();
    const filled = current.spec.fields.filter(
      (f) => String(vals[f.label] ?? "").trim() !== "").length;
    prog.textContent = `${filled} / ${current.spec.fields.length} FIELDS`;
  }
  const deck = $("#tool-form").classList.contains("deck");
  if (deck) {
    const outVal = $(".deck-out-value");
    if (outVal) {
      outVal.textContent = hasResult ? result.headline : "—";
      outVal.className = "deck-out-value" +
        (hasResult && headline.className ? ` ${headline.className}` : "");
      $(".deck-out-unit").textContent = hasResult ? (result.unit || "") : "";
      $(".deck-note").textContent =
        hasResult ? $("#result-note").textContent : "";
    }
  }
  const rows = (result.rows || []).filter((row) => {
    const value = String(row.value ?? "").trim();
    return value !== "" && value !== "—";
  });
  $("#breakdown-card").hidden = !rows.length;
  $("#breakdown-title").textContent =
    current.mode === "Engineering" ? "All units" : "Breakdown";
  if (deck && rows.length) {
    const raw = collectRaw();
    $("#breakdown").classList.add("unit-grid");
    $("#breakdown").innerHTML = rows.map((row) => {
      const tag = row.name === raw.to ? "TO"
        : row.name === raw.from ? "FROM" : "";
      return `<button type="button" class="unit-card" data-unit="${esc(row.name)}">
        <span class="uc-top"><span class="uc-name">${esc(row.name)}</span>${
          tag ? `<span class="uc-tag">${tag}</span>` : ""}</span>
        <span class="uc-value">${esc(row.value)}</span></button>`;
    }).join("");
  } else {
    $("#breakdown").classList.remove("unit-grid");
    $("#breakdown").innerHTML = rows.map((row, i) =>
      `<div class="brow ${i % 2 ? "alt" : ""}">
         <span class="bname">${esc(row.name)}</span>
         <span class="bvalue">${esc(row.value)}</span></div>`).join("");
  }
  const chartCard = $("#chart-card");
  disposeEc();
  if (result.chart) {
    /* Unhide BEFORE mounting: ECharts measures its host element at
       init, and a host inside a still-hidden card measures ~0px
       wide — the chart then renders squished into a sliver at the
       left of a full-width card. */
    chartCard.hidden = false;
    if (!mountChart(result.chart, META.accents[current.mode])) {
      const svg = renderChart(result.chart, META.accents[current.mode]);
      chartCard.hidden = !svg;
      $("#chart").innerHTML = svg || "";
    }
  } else {
    chartCard.hidden = true;
    $("#chart").innerHTML = "";
  }
  updateStick();
}

/* ------------------------------------------------------------ charts */
/* The engine's chart specs (charts.py data), drawn as SVG. */
function chartValue(chart, value) {
  const format = chart.format || chart.y_format;
  if (format === "time") {
    const s = Math.round(value);
    if (s >= 3600)
      return `${Math.floor(s / 3600)}:${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }
  if (format === "money") {
    const a = Math.abs(value);
    const trim = (n, suffix) =>
      `£${String(n).replace(/\.0$/, "")}${suffix}`;
    if (a >= 1e9) return trim((value / 1e9).toFixed(2), "B");
    if (a >= 1e6) return trim((value / 1e6).toFixed(1), "M");
    if (a >= 10000) return trim((value / 1000).toFixed(1), "k");
    return `£${Math.round(value).toLocaleString("en-GB")}`;
  }
  return `${Math.round(value).toLocaleString("en-GB")}${chart.unit || ""}`;
}

function chartXValue(chart, value, span) {
  const format = chart.x_format;
  if (format === "time" || format === "money")
    return chartValue({ format }, value);
  if (span >= 10 || Math.abs(value) >= 100)
    return Math.round(value).toLocaleString("en-GB");
  return String(Math.round(value * 10) / 10);
}

/* Nice-number axis ticks (Heckbert): even spacing on both axes, and
   a domain snapped outward so the axis always covers the data. */
function niceStep(raw) {
  if (!(raw > 0)) return 1;
  const exp = Math.floor(Math.log10(raw));
  const frac = raw / Math.pow(10, exp);
  const nice = frac < 1.5 ? 1 : frac < 3 ? 2 : frac < 7 ? 5 : 10;
  return nice * Math.pow(10, exp);
}

function cleanNum(v) {
  return Math.round(v * 1e10) / 1e10;
}

function niceTicks(min, max, target = 5) {
  if (!(max > min)) max = min + 1;
  let step = niceStep((max - min) / target);
  let ticks = [];
  for (let guard = 0; guard < 4; guard++) {
    const lo = Math.floor(min / step) * step;
    const hi = Math.ceil(max / step) * step;
    ticks = [];
    for (let v = lo; v <= hi + step * 1e-9; v += step)
      ticks.push(cleanNum(v));
    if (ticks.length <= 7) return { lo: cleanNum(lo), hi: cleanNum(hi), step, ticks };
    step = niceStep(step * 1.8);
  }
  return { lo: ticks[0], hi: ticks[ticks.length - 1], step, ticks };
}

/* One format for a whole axis, chosen from the axis magnitude and
   tick step — never a mix like £0, £8,800, £17.6k on one axis. */
function trimK(n) {
  return String(parseFloat(n.toFixed(2)));
}

function axisFormatter(format, unit, maxAbs, step) {
  const dec = step >= 1 ? 0 : Math.min(4, Math.ceil(-Math.log10(step)));
  const num = (v) => dec ? v.toFixed(dec)
    : Math.round(v).toLocaleString("en-GB");
  if (format === "time")
    return (v) => chartValue({ format: "time" }, v);
  if (format === "money") {
    if (maxAbs >= 10000)
      return (v) => v === 0 ? "£0" : `£${trimK(v / 1000)}k`;
    return (v) => `£${num(v)}`;
  }
  if (!unit && maxAbs >= 10000)
    return (v) => v === 0 ? "0" : `${trimK(v / 1000)}k`;
  return (v) => `${num(v)}${unit || ""}`;
}

function renderChart(chart, accent) {
  let out;
  switch (chart.type) {
    case "gauge": out = svgGauge(chart); break;
    case "bars": out = svgBars(chart, accent); break;
    case "line": out = svgLine(chart, accent); break;
    case "stack": out = svgStack(chart); break;
    case "resistor": out = svgResistor(chart); break;
    case "swatch": out = svgSwatch(chart); break;
    default: out = "";
  }
  return out.replace("<svg",
    `<svg aria-label="${esc(current.item)} chart"`);
}

function svgGauge(chart) {
  const W = 360, H = 118, L = 24, R = 24;
  const x = (v) => L + (v - chart.min) / (chart.max - chart.min) * (W - L - R);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img">`;
  let start = chart.min;
  for (const [to, color, label] of chart.segments) {
    s += `<rect x="${x(start)}" y="30" width="${x(to) - x(start)}" height="26" fill="${color}"/>`;
    s += `<text x="${x(to)}" y="72" fill="${PAL.SECONDARY}" font-size="11" text-anchor="middle">${to}</text>`;
    if (x(to) - x(start) > String(label).length * 6.5 + 8)
      s += `<text x="${(x(start) + x(to)) / 2}" y="90" fill="${PAL.SECONDARY}" font-size="11" text-anchor="middle">${esc(label)}</text>`;
    start = to;
  }
  const clamped = Math.min(Math.max(chart.value, chart.min), chart.max);
  /* The marker plots at the true scale position; only the numeric
     label is clamped so its text stays on the canvas. */
  const mx = x(clamped);
  const tx = Math.min(Math.max(mx, L + 18), W - R - 18);
  s += `<text x="${tx}" y="20" fill="${PAL.TEXT}" font-size="14" font-weight="bold" text-anchor="middle">${chart.value.toFixed(1)}</text>`;
  s += `<text x="${mx}" y="50" fill="${PAL.TEXT}" font-size="15" font-weight="bold" text-anchor="middle" stroke="rgba(0,0,0,0.65)" stroke-width="3" paint-order="stroke">✕</text>`;
  s += `<text x="${L}" y="108" fill="${PAL.FAINT}" font-size="11">✕ = your result</text>`;
  return s + "</svg>";
}

function svgBars(chart, accent) {
  const W = 360, H = 224, L = 8, R = 8, T = 26, B = 30;
  const values = chart.items.map((i) => i[1]);
  let lo = Math.min(0, ...values), hi = Math.max(0, ...values);
  if (hi === lo) hi = lo + 1;
  const pad = (hi - lo) * 0.22;
  lo = lo < 0 ? lo - pad : 0;
  hi = hi + pad;
  const y = (v) => T + (hi - v) / (hi - lo) * (H - T - B);
  const slot = (W - L - R) / chart.items.length;
  const maxChars = Math.max(4, Math.floor((slot - 8) / 6.5));
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img">`;
  s += `<line x1="${L}" y1="${y(0)}" x2="${W - R}" y2="${y(0)}" stroke="${PAL.GRID}" stroke-width="0.6"/>`;
  chart.items.forEach(([name, value, color], i) => {
    const cx = L + slot * i + slot / 2;
    const bw = slot * 0.58;
    const top = y(Math.max(value, 0)), bottom = y(Math.min(value, 0));
    const fill = color === "accent" ? accent : color;
    s += `<rect x="${cx - bw / 2}" y="${top}" width="${bw}" height="${Math.max(bottom - top, 1)}" fill="${fill}" rx="2"/>`;
    const labelY = value >= 0 ? top - 5 : bottom + 14;
    s += `<text x="${cx}" y="${labelY}" fill="${PAL.TEXT}" font-size="12" font-weight="bold" text-anchor="middle">${esc(chartValue(chart, value))}</text>`;
    s += `<text x="${cx}" y="${H - 10}" fill="${PAL.SECONDARY}" font-size="11" text-anchor="middle">${esc(trunc(String(name), maxChars))}</text>`;
  });
  return s + "</svg>";
}

function svgLine(chart, accent) {
  const W = 360;
  const labelled = chart.series.filter((s2) => s2.label);
  const hasXUnit = Boolean(chart.x_unit);
  const H = 295, L = 62, R = 8, T = 12, B = hasXUnit ? 40 : 24;
  const allX = [], allY = [];
  for (const series of chart.series)
    for (const [px, py] of series.points) { allX.push(px); allY.push(py); }
  if (!allX.length) return "";
  if (chart.hline) allY.push(chart.hline[0]);
  const xMin = Math.min(...allX), xMax = Math.max(...allX);
  const xSpan = (xMax - xMin) || 1;
  const x0 = xMin - xSpan * 0.02, x1 = xMax + xSpan * 0.02;
  /* Line charts hug their data instead of forcing a zero baseline
     (bars keep zero) — with two refinements. A series that sits flat
     on the data floor for most of its length (a contributions line
     under a growing balance) pulls the domain down to zero — or one
     tick below, when zero is far away — so it isn't glued to the
     axis. And the snapped tick range always extends at least one
     full step beyond the data at the top, and at the bottom too
     when the domain hugs the data there, so no line starts or ends
     flush against the plot edge. */
  const dataHi = Math.max(...allY);
  let dataLo = Math.min(...allY);
  const span = dataHi - dataLo;
  if (span > 0 && dataLo > 0) {
    const hugsFloor = chart.series.some((s2) => {
      const pts = s2.points || [];
      if (pts.length < 2) return false;
      const near = pts.filter(([, py]) => py - dataLo <= span * 0.05).length;
      return near * 2 >= pts.length;
    });
    if (hugsFloor)
      dataLo = dataLo <= span * 1.5 ? 0 : dataLo - niceStep(span / 5);
  }
  const t = niceTicks(dataLo, dataHi, 5);
  const step = t.step;
  let lo = t.lo, hi = t.hi;
  const ticks = t.ticks.slice();
  if (hi - dataHi < step) { hi = cleanNum(hi + step); ticks.push(hi); }
  if (lo !== 0 && dataLo - lo < step) {
    lo = cleanNum(lo - step); ticks.unshift(lo);
  }
  let yBot = lo - step / 2;
  let yTop = hi + step / 2;
  if (dataLo >= 0 && yBot < 0) yBot = 0;
  if (dataHi <= 0 && yTop > 0) yTop = 0;
  const yFmt = axisFormatter(chart.format || chart.y_format, chart.unit,
                             Math.max(Math.abs(lo), Math.abs(hi)), step);
  const xStep = niceStep((xMax - xMin) / 5);
  const xTicks = [];
  for (let v = Math.ceil(xMin / xStep) * xStep;
       v <= xMax + xStep * 1e-9; v += xStep)
    xTicks.push(cleanNum(v));
  if (xTicks.length < 2) xTicks.push(xMin, xMax);
  const xFmt = chart.x_format
    ? axisFormatter(chart.x_format, "", Math.max(Math.abs(xMin),
                                                 Math.abs(xMax)), xStep)
    : axisFormatter(null, "", Math.max(Math.abs(xMin),
                                       Math.abs(xMax)), xStep);
  const X = (v) => L + (v - x0) / (x1 - x0) * (W - L - R);
  const Y = (v) => T + (yTop - v) / (yTop - yBot) * (H - T - B);
  /* Series colours: the engine's own colour wins, but if two series
     would draw in the same colour, later ones take a spare. */
  const used = new Set();
  const seriesColour = (series) => {
    let colour = series.color === "accent" ? accent : series.color;
    if (!colour || used.has(colour))
      colour = SERIES_SPARE.find((c) => !used.has(c)) || colour;
    used.add(colour);
    return colour;
  };
  const colours = chart.series.map(seriesColour);
  /* Legend as HTML above the chart: wraps at any width, unlike the
     old in-SVG row that ran off the right edge. */
  let legendHtml = "";
  if (labelled.length) {
    legendHtml = `<div class="chart-legend">` + labelled.map((series) => {
      const colour = colours[chart.series.indexOf(series)];
      const cls = series.style === "scatter" ? " is-scatter"
        : series.dashed ? " is-dashed" : "";
      return `<span class="chart-legend-item"><span class="chart-legend-swatch${cls}" style="background:${colour};color:${colour}"></span>${esc(series.label)}</span>`;
    }).join("") + `</div>`;
  }
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img">`;
  for (const v of ticks) {
    s += `<line x1="${L}" y1="${Y(v)}" x2="${W - R}" y2="${Y(v)}" stroke="${PAL.GRID}" stroke-width="0.6" opacity="0.55"/>`;
    s += `<text x="${L - 5}" y="${Y(v) + 4}" fill="${PAL.SECONDARY}" font-size="11" text-anchor="end">${esc(yFmt(v))}</text>`;
  }
  xTicks.forEach((v, i) => {
    const anchor = i === 0 ? "start" : i === xTicks.length - 1 ? "end" : "middle";
    s += `<text x="${X(v)}" y="${H - B + 14}" fill="${PAL.SECONDARY}" font-size="11" text-anchor="${anchor}">${esc(xFmt(v))}</text>`;
  });
  if (hasXUnit)
    s += `<text x="${(L + W - R) / 2}" y="${H - 6}" fill="${PAL.FAINT}" font-size="11" text-anchor="middle">${esc(chart.x_unit)}</text>`;
  chart.series.forEach((series, idx) => {
    const color = colours[idx];
    const pts = series.points.map(([px, py]) => `${X(px)},${Y(py)}`).join(" ");
    if (series.style === "scatter") {
      for (const [px, py] of series.points)
        s += `<circle cx="${X(px)}" cy="${Y(py)}" r="3" fill="${color}"/>`;
      return;
    }
    s += `<polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2.4" ${series.dashed ? 'stroke-dasharray="5 4"' : ""}/>`;
    if (!series.points.length) return;
    const [lx, ly] = series.points[series.points.length - 1];
    s += `<circle cx="${X(lx)}" cy="${Y(ly)}" r="3" fill="${color}"/>`;
  });
  if (chart.hline) {
    const [hy, hlabel] = chart.hline;
    s += `<line x1="${L}" y1="${Y(hy)}" x2="${W - R}" y2="${Y(hy)}" stroke="#ff453a" stroke-width="1.4" stroke-dasharray="5 4"/>`;
    /* Label inside the plot at the left, on whichever side of the
       line has room — at the right edge it collided with the series
       line and ran off the plot. */
    const mid = (yBot + yTop) / 2;
    let labelY = hy <= mid ? Y(hy) - 4 : Y(hy) + 13;
    labelY = Math.max(T + 9, Math.min(H - B - 2, labelY));
    s += `<text x="${L + 4}" y="${labelY}" fill="#ff453a" font-size="11" text-anchor="start">${esc(hlabel)}</text>`;
  }
  return legendHtml + s + "</svg>";
}

function onAccent(colour) {
  const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(colour.slice(i, i + 2), 16));
  const lum = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  return lum > 0.179 ? "#141415" : "white";
}

function svgStack(chart) {
  const W = 360, H = 50;
  const total = chart.segments.reduce((a, [, v]) => a + v, 0);
  if (!(total > 0)) return "";
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img">`;
  s += `<clipPath id="stack-clip"><rect x="0" y="2" width="${W}" height="46" rx="8"/></clipPath>`;
  s += `<g clip-path="url(#stack-clip)">`;
  let left = 0;
  for (const [label, value, colour] of chart.segments) {
    const w = value / total * W;
    s += `<rect x="${left}" y="2" width="${w}" height="46" fill="${colour}"/>`;
    const share = value / total * 100;
    const valStr = `${chart.unit || ""}${Math.round(value).toLocaleString("en-GB")} · ${share.toFixed(0)}%`;
    if (w > Math.max(String(label).length, valStr.length) * 6.8 + 14) {
      const fg = onAccent(colour);
      s += `<text x="${left + w / 2}" y="22" fill="${fg}" font-size="11" text-anchor="middle">${esc(label)}</text>`;
      s += `<text x="${left + w / 2}" y="38" fill="${fg}" font-size="11" text-anchor="middle">${esc(valStr)}</text>`;
    }
    left += w;
  }
  s += `</g>`;
  /* Every segment is always listed below the bar, so narrow
     segments without room for inline text are still readable. */
  const legend = `<div class="stack-legend">` + chart.segments.map(
    ([label, value, colour]) => {
      const share = value / total * 100;
      return `<div class="stack-legend-row"><span class="stack-legend-dot" style="background:${colour}"></span><span class="sl-label">${esc(label)}</span><span class="sl-value">${esc(chart.unit || "")}${Math.round(value).toLocaleString("en-GB")} · ${share.toFixed(0)}%</span></div>`;
    }).join("") + `</div>`;
  return s + "</svg>" + legend;
}

function svgResistor(chart) {
  const U = 36;  // 10 x 3 units, as charts.py draws them
  let s = `<svg viewBox="0 0 ${10 * U} ${3 * U + 22}" role="img">`;
  s += `<line x1="0" y1="${1.5 * U}" x2="${1.6 * U}" y2="${1.5 * U}" stroke="#8e8e93" stroke-width="3"/>`;
  s += `<line x1="${8.4 * U}" y1="${1.5 * U}" x2="${10 * U}" y2="${1.5 * U}" stroke="#8e8e93" stroke-width="3"/>`;
  s += `<rect x="${1.6 * U}" y="${0.7 * U}" width="${6.8 * U}" height="${1.6 * U}" rx="18" fill="#c9a15f" stroke="#8a6d3b"/>`;
  const positions = [2.6, 4.0, 5.4, 7.3];
  positions.forEach((pos, i) => {
    if (i >= chart.bands.length) return;  // 3-band resistors (no tolerance band)
    s += `<rect x="${pos * U}" y="${0.72 * U}" width="${0.72 * U}" height="${1.56 * U}" fill="${chart.bands[i]}" stroke="rgba(0,0,0,0.2)" stroke-width="0.6"/>`;
    s += `<text x="${(pos + 0.36) * U}" y="${3 * U + 14}" fill="${PAL.TEXT}" font-size="11" text-anchor="middle">${esc(chart.labels[i])}</text>`;
  });
  return s + "</svg>";
}

function svgSwatch(chart) {
  const W = 360, H = 124;
  const [r, g, b] = chart.rgb;
  const grade = (ratio) => ratio >= 7 ? "AAA" : ratio >= 4.5 ? "AA" :
    ratio >= 3 ? "AA large" : "fails AA";
  const fg = chart.contrast_white > chart.contrast_black ? "white" : "black";
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img">`;
  s += `<rect x="8" y="8" width="344" height="60" rx="10" fill="rgb(${r},${g},${b})" stroke="${PAL.GRID}"/>`;
  s += `<text x="180" y="38" dominant-baseline="central" fill="${fg}" font-size="15" font-weight="bold" text-anchor="middle">${esc(chart.hex)}</text>`;
  s += `<text x="8" y="92" fill="${PAL.TEXT}" font-size="12">White text on it: ${chart.contrast_white.toFixed(2)}:1 (${grade(chart.contrast_white)})</text>`;
  s += `<text x="8" y="114" fill="${PAL.TEXT}" font-size="12">Black text on it: ${chart.contrast_black.toFixed(2)}:1 (${grade(chart.contrast_black)})</text>`;
  return s + "</svg>";
}

/* ------------------------------------------------------- echarts */
/* Line, bar and stack charts render through ECharts (vendored,
   static/vendor/) for animation, crosshair tooltips and proper
   legends. Gauge, resistor and swatch stay hand-drawn SVG — they
   are diagrams, not data charts — and every ECharts type falls
   back to its SVG renderer if the library failed to load. */
let ecInstance = null;

function disposeEc() {
  if (ecInstance) { ecInstance.dispose(); ecInstance = null; }
}

/* The desktop side column sticks only while it's shorter than the
   form — see the .no-stick rule in app.css. Re-evaluated after
   every render (a chart appearing changes the column's height)
   and on resize (its max-height tracks the viewport). */
function updateStick() {
  const side = document.querySelector(".tool-side");
  const form = $("#tool-form");
  if (!side || !form) return;
  side.classList.toggle("no-stick",
    side.offsetHeight >= form.offsetHeight - 4);
}

const EC_FONT = "'JetBrains Mono', ui-monospace, monospace";
const EC_ANIM = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 500;
const ecAxisLabel = { color: PAL.SECONDARY, fontFamily: EC_FONT, fontSize: 11 };

function mountChart(chart, accent) {
  if (!window.echarts || !["line", "bars", "stack"].includes(chart.type))
    return false;
  const option = chart.type === "line" ? ecLine(chart, accent)
    : chart.type === "bars" ? ecBars(chart, accent) : ecStack(chart);
  if (!option) return false;  // degenerate spec — SVG fallback decides
  const h = chart.type === "line" ? 300 : chart.type === "bars" ? 230 : 56;
  $("#chart").innerHTML = `<div class="ec-chart" style="height:${h}px"></div>` +
    (chart.type === "stack" ? stackLegendHtml(chart) : "");
  ecInstance = echarts.init($("#chart .ec-chart"), null,
    { renderer: "canvas" });
  ecInstance.setOption(option);
  /* The layout may still be settling into its final width (view
     transition, sticky rail) — re-measure on the next frame. */
  requestAnimationFrame(() => { if (ecInstance) ecInstance.resize(); });
  return true;
}

function stackLegendHtml(chart) {
  const total = chart.segments.reduce((a, [, v]) => a + v, 0);
  return `<div class="stack-legend">` + chart.segments.map(
    ([label, value, colour]) => {
      const share = value / total * 100;
      return `<div class="stack-legend-row"><span class="stack-legend-dot" style="background:${colour}"></span><span class="sl-label">${esc(label)}</span><span class="sl-value">${esc(chart.unit || "")}${Math.round(value).toLocaleString("en-GB")} · ${share.toFixed(0)}%</span></div>`;
    }).join("") + `</div>`;
}

function ecLine(chart, accent) {
  const allX = [], allY = [];
  for (const s2 of chart.series)
    for (const [px, py] of s2.points) { allX.push(px); allY.push(py); }
  if (!allX.length) return null;
  const xMin = Math.min(...allX), xMax = Math.max(...allX);
  const xSpan = (xMax - xMin) || 1;
  if (chart.hline) allY.push(chart.hline[0]);
  const dataHi = Math.max(...allY);
  let dataLo = Math.min(...allY);
  const span = dataHi - dataLo;
  if (span > 0 && dataLo > 0) {
    const hugsFloor = chart.series.some((s2) => {
      const pts = s2.points || [];
      if (pts.length < 2) return false;
      const near = pts.filter(([, py]) => py - dataLo <= span * 0.05).length;
      return near * 2 >= pts.length;
    });
    if (hugsFloor)
      dataLo = dataLo <= span * 1.5 ? 0 : dataLo - niceStep(span / 5);
  }
  const t = niceTicks(dataLo, dataHi, 5);
  let lo = t.lo, hi = t.hi;
  if (hi - dataHi < t.step) hi = cleanNum(hi + t.step);
  if (lo !== 0 && dataLo - lo < t.step) lo = cleanNum(lo - t.step);
  let yBot = lo - t.step / 2, yTop = hi + t.step / 2;
  if (dataLo >= 0 && yBot < 0) yBot = 0;
  if (dataHi <= 0 && yTop > 0) yTop = 0;
  const yFmt = axisFormatter(chart.format || chart.y_format, chart.unit,
    Math.max(Math.abs(lo), Math.abs(hi)), t.step);
  const xStep = niceStep(xSpan / 5);
  const xFmt = axisFormatter(chart.x_format || null, "",
    Math.max(Math.abs(xMin), Math.abs(xMax)), xStep);
  const used = new Set();
  const seriesColour = (s2) => {
    let colour = s2.color === "accent" ? accent : s2.color;
    if (!colour || used.has(colour))
      colour = SERIES_SPARE.find((c) => !used.has(c)) || colour;
    used.add(colour);
    return colour;
  };
  const labelled = chart.series.filter((s2) => s2.label);
  const series = chart.series.map((s2, i) => {
    const base = {
      name: s2.label || "",
      data: s2.points,
      color: seriesColour(s2),
      emphasis: { focus: "series" },
    };
    if (s2.style === "scatter")
      return { ...base, type: "scatter", symbolSize: 7 };
    const line = {
      ...base, type: "line", showSymbol: false, symbol: "circle",
      symbolSize: 6, lineStyle: { width: 2.4 },
      ...(s2.dashed ? { lineStyle: { width: 2.4, type: "dashed" } } : {}),
    };
    if (i === 0 && chart.hline)
      line.markLine = {
        silent: true, symbol: "none",
        lineStyle: { color: "#ff453a", type: "dashed", width: 1.4 },
        label: { show: true, formatter: chart.hline[1], color: "#ff453a",
                 fontFamily: EC_FONT, fontSize: 11, position: "insideStartTop" },
        data: [{ yAxis: chart.hline[0] }],
      };
    return line;
  });
  return {
    animationDuration: EC_ANIM,
    textStyle: { fontFamily: EC_FONT },
    grid: { left: 6, right: 12, top: labelled.length ? 32 : 14,
            bottom: chart.x_unit ? 30 : 4, containLabel: true },
    legend: labelled.length ? {
      data: labelled.map((s2) => s2.label), top: 0, left: 0,
      textStyle: { color: PAL.SECONDARY, fontFamily: EC_FONT, fontSize: 11 },
      icon: "roundRect", itemWidth: 14, itemHeight: 4, itemGap: 14,
    } : undefined,
    tooltip: {
      trigger: "axis",
      backgroundColor: "#1d1d20", borderColor: "#2e3038",
      textStyle: { color: PAL.TEXT, fontFamily: EC_FONT, fontSize: 12 },
      axisPointer: { lineStyle: { color: PAL.FAINT } },
      formatter: (params) => {
        const head = xFmt(params[0].value[0]);
        const rows = params.map((p) =>
          `${p.marker} ${p.seriesName ? esc(p.seriesName) + ": " : ""}${chartValue(chart, p.value[1])}`);
        return [head, ...rows].join("<br/>");
      },
    },
    xAxis: {
      type: "value", min: xMin - xSpan * 0.02, max: xMax + xSpan * 0.02,
      axisLabel: { ...ecAxisLabel, formatter: xFmt },
      splitLine: { show: false }, axisLine: { show: false },
      axisTick: { show: false },
      name: chart.x_unit || undefined, nameLocation: "middle",
      nameGap: 24,
      nameTextStyle: { color: PAL.FAINT, fontFamily: EC_FONT, fontSize: 11 },
    },
    yAxis: {
      type: "value", min: yBot, max: yTop,
      axisLabel: { ...ecAxisLabel, formatter: yFmt },
      splitLine: { lineStyle: { color: "rgba(255,255,255,0.07)" } },
    },
    series,
  };
}

function ecBars(chart, accent) {
  const slot = 360 / chart.items.length;
  const maxChars = Math.max(4, Math.floor((slot - 8) / 6.5));
  return {
    animationDuration: EC_ANIM,
    textStyle: { fontFamily: EC_FONT },
    grid: { left: 6, right: 8, top: 26, bottom: 4, containLabel: true },
    tooltip: {
      trigger: "item",
      backgroundColor: "#1d1d20", borderColor: "#2e3038",
      textStyle: { color: PAL.TEXT, fontFamily: EC_FONT, fontSize: 12 },
      formatter: (p) => `${esc(chart.items[p.dataIndex][0])}<br/>${chartValue(chart, p.value)}`,
    },
    xAxis: {
      type: "category",
      data: chart.items.map((i) => i[0]),
      axisLabel: { ...ecAxisLabel, interval: 0,
        formatter: (name) => trunc(String(name), maxChars) },
      axisLine: { lineStyle: { color: "rgba(255,255,255,0.14)" } },
      axisTick: { show: false },
    },
    yAxis: {
      type: "value",
      axisLabel: { ...ecAxisLabel, formatter: (v) => chartValue(chart, v) },
      splitLine: { lineStyle: { color: "rgba(255,255,255,0.07)" } },
    },
    series: [{
      type: "bar", barWidth: "58%",
      data: chart.items.map(([, value, color]) => ({
        value,
        itemStyle: {
          color: color === "accent" ? accent : color,
          borderRadius: value >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
        },
        label: { position: value >= 0 ? "top" : "bottom" },
      })),
      label: {
        show: true, color: PAL.TEXT, fontFamily: EC_FONT,
        fontSize: 12, fontWeight: "bold",
        formatter: (p) => chartValue(chart, p.value),
      },
    }],
  };
}

function ecStack(chart) {
  const total = chart.segments.reduce((a, [, v]) => a + v, 0);
  if (!(total > 0)) return null;
  const last = chart.segments.length - 1;
  return {
    animationDuration: EC_ANIM,
    textStyle: { fontFamily: EC_FONT },
    grid: { left: 2, right: 2, top: 2, bottom: 2 },
    tooltip: {
      trigger: "item",
      backgroundColor: "#1d1d20", borderColor: "#2e3038",
      textStyle: { color: PAL.TEXT, fontFamily: EC_FONT, fontSize: 12 },
      formatter: (p) => {
        const share = (p.value / total * 100).toFixed(0);
        return `${esc(p.seriesName)}<br/>${esc(chart.unit || "")}${Math.round(p.value).toLocaleString("en-GB")} · ${share}%`;
      },
    },
    xAxis: { type: "value", max: total, show: false },
    yAxis: { type: "category", data: [""], show: false },
    series: chart.segments.map(([label, value, colour], i) => {
      const share = value / total;
      return {
        name: label, type: "bar", stack: "total", data: [value],
        barWidth: 38,
        itemStyle: {
          color: colour,
          borderRadius: i === 0 ? [8, 0, 0, 8]
            : i === last ? [0, 8, 8, 0] : 0,
        },
        label: {
          show: share >= 0.09, position: "inside",
          color: onAccent(colour), fontFamily: EC_FONT, fontSize: 11,
          lineHeight: 15,
          formatter: () => `${label}\n${chart.unit || ""}${Math.round(value).toLocaleString("en-GB")} · ${(share * 100).toFixed(0)}%`,
        },
      };
    }),
  };
}

/* ------------------------------------------------------------ history */
let lastHistory = [];

async function openHistory() {
  const { history } = await api("/api/history");
  lastHistory = history;
  renderHistory();
  show("history");
}

function renderHistory() {
  const history = lastHistory;
  $("#history-view .section-title").textContent = history.length
    ? `${history.length} recent calculation${history.length === 1 ? "" : "s"}`
    : "History";
  $("#history-empty").hidden = history.length > 0;
  $("#history-clear").hidden = history.length === 0;
  $("#history-list").innerHTML = history.map((entry, i) =>
    `<div class="history-row">
       <button class="history-main" data-i="${i}">
         <div class="h-top"><span>${esc(entry.mode)}</span><span>${esc(entry.time || "")}</span></div>
         <div class="h-item">${esc(entry.item)}</div>
         <div class="h-summary">${esc(entry.summary || "")}</div>
       </button>
       <button class="history-del" data-i="${i}" aria-label="Delete this entry">✕</button>
     </div>`).join("");
  $("#history-list").querySelectorAll(".history-main").forEach((row) =>
    row.addEventListener("click", () => {
      const entry = lastHistory[Number(row.dataset.i)];
      openTool(entry.mode, entry.item, entry.inputs || null);
    }));
  $("#history-list").querySelectorAll(".history-del").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const entry = lastHistory[Number(btn.dataset.i)];
      await api("/api/history/delete", {
        ts: entry.ts ?? null, mode: entry.mode, item: entry.item,
        summary: entry.summary || "" });
      const { history } = await api("/api/history");
      lastHistory = history;
      renderHistory();
    }));
}

/* ------------------------------------------------------------ settings */
let historyCount = null;

async function refreshHistoryCount() {
  const { history } = await api("/api/history");
  historyCount = history.length;
  const el = $("#settings-history-count");
  if (el) el.textContent = historyCount === 1
    ? "1 entry" : `${historyCount} entries`;
}

async function clearHistory() {
  if (!confirm("Clear all history? This also clears it in the desktop app — they share one state file.")) return;
  await api("/api/history/clear", {});
  lastHistory = [];
  historyCount = 0;
  renderHistory();
  renderSettings();
}

function renderSettings() {
  $("#places-value").textContent = META.places;
  document.querySelectorAll(".seg button").forEach((btn) =>
    btn.classList.toggle("on", btn.dataset.fmt === META.fmt_mode));
  const total = Object.values(META.items)
    .reduce((sum, list) => sum + list.length, 0);
  $("#settings-tools-count").textContent = total;
  $("#settings-history-count").textContent = historyCount === null
    ? "" : (historyCount === 1 ? "1 entry" : `${historyCount} entries`);
  const prefRow = $("#units-pref-row");
  if (META.units_pref) {
    prefRow.hidden = false;
    $("#units-pref-value").textContent = META.units_pref;
  } else {
    prefRow.hidden = true;
  }
  renderSettingsPins();
  renderPlaces();
  renderProfile();
}

/* Profile editor: the desktop app's body stats, editable here too.
   Values are stored as numbers; the inputs show them trimmed. */
function renderProfile() {
  const p = META.profile || {};
  const num = (v) => (v === undefined || v === null ? "" : String(Math.round(v * 100) / 100));
  $("#prof-sex").value = p["Sex"] || "";
  $("#prof-weight").value = num(p["Weight (kg)"]);
  $("#prof-height").value = num(p["Height (cm)"]);
  $("#prof-age").value = num(p["Age"]);
}

async function saveProfile() {
  const profile = {
    "Sex": $("#prof-sex").value,
    "Weight (kg)": $("#prof-weight").value.trim(),
    "Height (cm)": $("#prof-height").value.trim(),
    "Age": $("#prof-age").value.trim(),
  };
  const btn = $("#prof-save");
  let result;
  try {
    result = await api("/api/profile", { profile });
  } catch {
    btn.textContent = "Save failed — server unreachable";
    setTimeout(() => { btn.textContent = "Save profile"; }, 2000);
    return;
  }
  META.profile = result.profile;
  renderProfile();
  btn.textContent = "Saved ✓";
  setTimeout(() => { btn.textContent = "Save profile"; }, 1500);
}

function renderSettingsPins() {
  const wrap = $("#settings-pins");
  $("#settings-pins-count").textContent = META.pins.length === 1
    ? "1 tool" : `${META.pins.length} tools`;
  wrap.innerHTML = META.pins.map((key) => {
    const [mode, item] = key.split(/:(.*)/s).slice(0, 2);
    return `<div class="place-row">
       <span class="place-name">${esc(item)}
         <span class="settings-count">${esc(mode)}</span></span>
       <button class="place-del" data-key="${esc(key)}"
         aria-label="Unpin ${esc(item)}">✕</button>
     </div>`;
  }).join("");
  wrap.querySelectorAll(".place-del").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const { pins } = await api("/api/pin",
                                 { key: btn.dataset.key, pinned: false });
      META.pins = pins;
      buildChips();
      if (current &&
          `${current.mode}:${current.item}` === btn.dataset.key)
        updatePinBtn();
      renderSettingsPins();
    }));
}

function renderPlaces() {
  const names = META.contexts || [];
  $("#places-block").hidden = !names.length;
  $("#places-list").innerHTML = names.map((name) =>
    `<div class="place-row">
       <span class="place-name">${esc(name)}
         ${name === META.context ? '<span class="place-active">Active</span>' : ""}
       </span>
       <button class="place-del" data-name="${esc(name)}" aria-label="Remove ${esc(name)}">✕</button>
     </div>`).join("");
  $("#places-list").querySelectorAll(".place-del").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const result = await api("/api/places/remove",
                               { name: btn.dataset.name });
      META.contexts = result.contexts;
      META.context = result.context;
      renderPlaces();
    }));
}

/* ------------------------------------------------------------ wiring */
window.addEventListener("resize", () => {
  if (ecInstance) ecInstance.resize();
  updateStick();
});

/* After a rates refresh, rebuild the deck's From/To currency
   dropdowns in place (keeping the current selections) so newly
   fetched currencies become selectable without reopening the tool. */
function rebuildCurrencySelects(currencies) {
  if (!currencies || !currencies.length) return;
  document.querySelectorAll(
    '#tool-form select[data-label="From"], #tool-form select[data-label="To"]'
  ).forEach((sel) => {
    const keep = sel.value;
    sel.innerHTML = currencies.map((c) =>
      `<option ${c === keep ? "selected" : ""}>${esc(c)}</option>`).join("");
    if (currencies.includes(keep)) sel.value = keep;
  });
}

function renderSignalCounts() {
  let total = 0, decks = 0, charts = 0;
  for (const mode of META.modes)
    for (const item of META.items[mode]) {
      total++;
      const kind = toolKindOf(mode, item);
      if (kind === "deck") decks++;
      else if (kind === "chart") charts++;
    }
  const set = (id, n) => {
    const el = document.getElementById(id);
    if (el) el.textContent = n;
  };
  set("sig-count-all", total);
  set("sig-count-deck", decks);
  set("sig-count-chart", charts);
  set("sig-count-calc", total - decks - charts);
}

async function init() {
  try {
    META = await api("/api/meta");
  } catch {
    // Without meta the app cannot render anything — say so and
    // offer a retry instead of sitting on "Loading…" forever.
    const loading = $("#home-loading");
    if (loading) {
      loading.textContent = "Couldn't load UnitBox — is the server running?";
      const retry = document.createElement("button");
      retry.className = "chip";
      retry.textContent = "Retry";
      retry.addEventListener("click", () => location.reload());
      loading.append(" ", retry);
    }
    return;
  }
  homeCat = META.home_mode || META.modes[0];
  renderHome();
  buildChips();
  renderSignalCounts();
  refreshIcons();
  renderSettings();
  show("home");
  $("#search").addEventListener("input", (e) => renderHome(e.target.value));
  document.querySelectorAll(".sig-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      signalFilter = btn.dataset.sig;
      document.querySelectorAll(".sig-btn").forEach((b) => {
        b.classList.toggle("on", b === btn);
        b.setAttribute("aria-pressed", String(b === btn));
      });
      markActiveChip();
      renderHome($("#search").value || "");
      window.scrollTo(0, 0);
    }));
  $("#back-btn").addEventListener("click", () => {
    renderHome($("#search").value);
    show("home");
  });
  /* Tap the OLED readout to copy the headline. */
  const copyHeadline = async () => {
    const card = $("#result-card");
    const h = $("#result-headline").textContent;
    if (!h || h === "—" || card.classList.contains("is-empty")) return;
    if (await copyText(h)) {
      card.classList.add("copied");
      setTimeout(() => card.classList.remove("copied"), 600);
    }
  };
  $("#result-card").addEventListener("click", copyHeadline);
  $("#result-card").addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      copyHeadline();
    }
  });
  /* Enter in a form field must never submit the form (a native
     submit reloads the page back to Home, discarding the tool) —
     it just runs the tool, like typing does. */
  $("#tool-form").addEventListener("submit", (e) => {
    e.preventDefault();
    clearTimeout(runTimer);
    runNow();
  });
  /* On phones the sticky readout compresses to a telemetry strip
     once you are scrolled into a long form. */
  let compactTick = false;
  window.addEventListener("scroll", () => {
    if (compactTick) return;
    compactTick = true;
    requestAnimationFrame(() => {
      compactTick = false;
      if (view !== "tool") return;
      $("#result-card").classList.toggle("compact",
        window.innerWidth < 800 && window.scrollY > 300);
    });
  }, { passive: true });
  $("#history-btn").addEventListener("click", openHistory);
  $("#breakdown").addEventListener("click", (e) => {
    const cardEl = e.target.closest(".unit-card");
    if (!cardEl || !current) return;
    const toSel = $("#tool-form").querySelector('[data-label="To"]');
    if (!toSel) return;
    const unit = cardEl.dataset.unit;
    if ([...toSel.options].some((o) => o.value === unit)) {
      toSel.value = unit;
      runNow();
    }
  });
  $("#settings-btn").addEventListener("click", () => {
    renderSettings();
    refreshHistoryCount();
    show("settings");
  });
  $("#history-clear").addEventListener("click", clearHistory);
  $("#settings-history-open").addEventListener("click", openHistory);
  $("#settings-history-clear").addEventListener("click", clearHistory);
  $("#prof-save").addEventListener("click", saveProfile);
  /* Save button: persist this tool's current values (and count the
     run as a deliberate one for history). Without it, everything
     typed here is forgotten when the tool is reopened. */
  $("#save-btn").addEventListener("click", async () => {
    const btn = $("#save-btn");
    clearTimeout(runTimer);  // the save IS the next run — no debounce
    saveNextRun = true;
    const result = await runNow();
    // "Saved ✓" only once the run (and its save) actually landed.
    btn.textContent = result ? "Saved ✓" : "Save failed";
    if (result) btn.classList.add("on");
    setTimeout(() => {
      btn.textContent = "Save";
      btn.classList.remove("on");
    }, 1600);
  });
  window.addEventListener("resize", () => {
    if (view === "tool") refreshAboutToggle();
  });
  $("#about-toggle").addEventListener("click", () => {
    const about = $("#tool-about");
    const clamped = about.classList.toggle("clamped");
    $("#about-toggle").textContent = clamped ? "Show more" : "Show less";
    $("#about-toggle").setAttribute("aria-expanded", String(!clamped));
  });
  $("#pin-btn").addEventListener("click", async () => {
    const key = `${current.mode}:${current.item}`;
    const pinned = !META.pins.includes(key);
    const { pins } = await api("/api/pin", { key, pinned });
    META.pins = pins;
    updatePinBtn();
    buildChips();
  });
  const applySettings = async (body) => {
    const state = await api("/api/settings", body);
    META.places = state.places;
    META.fmt_mode = state.fmt_mode;
    renderSettings();
    if (current && view === "tool") runNow();
  };
  $("#places-minus").addEventListener("click", () =>
    applySettings({ places: Math.max(0, META.places - 1) }));
  $("#places-plus").addEventListener("click", () =>
    applySettings({ places: Math.min(8, META.places + 1) }));
  document.querySelectorAll(".seg button").forEach((btn) =>
    btn.addEventListener("click", () =>
      applySettings({ fmt_mode: btn.dataset.fmt })));
  $("#rates-refresh").addEventListener("click", async () => {
    const status = $("#rates-status");
    status.textContent = "Refreshing…";
    try { await api("/api/rates/refresh", {}); }
    catch { status.textContent = "Refresh failed — server unreachable."; return; }
    /* The server fetches in the background (up to ~6s). Poll the
       tool spec until the fetch finishes — and only ever touch the
       page if the user is still on the Currency Converter. */
    for (let i = 0; i < 12; i++) {
      await new Promise((r) => setTimeout(r, 700));
      if (!current || current.item !== "Currency Converter") return;
      let spec;
      try {
        spec = await api(`/api/tool?mode=${encodeURIComponent(current.mode)}&item=${encodeURIComponent(current.item)}`);
      } catch { break; }
      if (!current || current.item !== "Currency Converter") return;
      if (!spec.rates_fetching) {
        const before = (current.spec.currencies || []).join(",");
        current.spec = spec;
        if ((spec.currencies || []).join(",") !== before)
          rebuildCurrencySelects(spec.currencies);
        status.textContent = "Rates refreshed ✓";
        setTimeout(() => { status.textContent = ""; }, 2500);
        runNow();
        return;
      }
    }
    if (current && current.item === "Currency Converter")
      status.textContent = "Still fetching — try again in a few seconds.";
  });
  if ("serviceWorker" in navigator)
    navigator.serviceWorker.register("/sw.js").catch(() => {});
}

document.addEventListener("DOMContentLoaded", init);
