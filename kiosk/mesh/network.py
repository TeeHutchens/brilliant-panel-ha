"""Network PDU obfuscation and encryption, access messages and GATT proxy framing.

Mesh Profile 1.0.1 sections 3.4 (network), 3.6 (transport) and 3.8 (security).
"""

from __future__ import annotations

from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher
from cryptography.hazmat.primitives.ciphers.aead import AESCCM
from cryptography.hazmat.primitives.ciphers.algorithms import AES
from cryptography.hazmat.primitives.ciphers.modes import ECB

from . import crypto

HEADER_LEN = 7            # IVI/NID, CTL/TTL, SEQ(3), SRC(2)
OBFUSCATED_LEN = 6
PRIVACY_RANDOM_LEN = 7
MIC_ACCESS, MIC_CONTROL = 4, 8
TRANS_MIC = 4
NONCE_NETWORK, NONCE_APPLICATION, NONCE_DEVICE = 0x00, 0x01, 0x02
SEG_BIT, AKF_BIT = 0x80, 0x40
FLOODING = b"\x00"


@dataclass(frozen=True)
class NetworkPdu:
    """A decrypted network PDU: header fields and the lower-transport PDU it carries."""

    ctl: bool
    ttl: int
    seq: int
    src: int
    dst: int
    transport: bytes


def _aes_ecb(key: bytes, block: bytes) -> bytes:
    """One AES block encryption (the privacy function e())."""
    # One block, as the spec defines e(); not a mode used for bulk data.
    enc = Cipher(AES(key), ECB()).encryptor()  # noqa: S305
    return enc.update(block) + enc.finalize()


def _pecb(privacy_key: bytes, iv_index: int, privacy_random: bytes) -> bytes:
    """Privacy block: e(PrivacyKey, 0x0000000000 || IV Index || PrivacyRandom)."""
    return _aes_ecb(privacy_key, bytes(5) + iv_index.to_bytes(4, "big") + privacy_random)


def _xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b, strict=False))  # the pad is longer than the data


def _net_nonce(ctl_ttl: int, seq: int, src: int, iv_index: int) -> bytes:
    return (bytes([NONCE_NETWORK, ctl_ttl]) + seq.to_bytes(3, "big") + src.to_bytes(2, "big")
            + bytes(2) + iv_index.to_bytes(4, "big"))


def decode_network_pdu(pdu: bytes, net_key: bytes, iv_index: int) -> NetworkPdu | None:
    """Decrypt a network PDU with ``net_key``; ``None`` if it isn't for this key or fails its MIC.

    ``iv_index`` is the current IV Index; a PDU whose IVI bit differs uses the previous one.
    """
    if len(pdu) < HEADER_LEN + 2 + MIC_ACCESS:
        return None
    nid, enc_key, priv_key = crypto.k2(net_key, FLOODING)
    if pdu[0] & crypto.NID_MASK != nid:
        return None
    iv = iv_index if (pdu[0] >> 7) == (iv_index & 1) else iv_index - 1
    clear = _xor(pdu[1:HEADER_LEN],
                 _pecb(priv_key, iv, pdu[HEADER_LEN:HEADER_LEN + PRIVACY_RANDOM_LEN]))
    ctl_ttl = clear[0]
    seq, src = int.from_bytes(clear[1:4], "big"), int.from_bytes(clear[4:6], "big")
    ctl = bool(ctl_ttl & 0x80)
    mic = MIC_CONTROL if ctl else MIC_ACCESS
    try:
        plain = AESCCM(enc_key, tag_length=mic).decrypt(_net_nonce(ctl_ttl, seq, src, iv),
                                                       pdu[HEADER_LEN:], None)
    except (InvalidTag, ValueError):
        return None
    return NetworkPdu(ctl, ctl_ttl & 0x7F, seq, src, int.from_bytes(plain[:2], "big"), plain[2:])


