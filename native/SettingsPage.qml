// Settings tab: the panel's own settings, changed at the panel. Always the last tab.
//   Voice assistant  brilliant-mqtt's voice satellite switch, through Home Assistant (needs HA)
//   Camera           the ALLOW_CAMERA lock, through the bridge (works without HA; deny wins:
//                    a block in kiosk.env can't be undone here)
//   Motion wake      MOTION_WAKE (day / always / off), through the bridge (works without HA)
// The bridge saves Camera and Motion wake in overrides.env; HA's matching switches follow.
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
    readonly property var motionOptions: [{ v: "day", t: "Day" }, { v: "always", t: "Always" }, { v: "off", t: "Off" }]
    readonly property string sNeedsHa: "Needs Home Assistant"
    readonly property string sNoVoice: "Voice satellite not found"
    readonly property string sNoBridge: "Panel service not responding"
    readonly property string sLocked: "Blocked in kiosk.env"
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
            icon: page.voiceOn ? "microphone" : "microphone-off"
            title: "Voice assistant"
            status: page.voiceStatus
            active: page.voiceOn
            enabled: Ha.connected && page.voiceEntity !== "" && !page.voicePending
            onTapped: page.toggleVoice()
            Toggle { on: page.voicePending ? page.voiceTarget : page.voiceOn; visible: page.voiceEntity !== "" }
        }

        SettingRow {
            icon: page.cameraLocked ? "lock" : (page.cameraOn ? "cctv" : "camera-off")
            title: "Camera"
            status: page.bridgeError || (page.cameraLocked ? page.sLocked : page.cameraOn ? "Allowed" : "Blocked")
            active: page.cameraOn
            enabled: !!page.settings && !page.cameraLocked
            onTapped: page.change(page.kCamera, page.cameraOn ? "0" : "1")
            Toggle { on: page.cameraOn }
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
    }
}
