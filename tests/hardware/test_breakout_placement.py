"""The breakout board's placement, rev B: the generator's output must pass its placement check.

`hardware/gen/gen_breakout_pcb.py` places the board and `hardware/gen/check_breakout_placement.py`
asserts what must stay true of it: every netlist reference placed once, on its contract net;
each panel connector at its panel position; no part on the wrong side of a barrier; no
copper in a slot. A part on the wrong side of a barrier leaves the netlist, ERC and DRC all
clean, so nothing else in this repository would say a word.

Rev B (task 6 of `docs/superpowers/plans/2026-12-07-breakout-rev-b.md`, 2026-12-07). Since
task 12 the committed `hardware/breakout/breakout.kicad_pcb` is rev B's routed board, and the
tests under "the committed board" check it, and its rules files, without KiCad, so CI does
too. The tests under "the placed board" judge a FRESH build: the module fixture exports the
netlist from the committed
schematic into pytest's temporary directory and runs the generator into it, as a person would
(`gen_breakout_pcb.py --net <netlist> --out <dir>`). The generator refuses to write a board
that fails `run_checks()`, so a placement that fails its check is an error here, not a skip.

The build needs KiCad's footprint libraries and kicad-cli, which CI does not have: the tests
that need the placed board are skipped there, and run wherever KiCad is installed. The tests
of the geometry constants need nothing and run everywhere.

The mutations below are negative controls: each breaks the board text in one way the check
exists to catch, and asserts that it does.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
sys.path.insert(0, str(REPO / "hardware" / "gen"))
import check_breakout_placement as chk  # noqa: E402

HW = REPO / "hardware" / "breakout"
GEN = REPO / "hardware" / "gen" / "gen_breakout_pcb.py"
FPROOT = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")

needs_kicad = pytest.mark.skipif(
    not FPROOT.exists() or shutil.which("kicad-cli") is None,
    reason="the generator needs KiCad's footprint libraries and kicad-cli")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    """A fresh placed board, built from the committed schematic into a temporary directory."""
    if not FPROOT.exists() or shutil.which("kicad-cli") is None:
        pytest.skip("the generator needs KiCad's footprint libraries and kicad-cli")
    d = tmp_path_factory.mktemp("placed")
    net = d / "breakout.net"
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr",
                    "-o", str(net), str(HW / "breakout.kicad_sch")],
                   check=True, capture_output=True, text=True, timeout=300)
    p = subprocess.run([sys.executable, str(GEN), "--net", str(net), "--out", str(d)],
                       capture_output=True, text=True, timeout=1800)
    assert p.returncode == 0, p.stdout[-4000:] + p.stderr[-4000:]
    return d


@pytest.fixture(scope="module")
def board_text(built) -> str:
    return (built / "breakout.kicad_pcb").read_text()


@pytest.fixture(scope="module")
def contract() -> dict:
    return json.loads((HW / "netlist-contract.json").read_text())


def _move(text: str, ref: str, x: float, y: float) -> str:
    """The board text with one footprint's own `(at ...)` rewritten."""
    prop = text.index(f'(property "Reference" "{ref}"')
    start = text.rindex("(footprint ", 0, prop)
    head = text[start:prop]
    moved, n = re.subn(r"\(at [^)]*\)", f"(at {x} {y})", head, count=1)
    assert n == 1
    return text[:start] + moved + text[prop:]


# ---- the geometry: floorplan.md §R.1, rulings 73 to 87 ---------------------------------------
def test_outline_is_rev_b():
    assert (chk.BOARD_W, chk.BOARD_H) == (425.0, 180.0)        # §R.1, ruling 73


def test_regions_are_rev_b():
    assert chk.SPLIT_X == 172.0                                 # ruling 74
    assert (chk.NI_X, chk.NI_BACK_Y) == (75.0, 94.0)            # ruling 76
    assert (chk.INTAN_X0, chk.INTAN_X1, chk.INTAN_LINE_Y) == (113.0, 192.0, 120.0)  # ruling 77
    assert chk.CORRIDOR_Y == (16.0, 70.0)                       # ruling 75
    assert chk.IO_BOARD_OUTLINE == (0.0, 0.0, 160.0, 90.0)
    assert chk.STRADDLER_LINE["U62"] == ("y", chk.NI_BACK_Y)    # ruling 76
    assert not hasattr(chk, "FAN_STRIP_X")                      # ruling 84


def test_io_board_over_dgnd_only_geometry():
    assert chk.box_in_region(chk.IO_BOARD_OUTLINE, "DGND")
    for dom in ("AGND", "NI", "INTAN"):
        for r in chk.REGIONS[dom]:
            assert not chk.boxes_overlap(chk.IO_BOARD_OUTLINE, r), (dom, r)


