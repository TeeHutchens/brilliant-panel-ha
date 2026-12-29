"""A full /run must not blank the screensaver, and pruning must not fill /run (found 2026-12-28).

Without Brilliant's analytics service nothing collects its error reports, so they piled up in
/run/brilliant/errors until /run was full and the photo list was saved empty. These tests run the
real shell functions with their folders pointed at a temporary one.
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRUNE = ROOT / "kiosk" / "ha-kiosk-prune.sh"
DISPLAY = ROOT / "kiosk" / "ha-kiosk-display.sh"
HOUR = 3600


def _shell_function(name: str) -> str:
    match = re.search(rf"^{name}\(\) \{{.*?^\}}", DISPLAY.read_text(), re.M | re.S)
    assert match, f"{name}() not found"
    return match.group(0)


def _build_photos(tmp_path: Path, photos: Path, before: str = "") -> str:
    """Run build_photos on ``photos`` and return the list the screensaver would read."""
    (tmp_path / "photos.txt").write_text(before)
    script = "\n".join(
        [
            f'STATE_DIR="{tmp_path}"; OWN_PHOTO_DIRS="{photos}"; STOCK_ART=off',
            f'PHOTO_DIRS=; BRILLIANT_PHOTO_DIRS="{tmp_path}/none"',
            *(_shell_function(f) for f in ("list_images", "list_stock", "build_photos")),
            "build_photos",
        ]
    )
    subprocess.run(["/bin/sh", "-c", script], check=True, capture_output=True)  # noqa: S603
    return (tmp_path / "photos.txt").read_text()


def test_photo_list_is_rebuilt(tmp_path: Path) -> None:
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "a.jpg").write_bytes(b"\xff\xd8\xff\xe0 photo")
    assert _build_photos(tmp_path, photos, "/old.jpg\n") == f"{photos}/a.jpg\n"


def test_empty_result_keeps_the_last_good_list(tmp_path: Path) -> None:
    assert _build_photos(tmp_path, tmp_path / "missing", "/old.jpg\n") == "/old.jpg\n"


def test_prune_removes_old_error_reports_only(tmp_path: Path) -> None:
    reports = tmp_path / "errors" / "message_bus"
    reports.mkdir(parents=True)
    old, new, being_written = reports / "old", reports / "new", reports / ".open"
    for f in (old, new, being_written):
        f.write_text("x")
    long_ago = time.time() - 2 * HOUR
    os.utime(old, (long_ago, long_ago))
    os.utime(being_written, (long_ago, long_ago))
    script = (
        PRUNE.read_text()
        .replace("/var/run/brilliant/processes", str(tmp_path / "processes"))
        .replace("/var/run/brilliant/errors", str(tmp_path / "errors"))
    )
    subprocess.run(["/bin/sh", "-c", script], check=True)  # noqa: S603
    assert not old.exists()
    assert new.exists()
    assert being_written.exists()


def test_installer_handles_the_prune_timer() -> None:
    installer = (ROOT / "kiosk" / "install-local.sh").read_text()
    units = re.search(r'^UNITS="(.*)"', installer, re.M)
    assert units and "ha-kiosk-prune.timer" in units.group(1)
    assert "enable --now ha-kiosk-prune.path ha-kiosk-prune.timer" in installer
    # Off again both when the setting is turned off and on uninstall.
    assert len(re.findall(r"disable --now .*ha-kiosk-prune\.timer", installer)) == 2
