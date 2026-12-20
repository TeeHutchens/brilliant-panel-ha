"""The panel's saved mesh state: keys, IV index and one ``mesh_device:<id>`` record per node.

The store (``/var/brilliant/<device>.history/*/20200923``) is base64 of a log of Thrift-binary
variable entries (field 1 name, field 2 value); the newest entry of a name wins. Records are
decoded into a small generic Thrift tree that re-encodes byte-for-byte, so a record can be changed
in one place (the device key, say) and written back in exactly the format Brilliant wrote it.
See docs/hardware-and-services.md section 5.1. The keys are secrets: nothing here prints them.
"""

from __future__ import annotations

import base64
import binascii
import glob
import os
import re
import struct
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

# Thrift binary type ids
STOP, BOOL, BYTE, DOUBLE, I16, I32, I64, BINARY, STRUCT, MAP, SET, LIST = (
    0, 2, 3, 4, 6, 8, 10, 11, 12, 13, 14, 15)
_FIXED = {BOOL: ">B", BYTE: ">b", DOUBLE: ">d", I16: ">h", I32: ">i", I64: ">q"}
MAX_LEN = 1 << 20

TYPE_PANEL = 19
KEY_LEN = 16
RECORD_PREFIX = "mesh_device:"
STORE_GLOB = "/var/brilliant/*.history/*/20200923"   # the message bus's saved store, on the panel
_B64_JUNK = re.compile(rb"[^A-Za-z0-9+/]")
_HEX_KEY = re.compile(rb"[0-9a-fA-F]{32}")
_TRUE = (b"true", b"True", b"1", b"\x01")


@dataclass
class TStruct:
    """A decoded Thrift struct: its fields in wire order as ``(field id, type, value)``."""

    fields: list[tuple[int, int, Any]]

    def get(self, fid: int, default: Any = None) -> Any:
        """The value of field ``fid`` (first occurrence), or ``default``."""
        return next((v for f, _, v in self.fields if f == fid), default)

    def set(self, fid: int, value: Any) -> None:
        """Replace the value of an existing field ``fid``."""
        self.fields = [(f, t, value if f == fid else v) for f, t, v in self.fields]


def _read(b: bytes, i: int, t: int) -> tuple[Any, int]:
    if t in _FIXED:
        size = struct.calcsize(_FIXED[t])
        return struct.unpack(_FIXED[t], b[i:i + size])[0], i + size
    if t == BINARY:
        (n,) = struct.unpack(">i", b[i:i + 4])
        if not 0 <= n <= len(b) - i - 4:
            raise ValueError("bad length")
        return b[i + 4:i + 4 + n], i + 4 + n
    if t == STRUCT:
        fields = []
        while True:
            ft = b[i]
            i += 1
            if ft == STOP:
                return TStruct(fields), i
            (fid,) = struct.unpack(">h", b[i:i + 2])
            value, i = _read(b, i + 2, ft)
            fields.append((fid, ft, value))
    if t in (LIST, SET):
        et = b[i]
        (n,) = struct.unpack(">i", b[i + 1:i + 5])
        if not 0 <= n <= MAX_LEN:
            raise ValueError("bad count")
        i += 5
        items = []
        for _ in range(n):
            item, i = _read(b, i, et)
            items.append(item)
        return (et, items), i
    if t == MAP:
        kt, vt = b[i], b[i + 1]
        (n,) = struct.unpack(">i", b[i + 2:i + 6])
        if not 0 <= n <= MAX_LEN:
            raise ValueError("bad count")
        i += 6
        pairs = []
        for _ in range(n):
            k, i = _read(b, i, kt)
            v, i = _read(b, i, vt)
            pairs.append((k, v))
        return (kt, vt, pairs), i
    raise ValueError(f"unknown thrift type {t}")


def _write(t: int, v: Any) -> bytes:
    if t in _FIXED:
        return struct.pack(_FIXED[t], v)
    if t == BINARY:
        return struct.pack(">i", len(v)) + v
    if t == STRUCT:
        return encode_struct(v)
    if t in (LIST, SET):
        et, items = v
        return bytes([et]) + struct.pack(">i", len(items)) + b"".join(_write(et, x) for x in items)
    if t == MAP:
        kt, vt, pairs = v
        return (bytes([kt, vt]) + struct.pack(">i", len(pairs))
                + b"".join(_write(kt, k) + _write(vt, x) for k, x in pairs))
    raise ValueError(f"unknown thrift type {t}")


def decode_struct(b: bytes) -> TStruct:
    """Decode one Thrift-binary struct that fills ``b`` exactly."""
    value, end = _read(b, 0, STRUCT)
    if end != len(b):
        raise ValueError("trailing bytes")
    return value


def encode_struct(s: TStruct) -> bytes:
    """Encode a struct back to Thrift binary, fields in their original order."""
    body = b"".join(bytes([t]) + struct.pack(">h", f) + _write(t, v) for f, t, v in s.fields)
    return body + bytes([STOP])


def _b64decode(raw: bytes) -> bytes:
    return base64.b64decode(raw + b"=" * (-len(raw) % 4))


def _struct_any(raw: bytes) -> tuple[TStruct, bool] | None:
    """Decode ``raw`` as a struct, or as base64 of one; also says which form it was."""
    for is_b64 in (False, True):
        try:
            return decode_struct(_b64decode(raw) if is_b64 else raw), is_b64
        except (ValueError, IndexError, struct.error, binascii.Error):
            continue
    return None


