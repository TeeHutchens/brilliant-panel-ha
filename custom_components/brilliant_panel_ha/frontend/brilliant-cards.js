// Brilliant dashboard cards for Home Assistant, loaded on every dashboard by the Brilliant Panel HA
// integration (custom:brilliant-header-card is described at its class). custom:brilliant-light-card is native/LightFillTile.qml for the browser and phone app:
// the whole card is the brightness slider (a tap switches the light, a sideways drag sets the
// level), filled amber up to the level with a bright edge. Colours come from the "Brilliant kiosk"
// theme's --bk-* variables, with the same values as fallbacks.
//
//   type: custom:brilliant-light-card
//   entity: light.couch_overhead
//   name: Couch                 # optional, else the entity's name
//   icon: mdi:ceiling-light     # optional, else a bulb
//   power: switch.living_room   # optional: the switch that powers the bulbs (see tapAction)
// The logic module is loaded with this file's own "?v=" so a new release never pairs with a
// cached older copy of it.
const version = new URL(import.meta.url).search;
const {
  HOLD_MS, INTENT_MS, dragLevel, edgeBehindText, effective, isDimmable, isDrag, isTap, levelAction, tapAction,
} = await import(new URL(`./light-logic.js${version}`, import.meta.url).href);
const {
  clockText, condIcon, condText, dateText, skyColors, todayHigh,
} = await import(new URL(`./header-logic.js${version}`, import.meta.url).href);

