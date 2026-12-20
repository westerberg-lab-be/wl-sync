"""hardware/gen/route, the routing engine (task R1a, 2026-11-24).

numpy only: no KiCad. These run in CI (.github/workflows/ci.yml installs `.[dev,hw]`).

The obstacle fixtures are hand-built in the schema `hardware/gen/route/stage.py` defines
(OBSTACLES_SCHEMA), which `board_io.extract()` writes from a real board (task R1b). The
clearances and widths every assertion compares against are read from `Rules`, which reads
`hardware/breakout/breakout.kicad_dru` and `breakout.kicad_pro`; none is written here,
except in `test_rules_match_dru`, whose job is to pin them to the files.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from hardware.gen.route import Grid, Rules, RouteResult, route_connection  # noqa: E402
from hardware.gen.route.rules import RulesError, parse_dru  # noqa: E402
from hardware.gen.route.stage import (DESIGN_KEYS, Pad, SchemaError,  # noqa: E402
                                      assert_stayed_local, net_order, pads_of, prune_dangling)

REPO = Path(__file__).parents[2]
BREAKOUT = REPO / "hardware" / "breakout"


@pytest.fixture(scope="module")
def rules():
    return Rules.load(BREAKOUT)


# ---- fixtures in the obstacle schema ------------------------------------------------------
def rect(cx, cy, w, h):
    return [[cx - w / 2, cy - h / 2], [cx + w / 2, cy - h / 2],
            [cx + w / 2, cy + h / 2], [cx - w / 2, cy + h / 2]]


def pad(ref, num, net, cx, cy, w=1.0, h=1.0, layers=("F.Cu",), smd=True):
    return {"ref": ref, "num": num, "net": net, "layers": list(layers), "smd": smd,
            "at": [cx, cy], "polygon": rect(cx, cy, w, h)}


def obstacles(pads=(), keepouts=(), holes=(), tracks=(), vias=()):
    """A 40 x 20 mm board, origin at its corner, with the given items. Its design block is
    the rule files' own board-level values, as extract() would read them from pcbnew."""
    board = Rules.load(BREAKOUT).board
    return {"schema": "wl-sync-route-obstacles", "version": 1, "units": "mm",
            "board": "fixture", "placement_sha256": "0" * 64,
            "design": {k: board[k] for k in DESIGN_KEYS},
            "layers": ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"],
            "outline": {"outer": rect(20, 10, 40, 20), "holes": []},
            "pads": list(pads), "holes": list(holes), "keepouts": list(keepouts),
            "tracks": list(tracks), "vias": list(vias)}


def grid_for(obs, rules):
    g = Grid((0.0, 0.0, 40.0, 20.0), rules=rules)
    g.add_obstacles(obs)
    return g


def path_length(path):
    total = 0.0
    for t in path.tracks():
        for (ax, ay), (bx, by) in zip(t["pts"], t["pts"][1:]):
            total += math.hypot(bx - ax, by - ay)
    return total


def seg_poly_distance(p, q, poly):
    """Least distance from segment p-q to a convex polygon's boundary or inside (0)."""
    def pt_seg(px, py, ax, ay, bx, by):
        vx, vy = bx - ax, by - ay
        ll = vx * vx + vy * vy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / ll))
        return math.hypot(px - ax - t * vx, py - ay - t * vy)
    best = math.inf
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        best = min(best, pt_seg(*p, *a, *b), pt_seg(*q, *a, *b),
                   pt_seg(*a, *p, *q), pt_seg(*b, *p, *q))
    return best


# ---- the tests ----------------------------------------------------------------------------
def test_rules_match_dru(rules):
    """Review focus 2: the engine's clearances are the rule files', read at run time."""
    text = (BREAKOUT / "breakout.kicad_dru").read_text()
    block = re.search(r'\(rule "N-13 panel-side nets, outer layers"(.*?)\(constraint',
                      text, re.S).group(1)
    in_file = re.findall(r"A\.NetName == '([^']+)'", block)
    # the list is the generator's for today's contract (rev B: 121 nets; rev A's was 129),
    # so the committed rule file is the one the sources give
    import json
    from hardware.gen import gen_breakout_pcb as gen
    want = gen.rules_for(json.loads(gen.CONTRACT_PATH.read_text()))[1]
    assert text == want
    assert len(set(in_file)) == 121
    assert rules.panel_nets == frozenset(in_file)
    first = in_file[0]
    assert rules.clearance(first, "DGND", "F.Cu") == 0.6
    assert rules.clearance(first, "DGND", "B.Cu") == 0.6
    assert rules.clearance(first, "DGND", "In1.Cu") == 0.2
    assert rules.clearance("DGND", first, "F.Cu") == 0.6          # either way round
    assert rules.clearance("DGND", "+3V3", "F.Cu") == 0.2
    # N-12, outer layers only
    assert rules.clearance("ISO_P15_RAW", "ISO_N15_FILT", "F.Cu") == 0.6
    assert rules.clearance("ISO_N15_RAW", "ISO_P15_FILT", "B.Cu") == 0.6
    assert rules.clearance("ISO_P15_RAW", "ISO_N15_RAW", "In2.Cu") == 0.2
    assert rules.width("P12_RAW") == 1.0
    assert rules.width("NI_5V") == 0.6
    assert rules.width("DGND") == 0.2
    assert rules.via == (0.6, 0.3)
    assert len(rules.sha256) == 64


