"""Stage 12 (task R13): the rail branches and the fan pair, routing-brief §3 step 12 (N-6, G-24,
N-3, P-14). The last copper of the board: after it every net is complete.

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm of
an SMD pad (N-16); the rails' branches 0.4 mm (N-6, RAIL_BRANCH), the grounds' 0.2 mm (their
class), the fan pair 0.8 mm (N-3, FAN); nothing crosses x = 170 or y = 165 east of it (stage
7's walls, G-10, B-17); no via in stage 9's NO_VIA areas but the reserved sites stage 9 laid
there for this stage; no In1.Cu copper (S-6: stage 9's -12V branches are its only signal
tracks); In2.Cu only in FAN_RTN's named area (stage 11's FAN_HOP).

HAND-PLANNED (fixed()): the ways the earlier stages held for this one, laid as they were held,
so that their stubs and vias are the ones the earlier stages' tests keep free:
- stage 9's rail sites on every mux (pins 1, 12 and 18: rail_sites()) and its 32 bank bypass
  pads' sites (cap_sites()), C99.2's from the south (its north end stays via-free, Notes from R8);
- stage 10's PROTECT_WAYS, U76.9's one way to (182.0, 68.45) among them;
- stage 11's r13_sites(): the driver pairs' rail pins, U11.10 and U11.19 (N-13's U11
  exemption), R13_WAYS, LATE_WAYS (U15.1) and CORNER_WAYS (C154.2, C27.2), and its
  R13_ROUTES (R113.1 to R116.1's pad, 0.4 mm, south of C154.2's via); and POCKET, R116.1's and
  R119.1's ways on from there to the +3V3 plane;
- stage 11's FAN_HOP: FAN_RTN from NT2.1 on F.Cu to a via in its pocket, north on In2.Cu,
  1.0 mm, in FAN_RTN_IN2_AREA, to a via at (161.6, 90.0).

THE FAN PAIR (fan(), the user's decision of 2026-11-29, floorplan Open question 6): FAN_12V
from D44 and its capacitors, FAN_RTN from NT2 (G-3: its only tie to DGND) and the capacitors, to
J52 and J53 beside the inlet and J54 and J55 at the left edge (P-14), on the outer layers at
N-3's 0.8 mm, inside the DGND region (G-24: x < 170, never over AGND). FAN_RTN runs in a
corridor along FAN_12V (FAN_PAIR_MM), so that the two are a pair.

THE RAIL AND GROUND PADS (stubs()): every other SMD pad of +12V, -12V, +5V, +3V3, AGND, DGND and
INTAN_GND with no copper of its own: an F.Cu stub of at most STUB_MAX mm (the escape probe's
way, escape.way) to a via that stands inside its own plane's fill (fill_ok(): the via's copper
0.35 mm inside, on the board through stage 11), so that the via reaches the plane. A
straddler's pad leaves from its outer end (stage 4's fences, B-13-ALL). Pads with no such way
(LONG) are routed on the outer layers to their net's copper.

THE PLANES (plane_check()): no via of this stage may cut a plane: every plane's first split
stays above NECK_FLOOR, but at the necks the earlier stages' rulings accepted (ACCEPTED_NECKS),
and each pour is one island. Where a via made a neck it is held out (NECK_KEEPS), found by
taking the vias out one at a time and measuring again.

COMPLETE: the nine nets left for this stage. DUE: G-3 (FAN_RTN's one tie, never flooded),
from R3 already, which the fan pair's copper is the first to bear on.

FAB FIX ROUND 1 (2026-12-05): the vias stages 10 and 11 took out of their own pads' rings
(pad_vias.py) keep their places in this stage's grid (pad_vias.hold_removed), so the search
lays what it laid before.
"""
from __future__ import annotations

import math
import time

STAGE = 12
NAME = "rails-fan"
DUE = ["G-3"]

F, B, I1, I2 = "F.Cu", "B.Cu", "In1.Cu", "In2.Cu"
VIA = {"size": 0.6, "drill": 0.3}
W_RAIL = 0.4                          # N-6
W_GND = 0.2                           # the grounds' class (Default)
W_FAN = 0.8                           # N-3
RAILS = ("+12V", "-12V", "+5V", "+3V3")
PLANE = {"+12V": I2, "-12V": I2, "+5V": I2, "+3V3": I2,
         "AGND": I1, "DGND": I1, "INTAN_GND": I1}
NETS = sorted(list(PLANE) + ["FAN_12V", "FAN_RTN"])
COMPLETE = NETS


def _r(v):
    v = round(float(v), 4)
    return 0.0 if v == 0 else v


