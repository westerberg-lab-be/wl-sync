"""The committed BOMs must describe exactly the board the netlist describes.

WHY THIS EXISTS. `hardware/breakout/breakout-bom.csv` and `breakout-bom-order.csv` are
hand-maintained -- no generator writes them -- while every part on the board is generated.
Nothing connected the two. Through the 2026-08-16 parametric-audit implementation the BOMs
were kept correct by running this comparison by hand after each change, which is exactly
the kind of discipline that works until the person doing it stops.

The failure mode is quiet and expensive: a value corrected in the schematic but not the
BOM builds the wrong board, and no ERC, netlist checker or test in this repo would say a
word. `netlist-contract.json` already records every reference and its value, so the
comparison is free.

Reads the same committed snapshot `test_netlist.py` does, so it runs unconditionally in
CI with no KiCad dependency.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

HW = Path(__file__).parents[2] / "hardware" / "breakout"
SNAPSHOT = HW / "netlist-contract.json"
BOMS = [HW / "breakout-bom.csv", HW / "breakout-bom-order.csv"]

_REF_RE = re.compile(r"^([A-Za-z#]+)(\d+)$")


def _expand(refs: str) -> set[str]:
    """"R1,R3-R5" -> {R1, R3, R4, R5}. Ranges are inclusive and must share a prefix --
    a malformed range raises rather than silently yielding nothing, since a range that
    quietly expanded to the empty set would make this whole comparison vacuous."""
    out: set[str] = set()
    for part in (p.strip() for p in refs.split(",")):
        if not part:
            continue
        if "-" not in part:
            out.add(part)
            continue
        lo, hi = part.split("-", 1)
        m_lo, m_hi = _REF_RE.match(lo), _REF_RE.match(hi)
        assert m_lo and m_hi, f"malformed reference range {part!r}"
        assert m_lo.group(1) == m_hi.group(1), f"reference range {part!r} spans two prefixes"
        out |= {f"{m_lo.group(1)}{n}" for n in range(int(m_lo.group(2)), int(m_hi.group(2)) + 1)}
    return out


@pytest.fixture(scope="module")
def netlist_values() -> dict[str, str]:
    values = json.loads(SNAPSHOT.read_text())["component_values"]
    # #PWR flags are schematic annotations, not orderable parts.
    return {r: v for r, v in values.items() if not r.startswith("#")}


@pytest.mark.parametrize("bom_path", BOMS, ids=lambda p: p.name)
def test_bom_matches_netlist(bom_path, netlist_values):
    with bom_path.open() as fh:
        rows = list(csv.DictReader(fh))
    assert rows, f"{bom_path.name} is empty"

    bom: dict[str, str] = {}
    duplicates = []
    for row in rows:
        for ref in _expand(row["Reference"]):
            if ref in bom:
                duplicates.append(ref)
            bom[ref] = row["Value"]
    assert not duplicates, (
        f"{bom_path.name}: reference(s) {sorted(set(duplicates))} appear in more than one "
        f"row -- a part cannot be ordered as two different things"
    )

    missing = sorted(set(netlist_values) - set(bom))
    extra = sorted(set(bom) - set(netlist_values))
    mismatched = {
        r: (netlist_values[r], bom[r])
        for r in sorted(set(netlist_values) & set(bom))
        if netlist_values[r] != bom[r]
    }
    assert not missing, (
        f"{bom_path.name}: {len(missing)} part(s) on the board are absent from the BOM: "
        f"{missing} -- they would not be ordered"
    )
    assert not extra, (
        f"{bom_path.name}: {len(extra)} BOM line(s) name references that are not on the "
        f"board: {extra} -- stale rows from a part that was renamed or removed"
    )
    assert not mismatched, (
        f"{bom_path.name}: {len(mismatched)} part(s) have a different value in the BOM "
        f"than on the board: "
        + "; ".join(f"{r}: board={b!r} bom={m!r}" for r, (b, m) in mismatched.items())
        + " -- the schematic was corrected and the BOM was not, or vice versa"
    )


def test_bom_check_fires_on_a_value_that_drifted(netlist_values):
    """Negative control: the comparison must actually catch a value edited on one side
    only. Built by corrupting the BOM's own parsed form rather than the file."""
    board = dict(netlist_values)
    bom = dict(netlist_values)
    victim = next(r for r in sorted(bom) if r.startswith("R"))
    bom[victim] = "999k"
    mismatched = {r: (board[r], bom[r]) for r in board if board[r] != bom[r]}
    assert mismatched == {victim: (board[victim], "999k")}


