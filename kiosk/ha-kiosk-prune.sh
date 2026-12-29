#!/bin/sh
# ha-kiosk-prune: keep Brilliant's unused services off (opt-in: BRILLIANT_PRUNE=1 in kiosk.env).
#
# Brilliant's message_bus writes one uWSGI ini per service into PROC_DIR (tmpfs) and its emperor runs
# whatever is there; removing an ini stops that service. message_bus rewrites the third-party
# integration inis whenever it re-checks its config, so ha-kiosk-prune.path runs this script on every
# change to PROC_DIR. To undo: disable ha-kiosk-prune.path and restart message_bus.
#
# SERVICES was tested on a two-gang panel (2026-12-20): with all of them off, the wired loads, slider
# strips, touch, motion, the mesh switches and brilliant-mqtt kept working, and available memory went
# from about 210 MB to about 420 MB. Kept on purpose: message_bus, hardware, faceplate_peripheral,
# gangbox_peripherals, brilliant_virtual_device_peripherals (hosts the mesh switches), execution
# (slider bindings), config_peripherals, object_store_peripheral, wifi, zygote.
#
# Brilliant's analytics service also collects the error reports every other service writes to
# ERROR_DIR (tmpfs). Without it they pile up until /run is full (5 days, 2026-12-25), which empties
# the screensaver's photo list, so ha-kiosk-prune.timer runs this script hourly to delete old ones.
#
# Fail-safe: always exits 0, so a boot-time problem can never turn into a crash loop.

PROC_DIR=/var/run/brilliant/processes
ERROR_DIR=/var/run/brilliant/errors
ERROR_KEEP_MINS=60
SERVICES="voice analytics art homekit control_notification monitor discovery_peripheral bootstrap
sonos_peripherals nest_peripherals hue_bridge_peripherals lifx_peripherals shelly_peripherals
smartthings_peripherals somfy_peripherals qolsys_peripherals wemo_peripherals bluesound_peripherals
hunter_douglas_peripherals"

for s in $SERVICES; do
    f="$PROC_DIR/$s.ini"
    if [ -e "$f" ] && rm -f "$f"; then
        logger -t ha-kiosk-prune "stopped Brilliant service $s" 2>/dev/null
    fi
done
# Dot files are reports still being written.
find "$ERROR_DIR" -type f ! -name '.*' -mmin +"$ERROR_KEEP_MINS" -exec rm -f {} + 2>/dev/null
exit 0
