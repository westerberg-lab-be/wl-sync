# Panel elevations — redrawn for finding F6

Redrawn 2026-08-16, replacing the figures in `audit-handoff.md` §4. Every dimension is from
`../datasheet-params.toml` (read from manufacturer drawings) or from the spec section named
beside it. Nothing here is re-sourced or estimated except where it says so.

**Why they needed redrawing.** F6 replaces 31 panel-mounted vertical BNCs with 17 PCB-mounted
right-angle **dual** bodies. That changes the panel arithmetic in two directions at once: it
halves the column count, and it moves the connectors from the panel onto the board, so their
height above the panel's centreline is now set by the board's standoff rather than by where a
machinist drills.

---

## 1. Face allocation

Follows spec §9.6, which assigns faces deliberately: *"The Intan controller and the recording
NI live on the front of the rack, so the sync box's connections to them belong on the same
face; the task PC and the Faraday-cage booth are both reached from the rack's back."*

| Face | BNC ports | BNC bodies | Other |
|---|---|---|---|
| **Front** (rack-facing) | 14 Intan + 1 reward remote = **15** | **8** (1 spare port) | 2× MDR68 recording NI · recessed reward button · 2× 60 mm intake |
| **Back** | 15 rig + 1 reward driver out + 2 camera frame-time in + 2 line-out = **20** | **10** (0 spare ports) | 2× MDR68 task PC · DB37 eye tracker · M12 supply inlet · CM5 cutouts |
| | **35** | **18** | |

> **2026-10-18: J57, the task-PC line-out, joins the back face** (`line-out-and-pfi-copy.md`).
> It is one more dual body, both ports used, and its shells are on AO GND only. It takes
> the back face's last slack, 25.2 mm down to 7.2 mm, so **the back face has no room for
> any further connector.**

Bodies per sheet, and which face each lands on:

| Sheet | Refs | Ports | Bodies | Face |
|---|---|---|---|---|
| `mux-intan` | J37, J39, J41, J43 | 8 | 4 | front |
| `opto-intan` | J46, J48, J50 | 6 | 3 | front |
| `taskpc-digital` | J5 | 1 (+1 spare) | 1 | front — reward remote |
| `taskpc-digital` | J6 | 1 (+1 spare) | 1 | back — reward driver out |
| `taskpc-digital` | J57 | 2 | 1 | back — task-PC line-out, L and R (2026-10-18) |
| `analog-frontend` | J20, J22, J24, J26, J29 | 10 | 5 | back |
| `pi-interface` | J13, J15, J17 | 5 (+1 spare) | 3 | back |

**The reward group is the only sheet whose two ports do not share a body**, because spec §9.6
splits it across both faces on purpose and a dual body is one piece of plastic through one
panel. See `hardware/gen/bnc_dual.py`.

---

## 2. Horizontal budget

Usable width between rack ears ≈ **450 mm**. The board itself is 430 mm wide, and only the
PCB-mounted items (BNC bodies, MDR68, DB37) are constrained by it; the fans, button, M12 and
CM5 cutouts are chassis furniture and constrain the panel only.

**Dual BNC column pitch: 18.0 mm.** The body is 14.40 mm wide (`body_width_mm`) and the
footprint's courtyard 15.40 mm, but the binding dimension is the 1/2-28 UNEF nut, roughly
16.5 mm across corners. 18.0 mm clears the nut by ~1.5 mm and the courtyard by 2.6 mm. A row
of *N* bodies is therefore `(N−1) × 18.0 + 14.40` mm.

### Front

| Item | Qty | Each | Width | Source |
|---|---|---|---|---|
| MDR68, recording NI | 2 | 66.0 | 132.0 | `mdr68.overall_width_mm` 63.86 + 2.1 clearance |
| Dual BNC row | 8 | — | **140.4** | 7 × 18.0 + 14.40 |
| Recessed reward button | 1 | 20.0 | 20.0 | 12 mm pushbutton + bezel (J4, spec §9.8) |
| 60 mm intake fan | 2 | 65.0 | 130.0 | spec §9.7 — "60 mm needs ~65 mm" |
| | | | **422.4** | |
| **Clearance remaining** | | | **27.6** | across 5 inter-group gaps and 2 edge margins |

### Back

| Item | Qty | Each | Width | Source |
|---|---|---|---|---|
| MDR68, task PC NI | 2 | 66.0 | 132.0 | as above |
| Dual BNC row | 10 | — | **176.4** | 9 × 18.0 + 14.40 (J57 added 2026-10-18) |
| DB37, ACCES I/O eye tracker | 1 | 69.4 | 69.4 | D-sub 37 flange, mechanical standard (J19) |
| M12 supply inlet | 1 | 20.0 | 20.0 | `m12_inlet.panel_front_flange_dia_mm` 16.5 + clearance |
| CM5 port cutouts | 1 | 45.0 | 45.0 | USB-C + Ethernet + USB-A (spec §9.1) |
| | | | **442.8** | |
| **Clearance remaining** | | | **7.2** | across 4 inter-group gaps and 2 edge margins — was 25.2 before J57 |

**Both faces fit, and both are tight** — about 25–28 mm of slack across a 450 mm face. That is
worth knowing before anyone adds a connector: there is roughly one more BNC body of room on
each face and no more.

**The dual connector is what makes a single row work at all.** 31 ports as single connectors
at 18 mm pitch would need 31 × 18 = 558 mm — over the rack width before counting a single
MDR68. This is the same conclusion `audit-handoff.md` §4 reached, by a different route: it
assumed the ports could be stacked into two panel rows, which was true of a panel-mounted part
and is not true of a PCB-mounted one (see §3).

---

## 3. Vertical placement, and the one thing F6 genuinely changed

A 2U face is 88.9 mm with ~82 mm usable (spec §9.7).

The dual body's two ports are **16.00 mm apart, stacked vertically** (`port_pitch_mm`), in a
body 29.25 mm tall (`body_height_mm`). The pair spans 16.00 + 12.83 = **28.83 mm** including
the panel holes — comfortably inside 82 mm.

**But the row height is now set by the board, not by the panel.** The connector sits on the
PCB, so its port axes are fixed relative to the board's top surface:

| | Height above board top surface |
|---|---|
| Lower port axis | **7 mm** |
| Upper port axis | **23 mm** |

(**Corrected 2026-11-20, ruling R46**, from drawing 31-6575 rev A: "7 REF" from the seating
plane to the lower port's axis, and the 16 mm pitch. These read 6.63 and 22.63 mm, from
assuming the ports were centred in a 29.25 mm body; the drawing dimensions the lower one.
The figures below that were built on 6.63 mm move by 0.37 mm.)

Three consequences, none of which existed when the BNCs were panel-mounted:

1. **The standoff height chooses where the BNC row lands on the panel.** Centring the port
   pair on the panel's vertical centreline puts the board's top surface 14.63 mm below it,
   which is a ~26 mm standoff — tall for 2U. Any standoff from about 5 mm up keeps both ports
   inside the usable band, so this is a real choice to make at layout, not a constraint that
   makes itself.
2. **The MDR68 and BNC rows cannot both be centred.** The MDR68's body is 9.10 mm tall
   (`body_height_mm`) with its tail rows 5.10–10.82 mm inside the **PCB edge** (corrected
   2026-11-20: this said "behind the mating face"; the drawing's datum is the board edge,
   and the mating nose stands 4.70 mm beyond it), so its face
   centre sits far lower above the board than the BNC pair's does. Expect the MDR68s to sit
   lower relative to the BNC field, or to be shimmed.
3. **Board set-back from the panel** is set by the BNC body depth, 36.20 mm
   (`body_depth_mm`), less however much of it protrudes through the panel. That protrusion is
   not dimensioned on the drawing; measure it on a sample, or take it from the 3D model,
   before fixing the board outline.

   > **Superseded 2026-11-20 (ruling R46: manufacturer drawings in place of samples).**
   > Drawing 31-6575 rev A does dimension it. The body proper is 15.5 mm deep and the jacks
   > stand 20,7 REF beyond its front face, 8,6 REF of that thread. The part is a rear-mount
   > bulkhead part: the panel goes over the bushings and seats on the body's front face.
   > That face is put on the board edge, so **the panel's inner face is at the board edge
   > and there is no set-back**. Behind a 3.0 mm panel 5.6 mm of thread shows, and the
   > 2.8 mm nut (31-5652) leaves 2.8 mm. The thickest panel the thread takes is about
   > 5.8 mm, which is inferred (8.6 less the nut), not stated. The board-edge datum is
   > inferred too: the drawing shows no board edge, only a front face that runs down to the
   > seating plane.

