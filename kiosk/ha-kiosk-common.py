"""Shared by the kiosk's Python services (installed flat next to them in /etc/ha-kiosk/).

Two small things every reader and publisher needs to agree on:

* ``parse_env``: how kiosk.env / overrides.env are read. The rules of parse_env in ha-kiosk-setup,
  which writes kiosk.env as ``KEY="value"`` (the setup tool also checks key names and a few value
  formats; this does not).
* ``DiscoveryTopics``: the record of the retained Home Assistant MQTT discovery configs this panel
  published (``/var/lib/ha-kiosk/mqtt-discovery-topics``, one topic per line), so ``ha-kiosk-setup``
  can withdraw every one of them on disable, uninstall and purge.

Python 3.10 compatible (the panel's Python). Load it by path, like the other kiosk modules:
``importlib.util.spec_from_file_location("ha_kiosk_common", <dir of this script>/ha-kiosk-common.py)``.
"""
import os
import re
import tempfile
import threading

try:
    import fcntl
except ImportError:                       # not on the panel; only a dev machine without flock
    fcntl = None

# The value rule is the one of BAD_VALUE in ha-kiosk-setup (which also rejects a single quote).
BAD_VALUE = re.compile(r"[\"'`$\\\x00-\x1f\x7f]")
MAX_VALUE_LEN = 1024


def parse_env(text):
    """kiosk.env / overrides.env text -> ({KEY: value}, [keys of rejected lines]).

    A line is ``KEY=value`` (no spaces around the ``=``), one pair of matching quotes around the
    value is removed, and ``#`` is an ordinary character inside a value (it only starts a comment
    at the beginning of a line, as in the shell that sources these files). A value the setup tool
    would reject (quotes, backtick, ``$``, backslash, control characters, over 1024 characters)
    rejects its line; the last good assignment of a key wins. Lines that are not ``KEY=value``
    (including ``export KEY=value``) are skipped. Unlike the tool this does not check key names.
    """
    out, rejected = {}, []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"([A-Z][A-Z0-9_]*)=(.*)", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        if BAD_VALUE.search(val) or len(val) > MAX_VALUE_LEN:
            rejected.append(key)
            continue
        out[key] = val
    return out, rejected


def read_env(path):
    """The settings in one file ({} when it is missing or unreadable)."""
    try:
        with open(path, encoding="utf-8") as f:
            return parse_env(f.read())[0]
    except (OSError, UnicodeDecodeError):
        return {}


KIOSK_ENV = "/etc/ha-kiosk/kiosk.env"
OVERRIDES_ENV = "/var/lib/ha-kiosk/overrides.env"


def read_settings(paths=None):
    """kiosk.env, then overrides.env on top (the last assignment wins)."""
    out = {}
    for path in paths or (KIOSK_ENV, OVERRIDES_ENV):
        out.update(read_env(path))
    return out


# ---------- runtime overrides (Home Assistant switches and the panel's Settings tab) ----------
# overrides.env is sourced by root shell scripts (ha-kiosk-display.sh), so it is written like
# ha-kiosk-setup renders kiosk.env: KEY="value", only with values in which a double-quoted shell
# string is inert (the BAD_VALUE rule above).
OVERRIDE_KEY = re.compile(r"[A-Z][A-Z0-9_]*")
OVERRIDES_HEADER = "# Written by ha-kiosk-bridge (Home Assistant / MQTT). Overrides kiosk.env.\n"
DENY = ("0", "off", "false", "no")

ALLOW_CAMERA = "ALLOW_CAMERA"
ALLOW_MIC = "ALLOW_MIC"
MOTION_WAKE = "MOTION_WAKE"
SCREENSAVER = "SCREENSAVER"
SCREENSAVER_WEATHER = "SCREENSAVER_WEATHER"
IDLE_DIM_SECS = "IDLE_DIM_SECS"
PHOTO_SECS = "PHOTO_SECS"
PHOTO_LEVEL = "PHOTO_LEVEL"
ON, OFF = "1", "0"
CAMERA_ALLOWED, CAMERA_BLOCKED = ON, OFF
MOTION_WAKE_DEFAULT = "day"
DISPLAY_SERVICE = "ha-kiosk-display"
# The on/off and choice settings the Settings tab can change, and their allowed values.
SETTING_VALUES = {ALLOW_CAMERA: (CAMERA_ALLOWED, CAMERA_BLOCKED), MOTION_WAKE: ("day", "always", "off"),
                  SCREENSAVER: (ON, OFF), SCREENSAVER_WEATHER: (ON, OFF)}
