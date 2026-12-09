"""Stage 12 (task R13; rev B, task 11c): the rail branches and the fan pair, routing-brief §3
step 12 (N-6, G-24, N-3, P-14). The last copper of the board: after it every net is complete.

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm of
an SMD pad (N-16); the rails' branches 0.4 mm (N-6, RAIL_BRANCH), the grounds' 0.2 mm (their
class), the fan pair 0.8 mm (N-3, FAN); nothing crosses stage 7's walls (G-10, B-17); no via in
stage 9's NO_VIA areas; no In1.Cu or In2.Cu copper.

HAND-PLANNED (fixed()): the ways the earlier stages held for this one, laid as they were held:
- stage 10's PROTECT_WAYS;
- stage 11's FAN_WAY: FAN_12V from D44.1 to J52.2 and FAN_RTN from NT2.1 to J52.1, as stage
  11's fan_probe() found them on the board as stage 11 starts (rev B's fan headers J52 and J53
  stand at the left edge, the inlet at the east: the pair crosses the digital field, which
  stage 11 fills).

THE FAN PAIR (fan()): the rest of each fan net (C147, C148 at the inlet, J53 beside J52) joined
to FAN_WAY on the outer layers at N-3's 0.8 mm, nearest pad first, inside the DGND region
(G-24).

THE RAIL AND GROUND PADS (stubs()): every other SMD pad of +12V, -12V, +5V, +3V3, AGND, DGND and
INTAN_GND with no copper of its own: an F.Cu stub of at most STUB_MAX mm (the escape probe's
way, escape.way) to a via that stands inside its own plane's fill (fill_ok(): the via's copper
0.35 mm inside, on the board through stage 11), so that the via reaches the plane. A
straddler's pad leaves from its outer end (stage 4's fences, B-13-ALL). Pads with no such way
(LONG) are routed on the outer layers to their net's copper.

THE PLANES (plane_check()): ruling 65 (the controller's neck ruling, task R13): no plane's
first split at NECK_FLOOR or under but a forced neck this stage's pins make, listed with what it
feeds (FORCED_NECKS) and over NECK_FORCED; a DGND piece on the path to NT1 keeps NECK_FLOOR
(G-8), and the main +5V path N-3's width with twice its margin (MAIN_NECK). Each pour is one
island. Where a via made a neck that need not be, it is held out (NECK_KEEPS), found by
measurement.

COMPLETE: the nine nets left for this stage. DUE: G-3 (FAN_RTN's one tie, never flooded).

The vias stages 10 and 11 took out of their own pads' rings (pad_vias.py) keep their places in
this stage's grid (pad_vias.hold_removed).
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
    """{pad key or net: [fixed pieces]}: every way an earlier stage held for this one."""
    from hardware.gen.route.stages import s10_comparators as s10
    from hardware.gen.route.stages import s11_remaining_digital as s11
    out = {}
    for key, (net, w, pts, via) in s10.PROTECT_WAYS.items():
        out[key] = [_t(net, pts, max(w, width(net))), _v(net, via)]
    for net, (tracks, vias) in s11.FAN_WAY.items():
        out[net] = [_t(net, pts, W_FAN, layer) for layer, pts in tracks] + \
            [_v(net, at) for at in vias]
    return out


def fixed() -> list[dict]:
    h = held()
    out = []
    for key in sorted(h):
        out += h[key]
    return out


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
# Stage 9's NO_VIA (the planes' passages at the mux bank and J36) and NECK_KEEPS: the boxes this
# stage's own vias are held out of, each found by measurement (plane_check): (x0, y0, x1, y1,
# the plane's net, whose own vias may stand there, since they cut no hole in it).
NECK_KEEPS: list = []


def keep_boxes(net=None):
    """via_keeps()'s rectangles, as (x0, y0, x1, y1), for checking a point."""
    from hardware.gen.route.stages import s09_analog_distribution as s9
    return list(s9.NO_VIA) + [b[:4] for b in NECK_KEEPS if net is None or b[4] != net]


