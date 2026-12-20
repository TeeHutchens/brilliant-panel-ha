"""Talking to switches as a configuration client through a GATT proxy (Mesh Profile 1.0.1 3, 4).

The client has its own unicast address and sequence numbers, kept in a small state file: never
the panel's address 17, whose sequence numbers belong to Brilliant (a switch drops anything at or
below the last sequence it saw from an address, so sharing one would silence one of us). The
proxy adds our address to its accept list when it sees our first message (Mesh Profile 6.6.1).
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from . import config, network

UNICAST_MAX = 0x7FFF
DEFAULT_TTL = 7
ATTEMPTS = 3
ATTEMPT_S = 5.0


class Bearer(Protocol):
    """Whole network PDUs to and from a proxy (``radio.GattBearer`` on the 0x1828 service)."""

    def send(self, pdu: bytes) -> None: ...

    def recv(self, timeout: float | None = None) -> bytes: ...


class AddressesExhausted(Exception):
    """No unicast address is left above the ones in use."""


def next_address(used: Iterable[int], count: int = 1) -> int:
    """First of ``count`` addresses right above the highest in use (records, panel, client)."""
    first = max(used, default=0) + 1
    if first + count - 1 > UNICAST_MAX:
        raise AddressesExhausted("no free mesh address left")
    return first


@dataclass
class ClientState:
    """Our unicast address and next sequence number, saved before any sequence is used."""

    path: Path
    address: int
    seq: int

    @classmethod
    def load(cls, path: Path, used: Iterable[int]) -> ClientState:
        """The saved state, or a new address above ``used`` on first run."""
        if path.exists():
            saved = json.loads(path.read_text())
            return cls(path, saved["address"], saved["seq"])
        state = cls(path, next_address(used), 0)
        state._save()
        return state

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"address": self.address, "seq": self.seq}))
        os.replace(tmp, self.path)

    def reserve(self, count: int) -> int:
        """First of ``count`` fresh sequence numbers; saved first, so a crash never reuses one."""
        first = self.seq
        self.seq += count
        self._save()
        return first


class MeshClient:
    """Sends configuration messages (device key) and waits for the switch's status reply."""

    def __init__(self, bearer: Bearer, net_key: bytes, iv_index: int, *, src: int,
                 seqs: Callable[[int], int], clock: Callable[[], float] = time.monotonic) -> None:
        self._bearer, self._net_key, self._iv = bearer, net_key, iv_index
        self._src, self._seqs, self._clock = src, seqs, clock

    def _send(self, dst: int, lowers: list[bytes], first_seq: int) -> None:
        for offset, lower in enumerate(lowers):
            self._bearer.send(network.encode_network_pdu(
                self._net_key, self._iv, ctl=False, ttl=DEFAULT_TTL, seq=first_seq + offset,
                src=self._src, dst=dst, transport=lower))

    def _resend(self, dst: int, lowers: list[bytes], missing: list[int]) -> None:
        """Segments keep their bytes and SeqZero; each goes out with a new network sequence."""
        self._send(dst, [lowers[o] for o in missing], self._seqs(len(missing)))

    def request(self, dst: int, device_key: bytes, payload: bytes,
                reply_opcode: int) -> bytes | None:
        """Send ``payload`` to ``dst``; the reply's parameters, or None if it never answers."""
        segmented = len(payload) > network.UNSEGMENTED_MAX
        lowers: list[bytes] = []
        if segmented:
            seq = self._seqs(network.segment_count(len(payload)))
            lowers = network.encode_segmented_access(payload, device_key, akf=False, src=self._src,
                                                     dst=dst, seq=seq, iv_index=self._iv)
            self._send(dst, lowers, seq)
        missing = list(range(len(lowers)))
        for attempt in range(ATTEMPTS):
            if not segmented:     # a resend needs a new sequence, so it is encrypted again
                seq = self._seqs(1)
                self._send(dst, [network.encode_access(payload, device_key, akf=False,
                                                       src=self._src, dst=dst, seq=seq,
                                                       iv_index=self._iv)], seq)
            elif attempt and missing:
                self._resend(dst, lowers, missing)
            reply, missing = self._await(dst, device_key, reply_opcode, lowers,
                                         seq & network.SEQ_ZERO_MASK, missing)
            if reply is not None:
                return reply
        return None

    def _await(self, dst: int, device_key: bytes, reply_opcode: int, lowers: list[bytes],
               seq_zero: int, missing: list[int]) -> tuple[bytes | None, list[int]]:
        """Wait one attempt for the reply, resending segments a Segment Ack says are missing."""
        deadline = self._clock() + ATTEMPT_S
        while (left := deadline - self._clock()) > 0:
            try:
                net = network.decode_network_pdu(self._bearer.recv(left), self._net_key, self._iv)
            except TimeoutError:
                break
            if net is None or net.src != dst or net.dst != self._src:
                continue
            if net.ctl:
                ack = network.parse_segment_ack(net.transport)
                if ack and ack[0] == seq_zero and lowers:
                    missing = [o for o in range(len(lowers)) if not ack[1] >> o & 1]
                    if missing:
                        self._resend(dst, lowers, missing)
                continue
            # ponytail: segmented replies (Composition Data Status) are dropped; reassemble them
            # when a new switch needs its model list read instead of copied from a record.
            message = network.decode_access(net.transport, device_key, dst, self._src, net.seq,
                                            self._iv)
            parsed = config.parse(message) if message else None
            if parsed and parsed[0] == reply_opcode:
                return parsed[1], missing
        return None, missing