def test_each_edge_one_ground_change():
    """Walking each edge's connectors, AGND and DGND change exactly once (islands ignored)."""
    for order, face in ((chk.FRONT_ORDER, "front"), (chk.BACK_ORDER, "back")):
        y = chk.BOARD_H - 1.0 if face == "front" else 1.0
        doms = []
        for ref in order:
            f, cx = chk.PANEL[ref]
            assert f == face, ref
            (d,) = chk.region_of_point(cx, y)
            doms.append(d)
        walked = [d for d in doms if d in ("AGND", "DGND")]
        changes = sum(a != b for a, b in zip(walked, walked[1:]))
        assert changes == 1, (face, list(zip(order, doms)))


def test_back_order_board_frame():
    """§R.1, read in the board frame: x increasing, J13 at x = 9.5."""
    assert chk.BACK_ORDER == ["J13", "J15", "J17", "J6", "J3", "J57", "J2", "J19",
                              "J29", "J26", "J24", "J22", "J20"]
    back = {"J13": 9.5, "J15": 27.5, "J17": 45.5, "J6": 63.5, "J3": 107.0, "J57": 185.0,
            "J2": 228.7, "J19": 296.4, "J29": 343.5, "J26": 361.5, "J24": 379.5,
            "J22": 397.5, "J20": 415.5}
    assert {r: chk.PANEL[r] for r in back} == {r: ("back", x) for r, x in back.items()}
    xs = [chk.PANEL[r][1] for r in chk.BACK_ORDER]
    assert xs == sorted(xs)


def test_front_order_board_frame():
    """§R.1 and ruling 78 (the user, 2026-12-07: "J45 first"). J4 is above the row (R79)."""
    assert chk.FRONT_ORDER == ["J45", "J5", "J46", "J50", "J43", "J36"]
    front = {"J45": 34.5, "J5": 100.0, "J46": 125.0, "J50": 143.0, "J43": 161.0, "J36": 238.5}
    assert {r: chk.PANEL[r] for r in front} == {r: ("front", x) for r, x in front.items()}
    assert set(chk.PANEL) == set(chk.FRONT_ORDER) | set(chk.BACK_ORDER)
    assert chk.BNC_GROUPS == [["J46", "J50", "J43"], ["J13", "J15", "J17", "J6"],
                              ["J29", "J26", "J24", "J22", "J20"]]


def test_mounting_holes_and_fiducials_are_rev_b():
    assert chk.MOUNTING_HOLES == {                              # ruling 81
        "H3": (200.0, 26.0), "H4": (419.0, 26.0), "H5": (419.0, 174.0), "H6": (300.0, 92.0),
        "H7": (285.0, 174.0), "H8": (105.5, 150.0), "H9": (215.0, 92.0), "H10": (84.0, 166.0)}
    assert chk.FIDUCIALS == {"FID1": (5.0, 80.0), "FID2": (420.0, 100.0),   # ruling 82
                             "FID3": (380.0, 176.0)}


# Controller ruling R2 (2026-12-07): task 6 greps these two; task 7 adds judge_layout.py and
# task 11 hardware/gen/route/stages/*.py. Extend the list, not the test.
REV_A_GREP_FILES = [
    REPO / "hardware" / "gen" / "check_breakout_placement.py",
    REPO / "hardware" / "gen" / "gen_breakout_pcb.py",
    REPO / "hardware" / "gen" / "judge_layout.py",          # task 7
    # task 11 (controller ruling R2): the route stage modules too
    *sorted((REPO / "hardware" / "gen" / "route" / "stages").glob("*.py")),
]
REV_A_LITERALS = [
    r"(?<![\d.])430\.0(?!\d)", r"(?<![\d.])240\.0(?!\d)",
    r"SPLIT_X\s*=\s*170\b", r"CORRIDOR_Y\s*=\s*\(\s*50\.0\s*,\s*165\.0\s*\)",
    r"FAN_STRIP_X\s*=\s*310\b",
    # task 7: the judge's own rev-A copies (NT1's fallback mid-board, the eight INA105s)
    r"\(\s*170\.0\s*,\s*94\.5\s*\)", r"range\(\s*39\s*,\s*54\b",
    # rev A's MOUNTING_HOLES (task R0, 2026-11-22)
    *[re.escape(f"({x}, {y})") for x, y in (
        (165.5, 12.0), (212.5, 16.5), (425.0, 41.5), (83.0, 125.5),
        (287.0, 120.0), (100.0, 220.5), (300.0, 223.5), (425.0, 225.0))],
]


def test_no_rev_a_geometry_left():
    found = []
    for path in REV_A_GREP_FILES:
        for n, line in enumerate(path.read_text().splitlines(), 1):
            for pat in REV_A_LITERALS:
                if re.search(pat, line):
                    found.append(f"{path.name}:{n}: {line.strip()}")
    assert not found, "\n".join(found)


SHIELD_LEGS = [f"A_EYE_{c}_INN" for c in ("LX", "LY", "RX", "RY", "LP", "RP")] + \
    [f"A_{c}_SHLD_IN" for c in ("AMB", "ACC", "JOY_X", "JOY_Y", "MISC1", "MISC2", "MISC3")]


