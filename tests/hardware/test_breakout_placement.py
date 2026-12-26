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
import os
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
    """The board text with one footprint's own `(at ...)` rewritten, its rotation kept."""
    prop = text.index(f'(property "Reference" "{ref}"')
    start = text.rindex("(footprint ", 0, prop)
    head = text[start:prop]
    rot = re.search(r"\(at [-\d.]+ [-\d.]+((?: [-\d.]+)?)\)", head).group(1)
    moved, n = re.subn(r"\(at [^)]*\)", f"(at {x} {y}{rot})", head, count=1)
    assert n == 1
    return text[:start] + moved + text[prop:]


# ---- the geometry: floorplan.md §S.1, rulings 163 to 179 --------------------------------------
def test_outline_is_four_sided():
    """S-2 rev B fiber (ruling 164 (d), (f)): 320 x 240, four connector sides."""
    assert (chk.BOARD_W, chk.BOARD_H) == (320.0, 240.0)
    assert {s: (a, c) for s, (a, c, _n) in chk.SIDES.items()} == {
        "rack": ("y", 0.0), "rack-end": ("x", 320.0), "booth": ("y", 240.0), "pi": ("x", 0.0)}


def test_regions_are_rev_b_fiber():
    assert chk.SPLIT_X == 232.0                                             # ruling 165
    assert chk.REGIONS["NI"] == [(145.0, 0.0, 213.0, 90.0)]
    assert chk.REGIONS["INTAN"] == [(232.0, 0.0, 286.5, 70.0)]
    assert chk.CORRIDOR_Y == (74.0, 126.0)                                  # ruling 166 (b)
    assert chk.IO_BOARD_OUTLINE == (0.0, 0.0, 90.0, 160.0)                  # ruling 168 (a)
    assert chk.STRADDLER_LINE["U62"] == ("y", 90.0)
    assert {chk.STRADDLER_LINE[r] for r in ("U65", "U63", "C162", "U2")} == {("x", 232.0)}
    assert chk.SLOTTED_LINES == [("x", 145.0), ("x", 232.0), ("y", 90.0)]
    # every point of the board is in exactly one region
    for x in range(0, 321, 4):
        for y in range(0, 241, 4):
            got = chk.region_of_point(x + 0.3, y + 0.3)
            assert len(got) == 1 or x + 0.3 > 320 or y + 0.3 > 240, (x, y, got)


def test_io_board_over_dgnd_only_geometry():
    assert chk.box_in_region(chk.IO_BOARD_OUTLINE, "DGND")
    for dom in ("AGND", "NI", "INTAN"):
        for r in chk.REGIONS[dom]:
            assert not chk.boxes_overlap(chk.IO_BOARD_OUTLINE, r), (dom, r)


def test_sides_carry_what_the_floorplan_lists():
    """M-3 rev B fiber and §S.1: each side's panel parts, centres and layers, in order."""
    want = {
        "rack": [("J13", 13.7, "F"), ("J15", 31.7, "F"), ("J17", 49.7, "F"), ("J5", 67.7, "F"),
                 ("J3", 111.2, "B"), ("J45", 179.0, "B"), ("J59", 222.5, "F"),
                 ("J46", 241.4, "F"), ("J50", 259.4, "F"), ("J43", 277.4, "F")],
        "rack-end": [("J36", 36.0, "B"), ("J58", 79.5, "F"), ("J2", 123.0, "B"),
                     ("J19", 190.7, "F")],
        "booth": [("U94", 10.5, "F"), ("U95", 26.8, "F"), ("U100", 43.1, "F"),
                  ("U96", 59.4, "F"), ("U97", 75.7, "F"), ("U101", 92.0, "F"),
                  ("U92", 108.3, "F"), ("U93", 124.6, "F"), ("U85", 140.9, "F"),
                  ("U113", 157.2, "F"), ("U114", 173.5, "F"), ("U109", 189.41, "F"),
                  ("U110", 199.57, "F"), ("U111", 213.73, "F"), ("U112", 223.89, "F")],
    }
    got = {}
    for ref, (side, c, layer) in chk.PANEL.items():
        got.setdefault(side, []).append((ref, c, layer))
    assert {s: sorted(v, key=lambda r: r[1]) for s, v in got.items()} == want
    assert chk.SIDE_ORDERS["rack"] == [r for r, _c, lay in want["rack"] if lay == "F"]
    assert chk.SIDE_ORDERS["rack-bottom"] == ["J3", "J45"]
    assert chk.SIDE_ORDERS["rack-end"] == [r for r, *_ in want["rack-end"]]
    assert chk.SIDE_ORDERS["booth"] == [r for r, *_ in want["booth"]]
    assert chk.BNC_GROUPS == [["J13", "J15", "J17", "J5"], ["J59", "J46", "J50", "J43"], ["J58"]]
    assert chk.IO_BOARD_PORTS == {"microSD": 38.75, "USB-C": 52.0, "USB3": 67.0,
                                  "Ethernet": 86.0, "HDMI1": 112.0, "HDMI0": 137.0}
    assert chk.J4_PAD_CENTRE == (30.0, 196.0)


def test_booth_side_is_fiber_only(contract):
    """M-3 rev B fiber (ruling 163): the booth carries the eleven ST positions and the four
    Versatile Link positions, and no copper-cable connector."""
    booth = [r for r, (s, *_r) in chk.PANEL.items() if s == "booth"]
    values = contract["component_values"]
    st = [r for r in booth if values[r] in ("HFBR-1414TZ", "HFBR-2412TZ")]
    vl = [r for r in booth if re.fullmatch(r"AFBR-[12]6\d\dZ", values[r])]
    assert len(st) == 11 and len(vl) == 4 and len(booth) == 15, {r: values[r] for r in booth}
    assert not any(r.startswith("J") for r in booth)


def test_side_domain_sequences():
    """R163 (b): each side, read 0.5 mm inside its edge with the bands dropped, crosses its
    grounds in the ruled order, changing at the ruled places."""
    for side, want in chk.SIDE_SEQUENCES.items():
        runs = chk.side_runs(side)
        assert [d for d, *_ in runs] == want, (side, runs)
    rack = chk.side_runs("rack")
    # the changes at 145, 213, 232 and 286.5, each inside its band
    for (d0, _a, end), (d1, start, _b), at in zip(rack, rack[1:], (145.0, 213.0, 232.0, 286.5)):
        assert end < at < start and start - end <= chk.BAND_MM + 0.2, (d0, d1, end, start)


def test_side_domain_sequences_control():
    """The control: the Intan island widened to x = 320 ends the rack in INTAN, and fails."""
    regions = dict(chk.REGIONS)
    regions["INTAN"] = [(232.0, 0.0, 320.0, 70.0)]
    got = [d for d, *_ in chk.side_runs("rack", regions)]
    assert got == ["DGND", "NI", "DGND", "INTAN"]
    assert got != chk.SIDE_SEQUENCES["rack"]


def test_io_board_ports_face_the_pi_side():
    """Ruling 168 (a): the port edge is the Pi edge, x = 0; every port inside the outline's
    span, in order, and the Pi side all DGND; the 40-pin header's run faces J7 (M-17)."""
    x0, y0, x1, y1 = chk.IO_BOARD_OUTLINE
    assert x0 == chk.SIDES["pi"][1] == 0.0
    ys = list(chk.IO_BOARD_PORTS.values())
    assert ys == sorted(ys) and all(y0 < y < y1 for y in ys)
    assert [d for d, *_ in chk.side_runs("pi")] == ["DGND"]
    assert all(y1 < y < chk.BOARD_H for y in chk.PI_PANEL_PARTS.values())


def test_h1_h2_keepouts_declared():
    """Ruling 168 (b), (c): H1 and H2, and the port-edge row, each get ruling 81's keep-out."""
    assert chk.IO_BOARD_HOLES == {"H1": (77.0, 27.5), "H2": (77.0, 149.0)}
    assert chk.IO_EDGE_POINTS == {"io_edge_1": (8.0, 27.5), "io_edge_2": (8.0, 149.0)}
    assert {"mh_H1", "mh_H2", "io_edge_1", "io_edge_2"} <= set(chk.KEEPOUT_DISCS)


def test_mounting_holes_and_fiducials_are_rev_b_fiber():
    assert chk.MOUNTING_HOLES == {                              # ruling 173 (b)
        "H3": (95.0, 22.0), "H4": (210.0, 108.0), "H5": (296.0, 232.0), "H6": (8.0, 214.0),
        "H7": (120.0, 120.0), "H8": (180.0, 130.0), "H9": (222.0, 182.0), "H10": (150.0, 205.0)}
    assert chk.FIDUCIALS == {"FID1": (5.0, 100.0), "FID2": (135.0, 21.0),  # rulings 173 (c), 179 (g)
                             "FID3": (310.0, 237.0)}
    for h, xy in chk.MOUNTING_HOLES.items():
        assert chk.region_of_point(*xy) == ({"AGND"} if h == "H5" else {"DGND"}), h
    assert chk.region_of_point(*chk.FIDUCIALS["FID2"]) == {"DGND"}
    assert chk.region_of_point(*chk.FIDUCIALS["FID3"]) == {"AGND"}


