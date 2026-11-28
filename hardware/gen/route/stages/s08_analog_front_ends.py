"""Stage 8 (task R9): the analog front ends, routing-brief §3 step 8 (K-11 to K-23).

Every net whose pads are all front-end parts (U16-U30, their series resistors, clamp
diodes, feedback and divider parts, and J19-J32), 67 nets, completed here; the A_* outputs
of the amplifiers are R10's (the distribution, routing-brief §3 step 9). With them the
-12V branches to the clamp diodes D23-D38 (Notes from R3, ruling M-2), as partial -12V.
Board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill (N-14), none in or within
0.2 mm of an SMD pad (N-16); every A_* track 0.25 mm (N-7), -12V 0.4 (N-6); N-13's 0.6 mm
round the panel nets (every BNC centre and shield, J19's eye inputs and grounds) is the
engine's, from the rules. In the order routed:

1. THE TWO SUMMING JUNCTIONS (K-11): A_PD1_CLAMP and A_PD2_CLAMP first, F.Cu only, no via
   (allow_via=False on one layer), each from its series resistor (R34/R36, at J20) and
   clamp (D29/D30) to U22's "-" pin and its feedback parts (R38/R40, C48/C50, the DNP
   R196/R197, K-13: pads in parallel, nothing else). Then the TIA outputs (A_PD*_RAWOUT)
   and J20's centres.
   THE SHIELDS AND THEIR GUARDS (K-12, K-15): U22 pins 3 and 5 are fed from J20's shells
   (A_PD1_SHLD, A_PD2_SHLD), not from AGND. Each shell's 10 Ohm (R35, R37) is on F.Cu at
   J20; the shield then runs on B.Cu under its centre conductor down to U22. A closed
   guard ring cannot be drawn: N-13 holds the shield nets 0.6 mm from every other net, and
   U22.3 sits 0.67 mm from pins 2 and 4 and 0.825 mm from R38.2, so it can be left only from
   its inner end, and every junction part (R34, D29, R196, C48, R38) has its other pad
   within 0.85 mm of the junction's. The guards (guards(), fixed) are what fits:
   - PD1: from U22.3's inner end north through U22's body to a via (PD1_BODY_VIA), between
     pin 2 and the +12V pin 8 across the body; and a loop between R38.2 and the -12V C47.1
     (two vias, PD1_SOUTH_VIAS), the junction's nearest rail pad;
   - PD2: from U22.5's inner end north through the body beside pin 6 (between it and the
     -12V pin 4 across the body), ending on its via (PD2_GUARD_VIA), and south to the via
     its B.Cu shield arrives at (PD2_BODY_VIA).
   Every guard ends on a pad or a via the B.Cu shield joins, so none dangles (DRC).
2. THE DIVIDERS' HEADER LEGS (K-23): A_MISCn_DIV and _SHLD_DIV, and the shield leg's mid
   net A_MISCn_SHLD_MID, on F.Cu with no via, so every leg has 0 vias (K-23/vias).
3. EACH BNC'S CENTRE, CLAMP NODE AND SHIELD (K-14, K-15): the centre (J pin 1 or 3 to its
   series resistor), the clamp node (resistor, clamp diode pad 3, the amplifier's pin 3,
   which it enters from the outer end: the amplifier's body is kept out of its search, so
   the shield's pin 2 keeps its inner end), then the shield (J shell, 10 Ohm, pin 2) inside
   a 1.6 mm corridor round the centre and clamp copper, so the pair runs adjacent.
4. THE SIGNAL LEGS' MID NETS (K-23): the shield leg's top resistor (R64, R70, R76) is at
   its BNC, some 30 mm north of its header, while the signal leg's (R62, R68, R74) is beside
   the header, so A_MISCn_SHLD_MID is about 35 mm long and A_MISCn_MID about 6. Each
   A_MISCn_MID is given its twin's length by a comb south of its header (lay_comb: the top
   resistor down to y 57.5, six legs at 0.95 mm pitch, back up into the bottom resistor),
   solved to the twin's routed length; then each _DIV gets a serpentine to its
   _SHLD_DIV's (match). Both pairs within 0.4 mm, 0 vias each.
5. THE MICROPHONE CHAIN's inner nets (U23, R44-R51, C54-C57).
6. THE EYE INPUTS FROM J19: the six A_EYE_*_DAC leave J19's second row on In2.Cu between
   the first row's ground pins (1.17 mm apart, against the 1.45 mm N-13 asks of an outer
   track), to a via above their resistors (INNER_NETS, y <= INNER_MAX_Y); the one at the
   row's east end (A_EYE_LX_DAC) goes round on F.Cu. Then the eye clamps' -12V branches
   (kept off the amplifiers' input pins and east columns), J19's ground ACCESIO_AGND (its
   19 pins along the row on F.Cu, a B.Cu run under U16-U21's pin 2), and the eye clamp
   nodes (kept out of every eye amplifier's body and the other five's pin fields).
7. THE OTHER -12V BRANCHES (Notes from R3; Notes from R8: the plane's north part, not the
   strip under the mux caps), each from the diode's pad 1 to its own via in the -12V
   plane's front-end finger (x 256-418.3, y 31.7/34.7-44), 1 mm in (neg12_via_avoid); on
   F.Cu where it can, else a via beside the pad and B.Cu to a second via in the finger. And
   ACCESIO_SHELL: J19's two shells (both numbered SH) along the board edge, and R224.1.

THE ESCAPE PROBE (stages 4, 6 and 7's): every SMD pad within 3 mm of this stage's copper
on a net it does not complete (the amplifiers' AGND, +12V and -12V pins and bypass
capacitors, the 10 Ohm resistors' AGND ends, the clamps' +12V ends, the A_* outputs) must
still reach a via site by an F.Cu stub of at most 5 mm.

COMPLETE: the 67 nets. Partial: -12V. DUE: K-23/length, K-23/vias (the R9 row).
"""
from __future__ import annotations

