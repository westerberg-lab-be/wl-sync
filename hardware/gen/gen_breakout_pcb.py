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
    BAND_MM, BOARD_H, BOARD_W, COPPER_LAYERS, INTAN_LINE_Y, INTAN_X0,
    INNER_LAYERS, INTAN_X1, KEEPOUT_MARGIN_MM, NI_Y1, NI_X0, NI_X1, SLOT_C162_MM, SLOT_MM,
    SLOT_OPTO_MM, SPLIT_GAP_MM,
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
# 1. Panel parts. Each part's side, its centre along that side and its layer:
#    check_breakout_placement.PANEL, which is floorplan.md §S.1's table (one source for both).
#    Recorded in placement.md §7, "Rev B fiber anchors (task 9)".
# ===========================================================================
BNC_PITCH = chk.BNC_PITCH_MM

PANEL_CENTRES: dict[str, float] = {r: c for r, (_s, c, _l) in chk.PANEL.items()}
# the underside parts (ruling 164 (a)): the four MDR68s, written as pcbnew's Flip stores them
BACK_REFS: frozenset = frozenset(r for r, (_s, _c, lay) in chk.PANEL.items() if lay == "B")

# Where each connector family's footprint origin is, relative to its body. Read from the
# footprints themselves (the two custom ones are generated from datasheet-params.toml).
BNC_ORIGIN_TO_FACE = chk.BNC_PAD1_TO_BODY_FACE_MM   # pad 1 to the body's front face, 14.45
MDR_ORIGIN_TO_CENTRE = 20.955  # the footprint's x = 0 (contacts 34 and 68) to the middle of
                               # the 34-wide mating row: 16.5 x 1.27
DSUB_ORIGIN_TO_CENTRE = 24.93  # pin 1 to the midpoint of the shell holes: (-6.82 + 56.68) / 2
# pin 1's row to the PCB edge: 1.42 + 11.64 = 13.06, by Wurth 618037231421's EDGE OF PCB line
# (ruling 156, R38; the check's constants read datasheet-params.toml).
DSUB_ORIGIN_TO_EDGE = round(chk.DSUB_SHELL_TO_EDGE_MM + chk.DSUB_SHELL_TO_ROW1_MM, 3)
# Depth per family, from the manufacturers' drawings: the check's constants, where the
# reasoning is. The MDR68's y = 0 is the PCB edge by its drawing; the BNC's body face is
# put on the edge, which is inferred from its drawing.
BNC_BEYOND = chk.BNC_BODY_FACE_BEYOND_EDGE_MM
VL_PAD1_TO_AXIS = 3.81         # a Versatile Link's port axis, midway along its four-pin row
# Each side's turn from the rack's frame (place_point's rotation): the rack-frame placement
# of a part, turned about its edge point, is its placement on that side.
SIDE_TURN = {"rack": 0, "rack-end": 270, "booth": 180, "pi": 90}


def _edge_point(side: str, c: float) -> tuple[float, float]:
    axis, line, _n = chk.SIDES[side]
    return (c, line) if axis == "y" else (line, c)


def panel_anchor(ref: str, lib_id: str) -> tuple[float, float, int, bool]:
    """(x, y, rot, on the underside) of a panel part's footprint origin. Worked out on the rack
    (edge y = 0, inward +y), then turned to the part's own side about its edge point."""
    side, c, layer = chk.PANEL[ref]
    back = layer == "B"
    if lib_id.endswith("BNC_Dual_RA_Isolated"):
        assert not back, ref
        rot, dx, dy = 0, 0.0, round(BNC_ORIGIN_TO_FACE - BNC_BEYOND, 3)
    elif lib_id.endswith("MDR68_Male_RightAngle"):
        # On the underside the stored local y is mirrored, so the half turn keeps the body on
        # the board and puts contact 1 at the left, seen from the top (check 3's handedness).
        rot, dx, dy = (180, MDR_ORIGIN_TO_CENTRE, 0.0) if back else (0, -MDR_ORIGIN_TO_CENTRE, 0.0)
    elif "DSUB-37" in lib_id:
        assert not back, ref
        rot, dx, dy = 180, DSUB_ORIGIN_TO_CENTRE, DSUB_ORIGIN_TO_EDGE
    elif "HFBR_ST" in lib_id:
        # local +x (from pin column A toward the port) outward; the axis is local y = 0
        assert not back, ref
        rot, dx, dy = 90, 0.0, chk.ST_COLUMN_A_TO_EDGE_MM
    elif "AFBR-16" in lib_id:
        # local +x (from the pin row to the housing pins) outward; pad 1 is VL_PAD1_TO_AXIS
        # before the axis, so the pin row runs toward the rack-end (ruling 179 (d))
        assert not back, ref
        rot, dx, dy = 90, -VL_PAD1_TO_AXIS, chk.VL_PIN_ROW_TO_EDGE_MM
    else:
        raise AssertionError(f"{ref}: no panel rule for {lib_id}")
    turn = SIDE_TURN[side]
    ox, oy = place_point(0.0, 0.0, turn, dx, dy)
    ex, ey = _edge_point(side, c)
    return (round(ex + ox, 3), round(ey + oy, 3), (rot + turn) % 360, back)


# ===========================================================================
# Footprint geometry, read from the libraries.
# ===========================================================================
_PADHEAD_RE = re.compile(r'^\(pad\s+"([^"]*)"\s+(\S+)\s+(\S+)')
_SIZE_RE = re.compile(r'\(size\s+(-?[\d.]+)\s+(-?[\d.]+)\)')
_GEOM: dict[str, dict] = {}


def geom(lib_id: str) -> dict:
    """{'pads': [(num, lx, ly, w, h)], 'box': local keep-clear box, 'tht': pad numbers with a
    drill} for a library footprint. The box is the courtyard; a footprint that draws none (the
    net tie) gets its pads' extent plus the courtyard gap, so nothing is placed on its copper."""
    if lib_id not in _GEOM:
        lib, mod = lib_id.split(":", 1)
        pads = []
        tht = []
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
            if "thru_hole" in m.group(2):
                tht.append(len(pads))
            pads.append((m.group(1), lx, ly, w, h))
        box = footprint_courtyard_bbox(lib, mod)
        if box is None:
            box = (min(p[1] - p[3] / 2 for p in pads) - COURTYARD_GAP_MM,
                   min(p[2] - p[4] / 2 for p in pads) - COURTYARD_GAP_MM,
                   max(p[1] + p[3] / 2 for p in pads) + COURTYARD_GAP_MM,
                   max(p[2] + p[4] / 2 for p in pads) + COURTYARD_GAP_MM)
        _GEOM[lib_id] = {"pads": pads, "box": box, "tht": tht}
    return _GEOM[lib_id]


def placed_box(lib_id: str, x: float, y: float, rot: int,
               back: bool = False) -> tuple[float, float, float, float]:
    """The courtyard's box on the board. On the underside the local y is mirrored first, as
    Board.place(layer="B.Cu") stores it."""
    b = geom(lib_id)["box"]
    if back:
        b = (b[0], -b[3], b[2], -b[1])
    pts = [place_point(x, y, rot, cx, cy) for cx in (b[0], b[2]) for cy in (b[1], b[3])]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


def placed_pads(lib_id: str, x: float, y: float, rot: int,
                back: bool = False) -> dict[str, list[tuple[float, float, float, float]]]:
    """{pad number: [(x, y, half_w, half_h), ...]} in board coordinates."""
    out: dict[str, list] = {}
    for num, lx, ly, w, h in geom(lib_id)["pads"]:
        px, py = place_point(x, y, rot, lx, -ly if back else ly)
        if rot % 180 == 90:
            w, h = h, w
        out.setdefault(num, []).append((px, py, w / 2, h / 2))
    return out


def placed_tht(lib_id: str, x: float, y: float, rot: int, back: bool = False):
    """The boxes of a footprint's drilled pads on the board: what of an underside part comes up
    through the top (ruling 164 (a))."""
    g = geom(lib_id)
    out = []
    for k in g["tht"]:
        _num, lx, ly, w, h = g["pads"][k]
        px, py = place_point(x, y, rot, lx, -ly if back else ly)
        if rot % 180 == 90:
            w, h = h, w
        out.append((px - w / 2, py - h / 2, px + w / 2, py + h / 2))
    return out


# ===========================================================================
# 2. Anchors: straddlers, ICs, board connectors. ref -> (x, y, rot), board frame.
#    Rev B fiber (task 9, 2026-12-19): each group's reason is in placement.md §7, "Rev B fiber
#    anchors (task 9)", floorplan.md §S and rulings 163 to 179. Where a group keeps rev B's
#    arrangement round the part it serves, it is written relative to that part and turned
#    with it (_turn), so that the arrangement moves as a whole.
# ===========================================================================
ANCHORS: dict[str, tuple[float, float, int]] = {}
# Reference text for an anchor that has no free space above, below or beside it.
# ref -> (x, y) of the text's centre.
ANCHOR_LABEL: dict[str, tuple[float, float]] = {}


def _turn(pivot_old, pivot_new, quarter: int, x: float, y: float, rot: int = 0):
    """(x, y, rot) of rev B's arrangement about `pivot_old`, turned `quarter` x 90 degrees
    (place_point's sense) and set down about `pivot_new`: a rigid move, so every relative
    position and every part's own pin order are kept."""
    dx, dy = x - pivot_old[0], y - pivot_old[1]
    tx, ty = place_point(0.0, 0.0, 90 * quarter, dx, dy)
    return (round(pivot_new[0] + tx, 3), round(pivot_new[1] + ty, 3), (rot + 90 * quarter) % 360)


# -- NI barrier, side line x = NI_X0 (ruling 165 (b)). B-10: long axis along the line, pins
#    1-8 on the DGND side, which at this line is -x, so rot 0. One slot under all six (B-2c,
#    B-5), rev B's 12.0 mm pitch from y = 16. Rev B's arrangement turned a half turn about the
#    line (its NI side was -x): the order along the line reverses with it, so U60, the barcode
#    opto, is nearest the rack edge and J45 (K-4), and every event link from the pairs keeps
#    its order (ruling 117; check 8).
NI_OPTO_Y = {"U60": 16.0, "U61": 28.0, "U59": 40.0, "U58": 52.0, "U57": 64.0, "U56": 76.0}
for _ref, _y in NI_OPTO_Y.items():
    ANCHORS[_ref] = (NI_X0, _y, 0)
# -- NI barrier, back line y = NI_Y1. U62 (DNP, B-22): the slot passes between pin 2 and
#    pin 4, 5.08 mm apart, so its origin (pin 1) is 5.08 mm on the DGND side of the line,
#    which at this line is +y; rot 180 runs its pin row across the line. x = 180, the line's
#    middle, away from both corners (ruling 165 (b)).
ANCHORS["U62"] = (180.0, NI_Y1 + 5.08, 180)
# K-35 (fix round 1): U60's barcode supply pair, pins 15 (NI_5V) and 16 (NI_GND), has its
#    100 nF with both pads within 5.0 mm of them. Placed by pass 3 it stood 6.1/6.2 mm off,
#    J45's body and U60's own resistors taking the near ground; here, between U60's pin row
#    and R161, under R157 and over R155, pad 1 is 2.3 mm from pin 15 and pad 2 4.2 mm from
#    pin 16. Its text goes between it and R157, whose own text moves beside R157 to make room.
#    Task 11 (2026-12-20, the user's decision; ruling 181 (i) amended): 0.8 mm further north,
#    at y 12.7. At y 13.5 its pad 1 stood 0.775 mm beyond U60 pin 14's outer end, and N-13
#    (0.6 mm round EVT_STROBE_NI) left that pin no way out and J2 no via site on its line.
#    Now J2's via there is 0.625 mm from pad 1 and a track along the pin's line 0.825 mm.
ANCHORS["C131"] = (150.45, 12.7, 0)
# Task 11a: check 10 now measures the connector's own capacitors. J45 is on B.Cu, so its
# courtyard holds no top-side part; pass 3 had C134 (100 nF, NI_5V at pin 14) 5.59 mm from the
# pin, over the 5.0 mm bound. 0.9 mm north, against TP11's courtyard, it is 4.69 mm.
ANCHORS["C134"] = (173.75, 13.6, 180)
ANCHOR_LABEL["C131"] = (150.7, 14.35)   # task 11: below it, over U60 pin 14's escape (C131 moved north)

# -- Intan barrier, the DGND-facing side x = SPLIT_X, y 0 to 70 (ruling 165 (c)): from the
#    rack edge U65 (below J59's courtyard), U63, C162, U2. Each puts its DGND pins (pins 1-8;
#    C162's pad 1; U63's pins 1-2; U2's pins 1 and 3) at -x.
ANCHORS["U65"] = (SPLIT_X, 21.7, 0)
# K-35 (fix round 1): U65's one supply pair, pins 12 (ISO_5V) and 9 (INTAN_GND), 3.8 mm
#    apart; C142 across from them, rot 270 so pad 1 faces pin 12: pad 1 2.9 mm from pin 12,
#    pad 2 3.4 mm from pin 9, and C137 below it where pass 3 put it. Pass 3 aimed C142 at pin
#    12 only (ground is a plane) and left pad 2 8.0 mm from pin 9.
ANCHORS["C142"] = (237.3, 22.7, 270)
# Ruling 181 (l) (task 10 fix round 3): U63's two output capacitors are measured on both pads,
#    ISO_5V's against pin 4 and ISO_5V_RTN's against pin 6. Only one row, between U63's
#    courtyard (y 27.5) and C142, east of U65, puts both pads of a capacitor within 5.0 mm of
#    the two pins, and it holds one: C137, the 100 nF, pads 4.3 / 4.0 mm. C138, the 10 uF, goes
#    on end beside it, pads 7.0 / 6.8 mm, held to its own bound (DECOUPLE_EXEMPT); below U63 it
#    would be 7.2 at the least and take the place U2's C16 needs. C142 moves 0.8 mm north so
#    that C137's text fits between them, and its own text goes above it.
ANCHORS["C137"] = (237.5, 26.5, 0)
ANCHOR_LABEL["C137"] = (237.5, 25.0)
ANCHORS["C138"] = (240.5, 24.95, 90)
ANCHOR_LABEL["C138"] = (241.7, 21.0)
ANCHOR_LABEL["C142"] = (237.55, 19.9)
ANCHORS["U63"] = (SPLIT_X - 5.08, 30.25, 0)     # the line midway between pins 2 and 4
ANCHORS["C162"] = (SPLIT_X, 37.6, 0)            # B-13: beside U63
ANCHORS["U2"] = (SPLIT_X - 3.81, 49.28, 90)     # midway between its two pin columns
ANCHOR_LABEL["C162"] = (SPLIT_X - 5.0, 37.6)    # on the DGND side, between U63 and U2

# -- the Intan-side INA105s (B-17, ruling 83): wholly on the island, pins 1-4 facing the back
#    line y = INTAN_LINE_Y (the AGND-facing segment, ruling 165 (c)), away from both corners.
#    Their inputs A_PD1_NI_BUF / A_PD2_NI_BUF and AGND sense traces cross there.
ANCHORS["U39"] = (262.0, INTAN_LINE_Y - 6.0, 90)
ANCHORS["U41"] = (271.0, INTAN_LINE_Y - 6.0, 90)