def test_converters_are_declared_across_the_split():
    """Ruling 179 (b), (c): each DAC81404's bottom row on DGND, the rest on AGND; the PCM1808's
    pins 1-3 and 12-14 on AGND. The digital pins on the AGND side are declared, and their nets
    are crossings."""
    for u in ("U80", "U81", "U116"):
        m = chk.STRADDLERS[u]
        assert {p for p, s in m.items() if s == "DGND"} == {str(p) for p in range(9, 17)}
        for p in ("30", "31", "32"):
            assert (u, p) in chk.FOREIGN_SEED_PADS
    m = chk.STRADDLERS["U82"]
    assert {p for p, s in m.items() if s == "AGND"} == {"1", "2", "3", "12", "13", "14"}
    assert ("U82", "12") in chk.FOREIGN_SEED_PADS
    assert {"DAC_FAULT", "DAC_RST_N", "AADC_FMT"} <= set(chk.EXPECTED_CROSSINGS)


def test_declarations_close_the_derivation(contract, monkeypatch):
    """Carry 2: without J59's and U54's declarations, the derivation leaves exactly those two
    with rails of two domains; with them, nothing is undeclared or undecided, J45 stays NI, and
    the crossings are EXPECTED_CROSSINGS exactly."""
    d = chk.derive_domains(contract)
    assert d["undeclared_multi"] == [] and d["undecided"] == []
    assert d["home"]["J45"] == "NI"
    assert d["crossing"] == set(chk.EXPECTED_CROSSINGS)
    for r in ("R213", "R214", "R218", "R219"):
        assert r not in chk.DECLARED_HOME
    for r in ("J59", "U54"):
        monkeypatch.delitem(chk.DECLARED_HOME, r)
    assert chk.derive_domains(contract)["undeclared_multi"] == ["J59", "U54"]


def test_crossing_parts_sides_are_ruled(contract):
    """Ruling 175 (e) and carry 4: the small parts that decide a crossing are on their ruled
    sides; R221, R222 (beside J2) and R274, R275 (on AO_GND_TPC, ruling 167) are AGND."""
    home = chk.derive_domains(contract)["home"]
    for r in ("F4", "F6", "D44", "D51", "D52", "R308", "C9", "R223"):
        assert home[r] == "DGND", r
    for r in ("F1", "R118", "TP22", "C120", "C210", "C211", "R221", "R222", "R274", "R275"):
        assert home[r] == "AGND", r


# Task 9: the two-edge board's literals (rev B, task 6) may not survive the four-sided one.
# Extend the list, not the test.
TWO_EDGE_GREP_FILES = [
    REPO / "hardware" / "gen" / "check_breakout_placement.py",
    REPO / "hardware" / "gen" / "gen_breakout_pcb.py",
    REPO / "hardware" / "gen" / "judge_layout.py",
    *sorted((REPO / "hardware" / "gen" / "route" / "stages").glob("*.py")),
]
TWO_EDGE_LITERALS = [
    r"(?<![\d.])425\.0(?!\d)", r"BOARD_H\s*=\s*180\b", r"425\.0\s*,\s*180\.0",
    r"SPLIT_X\s*=\s*172\b", r"CORRIDOR_Y\s*=\s*\(\s*16\.0\s*,\s*70\.0\s*\)",
    r"IO_BOARD_OUTLINE\s*=\s*\(\s*0\.0\s*,\s*0\.0\s*,\s*160\.0\s*,\s*90\.0\s*\)",
    r"\(\s*27\.5\s*,\s*77\.0\s*\)", r"\(\s*149\.0\s*,\s*77\.0\s*\)",
    r"LOCKUP_AT\s*=\s*\(\s*412\.0\s*,\s*104\.0\s*\)",
    # rev B's MOUNTING_HOLES (ruling 81)
    *[re.escape(f"({x}, {y})") for x, y in (
        (200.0, 26.0), (419.0, 26.0), (419.0, 174.0), (300.0, 92.0), (285.0, 174.0),
        (105.5, 150.0), (215.0, 92.0), (84.0, 166.0))],
]


def test_no_two_edge_geometry_left():
    found = []
    for path in TWO_EDGE_GREP_FILES:
        for n, line in enumerate(path.read_text().splitlines(), 1):
            for pat in TWO_EDGE_LITERALS:
                if re.search(pat, line):
                    found.append(f"{path.name}:{n}: {line.strip()}")
    assert not found, "\n".join(found)


