import QtQuick 2.15
import "."

// On/off toggle, the same look as the one on full-width switch tiles (SwitchTile.qml):
// knob right and amber when on. Purely visual; the row that holds it handles the tap.
Rectangle {
    property bool on: false
    width: 52 * Theme.u; height: 30 * Theme.u; radius: height / 2
    color: on ? Theme.amber : Theme.track
    Behavior on color { ColorAnimation { duration: 150 } }
    Rectangle {
        width: 24 * Theme.u; height: width; radius: width / 2
        anchors.verticalCenter: parent.verticalCenter
        x: parent.on ? parent.width - width - 3 * Theme.u : 3 * Theme.u
        color: Theme.text
        Behavior on x { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    }
}