def test_route_two_pads_straight(rules):
    a = pad("R1", "1", "SIG_A", 10.0, 10.0)
    b = pad("R2", "1", "SIG_A", 20.0, 10.0)
    g = grid_for(obstacles([a, b]), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "R2")
    path = route_connection(g, "SIG_A", [pa], [pb], ("F.Cu",))
    assert path is not None
    assert path.vias() == []
    assert path_length(path) <= 1.05 * 10.0
    assert {t["layer"] for t in path.tracks()} == {"F.Cu"}
    assert all(t["width"] == rules.width("SIG_A") for t in path.tracks())


def test_route_respects_clearance(rules):
    net = sorted(rules.panel_nets)[0]               # 0.6 mm on F.Cu (N-13)
    a = pad("R1", "1", net, 10.0, 10.0)
    b = pad("R2", "1", net, 30.0, 10.0)
    wall = pad("R3", "1", "OTHER", 20.0, 10.0, w=1.0, h=6.0)
    g = grid_for(obstacles([a, b, wall]), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "R2")
    path = route_connection(g, net, [pa], [pb], ("F.Cu",))
    assert path is not None
    need = rules.clearance(net, "OTHER", "F.Cu") + rules.width(net) / 2
    assert need == pytest.approx(0.7)
    poly = wall["polygon"]
    ys = [y for _, x, y in path.cells]
    assert max(ys) > 13.0 or min(ys) < 7.0, "the path did not detour round the pad"
    for _, x, y in path.cells:
        assert seg_poly_distance((x, y), (x, y), poly) >= need - 1e-9
    for t in path.tracks():
        for p, q in zip(t["pts"], t["pts"][1:]):
            assert seg_poly_distance(p, q, poly) >= need - 1e-9


def test_route_takes_via_when_blocked(rules):
    a = pad("R1", "1", "SIG_A", 10.0, 10.0)
    b = pad("J1", "1", "SIG_A", 30.0, 10.0, w=1.7, h=1.7,
            layers=("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"), smd=False)
    hole = {"at": [30.0, 10.0], "diameter": 1.0, "plated": True, "net": "SIG_A"}
    wall = {"name": "wall", "layers": ["F.Cu"], "forbids": ["tracks", "vias", "pours"],
            "polygon": rect(20.0, 10.0, 1.0, 20.0)}
    g = grid_for(obstacles([a, b], keepouts=[wall], holes=[hole]), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "J1")
    path = route_connection(g, "SIG_A", [pa], [pb], ("F.Cu", "B.Cu"))
    assert path is not None
    vias = path.vias()
    assert len(vias) == 1
    assert (vias[0]["size"], vias[0]["drill"]) == rules.via == (0.6, 0.3)
    assert vias[0]["at"][0] < 19.5                    # on the source's side of the wall
    layers = [t["layer"] for t in path.tracks()]
    assert layers[0] == "F.Cu" and layers[-1] == "B.Cu"
    # and with no wall, no via
    g2 = grid_for(obstacles([a, b], holes=[hole]), rules)
    (pa,), (pb,) = pads_of(g2, "R1"), pads_of(g2, "J1")
    assert route_connection(g2, "SIG_A", [pa], [pb], ("F.Cu", "B.Cu")).vias() == []


def test_n16_via_web(rules):
    """N-16: a via's copper at least 0.2 mm from any SMD pad's copper, its own net's too.
    The source is an SMD pad on F.Cu and the goal one on B.Cu, so a via is unavoidable; the
    shortest way puts it in, or against, a pad, and an own-net pad sits beside each."""
    pads = [pad("R1", "1", "SIG_A", 10.0, 10.0, w=1.2, h=1.2),
            pad("R2", "1", "SIG_A", 30.0, 10.0, w=1.2, h=1.2, layers=("B.Cu",)),
            pad("R3", "1", "SIG_A", 11.5, 10.0, w=0.8, h=3.0),          # own net, F.Cu
            pad("R4", "1", "SIG_A", 28.5, 10.0, w=0.8, h=3.0, layers=("B.Cu",))]
    g = grid_for(obstacles(pads), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "R2")
    path = route_connection(g, "SIG_A", [pa], [pb], ("F.Cu", "B.Cu"))
    assert path is not None
    vias = path.vias()
    assert len(vias) >= 1
    web = rules.via_pad_web(smd=True, ref="R1", num="1")
    assert web == 0.2
    for v in vias:
        r = v["size"] / 2
        for p in pads:
            d = seg_poly_distance(tuple(v["at"]), tuple(v["at"]), p["polygon"])
            inside = (min(q[0] for q in p["polygon"]) <= v["at"][0] <= max(q[0] for q in p["polygon"])
                      and min(q[1] for q in p["polygon"]) <= v["at"][1] <= max(q[1] for q in p["polygon"]))
            assert not inside, f"via {v['at']} in pad {p['ref']}"
            assert d - r >= web - 1e-9, f"via {v['at']} {d - r:.3f} mm from {p['ref']}"


def test_deterministic(rules):
    def run():
        pads = [pad("R1", "1", "SIG_A", 5.0, 5.0), pad("R2", "1", "SIG_A", 35.0, 15.0),
                pad("R3", "1", "SIG_B", 5.0, 15.0), pad("R4", "1", "SIG_B", 35.0, 5.0),
                pad("R5", "1", "OTHER", 20.0, 10.0, w=4.0, h=4.0)]
        g = grid_for(obstacles(pads), rules)
        res = RouteResult(stage=0, name="fixture", placement_sha256="0" * 64,
                          rules_sha256=rules.sha256)
        for net, (s, t) in (("SIG_A", ("R1", "R2")), ("SIG_B", ("R3", "R4"))):
            (ps,), (pt,) = pads_of(g, s), pads_of(g, t)
            p = route_connection(g, net, [ps], [pt], ("F.Cu", "B.Cu"))
            assert p is not None
            res.add_path(p)
            g.add_copper(res)
        return res.to_json()
    a, b = run(), run()
    assert a == b
    assert RouteResult.from_json(a).to_json() == a


