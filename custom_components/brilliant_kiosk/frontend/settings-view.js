// The dashboard's web-only side of a panel, drawn by custom:brilliant-panel-view:
//
//   <brilliant-settings>  the Settings view (a view whose path is "settings"; never a tab on the
//                         panel): the panel's Brilliant lights, its privacy locks and its
//                         screensaver, for what is typed rather than tapped at the wall (names,
//                         icons, photos). The panel's own Settings tab has the wall's half.
//   <brilliant-switches>  in edit mode, beside each tab: every Brilliant light, its state and its
//                         tabs, and "+ Add" to put it on the tab being edited.
//
// Both find their panel from the dashboard's address (settings-logic.js), so each panel's dashboard
// shows that panel's devices and photos.
const version = new URL(import.meta.url).search;
const { brilliantLights, deviceName, findPanel, kioskEntity, mediaFolderUrl, slug, tabsOf, voiceSwitch } =
  await import(new URL(`./settings-logic.js${version}`, import.meta.url).href);
const { itemsOf } = await import(new URL(`./lovelace-layout.js${version}`, import.meta.url).href);

/** The photo folder in My media (the panel's HA_PHOTO_FOLDER); a view may name another (photo_folder:). */
const DEFAULT_PHOTO_FOLDER = "Panel photos";
/** − / + taps on a number are sent once, after this pause (as on the panel). */
const NUMBER_PAUSE_MS = 900;
const LOCAL_MEDIA = "media-source://media_source/local/";

const STYLE = `
  :host { display: block; color: var(--bk-text, #eef0f3); font-family: inherit; }
  h2 { margin: 18px 4px 8px; font-size: 15px; font-weight: 600; color: var(--bk-text-dim, #a3a9b4); }
  h1 { margin: 4px 4px 2px; font-size: 22px; font-weight: 600; }
  .lead { margin: 0 4px 6px; font-size: 13px; color: var(--bk-text-dim, #a3a9b4); }
  .row { display: flex; align-items: center; gap: 12px; padding: 12px 14px; margin-bottom: 8px;
         background: var(--bk-card, #181b21); border: 1px solid var(--bk-border, #232730);
         border-radius: var(--bk-radius, 18px); }
  .row.tap { cursor: pointer; }
  .row.tap:hover { background: var(--bk-card-pressed, #22262e); }
  .row.off { opacity: .5; pointer-events: none; }
  .row ha-icon { --mdc-icon-size: 22px; color: var(--bk-text-dim, #a3a9b4); flex: none; }
  .row.on ha-icon { color: var(--bk-amber, #f5b54a); }
  .text { flex: 1; min-width: 0; }
  .title { font-size: 15px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sub { font-size: 13px; color: var(--bk-text-dim, #a3a9b4); }
  .warn { color: var(--bk-amber, #f5b54a); }
  .badge { font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 99px;
           background: var(--bk-track, #2a2f38); color: var(--bk-text-dim, #a3a9b4); }
  button { font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; border-radius: 99px;
           padding: 6px 14px; border: 1px solid var(--bk-amber, #f5b54a);
           background: var(--bk-amber-soft, #3a2f1b); color: var(--bk-amber, #f5b54a); }
  button.plain { border-color: var(--bk-border, #232730); background: var(--bk-track, #2a2f38);
                 color: var(--bk-text, #eef0f3); }
  button:disabled { opacity: .4; cursor: default; }
  .toggle { width: 44px; height: 26px; border-radius: 13px; background: var(--bk-track, #2a2f38);
            position: relative; flex: none; cursor: pointer; border: 0; padding: 0; }
  .toggle::after { content: ""; position: absolute; top: 3px; left: 3px; width: 20px; height: 20px;
                   border-radius: 50%; background: var(--bk-text, #eef0f3); transition: left .15s; }
  .toggle.on { background: var(--bk-amber, #f5b54a); }
  .toggle.on::after { left: 21px; }
  .step { display: flex; align-items: center; gap: 6px; }
  .step button { padding: 4px 12px; }
  .step .v { min-width: 56px; text-align: center; font-weight: 600; }
  .buttons { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
  .group { margin: 10px 4px 6px; font-size: 13px; color: var(--bk-text-dim, #a3a9b4);
           display: flex; justify-content: space-between; align-items: center; }
`;

