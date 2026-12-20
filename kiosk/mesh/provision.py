"""Provisioning a switch as its provisioner: no-OOB, CMAC-AES128 algorithm (Mesh Protocol 1.1 5.4).

The bearer is two callables that carry whole provisioning PDUs: over PB-GATT they wrap
``network.proxy_segments`` / ``network.ProxyReassembler`` on the switch's 0x1827 service. Keys are
secrets: nothing here prints them, and ``repr`` of the results leaves them out.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

from . import crypto

PDU_INVITE, PDU_CAPABILITIES, PDU_START, PDU_PUBLIC_KEY = 0x00, 0x01, 0x02, 0x03
PDU_CONFIRMATION, PDU_RANDOM, PDU_DATA, PDU_COMPLETE, PDU_FAILED = 0x05, 0x06, 0x07, 0x08, 0x09

ATTENTION_S = 0
CAPS_LEN = 11
ALGORITHM_CMAC_AES128 = 0x00            # Start: algorithm; Capabilities bit 0
ALGORITHM_CMAC_BIT = 0x0001
START_NO_OOB = bytes([ALGORITHM_CMAC_AES128, 0, 0, 0, 0])  # no OOB public key, no OOB auth
AUTH_NO_OOB = bytes(16)
RANDOM_LEN = 16
POINT_LEN = 32
DATA_MIC_LEN = 8
NONCE_LEN = 13
FLAGS_NONE = 0
# Provisioning Failed error codes (Mesh Protocol 1.1 table 5.42)
ERR_UNEXPECTED_PDU, ERR_CONFIRMATION_FAILED, ERR_UNEXPECTED_ERROR = 0x03, 0x04, 0x07

Send = Callable[[bytes], None]
Receive = Callable[[], bytes]


class ProvisioningFailed(Exception):
    """Provisioning stopped; the switch is left unprovisioned."""


@dataclass(frozen=True)
class SessionKeys:
    """Keys derived once both random values are known. All three are secret."""

    session_key: bytes = field(repr=False)
    session_nonce: bytes = field(repr=False)
    device_key: bytes = field(repr=False)


@dataclass(frozen=True)
class Provisioned:
    """A newly provisioned switch: its device key (secret) and how many elements it has."""

    device_key: bytes = field(repr=False)
    elements: int


def public_key_bytes(key: ec.EllipticCurvePrivateKey) -> bytes:
    """The 64-byte X || Y form of ``key``'s public key used on the wire."""
    numbers = key.public_key().public_numbers()
    return numbers.x.to_bytes(POINT_LEN, "big") + numbers.y.to_bytes(POINT_LEN, "big")


def shared_secret(key: ec.EllipticCurvePrivateKey, peer_public: bytes) -> bytes:
    """P-256 ECDH secret with the peer's 64-byte public key; invalid points raise ValueError."""
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + peer_public)
    return key.exchange(ec.ECDH(), peer)


def confirmation_salt(inputs: bytes) -> bytes:
    """ConfirmationSalt = s1(Invite || Capabilities || Start || both public keys)."""
    return crypto.s1(inputs)


def confirmation(salt: bytes, secret: bytes, random: bytes, auth: bytes = AUTH_NO_OOB) -> bytes:
    """Confirmation value for ``random``: CMAC(k1(secret, salt, "prck"), random || AuthValue)."""
    return crypto.aes_cmac(crypto.k1(secret, salt, b"prck"), random + auth)


def session_keys(salt: bytes, secret: bytes, random_provisioner: bytes,
                 random_device: bytes) -> SessionKeys:
    """Session key, session nonce and device key from the confirmation salt and both randoms."""
    prov_salt = crypto.s1(salt + random_provisioner + random_device)
    return SessionKeys(session_key=crypto.k1(secret, prov_salt, b"prsk"),
                       session_nonce=crypto.k1(secret, prov_salt, b"prsn")[-NONCE_LEN:],
                       device_key=crypto.k1(secret, prov_salt, b"prdk"))