def test_prune_dangling(rules):
    """A stub to a via whose other side was never used, joined from its middle: the via
    goes and the stub is cut back to the join; a plane net's via stays (it has its pour).
    A second net's stub ends in its via, and its join starts inside the via's copper, off
    the centre: the via goes, and a bridge keeps the two joined."""
    a = Pad.from_dict(pad("R1", "1", "SIG_A", 10.0, 10.0))
    b = Pad.from_dict(pad("R2", "1", "SIG_A", 11.0, 14.0))
    g = Pad.from_dict(pad("C1", "2", "GND_X", 20.0, 10.0))
    res = RouteResult(stage=0, name="prune", rules_sha256=rules.sha256)
    res.add_track("SIG_A", "F.Cu", 0.2, [[10.0, 10.0], [12.0, 10.0]])
    res.add_via("SIG_A", [12.0, 10.0], 0.6, 0.3)
    res.add_track("SIG_A", "F.Cu", 0.2, [[11.0, 10.0], [11.0, 14.0]])
    res.add_track("SIG_B", "F.Cu", 0.2, [[10.0, 20.0], [12.0, 20.0]])
    res.add_via("SIG_B", [12.0, 20.0], 0.6, 0.3)
    res.add_track("SIG_B", "F.Cu", 0.2, [[12.0, 20.2], [12.0, 24.0]])
    c = Pad.from_dict(pad("R3", "1", "SIG_B", 10.0, 20.0))
    d = Pad.from_dict(pad("R4", "1", "SIG_B", 12.0, 24.0))
    res.add_track("GND_X", "F.Cu", 0.6, [[20.0, 10.0], [21.0, 10.0]])
    res.add_via("GND_X", [21.0, 10.0], 0.6, 0.3)
    res.add_zone(net="GND_X", layer="In1.Cu", outline=rect(20, 10, 10, 10), name="gnd")
    out, gone = prune_dangling(res, [a, b, g, c, d])
    assert gone == {"vias": 2, "tracks": 0, "trimmed": 1, "bridged": 1}
    assert [v["net"] for v in out.vias] == ["GND_X"]
    assert {"net": "SIG_B", "layer": "F.Cu", "width": 0.2,
            "pts": [[12.0, 20.0], [12.0, 20.2]]} in out.tracks
    stub = [t for t in out.tracks if t["pts"][0][1] == t["pts"][1][1] == 10.0 and t["net"] == "SIG_A"]
    assert stub == [{"net": "SIG_A", "layer": "F.Cu", "width": 0.2,
                     "pts": [[10.0, 10.0], [11.0, 10.0]]}]
    again, gone2 = prune_dangling(out, [a, b, g, c, d])
    assert gone2 == {"vias": 0, "tracks": 0, "trimmed": 0, "bridged": 0}
    assert again.to_json() == out.to_json()


def test_order_and_measure(rules):
    """wl-shook's power-first, shortest-first order, and its route-then-measure check."""
    pads = [Pad.from_dict(pad("R1", "1", "SIG_A", 0.0, 0.0)), Pad.from_dict(pad("R2", "1", "SIG_A", 3.0, 0.0)),
            Pad.from_dict(pad("R3", "1", "SIG_B", 0.0, 5.0)), Pad.from_dict(pad("R4", "1", "SIG_B", 1.0, 5.0)),
            Pad.from_dict(pad("C1", "1", "PWR", 0.0, 9.0)), Pad.from_dict(pad("C2", "1", "PWR", 9.0, 9.0))]
    by = {}
    for p in pads:
        by.setdefault(p.net, []).append(p)
    assert net_order(by, power={"PWR"}) == ["PWR", "SIG_B", "SIG_A"]
    res = RouteResult()
    res.add_track("SIG_A", "F.Cu", 0.2, [[0.0, 0.0], [3.0, 0.0]])
    res.add_track("SIG_B", "F.Cu", 0.2, [[0.0, 5.0], [0.0, 15.0], [1.0, 15.0], [1.0, 5.0]])
    ext = assert_stayed_local(res, pads, ["SIG_A"], slack_mm=0.5)
    assert ext["SIG_A"] == (3.0, 3.0)
    with pytest.raises(AssertionError, match="SIG_B"):
        assert_stayed_local(res, pads, ["SIG_A", "SIG_B"], slack_mm=2.0)


def test_rules_refuse_what_the_engine_does_not_apply():
    """Fix round 1, I-1 (Review Focus 2): a constraint the router would not apply is refused,
    not parsed and ignored, so it cannot route against defaults."""
    cases = [
        ('(rule "a" (constraint edge_clearance (min 1mm)))', "not one the router applies"),
        ('(rule "b" (constraint hole_clearance (min 1mm)))', "not one the router applies"),
        ('(rule "c" (constraint clearance (min 0.3mm) (opt 0.4mm)))', "only (min ...)"),
        ('(rule "d" (condition "A.Type == \'Track\' && B.Type == \'Pad\'") '
         '(constraint physical_clearance (min 0.2mm)))', "only between a via and a pad"),
        ('(rule "e" (condition "A.Type == \'Via\' || B.Type == \'Pad\'") '
         '(constraint physical_clearance (min 0.2mm)))', "only between a via and a pad"),
    ]
    for text, msg in cases:
        with pytest.raises(RulesError, match=re.escape(msg)):
            parse_dru(text)
    ok = parse_dru('(rule "f" (condition "A.Type == \'Via\' && B.Type == \'Pad\'") '
                   '(constraint physical_clearance (min 0.2mm)))')
    assert ok[0].constraints == {"physical_clearance": 0.2}
    Rules.load(BREAKOUT)                       # the real rule file still loads