# -- Intan island supply (P-4, P-5): rev B's pi filters, LDOs and U3's output capacitors,
#    written relative to U2 and the line there, turned a quarter (rev B's line ran along x with
#    the island at +y; this one runs along y with the island at +x).
_REVB_U2 = (145.5, 70.0)      # rev B's U2 x and its line y: the pivot
_INTAN_PIVOT = (SPLIT_X, ANCHORS["U2"][1])


def _intan(x, y, rot=0):
    return _turn(_REVB_U2, _INTAN_PIVOT, 1, x, y, rot)


for _y, _c_raw, _fb, _c_filt, _ldo, _lrot in ((70.0 + 18.5, "C10", "FB1", "C11", "U3", 0),
                                              (70.0 + 27.0, "C16", "FB2", "C17", "U4", 180)):
    ANCHORS[_c_raw] = _intan(145.5 + 7.5, _y)
    ANCHORS[_fb] = _intan(145.5 + 2.8, _y)
    ANCHORS[_c_filt] = _intan(145.5 - 1.9, _y)
    ANCHORS[_ldo] = _intan(145.5 - 8.5, _y, _lrot)   # U4 turned so VIN faces C17 (P-5, ruling 89)
# Ruling 181 (l) (task 10 fix round 3): C10 and C16 are U2's +-15 V output capacitors, the pi
#   filters' first element (P-4: U2 -> C10 -> FB1, U2 -> C16 -> FB2), held to 5.0 mm as U2's
#   (its switching loop, G-6). At rev A's offsets they stood 9.7 and 23.2 mm from pins 5 and 4.
#   Each now stands in the strip between U63's courtyard and U2's, over its pin, rail pad 3.3 mm
#   from it, text above it; FB1 and FB2 stay where P-4's rows put them.
ANCHORS["C16"] = (237.06, 38.41, 0)
ANCHOR_LABEL["C16"] = (237.06, 36.36)
ANCHORS["C10"] = (241.84, 38.41, 0)
ANCHOR_LABEL["C10"] = (241.84, 36.36)
# U3's output capacitors (placement.md §7, "U3/U4 output capacitors moved by task R6"): rev B's
# offsets from U3, turned with it.
_U3 = ANCHORS["U3"]
for _ref, (_dx, _dy, _rot, _ldx, _ldy) in {
    # ruling 181 (l) (task 10 fix round 3): the 100 nF (C15) where the 10 uF was, over pin 1
    # (OUT), rail pad 2.2 mm from it (was 6.0); the 10 uF east of it, 4.5 mm (bound 10)
    "C15": (-0.85, -3.1, 0, -0.85, -7.85),
    "C14": (2.72, -3.1, 0, 5.67, -3.1),
    "R1": (-4.0, -6.1, 90, -5.8, -4.5),
    "C12": (2.25, 3.5, 270, 4.68, 3.5),
    "C13": (-4.25, -0.75, 90, -4.25, -3.03),
}.items():
    ANCHORS[_ref] = _turn((0.0, 0.0), _U3[:2], 1, _dx, _dy, _rot)
# G-6: NT4 at U63's secondary pins, rev B's offset from U63 in U63's own frame
ANCHORS["NT4"] = _turn((0.0, 0.0), ANCHORS["U63"][:2], 1, 2.5, 17.58, 0)
# P-15: TP5, TP7, TP6 together on the island, beyond the supply rows. [engineering judgment]
for _ref, _x in (("TP5", 270.0), ("TP7", 275.0), ("TP6", 280.0)):
    ANCHORS[_ref] = (_x, 40.0, 0)
# U75 (SN74AHCT540): between U65, whose RHS_STIM input and stim trigger it buffers, and
# J46/J50, whose ports they are. [engineering judgment]
ANCHORS["U75"] = (256.0, 24.0, 0)

# -- the star (ruling 166 (a), each within its +/-10 mm; G-1, G-2, G-5, G-15, P-1). NT1 on the
#    split at the top of its AGND/DGND length; J1 on the AGND side (its two ground pins are
#    AGND, G-15); NT2, NT3 and J56 on the DGND side. The protection chain as rev B arranged it
#    (P-2): the +/-12 V parts on the AGND side by J1, the +5 V and fan parts on the DGND side
#    (G-14, G-24, ruling 175 (e)).
ANCHORS["NT1"] = (SPLIT_X, 82.0, 180)     # pad 1 (AGND) at +x, pad 2 (DGND) at -x
ANCHORS["J1"] = (238.0, 82.0, 0)          # pins 1-5 down y: P12_RAW, N12_RAW, P5_RAW, AGND, AGND
ANCHORS["NT2"] = (224.5, 84.0, 0)         # G-4: beside NT1
ANCHORS["NT3"] = (224.5, 87.0, 0)         # G-5: at the star
ANCHORS["J56"] = (216.0, 98.0, 0)         # G-5: the ground post's lug, DGND
ANCHORS["F1"] = (243.0, 82.0, 0)          # FAN_12V_RAW from P12_RAW, AGND (G-24)
ANCHORS["F2"] = (243.0, 85.5, 0)
ANCHORS["F3"] = (243.0, 89.0, 0)
ANCHORS["D1"] = (253.0, 85.5, 0)
ANCHORS["D2"] = (253.0, 90.0, 0)
ANCHORS["F4"] = (228.5, 93.5, 90)         # P5_RAW -> P5_FUSED, DGND (ruling 175 (e))
ANCHORS["F6"] = (225.0, 93.5, 90)         # P5_RAW -> P5_FIB_FUSED, DGND
ANCHORS["Q10"] = (226.0, 104.5, 270)      # P5_FUSED -> +5V
ANCHORS["Q9"] = (226.0, 117.0, 270)       # P5_FIB_FUSED -> +5V_FIB (ruling 161)
ANCHORS["D44"] = (221.0, 79.0, 0)         # FAN_12V_RAW -> FAN_12V, DGND (G-24)
ANCHORS["U1"] = (216.0, 118.0, 0)         # P-13: +5V -> +3V3
# P-14, ruling 172 (c): the two fan headers in DGND under the IO Board's outline, centres
# x <= 130 and y <= 60, so that K-17's 150 mm floor to U23/U77 holds.
ANCHORS["J52"] = (40.0, 50.0, 90)
ANCHORS["J53"] = (40.0, 55.0, 90)

# -- the corridor's AGND side (ruling 172 (b), floorplan §S.3: x 236 to 250, y 74 to 126):
#    the comparators, the DAC for their thresholds and the ACC clamp. [engineering judgment]
ANCHORS["U54"] = (242.0, 104.0, 0)
ANCHORS["U55"] = (242.0, 116.0, 0)
ANCHORS["U91"] = (252.0, 110.0, 0)
ANCHORS["U87"] = (252.0, 119.0, 0)

# -- the straddler slot on x = SPLIT_X (rulings 166 (d), 175 (c), 178 (f); 179 (b), (c)): U82
#    first, then U80, U81, U116. No slot is cut under them: their pins are split by the line
#    itself (STRADDLERS), and the split's gap is on the inner layers only (G-9).
#    U82, the PCM1808 (TSSOP-14): rot 270 puts pins 1-7 at +y and the line between pin 4/11's
#    column (local y 0) and pin 3/12's (+0.65): pins 1-3 and 12-14 at +x (AGND), 4-11 at -x
#    (DGND). Ruling 179 (c).
#    The DAC81404s (VQFN-32, 5 x 5): rot 270 puts pins 9-16 at -x (DGND) and every other pad
#    at +x of the line: the bottom row's pads end 0.06 mm short of it, the side rows' first
#    pads 0.065 mm past it. Ruling 179 (b).
ANCHORS["U82"] = (SPLIT_X - 0.325, 134.0, 270)
# U82's three 100 nF in a row against its pins 1-4 edge (y 131.1), the rail pad toward the
# pin (ruling 179 (m)): VDD's (C212, +3V3_FIB) on DGND, VCC's (C210, +5V_FIB) and VREF's
# (C208) on AGND. Pass 3 had them 4 to 7 mm off, behind the parts it placed first.
ANCHORS["C212"] = (SPLIT_X - 1.75, 128.4, 90)
ANCHORS["C210"] = (SPLIT_X + 1.75, 128.4, 90)
ANCHORS["C208"] = (SPLIT_X + 3.75, 128.4, 90)
ANCHOR_LABEL.update({"C212": (229.6, 126.2), "C210": (234.6, 126.2), "C208": (238.3, 128.4)})
for _ref, _y in (("U80", 147.0), ("U81", 160.0), ("U116", 173.0)):
    ANCHORS[_ref] = (SPLIT_X + 1.94, _y, 270)
# Each DAC's DVDD 100 nF (task 9 fix round 2, ruling 179 (b)) returns to AGND, the pin's own
# ground, as U82's VCC does: on the package's AGND side beside pins 30 (DVDD, its pad 1, to
# the north) and 29 (AGND, its pad 2, to the south), 0.25 mm off the DAC's courtyard.
for _ref, _dac in (("C192", "U80"), ("C197", "U81"), ("C269", "U116")):
    ANCHORS[_ref] = (SPLIT_X + 6.05, ANCHORS[_dac][1] - 0.5, 270)

# -- the hub chain beside the slot, AGND (ruling 172 (a), 178 (f)): x 236 to 268, y 130 to
#    172. The gates (TMUX6234) beside their DACs, the Sallen-Keys behind them; U119 (the lever's
#    and the button's followers) at the chain's top, where J45's trio starts.
ANCHORS["U88"] = (247.0, 147.0, 0)     # U80's gate
ANCHORS["U89"] = (247.0, 160.0, 0)     # U81's gate
ANCHORS["U117"] = (247.0, 173.0, 0)    # U116's gate
ANCHORS["U83"] = (260.0, 147.0, 0)
ANCHORS["U115"] = (260.0, 160.0, 0)
ANCHORS["U118"] = (260.0, 173.0, 0)
ANCHORS["U119"] = (250.0, 133.0, 0)
# -- the mic filters (K-17, X-10, ruling 172 (c)): centres x 270 to 300, y 145 to 175.
ANCHORS["U23"] = (282.0, 150.0, 0)
ANCHORS["U77"] = (282.0, 165.0, 0)

# -- the NI and camera buffers (ruling 172 (d)): U31-U34 in the strip x 288.5 to 307, y 4 to
#    68, between the Intan island's band and J36's tail field; U37 left of J58; U35 and U36
#    beside J2.
for _i, _ref in enumerate(("U31", "U32", "U33", "U34")):
    ANCHORS[_ref] = (297.0, 12.0 + 14.0 * _i, 0)
ANCHORS["U37"] = (296.0, 80.0, 0)
ANCHORS["U35"] = (297.0, 102.0, 0)
ANCHORS["U36"] = (297.0, 124.0, 0)

# -- the ACCES receivers behind J19 (ruling 172 (d): x 240 to 302, y 175 to 235), below the
#    mic filters' box: the eye channels, the photodiodes', the accelerometer's and the misc
#    channels', each row nearest the buffer it feeds. [engineering judgment]
for _row, _refs in enumerate((("U16", "U17", "U18", "U19"), ("U20", "U21", "U24", "U25"),
                              ("U26", "U27", "U29", "U30"))):
    for _col, _ref in enumerate(_refs):
        ANCHORS[_ref] = (250.0 + 13.0 * _col, 186.0 + 13.0 * _row, 0)
# K-23: each misc channel's divide header beside its difference amplifier
ANCHORS["J30"] = (274.0, 222.0, 0)
ANCHORS["J32"] = (286.0, 222.0, 0)

# -- task-PC digital (G-23): the input buffers U5-U7 south of J3, the clamp chain between
#    (place_chain, ruling 111), and the four LED-driver pairs between the chain and the NI
#    line. [engineering judgment]
ANCHORS["U5"] = (84.0, 58.0, 270)
ANCHORS["U6"] = (101.0, 58.0, 270)
ANCHORS["U7"] = (116.0, 58.0, 270)
# The place_chain series row's centre along x: J3's tail field less the BNC bodies' and the
# LED column's ends (ruling 179 (e)).
CHAIN_ROW_X = 106.75
# K-33: each LED-driver pair side by side, U_a nearest the NI line, its outputs (pins 11-18)
# facing it, rot 0. Rev B's re-spaced stack (ruling 108) turned a half turn with the
# optocouplers, so north to south U10, U11, U9, U8: every event link (ruling 117) then runs
# between two columns in the same order, and none crosses (check 8).
PAIR_X_A = NI_X0 - 14.0
U11_TO_U73 = 9.0
PAIR_PITCH = 13.0
PAIR_TOP = 68.0
PAIRS = (("U10", "U72"), ("U11", "U73"), ("U9", "U71"), ("U8", "U70"))
for _k, (_a, _b) in enumerate(PAIRS):
    _y = PAIR_TOP + PAIR_PITCH * _k
    ANCHORS[_a] = (PAIR_X_A, _y, 0)
    ANCHORS[_b] = (PAIR_X_A - U11_TO_U73, _y, 0)
PAIR_NORTH = 6.0     # rev A: a pair's own copper reached 7.15 mm north of its pads at most
# K-33's in-body construction puts each output's first via 1.75 to 3.25 mm beyond U_a's output
# pin, on the pin's row; that column is reserved (via_columns()).
VIA_COLUMN = (3.25 + 0.3 + 0.2, 0.65)   # beyond the pin centre: the far via's edge + N-16's
VIA_COLUMN_ROWS = 0.5                   # web; to the pad's own end. And past the end rows.
VIA_COLUMN_PAIRS = ("U8", "U9", "U10", "U11")
# Ruling 116: under each pair's U_a, between its two pad columns, the exits leave south.
EXIT_BOT_DY, EXIT_TURN_PITCH, EXIT_VIA_R, PAD_HH = 0.6, 0.8, 0.3, 0.225   # s11's figures
EXIT_SOUTH = round(EXIT_BOT_DY - PAD_HH + 3 * EXIT_TURN_PITCH + EXIT_VIA_R, 3)
EXIT_STRIP_PAIRS = ("U8", "U9")
PAIR_FOOTPRINT = "Package_SO:Texas_PW0020A_TSSOP-20_4.4x6.5mm_P0.65mm"
J4_FOOTPRINT = "wl-sync:Button_Changeover_Panel_Wires"
PAIR_LATE_CAPS = ("C27",)


def _pads_extent(pads) -> tuple[float, float, float, float]:
    return (min(p[0] - p[2] for ps in pads.values() for p in ps),
            min(p[1] - p[3] for ps in pads.values() for p in ps),
            max(p[0] + p[2] for ps in pads.values() for p in ps),
            max(p[1] + p[3] for ps in pads.values() for p in ps))


def _via_column(ref, pads) -> tuple[float, float, float, float]:
    """K-33's via column beside U_a `ref` with `pads` ({num: [(x, y, hw, hh)]}): VIA_COLUMN
    beyond its output pins 11 to 18 (U11's to 19), on the side away from the part's other
    column, VIA_COLUMN_ROWS beyond the end rows."""
    pins = [pads[str(n)][0] for n in range(11, 20 if ref == "U11" else 19)]
    x = pins[0][0]
    assert all(abs(p[0] - x) < 1e-6 for p in pins), (ref, pins)
    other = pads["1"][0][0]
    s = 1.0 if x > other else -1.0
    ys = [p[1] for p in pins]
    xa, xb = x + s * VIA_COLUMN[1], x + s * VIA_COLUMN[0]
    return (round(min(xa, xb), 3), round(min(ys) - VIA_COLUMN_ROWS, 3),
            round(max(xa, xb), 3), round(max(ys) + VIA_COLUMN_ROWS, 3))