def test_bom_check_fires_on_a_missing_part(netlist_values):
    """Negative control: a part on the board with no BOM line."""
    board = dict(netlist_values)
    bom = dict(netlist_values)
    victim = next(r for r in sorted(bom) if r.startswith("U"))
    del bom[victim]
    assert sorted(set(board) - set(bom)) == [victim]


# ---------------------------------------------------------------------------
# Sourcing columns (added 2026-08-16)
#
# WHY THIS EXISTS, SEPARATELY FROM THE Reference/Value COMPARISON ABOVE. That comparison
# reads two columns and ignores the other three. `breakout-bom.csv` is documented as the
# literal, unedited `kicad-cli sch export bom` output -- and it is not: 18 rows carry
# hand-added MPN/Manufacturer/Qty that the raw export emits BLANK.
#
# So the file looks regenerable and is not. Re-running the documented command wipes all 18
# rows silently, and every check in this repo still passes: the References and Values are
# untouched, so the comparison above says nothing, and no ERC or netlist checker reads a BOM
# at all. That happened on 2026-08-16 while regenerating for the frame-time inputs, and was
# caught by eye during diff review rather than by anything automatic -- which is precisely
# the "discipline that works until the person doing it stops" this module's own docstring
# opens by naming. The cost of missing it is ordering 17 panel connectors with no part
# number.
#
# The BNC rule is DERIVED, not a pinned list of references, so a future dual-BNC body
# inherits the requirement instead of quietly becoming an 18th exception.
# ---------------------------------------------------------------------------
RAW_BOM = HW / "breakout-bom.csv"
ORDER_BOM = HW / "breakout-bom-order.csv"

BNC_DUAL_FOOTPRINT = "wl-sync:BNC_Dual_RA_Isolated"
BNC_DUAL_SOURCING = ("031-6575", "Amphenol RF", "1")

# The one row whose sourcing data no footprint rule implies -- the supply inlet header,
# which is a generic part deliberately not locked to an MPN. Pinned by reference because it
# genuinely is a one-off, not because the rule was too hard to write.
ONE_OFF_SOURCING = {
    "J1": ("GENERIC - not a locked MPN", "Sullins/TE/Molex/Amphenol/Wurth", "1"),
    # Layout task L1, 2026-11-20. U63's EN 55032 class A input filter: three parts whose
    # RATINGS are the design (a 2 kV capacitor across an isolation barrier, a 50 V one on a
    # 5 V rail, a 1.2 A inductor), so each is a locked MPN and a re-export that blanked
    # them would turn "220pF/2kV" back into something a buyer reads as an ordinary 220 pF.
    # Values and packages: Traco "TMR 1(SM) Series -- EMI Consideration", rev. 2021-12-15,
    # p.1, row TMR 1-05xx (hardware/datasheet-params.toml [tmr_1_0511]).
    "C161": ("C3225X7R1H475K250AB", "TDK", "1"),
    "C162": ("C1808C221KGRACTU", "KEMET", "1"),
    "L1": ("SDR0302-4R7ML", "Bourns", "1"),
    # Ruling R2's DB37 shell position: DNP by default, so Qty 0, with both populate options.
    "R224": ("DNP (RC0603JR-070RL or RC0603FR-0710RL)", "Yageo", "0"),
}

