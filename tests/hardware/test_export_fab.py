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
