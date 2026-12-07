"""Parse hardware/breakout's exported netlist (and, for two checks the exported netlist
provably cannot answer -- see below, the raw .kicad_sch sources) and verify the
intan-analog sheet's contract nets and topology are electrically correct -- not just that
ERC was silent. ERC passing is necessary but not sufficient evidence: a channel wired to
the wrong pin still loads without error and produces a plausible, wrong netlist.

REV B (2026-12-07, docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md §3.2): this
sheet was mux-intan (8 ADG1206 muxes feeding 8 INA105s, 8 Intan outputs on 4 dual BNCs).
The Intan is now the base RHS controller with two analog inputs, so the sheet is
intan-analog: 2 INA105s, one each for PD1 and PD2, tapping the photodiode channels'
buffered nodes directly, on ONE dual BNC body. Rev A's risks 1, 2 and 7 (every source on
every mux, 32 unique address nets, no mux signal-pin collision or live NC pin) asked
questions about parts that no longer exist; they are replaced by rev-B facts 1 and 2
below. Risks 3-6 and 8 stand, at the new counts.

THE central risks this file exists to catch:

  1. Exactly two Intan-side difference amplifiers, channel 1 on A_PD1_NI_BUF and channel
     2 on A_PD2_NI_BUF -- the U32C/U32D unity-gain outputs, never A_PD1/A_PD2 behind the
     1.6k anti-alias resistor (finding M2; design §4a item 10). Tapping the filter node
     puts 1.6k in the INA105's IN+ leg (CMRR falls to 1/(R_series/50k), ~30 dB) and loads
     the 1.6k / 6.8nF filter with 50k.
  2. No ADG1206 and no MUX* net remains anywhere on the board -- a leftover label would be
     a dangling net, and a leftover mux would be a part with no address lines.
  3. EVERY difference amplifier's own REF pin must be INTAN_GND, and NONE may be AGND --
     this is the entire reason this sheet's isolation topology works at all (module
     docstring of gen_breakout_intan_analog.py): a REF pin silently wired to AGND instead of
     INTAN_GND would still produce a fully-connected netlist (AGND is a perfectly real,
     populated net) while defeating the ground-offset rejection this whole sheet exists
     to provide -- and, worse, would put an AGND reference INSIDE the isolated domain's own
     output stage, exactly the "one designed exception" this sheet's own docstring says must
     never happen.
  4. The isolated domain (ISO_P12/ISO_N12/INTAN_GND) must be PIN-DISJOINT from the
     non-isolated rails (+12V/-12V/AGND) except where a part straddles BY DESIGN -- the 2
     INA105KU difference amplifiers, and ONLY those 2 (plus the isolated DC-DC itself).
     A part that straddles BY ACCIDENT (a wrong pin landing an isolated-domain net on a
     non-isolated one, or vice versa) is a real short across an isolation barrier this
     board's entire Sec.8 rationale for carrying exactly one isolated DC-DC depends on.
  5. Both INTAN_AO* nets must reach a real BNC connector pin -- a mislabeled/dropped final
     net would leave a difference amplifier's output driving nothing external.
  6. Coordinate collisions -- this project has hit a REAL rail short from exactly this
     defect class before (analog-frontend.kicad_sch's own task-10a-report.md). Checked by
     parsing this sheet's own raw rendered text for every global-label (x, y),
     independently of the exported netlist (which only reports CONNECTIVITY, not the
     geometry that could have accidentally created it).
  8. No same-column real 2-pin part may have its own pin-to-pin reach overlap another's --
     the GENERAL form of risk 6 above (a two-pin part's own real pin-to-pin span landing on
     a row that is some integer multiple of a shared column's own row pitch away, which
     silently merged NI_5V into a channel's own data net on opto-ni.kicad_sch -- CH_ROW_DY's
     own account in gen_breakout_opto_ni.py), checked structurally (from real, rendered pin
     geometry) rather than only after an actual duplicate coordinate appears -- BACK-PORTED
     here at Task 11 fix round 2 from check_row_pitch_guard.py's own shared
     check_row_pitch_exceeds_2pin_span(), imported below (this sheet previously carried
     only risk 6's exact-duplicate-only scan, the same latent exposure task-11-report.md's
     own "Fix round 1" section flagged as a well-scoped follow-up). This sheet's own 8
     `Connector:Conn_Coaxial` BNCs (INTAN_AO1..8's own output jacks) get the SAME non-
     vertical-2-pin-part exclusion opto-intan.kicad_sch's own BNCs already established
     (fix round 1) rather than being force-fit into the vertical-pitch model -- inherited
     automatically from check_row_pitch_guard.py's own shared two_pin_reach_intervals(),
     not re-derived here.

`verify()` below re-derives, independently of gen_breakout_intan_analog.py's own choices, the
full channel/pin contract -- same "a checker that trusted the generator would only be
checking the generator against itself" discipline every prior checker in this project
already follows.

Regenerate the netlist this reads via:
    kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net \\
        hardware/breakout/breakout.kicad_sch

Usage:
    python3 hardware/gen/check_breakout_intan_analog_netlist.py [path/to/breakout.net]

Exits 0 and prints a summary if every check (including the self-tests) passes; exits 1 with
a description of the first failure otherwise.
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_mule_netlist import (  # noqa: E402
    CheckFailure,
    Node,
    check,
    parse_component_values,
    parse_netlist,
)
from check_row_pitch_guard import (  # noqa: E402
    check_row_pitch_exceeds_2pin_span,
    self_test_row_pitch,
)
from kicad_sch import (  # noqa: E402
    find_all_instance_paths,
    find_root_uuid,
    find_sheet_instance_path,
)

# FINDING F6 (2026-08-15): the panel BNCs are DUAL bodies -- Amphenol 031-6575, two
# independently-isolated ports per connector. A port is therefore (reference, centre pad),
# not a reference. This maps each centre-conductor pad to its OWN shell pad.
#
# Stated here rather than imported from hardware/gen/bnc_dual.py on purpose: a checker that
# read the pad map out of the generator it is checking would confirm the generator against
# its own claim. Same per-checker independence discipline every sheet contract in this
# directory already follows.
BNC_PORT_SHELL = {"1": "2", "3": "4"}

DEFAULT_NET_PATH = Path("/tmp/breakout.net")
DEFAULT_BREAKOUT_SCH = Path(__file__).resolve().parent.parent / "breakout" / "breakout.kicad_sch"
DEFAULT_INTAN_ANALOG_SCH = DEFAULT_BREAKOUT_SCH.parent / "sheets" / "intan-analog.kicad_sch"
INTAN_ANALOG_SHEETFILE = "sheets/intan-analog.kicad_sch"  # exactly as breakout.kicad_sch's
# own Sheetfile property spells it -- must match gen_breakout_intan_analog.py's constant.
SHEET = "intan-analog.kicad_sch"

# ---------------------------------------------------------------------------
# Channel/contract constants -- redefined here from spec Sec.3.2/6.3 / this task's own
# brief, NEVER imported from the generator (same independence discipline every checker in
# this project already follows for its own contract nets/pin tables).
# ---------------------------------------------------------------------------
# Rev B: the Intan channel -> the buffered node its INA105 taps (risk 1 above).
SOURCES = {1: "A_PD1_NI_BUF", 2: "A_PD2_NI_BUF"}
# The unbuffered filter nodes those two taps must NOT be (design §4a item 10).
FILTER_NODES = {1: "A_PD1", 2: "A_PD2"}
N_CH = len(SOURCES)
DIFFAMP_VALUE = "INA105KU"
SERIES_R_VALUE = "100"
REMOVED_MUX_VALUE = "ADG1206"  # rev A's mux; any value starting with this is a leftover

# INA105 pin roles -- real TI datasheet pinout (SOIC-8), redefined independently (matches
# check_breakout_analog_frontend_netlist.py's own INA105 dict).
INA105 = {"ref_pin": "1", "minus": "2", "plus": "3", "vneg": "4", "sense": "5", "out": "6", "vpos": "7"}

# Rail-pair domain lists, redefined independently of check_breakout_power_netlist.py's own
# ISO_NETS/NON_ISO_NETS (this checker's own version, scoped to exactly the two pairs this
# sheet's own parts actually touch -- not a full copy of that file's own broader list,
# which also tracks nets this sheet has no pins on at all).
ISO_RAILS = ["ISO_P12", "ISO_N12", "INTAN_GND"]
NON_ISO_RAILS = ["+12V", "-12V", "AGND"]


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _find_bridging_resistor(nets: dict[str, list[Node]], net_a: str, net_b: str) -> str:
    """The single R-prefixed reference with one pin on net_a and the other on net_b -- same
    technique every checker in this project uses (duplicated, not imported)."""
    check(net_a in nets, f"missing net: {net_a!r}")
    check(net_b in nets, f"missing net: {net_b!r}")
    ra = {n.ref for n in nets[net_a] if n.ref.startswith("R")}
    rb = {n.ref for n in nets[net_b] if n.ref.startswith("R")}
    both = ra & rb
    check(
        len(both) == 1,
        f"expected exactly 1 resistor bridging {net_a!r}<->{net_b!r}, found on {net_a}: "
        f"{sorted(ra)}, on {net_b}: {sorted(rb)}",
    )
    return next(iter(both))


def _diffamp_refs(nets: dict[str, list[Node]], values: dict[str, str]) -> list[str]:
    """The INA105KU instances THIS sheet placed -- identified by a pin on ISO_P12, not
    merely Value=='INA105KU' (analog-frontend.kicad_sch's own AGND-domain INA105KU
    instances share that Value; ISO_P12 is what's unique to this sheet's own 2)."""
    refs = sorted(
        {n.ref for n in nets.get("ISO_P12", []) if values.get(n.ref) == DIFFAMP_VALUE},
        key=lambda r: int(r[1:]),
    )
    check(len(refs) == N_CH, f"expected exactly {N_CH} {DIFFAMP_VALUE!r} instances on ISO_P12, found {len(refs)}: {refs}")
    return refs


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def _check_no_mux_bank(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Rev B fact 2: the mux bank is gone, parts and nets both."""
    muxes = sorted(r for r, v in values.items() if v.startswith(REMOVED_MUX_VALUE))
    check(not muxes, f"{REMOVED_MUX_VALUE} mux(es) {muxes} remain -- rev B removed the mux bank")
    leftover = sorted(n for n in nets if re.match(r"MUX\d*_", n))
    check(not leftover, f"mux net(s) {leftover[:6]} remain with no mux on the board")
    return f"No {REMOVED_MUX_VALUE} and no MUX* net anywhere on the board."


