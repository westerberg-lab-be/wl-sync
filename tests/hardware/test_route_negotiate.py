"""hardware/gen/route, negotiated congestion (tasks N1 and N2, 2026-12-01).

N1, soft copper in `Grid`: copper added under a negotiation group. `masks(..., soft=group)`
leaves the group's other-net copper out of the walls; `occupancy(..., soft=group)` counts it
instead, per cell, as the number of distinct other group nets that would block there, by
the same thresholds.

N2, per-cell costs in the search: `route_connection(..., congestion=Congestion(...))` walls
only hard copper and prices each step by the history and occupancy of the cell it enters.
`congestion=None` is today's search exactly (RF-3); the coarse pass pools each block's
minimum multiplier, so it stays optimistic (RF-4).

The fixtures are test_route_engine.py's (the obstacle schema of stage.py).
"""
from __future__ import annotations

import math

import pytest

np = pytest.importorskip("numpy")

from hardware.gen.route import Grid, Rules, RouteResult, ViaSite, route_connection  # noqa: E402
from hardware.gen.route import search  # noqa: E402
from hardware.gen.route.grid import LI  # noqa: E402
from hardware.gen.route.search import Congestion  # noqa: E402
from hardware.gen.route.stage import pads_of  # noqa: E402

from tests.hardware.test_route_engine import (BREAKOUT, grid_for, obstacles, pad,  # noqa: E402
                                              rect)

ALL = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
# Cells x 10..30 mm, y 5..15 mm: well inside the 40 x 20 mm board, so neither the board
# edge nor the window's frame reaches the copper placed below.
BOX = (200, 100, 600, 300)


@pytest.fixture(scope="module")
def rules():
    return Rules.load(BREAKOUT)


def track(net, rules, pts, layer="F.Cu"):
    return {"net": net, "layer": layer, "width": rules.width(net),
            "pts": [list(p) for p in pts]}


def via(net, rules, at):
    size, drill = rules.via
    return {"net": net, "at": list(at), "size": size, "drill": drill}


def result(tracks=(), vias=()):
    return RouteResult(tracks=list(tracks), vias=list(vias))


def blank(rules):
    return grid_for(obstacles(), rules)


def q(g, net, rules, soft=None, layers=ALL, via=True):
    """masks() over BOX for `net` at its own width, with a via, all four layers."""
    v = rules.via if via else None
    return g.masks(net, rules.width(net), BOX, layers, v, soft=soft)


def occ(g, net, rules, soft="g", layers=ALL, via=True):
    v = rules.via if via else None
    return g.occupancy(net, rules.width(net), BOX, layers, v, soft)


# ---- the brief's tests --------------------------------------------------------------------
def test_soft_copper_is_not_a_wall(rules):
    g = blank(rules)
    g.add_copper(result([track("SIG_A", rules, [(15.0, 10.0), (25.0, 10.0)])]), group="g",
                 key="a1")
    blk, vblk = q(g, "SIG_B", rules)
    sblk, svblk = q(g, "SIG_B", rules, soft="g")
    cell = (g.iy(10.0) - BOX[1], g.ix(20.0) - BOX[0])
    assert blk[LI["F.Cu"]][cell] and vblk[cell]
    assert not sblk[LI["F.Cu"]][cell] and not svblk[cell]
    # with nothing else on the board, soft="g" is the empty board
    eblk, evblk = q(blank(rules), "SIG_B", rules)
    for L in eblk:
        assert np.array_equal(sblk[L], eblk[L])
    assert np.array_equal(svblk, evblk)
    # a group of another name is still a wall
    oblk, _ = q(g, "SIG_B", rules, soft="other")
    assert np.array_equal(oblk[LI["F.Cu"]], blk[LI["F.Cu"]])


