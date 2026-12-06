# Breakout board: fabrication and assembly, quoted at JLCPCB and PCBWay

Plan Task 15, Step 3 (fab outputs), prepared 2026-12-05 on the user's decisions of that
day: **1.6 mm, 1 oz copper on all four layers, ENIG** (`constraints.md` S-3, Open
question 8). The panel drawings (Steps 1 and 2) wait for the cable coupon test-fit.

The user's decisions of 2026-12-06: **quote both JLCPCB (§1) and PCBWay (§1a), then
compare**; **5 boards** (at both fabs 5 bare boards with 1 of them assembled, or 2 at JLCPCB if its form
requires: §1, §1a); **black solder mask**; silkscreen text stays at 0.8 mm (§4 item 15);
`J19`'s two 0.12 mm silk lines are accepted (§4 item 16); for the JLCPCB BOM only, `F4`
becomes Littelfuse 1206L110THYR (C126818) after a datasheet check (§5a), while the PCBWay
list keeps the design's 1206L110-C; and no fabricator's mark: the back carries the lab's
branding instead (§4a).

Later that day, for the PCBWay list: **let PCBWay pick the generic 2.54 mm headers**, each
now carrying a named part with substitutes allowed, under a Substitutes rule for the whole
BOM (§1b); **find `J19`'s DB37 now** (Amphenol L717SDC37P1BCH4F, from Amphenol's own drawing: §1c); **the reward button `J4` is E-Switch `PV6F240SS`**, panel-mounted (§1d);
and **take `J56`, the chassis stud, off the turnkey order** (§1a).

