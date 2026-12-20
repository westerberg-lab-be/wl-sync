"""Stage 8 (task R9; re-planned for rev B by task 10; re-cut for the fiber board by task 11
batch 3, ruling 189): the analog front ends, routing-brief §3 step 8 (K-14, K-15, K-23).

The fiber board has no coax inputs (ruling 157): the BNC centres, shields, clamps and shield
legs, the photodiode TIA (U22, K-11, K-12) and MISC1 are gone. Each analog channel is now
driven from a DAC81404 channel on the fiber link (rulings 159, 172, 178). Stage 8 completes
every net between a DAC output and the receiver or filter that takes it, and the eye inputs
from J19 as before (ruling 189 (a)). The A_* outputs of the receivers and filters are
stage 9's (the distribution). Board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill
(N-14), none in or within 0.2 mm of an SMD pad (N-16); every A_* track 0.25 mm (N-7), -12V
0.4 (N-6); N-13's 0.6 mm round J19's panel nets is the engine's, from the rules.

THE LANE (ruling 172 (b), 189 (b)): every A_* net of this stage runs on L1 (F.Cu) or L3
(In2.Cu), each over L2's AGND (K-18's reason), and east of x 236 (B-7's band and 1.5 mm more
inside AGND), but a DAC's own outputs (*_DACO) in its column: a DAC stands on the split in the
straddler slot, its output pins at x 232.19 to 235.69, and stage 7's package crossings run on
L6 north of its pin-1 edge, so its outputs leave their rows and take their vias within 2.6 mm
north or south of them, east of the split (dac_boxes(), lane_avoid()). ACCESIO_AGND and the
-12V branches are not A_* nets and take F.Cu and B.Cu.

THE RESERVED WAYS: the escape probe's stub to a via site for every other pad of the hub
chain's parts (U88, U89, U117, U115, U118: later stages' nets, and U115's four filter outputs
and U89's two photodiode outputs, routed last) is reserved (escape.ways) while this stage's
nets are laid; each filter or photodiode output keeps out of every way but its own pin's.
Each filter receiver's "+" pin 3 is reserved the same way (its way in from the outer end,
and its body) until its filter output is laid.

In the order routed:

1. THE DIVIDERS' LEGS (K-23): MISC2 and MISC3's four nets each, A_MISCn_DIV, _SHLD_DIV, _MID
   and _SHLD_MID, on F.Cu with no via, so every leg has 0 vias (K-23/vias); then in each pair
   the shorter leg is lengthened to its twin (match): a serpentine of square bumps on one of
   its straight runs, the smallest amplitude that fits, or on a run too short for one, a
   single bump across it (span_bump). First, while the area round J30 and J32 is clear.
2. THE EYE INPUTS FROM J19 (rotated on the fiber board: its rows run north-south along the
   east edge, row 1 the 19 ACCESIO_AGND pins at x 306.94, row 2 at x 309.78): the six
   A_EYE_*_DAC from row 2 to their resistors R28 to R33; the eye legs A_EYE_*_INN (R225 to
   R230 into the receiver's -In, on F.Cu with no via); the eye clamps' -12V branches (D23 to
   D28, kept off the amplifiers' input pins and east columns), each from the diode's pad 1
   to its own via in the -12V plane (stage 2's neg12_rects(), 1 mm in), on F.Cu where it
   can, else a via beside the pad and B.Cu to a second via in the plane; the eye clamp
   nodes (kept out of every eye amplifier's body and the other five's pin fields), each
   beside its leg (K-15, ruling 103, 189 (c): in along its receiver pin's row from outside,
   then within 1.4 mm of the leg); and J19's ground ACCESIO_AGND (its 19 pins, R27 and the
   six legs' 1k). Before the hub chain, whose long filter nets cross the receivers' rows.
3. THE HUB CHAIN'S SHORT NETS: U116's two spare channels (OUT on SENSEP, F.Cu); each DAC
   channel's output and sense to its gate switch (*_DACO: U80, U81, U116 to U88, U89, U117),
   each DAC row's east pair first; each switch's output to its filter's or receiver's series
   resistor (*_DAC), but the photodiodes' (step 5); the four Sallen-Key filters on U115
   (*_RCF_SKN, *_RCF_SKP), the lever's and the button's on U118 (*_SKN, *_SKP); and the two
   microphone chains' inner nets (U23, U77).
4. THE FILTER OUTPUTS INTO THE RECEIVERS: A_AMB_RCF, A_ACC_RCF, A_JOY_X_RCF and A_JOY_Y_RCF,
   from U115 to U24, U25, U26 and U27's "+" pin 3, entered from the outer end (each
   amplifier's body kept out of the search).
5. THE PHOTODIODE RC NODES at U32 (A_PD1_RC1, A_PD2_RC1: R39/R41, C49/C51, R357/R358), then
   the switch outputs A_PD1_DAC and A_PD2_DAC, from U89 north to R39 and R41 beside U32, the
   longest runs of the stage.
6. ACCESIO_SHELL: J19's two shells (both numbered SH) joined by one straight run east of
   row 2 (shell_run(), checked free for N-13 before it is laid), and the south shell on to
   R224.1.

THE ESCAPE PROBE (stages 4, 6 and 7's): every SMD pad within 3 mm of this stage's copper on
a net it does not complete (the amplifiers' AGND, +12V and -12V pins and bypass capacitors,
the DACs' and switches' other pins, the A_* outputs) must still reach a via site by an F.Cu
stub of at most 5 mm. Stage 7's PRE_STUCK (the DACs' rail pins 27, 28 and 30, walled on the
board of stages 2 to 6 alone) are not this stage's.

COMPLETE: 86 nets. Partial: -12V. DUE: K-23/length, K-23/vias (the R9 row).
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
AN = (F, I2)               # ruling 172 (b): L1 and L3, each over L2's AGND
W_AN = 0.25
VIA = {"size": 0.6, "drill": 0.3}
LANE_X = 236.0             # ruling 172 (b)

EYE = ["LX", "LY", "RX", "RY", "LP", "RP"]
MISC = ["MISC2", "MISC3"]
MIC_INT = ["DA", "DAN", "DAP", "S1", "S1_SKN", "S1_SKP", "SKN", "SKP", "SPARE_FB"]
# the hub channels (ruling 159 (r), 178 (a), (b)): each DAC channel's output (OUT and SENSEP,
# *_DACO) through its gate switch (U88, U89, U117) to *_DAC
HUB = ["MIC", "MIC2", "ACC", "JOY_X", "AMB", "JOY_Y", "PD1", "PD2", "LEVER", "BUTTON"]
RCF_CH = ["AMB", "ACC", "JOY_X", "JOY_Y"]          # U115's four Sallen-Keys into the INA105s
DACS = ("U80", "U81", "U116")

DACO = [f"A_{c}_DACO" for c in HUB]
SPARES = ["DAC2_C_SPARE", "DAC2_D_SPARE"]
SW_OUT = [f"A_{c}_DAC" for c in HUB if c not in ("PD1", "PD2")]
PD_DAC = ["A_PD1_DAC", "A_PD2_DAC"]
PD_RC1 = ["A_PD1_RC1", "A_PD2_RC1"]
RCF_INNER = [f"A_{c}_RCF_{s}" for c in RCF_CH for s in ("SKN", "SKP")]
RCF_OUT = [f"A_{c}_RCF" for c in RCF_CH]
LB_INNER = [f"A_{c}_{s}" for c in ("LEVER", "BUTTON") for s in ("SKN", "SKP")]
MIC = [f"A_{m}_{s}" for m in ("MIC", "MIC2") for s in MIC_INT]
DIVIDER = [f"A_{m}_{s}" for m in MISC for s in ("MID", "SHLD_MID", "DIV", "SHLD_DIV")]
DAC = [f"A_EYE_{e}_DAC" for e in EYE]
EYE_CLAMP = [f"A_EYE_{e}_CLAMP" for e in EYE]
EYE_INN = [f"A_EYE_{e}_INN" for e in EYE]
ACCES = ["ACCESIO_AGND", "ACCESIO_SHELL"]
COMPLETE = sorted(set(DACO + SPARES + SW_OUT + PD_DAC + PD_RC1 + RCF_INNER + RCF_OUT
                      + LB_INNER + MIC + DIVIDER + DAC + EYE_CLAMP + EYE_INN + ACCES))
NETS = COMPLETE + ["-12V"]
CLAMP_DIODES = [f"D{k}" for k in range(23, 29)]
EYE_U = ("U16", "U17", "U18", "U19", "U20", "U21")
RCF_U = ("U24", "U25", "U26", "U27")


def arrangement() -> None:
    """The part arrangement shell_run() was planned for (task 11: a hand-planned piece
    written in a part's old frame routes cleanly and shorts). J19's rows run north-south,
    row 1 (pins 1-19) west of row 2 (20-37), pin 1 south; its two shells straddle the rows
    north and south; R224 is south of the south shell. Raises AssertionError if it moved."""
    p1, p19 = placed.at("J19.1"), placed.at("J19.19")
    p20, p37 = placed.at("J19.20"), placed.at("J19.37")
    assert abs(p1[0] - p19[0]) < 1e-3 and p1[1] > p19[1], (p1, p19)
    assert abs(p20[0] - p37[0]) < 1e-3 and p20[1] > p37[1], (p20, p37)
    assert p20[0] > p1[0] + 2.0, (p1, p20)
    sh = sorted((p for p in placed.footprint("J19").pads if p.num == "SH"), key=lambda p: p.y)
    assert len(sh) == 2 and sh[0].y < p37[1] and sh[1].y > p1[1], [(p.x, p.y) for p in sh]
    r = placed.at("R224.1")
    assert r[1] > sh[1].box[3] and abs(r[0] - sh[1].x) < 1.0, (r, sh[1].x)


def shell_run():
    """ACCESIO_SHELL's run (rev B fiber): from inside the north shell east to 0.85 mm past
    row 2's pads (N-13's 0.6 mm plus the half width and a margin), south past row 2, and west
    into the south shell; then the south shell straight on to R224.1. Two polylines."""
    arrangement()
    sh = sorted((p for p in placed.footprint("J19").pads if p.num == "SH"), key=lambda p: p.y)
    row2 = [placed.box(f"J19.{k}") for k in range(20, 38)]
    x_s = round(max(b[2] for b in row2) + 0.85, 2)
    xi = round(sh[0].x + 1.0, 2)
    rx, ry = placed.at("R224.1")
    run = [(xi, sh[0].y), (x_s, sh[0].y), (x_s, sh[1].y), (xi, sh[1].y)]
    tail = [(round(rx, 2), sh[1].y + 1.0), (round(rx, 2), ry)]
    return run, tail


def fixed():
    return []


def nets(board_nets):
    return [n for n in board_nets if n in NETS]


def zones():
    return []


def layers(net):
    return AN if net.startswith("A_") else (F, B)


def order(nets):
    return []


DAC_MY = 2.6     # a DAC's column reaches this far north and south of its pin rows


def dac_boxes():
    """Each DAC's column (ruling 189 (b)): its pads' box, DAC_MY north and south and between
    the split and LANE_X, where its outputs (*_DACO) leave their pins. North of each DAC
    stage 7's package crossings run on L6 at y 142.75, 143.5 and 144.45 (U80's frame), so
    a via there stands north of the first, 2.0 mm off the pin row and more."""
    out = []
    for u in DACS:
        bs = [placed.box(f"{q.ref}.{q.num}") for q in placed.pads_of(u)]
        out.append((chk.SPLIT_X, min(b[1] for b in bs) - DAC_MY,
                    LANE_X, max(b[3] for b in bs) + DAC_MY))
    return out


def lane_avoid(net):
    """Ruling 172 (b), 189 (b): where an A_* track or via of this stage may not go: west of
    LANE_X, but for a DAC's own output (*_DACO) inside its DAC's column (dac_boxes()), whose
    track centres keep 0.15 mm east of the split (the pads' copper starts 0.065 mm east of
    it)."""
    from hardware.gen.route.search import rect_area
    H = chk.BOARD_H
    if net not in DACO:
        return [rect_area(-1.0, -1.0, LANE_X, H + 1.0, AN)]
    out = [rect_area(-1.0, -1.0, chk.SPLIT_X + 0.15, H + 1.0, AN)]
    y = -1.0
    for x0, y0, x1, y1 in sorted(dac_boxes(), key=lambda b: b[1]):
        out.append(rect_area(chk.SPLIT_X, y, LANE_X, y0, AN))
        y = y1
    out.append(rect_area(chk.SPLIT_X, y, LANE_X, H + 1.0, AN))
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
SERP_MIN_A = 0.3        # a bump's smallest amplitude (a 0.25 mm track's own width and more)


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
                if A < SERP_MIN_A or A > 3.0:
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


def span_bump(ctx, net, extra, say, inset=0.4):
    """Lengthen `net` by `extra` mm with one square bump across the whole of a segment too
    short for a serpentine (its legs `inset` mm in from the segment's ends), the smallest
    amplitude that fits. Returns the mm added (0 if none fits)."""
    from hardware.gen.route.stage import norm_track
    res = ctx.result
    A = round(extra / 2 / 0.05) * 0.05
    if A < SERP_MIN_A or A > 3.0:
        return 0.0
    best = None
    for i, t in enumerate(res.tracks):
        if t["net"] != net:
            continue
        w = t["width"]
        for j, (a, b) in enumerate(zip(t["pts"], t["pts"][1:])):
            S = math.dist(a, b)
            if S < 2 * inset + w + 0.2:
                continue
            ux, uy = (b[0] - a[0]) / S, (b[1] - a[1]) / S
            p0 = (a[0] + ux * inset, a[1] + uy * inset)
            p1 = (b[0] - ux * inset, b[1] - uy * inset)
            # only the stretch between the bump's legs is replaced
            if _touches_interior(res, ctx.grid, net, i, p0, p1, w):
                continue
            for side in (1, -1):
                nx, ny = -uy * side, ux * side
                pts = [tuple(a), p0, (p0[0] + nx * A, p0[1] + ny * A),
                       (p1[0] + nx * A, p1[1] + ny * A), p1, tuple(b)]
                pts = [(round(x, 4), round(y, 4)) for x, y in pts]
                if best is None and polyline_free(ctx.grid, net, w, t["layer"], pts):
                    best = (i, j, pts)
    if best is None:
        say(f"  {net}: no bump fits for {extra:.2f} mm")
        return 0.0
    i, j, pts = best
    t = res.tracks[i]
    new = t["pts"][:j] + [list(q) for q in pts] + t["pts"][j + 2:]
    res.tracks[i] = norm_track({"net": net, "layer": t["layer"], "width": t["width"],
                                "pts": new})
    ctx.grid.add_copper(res)
    say(f"  {net}: bump across a segment, amplitude {A:.2f} mm, +{2 * A:.2f} mm")
    return 2 * A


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
            for frac in (1.0, 0.75, 0.5):
                if span_bump(ctx, short, d * frac, say):
                    break
            else:
                return


# ---- the -12V plane ------------------------------------------------------------------------
def neg12_via_avoid(inset=1.0):
    """Everywhere but stage 2's -12V tree (neg12_rects(), its rectangles named there, not
    indexed), `inset` mm in: a branch's via there is on its plane. The complement of the
    union of the shrunk rectangles, as rectangles over the union's grid."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages.s02_planes import neg12_rects
    rs = [(x0 + inset, y0 + inset, x1 - inset, y1 - inset) for x0, y0, x1, y1 in neg12_rects()
          if x1 - x0 > 2 * inset and y1 - y0 > 2 * inset]
    W, H = chk.BOARD_W + 1.0, chk.BOARD_H + 1.0
    xs = sorted({-1.0, W} | {v for r in rs for v in (r[0], r[2])})
    ys = sorted({-1.0, H} | {v for r in rs for v in (r[1], r[3])})
    out = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if not any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in rs):
                out.append(rect_area(xs[i], ys[j], xs[i + 1], ys[j + 1], (F, B)))
    return out


