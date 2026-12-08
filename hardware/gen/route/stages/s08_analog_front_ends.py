"""Stage 8 (task R9; re-planned for rev B by task 10): the analog front ends, routing-brief
§3 step 8 (K-11 to K-23).

Every net whose pads are all front-end parts (U16-U30, their series resistors, clamp
diodes, feedback and divider parts, and J19-J32), 80 nets, completed here (rev A's 67 and
rev B's 13 shield legs, ruling 86: the six A_EYE_*_INN and the seven A_*_SHLD_IN, R225-R237); the A_* outputs
of the amplifiers are R10's (the distribution, routing-brief §3 step 9). With them the
-12V branches to the clamp diodes D23-D38 (Notes from R3, ruling M-2), as partial -12V.
Board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill (N-14), none in or within
0.2 mm of an SMD pad (N-16); every A_* track 0.25 mm (N-7), -12V 0.4 (N-6); N-13's 0.6 mm
round the panel nets (every BNC centre and shield, J19's eye inputs and grounds) is the
engine's, from the rules. In the order routed:

1. THE TWO SUMMING JUNCTIONS (K-11): A_PD1_CLAMP and A_PD2_CLAMP first, F.Cu only, no via
   (allow_via=False on one layer), each from its series resistor (R34/R36, at J20) and
   clamp (D29/D30) to U22's "-" pin and its feedback parts (R38/R40, C48/C50, the DNP
   R196/R197, K-13: pads in parallel, nothing else). Their tracks keep RAIL_GAP (1.0 mm)
   from every +-12V pad round U22 (rail_keepouts; K-12's concern, rail leakage into a
   180 kOhm node; R9 fix round 1). A_PD2_CLAMP then passes between R41's pads, A_PD2_RAWOUT
   (the TIA output) and A_PD2 (its 1.6 kOhm filter node): neither a rail nor a
   high-impedance node. The photodiode clamps' -12V branches keep the same gap from the
   junction copper (junction_keepouts). Then the TIA outputs (A_PD*_RAWOUT) and J20's
   centres.
   THE SHIELDS AND THEIR GUARDS (K-12, K-15): U22 pins 3 and 5 are fed from J20's shells
   (A_PD1_SHLD, A_PD2_SHLD), not from AGND. Each shell's 10 Ohm (R35, R37) is on F.Cu at
   J20; the shield then runs on B.Cu under its centre conductor down to U22. A closed
   guard ring cannot be drawn: N-13 holds the shield nets 0.6 mm from every other net, and
   U22.3 sits 0.67 mm from pins 2 and 4 and 0.825 mm from R38.2, so it can be left only from
   its inner end, and every junction part (R34, D29, R196, C48, R38) has its other pad
   within 0.85 mm of the junction's. The guards (guards(), fixed) are what fits:
   - PD1: from U22.3's inner end north through U22's body to a via (guard_points()'s
     pd1_via), between pin 2 and the +12V pin 8 across the body;
   - PD2: from U22.5's inner end north through the body beside pin 6 (between it and the
     -12V pin 4 across the body), ending on its via (pd2_guard_via), and south to the via
     its B.Cu shield arrives at (pd2_body_via).
   Every guard ends on a pad or a via the B.Cu shield joins, so none dangles (DRC). Rev A's
   third guard, a loop between R38.2 and the -12V C47.1, is gone (ruling 99): rev B moved
   R38 6.5 mm north, away from C47, and moved the clamp D29 beside the junction, whose
   nearest rail pad is now D29's own pad 2 (+12V, 0.53 mm from D29.3 and 1.03 mm from
   C48.2), where a guard track would need 1.45 mm (N-13's 0.6 each side of 0.25).
2. THE DIVIDERS' LEGS (K-23): each divider's four nets, A_MISCn_DIV, _SHLD_DIV, _MID and
   _SHLD_MID, on F.Cu with no via, so every leg has 0 vias (K-23/vias). Each shield leg's
   top resistor (R64, R70, R76) mirrors its signal leg's (R62, R68, R74) across the header
   (placement.md §7, moved by task R9 on the user's decision of 2026-11-28; R70 3.4 mm south
   of its mirror place, which is R74's), so the twins are routed alike.
3. EACH BNC'S CENTRE, CLAMP NODE AND SHIELD (K-14, K-15; rev B ruling 99): first each
   BNC clamp diode's -12V pad (D31-D38 pad 1) has its way out reserved (escape.ways: an
   F.Cu stub to a via site), and no signal via comes within 1.5 mm of any clamp diode's
   pad 1; then the short shield legs into a receiver's pin 2 (A_AMB/ACC/JOY_X/JOY_Y_SHLD_IN,
   R231-R234), F.Cu with no via, kept off the west column's outer side so they take pin 2's
   inner end; then for every channel the centre (J pin 1 or 3 to its series resistor) and
   the clamp node (resistor, clamp diode pad 3, the amplifier's pin 3, which it enters from
   the outer end: the amplifier's body is kept out of its search). For the four with a
   receiver leg the clamp node runs beside that leg (beside(): K-15, ruling 103), within
   BESIDE_R of it once inside BESIDE_M of its copper, coming in at the leg's 1k. Then the
   shield (J shell, 10 Ohm, its leg resistor's pad 1) inside a 1.6 mm corridor round the
   centre and clamp copper, so the pair runs adjacent. MISC1-3 (rulings 106, 107): each
   shield's 1k stands on its header's pin-2 column; the leg's run (1k to pin 2, F.Cu, no
   via) is laid with the four receiver legs, the clamp node comes down beside it into pin 1
   from pin 2's side (misc_beside()), and the leg's divider tap (pin 2 on to R64/R70/R76,
   the mirror twin of the centre's pin 1 on to R62/R68/R74, K-23) follows inside the box
   round its two pads (misc_tap()). A shield that cannot keep to its corridor fails the
   stage (paired()). Rev A's order (centre, clamp, shield per channel) walled D37.1 and
   U27.2 in rev B's tighter rows.
4. THE TWINS MATCHED (K-23): in each pair the shorter leg gets a serpentine of square
   bumps on one of its straight runs, the smallest amplitude that fits (match), so that
   the two are within 0.3 mm.
5. THE MICROPHONE CHAIN's inner nets (U23, R44-R51, C54-C57).
6. THE EYE INPUTS FROM J19: the six A_EYE_*_DAC leave J19's second row on In2.Cu between
   the first row's ground pins (1.17 mm apart, against the 1.45 mm N-13 asks of an outer
   track), to a via above their resistors (INNER_NETS, y <= INNER_MAX_Y); the one at the
   row's east end (A_EYE_LX_DAC) goes round on F.Cu. Then the eye legs A_EYE_*_INN (rev B,
   R225-R230 to the receiver's -In), then the eye clamps' -12V branches
   (kept off the amplifiers' input pins and east columns), J19's ground ACCESIO_AGND (its
   19 pins along the row on F.Cu, a B.Cu run under U16-U21's pin 2), and the eye clamp
   nodes (kept out of every eye amplifier's body and the other five's pin fields), each
   beside its eye leg from the leg's 1k on (K-15, ruling 103).
7. THE OTHER -12V BRANCHES (Notes from R3; Notes from R8: the plane's north part, not the
   strip under the mux caps), each from the diode's pad 1 to its own via in the -12V
   plane's front-end fingers (neg12_fingers(), from stage 2's neg12_rects()), 1 mm in
   (neg12_via_avoid); on
   F.Cu where it can, else a via beside the pad and B.Cu to a second via in the finger. And
   ACCESIO_SHELL: J19's two shells (both numbered SH) and R224.1, one straight run along the
   board edge north of J19's second row (checked free for N-13 before it is laid).

THE ESCAPE PROBE (stages 4, 6 and 7's): every SMD pad within 3 mm of this stage's copper
on a net it does not complete (the amplifiers' AGND, +12V and -12V pins and bypass
capacitors, the 10 Ohm resistors' AGND ends, the clamps' +12V ends, the A_* outputs) must
still reach a via site by an F.Cu stub of at most 5 mm.

COMPLETE: the 80 nets. Partial: -12V. DUE: K-23/length, K-23/vias (the R9 row).
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402

STAGE = 8
NAME = "analog-front-ends"
DUE = ["K-23/length", "K-23/vias"]

F, B, I2 = "F.Cu", "B.Cu", "In2.Cu"
W_AN = 0.25
VIA = {"size": 0.6, "drill": 0.3}

BNC_CH = ["PD1", "PD2", "AMB", "MIC", "ACC", "JOY_X", "JOY_Y", "MISC1", "MISC2", "MISC3"]
EYE = ["LX", "LY", "RX", "RY", "LP", "RP"]
MISC = ["MISC1", "MISC2", "MISC3"]
MIC_INT = ["DA", "DAN", "DAP", "S1", "S1_SKN", "S1_SKP", "SKN", "SKP", "SPARE_FB"]
# rev B (task 3, ruling 86): the channels with a 1k shield leg into the receiver's -In
LEG_CH = ["AMB", "ACC", "JOY_X", "JOY_Y", "MISC1", "MISC2", "MISC3"]

PD_CLAMPS = ["A_PD1_CLAMP", "A_PD2_CLAMP"]
RAW = [f"A_{c}_RAW" for c in BNC_CH]
SHLD = [f"A_{c}_SHLD" for c in BNC_CH]
CLAMP = [f"A_{c}_CLAMP" for c in BNC_CH if c not in ("PD1", "PD2")]
DIVIDER = [f"A_{m}_{s}" for m in MISC for s in ("MID", "SHLD_MID", "DIV", "SHLD_DIV")]
RAWOUT = ["A_PD1_RAWOUT", "A_PD2_RAWOUT"]
MIC = [f"A_MIC_{s}" for s in MIC_INT]
DAC = [f"A_EYE_{e}_DAC" for e in EYE]
EYE_CLAMP = [f"A_EYE_{e}_CLAMP" for e in EYE]
EYE_INN = [f"A_EYE_{e}_INN" for e in EYE]
SHLD_IN = [f"A_{c}_SHLD_IN" for c in LEG_CH]
ACCES = ["ACCESIO_AGND", "ACCESIO_SHELL"]
COMPLETE = sorted(set(PD_CLAMPS + RAW + SHLD + CLAMP + DIVIDER + RAWOUT + MIC + DAC
                      + EYE_CLAMP + EYE_INN + SHLD_IN + ACCES))
NETS = COMPLETE + ["-12V"]
CLAMP_DIODES = [f"D{k}" for k in range(23, 39)]
# J19's second row: the six eye inputs leave between the first row's ground pins on
# In2.Cu (N-13 leaves no outer-layer way between them), to a via above their resistors,
# at most 3.26 mm south of the first row's centres (rev A's 16.0 on its 12.74 row)
INNER_NETS = frozenset(DAC)
INNER_MAX_Y = round(placed.at("J19.1")[1] + 3.26, 4)


def _r(v):
    return round(v, 4)


def _t(net, *pts, layer=F, width=W_AN):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(p[0]), _r(p[1])] for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


# ---- the photodiode stages' guards (K-12) -------------------------------------------------
# U22's SOIC-8: the west column's inner ends (pins 1-4) and the east column's (pins 5-8), and
# each pin's y. Every guard point is one of these plus an offset; the offsets are rev A's
# (whose U22 rev B moved as a body, 2.5 mm left), except PD2's south via, which rev B's D30
# (now beside U22's south end) moves 0.2 mm west and 0.1 mm south, so it keeps N-13's 0.6 mm
# from D30.3, and the 45-degree run into it, which starts at the pin-5 row.
def _u22():
    w = placed.box("U22.3")[2]                     # the west column's inner end
    e = placed.box("U22.5")[0]                     # the east column's inner end
    y = {k: placed.at(f"U22.{k}")[1] for k in range(1, 9)}
    return w, e, y


def guard_points():
    """The guards' vias and corners (module docstring), from U22's pads."""
    w, e, y = _u22()
    x1 = w + 0.8                                   # PD1's run north through the body
    x2 = e - 0.8                                   # PD2's, beside it
    return dict(
        pd1_start=(w - 0.3, y[3]), pd1_x=x1, pd1_via=(x1, y[1] - 1.195),
        pd2_start=(e + 0.3, y[5]), pd2_x=x2, pd2_up=(x2, y[6] - 0.035),
        pd2_guard_via=(x2 - 0.3, y[6] - 0.335),
        pd2_body_via=(x2 - 1.0, y[5] + 1.5))


def guards() -> list[dict]:
    """K-12's guard traces, on each shield net, where N-13's 0.6 mm leaves room. Every
    guard ends on its shield's pad or on a via that the shield's B.Cu run joins, so none
    dangles."""
    g = guard_points()
    x2 = g["pd2_x"]
    bx, by = g["pd2_body_via"]
    return [
        # PD1: from U22.3's inner end into the body, north between the two columns (the
        # summing junction's pin 2 shielded from the +12V pin 8 across the body)
        _t("A_PD1_SHLD", g["pd1_start"], (g["pd1_x"], g["pd1_start"][1]), g["pd1_via"]),
        _v("A_PD1_SHLD", *g["pd1_via"]),
        # PD2: from U22.5's inner end into the body, north beside PD1's (pin 6 shielded from
        # the -12V pin 4), and south-west to the shield's own via
        _t("A_PD2_SHLD", g["pd2_start"], (x2, g["pd2_start"][1]), g["pd2_up"],
           g["pd2_guard_via"]),
        _v("A_PD2_SHLD", *g["pd2_guard_via"]),
        _t("A_PD2_SHLD", (x2, g["pd2_start"][1]), (bx, g["pd2_start"][1] + (x2 - bx)),
           (bx, by)),
        _v("A_PD2_SHLD", bx, by),
    ]


def fixed():
    return guards()


def nets(board_nets):
    return [n for n in board_nets if n in NETS]


def zones():
    return []


def layers(net):
    return (F, B)


def order(nets):
    return []


# ---- K-12: the junctions kept off the rails (R9 fix round 1, I-1) -------------------------
RAIL_GAP = 1.0          # copper gap between a junction track and a +-12V item it can avoid
# the photodiode stage's parts: U22, J20 and every part on a PD net
PD_REFS = ("U22", "J20", "R34", "R35", "R36", "R37", "R38", "R39", "R40", "R41", "C46",
           "C47", "C48", "C49", "C50", "C51", "D29", "D30", "R196", "R197")


def pd_window():
    """The photodiode stage's window: its parts' pads, 1.5 mm round."""
    ps = [p for r in PD_REFS for p in placed.pads_of(r)]
    return (min(p.box[0] for p in ps) - 1.5, min(p.box[1] for p in ps) - 1.5,
            max(p.box[2] for p in ps) + 1.5, max(p.box[3] for p in ps) + 1.5)


def rail_keepouts(grid):
    """Where a summing-junction track's centre may not go: within RAIL_GAP plus its half
    width of every +-12V pad in the photodiode stage's window."""
    from hardware.gen.route.search import rect_area
    m = RAIL_GAP + W_AN / 2
    x0, y0, x1, y1 = pd_window()
    out = []
    for p in grid.pads:
        if p.net in ("+12V", "-12V") and x0 <= p.at[0] <= x1 and y0 <= p.at[1] <= y1:
            bx0, by0, bx1, by1 = p.bbox
            out.append(rect_area(bx0 - m, by0 - m, bx1 + m, by1 + m, (F,)))
    return out