**Panel thickness: 3.0 mm aluminium**, decided in `d3-panel-thickness.md`. Under the M12's
3.5 mm maximum, which is the only stated limit on the board, and the BNCs are PCB-anchored so
their thread engagement is not load-bearing. **2026-11-21 (R12):** it stays 3.0 mm, with
one local exception proposed: a counterbore leaving a 0.8 mm land at each MDR68
jacksocket (§8), to be confirmed by a coupon test-fit.

---

## 4. Panel machining summary

| Feature | Size | Count | Source |
|---|---|---|---|
| BNC port hole — **not round**, see below | Ø **12.83** mm with one flat **5.56 mm** from centre (R10) | 36 (35 used, 1 spare) — 34 until J57, 2026-10-18 | `bnc_dual_isolated.panel_hole_dia_mm`, `.panel_hole_flat_ruled_mm` |
| BNC vertical pitch within a body | **16.00** mm | — | `.panel_hole_pitch_mm` |
| BNC column pitch | **18.0** mm | — | this document §2 |
| M12 inlet hole | Ø **13.5** mm + Ø1.2 mm anti-rotation pin at 45° | 1 | `m12_inlet.panel_hole_dia_mm` |
| MDR68 opening | **53.3 × 14.0** mm, to admit the cable's mating shell (R12, §8); gated on the coupon test-fit | 4 | `mdr68.hook_span_mm`; `ni_shc68_68_epm.backshell_height_mm` |
| MDR68 panel fixing | **#2-56**, 2 places, 57.93 mm apart: a jacksocket through a counterbore, Ø 7.0 mm at most, that leaves a 0.8 mm land (R12, §8); gated on the same test-fit | 4 connectors, 8 counterbores | `mdr68.panel_thread`; `ni_shc68_68_epm` |
| 60 mm fan cutout | ~**65** mm square incl. fixings | 2 front, 2 side | spec §9.7 |
| Reward button | Ø ~12 mm, recessed bezel | 1 | spec §3.1 / §9.8 |
| Panel material | **3.0 mm** aluminium | both faces | `d3-panel-thickness.md` |

**The BNC holes are single-D (added 2026-11-20, R46).** Drawing 31-6575 rev A,
"RECOMMENDED MOUNTING HOLE": 2 × Ø12.83 mm at 16 mm, each with one anti-rotation flat
5.56 mm from the hole's centre, the upper hole's flat at the top and the lower hole's at
the bottom. The 2024 sibling drawing 31-6576 rev B gives 11.7 mm across the same cutout,
which is a flat at 5.29 mm. **Ruled 2026-11-21 (R10, `parametric-audit.md`): machine the
flat at 5.56 mm.** It accepts a bushing made to either drawing, where a 5.29 mm flat
would refuse one made to 5.56; with a 5.29 mm bushing it leaves up to 0.27 mm of play,
which the nut's clamp takes up **[engineering judgment]**. `constraints.md` Open question
24 is closed. **The nuts** (31-5652) are 14.2 mm across
flats, about 16.4 mm across corners, and the two ports of a body are 16.0 mm apart, so the
two nuts must be turned flat to flat. **The bushing is the shell, and every BNC is insulated from the panel (rulings R7 and R8,
`parametric-audit.md`). The D-holes are NOT machined in the aluminium: they are in an
insulating sub-plate, and the aluminium gets a window. See §6.**

**Machine all 36 BNC holes** (34 until `J57` was added on 2026-10-18; corrected here
2026-11-21). They are real ports on real connectors that will be fitted;
leaving one undrilled would mean a body pressed against blank panel.

**Updated 2026-08-16 — only ONE is a spare now, and it is on the FRONT.** The two BACK-face
spares were taken by the camera frame-time inputs (`frame-time-inputs.md`): J17B is the
eye/ohDPI strobe and J6B the behaviour strobe. Labelling those two "spare" would put a wrong
label on a live input, so:

