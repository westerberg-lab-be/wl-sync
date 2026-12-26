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

F, B, I2, I3 = "F.Cu", "B.Cu", "In2.Cu", "In3.Cu"


def _r(v):
    return round(v, 4)


# ---- FAN_WAY: the fan pair's way, held for stage 12 ----------------------------------------------
# The fan pair (FAN_12V from D44, FAN_RTN from NT2.1, 0.8 mm, N-3: enough on an inner layer too)
# runs from the inlet, in the DGND strip between the NI island and the split, south round the
# island and west to J52 and J53, across the whole digital field, which stage 11 fills. So its way
# is found first, on the board as stage 11 starts, and held (rev A's: task R12 fix round 1).
#
# Fiber board (ruling 202): the PFETs' drain pours (P-16) take both outer layers under the inlet,
# and stage 7's ACC_TRIG runs west on L3 along the island's south edge, so the pair runs on L4
# (dear on the outer layers), and keeps FAN_ACC_MM off ACC_TRIG's L3 run, which decides a
# timestamp, but where it crosses it square, on the run's straight piece south of D44 (FAN_CROSS).
# fan_probe() finds FAN_12V from D44.1 to J52.2, then FAN_RTN from NT2.1 to J52.1 within
# FAN_PAIR_MM of FAN_12V's copper but near its own ends. Neither enters the field north of the
# input buffers' south edge (J3's and the clamp ends', on any layer) or runs on F.Cu between the
# buffers and J7 (J7's legs') or under a buffer; between U9 and U8 there is a lane for it. Stage 12 lays FAN_WAY as found (s12 fixed()).
FAN_NETS = (("FAN_12V", "D44.1", "J52.2"), ("FAN_RTN", "NT2.1", "J52.1"))
FAN_HEADERS = ("J52", "J53")
FAN_ENDS = ("J52.1", "J53.1")   # FAN_RTN's header pins
FAN_W = 0.8                # N-3
FAN_PAIR_STEPS = (2.0, 3.0, 6.0, 10.0)   # FAN_RTN's centre within this of FAN_12V's: the first that fits
FAN_END_MM = 6.0           # and free this close to its own ends
FAN_PROBE_POPS = 12_000_000
FAN_LAYS = (F, I3, B)
FAN_COST = {F: 4.0, I3: 1.0, B: 4.0}
FAN_VIA = 6.0
FAN_ACC_MM = 0.8           # the pair's edge off ACC_TRIG's L3 centre line (N-17's facing: 0.75)
FAN_PART_MM = 1.0          # and off the buffers' courtyards, whose field stage 11's vias fill
FAN_PARTS = ("U8", "U9", "U10", "U11", "U14", "U15", "U70", "U71", "U72", "U73", "U74")
FAN_CROSS_END = 1.0        # and this far inside the ends of the piece it crosses


def fan_fields(m=0.6):
    """The two fields the fan's way keeps out of, from the placed courtyards, grown by `m`, and
    the buffers (FAN_PARTS): [Area]."""
    from hardware.gen.route.search import rect_area
    u5, u7, j7 = (placed.footprint(r).crtyd for r in ("U5", "U7", "J7"))
    return [rect_area(u5[0] - m, -1e4, u7[2] + m, u5[3] + m, (F, I2, I3, B)),
            rect_area(u5[0] - m, u5[3] + m, u7[2] + m, j7[1], (F,))] + [
        rect_area(c[0] - FAN_PART_MM, c[1] - FAN_PART_MM, c[2] + FAN_PART_MM, c[3] + FAN_PART_MM,
                  FAN_LAYS) for c in (placed.footprint(r).crtyd for r in FAN_PARTS)]


def acc_keep(earlier) -> list:
    """FAN_ACC_MM round ACC_TRIG's L3 copper, on L4, but across its longest level piece under
    D44's strip (FAN_CROSS_END inside its ends): [Area]."""
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    segs = [(tuple(a), tuple(b)) for r in earlier for d in [r if isinstance(r, dict) else r.as_dict()]
            for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]
            if t["net"] == "ACC_TRIG" and t["layer"] == I2 for a, b in zip(t["pts"], t["pts"][1:])]
    x0, _, x1, _ = placed.footprint("D44").crtyd
    level = max((s for s in segs if s[0][1] == s[1][1]
                 and x0 <= (s[0][0] + s[1][0]) / 2 <= x1), key=lambda s: abs(s[0][0] - s[1][0]))
    r = FAN_ACC_MM + FAN_W / 2
    out = [seg_area(a, b, r, (I3,)) for a, b in segs if (a, b) != level]
    (xa, y), (xb, _) = sorted(level)
    e = FAN_CROSS_END
    return out + [seg_area((xa, y), (xa + e, y), FAN_W / 2 + 0.2, (I3,)),
                  seg_area((xb - e, y), (xb, y), FAN_W / 2 + 0.2, (I3,))], ((xa, y), (xb, y))