def encrypt_data(keys: SessionKeys, net_key: bytes, *, key_index: int, iv_index: int,
                 address: int, flags: int = FLAGS_NONE) -> bytes:
    """Encrypted Provisioning Data PDU body: NetKey, index, flags, IV index, address, and MIC."""
    data = (net_key + key_index.to_bytes(2, "big") + bytes([flags])
            + iv_index.to_bytes(4, "big") + address.to_bytes(2, "big"))
    return AESCCM(keys.session_key, tag_length=DATA_MIC_LEN).encrypt(keys.session_nonce, data, None)


def _fail(send: Send, code: int, why: str) -> ProvisioningFailed:
    send(bytes([PDU_FAILED, code]))
    return ProvisioningFailed(why)


def _expect(send: Send, recv: Receive, kind: int, length: int) -> bytes:
    """The body of the next PDU, which must be ``kind`` with a ``length``-byte body."""
    pdu = recv()
    if pdu[:1] == bytes([PDU_FAILED]):
        raise ProvisioningFailed(f"switch reported error 0x{pdu[1] if len(pdu) > 1 else 0:02x}")
    if len(pdu) != 1 + length or pdu[0] != kind:
        raise _fail(send, ERR_UNEXPECTED_PDU, f"expected PDU 0x{kind:02x}, got {pdu[:1].hex()}")
    return pdu[1:]


def provision(send: Send, recv: Receive, net_key: bytes, *, iv_index: int, address: int,
              key_index: int = 0, random: Callable[[int], bytes] = os.urandom) -> Provisioned:
    """Provision the switch at the other end of ``send``/``recv`` as unicast ``address``.

    Raises ProvisioningFailed (after telling the switch, where the protocol allows) on any
    mismatch; the switch then stays unprovisioned and nothing needs undoing.
    """
    invite = bytes([ATTENTION_S])
    send(bytes([PDU_INVITE]) + invite)
    caps = _expect(send, recv, PDU_CAPABILITIES, CAPS_LEN)
    if not int.from_bytes(caps[1:3], "big") & ALGORITHM_CMAC_BIT:
        raise ProvisioningFailed("switch does not offer the CMAC-AES128 algorithm")

    key = ec.generate_private_key(ec.SECP256R1())
    ours = public_key_bytes(key)
    send(bytes([PDU_START]) + START_NO_OOB)
    send(bytes([PDU_PUBLIC_KEY]) + ours)
    theirs = _expect(send, recv, PDU_PUBLIC_KEY, 2 * POINT_LEN)
    if theirs == ours:
        raise _fail(send, ERR_UNEXPECTED_ERROR, "switch echoed our public key")
    try:
        secret = shared_secret(key, theirs)
    except ValueError as err:
        raise _fail(send, ERR_UNEXPECTED_ERROR, "switch public key is not on P-256") from err

    salt = confirmation_salt(invite + caps + START_NO_OOB + ours + theirs)
    random_p = random(RANDOM_LEN)
    send(bytes([PDU_CONFIRMATION]) + confirmation(salt, secret, random_p))
    their_conf = _expect(send, recv, PDU_CONFIRMATION, RANDOM_LEN)
    send(bytes([PDU_RANDOM]) + random_p)
    random_d = _expect(send, recv, PDU_RANDOM, RANDOM_LEN)
    if confirmation(salt, secret, random_d) != their_conf:
        raise _fail(send, ERR_CONFIRMATION_FAILED, "switch confirmation did not match")

    keys = session_keys(salt, secret, random_p, random_d)
    send(bytes([PDU_DATA]) + encrypt_data(keys, net_key, key_index=key_index, iv_index=iv_index,
                                          address=address))
    _expect(send, recv, PDU_COMPLETE, 0)
    return Provisioned(device_key=keys.device_key, elements=caps[0])
