# Breakout board, rev B: fabrication and assembly, ordered from PCBWay

Rev B (plan `docs/superpowers/plans/2026-12-07-breakout-rev-b.md`, Task 13, 2026-12-13): the
board of the rev B design (`docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md`, the
user's of 2026-12-07), **six copper layers since 2026-12-12** (`../constraints.md` S-3, ruling
122), 425 × 180 mm, routed and gated at `afbce45`.

**The order is PCBWay's: 5 boards, 1 of them assembled, turnkey** (the lab's standing rule,
and the user's order plan for rev B). PCBWay buys every part by its MPN from
`breakout-bom-pcbway.csv` (§1a). JLCPCB's files (§1, §5) are kept as a **comparison set
only**, not an alternative order.

**Nothing here signs the board off, and nothing has been ordered.** Task 14 is rev B's
pre-fab review. Uploading, quoting and ordering are the user's.

## 0. Rev B: what the order must say

Put these on the PCBWay order (its notes field, or to the engineer who reviews the files):

1. **The stack: PCBWay's published 6-layer, 1.6 mm, 1 oz / 1 oz build, its no. 2** (for inner
   copper between 40 and 60 %; rev B's four inner layers average about 47 %), §3: F.Cu (L1) /
   7628 / In1.Cu (L2, the ground plane) / core 0.43 / In2.Cu (L3, signal) / 7628 / In3.Cu (L4,
   signal) / core 0.43 / In4.Cu (L5, the power plane) / 7628 / B.Cu (L6). 1.55 mm laminated,
   1.65 mm finished, ±10 %. Every copper layer is 1 oz.
2. **Keep the published pressed gap between L3 and L4** (one ply of 7628, 0.161 mm as
   published, about 0.13 mm pressed between two nearly bare layers). The routing's
   coupling figures (N-17) rest on it. L3 and L4 are nearly bare between two nearly solid
   planes, so ask whether one ply of 7628 fills them, and what the pressed gap will be (S-3
   question a).
3. **No copper thieving on any inner layer** without the lab's approval, and never inside an
   isolation band, slot keep-out or gap (S-3 question b; `../constraints.md` §3, G-9).
4. **Ask the price of a build with thin outer cores and a thick middle prepreg.** If it costs
   the same, it would cut N-17's coupling (S-3 question c). Do not change the build without
   the lab's answer.
5. **Plug the vias in `U3`'s thermal pad.** `U3` (TPS7A4901, HVSSOP-8) has four 0.30 mm vias
   in its exposed pad, at (136.6, 138.0), (137.4, 138.0), (136.6, 139.0) and (137.4, 139.0)
   (rev B design §5; fab-look A1). The board is tented on both sides and sets no plugging, so
   the order must ask for these four to be plugged (filled) under the pad, so solder is not
   drawn down them; PCBWay's capabilities name plugged vias for 0.20 to 0.40 mm holes. `U4` is
   no longer an HVSSOP: rev B's `U4` is the ADP7182 in TSOT-23-5, which has no thermal pad
   (ruling 148), so nothing is plugged under it.
6. **Orient the LEDs by the cathode mark.** The six LEDs (`D40`-`D43`, `D47`, `D48`) are
   Kingbright APT1608EC, 0603: **pin 1 is the cathode** (Kingbright DSAD0924 Rev V.18A;
   `datasheet-params.toml` `[apt1608ec]`), and the footprint's pad 1 is the cathode's. Ask the
   assembler to place each by its cathode mark against pad 1, not by the centroid's rotation
   alone.
7. **Fiducials.** Three global fiducials, `FID1` (5, 80), `FID2` (420, 100) and `FID3` (380,
   176) in the board's frame (y down), each a 1 mm copper dot in a 3 mm mask opening
   (`Fiducial_1mm_Mask3mm`), no net, off the BOM (ruling 82; rev B design §5). In PCBWay's
   centroid frame (§1a) they are at (5, 100), (420, 80) and (380, 4).
8. **PCBWay sources the MDR68s by MPN** (the user, 2026-12-13). `J2`, `J3`, `J36` and `J45`
   are MH Connectors 3700-0121-01, 4 per board, with no substitute (BOM line 23). DigiKey and
   Mouser do not carry it (`../breakout-bom-order.csv`; RS Components and Distrelec list it,
   at search-result level only), so PCBWay may quote a lead time for it or ask for a source;
   if it asks, the user can give PCBWay MH Connectors' contact.
   PCBWay fits the four like the other through-hole parts (ruling 152).
9. **`NI_5V` draws up to 283 mA through the MDR68's contacts, rated 0.5 A** (MH Connectors'
   drawing, not the 3 A distributors list; `datasheet-params.toml` `[mdr68]`; N-4; rev B adds
   `D48`'s 4.4 mA, task 2). That is 57 % of the rating: no action on the order, but an MDR68
   from any other maker must carry the 0.5 A.
