// custom_components/brilliant_panel_ha/frontend/settings-logic.js: which panel a dashboard belongs to,
// and what its Settings view and Brilliant switches list show. Two fake panels, as a two-panel home.
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  brilliantLights, findPanel, kioskEntity, mediaFolderUrl, panelDevices, slug, tabsOf, voiceSwitch,
} from "../../custom_components/brilliant_panel_ha/frontend/settings-logic.js";
import { itemsOf } from "../../custom_components/brilliant_panel_ha/frontend/lovelace-layout.js";

const dev = (id, name, identifiers, extra = {}) => ({ id, name, name_by_user: null, identifiers, via_device_id: null, ...extra });
const ent = (entity_id, device_id, platform, translation_key = null) => ({ entity_id, device_id, platform, translation_key });

/** Two panels (hallway, kitchen), each with its kiosk device and brilliant-mqtt devices, plus two mesh switches. */
const HASS = {
  devices: {
    k1: dev("k1", "Living Room Con Brilliant kiosk", [["brilliant_panel_ha", "brilliant_1"]], { name_by_user: "Hallway Panel", via_device_id: "m1" }),
    k2: dev("k2", "Kitchen Panel", [["brilliant_panel_ha", "brilliant_2"]], { via_device_id: "m2" }),
    m1: dev("m1", "Brilliant Hallway", [["mqtt", "brilliant_panel_hall"]]),
    b1: dev("b1", "Brilliant Hallway", [["mqtt", "brilliant_panel_hall"]]),
    m2: dev("m2", "Brilliant Kitchen", [["mqtt", "brilliant_panel_kitchen"]]),
    b2: dev("b2", "Brilliant Kitchen", [["mqtt", "brilliant_panel_kitchen"]]),
    s1: dev("s1", "Porch Light", [["mqtt", "brilliant_mesh_aa"]]),
    s2: dev("s2", "Backyard Light", [["mqtt", "brilliant_mesh_bb"]]),
    x: dev("x", "Some bulb", [["hue", "1"]]),
  },
  entities: {
    "switch.hall_screensaver": ent("switch.hall_screensaver", "k1", "brilliant_panel_ha", "screensaver"),
    "switch.kitchen_screensaver": ent("switch.kitchen_screensaver", "k2", "brilliant_panel_ha", "screensaver"),
    "sensor.hall_privacy": ent("sensor.hall_privacy", "k1", "brilliant_panel_ha", "privacy"),
    "light.hallway_overhead": ent("light.hallway_overhead", "m1", "mqtt"),
    "sensor.hallway_power": ent("sensor.hallway_power", "m1", "mqtt"),
    "light.kitchen_overhead": ent("light.kitchen_overhead", "m2", "mqtt"),
    "switch.hall_voice": ent("switch.hall_voice", "b1", "brilliant_mqtt", "voice_enabled"),
    "switch.kitchen_voice": ent("switch.kitchen_voice", "b2", "brilliant_mqtt", "voice_enabled"),
    "light.porch": ent("light.porch", "s1", "mqtt"),
    "light.backyard": ent("light.backyard", "s2", "mqtt"),
    "light.hue": ent("light.hue", "x", "hue"),
  },
  states: {
    "light.hallway_overhead": { state: "on", attributes: { friendly_name: "Hallway Overhead" } },
    "light.kitchen_overhead": { state: "off", attributes: { friendly_name: "Kitchen Overhead" } },
    "light.porch": { state: "off", attributes: { friendly_name: "Porch Light" } },
    "light.backyard": { state: "on", attributes: { friendly_name: "backyard Light" } },
  },
};

test("slug is the dashboard web address rule, the same as the panel's photo folder rule", () => {
  assert.equal(slug("Hallway Panel"), "hallway-panel");
  assert.equal(slug("  Sam's  Kitchen! "), "sam-s-kitchen");
});

test("a dashboard belongs to the panel whose (renamed) device name is its address", () => {
  assert.equal(findPanel(HASS, "hallway-panel").id, "k1");
  assert.equal(findPanel(HASS, "kitchen-panel").id, "k2");
});