def _assert_occupancy_is_the_difference(g, net, rules):
    blk, vblk = q(g, net, rules)
    sblk, svblk = q(g, net, rules, soft="g")
    o, ov = occ(g, net, rules)
    assert set(o) == set(blk)
    for L in blk:
        assert o[L].dtype == np.uint8 and o[L].shape == blk[L].shape
        assert np.array_equal(o[L] > 0, blk[L] & ~sblk[L]), L
    assert ov.dtype == np.uint8
    assert np.array_equal(ov > 0, vblk & ~svblk)
    return o, ov


def test_occupancy_matches_masks_thresholds(rules):
    g = blank(rules)
    g.add_copper(result([track("SIG_A", rules, [(15.0, 10.0), (25.0, 10.0)])]), group="g",
                 key="a1")
    o, ov = _assert_occupancy_is_the_difference(g, "SIG_B", rules)
    assert o[LI["F.Cu"]].any() and ov.any()
    assert not o[LI["B.Cu"]].any()                     # an F.Cu track blocks no B.Cu cell
    # a panel net sees the same track at N-13's 0.6 mm: the field of the same object,
    # thresholded wider
    panel = sorted(rules.panel_nets)[0]
    op, _ = _assert_occupancy_is_the_difference(g, panel, rules)
    assert op[LI["F.Cu"]].sum() > o[LI["F.Cu"]].sum()


def test_own_net_soft_copper_is_free(rules):
    """RF-1: a net with several connections never contests its own copper."""
    g = blank(rules)
    g.add_copper(result([track("SIG_A", rules, [(15.0, 10.0), (25.0, 10.0)])],
                        [via("SIG_A", rules, (25.0, 10.0))]), group="g", key="a1")
    o, ov = occ(g, "SIG_A", rules)
    assert all(not a.any() for a in o.values())
    assert not ov.any()


def test_remove_soft_removes_only_that_key(rules):
    """RF-2: rip-up removes exactly the ripped connection's soft copper."""
    a1 = result([track("SIG_A", rules, [(15.0, 8.0), (25.0, 8.0)])])
    a2 = result([track("SIG_A", rules, [(15.0, 12.0), (25.0, 12.0)])],
                [via("SIG_A", rules, (25.0, 12.0))])
    g = blank(rules)
    g.add_copper(a1, group="g", key="a1")
    g.add_copper(a2, group="g", key="a2")
    n = len(g.objs)
    g.remove_soft("g", "SIG_A", "a1")
    assert len(g.objs) == n                            # tombstoned: indices stay put
    only = blank(rules)
    only.add_copper(a2, group="g", key="a2")
    o, ov = occ(g, "SIG_B", rules)
    want, wantv = occ(only, "SIG_B", rules)
    for L in want:
        assert np.array_equal(o[L], want[L]), L
    assert np.array_equal(ov, wantv)
    # and the hard masks no longer see it either
    blk, vblk = q(g, "SIG_B", rules)
    wblk, wvblk = q(only, "SIG_B", rules)
    for L in wblk:
        assert np.array_equal(blk[L], wblk[L]), L
    assert np.array_equal(vblk, wvblk)


def test_blockers_name_hard_copper(rules):
    g = blank(rules)
    g.add_copper(result([track("SIG_A", rules, [(15.0, 10.0), (25.0, 10.0)])]),
                 origin="stage-07")
    g.add_copper(result([track("SIG_C", rules, [(15.0, 10.3), (25.0, 10.3)])]), group="g",
                 key="c1", origin="stage-11")
    assert g.blockers([("F.Cu", 20.0, 10.0)], "SIG_B", rules.width("SIG_B")) == \
        [("SIG_A", "stage-07")]
    assert g.blockers([("B.Cu", 20.0, 10.0)], "SIG_B", rules.width("SIG_B")) == []
    assert g.blockers([("F.Cu", 20.0, 10.0)], "SIG_A", rules.width("SIG_A")) == []


