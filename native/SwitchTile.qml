import QtQuick 2.15
import "."

// On/off tile. A full-width tile shows a toggle at the right, so on/off devices read differently
// from dimmable lights; a narrow one keeps the badge and an On/Off line, since a toggle would leave
// no room for the name. A tap anywhere switches it.
Tile {
    id: t
    readonly property bool on: stateText === "on"
    readonly property bool wide: width > 240 * Theme.u
    height: (wide ? 68 : 70) * Theme.u + Theme.grow(wide ? 18 : 29)
    color: pressed ? Theme.cardPressed : (on && !unavailable && !wide ? Theme.onTint : Theme.card)
    onTapped: if (!unavailable) sent(Ha.callService("homeassistant", "toggle", null, entity))

    Rectangle {
        id: badge
        x: Theme.pad; anchors.verticalCenter: parent.verticalCenter
        width: 38 * Theme.u; height: width; radius: width / 2
        visible: !t.wide
        color: t.on ? Theme.amberSoft : Theme.track
        Icon { anchors.centerIn: parent; size: 22; name: t.icon || "power"; color: t.on ? Theme.amber : Theme.textDim }
    }
    Icon {
        id: plainIcon
        x: 22 * Theme.u; anchors.verticalCenter: parent.verticalCenter
        visible: t.wide
        size: 22; name: t.icon || "power"; color: t.on && !t.unavailable ? Theme.amber : Theme.textDim
    }
    Column {
        anchors { left: t.wide ? plainIcon.right : badge.right; leftMargin: (t.wide ? 14 : 10) * Theme.u
                  right: t.wide ? toggle.left : parent.right; rightMargin: Theme.pad; verticalCenter: parent.verticalCenter }
        Label { width: parent.width; text: t.name; size: t.wide ? 18 : 15; font.weight: Font.DemiBold }
        Label { width: parent.width; size: 14; color: t.on ? Theme.amber : Theme.textDim
                visible: !t.wide || t.unavailable
                text: t.unavailable ? "Unavailable" : (t.on ? "On" : "Off") }
    }
    Rectangle {                                        // toggle: knob right and amber when on
        id: toggle
        anchors { right: parent.right; rightMargin: 18 * Theme.u; verticalCenter: parent.verticalCenter }
        width: 52 * Theme.u; height: 30 * Theme.u; radius: height / 2
        visible: t.wide && !t.unavailable
        color: t.on ? Theme.amber : Theme.track
        Rectangle {
            width: 24 * Theme.u; height: width; radius: width / 2
            anchors.verticalCenter: parent.verticalCenter
            x: t.on ? parent.width - width - 3 * Theme.u : 3 * Theme.u
            color: t.on ? Theme.onTint : Theme.textDim
            Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
        }
    }
}