def encode_network_pdu(net_key: bytes, iv_index: int, *, ctl: bool, ttl: int, seq: int, src: int,
                       dst: int, transport: bytes) -> bytes:
    """Encrypt and obfuscate a network PDU (the mirror of :func:`decode_network_pdu`)."""
    nid, enc_key, priv_key = crypto.k2(net_key, FLOODING)
    ctl_ttl = (0x80 if ctl else 0) | (ttl & 0x7F)
    mic = MIC_CONTROL if ctl else MIC_ACCESS
    encrypted = AESCCM(enc_key, tag_length=mic).encrypt(
        _net_nonce(ctl_ttl, seq, src, iv_index), dst.to_bytes(2, "big") + transport, None)
    header = bytes([ctl_ttl]) + seq.to_bytes(3, "big") + src.to_bytes(2, "big")
    obfuscated = _xor(header, _pecb(priv_key, iv_index, encrypted[:PRIVACY_RANDOM_LEN]))
    return bytes([((iv_index & 1) << 7) | nid]) + obfuscated + encrypted


def _access_nonce(akf: bool, seq: int, src: int, dst: int, iv_index: int) -> bytes:
    kind = NONCE_APPLICATION if akf else NONCE_DEVICE
    return (bytes([kind, 0]) + seq.to_bytes(3, "big") + src.to_bytes(2, "big")
            + dst.to_bytes(2, "big") + iv_index.to_bytes(4, "big"))


def decode_access(transport: bytes, key: bytes, src: int, dst: int, seq: int, iv_index: int,
                  label: bytes | None = None) -> bytes | None:
    """Decrypt an unsegmented access message; ``key`` is the AppKey (AKF=1) or DevKey (AKF=0).

    ``label`` is the Label UUID when ``dst`` is a virtual address. ``None`` when the message is
    segmented, is for another AppKey, or fails its TransMIC.
    """
    if not transport or transport[0] & SEG_BIT:
        return None
    akf = bool(transport[0] & AKF_BIT)
    if akf and transport[0] & crypto.AID_MASK != crypto.k4(key):
        return None
    try:
        return AESCCM(key, tag_length=TRANS_MIC).decrypt(
            _access_nonce(akf, seq, src, dst, iv_index), transport[1:], label)
    except (InvalidTag, ValueError):
        return None


def encode_access(payload: bytes, key: bytes, *, akf: bool, src: int, dst: int, seq: int,
                  iv_index: int) -> bytes:
    """Encrypt an unsegmented access message into a lower-transport PDU (≤ 11 bytes payload)."""
    aid = crypto.k4(key) if akf else 0
    header = bytes([(AKF_BIT if akf else 0) | aid])
    return header + AESCCM(key, tag_length=TRANS_MIC).encrypt(
        _access_nonce(akf, seq, src, dst, iv_index), payload, None)


# Lower transport segmentation (Mesh Profile 1.0.1 3.5.2.2-3.5.2.3, 3.5.3).
UNSEGMENTED_MAX = 11      # access payload bytes that fit one PDU with a 4-byte TransMIC
SEGMENT_LEN = 12
SEQ_ZERO_BITS, SEQ_ZERO_MASK = 13, 0x1FFF
SEG_O_SHIFT, SEG_N_MASK = 5, 0x1F
CONTROL_OPCODE_MASK, OP_SEGMENT_ACK = 0x7F, 0x00
ACK_LEN = 7               # opcode, OBO|SeqZero|RFU (2), BlockAck (4)


