"""Configuration messages a provisioner sends a new switch (Mesh Protocol 1.1 section 4.3).

Access-layer payloads only (opcode + parameters, little-endian fields): they are sent encrypted
with the switch's device key. Opcodes and layouts follow BlueZ mesh/cfgmod.h and cfgmod-server.c.
"""

from __future__ import annotations

OP_APPKEY_ADD = 0x00
OP_COMPOSITION_STATUS = 0x02
OP_APPKEY_STATUS = 0x8003
OP_COMPOSITION_GET = 0x8008
OP_MODEL_APP_BIND = 0x803D
OP_MODEL_APP_STATUS = 0x803E
OP_NODE_RESET = 0x8049
OP_NODE_RESET_STATUS = 0x804A

ONE_OCTET_MAX = 0x7E
TWO_OCTET_FLAG, OPCODE_KIND_MASK, VENDOR_FLAG = 0x80, 0xC0, 0xC0
INDEX_BITS = 12
SIG_MODEL_MAX = 0xFFFF
STATUS_SUCCESS = 0x00


def _opcode(op: int) -> bytes:
    return bytes([op]) if op <= ONE_OCTET_MAX else op.to_bytes(2, "big")


def _le16(value: int) -> bytes:
    return value.to_bytes(2, "little")


def appkey_add(net_index: int, app_index: int, app_key: bytes) -> bytes:
    """Config AppKey Add: both 12-bit key indexes packed into 3 octets, then the AppKey."""
    packed = (net_index | app_index << INDEX_BITS).to_bytes(3, "little")
    return _opcode(OP_APPKEY_ADD) + packed + app_key


def model_app_bind(element: int, app_index: int, model: int) -> bytes:
    """Config Model App Bind. ``model`` above 0xFFFF is a vendor model: company << 16 | id."""
    model_id = (_le16(model) if model <= SIG_MODEL_MAX
                else _le16(model >> 16) + _le16(model & SIG_MODEL_MAX))
    return _opcode(OP_MODEL_APP_BIND) + _le16(element) + _le16(app_index) + model_id


def node_reset() -> bytes:
    """Config Node Reset: the switch forgets the network and becomes unprovisioned."""
    return _opcode(OP_NODE_RESET)


def composition_get(page: int) -> bytes:
    """Config Composition Data Get for ``page`` (0 lists elements and models)."""
    return _opcode(OP_COMPOSITION_GET) + bytes([page])


def parse(message: bytes) -> tuple[int, bytes] | None:
    """``(opcode, parameters)`` of a configuration message; None for vendor or empty ones.

    For the status replies above, ``parameters[0]`` is the status code (STATUS_SUCCESS = 0),
    except Node Reset Status (no parameters) and Composition Data Status (page, then data).
    """
    if not message or message[0] & OPCODE_KIND_MASK == VENDOR_FLAG:
        return None
    if message[0] & TWO_OCTET_FLAG:
        return (int.from_bytes(message[:2], "big"), message[2:]) if len(message) >= 2 else None
    return message[0], message[1:]
