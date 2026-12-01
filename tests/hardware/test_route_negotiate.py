"""hardware/gen/route, negotiated congestion (task N1, 2026-12-01): soft copper in `Grid`.

Soft copper is copper added under a negotiation group. `masks(..., soft=group)` leaves the
group's other-net copper out of the walls; `occupancy(..., soft=group)` counts it instead,
per cell, as the number of distinct other group nets that would block there, by the same
thresholds. The fixtures are test_route_engine.py's (the obstacle schema of stage.py).
"""
from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from hardware.gen.route import Grid, Rules, RouteResult  # noqa: E402
from hardware.gen.route.grid import LI  # noqa: E402

from tests.hardware.test_route_engine import BREAKOUT, grid_for, obstacles, pad  # noqa: E402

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
    assert not [i for i in g.copper_objs("SIG_A")]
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
    assert blk[LI["F.Cu"]][g.iy(10.0) - BOX[1], g.ix(20.0) - BOX[0]]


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
