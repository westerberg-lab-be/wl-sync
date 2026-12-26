# Breakout board: layout constraint set

This is the constraint set for plan Task 14, Step 2. It covers layout only: what a person
driving pcbnew must respect, and where each rule comes from. The floorplan (Step 1) and the
CM5 placement decision (Step 1b) are separate documents, and a constraint that waits on one of
them says so. Nothing here was measured on hardware, and no `breakout.kicad_pcb` exists yet.

It was merged on 2026-11-20 from two independent drafts and a scored comparison of them, then
re-checked against the repository as it stands after layout task L1 (commits `26b9ec1` and
`155ffc6` on `breakout-layout`), which drew `U63`'s input filter, `J19`'s shell position and
the `U3`/`U4` PowerPAD.

## How to read this

**Every constraint has an ID, the rule, and its source.** A source is a `file:line`, a key in
`hardware/datasheet-params.toml`, or a named standard. A rule the sources do not give is
marked **[engineering judgment]** with its reason. Treat those as proposals to accept or
change, not as requirements the design already carries. Where the sources lack a value, the
text says "not in the sources" and gives none.

**Line numbers are those of the commit that added this file.** Three sheets were regenerated
by L1 (`power`, `analog-frontend`, `opto-intan`), and in them each line of an on-sheet note is
its own `(text ...)` element, so a note is cited by the line that carries the quoted words.

| Short | File |
|---|---|
| PLAN | `docs/superpowers/plans/2026-08-13-breakout-pcb.md` |
| SPEC | `docs/superpowers/specs/2026-08-13-syncbox-breakout-pcb-design.md` |
| NET | `hardware/breakout/netlist-contract.json` (a component's value line, or a net's first line) |
| TOML | `hardware/datasheet-params.toml` (cited as `[section].key`, with the line) |
| DR | `hardware/breakout/design-review.md` |
| PA | `hardware/breakout/parametric-audit.md` |
| PE | `hardware/breakout/panel-elevations.md` |
| FT | `hardware/breakout/frame-time-inputs.md` |
| LO | `hardware/breakout/line-out-and-pfi-copy.md` |
| F6 | `hardware/breakout/f6-review-brief.md` |
| D3 | `hardware/breakout/d3-panel-thickness.md` |
| MULE | `hardware/mule/floorplan.md` |
| ASM | `hardware/assembly-checklist.md` |
| MURATA | Murata reference sheet *GA342DR7GF221KW02-B0B* (4520M/1808, 220 pF; "as of Apr.3,2026"), cited by page. It is not in this repository. |
| GENPWR | `hardware/gen/gen_breakout_power.py` |
| GENOI | `hardware/gen/gen_breakout_opto_intan.py` |
| CHKOI | `hardware/gen/check_breakout_opto_intan_netlist.py` |
| sheet names | `hardware/breakout/sheets/<name>.kicad_sch` |

**Footprint geometry for stock parts is a measurement, not a source document.** The pad
positions quoted for the SOIC-16, the three DC/DC converters, the 1808 capacitor and the
MSOP-10 were read from the KiCad 10.0.5 library files the sheets name. Those files are not in
this repository. A different library version could move the numbers, so re-check them against
the footprints in the board file. Each such number is labelled where it appears.

**The project file carries no net classes or design rules.** `breakout.kicad_pro` has only the
keys `board` and `schematic`. Every width and clearance in §4 is therefore new, and most are
judgment.

---

## 0. Gates and precedence

| ID | Constraint | Source |
|---|---|---|
| GT-1 | Layout does not begin until a person has completed the sign-off block in `design-review.md`. As read for this document, the reviewer, date, decision and signature fields are blank. **2026-11-20:** approved for layout by the user (2026-11-20); the checklist confirmations were not given; dimensions are taken from manufacturer drawings (R46). The block records the user's words. | DR:35–37; the Sign-off block, DR:372–390 as the file stands on 2026-11-20 |
| GT-2 | Take the connector faces from SPEC §9.6 and `panel-elevations.md`, not from PLAN's Task 14 Step 1. The plan puts the rig-facing connectors on the front and the MDR68s, Intan BNCs, inlet and Pi cutouts on the rear. SPEC §9.6 says "The front/rear assignment was backwards" and reverses it, and PE was drawn from the corrected version. SPEC §9.4's own sentence "Rig-facing connectors front, equipment-facing rear" predates the correction in the same way. | PLAN:873–878 (the stale text); PLAN:880–899 (the dated note, recording the ruling of 2026-11-20 that the spec wins); SPEC:789–799; PE:17–25; SPEC:767 |
| GT-3 | Where a sheet's text note disagrees with the netlist, the netlist governs. Known stale notes: (a) opto-intan still says `ISO_5V` comes from an `LD1117S50`, but the netlist has `U63`, a `TMR 1-0511`; (b) pi-interface still lists GPIO18 and GPIO19 as camera trigger outputs, but `J7` pins 12 and 35 are unconnected and the cameras free-run; (c) analog-frontend still gives the photodiode stage as Rf = 1M and Cf = 3.3 pF, but `R38`/`R40` are 180 kΩ and `C48`/`C50` are 22 pF; (d) the power generator's docstring calls the 3.3 V regulator "U2", and in the netlist it is `U1`. | **[engineering judgment]** No document states a precedence, and the netlist contract is the one artefact a test regenerates and compares on every run. Stale notes: `opto-intan.kicad_sch`:3460 against NET:558 and SPEC:507–511; `pi-interface.kicad_sch`:3348 and :3578 against NET:226 and SPEC:156, 171; `analog-frontend.kicad_sch`:3190 against NET:302, 304, 52, 54 and PA:236, 503; GENPWR:621 against NET:496 |
| GT-4 | Do not route any dual-BNC pad until pad 1 is confirmed as port A's centre conductor and pad 2 as its shell (and pads 3 and 4 likewise for port B), from the 3D model or by continuity on a sample. **2026-11-20 (R46), largely settled from a drawing:** the sibling 31-6576 rev B, Detail A, labels the middle hole of the three-hole row (pad 1) "HIGH PORT SIGNAL", the single hole nearer the face (pad 3) "LOW PORT SIGNAL", and the row's two ends (pads 2 and 4) the ports' grounding contacts, as the L4 re-review read it. So pads 1 and 3 are centres and 2 and 4 shells: the swap this gate fears is ruled out. Two things remain. Pad 1 is the UPPER port, where the footprint's note says lower, which changes which panel hole carries which signal and so the panel labels (M-20), not the circuit. And which of pads 2 and 4 is the upper port's ground depends on the view's side; a swap there exchanges two shields of one domain. **2026-11-21 (ruling R11, `parametric-audit.md`), both settled from the drawings, and this gate no longer holds routing:** Detail A was rendered and read again and says the above; the labels follow it, so port A (pads 1 and 2) is the upper port and port B (pads 3 and 4) the lower; and 31-6575 rev A's rear view draws the upper port's ground tail on the side that is pad 2, so the shell pairs are as numbered. A continuity check on the first built box is what remains (`hardware/assembly-checklist.md`). The two 2.01 mm holes are post-mount holes, not ground terminals (X-6). The roles were inferred from one third-party footprint. If they are wrong, every BNC channel drives its shield and grounds its centre, with a clean netlist and a clean ERC, and the cost is a respin. **Lifted 2026-11-21 (R11):** the row above is kept as written, and two of its sentences no longer hold: the roles are now read from Amphenol's own drawings, not "inferred from one third-party footprint". | F6:17–52. Making it a gate on routing was **[engineering judgment]**: the source asks the question. As of 2026-11-21 the repository closes it from the drawings: `parametric-audit.md` R11; `datasheet-params.toml` `[bnc_dual_isolated]` (both drawings' sha256). Open question 12's "who confirms it" is answered the same way, with the first-box continuity check outstanding. |

---

## 1. Board and stack-up

