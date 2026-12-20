// Blue pill with the coming-weather note ("Rain from 3 PM"); hidden when the note is empty.
// Used by the Home header and the screensaver so both say the same thing the same way.
import QtQuick 2.15
import "."

Rectangle {
    id: pill
    property string text: ""
    visible: text !== ""
    width: row.width + 24 * Theme.u; height: 32 * Theme.u; radius: height / 2
    color: Theme.blueSoft
    Row {
        id: row
        anchors.centerIn: parent; spacing: 6 * Theme.u
        Icon { size: 16; name: "weather-rainy"; color: Theme.blue; anchors.verticalCenter: parent.verticalCenter }
        Label { size: 14; color: Theme.blue; text: pill.text; anchors.verticalCenter: parent.verticalCenter }
    }
}
