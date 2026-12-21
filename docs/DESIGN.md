# Why it's built this way

The decisions behind this fork, for anyone reading the code or wanting to change it. What changed
from the original project is in [LOCAL-CHANGES.md](LOCAL-CHANGES.md); this page is about *why*.

## The panel is old hardware

Everything follows from the device. A Brilliant Control runs an NXP i.MX6 DualLite: two Cortex-A9
cores, an early-2010s design, with a Vivante GPU. With Brilliant's own screen stopped there is
about 260 MB of memory free ([hardware and services](hardware-and-services.md)). Whatever runs on it has to be
light on CPU and memory, and use the GPU for drawing.

## A native screen, not a web page

The panel's firmware ships **Qt WebEngine 5.15.7**, whose browser engine is **Chromium 87** (from
2020). The obvious design is to point that browser at a Home Assistant dashboard, and the original
project tried it (`KIOSK_MODE=web`, `kiosk/kiosk.qml`). It loaded, but on this CPU it was far too
slow to use as a light switch: Home Assistant's frontend is a large, modern web app, and an old
Chromium on two Cortex-A9 cores can't keep up with it.

So the screen is **Qt Quick (QML)** instead (`native/`). It draws on the GPU, starts quickly, and
taps respond at once. It talks to Home Assistant over the same WebSocket API the HA frontend uses,
so it needs nothing extra installed in Home Assistant.

The cost is that the panel can't show arbitrary Home Assistant cards: it draws its own tiles for
the kinds of entity it knows (lights, switches, covers, locks, fans, sensors and so on), and skips
cards it can't draw, naming them in its log.

## The layout lives in Home Assistant

You design the screens on an ordinary Home Assistant dashboard, one per panel and named after it
(`hallway-panel` for the device *Hallway Panel*). The panel reads
it over the WebSocket, converts it with `native/LovelaceLayout.js`, and redraws within a second
when you press Save (`lovelace_updated` events). It also caches the last layout on the panel, so
it boots with its screens even when Home Assistant is down.

Why not a config file on the panel? Because then every change means SSH. With the dashboard, you
use Home Assistant's own editor, from a phone if you like, and Home Assistant stays the one place
where your home is described.

Special views:

- A view whose path is `music` (or `sonos`) becomes the Music tab.
- A view whose path is `settings` is no tab at all: it is the dashboard's Settings view in Home
  Assistant (`settings-view.js`), for its panel's lights, privacy locks and screensaver. (The older
  `screensaver` view works the same way; its weather card picks the screensaver's weather.)
- **Settings** is built into the panel, always last, so that the panel's own settings (voice,
  camera, motion wake, the screensaver and its photo sync) still work with Home Assistant down.

### Two Settings screens

The panel's Settings tab holds what is changed standing at the wall: switches, − / + and a sync
button, all through the panel's own bridge, so they work without Home Assistant. The dashboard's
Settings view holds what needs typing or a file: light names and icons (HA's own entity settings),
photos (HA's media browser). Neither duplicates the other's editor, and both write the same
settings, so Home Assistant's entities and the panel always agree.

The Settings view finds its panel by name, never by entity id: the dashboard's URL is the slug of
the panel's device name, and its entities are found by what they are (translation keys), so a
renamed entity keeps working. The panel's photo subfolder is found by the same slug (from
`LAYOUT_DASHBOARD`), which is why one name ties the device, the dashboard and the photos together.

### The microphone lock

`ALLOW_MIC=0` is a hard lock: it lives only in `kiosk.env`, which neither the panel nor Home
Assistant can write. brilliant-mqtt's voice satellite isn't ours, so the lock reaches it from both
ends: the bridge stops its unit on the panel and turns its Home Assistant switch back off every
30 seconds, which also makes brilliant-mqtt uninstall it.

## Home Assistant shows the panel's look

The `custom:brilliant-panel-view` view type draws the `panel-layout` dashboard the way the panel
does, so what you add in Home Assistant looks like what appears on the wall. To stay identical it
runs the **panel's own layout rules**: `frontend/lovelace-layout.js` is a copy of
`native/LovelaceLayout.js`, and a test fails if the two ever differ. The tile logic
(`frontend/tile-logic.js`) is ported from the matching QML tiles, and each port has tests.

The cards are plain JavaScript modules with no build step and no npm: Home Assistant loads them
as they are, which keeps the repo readable and leaves nothing to rebuild. For the same reason, the
tests use Node's built-in test runner, and the browser tests drive Chrome over its DevTools
protocol directly (`tests/browser/chrome.mjs`).

## No cloud

A panel doesn't need to reach Brilliant's servers to switch a lamp in the next room. Worse, with
no internet Brilliant's cloud client retries forever and leaks memory on each failed attempt, and
the panel reboots about every two hours. The kiosk drops the panel's outbound traffic on ports 443
and 40443, which stops both (details in [LOCAL-CHANGES.md](LOCAL-CHANGES.md)). Everything the
panel does goes over the LAN to Home Assistant.

## Lights through brilliant-mqtt

The kiosk doesn't talk to Brilliant's switches and dimmers itself. That's
[brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt)'s job: it exposes them to Home
Assistant as ordinary light entities, and the panel controls them like any other Home Assistant
light. That keeps one source of truth for every light, and means improvements to brilliant-mqtt
reach the panel with no change here. The [Compatibility](../README.md#compatibility) section
lists the brilliant-mqtt version this was tested with.

## Settings live in the panel's `kiosk.env`

Each setting (screensaver timing, brightness, motion wake…) is one line in the panel's
`/etc/ha-kiosk/kiosk.env`. The installer writes it, the panel's scripts read it, and the optional
Home Assistant integration changes it over SSH and restarts the display service. One file, one
format, readable with `cat`, and it works without Home Assistant.

## Several panels

Each panel names its dashboard in its own `kiosk.env` (`LAYOUT_DASHBOARD`): one dashboard per
panel, named after it (`hallway-panel`, `kitchen-panel`, …), with its own screens, Settings view
and photo subfolder. Two panels are tested with stand-ins only. The original
project's per-panel settings files for installing several panels ([manual](MANUAL.md)) and its
features between panels, such as intercom, are still in the repo but untested here, because this
fork's test setup is a single panel.

## Staying close to the original

This is a fork of [brilliant-ha-kiosk](https://github.com/MikeI-Code/brilliant-ha-kiosk), and the
aim is to keep pulling in its improvements. So the fork keeps the original's layout and files,
changes them in place rather than moving them, and lists every change in
[LOCAL-CHANGES.md](LOCAL-CHANGES.md). Its history starts from the original's own commits, so the
original's new releases merge in with git. How to do that is in
[CONTRIBUTING.md](../CONTRIBUTING.md#pulling-in-the-original-project).