| Port | Face | Hole | Label |
|---|---|---|---|
| J5B | front | lower | **REMOTE COM** (the reward remote's common; "spare" until 2026-12-23, rulings 193 and 194) |
| J17B | back | lower | **CAM FRAME EYE** (or equivalent — one exposure strobe per camera group) |
| J6B | back | lower | **CAM FRAME BEH** |

**Which hole is which port (ruling R11, 2026-11-21, `parametric-audit.md`).** Port A of
every body (unit 1, pads 1 and 2) is the **upper** hole, 23 mm above the board. Port B
(unit 2, pads 3 and 4) is the **lower** hole, 7 mm above it. That is Amphenol's drawing
31-6576 rev B, Detail A ("HIGH PORT SIGNAL CONTACT HOLE" is pad 1's), and 31-6575 rev A's
rear and side views draw the same. The footprint's note had it the other way round until
this date; only the note was wrong. So the three ports above are the lower holes of their
bodies. Every port, from `netlist-contract.json` (pad 1's net above pad 3's):

| Body | Face | Upper hole (port A, pad 1) | Lower hole (port B, pad 3) | Shells |
|---|---|---|---|---|
| `J5` | front | `RWD_BTN`, the reward remote | spare (no net) | `DGND` |
| `J46` | front | `EVT_STROBE_INTAN_BNC` | `BARCODE_INTAN_BNC` | `INTAN_GND` |
| `J48` | front | `RWD_CMD_INTAN_BNC` | `RWD_DLVR_INTAN_BNC` | `INTAN_GND` |
| `J50` | front | `STIM_TRIG_INTAN_BNC` | `RHS_STIM_BNC` | `INTAN_GND` |
| `J37` | front | `INTAN_AO1` | `INTAN_AO2` | `INTAN_GND` |
| `J39` | front | `INTAN_AO3` | `INTAN_AO4` | `INTAN_GND` |
| `J41` | front | `INTAN_AO5` | `INTAN_AO6` | `INTAN_GND` |
| `J43` | front | `INTAN_AO7` | `INTAN_AO8` | `INTAN_GND` |
| `J13` | back | `CAM_SYNC_EYE` | `CAM_SYNC_BEH1` | `DGND` |
| `J15` | back | `CAM_SYNC_BEH2` | `CAM_SYNC_BEH3` | `DGND` |
| `J17` | back | `CAM_SYNC_BEH4` | `CAM_FRAME_EYE_BNC` | `DGND` |
| `J6` | back | `RWD_DLVR_BNC`, the reward driver out | `CAM_FRAME_BEH_BNC` | `DGND` |
| `J57` | back | `AO_L_BNC` | `AO_R_BNC` | `AO_GND_TPC` |
| `J29` | back | `A_MISC2_RAW` | `A_MISC3_RAW` | each its own `*_SHLD` |
| `J26` | back | `A_JOY_Y_RAW` | `A_MISC1_RAW` | each its own `*_SHLD` |
| `J24` | back | `A_ACC_RAW` | `A_JOY_X_RAW` | each its own `*_SHLD` |
| `J22` | back | `A_MIC_RAW` | `A_AMB_RAW` | each its own `*_SHLD` |
| `J20` | back | `A_PD1_RAW` | `A_PD2_RAW` | each its own `*_SHLD` |

Not checked on a part. Before the plates are labelled, check continuity from each port's
centre to its pad on the first built box (`../assembly-checklist.md`).

Colour-code the reward group while doing it, which spec §9.6 already asks for and which
matters more now that the reward remote sits among fourteen identical Intan BNCs.

---

## 5. What is still open

- ~~**Board set-back** (§3 item 3)~~ — closed 2026-11-20 by the note under §3 item 3:
  there is no set-back, the BNC body's front face is on the board edge. (Struck
  2026-11-21; this line had been left standing.)
- **Standoff height** (§3 item 1) — a layout decision, now coupled to panel appearance.
- **MDR68 tail-row-to-pin map** — the one genuine unknown, tracked in `d3-panel-thickness.md`
  and asserted by `check_footprint_geometry.py`. Nothing on this page depends on it.
- **The BNC sub-plates** (§6) are a proposal to be drawn. The hole's flat is 5.56 mm
  (R10) and port A is the upper port (R11), both ruled 2026-11-21; the second waits on a
  continuity check on the first built box.
- **The MDR68s' openings and jacksockets** (§8, R12): the jacksocket is not chosen, the
  cable's shell outline and seated depth are not in the sources, and a coupon test-fit
  gates the panel.

## 6. The BNC sub-plates (ruling R8, 2026-11-20)

The user ruled "Insulating sub-plate" on 2026-11-20, after no stock shoulder washer was
found to fit the 16.0 mm port pitch (`constraints.md` Open question 25). Every dual BNC
passes through an insulating plate, not through the aluminium. **Everything in this
section but the Amphenol dimensions is [engineering judgment]**: it is a proposal for the
panel drawing (Task 15) to draw, with its arithmetic shown, and nothing here was built.

**Windows.** One window in the aluminium per group of BNC bodies, and one plate per
window: one on the front and three on the back, four plates. A single window is not
possible on the back, where two MDR68s and the DB37 sit between the groups and fix to the
metal.

| Face | Bodies | Window in X (board frame) | Width |
|---|---|---|---|
| front | `J5`, the button `J4`, `J46`, `J48`, `J50`, `J37`, `J39`, `J41`, `J43` | 70.3 to 239.7 | 169.4 |
| back | `J13`, `J15`, `J17`, `J6` | −1.2 to 74.2 | 75.4 |
| back | `J57` | 171.3 to 192.7 | 21.4 |
| back | `J29`, `J26`, `J24`, `J22`, `J20` | 335.3 to 428.7 | 93.4 |

**The front is one window because of the reward button.** With `J5` in a window of its
own (70.3 to 91.7) and the Intan row in another (from 110.3), the aluminium between them
was 18.6 mm wide, and §2 allows the button and its bezel 20.0 mm. The 10.7 mm margins
cannot be narrowed without going under B-7's 2.5 mm. So the two windows are one, and the
button's hole is in the plate, at the 3.0 mm thickness, where the panel would have had
it. The button is a `DGND` part behind an insulator, which costs nothing.

Each window runs from 10.7 mm outside the first body's centre to 10.7 mm outside the
last's, and in height from 3.7 mm below the board's top surface to 33.7 mm above it (the
port axes at 7 and 23 mm, ±10.7). The back-left window starts 1.2 mm outside the board's
left edge; the panel overhangs the board there (`floorplan.md` §1).

**Why 10.7 mm.** The nut is 14.2 mm across flats, so 8.2 mm from the port's axis to a
corner. The board keeps 2.5 mm free of copper between ground domains (`constraints.md`
B-7), which is the widest spacing it holds anywhere, and the same 2.5 mm is held here
between any BNC metal and any chassis metal. 8.2 + 2.5 = 10.7. That leaves:

| From | To the window's metal edge |
|---|---|
| a nut's corner, on the outer face | 2.5 mm, over the plate's surface |
| a bushing in its Ø12.83 hole, through the plate | 10.7 − 6.4 = 4.3 mm |

The sources state no working voltage for any of these domains against the chassis
(`constraints.md` §3), so no standard's creepage figure applies; the board's own rules are
0.6 mm for a mis-plugged input (N-13) and the 2.5 mm above. The laminate itself is not the
limit: the distances over its surface are. Its dielectric strength is quoted at 350 V/mil
and up (`datasheet-params.toml` `[bnc_sub_plate]`), a short-time figure for thin sheet
that does not scale to a withstand voltage for this plate, and none is claimed here.

**The plate, and why it is stepped.** G-10/FR-4 glass-epoxy laminate. The BNC's body
face is on the board edge, and so is the aluminium's inner face (§3). For that to stay
true the plate's inner face has to lie in the same plane, so the plate cannot simply be
bolted to the back of the panel (it would stand where the board is) or to the front (its
inner face would be 3.0 mm ahead of the body). It is stepped:

- **3.0 mm thick inside the window**, the panel's own thickness, with its inner face
  flush with the aluminium's. The BNC bodies seat on it exactly as they would on the panel.
- **A 1.6 mm lip** beyond the window, lying on the aluminium's outer face.
- So **4.6 mm at each BNC.**

Thread: 8.6 mm stands beyond the body's face (31-6575 rev A).

| | mm |
|---|---|
| plate at the BNC | 4.6 |
| nut, Amphenol 31-5652 | 2.8 |
| **used** | **7.4** |
| **left of 8.6** | **1.2** |

**The jacks show 1.6 mm less than they would through bare panel.** Each stands 20.7 mm
beyond the board edge wherever the plate is. Beyond a 3.0 mm panel that is 17.7 mm;
beyond the plate's 4.6 mm it is 16.1 mm, with 4.0 mm of thread showing for the nut and
its 1.2 mm to spare. A mating plug's body has to clear the plate's face 1.6 mm sooner.

No washer is fitted: there is 1.2 mm for one, and none is needed on an insulator. A lip
thicker than 2.8 mm would leave the nut no thread. The part can be machined from one
sheet of 1/4 in stock, or made as a 3.0 mm piece bonded to a 1.6 mm one; 4.6 mm is not a
stock thickness.

**The holes.** In the plate, per body: 2 × Ø12.83 mm at 16.0 mm, each with its flat
**5.56 mm from the hole's centre** (ruling R10, 2026-11-21: 31-6575 rev A's own figure,
which also accepts the 2024 sibling's 5.29 mm bushing), the upper hole's flat at the top
and the lower hole's at the bottom. The flat now does its job
against an insulator, and it is the only thing that stops a bushing turning in a
glass-epoxy hole, so it should not be left round.

**Fixing.** Screws through the lip into the aluminium, along the **top** edge of each
plate and at whichever **ends** have room. Three things limit where:

- every screw is chassis metal, so each is at least 2.5 mm from any nut's corner. A screw
  in the lip is outside the window, so it is farther than the window's edge already;
- the windows' bottom edges are about 2.9 mm above the chassis floor with the board on its
  5 mm standoff (5 + 1.6 − 3.7), so there is no room for a lip and screws below. The
  bottom edge is held by the step alone;
- three ends have a neighbour's fixing close by: `J3`'s jack socket is about 3.8 mm from
  the back-left window, `J2`'s 4.3 mm from `J57`'s, and `J19`'s jackpost 5.5 mm from the
  back-right one. The lip is narrow there and carries no screw.

Screw size, count and the lip's width are for the panel drawing.

**Hardware on the plate: nuts only, as built.** One Amphenol 31-5652 hex nut per port,
2.8 mm thick, 14.2 mm across flats, turned flat to flat on each body (§4). 36 per box. No
metal washer, no solder lug, no bracket: anything metal that spans from a bushing toward
the plate's edge shortens the 2.5 mm.

**A strap point on each plate, unfitted (ruling R9).** One of each plate's fixing screws,
on its top edge, is the strap point: it is chassis metal already, and it is drawn with
room under its head for a solder tag. Nothing is fitted there as built. To bond one port
to the chassis at bring-up, a 1/2 in ring lug goes under that port's nut and a short wire
from it to the tag. The lug has to be 1.2 mm thick or less, which is the thread to spare.
Neither the lug nor the tag is a chosen part.

- **Only the rig-signal plate is ever strapped**: the back-right one, `J29`, `J26`, `J24`,
  `J22`, `J20`, whose ten shields each reach `AGND` through 10 Ω. If those inputs pick up
  interference, strap a shield, measure, and keep whichever is quieter. That is the
  bulkhead choice SPEC:330–342 left open, made testable, in the way R2 and R4 leave
  `R224` and `C162` to bring-up.
- **The other three plates have the point for uniformity and must not be strapped.** A
  strap on the front plate bonds `INTAN_GND` to the chassis and bridges the Intan barrier;
  on the camera plate or `J5` it adds a second `DGND`-to-chassis bond (G-3, G-5); on
  `J57` it bonds the task PC's AO ground (G-17).
- **What a strap trades.** It gains shielding at radio frequencies, in both directions:
  the shield meets the chassis where the cable enters. It gives up the single low-frequency
  return: the strapped shield joins `AGND` to the chassis through 10 Ω, and the chassis
  reaches `DGND` at `NT3`, a second path beside `NT1` (G-1). Mains-frequency loop current
  then flows in the shield. The default is not bonded because low-frequency loops are the
  failure this board is built against (SPEC:284–287).

**What it changes elsewhere.**
- The **M12 inlet moves** (the user, 2026-11-20: "Elsewhere on the back"). See §7.
- The **IO Board's port cutouts** are above the back-left plate, whose top is 33.7 mm
  above the board plus its lip.
- The panel's **stiffness**: four windows, the front one 169.4 mm long, in 3.0 mm
  aluminium. Not assessed.
- **Port labels** go on the plate. Port A is the upper hole and port B the lower
  (ruling R11; the table in §4), to be confirmed by continuity on the first built box
  before the plates are labelled.

## 7. The M12 inlet's position (2026-11-20)

**The inlet's hole is centred at X = 210 mm in the board's frame, 50 mm above the board's
top surface, in the aluminium of the back panel.** That is above the left-hand end of
`J2`, and 56.6 mm above the chassis floor with the board on its 5 mm standoff.
**[engineering judgment]**; no source gives the inlet a position, and the user's ruling
was "Elsewhere on the back".

It was to sit in the connector row at about X = 162 to 174 (`placement.md` §2, until
this date). `J57`'s sub-plate now takes X = 171.3 to 192.7 up to 33.7 mm above the board,
and the IO Board with its bracket reaches X = 160 above the row, so nothing 20 mm wide is
left there.

Why this place:

| It must clear | Where that is | Clearance at X 210, 50 mm up |
|---|---|---|
| its own allocation | 20 mm: the 16.5 mm flange and clearance (§2) | X 200 to 220, 40 to 60 mm above the board |
| `J57`'s plate | X ≤ 192.7 and its lip; top at 33.7 mm and its lip | 7 mm to the side of the allocation, and above the plate's height |
| `J2` | X 194.07 to 257.93, body 9.10 mm tall | 31 mm above the body. **Settled 2026-11-21 (R12, §8):** `J2`'s plug is NI's SHC68-68-EPM, whose backshell is 14.0 mm tall, 7.0 mm each side of an axis that lies inside the 9.10 mm body, so its top is at most 16.1 mm above the board and its sides are at X 193.55 to 258.45. The inlet's allocation starts at 40 mm. The inlet stays where it is. This row said the plug's height was not in the sources. |
| the IO Board and its bracket | X ≤ 160 | 40 mm |
| `J19` and the rig-signal plate | X ≥ 262.87 | 43 mm |
| the fans | front panel, X ≥ 310; left side panel | a different panel |
| the airflow | front-right to the left side (`floorplan.md` §5.1) | the inlet is a hole filled by a connector in the back panel, not in the path |
| the panel's usable band | about 82 mm (§3) | the flange's top is 64.9 mm above the floor |

**The leads to `J1`.** `J1` is at (173.5, 80 to 90) on the board, on the `AGND` side of
the split, and both of its ground pins are `AGND` (G-15). From X = 210 the leads run about
93 mm across the board and drop 50 mm, entirely over the `AGND` region: they do not cross
the split, the `DGND` region or the barcode strip, and they reach `J1` from its own side.
`floorplan.md` §3.3 allowed about 90 mm of lead from the old place (P-1). They pass over
`U35` and near the comparators `U54`, `U55` and `U76`; dress them clear of those.

**What it frees.** The 20.0 mm the inlet took in the back row's width (§2's table) is no
longer in the row: the row's slack is 27.2 mm, not 7.2 mm. The table is left as drawn.

