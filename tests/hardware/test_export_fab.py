"""hardware/gen/export_fab.py: the breakout's JLCPCB fab and assembly outputs.

Two kinds of test. The first need no KiCad: the committed parts map and the committed
outputs agree with the netlist contract (every part accounted for once, the BOM and the CPL
name the same parts, no DNP part placed). The second run the script, so they need kicad-cli
and are skipped without it, as CI is: it writes the expected file set, and what it writes
is byte for byte what is committed in hardware/breakout/fab/, so a fab output that has gone
stale against the board or the schematic fails here.
"""
from __future__ import annotations

import csv
import fnmatch
import io
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))
import export_fab as ef  # noqa: E402

FAB = ROOT / "hardware" / "breakout" / "fab"
CONTRACT = ROOT / "hardware" / "breakout" / "netlist-contract.json"
KICAD = pytest.mark.skipif(shutil.which("kicad-cli") is None, reason="kicad-cli not installed")


def rows(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(path.read_text())))


def refs(cell: str) -> list[str]:
    return [r for r in cell.split(",") if r]


def contract_refs() -> set[str]:
    return set(json.loads(CONTRACT.read_text())["component_values"])


# ---- committed outputs, no KiCad ----------------------------------------------------------
def test_sourcing_accounts_for_every_part_once():
    seen = [r for row in rows(FAB / "breakout-sourcing-jlc.csv") for r in refs(row["Designators"])]
    assert len(seen) == len(set(seen)), "a part listed twice"
    assert set(seen) == contract_refs()


def test_bom_and_cpl_name_the_same_parts():
    bom = [r for row in rows(FAB / "breakout-bom-jlc.csv") for r in refs(row["Designator"])]
    cpl = [row["Designator"] for row in rows(FAB / "breakout-cpl-jlc.csv")]
    assert len(bom) == len(set(bom))
    assert sorted(bom) == sorted(cpl)


def test_bom_is_the_jlc_placed_parts_and_no_dnp():
    src = rows(FAB / "breakout-sourcing-jlc.csv")
    placed = {r for row in src if row["Placement"] == "jlc" for r in refs(row["Designators"])}
    dnp = {r for row in src if row["Placement"] == "dnp" for r in refs(row["Designators"])}
    bom = {r for row in rows(FAB / "breakout-bom-jlc.csv") for r in refs(row["Designator"])}
    assert bom == placed
    assert not bom & dnp
    # D-2: ten DNP footprints, U62 among them (B-22)
    assert len(dnp) == 10 and "U62" in dnp


def test_bom_header_is_jlcs():
    first = (FAB / "breakout-bom-jlc.csv").read_text().splitlines()[0]
    assert first == "Comment,Designator,Footprint,LCSC Part #"
    first = (FAB / "breakout-cpl-jlc.csv").read_text().splitlines()[0]
    assert first == "Designator,Mid X,Mid Y,Layer,Rotation"


def test_locked_ratings_are_not_substituted():
    """C161, C162 and L1 carry locked MPNs (hardware/README.md); the map names exactly
    them, and C162's 2 kV part is never matched to an ordinary 220 pF."""
    by_ref = {r: row for row in rows(FAB / "breakout-sourcing-jlc.csv")
              for r in refs(row["Designators"])}
    assert by_ref["C161"]["MPN"] == "C3225X7R1H475K250AB"
    assert by_ref["C162"]["MPN"] == "C1808C221KGRACTU"
    assert by_ref["L1"]["MPN"] == "SDR0302-4R7ML"
    assert by_ref["C162"]["LCSC Part #"] != by_ref["C57"]["LCSC Part #"]


def test_parts_map_rows_are_well_formed():
    for r in rows(FAB / "jlc-parts.csv"):
        assert r["Placement"] in ("jlc", "hand-fit", "dnp", "no-part"), r
        if r["LCSC Part #"]:
            assert r["LCSC Part #"].startswith("C") and r["LCSC Part #"][1:].isdigit(), r
            assert r["Library"] in ("Basic", "Extended", "Extended (preferred)"), r