# S-8 (NECK_FLOOR 2.0 mm): another net's via in the -12V plane voids a disc of about
# NEG12_VOID_R round its centre on In4. In a rectangle W wide (stage 2's tree: every one a
# bridge), vias along one edge only, their centres within W - NEG12_SIDE of it, leave the far
# side at least NEG12_SIDE - NEG12_VOID_R = 2.15 mm wherever they stand, and two of them
# cannot close both sides (driver run 1's and the first band's lesson: one via near each edge
# at the same x). So in a rectangle under 2 * NEG12_SIDE wide, no other net's via from W -
# NEG12_SIDE off its north (a row) or west (a column) edge to NEG12_VOID_R past its far edge.
NEG12_VOID_R = 0.6
NEG12_SIDE = 2.0 + NEG12_VOID_R + 0.15


# ruling 189 (d): a via-free lane down the middle of a wider -12V rectangle, and of the
# +12V strip between two parallel -12V rectangles under STRIP_MAX apart; 3.6 mm leaves 2.4 mm
# of plane past the 0.6 mm voids of vias on both sides of it (driver run 2: U89's escapes
# across the -12V column, and four vias across the +12V strip at x 265 to 268.5, each left
# its plane 1.9 mm, under stage 2's NECK floor of 2.0)
NEG12_LANE = 3.6
STRIP_MAX = 12.0