def _check_sources_are_buffered_taps(nets: dict[str, list[Node]], diffamp_refs: list[str]) -> str:
    """Rev B fact 1: channel i's '+' input is on SOURCES[i], a unity-gain op-amp output,
    and never on FILTER_NODES[i]."""
    for i, ref in enumerate(diffamp_refs, start=1):
        src = SOURCES[i]
        check(src in nets, f"missing source net: {src!r}")
        check(
            any(n.ref == ref and n.pin == INA105["plus"] for n in nets[src]),
            f"{ref} (Intan channel {i}): '+' pin ({INA105['plus']}) is not on {src!r} -- "
            f"found it on {sorted(k for k, nl in nets.items() if any(n.ref == ref and n.pin == INA105['plus'] for n in nl))}",
        )
        drivers = [n for n in nets[src] if n.ref.startswith("U") and n.ref != ref and "output" in (n.pintype or "")]
        check(drivers, f"{src}: no amplifier output drives it -- the tap is not buffered")
        on_filter = [n for n in nets.get(FILTER_NODES[i], []) if n.ref == ref]
        check(not on_filter, f"{ref} (Intan channel {i}) has pin(s) on the filter node {FILTER_NODES[i]!r}: {on_filter}")
    return (
        f"Intan channels 1-{N_CH} tap {[SOURCES[i] for i in sorted(SOURCES)]} (unity-gain "
        f"op-amp outputs), never the 1.6k/6.8nF filter nodes."
    )


