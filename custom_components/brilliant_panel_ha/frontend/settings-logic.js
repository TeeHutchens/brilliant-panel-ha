// Which panel a dashboard belongs to, and what its Settings view and Brilliant switches list show.
// One dashboard per panel: its web address is the panel's name as a slug ("Hallway Panel" ->
// hallway-panel), the same rule the panel uses to find its own photo subfolder
// (kiosk/ha-kiosk-photos.py) from LAYOUT_DASHBOARD.
//
// Everything is read from Home Assistant's registries as the frontend has them: hass.devices
// (id, name, name_by_user, identifiers, via_device_id) and hass.entities (entity_id, device_id,
// platform, translation_key). Entities are found by what they are, never by entity id, so a
// renamed panel keeps working.

const KIOSK_DOMAIN = "brilliant_panel_ha";
const MQTT_DOMAIN = "mqtt";
const BRILLIANT_MQTT = "brilliant_mqtt";
const PANEL_PREFIX = "brilliant_panel_";   // brilliant-mqtt's device for one panel
const MESH_PREFIX = "brilliant_mesh_";     // brilliant-mqtt's device for one mesh switch
const VOICE_KEY = "voice_enabled";         // brilliant-mqtt's Voice satellite switch
const NO_TAB_PATHS = new Set(["settings", "screensaver"]);
const MEDIA_ROOT = "app,media-source://media_source";
const LOCAL_MEDIA = "media-source://media_source/local/";

/**
 * A name as a dashboard web address: lower case, anything else between words becomes one "-".
 * @param {string} name
 * @returns {string}
 */
export function slug(name) {
  return String(name || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

/** The name a device shows in Home Assistant (the user's own, if they renamed it). */
export const deviceName = (d) => d.name_by_user || d.name || "";

const hasIdentifier = (d, domain, prefix = "") =>
  (d.identifiers || []).some(([dom, id]) => dom === domain && String(id).startsWith(prefix));

/**
 * The panel (its brilliant_panel_ha device) a dashboard belongs to: the one whose name is the
 * dashboard's address; in a one-panel home, that panel whatever the dashboard is called.
 * @param {object} hass
 * @param {string} urlPath the dashboard's address, e.g. "hallway-panel"
 * @returns {object|null} the device, or null when no panel matches
 */
export function findPanel(hass, urlPath) {
  const panels = Object.values(hass.devices || {}).filter((d) => hasIdentifier(d, KIOSK_DOMAIN));
  return panels.find((d) => slug(deviceName(d)) === urlPath) || (panels.length === 1 ? panels[0] : null);
}

/**
 * One of the panel's own integration entities by its kind (translation key), e.g. "screensaver".
 * @returns {string} the entity id, or "" when the panel has none
 */
export function kioskEntity(hass, panel, key) {
  const e = Object.values(hass.entities || {}).find((x) => x.device_id === panel?.id && x.translation_key === key);
  return e ? e.entity_id : "";
}

/**
 * The panel's brilliant-mqtt devices: the one our device links to (via_device_id), or in a
 * one-panel home the only brilliant-mqtt panel device; plus every device that shares its
 * identifier (brilliant-mqtt's integration device, which holds the voice switch).
 * @returns {object[]}
 */
export function panelDevices(hass, panel) {
  const all = Object.values(hass.devices || {});
  let main = panel?.via_device_id ? hass.devices[panel.via_device_id] : null;
  if (!main) {
    const panels = all.filter((d) => hasIdentifier(d, MQTT_DOMAIN, PANEL_PREFIX));
    const ids = new Set(panels.map((d) => JSON.stringify(d.identifiers)));
    main = ids.size === 1 ? panels[0] : null;
  }
  if (!main) return [];
  const key = JSON.stringify(main.identifiers);
  return all.filter((d) => d.id === main.id || JSON.stringify(d.identifiers) === key);
}

/** The panel's brilliant-mqtt Voice satellite switch ("" when it has none). */
export function voiceSwitch(hass, panel) {
  const ids = new Set(panelDevices(hass, panel).map((d) => d.id));
  const e = Object.values(hass.entities || {}).find((x) => ids.has(x.device_id)
    && x.platform === BRILLIANT_MQTT && x.translation_key === VOICE_KEY);
  return e ? e.entity_id : "";
}

/**
 * Every Brilliant light this panel can show: its own wired loads (group "panel") first, then every
 * mesh switch in the house (group "mesh"), each sorted by name.
 * @returns {{entity: string, device: string, group: string, name: string, on: boolean}[]}
 */
export function brilliantLights(hass, panel) {
  const own = new Set(panelDevices(hass, panel).map((d) => d.id));
  const mesh = new Set(Object.values(hass.devices || {}).filter((d) => hasIdentifier(d, MQTT_DOMAIN, MESH_PREFIX)).map((d) => d.id));
  const lights = Object.values(hass.entities || {})
    .filter((e) => e.entity_id.startsWith("light.") && (own.has(e.device_id) || mesh.has(e.device_id)))
    .map((e) => {
      const s = hass.states?.[e.entity_id];
      return { entity: e.entity_id, device: e.device_id, group: own.has(e.device_id) ? "panel" : "mesh",
               name: s?.attributes?.friendly_name || e.entity_id, on: s?.state === "on" };
    });
  const order = (l) => (l.group === "panel" ? "0" : "1") + l.name.toLowerCase();
  return lights.sort((a, b) => order(a).localeCompare(order(b)));
}

/**
 * The titles of the dashboard's tabs that show an entity (the Settings and Screensaver views are
 * no tabs).
 * @param {object} config the dashboard's config ({views})
 * @param {string} entity
 * @param {(card: object, skipped: string[]) => object[]} itemsOf the panel's card -> items rule
 * @returns {string[]}
 */
export function tabsOf(config, entity, itemsOf) {
  return (config?.views || [])
    .filter((v) => !NO_TAB_PATHS.has(String(v.path || "").toLowerCase()))
    .filter((v) => [...(v.cards || []), ...(v.sections || []).flatMap((s) => s.cards || [])]
      .some((c) => itemsOf(c, []).some((it) => it.entity === entity)))
    .map((v) => v.title || v.path || "");
}

/**
 * The media browser opened at a folder of My media, and at its subfolder when one is given, in the
 * URL form Home Assistant's own media browser uses.
 * @param {string} folder e.g. "Panel photos"
 * @param {string} [subfolder] e.g. "Hallway Panel"
 * @returns {string}
 */
export function mediaFolderUrl(folder, subfolder = "") {
  const path = [folder, subfolder].filter(Boolean);
  const parts = [MEDIA_ROOT, ...path.map((_, i) => "," + LOCAL_MEDIA + path.slice(0, i + 1).join("/"))];
  return "/media-browser/browser/" + parts.map(encodeURIComponent).join("/");
}
