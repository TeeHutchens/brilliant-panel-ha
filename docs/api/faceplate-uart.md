# Faceplate UART protocol (motion, temperature, LED)

Observed on the hallway panel, 2026-12-20, by tracing Brilliant's `faceplate_peripheral` service
(`strace -p <pid> -e trace=read,write -xx`) while idle, then for 90 s while someone used both
slider strips, walked away and came back. Everything here comes from traffic on the wire.

## Link

| | |
|---|---|
| Port | `/dev/faceplate_uart` → `/dev/ttymxc0` |
| Settings | 57600 baud |
| Owner today | Brilliant's `faceplate_peripheral` uWSGI service |

## Framing

The same as the gangbox ([gangbox-uart.md](gangbox-uart.md)): ASCII request ending in `\r`; the
reply echoes `# CMD: '<request>'\r\n`, then one result line ending in `\r\n`. These commands take
no channel argument.

## Commands seen

| Request | Reply seen | Meaning |
|---|---|---|
| `gmot` | `<score> <raw>` | Motion. `score` 0–100: 100 while someone moves in front of the panel, decaying to 1–2 within ~10 s of an empty room. `raw` is a PIR reading centred near 520 that swings 0–1023 during movement |
| `gtmp` | `329 349` | Coldest and hottest faceplate temperature in tenths of °C (matches the bus's `coldest/hottest_internal_temperature`) |
| `gled` | `0` | LED state |

Brilliant polls `gmot` about twice a second, and `gtmp` and `gled` every few seconds.
No unsolicited lines arrived: the faceplate only answers.

## What is not on this port

- **Slider strips:** the kernel exposes them as the `brilliant_captouch` input device
  (`/sys/class/input/input1`), and our own `kiosk/slider_worker.py` already reads them; Brilliant's
  services are not involved. Touch is the Synaptics device on `/dev/input/event0`, also read
  directly.
- **Light sensor:** `glux` exists but returns 0 on these faceplates (see
  `hardware-and-services.md`); Brilliant leaves it off.

## For our driver

- Screen wake on motion is Brilliant's decision today (the kiosk watches it through the shadow
  backlight files). Our driver takes it over: wake when `score` crosses a threshold (calibration
  knob; 100 vs 1–2 gives plenty of margin), sleep after a timeout.
- Writes to the faceplate (for example setting the LED) were not seen; find them before needing
  them.
