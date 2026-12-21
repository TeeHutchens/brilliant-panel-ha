#!/usr/bin/env python3
"""Release helpers for .github/workflows/release.yml (and for checking a release by hand).

One tag releases both halves: the Home Assistant integration (HACS installs the tagged code) and
the kiosk bundle (the integration installs it on panels, verified against a pin). See
docs/RELEASING.md.

    scripts/release.py check VERSION          is VERSION releasable? (format, CHANGELOG, newer)
    scripts/release.py notes VERSION          print VERSION's CHANGELOG section (release notes)
    scripts/release.py pin VERSION BUNDLE     pin BUNDLE's SHA-256 and size, set the manifest
                                              version, date VERSION's CHANGELOG heading

VERSION is written without the "v": 2026.12.1. Panels only understand plain X.Y.Z versions, so
there is no "b1" or "rc1": a beta is said in the release notes, not in the version.
"""

from __future__ import annotations

import ast
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTEGRATION = ROOT / "custom_components" / "brilliant_panel_ha"
PINNED = INTEGRATION / "pinned.py"
MANIFEST = INTEGRATION / "manifest.json"
CONST = INTEGRATION / "const.py"
CHANGELOG = ROOT / "CHANGELOG.md"

VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
TABLE_RE = re.compile(
    r"^PINNED_RELEASES: Mapping\[str, PinnedRelease\] = \{.*?^\}$|"
    r"^PINNED_RELEASES: Mapping\[str, PinnedRelease\] = \{\}$",
    re.M | re.S,
)
HEADING_RE = re.compile(r"^## \[?v(?P<version>[^\]\s]+)\]?")
REPO_RE = re.compile(r'^GITHUB_REPO: Final = "(?P<repo>[^"]+)"', re.M)


class ReleaseError(Exception):
    """A release that must not go ahead, with the reason a maintainer can act on."""


def parse(version: str) -> tuple[int, int, int]:
    """``"2026.12.1"`` as a comparable tuple; ReleaseError for anything else (no "v", no "b1")."""
    m = VERSION_RE.match(version)
    if not m:
        raise ReleaseError(f"version {version!r} is not X.Y.Z (e.g. 2026.12.1, no 'v', no 'b1')")
    return int(m[1]), int(m[2]), int(m[3])


def pins(pinned: Path = PINNED) -> dict[str, tuple[str, int]]:
    """The pinned releases in ``pinned.py``: {tag: (sha256, size)}, in file order."""
    table = TABLE_RE.search(pinned.read_text(encoding="utf-8"))
    if table is None:
        raise ReleaseError(f"no PINNED_RELEASES table in {pinned}")
    value = ast.parse(table[0]).body[0].value  # type: ignore[attr-defined]
    out = {}
    for key, call in zip(value.keys, value.values, strict=True):
        kw = {k.arg: k.value.value for k in call.keywords}
        out[key.value] = (kw["sha256"], kw["size"])
    return out


def changelog_section(version: str, changelog: Path = CHANGELOG) -> str:
    """VERSION's section of the CHANGELOG (heading ``## vVERSION`` or ``## [vVERSION]``), without
    its heading; ReleaseError if there is none or it is empty."""
    lines, body, found = changelog.read_text(encoding="utf-8").splitlines(), [], False
    for line in lines:
        m = HEADING_RE.match(line)
        if m:
            if found:
                break
            found = m["version"] == version
        elif found:
            body.append(line)
    text = "\n".join(body).strip()
    if not text:
        raise ReleaseError(f"CHANGELOG.md has no section '## v{version}' with notes in it")
    return text


def check(
    version: str,
    *,
    pinned: Path = PINNED,
    changelog: Path = CHANGELOG,
    const: Path = CONST,
    repository: str | None = None,
) -> None:
    """Raise ReleaseError unless VERSION can be released from ``repository`` (owner/name)."""
    new = parse(version)
    tag = f"v{version}"
    existing = pins(pinned)
    if tag in existing:
        raise ReleaseError(f"{tag} is already pinned: a released bundle is never rebuilt")
    newer_than = [t for t in existing if VERSION_RE.match(t[1:]) and parse(t[1:]) >= new]
    if newer_than:
        raise ReleaseError(f"{tag} is not newer than the pinned {newer_than[-1]}")
    changelog_section(version, changelog)
    m = REPO_RE.search(const.read_text(encoding="utf-8"))
    if repository and (m is None or m["repo"] != repository):
        raise ReleaseError(
            f"const.py GITHUB_REPO is {m and m['repo']!r}, but this is {repository}:"
            " panels would download another repository's releases"
        )


def pin(version: str, bundle: Path, *, pinned: Path = PINNED, manifest: Path = MANIFEST) -> str:
    """Add BUNDLE's pin for vVERSION to ``pinned.py`` and set the manifest version; the SHA-256."""
    parse(version)
    data = bundle.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    table = pins(pinned)
    table[f"v{version}"] = (sha256, len(data))
    rows = "".join(
        f'    "{tag}": PinnedRelease(\n        sha256="{sha}",\n        size={size},\n    ),\n'
        for tag, (sha, size) in table.items()
    )
    text = pinned.read_text(encoding="utf-8")
    pinned.write_text(
        TABLE_RE.sub(
            lambda _: "PINNED_RELEASES: Mapping[str, PinnedRelease] = {\n" + rows + "}",
            text,
            count=1,
        ),
        encoding="utf-8",
    )
    text = manifest.read_text(encoding="utf-8")  # one line changes; the file keeps its layout
    manifest.write_text(
        re.sub(r'("version": )"[^"]*"', rf'\g<1>"{version}"', text, count=1), encoding="utf-8"
    )
    if json.loads(manifest.read_text(encoding="utf-8")).get("version") != version:
        raise ReleaseError(f"could not set the version in {manifest}")
    return sha256


def date_heading(version: str, today: datetime.date, changelog: Path = CHANGELOG) -> None:
    """Mark VERSION released in the CHANGELOG: ``## vVERSION — unreleased`` (or any heading of
    VERSION) becomes ``## [vVERSION] — YYYY-MM-DD``, the form of every released section."""
    lines = changelog.read_text(encoding="utf-8").splitlines(keepends=True)
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if m and m["version"] == version:
            lines[i] = f"## [v{version}] — {today.isoformat()}\n"
            changelog.write_text("".join(lines), encoding="utf-8")
            return
    raise ReleaseError(f"CHANGELOG.md has no section '## v{version}'")


def main(argv: list[str]) -> int:
    """Command line: see the module docstring."""
    try:
        match argv:
            case ["check", version]:
                check(
                    version,
                    pinned=PINNED,
                    changelog=CHANGELOG,
                    const=CONST,
                    repository=os.environ.get("GITHUB_REPOSITORY"),
                )
                print(f"v{version} can be released")
            case ["notes", version]:
                print(changelog_section(version, CHANGELOG))
            case ["pin", version, bundle]:
                sha256 = pin(version, Path(bundle), pinned=PINNED, manifest=MANIFEST)
                date_heading(version, datetime.datetime.now(datetime.UTC).date(), CHANGELOG)
                print(f"pinned v{version}: {sha256}")
            case _:
                print(__doc__, file=sys.stderr)
                return 2
    except ReleaseError as e:
        print(f"release: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
