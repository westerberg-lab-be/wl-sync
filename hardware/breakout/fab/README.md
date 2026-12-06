# Breakout board: fabrication and assembly, quoted at JLCPCB and PCBWay

Plan Task 15, Step 3 (fab outputs), prepared 2026-12-05 on the user's decisions of that
day: **1.6 mm, 1 oz copper on all four layers, ENIG** (`constraints.md` S-3, Open
question 8). The panel drawings (Steps 1 and 2) wait for the cable coupon test-fit.

The user's decisions of 2026-12-06: **quote both JLCPCB (§1) and PCBWay (§1a), then
compare**; **5 boards**; **black solder mask**; silkscreen text stays at 0.8 mm (§4 item 15);
`J19`'s two 0.12 mm silk lines are accepted (§4 item 16); for the JLCPCB BOM only, `F4`
becomes Littelfuse 1206L110THYR (C126818) after a datasheet check (§5a), while the PCBWay
list keeps the design's 1206L110-C; and no fabricator's mark: the back carries the lab's
branding instead (§4a).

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
| Solder mask colour | **Black** | the user's decision (2026-12-06); its 0.13 mm mask bridge is met (§4, item 14) |
| Silkscreen | White | the form's colour for black mask |
| Board outline tolerance | regular (±0.2 mm) | copper stays 0.50 mm or more from each slot's edge (§4, item 12) |
| Quantity | **5** | the user's decision (2026-12-06) |
| PCB assembly | Standard, top side | 504 SMD parts; nothing on the bottom |
| Edge rails / fiducials | see §5 | the board has neither; Standard assembly asks for both |
| Material | leave the form's default | this build, `JLC041611-7628`, is not offered with Shengyi TG170 (the stack-up record's `unsupportedPlateBrandTagList`, `sources/`); choosing that material changes the build |
| Mark on PCB | **None** (the default) | the user's decision (2026-12-06): the lab's branding on the back (§4a) replaces it. JLCPCB's [mark help page](https://jlcpcb.com/help/article/how-to-mark-on-pcb) (updated 2026-05-22, read 2026-12-05): "No mark will be added on the PCB by default", and "Order Number is not available since May 2026". The option now offered is a 2D barcode and/or serial number (QR or Data Matrix, 5 × 5, 8 × 8 or 10 × 10 mm, or a number alone), free. Its position: unspecified, it goes in an empty area (and may not print if there is none); specified, the board must carry a solid silkscreen square of the code's size (2 × 10 mm for a number alone), which this board does not. The page says not to add `JLCJLCJLCJLC` to the silkscreen (the board has none) |
| Confirm production file | **Yes** (recommended) | after payment JLCPCB's engineers turn the Gerbers into production files, and the order waits until they are approved ([confirm the production file](https://jlcpcb.com/help/article/how-to-confirm-the-production-file), read 2026-12-05; JLCPCB recommends it for high-value boards). It shows JLCPCB's handling of the open DFM items (§6) and of the rails and fiducials it adds (§5) before anything is made |

The assembly upload is `breakout-bom-jlc.csv` and `breakout-cpl-jlc.csv`; the PCB upload is
`breakout-gerber-jlc.zip`.

