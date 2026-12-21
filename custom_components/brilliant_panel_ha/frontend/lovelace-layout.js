// GENERATED COPY of native/LovelaceLayout.js for the browser (custom:brilliant-panel-view); do not edit.
// Edit native/LovelaceLayout.js and copy it here with an export line: tests/js/lovelace-layout.test.mjs checks they match.
// Convert a Home Assistant dashboard (Lovelace config) into the native panel layout, so the
// screens can be edited in HA's own drag-and-drop dashboard editor.
//
// Mapping (see README "Editing the screens"):
//   view                    -> tab (title, icon). A view whose URL/path is "music" (or "sonos") -> the Music tab,
//                              with every media_player on it as a speaker.
//                              A view whose path is "screensaver" is no tab: it holds the screensaver's
//                              settings for Home Assistant, and its weather card picks the screensaver's
//                              weather (layout.screensaverWeather; otherwise the Home weather is used).
//                              A view whose path is "settings" is no tab either: it is the dashboard's
//                              Settings view in Home Assistant (names, icons, photos; web only).
//   heading card            -> starts a titled section
//   tile / button / entity  -> a tile; kind comes from the entity's domain
//   weather-forecast card   -> the clock/weather hero; a temperature sensor in the same section
//                              becomes the hero's "inside" temperature; show_forecast: false
//                              drops the 5-day strip (today's high joins the condition instead)
//   button that runs light.turn_off on "all"  -> the All-off button (tap twice)
//   button with any other perform-action      -> an action button
//   entities / grid / vertical-stack cards    -> flattened into sections
//   conditional card        -> its inner card; its conditions count as visibility (see powerOf),
//                              otherwise the card is always shown
//   custom:brilliant-light-card -> a light tile; its power: is the entity that powers the bulbs
//   custom:brilliant-header-card -> the hero; its inside: is the inside temperature
//   any other card with no entity -> skipped, and listed in layout.skipped (logged by main.qml)
//   grid_options.columns 12/6/4/3            -> full / half / third / quarter width
//   light tile whose visibility needs a switch/light "on" -> that entity powers the bulbs: while
//                              it is off the tile offers to switch it on (see powerOf)


function stripMdi(i) { return i ? String(i).replace(/^mdi:/, "") : ""; }

/** The view path that holds the screensaver's settings instead of being a tab. */
var SCREENSAVER_PATH = "screensaver";
/** The view path of the dashboard's Settings view (Home Assistant only, never a tab). */
var SETTINGS_PATH = "settings";

var DEFAULT_SIZE = { light: "half", "switch": "half", scene: "quarter", climate: "half",
                     media: "full", sensor: "third", binary: "half", alloff: "quarter",
                     cover: "half", lock: "quarter", fan: "half", number: "half", select: "half", camera: "full" };

function sizeOf(card, kind) {
    var c = card.grid_options && card.grid_options.columns;
    if (c === "full") return "full";
    if (typeof c === "number") return c >= 12 ? "full" : c >= 6 ? "half" : c >= 4 ? "third" : "quarter";
    return DEFAULT_SIZE[kind] || "half";
}

function kindFor(entity) {
    var d = String(entity || "").split(".")[0];
    if (d === "light") return "light";
    if (d === "cover" || d === "valve") return "cover";
    if (d === "lock") return "lock";
    if (d === "fan" || d === "humidifier") return "fan";
    if (d === "number" || d === "input_number") return "number";
    if (d === "select" || d === "input_select") return "select";
    if (["switch", "input_boolean", "automation", "siren"].indexOf(d) >= 0) return "switch";
    if (["scene", "script", "button", "input_button"].indexOf(d) >= 0) return "scene";
    if (d === "climate") return "climate";
    if (d === "camera") return "camera";
    if (d === "media_player") return "media";
    if (d === "binary_sensor") return "binary";
    if (d === "weather") return "weather";
    return "sensor";
}

// Returns {domain, service, data, target} for a perform-action / call-service tap action, or null.
function actionOf(card) {
    var t = card.tap_action;
    if (!t || (t.action !== "perform-action" && t.action !== "call-service")) return null;
    var svc = String(t.perform_action || t.service || "").split(".");
    if (svc.length !== 2) return null;
    return { domain: svc[0], service: svc[1], data: t.data || t.service_data || null,
             target: (t.target && t.target.entity_id) || (t.data && t.data.entity_id) || null };
}

// The entity that powers a light's bulbs: a tile shown only while a switch or light is "on"
// (HA visibility condition) needs that entity on to work at all, e.g. smart bulbs on a wall switch.
function powerOf(card) {
    var v = card.visibility || [];
    for (var i = 0; i < v.length; i++) {
        var c = v[i], e = String(c.entity || "");
        if (c.condition === "state" && c.state === "on" && /^(switch|light)\./.test(e)) return e;
    }
    return "";
}

