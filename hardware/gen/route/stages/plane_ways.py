"""The rail and ground pads' ways to their planes (task 11n, ruling 133), shared by stage 11,
which holds them, and stage 12, which lays them.

A pad's way is an F.Cu stub, as wide as stage 12 draws it (RAIL_W on a rail, GND_W on a
ground), at most STUB_MAX mm long, to a via inside its own plane's fill. Until task 11n stage 11
held and probed ways with escape.way(), which asks for less: the net's class width, and a via
anywhere, over another net's plane too. So stage 12 found pads with no way that stage 11's
probe had passed (task 11k: R220.1, D12.2, U72.20, U10.1). escape.ways()'s areas also let
another net's via within 0.65 mm of a held via, where 0.8 is the rule.

- fills(), fill_avoid(): where a via of a plane net meets its plane, from KiCad's own fill of
  the board as it stands;
- todo(): the plane nets' SMD pads with no copper yet;
- lay(): each pad's way, one after the other, each clear of the ways before it and with every
  other pad's way alone reserved, then a repair round: what stage 12's stubs() does. The ways
  are soft copper on the grid (GROUP) until clear();
- long_ways(): the pads with no such stub, routed to their net's copper or to a via in their
  own plane farther off, on every signal layer;
- items(): the ways as s11.held_keep() takes them.

Not a stage module: the driver loads only sNN_<name>.py.
"""
from __future__ import annotations

import math

F, B = "F.Cu", "B.Cu"
GND, PWR = "In1.Cu", "In4.Cu"         # S-1 (ruling 122): L2 the grounds, L5 the rails
PLANE = {"+12V": PWR, "-12V": PWR, "+5V": PWR, "+3V3": PWR,
         "AGND": GND, "DGND": GND, "INTAN_GND": GND}
RAILS = ("+12V", "-12V", "+5V", "+3V3")
RAIL_W, GND_W = 0.4, 0.2              # N-6; the grounds' class (Default)
STUB_MAX = 5.0                        # the escape probe's way (escape.PROBE_TRACK)
FILL_MARGIN = 0.35                    # a via's copper (0.3) and a little, inside the fill
FILL_STEP = 0.25                      # the via-site raster
HOLE_APART = 0.3 + 0.25 + 0.01        # two holes 0.3 mm wide, 0.25 mm edge to edge (the board's rule)
NEAR = 8.0                            # the other pads whose ways a pad's own is kept clear of
REPAIR_MM = 5.0
GROUP = "plane-ways"
# Stage 3 joins the star's net ties to DGND on 2 mm copper, and G-8 forbids anything narrower
# there (stage 3's test walks NT1's copper through them), so none gets a stub.
STAR_REFS = ("NT1", "NT2", "NT3")


def width(net) -> float:
    return RAIL_W if net in RAILS else GND_W


def spec(net) -> str:
    return f"{net}:{PLANE[net]}"


# ---- where a via reaches its plane ------------------------------------------------------------
def fills(ctx) -> dict:
    """{NET:LAYER: rings}: the planes' fills on the placed board with the copper so far."""
    from hardware.gen.route import plane_necks
    from hardware.gen.route.stages.s11_remaining_digital import placed_board
    return plane_necks.fills(placed_board(ctx), list(ctx.earlier) + [ctx.result],
                             [spec(n) for n in sorted(PLANE)])


def _rings(fill, box) -> list:
    import numpy as np
    out = []
    for poly in fill:
        for ring in poly:
            a = np.asarray(ring, dtype=float)
            if not (a[:, 0].max() < box[0] or a[:, 0].min() > box[2]
                    or a[:, 1].max() < box[1] or a[:, 1].min() > box[3]):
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
            if c.any():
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


def fill_avoid(fill, cx, cy, half, step=FILL_STEP) -> list:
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
    big = 1e4
    return out + [rect_area(-big, -big, big, y0, (F, B)), rect_area(-big, y1, big, big, (F, B)),
                  rect_area(-big, y0, x0, y1, (F, B)), rect_area(x1, y0, big, y1, (F, B))]