## 8. The MDR68s and NI's cable (rulings R12 and R13, 2026-11-21)

The cable for `J2`, `J3`, `J36` and `J45` is NI's `SHC68-68-EPM` (SPEC §9.3). Its drawing
is NI customer drawing 192061-XX rev E; the figures are in `datasheet-params.toml`
`[ni_shc68_68_epm]` with the document's sha256, and the reasoning is in
`parametric-audit.md` R12. **Nothing here was tried on a cable, and no panel is cut until
the coupon test-fit below is done.**

**What the drawing says of the end that meets this box.** Two jackscrews, 2-56 UNC-2A,
57.9 mm apart; no latch. The mating shell stands 4.1 mm beyond the backshell's front
face and the jackscrew tips 2.5 mm. The backshell is 64.9 mm across the jackscrews and
14.0 mm tall, and the plug is 67.3 mm long behind its face. **The mating shell's own
width and height are not dimensioned**, and neither is the depth to which the plug
seats.

**Against the 3.0 mm panel.** With x measured outward from the board edge, the MH flange
and the mouth of its #2-56 threads are at −0.30, the panel's faces at 0 and +3.00, the
hooks' tips at +3.20 and the nose tip at +4.70. The drawings do not say which shell goes
inside the other. MH's nose has grounding dimples on its outer face, which points to the
nose going inside the cable's shell **[engineering judgment]**:

| | Nose inside the cable's shell (likelier) | Cable's shell inside the nose |
|---|---|---|
| Backshell face, at the least | +3.80 | +4.70 |
| The cable's shell | passes through the panel's thickness, to −0.30 at the least | stays inside the nose |
| Jackscrew tips, at the least | +1.30 | +2.20 |
| Short of the MH threads by, at the least | 1.60 mm | 2.50 mm |

