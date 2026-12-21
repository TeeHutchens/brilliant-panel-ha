// Photo screensaver: crossfading slideshow of the panel's photos with a clock and current weather.
// Weather comes from the layout's weather entity; SCREENSAVER_WEATHER=0 in kiosk.env hides it.
// Playlist: /run/ha-kiosk-display/photos.txt (written by ha-kiosk-display.sh).
// Shown while the display state is "photos"; the waking tap is swallowed by main.qml.
import QtQuick 2.15
import "."
import "WeatherNote.js" as WeatherNote

Rectangle {
    id: ss
    color: Theme.photoBg
    property bool active: false
    property int photoSecs: 15
    property var photos: []
    property int pos: 0
    property bool frontIsA: true
    property date now: new Date()
    property string weatherEntity: ""
    property bool showWeather: true
    property var w: null
    property var today: null
    property var hourly: []
    readonly property string note: WeatherNote.note(hourly, w ? w.state : "", 12)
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
    function loadWeather() {
        w = weatherEntity ? Ha.get(weatherEntity) : null;
        if (!weatherEntity || !showWeather) return;
        Ha.getForecast(weatherEntity, "daily", function (l) { ss.today = l.length ? l[0] : null; });
        Ha.getForecast(weatherEntity, "hourly", function (l) { ss.hourly = l.slice(0, 12); });
    }
    Connections {
        target: Ha
        function onEntityUpdated(id) { if (ss.active && id === ss.weatherEntity) ss.w = Ha.get(id); }
    }

    function shuffle(a) {
        for (var i = a.length - 1; i > 0; i--) {
            var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t;
        }
        return a;
    }
    function load() {
        // overrides.env (the panel's Settings tab, HA's MQTT switches) wins over kiosk.env.
        // Quoted or not: Home Assistant's integration writes KEY="value".
        var files = [Ha.readFile("/var/lib/ha-kiosk/overrides.env"), Ha.readFile("/etc/ha-kiosk/kiosk.env")];
        function setting(key) {
            var re = new RegExp("^" + key + "=[\"']?([^\"'\\n]*)", "m");
            for (var i = 0; i < files.length; i++) { var m = re.exec(files[i]); if (m) return m[1].trim(); }
            return "";
        }
        var secs = parseInt(setting("PHOTO_SECS")); if (!isNaN(secs)) photoSecs = Math.max(5, secs);
        showWeather = !/^(0|off|false|no)$/i.test(setting("SCREENSAVER_WEATHER"));
        var list = Ha.readFile("/run/ha-kiosk-display/photos.txt").split("\n")
                     .map(function (s) { return s.trim(); }).filter(function (s) { return s !== ""; });
        photos = shuffle(list); pos = 0;
        console.log("screensaver: " + photos.length + " photos, " + photoSecs + "s each");
    }
    // Load the next photo into the hidden image; it fades in once decoded.
    function advance() {
        if (photos.length === 0) return;
        var back = frontIsA ? imgB : imgA;
        back.source = "file://" + photos[pos % photos.length];
        pos = (pos + 1) % photos.length;
        if (pos === 0) photos = shuffle(photos);
    }
    function swapIfReady(img) {
        if (img.status !== Image.Ready || img === (frontIsA ? imgA : imgB)) return;
        frontIsA = (img === imgA);
    }

    onActiveChanged: {
        if (active) { load(); loadWeather(); imgA.source = ""; imgB.source = ""; frontIsA = false; advance(); }
        else { imgA.source = ""; imgB.source = ""; }   // free the decoded images
    }

    Image {
        id: imgA
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: true; cache: false
        autoTransform: true
        sourceSize: Qt.size(ss.width, ss.height)
        opacity: ss.frontIsA ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 1200; easing.type: Easing.InOutQuad } }
        onStatusChanged: ss.swapIfReady(imgA)
    }
    Image {
        id: imgB
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: true; cache: false
        autoTransform: true
        sourceSize: Qt.size(ss.width, ss.height)
        opacity: ss.frontIsA ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 1200; easing.type: Easing.InOutQuad } }
        onStatusChanged: ss.swapIfReady(imgB)
    }

    // Clock over a dark fade so it reads on bright or busy photos; the text also gets a raised edge.
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 300 * Theme.u
        gradient: Gradient {
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.5; color: Theme.scrimMid }
            GradientStop { position: 1.0; color: Theme.scrim }
        }
    }
    Column {
        anchors { left: parent.left; bottom: parent.bottom; leftMargin: 24 * Theme.u; bottomMargin: 28 * Theme.u }
        Label { size: 64; font.weight: Font.Light; color: Theme.onPhoto; style: Text.Raised; styleColor: Theme.photoShadow
                text: Qt.formatTime(ss.now, "h:mm AP").replace(/\s*[AP]M$/i, "") }
        Label { size: 16; color: Theme.onPhotoDim; style: Text.Raised; styleColor: Theme.photoShadow; text: Qt.formatDate(ss.now, "dddd, MMMM d") }
    }
    Column {
        visible: ss.showWeather && ss.w !== null && ss.w.state !== "unavailable"
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 24 * Theme.u; bottomMargin: 28 * Theme.u }
        spacing: 2 * Theme.u
        Row {
            anchors.right: parent.right; spacing: 8 * Theme.u
            Icon { size: 44; color: Theme.onPhoto; style: Text.Raised; styleColor: Theme.photoShadow; anchors.verticalCenter: parent.verticalCenter
                   name: ss.w ? (ss.condIcon[ss.w.state] || "weather-cloudy") : "weather-cloudy" }
            Label { size: 48; font.weight: Font.Light; color: Theme.onPhoto; style: Text.Raised; styleColor: Theme.photoShadow
                    text: ss.w && ss.w.attributes.temperature !== undefined ? Math.round(ss.w.attributes.temperature) + "°" : "" }
        }
        Label { anchors.right: parent.right; size: 16; color: Theme.onPhotoDim; style: Text.Raised; styleColor: Theme.photoShadow
                text: ss.w ? ss.cond(ss.w.state) + (ss.today && ss.today.templow !== undefined
                      ? "  ·  " + Math.round(ss.today.temperature) + "° / " + Math.round(ss.today.templow) + "°" : "") : "" }
        Item { width: 1; height: 6 * Theme.u; visible: rainPill.visible }
        RainPill { id: rainPill; anchors.right: parent.right; text: ss.note }
    }

    Timer { interval: ss.photoSecs * 1000; running: ss.active; repeat: true; onTriggered: ss.advance() }
    Timer { interval: 1000; running: ss.active; repeat: true; triggeredOnStart: true; onTriggered: ss.now = new Date() }
    Timer { interval: 30 * 60 * 1000; running: ss.active; repeat: true; onTriggered: ss.loadWeather() }
}