def _t(net, pts, width, layer=F):
    return {"track": {"net": net, "layer": layer, "width": _r(width),
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, at):
    return {"via": {"net": net, "at": [_r(at[0]), _r(at[1])], **VIA}}


def width(net):
    if net in ("FAN_12V", "FAN_RTN"):
        return W_FAN
    return W_RAIL if net in RAILS else W_GND


# ---- the ways the earlier stages held ---------------------------------------------------------
def held() -> dict:
    """{pad key: [fixed pieces]}: every way an earlier stage held for this one."""
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages import s10_comparators as s10
    from hardware.gen.route.stages import s11_remaining_digital as s11
    out = {}
    for (mux, key), parts in s9.cap_sites().items():
        out[key] = [dict(p) for p in parts]
    for (mux, pin), (net, w, pts, via) in s9.rail_sites().items():
        out[f"{mux}.{pin}"] = [_t(net, pts, w), _v(net, via)]
    for key, (net, w, pts, via) in s10.PROTECT_WAYS.items():
        out[key] = [_t(net, pts, max(w, width(net))), _v(net, via)]
    for key, (net, pts, via) in s11.r13_sites().items():
        if key in REPLACED:
            continue
        out[key] = [_t(net, pts, width(net)), _v(net, via)]
    for key, (net, pts, via) in REPLACED.items():
        out[key] = [_t(net, pts, width(net)), _v(net, via)]
    for key, (net, w, pts, via) in getattr(s11, "R13_ROUTES", {}).items():
        out[key] = [_t(net, pts, max(w, width(net)))] + ([_v(net, via)] if via else [])
    for key, pieces in POCKET.items():
        out[key] = [_t(net, pts, w, layer) for net, layer, w, pts in pieces[0]] + \
            [_v(net, at) for net, at in pieces[1]]
    return out


# The corner under U11/U73 (task R13-corner, the user's decision of 2026-12-03): stage 11's
# negotiation holds C154.2's and C27.2's stubs (CORNER_WAYS, in r13_sites()) and R113.1's 0.4 mm
# F.Cu route to R116.1's pad (R13_ROUTES), which held() lays. R113.1's +3V3 then reaches the
# plane only through R116.1, so R116.1 takes a way of its own (else the two pads are an island
# of +3V3; todo_pads() would count R116.1 joined by R113.1's route ending in it): F.Cu to a via
# north-east of it, B.Cu north to R119.1's way; and R119.1 (+3V3, the next pull-up) goes to the
# +3V3 plane at 0.4 mm, by a via and a plane via at (88.6, 149.5) inside its fill (+3V3's In2.Cu
# fill ends at y 150 here; In2.Cu under the corner is +5V). Each found by the search on the board
# through stage 11 with every held way laid, at 0.4 mm (N-6): R116.1's by
# scratchpad/r13b/tools/r116.py, as task R13-corner found it. {pad: ([(net, layer, width,
# points)], [(net, via)])}
POCKET = {
    "R116.1": ([("+3V3", F, 0.4, [(93.6, 161.1), (94.4, 160.3)]),
                ("+3V3", B, 0.4, [(94.4, 160.3), (95.05, 159.65), (95.05, 150.2)])],
               [("+3V3", (94.4, 160.3))]),
    "R119.1": ([("+3V3", F, 0.4, [(88.9, 152.15), (89.4, 152.15), (91.5, 150.05), (94.1, 150.05)]),
                ("+3V3", B, 0.4, [(94.1, 150.05), (95.15, 150.05), (95.6, 149.6), (95.6, 149.0),
                                  (95.15, 148.55), (91.2, 148.55), (90.25, 149.5), (88.6, 149.5)])],
               [("+3V3", (94.1, 150.05)), ("+3V3", (88.6, 149.5))]),
}


# A held way this stage does not take, and the way it takes instead (by measurement):
# - U6.20 (+3V3), stage 11's R13_WAYS site (110.7, 36.25), walls U6.19 (DGND, the buffer's
#   second output enable), whose one way out of its pin field is north-east to a via at
#   (110.6, 35.95), 0.32 mm from that site: with the site laid, U6.19 has no stub at all, on
#   either layer, and with it not laid both pins have one (U6.20 south-east to (110.8, 37.95),
#   inside the +3V3 pour's strip). Stage 11 held the site free of its own copper, and the escape
#   probe saw U6.19 reach a via with the site not laid, so the two were never tried together.
#   U6.19's via is taken on east along its lane to (111.5, 35.95): at (110.6, 35.95) it stood
#   in one column with stage 11's EVT_D10_PI via (109.95, 38.2), and the +3V3 strip (In2.Cu,
#   y 34 to 40) between them split at 1.5 mm (plane_check).
# - U8.20, U9.20 and U10.20 (+5V, the driver pairs' supply pins): stage 11 held each pair's
#   pin-20 stub for a 0.2 mm track, straight west at the pin's y to a via 1.4 mm out, 0.65 mm
#   (centres) south of pin 19's held DGND via. At N-6's 0.4 mm that stub stands 0.15 mm from
#   the via (DRC: clearance 0.2). The same via, reached 0.075 mm further south: 0.225 mm (the
#   search's way at 0.4 mm with every other held way laid, scratchpad/r13b/tools/pin20.py).
# - U11.19 (DGND, U11's pin by its panel-net pins 18 and 17): stage 11's site via at
#   (79.75, 159.275) is 0.48 mm from pin 18 (PD1_COMP_TPC, a panel net), under N-13's 0.6 mm
#   (DRC; N-13's U11 exemption covers the pads' fan-out tracks, not a via, and u11_exposures
#   counts a via as a fault). 0.3 mm further west, (79.45, 159.275), it is 0.695 mm from
#   pin 18's copper and 1.3 mm from PD2_COMP_TPC's run at y 157.975.
REPLACED = {
    "U6.19": ("DGND", [(109.2, 36.25), (109.65, 35.8), (111.35, 35.8), (111.5, 35.95)],
              (111.5, 35.95)),
    "U6.20": ("+3V3", [(110.05, 37.2), (110.8, 37.95)], (110.8, 37.95)),
    "U8.20": ("+5V", [(80.45, 118.0), (79.1, 118.0), (79.05, 117.95)], (79.05, 117.925)),
    "U9.20": ("+5V", [(80.45, 142.0), (79.1, 142.0), (79.05, 141.95)], (79.05, 141.925)),
    "U10.20": ("+5V", [(80.45, 174.5), (79.1, 174.5), (79.05, 174.45)], (79.05, 174.425)),
    "U11.19": ("DGND", [(80.45, 159.275), (79.45, 159.275)], (79.45, 159.275)),
}


def fan_hop() -> list:
    from hardware.gen.route.stages import s11_remaining_digital as s11
    out = []
    for layer, pts, via, w in s11.fan_hop():
        out += [_t("FAN_RTN", pts, w, layer), _v("FAN_RTN", via)]
    return out


def fixed() -> list[dict]:
    h = held()
    out = []
    for key in sorted(h):
        out += h[key]
    return out + fan_hop() + fan_diag()


def zones() -> list[dict]:
    return []


def nets(board_nets):
    """None for the driver's default loop: route(ctx) lays the stage's nets."""
    return []


def layers(net):
    return (F, B)


def order(nets):
    return []


# ---- where a via reaches its plane --------------------------------------------------------------
STUB_MAX = 5.0          # the escape probe's way (escape.PROBE_TRACK)
FILL_MARGIN = 0.35      # a via's copper (0.3) and a little inside its own plane's fill
FILL_STEP = 0.25        # the via-site raster


def _placed(ctx):
    from hardware.gen.route.stages import s11_remaining_digital as s11
    return s11.placed_board(ctx)


def _rings(fill, box):
    """The rings (outlines and holes) of a fill whose bounding box meets `box`."""
    import numpy as np
    out = []
    for poly in fill:
        for ring in poly:
            a = np.asarray(ring, dtype=float)
            if (a[:, 0].max() < box[0] or a[:, 0].min() > box[2] or a[:, 1].max() < box[1]
                    or a[:, 1].min() > box[3]):
                continue
            out.append(a)
    return out


def _inside(pts, rings):
    """Even-odd over every ring: inside a fill (an outline and not a hole)."""
    import numpy as np
    x, y = pts[:, 0], pts[:, 1]
    inside = np.zeros(len(pts), dtype=bool)
    for a in rings:
        ax, ay = a[:, 0], a[:, 1]
        bx, by = np.roll(ax, -1), np.roll(ay, -1)
        for k in range(len(a)):
            c = (ay[k] > y) != (by[k] > y)
            if not c.any():
                continue
            with np.errstate(divide="ignore", invalid="ignore"):
                xi = ax[k] + (y - ay[k]) * (bx[k] - ax[k]) / (by[k] - ay[k])
            inside ^= c & (x < xi)
    return inside


def fill_ok(fill, cx, cy, half, step=FILL_STEP, margin=FILL_MARGIN):
    """(xs, ys, ok[j, i]): on a raster round (cx, cy), where a via's copper lies inside the
    fill, `margin` from its edge (its centre and eight points round it)."""
    import numpy as np
    n = int(math.ceil(half / step))
    xs = cx + step * np.arange(-n, n + 1)
    ys = cy + step * np.arange(-n, n + 1)
    gx, gy = np.meshgrid(xs, ys)
    rings = _rings(fill, (cx - half - 1, cy - half - 1, cx + half + 1, cy + half + 1))
    ok = np.ones(gx.shape, dtype=bool)
    for a in [None] + [2 * math.pi * k / 8 for k in range(8)]:
        dx, dy = (0.0, 0.0) if a is None else (margin * math.cos(a), margin * math.sin(a))
        pts = np.stack([(gx + dx).ravel(), (gy + dy).ravel()], axis=1)
        ok &= _inside(pts, rings).reshape(gx.shape)
    return xs, ys, ok


def fill_avoid(fill, cx, cy, half, step=FILL_STEP):
    """via_avoid areas: every raster cell round (cx, cy) where a via would miss the fill, as
    one rectangle per run of such cells in a row, and the frame beyond the raster."""
    from hardware.gen.route.search import rect_area
    xs, ys, ok = fill_ok(fill, cx, cy, half, step)
    h = step / 2
    out = []
    for j, y in enumerate(ys):
        i = 0
        while i < len(xs):
            if ok[j, i]:
                i += 1
                continue
            k = i
            while k + 1 < len(xs) and not ok[j, k + 1]:
                k += 1
            out.append(rect_area(xs[i] - h, y - h, xs[k] + h, y + h, (F, B)))
            i = k + 1
    x0, y0, x1, y1 = xs[0] - h, ys[0] - h, xs[-1] + h, ys[-1] + h
    out += [rect_area(-1.0, -1.0, 431.0, y0, (F, B)), rect_area(-1.0, y1, 431.0, 241.0, (F, B)),
            rect_area(-1.0, y0, x0, y1, (F, B)), rect_area(x1, y0, 431.0, y1, (F, B))]
    return out


def plane_fills(ctx):
    from hardware.gen.route import plane_necks
    return plane_necks.fills(_placed(ctx), list(ctx.earlier) + [ctx.result],
                             [f"{n}:{l}" for n, l in sorted(PLANE.items())])


# ---- where no via of this stage goes ------------------------------------------------------------
# Stage 9's NO_VIA (the planes' passages at the mux bank and J36), stage 11's via keeps (the
# NORTH_BAND over J3, the LED sides' canyon, and the boxes that closed its necks), C99.2's north
# end (Notes from R8) and NECK_KEEPS: the boxes this stage's own vias are held out of, each
# found by measurement (plane_check): (x0, y0, x1, y1, the plane's net, whose own vias may
# stand there, since they cut no hole in it).
C99_NORTH = (201.2, 146.0, 203.2, 149.45)
# The LED sides' canyon south of stage 11's two keeps, by the U60/U61 optocouplers and the
# U10/U11 pairs (x 72.65 to 75.3, y 155.8 to 169 split off DGND at 1.3 mm with this stage's
# +5V vias in its middle): held as stage 11 holds the other two, vias at x 73.9 or less and
# x 77.0 or more.
CANYON_SOUTH = [(73.9, 146.5, 77.0, 172.5)]
NECK_KEEPS = [
    # +3V3's strip under U5 and U6 (In2.Cu, y 34 to 40): stage 11's output-fan vias (y 38.4 to
    # 39.3) leave it no room for another net's via; a DGND via of U5's, C21's to C23's anywhere
    # in it split it at 1.5 to 1.8 mm (U6.19's, REPLACED, is the one that cannot move)
    (86.5, 33.8, 117.0, 40.2, "+3V3"),
    # DGND in the LED canyon (x 72.7 to 77.8; the +5V pads of the LED resistors in it take
    # their vias in its middle, CANYON_OPEN). Each found by moving or removing the vias of a
    # development route and measuring DGND again (scratchpad/r13b/tools/canyon2.py,
    # canyon3.py), task R13, 2026-12-03:
    # - R146.1's via at (77.05, 148.65) split x 72.7-76.8, y 141.45-150.85 at 1.4 mm;
    (76.6, 148.2, 77.5, 149.1, "DGND"),
    # - R138.1's via north-west of its pad, at (76.05, 136.5) and then (75.55, 136.7), split
    #   x 74.2-77.8, y 136.8-140.7 (5.7 mm2) at 1.4 mm; south of the pad, (75.55, 138.2), it
    #   splits nothing under 1.8;
    (74.9, 135.9, 76.6, 137.0, "DGND"),
    # - R152.1's and R168.1's vias north-west of their pads, in the canyon's east column at
    #   (77.7, 146.3) and (77.7, 147.9), closed the east side of the piece x 72.65-76.87,
    #   y 140.76-151.05 (17.8 mm2), which then split at 1.3 mm between R148.1's via (75.1,
    #   140.75) and R146.1's (77.25, 149.15) and stage 11's column at x 73.8; out of the column
    #   they stand east of the pads, and DGND's canyon first splits at 1.6 mm.
    (77.2, 145.7, 78.1, 148.5, "DGND"),
    # +5V at U1/D3, G-8's main path (the controller's neck ruling: verify it): D42.1's DGND via
    # north-west of its pad, at (145.3, 86.65), alone split the inlet's +5V piece (x 144.6 to
    # 157.3, y 83.6 to 96.3, 100 mm2: C5, C6, D3, R194, TP3, U1.3) at 1.9 mm; held out, the via
    # stands at (146.85, 86.65) and +5V there splits at nothing under 2.0. (J7.1's lane tops,
    # the other +5V neck a via of this stage makes, is R220.1's: held out, R220.1 has no way.)
    (144.85, 86.2, 145.75, 87.1, "+5V"),
]


def keep_boxes(net=None):
    """via_keeps()'s rectangles, as (x0, y0, x1, y1), for checking a point."""
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages import s11_remaining_digital as s11
    e = s11.KEEP_EDGE
    nb = s11.NORTH_BAND
    out = list(s9.NO_VIA) + [(nb[0], nb[1], nb[2], nb[3] + 0.1)] + list(s11.CANYON_KEEPS)
    out += CANYON_SOUTH
    out += [(b[0], b[1], b[2] + e, b[3] + e) for b in
            list(s11.NECK_VIA_KEEPS) + list(s11.J3_NECK_KEEPS)]
    return out + [C99_NORTH] + [b[:4] for b in NECK_KEEPS if net is None or b[4] != net]


def via_keeps(net=None, canyon=True):
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages import s11_remaining_digital as s11
    nb = s11.NORTH_BAND
    out = list(s9.no_via())
    out.append(rect_area(nb[0], nb[1], nb[2], nb[3] + 0.1, (F, B)))
    if canyon:
        out += [rect_area(*b, (F, B)) for b in list(s11.CANYON_KEEPS) + CANYON_SOUTH]
    out += [s11._keep_box(b) for b in list(s11.NECK_VIA_KEEPS) + list(s11.J3_NECK_KEEPS)]
    out.append(rect_area(*C99_NORTH, (F, B)))
    out += [rect_area(*b[:4], (F, B)) for b in NECK_KEEPS if net is None or b[4] != net]
    return out


# ---- the pads -------------------------------------------------------------------------------------
def _ends(ctx):
    """(net, point) of every track end and via of the copper so far."""
    out = []
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            out += [(t["net"], t["pts"][0]), (t["net"], t["pts"][-1])]
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            out.append((v["net"], v["at"]))
    return out


# The star's net ties: stage 3 joins NT1, NT2.2 and NT3.2 to the DGND plane on 2 mm copper, and
# G-8 forbids anything narrower joining them (stage 3's test walks NT1's copper through them).
# NT2.2's pad holds no track end of stage 3's bar, so todo_pads() would give it a 0.2 mm stub.
STAR_REFS = ("NT1", "NT2", "NT3")


def todo_pads(ctx) -> list:
    """The SMD pads of the plane nets with no copper ending in them, by key (the star's net
    ties left out)."""
    ends = {}
    for n, q in _ends(ctx):
        ends.setdefault(n, []).append(q)
    out = []
    for p in sorted(ctx.grid.pads, key=lambda p: p.key):
        if p.net not in PLANE or not p.smd or p.ref in STAR_REFS:
            continue
        x0, y0, x1, y1 = p.bbox
        if any(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in ends.get(p.net, ())):
            continue
        out.append(p)
    return out


# Pads with no stub to their own plane (STUB_MAX, fill_ok): routed on the outer layers to their
# net's copper, vias anywhere the keeps allow (LONG_MAX mm at most).
LONG_MAX = 60.0


def _way(ctx, p, line, keeps, avoid=()):
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    spec = f"{p.net}:{PLANE[p.net]}"
    x0, y0, x1, y1 = p.bbox
    half = STUB_MAX + max(x1 - x0, y1 - y0) / 2 + 0.5
    va = keeps + fill_avoid(ctx.fills[spec], p.at[0], p.at[1], half)
    term = line.term(p.key) if p.ref in LINES else p
    return route_connection(ctx.grid, p.net, [term], [ViaSite()], (F,), allow_via=False,
                            width=width(p.net), max_cost=STUB_MAX,
                            avoid=list(line.fences) + list(avoid), via_avoid=va,
                            max_pops=400_000)


def _reserve(path) -> list:
    """A way's reservation while other pads route (escape.ways' margins)."""
    out = []
    for t in path.tracks():
        out += [(t["pts"][k], t["pts"][k + 1], 0.45, (F,)) for k in range(len(t["pts"]) - 1)]
    end = path.cells[-1][1:]
    out.append((end, end, 0.65, (F, B)))
    return out


def stubs(ctx, line, say=print) -> list:
    """Every todo pad's stub and via (module docstring). Each pad's way alone is found
    first; then, FIRST and then in key order, each pad is laid with every other pad's way
    still to come reserved (and without, if that leaves it none). A pad that had a way alone
    and lost it is repaired: a laid neighbour within REPAIR_MM is taken up, the pad laid, and
    the neighbour laid again (or, if it then has none, put back as it was), nearest first.
    The stubs are soft copper on the grid while this runs, hard in the result. Returns the
    pads with no stub."""
    from hardware.gen.route.stage import RouteResult
    t0 = time.time()
    g = ctx.grid
    kc = {}

    def keeps_of(net):
        if net not in kc:
            kc[net] = via_keeps(net)
        return kc[net]
    pads = todo_pads(ctx)
    P = {p.key: p for p in pads}
    say(f"stubs: {len(pads)} pads", flush=True)
    alone = getattr(ctx, "alone", None)
    if alone is None:
        alone = ctx.alone = alone_ways(ctx, line, pads, keeps_of)
    say(f"stubs: {len(alone)} of {len(pads)} have a way alone ({time.time() - t0:.0f} s)",
        flush=True)
    paths = {}

    def lay(k, path):
        rr = RouteResult(stage=STAGE, name="stub")
        rr.add_path(path)
        g.add_copper(rr, group="stub", key=k, origin=f"stage-{STAGE:02d}")
        paths[k] = path

    def rip(k):
        g.remove_soft("stub", P[k].net, k)
        return paths.pop(k)
    stuck = []
    early = [p for p in pads if p.key in LONG_FIRST]
    if early:
        stuck += long_ways(ctx, early, reserved_areas(alone), say)
    pads = sorted(pads, key=lambda p: (p.key not in FIRST, FIRST.index(p.key) if p.key in FIRST
                                       else 0, p.key))
    for p in pads:
        if p.key in LONG_FIRST:
            continue
        if p.key not in alone:
            stuck.append(p)
            continue
        near = []
        for k, rs in alone.items():
            if k == p.key or k in paths:
                continue
            for a, b, r, lays in rs:
                if abs(a[0] - p.at[0]) < 8 and abs(a[1] - p.at[1]) < 8:
                    near.append(_seg_area(a, b, r, lays))
        path = (_way(ctx, p, line, keeps_of(p.net), near)
                or _way(ctx, p, line, keeps_of(p.net)))
        if path is None:
            stuck.append(p)
            continue
        lay(p.key, path)
    # repair
    for p in [q for q in stuck if q.key in alone]:
        nb = sorted((math.dist(P[k].at, p.at), k) for k in paths
                    if math.dist(P[k].at, p.at) < REPAIR_MM)
        for _, k in nb:
            old = rip(k)
            mine = _way(ctx, p, line, keeps_of(p.net))
            if mine is not None:
                lay(p.key, mine)
                theirs = _way(ctx, P[k], line, keeps_of(P[k].net))
                if theirs is not None:
                    lay(k, theirs)
                    stuck.remove(p)
                    say(f"  repaired {p.key} by laying {k} again", flush=True)
                    break
                rip(p.key)
            lay(k, old)
    for k in sorted(paths):
        ctx.result.add_path(paths[k])
    say(f"stubs: {len(pads) - len(stuck)} laid, {len(stuck)} with none "
        f"{[p.key for p in stuck]} ({time.time() - t0:.0f} s)", flush=True)
    return stuck


REPAIR_MM = 5.0


def alone_ways(ctx, line, pads=None, keeps_of=None) -> dict:
    """{pad key: reservation}: each todo pad's way alone, on the board as it stands."""
    pads = todo_pads(ctx) if pads is None else pads
    out = {}
    for p in pads:
        path = _way(ctx, p, line, keeps_of(p.net) if keeps_of else via_keeps(p.net))
        if path is not None:
            out[p.key] = _reserve(path)
    return out


def reserved_areas(alone) -> list:
    return [_seg_area(a, b, r, lays) for rs in alone.values() for a, b, r, lays in rs]


# The LED resistors' +5V pads in the canyon between the NI optocouplers and the U8/U9 pairs
# (stage 11's CANYON_KEEPS): with the canyon's middle held, they have no way at all, the long
# way included; last, each takes its stub into the middle, and plane_check judges DGND there.
CANYON_OPEN = frozenset(["R122.1", "R132.1", "R138.1", "R144.1", "R148.1"])


# Pads laid before the rest, in this order: each has a way alone that the key order's pads
# before it, falling back from their reserved ways, took (by measurement).
FIRST = ["C152.2", "C75.2", "U15.19", "U71.20", "U70.20", "C77.2"]
# Pads with no stub that take the long way before the stubs are laid, clear of their ways
# (none: the corner's pads that shared one way out, C154.2, R113.1 and C27.2, have stage 11's
# held ways since task R13-corner).
LONG_FIRST = []


def long_ways(ctx, pads, avoid=(), say=print) -> list:
    """Each pad with no stub, routed on the outer layers to its net's copper, the other pads'
    stubs and their pads included (clear of `avoid`, else not), once every stub is laid;
    returns those with no way."""
    line = getattr(ctx, "line", None)
    fences = list(line.fences) if line is not None else []
    stuck = []
    left = {p.key for p in pads}            # no pad with no way yet is a goal
    todo = list(pads)
    while todo:
        stuck = _long_pass(ctx, todo, left, avoid, line, fences, say)
        if len(stuck) == len(todo):
            break
        todo = stuck                    # a pad laid since may be the copper another reaches
    return stuck


def _long_pass(ctx, pads, left, avoid, line, fences, say) -> list:
    from hardware.gen.route.search import Copper, route_connection
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    g = ctx.grid
    stuck = []
    for p in pads:
        keeps = via_keeps(p.net)
        term = line.term(p.key) if line is not None and p.ref in LINES else p
        path = None
        for av in (list(avoid), []):
            goals = [Copper(p.net, layers=(F, B))] + [q for q in g.pads if q.net == p.net
                                                      and q.key not in left]
            path = route_connection(g, p.net, [term], goals, (F, B),
                                    width=width(p.net), avoid=s7.walls() + fences + av,
                                    via_avoid=keeps, max_cost=LONG_MAX, max_pops=2_000_000)
            if path is not None:
                break
        site = None
        if path is None:
            path, site = anchored(ctx, p, term, s7.walls() + fences, keeps)
        if path is None and p.key in CANYON_OPEN and line is not None:
            path = _way(ctx, p, line, via_keeps(p.net, canyon=False))
        if path is None:
            stuck.append(p)
            say(f"  {p.key} ({p.net}): no way", flush=True)
            continue
        n = sum(math.dist(a, b) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:]))
        say(f"  {p.key} ({p.net}): {n:.1f} mm, {len(path.vias()) + (site is not None)} vias"
            + (f", to its plane at {site}" if site else ""), flush=True)
        left.discard(p.key)
        ctx.result.add_path(path)
        if site is not None:
            ctx.result.add_via(p.net, list(site), VIA["size"], VIA["drill"])
        g.add_copper(ctx.result, origin=f"stage-{STAGE:02d}")
    return stuck


