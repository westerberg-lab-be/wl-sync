"""The fan pair's way: FAN_12V from D44 and FAN_RTN from NT2.1 to the fan headers J52 and J53,
found on the board through stage 10 and held for stage 12. Stage 11 keeps it free.

It has its own module (ruling 127): the probe ran inside stage 11 before, so nothing could
check its way until a stage 11 was built, and the way stage 11 held crossed stage 7's
CAM_FRAME_EYE_CLAMP and CAM_FRAME_BEH_CLAMP unseen.
tests/hardware/test_route_breakout.py::test_fan_way_is_free judges FAN_WAY below against every
committed route file. After a change to the copper of stages 2 to 10, print it anew with
`python3 -m hardware.gen.route.fan_way` and paste it."""

from __future__ import annotations

from hardware.gen.route.stages import placed

F, B = "F.Cu", "B.Cu"


def _r(v):
    return round(v, 4)


# ---- FAN_WAY: the fan pair's way, held for stage 12 ----------------------------------------------
# The fan pair (FAN_12V from D44, FAN_RTN from NT2.1, 0.8 mm, N-3) runs from the inlet at the
# east to J52 and J53 at the left edge, across the whole digital field. Stage 11's copper fills
# that field (J3's escapes, the clamp ends, J7's legs from the input buffers south to J7), so the
# pair's way is found first, on the board as stage 11 starts, and held (rev A's FAN_WAY and
# FAN_HOP: the controller's ruling, task R12 fix round 1, that stage 11 keeps R13's fan way
# free). fan_probe() finds it: FAN_12V from D44.1 to J52.2, then FAN_RTN from NT2.1 to J52.1
# within FAN_PAIR_MM of FAN_12V's copper but near its own ends; neither enters the field
# north of the input buffers' south edge (J3's and the clamp ends' field: x from U5's courtyard
# to U7's, FAN_FIELD), and neither runs on F.Cu between the buffers and J7 (J7's legs' field),
# which J7's legs cross on F.Cu. Stage 12 lays FAN_WAY as found (s12 fixed()).
#
# The pair crosses the camera-sync lanes (stage 6, B.Cu: west along y 59.3 to 65.3, then north-
# west to J13, J15 and J17) once, square, on their north-west runs (routing-brief §"Closed during
# routing": the user's decision of 2026-11-29 as task R13 carried it out; check_stage_12's
# CROSS_TOL_DEG): each net runs a straight F.Cu diagonal (fan_diag()) across the lanes, north-
# east to south-west, perpendicular to them, and its way is found in two parts, the inlet to the
# diagonal's north end and its south end to the header. The lanes are rev A's (stage 6 re-routed
# them where rev A had them: corner sums x + y from 116.4, north-west runs at x - y from -14.2 to
# 23.15), so rev A's diagonals cross them as before: FAN_DIAG_SUM and FAN_DIAG_NORTH are rev A's
# FAN_DIAG (s12, task R13); the south ends mirror the north ends about the lanes' band.
FAN_NETS = (("FAN_12V", "D44.1", "J52.2"), ("FAN_RTN", "NT2.1", "J52.1"))
FAN_HEADERS = ("J52", "J53")
FAN_ENDS = ("J52.1", "J53.1")   # FAN_RTN's header pins
FAN_W = 0.8                # N-3
FAN_PAIR_MM = 3.0          # rev A's (s12 FAN_PAIR_MM): FAN_RTN's centre within this of FAN_12V's
FAN_PAIR_STEPS = (3.0, 6.0)   # rev A's: the corridor widened until FAN_RTN fits
FAN_END_MM = 6.0           # and free this close to its own ends
FAN_PROBE_POPS = 4_000_000
LANES = ("CAM_SYNC_BEH1", "CAM_SYNC_BEH2", "CAM_SYNC_BEH3", "CAM_SYNC_BEH4", "CAM_SYNC_EYE")
FAN_DIAG_SUM = {"FAN_12V": 114.0, "FAN_RTN": 115.7}     # rev A's x + y of each diagonal
FAN_DIAG_NORTH = {"FAN_12V": 26.0, "FAN_RTN": 25.3}     # rev A's x - y at its north end


