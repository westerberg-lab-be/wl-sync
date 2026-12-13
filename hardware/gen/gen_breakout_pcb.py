"""Generator for hardware/breakout/breakout.kicad_pcb -- the breakout's generated placement
(layout task L4; plan Task 14 Step 3, "Place connectors first, everything else after").

What it writes: the board outline; six copper layers and their stack-up (STACKUP, below);
the two isolation slots as Edge.Cuts cutouts (2.0 mm under the SOIC-16 optocouplers,
1.5 mm under C162, 2.5 mm elsewhere); every footprint in the netlist, placed; each pad's net; the barrier keep-outs as rule
areas; the CM5 IO Board's outline and its two inboard standoff holes; the board's eight
mounting holes, each in its own keep-out rule area (task R0); and on the back silkscreen the
lab's mark and the board's name (LOCKUP_*, fab 2026-12-06). Beside the board it
writes the net classes into breakout.kicad_pro, and their minimum track widths and the
clearance rules into breakout.kicad_dru.

What it does not write: a track, a via or a pour. The copper comes only from the route files
in hardware/breakout/routes/, which hardware/gen/route_breakout.py replays onto this
generator's placed board (task R1b). So the driver runs this with `--out build/route/placed`,
and the committed hardware/breakout/breakout.kicad_pcb is the driver's output; rebuild it
with `route_breakout.py build`, not by running this alone. Without `--out` it writes into
hardware/breakout/ as before, and `main()` refuses to overwrite a board there that has
routed items. Its uuids are seeded (`seed_uuids("breakout")`), so the same sources give the
same bytes.

Prerequisite, as for the mule (`main()` checks it):

    kicad-cli sch export netlist --format kicadsexpr \\
        -o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch

and afterwards, as the mule's recipe does (hardware/README.md, "Format upgrade"):

    kicad-cli pcb upgrade hardware/breakout/breakout.kicad_pcb
    python3 hardware/gen/check_breakout_placement.py

HOW IT PLACES. Three passes, in the order the plan gives.

1. Panel connectors, at their panel positions. floorplan.md §2 gives the order on each face
   and panel-elevations.md the pitch; no source gives an X. The centres are PANEL_CENTRES
   below and are recorded in hardware/breakout/placement.md §2.
2. The parts that straddle a barrier, and every IC and board connector, at coordinates
   written out below (ANCHORS). These are the placement decisions; each cites its
   constraint or is marked [engineering judgment] in placement.md.
3. Every other part -- 430-odd resistors, capacitors, diodes and test points -- next to the
   part it serves. Which part that is comes from the netlist by the rules in `owner_of()`,
   with OWNER_OVERRIDE where a constraint says otherwise (K-7, K-19). Where it goes is the
   nearest free position to the pads it connects to, INSIDE ITS OWN DOMAIN'S REGION: the
   search never offers a position on the wrong side of a barrier.

THE BARRIER CHECK. The regions, the declared straddlers and the domain derivation are
check_breakout_placement.py's, imported here, exactly as gen_mule_pcb.py imports
check_mule_netlist.py. Pass 3 searches inside them, and before anything is written the
whole board text is put through `run_checks()` -- the same function the committed file is
tested with -- and a failure stops the write. Placement cannot drift from the check, and
the check does not take the generator's word for where anything is: it re-reads the text.

Coordinates are the board file's: x to the right, y DOWN, so board y = 240 - floorplan Y
and the back edge is at the top, as floorplan.md §7 draws it. See the check's docstring.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_breakout_placement as chk  # noqa: E402
import silk_art  # noqa: E402
from check_breakout_placement import (  # noqa: E402
    BACK_Y, BAND_MM, BOARD_H, BOARD_W, COPPER_LAYERS, FRONT_Y, INTAN_LINE_Y, INTAN_X0,
    INNER_LAYERS, INTAN_X1, KEEPOUT_MARGIN_MM, NI_BACK_Y, NI_X, SLOT_C162_MM, SLOT_MM, SLOT_OPTO_MM,
    SPLIT_GAP_MM,
    SPLIT_X,
)
from gen_breakout_netlist_contract import (  # noqa: E402
    _natural_key, parse_component_values, parse_net_nodes,
)
from kicad_pcb import (  # noqa: E402
    Board, _child_at, _child_tag, _split_children, extract_footprint,
    footprint_courtyard_bbox, place_point, seed_uuids, stackup_block,
)

OUT = Path(__file__).resolve().parent.parent / "breakout"
PCB_PATH = OUT / "breakout.kicad_pcb"
NET_PATH = OUT / "breakout.net"
PRO_PATH = OUT / "breakout.kicad_pro"
DRU_PATH = OUT / "breakout.kicad_dru"
CONTRACT_PATH = OUT / "netlist-contract.json"

# ===========================================================================
# 0. The stack-up (S-1 and S-3 as amended by ruling 122: the user, 2026-12-12, six layers with
#    two facing signal layers). PCBWay's published 6-layer build for 1.6 mm, finished outer
#    copper 1 oz, inner copper 1 oz, "Regular", no. 2 of its 6-layer list, the one for an
#    inner copper ratio of 50% (over 40% to 60%): rev B's four inner layers average about 47%
#    (L2 93%, L5 92%, L3 and L4 about 1%). Source:
#    https://www.pcbway.com/multi-layer-laminated-structure.html, read 2026-12-12; its
#    figures are transcribed in fab/sources/pcbway-stackup-6L-1.6mm-1oz-1oz-2026-12-12.json.
#    Outer copper is 0.5 oz base plated to 1 oz, 0.035 finished here. The thicknesses are the
#    page's pressed ones. Between L3 and L4 the page has 0.161 mm, for a half-full pair of
#    layers; with L3 and L4 nearly bare the same prepreg presses to about 0.127 mm
#    (ruling 122), which is what N-17's crosstalk limits use. Nothing on this board is
#    impedance-controlled (N-9's pair is full-speed USB). loss_tangent 0.02 is KiCad's own FR4
#    figure, and the solder mask is KiCad's customary 0.6 mil; the page states neither.
# ===========================================================================
INNER_CU_MM = 0.035
_PP = ("prepreg", "FR4 7628 RC46% (PCBWay 6L no. 2)", 4.74)
_CORE = ("core", 0.430, "FR4 core (PCBWay 6L no. 2)", 4.6)
STACKUP = stackup_block(
    [(n, 0.035 if n in ("F.Cu", "B.Cu") else INNER_CU_MM) for n in COPPER_LAYERS],
    [(_PP[0], 0.1785) + _PP[1:], _CORE, (_PP[0], 0.161) + _PP[1:], _CORE,
     (_PP[0], 0.1785) + _PP[1:]],
    loss_tangent=0.02, mask=0.01524, finish="ENIG")

# JLCPCB's least silkscreen line width, "Minimum Line Width >=0.15mm ... Characters width
# less than 0.15mm will be unidentifiable" (jlcpcb.com/capabilities/pcb-capabilities,
# 2026-12-05). The references were 0.13 and the port labels 0.12. A text-only change.
# Fab fix round 1 (2026-12-05): the footprints' silkscreen outlines too, 0.12 in KiCad's
# stock libraries: 1743 of their 1745 graphics are now 0.15. J19's two side lines, which end
# 0.06 mm from the back edge, keep 0.12 (Board._widen_silk). No copper moves.
SILK_STROKE_MIN_MM = 0.15

# ===========================================================================
# 1. Panel connectors. Centre X along each face, mm: check_breakout_placement.PANEL, which is
#    floorplan.md §R.1's table (one source for both). panel-elevations.md §2 for the 18.0 mm
#    BNC pitch (M-4). Recorded in placement.md §2.
# ===========================================================================
BNC_PITCH = chk.BNC_PITCH_MM

FRONT_CENTRES: dict[str, float] = {r: x for r, (f, x) in chk.PANEL.items() if f == "front"}
BACK_CENTRES: dict[str, float] = {r: x for r, (f, x) in chk.PANEL.items() if f == "back"}

# Where each connector family's footprint origin is, relative to its body. Read from the
# footprints themselves (the two custom ones are generated from datasheet-params.toml).
BNC_ORIGIN_TO_FACE = chk.BNC_PAD1_TO_BODY_FACE_MM   # pad 1 to the body's front face, 14.45
MDR_ORIGIN_TO_CENTRE = 20.955  # the footprint's x = 0 (contacts 34 and 68) to the middle of
                               # the 34-wide mating row: 16.5 x 1.27
DSUB_ORIGIN_TO_CENTRE = 24.93  # pin 1 to the midpoint of the shell holes: (-6.82 + 56.68) / 2
# pin 1's row to the PCB edge: 1.42 + 11.64 = 13.06, by Wurth 618037231421's EDGE OF PCB line
# (ruling 156, R38; the check's constants read datasheet-params.toml). It was the stock
# footprint's 1.42 + 11.32 = 12.74 until 2026-12-13: J19 stands 0.32 mm farther in.
DSUB_ORIGIN_TO_EDGE = round(chk.DSUB_SHELL_TO_EDGE_MM + chk.DSUB_SHELL_TO_ROW1_MM, 3)
# Depth per family, from the manufacturers' drawings: the check's constants, where the
# reasoning is. The MDR68's y = 0 is the PCB edge by its drawing; the BNC's body face is
# put on the edge, which is inferred from its drawing.
BNC_BEYOND = chk.BNC_BODY_FACE_BEYOND_EDGE_MM


def panel_anchor(ref: str, lib_id: str) -> tuple[float, float, int]:
    """(x, y, rot) of a panel connector's footprint origin."""
    front = ref in FRONT_CENTRES
    cx = FRONT_CENTRES[ref] if front else BACK_CENTRES[ref]
    if lib_id.endswith("BNC_Dual_RA_Isolated"):
        d = round(BNC_ORIGIN_TO_FACE - BNC_BEYOND, 3)
        return (cx, FRONT_Y - d, 180) if front else (cx, BACK_Y + d, 0)
    if lib_id.endswith("MDR68_Male_RightAngle"):
        if front:
            return (round(cx + MDR_ORIGIN_TO_CENTRE, 3), FRONT_Y, 180)
        return (round(cx - MDR_ORIGIN_TO_CENTRE, 3), BACK_Y, 0)
    if "DSUB-37" in lib_id:
        assert not front
        return (round(cx + DSUB_ORIGIN_TO_CENTRE, 3), BACK_Y + DSUB_ORIGIN_TO_EDGE, 180)
    raise AssertionError(f"{ref}: no panel rule for {lib_id}")


# ===========================================================================
# Footprint geometry, read from the libraries.
# ===========================================================================
_PADHEAD_RE = re.compile(r'^\(pad\s+"([^"]*)"\s+(\S+)\s+(\S+)')
_SIZE_RE = re.compile(r'\(size\s+(-?[\d.]+)\s+(-?[\d.]+)\)')
_GEOM: dict[str, dict] = {}


def geom(lib_id: str) -> dict:
    """{'pads': [(num, lx, ly, w, h)], 'box': local keep-clear box} for a library footprint.
    The box is the courtyard; a footprint that draws none (the net tie) gets its pads'
    extent plus the courtyard gap, so nothing is placed on its copper."""
    if lib_id not in _GEOM:
        lib, mod = lib_id.split(":", 1)
        pads = []
        for child in _split_children(extract_footprint(lib, mod)):
            if _child_tag(child) != "pad":
                continue
            m = _PADHEAD_RE.match(child)
            lx, ly, ang = _child_at(child)
            assert ang % 90 == 0, f"{lib_id}: pad at a non-right angle in the library"
            sm = _SIZE_RE.search(child)
            w, h = float(sm.group(1)), float(sm.group(2))
            if ang % 180 == 90:
                w, h = h, w
            pads.append((m.group(1), lx, ly, w, h))
        box = footprint_courtyard_bbox(lib, mod)
        if box is None:
            box = (min(p[1] - p[3] / 2 for p in pads) - COURTYARD_GAP_MM,
                   min(p[2] - p[4] / 2 for p in pads) - COURTYARD_GAP_MM,
                   max(p[1] + p[3] / 2 for p in pads) + COURTYARD_GAP_MM,
                   max(p[2] + p[4] / 2 for p in pads) + COURTYARD_GAP_MM)
        _GEOM[lib_id] = {"pads": pads, "box": box}
    return _GEOM[lib_id]


def placed_box(lib_id: str, x: float, y: float, rot: int) -> tuple[float, float, float, float]:
    b = geom(lib_id)["box"]
    pts = [place_point(x, y, rot, cx, cy) for cx in (b[0], b[2]) for cy in (b[1], b[3])]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


def placed_pads(lib_id: str, x: float, y: float, rot: int) -> dict[str, list[tuple[float, float, float, float]]]:
    """{pad number: [(x, y, half_w, half_h), ...]} in board coordinates."""
    out: dict[str, list] = {}
    for num, lx, ly, w, h in geom(lib_id)["pads"]:
        px, py = place_point(x, y, rot, lx, ly)
        if rot % 180 == 90:
            w, h = h, w
        out.setdefault(num, []).append((px, py, w / 2, h / 2))
    return out


# ===========================================================================
# 2. Anchors: straddlers, ICs, board connectors. ref -> (x, y, rot), board frame.
#    Rev B (task 6, 2026-12-07): each group's reason is in placement.md §7, "Rev B anchors",
#    and floorplan.md §R. Where a group keeps rev A's arrangement, it is written relative to
#    the part or line it serves, so that the arrangement moves with it.
# ===========================================================================
ANCHORS: dict[str, tuple[float, float, int]] = {}

# -- NI barrier, side line x = NI_X (floorplan §R.4, ruling 76). B-10: long axis along the
#    line, pins 1-8 on the DGND side, which at this line is +x, so rot 180. One slot under
#    all six (B-2c, B-5). Rev A's 12.0 mm pitch and order; U60, the barcode opto, the
#    front-most, nearest J45 pin 3 (K-4).
NI_OPTO_Y = {"U56": 103.0, "U57": 115.0, "U58": 127.0, "U59": 139.0, "U61": 151.0,
             "U60": 163.0}
for _ref, _y in NI_OPTO_Y.items():
    ANCHORS[_ref] = (NI_X, _y, 180)
# -- NI barrier, back line y = NI_BACK_Y (ruling 76). U62 (DNP, B-22): the slot passes between
#    pin 2 and pin 4, 5.08 mm apart, so its origin (pin 1) is 5.08 mm on the DGND side of the
#    line, which at this line is -y; rot 0 runs its pin row across the line. Its DGND half
#    is under the IO Board's outline (X-3: the underside is 29.25 mm up). x = 40, about the
#    middle of the line, away from the corner (§R.4).
ANCHORS["U62"] = (40.0, NI_BACK_Y - 5.08, 0)

# -- Intan barrier, DGND-facing part (floorplan §R.4, ruling 77). Rev A's order and offsets
#    without U64: U65 (the barcode opto, K-4 rev B: the line's left end, farthest from the
#    INA105s), U63 with C162, U2, then the T. rot 270 puts pins 1-8 (and C162's pad 1, and
#    U63's pins 1-2) on the DGND side, which at this line is -y.
ANCHORS["U65"] = (124.0, INTAN_LINE_Y, 270)
ANCHORS["U63"] = (136.5, INTAN_LINE_Y - 5.08, 270)  # the line midway between pins 2 and 4
ANCHORS["C162"] = (141.0, INTAN_LINE_Y, 270)        # B-13: beside U63
ANCHORS["U2"] = (145.5, INTAN_LINE_Y - 3.81, 0)     # midway between the y=0 and y=7.62 rows

# -- the Intan-side INA105s (B-17 rev B, ruling 83): wholly on the island, pins 1-4 facing
#    the AGND-facing part of the line (x 172 to 192), 6 mm behind it as in rev A. Their
#    inputs A_PD1_NI_BUF / A_PD2_NI_BUF and AGND sense traces cross there.
ANCHORS["U39"] = (177.0, INTAN_LINE_Y + 6.0, 270)
ANCHORS["U41"] = (185.2, INTAN_LINE_Y + 6.0, 270)

# -- Intan island supply (P-4). Each pi filter in line and in order, right to left from U2,
#    at rev A's offsets from U2: the positive rail 18.5 mm behind the line, the negative
#    27 mm (floorplan §R.3: "U3/U4 about 18 to 27 behind it as in rev A").
_U2X = ANCHORS["U2"][0]
for _y, _c_raw, _fb, _c_filt, _ldo in ((INTAN_LINE_Y + 18.5, "C10", "FB1", "C11", "U3"),
                                       (INTAN_LINE_Y + 27.0, "C16", "FB2", "C17", "U4")):
    ANCHORS[_c_raw] = (_U2X + 7.5, _y, 0)
    ANCHORS[_fb] = (_U2X + 2.8, _y, 0)
    ANCHORS[_c_filt] = (_U2X - 1.9, _y, 0)
    ANCHORS[_ldo] = (_U2X - 8.5, _y, 0)    # U4 is rev B's ADP7182, TSOT-23-5 (task 2)
