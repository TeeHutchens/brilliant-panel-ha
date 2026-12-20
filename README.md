# brilliant-panel-ha (beta)

**Turn a Brilliant Control into a local Home Assistant light panel. No cloud, no account, and it
keeps working when the internet is down.**

[![Latest beta](https://img.shields.io/github/v/release/TeeHutchens/brilliant-panel-ha?include_prereleases&label=beta&color=orange&style=flat-square)](https://github.com/TeeHutchens/brilliant-panel-ha/releases)
[![Changelog](https://img.shields.io/badge/changelog-read-blue?style=flat-square)](CHANGELOG.md)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-support-FF5E5B?style=flat-square&logo=ko-fi&logoColor=white)](https://ko-fi.com/teenottea)

<p align="center">
  <img src="docs/images/panel-home.jpg" width="24%" alt="Living Room tab: clock and weather header, All lights off, light tiles filled to their level">
  <img src="docs/images/panel-kitchen.jpg" width="24%" alt="Kitchen tab with four light tiles">
  <img src="docs/images/panel-settings.jpg" width="24%" alt="Settings tab on the panel: Voice assistant, Camera, Motion wake">
  <img src="docs/images/panel-screensaver.jpg" width="24%" alt="Screensaver: a photo with the clock and weather">
</p>
<p align="center"><sub>A two-gang Brilliant Control running this fork: Living Room, Kitchen, the built-in Settings tab, and the screensaver.</sub></p>

This fork replaces the panel's stock software with a fast, native screen that talks **straight to
Home Assistant on your network**. The panel stops reporting to Brilliant's cloud, which it doesn't
need in order to switch your lights. As long as the power is on and Home Assistant is reachable on
your LAN, the panel works, internet or not.

It's built for one job: **one panel as the hub for your lights.** The setup it's tested on is a
single two-gang panel controlling 9 Brilliant lights through Home Assistant.

> **Beta.** Install it from the command line (below): the Home Assistant Marketplace install
> still gets the original project, not this fork.

## Support

This fork is a hobby project. If it saves you a panel, you can buy me a coffee on
[Ko-fi](https://ko-fi.com/teenottea). The projects it's built on deserve it more:

- Mike Ippolito, brilliant-ha-kiosk: [Buy Me a Coffee](https://www.buymeacoffee.com/mikeimb)
- Bryan Li, brilliant-mqtt: [Ko-fi](https://ko-fi.com/bryanli) or
  [GitHub Sponsors](https://github.com/sponsors/btli)

---

## What this is, and why I made it

**What:** a version of Mike Ippolito's brilliant-ha-kiosk with Brilliant's own side taken out.
The panel's screen, its settings and its light controls all come from Home Assistant, and nothing
goes to Brilliant's cloud.

**Why:** I like Home Assistant better than Brilliant's app, and I wanted my panel to be one thing:
a fast wall switch for my lights that answers to Home Assistant and nothing else. A panel doesn't
need to report to a cloud service to turn on a lamp in the next room, and it shouldn't stop working
when the internet does. I made this for my own house, a single panel and 9 lights, and I'm sharing
it in case it suits yours.

**Most of the work isn't mine.** Two projects did the hard parts, and you should look at them first:

- **[brilliant-ha-kiosk](https://github.com/MikeI-Code/brilliant-ha-kiosk)** by Mike Ippolito
  ([@MikeI-Code](https://github.com/MikeI-Code)) worked out how to put a Home Assistant screen on
  a Brilliant panel at all: the installer, the native screen, the Home Assistant integration. It
  also does far more than this fork (voice, intercom, cameras, many panels, installing from Home
  Assistant). If you want those, use it instead.
- **[brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt)** by Bryan Li
  ([@btli](https://github.com/btli)) is what lets Home Assistant control Brilliant's switches and
  dimmers locally. This fork depends on it: without it there are no lights to control.

If either one is useful to you, please support them (links under [Support](#support)).

**This is what I run at home**, so when something breaks I'll be fixing it as it comes up. If you
have ideas or want to contribute, be my guest. My one rule: **test it on a real panel yourself**,
and say which device you tested on (model, gangs, firmware, Home Assistant and brilliant-mqtt
versions), so we all know what works on which hardware and what doesn't. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## What it does

| | |
|---|---|
| **Local only** | The panel talks to Home Assistant over your LAN. Its outbound traffic to Brilliant's cloud (ports 443 and 40443) is blocked. |
| **No more reboots every 2 hours** | With no cloud to reach, Brilliant's cloud client retries every ~12 s and leaks memory each time, so the panel runs out of memory and reboots about every 2 hours. The cloud block stops it: in testing the panel ran 19+ hours without a reboot. |
| **Native and fast** | A Qt Quick interface on the panel's GPU, not a web page. Taps respond instantly. |
| **Light tiles you drag** | Each light is a tile filled to its level. Tap to switch it, drag sideways to dim from where it is. |
| **Laid out in Home Assistant** | Each view of one HA dashboard is a tab on the panel. Edit it in HA's dashboard editor and the panel redraws within a second of **Save**. |
| **Settings on the panel** | A Settings tab, always last, changes Motion wake and the Camera lock at the panel itself, even with Home Assistant down. |
| **Wired light and slider strips** | The panel's own load and its slider strips work directly over Brilliant's message bus, without Home Assistant. |
| **A screen that behaves** | Wakes when you walk up, a photo screensaver with the clock and weather, night mode, and brightness that can follow a light sensor in Home Assistant (`LIGHT_SENSOR`). |
| **Lean** | Optional `BRILLIANT_PRUNE=1` switches off 19 Brilliant services a lights hub doesn't use (29 → 10), freeing about 300 MB of memory. |
| **The same look in Home Assistant** | The layout dashboard draws its cards the way the panel does, so what you add in HA looks like the panel at once. Panel-style cards and a theme for your other dashboards too. |

<p align="center">
  <img src="docs/images/panel-home.jpg" width="40%" alt="The panel's Living Room tab">
  <img src="docs/images/ha-panel-layout.jpg" width="48%" alt="The same Living Room in Home Assistant's Panel Layout dashboard, drawn the way the panel draws it">
</p>
<p align="center"><sub>Left: the panel. Right: the dashboard in Home Assistant that it is laid out from, with the panel view.</sub></p>

## How it fits together

```mermaid
flowchart LR
  subgraph Panel["Brilliant panel"]
    UI["Panel screen<br/>(this project)"]
    CORE["Brilliant core services<br/>message bus · wired load · mesh"]
    BM["brilliant-mqtt agent"]
    UI --- CORE --- BM
  end
  HA["Home Assistant<br/>(on your LAN)"]
  SW["Brilliant light switches<br/>(Bluetooth mesh)"]
  CLOUD["Brilliant cloud"]
  UI <-- "websocket: states, services, layout" --> HA
  BM <-- "MQTT" --> HA
  CORE <-- "mesh" --> SW
  CORE -. "blocked" .-> CLOUD
```

- **The screen** (`native/`, `kiosk/`) replaces Brilliant's touchscreen app and connects to Home
  Assistant's websocket API with a long-lived token.
- **Brilliant's core services** keep running underneath: the message bus, the wired load, the
  faceplate and the Bluetooth mesh that reaches your other Brilliant switches.
- **[brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt)**, a separate community
  project, brings those mesh switches into Home Assistant as lights. You need it for every light
  that isn't the panel's own.

**If the internet goes down:** nothing changes on the panel. Only Home Assistant integrations that
need the internet stop, such as the weather forecast.
**If Home Assistant goes down:** the panel's own light, its slider strips and the Settings tab still
work; tiles for other lights wait for Home Assistant to come back.

## Install

**You need:** a Brilliant Control on your Wi-Fi; Home Assistant on the same network with
[brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt) set up for your switches; and a
computer with `bash`, `ssh` and GNU `tar` (macOS: `brew install gnu-tar`).

1. **Turn on SSH on the panel.** In the panel's *Advanced Settings*, enable **Root SSH Login**
   (a Brilliant setting, not a hack; see the [manual](docs/MANUAL.md#21-turn-on-ssh-on-the-panel)).
   Note the panel's IP address and the root password it shows.
2. **Get the code and make your private config:**
   ```bash
   git clone https://github.com/TeeHutchens/brilliant-panel-ha.git
   cd brilliant-panel-ha
   git checkout v2026.12.0b1
   mkdir -p .private
   cp config/kiosk.env.example .private/kiosk.env    # settings
   cp config/panel.env.example .private/panel1.env   # panel IP + root password
   ```
   In `.private/kiosk.env`, set `HA_URL` to your Home Assistant's LAN address. For a lights hub,
   also set `BRILLIANT_PRUNE=1`. Voice, intercom and capture are off by default; leave them off.
3. **Make a Home Assistant token:** your profile → *Security* → *Long-lived access tokens*. Save it
   as `.private/token`.
4. **Install:** `scripts/install.sh panel1`. The panel restarts into the new screen in about
   30 seconds. If it doesn't come up and connect within a minute, it goes back to the previous
   version on its own.
5. **Lay out the screens:** in Home Assistant, *Settings → Dashboards → Add dashboard → New
   dashboard from scratch*, URL **`panel-layout`**. Each view becomes a tab; add your lights
   ([Changing the screens](#changing-the-screens)). To see each view in HA the way the panel draws
   it, set its type to `custom:brilliant-panel-view` ([below](#the-panel-look-in-home-assistant)).
   The panel draws tile, button, entities, glance, grid, stack, conditional, heading, weather and
   thermostat cards, and the panel-style cards. It skips cards it can't draw (markdown, area, map)
   and names them in its log (`scripts/logs.sh panel1`).
6. **Optional: the integration,** for the panel-style cards in Home Assistant and the
   [screensaver settings](#screensaver-from-home-assistant). Copy `custom_components/brilliant_kiosk`
   into Home Assistant's `/config/custom_components/`, restart Home Assistant, then *Settings →
   Devices & services → Add integration → **Brilliant Kiosk***, with the panel's IP address, `root`
   and its root password. The kiosk is already installed, so it just connects. Don't add it from
   the Home Assistant Marketplace: that installs the original project.

Everything in `.private/` stays on your computer and is never committed.

## Updating

- **The layout:** edit the `panel-layout` dashboard in Home Assistant. The panel picks up the
  change within a second of **Save**; nothing to install.
- **The software:** `git pull`, check out the newest tag, and run `scripts/install.sh panel1`
  again. Your settings in `.private/` are kept.
- **Coming next:** an **Update** row on the panel's Settings tab (see [Goals](#goals)).

To go back to Brilliant's stock screen: `scripts/uninstall.sh panel1`.

## Changing the screens

Everything happens on the `panel-layout` dashboard in Home Assistant: open it, click the pencil,
and the panel redraws within a second of each **Save**.

| To | In Home Assistant |
|---|---|
| **Add a device** | **Add card** → *By entity* → pick it → the **Tile** suggestion → **Save**. It must be in HA already (brilliant-mqtt, or any other integration). |
| **Edit one** | Tap its card. Name, icon and width (*Layout* → columns: 12 full, 6 half, 4 third, 3 quarter) are what the panel uses. |
| **Remove one** | The card's **⋮** menu → **Delete**. The same menu duplicates, copies and cuts. |
| **Reorder** | Cut a card and paste it where it goes, or use the raw configuration editor. |
| **Add a tab** | The **+** after the views: a title, and an icon (the panel's bottom bar shows it). Then the view's **⋮** → *Edit in YAML* and set `type: custom:brilliant-panel-view` so HA draws it the panel's way; Home Assistant's own view types are all its editor offers. The panel draws a tab either way. |
| **Remove a tab** | Delete its view. |

The bottom bar is the dashboard's views, in order, then **Settings**, which is built into the
panel: always last, and working with Home Assistant down. Tabs share the bar's width. A view whose
path is `music` becomes the panel's music tab, and one whose path is `screensaver` is no tab at all
([Screensaver from Home Assistant](#screensaver-from-home-assistant)).

**What each device becomes on the panel** (and in HA's panel view): a light is a fill tile (tap to
switch, drag to dim); a switch a toggle; a scene, script or button a button; a cover or valve has
open, stop and close, and a position bar; a lock locks in one tap and unlocks in two; a fan or
humidifier toggles and has a speed bar; a sensor or binary sensor shows its reading; a number has a
bar or − / +; a select its options; a thermostat its reading and − / +. Cameras and media players
are drawn by the panel, and stay Home Assistant's own cards in HA.

## Screensaver from Home Assistant

With this repo's integration ([Install](#install), step 6), the panel's device page in
Home Assistant (*Settings → Devices*, the panel, *Configuration*) has these settings. The easiest
place to change them is a **Screensaver** view on the `panel-layout` dashboard (below):

| Setting | What it does | Panel default |
|---|---|---|
| **Screensaver** | Photos when idle; off, the screen only dims | On |
| **Screensaver after** | Minutes without a touch before it starts | 5 |
| **Seconds per photo** | How long each photo shows | 15 |
| **Screensaver brightness** | Backlight level while it shows (0–15) | 12 |
| **Screensaver weather** | The clock's weather and rain note over the photos | On |
| **Sync photos** | Fetch the photos in Home Assistant's media library (*Panel photos* folder) | |

A change is written to the panel's `kiosk.env` and applies the next time the screensaver starts.

**The Screensaver view.** Add a view to `panel-layout` whose **URL** (path) is `screensaver`, with
the view type `custom:brilliant-panel-view` like the others, and put a tile card on it for each
setting above. The panel never shows that view as a tab: it's the screensaver's settings page in
Home Assistant, drawn with the panel's tiles. A weather card on it sets the screensaver's weather
(otherwise it shows the Home tab's). Add photos in *Media → Panel photos*, then tap **Sync photos**.

## Goals

Where this fork is going next, in order:

1. **Local voice through the panel.** Say a wake word to the panel, and Home Assistant handles the
   rest on your network: no cloud, no Alexa. It works end to end today through brilliant-mqtt's
   voice satellite, but not reliably yet:
   - **Speech recognition off the panel.** The panel's processor (an NXP i.MX6 DualLite: two
     Cortex-A9 cores, an early-2010s design) is about 70% busy with voice on, so speech-to-text
     has to run on a faster machine on the LAN. Whisper there understood every test recording.
   - **Wake word fixes.** Starting to listen instantly and the echo canceller both misbehave on this
     hardware. Fix them, make the fixes survive brilliant-mqtt updates, and offer them upstream.
   - **A "Listening…" cue on the screen,** so you know when to talk.
2. **Update from the panel.** An **Update** row on the Settings tab that installs this fork's newest
   release, without a computer.
3. **A two-panel test for intercom.** A script you run with two panels that measures how long a
   call takes to connect and how much CPU and memory each panel uses during it. The intercom comes
   from the original project and is untested here, because my setup is one panel; this needs
   someone with two.

## The panel look in Home Assistant

**The layout dashboard looks like the panel.** Set each view of `panel-layout` to the panel view,
and Home Assistant draws its ordinary cards the way the panel does: tiles become the panel's fill
light tiles and switch toggles, the weather card becomes the panel's header, a button becomes the
panel's button, and covers, locks, fans, sensors, numbers, selects and thermostats get the panel's
own tiles. Tiles take the panel's widths (half, third, quarter) at the panel's own width, so rows
break where they do on the panel. Add a card in HA's editor and you see its panel look at once.
Cameras and media players stay Home Assistant's own cards; cards the panel can't draw get a note in
edit mode.

```yaml
views:
  - title: Living Room
    path: living
    type: custom:brilliant-panel-view
    theme: Brilliant kiosk
    cards:
      - type: weather-forecast
        entity: weather.forecast_home
        show_forecast: false
      - type: tile
        entity: light.lamp
        grid_options: { columns: 12 }   # full width on the panel
```

The view takes a plain list of cards, not HA's sections. In edit mode each card wears Home
Assistant's own edit overlay: tap it to edit, or use its menu to duplicate, copy, cut or delete.
**Add card** sits at the end. There is no drag and drop; to reorder, cut a card and paste it, or use
the raw configuration editor. Edit mode also notes what the panel leaves out (the inside sensor,
which joins the header, and a heading that repeats the tab name).

**The same cards on any other dashboard:** `custom:brilliant-light-card` and
`custom:brilliant-header-card` (see the [manual](docs/MANUAL.md)), with the **Brilliant kiosk**
theme.

<p align="center"><img src="docs/images/ha-cards.jpg" width="60%" alt="An ordinary Home Assistant dashboard with the panel-style header card and five light cards on the Brilliant kiosk theme"></p>

**Getting the files into Home Assistant.** This repo's integration (`custom_components/brilliant_kiosk`,
2026.12.0b1) loads them on every dashboard. Without it:

1. Copy the files in `custom_components/brilliant_kiosk/frontend/` (with its `fonts/` folder) to
   `/config/www/brilliant/` in Home Assistant.
2. *Settings → Dashboards → ⋮ → Resources → Add resource*: URL `/local/brilliant/brilliant-cards.js`,
   type **JavaScript module**.
3. Copy `ha/themes/brilliant-kiosk.yaml` to `/config/themes/` (its first lines say how to load it).

## What this fork leaves out

These come from the original project. The code is still in the repo, off by default, but this
fork doesn't test or support them:

- The original project's own voice assistant, intercom and audio/video capture (`KIOSK_VOICE`,
  `KIOSK_INTERCOM`, `KIOSK_CAPTURE`). Local voice is a goal here, through brilliant-mqtt instead
  (see [Goals](#goals)).
- Several panels from one config, and installing or updating from the Home Assistant
  integration.
- Anything that needs Brilliant's cloud: the Brilliant app, Brilliant's firmware updates, and its
  Ring and Schlage links. With the cloud blocked, the panel stays on the firmware it has.

## Documentation

| | |
|---|---|
| [**What this fork adds, and why**](docs/LOCAL-CHANGES.md) | Every change from the original, in plain words, and how to turn each on |
| [**Why it's built this way**](docs/DESIGN.md) | The design decisions: a native screen instead of the panel's Chromium 87 browser, the layout in HA, no cloud, brilliant-mqtt, staying mergeable with the original |
| [**Changelog**](CHANGELOG.md) | This fork's releases, then the original project's |
| [Manual](docs/MANUAL.md) | The original project's full manual: settings, layouts, gestures, troubleshooting. Its sections on voice, intercom, cameras and the HA installer don't apply here |
| [Home Assistant integration](docs/home-assistant-integration.md) | The original project's `brilliant_kiosk` integration (monitoring, settings, Sync photos). Optional here: this fork installs without it |
| [Hardware & services](docs/hardware-and-services.md) | The panel's hardware, Brilliant's services (and which ones the panel needs), the message-bus API |
| [Gangbox](docs/api/gangbox-uart.md) and [faceplate](docs/api/faceplate-uart.md) protocols | The serial protocols for the wired load, motion sensor, temperature and LED |
| [Root access over UART](docs/uart-root-access.md) | For a panel where Root SSH Login isn't available |
| [Resources & optimizations](docs/resource-utilization-and-optimizations.md) | Memory and CPU measurements |
| [Contributing](CONTRIBUTING.md) | Testing on a real panel, running the tests, pulling in the original project, the checklist before a pull request |

## Compatibility

Tested on a two-gang Brilliant Control with slider strips, firmware **v26.11.18.1**, with **Home
Assistant 2026.12** and brilliant-mqtt 0.18.4. The original project was tested on single-gang
panels running v26.10.21.1.

## Credits

Built on [brilliant-ha-kiosk](https://github.com/MikeI-Code/brilliant-ha-kiosk) by **Mike
Ippolito** ([@MikeI-Code](https://github.com/MikeI-Code)). This fork is maintained by
[@TeeHutchens](https://github.com/TeeHutchens). Mesh switches through
[brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt). Icons:
[Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers.

## License

[Apache License 2.0](LICENSE) © 2026 Mike Ippolito; this fork's changes are under the same
license (see [`NOTICE`](NOTICE)). Third-party components keep their own licenses.

*Brilliant is a trademark of its respective owner. This is an independent community project, not
affiliated with or endorsed by Brilliant or the Home Assistant project. Use at your own risk: it
changes how a mains-wired device behaves, so keep the stock screen one `uninstall.sh` away.*
