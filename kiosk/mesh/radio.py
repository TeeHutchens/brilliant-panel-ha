"""Reaching switches through BlueZ over D-Bus, alongside Brilliant (run ON the panel).

BlueZ 5.65 owns the controller and Brilliant is just another D-Bus client, with discovery already
on, so nothing here pauses, resets or scans the radio itself: it reads the devices BlueZ already
sees, opens a GATT connection to one, and carries proxy PDUs over its Data In/Out characteristics.
PB-GATT uses the Mesh Provisioning Service (0x1827), configuration uses the Proxy Service (0x1828).

APIs: BlueZ doc/org.bluez.Device.rst, doc/org.bluez.GattCharacteristic.rst (WriteValue option
``type: command`` = write without response); Mesh Protocol 1.1 section 7 (proxy and provisioning
services). ``gi`` (GLib/Gio) is in Brilliant's Python, imported only by ``BluezRadio``, so the
parsing and the bearer are testable without it.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from . import network

BLUEZ = "org.bluez"
DEVICE = "org.bluez.Device1"
SERVICE = "org.bluez.GattService1"
CHARACTERISTIC = "org.bluez.GattCharacteristic1"
OBJECT_MANAGER = "org.freedesktop.DBus.ObjectManager"
PROPERTIES = "org.freedesktop.DBus.Properties"


def _uuid16(short: int) -> str:
    return f"0000{short:04x}-0000-1000-8000-00805f9b34fb"


UUID_PROVISIONING, UUID_PROXY = _uuid16(0x1827), _uuid16(0x1828)
UUID_PROV_DATA_IN, UUID_PROV_DATA_OUT = _uuid16(0x2ADB), _uuid16(0x2ADC)
UUID_PROXY_DATA_IN, UUID_PROXY_DATA_OUT = _uuid16(0x2ADD), _uuid16(0x2ADE)

DEVICE_UUID_LEN = 16
OOB_INFO_LEN = 2
DEFAULT_ATT_MTU = 23
ATT_HEADER = 3
RECV_TIMEOUT_S = 60.0          # Mesh Protocol 1.1 5.4.4: provisioning protocol timeout
CONNECT_TIMEOUT_S = 30.0
DBUS_TIMEOUT_MS = 30_000
POLL_S = 0.02
NO_RSSI = -127


@dataclass(frozen=True)
class GattService:
    """One mesh GATT service: its UUID, Data In/Out characteristic UUIDs and proxy PDU type."""

    uuid: str
    data_in: str
    data_out: str
    kind: int


PROVISIONING = GattService(UUID_PROVISIONING, UUID_PROV_DATA_IN, UUID_PROV_DATA_OUT,
                           network.PROXY_PROVISIONING)
PROXY = GattService(UUID_PROXY, UUID_PROXY_DATA_IN, UUID_PROXY_DATA_OUT, network.PROXY_NETWORK)


class RadioError(Exception):
    """BlueZ didn't give us what pairing needs (no device, no service, no connection)."""


@dataclass(frozen=True)
class Unprovisioned:
    """A switch advertising the provisioning service: ready to be paired."""

    path: str
    address: str
    uuid: bytes
    oob: int
    rssi: int


Objects = dict[str, dict[str, dict[str, Any]]]


def find_unprovisioned(objects: Objects) -> list[Unprovisioned]:
    """Devices in a GetManagedObjects tree that advertise 0x1827 service data, nearest first."""
    found = []
    for path, interfaces in objects.items():
        props = interfaces.get(DEVICE)
        if props is None:
            continue
        data = bytes(props.get("ServiceData", {}).get(UUID_PROVISIONING, b""))
        if len(data) < DEVICE_UUID_LEN + OOB_INFO_LEN:
            continue
        found.append(Unprovisioned(
            path=path, address=props.get("Address", ""), uuid=data[:DEVICE_UUID_LEN],
            oob=int.from_bytes(data[DEVICE_UUID_LEN:DEVICE_UUID_LEN + OOB_INFO_LEN], "big"),
            rssi=props.get("RSSI", NO_RSSI)))
    return sorted(found, key=lambda u: u.rssi, reverse=True)


def find_device(objects: Objects, mac: str) -> str | None:
    """The object path of the device whose Address is ``mac`` (any case, with colons)."""
    want = mac.upper()
    return next((path for path, interfaces in objects.items()
                 if interfaces.get(DEVICE, {}).get("Address", "").upper() == want), None)


def find_characteristics(objects: Objects, device: str, service: GattService) -> tuple[str, str]:
    """``(data_in, data_out)`` object paths of ``service`` on ``device``; RadioError if absent."""
    paths: dict[str, str] = {}
    for path, interfaces in objects.items():
        props = interfaces.get(CHARACTERISTIC)
        if props and path.startswith(device + "/") and props.get("UUID") in (service.data_in,
                                                                            service.data_out):
            paths[props["UUID"]] = path
    if len(paths) != 2:
        raise RadioError(f"{device} has no {service.uuid} Data In/Out characteristics")
    return paths[service.data_in], paths[service.data_out]