# Controller ruling R2 (2026-12-07): task 6 greps these two; task 7 adds judge_layout.py and
# task 11 hardware/gen/route/stages/*.py. Extend the list, not the test.
REV_A_GREP_FILES = TWO_EDGE_GREP_FILES
REV_A_LITERALS = [
    # rev A's 430 x 240 (Task 9: 240.0 alone is rev B fiber's BOARD_H)
    r"(?<![\d.])430\.0(?!\d)", r"430\.0\s*,\s*240\.0",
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


# Rev B fiber: the eye channels' inverting legs and the two misc dividers' shield legs remain;
# the AMB, ACC, JOY and MISC1 BNC shield legs left with their BNCs (the ACCES and hub inputs).
SHIELD_LEGS = [f"A_EYE_{c}_INN" for c in ("LX", "LY", "RX", "RY", "LP", "RP")] + \
    [f"A_MISC{n}_SHLD_{s}" for n in (2, 3) for s in ("MID", "DIV")]


def test_shield_legs_are_analog(contract):
    """Task 7: the shield-leg nets are in the ANALOG class (N-7), for the router and for
    DRC's 0.25 mm minimum, as the signal legs they pair with are."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import gen_breakout_pcb as gen
    assert set(SHIELD_LEGS) == {n for n in contract["nets"] if "_SHLD_" in n or n.endswith("_INN")}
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
    """The committed board. Until Task 14 commits the four-sided routed board, the committed
    file is rev B's two-edge board, which no four-sided check can pass: these tests skip."""
    text = (HW / "breakout.kicad_pcb").read_text()
    edges = chk.read_board(text)["edges"]
    if not any(chk.bbox(e) == (0.0, 0.0, chk.BOARD_W, chk.BOARD_H) for e in edges):
        pytest.skip("Task 14 commits the routed board")
    return text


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
    fails, _ = chk.run_checks(_move(committed_text, "R123", 140.0, 60.0), contract,
                              dru_text=(HW / "breakout.kicad_dru").read_text())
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
    """Ruling 143 (task 13): check 6 refuses a reference text inside a
    mounting hole's MOUNTING_KEEPOUT_R_MM. Whichever text is nearest a hole on the committed
    board, by the check's own box, passes, and fails brought just inside the radius (task 11d:
    it was C4's and U60's by name, and the four-sided board put others near the holes)."""
    texts = chk.reference_texts(committed_text)
    near = min((chk.dist_to_box(hx, hy, box), r, h)
               for h, (hx, hy) in {**chk.MOUNTING_HOLES, **chk.IO_BOARD_HOLES}.items()
               for r, box in texts.items() if r != h)
    dist, ref, hole = near
    assert chk.MOUNTING_KEEPOUT_R_MM <= dist < 4.0, near

    def moved_text(text, ref, dx, dy):
        i = text.index(f'(property "Reference" "{ref}"')
        m = re.compile(r'\(at (-?[\d.]+) (-?[\d.]+)').search(text, i)
        x, y = float(m.group(1)) + dx, float(m.group(2)) + dy
        return text[:m.start()] + f"(at {x:g} {y:g}" + text[m.end():]

    dru = (HW / "breakout.kicad_dru").read_text()
    # the nearest text, 0.05 mm inside the radius: the board's step toward the hole, turned into the
    # footprint's own frame (a reference's (at) is local)
    hx, hy = {**chk.MOUNTING_HOLES, **chk.IO_BOARD_HOLES}[hole]
    box = texts[ref]
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    k = (dist - chk.MOUNTING_KEEPOUT_R_MM + 0.05) / math.hypot(cx - hx, cy - hy)
    rot = next(f.rot for f in chk.read_board(committed_text)["footprints"] if f.ref == ref)
    ux = chk.place_point(0.0, 0.0, rot, 1.0, 0.0)
    uy = chk.place_point(0.0, 0.0, rot, 0.0, 1.0)
    bx, by = (hx - cx) * k, (hy - cy) * k
    lx, ly = bx * ux[0] + by * ux[1], bx * uy[0] + by * uy[1]
    moved = moved_text(committed_text, ref, lx, ly)
    nbox = chk.reference_texts(moved)[ref]
    assert chk.dist_to_box(hx, hy, nbox) < chk.MOUNTING_KEEPOUT_R_MM
    fails, _ = chk.run_checks(moved, contract, dru_text=dru)
    assert any(f.startswith(f"6: {ref}'s reference text") for f in fails), fails[:5]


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
    """No AGND-domain part's courtyard is under the CM5 IO Board (X-2 rev B fiber)."""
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
def test_leds_under_their_windows(board_text, contract):
    """Ruling 171: each status LED under its panel window, its long axis perpendicular to its
    edge, in its own domain's region."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    home = chk.derive_domains(contract)["home"]
    for ref, (x, y, window) in chk.PANEL_LEDS.items():
        f = fps[ref]
        assert (f.x, f.y) == (x, y), ref
        side, a, b = chk.LED_WINDOWS[window]
        lo = chk.along(side, f.crtyd[0], f.crtyd[1])
        hi = chk.along(side, f.crtyd[2], f.crtyd[3])
        assert a <= lo and hi <= b, (ref, f.crtyd, window)
        p1, p2 = sorted(f.pads, key=lambda p: p.num)
        # the two pads lie across the edge (long axis perpendicular to it)
        assert abs(chk.along(side, p1.x, p1.y) - chk.along(side, p2.x, p2.y)) < 1e-6, ref
        assert chk.box_in_region(f.crtyd, home[ref]), (ref, home[ref])


@needs_kicad
def test_j4_pads(board_text):
    """J4's pads at J4_PAD_CENTRE, in DGND, clear of the IO Board; wired to the Pi panel's
    button (§S.1)."""
    j4 = next(f for f in chk.read_board(board_text)["footprints"] if f.ref == "J4")
    cx = sum(p.x for p in j4.pads) / len(j4.pads)
    cy = sum(p.y for p in j4.pads) / len(j4.pads)
    assert (round(cx, 3), round(cy, 3)) == chk.J4_PAD_CENTRE
    assert chk.box_in_region(j4.crtyd, "DGND")
    assert not chk.boxes_overlap(j4.crtyd, chk.IO_BOARD_OUTLINE)
    assert "J4" not in chk.PANEL


@needs_kicad
def test_every_panel_connector_on_its_edge_datum(board_text, contract):
    """M-9 rev B fiber: every panel part on its edge datum and its panel position, facing out,
    on its layer, in order along its side (check 3 passes and counts them all)."""
    fails, report = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("3:")], fails
    assert report["panel_connectors"] == len(chk.PANEL)
    assert report["panel_worst_error_mm"] <= chk.PANEL_TOL_MM


@needs_kicad
@pytest.mark.parametrize("ref,dx,dy", [("J2", 0.0, 0.5), ("U92", 0.5, 0.0), ("J3", 0.0, 0.5),
                                       ("U110", 0.0, -0.5)])
def test_a_panel_connector_off_its_position_fails(board_text, contract, ref, dx, dy):
    """The controls: an underside MDR68 on the rack-end moved along its edge, an ST port
    along the booth, J3 off the rack's datum, a Versatile Link pulled in from the booth."""
    f = next(fp for fp in chk.read_board(board_text)["footprints"] if fp.ref == ref)
    fails, _ = chk.run_checks(_move(board_text, ref, f.x + dx, f.y + dy), contract)
    assert any(x.startswith("3:") and ref in x for x in fails), fails[:5]


@needs_kicad
def test_rack_rows_through_holes_clear(board_text, contract):
    """Ruling 164 (a): the rack's two rows share the edge, J3 and J45 underneath: no through-hole
    pad of a part on one side is in a courtyard on the other side."""
    fails, _ = chk.run_checks(board_text, contract)
    assert not [f for f in fails if "on the other side" in f], fails


@needs_kicad
def test_rack_rows_through_holes_clear_control(board_text, contract):
    """The control: J3, an underside MDR68, moved 5 mm toward J5: the two parts' drilled pads
    and courtyards meet across the board (J5's shell pegs in J3's courtyard, on the fiber
    board's spacing), and J3 leaves its panel position."""
    f = next(fp for fp in chk.read_board(board_text)["footprints"] if fp.ref == "J3")
    fails, _ = chk.run_checks(_move(board_text, "J3", f.x - 5.0, f.y), contract)
    assert any(x.startswith(("3: J3's through-hole pads", "3: J5's through-hole pads"))
               and ("J5's courtyard" in x or "J3's courtyard" in x)
               for x in fails), [x for x in fails if x.startswith("3:")][:5]
    assert any(x.startswith("3: J3 is centred at") for x in fails)


@needs_kicad
def test_underside_parts_are_on_b(board_text):
    """Ruling 164 (a), M-7: the four MDR68s on the underside, and nothing else."""
    back = sorted(f.ref for f in chk.read_board(board_text)["footprints"] if f.layer == "B.Cu")
    assert back == sorted(r for r, (_s, _c, lay) in chk.PANEL.items() if lay == "B") \
        == ["J2", "J3", "J36", "J45"]
    assert '(layer "B.Cu")' in _footprint_block(board_text, "J3")


@needs_kicad
def test_h1_h2_keepouts(board_text, contract):
    """Ruling 168 (b), (c): H1's, H2's and the port-edge row's keep-outs on the board, covering
    the 3.6 mm disc on every copper layer, with no courtyard in them."""
    board = chk.read_board(board_text)
    zones = {z["name"]: z for z in board["zones"]}
    for name in ("mh_H1", "mh_H2", "io_edge_1", "io_edge_2"):
        x, y = chk.KEEPOUT_DISCS[name]
        z = zones[name]
        assert set(chk.COPPER_LAYERS) <= z["layers"], name
        assert chk.point_in_poly(x, y, z["pts"]), name
        assert all(chk.seg_dist(x, y, a, b) >= chk.MOUNTING_KEEPOUT_R_MM - 1e-3
                   for a, b in zip(z["pts"], z["pts"][1:] + z["pts"][:1])), name
    fails, _ = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("6:")], fails


@needs_kicad
def test_h1_keepout_control(board_text, contract):
    """The control: mh_H1 renamed away fails check 6 by name."""
    i = board_text.index('(name "mh_H1")')
    bad = board_text[:i] + '(name "not_h1")' + board_text[i + len('(name "mh_H1")'):]
    fails, _ = chk.run_checks(bad, contract)
    assert "6: no rule area mh_H1 for mounting hole H1 (M-16, ruling 168)" in fails, fails[:5]


def _barcode_in_agnd(fps: dict) -> list:
    """Every pad on a BARCODE net, and every non-straddling part with one, that stands in
    AGND on the board as placed."""
    out = []
    for f in fps.values():
        pads = [p for p in f.pads if (p.net or "").startswith("BARCODE")]
        out += [(f.ref, p.num) for p in pads if "AGND" in chk.region_of_point(p.x, p.y)]
        if pads and f.ref not in chk.STRADDLERS and "AGND" in chk.region_of_point(f.x, f.y):
            out.append((f.ref, "origin"))
    return out


@needs_kicad
def test_acc_barcode_body_home(board_text):
    """K-2 (ruling 176): J59, the barcode's and the accelerometer's camera-PC body, stands
    wholly in the DGND strip, and no barcode-family pad or part stands in AGND, read from the
    board's positions."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert all(chk.box_in_region(p.box, "DGND") for p in fps["J59"].pads)
    assert 213.0 < fps["J59"].crtyd[0] and fps["J59"].crtyd[2] < chk.SPLIT_X
    assert _barcode_in_agnd(fps) == []


@needs_kicad
def test_acc_barcode_body_home_control(board_text):
    """The control: R279, on BARCODE_CAM, moved into the AGND column is caught."""
    fps = {f.ref: f for f in chk.read_board(_move(board_text, "R279", 300.0, 120.0))
           ["footprints"]}
    assert ("R279", "origin") in _barcode_in_agnd(fps)


# Ruling 179 (m), (b): each converter supply pin and the 100 nF that decouples it, on its own
# rail and returning to the pin's own ground (the ground pin beside it), its rail pad within
# DECOUPLE_MM of the pin. pin -> the ground its decoupler must return to.
SUPPLY_PIN_GROUND = {
    **{(u, p): "DGND" for u in ("U80", "U81", "U116") for p in ("15", "16")},   # IOVDD, pin 14
    **{(u, "30"): "AGND" for u in ("U80", "U81", "U116")},       # DVDD, pin 29 (fix round 2)
    ("U82", "3"): "AGND", ("U82", "4"): "DGND",                  # VCC (pin 2), VDD (pin 5)
}
DECOUPLE_MM = 3.0


def _hundred_nf(contract: dict) -> set[str]:
    return {r for r, v in contract["component_values"].items()
            if r.startswith("C") and v.startswith("100nF")}


def _decoupling_misses(fps: dict, hundred: set[str]) -> list:
    out = []
    for (u, num), gnd in SUPPLY_PIN_GROUND.items():
        pin = next(p for p in fps[u].pads if p.num == num)
        d = min((math.hypot(q.x - pin.x, q.y - pin.y) for r in hundred for q in fps[r].pads
                 if q.net == pin.net and {x.net for x in fps[r].pads} == {pin.net, gnd}),
                default=math.inf)
        if d > DECOUPLE_MM:
            out.append((u, num, pin.net, round(d, 2)))
    return out


def test_every_converter_supply_pin_is_decoupled(board_text, contract):
    """Rulings 179 (b), (m): each DAC81404's IOVDD (15, 16) and DVDD (30), and the PCM1808's
    VCC (3) and VDD (4), have a 100 nF on their own rail, returning to the pin's own ground,
    within 3 mm, pad to pad."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert _decoupling_misses(fps, _hundred_nf(contract)) == []