# P-5 rev B (task 7, ruling 89): the ADP7182's VIN and EN (pins 2, 3) are on one side of the
# TSOT-23-5 and VOUT (pin 5) on the other (ADI Rev. M Table 5, p.7). Turned 180 degrees, VIN
# faces C17 and the input filter row, as rev A's IN pin 8 did; at 0 degrees C17 was 6.79 mm
# from VIN, over P-5's 6 mm reading.
ANCHORS["U4"] = (ANCHORS["U4"][0], ANCHORS["U4"][1], 180)
# G-6: NT4 at U63's secondary pins, at rev A's offset from U63
ANCHORS["NT4"] = (ANCHORS["U63"][0] + 2.5, round(ANCHORS["U63"][1] + 17.58, 3), 0)
# P-15: TP5, TP7, TP6 together on the island, left of U3's row, clear of U65's isolated side
for _ref, _x in (("TP5", 119.0), ("TP7", 124.0), ("TP6", 129.0)):
    ANCHORS[_ref] = (_x, INTAN_LINE_Y + 23.0, 0)
# U75 (rev B: SN74AHCT540, same footprint): between U65, whose RHS_STIM input and stim
# trigger it buffers, and J46/J50, whose ports they are. [engineering judgment]
ANCHORS["U75"] = (124.0, INTAN_LINE_Y + 33.0, 0)

# -- the star (floorplan §R.1 guidance, ruling 75; G-1, G-2, G-5, G-15, P-1). The M12 inlet
#    is in the back row at x = 164.3 on the split, so the star is at the back edge. J1 on the
#    AGND side (its two ground pins are AGND, G-15), clear of J57's body (to y 16.0); NT1 on
#    the split below it. The protection chain keeps rev A's arrangement round J1 (P-2): the
#    +/-12 V parts on the AGND side, the +5 V and fan parts on the DGND side (G-14, G-24).
_J1 = (175.5, 23.0)
ANCHORS["J1"] = (_J1[0], _J1[1], 0)
ANCHORS["NT1"] = (SPLIT_X, _J1[1] + 14.5, 180)    # pad 1 (AGND) at +x, pad 2 (DGND) at -x
ANCHORS["NT2"] = (_J1[0] - 8.0, _J1[1] + 18.5, 0)  # G-4: beside NT1
ANCHORS["NT3"] = (_J1[0] - 8.0, _J1[1] + 21.5, 0)  # G-5 rev B: at the back-edge star
ANCHORS["J56"] = (166.0, 50.0, 0)   # G-5 rev B: the ground post's lug, DGND side, x > 160
ANCHORS["F1"] = (_J1[0] + 5.5, _J1[1] - 5.0, 180)
ANCHORS["F2"] = (_J1[0] + 5.5, _J1[1] - 1.0, 0)
ANCHORS["F3"] = (_J1[0] + 5.5, _J1[1] + 3.0, 0)
ANCHORS["D1"] = (_J1[0] + 14.5, _J1[1] - 1.0, 180)
ANCHORS["D2"] = (_J1[0] + 14.5, _J1[1] + 3.0, 0)
ANCHORS["F4"] = (_J1[0] - 8.0, _J1[1] + 5.08, 180)    # in line with J1 pin 3 (P5_RAW)
ANCHORS["D3"] = (_J1[0] - 16.5, _J1[1] + 5.08, 0)
ANCHORS["D44"] = (_J1[0] - 16.5, _J1[1] - 0.5, 0)
ANCHORS["U1"] = (_J1[0] - 14.0, _J1[1] + 12.5, 0)    # P-13: beside the +5V entry capacitors
# P-14 rev B (ruling 84): the two fan headers in DGND near the left side wall, under the IO
# Board's outline (rev A's J54/J55 place), clear of FID1 by 12 mm.
ANCHORS["J52"] = (4.0, 60.0, 90)
ANCHORS["J53"] = (4.0, 66.0, 90)

# -- sync module interface (M-17, floorplan §6.6): J7 just inboard of the IO Board's
#    shadow. The DGND region behind the NI island is unchanged by rev B, so these keep rev
#    A's places.
ANCHORS["J7"] = (103.0, 97.0, 90)
ANCHORS["J18"] = (158.0, 103.5, 0)
ANCHORS["U66"] = (164.5, 109.0, 0)      # K-30: beside J18
ANCHORS["U15"] = (113.0, 84.0, 0)       # K-6: beside J7
ANCHORS["U74"] = (124.0, 84.0, 0)
ANCHORS["U14"] = (140.0, 84.0, 0)
for _i, _ref in enumerate(("J8", "J9", "J10", "J11", "J12")):   # K-8: grouped at U15
    ANCHORS[_ref] = (82.0 + 5.0 * _i, 82.5, 0)

# -- task-PC digital (G-23): U5-U7 and their clamps at J3, which rev B keeps in place.
ANCHORS["U5"] = (88.0, 34.0, 270)
ANCHORS["U6"] = (107.0, 34.0, 270)
ANCHORS["U7"] = (126.0, 34.0, 270)
# K-33: each LED-driver pair side by side, 14 and 23 mm from the NI line as in rev A, in the
# DGND tongue between the NI line and the Intan island. rot 180 turns the outputs toward the
# line. Rev B's tongue also holds J4's pads (ruling 79) and H8 and H10 (ruling 81), so the
# pairs are not each level with their optocouplers as in rev A: U8/U70 (U56, U57), U9/U71
# (U58, U59) and U11/U73 (U61, and J3) are behind J4, and U10/U72 (U60, U61) in front of it.
# [engineering judgment]
# Task 11b, ruling 108 (the user's decision of 2026-12-08, "re-space the pair stacks"): the
# three pairs behind J4 were 11 mm apart, their pads 4.7 mm apart, too close for each pair's
# own copper (K-33's in-body construction, its input joins and its LED branches). In rev A
# that copper reached 5.45 mm south of a pair's pads and up to 7.15 mm north of the next
# pair's, in gaps of 17.7, 11.7 and 8.2 mm (rev A's routed board, b6fbd70). Now they are
# PAIR_PITCH apart, pads 11.7 mm apart (rev A's U9-to-U11 gap; a TSSOP-20's pads span
# 6.3 mm), and U11/U73's pads end PAIR_SOUTH north of J4's north pads (y 142.55), room for
# the 5.45 mm join arcs and their 0.2 mm clearance. U8/U70, 18 mm further north, would meet
# J7's courtyard (from x 101.17, to y 98.81) at U70's east end, so that pair alone stands
# PAIR_WEST further west. U10/U72 stay in front of J4. placement.md §7, "Buffer pairs
# re-spaced by task 11b".
PAIR_PITCH = 18.0
PAIR_SOUTH = 5.9
PAIR_WEST = 1.0
# K-33's in-body construction (rev A's, task 11) puts each output's first via 1.75 to 3.25 mm
# west of U_a's output pin, on the pin's row; that column is reserved (via_columns()).
VIA_COLUMN = (3.25 + 0.3 + 0.2, 0.65)   # west of the pin centre: the far via's edge + N-16's
VIA_COLUMN_ROWS = 0.5                   # web; to the pad's own end. And past the end rows.
VIA_COLUMN_PAIRS = ("U8", "U9", "U10", "U11")  # U11: its K-33 pins and its panel pins'
#                                               fan-out (ruling 104), pins 11 to 19
# Ruling 116 (the user's approval of 2026-12-10): under each pair's U_a, between its two pad
# columns, the outputs' LED branches and the inputs leave south and fan out (rev A's staggered
# construction: four turns TURN_PITCH apart, the first BOT_DY past the end row's centre, each
# ending in a via). That strip is reserved before the capacitors are placed, so a bypass
# capacitor stands beside it, not on the exits (C25 and C26 had). Its depth, past the pads'
# end (half a pad, PAD_HH, short of the end row's centre): BOT_DY + 3 turns + the via's radius.
EXIT_BOT_DY, EXIT_TURN_PITCH, EXIT_VIA_R, PAD_HH = 0.6, 0.8, 0.3, 0.225   # s11's figures
EXIT_SOUTH = round(EXIT_BOT_DY - PAD_HH + 3 * EXIT_TURN_PITCH + EXIT_VIA_R, 3)
# U8 and U9 only: U10's bypass (C27, PAIR_LATE_CAPS) already stands south of its strip, and
# U11's outputs leave by their own construction.
EXIT_STRIP_PAIRS = ("U8", "U9")
# The pairs' buffers and J4, by the netlist's footprints (build() asserts them), so that the
# pairs' places come from the libraries' pads rather than typed figures (task 11c).
PAIR_FOOTPRINT = "Package_SO:Texas_PW0020A_TSSOP-20_4.4x6.5mm_P0.65mm"
J4_FOOTPRINT = "Button_Switch_THT:SW_PUSH-12mm"


def _pads_extent(pads) -> tuple[float, float, float, float]:
    return (min(p[0] - p[2] for ps in pads.values() for p in ps),
            min(p[1] - p[3] for ps in pads.values() for p in ps),
            max(p[0] + p[2] for ps in pads.values() for p in ps),
            max(p[1] + p[3] for ps in pads.values() for p in ps))


def _via_column(ref, pads) -> tuple[float, float, float, float]:
    """K-33's via column beside U_a `ref` with `pads` ({num: [(x, y, hw, hh)]}): VIA_COLUMN
    west of the output pins 11 to 18 (the west column, rot 180; U11's to 19),
    VIA_COLUMN_ROWS beyond the end rows."""
    pins = [pads[str(n)][0] for n in range(11, 20 if ref == "U11" else 19)]
    x = pins[0][0]
    assert all(abs(p[0] - x) < 1e-6 for p in pins), (ref, pins)
    ys = [p[1] for p in pins]
    return (round(x - VIA_COLUMN[0], 3), round(min(ys) - VIA_COLUMN_ROWS, 3),
            round(x - VIA_COLUMN[1], 3), round(max(ys) + VIA_COLUMN_ROWS, 3))


# J4's pads' centre is J4_PAD_CENTRE (build() asserts it); the footprint's origin is its
# first pad's, short of that centre by the pads' own mean offset.
_J4_OFF = tuple(sum(q[i] for q in geom(J4_FOOTPRINT)["pads"]) / len(geom(J4_FOOTPRINT)["pads"])
                for i in (1, 2))
J4_ANCHOR = (chk.J4_PAD_CENTRE[0] - _J4_OFF[0], chk.J4_PAD_CENTRE[1] - _J4_OFF[1], 0)
# U11/U73's pads end PAIR_SOUTH north of J4's north pads.
_Y11 = (_pads_extent(placed_pads(J4_FOOTPRINT, *J4_ANCHOR))[1] - PAIR_SOUTH
        - _pads_extent(placed_pads(PAIR_FOOTPRINT, 0.0, 0.0, 180))[3])
for _k, (_a, _b) in enumerate((("U11", "U73"), ("U9", "U71"), ("U8", "U70"))):
    if _a == "U11":                     # ruling 119: placed below, out of the tongue
        continue
    _dx = -PAIR_WEST if _a == "U8" else 0.0
    _y = round(_Y11 - PAIR_PITCH * _k, 3)
    ANCHORS[_a] = (NI_X + 14.0 + _dx, _y, 180)
    ANCHORS[_b] = (NI_X + 23.0 + _dx, _y, 180)
# Ruling 119 (the user's approval of 2026-12-10, task 11i): U11/U73 leave the tongue. In it,
# U11's four J3 outputs (N-13 panel nets) ran about 130 mm north through the pairs' bands and
# took the space the pair outputs need (task 11h's corridor trial, 14 of 17). They stand in
# the DGND area under the IO Board instead (X-3: low parts), north of J7 and east of the fan
# of J7's legs from U5-U7 (its east edge, U7 at (128, 37) to J7.36 at (146.2, 94.5), is at
# x 132 at y 50), so that the J3 outputs run north past U7's east end and the inputs face
# the comparator outputs' stage-7 copper. U73 stays U11_TO_U73 east (K-33). The chain above
# still places U9/U71 and U8/U70 from _Y11, J4's north pads less PAIR_SOUTH.
U11_AT = (141.5, 53.5)
U11_TO_U73 = 9.0       # rev A's and ruling 108's: NI_X + 23 against NI_X + 14
ANCHORS["U11"] = (U11_AT[0], U11_AT[1], 180)
ANCHORS["U73"] = (U11_AT[0] + U11_TO_U73, U11_AT[1], 180)
ANCHORS["U10"] = (NI_X + 14.0, 158.75, 180)
ANCHORS["U72"] = (NI_X + 23.0, 158.75, 180)
PAIR_NORTH = 6.0     # rev A: a pair's own copper reached 7.15 mm north of its pads at most
# U10's bypass goes after the other capacitors (ruling 108): placed among them, with U10's
# via column reserved, it took the strip under U10's south pins (where its in-body
# construction's exits leave) and pushed C153 off it. K-35's deal, which picks its IC, is
# unchanged, so no capacitor is renamed.
PAIR_LATE_CAPS = ("C27",)
# Ruling 108 (controller ruling R20): the LED resistors of U56-U59 (+5V to each LED's anode,
# pins 1, 3, 5, 7), which pass 3 had spread round the pairs, stand in one column by the NI
# line beside their optocoupler, as the pull-ups stand on the NI side: in the satellite
# column the re-spaced pairs leave open, west of the pairs' via columns. Each is level, in
# order, with the anode it feeds (pin 7, the northmost, first), pad 2 (the anode) west
# toward it, its reference text just above it. LED_PITCH holds a courtyard, the text and
# the gap between them; four to an optocoupler fill its 12 mm. The column starts below U8's
# via column (LED_TOP), and U56-U59's own texts move to the east of it. ref -> (opto, pin).
LED_RESISTORS: dict[str, tuple[str, int]] = {
    f"R{122 + 2 * (4 * i + k)}": (u, 1 + 2 * k)
    for i, u in enumerate(("U56", "U57", "U58", "U59")) for k in range(4)}
# Ruling 109: and U61's four, south of them in the same column (their references do not
# follow the optocouplers' order, so they are listed), and of U60's, R156 (U60.3), next in
# the column, where it stood before ruling 108 (80.5, 161.25), north-east of U60: H10's
# keep-out (3.6 mm round (84, 166)) leaves less than a courtyard's width east of U60.1 to
# U60.4. Pass 3 had put U60's beside U61 and U61's round U10, then C27 (placed late, ruling
# 108) in R156's place, which walled U60.4 from stage 6's BARCODE_BUF; and R156, put south
# of U60, walled U60.2 with BARCODE_NI_LEDA's run.
LED_RESISTORS.update({"R162": ("U61", 1), "R164": ("U61", 3), "R166": ("U61", 5),
                      "R168": ("U61", 7), "R156": ("U60", 3)})
LED_SLOT = {"R156": 20}    # the slot after U61's four, not U60.3's own (H10)
LED_OPTOS = ("U56", "U57", "U58", "U59", "U61", "U60")    # north to south
# the column is one of the placement check's ordered groups (ruling 110): the same parts
assert sorted(LED_RESISTORS) == sorted(chk.ORDERED_GROUPS["LED column"]["parts"])
assert LED_OPTOS == chk.ORDERED_GROUPS["LED column"]["served"]
LED_COL_X = NI_X + 5.6     # courtyard 79.07-82.13: 0.32 east of the optocouplers' (78.75)
LED_PITCH = 2.96           # text 1.2 + 0.2 to the courtyard + courtyard 1.56
# The column starts below U8's via column's south end, on the routes' 0.05 mm grid.
LED_TOP = round(math.ceil(round(_via_column("U8", placed_pads(PAIR_FOOTPRINT, *ANCHORS["U8"]))[3]
                                / 0.05, 6)) * 0.05, 3)