- **The jackscrews do not reach the MH threads either way**, whatever the panel's
  thickness. NI's cables are made to screw into jacksockets, whose heads are 3.76 mm
  tall (.148 in, NI's connector guide). **Each MDR68 gets two jacksockets.**
- **The opening has to admit the cable's shell**, not only the connector's nose. Cut to
  the nose alone, it would stop the shell on the panel's outer face, with 1.7 mm of the
  nose engaged and the jackscrews out of reach of anything.

**The opening and the fixings, per MDR68.**

| | | From |
|---|---|---|
| Through opening | **53.3 × 14.0 mm**, centred on the line through the two #2-56 axes | Width: the hooks' 51.32 mm (MH) plus 1.0 mm a side; a plug's shell passes between the hooks. Height: the backshell's own 14.0 mm (NI), which the shell cannot exceed. Margins **[engineering judgment]**: the shell's outline is not in the sources. |
| Height of that line above the board | **not in the sources**: MH's drawing does not dimension it | take it from the part |
| Jacksockets | 2, one on each #2-56 axis, 57.93 mm apart: 2-56 male stud into the MH bracket, 2-56 female head about 3.76 mm tall | **not a chosen part; none found off the shelf.** NI's own has an M2.5 stud. |
| Proposed seat | a counterbore in the panel's outer face at each axis, leaving a **0.8 mm land** | **[engineering judgment]**; see below |
| Counterbore diameter | from the chosen jacksocket's hex and its driver; **7.0 mm at the most** | 64.9 − 57.9: the plug's own envelope round a jackscrew, so the plug hides it |
| Through the land | a clearance hole for the 2-56 stud | size for the panel drawing |
| Behind the land | a **0.3 mm washer** on each stud, filling the 0.30 mm to the MH flange | **[engineering judgment]**, so that tightening neither bows the land nor loads the solder joints; not a chosen part |
| Count | 4 openings, 8 jacksockets, 8 counterbores, 8 washers per box | |

**What the 0.8 mm land does in each case.** The jacksocket's head ends at
0.8 + 3.76 = +4.56.

| | Nose inside the shell | Shell inside the nose |
|---|---|---|
| Plug | held 0.76 mm short of the flange; the shell still overlaps the nose for its whole 4.1 mm | not held off; 0.14 mm to spare |
| Jackscrew thread engaged | 2.50 mm, 5.5 turns | 2.36 mm, 5.2 turns |

Whether the contacts are fully engaged 0.76 mm short of the flange is not in the
sources. With the opening above, the land between the opening's end and the stud's hole
is only about 1.1 mm wide. **If the coupon shows the land is wrong, the alternative is no
land**: widen the opening to pass the jacksockets and seat them on the MH bracket. Their
heads then end at +3.46, under the backshell in either case, with 2.16 mm (4.8 turns) or
1.26 mm (2.8 turns) of thread, and the connector is held by its solder joints and
boardlocks alone.

**Where the plug crowds its neighbours.** The backshell is 64.9 mm wide, 1.04 mm wider
than the connector's body, and its face may be as little as 0.80 mm off the panel.

| Plug | Its end | Nearest thing | Gap |
|---|---|---|---|
| `J3` | X = 74.55 | back-left sub-plate window, to X = 74.2 | 0.35 mm |
| `J2` | X = 193.55 | `J57`'s window, to X = 192.7 | 0.85 mm |
| `J2` | X = 258.45 | `J19`'s courtyard, from X = 262.87 | 4.4 mm |
| `J45` | X = 66.95 | front window, from X = 70.3 | 3.35 mm |
| `J36` | X = 242.55 | front window, to X = 239.7 | 2.85 mm |

At the first two, **a sub-plate's 1.6 mm lip must stop at the window**: under the
backshell it would foul it by up to 0.8 mm. §6 already has those two lips narrow and
without a screw. A 7.0 mm counterbore there would leave 0.3 and 0.8 mm of aluminium to
the window, which is one reason to make it smaller.

**Depth outside the panel.** Each plug stands 0.8 to 1.7 mm off the panel and is 67.3 mm
long, and its cable then wants a 76.2 mm bend radius. That is on both faces of the box.

**R13 (2026-11-21, the user: "TE first, RAF fallback") chooses the jacksocket, and changes
the stack above.** Each of the 8 fixings takes **TE 786585-2** (drawing C-786585 rev B2:
2-56 both ends, head 2.54 mm, flange Ø4.75 mm, female thread 2.29 mm minimum), **seated by
its collar on the MH bracket** at x = −0.30. The collar, 1.27 mm long, is **derived from
TE's web listing (stud 5.21 mm below it) and not dimensioned on TE's drawing**. Its head
top is at **+3.51**, below the backshell face in both cases: clear by 0.29 mm in case A
(jackscrew engaged 2.21 mm, 4.9 turns, with 0.08 mm to spare against the 2.29 mm minimum
depth) and by 1.19 mm in case B (1.31 mm, 2.9 turns). The fallback is **RAF
4500A-256-SS-20** (catalog p. 111; DigiKey 1772-3524-ND; 3/16 in hex, 5/32 in body, 2-56
both ends), **on the bracket and fitted before the panel**: top at +3.67, clear by 0.13 mm
in case A (2.37 mm, 5.2 turns) and 1.03 mm in case B (1.47 mm, 3.2 turns). On a land it
would foul case B by 0.07 mm at R12's 0.8 mm land plus washer. In the table above:

- **The 0.3 mm washer can be dropped with TE**: its collar spans the gap to the flange
  **[engineering judgment]**. MH's ±0.2 on both dimensions of that gap means collar and
  flange may not both bear; settle it at the coupon.
- **The land-or-bracket choice is the bracket.** The "proposed seat" row (a 0.8 mm land)
  and the 0.8 mm land's figures give way to a hole at each axis, about Ø5.3 to 5.5 mm for
  TE (it only has to pass the Ø4.75 flange; the slot is turned with a screwdriver) and
  about Ø6.0 mm for RAF. The 7.0 mm counterbore ceiling then no longer binds. At `J3` a
  Ø5.5 hole leaves about 1.05 mm to the window instead of 0.3 mm, and at `J2` about 1.55
  mm instead of 0.8 mm **[derived]**; a Ø5.3 hole centred on the axis reaches the 53.3 mm
  opening (26.32 mm from centre, against the opening's end at 26.65), so the opening is
  widened locally there. Panel features stay gated on the coupon.
- Both parts are **[derived]** figures from the drawings and R12's datums, not measured. The
  record, with every source and sha256, is `parametric-audit.md` R13.

**The gate: a coupon test-fit.** Before any panel is cut, fit one `SHC68-68-EPM` to one MH
`3700-0121-01` through a 3.0 mm aluminium coupon cut with this opening and these
counterbores (`../assembly-checklist.md`). It decides which case is real, the seat, the
opening and the hole, and it adds (R13): where MH's 2-56 thread starts, how deep it runs and
whether it is blind or through; and a fit of TE 786585-2 and of RAF 4500A-256-SS-20, keeping
the one that seats and engages. `constraints.md` Open question 23 has what is left.

---

## R. Rev B panels (task 5, 2026-12-07)

**This section supersedes §1, §2, §6's window table and §7 for rev B.** The board is
425 × 180 mm (`floorplan.md` §R, which has the arithmetic); the box is off-rack but fits a
rack: at most 445 mm wide and 88.9 mm tall, no connector on a side wall (DESIGN §3.3).
X is the board frame's (x = 0 at the `DGND` end). **The back panel seen from behind the box is
mirrored**: there `J20` is at the left and `J13` at the right, so draw and label the back
panel from x, not from these tables' left-to-right reading. Everything else in §3 to §8 (port
heights, the sub-plates' build, the D-holes, the nuts, the MDR68 openings) is unchanged.

### R.1 Faces

| Face | Board-mounted, x increasing | Panel only |
|---|---|---|
| **Front** | `J45` (NI) · `J5` (`DGND`) · `J46`, `J50`, `J43` (`INTAN`) · `J36` (`AGND`) | LED windows L and R in the row; `J4` (reward, PV6F240SS) and the Pi power button (PV2F240NNM01) above the row |
| **Back** | `J13`, `J15`, `J17`, `J6`, `J3` (`DGND`) · `J57`, `J2`, `J19`, `J29`, `J26`, `J24`, `J22`, `J20` (`AGND`) | the M12 inlet in the row between `J3` and `J57`, the ground post above it beside the inlet; the IO Board's port cutouts above `J13` to `J3` |

The four Intan analog bodies `J37`, `J39`, `J41` and `J48` (the Intan reward copies) are gone
(base Intan only). Rev B's Intan ports, from `netlist-contract.json` (pad 1 = port A, the
upper hole; pad 3 = port B, the lower, per R11):

| Body | Upper hole (port A, pad 1) | Lower hole (port B, pad 3) | Shells |
|---|---|---|---|
| `J46` | `BARCODE_INTAN_BNC` | `STIM_TRIG_INTAN_BNC` | `INTAN_GND` |
| `J50` | `RHS_STIM_BNC` | spare (no net) | `INTAN_GND` |
| `J43` | `INTAN_AO1` | `INTAN_AO2` | `INTAN_GND` |

The other bodies' ports are §4's. Two spares then: `J5B` and `J50B`, both front; `J5B` is the remote's common since 2026-12-23.

**Rev B task 6b, 2026-12-07 (the user's decision; ruling R15, rulings file ruling 93): `J5B`
is no longer spare.** It is the **reward witness input**, wl-juicer's "reward delivered"
(`RWD_WIT_BNC`, read on GPIO18), so `J5`'s lower hole (port B, pad 3) is labelled
**RWD WITNESS** on the front panel and on the board's silkscreen ("J5B RWD WITNESS", M-20).
`J5`'s upper hole stays `RWD_BTN`, the reward remote; its shells stay on `DGND`. Rev B's one
spare port is `J50B`. No hole, body or position changes.

**Rev B three-sided Task 5h, 2026-12-23 (rulings 160 and 193):** the witness came off `J5B` with its move to fiber, and
the port now carries the **remote reward button's common** (`RWD_REM_COM`). Label the upper hole **REWARD REMOTE, NO** and
the lower **REWARD REMOTE, COM (cap if no remote)**. The front's button is now CIT `CH1NASS`: 16.0 mm hole, 17.85 mm
bezel, 35.65 mm deep with its lugs. Checked at placement (Task 11d, ruling 194): the depth is
free (§S.2), and the board's label is "J5B REMOTE COM".

### R.2 Positions and windows

| Item | Face | x (board frame) | Height (axis above the board's top) | Opening |
|---|---|---|---|---|
| `J13`, `J15`, `J17`, `J6` window | back | −1.2 to 74.2 | −3.7 to 33.7 (§6) | sub-plate |
| `J3` | back | 107.0 | MDR68 (§8) | 53.3 × 14.0 + jacksockets (§8) |
| ground post | back | **170.0** | **45.0** (above the row) | Ø8.33 double-D, 6.35 across the flats (`[binding_post_ground]`); its nut, about 13.75 mm across the corners, inside |
| M12 inlet | back | **164.3** | **15.0** | Ø13.5 + Ø1.2 anti-rotation pin at 45° (`[m12_inlet]`) |
| `J57` window | back | 174.3 to 195.7 | −3.7 to 33.7 | sub-plate |
| `J2` | back | 228.7 | MDR68 | as `J3` |
| `J19` | back | 296.4 | DB37 | flange 69.32 (Würth 618037231421) |
| `J29` to `J20` window | back | 332.8 to 426.2 | −3.7 to 33.7 | sub-plate |
| `J45` | front | 34.5 | MDR68 | as `J3` |
| LED window L | front | **69.0 to 86.0** | **0 to 8.0** | clear insert |
| `J5` window | front | 89.3 to 110.7 | −3.7 to 33.7 | sub-plate |
| `J4` | front | **80.0** | **50.0** | Ø16 (`fab/README.md` §1d; the PV6 datasheet, cited in `[pi_power_button]`) |
| Pi power button | front | **108.0** | **50.0** | Ø16.0 +0.2/−0 (`[pi_power_button]`, PV2 p.2) |
| `J46`, `J50`, `J43` window | front | 114.3 to 171.7 | −3.7 to 33.7 | sub-plate |
| LED window R | front | **180.0 to 202.0** | **0 to 8.0** | clear insert |
| `J36` | front | 238.5 | MDR68 | as `J3` |

**Why the M12 is in the row again, and the post above it.** §7 moved the inlet up because
`J57`'s plate and the IO Board left no 20 mm there. Rev B's split is at 172 and `J57` at
185.0, so 140.0 to 174.3 is free at row height. The inlet (20.0) takes 154.3 to 174.3 and
straddles the split beside the star (DESIGN §3.3; `constraints.md` G-5, M-13). The post's
allotment is 17.25 mm (its panel nut, 13.75 mm across the corners, + 3.5; fix round 1),
and in the row it would overrun the back edge by 1.45 mm (`floorplan.md` §R.2), so it is
above the row at x = 170.0, 45.0 mm up: its allotment, 161.4 to 178.6 by 36.4 to 53.6 mm
up, is clear of the IO Board's edge (x = 160), of the inlet's flange (top 23.25 mm) and of
`J57`'s plate (top 33.7 mm), and that square is kept clear behind the panel as the nut's
wrench room. `J57`'s plate takes no screw on its top edge under the post (x 174.3 to
178.6): there is 2.7 mm of lip there.
At 15.0 mm up the inlet's flange spans 6.75 to 23.25 mm above the board, under the IO
Board's underside (at least 29.25 mm, `floorplan.md` §6.6) where the two overlap in x
(156.05 to 160). The inlet's flange edge is 1.75 mm from
`J57`'s window, so `J57`'s plate has no lip or screw on that end, as at the three ends §6
names. Clearances that are not sourced: the inlet's body length behind the panel (its
leads run to `J1` at about x 177, `floorplan.md` §R.1).

**Why the buttons are above the row.** In the row they push the Intan bodies 40 mm right
and the Intan island's `DGND`-facing line no longer fits left of the split
(`floorplan.md` §R.2). At 50.0 mm up their 18.00 mm bezels span 41 to 59 mm above the
board, clear of the plates' 33.7 mm top edge and its lip, and 65.6 mm above the floor.
They are 28 mm apart, not 20: neither the PV2 nor the PV6 datasheet dimensions the
M16 × 1.0 panel nut (PV2 p.1 gives only its 0.8 Nm torque), so 20 mm, which clears the
18.00 mm bezels outside, cannot be shown to clear the nuts inside. At 28 mm any nut up to
24 mm across the corners clears **[engineering judgment]**; confirm on the parts at the
fit check.
Both are over `DGND` (x 75 to 113), so their wires reach `J4`'s pads and the IO Board
without passing over `AGND` or an island. `J4` stays out of the sub-plate (§6 put it there
only for want of room).

**The LED windows** are at board level because the LEDs are on the board's top surface at
its front edge (y = 177). Two, because a window must lie over its LEDs' own domains and no
stretch of the front edge reaches four domains (`floorplan.md` §R.1; ruling 80).

### R.3 Rack fit

Width (fix round 1, `constraints.md` X-8, ruling 87): board 425.0 + 2 × 8.0 mm (a 5.0 mm
side gap for the 1.2 mm window overhang, a 3.0 mm web and 0.8 mm of fit; a 3.0 mm sheet) =
**441.0 mm**, 4.0 mm inside 445. The side gap carries no air on rev B: the vents are in
the walls above the board and in the lid. The back row's allotments total 411.60 mm in
the 427.4 mm between the windows' outer edges (`floorplan.md` §R.2); its 15.80 mm of slack
is under the IO Board's edge, so **it takes no further connector at the split**. Height: the tallest items are the
IO Board's ports (about 64 mm above the floor, `floorplan.md` §6.4), the front buttons
(65.6 mm) and the ground post's nut (58.5 mm); **under 88.9 mm**. Nothing but vents on the side walls (DESIGN §4 item 4).

**`J19` and the right-hand plate.** `J19`'s shell holes (63.5 mm apart) are 4.65 mm from the
window, centre to edge; rev A had 5.55. Whether `J19`'s jackposts and flange may touch the
box at all is the builder's (DESIGN §4 item 3, `constraints.md` Open question 19).

---

## S. Rev B fiber panels: four sides (task 8, 2026-12-19)

**This section supersedes §R for the rev B fiber board.** The board is 320.0 × 240.0 mm
(`floorplan.md` §S, which has the arithmetic; fix round 1 of 2026-12-19 widened it from
300.5, the user's decision, and only the rack-end's x and the blank spans changed here). The judgment calls are rulings 163 to 179 of
`docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md`. Positions are in the board
frame (x right, y down). A panel seen from outside the box may be mirrored, so draw each
panel from the board frame, not from these tables' reading order. Unchanged from §3 to §8:
the BNC port heights (7 and 23 mm above the seating plane, M-7), the sub-plates' build (§6:
G-10, stepped, 3.0 mm in the window with a 1.6 mm lip, nuts only), the MDR68 openings and the
TE 786585-2 jacksockets (§8, R13), and the coupon gate for the MDR68s.