**PCBWay is the lab's fab house** (the user's standing rule, recorded 2026-12-06: PCB orders go
to PCBWay, 5 boards with 1 assembled). The order is §1a's. JLCPCB's files (§1) stay as a
comparison quote only, not an alternative order.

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
| Quantity | **5** | the user's decision (2026-12-06): 5 bare boards, JLCPCB's least (the user's figure; the page below states no bare-board minimum) |
| PCB assembly | **Standard**, top side, **PCBA quantity 1** (2 if the form requires it) | the user's decision (2026-12-06): 1 of the 5 assembled, as at PCBWay (§1a). JLCPCB may require 2: its [prototype assembly page](https://jlcpcb.com/solutions/pcb-prototype-assembly) (read 2026-12-06) lists "Standard PCBA 2–80,000 pcs" and "Prototype orders start at 2 boards" (its price table's Standard column reads "50 – 80,000 boards"). **The quote form decides; if its least is 2, quote JLCPCB at 2.** 504 SMD parts; nothing on the bottom |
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
| Quantity | **5 PCBs, 1 assembled** | the user's decision (2026-12-06); **the user confirmed PCBWay's quote form accepts 1 assembled.** PCBWay's own pages disagree on its least assembly quantity: its help centre, [What's the min quantity of assembly?](https://www.pcbway.com/helpcenter/pcb_assembly_ordering/What_s_the_min_quantity_of_assembly_.html) (updated 12/05/2020), says "Assembly MOQ is 1 piece"; its [assembly capabilities](https://www.pcbway.com/assembly-capabilities.html) say "Our minimum is as low as 5 pieces" (both read 2026-12-06); the form, which accepts 1, decides |
| Assembly | **Turnkey**, top side, SMT and through-hole | PCBWay sources every part by its MPN (`breakout-bom-pcbway.csv`); it offers "Surface Mount (SMT), Thru-Hole (THT) and hybrid" ([assembly capabilities](https://www.pcbway.com/assembly-capabilities.html), read 2026-12-06) |

Uploads: the Gerbers `breakout-gerber-jlc.zip` (the same files: nothing in them is
JLCPCB's), the BOM `breakout-bom-pcbway.csv` and the centroid `breakout-cpl-pcbway.csv`.

- **Parts quantities on a 1-board order.** PCBWay's [assembly FAQ](https://www.pcbway.com/assembly-faq.html)
  (read 2026-12-06) asks, under its overage question for consigned and kitted orders, for at
  least 50 pieces, and 30 over the quantity used, of each resistor, capacitor or diode in
  0603, 0805, 1206, SOT, SOD or MELF packages, and 100 pieces, and 50 over, in 0201 or 0402;
  and "a small number of excess (1-5 pieces based on the total quantity of assemblies)" of
  expensive parts "such as IC, BGA, QFP, Connectors". For turnkey orders it says "we will
  buy more for the same purpose". Either way, buying every passive line at 50 or more and
  1-5 spare ICs and connectors raises a 1-board quote well above one board's worth of parts;
  the unused parts can be shipped back with the boards or kept for the next order (same FAQ).
- **The BOM**: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type
  (SMD/THT), PCBWay's turnkey columns (its [assembly file requirements](https://www.pcbway.com/assembly-file-requirements.html):
  "Manufacturers Part Number" and manufacturer for turnkey), and **Substitutes**, Yes or No
  on every line (§1b). 72 lines, **544 parts**: the 504 JLCPCB would place and 40 of the 42
  fitted by hand there (§5), connectors and the two through-hole converters included; the
  10 DNP and 11 no-part references are left off, and so are `J56` and `J4`. Every part keeps the
  design's MPN: `F4` is 1206L110-C here, `C162` KEMET C1808C221KGRACTU.
- **`J56`, the chassis earth stud, is off the turnkey order** (the user, 2026-12-06). It is
  chassis hardware, an M3 screw or stud and a solder lug or ring terminal chosen at panel
  machining (`breakout-bom-order.csv`:59, `procurement-check.md`:139-142), not a board part
  PCBWay could buy. It is in neither PCBWay file; the centroid never held it (it is
  through-hole). JLCPCB's side is unchanged: the sourcing CSV still lists it hand-fit. In the
  parts map, its row's `PCBWay` cell is "off".
- **`J4`, the reward button, is off the turnkey order too** (the user, 2026-12-06): it is
  E-Switch `PV6F240SS`, panel-mounted and wired to `J4`'s pads, chassis furniture like
  `J56` (§1d). Its parts-map row carries the MPN and `PCBWay` "off".
- **Every line has an MPN.** The 15 generic headers flagged until 2026-12-06 now carry parts
  (§1b), and `J19` is Amphenol L717SDC37P1BCH4F (§1c), Substitutes No: check its stock at
  quote.
- **Where the MPNs come from.** The schematic's symbols carry no MPN or manufacturer field
  (Reference, Value, Footprint, Datasheet, and a Description on a few), so the BOM is built
  from `jlc-parts.csv`'s Manufacturer and MPN, the same source the JLCPCB list is matched
  from. Its locked parts are `breakout-bom-order.csv`'s order codes; its commodity parts
  (resistors, ceramics, the LEDs, SS14, BAT54S, the bead) are the makers' parts JLCPCB's
  matches name; the headers' parts were chosen for this list (§1b). Which of them PCBWay
  may replace is the Substitutes column's to say, not its buyer's.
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

## 1b. PCBWay: the Substitutes column, and the generic headers

The user's decision of 2026-12-06: let PCBWay pick the generic 2.54 mm headers, give each
a common, well-stocked part, and add a Substitutes column to the PCBWay BOM.

**What PCBWay's pages say** (read 2026-12-06). Its help page [Will you recommend
substitutes when you quote?](https://www.pcbway.com/helpcenter/pcb_assembly_ordering/Will_you_recommend_substitutes_when_you_quote_.html)
(updated 13/05/2020): "If you accept to use substitutes for assembly, please list a column of
substitutes (Yes or No) in BOM and detailed specification of components is a must." That is
the column, and the reason every Yes line's Description is a full specification. Its
[assembly file requirements](https://www.pcbway.com/assembly-file-requirements.html) say
less than was expected: a turnkey BOM "may include" "Manufacturers Name", "Manufacturers
Part Number" and "Distributors Part Number"; the page does **not** say that a part number is
needed for exact pricing and stock, and nothing else read here does. A third help page,
[Can I list capacitors or resistors in BOM without exact part numbers?](https://www.pcbway.com/helpcenter/pcb_assembly_ordering/Can_I_list_capacitors_or_resistors_in_BOM_without_exact_part_numbers_.html),
answers "Yes, you can", given capacitance, package, voltage and temperature coefficient (or
resistance, package and tolerance). Every line keeps an MPN regardless.

**The rule.** A line is **Yes** when all three hold: it is a generic header or a generic
passive (a resistor, a ceramic capacitor, the ferrite bead); no rule, ruling or locked order
code names that part, or a rating its specification does not state; and its Description
states what a substitute must meet (value, tolerance, voltage, dielectric, package; for the
headers, rows, pitch, posts and lengths). Everything else is **No**: every IC and the two
converters; every diode and LED (the decision names headers and passives, and nothing else
is opened up); both fuse lines (`F4` rests on §5a's datasheet check); the locked passives
`C161`, `C162` (2 kV across the Intan barrier) and `L1`; the sixteen 0.1 % thin-film
resistors (`breakout-bom-order.csv`:75: "confirm tolerance grade at order time"); the
MDR68s, the BNCs and the DB37 `J19` (its footprint code decides the fit, §1c). Where the sources ask a dielectric
the spec says so ("X7R required, not X5R"; "C0G required" for the TIA's 22 pF), since that
is the substitution a buyer would otherwise make. The parts map holds the decision per row
(`Substitutes`, `Spec`); the exporter refuses a fitted part with neither Yes nor No, and a
Yes with no Spec.

**How the 72 lines came out: 39 Yes (377 parts), 33 No (167 parts).**

| | Lines |
|---|---|
| Yes | the twelve ceramic capacitor lines (1-12); the bead (20); the six header lines (21, 24, 25, 26, 28, 29); every 1 % resistor line (31-39, 41-51) |
| No | `C161`, `C162` (13, 14); `SS14`, `BAT54S`, the LEDs (15-17); the polyfuses (18, 19); MDR68s (22); BNCs (23); `J19` (27); `L1` (30); the 0.1 % resistors (40); every IC and both converters (52-72) |

**The headers.** There are 15 references on 6 footprints, not 12: `J1`, `J7`, `J8`-`J12`,
`J18`, `J28`, `J30`, `J32`, `J52`-`J55`. The documents name no part for any of them
(`breakout-bom-order.csv` gives each as GENERIC or PLACEHOLDER), and `procurement-check.md`:60
names Sullins PRPC as the family it checked. Each is the Sullins PRPC part of its footprint's
size; PRPC + positions per row + S (one row) or D (two rows) + AAN-RC, gold flash on
mating and post. All six: straight (vertical), through-hole, male, 2.54 mm pitch (and row
spacing for the two-row parts), 0.64 mm square posts, 5.84 mm mating length, 3.05 mm tail,
2.50 mm insulator, 3 A a contact, Active. Sullins' drawings recommend a **1.00 mm** PCB
hole on 2.54 mm centres (drawing 11635 rev B, one row, "Header male .100" pitch, straight";
11636 rev F, two rows), and the board's KiCad `PinHeader_*_P2.54mm_Vertical` footprints
drill 1.0 mm on 2.54 mm (pads 1.7 mm). Stock and price are DigiKey's, read 2026-12-06, at
quantity 1.

| Refs | Footprint | MPN | Why it matches | DigiKey, 2026-12-06 |
|---|---|---|---|---|
| `J1` | `PinHeader_1x05_P2.54mm_Vertical` | PRPC005SAAN-RC | 5 positions, 1 row, straight, THT; the M12 inlet's flying leads land here (on a crimp housing) | "CONN HEADER VERT 5POS 2.54MM", 8,505 in stock, $0.11 |
| `J7` | `PinHeader_2x20_P2.54mm_Vertical` | PRPC020DAAN-RC | 40 positions, 2 rows at 2.54 mm, straight, THT; 5.84 mm posts take the CM5 IO Board's 40-way IDC ribbon (M-17) | "CONN HEADER VERT 40POS 2.54MM", 4,392 in stock, $0.95 |
| `J8`-`J12` | `PinHeader_1x02_P2.54mm_Vertical` | PRPC002SAAN-RC | 2 positions, 1 row, straight, THT | "CONN HEADER VERT 2POS 2.54MM", 114,424 in stock, $0.10 |
| `J18` | `PinHeader_1x04_P2.54mm_Vertical` | PRPC004SAAN-RC | 4 positions, 1 row, straight, THT; the internal USB lead lands here | "CONN HEADER VERT 4POS 2.54MM", 4,074 in stock, $0.10 |
| `J28`, `J30`, `J32` | `PinHeader_2x03_P2.54mm_Vertical` | PRPC003DAAN-RC | 6 positions, 2 rows at 2.54 mm, straight, THT; standard 0.64 mm posts for the 2-gang shorting block each takes (not on this order: `procurement-check.md`:314, 403) | "CONN HEADER VERT 6POS 2.54MM", 57,205 in stock, $0.12 |
| `J52`-`J55` | `PinHeader_1x03_P2.54mm_Vertical` | PRPC003SAAN-RC | 3 positions, 1 row, straight, THT; a 3- or 4-pin PC fan plug seats on it (spec §9.5, M-18); `procurement-check.md`:60 checked this very part (0 in stock then, 2026-08-15) | "CONN HEADER VERT 3POS 2.54MM", 50,682 in stock, $0.10 |

Sources: DigiKey's product pages, reached by MPN
(`digikey.com/en/products/result?keywords=<MPN>`; `PRPC020DAAN-RC` is
[2775274](https://www.digikey.com/en/products/detail/sullins-connector-solutions/PRPC020DAAN-RC/2775274)),
and Sullins' drawings as DigiKey links them,
[11635](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/386/xRxCzzzSxxN-RC_ST_11635-B.pdf)
and [11636](https://drawings-pdf.s3.amazonaws.com/11636.pdf). With Substitutes Yes, PCBWay
may fit any maker's equal; the Spec says what equal means.

## 1c. `J19`, the DB37: Amphenol L717SDC37P1BCH4F

The user's decisions of 2026-12-06: find the part now, and put it on the list only if it
matches the footprint exactly (within about 0.05 mm). **It is Amphenol `L717SDC37P1BCH4F`**,
read from Amphenol's own drawing, which the user supplied: "SD / E7 Right Angle Board Mount
Connectors" (Amphenol IT & Communication Products, document E7/F), pages 2-3. Its ordering
code is L717 SD C 37 P [footprint] CH 4F, and the footprint code decides the fit:

- **1B**: European footprint, 10.3 mm (0.406") backset, **2.84 mm (0.112") rows**. This one.
- **1A**: European footprint, 10.3 mm backset, **2.54 mm** rows: **rejected on that drawing.**
  It is the part DigiKey stocks (`L717SDC37P1ACH4F`, below), and its rows do not fit the
  footprint's 2.84 mm.
- **A4**: MIL footprint, 8.08 mm backset: rejected.

`L717SDC37P1BCH4F` matches the footprint on the 10.3 mm backset (the footprint's flange front
face, below), the 2.84 mm rows, B = 63.50 mm between Ø3.2 mounting holes, pin pitch F =
2.77 mm and Ø1 pin holes; CH gives the grounding tabs and board locks, and 4F the front 4-40
screwlocks that mate the card's female 4-40 jack-screws. It is on the PCBWay BOM and in
`jlc-parts.csv` with **Substitutes No**, the drawing cited on its line; JLCPCB's side is
unchanged (hand-fit). **Check its stock at quote; the fallback is Würth 618037231421**, whose
flange front face is 0.08 mm short of the footprint's, inside Würth's own ±0.2 mm (below).

The search that led here, kept for the record:

**What it must mate with.** ACCES I/O's [USB-AO16-16A manual](https://accesio.com/MANUALS/USB-AO16-16A.pdf)
(the one the design cites; the -8A shares its connector, SPEC §3.2 note): "Analog outputs on
female 37-pin D type connector"; "Both J1 (Female, Analog signals) and P4 (Male, Digital
signals) have female 4-40 UNC jack-screws"; and among its accessories "CAB37MF-36 36 inch flat
ribbon cable Male to Female". So the card's J1 is a DB37 **female** with 4-40 female
jack-screws, and the board's `J19` is a DB37 **male** ("Pins", as the footprint and the symbol
`ACCESIO_AO16_DB37M` say), joined by a male-to-female cable such as CAB37MF-36. The part
wanted: DB37 male, standard density, right angle, board-mount through-hole, with 4-40 UNC
female threads (inserts or jack-screws) for the cable's screws.

**What the footprint is** (read from `breakout.kicad_pcb`): KiCad's
`DSUB-37_Pins_Horizontal_P2.77x2.84mm_EdgePinOffset9.90mm_Housed_MountingHolesOffset11.32mm`,
at (322.93, 12.74), rotated 180°. Contacts 1-19 and 20-37 at 2.77 mm, rows **2.84 mm** apart,
1.0 mm holes; the two `SH` holes 3.2 mm (4.0 mm pads), 63.5 mm apart, on the line midway
between the rows. From the board edge (y = 0): the 20-37 row at **9.90 mm**, the shell holes
at 11.32 mm, the 1-19 row at 12.74 mm. Its F.Fab draws the flange 0.40 mm thick, from the
board edge outward, so the flange's **front face is 10.30 mm** from the near row. That is
how KiCad's generator built it: a datasheet's 10.30 mm (row) and 11.72 mm (holes), less a
0.4 mm shell (`scripts/Connectors_DSub/make_dsubs.py`, kicad-footprint-generator); the
datasheet it cites (`disti-assets.s3.amazonaws.com/tonar/files/datasheets/16730.pdf`) now
returns 403. In makers' terms the footprint is the **0.406" (10.30 mm) backset**, the
"European footprint", with its board edge 0.40 mm behind the flange front. M-14 and
`panel-elevations.md`:78 allow a 69.4 mm flange.

Makers dimension the near row from the flange's **front** face (the backset), and few state
a board edge, so each candidate is compared on both: the front face against 10.30 mm, and,
where the flange thickness is given, the rear face against the footprint's 9.90 mm edge.

| Candidate | Backset (front face) | Rear face / edge | Rows, holes | Verdict |
|---|---|---|---|---|
| **Würth Elektronik 618037231421**, WR-DSUB male angled, hex screw 4-40 UNC, "10.30 mm" ([datasheet](https://www.we-online.com/catalog/datasheet/618037231421.pdf), rev 002.001, 2023-12-01) | **10.22 ±0.2** (side view, to the flange's front face): **−0.08** | flange 0.45, so rear face 9.77: **−0.13**. Its pattern puts "EDGE OF PCB" at 10.22, flush with the flange front | 2.84 rows, 2.77 pitch, 63.5 mm, Ø3.2 harpoon holes on the mid-row line, flange 69.32; recommended pin holes Ø1.09 (the footprint's 1.0 still takes its 0.64 mm square tail, 0.91 mm across corners) | **closest**, inside its own ±0.2 tolerance but outside 0.05. Not at DigiKey (2026-12-06) |
| **Amphenol ICC L717SDC37P1ACH4F**, SD series plug, right angle, board lock, "Mating Side, Female Screwlock (4-40)" ([DigiKey](https://www.digikey.com/en/products/detail/amphenol-cs-commercial-products/L717SDC37P1ACH4F/4886686): 39 in stock, $5.16, 2026-12-06) | DigiKey: "Backset Spacing 0.406" (10.30mm)": **0.00** on DigiKey's figure | not dimensioned in any drawing obtained | **row spacing not confirmed**: Amphenol's own drawing could not be fetched (its CDN returned 403, Mouser and LCSC copies would not load), and Amphenol's L77 catalogue ([CERN copy](https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/L77DF%20-%20D-SUB%20Connector%20-%20AMPHENOL.pdf), p. 4 and 6) gives its 10.3 (.406") "European footprint" with rows at "2.54mm (.100"), 2.84mm in option", codes 1A… for 2.54 and 1B… for 2.84 | **rejected**: Amphenol's drawing (E7/F, pp. 2-3) gives code 1A 2.54 mm rows; the fitting code is 1B, `L717SDC37P1BCH4F` |
| **HARTING 09 65 463 781x**, male, stamped, angled, grounding board locks, 2.84 mm rows; x = 2 for a 4-40 UNC flange thread, 3 for fitted 4-40 screw locks ([D-Sub catalogue](https://datasheet.octopart.com/09672094704-HARTING-Elektronik-datasheet-21201153.pdf), p. 05.14-05.15, 05.24) | 10.4 from the near row to the flange: **+0.10** if that is the front face | not stated | 2.84 rows, 63.5 mm, Ø1 pin holes, Ø3.1 board-lock holes, flange 69.40 | close, not exact; the 2.84 mm versions are "Not normally kept in stock" |
| **TE Connectivity 5747843-4**, AMPLIMITE, right angle, boardlock, threaded inserts ([product sheet](https://zoro.com/static/cms/enhanced_pdf/Waldom%20Electronics_productxx5747843xx4.datasheetxx9c9faf.pdf)) | "Footprint 8.08 mm [.318 in]": **−2.22** | — | 2.84 rows, 2.77 pitch; 3.18 mm holes | no |
| **Assmann WSW A-DS 37 A/KG-T2S / -T4S** (A-DF is the female) | DigiKey lists its 9-way siblings A-DS-09-A-KG-T2S and A-DF-09-A-KG-T4S at "Backset Spacing 0.319" (8.10mm)" (the 37-way not read): **−2.20** | — | — | no |
| **Norcomp 182 series** | ".318 footprint" only ([Norcomp](https://www.norcomp.net/series/182-series)): **−2.2** | — | — | no |
| **TE 6-338171-2**, AMPLIMITE HDP | "Footprint 10.31 mm [.406 in]" | — | **2.54 mm rows**, 2.74 mm pitch | no: the rows |

Not reached: TE's 1-1734530 family, Conec, CUI/Same Sky and Amphenol's 17EHD were not
checked against a drawing in this pass.

Amphenol's drawing (above) settled the row spacing: 1A is 2.54 mm, 1B 2.84 mm. Nothing on the
board moved.

## 1d. `J4`, the reward button: E-Switch PV6F240SS, panel-mounted

**Decided [the user, 2026-12-06]** (Open question 14, `constraints.md`): `J4` is
panel-mounted and wired to the board's pads, and the button is **E-Switch `PV6F240SS`**.

- The board's `J4` is KiCad's `Button_Switch_THT:SW_PUSH-12mm`, a board tact-switch
  footprint (its description cites E-Switch's TL1100): four 1.3 mm plated holes, pads 1-1
  12.5 mm apart and 2-2 5.0 mm below them. Its plunger would point up, not at the panel
  (`placement.md`:63); its courtyard sits 1 mm from the front edge so panel wiring can reach
  the pads. The button's two leads land on pins 1 and 2 (each pair of holes is common).
- The button belongs on the front face (M-19), recessed "so a sleeve or cable cannot dispense
  fluid" (SPEC §3.1), with 20.0 mm of panel width for "12 mm pushbutton + bezel"
  (`panel-elevations.md`:67). Its hole is in the front window's insulating sub-plate, 3.0 mm
  thick (`panel-elevations.md`, "The front is one window because of the reward button").
- **`PV6F240SS`** (PV6: F flat actuator, 2 solder lug, 4 Off-(On), 0 2 A 48 VDC, S stainless
  body, S stainless actuator): 16 mm cutout, M16 × 1.0 thread, bezel Ø18 mm standing 1.50 mm
  off the panel, 20.0 mm behind it, panel 1-10 mm; SPST-NO momentary, IP65. DigiKey
  EG5434-ND, 708 in stock, $12.84 on 2026-12-06
  ([DigiKey](https://www.digikey.com/en/products/detail/e-switch/PV6F240SS/4028824);
  [PV6 datasheet](https://configured-product-images.s3.amazonaws.com/Datasheets/PV6.pdf),
  8.28.2025). Its actuator is flush with its bezel, not below it.
- **It is chassis furniture, not a board placement**, the way the docs treat the M12 inlet,
  the BNC nuts and the MDR68 jacksockets (`procurement-check.md`'s table): bought with the
  panel hardware and wired at build. JLCPCB's side is unchanged (`J4` was never placed: it
  stays hand-fit and is in neither JLCPCB file). **On the PCBWay side it is off the turnkey
  order** (`PCBWay` "off" in the parts map, like `J56`): PCBWay assembles boards, and a
  panel button with flying leads is no part of that; buying it loose from PCBWay would add a
  line with nothing for PCBWay to fit. The parts map, `breakout-bom-order.csv`:24 and
  `procurement-check.md` carry the MPN.

The other candidate considered was APEM AV0630C900K (16.2 mm cutout, flat actuator, NO
momentary, 200 mA 48 VDC, screw terminals; DigiKey 182 in stock, $18.83;
[APEM AV catalogue](https://www.farnell.com/datasheets/1817214.pdf), p. B2-80 and B2-82).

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
| `breakout-bom-pcbway.csv` | PCBWay's turnkey BOM: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type, Substitutes (§1a, §1b) |
| `breakout-cpl-pcbway.csv` | PCBWay's centroid: the BOM's SMD parts, mm (§1a) |
| `jlc-parts.csv` | the hand-kept map from each part to its maker's part, LCSC number and placement (input); its `JLC MPN` column names the part JLCPCB places when it is not the design's (`F4` only); `Substitutes`, `Spec` and `PCBWay` serve the PCBWay list alone (§1b; `PCBWay` "off" on `J56`'s row, §1a) |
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
- **The two quotes** (§1, §1a), and the comparison. PCBWay's needs `J19`'s stock checked
  (Amphenol L717SDC37P1BCH4F; fallback Würth 618037231421, §1c) and an answer on rails for its 250 mm assembly limit. `J4`'s button
  (`PV6F240SS`) is bought with the panel hardware (§1d).
- **The parts JLCPCB does not stock or place** (§5): `C162`, the five no-stock lines'
  supply, `F4`'s stock (C126818, unconfirmed), the two converters and every connector.
- **DFM** (§4): the same-net gaps under 0.25 mm (item 22). JLCPCB's own review, with
  "Confirm production file", will say whether it accepts them. The 0.8 mm text and `J19`'s
  two 0.12 mm lines were accepted by the user on 2026-12-06 (items 15, 16).
- **Open question 8's remainder**: corner radius, standoffs' material, stiffness,
  impedance control.