def test_assign_refuses_an_unmapped_part_and_a_map_that_would_fit_a_dnp_part():
    pmap = [{"Value": "10k", "Footprint": "R_0603*", "Placement": "jlc"},
            {"Value": "X", "Footprint": "*", "Placement": "dnp"}]
    with pytest.raises(ef.FabError, match="no row"):
        ef.assign([{"Reference": "R1", "Value": "22k", "Footprint": "L:R_0603_1608Metric",
                    "DNP": ""}], pmap)
    with pytest.raises(ef.FabError, match="DNP"):
        ef.assign([{"Reference": "R2", "Value": "X", "Footprint": "L:R_0603_1608Metric",
                    "DNP": ""}], pmap)
    got = ef.assign([{"Reference": "R3", "Value": "10k", "Footprint": "L:R_0603_1608Metric",
                      "DNP": "DNP"}], pmap)
    assert ef.placement({"DNP": "DNP"}, got["R3"]) == "dnp"


def test_bom_has_one_line_per_lcsc_part():
    """JLCPCB's BOM format: one line per LCSC part (fab fix round 1: C25804 and C47023 were
    each on two lines). Unmatched parts (an empty LCSC cell) keep a line each."""
    lcsc = [row["LCSC Part #"] for row in rows(FAB / "breakout-bom-jlc.csv")
            if row["LCSC Part #"]]
    assert len(lcsc) == len(set(lcsc)), sorted({c for c in lcsc if lcsc.count(c) > 1})



def test_parts_map_jlc_mpn_is_only_a_placed_substitute():
    """`JLC MPN` (the part JLCPCB places in place of the design's MPN) is set on F4's row
    alone, the user's decision of 2026-12-06, and only with an LCSC number."""
    subs = [r for r in rows(FAB / "jlc-parts.csv") if r["JLC MPN"]]
    assert [(r["MPN"], r["JLC MPN"], r["LCSC Part #"]) for r in subs] == [
        ("1206L110-C", "1206L110THYR", "C126818")]
    assert all(r["Placement"] == "jlc" for r in subs)


def test_f4_is_1206l110thyr_at_jlc_and_1206l110_c_at_pcbway():
    jlc = {r: row for row in rows(FAB / "breakout-bom-jlc.csv") for r in refs(row["Designator"])}
    assert jlc["F4"]["LCSC Part #"] == "C126818" and "1206L110THYR" in jlc["F4"]["Comment"]
    way = {r: row for row in rows(FAB / "breakout-bom-pcbway.csv") for r in refs(row["Designator"])}
    assert (way["F4"]["MPN"], way["F4"]["Manufacturer"]) == ("1206L110-C", "Littelfuse")


# ---- PCBWay ---------------------------------------------------------------------------------
def test_pcbway_bom_header_and_lines():
    first = (FAB / "breakout-bom-pcbway.csv").read_text().splitlines()[0]
    assert first == "Line#,Qty,Designator,MPN,Manufacturer,Description,Package,Type,Substitutes"
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    assert [int(r["Line#"]) for r in bom] == list(range(1, len(bom) + 1))
    assert all(int(r["Qty"]) == len(refs(r["Designator"])) for r in bom)
    assert {r["Type"] for r in bom} == {"SMD", "THT"}
    assert {r["Substitutes"] for r in bom} == {"Yes", "No"}
    first = (FAB / "breakout-cpl-pcbway.csv").read_text().splitlines()[0]
    assert first == "Designator,Mid X,Mid Y,Layer,Rotation"


def test_pcbway_bom_is_every_fitted_part_and_no_dnp_or_no_part():
    """Turnkey: every part JLCPCB places and every hand-fit part (connectors, the two
    through-hole converters) once; the DNP and no-part references never, and never J56,
    the chassis stud, or J4, the panel-mounted reward button (the user, 2026-12-06: chassis
    furniture, bought with the panel)."""
    src = rows(FAB / "breakout-sourcing-jlc.csv")
    fitted = {r for row in src if row["Placement"] in ("jlc", "hand-fit")
              for r in refs(row["Designators"])}
    off = {r for row in src if row["Placement"] in ("dnp", "no-part")
           for r in refs(row["Designators"])}
    way = [r for row in rows(FAB / "breakout-bom-pcbway.csv") for r in refs(row["Designator"])]
    assert len(way) == len(set(way))
    assert set(way) == fitted - {"J56", "J4"} and not set(way) & off
    assert len(off) == 21 and len(way) == 544


