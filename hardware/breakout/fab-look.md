# The breakout board: what to look at once before fab

Compiled by task R13 (2026-12-02, completed 2026-12-03) from the routing tasks' ledger
(`.superpowers/sdd/2026-11-22-breakout-routing/progress.md`, every "FAB-LOOK LIST" line), the
plan's "Notes from R…" blocks, and R13's own work. Each item is legal: DRC passes it, and the
judge passes or does not check it. It is listed because a person should see it before the
board is ordered, and decide. **Nothing here signs the board off; that is the user's call.**

Coordinates are the board's, mm, x right, y down (`placement.md` §1). "F", "In1", "In2", "B"
are F.Cu, In1.Cu (the grounds, L2), In2.Cu (the rails, L3) and B.Cu.

## 1. Assembly and fabrication

| # | Where | What | Why it is listed | Source |
|---|---|---|---|---|
| A1 | `U3`, `U4` pad 9 | four 0.3 mm vias under each exposed pad, under the footprint's paste openings | at assembly they need tenting, plugging or fill, or the paste printed over them wicks through (TI's land-pattern note). The back side is tented (`setup.tenting back yes`) | R6 (Notes from R6) |
| A2 | `L1`, `U63` (x 147, y 158) | P-9's DGND return runs under `L1` between `L1.1` (+5V) and `L1.2` (`U63_VIN`), 0.25 mm from each pad | `pad_to_mask_clearance` is 0: a solder bridge at hand assembly shorts either node to DGND | R5 review, minor 2 |
| A3 | `J7`, solder side | `BARCODE_BUF` on B.Cu between J7's through-hole pins, about 0.25 mm from their pads | look at it if J7 is hand- or wave-soldered | Notes from R7 |
| A4 | the whole board | the committed fills are the driver's (`board_io.fill_zones`, one zone at a time, priority first). Pressing Refill in pcbnew, or any `--refill-zones` run, rewrites them (DGND gains about 3 mm² of slivers) | DRC is clean either way, but the board is then not what the driver wrote, and `route_breakout.py` refuses it | R4 note (progress.md) |
| A5 | the gerber step | island removal is "always" on every pour: the fill slivers under 5 mm² (+5V 7, +3V3 5, Notes from R12) and the pockets (Notes from R10) are deleted, not filled | a fab house that refills or re-islands may treat them differently | Notes from R10, R12 |

## 2. Silkscreen