def test_every_converter_supply_pin_is_decoupled_control(board_text, contract):
    """The controls: U80's IOVDD cap and U82's VDD cap moved 20 mm away are each caught; and
    U80's DVDD cap, left in place but returned to DGND (as it was before fix round 2), is
    caught, since its loop would close through NT1."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    hundred = _hundred_nf(contract)
    text = board_text
    for u, num in (("U80", "15"), ("U82", "4")):
        pin = next(p for p in fps[u].pads if p.num == num)
        cap = min((fps[r] for r in hundred if any(q.net == pin.net for q in fps[r].pads)),
                  key=lambda f: math.hypot(f.x - pin.x, f.y - pin.y))
        text = _move(text, cap.ref, cap.x - 20.0, cap.y)
    misses = _decoupling_misses({f.ref: f for f in chk.read_board(text)["footprints"]}, hundred)
    assert {(u, n) for u, n, *_ in misses} >= {("U80", "15"), ("U82", "4")}, misses
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    for q in fps["C192"].pads:
        if q.net == "AGND":
            q.net = "DGND"
    assert ("U80", "30") in {(u, n) for u, n, *_ in _decoupling_misses(fps, hundred)}


def test_k35_decouplers_within_5mm_of_both_pins(board_text, contract):
    """K-35 at placement (task 10 fix round 1): each optocoupler supply pair (the ACSL-6400's
    10/9 and 15/16, the ACSL-6420's 12/9, ruling 136) has its own capacitor on that rail and
    ground with both pads within 5.0 mm of the pins, pad centre to pin centre, so routing
    cannot be handed a pair it has to rule by name. run_checks carries it as check 9."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    pairs = chk.k35_pairs(contract["component_values"])
    assert len(pairs) == 13 and ("U65", "12", "9") in pairs, pairs        # six 6400s, one 6420
    assert chk.k35_misses(fps, contract["component_values"]) == []
    fails, _ = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("9:")], fails


def test_k35_decouplers_control(board_text, contract):
    """The controls: C131 back where pass 3 put it (6.09 / 6.21 mm from U60's pins 15 / 16) and
    C142 back at (236.75, 19.25) (pad 2 8.0 mm from U65's pin 9) are each caught, by the check
    and by run_checks; and C142 slid 0.6 mm toward the rack edge from a spot with pad 2 at
    4.7 mm is caught at 5.3, so the limit is 5.0 and not a looser one."""
    vals = contract["component_values"]
    text = _move(_move(board_text, "C131", 153.0, 9.5), "C142", 236.75, 19.25)
    fps = {f.ref: f for f in chk.read_board(text)["footprints"]}
    misses = chk.k35_misses(fps, vals)
    assert {(u, v) for u, v, *_ in misses} == {("U60", "15"), ("U65", "12")}, misses
    fails, _ = chk.run_checks(text, contract)
    assert [f for f in fails if f.startswith("9:")] and any("U65 pins 12/9" in f for f in fails), fails
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    pin9 = next(p for p in fps["U65"].pads if p.num == "9")
    c142 = fps["C142"]
    gnd = next(q for q in c142.pads if q.net == pin9.net)
    for d, caught in ((4.7, False), (5.3, True)):
        # C142 slid along y until its ground pad is d mm from pin 9, toward the rack edge
        dy = math.sqrt(d * d - (gnd.x - pin9.x) ** 2)
        t = _move(board_text, "C142", c142.x, round(c142.y + (pin9.y - dy - gnd.y), 4))
        got = chk.k35_misses({g.ref: g for g in chk.read_board(t)["footprints"]}, vals)
        assert [(u, v, g) for u, v, g, *_ in got] == ([("U65", "12", "9")] if caught else []), (d, got)


def test_straddler_pins_have_room_to_escape(built, board_text):
    """Check 11 (task 11, 2026-12-20): every straddler SMD pin can be left from its outer end
    by one minimum track at its net's clearance (N-13's 0.6 mm for a panel-side net), so no
    anchored part walls a pin in, as C131 did U60 pin 14 at (150.45, 13.5). With C131 at
    (150.45, 12.7) it is 0.625 mm clear of a track along pin 14's line."""
    dru = (built / "breakout.kicad_dru").read_text()
    n13 = chk.n13_nets(dru)
    assert "EVT_STROBE_NI" in n13 and "NI_5V" not in n13, sorted(n13)[:5]
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert chk.escape_room_misses(fps, n13) == []
    fails, _ = chk.run_checks(board_text, json.loads((HW / "netlist-contract.json").read_text()),
                              dru_text=dru)
    assert not [f for f in fails if f.startswith("11:")], fails


def test_straddler_escape_control(built, board_text):
    """The control: C131 back at ruling 181 (i)'s (150.45, 13.5) walls in U60 pin 14
    (EVT_STROBE_NI, an N-13 net), its NI_5V pad 0.775 mm beyond the pin's outer end, and only
    that pin; run_checks names it. Without N-13 (0.2 mm clearance) the same spot leaves room,
    so the check reads the net's clearance and not a fixed distance."""
    dru = (built / "breakout.kicad_dru").read_text()
    text = _move(board_text, "C131", 150.45, 13.5)
    fps = {f.ref: f for f in chk.read_board(text)["footprints"]}
    got = chk.escape_room_misses(fps, chk.n13_nets(dru))
    assert [(p, q, g) for p, q, g, _n in got] == [("U60.14", "C131.1", 0.775)], got
    assert chk.escape_room_misses(fps, set()) == []
    fails, _ = chk.run_checks(text, json.loads((HW / "netlist-contract.json").read_text()),
                              dru_text=dru)
    assert [f for f in fails if f.startswith("11: U60.14")], fails


def test_escape_check_refuses_rules_without_n13(built):
    """Task 11 fix round 1: check 11 reads N-13's nets from the rules file, and with no rules
    text, or a rules text with no N-13 rule, it refuses rather than hold every pin to the
    board's 0.2 mm."""
    dru = (built / "breakout.kicad_dru").read_text()
    assert chk.n13_nets(dru)
    for bad in (None, "", dru.replace('(rule "N-13 panel-side nets', '(rule "renamed')):
        with pytest.raises(ValueError):
            chk.n13_nets(bad)


def _rotate(text: str, ref: str, x: float, y: float, rot: int) -> str:
    """The board text with one footprint's own `(at ...)` rewritten to (x, y, rot). read_board
    places the pads by the footprint's rotation, so the pads go with it; a pad's own angle is
    absolute (kicad_pcb.py, constraint 6), so each turns by as much, or its shape would not."""
    prop = text.index(f'(property "Reference" "{ref}"')
    start = text.rindex("(footprint ", 0, prop)
    end = text.find("(footprint ", prop)
    end = len(text) if end < 0 else end
    old = re.search(r"\(at [-\d.]+ [-\d.]+ ?([-\d.]*)\)", text[start:prop]).group(1)
    turn = rot - float(old or 0)
    moved, n = re.subn(r"\(at [^)]*\)", f"(at {x} {y} {rot})", text[start:prop], count=1)
    assert n == 1

    def pad(m):
        return f"{m.group(1)}{(float(m.group(2) or 0) + turn) % 360:g})"
    pads = re.sub(r'(\(pad "[^"]*" [^()]*\(at [-\d.]+ [-\d.]+ ?)([-\d.]*)\)',
                  lambda m: pad(m) if m.group(1).endswith(" ") else
                  f"{m.group(1)} {turn % 360:g})", text[prop:end])
    return text[:start] + moved + pads + text[end:]


def _owner_mm(fps: dict, contract: dict, cap: str, owner: str) -> float:
    """Check 10's measure (fix round 3): the farther of the capacitor's rail pads, each to its
    owner's supply pin on the same net."""
    return max(mm for _n, mm in chk.rail_pad_mm(fps, contract, cap, owner))