def test_j56_and_j4_are_off_the_turnkey_order_and_hand_fit_at_jlc():
    """J56 and J4 are in neither PCBWay file and neither JLCPCB file; JLCPCB's side still
    lists them hand-fit, as before. J4's chosen button (the user, 2026-12-06: E-Switch
    PV6F240SS, panel-mounted, Open question 14) is recorded in the parts map."""
    way = {r for row in rows(FAB / "breakout-bom-pcbway.csv") for r in refs(row["Designator"])}
    cpl = {row["Designator"] for row in rows(FAB / "breakout-cpl-pcbway.csv")}
    jlc = {r for row in rows(FAB / "breakout-bom-jlc.csv") for r in refs(row["Designator"])}
    src = {r: row for row in rows(FAB / "breakout-sourcing-jlc.csv")
           for r in refs(row["Designators"])}
    for ref in ("J56", "J4"):
        assert ref not in way and ref not in cpl and ref not in jlc
        assert src[ref]["Placement"] == "hand-fit"
    assert (src["J4"]["Manufacturer"], src["J4"]["MPN"]) == ("E-Switch", "PV6F240SS")
    offs = sorted(r["Footprint"] for r in rows(FAB / "jlc-parts.csv") if r["PCBWay"] == "off")
    assert offs == ["MountingHole_3.2mm_M3_Pad", "SW_PUSH-12mm"]


HEADERS = {"J1", "J7", "J8", "J9", "J10", "J11", "J12", "J18", "J28", "J30", "J32",
           "J52", "J53", "J54", "J55"}


def test_the_generic_headers_have_a_matching_mpn_and_substitutes_yes():
    """Each 2.54 mm header carries a Sullins PRPC part whose positions and rows are its
    footprint's (PRPC + positions per row + S single or D dual row + AAN-RC), and allows
    substitutes. No line is left without an MPN."""
    src = {r: row for row in rows(FAB / "breakout-sourcing-jlc.csv")
           for r in refs(row["Designators"])}
    assert {r for r, row in src.items() if row["Footprint"].startswith("PinHeader_")} == HEADERS
    way = {x: r for r in rows(FAB / "breakout-bom-pcbway.csv") for x in refs(r["Designator"])}
    for ref in HEADERS:
        m = re.fullmatch(r"PinHeader_(\d)x(\d\d)_P2\.54mm_Vertical", src[ref]["Footprint"])
        n_rows, per_row = int(m.group(1)), int(m.group(2))
        want = f"PRPC{per_row:03d}{'S' if n_rows == 1 else 'D'}AAN-RC"
        assert (way[ref]["MPN"], way[ref]["Manufacturer"], way[ref]["Type"],
                way[ref]["Substitutes"]) == (want, "Sullins Connector Solutions", "THT", "Yes")
    assert {x for x, r in way.items() if not r["MPN"]} == set()


def test_j19_is_the_amphenol_1b_part():
    """J19 is Amphenol L717SDC37P1BCH4F: footprint code 1B, the European 10.3 mm backset with
    2.84 mm rows (Amphenol "SD / E7 Right Angle Board Mount Connectors", E7/F, pages 2-3),
    never 1A, whose rows are 2.54 mm. No substitutes; hand-fit at JLCPCB, as before."""
    way = {x: r for r in rows(FAB / "breakout-bom-pcbway.csv") for x in refs(r["Designator"])}
    j19 = way["J19"]
    assert (j19["MPN"], j19["Manufacturer"], j19["Substitutes"], j19["Type"]) == (
        "L717SDC37P1BCH4F", "Amphenol ICC", "No", "THT")
    assert "SD / E7" in j19["Description"] and "618037231421" in j19["Description"]
    src = {r: row for row in rows(FAB / "breakout-sourcing-jlc.csv")
           for r in refs(row["Designators"])}
    assert src["J19"]["Placement"] == "hand-fit"
    jlc = {r for row in rows(FAB / "breakout-bom-jlc.csv") for r in refs(row["Designator"])}
    assert "J19" not in jlc
    assert "P1ACH4F" not in (FAB / "breakout-bom-pcbway.csv").read_text()


