// What custom:brilliant-panel-view draws for each card of a view: the panel's own tile when the
// panel has one for it, otherwise Home Assistant's card unchanged. The rules come from the panel's
// layout file (lovelace-layout.js, the same rules native/LovelaceLayout.js runs on the panel), so a
// card looks in Home Assistant the way the panel will draw it.

/** Kinds of layout item this view draws panel-style. Anything else (camera, media, weather, ...)
 * is left to Home Assistant's own card. */
const DRAWN = new Set(["hero", "heading", "light", "switch", "scene", "alloff",
                       "cover", "lock", "fan", "sensor", "binary", "number", "select", "climate"]);
/** Tiles drawn by panel-tiles.js, with the panel's tile of the same name. */
const TILES = new Set(["cover", "lock", "fan", "sensor", "binary", "number", "select", "climate"]);

/**
 * The panel-style part for one layout item, or null when the panel's tile for it isn't drawn here.
 * @param {object} item a layout item from itemsOf()
 * @param {{insideTemp: string, viewTitle: string}} ctx the view's inside temperature sensor and title
 * @returns {object|null} {kind, size, ...} where kind is header | heading | light | switch | button |
 *   hidden, or one of TILES; size is the panel's full | half | third | quarter
 */
export function planItem(item, ctx) {
  if (item.type === "sensor" && item.entity && item.entity === ctx.insideTemp) {
    return { kind: "hidden", why: "Shown in the header as the inside temperature" };
  }
  if (!DRAWN.has(item.type)) return null;
  if (item.type === "hero") return { kind: "header", entity: item.entity, inside: ctx.insideTemp, size: "full" };
  if (item.type === "heading") {
    // The panel drops a heading that only repeats the tab's own name (native/Page.qml).
    const repeat = String(item.title).toLowerCase() === String(ctx.viewTitle || "").toLowerCase();
    return repeat ? { kind: "hidden", why: "Same as the tab name, so the panel leaves it out" }
      : { kind: "heading", title: item.title, size: "full" };
  }
  const icon = item.icon ? `mdi:${item.icon}` : undefined;
  const size = item.size || "half";
  if (item.type === "light") {
    return { kind: "light", entity: item.entity, name: item.name || undefined, icon, power: item.power || undefined, size };
  }
  if (item.type === "switch") return { kind: "switch", entity: item.entity, name: item.name, icon, size };
  if (TILES.has(item.type)) return { kind: item.type, entity: item.entity, name: item.name, icon, size };
  return { kind: "button", entity: item.entity || "", name: item.name, icon, action: item.action || null,
           allOff: item.type === "alloff", size };
}

/**
 * The parts to draw for one card. A card that expands into several items (entities, grid, stack)
 * is drawn panel-style only when every item is; otherwise Home Assistant's own card is used, so
 * nothing on the dashboard ever disappears.
 * @param {object} card the card's config
 * @param {(card: object, skipped: string[]) => object[]} itemsOf the panel's card -> items rule
 * @param {{insideTemp: string, viewTitle: string}} ctx
 * @returns {{native: boolean, panelSkips: boolean, parts: object[]}}
 */
export function planCard(card, itemsOf, ctx) {
  const skipped = [];
  const items = itemsOf(card, skipped);
  if (items.length === 0) return { native: true, panelSkips: true, parts: [] };
  const parts = items.map((it) => planItem(it, ctx));
  if (parts.some((p) => p === null)) return { native: true, panelSkips: false, parts: [] };
  return { native: false, panelSkips: false, parts };
}

/**
 * The view index inside a view path from Home Assistant (["views", 0] or [0]).
 * @param {Array<string|number>|undefined} path
 * @returns {number}
 */
export function viewIndex(path) {
  const n = (path || []).filter((p) => typeof p === "number");
  return n.length ? n[n.length - 1] : 0;
}
