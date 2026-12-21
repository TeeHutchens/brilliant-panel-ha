"""Uninstalling removes the cloud block at once, not only after the next reboot."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "kiosk" / "install-local.sh"
DROPIN = ROOT / "systemd" / "message_bus-ha-kiosk.conf"


def _cloud_table() -> str:
    """The table name install-local.sh deletes on uninstall."""
    found = re.search(r"^CLOUD_TABLE=(\w+)$", INSTALLER.read_text(encoding="utf-8"), re.M)
    assert found, "CLOUD_TABLE not set in install-local.sh"
    return found.group(1)


def test_uninstall_deletes_the_table_the_dropin_creates() -> None:
    table = _cloud_table()
    assert f"nft add table inet {table} " in DROPIN.read_text(encoding="utf-8")
    src = INSTALLER.read_text(encoding="utf-8")
    uninstall = re.search(r"^uninstall\(\) \{\n(.*?)^\}", src, re.S | re.M)
    assert uninstall, "uninstall() not found"
    assert 'nft delete table inet "$CLOUD_TABLE"' in uninstall.group(1)