def _slide_until_caught(board_text, contract, cap, owner, limit):
    """Slide `cap` north, away from its owner below it, in 0.05 mm steps: (mm, check 10's
    misses) at the last step within `limit` and at the first past it."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    c = fps[cap]
    prev = None
    for dy in [k * 0.05 for k in range(1, 400)]:
        t = _move(board_text, cap, c.x, round(c.y - dy, 4))
        f = {g.ref: g for g in chk.read_board(t)["footprints"]}
        d = _owner_mm(f, contract, cap, owner)
        caught = [m for m in chk.decoupler_misses(f, contract, {cap: owner}) if m[0] == cap]
        if d > limit:
            return prev, (d, caught)
        prev = (d, caught)
    raise AssertionError(f"{cap} never passed {limit} mm")


def test_decouplers_bounded_at_placement(board_text, contract, built):
    """Ruling 181 (l) (task 10 fix rounds 2 and 3): each capacitor an IC or regulator owns on a
    supply pin has each rail pad (each pad not on a ground) within 5.0 mm of its owner's pin on
    that net (1 uF or less, or any of U2's, U62's and U63's, which close their switching loops),
    or 10.0 mm (bulk); the ST ports' 100 nF and C138 each within its own bound. A capacitor
    across two supply pins (U63's ISO_5V and ISO_5V_RTN) has both pads measured. run_checks
    carries it as check 10. The owner map is the generator's, committed beside the board, and
    the committed one is the fresh build's."""
    owners = json.loads((built / chk.OWNERS_PATH.name).read_text())
    assert json.loads(chk.OWNERS_PATH.read_text()) == owners
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert chk.decoupler_misses(fps, contract, owners) == []
    rails = dict(chk.rail_pad_mm(fps, contract, "C137", "U63"))
    assert set(rails) == {"ISO_5V", "ISO_5V_RTN"} and max(rails.values()) <= 5.0, rails
    assert _owner_mm(fps, contract, "C138", "U63") <= chk.DECOUPLE_EXEMPT["C138"][0]
    for c, o in (("C181", "U78"), ("C246", "U110"), ("C252", "U112"), ("C15", "U3"),
                 ("C10", "U2"), ("C16", "U2"), ("C236", "U104")):
        assert owners[c] == o and _owner_mm(fps, contract, c, o) <= 5.0, c
    assert owners["C235"] == "U104" and _owner_mm(fps, contract, "C235", "U104") <= 10.0
    assert set(chk.DECOUPLE_EXEMPT) == {"C226", "C227", "C228", "C229", "C230", "C231", "C254",
                                        "C138"}
    fails, report = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("10:")], fails
    assert report["decouplers_bounded"] == len(owners)


def test_u55_needs_a_capacitor_of_its_own(board_text, contract):
    """G-12, ruling 200: `C308` is U55's; `C120` stands at U54, whose +3V3 pins are tied inputs and no supply. The controls: with C308 owned to
    U54, or C120 alone given to U55 as it was, check 10 fails; and C120 counts for no part's supply pin but by its named exception."""
    owners = json.loads(chk.OWNERS_PATH.read_text())
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert (owners["C308"], owners["C120"]) == ("U55", "U54")
    assert _owner_mm(fps, contract, "C308", "U55") <= 2.35
    only = {k: v for k, v in owners.items() if k != "C308"}
    fails, _ = chk.run_checks(board_text, contract, owners=only)
    assert "10: no capacitor on a supply pin of U55 is its own (G-12, ruling 200)" in fails, fails
    fails, _ = chk.run_checks(board_text, contract, owners={**only, "C120": "U55"})
    assert any(f.startswith("10: C120 ") and "U55" in f for f in fails), fails
    assert set(chk.TIED_INPUTS) == {("C120", "U54")}
    for c, o in owners.items():        # any other pair whose capacitor reaches only a strap or a tied input would be here
        if o.startswith("U") and (c, o) not in chk.TIED_INPUTS and _classes(fps, contract, {c: o})[c][0] != "signal":
            assert chk.rail_pad_mm(fps, contract, c, o), (c, o)


def test_decouplers_bounded_control(board_text, contract, monkeypatch, tmp_path):
    """The controls: C138 back where fix round 2 left it, (240.75, 24.75, 270), its ISO_5V pad
    9.34 mm from U63's pin 4 though its ISO_5V_RTN pad was 4.18 from pin 6 (the nearer pad
    passed it), is caught by the check and by run_checks; C137, a 100 nF (C246), a 10 uF (C245)
    and an ST port's 100 nF (C226), each slid off its owner, are caught at the first 0.05 mm
    step past 5.0, 5.0, 10.0 and 5.8 mm on the rail pad and not before; and no owner map at all
    fails check 10."""
    owners = json.loads(chk.OWNERS_PATH.read_text())
    t = _rotate(board_text, "C138", 240.75, 24.75, 270)
    fps = {f.ref: f for f in chk.read_board(t)["footprints"]}
    rails = {n: round(mm, 2) for n, mm in chk.rail_pad_mm(fps, contract, "C138", "U63")}
    assert rails == {"ISO_5V": 9.34, "ISO_5V_RTN": 4.18}, rails
    assert ("C138", "U63", 9.34, chk.DECOUPLE_EXEMPT["C138"][0]) in \
        chk.decoupler_misses(fps, contract, owners)
    fails, _ = chk.run_checks(t, contract)
    assert any(f.startswith("10: C138 ") and "9.34 mm" in f for f in fails), fails
    for cap, owner, limit in (("C137", "U63", 5.0), ("C246", "U110", 5.0),
                              ("C245", "U110", 10.0), ("C226", "U92", 5.8)):
        (d0, before), (d1, after) = _slide_until_caught(board_text, contract, cap, owner, limit)
        assert d0 <= limit < d1 < limit + 0.06 and before == [], (cap, d0, before)
        assert [m[:2] + (m[3],) for m in after] == [(cap, owner, limit)], (cap, d1, after)
    monkeypatch.setattr(chk, "OWNERS_PATH", tmp_path / "none.json")
    fails, _ = chk.run_checks(board_text, contract)
    assert any(f.startswith("10: no capacitor owner map") for f in fails), fails


# The classes of the 261 capacitors of decoupler-owners.json. Task 11a left 233 (180 measured, 45
# signal, 8 named); task 11d took C163 (signal) and brought ten ICs' 100 nF and ten timing or
# debounce capacitors; task 5j brought C302 (signal) and C303; task 5k C304-C307,
# C309, C310 (signal) and C308.
COUNTS_11D = {"measured": 192, "signal": 61, "named": 8, "unclassified": 0}


def _classes(fps, contract, owners):
    return chk.decoupler_classes(fps, contract, owners)


def _count(classes):
    out = {"measured": 0, "signal": 0, "named": 0, "unclassified": 0}
    for cls, _why in classes.values():
        out[cls] += 1
    return out


def test_signal_net_table():
    """Class (ii)'s one rule: a table of net-name families, each with its reason. A supply
    rail, a ground and an unlisted name are no signal net."""
    for net in ("A_MIC_SKP", "A_PD1_RC1", "AADC_VREF", "AADC_L_F", "DAC0_REFIO", "U3_NRSS",
                "U4_ADJ", "U69_RCEXT", "U69_RD", "ACC_TRIG_FB", "LINK_RC_HUB", "LINK_POR",
                "MCU_XIN", "MCU_XOSC", "RWD_BTN", "RWD_EN_N", "LIT_CTC", "STEP_CTC", "DARK_CTC",
                "DARK_OSC", "SEQ_LIT_RC", "BGT_RCEXT", "LIT2_RC", "SEQ_RUN_DLY", "RWD_BTN_COM",
                "RWD_REM_COM", "BTN_COM_OR"):
        assert chk.signal_family(net), net
    for net in ("+3V3_FIB", "+5V_FIB", "AGND", "DGND", "NI_5V", "U109_VCC", "ISO_5V",
                "MCU_VREG_AVDD", "HUB_TX", "NOPE", "LIT2", "SEQ_RUN", "BTN_COM_N", "DARK_LONG"):
        assert chk.signal_family(net) is None, net


def test_every_decoupler_cap_has_one_of_three_classes(board_text, contract, built):
    """Task 11a: each capacitor in decoupler-owners.json is (i) measured, a supply-net pad
    measured to its owner's pin on that net; (ii) signal, every non-ground pad on a signal net
    (chk.SIGNAL_NET_FAMILIES); or (iii) named in DECOUPLE_EXEMPT, with its reason. None is
    unclassified, and the counts are pinned. C244, C247, C250 and C253, the link modules'
    10 uF on +3V3_FIB, are owned to the filter inductor on that module's VCC (L3 to L6), whose
    pin 1 is on +3V3_FIB, and measured at 10 mm."""
    owners = json.loads((built / chk.OWNERS_PATH.name).read_text())
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    classes = _classes(fps, contract, owners)
    assert set(classes) == set(owners)
    assert _count(classes) == COUNTS_11D, (_count(classes), [
        (c, v) for c, v in classes.items() if v[0] == "unclassified"])
    for c, (cls, why) in classes.items():
        assert cls != "unclassified" and why, (c, cls, why)
        assert (cls == "named") == (c in chk.DECOUPLE_EXEMPT), c
    for c, o in (("C244", "L3"), ("C247", "L4"), ("C250", "L5"), ("C253", "L6")):
        assert owners[c] == o and classes[c][0] == "measured", (c, classes[c])
        assert _owner_mm(fps, contract, c, o) <= chk.DECOUPLE_BULK_MM, c
    fails, report = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("10:")], fails
    assert report["decoupler_classes"] == COUNTS_11D


