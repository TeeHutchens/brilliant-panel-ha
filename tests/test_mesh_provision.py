"""Provisioning, GATT proxy framing and configuration messages.

Sample values are Mesh Protocol 1.1 section 8.17 (8.17.1 CMAC-AES128, 8.17.2 HMAC-SHA256), as
used in Nordic's IOS-nRF-Mesh-Library Example/Tests/CryptoTest.swift. Published sample keys only.
Opcodes and layouts follow BlueZ mesh/cfgmod.h, mesh/provision.h and mesh/cfgmod-server.c.
"""

from __future__ import annotations

import hashlib
import hmac
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kiosk"))

from mesh import config, network, provision

H = bytes.fromhex
PROVISIONER_PUB = H(
    "2c31a47b5779809ef44cb5eaaf5c3e43d5f8faad4a8794cb987e9b03745c78dd"
    "919512183898dfbecd52e2408e43871fd021109117bd3ed4eaf8437743715d4f"
)
DEVICE_PUB = H(
    "f465e43ff23d3f1b9dc7dfc04da8758184dbc966204796eccf0d6cf5e16500cc"
    "0201d048bcbbd899eeefc424164e33c201c2b010ca6b4d43a8a155cad8ecb279"
)
DEVICE_PRIV = H("529aa0670d72cd6497502ed473502b037e8803b5c60829a5a3caa219505530ba")
SECRET = H("ab85843a2f6d883f62e5684b38e307335fe6e1945ecd19604105c6f23221eb69")
NET_KEY = H("efb2255e6422d330088e09bb015ed707")
CAPS_ONE_ELEMENT = H("0100010000000000000000")


def device_private_key() -> ec.EllipticCurvePrivateKey:
    return ec.derive_private_key(int.from_bytes(DEVICE_PRIV, "big"), ec.SECP256R1())


def test_shared_secret() -> None:  # 8.17.1
    assert provision.public_key_bytes(device_private_key()) == DEVICE_PUB
    assert provision.shared_secret(device_private_key(), PROVISIONER_PUB) == SECRET


def test_confirmations_cmac() -> None:  # 8.17.1
    inputs = H("00") + CAPS_ONE_ELEMENT + H("0000000000") + PROVISIONER_PUB + DEVICE_PUB
    salt = provision.confirmation_salt(inputs)
    assert provision.confirmation(salt, SECRET, H("8b19ac31d58b124c946209b5db1021b9")) == H(
        "b38a114dfdca1fe153bd2c1e0dc46ac2"
    )
    assert provision.confirmation(salt, SECRET, H("55a2a2bca04cd32ff6f346bd0a0c1a3a")) == H(
        "eeba521c196b52cc2e37aa40329f554e"
    )


def test_session_and_device_keys() -> None:  # 8.17.2
    inputs = H("00") + H("0100030001000000000000") + H("0100010000") + PROVISIONER_PUB + DEVICE_PUB
    salt_hmac = hmac.new(bytes(32), inputs, hashlib.sha256).digest()  # s2: this sample's algorithm
    keys = provision.session_keys(
        salt_hmac,
        SECRET,
        H("36f968b94a13000e64b223576390db6bcc6d62f02617c369ee3f5b3e89df7e1f"),
        H("5b9b1fc6a64b2de8bece53187ee989c6566db1fc7dc8580a73dafdd6211d56a5"),
    )
    assert keys.session_key == H("df4a494da3d45405e402f1d6a6cea338")
    assert keys.session_nonce == H("11b987db2ae41fbb9e96b80446")
    assert keys.device_key == H("2770852a737cf05d8813768f22af3a2d")
    assert H("2770852a737cf05d8813768f22af3a2d").hex() not in repr(keys)


def test_encrypt_provisioning_data() -> None:  # 8.17.2
    keys = provision.SessionKeys(
        session_key=H("df4a494da3d45405e402f1d6a6cea338"),
        session_nonce=H("11b987db2ae41fbb9e96b80446"),
        device_key=b"",
    )
    assert provision.encrypt_data(
        keys, NET_KEY, key_index=0x0567, iv_index=0x01020304, address=0x0B0C
    ) == H("f9df98cbb736be1f600659ac4c37821a82db31e410a03de7693a2a0428fbdaf321")


class FakeDevice:
    """The device side of no-OOB provisioning, built from the module's own primitives."""

    def __init__(
        self,
        caps: bytes = CAPS_ONE_ELEMENT,
        *,
        bad_confirmation: bool = False,
        public_key: bytes | None = None,
    ) -> None:
        self.caps, self.bad_confirmation, self.public_key = caps, bad_confirmation, public_key
        self.sent: list[int] = []
        self.inbox: list[bytes] = []
        self.data: bytes | None = None
        self.device_key: bytes | None = None
        self._inputs = b""
        self._rand = H("55a2a2bca04cd32ff6f346bd0a0c1a3a")

    def send(self, pdu: bytes) -> None:
        """Provisioner → device."""
        kind, body = pdu[0], pdu[1:]
        self.sent.append(kind)
        if kind == provision.PDU_INVITE:
            self._inputs = body
            self.inbox.append(bytes([provision.PDU_CAPABILITIES]) + self.caps)
            self._inputs += self.caps
        elif kind == provision.PDU_START:
            self._inputs += body
        elif kind == provision.PDU_PUBLIC_KEY:
            own = self.public_key or DEVICE_PUB
            self._inputs += body + own
            self._secret = provision.shared_secret(device_private_key(), body)
            self.inbox.append(bytes([provision.PDU_PUBLIC_KEY]) + own)
        elif kind == provision.PDU_CONFIRMATION:
            self._salt = provision.confirmation_salt(self._inputs)
            conf = provision.confirmation(self._salt, self._secret, self._rand)
            if self.bad_confirmation:
                conf = bytes(16)
            self.inbox.append(bytes([provision.PDU_CONFIRMATION]) + conf)
        elif kind == provision.PDU_RANDOM:
            self._rand_p = body
            self.inbox.append(bytes([provision.PDU_RANDOM]) + self._rand)
        elif kind == provision.PDU_DATA:
            keys = provision.session_keys(self._salt, self._secret, self._rand_p, self._rand)
            self.data = AESCCM(keys.session_key, tag_length=8).decrypt(
                keys.session_nonce, body, None
            )
            self.device_key = keys.device_key
            self.inbox.append(bytes([provision.PDU_COMPLETE]))

    def recv(self) -> bytes:
        """Device → provisioner."""
        return self.inbox.pop(0)