# ---- the pads -------------------------------------------------------------------------------------
def ends(ctx) -> list:
    """(net, point) of every track end and via of the copper so far."""
    out = []
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            out += [(t["net"], t["pts"][0]), (t["net"], t["pts"][-1])]
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            out.append((v["net"], v["at"]))
    return out


def todo(ctx, keys=None) -> list:
    """The plane nets' SMD pads with no copper of their net ending in them, by key; of `keys`
    alone when given."""
    at = {}
    for n, q in ends(ctx):
        at.setdefault(n, []).append(q)
    out = []
    for p in sorted(ctx.grid.pads, key=lambda p: p.key):
        if p.net not in PLANE or not p.smd or p.ref in STAR_REFS:
            continue
        if keys is not None and p.key not in keys:
            continue
        x0, y0, x1, y1 = p.bbox
        if not any(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in at.get(p.net, ())):
            out.append(p)
    return out


def named(pads) -> dict:
    """{name: pad}: its key, and for a part's second pad of one number (U1.2 and its tab) the
    key with "#2"."""
    out = {}
    for p in pads:
        k, n = p.key, 2
        while k in out:
            k, n = f"{p.key}#{n}", n + 1
        out[k] = p
    return out


def _none(_net):
    return []


def term(ctx, line, p):
    """Pad p as a search's terminal. A barrier part's leaves by its outer end (stage 4's fences);
    one of two pads of one number (U1.2 and its tab) is its own copper, where the engine takes a
    Pad by its number and would start both ways on one."""
    from hardware.gen.route.search import Copper
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    if p.ref in LINES:
        return line.term(p.key)
    if sum(q.key == p.key for q in ctx.grid.pads) > 1:
        return Copper(p.net, pads=True, layers=tuple(p.layers), clip=p.bbox)
    return p


def own_vias(ctx, net) -> list:
    """[(x, y, is it hard copper)]: the net's vias on the grid."""
    out = []
    for i in ctx.grid.copper_objs(net):
        o = ctx.grid.objs[i]
        if o.kind == "via":
            x0, y0, x1, y1 = o.shape.bbox
            out.append(((x0 + x1) / 2, (y0 + y1) / 2, o.group is None))
    return out


def apart(ctx, net) -> list:
    """via_avoid areas: HOLE_APART round each of the net's own vias, whose copper the engine
    does not keep apart (two +12V vias 0.05 mm apart, task 11n)."""
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    return [seg_area((x, y), (x, y), HOLE_APART, (F, B)) for x, y, _ in own_vias(ctx, net)]


def way(ctx, fill, p, line, avoid=(), via_avoid=()):
    """Pad p's way (module docstring): the Path, or None; to a via of its own, or to one its net
    has already (no other way's, which may move). `line`: stage 4's fences (IntanLine)."""
    from hardware.gen.route.search import Copper, ViaSite, route_connection
    x0, y0, x1, y1 = p.bbox
    half = STUB_MAX + max(x1 - x0, y1 - y0) / 2 + 0.5
    goals = [ViaSite()] + [
        Copper(p.net, layers=(F,), clip=(x - 0.1, y - 0.1, x + 0.1, y + 0.1))
        for x, y, hard in own_vias(ctx, p.net) if hard and math.dist((x, y), p.at) < half]
    return route_connection(ctx.grid, p.net, [term(ctx, line, p)], goals, (F,), allow_via=False,
                            width=width(p.net), max_cost=STUB_MAX,
                            avoid=list(line.fences) + list(avoid),
                            via_avoid=list(via_avoid) + apart(ctx, p.net)
                            + fill_avoid(fill[spec(p.net)], *p.at, half),
                            max_pops=400_000)


def reserve(path) -> list:
    """A way's reservation while the other pads' are found: (from, to, radius, layers)."""
    out = [(a, b, 0.45, (F,)) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:])]
    end = path.cells[-1][1:]
    return out + [(end, end, 0.65, (F, B))]


