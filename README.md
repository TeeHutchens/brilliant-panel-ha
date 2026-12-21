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

> **Beta.** Install it from Home Assistant's Marketplace with this repository's link
> ([Install](#install)); the panel then updates from Home Assistant like any other device.

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TeeHutchens&repository=brilliant-panel-ha&category=integration)
<!-- ha-marketplace:exclude-end -->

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
  <img src="docs/images/ha-panel-layout.jpg" width="48%" alt="The same Living Room on the panel's dashboard in Home Assistant, drawn the way the panel draws it">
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

**You need:** a Brilliant Control on your Wi-Fi, and Home Assistant 2026.10.4 or newer on the same
network with [brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt) set up for your
switches.

> [!IMPORTANT]
> **Give the panel and Home Assistant fixed IP addresses** (a DHCP reservation in your router).
> Home Assistant reaches the panel only at the address you enter when adding it, and the panel
> reaches Home Assistant only at the address you give it. If your router hands either one a new
> address, they lose each other: the panel's entities go unavailable and its screen can't reach
> Home Assistant. Then fix the panel's address with *Settings → Devices & services → Brilliant
> Kiosk → ⋮ → Reconfigure*.

### From Home Assistant (no computer)

The same steps with screenshots of each: [Install and update, in pictures](docs/install-guide.md).

1. **Turn on SSH on the panel:** in its *Advanced Settings*, enable **Root SSH Login** (a Brilliant
   setting, see the [manual](docs/MANUAL.md#21-turn-on-ssh-on-the-panel)). Note its IP address and
   root password.
2. **Add the integration:** press the *Open in the Marketplace* button above, or go to
   *Settings → Marketplace → Add from link* and enter
   `https://github.com/TeeHutchens/brilliant-panel-ha`, install **Brilliant Panel HA**, and restart
   Home Assistant. If the original *Brilliant Kiosk* manages your panel, remove the panel from it first.
   *Check:* *Settings → Marketplace → Installed* lists Brilliant Panel HA.
3. **Add the panel:** *Settings → Devices & services → Add integration → Brilliant Panel HA*, with the
   panel's IP address, `root` and its root password. Confirm the panel's key when asked. The panel
   has no kiosk yet, so you're offered to install it: give it your Home Assistant's LAN address and
   a long-lived access token (your profile → *Security*). It installs the newest release.
   *Check:* the panel restarts into the new screen within a minute.
4. **Name it and give it a dashboard:** steps 7 to 9 of [From a computer](#from-a-computer)
   (they all happen in Home Assistant), then point the panel at its dashboard: *Developer tools →
   Actions → Brilliant Panel HA: Set settings*, choose the panel, and under *values* enter
   `LAYOUT_DASHBOARD: hallway-panel`.
   *Check:* the panel redraws with your tabs.

**Updating:** the Marketplace offers new versions of the integration under *Settings → Updates*;
after that, the panel's **Kiosk** update entity offers the matching kiosk. Install both.

### From a computer

For trying unreleased changes, or settings Home Assistant can't set. You need a computer with
`bash`, `ssh` and GNU `tar` (macOS: `brew install gnu-tar`).

1. **Turn on SSH on the panel.** In the panel's *Advanced Settings*, enable **Root SSH Login**
   (a Brilliant setting, not a hack; see the [manual](docs/MANUAL.md#21-turn-on-ssh-on-the-panel)).
   Note the panel's IP address and the root password it shows.
   *Check:* `ssh root@<panel IP>` logs in with that password.
2. **Get the code and make your private config:**
   ```bash
   git clone https://github.com/TeeHutchens/brilliant-panel-ha.git
   cd brilliant-panel-ha
   git checkout "$(git describe --tags --abbrev=0)"   # the newest release
   mkdir -p .private
   cp config/kiosk.env.example .private/kiosk.env    # settings for every panel
   cp config/panel.env.example .private/panel1.env   # this panel's IP + root password
   ```
   In `.private/kiosk.env`, set `HA_URL` to your Home Assistant's LAN address and
   `HA_PHOTO_FOLDER="Panel photos"`. For a lights hub, also set `BRILLIANT_PRUNE=1`. Voice,
   intercom and capture are off by default; leave them off. To lock the microphone or camera for
   good, add `ALLOW_MIC=0` / `ALLOW_CAMERA=0` ([Privacy](#privacy-locks)).
   *Check:* `ls .private` lists `kiosk.env` and `panel1.env`.
3. **Make a Home Assistant token:** your profile → *Security* → *Long-lived access tokens*. Save it
   as `.private/token`.
   *Check:* the file holds one long line and nothing else.
4. **Choose the panel's name and point it at its dashboard.** Pick the name you'll call the panel,
   in two or more words: **Hallway Panel**. Its dashboard's URL is that name in lower case with
   `-` for spaces ([One dashboard per panel](#one-dashboard-per-panel)). Make
   `.private/panel1.kiosk.env` (settings in it apply to this panel only) with the line:
   ```
   LAYOUT_DASHBOARD=hallway-panel
   ```
5. **Install the kiosk:** `scripts/install.sh panel1`. The panel restarts into the new screen in
   about 30 seconds. If it doesn't come up and connect within a minute, it goes back to the
   previous version on its own. Until its dashboard exists it shows the example screens.
   *Check:* the script ends with `UI up, Home Assistant connected`, and the panel's last tab is
   **Settings**.
6. **Install the integration:** copy `custom_components/brilliant_panel_ha` into Home Assistant's
   `/config/custom_components/`, restart Home Assistant, then *Settings → Devices & services → Add
   integration → **Brilliant Panel HA***, with the panel's IP address, `root` and its root password.
   The kiosk is already installed, so it just connects. Don't add it from the Home Assistant
   Marketplace too: one copy is enough.
   *Check:* *Settings → Devices* lists the panel's device (e.g. *Living Room Brilliant kiosk*).
7. **Name the device:** open it, tap the pencil, and give it the panel's name: **Hallway Panel**.
   *Check:* the device page's title reads *Hallway Panel*.
8. **Make the panel's dashboard:** *Settings → Dashboards → Add dashboard → New dashboard from
   scratch*, title **Hallway Panel**, URL **`hallway-panel`**. Each view becomes a tab; add your
   lights ([Changing the screens](#changing-the-screens)). Set each view's type to
   `custom:brilliant-panel-view` to see it the way the panel draws it
   ([below](#the-panel-look-in-home-assistant)), and add one more view, URL `settings`, of the same
   type and with no cards: the panel's [Settings view](#two-settings-screens).
   *Check:* the panel redraws with your tabs within a second of **Save** (`scripts/logs.sh panel1`
   says `layout dashboard: hallway-panel`), and the Settings view's title reads *Hallway Panel
   settings*.
9. **Add photos:** in Home Assistant, *Media → My media*, make the folder **Panel photos**, open it,
   *Manage → Add media*, and pick some photos ([Changing the screensaver](#changing-the-screensaver)).
   *Check:* on the panel, *Settings → Photos → Sync photos now*; a few seconds later the row
   counts your photos.

The panel draws tile, button, entities, glance, grid, stack, conditional, heading, weather and
thermostat cards, and the panel-style cards. It skips cards it can't draw (markdown, area, map) and
names them in its log (`scripts/logs.sh panel1`). Everything in `.private/` stays on your computer
and is never committed.

## Updating

- **The layout:** edit the panel's dashboard in Home Assistant. The panel picks up the change
  within a second of **Save**; nothing to install.
- **The software:** installed from Home Assistant: *Settings → Updates*, the integration first,
  then the panel's *Kiosk* update. Installed from a computer: `git pull`, check out the newest tag,
  and run `scripts/install.sh panel1` again (your settings in `.private/` are kept); the
  integration still updates from the Marketplace.
- **Releasing a new version:** [docs/RELEASING.md](docs/RELEASING.md).
- **Coming next:** an **Update** row on the panel's Settings tab (see [Goals](#goals)).

To go back to Brilliant's stock screen: `scripts/uninstall.sh panel1`.

## One dashboard per panel

Every panel has its own dashboard, named after the panel's device in Home Assistant: the device
**Hallway Panel** has the dashboard **Hallway Panel** at `hallway-panel`. That one name ties the
panel's pieces together:

| | Named | Set in |
|---|---|---|
| The panel's device | Hallway Panel | Home Assistant, the device's pencil |
| Its dashboard | Hallway Panel, URL `hallway-panel` | *Settings → Dashboards* |
| What the panel reads | `LAYOUT_DASHBOARD=hallway-panel` | `.private/panel1.kiosk.env` |
| Its own photos (optional) | *Panel photos › Hallway Panel* | *Media → My media* |

**A second panel:** install it as in [Install](#install) with its own files
(`.private/panel2.env`, `.private/panel2.kiosk.env` with `LAYOUT_DASHBOARD=kitchen-panel`), name
its device **Kitchen Panel** and make the dashboard `kitchen-panel`. Each dashboard's Settings view
shows its own panel's lights and settings. *Two panels are tested with stand-ins only, not on two
real panels yet.*

**Renaming a panel:** Home Assistant can't change a dashboard's URL, so rename the device, make a
new dashboard at the new URL (*⋮ → Raw configuration editor* on the old one, copy everything,
paste it into the new one), set `LAYOUT_DASHBOARD` to it in `.private/<panel>.kiosk.env`, run
`scripts/install.sh <panel>`, check the panel, then delete the old dashboard. Rename the panel's
photo folder too.

## Changing the screens

Everything happens on the panel's dashboard in Home Assistant: open it, click the pencil, and the
panel redraws within a second of each **Save**.

| To | In Home Assistant |
|---|---|
| **Add a Brilliant light** | In edit mode, the **Brilliant switches** list beside the tab shows every brilliant-mqtt light, whether it's on, and the tabs it's on (*Not on a tab* in amber). **+ Add** puts it on the tab you're editing; a light can be on several tabs. |
| **Add any other device** | **Add card** → *By entity* → pick it → the **Tile** suggestion → **Save**. It must be in HA already. |
| **Edit one** | Tap its card. Name, icon and width (*Layout* → columns: 12 full, 6 half, 4 third, 3 quarter) are what the panel uses. |
| **Remove one** | The card's **⋮** menu → **Delete**. The same menu duplicates, copies and cuts. |
| **Reorder** | Cut a card and paste it where it goes, or use the raw configuration editor. |
| **Add a tab** | The **+** after the views: a title, and an icon (the panel's bottom bar shows it). Then the view's **⋮** → *Edit in YAML* and set `type: custom:brilliant-panel-view` so HA draws it the panel's way; Home Assistant's own view types are all its editor offers. The panel draws a tab either way. |
| **Remove a tab** | Delete its view. |

<p align="center"><img src="docs/images/ha-brilliant-switches.jpg" width="80%" alt="Edit mode: the Brilliant switches list beside the Living Room tab, with + Add for the lights not on it"></p>

The bottom bar is the dashboard's views, in order, then **Settings**, which is built into the
panel: always last, and working with Home Assistant down. Tabs share the bar's width. A view whose
path is `music` becomes the panel's music tab, and one whose path is `settings` is no tab at all
([Two Settings screens](#two-settings-screens)).

**What each device becomes on the panel** (and in HA's panel view): a light is a fill tile (tap to
switch, drag to dim); a switch a toggle; a scene, script or button a button; a cover or valve has
open, stop and close, and a position bar; a lock locks in one tap and unlocks in two; a fan or
humidifier toggles and has a speed bar; a sensor or binary sensor shows its reading; a number has a
bar or − / +; a select its options; a thermostat its reading and − / +. Cameras and media players
are drawn by the panel, and stay Home Assistant's own cards in HA.

## Two Settings screens

What you change standing at the wall is on the panel; what you type is in Home Assistant.

**On the panel: its Settings tab** (always the last tab). Voice assistant, Camera and Motion wake;
then the screensaver: on/off, *Starts after* (1–60 min), *Seconds per photo* (5–600), *Brightness*
(0–15), *Weather*, and **Sync photos now**. It works with Home Assistant down. Changes are saved on
the panel (`/var/lib/ha-kiosk/overrides.env`) and Home Assistant's matching entities follow.
Photos can't be added at the panel; the Photos row says where to add them.

<p align="center">
  <img src="docs/images/panel-settings.jpg" width="30%" alt="The panel's Settings tab: Voice and Camera locked in kiosk.env, Motion wake, Screensaver">
  <img src="docs/images/panel-settings-screensaver.jpg" width="30%" alt="Further down: Seconds per photo, Brightness, Weather, and Photos with Sync photos now">
</p>

**In Home Assistant: the dashboard's Settings view** (the view whose URL is `settings`; never a tab
on the panel). It belongs to the dashboard's panel:

- **Lights:** the panel's own wired lights, then every mesh switch, each with its state and tabs
  (*Not on a tab* in amber). Tap a light for its settings (name, icon, area); **Device** opens its
  brilliant-mqtt device page.
- **Privacy:** Microphone (locked or allowed), Voice assistant, Camera.
- **Screensaver:** the panel's rows, plus **Open folder** (Home Assistant's media browser at the
  panel's photos) and **Sync photos**.

<p align="center"><img src="docs/images/ha-settings-view.jpg" width="80%" alt="The Hallway Panel's Settings view in Home Assistant: its wired lights and mesh switches"></p>

The panel's device page (*Settings → Devices*, the panel, *Configuration*) has the same screensaver
settings: Screensaver, Screensaver after, Seconds per photo, Screensaver brightness, Screensaver
weather and Sync photos.

### Privacy locks

`ALLOW_MIC=0` in `.private/kiosk.env` (or a panel's own `.private/<panel>.kiosk.env`) locks the
microphone off: this project's voice, intercom and capture won't start, and brilliant-mqtt's voice
satellite is kept off too (the panel stops it, and turns its **Voice satellite** switch in Home
Assistant back off within 30 seconds if anything turns it on). `ALLOW_CAMERA=0` locks the camera
the same way. A lock can only be undone by editing that file and installing again: the panel and
Home Assistant show it as locked.

## Changing the screensaver

The screensaver shows the photos in Home Assistant's *Media → My media → **Panel photos*** folder
(`HA_PHOTO_FOLDER`). Several photos take turns, *Seconds per photo* each; one photo just stays up.

1. *Media → My media → Panel photos* (or the Settings view's **Open folder**).
2. **Manage → Add media**, and pick photos from your phone or computer. **Manage** also deletes.
3. The panel copies them within 30 minutes (`PHOTO_SYNC_MINS`), or at once with **Sync photos
   now** on the panel or **Sync photos** in Home Assistant. Deleted photos leave the panel too.

**Photos for one panel only:** inside *Panel photos*, make a folder named like the panel
(**Hallway Panel**) and put its photos there; folders inside it count too. A panel with its own
folder shows only that folder. A panel without one, or whose folder is empty, shows the photos
directly in *Panel photos*, never another panel's folder. In a one-panel home, nothing to do.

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

**The layout dashboard looks like the panel.** Set each view of the panel's dashboard to the panel view,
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

**Getting the files into Home Assistant.** This repo's integration (`custom_components/brilliant_panel_ha`,
2026.12.0b1) loads them on every dashboard. Without it:

1. Copy the files in `custom_components/brilliant_panel_ha/frontend/` (with its `fonts/` folder) to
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
| [Install and update, in pictures](docs/install-guide.md) | Every Home Assistant screen of installing and updating, step by step |
| [Home Assistant integration](docs/home-assistant-integration.md) | The `brilliant_panel_ha` integration: installing the kiosk from Home Assistant, its updates, settings, Sync photos |
| [Releasing](docs/RELEASING.md) | Cutting a release: one tag for the integration and the kiosk it installs |
| [Hardware & services](docs/hardware-and-services.md) | The panel's hardware, Brilliant's services (and which ones the panel needs), the message-bus API |
| [Root access over UART](docs/uart-root-access.md) | For a panel where Root SSH Login isn't available |
| [Legal notes](docs/LEGAL.md) | What this project distributes and what it doesn't, interoperability, trademarks, third-party licenses |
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
license (see [`NOTICE`](NOTICE)). Third-party components keep their own licenses; see
[Legal notes](docs/LEGAL.md).

*Brilliant is a trademark of its respective owner. This is an independent community project, not
affiliated with or endorsed by Brilliant or the Home Assistant project. Use at your own risk: it
changes how a mains-wired device behaves, so keep the stock screen one `uninstall.sh` away.*
