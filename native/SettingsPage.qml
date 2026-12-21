// Settings tab: the panel's own settings, changed at the panel. Always the last tab.
//   Voice assistant  brilliant-mqtt's voice satellite switch, through Home Assistant (needs HA);
//                    locked off while kiosk.env has ALLOW_MIC=0
//   Camera           the ALLOW_CAMERA lock, through the bridge (works without HA; deny wins:
//                    a block in kiosk.env can't be undone here)
//   Motion wake      MOTION_WAKE (day / always / off), through the bridge (works without HA)
//   Screensaver      on/off, Starts after, Seconds per photo, Brightness, Weather and
//                    "Sync photos now", through the bridge (works without HA)
// The bridge saves them in overrides.env; HA's matching switches and numbers follow. Names, icons
// and photos are changed in Home Assistant (the dashboard's Settings view), not here.
import QtQuick 2.15
import "."

Flickable {
    id: page
    property bool active: false          // this tab is on screen: refresh the bridge's values
    contentWidth: width
    contentHeight: body.height + 24 * Theme.u
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    interactive: !Panel.multi
    flickDeceleration: 4000

    // ---------------------------------------------------------------- wording and keys
    readonly property string kCamera: "ALLOW_CAMERA"
    readonly property string kMotion: "MOTION_WAKE"
    readonly property string kMic: "ALLOW_MIC"
    readonly property string kSaver: "SCREENSAVER"
    readonly property string kWeather: "SCREENSAVER_WEATHER"
    readonly property string kAfter: "IDLE_DIM_SECS"
    readonly property string kPhotoSecs: "PHOTO_SECS"
    readonly property string kLevel: "PHOTO_LEVEL"
    readonly property int secsPerMinute: 60
    readonly property int syncCheckMs: 8000      // ask the bridge for the sync's result after this
    readonly property var motionOptions: [{ v: "day", t: "Day" }, { v: "always", t: "Always" }, { v: "off", t: "Off" }]
    readonly property string sNeedsHa: "Needs Home Assistant"
    readonly property string sNoVoice: "Voice satellite not found"
    readonly property string sNoBridge: "Panel service not responding"
    readonly property string sLocked: "Camera locked in kiosk.env"
    readonly property string sMicLocked: "Microphone locked in kiosk.env"
    readonly property string sSyncing: "Syncing…"
    readonly property int voicePendingMs: 120000     // installing the satellite over SSH can take a while

    // ---------------------------------------------------------------- bridge settings
    property var settings: null          // GET /settings, null until the bridge answers
    property string bridgeError: ""
    function refresh() {
        Panel.bridgeGet("/settings", function (r) {
            if (r && r[page.kCamera]) { page.settings = r; page.bridgeError = ""; }
            else page.bridgeError = page.sNoBridge;
        });
    }
    function change(key, value) {
        Panel.bridgePost("/settings", { key: key, value: value }, function (r) {
            if (r.ok) { page.settings = r.settings; page.bridgeError = ""; }
            else page.bridgeError = r.error || page.sNoBridge;
            page.refresh();
        });
    }
    onActiveChanged: if (active) refresh()
    Component.onCompleted: refresh()
    readonly property bool cameraOn: !!settings && settings[kCamera].value === "1"
    readonly property bool cameraLocked: !!settings && settings[kCamera].locked
    readonly property string motion: settings ? settings[kMotion].value : ""
    readonly property bool micLocked: !!settings && settings[kMic].locked
    readonly property bool saverOn: !!settings && settings[kSaver].value === "1"
    readonly property bool weatherOn: !!settings && settings[kWeather].value === "1"
    function num(key) { return settings ? parseInt(settings[key].value) : 0 }
    readonly property var photos: settings && settings.PHOTOS ? settings.PHOTOS : ({ folder: "", status: "" })

    // ---------------------------------------------------------------- photos
    property bool syncing: false
    function syncPhotos() {
        syncing = true;
        Panel.bridgePost("/sync-photos", {}, function (r) {
            if (!r.ok) { page.syncing = false; page.bridgeError = r.error || page.sNoBridge; }
            else syncDone.restart();
        });
    }
    Timer { id: syncDone; interval: page.syncCheckMs; onTriggered: { page.syncing = false; page.refresh(); } }
    // "photos: 3 from HA (Panel photos, Hallway Panel), +1 -0" -> "3 photos from Hallway Panel".
    readonly property string photoStatus: {
        var m = /photos: (\d+) from HA \((.*), (.*)\)/.exec(photos.status || "");
        if (!m) return photos.status ? photos.status.replace(/^photos: /, "") : "";
        return m[1] + (m[1] === "1" ? " photo" : " photos") + (m[3] === "shared" ? ", shared by every panel" : " from " + m[3]);
    }
    // Where to add them: this panel's own subfolder once it has photos, otherwise the shared folder.
    readonly property string photoFolder: "Home Assistant › Media › " + (photos.folder || "My media")
        + (photoSource && photoSource !== "shared" ? " › " + photoSource : "")
    readonly property string photoSource: { var m = /, ([^,()]*)\)/.exec(photos.status || ""); return m ? m[1] : ""; }

    // ---------------------------------------------------------------- voice (Home Assistant)
    // VOICE_SWITCH in kiosk.env names the switch; otherwise the only switch.*_voice_satellite in HA.
    readonly property string voiceConfigured: {
        var m = /^\s*VOICE_SWITCH\s*=\s*"?([a-z0-9_.]+)"?\s*$/mi.exec(Ha.readFile("/etc/ha-kiosk/kiosk.env"));
        return m ? m[1] : "";
    }
    property string voiceEntity: ""
    property var voice: null
    property bool voiceTarget: false
    property bool voicePending: false
    function findVoice() {
        if (voiceConfigured) { voiceEntity = voiceConfigured; }
        else {
            var hits = Object.keys(Ha.states).filter(function (id) { return /^switch\..*_voice_satellite$/.test(id); });
            voiceEntity = hits.length === 1 ? hits[0] : "";
        }
        voice = voiceEntity ? Ha.get(voiceEntity) : null;
    }
    readonly property string wakeWordEntity: voiceEntity.replace(/^switch\./, "select.").replace(/_voice_satellite$/, "_wake_word")
    property string wakeWord: ""
    function readWakeWord() {
        var s = wakeWordEntity ? Ha.get(wakeWordEntity) : null;
        wakeWord = s ? s.state.split("_").map(function (w) { return w.charAt(0).toUpperCase() + w.slice(1); }).join(" ") : "";
    }
    Connections {
        target: Ha
        function onStatesLoaded() { page.findVoice(); page.readWakeWord(); }
        function onEntityUpdated(entityId) {
            if (entityId === page.voiceEntity || !page.voiceEntity) page.findVoice();
            if (entityId === page.wakeWordEntity) page.readWakeWord();
            if (page.voicePending && page.voice && (page.voice.state === "on") === page.voiceTarget) page.voicePending = false;
        }
    }
    Timer { interval: page.voicePendingMs; running: page.voicePending; onTriggered: page.voicePending = false }
    readonly property bool voiceOn: !!voice && voice.state === "on"
    function toggleVoice() {
        voiceTarget = !voiceOn; voicePending = true;
        Ha.callService("switch", voiceTarget ? "turn_on" : "turn_off", null, voiceEntity);
    }
    readonly property string voiceStatus: !Ha.connected ? sNeedsHa
        : !voiceEntity ? sNoVoice
        : voicePending ? (voiceTarget ? "Turning on…" : "Turning off…")
        : voiceOn ? (wakeWord ? "Wake word: " + wakeWord : "On") : "Off"

    // ---------------------------------------------------------------- layout
    Column {
        id: body
        x: Theme.gap; y: Theme.gap
        width: parent.width - 2 * Theme.gap
        spacing: Theme.gap

        Label { text: "Settings"; size: 22; font.weight: Font.DemiBold; leftPadding: 4 * Theme.u; bottomPadding: 4 * Theme.u }

        SettingRow {
            icon: page.micLocked ? "lock" : page.voiceOn ? "microphone" : "microphone-off"
            title: "Voice assistant"
            status: page.micLocked ? page.sMicLocked : page.voiceStatus
            active: page.voiceOn && !page.micLocked
            enabled: !page.micLocked && Ha.connected && page.voiceEntity !== "" && !page.voicePending
            onTapped: page.toggleVoice()
            Toggle { on: page.voicePending ? page.voiceTarget : page.voiceOn
                     visible: page.voiceEntity !== "" && !page.micLocked }
        }

        SettingRow {
            icon: page.cameraLocked ? "lock" : (page.cameraOn ? "cctv" : "camera-off")
            title: "Camera"
            status: page.bridgeError || (page.cameraLocked ? page.sLocked : page.cameraOn ? "Allowed" : "Blocked")
            active: page.cameraOn
            enabled: !!page.settings && !page.cameraLocked
            onTapped: page.change(page.kCamera, page.cameraOn ? "0" : "1")
            Toggle { on: page.cameraOn; visible: !page.cameraLocked }
        }

        SettingRow {
            id: motionRow
            controlBelow: true
            icon: page.motion === "off" ? "motion-sensor-off" : "motion-sensor"
            title: "Motion wake"
            status: page.bridgeError || (page.motion === "day" ? "Wakes the screen, not at night"
                    : page.motion === "always" ? "Wakes the screen day and night" : page.motion === "off" ? "Touch to wake" : "")
            active: page.motion !== "off" && page.motion !== ""
            enabled: !!page.settings
            Row {                                 // Day | Always | Off
                spacing: 8 * Theme.u
                Repeater {
                    model: page.motionOptions
                    Rectangle {
                        readonly property bool sel: page.motion === modelData.v
                        width: optLabel.implicitWidth + 36 * Theme.u; height: 40 * Theme.u; radius: height / 2
                        color: sel ? Theme.amberSoft : Theme.track
                        border.color: sel ? Theme.amber : "transparent"; border.width: 1
                        Label { id: optLabel; anchors.centerIn: parent; text: modelData.t; size: 14
                                color: parent.sel ? Theme.amber : Theme.textDim; font.weight: Font.DemiBold }
                        MouseArea { anchors.fill: parent; enabled: motionRow.enabled && !parent.sel
                                    onClicked: page.change(page.kMotion, modelData.v) }
                    }
                }
            }
        }

        Label { text: "Screensaver"; size: 16; color: Theme.textDim; font.weight: Font.DemiBold
                leftPadding: 4 * Theme.u; topPadding: 12 * Theme.u }

        SettingRow {
            icon: page.saverOn ? "image-multiple" : "image-off"
            title: "Screensaver"
            status: page.bridgeError || (page.saverOn
                    ? "Your photos after " + Math.round(page.num(page.kAfter) / page.secsPerMinute) + " min without a touch"
                    : "Off: the screen only dims")
            active: page.saverOn
            enabled: !!page.settings
            onTapped: page.change(page.kSaver, page.saverOn ? "0" : "1")
            Toggle { on: page.saverOn }
        }

        SettingRow {
            controlBelow: true
            icon: "timer-outline"; title: "Starts after"; status: "Minutes without a touch"
            enabled: page.saverOn
            Stepper { from: 1; to: 60; suffix: " min"; value: Math.round(page.num(page.kAfter) / page.secsPerMinute)
                      onCommitted: function (v) { page.change(page.kAfter, v * page.secsPerMinute) } }
        }

        SettingRow {
            controlBelow: true
            icon: "clock-outline"; title: "Seconds per photo"; status: "Then the next photo"
            enabled: page.saverOn
            Stepper { from: 5; to: 600; step: 5; suffix: " s"; value: page.num(page.kPhotoSecs)
                      onCommitted: function (v) { page.change(page.kPhotoSecs, v) } }
        }

        SettingRow {
            controlBelow: true
            icon: "brightness-6"; title: "Brightness"; status: "0 to 15"
            enabled: page.saverOn
            Stepper { from: 0; to: 15; value: page.num(page.kLevel)
                      onCommitted: function (v) { page.change(page.kLevel, v) } }
        }

        SettingRow {
            icon: "weather-partly-cloudy"; title: "Weather"; status: "Clock, weather and rain over the photos"
            active: page.weatherOn
            enabled: page.saverOn
            onTapped: page.change(page.kWeather, page.weatherOn ? "0" : "1")
            Toggle { on: page.weatherOn }
        }

        SettingRow {
            id: photosRow
            controlBelow: true
            icon: "folder-image"; title: "Photos"; statusLines: 3
            status: (page.photoStatus ? page.photoStatus + ". " : "")
                    + "Add or remove them in " + page.photoFolder
            enabled: !!page.settings && !page.syncing
            Rectangle {
                width: syncLabel.implicitWidth + 36 * Theme.u; height: 40 * Theme.u; radius: height / 2
                color: syncArea.pressed ? Theme.cardPressed : Theme.amberSoft
                border.color: Theme.amber; border.width: 1
                Label { id: syncLabel; anchors.centerIn: parent; size: 14; color: Theme.amber; font.weight: Font.DemiBold
                        text: page.syncing ? page.sSyncing : "Sync photos now" }
                MouseArea { id: syncArea; anchors.fill: parent; enabled: photosRow.enabled; onClicked: page.syncPhotos() }
            }
        }
    }
}