# Backstop: the total number of rows carrying ANY sourcing data. Catches a row losing its
# data even if some future rule change stops covering it. If you ADD sourcing data to a new
# row, bump this deliberately -- same pinned-baseline idiom as check_breakout_power_netlist
# .py's own RAIL_BYPASS_EXPECTED and this board's own ERC warning count.
# 19 since 2026-10-18: J57, the task-PC line-out's dual BNC (line-out-and-pfi-copy.md).
# 23 since 2026-11-20: C161, C162, L1 (U63's input filter) and R224 (ruling R2's DB37
# shell position) -- layout task L1; see ONE_OFF_SOURCING above.
# 19 since rev B (task 13, 2026-12-13): rev B drops four dual BNC bodies, J37, J39 and J41
# (Intan analog outputs 3-8, with the mux bank) and J48 (U64's Intan opto outs), design 3's
# table, so 14 bodies and the five one-offs.
# 13 since rev B three-sided (task 2, 2026-12-13): six more dual BNC bodies go, J20, J22, J24
# and J26 (the booth sensors, now DAC-fed), J29 (misc 2 and 3, now the internal line-out
# taps) and J57 (the line-out): 8 bodies and the five one-offs.
# 15 since rev B three-sided (task 3, 2026-12-16): the camera-PC copy bodies J58 and J59.
# 31 since rev B three-sided (task 4, 2026-12-16): the booth-fiber sheet's 16 locked parts,
# C188/C189 (15 pF C0G), J60, L2, Q1/Q2, the 0.1 % R286.. and R287.. rows, R299/R301, SW1,
# U78, U79, U80/U81, U82, U83, U84/U85, U86 and Y1. Its generic passives carry none.
# 36 since Task 4 fix round 2 (2026-12-16): D50 (BAV199LT1G), U87 (LM4040), U88/U89 (TMUX6234),
# U90 (74HCT123D) and U91 (OPA192). The gate's and the clamp's passives are generic.
# 41 since Task 4 fix round 3 (2026-12-16): R304, R310 and R311 move to their own locked 1 % rows
# (the stack-ups assume 1 %), and the clamp's new R312 and R313 are locked 1 % parts.
# 43 since Task 4 fix round 4 (2026-12-16): R314 (DAC_MISO's pull-up, 18k) and R315/R316 (the
# SYNC pull-ups, 10k) on locked 1 % rows; their sizing assumes 1 %.
# 51 since rev B three-sided Task 5 (2026-12-16): J6 goes (its reward and frame-time ports are on
# fiber); nine locked rows come: C229 and U95 (DNP, Qty 0), R265 (2.2k, now RC0603FR-132K2L), R321,
# R329, R334/R335, U102 (LM339BIDR), U103 (LM4040 2.048 V) and J61 (the status port's USB-B).
# 56 since Task 5 fix round 1 (2026-12-16): the R334/R335 row goes with the RC hold; six locked rows
# come: R328 (8.87k 0.1 %), R330 (7.87k 0.1 %), R333 (150k 1 %), U104 (TPS22918DBVR), U105
# (TLV803EA42RDBZR) and U106 (USBLC6-2SC6). R329's row becomes R327/R329 at 10.7k 0.1 %.
# 57 since fix round 2 (2026-12-16): C240 (3.3 nF C0G, GRM1885C1H332JA01D) comes; R327 and R328
# move onto the existing 8.87k and 7.32k rows, and U107 joins U106's row.
# 58 since Task 6 (2026-12-16): Q9 (AO3401A, +5V_FIB's reverse-polarity PFET) comes; F6 joins F4's
# row, R341 a generic 10k row and TP24 a bare pad. Fix before review (2026-12-19): Q9 becomes the
# SQD50P04-09L and Q10 (D3's place) joins its row; R342 joins the 10k row; the generic 249 row merges
# into the 301 row (ruling 161 (l)). Still 58.
# 55 since Task 5b item 1 (2026-12-19): the status USB adapter leaves (ruling 162 (b)): J61's row and
# the U106/U107 row go, and R321 (now 2.2k 1 % to +3V3) joins R265's locked 2.2k row.
# 58 since Task 5b item 3 (2026-12-19, ruling 162 (d)): the hub link's AFBR-1624Z (U109), AFBR-2624Z
# (U110) and their SDR0302-1R0ML inductors (L3, L4) come; R303's row goes (generic, no count), U84,
# U86, Q1 and R299 leave their locked rows, which stay.
# 70 since Task 5b item 4 (2026-12-19, ruling 162 (e)): twelve DNP rows (Qty 0, "spare, DNP") for the
# spare fiber positions U111-U114 and their networks: U111, U112, U113, U114, L5/L6, the 10 uF and
# 100 nF rows, R345, R346, R347, R348 and Q11, each with its fit-if-wanted part named.
# 75 since Task 5b item 5 (2026-12-19, ruling 162 (f)): the reconstruction filters' U115 (OPA4192IDR),
# R349-R358 (RC0603FR-0710KL), and the C0G rows C257/C259/C261/C263 (GRM1885C1H222JA01D),
# C258/C260/C262/C264 (GRM1885C1H102JA01D) and C265/C266 (GRM1885C1H471JA01D).
# 76 since Task 5b fix round 1: R357/R358 at 15k on their own row (RC0603FR-0715KL).
# Still 76 after Task 5c (ruling 174): R39/R41 (10k) and C49/C51 (1nF C0G) join the locked
# RC0603FR-0710KL and GRM1885C1H102JA01D rows; their generic 1.6k and 6.8nF rows go.
# 82 since Task 5d (ruling 178): U116 (DAC81404), U117 (TMUX6234), U118/U119 (OPA4192), R359 with
# R361-R364 (RC0603FR-0710KL), C276/C278 (GRM1885C1H222JA01D) and C277/C279 (GRM1885C1H102JA01D),
# each on its own Task 5d row.
# 96 since Task 5g (ruling 192): U120, U121/U125, U122, U123/U124, C282/C283, C284/C291, R24, R339,
# R369-R372, the 10k row and R378. The dial SW2, C285-C290 and R377 carry none in this file.
# 97 since Task 5g fix round 3: C149 joins C220/C221, the 22 nF C0G row, locked now (0805, TDK).
# 110 since Task 5h (ruling 193): C294, C295, C296, D55/D58/D61, R380/R381/R389, R382, R383/R384, R386,
# R387, R388, R390, U128 and U129, each on its own Task 5h row.
# 111 since Task 5i (ruling 197): R191, 953k, has an order code (ERJ-3EKF9533V).
# 113 since Task 5j (ruling 199): C302 (27 pF) and R404/R405 (200k), each on its own row.
# 115 since Task 5k (ruling 200): C309/C310 (33 nF C0G) and J62.
# 116 since Task 5l (ruling 201): J63.
SOURCED_ROW_COUNT = 116


