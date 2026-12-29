"""Pinned stable releases: the integration's own root of trust for what it installs as root.

Installing a kiosk bundle runs code as root on a panel, so the bundle must be verified against
something that does not move with the GitHub release page. GitHub's ``.sha256`` asset is no such
thing: whoever can replace the bundle can replace that file too. Each stable release is
therefore listed here with the SHA-256 and size of its bundle, shipped inside this integration.

**Where the pins come from.** This repository releases the integration and the kiosk bundle
together, under one tag (``.github/workflows/release.yml``, see ``docs/RELEASING.md``). The
release job builds the bundle, adds its line below with ``scripts/release.py pin``, commits that,
tags the commit and uploads the very bundle it pinned. A bundle does not contain this file, so
pinning it does not change it. It is trust on first use, as before: it does not protect a release
that was tampered with while it was made. What it gives is that a release replaced on GitHub
*afterwards* no longer changes what this integration accepts.

* **Stable channel:** a release is installed only if its tag is in :data:`PINNED_RELEASES` and the
  download matches. A release the table does not know is refused (``release_not_pinned``): it is
  offered by the update entity, but installing it needs a newer version of this integration.
* **Nightly channel:** nightlies cannot be pinned in advance. They are installed only when the
  user opted into the nightly channel, and verified against the release's ``.sha256`` asset. That
  proves the download is intact, NOT who published it, so it is weaker than a pin.

The original project's pins (v1.4.0 to v1.7.3, github.com/MikeI-Code/brilliant-ha-kiosk) are not
carried over: this integration downloads from :data:`~.const.GITHUB_REPO`, which has no such tags.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PinnedRelease:
    """The expected SHA-256 and size (bytes) of a stable release's bundle."""

    sha256: str
    size: int


#: Stable releases by tag, oldest first. Appended by ``scripts/release.py pin``; never edited by
#: hand, and never changed once released (a released bundle is never rebuilt).
PINNED_RELEASES: Mapping[str, PinnedRelease] = {
    "v2026.12.1": PinnedRelease(
        sha256="61e15a65fa3e1919d14df4d731770b7456331fe06942d36a53d6092880030b9a",
        size=862045,
    ),
    "v2026.12.2": PinnedRelease(
        sha256="5da7bc9d859b2094a47f926a60d43cb340d79c7aa130f2c7f333d7818e9eedca",
        size=862053,
    ),
    "v2026.12.3": PinnedRelease(
        sha256="65f33e44114acf98abc18777f7006732f0dae4d4a60765a0a69c888e3ccb9ee8",
        size=862041,
    ),
    "v2026.12.4": PinnedRelease(
        sha256="a711e3cbbd471bca68679d6a8d2ac2f47b48c84ba278b0063f9c279964c235a9",
        size=862683,
    ),
    "v2026.12.5": PinnedRelease(
        sha256="378a98134c9cabe59b8b7c96396ed2677384d6d78920234f14bf08cb5bf58fae",
        size=862684,
    ),
    "v2026.12.6": PinnedRelease(
        sha256="1eee24a0d80926f4de884642ef66c5389aae3e4fe99877cf826c45177091ebe0",
        size=862688,
    ),
    "v2026.12.7": PinnedRelease(
        sha256="732d83d6ebb94d5ccd686abf43b922b59a1c2d9b592cc8d9837db7b3fb5fd21b",
        size=863155,
    ),
}