**Heights.** Heights are above the board's top surface. The board stands on **16.0 mm
standoffs** (ruling 173 (a)), so the board's top is 17.6 mm above the floor. An underside
MDR68's opening is centred on its #2-56 axis, below the board. MH's drawing does not
dimension that axis (§8). Taking the front view's 5.80 mm as the axis, the 53.3 × 14.0 mm
opening spans 14.4 to 0.4 mm below the board's top. If the axis is at the body's mid-height
instead, it spans 13.15 mm below to 0.85 mm above. The coupon settles which.

### S.1 Faces

| Face | Edge | Board-mounted, in order | Panel only | Thickness |
|---|---|---|---|---|
| **Rack** | y = 0, x increasing | `J13`, `J15`, `J17`, `J5` (`DGND`) · `J3` (B, `DGND`) · `J45` (B, NI) · `J59` (`DGND`/`AGND` shells) · `J46`, `J50`, `J43` (`INTAN`) | NI LED window; `D47`'s sight hole in the Intan plate | 3.0 |
| **Rack-end** | x = 320.0, y increasing from the rack corner | `J36` (B) · `J58` · `J2` (B) · `J19` (`AGND`, `J19` on `ACCESIO_AGND`) | M12 inlet and ground post above `J2`; `AGND` LED window | 3.0 |
| **Booth** | y = 240, x increasing | 11 ST (`U94`, `U95`, `U100`, `U96`, `U97`, `U101`, `U92`, `U93`, `U85`, `U113`, `U114`) · 4 Versatile Link (`U109`, `U110` \| `U111`, `U112`) | blank from x 229.5 | **2.5** (ruling 169 (f)) |
| **Pi** | x = 0, y increasing | none | the IO Board's ports (bracketed, §6.5); the `DGND` LED window; the Pi power button (PV2F240NNM01); `J4` (CIT `CH1NASS`, the user, 2026-12-23) | 3.0 |

The camera-PC bodies, from `netlist-contract.json` (pad 1 = port A, the upper hole; pad 3 =
port B, the lower, per R11):