def lay(ctx, fill, line, pads, via_avoid=_none, avoid=_none, first=(), say=print):
    """Every pad's way, on the grid as soft copper (GROUP). Each way alone is found first; then
    `first` and then by key each is laid with the ways still to come reserved, and without if
    that leaves none. Then the repair: a laid way within REPAIR_MM is taken up, the pad's laid,
    the other's laid again or, if it has none, put back, nearest first. `avoid(net)`,
    `via_avoid(net)`: areas. ({pad key: Path}, {pad key: reservation alone}, [pad with none])."""
    from hardware.gen.route.stage import RouteResult
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    g = ctx.grid
    P = named(pads)
    va, av = {}, {}

    def find(p, extra=()):
        if p.net not in va:
            va[p.net], av[p.net] = list(via_avoid(p.net)), list(avoid(p.net))
        return way(ctx, fill, p, line, av[p.net] + list(extra), va[p.net])
    alone = {}
    for k, p in P.items():
        path = find(p)
        if path is not None:
            alone[k] = reserve(path)
    paths = {}

    def put(k, path):
        rr = RouteResult(stage=ctx.result.stage, name=GROUP)
        rr.add_path(path)
        g.add_copper(rr, group=GROUP, key=k, origin=GROUP)
        paths[k] = path

    def take(k):
        g.remove_soft(GROUP, P[k].net, k)
        return paths.pop(k)
    stuck = []
    rank = {k: i for i, k in enumerate(first)}
    for n, p in sorted(P.items(), key=lambda t: (rank.get(t[1].key, len(rank)), t[0])):
        near = [seg_area(tuple(a), tuple(b), r, lays) for k, rs in alone.items()
                if k != n and k not in paths for a, b, r, lays in rs
                if abs(a[0] - p.at[0]) < NEAR and abs(a[1] - p.at[1]) < NEAR]
        path = n in alone and (find(p, near) or find(p))
        if path:
            put(n, path)
        else:
            stuck.append(n)
    for n in [k for k in stuck if k in alone]:
        p = P[n]
        for _, k in sorted((math.dist(P[k].at, p.at), k) for k in paths
                           if math.dist(P[k].at, p.at) < REPAIR_MM):
            old = take(k)
            mine = find(p)
            if mine is not None:
                put(n, mine)
                theirs = find(P[k])
                if theirs is not None:
                    put(k, theirs)
                    stuck.remove(n)
                    say(f"  repaired {n} by laying {k} again", flush=True)
                    break
                take(n)
            put(k, old)
    return paths, alone, [P[k] for k in stuck]


LONG_LAYS = (F, "In2.Cu", "In3.Cu", B)
# mostly inside: a long way on an outer layer walls off the parts it passes
LONG_COST = {F: 3.0, B: 3.0, "In2.Cu": 1.0, "In3.Cu": 1.0}
LONG_MAX = 80.0          # mm of track at LONG_COST, and the vias' cost
ANCHOR_PAST = 4.0        # a via into the plane is looked for this far past its nearest copper
ANCHOR_TRIES = 4


def long_ways(ctx, fill, line, pads, taken=(), avoid=_none, via_avoid=_none, say=print):
    """Each pad with no stub (lay()'s third), routed to the nearest via site inside its own
    plane's fill, or if none is reached to its net's copper on the grid (the ways laid and
    their pads included, but no pad still without one): soft copper on the grid, as lay()'s.
    `taken`: the pads of other lists that have no copper yet. ({pad key: Path}, [pad with none])."""
    from hardware.gen.route.search import Copper, route_connection
    from hardware.gen.route.stage import RouteResult
    g = ctx.grid
    name = {id(p): n for n, p in named(pads).items()}
    paths, todo_, left = {}, list(pads), {p.key for p in pads} | set(taken)
    while todo_:
        stuck = []
        for p in todo_:
            src = term(ctx, line, p)
            av = list(line.fences) + list(avoid(p.net))
            va = list(via_avoid(p.net)) + apart(ctx, p.net)
            goals = [Copper(p.net, layers=LONG_LAYS)] + [
                q for q in g.pads if q.net == p.net and q.key not in left]
            path, end = _anchored(ctx, fill, p, src, av, va) or (None, False)
            to_plane = path is not None
            if path is None:
                path = route_connection(g, p.net, [src], goals, LONG_LAYS, width=width(p.net),
                                        avoid=av, via_avoid=va,
                                        layer_cost=LONG_COST, max_cost=LONG_MAX,
                                        max_pops=2_000_000, greedy="only")
            if path is None:
                stuck.append(p)
                continue
            path.end_via = end
            rr = RouteResult(stage=ctx.result.stage, name=GROUP)
            rr.add_path(path)
            g.add_copper(rr, group=GROUP, key=name[id(p)], origin=GROUP)
            paths[name[id(p)]] = path
            left.discard(p.key)
            n = sum(math.dist(a, b) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:]))
            say(f"  {p.key} ({p.net}): {n:.1f} mm, {len(path.vias())} vias"
                + (", to its plane" if to_plane else ""), flush=True)
        if len(stuck) == len(todo_):
            return paths, stuck
        todo_ = stuck               # a pad laid since may be the copper another reaches
    return paths, []