# ---- around them --------------------------------------------------------------------------
def test_occupancy_counts_distinct_nets(rules):
    """Two objects of one net count once; a second net counts again. A via's copper and its
    drill are one net."""
    g = blank(rules)
    g.add_copper(result([track("SIG_A", rules, [(15.0, 10.0), (20.0, 10.0)]),
                         track("SIG_A", rules, [(20.0, 10.0), (25.0, 10.0)])],
                        [via("SIG_A", rules, (20.0, 10.0))]), group="g", key="a1")
    cell = (g.iy(10.2) - BOX[1], g.ix(20.0) - BOX[0])
    o, ov = _assert_occupancy_is_the_difference(g, "SIG_B", rules)
    assert o[LI["F.Cu"]][cell] == 1 and ov[cell] == 1
    g.add_copper(result([track("SIG_C", rules, [(15.0, 10.4), (25.0, 10.4)])]), group="g",
                 key="c1")
    o, ov = _assert_occupancy_is_the_difference(g, "SIG_B", rules)
    assert o[LI["F.Cu"]][cell] == 2 and ov[cell] == 2


def test_soft_via_and_drill_match_masks(rules):
    """A soft via: its copper on every layer, and its drill (hole_clearance for a foreign
    track, hole_to_hole and hole_clearance for a foreign via), by the masks' thresholds."""
    g = blank(rules)
    g.add_copper(result(vias=[via("SIG_A", rules, (20.0, 10.0))]), group="g", key="a1")
    o, ov = _assert_occupancy_is_the_difference(g, "SIG_B", rules)
    assert all(o[L].any() for L in o) and ov.any()


def test_own_net_soft_drill_keeps_hole_to_hole(rules):
    """A drill is not a net (wl-shook's lessons §8): a soft via of a net's other connection
    still holds that net's next via hole_to_hole away, as a hard one does. It is a wall, not
    a cost, since a net never contests its own copper."""
    g = blank(rules)
    g.add_copper(result(vias=[via("SIG_A", rules, (20.0, 10.0))]), group="g", key="a1")
    hard = blank(rules)
    hard.add_copper(result(vias=[via("SIG_A", rules, (20.0, 10.0))]))
    _, svblk = q(g, "SIG_A", rules, soft="g")
    _, hvblk = q(hard, "SIG_A", rules)
    _, evblk = q(blank(rules), "SIG_A", rules)
    assert np.array_equal(svblk, hvblk)
    assert (svblk & ~evblk).any()


def test_removed_soft_copper_can_be_added_again(rules):
    g = blank(rules)
    a1 = result([track("SIG_A", rules, [(15.0, 10.0), (25.0, 10.0)])])
    g.add_copper(a1, group="g", key="a1")
    before = occ(g, "SIG_B", rules)
    g.add_copper(a1, group="g", key="a1")              # deduped, as today
    assert np.array_equal(occ(g, "SIG_B", rules)[0][LI["F.Cu"]], before[0][LI["F.Cu"]])
    g.remove_soft("g", "SIG_A", "a1")
    assert not occ(g, "SIG_B", rules)[0][LI["F.Cu"]].any()
    assert all(g.objs[i].removed is False for i in g.objs_in(BOX))
    assert not g.copper_objs("SIG_A")
    g.add_copper(a1, group="g", key="a1")              # the key was forgotten
    after = occ(g, "SIG_B", rules)
    assert np.array_equal(after[0][LI["F.Cu"]], before[0][LI["F.Cu"]])
    assert np.array_equal(after[1], before[1])


def test_soft_and_hard_copies_are_separate(rules):
    """The same track added soft under two keys is two objects: removing one key leaves
    the other connection its copper (RF-2), and a hard copy is not removed at all."""
    g = blank(rules)
    t = result([track("SIG_A", rules, [(15.0, 10.0), (25.0, 10.0)])])
    g.add_copper(t, group="g", key="a1")
    g.add_copper(t, group="g", key="a2")
    g.remove_soft("g", "SIG_A", "a1")
    assert occ(g, "SIG_B", rules)[0][LI["F.Cu"]].any()
    h = blank(rules)
    h.add_copper(t)
    h.add_copper(t, group="g", key="a1")
    h.remove_soft("g", "SIG_A", "a1")
    blk, _ = q(h, "SIG_B", rules, soft="g")
    assert blk[LI["F.Cu"]][h.iy(10.0) - BOX[1], h.ix(20.0) - BOX[0]]


