# Boards this recorder runs on

*Added 2026-12-06* (the user: "Yes, now"). `wl-sync record` runs on more than one
board. The pins it drives and captures are the same on every board. Only the **names**
of the edge pins differ, and each board's names are a profile in `wl_sync/pins.py`
(`BOARDS`).

| Board | `--board` | What it is |
|---|---|---|
| Breakout | `breakout` (the default) | The rig's breakout board, `hardware/breakout/`. The deployed unit runs it with no flag. |
| Kiosk | `kiosk` | wl-touchtrain's cage-side touchscreen kiosk: a CM5 on the official CM5 IO Board, under its "touchtrain carrier" (wl-touchtrain's decision of 2026-12-07; it replaced a Pi 5). Its map is wl-touchtrain's `docs/superpowers/specs/2026-12-06-wl-touchtrain-kiosk-design.md` §6.2. |

## What is fixed, and what a board names

Fixed on every board:

- event-code data on GPIO0–15 (`evt_d0`–`evt_d15`) and the strobe on GPIO16
  (`evt_strobe`). The PIO program reads `in pins, 16`;
- the barcode on GPIO17 (`barcode_out`);
- edge capture on GPIO20–27 (`EDGE_PINS`);
- GPIO18 and 19 are spare and uncaptured.

A profile names the edge pins, or leaves one unnamed. It can do nothing else.
`BoardProfile` refuses any profile that tries, when the profile is made; the built-in
profiles are made at import, so a broken one stops `wl-sync` before anything records.
It refuses a name on 18, 19 or off the bank, two names on one pin, a name given
twice, or a code, strobe or barcode name that is missing or moved.

| GPIO | breakout | kiosk |
|---|---|---|
| 20 | `pd1_comp` | `pd1_comp` |
| 21 | `pd2_comp` | *(unnamed)* |
| 22 | `rwd_cmd` | `rwd_cmd` |
| 23 | `rwd_dlvr` | `rwd_dlvr` |
| 24 | `stim_trig` | `lick` |
| 25 | `acc_trig` | `scale_drdy` |
| 26 | `cam_frame_eye` | *(unnamed)* |
| 27 | `cam_frame_beh` | `cam_frame_beh` |

On the kiosk carrier, 21 and 26 are unwired spares (wl-touchtrain, 2026-12-06).

**The kiosk still captures 21 and 26.** `EDGE_PINS` is the same on every board, so an
edge on either pin is recorded under its GPIO number, with no name. A stray wire is seen
rather than lost. The journal line after the start line says so: `board kiosk: GPIO21,
GPIO26 captured with no name`.

**But on the kiosk, 21 and 26 are captured and unwired.** The edge lines are requested
with no bias (`wl_sync/rp1/backend.py`, the edge capture's `LineSettings`), so these two
idle at the pad's power-on pull. The kiosk is the first board where captured lines are
known to float. Noise on them shows up as edges under GPIO21 and GPIO26.

**Kiosk bring-up check:** with the kiosk idle and nothing driving the carrier, record a
minute and count the edges on 21 and 26:

    grep -cE '^E,[0-9]+,(21|26),' <segment>

It should be zero. Edges there mean those lines are floating or picking up noise. Find
out why before trusting the kiosk's other edge lines.

**For the same reason, they are not spare.** `SPARE_PINS` is derived per profile as the
pins no name covers and edge capture does not hold. That is GPIO18 and 19 on both boards.
The bench's stamp-machine controls claim only a spare pin, and a captured pin belongs to
edge capture.

## How a log says which board wrote it

The header's `gpio_map` is the chosen profile's map. No header field was added. A
kiosk segment says `lick` and `scale_drdy` where a breakout segment says `stim_trig` and
`acc_trig`, and its map has no `pd2_comp` or `cam_frame_eye`. wl-preproc's
re-exported `SyncBoxLogHeader` is unchanged.

`python -m wl_sync.bench loopback` reads its input from the segment's own header (the
line named `pd1_comp`, GPIO20 on both boards) unless `--gpio` is given.
`wl_sync.service.frame_time_gpio(header.gpio_map)` gives a log's camera lines by name.

**A reader names an edge from its own segment's `header.gpio_map`, never from
`wl_sync.pins.GPIO_MAP`.** `GPIO_MAP` is the breakout's, and on a kiosk segment it would
call GPIO24 `stim_trig` and GPIO21 `pd2_comp`. wl-phantom's `wl_phantom/lines.py:47-48`
builds its edge names from `GPIO_MAP`. That is right while it grades the rig's breakout
box, and would mislabel a kiosk log. This is noted here, and wl-phantom is not changed.

## Choosing one

    wl-sync record --out <session root> --board kiosk ...

`--board` is refused, with exit 2, if it names a board `wl_sync/pins.py` does not
define. Leave it out on the rig: the default is the breakout, and
`deploy/wl-sync.service` needs no change.