import math
import time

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

PD_CLAMPS = ["A_PD1_CLAMP", "A_PD2_CLAMP"]
RAW = [f"A_{c}_RAW" for c in BNC_CH]
SHLD = [f"A_{c}_SHLD" for c in BNC_CH]
CLAMP = [f"A_{c}_CLAMP" for c in BNC_CH if c not in ("PD1", "PD2")]
DIVIDER = [f"A_{m}_{s}" for m in MISC for s in ("MID", "SHLD_MID", "DIV", "SHLD_DIV")]
RAWOUT = ["A_PD1_RAWOUT", "A_PD2_RAWOUT"]
MIC = [f"A_MIC_{s}" for s in MIC_INT]
DAC = [f"A_EYE_{e}_DAC" for e in EYE]
EYE_CLAMP = [f"A_EYE_{e}_CLAMP" for e in EYE]
ACCES = ["ACCESIO_AGND", "ACCESIO_SHELL"]
COMPLETE = sorted(set(PD_CLAMPS + RAW + SHLD + CLAMP + DIVIDER + RAWOUT + MIC + DAC
                      + EYE_CLAMP + ACCES))
NETS = COMPLETE + ["-12V"]
CLAMP_DIODES = [f"D{k}" for k in range(23, 39)]
# J19's second row: the six eye inputs leave between the first row's ground pins on
# In2.Cu (N-13 leaves no outer-layer way between them), to a via above their resistors
INNER_NETS = frozenset(DAC)
INNER_MAX_Y = 16.0


def _r(v):
    return round(v, 4)


def _t(net, *pts, layer=F, width=W_AN):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(p[0]), _r(p[1])] for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


# ---- the photodiode stages' guards (K-12) -------------------------------------------------
PD1_BODY_VIA = (417.3, 30.9)
PD2_BODY_VIA = (417.9, 37.3)
PD2_GUARD_VIA = (418.4, 34.3)
PD1_SOUTH_VIAS = ((410.6, 36.9), (413.8, 36.9))