def test_pcbway_substitutes_rule():
    """The rule of fab/README.md §1b: Yes for the generic headers and for the generic
    passives, each with the specification a substitute must meet; No for every IC, diode,
    fuse, connector with a named part, converter and locked or precision passive."""
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    by_ref = {x: r for r in bom for x in refs(r["Designator"])}
    locked = {"C161", "C162", "L1"}
    precision = {x for x, r in by_ref.items() if r["MPN"] == "RT0603BRD0710KL"}
    assert len(precision) == 16
    for x, r in by_ref.items():
        kind = re.match(r"[A-Z]+", x).group(0)
        yes = (x in HEADERS or kind == "FB"
               or (kind in ("R", "C") and x not in locked | precision))
        assert r["Substitutes"] == ("Yes" if yes else "No"), (x, r["Substitutes"])
    for r in bom:
        if r["Substitutes"] == "Yes":
            assert r["MPN"] and r["Description"] and "NO MPN" not in r["Description"]
    # the parts a rule or ruling names, by name
    for x in ("C162", "C161", "L1", "F4", "F1", "U38", "U56", "U65", "J2", "J5", "U2",
              "U63", "J19", "D4", "D40"):
        assert by_ref[x]["Substitutes"] == "No", x
    assert "C0G" in by_ref["C48"]["Description"] and "X7R" in by_ref["C1"]["Description"]


def test_parts_map_substitutes_need_a_spec():
    for r in rows(FAB / "jlc-parts.csv"):
        assert r["Substitutes"] in ("", "Yes", "No"), r
        assert r["PCBWay"] in ("", "off"), r
        if r["Placement"] in ("jlc", "hand-fit"):
            assert r["Substitutes"] in ("Yes", "No"), r
        if r["Substitutes"] == "Yes":
            assert r["Spec"] and r["MPN"], r


def test_pcbway_refuses_a_line_without_substitutes_or_a_yes_without_spec(tmp_path):
    part = [{"Reference": "R1", "Value": "10k", "Footprint": "L:R_0603_1608Metric", "DNP": ""}]
    pos = [{"Ref": "R1", "PosX": "1", "PosY": "2", "Side": "top", "Rot": "0"}]
    row = {"Value": "10k", "Footprint": "R_0603*", "Placement": "jlc", "MPN": "X",
           "Manufacturer": "M", "Note": "", "PCBWay": ""}
    for sub, spec, msg in (("", "", "Yes or No"), ("Yes", "", "Spec")):
        with pytest.raises(ef.FabError, match=msg):
            ef.pcbway(part, [dict(row, Substitutes=sub, Spec=spec)], pos, {"R1": "SMD"},
                      tmp_path)
    got = ef.pcbway(part, [dict(row, Substitutes="Yes", Spec="10k, 1%")], pos, {"R1": "SMD"},
                    tmp_path)
    assert got["pcbway_parts"] == 1
    line = rows(tmp_path / "breakout-bom-pcbway.csv")[0]
    assert (line["Description"], line["Substitutes"]) == ("Resistor, 10k, 1%", "Yes")
    got = ef.pcbway(part, [dict(row, Substitutes="Yes", Spec="10k, 1%", PCBWay="off")], pos,
                    {"R1": "SMD"}, tmp_path)
    assert got["pcbway_off"] == ["R1"] and got["pcbway_parts"] == 0


