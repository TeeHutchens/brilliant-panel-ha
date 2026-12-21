// custom_components/brilliant_panel_ha/frontend/view-logic.js: what the HA panel view draws per card.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { planCard, viewIndex } from "../../custom_components/brilliant_panel_ha/frontend/view-logic.js";
import { itemsOf } from "../../custom_components/brilliant_panel_ha/frontend/lovelace-layout.js";

const CTX = { insideTemp: "sensor.inside_temperature", viewTitle: "Living Room" };
const plan = (card) => planCard(card, itemsOf, CTX);

test("every card of the real layout is drawn panel-style", () => {
  const cfg = JSON.parse(readFileSync(new URL("./fixtures/panel-layout.json", import.meta.url), "utf8"));
  for (const card of cfg.views.flatMap((v) => v.sections.flatMap((s) => s.cards))) {
    assert.equal(plan(card).native, false, card.type + " " + (card.entity || card.name || ""));
  }
});

test("light, switch and button tiles become the panel's tiles", () => {
  assert.deepEqual(plan({ type: "tile", entity: "light.lamp", name: "Lamp" }).parts[0],
    { kind: "light", entity: "light.lamp", name: "Lamp", icon: undefined, power: undefined, size: "half" });
  assert.equal(plan({ type: "tile", entity: "switch.fan" }).parts[0].kind, "switch");
  const off = plan({ type: "button", name: "All lights off", tap_action: { action: "perform-action",
    perform_action: "light.turn_off", target: { entity_id: ["light.a"] } } }).parts[0];
  assert.equal(off.kind, "button");
  assert.deepEqual(off.action, { domain: "light", service: "turn_off", data: null, target: ["light.a"] });
});

test("the weather card is the header and the inside sensor joins it", () => {
  assert.equal(plan({ type: "weather-forecast", entity: "weather.home" }).parts[0].kind, "header");
  assert.equal(plan({ type: "tile", entity: "sensor.inside_temperature" }).parts[0].kind, "hidden");
});

test("a heading that repeats the tab name is hidden, as on the panel", () => {
  assert.equal(plan({ type: "heading", heading: "Living Room" }).parts[0].kind, "hidden");
  assert.equal(plan({ type: "heading", heading: "Lights" }).parts[0].kind, "heading");
});

test("cards the panel draws differently or not at all stay Home Assistant's own", () => {
  assert.deepEqual(plan({ type: "media-control", entity: "media_player.tv" }), { native: true, panelSkips: false, parts: [] });
  assert.equal(plan({ type: "picture-entity", entity: "camera.door" }).native, true);
  assert.deepEqual(plan({ type: "markdown", content: "x" }), { native: true, panelSkips: true, parts: [] });
  assert.equal(plan({ type: "entities", entities: ["light.a", "camera.b"] }).native, true);
  assert.equal(plan({ type: "entities", entities: ["light.a", "switch.b"] }).parts.length, 2);
});

test("viewIndex reads the view's number from Home Assistant's path", () => {
  assert.equal(viewIndex(["views", 2]), 2);
  assert.equal(viewIndex([1]), 1);
  assert.equal(viewIndex(undefined), 0);
});

test("every other kind of device gets the panel's own tile, at the panel's size", () => {
  const kinds = { "cover.blind": "cover", "valve.water": "cover", "lock.door": "lock", "fan.ceiling": "fan",
    "humidifier.bed": "fan", "sensor.power": "sensor", "binary_sensor.door": "binary", "number.level": "number",
    "input_number.t": "number", "select.mode": "select", "input_select.m": "select", "climate.home": "climate" };
  for (const [entity, kind] of Object.entries(kinds)) {
    const p = plan({ type: "tile", entity });
    assert.equal(p.native, false, entity);
    assert.equal(p.parts[0].kind, kind, entity);
  }
  // The panel's default widths, and grid_options.columns overriding them (native/LovelaceLayout.js sizeOf).
  assert.equal(plan({ type: "tile", entity: "sensor.power" }).parts[0].size, "third");
  assert.equal(plan({ type: "tile", entity: "lock.door" }).parts[0].size, "quarter");
  assert.equal(plan({ type: "tile", entity: "switch.fan" }).parts[0].size, "half");
  assert.equal(plan({ type: "tile", entity: "switch.fan", grid_options: { columns: 12 } }).parts[0].size, "full");
  assert.equal(plan({ type: "heading", heading: "Lights" }).parts[0].size, "full");
});