def test_shield_legs_are_analog(contract):
    """Task 7: task 3's 13 shield-leg nets are in the ANALOG class (N-7), for the router and
    for DRC's 0.25 mm minimum, as the signal legs they pair with are."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import gen_breakout_pcb as gen
    assert set(SHIELD_LEGS) <= set(contract["nets"])
    assert {n: gen.net_class_of(n) for n in SHIELD_LEGS} == {n: "ANALOG" for n in SHIELD_LEGS}


def test_every_declared_exception_cites_a_constraint():
    for ref, (region, why) in chk.DECLARED_HOME.items():
        assert region in chk.REGIONS and re.search(r"[A-Z]-\d+", why), ref
    for net, why in chk.EXPECTED_CROSSINGS.items():
        assert re.search(r"[A-Z]-\d+", why), net


def test_declarations_name_only_parts_that_exist(contract):
    parts = set(contract["component_values"])
    for table in (chk.STRADDLERS, chk.STRADDLER_LINE, chk.DECLARED_HOME, chk.RULED_SLOT_MM):
        assert set(table) <= parts, sorted(set(table) - parts)
    assert {r for r, _p in chk.FOREIGN_SEED_PADS} <= parts
    assert set(chk.EXPECTED_CROSSINGS) <= set(contract["nets"])


# ---- the committed board and its rules files: no KiCad needed, so these run in CI --------
# Rev B's task 12: hardware/breakout/breakout.kicad_pcb is rev B's routed board (the driver's
# build, through stage 13), so CI checks its placement again without KiCad, as it checked rev
# A's: the check reads the board file as text.
@pytest.fixture(scope="module")
def committed_text() -> str:
    return (HW / "breakout.kicad_pcb").read_text()


def test_committed_board_passes_the_placement_check(committed_text, contract):
    fails, report = chk.run_checks(
        committed_text, contract,
        (HW / "breakout.kicad_pro").read_text(), (HW / "breakout.kicad_dru").read_text(),
    )
    assert fails == [], "\n".join(fails[:40])
    assert report["placed"] == report["netlist_refs"] + len(chk.MECHANICAL)
    assert report["pads_on_wrong_side"] == 0
    assert report["pads_in_slots"] == 0
    assert report["panel_connectors"] == len(chk.PANEL)
    assert report["slots"] == 3
    assert report["straddlers"] == len(chk.STRADDLERS)
    assert report["routed_items"] > 0          # the routed board, not a placed one


def test_committed_board_check_fails_a_part_moved_across_a_barrier(committed_text, contract):
    """The control for the test above, on the same committed text: R123, an NI-side pull-up
    (NI_5V), put in the DGND region."""
    fails, _ = chk.run_checks(_move(committed_text, "R123", 140.0, 60.0), contract)
    assert any(f.startswith("4:") and "R123" in f for f in fails), fails[:5]


def test_committed_rules_files_are_the_generators(contract):
    """The committed breakout.kicad_pro and .kicad_dru are what gen_breakout_pcb.rules_for
    writes for the committed contract, which is what the layout judge stages its DRC with
    (judge_layout.rules_texts). So kicad-cli run on hardware/breakout/ (the drc.rpt gate)
    reads the rules the judge reads."""
    import gen_breakout_pcb as gen
    import judge_layout
    committed = ((HW / "breakout.kicad_pro").read_text(), (HW / "breakout.kicad_dru").read_text())
    assert gen.rules_for(contract) == committed
    assert judge_layout.rules_texts(contract) == committed


def test_project_file_switches_no_rule_off(contract):
    """A project file can switch a DRC or ERC check off unnoticed (a lesson from another lab
    repository; ruling 142): neither the committed project, which kicad-cli reads for the
    drc.rpt and erc.rpt gates, nor the judge's sets a severity to "ignore"."""
    import judge_layout
    for text in ((HW / "breakout.kicad_pro").read_text(), judge_layout.rules_texts(contract)[0]):
        assert chk.ignored_rules(json.loads(text)) == []


def test_rules_file_switches_no_rule_off(contract):
    """Ruling 143 (task 13), ruling 142's lesson carried to the rules file: neither the
    committed breakout.kicad_dru, which kicad-cli reads beside the board, nor the judge's
    sets a custom rule's severity to "ignore"."""
    import judge_layout
    committed = (HW / "breakout.kicad_dru").read_text()
    assert committed.count("(rule ") > 10          # it read the rules, not an empty file
    for text in (committed, judge_layout.rules_texts(contract)[1]):
        assert chk.ignored_dru_rules(text) == []


def test_ignored_dru_rules_finds_an_ignored_rule():
    """The control for the test above: a "(severity ignore)" planted in one rule of the
    committed rules file is found by that rule's name, and "(severity warning)" is not."""
    text = (HW / "breakout.kicad_dru").read_text()
    names = re.findall(r'\(rule "([^"]+)"', text)
    a, b = names[1], names[2]
    planted = text.replace(f'(rule "{a}"', f'(rule "{a}"\n\t(severity ignore)', 1)
    planted = planted.replace(f'(rule "{b}"', f'(rule "{b}"\n\t(severity warning)', 1)
    assert chk.ignored_dru_rules(planted) == [a]
    assert chk.ignored_dru_rules("") == [] and chk.ignored_dru_rules(None) == []