**Assembly size.** Standard PCBA takes a single board from 70 × 70 to 460 × 500 mm
([assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), read
2026-12-05), so 430 × 240 mm fits with the 430 mm side on the 460 mm axis. JLCPCB's pages
have disagreed on this limit (the controller's note of 2026-12-05): **confirm it on the
quote tool**, which states what it accepts once the Gerbers are uploaded. Rails added along
the two long edges make it 430 × 250 mm or so, still inside.

## 1a. The PCBWay quote

The same board, for the comparison. PCBWay quotes assembly by hand: its engineers review the
files and send the price, which the kicad-happy PCBWay notes put at **1 to 2 business days**
(PCBWay's own assembly pages give no figure, read 2026-12-06), against JLCPCB's instant
price. Labels below are what to set; the form's own wording may differ.

| Setting | Value | |
|---|---|---|
| Layers | 4 | |
| Dimensions | 430 × 240 mm | read from the Gerbers; inside PCBWay's 560 × 1150 mm multilayer limit ([capabilities](https://www.pcbway.com/capabilities.html), read 2026-12-06) |
| Material | FR-4 | |
| Thickness | 1.6 mm | |
| Outer / inner copper | 1 oz / 1 oz | PCBWay lists 4-layer inner copper from 1 oz (35 µm) up, so 1 oz is its least, not a change (capabilities). The board's stack-up block holds JLCPCB's build (§3); PCBWay builds its own, and nothing on the board is impedance-controlled |
| Surface finish | Immersion gold (ENIG) | |
| Solder mask | **Black** | PCBWay's black mask dam: 4.5 mil (0.114 mm); the board's least pad gap is 0.15 |
| Silkscreen | White | PCBWay: 0.15 mm least line, **0.8 mm least character height** (capabilities): the board's 0.8 mm text meets PCBWay's published figure |
| Via treatment | Tented | the board's own setting; PCBWay's capabilities page names plugged vias only (0.20 to 0.40 mm holes, 70 % fill): ask, or let its review choose |
| Quantity | **5** | |
| Assembly | **Turnkey**, top side, SMT and through-hole | PCBWay sources every part by its MPN (`breakout-bom-pcbway.csv`); it offers "Surface Mount (SMT), Thru-Hole (THT) and hybrid" ([assembly capabilities](https://www.pcbway.com/assembly-capabilities.html), read 2026-12-06) |

Uploads: the Gerbers `breakout-gerber-jlc.zip` (the same files: nothing in them is
JLCPCB's), the BOM `breakout-bom-pcbway.csv` and the centroid `breakout-cpl-pcbway.csv`.

- **The BOM**: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type
  (SMD/THT), PCBWay's turnkey columns (its [assembly file requirements](https://www.pcbway.com/assembly-file-requirements.html):
  "Manufacturers Part Number" and manufacturer for turnkey). 83 lines, **546 parts**: the 504
  JLCPCB would place and the 42 fitted by hand there (§5), connectors and the two through-hole
  converters included; the 10 DNP and 11 no-part references are left off. Every part keeps
  the design's MPN: `F4` is 1206L110-C here, `C162` KEMET C1808C221KGRACTU.
- **18 parts have no MPN** in the sources, and are listed with the MPN cell empty and the
  Description beginning "NO MPN" (none is invented): the 2.54 mm headers `J1`, `J7`,
  `J8`-`J12`, `J18`, `J28`, `J30`, `J32`, `J52`-`J55`; `J4`, the reward button (Open
  question 14); `J19`, the DB37 (not sourced); `J56`, the chassis stud (M3 hardware and a
  lug). Give PCBWay a part for each, supply them, or strike them from the turnkey order.
- **Where the MPNs come from.** The schematic's symbols carry no MPN or manufacturer field
  (Reference, Value, Footprint, Datasheet, and a Description on a few), so the BOM is built
  from `jlc-parts.csv`'s Manufacturer and MPN, the same source the JLCPCB list is matched
  from. Its locked parts are `breakout-bom-order.csv`'s order codes; its commodity parts
  (resistors, ceramics, the LEDs, SS14, BAT54S, the bead) are the makers' parts JLCPCB's
  matches name, which PCBWay may source as they are or offer equivalents for.
- **The centroid**: Designator, Mid X, Mid Y (mm), Layer, Rotation, for the **504 SMD
  parts only**: PCBWay's page asks the centroid to list "only surface mounting parts".
  Positions and rotations are JLCPCB's CPL's, unchanged (one position file feeds both).
- **Assembly size**: PCBWay assembles boards up to **250 × 500 mm** (assembly
  capabilities). 430 × 240 mm fits with 10 mm to spare on the short side, so rails along the
  two long edges would take it to the limit or past it. The board has no rails or fiducials
  (§5): ask PCBWay whether it needs them and how it would hold a board this size.
- **`F4`'s part number**: Littelfuse's current 1206L datasheet says the "–C" of older part
  numbers "should be omitted when placing new orders"; the device is now 1206L110TH (§5a). If
  PCBWay's buyer cannot find 1206L110-C it will offer that one.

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
| `breakout-bom-pcbway.csv` | PCBWay's turnkey BOM: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type (§1a) |
| `breakout-cpl-pcbway.csv` | PCBWay's centroid: the BOM's SMD parts, mm (§1a) |
| `jlc-parts.csv` | the hand-kept map from each part to its maker's part, LCSC number and placement (input); its `JLC MPN` column names the part JLCPCB places when it is not the design's (`F4` only) |
| `sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json` | JLCPCB's stack-up data, as fetched (§3) |

All but `jlc-parts.csv` and the stack-up record are written by one command, from the committed board and schematic:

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
matches the board or the schematic. **That test needs `kicad-cli`, and is skipped where it is
missing, CI included**: stale fab files are caught only on a machine with KiCad 10.0.5, so
run the suite there after any change to the board. A KiCad upgrade fails it by design (the
version is in every file's header); regenerate then. The tests that read only the committed
files (the BOM's lines, the parts map, the plated holes' spacing) run everywhere. The BOM and CPL follow JLCPCB's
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
([capabilities](https://jlcpcb.com/capabilities/pcb-capabilities)). **The core's 4.4 is
assumed**: JLCPCB publishes no ε_r for the core (its capabilities page lists the prepregs
only; its impedance-calculator guide gives only the mask's figures), and a third-party table
of JLCPCB materials uses 4.6. It matters only for impedance, and nothing is
impedance-controlled.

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
| 6 | Via hole / diameter | 0.15 / 0.25 mm | 0.30 / 0.60 (all 2014 vias), ring 0.15 | pass |
| 7 | PTH annular ring, multilayer 1 oz | 0.20 recommended, 0.15 minimum | 0.25 least (`U62` pad 1) | pass |
| 8 | PTH drill | 0.15 to 6.3 mm | 0.85 to 3.2 mm (0.85, 0.89, 1.0, 1.3, 2.01, 3.2) | pass |
| 9 | NPTH | 0.50 mm least | 2.70 (`H1`, `H2`), 2.77 (MDR68 bosses), 3.20 (`H3` to `H10`); NPTH drill file apart | pass |
| 10 | Hole clearances: via hole to copper 0.2, PTH hole to track 0.28 (0.35 recommended), NPTH to track 0.2; inner layers: via hole 0.2, PTH hole 0.3 | | via hole 0.350; PTH hole 0.493; NPTH 2.05, on any layer, pours included | pass |
| 11 | Hole to hole: via 0.2, pad hole 0.45 mm | | vias: pass at 0.2. Via to plated pad hole: **0.710 mm** least (`EVT_D8_CLAMP`'s via at (115.7, 93.1), by `J7` pad 12's 1.0 mm hole), none under 0.45 (`tests/hardware/test_export_fab.py` reads the PTH drill file). Three vias that stood 0.264 to 0.273 mm from their own pads' holes (`J3` pads 1 and 46, `J7` pad 22) were taken out in fab fix round 1 (`pad_vias.py`) | pass |
| 12 | Copper to routed edge | 0.2 mm (V-cut 0.4); routing ±0.2 mm | 0.500 least (the optocouplers' pads at their 2.0 mm slots, B-11); 0.55 at `C162` (B-14); 0.54 at `U62`/`U63` | pass; 0.30 left at the worst tolerance |
| 13 | Non-plated slots | 1.0 mm least, ±0.2 mm; drawn on the outline layer | 1.5 (`C162`), 2.0 (optocouplers), 2.5 elsewhere, all on Edge.Cuts (`Edge_Cuts.gm1`); no plated slot, no oval hole | pass |
| 14 | Solder mask bridge | 0.10 mm (green, red, yellow, blue, purple), 0.13 (black, white) | least pad gap 0.15 with no mask expansion, so 0.15 | pass, any colour; black, the user's choice, at 0.13 |
| 15 | Silkscreen text height | 1.0 mm ("less than 1.0 mm will be unidentifiable"); the brief's criterion 0.8 | 0.8 (580 texts), 1.0 (2) | pass at 0.8; below JLCPCB's 1.0, **accepted by the user (2026-12-06)**; PCBWay publishes 0.8 (§1a). The back's caption is 2.5 mm |
| 16 | Silkscreen line width | 0.15 mm | 0.15: the text strokes (were 0.13 and 0.12) and, since fab fix round 1, 1743 of the footprints' 1745 outline graphics (the library's 0.12), raised in the generator (`SILK_STROKE_MIN_MM`). `J19`'s two side lines keep 0.12: they end 0.06 mm from the back edge, where a wider stroke would cross it | pass but those two, at the edge JLCPCB clips (item 18), **accepted by the user (2026-12-06)**. The back's lockup: see §4a |
| 17 | Pad to silkscreen | 0.15 mm | DRC at 0.15: no silk over an opening; the Gerbers subtract the mask from the silk as well | pass |
| 18 | Silk off the board | | 26 silk items cross an edge: the 24 straddler outlines B-21 accepts, and `J19`'s outline at the back edge | JLCPCB clips them |
| 19 | ENIG and fine pitch | ENIG offered on 4 layers; required only for 0.2 to 0.25 mm BGA pads and 0.1 mm vias | finest pitch 0.5 mm (`U55`), then 0.65 mm (TSSOP, HVSSOP); no BGA, no QFN | pass: ENIG's flat pads suit them |
| 20 | Assembly pitch, Standard PCBA | 0.35 mm least ([assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)) | 0.5 mm | pass |
| 21 | Inner copper | 0.5 / 1 / 2 oz, 0.5 default ([copper weight](https://jlcpcb.com/help/article/jlcpcb-copper-weight)) | 1 oz wanted | select it (§1) |
| 22 | Same-net track spacing | 0.25 mm | 41 gaps under 0.25 mm between two tracks of one net on one layer (a pcbnew scan of segment pairs that share no end, so approximate; the same 41 as before fab fix round 1). Least 0.002 mm (`A_EYE_LX`, B.Cu, at (247.85, 152.3)); the next few, 0.025 mm, between jogs of `EVT_D10_PI`, `EVT_D13_PI` and `EVT_D14_PI` near x 105 | listed, not changed: each is a gap between two pieces of one net, which cannot short, and JLCPCB's CAM fills such gaps when it prepares the production files. (That is the fab-prep review's reading and the controller's ruling of 2026-12-05; JLCPCB's page gives the figure with no note.) "Confirm production file" (§1) shows the result |

The DRC run with JLCPCB's figures as rules is `jlc-dfm.kicad_dru` (how to run it is in its
header), beside the board's own `breakout.kicad_dru`. On the committed board it reports
item 18's 26 and one silkscreen-to-silkscreen gap of 0.1445 mm (`U2`'s outline to `C162`'s
reference, under its 0.15), and nothing else. Before fab fix round 1 it also reported item
11's six entries (three pairs); before the stroke fix, the text strokes of item 16. Among
item 18's 26, `U63`'s outline at the Intan slot is 0.105 mm from the slot's edge (0.120 with
the library's stroke). Its rule for text height is named for what it holds, the brief's
0.8 mm, not JLCPCB's 1.0 (item 15). Item 16's outline widths and item 15's heights were read
with pcbnew.

## 4a. The lab's branding on the back

The user's decision of 2026-12-06: no fabricator's mark; the board carries "Westerberg
Lab", westerberglab.be and the lab's logo. On the back silkscreen (`B.SilkS`), which holds
no components (S-4):

- **The artwork** is wl-style's outlined **one-color domain lockup**,
  `01-logo/svg/outlined/westerberg-lab-domain-black.svg` (wl-style 8235b0a), copied
  unchanged to `../art/`. One-color because silkscreen is one ink: BRAND.md §1's one-color
  form swaps the magenta singleton for an open circle. Outlined, so its Newsreader type is
  already paths. The domain lockup, because it carries westerberglab.be; its wordmark is the
  lab's name, so no second "Westerberg Lab" line is set. Its `.be`, a quieter gray in the
  file, prints in the same white: one ink has no gray. The lockup files with a background
  plate (`-reversed`) are not used.
- **Converted in code**: `hardware/gen/silk_art.py` (standard library only) reads the SVG,
  flattens its curves to within 0.005 mm on the board, paints the glyphs as SVG's nonzero
  fill does (the font's outlines overlap and cross themselves; the conversion cuts them
  at every crossing and keeps the pieces that bound the painted area), cuts each counter
  into its outline, and mirrors the whole for the back. `gen_breakout_pcb.py` places it
  (`LOCKUP_*`). `tests/hardware/test_silk_art.py` checks the art's hash, BRAND.md's ring
  (8 of 10 positions, the open circle at 144°, the square at 252°), that the converted glyphs
  paint what nonzero fill paints, and that the lockup and its clear space hold no pad or
  via on the committed board.
- **Size**: 0.2 mm per art unit, so 133.9 × 29.5 mm, items 4.4 mm across. Its thinnest
  strokes (the italic "lab"'s hairlines, away from their tapered tips) are 0.19 mm and its
  narrowest gaps (the notches where two italic strokes meet) 0.17 mm, over both fabs'
  0.15 mm; the open circle's ring is 0.75 mm. Only the tips of tapers and the very corners of
  notches are finer, as in any type; a simulation at 0.15 mm resolution changes nothing
  bigger than 0.04 mm².
- **The caption** `wl-sync breakout`, lower case like the wordmark, KiCad's stroke font,
  2.5 mm, 0.375 mm stroke, one clear space under the lockup, its left edge on the
  wordmark's.
- **Where**: board x 284.8 to 418.7, y 71.5 to 101.0 (the art), mirrored so it reads from
  the back; 71 mm from the back panel's edge and more than 130 mm from the front's, 11 mm in
  from the right side. BRAND.md's clear space (one item diameter, 4.4 mm, all round) and the caption
  hold no pad, via, hole, slot or mounting-hole keep-out: a search of the routed board's back
  found this the one place for a box that size. B.Cu tracks run under it, under the mask.
- **Render**: `kicad-cli pcb render --side bottom` (the fab-prep report gives the path).

## 5. Assembly: the BOM, the CPL and what JLCPCB does not place

`breakout-sourcing-jlc.csv` lists all 567 parts of the schematic. Of them:

- **504 are placed by JLCPCB** (the BOM and the CPL): 61 BOM lines, one per LCSC part (JLCPCB's format).
- **42 are fitted by hand**: the 18 dual BNCs, the four MDR68s, `J19` (DB37), the
  2.54 mm headers, the reward button `J4`, the chassis stud `J56`, and the two
  through-hole DC/DC converters `U2` (IH1215D) and `U63` (TMR 1-0511), which JLCPCB lists
  with no stock. Buy them separately; the panel connectors go on once the panels are
  drawn (M-2).
- **10 are DNP** (D-2): `U62`, `C135`, `C136`, `FB3`, `R170`, `R120`, `R121`, `R196`,
  `R197`, `R224`. None is in the BOM or the CPL.
- **11 have no part**: `TP1` to `TP7` are bare plated pads, `NT1` to `NT4` net ties.

The 61 BOM lines, by JLCPCB's library on 2026-12-05: 21 Basic (309 parts), 2 Extended
"preferred" (3), 37 Extended (191) and 1 unmatched (1). (`F4` moved from unmatched to
Extended on 2026-12-06, §5a.) Two schematic values that map to one
part share its line, the values joined by " / ": "10.0k / 10k" (C25804) and `U67`/`U68`'s
MCP23017s, told apart by their I2C address (C47023). The sourcing CSV keeps one line per
value, with each line's reason. In short:

- **Matched and in stock**: every line but the five below.
- **Matched, no stock at JLCPCB on 2026-12-05** (pre-order, global sourcing or consign):
  `U38`-`U52` ADG1206YRUZ-REEL7 (C578998, eight a board), `C161` C3225X7R1H475K250AB
  (C2183952), `L1` SDR0302-4R7ML (C2041976).
- **Not matched** (the LCSC cell is empty, so JLCPCB's tool shows it unmatched): `C162`
  (KEMET C1808C221KGRACTU, 2 kV across the Intan barrier: not in JLCPCB's library; never
  an ordinary 220 pF).
- **`F4`**: Littelfuse **1206L110THYR, C126818** (Extended), in place of the design's
  1206L110-C, at JLCPCB only (§5a). JLCPCB's search data gave no stock figure for it on
  2026-12-06: confirm on the quote tool.
- **Not the cheapest part, on purpose**: the 10 µF and 1 µF ceramics are X7R because the
  sources ask X7R; JLCPCB's Basic parts at those values are X5R.

### 5a. `F4`: 1206L110THYR against 1206L110-C

`F4` is the +5 V input polyfuse (finding M7, `hardware/README.md`, "Main input fusing"; `hardware/datasheet-params.toml` `[polyfuse_1206l110]`). The circuit relies on: a hold current
that clears the rail's 495 mA maximum at the chassis's 35 °C (1.10 A at 20 °C, about 0.97 A
at 35 °C, a 1.97× margin); a voltage rating above +5 V (6 Vdc); the 100 A fault current; its
`R_min`, which sets the series drop feeding the optocoupler LEDs (finding F1's budget, 0.040 Ω,
about 0.02 V at 0.495 A); the 1206 body on the stock 1206 fuse footprint.

| | 1206L110-C | 1206L110THYR |
|---|---|---|
| Source | Littelfuse 1206L series, Electronics Designers Guide, ©2006 ([farnell.com/datasheets/48531.pdf](https://www.farnell.com/datasheets/48531.pdf), the copy `datasheet-params.toml` cites) | Littelfuse 1206L series datasheet, revised 03/22/17, the copy JLCPCB links from C126818's page ([jlcpcb.com/partdetail/Littelfuse-1206L110THYR/C126818](https://jlcpcb.com/partdetail/Littelfuse-1206L110THYR/C126818), read 2026-12-06) |
| Hold current, 20 °C still air | 1.10 A | 1.10 A |
| Hold, 40 °C (35 °C interpolated) | 0.92 A (0.97) | 0.92 A (0.97) |
| Trip current | 2.20 A | 2.20 A |
| V max | 6 Vdc | **8 Vdc** |
| I max (fault, at V max) | 100 A | 100 A |
| Pd, tripped | 0.8 W ("max.") | 0.8 W ("typ.") |
| Time to trip | 0.30 s max at 8.00 A | **0.10 s** max at 8.00 A |
| R min | 0.040 Ω | 0.040 Ω |
| R 1max (1 h after trip or reflow) | 0.180 Ω | **0.210 Ω** |
| Marking | H | H |
| Package | 1206: 3.0-3.4 × 1.5-1.8 mm, 0.75-1.00 mm thick | 1206: the dimension table gives length and width once for the series, 3.00-3.40 × 1.50-1.80 mm; **0.30-0.60 mm thick** ("TH", thin profile) |

The 2017 datasheet's note on 1206L110TH: "Some older references to these devices may include
"–C" in the Part Number. The "–C" should be omitted when placing new orders for the
device." **They match on everything the circuit relies on**, so C126818 is on the JLCPCB BOM
for `F4`. What differs is no worse for this circuit: 8 V covers +5 V with more room; tripping
faster at 8 A is the fuse's job; the thinner body sits on the same pads, and nothing is under
or over it. One figure moves the wrong way and is noted, not relied on: R 1max, the most
resistance after a trip or reflow, is 0.210 Ω, not 0.180, which at 0.495 A is 0.104 V
against 0.089 V. F1's LED budget uses `R_min`, and so does `datasheet-params.toml`; on the
worst post-reflow figure the 249 Ω LEDs lose about a further 0.06 mA (0.015 V / 249 Ω) to the
old part's worst case.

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
- **The two quotes** (§1, §1a), and the comparison. PCBWay's needs parts for the 18 lines
  with no MPN, or their removal from the turnkey order, and an answer on rails for its
  250 mm assembly limit.
- **The parts JLCPCB does not stock or place** (§5): `C162`, the five no-stock lines'
  supply, `F4`'s stock (C126818, unconfirmed), the two converters and every connector.
- **DFM** (§4): the same-net gaps under 0.25 mm (item 22). JLCPCB's own review, with
  "Confirm production file", will say whether it accepts them. The 0.8 mm text and `J19`'s
  two 0.12 mm lines were accepted by the user on 2026-12-06 (items 15, 16).
- **Open question 8's remainder**: corner radius, standoffs' material, stiffness,
  impedance control.