def test_prune_keeps_joins_to_existing_copper():
    """Fix round 1, I-2 (the reviewer's probe): a join that ends on an earlier stage's track,
    and a plane drop whose pour an earlier stage made, survive when that copper is passed as
    `existing`; neither earlier item is emitted."""
    def sq(ref, net, cx, cy):
        return Pad.from_dict(pad(ref, "1", net, cx, cy))
    pads = [sq("R1", "SIG", 10, 10), sq("C1", "GND", 10, 20)]
    res = RouteResult()
    res.add_track("SIG", "F.Cu", 0.2, [[10.0, 10.0], [20.0, 10.0]])
    res.add_track("GND", "F.Cu", 0.2, [[10.0, 20.0], [12.0, 20.0]])
    res.add_via("GND", [12.0, 20.0], 0.6, 0.3)
    earlier = RouteResult(stage=1)
    earlier.add_track("SIG", "F.Cu", 0.2, [[20.0, 10.0], [20.0, 2.0]])
    earlier.add_zone(net="GND", layer="In1.Cu", outline=rect(20, 10, 40, 20), name="gnd")
    alone, gone = prune_dangling(res, pads)
    assert gone["vias"] == 1 and gone["tracks"] == 2            # the bug, without `existing`
    out, gone = prune_dangling(res, pads, existing=[earlier, {"tracks": [], "vias": []}])
    assert gone == {"vias": 0, "tracks": 0, "trimmed": 0, "bridged": 0}
    assert sorted(t["pts"][0] for t in out.tracks) == [[10.0, 10.0], [10.0, 20.0]]
    assert [v["at"] for v in out.vias] == [[12.0, 20.0]]
    assert [20.0, 2.0] not in [q for t in out.tracks for q in t["pts"]]  # earlier: not emitted
    assert out.zones == []


def test_width_budget_and_design_block(rules):
    """Fix round 1, M-1 and M-4: a width wider than the rules ask for is refused, not
    under-enforced; an obstacle file without the board's design block is refused."""
    g = grid_for(obstacles([pad("R1", "1", "SIG_A", 10, 10), pad("R2", "1", "SIG_A", 20, 10)]), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "R2")
    assert route_connection(g, "SIG_A", [pa], [pb], ("F.Cu",), width=rules.max_width) is not None
    with pytest.raises(ValueError, match="clearance budget"):
        route_connection(g, "SIG_A", [pa], [pb], ("F.Cu",), width=rules.max_width + 0.5)
    obs = obstacles()
    del obs["design"]
    with pytest.raises(SchemaError, match="design"):
        Grid((0.0, 0.0, 40.0, 20.0), rules=rules).add_obstacles(obs)


def test_rules_sha256_is_what_the_engine_reads(tmp_path):
    """Rules.sha256 (a route file's rules_sha256, task R1b fix round 1) changes with any
    rule the engine reads, the board-level ones in the .kicad_pro included, and not with
    a comment in the .kicad_dru or a .kicad_pro setting that is no rule."""
    import json
    import shutil

    def load(edit_dru=None, edit_pro=None):
        d = tmp_path / f"r{len(list(tmp_path.iterdir()))}"
        d.mkdir()
        for f in ("breakout.kicad_dru", "breakout.kicad_pro"):
            shutil.copy2(BREAKOUT / f, d / f)
        if edit_dru:
            (d / "breakout.kicad_dru").write_text(edit_dru((d / "breakout.kicad_dru").read_text()))
        if edit_pro:
            pro = json.loads((d / "breakout.kicad_pro").read_text())
            edit_pro(pro)
            (d / "breakout.kicad_pro").write_text(json.dumps(pro, indent=2))
        return Rules.load(d).sha256

    base = load()
    assert load(edit_dru=lambda t: t + "\n# a comment only\n") == base
    assert load(edit_dru=lambda t: t.replace("(version 1)", "(version 1)\n\n\n")) == base

    def no_rule(pro):
        pro.setdefault("board", {})["layer_presets"] = []
    assert load(edit_pro=no_rule) == base

    def edge(pro):
        pro["board"]["design_settings"]["rules"]["min_copper_edge_clearance"] = 0.6
    assert load(edit_pro=edge) != base
    assert load(edit_dru=lambda t: t.replace("(min 0.6mm)", "(min 0.65mm)", 1)) != base

    def width(pro):
        pro["net_settings"]["classes"][0]["track_width"] += 0.05
    assert load(edit_pro=width) != base