def _check_diffamp_reference(nets: dict[str, list[Node]], values: dict[str, str], diffamp_refs: list[str]) -> str:
    """Every difference amplifier's own REF pin is INTAN_GND, and its '-' pin is AGND (the
    one designed exception -- see module docstring) -- and, the central risk this whole
    sheet exists to guard: NONE of the 8 has REF on AGND instead."""
    check("INTAN_GND" in nets, "missing net: 'INTAN_GND'")
    check("AGND" in nets, "missing net: 'AGND'")
    for i, ref in enumerate(diffamp_refs, start=1):
        ref_nodes = [n for n in nets["INTAN_GND"] if n.ref == ref and n.pin == INA105["ref_pin"]]
        check(
            len(ref_nodes) == 1,
            f"{ref} (Intan channel {i}): REF pin ({INA105['ref_pin']}) is not on INTAN_GND "
            f"-- found INTAN_GND nodes on {ref}: "
            f"{[n.pin for n in nets['INTAN_GND'] if n.ref == ref]}. Every difference "
            f"amplifier must reference INTAN_GND -- this is the entire mechanism by which "
            f"this sheet rejects the AGND-to-INTAN_GND ground offset.",
        )
        check(
            not any(n.ref == ref and n.pin == INA105["ref_pin"] for n in nets["AGND"]),
            f"{ref} (Intan channel {i}): REF pin is (also) on AGND -- a difference "
            f"amplifier's REF pin must NEVER reference AGND; this would put a non-isolated "
            f"reference inside the isolated domain's own output stage.",
        )
        minus_nodes = [n for n in nets["AGND"] if n.ref == ref and n.pin == INA105["minus"]]
        check(
            len(minus_nodes) == 1,
            f"{ref} (Intan channel {i}): '-' pin ({INA105['minus']}) is not on AGND -- "
            f"found AGND nodes on {ref}: {[n.pin for n in nets['AGND'] if n.ref == ref]}. "
            f"This is the one designed AGND reference (the offset being rejected), "
            f"distinct from the REF pin.",
        )
        buf_net = f"INTAN_AO{i}_BUF"
        check(buf_net in nets, f"missing internal net: {buf_net!r}")
        se_out = {n.pin for n in nets[buf_net] if n.ref == ref}
        check(
            se_out == {INA105["sense"], INA105["out"]},
            f"{ref} (Intan channel {i}): expected SENSE ({INA105['sense']}) and OUT "
            f"({INA105['out']}) shorted together on {buf_net!r} (unity gain), found pins "
            f"{se_out}",
        )
        check(
            any(n.ref == ref and n.pin == INA105["vpos"] for n in nets.get("ISO_P12", [])),
            f"{ref} (Intan channel {i}): V+ pin ({INA105['vpos']}) is not on ISO_P12",
        )
        check(
            any(n.ref == ref and n.pin == INA105["vneg"] for n in nets.get("ISO_N12", [])),
            f"{ref} (Intan channel {i}): V- pin ({INA105['vneg']}) is not on ISO_N12",
        )
    return (
        f"All {len(diffamp_refs)} difference amplifiers ({diffamp_refs}) reference "
        f"INTAN_GND on their own REF pin and AGND only on their own '-' pin (the one "
        f"designed exception); none references AGND on REF."
    )


