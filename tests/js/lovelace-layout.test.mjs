// native/LovelaceLayout.js: every card on a dashboard reaches the panel or is reported as skipped.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

/** Loads the QML JS library (a plain script with `.pragma library`) and returns its convert(). */
function loadConvert() {
  const url = new URL("../../native/LovelaceLayout.js", import.meta.url);
  const src = readFileSync(url, "utf8").replace(".pragma library", "");
  return new Function(`${src}\nreturn convert;`)();
}

const convert = loadConvert();
const NAME = (e) => e;
const view = (cards) => ({ views: [{ title: "T", path: "t", type: "sections", sections: [{ type: "grid", cards }] }] });
const items = (layout) => layout.pages[0].sections.flatMap((s) => s.items || []);

test("a real two-tab lights layout keeps every card", () => {
  const cfg = JSON.parse(readFileSync(new URL("./fixtures/panel-layout.json", import.meta.url), "utf8"));
  const cards = cfg.views.flatMap((v) => v.sections.flatMap((s) => s.cards));
  const layout = convert(cfg, NAME);
  assert.deepEqual(layout.skipped, []);
  assert.equal(layout.weather, "weather.forecast_home");
  assert.equal(layout.insideTemp, "sensor.inside_temperature");
  const tiles = layout.pages.flatMap((p) => p.sections.flatMap((s) => s.items || []));
  const entities = cards.filter((c) => c.type === "tile").map((c) => c.entity);
  // Every tile shows up, except the inside temperature, which joins the header.
  assert.deepEqual(tiles.filter((t) => t.entity).map((t) => t.entity),
    entities.filter((e) => e !== "sensor.inside_temperature"));
  assert.equal(tiles.filter((t) => t.type === "scene").length, 1); // All lights off
});

test("a conditional card shows its inner card, and a switch condition powers the light", () => {
  const layout = convert(view([{ type: "conditional",
    conditions: [{ condition: "state", entity: "switch.wall", state: "on" }],
    card: { type: "tile", entity: "light.bulbs", name: "Bulbs" } }]), NAME);
  assert.deepEqual(items(layout).map((i) => [i.entity, i.power]), [["light.bulbs", "switch.wall"]]);
  assert.deepEqual(layout.skipped, []);
});

test("brilliant-light-card keeps its power switch", () => {
  const layout = convert(view([{ type: "custom:brilliant-light-card", entity: "light.lamp", power: "switch.wall" }]), NAME);
  assert.equal(items(layout)[0].power, "switch.wall");
});

test("brilliant-header-card becomes the header with its inside temperature", () => {
  const layout = convert(view([{ type: "custom:brilliant-header-card", entity: "weather.home", inside: "sensor.in" }]), NAME);
  assert.equal(layout.weather, "weather.home");
  assert.equal(layout.insideTemp, "sensor.in");
  assert.equal(layout.pages[0].sections[0].type, "hero");
});

test("cards the panel can't draw are listed, not silently lost", () => {
  const layout = convert(view([{ type: "markdown", content: "hi" }, { type: "tile", entity: "light.a" },
    { type: "vertical-stack", cards: [{ type: "area", area: "kitchen" }] }]), NAME);
  assert.deepEqual(layout.skipped, ["markdown", "area"]);
  assert.equal(items(layout).length, 1);
});

test("the browser copy for the HA panel view matches the panel's file", () => {
  const native = readFileSync(new URL("../../native/LovelaceLayout.js", import.meta.url), "utf8");
  const web = readFileSync(new URL("../../custom_components/brilliant_panel_ha/frontend/lovelace-layout.js", import.meta.url), "utf8");
  const body = web.split("\n").slice(2, -2).join("\n");   // drop the 2 header lines and the export line
  assert.equal(body.trimEnd(), native.replace(/^\.pragma library$/m, "").trimEnd());
});

test("a plain card list (the HA panel view) keeps the inside sensor in the header", () => {
  const layout = convert({ views: [{ title: "T", type: "custom:brilliant-panel-view", cards: [
    { type: "weather-forecast", entity: "weather.home" }, { type: "tile", entity: "sensor.in" },
    { type: "tile", entity: "light.a" }] }] }, NAME);
  assert.equal(layout.insideTemp, "sensor.in");
  assert.deepEqual(items(layout).map((i) => i.entity), ["light.a"]);
});

test("a view whose path is screensaver is no tab, and its weather card picks the screensaver's weather", () => {
  const layout = convert({ views: [
    { title: "Home", path: "home", cards: [{ type: "weather-forecast", entity: "weather.home" }, { type: "tile", entity: "light.a" }] },
    { title: "Screensaver", path: "screensaver", cards: [{ type: "weather-forecast", entity: "weather.cabin" },
      { type: "tile", entity: "switch.panel_screensaver" }] },
  ] }, NAME);
  assert.deepEqual(layout.pages.map((p) => p.title), ["Home"]);
  assert.equal(layout.weather, "weather.home");
  assert.equal(layout.screensaverWeather, "weather.cabin");
  assert.equal(convert({ views: [{ title: "Home", cards: [] }] }, NAME).screensaverWeather, "");
});

test("a view whose path is settings is no tab (the dashboard's Settings view, web only)", () => {
  const layout = convert({ views: [
    { title: "Home", path: "home", cards: [{ type: "tile", entity: "light.a" }] },
    { title: "Settings", path: "settings", type: "custom:brilliant-panel-view", cards: [] },
  ] }, NAME);
  assert.deepEqual(layout.pages.map((p) => p.title), ["Home"]);
  assert.deepEqual(layout.skipped, []);
});