def junction_keepouts(ctx):
    """Where a -12V branch's centre may not go: within RAIL_GAP plus the two half widths of
    the junctions' tracks, and RAIL_GAP plus its own half width of their pads (except the
    clamp diodes' pad 3, which sits 0.66 mm from its own pad 1 by the part's footprint)."""
    from hardware.gen.route.search import rect_area
    r = RAIL_GAP + W_AN / 2 + 0.2
    out = []
    for t in ctx.result.tracks:
        if t["net"] in PD_CLAMPS:
            for a, b in zip(t["pts"], t["pts"][1:]):
                out.append(seg_area(a, b, r, (F,)))
    for p in ctx.grid.pads:
        if p.net in PD_CLAMPS and p.ref not in ("D29", "D30"):
            bx0, by0, bx1, by1 = p.bbox
            m = RAIL_GAP + 0.2
            out.append(rect_area(bx0 - m, by0 - m, bx1 + m, by1 + m, (F,)))
    return out


# ---- geometry helpers ----------------------------------------------------------------------
def seg_area(a, b, r, lays=(F, B)):
    from hardware.gen.route.search import Area
    ax, ay = a
    bx, by = b
    L = math.hypot(bx - ax, by - ay)
    if L < 1e-9:
        return Area(((ax - r, ay - r), (ax + r, ay - r), (ax + r, ay + r), (ax - r, ay + r)),
                    tuple(lays))
    ux, uy = (bx - ax) / L, (by - ay) / L
    nx, ny = -uy, ux
    p = [(ax - ux * r + nx * r, ay - uy * r + ny * r), (bx + ux * r + nx * r, by + uy * r + ny * r),
         (bx + ux * r - nx * r, by + uy * r - ny * r), (ax - ux * r - nx * r, ay - uy * r - ny * r)]
    return Area(tuple(p), tuple(lays))


