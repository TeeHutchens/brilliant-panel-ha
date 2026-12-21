// The dashboard's Settings view and the edit-mode Brilliant switches list (settings-view.js) in a
// real browser, with two fake panels: each dashboard shows its own panel. Run: node --test tests/browser/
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

const dev = (id, name, identifiers, extra = {}) => ({ id, name, name_by_user: null, identifiers, via_device_id: null, ...extra });
const ent = (entity_id, device_id, platform, translation_key = null) => ({ entity_id, device_id, platform, translation_key });

/** Two panels with their kiosk and brilliant-mqtt devices, and two mesh switches. */
const REGISTRY = {
  devices: {
    k1: dev("k1", "Living Room Con Brilliant kiosk", [["brilliant_panel_ha", "b1"]], { name_by_user: "Hallway Panel", via_device_id: "m1" }),
    k2: dev("k2", "Kitchen Panel", [["brilliant_panel_ha", "b2"]], { via_device_id: "m2" }),
    m1: dev("m1", "Brilliant Hallway", [["mqtt", "brilliant_panel_hall"]]),
    v1: dev("v1", "Brilliant Hallway", [["mqtt", "brilliant_panel_hall"]]),
    m2: dev("m2", "Brilliant Kitchen", [["mqtt", "brilliant_panel_kitchen"]]),
    s1: dev("s1", "Porch Light", [["mqtt", "brilliant_mesh_aa"]]),
    s2: dev("s2", "Backyard Light", [["mqtt", "brilliant_mesh_bb"]]),
  },
  entities: Object.fromEntries([
    ent("switch.hall_screensaver", "k1", "brilliant_panel_ha", "screensaver"),
    ent("number.hall_after", "k1", "brilliant_panel_ha", "screensaver_after"),
    ent("number.hall_secs", "k1", "brilliant_panel_ha", "photo_secs"),
    ent("number.hall_level", "k1", "brilliant_panel_ha", "photo_level"),
    ent("switch.hall_weather", "k1", "brilliant_panel_ha", "screensaver_weather"),
    ent("button.hall_sync", "k1", "brilliant_panel_ha", "sync_photos"),
    ent("sensor.hall_privacy", "k1", "brilliant_panel_ha", "privacy"),
    ent("switch.kitchen_screensaver", "k2", "brilliant_panel_ha", "screensaver"),
    ent("light.hallway_overhead", "m1", "mqtt"),
    ent("light.kitchen_overhead", "m2", "mqtt"),
    ent("switch.hall_voice", "v1", "brilliant_mqtt", "voice_enabled"),
    ent("light.porch", "s1", "mqtt"),
    ent("light.backyard", "s2", "mqtt"),
  ].map((e) => [e.entity_id, e])),
};

const STATES = {
  "switch.hall_screensaver": ["on", {}],
  "number.hall_after": ["5", { min: 1, max: 60, step: 1 }],
  "number.hall_secs": ["15", { min: 5, max: 600, step: 1 }],
  "number.hall_level": ["7", { min: 0, max: 15, step: 1 }],
  "switch.hall_weather": ["on", {}],
  "button.hall_sync": ["unknown", {}],
  "sensor.hall_privacy": ["mic_and_camera_locked", {}],
  "switch.kitchen_screensaver": ["off", {}],
  "switch.hall_voice": ["off", {}],
  "light.hallway_overhead": ["on", { friendly_name: "Hallway Overhead" }],
  "light.kitchen_overhead": ["off", { friendly_name: "Kitchen Overhead" }],
  "light.porch": ["off", { friendly_name: "Porch Light" }],
  "light.backyard": ["on", { friendly_name: "backyard Light" }],
};

const TABS = [
  { title: "Living Room", path: "living", type: "custom:brilliant-panel-view", cards: [{ type: "tile", entity: "light.porch" }] },
  { title: "Settings", path: "settings", type: "custom:brilliant-panel-view", cards: [] },
];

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