10. **The external +5 V supply** must hold **4.90 to 5.10 V at the M12 inlet from 0 to at least
    1.5 A** (5.0 V ± 2 %), **with a foldback or hiccup current limit** whose average current into
    a short is at most 0.8 A (1.5 times under the 1.2 A Q9's and Q10's body diodes carry
    steadily) and whose knee is at most 4.0 A, the inlet contact's rating (ruling
    161 (m) and its fix round 1, `datasheet-params.toml` `[external_supply_5v]`). The rating is at
    the inlet: no harness drop is budgeted, so set or sense the supply so that the inlet sees 4.90
    to 5.10 V. The +5 V contact feeds two fused branches, each with a PFET for reverse-polarity
    protection: `+5V` (F4, Q10; 610 mA at rev B's 26 lit optocoupler LEDs, `[plus5v_budget]`, §5a)
    and `+5V_FIB` (F6, Q9; 498 mA, `[plus5v_fib_budget]`). At every point of the rating the reward
    is available, including for the hour after F6 trips or after reflow, when F6 may sit at its
    0.210 Ω R 1max: `+5V_FIB` then stays at 4.778 V or more, over the reward enable's 4.717 V trip
    top. Why the current limit: F4 and F6 clear a short only if the supply drives them past their
    2.2 A trip; a constant-current limit under that leaves the fuse untripped and Q9's or Q10's
    body diode carrying the short, past what P-16's tab copper allows, and one at or over 4.4 A
    exceeds the inlet contact's 4.0 A, for which no short-time rating is on file. A foldback or
    hiccup limit removes the current itself.
11. **Two hole-to-hole spacings PCBWay's CAM may query; both are accepted** (ruling 154). Each
    is an unplated hole beside a via: 0.414 mm from `H2` (the IO Board standoff hole at
    (149.0, 77.0)) to `CAM_FRAME_THR`'s via at (150.8, 77.65), and 0.435 mm from `J45`'s boss
    hole at (63.465, 172.995) to `RHS_STIM_OUT_NI`'s via at (62.55, 171.25). Both are under
    0.45 mm (`jlc-dfm.kicad_dru`'s pad hole to hole). If PCBWay asks, accept them as they are.
12. **Assembly and build: nylon hardware at `H1` and `H2`** (ruling 154). The CM5 IO Board's two
    M2.5 standoffs, and their washers on both faces, are nylon; metal is not allowed. At
    `H2`, `CAM_FRAME_BEH` and `CAM_FRAME_THR` run 1.63 mm from the hole's centre on both faces,
    under the standoff's seat, behind solder mask only. `H1` takes the same. The next
    revision gives both holes a keep-out like `H3` to `H10`'s.
13. **Solder `C295` by hand, after reflow** (ruling 193). `C295` is a PET film capacitor (KYOCERA AVX `CB162D0225JBC`,
    10.5 × 7.6 mm). Swelling and cracks in this family are put down to too much heat in reflow: the time within 5 °C
    of the peak must stay inside the maker's profile (DigiKey's forum, 2026-01-09). So: no paste on its pads, not in the
    oven, fitted with an iron afterwards. **Before the order, confirm its solder profile, its land and its height
    against the maker's drawing** (cb-petht.pdf; not read yet). Our land is an estimate, and two sellers give 4.50 and
    5.7 mm for the height. Only if the assembler's profile fits the maker's may it go through reflow.

## 1. The JLCPCB comparison quote

Rev A was quoted at JLCPCB on 2026-12-05 as a 4-layer board; this section is kept for the
comparison and is **not an order**. For rev B the form's settings are the same as PCBWay's
(§1a) where both offer them: **6 layers**, 425 × 180 mm, 1.6 mm, 1 oz outer and inner, ENIG,
black mask, white silkscreen, 5 boards with 1 assembled (2 if JLCPCB's form requires it),
tented vias. JLCPCB's own 6-layer stack-up was not fetched for rev B: its default is not
PCBWay's no. 2, so a JLCPCB quote prices a different build. The PCB upload is
`breakout-gerber-jlc.zip`; the assembly upload `breakout-bom-jlc.csv` and
`breakout-cpl-jlc.csv`, whose positions are in KiCad's own frame (JLCPCB reads it). Rev A's
settings table, the JLCPCB mark and the "confirm production file" notes are in this file's
history (`git log -- hardware/breakout/fab/README.md`).

## 1a. The PCBWay order

| Setting | Value | |
|---|---|---|
| Layers | **6** | the board's six copper layers, each with its Gerber (§2) |
| Dimensions | 425 × 180 mm | read from the Gerbers; inside PCBWay's 560 × 1150 mm multilayer limit ([capabilities](https://www.pcbway.com/capabilities.html), read 2026-12-06) |
| Material | FR-4 | |
| Thickness | 1.6 mm | the build's 1.65 mm finished, ±10 % (§3) |
| Outer / inner copper | 1 oz / 1 oz | |
| Stack-up | **PCBWay's 6-layer 1.6 mm 1 oz / 1 oz no. 2** | §3 and §0 items 1-4 |
| Surface finish | Immersion gold (ENIG) | |
| Solder mask | **Black** | the user's decision for rev A (2026-12-06), carried; PCBWay's black mask dam is 4.5 mil (0.114 mm) |
| Silkscreen | White | PCBWay: 0.15 mm least line, **0.8 mm least character height** (capabilities): the board's reference text is 0.8 mm |
| Via treatment | Tented, **with `U3`'s four pad vias plugged** | §0 item 5 |
| Quantity | **5 PCBs, 1 assembled** | the lab's standard |
| Assembly | **Turnkey**, top side, SMT and through-hole; PCBWay sources every part, the MDR68s included | §0 item 8 |

Uploads: the Gerbers `breakout-gerber-jlc.zip` (nothing in it is JLCPCB's: the name is
historical), the BOM `breakout-bom-pcbway.csv` and the centroid `breakout-cpl-pcbway.csv`.

- **The BOM**: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type
  (SMD/THT), Substitutes. **78 lines, 514 parts**: the 480 surface-mount parts and 34 of the 36
  through-hole and panel parts (connectors, the two through-hole converters `U2` and `U63`).
  The 12 DNP references and the 27 with no part (`TP1`-`TP23`, `NT1`-`NT4`) are left off, and
  so are `J56` (the chassis stud) and `J4` (the panel-mounted reward button, §1d): chassis
  hardware, the user's decision of 2026-12-06. Every line has an MPN and a Substitutes cell
  (§1b).
- **The centroid**: Designator, Mid X, Mid Y (mm), Layer, Rotation, for the **480 SMD parts
  only** (PCBWay asks the centroid to list "only surface mounting parts", its
  [assembly file requirements](https://www.pcbway.com/assembly-file-requirements.html)). **Its
  origin is the board's lower-left corner, x right and y up** (ruling 144): PCBWay's centroid
  help says "The board's origin is defined as the (0, 0) value" and "Even the reverse side of
  the board uses the lower left corner as the origin's reference point" (as wl-shook's
  exporter quotes it). The board's outline is (0, 0) to (425, 180) in KiCad's frame, y down, so
  a part at KiCad (x, y) is at (x, 180 - y) here. The Gerbers keep KiCad's frame: the
  committed board sets no drill/place origin, and the board is not changed for its exports.
  Rotations are KiCad's, unchanged.
- **Parts quantities on a 1-board order.** PCBWay's [assembly FAQ](https://www.pcbway.com/assembly-faq.html)
  (read 2026-12-06) asks consigned and kitted orders for at least 50 pieces, and 30 over the
  quantity used, of each 0603-1206, SOT, SOD or MELF passive or diode, and 1-5 spare
  expensive parts; for turnkey it "will buy more for the same purpose". A 1-board quote is
  therefore well above one board's worth of parts. No part is consigned:
  PCBWay sources the MDR68s too (§0 item 8).
- **Assembly size**: PCBWay assembles boards up to **250 × 500 mm** (assembly capabilities);
  425 × 180 mm fits with 70 mm to spare on the short side, so rails along the long edges fit.
  The board carries three fiducials (§0 item 7).
- **Stock to watch at quote** (DigiKey and element14, 2026-12-13): `TPS7A4901DGNT` (`U3`) had
  **none at DigiKey** (26-week lead) while the DGNR reel, the same part, was stocked at Farnell
  and Newark (3,670): the line's Description names both, so PCBWay's buyer may take either.
  `SN74AHCT541PWRG3` is **Last Time Buy** at DigiKey (916). `RT0603BRD0711KL` (`R47`) had none
  at DigiKey and 4,780 at Newark. `GRM1885C1H221JA01D` (`C57`) is Not For New Designs at
  DigiKey (47,920 in stock); its line allows a C0G substitute. `618037231421` (`J19`): 35 at
  Newark and 35 at Farnell. Everything else checked was stocked in thousands.

## 1b. PCBWay: the Substitutes column, and the generic headers

The user's decision of 2026-12-06: let PCBWay pick the generic 2.54 mm headers, give each
a common, well-stocked part, and add a Substitutes column to the PCBWay BOM. Rev B keeps it.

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
converters; every diode and LED; both fuse lines (`F4` rests on §5a's datasheet check); the
locked passives `C161`, `C162` (2 kV across the Intan barrier) and `L1`; the sixteen 0.1 %
thin-film resistors (nine 10.0k, six 19.6k and `R47`'s 11.0k); the MDR68s, the BNCs and the
DB37 `J19` (§1c). Where the sources ask a dielectric the spec says so ("X7R required, not
X5R"; "C0G required" for the TIA's 22 pF and, in rev B, for `C54`-`C57`, the microphone
filter, C0G 5 % by the rev B design §5), since that is the substitution a buyer would
otherwise make. The packaging twins (`U3`; `U5`-`U7` and `U14`; `U8`-`U11`, `U15` and `U70`-`U74`) are No, and their
Descriptions name the other reel of the same part, which a buyer may take (ruling 147). The
parts map holds the decision per row (`Substitutes`, `Spec`); the exporter refuses a fitted
part with neither Yes nor No, a Yes with no Spec, and one MPN given two Specs.

**How the 78 lines came out: 43 Yes (365 parts), 35 No (149 parts).**

| | Lines |
|---|---|
| Yes | the ceramic capacitor lines (1-12), the C0G microphone capacitors among them (7-10); the bead (21); the six header lines (22, 25, 26, 27, 29, 30); every 1 % resistor line (32-41, 44, 45, 47-58) |
| No | `C161`, `C162` (13, 14); `SS14`, BAT54SLT1G, BAV199LT1G, the LEDs (15-18); the polyfuses (19, 20); MDR68s (23); BNCs (24); `J19` (28); `L1` (31); the 0.1 % resistors (42, 43, 46); every IC and both converters (59-78) |

**The headers.** Rev B has 13 references on 6 footprints: `J1`, `J7`, `J8`-`J12`,
`J18`, `J28`, `J30`, `J32`, `J52`, `J53` (rev A's `J54` and `J55` are not in rev B). The documents name no part for any of them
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
| `J52`, `J53` | `PinHeader_1x03_P2.54mm_Vertical` | PRPC003SAAN-RC | 3 positions, 1 row, straight, THT; a 3- or 4-pin PC fan plug seats on it (spec §9.5, M-18); `procurement-check.md`:60 checked this very part (0 in stock then, 2026-08-15) | "CONN HEADER VERT 3POS 2.54MM", 50,682 in stock, $0.10 |

Sources: DigiKey's product pages, reached by MPN
(`digikey.com/en/products/result?keywords=<MPN>`; `PRPC020DAAN-RC` is
[2775274](https://www.digikey.com/en/products/detail/sullins-connector-solutions/PRPC020DAAN-RC/2775274)),
and Sullins' drawings as DigiKey links them,
[11635](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/386/xRxCzzzSxxN-RC_ST_11635-B.pdf)
and [11636](https://drawings-pdf.s3.amazonaws.com/11636.pdf). With Substitutes Yes, PCBWay
may fit any maker's equal; the Spec says what equal means.

## 1c. `J19`, the DB37: Würth 618037231421

**Rev B: `J19` is Würth Elektronik `618037231421`** (rev B design §3, the user's of
2026-12-07): it is stocked, where the Amphenol `L717SDC37P1BCH4F` chosen for rev A on
2026-12-06 is stocked nowhere. Würth's datasheet ([618037231421](https://www.we-online.com/catalog/datasheet/618037231421.pdf),
rev 002.001, 2023-12-01), as read for rev A (the table below): WR-DSUB male, angled, hex
screws 4-40 UNC, its flange's front face **10.22 ±0.2 mm** from the near row against the
footprint's 10.30 (−0.08, inside Würth's own tolerance), 2.84 mm rows, 2.77 mm pitch, 63.5 mm
between its Ø3.2 harpoon holes on the mid-row line, flange 69.32 mm. Its pattern puts "EDGE OF
PCB" at 10.22, flush with the flange front; its recommended pin hole is Ø1.09. It is on the
PCBWay BOM with **Substitutes No**, and hand-fit on JLCPCB's side. Stock on 2026-12-13: 35 at
Newark, 35 at Farnell.

**The board follows Würth's pattern (ruling 156, the user's R38 of 2026-12-13).** `J19` stands
0.32 mm farther in than KiCad's stock footprint put it. Its near row (contacts 20 to 37) is
**10.22 mm** from the board edge, on Würth's "EDGE OF PCB" line, so the flange's front face
is flush with the edge and no longer 0.12 to 0.52 mm proud into the back panel. Its 37
contact holes are **Ø1.1** (Würth recommends 1.09) in the stock 1.6 mm pads, a 0.25 mm
ring. The two harpoon holes stay Ø3.2 plated. The footprint is
`wl-sync:DSUB-37_Pins_Horizontal_P2.77x2.84mm_EdgePinOffset9.90mm_Housed_MountingHolesOffset11.32mm_Drill1.1mm`,
KiCad's stock part with those 37 drills changed and nothing else. The description below is
of the stock footprint, as read for rev A.

Rev A's choice and the search behind it, kept for the record (it is where the Würth's figures
were read):

**What it must mate with.** ACCES I/O's [USB-AO16-16A manual](https://accesio.com/MANUALS/USB-AO16-16A.pdf)
(the one the design cites; the -8A shares its connector, SPEC §3.2 note): "Analog outputs on
female 37-pin D type connector"; "Both J1 (Female, Analog signals) and P4 (Male, Digital
signals) have female 4-40 UNC jack-screws"; and among its accessories "CAB37MF-36 36 inch flat
ribbon cable Male to Female". So the card's J1 is a DB37 **female** with 4-40 female
jack-screws, and the board's `J19` is a DB37 **male** ("Pins", as the footprint and the symbol
`ACCESIO_AO16_DB37M` say), joined by a male-to-female cable such as CAB37MF-36. The part
wanted: DB37 male, standard density, right angle, board-mount through-hole, with 4-40 UNC
female threads (inserts or jack-screws) for the cable's screws.

**What the footprint was** (read from `breakout.kicad_pcb` before ruling 156; since then
the rows are 0.32 mm farther in, at 10.22, 11.64 and 13.06 mm, J19 is at (321.33, 13.06),
and the contact holes are 1.1 mm): KiCad's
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

## 1d. `J4`, the reward button: CIT CH1NASS, a changeover switch, panel-mounted

**Changed 2026-12-23 (ruling 193):** the button must be a changeover switch, with three wires. A noisy or shorted
wire then cannot look like a press. It replaces E-Switch `PV6F240SS` (one contact), the user's choice of 2026-12-06.

- **`CH1NASS`** (CIT Relay & Switch): momentary, solder lugs, 16.0 mm hole, 17.85 mm bezel, nut 19.0 mm across flats,
  **35.65 mm deep with its lugs** (the old button: 20.0 mm). DigiKey: 40 in stock, $12.62, Active, 2026-12-23. **Buy it
  early.** Alternatives, both changeover: E-Switch `PVB3F2B0SS3R1` (929, $20.62), C&K `8121SHZGE` (2,814, $18.09).
  Check the hole and the depth of either.
- **Wires:** `J4` on the board is three wire holes. **Go by the names on the switch, not its numbers:**
  CIT terminal 2 (NO) to hole 1, 3 (NC) to hole 2, 1 (COM) to hole 3. Hole 2 is ground.
  **Number to number is the order that looks dead and is unsafe:** a wire that then touches ground gives doses.
- **Check it before the box is used, and again whenever the button or a remote is replaced:** the two-hold check in
  `docs/breakout-rev-b-followups.md`. A button wired in another order can give doses with nobody touching it.
- **The remote** needs the same kind of switch and two coaxial leads: its NO on `J5`'s first port, its common on the
  second, its NC to the shells. **With no remote, fit a BNC shorting cap on the second port.** Without the cap the
  panel button gives nothing.
- The button belongs on the front face (M-19), in the front window's insulating sub-plate, 3.0 mm thick
  (`panel-elevations.md`), recessed "so a sleeve or cable cannot dispense fluid" (SPEC §3.1). The room behind the
  panel for 35.65 mm is not checked yet.
- **It is chassis furniture, not a board placement:** bought with the panel hardware and wired at build, **off the
  PCBWay turnkey order** (`PCBWay` "off" in the parts map, like `J56`), and in neither JLCPCB file. The parts map still
  names the old button: correct it when this folder is next generated.

## 1e. `SW2`, the dose dial, and its knob: panel-mounted, hand-fitted

**Decided [the user, 2026-12-23]** (ruling 192): the dial sets how many doses one press of the button
gives, 1 to 8, and ships at **4**. Like `J4` it is chassis furniture: **off PCBWay's turnkey order**, bought
with the panel hardware and wired at build. `SW2` on the board is four wire holes. When this folder is next
generated, give `SW2` `PCBWay` "off" in the parts map, as `J4` has.

- **Dial:** Grayhill `26ASD45-01-1-AJS`, 8 positions at 45 degrees, binary. DigiKey GH3075-ND, 760 in stock,
  $36.50, 2026-12-23.
- **Knob:** Keystone `8567`, black, 0.125 in shaft, 12.8 mm across, two 4-40 set screws, a line on its side.
  DigiKey 36-8567-ND, 337 in stock, $14.39, 2026-12-23.
- **Panel hole:** 6.5 mm with two flats 5.3 mm apart, so that the dial cannot turn [engineering judgment], for
  its 1/4-28 bushing. The dial goes near the button; the room there is not checked yet.
- **Wires:** the dial's common, 1, 2 and 4 to `SW2`'s pads `C`, `1`, `2`, `4`. Its terminal 8 stays empty. **Check
  for shorts to ground before power:** a line shorted to ground gives more doses than the dial shows (4 can
  become 8). An open line only gives fewer.
- **Fit the supplied stop pin between 8 and 1**, or the dial turns from 8 straight to 1.
- **Mark the panel 1 to 8**, with 4 as the shipped setting, and set the dial to 4. At 1 all three contacts are
  open: set the knob's line there.

## 2. The files, and how to make them again

| File | What |
|---|---|
| `gerber/breakout-F_Cu.gtl`, `-In1_Cu.g1`, `-In2_Cu.g2`, `-In3_Cu.g3`, `-In4_Cu.g4`, `-B_Cu.gbl` | copper, L1 to L6 (S-1, S-3): F.Cu, the ground plane, two signal layers, the power plane, B.Cu |
| `gerber/breakout-F_Paste.gtp`, `-B_Paste.gbp` | paste (the bottom is empty) |
| `gerber/breakout-F_Silkscreen.gto`, `-B_Silkscreen.gbo` | silkscreen, mask subtracted |
| `gerber/breakout-F_Mask.gts`, `-B_Mask.gbs` | solder mask |
| `gerber/breakout-Edge_Cuts.gm1` | the outline and the isolation slots (B-5) |
| `gerber/breakout-job.gbrjob` | the Gerber job file (it carries the stack-up) |
| `gerber/breakout-PTH.drl`, `-NPTH.drl` | Excellon, mm: plated holes, and unplated (the mounting holes, the IO Board standoffs, the MDR68 bosses) |
| `gerber/breakout-PTH-drl_map.gbr`, `-NPTH-drl_map.gbr` | the drill maps |
| `breakout-gerber-jlc.zip` | the 18 files above (13 Gerbers, the job file, 2 drill files, 2 maps), for the upload to either fab |
| `breakout-pos.csv` | KiCad's position file, every placed footprint, mm, KiCad's frame |
| `breakout-bom-pcbway.csv` | **the order's BOM**: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type, Substitutes (§1a, §1b) |
| `breakout-cpl-pcbway.csv` | **the order's centroid**: the BOM's SMD parts, mm, from the board's lower-left corner (§1a) |
| `breakout-bom-jlc.csv` | JLCPCB's BOM, comparison only: Comment, Designator, Footprint, LCSC Part # |
| `breakout-cpl-jlc.csv` | JLCPCB's CPL, comparison only: Designator, Mid X, Mid Y, Layer, Rotation, KiCad's frame |
| `breakout-sourcing-jlc.csv` | every part of the schematic, who places it and why |
| `jlc-parts.csv` | the hand-kept map from each part to its maker's part, LCSC number and placement (input); `JLC MPN` names the part JLCPCB places when it is not the design's (rev B: the SN74AHCT541's other reel); `Substitutes`, `Spec` and `PCBWay` serve the PCBWay list alone (§1b; `PCBWay` "off" on `J56`'s and `J4`'s rows) |
| `jlc-dfm.kicad_dru` | rev A's DRC rules at JLCPCB's figures (§4); not re-run for rev B |
| `sources/pcbway-stackup-6L-1.6mm-1oz-1oz-2026-12-12.json` | PCBWay's published 6-layer builds, transcribed (§3) |
| `sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json` | rev A's JLCPCB stack-up data, as fetched |

All but `jlc-parts.csv`, `jlc-dfm.kicad_dru` and `sources/` are written by one command, from
the committed board and schematic:

```bash
python3 hardware/gen/export_fab.py
```

It needs `kicad-cli` (KiCad 10.0.5) and nothing else. **It refuses a board whose copper
layers are not the six it plots** (`check_copper()`): rev B's In3 and In4 once had no Gerber.
The Gerbers follow JLCPCB's KiCad guide ([Gerber and drill files in KiCad 8](https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-8),
read 2026-12-05), which PCBWay's upload accepts as well: every copper layer, Protel
extensions, mask subtracted from silkscreen, Excellon in mm with decimal zeros and absolute
origin, alternate drill mode, PTH and NPTH apart, a map. **One departure:** the guide asks to
check zone fills before plotting. This never refills: the fills are the routing driver's, and
a refill rewrites them (fab-look A4). The tools' write-time stamps are fixed, so the same
board gives the same bytes, and `tests/hardware/test_export_fab.py` fails when a committed
output no longer matches the board or the schematic. **That test needs `kicad-cli`, and is
skipped where it is missing, CI included**: stale fab files are caught only on a machine with
KiCad 10.0.5, so run the suite there after any change to the board. A KiCad upgrade fails it by
design (the version is in every file's header); regenerate then. The tests that read only the
committed files (the BOM's lines, the parts map, the plated holes' spacing, each copper
layer's Gerber) run everywhere.

The board itself is rebuilt by `hardware/gen/route_breakout.py build` (`../routing-brief.md`
§1); rebuild before exporting if the generator or a route file changed.

## 3. The stack-up

PCBWay's published 6-layer, 1.6 mm build for finished 1 oz outer and 1 oz inner copper, its
**no. 2**, the one for inner layers of 40 to 60 % copper ([multi-layer laminated
structure](https://www.pcbway.com/multi-layer-laminated-structure.html), read 2026-12-12;
transcribed in `sources/`; `../constraints.md` S-3, ruling 122). The board file carries it
(`gen_breakout_pcb.py`, `STACKUP`).

| Layer | Material | mm |
|---|---|---|
| F.Cu (L1) | copper, 0.5 oz base plated to 1 oz | 0.035 |
| | prepreg 7628, RC 46 %, Dk 4.74 | 0.1785 pressed (0.196 raw) |
| In1.Cu (L2), ground | copper, 1 oz | 0.035 |
| | core, Dk 4.6 | 0.43 |
| In2.Cu (L3), signal | copper, 1 oz | 0.035 |
| | prepreg 7628, RC 46 %, Dk 4.74 | **0.161** pressed as published (0.196 raw); about 0.127 against two bare faces (S-3) |
| In3.Cu (L4), signal | copper, 1 oz | 0.035 |
| | core, Dk 4.6 | 0.43 |
| In4.Cu (L5), power | copper, 1 oz | 0.035 |
| | prepreg 7628, RC 46 %, Dk 4.74 | 0.1785 pressed (0.196 raw) |
| B.Cu (L6) | copper, 0.5 oz base plated to 1 oz | 0.035 |
| | after lamination / finished | 1.55 / 1.65, ±10 % |

Inner copper is 35 µm, so `../constraints.md` §4's inner-layer widths stand as written (rev
A's 30 µm JLCPCB figures do not apply). Nothing is impedance-controlled. The questions for the
order are §0 items 2-4.

## 4. DFM against JLCPCB's published capabilities (rev A's board)

**This section was measured on rev A's board (4 layers, 430 × 240 mm) on 2026-12-05 and has
not been re-measured for rev B.** Rev B's DFM check against PCBWay's figures is Task 14's
pre-fab review. The table is kept because its method (pcbnew measurements, DRC at the fab's
figures as rules, `jlc-dfm.kicad_dru`) is the one to repeat, and its rulings (the 0.8 mm text,
the same-net gaps) were the user's.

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
  narrowest gaps (the notches where two italic strokes meet) 0.17 mm, over PCBWay's 0.15 mm
  least line; the open circle's ring is 0.75 mm.
- **The caption** `wl-xtick breakout` (the user, 2026-12-23; `wl-sync breakout` before), lower case like the wordmark, KiCad's stroke font,
  2.5 mm, 0.375 mm stroke, one clear space under the lockup, its left edge on the
  wordmark's.
- **Where (rev B, task 6)**: the art box is board x 278.1 to 412.0, y 104.0 to 133.5
  (`LOCKUP_AT`), mirrored so it reads from the back, in the AGND region between the back
  analog section and the NI buffer bank, clear of `H6` and `FID2`; its clear space and the
  caption are reserved before parts are placed (`gen_breakout_pcb.py`, `lockup_reserve()`).
- **Render**: `kicad-cli pcb render --side bottom` (the fab-prep report gives the path).

## 5. Assembly: who places what

`breakout-sourcing-jlc.csv` lists all 555 parts of rev B's schematic. Of them:

- **480 are surface-mount parts a fab places**: every line of the JLCPCB comparison BOM and
  CPL, and the SMD lines of PCBWay's.
- **36 are through-hole or panel parts**: the 14 dual BNCs, the four MDR68s (sourced by PCBWay,
  §0 item 8), `J19` (DB37), the 13 2.54 mm headers, the reward button `J4`, the chassis stud
  `J56`, and the two through-hole DC/DC converters `U2` (IH1215D) and `U63` (TMR 1-0511).
  PCBWay fits all but `J4` and `J56` (§1a); on JLCPCB's side all 36 are hand-fit.
- **12 are DNP** (D-2), none on either BOM: `U62`, `C135`, `C136`, `FB3`, `R120`, `R121`,
  `R170`, `R196`, `R197`, `R224`, and `R258`/`R259` (the IH1215D preload positions, 2010).
- **27 have no part**: `TP1` to `TP7` are bare plated pads, `TP8` to `TP23` bare SMD pads
  (rev B's probe points), `NT1` to `NT4` net ties.

**The JLCPCB comparison BOM**: 67 lines by LCSC part (JLCPCB's library, jlcsearch,
2026-12-13): 19 Basic (275 parts), 1 Extended "preferred" (2), 42 Extended (198) and 5
unmatched (5): `C54`, `C56`, `C57` (Murata C0G parts LCSC does not list), `C162` (KEMET
C1808C221KGRACTU, 2 kV, never an ordinary 220 pF) and `R47` (RT0603BRD0711KL). JLCPCB places
SN74AHCT541PWR (C50989) where PCBWay buys the PWRG3 reel, LCSC listing no PWRG3 (ruling 147).
Two schematic values that map to one part share its line: "10.0k / 10k" (C25804). The
sourcing CSV keeps one line per value, with each line's reason.

**Rotation.** Both centroids carry KiCad's rotation unchanged. The parts map marks "yes" under
"Rotation check" each family whose rotation or polarity an assembler should confirm: SOT-23
(the 37 BAT54SLT1G and two BAV199LT1G), SOT-223 (`U1`), TSOT-23-5 (`U4`), SMA (`D1`, `D2`,
`D44`), TO-252 (`Q9`, `Q10`), the SOIC parts, the TSSOP-20 buffers, MSOP-10 (`U55`), HVSSOP-8 (`U3`), and the six
LEDs, whose cathode is pin 1 (§0 item 6).

### 5a. `F4`: 1206L110THYR, and the +5 V budget at 26 LEDs

`F4` is the +5 V input polyfuse (finding M7, `hardware/README.md`, "Main input fusing";
`hardware/datasheet-params.toml` `[polyfuse_1206l110]`, `[polyfuse_1206l110thyr]`). **Rev B
orders Littelfuse 1206L110THYR on both lists** (rev B design §5, the rev-A BOM fixes the user
approved on 2026-12-07; ruling 145): the PCBWay list kept 1206L110-C until then, and the part
is now sold under the TH number (the datasheet's note, below).

**Not re-rated** (`[plus5v_budget]`, the arithmetic in full; ruling R1; re-derived for rev B
three-sided Task 6, ruling 161 (l) and (m), 2026-12-19, when `Q10`, a PFET, replaced `D3`). At
rev B's 26 lit optocoupler LEDs (design §4a item 11: 24 NI and 2 Intan; 25 through 301 Ω sunk by
a '541, one, `R179`, 274 Ω sourced), each at its best-case maximum, the LEDs draw 334.4 mA
(25 × 12.81 + 14.08); the logic and regulator share, rev A's 155 mA re-derived at `+5V`'s 5.10 V
top to 156 mA, and the TMR 1-0511's input, 120 mA, are carried as upper bounds (rev B only
removes load from them). The rail's bound is **610 mA**. Its typical, 413 mA, is an estimate: the
LEDs' 259.9 mA is derived, but the logic share's 70 mA is rev A's 392 mA typical less 30 LEDs at
10.72 mA, and how rev A split its 392 mA is not recorded. F4's hold at the box's 35 °C operating
ambient interpolates the 2022 sheet's derating row for 1206L110TH between its 20 °C (1.10 A, the
rating's own "20°C still air") and 40 °C (0.92 A) columns: 1.10 − 0.18 × 15/20 = **0.965 A,
1.58×** the bound. The series drop is now `F4` plus `Q10`, 0.045 V at most. **`R179` stands at
274 Ω**: 8.51 mA worst and 14.08 mA best, inside its 8–15 mA window (257.1–291.4 Ω); the 25 sunk
LEDs at **301 Ω** give 8.60 to 12.81 mA (window 257.1–323.6 Ω). The earlier values, 249 Ω and
237 Ω, were sized against `D3`'s 0.4 V drop: without it they would give 15.5 and 16.3 mA, over
the ACSL's 15 mA absolute maximum, so **do not substitute them**. A corner outside that method,
reported and not designed to: at 1206L110THYR's R 1max (0.210 Ω, up to an hour after reflow or a
trip) `R179` gives 8.13 mA, still over the 8 mA guardband.
`tests/hardware/test_netlist.py` reads the figures from the TOML, and
`test_fab_readme_led_resistors_match_the_bom` checks the values above against the BOM.

What the circuit relies on in the fuse: a hold current that clears the rail's maximum at 35 °C;
a voltage rating above +5 V; the 100 A fault current; its `R_min` (0.040 Ω), which sets the
series drop feeding the optocoupler LEDs; the 1206 body on the stock 1206 fuse footprint. Rev
A's comparison, which put 1206L110THYR on the JLCPCB list on 2026-12-06; the 1206L110THYR
column was re-read on 2026-12-13 against the 2022 sheet, which gives the same figures:

| | 1206L110-C | 1206L110THYR |
|---|---|---|
| Source | Littelfuse 1206L series, Electronics Designers Guide, ©2006 ([farnell.com/datasheets/48531.pdf](https://www.farnell.com/datasheets/48531.pdf), the copy `datasheet-params.toml` cites) | Littelfuse 1206L series datasheet, "Revised: GD. 06/21/22" ([farnell.com/datasheets/3767642.pdf](https://www.farnell.com/datasheets/3767642.pdf), read 2026-12-13; littelfuse.com refuses scripted downloads). Rev A read the 03/22/17 revision JLCPCB links from C126818's page |
| Hold current, 20 °C still air | 1.10 A | 1.10 A |
| Hold, 40 °C (35 °C interpolated) | 0.92 A (0.97, from 23 °C) | 0.92 A (0.965, from 20 °C: no 23 °C column) |
| Trip current | 2.20 A | 2.20 A |
| V max | 6 Vdc | **8 Vdc** |
| I max (fault, at V max) | 100 A | 100 A |
| Pd, tripped | 0.8 W ("max.") | 0.8 W ("typ.") |
| Time to trip | 0.30 s max at 8.00 A | **0.10 s** max at 8.00 A |
| R min | 0.040 Ω | 0.040 Ω |
| R 1max (1 h after trip or reflow) | 0.180 Ω | **0.210 Ω** |
| Marking | H | H |
| Package | 1206: 3.0-3.4 × 1.5-1.8 mm, 0.75-1.00 mm thick | 1206: the dimension table gives length and width once for the series, 3.00-3.40 × 1.50-1.80 mm; **0.30-0.60 mm thick** ("TH", thin profile) |

The datasheet's note 1 (2022 sheet): "Some older references to these devices may include
"–C" in the Part Number. The "–C" should be omitted when placing new orders for the
device." **They match on everything the circuit relies on**, so it is `F4` on both lists (C126818
at JLCPCB). What differs is no worse for this circuit: 8 V covers +5 V with more room; tripping
faster at 8 A is the fuse's job; the thinner body sits on the same pads, and nothing is under
or over it. One figure moves the wrong way and is noted, not relied on: R 1max, the most
resistance after a trip or reflow, is 0.210 Ω, not 0.180. F1's LED budget uses `R_min`, and
so does `datasheet-params.toml`; the post-reflow corner is the one above.

## 6. What still waits

- **Task 14**, rev B's pre-fab review, and the user's sign-off after it.
- **The order notes of §0**, put to PCBWay: the stack-up questions (items 2-4), the plugged
  vias under `U3` (item 5), the LEDs' cathode mark (item 6), the MDR68s' source (item 8),
  the two hole-to-hole spacings (item 11), nylon at `H1` and `H2` (item 12) and `C295` by hand after reflow (item 13).
- **`C295`'s solder profile, land and height**, against the maker's drawing, before the order (item 13).
- **The stock to watch** (§1a): `U3`'s DGNT reel (none at DigiKey; the DGNR reel is the same
  part), the SN74AHCT541PWRG3 (Last Time Buy), `R47`'s RT0603BRD0711KL, `J19`'s 35-piece
  stock.
- **Rev B's DFM against PCBWay's figures** (§4 is rev A's).
- **The panel drawings**, after the cable coupon test-fit; `J4`'s button (`CH1NASS`) and
  `J56`'s stud are bought with the panel hardware (§1d).
- **Open question 8's remainder**: corner radius, standoffs' material, stiffness,
  impedance control. The IO Board's standoffs at `H1` and `H2` are decided: nylon, with nylon
  washers (§0 item 12, ruling 154). Task 15, the enclosure, carries this into its hardware
  list.