def test_unclassified_decoupler_control(board_text, contract):
    """The controls: a capacitor re-owned to a part that has none of its nets is in no class
    and fails check 10, by name and by run_checks, a named one (C226, C138) as well as any
    other; so is C244 owned to U109 again, whose only
    supply pin is on U109_VCC and not +3V3_FIB (the silent drop task 11a closed); so is a cap
    on a supply rail whose owner is missing from the board. A signal cap needs no owner pin."""
    owners = json.loads(chk.OWNERS_PATH.read_text())
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert _count(_classes(fps, contract, owners))["unclassified"] == 0
    # C226 and C138 are named, each with a bound of its own: a named cap still has to be
    # measured, so re-owned to a part with none of its rails each is in no class and fails
    for cap, wrong in (("C246", "U3"), ("C244", "U109"), ("C226", "U3"), ("C138", "U1"),
                       ("C181", "U1")):
        bad = {**owners, cap: wrong}
        cls = _classes(fps, contract, bad)
        assert cls[cap][0] == "unclassified", (cap, wrong, cls[cap])
        assert [u[0] for u in chk.decoupler_unclassified(fps, contract, bad)] == [cap]
        fails, _ = chk.run_checks(board_text, contract, owners=bad)
        assert any(f.startswith(f"10: {cap} ") and "no class" in f for f in fails), fails
    cls = _classes(fps, contract, {**owners, "C203": "U1", "C29": "U1"})
    assert cls["C203"][0] == cls["C29"][0] == "signal"
    gone = {**owners, "C246": "U999"}
    assert _classes(fps, contract, gone)["C246"][0] == "unclassified"


# K-6 (constraints.md section 15): "U15 and U74 beside J7 ... BARCODE_RAW about 53 mm
# half-perimeter", east of J7's pin 11. The clause gives the net's half-perimeter, so that is
# what is measured, with 1 mm for the "about".
K6_HALF_PERIMETER_MM = 54.0


def _half_perimeter(fps, net):
    pts = [(p.x, p.y) for f in fps.values() for p in f.pads if p.net == net]
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    return max(xs) - min(xs) + max(ys) - min(ys)


def _pad(fps, ref, num):
    return next(p for p in fps[ref].pads if p.num == num)


@needs_kicad
def test_k6_barcode_buffers_beside_j7(board_text):
    """K-6: U15 and U74 beside J7, so BARCODE_RAW is short: its half-perimeter within section
    15's 53 mm (plus 1), both parts east of J7's pin 11. Controls, one per leg: U15 stepped
    east until the half-perimeter passes 54.0 (it is held until then and caught after), and U74
    5 mm west of pin 11 fails the east test."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert _half_perimeter(fps, "BARCODE_RAW") <= K6_HALF_PERIMETER_MM
    pin = _pad(fps, "J7", "11")
    assert fps["U15"].x > pin.x and fps["U74"].x > pin.x
    # leg one: U15 stepped east in 0.1 mm steps; the half-perimeter is held until it passes the
    # bound and caught at the first step past it (U15's pads are the net's east end)
    x0 = fps["U15"].x
    seen = []
    for k in range(0, 21):
        moved = {f.ref: f for f in chk.read_board(
            _move(board_text, "U15", round(x0 + k / 10, 3), fps["U15"].y))["footprints"]}
        seen.append(_half_perimeter(moved, "BARCODE_RAW"))
    ok = [h <= K6_HALF_PERIMETER_MM for h in seen]
    assert ok[0] and not ok[-1] and ok == sorted(ok, reverse=True), seen
    first = ok.index(False)
    assert seen[first - 1] <= K6_HALF_PERIMETER_MM < seen[first] < K6_HALF_PERIMETER_MM + 0.11
    # leg two: U74 west of J7's pin 11 is caught by the "east of pin 11" test on its own
    moved = {f.ref: f for f in chk.read_board(
        _move(board_text, "U74", pin.x - 5.0, fps["U74"].y))["footprints"]}
    assert not moved["U74"].x > _pad(moved, "J7", "11").x


# K-21 (constraints.md section 15): "R221 to R223 beside J2" and "R223 moves to U14 pin 17 as a
# source termination (K-7's reason); R221, R222 stay beside J2". No number is given, so
# "beside" is the courtyard within 5 mm of J2's, and "at pin 17" the termination's pad on
# PD1_COMP_PFI_BUF within 3 mm of the pin (K-7's terminations stand at their pin).
K21_BESIDE_MM = 5.0
K21_AT_PIN_MM = 3.0


def _crtyd_gap(a, b):
    dx = max(a.crtyd[0] - b.crtyd[2], b.crtyd[0] - a.crtyd[2], 0.0)
    dy = max(a.crtyd[1] - b.crtyd[3], b.crtyd[1] - a.crtyd[3], 0.0)
    return math.hypot(dx, dy)


def _k21(fps):
    pin = _pad(fps, "U14", "17")
    r223 = min(math.hypot(p.x - pin.x, p.y - pin.y) for p in fps["R223"].pads
               if p.net == "PD1_COMP_PFI_BUF")
    return _crtyd_gap(fps["R221"], fps["J2"]), _crtyd_gap(fps["R222"], fps["J2"]), r223


@needs_kicad
def test_k21_terminations_beside_j2_and_at_u14(board_text):
    """K-21: R221 and R222 within 5 mm of J2, R223 within 3 mm of U14 pin 17. Controls: each
    stepped away (R221 and R222 west, R223 east) in 0.25 mm steps is held to its bound and caught at the first step past it."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    a, b, c = _k21(fps)
    assert a <= K21_BESIDE_MM and b <= K21_BESIDE_MM and c <= K21_AT_PIN_MM, (a, b, c)
    # the controls: each part stepped away from where it stands in 0.25 mm steps until it is just
    # past its bound; the last step is held and the first past it is caught
    for ref, idx, lim in (("R221", 0, K21_BESIDE_MM), ("R222", 1, K21_BESIDE_MM),
                          ("R223", 2, K21_AT_PIN_MM)):
        held = caught = None
        for k in range(0, 200):
            away = 0.25 * k * (1 if ref == "R223" else -1)      # R223 east, the others west
            t = _move(board_text, ref, fps[ref].x + away, fps[ref].y)
            got = _k21({f.ref: f for f in chk.read_board(t)["footprints"]})
            if got[idx] <= lim:
                held = got[idx]
            else:
                caught = got[idx]
                break
        assert held is not None and caught is not None, (ref, held, caught)
        assert held <= lim < caught < lim + 0.3, (ref, held, caught)


def _b24_drc(text, tmp_path, tracks):
    """DRC's items_not_allowed on `text` with one A_LEVER_NI track per (layer, y) from x 205
    to 220, across the NI island's right side (x 213). {(layer, y): True if flagged}."""
    segs = "".join(
        f'\t(segment (start 205 {y}) (end 220 {y}) (width 0.25) (layer "{layer}") '
        f'(net "A_LEVER_NI") (uuid "00000000-0000-4000-8000-{i:012d}"))\n'
        for i, (layer, y) in enumerate(tracks))
    pcb = tmp_path / "b24.kicad_pcb"
    pcb.write_text(text.rstrip().removesuffix(")") + segs + ")\n")
    out = tmp_path / "b24.json"
    subprocess.run(["kicad-cli", "pcb", "drc", "--severity-all", "--format", "json",
                    "-o", str(out), str(pcb)], check=True, capture_output=True, text=True,
                   timeout=600)
    hit = set()
    for v in json.loads(out.read_text())["violations"]:
        if v["type"] != "items_not_allowed":
            continue
        for it in v["items"]:
            m = re.search(r"Track \[A_LEVER_NI\] on ([^\s,]+)", it["description"])
            if m:
                hit.add((m.group(1), round(it["pos"]["y"], 1)))
    return hit


@needs_kicad
def test_b24_window_lets_a_track_through_and_catches_one_beside(board_text, tmp_path):
    """B-24: the trio's window in the NI island's right-hand band, y 18 to 20, is the only
    place a track crosses x = 213 (B24_WINDOW_Y, band ni_band_b24 with tracks allowed). DRC's
    rule areas flag a 0.25 mm track that crosses at y 17.9 or 20.1, with an edge in the band
    on either side of the window, and not one at y 18.2 or 19.8 or 19.0. Each layer holds one
    track, so each finding names its track."""
    assert chk.B24_WINDOW_Y == (18.0, 20.0)
    tracks = [("In2.Cu", 19.0), ("In3.Cu", 18.2), ("B.Cu", 19.8),
              ("In2.Cu", 17.9), ("In3.Cu", 20.1), ("F.Cu", 12.0)]
    hit = _b24_drc(board_text, tmp_path, tracks)
    assert set(tracks[:3]).isdisjoint(hit), hit
    assert set(tracks[3:]) <= hit, hit


KICAD_PY = Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/"
                "Versions/Current/bin/python3")


@needs_kicad
@pytest.mark.skipif(not KICAD_PY.exists(), reason="KiCad's python is not installed")
def test_placement_is_the_same_board_under_another_interpreter(built, board_text, tmp_path):
    """Routing freezes on one placed board (route_breakout hashes its bytes), so the generator
    gives the same bytes whoever runs it: KiCad's python 3.9 with another hash seed against the
    interpreter that built the fixture. Task 11a fix round 1: a reviewer reported another
    board under the anaconda python3; run from this tree, five interpreters and seeds (anaconda
    3.13.9, the framework 3.13.12, /usr/bin 3.9.6, KiCad's 3.9.13) all gave one sha, so this
    holds that. (The default netlist, hardware/breakout/breakout.net, is gitignored: the test
    passes the one it built from the schematic, as the fixture does.)"""
    if Path(sys.executable).resolve() == KICAD_PY.resolve():
        pytest.skip("the fixture was built by KiCad's python already")
    out = tmp_path / "kicadpy"
    p = subprocess.run([str(KICAD_PY), str(GEN), "--net", str(built / "breakout.net"),
                        "--out", str(out)], capture_output=True, text=True, timeout=1800,
                       env={**os.environ, "PYTHONHASHSEED": "4242"})
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    other = (out / "breakout.kicad_pcb").read_bytes()
    assert other == (built / "breakout.kicad_pcb").read_bytes(), "the placed board differs"
    assert (out / chk.OWNERS_PATH.name).read_bytes() == (built / chk.OWNERS_PATH.name).read_bytes()


