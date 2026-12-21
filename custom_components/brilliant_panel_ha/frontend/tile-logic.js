// The decisions behind the panel-style tiles in panel-tiles.js, ported from the panel's own tiles
// (native/CoverTile.qml, LockTile.qml, FanTile.qml, SensorTile.qml, NumberTile.qml, SelectTile.qml,
// ClimateTile.qml) so a tile says and does in Home Assistant what it says and does on the panel.
// No DOM here: tests/js/tile-logic.test.mjs runs it in Node.

const PERCENT = 100;

/** Grid columns (of 12) for a panel tile size (native/Page.qml: full / half / third / quarter). */
export const SPAN = { full: 12, half: 6, third: 4, quarter: 3 };

/** @returns {boolean} the entity has no usable state */
export function isUnavailable(st) {
  return !st || st.state === "unavailable" || st.state === "unknown";
}

/** "closed" -> "Closed", "heat_cool" -> "Heat cool". */
function capitalise(s) {
  const t = String(s || "");
  return t.charAt(0).toUpperCase() + t.slice(1).replace(/_/g, " ");
}

// ---------- cover / valve (CoverTile.qml) ----------

/** supported_features bits for covers and valves: OPEN 1, CLOSE 2, SET_POSITION 4, STOP 8. */
const COVER = { OPEN: 1, CLOSE: 2, SET_POSITION: 4, STOP: 8 };
/** Open + close + stop, assumed when supported_features is missing so the tile stays usable. */
const COVER_DEFAULT_FEATURES = COVER.OPEN | COVER.CLOSE | COVER.STOP;

/**
 * What a cover or valve tile shows and offers.
 * @param {string} entity cover.* or valve.*
 * @param {object|undefined} st its state
 * @returns {{domain, guarded, acts: string[], showBar, pos, on, icon}}
 */
export function coverModel(entity, st) {
  const attrs = st?.attributes || {};
  const domain = entity.startsWith("valve.") ? "valve" : "cover";
  const devClass = attrs.device_class || (domain === "valve" ? "valve" : "");
  const guarded = devClass === "garage" || devClass === "gate";
  const f = attrs.supported_features !== undefined ? attrs.supported_features : COVER_DEFAULT_FEATURES;
  const acts = [];
  if (f & COVER.OPEN) acts.push("open");
  if (f & COVER.STOP) acts.push("stop");
  if (f & COVER.CLOSE) acts.push("close");
  const pos = typeof attrs.current_position === "number" ? attrs.current_position : null;
  const state = st?.state || "unavailable";
  const open = state !== "closed";
  let icon = open ? "mdi:window-shutter-open" : "mdi:window-shutter";
  if (guarded) icon = open ? "mdi:garage-open" : "mdi:garage";
  else if (devClass === "door") icon = open ? "mdi:door-open" : "mdi:door";
  else if (["blind", "shade", "curtain"].includes(devClass)) icon = open ? "mdi:blinds-open" : "mdi:blinds";
  else if (devClass === "valve") icon = open ? "mdi:valve-open" : "mdi:valve-closed";
  return { domain, guarded, acts, pos, icon,
           showBar: !guarded && (f & COVER.SET_POSITION) !== 0 && pos !== null,
           on: !isUnavailable(st) && state !== "closed" };
}

/** The cover's status line; `armed` is "open" / "close" while a garage door waits for a second tap. */
export function coverStatus(st, armed) {
  if (isUnavailable(st)) return "Unavailable";
  if (armed === "open") return "Tap again to open";
  if (armed === "close") return "Tap again to close";
  const s = { open: "Open", closed: "Closed", opening: "Opening…", closing: "Closing…" }[st.state] || capitalise(st.state);
  const pos = st.attributes?.current_position;
  return typeof pos === "number" ? `${s} · ${Math.round(pos)}%` : s;
}

/**
 * One tap on a cover button. Garage doors and gates need a second tap to open or close.
 * @returns {{armed: string, call: {domain, service}|null}}
 */
export function coverTap(model, act, armed) {
  if (model.guarded && act !== "stop" && armed !== act) return { armed: act, call: null };
  return { armed: "", call: { domain: model.domain, service: `${act}_${model.domain}` } };
}

// ---------- lock (LockTile.qml) ----------

/**
 * One tap on a lock: locking takes one tap; unlocking takes two, and is refused for code locks.
 * @returns {{armed: boolean, hint: boolean, service: "lock"|"unlock"|null}}
 */