def _encode_any(s: TStruct, is_b64: bool) -> bytes:
    raw = encode_struct(s)
    return base64.b64encode(raw) if is_b64 else raw


def _key_bytes(value: bytes) -> bytes:
    """A key stored either as 32 hex characters or as 16 raw bytes."""
    if _HEX_KEY.fullmatch(value):
        return bytes.fromhex(value.decode())
    if len(value) == KEY_LEN:
        return value
    raise ValueError(f"unexpected key format (length {len(value)})")


@dataclass(frozen=True)
class MeshRecord:
    """One node's saved record. ``device_key`` is secret and left out of ``repr``; it is empty for
    records that carry none (the panel's own record on a real panel)."""

    device_id: str
    type: int
    address: int
    device_key: bytes = field(repr=False)
    mac: bytes
    is_plug: bool
    models: list[int]
    elements: int
    _tree: TStruct = field(repr=False, compare=False)
    _b64: bool = field(repr=False, compare=False)

    def with_device_key(self, device_key: bytes, mac: bytes) -> MeshRecord:
        """A copy for a re-paired node: new device key and Bluetooth address, all else kept."""
        tree = decode_struct(encode_struct(self._tree))
        kt, vt, pairs = tree.get(6)
        old_key = dict(pairs).get(b"device_key")
        if old_key is None:
            raise ValueError("record has no device key to replace")
        new_key = device_key.hex().encode() if _HEX_KEY.fullmatch(old_key) else device_key
        pairs = [(k, new_key if k == b"device_key" else mac if k == b"mac_address" else v)
                 for k, v in pairs]
        tree.set(6, (kt, vt, pairs))
        return replace(self, device_key=device_key, mac=mac, _tree=tree)


def parse_record(device_id: str, raw: bytes) -> MeshRecord:
    """Parse a ``mesh_device`` value (raw Thrift or base64 of it)."""
    found = _struct_any(raw)
    if found is None:
        raise ValueError("not a mesh_device record")
    tree, is_b64 = found
    settings = dict(tree.get(6, (BINARY, BINARY, []))[2])
    found_elements = _struct_any(settings.get(b"mesh_elements", b""))
    elements = found_elements[0].get(1, (STRUCT, []))[1] if found_elements else []
    if not elements:
        raise ValueError("record has no mesh element")
    first = elements[0]
    return MeshRecord(
        device_id=device_id, type=tree.get(3), address=first.get(2),
        device_key=_key_bytes(settings[b"device_key"]) if b"device_key" in settings else b"",
        mac=settings.get(b"mac_address", b""),
        is_plug=settings.get(b"is_plug", b"") in _TRUE,
        models=[m.get(1) for m in first.get(3, (STRUCT, []))[1]],
        elements=len(elements), _tree=tree, _b64=is_b64)


def encode_record(r: MeshRecord) -> bytes:
    """The record in the same form (raw or base64) it was read in."""
    return _encode_any(r._tree, r._b64)


@dataclass(frozen=True)
class Store:
    """Keys, IV index and node records read from the panel. Keys are left out of ``repr``."""

    net_key: bytes = field(repr=False)
    app_key: bytes = field(repr=False)
    iv_index: int
    records: dict[str, MeshRecord]

    def used_addresses(self) -> set[int]:
        """Every element address a record holds (a node takes one per element)."""
        return {r.address + i for r in self.records.values() for i in range(r.elements)}

    @property
    def panel_address(self) -> int | None:
        """The panel's own unicast address (its record has type 19)."""
        return next((r.address for r in self.records.values() if r.type == TYPE_PANEL), None)


def _variables(data: bytes) -> dict[str, bytes]:
    """Newest value of every variable entry in the decoded store."""
    out: dict[str, bytes] = {}
    entry = re.compile(rb"\x0b\x00\x01(....)", re.DOTALL)
    for m in entry.finditer(data):
        (n,) = struct.unpack(">i", m.group(1))
        start = m.end()
        if not 0 < n <= 200 or data[start + n:start + n + 3] != b"\x0b\x00\x02":
            continue
        try:
            name = data[start:start + n].decode("ascii")
            value, _ = _read(data, start + n + 3, BINARY)
        except (UnicodeDecodeError, ValueError, struct.error):
            continue
        out[name] = value
    return out


def _single_key(value: bytes, key_field: int) -> bytes:
    found = _struct_any(value)
    items = found[0].get(1, (STRUCT, []))[1] if found else []
    if len(items) != 1:
        raise ValueError(f"expected one key, found {len(items)}")
    return _key_bytes(items[0].get(key_field))


def load_store(path: Path) -> Store:
    """Read the panel's saved mesh state from the store file at ``path``."""
    data = _b64decode(_B64_JUNK.sub(b"", path.read_bytes()))
    variables = _variables(data)
    recs = {}
    for name, value in variables.items():
        if name.startswith(RECORD_PREFIX):
            device_id = name[len(RECORD_PREFIX):]
            try:
                recs[device_id] = parse_record(device_id, value)
            except (ValueError, KeyError, IndexError):
                continue
    return Store(net_key=_single_key(variables["net_keys"], 2),
                 app_key=_single_key(variables["app_keys"], 3),
                 iv_index=int(variables["iv_index"]), records=recs)


def find_store() -> Path:
    """The newest saved store on this panel; FileNotFoundError if there is none."""
    paths = glob.glob(STORE_GLOB)
    if not paths:
        raise FileNotFoundError(f"no mesh store at {STORE_GLOB}")
    return Path(max(paths, key=os.path.getmtime))