def _holds(area, x, y) -> bool:
    from hardware.gen.route.stages.escape import _inside as inside
    x0, y0, x1, y1 = area.bbox
    return x0 <= x <= x1 and y0 <= y <= y1 and inside(x, y, list(area.polygon))


def _along(ring, step=1.0):
    """Points along a ring, `step` mm apart or less."""
    for a, b in zip(ring, ring[1:] + ring[:1]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        for i in range(n):
            yield a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n


def _anchored(ctx, fill, p, src, avoid, via_avoid):
    """(the pad's way to a via site inside its own plane's fill, nearest first, does it still
    need its via there); or None."""
    from hardware.gen.route.search import rect_area, route_connection
    g, via = ctx.grid, ctx.rules.via
    near = min((math.dist(q, p.at) for poly in fill[spec(p.net)] for ring in poly[:1]
                for q in _along(ring)), default=None)
    if near is None:
        return None
    xs, ys, ok = fill_ok(fill[spec(p.net)], *p.at, near + ANCHOR_PAST)
    box = (max(0, g.ix(xs[0])), max(0, g.iy(ys[0])), min(g.nx - 1, g.ix(xs[-1])),
           min(g.ny - 1, g.iy(ys[-1])))
    _, vblk = g.masks(p.net, width(p.net), box, (F, B), via)
    sites = []
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            cx, cy = g.ix(x), g.iy(y)
            if ok[j, i] and box[0] <= cx <= box[2] and box[1] <= cy <= box[3] \
                    and not vblk[cy - box[1], cx - box[0]]:
                sites.append((math.dist((g.x(cx), g.y(cy)), p.at), g.x(cx), g.y(cy)))
    tried = []
    for _, x, y in sorted(sites):
        if len(tried) == ANCHOR_TRIES:
            return None
        if any(math.dist((x, y), q) < 1.0 for q in tried) or \
                any(_holds(a, x, y) for a in via_avoid + [a for a in avoid if B in a.layers]):
            continue                    # a site no via can take costs the search everything
        tried.append((x, y))
        h = 0.03
        path = route_connection(g, p.net, [src], [rect_area(x - h, y - h, x + h, y + h, LONG_LAYS)],
                                LONG_LAYS, width=width(p.net), avoid=avoid, via_avoid=via_avoid,
                                layer_cost=LONG_COST, max_cost=LONG_MAX, max_pops=1_000_000,
                                greedy="only")
        if path is None:
            continue
        # a via of the path's own beside the site: the site's, or too near its hole
        d = min((math.dist(v["at"], path.cells[-1][1:]) for v in path.vias()), default=None)
        if d is None or d > HOLE_APART or d < 0.1:
            return path, d is None or d > HOLE_APART
    return None


def clear(ctx, paths) -> None:
    """Take lay()'s and long_ways()'s soft copper off the grid."""
    for k, path in paths.items():
        ctx.grid.remove_soft(GROUP, path.net, k)


def items(ctx, paths) -> list:
    """The ways as held_keep() takes them: (net, layer or None for a via, points, width)."""
    out = []
    for _, path in sorted(paths.items()):
        out += [(path.net, t["layer"], [tuple(q) for q in t["pts"]], t["width"])
                for t in path.tracks()]
        for v in path.vias():
            out.append((path.net, None, [tuple(v["at"])] * 2, ctx.rules.via[0]))
    return out
