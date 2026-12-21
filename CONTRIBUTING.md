# Contributing

## Where things are

| Folder | What it is | Ends up |
|---|---|---|
| `native/` | The panel's screen: QML, the Lovelace converter, icons, fonts | On the panel (bundle) |
| `kiosk/` | The panel's services (bridge, display, photos, sliders…) and `ha-kiosk-setup` | On the panel (bundle) |
| `systemd/`, `ssh-guard/` | The panel's service units, and the guard that keeps SSH reachable | On the panel |
| `tools/` | Small panel tools (message bus, touch injection) and `gen_icons.py` | Partly on the panel |
| `custom_components/brilliant_panel_ha/` | The Home Assistant integration and its dashboard cards (`frontend/`) | In Home Assistant (Marketplace) |
| `lib/pybrilliantkiosk/` | The integration's library, as the tests run it (HA installs it from PyPI) | Tests only |
| `ha/themes/` | The Brilliant kiosk theme for Home Assistant | In Home Assistant, by hand |
| `config/` | `kiosk.env.example` and the per-panel examples for `.private/` | Copied into `.private/` |
| `scripts/` | Install, uninstall, logs, bundle build, release helpers | Your computer, CI |
| `tests/` | Python (`pytest`), card logic (`tests/js`) and browser (`tests/browser`) tests | CI |
| `docs/` | Manual, integration, design, releasing, hardware notes, screenshots | GitHub |

`.private/` (your settings, panel passwords, photos) is never committed. `dist/` is build output.

## Tests

| What | Command | Needs |
|---|---|---|
| Integration and panel scripts (Python, 100 % coverage gate) | `python -m pytest tests -q` | `pip install -r requirements_test.txt` (Python 3.14) |
| Card and layout logic | `node --test "tests/js/*.test.mjs"` | Node 22+ |
| Panel view in a real browser | `node --test "tests/browser/*.test.mjs"` | Node 22+ and Google Chrome (`CHROME_PATH` if it isn't in the usual place); skipped without Chrome |
| Native panel UI (QML) | `QT_QPA_PLATFORM=offscreen qmltestrunner -input tests/qml/tst_light_fill_tile.qml`, on a panel from a copy of `native/` and `tests/qml/` | the panel's Qt 5.15; not in CI (no Qt there) |
| Lint and types | `ruff check custom_components tests lib/pybrilliantkiosk`, `ruff format --check …`, `mypy --strict custom_components/brilliant_panel_ha` | as for pytest |

CI (`.github/workflows/integration.yml`) runs all of them except the QML test. No npm: the JS tests use Node's own
runner, and the browser tests drive Chrome over its DevTools protocol (`tests/browser/chrome.mjs`).

`custom_components/brilliant_panel_ha/frontend/lovelace-layout.js` is a generated copy of
`native/LovelaceLayout.js`. Edit the native file and copy it over (the header of the copy says
how); `tests/js/lovelace-layout.test.mjs` fails if they differ.

## Test on a real panel

The one rule: **test your change on a real Brilliant panel yourself** before opening a pull
request. Unit tests can't tell us how the panel's old CPU and GPU cope. In the pull request, say
what you tested on:

- Panel model and gangs (e.g. Brilliant Control, two-gang with slider strips)
- Brilliant firmware version: in Home Assistant, *Settings → Devices*, the panel's brilliant-mqtt
  device, under *Device info* (e.g. `v26.11.18.1`)
- Home Assistant version and brilliant-mqtt version
- What you tried, what worked and what didn't

That way the README's [Compatibility](README.md#compatibility) list grows from real reports.

## Before a pull request

- [ ] Tested on a real panel, and the device details are in the pull request.
- [ ] All four test rows above pass.
- [ ] One concern per commit, short imperative subject.
- [ ] Changed behaviour is in `CHANGELOG.md`, and in `docs/` when it changes how something is used.
- [ ] Nothing from `.private/` and no device IDs, tokens or LAN addresses.

## Pulling in the original project

This fork's history starts from [brilliant-ha-kiosk](https://github.com/MikeI-Code/brilliant-ha-kiosk)'s
own commits, so its new releases merge with git:

```bash
git remote add upstream https://github.com/MikeI-Code/brilliant-ha-kiosk.git   # once
git fetch upstream --tags
git merge upstream/main
```

Then run every test row above and test on a panel. Two files usually conflict:

- `custom_components/brilliant_panel_ha/manifest.json`: keep this fork's `version`.
- `CHANGELOG.md`: keep both; the original's entries go under its releases.

Keep the fork's changes in the original's files and folders rather than moving things, so merges
stay small, and list each change in [docs/LOCAL-CHANGES.md](docs/LOCAL-CHANGES.md).

## brilliant-mqtt

Lights reach Home Assistant through [brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt),
and the panel only sees them as ordinary Home Assistant lights. When you test a new brilliant-mqtt
release, update the version in the README's Compatibility section. A fix that belongs in
brilliant-mqtt itself should go there as a pull request, not into this repo.

## Releases

This fork numbers its releases by date, `X.Y.Z` (`2026.12.1`, `2026.12.2`, `2027.1.1`), so they
can never be confused with the original project's (`v1.x` for the kiosk, `0.x` for the
integration). The kiosk bundle and the integration share the one number and the one tag. There
are no `b1` betas: panels only understand `X.Y.Z`, so they would never be offered one.

To release: add the `## vX.Y.Z` section to `CHANGELOG.md`, push, and run the **Release**
workflow (`gh workflow run release.yml -f version=X.Y.Z`). It tests, builds and pins the bundle,
commits and tags the release, and publishes it. The details, and what to check afterwards, are in
[docs/RELEASING.md](docs/RELEASING.md).

Never `git push --tags`: the original project's tags come along with `git fetch upstream`.
The original project's nightly and PyPI workflows only run in its own repository.
