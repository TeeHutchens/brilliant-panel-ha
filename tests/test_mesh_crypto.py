"""Bluetooth Mesh crypto and network-layer decoding, checked against the Mesh Profile 1.0.1 sample
data (section 8), as reproduced in BlueZ's unit/test-mesh-crypto.c. Published sample keys only."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kiosk"))

from mesh import crypto, network

H = bytes.fromhex
NET_KEY = H("7dd7364cd842ad18c17c2b820c84c3d6")
APP_KEY = H("63964771734fbd76e3b40519d1d94a48")


def test_s1() -> None:
    assert crypto.s1(b"test") == H("b73cefbd641ef2ea598c2b6efb62f79c")  # 8.1.1


def test_k1() -> None:
    okm = crypto.k1(
        H("3216d1509884b533248541792b877f98"), crypto.s1(b"salt"), crypto.s1(b"info")
    )  # P = s1("info") in 8.1.2
    assert okm == H("f6ed15a8934afbe7d83e8dcb57fcf5d7")  # 8.1.2


def test_k2_flooding() -> None:
    nid, enc, priv = crypto.k2(H("f7a2a44f8e8a8029064f173ddc1e2b00"), b"\x00")  # 8.1.3
    assert (nid, enc, priv) == (
        0x7F,
        H("9f589181a0f50de73c8070c7a6d27f46"),
        H("4c715bd4a64b938f99b453351653124f"),
    )


def test_k3_and_k4() -> None:
    assert crypto.k3(H("f7a2a44f8e8a8029064f173ddc1e2b00")) == H("ff046958233db014")  # 8.1.5
    assert crypto.k4(H("3216d1509884b533248541792b877f98")) == 0x38  # 8.1.6
    assert crypto.k4(APP_KEY) == 0x26  # 8.2.1


def test_network_keys() -> None:
    assert crypto.k2(NET_KEY, b"\x00") == (
        0x68,
        H("0953fa93e7caac9638f58820220a398e"),
        H("8b84eedec100067d670971dd2aa700cf"),
    )  # 8.2.2
    assert crypto.k3(NET_KEY) == H("3ecaff672f673370")  # 8.2.4


def test_decode_control_message_1() -> None:
    pdu = H("68eca487516765b5e5bfdacbaf6cb7fb6bff871f035444ce83a670df")  # 8.3.1
    got = network.decode_network_pdu(pdu, NET_KEY, 0x12345678)
    assert got is not None
    assert (got.ctl, got.ttl, got.seq, got.src, got.dst) == (True, 0, 1, 0x1201, 0xFFFD)
    assert got.transport == H("034b50057e400000010000")


def test_encode_control_message_1() -> None:
    pdu = network.encode_network_pdu(
        NET_KEY,
        0x12345678,
        ctl=True,
        ttl=0,
        seq=1,
        src=0x1201,
        dst=0xFFFD,
        transport=H("034b50057e400000010000"),
    )
    assert pdu == H("68eca487516765b5e5bfdacbaf6cb7fb6bff871f035444ce83a670df")


def test_decode_access_message_22() -> None:
    pdu = H("e8d85caecef1e3ed31f3fdcf88a411135fea55df730b6b28e255")  # 8.3.22 (virtual address)
    got = network.decode_network_pdu(pdu, NET_KEY, 0x12345677)
    assert got is not None and (got.src, got.dst, got.seq, got.ttl) == (0x1234, 0xB529, 0x07080B, 3)
    assert got.transport == H("663871b904d431526316ca48a0")
    msg = network.decode_access(
        got.transport,
        APP_KEY,
        got.src,
        got.dst,
        got.seq,
        0x12345677,
        label=H("0073e7e4d8b9440faf8415df4c56c0e1"),
    )
    assert msg == H("d50a0048656c6c6f")


def test_wrong_key_returns_none() -> None:
    pdu = H("68eca487516765b5e5bfdacbaf6cb7fb6bff871f035444ce83a670df")
    assert network.decode_network_pdu(pdu, APP_KEY, 0x12345678) is None
    assert network.decode_network_pdu(b"\x00\x01", NET_KEY, 0x12345678) is None
