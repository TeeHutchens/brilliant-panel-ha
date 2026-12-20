// Scene/script button, or an action button (cfg.action). type "alloff" turns off every light (tap twice).
import QtQuick 2.15
import "."

Tile {
    id: t
    property bool flash: false
    property bool armed: false
    readonly property bool allOff: cfg.type === "alloff"
    height: 70 * Theme.u + Theme.grow(13)
    opacity: 1
    color: flash ? Theme.amberSoft : (armed ? "#3a1f1f" : (pressed ? Theme.cardPressed : Theme.card))

    onTapped: {
        if (allOff) {
            if (!armed) { armed = true; disarm.restart(); return; }
            armed = false;
            sent(Ha.callService("light", "turn_off", null, "all"));
        } else if (cfg.action) {          // button card with a perform-action (from an HA dashboard)
            sent(Ha.callService(cfg.action.domain, cfg.action.service, cfg.action.data, cfg.action.target));
        } else {
            var d = entity.split(".")[0];
            if (d === "button" || d === "input_button") sent(Ha.callService(d, "press", null, entity));
            else sent(Ha.callService(d === "script" ? "script" : "scene", "turn_on", null, entity));
        }
        flash = true; unflash.restart();
    }
    Timer { id: unflash; interval: 600; onTriggered: t.flash = false }
    Timer { id: disarm; interval: 3000; onTriggered: t.armed = false }

    // Same layout as the other tiles: icon badge on the left, then the name. Amber only while it
    // runs (amber means "light on" everywhere else); red while "all off" waits for its second tap.
    Rectangle {
        id: badge
        x: Theme.pad; anchors.verticalCenter: parent.verticalCenter
        width: 38 * Theme.u; height: width; radius: width / 2
        color: t.armed ? "#4a2424" : (t.flash ? Theme.amberSoft : Theme.track)
        Icon { anchors.centerIn: parent; size: 22; name: t.icon || "palette"
               color: t.armed ? Theme.red : (t.flash ? Theme.amber : Theme.textDim) }
    }
    Column {
        anchors { left: badge.right; leftMargin: 12 * Theme.u; right: parent.right; rightMargin: Theme.pad
                  verticalCenter: parent.verticalCenter }
        Label { width: parent.width; size: 17; font.weight: Font.DemiBold; text: t.name }
        Label { width: parent.width; size: 14; visible: t.armed || t.allOff
                color: t.armed ? Theme.red : Theme.textDim
                text: t.armed ? "Tap again to turn every light off" : "Tap twice" }
    }
}