// One card -> zero or more items (entities/grid/stack cards expand). Item = layout tile spec.
// Cards that give nothing are named in `skipped` (an array) so the panel can log them.
function itemsOf(card, skipped) {
    if (!card || typeof card !== "object") return [];
    var out = [];
    if (card.type === "conditional" && card.card) {
        var inner = Object.assign({}, card.card,
            { visibility: (card.card.visibility || []).concat(card.conditions || []) });
        return itemsOf(inner, skipped);
    }
    if (card.type === "custom:brilliant-header-card")
        return [{ type: "hero", entity: card.entity || "", forecast: false, inside: card.inside || "" }];
    if (card.type === "entities" || card.type === "glance") {
        (card.entities || []).forEach(function (e) {
            if (typeof e === "string") e = { entity: e };
            if (e && e.entity) out = out.concat(itemsOf({ type: "tile", entity: e.entity, name: e.name, icon: e.icon }, skipped));
        });
        return out;
    }
    if (card.type === "grid" || card.type === "vertical-stack" || card.type === "horizontal-stack") {
        (card.cards || []).forEach(function (c) { out = out.concat(itemsOf(c, skipped)); });
        return out;
    }
    if (card.type === "weather-forecast") return [{ type: "hero", entity: card.entity || "", forecast: card.show_forecast !== false }];
    if ((card.type === "picture-entity" || card.type === "picture-glance") && (card.camera_image || card.entity)) {
        var cam = String(card.camera_image || card.entity);      // picture cards showing a camera
        if (cam.indexOf("camera.") === 0)
            return [{ type: "camera", entity: cam, name: card.name || card.title || "", icon: stripMdi(card.icon), size: sizeOf(card, "camera") }];
    }
    if (card.type === "heading") return [{ type: "heading", title: card.heading || "" }];

    var act = actionOf(card);
    if (act) {
        var all = act.domain === "light" && act.service === "turn_off" &&
                  (act.target === "all" || (act.target && act.target[0] === "all"));
        var kind = all ? "alloff" : "scene";
        return [{ type: kind, name: card.name || (all ? "All off" : ""), icon: stripMdi(card.icon) ||
                  (all ? "lightbulb-group-off-outline" : ""), size: sizeOf(card, kind), action: all ? undefined : act }];
    }
    if (!card.entity) { if (skipped) skipped.push(String(card.type || "card")); return []; }
    var k = kindFor(card.entity);
    if (k === "weather") return [{ type: "hero", entity: card.entity }];
    var it = { type: k, entity: card.entity, name: card.name || "", icon: stripMdi(card.icon), size: sizeOf(card, k) };
    if (k === "light") it.power = card.power || powerOf(card);
    if (k === "media") it.onlyPlaying = card.type === "tile";   // tile = only while playing; media-control = always
    return [it];
}

// Lovelace config -> { weather, insideTemp, pages: [...] }. nameOf(entity) gives HA friendly names.
function convert(config, nameOf) {
    var layout = { weather: "", insideTemp: "", screensaverWeather: "", pages: [], source: "ha", skipped: [] };
    (config.views || []).forEach(function (view) {
        var page = { title: view.title || "Page", icon: stripMdi(view.icon) || "view-dashboard" };
        // Gather every card in order, as groups: one per HA section; a view with a plain card list
        // (masonry, custom:brilliant-panel-view) is one group, like a single section, so a sensor
        // after the weather card still joins the header. A titled entities/grid card opens a heading.
        var groups = [];
        if (view.sections) view.sections.forEach(function (s) { groups.push(s.cards || []); });
        if (view.cards) {
            var list = [];
            view.cards.forEach(function (c) {
                if ((c.type === "entities" || c.type === "grid") && c.title) list.push({ type: "heading", heading: c.title });
                list.push(c);
            });
            groups.push(list);
        }

        var vpath = String(view.path || "").toLowerCase();
        if (vpath === SETTINGS_PATH) return;
        if (vpath === SCREENSAVER_PATH) {
            groups.forEach(function (g) { g.forEach(function (c) { itemsOf(c, []).forEach(function (it) {
                if (it.type === "hero" && it.entity && !layout.screensaverWeather) layout.screensaverWeather = it.entity;
            }); }); });
            return;
        }
        if (vpath === "music" || vpath === "sonos") {
            page.type = "music"; page.speakers = [];
            groups.forEach(function (g) { g.forEach(function (c) { itemsOf(c, layout.skipped).forEach(function (it) {
                if (it.type === "media") page.speakers.push({ entity: it.entity, name: it.name || nameOf(it.entity) });
            }); }); });
            layout.pages.push(page);
            return;
        }

        page.sections = [];
        groups.forEach(function (g) {
            var items = [];
            g.forEach(function (c) { items = items.concat(itemsOf(c, layout.skipped)); });
            var cur = null;
            var hero = null;
            items.forEach(function (it) {
                if (it.type === "heading") { cur = { title: it.title, items: [] }; page.sections.push(cur); return; }
                if (it.type === "hero") {
                    if (it.entity && !layout.weather) layout.weather = it.entity;
                    if (it.inside && !layout.insideTemp) layout.insideTemp = it.inside;
                    hero = { type: "hero", forecast: it.forecast !== false }; page.sections.push(hero); cur = null; return;
                }
                // A temperature sensor next to the weather card is the hero's inside temperature.
                if (hero && it.type === "sensor" && !layout.insideTemp && !cur) { layout.insideTemp = it.entity; return; }
                if (!cur) { cur = { title: "", items: [] }; page.sections.push(cur); }
                cur.items.push(it);
            });
        });
        page.sections = page.sections.filter(function (s) { return s.type === "hero" || s.items.length > 0; });
        page.sections.forEach(function (s) {
            if (s.items && s.items.every(function (i) { return i.type === "media" && i.onlyPlaying; }))
                s.hideWhenEmpty = true;
        });
        layout.pages.push(page);
    });
    return layout;
}
export { convert, itemsOf, kindFor, SCREENSAVER_PATH, SETTINGS_PATH };