ANCHOR_R = 15.0          # how far from the pad a via into its own plane is looked for
ANCHOR_TRIES = 8


def anchored(ctx, p, term, avoid, keeps):
    """A pad with no stub and no copper of its net in reach: a via site inside its own
    plane's fill (fill_ok) where a via of its net may stand (the grid's via mask, the keeps),
    nearest first, and the pad routed to it on the outer layers. (path, site) or (None,
    None)."""
    from hardware.gen.route.search import Area, route_connection
    g = ctx.grid
    spec = f"{p.net}:{PLANE[p.net]}"
    xs, ys, ok = fill_ok(ctx.fills[spec], p.at[0], p.at[1], ANCHOR_R)
    ix0, iy0 = g.ix(xs[0]), g.iy(ys[0])
    ix1, iy1 = g.ix(xs[-1]), g.iy(ys[-1])
    _, vblk = g.masks(p.net, width(p.net), (ix0, iy0, ix1, iy1), (F, B),
                      (VIA["size"], VIA["drill"]))
    boxes = keep_boxes(p.net)
    cands = []
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            if not ok[j, i] or vblk[g.iy(y) - iy0, g.ix(x) - ix0]:
                continue
            if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes):
                continue
            cx, cy = g.x(g.ix(x)), g.y(g.iy(y))        # the grid's cell centre
            cands.append((math.dist((cx, cy), p.at), _r(cx), _r(cy)))
    cands.sort()
    tried = []
    for d, x, y in cands:
        if len(tried) >= ANCHOR_TRIES:
            break
        if any(math.dist((x, y), q) < 1.0 for q in tried):
            continue
        tried.append((x, y))
        h = 0.03
        goal = Area(((x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)), (F, B))
        path = route_connection(g, p.net, [term], [goal], (F, B), width=width(p.net),
                                avoid=avoid, via_avoid=keeps, max_cost=LONG_MAX,
                                max_pops=1_000_000)
        if path is not None and math.dist(path.cells[-1][1:], (x, y)) < 0.06:
            return path, (x, y)
    return None, None


