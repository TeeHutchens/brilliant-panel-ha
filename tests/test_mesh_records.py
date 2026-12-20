"""The panel's saved mesh records: parse and re-encode byte-for-byte. Synthetic data only."""

from __future__ import annotations

import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kiosk"))

from mesh import records
from mesh.records import BINARY, I32, LIST, MAP, STRUCT, TStruct, encode_struct

DEV_ID = "00112233445566778899aabbccddeeff"
DEV_KEY = bytes(range(16))
MAC = b"AA:BB:CC:DD:EE:FF"


def element(address: int) -> bytes:
    models = [TStruct([(1, I32, 0x1000), (2, LIST, (I32, [0]))]) for _ in range(4)]
    return encode_struct(TStruct([(1, I32, 0), (2, I32, address), (3, LIST, (STRUCT, models))]))


def record_bytes(address: int = 25, rtype: int = 27) -> bytes:
    elements = encode_struct(
        TStruct([(1, LIST, (STRUCT, [records.decode_struct(element(address))]))])
    )
    settings = [
        (b"device_key", DEV_KEY.hex().encode()),
        (b"is_plug", b"false"),
        (b"mac_address", MAC),
        (b"mesh_elements", base64.b64encode(elements)),
    ]
    return encode_struct(
        TStruct(
            [
                (1, BINARY, DEV_ID.encode()),
                (2, BINARY, b"0" * 32),
                (3, I32, rtype),
                (4, BINARY, b""),
                (5, BINARY, b"x" * 18),
                (6, MAP, (BINARY, BINARY, settings)),
                (7, I32, 1),
                (8, I32, 2),
                (9, I32, 3),
            ]
        )
    )


def keyless_record_bytes(address: int = 17, rtype: int = 19) -> bytes:
    """Like the panel's own record on a real panel: settings hold only mesh_elements, and a field 10."""
    elements = encode_struct(
        TStruct([(1, LIST, (STRUCT, [records.decode_struct(element(address))]))])
    )
    return encode_struct(
        TStruct(
            [
                (1, BINARY, DEV_ID.encode()),
                (2, BINARY, b"0" * 32),
                (3, I32, rtype),
                (4, BINARY, b""),
                (5, BINARY, b""),
                (6, MAP, (BINARY, BINARY, [(b"mesh_elements", base64.b64encode(elements))])),
                (7, I32, 1),
                (8, I32, 2),
                (9, I32, 3),
                (10, I32, 4),
            ]
        )
    )


def test_record_without_device_key() -> None:
    raw = keyless_record_bytes()
    r = records.parse_record(DEV_ID, raw)
    assert (r.type, r.address, r.device_key, r.mac) == (19, 17, b"", b"")
    assert records.encode_record(r) == raw


def test_parse_record_fields() -> None:
    r = records.parse_record(DEV_ID, record_bytes())
    assert (r.device_id, r.type, r.address, r.device_key, r.mac, r.is_plug) == (
        DEV_ID,
        27,
        25,
        DEV_KEY,
        MAC,
        False,
    )
    assert r.models == [0x1000] * 4
    assert r.elements == 1


def test_encode_round_trip() -> None:
    raw = record_bytes()
    assert records.encode_record(records.parse_record(DEV_ID, raw)) == raw


def test_replace_device_key_keeps_everything_else() -> None:
    r = records.parse_record(DEV_ID, record_bytes())
    new = records.parse_record(
        DEV_ID, records.encode_record(r.with_device_key(bytes(16), b"11:22"))
    )
    assert (new.device_key, new.mac, new.address, new.type) == (bytes(16), b"11:22", 25, 27)


def store_text(entries: list[tuple[str, bytes]]) -> bytes:
    """A store file: base64 of variable entries (field 1 name, field 2 value), newest last."""
    body = b"".join(
        encode_struct(TStruct([(1, BINARY, n.encode()), (2, BINARY, v)])) for n, v in entries
    )
    return base64.b64encode(body)


def keylist(items: list[TStruct]) -> bytes:
    return base64.b64encode(encode_struct(TStruct([(1, LIST, (STRUCT, items))])))


def test_load_store(tmp_path: Path) -> None:
    net = TStruct([(1, I32, 0), (2, BINARY, bytes(range(16, 32)).hex().encode())])
    app = TStruct([(1, I32, 0), (2, I32, 0), (3, BINARY, bytes(range(32, 48)))])
    f = tmp_path / "20200923"
    f.write_bytes(
        store_text(
            [
                ("net_keys", keylist([net])),
                ("app_keys", keylist([app])),
                ("iv_index", b"0"),
                ("iv_index", b"7"),
                (f"mesh_device:{DEV_ID}", record_bytes(25)),
                ("mesh_device:" + "1" * 32, keyless_record_bytes(17, rtype=19)),
            ]
        )
    )
    s = records.load_store(f)
    assert (s.net_key, s.app_key, s.iv_index) == (bytes(range(16, 32)), bytes(range(32, 48)), 7)
    assert s.records[DEV_ID].address == 25 and s.panel_address == 17
    assert sorted(r.address for r in s.records.values()) == [17, 25]


def test_store_repr_hides_keys(tmp_path: Path) -> None:
    net = TStruct([(1, I32, 0), (2, BINARY, b"ab" * 16)])
    app = TStruct([(1, I32, 0), (2, I32, 0), (3, BINARY, b"cd" * 16)])
    f = tmp_path / "20200923"
    f.write_bytes(
        store_text(
            [
                ("net_keys", keylist([net])),
                ("app_keys", keylist([app])),
                ("iv_index", b"1"),
                (f"mesh_device:{DEV_ID}", record_bytes()),
            ]
        )
    )
    s = records.load_store(f)
    text = repr(s) + repr(s.records[DEV_ID])
    assert "abab" not in text and "cdcd" not in text and DEV_KEY.hex() not in text