def fan_probe(grid, earlier) -> dict:
    """{net: (tracks [(layer, points)], vias [point])} of the fan pair's way on `grid`, the
    board through `earlier` (FAN_WAY's comment); a net with no way is left out."""
    from hardware.gen.route.search import rect_area, route_connection
    from hardware.gen.route.stage import RouteResult
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    P = {p.key: p for p in grid.pads}
    out, within = {}, None
    keep, _level = acc_keep(earlier)
    for net, a, b in FAN_NETS:
        path = None
        for r in (None,) if within is None else FAN_PAIR_STEPS:
            path = route_connection(
                grid, net, [P[a]], [P[b]], FAN_LAYS, width=FAN_W, via_cost=FAN_VIA,
                layer_cost=FAN_COST, avoid=s7.walls() + s7.pour_keep() + fan_fields() + keep,
                within=None if within is None else within(r), via_avoid=s9.no_via(net),
                max_pops=FAN_PROBE_POPS, greedy=True)
            if path is not None:
                break
        if path is None:
            continue
        out[net] = ([(t["layer"], [tuple(q) for q in t["pts"]]) for t in path.tracks()],
                    [tuple(v["at"]) for v in path.vias()])
        laid = RouteResult(stage=11, name="fan-probe")
        laid.add_path(path)
        grid.add_copper(laid, group="fan-probe", key=net)
        if within is None:
            ps = [q for q in grid.pads if q.net in out or q.net == "FAN_RTN"]
            ps = [q for q in ps if q.ref not in FAN_HEADERS]
            ends = [rect_area(min(q.bbox[0] for q in ps) - FAN_END_MM,
                              min(q.bbox[1] for q in ps) - FAN_END_MM,
                              max(q.bbox[2] for q in ps) + FAN_END_MM,
                              max(q.bbox[3] for q in ps) + FAN_END_MM, FAN_LAYS)]
            ends += [seg_area(P[k].at, P[k].at, FAN_END_MM, FAN_LAYS) for k in FAN_ENDS]
            run = [(q, e) for la, pts in out[net][0] for q, e in zip(pts, pts[1:])]

            def within(r, run=run, ends=ends):
                return [seg_area(q, e, r, FAN_LAYS) for q, e in run] + ends
    for net in out:
        grid.remove_soft("fan-probe", net, net)
    return out


# {net: ([(layer, points)], [via])}: probe_board() on the board through stage 10 (task 11, 2026-12-25)
FAN_WAY = {
    "FAN_12V": ([
        (F, [(218.8, 79.85), (218.8, 80.45)]),
        (I3, [(218.8, 80.45), (218.8, 89.2), (214.3, 93.7), (188.8, 93.7), (187.8, 94.7), (182.6,
             94.7), (180.85, 96.45), (178.8, 96.45), (176.45, 94.1), (174.85, 94.1), (173.85,
             93.1), (142.45, 93.1), (135.25, 85.9), (123.55, 85.9), (123.35, 86.1), (122.25,
             86.1), (122.05, 85.9), (117.05, 85.9), (93.7, 62.55), (79.7, 62.55), (68.45, 51.3),
             (45.75, 51.3), (45.55, 51.5), (44.4, 51.5), (43.25, 50.35)]),
    ], [(218.8, 80.45)]),
    "FAN_RTN": ([
        (F, [(221.65, 84.4), (221.2, 84.85)]),
        (I3, [(221.2, 84.85), (220.05, 86.0), (220.05, 99.2), (220.95, 100.1), (220.95, 100.8),
             (220.35, 101.4), (219.4, 101.4), (219.3, 101.3), (217.95, 101.3), (217.6, 101.65),
             (217.25, 101.65), (217.05, 101.85), (214.25, 101.85), (207.7, 95.3), (188.65, 95.3),
             (187.65, 96.3), (182.45, 96.3), (181.25, 97.5), (178.1, 97.5), (175.75, 95.15),
             (174.15, 95.15), (173.15, 94.15), (141.75, 94.15), (135.1, 87.5), (117.1, 87.5),
             (115.75, 86.15), (114.15, 86.15), (91.6, 63.6), (79.0, 63.6), (67.95, 52.55),
             (43.75, 52.55), (42.7, 51.5), (41.7, 51.5), (40.8, 50.6)]),
    ], [(221.2, 84.85)]),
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
