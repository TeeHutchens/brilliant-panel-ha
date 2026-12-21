# Legal notes

What this project publishes, what it doesn't, and why. This is the project's own account, not
legal advice.

## No Brilliant code is distributed

This repository and its releases contain only code written for this project (Apache License 2.0,
see [`LICENSE`](../LICENSE) and [`NOTICE`](../NOTICE)) and the third-party files listed below.
They contain no Brilliant firmware, binaries, libraries, keys or other Brilliant copyrighted
material. Tools that use Brilliant's software on the panel (for example `tools/brilliant_bus.py`)
load it from the owner's own panel at run time; they don't copy or redistribute it.

## Purpose: interoperability, on panels you own

The project exists to make an independently written program (this kiosk and its Home Assistant
integration) work with the software on a Brilliant Control panel that the user owns. Its
documentation describes the panel's local interfaces (message bus, serial protocols, alarm-code
format) only as far as that interoperability needs. That is the purpose 17 U.S.C. §1201(f)
describes for reverse engineering and for sharing what it finds.

The interfaces were worked out by observing the owner's own panel: its message-bus traffic, the
serial lines between its parts, and testing standard settings against its behaviour, without
decompiling code or extracting keys (see [the manual](MANUAL.md#how-the-alarm-and-lock-control-works)).

## Root access over UART

[Root access over UART](uart-root-access.md) is for owners whose panel doesn't offer Brilliant's
own **Root SSH Login** setting. It explains how to enable SSH on your
own panel so it keeps working and can run this software. It is not meant for, and must not be used
on, a panel you don't own or have the owner's permission to change. It contains no Brilliant code,
keys or passwords.

## Brilliant today

Brilliant ran out of money in May 2024: it laid off most of its staff, closed its support center
and stopped selling. Its business was sold that summer to private investors (announced
28 August 2024) and now operates as Brilliant NextGen, Inc., which owns the Brilliant trademarks
and still sells Brilliant products. This project is not affiliated with Brilliant NextGen or the
original company. It doesn't use, copy or impersonate their cloud services, servers or
certificates, and its own software never connects to them: it talks to Home Assistant on the
owner's network. Its cloud block only stops the owner's own panel from making outgoing HTTPS
connections; it doesn't touch Brilliant's servers or anyone else's panel.

## Before you install: your warranty and terms

Brilliant NextGen still sells and supports Brilliant panels. Installing this software replaces
the panel's stock screen and blocks its HTTPS connection to Brilliant's cloud, so on that panel:

* the Brilliant app and cloud features stop working, and so do Brilliant's Ring and Schlage links;
* the panel gets no more Brilliant firmware updates, including security fixes;
* Brilliant may decline warranty or support for a panel running modified software.

Read the warranty and terms that came with your panel, or that you accepted in the Brilliant app,
before you install. You can go back: uninstall the kiosk (`scripts/uninstall.sh`) and the stock
screen and cloud connection return.

## Trademarks

Brilliant, Ring, Schlage, Home Assistant and other names are trademarks of their respective
owners. They are used here only to say what hardware and software this project works with. This
is an independent community project, not affiliated with or endorsed by any of them, and the
project's icon is its own.

## Third-party files

| File | Source | License |
|---|---|---|
| `native/fonts/materialdesignicons-webfont.ttf`, `native/icons.json` | [Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers | Apache License 2.0 ([`LICENSE-MaterialDesignIcons.txt`](../native/fonts/LICENSE-MaterialDesignIcons.txt)) |
| `custom_components/brilliant_panel_ha/frontend/fonts/OpenSans.ttf` | [Open Sans](https://github.com/googlefonts/opensans) | SIL Open Font License 1.1 ([`OFL.txt`](../custom_components/brilliant_panel_ha/frontend/fonts/OFL.txt)) |

## No warranty

The software is provided "as is", without warranty or liability, as sections 7 and 8 of the
Apache License say. It changes how a mains-wired device behaves; you use it at your own risk.

## Rights holders

If you hold rights in something here, including Brilliant NextGen, and believe this project
infringes them, please [open an issue](https://github.com/TeeHutchens/brilliant-panel-ha/issues)
or contact the maintainer through GitHub. It will be looked at promptly, and anything that
shouldn't be here will be removed.