def test_blockers_report_edges_keepouts_and_vias(rules):
    ko = {"name": "fence", "layers": ["F.Cu"], "forbids": ["tracks", "vias", "pours"],
          "polygon": [[9.0, 9.0], [11.0, 9.0], [11.0, 11.0], [9.0, 11.0]]}
    g = grid_for(obstacles(keepouts=[ko]), rules)
    g.add_copper(result(vias=[via("SIG_A", rules, (30.0, 10.0))]), origin="stage-05")
    w = rules.width("SIG_B")
    assert g.blockers([("F.Cu", 10.0, 10.0)], "SIG_B", w) == [("", "keepout:fence")]
    assert g.blockers([("F.Cu", 0.05, 10.0)], "SIG_B", w) == [("", "edge:outer")]
    assert g.blockers([("B.Cu", 30.0, 10.0)], "SIG_B", w) == \
        [("SIG_A", "hole:stage-05"), ("SIG_A", "stage-05")]
    assert g.blockers([("via", 30.0, 10.0)], "SIG_A", w) == [("SIG_A", "hole:stage-05")]
    assert g.blockers([("F.Cu", 10.0, 10.0), ("F.Cu", 0.05, 10.0)], "SIG_B", w) == \
        [("", "edge:outer"), ("", "keepout:fence")]


# ---- task N2: per-cell costs in the search ------------------------------------------------
def zero_congestion(g, group="g", p_fac=1.0):
    """A Congestion with no history: every multiplier is 1 where the group has no copper."""
    return Congestion(group=group,
                      history={L: np.zeros((g.ny, g.nx), dtype=np.float32) for L in range(4)},
                      via_history=np.zeros((g.ny, g.nx), dtype=np.float32), p_fac=p_fac)


