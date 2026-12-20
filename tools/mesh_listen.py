#!/usr/bin/env python3
"""Listen to the switch mesh for a while and print who talks to whom (run ON the panel):

  cd /data/switch-embedded
  env/bin/python /etc/ha-kiosk/mesh_listen.py [seconds]

Read-only: ``btmon -w`` records what the controller already hears while Brilliant scans (nothing
is started, paused or sent), then mesh network PDUs (AD type 0x2A) are decoded with the keys from
the panel's store, held in memory only. Prints ``src -> dst opcode`` lines; never a key.
"""

from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kiosk"))

from mesh import network, records

DEFAULT_SECONDS = 20
BTMON = "/usr/bin/btmon"
BTSNOOP_HEADER_LEN = 16
RECORD_HEADER = struct.Struct(">IIIIq")
MONITOR_EVENT = 3                  # btsnoop monitor opcode for an HCI event
LE_META, LE_ADV_REPORT, LE_EXT_ADV_REPORT = 0x3E, 0x02, 0x0D
AD_MESH_MESSAGE = 0x2A
ADV_REPORT_FIXED = 9               # event type, address type, address(6), data length
EXT_ADV_REPORT_FIXED = 24          # up to and including the data length byte
OPCODE_NAMES = {0x8204: "Generic OnOff Status", 0x8208: "Generic Level Status",
                0x8201: "Generic OnOff Get", 0x8202: "Generic OnOff Set",
                0x8203: "Generic OnOff Set Unack", 0x8206: "Generic Level Set"}


def ad_structures(data: bytes) -> Iterator[tuple[int, bytes]]:
    """``(AD type, payload)`` for each AD structure in advertising data."""
    i = 0
    while i < len(data) and data[i]:
        n = data[i]
        yield data[i + 1], data[i + 2:i + 1 + n]
        i += 1 + n


def advertising_data(event: bytes) -> Iterator[bytes]:
    """Advertising data of every report in one HCI LE (extended) advertising report event."""
    if len(event) < 4 or event[0] != LE_META:
        return
    sub, count, i = event[2], event[3], 4
    fixed = {LE_ADV_REPORT: ADV_REPORT_FIXED, LE_EXT_ADV_REPORT: EXT_ADV_REPORT_FIXED}.get(sub)
    if fixed is None:
        return
    for _ in range(count):
        if i + fixed > len(event):
            return
        n = event[i + fixed - 1]
        yield event[i + fixed:i + fixed + n]
        i += fixed + n + (1 if sub == LE_ADV_REPORT else 0)  # legacy reports end with RSSI


def mesh_pdus(snoop: bytes) -> Iterator[bytes]:
    """Mesh network PDUs heard in a btsnoop monitor capture."""
    i = BTSNOOP_HEADER_LEN
    while i + RECORD_HEADER.size <= len(snoop):
        _, incl, flags, _, _ = RECORD_HEADER.unpack_from(snoop, i)
        body = snoop[i + RECORD_HEADER.size:i + RECORD_HEADER.size + incl]
        i += RECORD_HEADER.size + incl
        if flags & 0xFFFF != MONITOR_EVENT:
            continue
        for data in advertising_data(body):
            yield from (p for t, p in ad_structures(data) if t == AD_MESH_MESSAGE)


def opcode(payload: bytes) -> int:
    """The access-layer opcode at the start of ``payload`` (1, 2 or 3 octets)."""
    size = 1 if payload[0] < 0x80 else 2 if payload[0] < 0xC0 else 3
    return int.from_bytes(payload[:size], "big")


def describe(store: records.Store, pdu: bytes) -> str | None:
    """One output line for a PDU this network's key opens, or None."""
    net = network.decode_network_pdu(pdu, store.net_key, store.iv_index)
    if net is None:
        return None
    if net.ctl:
        return f"src {net.src} -> dst {net.dst:#06x}  control"
    payload = network.decode_access(net.transport, store.app_key, net.src, net.dst, net.seq,
                                    store.iv_index)
    if payload is None:
        return f"src {net.src} -> dst {net.dst:#06x}  (segmented or device-key message)"
    op = opcode(payload)
    return f"src {net.src} -> dst {net.dst:#06x}  {op:#06x} {OPCODE_NAMES.get(op, '')}".rstrip()


def main() -> None:
    """Capture for the given seconds, then print decoded lines with a count of the rest."""
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SECONDS
    store = records.load_store(records.find_store())
    with tempfile.TemporaryDirectory() as tmp:
        cap = Path(tmp) / "mesh.snoop"
        btmon = subprocess.Popen(  # noqa: S603 - fixed argv
            [BTMON, "-w", str(cap)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"listening {seconds:.0f} s ...", flush=True)
        time.sleep(seconds)
        btmon.terminate()
        btmon.wait()
        snoop = cap.read_bytes()
    heard = opened = 0
    for pdu in mesh_pdus(snoop):
        heard += 1
        line = describe(store, pdu)
        if line:
            opened += 1
            print(line)
    print(f"{heard} mesh PDUs heard, {opened} opened with this network's key")


if __name__ == "__main__":
    main()
