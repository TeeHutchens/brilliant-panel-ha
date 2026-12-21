"""Screensaver photos from Home Assistant's media library (loaded by ha-kiosk-bridge).

Upload photos in Home Assistant (Media -> My media, from the app or browser) into the folder
named by HA_PHOTO_FOLDER (e.g. "Panel photos"), and every panel mirrors them into
/var/lib/ha-kiosk/ha-photos every PHOTO_SYNC_MINS minutes, or at once when asked (sync_now).
Photos removed in HA are removed from the panels too.

Each panel first looks for its own subfolder: the one whose name, as a web address, is the panel's
dashboard (LAYOUT_DASHBOARD; "Hallway Panel" -> hallway-panel). That subfolder and its subfolders
are this panel's photos. Without one, or when it holds no photos, the panel shows the shared
photos: those directly in the folder itself (other panels' subfolders are never shown).

Uses HA's websocket API (media_source/browse_media + resolve_media) with the panel's token, and
aiohttp from Brilliant's Python.
"""
import asyncio
import os
import re
import threading

import aiohttp

DEST = "/var/lib/ha-kiosk/ha-photos"
TOKEN_PATH = "/etc/ha-kiosk/token"
LOCAL_MEDIA = "media-source://media_source/local/"
DEFAULT_DASHBOARD = "panel-layout"
SHARED = "shared"
FIRST_SYNC_DELAY_SECS = 20
IMAGE_EXT = (".jpg", ".jpeg", ".png")
# Clips the panels upload themselves (ha-kiosk-capture, CAPTURE_UPLOAD=1) are not screensaver photos:
# <panel>-YYYYmmdd-HHMMSS-<audio|snapshot|video>-<id6>.<ext>
CAPTURE_NAME = re.compile(r"-\d{8}-\d{6}-(audio|snapshot|video)-[0-9a-f]{6}\.(jpe?g|png|mp4|wav)$", re.I)


def _safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "photo"


def slug(name):
    """A name as a web address, the way the panel's dashboard is named: "Hallway Panel" -> hallway-panel."""
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")


def _is_image(child):
    cid = child["media_content_id"]
    return not CAPTURE_NAME.search(cid) and (child.get("media_class") == "image" or cid.lower().endswith(IMAGE_EXT))


async def find_images(browse, root, panel, skip_dir=""):
    """This panel's photos: ({safe file name: content id}, where they came from).

    ``browse(content_id)`` returns a folder's children (None if HA has no such folder). The panel's
    own subfolder (its name's slug == ``panel``) is walked with its subfolders; when it is missing
    or empty, the images directly in ``root`` are used ("shared"). ``skip_dir`` (the capture upload
    folder) is never walked. Raises LookupError when ``root`` itself is missing.
    """
    children = await browse(root)
    if children is None:
        raise LookupError(root)
    own = next((c for c in children if c.get("can_expand") and slug(c.get("title", "")) == panel), None)
    images = {}
    if own:
        todo = [own["media_content_id"]]
        while todo:
            for c in await browse(todo.pop()) or []:
                cid = c["media_content_id"]
                if c.get("can_expand"):
                    if cid.rstrip("/") != skip_dir:
                        todo.append(cid)
                elif _is_image(c):
                    images[_safe(cid.split("/local/", 1)[-1])] = cid
        if images:
            return images, own.get("title", panel)
    for c in children:
        if not c.get("can_expand") and _is_image(c):
            images[_safe(c["media_content_id"].split("/local/", 1)[-1])] = c["media_content_id"]
    return images, SHARED


class PhotoSync:
    def __init__(self, env):
        m = re.match(r"(https?://[^/\s]+)", env.get("HA_URL", ""))
        self.base = m.group(1) if m else ""
        with open(TOKEN_PATH, encoding="utf-8") as f:
            self.token = f.read().strip()
        folder = env.get("HA_PHOTO_FOLDER", "").strip().strip("/")
        self.root = LOCAL_MEDIA + (folder if folder else ".")
        up = env.get("CAPTURE_UPLOAD_DIR", "").strip().strip("/")      # a dedicated capture folder
        self.skip_dir = LOCAL_MEDIA + up if up else ""
        self.panel = env.get("LAYOUT_DASHBOARD", "").strip() or DEFAULT_DASHBOARD
        self.every = max(5, int(env.get("PHOTO_SYNC_MINS", "30"))) * 60
        self.last_note = ""
        self.wake = threading.Event()

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def sync_now(self):
        """Sync at once (the panel's "Sync photos now"), instead of at the next interval."""
        self.wake.set()

    def _loop(self):
        self.wake.wait(FIRST_SYNC_DELAY_SECS)   # let the panel finish booting first
        while True:
            self.wake.clear()
            try:
                note = asyncio.run(self.sync())
            except Exception as e:
                note = f"photos: sync failed: {e}"
            if note != self.last_note:      # log changes only
                print(note, flush=True)
                self.last_note = note
            self.wake.wait(self.every)

    async def sync(self):
        os.makedirs(DEST, exist_ok=True)
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=300)) as http:
            async with http.ws_connect(self.base.replace("http", "ws", 1) + "/api/websocket", max_msg_size=0) as ws:
                await ws.receive_json()
                await ws.send_json({"type": "auth", "access_token": self.token})
                if (await ws.receive_json()).get("type") != "auth_ok":
                    return "photos: HA auth failed"
                seq = 0

                async def call(msg):
                    nonlocal seq
                    seq += 1
                    await ws.send_json({"id": seq, **msg})
                    while True:
                        r = await ws.receive_json()
                        if r.get("id") == seq:
                            return r

                async def browse(cid):
                    r = await call({"type": "media_source/browse_media", "media_content_id": cid})
                    return r["result"].get("children") or [] if r.get("success") else None

                try:
                    images, source = await find_images(browse, self.root, self.panel, self.skip_dir)
                except LookupError:
                    return f"photos: no HA media folder {self.root}"

                have = {f for f in os.listdir(DEST) if not f.endswith(".part")}
                added = 0
                for name, cid in images.items():
                    if name in have:
                        continue
                    r = await call({"type": "media_source/resolve_media", "media_content_id": cid, "expires": 600})
                    if not r.get("success"):
                        continue
                    async with http.get(self.base + r["result"]["url"]) as resp:
                        if resp.status != 200:
                            continue
                        data = await resp.read()
                    with open(os.path.join(DEST, name + ".part"), "wb") as f:
                        f.write(data)
                    os.replace(os.path.join(DEST, name + ".part"), os.path.join(DEST, name))
                    added += 1
                removed = 0
                for name in have - set(images):
                    os.remove(os.path.join(DEST, name))
                    removed += 1
                return f"photos: {len(images)} from HA ({self.root.split('/local/')[-1]}, {source}), +{added} -{removed}"