def test_committed_board_check_fails_a_reference_text_under_a_washer(committed_text, contract):
    """Ruling 143 (task 13; ruling 139's U60): check 6 refuses a reference text inside a
    mounting hole's MOUNTING_KEEPOUT_R_MM. On the committed board the nearest text is C4's,
    3.62 mm from H3 by the check's own box; U60's, moved back to where label_anchors() had put
    it (3.21 mm from H10, ruling 139), fails, and so does C4's brought 0.1 mm nearer H3."""
    texts = chk.reference_texts(committed_text)
    near = min((chk.dist_to_box(hx, hy, box), r, h)
               for h, (hx, hy) in {**chk.MOUNTING_HOLES, **chk.IO_BOARD_HOLES}.items()
               for r, box in texts.items() if r != h)
    assert near[1:] == ("C4", "H3") and chk.MOUNTING_KEEPOUT_R_MM < near[0] < 3.7, near

    def moved_text(text, ref, dx, dy):
        i = text.index(f'(property "Reference" "{ref}"')
        m = re.compile(r'\(at (-?[\d.]+) (-?[\d.]+)').search(text, i)
        x, y = float(m.group(1)) + dx, float(m.group(2)) + dy
        return text[:m.start()] + f"(at {x:g} {y:g}" + text[m.end():]

    # U60 is turned 180 degrees: its local -x is the board's +x. Rev B's U60 text stands at
    # (83.6, 161.5); label_anchors()'s spot was east of the body, nearer H10 (84, 166).
    bad = moved_text(committed_text, "U60", 0.0, -1.1)
    fails, _ = chk.run_checks(bad, contract)
    assert any(f.startswith("6: U60's reference text") and "H10" in f for f in fails), fails[:5]
    # C4's text 0.1 mm nearer H3: the board's step toward the hole, turned into the
    # footprint's own frame (a reference's (at) is local)
    hx, hy = chk.MOUNTING_HOLES["H3"]
    box = texts["C4"]
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    k = 0.1 / math.hypot(cx - hx, cy - hy)
    rot = next(f.rot for f in chk.read_board(committed_text)["footprints"] if f.ref == "C4")
    ux = chk.place_point(0.0, 0.0, rot, 1.0, 0.0)
    uy = chk.place_point(0.0, 0.0, rot, 0.0, 1.0)
    bx, by = (hx - cx) * k, (hy - cy) * k
    lx, ly = bx * ux[0] + by * ux[1], bx * uy[0] + by * uy[1]
    moved = moved_text(committed_text, "C4", lx, ly)
    nbox = chk.reference_texts(moved)["C4"]
    assert chk.dist_to_box(hx, hy, nbox) < chk.MOUNTING_KEEPOUT_R_MM
    fails, _ = chk.run_checks(moved, contract)
    assert any(f.startswith("6: C4's reference text") for f in fails), fails[:5]


@pytest.mark.parametrize("where", ["NI", "INTAN", "IO"])
def test_committed_board_check_fails_a_mounting_hole_in_a_region(committed_text, contract,
                                                                 monkeypatch, where):
    """Task 13 fix round 1: check 6's region and IO Board clauses run once per mounting hole
    with that hole's own disc. (3f06336 had put the reference-text loop between them and the
    per-hole loop, so they ran with H10's disc for every hole and missed a moved H3.) H3 moved
    into the NI region, the Intan region, or under the CM5 IO Board, each fails by name; the
    IO Board's own standoffs H1 and H2, under it by design, do not."""
    r = (chk.REGIONS[where][0] if where != "IO" else chk.IO_BOARD_OUTLINE)
    centre = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    monkeypatch.setitem(chk.MOUNTING_HOLES, "H3", centre)
    fails, _ = chk.run_checks(committed_text, contract)
    want = ("6: mounting hole H3's keep-out is under the CM5 IO Board" if where == "IO"
            else f"6: mounting hole H3's keep-out is in the {where} region")
    assert want in fails, [f for f in fails if f.startswith("6:")][:8]
    assert not any(f.startswith(("6: mounting hole H1", "6: mounting hole H2")) for f in fails)
    assert not any("keep-out is" in f and "H3" not in f for f in fails), fails[:8]


def test_ignored_rules_finds_an_ignore_in_drc_and_erc():
    """The control for the test above: one DRC and one ERC "ignore" planted in the committed
    project are both found, and a "warning" is not."""
    pro = json.loads((HW / "breakout.kicad_pro").read_text())
    pro["board"]["design_settings"]["rule_severities"] = {"clearance": "ignore",
                                                          "silk_overlap": "warning"}
    pro["erc"] = {"rule_severities": {"pin_not_connected": "ignore", "wire_dangling": "error"}}
    assert chk.ignored_rules(pro) == ["drc:clearance", "erc:pin_not_connected"]
    assert chk.ignored_rules({}) == [] and chk.ignored_rules(None) == []