def neg12_via_bands():
    """Where another net's via may not stand in the -12V tree (neg12_rects()) and the +12V
    strips between its parallel rectangles, on In4: [Area]."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages.s02_planes import neg12_rects
    out = []
    rects = [tuple(r[:4]) for r in neg12_rects()]
    half = NEG12_LANE / 2
    for x0, y0, x1, y1 in rects:
        w, h = x1 - x0, y1 - y0
        W = min(w, h)
        if W >= 2 * NEG12_SIDE:     # wide: a lane down its middle
            if h <= w:
                c = (y0 + y1) / 2
                out.append(rect_area(x0, c - half, x1, c + half, (F, B)))
            else:
                c = (x0 + x1) / 2
                out.append(rect_area(c - half, y0, c + half, y1, (F, B)))
            continue
        lo = max(W - NEG12_SIDE, 0.0)
        if h <= w:      # a row: vias only along its north edge
            out.append(rect_area(x0, y0 + lo, x1, y1 + NEG12_VOID_R, (F, B)))
        else:           # a column: only along its west edge
            out.append(rect_area(x0 + lo, y0, x1 + NEG12_VOID_R, y1, (F, B)))
    for a in rects:
        for b in rects:
            ax0, ay0, ax1, ay1 = a
            bx0, by0, bx1, by1 = b
            # +12V between a row a and the row b south of it, where they overlap in x
            gap = by0 - ay1
            lx0, lx1 = max(ax0, bx0), min(ax1, bx1)
            if ax1 - ax0 >= ay1 - ay0 and bx1 - bx0 >= by1 - by0 and 0 < gap < STRIP_MAX \
                    and lx1 > lx0:
                c = (ay1 + by0) / 2
                out.append(rect_area(lx0, c - half, lx1, c + half, (F, B)))
            # and between a column a and the column b east of it, where they overlap in y
            gap = bx0 - ax1
            ly0, ly1 = max(ay0, by0), min(ay1, by1)
            if ay1 - ay0 > ax1 - ax0 and by1 - by0 > bx1 - bx0 and 0 < gap < STRIP_MAX \
                    and ly1 > ly0:
                c = (ax1 + bx0) / 2
                out.append(rect_area(c - half, ly0, c + half, ly1, (F, B)))
    return out


def route(ctx):
    from hardware.gen.route.search import Copper, ViaSite, rect_area, route_connection
    from hardware.gen.route.stage import pads_of
    say = print
    t0 = time.time()
    grid = ctx.grid
    P = {p.key: p for p in grid.pads}

    def body(ref):
        """The rectangle between a SOIC-8's two pad columns: an input enters its pin from the
        outer end, so the other input keeps its inner end."""
        ps = pads_of(grid, ref)
        xw = max(p.bbox[2] for p in ps if p.num in ("1", "2", "3", "4"))
        xe = min(p.bbox[0] for p in ps if p.num in ("5", "6", "7", "8"))
        ys = [p.at[1] for p in ps]
        return rect_area(xw + 0.05, min(ys) - 1.0, xe - 0.05, max(ys) + 1.0, (F,))

    def tree(net, lays=None, **kw):
        lays = layers(net) if lays is None else lays
        if net.startswith("A_"):
            kw["avoid"] = list(kw.get("avoid") or []) + lane_avoid(net)
        # S-8: no via of another net in the -12V plane's rows' middle bands
        kw["via_avoid"] = list(kw.get("via_avoid") or []) + neg12_keep
        t = time.time()
        bad = ctx.route_net(grid, ctx.result, net, lays, ctx.earlier_nets, **kw)
        say(f"  {net}: {'ok' if not bad else 'FAILED ' + str(bad)} {time.time() - t:.1f}s "
            f"{net_len(ctx.result, net):.1f} mm {net_vias(ctx.result, net)} vias")
        if bad:
            ctx.failed[net] = bad
        return not bad

    def beside(leg_net, clamp_net, r=BESIDE_R, m=BESIDE_M, entry=0.25):
        """K-15 at the receiver (ruling 103, re-cut by ruling 189 (c)): where an eye's clamp
        node may run once its leg is laid. Outside the box m round the leg's copper and pads
        it is free; inside, only within r of the leg (on any layer, so under it too), and in
        an entry along the clamp's own receiver pin's row, from the pin straight away from the
        receiver, `entry` mm either side of the row. On the fiber board the leg's 1k (R225 to
        R230) stands west of the receiver's pin 2 with ACCESIO_AGND on its outer pad, so the
        clamp comes in under it along pin 3's row and passes the whole leg within K-15's
        1.6 mm."""
        segs = [(a, b) for t in ctx.result.tracks if t["net"] == leg_net
                for a, b in zip(t["pts"], t["pts"][1:])]
        pads = [p for p in grid.pads if p.net == leg_net]
        xs = [q[0] for s_ in segs for q in s_] + [p.at[0] for p in pads]
        ys = [q[1] for s_ in segs for q in s_] + [p.at[1] for p in pads]
        x0, y0, x1, y1 = min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m
        lay = (F, B, I2)
        out = [rect_area(-1.0, -1.0, 1e3, y0, lay), rect_area(-1.0, y1, 1e3, 1e3, lay),
               rect_area(-1.0, y0, x0, y1, lay), rect_area(x1, y0, 1e3, y1, lay)]
        out += [seg_area(a, b, r, lay) for a, b in segs] + [seg_area(p.at, p.at, r, lay)
                                                            for p in pads]
        rcv = [p for p in pads if p.ref.startswith("U")][0]
        pin = [p for p in grid.pads if p.net == clamp_net and p.ref == rcv.ref][0]
        cx = sum(q.at[0] for q in pads_of(grid, rcv.ref)) / len(pads_of(grid, rcv.ref))
        sx = 1.0 if pin.at[0] > cx else -1.0
        reach = 2 * m + (x1 - x0)
        out.append(seg_area(pin.at, (pin.at[0] + sx * reach, pin.at[1]), entry, lay))
        return out

    def neg12(d, avoid=None):
        """The -12V branch to clamp diode d's pad 1 (Notes from R3): on F.Cu to its own via
        in the -12V plane; where F.Cu is walled, a via beside the pad and B.Cu to a second
        via in the plane."""
        p = P[f"{d}.1"]
        va = neg12_via_avoid()
        path = route_connection(grid, "-12V", [p], [ViaSite()], (F,), allow_via=False,
                                via_avoid=va, max_cost=30.0, avoid=avoid)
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
                [ViaSite()], (B,), allow_via=False, via_avoid=va, max_cost=60.0, avoid=avoid)
            if path is not None:
                ctx.result.add_path(path)
                grid.add_copper(ctx.result)
                say(f"  -12V {p.key}: via and B.Cu, "
                    f"{sum(plen(t['pts']) for t in hop.tracks() + path.tracks()):.1f} mm")
                return
        ctx.failed.setdefault("-12V", []).append(p.key)
        say(f"  -12V {p.key}: FAILED")

    neg12_keep = neg12_via_bands()
    # no signal via within 1.5 mm of a clamp diode's -12V pad, whose branch comes in step 3,
    # and each one's way out (an F.Cu stub to a via site, escape.ways) reserved till then
    d_keep = [seg_area(P[f"{d}.1"].at, P[f"{d}.1"].at, 1.5) for d in CLAMP_DIODES]
    from hardware.gen.route.stages.escape import ways
    d_ways = ways(ctx, {f"{d}.1" for d in CLAMP_DIODES}, 3.0)

    # the hub chain's parts: the ways out of their other pads (later stages' nets, and the
    # filter and photodiode outputs, which go last), reserved while this stage's short nets
    # are laid
    # (and U77, the mic 2 buffer, whose -12V pin 11 a probe walled between two of this
    # stage's F.Cu runs)
    hub_parts = {"U88", "U89", "U117", "U115", "U118", "U77"}
    prot = {p.key: (p.net, ways(ctx, {p.key}, 3.0)) for p in grid.pads
            if p.ref in hub_parts and p.net
            and (p.net not in COMPLETE or p.net in PD_DAC or p.net in RCF_OUT)}
    # and each filter output's way out of its receiver's end (U24 to U27's pin 3 and the
    # RC's capacitor beside it), the receivers' bodies kept out
    bodies = [body(r_) for r_ in RCF_U]
    for p in grid.pads:
        if p.net in RCF_OUT and p.ref != "U115":
            prot[p.key] = (p.net, ways(ctx, {p.key}, 3.0, avoid=bodies))
    protect = [a for _n, w in prot.values() for a in w]

    def protect_but(net):
        return [a for n, w in prot.values() if n != net for a in w]
    say(f"  protected {len(protect)} areas round {len(prot)} of the hub chain's other pads")

    # the dividers' four nets each first (local, on F.Cu with no via, K-23/vias: equal
    # counts), then each leg the same length as its twin: the shorter lengthened by a
    # serpentine
    for m_ in MISC:
        for s in ("DIV", "SHLD_DIV", "MID", "SHLD_MID"):
            tree(f"A_{m_}_{s}", (F,), allow_via=False)
    for m_ in MISC:
        match(ctx, f"A_{m_}_MID", f"A_{m_}_SHLD_MID", say)
        match(ctx, f"A_{m_}_DIV", f"A_{m_}_SHLD_DIV", say)

    # 1. the eye inputs from J19's row 2, the legs, the clamps' -12V branches, the clamp
    #    nodes, then J19's ground
    for n in DAC:
        tree(n, avoid=d_ways, via_avoid=d_keep)
    for n in EYE_INN:
        tree(n, (F,), allow_via=False)
    keep = []
    for r_ in EYE_U:
        ps = pads_of(grid, r_)
        x0 = min(p.bbox[0] for p in ps)
        p2, p3 = pads_of(grid, r_, "2")[0], pads_of(grid, r_, "3")[0]
        x1 = max(p.bbox[2] for p in ps)
        keep.append(rect_area(x0 - 1.5, p2.bbox[1] - 0.6, body(r_).bbox[2],
                              p3.bbox[3] + 0.6, (F, B)))
        keep.append(rect_area(x1, min(p.bbox[1] for p in ps) - 0.3, x1 + 1.25,
                              max(p.bbox[3] for p in ps) + 0.3, (F,)))
    for d in CLAMP_DIODES:
        neg12(d, keep)

    # each filter receiver's "+" pin 3 entered from the outer end (step 4): its way in from
    # its RC's capacitor reserved on F.Cu, and its body kept out, while the clamps, J19's
    # ground and the hub chain are laid
    rcf_in = []
    for r_ in RCF_U:
        p3 = pads_of(grid, r_, "3")[0]
        rcf_in.append(rect_area(p3.bbox[0] - 1.8, p3.bbox[1] - 0.3, body(r_).bbox[2],
                                p3.bbox[3] + 0.3, (F,)))
        rcf_in.append(body(r_))

    def field(r_, m=0.6):
        ps = pads_of(grid, r_)
        return rect_area(min(p.bbox[0] for p in ps) - m, min(p.bbox[1] for p in ps) - m,
                         max(p.bbox[2] for p in ps) + m, max(p.bbox[3] for p in ps) + m, (F,))
    # J19's ground's way out of each leg's 1k (its outer pad), reserved while the clamps
    # are laid (they pass the 1k's on their way in, and walled R230.1 on a probe)
    acc_ways = ways(ctx, {p.key for p in grid.pads if p.net == "ACCESIO_AGND"
                          and p.ref.startswith("R") and p.ref != "R27"}, 3.0)
    for n in EYE_CLAMP:
        u = [p.ref for p in grid.pads if p.net == n and p.ref.startswith("U")]
        # K-15 (ruling 103, 189 (c)): beside its eye leg, in along the clamp pin's row
        tree(n, avoid=[body(r_) for r_ in EYE_U] + [field(r_) for r_ in EYE_U if r_ not in u]
             + protect + rcf_in + acc_ways, within=beside(n.replace("_CLAMP", "_INN"), n))
    tree("ACCESIO_AGND", layer_cost={F: 1.5}, avoid=protect + rcf_in)
    # 2. the hub chain's short nets
    for n in SPARES:
        tree(n, (F,), allow_via=False)
    # each DAC row's east pair first: its track turns east nearest the row, and the west pair
    # goes round it (or under it on In2.Cu)
    daco = sorted(DACO, key=lambda n: -max(p.at[0] for p in grid.pads
                                             if p.net == n and p.ref in DACS))
    for n in daco + SW_OUT + RCF_INNER + LB_INNER + MIC:
        tree(n, avoid=d_ways + protect + rcf_in, via_avoid=d_keep)
    # 4. the filter outputs into the receivers' "+" pin 3, from the outer end
    for n in RCF_OUT:
        tree(n, avoid=[body(r_) for r_ in RCF_U + EYE_U] + protect_but(n), via_avoid=d_keep)
    # 5. the photodiodes' RC nodes at U32, then the switch outputs north to them
    for n in PD_RC1:
        tree(n, avoid=protect_but(n))
    # the two longest runs of the stage (U89 to U32, 170 mm) on L3: on L1 they wall the pads
    # they pass (U55's east row) off their F.Cu ways out
    for n in PD_DAC:
        tree(n, avoid=protect_but(n), layer_cost={F: 4.0})
    # 6. ACCESIO_SHELL: one straight run from the north shell to the south, east of row 2,
    #    and the south shell on to R224.1
    w_sh = ctx.rules.width("ACCESIO_SHELL")
    for pts in shell_run():
        if polyline_free(grid, "ACCESIO_SHELL", w_sh, F, pts):
            ctx.result.add_track("ACCESIO_SHELL", F, w_sh, pts)
            grid.add_copper(ctx.result)
            say(f"  ACCESIO_SHELL: straight run {pts[0]}-{pts[-1]}")
    tree("ACCESIO_SHELL", (F, B))
    say(f"stage 8: {time.time() - t0:.0f} s, failed {sorted(ctx.failed)}")
    # the escape probe (stages 4, 6 and 7's): no later stage walled off
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    from hardware.gen.route.stages.s07_split_crossings import PRE_STUCK
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe()
    stuck += [k for k in probe_near(ctx, line) if k not in PRE_STUCK]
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
    """The shared escape probe (escape.probe_near), for this stage's COMPLETE."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, COMPLETE, near=PROBE_NEAR, track=PROBE_TRACK)