# J4's pads, the Pi panel button's wire (ruling 79, §S.1): the footprint's origin is its first
# pad's, short of J4_PAD_CENTRE by the pads' own mean offset; build() asserts the centre.
_J4_OFF = tuple(sum(q[i] for q in geom(J4_FOOTPRINT)["pads"]) / len(geom(J4_FOOTPRINT)["pads"])
                for i in (1, 2))
J4_ANCHOR = (chk.J4_PAD_CENTRE[0] - _J4_OFF[0], chk.J4_PAD_CENTRE[1] - _J4_OFF[1], 0)
ANCHORS["J4"] = J4_ANCHOR

# Ruling 108: the LED resistors (+5V to each LED's anode, pins 1, 3, 5, 7), one column by the
# NI line beside their optocouplers, each level with the anode it feeds, pad 2 (the anode)
# toward it, its reference text just above it. ref -> (opto, pin).
LED_RESISTORS: dict[str, tuple[str, int]] = {
    f"R{122 + 2 * (4 * i + k)}": (u, 1 + 2 * k)
    for i, u in enumerate(("U56", "U57", "U58", "U59")) for k in range(4)}
LED_RESISTORS.update({"R162": ("U61", 1), "R164": ("U61", 3), "R166": ("U61", 5),
                      "R168": ("U61", 7), "R156": ("U60", 3)})
LED_OPTOS = ("U56", "U57", "U58", "U59", "U61", "U60")
assert sorted(LED_RESISTORS) == sorted(chk.ORDERED_GROUPS["LED column"]["parts"])
assert LED_OPTOS == chk.ORDERED_GROUPS["LED column"]["served"]
LED_COL_X = NI_X0 - 5.6     # courtyard to 140.88: 0.37 short of the optocouplers' (141.25)
LED_PITCH = 2.96           # text 1.2 + 0.2 to the courtyard + courtyard 1.56
for _ref, (_u, _pin) in LED_RESISTORS.items():
    ANCHORS[_ref] = (LED_COL_X, round(NI_OPTO_Y[_u] + LED_PITCH * (_pin - 4) / 2, 3), 0)
    ANCHOR_LABEL[_ref] = (LED_COL_X, round(ANCHORS[_ref][1] - 0.78 - 0.8, 3))
# U11's four input pull-ups (ruling 108): beyond U73, on the side its inputs arrive from,
# LED_PITCH apart, rev B's arrangement turned a half turn with the pair.
U11_PULLUPS = ("R119", "R184")   # rev B's R113 and R116 left with PD1/2_COMP (ruling 160)
for _k, _ref in enumerate(U11_PULLUPS):
    _x, _y, _r = ANCHORS["U11"]
    ANCHORS[_ref] = (_x - 18.0, round(_y + 4.5 - LED_PITCH * _k, 3), 0)
    ANCHOR_LABEL[_ref] = (ANCHORS[_ref][0], round(ANCHORS[_ref][1] - 0.78 - 0.8, 3))