# ---- the fan pair -------------------------------------------------------------------------------
# The pair crosses the barcode family once, square: the five camera-sync lanes (stage 6,
# CAM_SYNC_BEH1 to BEH4 and CAM_SYNC_EYE, B.Cu) run west along y 59.3 to 65.3 and then
# north-west to J13, J15 and J17. The pair comes west north of their east-west runs and turns
# south-west at FAN_DIAG's north ends, so that it crosses all five in their north-west runs, at
# 90 degrees, on F.Cu, with the two planes between. A lane turning at (xk, yk) is crossed on
# its diagonal when the pair's diagonal x + y = c satisfies c < xk + yk (the lowest, BEH1's,
# 116.4) and its corner x - y > xk - yk (the highest, BEH4's, 23.15); FAN_RTN runs 1.2 mm
# (centres) south-east of FAN_12V. Each diagonal ends north-east of J55 at y 91.0.
FAN_DIAG = {"FAN_12V": [(70.0, 44.0), (23.0, 91.0)],      # x + y = 114.0, corner x - y 26.0
            "FAN_RTN": [(70.5, 45.2), (24.7, 91.0)]}      # x + y = 115.7, corner x - y 25.3
FAN_PAIR_MM = 3.0       # FAN_RTN runs within this of FAN_12V's copper (centre to centre)
# and from the inlet to its diagonal, the first that fits; then anywhere (between x 88 and 95,
# y 40 to 50, FAN_12V takes the one way through the buffers' fan-outs that fits 0.8 mm)
FAN_PAIR_STEPS = (3.0, 6.0)
FAN_END_MM = 6.0        # and freely this close to each of its own terminals
FAN_POPS = 4_000_000
FAN_LOCAL = (140.0, 60.0, 169.0, 101.0)    # the inlet's end: D44, C147, C148, J52, J53, NT2
FAN_HEADERS = (1.0, 84.0, 32.0, 98.0)      # the left edge's end: J54, J55
BARCODE_CLEAR = 0.9     # the pair's centre from a barcode-family track's centre, off FAN_DIAG
BARCODE = frozenset(["BARCODE_RAW", "BARCODE_BUF", "BARCODE_INTAN_BUF", "BARCODE_PI",
                     "BARCODE_HB", "BARCODE_HB_LED", "BARCODE_NI", "BARCODE_NI_LEDA",
                     "BARCODE_INTAN", "BARCODE_INTAN_LEDA", "BARCODE_INTAN_BNC"]
                    + [f"CAM_SYNC_{n}{s}" for n in ("EYE", "BEH1", "BEH2", "BEH3", "BEH4")
                       for s in ("", "_BUF")])


