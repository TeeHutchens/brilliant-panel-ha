"""Screensaver photos: the panel's own subfolder first, then the shared photos (ha-kiosk-photos.py).

Plain pytest with a fake media browser (HA's media_source/browse_media answers).
"""

from __future__ import annotations

import asyncio
import importlib.util
import types
from pathlib import Path

import pytest

KIOSK = Path(__file__).resolve().parent.parent / "kiosk"
ROOT = "media-source://media_source/local/Panel photos"


@pytest.fixture
def photos() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("ha_kiosk_photos_t", KIOSK / "ha-kiosk-photos.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _folder(title: str, path: str) -> dict:
    return {
        "title": title,
        "media_content_id": path,
        "can_expand": True,
        "media_class": "directory",
    }


def _image(path: str) -> dict:
    return {
        "title": path.rsplit("/", 1)[-1],
        "media_content_id": path,
        "can_expand": False,
        "media_class": "image",
    }


def _browser(tree: dict[str, list[dict]]):
    """browse(content_id) -> children, or None for a folder HA doesn't have."""

    async def browse(cid: str):
        return tree.get(cid)

    return browse


HOUSE = {
    ROOT: [
        _image(f"{ROOT}/shared.jpg"),
        _folder("Hallway Panel", f"{ROOT}/Hallway Panel"),
        _folder("Kitchen Panel", f"{ROOT}/Kitchen Panel"),
    ],
    f"{ROOT}/Hallway Panel": [
        _image(f"{ROOT}/Hallway Panel/hall.jpg"),
        _folder("Summer", f"{ROOT}/Hallway Panel/Summer"),
    ],
    f"{ROOT}/Hallway Panel/Summer": [_image(f"{ROOT}/Hallway Panel/Summer/beach.png")],
    f"{ROOT}/Kitchen Panel": [],
}


def _find(photos, tree, slug, skip=""):
    return asyncio.run(photos.find_images(_browser(tree), ROOT, slug, skip))


def test_slug_matches_dashboard_url(photos) -> None:
    assert photos.slug("Hallway Panel") == "hallway-panel"
    assert photos.slug("  Sam's  Kitchen! ") == "sam-s-kitchen"


def test_panel_uses_its_own_subfolder_and_its_subfolders(photos) -> None:
    images, source = _find(photos, HOUSE, "hallway-panel")
    assert sorted(images.values()) == [
        f"{ROOT}/Hallway Panel/Summer/beach.png",
        f"{ROOT}/Hallway Panel/hall.jpg",
    ]
    assert source == "Hallway Panel"


def test_empty_subfolder_falls_back_to_shared(photos) -> None:
    images, source = _find(photos, HOUSE, "kitchen-panel")
    assert list(images.values()) == [f"{ROOT}/shared.jpg"]
    assert source == "shared"


def test_no_subfolder_uses_shared_photos_only(photos) -> None:
    # Another panel's folder is never shown on this one.
    images, source = _find(photos, HOUSE, "panel-layout")
    assert list(images.values()) == [f"{ROOT}/shared.jpg"] and source == "shared"


def test_missing_root_is_an_error(photos) -> None:
    with pytest.raises(LookupError):
        _find(photos, {}, "hallway-panel")


def test_capture_clips_and_capture_folder_are_skipped(photos) -> None:
    tree = {
        ROOT: [
            _image(f"{ROOT}/hall-20261220-101010-snapshot-abc123.jpg"),
            _image(f"{ROOT}/ok.jpeg"),
            {"title": "x.txt", "media_content_id": f"{ROOT}/x.txt", "can_expand": False},
        ],
    }
    images, _ = _find(photos, tree, "hallway-panel")
    assert list(images.values()) == [f"{ROOT}/ok.jpeg"]
    tree = {
        ROOT: [_folder("Hallway Panel", f"{ROOT}/Hallway Panel")],
        f"{ROOT}/Hallway Panel": [
            _folder("clips", f"{ROOT}/clips"),
            _image(f"{ROOT}/Hallway Panel/a.jpg"),
        ],
        f"{ROOT}/clips": [_image(f"{ROOT}/clips/c.jpg")],
    }
    images, _ = _find(photos, tree, "hallway-panel", f"{ROOT}/clips")
    assert list(images.values()) == [f"{ROOT}/Hallway Panel/a.jpg"]


def test_sync_now_wakes_the_loop(photos, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    token = tmp_path / "token"
    token.write_text("t\n")
    monkeypatch.setattr(photos, "TOKEN_PATH", str(token))
    sync = photos.PhotoSync({"HA_URL": "http://ha:8123/x", "LAYOUT_DASHBOARD": "hallway-panel"})
    assert sync.panel == "hallway-panel" and sync.token == "t"
    assert not sync.wake.is_set()
    sync.sync_now()
    assert sync.wake.is_set()
