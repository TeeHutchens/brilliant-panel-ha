#!/usr/bin/env python3
"""Pair and remove Brilliant switches from the panel itself, no phone app (run ON the panel):

  cd /data/switch-embedded
  env/bin/python /etc/ha-kiosk/ha-kiosk-mesh.py list
  env/bin/python /etc/ha-kiosk/ha-kiosk-mesh.py scan [--seconds 10]
  env/bin/python /etc/ha-kiosk/ha-kiosk-mesh.py add <uuid> --name NAME (--replace ID | --like ID)
  env/bin/python /etc/ha-kiosk/ha-kiosk-mesh.py remove <device_id>

``add`` pairs a factory-reset switch over PB-GATT, adds the app key and binds the models of an
existing switch: ``--replace`` re-pairs that switch at its own address (its record keeps its id),
``--like`` takes a new address and copies a switch of the same kind. Everything goes through BlueZ
alongside Brilliant; nothing is paused. Keys are read from the panel's store into memory only.

Output is one JSON value on stdout, never a key; errors are ``{"error": "<plain words>"}``.
Exit status: 0 ok, 1 something to fix (not found, failed, refused), 2 busy (another run).
"""

from __future__ import annotations

import argparse
import fcntl
import json
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mesh import client, config, provision, radio, records

EXIT_OK, EXIT_USER, EXIT_BUSY = 0, 1, 2
STATE_PATH = Path("/var/lib/ha-kiosk/mesh-client.json")
LOCK_PATH = Path("/run/ha-kiosk-mesh.lock")
SCAN_S = 10.0
APP_INDEX = NET_INDEX = 0
PRIMARY_ELEMENT = 0


class Radio(Protocol):
    """What the CLI needs from ``radio.BluezRadio`` (faked in tests)."""

    def scan(self, seconds: float) -> list[radio.Unprovisioned]: ...

    def device_path(self, mac: str) -> str | None: ...

    def connect(self, device: str,
                service: radio.GattService) -> AbstractContextManager[Any]: ...


class RecordWriteUnavailable(Exception):
    """Brilliant's switch list can't be changed from the panel (yet)."""


class RecordWriter(Protocol):
    """Changes Brilliant's ``mesh_configuration`` switch list."""

    available: bool

    def put(self, record: records.MeshRecord) -> None: ...

    def delete(self, device_id: str) -> None: ...


class UnavailableWriter:
    """Until the panel serves ``mesh_configuration`` itself (pairing design, revision
    2026-12-10), a record can't be written safely: Brilliant may reset switches missing from it."""

    available = False

    def put(self, record: records.MeshRecord) -> None:
        raise RecordWriteUnavailable("the switch list can't be changed from the panel yet")

    def delete(self, device_id: str) -> None:
        raise RecordWriteUnavailable("the switch list can't be changed from the panel yet")


@dataclass
class Env:
    """Where the CLI's inputs come from; ``main`` wires the real panel, tests wire fakes."""

    load_store: Callable[[], records.Store]
    radio: Callable[[], Radio]
    writer: RecordWriter
    state_path: Path
    lock_path: Path


class UserError(Exception):
    """Something the person can fix; its message is shown as is."""