def via_keeps(net=None):
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages import s09_analog_distribution as s9
    return list(s9.no_via()) + [rect_area(*b[:4], (F, B)) for b in NECK_KEEPS
                                if net is None or b[4] != net]


# ---- the pads -----------------------------------------------------------------------------------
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
    pads = sorted(pads, key=lambda p: (p.key not in FIRST, FIRST.index(p.key) if p.key in FIRST
                                       else 0, p.key))
    for p in pads:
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


# Pads laid before the rest, in this order (by measurement; none yet).
FIRST: list = []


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
# Its way across the board, and its square crossing of the camera-sync lanes, are stage 11's
# FAN_WAY (fan_diag(), ruling 114), laid here fixed (held()); fan() joins the rest of its pads.
FAN_POPS = 4_000_000


def _seg_area(a, b, r, lays):
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    return seg_area(tuple(a), tuple(b), r, lays)


def _len(path):
    return sum(math.dist(a, b) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:]))


def fan(ctx, say=print) -> None:
    """Each fan net's pads that FAN_WAY (fixed) does not end in, joined to the net's copper
    nearest first, on the outer layers at 0.8 mm, stage 7's walls kept, no via in the keeps;
    clear of the stubs still to come (alone_ways), else not."""
    from hardware.gen.route.search import Copper, route_connection
    from hardware.gen.route.stages import s07_split_crossings as s7
    g = ctx.grid
    resv = reserved_areas(getattr(ctx, "alone", None) or {})
    ends = {}
    for n, q in _ends(ctx):
        ends.setdefault(n, []).append(q)
    for net in ("FAN_12V", "FAN_RTN"):
        joined = [q for q in ends.get(net, ())]
        left = [p for p in sorted(g.pads, key=lambda p: p.key) if p.net == net and not any(
            p.bbox[0] <= q[0] <= p.bbox[2] and p.bbox[1] <= q[1] <= p.bbox[3] for q in joined)]
        while left:
            left.sort(key=lambda p: (min(math.dist(p.at, q) for q in joined), p.key))
            goal = left.pop(0)
            t = time.time()
            path = None
            for rv in (resv, []):
                path = route_connection(g, net, [Copper(net, layers=(F, B))], [goal], (F, B),
                                        width=W_FAN, avoid=s7.walls() + rv,
                                        via_avoid=via_keeps(net), max_pops=FAN_POPS)
                if path is not None:
                    break
            if path is None:
                say(f"  {net} -> {goal.key}: FAILED ({time.time() - t:.0f} s)", flush=True)
                ctx.failed.setdefault(net, []).append(goal.key)
                continue
            say(f"  {net} -> {goal.key}: {_len(path):.1f} mm, {len(path.vias())} vias "
                f"({time.time() - t:.0f} s)", flush=True)
            ctx.result.add_path(path)
            g.add_copper(ctx.result, origin=f"stage-{STAGE:02d}")
            joined.append(goal.at)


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


# The star: NT1, NT2 and NT3 and stage 3's copper between them, as the box of the three ties'
# pads (stage 3: the DGND bar joins NT2.2 and NT3.2 to NT1.2; NT1's AGND pad is its east end).
def _star():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import placed
    boxes = [placed.box(k) for r in STAR_REFS for k in (f"{r}.1", f"{r}.2")]
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes),
            max(b[3] for b in boxes))


STAR = _star()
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
ACCEPTED_NECKS: dict = {}    # rev B: stages 2 to 11 leave no neck at NECK_FLOOR or under
# This stage's forced necks (the ruling above), by measurement on the routed stage:
# {NET:LAYER: [((x0, y0, x1, y1): a box that holds the piece, the width it splits off at)]}.
FORCED_NECKS: dict = {}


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
    line.add_fences(sorted(LINES))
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