def _sourcing(row: dict[str, str]) -> tuple[str, str, str]:
    return (row["MPN"].strip(), row["Manufacturer"].strip(), row["Qty"].strip())


@pytest.fixture(scope="module")
def raw_bom_rows() -> list[dict[str, str]]:
    with RAW_BOM.open() as fh:
        return list(csv.DictReader(fh))


def test_bnc_bodies_keep_their_sourcing_columns(raw_bom_rows):
    bnc_rows = [r for r in raw_bom_rows if r["Footprint"] == BNC_DUAL_FOOTPRINT]
    assert bnc_rows, (
        f"{RAW_BOM.name}: no rows with footprint {BNC_DUAL_FOOTPRINT!r} -- either the panel "
        f"connectors were removed from the board or this test's own rule has gone stale, "
        f"and either way it is no longer checking anything"
    )
    blanked = {r["Reference"]: _sourcing(r) for r in bnc_rows if _sourcing(r) != BNC_DUAL_SOURCING}
    assert not blanked, (
        f"{RAW_BOM.name}: {len(blanked)} dual-BNC row(s) do not carry the expected "
        f"MPN/Manufacturer/Qty {BNC_DUAL_SOURCING}: {blanked}. `kicad-cli sch export bom` "
        f"emits these three columns BLANK, so this is what a wholesale re-export looks "
        f"like. Restore them, or edit the Reference/Value cells in place instead of "
        f"re-exporting -- see hardware/README.md, 'BOM and procurement'."
    )