def engine_fixtures(rules):
    """test_route_engine.py's straight, clearance and via-when-blocked fixtures, as
    (grid, net, sources, goals, layers)."""
    out = []
    a = pad("R1", "1", "SIG_A", 10.0, 10.0)
    b = pad("R2", "1", "SIG_A", 20.0, 10.0)
    g = grid_for(obstacles([a, b]), rules)
    out.append((g, "SIG_A", pads_of(g, "R1"), pads_of(g, "R2"), ("F.Cu",)))
    net = sorted(rules.panel_nets)[0]
    a = pad("R1", "1", net, 10.0, 10.0)
    b = pad("R2", "1", net, 30.0, 10.0)
    wall = pad("R3", "1", "OTHER", 20.0, 10.0, w=1.0, h=6.0)
    g = grid_for(obstacles([a, b, wall]), rules)
    out.append((g, net, pads_of(g, "R1"), pads_of(g, "R2"), ("F.Cu",)))
    a = pad("R1", "1", "SIG_A", 10.0, 10.0)
    b = pad("J1", "1", "SIG_A", 30.0, 10.0, w=1.7, h=1.7,
            layers=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"), smd=False)
    hole = {"at": [30.0, 10.0], "diameter": 1.0, "plated": True, "net": "SIG_A"}
    wall = {"name": "wall", "layers": ["F.Cu"], "forbids": ["tracks", "vias", "pours"],
            "polygon": rect(20.0, 10.0, 1.0, 20.0)}
    g = grid_for(obstacles([a, b], keepouts=[wall], holes=[hole]), rules)
    out.append((g, "SIG_A", pads_of(g, "R1"), pads_of(g, "J1"), ("F.Cu", "B.Cu")))
    return out


def test_congestion_none_is_identical(rules):
    """RF-3: congestion=None is the search with no keyword: equal cells and cost. And a
    Congestion whose group holds no copper and whose history is zero multiplies every step
    by exactly 1.0, so it too gives the same cells and the same float cost."""
    for g, net, src, dst, layers in engine_fixtures(rules):
        plain = route_connection(g, net, src, dst, layers)
        none = route_connection(g, net, src, dst, layers, congestion=None)
        assert plain is not None and none is not None
        assert none.cells == plain.cells and none.cost == plain.cost
        zero = route_connection(g, net, src, dst, layers, congestion=zero_congestion(g))
        assert zero.cells == plain.cells and zero.cost == plain.cost


def _soft_wall(rules):
    """SIG_A from (10, 10) to (30, 10) on F.Cu; a soft SIG_B track crosses the straight way
    at x = 20, from y = 6 to 14, and the way round its ends is open."""
    a = pad("R1", "1", "SIG_A", 10.0, 10.0)
    b = pad("R2", "1", "SIG_A", 30.0, 10.0)
    g = grid_for(obstacles([a, b]), rules)
    g.add_copper(result([track("SIG_B", rules, [(20.0, 6.0), (20.0, 14.0)])]), group="g",
                 key="b1")
    return g, pads_of(g, "R1"), pads_of(g, "R2")


def _occupied(g, path, rules):
    """The path's cells that sit where the group's other-net copper would block SIG_A."""
    full = (0, 0, g.nx - 1, g.ny - 1)
    o, _ = g.occupancy(path.net, path.width, full, ["F.Cu"], None, "g")
    return [c for c in path.cells if o[LI[c[0]]][g.iy(c[2]), g.ix(c[1])]]


def test_soft_track_is_crossed_at_a_price(rules):
    g, src, dst = _soft_wall(rules)
    hard = route_connection(g, "SIG_A", src, dst, ("F.Cu",))
    assert hard is not None and not _occupied(g, hard, rules)    # without: a wall, detoured
    free = route_connection(g, "SIG_A", src, dst, ("F.Cu",),
                            congestion=zero_congestion(g, p_fac=0.0))
    assert free is not None and _occupied(g, free, rules)        # p_fac 0: straight across
    assert all(9.5 <= y <= 10.5 for _, _, y in free.cells)      # within the pads' rows
    assert free.cost < hard.cost
    # at p_fac 0 the soft copper is not there at all: the cost is the empty board's
    empty = grid_for(obstacles([pad("R1", "1", "SIG_A", 10.0, 10.0),
                                pad("R2", "1", "SIG_A", 30.0, 10.0)]), rules)
    bare = route_connection(empty, "SIG_A", pads_of(empty, "R1"), pads_of(empty, "R2"),
                            ("F.Cu",))
    assert free.cells == bare.cells and free.cost == bare.cost
    dear = route_connection(g, "SIG_A", src, dst, ("F.Cu",),
                            congestion=zero_congestion(g, p_fac=100.0))
    assert dear is not None and not _occupied(g, dear, rules)    # p_fac 100: round the end
    assert dear.cells == hard.cells and dear.cost == hard.cost   # no occupied cell, all 1.0
    # in between, the crossing is taken and Path.cost is the multiplied total: dearer than
    # its length, by the occupied cells it enters
    mid = route_connection(g, "SIG_A", src, dst, ("F.Cu",),
                           congestion=zero_congestion(g, p_fac=0.5))
    n = len(_occupied(g, mid, rules))
    assert n > 0 and mid.cells == free.cells
    assert mid.cost == pytest.approx(free.cost + n * g.pitch * 0.5)


def test_history_steers(rules):
    a = pad("R1", "1", "SIG_A", 10.0, 10.0)
    b = pad("R2", "1", "SIG_A", 30.0, 10.0)
    g = grid_for(obstacles([a, b]), rules)
    src, dst = pads_of(g, "R1"), pads_of(g, "R2")
    straight = route_connection(g, "SIG_A", src, dst, ("F.Cu",))
    band = lambda x, y: 12.0 <= x <= 28.0 and abs(y - 10.0) <= 1.0  # noqa: E731
    assert any(band(x, y) for _, x, y in straight.cells)
    cg = zero_congestion(g)
    cg.history[LI["F.Cu"]][g.iy(9.0):g.iy(11.0) + 1, g.ix(12.0):g.ix(28.0) + 1] = 10.0
    path = route_connection(g, "SIG_A", src, dst, ("F.Cu",), congestion=cg)
    assert path is not None
    assert not any(band(x, y) for _, x, y in path.cells)
    # the via history is priced the same way: a high one where the via would go moves it
    # (the via-when-blocked fixture, whose via sits against the wall's west side)
    g, net, src, dst, layers = engine_fixtures(rules)[2]
    plain = route_connection(g, net, src, dst, layers)
    (v,) = plain.vias()
    cg = zero_congestion(g)
    vx = g.ix(v["at"][0])
    cg.via_history[:, vx - 40:vx + 41] = 100.0          # 2 mm either side of it
    moved = route_connection(g, net, src, dst, layers, congestion=cg)
    (v2,) = moved.vias()
    assert abs(v2["at"][0] - v["at"][0]) > 2.0


def test_coarse_with_costs_never_loses_a_path(rules, monkeypatch):
    """RF-4: a 1 mm gap in an F.Cu wall across the board is the only way, and its history is
    high. The window is large enough for the coarse pass; it must find a block path, and the
    fine search the path through the gap, at the gap's price."""
    a = pad("R1", "1", "SIG_A", 10.0, 5.0)
    b = pad("R2", "1", "SIG_A", 30.0, 15.0)
    walls = [{"name": "north", "layers": ["F.Cu"], "forbids": ["tracks", "vias", "pours"],
              "polygon": [[19.5, -1.0], [20.5, -1.0], [20.5, 9.5], [19.5, 9.5]]},
             {"name": "south", "layers": ["F.Cu"], "forbids": ["tracks", "vias", "pours"],
              "polygon": [[19.5, 10.5], [20.5, 10.5], [20.5, 21.0], [19.5, 21.0]]}]
    g = grid_for(obstacles([a, b], keepouts=walls), rules)
    src, dst = pads_of(g, "R1"), pads_of(g, "R2")
    seen = []
    real = search._coarse

    def spy(*args, **kw):
        got = real(*args, **kw)
        seen.append(got)
        return got
    monkeypatch.setattr(search, "_coarse", spy)
    plain = route_connection(g, "SIG_A", src, dst, ("F.Cu",))
    assert plain is not None and seen and not isinstance(seen[-1], search._Miss)
    cg = zero_congestion(g)
    gap = (slice(g.iy(9.0), g.iy(11.0) + 1), slice(g.ix(19.0), g.ix(21.0) + 1))
    cg.history[LI["F.Cu"]][gap] = 1000.0
    seen.clear()
    path = route_connection(g, "SIG_A", src, dst, ("F.Cu",), congestion=cg)
    assert seen and all(not isinstance(c, search._Miss) for c in seen)
    assert path is not None
    assert any(abs(x - 20.0) < 1e-9 and 9.5 < y < 10.5 for _, x, y in path.cells)
    assert path.cost > plain.cost + 1000.0 * 1.0 * g.pitch * 20   # it paid for the gap


def test_coarse_pools_the_minimum_multiplier():
    """RF-4, at the pooling itself: a block costs its cheapest free cell, never more, so a
    block path is never priced above a fine path through the same blocks' cheapest cells."""
    F = search.COARSE
    m = np.full((2 * F, 2 * F + 1), 50.0, dtype=np.float32)
    free = np.ones(m.shape, dtype=bool)
    m[1, 2] = 1.5                                       # block (0, 0): one cheap cell
    m[F + 1, F + 1] = 1.0                               # block (1, 1): a cheaper one, blocked
    free[F + 1, F + 1] = False
    p = search._pool_min(m, free)
    assert p.shape == (2, 3)
    assert p[0, 0] == np.float32(1.5)
    assert p[1, 1] == np.float32(50.0)                  # the blocked cell does not count
    assert p[0, 1] == p[1, 0] == np.float32(50.0)
    assert p[0, 2] == np.float32(50.0)                  # the ragged last column
    assert (p >= 1.0).all()
    none = np.zeros(m.shape, dtype=bool)
    assert (search._pool_min(m, none) == 1.0).all()     # an all-blocked block: unpriced


def test_congestion_refuses_a_multiplier_below_one(rules):
    """A multiplier under 1 would make the plain-distance heuristic overestimate."""
    g, net, src, dst, layers = engine_fixtures(rules)[0]
    cg = zero_congestion(g, p_fac=-0.5)
    with pytest.raises(ValueError, match="p_fac"):
        route_connection(g, net, src, dst, layers, congestion=cg)
    cg = zero_congestion(g)
    cg.history[LI["F.Cu"]][g.iy(10.0), g.ix(15.0)] = -0.5
    with pytest.raises(ValueError, match="history"):
        route_connection(g, net, src, dst, layers, congestion=cg)
    # fix round 1: inf x 0 is NaN, a silent wall; and the arrays must be the whole grid's
    with pytest.raises(ValueError, match="finite"):
        route_connection(g, net, src, dst, layers, congestion=zero_congestion(g, p_fac=math.inf))
    cg = zero_congestion(g)
    cg.history[LI["F.Cu"]][g.iy(10.0), g.ix(15.0)] = math.inf
    with pytest.raises(ValueError, match="history"):
        route_connection(g, net, src, dst, layers, congestion=cg)
    cg = zero_congestion(g)
    cg.history[LI["F.Cu"]] = cg.history[LI["F.Cu"]][:-1]
    with pytest.raises(ValueError, match="shape"):
        route_connection(g, net, src, dst, layers, congestion=cg)
    cg = zero_congestion(g)
    cg.via_history = cg.via_history[:, :-1]
    with pytest.raises(ValueError, match="via_history has shape"):
        route_connection(g, net, src, dst, ("F.Cu", "B.Cu"), congestion=cg)


def test_via_history_moves_viasite_end_via(rules):
    """Fix round 1 (review, Important 1): a ViaSite goal's end via pays its via multiplier's
    excess, so via history at the nearest via sites moves it. With no history it is the
    plain search's end via, at the plain cost (the excess is 0.0)."""
    g = grid_for(obstacles([pad("R1", "1", "SIG_A", 10.0, 10.0)]), rules)
    src = pads_of(g, "R1")
    plain = route_connection(g, "SIG_A", src, [ViaSite()], ("F.Cu",))
    assert plain is not None and plain.end_via and plain.cells[-1][1] < 11.0
    zero = route_connection(g, "SIG_A", src, [ViaSite()], ("F.Cu",),
                            congestion=zero_congestion(g))
    assert zero.cells == plain.cells and zero.cost == plain.cost and zero.end_via
    cg = zero_congestion(g)
    cg.via_history[:] = 1000.0
    cg.via_history[:, g.ix(14.0):] = 0.0               # vias cheap only from x = 14 east
    hot = route_connection(g, "SIG_A", src, [ViaSite()], ("F.Cu",), congestion=cg)
    assert hot is not None and hot.end_via
    (v,) = hot.vias()
    assert v["at"][0] >= 14.0 - 1e-9
    assert hot.cost < 1000.0                            # it went east, not paid the history
    assert hot.cost > plain.cost
    # a middling price: the end via pays exactly its excess, via_cost x (multiplier - 1)
    cg = zero_congestion(g)
    cg.via_history[:] = 0.5
    mid = route_connection(g, "SIG_A", src, [ViaSite()], ("F.Cu",), congestion=cg)
    assert mid.cells == plain.cells
    assert mid.cost == pytest.approx(plain.cost + 3.0 * 0.5)
    # max_cost bounds the multiplied total, the end via's excess included: every via site
    # costs 1.5 over its track, so a bound 1.0 over the plain cost admits none, and 2.0 does
    assert route_connection(g, "SIG_A", src, [ViaSite()], ("F.Cu",), congestion=cg,
                            max_cost=plain.cost + 1.0) is None
    ok = route_connection(g, "SIG_A", src, [ViaSite()], ("F.Cu",), congestion=cg,
                          max_cost=plain.cost + 2.0)
    assert ok is not None and ok.cells == mid.cells