# The number settings: (lowest, highest, the panel's default). The defaults are those of
# ha-kiosk-display.sh and native/Screensaver.qml; the ranges are the integration's numbers'.
SETTING_RANGES = {IDLE_DIM_SECS: (60, 3600, 300), PHOTO_SECS: (5, 600, 15), PHOTO_LEVEL: (0, 15, 12)}
# The service that has to restart for a changed setting to take effect (the screensaver's photo
# timing and weather are read by the UI each time the screensaver starts, so the display restart
# is only needed for the others; restarting it for all of them keeps one rule).
SETTING_RESTARTS = {ALLOW_CAMERA: "ha-kiosk-capture", MOTION_WAKE: DISPLAY_SERVICE, SCREENSAVER: DISPLAY_SERVICE,
                    SCREENSAVER_WEATHER: DISPLAY_SERVICE, IDLE_DIM_SECS: DISPLAY_SERVICE,
                    PHOTO_SECS: DISPLAY_SERVICE, PHOTO_LEVEL: DISPLAY_SERVICE}
ERR_UNKNOWN, ERR_INVALID, ERR_LOCKED = "Unknown setting", "Invalid value", "Blocked in kiosk.env"


def safe_override(var, value):
    """True if ``var="value"`` is inert when overrides.env is sourced by sh."""
    return bool(
        isinstance(var, str) and isinstance(value, str)
        and OVERRIDE_KEY.fullmatch(var)
        and not BAD_VALUE.search(value) and len(value) <= MAX_VALUE_LEN
    )


def write_override(var, value, path=OVERRIDES_ENV):
    """Persist one runtime setting in overrides.env; True if the file changed.

    An unsafe key or value is refused (False, nothing written). Unsafe lines already in the file
    (written by hand or by an older version) are dropped on the rewrite. The file is replaced
    atomically, so a reader never sees half of it.
    """
    if not safe_override(var, value):
        return False
    try:
        with open(path, encoding="utf-8") as f:
            cur, rejected = parse_env(f.read())
    except (OSError, UnicodeDecodeError):
        cur, rejected = {}, []
    if cur.get(var) == value and not rejected:
        return False
    cur[var] = value
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(OVERRIDES_HEADER)
        for k, v in sorted(cur.items()):
            f.write(f'{k}="{v}"\n')
    os.replace(path + ".tmp", path)
    return True


def denies(value):
    """True for a lock value (0, off, false, no; any case, surrounding spaces ignored)."""
    return str(value or "").strip().lower() in DENY


def camera_denied(kiosk_env, overrides):
    """Deny wins: the camera is blocked if either kiosk.env or overrides.env blocks it."""
    return denies(kiosk_env.get(ALLOW_CAMERA)) or denies(overrides.get(ALLOW_CAMERA))


def mic_denied(kiosk_env):
    """The microphone lock: ALLOW_MIC=0 in kiosk.env (it is never a runtime override)."""
    return denies(kiosk_env.get(ALLOW_MIC))


def _number(raw, key):
    """A whole number inside the key's range, as a string, or None."""
    low, high, _ = SETTING_RANGES[key]
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        return None
    text = str(raw).strip()
    if not re.fullmatch(r"-?\d{1,6}", text) or not low <= int(text) <= high:
        return None
    return str(int(text))


def settings_view(kiosk_env, overrides):
    """What the Settings tab shows: the effective value of each setting it can change."""
    effective = {**kiosk_env, **overrides}
    motion = effective.get(MOTION_WAKE, MOTION_WAKE_DEFAULT)
    view = {
        ALLOW_CAMERA: {"value": CAMERA_BLOCKED if camera_denied(kiosk_env, overrides) else CAMERA_ALLOWED,
                       "locked": denies(kiosk_env.get(ALLOW_CAMERA))},
        ALLOW_MIC: {"locked": mic_denied(kiosk_env)},
        MOTION_WAKE: {"value": motion if motion in SETTING_VALUES[MOTION_WAKE] else MOTION_WAKE_DEFAULT},
        # ha-kiosk-display.sh shows photos only for exactly 1 (unset is 1).
        SCREENSAVER: {"value": ON if (effective.get(SCREENSAVER) or ON).strip() == ON else OFF},
        SCREENSAVER_WEATHER: {"value": OFF if denies(effective.get(SCREENSAVER_WEATHER)) else ON},
    }
    for key, (_, _, default) in SETTING_RANGES.items():
        view[key] = {"value": _number(effective.get(key, ""), key) or str(default)}
    return view


