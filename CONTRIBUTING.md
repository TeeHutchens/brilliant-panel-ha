# Contributing

## Tests

| What | Command | Needs |
|---|---|---|
| Integration and panel scripts (Python, 100 % coverage gate) | `python -m pytest tests -q` | `pip install -r requirements_test.txt` (Python 3.14) |
| Card and layout logic | `node --test tests/js/` | Node 22+ |
| Panel view in a real browser | `node --test tests/browser/` | Node 22+ and Google Chrome (`CHROME_PATH` if it isn't in the usual place); skipped without Chrome |
| Lint and types | `ruff check custom_components tests lib/pybrilliantkiosk`, `ruff format --check …`, `mypy --strict custom_components/brilliant_kiosk` | as for pytest |

CI (`.github/workflows/integration.yml`) runs all of them. No npm: the JS tests use Node's own
runner, and the browser tests drive Chrome over its DevTools protocol (`tests/browser/chrome.mjs`).

`custom_components/brilliant_kiosk/frontend/lovelace-layout.js` is a generated copy of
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

- `custom_components/brilliant_kiosk/manifest.json`: keep this fork's `version`.
- `CHANGELOG.md`: keep both; the original's entries go under its releases.

Keep the fork's changes in the original's files and folders rather than moving things, so merges
stay small, and list each change in [docs/LOCAL-CHANGES.md](docs/LOCAL-CHANGES.md).

## brilliant-mqtt

Lights reach Home Assistant through [brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt),
and the panel only sees them as ordinary Home Assistant lights. When you test a new brilliant-mqtt
release, update the version in the README's Compatibility section. A fix that belongs in
brilliant-mqtt itself should go there as a pull request, not into this repo.

## Releases

This fork numbers its releases by date, like Home Assistant, so they can never be confused with
the original project's (`v1.x` for the kiosk, `0.x` for the integration):

| | Tag | Integration `manifest.json` |
|---|---|---|
| Release | `v2026.12.0` (year, month, then 0, 1, 2… within the month) | `2026.12.0` |
| Beta | `v2026.12.0b1`, `b2`… | `2026.12.0b1` |

The kiosk bundle and the integration share the one number. To release:

1. Set `version` in `custom_components/brilliant_kiosk/manifest.json`, add the `CHANGELOG.md`
   entry, and update the tag in the README's Install steps and in `docs/MANUAL.md`.
2. Commit, then tag: `git tag -a v2026.12.0 -m "brilliant-panel-ha v2026.12.0"`.
3. Push the branch and **that one tag** (`git push origin main v2026.12.0`). Never `git push --tags`:
   the original project's tags come along with `git fetch upstream` and would trigger its workflows.
4. Publish a GitHub release from the tag (tick *pre-release* for a beta). `release.yml` builds and
   attaches the bundle.

The original project's nightly and PyPI workflows only run in its own repository.
