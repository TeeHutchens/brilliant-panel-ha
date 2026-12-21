// LightFillTile keeps showing a command through brilliant-mqtt's 80 s "unknown" hold.
// No Qt on CI or the Mac: run it on a panel (Qt 5.15) from a copy of the repo's native/ and tests/qml/:
//   QT_QPA_PLATFORM=offscreen qmltestrunner -input tests/qml/tst_light_fill_tile.qml
import QtQuick 2.15
import QtTest 1.2
import "../../native"

TestCase {
    name: "LightFillTile"
    readonly property string id_: "light.test_sink"

    LightFillTile { id: tile; entity: id_; width: 300 }

    function report(state, brightness) {
        Ha.states[id_] = { entity_id: id_, state: state,
                           attributes: { brightness: brightness, supported_color_modes: ["brightness"] } };
        Ha.entityUpdated(id_);
    }

    function init() { tile.intent = null; tile.seen = null; report("off", null); }

    function test_tap_on_survives_unknown_hold() {
        tile.tapped();                    // off -> sends turn_on, remembers it
        report("unknown", null);          // brilliant-mqtt holds the light while it confirms
        verify(tile.on, "tile must keep showing the light on while HA reads unknown");
    }

    function test_unknown_after_on_shows_last_confirmed() {
        report("on", 128);                // e.g. a wall press, reported by the mesh
        report("unknown", null);          // an automation writes to it right after
        verify(tile.on, "tile must keep the last confirmed on");
        compare(Math.round(tile.level * 255), 128);
    }
}
