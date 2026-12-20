# Gangbox UART protocol (wired load: relay + dimmer)

Observed on the hallway panel, 2026-12-20, by tracing Brilliant's `gangbox_peripherals` service
(`strace -p <pid> -e trace=read,write -xx`) while switching the panel's own load from the bus.
Everything here comes from traffic on the wire; nothing is taken from Brilliant's code.

## Link

| | |
|---|---|
| Port | `/dev/gangbox_uart0` → `/dev/ttymxc1` (a second gangbox would be `/dev/gangbox_uart1` → `/dev/ttymxc4`) |
| Settings | 57600 baud (8N1 assumed; only the speed was read) |
| Owner today | Brilliant's `gangbox_peripherals` uWSGI service; only one process may hold the port |

## Framing

- Request: ASCII `<verb> <channel> [<value>]` ending in `\r`.
- Reply: the gangbox echoes the request as `# CMD: '<request>'\r\n`, then one result line ending
  in `\r\n`. Replies arrive about 10–20 ms after the request.
- Set commands answer `ok <value>`; `test` answers `ok`.
- One gangbox board serves both gangs of this two-gang panel: channel `0` is gang 1, "Hallway
  Overhead" (dimmer); channel `1` is gang 2, "Stairs Light" (relay only, `dimmable = 0`).
  Both have `multi_way = 1`.

## Commands seen

| Request | Reply seen | Meaning (from when it was sent) |
|---|---|---|
| `sout 0 0` | `ok 0` | Output **on** (sent when `on` went to 1) |
| `sout 0 1` | `ok 1` | Output **off** (sent when `on` went to 0). Note 0 = on |
| `sdim 0 <n>` | `ok <n>` | Dim level, raw 0–1000 |
| `test` | `ok` | Sent twice right after switching off; purpose unknown (liveness?) |
| `gout 0` | `0` / `1` | Read output state (same sense as `sout`) |
| `gdim 0` | `395` | Read dim level |
| `gpwr 0` | `702 11 7` | Power reading, three numbers; meaning not yet known |
| `gsaf 0` | `1` | Read "is safe" (matches the bus variable `is_safe`) |
| `gczc 0` | `0` | Read current zero-cross (matches `current_zero_cross`) |

## Startup (captured 2026-12-20 by restarting Brilliant's service under strace)

1. Opens `ttymxc0`-style ports in raw mode at 57600 (`TCSETS` with `-opost -isig -icanon -echo`),
   raises DTR and RTS, flushes input, and sends `test` to each candidate port. It opened three; the
   one that answers is the gangbox. It never sets `TIOCEXCL`.
2. Identifies the board:

| Request | Reply seen | Meaning |
|---|---|---|
| `gapi` | `6` | Protocol/API version |
| `idnt` | `0 2 2 0000018c…` | Identity; the last field is the gangbox `ulid` on the bus. Sent several times |
| `gver` | `044288f26` | Firmware version (git hash) |
| `gnum` | `2` | Number of channels |

3. Reads each channel's settings back: `gtmp <ch>` (temperature ×10, `323` = 32.3 °C), `gref`
   (`0`, matches `voltage_references`), `gsaf`, `gczc`, `gmag <ch>` (`50`, matches
   `magnetic_threshold`), `gout`, `gdim`, `gedg <ch>` (`1`, matches `dimming_edge`), `gpwr`.
4. Starts the normal poll loop.

**Startup sends no write at all** (225 commands, all reads): the gangbox keeps its own
configuration, and a restart of the controlling service does not touch either load. Our driver
reads these at start; it never needs to push settings.

## No watchdog

With Brilliant's service frozen (`SIGSTOP`) for 60 s and the hallway load on, direct reads at
0, 20, 40 and 58 s returned the same `gout 0` = 0 (on), `gdim 0` = 1000 and `gsaf` = 1. The board
holds its outputs when nobody polls, so a driver restart leaves the lights as they are.

## Behaviour Brilliant adds on top

- **Polling:** about every 0.5 s it cycles `gsaf`, `gczc`, `gout`, `gpwr`, `gdim` on both
  channels, with an extra `gpwr` in between.
- **Ramps:** a brightness change is sent as steps of roughly 25–30 raw units, about 60–170 ms
  apart (the bus's `dim_smoothing_config`), not one jump.
- **Switching on:** step `sdim` up from below the target, `sout 0 0`, then finish the ramp.
- **Switching off:** ramp `sdim` down, `sout 0 1`, `test` twice, then `sdim` back to the stored
  level, so the next switch-on starts from it.
- **Level mapping:** bus `intensity` 122 gave raw 395. Bus `minimum_dim_level` is 200 and
  `maximum_dim_level` 1000, with `brightness_curve` 0. The curve from intensity to raw is not
  worked out yet.

In the capture, the ramp from raw 550 back down to 429, about 3 s after `intensity=500`, was not
the gangbox: it was HA's time-of-day automation (`kitchen_lights_brightness_schedule`, which also
covers this light), firing on the light going `on` and correcting it to the night target.

## Open questions

- `gout 1` reads `0` while the bus says the stairs gang is off; `0` means on for channel 0. Work
  out what `gout` means for a multi-way relay channel before driving channel 1.
- Brilliant ties the stairs circuit to the Stairs mesh switch (the right strip's `slider_config:1`
  targets that mesh device); that link moves to HA or our mesh controller at cutover.
- After the service restart Brilliant's stored `intensity` for the hallway went from 122 to 200;
  find out where it gets that value at startup.
- What `gpwr`'s three numbers are (watts ×10? voltage? current?).
- The intensity → raw curve (needs a few more points).