for _ref, (_u, _pin) in LED_RESISTORS.items():
    _slot = LED_SLOT.get(_ref, 4 * LED_OPTOS.index(_u) + (7 - _pin) // 2)
    _cy = round(LED_TOP + LED_PITCH * _slot + 1.4 + 0.78, 3)
    ANCHORS[_ref] = (LED_COL_X, _cy, 180)
# U11's four input pull-ups (ruling 108): east of U73, on the side its inputs arrive from
# (stage 7's comparator outputs), out of the U9-U11 band. Ruling 109: east of
# stage 10's "main" copper (from 3 mm east of U73's pads, x 104.6), which each input leaves
# west for U11, with the rail pad (1) east, away from those legs, and the input pad (2) west:
# at x 103.75, rail pads west, the legs walled R116.1 and R184.1. LED_PITCH apart, each
# reference text just above it, as in the LED resistors' column.
# Ruling 119: they move with U11, at the same offsets (18 mm east of it, from 4.5 mm north).
U11_PULLUPS = ("R119", "R113", "R116", "R184")
for _k, _ref in enumerate(U11_PULLUPS):
    ANCHORS[_ref] = (U11_AT[0] + 18.0, round(U11_AT[1] - 4.5 + LED_PITCH * _k, 3), 180)

# The reward logic (U13 debounce, U69 one-shot, U12 OR with RWD_CMD): rev A's tongue behind
# J5 has no room left in rev B, so it goes in the DGND strip between J7 and the Intan line,
# between J7 (RWD_CMD) and the tongue (J4, U10/U72). [engineering judgment]
ANCHORS["U13"] = (110.0, 105.5, 0)
ANCHORS["U69"] = (120.0, 105.5, 0)
ANCHORS["U12"] = (130.0, 105.5, 0)
# The reward-witness input (task 6b, 2026-12-07, ruling R15): J5B -> R264 100R -> clamp
# node (D49 BAT54S, R265 15k pull-up to +3V3) -> U7 A3. The protection at the connector,
# between the panel and the silicon (K-28, K-36): R264 behind J5's pad 3 and D49 beside
# it. The pull-up at its reader, U7, beside C24 (a pull-up goes with the part it serves,
# K-34's reading). Each at the position pass 3's rules gave it, written relative to the
# part it serves, so no other part moves and the stage 02/03 modules carry over.
ANCHORS["R264"] = (FRONT_CENTRES["J5"] + 3.0, FRONT_Y - 19.75, 90)
ANCHORS["D49"] = (FRONT_CENTRES["J5"] + 7.5, FRONT_Y - 22.5, 180)
ANCHORS["R265"] = (ANCHORS["U7"][0] + 5.25, ANCHORS["U7"][1] - 0.25, 0)
# J4's pads, the panel button's wire (ruling 79): pad centre J4_PAD_CENTRE, at J4_ANCHOR
# (from the footprint's pads, above); build() asserts the centre.
ANCHORS["J4"] = J4_ANCHOR

# -- the status LEDs under the two front LED windows (ruling 80): rot 90, so that each 0603's
#    courtyard is 1.46 mm across and two fit at the ruling's 3.0 mm.
for _ref, (_x, _y, _w) in chk.FRONT_LEDS.items():
    ANCHORS[_ref] = (_x, _y, 90)

# -- comparators and DAC (K-25, G-12, G-13): at the AGND side of the split, inside G-10's
#    corridor (CORRIDOR_Y, ruling 75), in front of the star.
ANCHORS["U54"] = (178.0, 50.0, 0)
ANCHORS["U76"] = (178.0, 62.0, 0)
ANCHORS["U55"] = (188.0, 46.0, 0)

# -- buffer banks (K-18, K-19), at rev A's offsets from their connectors: U31-U34 behind
#    J36 (front), U35-U37 behind J2 (back).
for _i, _ref in enumerate(("U31", "U32", "U33", "U34")):
    ANCHORS[_ref] = (FRONT_CENTRES["J36"] - 24.0 + 14.0 * _i, FRONT_Y - 28.0, 90)
for _i, _ref in enumerate(("U35", "U36", "U37")):
    ANCHORS[_ref] = (round(BACK_CENTRES["J2"] - 20.0 + 16.0 * _i, 3), 26.0, 90)

# -- analog front ends (K-11, K-14, K-16): each behind its own connector, at rev A's offsets.
for _i, _ref in enumerate(("U16", "U17", "U18", "U19", "U20", "U21")):
    ANCHORS[_ref] = (round(BACK_CENTRES["J19"] - 22.5 + 9.0 * _i, 3), 31.0, 0)
FE_Y = 34.0   # the BNC bodies end 15.5 mm in from the edge (Amphenol drawing)
for _j, _a, _b in (("J29", "U29", "U30"), ("J26", "U27", "U28"),
                   ("J24", "U25", "U26"), ("J22", "U23", "U24")):
    ANCHORS[_a] = (BACK_CENTRES[_j] - 4.5, FE_Y + (3.0 if _a == "U23" else 0.0), 0)
    ANCHORS[_b] = (BACK_CENTRES[_j] + 4.5, FE_Y, 0)
ANCHORS["U22"] = (BACK_CENTRES["J20"], FE_Y, 0)       # K-11: directly behind J20
# K-23: the three divide-by-1/2 headers, each beside its own difference amplifier.
ANCHORS["J28"] = (BACK_CENTRES["J26"] + 4.5 - 1.27, 47.0, 0)
ANCHORS["J30"] = (BACK_CENTRES["J29"] - 4.5 - 1.27, 47.0, 0)
ANCHORS["J32"] = (BACK_CENTRES["J29"] + 4.5 - 1.27, 47.0, 0)

# Reference text for an anchor that has no free space above, below or beside it.
# ref -> (x, y) of the text's centre.
ANCHOR_LABEL: dict[str, tuple[float, float]] = {
    # between U63 and U2, on the DGND side, clear of the slot (rev A's offset from C162)
    "C162": (ANCHORS["C162"][0] + 0.4, INTAN_LINE_Y - 4.0),
}

# -- the NI optocouplers' 3.9 kOhm pull-ups (placement.md §7, "Pull-ups anchored by task
#    J2" and "Pin-13 pull-ups moved by task J3"; 2026-11-21 and -22). Rev B keeps the
#    arrangement those two tasks reached round each optocoupler, written relative to it:
#    (optocoupler, dx from NI_X, dy from its y, rot, label dx, label dy). In rev A's words:
#    N-13 keeps 0.6 mm on the outer layers between each optocoupler output and every other
#    net, and pass 3 put the pin-14 pull-up 0.825 mm in front of pins 11 to 13, so no F.Cu
#    track could leave them; each pin-14 pull-up is _J2_WEST (1.0 mm) farther west, which
#    opens a via window for pins 11 to 14. The pin-13 pull-up below each pin-15/16 capacitor
#    is _J3_SOUTH (0.5 mm) farther south, so pin 16's 0.6 mm NI_GND track (N-4) passes
#    between the two NI_5V pads. _J2_WEST IS NOT A FREE PARAMETER: at 1.0, R163's text has an
#    explicit place and R169 is 0.5 mm west (see placement.md §7). The other pull-ups are held
#    where rev A's pass 3 put them, since pass 3 shares an IC's two NI_5V pins out among its
#    satellites in turn and anchoring one pull-up would reshuffle its siblings.
_J3_SOUTH = 0.5
_J2_WEST = 1.0
NI_PULLUPS: dict[str, tuple[str, float, float, int, float, float]] = {
    # moved by task J2: the pin-14 pull-up of each optocoupler, in front of pins 11-13
    **{r: (u, -4.75 - _J2_WEST, -0.75, 270, -7.58 - _J2_WEST, -0.75)
       for r, u in (("R123", "U56"), ("R131", "U57"), ("R139", "U58"), ("R147", "U59"),
                    ("R155", "U60"))},
    "R163": ("U61", -4.75 - _J2_WEST, -0.75, 270, -8.38, -0.75),     # text: see above
    # moved by task J3: the pin-13 pull-up below each pin-15/16 capacitor, except U61's R159
    **{r: (u, -5.5, 5.0 + _J3_SOUTH, 180, -9.08, 5.0 + _J3_SOUTH)
       for r, u in (("R125", "U56"), ("R133", "U57"), ("R141", "U58"), ("R149", "U59"))},
    "R157": ("U60", -5.5, 5.0 + _J3_SOUTH, 180, -5.5, 6.53 + _J3_SOUTH),
    # held where rev A's pass 3 put them, except R169: 0.5 mm west, to make room for R163's text
    **{r: (u, -8.5, -3.25, 270, -11.33, -3.25)
       for r, u in (("R127", "U56"), ("R135", "U57"), ("R143", "U58"), ("R151", "U59"),
                    ("R167", "U61"))},
    **{r: (u, -8.5, 1.75, 90, -11.33, 1.75)
       for r, u in (("R129", "U56"), ("R137", "U57"), ("R145", "U58"), ("R153", "U59"),
                    ("R161", "U60"))},
    "R159": ("U61", -5.5, 5.5, 180, -9.08, 5.5),
    "R165": ("U61", -8.5, 2.0, 90, -11.33, 2.0),
    "R169": ("U61", -11.0, -0.5, 90, -13.83, -0.5),
}
for _ref, (_u, _dx, _dy, _rot, _ldx, _ldy) in NI_PULLUPS.items():
    _oy = NI_OPTO_Y[_u]
    ANCHORS[_ref] = (round(NI_X + _dx, 3), round(_oy + _dy, 3), _rot)
    ANCHOR_LABEL[_ref] = (round(NI_X + _ldx, 3), round(_oy + _ldy, 3))

# -- U3's output capacitors (placement.md §7, "U3/U4 output capacitors moved by task R6";
#    2026-11-26, the user's decision "Move the caps"). P-5's source, TI SBVS121E §9.1.3
#    (TPS7A49, U3): "Place the input and output capacitors as close to the pin as possible,
#    on the same side as the device; do not use vias between the capacitor and the pin."
#    The 10 uF output capacitor C14 sits directly north of U3 with pad 1 (OUT) over pin 1 and
#    pad 2 (GND) over the PowerPAD; C15 east of it, turned so the two ground pads face; R1
#    (the FB top resistor) vertical beside them; C12 and C13 where rev A's pass 3 put them
#    beside that arrangement. Rev B keeps it, relative to U3: ref -> (dx, dy, rot, label dx,
#    label dy) from U3. Rev A's matching arrangement for U4 (C20, C21, R3, R4) does not apply:
#    rev B's U4 is the ADP7182 (task 2), a TSOT-23-5 with another pinout, and pass 3 places
#    its parts.
_U3 = ANCHORS["U3"]
for _ref, (_dx, _dy, _rot, _ldx, _ldy) in {
    "C14": (-0.85, -3.1, 0, -0.85, -7.85),
    "C15": (2.72, -3.1, 180, 5.67, -3.1),
    "R1": (-4.0, -6.1, 90, -5.8, -4.5),
    "C12": (2.25, 3.5, 270, 4.68, 3.5),
    "C13": (-4.25, -0.75, 90, -4.25, -3.03),
}.items():
    ANCHORS[_ref] = (round(_U3[0] + _dx, 3), round(_U3[1] + _dy, 3), _rot)
    ANCHOR_LABEL[_ref] = (round(_U3[0] + _ldx, 3), round(_U3[1] + _ldy, 3))
ANCHOR_LABEL["U3"] = (round(_U3[0] - 4.2, 3), round(_U3[1] + 1.4, 3))
# Ruling 108: U56-U59's reference texts stood in the column the LED resistors now fill; each
# stands east of it, level with its body's middle, except U57's, which goes to the body's
# south end, clear of U9's via column, and U59's, 1 mm north, clear of J4; and each LED
# resistor's text is just above it.
for _u, _dx, _dy in (("U56", 9.0, 0.0), ("U57", 9.0, 4.7), ("U58", 9.0, 0.0),
                    ("U59", 9.0, -1.0), ("U61", 9.3, 3.0)):
    ANCHOR_LABEL[_u] = (NI_X + _dx, round(NI_OPTO_Y[_u] + _dy, 3))
# Ruling 139: U60's text, which label_anchors() had put east of its body, stood 3.21 mm from
# H10's centre, inside the washer's 3.5 mm and the keep-out's MOUNTING_KEEPOUT_R_MM. It stands
# in the column ruling 108 gave the others' texts, 1.5 mm north of the body's middle: between
# R156's courtyard and U10's, and its nearest corner 3.77 mm from H10's centre. Nothing else
# moves.
ANCHOR_LABEL["U60"] = (NI_X + 8.6, round(NI_OPTO_Y["U60"] - 1.5, 3))
for _ref in [*LED_RESISTORS, *U11_PULLUPS]:
    ANCHOR_LABEL[_ref] = (ANCHORS[_ref][0], round(ANCHORS[_ref][1] - 0.78 - 0.8, 3))
ANCHOR_LABEL["NT4"] = (ANCHORS["NT4"][0], round(ANCHORS["NT4"][1] - 1.85, 3))

# -- the dividers' shield-leg top resistors (placement.md §7, "Divider resistors moved by task
#    R9"; 2026-11-28, the user's decision "Move the 3 resistors"). K-23: "both legs' matched
#    divider pairs are laid out symmetrically". Each shield leg's top resistor (R64, R70,
#    R76: A_MISCn_SHLD_IN to A_MISCn_SHLD_MID in rev B) mirrors its signal-leg twin (R62, R68,
#    R74) across its header's centre line, pad 1 north and pad 2 south; R70 3.4 mm south of
#    its mirror place, which is R74's own. The clamps D35 to D38 and R71 are held where rev A's
#    pass 3 put them. Rev B keeps the arrangement relative to the connectors, which moved
#    2.5 mm left (K-15 rev B): ref -> (connector, dx, y, rot, label dx, label y).
for _ref, (_j, _dx, _y, _rot, _ldx, _ly) in {
    "R64": ("J26", 8.75, 49.5, 270, 11.18, 49.5),
    "R70": ("J29", -0.25, 52.9, 270, -0.25, 55.35),
    "R76": ("J29", 9.0, 49.5, 270, 9.0, 47.22),
    "D35": ("J26", -3.5, 23.0, 90, -3.5, 25.73),
    "D36": ("J26", 3.5, 23.0, 90, 3.5, 25.73),
    "D37": ("J29", -3.5, 23.0, 90, -3.5, 25.73),
    "D38": ("J29", 3.5, 23.0, 90, 3.5, 25.73),
    "R71": ("J29", -3.25, 55.75, 270, -2.9, 58.1),
    # K-15 (ruling 106, 2026-12-08, the user's decision "Move them now"): each MISC shield's
    # 1k (A_MISCn_SHLD to A_MISCn_SHLD_IN) on its header's pin-2 column, just north of the
    # header, pad 1 (the shield) north, so its leg runs straight south into pin 2 and the
    # centre, coming down to pin 1, runs beside it. Pin 2 is J28/J32's 4.5 + 1.27 east of
    # its BNC body's centre and J30's 4.5 - 1.27 west.
    "R235": ("J26", 5.77, 42.25, 270, 8.6, 42.25),
    "R236": ("J29", -3.23, 42.25, 270, -0.4, 42.25),
    "R237": ("J29", 5.77, 42.25, 270, 8.6, 42.25),
}.items():
    ANCHORS[_ref] = (round(BACK_CENTRES[_j] + _dx, 3), _y, _rot)
    ANCHOR_LABEL[_ref] = (round(BACK_CENTRES[_j] + _ldx, 3), _ly)

# Silkscreen notes beside each slot, as the mule has: (text, centre, height).
BARRIER_TEXT = [
    ("NI ISOLATION BARRIER", (18.0, NI_BACK_Y + 5.0), 1.0),
    ("INTAN ISOLATION BARRIER", (172.0, INTAN_LINE_Y + 38.0), 1.0),
]

# M-20: the board's port labels match the panel's (panel-elevations.md §4, §R.1). The ports
# whose labels differ from their body's use: the lower holes (port B, pad 3) of J5 (front,
# the reward witness input since task 6b, 2026-12-07, ruling R15) and J50 (front, "spare";
# rev B's one spare, panel-elevations §R.1) and of J17 and J6 (back, the frame-time
# inputs). Each label is behind its body. They are reserved before pass 3, so no part is
# put on them. (text, centre, height)
PORT_LABELS = [
    # each right of its body's centre, beside the body's own reference text
    ("J5B RWD WITNESS", (FRONT_CENTRES["J5"] + 8.5, FRONT_Y - 17.0), 0.8),
    ("J50B spare", (FRONT_CENTRES["J50"] + 6.5, FRONT_Y - 17.0), 0.8),
    ("J17B CAM FRAME EYE", (BACK_CENTRES["J17"], 23.7), 0.8),
    ("J6B CAM FRAME BEH", (BACK_CENTRES["J6"], 27.4), 0.8),
]

# The lab's mark on the back silkscreen (fab, the user's decision of 2026-12-06: no
# fabricator's mark; the board carries "Westerberg Lab", westerberglab.be and the logo).
# The art is wl-style's outlined one-color domain lockup, copied unchanged from
# wl-style 01-logo/svg/outlined/ at 8235b0a (sha256 99ecf8d6...79ba53): one-color because
# silkscreen is one ink, so the magenta singleton is BRAND.md §1's open circle; outlined,
# so the type is already paths; "domain" because it carries westerberglab.be. It has no
# background plate. silk_art.py reads it and cuts the glyphs' counters in; nothing is drawn
# by hand. The back holds no components (S-4).
#   LOCKUP_SCALE, mm per art unit: 0.2 makes the lockup 133.9 x 29.5 mm and its items
#   4.4 mm. Its thinnest strokes (the italic "lab"'s hairlines, about 0.94 art units away
#   from their tapered tips) are 0.19 mm, and its narrowest gaps (the notches where two
#   italic strokes meet, about 0.83 units) 0.17 mm: over JLCPCB's and PCBWay's 0.15 mm.
#   The open circle's ring is 0.75 mm.
#   LOCKUP_AT: where the art's top-left corner, as seen from the back, lands. Mirrored, so
#   it is the art box's top right on the board. Rev B (task 6): the box is x 278.1-412.0,
#   y 104.0-133.5, in the AGND region between the back analog section and the NI buffer
#   bank, clear of H6 (its keep-out 7.6 mm from the clear space) and FID2. The clear space
#   (BRAND.md §1: one item diameter, 22 units, 4.4 mm, all round) and the caption under it
#   are reserved before pass 3 (lockup_reserve()), so no pad is placed in it.
#   CAPTION: the board's name, which the lockup does not say. Lower case like the
#   wordmark; KiCad's stroke font. Under the clear space, its left edge on the
#   wordmark's (art x 71), as seen from the back.
LOCKUP_SVG = OUT / "art" / "westerberg-lab-domain-black.svg"
LOCKUP_SCALE = 0.2
LOCKUP_AT = (412.0, 104.0)
LOCKUP_TOL_MM = 0.005           # chord error of the flattened curves on the board
CAPTION = "wl-sync breakout"
CAPTION_SIZE = 2.5

# The CM5 IO Board (floorplan §6.3, §6.6, §R.1): outline, and its two inboard standoff holes.
CM5_SHADOW = chk.IO_BOARD_OUTLINE
CM5_HOLES = chk.IO_BOARD_HOLES
CM5_HOLE_FOOTPRINT = "MountingHole:MountingHole_2.7mm_M2.5"

# The board's eight mounting holes (M-16 rev B, ruling 81): unplated M3, no net, at
# check_breakout_placement.MOUNTING_HOLES (one source for both). They are placed with H1 and
# H2, before pass 3, so that no part is put on one. Each has a keep-out rule area `mh_<ref>`,
# no track, via or pour on any copper layer, a 32-gon drawn round the
# MOUNTING_KEEPOUT_R_MM circle so that the whole disc is inside it. Their reference texts
# take the first free place beside them.
BOARD_HOLE_FOOTPRINT = "MountingHole:MountingHole_3.2mm_M3"
HOLE_KEEPOUT_SIDES = 32

# The three fiducials (ruling 82): at check_breakout_placement.FIDUCIALS, before pass 3, each
# a disc of FIDUCIAL_CLEAR_MM that no courtyard enters.
FIDUCIAL_FOOTPRINT = "Fiducial:Fiducial_1mm_Mask3mm"


def hole_keepout(x: float, y: float) -> list[tuple[float, float]]:
    """The keep-out round a mounting hole: every edge MOUNTING_KEEPOUT_R_MM from the centre."""
    r = chk.MOUNTING_KEEPOUT_R_MM / math.cos(math.pi / HOLE_KEEPOUT_SIDES)
    return [(round(x + r * math.cos(2 * math.pi * k / HOLE_KEEPOUT_SIDES), 6),
             round(y + r * math.sin(2 * math.pi * k / HOLE_KEEPOUT_SIDES), 6))
            for k in range(HOLE_KEEPOUT_SIDES)]

# ===========================================================================
# 3. Satellites. Which part each one serves, where the netlist's own rule is not the one
#    a constraint asks for. ref -> list of owner refs.
# ===========================================================================
OWNER_OVERRIDE: dict[str, list[str]] = {
    # K-19: the 100 ohm at the op-amp output, not at the connector.
    **{f"R{n}": [o] for n, o in zip(range(78, 94), ["U31"] * 4 + ["U32"] * 4 + ["U33"] * 4 + ["U34"] * 4)},
    **{f"R{n}": [o] for n, o in zip(range(94, 103), ["U35"] * 4 + ["U36"] * 4 + ["U37"])},
    # K-19: each Intan INA105's 100 ohm at its output pin (rev B: two INA105s, ruling 83).
    "R103": ["U39"], "R104": ["U41"],
    # K-7: the 47 ohm source terminations at the buffer outputs, not at the BNCs.
    "R198": ["U15"], "R199": ["U15"], "R200": ["U74"], "R201": ["U74"], "R202": ["U74"],
    # K-21, K-22: beside J2, between it and J57.
    "R221": ["J2", "J57"], "R222": ["J2", "J57"],
    # G-14, P-2: entry capacitors, each group on its own side of NT1, after its diode.
    "C1": ["D1"], "C2": ["D1"], "C3": ["D2"], "C4": ["D2"], "C5": ["D3"], "C6": ["D3"],
    "C7": ["U1"], "C8": ["U1"],
    "TP1": ["D1"], "TP2": ["D2"], "TP3": ["D3"], "TP4": ["U1"],
    "C9": ["U2"],                                   # P-3
    "C147": ["D44"], "C148": ["D44"],
    # P-7, P-9: C161 on the source side of L1; C155, C156 beside C161, not beside pin 2.
    "L1": ["U63"], "C161": ["L1"], "C155": ["C161"], "C156": ["C161"],
    "C137": ["U63"], "C138": ["U63"],               # G-6: the loop closes at the part
    # K-35: rev A's owners from rule 5's dealing, kept (U64 and its C139, C140 are gone).
    "C142": ["U65"], "C158": ["U75"],
    # P-5: output capacitors and the FB / NR parts at the LDO pins.
    "C14": ["U3"], "C15": ["U3"], "C20": ["U4"], "C21": ["U4"],
    # rev B's U4 (ADP7182, task 2): its noise-reduction pair R262, C164 on U4_NR, which no IC
    # touches, at U4 (P-5's FB / NR parts at the LDO pins).
    "R262": ["U4"], "C164": ["U4"],
    # opto-ni: the bulk pair at the connector's NI_5V pins; B-22: U62's companions at U62.
    "C133": ["J45"], "C134": ["J45"],
    "C135": ["U62"], "C136": ["FB3"], "FB3": ["C135"], "R170": ["FB3"],
    # K-10: the heartbeat LED's resistor at its own buffer leg (the LED is under the front
    # window, ruling 80).
    "R195": ["U15"],
    # K-37: at J7.
    "R25": ["J7"], "R26": ["J7"],
    # K-26: each hysteresis network at its comparator.
    "R111": ["U54"], "R114": ["U54"], "R117": ["U54"], "R190": ["U54"],
    "R120": ["U54"], "R121": ["R120"],
    # the pull-ups are DGND parts (+3V3); each at the first DGND load of its output.
    "R113": ["U11"], "R116": ["U11"], "R119": ["U11"], "R215": ["J7"], "R220": ["J7"],
    # G-22, FT: the CAM_FRAME_THR divider is DGND-referenced.
    "R209": ["R210"], "R210": ["C160"], "C160": ["J7"],
    # K-28: the frame-time pull-ups with their clamps, at the connector.
    "R212": ["R211"], "R217": ["R216"],
    # The power-good LEDs are under the front windows (ruling 80); their resistors go with
    # them by rule 4.
    # K-29: the bus pull-ups at the bridge.
    "R188": ["U66"], "R189": ["U66"],
    # the reward button's debounce parts at the logic, not at the panel.
    "C29": ["U13"], "R24": ["U13"], "C149": ["U69"], "R191": ["U69"],
    # the photodiode filter after the TIA goes with the TIA (K-11 keeps the junction short).
    "R39": ["U22"], "C49": ["R39"], "R41": ["U22"], "C51": ["R41"],
    # the Intan-side buffer's protection at J50
    "R187": ["J50"],
    # K-15 rev B (ruling 86): each shield leg's 1k (task 3) at the receiver, beside the centre
    # leg's; rule 3 would put it at the connector, its other net's end.
    **{f"R{225 + i}": [f"U{16 + i}"] for i in range(6)},          # the eye channels
    "R231": ["U24"], "R232": ["U25"], "R233": ["U26"], "R234": ["U27"],
    # (R235 to R237, the MISC channels', are anchored at their headers: ruling 106)
    # The new test points (task 2). A ground-only part has no rule; each is placed at the
    # part its net meets the board at. TP8, TP9 at the star; TP10, TP11 at J45, where NI's
    # ground and supply enter; TP12 at U63's ISO_5V; TP20 to TP23 at U54 (ruling 86).
    "TP8": ["NT1"], "TP9": ["NT1"], "TP10": ["J45"], "TP11": ["J45"], "TP12": ["U63"],
    **{f"TP{n}": ["U54"] for n in range(20, 24)},
}

GROUND_NETS = {"AGND", "DGND", "NI_GND", "INTAN_GND"}
# Panel connectors, for "a part on a net that reaches a panel connector goes at that
# connector" (K-14, K-15, K-28, K-36).
PANEL_REFS = set(FRONT_CENTRES) | set(BACK_CENTRES) | {"J4"}

# ---------------------------------------------------------------------------
# Search parameters. None is a dimension of the design: they shape where the generator
# looks, and the result is judged by DRC and by the check, not by these.
# ---------------------------------------------------------------------------
GRID_MM = 0.25           # candidate positions are on this grid
COURTYARD_GAP_MM = 0.25  # kept between any two courtyards, beyond DRC's "no overlap"
EDGE_MARGIN_MM = 1.0     # courtyard to board edge, for parts that are not panel connectors
LABEL_H_MM = 0.8         # Board.place()'s reference text height
SEARCH_RADII_MM = (6.0, 12.0, 24.0, 48.0, 96.0)

_BARRIER_CLEAR = BAND_MM / 2 + KEEPOUT_MARGIN_MM   # 2.25: a courtyard stays out of every
_SPLIT_CLEAR = SPLIT_GAP_MM / 2 + 0.5              # barrier's keep-out, and off the gap
# Where a part of each domain may be searched for: the region, shrunk by the margins
# above. A courtyard and its label must lie wholly inside ONE of a domain's rectangles;
# the rectangles overlap so that this loses nothing of the L-shaped regions.
ALLOWED: dict[str, list[tuple[float, float, float, float]]] = {
    "NI": [(EDGE_MARGIN_MM, NI_BACK_Y + _BARRIER_CLEAR, NI_X - _BARRIER_CLEAR,
            BOARD_H - EDGE_MARGIN_MM)],
    "INTAN": [(INTAN_X0 + _BARRIER_CLEAR, INTAN_LINE_Y + _BARRIER_CLEAR,
               INTAN_X1 - _BARRIER_CLEAR, BOARD_H - EDGE_MARGIN_MM)],
    "DGND": [
        (EDGE_MARGIN_MM, EDGE_MARGIN_MM, SPLIT_X - _SPLIT_CLEAR, NI_BACK_Y - _BARRIER_CLEAR),
        (NI_X + _BARRIER_CLEAR, EDGE_MARGIN_MM, SPLIT_X - _SPLIT_CLEAR,
         INTAN_LINE_Y - _BARRIER_CLEAR),
        (NI_X + _BARRIER_CLEAR, EDGE_MARGIN_MM, INTAN_X0 - _BARRIER_CLEAR,
         BOARD_H - EDGE_MARGIN_MM),
    ],
    "AGND": [
        (SPLIT_X + _SPLIT_CLEAR, EDGE_MARGIN_MM, BOARD_W - EDGE_MARGIN_MM,
         INTAN_LINE_Y - _BARRIER_CLEAR),
        (INTAN_X1 + _BARRIER_CLEAR, EDGE_MARGIN_MM, BOARD_W - EDGE_MARGIN_MM,
         BOARD_H - EDGE_MARGIN_MM),
    ],
}

# The slots (placement.md §3). Each is one straight run under every straddler of its line
# (B-2c, B-5), ending SLOT_END_MM beyond the outermost straddler's courtyard.
SLOT_END_MM = 1.5   # [engineering judgment]: past the last part, short of the island's corner
# B-23: how far the 1.5 mm section runs past C162's land at each end. Equal to the
# laminate the narrow section leaves beside the pad (0.55 mm), so the corner where the
# slot widens is no nearer the pad than the slot's side is. [engineering judgment]
C162_NARROW_PAST_PAD_MM = 0.55


def label_size(ref: str) -> tuple[float, float]:
    """A box that holds a reference's text at Board.place()'s 0.8 mm height. One text
    height per character is wider than KiCad's stroke font draws; the surplus is margin."""
    return (len(ref) * LABEL_H_MM + 0.4, LABEL_H_MM + 0.4)


# ===========================================================================
# The netlist.
# ===========================================================================
_COMP_RE = re.compile(
    r'\(comp\s*\(ref\s+"([^"]+)"\)\s*\(value\s+"([^"]*)"\)\s*\(footprint\s+"([^"]*)"\)'
)
_SHEET_RE = re.compile(r'\(sheetpath\s*\(names\s+"([^"]+)"\)\s*\(tstamps\s+"([^"]+)"\)')
_TSTAMP_RE = re.compile(r'\(tstamps\s+"([0-9a-fA-F-]{36})"')
_SHEETFILE_RE = re.compile(r'\(name\s+"Sheetfile"\)\s*\(value\s+"([^"]*)"\)')


def load_netlist(path: Path) -> tuple[dict[str, dict], dict[str, dict[str, str]]]:
    """(components, pin nets). components[ref] = footprint, value, sheet name, sheet file,
    schematic path and DNP flag, each from the component's own block of the exported
    netlist; pin nets[ref][pin] = net name."""
    text = path.read_text()
    comps: dict[str, dict] = {}
    ms = list(_COMP_RE.finditer(text))
    end_all = text.find("(libparts")
    for i, m in enumerate(ms):
        blk = text[m.end(): ms[i + 1].start() if i + 1 < len(ms) else end_all]
        sheet = _SHEET_RE.search(blk)
        stamps = _TSTAMP_RE.findall(blk)
        sheetfile = _SHEETFILE_RE.search(blk)
        assert sheet and stamps and sheetfile, f"{m.group(1)}: incomplete component block"
        assert m.group(1) not in comps, f"duplicate reference {m.group(1)}"
        comps[m.group(1)] = {
            "value": m.group(2), "lib_id": m.group(3),
            "sheet": sheet.group(1).strip("/"), "sheetfile": sheetfile.group(1),
            # a multi-unit symbol lists one uuid per unit; pcbnew links the first
            "path": sheet.group(2) + stamps[0],
            "dnp": '(name "dnp")' in blk,
        }
    pin_nets: dict[str, dict[str, str]] = {r: {} for r in comps}
    for net, nodes in parse_net_nodes(text).items():
        for ref, pin, _fn, _ty in nodes:
            assert pin not in pin_nets[ref], f"{ref}.{pin} is on two nets"
            pin_nets[ref][pin] = net
    return comps, pin_nets


def assert_netlist_is_the_contracts(path: Path, contract: dict) -> None:
    """The board is generated from breakout.net, which is not committed, and judged against
    netlist-contract.json, which is. Refuse to run if they are not the same netlist."""
    text = path.read_text()
    assert parse_component_values(text) == contract["component_values"], (
        f"{path} and netlist-contract.json disagree on components: re-export the netlist"
    )
    mine = {n: sorted(tuple(x) for x in nodes) for n, nodes in parse_net_nodes(text).items()}
    theirs = {n: sorted(tuple(x) for x in nodes) for n, nodes in contract["nets"].items()}
    assert mine == theirs, (
        f"{path} and netlist-contract.json disagree on nets: re-export the netlist, or "
        f"regenerate the contract (hardware/README.md, 'Whole-board netlist contract')"
    )


# ===========================================================================
# The placer.
# ===========================================================================
class Placer:
    def __init__(self, comps, pin_nets, domains):
        self.comps, self.pin_nets, self.dom = comps, pin_nets, domains
        self.at: dict[str, tuple[float, float, int]] = {}
        self.label_at: dict[str, tuple[float, float]] = {}
        self.pads: dict[str, dict[str, list]] = {}
        self.boxes: dict[str, tuple[float, float, float, float]] = {}
        self._cells: dict[tuple[int, int], list[tuple[tuple, str]]] = {}
        # circles no courtyard may come within: the mounting holes (task R0)
        self.discs: list[tuple[float, float, float, str]] = []
        self.no_label: list[tuple[float, float, float, float]] = []
        self.owner_log: dict[str, list[str]] = {}
        self.target_use: dict[tuple[str, str], int] = {}
        self.nets: dict[str, list[tuple[str, str]]] = {}
        for ref, pins in pin_nets.items():
            for pin, net in pins.items():
                self.nets.setdefault(net, []).append((ref, pin))

    # -- occupancy ---------------------------------------------------------
    _CELL = 4.0

    def _cells_of(self, box):
        for i in range(int(box[0] // self._CELL), int(box[2] // self._CELL) + 1):
            for j in range(int(box[1] // self._CELL), int(box[3] // self._CELL) + 1):
                yield (i, j)

    def _reserve(self, box, tag: str) -> None:
        for c in self._cells_of(box):
            self._cells.setdefault(c, []).append((box, tag))

    def _unreserve(self, tags) -> None:
        """Take back every reservation tagged with one of `tags`."""
        tags = set(tags)
        for c, items in self._cells.items():
            items[:] = [it for it in items if it[1] not in tags]

    def _hit(self, box, gap: float, courtyard: bool = True) -> str | None:
        """What a box would land on: a reserved courtyard or text within `gap` of it, or,
        for a courtyard, a mounting hole's disc. Text is not kept out of a disc: it is not
        copper, and the reference text pass 3 had already put there stays (task R0)."""
        g = (box[0] - gap, box[1] - gap, box[2] + gap, box[3] + gap)
        for c in self._cells_of(g):
            for other, tag in self._cells.get(c, ()):
                if chk.boxes_overlap(g, other):
                    return tag
        if courtyard:
            for cx, cy, r, tag in self.discs:
                if chk.dist_to_box(cx, cy, box) < r - 1e-9:
                    return tag
        return None

    # -- labels ------------------------------------------------------------
    def _label_options(self, ref, box):
        w, h = label_size(ref)
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        off = LABEL_H_MM / 2 + 0.4
        return [
            (cx, box[1] - off), (cx, box[3] + off),
            (box[2] + w / 2 + 0.3, cy), (box[0] - w / 2 - 0.3, cy),
        ]

    def _label_ok(self, ref, pos) -> bool:
        w, h = label_size(ref)
        lb = (pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2, pos[1] + h / 2)
        if not chk.box_in_box(lb, (0.5, 0.5, BOARD_W - 0.5, BOARD_H - 0.5)):
            return False
        if any(chk.boxes_overlap(lb, nb) for nb in self.no_label):
            return False
        return self._hit(lb, 0.0, courtyard=False) is None

    def _commit(self, ref, x, y, rot, box, label_pos) -> None:
        lib_id = self.comps[ref]["lib_id"] if ref in self.comps else CM5_HOLE_FOOTPRINT
        self.at[ref] = (x, y, rot)
        self.boxes[ref] = box
        self.pads[ref] = placed_pads(lib_id, x, y, rot)
        self._reserve(box, ref)
        self.label_at[ref] = label_pos
        w, h = label_size(ref)
        self._reserve((label_pos[0] - w / 2, label_pos[1] - h / 2,
                       label_pos[0] + w / 2, label_pos[1] + h / 2), ref + " label")

    # -- pass 1 and 2: a part at stated coordinates -------------------------
    def fixed(self, ref, x, y, rot, lib_id=None, label=None,
              gap: float = COURTYARD_GAP_MM) -> None:
        lib_id = lib_id or self.comps[ref]["lib_id"]
        box = placed_box(lib_id, x, y, rot)
        hit = self._hit(box, gap)
        assert hit is None, f"{ref} at ({x}, {y}, {rot}) lands on {hit}"
        self.at[ref] = (x, y, rot)
        self.boxes[ref] = box
        self.pads[ref] = placed_pads(lib_id, x, y, rot)
        self._reserve(box, ref)
        self._pending_labels.append((ref, label))

    _pending_labels: list = []

    def hole(self, ref, x, y, lib_id, label) -> None:
        """A mounting hole (task R0): a disc that no courtyard may enter, of the larger of
        the keep-out's radius and the hole's own round courtyard plus the usual gap. It is
        a disc and not the courtyard's box, so that the parts round it, which the positions
        were chosen to clear, stay where they are."""
        box = placed_box(lib_id, x, y, 0)
        r = max(chk.MOUNTING_KEEPOUT_R_MM, (box[2] - box[0]) / 2 + COURTYARD_GAP_MM)
        for c in self._cells_of((x - r, y - r, x + r, y + r)):
            for other, tag in self._cells.get(c, ()):
                assert chk.dist_to_box(x, y, other) >= r, f"{ref} at ({x}, {y}) lands on {tag}"
        self.at[ref] = (x, y, 0)
        self.boxes[ref] = box
        self.pads[ref] = placed_pads(lib_id, x, y, 0)
        self.discs.append((x, y, r, ref))
        self._pending_labels.append((ref, label))

    def fiducial(self, ref, x, y, lib_id) -> None:
        """A fiducial (ruling 82): a disc of FIDUCIAL_CLEAR_MM about its centre that no
        courtyard may enter, placed before pass 3."""
        r = chk.FIDUCIAL_CLEAR_MM
        for c in self._cells_of((x - r, y - r, x + r, y + r)):
            for other, tag in self._cells.get(c, ()):
                if not tag.endswith(" label"):
                    assert chk.dist_to_box(x, y, other) >= r, f"{ref} at ({x}, {y}) lands on {tag}"
        self.at[ref] = (x, y, 0)
        self.boxes[ref] = placed_box(lib_id, x, y, 0)
        self.pads[ref] = placed_pads(lib_id, x, y, 0)
        self._reserve(self.boxes[ref], ref)
        self.discs.append((x, y, r, ref))
        self._pending_labels.append((ref, None))

    def label_anchors(self) -> None:
        """Anchors get their labels once ALL of them are down, so that no label is put
        where a later anchor then lands."""
        for ref, label in self._pending_labels:
            options = [label] if label else self._label_options(ref, self.boxes[ref])
            for pos in options:
                if self._label_ok(ref, pos):
                    break
            else:
                raise AssertionError(f"{ref}: no free place for its reference text")
            self.label_at[ref] = pos
            w, h = label_size(ref)
            self._reserve((pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2, pos[1] + h / 2),
                          ref + " label")
        self._pending_labels.clear()

    # -- pass 3: a part beside the part it serves ----------------------------
    def owner_of(self, ref) -> list[str]:
        """The part(s) `ref` is placed beside. In order:

        1. OWNER_OVERRIDE.
        2. A clamp diode goes with the series resistor on its clamped node (K-14, K-28).
        3. A part on a net that reaches a panel connector goes at that connector (K-14,
           K-15, K-28, K-36) -- unless it also has a pin on a supply rail: a pull-up
           belongs with the part whose output it pulls up (K-34), and rule 4 finds that.
        4. A part on a signal net goes with the IC on its least-shared signal net: the
           most local connection it has.
        5. A part on rails only (a bypass capacitor) goes to an IC on its own sheet that
           has a pin on that rail; the capacitors of one value on one rail are dealt out
           one per IC in reference order, and round again if there are more (K-35).
        """
        if ref in OWNER_OVERRIDE:
            return OWNER_OVERRIDE[ref]
        c = self.comps[ref]
        pins = self.pin_nets[ref]
        signal = [n for n in pins.values() if n not in chk.SEED_DOMAIN]
        if c["value"] == "BAT54S":
            for other, _pin in self.nets[pins["3"]]:
                if other.startswith("R") and other != ref:
                    onets = set(self.pin_nets[other].values()) - {pins["3"]}
                    if any(r in PANEL_REFS for n in onets for r, _ in self.nets[n]):
                        return [other]
        on_supply = any(n in chk.SEED_DOMAIN and n not in GROUND_NETS for n in pins.values())
        for net in ([] if on_supply else signal):
            conns = sorted({r for r, _ in self.nets[net] if r in PANEL_REFS}, key=_natural_key)
            if conns:
                return [conns[0]]
        best = None
        for net in sorted(set(signal), key=lambda n: (len(self.nets[n]), n)):
            ics = sorted({r for r, _ in self.nets[net]
                          if r != ref and (r.startswith("U") or r in ANCHORS)},
                         key=lambda r: (not r.startswith("U"), _natural_key(r)))
            if ics:
                best = ics[0]
                break
        if best:
            return [best]
        if not signal:
            rail = [n for n in pins.values() if n not in GROUND_NETS]
            assert rail, f"{ref}: a part between two grounds"
            key = (c["sheet"], c["value"], tuple(sorted(pins.values())))
            peers = sorted((r for r, cc in self.comps.items()
                            if r not in OWNER_OVERRIDE and r not in ANCHORS
                            and (cc["sheet"], cc["value"],
                                 tuple(sorted(self.pin_nets[r].values()))) == key),
                           key=_natural_key)
            ics = sorted((r for r, cc in self.comps.items()
                          if r.startswith("U") and cc["sheet"] == c["sheet"]
                          and rail[0] in self.pin_nets[r].values()), key=_natural_key)
            assert ics, f"{ref}: no IC on sheet {c['sheet']} uses {rail[0]}"
            return [ics[peers.index(ref) % len(ics)]]
        raise AssertionError(f"{ref}: no rule finds the part it serves; add an override")

    def _targets(self, ref, owners) -> list[tuple[str, tuple[float, float]]]:
        """(own pad number, board point) pairs: for each of `ref`'s pads that shares a net
        with an owner, the owner pad to sit beside. Where an owner has several pads on the
        net (an IC's two supply pins), the one fewest satellites have taken so far."""
        out = []
        for pin, net in sorted(self.pin_nets[ref].items()):
            cands = []
            for o in owners:
                for opin, onet in self.pin_nets.get(o, {}).items():
                    if onet == net and opin in self.pads[o]:
                        for (px, py, _hw, _hh) in self.pads[o][opin]:
                            if self.comps[o]["lib_id"].endswith("MDR68_Male_RightAngle"):
                                # An MDR68's contacts are under its body, which ends
                                # 12 mm in from the edge (X-4). Aim at the contact's own
                                # X at the body's inboard end, so a connector's parts
                                # line up behind it in contact order and are not
                                # squeezed down its sides.
                                ob = self.boxes[o]
                                py = ob[3] + 2.0 if ob[1] < BOARD_H / 2 else ob[1] - 2.0
                            cands.append((self.target_use.get((o, opin), 0), o, opin, px, py))
            if cands and net in GROUND_NETS and len(self.pin_nets[ref]) > 1 \
                    and any(n not in GROUND_NETS for n in self.pin_nets[ref].values()):
                # ground is a plane: a part with another pin to aim at is not pulled
                # toward one particular ground pin
                continue
            if cands:
                out.append((pin, cands))
        if not out:
            return []
        # choose one candidate per pad: least used, then nearest to the others' centroid
        chosen = []
        for pin, cands in out:
            cands.sort(key=lambda c: (c[0], _natural_key(c[1]), _natural_key(c[2])))
            use, o, opin, px, py = cands[0]
            chosen.append((pin, (px, py), (o, opin)))
        for _pin, _pt, key in chosen:
            self.target_use[key] = self.target_use.get(key, 0) + 1
        return [(pin, pt) for pin, pt, _k in chosen]

    def auto(self, ref, within=None) -> None:
        """Pass 3's rule for one part: the free place nearest what its pads serve. `within`
        (order_groups only): a box its courtyard must also stand inside."""
        owners = self.owner_of(ref)
        assert all(o in self.at for o in owners), f"{ref}: owner {owners} not placed yet"
        self.owner_log[ref] = owners
        lib_id = self.comps[ref]["lib_id"]
        domain = self.dom["home"][ref]
        targets = self._targets(ref, owners)
        local = {num: (lx, ly) for num, lx, ly, _w, _h in geom(lib_id)["pads"]}
        if targets:
            cx = sum(t[1][0] for t in targets) / len(targets)
            cy = sum(t[1][1] for t in targets) / len(targets)
        else:
            ob = self.boxes[owners[0]]
            cx, cy = (ob[0] + ob[2]) / 2, (ob[1] + ob[3]) / 2
        gx, gy = round(cx / GRID_MM) * GRID_MM, round(cy / GRID_MM) * GRID_MM
        b = geom(lib_id)["box"]
        symmetric = len(local) <= 1
        rots = (0,) if symmetric else (0, 90, 180, 270)
        tried = 0.0
        for radius in SEARCH_RADII_MM:
            n = int(radius / GRID_MM)
            cands = []
            for i in range(-n, n + 1):
                for j in range(-n, n + 1):
                    if max(abs(i), abs(j)) * GRID_MM <= tried:
                        continue
                    x, y = gx + i * GRID_MM, gy + j * GRID_MM
                    for rot in rots:
                        if targets:
                            cost = 0.0
                            for pin, (tx, ty) in targets:
                                px, py = place_point(x, y, rot, *local[pin])
                                cost += math.hypot(px - tx, py - ty)
                        else:
                            cost = math.hypot(x - cx, y - cy)
                        cands.append((round(cost, 4), y, x, rot))
            cands.sort()
            for _cost, y, x, rot in cands:
                pts = [place_point(x, y, rot, px, py) for px in (b[0], b[2]) for py in (b[1], b[3])]
                box = (min(p[0] for p in pts), min(p[1] for p in pts),
                       max(p[0] for p in pts), max(p[1] for p in pts))
                if not any(chk.box_in_box(box, r) for r in ALLOWED[domain]):
                    continue
                if within is not None and not chk.box_in_box(box, within):
                    continue
                if self._hit(box, COURTYARD_GAP_MM) is not None:
                    continue
                for pos in self._label_options(ref, box):
                    w, h = label_size(ref)
                    lb = (pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2, pos[1] + h / 2)
                    if any(chk.box_in_box(lb, r) for r in ALLOWED[domain]) \
                            and self._label_ok(ref, pos):
                        self._commit(ref, round(x, 4), round(y, 4), rot, box, pos)
                        return
            tried = radius
        raise AssertionError(f"{ref}: no free position within {SEARCH_RADII_MM[-1]} mm of "
                             f"{owners} inside the {domain} region")


# ===========================================================================
# Slots and keep-outs.
# ===========================================================================
def slot_profile(sections, line: float, axis: str, grow: float = 0.0):
    """The outline of a slot that changes width along its barrier line.

    `sections` is [(from, to, width), ...] along the line, end to end, no two neighbours the
    same width. `axis` is "y" for a line y = `line` (sections run in x) and "x" for a line
    x = `line` (sections run in y). `grow` offsets the outline outward, for the keep-out
    that follows the steps (B-8, B-23): each section widens by 2 x grow, the slot's two
    ends move out by grow, and at a step the wider section's grown outline advances by
    grow into the narrower one.
    """
    secs = []
    for i, (a, b, w) in enumerate(sections):
        left = sections[i - 1][2] if i else None
        right = sections[i + 1][2] if i + 1 < len(sections) else None
        assert left != w and right != w, "merge neighbouring sections of one width"
        a2 = a - grow if left is None or left < w else a + grow
        b2 = b + grow if right is None or right < w else b - grow
        assert b2 > a2, "a section is too short for the keep-out to follow"
        secs.append((a2, b2, w + 2 * grow))
    near = [pt for a, b, w in secs for pt in ((a, line - w / 2), (b, line - w / 2))]
    far = [pt for a, b, w in secs for pt in ((a, line + w / 2), (b, line + w / 2))]
    pts = near + far[::-1]
    out = []
    for along, across in pts:
        pt = (round(along, 4), round(across, 4)) if axis == "y" else (round(across, 4), round(along, 4))
        if not out or out[-1] != pt:
            out.append(pt)
    return out


# Rev B's three slotted lines (B-2 rev B, ruling 76): name -> (axis, line).
SLOTS: dict[str, tuple[str, float]] = {
    "ni": ("x", NI_X), "ni_back": ("y", NI_BACK_Y), "intan": ("y", INTAN_LINE_Y),
}
assert sorted(SLOTS.values()) == chk.SLOTTED_LINES, (SLOTS, chk.SLOTTED_LINES)


def slot_sections(pl: Placer) -> dict[str, list[tuple[float, float, float]]]:
    """Each slot as sections along its line, from where the straddlers were placed.

    One run per line under every straddler (B-2c, B-5), at 2.5 mm (B-3) except: 2.0 mm
    under the SOIC-16 optocouplers (B-11, ruling R6) and 1.5 mm under C162 (B-14, R5).
    A step between two parts is midway between their courtyards. No run reaches into the
    band of an island's own corner, or past the T (B-2c).
    """
    def mid(a: str, b: str, k: int) -> float:
        return (pl.boxes[a][k + 2] + pl.boxes[b][k]) / 2

    def on(name: str) -> list[str]:
        axis, line = SLOTS[name]
        k = 1 if axis == "x" else 0     # the coordinate along the line
        return sorted((r for r, al in chk.STRADDLER_LINE.items() if al == (axis, line)),
                      key=lambda r: pl.at[r][k])

    # the NI side line: the six optocouplers, 2.0 mm all along (B-11)
    ni = on("ni")
    assert len(ni) == 6 and all(r in chk.RULED_SLOT_MM for r in ni), ni
    y0 = max(pl.boxes[ni[0]][1] - SLOT_END_MM, NI_BACK_Y + BAND_MM / 2)
    y1 = pl.boxes[ni[-1]][3] + SLOT_END_MM
    ni_sections = [(y0, y1, SLOT_OPTO_MM)]

    # the NI back line: U62 alone, 2.5 mm (B-3)
    nb = on("ni_back")
    assert nb == ["U62"], nb
    x0 = max(pl.boxes["U62"][0] - SLOT_END_MM, BAND_MM / 2)
    x1 = min(pl.boxes["U62"][2] + SLOT_END_MM, NI_X - BAND_MM / 2)
    ni_back_sections = [(x0, x1, SLOT_MM)]

    it = on("intan")
    assert it == ["U65", "U63", "C162", "U2"], it
    # ...never into the band of the island's own corner, or past the T (B-2c)
    x0 = max(pl.boxes[it[0]][0] - SLOT_END_MM, INTAN_X0 + BAND_MM / 2)
    x1 = min(pl.boxes[it[-1]][2] + SLOT_END_MM, SPLIT_X - BAND_MM / 2)
    # B-14, B-23: 1.5 mm under C162, for its land and C162_NARROW_PAST_PAD_MM beyond.
    c_pads = [p for ps in pl.pads["C162"].values() for p in ps]
    nx0 = min(p[0] - p[2] for p in c_pads) - C162_NARROW_PAST_PAD_MM
    nx1 = max(p[0] + p[2] for p in c_pads) + C162_NARROW_PAST_PAD_MM
    step = mid("U65", "U63", 0)
    intan_sections = [(x0, step, SLOT_OPTO_MM), (step, nx0, SLOT_MM),
                      (nx0, nx1, SLOT_C162_MM), (nx1, x1, SLOT_MM)]
    return {"ni": ni_sections, "ni_back": ni_back_sections, "intan": intan_sections}


# ===========================================================================
# Net classes and rules (constraints.md §4; V-2: entered before routing starts).
# ===========================================================================
NET_CLASS_WIDTH_MM = {   # N-1 .. N-8
    "INLET": 1.0, "INLET_N12": 0.8, "FAN": 0.8, "NI_PWR": 0.6, "ISO_PWR": 0.5,
    "RAIL_BRANCH": 0.4, "ANALOG": 0.25,
}
NET_CLASS_RULE = {"INLET": "N-1", "INLET_N12": "N-2", "FAN": "N-3", "NI_PWR": "N-4",
                  "ISO_PWR": "N-5", "RAIL_BRANCH": "N-6", "ANALOG": "N-7"}
DEFAULT_WIDTH_MM = 0.2        # N-8: DIGITAL is the default class
DEFAULT_CLEARANCE_MM = 0.2    # N-11
MIN_TRACK_GAP_MM = 0.15       # S-5
VIA_DRILL_MM, VIA_PAD_MM = 0.3, 0.6   # N-14
VIA_SMD_WEB_MM = 0.2          # N-16: via copper to any SMD pad
# N-16's exemption: P-6's PowerPADs. Rev B (task 6): U3 only. Rev B's U4 is the ADP7182
# (task 2), a TSOT-23-5 with no pad 9 and no exposed pad.
N16_EXEMPT_PARTS, N16_EXEMPT_PAD = ("U3",), "9"


# S-5's "where a package forces it": the parts whose stock footprints have pads 0.15 mm
# apart. constraints.md names U55; U3 and rev A's U4 were found by DRC on rev A's placement.
# Rev B's U4 (ADP7182, TSOT-23-5, task 2) has 0.6 mm pads at 0.95 mm pitch, 0.35 mm apart,
# so S-5 does not reach it (task 6).
FINE_PITCH_PARTS = ("U55", "U3")


def net_class_of(net: str) -> str | None:
    """constraints.md §4's membership, by name. None is the default class (N-8)."""
    if net in ("P12_RAW", "P5_RAW", "P12_FUSED", "P5_FUSED"):
        return "INLET"                                         # N-1
    if net in ("N12_RAW", "N12_FUSED"):
        return "INLET_N12"                                     # N-2
    if net in ("FAN_12V_RAW", "FAN_12V", "FAN_RTN"):
        return "FAN"                                           # N-3
    if net in ("NI_5V", "NI_GND"):
        return "NI_PWR"                                        # N-4
    if net in ("ISO_P15_RAW", "ISO_N15_RAW", "ISO_P15_FILT", "ISO_N15_FILT",
               "ISO_P12", "ISO_N12", "ISO_5V", "ISO_5V_RTN", "U63_VIN"):
        return "ISO_PWR"                                       # N-5
    if net in ("+12V", "-12V", "+5V", "+3V3"):
        return "RAIL_BRANCH"                                   # N-6
    # rev B: no MUX_OUTn (the mux bank is removed, ruling 83). Task 3's 13 shield legs
    # (A_EYE_*_INN, A_*_SHLD_IN) are ANALOG by their A_ prefix, as the legs they pair with
    # (tests/hardware/test_breakout_placement.py, test_shield_legs_are_analog).
    if (net.startswith(("A_", "INTAN_AO", "AO_L_", "AO_R_"))
            or net.endswith("_THR")) and net != "CAM_FRAME_THR":
        return "ANALOG"                                        # N-7
    if net in ("USB_DP_PI", "USB_DM_PI"):
        return "USB"                                           # N-9
    return None


def project_json(existing: dict, nets: list[str]) -> str:
    def cls(name, width, clearance=DEFAULT_CLEARANCE_MM):
        return {"name": name, "clearance": clearance, "track_width": width,
                "via_diameter": VIA_PAD_MM, "via_drill": VIA_DRILL_MM,
                "diff_pair_width": width, "diff_pair_gap": clearance,
                "diff_pair_via_gap": 0.25, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "bus_width": 12, "wire_width": 6, "line_style": 0,
                "pcb_color": "rgba(0, 0, 0, 0.000)",
                "schematic_color": "rgba(0, 0, 0, 0.000)"}
    classes = [cls("Default", DEFAULT_WIDTH_MM)]
    classes += [cls(n, w) for n, w in NET_CLASS_WIDTH_MM.items()]
    # N-9 gives the pair no width or gap (the dielectric was not in the sources); the class
    # exists so the two nets are named as a pair, at the default width. With JLCPCB's build
    # known (STACKUP, 2026-12-05) it stays so: full-speed USB, no impedance control decided.
    classes.append(cls("USB", DEFAULT_WIDTH_MM))
    patterns = [{"netclass": c, "pattern": n}
                for n in sorted(nets, key=_natural_key) if (c := net_class_of(n))]
    pro = dict(existing)
    board = dict(pro.get("board") or {})
    ds = dict(board.get("design_settings") or {})
    rules = dict(ds.get("rules") or {})
    rules.update({"min_clearance": MIN_TRACK_GAP_MM, "min_track_width": MIN_TRACK_GAP_MM})
    ds["rules"] = rules
    board["design_settings"] = ds
    pro["board"] = board
    pro["net_settings"] = {"classes": classes, "meta": {"version": 4},
                           "net_colors": None, "netclass_assignments": None,
                           "netclass_patterns": patterns}
    pro.setdefault("schematic", {})
    return json.dumps(pro, indent=2) + "\n"


def panel_side_nets(pin_nets, nets: dict[str, list]) -> tuple[list[str], list[str]]:
    """N-13's nets, as amended 2026-11-20 (ruling R45): every net with a pin on a panel
    connector, a ground or a rail excepted. These are the nets that see a mis-plug voltage
    directly.

    Returns (all of them, those among them with no series or bond resistor). The second
    list is informational: the amendment brought them under the rule, and they are the
    ones K-32 and Open question 9 are about."""
    every, direct = [], []
    for net, nodes in nets.items():
        if net in chk.SEED_DOMAIN or net.startswith("unconnected-"):
            continue
        if not any(r in PANEL_REFS for r, _ in nodes):
            continue
        every.append(net)
        series = False
        for r, _pin in nodes:
            if not r.startswith("R"):
                continue
            other = [n for n in pin_nets[r].values() if n != net]
            if other and (other[0] in GROUND_NETS or other[0] not in chk.SEED_DOMAIN):
                series = True
        if not series:
            direct.append(net)
    return sorted(every, key=_natural_key), sorted(direct, key=_natural_key)


# N-13's one exemption (R45): U11 drives four nets straight to J3 from a TSSOP-20, whose
# pads are 0.2 mm apart at 0.65 mm pitch. Between U11's own pads the default holds.
# Extended since the ruling (task R12, 2026-11-29, the controller's ruling "N-13 at U11"):
# also between a U11 pad and a track of one of U11's own pad nets that enters U11's
# courtyard, the pads' fan-out. Without it no track can touch U11.14 to U11.19: a track's
# copper on one of those pads is 0.325 mm from the next pad (0.518 mm at best on pads 14
# and 19), against N-13's 0.6 mm. KiCad's DRC applies a rule to each track segment, so the
# exemption holds only for a segment that reaches into the courtyard; every other segment
# keeps 0.6 mm, and so does every track of another net.
N13_EXEMPT_PART = "U11"


def rules_text(panel_nets: list[str], exempt_nets: list[str] = ()) -> str:
    """breakout.kicad_dru. In a KiCad rules file a later rule outranks an earlier one, so
    each group below runs from the general rule to its exceptions."""
    def any_of(side: str, names: list[str]) -> str:
        return "(" + " || ".join(f"{side}.NetName == '{n}'" for n in names) + ")"

    def own_pads(ref: str) -> str:
        return (f"A.Type == 'Pad' && B.Type == 'Pad' && A.memberOfFootprint('{ref}') "
                f"&& B.memberOfFootprint('{ref}')")

    lines = [
        "(version 1)",
        "# Generated by hardware/gen/gen_breakout_pcb.py from hardware/breakout/constraints.md §4.",
        "# Net-class membership, default widths and the default clearance are in",
        "# breakout.kicad_pro. KiCad treats a net class's width as what the router draws,",
        "# not as a minimum DRC enforces, so the minimums are stated here (V-2).",
        "",
        "# ---- track widths --------------------------------------------------------------",
        "# N-8: 0.2 mm is the floor for every net.",
        '(rule "N-8 default track width"',
        "  (condition \"A.Type == 'Track'\")",
        f"  (constraint track_width (min {DEFAULT_WIDTH_MM}mm)))",
    ]
    for name, width in sorted(NET_CLASS_WIDTH_MM.items(), key=lambda kv: kv[1]):
        lines += [
            f'(rule "{NET_CLASS_RULE[name]} {name} track width"',
            f"  (condition \"A.Type == 'Track' && A.NetClass == '{name}'\")",
            f"  (constraint track_width (min {width}mm)))",
        ]
    lines += [
        "# S-5: 0.15 mm only where a package forces it -- inside the courtyards of the three",
        "# fine-pitch parts, where a track leaving a 0.35 or 0.5 mm pad cannot be wider.",
    ]
    for u in FINE_PITCH_PARTS:
        lines += [
            f'(rule "S-5 {u} escape track width"',
            f"  (condition \"A.Type == 'Track' && A.intersectsCourtyard('{u}')\")",
            f"  (constraint track_width (min {MIN_TRACK_GAP_MM}mm)))",
        ]
    lines += [
        "",
        "# ---- clearances ----------------------------------------------------------------",
        "# N-12: about 33 V between the raw +15 V and -15 V nets; IPC-2221 Table 6-1 B2.",
        '(rule "N-12 raw 15 V pair, outer layers"',
        "  (layer outer)",
        "  (condition \"" + any_of("A", ["ISO_P15_RAW", "ISO_P15_FILT"]) + " && "
        + any_of("B", ["ISO_N15_RAW", "ISO_N15_FILT"]) + "\")",
        "  (constraint clearance (min 0.6mm)))",
        "",
        "# N-13 (as amended 2026-11-20): 0.6 mm on outer layers from any net that reaches a",
        "# panel connector to any other net. The list is every such net in the netlist,",
        "# grounds and rails excepted.",
        '(rule "N-13 panel-side nets, outer layers"',
        "  (layer outer)",
        "  (condition \"A.Net != B.Net && " + any_of("A", panel_nets) + "\")",
        "  (constraint clearance (min 0.6mm)))",
        f"# N-13's one exemption: {N13_EXEMPT_PART}'s own pads, 0.2 mm apart at 0.65 mm pitch.",
        f'(rule "N-13 exemption, {N13_EXEMPT_PART} own pads"',
        f"  (condition \"{own_pads(N13_EXEMPT_PART)}\")",
        f"  (constraint clearance (min {DEFAULT_CLEARANCE_MM}mm)))",
    ]
    if exempt_nets:
        lines += [
            f"# Extended (task R12, 2026-11-29): a {N13_EXEMPT_PART} pad against a track segment",
            f"# of one of {N13_EXEMPT_PART}'s own pad nets that enters {N13_EXEMPT_PART}'s courtyard (the "
            "pads' fan-out).",
            f'(rule "N-13 exemption, {N13_EXEMPT_PART} pad fan-out"',
            "  (layer outer)",
            f"  (condition \"A.Type == 'Pad' && A.memberOfFootprint('{N13_EXEMPT_PART}') && "
            f"(B.Type == 'Track' || B.Type == 'Arc') && B.intersectsCourtyard('{N13_EXEMPT_PART}') "
            "&& " + any_of("B", list(exempt_nets)) + "\")",
            f"  (constraint clearance (min {DEFAULT_CLEARANCE_MM}mm)))",
        ]
    lines += [
        "",
        "# N-16 (task J2, 2026-11-21): no via in an SMD pad, and 0.2 mm of laminate for a",
        "# solder-mask web between a via's copper and any SMD pad, the pad's own net included.",
        "# physical_clearance is measured whatever the two items' nets are. Exempt: the",
        "# PowerPAD that P-6 asks vias under (pad 9 of U3; rev B's U4 has none), and paste-only aperture",
        "# pads, which have no copper.",
        '(rule "N-16 via clear of SMD pads"',
        "  (condition \"A.Type == 'Via' && B.Type == 'Pad' && B.Pad_Type == 'SMD' "
        "&& (B.existsOnLayer('F.Cu') || B.existsOnLayer('B.Cu')) "
        "&& !(B.Pad_Number == '" + N16_EXEMPT_PAD + "' && ("
        + " || ".join(f"B.memberOfFootprint('{u}')" for u in N16_EXEMPT_PARTS) + "))\")",
        f"  (constraint physical_clearance (min {VIA_SMD_WEB_MM}mm)))",
        "",
        "# S-5: 0.15 mm, used only where a package forces it. Two packages do: U55's",
        "# MSOP-10 (0.35 mm pads at 0.5 mm pitch) and U3's HVSSOP-8 (0.5 mm pads at 0.65 mm",
        "# pitch); rev B's U4 is a TSOT-23-5, 0.35 mm between pads. Each rule covers that",
        "# part's own pads and nothing else.",
    ]
    for u in FINE_PITCH_PARTS:
        lines += [
            f'(rule "S-5 {u} own pad gap"',
            f"  (condition \"{own_pads(u)}\")",
            f"  (constraint clearance (min {MIN_TRACK_GAP_MM}mm)))",
        ]
    lines.append("")
    return "\n".join(lines)


def rules_for(contract: dict) -> tuple[str, str]:
    """(breakout.kicad_pro, breakout.kicad_dru) for the netlist the contract holds: the net
    classes over the committed project's other settings, and the minimum widths and
    clearance rules. main() writes these beside the board, and the layout judge stages its
    DRC with them (task 7), so a board is judged against the rules today's sources give,
    never against an older or a router's copy."""
    nets: dict[str, list[tuple[str, str]]] = {}
    pin_nets: dict[str, dict[str, str]] = {}
    for net, nodes in contract["nets"].items():
        for ref, pin, *_ in nodes:
            nets.setdefault(net, []).append((ref, pin))
            pin_nets.setdefault(ref, {})[pin] = net
    pro_existing = json.loads(PRO_PATH.read_text()) if PRO_PATH.exists() else {}
    pro_text = project_json(pro_existing, list(contract["nets"]))
    panel_nets, _direct = panel_side_nets(pin_nets, nets)
    dru_text = rules_text(panel_nets, sorted({n for n in pin_nets[N13_EXEMPT_PART].values()
                                             if n and not n.startswith("unconnected-")},
                                            key=_natural_key))
    return pro_text, dru_text


# ===========================================================================
# Build.
# ===========================================================================
def pair_band(pl) -> tuple[float, float, float, float]:
    """The pairs behind J4 and the bands between them (ruling 108): from U8's output pads
    (the east edge of its via column) to the centres of U70's and U71's east pins (their
    courtyards keep parts out beyond that; a text may still stand there, as R24's), from
    PAIR_NORTH above U8's pads to J4's north pads (ruling 119: U11/U73, whose pads ended
    PAIR_SOUTH short of them, are no longer in the tongue). Pass 3 places only capacitors in
    it (the bypass capacitors beside their pairs, as in rev A)."""
    x0 = via_columns(pl)[0][2]
    x1 = max(pl.pads[r]["1"][0][0] for r in ("U70", "U71"))
    top = min(p[1] - p[3] for ps in pl.pads["U8"].values() for p in ps)
    # ruling 119: U11 has left the tongue; the band still ends at J4's north pads, where
    # U11/U73's pads ended PAIR_SOUTH short of them
    bot = min(p[1] - p[3] for ps in pl.pads["J4"].values() for p in ps)
    return (round(x0, 3), round(top - PAIR_NORTH, 3), round(x1, 3),
            round(bot - COURTYARD_GAP_MM, 3))


def _exit_strip(ref, pads) -> tuple[float, float, float, float]:
    """Ruling 116: the strip south of U_a `ref` with `pads` ({num: [(x, y, hw, hh)]}) where
    its exits leave: between the inner ends of its two pad columns (pins 11 to 20 west, 1 to
    10 east, rot 180), from the pads' south end EXIT_SOUTH further."""
    west = [pads[str(n)][0] for n in range(11, 21)]
    east = [pads[str(n)][0] for n in range(1, 11)]
    assert all(abs(p[3] - PAD_HH) < 1e-6 for p in west + east), (ref, west[0])
    x0 = max(p[0] + p[2] for p in west)
    x1 = min(p[0] - p[2] for p in east)
    y0 = max(p[1] + p[3] for p in west + east)
    assert x0 < x1, (ref, x0, x1)
    return (round(x0, 3), round(y0, 3), round(x1, 3), round(y0 + EXIT_SOUTH, 3))


def exit_strips(pl) -> list[tuple[float, float, float, float]]:
    """Ruling 116's exit strip under each pair's U_a (_exit_strip)."""
    return [_exit_strip(ref, pl.pads[ref]) for ref in EXIT_STRIP_PAIRS]


def via_columns(pl) -> list[tuple[float, float, float, float]]:
    """K-33's via column beside each pair's U_a (ruling 108; _via_column)."""
    return [_via_column(ref, pl.pads[ref]) for ref in VIA_COLUMN_PAIRS]


def _pass3(pl, todo: list[str], partial: bool = False) -> list[str]:
    """Pass 3 over `todo` in reference order, each part once its owners are placed. With
    `partial`, returns the parts still waiting for an owner instead of failing."""
    todo = sorted(todo, key=_natural_key)
    while todo:
        later = []
        for ref in todo:
            if all(o in pl.at for o in pl.owner_of(ref)):
                pl.auto(ref)
            else:
                later.append(ref)
        if partial and len(later) == len(todo):
            return later
        assert len(later) < len(todo), f"owner cycle among {later}"
        todo = later
    return []


LABEL_REACH_MM = 1.5    # how far from its courtyard a reordered part's text may stand
# The groups place_chain() lays out as rows (ruling 111); order_groups() deals out the rest.
CHAIN_PLACED = ("clamp series resistors", "clamp diodes", "clamp pulldowns")
LABEL_REACH_MAX_MM = 3.0   # place_chain's texts, in a dense row, may stand this far off


def order_groups(pl) -> dict[str, list[tuple[str, str]]]:
    """Ruling 110 (controller ruling R21): each of the placement check's ORDERED_GROUPS but
    those place_chain() lays out as rows (CHAIN_PLACED, ruling 111) put in the order of the
    pins its parts serve. Pass 3 puts each part beside what it serves, one at
    a time; the places it finds for a group (its slots) are kept, and the group's parts are
    dealt out over them again: along the group's axis, the part serving the first pin takes
    the first slot. A slot keeps its rotation, or turns half round where that leaves the
    courtyard where it was and brings the part's pads nearer what they serve (pass 3's own
    cost); each part's reference text takes the first free place beside its slot. Every other
    part stays where pass 3 put it. Returns {group: [(part, the part whose slot it took)]}."""
    out = {}
    for name, g in chk.ORDERED_GROUPS.items():
        if name in CHAIN_PLACED:
            continue
        k = 0 if g["axis"] == "x" else 1
        refs = [r for r in g["parts"] if r in pl.at]
        assert len(refs) == len(g["parts"]), (name, sorted(set(g["parts"]) - set(refs)))
        served = [(r, num, net, sum(q[0] for q in pl.pads[r][num]) / len(pl.pads[r][num]),
                   sum(q[1] for q in pl.pads[r][num]) / len(pl.pads[r][num]))
                  for r in g["served"] for num, net in pl.pin_nets[r].items()
                  if num in pl.pads[r]]

        def own(ref):
            return [(num, net, *pl.pads[ref][num][0][:2]) for num, net in pl.pin_nets[ref].items()
                    if num in pl.pads[ref]]
        pin = {}
        for ref in refs:
            got = chk.served_pins(own(ref), served)
            assert len(got) == 1, (name, ref, got)
            pin[ref] = got[0]
        libs = {pl.comps[r]["lib_id"] for r in refs}
        assert len(libs) == 1, (name, libs)         # like parts: one footprint, slots alike
        lib_id = libs.pop()
        slots = sorted(((pl.at[r], pl.boxes[r], r) for r in refs),
                       key=lambda s: s[0][k])           # the part's origin, as the check
        order = sorted(refs, key=lambda r: (pin[r][2], pin[r][3])[k])
        if order == [r for _a, _b, r in slots]:
            out[name] = []                     # in order already (the LED column, by design)
            continue
        assert not set(refs) & set(ANCHORS), (name, sorted(set(refs) & set(ANCHORS)))
        old_label = {r: pl.label_at[r] for r in refs}
        pl._unreserve(refs + [r + " label" for r in refs])
        local = {num: (lx, ly) for num, lx, ly, _w, _h in geom(lib_id)["pads"]}
        domain = {pl.dom["home"][r] for r in refs}
        assert len(domain) == 1, (name, domain)
        domain = domain.pop()
        deal = []
        for ref, ((x, y, rot), box, was) in zip(order, slots):
            # each signal pad's cost: to the pin it serves, else to its net's nearest other pad
            best = None
            for r2 in (rot, (rot + 180) % 360):
                if placed_box(lib_id, x, y, r2) != box and r2 != rot:
                    continue
                cost = 0.0
                for num, net in pl.pin_nets[ref].items():
                    if net in chk.SEED_DOMAIN:
                        continue
                    pts = [(sx, sy) for _sr, _sn, snet, sx, sy in served if snet == net] or [
                        (sum(q[0] for q in pl.pads[o][on]) / len(pl.pads[o][on]),
                         sum(q[1] for q in pl.pads[o][on]) / len(pl.pads[o][on]))
                        for o, on in pl.nets.get(net, ()) if o != ref and o not in refs
                        and o in pl.pads and on in pl.pads[o]]
                    if pts:
                        px, py = place_point(x, y, r2, *local[num])
                        cost += min(math.hypot(px - tx, py - ty) for tx, ty in pts)
                if best is None or cost < best[0] - 1e-9:
                    best = (cost, r2)
            pl._reserve(box, ref)            # every slot taken before any text is placed
            deal.append((ref, x, y, best[1], box, was))
        pl._unreserve(refs)
        moved = []
        for ref, x, y, rot, box, was in deal:
            w, h = label_size(ref)
            # where the slot's last text stood first, then pass 3's four places, then any
            # place on a 0.1 mm grid within LABEL_REACH_MM of the courtyard, nearest first
            first = [old_label[was]] + pl._label_options(ref, box)
            grid = []
            n = int(round(LABEL_REACH_MM / 0.1))
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            for i in range(-n - 20, n + 21):
                for j in range(-n - 20, n + 21):
                    px, py = round(cx + 0.1 * i, 3), round(cy + 0.1 * j, 3)
                    lb = (px - w / 2, py - h / 2, px + w / 2, py + h / 2)
                    gap = math.hypot(max(box[0] - lb[2], 0.0, lb[0] - box[2]),
                                     max(box[1] - lb[3], 0.0, lb[1] - box[3]))
                    if 0.1 <= gap <= LABEL_REACH_MM:
                        grid.append((round(gap, 3), abs(i) + abs(j), px, py))
            opts = first + [(px, py) for _g, _d, px, py in sorted(grid)]
            for pos in opts:
                lb = (pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2, pos[1] + h / 2)
                if any(chk.box_in_box(lb, r) for r in ALLOWED[domain]) and pl._label_ok(ref, pos) \
                        and not any(chk.boxes_overlap(lb, d[4]) for d in deal):
                    break
            else:
                raise AssertionError(f"{ref}: no free place for its reference text at {was}'s slot")
            pl._commit(ref, x, y, rot, box, pos)
            if ref != was:
                moved.append((ref, was))
        out[name] = moved
    return out


def _free_label(pl, ref, box, domain, first=(), avoid=(), reach=LABEL_REACH_MM):
    """The first free place for `ref`'s text: `first`, then pass 3's four places, then any
    place on a 0.1 mm grid within `reach` of the courtyard, nearest first; clear of `avoid`."""
    w, h = label_size(ref)
    grid = []
    n = int(round(reach / 0.1))
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    for i in range(-n - 20, n + 21):
        for j in range(-n - 20, n + 21):
            px, py = round(cx + 0.1 * i, 3), round(cy + 0.1 * j, 3)
            lb = (px - w / 2, py - h / 2, px + w / 2, py + h / 2)
            gap = math.hypot(max(box[0] - lb[2], 0.0, lb[0] - box[2]),
                             max(box[1] - lb[3], 0.0, lb[1] - box[3]))
            if 0.1 <= gap <= reach:
                grid.append((round(gap, 3), abs(i) + abs(j), px, py))
    for pos in list(first) + pl._label_options(ref, box) + [(x, y) for _g, _d, x, y in sorted(grid)]:
        lb = (pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2, pos[1] + h / 2)
        if any(chk.box_in_box(lb, r) for r in ALLOWED[domain]) and pl._label_ok(ref, pos) \
                and not any(chk.boxes_overlap(lb, o) for o in avoid):
            return pos
    return None


def _on_grid(xs, pitch):
    """xs (in order, `pitch` or more apart) on the GRID_MM grid, still `pitch` or more apart
    (`pitch` a whole number of grid steps): each rounded, then pushed on past its neighbour."""
    out = []
    for v in xs:
        g = round(round(v / GRID_MM) * GRID_MM, 4)
        if out and g < out[-1] + pitch - 1e-9:
            g = round(out[-1] + pitch, 4)
        out.append(g)
    return out


def _pav(ideal, pitch):
    """Positions nearest `ideal` (least squares) in the same order, `pitch` or more apart."""
    z = [v - i * pitch for i, v in enumerate(ideal)]
    blocks = []                                       # [mean, count]
    for v in z:
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            m2, c2 = blocks.pop()
            m1, c1 = blocks.pop()
            blocks.append([(m1 * c1 + m2 * c2) / (c1 + c2), c1 + c2])
    out = []
    for m, c in blocks:
        out += [m] * c
    return [v + i * pitch for i, v in enumerate(out)]


def place_chain(pl) -> dict[str, list[tuple[str, float, float, int]]]:
    """Ruling 111 (controller rulings R21 and R22, the user's decisions of 2026-12-09): the input
    chains (the placement check's INPUT_CHAINS) laid out as rows along x, one row per stage,
    each in the order of the pins its parts serve, so that no two inputs' chains cross (check
    8, in 2-D: straight segments between ordered rows cannot). For the input clamps, from the
    buffers north:

    - the pulldowns, one row just north of the buffers' pin row (courtyards COURTYARD_GAP_MM
      off the buffers' courtyards and their texts), each as near the pin it serves as the
      row's order allows (_pav);
    - the diodes, one row midway between the pulldowns and the series resistors, each as near
      the midpoint of its pulldown and its series resistor as the order allows;
    - the series resistors, one row just south of J3 (COURTYARD_GAP_MM off J3's courtyard and
      its text), centred where pass 3's 19 slots stood.

    Resistors lie along the row (one text height a part, each text beside it); the diodes,
    nearly square, stand across it, so 19 fit between the NI line and the board's east parts.
    Each part turns half round where that brings its signal pads nearer what they join (its
    J3 pin, the next part of its chain). Parts COURTYARD_GAP_MM apart, on the GRID_MM grid.
    Nothing else moves; a part that would meet another, or leave its region, fails the build.
    Returns {group: [(part, x, y, rot)]}."""
    GAP = COURTYARD_GAP_MM
    ch = chk.INPUT_CHAINS["input clamps"]
    stages = ch["stages"]                     # pulldowns, diodes, series resistors
    pins = {}                                 # net -> (buffer, x, y)
    for u in ch["served"]:
        for num, net in pl.pin_nets[u].items():
            if num in pl.pads[u] and net not in chk.SEED_DOMAIN:
                q = pl.pads[u][num]
                pins[net] = (u, sum(t[0] for t in q) / len(q), sum(t[1] for t in q) / len(q))
    parts, net_of, lib_of = {}, {}, {}
    for st in stages:
        refs = list(chk.ORDERED_GROUPS[st]["parts"])
        assert not set(refs) & set(ANCHORS), (st, sorted(set(refs) & set(ANCHORS)))
        libs = {pl.comps[r]["lib_id"] for r in refs}
        assert len(libs) == 1, (st, libs)
        lib_of[st] = libs.pop()
        for r in refs:
            ns = [n for n in pl.pin_nets[r].values() if n in pins]
            assert len(ns) == 1, (st, r, ns)
            net_of[r] = ns[0]
        parts[st] = sorted(refs, key=lambda r: pins[net_of[r]][1])
    pulls, diodes, series = (parts[st] for st in stages)
    domain = {pl.dom["home"][r] for st in stages for r in parts[st]}
    assert len(domain) == 1, domain
    domain = domain.pop()
    row_x = sum(pl.at[r][0] for r in series) / len(series)   # pass 3's series slots' middle
    allref = [r for st in stages for r in parts[st]]
    pl._unreserve(allref + [r + " label" for r in allref])
    for r in allref:
        del pl.at[r], pl.boxes[r], pl.pads[r], pl.label_at[r]

    def lie(st, flat):
        """(rotations, local box) of the stage's footprint lying along x (flat) or across."""
        lib = lib_of[st]
        by = {}
        for rot in (0, 90, 180, 270):
            b = placed_box(lib, 0.0, 0.0, rot)
            by.setdefault((round(b[3] - b[1], 6) if flat else round(b[2] - b[0], 6)), []).append(
                (rot, b))
        got = by[min(by)]
        return [rot for rot, _b in got], got[0][1]

    def grid(v, down=False, up=False):
        q = v / GRID_MM
        return round((math.floor(q + 1e-9) if down else math.ceil(q - 1e-9) if up else round(q))
                     * GRID_MM, 4)

    def pitch(b):
        return math.ceil((b[2] - b[0] + GAP) / GRID_MM - 1e-9) * GRID_MM

    lh = LABEL_H_MM + 0.4                     # a text's height (label_size)
    place = {}
    rots = {}
    # the pulldowns: north of every buffer's courtyard and text
    rots[stages[0]], bp = lie(stages[0], flat=True)
    edge = min(min(pl.boxes[u][1], pl.label_at[u][1] - label_size(u)[1] / 2)
               for u in ch["served"])
    yp = grid(edge - GAP - bp[3], down=True)
    for r, x in zip(pulls, _on_grid(_pav([pins[net_of[r]][1] for r in pulls], pitch(bp)),
                                    pitch(bp))):
        place[r] = (x, yp)
    # the series resistors: south of J3 and its text, centred on pass 3's row
    rots[stages[2]], bs = lie(stages[2], flat=True)
    edge = max(pl.boxes["J3"][3], pl.label_at["J3"][1] + label_size("J3")[1] / 2)
    ys = grid(edge + GAP - bs[1], up=True)
    xs = [row_x + (i - (len(series) - 1) / 2) * pitch(bs) for i in range(len(series))]
    for r, x in zip(series, _on_grid(xs, pitch(bs))):
        place[r] = (x, ys)
    # the diodes: midway between, a text's height kept free under the series row
    rots[stages[1]], bd = lie(stages[1], flat=False)
    top = ys + bs[3] + GAP + lh + GAP
    bot = yp + bp[1] - GAP
    assert bot - top >= bd[3] - bd[1], ("no room for the diode row", top, bot)
    yd = grid((top + bot) / 2 - (bd[1] + bd[3]) / 2)
    yd = min(max(yd, grid(top - bd[1], up=True)), grid(bot - bd[3], down=True))
    byn = {net_of[r]: r for r in pulls}
    sbyn = {net_of[r]: r for r in series}
    ideal = [(place[byn[net_of[d]]][0] + place[sbyn[net_of[d]]][0]) / 2 for d in diodes]
    for d, x in zip(diodes, _on_grid(_pav(ideal, pitch(bd)), pitch(bd))):
        place[d] = (x, yd)
    # each part's turn: its signal pads nearest what they join (the chain's next parts' middles,
    # its other nets' pads elsewhere)
    stage_of = {r: st for st in stages for r in parts[st]}
    chain = {}
    for net in pins:
        chain[net] = [pins[net][1:]] + [place[r] for st in stages for r in parts[st]
                                         if net_of[r] == net]
    final = {}
    for r in allref:
        st = stage_of[r]
        lib = lib_of[st]
        local = {num: (lx, ly) for num, lx, ly, _w, _h in geom(lib)["pads"]}
        best = None
        for rot in rots[st]:
            cost = 0.0
            for num, net in pl.pin_nets[r].items():
                if net in chk.SEED_DOMAIN or num not in local:
                    continue
                px, py = place_point(*place[r], rot, *local[num])
                if net in chain:
                    pts = [q for q in chain[net] if q != place[r]]
                else:
                    pts = [(sum(q[0] for q in pl.pads[o][on]) / len(pl.pads[o][on]),
                            sum(q[1] for q in pl.pads[o][on]) / len(pl.pads[o][on]))
                           for o, on in pl.nets.get(net, ()) if o != r and o in pl.pads
                           and on in pl.pads[o]]
                if pts:
                    cost += min(math.hypot(px - tx, py - ty) for tx, ty in pts)
            if best is None or cost < best[0] - 1e-9:
                best = (cost, rot)
        final[r] = (place[r][0], place[r][1], best[1])
    # every part where it is to stand, then each text
    boxes = {}
    for r in allref:
        box = placed_box(lib_of[stage_of[r]], *final[r])
        if not any(chk.box_in_box(box, a) for a in ALLOWED[domain]):
            raise AssertionError(f"{r}: its row place {final[r]} leaves the {domain} region")
        hit = pl._hit(box, GAP)
        if hit is not None:
            raise AssertionError(f"{r}: its row place {final[r]} meets {hit}")
        boxes[r] = box
        pl._reserve(box, r)                   # so the row's own parts are kept apart too
    for r in allref:
        pos = None
        for reach in (LABEL_REACH_MM, LABEL_REACH_MAX_MM):
            pos = _free_label(pl, r, boxes[r], domain, reach=reach)
            if pos is not None:
                break
        if pos is None:
            raise AssertionError(f"{r}: no free place for its reference text by its row place")
        pl._unreserve([r])
        pl._commit(r, *final[r], boxes[r], pos)
    return {st: [(r, *final[r]) for r in parts[st]] for st in stages}

def build(net_path: Path = NET_PATH, contract_path: Path = CONTRACT_PATH):
    seed_uuids("breakout")      # the same sources give the same uuids (task R1b)
    contract = json.loads(contract_path.read_text())
    assert_netlist_is_the_contracts(net_path, contract)
    comps, pin_nets = load_netlist(net_path)
    domains = chk.derive_domains(contract)
    assert not domains["undeclared_multi"] and not domains["undecided"], domains
    pl = Placer(comps, pin_nets, domains)

    # the barrier bands and the split gap take no reference text
    for _name, rect, _t in chk.BANDS:
        pl.no_label.append((rect[0] - KEEPOUT_MARGIN_MM, rect[1] - KEEPOUT_MARGIN_MM,
                            rect[2] + KEEPOUT_MARGIN_MM, rect[3] + KEEPOUT_MARGIN_MM))
    pl.no_label.append(chk.SPLIT_STRIP)

    # --- pass 1: panel connectors, at their panel positions -----------------
    # The panel decides these positions (M-2, floorplan §R.2), so between two of them only
    # an overlap is refused, not the search's courtyard gap: rev B's J2 and J19 courtyards
    # are 0.07 mm apart at their table positions (their allotments meet at x = 261.7).
    for ref in list(FRONT_CENTRES) + list(BACK_CENTRES):
        pl.fixed(ref, *panel_anchor(ref, comps[ref]["lib_id"]), gap=0.0)
    # --- pass 2: straddlers, ICs and board connectors -----------------------
    for ref, (x, y, rot) in ANCHORS.items():
        assert ref in comps, f"{ref} is anchored and is not in the netlist"
        pl.fixed(ref, x, y, rot, label=ANCHOR_LABEL.get(ref))
    for ref, (x, y) in CM5_HOLES.items():
        pl.fixed(ref, x, y, 0, lib_id=CM5_HOLE_FOOTPRINT)
    for ref, (x, y) in chk.MOUNTING_HOLES.items():
        pl.hole(ref, x, y, BOARD_HOLE_FOOTPRINT, None)
    for ref, (x, y) in chk.FIDUCIALS.items():
        pl.fiducial(ref, x, y, FIDUCIAL_FOOTPRINT)
    # the footprints the pairs' and J4's anchors were derived from are the netlist's
    for ref in ("U8", "U70", "U9", "U71", "U11", "U73"):
        assert comps[ref]["lib_id"] == PAIR_FOOTPRINT, (ref, comps[ref]["lib_id"])
    assert comps["J4"]["lib_id"] == J4_FOOTPRINT, comps["J4"]["lib_id"]
    # ruling 79: J4's pads where the table puts them
    j4 = [pt for ps in pl.pads["J4"].values() for pt in ps]
    assert (round(sum(p[0] for p in j4) / len(j4), 3),
            round(sum(p[1] for p in j4) / len(j4), 3)) == chk.J4_PAD_CENTRE, j4
    # every anchor that is not a straddler, a tie or a panel connector is in its region
    for ref in ANCHORS:
        if ref in chk.STRADDLERS or ref == chk.TIE_ON_SPLIT:
            continue
        home = domains["home"][ref]
        assert any(chk.box_in_box(pl.boxes[ref], r) for r in ALLOWED[home]), (
            f"anchor {ref} at {pl.at[ref]} is not inside the {home} region's allowed area "
            f"{ALLOWED[home]} (courtyard {pl.boxes[ref]})"
        )
    pl.label_anchors()
    for _text, (tx, ty), size in BARRIER_TEXT + PORT_LABELS:
        w = len(_text) * size + 1.0
        box = (tx - w / 2, ty - size, tx + w / 2, ty + size)
        hit = pl._hit(box, 0.0, courtyard=False)
        assert hit is None, f"silk text {_text!r} lands on {hit}"
        pl._reserve(box, "silk text")
    # the lockup's clear space and caption on the back take no part (test_silk_art)
    hit = pl._hit(lockup_reserve(), 0.0, courtyard=False)
    assert hit is None, f"the lockup's clear space lands on {hit}"
    pl._reserve(lockup_reserve(), "lockup")

    # ruling 108: the LED resistors of U56-U59 each on its anode's pin
    for ref, (opto, pin) in LED_RESISTORS.items():
        assert pin_nets[ref]["2"] == pin_nets[opto][str(pin)], (ref, opto, pin)
    # --- pass 3: everything else, beside what it serves ---------------------
    # In the order of their references, as before, with the pairs' via columns reserved
    # first, and the capacitors placed before the pair band is reserved (ruling 108): each
    # pair keeps its bypass capacitors beside it, and no other part lands on the copper its
    # K-33 construction, joins and LED branches need.
    for ref, box in zip(VIA_COLUMN_PAIRS, via_columns(pl)):
        hit = [r for r, b in pl.boxes.items() if r != ref and chk.boxes_overlap(b, box)]
        assert not hit, f"{ref}'s via column {box} lands on {hit}"
        pl._reserve(box, f"{ref}'s via column")
    for ref, box in zip(EXIT_STRIP_PAIRS, exit_strips(pl)):
        hit = [r for r, b in pl.boxes.items() if r != ref and chk.boxes_overlap(b, box)]
        assert not hit, f"{ref}'s exit strip {box} lands on {hit}"
        pl._reserve(box, f"{ref}'s exit strip")
    todo = sorted((r for r in comps if r not in pl.at), key=_natural_key)
    left = _pass3(pl, [r for r in todo if r.startswith("C") and r not in PAIR_LATE_CAPS],
                  partial=True)
    band = pair_band(pl)
    hit = [r for r, b in pl.boxes.items() if chk.boxes_overlap(b, band)
           and r not in ANCHORS and not r.startswith("C")]
    assert not hit, f"the pair band {band} lands on {hit}"
    pl._reserve(band, "the pair band")
    _pass3(pl, left + [r for r in todo if not r.startswith("C") or r in PAIR_LATE_CAPS])
    # rulings 110 and 111: the repeated, ordered groups in the order of the pins they serve,
    # and the input chains as rows
    order_groups(pl)
    place_chain(pl)

    # --- the board ----------------------------------------------------------
    b = Board(project="breakout", width=BOARD_W, height=BOARD_H,
              sch_filename="breakout.kicad_sch", copper_layers=len(COPPER_LAYERS), stackup=STACKUP,
              silk_stroke_min=SILK_STROKE_MIN_MM)
    b.edge_rect(0, 0, BOARD_W, BOARD_H)
    sections = slot_sections(pl)
    m = KEEPOUT_MARGIN_MM
    for name, (axis, line) in SLOTS.items():
        b.edge_poly(slot_profile(sections[name], line, axis))
        b.keepout_poly(slot_profile(sections[name], line, axis, grow=m),
                       f"{name}_slot_keepout", layers=COPPER_LAYERS)
    for name, rect, tracks_ok in chk.BANDS:
        b.keepout_poly([(rect[0], rect[1]), (rect[2], rect[1]), (rect[2], rect[3]),
                        (rect[0], rect[3])], name, layers=COPPER_LAYERS, tracks=tracks_ok)
    s = chk.SPLIT_STRIP
    b.keepout_poly([(s[0], s[1]), (s[2], s[1]), (s[2], s[3]), (s[0], s[3])],
                   "agnd_dgnd_gap", layers=INNER_LAYERS)
    for ref, (x, y) in chk.MOUNTING_HOLES.items():
        b.keepout_poly(hole_keepout(x, y), f"mh_{ref}", layers=COPPER_LAYERS)

    # The IO Board is over the board, not on it: its outline is a drawing (floorplan §6.3).
    b.drawing_rect(*CM5_SHADOW, layer="Cmts.User")
    b.silk_text("CM5 IO Board above (160 x 90), port edge at the back panel; "
                "floorplan.md 6.3", 80.0, 86.0, size=1.5, layer="Cmts.User")
    for _text, (tx, ty), size in BARRIER_TEXT:
        b.silk_text(_text, tx, ty, size=size)

    for ref in sorted(pl.at, key=_natural_key):
        x, y, rot = pl.at[ref]
        if ref in CM5_HOLES:
            b.place(*CM5_HOLE_FOOTPRINT.split(":", 1), ref, "M2.5 standoff, CM5 IO Board",
                    x, y, rot=rot, ref_at=pl.label_at[ref], ref_angle=0, board_only=True)
            continue
        if ref in chk.MOUNTING_HOLES:
            b.place(*BOARD_HOLE_FOOTPRINT.split(":", 1), ref, "M3 mounting hole, unplated (M-16)",
                    x, y, rot=rot, ref_at=pl.label_at[ref], ref_angle=0, board_only=True)
            continue
        if ref in chk.FIDUCIALS:
            b.place(*FIDUCIAL_FOOTPRINT.split(":", 1), ref, "Fiducial (ruling 82)",
                    x, y, rot=rot, ref_at=pl.label_at[ref], ref_angle=0, board_only=True)
            continue
        c = comps[ref]
        lib, mod = c["lib_id"].split(":", 1)
        b.place(lib, mod, ref, c["value"], x, y, rot=rot, pad_nets=pin_nets[ref],
                ref_at=pl.label_at[ref], ref_angle=0, sch_path=c["path"],
                sheetname=f"/{c['sheet']}/", sheetfile=c["sheetfile"], dnp=c["dnp"])
    # after the footprints, so that their seeded uuids are unchanged
    for _text, (tx, ty), size in PORT_LABELS:
        b.silk_text(_text, tx, ty, size=size)
    # the lab's mark and the board's name on the back, last, so no earlier uuid moves
    b.silk_shapes(lockup_shapes(), "B.SilkS")
    cx, cy = caption_at()
    b.silk_text(CAPTION, cx, cy, size=CAPTION_SIZE, layer="B.SilkS", justify="left top")
    return b, pl, comps, pin_nets, contract


def lockup_shapes() -> list[tuple]:
    """The lockup as board shapes on the back (LOCKUP_*)."""
    art = silk_art.parse(LOCKUP_SVG.read_text(), LOCKUP_TOL_MM / LOCKUP_SCALE)
    return silk_art.board_shapes(art, LOCKUP_AT, LOCKUP_SCALE, mirror=True)


def lockup_box() -> tuple[float, float, float, float]:
    """The art box on the board (x0, y0, x1, y1), from the SVG's viewBox."""
    art = silk_art.parse(LOCKUP_SVG.read_text(), 1.0)
    x1, y0 = LOCKUP_AT
    return (x1 - art.width * LOCKUP_SCALE, y0, x1, y0 + art.height * LOCKUP_SCALE)


def lockup_reserve() -> tuple[float, float, float, float]:
    """The lockup's box, its clear space (one item diameter, 22 art units) all round and the
    caption under it, with test_silk_art's 1 mm margin: no pad may be in it."""
    x0, y0, x1, y1 = lockup_box()
    c = 22 * LOCKUP_SCALE
    return (x0 - c - 1.0, y0 - c - 1.0, x1 + c + 1.0, y1 + c + CAPTION_SIZE + 0.5 + 1.0)


def caption_at() -> tuple[float, float]:
    """The caption's anchor: its top left as seen from the back (KiCad's justify left top,
    mirrored), one clear space (22 art units) under the lockup, under the wordmark's left
    edge (art x 71)."""
    x0, y0, x1, y1 = lockup_box()
    return (round(x1 - 71 * LOCKUP_SCALE, 3), round(y1 + 22 * LOCKUP_SCALE, 3))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    out = OUT
    net_path = NET_PATH
    if "--net" in argv:
        k = argv.index("--net")
        if k + 1 >= len(argv):
            print("error: --net needs a netlist file")
            return 1
        net_path = Path(argv[k + 1]).resolve()
        del argv[k:k + 2]
    if "--out" in argv:
        k = argv.index("--out")
        if k + 1 >= len(argv):
            print("error: --out needs a directory")
            return 1
        out = Path(argv[k + 1]).resolve()
        del argv[k:k + 2]
    pcb_path = out / PCB_PATH.name
    pro_path = out / PRO_PATH.name
    dru_path = out / DRU_PATH.name
    if not net_path.exists():
        print(f"error: {net_path} does not exist. Export it with:")
        print("  kicad-cli sch export netlist --format kicadsexpr "
              "-o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch")
        return 1
    if out == OUT and PCB_PATH.exists() and "--force" not in argv:
        routed = chk.read_board(PCB_PATH.read_text())["routed"]
        if routed:
            print(f"error: {PCB_PATH} has {routed} routed items. Regenerating would "
                  f"discard them. Rebuild with hardware/gen/route_breakout.py build.")
            return 1
    b, pl, comps, pin_nets, contract = build(net_path)
    text = b.render()
    pro_text, dru_text = rules_for(contract)
    panel_nets, direct_nets = panel_side_nets(pin_nets, pl.nets)

    fails, report = chk.run_checks(text, contract, pro_text, dru_text)
    if fails:
        print(f"NOT WRITTEN: the placement fails its own check ({len(fails)} problems)")
        for f in fails[:60]:
            print("  " + f)
        return 1

    out.mkdir(parents=True, exist_ok=True)
    pcb_path.write_text(text)
    pro_path.write_text(pro_text)
    dru_path.write_text(dru_text)
    print(f"wrote {pcb_path} ({pcb_path.stat().st_size} bytes)")
    print(f"{len(b.net_codes) - 1} nets, {len(b.footprints_text)} footprints placed "
          f"({len(FRONT_CENTRES) + len(BACK_CENTRES)} panel connectors, "
          f"{len(ANCHORS)} anchors, {len(pl.owner_log)} beside the part they serve, "
          f"{len(CM5_HOLES)} IO Board standoff holes, {len(chk.MOUNTING_HOLES)} mounting holes, "
          f"{len(chk.FIDUCIALS)} fiducials)")
    print(f"parts per region: {report['parts_per_region']}; "
          f"straddlers: {report['straddlers']}; pads on the wrong side: "
          f"{report['pads_on_wrong_side']}")
    print(f"wrote {pro_path.name} (net classes) and {dru_path.name} (minimum widths, N-12, N-13, N-16, S-5)")
    print(f"N-13 covers {len(panel_nets)} nets; {len(direct_nets)} of them reach a panel "
          f"connector with no series resistor")
    if "--plan" in argv:
        print("  no series resistor: " + ", ".join(direct_nets))
        for ref in sorted(pl.owner_log, key=_natural_key):
            x, y, rot = pl.at[ref]
            o = pl.owner_log[ref][0]
            ob = pl.boxes[o]
            d = math.hypot(x - (ob[0] + ob[2]) / 2, y - (ob[1] + ob[3]) / 2)
            print(f"  {ref:6} {comps[ref]['value'][:12]:12} -> {','.join(pl.owner_log[ref]):10} "
                  f"at ({x:7.2f},{y:7.2f}) rot {rot:3}  {d:5.1f} mm from its centre")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
