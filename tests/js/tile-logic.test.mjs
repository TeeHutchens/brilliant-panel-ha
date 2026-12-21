// custom_components/brilliant_panel_ha/frontend/tile-logic.js: what the panel-style tiles say and do,
// checked against the panel's own tiles (native/*Tile.qml).
import { test } from "node:test";
import assert from "node:assert/strict";

import * as L from "../../custom_components/brilliant_panel_ha/frontend/tile-logic.js";

const st = (state, attributes = {}) => ({ state, attributes });

test("covers: buttons from supported_features, a bar only with a position, garage doors guarded", () => {
  const blind = L.coverModel("cover.blind", st("open", { supported_features: 15, current_position: 40, device_class: "blind" }));
  assert.deepEqual(blind.acts, ["open", "stop", "close"]);
  assert.equal(blind.showBar, true);
  assert.equal(blind.icon, "mdi:blinds-open");
  assert.equal(L.coverStatus(st("open", { current_position: 40 }), ""), "Open · 40%");
  // No supported_features: open, stop, close so the tile stays usable; no position, no bar.
  const plain = L.coverModel("cover.x", st("closed"));
  assert.deepEqual(plain.acts, ["open", "stop", "close"]);
  assert.equal(plain.showBar, false);
  assert.equal(plain.on, false);
  const garage = L.coverModel("cover.garage", st("closed", { device_class: "garage", supported_features: 15, current_position: 0 }));
  assert.equal(garage.showBar, false);
  assert.deepEqual(L.coverTap(garage, "open", ""), { armed: "open", call: null });
  assert.deepEqual(L.coverTap(garage, "open", "open"), { armed: "", call: { domain: "cover", service: "open_cover" } });
  assert.deepEqual(L.coverTap(garage, "stop", ""), { armed: "", call: { domain: "cover", service: "stop_cover" } });
  assert.equal(L.coverStatus(st("closed"), "open"), "Tap again to open");
  assert.equal(L.coverModel("valve.water", st("open")).domain, "valve");
  assert.equal(L.coverStatus(undefined, ""), "Unavailable");
});

test("locks: one tap locks, two taps unlock, code locks are refused", () => {
  assert.deepEqual(L.lockTap(st("unlocked"), false), { armed: false, hint: false, service: "lock" });
  assert.deepEqual(L.lockTap(st("locked"), false), { armed: true, hint: false, service: null });
  assert.deepEqual(L.lockTap(st("locked"), true), { armed: false, hint: false, service: "unlock" });
  assert.deepEqual(L.lockTap(st("locked", { code_format: "^\\d{4}$" }), false), { armed: false, hint: true, service: null });
  assert.equal(L.lockTap(st("unavailable"), false).service, null);
  assert.equal(L.lockStatus(st("locked"), true, false), "Tap again to unlock");
  assert.equal(L.lockStatus(st("locked"), false, true), "Code needed — use the HA app");
  assert.equal(L.lockStatus(st("jammed"), false, false), "Jammed");
  assert.equal(L.lockTone(st("jammed")), "jammed");
  assert.equal(L.lockTone(st("locking")), "locked");
  assert.equal(L.lockTone(st("unlocked")), "open");
});

test("fans: toggle on tap, speed bar only with SET_SPEED, near zero turns off", () => {
  const fan = L.fanModel("fan.ceiling", st("on", { supported_features: 1, percentage: 66 }));
  assert.equal(fan.hasBar, true);
  assert.equal(fan.status, "On · 66%");
  assert.deepEqual(L.fanCall(fan), { domain: "fan", service: "toggle", data: {} });
  assert.deepEqual(L.fanCall(fan, 0.5), { domain: "fan", service: "set_percentage", data: { percentage: 50 } });
  assert.deepEqual(L.fanCall(fan, 0.01), { domain: "fan", service: "turn_off", data: {} });
  const simple = L.fanModel("fan.vent", st("off"));
  assert.equal(simple.hasBar, false);
  assert.equal(simple.status, "Off");
  const humid = L.fanModel("humidifier.bed", st("on", { humidity: 50, min_humidity: 30, max_humidity: 70 }));
  assert.equal(humid.level, 0.5);
  assert.deepEqual(L.fanCall(humid, 1), { domain: "humidifier", service: "set_humidity", data: { humidity: 70 } });
  assert.deepEqual(L.fanCall(humid), { domain: "humidifier", service: "turn_off", data: {} });
});