// The panel's font, served beside this file: registered once for the whole page so the
// "Brilliant kiosk" theme's 'Open Sans' works on phones and browsers that don't have it installed.
const FONT_FAMILY = "Open Sans";
if (![...document.fonts].some((f) => f.family.replace(/["']/g, "") === FONT_FAMILY)) {
  const face = new FontFace(FONT_FAMILY, `url(${new URL(`./fonts/OpenSans.ttf${version}`, import.meta.url).href})`,
    { weight: "300 800", stretch: "75% 100%" });
  document.fonts.add(face);
  face.load().catch(() => {});   // missing file: the theme falls back to Roboto
}

const LIGHT_DOMAIN = "light.";
const PERCENT = 100;

const STYLE = `
  :host { display: block; height: 100%; }   /* fill the section slot (getGridOptions rows) */
  ha-card {
    display: block; position: relative; overflow: hidden; height: 100%; min-height: 72px; box-sizing: border-box;
    border-radius: var(--bk-radius, 18px); background: var(--bk-card, #181b21);
    border: 1px solid var(--bk-border, #232730); box-shadow: none;
    touch-action: pan-y; user-select: none; -webkit-user-select: none; cursor: pointer;
  }
  ha-card.on { border-color: var(--bk-lit-border, #3b3222); }
  ha-card.pending { border-color: var(--bk-amber, #f5b54a); }
  ha-card.pressed:not(.dragging) { background: var(--bk-card-pressed, #22262e); }
  ha-card.unavailable { cursor: default; }
  .fill { position: absolute; inset: 0 auto 0 0; overflow: hidden; pointer-events: none; }
  .fill::before {
    content: ""; position: absolute; inset: 0; width: var(--card-width, 100%);
    border-radius: var(--bk-radius, 18px);
    background: linear-gradient(90deg, var(--bk-fill-from, #f5b54a33), var(--bk-fill-to, #f5b54a4d));
  }
  .glow {
    position: absolute; top: 0; bottom: 0; width: 22px; pointer-events: none;
    background: linear-gradient(90deg, var(--bk-glow, #ffc45c73), transparent);
  }
  .edge { position: absolute; top: 0; bottom: 0; width: 3px; pointer-events: none;
          background: var(--bk-filament, #ffc45c); }
  /* The slider track along the bottom, with a notch on the fill's edge (native/LightFillTile.qml). */
  .track { position: absolute; left: 14px; right: 14px; bottom: 11px; height: 3px; border-radius: 2px;
           background: var(--bk-track-line, #eef0f32e); pointer-events: none; }
  .notch { position: absolute; top: -6px; width: 6px; height: 14px; border-radius: 3px;
           background: var(--bk-filament, #ffc45c); visibility: hidden; }
  ha-card.on .notch, ha-card.dragging .notch { visibility: visible; }
  .row { position: absolute; inset: 0 14px 3px 14px; display: flex; align-items: center; gap: 10px;
         pointer-events: none; }
  .text { flex: 1; min-width: 0; }
  .name { font-size: 19px; font-weight: 600; color: var(--bk-text, #eef0f3); width: fit-content; max-width: 100%;
          white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .behind { opacity: 0.3; }   /* the bright edge passing under the name: dim it so the name stays readable */
  .state { font-size: 14px; color: var(--bk-text-dim, #a3a9b4); }
  .on .state, .dragging .state { color: var(--bk-amber, #f5b54a); }
  ha-icon { --mdc-icon-size: 26px; color: var(--bk-text-dim, #a3a9b4); }
  .on ha-icon { color: var(--bk-amber, #f5b54a); }
  [hidden] { display: none !important; }
`;

/** Light tile: tap toggles, sideways drag dims (see light-logic.js for every decision). */
class BrilliantLightCard extends HTMLElement {
  /** @param {object} config the card's YAML */
  setConfig(config) {
    if (!config?.entity || !String(config.entity).startsWith(LIGHT_DOMAIN)) {
      throw new Error("brilliant-light-card needs a light entity (entity: light.…)");
    }
    this._config = config;
    this._intent = null;   // {on, level, at}: this card's last command
    this._seen = null;     // {on, level}: last on/off state HA confirmed
    this._hold = null;     // {level, until}: a released drag, shown until HA reports it
    this._build();
  }

  /** HA sets this on every state change anywhere; re-render only when our entities changed. */
  set hass(hass) {
    this._hass = hass;
    const st = hass.states[this._config.entity];
    const power = this._config.power ? hass.states[this._config.power] : undefined;
    if (st === this._st && power === this._power) return;
    if (st !== this._st) this._onState(st);
    this._st = st;
    this._power = power;
    this._render();
  }

  getCardSize() { return 2; }
  // Two section rows (2 x 56 px + gap); one row is shorter than the tile and it spills over the next card.
  getGridOptions() { return { columns: 12, rows: 2, min_rows: 2 }; }

  /** Remember what HA confirmed, and stop trusting our own command once it has. */
  _onState(st) {
    if (st?.state !== "on" && st?.state !== "off") return;
    this._seen = effective(st, null, null, Date.now());
    this._intent = null;
    this._pending = false;
    this._hold = null;
  }

  _build() {
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${STYLE}</style>
      <ha-card>
        <div class="fill"></div><div class="glow"></div><div class="edge"></div>
        <div class="track"><div class="notch"></div></div>
        <div class="row"><div class="text"><div class="name"></div><div class="state"></div></div>
          <ha-icon></ha-icon></div>
      </ha-card>`;
    this._card = root.querySelector("ha-card");
    for (const k of ["fill", "glow", "edge", "track", "notch", "name", "state"]) this[`_${k}`] = root.querySelector(`.${k}`);
    this._icon = root.querySelector("ha-icon");
    this._card.addEventListener("pointerdown", (e) => this._down(e));
    this._card.addEventListener("pointermove", (e) => this._move(e));
    this._card.addEventListener("pointerup", (e) => this._up(e));
    this._card.addEventListener("pointercancel", () => this._cancel());
    new ResizeObserver(() => this._render()).observe(this._card);   // the fill is sized in px
  }

  /** What the card shows now: HA's state, our own command, or a drag in progress. */
  _view() {
    const eff = effective(this._st, this._intent, this._seen, Date.now());
    let level = eff.level;
    if (this._drag?.active) level = this._drag.level;
    else if (this._hold && Date.now() < this._hold.until) level = this._hold.level;
    const needsPower = eff.unavailable && this._power?.state === "off";
    return { eff, level, needsPower };
  }

  _render() {
    if (!this._card || !this._hass) return;
    this._name.textContent = this._config.name ?? this._st?.attributes?.friendly_name ?? this._config.entity;
    const { eff, level, needsPower } = this._view();
    const width = this._card.clientWidth;
    const fillPx = eff.unavailable ? 0 : level * width;
    const radius = parseFloat(getComputedStyle(this._card).borderTopLeftRadius) || 0;
    const edge = fillPx > radius && level < 1;
    this._card.style.setProperty("--card-width", `${width}px`);
    this._fill.style.width = `${fillPx}px`;
    this._edge.hidden = !edge;
    this._edge.style.left = `${fillPx - 3}px`;
    this._glow.hidden = !edge || fillPx > width - radius - 22;
    this._glow.style.left = `${fillPx}px`;
    const cardLeft = this._card.getBoundingClientRect().left;
    const name = this._name.getBoundingClientRect();
    const behind = edge && edgeBehindText(fillPx, name.left - cardLeft, name.right - cardLeft);
    this._edge.classList.toggle("behind", behind);
    this._glow.classList.toggle("behind", behind);
    const dimmable = isDimmable(this._st);
    this._track.hidden = eff.unavailable || !dimmable;
    const trackW = this._track.clientWidth, notchW = this._notch.offsetWidth;
    this._notch.style.left = `${Math.max(0, Math.min(trackW - notchW, fillPx - this._track.offsetLeft - notchW / 2))}px`;
    this._card.classList.toggle("on", eff.on && !eff.unavailable);
    this._card.classList.toggle("unavailable", eff.unavailable && !needsPower);
    this._card.classList.toggle("pending", !!this._pending);
    this._card.classList.toggle("dragging", !!this._drag?.active);
    this._state.textContent = needsPower ? "Power off · tap to turn on"
      : eff.unavailable ? "Unavailable"
      : !(eff.on || this._drag?.active) || level <= 0 ? "Off"
      : dimmable ? `${Math.round(level * PERCENT)}%` : "On";
    this._icon.icon = this._config.icon ?? (eff.on ? "mdi:lightbulb" : "mdi:lightbulb-outline");
  }

  _down(e) {
    if (e.button !== undefined && e.button !== 0) return;
    this._drag = { x0: e.clientX, y0: e.clientY, active: false, level: 0, id: e.pointerId };
    this._card.classList.add("pressed");
  }

  _move(e) {
    const d = this._drag;
    if (!d || e.pointerId !== d.id) return;
    const { eff } = this._view();
    if (!d.active) {
      if (eff.unavailable || !isDimmable(this._st)) return;
      if (!isDrag(e.clientX - d.x0, e.clientY - d.y0)) return;
      d.active = true;
      d.start = eff.level;
      d.xs = e.clientX;
      this._card.setPointerCapture(e.pointerId);
    }
    const rect = this._card.getBoundingClientRect();
    d.level = dragLevel(d.start, e.clientX - d.xs, rect.width);
    this._render();
  }

  _up(e) {
    const d = this._drag;
    this._drag = null;
    this._card.classList.remove("pressed");
    if (!d || e.pointerId !== d.id) return;
    const { eff } = this._view();
    if (d.active) {
      this._hold = { level: d.level, until: Date.now() + HOLD_MS };
      setTimeout(() => this._render(), HOLD_MS);
      const call = levelAction(this._config.entity, d.level);
      this._send(call, { on: call.service === "turn_on", level: d.level });
    } else if (isTap(e.clientX - d.x0, e.clientY - d.y0)) {
      const call = tapAction({ entity: this._config.entity, power: this._config.power,
                               powerState: this._power?.state, eff });
      if (call?.domain === "light") {
        this._send(call, call.service === "turn_on" ? { on: true, level: eff.level || 1 } : { on: false, level: eff.level });
      } else if (call) {
        this._send(call, null);
      }
    }
    this._render();
  }

  _cancel() {
    this._drag = null;
    this._card.classList.remove("pressed");
    this._render();
  }

  /** Call the service and trust it as the light's state for up to INTENT_MS. */
  _send(call, intent) {
    if (intent) {
      this._intent = { ...intent, at: Date.now() };
      setTimeout(() => this._render(), INTENT_MS);
    }
    this._pending = true;
    this._hass.callService(call.domain, call.service, call.data ?? {}, { entity_id: call.entity_id })
      .catch(() => { this._pending = false; this._intent = null; this._render(); });
  }
}

/** How often the header redraws its clock (ms). */
const CLOCK_MS = 10000;
const SUN = "sun.sun";

/** Below this card width the header takes the panel's own stacked layout. */
const HEADER_NARROW_PX = 420;

const HEADER_STYLE = `
  /* The card's width is the container, so its own padding (in cqw) scales with it too. */
  :host { display: block; container-type: inline-size; }
  ha-card { position: relative; overflow: hidden; cursor: pointer;
            font-family: var(--ha-font-family-body, var(--primary-font-family));
            border-radius: var(--bk-radius, 18px); border: none; color: var(--bk-text, #eef0f3);
            padding: 4cqw 5cqw; transition: background 3s; }
  .wrap { display: flex; align-items: center; justify-content: space-between; gap: 3cqw; }
  .clock { font-size: clamp(48px, 17cqw, 104px); font-weight: 300; line-height: 1; letter-spacing: -0.02em; }
  .date { font-size: clamp(14px, 4.3cqw, 24px); color: var(--bk-text-dim, #a3a9b4); margin-top: 1.5cqw;
          white-space: nowrap; }
  .now { text-align: right; min-width: 0; }
  .temp { display: flex; align-items: center; justify-content: flex-end; gap: 1.5cqw;
          font-size: clamp(28px, 8.3cqw, 52px); font-weight: 300; line-height: 1.1; }
  .temp ha-icon { --mdc-icon-size: clamp(30px, 9.4cqw, 56px); color: var(--bk-amber, #f5b54a); }
  .line { font-size: clamp(13px, 3.4cqw, 20px); color: var(--bk-text-dim, #a3a9b4); white-space: nowrap; }
  /* Narrow (the panel view, a phone): the panel's own header (native/Hero.qml). Clock with the
     temperature beside it, the date under them, then "Partly cloudy · Inside 71°". */
  @container (max-width: ${HEADER_NARROW_PX}px) {
    .wrap { flex-wrap: wrap; justify-content: flex-start; row-gap: 1.5cqw; column-gap: 0; }
    .left, .now { display: contents; }
    .clock { order: 1; flex: 1; }
    .temp { order: 2; }
    .date { order: 3; flex-basis: 100%; margin-top: 0; }
    .line { order: 4; font-size: clamp(14px, 4.3cqw, 24px); }
    .inside:not(:empty)::before { content: "\\00a0·\\00a0"; }
  }
`;

/**
 * custom:brilliant-header-card: the panel's Home header (native/Hero.qml) for the browser and
 * phone app. Big clock and date on the left; weather, today's high and the inside temperature on
 * the right; the background is the panel's sky for the weather and the sun. Tap for the weather.
 *
 *   type: custom:brilliant-header-card
 *   entity: weather.forecast_home
 *   inside: sensor.living_room_temperature   # optional
 */
class BrilliantHeaderCard extends HTMLElement {
  setConfig(config) {
    if (!config?.entity?.startsWith("weather.")) throw new Error("entity must be a weather entity");
    this._config = config;
    this._forecast = [];
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (!this._card) this._build();
    if (first) this._subscribe();
    this._render();
  }

  getCardSize() { return 3; }
  getGridOptions() { return { columns: 12, rows: 3, min_rows: 2 }; }

  connectedCallback() {
    this._timer = setInterval(() => this._render(), CLOCK_MS);
    if (this._hass && !this._unsub) this._subscribe();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._unsub?.then((off) => off()).catch(() => {});
    this._unsub = null;
  }

  /** Daily forecast pushes from HA (weather/subscribe_forecast), for today's high. */
  _subscribe() {
    this._unsub = this._hass.connection.subscribeMessage(
      (msg) => { this._forecast = msg.forecast || []; this._render(); },
      { type: "weather/subscribe_forecast", forecast_type: "daily", entity_id: this._config.entity },
    );
    this._unsub.catch(() => { this._unsub = null; });
  }

  _build() {
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${HEADER_STYLE}</style>
      <ha-card><div class="wrap"><div class="left"><div class="clock"></div><div class="date"></div></div>
        <div class="now"><div class="temp"><ha-icon></ha-icon><span></span></div>
          <div class="line cond"></div><div class="line inside"></div></div></div></ha-card>`;
    this._card = root.querySelector("ha-card");
    this._clock = root.querySelector(".clock");
    this._date = root.querySelector(".date");
    this._icon = root.querySelector(".temp ha-icon");
    this._temp = root.querySelector(".temp span");
    this._cond = root.querySelector(".cond");
    this._inside = root.querySelector(".inside");
    this._card.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-more-info",
      { bubbles: true, composed: true, detail: { entityId: this._config.entity } })));
  }

  _render() {
    if (!this._card || !this._hass) return;
    const now = new Date();
    const w = this._hass.states[this._config.entity];
    const inside = this._config.inside ? this._hass.states[this._config.inside] : null;
    const [top, bottom] = skyColors(w?.state, this._hass.states[SUN]);
    this._card.style.background = `linear-gradient(180deg, ${top}, ${bottom})`;
    this._clock.textContent = clockText(now);
    this._date.textContent = dateText(now);
    this._icon.icon = condIcon(w?.state);
    this._temp.textContent = w ? `${Math.round(w.attributes.temperature)}°` : "--";
    const high = todayHigh(this._forecast);
    this._cond.textContent = w ? condText(w.state) + (high === null ? "" : `, high ${high}°`) : "";
    const t = inside ? parseFloat(inside.state) : NaN;
    this._inside.textContent = Number.isNaN(t) ? "" : `Inside ${Math.round(t)}°`;
  }
}

if (!customElements.get("brilliant-header-card")) {
  customElements.define("brilliant-header-card", BrilliantHeaderCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "brilliant-header-card",
    name: "Brilliant header",
    description: "The panel's home header: clock, date, weather and inside temperature on the sky.",
  });
}

if (!customElements.get("brilliant-light-card")) {
  customElements.define("brilliant-light-card", BrilliantLightCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "brilliant-light-card",
    name: "Brilliant light",
    description: "A light tile like the Brilliant panel's: tap to switch, drag sideways to dim.",
  });
}

// The panel view (custom:brilliant-panel-view) uses the cards above, so it loads after them.
await import(new URL(`./panel-view.js${version}`, import.meta.url).href);