| # | Where | What | Source |
|---|---|---|---|
| S1 | `C14` (143.15, 180.4) | its reference text is 3.0 mm north of the part, above `NT4`'s pad 1: R13's search found no free place nearer than 3.8 mm | R6; R13 (`placement.md` §7, "The silkscreen pass") |
| S2 | the mux bank `U38` to `U52` | each mux's text is 1.46 mm from its own courtyard and 0.53 mm from its bypass capacitor's (`C87`, `C91`, ...): read them against the bank's column order | R13's silkscreen audit |
| S3 | drills | no text-exclusion disc round a drill (the generator checks text boxes against courtyards and the mounting holes' washers only) | R0 review, M-4 |
| S4 | the twelve straddlers | DRC's 24 `silk_edge_clearance`: each straddler's own outline crosses its slot (B-21 accepts them) | `placement.md` §9 |

R13 moved C25's, J4's, R101's and R142's texts out of the washer circles, put R70's and R71's
each under its own part, and added M-20's three port labels (`placement.md` §7).

## 3. Zero-margin and near-zero-margin copper (DRC passes each)

| # | Where | Gap | Source |
|---|---|---|---|
| Z1 | the mux bus A0/A1 pairs, in the 1.0 mm gaps between the muxes | exactly 0.200 mm to each other and to both muxes' pads | Notes from R8 |
| Z2 | 8 F.Cu `A_EYE_LX` stubs to `A_EYE_LY` vias | exactly 0.200 mm | Notes from R10 |
| Z3 | the bank's gap vias | 0.2019 mm from the SMD pads either side | Notes from R10 |
| Z4 | the comparator corridor (three 0.25 mm tracks, by `ACC_TRIG`'s corner and `A_MISC1`'s via) | 0.2005 mm | Notes from R11 |
| Z5 | `U55`'s internal 0.2 mm gaps: pin 7's 0.15 mm neck between pin 8's via and pin 6's pad (S-5's allowance inside the courtyard) | 0.15 / 0.2 mm | Notes from R11 |
| Z6 | the USB pair at `NT3` | 0.25 mm | Notes from R11 |
| Z7 | `ACCESIO_SHELL` on F.Cu along the edge north of `J19` (y 8.35), inside J19's body outline | 0.6 mm or more from the second row | Notes from R9 |
| Z8 | the eye inputs' up-vias at y 13.8 | 0.616 mm from J19's first-row ground pins (N-13 holds) | Notes from R9 |

## 4. Analog exposures (by eye; no tool checks them)

| # | Where | What | Source |
|---|---|---|---|
| E1 | `D29.3`, `D30.3` | 0.655 mm, copper to copper, from their own pads 1 (-12V) and 2 (+12V): the clamp diodes' footprint | Notes from R9 (K-12) |
| E2 | `R38.2` (PD1's summing junction) to `U22.4` (-12V) | 0.844 mm pad to pad, unguarded; N-13 leaves no room for a guard | Notes from R9 |
| E3 | the ~11 mm junction runs from `R34`/`D29` and `R36`/`D30` to the feedback groups | every guard gap under N-13's 1.45 mm; nearest rail copper 1.0 mm or more | Notes from R9 |
| E4 | `A_PD2_CLAMP` between `R41`'s pads | 0.25 mm from `R41.1`/`C50.1` (`A_PD2_RAWOUT`), 0.21 mm from `R41.2` (`A_PD2`); with PD1's `C49.1` at 0.216 mm | Notes from R9; R9 minor |
| E5 | K-15, the centre-and-shield pairs | most are broadside (shield on B.Cu under the F.Cu centre, two planes between), 44 to 89 % of each shield within 1.6 mm of its centre; only the MISC pairs run side by side for about half their length | Notes from R9 |
| E6 | `PD2_COMP_FB` (U54's hysteresis node, about 10 kΩ) | 26.4 mm; 12.7 mm within 1.0 mm of `PD1_COMP` (full swing), 8.8 mm at 0.3 mm or less from `ACC_TRIG_THR`, 6.5 mm at 0.3 mm or less from `PD1_COMP_FB`. A `PD1_COMP` edge couples a few to about 20 mV against about 33 mV of hysteresis (the reviewer's estimate) | Notes from R11 |
| E7 | the -12V bypass pads of the bank | each reaches -12V by a via and a 3.8 to 5.4 mm B.Cu riser to a strip via (the pad's own pin's path is pin 27's In1 branch) | R10 ruling, -12V risers |
| E8 | K-3, the barcode family's reference plane | `BARCODE_BUF` crosses the In2.Cu +5V/+3V3 split twice (y 145.4 and 150.1) over a 4.5 mm +3V3 neck; `BARCODE_PI` has 15.4 mm of its 31.9 mm of B.Cu over no plane (x 105.6-107.5, 90.9-94.6). K-3 is undecided (Open question 2) | Notes from R7, R12 |

## 5. The planes

Necks are the judge's erosion (`plane_necks`): a piece of 5 mm² or more that splits off at a
width w hangs on the rest by a neck narrower than w.

| # | Where | Neck | What it feeds | Source |
|---|---|---|---|---|
| P1 | -12V at `C114.2`'s north site, (229.1, 148.4) to `MUX8_A2`'s via (230.7, 146.0) | 1.90 mm | the strip's west part: the muxes' pin-27 branches and -12V bypass pads, a few mA | R10 ruling |
| P2 | AGND at `C99.2`'s south site, U44's body (x 198-203.7, y 153-162, 14.6 mm²) | 1.70 mm | one mux, a few mA | R10 ruling |
| P3 | +12V at the same two vias | 1.70 mm | one of the links between the +12V source side and the front ends; tens of mA | R10 ruling |
| P4 | the pockets under 5 mm²: `U38`'s south-west corner (AGND 0.88, +12V 1.56), and the seven pin-1-site pieces of AGND (1.06) | n/a | nothing between regions; a fab house may prefer them removed by island settings | R10 ruling (pockets) |

R13's own necks are in §6.

## 6. Task R13 (stages 12 and 13)

| # | Where | What | Why it is listed |
|---|---|---|---|
| R0 | `C75`, `U32`'s -12V bypass, (260.75, 207.25) | nudged 1.0 mm west (the controller's ruling): pad 1 is now 4.15 mm from `U32` pin 11 centre to centre (3.36 before), 2.84 mm copper to copper (1.91 before), about 0.8 mm farther | a bypass capacitor farther from its pin; where it was, only one of its pads could reach its plane |
| R1 | the fan pair, inlet to the left edge | `FAN_RTN` does not run beside `FAN_12V` through the buffers' field: between the inlet and their diagonals the two are up to 10.65 mm apart (at (100.1, 33.75)), and the loop between their legs is about 622 mm². `FAN_12V` 214.3 mm, 10 vias; `FAN_RTN` 256.5 mm, 16 vias (6.51 mm of it the In2.Cu hop). Both 0.8 mm (N-3), both at x < 169 (G-24) | accepted as G-24 reads (the controller's ruling): a dedicated pair, never over AGND. Fan noise couples into a loop this size; the fans' current is about 240 mA |
| R2 | the pair across the camera-sync lanes, x 49.9 to 69.4, y 45.4 to 65.0 | 10 crossings (each fan net over `CAM_SYNC_BEH1` to `BEH4` and `CAM_SYNC_EYE`), each at 90.0°, the pair on F.Cu over the lanes on B.Cu with In1 and In2 between, on the lanes' north-west runs | the user's decision (2026-11-29): the headers stay, the pair crosses square. `floorplan.md`'s "barcode strip" (x 75 to 110, y 80 to 150) is not crossed |
| R3 | `FAN_RTN`'s In2.Cu hop, x 160.5-162, y 89.5-97 (`FAN_RTN_IN2_AREA`) | 1.0 mm on In2.Cu, 6.51 mm, inside the +3V3 pour of the DGND region, one via each end | N-3's curve gives 0.78 mm inner at F1's 1.0 A trip in 35 µm copper: 0.22 mm of margin. **2026-12-05:** JLCPCB's finished 1 oz inner copper is 0.030 mm (S-3), where the curve gives 0.91 mm: 0.09 mm of margin. **Accepted** (the controller's ruling of 2026-12-05, fab fix round 1): it still meets N-3, at ΔT 10 °C against F1's 1.0 A trip; the fans draw about 240 mA |
| R4 | the corner under `U11`/`U73` (x 83-97, y 159-168) | stage 11's negotiated corner (task R13-corner) re-laid `RHS_STIM_OUT`, `RWD_CMD_INTAN_BUF`, `RWD_DLVR` and `RWD_DLVR_INTAN_BUF` there. Least gaps, measured by the corner's review: 0.218 mm (`RWD_CMD_INTAN_BUF` to `STIM_TRIG_INTAN_BUF`'s via), 0.236 mm (`C154.2`'s via to `RWD_DLVR_INTAN_BUF`, B.Cu), 0.242 mm (`R113.1`'s 0.4 mm route to `C154.2`'s via, on the diagonal leg), 0.65 mm (`C154.2`'s via to `PD2_COMP_TPC`, N-13's 0.6) | DRC passes each; all within 0.05 mm of their limits |
| R5 | `R113.1`, `R116.1`, `R119.1` (`PD1_COMP`'s, `PD2_COMP`'s and the next pull-up's +3V3 pads) | `R113.1` reaches +3V3 only through `R116.1`'s pad (its 0.4 mm route ends there), and `R116.1` only by F.Cu to a via at (94.4, 160.3) and B.Cu north along x 95.05 to `R119.1`'s way, which reaches the plane by a via at (88.6, 149.5): three pull-ups on one 0.4 mm chain, 3 vias, about 25 mm | +3V3's In2.Cu fill ends at y 150 here (In2.Cu under the corner is +5V). Pull-up currents are 1.5 mA at most each. History: an S-5/N-6 exception (0.15 mm DRC rule areas for `R113.1`'s +3V3 branch) was made in 3439158 and dropped in ba62e83, once stage 11's corner gave `R113.1` a 0.4 mm way; no track on the board is under S-5 or N-6 (routing-brief §6; `test_s5_n6_hold_with_no_exception`) |
| R6 | `U6.19`/`U6.20`, `U8.20`, `U9.20`, `U10.20`, `U11.19` | five of stage 11's held ways are not laid as held (`s12_rails_fan.REPLACED`): `U6.20`'s site walled `U6.19` (laid to (110.8, 37.95), `U6.19` to (111.5, 35.95)); the driver pairs' pin-20 +5V stubs, drawn for 0.2 mm, stand 0.15 mm from pin 19's DGND via at N-6's 0.4 mm (laid 0.075 mm further south, 0.225 mm); `U11.19`'s site via was 0.48 mm from `U11.18` (`PD1_COMP_TPC`, N-13's 0.6 mm; laid 0.3 mm further west, 0.695 mm) | each the same pad and plane, by a way DRC passes; the held ways were never tried at their laid width |
| R7 | the necks under 2.0 mm (table below) | accepted under the controller's neck ruling (2026-12-02): forced necks down to 1.4 mm, each listed with what it feeds; none on G-8's path to `NT1`, and the main +5V path at `U1`/`D3` kept above 2.0 | a plane neck carries less current than the 2.0 mm floor assumed; each piece's own load is a few mA, or none |

**The necks under 2.5 mm on the finished board** (the judge's erosion, `plane_necks`, 0.1 mm
steps; a piece that splits off at w hangs on a neck narrower than w, and wider than w less
0.1 mm; pieces under 5 mm² are not counted). Stage 12's log lists every split.

| Plane | Where (piece's box, x0, y0, x1, y1) | Splits at | mm² | Its pads (what it feeds) | Status |
|---|---|---|---|---|---|
| +12V | the source side, `D1`/`TP1` and the mux bank (171.4, 1.4, 242.9, 162.9), off the rest at `C99.2`'s south site | 1.7 | 7942 | `D1.1`, `TP1.1`, `C1`/`C2`, the muxes' and bank caps' pins; the front ends `U16`-`U30` and the NI buffers are on the other side, fed through this neck (R10 review, I-4) | accepted, R10 (§5 P3) |
| +12V | seven mux pin-18 pieces (x 177.8-231.9, y 151.0-158.7) | 2.5 | 11.6 each | `U40.18`-`U52.18` and `C90.1`-`C114.1` | 2.0-2.5 |
| -12V | the strip's west part (177.0, 144.0, 229.8, 148.6) | 1.9 | 177.5 | no -12V pad (the pin-27 branches reach it on In1) | accepted, R10 (§5 P1) |
| -12V | the front ends' strip (273.5, 33.0, 417.1, 42.8) | 2.5 | 904 | the front ends' -12V pins (`U22.4` to `U30`, `U23.11`) and their bypass capacitors (`C37.1` to `C71.1`) | 2.0-2.5 |
| -12V | by `U32` (264.6, 201.3, 295.8, 210.3) | 2.5 | 206 | `U32.11`, `U33.11`, `U34.11`, `C77.1`, `C79.1` | 2.0-2.5 |
| -12V | the strip's halves (177.3-229.1, y 144.3-148.3) | 2.5 | 64, 75 | none | 2.0-2.5 |
| AGND | `U44`'s body (198.0, 153.0, 203.7, 162.0) | 1.7 | 14.7 | `U44.12`, one mux | accepted, R10 (§5 P2) |
| +3V3 | U5's and U6's strip (86.9, 34.9, 110.6, 39.1) | 1.8 | 70.1 | `C22.1`, `U5.20`, `U6.20` | forced: `U6.19`'s only DGND via |
| +3V3 | east of the buffers (128.4, 35.3, 168.3, 93.8) | 2.5 | 531 | `U1.2` (the regulator's output), `U7.20`, `U14.20`, `C7.1`, `C24.1`, `C32.1`, `R121.1` | 2.0-2.5 |
| +3V3 | the strip south of the U9 pair (87.3-152.0, y 146.8-148.8), the U6 strip's east end (113.1, 35.3, 126.8, 38.8) | 2.5 | 27-83 | none | 2.0-2.5 |
| +5V | east of `U15`, round `U74` (111.1, 84.2, 124.9, 93.0), and a tongue (118.4, 81.2, 123.4, 83.7) | 1.7 | 53.2, 5.0 | none: a dead end of the plane | forced: `U74`'s and `U15`'s own DGND pins' vias and stage 11's held pair sites |
| +5V | between the TPC lanes' tops and `J7.1` (115.0, 98.4, 118.3, 102.6) | 1.7 | 8.0 | none | forced: `R220.1`'s +3V3 way (its only one) |
| +5V | `U6`'s north, under its clamp diodes' ends (118.4, 22.0, 126.9, 32.8), (107.7, 27.1, 117.9, 32.8), (114.9, 23.2, 119.4, 26.7) | 1.9, 2.0, 2.0 | 31, 15, 7 | `D7.2`, `D11.2`, `D13.2`; `D10.2`; `D6.2` (no standing current) | forced: the clamps' DGND vias |
| +5V | at `U1`/`D3`, the inlet's (145.3, 83.9, 157.0, 96.0) | 2.5 | 75.5 | `D3.1`, `U1.3`, `C5.1`, `C6.1`, `R194.1`, `TP3.1`: G-8's main path, 615 mA | above 2.0, the ruling's verification (`D42.1`'s via held out of it, `NECK_KEEPS`); N-3's inner width at twice 615 mA is 1.04 mm |
| +5V | west of `U1` (136.3, 84.0, 145.3, 92.5); round `U74` (114.1, 85.8, 124.1, 92.5); by `J7.1` (104.8, 99.2, 108.0, 102.8) | 2.5 | 41, 21, 7 | none | 2.0-2.5 |
| +5V | the LED canyon: (73.3, 157.4, 78.9, 167.4), (73.3, 131.5, 77.2, 140.8), (73.3, 111.1, 77.3, 117.5) | 2.5 | 15.6, 7.7, 6.4 | `R158.1`, `R160.1`, `R162.1`; `R138.1`; `R122.1` (LED resistors, about 13 mA each) | 2.0-2.5 |
| +5V | `U6`'s north, smaller pieces (x 111.7-126.3, y 22.4-31.9) | 2.5 | 6-10 | `D10.2`, `D11.2`, `D13.2` | 2.0-2.5 |
| DGND | the LED canyon by U56/U57 (72.8, 106.0, 77.7, 117.5) | 1.6 | 16.4 | none | forced: the LED resistors' +5V vias (`CANYON_OPEN`) between stage 11's via columns |
| DGND | the canyon by U58/U59 (73.0, 118.1, 77.3, 133.4) | 1.9 | 15.2 | none | forced, as above |
| DGND | the canyon south of it (74.6, 133.9, 78.6, 137.3) | 1.8 | 5.0 | none | forced, as above |
| DGND | east of `U15` (114.1, 81.3, 124.1, 92.5) | 2.5 | 61.1 | `U74.5`-`.10`, `U15.19`, `D43.1` | 2.0-2.5 |
| DGND | under J3's escape field (115.5, 12.7, 119.3, 16.1); by `J7.1` (104.8, 99.2, 109.3, 102.8); by `U11` (112.5, 159.4, 116.7, 161.8) | 2.5 | 7.4, 7.3, 5.1 | none | 2.0-2.5 |
| INTAN_GND, NI_GND, NI_5V, ISO_P12, ISO_N12, ISO_5V | | none under 2.5 | | | |

No DGND piece that splits off at 2.0 mm or less lies at the star or holds a DGND pad or via
(G-8: a dead end of the plane, which no return current crosses), and nothing splits at 1.4 mm
or less. Each accepted and forced piece is held to the width in its row: stage 12's
`ACCEPTED_NECKS` and `FORCED_NECKS` record it, and `neck_faults` refuses the piece if it
splits off narrower, or, for R10's three, if it meets the rest anywhere but at its ruled site
(`plane_necks`' joins).

## 7. Fab preparation (2026-12-05)

JLCPCB, 1.6 mm, 1 oz copper on all four layers, ENIG: the user's decisions of 2026-12-05
(`constraints.md` S-3). The DFM check is `fab/README.md` §4; these are what it leaves for a
person.

| # | Where | What | Why it is listed |
|---|---|---|---|
| F1 | the quote form | **inner copper weight 1 oz**, which is not JLCPCB's default (0.5 oz) | every inner-layer current figure assumes it |
| F2 | the inner layers | JLCPCB's finished 1 oz inner copper is 0.030 mm, not the 35 µm `constraints.md` §4 used: N-3's inner width at 1.0 A is 0.91 mm (R3 above keeps 0.09 mm), N-10's 41 mΩ about 71 squares, not 83 | a margin the routing tasks did not see. `FAN_RTN`'s 0.09 mm is **accepted** (R3): it meets N-3 |
| F3 | `J3` pads 1 and 46, `J7` pad 22 | **Fixed in fab fix round 1 (2026-12-05).** Each had a via 0.264 to 0.273 mm (hole to hole) from its own pad's hole, same net, under JLCPCB's 0.45 mm between pad holes. The three vias and their two In2.Cu stubs are gone (`pad_vias.py`, stages 10 and 11), and `J3.46`'s B.Cu track runs on into its pad; no via is now within 0.45 mm of a plated pad's hole (`test_export_fab.py`) | the one copper change of fab prep: look at the three pads' joins |
| F4 | the silkscreen | text 0.8 mm high (JLCPCB: 1.0 mm, "will be unidentifiable" below), **open for the user**. The footprint outlines, the library's 0.12 mm, are 0.15 since fab fix round 1 (the generator, as the text strokes), all but `J19`'s two side lines, which end 0.06 mm from the back edge: widened, they would cross it (two more `silk_edge_clearance`), and moved in, KiCad reports `J19` as no longer its library footprint, so they keep 0.12 | the text heights came from R13's silkscreen pass |
| F5 | the whole board | no fiducials and no rails; Standard assembly asks for both | JLCPCB can add them on rails |
| F6 | `C162`, `F4`, `U38`-`U52`, `C161`, `L1` | not in JLCPCB's library, or listed with no stock (`fab/README.md` §5) | they must be sourced before assembly |

