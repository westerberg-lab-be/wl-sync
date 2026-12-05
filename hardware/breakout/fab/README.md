# Breakout board: fabrication and assembly at JLCPCB

Plan Task 15, Step 3 (fab outputs), prepared 2026-12-05 on the user's decisions of that
day: **JLCPCB** makes and assembles the board (PCBWay only if JLCPCB cannot, or offers a
clearly better service), **1.6 mm, 1 oz copper on all four layers, ENIG**
(`constraints.md` S-3, Open question 8). The panel drawings (Steps 1 and 2) wait for the
cable coupon test-fit.

**Nothing here signs the board off, and nothing has been ordered.** The user's one look
before fab is `../fab-look.md`; uploading, quoting and ordering are the user's.

## 1. The quote form

Settings on JLCPCB's PCB quote form. Each is a selection on the form, not an order note.

| Setting | Value | |
|---|---|---|
| Base material | FR-4 | |
| Layers | 4 | |
| Dimensions | 430 × 240 mm | read from the Gerbers |
| PCB thickness | 1.6 mm | |
| Outer copper weight | 1 oz | the default |
| **Inner copper weight** | **1 oz** | **change from the default 0.5 oz.** JLCPCB: inner layers "0.5oz (default), 1oz, 2oz", "availability depends on total layers and overall thickness" ([copper weight](https://jlcpcb.com/help/article/jlcpcb-copper-weight), read 2026-12-05). Every inner-layer current figure in this repository rests on it (S-3). |
| Specify stack-up | JLC041611-7628 | JLCPCB's default ("No requirement") for 4 layers, 1.6 mm, 1 oz / 1 oz; the board file carries this build (§3) |
| Surface finish | ENIG | |
| Via covering | Tented | the board's own setting (`tenting front back`); see fab-look A1 for the `U3`/`U4` pad vias |
| Solder mask colour | the user's choice | every colour's mask bridge is met (§4, item 14) |
| Silkscreen | the user's choice of colour | |
| Board outline tolerance | regular (±0.2 mm) | the slots keep 0.50 mm of laminate (§4, item 11) |
| Quantity | the user's choice | |
| PCB assembly | Standard, top side | 504 SMD parts; nothing on the bottom |
| Edge rails / fiducials | see §5 | the board has neither; Standard assembly asks for both |

The assembly upload is `breakout-bom-jlc.csv` and `breakout-cpl-jlc.csv`; the PCB upload is
`breakout-gerber-jlc.zip`.

**Assembly size.** Standard PCBA takes a single board from 70 × 70 to 460 × 500 mm
([assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), read
2026-12-05), so 430 × 240 mm fits with the 430 mm side on the 460 mm axis. JLCPCB's pages
have disagreed on this limit (the controller's note of 2026-12-05): **confirm it on the
quote tool**, which states what it accepts once the Gerbers are uploaded. Rails added along
the two long edges make it 430 × 250 mm or so, still inside.

## 2. The files, and how to make them again

| File | What |
|---|---|
| `gerber/breakout-F_Cu.gtl`, `-In1_Cu.g1`, `-In2_Cu.g2`, `-B_Cu.gbl` | copper, L1 to L4 (S-1) |
| `gerber/breakout-F_Paste.gtp`, `-B_Paste.gbp` | paste (the bottom is empty) |
| `gerber/breakout-F_Silkscreen.gto`, `-B_Silkscreen.gbo` | silkscreen, mask subtracted |
| `gerber/breakout-F_Mask.gts`, `-B_Mask.gbs` | solder mask |
| `gerber/breakout-Edge_Cuts.gm1` | the outline and the two isolation slots (B-5) |
| `gerber/breakout-job.gbrjob` | the Gerber job file (it carries the stack-up) |
| `gerber/breakout-PTH.drl`, `-NPTH.drl` | Excellon, mm: plated holes, and unplated (`H1` to `H10`, the MDR68 bosses) |
| `gerber/breakout-PTH-drl_map.gbr`, `-NPTH-drl_map.gbr` | the drill maps |
| `breakout-gerber-jlc.zip` | the 16 files above, for the upload |
| `breakout-pos.csv` | KiCad's position file, every placed footprint, mm |
| `breakout-bom-jlc.csv` | JLCPCB's BOM: Comment, Designator, Footprint, LCSC Part # |
| `breakout-cpl-jlc.csv` | JLCPCB's CPL: Designator, Mid X, Mid Y, Layer, Rotation; only the BOM's parts |
| `breakout-sourcing-jlc.csv` | every part of the schematic, who places it and why |
| `jlc-parts.csv` | the hand-kept map from each part to its LCSC number and placement (input) |
| `sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json` | JLCPCB's stack-up data, as fetched (§3) |

All but the last two are written by one command, from the committed board and schematic:

```bash
python3 hardware/gen/export_fab.py
```

It needs `kicad-cli` (KiCad 10.0.5) and nothing else. The Gerbers follow JLCPCB's KiCad
guide ([Gerber and drill files in KiCad 8](https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-8),
read 2026-12-05): the inner layers included, Protel extensions, mask subtracted from
silkscreen, Excellon in mm with decimal zeros and absolute origin, alternate drill mode,
PTH and NPTH apart, a map. **One departure:** the guide asks to check zone fills before
plotting. This never refills: the fills are the routing driver's, and a refill rewrites
them (fab-look A4). The tools' write-time stamps are fixed, so the same board gives the
same bytes, and `tests/hardware/test_export_fab.py` fails when a committed output no longer
matches the board or the schematic. The BOM and CPL follow JLCPCB's
[KiCad BOM and centroid guide](https://jlcpcb.com/help/article/how-to-generate-the-bom-and-centroid-file-from-kicad)
(column names as above, mm).

The board itself is rebuilt by `hardware/gen/route_breakout.py build` (`../routing-brief.md`
§1); rebuild before exporting if the generator or a route file changed.

## 3. The stack-up

JLCPCB's build `JLC041611-7628`, which its stack-up choice offers as "No requirement" (the
default) for 4 layers, 1.6 mm, 1 oz outer and 1 oz inner. Figures from JLCPCB's
impedance-template service, the data behind its impedance calculator and stack-up picker
(`POST https://cart.jlcpcb.com/api/overseas-shop-cart/v1/shoppingCart/getImpedanceTemplateSettings`
with `{"stencilLayer":4,"stencilPly":1.6,"cuprumThickness":1,"insideCuprumThickness":1}`),
fetched 2026-12-05, kept in `sources/`:

| Layer | Material | mm |
|---|---|---|
| F.Cu (L1) | copper, 1 oz | 0.035 |
| | prepreg 7628 × 1 | 0.203 |
| In1.Cu (L2) | copper, 1 oz | **0.030** |
| | core, "1.1mm 1/1OZ with copper" | 1.03 |
| In2.Cu (L3) | copper, 1 oz | **0.030** |
| | prepreg 7628 × 1 | 0.203 |
| B.Cu (L4) | copper, 1 oz | 0.035 |
| | pressed thickness | 1.566 |

The 1 oz build is not the 0.5 oz one: the same query with 0.5 oz inner gives
`JLC04161H-7628`, prepreg 0.2104 and core 1.065 with 0.0152 mm inner copper. The board file
carries the 1 oz figures (`gen_breakout_pcb.py`, `STACKUP`), with ENIG as its finish. The
help page that names these structures
([standard laminated structures](https://jlcpcb.com/help/article/multi-layer-pcb-standard-laminated-structures))
gives them as images only; its copper table gives 1 oz inner as 1.2 mil finished, which is
the 0.030 mm above. ε_r 4.4 is JLCPCB's figure for 7628
([capabilities](https://jlcpcb.com/capabilities/pcb-capabilities)); it publishes none for
the core, and 4.4 is used for it too. Nothing is impedance-controlled.

**Inner copper is 0.030 mm finished, not 35 µm.** The inner-layer widths in
`constraints.md` §4 were computed at 35 µm; S-3 gives them again at 30 µm. The one inner
power track, `FAN_RTN`'s 1.0 mm In2.Cu hop, still clears N-3's 0.91 mm (0.78 mm at 35 µm);
N-10's 41 mΩ is about 71 squares of plane, not 83.

## 4. DFM against JLCPCB's published capabilities

JLCPCB's figures are from [PCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities)
unless another page is named, read 2026-12-05. The board's figures were measured on the
routed board: widths, drills, rings and text with pcbnew; clearances by KiCad DRC with
JLCPCB's figures as rules (a run with no violation of a rule shows the board meets it), and
again with tighter ones to find the least value.

| # | Item | JLCPCB | Board | |
|---|---|---|---|---|
| 1 | Size, 4-layer | 663 × 593 mm (FR4) | 430 × 240 mm | pass |
| 2 | Thickness | 1.6 mm ±10 % | 1.566 mm build | pass |
| 3 | Track width (1 oz, multilayer) | 0.09 mm | 0.15 F.Cu (S-5, inside `U55`, `U3`, `U4`); 0.20 B.Cu and In2.Cu; 0.40 In1.Cu | pass |
| 4 | Track space (1 oz, multilayer) | 0.09 mm | 0.15 (S-5, those three parts' own pads); 0.200 elsewhere (fab-look Z1) | pass |
| 5 | Pad to track; SMD pad to pad | 0.10; 0.15 mm | 0.15 at least; 0.15 (`U55` MSOP-10, `U3`/`U4` HVSSOP-8, their own pads) | pass, the pads at the limit |
| 6 | Via hole / diameter | 0.15 / 0.25 mm | 0.30 / 0.60 (all 2017 vias), ring 0.15 | pass |
| 7 | PTH annular ring, multilayer 1 oz | 0.20 recommended, 0.15 minimum | 0.25 least (`U62` pad 1) | pass |
| 8 | PTH drill | 0.15 to 6.3 mm | 0.85 to 3.2 mm (0.85, 0.89, 1.0, 1.3, 2.01, 3.2) | pass |
| 9 | NPTH | 0.50 mm least | 2.70 (`H1`, `H2`), 2.77 (MDR68 bosses), 3.20 (`H3` to `H10`); NPTH drill file apart | pass |
| 10 | Hole clearances: via hole to copper 0.2, PTH hole to track 0.28 (0.35 recommended), NPTH to track 0.2; inner layers: via hole 0.2, PTH hole 0.3 | | via hole 0.350; PTH hole 0.493; NPTH 2.05, on any layer, pours included | pass |
| 11 | Hole to hole: via 0.2, pad hole 0.45 mm | | vias: pass at 0.2. **Three via-to-pad-hole pairs at 0.264 to 0.273 mm**, each a via beside its own pad on the same net: `J3` pad 46 (`PD1_COMP_TPC`), `J3` pad 1 (`RHS_STIM_OUT_TPC`), `J7` pad 22 (`ACC_TRIG`) | **flag**: below the 0.45 pad figure; moving them is a copper change, not made (§6) |
| 12 | Copper to routed edge | 0.2 mm (V-cut 0.4); routing ±0.2 mm | 0.500 least (the optocouplers' pads at their 2.0 mm slots, B-11); 0.55 at `C162` (B-14); 0.54 at `U62`/`U63` | pass; 0.30 left at the worst tolerance |
| 13 | Non-plated slots | 1.0 mm least, ±0.2 mm; drawn on the outline layer | 1.5 (`C162`), 2.0 (optocouplers), 2.5 elsewhere, all on Edge.Cuts (`Edge_Cuts.gm1`); no plated slot, no oval hole | pass |
| 14 | Solder mask bridge | 0.10 mm (green, red, yellow, blue, purple), 0.13 (black, white) | least pad gap 0.15 with no mask expansion, so 0.15 | pass, any colour |
| 15 | Silkscreen text height | 1.0 mm ("less than 1.0 mm will be unidentifiable"); the brief's criterion 0.8 | 0.8 (580 texts), 1.0 (2) | pass at 0.8; **flag** against JLCPCB's 1.0 (§6) |
| 16 | Silkscreen line width | 0.15 mm | text strokes 0.15 (were 0.13 and 0.12: fixed in the generator); **footprint outlines 0.12 mm**, 1745 library graphics | text pass; **flag** the outlines (§6) |
| 17 | Pad to silkscreen | 0.15 mm | DRC at 0.15: no silk over an opening; the Gerbers subtract the mask from the silk as well | pass |
| 18 | Silk off the board | | 26 silk items cross an edge: the 24 straddler outlines B-21 accepts, and `J19`'s outline at the back edge | JLCPCB clips them |
| 19 | ENIG and fine pitch | ENIG offered on 4 layers; required only for 0.2 to 0.25 mm BGA pads and 0.1 mm vias | finest pitch 0.5 mm (`U55`), then 0.65 mm (TSSOP, HVSSOP); no BGA, no QFN | pass: ENIG's flat pads suit them |
| 20 | Assembly pitch, Standard PCBA | 0.35 mm least ([assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)) | 0.5 mm | pass |
| 21 | Inner copper | 0.5 / 1 / 2 oz, 0.5 default ([copper weight](https://jlcpcb.com/help/article/jlcpcb-copper-weight)) | 1 oz wanted | select it (§1) |

The DRC run with JLCPCB's figures as rules is `jlc-dfm.kicad_dru` (how to run it is in its
header), beside the board's own `breakout.kicad_dru`. On the committed board
it reports item 11's six entries (three pairs), item 18's 26, and one silkscreen-to-silkscreen
gap of 0.133 mm (`U2`'s outline to `C162`'s reference), and nothing else; before the stroke
fix it reported the text strokes of item 16. Item 16's outline widths and item 15's heights
were read with pcbnew.

## 5. Assembly: the BOM, the CPL and what JLCPCB does not place

`breakout-sourcing-jlc.csv` lists all 567 parts of the schematic. Of them:

- **504 are placed by JLCPCB** (the BOM and the CPL): 63 BOM lines.
- **42 are fitted by hand**: the 18 dual BNCs, the four MDR68s, `J19` (DB37), the
  2.54 mm headers, the reward button `J4`, the chassis stud `J56`, and the two
  through-hole DC/DC converters `U2` (IH1215D) and `U63` (TMR 1-0511), which JLCPCB lists
  with no stock. Buy them separately; the panel connectors go on once the panels are
  drawn (M-2).
- **10 are DNP** (D-2): `U62`, `C135`, `C136`, `FB3`, `R170`, `R120`, `R121`, `R196`,
  `R197`, `R224`. None is in the BOM or the CPL.
- **11 have no part**: `TP1` to `TP7` are bare plated pads, `NT1` to `NT4` net ties.

The 63 BOM lines, by JLCPCB's library on 2026-12-05: 22 Basic (309 parts), 2 Extended
"preferred" (3), 37 Extended (190; 36 distinct parts, the two MCP23017 lines sharing one),
and 2 unmatched (2). Each line's reason is in the sourcing CSV. In short:

- **Matched and in stock**: every line but the five below.
- **Matched, no stock at JLCPCB on 2026-12-05** (pre-order, global sourcing or consign):
  `U38`-`U52` ADG1206YRUZ-REEL7 (C578998, eight a board), `C161` C3225X7R1H475K250AB
  (C2183952), `L1` SDR0302-4R7ML (C2041976).
- **Not matched** (the LCSC cell is empty, so JLCPCB's tool shows it unmatched): `C162`
  (KEMET C1808C221KGRACTU, 2 kV across the Intan barrier: not in JLCPCB's library; never
  an ordinary 220 pF) and `F4` (Littelfuse 1206L110-C: no part of that number in the
  library; other makers' 1206L110 parts are, and are not substituted).
- **Not the cheapest part, on purpose**: the 10 µF and 1 µF ceramics are X7R because the
  sources ask X7R; JLCPCB's Basic parts at those values are X5R.

**Rotation.** The CPL carries KiCad's rotation unchanged; no offset was applied. Check
these families in JLCPCB's placement preview before confirming, since offsets are known
for them: SOT-23 (the 38 BAT54S), SOT-223 (`U1`), SMA (`D1`-`D3`, `D44`), the SOIC-8, -14,
-16 and -28W parts, the TSSOP-20 and -28 parts, MSOP-10 (`U55`), HVSSOP-8 (`U3`, `U4`), and
the four LEDs' polarity. The sourcing CSV marks each such line "yes" under "Rotation check".

**Edge rails and fiducials.** Standard PCBA lists both as "Necessary"
([assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)); the
board has neither. Ask JLCPCB to add rails with fiducials (on the quote form if it offers
the choice, otherwise at its engineering review). Adding fiducials to the board itself is a
copper change and was not made.

## 6. What still waits

- **The user's sign-off**, after the one look at `../fab-look.md`.
- **The panel drawings** (Task 15 Steps 1 and 2), after the cable coupon test-fit.
- **The parts JLCPCB does not stock or place** (§5): `C162`, `F4`, the five no-stock
  lines' supply, the two converters and every connector.
- **Three DFM flags, each the user's call** (§4): the three same-net via-to-pad-hole pairs
  at 0.26 to 0.27 mm (item 11); silkscreen text at 0.8 mm against JLCPCB's 1.0 mm
  (item 15; raising it re-opens the silkscreen pass); the 0.12 mm footprint outlines
  (item 16; library graphics). JLCPCB's own DFM review at upload will say whether it
  accepts them.
- **Open question 8's remainder**: corner radius, standoffs' material, stiffness,
  impedance control.
