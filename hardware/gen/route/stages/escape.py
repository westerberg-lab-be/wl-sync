"""The stages' escape probe and reserved ways out, shared by stages 6 to 10 (task R11 fix
round 1). Before it, each stage carried its own copy of probe_near(), and stages 9 and 10
their own protect_ways(); the copies differed only in the parameters below.

- probe_near(): every SMD pad within PROBE_NEAR mm of this stage's copper, on a net of two or
  more pads that the stage does not complete and that has no copper ending in it yet, must
  still reach a via site by an F.Cu stub of at most PROBE_TRACK mm. These are the later
  stages' pads round the stage's copper. Returns the pads that cannot (walled off).
- ways(): for named pads, the way out the same probe finds (an F.Cu stub to a via site), as
  areas to reserve while a stage routes, so that its own copper does not take them.
- fanout(): the probe's way out for a pad the grid search cannot leave (task 11 batch 2, fix
  round 1). A 0.2 mm track centred on a pad of a 0.4 mm pitch row (U78, the MCU's QFN) has
  exactly 0.2 mm to each neighbour, which is legal, but the grid holds every clearance
  MARGIN (0.01 mm) wider, so the search cannot take the first step out of any such pad, on
  any board. fanout() lays that first step exactly: a straight stub from the pad's centre
  along its long axis, away from its part, out past the row's ends, its clearance measured
  against the true shapes by the grid's own clearance model (Grid._limits) without the
  margin; the grid search goes on from the stub's end to a via site. probe_near() and
  escapes() take it when the grid search finds no way.
- probe_width(): the width a pad is probed at: its net's (Rules.width), except for the pads
  of NECKED (U78's +3V3_FIB and +1V1_FIB pads), probed at their own width. A rail's 0.4 mm
  (N-6) leaves no 0.2 mm pad at 0.4 mm pitch on any board, so the probe would report those
  pads walled whatever a stage laid; at the pad's width it still measures whether a stage's
  copper walled them. Listed by name, pending stage 12's neck ruling (like S-5's): any other
  pad narrower than its track is probed at the track's width, as before.

Not a stage module: the driver loads only sNN_<name>.py.
"""
from __future__ import annotations

import math

F, B = "F.Cu", "B.Cu"
PROBE_NEAR = 3.0
PROBE_TRACK = 5.0


def _seg_d(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    ll = vx * vx + vy * vy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / ll))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def _inside(x, y, poly):
    inside = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


