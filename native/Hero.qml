// Home header card: big clock and current temperature, date, one weather line (condition, high,
// inside), alarm and locks, a rain pill when rain is coming, and the 5-day forecast.
import QtQuick 2.15
import "."
import "WeatherNote.js" as WeatherNote

Item {
    id: hero
    property string weatherEntity: ""
    property string insideEntity: ""
    property var w: null
    property var inside: null
    property var forecast: []
    property bool showForecast: true      // false: no 5-day strip; today's high joins the condition
    property var hourly: []
    readonly property string note: WeatherNote.note(hourly, w ? w.state : "", 12)
    property date now: new Date()
    height: col.height

    readonly property var condIcon: ({
        "clear-night": "weather-night", "cloudy": "weather-cloudy", "exceptional": "alert-circle-outline",
        "fog": "weather-fog", "hail": "weather-hail", "lightning": "weather-lightning",
        "lightning-rainy": "weather-lightning-rainy", "partlycloudy": "weather-partly-cloudy",
        "pouring": "weather-pouring", "rainy": "weather-rainy", "snowy": "weather-snowy",
        "snowy-rainy": "weather-snowy-rainy", "sunny": "weather-sunny", "windy": "weather-windy",
        "windy-variant": "weather-windy-variant" })
    readonly property var condText: ({
        "clear-night": "Clear", "partlycloudy": "Partly cloudy", "lightning-rainy": "Storms",
        "snowy-rainy": "Sleet", "windy-variant": "Windy", "exceptional": "Alert" })
    function cond(s) { return condText[s] || (s ? s.charAt(0).toUpperCase() + s.slice(1) : ""); }

    function refresh() {
        w = Ha.get(weatherEntity);
        inside = Ha.get(insideEntity);
    }
    function loadForecast() {
        if (!weatherEntity) return;
        Ha.getForecast(weatherEntity, "daily", function (l) { hero.forecast = l.slice(0, 5); });
        Ha.getForecast(weatherEntity, "hourly", function (l) { hero.hourly = l.slice(0, 12); });
    }
    Connections {
        target: Ha
        function onEntityUpdated(id) { if (id === hero.weatherEntity || id === hero.insideEntity) hero.refresh(); }
        function onStatesLoaded() { hero.refresh(); hero.loadForecast(); }
    }
    Timer { interval: 1000; running: true; repeat: true; onTriggered: hero.now = new Date() }
    Timer { interval: 30 * 60 * 1000; running: true; repeat: true; onTriggered: hero.loadForecast() }
    Component.onCompleted: { refresh(); if (Ha.connected) loadForecast(); }

    Column {
        id: col
        width: parent.width
        spacing: 12 * Theme.u

        // The header card: same inset, corners and left text edge as the tiles below it, so it
        // reads as the first tile of the page rather than a banner on top of it.
        Item {
            id: card
            width: parent.width
            height: inner.height + 2 * Theme.pad
            // BETA: animated sky behind the clock and current weather (WEATHER_FX in kiosk.env).
            Rectangle { anchors.fill: parent; radius: Theme.radius; color: Theme.card; border.color: Theme.border; border.width: 1 }
            Sky {
                anchors.fill: parent
                radius: Theme.radius
                condition: hero.w ? hero.w.state : ""
                running: hero.visible
                onTapped: Panel.showWeather()
            }
            Item {
                id: inner
                x: Theme.pad; y: Theme.pad
                width: parent.width - 2 * Theme.pad
                height: rain.visible ? rain.y + rain.height : rain.y - rainGap
                readonly property real rainGap: 10 * Theme.u

                Label { id: clock; size: 64; font.weight: Font.Light; text: Qt.formatTime(hero.now, "h:mm AP").replace(/\s*[AP]M$/i, "") }
                Row {                                   // current conditions, level with the clock
                    anchors { right: parent.right; verticalCenter: clock.verticalCenter }
                    spacing: 8 * Theme.u
                    Icon { size: 40; color: Theme.text; anchors.verticalCenter: parent.verticalCenter
                           name: hero.w ? (hero.condIcon[hero.w.state] || "weather-cloudy") : "weather-cloudy" }
                    Label { size: 40; font.weight: Font.Light; anchors.verticalCenter: parent.verticalCenter
                            text: hero.w ? Math.round(hero.w.attributes.temperature) + "°" : "--" }
                }
                Label { id: date; anchors.top: clock.bottom; size: 16; color: Theme.textDim; text: Qt.formatDate(hero.now, "dddd, MMMM d") }
                // One line for the rest of the weather: condition · today's high · inside.
                Label {
                    id: wline
                    anchors { top: date.bottom; topMargin: 4 * Theme.u }
                    width: parent.width
                    size: 15; color: Theme.textDim
                    text: [hero.w ? hero.cond(hero.w.state) : "",
                           !hero.showForecast && hero.w && hero.forecast.length > 0 ? "high " + Math.round(hero.forecast[0].temperature) + "°" : "",
                           hero.inside ? "inside " + Math.round(parseFloat(hero.inside.state)) + "°" : ""]
                          .filter(function (x) { return x !== ""; }).join("  ·  ")
                }
            // Ring Alarm mode from Brilliant's own Ring integration (read-only).
            Row {
                id: alarmRow
                readonly property var a: Panel.ringAlarm
                readonly property string st: a ? a.state : ""
                readonly property color tint: st.indexOf("alarm") >= 0 ? Theme.red
                                              : (st.indexOf("armed") === 0 ? Theme.amber : Theme.green)
                anchors { top: wline.bottom; topMargin: 6 * Theme.u; left: parent.left }
                visible: !!a && st !== "unknown"
                spacing: 6 * Theme.u
                width: visible ? implicitWidth : 0
                Icon { size: 18; name: alarmRow.st.indexOf("alarm") >= 0 ? "shield-alert" : (alarmRow.st.indexOf("armed") === 0 ? "shield-lock" : "shield-home-outline")
                       color: alarmRow.tint; anchors.verticalCenter: parent.verticalCenter }
                Label { size: 15; color: alarmRow.tint; anchors.verticalCenter: parent.verticalCenter
                        text: "Alarm · " + ({ disarmed: "Disarmed", armed_home: "Armed home", armed_away: "Armed away",
                                              armed_night: "Armed night", disarming: "Disarming…",
                                              disarmed_not_ready: "Not ready", intrusion_alarm: "INTRUSION",
                                              fire_alarm: "FIRE", carbon_monoxide_alarm: "CO ALARM",
                                              medical_alarm: "MEDICAL", police_alarm: "POLICE",
                                              armed_away_bypass: "Armed away (bypass)", armed_home_bypass: "Armed home (bypass)",
                                              disarmed_bypass: "Disarmed (bypass)", disabled: "Off" })[alarmRow.st] || alarmRow.st }
            }
            MouseArea { anchors { fill: alarmRow; margins: -10 * Theme.u } enabled: alarmRow.visible; onClicked: Panel.showSecurity() }
            // Door locks from Brilliant's Schlage integration.
            Row {
                id: lockRow
                anchors { top: alarmRow.visible ? alarmRow.bottom : wline.bottom; topMargin: 6 * Theme.u; left: parent.left }
                visible: Panel.locks.length > 0
                spacing: 14 * Theme.u
                Repeater {
                    model: Panel.locks
                    // Tap: lock at once; unlocking needs a second tap within 3 s.
                    Item {
                        id: lk
                        width: lkRow.width; height: lkRow.height
                        property bool confirm: false
                        property bool pending: false
                        readonly property bool locked: modelData.state === "locked"
                        readonly property color tint: lk.confirm ? Theme.red : (modelData.state === "locked" ? Theme.green : (modelData.state === "jammed" ? Theme.red : Theme.amber))
                        onLockedChanged: pending = false
                        Timer { id: lkConfirm; interval: 3000; onTriggered: lk.confirm = false }
                        Timer { id: lkPending; interval: 15000; onTriggered: lk.pending = false }
                        Row {
                            id: lkRow
                            spacing: 4 * Theme.u
                            opacity: lk.pending ? 0.5 : 1
                            Icon { size: 18; anchors.verticalCenter: parent.verticalCenter; color: lk.tint
                                   name: modelData.state === "locked" ? "lock" : (modelData.state === "jammed" ? "lock-alert" : "lock-open-variant") }
                            Label { size: 15; anchors.verticalCenter: parent.verticalCenter; color: lk.tint
                                    text: lk.confirm ? "Tap again to unlock"
                                          : modelData.name.charAt(0).toUpperCase() + modelData.name.slice(1) + " · "
                                            + (lk.pending ? (lk.locked ? "Unlocking…" : "Locking…")
                                               : (modelData.state === "locked" ? "Locked" : modelData.state === "jammed" ? "Jammed" : "Unlocked")) }
                        }
                        MouseArea { anchors { fill: parent; margins: -10 * Theme.u } onClicked: Panel.showSecurity() }
                    }
                }
            }
                // Coming weather worth knowing (rain soon), only when there is some.
                RainPill {
                    id: rain
                    y: (lockRow.visible ? lockRow.y + lockRow.height : alarmRow.visible ? alarmRow.y + alarmRow.height : wline.y + wline.height) + inner.rainGap
                    text: hero.note
                }
            }
        }

        Rectangle {
            width: parent.width; height: 92 * Theme.u; radius: Theme.radius
            color: Theme.card; border.color: Theme.border; border.width: Math.max(1, Theme.u * 0.5)
            visible: hero.showForecast && hero.forecast.length > 0
            Row {
                anchors.fill: parent; anchors.margins: 8 * Theme.u
                Repeater {
                    model: hero.forecast
                    Column {
                        width: parent.width / Math.max(1, hero.forecast.length)
                        spacing: 2 * Theme.u
                        Label { anchors.horizontalCenter: parent.horizontalCenter; size: 12; color: Theme.textDim
                                text: Qt.formatDate(new Date(modelData.datetime), "ddd") }
                        Icon { anchors.horizontalCenter: parent.horizontalCenter; size: 24; color: Theme.text
                               name: hero.condIcon[modelData.condition] || "weather-cloudy" }
                        Label { anchors.horizontalCenter: parent.horizontalCenter; size: 13
                                text: Math.round(modelData.temperature) + "° " }
                        Label { anchors.horizontalCenter: parent.horizontalCenter; size: 11; color: Theme.textDim
                                text: modelData.templow !== undefined ? Math.round(modelData.templow) + "°" : "" }
                    }
                }
            }
        }
    }
}
