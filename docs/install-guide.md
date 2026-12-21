# Install and update, in pictures

The [Install](../README.md#from-home-assistant-no-computer) steps, as they look in Home Assistant
2026.12. Everything happens in Home Assistant; you don't need a computer. Taken on a real install while
updating from v2026.12.1 to v2026.12.3.

**Before you start:** turn on the panel's **Root SSH Login** in its *Advanced Settings*
([manual](MANUAL.md#21-turn-on-ssh-on-the-panel)), and have
[brilliant-mqtt](https://github.com/joyfulhouse/brilliant-mqtt) set up for your switches.

> [!IMPORTANT]
> **Give the panel and Home Assistant fixed IP addresses** (a DHCP reservation in your router).
> Home Assistant reaches the panel only at the address you enter when adding it, and the panel
> reaches Home Assistant only at the address you give it. If your router hands either one a new
> address, they lose each other: the panel's entities go unavailable and its screen can't reach
> Home Assistant. Then fix the panel's address with *Settings → Devices & services → Brilliant
> Kiosk → ⋮ → Reconfigure*.

## Install

**1. Add the repository.** *Settings → Marketplace → Add from link*, then enter
`https://github.com/TeeHutchens/brilliant-panel-ha` and press **Add**.

![The Add from a GitHub link dialog with the repository address entered](images/guide/1-add-from-link.jpg)

**2. Install Brilliant Panel HA.** Open it in the Marketplace list, press **Install** (this button
reads **Update** once it's installed, as here), then **Restart Home Assistant**.

![The Brilliant Panel HA page in the Marketplace](images/guide/2-repository-page.jpg)

**3. Add the panel.** *Settings → Devices & services → Add integration → Brilliant Panel HA*. Enter
the panel's IP address, `root` and its root password, then confirm the panel's key when asked.
Leave **Install the kiosk now** ticked and give it your Home Assistant's address and a long-lived
access token (your profile → *Security*).

![The Connect to a Brilliant panel form](images/guide/3-connect-panel.jpg)

**4. Check it.** The panel restarts into the new screen within a minute. Its device page shows
the kiosk's firmware, and *Connected via* links to brilliant-mqtt's device for the same panel.

![The panel's device page, connected via its brilliant-mqtt device](images/guide/4-device-connected-via.jpg)

Then give the panel its dashboard: step 4 of [Install](../README.md#from-home-assistant-no-computer).

## Update

There are two updates, always in this order: **the integration first, then the kiosk.** Each
release of the integration knows the checksum of its own kiosk, so it can only install a kiosk
it has checked.

**1. The integration.** When a new version is out, the Marketplace offers it (*Settings →
Updates*, or the Brilliant Panel HA page in the Marketplace as in step 2 above). If it isn't listed
yet, open the Brilliant Panel HA page and choose **⋮ → Refresh information**. Press **Update**, read
the notes, then **Restart Home Assistant**.

**2. The kiosk on each panel.** After the restart, *Settings → Updates* lists each panel's
**Kiosk** update.

![The Updates page listing the Hallway Panel's kiosk update](images/guide/5-updates-page.jpg)

Open it to see what's new, then press **Update**.

![The Kiosk update dialog, v2026.12.1 to v2026.12.3, with its release notes](images/guide/6-kiosk-update.jpg)

It shows a progress bar while it installs. The panel's screen restarts for about 30 seconds.
If the panel doesn't come back up and reconnect within a minute, it goes back to the version it
had.

![The Kiosk update installing](images/guide/7-kiosk-installing.jpg)

**3. Check it.** The panel is back on your dashboard, and its device page shows the new firmware.

![The panel's home screen after the update](images/guide/8-panel-after-update.jpg)
