"""Panel settings (the Settings tab and the HA Camera switch): one writer, one deny-wins camera rule.

Plain pytest: ha-kiosk-common.py is loaded by path, like the kiosk services load it.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import types
from pathlib import Path

import pytest

KIOSK = Path(__file__).resolve().parent.parent / "kiosk"


@pytest.fixture
def common() -> types.ModuleType:
    loader = importlib.machinery.SourceFileLoader(
        "ha_kiosk_common_settings", str(KIOSK / "ha-kiosk-common.py")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def paths(tmp_path: Path) -> tuple[Path, Path]:
    """(overrides.env, kiosk.env) in a temporary folder; neither exists yet."""
    return tmp_path / "var" / "overrides.env", tmp_path / "kiosk.env"


def test_view_defaults(common: types.ModuleType) -> None:
    assert common.settings_view({}, {}) == {
        "ALLOW_CAMERA": {"value": "1", "locked": False},
        "ALLOW_MIC": {"locked": False},
        "MOTION_WAKE": {"value": "day"},
        "SCREENSAVER": {"value": "1"},
        "SCREENSAVER_WEATHER": {"value": "1"},
        "IDLE_DIM_SECS": {"value": "300"},
        "PHOTO_SECS": {"value": "15"},
        "PHOTO_LEVEL": {"value": "12"},
    }


def test_mic_lock_shows_in_view(common: types.ModuleType) -> None:
    assert common.settings_view({"ALLOW_MIC": "0"}, {})["ALLOW_MIC"] == {"locked": True}


def test_screensaver_view_reads_kiosk_env_then_overrides(common: types.ModuleType) -> None:
    view = common.settings_view(
        {"SCREENSAVER": "0", "PHOTO_SECS": "30", "SCREENSAVER_WEATHER": "off"},
        {"SCREENSAVER": "1", "PHOTO_LEVEL": "7"},
    )
    assert view["SCREENSAVER"] == {"value": "1"}
    assert view["PHOTO_SECS"] == {"value": "30"}
    assert view["PHOTO_LEVEL"] == {"value": "7"}
    assert view["SCREENSAVER_WEATHER"] == {"value": "0"}


def test_screensaver_on_only_for_exactly_one(common: types.ModuleType) -> None:
    # ha-kiosk-display.sh shows photos only for SCREENSAVER=1.
    assert common.settings_view({"SCREENSAVER": "yes"}, {})["SCREENSAVER"] == {"value": "0"}


def test_bad_number_in_env_shows_default(common: types.ModuleType) -> None:
    assert common.settings_view({"PHOTO_SECS": "soon"}, {})["PHOTO_SECS"] == {"value": "15"}


@pytest.mark.parametrize(
    ("key", "value", "stored"),
    [
        ("SCREENSAVER", "0", "0"),
        ("SCREENSAVER_WEATHER", "0", "0"),
        ("IDLE_DIM_SECS", 600, "600"),
        ("IDLE_DIM_SECS", "60", "60"),
        ("PHOTO_SECS", 5, "5"),
        ("PHOTO_SECS", "600", "600"),
        ("PHOTO_LEVEL", 0, "0"),
        ("PHOTO_LEVEL", 15, "15"),
    ],
)
def test_change_screensaver_setting(
    common: types.ModuleType, paths: tuple[Path, Path], key: str, value: object, stored: str
) -> None:
    r = common.change_setting(key, value, *map(str, paths))
    assert r["ok"] and r["restart"] == "ha-kiosk-display"
    assert f'{key}="{stored}"' in paths[0].read_text()
    assert r["settings"][key] == {"value": stored}


def test_kiosk_env_deny_locks_camera(common: types.ModuleType) -> None:
    assert common.settings_view({"ALLOW_CAMERA": "off"}, {})["ALLOW_CAMERA"] == {
        "value": "0",
        "locked": True,
    }


def test_override_motion_wins_over_kiosk_env(common: types.ModuleType) -> None:
    assert common.settings_view({"MOTION_WAKE": "always"}, {"MOTION_WAKE": "off"})[
        "MOTION_WAKE"
    ] == {"value": "off"}


def test_stale_override_cannot_unlock(common: types.ModuleType) -> None:
    assert common.camera_denied({"ALLOW_CAMERA": "0"}, {"ALLOW_CAMERA": "1"}) is True


def test_override_deny_blocks(common: types.ModuleType) -> None:
    assert common.camera_denied({}, {"ALLOW_CAMERA": "0"}) is True


def test_camera_allowed_by_default(common: types.ModuleType) -> None:
    assert common.camera_denied({}, {}) is False


def test_change_motion(common: types.ModuleType, paths: tuple[Path, Path]) -> None:
    r = common.change_setting("MOTION_WAKE", "always", *map(str, paths))
    assert r["ok"] and r["changed"] and r["restart"] == "ha-kiosk-display"
    assert 'MOTION_WAKE="always"' in paths[0].read_text()
    assert r["settings"]["MOTION_WAKE"] == {"value": "always"}


def test_change_camera_restarts_capture(common: types.ModuleType, paths: tuple[Path, Path]) -> None:
    r = common.change_setting("ALLOW_CAMERA", "0", *map(str, paths))
    assert r["ok"] and r["restart"] == "ha-kiosk-capture"
    assert r["settings"]["ALLOW_CAMERA"] == {"value": "0", "locked": False}


def test_unchanged_has_no_restart(common: types.ModuleType, paths: tuple[Path, Path]) -> None:
    common.change_setting("MOTION_WAKE", "off", *map(str, paths))
    r = common.change_setting("MOTION_WAKE", "off", *map(str, paths))
    assert r["ok"] and not r["changed"] and r["restart"] is None


def test_camera_allow_refused_when_locked(
    common: types.ModuleType, paths: tuple[Path, Path]
) -> None:
    paths[1].write_text("ALLOW_CAMERA=0\n")
    assert common.change_setting("ALLOW_CAMERA", "1", *map(str, paths)) == {
        "ok": False,
        "error": "Blocked in kiosk.env",
    }
    assert not paths[0].exists()


def test_camera_block_allowed_when_locked(
    common: types.ModuleType, paths: tuple[Path, Path]
) -> None:
    paths[1].write_text("ALLOW_CAMERA=0\n")
    assert common.change_setting("ALLOW_CAMERA", "0", *map(str, paths))["ok"]


@pytest.mark.parametrize(
    ("key", "value", "error"),
    [
        ("KIOSK_VOICE", "1", "Unknown setting"),
        ("MOTION_WAKE", "sometimes", "Invalid value"),
        ("ALLOW_CAMERA", "yes", "Invalid value"),
        ("MOTION_WAKE", 'day"; rm -rf /', "Invalid value"),
        ("MOTION_WAKE", None, "Invalid value"),
        ("SCREENSAVER", "yes", "Invalid value"),
        ("IDLE_DIM_SECS", 59, "Invalid value"),
        ("IDLE_DIM_SECS", 3601, "Invalid value"),
        ("PHOTO_SECS", 4, "Invalid value"),
        ("PHOTO_SECS", "10.5", "Invalid value"),
        ("PHOTO_LEVEL", 16, "Invalid value"),
        ("PHOTO_LEVEL", -1, "Invalid value"),
        ("PHOTO_LEVEL", True, "Invalid value"),
        ("PHOTO_LEVEL", None, "Invalid value"),
        ("ALLOW_MIC", "1", "Unknown setting"),
    ],
)
def test_rejected_and_nothing_written(
    common: types.ModuleType, paths: tuple[Path, Path], key: str, value: object, error: str
) -> None:
    assert common.change_setting(key, value, *map(str, paths)) == {"ok": False, "error": error}
    assert not paths[0].exists()


def test_write_override_keeps_other_keys(
    common: types.ModuleType, paths: tuple[Path, Path]
) -> None:
    assert common.write_override("TEXT_SCALE", "1.25", str(paths[0])) is True
    assert common.write_override("MOTION_WAKE", "off", str(paths[0])) is True
    assert common.read_env(str(paths[0])) == {"TEXT_SCALE": "1.25", "MOTION_WAKE": "off"}


def test_write_override_refuses_unsafe(common: types.ModuleType, paths: tuple[Path, Path]) -> None:
    assert common.write_override("MOTION_WAKE", "$(reboot)", str(paths[0])) is False
    assert common.write_override("lower_case", "1", str(paths[0])) is False
    assert not paths[0].exists()


# ---------- the bridge's /settings (what the panel's Settings tab calls) ----------
@pytest.fixture
def bridge(monkeypatch: pytest.MonkeyPatch, paths: tuple[Path, Path]) -> types.ModuleType:
    """ha-kiosk-bridge.py with brilliant_bus stubbed and both env files in tmp_path."""
    import sys

    bus = types.ModuleType("brilliant_bus")
    bus.Bus = object  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "brilliant_bus", bus)
    loader = importlib.machinery.SourceFileLoader(
        "ha_kiosk_bridge_settings", str(KIOSK / "ha-kiosk-bridge.py")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    monkeypatch.setattr(module.common, "OVERRIDES_ENV", str(paths[0]))
    monkeypatch.setattr(module.common, "KIOSK_ENV", str(paths[1]))
    return module


@pytest.fixture
def calls(bridge: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """systemctl calls the bridge makes (recorded, not run)."""
    made: list[list[str]] = []
    monkeypatch.setattr(bridge, "run_systemctl", lambda *args: made.append(["systemctl", *args]))
    return made


def test_post_motion_restarts_display(bridge: types.ModuleType, calls: list[list[str]]) -> None:
    assert bridge.settings_post(b'{"key":"MOTION_WAKE","value":"off"}')["ok"]
    assert calls == [["systemctl", "try-restart", "ha-kiosk-display"]]


def test_post_unchanged_restarts_nothing(bridge: types.ModuleType, calls: list[list[str]]) -> None:
    bridge.settings_post(b'{"key":"MOTION_WAKE","value":"off"}')
    bridge.settings_post(b'{"key":"MOTION_WAKE","value":"off"}')
    assert len(calls) == 1


@pytest.mark.parametrize("body", [b"not json", b"[1, 2]", b"", b'{"key": 5}'])
def test_post_bad_request(bridge: types.ModuleType, calls: list[list[str]], body: bytes) -> None:
    reply = bridge.settings_post(body)
    assert reply["ok"] is False and reply["error"] in ("Invalid request", "Unknown setting")
    assert calls == []


def test_get_reflects_post(bridge: types.ModuleType, calls: list[list[str]]) -> None:
    bridge.settings_post(b'{"key":"ALLOW_CAMERA","value":"0"}')
    assert bridge.settings_get()["ALLOW_CAMERA"] == {"value": "0", "locked": False}


def test_get_shows_kiosk_env_lock(bridge: types.ModuleType, paths: tuple[Path, Path]) -> None:
    paths[1].write_text("ALLOW_CAMERA=no\n")
    assert bridge.settings_get()["ALLOW_CAMERA"] == {"value": "0", "locked": True}


# ---------- the capture service honours the panel's camera choice ----------
def _load_capture(
    monkeypatch: pytest.MonkeyPatch, overrides: Path, allow_camera: str
) -> types.ModuleType:
    monkeypatch.setenv("ALLOW_CAMERA", allow_camera)
    monkeypatch.setenv("CAPTURE_VIDEO", "1")
    monkeypatch.setenv("HA_KIOSK_OVERRIDES", str(overrides))
    spec = importlib.util.spec_from_file_location(
        "ha_kiosk_capture_settings", KIOSK / "ha-kiosk-capture.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_capture_blocks_camera_from_override(
    monkeypatch: pytest.MonkeyPatch, paths: tuple[Path, Path]
) -> None:
    paths[0].parent.mkdir(parents=True)
    paths[0].write_text('ALLOW_CAMERA="0"\n')
    capture = _load_capture(monkeypatch, paths[0], "1")
    assert capture.CAM_DENIED is True and capture.VIDEO is False


def test_capture_allows_camera_without_locks(
    monkeypatch: pytest.MonkeyPatch, paths: tuple[Path, Path]
) -> None:
    capture = _load_capture(monkeypatch, paths[0], "1")
    assert capture.CAM_DENIED is False and capture.VIDEO is True


# ---------- the Camera switch on the panel's Home Assistant device ----------
from tests import test_kiosk_overrides as _overrides  # noqa: E402
from tests.test_kiosk_discovery_withdraw import NODE, _kiosk_mqtt  # noqa: E402

mqtt_mod = (
    _overrides.mqtt_mod
)  # the shared fixture, by assignment so test arguments may reuse its name


@pytest.fixture
def link(
    mqtt_mod: types.ModuleType,
    tmp_path: Path,
    paths: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
):
    """A KioskMqtt with a fake broker client, kiosk.env and overrides.env in tmp_path."""
    monkeypatch.setattr(mqtt_mod, "OVERRIDES", str(paths[0]))
    monkeypatch.setattr(mqtt_mod, "KIOSK_ENV", str(paths[1]))
    return _kiosk_mqtt(mqtt_mod, tmp_path, {})


def _command(link, key: str, payload: str) -> None:
    link._on_message(
        None, None, types.SimpleNamespace(topic=f"{link.base}/{key}/set", payload=payload.encode())
    )


def test_camera_switch_in_discovery(link) -> None:
    link.publish_discovery()
    cfg = [p for t, p, _ in link.c.published if t == f"homeassistant/switch/{NODE}/camera/config"]
    assert cfg and '"name": "Camera"' in cfg[0] and "mdi:cctv" in cfg[0]


def test_camera_off_writes_override_and_restarts_capture(
    link, mqtt_mod: types.ModuleType, paths
) -> None:
    _command(link, "camera", "OFF")
    assert mqtt_mod.common.read_env(str(paths[0])) == {"ALLOW_CAMERA": "0"}
    assert ["systemctl", "try-restart", "ha-kiosk-capture"] in mqtt_mod.restarts
    assert link.last["camera"] == "OFF"


def test_camera_on_refused_when_kiosk_env_denies(link, mqtt_mod: types.ModuleType, paths) -> None:
    paths[1].write_text("ALLOW_CAMERA=0\n")
    _command(link, "camera", "ON")
    assert not paths[0].exists()
    assert link.last["camera"] == "OFF"


def test_privacy_sensor_sees_the_panel_override(link, paths) -> None:
    paths[0].parent.mkdir(parents=True)
    paths[0].write_text('ALLOW_CAMERA="0"\n')
    link.publish_privacy()
    assert link.last["privacy"] == "camera_locked"


def test_empty_screensaver_is_on(common: types.ModuleType) -> None:
    # ${SCREENSAVER:-1} in ha-kiosk-display.sh: an empty value is the default, on.
    assert common.settings_view({"SCREENSAVER": ""}, {})["SCREENSAVER"] == {"value": "1"}


# ---------- the panel's "Sync photos now" ----------
def test_sync_photos_wakes_the_photo_sync(
    bridge: types.ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    woken: list[bool] = []
    monkeypatch.setattr(
        bridge, "photo_sync", types.SimpleNamespace(sync_now=lambda: woken.append(True))
    )
    assert bridge.sync_photos() == {"ok": True}
    assert woken == [True]


def test_sync_photos_when_sync_is_off(bridge: types.ModuleType) -> None:
    assert bridge.photo_sync is None
    assert bridge.sync_photos() == {"ok": False, "error": "Photo sync is off"}


# ---------- the hard microphone lock keeps brilliant-mqtt's voice satellite off ----------
VOICE = "switch.brilliant_b2qt_brilliant_imx6_voice_satellite"


@pytest.fixture
def ha(bridge: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> dict:
    """A fake Home Assistant REST API: states by entity, and the service calls made."""
    fake: dict = {"states": {VOICE: "on", "switch.other": "on"}, "calls": [], "active": True}

    def request(method: str, path: str, body: dict | None = None):
        if method == "GET" and path == "/api/states":
            return [{"entity_id": e, "state": s} for e, s in fake["states"].items()]
        if method == "POST":
            fake["calls"].append((path, body))
            return []
        raise AssertionError(path)

    monkeypatch.setattr(bridge, "ha_request", request)
    monkeypatch.setattr(bridge, "unit_active", lambda unit: fake["active"])
    return fake


def test_mic_lock_turns_the_satellite_off(
    bridge: types.ModuleType, paths: tuple[Path, Path], calls: list[list[str]], ha: dict
) -> None:
    paths[1].write_text("ALLOW_MIC=0\n")
    bridge.enforce_mic_lock()
    assert calls == [["systemctl", "stop", "brilliant-voice"]]
    assert ha["calls"] == [("/api/services/switch/turn_off", {"entity_id": VOICE})]


def test_mic_lock_names_the_switch_from_voice_switch(
    bridge: types.ModuleType, paths: tuple[Path, Path], calls: list[list[str]], ha: dict
) -> None:
    ha["states"]["switch.second_panel_voice_satellite"] = "on"
    paths[1].write_text(f"ALLOW_MIC=0\nVOICE_SWITCH={VOICE}\n")
    bridge.enforce_mic_lock()
    assert ha["calls"] == [("/api/services/switch/turn_off", {"entity_id": VOICE})]


def test_mic_lock_leaves_an_off_satellite_alone(
    bridge: types.ModuleType, paths: tuple[Path, Path], calls: list[list[str]], ha: dict
) -> None:
    paths[1].write_text("ALLOW_MIC=0\n")
    ha["states"][VOICE], ha["active"] = "off", False
    bridge.enforce_mic_lock()
    assert calls == [] and ha["calls"] == []


def test_no_mic_lock_does_nothing(
    bridge: types.ModuleType, calls: list[list[str]], ha: dict
) -> None:
    bridge.enforce_mic_lock()
    assert calls == [] and ha["calls"] == []


def test_mic_lock_without_ha_still_stops_the_unit(
    bridge: types.ModuleType,
    paths: tuple[Path, Path],
    calls: list[list[str]],
    ha: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def down(*_a: object, **_k: object) -> None:
        raise OSError("no route")

    monkeypatch.setattr(bridge, "ha_request", down)
    paths[1].write_text("ALLOW_MIC=0\n")
    bridge.enforce_mic_lock()
    assert calls == [["systemctl", "stop", "brilliant-voice"]]


def test_ha_request_sends_token_and_json(
    bridge: types.ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io

    token = tmp_path / "token"
    token.write_text("secret-token\n")
    sent: list = []

    def urlopen(req, timeout):
        sent.append((req.full_url, req.get_method(), req.headers, req.data, timeout))
        return io.BytesIO(b'[{"entity_id": "x"}]')

    monkeypatch.setattr(bridge, "TOKEN_PATH", str(token))
    monkeypatch.setattr(bridge.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(
        bridge, "read_kiosk_env", lambda: {"HA_URL": "http://ha.local:8123/wall/home"}
    )
    assert bridge.ha_request("POST", "/api/services/switch/turn_off", {"entity_id": "x"}) == [
        {"entity_id": "x"}
    ]
    url, method, headers, data, _ = sent[0]
    assert url == "http://ha.local:8123/api/services/switch/turn_off" and method == "POST"
    assert headers["Authorization"] == "Bearer secret-token" and data == b'{"entity_id": "x"}'


def test_unit_active_asks_systemctl(
    bridge: types.ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list = []

    def run(args, **kw):
        seen.append(args)
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(bridge.subprocess, "run", run)
    assert bridge.unit_active("brilliant-voice") is True
    assert seen == [["systemctl", "is-active", "--quiet", "brilliant-voice"]]


def test_get_reports_photo_folder_and_last_sync(
    bridge: types.ModuleType, paths: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    paths[1].write_text('HA_PHOTO_FOLDER="Panel photos"\n')
    assert bridge.settings_get()["PHOTOS"] == {"folder": "Panel photos", "status": ""}
    monkeypatch.setattr(bridge, "photo_sync", types.SimpleNamespace(last_note="photos: 1 from HA"))
    assert bridge.settings_get()["PHOTOS"]["status"] == "photos: 1 from HA"