# ---- the placed board -------------------------------------------------------------------
@needs_kicad
def test_built_board_passes_the_placement_check(built, board_text, contract):
    fails, report = chk.run_checks(
        board_text, contract,
        (built / "breakout.kicad_pro").read_text(), (built / "breakout.kicad_dru").read_text(),
    )
    assert fails == [], "\n".join(fails[:40])
    assert report["placed"] == report["netlist_refs"] + len(chk.MECHANICAL)
    assert report["pads_on_wrong_side"] == 0
    assert report["pads_in_slots"] == 0
    assert report["panel_connectors"] == len(chk.PANEL)
    assert report["slots"] == 3        # the NI side line, the NI back line, the Intan line


@needs_kicad
def test_io_board_over_dgnd_only(board_text, contract):
    """No AGND-domain part's courtyard is under the CM5 IO Board (X-2)."""
    home = chk.derive_domains(contract)["home"]
    under = [f.ref for f in chk.read_board(board_text)["footprints"]
             if home.get(f.ref) == "AGND" and f.crtyd
             and chk.boxes_overlap(f.crtyd, chk.IO_BOARD_OUTLINE)]
    assert not under, under


@needs_kicad
def test_fiducials(board_text):
    """Ruling 82: three, no net, not on the BOM, inside the outline, 3 mm or more from every
    other courtyard, and not on one line."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    fids = sorted(r for r, f in fps.items() if "Fiducial" in f.lib_id)
    assert fids == ["FID1", "FID2", "FID3"]
    for ref in fids:
        f = fps[ref]
        assert (f.x, f.y) == chk.FIDUCIALS[ref], ref
        assert [p.net for p in f.pads] == [None], ref
        assert "exclude_from_bom" in f.attr and "board_only" in f.attr, (ref, f.attr)
        assert 0 < f.crtyd[0] and f.crtyd[2] < chk.BOARD_W, ref
        assert 0 < f.crtyd[1] and f.crtyd[3] < chk.BOARD_H, ref
        near = {o.ref: round(chk.dist_to_box(f.x, f.y, o.crtyd), 3) for o in fps.values()
                if o.ref != ref and o.crtyd
                and chk.dist_to_box(f.x, f.y, o.crtyd) < chk.FIDUCIAL_CLEAR_MM}
        assert not near, (ref, near)
    (ax, ay), (bx, by), (cx, cy) = (chk.FIDUCIALS[r] for r in fids)
    assert abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) > 1000.0   # not collinear


@needs_kicad
def test_leds_under_their_windows(board_text):
    """Ruling 80: each status LED under its front-panel window, in its own domain's region."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    for ref, (x, y, window) in chk.FRONT_LEDS.items():
        f = fps[ref]
        assert (f.x, f.y) == (x, y), ref
        x0, x1 = chk.LED_WINDOWS[window]
        assert x0 <= f.crtyd[0] and f.crtyd[2] <= x1, (ref, f.crtyd, window)


@needs_kicad
def test_j4_pads(board_text):
    """Ruling 79: J4's pads at (92.0, 146.0), in DGND, off the front face's order."""
    j4 = next(f for f in chk.read_board(board_text)["footprints"] if f.ref == "J4")
    cx = sum(p.x for p in j4.pads) / len(j4.pads)
    cy = sum(p.y for p in j4.pads) / len(j4.pads)
    assert (round(cx, 3), round(cy, 3)) == chk.J4_PAD_CENTRE
    assert chk.box_in_region(j4.crtyd, "DGND")
    assert "J4" not in chk.FRONT_ORDER


@needs_kicad
def test_rules_files_name_only_rev_b_parts_and_nets(built, contract):
    """The .kicad_pro and .kicad_dru carry rev B's rules, for any router that reads them
    (KiCadRoutingTools does): no net class pattern, net name or footprint of rev A's that
    rev B does not have, and no S-5 or N-16 exception for a package rev B does not use."""
    nets = set(contract["nets"])
    refs = {ref for pins in contract["nets"].values() for ref, *_ in pins}
    pro = json.loads((built / "breakout.kicad_pro").read_text())["net_settings"]
    patterns = [p["pattern"] for p in pro.get("netclass_patterns", [])]
    assert patterns and set(patterns) <= nets, sorted(set(patterns) - nets)[:10]
    dru = (built / "breakout.kicad_dru").read_text()
    named = set(re.findall(r"NetName == '([^']+)'", dru))
    assert named <= nets, sorted(named - nets)[:10]
    parts = set(re.findall(r"(?:memberOfFootprint|intersectsCourtyard)\('([^']+)'\)", dru))
    assert parts <= refs, sorted(parts - refs)
    # rev B's U4 is the ADP7182 in TSOT-23-5 (task 2): no pad 9, pads 0.35 mm apart
    assert "S-5 U4" not in dru and "memberOfFootprint('U4')" not in dru
    assert "MUX_OUT" not in dru and "HVSSOP-8 of U3 and U4" not in dru


