"""The BlueZ side of pairing, without BlueZ: scan parsing, GATT lookup and the proxy bearer.

Object trees are shaped like ``org.freedesktop.DBus.ObjectManager.GetManagedObjects`` from BlueZ
(doc/org.bluez.Device.rst, doc/org.bluez.GattCharacteristic.rst), unpacked to Python values.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kiosk"))

from mesh import network, radio

DEV = "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF"
OTHER = "/org/bluez/hci0/dev_11_22_33_44_55_66"
SWITCH_UUID = bytes.fromhex("0123456789abcdef0123456789abcdef")
OOB = b"\x00\x02"


def _device(service_data: dict | None, rssi: int = -60, address: str = "AA:BB:CC:DD:EE:FF") -> dict:
    props: dict = {"Address": address, "RSSI": rssi}
    if service_data is not None:
        props["ServiceData"] = service_data
    return {radio.DEVICE: props}


def _char(uuid: str, service: str) -> dict:
    return {radio.CHARACTERISTIC: {"UUID": uuid, "Service": service}}


def test_find_unprovisioned_reads_service_data() -> None:
    objects = {
        DEV: _device({radio.UUID_PROVISIONING: list(SWITCH_UUID + OOB)}),
        OTHER: _device(
            {"0000feaa-0000-1000-8000-00805f9b34fb": [1, 2]}, address="11:22:33:44:55:66"
        ),
        "/org/bluez/hci0": {"org.bluez.Adapter1": {}},
    }
    found = radio.find_unprovisioned(objects)
    assert found == [
        radio.Unprovisioned(
            path=DEV, address="AA:BB:CC:DD:EE:FF", uuid=SWITCH_UUID, oob=0x0002, rssi=-60
        )
    ]


def test_find_unprovisioned_skips_short_service_data_and_sorts_by_signal() -> None:
    near = OTHER
    objects = {
        DEV: _device({radio.UUID_PROVISIONING: list(SWITCH_UUID + OOB)}, rssi=-80),
        near: _device(
            {radio.UUID_PROVISIONING: bytes(SWITCH_UUID + OOB)},
            rssi=-40,
            address="11:22:33:44:55:66",
        ),
        "/org/bluez/hci0/dev_00": _device({radio.UUID_PROVISIONING: [1, 2, 3]}),
    }
    assert [u.path for u in radio.find_unprovisioned(objects)] == [near, DEV]


def test_find_device_by_address() -> None:
    objects = {DEV: _device(None), OTHER: _device(None, address="11:22:33:44:55:66")}
    assert radio.find_device(objects, "11:22:33:44:55:66") == OTHER
    assert radio.find_device(objects, "aa:bb:cc:dd:ee:ff") == DEV
    assert radio.find_device(objects, "00:00:00:00:00:00") is None


def test_find_characteristics_under_the_device() -> None:
    service = DEV + "/service000a"
    objects = {
        service: {radio.SERVICE: {"UUID": radio.UUID_PROVISIONING, "Device": DEV}},
        service + "/char000b": _char(radio.UUID_PROV_DATA_IN, service),
        service + "/char000d": _char(radio.UUID_PROV_DATA_OUT, service),
        OTHER + "/service0001/char0002": _char(radio.UUID_PROV_DATA_IN, OTHER + "/service0001"),
    }
    assert radio.find_characteristics(objects, DEV, radio.PROVISIONING) == (
        service + "/char000b",
        service + "/char000d",
    )


def test_find_characteristics_missing_raises() -> None:
    with pytest.raises(radio.RadioError):
        radio.find_characteristics({}, DEV, radio.PROXY)


def test_bearer_send_writes_proxy_segments() -> None:
    writes: list[bytes] = []
    bearer = radio.GattBearer(
        writes.append, lambda _s: None, kind=network.PROXY_PROVISIONING, size=20
    )
    pdu = bytes(range(65))
    bearer.send(pdu)
    assert writes == network.proxy_segments(network.PROXY_PROVISIONING, pdu, 20)


def test_bearer_recv_reassembles_and_drops_other_kinds() -> None:
    pdu = bytes(range(40))
    chunks = [
        network.proxy_segments(network.PROXY_NETWORK, b"net", 20)[0],
        *network.proxy_segments(network.PROXY_PROVISIONING, pdu, 20),
    ]
    holder: list[radio.GattBearer] = []

    def wait(_seconds: float) -> None:  # one notification per pump of the event loop
        holder[0].deliver(chunks.pop(0))

    holder.append(radio.GattBearer(lambda _b: None, wait, kind=network.PROXY_PROVISIONING, size=20))
    assert holder[0].recv() == pdu


def test_bearer_recv_times_out() -> None:
    clock = [0.0]

    def wait(seconds: float) -> None:
        clock[0] += seconds

    bearer = radio.GattBearer(
        lambda _b: None,
        wait,
        kind=network.PROXY_PROVISIONING,
        size=20,
        timeout=1.0,
        clock=lambda: clock[0],
    )
    with pytest.raises(TimeoutError):
        bearer.recv()