def guards() -> list[dict]:
    """K-12's guard traces, on each shield net, where N-13's 0.6 mm leaves room. Every
    guard ends on its shield's pad or on a via that the shield's B.Cu run joins, so none
    dangles."""
    (sx0, sy0), (sx1, sy1) = PD1_SOUTH_VIAS
    return [
        # PD1: from U22.3's inner end into the body, north between the two columns (the
        # summing junction's pin 2 shielded from the +12V pin 8 across the body)
        _t("A_PD1_SHLD", (416.2, 34.635), (417.3, 34.635), PD1_BODY_VIA),
        _v("A_PD1_SHLD", *PD1_BODY_VIA),
        # PD2: from U22.5's inner end into the body, north beside PD1's (pin 6 shielded from
        # the -12V pin 4), and south to the shield's own via
        _t("A_PD2_SHLD", (419.8, 35.905), (418.7, 35.905), (418.7, 34.6), PD2_GUARD_VIA),
        _v("A_PD2_SHLD", *PD2_GUARD_VIA),
        _t("A_PD2_SHLD", (418.7, 35.905), (418.7, 36.5), PD2_BODY_VIA),
        _v("A_PD2_SHLD", *PD2_BODY_VIA),
        # PD1: between R38.2 (the junction) and C47.1 (-12V), a loop through two vias
        _t("A_PD1_SHLD", (sx0, sy0), (411.0, 36.5), (413.4, 36.5), (sx1, sy1)),
        _t("A_PD1_SHLD", (sx0, sy0), (sx1, sy1), layer=B),
        _v("A_PD1_SHLD", sx0, sy0),
        _v("A_PD1_SHLD", sx1, sy1),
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


# ---- the dividers' combs (K-23) ----------------------------------------------------------
# Each divider: (signal leg's top resistor pad 2, bottom resistor pad 1, the comb's return x)
# The shield leg's top resistor (R64, R70, R76) sits by the BNC, 30 mm north of its header,
# and the signal leg's (R62, R68, R74) beside the header: so the signal leg's mid net is
# given the shield leg's length by a comb south of the header's AGND resistors.
COMB = {"MISC1": ("R62", "R63"), "MISC2": ("R68", "R69"), "MISC3": ("R74", "R75")}
COMB_Y0 = 57.5          # the comb's top leg, south of the bottom resistors' AGND pads
COMB_P = 0.95           # leg pitch


def comb_pts(s, m, x_ret, xr, k):
    """From top resistor pad 2's centre s down to the comb's bottom leg, k legs (k even)
    stepping up between x_ret and xr (the first from the descent, east), the last west to
    x_ret at COMB_Y0, up x_ret, east into the bottom resistor's pad 1 centre m."""
    xs, ys = s
    xm, ym = m
    yb = COMB_Y0 + (k - 1) * COMB_P
    pts = [(xs, ys), (xs, yb), (xr, yb)]
    cur, y = xr, yb
    for _ in range(1, k):
        y -= COMB_P
        pts.append((cur, y))
        cur = x_ret if cur == xr else xr
        pts.append((cur, y))
    pts += [(x_ret, ym), (xm, ym)]
    return [(round(q[0], 4), round(q[1], 4)) for q in pts]


def lay_comb(ctx, misc, target, say):
    """Route the signal leg's mid net (A_<misc>_MID): its header pin straight down to the
    bottom resistor, and the top resistor to the bottom one by a comb sized so that the
    net's routed length is `target` (the shield leg twin's). Returns the length or None."""
    from hardware.gen.route.stage import pads_of
    net = f"A_{misc}_MID"
    top, bot = COMB[misc]
    s = pads_of(ctx.grid, top, "2")[0].at
    m = pads_of(ctx.grid, bot, "1")[0].at
    hdr = [p for p in ctx.grid.pads if p.net == net and p.ref.startswith("J")][0].at
    stub = [hdr, (hdr[0], m[1])] if abs(hdr[0] - m[0]) < 0.05 else [hdr, m]
    stub = [tuple(stub[0]), (m[0], m[1])]
    x_ret = s[0] + 0.9
    best = None
    for k in (6, 4, 2):
        # solve xr for the length, then snap to 0.05 mm and keep the closest
        lo, hi = x_ret + 0.6, x_ret + 12.0
        for _ in range(60):
            mid = (lo + hi) / 2
            L = plen(comb_pts(s, m, x_ret, mid, k)) + plen(stub)
            if L < target:
                lo = mid
            else:
                hi = mid
        xr = round(round(lo / 0.05) * 0.05, 3)
        for cand in (xr - 0.05, xr, xr + 0.05):
            pts = comb_pts(s, m, x_ret, cand, k)
            L = plen(pts) + plen(stub)
            if abs(L - target) <= 0.4 and polyline_free(ctx.grid, net, W_AN, F, pts) \
                    and polyline_free(ctx.grid, net, W_AN, F, stub):
                if best is None or cand - x_ret < best[0]:
                    best = (cand - x_ret, pts, L)
                break
        if best:
            break
    if best is None:
        say(f"  {net}: no comb fits for {target:.2f} mm")
        return None
    _, pts, L = best
    ctx.result.add_track(net, F, W_AN, pts)
    ctx.result.add_track(net, F, W_AN, stub)
    ctx.grid.add_copper(ctx.result)
    say(f"  {net}: comb {len(pts)} points, {L:.2f} mm against {target:.2f}")
    return L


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
def neg12_via_avoid():
    """Everywhere but the -12V plane's front-end finger (stage 2's NEG12_OUTLINE: x 256 to
    418.3, from y 31.7 west of x 331.5 and from y 34.7 east of it, to y 44), 1 mm in."""
    from hardware.gen.route.search import rect_area
    lay = (F, B)
    return [rect_area(250.0, -1.0, 330.5, 32.7, lay), rect_area(330.5, -1.0, 431.0, 35.7, lay),
            rect_area(250.0, 43.0, 431.0, 241.0, lay), rect_area(417.3, -1.0, 431.0, 241.0, lay),
            rect_area(-1.0, -1.0, 257.0, 241.0, lay)]


def route(ctx):
    from hardware.gen.route.search import Area, Copper, ViaSite, rect_area, route_connection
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

    def paired(shld, centre_nets, r=1.6):
        """The shield routed inside a corridor round its centre conductor (K-15); a pad the
        corridor cannot reach is then joined freely."""
        pads = [p for p in grid.pads if p.net == shld]
        cor = corridor(ctx, centre_nets, r, pads)
        bad = ctx.route_net(grid, ctx.result, shld, (F, B), ctx.earlier_nets, within=cor)
        for key in bad:
            if not leg(shld, [Copper(shld, layers=(F, B))] + [p for p in pads if p.key not in bad],
                       [P[key]]):
                ctx.failed.setdefault(shld, []).append(key)
        say(f"  {shld}: {'paired' if not bad else 'paired but ' + str(bad)}, "
            f"{net_len(ctx.result, shld):.1f} mm")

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

    # 1. the summing junctions (K-11): F.Cu only, no via, first
    for n in PD_CLAMPS:
        tree(n, (F,), allow_via=False)
    for n in RAWOUT:
        tree(n)
    for c in ("PD1", "PD2"):
        tree(f"A_{c}_RAW")
    # the shields (K-12, K-15): J20.2/J20.4 to the 10 Ohm on F.Cu, and on B.Cu, under the
    #    centre conductor, to the guards' vias in U22's body; PD1's second guard joined too
    for c, j, r_, v in (("PD1", "J20.2", "R35.1", PD1_BODY_VIA), ("PD2", "J20.4", "R37.1",
                                                                  PD2_BODY_VIA)):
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
    for net, v, clip in (("A_PD1_SHLD", PD1_SOUTH_VIAS[1], (414.5, 10.0, 425.0, 35.0)),
                         ("A_PD2_SHLD", PD2_GUARD_VIA, (419.0, 10.0, 425.0, 33.0))):
        leg(net, [Copper(net, layers=(B,), clip=(v[0] - 0.35, v[1] - 0.35, v[0] + 0.35,
                                                 v[1] + 0.35))],
            [Copper(net, layers=(B,), clip=clip)], (B,), allow_via=False)
    # 2. the dividers' four nets each, on F.Cu with no via (K-23/vias: equal counts), the
    #    header's own legs first
    for m_ in MISC:
        for s in ("DIV", "SHLD_DIV", "SHLD_MID"):
            tree(f"A_{m_}_{s}", (F,), allow_via=False)
    # 3. each BNC's centre, clamp node and shield (K-14, K-15)
    for c in ["MISC1", "MISC2", "MISC3", "AMB", "MIC", "ACC", "JOY_X", "JOY_Y"]:
        tree(f"A_{c}_RAW")
        u = [p.ref for p in grid.pads if p.net == f"A_{c}_CLAMP" and p.ref.startswith("U")]
        tree(f"A_{c}_CLAMP", avoid=[body(r_) for r_ in u])
        paired(f"A_{c}_SHLD", [f"A_{c}_RAW", f"A_{c}_CLAMP"])
    # 4. the dividers' signal-leg mid nets, by comb, to their twins' lengths
    for m_ in MISC:
        lay_comb(ctx, m_, net_len(ctx.result, f"A_{m_}_SHLD_MID"), say)
        match(ctx, f"A_{m_}_DIV", f"A_{m_}_SHLD_DIV", say)
    # 5. the microphone chain
    for n in MIC:
        tree(n)
    # 6. the eye inputs: J19's second row, then the clamps and J19's grounds
    for n in DAC:
        tree(n, (F, B, I2), layer_cost={I2: 3.0})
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
        tree(n, avoid=[body(r_) for r_ in eye_u] + [field(r_) for r_ in eye_u if r_ not in u])
    # 7. the other -12V branches, after every signal net
    for d in CLAMP_DIODES[6:]:
        neg12(d)
    # ACCESIO_SHELL: J19's two shell pads (both numbered SH) and R224.1
    sh = sorted((p for p in grid.pads if p.net == "ACCESIO_SHELL" and p.ref == "J19"),
                key=lambda p: p.at[0])

    def round_pad(p, r=1.2):
        return rect_area(p.at[0] - r, p.at[1] - r, p.at[0] + r, p.at[1] + r, (F, B))
    if len(sh) == 2:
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
    """Stage 7's probe_near, for this stage: SMD pads within PROBE_NEAR mm of this stage's
    copper, on nets of two or more pads that this stage does not complete, that no track end
    or via touches yet, each reaching a via site by an F.Cu stub of at most PROBE_TRACK mm.
    These are the later stages' pads among the front ends: the amplifiers' AGND, +12V and
    -12V pins and bypass capacitors, the 10 Ohm shield resistors' AGND ends, the clamp
    diodes' +12V ends, and the A_* outputs (R10)."""
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    from hardware.gen.route.stages.s06_barcode import _inside, _seg_d
    res = ctx.result.as_dict()
    mine = [(t["pts"][k], t["pts"][k + 1]) for t in res["tracks"] +
            [f["track"] for f in res["fixed"] if "track" in f]
            for k in range(len(t["pts"]) - 1)]
    mine += [(v["at"], v["at"]) for v in res["vias"] + [f["via"] for f in res["fixed"]
                                                        if "via" in f]]
    ends = []
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            ends += [(t["net"], t["pts"][0]), (t["net"], t["pts"][-1])]
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            ends.append((v["net"], v["at"]))
    count = {}
    for p in ctx.grid.pads:
        count[p.net] = count.get(p.net, 0) + 1
    stuck, probed = [], []
    for p in sorted(ctx.grid.pads, key=lambda p: p.key):
        if not p.smd or not p.net or count[p.net] < 2 or p.net in COMPLETE or p.ref in LINES:
            continue
        x0, y0, x1, y1 = p.bbox
        half = max(x1 - x0, y1 - y0) / 2
        if min(_seg_d(p.at, a, b) for a, b in mine) > PROBE_NEAR + half:
            continue
        if any(n == p.net and _inside(q[0], q[1], list(p.polygon)) for n, q in ends):
            continue                                  # it has copper: it has left
        probed.append(p.key)
        path = route_connection(ctx.grid, p.net, [p], [ViaSite()], (F,), allow_via=False,
                                max_cost=PROBE_TRACK, avoid=line.fences)
        if path is None:
            stuck.append(p.key)
    print(f"probe near this stage's copper: {len(probed)} pads {probed}")
    return stuck