def fan_diag() -> list:
    return [_t(net, pts, W_FAN) for net, pts in sorted(FAN_DIAG.items())]


def _seg_area(a, b, r, lays):
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    return seg_area(tuple(a), tuple(b), r, lays)


def _box(b, lays=(F, B)):
    from hardware.gen.route.search import rect_area
    return rect_area(*b, lays)


def _len(path):
    return sum(math.dist(a, b) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:]))


def fan(ctx, say=print) -> None:
    """Each fan net in three parts: at the inlet (FAN_LOCAL; FAN_12V from D44.1, FAN_RTN from
    the hop's north via), nearest pad first; from there to FAN_DIAG's north end, clear of
    every barcode-family track (BARCODE_CLEAR); and from FAN_DIAG's south end to J55 and J54
    (FAN_HEADERS). FAN_RTN keeps within FAN_PAIR_MM of FAN_12V. Outer layers, 0.8 mm,
    x = 170 walled, no via in the keeps."""
    from hardware.gen.route.search import Copper, route_connection
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s11_remaining_digital as s11
    g = ctx.grid
    walls = s7.walls()
    P = {p.key: p for p in g.pads}
    bar = []
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if t["net"] in BARCODE:
                bar += [_seg_area(a, b, BARCODE_CLEAR, (F, B))
                        for a, b in zip(t["pts"], t["pts"][1:])]

    resv = reserved_areas(getattr(ctx, "alone", None) or {})

    def go(net, label, src, goals, within=None, avoid=(), record=True):
        t = time.time()
        path = None
        for rv in (resv, []):           # clear of the stubs still to come, else not
            path = route_connection(g, net, src, goals, (F, B), width=W_FAN,
                                    avoid=walls + list(avoid) + rv, within=within,
                                    via_avoid=via_keeps(net), max_pops=FAN_POPS)
            if path is not None or not rv:
                break
        if path is None:
            say(f"  {net} {label}: FAILED ({time.time() - t:.0f} s)", flush=True)
            if record:
                ctx.failed.setdefault(net, []).append(label)
            return False
        say(f"  {net} {label}: {_len(path):.1f} mm, {len(path.vias())} vias "
            f"({time.time() - t:.0f} s)", flush=True)
        ctx.result.add_path(path)
        g.add_copper(ctx.result, origin=f"stage-{STAGE:02d}")
        return True

    def near(q, r=0.35):
        return (q[0] - r, q[1] - r, q[0] + r, q[1] + r)
    for net in ("FAN_12V", "FAN_RTN"):
        pads = sorted((p for p in g.pads if p.net == net and p.key != "NT2.1"),
                      key=lambda p: p.key)
        local = [p for p in pads if p.ref not in ("J54", "J55")]
        far = [p for p in pads if p.ref in ("J54", "J55")]
        north, south = FAN_DIAG[net]
        within = None
        if net == "FAN_RTN":
            within = [_seg_area(a, b, FAN_PAIR_MM, (F, B)) for t in ctx.result.tracks
                      if t["net"] == "FAN_12V" for a, b in zip(t["pts"], t["pts"][1:])]
            within += [_box(FAN_LOCAL), _box(FAN_HEADERS)]
            hop = s11.fan_hop()[-1][2]
            joined, first = [hop], Copper(net, layers=(F, B), clip=near(hop))
        else:
            joined, first = [P["D44.1"].at], P["D44.1"]
            local = [p for p in local if p.key != "D44.1"]
        laid = False
        while local:
            local.sort(key=lambda p: (min(math.dist(p.at, q) for q in joined), p.key))
            goal = local.pop(0)
            src = [Copper(net, layers=(F, B), clip=FAN_LOCAL)] if laid else [first]
            if go(net, f"-> {goal.key}", src, [goal], within):
                joined.append(goal.at)
                laid = True
        src, goal = ([Copper(net, layers=(F, B), clip=FAN_LOCAL)],
                     [Copper(net, layers=(F, B), clip=near(north))])
        if within is None:
            go(net, "-> its diagonal", src, goal, None, bar)
        else:
            # along FAN_12V, the corridor widened step by step (FAN_PAIR_STEPS) until it fits
            for r in FAN_PAIR_STEPS + (None,):
                w = None
                if r is not None:
                    w = [_seg_area(a, b, r, (F, B)) for t in ctx.result.tracks
                         if t["net"] == "FAN_12V" for a, b in zip(t["pts"], t["pts"][1:])]
                    w += [_box(FAN_LOCAL), _box(near(north, 2.0))]
                if go(net, f"-> its diagonal (within {r} mm of FAN_12V)", src, goal, w, bar,
                      record=r is None):
                    break
        joined = [south]
        src0 = Copper(net, layers=(F, B), clip=near(south))
        laid = False
        while far:
            far.sort(key=lambda p: (min(math.dist(p.at, q) for q in joined), p.key))
            goal = far.pop(0)
            src = [Copper(net, layers=(F, B), clip=FAN_HEADERS)] if laid else [src0]
            if go(net, f"-> {goal.key}", src, [goal], [_box(FAN_HEADERS)]):
                joined.append(goal.at)
                laid = True