@needs_kicad
def test_converters_straddle_the_split(board_text):
    """Rulings 166 (d), 179 (b), (c): each DAC's and the audio ADC's pins on the side their map
    gives, in y 130 to 180 of the split, with no slot."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    for u in ("U80", "U81", "U116", "U82"):
        f = fps[u]
        for p in f.pads:
            if p.num:
                assert chk.box_in_region(p.box, chk.STRADDLERS[u][p.num]), (u, p)
        assert f.crtyd[0] < chk.SPLIT_X < f.crtyd[2] and 128.0 < f.y < 182.0, (u, f.x, f.y)
        assert u not in chk.STRADDLER_LINE


@needs_kicad
def test_mic_filters_far_from_fans(board_text):
    """K-17 and X-10 rev B fiber (ruling 172 (c)): centre to centre, the mic filters U23/U77
    100 mm or more from U2/U63 and 150 from J52/J53; the DACs, the ADC and the hub chain 80
    from U2/U63; U32's PD filter group 50 from U2/U63."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}

    def far(a, b, floor):
        for r in a:
            for s in b:
                d = math.hypot(fps[r].x - fps[s].x, fps[r].y - fps[s].y)
                assert d >= floor, (r, s, round(d, 2), floor)
    conv = ("U2", "U63")
    far(("U23", "U77"), conv, 100.0)
    far(("U23", "U77"), ("J52", "J53"), 150.0)
    far(("U80", "U81", "U116", "U82", "U88", "U89", "U83", "U115", "U117", "U118"), conv, 80.0)
    far(("U32", "C49", "C51", "R357", "R358", "C265", "C266", "R39", "R41"), conv, 50.0)


@needs_kicad
def test_interlocked_pairs_overlap_only_by_ruling(board_text, contract, monkeypatch):
    """Carry 5 (ruling 169 (c)): the Versatile Link pairs' courtyards overlap and check 3 lets
    them; without the exception it names them, and two ST ports pushed together are refused."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    for a, b in chk.INTERLOCKED_PAIRS:
        assert chk.boxes_overlap(fps[a].crtyd, fps[b].crtyd), (a, b)
    fails, _ = chk.run_checks(board_text, contract)
    assert not [f for f in fails if "courtyards overlap" in f], fails
    monkeypatch.setattr(chk, "INTERLOCKED_PAIRS", [])
    fails, _ = chk.run_checks(board_text, contract)
    assert "3: U109's and U110's courtyards overlap" in fails, [f for f in fails if "overlap" in f]
    monkeypatch.undo()
    f = fps["U96"]
    fails, _ = chk.run_checks(_move(board_text, "U96", f.x - 6.0, f.y), contract)
    assert "3: U100's and U96's courtyards overlap" in fails, [f for f in fails if f.startswith("3:")]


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
    fails, _ = chk.run_checks(_move(board_text, "C6", chk.NI_X0, 40.0), contract)
    assert any(f.startswith("5:") and "C6" in f and "slot" in f for f in fails), fails[:5]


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
    25 mm north, past the series row, its x unchanged, keeps the group's order along x
    (order_crossings finds nothing), and its input's chain now crosses its neighbours'. (Rev B
    fiber's rows lean alike, so a 12 mm move between the rows, rev B's, crosses nothing.)"""
    board = chk.read_board(board_text)
    fps = {f.ref: f for f in board["footprints"]}
    g = chk.ORDERED_GROUPS["clamp diodes"]
    u6 = {p.net for p in fps["U6"].pads}
    mine = sorted((r for r in g["parts"] if any(p.net in u6 for p in fps[r].pads)),
                  key=lambda r: fps[r].x)
    d = mine[len(mine) // 2]
    text = _move(board_text, d, fps[d].x, fps[d].y - 25.0)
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


# ---- task 11c (USER DECISION 2026-12-21): filters, K-22 pairs and K-19 at the outputs --------
# Where placement f354a3a8 (task 11's, routed by stages 02 to 08 at dc2805a) stood each part
# task 11c moved: (x, y, rot). The controls put them back.
F354 = {
    # the Sallen-Key filters' feedback capacitors, each beside a downstream IC
    "C169": (291.5, 55.75, 0), "C261": (244.5, 212.75, 0), "C276": (302.5, 125.75, 180),
    "C259": (283.5, 200.0, 0), "C263": (257.5, 213.0, 0), "C257": (270.5, 200.0, 0),
    # the audio ADC's input filters
    "R290": (255.0, 140.5, 180), "C202": (260.0, 140.0, 0),
    "R295": (251.5, 153.75, 270), "C204": (269.25, 154.5, 0),
    # K-22
    "R286": (302.75, 157.5, 180), "R291": (303.5, 160.0, 270), "R222": (304.0, 154.5, 180),
    "R68": (271.25, 224.5, 270), "R74": (283.25, 227.0, 270),
    # K-19
    "R278": (233.75, 73.75, 90), "R365": (303.5, 163.25, 90), "R366": (233.75, 77.0, 90),
    "R367": (239.5, 73.75, 90), "R368": (316.25, 148.25, 180),
}


def _back(text: str, refs) -> str:
    for r in refs:
        text = _rotate(text, r, *F354[r])
    return text


def test_local_nodes_are_local(board_text, contract):
    """Check 12 (task 11c): a net whose every pad is on a two-terminal passive (R, C, L, FB) is
    a filter's own node, and its pads stand within chk.LOCAL_NODE_MM of each other. The bound
    is the board's other local nets' (16.24 mm at most, A_MIC_SKN) rounded up."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    spans = chk.local_node_spans(fps)
    assert len(spans) == 23, sorted(spans)     # 16, the three CD4541Bs' own, and task 5k's four (A_x_SKN, A_x_CAMF)
    assert chk.local_node_misses(fps) == [], chk.local_node_misses(fps)
    assert max(spans.values()) <= chk.LOCAL_NODE_MM
    fails, _ = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("12:")], fails


def test_local_node_control(board_text, contract):
    """The control: placement f354a3a8's feedback capacitors and audio ADC filter parts put
    back fail check 12, naming exactly the six Sallen-Key nodes and the two ADC filters, at
    the spans the brief measured (A_MIC2_SKN 116 mm)."""
    text = _back(board_text, ["C169", "C261", "C276", "C259", "C263", "C257",
                              "R290", "C202", "R295", "C204"])
    fps = {f.ref: f for f in chk.read_board(text)["footprints"]}
    got = {net: span for net, span, _p in chk.local_node_misses(fps)}
    assert set(got) == {"A_MIC2_SKN", "A_JOY_X_RCF_SKN", "A_LEVER_SKN", "A_ACC_RCF_SKN",
                        "A_JOY_Y_RCF_SKN", "A_AMB_RCF_SKN", "AADC_R_F", "AADC_L_F"}, got
    assert got["A_MIC2_SKN"] > 100.0
    fails, _ = chk.run_checks(text, contract)
    assert len([f for f in fails if f.startswith("12:")]) == 8, fails
    # one capacitor alone back: only its node
    fps = {f.ref: f for f in chk.read_board(_back(board_text, ["C257"]))["footprints"]}
    assert [n for n, _s, _p in chk.local_node_misses(fps)] == ["A_AMB_RCF_SKN"]


def test_k22_pairs_stand_together(board_text, contract):
    """Check 13 (task 11c, K-22): each audio signal resistor stands beside its return partner,
    each pad within chk.K22_MM of the partner's like pad (R221/R275, beside each other since
    ruling 175 (d), are at 3.07 and 3.45 mm)."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert set(chk.K22_PAIRS) == {"R286", "R291", "R222", "R68", "R74", "R221"}
    assert chk.k22_misses(fps) == [], chk.k22_misses(fps)
    fails, _ = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("13:")], fails


@pytest.mark.parametrize("ref", ["R286", "R291", "R222", "R68", "R74"])
def test_k22_control(board_text, contract, ref):
    """The control: each signal resistor back at f354a3a8's place is named, and only it."""
    fps = {f.ref: f for f in chk.read_board(_back(board_text, [ref]))["footprints"]}
    assert [m[0] for m in chk.k22_misses(fps)] == [ref]


