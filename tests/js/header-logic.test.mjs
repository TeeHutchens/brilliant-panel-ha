// Tests for the Brilliant header card's decisions (custom_components/brilliant_panel_ha/frontend/header-logic.js).
// Run: node --test tests/js/
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  clockText, dateText, condText, condIcon, skyPhase, skyColors, todayHigh,
} from "../../custom_components/brilliant_panel_ha/frontend/header-logic.js";

test("clockText is the 12-hour time without AM/PM, like the panel", () => {
  assert.equal(clockText(new Date(2026, 11, 10, 1, 49)), "1:49");
  assert.equal(clockText(new Date(2026, 11, 10, 13, 5)), "1:05");
  assert.equal(clockText(new Date(2026, 11, 10, 0, 0)), "12:00");
});

test("dateText is weekday, month and day", () => {
  assert.equal(dateText(new Date(2026, 11, 10)), "Thursday, December 10");
});

test("condText names the panel's short labels and capitalises the rest", () => {
  assert.equal(condText("partlycloudy"), "Partly cloudy");
  assert.equal(condText("clear-night"), "Clear");
  assert.equal(condText("cloudy"), "Cloudy");
  assert.equal(condText(""), "");
});

test("condIcon maps conditions to mdi icons, cloudy when unknown", () => {
  assert.equal(condIcon("sunny"), "mdi:weather-sunny");
  assert.equal(condIcon("partlycloudy"), "mdi:weather-partly-cloudy");
  assert.equal(condIcon("nonsense"), "mdi:weather-cloudy");
});

test("skyPhase follows the sun's elevation like Sky.qml", () => {
  assert.equal(skyPhase(undefined), "day");
  assert.equal(skyPhase({ state: "below_horizon", attributes: { elevation: -20 } }), "night");
  assert.equal(skyPhase({ state: "above_horizon", attributes: { elevation: 2, rising: true } }), "dawn");
  assert.equal(skyPhase({ state: "above_horizon", attributes: { elevation: 2, rising: false } }), "dusk");
  assert.equal(skyPhase({ state: "above_horizon", attributes: { elevation: 30 } }), "day");
});

test("skyColors uses the panel's palette for the condition and phase", () => {
  const night = { state: "below_horizon", attributes: { elevation: -20 } };
  assert.deepEqual(skyColors("cloudy", night), ["#0d1119", "#232b38"]);
  assert.deepEqual(skyColors("sunny", { state: "above_horizon", attributes: { elevation: 40 } }), ["#164a7d", "#2a6aa3"]);
  assert.deepEqual(skyColors("rainy", night), ["#0a0e14", "#1b2430"]);
});

test("todayHigh is the first daily forecast's temperature, rounded", () => {
  assert.equal(todayHigh([{ temperature: 65.6 }, { temperature: 49 }]), 66);
  assert.equal(todayHigh([]), null);
  assert.equal(todayHigh(undefined), null);
});