/**
 * Mount view `index` of TABS on dashboard `urlPath`, with the registry and `extra` states, and
 * return the text of every row of the Settings view (or of the switches list in edit mode).
 */
const open = (urlPath, index, { edit = false, extraStates = {}, subfolders = [] } = {}) => page.evaluate(`(async () => {
  calls.length = 0; window.events = []; window.saved = null;
  if (!window.listening) {
    window.listening = true;
    for (const t of ["hass-more-info", "location-changed"]) document.addEventListener(t, (e) => events.push([t, e.detail, location.pathname]));
  }
  const hass = Object.assign(makeHass(${JSON.stringify({ ...STATES, ...extraStates })}), ${JSON.stringify(REGISTRY)});
  hass.callWS = async () => ({ children: ${JSON.stringify(subfolders)}.map((t) => ({ title: t, can_expand: true })) });
  const views = ${JSON.stringify(TABS)};
  await mount(views[${index}], { edit: ${edit}, index: ${index}, hass,
    lovelace: { urlPath: ${JSON.stringify(urlPath)}, config: { views }, saveConfig: (c) => { window.saved = c; } } });
  await wait(50);
  return rows();
})()`);

const ROWS = `window.rows = () => {
  const v = document.querySelector("brilliant-panel-view").shadowRoot;
  const el = v.querySelector("brilliant-settings") || v.querySelector("brilliant-switches");
  return [...el.shadowRoot.querySelectorAll("h1, .row, .group")].map((r) => r.innerText.replace(/\\s+/g, " ").trim());
};
window.inner = (sel) => { const v = document.querySelector("brilliant-panel-view").shadowRoot;
  return (v.querySelector("brilliant-settings") || v.querySelector("brilliant-switches")).shadowRoot.querySelectorAll(sel); };`;

test("the hallway dashboard's Settings view is bound to the hallway panel", opts, async () => {
  await page.evaluate(ROWS);
  const rows = await open("hallway-panel", 1);
  assert.equal(rows[0], "Hallway Panel settings");
  assert.ok(rows.includes("Wired to this panel Device"));
  assert.ok(rows.some((r) => r.startsWith("Hallway Overhead On · Not on a tab")));
  assert.ok(!rows.some((r) => r.includes("Kitchen Overhead")), "the kitchen panel's own light is not listed");
  assert.ok(rows.some((r) => r.startsWith("Porch Light Off · Living Room")));
  // Tapping the screensaver toggles the hallway panel's own switch, not the kitchen's.
  const r = await page.evaluate(`(() => { [...inner(".row")].find((x) => x.textContent.startsWith("Screensaver")).click(); return calls; })()`);
  assert.deepEqual(r, [["switch", "turn_off", {}, { entity_id: "switch.hall_screensaver" }]]);
});

test("the kitchen dashboard shows the kitchen panel", opts, async () => {
  const rows = await open("kitchen-panel", 1);
  assert.equal(rows[0], "Kitchen Panel settings");
  assert.ok(rows.some((r) => r.startsWith("Kitchen Overhead Off")));
  assert.ok(!rows.some((r) => r.includes("Hallway Overhead")));
});

test("a dashboard named for no panel says how to name it", opts, async () => {
  await open("panel-layout", 1);
  const text = await page.evaluate(`document.querySelector("brilliant-panel-view").shadowRoot.querySelector("brilliant-settings").shadowRoot.textContent`);
  assert.match(text, /No Brilliant panel is named for this dashboard \(panel-layout\)/);
});

test("locks: the microphone shows Locked and Voice is greyed out; the camera shows Blocked", opts, async () => {
  const rows = await open("hallway-panel", 1);
  assert.ok(rows.some((r) => r.startsWith("Microphone Locked off on the panel") && r.endsWith("Locked")));
  assert.ok(rows.includes("Voice assistant Off: microphone locked"));
  assert.ok(rows.some((r) => r.startsWith("Camera Blocked.") && r.endsWith("Blocked")));
  const open2 = await open("hallway-panel", 1, { extraStates: { "sensor.hall_privacy": ["open", {}] } });
  assert.ok(open2.some((r) => r.startsWith("Voice assistant brilliant-mqtt's voice satellite")));
  assert.ok(open2.includes("Microphone Allowed"));
});