BESIDE_R = 1.4   # K-15 at the receiver: a centre conductor within this of its shield leg (mm)
BESIDE_M = 2.5   # and free only this far from the leg's copper and pads


def misc_pads(c):
    """MISC channel c's header-end parts (ruling 106), from placed pads: {"k": the shield's
    1k's leg pad (R235-R237 pad 2), "pin1"/"pin2": the header's centre and leg pins,
    "ctap": the centre's divider pad (R62/R68/R74 pad 1), "ltap": the leg's (R64/R70/R76
    pad 1)}, each a placed pad."""
    def other(p):
        nets = [q.net for q in placed.pads_of(p.ref) if q.num != p.num]
        if not nets:
            raise ValueError(f"misc_pads({c!r}): {p.ref}.{p.num} has no other pad on the placed "
                             f"board, so the part on the other side of it cannot be told")
        return nets[0]
    leg = placed.net_pads(f"A_{c}_SHLD_IN")
    cen = placed.net_pads(f"A_{c}_CLAMP")
    return {"k": [p for p in leg if other(p) == f"A_{c}_SHLD"][0],
            "pin1": [p for p in cen if p.ref.startswith("J")][0],
            "pin2": [p for p in leg if p.ref.startswith("J")][0],
            "ctap": [p for p in cen if other(p) == f"A_{c}_MID"][0],
            "ltap": [p for p in leg if other(p) == f"A_{c}_SHLD_MID"][0]}