# -- the NI optocouplers' 3.9 kOhm pull-ups (placement.md §7, "Pull-ups anchored by task J2"
#    and "Pin-13 pull-ups moved by task J3"): rev B's arrangement round each optocoupler,
#    turned a half turn with it. (optocoupler, dx from NI_X0, dy from its y, rot, label dx,
#    label dy) in rev B's frame. _J2_WEST and _J3_SOUTH are as rev B ruled them.
_J3_SOUTH = 0.5
_J2_WEST = 1.0
NI_PULLUPS: dict[str, tuple[str, float, float, int, float, float]] = {
    **{r: (u, -4.75 - _J2_WEST, -0.75, 270, -7.58 - _J2_WEST, -0.75)
       for r, u in (("R123", "U56"), ("R131", "U57"), ("R139", "U58"), ("R147", "U59"),
                    ("R155", "U60"))},
    "R163": ("U61", -4.75 - _J2_WEST, -0.75, 270, -8.38, -0.75),
    **{r: (u, -5.5, 5.0 + _J3_SOUTH, 180, -9.08, 5.0 + _J3_SOUTH)
       for r, u in (("R125", "U56"), ("R133", "U57"), ("R141", "U58"), ("R149", "U59"))},
    "R157": ("U60", -5.5, 5.0 + _J3_SOUTH, 180, -5.5, 6.53 + _J3_SOUTH),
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
    ANCHORS[_ref] = (round(NI_X0 - _dx, 3), round(_oy - _dy, 3), (_rot + 180) % 360)
    ANCHOR_LABEL[_ref] = (round(NI_X0 - _ldx, 3), round(_oy - _ldy, 3))
# R157's text, rev B's below it, would now stand on J45's boardlock pad; below R157 is
# C131's (K-35, fix round 1), so it goes beside R157, on the +x side, where C131 stood
ANCHOR_LABEL["R157"] = (round(ANCHORS["R157"][0] + 3.9, 3), ANCHORS["R157"][1])
# the optocouplers' own texts: between the LED column and the pairs' via columns
for _u, _y in NI_OPTO_Y.items():
    ANCHOR_LABEL[_u] = (NI_X0 - 8.65, _y + 1.4)

# -- the reward logic (U13 debounce, U69 one-shot, U12 OR with RWD_CMD), between J7
#    (RWD_CMD) and the pairs (U10/U72); and the sync module interface (M-17, ruling 168 (a)):
#    J7 just inboard of the IO Board's outline, facing its 40-pin header (y 98.5 to 156.5);
#    the pi-interface group by it (floorplan §S.3: x 92 to 140, y 95 to 175). U74 beside J7
#    (K-6; carry 10, ruling 179 (f)), U14 at (125, 150), above the lockup (ruling 179 (h);
#    175 (d) had about (125, 168)).
ANCHORS["J7"] = (95.0, 100.0, 0)
ANCHORS["U13"] = (106.0, 108.0, 0)
ANCHORS["U69"] = (106.0, 120.0, 0)
ANCHORS["U12"] = (106.0, 132.0, 0)
ANCHORS["U74"] = (106.0, 145.0, 0)
ANCHORS["U14"] = (125.0, 150.0, 0)   # ruling 179 (h): above the lockup
# -- U15 beside J7 with U74 (K-6; task 9 fix round 1, ruling 179 (f)): east of U12, below
#    H7's keep-out, its inputs (pins 2-9, BARCODE_RAW) facing J7, so the net with the most
#    loads stays short; its five BARCODE_PI headers grouped below it (K-8). The USB bridge
#    and its header (K-30) by the corridor's DGND side, where U55's I2C crosses.
ANCHORS["U15"] = (118.0, 131.0, 0)
for _i, _ref in enumerate(("J8", "J9", "J10", "J11", "J12")):
    ANCHORS[_ref] = (112.0 + 5.0 * _i, 139.0, 0)
ANCHORS["U66"] = (222.0, 132.0, 0)
ANCHORS["J18"] = (213.0, 128.0, 0)

# -- the booth band (floorplan §S.3, ruling 169 (b)): each port's driver behind it. y 200
#    to 226; the ports' courtyards start at 226.8.
ANCHORS["Q3"] = (43.1, 221.0, 0)          # U100, the eye barcode Tx
ANCHORS["U102"] = (84.0, 212.0, 0)        # the reward enable's window comparator
ANCHORS["U103"] = (77.0, 220.0, 0)
ANCHORS["U105"] = (84.0, 221.0, 0)
ANCHORS["U104"] = (98.0, 213.0, 0)        # the reward Tx's switch
ANCHORS["Q4"] = (92.0, 221.0, 0)          # U101, the reward Tx
ANCHORS["U98"] = (116.5, 214.0, 0)        # behind U92/U93 (PD edges)
ANCHORS["Q2"] = (140.9, 221.0, 0)         # U85, the speaker Tx
ANCHORS["Q11"] = (157.2, 221.0, 0)        # U113, the ST spare Tx
ANCHORS["U78"] = (212.0, 195.0, 0)        # behind the hub pair (ruling 169 (b))
ANCHORS["U108"] = (199.0, 196.0, 0)       # by U78
ANCHORS["U90"] = (224.0, 197.0, 0)
ANCHORS["U79"] = (212.0, 208.0, 0)        # +5V_FIB -> +3V3_FIB
# Ruling 181 (l) (task 10 fix round 2): the Versatile Links' VCC pin (U109's and U111's pin 1,
#   U110's and U112's pin 3) stands under the body, 3.05 mm in from its courtyard. Pass 3 put
#   each link's 10 uF over it first and left the 100 nF 5.7 mm off (5.0 mm bound). Each 100 nF
#   now stands against the courtyard over its VCC pin, pad 1 4.1 mm from it; its 10 uF (bounded
#   at 10 mm) goes behind it; U110's and U112's own texts, which stood there, move east along
#   the courtyard. Pass 3 re-flows L3 to L6, R345 and C253 round them; check 10 holds C253.
ANCHORS["C243"] = (193.6, 226.4, 0)
ANCHORS["C242"] = (190.0, 224.6, 0)
ANCHOR_LABEL["C243"] = (194.3, 224.85)
ANCHORS["C246"] = (199.5, 226.4, 0)
ANCHORS["C245"] = (204.0, 224.6, 0)
ANCHOR_LABEL["U110"] = (203.9, 226.6)
ANCHORS["C249"] = (218.0, 226.4, 0)
ANCHORS["C248"] = (220.5, 224.4, 0)
ANCHOR_LABEL["C249"] = (216.7, 224.85)
ANCHORS["C252"] = (224.0, 226.4, 0)
ANCHORS["C251"] = (228.3, 224.6, 0)
ANCHOR_LABEL["U112"] = (228.2, 226.6)

# -- the status LEDs under their windows (ruling 171): long axis perpendicular to the edge.
for _ref, (_x, _y, _w) in chk.PANEL_LEDS.items():
    ANCHORS[_ref] = (_x, _y, 90 if chk.LED_WINDOWS[_w][0] == "rack" else 0)
# D47 stands in the 2.6 mm between J46's and J50's bodies: its text goes behind them
ANCHOR_LABEL["D47"] = (chk.PANEL_LEDS["D47"][0], 17.4)

# Silkscreen notes beside each slot, as the mule has: (text, centre, height).
BARRIER_TEXT = [
    ("NI ISOLATION BARRIER", (164.0, 85.5), 1.0),
    ("INTAN ISOLATION BARRIER", (271.0, 32.0), 1.0),
]

# M-20: the board's port labels match the panel's (panel-elevations.md §4, §S). The ports whose
# labels differ from their body's use: the lower holes (port B, pad 3) of J5 (rack, the remote
# reward button's common since ruling 193), J17 (rack, a spare since the camera frame times
# arrive on fiber) and J50 (rack, rev B's spare). Each label is behind its body, right of its reference text. They are reserved before pass 3, so no part is put
# on them. (text, centre, height)
PORT_LABELS = [
    ("J5B REMOTE COM", (PANEL_CENTRES["J5"] + 7.25, 17.6), 0.8),
    ("J17B spare", (PANEL_CENTRES["J17"] + 6.5, 17.6), 0.8),
    ("J50B spare", (PANEL_CENTRES["J50"] + 6.5, 17.6), 0.8),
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
#   it is the art box's top right on the board. Rev B fiber (task 9, ruling 179 (h)): the
#   box is x 43.4-177.3, y 160.4-189.9, in DGND below the IO Board's outline and the
#   pi-interface group, above the booth band, clear of H2, H10 and J4's pads. The clear space
#   (BRAND.md §1: one item diameter, 22 units, 4.4 mm, all round) and the caption under it
#   are reserved before pass 3 (lockup_reserve()), so no pad is placed in it.
#   CAPTION: the board's name, which the lockup does not say. Lower case like the
#   wordmark; KiCad's stroke font. Under the clear space, its left edge on the
#   wordmark's (art x 71), as seen from the back.
LOCKUP_SVG = OUT / "art" / "westerberg-lab-domain-black.svg"
LOCKUP_SCALE = 0.2
LOCKUP_AT = (177.3, 160.4)
LOCKUP_TOL_MM = 0.005           # chord error of the flattened curves on the board
CAPTION = "wl-xtick breakout"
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
    **{f"R{n}": [o] for n, o in zip(range(94, 103), ["U35"] * 4 + ["U36"] * 4 + ["U37"])
       if n != 100},                              # R100 is burned (ruling 178 (f))
    # K-19: each Intan INA105's 100 ohm at its output pin (rev B: two INA105s, ruling 83).
    "R103": ["U39"], "R104": ["U41"],
    # K-7: the 47 ohm source terminations at the buffer outputs, not at the BNCs.
    "R198": ["U15"], "R199": ["U15"], "R200": ["U74"], "R201": ["U74"], "R202": ["U74"],
    # K-21, K-22: beside J2 (ruling 175 (d): R221 and R222, on the AO lines, stay beside J2).
    "R221": ["J2"], "R222": ["J2"],
    # G-14, P-2: entry capacitors, each group on its own side of NT1, after its diode or
    # switch.
    "C1": ["D1"], "C2": ["D1"], "C3": ["D2"], "C4": ["D2"], "C5": ["Q10"], "C6": ["Q10"],
    "C7": ["U1"], "C8": ["U1"],
    "TP1": ["D1"], "TP2": ["D2"], "TP3": ["Q10"], "TP4": ["U1"],
    "C9": ["U2"],                                   # P-3
    "C147": ["D44"], "C148": ["D44"],
    # P-7, P-9: C161 on the source side of L1; C155, C156 beside C161, not beside pin 2.
    "L1": ["U63"], "C161": ["L1"], "C155": ["C161"], "C156": ["C161"],
    "C137": ["U63"], "C138": ["U63"],               # G-6: the loop closes at the part
    # K-35: rev A's owners from rule 5's dealing, kept (C142 is anchored, fix round 1).
    "C142": ["U65"], "C158": ["U75"],
    # K-35: U61's pins 15/16 cap. Rule 5 dealt the twelve NI 100 nF round U56 to U61 in
    # order; C131 is anchored (fix round 1) and so leaves the deal, which would hand C132 to
    # U60. It stays U61's.
    "C132": ["U61"],
    # P-5: output capacitors and the FB / NR parts at the LDO pins.
    "C14": ["U3"], "C15": ["U3"], "C20": ["U4"], "C21": ["U4"],
    "R262": ["U4"], "C164": ["U4"],
    # opto-ni: the bulk pair at the connector's NI_5V pins; B-22: U62's companions at U62.
    "C133": ["J45"], "C134": ["J45"],
    "C135": ["U62"], "C136": ["FB3"], "FB3": ["C135"], "R170": ["FB3"],
    # K-10: the heartbeat LED's resistor at its own buffer leg.
    "R195": ["U15"],
    # K-37: at J7.
    "R25": ["J7"], "R26": ["J7"],
    # K-26: each hysteresis network at its comparator.
    "R117": ["U54"],
    # the pull-ups are DGND parts (+3V3); each at the first DGND load of its output.
    "R119": ["U11"],
    # K-29: the bus pull-ups at the bridge.
    "R188": ["U66"], "R189": ["U66"],
    # the reward button's debounce parts at the logic, not at the panel.
    "C29": ["U13"], "R24": ["U13"], "C149": ["U69"], "R191": ["U69"],
    # Ruling 174 (g), 172 (d): the PD Sallen-Key group by U32, C49 and C51 on its outputs
    # (pins 8 and 14). Carry 6 of task 9: R39/R41 were owned by U22, which is gone.
    "R39": ["U32"], "R41": ["U32"], "C49": ["U32"], "C51": ["U32"],
    "R357": ["U32"], "R358": ["U32"], "C265": ["U32"], "C266": ["U32"],
    # the Intan-side buffer's protection at J50
    "R187": ["J50"],
    # K-15 rev B (ruling 86): each shield leg's 1k at the receiver, beside the centre leg's.
    **{f"R{225 + i}": [f"U{16 + i}"] for i in range(6)},          # the eye channels
    # The test points (task 2). A ground-only part has no rule; each is placed at the part
    # its net meets the board at. TP8, TP9 at the star; TP10, TP11 at J45, where NI's ground
    # and supply enter; TP12 at U63's ISO_5V; TP20, TP21 at U14 (ruling 175 (g)); TP22 at U54.
    "TP8": ["NT1"], "TP9": ["NT1"], "TP10": ["J45"], "TP11": ["J45"], "TP12": ["U63"],
    "TP20": ["U14"], "TP21": ["U14"], "TP22": ["U54"],
    # Ruling 175 (d): R223 at U14 pin 17, a source termination.
    "R223": ["U14"],
    # Ruling 176 (b), carry 10: R279 by U74 (K-7), R360 beside it (ruling 178 (d)).
    "R279": ["U74"], "R360": ["U74"],
    # Ruling 175 (e): C210, C211 on AGND at U82 pin 3; D51, D52, R308 on DGND by U90.
    "C210": ["U82"], "C211": ["U82"], "D51": ["U90"], "D52": ["U90"], "R308": ["U90"],
    # parts whose only signal net reaches no IC: each beside the part it is in line with
    "C189": ["Y1"], "C202": ["R290"], "C204": ["R295"], "SW1": ["R282"],
    # Task 9 fix round 1 (ruling 179 (m)): the booth-fiber sheet's decouplers, each to the IC
    # booth-fiber.kicad_sch draws it beside. Rule 5 deals one value on one rail round the
    # sheet's ICs in reference order, which on this sheet's 7 ICs on +3V3_FIB gave no
    # converter its own. The converters' IOVDD/VDD and DVDD caps:
    # (the DVDD caps C192, C197, C269 are anchors: ruling 179 (b), fix round 2)
    "C193": ["U80"], "C198": ["U81"], "C270": ["U116"], "C213": ["U82"],
    # the MCU's (C174-C179, C183, C184 on +3V3_FIB; C180-C182, C186 on +1V1_FIB; C185 bulk)
    **{f"C{n}": ["U78"] for n in (*range(174, 187),)},
    "C171": ["U79"], "C172": ["U79"], "C173": ["U79"], "C219": ["U90"],
    **{f"C{226 + i}": [f"U{92 + i}"] for i in range(6)},      # C226-C231: U92-U97
    "TP24": ["Q9"],                                            # +5V_FIB at its switch, as TP3 at Q10
    "C232": ["U98"], "C235": ["U104"], "C236": ["U104"], "C237": ["U102"], "C241": ["U108"],
    # Task 11a: the link modules' 10 uF on +3V3_FIB is the input capacitor of the 1 uH filter
    # L3 to L6 (+3V3_FIB to U109_VCC to U112_VCC), not of the module, which has no +3V3_FIB
    # pin: each is owned to its filter inductor, whose pin 1 is on +3V3_FIB, bulk at 10 mm.
    "C244": ["L3"], "C247": ["L4"], "C250": ["L5"], "C253": ["L6"], "C254": ["U114"],
    # ruling 181 (l): anchored, so named here for check 10 (rule 4 gave them the same owners)
    "C242": ["U109"], "C243": ["U109"], "C245": ["U110"], "C246": ["U110"],
    "C248": ["U111"], "C249": ["U111"], "C251": ["U112"], "C252": ["U112"],
    # Task 11d (ruling 194): the reward sequencer's capacitors, placed by REWARD_BLOCK and so
    # named here for check 10. C285 to C290 are U120 to U125's 100 nF, in the ICs' order, and
    # C298 to C301 those of U126 to U129.
    **{f"C{285 + i}": [f"U{120 + i}"] for i in range(6)},
    **{f"C{298 + i}": [f"U{126 + i}"] for i in range(4)},
    "C282": ["U123"], "C283": ["U124"], "C296": ["U129"], "C284": ["U13"], "C291": ["U69"],
    "C294": ["U69"], "C295": ["U126"], "C292": ["U13"], "C293": ["U13"], "C297": ["U13"],
    "C302": ["U130"], "C303": ["U130"],             # Task 5j (ruling 199), placed by STOP_BLOCK
    # Task 5k (ruling 200), placed by HUB2_BLOCK
    **{f"C{n}": ["U118"] for n in (304, 305, 306, 307, 309, 310)}, "C308": ["U55"],
}

GROUND_NETS = set(chk.GROUND_NETS)
# The supply rails owner_of reads as rails, not signals (ruling 179 (m)): the seed nets and
# the fiber sheet's three rails, which are not seeds (derive_domains finds their parts'
# region from their grounds) but are rails to a bypass capacitor or a pull-up.
OWNER_RAILS = chk.SUPPLY_RAILS
# Panel parts, for "a part on a net that reaches a panel connector goes at that connector"
# (K-14, K-15, K-28, K-36).
PANEL_REFS = set(chk.PANEL) | {"J4"}
# The booth side's panel parts are the fiber ports, and nothing else (M-3, AMD2): eleven ST and
# four Versatile Link. Light, not a conductor, leaves the box through them, so no mis-plug
# voltage can reach their pins: N-13 is about the electrical connectors only (ruling 181 (b)).
OPTICAL_PORTS = frozenset(r for r, (side, _c, _l) in chk.PANEL.items() if side == "booth")
assert len(OPTICAL_PORTS) == 15, sorted(OPTICAL_PORTS)
# J62 (task 5k, ruling 200) and J63 (task 5l, ruling 201) are no panel parts, but their wires end in panel BNCs with
# nothing between.
N13_PANEL_REFS = (PANEL_REFS - OPTICAL_PORTS) | {"J62", "J63"}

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
_E = EDGE_MARGIN_MM
# Where a part of each domain may be searched for: the region, shrunk by the margins
# above. A courtyard and its label must lie wholly inside ONE of a domain's rectangles;
# the rectangles overlap so that this loses nothing of the L-shaped regions.
ALLOWED: dict[str, list[tuple[float, float, float, float]]] = {
    "NI": [(NI_X0 + _BARRIER_CLEAR, _E, NI_X1 - _BARRIER_CLEAR, NI_Y1 - _BARRIER_CLEAR)],
    "INTAN": [(INTAN_X0 + _BARRIER_CLEAR, _E, INTAN_X1 - _BARRIER_CLEAR,
               INTAN_LINE_Y - _BARRIER_CLEAR)],
    "DGND": [
        (_E, _E, NI_X0 - _BARRIER_CLEAR, BOARD_H - _E),                 # left of the NI island
        (_E, NI_Y1 + _BARRIER_CLEAR, SPLIT_X - _SPLIT_CLEAR, BOARD_H - _E),   # below it
        # the strip between the islands (ruling 176), and below the Intan band
        (NI_X1 + _BARRIER_CLEAR, _E, SPLIT_X - _BARRIER_CLEAR, NI_Y1 + _BARRIER_CLEAR),
        (NI_X1 + _BARRIER_CLEAR, INTAN_LINE_Y + _BARRIER_CLEAR, SPLIT_X - _SPLIT_CLEAR,
         BOARD_H - _E),
    ],
    "AGND": [
        (SPLIT_X + _SPLIT_CLEAR, INTAN_LINE_Y + _BARRIER_CLEAR, BOARD_W - _E, BOARD_H - _E),
        (INTAN_X1 + _BARRIER_CLEAR, _E, BOARD_W - _E, BOARD_H - _E),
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
        self.label_angle: dict[str, int] = {}       # 90 where a hand table turns a text; else 0
        self.pads: dict[str, dict[str, list]] = {}
        self.boxes: dict[str, tuple[float, float, float, float]] = {}
        self._cells: dict[tuple[int, int], list[tuple[tuple, str]]] = {}
        # circles no courtyard may come within: the mounting holes (task R0)
        self.discs: list[tuple[float, float, float, str]] = []
        self.no_label: list[tuple[float, float, float, float]] = []
        # the underside parts (ruling 164 (a)): their courtyards are on B.Cu, so a top-side
        # part may stand over one, but not a through-hole part (check 3), and not on the
        # drilled pads that come up through the top
        self.back: set[str] = set()
        self.back_boxes: list[tuple[tuple[float, float, float, float], str]] = []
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

    def _hit(self, box, gap: float, courtyard: bool = True, skip=()) -> str | None:
        """What a box would land on: a reserved courtyard or text within `gap` of it, or,
        for a courtyard, a mounting hole's disc. Text is not kept out of a disc: it is not
        copper, and the reference text pass 3 had already put there stays (task R0)."""
        g = (box[0] - gap, box[1] - gap, box[2] + gap, box[3] + gap)
        for c in self._cells_of(g):
            for other, tag in self._cells.get(c, ()):
                if tag not in skip and chk.boxes_overlap(g, other):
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

    def _label_ok(self, ref, pos, turned: bool = False) -> bool:
        w, h = label_size(ref)[::-1] if turned else label_size(ref)
        lb = (pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2, pos[1] + h / 2)
        if not chk.box_in_box(lb, (0.5, 0.5, BOARD_W - 0.5, BOARD_H - 0.5)):
            return False
        if any(chk.boxes_overlap(lb, nb) for nb in self.no_label):
            return False
        # ruling 143: no reference text under a hole's washer, the IO Board's included
        if any(chk.dist_to_box(cx, cy, lb) < chk.MOUNTING_KEEPOUT_R_MM
               for cx, cy, _r, tag in self.discs if tag not in chk.FIDUCIALS and tag != ref):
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
              gap: float = COURTYARD_GAP_MM, back: bool = False, allow=()) -> None:
        """A part at stated coordinates. `back`: on the underside (B.Cu), where it reserves
        only its drilled pads on the top side. `allow`: parts whose courtyards it may overlap
        by ruling (chk.INTERLOCKED_PAIRS, ruling 169 (c))."""
        lib_id = lib_id or self.comps[ref]["lib_id"]
        box = placed_box(lib_id, x, y, rot, back)
        g = gap
        if back:
            for bb, tag in self.back_boxes:
                assert not chk.boxes_overlap(box, bb), f"{ref} lands on {tag} on the underside"
            tht = placed_tht(lib_id, x, y, rot, back)
            for pb in tht:
                hit = self._hit(pb, COURTYARD_GAP_MM)
                assert hit is None, f"{ref}'s drilled pad {pb} lands on {hit}"
        else:
            hit = self._hit(box, g, skip=set(allow))
            assert hit is None, f"{ref} at ({x}, {y}, {rot}) lands on {hit}"
            if geom(lib_id)["tht"]:
                for bb, tag in self.back_boxes:
                    assert not chk.boxes_overlap(box, bb), (
                        f"{ref}, a through-hole part, is over {tag} (ruling 164 (a))")
        self.at[ref] = (x, y, rot)
        self.boxes[ref] = box
        self.pads[ref] = placed_pads(lib_id, x, y, rot, back)
        if back:
            self.back.add(ref)
            self.back_boxes.append((box, ref))
            for pb in placed_tht(lib_id, x, y, rot, back):
                self._reserve(pb, ref)
        else:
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
                w, h = label_size(ref)
                why = [(pos, self._hit((pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2,
                                        pos[1] + h / 2), 0.0, courtyard=False)) for pos in options]
                raise AssertionError(f"{ref}: no free place for its reference text: {why}")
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
        signal = [n for n in pins.values() if n not in OWNER_RAILS]
        if c["value"] == "BAT54S":
            for other, _pin in self.nets[pins["3"]]:
                if other.startswith("R") and other != ref:
                    onets = set(self.pin_nets[other].values()) - {pins["3"]}
                    if any(r in PANEL_REFS for n in onets for r, _ in self.nets[n]):
                        return [other]
        on_supply = any(n in OWNER_RAILS and n not in GROUND_NETS for n in pins.values())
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

    def pad_xy(self, ref, num) -> tuple[float, float]:
        ps = self.pads[ref][num]
        return (sum(q[0] for q in ps) / len(ps), sum(q[1] for q in ps) / len(ps))

    def take_up(self, refs) -> None:
        """Take placed parts up: their courtyards and texts are free again (task 11c)."""
        self._unreserve([t for r in refs for t in (r, r + " label")])
        for r in refs:
            del self.at[r]

    def reseat(self, ref, targets, radius=12.0, lift=()) -> dict:
        """Take `ref` up and put it at the free place nearest `targets`, every other part
        where it stands (task 11c): auto()'s cost (each pad's distance to its target), the
        place free at COURTYARD_GAP_MM and inside its region, and its text anywhere within
        LABEL_REACH_MAX_MM of its courtyard (_free_label), as place_chain's dense rows have.
        `lift`: neighbours whose texts may give way; each is put back where it was if that is
        still free, else at its nearest free place. Returns {neighbour: (was, is)} for those
        that moved."""
        self.take_up([ref])
        was = {r: self.label_at[r] for r in lift}
        self._unreserve([r + " label" for r in lift])
        lib_id = self.comps[ref]["lib_id"]
        domain = self.dom["home"][ref]
        local = {num: (lx, ly) for num, lx, ly, _w, _h in geom(lib_id)["pads"]}
        pts = [q for _pin, ps in targets for q in ps]
        cx, cy = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
        gx, gy = round(cx / GRID_MM) * GRID_MM, round(cy / GRID_MM) * GRID_MM
        n = int(radius / GRID_MM)
        cands = []
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                x, y = round(gx + i * GRID_MM, 4), round(gy + j * GRID_MM, 4)
                for rot in (0, 90, 180, 270):
                    cost = sum(min(math.hypot(px - tx, py - ty) for tx, ty in ps)
                               for pin, ps in targets
                               for px, py in [place_point(x, y, rot, *local[pin])])
                    cands.append((round(cost, 4), y, x, rot))
        cands.sort()
        for _cost, y, x, rot in cands:
            box = placed_box(lib_id, x, y, rot)
            if not any(chk.box_in_box(box, r) for r in ALLOWED[domain]):
                continue
            if self._hit(box, COURTYARD_GAP_MM) is not None:
                continue
            pos = _free_label(self, ref, box, domain, reach=LABEL_REACH_MAX_MM)
            if pos is not None:
                self._commit(ref, x, y, rot, box, pos)
                break
        else:
            raise AssertionError(f"{ref}: no free place within {radius} mm of its targets")
        moved = {}
        for r in lift:
            w, h = label_size(r)
            dom = self.dom["home"].get(r, "AGND")
            p = was[r] if self._label_ok(r, was[r]) else \
                _free_label(self, r, self.boxes[r], dom, reach=LABEL_REACH_MAX_MM)
            assert p is not None, f"{r}: no free place for its text once {ref} is down"
            self.label_at[r] = p
            self._reserve((p[0] - w / 2, p[1] - h / 2, p[0] + w / 2, p[1] + h / 2), r + " label")
            if p != was[r]:
                moved[r] = (was[r], p)
        return moved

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
        tht = bool(geom(lib_id)["tht"])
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
                if tht and any(chk.boxes_overlap(box, bb) for bb, _t in self.back_boxes):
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


# Rev B fiber's three slotted lines (B-2, rulings 165 (b), (c)): name -> (axis, line).
SLOTS: dict[str, tuple[str, float]] = {
    "ni": ("x", NI_X0), "ni_back": ("y", NI_Y1), "intan": ("x", SPLIT_X),
}
assert sorted(SLOTS.values()) == chk.SLOTTED_LINES, (SLOTS, chk.SLOTTED_LINES)


def slot_sections(pl: Placer) -> dict[str, list[tuple[float, float, float]]]:
    """Each slot as sections along its line, from where the straddlers were placed.

    One run per line under every straddler (B-2c, B-5), at 2.5 mm (B-3) except: 2.0 mm
    under the SOIC-16 optocouplers (B-11, ruling R6) and 1.5 mm under C162 (B-14, R5).
    A step between two parts is midway between their courtyards. No run reaches into the
    band of an island's own corner, or past the T (B-2c), or to a board edge (B-5).
    """
    def mid(a: str, b: str, k: int) -> float:
        return (pl.boxes[a][k + 2] + pl.boxes[b][k]) / 2

    def on(name: str) -> list[str]:
        axis, line = SLOTS[name]
        k = 1 if axis == "x" else 0     # the coordinate along the line
        return sorted((r for r, al in chk.STRADDLER_LINE.items() if al == (axis, line)),
                      key=lambda r: pl.at[r][k])

    # the NI side line x = NI_X0: the six optocouplers, 2.0 mm all along (B-11), from short of
    # the rack edge to short of the island's corner band
    ni = on("ni")
    assert len(ni) == 6 and all(r in chk.RULED_SLOT_MM for r in ni), ni
    y0 = pl.boxes[ni[0]][1] - SLOT_END_MM
    y1 = min(pl.boxes[ni[-1]][3] + SLOT_END_MM, NI_Y1 - BAND_MM / 2)
    assert y0 > 0, y0
    ni_sections = [(y0, y1, SLOT_OPTO_MM)]

    # the NI back line y = NI_Y1: U62 alone, 2.5 mm (B-3)
    nb = on("ni_back")
    assert nb == ["U62"], nb
    x0 = max(pl.boxes["U62"][0] - SLOT_END_MM, NI_X0 + BAND_MM / 2)
    x1 = min(pl.boxes["U62"][2] + SLOT_END_MM, NI_X1 - BAND_MM / 2)
    ni_back_sections = [(x0, x1, SLOT_MM)]

    # the Intan island's DGND-facing side x = SPLIT_X, y 0 to 70: U65, U63, C162, U2 from
    # the rack edge, never past the T at (SPLIT_X, INTAN_LINE_Y) into its band (B-2c)
    it = on("intan")
    assert it == ["U65", "U63", "C162", "U2"], it
    y0 = pl.boxes[it[0]][1] - SLOT_END_MM
    y1 = min(pl.boxes[it[-1]][3] + SLOT_END_MM, INTAN_LINE_Y - BAND_MM / 2)
    assert y0 > 0, y0
    # B-14, B-23: 1.5 mm under C162, for its land and C162_NARROW_PAST_PAD_MM beyond.
    c_pads = [p for ps in pl.pads["C162"].values() for p in ps]
    ny0 = min(p[1] - p[3] for p in c_pads) - C162_NARROW_PAST_PAD_MM
    ny1 = max(p[1] + p[3] for p in c_pads) + C162_NARROW_PAST_PAD_MM
    step = mid("U65", "U63", 1)
    intan_sections = [(y0, step, SLOT_OPTO_MM), (step, ny0, SLOT_MM),
                      (ny0, ny1, SLOT_C162_MM), (ny1, y1, SLOT_MM)]
    return {"ni": ni_sections, "ni_back": ni_back_sections, "intan": intan_sections}


# ===========================================================================
# Net classes and rules (constraints.md §4; V-2: entered before routing starts).
# ===========================================================================
DEFAULT_WIDTH_MM = 0.2        # N-8: DIGITAL is the default class
# constraints.md §4's curve fit to IPC-2221's conductor charts: k by layer, a 10 C rise, 35 um
IPC_K_OUTER, IPC_K_INNER, IPC_RISE_C, COPPER_UM = 0.048, 0.024, 10.0, 35.0
NET_CLASS_WIDTH_MM = {   # N-1 .. N-8, and N-18 (rev B fiber, ruling 181 (a))
    "INLET": 1.0, "INLET_N12": 0.8, "FAN": 0.8, "NI_PWR": 0.6, "ISO_PWR": 0.5,
    "RAIL_BRANCH": 0.4, "ANALOG": 0.25,
}
NET_CLASS_RULE = {"INLET": "N-1", "INLET_N12": "N-2", "FAN": "N-3", "NI_PWR": "N-4",
                  "ISO_PWR": "N-5", "RAIL_BRANCH": "N-6", "ANALOG": "N-7", "FIBER_TX": "N-18"}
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


def ipc2221_width_mm(current_a: float, outer: bool = False) -> float:
    """The conductor width that carries `current_a` at a 10 C rise in 35 um copper, by
    constraints.md §4's curve fit to IPC-2221: I = k * dT^0.44 * A^0.725, A in square mils,
    k = 0.048 outer and 0.024 inner."""
    k = IPC_K_OUTER if outer else IPC_K_INNER
    area_sq_mil = (current_a / (k * IPC_RISE_C ** 0.44)) ** (1 / 0.725)
    return area_sq_mil / (COPPER_UM / 25.4) * 0.0254


# The booth fiber's optical transmitters (rev B fiber, task 10, ruling 181 (a)): each one's
# drive loop is its LED's own nets, from the drive resistor to the switch. The HFBR-1414TZ's
# anode and cathode nets (U85, U100, U101 and the spare U113), the reward transmitter's switched
# supply RWD_TX_VOUT (U104 to R324), and each AFBR-1624Z's filtered VCC (U109, the spare U111),
# which carries its LED driver's current. Their class width is the larger of N-8's floor and
# what their largest current needs at §4's inner-layer figure, rounded up to 0.05 mm:
# [reward_tx] 98.7 mA (39 ohm), [hfbr_1414tz] 89.6 mA (43 ohm), [afbr_1624z] 31 mA.
FIBER_TX_NETS = ("U85_A", "U85_K", "U100_A", "U100_K", "U101_A", "U101_K", "U113_A", "U113_K",
                 "RWD_TX_VOUT", "U109_VCC", "U111_VCC")
FIBER_TX_CURRENTS_A = (chk.toml_numbers("reward_tx")["if_max_ma"] / 1000,
                       chk.toml_numbers("hfbr_1414tz")["if_max_ma"] / 1000,
                       chk.toml_numbers("afbr_1624z")["icc_max_ma"] / 1000)
# The booth-fiber sheet's analog nets that carry no A_ prefix (ruling 181 (a)): the audio ADC's
# input amplifiers, filters and reference (U83, U82 pins 1, 13, 14), the DACs' references and
# spare outputs, the hub chain's spare amplifiers' feedback, the accelerometer copy's clamp
# (U91), the sentinel level (U87, U83C), and the reward enable's reference and sense dividers
# (U103, U102), which a comparator reads as levels, as N-7's *_THR nets. The I2S and mode
# lines (AADC_BCLK, _LRCK, _DOUT, _SCKI, _FMT, _MD0, _MD1) and the SPI bus are DIGITAL.
FIBER_ANALOG = frozenset([
    *(f"AADC_{s}_{n}" for s in "LR" for n in ("AMP", "F", "N", "P")),
    "AADC_VINL", "AADC_VINR", "AADC_VREF", "AADC_SPARE4_FB",
    "DAC0_REFIO", "DAC1_REFIO", "DAC2_REFIO",
    "NI5D_SPARE4_FB",
    "ACC_CLAMP_FB", "ACC_CLAMP_LVL", "ACC_CLAMP_OUT", "ACC_CLAMP_VN",
    "SENT_N5V", "SENT_REF", "RWD_EN_REF", "RWD_SNS_3V3", "RWD_SNS_5V", "RWD_SNS_FIB",
])
# The booth fiber's rails (ruling 181 (a)): branches to pins, as N-6's. None is a plane (S-7).
FIBER_RAILS = ("+5V_FIB", "+3V3_FIB", "+1V1_FIB")
NET_CLASS_WIDTH_MM["FIBER_TX"] = max(
    DEFAULT_WIDTH_MM, math.ceil(round(max(ipc2221_width_mm(i) for i in FIBER_TX_CURRENTS_A) / 0.05,
                                      6)) * 0.05)


def net_class_of(net: str) -> str | None:
    """constraints.md §4's membership, by name. None is the default class (N-8)."""
    if net in ("P12_RAW", "P5_RAW", "P12_FUSED", "P5_FUSED"):
        return "INLET"                                         # N-1
    if net == "P5_FIB_FUSED":
        return "INLET"         # N-1: +5V_FIB's branch behind F6, F4's part (ruling 181 (a))
    if net in FIBER_RAILS:
        return "RAIL_BRANCH"                                   # N-6 (ruling 181 (a))
    if net in FIBER_TX_NETS:
        return "FIBER_TX"                                      # N-18 (ruling 181 (a))
    if net in FIBER_ANALOG:
        return "ANALOG"                                        # N-7 (ruling 181 (a))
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
        # rev B fiber (ruling 181 (b)): an optical port's pins see no mis-plug voltage
        if not any(r in N13_PANEL_REFS for r, _ in nodes):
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
    """The pair stack and the bands between its pairs (ruling 108): from the centres of the
    U_b parts' far pins to U_a's via columns, from PAIR_NORTH above the first pair's pads to
    PAIR_NORTH below the last's. Pass 3 places only capacitors in it (the bypass capacitors
    beside their pairs, as in rev A)."""
    a_refs = [a for a, _b in PAIRS]
    b_refs = [b for _a, b in PAIRS]
    x0 = min(pl.pads[r]["1"][0][0] for r in b_refs)
    x1 = min(c[0] for c in via_columns(pl))
    top = min(p[1] - p[3] for r in a_refs + b_refs for ps in pl.pads[r].values() for p in ps)
    bot = max(p[1] + p[3] for r in a_refs + b_refs for ps in pl.pads[r].values() for p in ps)
    return (round(x0, 3), round(top - PAIR_NORTH, 3), round(x1, 3), round(bot + PAIR_NORTH, 3))


def _exit_strip(ref, pads) -> tuple[float, float, float, float]:
    """Ruling 116: the strip south of U_a `ref` with `pads` ({num: [(x, y, hw, hh)]}) where
    its exits leave: between the inner ends of its two pad columns, from the pads' south end
    EXIT_SOUTH further."""
    one = [pads[str(n)][0] for n in range(1, 11)]
    two = [pads[str(n)][0] for n in range(11, 21)]
    assert all(abs(p[3] - PAD_HH) < 1e-6 for p in one + two), (ref, one[0])
    west, east = (one, two) if one[0][0] < two[0][0] else (two, one)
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


def chain_field(pl) -> tuple[float, float, float, float]:
    """The clamp chain's field (ruling 179 (e)): from J3's courtyard to the input buffers'
    courtyards, from J5's body to the LED column, COURTYARD_GAP_MM inside each."""
    bufs = chk.INPUT_CHAINS["input clamps"]["served"]
    led = min(pl.boxes[r][0] for r in LED_RESISTORS)
    return (round(pl.boxes["J5"][2] + COURTYARD_GAP_MM, 3),
            round(pl.boxes["J3"][3] + COURTYARD_GAP_MM, 3),
            round(led - COURTYARD_GAP_MM, 3),
            round(min(pl.boxes[u][1] for u in bufs) - COURTYARD_GAP_MM, 3))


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
      its text), centred on CHAIN_ROW_X (ruling 179 (e)).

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
    row_x = CHAIN_ROW_X        # ruling 179 (e): between J5's body and the LED column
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

    # --- pass 1: panel parts, at their panel positions -------------------------
    # The panel decides these positions (M-2, floorplan §S.1), so between two of them only
    # an overlap is refused, not the search's courtyard gap; the interlocked Versatile Link
    # pairs overlap by ruling (169 (c)). The underside MDR68s (ruling 164 (a)) go first, so
    # that no top-side through-hole part is put over one.
    pairs = {b: a for a, b in chk.INTERLOCKED_PAIRS}
    for ref in sorted(chk.PANEL, key=lambda r: chk.PANEL[r][2] != "B"):
        x, y, rot, back = panel_anchor(ref, comps[ref]["lib_id"])
        pl.fixed(ref, x, y, rot, gap=0.0, back=back,
                 allow=(pairs[ref],) if ref in pairs else (), label=ANCHOR_LABEL.get(ref))
    # --- pass 2: straddlers, ICs and board connectors -----------------------
    for ref, (x, y, rot) in ANCHORS.items():
        assert ref in comps, f"{ref} is anchored and is not in the netlist"
        pl.fixed(ref, x, y, rot, label=ANCHOR_LABEL.get(ref))
    # ruling 168 (b), (c): H1 and H2 and the IO Board's port-edge row get ruling 81's keep-out
    for ref, (x, y) in CM5_HOLES.items():
        pl.hole(ref, x, y, CM5_HOLE_FOOTPRINT, None)
    for name, (x, y) in chk.IO_EDGE_POINTS.items():
        pl.discs.append((x, y, chk.MOUNTING_KEEPOUT_R_MM, name))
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
    # every anchor that is not a straddler, a tie or a panel LED (ruling 171 puts those at the
    # edge, inside the search's margin) is in its region
    for ref in ANCHORS:
        if ref in chk.STRADDLERS or ref == chk.TIE_ON_SPLIT or ref in chk.PANEL_LEDS:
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
    # ruling 179 (e): the clamp chain's rows (place_chain) stand between J3 and the input
    # buffers; that field is kept for them, so no other part of pass 3 is put in it
    field = chain_field(pl)
    pl._reserve(field, "the clamp chain's field")
    # task 11d: the reward sequencer waits for place_reward; the three capacitors that grew
    # go down here at their old size
    held = set(REWARD_BLOCK).union(*LATE_BLOCKS) - set(REWARD_RESIZED)
    real = {r: comps[r]["lib_id"] for r in REWARD_RESIZED}
    for r, old in REWARD_RESIZED.items():
        comps[r]["lib_id"] = old
    todo = sorted((r for r in comps if r not in pl.at and r not in held), key=_natural_key)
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
    pl._unreserve(["the clamp chain's field"])
    place_chain(pl)
    reseat_k19_k22(pl, contract["nets"])     # task 11c: K-19's and K-22's resistors
    place_blocks(pl)        # task 11c: the filter blocks, by hand
    settle(pl)              # ruling 181 (l)
    for r, lib in real.items():
        comps[r]["lib_id"] = lib
    place_reward(pl)        # task 11d: the reward sequencer, by hand
    place_stop(pl)          # task 5j: the button's stop, by hand, on what copper leaves free
    place_hub2(pl)          # task 5k: the pulse and the breath, the same way
    place_probe(pl)         # task 5l: the probes' sync input, the same way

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
    for name, (x, y) in chk.KEEPOUT_DISCS.items():
        b.keepout_poly(hole_keepout(x, y), name, layers=COPPER_LAYERS)

    # The IO Board is over the board, not on it: its outline is a drawing (floorplan §6.3).
    b.drawing_rect(*CM5_SHADOW, layer="Cmts.User")
    b.silk_text("CM5 IO Board above (90 x 160), port edge at the Pi panel; "
                "floorplan.md S", 45.0, 80.0, size=1.5, layer="Cmts.User")
    for _text, (tx, ty), size in BARRIER_TEXT:
        b.silk_text(_text, tx, ty, size=size)

    def put(ref):
        c = comps[ref]
        x, y, rot = pl.at[ref]
        lib, mod = c["lib_id"].split(":", 1)
        b.place(lib, mod, ref, c["value"], x, y, rot=rot, pad_nets=pin_nets[ref],
                layer="B.Cu" if ref in pl.back else "F.Cu",
                ref_at=pl.label_at[ref], ref_angle=pl.label_angle.get(ref, 0), sch_path=c["path"],
                sheetname=f"/{c['sheet']}/", sheetfile=c["sheetfile"], dnp=c["dnp"])

    for ref in sorted(set(pl.at) - set().union(*LATE_BLOCKS), key=_natural_key):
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
        put(ref)
    # after the footprints, so that their seeded uuids are unchanged
    for _text, (tx, ty), size in PORT_LABELS:
        b.silk_text(_text, tx, ty, size=size)
    # the lab's mark and the board's name on the back, last, so no earlier uuid moves
    b.silk_shapes(lockup_shapes(), "B.SilkS")
    cx, cy = caption_at()
    b.silk_text(CAPTION, cx, cy, size=CAPTION_SIZE, layer="B.SilkS", justify="left top")
    # the parts added since stages 2 to 9 were routed, after everything else, so that every uuid before them
    # stays as it was and `route_breakout.py relock --added` can compare the two boards block by block
    for block in LATE_BLOCKS:
        for ref in sorted(block, key=_natural_key):
            put(ref)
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


# Ruling 181 (l) (task 10 fix round 2): capacitors put down again AFTER pass 3, so that nothing
# else moves. An anchor, placed before pass 3, makes pass 3 re-deal and re-flow its neighbours:
# anchoring C181 moved 57 parts and left two others of U78's ring past 5 mm.
# ref: (x, y, rot, reference text). Each place must be free once every part named here has
# been taken up.
SETTLE: dict[str, tuple] = {
    # U78's ring of eleven 100 nF is full, and pass 3 left C181, its +1V1_FIB one, 5.18 mm from
    # pin 23. C181 and C176 (+3V3_FIB, same footprint) change places: C181 2.2 mm from pin 23,
    # C176 4.6 mm from pin 30, its rail's nearest pin there. Each takes the other's text place.
    "C181": (211.75, 201.0, 270, (214.58, 201.0)),
    "C176": (215.25, 203.0, 0, (218.83, 203.0)),
}


def settle(pl) -> None:
    """Put the SETTLE capacitors down again, after pass 3: take each up, then set each where the
    table says, asserting the place is free (COURTYARD_GAP_MM, as pass 3 keeps it), inside its
    region, and its text's place free."""
    pl._unreserve([t for r in SETTLE for t in (r, r + " label")])
    for ref, (x, y, rot, label) in SETTLE.items():
        box = placed_box(pl.comps[ref]["lib_id"], x, y, rot)
        # COURTYARD_GAP_MM from every courtyard; a text may touch it, as _label_ok lets a
        # text touch a courtyard pass 3 had already put down
        grown = (box[0] - 1.0, box[1] - 1.0, box[2] + 1.0, box[3] + 1.0)
        hit = pl._hit(box, COURTYARD_GAP_MM, skip={t for c in pl._cells_of(grown)
                                                    for _b, t in pl._cells.get(c, ())
                                                    if t.endswith(" label")}) \
            or pl._hit(box, 0.0)
        assert hit is None, f"{ref}: its settled place ({x}, {y}, {rot}) lands on {hit}"
        assert any(chk.box_in_box(box, r) for r in ALLOWED[pl.dom["home"][ref]]), \
            f"{ref}: its settled place ({x}, {y}, {rot}) is outside its region"
        assert pl._label_ok(ref, label), f"{ref}: its settled text at {label} is not free"
        pl._commit(ref, x, y, rot, box, label)


# Task 11c (USER DECISION 2026-12-21, option (A)): THE FILTER BLOCKS, BY HAND. Check 12 holds a
# filter's own node (a net of two-terminal passives only) within chk.LOCAL_NODE_MM. Pass 3 put
# each Sallen-Key filter's feedback capacitor beside the lowest-numbered IC on the op-amp's
# output net, a downstream load (owner_of's rule 4: "the IC on its least-shared signal net",
# which on a passive-only node is the IC on the part's OTHER net), and each filter's input
# resistor beside the DAC switch that drives it, so six SKN nodes ran 42 to 116 mm. A change
# to rule 4 re-flows the whole hub block (29 to 37 parts moved, task-11c-report.md), so the
# filters are placed here instead, after pass 3, when nothing else will move: each filter's
# input resistor (R1), its SKN-to-SKP resistor (R2), its feedback capacitor (C1) and its SKP
# capacitor (C2) together at its op-amp. The long run is the DAC switch's output into R1,
# which the switch drives (the user's choice, for noise). The audio ADC's input filters
# likewise: R290/C202 and R295/C204 beside C203/C205 at U82's pins 13 and 14, the long run
# being U83's output into R290/R295.
# ref: (x, y, rot, (text x, text y), {pad: net}), each block in its filter's own order (R1,
# R2, C1, C2; the ADC's R then C). A reference text (3.6 x 1.2 mm for four characters) is
# larger than the 0603 it names, so every text place is in the table too, and BLOCK_TEXTS
# moves the other parts' texts the blocks need room from (ref: (where it was, where it
# goes)); all were solved together (task-11c-report.md), off every other part's silk too
# (a pin-1 mark stands outside its IC's courtyard, which the placer does not see; the
# judge's DRC gate found a first solution's C203 text on U80's). Each entry's pad nets, the
# places of the parts the blocks were planned against (BLOCK_PLANNED_AT) and the place of
# each text BLOCK_TEXTS moves are asserted (block_faults, place_blocks): a netlist change or
# a moved neighbour stops the build instead of leaving a block facing the wrong way.
# The rows west of U115 and U118 (ACC above LEVER, between U89 and U117): R1 at the DAC end,
# then C2, R2 and C1, C1 standing in the gap between the two op-amps under its output pin;
# the SKN pads of each row on one side, so the two SKN runs share the band between the rows
# without crossing (the user's rule of 2026-12-09).
BLOCK_PLANNED_AT: dict[str, tuple] = {
    "U115": (260.0, 160.0, 0), "U118": (260.0, 173.0, 0), "U77": (282.0, 165.0, 0),
    "U89": (247.0, 160.0, 0), "U117": (247.0, 173.0, 0), "C255": (254.5, 161.5, 180),
    "U82": (231.675, 134.0, 270), "C203": (234.5, 139.0, 180), "C205": (236.25, 136.75, 180),
    "R272": (277.0, 170.75, 180), "R273": (287.5, 161.75, 180),
}
FILTER_BLOCKS: dict[str, tuple] = {
    # U115 section A (pins 1 to 3, west): A_AMB
    "R349": (251.0, 155.25, 0, (247.0, 154.45), {'1': 'A_AMB_DAC', '2': 'A_AMB_RCF_SKN'}),
    "R350": (253.5, 155.75, 270, (250.8, 153.85), {'1': 'A_AMB_RCF_SKN', '2': 'A_AMB_RCF_SKP'}),
    "C257": (255.25, 155.75, 270, (251.55, 152.55), {'1': 'A_AMB_RCF_SKN', '2': 'A_AMB_RCF'}),
    "C258": (255.25, 159.0, 270, (254.45, 162.9), {'1': 'A_AMB_RCF_SKP', '2': 'AGND'}),
    # U115 section B (pins 5 to 7, west): A_ACC
    "R351": (248.25, 165.6, 0, (246.95, 164.1), {'1': 'A_ACC_DAC', '2': 'A_ACC_RCF_SKN'}),
    "R352": (254.75, 165.6, 180, (254.45, 169.8), {'1': 'A_ACC_RCF_SKN', '2': 'A_ACC_RCF_SKP'}),
    "C259": (258.0, 165.6, 0, (261.58, 165.6), {'1': 'A_ACC_RCF_SKN', '2': 'A_ACC_RCF'}),
    "C260": (251.5, 165.6, 180, (250.9, 167.1), {'1': 'A_ACC_RCF_SKP', '2': 'AGND'}),
    # U115 section C (pins 8 to 10, east): A_JOY_X
    "R353": (266.25, 168.0, 90, (269.08, 168.0), {'1': 'A_JOY_X_DAC', '2': 'A_JOY_X_RCF_SKN'}),
    "R354": (265.5, 163.75, 180, (268.9, 163.45), {'1': 'A_JOY_X_RCF_SKN', '2': 'A_JOY_X_RCF_SKP'}),
    "C261": (265.5, 165.5, 180, (268.9, 164.8), {'1': 'A_JOY_X_RCF_SKN', '2': 'A_JOY_X_RCF'}),
    "C262": (265.5, 162.0, 0, (268.9, 160.6), {'1': 'A_JOY_X_RCF_SKP', '2': 'AGND'}),
    # U115 section D (pins 12 to 14, east): A_JOY_Y
    "R355": (269.0, 155.25, 180, (272.4, 154.35), {'1': 'A_JOY_Y_DAC', '2': 'A_JOY_Y_RCF_SKN'}),
    "R356": (266.5, 156.0, 270, (267.8, 153.8), {'1': 'A_JOY_Y_RCF_SKN', '2': 'A_JOY_Y_RCF_SKP'}),
    "C263": (264.75, 156.0, 270, (264.05, 153.8), {'1': 'A_JOY_Y_RCF_SKN', '2': 'A_JOY_Y_RCF'}),
    "C264": (268.5, 158.0, 270, (271.33, 158.0), {'1': 'A_JOY_Y_RCF_SKP', '2': 'AGND'}),
    # U118 section A (pins 1 to 3, west): A_LEVER
    "R361": (248.05, 168.45, 0, (243.45, 166.65), {'1': 'A_LEVER_DAC', '2': 'A_LEVER_SKN'}),
    "R362": (254.55, 168.45, 180, (254.65, 166.95), {'1': 'A_LEVER_SKN', '2': 'A_LEVER_SKP'}),
    "C276": (258.0, 167.35, 0, (261.4, 167.75), {'1': 'A_LEVER_SKN', '2': 'A_LEVER'}),
    "C277": (251.3, 168.45, 180, (254.5, 164.25), {'1': 'A_LEVER_SKP', '2': 'AGND'}),
    # U77 (A_MIC2): the feedback capacitor, south of R272 and R273
    "C169": (283.25, 172.5, 0, (283.25, 174.03), {'1': 'A_MIC2_SKN', '2': 'A_MIC2'}),
    # U82's inputs: AADC_R_F at C205, AADC_L_F at C203
    "R295": (240.0, 135.5, 180, (240.0, 132.4), {'1': 'AADC_R_AMP', '2': 'AADC_R_F'}),
    "C204": (240.0, 133.75, 0, (240.0, 131.05), {'1': 'AADC_R_F', '2': 'AGND'}),
    "R290": (240.0, 137.25, 180, (243.4, 137.65), {'1': 'AADC_L_AMP', '2': 'AADC_L_F'}),
    "C202": (238.0, 139.25, 0, (241.58, 139.25), {'1': 'AADC_L_F', '2': 'AGND'}),
}
BLOCK_TEXTS: dict[str, tuple] = {
    "C200": ((238.5, 140.5), (238.7, 140.6)),
    "C201": ((241.75, 139.25), (241.35, 145.05)),
    "C203": ((238.08, 139.0), (234.9, 140.6)),
    "C209": ((240.3, 131.25), (240.3, 129.75)),
    "C217": ((252.75, 158.22), (252.65, 158.25)),
    "C255": ((254.5, 163.03), (250.7, 164.1)),
    "R44": ((244.75, 137.97), (247.05, 139.45)),
    "R266": ((246.08, 154.5), (237.6, 155.5)),
    "R294": ((262.58, 152.75), (262.6, 152.45)),
    "U80": ((233.94, 143.07), (234.44, 142.8)),
    "U117": ((247.0, 168.7), (243.4, 168.0)),
    "U118": ((260.0, 167.62), (260.1, 178.3)),
}


def block_faults(at: dict, pin_nets: dict, planned: dict | None = None,
                 table: dict | None = None) -> list[str]:
    """What is not as a hand table (FILTER_BLOCKS, or `table` with its `planned`) was planned:
    a neighbour elsewhere, or a part whose pads are on other nets (a table entry whose nets
    are None is not compared). [] when all is as planned."""
    planned = BLOCK_PLANNED_AT if planned is None else planned
    table = FILTER_BLOCKS if table is None else table
    out = []
    for ref, want in planned.items():
        got = at.get(ref)
        if got is None or any(abs(a - b) > 1e-6 for a, b in zip(got, want)):
            out.append(f"{ref} is at {got}, and the hand table was planned with it at {want}")
    for ref, (_x, _y, _r, _text, nets) in table.items():
        if nets is not None and pin_nets.get(ref) != nets:
            out.append(f"{ref}'s pads are on {pin_nets.get(ref)}, planned on {nets}")
    return out


def text_faults(label_at: dict, texts: dict) -> list[str]:
    """The texts a hand table moves ({ref: (was, now)}) that are not where they were."""
    return [f"{t}'s text is at {label_at.get(t)}, and the hand table was planned with it at {was}"
            for t, (was, _now) in texts.items()
            if t not in label_at or math.dist(label_at[t], was) > 0.01]


def place_table(pl, what: str, table: dict, planned: dict, moved_texts: dict) -> list[str]:
    """Take every part of `table` that is already placed up and put each, and its text, where
    the table says; move the texts `moved_texts` names from where they were to where it says.
    Asserts the arrangement (block_faults), each text it moves still where it was, each
    courtyard COURTYARD_GAP_MM from every other courtyard and text and inside its region, and
    each text clear of every courtyard and text and inside its part's region. Returns the
    parts placed."""
    bad = block_faults({r: pl.at.get(r) for r in planned}, {r: pl.pin_nets.get(r) for r in table},
                       planned, table)
    assert not bad, f"{what}: " + "; ".join(bad)
    pl.take_up([r for r in table if r in pl.at])
    bad = text_faults(pl.label_at, moved_texts)
    assert not bad, f"{what}: " + "; ".join(bad)
    pl._unreserve([t + " label" for t in moved_texts])
    for ref, (x, y, rot, _text, _nets) in table.items():
        box = placed_box(pl.comps[ref]["lib_id"], x, y, rot)
        hit = pl._hit(box, COURTYARD_GAP_MM)
        if hit is not None:
            bad.append(f"{ref}: its place ({x}, {y}, {rot}) lands on {hit}")
        if not any(chk.box_in_box(box, r) for r in ALLOWED[pl.dom["home"][ref]]):
            bad.append(f"{ref}: its place ({x}, {y}, {rot}) is outside its region")
        pl.at[ref] = (x, y, rot)
        pl.boxes[ref] = box
        pl.pads[ref] = placed_pads(pl.comps[ref]["lib_id"], x, y, rot)
        pl._reserve(box, ref)
    texts = {r: v[3] for r, v in table.items()}
    texts.update({t: now for t, (_was, now) in moved_texts.items()})
    for t, (tx, ty, *turn) in texts.items():
        pos = (tx, ty)
        w, h = label_size(t)[::-1] if turn else label_size(t)
        lb = (pos[0] - w / 2, pos[1] - h / 2, pos[0] + w / 2, pos[1] + h / 2)
        if not pl._label_ok(t, pos, bool(turn)) or \
                not any(chk.box_in_box(lb, r) for r in ALLOWED[pl.dom["home"].get(t, "AGND")]):
            bad.append(f"{t}: its text at {pos} lands on {pl._hit(lb, 0.0, courtyard=False)}")
        pl.label_at[t] = pos
        if turn:
            pl.label_angle[t] = turn[0]
        pl._reserve(lb, t + " label")
    assert not bad, f"{what}: " + "; ".join(bad)
    return list(table)


def place_blocks(pl) -> list[str]:
    """The filter blocks (task 11c), by place_table."""
    return place_table(pl, "the filter blocks (task 11c)", FILTER_BLOCKS, BLOCK_PLANNED_AT, BLOCK_TEXTS)


# Task 11d (ruling 194): THE REWARD SEQUENCER, BY HAND, after pass 3 as the filter blocks are, so
# that no other part re-flows. Same entry form; an IC's nets are None (test_reward_path.py's
# test_board_is_the_model holds the ICs' pins).
#   Ten ICs in two columns west of J7 and a row north of it. Their order and turns are the
#   shortest links with few crossings that a search over the places found (task-11d-report.md),
#   with two places fixed first: U126 beside C295, the film capacitor on its pin 11, which is
#   too tall for the ground under the IO Board; and the corner north and east of U13 for the
#   button inputs, so that the two wires from outside meet nothing else.
#   C295 is soldered by hand (ruling 193 (j)), so it stands upright with clear board beyond each
#   pad (check 15's iron_faults): U126 to its west, the button inputs 5 mm south.
#   A text's place may carry a third number, 90: the text reads upward, between J7 and U13 or U69.
#   Each timer's R, C, R stand in a row of three at its pins 1 to 3, in pin order, their
#   oscillator pads in one line on the far side: nothing crosses.
REWARD_PLANNED_AT: dict[str, tuple] = {
    "J4": J4_ANCHOR, "U10": (131.0, 68.0, 0), "U12": (106.0, 132.0, 0), "U13": (106.0, 108.0, 0),
    "U69": (106.0, 120.0, 0), "U102": (84.0, 212.0, 0), "U104": (98.0, 213.0, 0),
    "U90": (224.0, 197.0, 0), "C31": (108.5, 101.5, 90),
    "R25": (91.5, 133.0, 0), "R119": (113.0, 85.5, 0),
    "U70": (122.0, 107.0, 0), "U71": (122.0, 94.0, 0), "C30": (109.25, 126.25, 0),
    "C153": (125.0, 62.75, 90), "R325": (135.75, 58.25, 90), "U78": (212.0, 195.0, 0),
    "R348": (215.5, 179.75, 180), "R330": (87.0, 219.5, 270),
    "R331": (89.5, 212.0, 180), "R332": (89.5, 213.75, 0), "C236": (94.0, 214.0, 180),
    "C222": (224.5, 203.25, 0), "C176": (215.25, 203.0, 0), "D51": (228.25, 206.0, 90),
    "D52": (221.5, 209.25, 90),
}
REWARD_BLOCK: dict[str, tuple] = {
    # the press latch, its inverters and the second lockout, north of J7: U126 with U13's outputs,
    # U128 beside it, U127 below. U126 stands off the IO Board (x 0 to 90) because C295 needs that
    "U126": (96.5, 91.0, 0, (99.0, 96.2), None),
    "C298": (98.7, 85.4, 180, (95.2, 85.4), {'1': '+5V', '2': 'DGND'}),
    "U127": (89.25, 102.2, 180, (83.3, 105.9), None),
    "C299": (86.4, 107.8, 0, (83.1, 108.4), {'1': '+5V', '2': 'DGND'}),
    "U128": (84.0, 91.0, 0, (78.3, 91.0), None),
    "C300": (86.2, 85.4, 180, (82.7, 85.4), {'1': '+5V', '2': 'DGND'}),
    "R390": (90.25, 90.8, 180, (90.25, 92.2), {'1': 'EN_OK2', '2': 'LOCK2_CLR_N'}),
    "D57": (90.25, 88.0, 0, (90.25, 85.6),
            {'1': 'LOCK2_CLR_N', '2': 'unconnected-(D57-K-Pad2)', '3': 'RWD_EN_OK'}),
    "R399": (90.0, 94.3, 0, (90.0, 95.8), {'1': 'RWD_LOCK2_Q', '2': 'MCU_LOCK'}),
    # the second lit timer's RC at U126 pin 11: the film capacitor (5.7 mm tall, so east of the IO
    # Board), the bleed between it and U126, and north of C298 the diode and its resistor
    "R386": (101.2, 86.58, 90, (101.2, 89.9, 90), {'1': 'LIT2_RC', '2': 'DGND'}),
    "D58": (100.15, 82.45, 270, (97.05, 83.55), {'1': 'LIT2_CHG', '2': 'LIT2_CHG', '3': 'LIT2_RC'}),
    "C295": (106.25, 84.0, 90, (112.2, 78.6), {'1': 'LIT2_RC', '2': 'DGND'}),
    "R385": (98.9, 79.5, 0, (99.1, 77.9), {'1': 'WIT_DARK2', '2': 'LIT2_CHG'}),
    # the button inputs, at U13 pins 1 and 13 (C29 and R24 held where they stood): each wire's pull-up and capacitor, the diode OR,
    # then the OR's load, its capacitor and the series resistor in a column toward pin 13
    "C29": (103.5, 101.5, 90, (103.5, 99.25), {'1': 'RWD_BTN', '2': 'DGND'}),
    "R24": (106.0, 100.25, 90, (106.0, 98.0), {'1': 'RWD_BTN', '2': 'DGND'}),
    "R401": (100.85, 104.8, 270, (100.95, 101.5, 90), {'1': 'RWD_BTN', '2': 'BTN_NO_IN'}),
    # C292's button pad east, 5 mm of clear board from LIT2_RC at U126 pin 11 (check 15)
    "C292": (102.8, 96.0, 180, (102.75, 97.6), {'1': 'RWD_BTN_COM', '2': 'DGND'}),
    "R380": (107.8, 96.0, 0, (109.25, 97.6), {'1': '+5V', '2': 'RWD_BTN_COM'}),
    "C293": (116.2, 95.9, 0, (112.7, 95.9), {'1': 'RWD_REM_COM', '2': 'DGND'}),
    "R381": (116.2, 97.8, 0, (112.9, 97.4), {'1': '+5V', '2': 'RWD_REM_COM'}),
    "D61": (115.4, 102.0, 180, (115.6, 99.4),
            {'1': 'RWD_BTN_COM', '2': 'RWD_REM_COM', '3': 'BTN_COM_OR'}),
    "C297": (111.7, 100.3, 180, (111.9, 98.9), {'1': 'BTN_COM_OR', '2': 'DGND'}),
    "R382": (111.7, 103.1, 180, (111.6, 101.7), {'1': 'BTN_COM_OR', '2': 'DGND'}),
    "R402": (111.7, 105.0, 180, (115.1, 105.0), {'1': 'BTN_COM_OR', '2': 'BTN_COM_IN'}),
    # U13 pin 11: the lit delay's RC; pin 9: the first ready line's 100k
    "C284": (111.5, 107.3, 0, (114.9, 107.3), {'1': 'SEQ_LIT_RC', '2': 'DGND'}),
    "R373": (111.5, 109.1, 180, (114.9, 109.1), {'1': 'SEQ_LIT_N', '2': 'SEQ_LIT_RC'}),
    "R391": (111.5, 110.85, 0, (114.9, 110.85), {'1': 'SEQ_LIT_OK', '2': 'MCU_LIT'}),
    # the two flip-flops of U120 and the gates U122, in the column west of J7
    "U122": (89.25, 114.4, 0, (83.7, 114.4), None),
    "C287": (91.4, 108.8, 180, (89.75, 107.4), {'1': '+5V', '2': 'DGND'}),
    "R398": (83.75, 110.6, 180, (80.3, 110.6), {'1': 'RWD_LOCK_Q', '2': 'MCU_LOCK'}),
    "U120": (89.25, 126.0, 0, (83.7, 126.0), None),
    "C285": (91.4, 120.4, 180, (87.9, 120.4), {'1': '+5V', '2': 'DGND'}),
    # the lit timer: R, C, R at pins 1, 2, 3
    "U123": (89.25, 138.6, 0, (83.7, 141.1), None),
    "C288": (88.0, 133.0, 180, (84.6, 132.6), {'1': '+5V', '2': 'DGND'}),
    "R369": (83.75, 134.35, 180, (80.4, 134.35), {'1': 'LIT_RTC', '2': 'LIT_OSC'}),
    "C282": (83.75, 136.06, 180, (80.4, 136.06), {'1': 'LIT_CTC', '2': 'LIT_OSC'}),
    "R370": (83.75, 137.77, 180, (80.4, 137.77), {'1': 'LIT_RS', '2': 'LIT_OSC'}),
    # the dark timer, the same; its two outputs' 100k; the wait's diodes between it and U127
    "U129": (74.5, 102.2, 0, (74.5, 107.4), None),
    "C301": (77.2, 96.6, 180, (80.7, 96.4), {'1': '+5V', '2': 'DGND'}),
    "R387": (69.0, 97.95, 180, (65.65, 97.95), {'1': 'DARK_RTC', '2': 'DARK_OSC'}),
    "C296": (69.0, 99.66, 180, (65.65, 99.66), {'1': 'DARK_CTC', '2': 'DARK_OSC'}),
    "R388": (69.0, 101.37, 180, (65.65, 101.37), {'1': 'DARK_RS', '2': 'DARK_OSC'}),
    "R393": (69.0, 104.74, 180, (65.65, 104.74), {'1': 'LIT2', '2': 'MCU_LIT2'}),
    "R396": (79.93, 105.6, 0, (80.05, 107.1), {'1': 'DARK_LONG', '2': 'MCU_SEQ'}),
    "D55": (83.3, 100.0, 0, (83.3, 97.7), {'1': 'LIT2_N', '2': 'SEQ_RUN_N', '3': 'SEQ_WAIT'}),
    "R383": (83.3, 102.9, 180, (83.3, 104.4), {'1': 'SEQ_WAIT', '2': 'DGND'}),
    # the budget counter, and its one-shot's RC at U69 pin 7
    "U125": (74.5, 113.3, 180, (68.9, 113.3), None),
    "C290": (71.5, 119.5, 0, (68.0, 119.5), {'1': '+5V', '2': 'DGND'}),
    "R379": (100.85, 120.78, 270, (100.85, 117.45, 90), {'1': '+5V', '2': 'BGT_RCEXT'}),
    "C291": (100.85, 124.0, 270, (101.2, 126.5), {'1': 'BGT_RCEXT', '2': 'DGND'}),
    # the step timer, as the other two
    "U124": (74.5, 126.0, 0, (74.5, 131.2), None),
    "C289": (77.2, 120.3, 180, (80.7, 120.3), {'1': '+5V', '2': 'DGND'}),
    "R371": (69.0, 121.75, 180, (65.65, 121.75), {'1': 'STEP_RTC', '2': 'STEP_OSC'}),
    "C283": (69.0, 123.46, 180, (65.65, 123.46), {'1': 'STEP_CTC', '2': 'STEP_OSC'}),
    "R372": (69.0, 125.17, 180, (65.65, 125.17), {'1': 'STEP_RS', '2': 'STEP_OSC'}),
    # the dose counter; the dial's pull-ups in the order of its pins 10, 1, 15; SEQ_RUN's 100k
    "U121": (74.5, 138.6, 180, (68.9, 138.15), None),
    "C286": (72.0, 144.9, 0, (68.6, 144.9), {'1': '+5V', '2': 'DGND'}),
    "R376": (69.0, 134.9, 0, (65.65, 134.9), {'1': '+5V', '2': 'DOSE_4'}),
    "R395": (69.0, 136.7, 180, (65.65, 136.7), {'1': 'SEQ_RUN', '2': 'MCU_SEQ'}),
    "R375": (69.0, 139.6, 0, (65.65, 139.6), {'1': '+5V', '2': 'DOSE_2'}),
    "R374": (69.0, 141.4, 0, (65.65, 141.4), {'1': '+5V', '2': 'DOSE_1'}),
    # U69 pin 9: SEQ_RUN's delay
    "R384": (111.5, 122.0, 180, (114.9, 123.2), {'1': 'SEQ_RUN', '2': 'SEQ_RUN_DLY'}),
    "C294": (111.5, 123.8, 0, (114.9, 124.7), {'1': 'SEQ_RUN_DLY', '2': 'DGND'}),
    # U10 pin 5: the command's series resistor and the second lockout's diode
    "D56": (129.9, 56.9, 0, (129.9, 54.45),
            {'1': 'RWD_DLVR_TX2', '2': 'unconnected-(D56-K-Pad2)', '3': 'RWD_LOCK2_Q'}),
    "R389": (129.9, 53.0, 180, (129.9, 51.6), {'1': 'RWD_DLVR_TX', '2': 'RWD_DLVR_TX2'}),
    # the alarm lines' 4.7k, U78's pins 43 to 40 west to east
    "R400": (211.5, 174.5, 0, (211.5, 173.0), {'1': 'MCU_LOCK', '2': 'DGND'}),
    "R397": (215.25, 174.5, 0, (215.25, 173.0), {'1': 'MCU_SEQ', '2': 'DGND'}),
    "R394": (219.0, 174.5, 0, (219.0, 173.0), {'1': 'MCU_LIT2', '2': 'DGND'}),
    "R392": (222.75, 174.5, 0, (222.75, 173.0), {'1': 'MCU_LIT', '2': 'DGND'}),
    # the enable: its pull-up at U102 pin 14, the tap's divider at pin 9 (R340 held
    # where it stood)
    "R377": (89.5, 207.4, 180, (89.5, 205.9), {'1': '+5V', '2': 'RWD_EN_OK'}),
    "R378": (89.5, 215.47, 180, (92.9, 215.47), {'1': 'RWD_EN_N', '2': 'RWD_EN_TAP'}),
    "R339": (90.6, 217.18, 0, (94.1, 217.18), {'1': 'RWD_EN_TAP', '2': 'RWD_EN_ON'}),
    "R340": (102.0, 214.0, 0, (102.0, 212.47), {'1': 'RWD_EN_ON', '2': 'DGND'}),
    # the dial's wires beside J4, C toward the panel; the probe pads, clear of the IO Board
    "SW2": (9.0, 196.0, 0, (12.8, 198.4),
            {'1': 'DOSE_1', '2': 'DOSE_2', '4': 'DOSE_4', 'C': 'DGND'}),
    "TP25": (95.5, 81.0, 0, (95.5, 78.8), {'1': 'SEQ_DONE'}),
    "TP26": (95.5, 76.5, 0, (95.5, 74.3), {'1': 'BGT_LEFT'}),
    # the three timing capacitors that grew from 0603 to 0805 (ruling 192 (i)): each as near
    # its 0603's place as the larger courtyard lets it; and two of U69's parts, held where
    # they stood, which pass 3 re-flows now that C163 and R238 are gone
    "C149": (111.65, 116.54, 0, (111.5, 114.9), {'1': 'U69_RCEXT', '2': 'DGND'}),
    "C220": (229.0, 200.5, 270, (228.75, 203.03), {'1': 'LINK_RC_HUB', '2': 'DGND'}),
    "C221": (221.65, 204.2, 270, (221.75, 206.55), {'1': 'LINK_RC_HB', '2': 'DGND'}),
    "C150": (111.5, 113.5, 0, (114.9, 113.5), {'1': '+5V', '2': 'DGND'}),
    "R191": (111.5, 118.5, 180, (111.5, 120.03), {'1': '+5V', '2': 'U69_RCEXT'}),
}
# Pass 3 places these three with the footprint they had, so that no neighbour re-flows; the
# table above then seats the real one.
REWARD_RESIZED = {"C149": "Capacitor_SMD:C_0603_1608Metric", "C220": "Capacitor_SMD:C_0603_1608Metric",
                  "C221": "Capacitor_SMD:C_0603_1608Metric"}
REWARD_TEXTS: dict[str, tuple] = {
    "R331": ((89.5, 210.47), (89.5, 209.05)),
    "R332": ((89.5, 215.28), (89.5, 210.45)),
    "C236": ((94.0, 215.53), (97.65, 215.6)),
    "Q4": ((92.0, 218.5), (92.0, 223.4)),
    "C222": ((224.5, 204.78), (224.72, 204.78)),
    "C176": ((218.83, 203.0), (218.6, 203.0)),
}


def place_reward(pl) -> list[str]:
    """The reward sequencer and the three resized capacitors (task 11d), by place_table."""
    return place_table(pl, "the reward sequencer (task 11d)", REWARD_BLOCK, REWARD_PLANNED_AT,
                       REWARD_TEXTS)


# Task 5j (ruling 199): THE BUTTON'S STOP, BY HAND, placed after stages 2 to 9 were routed. Every place is one that no
# earlier part or text is in, and whose pads stand off all of those stages' copper on F.Cu and every via of theirs
# (route_breakout.py's relock holds that, by the board's rules). BTN_PULSE2, the first pulse's delay, joins U12 pin 2,
# R403, C302, D62, D63 and U130 pin 4. The nearest place that holds a SOIC-16 and its text is 22 mm from U12, so R403
# stands at U12 and the others round U130, whose own pins 11 and 13 the two diodes serve.
STOP_PLANNED_AT: dict[str, tuple] = {"U12": (106.0, 132.0, 0), "U125": (74.5, 113.3, 180)}
STOP_BLOCK: dict[str, tuple] = {
    "U130": (87.5, 147.5, 270, (87.5, 152.0), None),
    "C303": (92.0, 153.0, 270, (94.83, 153.0), {'1': '+5V', '2': 'DGND'}),
    "R403": (101.0, 135.5, 90, (101.2, 137.7), {'1': 'RWD_BTN_PULSE', '2': 'BTN_PULSE2'}),
    "C302": (83.5, 139.5, 180, (80.1, 139.5), {'1': 'BTN_PULSE2', '2': 'DGND'}),
    "D62": (99.0, 152.5, 0, (102.63, 152.5),
            {'1': 'BTN_PULSE2', '2': 'unconnected-(D62-K-Pad2)', '3': 'MAX_LEFT'}),
    "D63": (80.5, 131.5, 180, (80.5, 129.0),
            {'1': 'BTN_PULSE2', '2': 'unconnected-(D63-K-Pad2)', '3': 'SEQ_RUN'}),
    "R405": (87.5, 154.0, 180, (83.92, 154.0), {'1': 'MAX_LEFT', '2': 'MCU_LIT'}),
    "R404": (80.0, 112.5, 0, (80.0, 114.03), {'1': 'BGT_LEFT', '2': 'MCU_LIT2'}),
}


def place_stop(pl) -> list[str]:
    """The button's stop (task 5j), by place_table."""
    return place_table(pl, "the button's stop (task 5j)", STOP_BLOCK, STOP_PLANNED_AT, {})


# Task 5k (ruling 200): THE PULSE AND THE BREATH, BY HAND, placed after stages 2 to 9 were routed, as the stop was: every
# place stands off those stages' copper on F.Cu and off their vias.
HUB2_PLANNED_AT: dict[str, tuple] = {"U118": (260.0, 173.0, 0), "U117": (247.0, 173.0, 0)}
HUB2_BLOCK: dict[str, tuple] = {
    # the header of the two panel BNCs, in the rack corner
    "J62": (298.25, 3.5, 0, (305.45, 7.45), {'2': 'AGND', '4': 'AGND', '3': 'A_BREATH_CAM', '1': 'A_PULSE_CAM'}),
    # U55's own 100 nF (G-12)
    "C308": (242.0, 113.1, 0, (238.6, 113.1), {'1': '+3V3', '2': 'AGND'}),
    # the breath, U118 unit 4: its 100 ohm at the output, then its Sallen-Key
    "R411": (265.75, 171.0, 0, (264.75, 168.4, 90), {'1': 'A_BREATH', '2': 'A_BREATH_NI'}),
    "C306": (269.75, 169.75, 180, (272.75, 168.35), {'2': 'A_BREATH', '1': 'A_BREATH_SKN'}),
    "R409": (269.75, 171.5, 180, (273.15, 173.9), {'1': 'A_BREATH_SKN', '2': 'A_BREATH_SKP'}),
    "C307": (269.75, 173.25, 0, (272.75, 175.25), {'2': 'AGND', '1': 'A_BREATH_SKP'}),
    "R408": (273.5, 172.5, 180, (276.9, 172.5), {'1': 'A_BREATH_DAC', '2': 'A_BREATH_SKN'}),
    # the pulse, U118 unit 3: its Sallen-Key, and its 100 ohm
    "C305": (265.75, 175.0, 0, (269.15, 178.0), {'2': 'AGND', '1': 'A_PULSE_SKP'}),
    "R407": (265.75, 176.75, 180, (263.55, 179.55, 90), {'1': 'A_PULSE_SKN', '2': 'A_PULSE_SKP'}),
    "R410": (265.75, 178.5, 0, (261.15, 179.5), {'1': 'A_PULSE', '2': 'A_PULSE_NI'}),
    "C304": (266.25, 180.25, 180, (266.25, 181.65), {'2': 'A_PULSE', '1': 'A_PULSE_SKN'}),
    "R406": (269.25, 176.5, 180, (272.65, 176.5), {'1': 'A_PULSE_DAC', '2': 'A_PULSE_SKN'}),
    # the camera filters, 1k, 33 nF, 330 ohm in a row each: pulse, then breath
    "R414": (269.5, 180.25, 0, (272.9, 178.65), {'1': 'A_PULSE', '2': 'A_PULSE_CAMF'}),
    "C309": (273.0, 180.25, 0, (276.6, 178.85), {'2': 'AGND', '1': 'A_PULSE_CAMF'}),
    "R412": (276.5, 180.25, 0, (279.3, 181.65), {'2': 'A_PULSE_CAM', '1': 'A_PULSE_CAMF'}),
    "R415": (276.5, 176.0, 0, (276.5, 177.4), {'1': 'A_BREATH', '2': 'A_BREATH_CAMF'}),
    "C310": (280.25, 176.0, 0, (280.25, 177.6), {'2': 'AGND', '1': 'A_BREATH_CAMF'}),
    "R413": (284.0, 176.0, 0, (284.0, 177.4), {'2': 'A_BREATH_CAM', '1': 'A_BREATH_CAMF'}),
}
# The texts that stood where the parts now are, each moved beside its own part: (from, to).
HUB2_TEXTS: dict[str, tuple] = {
    "C275": ((265.5, 171.47), (269.1, 174.6)),
    "R78": ((294.5, 3.22), (292.3, 5.5)),
    "R81": ((302.5, 7.22), (305.3, 10.15)),
    "U31": ((297.0, 6.62), (292.2, 6.8)),
    "U55": ((242.0, 113.45), (242.0, 118.4)),
}


def place_hub2(pl) -> list[str]:
    """The pulse's and the breath's parts (task 5k), by place_table."""
    return place_table(pl, "the pulse and the breath (task 5k)", HUB2_BLOCK, HUB2_PLANNED_AT, HUB2_TEXTS)


# Task 5l (ruling 201): THE PROBES' SYNC INPUT, BY HAND, the same way: the header of its panel BNC beside J36, and its 1k.
PROBE_PLANNED_AT: dict[str, tuple] = {"J36": (320.0, 56.955, 90)}
PROBE_BLOCK: dict[str, tuple] = {
    "J63": (307.85, 10.5, 180, (307.0, 14.5), {'1': 'PROBE_SYNC_IN', '2': 'unconnected-(J63-Pin_2-Pad2)'}),
    "R416": (313.25, 11.0, 0, (313.25, 9.5), {'1': 'PROBE_SYNC_IN', '2': 'PROBE_SYNC_NI'}),
}
# The two texts that HUB2_TEXTS and HUB2_BLOCK put where J63 now is: (from, to). R81's is above R81 again.
PROBE_TEXTS: dict[str, tuple] = {"R81": ((305.3, 10.15), (302.5, 7.41)), "J62": ((305.45, 7.45), (308.25, 3.5))}


def place_probe(pl) -> list[str]:
    """The probes' sync input (task 5l), by place_table."""
    return place_table(pl, "the probes' sync input (task 5l)", PROBE_BLOCK, PROBE_PLANNED_AT, PROBE_TEXTS)


# The parts added since stages 2 to 9 were routed, in the order they were added.
LATE_BLOCKS = (STOP_BLOCK, HUB2_BLOCK, PROBE_BLOCK)


# Task 11c (USER DECISION 2026-12-21): K-19's 100 ohm at its op-amp's output pin, and K-22's
# audio signal resistors beside their returns. Pass 3 put R278 and R365 to R368 beside their
# connectors (owner_of's rule 3) and the audio pairs 7 to 14 mm apart. Each is taken up after
# pass 3 and put at the free place nearest its target (Placer.reseat), so no other part moves:
# K19_AT_OUTPUT, the pad on the output's net to the op-amp's output pin (the contract's pin
# type); K22_TO_RETURN, each pad to its return partner's like pad (chk.K22_PAIRS). Checks 14
# and 13 hold the bounds.
K19_AT_OUTPUT = ("R278", "R365", "R366", "R367", "R368")
K22_TO_RETURN = ("R291", "R286", "R222", "R68", "R74")   # this order: each lands in bound


def reseat_k19_k22(pl, contract_nets: dict) -> list[str]:
    out_pin = {net: (nd[0], nd[1]) for net, nodes in contract_nets.items() for nd in nodes
               if nd[3] == "output" and nd[0].startswith("U")}
    for ref in K19_AT_OUTPUT:
        pin, net = next((k, n) for k, n in sorted(pl.pin_nets[ref].items()) if n in out_pin)
        u, num = out_pin[net]
        pl.reseat(ref, [(pin, [pl.pad_xy(u, num)])])
    for ref in K22_TO_RETURN:
        ret = chk.K22_PAIRS[ref]
        pl.reseat(ref, [(n, [pl.pad_xy(ret, n)]) for n in ("1", "2")], lift=K22_LIFT.get(ref, ()))
    return list(K19_AT_OUTPUT) + list(K22_TO_RETURN)


# R286's place beside R288 is free once R288's own text, which stood above it, gives way: it
# moves 1.1 mm up (task 11c). In any other order, or without the lift, one pair stays over
# chk.K22_MM (R286 3.6 to 5.3 mm, or R222 9.3 to 9.5 mm; task-11c-report.md).
K22_LIFT = {"R286": ("R288",)}


# Ruling 181 (l): the IC each anchored capacitor that no OWNER_OVERRIDE names was anchored
# beside, so that check 10 bounds it too. Not here: C162, B-13's capacitor across the barrier
# (C2 of Traco's input filter, between the two grounds, not a decoupler).
ANCHOR_OWNER: dict[str, str] = {
    # C150, U69's 100 nF, held by REWARD_BLOCK: named here and not in OWNER_OVERRIDE, which would
    # take it out of pass 3's pairing and move C153 from U72 to U71 (task 11d)
    "C150": "U69",
    "C131": "U60", "C10": "U2", "C16": "U2", "C11": "U3", "C12": "U3", "C13": "U3",
    "C17": "U4", "C208": "U82",
    "C212": "U82", "C192": "U80", "C197": "U81", "C269": "U116",
}


def decoupler_owners(pl, comps) -> dict[str, str]:
    """Each capacitor's owner, the part the placement put it beside: pass 3's (owner_of, as
    logged), and for an anchored capacitor its OWNER_OVERRIDE or ANCHOR_OWNER. Ruling 181 (l)
    bounds each IC-owned one's distance (check_breakout_placement's check 10)."""
    out = {}
    for ref in comps:
        if not ref.startswith("C"):
            continue
        owners = (pl.owner_log.get(ref) or OWNER_OVERRIDE.get(ref)
                  or ([ANCHOR_OWNER[ref]] if ref in ANCHOR_OWNER else None))
        if owners:
            out[ref] = owners[0]
    return dict(sorted(out.items(), key=lambda kv: _natural_key(kv[0])))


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

    owners = decoupler_owners(pl, comps)
    fails, report = chk.run_checks(text, contract, pro_text, dru_text, owners=owners)
    if fails:
        print(f"NOT WRITTEN: the placement fails its own check ({len(fails)} problems)")
        for f in fails[:60]:
            print("  " + f)
        return 1

    out.mkdir(parents=True, exist_ok=True)
    # UTF-8 and "\n" whatever the interpreter's locale: the board's bytes are routing's input
    # (route_breakout hashes them), so they must not depend on who ran the generator
    def put(path: Path, body: str) -> None:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:   # 3.9 has no write_text(newline)
            fh.write(body)

    put(pcb_path, text)
    put(pro_path, pro_text)
    put(dru_path, dru_text)
    put(out / chk.OWNERS_PATH.name, json.dumps(owners, indent=1, sort_keys=True) + "\n")
    print(f"wrote {pcb_path} ({pcb_path.stat().st_size} bytes)")
    print(f"{len(b.net_codes) - 1} nets, {len(b.footprints_text)} footprints placed "
          f"({len(chk.PANEL)} panel parts, "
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