@contextmanager
def _lock(path: Path) -> Iterator[None]:
    """Hold the one-run-at-a-time lock, or raise BlockingIOError."""
    with open(path, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _record(store: records.Store, device_id: str) -> records.MeshRecord:
    if device_id not in store.records:
        raise UserError(f"no switch with id {device_id}")
    return store.records[device_id]


def _mac_like(old: bytes, new: str) -> bytes:
    """``new`` in the style the record already stores its address in (case, colons)."""
    if old.decode(errors="replace").upper() == new.upper():
        return old
    text = new if b":" in old or not old else new.replace(":", "")
    return (text.lower() if old.islower() else text.upper()).encode()


def cmd_list(env: Env, _args: argparse.Namespace) -> Any:
    """Every node in Brilliant's switch list, the panel included."""
    store = env.load_store()
    return [{"device_id": r.device_id, "address": r.address, "name": None, "type": r.type}
            for r in sorted(store.records.values(), key=lambda r: r.address)]


def cmd_scan(env: Env, args: argparse.Namespace) -> Any:
    """Factory-reset switches nearby, nearest first."""
    return [{"uuid": u.uuid.hex(), "rssi": u.rssi} for u in env.radio().scan(args.seconds)]


def _configure(env: Env, store: records.Store, bus: Radio, path: str, address: int,
               device_key: bytes, models: list[int]) -> None:
    """Add the app key and bind ``models`` on the switch's primary element."""
    state = client.ClientState.load(env.state_path, store.used_addresses())
    with bus.connect(path, radio.PROXY) as bearer:
        mesh = client.MeshClient(bearer, store.net_key, store.iv_index, src=state.address,
                                 seqs=state.reserve)
        steps = [(config.appkey_add(NET_INDEX, APP_INDEX, store.app_key), config.OP_APPKEY_STATUS)]
        steps += [(config.model_app_bind(address + PRIMARY_ELEMENT, APP_INDEX, m),
                   config.OP_MODEL_APP_STATUS) for m in dict.fromkeys(models)]
        for message, status in steps:
            reply = mesh.request(address, device_key, message, status)
            if reply is None or reply[:1] != bytes([config.STATUS_SUCCESS]):
                raise UserError("the switch paired but didn't finish setting up: factory-reset "
                                "it and try again")


def cmd_add(env: Env, args: argparse.Namespace) -> Any:
    """Pair, configure and (where the switch list can be written) record one switch."""
    store = env.load_store()
    template = _record(store, args.replace or args.like)
    bus = env.radio()
    found = next((u for u in bus.scan(SCAN_S) if u.uuid.hex() == args.uuid.lower()), None)
    if found is None:
        raise UserError("that switch isn't advertising: factory-reset it and keep it nearby")
    state = client.ClientState.load(env.state_path, store.used_addresses())
    address = template.address if args.replace else client.next_address(
        store.used_addresses() | {state.address}, template.elements)
    try:
        with bus.connect(found.path, radio.PROVISIONING) as bearer:
            done = provision.provision(bearer.send, bearer.recv, store.net_key,
                                       iv_index=store.iv_index, address=address)
    except (provision.ProvisioningFailed, TimeoutError, radio.RadioError) as err:
        raise UserError(f"pairing failed, nothing was changed: {err}") from err
    try:
        _configure(env, store, bus, found.path, address, done.device_key, template.models)
    except (TimeoutError, radio.RadioError) as err:
        raise UserError(f"the switch paired but didn't finish setting up: {err}") from err
    written = False
    if args.replace and env.writer.available:
        env.writer.put(template.with_device_key(done.device_key,
                                                _mac_like(template.mac, found.address)))
        written = True
    return {"device_id": template.device_id if args.replace else None, "address": address,
            "name": args.name, "record_written": written}


def cmd_remove(env: Env, args: argparse.Namespace) -> Any:
    """Tell the switch to forget the network (if it answers), then drop its record."""
    store = env.load_store()
    record = _record(store, args.device_id)
    if record.type == records.TYPE_PANEL:
        raise UserError("that's this panel, not a switch")
    if not env.writer.available:
        raise UserError("removing switches isn't possible yet: the switch list can't be changed "
                        "from the panel, and resetting a listed switch would strand it")
    bus = env.radio()
    reset_sent = False
    path = bus.device_path(record.mac.decode(errors="replace"))
    if path is not None:
        state = client.ClientState.load(env.state_path, store.used_addresses())
        try:
            with bus.connect(path, radio.PROXY) as bearer:
                mesh = client.MeshClient(bearer, store.net_key, store.iv_index, src=state.address,
                                         seqs=state.reserve)
                reset_sent = mesh.request(record.address, record.device_key, config.node_reset(),
                                          config.OP_NODE_RESET_STATUS) is not None
        except (TimeoutError, radio.RadioError):
            reset_sent = False
    env.writer.delete(record.device_id)
    return {"removed": True, "reset_sent": reset_sent}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ha-kiosk-mesh", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list").set_defaults(func=cmd_list)
    scan = sub.add_parser("scan")
    scan.add_argument("--seconds", type=float, default=SCAN_S)
    scan.set_defaults(func=cmd_scan)
    add = sub.add_parser("add")
    add.add_argument("uuid")
    add.add_argument("--name", required=True)
    like = add.add_mutually_exclusive_group(required=True)
    like.add_argument("--replace", metavar="DEVICE_ID")
    like.add_argument("--like", metavar="DEVICE_ID")
    add.set_defaults(func=cmd_add)
    remove = sub.add_parser("remove")
    remove.add_argument("device_id")
    remove.set_defaults(func=cmd_remove)
    return parser


def run(argv: list[str], env: Env, write: Callable[[str], Any]) -> int:
    """Run one command; ``write`` gets the JSON output. Returns the exit status."""
    args = _parser().parse_args(argv)
    try:
        with _lock(env.lock_path):
            result, code = args.func(env, args), EXIT_OK
    except BlockingIOError:
        result, code = {"error": "another pairing run is in progress"}, EXIT_BUSY
    except (UserError, client.AddressesExhausted, RecordWriteUnavailable) as err:
        result, code = {"error": str(err)}, EXIT_USER
    write(json.dumps(result))
    return code


def main() -> int:  # pragma: no cover - the panel's wiring
    env = Env(load_store=lambda: records.load_store(records.find_store()),
              radio=radio.BluezRadio, writer=UnavailableWriter(),
              state_path=STATE_PATH, lock_path=LOCK_PATH)
    code = run(sys.argv[1:], env, sys.stdout.write)
    sys.stdout.write("\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
