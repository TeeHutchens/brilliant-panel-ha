// custom:brilliant-panel-view in a real browser (headless Chrome): what Home Assistant shows for the
// panel's layout dashboard, and what tapping it does. Run: node --test tests/browser/
// Skipped when no Chrome is found ($CHROME_PATH to point at one).
import { after, before, test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

import { findChrome, launch } from "./chrome.mjs";

const ROOT = fileURLToPath(new URL("../..", import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json" };
const chrome = findChrome();
const opts = { skip: chrome ? false : "no Chrome found (set CHROME_PATH)" };

/** Living Room states from the real house: two lights on at 50 %, the rest off, air filter on. */
const STATES = {
  "weather.forecast_home": ["partlycloudy", { temperature: 42 }],
  "sensor.inside_temperature": ["71.1", { unit_of_measurement: "°F" }],
  "sun.sun": ["above_horizon", {}],
  "switch.living_room_living_room_light": ["on", {}],
  "light.couch_overhead": ["off", { supported_color_modes: ["brightness"] }],
  "light.fan_lights": ["on", { brightness: 128, supported_color_modes: ["brightness"] }],
  "light.lamp": ["on", { brightness: 128, supported_color_modes: ["brightness"] }],
  "light.upstairs_hallway_stairs_lights": ["off", { supported_color_modes: ["brightness"] }],
  "light.living_room_hallway_overhead": ["off", { supported_color_modes: ["brightness"] }],
  "light.porch_porch_light": ["off", { supported_color_modes: ["brightness"] }],
  "switch.air_filter": ["on", { friendly_name: "Air filter" }],
};

let server, page;

before(async () => {
  if (!chrome) return;
  server = createServer(async (req, res) => {
    const path = normalize(decodeURIComponent(new URL(req.url, "http://x").pathname));
    try {
      const body = await readFile(join(ROOT, path));
      res.writeHead(200, { "content-type": TYPES[extname(path)] || "application/octet-stream" });
      res.end(body);
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  page = await launch(chrome);
  await page.goto(`http://127.0.0.1:${server.address().port}/tests/browser/harness.html`);
});

after(async () => {
  server?.close();
  await page?.close();
});

/** Mount view `index` of the real layout with STATES (plus `extra` cards and states) and list what it shows. */
const show = (index = 0, { edit = false, extraCards = [], extraStates = {}, pathToo = true } = {}) => page.evaluate(`(async () => {
  calls.length = 0;
  const v = (await views())[${index}];
  v.cards.push(...${JSON.stringify(extraCards)});
  await mount(v, { edit: ${edit}, index: ${index}, pathToo: ${pathToo}, hass: makeHass(${JSON.stringify({ ...STATES, ...extraStates })}) });
  return shown();
})()`);

test("Living Room shows the panel's tiles, in the panel's order", opts, async () => {
  assert.deepEqual(await show(0), [
    "header-card",
    "panel-button:All lights off",
    "light-card:Couch", "light-card:Fan Lights", "light-card:Lamp",
    "light-card:Stairs", "light-card:Hallway", "light-card:Porch",
    "panel-switch:Air filter",
  ]);
});

test("the inside sensor and a heading that repeats the tab name are left out, as on the panel", opts, async () => {
  const shown = await show(0);
  assert.ok(!shown.some((s) => s.includes("Inside") || s.startsWith("heading:")));
  // The header still gets the inside sensor.
  assert.equal(await page.evaluate(`document.querySelector("brilliant-panel-view").shadowRoot
    .querySelector("brilliant-header-card")._config.inside`), "sensor.inside_temperature");
});

test("cards the panel can't draw, and cameras and media, stay Home Assistant's own, in place", opts, async () => {
  const shown = await show(0, { extraCards: [{ type: "media-control", entity: "media_player.tv" },
    { type: "picture-entity", entity: "camera.door" }, { type: "markdown", content: "Hi" }] });
  assert.deepEqual(shown.slice(-3), ["ha:media-control", "ha:picture-entity", "ha:markdown"]);
});

test("a new heading card shows as the panel's heading", opts, async () => {
  const shown = await show(0, { extraCards: [{ type: "heading", heading: "Outside" }] });
  assert.equal(shown.at(-1), "heading:Outside");
});

test("lights show their level and the slider notch sits on the fill's edge", opts, async () => {
  await show(0);
  const r = await page.evaluate(`(() => {
    const lamp = tile("Lamp").shadowRoot, couch = tile("Couch").shadowRoot;
    const card = lamp.querySelector("ha-card").getBoundingClientRect();
    const notch = lamp.querySelector(".notch").getBoundingClientRect();
    return { lamp: lamp.querySelector(".state").textContent, couch: couch.querySelector(".state").textContent,
             notchAt: (notch.left + notch.width / 2 - card.left) / card.width,
             couchNotch: getComputedStyle(couch.querySelector(".notch")).visibility };
  })()`);
  assert.equal(r.lamp, "50%");
  assert.equal(r.couch, "Off");
  assert.ok(Math.abs(r.notchAt - 0.5) < 0.03, `notch at ${r.notchAt}`);
  assert.equal(r.couchNotch, "hidden");
});

test("tapping the air filter toggles it; an unavailable switch says so and does nothing", opts, async () => {
  await show(0);
  assert.deepEqual(await page.evaluate(`(() => { tile("Air filter").shadowRoot.querySelector("ha-card").click(); return calls; })()`),
    [["homeassistant", "toggle", { entity_id: "switch.air_filter" }, null]]);
  await show(0, { extraStates: { "switch.air_filter": ["unavailable", {}] } });
  const r = await page.evaluate(`(() => { const s = tile("Air filter").shadowRoot;
    s.querySelector("ha-card").click();
    return { calls, sub: s.querySelector(".sub").hidden ? "" : s.querySelector(".sub").textContent,
             toggle: s.querySelector(".toggle").hidden }; })()`);
  assert.deepEqual(r, { calls: [], sub: "Unavailable", toggle: true });
});

test("All lights off turns off exactly the lights the dashboard lists", opts, async () => {
  await show(0);
  assert.deepEqual(await page.evaluate(`(() => { tile("All lights off").shadowRoot.querySelector("ha-card").click(); return calls; })()`),
    [["light", "turn_off", {}, { entity_id: ["light.couch_overhead", "light.fan_lights", "light.lamp",
      "light.upstairs_hallway_stairs_lights", "light.living_room_hallway_overhead"] }]]);
});

test("a state change in Home Assistant redraws the tile", opts, async () => {
  await show(0);
  const r = await page.evaluate(`(() => {
    const v = document.querySelector("brilliant-panel-view");
    const h = makeHass(${JSON.stringify(STATES)});
    h.states["light.couch_overhead"] = { entity_id: "light.couch_overhead", state: "on",
      attributes: { brightness: 255, supported_color_modes: ["brightness"] } };
    v.hass = h;
    return tile("Couch").shadowRoot.querySelector(".state").textContent;
  })()`);
  assert.equal(r, "100%");
});

test("the view picks up hass from the app when Home Assistant doesn't hand it one", opts, async () => {
  const r = await page.evaluate(`(async () => {
    const v = (await views())[1];
    await mount(v, { index: 1 });
    const app = document.querySelector("home-assistant") || document.body.appendChild(document.createElement("home-assistant"));
    app.hass = makeHass({ "light.kitchen_table": ["on", { brightness: 255, supported_color_modes: ["brightness"] }] });
    await new Promise((r) => setTimeout(r, 1200));
    return tile("Kitchen table").shadowRoot.querySelector(".state").textContent;
  })()`);
  assert.equal(r, "100%");
});

test("edit mode: every card has HA's edit wrapper with its own card path, notes explain what the panel leaves out, Add card asks HA", opts, async () => {
  const shown = await show(0, { edit: true, extraCards: [{ type: "markdown", content: "Hi" }] });
  assert.ok(shown.includes("note:Shown in the header as the inside temperature"));
  assert.ok(shown.includes("note:Same as the tab name, so the panel leaves it out"));
  assert.ok(shown.includes("note:The panel can't draw this card; it shows only here."));
  assert.equal(shown.at(-1), "button:Add card");
  const r = await page.evaluate(`(() => {
    const root = document.querySelector("brilliant-panel-view").shadowRoot;
    const paths = [...root.querySelectorAll("hui-card-edit-mode")].map((o) => o.path.join("."));
    let added = false;
    document.addEventListener("ll-create-card", () => { added = true; }, { once: true });
    root.querySelector("ha-button.add").click();
    return { paths, added, cards: (document.querySelector("brilliant-panel-view")._config.cards.length) };
  })()`);
  assert.deepEqual(r.paths, Array.from({ length: r.cards }, (_, i) => `0.${i}`));
  assert.equal(r.added, true);
});

test("outside edit mode there are no notes, options or Add card", opts, async () => {
  const shown = await show(0);
  assert.ok(!shown.some((s) => s.startsWith("note:") || s.startsWith("button:")));
  assert.equal(await page.evaluate(`document.querySelector("brilliant-panel-view").shadowRoot.querySelectorAll("hui-card-edit-mode").length`), 0);
});

test("edit mode on the second view edits that view's cards", opts, async () => {
  await show(1, { edit: true });
  const paths = await page.evaluate(`[...document.querySelector("brilliant-panel-view").shadowRoot
    .querySelectorAll("hui-card-edit-mode")].map((o) => o.path.join("."))`);
  assert.deepEqual(paths, ["1.0", "1.1", "1.2", "1.3", "1.4"]);
});

/** Every other kind of device, as tiles on a view of their own, with states to show. */
const DEVICES = {
  "cover.blind": ["open", { friendly_name: "Blind", supported_features: 15, current_position: 40, device_class: "blind" }],
  "cover.garage": ["closed", { friendly_name: "Garage", supported_features: 3, device_class: "garage" }],
  "lock.front": ["locked", { friendly_name: "Front door" }],
  "fan.ceiling": ["on", { friendly_name: "Ceiling fan", supported_features: 1, percentage: 66 }],
  "sensor.power": ["1234.5", { friendly_name: "Power", unit_of_measurement: "W" }],
  "binary_sensor.door": ["on", { friendly_name: "Back door", device_class: "door" }],
  "number.level": ["2", { friendly_name: "Level", min: 0, max: 10, step: 1, mode: "box" }],
  "select.mode": ["Eco", { friendly_name: "Mode", options: ["Eco", "Comfort", "Boost"] }],
  "climate.home": ["heat", { friendly_name: "Thermostat", current_temperature: 68, temperature: 70, hvac_action: "heating" }],
  "switch.half": ["on", { friendly_name: "Half switch" }],
  "switch.full": ["on", { friendly_name: "Full switch" }],
  "sensor.a": ["1", { friendly_name: "Third A" }], "sensor.b": ["2", { friendly_name: "Third B" }],
  "sensor.c": ["3", { friendly_name: "Third C" }],
};
const deviceView = { title: "Devices", type: "custom:brilliant-panel-view", cards: [
  ...Object.keys(DEVICES).filter((e) => !e.startsWith("switch.full")).map((entity) => ({ type: "tile", entity })),
  { type: "tile", entity: "switch.full", grid_options: { columns: 12 } },
] };

/** Mount the device view (in place of the user's layout) and run `body` in the page. */
const devices = (body) => page.evaluate(`(async () => {
  calls.length = 0;
  await mount(${JSON.stringify(deviceView)}, { hass: makeHass(${JSON.stringify(DEVICES)}) });
  ${body}
})()`);

test("every kind of device gets the panel's tile, with the panel's status line", opts, async () => {
  const r = await devices(`return Object.fromEntries(["Blind", "Garage", "Front door", "Ceiling fan", "Power",
    "Back door", "Level", "Mode", "Thermostat"].map((n) => [n, [tile(n).tagName.toLowerCase(), measure(n).sub]]));`);
  assert.deepEqual(r, {
    Blind: ["brilliant-panel-cover", "Open · 40%"], Garage: ["brilliant-panel-cover", "Closed"],
    "Front door": ["brilliant-panel-lock", "Locked"], "Ceiling fan": ["brilliant-panel-fan", "On · 66%"],
    Power: ["brilliant-panel-sensor", "1235 W"], "Back door": ["brilliant-panel-sensor", "Open"],
    Level: ["brilliant-panel-number", "2"], Mode: ["brilliant-panel-select", "Eco"],
    Thermostat: ["brilliant-panel-climate", "→ 70°"],
  });
});

test("tiles take the panel's widths: half, third, quarter and full share rows as on the panel", opts, async () => {
  const r = await devices(`return Object.fromEntries(["Half switch", "Full switch", "Third A", "Front door", "Blind"]
    .map((n) => [n, measure(n).w]));`);
  // The panel's content is 340 px; a 10 px gap between tiles in a row.
  assert.deepEqual(r, { "Half switch": 165, "Full switch": 340, "Third A": 107, "Front door": 78, Blind: 165 });
  // Three thirds sit on one row.
  const tops = await page.evaluate(`["Third A", "Third B", "Third C"].map((n) => Math.round(tile(n).getBoundingClientRect().top))`);
  assert.equal(new Set(tops).size, 1);
});

test("a wide switch has the toggle; a half-width one shows On/Off like the panel's narrow switch", opts, async () => {
  const r = await devices(`const vis = (n) => getComputedStyle(tile(n).shadowRoot.querySelector(".toggle")).display !== "none";
    return { full: [vis("Full switch"), measure("Full switch").sub], half: [vis("Half switch"), measure("Half switch").sub] };`);
  assert.equal(r.full[0], true);
  assert.equal(r.half[0], false);
  assert.equal(r.half[1], "On");
});

test("cover buttons open, stop and close; a garage door needs a second tap", opts, async () => {
  const r = await devices(`const btn = (n, a) => tile(n).shadowRoot.querySelector('[data-act="' + a + '"]');
    btn("Blind", "close").click();
    btn("Garage", "open").click();
    const first = [...calls], armed = measure("Garage").sub;
    btn("Garage", "open").click();
    return { first, armed, calls };`);
  assert.deepEqual(r.first, [["cover", "close_cover", { entity_id: "cover.blind" }, null]]);
  assert.equal(r.armed, "Tap again to open");
  assert.deepEqual(r.calls.at(-1), ["cover", "open_cover", { entity_id: "cover.garage" }, null]);
});

test("a lock unlocks only on the second tap", opts, async () => {
  const r = await devices(`const card = tile("Front door").shadowRoot.querySelector("ha-card");
    card.click(); const after1 = [calls.length, measure("Front door").sub];
    card.click(); return { after1, calls };`);
  assert.deepEqual(r.after1, [0, "Tap again to unlock"]);
  assert.deepEqual(r.calls, [["lock", "unlock", { entity_id: "lock.front" }, null]]);
});

test("a fan toggles on tap and sets its speed from a drag on the bar", opts, async () => {
  const r = await devices(`const s = tile("Ceiling fan").shadowRoot;
    s.querySelector("ha-card").click();
    const bar = s.querySelector(".bar"), b = bar.getBoundingClientRect(), y = b.top + b.height / 2;
    const ev = (type, x) => bar.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, pointerId: 7, bubbles: true }));
    ev("pointerdown", b.left + 10); ev("pointermove", b.left + b.width * 0.25); ev("pointerup", b.left + b.width * 0.25);
    return calls;`);
  assert.deepEqual(r, [["fan", "toggle", { entity_id: "fan.ceiling" }, null],
    ["fan", "set_percentage", { percentage: 25, entity_id: "fan.ceiling" }, null]]);
});

test("number − / + taps are gathered and sent once; a select chip picks its option", opts, async () => {
  const r = await devices(`const n = tile("Level").shadowRoot;
    n.querySelector('[data-d="1"]').click(); n.querySelector('[data-d="1"]').click();
    const shown = measure("Level").sub, before = calls.length;
    await wait(1000);
    [...tile("Mode").shadowRoot.querySelectorAll(".chips .btn")].find((b) => b.textContent === "Boost").click();
    return { shown, before, calls, picked: measure("Mode").sub };`);
  assert.equal(r.shown, "4");
  assert.equal(r.before, 0);
  assert.deepEqual(r.calls, [["number", "set_value", { value: 4, entity_id: "number.level" }, null],
    ["select", "select_option", { option: "Boost", entity_id: "select.mode" }, null]]);
  assert.equal(r.picked, "Boost");
});

test("thermostat + raises the target and sends it after a pause", opts, async () => {
  const r = await devices(`const s = tile("Thermostat").shadowRoot;
    s.querySelector('[data-d="1"]').click();
    const shown = s.querySelector(".target").textContent;
    await wait(1000);
    return { shown, calls };`);
  assert.equal(r.shown, "→ 71°");
  assert.deepEqual(r.calls, [["climate", "set_temperature", { temperature: 71, entity_id: "climate.home" }, null]]);
});

test("sensors don't react to taps", opts, async () => {
  const r = await devices(`tile("Power").shadowRoot.querySelector("ha-card").click(); return calls;`);
  assert.deepEqual(r, []);
});

test("a card of several tiles keeps each tile's width (an entities card of two half switches shares a row)", opts, async () => {
  const r = await page.evaluate(`(async () => {
    await mount({ title: "E", cards: [{ type: "entities", entities: ["switch.a", "switch.b"] }] },
      { hass: makeHass({ "switch.a": ["on", { friendly_name: "A" }], "switch.b": ["off", { friendly_name: "B" }] }) });
    return ["A", "B"].map((n) => { const b = tile(n).getBoundingClientRect(); return [Math.round(b.width), Math.round(b.top)]; });
  })()`);
  assert.deepEqual(r.map((x) => x[0]), [165, 165]);
  assert.equal(r[0][1], r[1][1]);
});

test("the header takes the panel's own layout at the panel's width: date under the clock, then the weather line", opts, async () => {
  await show(0);
  const r = await page.evaluate(`(() => {
    const h = document.querySelector("brilliant-panel-view").shadowRoot.querySelector("brilliant-header-card").shadowRoot;
    const at = (s) => h.querySelector(s).getBoundingClientRect();
    return { dateBelowClock: at(".date").top > at(".clock").top + at(".clock").height / 2,
             condUnderDate: Math.abs(at(".cond").left - at(".date").left) < 2 && at(".cond").top > at(".date").top,
             insideBesideCond: Math.abs(at(".inside").top - at(".cond").top) < 2,
             tempOnClockRow: at(".temp").top < at(".date").top
               && at(".temp").left > (at("ha-card").left + at("ha-card").right) / 2 };
  })()`);
  assert.deepEqual(r, { dateBelowClock: true, condUnderDate: true, insideBesideCond: true, tempOnClockRow: true });
});

test("edit mode uses the view's index when Home Assistant gives no path (older versions)", opts, async () => {
  await show(1, { edit: true, pathToo: false });
  const paths = await page.evaluate(`[...document.querySelector("brilliant-panel-view").shadowRoot
    .querySelectorAll("hui-card-edit-mode")].map((o) => o.path.join("."))`);
  assert.deepEqual(paths, ["1.0", "1.1", "1.2", "1.3", "1.4"]);
});

test("the screensaver view says what it is and draws its settings as tiles", opts, async () => {
  const r = await page.evaluate(`(async () => {
    await mount({ title: "Screensaver", path: "screensaver", type: "custom:brilliant-panel-view",
      cards: [{ type: "tile", entity: "switch.half" }] }, { hass: makeHass({ "switch.half": ["on", { friendly_name: "Screensaver" }] }) });
    const root = document.querySelector("brilliant-panel-view").shadowRoot;
    return { note: root.querySelector(".note")?.textContent || "", tiles: root.querySelectorAll("brilliant-panel-switch").length };
  })()`);
  assert.match(r.note, /screensaver settings/);
  assert.equal(r.tiles, 1);
});
