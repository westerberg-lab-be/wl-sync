"""The stages' escape probe and reserved ways out, shared by stages 6 to 10 (task R11 fix
round 1). Before it, each stage carried its own copy of probe_near(), and stages 9 and 10
their own protect_ways(); the copies differed only in the parameters below.

- probe_near(): every SMD pad within PROBE_NEAR mm of this stage's copper, on a net of two or
  more pads that the stage does not complete and that has no copper ending in it yet, must
  still reach a via site by an F.Cu stub of at most PROBE_TRACK mm. These are the later
  stages' pads round the stage's copper. Returns the pads that cannot (walled off).
- ways(): for named pads, the way out the same probe finds (an F.Cu stub to a via site), as
  areas to reserve while a stage routes, so that its own copper does not take them.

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
        path = route_connection(ctx.grid, p.net, [p], [ViaSite()], (F,), allow_via=False,
                                max_cost=track, avoid=line.fences)
        if path is None:
            stuck.append(p.key)
    print(f"probe near this stage's copper: {len(probed)} pads {probed}")
    return stuck


def way(grid, p, max_cost, avoid=None, via_avoid=None):
    """Pad p's way out as the probe finds it: the Path, or None."""
    from hardware.gen.route.search import ViaSite, route_connection
    return route_connection(grid, p.net, [p], [ViaSite()], (F,), allow_via=False,
                            max_cost=max_cost, avoid=avoid, via_avoid=via_avoid)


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
