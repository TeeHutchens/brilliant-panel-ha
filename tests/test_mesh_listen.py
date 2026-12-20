"""tools/mesh_listen.py: pull mesh PDUs out of a btsnoop capture and decode them."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "kiosk"))

from mesh import network, records  # noqa: E402

_spec = importlib.util.spec_from_file_location("mesh_listen", ROOT / "tools" / "mesh_listen.py")
assert _spec and _spec.loader
listen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(listen)

NET_KEY = bytes.fromhex("7dd7364cd842ad18c17c2b820c84c3d6")
APP_KEY = bytes.fromhex("63964771734fbd76e3b40519d1d94a48")


def capture(*ad_payloads: bytes) -> bytes:
    """A btsnoop monitor file holding one legacy advertising report per payload."""
    out = b"btsnoop\x00" + struct.pack(">II", 1, 2001)
    for ad in ad_payloads:
        data = bytes([len(ad) + 1, listen.AD_MESH_MESSAGE]) + ad
        report = bytes([0, 1]) + bytes(6) + bytes([len(data)]) + data + b"\xc0"
        event = bytes([listen.LE_META, 2 + len(report), listen.LE_ADV_REPORT, 1]) + report
        out += struct.pack(">IIIIq", len(event), len(event), listen.MONITOR_EVENT, 0, 0) + event
    return out


def test_decodes_status_from_capture() -> None:
    status = bytes.fromhex("820401")  # Generic OnOff Status, on
    transport = network.encode_access(
        status, APP_KEY, akf=True, src=25, dst=0xC000, seq=7, iv_index=0
    )
    pdu = network.encode_network_pdu(
        NET_KEY, 0, ctl=False, ttl=5, seq=7, src=25, dst=0xC000, transport=transport
    )
    store = records.Store(net_key=NET_KEY, app_key=APP_KEY, iv_index=0, records={})
    pdus = list(listen.mesh_pdus(capture(pdu, b"\x00" * 20)))
    assert len(pdus) == 2
    assert listen.describe(store, pdus[0]) == "src 25 -> dst 0xc000  0x8204 Generic OnOff Status"
    assert listen.describe(store, pdus[1]) is None