# ---- the planes ---------------------------------------------------------------------------------
# The controller's ruling (task R13, 2026-12-02), on the necks this stage cannot keep at R3's
# 2.0 mm: a neck this stage's pins force is accepted down to NECK_FORCED, each listed by location
# with what its piece feeds and the width it was measured at (FORCED_NECKS, and fab-look.md);
# nothing at NECK_FORCED or under. Two exceptions keep more:
# - G-8 is a rule: no DGND piece on the path to NT1 hangs on a neck under NECK_FLOOR. A DGND
#   piece under NECK_FLOOR is allowed only as a dead end of the plane: it holds no DGND pad and
#   no DGND via (so no return current crosses its neck), and not the star (STAR: NT1, NT2 and
#   NT3 and the copper between them).
# - Main supply paths: a +5V piece holding the inlet's D3 or U1 (G-8's 615 mA) keeps N-3's
#   inner width for twice that current: by N-3's curve fit (0.78 mm inner at 1.0 A, IPC-2221's
#   internal-layer form, 10 C rise, 35 um), 1.04 mm at 1.23 A (MAIN_NECK). NECK_FORCED is wider,
#   so the floor below holds every neck the ruling admits to it, the main path's included; the
#   assertion keeps it so (lowering the floor under MAIN_NECK needs the main path's own clause).
# A piece listed at width w hangs on a neck narrower than w (plane_necks), so a split at w is
# held to w > the bound, and a piece measured at w is held to splitting at w or wider.
NECK_FLOOR = 2.0
NECK_FORCED = 1.4
MAIN_NECK = 1.04
assert MAIN_NECK < NECK_FORCED, "the forced floor no longer holds the main +5V path"
STAR = (159.5, 91.0, 171.0, 104.0)
NECK_SPECS = [f"{n}:{l}" for n, l in sorted({**PLANE, "NI_GND": I1, "NI_5V": I2,
                                             "ISO_P12": I2, "ISO_N12": I2, "ISO_5V": I2}.items())]
