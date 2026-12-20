"""kiosk/ha-kiosk-mesh.py with a fake radio, fake switches and a fake record writer."""

from __future__ import annotations

import fcntl
import importlib.util
import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kiosk"))

from mesh import config, radio, records

from tests.test_mesh_client import IV, NET_KEY, FakeSwitch
from tests.test_mesh_provision import FakeDevice
from tests.test_mesh_records import DEV_KEY, keyless_record_bytes, record_bytes

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ha_kiosk_mesh", ROOT / "kiosk" / "ha-kiosk-mesh.py")
cli = importlib.util.module_from_spec(spec)
sys.modules["ha_kiosk_mesh"] = cli  # dataclasses look their module up here
spec.loader.exec_module(cli)

APP_KEY = bytes.fromhex("63964771734fbd76e3b40519d1d94a48")
STAIRS, PANEL = "00112233445566778899aabbccddeeff", "00aa" * 8
SWITCH_UUID = bytes.fromhex("0123456789abcdef0123456789abcdef")
NEAR = radio.Unprovisioned(
    path="/org/bluez/hci0/dev_AA", address="AA:BB:CC:DD:EE:FF", uuid=SWITCH_UUID, oob=0, rssi=-50
)
FAR = radio.Unprovisioned(
    path="/org/bluez/hci0/dev_BB", address="11:22:33:44:55:66", uuid=bytes(16), oob=0, rssi=-80
)


def store() -> records.Store:
    recs = {
        STAIRS: records.parse_record(STAIRS, record_bytes(address=25)),
        PANEL: records.parse_record(PANEL, keyless_record_bytes(address=17)),
    }
    return records.Store(net_key=NET_KEY, app_key=APP_KEY, iv_index=IV, records=recs)


class FakeRadio:
    def __init__(self, device: FakeDevice | None = None, *, offline: bool = False) -> None:
        self.device = device or FakeDevice()
        self.offline = offline
        self.switch: FakeSwitch | None = None
        self.connected: list[tuple[str, str]] = []

    def scan(self, seconds: float) -> list[radio.Unprovisioned]:
        return [NEAR, FAR]

    def device_path(self, mac: str) -> str | None:
        return "/org/bluez/hci0/dev_" + mac.replace(":", "_")

    @contextmanager
    def connect(self, device: str, service: radio.GattService) -> Iterator[Any]:
        if self.offline:
            raise radio.RadioError("not connected")
        self.connected.append((device, service.uuid))
        if service is radio.PROVISIONING:
            yield self.device
            return
        if self.switch is None:  # a switch we didn't provision here (remove): the old record's key
            key = self.device.device_key or DEV_KEY
            data = self.device.data
            address = int.from_bytes(data[-2:], "big") if data else 25
            self.switch = FakeSwitch(dev_key=key, address=address, peer=None)
        yield self.switch


class FakeWriter:
    available = True

    def __init__(self) -> None:
        self.put_records: list[records.MeshRecord] = []
        self.deleted: list[str] = []

    def put(self, record: records.MeshRecord) -> None:
        self.put_records.append(record)

    def delete(self, device_id: str) -> None:
        self.deleted.append(device_id)


def run(
    argv: list[str], tmp_path: Path, fake: FakeRadio | None = None, writer: Any = None
) -> tuple[int, Any, FakeRadio]:
    fake = fake or FakeRadio()
    out: list[str] = []
    env = cli.Env(
        load_store=store,
        radio=lambda: fake,
        writer=writer or FakeWriter(),
        state_path=tmp_path / "mesh-client.json",
        lock_path=tmp_path / "mesh.lock",
    )
    code = cli.run(argv, env, out.append)
    return code, json.loads("".join(out)), fake


def test_list_shows_every_record(tmp_path: Path) -> None:
    code, out, _ = run(["list"], tmp_path)
    assert code == 0
    assert out == [
        {"device_id": PANEL, "address": 17, "name": None, "type": 19},
        {"device_id": STAIRS, "address": 25, "name": None, "type": 27},
    ]


