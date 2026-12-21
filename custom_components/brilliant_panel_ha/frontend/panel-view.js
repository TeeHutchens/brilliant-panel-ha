// custom:brilliant-panel-view: a dashboard view that draws Home Assistant's own cards the way the
// Brilliant panel draws them, so editing the panel's layout dashboard shows the panel's look at once.
//
//   views:
//     - title: Living Room
//       type: custom:brilliant-panel-view
//       theme: Brilliant kiosk
//       cards: [ ...ordinary tile, button, heading and weather cards... ]
//
// Each card goes through the panel's own layout rules (lovelace-layout.js = native/LovelaceLayout.js)
// and view-logic.js picks the part to draw: the panel-style light card and header card from
// brilliant-cards.js, or one of the panel's other tiles from panel-tiles.js. Parts sit on the
// panel's grid (12 columns at the panel's own width), so half, third and quarter tiles share a row
// exactly as they do on the panel (native/Page.qml).
// Any other card is Home Assistant's own, unchanged. In edit mode every card sits in Home
// Assistant's own edit wrapper (hui-card-edit-mode: tap to edit; menu to duplicate, copy, cut,
// delete), the one its sections view uses. Masonry's hui-card-options isn't loaded outside masonry.
// Beside the tab in edit mode is the Brilliant switches list (settings-view.js). A view whose path
// is "settings" is the dashboard's Settings view for its panel instead (settings-view.js), and is
// never a tab on the panel.
const version = new URL(import.meta.url).search;
const { convert, itemsOf, SCREENSAVER_PATH, SETTINGS_PATH } = await import(new URL(`./lovelace-layout.js${version}`, import.meta.url).href);
const { planCard, viewIndex } = await import(new URL(`./view-logic.js${version}`, import.meta.url).href);
const { SPAN } = await import(new URL(`./tile-logic.js${version}`, import.meta.url).href);
const { TILE_TAGS } = await import(new URL(`./panel-tiles.js${version}`, import.meta.url).href);
await import(new URL(`./settings-view.js${version}`, import.meta.url).href);

const HASS_POLL_MS = 1000;
const EDIT_WRAPPER = "hui-card-edit-mode";   // HA's edit overlay and card menu (sections view)

/** The panel's content width (720 px screen at 2 px a unit, less a 10-unit gap each side). */
const PANEL_WIDTH_PX = 340;
const COLUMNS = 12;

const VIEW_STYLE = `
  :host { display: block; padding: 16px 10px 72px; }
  .wrap { display: flex; gap: 24px; justify-content: center; align-items: flex-start; }
  .wrap > .col { flex: 1 1 ${PANEL_WIDTH_PX}px; margin: 0; }
  aside { flex: 0 0 280px; position: sticky; top: 16px; }
  .col { max-width: ${PANEL_WIDTH_PX}px; margin: 0 auto; display: grid;
         grid-template-columns: repeat(${COLUMNS}, minmax(0, 1fr)); gap: 10px; align-items: start; }
  .col > *, .box > * { grid-column: span ${COLUMNS}; min-width: 0; }
  .box { min-width: 0; }
  /* Only a card of several tiles is a grid of its own: an inner grid's gaps alone are 110 px wide,
     which would hold a quarter tile wider than the panel draws it. */
  .box.multi { display: grid; grid-template-columns: repeat(${COLUMNS}, minmax(0, 1fr)); gap: 10px; }
  h2 { margin: 12px 4px 0; font-size: 17px; font-weight: 600; color: var(--bk-text, #eef0f3); }
  .note { font-size: 13px; color: var(--bk-text-dim, #a3a9b4); padding: 8px 12px; border-radius: 12px;
          border: 1px dashed var(--bk-border, #232730); }
  .add { margin-top: 8px; align-self: center; }
`;

/** The view: the panel's grid of panel-style tiles, with HA's own cards where the panel has none. */
class BrilliantPanelView extends HTMLElement {
  constructor() {
    super();
    this._cards = [];
    this._made = [];   // our own elements, which need hass
  }

  setConfig(config) { this._config = config; this._render(); }
  set lovelace(l) { this._lovelace = l; this._render(); }
  set cards(cards) { this._cards = cards || []; this._render(); }
  set path(p) { this._path = p; }
  get path() { return this._path; }
  set isStrategy(v) { this._isStrategy = v; }
  set narrow(_) {}
  set badges(_) {}

  /** HA may or may not hand a view its hass; the cards always get it, so do the same for ours. */
  set hass(hass) {
    if (hass === this._hass) return;
    this._hass = hass;
    for (const el of this._made) el.hass = hass;
  }

  connectedCallback() {
    // ponytail: polls the app's hass once a second when HA doesn't pass it to the view; a
    // hass-changed subscription would be exact but needs HA internals.
    this._poll = setInterval(() => {
      const h = document.querySelector("home-assistant")?.hass;
      if (h) this.hass = h;
    }, HASS_POLL_MS);
  }

  disconnectedCallback() { clearInterval(this._poll); }