PRE_EXISTING_STRADDLER_VALUE = "IH1215D"  # the isolated DC-DC converter (power.kicad_sch,
# Task 7) -- ITS OWN primary side legitimately sits on +12V/DGND while its secondary side
# legitimately sits on the raw isolated nodes leading to ISO_P12/ISO_N12/INTAN_GND
# (check_breakout_power_netlist.py's own u2_map, already reviewed and accepted at Task 7).
# This checker's own netlist read is PROJECT-WIDE (nets like +12V/AGND/ISO_P12 are shared
# across every sheet, not scoped to intan-analog.kicad_sch alone), so a straddle check against
# them necessarily also sees this ALREADY-LEGITIMATE straddle -- identified here by Value,
# independently of check_breakout_power_netlist.py's own reference-number-based u2_map, not
# hand-waved away as "someone else's problem".


def _check_isolation_pin_disjoint(
    nets: dict[str, list[Node]], values: dict[str, str], diffamp_refs: list[str],
) -> str:
    """The isolated domain (ISO_P12/ISO_N12/INTAN_GND) is pin-disjoint from the
    non-isolated rails (+12V/-12V/AGND) -- checked at PIN level (no single physical pin on
    both, a genuine short) AND at REFERENCE level (which components have SOME pins in each
    domain, i.e. legitimately straddle) -- confirming that set is EXACTLY the 8 difference
    amplifiers PLUS the one already-reviewed pre-existing straddler (the isolated DC-DC,
    Task 7), never anything else. A reference-level-only check would
    miss a genuine pin-level short; a pin-level-only check would not by itself confirm
    WHICH parts are doing the (by-design) straddling -- both together are this task's own
    literal ask: 'pin-disjoint... except where a part straddles by design.'
    """
    for name in ISO_RAILS + NON_ISO_RAILS:
        check(name in nets, f"missing net: {name!r}")
    iso_pins = {(n.ref, n.pin) for name in ISO_RAILS for n in nets[name]}
    non_iso_pins = {(n.ref, n.pin) for name in NON_ISO_RAILS for n in nets[name]}
    pin_overlap = iso_pins & non_iso_pins
    check(
        not pin_overlap,
        f"isolation barrier violated at the PIN level: {pin_overlap} -- a single physical "
        f"pin cannot legitimately sit on both an isolated-domain net and a non-isolated one",
    )

    iso_refs = {ref for ref, _ in iso_pins}
    non_iso_refs = {ref for ref, _ in non_iso_pins}
    straddling_refs = iso_refs & non_iso_refs
    pre_existing = {r for r, v in values.items() if v == PRE_EXISTING_STRADDLER_VALUE}
    expected_straddlers = set(diffamp_refs) | pre_existing
    check(
        straddling_refs == expected_straddlers,
        f"reference-level straddle set mismatch: expected EXACTLY the {len(diffamp_refs)} "
        f"difference amplifiers ({sorted(diffamp_refs)}) plus the pre-existing isolated "
        f"DC-DC ({sorted(pre_existing)}) to have pins in both domains (by design), found "
        f"{sorted(straddling_refs)} -- "
        f"{'an unexpected part straddles the isolation boundary' if straddling_refs - expected_straddlers else 'an expected by-design straddle is missing'}",
    )
    return (
        f"Isolated domain (ISO_P12/ISO_N12/INTAN_GND) is pin-disjoint from the "
        f"non-isolated rails (+12V/-12V/AGND): zero shared pins, and the only references "
        f"with pins in both domains are the {len(diffamp_refs)} difference amplifiers plus "
        f"the one already-reviewed pre-existing straddler ({sorted(pre_existing)})."
    )


