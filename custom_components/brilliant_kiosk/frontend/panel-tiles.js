// The panel's tiles for Home Assistant, as drawn by custom:brilliant-panel-view (panel-view.js):
// the same sizes, colours and taps as the panel's own QML tiles, so a card added in HA looks and
// acts as it will on the panel. Light tiles are brilliant-light-card (brilliant-cards.js); camera
// and media cards stay Home Assistant's own.
//
//   brilliant-panel-switch   native/SwitchTile.qml   toggle when wide, badge and On/Off when narrow
//   brilliant-panel-button   native/SceneTile.qml    scene / script / action; "All off" needs two taps
//   brilliant-panel-cover    native/CoverTile.qml    open / stop / close, position bar
//   brilliant-panel-lock     native/LockTile.qml     lock in one tap, unlock in two
//   brilliant-panel-fan      native/FanTile.qml      tap to toggle, bar for speed or humidity
//   brilliant-panel-sensor   native/SensorTile.qml   a reading (sensor and binary_sensor)
//   brilliant-panel-number   native/NumberTile.qml   bar, or − / + in box mode
//   brilliant-panel-select   native/SelectTile.qml   chips for up to four options, else "next"
//   brilliant-panel-climate  native/ClimateTile.qml  reading, target, − / +
//
// The decisions (what a tap does, what the status line says) are in tile-logic.js.
const version = new URL(import.meta.url).search;
const L = await import(new URL(`./tile-logic.js${version}`, import.meta.url).href);

const ARM_MS = 3000;     // a two-tap action waits this long for its second tap
const FLASH_MS = 600;    // a button stays lit this long after a tap
const COMMIT_MS = 900;   // − / + taps are gathered this long before one call (NumberTile, ClimateTile)
const DRAG_PX = 8;       // a press that moves this far on a bar is a drag, not a tap
const PERCENT = 100;

const BASE_STYLE = `
  :host { display: block; container-type: inline-size; }
  ha-card {
    position: relative; display: flex; flex-direction: column; box-sizing: border-box; padding: 14px;
    border-radius: var(--bk-radius, 18px); background: var(--bk-card, #181b21);
    border: 1px solid var(--bk-border, #232730); box-shadow: none; color: var(--bk-text, #eef0f3);
    user-select: none; -webkit-user-select: none; overflow: hidden;
  }
  ha-card.tap { cursor: pointer; }
  ha-card.tap:active { background: var(--bk-card-pressed, #22262e); }
  ha-card.on { background: var(--bk-on-tint, #231e16); }
  ha-card.armed { background: #3a1f1f; }
  ha-card.unavailable { opacity: 0.8; }
  .top { display: flex; align-items: center; gap: 10px; min-height: 38px; }
  .badge { width: 38px; height: 38px; border-radius: 50%; background: var(--bk-track, #2a2f38); flex: none;
           display: flex; align-items: center; justify-content: center; }
  .badge ha-icon { --mdc-icon-size: 22px; color: var(--bk-text-dim, #a3a9b4); }
  .lit .badge { background: var(--bk-amber-soft, #3a2f1b); }
  .lit .badge ha-icon { color: var(--bk-amber, #f5b54a); }
  .text { flex: 1; min-width: 0; }
  .name { font-size: 15px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sub { font-size: 14px; color: var(--bk-text-dim, #a3a9b4); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .lit .sub { color: var(--bk-amber, #f5b54a); }
  .row { display: flex; gap: 8px; margin-top: 10px; }
  .bottom { margin-top: auto; }
  .btn { flex: 1; height: 44px; border-radius: 12px; background: var(--bk-track, #2a2f38); cursor: pointer;
         display: flex; align-items: center; justify-content: center; font-size: 14px; min-width: 0; }
  .btn:active { background: var(--bk-card-pressed, #22262e); }
  .btn ha-icon { --mdc-icon-size: 20px; }
  .btn.sel { background: var(--bk-amber-soft, #3a2f1b); color: var(--bk-amber, #f5b54a); font-weight: 600; }
  .btn.armed { background: #3a1f1f; color: var(--bk-red, #ff6b6b); }
  .bar { position: relative; height: 40px; border-radius: 10px; background: var(--bk-track, #2a2f38);
         overflow: hidden; touch-action: none; cursor: pointer; }
  .bar .level { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 10px;
                background: color-mix(in srgb, var(--bk-amber, #f5b54a) 90%, transparent); }
  .bar .pct { position: absolute; right: 10px; top: 0; bottom: 0; display: flex; align-items: center; font-size: 12px; }
  [hidden] { display: none !important; }
`;