/** Fire one of Home Assistant's app events (more-info dialog, navigation). */
function fire(el, type, detail) {
  el.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
}

/** Go to a page of Home Assistant, the way its own links do. */
function navigate(el, path) {
  history.pushState(null, "", path);
  fire(el, "location-changed", { replace: false });
}

/** Element helper: tag, class, text, children. */
function h(tag, cls, text, ...kids) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== undefined && text !== null) el.textContent = text;
  el.append(...kids.filter(Boolean));
  return el;
}

function icon(name) {
  const i = document.createElement("ha-icon");
  i.icon = name;
  return i;
}

/** One settings row: icon, title, status line, and an optional control on the right. */
function row({ ico, title, sub, on = false, off = false, control = null, below = null, onTap = null, warn = false }) {
  const r = h("div", `row${on ? " on" : ""}${off ? " off" : ""}${onTap ? " tap" : ""}`, null,
    icon(ico), h("div", "text", null, h("div", "title", title), sub ? h("div", `sub${warn ? " warn" : ""}`, sub) : null, below),
    control);
  if (onTap) r.addEventListener("click", onTap);
  return r;
}

/** The dashboard's address (its url_path), as Home Assistant gives it to the view. */
export function dashboardPath(lovelace) {
  return lovelace?.urlPath || location.pathname.split("/")[1] || "";
}

/** The Settings view: lights, privacy and screensaver of this dashboard's panel. */
class BrilliantSettings extends HTMLElement {
  constructor() {
    super();
    this._pending = {};      // number entity -> value being tapped up or down, not sent yet
    this._timers = {};
    this._subfolder = null;  // the panel's own photo subfolder in HA, once looked up
  }

