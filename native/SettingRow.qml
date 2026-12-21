import QtQuick 2.15
import "."

// One row of the Settings tab: icon, title and a status line on the left, a control on the right
// (whatever is declared inside the row), or under the text when `controlBelow` is set (for wide
// controls such as a row of choices). `enabled: false` dims the row and ignores taps;
// `tapped()` fires for a tap anywhere on an enabled row (a toggle row flips on that).
Rectangle {
    id: row
    property string icon: ""
    property string title: ""
    property string status: ""
    property bool active: false          // amber icon, like an "on" tile
    property bool controlBelow: false
    property int statusLines: 2
    default property alias control: slot.data
    signal tapped()

    width: parent ? parent.width : 0
    height: Math.max(76 * Theme.u + Theme.grow(18), textCol.height + 36 * Theme.u) + (controlBelow ? slot.height + 14 * Theme.u : 0)
    radius: Theme.radius
    color: area.pressed && row.enabled ? Theme.cardPressed : Theme.card
    border.color: Theme.border; border.width: 1
    opacity: enabled ? 1 : 0.5

    Icon {
        id: ico
        x: 22 * Theme.u; anchors.verticalCenter: textCol.verticalCenter
        size: 24; name: row.icon; color: row.active && row.enabled ? Theme.amber : Theme.textDim
    }
    Column {
        id: textCol
        anchors { left: ico.right; leftMargin: 16 * Theme.u
                  right: row.controlBelow ? parent.right : slot.left; rightMargin: Theme.pad }
        y: row.controlBelow ? 18 * Theme.u : (row.height - height) / 2
        spacing: 2 * Theme.u
        Label { width: parent.width; text: row.title; size: 18; font.weight: Font.DemiBold }
        Label { width: parent.width; text: row.status; size: 14; color: Theme.textDim; visible: text !== ""
                wrapMode: Text.WordWrap; maximumLineCount: row.statusLines }
    }
    MouseArea { id: area; anchors.fill: parent; enabled: row.enabled; onClicked: row.tapped() }
    Item {                                    // the control, above the tap area
        id: slot
        x: row.controlBelow ? textCol.x : row.width - width - 18 * Theme.u
        y: row.controlBelow ? textCol.y + textCol.height + 12 * Theme.u : (row.height - height) / 2
        // A hidden control (a locked row's toggle) takes no room from the text.
        width: visibleChildren.length ? childrenRect.width : 0; height: childrenRect.height
    }
}
