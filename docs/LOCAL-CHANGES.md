# What this fork adds, and why

This fork of brilliant-ha-kiosk, brilliant-panel-ha, adds a few things on top of the original
project. This page lists each one in plain words: what it does, why it is here,
and how to use it. Everything here is optional; with none of it switched on, a panel looks and
works like the original.

**The goal:** every panel screen can be changed from Home Assistant, the Home Assistant app
looks and feels like the panel, setting it up does not need a programmer, and it works the same
whether you have one panel or several.

## At a glance

| Change | What you see | Turn it on |
|---|---|---|
| Light tiles: bar or fill | Choose how light tiles look on the panel | `LIGHT_TILE=fill` (or the **Light tiles** select, with the integration) |
| Panel view for the layout dashboard | HA draws the layout dashboard's cards the way the panel does | `type: custom:brilliant-panel-view` on each view (README) |
| Panel-style light card | The same fill tile in the Home Assistant app and browser | Add the cards to HA (README, "The panel look in Home Assistant") |
| Panel-style header card | The panel's clock and weather header in Home Assistant | Same as the light card |
| Sync photos button | New screensaver photos show up right away | Panel's **Sync photos** button (with the integration) |
| Brilliant kiosk theme | Home Assistant uses the panel's colours | Your profile → Theme → **Brilliant kiosk** |
| Hide the forecast | Today's high instead of a 5-day strip | `show_forecast: false` on the weather card |
| Power-switch lights | Smart bulbs behind a wall switch can switch it back on | A visibility rule on the tile |
| Cloud block (stops the memory leak) | The panel no longer runs out of memory and reboots every ~2 h | Automatic (installed with the kiosk) |
| Settings tab | Voice, Camera, Motion wake and the screensaver changed at the panel itself | Automatic: always the last tab |
| One dashboard per panel, with a Settings view | Each panel's lights, privacy locks and screensaver in HA, bound to that panel | Name the device and dashboard alike, add a `settings` view (README) |
| Brilliant switches list | Every brilliant-mqtt light beside the tab in edit mode, with + Add | Automatic in edit mode |
| Per-panel photos | A panel shows its own photo subfolder, or the shared photos | A folder named like the panel inside *Panel photos* |
| Hard microphone lock | `ALLOW_MIC=0` also keeps brilliant-mqtt's voice satellite off | `ALLOW_MIC=0` in `kiosk.env` |
| Brilliant service pruning | 19 unused Brilliant services stay off; about 300 MB more free memory | `BRILLIANT_PRUNE=1` ([which services](hardware-and-services.md#52-which-brilliant-services-the-panel-needs-tested-2026-12-20)) |

## Light tiles: bar or fill

**What it does.** Light tiles come in two styles:

- **Bar** (the original): a brightness bar under each light's name. This is the default.
- **Fill**: the whole tile is the slider. Tap anywhere to switch the light on or off, drag
  sideways to dim it. The tile fills with amber up to the brightness.

**Why.** Different homes like different tiles, and the original author's design should stay the
default. A setting lets each panel choose, and lets anyone compare both on a real panel.

**How to change it.**

- In Home Assistant: open the panel's device (*Settings → Devices & services → MQTT*, then the
  panel), and pick **Light tiles: bar** or **fill**. The panel changes within a few seconds.
- Or in the panel's settings file: `LIGHT_TILE=fill` (see *Settings for several panels* below).

Both styles fit two-across tiles and the larger text sizes (**Text size** 1.25 and 1.5). At 1.5,
long names are shortened with "…" in both styles.

Screenshots of both styles, from a real panel: see the comparison page linked in the pull
request, or take your own with the steps in *Trying a layout on a panel* below.

**Files:** `native/LightTile.qml` (bar, unchanged from the original), `native/LightFillTile.qml`
(fill), `native/Page.qml` (picks one), `native/main.qml` (reads the setting),
`kiosk/ha-kiosk-mqtt.py` (the Home Assistant setting).

## Panel-style light card for the Home Assistant app

**What it does.** A dashboard card, `custom:brilliant-light-card`, that looks and works like the
panel's fill tile: tap anywhere to switch, drag sideways to dim. Vertical swipes still scroll
the page.

**Why.** So the phone app and the panel feel the same. Ready-made cards (Bubble Card's slider)
can't do "tap anywhere to switch": a tap there sets the brightness instead.

**How to use it.** Add the cards to Home Assistant as in the README's "The panel look in Home
Assistant" (the Brilliant Panel HA integration also loads them, if you run it). Then add
a card in the dashboard editor, choose *Manual*, and paste:

```yaml
type: custom:brilliant-light-card
entity: light.lamp
# power: switch.living_room_light   # only for smart bulbs behind a wall switch
```

**Files:** `custom_components/brilliant_panel_ha/frontend/` (the card), `tests/js/` (its tests).

## Panel-style header card for the Home Assistant app

**What it does.** A dashboard card, `custom:brilliant-header-card`, that looks like the panel's
Home header: a big clock and the date on the left; the weather, today's high and the inside
temperature on the right; on the same sky colours the panel uses for the weather and time of day.
Tap it to open the weather.

**Why.** So the top of the phone dashboard matches the top of the panel.

**How to use it.** Comes with the light card. Add a card, choose *Manual*, and paste:

```yaml
type: custom:brilliant-header-card
entity: weather.forecast_home
inside: sensor.living_room_temperature   # optional
```

## The panel's font in Home Assistant

The cards bring the panel's font, Open Sans (free, SIL Open Font License), so text in Home
Assistant matches the panel even on phones that don't have the font. The **Brilliant kiosk**
theme uses it for the whole dashboard.

## Sync photos button

**What it does.** Each panel gets a **Sync photos** button in Home Assistant. Pressing it makes
the panel fetch new screensaver photos now, instead of at its next half-hourly check.

**Why.** Adding a photo and waiting up to 30 minutes to see it was confusing.

**How to use it.** Add photos in Home Assistant under *Media → My media* (in the folder your
panels use, `HA_PHOTO_FOLDER`), then press **Sync photos** on each panel, or the
**Update screensaver** button on the Panel look dashboard, which presses it on every panel.

**Note.** For now the button restarts the panel's helper service, which fetches photos as it
starts; the panel's own wired light is unresponsive for a few seconds. A cleaner trigger needs a
new release of the `pybrilliantkiosk` library.

## Brilliant kiosk theme for Home Assistant

**What it does.** A Home Assistant theme with the panel's colours: near-black background, dark
rounded cards, amber for "on", and the fill tile's amber.

**How to use it.** Copy `ha/themes/brilliant-kiosk.yaml` into Home Assistant's `themes` folder,
reload themes, then choose **Brilliant kiosk** in your profile or on a dashboard.

## Cloud block: stops the panel rebooting every two hours

**What it does.** Drops the panel's outbound HTTPS (ports 443 and 40443) with one firewall rule,
set up each time Brilliant's `message_bus` starts (`systemd/message_bus-ha-kiosk.conf`).

**Why.** With no internet, Brilliant's hardware service retries its "software integrity" check
against `web-api.brilliant.tech` every ~12 s forever, and every failed TLS handshake leaks memory
(~3.5 MB a minute). The panel ran out of memory and rebooted about every two hours, 10-11 times a
day (found 2026-12-19). With 443 dropped it falls back to port 40443 about once a minute and leaks
more slowly (~0.1 MB a minute, found 2026-12-20), so both ports are dropped. With the rule in place
the service's memory stays flat. Nothing the kiosk or
brilliant-mqtt uses is on port 443.

**How to check it.** `nft list table inet ha_kiosk_cloud` shows `tcp dport { 443, 40443 } drop`. To undo it
until the next restart of `message_bus`: `nft delete table inet ha_kiosk_cloud`.

## Settings tab

A **Settings** tab is always the last one on the panel's bottom bar, after the dashboard's room tabs.
It is built into the panel, so it is there even when Home Assistant is down.

| Row | What it changes | Needs Home Assistant |
|---|---|---|
| **Voice assistant** | brilliant-mqtt's voice satellite switch (`VOICE_SWITCH`, or the only `switch.*_voice_satellite`); shows the wake word. Locked, with "Microphone locked in kiosk.env", while `ALLOW_MIC=0` | Yes |
| **Camera** | The `ALLOW_CAMERA` lock. A block in `kiosk.env` wins and can't be undone here: the row shows "Camera locked in kiosk.env" | No |
| **Motion wake** | `MOTION_WAKE`: Day, Always or Off | No |
| **Screensaver** | `SCREENSAVER`, *Starts after* (`IDLE_DIM_SECS`, 1–60 min), *Seconds per photo* (`PHOTO_SECS`), *Brightness* (`PHOTO_LEVEL`), *Weather* (`SCREENSAVER_WEATHER`) | No |
| **Photos** | **Sync photos now** (`POST /sync-photos`), the photo count and where to add photos | Yes, for the sync |

Camera, Motion wake and the screensaver go through the panel's bridge (`GET`/`POST /settings`, 127.0.0.1 only) into
`/var/lib/ha-kiosk/overrides.env`, the same file the kiosk's Home Assistant switches write; the
capture service reads the camera choice from both files, so a block made at the panel survives a
reinstall. With the kiosk's MQTT on (`MQTT_HOST`), the panel's device in HA also gets a **Camera**
switch, which refuses to allow the camera while `kiosk.env` blocks it.

## Smaller changes

- **Hide the 5-day forecast.** Set `show_forecast: false` on the weather card in the layout
  dashboard; the panel then shows today's high next to the condition. (`native/LovelaceLayout.js`,
  `native/Hero.qml`)
- **Power-switch lights.** If a light tile is only shown while a wall switch is on (Home
  Assistant's visibility rule), the panel knows that switch powers the bulbs: tapping the tile
  while the switch is off turns the switch on. (`native/LovelaceLayout.js`)
- **Style:** section headings in normal case, shorter scene tiles, and a switch toggle on
  full-width switch tiles.

## Trying a layout on a panel

To try another layout, for example one built from the original `native/layout.example.json` with
your own lights, make it a second dashboard in HA:

1. Set `LAYOUT_DASHBOARD=<its url path>` in the panel's settings and run the installer (the
   layout dashboard is read when the panel's screen starts).
2. Switch **Light tiles** between bar and fill in Home Assistant.
3. Set `LAYOUT_DASHBOARD` back when you're done.