| Body | Upper hole (port A, pad 1) | Lower hole (port B, pad 3) | Shells |
|---|---|---|---|
| `J59` | `A_ACC_CAM` | `BARCODE_CAM` | port A's (pad 2) `AGND`, port B's (pad 4) `DGND` (ruling 158) |
| `J58` | `A_MIC_CAM` | `A_MIC2_CAM` | both `AGND` |

### S.2 Positions and openings

**Rack** (y = 0):

| Item | x | Height | Opening |
|---|---|---|---|
| plate A: `J13`, `J15`, `J17`, `J5` | 13.7, 31.7, 49.7, 67.7; window 3.0 to 78.4 | −3.7 to 33.7 | G-10 sub-plate (§6) |
| `J3` (B) | 111.2 | below the board (§S, Heights) | 53.3 × 14.0, 84.55 to 137.85; jacksocket holes at 82.24 and 140.17 (§8, R13) |
| NI LED window (`D48`) | 145.5 to 150.5 | 0 to 8.0 | clear insert |
| `J45` (B) | 179.0 | below the board | 152.35 to 205.65; holes at 150.04 and 207.97 |
| plate B: `J59` \| `J46`, `J50`, `J43` | 222.5 \| 241.4, 259.4, 277.4; window 211.8 to 288.1 | −3.7 to 33.7 | one G-10 sub-plate; `J59` at 18.9 mm from `J46` (ruling 164 (c)) |
| `D47` sight hole, in plate B | 250.4 | Ø2.5, centre 1.5 | a hole in the G-10, no insert needed |
| **the camera computer's pulse and breath** (task 5k, ruling 200) | **293.0** (pulse), **311.0** (breath) | **42.0** | two holes Ø9.7 with one flat, 8.9 across (Amphenol RF 31-10-RFX, rev G); nothing on the board |
| blank | 288.1 to 320.0 (31.9 mm), below those two | | |

The aluminium between a jacksocket hole and the next window is 1.085 mm at `J3`/plate A and
at `J45`/plate B. §8 accepted 1.05 mm at rev B's `J3`, so **plate A's right lip and plate B's left
lip stop at their windows and carry no screw**, as §8 already required at `J3` and `J2`. The NI
window sits above `J45`'s left jacksocket hole with at least 3.4 mm of aluminium between
them. If the coupon puts the MDR68 opening's top above the board's top, that window's bottom
rises to 1.0 mm.

**The two camera BNCs** are insulated bulkhead jacks on the metal panel, their shells on `AGND` through `J62` at (298.25, 3.5) below them.
Flange Ø12.7, nut 12.7 across the flats, 17.9 mm behind the panel's front, torque at most 12 in-lb. The left one's flange ends at x 286.65 and
35.65 mm up, 1.95 mm above plate B's window: plate B's upper lip may not reach under it. Not drawn in the enclosure yet.
Labels, above the flanges (from 48.4 mm up): **PULSE OUT** and **BREATH OUT**, and below both names, once, **NO SUPPLY HERE**: 24 V on
either burns two resistors on the board (ruling 200 (a)). If the room is short, "OUT, no supply" at each.

**Why `D47` can be seen between the bodies.** `D47` sits in the 2.6 mm gap between `J46`'s and
`J50`'s courtyards, 2.5 mm in from the edge. The two lower nuts (14.2 mm across the flats,
turned flat to flat, axes 7 mm up and 18.0 mm apart) leave a clear strip at 1.5 mm up from
about 5.0 to 13.0 mm off each axis. The hole at 9.0 mm is in the middle of it.

**Rack-end** (x = 320.0):

| Item | y | Height | Opening |
|---|---|---|---|
| `J36` (B) | 36.0 | below the board | 9.35 to 62.65; holes at 7.04 and 64.97 |
| **PROBE SYNC IN 0-5 V** (task 5l, ruling 201) | **36.0** | **42.0** | a hole Ø9.7 with one flat, 8.9 across (Amphenol RF 31-10-RFX, rev G); nothing on the board |
| `J58` | 79.5; window 68.8 to 90.2 | −3.7 to 33.7 | G-10 sub-plate, `J58` alone |
| `J2` (B) | 123.0 | below the board | 96.35 to 149.65; holes at 94.04 and 151.97 |
| M12 inlet | **110.0** | **15.0** | Ø13.5 + Ø1.2 anti-rotation pin at 45° (`[m12_inlet]`) |
| ground post | **133.0** | **15.0** | Ø8.33 double-D, 6.35 across the flats (`[binding_post_ground]`); nut inside, 124.4 to 141.6 kept clear as wrench room |
| `J19` | 190.7 | DB37 | flange 69.32 (Würth 618037231421); shell holes at 158.95 and 222.45 |
| `AGND` LED window (`D40`, `D41`) | 229.5 to 235.5 | 0 to 8.0 | clear insert |

**The probe sync BNC** is the same insulated jack as the rack panel's two, above `J36`; its center wire goes to `J63` at (307.85, 10.5) and
its shell to nothing. It reaches 17.9 mm in, to x 302, over y 30 to 42 and clear of `J58`'s window. The label must name the
voltage. Not drawn in the enclosure yet.

The inlet's flange spans 6.75 to 23.25 mm up, and the post's nut about 8.1 to 21.9. Both are
above `J2`'s opening, whose top is at most 0.85 mm up, so the two share no height with it.
The inlet's leads and the post's wire run inboard over `AGND` to `J1` and `J56` (ruling 166
(c)). The post's wire is one straight span from the post to `J56`, at least 10 mm above the
board, held only by its two ring lugs, with no slack loop and nothing tied to it. If bring-up
shows mains hum in the hub channels with it wired, the post moves to the rack panel above
plate B, at x ≈ 222 and about 44 mm up (ruling 166 (c)). `J58`'s window is 1.085 mm from `J36`'s hole at 64.97 and from `J2`'s at 94.04, so its
plate carries no lip screw at either end.

**Booth** (y = 240, 2.5 mm aluminium):

| Item | x | Height | Opening |
|---|---|---|---|
| 11 ST | 10.5, 26.8, 43.1, 59.4, 75.7, 92.0, 108.3, 124.6, 140.9, 157.2, 173.5 | axis 5.1 (`[hfbr_st_nut]`) | Ø9.8: over the 3/8-32 thread's 9.53 mm, under the washer's 10.41 mm bore (AV02-0176EN p.13) **[engineering judgment]** |
| Versatile Link pair 1: `U109`, `U110` | 189.41, 199.57; cut-out 183.83 to 205.15 | axis 4.83 (0.64 + 4.19) | 21.32 × 10.3, from the board's top up |
| Versatile Link pair 2: `U111`, `U112` | 213.73, 223.89; cut-out 208.15 to 229.47 | 4.83 | as pair 1; blanked (S.5) |
| blank | 229.47 to 320.0 | | none: no copper crosses this side (AMD2) |

An ST nut's corner reaches 2.23 mm below the board's top on the outer face, where nothing
stands. The ST nuts are 16.3 mm apart, centre to centre (ruling 169 (a)).

**Pi** (x = 0):

| Item | y | Height | Opening |
|---|---|---|---|
| IO Board ports | microSD 38.75, USB-C 52.0, USB3 67.0, Ethernet 86.0; HDMI1 112.0 and HDMI0 137.0 behind blank panel | from the IO Board as bracketed, after §6.5's four measurements | |
| `DGND` LED window (`D42`, `D43`) | 164.0 to 171.0 | 0 to 8.0 | clear insert |
| Pi power button | **185.0** | **15.0** | Ø16.0 +0.2/−0 (`[pi_power_button]`) |
| `J4`, the reward button (CIT `CH1NASS`) | **213.0** | **15.0** | Ø16.0 |
| `SW2`, the dose dial (Grayhill `26ASD45-01-1-AJS`, knob Keystone 8567) | **213.0** | **42.0** | Ø6.5 with two flats 5.3 apart (ruling 194) |

The buttons are 28 mm apart, for rev B's unsourced M16 panel nuts (§R.2). At 15.0 mm up their
18.00 mm bezels span 6 to 24 mm above the board. No BNC plate is on this panel, so they no
longer have to clear 33.7 mm.