def _key(p):
    return f"{p.ref}.{p.num}"


def misc_tap(c):
    """K-15 for MISC1-3 (ruling 107): the leg's divider tap, from the header's pin 2 on to
    the leg's divider resistor, is the mirror twin of the centre's tap from pin 1 (K-23,
    task R9), not a part of the pair, and lies inside the box round those two pads."""
    m = misc_pads(c)
    bs = [placed.box(_key(m["pin2"])), placed.box(_key(m["ltap"]))]
    return [rect_area_fb(min(b[0] for b in bs), min(b[1] for b in bs),
                         max(b[2] for b in bs), max(b[3] for b in bs))]


def misc_beside(c, r=BESIDE_R, m=BESIDE_M):
    """K-15 for MISC1-3 (ruling 107): where the centre's clamp node may run once the leg's
    run (its 1k's pad 2 to the header's pin 2) is laid. Outside the zone m round the run,
    pin 1 and the centre's divider pad it is free; inside, only within r of the run, in an
    entry from the 1k straight away from the header, in the gap between the header's pins 1
    and 2 (so it enters pin 1 from pin 2's side), and on the straight from pin 1 to the
    centre's divider pad, which it can reach only from pin 1. So it comes down beside the
    leg into pin 1, as on the other ten channels."""
    from hardware.gen.route.search import rect_area
    q = misc_pads(c)
    k, p1, p2, ct = (placed.at(_key(q[n])) for n in ("k", "pin1", "pin2", "ctap"))
    bs = [placed.box(_key(q[n])) for n in ("k", "pin1", "pin2", "ctap")]
    x0, y0 = min(b[0] for b in bs) - m, min(b[1] for b in bs) - m
    x1, y1 = max(b[2] for b in bs) + m, max(b[3] for b in bs) + m
    out = [rect_area(-1.0, -1.0, 1e3, y0, (F, B)), rect_area(-1.0, y1, 1e3, 1e3, (F, B)),
           rect_area(-1.0, y0, x0, y1, (F, B)), rect_area(x1, y0, 1e3, y1, (F, B))]
    out.append(seg_area(k, p2, r))
    dx, dy = k[0] - p2[0], k[1] - p2[1]
    d = math.hypot(dx, dy)
    reach = 2 * m + max(x1 - x0, y1 - y0)
    out.append(seg_area(k, (k[0] + dx / d * reach, k[1] + dy / d * reach), r))
    b1, b2 = placed.box(_key(q["pin1"])), placed.box(_key(q["pin2"]))
    gx0, gx1 = (p1[0], b2[0]) if p1[0] < p2[0] else (b2[2], p1[0])
    out.append(rect_area(gx0, b1[1], gx1, b1[3], (F, B)))
    out.append(seg_area(p1, ct, 1.2))
    return out


def rect_area_fb(x0, y0, x1, y1):
    from hardware.gen.route.search import rect_area
    return rect_area(x0, y0, x1, y1, (F, B))


def corridor(ctx, nets_, r, pads=()):
    """Areas within r of every track segment and via of `nets_` laid by this stage, and
    round each pad in `pads`: where a pair's second conductor may run."""
    out = []
    d = ctx.result
    for t in d.tracks + [f["track"] for f in d.fixed if "track" in f]:
        if t["net"] in nets_:
            for a, b in zip(t["pts"], t["pts"][1:]):
                out.append(seg_area(a, b, r))
    for p in pads:
        out.append(seg_area(p.at, p.at, r + 1.0))
    return out


def polyline_free(grid, net, width, layer, pts) -> bool:
    """Every point of the polyline is a free track centre for `net` at `width` on `layer`."""
    from hardware.gen.route.grid import LI
    xs = [q[0] for q in pts]
    ys = [q[1] for q in pts]
    box = (max(0, grid.ix(min(xs) - 1)), max(0, grid.iy(min(ys) - 1)),
           min(grid.nx - 1, grid.ix(max(xs) + 1)), min(grid.ny - 1, grid.iy(max(ys) + 1)))
    blk, _ = grid.masks(net, width, box, [layer], None)
    m = blk[LI[layer]]
    step = grid.pitch / 2
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        n = max(1, int(L / step))
        for k in range(n + 1):
            x = a[0] + (b[0] - a[0]) * k / n
            y = a[1] + (b[1] - a[1]) * k / n
            if m[grid.iy(y) - box[1], grid.ix(x) - box[0]]:
                return False
    return True