# The necks under NECK_FLOOR that the earlier stages' rulings accepted (Notes from R10, the
# controller's rulings in R10 fix rounds 1 and 2: the ledger's "Ruling (C99.2/C114.2)"), each
# with the width it was ruled at: {NET:LAYER: [(the box its joins lie in, the ruled width, a box
# that holds the piece it hangs)]}. A piece is accepted only if it splits off at the ruled width
# or wider and every one of its joins (plane_necks: where it met the rest) lies in the neck's
# box; listed again at a wider step (no joins then), only if it lies inside a piece of its
# NET:LAYER that was found by its joins at a narrower step and is the one piece of its step
# there (judge_splits): never by the box alone, which for +12V is the whole +12V region.
ACCEPTED_NECKS = {
    # C114.2's north site: the -12V strip west of it, 1.90 mm
    "-12V:In2.Cu": [((226.0, 144.0, 232.0, 150.0), 1.9, (176.5, 143.5, 230.5, 149.0))],
    # C99.2's south site: U44's body, AGND (x 198 to 203.7, y 153 to 162, 14.6 mm2), 1.70 mm
    "AGND:In1.Cu": [((199.0, 150.0, 205.0, 154.0), 1.7, (197.5, 152.5, 204.5, 162.5))],
    # the same: the band at U44's south vias, 1.70 mm; the piece is the source side (D1,
    # TP1), 7942 mm2
    "+12V:In2.Cu": [((199.0, 149.0, 205.0, 154.0), 1.7, (171.0, 1.0, 243.5, 163.5))],
}
# This stage's forced necks (the ruling above), by measurement on the routed stage:
# {NET:LAYER: [((x0, y0, x1, y1): a box that holds the piece, the width it splits off at)]}.
# Each is in fab-look.md §6 with what it feeds.
FORCED_NECKS = {
    # U5's and U6's supply strip (In2.Cu y 34 to 40, under the output fan's via rows): split
    # at 1.8 mm by U6.19's DGND via (REPLACED), the one way that pin has; feeds C22.1, U5.20 and
    # U6.20 (the buffers' +3V3), a few mA each
    "+3V3:In2.Cu": [((86.5, 34.5, 111.0, 39.5), 1.8)],
    "+5V:In2.Cu": [
        # east of U15, round U74 (and its 5 mm2 tongue at x 118.4-123.4, y 81.2-83.7): split at
        # 1.7 mm by U74's and U15's own DGND pins' vias and the held pair sites; no +5V pad in
        # it, a dead end of the plane
        ((110.5, 80.5, 125.5, 93.5), 1.7),
        # between the TPC lanes' tops and J7.1: split at 1.7 mm by R220.1's +3V3 long way's
        # vias (its only way: with them held out it has none); no +5V pad in it
        ((114.5, 98.0, 118.8, 103.0), 1.7),
        # U6's north, under its clamp diodes' ends: split at 1.9 to 2.0 mm by the clamps' DGND
        # vias; feeds D6.2, D7.2, D10.2, D11.2 and D13.2 (the clamps' +5V, no standing current)
        ((107.0, 21.5, 127.5, 33.5), 1.9),
    ],
    # the LED canyon, x 72.7 to 77.8: split at 1.6 to 2.0 mm by the LED resistors' +5V vias
    # (CANYON_OPEN) between stage 11's columns; no DGND pad or via in any piece: dead ends of
    # the plane
    "DGND:In1.Cu": [((72.5, 105.5, 78.0, 118.0), 1.6), ((72.5, 117.5, 78.0, 134.5), 1.9),
                    ((74.0, 133.5, 79.0, 138.0), 1.8)],
}



def _inside_box(b, box):
    return box[0] <= b[0] and b[2] <= box[2] and box[1] <= b[1] and b[3] <= box[3]


def _overlaps(b, box):
    return not (b[2] < box[0] or box[2] < b[0] or b[3] < box[1] or box[3] < b[1])


def _in(q, box) -> bool:
    return box[0] <= q[0] <= box[2] and box[1] <= q[1] <= box[3]


def _accepted(spec, piece, before=()):
    """The ruled width of the R10 neck that `piece` hangs on, or None if it is not one: its
    joins all in that neck's box and its box in that neck's piece box (a piece that has just
    split off); or, with no joins, its box inside one of `before` (the same piece, listed again
    at a wider step). `before`: [(box, ruled width)] of the pieces of this NET:LAYER found by
    their joins at a narrower step, each the one piece of this step in its box (judge_splits);
    a piece with no joins judged alone is never accepted."""
    joins = piece.get("joins", [])
    if joins:
        for neck, ruled, holds in ACCEPTED_NECKS.get(spec, []):
            if all(_in(q, neck) for q in joins) and _inside_box(piece["box"], holds):
                return ruled
        return None
    for box, ruled in before:
        if _inside_box(piece["box"], box):
            return ruled
    return None