test("a light opens its settings, a device button its device page, Open folder the photo folder", opts, async () => {
  await open("hallway-panel", 1, { subfolders: ["Hallway Panel", "Kitchen Panel"] });
  const r = await page.evaluate(`(() => {
    const row = (t) => [...inner(".row")].find((x) => x.textContent.startsWith(t));
    row("Porch Light").click();
    row("Porch Light").querySelector("button").click();
    [...inner("button")].find((b) => b.textContent === "Open folder").click();
    return { events, photos: row("Photos").textContent };
  })()`);
  assert.deepEqual(r.events[0], ["hass-more-info", { entityId: "light.porch", view: "settings" }, r.events[0][2]]);
  assert.equal(r.events[1][2], "/config/devices/device/s1");
  assert.equal(r.events.length, 3, "the device button doesn't also open the light");
  assert.equal(r.events[2][2], "/media-browser/browser/app%2Cmedia-source%3A%2F%2Fmedia_source"
    + "/%2Cmedia-source%3A%2F%2Fmedia_source%2Flocal%2FPanel%20photos"
    + "/%2Cmedia-source%3A%2F%2Fmedia_source%2Flocal%2FPanel%20photos%2FHallway%20Panel");
  assert.match(r.photos, /This panel shows the photos in Panel photos › Hallway Panel/);
  await page.evaluate(`history.pushState(null, "", "/tests/browser/harness.html")`);
});

test("without its own subfolder the Photos row says how to make one, and Sync photos presses the panel's button", opts, async () => {
  const rows = await open("hallway-panel", 1);
  assert.ok(rows.some((r) => r.includes('Every panel shows the photos in Panel photos. For photos on Hallway Panel only, add a folder named "Hallway Panel" in it.')));
  const r = await page.evaluate(`(() => { [...inner("button")].find((b) => b.textContent === "Sync photos").click(); return calls; })()`);
  assert.deepEqual(r, [["button", "press", {}, { entity_id: "button.hall_sync" }]]);
});

test("number rows send one value after quick taps, in the entity's own unit", opts, async () => {
  await open("hallway-panel", 1);
  const r = await page.evaluate(`(async () => {
    const plus = () => [...[...inner(".row")].find((x) => x.textContent.startsWith("Starts after")).querySelectorAll("button")][1];
    plus().click(); plus().click();
    const shown = [...inner(".row")].find((x) => x.textContent.startsWith("Starts after")).querySelector(".v").textContent;
    await wait(1500);
    return { shown, calls };
  })()`);
  assert.equal(r.shown, "7 min");
  assert.deepEqual(r.calls, [["number", "set_value", { value: 7 }, { entity_id: "number.hall_after" }]]);
});

test("the settings view is never drawn as cards, and has no Add card in edit mode", opts, async () => {
  await open("hallway-panel", 1, { edit: true });
  const r = await page.evaluate(`(() => { const v = document.querySelector("brilliant-panel-view").shadowRoot;
    return { add: v.querySelectorAll("ha-button.add").length, list: v.querySelectorAll("brilliant-switches").length }; })()`);
  assert.deepEqual(r, { add: 0, list: 0 });
});

test("edit mode: the switches list shows every Brilliant light, and + Add puts a tile on the open tab", opts, async () => {
  const rows = await open("hallway-panel", 0, { edit: true });
  assert.deepEqual(rows, [
    "Hallway Overhead Not on a tab + Add",
    "backyard Light Not on a tab + Add",
    "Porch Light Living Room Added",
  ]);
  const saved = await page.evaluate(`(() => { [...inner("button")].find((b) => b.textContent === "+ Add").click(); return saved; })()`);
  assert.deepEqual(saved.views[0].cards.at(-1), { type: "tile", entity: "light.hallway_overhead" });
  assert.deepEqual(saved.views[1], TABS[1], "other views are unchanged");
});