def change_setting(key, value, path=OVERRIDES_ENV, kiosk_env_path=KIOSK_ENV):
    """Validate and save one Settings-tab change. Does not restart anything itself.

    Returns ``{"ok": True, "changed", "restart": <service or None>, "settings"}`` or
    ``{"ok": False, "error"}``. Only SETTING_VALUES (to their listed values) and SETTING_RANGES
    (to whole numbers in range) can be changed, and the camera cannot be allowed while kiosk.env
    blocks it.
    """
    if key in SETTING_RANGES:
        value = _number(value, key)
        if value is None:
            return {"ok": False, "error": ERR_INVALID}
    elif key not in SETTING_VALUES:
        return {"ok": False, "error": ERR_UNKNOWN}
    elif value not in SETTING_VALUES[key]:
        return {"ok": False, "error": ERR_INVALID}
    kiosk_env = read_env(kiosk_env_path)
    if key == ALLOW_CAMERA and value == CAMERA_ALLOWED and denies(kiosk_env.get(ALLOW_CAMERA)):
        return {"ok": False, "error": ERR_LOCKED}
    changed = write_override(key, value, path)
    return {"ok": True, "changed": changed, "restart": SETTING_RESTARTS[key] if changed else None,
            "settings": settings_view(kiosk_env, read_env(path))}


# ---------- retained discovery configs ----------
DISCOVERY_TOPICS = "/var/lib/ha-kiosk/mqtt-discovery-topics"
_TOPIC = re.compile(r"[^\s#+\x00-\x1f\x7f]+/config")


def valid_topic(topic):
    """A discovery config topic: <prefix>/<component>/<node>/<key>/config, no wildcards or blanks."""
    return bool(_TOPIC.fullmatch(topic)) and topic.count("/") >= 4 and "//" not in topic


def read_topics(path=None):
    """The recorded topics (a set; invalid lines are ignored)."""
    try:
        with open(path or DISCOVERY_TOPICS, encoding="utf-8") as f:
            return {t for t in (ln.strip() for ln in f) if valid_topic(t)}
    except (OSError, UnicodeDecodeError):
        return set()


class DiscoveryTopics:
    """Records the discovery config topics one process publishes into the shared state file.

    Several services (bridge/mqtt, voice, intercom, capture) record into the same file, so every
    change is a read-merge-write under a lock, and the file is replaced atomically. ``add`` is
    cheap after the first time a topic is seen (it only touches the file for a new topic).
    """

    def __init__(self, path=None):
        self.path = path or DISCOVERY_TOPICS
        self.seen = set()
        self._lock = threading.Lock()

    def _update(self, add=(), drop=()):
        d = os.path.dirname(self.path)
        os.makedirs(d, exist_ok=True)
        lock_fd = os.open(self.path + ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if fcntl:
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
            topics = (read_topics(self.path) | set(add)) - set(drop)
            fd, tmp = tempfile.mkstemp(dir=d, prefix=".mqtt-discovery-topics.")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write("".join(t + "\n" for t in sorted(topics)))
                    f.flush()
                    os.fsync(f.fileno())
                os.chmod(tmp, 0o600)
                os.replace(tmp, self.path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        finally:
            os.close(lock_fd)             # also releases the flock

    def add(self, topic):
        """Record ``topic`` (call it before publishing, so a crash cannot lose it). Never raises."""
        if topic in self.seen or not valid_topic(topic):
            return
        with self._lock:
            try:
                self._update(add=[topic])
                self.seen.add(topic)
            except OSError as e:
                print(f"discovery topics: cannot record {topic}: {e}", flush=True)

    def discard(self, topic):
        """Forget ``topic`` (it is withdrawn here, or owned by another integration now)."""
        with self._lock:
            self.seen.discard(topic)
            if topic in read_topics(self.path):
                try:
                    self._update(drop=[topic])
                except OSError as e:
                    print(f"discovery topics: cannot forget {topic}: {e}", flush=True)