def test_one_off_sourcing_rows_survive(raw_bom_rows):
    by_ref = {r["Reference"]: r for r in raw_bom_rows}
    wrong = {
        ref: _sourcing(by_ref[ref])
        for ref, expected in ONE_OFF_SOURCING.items()
        if ref in by_ref and _sourcing(by_ref[ref]) != expected
    }
    missing = sorted(set(ONE_OFF_SOURCING) - set(by_ref))
    assert not missing, f"{RAW_BOM.name}: expected sourcing row(s) {missing} are absent entirely"
    assert not wrong, (
        f"{RAW_BOM.name}: {len(wrong)} hand-sourced row(s) lost or changed their "
        f"MPN/Manufacturer/Qty: {wrong} (expected {ONE_OFF_SOURCING}) -- the signature of a "
        f"wholesale re-export"
    )


def test_sourced_row_count_is_pinned(raw_bom_rows):
    sourced = [r["Reference"] for r in raw_bom_rows if any(_sourcing(r))]
    assert len(sourced) == SOURCED_ROW_COUNT, (
        f"{RAW_BOM.name}: {len(sourced)} row(s) carry sourcing data, expected "
        f"{SOURCED_ROW_COUNT}: {sorted(sourced)}. FEWER means a re-export or an edit blanked "
        f"them -- restore before committing. MORE means sourcing data was added, which is "
        f"fine: bump SOURCED_ROW_COUNT deliberately, in the same commit."
    )


def test_order_bom_rows_all_carry_an_order_code():
    """`breakout-bom-order.csv` is the file you actually purchase from, and unlike the raw
    BOM no part of it is machine-generated. A row with no Order Code is a part nobody can
    buy -- the same class of defect, one file over."""
    with ORDER_BOM.open() as fh:
        rows = list(csv.DictReader(fh))
    assert rows, f"{ORDER_BOM.name} is empty"
    blank = sorted(r["Reference"][:40] for r in rows if not r["Order Code"].strip())
    assert not blank, (
        f"{ORDER_BOM.name}: {len(blank)} row(s) have no Order Code: {blank} -- this is the "
        f"file procurement buys from, so a blank cell is an unorderable part"
    )


def test_sourcing_check_fires_on_a_wholesale_re_export(raw_bom_rows):
    """Negative control, and it reproduces the exact 2026-08-16 near-miss rather than an
    invented one: `kicad-cli sch export bom` blanks MPN/Manufacturer/Qty on every row.
    Built by corrupting the parsed form, not the committed file."""
    reexported = [{**r, "MPN": "", "Manufacturer": "", "Qty": ""} for r in raw_bom_rows]

    # Every check above must fire on it, or it is guarding nothing.
    bnc_blanked = [
        r for r in reexported
        if r["Footprint"] == BNC_DUAL_FOOTPRINT and _sourcing(r) != BNC_DUAL_SOURCING
    ]
    # 18 bodies since 2026-10-18, when J57 (the task-PC line-out) joined the 17; 14 in rev B;
    # 8 since rev B three-sided (task 2); 10 with the camera-copy bodies J58, J59 (task 3); 9 since
    # Task 5 took J6 (its ports went to fiber).
    assert len(bnc_blanked) == 9, f"expected all 9 dual-BNC rows blanked, got {len(bnc_blanked)}"

    by_ref = {r["Reference"]: r for r in reexported}
    assert all(_sourcing(by_ref[ref]) != exp for ref, exp in ONE_OFF_SOURCING.items())
    assert len([r for r in reexported if any(_sourcing(r))]) == 0 != SOURCED_ROW_COUNT

    # And the Reference/Value comparison must NOT fire -- that is the whole problem: the
    # existing test stays green through a re-export, which is why these exist.
    assert [r["Reference"] for r in reexported] == [r["Reference"] for r in raw_bom_rows]
    assert [r["Value"] for r in reexported] == [r["Value"] for r in raw_bom_rows]