def test_scan_lists_all_unprovisioned(tmp_path: Path) -> None:
    code, out, _ = run(["scan"], tmp_path)
    assert code == 0
    assert out == [{"uuid": SWITCH_UUID.hex(), "rssi": -50}, {"uuid": "00" * 16, "rssi": -80}]


def test_add_like_provisions_and_binds_its_models(tmp_path: Path) -> None:
    code, out, fake = run(["add", SWITCH_UUID.hex(), "--name", "Hall", "--like", STAIRS], tmp_path)
    assert code == 0
    assert out == {"device_id": None, "address": 27, "name": "Hall", "record_written": False}
    assert fake.switch is not None and fake.switch.received == [
        config.appkey_add(0, 0, APP_KEY),
        config.model_app_bind(27, 0, 0x1000),
    ]
    assert fake.connected == [(NEAR.path, radio.UUID_PROVISIONING), (NEAR.path, radio.UUID_PROXY)]


def test_add_replace_reuses_address_and_writes_new_key(tmp_path: Path) -> None:
    writer = FakeWriter()
    code, out, fake = run(
        ["add", SWITCH_UUID.hex(), "--name", "Stairs lights", "--replace", STAIRS],
        tmp_path,
        writer=writer,
    )
    assert code == 0
    assert out == {
        "device_id": STAIRS,
        "address": 25,
        "name": "Stairs lights",
        "record_written": True,
    }
    (written,) = writer.put_records
    assert (written.device_id, written.address) == (STAIRS, 25)
    assert written.device_key == fake.device.device_key != DEV_KEY


def test_failed_provisioning_writes_no_record(tmp_path: Path) -> None:
    writer = FakeWriter()
    code, out, fake = run(
        ["add", SWITCH_UUID.hex(), "--name", "x", "--replace", STAIRS],
        tmp_path,
        FakeRadio(FakeDevice(bad_confirmation=True)),
        writer,
    )
    assert code == 1 and "error" in out
    assert writer.put_records == [] and fake.switch is None


def test_add_unknown_switch_is_a_user_error(tmp_path: Path) -> None:
    code, out, fake = run(["add", "ff" * 16, "--name", "x", "--like", STAIRS], tmp_path)
    assert code == 1 and "error" in out and fake.connected == []


def test_remove_offline_switch(tmp_path: Path) -> None:
    writer = FakeWriter()
    code, out, _ = run(["remove", STAIRS], tmp_path, FakeRadio(offline=True), writer)
    assert code == 0
    assert out == {"removed": True, "reset_sent": False}
    assert writer.deleted == [STAIRS]


def test_remove_online_switch_sends_reset(tmp_path: Path) -> None:
    code, out, fake = run(["remove", STAIRS], tmp_path)
    assert (code, out) == (0, {"removed": True, "reset_sent": True})
    assert fake.switch is not None and fake.switch.received == [config.node_reset()]


def test_remove_refused_while_records_cannot_be_written(tmp_path: Path) -> None:
    code, out, fake = run(["remove", STAIRS], tmp_path, writer=cli.UnavailableWriter())
    assert code == 1 and "error" in out and fake.connected == []


def test_remove_refuses_the_panel(tmp_path: Path) -> None:
    code, _out, fake = run(["remove", PANEL], tmp_path)
    assert code == 1 and fake.connected == []


def test_busy_exits_2(tmp_path: Path) -> None:
    with open(tmp_path / "mesh.lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        code, out, _ = run(["scan"], tmp_path)
    assert code == 2 and "error" in out


def test_output_never_contains_keys(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    fake = FakeRadio()
    outputs = [
        json.dumps(run(argv, tmp_path, fake)[1])
        for argv in (
            ["list"],
            ["scan"],
            ["add", SWITCH_UUID.hex(), "--name", "S", "--replace", STAIRS],
            ["remove", STAIRS],
        )
    ]
    captured = capsys.readouterr()
    text = "".join(outputs) + captured.out + captured.err
    for key in (NET_KEY, APP_KEY, DEV_KEY, fake.device.device_key):
        assert key.hex() not in text and key.hex().upper() not in text