def test_pcbway_one_line_per_mpn_and_every_missing_mpn_flagged():
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    mpns = [r["MPN"] for r in bom if r["MPN"]]
    assert len(mpns) == len(set(mpns))
    for r in bom:
        assert (r["MPN"] == "") == r["Description"].startswith("NO MPN"), r
        assert (r["MPN"] == "") == (r["Manufacturer"] == ""), r
    # the design's locked parts, never a substitute
    by_ref = {x: r for r in bom for x in refs(r["Designator"])}
    assert by_ref["C162"]["MPN"] == "C1808C221KGRACTU"
    assert by_ref["C161"]["MPN"] == "C3225X7R1H475K250AB"
    assert by_ref["L1"]["MPN"] == "SDR0302-4R7ML"
    assert (by_ref["U2"]["MPN"], by_ref["U2"]["Type"]) == ("IH1215D", "THT")
    assert by_ref["J2"]["MPN"] == "3700-0121-01" and by_ref["J5"]["MPN"] == "031-6575"


def test_pcbway_cpl_is_its_smd_parts_where_the_jlc_cpl_has_them():
    """PCBWay's centroid lists the surface-mount parts only (its file requirements); each is
    where JLCPCB's CPL puts it (one position file feeds both)."""
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    smd = {x for r in bom if r["Type"] == "SMD" for x in refs(r["Designator"])}
    cpl = rows(FAB / "breakout-cpl-pcbway.csv")
    assert [r["Designator"] for r in cpl] == sorted(smd, key=ef._key)
    jlc = {r["Designator"]: r for r in rows(FAB / "breakout-cpl-jlc.csv")}
    for r in cpl:
        assert r == jlc[r["Designator"]]


def test_footprint_types_reads_the_attribute_then_the_pads():
    text = ("\t(footprint \"L:A\"\n\t\t(property \"Reference\" \"U1\")\n\t\t(attr smd)\n\t)\n"
            "\t(footprint \"L:B\"\n\t\t(property \"Reference\" \"J1\")\n\t\t(attr through_hole)\n\t)\n"
            "\t(footprint \"L:C\"\n\t\t(property \"Reference\" \"J56\")\n"
            "\t\t(attr exclude_from_pos_files exclude_from_bom)\n\t\t(pad \"1\" thru_hole circle)\n\t)\n")
    assert ef.footprint_types(text) == {"U1": "SMD", "J1": "THT", "J56": "THT"}

# ---- holes: JLCPCB's pad hole to hole (fab fix round 1) -------------------------------------
PAD_HOLE_TO_HOLE = 0.45     # JLCPCB capabilities, "Pad Hole-to-Hole Spacing", edge to edge


def drill_holes(text: str) -> list[tuple[str, float, float, float]]:
    """(kind, x, y, diameter) for every hole of a KiCad Excellon file, kind "via" or "pad" by
    the tool's TA.AperFunction (ViaDrill or ComponentDrill). Refuses a routed slot (G85,
    G00), which this check does not model."""
    kind, tools, tool, out = None, {}, None, []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("; #@! TA.AperFunction"):
            kind = "via" if line.endswith("ViaDrill") else "pad"
        elif line[:1] == "T" and "C" in line:
            n, d = line[1:].split("C")
            tools[n] = (kind, float(d))
        elif line[:1] == "T" and line[1:].isdigit():
            tool = line[1:]
        elif line[:1] == "X":
            assert "G85" not in line and "G00" not in line, f"a routed hole: {line}"
            x, y = line[1:].split("Y")
            k, d = tools[tool]
            out.append((k, float(x), float(y), d))
        assert not line.startswith(("G85", "G00", "M15")), f"a routed hole: {line}"
    return out


def via_pad_pairs(holes, limit=PAD_HOLE_TO_HOLE) -> list[tuple[float, tuple, tuple]]:
    """(gap, via, pad) for every via whose hole is under `limit` mm, edge to edge, from a
    plated pad's hole."""
    pads = [h for h in holes if h[0] == "pad"]
    out = []
    for v in (h for h in holes if h[0] == "via"):
        for p in pads:
            gap = ((v[1] - p[1]) ** 2 + (v[2] - p[2]) ** 2) ** 0.5 - v[3] / 2 - p[3] / 2
            if gap < limit:
                out.append((round(gap, 4), v, p))
    return sorted(out)