def lane_band(results) -> tuple:
    """(lowest x - y, highest x - y, lowest corner x + y) of the camera-sync lanes' north-west
    runs (each lane's longest B.Cu segment running x and y down together) in `results` (route
    results)."""
    run = {}
    for r in results:
        d = r if isinstance(r, dict) else r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if t["net"] not in LANES or t["layer"] != B:
                continue
            for a, b in zip(t["pts"], t["pts"][1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                if abs(abs(dx) - abs(dy)) < 1e-6 and dx * dy > 0 and \
                        abs(dx) > run.get(t["net"], (0.0,))[0]:
                    run[t["net"]] = (abs(dx), a, b)
    d = [a[0] - a[1] for _, a, _ in run.values()]
    return min(d), max(d), min(max(a[0] + a[1], b[0] + b[1]) for _, a, b in run.values())


def fan_diag(band) -> dict:
    """{net: (north end, south end)} of each fan net's diagonal across the lanes: x + y =
    FAN_DIAG_SUM, from x - y = FAN_DIAG_NORTH to its mirror about the lanes' band `band`
    (lane_band()). The diagonals must lie under the lowest corner (so that they cross the
    north-west runs, not the corners) and their ends outside the band."""
    lo, hi, corner = band
    out = {}
    for net, c in FAN_DIAG_SUM.items():
        n = FAN_DIAG_NORTH[net]
        sd = lo - (n - hi)
        assert c < corner and n > hi and sd < lo, (net, band)
        out[net] = (((c + n) / 2, (c - n) / 2), ((c + sd) / 2, (c - sd) / 2))
    return {k: (tuple(_r(v) for v in a), tuple(_r(v) for v in b)) for k, (a, b) in out.items()}


def fan_fields(m):
    """The two fields the fan's way keeps out of, from the placed courtyards, grown by `m`:
    [Area]."""
    from hardware.gen.route.search import rect_area
    u5, u7, j7 = (placed.footprint(r).crtyd for r in ("U5", "U7", "J7"))
    return [rect_area(u5[0] - m, -1e4, u7[2] + m, u5[3] + m, (F, B)),
            rect_area(u5[0] - m, u5[3] + m, u7[2] + m, j7[1], (F,))]


def fan_margins(rules):
    """{net: how far its centre line keeps off the fields}: FAN_RTN leaves a 0.2 mm track's
    way out of a buffer's end between the courtyard and itself (the track, its clearance on
    each side, the fan track's half width); FAN_12V runs one pair pitch (its width and the
    clearance) further out, so that FAN_RTN can run beside it on the fields' side."""
    c = rules.clearance("FAN_12V", "FAN_RTN", F)
    w = rules.width("EVT_D0_CLAMP")
    rtn = w + 2 * c + FAN_W / 2
    return {"FAN_RTN": round(rtn, 3), "FAN_12V": round(rtn + FAN_W + c, 3)}


def fan_probe(grid, earlier) -> dict:
    """{net: (tracks [(layer, points)], vias [point])} of the fan pair's way on `grid`, the
    board through `earlier` (FAN_WAY's comment); a net with no way is left out."""
    from hardware.gen.route.search import Copper, rect_area, route_connection
    from hardware.gen.route.stage import RouteResult
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    P = {p.key: p for p in grid.pads}
    diag = fan_diag(lane_band(earlier))
    out, laid = {}, RouteResult(stage=11, name="fan-probe")
    first, ends = None, []
    margin = fan_margins(grid.rules)
    for net, a, b in FAN_NETS:
        north, south = diag[net]
        d = {"track": {"net": net, "layer": F, "width": FAN_W, "pts": [list(north), list(south)]}}
        mine = RouteResult(stage=11, name="fan-diag")
        mine.fixed = [d]
        grid.add_copper(mine, group="fan-probe", key=net + "-diag")
        h = 0.05
        parts = []
        for src, goal in ((P[a], north), (south, P[b])):
            if not isinstance(src, tuple):
                g = rect_area(goal[0] - h, goal[1] - h, goal[0] + h, goal[1] + h, (F,))
                srcs, goals = [src], [g]
            else:
                srcs = [Copper(net, layers=(F,), clip=(src[0] - h, src[1] - h, src[0] + h,
                                                       src[1] + h))]
                goals = [goal]
            path = None
            for r in (None,) if first is None else FAN_PAIR_STEPS:
                within = None
                if first is not None:
                    within = [seg_area(q, e, r, (F, B)) for la, pts in first[0]
                              for q, e in zip(pts, pts[1:])] + ends
                path = route_connection(grid, net, srcs, goals, (F, B), width=FAN_W,
                                        avoid=s7.walls() + fan_fields(margin[net]),
                                        within=within, via_avoid=s9.no_via(),
                                        max_pops=FAN_PROBE_POPS)
                if path is not None:
                    break
            if path is None:
                break
            parts.append(path)
            laid.add_path(path)
            grid.add_copper(laid, group="fan-probe", key=net)
        if len(parts) < 2:
            continue
        tracks = [(t["layer"], [tuple(q) for q in t["pts"]]) for t in parts[0].tracks()]
        # the diagonal, from where the first part ends (on the grid, within a cell of its
        # north end) to where the second starts
        tracks.append((F, [tuple(_r(v) for v in parts[0].cells[-1][1:]),
                           tuple(_r(v) for v in parts[1].cells[0][1:])]))
        tracks += [(t["layer"], [tuple(q) for q in t["pts"]]) for t in parts[1].tracks()]
        vias = [tuple(v["at"]) for p_ in parts for v in p_.vias()]
        out[net] = (tracks, vias)
        if first is None:
            first = out[net]
            # and the inlet's end: every fan pad there (all but the headers') and FAN_END_MM
            ps = [q for q in grid.pads if q.net in dict((n, 0) for n, _, _ in FAN_NETS)
                  and q.ref not in FAN_HEADERS]
            ends.append(rect_area(min(q.bbox[0] for q in ps) - FAN_END_MM,
                                  min(q.bbox[1] for q in ps) - FAN_END_MM,
                                  max(q.bbox[2] for q in ps) + FAN_END_MM,
                                  max(q.bbox[3] for q in ps) + FAN_END_MM, (F, B)))
            ends += [seg_area(P[k].at, P[k].at, FAN_END_MM, (F, B)) for k in FAN_ENDS]
    for net, _, _ in FAN_NETS:
        grid.remove_soft("fan-probe", net, net)
        grid.remove_soft("fan-probe", net, net + "-diag")
    return out


# {net: ([(layer, points)], [via])}: probe_board() on the board through stage 10 (task 11m,
# 2026-12-12). The pair passes south-west of D44 on F.Cu over stage 7's two clamp runs
# (B.Cu, y 37.95 and 38.6) and goes down to B.Cu only south of them.
FAN_WAY = {
    "FAN_12V": ([
        (F, [(154.8, 23.15), (152.75, 25.2), (151.1, 25.2), (132.35, 43.95)]),
        (B, [(132.35, 43.95), (70.05, 43.95)]),
        (F, [(70.05, 43.95), (48.4, 65.5)]),
        (F, [(48.4, 65.5), (44.2, 61.3), (9.75, 61.3), (9.55, 61.5), (8.4, 61.5), (7.25, 60.35)]),
    ], [(132.35, 43.95), (70.05, 43.95)]),
    "FAN_RTN": ([
        (F, [(164.6, 41.7), (163.95, 41.7)]),
        (B, [(163.95, 41.7), (162.1, 41.7), (159.3, 38.9), (154.1, 38.9)]),
        (F, [(154.1, 38.9), (149.45, 38.9), (145.55, 35.0), (145.5, 35.0), (135.35, 45.15)]),
        (B, [(135.35, 45.15), (70.55, 45.15)]),
        (F, [(70.55, 45.15), (49.6, 66.1)]),
        (F, [(49.6, 66.1), (49.15, 66.55), (47.6, 66.55), (43.6, 62.55), (7.6, 62.55),
             (6.55, 61.5), (5.55, 61.5), (4.8, 60.75)]),
    ], [(163.95, 41.7), (154.1, 38.9), (135.35, 45.15), (70.55, 45.15)]),
}


def fan_way_items(way=None):
    """FAN_WAY (or `way`) as (net, layer or None for a via, points, width)."""
    out = []
    for net, (tracks, vias) in (FAN_WAY if way is None else way).items():
        out += [(net, la, pts, FAN_W) for la, pts in tracks]
        out += [(net, None, [v, v], 0.6) for v in vias]
    return out


def probe_board() -> dict:
    """fan_probe() on the placed board and the route files through stage 10 (or as many as
    there are), read as `route_breakout.py route` reads them. That command must have run once:
    it writes the placed board's obstacles."""
    import json

    from hardware.gen import route_breakout as rb
    from hardware.gen.route.grid import Grid
    from hardware.gen.route.rules import Rules
    from hardware.gen.route.stage import RouteResult
    obs = json.loads((rb.BUILD / "obstacles.json").read_text())
    earlier = [RouteResult.from_json(f.read_text())
               for n, f in sorted(rb.route_files().items()) if n <= 10]
    assert all(r.placement_sha256 == obs["placement_sha256"] for r in earlier), \
        "obstacles.json is not the route files' placed board: run `route_breakout.py build`"
    outer = obs["outline"]["outer"]
    grid = Grid((min(q[0] for q in outer), min(q[1] for q in outer),
                 max(q[0] for q in outer), max(q[1] for q in outer)),
                rules=Rules.load(rb.PLACED))
    grid.add_obstacles(obs, origin="board")
    for r in earlier:
        grid.add_copper(r, origin=f"stage-{r.stage:02d}")
    return fan_probe(grid, earlier)


if __name__ == "__main__":
    import pprint
    pprint.pprint(probe_board(), width=96)
