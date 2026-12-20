"""Mesh Profile 1.0.1 section 3.8.2 key-derivation functions (s1, k1-k4) on AES-CMAC."""

from __future__ import annotations

from cryptography.hazmat.primitives.ciphers.algorithms import AES
from cryptography.hazmat.primitives.cmac import CMAC

ZERO_KEY = bytes(16)
NID_MASK = 0x7F
AID_MASK = 0x3F


def aes_cmac(key: bytes, message: bytes) -> bytes:
    """AES-CMAC of ``message`` under the 16-byte ``key``."""
    mac = CMAC(AES(key))
    mac.update(message)
    return mac.finalize()


def s1(m: bytes) -> bytes:
    """Salt generation: AES-CMAC with an all-zero key (3.8.2.4)."""
    return aes_cmac(ZERO_KEY, m)


def k1(n: bytes, salt: bytes, p: bytes) -> bytes:
    """Derivation function k1 (3.8.2.5), used for the provisioning and identity keys."""
    return aes_cmac(aes_cmac(salt, n), p)


def k2(n: bytes, p: bytes) -> tuple[int, bytes, bytes]:
    """Network key material (3.8.2.6): NID, encryption key and privacy key for NetKey ``n``."""
    t = aes_cmac(s1(b"smk2"), n)
    t1 = aes_cmac(t, p + b"\x01")
    t2 = aes_cmac(t, t1 + p + b"\x02")
    t3 = aes_cmac(t, t2 + p + b"\x03")
    return t1[-1] & NID_MASK, t2, t3


def k3(n: bytes) -> bytes:
    """Network ID (3.8.2.7): the last 64 bits of the CMAC chain."""
    return aes_cmac(aes_cmac(s1(b"smk3"), n), b"id64\x01")[8:]


def k4(n: bytes) -> int:
    """Application key identifier AID (3.8.2.8)."""
    return aes_cmac(aes_cmac(s1(b"smk4"), n), b"id6\x01")[-1] & AID_MASK