def test_no_via_within_jlcs_pad_hole_to_hole_of_a_plated_pad():
    """No via's hole within 0.45 mm of a plated pad's hole, edge to edge, in the plated drill
    file JLCPCB drills from. The engine holds a via only the board's 0.25 mm from any drill;
    three vias it put in their own pads' rings (J3.1, J3.46, J7.22, 0.26 to 0.27 mm) were
    taken out by pad_vias.py (stages 10 and 11)."""
    holes = drill_holes((FAB / "gerber" / "breakout-PTH.drl").read_text())
    assert sum(h[0] == "via" for h in holes) > 1000 and sum(h[0] == "pad" for h in holes) > 100
    assert via_pad_pairs(holes) == []


def test_via_pad_check_sees_a_via_by_a_pad():
    """Negative control: the committed drill file with one via added 0.27 mm (edge to edge)
    from J7.22's 1.0 mm hole, where the engine had put ACC_TRIG's, is caught; and one at
    0.46 mm is not."""
    text = (FAB / "gerber" / "breakout-PTH.drl").read_text()
    holes = drill_holes(text)
    pad = next(h for h in holes if h[0] == "pad" and abs(h[1] - 128.4) < 1e-6
               and abs(h[2] + 94.46) < 1e-6)
    assert pad[3] == 1.0
    centre = 0.27 + 0.15 + 0.5
    near = text.replace("\nT1\n", f"\nT1\nX{128.4 + centre:.3f}Y-94.46\n", 1)
    got = via_pad_pairs(drill_holes(near))
    assert len(got) == 1 and abs(got[0][0] - 0.27) < 1e-3 and got[0][2] == pad
    far = text.replace("\nT1\n", f"\nT1\nX{128.4 + 0.46 + 0.65:.3f}Y-94.46\n", 1)
    assert via_pad_pairs(drill_holes(far)) == []


def test_committed_file_set():
    have = sorted(str(p.relative_to(FAB)) for p in FAB.rglob("*") if p.is_file()
                  and p.parent.name != "sources" and p.name not in ("README.md", "jlc-parts.csv", "jlc-dfm.kicad_dru"))
    assert have == ef.expected_files()


# ---- the script itself, with KiCad ---------------------------------------------------------
@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fab")
    summary = ef.export(out=out)
    return out, summary


@KICAD
def test_export_writes_the_expected_files(fresh):
    out, summary = fresh
    have = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
    assert have == ef.expected_files()
    gerbers = [f for f in ef.GERBER_FILES if f.endswith((".gtl", ".g1", ".g2", ".gbl"))]
    assert len(gerbers) == 4, "four copper layers"
    assert summary["placed"] == len(rows(out / "breakout-cpl-jlc.csv"))


@KICAD
def test_committed_outputs_are_the_boards(fresh):
    """Regenerated from the committed board and schematic, every output is byte-identical
    to the committed one: no fab file is stale."""
    out, _ = fresh
    stale = [f for f in ef.expected_files() if (out / f).read_bytes() != (FAB / f).read_bytes()]
    assert not stale, f"stale fab outputs (run hardware/gen/export_fab.py): {stale}"


@KICAD
def test_edge_cuts_carry_the_slots_and_npth_the_mounting_holes(fresh):
    out, _ = fresh
    edge = (out / "gerber" / "breakout-Edge_Cuts.gm1").read_text()
    assert edge.count("D01*") > 4, "the outline alone would be four strokes; the slots add more"
    npth = (out / "gerber" / "breakout-NPTH.drl").read_text()
    assert "C3.200" in npth, "the eight M3 mounting holes are unplated (M-16)"
    pth = (out / "gerber" / "breakout-PTH.drl").read_text()
    assert "C0.300" in pth, "the 0.3 mm vias are plated (N-14)"
