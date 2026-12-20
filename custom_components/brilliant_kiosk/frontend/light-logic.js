// What the Brilliant light card decides, kept free of the DOM so it can be tested with `node --test`.
// Mirrors native/LightTile.qml: a tap switches the light, a sideways drag sets the level, and while
// Home Assistant reads a light "unknown" the card trusts its own last command, then the last state
// it saw confirmed.

/** Movement (CSS px) a touch may make and still count as a tap. */
export const DRAG_PX = 8;
/** Sideways movement (CSS px) that turns a touch into a brightness drag. */
export const DRAG_START_PX = 16;
/** A drag must be this many times more sideways than vertical, so a slightly diagonal scroll
 * through a list of lights doesn't dim one of them. */
export const DRAG_RATIO = 2;
/** A drag released below this level switches the light off. */
export const EDGE_LEVEL = 0.02;
/** How long (ms) the card trusts its own command while HA reads the light "unknown". */
export const INTENT_MS = 120000;
/** How long (ms) the card keeps showing a dragged level while waiting for HA to report it. */
export const HOLD_MS = 3000;

const MAX_BRIGHTNESS = 255;
const ON_OFF_ONLY = "onoff";

/**
 * The level (0..1) for a finger at `x` CSS px from the card's left edge.
 * @param {number} x
 * @param {number} width the card's width in CSS px
 * @returns {number}
 */
export function levelAt(x, width) {
  return Math.max(0, Math.min(1, x / width));
}

/**
 * The level for a drag that started at `startLevel` and has moved `dx` CSS px: the fill moves
 * with the finger from where it was, instead of jumping to wherever the finger landed.
 * @param {number} startLevel 0..1
 * @param {number} dx
 * @param {number} width the card's width in CSS px
 * @returns {number}
 */
export function dragLevel(startLevel, dx, width) {
  return Math.round(Math.max(0, Math.min(1, startLevel + dx / width)) * 1000) / 1000;
}

/**
 * Whether a touch that moved `dx`, `dy` CSS px is a brightness drag: clearly sideways and past
 * DRAG_START_PX. Anything else is left to the page so it still scrolls.
 * @returns {boolean}
 */
export function isDrag(dx, dy) {
  return Math.abs(dx) > DRAG_START_PX && Math.abs(dx) >= DRAG_RATIO * Math.abs(dy);
}

/**
 * Whether a touch that moved `dx`, `dy` CSS px in total is a tap: it stayed within DRAG_PX.
 * A swipe that scrolled the page, or a sideways move on a light that cannot dim, is not.
 * @returns {boolean}
 */
export function isTap(dx, dy) {
  return Math.hypot(dx, dy) <= DRAG_PX;
}

/**
 * Whether the light can be dimmed (any colour mode other than plain on/off).
 * @param {object | undefined} stateObj the light's HA state object
 * @returns {boolean}
 */
export function isDimmable(stateObj) {
  const modes = stateObj?.attributes?.supported_color_modes ?? [];
  return modes.some((mode) => mode !== ON_OFF_ONLY);
}

/**
 * What the card shows and acts on.
 * @param {object | undefined} stateObj the light's HA state object
 * @param {{on: boolean, level: number, at: number} | null} intent the card's last command
 * @param {{on: boolean, level: number} | null} seen the last on/off state HA confirmed
 * @param {number} now current time in ms
 * @returns {{on: boolean, level: number, unavailable: boolean}}
 */
export function effective(stateObj, intent, seen, now) {
  const state = stateObj?.state;
  if (state === "on" || state === "off") {
    const on = state === "on";
    const brightness = stateObj.attributes?.brightness;
    const level = on ? (brightness === undefined || brightness === null ? 1 : brightness / MAX_BRIGHTNESS) : 0;
    return { on, level, unavailable: false };
  }
  if (state === "unknown") {
    const recent = intent && now - intent.at < INTENT_MS ? intent : null;
    const assumed = recent ?? seen;
    if (assumed) return { on: assumed.on, level: assumed.on ? assumed.level : 0, unavailable: false };
  }
  return { on: false, level: 0, unavailable: true };
}

/**
 * The service call for a tap, or null when a tap can do nothing. An explicit on/off, not
 * light.toggle: HA cannot toggle a light it reads as unknown.
 * @param {{entity: string, power?: string, powerState?: string,
 *          eff: {on: boolean, unavailable: boolean}}} args
 * @returns {{domain: string, service: string, entity_id: string} | null}
 */
export function tapAction({ entity, power, powerState, eff }) {
  if (eff.unavailable) {
    return power && powerState === "off"
      ? { domain: "homeassistant", service: "turn_on", entity_id: power }
      : null;
  }
  return { domain: "light", service: eff.on ? "turn_off" : "turn_on", entity_id: entity };
}

/**
 * The service call for a drag released at `level` (0..1).
 * @param {string} entity
 * @param {number} level
 * @returns {{domain: string, service: string, entity_id: string, data?: object}}
 */
export function levelAction(entity, level) {
  if (level < EDGE_LEVEL) return { domain: "light", service: "turn_off", entity_id: entity };
  return { domain: "light", service: "turn_on", entity_id: entity, data: { brightness_pct: Math.round(level * 100) } };
}

/** Room either side of the name (px) inside which the bright edge counts as behind the text. */
export const EDGE_TEXT_GAP = 8;

/**
 * True while the fill's bright edge (at x, px from the tile's left) passes under the name, which
 * spans textLeft..textRight. The card then dims the edge so the name stays readable.
 */
export function edgeBehindText(x, textLeft, textRight) {
  return x >= textLeft - EDGE_TEXT_GAP && x <= textRight + EDGE_TEXT_GAP;
}