# --- the fab README's +5 V LED resistor values (Task 6 fix round 1, 2026-12-19) --------------
# fab/README.md §5a goes to the assembler with the BOMs. After Q10 replaced D3 its 249 R / 237 R
# survived there, and 237 R at R179 would drive the ACSL's LED at 16.3 mA, over its 15 mA absolute
# maximum. The values it states must be the BOM's.
FAB_README = HW / "fab" / "README.md"
SUNK_LED_REFS = [f"R{n}" for n in range(122, 170, 2)] + ["R173"]


def _bom_value_by_ref(bom_path: Path) -> dict[str, str]:
    out = {}
    with bom_path.open(newline="") as f:
        for row in csv.DictReader(f):
            for ref in _expand(row["Reference"]):
                out[ref] = row["Value"]
    return out


def _check_fab_readme_led_resistors(text: str, bom: dict[str, str]) -> dict:
    sec = text[text.index("### 5a."):]
    sec = sec[:sec.index("\n### ", 1)] if "\n### " in sec[1:] else sec
    flat = " ".join(sec.split())
    m_sink = re.search(r"(\d+) through (\d+) Ω sunk", flat)
    m_src = re.search(r"`R179`, (\d+) Ω sourced", flat)
    m_stand = re.search(r"\*\*`R179` stands at (\d+) Ω\*\*", flat)
    m_sunk = re.search(r"sunk LEDs at \*\*(\d+) Ω\*\*", flat)
    assert m_sink and m_src and m_stand and m_sunk, "fab README §5a no longer states the +5 V LED resistors"
    sunk_vals = {bom[r] for r in SUNK_LED_REFS}
    assert len(sunk_vals) == 1, f"the sunk LED resistors carry {sorted(sunk_vals)} in the BOM"
    (sunk,) = sunk_vals
    assert int(m_sink.group(1)) == len(SUNK_LED_REFS)
    for label, got in (("sunk LEDs", m_sink.group(2)), ("sunk LEDs (window)", m_sunk.group(1))):
        assert got == sunk, f"fab README §5a gives the {label} {got} Ω, the BOM {sunk}"
    for label, got in (("R179 (sourced)", m_src.group(1)), ("R179 (stands at)", m_stand.group(1))):
        assert got == bom["R179"], f"fab README §5a gives {label} {got} Ω, the BOM {bom['R179']}"
    return {"sunk": sunk, "R179": bom["R179"]}


@pytest.mark.parametrize("bom_path", BOMS, ids=lambda p: p.name)
def test_fab_readme_led_resistors_match_the_bom(bom_path):
    got = _check_fab_readme_led_resistors(FAB_README.read_text(), _bom_value_by_ref(bom_path))
    assert got == {"sunk": "301", "R179": "274"}


def test_fab_readme_led_resistors_fire_on_the_d3_era_text():
    """§5a as it stood before fix round 1: 249 Ω sunk, R179 237 Ω."""
    text = FAB_README.read_text()
    old = (text.replace("25 through 301 Ω", "25 through 249 Ω").replace("`R179`, 274 Ω", "`R179`, 237 Ω"))
    with pytest.raises(AssertionError, match=r"gives the sunk LEDs 249 Ω, the BOM 301"):
        _check_fab_readme_led_resistors(old, _bom_value_by_ref(BOMS[0]))
    old = text.replace("**`R179` stands at\n274 Ω**", "**`R179` stands at\n237 Ω**")
    with pytest.raises(AssertionError, match=r"gives R179 \(stands at\) 237 Ω, the BOM 274"):
        _check_fab_readme_led_resistors(old, _bom_value_by_ref(BOMS[0]))