def segment_count(payload_len: int) -> int:
    """Segments a segmented access message of ``payload_len`` bytes takes (TransMIC included)."""
    return -(-(payload_len + TRANS_MIC) // SEGMENT_LEN)


def encode_segmented_access(payload: bytes, key: bytes, *, akf: bool, src: int, dst: int,
                            seq: int, iv_index: int) -> list[bytes]:
    """Lower-transport PDUs of a segmented access message, segment ``o`` sent with ``seq + o``.

    The upper transport PDU is encrypted once with SeqAuth = ``seq`` (SZMIC 0, 4-byte TransMIC)
    and cut into 12-byte segments; a resent segment keeps its bytes and takes a new network seq.
    """
    aid = crypto.k4(key) if akf else 0
    upper = AESCCM(key, tag_length=TRANS_MIC).encrypt(
        _access_nonce(akf, seq, src, dst, iv_index), payload, None)
    chunks = [upper[i:i + SEGMENT_LEN] for i in range(0, len(upper), SEGMENT_LEN)]
    seg_n = len(chunks) - 1
    first = bytes([SEG_BIT | (AKF_BIT if akf else 0) | aid])
    seq_zero = seq & SEQ_ZERO_MASK
    return [first + (seq_zero << 10 | o << SEG_O_SHIFT | seg_n).to_bytes(3, "big") + chunk
            for o, chunk in enumerate(chunks)]


def encode_segment_ack(seq_zero: int, block: int) -> bytes:
    """A Segment Acknowledgment control PDU (OBO 0) for the message with ``seq_zero``."""
    return (bytes([OP_SEGMENT_ACK]) + ((seq_zero & SEQ_ZERO_MASK) << 2).to_bytes(2, "big")
            + block.to_bytes(4, "big"))


def parse_segment_ack(transport: bytes) -> tuple[int, int] | None:
    """``(seq_zero, block_ack)`` of a Segment Acknowledgment control PDU, else None."""
    opcode = transport[0] & (SEG_BIT | CONTROL_OPCODE_MASK) if transport else None
    if len(transport) != ACK_LEN or opcode != OP_SEGMENT_ACK:
        return None
    return (int.from_bytes(transport[1:3], "big") >> 2) & SEQ_ZERO_MASK, int.from_bytes(
        transport[3:], "big")


# GATT proxy framing (Mesh Protocol 1.1 section 6.3): header = SAR << 6 | message type.
PROXY_NETWORK, PROXY_BEACON, PROXY_CONFIG, PROXY_PROVISIONING = 0x00, 0x01, 0x02, 0x03
SAR_COMPLETE, SAR_FIRST, SAR_CONTINUE, SAR_LAST = 0, 1, 2, 3
SAR_SHIFT, TYPE_MASK = 6, 0x3F


def proxy_segments(kind: int, pdu: bytes, size: int) -> list[bytes]:
    """``pdu`` as proxy PDUs of at most ``size`` bytes (ATT MTU - 3), header included."""
    room = size - 1
    if len(pdu) <= room:
        return [bytes([SAR_COMPLETE << SAR_SHIFT | kind]) + pdu]
    chunks = [pdu[i:i + room] for i in range(0, len(pdu), room)]
    sars = [SAR_FIRST] + [SAR_CONTINUE] * (len(chunks) - 2) + [SAR_LAST]
    return [bytes([sar << SAR_SHIFT | kind]) + c for sar, c in zip(sars, chunks, strict=True)]


class ProxyReassembler:
    """Joins proxy PDUs from a GATT notification stream back into whole messages."""

    def __init__(self) -> None:
        self._kind: int | None = None
        self._parts: list[bytes] = []

    def feed(self, chunk: bytes) -> tuple[int, bytes] | None:
        """``(message type, message)`` once complete; None while segments are pending.

        A segment that doesn't continue an open message is dropped, as the spec requires.
        """
        if not chunk:
            return None
        sar, kind, body = chunk[0] >> SAR_SHIFT, chunk[0] & TYPE_MASK, chunk[1:]
        if sar == SAR_COMPLETE:
            self._kind, self._parts = None, []
            return kind, body
        if sar == SAR_FIRST:
            self._kind, self._parts = kind, [body]
            return None
        if self._kind != kind:
            self._kind, self._parts = None, []
            return None
        self._parts.append(body)
        if sar == SAR_CONTINUE:
            return None
        message = b"".join(self._parts)
        self._kind, self._parts = None, []
        return kind, message