| ID | Constraint | Source |
|---|---|---|
| S-1 | **Rev B: six copper layers**, in the order signal / GND / signal / signal / power / signal (L1 to L6: `F.Cu`, `In1.Cu`, `In2.Cu`, `In3.Cu`, `In4.Cu`, `B.Cu`) **[the user, 2026-12-12]** (ruling 122). Each signal layer's nearest plane is its reference: L1 and L3 refer to L2, L4 and L6 to L5 (ruling 124). In this document an L number is this stack's, except in text marked as rev A's. Rev A, and rev B until 2026-12-12: four copper layers, signal / GND / power / signal. | The six layers: the user's choice of 2026-12-12, on task 11k's trials, because stage 11 does not fit two signal layers. The four: PLAN:919; SPEC:767–769 |
| S-2 | The outline is nominally 430 × 240 mm. Do not freeze the depth until the dual BNC's protrusion through the panel is measured, because that protrusion sets the board's set-back from each panel. **Rev B (2026-12-07):** 425 × 180 mm, from the back edge's sourced allotments and the left column's depth (`floorplan.md` §R.2, §R.3; ruling 73). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | SPEC:767–769; PLAN:867; PE:125–128; DR:226–230 |
| S-3 | **Rev B (2026-12-12, ruling 122):** board thickness 1.6 mm, 1 oz copper on all six layers, ENIG finish, made by PCBWay. The build is PCBWay's published 6-layer, 1.6 mm, finished 1 oz outer, 1 oz inner one, its no. 2 (for inner copper over 40 and up to 60 %; rev B's four inner layers average about 47 %): copper 0.035 (plated) / 7628 prepreg 0.1785 / L2 0.035 / core 0.430 / L3 0.035 / 7628 prepreg 0.161 / L4 0.035 / core 0.430 / L5 0.035 / 7628 prepreg 0.1785 / copper 0.035 mm. PCBWay gives 1.55 mm laminated and 1.65 mm finished, ±10 %. The board file carries it (`gen_breakout_pcb.py`, `STACKUP`). **What it does to the currents:** inner copper is 35 µm, so §4's inner figures stand as written, and the 30 µm ones below are rev A's: N-1 0.89 mm at 1.1 A, N-3 0.78 mm at 1.0 A, N-10 about 83 squares. The thinner dielectrics do not change them: §4's inner curve is for a conductor inside the laminate at any depth. **What it does to the isolation between layers:** the least dielectric between two layers is L3 to L4's one ply of 7628, 0.161 mm as published and about 0.13 mm pressed against two nearly bare layers (below), against rev A's 1.03 mm core between its inner layers. Within a domain that is ample: IPC-2221 B1 asks 0.1 mm for 31 to 100 V, and the most any two nets of a domain can stand apart is about 60 V, a mis-plug against a rail (N-13). Between domains it is not relied on at all: every band, slot, keep-out and gap of §3 and G-9 is free of copper on all six layers, and S-6 keeps every plane, and B-7 and G-10 every track, over or under its own domain only. So no barrier voltage stands across a dielectric, and the barrier is the in-plane distance, as on four layers. **Questions for the order** (Open question 8): PCBWay's table fits inner layers of one copper ratio, and rev B's L3 and L4 are nearly bare between two nearly solid planes, so (a) does one ply of 7628 fill them, and what is the pressed L3 to L4 gap; (b) no copper thieving on any inner layer without our approval, and never inside a band, slot keep-out or gap of §3; (c) would a build with thin outer cores and a thick middle prepreg cost the same? It would cut N-17's coupling. **Rev A, 2026-12-05:** board thickness 1.6 mm, 1 oz copper on all four layers, ENIG finish, made by JLCPCB **[the user, 2026-12-05]**. The build is JLCPCB's own for that order, `JLC041611-7628` (its "No requirement" default for 4 layers, 1.6 mm, 1 oz outer, 1 oz inner): copper 0.035 / 7628 prepreg 0.203 / copper 0.030 / core 1.03 / copper 0.030 / 7628 prepreg 0.203 / copper 0.035 mm, 1.566 mm pressed. The board file carries it as its stack-up (`gen_breakout_pcb.py`, `STACKUP`). **The order must select 1 oz inner copper**: JLCPCB's 4-layer default is 0.5 oz inside. **JLCPCB's finished 1 oz inner layer is 0.030 mm, not 35 µm**, and every inner-layer figure in this document was computed at 35 µm (§4); at 30 µm N-3's inner width at 1.0 A is 0.91 mm (`FAN_RTN`'s 1.0 mm In2.Cu hop keeps 0.09 mm, accepted on 2026-12-05, `fab-look.md` R3), N-1's at 1.1 A 1.04 mm (no `INLET` track is on an inner layer), the +5V main path's at twice 615 mA 1.21 mm (its neck is 2.5 mm), and N-10's 41 mΩ is about 71 squares, not 83. Still open (Open question 8): the corner radius, the standoffs' material, whether 1.6 mm is stiff enough, and impedance control. | PCBWay, "Multi-layer laminated structure" (pcbway.com/multi-layer-laminated-structure.html, 6 layers, 1.6 mm, read 2026-12-12), transcribed at `hardware/breakout/fab/sources/pcbway-stackup-6L-1.6mm-1oz-1oz-2026-12-12.json`. The fab: the user's order plan (5 boards, 1 assembled, PCBWay). The pressed L3 to L4 gap: PCBWay's own figures are its raw ply less 35 µm for each copper face times the part of it that is bare (0.196 to 0.1785 and 0.161 at 50 %), which gives 0.127 mm for two bare faces. Rev A: **The user's decisions of 2026-12-05**: JLCPCB as the fab house (PCBWay only if JLCPCB cannot make or assemble the board, or offers a clearly better service), 1.6 mm, 1 oz copper on all four layers, ENIG. The build's figures: JLCPCB's impedance-template service, the data behind its impedance calculator and stack-up choice, queried for 4 layers, 1.6 mm, 1 oz/1 oz on 2026-12-05 and kept at `hardware/breakout/fab/sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json`; the copper weights and 0.5 oz default, jlcpcb.com/capabilities/pcb-capabilities (2026-12-05). The widths at 30 µm are the curve fit of §4 at that thickness. As written before the decision: "**[engineering judgment]** Thickness, copper weight, dielectric and finish are not in the sources. This is what a fab quotes by default for four layers, and every current the sources give fits it (§4). Stiffness across a 430 mm span is Open question 8." |
| S-4 | All components on L1. **Rev B (2026-12-12, ruling 122):** stands on six layers: L1 is still the top, and no part moves. | **[engineering judgment]** The first board is assembled turnkey and the rest are hand-built from it (SPEC:931–937), and one populated side keeps both routes simple. The mule did the same (MULE:12). The sources do not require it here. |
| S-5 | Minimum track and gap 0.15 mm, used only where a package forces it. The default is in §4. | **[engineering judgment]** The finest part is the `MCP4728` in MSOP-10 at 0.5 mm pitch (SPEC:952–958; `comparators.kicad_sch`:1711), whose stock footprint has 0.35 mm pads and so a 0.15 mm gap (KiCad library). **Amended 2026-11-20:** two more parts are as fine. `U3` and `U4` are HVSSOP-8 with 0.5 mm pads at 0.65 mm pitch, so 0.15 mm between their own pads (KiCad library; found by DRC on the generated placement, `placement.md` §8). **Rev B (2026-12-07, ruling 89):** `U4` is the ADP7182 in TSOT-23-5, 0.60 mm pads at 0.95 mm pitch (`[adp7182]`), 0.35 mm apart, so it is no longer fine-pitch; the fine parts are the `MCP4728` and `U3` (§12). Everything else is SOIC, TSSOP or coarser (SPEC:948–950). **The fab, 2026-12-05 [the user]:** JLCPCB, whose multilayer minimum track and space is 0.09 / 0.09 mm and SMD pad to pad 0.15 mm (jlcpcb.com/capabilities/pcb-capabilities, read 2026-12-05), so 0.15 mm is inside its capability; the DFM check is `fab/README.md`. As written: "No fab house or capability is in the sources." |
| S-6 | L2 (ground) and L5 (power) are each split into the same four regions (AGND, DGND, NI_GND, INTAN_GND), with the splits in the same place on both layers, so no domain's plane lies over or under another domain's. (Rev A: L2 and L3.) **One ground plane:** L2 is the only layer a ground is poured on (ruling 123). **Rev A's exception, the mux bank's pin 27 (`-12V` on L2):** eight `-12V` branches on L2 (In1.Cu), one per mux `U38` to `U52`, and no other track on L2. Each is 0.4 mm wide (N-6) and runs from that mux's pin-27 via (in the gap via column west of its pin-15-to-28 pad column, y 160.802) to a `-12V` via in rev A's L3 `-12V` strip at y 148.4. **[the user, 2026-11-28, task R10]** Their shapes leave each bank bypass pad a via site of its own (task R10 fix round 1): each branch but `U38`'s runs north under that pad column to y 152.9, west round its `+12V` bypass pad's via site (to 0.7 mm west of it, x − 4.0 from the mux's centre) and back east to its via in that pad pair's via columns (`U46`'s by a second jog to the west column, so that its AGND site takes the column away from stage 7's `MUX5` via-downs). `U38`'s, at the AGND plane's west edge, leaves its pin-27 via east, runs north along the plane's edge (x 170.9) and turns east, round its `+12V` pair's AGND site, to a via at (172.7, 148.4), west of the strip (x 176); an L4 hop of 0.4 mm carries it on, 0.85 mm south of the via row, to a `-12V` via at (178.3, 148.4). The shapes are stage 9's `branch_points()` and `U38_HOP`, and the board is held to them segment for segment (`check_in1_exception`). **[extended since the ruling, task R10]** | PLAN:920–921 for the analog/digital split. The congruent split of the power layer is **[engineering judgment]**: an overlapping plane pair is a capacitor across the barrier the split exists to make, and SPEC already names barrier capacitance as a coupling path (SPEC:526). The exception: the user's decision of 2026-11-28, "-12V on ground layer" (task R10; `.superpowers/sdd/2026-11-22-breakout-routing/r10-bank-probe-report.md`, "Addendum: pin 27", option C). With the sixteen `A_*` bus nets laid through the bank, every F.Cu, B.Cu and In2.Cu path from pin 27 to `-12V` is fenced. **Rev B (2026-12-07):** the exception is retired with the mux bank (ruling 94): rev B has no pin 27 and no branch, so L2 carries the four ground planes and no track. |
| S-7 | L5 (`In4.Cu`; rev A's L3) carries `+12V` and `-12V` in the AGND region, `+5V` and `+3V3` in the DGND region, `NI_5V` in the NI region, and `ISO_P12`, `ISO_N12` and `ISO_5V` in the Intan region. **Rev B (2026-12-12, ruling 123):** L3 and L4 carry tracks only: no net is poured on either. | Rail-to-domain membership from the decoupling returns: NET:709, 807, 609, 574, 3208, 3005, 2970, 2941; SPEC:552–558. How each region's power layer is divided between its rails is **[engineering judgment]**: it is left to the router. |
| S-8 | **Added 2026-12-12 (ruling 126).** Every plane net's pour on its plane layer is one piece, and feeds each pad and via of its net that it joins through copper at least 2.0 mm wide. **What the judge measures (amended 2026-12-12, the controller's R29):** the copper 1.99 mm wide or more that holds together must meet each such contact; one it does not meet fails, with the widest copper that does reach it, and so does a plane with no copper that wide. A pad's own thermal spokes and relief ring are not necks of that pad, and only of that pad. Thin copper that cuts no contact off is listed and does not fail. **Listed contacts (2026-12-12, ruling 131, the controller's R30), each with a floor of its own:** `J3`.4, .18, .53 (`DGND`), `J45`.8, .14 (`NI_5V`) and `J45`.4, .18, .53 (`NI_GND`) 0.70 mm; `J3`.12 (`DGND`) 0.50 mm; `J45`.9, .12, .13, .15 (`NI_GND`) 0.45 mm. They are pins of the 68-pin connectors, where the pads leave no wider web. A listed floor holds only near its pin (ruling 132): copper that wide must join the pin to copper 2.0 mm wide within 4.0 mm of its centre, 7.0 mm for `J45`.12, .13 and .15. No other contact is excepted, on those connectors or elsewhere. **A via off its plane (2026-12-13, ruling 134, the controller's R31):** a via that its own plane's fill does not touch, or touches only as a scrap round itself, is not a contact, provided the net's track joins it to a contact that passes; the judge lists it with that contact, and fails it if there is none. From stage 12 the controller allows forced necks of 1.4 mm or more on a named list (rulings 65 and 135, the controller's R32); rev B needs none, so there is no list and every neck under 2.0 mm fails. | The floor is the one routing-brief §4.6 set for stage 2 and the route tests held from there; the judge holds it from now on. **[engineering judgment]** |

---

## 2. Ground domains, planes and return paths

The domains are SPEC:299–306. Their nets, as the netlist has them:

| Domain | Ground net | Rails | NET lines |
|---|---|---|---|
| Analog | `AGND` | `+12V`, `-12V` | 942, 709, 807 |
| Digital | `DGND` | `+5V`, `+3V3` | 2040, 609, 574 |
| NI isolated | `NI_GND` | `NI_5V` | 3273, 3208 |
| Intan isolated | `INTAN_GND` | `ISO_P12`, `ISO_N12`, `ISO_5V`, and the raw and filtered ±15 V | 2865, 3005, 2970, 2941, 3035, 3000 |

**The board has four net ties, not one.** `NT1` joins `AGND` to `DGND`. `NT2`, `NT3` and `NT4`
join `FAN_RTN`, `CHASSIS_GND` and `ISO_5V_RTN` to their planes (NET:261–264).
The design review's net-tie item still says the board places exactly one `NetTie_2` and the BOM
lists exactly one `NT` reference (DR:87–95). That text
is stale. What it protects still holds: `NT1` is the only component with pins on both `AGND`
and `DGND`, bar one. **Rev B three-sided (2026-12-16, ruling 158):** `J59`, the camera-PC copy
body that carries [ACC, BARCODE], is a second part with pads on both: pad 2 (the ACC port's
shell) is `AGND` and pad 4 (the barcode port's shell) is `DGND`. The body is `bnc_dual_isolated`,
each shell is its own pad, and no copper on the body or the board joins the two. The DACs and
the audio ADC (Task 4) will be declared the same way where their datasheets give separate analog
and digital ground pins.

| ID | Constraint | Source |
|---|---|---|
| G-1 | `AGND` and `DGND` join at `NT1` and nowhere else: no second tie, no stitching via between the two pours, no pour overlap, no shared component pad, no mounting-hardware path. **Rev B three-sided (ruling 158):** `J59` is the one other part with a pad on each (isolated shells, no copper between them); the DACs and the audio ADC are the straddlers Task 4 declares; none is a tie. | PLAN:920–921; SPEC:303; NET:261, 942, 2040; DR:87–95 for the intent (its count is stale, as above) |
| G-2 | `NT1` sits at the supply inlet header `J1`. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | PLAN:920–921 ("star tie at the power inlet only"); PLAN:486; GENPWR:566; `power.kicad_sch`:3289 and :3099 |
| G-3 | `FAN_RTN` joins `DGND` only at `NT2`. `CHASSIS_GND` joins `DGND` only at `NT3`. `ISO_5V_RTN` joins `INTAN_GND` only at `NT4`. Route each of the three as its own trace or island, and never flood it into the plane it ties to. | NET:262–264, 2762, 2036, 2963; `power.kicad_sch`:3289, :3039; SPEC:518–520; PA:322–325 |
| G-4 | `NT2` is placed at the inlet beside `NT1`, so the fan feed and return are star-connected there and nowhere else. | SPEC:892–897 ("star-connected at the power inlet only"). "Beside `NT1`" is **[engineering judgment]**: the source names the inlet, not a position at it. |
| G-5 | `NT3` is placed at the inlet star cluster, and `J56` (the chassis earth stud) connects to it by a dedicated trace. **Rev B (2026-12-07):** the star is at the back edge on the split, beside the M12 and the ground post: `NT3` at about (168, 35), `J56` at about (166, 48), the post's ring lug to `J56` (ruling 75). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | The single-point rule is `power.kicad_sch`:3039 and SPEC:872. The location is **[engineering judgment]**: the sources fix the topology but not where the tie sits, and beside `NT1` keeps chassis current out of both planes. See Open question 18. |
| G-6 | `NT4` is placed at `U63`'s secondary pins, so `ISO_5V_RTN` is a short local net and the converter's switching return enters `INTAN_GND` at that one point. The net has five pins: `U63` pin 6, `C137` pin 2, `C138` pin 2, `C162` pin 2 and `NT4` pin 1. | SPEC:518–520; NET:2963; GENOI:775, :799. "At `U63`'s pins" is **[engineering judgment]** as a distance: the sources say one controlled point and that the loop closes at the part, and give no dimension. |
| G-7 | Use the four net-tie footprints as drawn (`NetTie-2_SMD_Pad2.0mm`). Do not replace a tie with a zero-ohm link or a pour neck. | `power.kicad_sch`:10206, `power.kicad_sch`:7069, `power.kicad_sch`:7839, `opto-intan.kicad_sch`:6973; GENPWR:120; PLAN:486–488 (the tie is what makes a plane-split error visible as a rule violation). Keeping the footprint rather than an equivalent is **[engineering judgment]**: the netlist checkers and the contract name these four references. |
| G-8 | `NT1` and the copper on both sides of it carry at least 1.5 A continuously (**2026-12-19, Task 6 fix round 1:** was 1 A, before `+5V_FIB`'s return joined it), and no connection to it is narrower than the tie's own 2 mm bridge. All digital-side supply return reaches the inlet through `NT1`, because `J1`'s two ground pins are both `AGND`: `+5V` at up to 610 mA, `+5V_FIB` at up to 498 mA (its loads return on `DGND`; 552 mA before task 5b moved the hub link to the AFBR pair on `+3V3_FIB`), the fans at about 240 mA through `NT2`, and `U2`'s primary current: 1.40 A before `U2`. `U2`'s share is not in the sources. | Currents: NET:220 (`J1` pins 4 and 5 on `AGND`); SPEC:589; SPEC:885; NET:497 (`U2` pin 1 on `DGND`). The 1 A figure and the width rule are **[engineering judgment]**: the tie must not become the narrowest conductor in the main return. The 2 mm bridge is the stock footprint's copper polygon (KiCad library). By the reasoning of N-1 the fault case is larger: `F4` holds 1.10 A and `F1` holds 0.5 A. |
| G-9 | The AGND/DGND gap on every inner layer is at least 1.0 mm wide (on L2 and L5 between the planes; on L3 and L4 no track but G-11's crossings lies in it). | **[engineering judgment]** No width is in the sources. 1 mm keeps the split visible in DRC and in the render check of V-4, and is far above any spacing the 24 V between the two domains' rails needs (N-11). |
| G-10 | No track on any signal layer (L1, L3, L4, L6; rev A: L1 or L4) crosses the AGND/DGND split except the nets in G-11. Those cross once each, in one corridor placed as close to `NT1` as the floorplan allows. **Rev B (2026-12-07):** the corridor is the split from y = 16 to 70, beside `NT1` near the back edge (`CORRIDOR_Y`; ruling 75). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). **Task 5k (2026-12-25, ruling 200):** the crossings are §15's and `A_PULSE_NI` and `A_BREATH_NI`, in the corridor (G-11). Those two are laid at stage 10, so "every net crosses" and "one corridor" are due there, the rest of the rule at stage 7 (ruling 200 (j)). | **[engineering judgment]** With a single star tie, the return current of any signal that crosses the split closes through `NT1`, so the crossing's distance from the tie is its loop area. The sources state the split and the single tie and give no crossing rule. See Open question 16. |
| G-11 | The nets that must cross between the AGND and DGND regions, for G-10: the comparator outputs `PD1_COMP`, `PD2_COMP`, `ACC_TRIG`, `CAM_FRAME_EYE` and `CAM_FRAME_BEH` (LM339s with V− on `AGND`, loads on `DGND`); `I2C_SCL`, `I2C_SDA` and `+3V3` to `U55`; the 32 mux address lines `MUX1_A0` to `MUX8_A3` from `U67` and `U68`; `+12V` to `U2`, whose return is `DGND`; the two frame-time inputs and `CAM_FRAME_THR` into `U76`; and `PD1_COMP_PFI` to `J2` pin 38. **Amended 2026-11-20 (ruling R45), three more:** `P5_RAW`, from `J1` pin 3 to `F4`, and `FAN_12V_RAW`, from `F1` to `D44`, both crossing beside `NT1`; and `A_MISC1_COMP`, the DNP fourth comparator channel (D-2). The two inlet nets are forced: `J1` is one straight 5-way header whose pin 3 (`P5_RAW`) lies between the ±12 V pins and its two `AGND` pins (G-15), so `J1` sits on the `AGND` side of the star, while the `+5V` chain and the fan pair belong on the `DGND` side (G-14, G-24). The net that carries `PD1_COMP_PFI` across is `PD1_COMP_PFI_BUF`, because `R223` is beside `J2` (K-21). **Rev B (2026-12-07):** the 32 mux address lines are gone with `U67`, `U68` and the muxes; `PD1_COMP_PFI` is now `PD1_COMP_PFI_BUF` (ruling 75). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | NET:3355, 3400, 922, 1966, 1945 (the outputs); NET:550, with `U55` pins 4 and 10 on `AGND` and pin 1 on `+3V3`; NET:3040 onward, from NET:562 and NET:563; NET:497, with pin 1 on `DGND` and pin 3 on `+12V`; NET:1987; NET:3384; FT:82–91 |
| G-12 | `U55` (`MCP4728`) sits in the AGND region with its 100 nF `C120` directly across VDD and VSS. Its VSS is `AGND` although its VDD is `+3V3`, so the thresholds are in the same ground domain as the signals they are compared with. **Task 5k (2026-12-25, ruling 200):** the 100 nF across `U55` is `C308`, 2.30 mm from each supply pin. `C120` stands at `U54`'s +3V3 pins, 10.8 mm from `U55`; it stays there and is no longer counted for `U55`. | `comparators.kicad_sch`:4190; NET:550, 124 (`C120` across `+3V3` and `AGND`) |
| G-13 | `U54` and `U76` (`LM339`) sit in the AGND region: V+ is `+12V` and V− is `AGND`. `U76` sits wholly in the AGND domain, and only its passives touch `DGND`. | NET:549, 571 (pin 3 on `+12V`, pin 12 on `AGND`); `comparators.kicad_sch`:4895; FT:82; TOML `[lm339]` note (lines 215–217) |
| G-14 | The `+5V` entry bulk and bypass capacitors return to `DGND`. The ±12 V entry capacitors return to `AGND`. Place each group on its own side of `NT1`. | GENPWR:414–425; NET:5–10 |
| G-15 | `J1` pins 4 and 5 are both `AGND`. Bring both into the AGND side of the star with full-width copper. Neither is a shield or chassis pin. | NET:220; PA:752–769 (pin 5 "keeps halving the supply return resistance") |
| G-16 | On both NI analog connectors (`J2`, `J36`) the only pin tied to a board ground is pin 62 (AISENSE to `AGND`). Leave every other ground pin of Connector 0 unconnected: no thermal relief, no pour contact. `J2` has no `DGND` pin by design. **Task 5k (2026-12-25, ruling 200):** `J45`'s own exception (§16) grows to four analog inputs. **Task 5l (2026-12-25, ruling 201):** `J36` pin 48 (P0.7) is in use, `PROBE_SYNC_NI`, the probes' sync wave. It brings no ground with it: pin 62 stays the only one, without exception, and `J63` pin 2 and the BNC's shell stay open. | NET:221, 245; DR:78–85; `taskpc-digital.kicad_sch`:7010; `analog-ni.kicad_sch`:6408; LO:85–92 |
| G-17 | `AO_GND_TPC` (`J2` pins 54 and 55 to both `J57` shells) is routed as a trace only. No board plane, pour or tie may carry it. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | NET:1081; `taskpc-digital.kicad_sch`:6110, :6620, :6730; LO:48–52 |
| G-18 | Each of the ten rig-facing BNC shields is its own net and reaches `AGND` only through its own 10 Ω resistor (for example `A_PD1_SHLD` through `R35`, `A_MIC_SHLD` through `R43`). Do not merge shields with each other or with the AGND pour at the connector. **Rev B (2026-12-07, ruling 88):** the 13 shield legs task 3 adds (`A_EYE_*_INN`, `A_*_SHLD_IN`, each a shield's 1k into its receiver's −In) are held as the shields are: no pour on or touching them (§12). | SPEC:338–342; SPEC:679–683; PA:392–396; NET:1831, 1557 and the other eight `*_SHLD` nets; NET:299, 307 (10 Ω); F6:70–74 |
| G-19 | `ACCESIO_AGND` (`J19` pins 1 to 19) is its own net, joined to `AGND` only through `R27` (10 Ω). It is the "−" reference of `U16` to `U21`. Keep it out of the AGND pour. | NET:890, 291, 511 |
| G-20 | `ACCESIO_SHELL` (`J19`'s two shell pads, both numbered `SH`) is its own net and reaches `AGND` only through the position `R224`. Do not let the AGND pour, any plane or `ACCESIO_AGND` touch either shell pad. `R224` is placed at `J19`. | NET:918, 488; PA:788–798; PA:805; `analog-frontend.kicad_sch`:3200, :3130. The two `SH` pads are 4 mm pads on 3.2 mm holes in the stock D-sub footprint (`analog-frontend.kicad_sch`:13961; KiCad library). Placing `R224` at the connector is **[engineering judgment]**: shell current should reach its bond before it runs beside the eye-channel traces. See Open question 19. |
| G-21 | The 14 Intan BNC shells (`J37`, `J39`, `J41`, `J43`, `J46`, `J48`, `J50`, pads 2 and 4) land directly on the `INTAN_GND` plane, with no bond resistor. | `mux-intan.kicad_sch`:7342; NET:246, 251, 2865 |
| G-22 | The shells of `J5`, `J6`, `J13`, `J15` and `J17` are `DGND`, including the two frame-time ports `J17B` and `J6B`. The frame-time clamps and the `CAM_FRAME_THR` divider are DGND-referenced although they are drawn on the comparators sheet. | NET:224, 225, 232, 233, 234; FT:71–80; NET:473, 474 (`+5V` and `DGND`) |
| G-23 | Task-PC digital returns stay in `DGND`: `J3`, the inbound `SN74LVC541A`s (`U5`, `U6`, `U7`) and their clamps sit over the DGND region. | SPEC:310–312; NET:222, 500 |
| G-24 | Fan current never returns through `AGND`. `FAN_12V` and `FAN_RTN` are a dedicated pair from the inlet to `J52` to `J55`, and that pair is not routed across the AGND region. | SPEC:892–897; `power.kicad_sch`:3299; NET:2749, 2762. Keeping the pair out of the AGND region is **[engineering judgment]**: it follows from the rule, but the sources state only the return path. |

---

## 3. Isolation barriers and slots

**Only the NI domain is galvanically isolated.** The DGND to NI_GND barrier is galvanic: nothing
joins the two domains but the optocouplers. The DGND to INTAN_GND barrier is galvanic only at
its own straddlers, and the Intan domain as a whole is not isolated from the board:

- each of the eight Intan-side `INA105`s joins `INTAN_GND` to an AGND-referenced node through
  its own resistors, 25 kΩ per input and 50 kΩ common mode (TOML `[ina105]`, lines 132–134).
  Eight in parallel is about 6 kΩ;
- SPEC says of that stage "no galvanic break" (SPEC:294);
- `NT1` joins `AGND` to `DGND` (NET:261);
- at every one of those parts `INTAN_GND` copper (pin 1) lies 0.67 mm from `AGND` copper
  (pin 2): SOIC-8, 1.27 mm pitch, 0.6 mm pads (NET:534; `mux-intan.kicad_sch`:1534; KiCad library);
- the offset the Intan domain can take from `AGND` is bounded by the `INA105`'s 20 V
  common-mode range (TOML `[ina105].v_cm_range_v`, line 131).

**What the slot is for, per the sources.** The plan asks for a "clearance slot" and gives no
voltage for it (PLAN:919–920). The mule says what its slot does: it leaves "no copper path"
between the regions except through the straddling packages, "the entire point of the barrier"
(MULE:70–74). SPEC gives the barriers' purpose as keeping loop current out of signal
returns (SPEC:284–287). So on the Intan side the slot is a guarantee about copper, and its margins
are fabrication margins: how close copper may sit to a routed edge.

**What the sources give, and what they do not.** The plan's slot is the only clearance
requirement stated anywhere. The sources give no working voltage across the NI barrier, no
pollution degree or material group for the board, and no isolation rating for the `ACSL-6xx0`
(`[acsl_6xx0]`, TOML:35 onward, has none). A creepage figure from IEC 62368-1 or IEC 60664-1
is indexed by exactly those inputs, so none can be derived for the NI barrier. For the Intan
side the list above already bounds the matter, and no creepage figure applies there. Nothing
in the sources claims either barrier is safety insulation, and the audit calls `U63`'s
insulation functional (PA:880–884). Component ratings the sources do give, for reference:

| Part | Rating | TOML |
|---|---|---|
| `IH1215D` (`U2`) | 1000 VDC isolation, 60 pF barrier capacitance | `[ih_series].isolation_vdc`, `.isolation_capacitance_pf` (lines 279–280) |
| `TMR 1-0511` (`U63`) | 1500 VDC, 1061 VAC for 60 s, 50 pF | `[tmr_1_0511].isolation_vdc`, `.isolation_test_vac_60s`, `.isolation_capacitance_pf` (lines 763–765) |
| `C162` (220 pF, 1808) | 2 kV. Traco's table asks for it, and the part fitted, KEMET `C1808C221KGRACTU`, carries it. | `[tmr_1_0511].emc_filter_c2`, `.emc_filter_c2_fitted` (lines 797, 806) |
| Dual BNC | 1500 Vrms dielectric withstanding. The drawing's key names no terminals. Separately, the body is glass-filled PBT, so each shell is isolated from its neighbour. **Corrected 2026-11-20:** this row said "from the panel and from its neighbour". The shell is the threaded bushing, which passes through the panel, so nothing in the part isolates it from a metal panel; the sub-plates of R8 do (Open question 25). | `[bnc_dual_isolated].dwv_vrms` (line 541); note (lines 550–552) |
| MDR68 | 500 VAC dielectric withstanding | `[mdr68].dielectric_withstanding_vac` (line 459) |
| `ACSL-6400` / `-6420` | not in the sources | none |
| `TMA-0505S` (`U62`, DNP) | not pinned to a primary document | `[tma_0505s].status` (line 716) |

**Copper-to-copper gap at each part that straddles the NI or the DGND/Intan barrier.** These
are computed from KiCad library pad positions and sizes, and the last column is what a centred
2.5 mm slot leaves on each side. Under `C162` the slot is 1.5 mm by ruling (B-14), which leaves
0.55 mm. Under the eight SOIC-16 optocouplers it is 2.0 mm by ruling (B-11, R6), which
leaves 0.50 mm.

| Part | Footprint | Primary to secondary | Copper gap | Left per side |
|---|---|---|---|---|
| `U56`–`U61`, `U64`, `U65` | `SOIC-16_3.9x9.9mm_P1.27mm` (`opto-ni.kicad_sch`:1840, `opto-intan.kicad_sch`:6853) | pin 1–8 column to pin 9–16 column; pad centres ±2.475 mm, pads 1.95 mm long | 3.00 mm | 0.25 mm at 2.5 mm; **0.50 mm at the ruled 2.0 mm** |
| `C162` | `C_1808_4520Metric` (`opto-intan.kicad_sch`:8529) | pad 1 to pad 2; pad centres ±2.075 mm, pads 1.55 mm long | 2.60 mm | 0.05 mm at 2.5 mm; **0.55 mm at the ruled 1.5 mm** |
| `U63` | `Converter_DCDC_TRACO_TMR-1-xxxx_Single_THT` (`opto-intan.kicad_sch`:9783) | pin 2 to pin 4; 5.08 mm centres, 1.5 mm pads | 3.58 mm | 0.54 mm |
| `U62` (DNP) | `Converter_DCDC_TRACO_TMA-05xxS_12xxS_Single_THT` (`opto-ni.kicad_sch`:7149) | pin 2 to pin 4; 5.08 mm centres, 1.5 mm pads | 3.58 mm | 0.54 mm |
| `U2` | `Converter_DCDC_XP_POWER-IHxxxxD_THT` (`power.kicad_sch`:10599) | pin 3 to pin 4; 7.62 mm centres, 1.85 mm pads | 5.77 mm | 1.64 mm |

The mule reports the same 3.58 mm and about 0.5 mm for the same SIP pin spacing (MULE:49–57).

| ID | Constraint | Source |
|---|---|---|
| B-1 | "Domain regions placed so each isolation barrier is a **single straight line** across the board, never a zigzag". **Rev B (2026-12-07):** one straight split at x = 172 from y = 0 to 120 (ruling 74). | PLAN:873–878. The plan wrote this for the old face assignment; B-2 re-derives it. |
| B-2 | **Re-derived for the corrected faces.** (a) Each domain reaches the edge its connectors are on: `NI_GND` reaches the front edge at `J45`; `INTAN_GND` reaches the front edge at its seven BNC bodies; `AGND` reaches the front edge at `J36` and the back edge at `J2`, `J19` and the five analog bodies; `DGND` reaches the front edge at `J5` and `J4` and the back edge at `J3`, `J6`, `J13`, `J15` and `J17`. (b) Each barrier is built from straight segments, and each segment faces one neighbouring domain only. The NI barrier faces `DGND` only and is one segment. The Intan boundary has a DGND-facing segment (`U64`, `U65`, `U2`, `U63`, `C162`) and an AGND-facing segment (the eight `INA105`s), so it has a corner unless both regions meet it along one line. (c) No straddling part sits at a corner, and each slot is one straight run within one segment. **Rev B (2026-12-07):** (a) holds with `J4` off the edge; (b) NI barrier x = 75 and y = 94, both facing `DGND`; the Intan back line faces `DGND` (`U65`, `U63`, `C162`, `U2`) from x 113 to 172 and `AGND` (`U39`, `U41`) from 172 to 192; (c) `U62` moves to the NI back line, off the corner (rulings 76, 77). | **[engineering judgment]** The plan's "rear corner" placement cannot hold once SPEC §9.6 puts the recording-NI and Intan connectors on the front (GT-2), so the rule is restated in the form the corrected faces allow. What is sourced: straightness (B-1); the faces (SPEC:798–799; PE:36–42); each connector's ground net (NET:250, 245, 224, 223, 221, 222); and which parts straddle which boundary (CHKOI:698 onward for the four on the opto-intan sheet; `mux-intan.kicad_sch`:7242, :7252 for the `INA105`s; NET:497, 551–557; DR:97–106 for the class). Which arrangement to draw is Open question 1. |
| B-3 | **Amended 2026-11-20: under the eight SOIC-16 optocouplers the slot is 2.0 mm (B-11, ruling R6); the 2.5 mm below still holds under `U2`.** As written: A routed slot at least 2.5 mm wide runs under every optocoupler, between its two pin columns (`U56`–`U61` on the NI barrier, `U64` and `U65` on the Intan barrier), and under `U2`, between its primary and secondary pins. | PLAN:919–920; NET:551–556, 559, 560, 497 |
| B-4 | The same slot runs under `U63` and under the DNP fallback `U62`. | **[engineering judgment]** The plan says "the isolated DC-DC" in the singular (PLAN:920), written when `U2` was the only one. `U63` and `U62` are galvanic barriers of the same kind, and `U63` is the switcher whose coupling across the barrier SPEC calls out (SPEC:526–529). B-14 is a ruled local departure from this row. See Open question 5. |
| B-5 | The slots are real cutouts on Edge.Cuts, not a keep-out convention, and no slot reaches a board edge. | MULE:42–47, the mule's practice, which MULE:70–74 says this board reuses |
| B-6 | No track, via or pour on any layer crosses a barrier line. The only things that span the NI barrier or the DGND/Intan barrier are the straddling parts of the table above. `C162` is one of them: it is the fourth declared straddler on the opto-intan sheet, beside `U63`, `U64` and `U65`. | MULE:70–74; DR:97–106; CHKOI:698 |
| B-7 | Between slots, along the rest of each barrier line, keep a copper-free band at least 2.5 mm wide on all six layers. | **[engineering judgment]** The plan specifies the slot only under the parts. An unslotted stretch with a narrower gap would be the weakest point of the same barrier. |
| B-8 | A keep-out rule area covers each slot, extending 1 mm beyond the cutout on each side and blocking tracks, vias and zones on all layers. Footprint pads may sit inside it: the mule's DC/DC pads sit about 0.5 mm from the slot, inside its 1 mm keep-out, and adding the keep-out raised no new violation. | MULE:76–82; MULE:52–55. "All layers" is **[engineering judgment]**: the mule has two layers, and here the keep-out must also hold the plane pours and the inner tracks back. |
| B-9 | Carry the keep-out from each slot end to the board edge, or to the next barrier segment, so nothing routes around the end of a slot. | **[engineering judgment]** The mule relies on "nothing can route around either end" (MULE:42–47) because its parts fill the span. On a 430 mm board a barrier that does not span the board needs the keep-out to close that path. |
| B-10 | Place each `ACSL` package with its long axis along the barrier: pins 1 to 8 on the DGND side, pins 9 to 16 on the isolated side. This holds for the bidirectional `U65` too, whose pins 1 to 8 are all DGND-side and 9 to 16 all Intan-side. | NET:551 (pins 1–8 on `EVT_D*_NI_LEDA` and `EVT_D*_BUF`, pins 9–16 on `NI_GND`, `NI_5V` and `EVT_D*_NI`); NET:560 (pins 1 and 4 on `DGND` and `+5V`, pins 9 and 12 on `INTAN_GND` and `ISO_5V`, pins 13 to 16 on Intan-side LED nets) |
| B-11 | **The slot is 2.0 mm wide under the eight SOIC-16 optocouplers (`U56`–`U61`, `U64`, `U65`), and only there**, which leaves 0.50 mm of laminate between each pad row and the routed edge. A 2.5 mm slot would leave 0.25 mm, half the mule's tightest margin. The step back to 2.5 mm is between an optocoupler's courtyard and the next part's. **Amended 2026-11-20**: this row said the 2.5 mm slot leaves about 0.25 mm and asked for the fab's figure before committing. | **Ruled 2026-11-20 (R6, `parametric-audit.md`)**, on the user's instruction to follow best practice. The geometry table above; MULE:52–55; SPEC:495. Fab minimums of 0.2 to 0.25 mm, 0.3 mm recommended against a ±0.2 mm routing tolerance, and a slot over about 1 mm counting as air, are R6's sources; none is in this repository. Open question 4 is closed by it. |
| B-12 | DC/DC orientation and margins. `U63` and `U62`: the slot passes between pin 2 and pin 4, with about 0.54 mm each side, and it cannot be made wider there. On `U63` pins 1 and 2 are primary and pins 4 and 6 secondary. `U2`: pins 1 and 3 are primary, pins 4 to 6 secondary, with about 1.6 mm each side. `U2` pin 2 is no-connect and sits at the secondary end, so treat its pad as Intan-side. | Pin roles: NET:497, 558, 557; TOML `[tmr_1_0511].pinout` (line 774). Geometry: the table above. Treating `U2`'s pin 2 pad as Intan-side is **[engineering judgment]**: what the pin connects to inside the module is not in the sources, and the pad lies beyond the slot from the primary pins. |
| B-13 | `C162` sits across the Intan barrier line beside `U63`, with pad 1 (`DGND`) on the DGND side and pad 2 on the Intan side. Each pad joins the converter's own pin (pin 1, pin 6) by the shortest trace. Pad 2 connects to `ISO_5V_RTN`, never to the `INTAN_GND` plane. B-8's keep-out covers the inner part of each pad, and of `U63` pins 2 and 4, so each trace leaves its pad from the outer end. | NET:166; `opto-intan.kicad_sch`:2970, :3050; GENOI:798–799; TOML `[tmr_1_0511].emc_filter_topology` (line 793) |
| B-14 | **The slot narrows to 1.5 mm under `C162` only**, which leaves 0.55 mm of laminate between each pad and the routed edge. Everywhere else it stays at 2.5 mm or more (**amended 2026-11-20:** except under the eight SOIC-16 optocouplers, where B-11 makes it 2.0 mm). `C162`'s pad gap is 2.60 mm, the smallest among the parts that straddle the DGND/Intan barrier, and a 2.5 mm slot would leave 0.05 mm a side. This is a fabrication margin, copper beside a routed edge, and not a creepage requirement: the Intan domain's copper already sits 0.67 mm from `AGND` copper at each `INA105` (the lead of this section). Do not lengthen `C162`'s pads inward, and keep the laminate between them free of copper on all six layers, as B-6 and B-7 require of the whole line. | **Ruled by the user on 2026-11-20: "Narrower slot under C162"** (PA:891–930). It is a deliberate local departure from B-4's judgment, not from a sourced rule: the plan's slot names optocouplers and "the isolated DC-DC" (PLAN:920). Geometry: the table above. The practice is a capacitor maker's own: MURATA p.26, "2-2. Dimensions of Slit (Example)", row "4.5×2.0", gives a slit width d of 1.0 to 2.8 mm under a part of this case size. That drawing is Murata's, for Murata's part and land (gap 2.8 to 3.4 mm, same page), not KEMET's for the part fitted. The fab's minimum copper-to-routed-edge distance is not in the sources; see Open question 4. |
| B-15 | `C162` stays reachable with an iron after assembly, clear of the BNC bodies and of `U63`'s body. | PA:846–849; ASM:21. Access is **[engineering judgment]**: the ruling has the part removed and refitted on board 1. |
| B-16 | No Intan-island copper under or beside the primary pins of `U2` and `U63`, and no DGND copper under their secondary pins, on any layer. | **[engineering judgment]** The two converters already couple about 110 pF from `DGND` to the Intan reference, and `C162` takes it to about 330 pF (PA:866; TOML lines 280, 765). SPEC names that coupling as the residual that belongs to layout (SPEC:526). Overlapping copper adds to it. |
| B-17 | The eight Intan-side `INA105`s (`U39`, `U41`, … `U53`) are placed on the Intan island. Only two AGND-domain conductors reach each one: `MUX_OUTn` at pin 3 and `AGND` at pin 2. These 16 traces are the only copper that crosses between AGND and INTAN_GND. No slot is required under these parts. The 2.5 mm copper-free band of B-7 applies, with these traces crossing it. **Rev B (2026-12-07):** two INA105s, `U39` and `U41`, tap `A_PD1_NI_BUF` and `A_PD2_NI_BUF` at pin 3: four traces cross y = 120 between x 172 and 192 (ruling 83). | `mux-intan.kicad_sch`:7242, :7252; NET:534 (pin 2 on `AGND`, pin 3 on `MUX_OUT1`, pins 1, 4 and 7 on `INTAN_GND`, `ISO_N12` and `ISO_P12`). Applying B-7's band here, and putting the whole package on the Intan island, are **[engineering judgment]**: the plan names slots only for optocouplers and the DC/DC, and pins 2 and 3 sit between pin 1 and pin 4 at 1.27 mm pitch, so no slot can pass under the package. The other workable shape is an L2 gap that notches round pins 2 and 3. See Open question 6. |
| B-18 | Route each `MUX_OUTn` across the gap side by side with its own `AGND` sense trace, taken from the AGND plane at that channel's mux, and keep the two the same length. **Rev B (2026-12-07):** each `A_PDn_NI_BUF` beside its own `AGND` sense trace, taken from the pour within 10 mm of `U32`, its source (ruling 83). | **[engineering judgment]** The amplifier rejects the AGND to INTAN_GND difference only as far as its two input legs match. TOML `[ina105].note` (lines 139–141) records how series imbalance in one leg costs CMRR, and a side-by-side pair also keeps the crossing loop small. |
| B-19 | The eight muxes (`U38`, `U40`, … `U52`) sit entirely in the AGND region and never straddle. Place each mux next to its `INA105`. **Rev B (2026-12-07):** **retired**: no muxes (ruling 83). | `mux-intan.kicad_sch`:7227, :7232; SPEC:390–392; NET:533. Adjacency is **[engineering judgment]**: it keeps the two legs of B-18 short. |
| B-20 | The NI island and the Intan island do not border each other. If the floorplan forces them adjacent, B-7's band applies between them. | **[engineering judgment]** The plan kept them in separate corners (PLAN:873–878); under SPEC §9.6 both are front-edge regions, and nothing electrical joins them. |
| B-21 | Expect, and accept, `silk_edge_clearance` warnings on straddling parts' own outlines. Accept no other DRC class at a slot. **Checked 2026-11-20** on the generated placement: 24 such warnings, two on each of the twelve straddlers, and no other class (`placement.md` §9); the 128 `copper_edge_clearance` errors the 2.5 mm slot gave at the optocouplers are gone with B-11's 2.0 mm. (Noted 2026-11-21: the `unconnected_items` figure that goes with this, 499, is where KiCad's report stops, not a count; `placement.md` §9.) | MULE:191–194 |
| B-22 | `U62` and its companions `C135`, `C136`, `FB3` and `R170` are placed and routed as if populated, across the NI barrier with its slot, and marked DNP. | DR:307–311; `opto-ni.kicad_sch`:7689–7694; NET:557, 139, 140, 219, 434 |
| B-23 | The 1.5 mm section of B-14 is as short as it can be: it spans `C162`'s body width and no more, and the slot returns to 2.5 mm on both sides. B-8's keep-out follows the step, 1 mm beyond the cutout on each side. | MURATA p.26: "the length of the slit design should be as short as possible to prevent mechanical damage in the capacitor", with a slit length e of 3.6 to 4.1 mm tabled for the 4.5 × 2.0 mm case; PA:924. The length here is **[engineering judgment]**: Murata's e is for Murata's part, and the stock 1808 land is 2.3 mm wide (KiCad library), so the figure to draw waits on the placed footprint. |

---

## 4. Net classes, widths and clearances

**The currents are sourced; the widths are not.** No width or clearance figure exists in the
sources. Where a figure is quoted from IPC-2221 it is one of two things: the usual curve fit
to that standard's conductor-sizing charts, I = k·ΔT^0.44·A^0.725 with A in square mils and
k = 0.048 for outer layers and 0.024 for inner ones, taken at a 10 °C rise in 35 µm copper;
or a row of its Table 6-1, electrical conductor spacing (B1 internal conductors, B2 external
uncoated conductors). The standard itself is not in the repository, and its revision is
Open question 22.

| ID | Class and nets | Width | Sourced current | Source |
|---|---|---|---|---|
| N-1 | **INLET**: `P12_RAW`, `P5_RAW`, `P12_FUSED`, `P5_FUSED`, and `+5V` from `D3` to its plane (**2026-12-19, ruling 161 (l):** from `Q10`'s source, D3's replacement) | 1.0 mm | `+5V` 413 mA typical, 610 mA maximum (**2026-12-19, Task 6 fix round 1:** re-derived without `D3`, `[plus5v_budget]`; 475 / 615 mA before), behind `F4` at 1.10 A hold; `+5V_FIB`'s branch from `P5_RAW`, 498 mA maximum (552 mA before task 5b), behind `F6`, the same part. `P5_RAW`, upstream of both fuses, carries their sum, 1.11 A at most and 2.2 A of hold: by this row's reasoning its width is set at 2.2 A, not 1.1 A (the IPC-2221 width at 2.2 A is the layout task's to compute; flagged in Task 6 fix round 1). `P12_RAW` carries the main branch (97 to 121 mA) plus the fan branch (about 240 mA), behind `F1` and `F2` at 0.5 A hold each. | SPEC:589; TOML `[polyfuse_1206l110].i_hold_a` (line 346); PA:470–475; SPEC:885; NET:3350, 3342, 3338. The width is **[engineering judgment]**: copper should never be the element that opens before the fuse, so it is sized to the fuse's hold current and not to the load. The IPC-2221 curve fit gives 0.34 mm on an outer layer and 0.89 mm on an inner one as minimums at 1.1 A. |
| N-2 | **INLET_N12**: `N12_RAW`, `N12_FUSED`, and `-12V` from `D2` to its plane | 0.8 mm | 54 mA typical, 66 mA maximum, behind `F3` at 0.5 A hold | PA:664; TOML `[polyfuse_1206l050].i_hold_a` (line 316); NET:3204, 3200. The width is **[engineering judgment]**, by the rule of N-1. |
| N-3 | **FAN**: `FAN_12V_RAW`, `FAN_12V`, `FAN_RTN` | 0.8 mm | about 240 mA for four fans; `F1` holds 0.5 A and trips at 1.0 A | SPEC:885; TOML `[polyfuse_1206l050].i_trip_a` (line 317); NET:2758, 2749, 2762. The width is **[engineering judgment]**, sized to the fuse's trip current: the curve fit gives 0.30 mm outer and 0.78 mm inner at 1.0 A. |
| N-4 | **NI_PWR**: `NI_5V` and `NI_GND` from `J45` to their planes | 0.6 mm from each connector pin | domain total 151 to 199 mA; up to 283 mA through contacts rated 0.5 A; budget 250 mA per connector | SPEC:623–630; TOML `[mdr68].contact_current_rating_a` and note (lines 458, 463–465); `opto-ni.kicad_sch`:7654; NET:3208, 3273. The width is **[engineering judgment]**. **Amended 2026-12-12 (ruling 131):** the 0.6 mm governs the tracks that leave `J45`'s pins; the planes' webs between its pads are S-8's, at the floors listed there. Use both `NI_5V` pins (8 and 14) with symmetric copper, and all twelve `NI_GND` pins. |
| N-5 | **ISO_PWR**: `ISO_P15_RAW`, `ISO_N15_RAW`, `ISO_P15_FILT`, `ISO_N15_FILT`, `ISO_P12`, `ISO_N12`, `ISO_5V`, `ISO_5V_RTN`, `U63_VIN` | 0.5 mm | 66 mA per rail is `U2`'s rating; `ISO_P12` and `ISO_N12` carry 12 to 16 mA each; `ISO_5V` 63 to 91 mA; `U63`'s input 83 to 120 mA | TOML `[ih_series].i_out_per_rail_ma` (line 268); PA:303; SPEC:588–589; NET:3035, 3000, 3029, 2994, 3687. The width is **[engineering judgment]**. |
| N-6 | **RAIL_BRANCH**: branches off the `+12V`, `-12V`, `+5V` and `+3V3` planes to component pins | 0.4 mm | per-IC supply current. The `+3V3` rail's total load is not in the sources. | **[engineering judgment]** A plane feeds every rail (S-7), so branches are short stubs, and the value only keeps them from being routed at signal width. GENPWR:617 records that `+3V3` was never checked against a load figure. |
| N-7 | **ANALOG**: all `A_*` nets, `MUX_OUT1` to `8`, `INTAN_AO*`, the `*_THR` threshold nets, `AO_L_*` and `AO_R_*` | 0.25 mm | signal level | **[engineering judgment]** Wider than the digital default for hand rework on the nets most likely to be probed. The sources give no impedance requirement for them. |
| N-8 | **DIGITAL**: everything else, including `EVT_*`, optocoupler LED and output nets, `MUXn_A*` and I²C | 0.2 mm | LED nets carry 12.65 mA nominal, 13.90 mA at the maximum corner | SPEC:581–582. The width is **[engineering judgment]**: 0.2 mm, not the 0.15 mm one package needs, on a board built five-off by hand. |
| N-9 | **USB**: `USB_DP_PI`, `USB_DM_PI` | one coupled pair, matched in length, over unbroken `DGND`; `J18` pin 1 (`USB_VBUS_PI`) is left unconnected | none | NET:3704, 3700; `control-usb-i2c.kicad_sch`:2528. Pair routing is **[engineering judgment]**: USB 2.0 specifies D+ and D− as a 90 Ω differential pair, but the stack-up dielectric is not in the sources, so no width or gap is given. **2026-12-05:** the stack-up is now known (S-3), and nothing changes: the pair is full-speed USB (12 Mbit/s, edges of several ns), which USB 2.0 does not hold to a controlled impedance at this length, and impedance control is still open (Open question 8). |
| N-18 | **FIBER_TX** (**added 2026-12-19, rev B fiber task 10, ruling 181 (a)**): each optical transmitter's drive loop, its LED's own nets from the drive resistor to the switch: `U85_A`/`_K`, `U100_A`/`_K`, `U101_A`/`_K`, the spare `U113_A`/`_K` (HFBR-1414TZ), the reward transmitter's switched supply `RWD_TX_VOUT`, and each AFBR-1624Z's filtered VCC, `U109_VCC` and the spare `U111_VCC` | 0.2 mm | each loop its own: 98.7 mA (`RWD_TX`, 39 Ω), 89.6 mA (43 Ω), 65.3 mA (the spare, R346 59 Ω), 31 mA (AFBR-1624Z ICC) | TOML `[reward_tx].if_max_ma`, `[hfbr_1414tz].if_max_ma`, `[fiber_spares].st_tx.if_max_ma`, `[afbr_1624z].icc_max_ma`. The curve fit above gives 0.032, 0.028, 0.018 and 0.0065 mm on an inner layer, so N-8's 0.2 mm floor governs; the class is named so that a drive resistor's change is seen against its width (`test_st_drive_width`). **[engineering judgment]**: the width is the floor's. |

| ID | Constraint | Source |
|---|---|---|
| N-10 | `+5V` copper drops no more than 25 mV from `D3`'s cathode (**2026-12-19:** `Q10`'s source; the LED resistors are now 301 R and R179 274 R, re-sized without D3's drop, ruling 161 (l)) to the farthest optocoupler LED resistor at 610 mA (615 mA before Task 6). That is 41 mΩ, about 83 squares of 35 µm copper. | The margin is sourced: the worst-case LED current is 8.6 mA against an 8 mA floor (`opto-ni.kicad_sch`:7544), and the supply's ±2 % tolerance is load-bearing (SPEC:597–603). The 25 mV figure is **[engineering judgment]**: 0.6 mA through 301 Ω is about 0.18 V of margin (`R179`: 0.51 mA through 274 Ω, 0.14 V), and 25 mV spends a seventh of it (a sixth at `R179`). (Before Task 6: 0.6 mA through 249 Ω, 0.15 V.) |
| N-11 | Default copper-to-copper clearance 0.2 mm within a domain. | **[engineering judgment]** Within-domain differences are at most 24 V (`+12V` to `-12V`, and `ISO_P12` to `ISO_N12`), apart from the raw ±15 V pair of N-12. IPC-2221 Table 6-1 asks 0.05 mm internal (B1) and 0.1 mm external uncoated (B2) for 16 to 30 V, so 0.2 mm covers both. |
| N-12 | 0.6 mm on outer layers, and 0.1 mm on inner layers, between `ISO_P15_RAW`/`ISO_P15_FILT` and `ISO_N15_RAW`/`ISO_N15_FILT`. | The unregulated `IH1215D` may reach about ±16.5 V at light load (PA:368–369; TOML `[ih_series]` lines 271, 273). That is about 33 V between the two nets, the 31 to 50 V row of IPC-2221 Table 6-1: B2 0.6 mm, B1 0.1 mm. **Rev B (2026-12-12, ruling 128):** on all four inner layers N-11's 0.2 mm default holds, above the 0.1 mm; between layers the least dielectric (about 0.13 mm, S-3) is above it too. |
| N-13 | 0.6 mm on outer layers from any net between a panel connector and its series resistor (`*_RAW`, `*_DAC`, `*_BNC`, `*_SHLD` and the like) to any other net. **Amended 2026-11-20 (ruling R45):** the rule applies to every net with a pin on a panel connector, grounds and rails excepted, whether or not it has a series resistor: 129 nets, of which 30 have none (the 24 optocoupler outputs to `J45`, `RWD_BTN`, `AO_GND_TPC`, and `U11`'s four outputs to `J3`). One exemption: between `U11`'s own pads the default clearance holds, because its TSSOP-20 pads are 0.2 mm apart at 0.65 mm pitch. The exemption also holds between a `U11` pad and the pads' fan-out: a track of one of `U11`'s own pad nets, on a segment that enters `U11`'s courtyard. Outside the fan-out, `U11`'s nets keep 0.6 mm from each other and from every other net. Without it no track can touch `U11` pads 14 to 19: a track's copper on one of them is 0.325 mm from the next pad (0.518 mm at best on pads 14 and 19). The hazard N-13 guards, a mis-plug voltage between adjacent `U11` nets, already stands at 0.2 mm between the pads, and a track continuing a pad adds none there **[extended since the ruling, task R12, 2026-11-29]**. Nothing else on the placed board fails the rule. **Rev B (2026-12-12, ruling 128):** still an outer-layer rule. On L2 to L5 a panel net keeps N-11's 0.2 mm: copper inside the laminate is IPC-2221's B1, 0.1 mm for 31 to 100 V, and the mis-plug stands at most about 60 V (right). **Rev B fiber (2026-12-19, task 10, ruling 181 (b)):** the booth's fifteen fiber ports are not panel connectors for this rule: they pass light, and no conductor reaches the outside through them, so their nets keep N-11's 0.2 mm. **Task 5k (2026-12-25, ruling 200):** `J62` is a panel connector for this rule: two BNCs hang on it by wire. `A_PULSE_CAM`, `A_BREATH_CAM`, `A_PULSE_NI` and `A_BREATH_NI` join the list: 108 nets. **Task 5l (2026-12-25, ruling 201):** `J63` too, for the same reason: `PROBE_SYNC_IN` and `PROBE_SYNC_NI` join: 110 nets. | **[engineering judgment]** These are the only nets that see a mis-plug voltage directly. The clamps are checked for ±24 V on digital inputs and ±48 V on analog ones (TOML `[bat54s]` note, lines 877–879; PA:964–966). An analog input at ±48 V against a ±12 V rail is 60 V, and both the 31 to 50 V and 51 to 100 V rows of IPC-2221 Table 6-1 give B2 0.6 mm. |
| N-14 | Via: 0.3 mm drill, 0.6 mm pad as the default. | **[engineering judgment]** No fab capability was in the sources when this was written. This is a size any four- or six-layer process offers. **2026-12-05:** JLCPCB (S-3) takes vias from 0.15 mm hole and 0.25 mm pad, so this is well inside it (`fab/README.md`). |
| N-15 | Drill sizes for the two custom connectors come from TOML, not from a library default: MDR68 contacts 0.85 mm and mounting holes 2.77 mm, non-plated; BNC signal holes 0.89 mm and ground-terminal holes 2.01 mm. | TOML `[mdr68].contact_hole_dia_mm`, `.mounting_hole_dia_mm` (lines 448, 451); `[bnc_dual_isolated].pcb_signal_hole_dia_mm`, `.pcb_ground_hole_dia_mm` (lines 531, 533); DR:187–201 |
| N-16 | **Added 2026-11-21 (task J2, fix round 1; the user's decision).** No via in an SMD pad: no via's hole or annulus may overlap an SMD pad, and a via's copper is at least 0.2 mm from every SMD pad, on any net, the pad's own included. **Exempt (2026-11-21, J2 fix round 2):** pad 9 of `U3` and `U4`, the PowerPADs that P-6 requires vias under, and no other pad (**rev B, 2026-12-07, ruling 89:** pad 9 of `U3` only; rev B's `U4`, the ADP7182, has no exposed pad, §12); a via under either is still held 0.2 mm from every other pad. Paste-only aperture pads (no copper layer) are not copper and never count. Enforced by DRC (`breakout.kicad_dru`, rule "N-16 via clear of SMD pads", a `physical_clearance`, which KiCad measures whatever the two items' nets) and by the judge's N-16 check. | The 0.2 mm is **[engineering judgment]**: a solder-mask dam between a pad's opening and a tented via, so that solder does not wick down an open hole on a board assembled by hand. The figure is N-11's. The two NI routing trials left 18 and 30 vias overlapping SMD pads (the drill inside the pad on 18 and 24 of them), and one trial 61 more vias 0.020 to 0.076 mm from a pad (`.superpowers/sdd/2026-11-07-one-clock/trial-ni-score.md`); no rule then in force flagged any of them. |
| N-17 | **Added 2026-12-12 (ruling 125).** Crosstalk between L3 and L4, the two signal layers that face each other with no plane between. "Faces" is a track on one within 0.75 mm, in plan and centre to centre, of a track on the other, for tracks to 0.25 mm wide; a wider track's extra half-width adds to that, so that its copper edge counts and not its centre. (a) No digital or supply track faces an internal analog net (N-7), a comparator input (K-26; not the ground a spare input is tied to, ruling 132) or a frame clamp node (K-28). (b) A connector-side analog net (K-19: at most 100 Ω to its source) may be crossed, never run along: each facing stretch couples at most 0.116 pF, a 45° crossing. (c) At a logic node that decides a timestamp (`PD1_COMP`, `PD2_COMP`, `ACC_TRIG`, `CAM_FRAME_EYE`, `CAM_FRAME_BEH`, and the reward witness `RWD_WIT_CLAMP`) a 5 V edge on every facing aggressor at once moves the node by no more than its noise margin, with the node taken as floating on its own track's capacitance, and every aggressor out to 2.0 mm counted: 0.985 V, and 0.23 V at the witness. Tracks of one analog net beside another, grounds, and the quiet nets the judge lists are no aggressors. | The limit is the stack's: a 2-D field solution of two 0.25 mm tracks 0.125 mm apart between two planes (`hardware/gen/facing_capacitance.py`) gives 0.116 pF/mm face to face, as much as a track has to its own plane (0.114), and 11 % of that at 0.75 mm. A wider aggressor couples more (a 1.0 mm track 0.5 mm off centre 0.110 pF/mm, where a 0.25 mm one gives 0.028); it is read from the same solution for a 3 mm track, by its near copper edge, which no width exceeds. PCBWay's published gap is 0.161 mm; 0.125 is the pressed gap (S-3), the worse case; `test_n17_tables_are_this_stacks` holds both to the board's stack-up (ruling 132). The margins are the receivers': the witness's is TOML `[reward_witness_pullup]`, 2.38 V released worst case against 2.15 V; the others' a 74AHCT's 2.0 V high input under a 3.135 V rail, less that record's 0.15 V guard. **Rev B fiber (2026-12-19, task 10, ruling 181 (d)):** the logic nodes are those a resistor alone holds: `RWD_WIT_CLAMP` 0.514 V (`[reward_witness_pullup]`, the 2.2 k pull-up of ruling 160 (c)), `JUICER_STATUS` 0.518 V (`[juicer_status_pullup]`), `PD1_FIB`, `PD2_FIB`, `CAM_FRAME_EYE_FIB` and `CAM_FRAME_BEH_FIB` 1.094 V (`[st_rx_pullups]`), and `ACC_TRIG` 0.985 V; `PD1_COMP`, `PD2_COMP` and the `CAM_FRAME_*` nets are driven by U14 now, and K-28's clamps and U76 are gone (task 5). **[engineering judgment]** for the classes |
| N-19 | **Added 2026-12-24 (ruling 196) [the user, 2026-12-24]; widened the same day to every layer (ruling 198).** Analog noise in the quiet nodes. (a) An L4 track of an analog net keeps 1.0 mm, centre to centre in plan, from the L3 and L4 copper, vias and plated pads of every high-impedance node of another signal: a net on which 1 kΩ or more stands between an injected current and the voltage it makes there or at its amplifier's output, at 10 kHz, read from the netlist by `hardware/gen/route/quiet_nodes.py` and not from a list. (b) On every layer, no node takes more than 2.0 steps of the recording card (20 V / 65536 = 305 µV) from all other analog nets together, each at 10 V and 10 kHz. **Exception, by name:** `A_EYE_LX_CLAMP`, `_RX_`, `_LP_`, `_LY_` and `_RP_CLAMP` hold their totals after stage 9 (5.26, 5.03, 4.86, 4.37 and 2.07; at 500 Hz 0.26 or less), and a later stage may add at most 0.1 to each. `test_quiet_nodes_stay_under_two_steps` holds both on every route file; `test_quiet_nodes_controls` shows what it sees. | N-17's facing table (0.116 pF/mm face to face, 11 % of it at 0.75 mm) against the most sensitive node, `A_PD2`: 25.9 kΩ, 2 steps at 0.0375 pF. Two tracks on one layer: `facing_capacitance.beside()`. The 2 steps are what the user was told and accepted. |

---

## 5. Placement and routing of sensitive nets

### 5.1 The barcode family

The barcode leaves the sync module on `J7` pin 11 as `BARCODE_RAW` (NET:1931), one
driver into twelve buffer inputs on `U15` and `U74`. From there it leaves the board at seven
ports: to NI through `U60` (`BARCODE_BUF` → `BARCODE_NI` → `J45` pin 3), to Intan through `U64`
(`BARCODE_INTAN_BUF` → `BARCODE_INTAN` → `R205` → `BARCODE_INTAN_BNC` → `J46` pin 3), and to
five camera BNC ports (`CAM_SYNC_EYE` and `CAM_SYNC_BEH1` to `4` on `J13`, `J15` and `J17`). It
also feeds five on-board 2-pin headers (`BARCODE_PI` on `J8` to `J12`) and the heartbeat LED
(`BARCODE_HB`). **Rev B three-sided (Task 3, ruling 158) adds an eighth port:** the camera-PC
copy, `U74` channel 3 (A3 pin 5 on `BARCODE_RAW`, Y3 pin 15) as `BARCODE_CAM_BUF`, through `R279`
(47 Ω) to `BARCODE_CAM`, on `J59`'s second port with a `DGND` shell. `U74` channel 4 is reserved
for the eye-box barcode transmitter (Task 5); channels 5 to 7 are spare. NET:1883–1931 (the `BARCODE_*` nets), 1996–2028 (the `CAM_SYNC_*` nets).

**"The opposite side of the board" has two readings, and the sources do not choose.** The
plan's sentence is K-1. "Side" can mean the opposite lateral region of the board, or the
opposite copper layer. Its Task 15 render check asks for the "barcode net away from the analog
region", which supports the region reading, but nothing rules the layer reading out. K-2 and
K-3 state the rule under each. A layout can satisfy both at once. Open question 2 asks which
was meant.

| ID | Constraint | Source |
|---|---|---|
| K-1 | "The barcode net routed on the opposite side of the board from every analog channel and kept away from the front edge", because "it carries a high edge density and coupling into a headstage is a QC failure on real data". **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | PLAN:921–923. SPEC gives the same reason for the external barcode cable, which "must be routed away from headstage cables" (SPEC:771–773). |
| K-2 | **Region reading.** No barcode-family net enters the AGND region, or runs over or under it, on any layer. Under SPEC §9.7 the CM5 and the digital section are back-left and the analog front ends back-right, so the barcode stays on the CM5 side. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | **[engineering judgment]** This is one reading of K-1, not the plan's own words. Supported by PLAN:975–976 and SPEC:842–847. "On any layer" is added so DRC or a reviewer can check the rule against the plane outline. |
| K-3 | **Layer reading.** Analog channels are routed on L1 over the L2 AGND plane, and barcode-family nets on L6 (the bottom; rev A's L4). Where a barcode net runs on L6, the L5 copper above it is a DGND-domain rail (`+5V` or `+3V3`), never `+12V` or `-12V`. | **[engineering judgment]** This is the other reading of K-1. A bottom-layer trace's return current flows in the adjacent power layer, so that copper must belong to the digital domain. Two costs follow from the rest of this document: every part is on L1 (S-4), so each barcode pin needs a via; and L6's reference is a power plane, not a ground plane. |
| K-4 | **Front edge, re-derived for the corrected faces.** The barcode cannot be kept off the front edge: `J45` pin 3 and `J46` pin 3 are front-face barcode ports. The rule becomes: the two isolated-side nets (`BARCODE_NI`; `BARCODE_INTAN` and `BARCODE_INTAN_BNC`) take the shortest path from `U60` and `U64` to their connectors, inside their own islands, and inside the Intan island they stay clear of `INTAN_AO*` and the `INA105`s. Every DGND-side barcode net stays away from the Intan analog outputs (`J37` to `J43` and the eight `INA105`s) and from `J36`. On the front face, the `J46` body goes at the end of the Intan group farthest from `J37` to `J43`. **Rev B (2026-12-07):** `U65` now carries the barcode and the stim trigger: it goes at the island's left end, farthest from `U39` and `U41`; `J46` at the left of the Intan group, farthest from `J43` (ruling 77). | **[engineering judgment]** The plan's reason is coupling into a headstage, and its front edge was the rig-sensor edge. SPEC §9.6 moved the Intan and recording-NI connectors there (GT-2), so the literal rule cannot be met and the reason is applied in its place. Pins: NET:250, 251, 1914, 1896, 1901. See Open question 3. |
| K-5 | On the back face, the three camera-sync bodies (`J13`, `J15`, `J17`) go at the CM5 end of the BNC row and the five analog bodies (`J20`, `J22`, `J24`, `J26`, `J29`) at the far end, with `J6`, `J57` and the non-BNC connectors between them. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | Both groups are on the back face (PE:36–42); SPEC:842–847. The ordering is **[engineering judgment]**: it is the only way to separate the two groups on a face that carries both. See Open question 3. |
| K-6 | `U15` and `U74` are placed beside `J7`, so `BARCODE_RAW` is short. | NET:1931 (one driver, eleven inputs; twelve since rev B three-sided Task 3's `BARCODE_CAM_BUF`). Placement is **[engineering judgment]**: the net with the most loads should be the shortest. PA:273–276 gives the audit's reason the buffer stays with its source GPIO and its BNCs. **Rev B fiber (2026-12-19):** re-derived in §15 (task 9 fix round 1; ruling 179 (f)). |
| K-7 | The five 47 Ω resistors `R198` to `R202` are placed at the buffer outputs, not at the BNCs. | NET:462–466; PA:267–284 (they are source terminations). "At the driver" is **[engineering judgment]**: a series termination works only at the source end. |
| K-8 | `BARCODE_PI`'s five 2-pin headers (`J8` to `J12`) are grouped at `U15` on `DGND` with short stubs. | NET:1923, 227–231. Placement is **[engineering judgment]**: five unterminated stubs hang on one output. |
| K-9 | `BARCODE_BUF` and `BARCODE_INTAN_BUF` approach `U60` and `U64` across `DGND` only. | NET:1883, 1905. **[engineering judgment]**, as K-2 applied to these two nets. |
| K-10 | The heartbeat LED `D43` is driven only from its own buffer leg (`BARCODE_HB`: `U15` pin 13 → `R195` → `D43`). Tap no other barcode net for it. | `power.kicad_sch`:3089, :3009 and :2989 ("not to load the barcode net itself"); NET:1888, 459 |

### 5.2 Photodiode transimpedance stages

| ID | Constraint | Source |
|---|---|---|
| K-11 | `U22` and its feedback parts sit directly behind `J20`. The summing-junction nets `A_PD1_CLAMP` and `A_PD2_CLAMP` are as short as placement allows, on L1 only, with no via. Each carries the op-amp "−" pin, `R34`/`R36`, `R38`/`R40`, `C48`/`C50`, the clamp `D29`/`D30` and the DNP pads `R196`/`R197`. | NET:1795, 1842; SPEC:398–399; PA:240–243. "Shortest, L1 only, no via" is **[engineering judgment]**: stray capacitance at this node adds to the input capacitance the 22 pF compensation was sized against. |
| K-12 | Route `U22` pins 3 and 5 from the shield pads (`A_PD1_SHLD`, `A_PD2_SHLD`), not from `AGND`, and ring each summing junction with a guard trace on that same shield net. | The "+" input is referenced to the local shield: `analog-frontend.kicad_sch`:3320; NET:517, 1831, 1878. The guard ring is **[engineering judgment]**: with 180 kΩ feedback (NET:302, 304), surface leakage from a ±12 V neighbour is a real offset, and a guard at the same potential is the standard remedy. Reading: the guard is drawn wherever N-13's 0.6 mm (the shield nets are panel nets) and the placement allow. A closed ring is not possible, because every junction part has its other pad within 0.85 mm of the junction **[as limited by N-13, the user, 2026-11-28]** (task R9; the plan's Notes from R9). |
| K-13 | Keep the DNP trim positions `R196` and `R197` as pads in parallel with `R38` and `R40`. Do not turn them into a jumper or a test point. | PA:240–243; PA:261–263; DR:311 |

### 5.3 Analog front ends and distribution

| ID | Constraint | Source |
|---|---|---|
| K-14 | Each analog input's series resistor and clamp diode are placed at its connector, between the connector and the first amplifier. | SPEC:377; SPEC:648; PLAN:37. "At the connector" follows FT:180–183, which states it for the frame-time inputs. Applying it to the analog inputs is **[engineering judgment]**. |
| K-15 | Each front-end difference amplifier senses centre against shield at the connector. Route the centre and shield conductors from the BNC to the receiver as an adjacent pair, and place the 10 Ω shield resistor at the connector end. **Rev B (2026-12-07):** also route each channel's 1k shield leg (`R225` to `R237`, task 3) as the shield half of the pair, beside its centre conductor's 1k at the receiver (ruling 86). | SPEC:338–342; `analog-frontend.kicad_sch`:3360. Pair routing and the resistor's position are **[engineering judgment]**: a small loop makes disturbance arrive as common mode, and circulating shield current should reach `AGND` before it runs beside the sense trace. |
| K-16 | The analog section occupies the back-right corner, farthest from intake and exhaust, at its own connectors. | SPEC:844–847 |
| K-17 | The microphone chain (`U23` and the `A_MIC_*` nets) and the two photodiode stages are the parts kept farthest from the fan headers, the fan pair of N-3, `U2` and `U63`. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | SPEC:785–787; PLAN:915 for the fans; SPEC:417–424 (the microphone is the one broadband channel). Extending the fan rule to the two converters is **[engineering judgment]**: they are the board's switchers. |
| K-18 | The sixteen `A_*` distribution nets, and the buffered copies to `J36` (front) and `J2` (back), run over `AGND` for their whole length. **Exception:** where an `A_*` net lies over one of S-6's eight `-12V` branches on L2, the `AGND` beneath it is cut by that branch and its clearance, about 0.8 mm wide. That is under each mux's pin-15-to-28 pad column (pins 19 to 26 and their stubs) and where the bus lines cross the branch. That is the only place. **[the user, 2026-11-28, task R10]** | **[engineering judgment]** Each has about a dozen pins spread between the back-right front ends, the mux bank and both NI Connector 0s (for example `A_MIC`, NET:1494). A return-plane rule is the only way to hold that together. The exception follows from S-6's (the user's decision of 2026-11-28, task R10). **Rev B (2026-12-07):** the exception is retired with S-6's (ruling 94); the rule stands with no exception. **Amended 2026-12-24 (ruling 196) [the user, 2026-12-24]:** the fifteen long `A_*` distribution nets and the sixteen `A_*_NI` outputs may also run on L4, over L5's `+12V` and `-12V`, where L1 and L3 have no way; every other net here keeps `AGND` for its whole length. N-19 goes with it. |
| K-19 | Each NI and task-PC buffer output has its own trace through its own 100 Ω to its own connector pin, with the 100 Ω at the op-amp output. Each Intan `INA105`'s 100 Ω output resistor is at the `INA105` output pin. **Task 5k (2026-12-25, ruling 200):** an exception, `A_PULSE` and `A_BREATH`: one amplifier of `U118` each drives two ways out, 100 Ω to `J45` and 1 kΩ to the camera output, whose 33 nF to `AGND` stands ahead of its 330 Ω. The capacitor does what a second amplifier would: interference on the camera cable does not reach the recorded copy, and 24 V on it moves that copy 13.5 mV, for 71 µs. | `analog-ni.kicad_sch`:6343–6348; TOML `[ina105].c_load_stable_pf` (line 136); PA:955–957. The resistor's position is **[engineering judgment]**: it isolates the amplifier from trace and cable capacitance only when it sits at the amplifier. |
| K-20 | AISENSE on each NI Connector 0 (`J36` pin 62, `J2` pin 62) reaches `AGND` by a dedicated trace taken to the plane at the NI buffer bank, not by a pour contact at the connector. | The tie itself: DR:78–85; `analog-ni.kicad_sch`:6408. Where it lands is **[engineering judgment]**: NRSE rejects the difference between AISENSE and the buffers' reference, so AISENSE should sense where the buffers return. |
| K-21 | `PD1_COMP_PFI` is the one digital line on an analog connector (`J2` pin 38). Keep it away from the AI traces and the AO pair on its approach to `J2`, and place `R221` to `R223` beside `J2`. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | NET:3384; LO:94–96; `taskpc-digital.kicad_sch`:6600. The separation is **[engineering judgment]**: the acceptance in LO assumes the line does not couple into its cable neighbours on the board either. |
| K-22 | Route `AO_L_*` and `AO_R_*` beside the `AO_GND_TPC` trace, out and back on adjacent conductors. **2026-12-24 (ruling 198) [engineering judgment]:** every point more than 4.0 mm from the signal's own pads has its return beside it. The 4.0 was set on the hand-laid runs, whose farthest unpaired points are 3.62 mm (`AO_R_TPC`) and 3.74 mm (`AO_L_BNC`) from a pad. | **[engineering judgment]** That is what keeps the audio return off the board's planes, which G-17 requires (LO:48–52). |
| K-23 | The three ÷1/÷2 shunt headers (`J28`, `J30`, `J32`) are placed so a 2-gang shorting block can be fitted and moved by hand, clear of the BNC bodies, and both legs' matched divider pairs are laid out symmetrically. | NET:241, 243, 244 (each header's own description requires one 2-gang block). Access and symmetry are **[engineering judgment]**: the design exists so the two legs divide identically. |

### 5.4 Comparators, DAC and control bus

| ID | Constraint | Source |
|---|---|---|
| K-24 | The comparator outputs (`PD1_COMP`, `PD2_COMP`, `ACC_TRIG`) are routed directly, without detours. The 2.2 kΩ pull-ups were sized for a rise under 1 µs into an estimated 100 pF that includes the trace. | PA:587, 595–600 |
| K-25 | `U55` is placed beside `U54`, so the four threshold nets are short and stay over `AGND`. `U54`, `U76` and `U55` sit at the AGND side of the AGND/DGND boundary, so the crossings of G-11 are short. | `comparators.kicad_sch`:4190; NET:3392, 3428, 934, 1607. Adjacency and the boundary position are **[engineering judgment]**. |
| K-26 | Each comparator channel's hysteresis network (10 kΩ series, 1 MΩ feedback) is placed at the comparator pins. | **[engineering judgment]** These are high-impedance nodes, and a hysteresis of about 33 mV (FT:102) is easily eroded by coupled noise. |
| K-27 | `U54` and `U76` are kept away from the CM5, the exhaust path, `U1`, `U2`, `U63` and the LDOs. | TOML `[lm339].t_j_range_lm339x_c` and note (lines 212, 221–223); SPEC:775–778. The list of heat sources is **[engineering judgment]**: the sources give the margin, not what to keep clear of. |
| K-28 | For each frame-time input, the 100 Ω series resistor and `BAT54S` clamp (`R211` and `D45` for `J17B`, `R216` and `D46` for `J6B`) are placed at the connector, not at `U76`. | FT:180–183; `comparators.kicad_sch`:4855–4860; NET:475, 211, 480, 212 |
| K-29 | Keep the I²C bus short. The pull-ups were chosen for about 100 pF of bus, and the audit's 100 kHz recommendation assumes about 150 pF. The bus has four devices (`U55`, `U66`, `U67`, `U68`) and crosses into the AGND region once, for `U55`. | `control-usb-i2c.kicad_sch`:2573, :2598; PA:958–961; NET:2779, 2786 |
| K-30 | `U66` (`MCP2221A`) is placed beside the internal USB header `J18`. | NET:235, 561. **[engineering judgment]**: it keeps the pair of N-9 short. |
| K-31 | `U67` and `U68` (VSS on `DGND`) are placed on the DGND side of the AGND/DGND boundary next to the mux bank. Their 32 address lines cross in the G-10 corridor as one bundle and stay clear of the muxes' analog inputs. **Rev B (2026-12-07):** **retired**: `U67` and `U68` are removed (ruling 83). | NET:562, 563, 3040 onward; SPEC:206–209 (the lines are configuration-time state). Placement is **[engineering judgment]**. |

### 5.5 Digital paths

| ID | Constraint | Source |
|---|---|---|
| K-32 | When routing the outputs of `U8` to `U11` and `U15` toward `J3` and `J45`, keep the runs short and review series termination (typically 22 to 33 Ω, close to the driver) from trace length and observed ringing. The schematic has no footprints for such resistors. | DR:165–183. Adding the parts is a schematic change; see Open question 9. |
| K-33 | Each LED-driver pair (`U70` to `U73` doubling `U8` to `U11`) is placed side by side, and the two paralleled outputs join by short, equal traces before running to the LED cathode. | `opto-ni.kicad_sch`:7564; TOML `[sn74ahct541].i_gnd_abs_max_ma` and note (lines 83, 90–91); NET:503, 565. Symmetry is **[engineering judgment]**: paralleled outputs share current only when the resistance in each leg matches. |
| K-34 | Each optocoupler's 249 Ω LED resistors are on the DGND side and its 3.9 kΩ pull-ups on the isolated side, each on its own side of the slot. For the two Intan-side LEDs of `U65` the LED resistors are 301 Ω on `ISO_5V`, on the Intan side. | NET:420, 421 (`R156` 249 Ω on `+5V`, `R157` 3.9 kΩ on `NI_5V`, the pattern every channel repeats); NET:447, 449 (301 Ω on `ISO_5V`); `opto-intan.kicad_sch`:3220 |
| K-35 | A 100 nF bypass sits at each optocoupler supply pin pair (pins 10 and 15 against 9 and 16 on the `ACSL-6400`), on the isolated side. | NET:3208 (fourteen capacitors, `C121` to `C134`), 3273. Proximity is **[engineering judgment]**: the `ACSL-6xx0`'s own bypass requirement is not in the sources, and the mule's 7 mm figure belongs to a different part, the `HCPL-4661` (MULE:98–101). **One named exception (ruling 138, 2026-12-13, an engineering ruling):** `U65` pin 9 (the `ACSL-6420`'s `GND2`), whose capacitor `C142` stands 5.30 mm off, is held to 5.5 mm; its pin 12 and every other optocoupler supply pin keep 5 mm. |
| K-36 | The Intan digital output resistors (`R204` to `R208`, 100 Ω) and the reward output resistor (`R203`, 100 Ω, on `J6`) are placed at their connectors. | PA:558–571: `R203` handles fault current, "not transmission-line matching", and `R204` to `R208` buy "mis-plug protection rather than termination". NET:467–472. Placement is **[engineering judgment]**: protection belongs between the panel and the silicon, as in K-28. |
| K-37 | The 330 Ω series resistors on GPIO0 and GPIO1 (`R25`, `R26`) stay in series between the board's buffer and `J7` pins 27 and 28, placed at `J7`. Do not let a stub bypass them. | `pi-interface.kicad_sch`:3038; NET:289, 290; SPEC:202–204. "At `J7`" is **[engineering judgment]**: the contention they limit happens at the module's pins during its boot probe. |

---

## 6. Power entry and converters

| ID | Constraint | Source |
|---|---|---|
| P-1 | `J1` is a 5-way 2.54 mm header fed by flying leads from the panel-mounted M12. It need not be at the board edge, so place it at the AGND/DGND boundary, near the M12's position on the back face. **Rev B (2026-12-07):** `J1` is at the back-edge star, about x 177, y 20 to 35, on the `AGND` side, its leads from the M12 at x = 164.3 under 40 mm (ruling 75). | TOML `[m12_inlet].termination` and note (lines 482, 502–504); `power.kicad_sch`:10041; PE:79. Putting it on the boundary is **[engineering judgment]**: G-1 and G-2 fix the star at `J1`, so `J1`'s position decides how well G-10 can be met. |
| P-2 | The protection chain is laid out in netlist order immediately at `J1`: `P12_RAW` → `F2` → `D1` → `+12V` and, in parallel from `P12_RAW`, `F1` → `D44` → `FAN_12V`; `N12_RAW` → `F3` → `D2` → `-12V`; `P5_RAW` → `F4` → `D3` → `+5V` (**2026-12-19, ruling 161 (l):** `Q10`, a PFET, in `D3`'s place; and `P5_RAW` → `F6` → `Q9` → `+5V_FIB`). Nothing else connects to a `*_RAW` or `*_FUSED` net. | PA:462–475; NET:213–216, 167–169, 210. Grouping the parts at `J1` is **[engineering judgment]**: they protect everything downstream, and the star point is already there. |
| P-3 | `U2` (`IH1215D`) has its primary on `+12V` and `DGND`. Place it on the DGND/Intan barrier with `C9` (`+12V` to `DGND`) at its primary pins, and bring its `+12V` feed across the AGND/DGND boundary in the G-10 corridor. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | GENPWR:681–683; NET:497, 13. The corridor routing is **[engineering judgment]**. |
| P-4 | The Intan supply chain is laid out in line on the Intan island, each pi filter compact and in order: `U2` pin 5 → `C10` → `FB1` → `C11` → `U3` for the positive rail, and `U2` pin 4 → `C16` → `FB2` → `C17` → `U4` for the negative. No branch is taken off before the LDOs. | PLAN:481; NET:14, 15, 20, 21, 217, 218; SPEC:558. Compact placement is **[engineering judgment]**: a filter's input and output copper must not couple round the ferrite. |
| P-5 | `U3` and `U4`: input and output capacitors (2.2 µF minimum each; `C14` and `C20` are the output capacitors) at the pins, each joined to its pin (IN, pin 8, for `C11`/`C17`; OUT, pin 1, for `C14`/`C20`) with no via between them. **Added 2026-11-26 (task R6 fix round 1; the user's decision):** "Place the input and output capacitors as close to the pin as possible, on the same side as the device; do not use vias between the capacitor and the pin." Pin 7 (DNC) gets no copper at all, not even a stub or a pour contact. The FB and NR/SS parts (`R1`/`R2`/`C13`/`C12` on `U3`, `R3`/`R4`/`C19`/`C18` on `U4`) are on short traces at the pins. **Rev B (2026-12-07, ruling 89):** `U4` is the ADP7182 (VIN pin 2, VOUT pin 5, no DNC pin); its FB and NR parts are `R3`/`R4` on `U4_ADJ` and `R262`/`C164` on `U4_NR` (§12). **Measured (2026-12-25, task 11e):** from the part's pad on the named pin's net to that pin, centre to centre, at most 6.0 mm, never between two ground pads: `C11` to `U3` pin 8, `C14` and `C15` to `U3` pin 1, `C17` to `U4` pin 2, `C20` and `C21` to `U4` pin 5; `R1`, `R2`, `C13` to `U3` pin 2, `C12` to `U3` pin 6, `R3`, `R4`, `C164` to `U4` pin 4, and `R262` to `U4` pin 5 (`U4` has no NR pin). One exception, `R1`: at most 7.0 mm, because the 6.0 mm is the judge's reading and what matters is the length of the FB net, which the SHORT clause judges. | TOML `[tps7a4901_tps7a3001].c_in_min_uf`, `.c_out_min_uf`, `.dnc_handling` (lines 690, 691, 696); NET:498, 499 (pin 7 unconnected on both), 265–268. The no-via clause: TI SBVS121E (TPS7A49, `U3`) §9.1.3, the sentence quoted; for `U4`, SBVS125D (TPS7A30) §9.1.2.1 has no such sentence, and SBVS121E and SBVS125D §11.1 both say "The use of vias and long traces is strongly discouraged because these circuits can negatively affect system performance, and can even cause instability". The TOML's `document` names both datasheets; their layout sections are not transcribed there. Judged by `P-5/no-via`. "At the pins" is **[engineering judgment]**: FB sits on a 90.9 kΩ/10 kΩ divider on `U3` and a 93.1 kΩ/10 kΩ one on `U4`, so it is a high-impedance node. |
| P-6 | `U3` and `U4` pad 9 (the PowerPAD) is on `INTAN_GND`. **Rev B (2026-12-07, ruling 89):** `U3` only; rev B's `U4`, the ADP7182 in TSOT-23-5, has no PowerPAD (§12). Solder it to an `INTAN_GND` copper area on L1 and tie that area to the L2 `INTAN_GND` plane with vias under the pad. No other net's copper passes under either part. | NET:498, 499 (pin 9 on `INTAN_GND`); PA:813–823, built at PA:825; TOML `[tps7a4901_tps7a3001].powerpad_handling` and note (lines 698, 700–706); `power.kicad_sch`:8384. The vias are **[engineering judgment]**: the datasheet says to solder the pad to the plane, and on a board with its ground on L2 vias are how a top-side pad reaches it. |
| P-7 | `U63`'s input filter is placed at the converter's primary pins, in Traco's order: `C161` across `+5V` and `DGND` on the source side of `L1`; `L1` in series from `+5V` to `U63` pin 2; nothing between `L1` and pin 2. | `opto-intan.kicad_sch`:3390, :3050; TOML `[tmr_1_0511].emc_filter_topology` (line 793); SPEC:531–550; NET:165, 260 |
| P-8 | `U63_VIN` has two pins, `L1` pin 2 and `U63` pin 2. Route it as one short trace on L1: no via, no pour, no test pad, and no contact with the `+5V` plane. | NET:3687; TOML `[tmr_1_0511]` note (lines 857–859). "Short, L1 only" is **[engineering judgment]**: copper added to this node sits downstream of the filter, where Traco's figure has nothing. |
| P-9 | Keep the input loop small: `C161` → `L1` → `U63` pin 2 → `U63` pin 1 → `C161`. Return `C161`'s `DGND` pad to `U63` pin 1 on L1 before either reaches the `DGND` plane. `C155` and `C156` are on the source side of `L1`, in parallel with `C161`, so place them beside `C161`, not beside pin 2. | The converter reflects 80 mA peak to peak of ripple into its input, and this loop is where it flows: TOML `[tmr_1_0511].reflected_ripple_ma_pp` (line 760); note (lines 857–859); NET:159, 160. The loop rule is **[engineering judgment]**: the sources say the parts go at the converter's pins and give no area. |
| P-10 | Take `U63`'s `+5V` feed (to `C161` and `L1`) from the `+5V` plane entry as its own branch, separate from the branch that feeds the optocoupler LED resistors. | **[engineering judgment]** What ripple the filter leaves should not ride on the rail whose tolerance sets the LED current (N-10). SPEC puts the converter's primary on `+5V`/`DGND` because that ground already switches the optocoupler LEDs (SPEC:516–517). |
| P-11 | `L1`'s footprint may have each pad's outer toe lengthened by about 0.5 mm. Leave its 0.8 mm inner gap as it is, and leave room round it for hot air. | SPEC:960–970; `opto-intan.kicad_sch`:10101 (`L_Ferrocore_DLG-0302`: two 1.4 × 3.0 mm pads 0.8 mm apart, KiCad library) |
| P-12 | `U1` (the 3.3 V LDO, SOT-223 with the tab on pin 2): the tab is `+3V3`, not ground. Give it a `+3V3` copper area and keep it clear of the `DGND` pour. | `power.kicad_sch`:8483 (`SOT-223-3_TabPin2`); NET:496 (`U1` pin 2 on `+3V3`). The copper area is **[engineering judgment]**. |
| P-13 | `U1` is placed close to the `+5V` entry capacitors, because it has no input capacitor of its own. The generator recommends a local bypass at layout time regardless, and the schematic has no part for one. | GENPWR:621–632 (the docstring calls the part "U2"; see GT-3). See Open question 20. |
| P-14 | The four fan headers `J52` to `J55` are placed near the fans they serve: two toward the front-right intake strip, two toward the left side panel. **Rev B (2026-12-07):** two headers, `J52` and `J53`, in `DGND` near the left side wall (ruling 84). | SPEC:836; SPEC:880–882. Header position is **[engineering judgment]**. It is subject to G-24 and K-17. |
| P-15 | Test points `TP1` to `TP7` are reachable with the lid off. `TP5`, `TP6` and `TP7` (`ISO_P12`, `ISO_N12`, `INTAN_GND`) sit together on the Intan island. | NET:489–495; `power.kicad_sch`:3249, :3049, :3119; SPEC:875. Grouping is **[engineering judgment]**: the isolated rails can only be measured against `INTAN_GND`. |
| P-16 | `Q9` and `Q10` (SQD50P04-09L, TO-252; `+5V_FIB`'s and `+5V`'s reverse-polarity PFETs; rev B three-sided Task 6, fix before review): each tab is the drain, `P5_FIB_FUSED` and `P5_FUSED`. Give each tab at least 1 in² (645 mm²) of its drain net's copper, 2 oz or its equivalent across layers with thermal vias, and keep `F6` → `Q9` → `+5V_FIB` and `F4` → `Q10` → `+5V` in netlist order at `J1` as P-2's chains. | TOML `[sqd50p04]` (`rth_ja_c_per_w`, `zth_ja_single_pulse_c_per_w`, `steady_short_max_a`), ruling 161 (e). The short-circuit margins (2.50 and 2.18 times to TJ(max) from 85 °C) are read on the datasheet's 1 in² board; the steady case, a supply current-limited between `F6`'s hold and trip, reaches TJ(max) at 1.2 A from 85 °C even there, which is why the supply's current limit must be a foldback or hiccup type averaging at most 0.8 A into a short, 1.5 times under that 1.2 A (`[external_supply_5v]`, fab README item 10, ruling 161 (m) and its fix round 1, Task 5b item 0; the constant-current option of at least 4.4 A was dropped, over the M12 contact's 4.0 A): this copper stands either way. The copper area is the datasheet's own condition, not **[engineering judgment]**; the thermal-via equivalent is. |

---

## 7. Keep-outs

| ID | Constraint | Source |
|---|---|---|
| X-1 | The barrier keep-outs of B-7, B-8, B-9, B-14 and B-23. | as there |
| X-2 | The CM5 IO Board (160 × 90 mm) sits over the digital region only, at the back-left by the exhaust. No analog front end, no part of the AGND region and none of the airflow path serving it lies under it. If it cannot be placed so, the decision reverts to a Pi 5 with a PCIe-FPC NVMe adapter, before panels are machined. **Rev B (2026-12-07):** `IO_BOARD_OUTLINE` (0, 0, 160, 90) is unchanged and lies in `DGND`: 12 mm to `SPLIT_X` = 172 and 4 mm to the NI island's back at y = 94 (rulings 74, 76). Holds. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | SPEC:842–843; SPEC:909–917; PLAN:909–913 |
| X-3 | Under the IO Board's shadow, component height is limited by its standoff. | **[engineering judgment]** The limit is real, but the standoff height is not in the sources. See Open question 10. |
| X-4 | **Corrected 2026-11-20 (R46): behind each MDR68 reserve 12.0 mm from the board edge, by 63.86 mm wide**, with 66.0 mm allowed per connector along the panel. The body is 16.70 mm deep from nose tip to rear, and its nose stands 4.70 mm beyond the edge. As written, this row reserved 51.32 mm "from the mating face": 51.32 is a width on the drawing, across the side hooks. MH Connectors drawing 3700-0121-01 rev 3.0 (03-27-15; sha256 `f24b828f…0d27`, recorded in full at `hardware/datasheet-params.toml` `[mdr68]`). **Rev B (2026-12-07):** rev B's corner keep-out is `J45` at the front-left: 12.0 mm deep, x 2.57 to 66.43 (`floorplan.md` §R.2; ruling 73). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | TOML `[mdr68].body_depth_mm`, `.overall_width_mm` (lines 455, 454); PE:65 |
| X-5 | **Corrected 2026-11-20 (R46): behind each dual BNC reserve 15.5 mm from the board edge** by 14.4 mm of width, 29.25 mm tall. The 36.2 mm is the part's overall length; 20.7 mm of it is the jacks, which stand beyond the body's front face, and that face is on the board edge. The footprint's 15.4 × 37.2 mm courtyard covers the jacks too and so reaches past the edge. Pad 1 is 14.45 mm in from the edge. As written, this row reserved 36.2 mm of board. Amphenol RF drawing 31-6575 rev A (preliminary, 4/18/13, sheet 2 of 2; sha256 `7ffb0a02…ef34`, recorded in full at `hardware/datasheet-params.toml` `[bnc_dual_isolated]`). **Rev B (2026-12-07):** rev B's corner keep-outs are `J13` (back-left, x 1.8 to 17.2) and `J20` (back-right, x 407.8 to 423.2), 15.5 mm deep (`floorplan.md` §R.2; ruling 73). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | TOML `[bnc_dual_isolated].body_depth_mm`, `.body_width_mm`, `.body_height_mm` (lines 538, 536, 537); PE:56–59; `hardware/lib/wl-sync.pretty/BNC_Dual_RA_Isolated.kicad_mod`:53 (F.Fab) and :67 (F.CrtYd) |
| X-6 | The two unnumbered 2.01 mm retention terminals of each BNC body carry no net. Keep every net's copper, and every zone, clear of them by the default clearance. | `hardware/lib/wl-sync.pretty/BNC_Dual_RA_Isolated.kicad_mod`:39, 46; TOML `[bnc_dual_isolated].pcb_ground_hole_dia_mm`, `.ground_terminal` (lines 533, 547). Treating them as isolated metal is **[engineering judgment]**. The sources say each shell is independently isolated, and that a footprint which commons the shells with the ground terminals models a different, front-isolated part (PA:392–396); whether the terminals touch either shell inside this part is not stated. See Open question 11. |
| X-7 | The MDR68 mounting holes (2.77 mm, 57.93 mm apart) are non-plated. Keep copper on all layers clear of them. | TOML `[mdr68].mounting_hole_dia_mm`, `.mounting_hole_span_mm` (lines 451–452); `hardware/lib/wl-sync.pretty/MDR68_Male_RightAngle.kicad_mod`:486, 492. The copper clearance is **[engineering judgment]**: whatever hardware passes through a non-plated hole belongs to no net, so copper beside it is an unplanned contact. |
| X-8 | Nothing overhangs the left or right board edge. The 20 mm between the board and each chassis side is the air path to the side exhaust. **Rev B (2026-12-07):** the board-to-wall gap carries no air (vents in the side walls above the board and in the lid); it is 5.0 mm, set by the BNC windows' 1.2 mm overhang and a 3.0 mm web, and the wall allowance is 8.0 mm a side (§12; ruling 87). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | SPEC:860–864 |
| X-9 | Tall parts are kept out of the line between the front-right intakes and the left-side exhaust where they would shade the diagonal flow. **Rev B (2026-12-07):** **retired.** There are no front-right intakes (ruling 84). | SPEC:836–838. What counts as tall is **[engineering judgment]**: the sources give the flow path, not a height. |
| X-10 | No fan, fan header or fan trace beside the microphone preamp or the photodiode front ends. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | SPEC:785–787; PLAN:915 |

---

## 8. Connectors and mechanical

| ID | Constraint | Source |
|---|---|---|
| M-1 | Place connectors first. Everything else is placed to serve them. | PLAN:926–927 |
| M-2 | Panel connector positions are dimensioned to ±0.1 mm, and every panel hole is derived from its placed footprint's position, never from a hand measurement. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | PLAN:923–924; PLAN:956–957 |
| M-3 | Face assignment. Front: the seven Intan bodies (`J37`, `J39`, `J41`, `J43`, `J46`, `J48`, `J50`), `J5` (reward remote; its port `J5B` is the remote's common since ruling 193, 2026-12-23, no longer a spare), `J36` and `J45` (recording NI), and the reward button. Back: `J20`, `J22`, `J24`, `J26`, `J29` (rig analog), `J13`, `J15`, `J17` (camera sync, with frame-time in on `J17B`), `J6` (reward driver, with frame-time in on `J6B`), `J57` (line-out), `J2` and `J3` (task-PC NI), `J19` (DB37). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | SPEC:789–799; PE:23–25, 36–42, 65–82 |
| M-4 | Dual BNC bodies are on an 18.0 mm column pitch, in one row per face. That pitch rests on a nut across-corners figure of about 16.5 mm that was never sourced from a drawing. Confirm it before fixing positions. **Sourced 2026-11-20 (R46):** Amphenol hex nut 31-5652 rev B is 14.2 ± 0.13 mm across flats and 2.8 mm thick, so about 16.4 mm across corners. 18.0 mm between columns clears it. The two nuts of ONE body are 16.0 mm apart, less than 16.4, so they must be turned flat to flat. **Rev B (2026-12-07):** unchanged at 18.0 mm. The rows are now `J46`, `J50`, `J43` (front), `J13` to `J6` and `J29` to `J20` (back); `J5` and `J57` are single bodies (ruling 86). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | PE:56–59; F6:88–100. See Open question 13. |
| M-5 | Front-edge board-mounted items total 132.0 mm (two MDR68) plus 140.4 mm (eight BNC bodies). Back-edge items total 132.0 + 176.4 + 69.4 mm (two MDR68, ten BNC bodies, DB37). With the panel furniture, the back face has 7.2 mm of slack in a 450 mm panel and takes no further connector. **Rev B (2026-12-07):** front board-mounted items 132.0 (two MDR68) + 4 bodies; back 132.0 + 69.4 + 10 bodies. Costed by sub-plate window, the back row's allotments total 411.60 mm in 427.4, the ground post above the row (`floorplan.md` §R.2; rulings 73, 75; fix round 1). **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | PE:65–82; PE:27–30 |
| M-6 | The right-hand 130 mm of the front face is the strip for the two 60 mm intake fans, two cutouts of about 65 mm. No front-face connector is placed behind it. **Amended 2026-11-20**: this row said "a 170 × 82 mm strip". **Rev B (2026-12-07):** **retired.** No fans on the front panel: intake and exhaust are on the side walls and the lid (DESIGN §4 item 4; ruling 84). | **Ruled by the user on 2026-11-20: "the fan strip is 130 mm (2 × 65 mm fans)".** PE:68 (2 × 65.0 = 130.0); SPEC §9.7, "60 mm needs ~65 mm". The 170 mm of SPEC §9.6 was the space the two-row front freed, not what the fans need, and SPEC carries a note of the same date saying so. PE's single row does not leave 170 mm: `floorplan.md` §2.1. |
| M-7 | **Corrected 2026-11-20 (R46): BNC port axes are 7 mm and 23 mm above the seating plane** (31-6575 rev A, "7 REF", and the 16 mm pitch). As written: BNC port axes are 6.63 mm and 22.63 mm above the board's top surface, so the standoff height sets where the BNC row lands on both panels. Choose the standoff (anything from about 5 mm up fits) before fixing panel drawings. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | PE:104–120; DR:378. See Open question 17. |
| M-8 | The MDR68 row will not centre on the same height as the BNC row (a 9.10 mm body against a 29.25 mm one). Plan for it to sit lower on the panel, or to be shimmed. | PE:121–124; TOML `[mdr68].body_height_mm` (line 456) |
| M-9 | **Superseded 2026-11-20 (R46): there is no set-back.** The panel seats on the BNC body's front face, and that face is on the board edge, so the panel's inner face is at the board edge on both faces. The jacks stand 20.7 mm beyond it, 8.6 mm of that thread, and a 3.0 mm panel with a 2.8 mm nut leaves 2.8 mm of thread. The chassis depth is the board's 240 mm plus two panels. The edge datum is inferred from the drawing, which states no board edge: the body's front face runs down to the seating plane, so the board cannot pass it. As written: The board's set-back from each panel equals the BNC body depth (36.2 mm) less its protrusion through the panel, which is not dimensioned. Both the front and back edges carry BNCs, so the board depth and the chassis depth are tied together by twice this figure. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | PE:125–128; DR:226–230. The "twice" is arithmetic on M-3. |
| M-10 | Panels are 3.0 mm aluminium. **2026-11-21 (ruling R12):** each MDR68's opening is 53.3 × 14.0 mm, to admit the cable's mating shell, with a jacksocket at each of its two fixings, proposed in a counterbore that leaves a 0.8 mm land (`panel-elevations.md` §8). A coupon test-fit gates all of it. | PE:130–132; D3:3 |
| M-11 | The MDR68 footprint is built from the MH drawing: four staggered rows of 17 at 1.905 mm, 0.85 mm holes, a 41.91 mm array. **Read from the drawing 2026-11-20 (R46):** rows from the PCB edge inward hold contacts 36…68 even, 35…67 odd, 2…34 even, 1…33 odd; contact 1 is at the right seen from the component side with the edge up; the row datum is the PCB edge; the boardlock holes are on the second row's line. The footprint had the map wrong, was mirrored, and had the holes 0.95 mm too far in; all are corrected and asserted by `check_footprint_geometry.py`. Not checked against a part. As written: Its tail-row-to-contact map is unverified. Route to it, and do not release for fabrication until the map is confirmed. The sources require that before fab, not before layout. | TOML `[mdr68]` (lines 446–453); DR:207–224 ("required before fab — not before Task 14", :221); DR:376; D3:83 |
| M-12 | Confirm the MDR68 map before routing the escape from any of the four connectors, not only before fab. **Done from the drawing, 2026-11-20 (M-11).** | **[engineering judgment]** This is deliberately earlier than M-11's source. Each contact's X position is fixed and only its depth row may change (D3:69–71), so a late change re-routes the escape of up to 4 × 68 pins, and the check is minutes with a drawing already in hand. |
| M-13 | The M12 inlet is panel furniture with flying leads. It has no footprint and puts no load on the board. **Placed 2026-11-20** (the user: "Elsewhere on the back"): X = 210 mm, 50 mm above the board's top surface, above `J2`'s left end, its leads running over `AGND` only to `J1` (`panel-elevations.md` §7). **[engineering judgment]** **Rev B (2026-12-07):** the M12 is back **in the row**, at x = 164.3, its axis 15.0 mm above the board, straddling `SPLIT_X` beside the star; the ground post beside it above the row, at x = 170.0, 45.0 mm up (`floorplan.md` §R.1; ruling 75, fix round 1). This row's X = 210, 50 mm up, is rev A's. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | TOML `[m12_inlet].termination`, note (lines 482, 502–504); PA:779–782 |
| M-14 | `J19` is a board-mounted horizontal DB37 on the back edge, allowed 69.4 mm of panel width. | `analog-frontend.kicad_sch`:13961; PE:78 |
| M-15 | `J56` (the chassis earth stud) is an M3 plated mounting-hole pad on `CHASSIS_GND`. Place it where a bond strap can reach it. | `power.kicad_sch`:8882; NET:258, 2036; SPEC:872. Accessibility is **[engineering judgment]**. |
| M-16 | Board mounting holes other than `J56` are isolated: non-plated, or plated with no net and clear of every plane. **Rev B (2026-12-07):** eight new holes `H3` to `H10`, unplated M3, no net (`floorplan.md` §R.1; ruling 81). This row's positions are rev A's. **Rev B fiber (2026-12-19):** re-derived in §15 (`floorplan.md` §S; rulings 163 to 176). | **[engineering judgment]** The schematic has no mounting-hole part other than `J56` (NET `component_values`; `J19`'s two `SH` pads are the D-sub's own shell holes, G-20), and a second metal path to the chassis would defeat the single-point bond of G-3. **Placed 2026-11-22 (task R0), the user's decision:** "Use these 8", then the one at (5, 20), which lies under the CM5 IO Board, moved to (165.5, 12) ("Move to (165.5, 12)"). Eight unplated 3.2 mm (M3) holes with no net, `H3` to `H10`, at (165.5, 12), (212.5, 16.5), (425, 41.5), (83, 125.5), (287, 120), (100, 220.5), (300, 223.5) and (425, 225) mm in the board frame. The positions are proposals measured on the placed board: none is in the NI or Intan island, and a 3.6 mm radius about each clears every courtyard. Each has a rule area `mh_H3` to `mh_H10`, a circle of 3.6 mm on all four copper layers with no track, via or pour, so the hole is clear of every plane; the radius is **[engineering judgment]**, an M3 washer of 7 mm plus margin (`placement.md` §7). |
| M-17 | `J7` (the 40-pin GPIO header) and `J18` (the internal USB header) are placed where the ribbon and the USB cable from the CM5 IO Board reach them, inside the digital region. | NET:226, 235; SPEC:206–209; SPEC:909–912. Position is **[engineering judgment]**; it depends on Step 1b. |
| M-18 | The four fan headers are 3-pin 2.54 mm on the PC fan pinout, with pin 3 left unconnected but present. | SPEC:880–882; SPEC:903–907; `power.kicad_sch`:3269; NET:254–257 |
| M-19 | The reward button `J4` belongs to the front face. | SPEC:91; SPEC:798; `taskpc-digital.kicad_sch`:24922. Whether it is soldered to the board at the front edge or panel-mounted and wired is Open question 14, **decided [the user, 2026-12-06]: panel-mounted and wired to `J4`'s pads.** The button is CIT `CH1NASS`, a changeover switch **[the user, 2026-12-23]**, in place of E-Switch `PV6F240SS`. |
| M-20 | Board silkscreen port labels match the panel's: `J5B` "REMOTE COM" (the reward remote's common, ruling 194; "spare" before), `J17B` "CAM FRAME EYE" and `J6B` "CAM FRAME BEH" (back). **2026-11-21 (ruling R11):** port A of each body is the upper panel hole and port B the lower, so these three are lower holes; `panel-elevations.md` §4 has every port. | PE:152–161 |

---

## 9. Thermal and airflow

| ID | Constraint | Source |
|---|---|---|
| T-1 | Air crosses the board diagonally, from two 60 mm intakes on the front-right to two 60 mm exhausts on the left side panel. Placement follows from it. | SPEC:830–838 |
| T-2 | The CM5 and its NVMe are downstream of the analog section in that flow, at the exhaust. | SPEC:783–784; SPEC:842–843; PLAN:905–907 |
| T-3 | The analog section wants thermal stability rather than cooling. Do not place it in the direct airstream. | SPEC:844–847 |
| T-4 | The heat-dissipating parts on the board itself (`U1`, `U2`, `U3`, `U4`, `U63`) are kept off the analog region and out of the path between it and still air. | SPEC:775–778 for the sensitivity. The list is **[engineering judgment]**: the sources quantify only `U3` and `U4`, at about 0.16 W and 0.07 W (PA:822). |

---

## 10. Assembly

| ID | Constraint | Source |
|---|---|---|
| D-1 | Only hand-solderable packages: nothing finer than SOIC or TSSOP, nothing below 0603, no BGA or QFN. There are two recorded exceptions, the `MCP4728` (`U55`, MSOP-10 at 0.5 mm pitch) and the bottom-terminated inductor `L1`. Leave room round both for flux, a fine tip or hot air, and magnification. | SPEC:948–950; SPEC:952–958; SPEC:960–970. The rework room is **[engineering judgment]**: it serves the hand-build plan. |
| D-2 | Place every DNP footprint. There are ten: `U62`, `C135`, `C136`, `FB3`, `R170` (opto-ni's isolated 5 V fallback); `R120`, `R121` (the fourth comparator channel); `R196`, `R197` (photodiode gain trim); and `R224` (`J19`'s shell bond, added by L1). | DR:307–318 for the first nine; PA:805 for the tenth. Re-derived for this document from `(dnp yes)` in the committed sheets. |
| D-3 | `R224` takes 0 Ω, 10 Ω or nothing, chosen at bring-up, so its 0603 pads stay reachable after the DB37 is fitted. | PA:788–798; `analog-frontend.kicad_sch`:3030; `analog-frontend.kicad_sch`:20672. Access is **[engineering judgment]**. |
| D-4 | `C162` is fitted on every board as built and may be removed after the board-1 noise measurement. See B-15. | PA:886–889; ASM:21 |

---

## 11. Verification

| ID | Constraint | Source |
|---|---|---|
| V-1 | DRC is run as `kicad-cli pcb drc --exit-code-violations --severity-all -o hardware/breakout/drc.rpt hardware/breakout/breakout.kicad_pcb`, and the expected result is exit code 0. | PLAN:932–933 |
| V-2 | The net classes of §4 and the keep-outs of §3 and §7 are entered as board rules before routing starts, so V-1 tests them. **Entered 2026-11-20** (`placement.md` §8): the classes are in `breakout.kicad_pro`, and their minimum widths, N-12, N-13, S-5 and (2026-11-21) N-16 are rules in `breakout.kicad_dru`, because KiCad does not enforce a net class's width as a minimum. | **[engineering judgment]** The project file had none when this was written, and a rule that exists only in this document is not checked by V-1. |
| V-3 | Every panel connector's placed coordinates are checked against the panel drawing before panels are machined. | DR:234–256; DR:379 |
| V-4 | Render the top and bottom, and confirm that the isolation slots are unbroken, that no copper crosses them, and that the barcode net is away from the analog region. The plan's check also says "and the front edge"; read that part as K-4. | PLAN:975–976; PLAN:880–899 |
| V-5 | When the netlist is exported for import into the board, treat "schematic has annotation errors" on `kicad-cli`'s stdout as a failure. | F6:173–175 |

---

## 12. Rev B re-derivations (2026-12-07)

Rev B (`docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md`, "DESIGN") changes the
board's outline, its edges and its islands. Every rule whose reason was a rev-A geometry
fact is re-derived here: its old reason, why rev B changes it, and the rule as it now
stands. The geometry is `floorplan.md` §R; the rulings are 73 to 87 of
`docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md` (88 to 92 for the judge's
rules, task 7). Each row above carries a
one-line "Rev B" note pointing here. Rules not listed keep their text.

| Rule | Old reason | What rev B changes | Rule for rev B |
|---|---|---|---|
| S-2 | SPEC's nominal 430 × 240, a 2U rack chassis | DESIGN §3.3: a smaller off-rack box that still fits a 445 mm rack opening; the mux bank's band is gone | **425 × 180 mm.** The back edge's positions set the width (411.60 mm of row allotments in 427.4; 2 × 8.0 mm walls by X-8; a 441.0 mm box); the left column (IO Board 90 + NI straddler line + LEDs) sets the depth (`floorplan.md` §R.2, §R.3) |
| M-4 | 18.0 mm clears the 31-5652 nut (16.4 across corners) | nothing in the pitch; the rows change | 18.0 mm within each group: `J46`, `J50`, `J43`; `J13`, `J15`, `J17`, `J6`; `J29`, `J26`, `J24`, `J22`, `J20`. `J5` and `J57` are single bodies in windows of their own |
| M-5 | rev A's face totals in a 450 mm panel | four Intan analog bodies, the button and the fans leave the front; the M12 and the ground post join the back row | Front: 132.0 + 21.4 + 57.4 + two LED windows (17.0, 22.0) = 249.8 mm, buttons above the row. Back row: 75.4 + 66.0 + 20.0 + 21.4 + 66.0 + 69.4 + 93.4 = 411.60 mm in 427.4, 15.80 mm of slack, all under the IO Board's edge (x 140.0 to 154.3); the ground post (17.25 mm: its nut, 13.75 across the corners, + 3.5) above the row. In the row it overran by 1.45 mm (428.85). **The back takes no further connector at the split**: the free stretch is under the IO Board's edge |
| M-6 | the user's 130 mm front fan strip | DESIGN §4 item 4: no front fans | **Retired.** `FAN_STRIP_X` goes with it |
| M-13 | "Elsewhere on the back": no 20 mm in the row beside `J57`'s plate and the IO Board | the split moves to 172 and `J57` to 185.0, leaving 154.3 to 174.3 at row height, right of the IO Board's x = 160 | The M12 is in the back row at x = 164.3, axis 15.0 mm above the board's top, straddling `SPLIT_X`. Its flange (156.05 to 172.55) clears the IO Board's x = 160 and is under its 29.25 mm underside |
| M-16 | the user's eight positions on rev A's placed board | rev A's coordinates are off rev B's board or on its connectors | `H3` (200, 26), `H4` (419, 26), `H5` (419, 174), `H6` (300, 92), `H7` (285, 174), `H8` (105.5, 150), `H9` (215, 92), `H10` (84, 166): unplated M3, no net, 3.6 mm keep-out. None has its keep-out in the NI or Intan region or under the IO Board (rev A's refusal), and each M3 washer's edge (3.5 mm) is at least 2.5 mm (B-7) from island copper: the screw, washer and standoff are chassis metal, and the chassis is `DGND` at `NT3`. The NI island has no hole; its front-left corner is 85.2 mm from `H10` (rev A's was 101.9 from its nearest hole) and `J45`'s two jacksockets, at x 5.5 and 63.5, fix that edge to the front panel. Proposals; task 6 moves any by ≤ 5 mm, keeping those conditions, and records it |
| X-2 | the IO Board over `DGND` only, 10 mm from `SPLIT_X` = 170 | the outline is unchanged; the split and the NI island move | Holds: (0, 0, 160, 90) is inside `DGND`'s (0, 0, 172, 94); 12 mm to the split, 4 mm to the NI island (2.75 to its band) |
| X-4 | 12.0 mm behind each MDR68 | the MDR68 at a corner is now `J45` alone | `J45`'s 12.0 × 63.86 mm keep-out is the front-left corner, inside the NI island |
| X-5 | 15.5 mm behind each dual BNC | the corner bodies are `J13` and `J20` | Back-left `J13` (x 1.8 to 17.2), back-right `J20` (x 407.8 to 423.2), 15.5 mm deep. Their windows overhang the board edge by 1.2 mm, inside the 10 mm wall allowance |
| X-8 | the 20 mm between the board and each chassis side was the air path to the side exhaust fans: 1,640 mm² per side, about 7 m/s at two 12 CFM fans, a whistle near 14 m/s (SPEC:860–864, 877–881) | DESIGN §4 item 4: intake and exhaust through the side walls and the lid. The vents open above the board's top surface (8.2 mm above the floor), so no air passes between the board's edge and the wall | Nothing overhangs the left or right board edge except the BNC windows' 1.2 mm in the panels. **Side gap 5.0 mm** (1.2 overhang + 3.0 mm aluminium web, no thinner than the panel + 0.8 fit tolerance, the last two [engineering judgment]); **wall allowance 8.0 mm a side** with a 3.0 mm sheet. Box 425 + 16 = 441.0 mm, 4.0 mm inside 445. SPEC's velocity limit moves to the vents: at least 1,640 mm² open per side |
| X-9 | tall parts out of the front-right-to-left diagonal flow | no front intakes; side-wall and lid vents | **Retired.** The flow path is the box builder's (DESIGN §4 item 4) |
| G-5 | `NT3` at the inlet star cluster, beside `NT1` (rev A mid-board, about (165, 100)) | the M12 is at the back edge, and the ground post (DESIGN §4 item 3) is a `CHASSIS_GND` terminal wired to `J56` | `NT3` at the back-edge star beside `NT1` (about (168, 35)); `J56` at about (166, 48), `DGND` side, outside the IO Board's outline; the post's ring-lug wire to `J56` is the only conductor from the post |
| G-10, G-11 | one corridor near `NT1`; `NT1` mid-board so the 32 mux address lines crossed near it | no mux address lines; every remaining G-11 net (comparator outputs, I2C, `+3V3`, `+12V` to `U2`, frame-time, `CAM_FRAME_THR`, `P5_RAW`, `FAN_12V_RAW`, `PD1_COMP_PFI_BUF`) can cross at the back | The corridor is the split from y = 16 to 70 (`CORRIDOR_Y`), beside `NT1` at about (172, 30). The comparators (K-25) sit at the split in that span |
| B-1 | one straight barrier line, front to back | the line is shorter | The split is x = 172 from y = 0 to 120: one straight line |
| B-2 | the islands' segments on rev A's 240 mm board | the NI line needs 78.6 mm with `U62` on it and has 77.5 (97.8 to 175.3); the Intan island holds two INA105s, not eight | NI: side x = 75 (`U56` to `U61`), back y = 94 (`U62`), both facing `DGND`. Intan: back line `DGND`-facing x 113 to 172 (`U65`, `U63`, `C162`, `U2`), `AGND`-facing 172 to 192 (`U39`, `U41`). No straddler at a corner |
| B-17 | eight INA105s on the island, `MUX_OUTn` at pin 3 | no muxes; `U39`, `U41` tap `A_PD1_NI_BUF`, `A_PD2_NI_BUF` (DESIGN §4 item 10) | `U39` and `U41` wholly on the island, pins 1 to 4 toward the line. Only four `AGND`-domain conductors cross between `AGND` and `INTAN_GND`: `A_PD1_NI_BUF`, `A_PD2_NI_BUF` (pin 3) and the two `AGND` sense traces (pin 2), across y = 120 between x 172 and 192 |
| B-18 | the sense trace from the plane at the channel's mux | the signal's source is now `U32`, the NI buffer | Each `A_PDn_NI_BUF` crosses beside its own `AGND` sense trace, taken from the `AGND` pour within 10 mm of `U32`, the two the same length |
| B-19 | the muxes beside their INA105s | no muxes | **Retired** |
| K-4 | `U64` the Intan barcode opto, `J46` at the end farthest from `J37` to `J43` | `U64` is removed; `U65` carries `BARCODE_INTAN` and `STIM_TRIG_INTAN` (and `RHS_STIM` in); `J46` = `BARCODE_INTAN_BNC` and `STIM_TRIG_INTAN_BNC`; only `J43` carries analog outputs | `U65` at the Intan line's left end (about x 124), farthest from `U39`/`U41`; `J46` at the Intan group's left end (125.0), farthest from `J43` (161.0). The isolated barcode nets stay inside the island and clear of `INTAN_AO1`, `INTAN_AO2` and the two INA105s by K-4's 2.5 mm |
| K-15 | the 10 Ω at the connector, centre and shield as a pair | task 3 adds a 1k shield leg per channel (`R225` to `R237`), so each receiver's two inputs are each a 1k from the cable | The pair runs from the BNC (or `J19`) to the receiver; the shield's 1k and the centre's 1k sit side by side at the receiver, equal in length after them. The 10 Ω stays at the connector. The bodies moved 2.5 mm left (`J20` 415.5), so the front ends stay directly behind them |
| K-31 | `U67`, `U68` beside the mux bank | removed | **Retired** |
| S-1, S-3, S-4, S-6, S-7, G-9, G-10, B-7, B-14, K-3 | four copper layers: signal / GND / power / signal, JLCPCB's `JLC041611-7628` | the user chose six layers on 2026-12-12 (signal / GND / signal / signal / power / signal), because stage 11 does not fit two signal layers (task 11k) | Ruling 122. The power planes move from L3 (`In2.Cu`) to L5 (`In4.Cu`); L3 and L4 carry tracks only; every band, slot and gap holds on all six layers; PCBWay's published build. S-8 and N-17 are new |
| S-6, K-18 | the exception for the mux bank's eight `-12V` branches on L2 (the user, 2026-11-28, task R10) | no mux bank, so no pin 27 to reach | **Exception retired** (ruling 94): no track on L2, and `AGND` under the `A_*` nets uncut |
| P-1 | `J1` on the boundary near the M12 (rev A mid-board) | the M12 is at the split in the back row | `J1` at the back-edge star, `AGND` side, about x 177, y 20 to 35: under 40 mm of lead from the inlet, which runs over `AGND` and the split only |
| S-5 | `U3` and `U4`, HVSSOP-8, 0.15 mm between their own pads | `U4` is the ADP7182 in TSOT-23-5 (task 2): 0.60 mm pads at 0.95 mm pitch, 0.35 mm apart (`[adp7182]`) | 0.15 mm only at the `MCP4728` and `U3`; `U4` takes the default |
| N-16, P-6 | pad 9 of `U3` and `U4`, the PowerPADs | rev B's `U4` has no exposed pad | `U3`'s pad 9 is the only exempt pad and the only PowerPAD (ruling 89) |
| P-5 | `U4` the TPS7A3001: IN pin 8, OUT pin 1, DNC pin 7, FB/NR parts `R3`, `R4`, `C19`, `C18` | `U4` is the ADP7182: 1 GND, 2 VIN, 3 EN, 4 ADJ, 5 VOUT (ADI Rev. M Table 5, p.7); `C18`, `C19` are gone | `C17` at pin 2, `C20`/`C21` at pin 5, `R3`/`R4` (`U4_ADJ`) and `R262`/`C164` (`U4_NR`) at the pins, all within the judge's 6 mm; pin 7 bare on `U3` only. `U4` is placed turned 180° so VIN faces `C17` (ruling 89). The no-via clause stands for `U4` as **[engineering judgment]**: ADI's layout section is not transcribed in the TOML |
| G-18 | ten `*_SHLD` nets, each to `AGND` only through its 10 Ω | task 3 adds a 1k shield leg per channel into the receiver's −In | The 13 legs are held as the shields: no pour on or touching them (ruling 88); they are ANALOG by their `A_` prefix |
| P-14 | two headers toward the front-right intakes, two toward the left side | two headers (DESIGN §4 item 8); no front intakes | `J52` and `J53` in `DGND` near the left side wall, far from the microphone and photodiode stages at the back-right (K-17) |

**Open questions settled for rev B.** 14: `J4` is panel-mounted (the user, 2026-12-06),
now above the row (ruling 79). 15: two front-panel LED windows (ruling 80). 16 and
`floorplan.md` 5: the star is at the back edge (ruling 75). `floorplan.md` 6 and 7: no
front fans (ruling 84). 19 is the box builder's (DESIGN §4 item 3): `J19`'s shell holes are
4.65 mm from the rig-signal plate's window, centre to edge (rev A 5.55; `floorplan.md` §R.2).

## 13. Juicer fiber links: the fault table (rev B three-sided Task 5, 2026-12-16)

Task 5 (ruling 160) moves the Juicer's three lines onto ST fiber: the reward command out of the
board (`U101`, HFBR-1414TZ, from `RWD_DLVR` through `U10` channel 3 and `RWD_DLVR_FIB`), the
witness into it (`U96`, HFBR-2412TZ, on `RWD_WIT_CLAMP` to GPIO18) and the status serial into it
(`U97` on `JUICER_STATUS`, 2.2k to `+3V3` (`R321`), through `U7` channel 4 to the CM5's GPIO19,
J7 pin 35, read with a PIO UART; Task 5b item 1, ruling 162 (b), which removed the status's own
MCP2221A `U99`, its USB-B `J61` and their parts). The cases are the wl-juicer
draft's (8750b11, §3 and §4), at this board's end. Dark is HIGH on every receiver here, as at the
Juicer. `tests/hardware/test_booth_fiber.py` `test_juicer_fault_table` checks every row the board
controls; the numbers are `datasheet-params.toml` `[reward_enable]`, `[reward_tx]`,
`[reward_witness_pullup]`, `[juicer_status_pullup]`, `[st_rx_pullups]`, `[tps22918]` and `[tlv803e]`.

| Case | Reward (board to Juicer) | Witness (Juicer to board) | Status (Juicer to board) | The board controls it |
|---|---|---|---|---|
| Board off | Dark. The LED's anode is fed through `U104` (TPS22918), whose ON is held under its 0.5 V VIL by fitted parts: `R340` (100k to `DGND`) and `R333`, `RWD_EN_N`'s only pull-up, to the absent `+5V`; everything else on `RWD_EN_N` can only sink. `Q4`'s gate is held by `R325` (100k to `DGND`). With `+5V_FIB` up and `+5V` down the LED stays dark; switched off, `U104` passes at most 5 µA, under the 114 µA that would light the LED to the Juicer's −40 dBm. | The CM5 is off; nothing reads it. | The CM5 is off; nothing reads it (`U7` unpowered). | Yes: `test_reward_tx_dark_when_off`, `test_reward_switch` |
| Power-up | Dark at every level, in any order, at any ramp: `U105` (TLV803E) sinks `RWD_EN_N` from 0.7 V of `+5V` up to its 4.2 V threshold, and `U102` sections A–C sink it while a rail is under its trip (`+5V` 4.466–4.594 V, `+5V_FIB` 4.584–4.717 V, `+3V3` 3.078–3.160 V). Each trip's low end is at least 10 mV over the rail's valid level (`+5V` 4.454 V, `+5V_FIB` 4.57 V, `+3V3` 2.7 V). `+5V_FIB`'s level is the reward LED's own: `R324` (39 Ω) gives at least 62 mA there, so a lit LED is never dim (ruling 161 (m)); the receivers' outputs are trusted only from 4.75 V, a recording-integrity statement the enable does not gate. The LED can light once every rail is over its trip's high end, and then no sooner than `C240`'s release delay (0.21 ms or more); statically the enable is level-held, so a stalled rail holds it dark (ruling 160 (j), (m)). | Reads HIGH (2.66 V or more; 2.56 V or more with `+5V_FIB` not yet up, the receiver's 250 µA IOH taken as its unpowered leakage, a bench item) until the Juicer lights it. | Reads HIGH, an idle mark, from the moment `+3V3` is up, with `+5V_FIB` up or not (2.67 V or more; 2.57 V with `U97` unpowered, its 250 µA IOH taken as its unpowered leakage). | Yes: `test_reward_enable_through_power_edges`, `test_st_receivers_dark_and_unpowered_levels` |
| Power-down | Statically level-held; the dynamic tail is bounded at the design slews by typical timings. The first rail through its trip's low end sinks `RWD_EN_N`; `C240` empties in about 1.5 µs (at the LM339B's 4 mA, specified over temperature) and `U104` is off within the 6.2 µs kill time ([engineering judgment], typical timings); `QOD`, tied to `VOUT`, discharges the anode. A lit LED can stay lit up to 5.7 µs (`+5V`) or 5.5 µs (`+5V_FIB`) after its rail passes its valid level at the design slews, and never more than the kill time at any slew: the tail of a pulse a valid command lit, under half the Juicer's 54.9 µs lit-width filter (ruling 161 (j)). On slow ramps the LED is dark before the rail reaches its valid level. The enable never starts a pulse with a rail under its level: where `U102`'s `+5V` section leaves its common-mode range (`+5V` 3.65 V) before `U105` asserts (up to 50 µs after `+5V` reaches 3.70 V), `C240`'s slow rise holds ON under VIL (0.38 V at most in the simulation; from the sunk level ON needs at least 86.5 µs to reach VIL there, 1.73 times the supervisor's 50 µs). That holds while a sink is powered: on a collapse of `+5V` fast enough to outrun the sinks, `C240` holds ON over VIL for about 245 to 325 µs, and `U10` (on `+5V`) darkens `Q4`'s gate instead (ruling 161 (j)). Below the comparator's working supply `U105` holds `RWD_EN_N` down to 0.7 V of `+5V`, under which ON cannot reach VIL. | Reads HIGH, then the board is off. | Idle (HIGH, `+3V3` still up as `+5V_FIB` falls), then silence: the host's 2500 ms rule. | Yes: `test_reward_enable_through_power_edges` |
| Dead LED driver | `U101` open, `Q4` stuck off or `U104` failed open: dark, no command, no doses. `Q4` stuck on: the LED lights when `U104` comes on (every rail over its trip): one rising edge, so one dose (the Juicer's input is edge-triggered, draft §4), then nothing; the witness records it. `U104` failed short: commands still pass, and the power edges no longer gate the LED; `Q4`'s pull-down still holds it dark with `U10` off. The anode supply's only other connection is `R343` (47k) to `U108`'s input, the "reward available" tap to U78 (Task 5b item 2): a failed input can push at most 72 µA into it, under the 114 µA that keeps the LED dark (`[mcu_status_inputs]`). | — | — | Partly: the LED has no path but its resistor, `U104` and `Q4`; the single dose from a stuck-on `Q4` is not preventable on this board |
| Pulled fiber | The reward fiber dark: no command. | `RWD_WIT` reads HIGH (2.66 V or more): a fault once it lasts `T_fault`. | Reads HIGH, an idle mark, then silence by the 2500 ms rule. The other receivers read their dark levels too: `PD1_COMP`/`PD2_COMP` LOW (no light), `CAM_FRAME_EYE`/`CAM_FRAME_BEH` HIGH (idle), `HUB_RX` LOW (the AFBR-2624Z's dark level, AV02-4369EN p.10 note 10; no edges: the link is lost and `LINK_VALID` falls). | Yes: `test_st_receivers_dark_and_unpowered_levels` |
| Ambient light into an open port | — | An open witness port (`U96`) can read room light as "armed, idle": the receiver is guaranteed dark only under 0.1 µW (−40 dBm, AV02-0176EN p.26) and its output is unspecified up to 4 µW. | An open status port (`U97`) can read light as a break. So can an open PD or frame-time port. | No: **cap every empty receiver port** (the draft names L-com DSTCP-RSTADPTN, a nickel-plated brass ST cap on a lanyard, for the Juicer's own port); Task 16's hardware list carries the caps |

Fiber for every Juicer link: glass multimode 50/125 µm (OM2, OM3 or OM4), ST, at most 100 m and
2 inline matings; not OM1, which can overdrive the receiver by up to 3.0 dB (`[juicer_fiber]`).

**Rules this task leaves stale, for the layout tasks.** K-28 (the frame-time clamps), K-36 (`R203`
on `J6`), M-3 and M-20 (`J6`, `J17B` and `J6B` as frame-time ports), G-11 and G-22 (`U76`,
`CAM_FRAME_THR` and the frame-time clamps), K-5 and M-4 (`J6`, `J20`, `J57` in the rows) and N-17's
witness margin name parts or nets Task 5 removed. They stand until the layout tasks re-derive them.

## 14. Fiber ports on the booth side: positions and hole families (rev B three-sided Task 5b, 2026-12-19)

Task 5b items 3 and 4 (ruling 162 (d), (e)). Every fiber port leaves through the booth face. Two
hole families; the layout task places them, and derives every panel hole from the placed
footprint (M-2). The booth-fiber parts are not on `breakout.kicad_pcb` yet, so no coordinate is
given here.

| ID | Constraint | Source |
|---|---|---|
| F-1 | **Versatile Link family** (`OptoDevice:Broadcom_AFBR-16xxZ_Horizontal`): `U109` (hub Tx, AFBR-1624Z), `U110` (hub Rx, AFBR-2624Z), and the spares `U111` (AFBR-1624Z, `SPARE_VL_TX`) and `U112` (AFBR-2624Z, `SPARE_VL_RX`), DNP. Board holes: four pins on 2.54 mm and two housing pins 7.62 mm apart, 7.62 mm behind the pin row (the footprint has 7.70: `verify_afbr`), Ø1.2 mm plated (the drawing's Ø1.01 or larger). The housing pins' centres at least **1.85 mm** inside the board edge, the port and its latch clip overhanging the edge into the panel. The four sit side by side, hub pair first, spares next (horizontal housings interlock, p.5). Panel: a window for each housing's 10.16 mm end-view width; its height and clearance come from the Versatile Link connector's drawing, which is not on hand. **[engineering judgment]** **Rev B fiber (2026-12-19):** the four are two interlocked pairs, hub pair and spare pair, each in one panel cut-out, 3.0 mm of aluminium apart, so the spare pair's window can be blanked by itself (ruling 169 (c)); the cut-out is AN1035's housing end view plus 0.5 mm a side, 21.32 × 10.3 mm, gated by a coupon (ruling 169 (g)). | AV02-4369EN p.3, p.4, p.5; `[afbr_1624z]` |
| F-2 | **ST family** (`wl-sync:HFBR_ST_Tx`, `wl-sync:HFBR_ST_Rx`): the speaker link's `U85`, Task 5's `U92`-`U97` and `U100`/`U101`, and the spares `U113` (HFBR-1414TZ, `SPARE_ST_TX`) and `U114` (HFBR-2412TZ, `SPARE_ST_RX`), DNP. **Spare reach (2026-12-19, Task 5b fix round 2):** `U113` on `R346` 59 Ω reaches 100 m of 50/125 with **at most one inline mating** (0.13 dB over the receiver at 0.75 dB per mating, `[fiber_spares]`), less than `[juicer_fiber]`'s two; a link that needs two matings is a redesign, not a fit. Board holes: eight on 2.54 mm, Ø1.1 mm; the edge datum 8.89 mm in front of column A. Panel: a hole for the 3/8-32 UNEF thread, the wall at most 2.8 mm with the HFBR-4411Z nut and washer. The spares sit at the end of the ST row. | AV02-0176EN p.4, p.10, p.13; `[hfbr_st_nut]`; ruling 159 (n); `[fiber_spares]`, ruling 162 fix round 2 |
| F-3 | The spares' lines (`SPARE_VL_TX`, `SPARE_VL_RX`, `SPARE_ST_TX`, `SPARE_ST_RX`, U78 GPIO9, 14, 15, 23) are U78's pad alone while unfitted. Keep each short and away from the DAC outputs' and the audio ADC's nets; firmware leaves the pads at reset (input buffer off, pull-down on) until a part is fitted. | `[rp2350]` pad_reset, RP2350-E9; `[fiber_spares]` |

## 15. Rev B fiber re-derivations: four connector sides (rev B three-sided Task 8, 2026-12-19)

The user's option 3 (2026-12-19) puts the rack connectors on two sides, and the booth side
carries only fiber (AMD2). The board is 320.0 × 240.0 mm with four connector sides: rack
(y = 0), rack-end (x = 320.0), booth (y = 240), Pi (x = 0). This supersedes AMD1 §3.2's three
sides (ruling 163). The width is the user's decision of 2026-12-19, made on the review of
this section's first issue (300.5 mm); fix round 1 re-derived the rows below for it. The
geometry is `floorplan.md` §S and the panels are `panel-elevations.md` §S. The rulings are 163
to 173, 175, 176 and 179 of `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md`.
Every rule below whose reason was a rev-B geometry fact is re-derived: its old reason, what
the fiber board changes, and the rule as it now stands. Each row above carries a one-line
"Rev B fiber" note pointing here. Rules not listed keep their text and §12's rev B reading.

| Rule | Old reason (rev B, §12) | What the fiber board changes | Rule for rev B fiber |
|---|---|---|---|
| S-2 | 425 × 180: the back row's allotments and the left column's depth | the rack connectors fill two sides; the Intan island and `J36` meet at the rack corner | **320.0 × 240.0 mm.** `BOARD_W` is the user's decision (2026-12-19). The rack run (285.1 mm of windows) and the corner, where `J36`'s courtyard clears the Intan band, need 300.25; the rest is `AGND` column. `BOARD_H` comes from the rack-end, which needs 238.5 mm with its LED window, leaving 1.5 mm; the Pi side needs 226 (`floorplan.md` §S.2, §S.3; ruling 164 (d), (f)) |
| M-2 | panel holes from placed footprints | ST holes, Versatile Link cut-outs and underside MDR68 openings join | Unchanged in substance: every hole on all four panels, the booth's included, is derived from its placed footprint. An underside part's opening comes from its B.Cu position |
| M-3 | front and back faces | four sides | Rack: `J13`, `J15`, `J17`, `J5`, `J3`, `J45`, `J59`, `J46`, `J50`, `J43`. Rack-end: `J36`, `J58`, `J2`, `J19`, the M12, the ground post. Booth: 11 ST + 4 Versatile Link positions only. Pi: the IO Board's ports, the Pi power button, `J4`, one LED window (ruling 163) |
| M-4 | 18.0 mm in each BNC group; nuts flat to flat | `J59` shares the Intan plate; the ST ports need a pitch | 18.0 mm within a group of one ground. **18.9 mm between bodies of different grounds on one G-10 plate** (`J59` to `J46`: 8.2 + 2.5 + 8.2). **ST ports at 16.3 mm** (the HFBR-4411Z nut, 14.66 mm across the corners, + 1.64). Versatile Link housings interlocked at 10.16 mm, in pairs (rulings 164 (c), 169) |
| M-5 | row allotments in a 445 mm rack | no rack; two rack-facing sides | Rack run 285.1 mm (3.0 to 288.1); rack-end 222.4 mm (3.0 to 225.4); booth 226.3 mm (3.17 to 229.47); webs 3.0 mm at every corner (`floorplan.md` §S.2) |
| M-7 | the 5 mm standoff | underside MDR68s hang 9.10 mm below the board, and their openings lower still | **Standoff 16.0 mm**: the opening's bottom, at most 12.8 mm below the board's bottom face if MH's 5.80 is the axis, plus 3.0 mm. BNC axes 24.6 and 40.6 mm above the floor (ruling 173 (a)) |
| M-9 | the panel's inner face at the board edge, both faces | four sides; two edge datums new to the panels | The panel's inner face is at the board edge on all four sides. ST: pin column A + 8.89 (ruling 159 (n)). Versatile Link: the pin row + 9.55 (housing pins 7.70 + 1.85); the clip stands 6.56 mm past it (AN1035 p.10, p.12). Underside parts share the datum with the top ones |
| M-13 | the M12 in the back row at the split | the rack row is window or opening from 3.0 to 288.1 | **The M12 and the ground post are on the rack-end panel above `J2`**, at y 110.0 and 133.0, axes 15.0 mm up. Leads run over `AGND` to `J1`, and the post's wire to `J56` as one straight span at least 10 mm above the board, held only at its lugs; checked for mains hum at bring-up, with the rack panel above plate B as the fallback (ruling 166 (c)) |
| M-16 | eight holes on rev B's board | new outline | `H3` (95, 22), `H4` (210, 108), `H5` (296, 232), `H6` (8, 214), `H7` (120, 120), `H8` (180, 130), `H9` (222, 182), `H10` (150, 205): unplated M3, no net, 3.6 mm keep-out, ruling 81's three conditions, and none over an underside body. All are in `DGND` except `H5`, which holds the booth/rack-end corner where no `DGND` position reaches (ruling 173 (b)). `H1`/`H2` now have ruling 81's keep-out (ruling 168) |
| X-2 | (0, 0, 160, 90) in `DGND` | the IO Board turns: its ports face the Pi side | **(0, 0, 90, 160)**, port edge x = 0, HDMI corner at (0, 160), in `DGND`: 55 mm to the NI island, 142 to the split. `H1` (77, 27.5), `H2` (77, 149), with keep-outs (ruling 168). Holds |
| X-4 | `J45` at the front-left corner | the corner MDR68 is `J36`, underside | `J36` at the rack corner: x 307.5 to 320.0, y 3.57 to 68.43, on B.Cu. No top-side body behind it; its tail field (x 308.5 to 314.9) is top-side keep-out. The rack panel is blank from 288.1 to 320.0 |
| X-5 | `J13` and `J20` at the back corners | the corner BNCs are `J13` (Pi/rack) and `J43`, which stops short of `J36` | `J13`: x 6.0 to 21.4, 16.0 deep. `J43`'s body ends at 285.1 and its tails at 284.23, clear of `J36`'s body (307.5) and tails (308.5) |
| X-8 | side gaps in a 445 mm rack | no rack; every side is a panel | Nothing overhangs any edge except the ports through their panels: the BNC jacks, the MDR68 noses, the ST threads and the Versatile Link clips (6.56 mm, 4.06 beyond the 2.5 mm booth wall). Each corner keeps a 3.0 mm web between a window and the next panel's inner face |
| G-2 | `NT1` at `J1`, back edge | the split's `AGND`/`DGND` length starts at y = 70 | `NT1` on x = 232 at about y 82, with `J1` on the `AGND` side at about x 237, y 81 to 95 (ruling 166 (a)) |
| G-5 | `NT3` at the back-edge star | the star moves with the split | `NT3` (about (228, 87)) and `NT2` (about (228, 84)) on the `DGND` side beside `NT1`; `J56` at about (222, 98); the post's ring-lug wire from the rack-end to `J56` |
| G-10 | corridor y 16 to 70 on x = 172 | the Intan island holds the split's rack end | **`CORRIDOR_Y` = (74.0, 126.0) on x = 232.** The DAC and ADC straddlers are in their own slot, y 130 to 178 (ruling 166). Their package crossings (G-11 below, ruling 179 (b), (c)) are the one stated exception to "one corridor" |
| G-11 | the rev B list | the hub's DACs and ADC, `LINK_VALID`, `J59` | At the straddlers: both DACs' SPI and `LDAC` and the ADC's I²S and mode lines meet the packages on their `DGND`-side pins, with no crossing trace. **Task 9 fix round 1 (ruling 179 (b), (c)):** the DACs' `DVDD` (pin 30: `+5V_FIB`, `+5V` on `U116`), `FAULT` (31) and `RST` (32) stand on the packages' `AGND` side and cross at each package, `FAULT` and `RST` by vias on L6 under the pin 1 edge, and `U82`'s `VCC` (`+5V_FIB`) and `FMT` (`AADC_FMT`) cross at its package: y 128 to 178, outside the corridor, a stated exception to G-10 (`PACKAGE_CROSSINGS`). In the corridor, top to bottom: **`+12V` to `U2`**, **`A_ACC_CAM` with `J59`'s `AGND` shell trace**, `NT1`, `P5_RAW`, `FAN_12V_RAW`, `I2C_SCL`, `I2C_SDA`, `+3V3` to `U55` and `U54`, `ACC_TRIG`, **`LINK_VALID`** (ruling 159 (q), (r)), **`PD1_COMP_PFI`**. (`+5V_FIB` reaches `U82` and the DACs at their packages, above.) Into the Intan island: `A_PD1_NI_BUF`, `A_PD2_NI_BUF` (B-17). The side of each small part that decides a crossing (`F4`, `F6`, `D51`, `D52`, `R308`, `C9`, `R223` on `DGND`; `F1`, `R118`, `TP22`, `C120`, `C210`, `C211` on `AGND`) is ruled, and `PD1_COMP`, `PD2_COMP`, `CAM_FRAME_EYE`, `CAM_FRAME_BEH` no longer cross (ruling 175). Any further crossing needs a ruling **Task 5k (2026-12-25, ruling 200):** in the corridor too: `A_PULSE_NI` (y 74.6, L6) and `A_BREATH_NI` (y 76.9, L6). `C308` is on the `AGND` side. |
| G-17 | `AO_GND_TPC` from `J2` to `J57`'s shells | `J57` is gone | `AO_GND_TPC` runs from `J2` (rack-end, y ≈ 123) to `R274`, `R275`, `R288`, `R293` as a trace over `AGND` (x ≥ 236), with no plane, pour or tie (ruling 167) |
| K-5 | camera sync at the CM5 end of the back row, rig analog at the far end | no rig BNCs; the IO Board is at the Pi side | `J13`, `J15`, `J17` at the Pi end of the rack edge, under the IO Board. The rig-analog clause is void (no rig BNCs) |
| K-6 | `U15` and `U74` beside `J7`, so `BARCODE_RAW` (one driver, twelve inputs) is short | `J7` is on the Pi side inside the IO Board's outline at (95, 100); the barcode's consumers are spread over all four sides: `J59` (rack, x 222), `U60` (NI side line), `U65` (Intan side line) and the booth's fibers | **Holds** (task 9 fix round 1, ruling 179 (f)): `U74` at (106, 145) and `U15` at (118, 131), east of `J7`'s pin 11 and below `H7`; `BARCODE_RAW` about 53 mm half-perimeter, `BARCODE_PI`'s headers below `U15` (K-8). The buffered lines are long by consequence and recorded in ruling 179 (f): `BARCODE_INTAN_BUF` about 219 mm, on L6 through the `DGND` strip (ruling 176), `BARCODE_BUF` about 140, `BARCODE_CAM` about 244, and the camera syncs about 195 to 233 to `J13`, `J15`, `J17` |
| K-17 | mic chain and PD stages farthest from fans, `U2`, `U63` | the PDs arrive on fiber and through the hub's DACs | Floors, centre to centre, each the least distance between two boxes, so any placement inside the boxes passes: `U23`/`U77` (x 270 to 300, y 145 to 175) at least **100 mm** from `U2`/`U63` (x ≤ 238, y ≤ 50) and **150 mm** from `J52`/`J53` (x ≤ 130, y ≤ 60); the DACs, the ADC and the hub chain (y ≥ 130) at least **80 mm** from `U2`/`U63`; `U32`'s PD filter group (x ≥ 288.5) at least **50 mm** (ruling 172 (c)) |
| X-10 | no fan or fan trace beside the mic preamp or the PD front ends | as K-17 | No fan header, fan trace or `FAN_RTN` within K-17's distances of `U23`, `U77` or the hub chain. `FAN_12V_RAW` and `FAN_RTN` stay in `DGND` from the star to `J52`/`J53` |
| K-1, K-2 | the barcode on the opposite side of the board from every analog channel; no barcode-family net in `AGND` | `J59` puts `BARCODE_CAM` and `A_ACC_CAM` on one body, in the `DGND` strip between the islands | K-2 holds: the strip is `DGND`. In the strip the `A_ACC_CAM` pair runs on L1 at x 215.5 to 219.5, and the barcode family on L6 at x 220.5 to 224.0, with L2 and L5 between them and L3, L4 empty there; they cross once, at right angles, where the pair turns to the corridor (ruling 176) |
| K-21 | `R221` to `R223` beside `J2`; the PFI line away from the AI traces | `U14` drives the PD edges from the Pi side; `J2` is on the rack-end, about 230 mm away | **`R223` moves to `U14` pin 17** as a source termination (K-7's reason); `PD1_COMP_PFI` is the crossing net. On `AGND` it runs on L6 only, at constant y to `J2` pin 38, 3 mm from every `J2` AI or AO trace outside the pin field, crossing the lane at right angles. `R221`, `R222` stay beside `J2` (ruling 175 (d)) |
| P-3 | `U2`'s `+12V` across the split in the corridor | `U2` is on the Intan island's `DGND`-facing side, x = 232, y 39.6 to 51.3 | `+12V` crosses at y ≈ 75 and runs on L1 at x ≈ 229.5 up the strip to `U2` pin 3; `C9` at pins 1 and 3 (ruling 175 (b)) |

**Added by the fiber board** (ruling 172 (b)): the analog run, DAC pins to `J36`, is about 165
to 175 mm at `BOARD_W` = 320. Its nets (`*_DAC`, `*_DACO`, `*_RCF`, `A_*`) run in a lane at x ≥ 236, on L1 or L3
over L2's `AGND` (the nets of ruling 196 (a) also on L4), 3W from any other ground's nets, `J19`'s `ACCESIO_AGND` group included. The
corridor's digital crossings meet the lane only at right angles.

## 16. Task 5d: the lever and the button (rev B three-sided Task 5d, 2026-12-19)

Ruling 178 of `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md`. Appended notes;
no rule above changes except where a row below says so.

| Rule | What Task 5d adds | Rule for Task 9 |
|---|---|---|
| G-16 | `J45` (the recording NI's Connector 1) carries two analog inputs: AI16 pin 68 `A_LEVER_NI`, AI17 pin 33 `A_BUTTON_NI`, read NRSE against AI SENSE 2, pin 62, on `AGND` (PXIe-6353 specification p.4, p.7) | **Exception to G-16's "both NI analog connectors":** on `J45` the only pin on `AGND` is pin 62; its eight AI GND pins (24, 27, 29, 32, 56, 59, 64, 67) stay unconnected, no thermal relief, no pour contact; its D GND pins stay on `NI_GND`. `J45` touches the non-isolated nets at pins 62, 68 and 33 alone (`check_breakout_opto_ni_netlist.py`); it is wholly in the NI island, declared there with pin 62 a foreign seed pad (`check_breakout_placement.py`, B-24) **Task 5k (2026-12-25, ruling 200):** two more: AI18 pin 65 `A_PULSE_NI` and AI19 pin 30 `A_BREATH_NI`, NRSE as the first two. `J45` touches the non-isolated nets at pins 62, 68, 33, 65 and 30 alone. |
| J45 analog route | three traces from `U119` to `J45` | **The trio** `A_LEVER_NI`, the `AGND` sense trace to pin 62, `A_BUTTON_NI`, side by side on one layer, the sense trace between the signals. From `U119` in the `AGND` lane, across the split in the corridor at y ≈ 80 by `NT1`, on **L3**; north in the `DGND` strip on L3 at x ≈ 221–223, inside the neck's x 214.25–224.4 at y 27.5–51.3 (R176: L1 the `A_ACC_CAM` pair, L6 the barcode family, L3/L4 empty); below `J59`'s pads (y > 16); into the NI island across x = 213 at y ≈ 18–20; about 15–20 mm to `J45`'s pads (68 at x ≈ 200.0, 33 at ≈ 198.7, 62 at ≈ 192.3). `NI_GND`'s pour clears the trio by B-7's 2.5 mm; no NI-domain trace east of x ≈ 188 near it. The crossing into the island is B-24's. Cable: a shielded, analog-rated SHC68-68 class cable to the recording NI, not an RDIO digital cable (Task 16, assembly; ruling 178 (c)) **Task 5k (2026-12-25, ruling 200):** `A_PULSE_NI` and `A_BREATH_NI` go apart from the trio, recorded in `hub2.py`: L3 at x 233.75 and 234.4, the split on L6, L6 at x 218.05 and 217.0 up the strip, and the crossing of the row below. |
| `U116` DVDD | `U116`'s DVDD (pin 30) on `+5V`, not `+5V_FIB` (fix round 1, ruling 178 (i)) | `C269` is a `+5V`/`DGND` decoupler at pin 30; `+5V` reaches `U116` on the DGND side of the straddler slot, as `+5V_FIB` reaches `U80`/`U81` |
| G-11, G-10 | `U116`'s SPI, `DAC_CS2` and control; the trio of the row above | At the straddler (no trace crosses): `U116`'s SPI, `DAC_CS2`, `DAC_LDAC`, `DAC_RST_N`, `DAC_FAULT`, `DAC_MISO`. In the corridor: the trio, at right angles to the lane **Task 5k (2026-12-25, ruling 200):** in the corridor also `A_PULSE_NI` and `A_BREATH_NI`. |
| K-2 | `BARCODE_MCU_BUF` / `BARCODE_MCU_IN` (`U74` Y5, `R360`, `U108` A3) | A barcode-family net: `DGND` only, on L6 with the family where it shares the strip; `R360` at `U74` (K-7) |
| B-24 (amends B-6; fix round 1, ruling 178 (c)) | the trio crosses the NI barrier | **B-6's one exception on the NI line, as B-17 is on the Intan line:** `A_LEVER_NI`, the `AGND` sense trace to `J45` pin 62 and `A_BUTTON_NI`, these three traces and no other copper, cross x = 213 at y 18 to 20, at right angles, on L3. That stretch holds no straddler and no slot (the island's slots are on x = 145 and y = 90; B-9's keep-outs run from their ends to the front edge and to the corners (145, 90) and (213, 90), 70 mm away). They cross B-7's band (x 211.75 to 214.25), which stays copper-free on all six layers but for them. **Inside the island the planes are cleared, not crossed:** L2's `NI_GND`, and every NI-domain copper on L1 to L6, stand 2.5 mm off each side of the trio from x = 213 to `J45`'s pads, a finger of the band, so no barrier voltage stands across a dielectric (S-3, S-6). The trio has no plane in the finger; the sense trace between the signals is its reference **[engineering judgment]**. `check_breakout_placement.py`: `J45` in `DECLARED_HOME` (NI), `(J45, 62)` in `FOREIGN_SEED_PADS`, `A_LEVER_NI` and `A_BUTTON_NI` in `EXPECTED_CROSSINGS` **Task 5k (2026-12-25, ruling 200):** **two traces more cross x = 213 in the same window:** `A_PULSE_NI` at y 18.3 and `A_BREATH_NI` at y 19.8, both on **L6**, at right angles, one trace each and no via in B-7's band. They need no plane moved. The 2.5 mm to every NI-domain copper on any layer holds for them as for the trio, measured on the filled board: `A_PULSE_NI` 4.07 mm, `A_BREATH_NI` 2.57 mm, both to the NI planes' edge at y 22.5 (the trio's `A_BUTTON_NI`: 2.67 mm). Both are in `EXPECTED_CROSSINGS`. |
| analog run (ruling 172 (b)) | `A_LEVER_DAC(O)`, `A_BUTTON_DAC(O)`, `A_LEVER`, `A_BUTTON`, `A_*_NI_BUF`, `A_*_TPC(_BUF)` | In the lane at x ≥ 236 as the other hub channels; `A_LEVER_TPC` and `A_BUTTON_TPC` to `J2` pins 25 and 66 with the bank's other `_TPC` nets |

## Open questions for the designer

1. **Where the domains go under the corrected faces.** The plan's Step 1 put `NI_GND` and
   `INTAN_GND` each in a rear corner and `AGND` front-centre. SPEC §9.6 moved the recording-NI
   and Intan connectors to the front (GT-2). The front edge now has to carry all four domains:
   `INTAN_GND` (seven BNC bodies), `NI_GND` (`J45`), `AGND` (`J36`) and `DGND` (`J5`, `J4`),
   with the right-hand 130 mm taken by the fan strip (M-6, as amended). The Intan island borders `DGND` at
   its optocouplers and converters and `AGND` at its `INA105`s. Which arrangement keeps each
   barrier as straight as B-2 asks, and where is the Intan boundary's corner?

2. **"The opposite side of the board": region or layer?** The plan's barcode rule (K-1) reads
   either way. K-2 states it as a region rule and K-3 as a layer rule. Which did the rule
   mean? If the layer reading, is the barcode to be on the bottom layer (L6, rev A's L4) against a power plane, with a via at
   every pin, as K-3 notes?

3. **The barcode at the front edge, and on the back face.** K-4 replaces "kept away from the
   front edge" with "kept away from the Intan analog outputs and `J36`". Is that the intended
   reading? On the back face the five camera-sync ports share a row with the analog inputs
   (K-5): is there a minimum separation wanted between the last camera-sync body and the first
   analog body?

4. **Closed 2026-11-20 by ruling R6 (`parametric-audit.md`): the slot is 2.0 mm under the
   eight SOIC-16 optocouplers, leaving 0.50 mm a side (B-11).** `C162` keeps its ruled
   1.5 mm and 0.55 mm (B-14). The question as it stood:
   **The slot under the SOIC-16 optocouplers.** A 2.5 mm slot leaves about 0.25 mm between
   pad copper and the routed edge on each side (B-11). Is that acceptable to the fab? If not,
   which gives: shorter pads, a narrower slot under these eight parts, or a copper-free gap in
   place of a routed slot? The mule validated the slot under DIP-8 parts with 6.02 mm between
   pad rows, which is a different case. The same answer settles `C162`, whose ruled 1.5 mm
   slot leaves 0.55 mm (B-14), and the stepped outline of B-23.

5. **Slots at `U63` and `U62`.** The plan names one DC/DC. B-4 extends the slot to `U63` and
   `U62`: is that wanted? `C162` is settled: the slot narrows to 1.5 mm under it (B-14, ruled
   2026-11-20). That is a fabrication margin and not a creepage one, because the Intan domain
   is not galvanically isolated from the board (§3's lead).

6. **The AGND/INTAN_GND boundary at the `INA105`s.** No slot fits under an SOIC-8 whose AGND
   pins sit between its Intan pins. B-17 puts the whole package on the Intan island with two
   traces crossing a copper-free band. The alternative is an L2 gap that notches round pins 2
   and 3. Which is wanted, and is the 2.5 mm band the right width for a boundary that is not
   galvanic?

7. **What the NI barrier must withstand.** No working voltage, pollution degree or insulation
   class is stated for it, and the `ACSL-6xx0` isolation and creepage ratings are not in
   `datasheet-params.toml`. If any standard's creepage figure is meant to apply there, those
   inputs are needed first. The Intan side needs no such figure: the sources bound it (the
   `INA105`s' resistive path and 20 V common-mode range, "no galvanic break", functional
   insulation at `U63`; §3's lead).

8. **Stack-up, fab and mounting.** Board thickness, copper weight per layer, dielectric,
   finish and the fab house are not in the sources, and neither are its minimum track, space
   and copper-to-routed-edge figures (S-3, S-5, B-11). The board is 430 × 240 mm and takes
   insertion force from 18 BNC bodies and four MDR68s on two opposite edges. How many mounting
   points, where, of what material, and is 1.6 mm stiff enough? Is any impedance control
   wanted (N-9)? **Decided 2026-11-22 (task R0), the user's decision:** eight mounting points,
   `H3` to `H10`, at the positions M-16 lists, each an unplated 3.2 mm (M3) hole with no net in
   a 3.6 mm copper keep-out, the radius **[engineering judgment]**. **Decided 2026-12-05
   [the user]:** the fab house is JLCPCB (PCBWay only if JLCPCB cannot make or assemble the
   board, or offers a clearly better service), and the stack-up is 1.6 mm, 1 oz copper on all
   four layers (the order must select 1 oz inner), ENIG. The build is JLCPCB's
   `JLC041611-7628` (S-3), and its minimum figures are checked against the board in
   `fab/README.md`. **Superseded for rev B, 2026-12-12 [the user]:** six layers, made by PCBWay
   on its published 1 oz / 1 oz build (S-3, ruling 122). **For the order:** the pressed L3 to
   L4 gap with one ply of 7628 between two nearly bare layers; no copper thieving on an inner
   layer without approval, and none in a band or gap; the price of thin outer cores with a
   thick middle prepreg. **Still open:** the corner radius, the standoffs' material, whether
   1.6 mm is stiff enough, and impedance control. **2026-12-13 [the user], ruling 154:** the
   CM5 IO Board's standoffs at `H1` and `H2` are nylon, with nylon washers on both faces,
   because copper runs under `H2`'s seat behind mask only. The board's own holes `H3` to
   `H10` stay open. As it stood before 2026-12-05: "Still
   open: the corner radius, the stack-up (thickness, copper weight, dielectric, finish), the
   fab house and its minimum figures, the standoffs' material, whether 1.6 mm is stiff
   enough, and impedance control."

9. **Series-termination footprints on the MDR68-bound buffer outputs.** The design review
   answers when to decide: during layout, from trace length and observed ringing (K-32). What
   it leaves open is the footprints. The schematic has none, and adding them is a schematic
   change. Add 0 Ω positions before routing, or route without them?

10. **CM5 IO Board mounting.** Standoff height, orientation, fixing points and which of its
    edges faces the back panel are not in the sources. PE allows 45 mm of back-panel width
    for its port cutouts against a 160 mm board edge. Does the back-left corner hold it
    together with the back-face connector row of M-5, or does the plan's fallback to a Pi 5
    apply? This is Step 1b's decision, and X-2, X-3 and M-17 wait on it. **Rev B, 2026-12-13
    (ruling 154):** the two holes on this board, `H1` and `H2`, take nylon M2.5 standoffs
    and nylon washers; metal is not allowed there.

    > **Answered in part, 2026-11-20.** `floorplan.md` §6 gives the orientation and the edge that
    > faces the back panel, and records the user's ruling: the CM5 IO Board rides above the
    > back connector row. The fixing points are still open: `floorplan.md` Open question 2.

11. **BNC retention terminals.** The sources establish that each shell is independently
    isolated, so the two 2.01 mm terminals do not common the shells (X-6). They do not say
    whether the terminals touch either shell. Are they to be soldered to isolated pads only?

12. **BNC pad roles and shell pairing.** GT-4 holds routing until pad 1 is confirmed as a
    centre conductor. Who confirms it, from the 3D model or a sample, and by when? The pairing
    of each shell pad with its port is unconfirmed in the same way; it matters only on the
    five bodies with individually routed shields (`J20`, `J22`, `J24`, `J26`, `J29`).

13. **The BNC nut and the BNC protrusion.** The 18.0 mm pitch rests on an unsourced nut
    dimension (M-4), and the board's set-back rests on an undimensioned protrusion (M-9). Both
    need a sample or the 3D model.

14. **Reward button `J4`.** (2026-12-23, rulings 193 and 194: the button is now CIT `CH1NASS`, a changeover
    type, and the footprint three wire holes marked NO, GND and COM,
    `wl-sync:Button_Changeover_Panel_Wires`.) It had a board footprint (`Button_Switch_THT:SW_PUSH-12mm`), but
    PE lists the button as chassis furniture and the design review calls it panel or chassis
    mount, with its MPN still open. Is it soldered to the board at the front edge, or
    panel-mounted and wired to those pads?
    **Decided [the user, 2026-12-06]: panel-mounted and wired to those pads.** The button is
    E-Switch `PV6F240SS` (16 mm cutout, flat actuator flush with its 18 mm bezel, SPST-NO
    momentary, 2 A 48 VDC, solder lugs), in the front window's 3.0 mm sub-plate. It is
    chassis furniture: not placed on the board, not on PCBWay's turnkey order
    (`fab/README.md` §1d).

15. **Indicator visibility.** The power-good LEDs (`D40` to `D42`) and the barcode heartbeat
    (`D43`) are parts on the board, and SPEC wants the heartbeat visible "from across the
    room". Light pipes, panel windows, or board-edge placement?

16. **Where the AGND/DGND crossings go.** G-10 asks for one corridor near `NT1`, and P-1
    proposes putting `J1` on the boundary to make that possible. If the inlet has to sit
    elsewhere, which of the G-11 crossings may cross away from the tie?

17. **Standoff height and the MDR68 row.** Centre the BNC pairs on the panel with a standoff
    of about 26 mm, or use a short standoff and accept an off-centre row? Shim the MDR68s or
    let them sit low (M-7, M-8)?

    > **Answered in part, 2026-11-20.** The user's ruling on the CM5 IO Board (`floorplan.md` §6.5)
    > takes the main board's standoff as 5 mm, so the BNC row sits off-centre on both panels.
    > Shimming the MDR68s is still open.

18. **Where `J56` and `NT3` sit.** G-5 puts `NT3` at the inlet star and M-15 wants the stud
    reachable by a bond strap. Where is the strap's other end, and does that place the stud
    near the inlet?

19. **`J19`'s shell and the panel.** `R224` leaves the shell-to-`AGND` bond to bring-up
    (G-20). If the DB37's flange or jackposts touch the back panel, the shell is at chassis
    potential whatever `R224` holds. Is the DB37 to be insulated from the panel?

20. **A local input bypass for `U1`.** The generator recommends one at layout time (P-13).
    The schematic has no part for it. Add one, which is a schematic change, or rely on
    placement near the entry capacitors?

21. **The `+3V3` load.** No budget for the `+3V3` rail is in the sources (N-6). The −12 V
    load is: 54 mA typical, 66 mA maximum (N-2).

22. **IPC-2221 revision and class.** §4 quotes the standard's conductor-sizing curve fit and
    its Table 6-1. The standard is not in the repository. Does the lab want these checked
    against a specific revision before they become board rules?

23. **Narrowed 2026-11-21 by ruling R12 (`parametric-audit.md`), from NI's drawing
    192061-XX rev E of the `SHC68-68-EPM`.** Answered: the cable is held by two 2-56
    jackscrews, not by the hooks; its jackscrews, drawn 2.5 mm proud of the backshell,
    stop at least 1.60 mm short of the MH threads whatever the panel's thickness and
    whichever shell goes inside the other, so each MDR68 gets two jacksockets; and the
    plug's backshell is at most 16.1 mm above the board, so the M12 inlet stays at
    50 mm. **Proposed, and gated on (a):** an opening 53.3 × 14.0 mm at each MDR68, to
    admit the cable's mating shell, and a counterbore leaving a 0.8 mm land under each
    jacksocket (`panel-elevations.md` §8). **Still open:**
    (a) **a coupon test-fit before any panel is cut**: one cable on one connector
    through a 3.0 mm aluminium coupon with that opening and those counterbores
    (`hardware/assembly-checklist.md`). The drawings do not say which shell goes inside
    the other (MH's dimples point to its nose going inside the cable's shell), how deep
    the plug seats, or what the cable shell's outline is;
    (b) **Chosen 2026-11-21 by ruling R13 (the user: "TE first, RAF fallback"), subject to the
    coupon:** TE 786585-2, seated by its collar on the MH bracket (head top +3.51; the
    collar length is derived from TE's web listing, not dimensioned on its drawing), with
    RAF 4500A-256-SS-20 on the bracket, fitted before the panel, as the fallback
    (`parametric-audit.md` R13; `panel-elevations.md` §8). The coupon also measures where
    MH's 2-56 thread starts, how deep it runs and whether it is blind or through. As R12
    left it: the jacksocket, a 2-56 stud with a 2-56 female head about 3.76 mm tall, was not a
    chosen part and none was found off the shelf. NI's 68-position jacksocket has an
    M2.5 stud. Leads in NI's guide, neither with a thread and dimensions given: the
    "4 Piece Jacksocket Kit for Connecting Screw Latching Cables", 187949-01, and a
    "100-Position SCSI-II Jacksocket, 2-56 Threads". A 0.3 mm washer behind each land
    is unchosen too;
    (c) the MH part's gender is not on its drawing (distributors list it male, which
    the female cable end needs). The board does not change. The question as it stood:
    **The MDR68 behind a 3 mm panel: latching, mating depth and jackscrew reach.** Added
    2026-11-20 from MH drawing 3700-0121-01 rev 3.0. With the tail rows where the drawing
    puts them, the flange is 0.30 mm inside the board edge, the nose 4.70 mm beyond it, and
    the side hooks reach 3.50 mm ahead of the flange: 3.20 mm beyond the edge. Behind a
    3.0 mm panel whose inner face is at the board edge, 3.0 mm of the nose is inside the
    cutout and 1.7 mm shows; the hooks show 0.2 mm nominally. Three things follow, and the
    drawing gives no panel-thickness limit for any of them:
    - if the mating cable latches on the hooks, a 3 mm panel may stop it latching;
    - the cable plug's shell has to enter the cutout to mate fully, so the cutout has to
      clear the plug's shell, not only this connector's nose;
    - if the cable is held by #2-56 jackscrews, they must reach the bracket's inserts,
      which sit about 3.3 mm behind the panel's outer face.
    How does the chosen cable latch, and does the panel need a pocket or a thinner land
    round each MDR68?

24. **Closed 2026-11-21 by ruling R10 (`parametric-audit.md`): the flat is 5.56 mm from
    the hole's centre**, 031-6575 rev A's own figure. It accepts a bushing made to either
    drawing; with one made to 5.29 mm it leaves up to 0.27 mm of play, which the nut
    takes up. The question as it stood:
    **The BNC panel hole's flat.** Added 2026-11-20. The holes are not round: drawing
    31-6575 rev A recommends two Ø12.83 mm holes, each with one anti-rotation flat 5.56 mm
    from the hole's centre, the upper hole's flat at the top and the lower hole's at the
    bottom. That drawing is a 2013 preliminary release. The sibling 31-6576 rev B (2024)
    dimensions the same cutout as 11.7 mm across, which puts the flat 5.29 mm from centre.
    Which applies to the 031-6575 bought today? Test-fit a part in a sample hole, or ask
    Amphenol, before the panels are machined. Until then `panel-elevations.md` §4 records
    both.

25. **Closed 2026-11-20 by rulings R7 and R8 (`parametric-audit.md`): every dual BNC goes
    through an insulating G-10/FR-4 sub-plate in a window of the panel
    (`panel-elevations.md` §6), so no ground reaches the chassis through a BNC.** G-1, G-3,
    G-5, G-17, G-18, G-21, G-22 and the Intan barrier stand as written, and SPEC:330–342's
    bulkhead choice is made as "not bonded". What is left is mechanical and belongs to the
    panel drawing. The question as it stood, with the reasoning:
    **The dual BNC's bushing is its shell, so a bare panel bonds every BNC ground to the
    chassis.** Added 2026-11-20; rewritten the same day after the L4 re-review.

    *What the drawings show.* 31-6576 rev B, the white-body twin of 31-6575, lists one
    outer metal part, "CONNECTER INTERFACE – ZAMAC, NICKEL PLATING": the threaded bushing
    and the bayonet barrel, drawn as one piece. On a BNC the barrel is the outer conductor.
    The only insulator listed is the polypropylene round the centre contact. So "ISOLATED"
    in the part's title means each port has its own grounding contact, separate from the
    other port's and from the posts. It does not mean isolated from the panel.
    `datasheet-params.toml`'s note that the PBT body makes each shell "inherently isolated
    from the panel" is wrong. High confidence, from drawings, not from a part.

    *What a bare hole would do,* by domain:

    | Bodies | Shell net | Bonded to the chassis | Rules |
    |---|---|---|---|
    | `J20`, `J22`, `J24`, `J26`, `J29` | ten `*_SHLD`, each through 10 Ω to `AGND` | **The design allows for this.** SPEC:330–342 leaves the bulkhead bond undecided and makes the board not care: the 10 Ω and the centre-against-shield receive reject the circulating current. The cost is a path of about 1 Ω from `AGND` through the chassis and `NT3` to `DGND`, beside `NT1`, and the ten shields meeting at the panel. | G-1, G-18 |
    | `J5`, `J6`, `J13`, `J15`, `J17` | `DGND` | More `DGND`-to-chassis bonds, at both panels, so chassis current flows in `DGND`. | G-3, G-5, G-22 |
    | `J37`, `J39`, `J41`, `J43`, `J46`, `J48`, `J50` | `INTAN_GND`, 14 shells, direct | **Defeats the Intan barrier.** `INTAN_GND` is earthed through the chassis and tied to `DGND` at `NT3`, round `U63`, `U64`, `U65` and the slot, off the board where no check sees it. | G-21, B-3 to B-14, G-3 |
    | `J57` | `AO_GND_TPC` | The task PC's AO ground meets the box chassis: a loop through the PC's earth. | G-17 |

    *The ruling (R47; the user, 2026-11-20): "Insulate every BNC".* Every BNC position, the
    18 dual bodies including `J57`, is insulated from the panel, so no ground reaches the
    chassis through a BNC. With that, G-1, G-3, G-5, G-17, G-18, G-21, G-22 and the Intan
    barrier stand as written, and SPEC's bulkhead choice is made as "not bonded".

    *Why a washer was not used.* The two ports of a body are 16.0 mm apart and the
    bushing is 12.7 mm, so a shoulder washer's flange could be 16.0 mm at most and its
    shoulder about 14.5 mm. The smallest catalogue 1/2 in nylon shoulder washer found,
    Essentra 12SWS2578, has a 15.88 mm shoulder and a 19.05 mm flange as DigiKey lists it;
    the BNC insulating washers Amphenol, L-com and Rosenberger sell are for 3/8-32
    bushings. The user was offered an insulating sub-plate, an insulating panel region or
    a custom-turned washer, and chose the sub-plate (R8).

    *A bring-up provision (R9).* Each plate has one unfitted strap point. Only the
    rig-signal plate (`J20` to `J29`) may ever be strapped, to try the shields bonded if
    interference demands it; `panel-elevations.md` §6 has the reasons and what it trades.

26. **Closed 2026-11-21 by ruling R11 (`parametric-audit.md`), subject to a continuity
    check on the first built box: the labels follow the drawing.** Port A (pads 1 and 2)
    is the upper port and port B (pads 3 and 4) the lower. Detail A was rendered and
    read for the ruling, and 31-6575's own rear and side views draw the same. The
    footprint's note is corrected, no pad or net moved, and `panel-elevations.md` §4
    lists every port by hole. `bnc_dual.py` names ports A and B without saying which is
    upper, so it did not change. The question as it stood:
    **Which port of a dual BNC is the upper one.** Added 2026-11-20. The footprint and
    `hardware/gen/bnc_dual.py` take pad 1 as port A, the LOWER port, and pad 3 as port B,
    the upper. The sibling drawing 31-6576 rev B, Detail A, labels the middle hole of the
    three-hole row, which is pad 1, "HIGH PORT SIGNAL", and the single hole nearer the
    face, pad 3, "LOW PORT SIGNAL", as the L4 re-review read it. If that holds for
    031-6575, every body's two signals are in the opposite holes from the ones the panel
    labels assume: on `J17` the eye-camera frame-time input is the upper or the lower
    port, and so on for all 18. Nothing electrical changes, and the footprint is left as it
    is. Before the sub-plates are labelled (M-20; `panel-elevations.md` §4 and §6),
    confirm on 31-6575's own drawing or a part which hole is which port, and either
    correct the footprint's note and `bnc_dual.py`'s port names or swap the labels.
