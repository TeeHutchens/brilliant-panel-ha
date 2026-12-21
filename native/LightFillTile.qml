import QtQuick 2.15
import "."

// Light tile for LIGHT_TILE=fill (LightTile.qml is the default, with a brightness bar). The whole
// tile is the brightness slider: a tap anywhere switches the light, a clearly sideways drag
// anywhere moves the level from where it is (like dragging the fill's edge; far left = off). The
// tile fills with amber up to the level, ending in a bright edge; a track along the bottom shows
// every dimmable tile can be dragged, even while off. If the entity is this panel's own wired
// load (LOAD_ENTITY), it is controlled locally through the bridge (instant, works without HA).
//
// A light can read "unknown" for a while after any command: brilliant-mqtt holds a BLE-mesh light
// at unknown for 80 s until it confirms the write. Meanwhile the tile shows this tile's own last
// command (for up to INTENT_MS), else the last state HA confirmed, and keeps working. Only a light
// never seen on or off reads as unavailable.
//
// cfg.power (from the layout): the switch that powers these bulbs. While it is off the bulbs are
// unreachable, so the tile says so and a tap switches the power on (the bulbs come on with it).
Tile {
    id: t
    readonly property bool local: Panel.available && entity !== "" && entity === Panel.loadEntity
    readonly property string power: cfg.power || ""
    property bool powerOff: false
    function refreshPower() { var p = power ? Ha.get(power) : null; powerOff = !!p && p.state === "off"; }
    Connections {
        target: Ha
        function onEntityUpdated(id) { if (id === t.power) t.refreshPower(); }
        function onStatesLoaded() { t.refreshPower(); }
    }
    Component.onCompleted: refreshPower()
    readonly property bool needsPower: powerOff && unavailable
    readonly property int intentMs: 120000
    property var intent: null                          // { on, level } of this tile's last command
    property var seen: null                            // { on, level } last confirmed by HA
    readonly property var assumed: intent !== null ? intent : seen
    readonly property bool trusting: assumed !== null && stateText === "unknown"
    // Reads st itself: in this handler the stateText/attrs bindings can still hold the previous
    // state (Qt 5.15 runs it first), which wiped every tap's intent the moment HA went unknown.
    onStChanged: {
        var s = st ? st.state : "unavailable";
        if (s !== "on" && s !== "off") return;
        intent = null;                                 // HA confirmed something
        var b = st.attributes.brightness;
        seen = { on: s === "on", level: s === "on" ? (b !== undefined && b !== null ? b / 255 : 1) : 0 };
    }
    Timer { id: intentTimer; interval: t.intentMs; onTriggered: t.intent = null }
    function remember(isOn, lvl) { intent = { on: isOn, level: lvl }; intentTimer.restart(); }

    readonly property bool on: local ? Panel.on : (trusting ? assumed.on : stateText === "on")
    readonly property real level: local ? Panel.level
        : trusting ? (assumed.on ? assumed.level : 0)
        : (on && attrs.brightness !== undefined && attrs.brightness !== null ? attrs.brightness / 255 : (on ? 1 : 0))
    unavailable: local ? false : (!st || st.state === "unavailable" || (st.state === "unknown" && !trusting))
    height: 64 * Theme.u + Theme.grow(33)
    color: pressed && !dragging ? Theme.cardPressed : Theme.card
    border.color: pending ? Theme.amber : (on && !unavailable ? Theme.litBorder : Theme.border)

    // Drag state. A move past dragStartPx that is dragRatio times more sideways than vertical
    // turns the touch into a brightness drag (anything else scrolls the page); after release the
    // tile keeps showing the dragged level until HA reports it (or HOLD_MS pass). Same rules as
    // isDrag / dragLevel in the Home Assistant card's light-logic.js.
    readonly property real dragStartPx: 16 * Theme.u
    readonly property real dragRatio: 2
    readonly property int holdMs: 3000
    readonly property real edgeLevel: 0.02             // a drag below this switches the light off
    property bool dragging: false
    property bool dragged: false                       // the current touch was a drag, not a tap
    property bool holding: false
    property real live: 0
    property real _x0: 0
    property real _y0: 0
    property real _xs: 0                               // finger x where the drag took over
    property real _start: 0                            // level when the drag took over
    readonly property bool dimmable: local || (attrs.supported_color_modes || ["brightness"])
                                     .some(function (m) { return m !== "onoff"; })
    readonly property real fillLevel: (dragging || holding) ? live : level
    onLevelChanged: holding = false
    Timer { id: holdTimer; interval: t.holdMs; onTriggered: t.holding = false }

    function dragLevel(x) { return Math.max(0, Math.min(1, _start + (x - _xs) / width)); }
    function commit(v) {
        if (local) Panel.setLevel(v);
        else if (v < edgeLevel) { remember(false, level); sent(Ha.callService("light", "turn_off", null, entity)); }
        else { remember(true, v); sent(Ha.callService("light", "turn_on", { brightness_pct: Math.round(v * 100) }, entity)); }
    }

    onTapped: {
        if (dragged) return;                           // the release that ends a drag is not a tap
        if (local) Panel.toggle();
        else if (needsPower) sent(Ha.callService("homeassistant", "turn_on", null, power));
        else if (unavailable) return;
        // An explicit on/off, not light.toggle: HA cannot toggle a light it reads as unknown.
        else if (on) { remember(false, level); sent(Ha.callService("light", "turn_off", null, entity)); }
        else { remember(true, level > edgeLevel ? level : 1); sent(Ha.callService("light", "turn_on", null, entity)); }
    }
    Connections {
        target: t.tapArea
        function onPressed(mouse) { t._x0 = mouse.x; t._y0 = mouse.y; t.dragged = false; t.dragging = false; t.tapArea.preventStealing = false; }
        function onPositionChanged(mouse) {
            if (t.unavailable || !t.dimmable || Panel.multi) return;
            var dx = Math.abs(mouse.x - t._x0), dy = Math.abs(mouse.y - t._y0);
            if (!t.dragging && dx > t.dragStartPx && dx >= t.dragRatio * dy) {
                t.dragging = true; t.dragged = true;
                t._xs = mouse.x; t._start = t.level;
                t.tapArea.preventStealing = true;      // a sideways drag must not scroll the page
            }
            if (t.dragging) t.live = t.dragLevel(mouse.x);
        }
        function onReleased(mouse) {
            if (!t.dragging) return;
            t.dragging = false;
            t.holding = true; holdTimer.restart();
            t.commit(t.live);
        }
        function onCanceled() { t.dragging = false; }
    }

    // Fill: a full-tile rounded wash, clipped to the level, so its left corners stay round and
    // its right side is a straight edge.
    // A low level still shows as a clear sliver of light (at least the corner's width).
    readonly property real minFill: t.radius * 1.5
    Item {
        id: fill
        width: Math.max(t.minFill, t.width * t.fillLevel); height: t.height
        clip: true
        visible: t.fillLevel > 0 && !t.unavailable
        Rectangle {
            width: t.width; height: t.height; radius: t.radius
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Theme.fillFrom }
                GradientStop { position: 1.0; color: Theme.fillTo }
            }
        }
    }
    readonly property bool edgeShown: fill.visible && t.fillLevel < 1
    // The edge passing under the name is dimmed so the name stays readable (edgeBehindText in
    // the Home Assistant card's light-logic.js does the same).
    readonly property real edgeTextGap: 4 * Theme.u
    readonly property real edgeDimOpacity: 0.3
    readonly property bool edgeBehindText: fill.width >= textCol.x - edgeTextGap
                                           && fill.width <= textCol.x + nameLabel.contentWidth + edgeTextGap
    Rectangle {                                        // soft light just past the edge
        x: fill.width; width: 22 * Theme.u; height: t.height
        visible: t.edgeShown && fill.width < t.width - t.radius - width
        opacity: t.edgeBehindText ? t.edgeDimOpacity : 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Theme.glow }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }
    Rectangle {                                        // the bright edge
        x: fill.width - width; width: 3 * Theme.u; height: t.height
        visible: t.edgeShown
        opacity: t.edgeBehindText ? t.edgeDimOpacity : 1
        color: Theme.filament
    }

    // Track: shows the tile is a slider even while off; the notch marks the level while on.
    Rectangle {
        id: track
        x: Theme.pad; width: t.width - 2 * Theme.pad
        y: t.height - 11 * Theme.u - height; height: 3 * Theme.u; radius: height / 2
        color: Theme.trackLine
        visible: t.dimmable && !t.unavailable && !t.needsPower
        Rectangle {
            // Sits on the fill's bright edge (fill.width is measured from the tile's left edge).
            x: Math.max(0, Math.min(track.width - width, fill.width - track.x - width / 2))
            anchors.verticalCenter: parent.verticalCenter
            width: 6 * Theme.u; height: 14 * Theme.u; radius: width / 2
            color: Theme.filament
            visible: t.on || t.dragging
        }
    }

    Column {
        id: textCol
        anchors { left: parent.left; leftMargin: Theme.pad; right: bulb.left; rightMargin: 10 * Theme.u
                  verticalCenter: parent.verticalCenter; verticalCenterOffset: -7 * Theme.u }
        spacing: 0
        // Narrow tiles (half width, large TEXT_SCALE): shrink the name to fit, down to the bar
        // tile's name size (15), before cutting it off with "...".
        Label { id: nameLabel; width: parent.width; text: t.name; size: 19; font.weight: Font.DemiBold
                fontSizeMode: Text.HorizontalFit; minimumPixelSize: 15 * Theme.u * Theme.textScale }
        Label { width: parent.width; size: 14; color: t.on || t.dragging ? Theme.amber : Theme.textDim
                text: t.needsPower ? "Power off · tap to turn on" : t.unavailable ? "Unavailable"
                      : ((t.fillLevel > t.edgeLevel ? Math.round(t.fillLevel * 100) + "%" : "Off") + (t.local ? " · this switch" : "")) }
    }
    Icon {
        id: bulb
        anchors { right: parent.right; rightMargin: Theme.pad; verticalCenter: parent.verticalCenter; verticalCenterOffset: -7 * Theme.u }
        size: 26
        name: t.icon || (t.on ? "lightbulb" : "lightbulb-outline")
        color: t.on && !t.unavailable ? Theme.amber : Theme.textDim
    }
}