test("sensors: numbers rounded with their unit, openings and motion in words", () => {
  assert.equal(L.sensorValue(st("21.456", { unit_of_measurement: "°C" }), false), "21.5°C");
  assert.equal(L.sensorValue(st("1234.5", { unit_of_measurement: "W" }), false), "1235 W");
  assert.equal(L.sensorValue(st("55", { unit_of_measurement: "%" }), false), "55%");
  assert.equal(L.sensorValue(st("10:09 PM Today"), false), "10:09 PM Today");
  assert.equal(L.sensorValue(st("on", { device_class: "door" }), true), "Open");
  assert.equal(L.sensorValue(st("off", { device_class: "door" }), true), "Closed");
  assert.equal(L.sensorValue(st("on", { device_class: "motion" }), true), "Detected");
  assert.equal(L.sensorValue(st("unknown"), false), "Unavailable");
});

test("numbers: snapped to the step, clamped to the range, printed with the unit", () => {
  const m = L.numberModel("number.level", st("2.5", { min: 0, max: 5, step: 0.5, unit_of_measurement: "h" }));
  assert.equal(m.valid, true);
  assert.equal(L.numberSnap(m, 2.7), 2.5);
  assert.equal(L.numberSnap(m, 9), 5);
  assert.equal(L.numberText(m, 3), "3.0 h");
  assert.equal(L.numberModel("input_number.t", st("x")).valid, false);
  assert.equal(L.numberModel("input_number.t", st("1", { mode: "box" })).box, true);
});

test("selects: chips for up to four options", () => {
  assert.equal(L.selectModel("select.m", st("a", { options: ["a", "b", "c", "d"] })).chips, true);
  assert.equal(L.selectModel("select.m", st("a", { options: ["a", "b", "c", "d", "e"] })).chips, false);
  assert.equal(L.selectModel("input_select.m", st("a")).domain, "input_select");
});

test("thermostats: reading, target with the pending change, heat and cool colours", () => {
  const heat = L.climateModel(st("heat", { current_temperature: 68.24, temperature: 70, hvac_action: "heating" }), 1);
  assert.deepEqual([heat.current, heat.target, heat.action, heat.tone], ["68°", "71°", "Heating", "heat"]);
  const range = L.climateModel(st("heat_cool", { target_temp_low: 68, target_temp_high: 74 }));
  assert.equal(range.target, "68–74°");
  assert.equal(L.climateModel(st("off", { temperature: 70 })).target, "Off");
  assert.deepEqual(L.climateSetData(st("heat", { temperature: 70 }), 1.5), { temperature: 71.5 });
  assert.deepEqual(L.climateSetData(st("heat_cool", { target_temp_low: 68, target_temp_high: 74 }), -1),
    { target_temp_low: 67, target_temp_high: 73 });
});

test("sizes map to the panel's 12-column grid", () => {
  assert.deepEqual(L.SPAN, { full: 12, half: 6, third: 4, quarter: 3 });
});

test("thermostats with no setpoint (fan only, dry) show -- and can't be changed", () => {
  const m = L.climateModel(st("fan_only", { current_temperature: 70, temperature: null }), 2);
  assert.equal(m.target, "--");
  assert.equal(m.settable, false);
  assert.ok(!m.target.includes("NaN"));
});

test("thermostat changes stay inside the device's min_temp..max_temp", () => {
  const a = { temperature: 29, min_temp: 7, max_temp: 30 };
  assert.equal(L.climateModel(st("heat", a), 3).target, "30°");
  assert.deepEqual(L.climateSetData(st("heat", a), 3), { temperature: 30 });
  assert.deepEqual(L.climateSetData(st("heat", a), -40), { temperature: 7 });
  const r = { target_temp_low: 60, target_temp_high: 84, min_temp: 50, max_temp: 85 };
  assert.deepEqual(L.climateSetData(st("heat_cool", r), 3), { target_temp_low: 61, target_temp_high: 85 });
  assert.equal(L.climateClamp(st("heat", { temperature: 20 }), 5), 5);
});