def _seg_seg(a, b, c, d) -> float:
    """The distance between segments ab and cd (0 if they cross)."""
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2 = orient(c, d, a), orient(c, d, b)
    d3, d4 = orient(a, b, c), orient(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4:
        return 0.0
    return min(_seg_d(a, c, d), _seg_d(b, c, d), _seg_d(c, a, b), _seg_d(d, a, b))


def shape_distance(shape, a, b) -> float:
    """The exact distance from segment ab to a grid Shape's copper (0 if they meet)."""
    if shape.kind == "circle":
        cx, cy, r = shape.data
        return max(0.0, _seg_d((cx, cy), a, b) - r)
    if shape.kind == "seg":
        ax, ay, bx, by, hw = shape.data
        return max(0.0, _seg_seg(a, b, (ax, ay), (bx, by)) - hw)
    poly = [tuple(q) for q in shape.data]
    if _inside(a[0], a[1], poly) or _inside(b[0], b[1], poly):
        return 0.0
    return min(_seg_seg(a, b, p, q) for p, q in zip(poly, poly[1:] + poly[:1]))


def stub_clear(grid, net, a, b, width, layer=F) -> list:
    """The objects a straight `width` track of `net` from a to b on `layer` comes too close
    to, by the grid's own clearance model (Grid._limits) without its MARGIN: [] when clear.
    Each as (its net, its name or kind)."""
    from hardware.gen.route.grid import MARGIN
    q = grid._query(net, width, (layer,), None)
    pad = grid.reach
    box = (max(0, grid.ix(min(a[0], b[0]) - pad)), max(0, grid.iy(min(a[1], b[1]) - pad)),
           min(grid.nx - 1, grid.ix(max(a[0], b[0]) + pad)),
           min(grid.ny - 1, grid.iy(max(a[1], b[1]) + pad)))
    bad = []
    for i in grid.objs_in(box):
        o = grid.objs[i]
        trk, _ = grid._limits(q, o)
        for _L, t in trk:
            if shape_distance(o.shape, a, b) < t - MARGIN - 1e-6:
                bad.append((o.netname, o.name or o.kind))
                break
    return bad


def _axis(grid, p):
    """Pad p's long axis pointing away from its part's centre (the mean of its pads), and
    the distance from its centre to its outer end along it; None for a pad that is not at
    least 1.5 times as long as it is wide (no one way out of it)."""
    x0, y0, x1, y1 = p.bbox
    w, h = x1 - x0, y1 - y0
    own = [q.at for q in grid.pads if q.ref == p.ref]
    cx = sum(q[0] for q in own) / len(own)
    cy = sum(q[1] for q in own) / len(own)
    if w >= 1.5 * h:
        return ((1.0 if p.at[0] >= cx else -1.0, 0.0), w / 2)
    if h >= 1.5 * w:
        return ((0.0, 1.0 if p.at[1] >= cy else -1.0), h / 2)
    return None


# The pads probed at their own width, not their net's (probe_width()): U78's rail pads, 0.2 mm
# wide at 0.4 mm pitch on RAIL_BRANCH nets (0.4 mm), until stage 12 rules their neck (task 11
# batch 2, the controller's ruling of 2026-12-20).
NECKED = {"U78": frozenset({"+3V3_FIB", "+1V1_FIB"})}


def probe_width(grid, p) -> float:
    """The width pad p is probed at (module docstring): its net's track width, or for a pad
    of NECKED narrower than that, its own width (never under N-8's 0.2 mm)."""
    w = grid.rules.width(p.net)
    if p.net not in NECKED.get(p.ref, ()):
        return w
    x0, y0, x1, y1 = p.bbox
    return min(w, max(min(x1 - x0, y1 - y0), 0.2))


def fanout(grid, p, max_cost, avoid=None, reach=0.5, width=None):
    """Pad p's way out when the grid search cannot leave it (module docstring): a straight
    F.Cu stub from its centre out along its long axis to a grid point up to `reach` mm past
    its outer end, clear by stub_clear(), then the grid search from there to a via site, the
    two together at most `max_cost` mm of track from the pad's end, at `width` (the net's if
    None). Returns (stub end, Path), or None."""
    from hardware.gen.route.search import ViaSite, rect_area, route_connection
    ax = _axis(grid, p)
    if ax is None:
        return None
    (ux, uy), half = ax
    width = grid.rules.width(p.net) if width is None else width
    k = 1
    while k * grid.pitch <= reach + 1e-9:
        ext = k * grid.pitch
        k += 1
        ex = p.at[0] + ux * (half + ext)
        ey = p.at[1] + uy * (half + ext)
        e = (grid.x(grid.ix(ex)), grid.y(grid.iy(ey)))
        if stub_clear(grid, p.net, p.at, e, width):
            return None                  # the stub meets copper: no longer one does better
        h = grid.pitch * 0.4
        path = route_connection(grid, p.net, [rect_area(e[0] - h, e[1] - h, e[0] + h,
                                                        e[1] + h, (F,))],
                                [ViaSite()], (F,), allow_via=False, width=width,
                                max_cost=max_cost - ext, avoid=avoid)
        if path is not None:
            return e, path
    return None


def escapes(grid, p, max_cost=PROBE_TRACK, avoid=None):
    """Whether pad p reaches a via site by an F.Cu stub of at most `max_cost` mm, at
    probe_width(): the grid search (way()), or for a pad it cannot leave, fanout()."""
    w = probe_width(grid, p)
    if way(grid, p, max_cost, avoid=avoid, width=w) is not None:
        return True
    return fanout(grid, p, max_cost, avoid=avoid, width=w) is not None


def probe_near(ctx, line, done, skip_refs=frozenset(), skip_keys=frozenset(),
               near=PROBE_NEAR, track=PROBE_TRACK) -> list[str]:
    """The pads walled off by the stage's copper (module docstring). `done`: the nets the
    stage completes (or owns), not probed; `skip_refs`/`skip_keys`: parts and pads the stage
    reserves another way (stage 9's mux bank) or that were walled before it. Straddlers
    (stage 4's LINES) are stage 4's probe's, through `line`, whose fences hold here too."""
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    res = ctx.result.as_dict()
    mine = [(t["pts"][k], t["pts"][k + 1]) for t in res["tracks"] +
            [f["track"] for f in res["fixed"] if "track" in f]
            for k in range(len(t["pts"]) - 1)]
    mine += [(v["at"], v["at"]) for v in res["vias"] + [f["via"] for f in res["fixed"]
                                                        if "via" in f]]
    ends, through = [], {}
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            ends += [(t["net"], t["pts"][0]), (t["net"], t["pts"][-1])]
            through.setdefault(t["net"], []).extend(zip(t["pts"], t["pts"][1:]))
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            ends.append((v["net"], v["at"]))
    count = {}
    for p in ctx.grid.pads:
        count[p.net] = count.get(p.net, 0) + 1
    stuck, probed = [], []
    for p in sorted(ctx.grid.pads, key=lambda p: p.key):
        if not p.smd or not p.net or count[p.net] < 2 or p.net in done or p.ref in LINES:
            continue
        if p.ref in skip_refs or p.key in skip_keys:
            continue
        x0, y0, x1, y1 = p.bbox
        half = max(x1 - x0, y1 - y0) / 2
        if min(_seg_d(p.at, a, b) for a, b in mine) > near + half:
            continue
        if any(n == p.net and _inside(q[0], q[1], list(p.polygon)) for n, q in ends):
            continue                                  # it has copper: it has left
        if any(_seg_d(p.at, a, b) < 0.05 for a, b in through.get(p.net, [])):
            continue                # its own net's track runs through its centre (task R12c:
            #                         stage 6's BARCODE_RAW along U15's pins 2 to 9)
        probed.append(p.key)
        w = probe_width(ctx.grid, p)
        path = route_connection(ctx.grid, p.net, [p], [ViaSite()], (F,), allow_via=False,
                                max_cost=track, avoid=line.fences, width=w)
        if path is None and fanout(ctx.grid, p, track, avoid=line.fences, width=w) is None:
            stuck.append(p.key)
    print(f"probe near this stage's copper: {len(probed)} pads {probed}")
    return stuck


def way(grid, p, max_cost, avoid=None, via_avoid=None, width=None):
    """Pad p's way out as the probe's grid search finds it: the Path, or None. `width`: the
    net's if None."""
    from hardware.gen.route.search import ViaSite, route_connection
    return route_connection(grid, p.net, [p], [ViaSite()], (F,), allow_via=False,
                            max_cost=max_cost, avoid=avoid, via_avoid=via_avoid, width=width)


def ways(ctx, keys, max_cost, avoid=None, via_avoid=None, failed=None) -> list:
    """The named pads' ways out (way()), reserved: 0.45 mm round each stub's segments on
    F.Cu, 0.65 mm round its via site on both outer layers. A pad with no way is skipped, or
    recorded in `failed` (as protect-<pad>) when given. [Area]."""
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    out = []
    for p in sorted(ctx.grid.pads, key=lambda p: p.key):
        if p.key not in keys:
            continue
        path = way(ctx.grid, p, max_cost, avoid=avoid, via_avoid=via_avoid)
        if path is None:
            if failed is not None:
                failed[f"protect-{p.key}"] = [p.key]
            continue
        for t in path.tracks():
            out += [seg_area(a, b, 0.45, (F,)) for a, b in zip(t["pts"], t["pts"][1:])]
        end = path.cells[-1][1:]
        out.append(seg_area(end, end, 0.65, (F, B)))
    return out