@needs_kicad
def test_a_part_moved_across_a_barrier_fails(board_text, contract):
    # R123 is an NI-side pull-up (NI_5V). Put it in the DGND region.
    fails, _ = chk.run_checks(_move(board_text, "R123", 140.0, 60.0), contract)
    assert any(f.startswith("4:") and "R123" in f for f in fails), fails[:5]


@needs_kicad
def test_a_part_dropped_into_a_slot_fails(board_text, contract):
    # C6 is a DGND bypass capacitor. Put it on the NI line, over the slot.
    fails, _ = chk.run_checks(_move(board_text, "C6", chk.NI_X, 130.0), contract)
    assert any(f.startswith("5:") and "C6" in f and "slot" in f for f in fails), fails[:5]


@needs_kicad
def test_a_panel_connector_off_its_position_fails(board_text, contract):
    f = next(fp for fp in chk.read_board(board_text)["footprints"] if fp.ref == "J20")
    fails, _ = chk.run_checks(_move(board_text, "J20", f.x + 0.5, f.y), contract)
    assert any(x.startswith("3:") and "J20" in x for x in fails), fails[:5]


@needs_kicad
def test_a_missing_reference_fails(board_text, contract):
    renamed = board_text.replace('(property "Reference" "R5"', '(property "Reference" "R9999"', 1)
    fails, _ = chk.run_checks(renamed, contract)
    assert any("R5 is in the netlist and not on the board" in f for f in fails)
    assert any("R9999 is on the board and not in the netlist" in f for f in fails)


@needs_kicad
def test_a_fiducial_moved_fails(board_text, contract):
    x, y = chk.FIDUCIALS["FID2"]
    fails, _ = chk.run_checks(_move(board_text, "FID2", x + 0.5, y), contract)
    assert any(f.startswith("1:") and "FID2" in f for f in fails), fails[:5]


# Ruling 81: the board's eight mounting holes, each with a 3.6 mm keep-out.
HOLE_KEEPOUT_R = 3.6
_CRTYD_PT = re.compile(r'\((?:start|end|mid|center|xy)\s+(-?[\d.]+)\s+(-?[\d.]+)\)')


def _footprint_block(text: str, ref: str) -> str:
    prop = text.index(f'(property "Reference" "{ref}"')
    start = text.rindex("(footprint ", 0, prop)
    return chk._find_balanced(text, start)


def _courtyard_boxes(text: str) -> dict[str, tuple[float, float, float, float]]:
    """Each footprint's courtyard (F.CrtYd and B.CrtYd), as a board-frame bounding box:
    a superset of the courtyard, so a distance to it is never larger than the true one."""
    out = {}
    for child in chk._split_children(text.strip()):
        if chk._child_tag(child) != "footprint":
            continue
        kids = chk._split_children(child)
        ref = next(re.match(r'\(property\s+"Reference"\s+"([^"]*)"', k).group(1)
                   for k in kids if re.match(r'\(property\s+"Reference"', k))
        fx, fy, rot = chk._child_at(next(k for k in kids if chk._child_tag(k) == "at"))
        pts = []
        for k in kids:
            if not chk._child_tag(k).startswith("fp_") \
                    or not re.search(r'\(layer "[FB]\.CrtYd"\)', k):
                continue
            local = [(float(a), float(b)) for a, b in _CRTYD_PT.findall(k)]
            if chk._child_tag(k) == "fp_circle":
                (cx, cy), (ex, ey) = local[:2]
                r = ((ex - cx) ** 2 + (ey - cy) ** 2) ** 0.5
                local = [(cx - r, cy - r), (cx + r, cy - r), (cx - r, cy + r), (cx + r, cy + r)]
            pts += [chk.place_point(fx, fy, rot, x, y) for x, y in local]
        if pts:
            out[ref] = (min(p[0] for p in pts), min(p[1] for p in pts),
                        max(p[0] for p in pts), max(p[1] for p in pts))
    return out


def _dist_to_box(x, y, b) -> float:
    dx = max(b[0] - x, 0.0, x - b[2])
    dy = max(b[1] - y, 0.0, y - b[3])
    return (dx * dx + dy * dy) ** 0.5