  _editMode() { return Boolean(this._lovelace?.editMode) && !this._isStrategy; }

  _render() {
    if (!this._config) return;
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    const edit = this._editMode();
    const settings = String(this._config.path || "").toLowerCase() === SETTINGS_PATH;
    this._made = [];
    root.innerHTML = `<style>${VIEW_STYLE}</style>` + (edit && !settings ? `<div class="wrap"><aside></aside><div class="col"></div></div>` : `<div class="col"></div>`);
    const col = root.querySelector(".col");
    if (settings) {
      const el = document.createElement("brilliant-settings");
      el.lovelace = this._lovelace;
      el.config = this._config;
      el.style.gridColumn = `span ${COLUMNS}`;
      col.append(el);
      this._made.push(el);
      if (this._hass) el.hass = this._hass;
      return;
    }
    if (edit) {
      const list = document.createElement("brilliant-switches");
      list.lovelace = this._lovelace;
      list.viewIndex = this._viewIndex();
      root.querySelector("aside").append(list);
      this._made.push(list);
    }
    const cards = this._config.cards || [];
    const nameOf = (e) => this._hass?.states?.[e]?.attributes?.friendly_name || e;
    const layout = convert({ views: [this._config] }, nameOf);
    const ctx = { insideTemp: layout.insideTemp, viewTitle: this._config.title || "" };
    if (String(this._config.path || "").toLowerCase() === SCREENSAVER_PATH) {
      col.append(this._note("The panel's screensaver settings. This tab isn't on the panel; a weather card " +
        "here picks the screensaver's weather. Photos come from Media → Panel photos (then Sync photos)."));
    }

    cards.forEach((card, i) => {
      const plan = planCard(card, itemsOf, ctx);
      const box = document.createElement("div");
      box.className = "box";
      if (plan.native) {
        if (this._cards[i]) box.append(this._cards[i]);
        if (plan.panelSkips && edit) box.append(this._note("The panel can't draw this card; it shows only here."));
      } else {
        for (const part of plan.parts) {
          const el = this._partElement(part, edit);
          if (el) box.append(el);
        }
      }
      if (!box.childNodes.length) return;
      // A card that is one tile takes that tile's width; a card of several spans the row and its
      // tiles share it (an entities card of half-width switches, two to a row).
      const spans = [...box.children].map((el) => Number(el.dataset.span || COLUMNS));
      const span = spans.length === 1 ? spans[0] : COLUMNS;
      const cell = edit ? this._withOptions(box, i) : box;
      cell.style.gridColumn = `span ${span}`;
      box.classList.toggle("multi", spans.length > 1);
      if (spans.length > 1) [...box.children].forEach((el, k) => { el.style.gridColumn = `span ${spans[k]}`; });
      col.append(cell);
    });

    if (edit) {
      const add = document.createElement("ha-button");
      add.className = "add";
      add.textContent = "Add card";
      add.addEventListener("click", () => this.dispatchEvent(new CustomEvent("ll-create-card",
        { bubbles: true, composed: true })));   // HA's view opens "add card" for this view
      col.append(add);
    }
    if (this._hass) for (const el of this._made) el.hass = this._hass;
  }

  /** One drawn part of a card, or null for a hidden one outside edit mode. */
  _partElement(part, edit) {
    if (part.kind === "hidden") return edit ? this._note(part.why) : null;
    if (part.kind === "heading") {
      const h = document.createElement("h2");
      h.textContent = part.title;
      return h;
    }
    const tag = { header: "brilliant-header-card", light: "brilliant-light-card", ...TILE_TAGS }[part.kind];
    if (!tag) return this._note(`The panel draws ${part.kind} tiles; Home Assistant can't show one here yet.`);
    const el = document.createElement(tag);
    el.dataset.span = String(SPAN[part.size] || COLUMNS);
    const { kind, size, ...config } = part;
    if (kind === "header" && !config.inside) delete config.inside;
    for (const k of Object.keys(config)) if (config[k] === undefined) delete config[k];
    try { el.setConfig(config); } catch (e) { return this._note(String(e.message || e)); }
    this._made.push(el);
    return el;
  }

  /** This view's index in the dashboard (HA sets `index`; recent versions also set `path`). */
  _viewIndex() { return Number.isInteger(this.index) ? this.index : viewIndex(this._path); }

  _note(text) {
    const n = document.createElement("div");
    n.className = "note";
    n.textContent = text;
    return n;
  }

  /**
   * In edit mode: HA's own edit wrapper around one card. Its path is HA's card path,
   * [view index, card index], so edit and delete act on this card of this view.
   */
  _withOptions(box, index) {
    if (!customElements.get(EDIT_WRAPPER)) return box;
    const wrap = document.createElement(EDIT_WRAPPER);
    wrap.hass = this._hass;
    wrap.lovelace = this._lovelace;
    wrap.path = [this._viewIndex(), index];
    wrap.append(box);
    this._made.push(wrap);
    return wrap;
  }
}

if (!customElements.get("brilliant-panel-view")) customElements.define("brilliant-panel-view", BrilliantPanelView);