def _forced(spec, piece):
    """The width a FORCED_NECKS piece was measured at, if `piece` lies in its box; else None."""
    for box, width in FORCED_NECKS.get(spec, []):
        if _inside_box(piece["box"], box):
            return width
    return None


def neck_faults(spec, width, piece, pads=(), vias=(), before=()) -> list:
    """Why a piece that splits off at `width` is not allowed (the ruling above): [] if it is.
    `pads`: the board's pads (grid.Pad); `vias`: the board's vias as (net, (x, y)); for G-8's
    dead-end clause, which holds a DGND piece to having neither of its own net. `before`: the
    R10 pieces it may be listed again from (_accepted; judge_splits passes them)."""
    out = []
    if width <= NECK_FORCED + 1e-9:
        out.append(f"neck under {width} mm, at or under the forced floor {NECK_FORCED}")
    if spec.startswith("DGND:"):
        if _overlaps(piece["box"], STAR):
            out.append("a DGND piece at the star: G-8's 2.0 mm")
        own = sorted({p.key for p in pads if p.net == "DGND" and _in(p.at, piece["box"])}
                     | {f"via {tuple(at)}" for net, at in vias
                        if net == "DGND" and _in(at, piece["box"])})
        if own:
            out.append(f"a DGND piece holding {', '.join(own)}: G-8's 2.0 mm (return current "
                       f"crosses its neck)")
    ruled = _accepted(spec, piece, before)
    if ruled is not None:
        if width < ruled - 1e-9:
            out.append(f"an R10 neck ruled at {ruled} mm, now under {width} mm")
        return out
    measured = _forced(spec, piece)
    if measured is None:
        out.append("not in FORCED_NECKS")
    elif width < measured - 1e-9:
        out.append(f"a forced neck measured at {measured} mm, now under {width} mm")
    return out


def board_vias(results) -> list:
    """[(net, (x, y))] of every via, laid or fixed, in route results (RouteResult or the
    route files' dicts)."""
    out = []
    for r in results:
        d = r if isinstance(r, dict) else r.as_dict()
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            out.append((v["net"], tuple(v["at"])))
    return out


def judge_splits(spec, splits, pads=(), vias=()) -> list:
    """Each piece of a NET:LAYER's splits (plane_necks.measure()'s, narrowest first) with the
    ruling's decision: [(width, piece, why, decided)], `why` neck_faults()'s ([] if allowed),
    `decided` what was decided, for the log. A piece over NECK_FLOOR is not judged. A piece
    found to hang on an R10 neck by its joins is carried to the wider steps: a piece with no
    joins there is that piece listed again only if it lies in its box and is the one piece of
    its step that does (a second one there, its joins unseen, is a new neck: both refused)."""
    before, out = [], []
    for sp in splits:
        w = sp["width"]
        if w > NECK_FLOOR + 1e-9:
            out += [(w, pc, [], f"not judged: over {NECK_FLOOR} mm") for pc in sp["pieces"]]
            continue
        here = [(box, ruled) for box, ruled in before
                if sum(_inside_box(pc["box"], box) for pc in sp["pieces"]) == 1]
        found = []
        for pc in sp["pieces"]:
            why = neck_faults(spec, w, pc, pads, vias, here)
            ruled = _accepted(spec, pc, here)
            if ruled is not None and pc.get("joins"):
                found.append((pc["box"], ruled))
            decided = ("BAD: " + "; ".join(why) if why else
                       f"accepted: an R10 neck ruled at {ruled} mm" if ruled is not None else
                       f"forced: measured at {_forced(spec, pc)} mm")
            out.append((w, pc, why, decided))
        before += found
    return out


def plane_check(ctx, say=print) -> list:
    """Every plane's necks on the board with this stage's copper as the driver will write it
    (pruned): [(spec, width, piece, why)] for each piece split off at NECK_FLOOR or less that
    the rulings do not allow (judge_splits), and each second island. Logs every split up to
    2.5 mm, with what was decided."""
    from hardware.gen.route import plane_necks
    from hardware.gen.route.stage import prune_dangling
    pruned, _ = prune_dangling(ctx.result, ctx.grid.pads,
                               existing=list(ctx.earlier) + [ctx.obstacles])
    got = plane_necks.measure(_placed(ctx), list(ctx.earlier) + [pruned], NECK_SPECS)
    ctx.necks = got
    vias = board_vias(list(ctx.earlier) + [pruned])
    bad = []
    for spec in NECK_SPECS:
        v = got[spec]
        say(f"plane {spec}: " + ("no neck under 2.5 mm" if not v["splits"] else
                                  f"first split at {v['splits'][0]['width']} mm"), flush=True)
        for w, pc, why, decided in judge_splits(spec, v["splits"], ctx.grid.pads, vias):
            say(f"  neck under {w} mm: {pc['mm2']} mm2 at {pc['box']}, joined at "
                f"{pc['necks']} ({decided})", flush=True)
            if why:
                bad.append((spec, w, pc, why))
        if len(v["islands"]) > 1:
            say(f"plane {spec}: {len(v['islands'])} islands {v['islands'][1:]}", flush=True)
            bad += [(spec, 0.0, i, ["a second island"]) for i in v["islands"][1:]]
    return bad


# ---- the stage ----------------------------------------------------------------------------------
def route(ctx) -> None:
    from hardware.gen.route.stages.s04_barrier_parts import LINES, IntanLine
    say = print
    t0 = time.time()
    # the vias stages 10 and 11 removed keep their places in the grid (pad_vias.hold_removed)
    from hardware.gen.route.stages.pad_vias import hold_removed
    hold_removed(ctx, say)
    ctx.fills = plane_fills(ctx)
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    line.add_fences(sorted(r for r in LINES if r != "C162"))
    ctx.line = line
    ctx.alone = alone_ways(ctx, line)
    fan(ctx, say)
    stuck = stubs(ctx, line, say)
    stuck = long_ways(ctx, stuck, (), say)
    for p in stuck:
        ctx.failed.setdefault(p.net, []).append(p.key)
    say(f"stage 12: {time.time() - t0:.0f} s, {len(ctx.failed)} nets failed", flush=True)
    for spec, w, pc, why in plane_check(ctx, say):
        ctx.failed.setdefault(f"neck-{spec}", []).append(f"{w} mm: {pc}: {'; '.join(why)}")