def _check_intan_ao_reach_bnc(nets: dict[str, list[Node]]) -> str:
    """Both INTAN_AO* nets reach a real BNC connector pin, through the 100R series
    resistor bridging each amplifier's own internal *_BUF node to the final net."""
    bnc_ports = []
    for i in range(1, N_CH + 1):
        buf_net = f"INTAN_AO{i}_BUF"
        final_net = f"INTAN_AO{i}"
        r_ref = _find_bridging_resistor(nets, buf_net, final_net)
        # SERIES_R_VALUE is confirmed by check_component_values() below, not here --
        # duplicating a values-lookup in this net-topology-only helper would need
        # `values` threaded through where it isn't otherwise needed.
        conn_nodes = [n for n in nets[final_net] if n.ref.startswith("J")]
        check(
            len(conn_nodes) == 1,
            f"{final_net}: expected exactly 1 BNC connector pin, found {conn_nodes}",
        )
        bnc_ref, centre_pin = conn_nodes[0].ref, conn_nodes[0].pin
        check(
            centre_pin in BNC_PORT_SHELL,
            f"{final_net}: lands on {bnc_ref} pin {centre_pin}, which is not a "
            f"centre-conductor pad ({sorted(BNC_PORT_SHELL)}) -- a signal wired to a SHELL "
            f"pad produces a perfectly clean netlist and a dead channel",
        )
        shell_pin = BNC_PORT_SHELL[centre_pin]
        bnc_ports.append((bnc_ref, centre_pin))
        check(
            any(n.ref == bnc_ref and n.pin == shell_pin for n in nets.get("INTAN_GND", [])),
            f"{bnc_ref} port {centre_pin}/{shell_pin} (Intan channel {i}): shell is not on "
            f"INTAN_GND -- must never be AGND (spec Sec.5.5: Intan's shield IS its own return)",
        )
        check(
            not any(n.ref == bnc_ref and n.pin == shell_pin for n in nets.get("AGND", [])),
            f"{bnc_ref} port {centre_pin}/{shell_pin} (Intan channel {i}): shell is (also) on AGND",
        )
    check(
        len(set(bnc_ports)) == N_CH,
        f"expected {N_CH} DISTINCT BNC ports, found {sorted(set(bnc_ports))}",
    )
    bodies = {ref for ref, _pin in bnc_ports}
    check(
        len(bodies) == N_CH // 2,
        f"expected {N_CH} ports on {N_CH // 2} dual body (finding F6; rev B, one body), "
        f"found {len(bodies)}: {sorted(bodies)}",
    )
    return (
        f"Both INTAN_AO* nets reach their own distinct BNC PORT on {len(bodies)} "
        f"dual bodies ({sorted(bodies)}), each port's own shell to INTAN_GND, never AGND."
    )


def _check_component_values(values: dict[str, str], diffamp_refs: list[str]) -> str:
    for ref in diffamp_refs:
        check(values.get(ref) == DIFFAMP_VALUE, f"{ref}: expected Value {DIFFAMP_VALUE!r}, found {values.get(ref)!r}")
    return f"Component values confirmed: {len(diffamp_refs)} x {DIFFAMP_VALUE}."