  set config(c) { this._config = c || {}; this._render(); }
  set lovelace(l) { this._lovelace = l; this._render(); }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._findSubfolder();
    this._render();
  }

  get _folder() { return this._config?.photo_folder || DEFAULT_PHOTO_FOLDER; }

  /** Ask HA's media browser once whether the panel has its own photo subfolder. */
  async _findSubfolder() {
    const panel = findPanel(this._hass, dashboardPath(this._lovelace));
    if (!panel || !this._hass.callWS) return;
    try {
      const r = await this._hass.callWS({ type: "media_source/browse_media", media_content_id: LOCAL_MEDIA + this._folder });
      const own = (r.children || []).find((c) => c.can_expand && slug(c.title) === slug(deviceName(panel)));
      this._subfolder = own ? own.title : "";
    } catch { this._subfolder = ""; }
    this._render();
  }

  _state(entity) { return entity ? this._hass.states[entity] : undefined; }

  _number(entity, { title, ico, sub, scale = 1, unit = "", off }) {
    const s = this._state(entity);
    if (!s) return null;
    const a = s.attributes || {};
    const shown = (v) => Math.round(Number(v) / scale);
    const value = this._pending[entity] ?? shown(s.state);
    const min = shown(a.min ?? 0), max = shown(a.max ?? 100), step = Math.max(1, shown(a.step ?? 1));
    const bump = (d) => {
      this._pending[entity] = Math.max(min, Math.min(max, value + d * step));
      clearTimeout(this._timers[entity]);
      this._timers[entity] = setTimeout(() => {
        const v = this._pending[entity];
        delete this._pending[entity];
        this._hass.callService("number", "set_value", { value: v * scale }, { entity_id: entity });
      }, NUMBER_PAUSE_MS);
      this._render();
    };
    const minus = h("button", "plain", "−"), plus = h("button", "plain", "+");
    minus.disabled = value <= min; plus.disabled = value >= max;
    minus.addEventListener("click", () => bump(-1));
    plus.addEventListener("click", () => bump(1));
    return row({ ico, title, sub, off, control: h("div", "step", null, minus, h("span", "v", `${value}${unit}`), plus) });
  }

  _toggle(entity, { title, ico, sub, off = false }) {
    const s = this._state(entity);
    if (!s) return null;
    const on = s.state === "on";
    const t = h("button", `toggle${on ? " on" : ""}`);
    t.setAttribute("aria-label", title);
    return row({ ico, title, sub, on, off, control: t,
                 onTap: () => this._hass.callService("switch", on ? "turn_off" : "turn_on", {}, { entity_id: entity }) });
  }

  _render() {
    if (!this._hass || !this._config) return;
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${STYLE}</style>`;
    const panel = findPanel(this._hass, dashboardPath(this._lovelace));
    if (!panel) {
      root.append(h("p", "lead", `No Brilliant panel is named for this dashboard (${dashboardPath(this._lovelace)}). `
        + "Name the panel's device in Home Assistant like the dashboard, e.g. Hallway Panel for hallway-panel."));
      return;
    }
    const name = deviceName(panel);
    root.append(h("h1", "", `${name} settings`),
      h("p", "lead", "Names, icons and photos are changed here. The panel's own Settings tab has the switches you use at the wall."));
    this._lights(root, panel);
    this._privacy(root, panel);
    this._screensaver(root, panel, name);
  }

  _lights(root, panel) {
    root.append(h("h2", "", "Lights"));
    const lights = brilliantLights(this._hass, panel);
    if (!lights.length) {
      root.append(h("p", "lead", "No brilliant-mqtt lights found for this panel."));
      return;
    }
    const config = this._lovelace?.config;
    let group = "";
    for (const l of lights) {
      if (l.group !== group) {
        group = l.group;
        const link = h("button", "plain", "Device");
        link.addEventListener("click", () => navigate(this, `/config/devices/device/${l.device}`));
        root.append(h("div", "group", null, h("span", "", group === "panel" ? "Wired to this panel" : "Mesh switches"),
          group === "panel" ? link : null));
      }
      const tabs = tabsOf(config, l.entity, itemsOf);
      const device = h("button", "plain", "Device");
      device.addEventListener("click", (e) => { e.stopPropagation(); navigate(this, `/config/devices/device/${l.device}`); });
      root.append(row({
        ico: l.on ? "mdi:lightbulb-on" : "mdi:lightbulb-outline", title: l.name, on: l.on,
        sub: `${l.on ? "On" : "Off"} · ${tabs.length ? tabs.join(", ") : "Not on a tab"}`, warn: !tabs.length,
        control: l.group === "mesh" ? device : null,
        // The light's own settings: name, icon, area.
        onTap: () => fire(this, "hass-more-info", { entityId: l.entity, view: "settings" }),
      }));
    }
  }

  _privacy(root, panel) {
    root.append(h("h2", "", "Privacy"));
    const privacy = this._state(kioskEntity(this._hass, panel, "privacy"))?.state || "";
    const mic = privacy.startsWith("mic"), camera = privacy.includes("camera");
    root.append(row({ ico: mic ? "mdi:lock" : "mdi:microphone", title: "Microphone",
      sub: mic ? "Locked off on the panel (ALLOW_MIC=0 in kiosk.env). Nothing here can turn it on."
        : privacy ? "Allowed" : "Unknown", control: mic ? h("span", "badge", "Locked") : null }));
    const voice = voiceSwitch(this._hass, panel);
    if (voice) {
      root.append(mic ? row({ ico: "mdi:microphone-off", title: "Voice assistant", sub: "Off: microphone locked", off: true })
        : this._toggle(voice, { title: "Voice assistant", ico: "mdi:microphone-message", sub: "brilliant-mqtt's voice satellite" }));
    }
    root.append(row({ ico: camera ? "mdi:lock" : "mdi:cctv", title: "Camera",
      sub: camera ? "Blocked. Allowed again only at the panel (Settings tab), unless kiosk.env locks it."
        : privacy ? "Allowed. Block it from the panel's Settings tab." : "Unknown",
      control: camera ? h("span", "badge", "Blocked") : null }));
  }

  _screensaver(root, panel, name) {
    root.append(h("h2", "", "Screensaver"));
    const e = (k) => kioskEntity(this._hass, panel, k);
    const saverOn = this._state(e("screensaver"))?.state === "on";
    const off = !saverOn;
    const own = this._subfolder;
    const where = own ? `${this._folder} › ${own}` : this._folder;
    const open = h("button", "", "Open folder");
    open.addEventListener("click", () => navigate(this, mediaFolderUrl(this._folder, own || "")));
    const sync = h("button", "plain", "Sync photos");
    const syncEntity = e("sync_photos");
    sync.disabled = !syncEntity;
    sync.addEventListener("click", () => this._hass.callService("button", "press", {}, { entity_id: syncEntity }));
    root.append(...[
      this._toggle(e("screensaver"), { title: "Screensaver", ico: "mdi:image-multiple",
        sub: saverOn ? "Your photos when nobody touches the panel" : "Off: the screen only dims" }),
      row({ ico: "mdi:folder-image", title: "Photos",
        sub: own ? `This panel shows the photos in ${where}. Several take turns; one stays up.`
          : `Every panel shows the photos in ${where}. For photos on ${name} only, add a folder named "${name}" in it.`,
        below: h("div", "buttons", null, open, sync) }),
      this._number(e("screensaver_after"), { title: "Starts after", ico: "mdi:timer-outline", sub: "Minutes without a touch",
        scale: 1, unit: " min", off }),
      this._number(e("photo_secs"), { title: "Seconds per photo", ico: "mdi:clock-outline", unit: " s", off }),
      this._number(e("photo_level"), { title: "Brightness", ico: "mdi:brightness-6", sub: "0 to 15", off }),
      this._toggle(e("screensaver_weather"), { title: "Weather", ico: "mdi:weather-partly-cloudy",
        sub: "Clock, weather and rain over the photos", off }),
    ].filter(Boolean));
  }
}

/** In edit mode, beside a tab: every Brilliant light, its tabs, and + Add for this tab. */
class BrilliantSwitches extends HTMLElement {
  set lovelace(l) { this._lovelace = l; this._render(); }
  set viewIndex(i) { this._index = i; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }

  _render() {
    if (!this._hass || !this._lovelace) return;
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${STYLE} .row { padding: 8px 10px; } .title { font-size: 14px; }</style>`;
    root.append(h("h2", "", "Brilliant switches"));
    const panel = findPanel(this._hass, dashboardPath(this._lovelace));
    const lights = brilliantLights(this._hass, panel);
    if (!lights.length) root.append(h("p", "lead", "No brilliant-mqtt lights found."));
    const config = this._lovelace.config;
    const view = config?.views?.[this._index];
    for (const l of lights) {
      const tabs = tabsOf(config, l.entity, itemsOf);
      const here = view ? tabsOf({ views: [view] }, l.entity, itemsOf).length > 0 : false;
      const add = h("button", "", here ? "Added" : "+ Add");
      add.disabled = here || !view;
      add.addEventListener("click", () => this._add(l.entity));
      root.append(row({ ico: l.on ? "mdi:lightbulb-on" : "mdi:lightbulb-outline", title: l.name, on: l.on,
        sub: tabs.length ? tabs.join(", ") : "Not on a tab", warn: !tabs.length, control: add }));
    }
  }

  /** Put a tile for the light on the tab being edited (a light may be on several tabs). */
  _add(entity) {
    const config = this._lovelace.config;
    const views = config.views.map((v, i) => (i === this._index
      ? { ...v, cards: [...(v.cards || []), { type: "tile", entity }] } : v));
    this._lovelace.saveConfig({ ...config, views });
  }
}

if (!customElements.get("brilliant-settings")) customElements.define("brilliant-settings", BrilliantSettings);
if (!customElements.get("brilliant-switches")) customElements.define("brilliant-switches", BrilliantSwitches);
