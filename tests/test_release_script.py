"""scripts/release.py: what may be released, the release notes, and pinning a built bundle."""

from __future__ import annotations

import datetime
import importlib.util
import json
import shutil
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INTEGRATION = ROOT / "custom_components" / "brilliant_panel_ha"

CHANGELOG = """# Changelog

## v2026.12.2 — unreleased

### Added
- The next thing.

## [v2026.12.1]

- The first release.

## [v2026.12.0b1]

- An old beta.
"""


@pytest.fixture
def release() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("release_t", ROOT / "scripts" / "release.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def files(tmp_path: Path, release: types.ModuleType) -> dict[str, Path]:
    """Copies of the real pinned.py (its table emptied), manifest.json (at version 0.0.0) and
    const.py, and a sample CHANGELOG: the same files whatever has been released already."""
    out = {name: tmp_path / name for name in ("pinned.py", "manifest.json", "const.py")}
    for name, path in out.items():
        shutil.copy(INTEGRATION / name, path)
    text = out["pinned.py"].read_text(encoding="utf-8")
    empty = "PINNED_RELEASES: Mapping[str, PinnedRelease] = {}"
    out["pinned.py"].write_text(release.TABLE_RE.sub(empty, text, count=1), encoding="utf-8")
    manifest = json.loads(out["manifest.json"].read_text(encoding="utf-8"))
    out["manifest.json"].write_text(json.dumps({**manifest, "version": "0.0.0"}, indent=2))
    out["CHANGELOG.md"] = tmp_path / "CHANGELOG.md"
    out["CHANGELOG.md"].write_text(CHANGELOG, encoding="utf-8")
    return out


def _check(release, files, version, repository="TeeHutchens/brilliant-panel-ha"):
    release.check(
        version,
        pinned=files["pinned.py"],
        changelog=files["CHANGELOG.md"],
        const=files["const.py"],
        repository=repository,
    )


def _pin(release, files, version, data: bytes, tmp_path: Path) -> str:
    bundle = tmp_path / f"brilliant-ha-kiosk-v{version}.tar.gz"
    bundle.write_bytes(data)
    return release.pin(version, bundle, pinned=files["pinned.py"], manifest=files["manifest.json"])


@pytest.mark.parametrize("version", ["v2026.12.1", "2026.12.0b2", "2026.12", "latest"])
def test_only_plain_versions_are_releasable(release, files, version) -> None:
    # Panels parse X.Y.Z only (pybrilliantkiosk.parse_version): a "b2" would never be offered.
    with pytest.raises(release.ReleaseError, match=r"not X\.Y\.Z"):
        _check(release, files, version)


def test_a_version_needs_its_changelog_section(release, files) -> None:
    _check(release, files, "2026.12.2")
    with pytest.raises(release.ReleaseError, match=r"no section '## v2026\.12\.3'"):
        _check(release, files, "2026.12.3")


def test_notes_are_the_versions_section_without_heading(release, files) -> None:
    notes = release.changelog_section("2026.12.1", files["CHANGELOG.md"])
    assert notes == "- The first release."
    assert "The next thing" in release.changelog_section("2026.12.2", files["CHANGELOG.md"])


def test_pin_adds_the_bundle_and_sets_the_manifest_version(release, files, tmp_path) -> None:
    sha = _pin(release, files, "2026.12.1", b"bundle one", tmp_path)
    assert release.pins(files["pinned.py"]) == {"v2026.12.1": (sha, 10)}
    assert json.loads(files["manifest.json"].read_text())["version"] == "2026.12.1"
    sha2 = _pin(release, files, "2026.12.2", b"bundle two!", tmp_path)
    assert release.pins(files["pinned.py"]) == {"v2026.12.1": (sha, 10), "v2026.12.2": (sha2, 11)}


def test_the_pinned_file_is_still_the_integrations_table(
    release, files, tmp_path, monkeypatch
) -> None:
    sha = _pin(release, files, "2026.12.1", b"bundle one", tmp_path)
    spec = importlib.util.spec_from_file_location("pinned_t", files["pinned.py"])
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "pinned_t", module)  # dataclasses look their module up
    spec.loader.exec_module(module)
    assert {"v2026.12.1": module.PinnedRelease(sha256=sha, size=10)} == module.PINNED_RELEASES


def test_the_manifest_keeps_its_layout(release, files, tmp_path) -> None:
    before = files["manifest.json"].read_text().splitlines()
    _pin(release, files, "2026.12.1", b"x", tmp_path)
    after = files["manifest.json"].read_text().splitlines()
    changed = [a for a, b in zip(before, after, strict=True) if a != b]
    assert changed == [line for line in before if '"version"' in line]


def test_the_released_heading_gets_its_date_and_brackets(release, files) -> None:
    release.date_heading("2026.12.2", datetime.date(2026, 12, 21), files["CHANGELOG.md"])
    text = files["CHANGELOG.md"].read_text()
    assert "\n## [v2026.12.2] — 2026-12-21\n\n### Added\n" in text
    assert release.changelog_section("2026.12.2", files["CHANGELOG.md"]).endswith("next thing.")
    with pytest.raises(release.ReleaseError, match=r"no section '## v2026\.12\.9'"):
        release.date_heading("2026.12.9", datetime.date(2026, 12, 21), files["CHANGELOG.md"])


def test_a_released_version_is_never_rebuilt_or_overtaken(release, files, tmp_path) -> None:
    _pin(release, files, "2026.12.1", b"bundle one", tmp_path)
    with pytest.raises(release.ReleaseError, match="already pinned"):
        _check(release, files, "2026.12.1")
    files["CHANGELOG.md"].write_text(CHANGELOG + "\n## v2026.11.9\n\n- Older.\n")
    with pytest.raises(release.ReleaseError, match=r"not newer than the pinned v2026\.12\.1"):
        _check(release, files, "2026.11.9")


def test_a_fork_must_point_the_integration_at_itself(release, files) -> None:
    with pytest.raises(release.ReleaseError, match="GITHUB_REPO"):
        _check(release, files, "2026.12.2", repository="someone/their-fork")
    _check(release, files, "2026.12.2", repository=None)  # by hand, outside GitHub Actions


def test_the_command_line(release, files, capsys, monkeypatch) -> None:
    monkeypatch.setattr(release, "CHANGELOG", files["CHANGELOG.md"])
    monkeypatch.setattr(release, "PINNED", files["pinned.py"])
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    assert release.main(["notes", "2026.12.1"]) == 0
    assert capsys.readouterr().out.strip() == "- The first release."
    assert release.main(["check", "2026.12.0b2"]) == 1
    assert "not X.Y.Z" in capsys.readouterr().err
    assert release.main([]) == 2