**The dial and the longer button (Task 11d, 2026-12-23, ruling 194).** The knob's pointer sweeps a radius of
9.15 mm: 8.85 mm from `J4`'s bezel, 20.75 from the power button's, 17.85 from the booth edge. The dial's body
clears `J4`'s nut by 6.6 mm. Its figures 1 to 8 stand on a radius of about 12.5 mm at 45 degrees, the gap
between 8 and 1 straight down, so the lid's underside must be at least 57 mm above the board's top. The button
reaches 32.65 mm behind the panel, lugs included, and 40 mm is free for it with its leads: under it, from y 204
to 222, stand only `H6`'s screw, `C228`, `C229` and other low parts, and `J4`'s wires (x 27.5 to 32.5) and
`SW2`'s (x 9 to 16.6) rise at y 196, 9 mm beside its body. Fit `H6`'s screw before the button.

### S.3 The G-10 windows at `J58` and `J59`

`J58`'s and `J59`'s shells are threaded bushings, like every dual BNC's (§6). Through bare
aluminium each bushing would touch the chassis. `J59`'s port A shell (`AGND`) and port B
shell (`DGND`) would then be joined through the panel, ending the separation ruling 158 built
the part for. `J58`'s `AGND` shells would be bonded to the chassis, a second `AGND` path
beside `NT1`'s (G-1, G-3). So **both sit in G-10 sub-plate windows**: `J59` on plate B with
the Intan bodies, and `J58` on a plate of its own on the rack-end. Each bushing then keeps
§6's 4.3 mm to the window's metal through the plate and 2.5 mm from its nut's corner over
the plate's face. On plate B, `J59` is 18.9 mm from `J46`, so its nuts' corners keep B-7's
2.5 mm from `J46`'s `INTAN_GND` nuts over the G-10 (ruling 164 (c)). Between `J59`'s own two
nuts, `AGND` to `DGND`, the gap is the part's own: the 16.0 mm port pitch, flats turned
together, 1.8 mm apart. Ruling 158 accepted that with the part.

**Straps.** Each plate keeps §6's strap point for uniformity, and **none may be strapped**.
Plate A would add a second `DGND`-to-chassis bond (G-3, G-5). Plate B would bond
`INTAN_GND` and `J59`'s two grounds to the chassis. `J58`'s would bond `AGND` to the chassis.
The rig-signal plate, the only one §6 allowed to be strapped, is gone with `J20` to `J29`.

### S.4 The booth wall and the Versatile Link cut-out

**Wall: 2.5 mm aluminium, the whole booth panel** (ruling 169 (f)). The ST thread is 5.1
mm long, and the HFBR-4411Z kit allows a 2.8 mm wall (AV02-0176EN p.4). 2.5 + 0.46 (washer)
+ 1.65 (nut) = 4.61 mm, leaving 0.49 mm of thread. Counterbores in a 3.0 mm panel would leave
1.3 mm lands between Ø15 seats at 16.3 mm pitch, 11 times.

**The Versatile Link cut-out, from AN1035** (Broadcom AV02-0730EN, "Versatile Link Family,
Application Note 1035", 20 pp., sha256 `56a32bcf…ada3`, `[versatile_link_an1035]`):

- **What it gives.** p.10, the horizontal module: 18.8 mm long, 10.16 wide, 7.62 tall over a
  0.64 mm standoff; the port axis 4.19 mm above the body's base and 5.08 from its side; the
  back face 2.77 mm to the pin row, the housing pins 7.62 mm behind the pin row, and 1.85 mm
  from them to the body's step, where the clip begins; the clip arms 6.86 mm across. p.12:
  the housing pins at least 1.85 mm from the PCB edge, holes Ø1.01 mm, and the interlocked
  layout (7 × 2.54 across two housings). p.11 and p.12: stack no more than four. p.15: the
  connectors' retention, the duplex latching HFBR-4516Z 50 N minimum at 25 °C.
- **The clip's reach past the board edge**, with the housing pins at the 1.85 mm minimum:
  18.8 − 2.77 − 7.62 − 1.85 = **6.56 mm** (p.10 and p.12). On the KiCad footprint, whose
  housing pins are 7.70 mm behind the pin row, it is 6.48 mm. Through the 2.5 mm wall, 4.06 mm
  of clip stands beyond the outer face.
- **What it does not give.** AN1035 has no panel cut-out, bulkhead or panel-mount drawing.
  The connectors appear only as photographs (p.14 and p.15), undimensioned. The latching
  styles' latch "should be aligned with the top surface" of the module (p.14, p.15), so
  it rides above the 7.62 mm body.
- **The cut-out, per interlocked pair:** the two housings' end view (2 × 10.16 = 20.32 mm
  wide) plus 0.5 mm a side, **21.32 mm wide**, from the board's top surface (the housing
  stands 0.64 mm above it) to **10.3 mm** above it: the housing's 8.26 mm plus 2.0 mm for a
  latch **[engineering judgment]**. The housing touches nothing metal (S.6). No nut, no
  plate.
- **Gate: a coupon.** Before the booth panel is cut, fit an HFBR-4516Z and an HFBR-4506Z
  (AN1035 p.15) to two interlocked AFBR housings on a board edge cut to the 1.85 mm minimum,
  through a 2.5 mm aluminium coupon cut this way. Keep the cut-out that lets both seat and the
  latch engage. Record the connector's outline at the panel's plane. The same coupon can check
  one ST port, nut and washer in a Ø9.8 hole.

### S.5 Caps and blanks (for Tasks 16 and 17)

| Position | State as built | What closes it |
|---|---|---|
| any fitted ST port without a fiber | open receptacle | an ST receptacle cap: **L-com DSTCP-RSTADPTN** (nickel-plated brass on a lanyard; `constraints.md` §13), or Broadcom **HFBR-4120Z** ST port plug (AV02-0176EN p.13). The datasheet's own protective caps are "not meant to remain on the part for a long period" (p.14), so Task 16 confirms the plug's long-term use or takes the L-com cap |
| `U95`, `U113`, `U114` (DNP) | Ø9.8 hole, footprint on the board, no part | a snap-in nylon hole plug for a 3/8 in (9.5 to 9.8 mm) hole in 2.5 mm sheet. A type, not a chosen part: Task 16 picks it from stock |
| `U111`, `U112` (DNP) cut-out | 21.32 × 10.3 opening | a 1.6 mm aluminium blanking plate on the outer face, two M3 screws, which are chassis metal on chassis metal. It stays until the spares are fitted and in use |
| `U109`, `U110` (the hub link) | always mated | none; a pulled fiber reads dark (§13) |

### S.6 Optical ports and the chassis

By the sub-plates' rule (§6, AMD1), the question is what metal touches the panel and which
ground it carries:

- **ST:** the parts are the plastic T option (`[hfbr_1414tz]`, `[hfbr_2412tz]`). The port is
  plastic, pins 1, 4, 5 and 8 (on `DGND`) carry nothing (AV02-0176EN p.4), and the HFBR-4411Z
  nut and washer touch only plastic and the panel. **Isolated, straight into the aluminium.**
  A C (conductive) or M (metal) option would tie the port to `DGND` and bond it to the
  chassis at every port, so **only the T option may be fitted** (ruling 170 (a)). A C or M
  part would need a G-10 plate like the BNCs.
- **Versatile Link:** the housing is plastic and stands in its cut-out with 0.5 mm all
  round. Its pins 5 and 8 are on `DGND` in the contract. AV02-4369EN p.6 "recommends" them to
  chassis ground, and this board does not do it, because the chassis meets `DGND` at `NT3`
  only (G-3, G-5). **Isolated.**

### S.7 The box

Inside the panels the board is 320.0 × 240.0 mm. Outside, the panels add 3.0 (Pi) + 3.0
(rack-end) in x and 3.0 (rack) + 2.5 (booth) in y, about 326.0 × 245.5 mm before Task 17's
joints. Height: the board's top is 17.6 mm up. The BNC bodies' tops are at 46.85 mm. The IO
Board's stack ends at most 28 mm above them, about 75 mm. The rack-end's inlet and post are
under 41 mm. The Pi buttons' bezels are at most 41.6 mm. The box is free-standing, so no rack
limit applies. The rack-facing cables leave two adjacent faces and turn the rack corner,
and the user accepted that (ruling 163). The MDR68 cables' 76.2 mm bend radius (§8) applies
on both rack-facing panels.