export function lockTap(st, armed) {
  if (isUnavailable(st)) return { armed: false, hint: false, service: null };
  if (st.state === "locked" || st.state === "locking") {
    if (st.attributes?.code_format) return { armed: false, hint: true, service: null };
    if (!armed) return { armed: true, hint: false, service: null };
    return { armed: false, hint: false, service: "unlock" };
  }
  return { armed: false, hint: false, service: "lock" };
}

/** The lock's status line. */
export function lockStatus(st, armed, hint) {
  if (isUnavailable(st)) return "Unavailable";
  if (armed) return "Tap again to unlock";
  if (hint) return "Code needed — use the HA app";
  return { locked: "Locked", unlocked: "Unlocked", locking: "Locking…", unlocking: "Unlocking…",
           jammed: "Jammed", open: "Open", opening: "Opening…" }[st.state] || st.state;
}

/** "locked" (green), "jammed" (red) or "open" (amber): the lock's colour. */
export function lockTone(st) {
  if (st?.state === "jammed") return "jammed";
  return st?.state === "locked" || st?.state === "locking" ? "locked" : "open";
}

// ---------- fan / humidifier (FanTile.qml) ----------

/** fan supported_features: SET_SPEED. */
const FAN_SET_SPEED = 1;
/** Below this many percent a dragged fan bar turns the fan off. */
const FAN_OFF_BELOW = 2;

/** @returns {{humid, on, hasBar, pct, level, status}} what a fan or humidifier tile shows */
export function fanModel(entity, st) {
  const attrs = st?.attributes || {};
  const humid = entity.startsWith("humidifier.");
  const on = st?.state === "on";
  const speed = ((attrs.supported_features || 0) & FAN_SET_SPEED) !== 0;
  const hasBar = !isUnavailable(st) && (humid || speed);
  const minH = attrs.min_humidity ?? 0, maxH = attrs.max_humidity ?? PERCENT;
  const pct = humid ? (attrs.humidity ?? 0) : (on ? (attrs.percentage ?? 0) : 0);
  const level = humid ? (maxH > minH ? Math.max(0, Math.min(1, (pct - minH) / (maxH - minH))) : 0) : pct / PERCENT;
  const status = isUnavailable(st) ? "Unavailable"
    : on ? `On${humid || speed ? ` · ${Math.round(pct)}%` : ""}` : "Off";
  return { humid, on, hasBar, pct, level, status, minH, maxH };
}

/** The service call for a fan tap (toggle) or a released bar at `level` (0..1). */
export function fanCall(model, level) {
  if (level === undefined) {
    return model.humid ? { domain: "humidifier", service: model.on ? "turn_off" : "turn_on", data: {} }
      : { domain: "fan", service: "toggle", data: {} };
  }
  if (model.humid) {
    return { domain: "humidifier", service: "set_humidity",
             data: { humidity: Math.round(model.minH + level * (model.maxH - model.minH)) } };
  }
  const p = Math.round(level * PERCENT);
  return p < FAN_OFF_BELOW ? { domain: "fan", service: "turn_off", data: {} }
    : { domain: "fan", service: "set_percentage", data: { percentage: p } };
}

// ---------- sensor / binary sensor (SensorTile.qml) ----------

const OPENINGS = ["door", "window", "opening", "garage_door"];
const ROUND_ABOVE = 100;

/** The reading a sensor tile shows: rounded number and unit, or Open/Closed, Detected/Clear. */
export function sensorValue(st, binary) {
  if (isUnavailable(st)) return "Unavailable";
  const attrs = st.attributes || {};
  if (binary) {
    const active = st.state === "on";
    if (OPENINGS.includes(attrs.device_class)) return active ? "Open" : "Closed";
    return active ? "Detected" : "Clear";
  }
  // Round only a state that is wholly a number: "10:09 PM Today" must not become "10".
  const s = String(st.state).trim();
  const v = /^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(s) ? Number(s) : NaN;
  const shown = Number.isNaN(v) ? st.state : String(Math.abs(v) >= ROUND_ABOVE ? Math.round(v) : Math.round(v * 10) / 10);
  const unit = attrs.unit_of_measurement || "";
  return shown + (unit ? (unit.charAt(0) === "°" || unit === "%" ? "" : " ") + unit : "");
}

// ---------- number (NumberTile.qml) ----------

