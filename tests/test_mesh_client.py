"""Segmented access messages, Segment Acks and the configuration client, against a fake switch.

The fake switch decodes segments by hand from the Mesh Profile 1.0.1 3.5.2.2 layout (SEG|AKF|AID,
then SZMIC|SeqZero|SegO|SegN, 12-byte segments), so the encoder isn't checked against itself.
Published sample keys only (Mesh Profile 8.1).
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kiosk"))

from mesh import client, config, network

H = bytes.fromhex
NET_KEY = H("7dd7364cd842ad18c17c2b820c84c3d6")
APP_KEY = H("63964771734fbd76e3b40519d1d94a48")
DEV_KEY = H("9d6dd0e96eb25dc19a40ed9914f8f03f")
IV = 0x12345678
OURS, SWITCH = 32, 25
SEG_SIZE = 12
SEQ_ZERO_MASK = 0x1FFF


class FakeSwitch:
    """A provisioned switch behind a proxy: answers config messages sent with its device key."""

    def __init__(
        self,
        *,
        dev_key: bytes = DEV_KEY,
        address: int = SWITCH,
        peer: int | None = OURS,
        drop_first_segment_once: bool = False,
        silent: bool = False,
    ) -> None:
        self.dev_key, self.address = dev_key, address
        self.peer = peer  # the client's address; None = take it from the first message
        self.inbox: deque[bytes] = deque()
        self.received: list[bytes] = []
        self.parts: dict[int, bytes] = {}
        self.drop_once = drop_first_segment_once
        self.silent = silent
        self.seq = 1

    def _reply(self, *, ctl: bool, transport: bytes) -> None:
        self.inbox.append(
            network.encode_network_pdu(
                NET_KEY,
                IV,
                ctl=ctl,
                ttl=5,
                seq=self.seq,
                src=self.address,
                dst=self.peer,
                transport=transport,
            )
        )
        self.seq += 1

    def _answer(self, message: bytes | None) -> None:
        if message is None:  # not our device key: a real switch drops it silently
            return
        self.received.append(message)
        if self.silent:
            return
        op, params = config.parse(message)
        status = {
            config.OP_APPKEY_ADD: config.OP_APPKEY_STATUS,
            config.OP_MODEL_APP_BIND: config.OP_MODEL_APP_STATUS,
            config.OP_NODE_RESET: config.OP_NODE_RESET_STATUS,
        }[op]
        body = b"" if op == config.OP_NODE_RESET else bytes([config.STATUS_SUCCESS]) + params[:4]
        reply = config._opcode(status) + body
        self._reply(
            ctl=False,
            transport=network.encode_access(
                reply,
                self.dev_key,
                akf=False,
                src=self.address,
                dst=self.peer,
                seq=self.seq,
                iv_index=IV,
            ),
        )

    def send(self, pdu: bytes) -> None:
        net = network.decode_network_pdu(pdu, NET_KEY, IV)
        assert net is not None
        self.peer = net.src if self.peer is None else self.peer
        assert net.src == self.peer and net.dst == self.address and not net.ctl
        t = net.transport
        if not t[0] & network.SEG_BIT:
            self._answer(
                network.decode_access(t, self.dev_key, self.peer, self.address, net.seq, IV)
            )
            return
        assert not t[0] & network.AKF_BIT
        header = int.from_bytes(t[1:4], "big")
        szmic, seq_zero, seg_o, seg_n = (
            header >> 23,
            header >> 10 & 0x1FFF,
            header >> 5 & 31,
            header & 31,
        )
        assert szmic == 0
        if self.drop_once and seg_o == 0:
            self.drop_once = False
            return
        seq_auth = net.seq - ((net.seq - seq_zero) & SEQ_ZERO_MASK)  # Mesh Profile 3.5.3.1
        self.parts[seg_o] = t[4:]
        block = sum(1 << o for o in self.parts)
        self._reply(
            ctl=True,
            transport=bytes([0]) + (seq_zero << 2).to_bytes(2, "big") + block.to_bytes(4, "big"),
        )
        if len(self.parts) == seg_n + 1:
            upper = b"".join(self.parts[o] for o in range(seg_n + 1))
            nonce = (
                bytes([network.NONCE_DEVICE, 0])
                + seq_auth.to_bytes(3, "big")
                + self.peer.to_bytes(2, "big")
                + self.address.to_bytes(2, "big")
                + IV.to_bytes(4, "big")
            )
            self._answer(AESCCM(self.dev_key, tag_length=4).decrypt(nonce, upper, None))
            self.parts = {}

    def recv(self, timeout: float | None = None) -> bytes:
        if not self.inbox:
            raise TimeoutError
        return self.inbox.popleft()


class Seqs:
    def __init__(self, start: int = 100) -> None:
        self.next = start

    def __call__(self, count: int) -> int:
        first, self.next = self.next, self.next + count
        return first


def make(switch: FakeSwitch) -> client.MeshClient:
    return client.MeshClient(switch, NET_KEY, IV, src=OURS, seqs=Seqs())


def test_segmented_access_layout() -> None:
    payload = config.appkey_add(0, 0, APP_KEY)
    segments = network.encode_segmented_access(
        payload, DEV_KEY, akf=False, src=OURS, dst=SWITCH, seq=0x2005, iv_index=IV
    )
    assert len(segments) == 2  # 20 bytes + 4-byte TransMIC over 12-byte segments
    for o, seg in enumerate(segments):
        assert seg[0] == network.SEG_BIT
        assert int.from_bytes(seg[1:4], "big") == (0x2005 & SEQ_ZERO_MASK) << 10 | o << 5 | 1
    assert [len(s) - 4 for s in segments] == [SEG_SIZE, 24 - SEG_SIZE]


def test_segment_ack_round_trip() -> None:
    ack = network.encode_segment_ack(0x1ABC, 0b101)
    assert network.parse_segment_ack(ack) == (0x1ABC, 0b101)
    assert network.parse_segment_ack(b"\x0a" + ack[1:]) is None


def test_unsegmented_request_gets_status() -> None:
    switch = FakeSwitch()
    reply = make(switch).request(
        SWITCH, DEV_KEY, config.model_app_bind(SWITCH, 0, 0x1000), config.OP_MODEL_APP_STATUS
    )
    assert reply is not None and reply[0] == config.STATUS_SUCCESS
    assert switch.received == [config.model_app_bind(SWITCH, 0, 0x1000)]


def test_segmented_request_resends_missing_segment() -> None:
    switch = FakeSwitch(drop_first_segment_once=True)
    reply = make(switch).request(
        SWITCH, DEV_KEY, config.appkey_add(0, 0, APP_KEY), config.OP_APPKEY_STATUS
    )
    assert reply is not None and reply[0] == config.STATUS_SUCCESS
    assert switch.received == [config.appkey_add(0, 0, APP_KEY)]


def test_silent_switch_gives_none() -> None:
    assert (
        make(FakeSwitch(silent=True)).request(
            SWITCH, DEV_KEY, config.node_reset(), config.OP_NODE_RESET_STATUS
        )
        is None
    )


def test_seq_store_reserves_before_use(tmp_path: Path) -> None:
    path = tmp_path / "mesh-client.json"
    state = client.ClientState.load(path, used={10, 25, 31})
    assert state.address == 32
    first = state.reserve(3)
    again = client.ClientState.load(path, used={10, 25, 31, 40})
    assert again.address == 32  # kept, not re-picked
    assert again.reserve(1) >= first + 3


def test_next_address_skips_used_and_panel() -> None:
    assert client.next_address({10, 12, 13, 14, 17, 23, 25, 26, 30, 31}) == 32
    assert client.next_address({10}, count=3) == 11
    with pytest.raises(client.AddressesExhausted):
        client.next_address({client.UNICAST_MAX})