def plen(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def net_len(result, net):
    return sum(plen(t["pts"]) for t in result.tracks + [f["track"] for f in result.fixed
                                                         if "track" in f] if t["net"] == net)


def net_vias(result, net):
    return len([v for v in result.vias + [f["via"] for f in result.fixed if "via" in f]
                if v["net"] == net])


# ---- length matching by serpentine (K-23: the header legs) --------------------------------
SERP_P = 0.9            # a bump's half-period along the segment (leg spacing)


def _touches_interior(result, grid, net, t_idx, a, b, w):
    """Does other copper of `net` (a track end, a via, a pad) meet segment a-b away from its
    two ends? Then a serpentine there would cut it off."""
    from hardware.gen.route.stage import _pt_seg
    L = math.dist(a, b)
    pts = []
    for i, t in enumerate(result.tracks):
        if t["net"] == net and i != t_idx:
            pts += [t["pts"][0], t["pts"][-1]]
    pts += [v["at"] for v in result.vias if v["net"] == net]
    for q in pts:
        d, u = _pt_seg(q[0], q[1], a[0], a[1], b[0], b[1])
        if d <= w and 0.3 < u * L < L - 0.3:
            return True
    for p in grid.pads:
        if p.net == net:
            from hardware.gen.route.stage import _poly_dist
            for k in range(11):
                x = a[0] + (b[0] - a[0]) * (0.1 + 0.08 * k)
                y = a[1] + (b[1] - a[1]) * (0.1 + 0.08 * k)
                if _poly_dist(x, y, list(p.polygon)) < w:
                    return True
    return False


def serpentine(ctx, net, extra, say):
    """Lengthen `net` by `extra` mm: square bumps on one of its straight segments, the
    smallest amplitude that fits. Returns the mm added (0 if none fits)."""
    from hardware.gen.route.stage import norm_track
    res = ctx.result
    best = None
    for i, t in enumerate(res.tracks):
        if t["net"] != net:
            continue
        w = t["width"]
        for j, (a, b) in enumerate(zip(t["pts"], t["pts"][1:])):
            S = math.dist(a, b)
            if S < 2 * SERP_P + 0.8 or _touches_interior(res, ctx.grid, net, i, a, b, w):
                continue
            ux, uy = (b[0] - a[0]) / S, (b[1] - a[1]) / S
            for k in range(1, 8):
                if 2 * SERP_P * k + 0.8 > S:
                    break
                A = round(extra / (2 * k) / 0.05) * 0.05
                if A < 0.5 or A > 3.0:
                    continue
                m = (S - 2 * SERP_P * k) / 2
                for side in (1, -1):
                    nx, ny = -uy * side, ux * side
                    pts = [tuple(a)]
                    for q in range(k):
                        bx = a[0] + ux * (m + 2 * SERP_P * q)
                        by = a[1] + uy * (m + 2 * SERP_P * q)
                        pts += [(bx, by), (bx + nx * A, by + ny * A),
                                (bx + ux * SERP_P + nx * A, by + uy * SERP_P + ny * A),
                                (bx + ux * SERP_P, by + uy * SERP_P)]
                    pts.append(tuple(b))
                    pts = [(round(x, 4), round(y, 4)) for x, y in pts]
                    if best is not None and A >= best[0]:
                        continue
                    if polyline_free(ctx.grid, net, w, t["layer"], pts):
                        best = (A, i, j, pts, 2 * A * k)
    if best is None:
        say(f"  {net}: no serpentine fits for {extra:.2f} mm")
        return 0.0
    A, i, j, pts, added = best
    t = res.tracks[i]
    new = t["pts"][:j] + [list(q) for q in pts] + t["pts"][j + 2:]
    res.tracks[i] = norm_track({"net": net, "layer": t["layer"], "width": t["width"],
                                "pts": new})
    ctx.grid.add_copper(res)
    say(f"  {net}: serpentine, amplitude {A:.2f} mm, +{added:.2f} mm")
    return added


def match(ctx, a, b, say):
    """K-23: make a and b the same routed length (within 0.3 mm), the shorter lengthened,
    in as few serpentines as fit (a part of the difference each, if the whole does not)."""
    for _ in range(4):
        la, lb = net_len(ctx.result, a), net_len(ctx.result, b)
        if abs(la - lb) <= 0.3:
            return
        short, d = (a, lb - la) if la < lb else (b, la - lb)
        for frac in (1.0, 0.75, 0.5, 0.35):
            if serpentine(ctx, short, d * frac, say):
                break
        else:
            return


# ---- the engine ----------------------------------------------------------------------------
def neg12_fingers():
    """The -12V plane's front-end fingers (stage 2's neg12_rects(): the U16-U21 finger and the
    U22-U30 finger east of it), as (x0, y0, x1, y1)."""
    from hardware.gen.route.stages.s02_planes import neg12_rects
    u16 = placed.at("U16.4")
    u22 = placed.at("U22.4")
    rects = neg12_rects()
    a, b = ([r for r in rects if r[0] <= x <= r[2] and r[1] <= y <= r[3]][0]
            for x, y in (u16, u22))
    return a, b


def neg12_via_avoid():
    """Everywhere but the -12V plane's front-end fingers, 1 mm in: a branch's via there is
    on its plane. The east finger's top (by0) is south of the west one's (ay0), so north of
    by0 the west finger's east edge is a real edge and the second rect starts 1 mm inside
    it (a -12V via at (329.9, 32.75), in the step's corner, dangled in the first rev-B run)."""
    from hardware.gen.route.search import rect_area
    lay = (F, B)
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = neg12_fingers()
    W, H = chk.BOARD_W, chk.BOARD_H
    return [rect_area(-1.0, -1.0, ax1 + 1.0, ay0 + 1.0, lay),
            rect_area(min(ax1, bx0) - 1.0, -1.0, W + 1.0, by0 + 1.0, lay),
            rect_area(-1.0, min(ay1, by1) - 1.0, W + 1.0, H + 1.0, lay),
            rect_area(bx1 - 1.0, -1.0, W + 1.0, H + 1.0, lay),
            rect_area(-1.0, -1.0, ax0 + 1.0, H + 1.0, lay)]


def shell_run():
    """ACCESIO_SHELL's one run (R9 fix round 1), from J19's pads and R224.1: from inside
    the west shell, 45 degrees up to 0.75 mm north of the second row's pads (N-13's 0.6 mm
    plus the half width and a margin) beside pin 37, east past pin 20, 45 degrees down into
    the east shell's row and on into R224.1's west end."""
    # both shell pads are numbered SH, so read them from the footprint, not by key
    sh = sorted((p for p in placed.footprint("J19").pads if p.num == "SH"), key=lambda p: p.x)
    row2 = [p for p in placed.pads_of("J19") if p.num in [str(k) for k in range(20, 38)]]
    y_top = min(p.box[1] for p in row2) - 0.75
    x37, x20 = placed.at("J19.37")[0], placed.at("J19.20")[0]
    rx, _ = placed.at("R224.1")
    d1, d2 = 2.05, 2.55
    return [(sh[0].x + 1.2, y_top + d1), (x37 - 0.605 - d1, y_top + d1), (x37 - 0.605, y_top),
            (x20 + 0.955, y_top), (x20 + 0.955 + d2, y_top + d2), (rx - 0.325, y_top + d2)]


def route(ctx):
    from hardware.gen.route.search import Copper, ViaSite, rect_area, route_connection
    from hardware.gen.route.stage import pads_of
    say = print
    t0 = time.time()
    grid = ctx.grid
    P = {p.key: p for p in grid.pads}

    def body(ref):
        """The rectangle between a SOIC-8's two pad columns: a clamp node enters its pin 3
        from the outer end, so the shield's pin 2 keeps its inner end (K-15)."""
        ps = pads_of(grid, ref)
        xw = max(p.bbox[2] for p in ps if p.num in ("1", "2", "3", "4"))
        xe = min(p.bbox[0] for p in ps if p.num in ("5", "6", "7", "8"))
        ys = [p.at[1] for p in ps]
        return rect_area(xw + 0.05, min(ys) - 1.0, xe - 0.05, max(ys) + 1.0, (F,))

    def tree(net, lays=(F, B), **kw):
        t = time.time()
        bad = ctx.route_net(grid, ctx.result, net, lays, ctx.earlier_nets, **kw)
        say(f"  {net}: {'ok' if not bad else 'FAILED ' + str(bad)} {time.time() - t:.1f}s "
            f"{net_len(ctx.result, net):.1f} mm {net_vias(ctx.result, net)} vias")
        if bad:
            ctx.failed[net] = bad
        return not bad

    def leg(net, src, dst, lays=(F, B), **kw):
        path = route_connection(grid, net, src, dst, lays, **kw)
        if path is None:
            ctx.failed.setdefault(net, []).append("leg")
            say(f"  {net} leg: FAILED")
            return False
        ctx.result.add_path(path)
        grid.add_copper(ctx.result)
        return True

    def paired(shld, centre_nets, r=1.6, **kw):
        """The shield routed inside a corridor round its centre conductor (K-15), and round
        its own pads, so that it can leave them. A pad the corridor cannot reach fails the
        stage (fix round 1: rev B's first version joined it freely, and logged only; ruling
        103's bridge for MISC1-3 is gone since ruling 107)."""
        pads = [p for p in grid.pads if p.net == shld]
        cor = corridor(ctx, centre_nets, r, pads)
        bad = ctx.route_net(grid, ctx.result, shld, (F, B), ctx.earlier_nets, within=cor, **kw)
        if bad:
            ctx.failed.setdefault(shld, []).extend(bad)
        say(f"  {shld}: {'paired' if not bad else 'FAILED, outside its corridor: ' + str(bad)}"
            f", {net_len(ctx.result, shld):.1f} mm")

    def beside(leg_net, r=BESIDE_R, m=BESIDE_M):
        """K-15 at the receiver (fix round 1, ruling 103): where a centre conductor may run
        once its shield leg is laid. Outside the box m round the leg's copper and pads it is
        free; inside, only within r of the leg (on either outer layer, so under it too), and
        in an entry from the leg's 1k pad straight away from the receiver to the box's edge.
        So it comes in at the 1k and runs beside the leg to the receiver."""
        segs = [(a, b) for t in ctx.result.tracks if t["net"] == leg_net
                for a, b in zip(t["pts"], t["pts"][1:])]
        pads = [p for p in grid.pads if p.net == leg_net]
        xs = [q[0] for s_ in segs for q in s_] + [p.at[0] for p in pads]
        ys = [q[1] for s_ in segs for q in s_] + [p.at[1] for p in pads]
        x0, y0, x1, y1 = min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m
        out = [rect_area(-1.0, -1.0, 1e3, y0, (F, B)), rect_area(-1.0, y1, 1e3, 1e3, (F, B)),
               rect_area(-1.0, y0, x0, y1, (F, B)), rect_area(x1, y0, 1e3, y1, (F, B))]
        out += [seg_area(a, b, r) for a, b in segs] + [seg_area(p.at, p.at, r) for p in pads]
        rcv = [p for p in pads if p.ref.startswith("U")][0]
        k = [p for p in pads if not p.ref.startswith("U")][0]
        dx, dy = k.at[0] - rcv.at[0], k.at[1] - rcv.at[1]
        d = math.hypot(dx, dy)
        reach = 2 * m + max(x1 - x0, y1 - y0)
        out.append(seg_area(k.at, (k.at[0] + dx / d * reach, k.at[1] + dy / d * reach), r))
        return out

    def neg12(d, avoid=None):
        """The -12V branch to clamp diode d's pad 1 (Notes from R3): on F.Cu to its own via
        in the -12V plane's front-end finger; where F.Cu is walled, a via beside the pad
        and B.Cu to a second via in the finger."""
        p = P[f"{d}.1"]
        path = route_connection(grid, "-12V", [p], [ViaSite()], (F,), allow_via=False,
                                via_avoid=neg12_via_avoid(), max_cost=30.0, avoid=avoid)
        if path is not None:
            ctx.result.add_path(path)
            grid.add_copper(ctx.result)
            say(f"  -12V {p.key}: F.Cu, {sum(plen(t['pts']) for t in path.tracks()):.1f} mm")
            return
        hop = route_connection(grid, "-12V", [p], [ViaSite()], (F,), allow_via=False,
                               max_cost=6.0, avoid=avoid)
        if hop is not None:
            ctx.result.add_path(hop)
            grid.add_copper(ctx.result)
            v = hop.vias()[0]["at"] if hop.vias() else hop.cells[-1][1:]
            path = route_connection(
                grid, "-12V", [Copper("-12V", layers=(B,), clip=(v[0] - 0.35, v[1] - 0.35,
                                                                v[0] + 0.35, v[1] + 0.35))],
                [ViaSite()], (B,), allow_via=False, via_avoid=neg12_via_avoid(),
                max_cost=60.0, avoid=avoid)
            if path is not None:
                ctx.result.add_path(path)
                grid.add_copper(ctx.result)
                say(f"  -12V {p.key}: via and B.Cu, "
                    f"{sum(plen(t['pts']) for t in hop.tracks() + path.tracks()):.1f} mm")
                return
        ctx.failed.setdefault("-12V", []).append(p.key)
        say(f"  -12V {p.key}: FAILED")

    # 1. the summing junctions (K-11): F.Cu only, no via, first, and their tracks held
    #    RAIL_GAP from every +-12V pad round U22 (K-12's concern, surface leakage from a
    #    rail into a 180 kOhm node; R9 fix round 1, I-1)
    for n in PD_CLAMPS:
        tree(n, (F,), allow_via=False, avoid=rail_keepouts(grid))
    for n in RAWOUT:
        tree(n)
    for c in ("PD1", "PD2"):
        tree(f"A_{c}_RAW")
    # the shields (K-12, K-15): J20.2/J20.4 to the 10 Ohm on F.Cu, and on B.Cu, under the
    #    centre conductor, to the guards' vias in U22's body; PD2's guard via joined too
    g = guard_points()
    for c, j, r_, v in (("PD1", "J20.2", "R35.1", g["pd1_via"]),
                        ("PD2", "J20.4", "R37.1", g["pd2_body_via"])):
        net = f"A_{c}_SHLD"
        leg(net, [P[j]], [P[r_]])
        src = [Copper(net, layers=(B,), clip=(v[0] - 0.35, v[1] - 0.35, v[0] + 0.35,
                                              v[1] + 0.35))]
        # under the centre conductor where it can (K-15's pair, broadside), else freely
        cor = corridor(ctx, [f"A_{c}_RAW", f"A_{c}_CLAMP"], 1.6, [P[j]]) + \
            [seg_area(v, v, 2.5, (B,))]
        path = route_connection(grid, net, src, [P[j]], (B,), allow_via=False, within=cor)
        if path is not None:
            ctx.result.add_path(path)
            grid.add_copper(ctx.result)
            say(f"  {net}: B.Cu under its centre conductor")
        else:
            leg(net, src, [P[j]], (B,), allow_via=False)
    # PD2's guard via, on F.Cu only so far, to its shield's B.Cu run north of it (a via
    #    joined on one layer is KiCad's via_dangling)
    v = g["pd2_guard_via"]
    wx0, _, wx1, _ = pd_window()
    leg("A_PD2_SHLD", [Copper("A_PD2_SHLD", layers=(B,), clip=(v[0] - 0.35, v[1] - 0.35,
                                                               v[0] + 0.35, v[1] + 0.35))],
        [Copper("A_PD2_SHLD", layers=(B,), clip=(wx0, 0.0, wx1, v[1] - 0.8))], (B,),
        allow_via=False)
    # 2. the dividers' four nets each, on F.Cu with no via (K-23/vias: equal counts), the
    #    header's own legs first
    for m_ in MISC:
        for s in ("DIV", "SHLD_DIV", "MID", "SHLD_MID"):
            tree(f"A_{m_}_{s}", (F,), allow_via=False)
    # 3. each BNC's centre, clamp node and shield (K-14, K-15)
    #    Rev B: every centre and clamp node first, then the shields: rev B's MISC shield
    #    legs (R235-R237) sit beside the next channel's receiver, so a MISC shield laid before that channel's clamp node walls the receiver's pin 3
    #    off (U27.3 by A_MISC3_SHLD to R237); and no shield via stands beside a clamp
    #    diode's -12V pad, whose branch comes last (D37.1 was walled)
    BNC8 = ["MISC1", "MISC2", "MISC3", "AMB", "MIC", "ACC", "JOY_X", "JOY_Y"]
    # no signal via within 1.5 mm of a clamp diode's -12V pad, whose branch comes last
    d_keep = [seg_area(P[f"{d}.1"].at, P[f"{d}.1"].at, 1.5) for d in CLAMP_DIODES]
    # and each BNC clamp diode's -12V pad keeps its way out (an F.Cu stub to a via site,
    # the shared escape.ways), reserved from the centres, clamp nodes and shields: rev B's
    # A_MISC2_SHLD round D37's west side and A_MISC2_CLAMP's drop to its via south of it
    # walled D37.1 in
    from hardware.gen.route.stages.escape import ways
    d_ways = ways(ctx, {f"{d}.1" for d in CLAMP_DIODES[8:]}, 3.0)

    def outer(r_):
        """The west column's outer side, pins 1 to 4 (0.6 mm round): the clamp node enters
        pin 3 there, so a shield leg into pin 2 takes the inner end, through the body."""
        ps = [q for q in pads_of(grid, r_) if q.num in ("1", "2", "3", "4")]
        return rect_area(min(q.bbox[0] for q in ps) - 1.5, min(q.bbox[1] for q in ps) - 0.6,
                         max(q.bbox[2] for q in ps) - 0.4, max(q.bbox[3] for q in ps) + 0.6,
                         (F,))
    # rev B (ruling 86): the shield legs into a receiver's pin 2 (R231-R234, 4 mm each)
    # first, F.Cu with no via, into pin 2's inner end; and (ruling 107) each MISC leg's run,
    # its 1k (R235-R237, on the header's pin-2 column since ruling 106) straight into the
    # header's pin 2
    for c in LEG_CH:
        u = [q.ref for q in grid.pads if q.net == f"A_{c}_SHLD_IN" and q.ref.startswith("U")]
        if u:
            tree(f"A_{c}_SHLD_IN", (F,), allow_via=False, avoid=[outer(u[0])])
        elif c in MISC:
            q = misc_pads(c)
            leg(f"A_{c}_SHLD_IN", [P[_key(q["k"])]], [P[_key(q["pin2"])]], (F,),
                allow_via=False)
    for c in BNC8:
        tree(f"A_{c}_RAW", avoid=d_ways, via_avoid=d_keep)
        u = [p.ref for p in grid.pads if p.net == f"A_{c}_CLAMP" and p.ref.startswith("U")]
        if c in LEG_CH and not c.startswith("MISC"):
            # K-15 (fix round 1, ruling 103): the centre runs beside its shield leg, laid
            # above, from the leg's 1k to the receiver; the leg holds pin 2's inner end
            tree(f"A_{c}_CLAMP", avoid=d_ways, via_avoid=d_keep,
                 within=beside(f"A_{c}_SHLD_IN"))
        elif c in MISC:
            # K-15 (ruling 107): the centre comes down beside the leg's run into the
            # header's pin 1 from pin 2's side, then on to its divider pad (misc_beside);
            # then the leg's divider tap, pin 2 on to R64/R70/R76, F.Cu with no via, inside
            # the box round those two pads (misc_tap), the mirror twin of the centre's
            q = misc_pads(c)
            tree(f"A_{c}_CLAMP", avoid=d_ways, via_avoid=d_keep, within=misc_beside(c))
            leg(f"A_{c}_SHLD_IN", [P[_key(q["pin2"])]], [P[_key(q["ltap"])]], (F,),
                allow_via=False, within=misc_tap(c))
        else:
            tree(f"A_{c}_CLAMP", avoid=[body(r_) for r_ in u] + d_ways, via_avoid=d_keep)
    for c in BNC8:
        paired(f"A_{c}_SHLD", [f"A_{c}_RAW", f"A_{c}_CLAMP"], avoid=d_ways, via_avoid=d_keep)
    # 4. each leg the same length as its twin: the shorter lengthened by a serpentine
    for m_ in MISC:
        match(ctx, f"A_{m_}_MID", f"A_{m_}_SHLD_MID", say)
        match(ctx, f"A_{m_}_DIV", f"A_{m_}_SHLD_DIV", say)
    # 5. the microphone chain
    for n in MIC:
        tree(n)
    # 6. the eye inputs: J19's second row, then the clamps and J19's grounds
    for n in DAC:
        tree(n, (F, B, I2), layer_cost={I2: 3.0})
    # rev B (ruling 86): each eye amplifier's shield leg, its 1k (R225-R230) to pin 2, first,
    # while pin 2's outer end is free
    for e in EYE:
        tree(f"A_EYE_{e}_INN")
    # the eye clamps' -12V branches before the clamp nets, kept off the amplifiers' input
    # pins (pins 2 and 3 and the body), which the clamps and J19's ground still need
    keep = []
    for r_ in ("U16", "U17", "U18", "U19", "U20", "U21"):
        ps = pads_of(grid, r_)
        x0 = min(p.bbox[0] for p in ps)
        p2, p3 = pads_of(grid, r_, "2")[0], pads_of(grid, r_, "3")[0]
        x1 = max(p.bbox[2] for p in ps)
        keep.append(rect_area(x0 - 1.5, p2.bbox[1] - 0.6, body(r_).bbox[2],
                              p3.bbox[3] + 0.6, (F, B)))
        # and the east column's outer ends, where the +12V pin 7 and the outputs leave
        keep.append(rect_area(x1, min(p.bbox[1] for p in ps) - 0.3, x1 + 1.25,
                              max(p.bbox[3] for p in ps) + 0.3, (F,)))
    for d in CLAMP_DIODES[:6]:
        neg12(d, keep)
    tree("ACCESIO_AGND")
    # the clamps keep out of every eye amplifier's body, and out of the other five's pin
    # field (0.6 mm round their pads), so none walls another's pins in
    eye_u = ("U16", "U17", "U18", "U19", "U20", "U21")

    def field(r_, m=0.6):
        ps = pads_of(grid, r_)
        return rect_area(min(p.bbox[0] for p in ps) - m, min(p.bbox[1] for p in ps) - m,
                         max(p.bbox[2] for p in ps) + m, max(p.bbox[3] for p in ps) + m, (F,))
    for n in EYE_CLAMP:
        u = [p.ref for p in grid.pads if p.net == n and p.ref.startswith("U")]
        # K-15 (fix round 1, ruling 103): beside its eye leg from the leg's 1k on
        tree(n, avoid=[body(r_) for r_ in eye_u] + [field(r_) for r_ in eye_u if r_ not in u],
             within=beside(n.replace("_CLAMP", "_INN")))
    # 7. the other -12V branches, after every signal net
    for d in CLAMP_DIODES[6:]:
        # the photodiode clamps' -12V branches keep RAIL_GAP from the junction's copper
        neg12(d, junction_keepouts(ctx) if d in ("D29", "D30") else None)
    # ACCESIO_SHELL: J19's two shell pads (both numbered SH) and R224.1
    sh = sorted((p for p in grid.pads if p.net == "ACCESIO_SHELL" and p.ref == "J19"),
                key=lambda p: p.at[0])

    def round_pad(p, r=1.2):
        return rect_area(p.at[0] - r, p.at[1] - r, p.at[0] + r, p.at[1] + r, (F, B))
    # one straight run along the board edge north of J19's second row, 0.6 mm or more from
    # its pins (N-13), from the west shell through the east shell into R224.1 (R9 fix round
    # 1: the engine's path stepped between y 8.35 and 8.5 at every pin, 74 segments)
    shell = shell_run()
    w_sh = ctx.rules.width("ACCESIO_SHELL")
    if len(sh) == 2 and polyline_free(grid, "ACCESIO_SHELL", w_sh, F, shell):
        ctx.result.add_track("ACCESIO_SHELL", F, w_sh, shell)
        grid.add_copper(ctx.result)
        say("  ACCESIO_SHELL: one straight run")
    elif len(sh) == 2:
        leg("ACCESIO_SHELL", [round_pad(sh[1])], [P["R224.1"]])
        leg("ACCESIO_SHELL", [round_pad(sh[0])], [Copper("ACCESIO_SHELL", layers=(F, B))])
    say(f"stage 8: {time.time() - t0:.0f} s, failed {sorted(ctx.failed)}")
    # the escape probe (stages 4, 6 and 7's): no later stage walled off
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe()
    stuck += probe_near(ctx, line)
    say(f"escape probe: {len(stuck)} pads walled off {stuck}")
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]
    for m_ in MISC:
        for a, b in ((f"A_{m_}_MID", f"A_{m_}_SHLD_MID"), (f"A_{m_}_DIV", f"A_{m_}_SHLD_DIV")):
            say(f"  K-23 {a} {net_len(ctx.result, a):.2f} / {b} {net_len(ctx.result, b):.2f}"
                f" mm, vias {net_vias(ctx.result, a)} / {net_vias(ctx.result, b)}")


PROBE_NEAR = 3.0
PROBE_TRACK = 5.0


def probe_near(ctx, line) -> list[str]:
    """Stage 7's probe_near (the shared escape.probe_near), for this stage: the later stages'
    pads among the front ends, the amplifiers' AGND, +12V and -12V pins and bypass
    capacitors, the 10 Ohm shield resistors' AGND ends, the clamp diodes' +12V ends, and the
    A_* outputs (R10)."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, COMPLETE, near=PROBE_NEAR, track=PROBE_TRACK)