def _check_series_resistor_values(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    for i in range(1, N_CH + 1):
        r_ref = _find_bridging_resistor(nets, f"INTAN_AO{i}_BUF", f"INTAN_AO{i}")
        check(
            values.get(r_ref) == SERIES_R_VALUE,
            f"{r_ref} (Intan channel {i}'s own series resistor): expected "
            f"{SERIES_R_VALUE!r}, found {values.get(r_ref)!r}",
        )
    return f"All {N_CH} output series resistors confirmed {SERIES_R_VALUE!r} ohm."


_GLOBAL_LABEL_RE = re.compile(r'\(global_label "([^"]+)"\s*\(shape \w+\)\s*\(at ([\-0-9.]+) ([\-0-9.]+)')


def _check_no_coordinate_collisions(sch_text: str) -> str:
    """Scans this sheet's OWN raw rendered text for every global_label's real (x, y) and
    asserts no two DIFFERENT net names ever share one -- a real short, indistinguishable
    from a correct design by the exported netlist alone. This project has hit exactly this
    defect before (analog-frontend.kicad_sch's own task-10a-report.md)."""
    coords: dict[tuple[float, float], set[str]] = {}
    for m in _GLOBAL_LABEL_RE.finditer(sch_text):
        name, x, y = m.group(1), round(float(m.group(2)), 3), round(float(m.group(3)), 3)
        coords.setdefault((x, y), set()).add(name)
    # Rev B (2026-12-07): 30 label positions (rev A had several hundred). Floor below that.
    check(len(coords) > 20, f"suspiciously few distinct label coordinates found ({len(coords)}) -- is this really {SHEET}'s own rendered text?")
    collisions = {k: v for k, v in coords.items() if len(v) > 1}
    check(
        not collisions,
        f"{len(collisions)} coordinate(s) in {SHEET} carry more than one "
        f"DISTINCT global-label net name -- a real electrical short between those nets: "
        f"{list(collisions.items())[:5]}",
    )
    return (
        f"No coordinate collisions: all {len(coords)} distinct global-label positions in "
        f"{SHEET} carry exactly one net name each."
    )


def verify(nets: dict[str, list[Node]], values: dict[str, str]) -> list[str]:
    summary = []
    summary.append(_check_no_mux_bank(nets, values))
    diffamp_refs = _diffamp_refs(nets, values)
    summary.append(_check_sources_are_buffered_taps(nets, diffamp_refs))
    summary.append(_check_diffamp_reference(nets, values, diffamp_refs))
    # BNC-shell-specific check BEFORE the general isolation-barrier check: the BNC shell
    # (INTAN_GND) and AGND are both tracked by the isolation check too, so ordering this
    # one first gives its OWN "shell must never be AGND" assertion genuine, distinct
    # negative-control coverage instead of always being pre-empted by the more general
    # (and, for that specific defect, equally correct) isolation-barrier message.
    summary.append(_check_intan_ao_reach_bnc(nets))
    summary.append(_check_isolation_pin_disjoint(nets, values, diffamp_refs))
    summary.append(_check_component_values(values, diffamp_refs))
    summary.append(_check_series_resistor_values(nets, values))

    for rail in ("+12V", "-12V", "AGND", "ISO_P12", "ISO_N12", "INTAN_GND"):
        check(rail in nets, f"missing consumed rail: {rail!r}")
        check(len(nets[rail]) >= 6, f"{rail}: suspiciously small population ({len(nets[rail])} nodes)")
    summary.append("Consumed rails (+12V/-12V/AGND/ISO_P12/ISO_N12/INTAN_GND) present with substantial populations.")

    return summary


# ---------------------------------------------------------------------------
# Self-test: negative controls confirming the checks above actually fire, rather than
# passing vacuously -- same convention every other checker in this project establishes.
# ---------------------------------------------------------------------------


def _assert_fails(nets, values, expect_substring: str, label: str) -> str:
    try:
        verify(nets, values)
    except CheckFailure as e:
        check(
            expect_substring in str(e),
            f"self-test {label!r}: verify() failed, but not with the expected complaint "
            f"(expected a message containing {expect_substring!r}, got: {e})",
        )
        return str(e)
    raise CheckFailure(
        f"self-test {label!r}: verify() did NOT raise on a corrupted netlist -- the check "
        f"this self-test exists to validate is passing vacuously"
    )


def self_test(good_nets: dict[str, list[Node]], good_values: dict[str, str]) -> list[str]:
    """Negative controls. `good_nets`/`good_values` must already pass verify() cleanly --
    each corruption below is a minimal, targeted mutation of that known-good structure."""
    results = []

    # (1) Rev B fact 1: PD1's INA105 retapped to the unbuffered filter node A_PD1.
    diffamp_refs = _diffamp_refs(good_nets, good_values)
    retapped = copy.deepcopy(good_nets)
    ch1 = diffamp_refs[0]
    plus = next(n for n in good_nets[SOURCES[1]] if n.ref == ch1 and n.pin == INA105["plus"])
    retapped[SOURCES[1]] = [n for n in retapped[SOURCES[1]] if n != plus]
    retapped.setdefault(FILTER_NODES[1], []).append(plus)
    msg = _assert_fails(retapped, good_values, f"is not on {SOURCES[1]!r}", f"{ch1} retapped to {FILTER_NODES[1]}")
    results.append(f"Intan channel 1 retapped behind the 1.6k filter resistor ({ch1} on {FILTER_NODES[1]}): caught -- {msg}")

    # (1b) Rev B fact 2: an ADG1206 put back.
    readded = dict(good_values) | {"UX99": "ADG1206YRUZ"}
    msg = _assert_fails(good_nets, readded, "mux(es)", "an ADG1206 put back")
    results.append(f"ADG1206 put back: caught -- {msg}")

    # (1c) Rev B fact 2: a MUX_OUT net left behind.
    dangling = copy.deepcopy(good_nets)
    dangling["MUX_OUT3"] = [Node("UX99", "28", "D", "passive")]
    msg = _assert_fails(dangling, good_values, "mux net(s)", "a MUX_OUT3 net left behind")
    results.append(f"Leftover MUX_OUT3 net: caught -- {msg}")

    # (2) THE central negative control this task's own brief explicitly asks for: an
    # amplifier's own REF pin re-referenced to AGND. Simulated by ADDING an AGND node
    # for REF while LEAVING its own genuine INTAN_GND node in place (rather than moving
    # it), so this specifically exercises the "must NOT reference AGND" assertion (a
    # dedicated check, not merely the reverse side of "must be on INTAN_GND" -- realistic
    # if a generator edit ever added a second, stray label call for the same pin, e.g.
    # via a coordinate collision merging two nets, this project's own recurring defect
    # class per every prior sheet's own task-10a-report.md precedent).
    re_referenced = copy.deepcopy(good_nets)
    victim_da = diffamp_refs[1]
    stray_node = next(n for n in good_nets["INTAN_GND"] if n.ref == victim_da and n.pin == INA105["ref_pin"])
    re_referenced.setdefault("AGND", []).append(stray_node)
    msg = _assert_fails(re_referenced, good_values, "must NEVER reference AGND", f"{victim_da}'s own REF pin also wired to AGND")
    results.append(f"Difference amplifier REF pin re-referenced to AGND (Intan channel 2, {victim_da}): caught -- {msg}")

    # (3) Isolation barrier violated: a non-isolated two-pin part (a cap from +12V to AGND,
    # rev A used a mux GND pin) gets its AGND pin moved onto INTAN_GND -- an unexpected
    # reference straddling the isolation boundary.
    straddle = copy.deepcopy(good_nets)
    cap = sorted({n.ref for n in good_nets["+12V"] if n.ref.startswith("C")}
                 & {n.ref for n in good_nets["AGND"] if n.ref.startswith("C")}, key=lambda r: int(r[1:]))[0]
    moved = next(n for n in straddle["AGND"] if n.ref == cap)
    straddle["AGND"] = [n for n in straddle["AGND"] if n != moved]
    straddle.setdefault("INTAN_GND", []).append(moved)
    msg = _assert_fails(straddle, good_values, "an unexpected part straddles the isolation boundary", f"{cap}'s AGND pin moved onto INTAN_GND")
    results.append(f"Non-isolated cap's ground moved onto the isolated domain (unexpected straddle, {cap}): caught -- {msg}")

    # (5) INTAN_AO not reaching a BNC: channel 2's own BNC node removed.
    no_bnc = copy.deepcopy(good_nets)
    bnc_ref = next(n.ref for n in good_nets["INTAN_AO2"] if n.ref.startswith("J"))
    no_bnc["INTAN_AO2"] = [n for n in no_bnc["INTAN_AO2"] if n.ref != bnc_ref]
    # Asserts on "BNC connector pin", the INVARIANT part of the complaint, not on the count
    # or the word "reference" -- finding F6 turned each reference into two ports and moved
    # exactly the wording an earlier version of this control had pinned itself to.
    msg = _assert_fails(no_bnc, good_values, "BNC connector pin", f"INTAN_AO2's own BNC node ({bnc_ref}) removed")
    results.append(f"Intan output channel 2 no longer reaching its own BNC ({bnc_ref}): caught -- {msg}")

    # (6) BNC shell bonded to AGND instead of/in addition to INTAN_GND.
    bad_shell = copy.deepcopy(good_nets)
    bnc7_ref = next(n.ref for n in good_nets["INTAN_AO1"] if n.ref.startswith("J"))
    bad_shell.setdefault("AGND", []).append(Node(bnc7_ref, "2", None, "passive"))
    msg = _assert_fails(bad_shell, good_values, "is (also) on AGND", f"{bnc7_ref} (channel 1's own BNC) shell bonded to AGND")
    results.append(f"Intan output BNC shell bonded to AGND (channel 1, {bnc7_ref}): caught -- {msg}")

    # (7) Series resistor value drift (100 -> 1k) on one channel.
    drifted = dict(good_values)
    r_ref = _find_bridging_resistor(good_nets, "INTAN_AO1_BUF", "INTAN_AO1")
    drifted[r_ref] = "1k"
    msg = _assert_fails(good_nets, drifted, f"expected", f"{r_ref} (Intan channel 1's own series resistor) value drift 100->1k")
    results.append(f"Series resistor value drift (100 ohm -> 1k, channel 1): caught -- {msg}")

    return results


def self_test_collision(good_sch_text: str) -> str:
    """Negative control for _check_no_coordinate_collisions(): splices a SECOND global
    label's own (x, y) onto a FIRST label's coordinate (by exact character offset from the
    original regex match, not a substring search that could accidentally hit an unrelated
    "(at X Y" elsewhere in the file) and confirms the check fires on the resulting
    synthetic short.
    """
    matches = list(_GLOBAL_LABEL_RE.finditer(good_sch_text))
    check(len(matches) > 10, "self-test setup failed: too few global labels found to corrupt")
    first = matches[0]
    victim = next(m for m in matches if m.group(1) != first.group(1))
    corrupted = (
        good_sch_text[: victim.start(2)]
        + first.group(2) + " " + first.group(3)
        + good_sch_text[victim.end(3):]
    )
    check(corrupted != good_sch_text, "self-test setup failed: splice produced no change")
    try:
        _check_no_coordinate_collisions(corrupted)
    except CheckFailure as e:
        check(
            "DISTINCT global-label net name" in str(e),
            f"self-test 'coordinate collision reintroduced': wrong failure message: {e}",
        )
        return str(e)
    raise CheckFailure(
        "self-test 'coordinate collision reintroduced' did NOT raise -- "
        "_check_no_coordinate_collisions() is passing vacuously"
    )


# ---------------------------------------------------------------------------
# Instance-path ancestor-chain check -- same mechanism/rationale as every other checker in
# this project's own verify_instance_paths()/self_test_instance_paths().
# ---------------------------------------------------------------------------


def verify_instance_paths(mi_sch_text: str, breakout_sch_text: str) -> str:
    breakout_root_uuid = find_root_uuid(breakout_sch_text)
    own_root_uuid = find_root_uuid(mi_sch_text)
    check(
        own_root_uuid != breakout_root_uuid,
        f"{SHEET}'s own file-identity uuid ({own_root_uuid}) collides with "
        f"breakout.kicad_sch's root uuid ({breakout_root_uuid}) -- regenerate",
    )
    expected_prefix = find_sheet_instance_path(breakout_sch_text, breakout_root_uuid, INTAN_ANALOG_SHEETFILE)

    paths = find_all_instance_paths(mi_sch_text)
    check(
        len(paths) >= 8,
        f"only found {len(paths)} (instances (path ...)) entries in {SHEET} -- expected "
        f">=8 (rev B, 2026-12-07: 9 placed instances -- 2 difference amplifiers + 2 series "
        f"resistors + 1 dual BNC + 4 decoupling capacitors; rev A had 64. The floor sits "
        f"below the real count so a small edit needs no lockstep bump)",
    )
    bad = [p for p in paths if p != expected_prefix]
    check(
        not bad,
        f"{len(bad)}/{len(paths)} component instance paths in {SHEET} do not "
        f"resolve to the real ancestor chain ({expected_prefix!r}) -- e.g. found {bad[:3]!r}",
    )
    return (
        f"All {len(paths)} component instance paths in {SHEET} resolve to the "
        f"real ancestor chain {expected_prefix!r} (breakout's own root uuid + the "
        f"'intan-analog' sheet symbol's own uuid), not a self-referential one."
    )


def _assert_instance_paths_fail(mi_text: str, breakout_text: str, expect_substring: str, label: str) -> str:
    try:
        verify_instance_paths(mi_text, breakout_text)
    except CheckFailure as e:
        check(
            expect_substring in str(e),
            f"self-test {label!r}: verify_instance_paths() failed, but not with the "
            f"expected complaint (expected a message containing {expect_substring!r}, "
            f"got: {e})",
        )
        return str(e)
    raise CheckFailure(
        f"self-test {label!r}: verify_instance_paths() did NOT raise on a corrupted "
        f"schematic -- the check this self-test exists to validate is passing vacuously"
    )


def self_test_instance_paths(good_mi_text: str, good_breakout_text: str) -> list[str]:
    own_root_uuid = find_root_uuid(good_mi_text)
    breakout_root_uuid = find_root_uuid(good_breakout_text)
    real_prefix = find_sheet_instance_path(good_breakout_text, breakout_root_uuid, INTAN_ANALOG_SHEETFILE)

    corrupted = good_mi_text.replace(f'(path "{real_prefix}"', f'(path "/{own_root_uuid}"', 1)
    check(
        corrupted != good_mi_text,
        "self-test setup failed: no occurrence of the expected ancestor path found to "
        "corrupt -- good_mi_text may not actually be passing verify_instance_paths() cleanly",
    )
    msg = _assert_instance_paths_fail(
        corrupted, good_breakout_text, "do not resolve to the real ancestor chain",
        "one component's instance path reverted to self-referential",
    )
    return [
        f"Self-referential instance path (this file's own root uuid in place of the real "
        f"breakout ancestor chain, on one component) reintroduced: caught -- {msg}"
    ]


def main() -> int:
    net_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NET_PATH
    if not net_path.exists():
        print(f"error: {net_path} does not exist. Regenerate with:")
        print(
            "  kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net "
            "hardware/breakout/breakout.kicad_sch"
        )
        return 1
    text = net_path.read_text()
    nets = parse_netlist(text)
    values = parse_component_values(text)
    print(f"parsed {len(nets)} nets, {len(values)} component values from {net_path}")
    try:
        summary = verify(nets, values)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print("PASS:")
    for line in summary:
        print(f"  - {line}")

    try:
        self_test_results = self_test(nets, values)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in self_test_results:
        print(f"  - {line}")

    if not DEFAULT_BREAKOUT_SCH.exists() or not DEFAULT_INTAN_ANALOG_SCH.exists():
        print(
            f"error: {DEFAULT_BREAKOUT_SCH} and/or {DEFAULT_INTAN_ANALOG_SCH} do not exist -- "
            f"run gen_breakout.py and gen_breakout_intan_analog.py first"
        )
        return 1
    breakout_sch_text = DEFAULT_BREAKOUT_SCH.read_text()
    mi_sch_text = DEFAULT_INTAN_ANALOG_SCH.read_text()

    try:
        collision_summary = _check_no_coordinate_collisions(mi_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {collision_summary}")

    try:
        collision_self_test_msg = self_test_collision(mi_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: coordinate collision reintroduced: caught -- {collision_self_test_msg}")

    try:
        row_pitch_summary = check_row_pitch_exceeds_2pin_span(mi_sch_text, SHEET)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {row_pitch_summary}")

    try:
        row_pitch_self_test_msg = self_test_row_pitch(mi_sch_text, SHEET, min_instances=4)  # rev B: 9 instances
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: row-pitch collision reintroduced: caught -- {row_pitch_self_test_msg}")

    try:
        path_summary = verify_instance_paths(mi_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {path_summary}")

    try:
        path_self_test_results = self_test_instance_paths(mi_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in path_self_test_results:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
