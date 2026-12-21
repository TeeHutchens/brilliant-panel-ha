// Tests for the Brilliant light card's decisions (custom_components/brilliant_panel_ha/frontend/light-logic.js).
// Run: node --test tests/js/
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  INTENT_MS, levelAt, dragLevel, isDrag, isTap, isDimmable, effective, tapAction, levelAction, edgeBehindText,
} from "../../custom_components/brilliant_panel_ha/frontend/light-logic.js";

const NOW = 1_000_000;
const light = (state, attributes = {}) => ({ state, attributes });

test("levelAt clamps the finger position to 0..1", () => {
  assert.equal(levelAt(-5, 200), 0);
  assert.equal(levelAt(100, 200), 0.5);
  assert.equal(levelAt(250, 200), 1);
});

test("dragLevel moves from the level the drag started at, not to the finger", () => {
  assert.equal(dragLevel(0.8, -20, 200), 0.7);
  assert.equal(dragLevel(0.8, 0, 200), 0.8);
  assert.equal(dragLevel(0.2, 50, 200), 0.45);
});

test("dragLevel clamps to 0..1", () => {
  assert.equal(dragLevel(0.9, 100, 200), 1);
  assert.equal(dragLevel(0.1, -100, 200), 0);
});

test("isDrag needs a clearly sideways move past the threshold", () => {
  assert.equal(isDrag(17, 0), true);
  assert.equal(isDrag(-17, 8), true);
  assert.equal(isDrag(12, 0), false);
});

test("isDrag leaves a diagonal or vertical swipe to the page", () => {
  assert.equal(isDrag(20, 12), false);
  assert.equal(isDrag(9, 20), false);
});

test("isTap only counts a touch that stayed put", () => {
  assert.equal(isTap(0, 0), true);
  assert.equal(isTap(3, -4), true);
  assert.equal(isTap(0, 30), false);   // a vertical swipe scrolls; it must not switch the light
  assert.equal(isTap(30, 0), false);   // a sideways move on a light that cannot dim
});

test("isDimmable is false for on/off-only lights", () => {
  assert.equal(isDimmable(light("on", { supported_color_modes: ["onoff"] })), false);
  assert.equal(isDimmable(light("on", { supported_color_modes: ["brightness"] })), true);
  assert.equal(isDimmable(light("on", { supported_color_modes: ["onoff", "color_temp"] })), true);
  assert.equal(isDimmable(undefined), false);
});

test("effective reads a confirmed state and brightness", () => {
  assert.deepEqual(effective(light("on", { brightness: 128 }), null, null, NOW),
    { on: true, level: 128 / 255, unavailable: false });
  assert.deepEqual(effective(light("on"), null, null, NOW), { on: true, level: 1, unavailable: false });
  assert.deepEqual(effective(light("off"), null, null, NOW), { on: false, level: 0, unavailable: false });
});

test("effective trusts the card's own recent command while HA reads unknown", () => {
  const intent = { on: true, level: 0.4, at: NOW - 1000 };
  assert.deepEqual(effective(light("unknown"), intent, null, NOW), { on: true, level: 0.4, unavailable: false });
});

test("effective falls back to the last confirmed state once the command is old", () => {
  const stale = { on: true, level: 0.4, at: NOW - INTENT_MS - 1 };
  assert.deepEqual(effective(light("unknown"), stale, { on: false, level: 0 }, NOW),
    { on: false, level: 0, unavailable: false });
});

test("effective reads unknown with nothing to go on as unavailable", () => {
  assert.equal(effective(light("unknown"), null, null, NOW).unavailable, true);
  assert.equal(effective(light("unavailable"), null, { on: true, level: 1 }, NOW).unavailable, true);
  assert.equal(effective(undefined, null, null, NOW).unavailable, true);
});

test("tapAction switches the light explicitly, not with toggle", () => {
  const on = { on: true, level: 1, unavailable: false };
  const off = { on: false, level: 0, unavailable: false };
  assert.deepEqual(tapAction({ entity: "light.x", eff: on }),
    { domain: "light", service: "turn_off", entity_id: "light.x" });
  assert.deepEqual(tapAction({ entity: "light.x", eff: off }),
    { domain: "light", service: "turn_on", entity_id: "light.x" });
});

test("tapAction turns the power switch on for an unreachable light", () => {
  const gone = { on: false, level: 0, unavailable: true };
  assert.deepEqual(tapAction({ entity: "light.x", power: "switch.p", powerState: "off", eff: gone }),
    { domain: "homeassistant", service: "turn_on", entity_id: "switch.p" });
});

test("tapAction does nothing for an unavailable light it cannot help", () => {
  const gone = { on: false, level: 0, unavailable: true };
  assert.equal(tapAction({ entity: "light.x", power: "switch.p", powerState: "on", eff: gone }), null);
  assert.equal(tapAction({ entity: "light.x", eff: gone }), null);
});

test("levelAction switches off at the far left and sets a percentage otherwise", () => {
  assert.deepEqual(levelAction("light.x", 0.01), { domain: "light", service: "turn_off", entity_id: "light.x" });
  assert.deepEqual(levelAction("light.x", 0.5),
    { domain: "light", service: "turn_on", entity_id: "light.x", data: { brightness_pct: 50 } });
});

test("edgeBehindText is true while the bright edge passes under the name", () => {
  // name spans x 14..80 (left margin 14, 66 px of text)
  assert.equal(edgeBehindText(40, 14, 80), true);
  assert.equal(edgeBehindText(14, 14, 80), true);
});

test("edgeBehindText leaves a little room either side of the name", () => {
  assert.equal(edgeBehindText(86, 14, 80), true);
  assert.equal(edgeBehindText(120, 14, 80), false);
  assert.equal(edgeBehindText(4, 14, 80), false);
});