/** @returns {{domain, min, max, step, box, unit, cur, valid}} */
export function numberModel(entity, st) {
  const a = st?.attributes || {};
  const cur = Number(st?.state);
  return { domain: entity.startsWith("input_number.") ? "input_number" : "number",
           min: a.min !== undefined ? Number(a.min) : 0, max: a.max !== undefined ? Number(a.max) : PERCENT,
           step: a.step ? Number(a.step) : 1, box: a.mode === "box", unit: a.unit_of_measurement || "",
           cur, valid: !isUnavailable(st) && !Number.isNaN(cur) };
}

function decimals(step) {
  const s = String(step), i = s.indexOf(".");
  return i < 0 ? 0 : s.length - i - 1;
}

/** `v` snapped to the number's step and clamped to its range. */
export function numberSnap(m, v) {
  const snapped = Math.max(m.min, Math.min(m.max, m.min + Math.round((v - m.min) / m.step) * m.step));
  return Number(snapped.toFixed(decimals(m.step)));
}

/** `v` as the tile prints it: the step's decimals and the unit. */
export function numberText(m, v) {
  return v.toFixed(decimals(m.step)) + (m.unit ? ` ${m.unit}` : "");
}

// ---------- select (SelectTile.qml) ----------

/** Up to this many options show as chips; more step through with one button. */
const MAX_CHIPS = 4;

/** @returns {{domain, options: string[], chips: boolean}} */
export function selectModel(entity, st) {
  const options = st?.attributes?.options || [];
  return { domain: entity.startsWith("input_select.") ? "input_select" : "select", options,
           chips: options.length > 0 && options.length <= MAX_CHIPS };
}

// ---------- climate (ClimateTile.qml, without the panel's climate controller) ----------

const MODE_NAMES = { heat_cool: "Heat/Cool", heat: "Heat", cool: "Cool", auto: "Auto", dry: "Dry",
                     fan_only: "Fan", off: "Off", heating: "Heating", cooling: "Cooling", idle: "Idle",
                     drying: "Drying", fan: "Fan", preheating: "Preheating" };

/** A temperature to the half degree, or "--". */
function half(v) {
  return Number.isFinite(v) ? String(Math.round(v * 2) / 2) : "--";
}

/**
 * What a thermostat tile shows. `delta` is the not-yet-sent change from the − / + buttons.
 * @returns {{current, action, target, tone, range, step}}
 */
export function climateModel(st, delta = 0) {
  const a = st?.attributes || {};
  const range = !Number.isFinite(a.temperature);
  // fan_only, dry and some heat-only modes have no setpoint at all: nothing to show or change.
  const settable = !range || (Number.isFinite(a.target_temp_low) && Number.isFinite(a.target_temp_high));
  delta = climateClamp(st, delta);
  const mode = st?.state || "";
  const action = a.hvac_action || "";
  let target;
  if (isUnavailable(st)) target = "Unavailable";
  else if (mode === "off") target = "Off";
  else if (!settable) target = "--";
  else if (range) target = `${half(a.target_temp_low + delta)}–${half(a.target_temp_high + delta)}°`;
  else target = `${half(a.temperature + delta)}°`;
  const tone = action === "heating" || (!action && mode === "heat") ? "heat"
    : action === "cooling" || (!action && mode === "cool") ? "cool" : "idle";
  return { current: `${half(a.current_temperature)}°`, action: MODE_NAMES[action || mode] || capitalise(action || mode),
           target, tone, range, settable, step: a.target_temp_step || 1, off: mode === "off" };
}

/**
 * `delta` limited so every setpoint stays inside the device's min_temp..max_temp, as HA requires.
 * Without those attributes the change is not limited.
 */
export function climateClamp(st, delta) {
  const a = st?.attributes || {};
  const points = Number.isFinite(a.temperature) ? [a.temperature]
    : [a.target_temp_low, a.target_temp_high].filter(Number.isFinite);
  if (!points.length) return 0;
  if (Number.isFinite(a.max_temp)) delta = Math.min(delta, a.max_temp - Math.max(...points));
  if (Number.isFinite(a.min_temp)) delta = Math.max(delta, a.min_temp - Math.min(...points));
  return delta;
}

/** The set_temperature data for a pending change of `delta`. */
export function climateSetData(st, delta) {
  const a = st.attributes || {};
  delta = climateClamp(st, delta);
  if (!Number.isFinite(a.temperature)) {
    return { target_temp_low: a.target_temp_low + delta, target_temp_high: a.target_temp_high + delta };
  }
  return { temperature: a.temperature + delta };
}