/** Base of every tile: config, hass, the entity's state, and a re-render when it changes. */
class PanelTile extends HTMLElement {
  setConfig(config) {
    this._config = config;
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${BASE_STYLE}${this.css()}</style><ha-card>${this.html()}</ha-card>`;
    this._card = root.querySelector("ha-card");
    this.wire();
    this.update();
  }

  set hass(hass) {
    this._hass = hass;
    const st = hass.states[this._config.entity];
    if (st === this._st && this._drawn) return;
    this._st = st;
    this.update();
  }

  /** Redraw, once there is hass. */
  update() {
    if (!this._card || !this._hass) return;
    this._drawn = true;
    this.render();
  }

  $(sel) { return this.shadowRoot.querySelector(sel); }
  get st() { return this._st; }
  get attrs() { return this._st?.attributes || {}; }
  get unavailable() { return L.isUnavailable(this._st); }
  get name() { return this._config.name || this.attrs.friendly_name || this._config.entity; }

  /** Call a service on this tile's entity. */
  call(domain, service, data = {}) {
    this._hass.callService(domain, service, { ...data, entity_id: this._config.entity });
  }

  /** Name and status line, with the badge's icon. */
  top(icon, sub) {
    this.$(".name").textContent = this.name;
    this.$(".top ha-icon").icon = this._config.icon || icon;
    this.$(".sub").textContent = sub;
  }

  /** A bar that reports a released drag (0..1) to onCommit and a plain tap to onTap. */
  bar(el, onCommit, onTap) {
    let drag = null;
    const at = (e) => Math.max(0, Math.min(1, (e.clientX - el.getBoundingClientRect().left) / el.clientWidth));
    el.addEventListener("pointerdown", (e) => {
      e.stopPropagation();
      drag = { x0: e.clientX, moved: false, id: e.pointerId };
      el.setPointerCapture?.(e.pointerId);
      this._showBar(el, at(e));
    });
    el.addEventListener("pointermove", (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      if (Math.abs(e.clientX - drag.x0) > DRAG_PX) drag.moved = true;
      this._showBar(el, at(e));
    });
    el.addEventListener("pointerup", (e) => {
      if (!drag) return;
      const d = drag;
      drag = null;
      if (d.moved) onCommit(at(e));
      else if (onTap) onTap();
      else this.render();
    });
    el.addEventListener("click", (e) => e.stopPropagation());
  }

  _showBar(el, v) {
    el.querySelector(".level").style.width = `${v * PERCENT}%`;
    el.querySelector(".pct").textContent = `${Math.round(v * PERCENT)}%`;
  }

  css() { return ""; }
  html() { return ""; }
  wire() {}
  render() {}
}

const TOP = `<div class="top"><div class="badge"><ha-icon></ha-icon></div>
  <div class="text"><div class="name"></div><div class="sub"></div></div></div>`;
const BAR = `<div class="bar"><div class="level"></div><div class="pct"></div></div>`;

/** On/off tile (SwitchTile.qml): wide is icon, name and a toggle; narrow is badge, name, On/Off. */
class BrilliantPanelSwitch extends PanelTile {
  css() {
    return `
      ha-card { height: 70px; justify-content: center; }
      .toggle { width: 52px; height: 30px; border-radius: 15px; background: var(--bk-track, #2a2f38);
                position: relative; flex: none; transition: background 150ms; display: none; }
      .toggle i { position: absolute; top: 3px; left: 3px; width: 24px; height: 24px; border-radius: 50%;
                  background: var(--bk-text-dim, #a3a9b4); transition: left 150ms ease-out; }
      .lit .toggle { background: var(--bk-amber, #f5b54a); }
      .lit .toggle i { left: 25px; background: var(--bk-on-tint, #231e16); }
      @container (min-width: 241px) {
        ha-card { height: 68px; padding: 0 18px 0 22px; }
        ha-card.on { background: var(--bk-card, #181b21); }
        .top { gap: 14px; }
        .badge { width: auto; height: auto; background: none !important; }
        .name { font-size: 18px; }
        .toggle { display: block; }
        .sub.state { display: none; }
      }`;
  }
  html() {
    return `<div class="top"><div class="badge"><ha-icon></ha-icon></div>
      <div class="text"><div class="name"></div><div class="sub state"></div></div><div class="toggle"><i></i></div></div>`;
  }
  wire() {
    this._card.classList.add("tap");
    this._card.addEventListener("click", () => {
      if (this.unavailable) return;
      this._hass.callService("homeassistant", "toggle", { entity_id: this._config.entity });
    });
  }
  render() {
    const off = this.unavailable;
    const on = !off && this._st.state === "on";
    this._card.classList.toggle("on", on);
    this._card.classList.toggle("lit", on);
    this._card.classList.toggle("unavailable", off);
    this.top("mdi:power", off ? "Unavailable" : on ? "On" : "Off");
    this.$(".sub").classList.toggle("state", !off);
    this.$(".toggle").hidden = off;
  }
}

/** Scene, script or action button (SceneTile.qml). "All off" needs a second tap. */
class BrilliantPanelButton extends PanelTile {
  css() {
    return `
      ha-card { height: 70px; justify-content: center; }
      .top { gap: 12px; }
      .name { font-size: 17px; }
      .armed .badge { background: #4a2424; }
      .armed .badge ha-icon, .armed .sub { color: var(--bk-red, #ff6b6b); }`;
  }
  html() { return TOP; }
  wire() {
    this._card.classList.add("tap");
    this._card.addEventListener("click", () => this._tap());
  }
  get name() {
    const c = this._config;
    return c.name || (c.allOff ? "All off" : this.attrs.friendly_name || c.entity);
  }
  /** Buttons have no state to wait for; draw them as soon as they are configured. */
  update() { if (this._card) { this._drawn = true; this.render(); } }
  render() {
    const c = this._config;
    this._card.classList.toggle("armed", !!this._armed);
    this.top(c.allOff ? "mdi:lightbulb-group-off-outline" : "mdi:palette",
             this._armed ? "Tap again to turn every light off" : "Tap twice");
    this.$(".sub").hidden = !(this._armed || c.allOff);
  }

  /** Same decisions as SceneTile.qml's onTapped. */
  _tap() {
    const c = this._config;
    if (c.allOff) {
      if (!this._armed) { this._arm(true); return; }
      this._arm(false);
      this._hass.callService("light", "turn_off", { entity_id: "all" });
    } else if (c.action) {
      const target = c.action.target ? { entity_id: c.action.target } : undefined;
      this._hass.callService(c.action.domain, c.action.service, c.action.data || {}, target);
    } else if (c.entity) {
      const d = c.entity.split(".")[0];
      if (d === "button" || d === "input_button") this._hass.callService(d, "press", { entity_id: c.entity });
      else this._hass.callService(d === "script" ? "script" : "scene", "turn_on", { entity_id: c.entity });
    }
    this._card.classList.add("lit");
    setTimeout(() => this._card.classList.remove("lit"), FLASH_MS);
  }

  _arm(on) {
    this._armed = on;
    clearTimeout(this._disarm);
    if (on) this._disarm = setTimeout(() => this._arm(false), ARM_MS);
    this.render();
  }
}

/** Cover or valve (CoverTile.qml): open / stop / close, a position bar; garage doors need two taps. */
class BrilliantPanelCover extends PanelTile {
  css() { return `ha-card { min-height: 120px; } .bar { margin-top: 10px; }`; }
  html() { return `${TOP}<div class="row acts"></div>${BAR}`; }
  wire() {
    this.bar(this.$(".bar"), (v) => {
      if (this.unavailable) return;
      const m = L.coverModel(this._config.entity, this._st);
      this.call(m.domain, `set_${m.domain}_position`, { position: Math.round(v * PERCENT) });
    });
  }
  render() {
    const m = L.coverModel(this._config.entity, this._st);
    this._card.classList.toggle("on", m.on);
    this._card.classList.toggle("lit", m.on);
    this._card.classList.toggle("unavailable", this.unavailable);
    this.top(m.icon, L.coverStatus(this._st, this._armed));
    const acts = this.$(".acts");
    acts.innerHTML = m.acts.map((a) => `<div class="btn ${this._armed === a ? "armed" : ""}" data-act="${a}">` +
      `<ha-icon></ha-icon></div>`).join("");
    acts.querySelectorAll(".btn").forEach((b) => {
      b.querySelector("ha-icon").icon = { open: "mdi:arrow-up", close: "mdi:arrow-down", stop: "mdi:stop" }[b.dataset.act];
      b.addEventListener("click", () => this._act(b.dataset.act));
    });
    this.$(".bar").hidden = !m.showBar;
    if (m.showBar) this._showBar(this.$(".bar"), Math.max(0, Math.min(1, m.pos / PERCENT)));
  }
  _act(act) {
    if (this.unavailable) return;
    const m = L.coverModel(this._config.entity, this._st);
    const r = L.coverTap(m, act, this._armed);
    this._armed = r.armed;
    clearTimeout(this._disarm);
    if (r.armed) this._disarm = setTimeout(() => { this._armed = ""; this.render(); }, ARM_MS);
    if (r.call) this.call(r.call.domain, r.call.service);
    this.render();
  }
}

/** Lock (LockTile.qml): one tap locks, two taps unlock; code locks can't be unlocked here. */
class BrilliantPanelLock extends PanelTile {
  css() {
    return `
      ha-card { height: 70px; justify-content: center; }
      .locked .badge ha-icon, .locked .sub { color: var(--bk-green, #7bd88f); }
      .jammed .badge ha-icon, .jammed .sub, .armed .sub { color: var(--bk-red, #ff6b6b); }
      .open .badge { background: var(--bk-amber-soft, #3a2f1b); }
      .open .badge ha-icon, .open .sub { color: var(--bk-amber, #f5b54a); }
      .unavailable .badge ha-icon, .unavailable .sub { color: var(--bk-text-dim, #a3a9b4) !important; }`;
  }
  html() { return TOP; }
  wire() {
    this._card.classList.add("tap");
    this._card.addEventListener("click", () => {
      const r = L.lockTap(this._st, this._armed);
      this._set(r.armed, r.hint);
      if (r.service) this.call("lock", r.service);
    });
  }
  set hass(hass) {
    const before = this._st?.state;
    super.hass = hass;
    if (this._st?.state !== before) { this._armed = false; this._hint = false; this.update(); }   // as onStateTextChanged
  }
  get hass() { return this._hass; }
  render() {
    const tone = L.lockTone(this._st);
    const card = this._card;
    for (const k of ["locked", "jammed", "open"]) card.classList.toggle(k, tone === k);
    card.classList.toggle("on", tone === "open" && !this.unavailable);
    card.classList.toggle("armed", !!this._armed);
    card.classList.toggle("unavailable", this.unavailable);
    this.top("mdi:lock", L.lockStatus(this._st, this._armed, this._hint));
    // A custom icon stands for "locked"; unlocked and jammed keep the panel's own icons.
    if (tone !== "locked") this.$(".top ha-icon").icon = tone === "jammed" ? "mdi:lock-alert" : "mdi:lock-open-variant";
  }
  _set(armed, hint) {
    this._armed = armed;
    this._hint = hint;
    clearTimeout(this._timer);
    if (armed || hint) this._timer = setTimeout(() => this._set(false, false), ARM_MS);
    this.render();
  }
}

/** Fan or humidifier (FanTile.qml): tap toggles, the bar sets speed or target humidity. */
class BrilliantPanelFan extends PanelTile {
  css() { return `ha-card { min-height: 70px; justify-content: center; } ha-card.has-bar { height: 118px; justify-content: flex-start; }`; }
  html() { return `${TOP}<div class="bottom">${BAR}</div>`; }
  wire() {
    this._card.classList.add("tap");
    this._card.addEventListener("click", () => this._toggle());
    this.bar(this.$(".bar"), (v) => {
      const c = L.fanCall(L.fanModel(this._config.entity, this._st), v);
      this.call(c.domain, c.service, c.data);
    }, () => this._toggle());
  }
  _toggle() {
    if (this.unavailable) return;
    const c = L.fanCall(L.fanModel(this._config.entity, this._st));
    this.call(c.domain, c.service, c.data);
  }
  render() {
    const m = L.fanModel(this._config.entity, this._st);
    this._card.classList.toggle("on", m.on && !this.unavailable);
    this._card.classList.toggle("lit", m.on);
    this._card.classList.toggle("unavailable", this.unavailable);
    this._card.classList.toggle("has-bar", m.hasBar);
    const icon = m.humid ? (m.on ? "mdi:air-humidifier" : "mdi:air-humidifier-off") : (m.on ? "mdi:fan" : "mdi:fan-off");
    this.top(icon, m.status);
    this.$(".bottom").hidden = !m.hasBar;
    if (m.hasBar) this._showBar(this.$(".bar"), m.level);
  }
}

/** Sensor or binary sensor (SensorTile.qml): a reading, no tap. */
class BrilliantPanelSensor extends PanelTile {
  css() {
    return `
      ha-card { height: 72px; justify-content: center; }
      .top { gap: 10px; }
      .badge { width: auto; height: auto; background: none !important; }
      .name { font-size: 13px; font-weight: 400; color: var(--bk-text-dim, #a3a9b4); }
      .sub { font-size: 19px; font-weight: 600; color: var(--bk-text, #eef0f3); }
      .lit .sub { color: var(--bk-amber, #f5b54a); }
      .unavailable .sub { font-size: 14px; }`;
  }
  html() { return TOP; }   // the name above the reading, as on the panel
  render() {
    const binary = this._config.entity.startsWith("binary_sensor.");
    const active = binary && this._st?.state === "on";
    this._card.classList.toggle("lit", active);
    this._card.classList.toggle("unavailable", this.unavailable);
    this.top("mdi:eye", L.sensorValue(this._st, binary));
  }
}

/** Number (NumberTile.qml): a bar, or − / + in box mode, sent after a pause. */
class BrilliantPanelNumber extends PanelTile {
  css() { return `ha-card { height: 136px; } .bar { height: 44px; }`; }
  html() {
    return `${TOP}<div class="bottom">${BAR}<div class="row box"><div class="btn" data-d="-1"><ha-icon></ha-icon></div>` +
      `<div class="btn" data-d="1"><ha-icon></ha-icon></div></div></div>`;
  }
  wire() {
    this._delta = 0;
    this.bar(this.$(".bar"), (v) => {
      const m = L.numberModel(this._config.entity, this._st);
      if (!m.valid) return;
      this.call(m.domain, "set_value", { value: L.numberSnap(m, m.min + v * (m.max - m.min)) });
    });
    this.shadowRoot.querySelectorAll(".box .btn").forEach((b) => {
      b.querySelector("ha-icon").icon = b.dataset.d < 0 ? "mdi:minus" : "mdi:plus";
      b.addEventListener("click", () => this._bump(Number(b.dataset.d)));
    });
  }
  _bump(d) {
    const m = L.numberModel(this._config.entity, this._st);
    if (!m.valid) return;
    this._delta = L.numberSnap(m, m.cur + this._delta + d * m.step) - m.cur;
    clearTimeout(this._commit);
    this._commit = setTimeout(() => {
      if (this._delta !== 0) this.call(m.domain, "set_value", { value: L.numberSnap(m, m.cur + this._delta) });
      this._delta = 0;
    }, COMMIT_MS);
    this.render();
  }
  render() {
    const m = L.numberModel(this._config.entity, this._st);
    this._card.classList.toggle("lit", m.valid);
    this._card.classList.toggle("unavailable", this.unavailable);
    this.top("mdi:numeric", !m.valid ? (this.unavailable ? "Unavailable" : this._st.state) : L.numberText(m, m.cur + this._delta));
    this.$(".bar").hidden = m.box;
    this.$(".box").hidden = !m.box;
    if (!m.box) this._showBar(this.$(".bar"), m.valid && m.max > m.min ? Math.max(0, Math.min(1, (m.cur - m.min) / (m.max - m.min))) : 0);
  }
}

/** Select (SelectTile.qml): chips for up to four options, otherwise one button that steps through. */
class BrilliantPanelSelect extends PanelTile {
  css() { return `ha-card { height: 136px; } .chips .btn { font-size: 13px; padding: 0 4px; text-align: center; }
    .next { justify-content: space-between; padding: 0 12px; background: var(--bk-amber-soft, #3a2f1b);
            color: var(--bk-amber, #f5b54a); font-weight: 600; }`; }
  html() { return `${TOP}<div class="bottom"><div class="row chips"></div><div class="btn next"><span></span><ha-icon></ha-icon></div></div>`; }
  wire() {
    this.$(".next ha-icon").icon = "mdi:chevron-right";
    this.$(".next").addEventListener("click", () => {
      if (this.unavailable) return;
      const m = L.selectModel(this._config.entity, this._st);
      if (!m.options.length) return;
      this._chosen = m.options[(m.options.indexOf(this._current()) + 1) % m.options.length];
      this.call(m.domain, "select_next", { cycle: true });
      this.render();
    });
  }
  set hass(hass) {
    const before = this._st;
    super.hass = hass;
    if (this._st !== before && this._chosen) { this._chosen = ""; this.update(); }   // HA reported: drop the guess
  }
  get hass() { return this._hass; }
  _current() { return this._chosen || this._st?.state || ""; }
  render() {
    const m = L.selectModel(this._config.entity, this._st);
    const cur = this._current();
    this._card.classList.toggle("lit", !this.unavailable);
    this._card.classList.toggle("unavailable", this.unavailable);
    this.top("mdi:form-select", this.unavailable ? "Unavailable" : cur);
    const chips = this.$(".chips");
    chips.hidden = !m.chips;
    this.$(".next").hidden = m.chips;
    this.$(".next span").textContent = this.unavailable ? "Unavailable" : cur;
    chips.innerHTML = "";
    if (!m.chips) return;
    for (const o of m.options) {
      const b = document.createElement("div");
      b.className = `btn${o === cur ? " sel" : ""}`;
      b.textContent = o;
      b.addEventListener("click", () => {
        if (this.unavailable || o === this._st.state) return;
        this._chosen = o;
        this.call(m.domain, "select_option", { option: o });
        this.render();
      });
      chips.append(b);
    }
  }
}

/** Thermostat (ClimateTile.qml, without the panel's climate controller): reading, target, − / +. */
class BrilliantPanelClimate extends PanelTile {
  css() {
    return `
      ha-card { height: 136px; }
      .cname { font-size: 15px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      .reading { display: flex; align-items: center; gap: 6px; margin-top: 2px; }
      .cur { font-size: 30px; font-weight: 300; }
      .reading .small { font-size: 13px; color: var(--bk-text-dim, #a3a9b4); }
      .heat .act { color: var(--bk-orange, #ff8a4c); }
      .cool .act { color: var(--bk-blue, #5ec2e8); }
      .off .row .btn { opacity: 0.5; }`;
  }
  html() {
    return `<div class="cname"></div><div class="reading"><span class="cur"></span><div><div class="small act"></div>` +
      `<div class="small target"></div></div></div><div class="row bottom"><div class="btn" data-d="-1"><ha-icon></ha-icon></div>` +
      `<div class="btn" data-d="1"><ha-icon></ha-icon></div></div>`;
  }
  wire() {
    this._delta = 0;
    this.shadowRoot.querySelectorAll(".row .btn").forEach((b) => {
      b.querySelector("ha-icon").icon = b.dataset.d < 0 ? "mdi:minus" : "mdi:plus";
      b.addEventListener("click", () => this._bump(Number(b.dataset.d)));
    });
  }
  _bump(d) {
    const m = L.climateModel(this._st);
    if (this.unavailable || m.off || !m.settable) return;
    this._delta = L.climateClamp(this._st, this._delta + d * m.step);
    clearTimeout(this._commit);
    this._commit = setTimeout(() => {
      this.call("climate", "set_temperature", L.climateSetData(this._st, this._delta));
      this._delta = 0;
      this.render();
    }, COMMIT_MS);
    this.render();
  }
  render() {
    const m = L.climateModel(this._st, this._delta);
    for (const k of ["heat", "cool"]) this._card.classList.toggle(k, m.tone === k);
    this._card.classList.toggle("off", m.off || !m.settable);
    this._card.classList.toggle("unavailable", this.unavailable);
    this.$(".cname").textContent = this.name;
    this.$(".cur").textContent = m.current;
    this.$(".act").textContent = m.action;
    this.$(".target").textContent = `→ ${m.target}`;
  }
}

/** Element name for each panel tile kind (view-logic.js planItem kinds). */
export const TILE_TAGS = {
  switch: "brilliant-panel-switch", button: "brilliant-panel-button", cover: "brilliant-panel-cover",
  lock: "brilliant-panel-lock", fan: "brilliant-panel-fan", sensor: "brilliant-panel-sensor",
  binary: "brilliant-panel-sensor", number: "brilliant-panel-number", select: "brilliant-panel-select",
  climate: "brilliant-panel-climate",
};

for (const [tag, cls] of [["brilliant-panel-switch", BrilliantPanelSwitch], ["brilliant-panel-button", BrilliantPanelButton],
                          ["brilliant-panel-cover", BrilliantPanelCover], ["brilliant-panel-lock", BrilliantPanelLock],
                          ["brilliant-panel-fan", BrilliantPanelFan], ["brilliant-panel-sensor", BrilliantPanelSensor],
                          ["brilliant-panel-number", BrilliantPanelNumber], ["brilliant-panel-select", BrilliantPanelSelect],
                          ["brilliant-panel-climate", BrilliantPanelClimate]]) {
  if (!customElements.get(tag)) customElements.define(tag, cls);
}