@needs_kicad
def test_mounting_holes(board_text):
    board = chk.read_board(board_text)
    fps = {f.ref: f for f in board["footprints"]}
    zones = {z["name"]: z for z in board["zones"]}
    crtyd = _courtyard_boxes(board_text)
    holes = chk.MOUNTING_HOLES
    disc = {ref: (x - HOLE_KEEPOUT_R, y - HOLE_KEEPOUT_R, x + HOLE_KEEPOUT_R, y + HOLE_KEEPOUT_R)
            for ref, (x, y) in holes.items()}
    for ref, (x, y) in holes.items():
        assert ref in fps, f"{ref} is not on the board"
        f = fps[ref]
        assert abs(f.x - x) <= 0.01 and abs(f.y - y) <= 0.01, (ref, f.x, f.y)
        # one unplated 3.2 mm hole, no net
        assert [(p.kind, p.net) for p in f.pads] == [("np_thru_hole", None)], (ref, f.pads)
        block = _footprint_block(board_text, ref)
        assert re.findall(r"\(drill\s+([\d.]+)\)", block) == ["3.2"], ref
        assert "board_only" in f.attr, ref
        # its keep-out: no tracks, vias or pours on all four copper layers, covering the
        # 3.6 mm disc
        z = zones.get(f"mh_{ref}")
        assert z is not None, f"no rule area mh_{ref}"
        assert set(chk.COPPER_LAYERS) <= z["layers"], (ref, z["layers"])
        k = z["keepout"] or {}
        assert all(k.get(w) == "not_allowed" for w in ("tracks", "vias", "copperpour")), (ref, k)
        pts = z["pts"]
        assert len(pts) >= 16, (ref, len(pts))
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            # every edge of the outline is at least the radius from the centre
            ex, ey = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, ((x - x1) * ex + (y - y1) * ey) / (ex * ex + ey * ey)))
            d = ((x1 + t * ex - x) ** 2 + (y1 + t * ey - y) ** 2) ** 0.5
            assert HOLE_KEEPOUT_R - 1e-3 <= d <= HOLE_KEEPOUT_R + 0.05, (ref, d)
        assert chk.point_in_poly(x, y, pts), ref
        # no courtyard within the radius of the centre (other holes' own included)
        near = {r: round(_dist_to_box(x, y, b), 3) for r, b in crtyd.items()
                if r != ref and _dist_to_box(x, y, b) < HOLE_KEEPOUT_R}
        assert not near, (ref, near)
        # not in the NI or Intan island, and not under the IO Board
        for dom in ("NI", "INTAN"):
            assert not any(chk.boxes_overlap(disc[ref], r) for r in chk.REGIONS[dom]), (ref, dom)
        assert not chk.boxes_overlap(disc[ref], chk.IO_BOARD_OUTLINE), ref


@needs_kicad
def test_a_hole_without_its_keepout_fails(board_text, contract):
    start = board_text.index('(name "mh_H5")')
    renamed = board_text[:start] + '(name "not_a_hole")' + board_text[start + len('(name "mh_H5")'):]
    fails, _ = chk.run_checks(renamed, contract)
    assert any(f.startswith("6:") and "mh_H5" in f for f in fails), fails[:5]


@needs_kicad
def test_a_courtyard_inside_a_hole_keepout_fails(board_text, contract):
    # R5, a J3 series resistor, put 2 mm from H6's centre
    hx, hy = chk.MOUNTING_HOLES["H6"]
    fails, _ = chk.run_checks(_move(board_text, "R5", hx + 2.0, hy), contract)
    assert any(x.startswith("6: R5's courtyard is ") and "from mounting hole H6's centre, "
               "inside its 3.6 mm keep-out" in x for x in fails), fails[:5]


@needs_kicad
def test_an_enlarged_hole_keepout_fails(board_text, contract):
    # mh_H7's outline scaled 6 % about H7: its edges reach past 3.6 + 0.05 mm
    hx, hy = chk.MOUNTING_HOLES["H7"]
    name = board_text.index('(name "mh_H7")')
    start = board_text.rindex("(zone", 0, name)
    block = chk._find_balanced(board_text, start)

    def grow(m):
        x, y = float(m.group(1)), float(m.group(2))
        return f"(xy {hx + (x - hx) * 1.06:.6f} {hy + (y - hy) * 1.06:.6f})"
    grown = re.sub(r"\(xy (-?[\d.]+) (-?[\d.]+)\)", grow, block)
    fails, _ = chk.run_checks(board_text.replace(block, grown), contract)
    assert any(x.startswith("6: rule area mh_H7 reaches ") and "beyond its 3.6 mm radius" in x
               for x in fails), fails[:5]


@needs_kicad
def test_a_hole_moved_fails(board_text, contract):
    hx, hy = chk.MOUNTING_HOLES["H7"]
    fails, _ = chk.run_checks(_move(board_text, "H7", hx + 0.5, hy), contract)
    assert any(f.startswith("1:") and "H7" in f for f in fails), fails[:5]


# ---- check 8: repeated, ordered groups and input chains, in 2-D (rulings 110 and 111) --------
def test_order_crossings_counts_reversed_pairs():
    rows = [("A", 0.0, 10.0), ("B", 1.0, 11.0), ("C", 2.0, 12.0)]
    assert chk.order_crossings(rows) == []
    assert chk.order_crossings([("A", 0.0, 10.0), ("B", 1.0, 12.0), ("C", 2.0, 11.0)]) == [
        ("B", "C")]
    # a part level with another (the same place along the axis) is no crossing
    assert chk.order_crossings([("A", 1.0, 12.0), ("B", 1.0, 11.0)]) == []


def test_ordered_groups_are_declared_once_with_one_footprint(contract):
    for name, g in chk.ORDERED_GROUPS.items():
        assert len(set(g["parts"])) == len(g["parts"]), name
        assert set(g["parts"]) <= set(contract["component_values"]), name
        assert set(g["served"]) <= set(contract["component_values"]), name
        assert g["axis"] in ("x", "y"), name