def test_prefer_diagonal_axis(rules):
    """Task R1d: prefer 'ne' makes up-right (and down-left) the cheap direction, so a path
    between two pads offset on both axes runs as one 45-degree leg and one straight leg
    (octilinear), with off-axis steps dearer; 'h' and 'v' keep R1a's tables."""
    from hardware.gen.route.search import PREFER
    assert PREFER["h"] == (1.0, 1.4, 3.0, 1.4, 1.0, 1.4, 3.0, 1.4)
    assert PREFER["v"] == (3.0, 1.4, 1.0, 1.4, 3.0, 1.4, 1.0, 1.4)
    a = pad("R1", "1", "SIG_A", 5.0, 15.0)
    b = pad("R2", "1", "SIG_A", 15.0, 5.0)           # 10 right, 10 up: one diagonal
    g = grid_for(obstacles([a, b]), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "R2")
    path = route_connection(g, "SIG_A", [pa], [pb], ("F.Cu",), prefer={"F.Cu": "ne"})
    assert path is not None
    assert path_length(path) <= 1.05 * math.hypot(10.0, 10.0)
    # against the grain ('nw'), the same pads cost more than their length
    p2 = route_connection(g, "SIG_A", [pa], [pb], ("F.Cu",), prefer={"F.Cu": "nw"})
    assert p2.cost > 1.3 * path_length(p2)


def test_via_avoid_moves_the_via(rules):
    """Task R1d: via_avoid keeps every via out of its areas (tracks may still cross them),
    so a forced layer change happens beside the area, not in it."""
    from hardware.gen.route import rect_area
    a = pad("R1", "1", "SIG_A", 10.0, 10.0)
    b = pad("J1", "1", "SIG_A", 30.0, 10.0, w=1.7, h=1.7,
            layers=("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"), smd=False)
    hole = {"at": [30.0, 10.0], "diameter": 1.0, "plated": True, "net": "SIG_A"}
    wall = {"name": "wall", "layers": ["F.Cu"], "forbids": ["tracks", "vias", "pours"],
            "polygon": rect(20.0, 10.0, 1.0, 20.0)}
    g = grid_for(obstacles([a, b], keepouts=[wall], holes=[hole]), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "J1")
    free = rect_area(11.0, 0.0, 19.4, 20.0, ["F.Cu", "B.Cu"])
    path = route_connection(g, "SIG_A", [pa], [pb], ("F.Cu", "B.Cu"), via_avoid=[free])
    assert path is not None
    (v,) = path.vias()
    assert not (11.0 <= v["at"][0] <= 19.4)
    assert v["at"][0] < 11.0                         # still on the source's side of the wall
    # without it, R1a's via sits next to the wall (test_route_takes_via_when_blocked)
    assert route_connection(g, "SIG_A", [pa], [pb], ("F.Cu", "B.Cu")).vias()[0]["at"][0] > 11.0


def test_prefer_unknown_axis_raises(rules):
    """Task R1d fix round 1: an axis not in PREFER is refused by name (before R1d any value
    but 'h' silently meant 'v')."""
    a = pad("R1", "1", "SIG_A", 5.0, 15.0)
    b = pad("R2", "1", "SIG_A", 15.0, 5.0)
    g = grid_for(obstacles([a, b]), rules)
    (pa,), (pb,) = pads_of(g, "R1"), pads_of(g, "R2")
    with pytest.raises(ValueError, match="the axes are"):
        route_connection(g, "SIG_A", [pa], [pb], ("F.Cu",), prefer={"F.Cu": "diag"})


def test_n13_u11_fanout_exemption(rules):
    """N-13 at U11 (the controller's ruling, task R12, 2026-11-29): a U11 pad against a track
    of one of U11's own pad nets that enters U11's courtyard (the pads' fan-out) needs only
    the default clearance. Without the courtyard, or for a net that has no pin on U11, or
    for a via, N-13's 0.6 mm still holds; and so it does on the inner layers' default."""
    pad15 = rules.item("RHS_STIM_OUT_TPC", type="Pad", footprint="U11", pad_number="15",
                       pad_type="SMD")
    fan = rules.item("ACC_TRIG_TPC", courtyards=frozenset({"U11"}))
    assert rules.clearance("RHS_STIM_OUT_TPC", "ACC_TRIG_TPC", "F.Cu", pad15, fan) == 0.2
    assert rules.clearance("ACC_TRIG_TPC", "RHS_STIM_OUT_TPC", "B.Cu", fan, pad15) == 0.2
    beyond = rules.item("ACC_TRIG_TPC")                     # a segment off the courtyard
    assert rules.clearance("RHS_STIM_OUT_TPC", "ACC_TRIG_TPC", "F.Cu", pad15, beyond) == 0.6
    other = rules.item("EVT_D3_BUF", courtyards=frozenset({"U11"}))   # not a U11 net
    assert rules.clearance("RHS_STIM_OUT_TPC", "EVT_D3_BUF", "F.Cu", pad15, other) == 0.6
    via = rules.item("ACC_TRIG_TPC", type="Via", courtyards=frozenset({"U11"}))
    assert rules.clearance("RHS_STIM_OUT_TPC", "ACC_TRIG_TPC", "F.Cu", pad15, via) == 0.6
    # two U11 nets' tracks keep N-13's 0.6 mm between each other, fan-out or not
    fan2 = rules.item("PD1_COMP_BUF", courtyards=frozenset({"U11"}))
    assert rules.clearance("ACC_TRIG_TPC", "PD1_COMP_BUF", "F.Cu", fan, fan2) == 0.6
    # a pad of another part is not U11's
    r5 = rules.item("RHS_STIM_OUT_TPC", type="Pad", footprint="R5", pad_number="1",
                    pad_type="SMD")
    assert rules.clearance("RHS_STIM_OUT_TPC", "ACC_TRIG_TPC", "F.Cu", r5, fan) == 0.6