def test_k19_series_resistors_at_the_output(board_text, contract):
    """Check 14 (task 11c, K-19): each 100 ohm series resistor (chk.K19_SERIES) has the pad on
    its op-amp's output net within chk.K19_MM of that output pin (the contract's pin type).
    The bound is the board's other 26 K-19 resistors' (4.75 mm at most, R84) rounded up."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    got = chk.k19_distances(fps, contract)
    assert set(got) == set(chk.K19_SERIES), sorted(set(chk.K19_SERIES) ^ set(got))
    assert chk.k19_misses(fps, contract) == [], chk.k19_misses(fps, contract)
    fails, _ = chk.run_checks(board_text, contract)
    assert not [f for f in fails if f.startswith("14:")], fails


@pytest.mark.parametrize("ref", ["R278", "R365", "R366", "R367", "R368"])
def test_k19_control(board_text, contract, ref):
    """The control: each resistor back at f354a3a8's place (by its connector, 36 to 66 mm from
    its op-amp) is named, and only it."""
    fps = {f.ref: f for f in chk.read_board(_back(board_text, [ref]))["footprints"]}
    assert [m[0] for m in chk.k19_misses(fps, contract)] == [ref]


def _tables():
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import gen_breakout_pcb as gen
    return gen, {"filter": (gen.FILTER_BLOCKS, gen.BLOCK_PLANNED_AT, gen.BLOCK_TEXTS),
                 "reward": (gen.REWARD_BLOCK, gen.REWARD_PLANNED_AT, gen.REWARD_TEXTS),
                 "stop": (gen.STOP_BLOCK, gen.STOP_PLANNED_AT, {}),
                 "hub2": (gen.HUB2_BLOCK, gen.HUB2_PLANNED_AT, gen.HUB2_TEXTS),
                 "probe": (gen.PROBE_BLOCK, gen.PROBE_PLANNED_AT, gen.PROBE_TEXTS)}


@pytest.mark.parametrize("which", ["filter", "reward", "stop", "hub2", "probe"])
def test_every_hand_table_neighbour_and_text_is_guarded(which):
    """Each hand table (gen.FILTER_BLOCKS, gen.REWARD_BLOCK) was planned against its neighbours'
    places, its own pads' nets and the places of the texts it moves. Each planned neighbour
    moved, each part's nets changed and each text elsewhere is a fault that names it."""
    gen, tables = _tables()
    table, planned, texts = tables[which]
    nets = {r: dict(v[4]) for r, v in table.items() if v[4] is not None}
    assert gen.block_faults(dict(planned), nets, planned, table) == []
    assert planned and not set(planned) & set(table)
    for ref, (x, y, rot) in planned.items():
        for wrong in ((x + 0.25, y, rot), (x, y, (rot + 90) % 360), None):
            got = gen.block_faults({**planned, ref: wrong}, nets, planned, table)
            assert len(got) == 1 and got[0].startswith(f"{ref} is at "), (ref, wrong, got)
    for ref in nets:
        got = gen.block_faults(dict(planned), {**nets, ref: {"1": "X", "2": "Y"}}, planned, table)
        assert len(got) == 1 and ref in got[0], (ref, got)
    was = {t: w for t, (w, _now) in texts.items()}
    assert bool(was) == (which != "stop") and gen.text_faults(was, texts) == []
    for t, (x, y) in was.items():
        for wrong in ({**was, t: (x + 0.1, y)}, {k: v for k, v in was.items() if k != t}):
            got = gen.text_faults(wrong, texts)
            assert len(got) == 1 and got[0].startswith(f"{t}'s text"), (t, got)


def test_reward_parts_stand_where_the_table_says(board_text):
    """Task 11d: the reward sequencer's parts, on the board, at the table's places, the last
    thing placed: nothing after place_reward moves one."""
    gen, tables = _tables()
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    got = {r: (round(fps[r].x, 3), round(fps[r].y, 3), round(fps[r].rot) % 360)
           for r in (*gen.REWARD_BLOCK, *gen.STOP_BLOCK, *gen.HUB2_BLOCK, *gen.PROBE_BLOCK)}
    assert got == {r: (v[0], v[1], v[2]) for r, v in (gen.REWARD_BLOCK | gen.STOP_BLOCK | gen.HUB2_BLOCK | gen.PROBE_BLOCK).items()}


def test_reward_timing_nodes_are_short_and_off_the_button(board_text, contract):
    """Check 15 (task 11d, ruling 194): each timing node of the reward sequencer within
    chk.TIMER_NODE_MM, and chk.TIMER_CLEAR_MM from the button wires; C295 off the IO Board."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert chk.timer_node_faults(fps) == []
    # the list is every net the sequencer's timing capacitors and resistors make
    assert {*chk.TIMER_NODES, chk.STOP_NODE} <= set(contract["nets"])


@pytest.mark.parametrize("ref,at,says", [
    ("C282", (60.0, 150.0), "LIT_CTC, a timing node, spans"),
    ("C291", (104.0, 98.0), "BGT_RCEXT at C291"),
    ("C295", (80.0, 100.0), "C295 is under the IO Board"),
    ("D63", (60.0, 170.0), "BTN_PULSE2, the stop's clock, needs"),
    ("C302", (103.5, 104.0), "BTN_PULSE2 at C302")])
def test_reward_timing_nodes_control(board_text, contract, ref, at, says):
    """The controls: a timer's capacitor far off, the one-shot's by the button's C29, and the
    tall capacitor under the IO Board each fail check 15."""
    fails, _ = chk.run_checks(_move(board_text, ref, *at), contract)
    assert [f for f in fails if f.startswith("15:") and says in f], fails[:8]


def test_reward_timing_nodes_are_measured_copper_to_copper(board_text, contract):
    """The control for the pads' own size: C295 back where task 11d first put it, (111.4, 90.75, 0).
    Its LIT2_RC pad was 5.53 mm from R380's button pad centre to centre, which passed, and
    1.08 mm copper to copper. The same place leaves no room for an iron at either pad."""
    t = _rotate(board_text, "C295", 111.4, 90.75, 0)
    fps = {f.ref: f for f in chk.read_board(t)["footprints"]}
    a = next(q for q in fps["C295"].pads if q.net == "LIT2_RC")
    w = next(q for q in fps["R380"].pads if q.net == "RWD_BTN_COM")
    assert math.dist((a.x, a.y), (w.x, w.y)) > chk.TIMER_CLEAR_MM
    fails, _ = chk.run_checks(t, contract)
    said = "15: LIT2_RC at C295.1 is 1.08 mm from the button wire at R380.2"
    assert [f for f in fails if f.startswith(said)], fails[:8]
    assert [f for f in fails if f.startswith("15: C295.2") and "iron" in f and "U71" in f], fails[:8]


def test_the_hand_soldered_capacitor_can_be_reached(board_text):
    """Ruling 193 (j): C295 is soldered by hand after reflow, so each pad's outer edge has
    chk.IRON_MM clear to every other net's pad and to every courtyard."""
    fps = {f.ref: f for f in chk.read_board(board_text)["footprints"]}
    assert chk.iron_faults(fps) == []


def test_the_dial_fits_the_pi_panel():
    """The dose dial SW2 and its knob on the Pi panel (task-11d, ruling 194): the pointer's sweep
    clears both buttons' bezels and the panel's edge, and the dial's body clears J4's nut. The
    control: between the two buttons, at their height, it does not fit."""
    import tomllib
    rs = tomllib.loads((REPO / "hardware/datasheet-params.toml").read_text())["reward_sequencer"]
    sweep = rs["knob_max_width_mm"] - rs["knob_dia_mm"] / 2
    body = (rs["dial_body_dia_mm"] + rs["dial_tol_mm"] / 2) / 2
    bezel, nut, gap = 18.0 / 2, 24.0 / math.sqrt(3), 3.0     # bezel 17.85; an M16 nut's corners
    hs = [(y, chk.PI_BUTTON_HEIGHT_MM) for y in chk.PI_PANEL_PARTS.values()]

    def faults(at):
        out = []
        for h in hs:
            if math.dist(at, h) - bezel - sweep < gap:
                out.append(("bezel", h))
            if math.dist(at, h) - nut - body < 1.0:
                out.append(("nut", h))
        if chk.BOARD_H - at[0] - sweep < gap:
            out.append(("edge", at))
        return out
    assert faults(chk.PI_PANEL_DIAL) == []
    assert {k for k, _h in faults((199.0, chk.PI_BUTTON_HEIGHT_MM))} == {"bezel", "nut"}


def test_k19_measures_to_the_nearest_driving_pin():
    """chk.k19_distances: where two outputs drive a resistor's net, the nearer one counts,
    whichever the contract lists first."""
    class P:
        def __init__(self, num, net, x):
            self.num, self.net, self.x, self.y = num, net, x, 0.0

    class F:
        def __init__(self, *pads):
            self.pads = pads
    r = chk.K19_SERIES[0]
    fps = {r: F(P("1", "OUT", 0.0), P("2", "LOAD", 2.0)), "U1": F(P("1", "OUT", 30.0)),
           "U2": F(P("7", "OUT", 3.0))}
    for order in (["U1", "U2"], ["U2", "U1"]):
        pin = {"U1": "1", "U2": "7"}
        con = {"nets": {"OUT": [[u, pin[u], "", "output"] for u in order]}}
        assert chk.k19_distances(fps, con)[r] == ("U2.7", 3.0), order