def run(dev: FakeDevice) -> Callable[[], provision.Provisioned]:
    return lambda: provision.provision(dev.send, dev.recv, NET_KEY, iv_index=7, address=32)


def test_provision_against_device() -> None:
    dev = FakeDevice(caps=H("0300010000000000000000"))
    result = run(dev)()
    assert dev.sent == [
        provision.PDU_INVITE,
        provision.PDU_START,
        provision.PDU_PUBLIC_KEY,
        provision.PDU_CONFIRMATION,
        provision.PDU_RANDOM,
        provision.PDU_DATA,
    ]
    assert result.device_key == dev.device_key and result.elements == 3
    assert dev.data == NET_KEY + H("0000") + H("00") + H("00000007") + H("0020")
    assert result.device_key.hex() not in repr(result)


def test_wrong_device_confirmation_sends_no_data() -> None:
    dev = FakeDevice(bad_confirmation=True)
    with pytest.raises(provision.ProvisioningFailed, match="confirmation"):
        run(dev)()
    assert provision.PDU_DATA not in dev.sent and dev.sent[-1] == provision.PDU_FAILED


def test_device_echoing_our_public_key_is_refused() -> None:
    dev = FakeDevice()
    dev.public_key = b""  # replaced below once our key is known
    original = dev.send

    def echo(pdu: bytes) -> None:
        if pdu[0] == provision.PDU_PUBLIC_KEY:
            dev.public_key = pdu[1:]
        original(pdu)

    with pytest.raises(provision.ProvisioningFailed):
        provision.provision(echo, dev.recv, NET_KEY, iv_index=0, address=32)
    assert provision.PDU_CONFIRMATION not in dev.sent


def test_device_without_cmac_algorithm_is_refused() -> None:
    dev = FakeDevice(caps=H("0100020000000000000000"))
    with pytest.raises(provision.ProvisioningFailed, match="algorithm"):
        run(dev)()
    assert dev.sent == [provision.PDU_INVITE]


def test_failed_pdu_from_device() -> None:
    dev = FakeDevice()
    dev.recv = lambda: bytes([provision.PDU_FAILED, 0x04])  # type: ignore[method-assign]
    with pytest.raises(provision.ProvisioningFailed, match="0x04"):
        run(dev)()


def test_proxy_short_message_is_one_complete_pdu() -> None:
    assert network.proxy_segments(network.PROXY_PROVISIONING, b"\x00\x05", 20) == [b"\x03\x00\x05"]


def test_proxy_segments_and_reassembly() -> None:
    pdu = bytes(range(65))
    parts = network.proxy_segments(network.PROXY_PROVISIONING, pdu, 20)
    assert [p[0] for p in parts] == [0x43, 0x83, 0x83, 0xC3] and max(map(len, parts)) <= 20
    rx = network.ProxyReassembler()
    out = [rx.feed(p) for p in parts]
    assert out[:-1] == [None] * 3 and out[-1] == (network.PROXY_PROVISIONING, pdu)


def test_proxy_continuation_without_first_is_dropped() -> None:
    rx = network.ProxyReassembler()
    assert rx.feed(b"\xc3abc") is None
    assert rx.feed(b"\x00net") == (network.PROXY_NETWORK, b"net")


def test_config_appkey_add_encoding() -> None:
    key = bytes(range(16))
    assert config.appkey_add(0x456, 0x123, key) == b"\x00\x56\x34\x12" + key


def test_model_app_bind_encoding() -> None:
    assert config.model_app_bind(0x0020, 0x0001, 0x1000) == H("803d200001000010")
    assert config.model_app_bind(0x0020, 0x0001, 0x02E50001) == H("803d20000100e5020100")


def test_node_reset_and_composition_get() -> None:
    assert config.node_reset() == H("8049")
    assert config.composition_get(0) == H("800800")


def test_parse_messages() -> None:
    assert config.parse(H("800300563412")) == (config.OP_APPKEY_STATUS, H("00563412"))
    assert config.parse(H("803e02200001000010")) == (
        config.OP_MODEL_APP_STATUS,
        H("02200001000010"),
    )
    assert config.parse(H("804a")) == (config.OP_NODE_RESET_STATUS, b"")
    assert config.parse(H("0200aa")) == (config.OP_COMPOSITION_STATUS, H("00aa"))
    assert config.parse(H("c00102")) is None  # vendor opcodes are not configuration messages
    assert config.parse(b"") is None
