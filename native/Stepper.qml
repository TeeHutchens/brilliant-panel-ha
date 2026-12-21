import QtQuick 2.15
import "."

// − value + control for a Settings row (the screensaver's timings and brightness). Taps add up and
// are sent once, after a pause (`committed(value)`), so five quick taps restart the display once,
// the same pause as the number tile's − / + buttons (NumberTile.qml).
Row {
    id: st
    property int value: 0                // the saved value
    property int from: 0
    property int to: 100
    property int step: 1
    property string suffix: ""
    property int pending: value          // what the taps so far add up to
    readonly property int pauseMs: 900
    signal committed(int value)

    onValueChanged: if (!commit.running) pending = value
    spacing: 6 * Theme.u

    function bump(d) {
        pending = Math.max(from, Math.min(to, pending + d * step));
        commit.restart();
    }
    Timer { id: commit; interval: st.pauseMs; onTriggered: if (st.pending !== st.value) st.committed(st.pending) }

    component StepButton: Rectangle {
        property int dir: 1
        readonly property bool can: st.enabled && (dir < 0 ? st.pending > st.from : st.pending < st.to)
        width: 44 * Theme.u; height: 40 * Theme.u; radius: 12 * Theme.u
        color: pm.pressed && can ? Theme.cardPressed : Theme.track
        Icon { anchors.centerIn: parent; size: 20; name: parent.dir < 0 ? "minus" : "plus"
               color: parent.can ? Theme.text : Theme.textFaint }
        MouseArea { id: pm; anchors.fill: parent; enabled: parent.can; onClicked: if (!Panel.multi) st.bump(parent.dir) }
    }

    StepButton { dir: -1 }
    Label {
        width: 76 * Theme.u; height: 40 * Theme.u
        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        text: st.pending + st.suffix; size: 16; font.weight: Font.DemiBold
        color: commit.running ? Theme.amber : Theme.text
    }
    StepButton { dir: 1 }
}