class GattBearer:
    """Whole PDUs over one mesh GATT service, as the ``send``/``recv`` pair ``provision`` takes.

    ``write`` sends one proxy PDU to Data In; the radio calls ``deliver`` with each Data Out
    notification. ``wait(seconds)`` runs the event loop so notifications can arrive.
    """

    def __init__(self, write: Callable[[bytes], None], wait: Callable[[float], None], *, kind: int,
                 size: int, timeout: float = RECV_TIMEOUT_S,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._write, self._wait, self._kind, self._size = write, wait, kind, size
        self._timeout, self._clock = timeout, clock
        self._reassembler = network.ProxyReassembler()
        self._inbox: deque[bytes] = deque()

    def send(self, pdu: bytes) -> None:
        """Write ``pdu`` as proxy segments that fit the ATT MTU."""
        for segment in network.proxy_segments(self._kind, pdu, self._size):
            self._write(segment)

    def deliver(self, chunk: bytes) -> None:
        """Take one Data Out notification; whole PDUs of our type queue up for ``recv``."""
        message = self._reassembler.feed(chunk)
        if message is not None and message[0] == self._kind:
            self._inbox.append(message[1])

    def recv(self, timeout: float | None = None) -> bytes:
        """The next whole PDU; TimeoutError if none comes within ``timeout`` (default: the
        bearer's)."""
        limit = self._timeout if timeout is None else timeout
        deadline = self._clock() + limit
        while not self._inbox:
            if self._clock() >= deadline:
                raise TimeoutError(f"no reply from the switch in {limit:.0f} s")
            self._wait(POLL_S)
        return self._inbox.popleft()


class BluezRadio:  # pragma: no cover - needs BlueZ and gi; exercised live on the panel
    """The panel's system bus, read for devices and used to open GATT bearers."""

    def __init__(self) -> None:
        from gi.repository import Gio, GLib  # type: ignore[import-not-found]
        self._gio, self._glib = Gio, GLib
        self._bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)

    def _call(self, path: str, interface: str, method: str, args: Any = None,
              reply: str | None = None) -> Any:
        try:
            result = self._bus.call_sync(
                BLUEZ, path, interface, method, args,
                self._glib.VariantType.new(reply) if reply else None,
                self._gio.DBusCallFlags.NONE, DBUS_TIMEOUT_MS, None)
        except self._glib.Error as err:
            raise RadioError(f"{interface}.{method} on {path}: {err.message}") from err
        return result.unpack() if result is not None else None

    def objects(self) -> Objects:
        """BlueZ's whole object tree (adapters, devices, services, characteristics)."""
        tree: Objects = self._call("/", OBJECT_MANAGER, "GetManagedObjects",
                                   reply="(a{oa{sa{sv}}})")[0]
        return tree

    def device_path(self, mac: str) -> str | None:
        """The BlueZ object of the device with Bluetooth address ``mac``, if BlueZ knows it."""
        return find_device(self.objects(), mac)

    def wait(self, seconds: float) -> None:
        """Run pending GLib events (D-Bus signals), then sleep if there were none."""
        if not self._glib.MainContext.default().iteration(False):
            time.sleep(seconds)

    def scan(self, seconds: float) -> list[Unprovisioned]:
        """Unprovisioned switches BlueZ hears within ``seconds``; Brilliant keeps discovery on."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.wait(POLL_S)
        return find_unprovisioned(self.objects())

    def _wait_resolved(self, device: str) -> Objects:
        deadline = time.monotonic() + CONNECT_TIMEOUT_S
        while time.monotonic() < deadline:
            objects = self.objects()
            if objects.get(device, {}).get(DEVICE, {}).get("ServicesResolved"):
                return objects
            self.wait(POLL_S)
        raise RadioError(f"{device}: GATT services not resolved in {CONNECT_TIMEOUT_S:.0f} s")

    @contextmanager
    def connect(self, device: str, service: GattService) -> Iterator[GattBearer]:
        """A bearer on ``service`` of ``device``; disconnects on exit, also after an error."""
        GLib = self._glib
        self._call(device, DEVICE, "Connect")
        subscription = None
        try:
            objects = self._wait_resolved(device)
            data_in, data_out = find_characteristics(objects, device, service)
            mtu = objects[data_in][CHARACTERISTIC].get("MTU", DEFAULT_ATT_MTU)

            def write(segment: bytes) -> None:
                self._call(data_in, CHARACTERISTIC, "WriteValue", GLib.Variant(
                    "(aya{sv})", (segment, {"type": GLib.Variant("s", "command")})))

            bearer = GattBearer(write, self.wait, kind=service.kind, size=mtu - ATT_HEADER)

            def changed(_conn: Any, _sender: str, _path: str, _iface: str, _signal: str,
                        params: Any) -> None:
                interface, props, _invalidated = params.unpack()
                if interface == CHARACTERISTIC and "Value" in props:
                    bearer.deliver(bytes(props["Value"]))

            subscription = self._bus.signal_subscribe(
                BLUEZ, PROPERTIES, "PropertiesChanged", data_out, None,
                self._gio.DBusSignalFlags.NONE, changed)
            self._call(data_out, CHARACTERISTIC, "StartNotify")
            yield bearer
        finally:
            if subscription is not None:
                self._bus.signal_unsubscribe(subscription)
            self._call(device, DEVICE, "Disconnect")