# ---- pad_vias (fab fix round 1, 2026-12-05) -------------------------------------------------
def _round_pad(ref, num, net, at, r, n=32):
    return Pad(ref, num, net, ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"), False, at,
               tuple((at[0] + r * math.cos(2 * math.pi * k / n),
                      at[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n)))


def _pad_via_ctx(via_at, earlier_end=None):
    """J3.46 as the engine left it: a 1.4 mm pad on a 0.85 mm hole at (113.985, 5.1), a via
    in its ring at `via_at`, an In2.Cu stub from the pad to the via, and a B.Cu run whose end
    meets the via short of the pad. Optionally an earlier stage's track ending in the via."""
    from types import SimpleNamespace
    net = "PD1_COMP_TPC"
    pad = _round_pad("J3", "46", net, (113.985, 5.1), 0.7)
    r = RouteResult(stage=11)
    r.add_track(net, "B.Cu", 0.2, [[103.9, 3.65], [112.85, 3.65], [113.4, 4.2]])
    r.add_track(net, "In2.Cu", 0.2, [[113.75, 4.5], list(via_at)])
    r.add_via(net, list(via_at), 0.6, 0.3)
    r.add_track("OTHER", "B.Cu", 0.2, [[110.0, 8.0], [112.0, 8.0]])
    earlier = []
    if earlier_end:
        e = RouteResult(stage=7)
        e.add_track(net, "F.Cu", 0.2, [[118.0, 2.0], list(earlier_end)])
        earlier.append(e)
    obstacles = {"holes": [{"at": [113.985, 5.1], "diameter": 0.85, "plated": True,
                            "net": net}]}
    return SimpleNamespace(result=r, grid=SimpleNamespace(pads=[pad]), obstacles=obstacles,
                           failed={}, earlier=earlier), pad


ONE_REMOVED = {11: [("PD1_COMP_TPC", (113.6, 4.35), [[[113.75, 4.5], [113.6, 4.35]]])]}


def test_pad_vias_takes_out_a_via_in_its_own_pads_ring(monkeypatch):
    from hardware.gen.route.stage import _in_poly, _poly_dist
    from hardware.gen.route.stages import pad_vias
    from hardware.gen.route.stages.pad_vias import drop_pad_vias
    monkeypatch.setattr(pad_vias, "REMOVED", ONE_REMOVED)
    ctx, pad = _pad_via_ctx((113.6, 4.35))
    done = drop_pad_vias(ctx, say=lambda *a, **k: None)
    assert [d["pad"] for d in done] == ["J3.46"] and abs(done[0]["gap"] - 0.268) < 1e-3
    assert ctx.result.vias == [] and ctx.failed == {}
    assert not [t for t in ctx.result.tracks if t["layer"] == "In2.Cu"], "the stub goes"
    run = next(t for t in ctx.result.tracks if t["net"] == "PD1_COMP_TPC")
    end = run["pts"][-1]
    assert run["pts"][:2] == [[103.9, 3.65], [112.85, 3.65]]
    # carried on along its own 45-degree line, into the pad by at least half its width
    assert abs((end[0] - 113.4) - (end[1] - 4.2)) < 1e-9 and end[0] > 113.4
    assert _in_poly(end[0], end[1], pad.polygon) and _poly_dist(end[0], end[1], pad.polygon) >= 0.1
    assert any(t["net"] == "OTHER" for t in ctx.result.tracks)


def test_pad_vias_leaves_a_via_clear_of_the_pad_and_flags_an_earlier_end(monkeypatch):
    from hardware.gen.route.stages import pad_vias
    from hardware.gen.route.stages.pad_vias import drop_pad_vias
    monkeypatch.setattr(pad_vias, "REMOVED", ONE_REMOVED)
    quiet = {"say": lambda *a, **k: None}
    # negative control: 0.46 mm from the hole, edge to edge, the via stays
    far = 113.985 - (0.46 + 0.425 + 0.15) / math.sqrt(2)
    ctx, _ = _pad_via_ctx((far, 5.1 - (113.985 - far)))
    assert drop_pad_vias(ctx, **quiet) == [] and len(ctx.result.vias) == 1
    # an earlier stage's end that only the via joined to the pad cannot be moved: a failure
    ctx, _ = _pad_via_ctx((113.6, 4.35), earlier_end=(113.65, 4.3))
    drop_pad_vias(ctx, **quiet)
    assert "PD1_COMP_TPC" in ctx.failed and "stage 7" in ctx.failed["PD1_COMP_TPC"][0]


def test_pad_vias_leaves_a_one_layer_leftover_to_the_prune(monkeypatch):
    """A via the engine left joined on one layer only (ACC_TRIG_TPC's by J3.40: its run
    stays on In2.Cu) is not this pass's: prune_dangling removes it, and its run stays."""
    from hardware.gen.route.stages import pad_vias
    monkeypatch.setattr(pad_vias, "REMOVED", {11: []})
    ctx, _ = _pad_via_ctx((113.6, 4.35))
    ctx.result.tracks = [t for t in ctx.result.tracks if t["layer"] != "B.Cu"]
    before = [dict(t) for t in ctx.result.tracks]
    assert pad_vias.drop_pad_vias(ctx, say=lambda *a, **k: None) == []
    assert ctx.result.tracks == before and len(ctx.result.vias) == 1 and ctx.failed == {}


def test_pad_vias_fails_a_pass_that_is_not_its_record(monkeypatch):
    """A via REMOVED does not list, or one it lists and the pass did not find, fails the
    stage: later stages hold exactly REMOVED's places (hold_removed)."""
    from hardware.gen.route.stages import pad_vias
    monkeypatch.setattr(pad_vias, "REMOVED", {11: []})
    ctx, _ = _pad_via_ctx((113.6, 4.35))
    pad_vias.drop_pad_vias(ctx, say=lambda *a, **k: None)
    assert "pad-vias" in ctx.failed


def test_hold_removed_puts_earlier_stages_pieces_in_the_grid_only(monkeypatch):
    from types import SimpleNamespace
    from hardware.gen.route.stages import pad_vias
    from hardware.gen.route.stages.pad_vias import hold_removed
    # rev B: neither stage's pass removes anything (rulings 102 and 115; their routes log "pad
    # vias: 0 removed"), so the pieces this test holds are its own: rev A's stage 11 table
    assert pad_vias.REMOVED == {10: [], 11: []}
    REMOVED = {10: [], 11: [
        ("PD1_COMP_TPC", (113.6, 4.35), [[[113.75, 4.5], [113.6, 4.35]]]),
        ("RHS_STIM_OUT_TPC", (128.3, 10.05), [[[128.3, 10.2], [128.3, 10.05]]])]}
    monkeypatch.setattr(pad_vias, "REMOVED", REMOVED)
    added = []
    grid = SimpleNamespace(add_copper=lambda r, origin="": added.append((origin, r)))
    ctx = SimpleNamespace(grid=grid, result=RouteResult(stage=12))
    n = hold_removed(ctx, say=lambda *a, **k: None)
    # the two vias and their two stubs, all of stage 11's
    assert n == 4 and [o for o, _ in added] == ["stage-10-removed", "stage-11-removed"]
    assert ctx.result.vias == [] and ctx.result.tracks == []
    assert sorted(v["at"] for _, r in added for v in r.vias) == sorted(
        list(at) for items in REMOVED.values() for _, at, _ in items)
    ctx = SimpleNamespace(grid=grid, result=RouteResult(stage=10))
    assert hold_removed(ctx, say=lambda *a, **k: None) == 0


# ---- stage 11's rip-up and reroute (Rips, ruling 133 (d)) ------------------------------------
def _rips(wants, lays_max=1000):
    """The real Rips over a stub grid. `wants` is {name: [(names to rip up, if laid)] per lay,
    the last repeated}: each item, in its turn, rips those up and lays its one track. Returns
    (rips, ctx, the order laid). Fails the test past `lays_max` lays: a loop with no end."""
    from types import SimpleNamespace
    from hardware.gen.route.search import Path as Run
    from hardware.gen.route.stages.s11_remaining_digital import Rips
    soft = set()
    grid = SimpleNamespace(add_copper=lambda r, origin="", group=None, key=None: soft.add(key),
                           remove_soft=lambda group, net, key: soft.discard(key))
    ctx = SimpleNamespace(grid=grid, result=RouteResult(stage=11), failed={}, soft=soft)
    rips, order = Rips(ctx, {}, say=lambda *a, **k: None), []

    def item(name, y):
        def fn():
            net, turn = name.split(">")[0], order.count(name)
            order.append(name)
            assert len(order) <= lays_max, "the rip-up loop does not end"
            want = [n for n in wants[name][min(turn, len(wants[name]) - 1)] if n in rips.laid]
            if want and rips.rip(want, net) is False:
                ctx.failed.setdefault(net, []).append("no way")
                return False
            rips.lay(Run(net, 0.2, (0.6, 0.3), [("F.Cu", 0.0, y), ("F.Cu", 5.0, y)], 5.0))
            return True
        return name, fn
    return rips, ctx, order, [item(n, float(k)) for k, n in enumerate(wants)]


def test_rips_two_items_that_displace_each_other_end():
    """Two items that each lay only by ripping up the other, every time, and never fail of
    themselves: the run ends at RIPS_PER_ITEM times its items, the item past it fails by name
    and leaves no copper, and the other's stands. Before task 11n's fix round 1 the bound was
    read only when an item failed, so this ran for ever."""
    rips, ctx, order, items = _rips({"A>x": [["B>x"]], "B>x": [["A>x"]]})
    bad = rips.run(items)
    assert rips.n == rips.RIPS_PER_ITEM * 2 == 12
    assert len(bad) == 1 and set(ctx.failed) == {bad[0].split(">")[0]}
    (kept,) = {"A>x", "B>x"} - set(bad)
    assert [t["net"] for t in ctx.result.tracks] == [kept.split(">")[0]]
    assert set(rips.laid) == {kept} and ctx.soft == {kept}


def test_rips_bound_is_each_runs_own_and_lets_a_trade_settle():
    """A rip-up that settles is not cut short: B rips up A once, A is laid again beside it, and
    nothing fails. The bound counts a run's own rips, not those of the runs before it; and a
    rip-up of several at once that would pass it takes none of them up."""
    rips, ctx, order, items = _rips({"A>x": [[]], "B>x": [["A>x"], []]})
    assert rips.run(items) == [] and ctx.failed == {}
    assert order == ["A>x", "B>x", "A>x"] and rips.n == 1
    assert sorted(t["net"] for t in ctx.result.tracks) == ["A", "B"]
    rips.n = 500                                             # earlier runs' rips
    rips.fns.clear()
    more = [(n.replace(">x", ">y"), fn) for n, fn in items]
    assert rips.run(more[:1]) == [] and rips.limit == 500 + rips.RIPS_PER_ITEM
    rips.n = rips.limit - 1
    held = set(rips.laid)
    assert len(held) >= 2 and not rips.rip(sorted(held)[:2], "C")
    assert set(rips.laid) == held and rips.n == rips.limit - 1 and rips.queue == []


def test_prune_dedup_retraced_spur(rules):
    """Rev B task 9 (fix round 1, I2): a join that retraced its own escape draws a segment
    twice; the copy is one segment, so the spur it leaves past the join reads as dangling
    and goes. The kept copper keeps the result's order."""
    a = Pad.from_dict(pad("R1", "1", "SIG_A", 10.0, 10.0))
    b = Pad.from_dict(pad("R2", "1", "SIG_A", 10.0, 14.0))
    res = RouteResult(stage=0, name="dedup", rules_sha256=rules.sha256)
    res.add_track("SIG_A", "F.Cu", 0.2, [[10.0, 10.0], [10.0, 14.0]])      # the join
    res.add_track("SIG_A", "F.Cu", 0.2, [[10.0, 14.0], [13.0, 14.0]])      # an escape, out
    res.add_track("SIG_A", "F.Cu", 0.2, [[13.0, 14.0], [10.0, 14.0]])      # retraced, back
    out, gone = prune_dangling(res, [a, b])
    assert gone["tracks"] == 1
    assert out.tracks == [{"net": "SIG_A", "layer": "F.Cu", "width": 0.2,
                           "pts": [[10.0, 10.0], [10.0, 14.0]]}]


def test_prune_dedup_keeps_the_widest_copy(rules):
    """Two copies of one segment of different widths, both this result's: the widest stays,
    in the place of the first copy's order among the tracks (filtered in place)."""
    a = Pad.from_dict(pad("R1", "1", "SIG_A", 10.0, 10.0))
    b = Pad.from_dict(pad("R2", "1", "SIG_A", 20.0, 10.0))
    c = Pad.from_dict(pad("R3", "1", "SIG_B", 10.0, 20.0))
    d = Pad.from_dict(pad("R4", "1", "SIG_B", 20.0, 20.0))
    res = RouteResult(stage=0, name="dedup", rules_sha256=rules.sha256)
    res.add_track("SIG_B", "F.Cu", 0.2, [[10.0, 20.0], [20.0, 20.0]])
    res.add_track("SIG_A", "F.Cu", 0.2, [[10.0, 10.0], [20.0, 10.0]])
    res.add_track("SIG_A", "F.Cu", 0.4, [[20.0, 10.0], [10.0, 10.0]])
    out, gone = prune_dangling(res, [a, b, c, d])
    assert gone == {"vias": 0, "tracks": 0, "trimmed": 0, "bridged": 0}
    assert [(t["net"], t["width"]) for t in out.tracks] == [("SIG_B", 0.2), ("SIG_A", 0.4)]


def test_prune_dedup_against_an_anchor(rules):
    """A copy of an anchor's segment (an earlier stage's copper, or this result's fixed
    piece), decided on purpose: no wider than the anchor, it adds nothing and goes; wider,
    it stays at its own width, so the dedup never narrows copper."""
    a = Pad.from_dict(pad("R1", "1", "SIG_A", 10.0, 10.0))
    b = Pad.from_dict(pad("R2", "1", "SIG_A", 20.0, 10.0))
    earlier = RouteResult(stage=1)
    earlier.add_track("SIG_A", "F.Cu", 0.3, [[10.0, 10.0], [20.0, 10.0]])
    for w, want in ((0.2, []), (0.3, []), (0.5, [0.5])):
        res = RouteResult(stage=2, name="dedup", rules_sha256=rules.sha256)
        res.add_track("SIG_A", "F.Cu", w, [[20.0, 10.0], [10.0, 10.0]])
        out, gone = prune_dangling(res, [a, b], existing=[earlier])
        assert [t["width"] for t in out.tracks] == want, w
        assert gone["tracks"] == 0


def test_prune_drops_a_segment_inside_another(rules):
    """Task 11 (a track_dangling on RWD_DLVR_NI): a join that retraced part of its escape,
    breaking it at other points, draws a segment wholly inside a longer one of its net and
    layer. Its free end lies inside the longer one, so it read as joined, but KiCad reads it
    dangling. It goes; the longer segment and everything it joins stay. A wider inner copy
    stays (the dedup never narrows copper), and so does a segment that only overlaps."""
    a = Pad.from_dict(pad("R1", "1", "SIG_A", 10.0, 10.0))
    b = Pad.from_dict(pad("R2", "1", "SIG_A", 10.0, 17.0))
    long_ = [[10.0, 17.0], [10.0, 10.0]]
    res = RouteResult(stage=0, name="inside", rules_sha256=rules.sha256)
    res.add_track("SIG_A", "F.Cu", 0.2, long_)
    res.add_track("SIG_A", "F.Cu", 0.2, [[10.0, 10.0], [10.0, 12.35]])
    out, gone = prune_dangling(res, [a, b])
    assert [t["pts"] for t in out.tracks] == [long_]
    for w, inner, n in ((0.4, [[10.0, 10.0], [10.0, 12.35]], 2),
                        (0.2, [[10.0, 15.0], [10.0, 19.0]], 2)):
        res = RouteResult(stage=0, name="inside", rules_sha256=rules.sha256)
        res.add_track("SIG_A", "F.Cu", 0.2, long_)
        res.add_track("SIG_A", "F.Cu", w, inner)
        out, _ = prune_dangling(res, [a, b, Pad.from_dict(pad("R3", "1", "SIG_A", 10.0, 19.0))])
        assert len(out.tracks) == n, (w, inner, out.tracks)
