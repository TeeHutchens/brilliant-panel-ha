# Releasing

One tag releases both halves of the project:

| Half | Who installs it | From |
|---|---|---|
| The Home Assistant integration (`custom_components/brilliant_panel_ha`) | Home Assistant's Marketplace (HACS), *Add from link* | The tagged code of this repository |
| The kiosk on the panel (the bundle) | The integration: its first install and the panel's **Update** entity | The release's `brilliant-ha-kiosk-vX.Y.Z.tar.gz` asset |

The integration only installs a bundle whose SHA-256 and size are pinned in its own code
(`custom_components/brilliant_panel_ha/pinned.py`). So each release pins its own bundle, and the
integration a user gets from the Marketplace can install exactly the kiosk released with it.

## Versions

`X.Y.Z` by calendar: `2026.12.1`, `2026.12.2`, `2027.1.1`. The tag is `vX.Y.Z`, the manifest
says `X.Y.Z`. There is no `b1` or `rc1`: panels only understand `X.Y.Z`
(`pybrilliantkiosk.parse_version`), and would never be offered a beta. Say "beta" in the notes.

## Cutting a release

1. **Write the notes.** In `CHANGELOG.md`, the section for the new version, at the top:

   ```markdown
   ## v2026.12.2 — unreleased

   ### Added
   - …
   ```

   Commit it to `main` with the changes it describes, and push. Wait for the **Integration**
   checks to pass.
2. **Run the release.** On GitHub: *Actions → Release → Run workflow*, branch `main`, version
   `2026.12.2`. Or from a terminal:

   ```bash
   gh workflow run release.yml -f version=2026.12.2
   ```

   The workflow (`.github/workflows/release.yml`):
   1. runs every check of `integration.yml` (tests, lint, types, hassfest, HACS validation);
   2. checks the version (`scripts/release.py check`): `X.Y.Z`, newer than every pinned release,
      not released before, with a CHANGELOG section, and `GITHUB_REPO` in `const.py` is this
      repository;
   3. builds the bundle (`scripts/build-bundle.sh vX.Y.Z`) and checks it;
   4. pins it (`scripts/release.py pin`): its line in `pinned.py`, the manifest version, and the
      CHANGELOG heading becomes `## [vX.Y.Z] — <date>`;
   5. commits that as **Release vX.Y.Z** on `main`, tags it, and pushes both at once;
   6. publishes the GitHub release with the CHANGELOG section as its notes and the bundle, its
      `.sha256` and its `.release.json` as assets.
3. **Pull** (`git pull`): the release commit was made on GitHub.
4. **Check it** (below).

If a step fails, nothing after it happens. Before step 5 nothing is published; fix the cause and
run it again. A failure in step 6 leaves a pushed tag without a release: run
`gh release create vX.Y.Z --verify-tag …` by hand with the same files (rebuild them from the tag
with `scripts/build-bundle.sh vX.Y.Z` and check that their SHA-256 matches the pin first).

**Never** re-upload a released bundle or move a tag: the pin in every installed integration
would no longer match, and those panels could not install it. Release a new version instead.

## Checking a release

```bash
gh release view vX.Y.Z --json assets -q '.assets[] | .name + " " + .digest'
git show vX.Y.Z:custom_components/brilliant_panel_ha/pinned.py | grep -A2 '"vX.Y.Z"'
```

The asset digest and the pin agree. Then, in a Home Assistant with the integration: the
Marketplace offers **Brilliant Panel HA X.Y.Z**, and after it is installed, the panel's *Kiosk*
update entity offers `vX.Y.Z`.

## In a fork

Releasing from another repository takes one change: `GITHUB_REPO` in
`custom_components/brilliant_panel_ha/const.py` (and the links in `manifest.json`), so that panels
download *your* releases. The release workflow refuses to run until it matches. Your first release
pins no earlier version: the integration installs only what your repository released.

## Branch protection

The workflow pushes its release commit to `main` with the workflow's own token. If `main` is
protected, allow GitHub Actions to push to it, or the run stops at step 5 with nothing published.

## Not used here

There are no nightly builds, and `lib/pybrilliantkiosk` is not published from here: the
integration installs the library's release from PyPI (`manifest.json`), and the copy in `lib/` is
what the tests run against.