def test_segments_cross():
    assert chk.segments_cross((0, 0), (2, 2), (0, 2), (2, 0))
    assert not chk.segments_cross((0, 0), (1, 0), (0, 1), (1, 1))       # parallel
    assert not chk.segments_cross((0, 0), (1, 1), (1, 1), (2, 0))       # a shared end point
    assert chk.segments_cross((0, 0), (2, 0), (1, 0), (1, 1))           # one ends on the other
    assert not chk.segments_cross((0, 0), (1, 0), (2, 0), (3, 0))       # collinear, apart
    assert chk.polyline_crossings({"a": [(0, 0), (1, 1), (2, 0)],
                                   "b": [(0, 1.5), (2, 1.5)]}) == []
    assert chk.polyline_crossings({"a": [(0, 0), (1, 2), (2, 0)],
                                   "b": [(0, 1.5), (2, 1.5)]}) == [("a", "b")]


def test_input_chains_name_declared_groups():
    for name, ch in chk.INPUT_CHAINS.items():
        assert ch["stages"] and set(ch["stages"]) <= set(chk.ORDERED_GROUPS), name
        for st in ch["stages"]:
            assert chk.ORDERED_GROUPS[st]["served"] == ch["served"], (name, st)


@needs_kicad
def test_ordered_groups_stand_in_the_order_they_serve(board_text, contract):
    """Every ORDERED_GROUP on the fresh board: each part serves one pin, and no two parts'
    straight segments to their pins cross; no two inputs' chains cross (check 8)."""
    fails, report = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("8:")], fails
    assert report["ordered_groups"] == {name: 0 for name in chk.ORDERED_GROUPS}
    assert report["input_chains"] == {name: 0 for name in chk.INPUT_CHAINS}
    assert report["event_links"] == {name: 0 for name in chk.EVENT_LINKS}


@needs_kicad
def test_two_optocouplers_swapped_cross_the_event_links(board_text, contract):
    """The negative control for ruling 117: U56 and U57 swapped (each moved to the other's
    origin) put U8's two output halves on the wrong optocouplers again, and check 8 names
    the crossing links, each one of U8's."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    a, b = fps["U56"], fps["U57"]
    text = _move(_move(board_text, "U56", b.x, b.y), "U57", a.x, a.y)
    fails, report = chk.run_checks(text, contract)
    name = "pair outputs to LED pins"
    got = [f for f in fails if f.startswith(f"8: {name}:")]
    assert got and all("(U8." in f for f in got), got[:5]
    assert report["event_links"][name] > 0


@needs_kicad
def test_a_diode_moved_in_y_alone_fails(board_text, contract):
    """The negative control the 1-D check missed (ruling 111): one of U6's clamp diodes moved
    12 mm north, its x unchanged, keeps the group's order along x (order_crossings finds
    nothing), and its input's chain now crosses its neighbours'."""
    board = chk.read_board(board_text)
    fps = {f.ref: f for f in board["footprints"]}
    g = chk.ORDERED_GROUPS["clamp diodes"]
    u6 = {p.net for p in fps["U6"].pads}
    mine = sorted((r for r in g["parts"] if any(p.net in u6 for p in fps[r].pads)),
                  key=lambda r: fps[r].x)
    d = mine[len(mine) // 2]
    text = _move(board_text, d, fps[d].x, fps[d].y - 12.0)
    pin_x = {p.net: p.x for u in g["served"] for p in fps[u].pads}
    moved = {f.ref: f for f in chk.read_board(text)["footprints"]}
    rows = [(r, moved[r].x, next(pin_x[p.net] for p in moved[r].pads if p.net in pin_x
                                 and p.net not in chk.SEED_DOMAIN)) for r in g["parts"]]
    assert chk.order_crossings(rows) == []                    # the 1-D order holds
    fails, report = chk.run_checks(text, contract)
    net = next(p.net for p in fps[d].pads if p.net in pin_x and p.net not in chk.SEED_DOMAIN)
    assert any(f.startswith("8: input clamps:") and net in f for f in fails), fails[:10]
    assert report["input_chains"]["input clamps"] > 0


@needs_kicad
def test_two_clamp_parts_swapped_fail(board_text, contract):
    """The negative control: two series resistors of the clamp row swapped (each moved to the
    other's origin), two clamp diodes, and two pulldowns, are each seen as a crossing, naming
    both parts; every other group is untouched."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    for group in ("clamp series resistors", "clamp diodes", "clamp pulldowns"):
        parts = sorted(chk.ORDERED_GROUPS[group]["parts"], key=lambda r: fps[r].x)
        a, b = parts[0], parts[-1]
        text = _move(_move(board_text, a, fps[b].x, fps[b].y), b, fps[a].x, fps[a].y)
        fails, report = chk.run_checks(text, contract)
        got = [f for f in fails if f.startswith(f"8: {group}:")]
        assert any(a in f and b in f for f in got), (group, fails[:10])
        assert report["ordered_groups"][group] > 0
        assert all(report["ordered_groups"][n] == 0 for n in chk.ORDERED_GROUPS if n != group)