test("with two panels a dashboard named for neither has no panel; with one panel it is that one", () => {
  assert.equal(findPanel(HASS, "panel-layout"), null);
  const one = { ...HASS, devices: { k1: HASS.devices.k1, m1: HASS.devices.m1 } };
  assert.equal(findPanel(one, "panel-layout").id, "k1");
  assert.equal(findPanel({ devices: {}, entities: {} }, "panel-layout"), null);
});

test("the panel's own entities are found by what they are, not by entity id", () => {
  assert.equal(kioskEntity(HASS, findPanel(HASS, "hallway-panel"), "screensaver"), "switch.hall_screensaver");
  assert.equal(kioskEntity(HASS, findPanel(HASS, "kitchen-panel"), "screensaver"), "switch.kitchen_screensaver");
  assert.equal(kioskEntity(HASS, findPanel(HASS, "kitchen-panel"), "privacy"), "");
});

test("each panel gets its own brilliant-mqtt devices and voice switch", () => {
  const hall = panelDevices(HASS, findPanel(HASS, "hallway-panel"));
  assert.deepEqual(hall.map((d) => d.id).sort(), ["b1", "m1"]);
  assert.equal(voiceSwitch(HASS, findPanel(HASS, "hallway-panel")), "switch.hall_voice");
  assert.equal(voiceSwitch(HASS, findPanel(HASS, "kitchen-panel")), "switch.kitchen_voice");
});

test("without a via link, the only brilliant-mqtt panel device is used; with two it is not guessed", () => {
  const unlinked = (h) => ({ ...h, devices: { ...h.devices, k1: { ...h.devices.k1, via_device_id: null } } });
  assert.deepEqual(panelDevices(unlinked(HASS), unlinked(HASS).devices.k1), []);
  const one = unlinked({ ...HASS, devices: { k1: HASS.devices.k1, m1: HASS.devices.m1, b1: HASS.devices.b1 } });
  assert.deepEqual(panelDevices(one, one.devices.k1).map((d) => d.id).sort(), ["b1", "m1"]);
});

test("Brilliant lights: the panel's wired ones first, then every mesh switch; other lights are left out", () => {
  const lights = brilliantLights(HASS, findPanel(HASS, "hallway-panel"));
  assert.deepEqual(lights.map((l) => [l.entity, l.group, l.device, l.name, l.on]), [
    ["light.hallway_overhead", "panel", "m1", "Hallway Overhead", true],
    ["light.backyard", "mesh", "s2", "backyard Light", true],
    ["light.porch", "mesh", "s1", "Porch Light", false],
  ]);
});

test("tabsOf names every tab a light is on, and none for the settings or screensaver views", () => {
  const config = { views: [
    { title: "Living Room", path: "living", cards: [{ type: "tile", entity: "light.porch" }] },
    { title: "Kitchen", path: "kitchen", cards: [{ type: "entities", entities: ["light.porch", "light.backyard"] }] },
    { title: "Settings", path: "settings", cards: [{ type: "tile", entity: "light.backyard" }] },
    { title: "Screensaver", path: "screensaver", cards: [{ type: "tile", entity: "light.backyard" }] },
  ] };
  assert.deepEqual(tabsOf(config, "light.porch", itemsOf), ["Living Room", "Kitchen"]);
  assert.deepEqual(tabsOf(config, "light.backyard", itemsOf), ["Kitchen"]);
  assert.deepEqual(tabsOf(config, "light.hallway_overhead", itemsOf), []);
});

test("the media browser opens straight at a folder, its subfolder when there is one (HA's own URL form)", () => {
  const root = "/media-browser/browser/app%2Cmedia-source%3A%2F%2Fmedia_source";
  assert.equal(mediaFolderUrl("Panel photos"), `${root}/%2Cmedia-source%3A%2F%2Fmedia_source%2Flocal%2FPanel%20photos`);
  assert.equal(mediaFolderUrl("Panel photos", "Hallway Panel"),
    `${root}/%2Cmedia-source%3A%2F%2Fmedia_source%2Flocal%2FPanel%20photos`
    + "/%2Cmedia-source%3A%2F%2Fmedia_source%2Flocal%2FPanel%20photos%2FHallway%20Panel");
});
