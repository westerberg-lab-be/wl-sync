"""hardware/gen/export_fab.py: the breakout's PCBWay and JLCPCB fab and assembly outputs.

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
    # D-2: twelve DNP footprints in rev B, U62 among them (B-22), and the IH1215D preload
    # positions R258 and R259
    assert len(dnp) == 12 and {"U62", "R258", "R259"} <= dnp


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
    assert by_ref["C162"]["MPN"] != by_ref["C57"]["MPN"]
    assert by_ref["C57"]["Value"] == "220pF C0G"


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
    """`JLC MPN` (the part JLCPCB places in place of the design's MPN) is set on one row in
    rev B: the SN74AHCT541's, whose PCBWay part (the PWRG3 reel) LCSC does not list; JLC
    places the same part on the other reel (ruling 147). F4 no longer needs one: it is
    1206L110THYR on both lists (ruling 145)."""
    subs = [r for r in rows(FAB / "jlc-parts.csv") if r["JLC MPN"]]
    assert [(r["MPN"], r["JLC MPN"], r["LCSC Part #"]) for r in subs] == [
        ("SN74AHCT541PWRG3", "SN74AHCT541PWR", "C50989")]
    assert all(r["Placement"] == "jlc" for r in subs)


def test_f4_is_1206l110thyr_on_both_lists():
    """Rev B design section 5 (the user's, 2026-12-07): F4 is 1206L110THYR, the part the
    1206L110-C is now ordered as, at PCBWay too; not re-rated at 26 LEDs (ruling 145,
    datasheet-params.toml [plus5v_budget])."""
    jlc = {r: row for row in rows(FAB / "breakout-bom-jlc.csv") for r in refs(row["Designator"])}
    assert jlc["F4"]["LCSC Part #"] == "C126818" and "1206L110THYR" in jlc["F4"]["Comment"]
    way = {r: row for row in rows(FAB / "breakout-bom-pcbway.csv") for r in refs(row["Designator"])}
    assert (way["F4"]["MPN"], way["F4"]["Manufacturer"]) == ("1206L110THYR", "Littelfuse")
    assert "1206L110-C" not in {r["MPN"] for r in rows(FAB / "breakout-bom-pcbway.csv")}


# ---- rev B's lines (task 13) -----------------------------------------------------------------
# Each part the rev B design (sections 3, 4a and 5) or a task's carry names, by reference:
# (MPN, Manufacturer) on PCBWay's turnkey BOM, the order.
REVB_LINES = {
    "U3": ("TPS7A4901DGNT", "Texas Instruments"),           # packaging twin (design 5)
    "U5": ("SN74LVC541APWT", "Texas Instruments"),          # packaging twin
    "U8": ("SN74AHCT541PWRG3", "Texas Instruments"),        # packaging twin
    "D4": ("BAT54SLT1G", "onsemi"),                         # BAT54S -> BAT54SLT1G
    "D49": ("BAT54SLT1G", "onsemi"),                        # the reward witness clamp (L124)
    "F4": ("1206L110THYR", "Littelfuse"),                   # not re-rated (ruling 145)
    "C54": ("GRM1885C1H122JA01D", "Murata"),                # C0G 5 % (ECO item 3)
    "C55": ("GRM1885C1H102JA01D", "Murata"),
    "C56": ("GRM1885C1H152JA01D", "Murata"),
    "C57": ("GRM1885C1H221JA01D", "Murata"),
    "R63": ("RT0603BRD0719K6L", "YAGEO"),                   # 19.6k 0.1 % (ECO item 2)
    "R47": ("RT0603BRD0711KL", "YAGEO"),                    # 11.0k 0.1 % (ECO item 4c)
    "D29": ("BAV199LT1G", "onsemi"),                        # ECO item 7
    "D30": ("BAV199LT1G", "onsemi"),
    "J19": ("618037231421", "Wurth Elektronik"),            # design 3 (the user, 2026-12-07)
    "U4": ("ADP7182AUJZ-R7", "Analog Devices"),             # TPS7A3001's replacement (4a.3)
    "U75": ("SN74AHCT540PWR", "Texas Instruments"),         # L71
    "D40": ("APT1608EC", "Kingbright"),                     # the LED (R12, L45)
    "R179": ("0603WAF2370T5E", "UNI-ROYAL"),                # 237 R (L71)
    "R264": ("0603WAF1000T5E", "UNI-ROYAL"),                # 100 R (L124)
    "R265": ("WR06X1502FTL", "Walsin"),                     # 15k 1 % (L124)
    "R239": ("RC0603FR-0747KL", "YAGEO"),                   # 47k 1 % (L54)
    "R3": ("0603WAF1153T5E", "UNI-ROYAL"),                  # 115k (L54)
    "R4": ("0603WAF1302T5E", "UNI-ROYAL"),                  # 13.0k (L54)
}
# Rev A parts rev B removes (design 3.2): no line may order them.
GONE_MPNS = ("ADG1206", "MUX506", "MCP23017", "KT-0603R", "TPS7A3001", "L717SDC37")


def revb_line_faults(bom: list[dict]) -> list[str]:
    """What is wrong with a PCBWay BOM against rev B's lines (test_bom_revb_lines)."""
    faults = []
    by_ref = {x: r for r in bom for x in refs(r["Designator"])}
    for ref, want in REVB_LINES.items():
        got = (by_ref[ref]["MPN"], by_ref[ref]["Manufacturer"]) if ref in by_ref else None
        if got != want:
            faults.append(f"{ref}: {got}, not {want}")
    for r in bom:
        if r["MPN"].startswith(GONE_MPNS):
            faults.append(f"{r['Designator']}: {r['MPN']} is a part rev B removed")
        if r["Substitutes"] not in ("Yes", "No"):
            faults.append(f"{r['Designator']}: Substitutes {r['Substitutes']!r}")
    acsl = sorted((x for x, r in by_ref.items() if r["MPN"].startswith("ACSL-6400")), key=ef._key)
    if acsl != [f"U{n}" for n in range(56, 62)]:
        faults.append(f"ACSL-6400 on {acsl}, not U56-U61")
    # the twins name the other reel, so a buyer may take either (ruling 147)
    for ref, other in (("U3", "TPS7A4901DGNR"), ("U5", "SN74LVC541APWR"),
                       ("U8", "SN74AHCT541PWR")):
        if ref in by_ref and other not in by_ref[ref]["Description"]:
            faults.append(f"{ref}: its Description does not name {other}")
    # the C0G parts allow a substitute, but only a C0G one
    for ref in ("C54", "C55", "C56", "C57"):
        r = by_ref.get(ref, {})
        if not (r.get("Substitutes") == "Yes" and "C0G" in r.get("Description", "")
                and "5%" in r.get("Description", "")):
            faults.append(f"{ref}: not a C0G 5 % line with substitutes")
    return faults


def test_bom_revb_lines():
    """Task 13's lines: every rev B part the design or a carry names is on PCBWay's BOM by its
    MPN; no line orders a part rev B removed; ACSL-6400 is on U56-U61 only, not U64 (gone in
    rev B, design 3.2; ruling 146); every line has its Substitutes cell."""
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    assert revb_line_faults(bom) == []
    assert "U64" not in {x for r in bom for x in refs(r["Designator"])}


def test_bom_revb_lines_fails_on_rev_a_lines():
    """The control for the test above, on the committed BOM: F4 put back to rev A's
    1206L110-C, a MCP23017 line added, U64 given an ACSL-6400 and one Substitutes cell
    blanked are each caught."""
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    f4 = next(i for i, r in enumerate(bom) if "F4" in refs(r["Designator"]))
    acsl = next(i for i, r in enumerate(bom) if r["MPN"] == "ACSL-6400-00TE")
    bad = [dict(r) for r in bom]
    bad[f4]["MPN"] = "1206L110-C"
    bad[acsl]["Designator"] += ",U64"
    bad[0]["Substitutes"] = ""
    bad.append(dict(bom[-1], Designator="U67", MPN="MCP23017-E/SO", Manufacturer="Microchip"))
    faults = revb_line_faults(bad)
    assert any(f.startswith("F4:") for f in faults)
    assert any("MCP23017" in f for f in faults)
    assert any(f.startswith("ACSL-6400 on") for f in faults)
    assert any("Substitutes ''" in f for f in faults)


def test_parts_map_led_row_is_apt1608ec():
    """R12 (L51) and L45: the LED row is Kingbright APT1608EC, pin 1 the cathode
    (datasheet-params.toml [apt1608ec]), for every LED on the board, with its LCSC part."""
    led = [r for r in rows(FAB / "jlc-parts.csv") if r["Value"] == "LED"]
    assert len(led) == 1
    r = led[0]
    assert (r["Manufacturer"], r["MPN"], r["LCSC Part #"], r["Rotation check"]) == (
        "Kingbright", "APT1608EC", "C5554143", "yes")
    assert "cathode" in r["Note"].lower()
    src = {x: row for row in rows(FAB / "breakout-sourcing-jlc.csv") for x in refs(row["Designators"])}
    leds = sorted((x for x, row in src.items() if row["Value"] == "LED"), key=ef._key)
    assert leds == ["D40", "D41", "D42", "D43", "D47", "D48"]
    assert {src[x]["MPN"] for x in leds} == {"APT1608EC"}
    cpl = {row["Designator"] for row in rows(FAB / "breakout-cpl-jlc.csv")}
    assert set(leds) <= cpl


def test_parts_map_gives_one_spec_per_mpn():
    """Two map rows on one MPN give the same Spec (the export refuses otherwise; task 13 found
    0603WAF1002T5E on the "10.0k" and "10k" rows with two)."""
    specs: dict = {}
    for r in rows(FAB / "jlc-parts.csv"):
        if r["MPN"]:
            specs.setdefault((r["MPN"], r["Manufacturer"]), set()).add(r["Spec"])
    assert {k: v for k, v in specs.items() if len(v) > 1} == {}


def test_pcbway_refuses_one_mpn_with_two_specs(tmp_path):
    """A fix from wl-shook 22a401d, carried through wl-pcbr: the first row's Spec used to
    become the line's Description and the other's was dropped without a word."""
    parts = [{"Reference": "R1", "Value": "10.0k", "Footprint": "L:R_0603_1608Metric", "DNP": ""},
             {"Reference": "R2", "Value": "10k", "Footprint": "L:R_0603_1608Metric", "DNP": ""}]
    pos = [{"Ref": r, "PosX": "1", "PosY": "2", "Side": "top", "Rot": "0"} for r in ("R1", "R2")]
    row = {"Footprint": "R_0603*", "Placement": "jlc", "MPN": "0603WAF1002T5E",
           "Manufacturer": "UNI-ROYAL", "Note": "", "PCBWay": "", "Substitutes": "Yes"}
    pmap = [dict(row, Value="10.0k", Spec="10.0k ohm, 1%"), dict(row, Value="10k", Spec="10k ohm, 1%")]
    with pytest.raises(ef.FabError, match="two Specs"):
        ef.pcbway(parts, pmap, pos, {"R1": "SMD", "R2": "SMD"}, tmp_path)
    pmap[1]["Spec"] = "10.0k ohm, 1%"
    got = ef.pcbway(parts, pmap, pos, {"R1": "SMD", "R2": "SMD"}, tmp_path)
    assert got["pcbway_lines"] == 1 and got["pcbway_parts"] == 2


def test_read_map_refuses_pending_and_pcbway_reads_no_mpn_as_none(tmp_path):
    """Fixes from wl-shook fe8cb53, carried through wl-pcbr 087101a and ca60f10: a PENDING
    marker stops the run; "NO MPN" is no MPN on PCBWay's line, flagged, never ordered."""
    head = "Value,Footprint,LCSC Part #,Library,Manufacturer,MPN,JLC MPN,Placement,Rotation check,Note,Substitutes,Spec,PCBWay\n"
    m = tmp_path / "map.csv"
    m.write_text(head + "10k,R_0603*,,,,PENDING,,jlc,,,No,,\n")
    with pytest.raises(ef.FabError, match="PENDING"):
        ef.read_map(m)
    m.write_text(head + "10k,R_0603*,,,,NO MPN,,jlc,,why,No,,\n")
    pmap = ef.read_map(m)
    part = [{"Reference": "R1", "Value": "10k", "Footprint": "L:R_0603_1608Metric", "DNP": ""}]
    pos = [{"Ref": "R1", "PosX": "1", "PosY": "2", "Side": "top", "Rot": "0"}]
    got = ef.pcbway(part, pmap, pos, {"R1": "SMD"}, tmp_path)
    line = rows(tmp_path / "breakout-bom-pcbway.csv")[0]
    assert got["pcbway_no_mpn"] == ["R1"] and line["MPN"] == ""
    assert line["Description"].startswith("NO MPN")


def test_kinds_name_jumpers_and_trimmers():
    """A fix from wl-shook 0f58962, carried through wl-pcbr 2512e60."""
    assert (ef.KINDS["JP"], ef.KINDS["RV"]) == ("Jumper", "Trimmer")


# ---- the six copper layers and the centroid's origin (task 13) --------------------------------
BOARD = ROOT / "hardware" / "breakout" / "breakout.kicad_pcb"


def test_every_copper_layer_of_the_board_has_a_gerber():
    """Rev B is six copper layers (the user, 2026-12-12): every copper layer the committed
    board declares is plotted, to its own file, and is in the committed file set."""
    have = ef.copper_layers(BOARD.read_text())
    assert have == ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
    assert sorted(have) == sorted(ef.COPPER) and set(have) <= set(ef.LAYERS)
    for layer in have:
        f = f"gerber/breakout-{ef.GERBERS[layer]}"
        assert f in ef.expected_files() and (FAB / f).is_file(), f
    ef.check_copper(BOARD.read_text())


def test_check_copper_refuses_a_layer_without_a_gerber():
    """The control: the committed board with In4.Cu taken off what is plotted, and the
    committed board with a seventh copper layer, are both refused."""
    text = BOARD.read_text()
    more = text.replace('\t\t(2 "B.Cu" signal)\n', '\t\t(12 "In5.Cu" signal)\n\t\t(2 "B.Cu" signal)\n', 1)
    assert more != text
    with pytest.raises(ef.FabError, match="In5.Cu"):
        ef.check_copper(more)
    fewer = text.replace('\t\t(10 "In4.Cu" power)\n', "", 1)
    assert fewer != text
    with pytest.raises(ef.FabError, match="copper layers"):
        ef.check_copper(fewer)


def test_pcbway_centroid_is_from_the_lower_left_corner():
    """PCBWay measures the centroid from the board's lower-left corner, x right and y up
    (ruling 144). The committed board's outline is (0, 0) to (425, 180) in KiCad's frame, y
    down, so its lower-left is (0, 180); every PCBWay centroid lies on the board."""
    assert ef.outline_lower_left(BOARD.read_text()) == (0.0, 180.0)
    for r in rows(FAB / "breakout-cpl-pcbway.csv"):
        x, y = float(r["Mid X"][:-2]), float(r["Mid Y"][:-2])
        assert 0 <= x <= 425 and 0 <= y <= 180, r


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
    # rev B: 12 DNP and 27 bare pads or net ties (TP1-TP23, NT1-NT4)
    assert len(off) == 39 and len(way) == 514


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
           "J52", "J53"}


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


def test_j19_is_the_wurth_part():
    """J19 is Wurth 618037231421 (rev B design 3, the user's of 2026-12-07: stocked, where
    Amphenol L717SDC37P1BCH4F is stocked nowhere), whose flange front face is 10.22 +/-0.2 mm
    against the footprint's 10.30 (fab/README.md 1c). No substitutes; hand-fit at JLCPCB."""
    way = {x: r for r in rows(FAB / "breakout-bom-pcbway.csv") for x in refs(r["Designator"])}
    j19 = way["J19"]
    assert (j19["MPN"], j19["Manufacturer"], j19["Substitutes"], j19["Type"]) == (
        "618037231421", "Wurth Elektronik", "No", "THT")
    assert "2.84 mm rows" in j19["Description"] and "4-40" in j19["Description"]
    src = {r: row for row in rows(FAB / "breakout-sourcing-jlc.csv")
           for r in refs(row["Designators"])}
    assert src["J19"]["Placement"] == "hand-fit"
    jlc = {r for row in rows(FAB / "breakout-bom-jlc.csv") for r in refs(row["Designator"])}
    assert "J19" not in jlc
    assert "L717SDC37" not in (FAB / "breakout-bom-pcbway.csv").read_text()


def test_pcbway_substitutes_rule():
    """The rule of fab/README.md §1b: Yes for the generic headers and for the generic
    passives, each with the specification a substitute must meet; No for every IC, diode,
    fuse, connector with a named part, converter and locked or precision passive."""
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    by_ref = {x: r for r in bom for x in refs(r["Designator"])}
    locked = {"C161", "C162", "L1"}
    # rev B: nine 10.0k, six 19.6k and one 11.0k, all 0.1 % thin film
    precision = {x for x, r in by_ref.items() if r["MPN"].startswith("RT0603BRD")}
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
    for x in ("C162", "C161", "L1", "F4", "F1", "U3", "U4", "U56", "U65", "J2", "J5", "U2",
              "U63", "J19", "D4", "D29", "D40", "R47", "R63"):
        assert by_ref[x]["Substitutes"] == "No", x
    assert "C0G" in by_ref["C48"]["Description"] and "X7R" in by_ref["C1"]["Description"]
    assert all("C0G" in by_ref[x]["Description"] for x in ("C54", "C55", "C56", "C57"))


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
    """PCBWay's centroid lists the surface-mount parts (its file requirements) and, from rev
    B's Task 7, the through-hole parts on the underside, Layer Bottom (AMD1 §4's side
    column); a through-hole part on the top is not in it. Each is where KiCad's position
    file puts it (one position file feeds JLCPCB's CPL too), measured from the board's
    lower-left corner, (0, 180) in KiCad's frame (ruling 144): the same x, and y 180 mm
    more than the position file's PosY."""
    bom = rows(FAB / "breakout-bom-pcbway.csv")
    pos = {r["Ref"]: r for r in rows(FAB / "breakout-pos.csv")}
    smd = {x for r in bom if r["Type"] == "SMD" for x in refs(r["Designator"])}
    under = {x for r in bom if r["Type"] == "THT" for x in refs(r["Designator"])
             if x in pos and pos[x]["Side"] == "bottom"}
    cpl = rows(FAB / "breakout-cpl-pcbway.csv")
    assert [r["Designator"] for r in cpl] == sorted(smd | under, key=ef._key)
    jlc = {r["Designator"]: r for r in rows(FAB / "breakout-cpl-jlc.csv")}
    for r in cpl:
        p = pos[r["Designator"]]
        assert r["Layer"] == ("Top" if p["Side"] == "top" else "Bottom"), r
        assert (r["Rotation"], r["Mid X"]) == (f"{float(p['Rot']):g}", f"{float(p['PosX']):.4f}mm")
        assert abs(float(r["Mid Y"][:-2]) - float(p["PosY"]) - 180.0) < 1e-6
        j = jlc.get(r["Designator"])
        if j is not None:
            assert (r["Layer"], r["Rotation"], r["Mid X"]) == (j["Layer"], j["Rotation"],
                                                               j["Mid X"])
    for x in under:
        assert next(c for c in cpl if c["Designator"] == x)["Layer"] == "Bottom"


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
    gerbers = [f for f in ef.GERBER_FILES
               if f.endswith((".gtl", ".g1", ".g2", ".g3", ".g4", ".gbl"))]
    assert len(gerbers) == 6, "six copper layers"
    for f in gerbers:
        assert "FileFunction,Copper" in (out / "gerber" / f).read_text()[:2000], f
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
