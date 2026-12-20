pragma Singleton
import QtQuick 2.15

QtObject {
    // 1 "u" = one CSS-ish pixel on a 360-wide layout; set from the screen width at startup.
    property real u: 2
    // TEXT_SCALE in kiosk.env (or the HA "Text size" select): enlarges ordinary text. Labels of
    // size 28 and up (clock, header temperature, screensaver) are already large and stay put.
    property real textScale: 1
    // Extra height a box needs at the current TEXT_SCALE for text lines totalling px (in u) of font size.
    // Large text (1.25 and up): views drop secondary words so the essentials fit.
    readonly property bool compact: textScale >= 1.25
    function grow(px) { return Math.round((textScale - 1) * px * 1.4 * u); }

    readonly property color bg: "#0e1013"
    readonly property color card: "#181b21"
    readonly property color cardPressed: "#22262e"
    readonly property color border: "#232730"
    readonly property color track: "#2a2f38"
    readonly property color text: "#eef0f3"
    readonly property color textDim: "#a3a9b4"     // secondary text: readable from across the room
    readonly property color textFaint: "#555b66"
    readonly property color amber: "#f5b54a"
    readonly property color amberSoft: "#3a2f1b"
    readonly property color onTint: "#231e16"      // whole-card tint when something is on
    // Light tiles: the tile itself is the brightness slider, filled up to the level.
    readonly property color fillFrom: "#33f5b54a"  // amber wash, lighter at the left (visible at low levels)...
    readonly property color fillTo: "#4df5b54a"    // ...stronger toward the right
    readonly property color filament: "#ffc45c"    // bright edge where the fill ends
    readonly property color glow: "#73ffc45c"      // soft light just past that edge
    readonly property color litBorder: "#3b3222"    // tile border while the light is on
    readonly property color trackLine: "#2eeef0f3" // slider track along the bottom of a dimmable tile
    readonly property color blue: "#5ec2e8"
    readonly property color blueSoft: "#1b3038"
    readonly property color orange: "#ff8a4c"
    readonly property color green: "#7bd88f"
    readonly property color red: "#ff6b6b"
    // Screensaver: text drawn straight on photos, over a dark fade along the bottom.
    readonly property color photoBg: "#000000"       // behind the photos while one loads
    readonly property color scrimMid: "#59000000"    // fade, halfway up
    readonly property color scrim: "#d9000000"       // fade, at the bottom edge
    readonly property color onPhoto: "#ffffff"
    readonly property color onPhotoDim: "#ebebeb"
    readonly property color photoShadow: "#b3000000" // 1px raised edge under text on photos

    readonly property real radius: 18 * u
    readonly property real gap: 10 * u
    readonly property real pad: 14 * u

    property FontLoader iconFont: FontLoader { source: "fonts/materialdesignicons-webfont.ttf" }
    readonly property string font: "Open Sans"
}
