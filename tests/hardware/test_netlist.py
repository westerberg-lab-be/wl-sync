"""Whole-board netlist contract for hardware/breakout/breakout.kicad_sch -- Task 12 (Part
B) of docs/superpowers/plans/2026-08-13-breakout-pcb.md
(.superpowers/sdd/2026-08-13-breakout-pcb/task-12-brief.md). This is the LAST build task on
this board, and this file is deliberately outside hardware/ (in the repo's own test tree)
so it is discovered and run by the same `pytest` invocation as the rest of this project's
Python suite (pyproject.toml's own `testpaths = ["tests"]`), not only by someone who
remembers to run a separate hardware-specific script.

WHY THIS FILE DOES NOT IMPORT hardware/gen/'s OWN check_mule_netlist.py (or any sibling
checker): this is a whole-board CONTRACT test, one architectural layer above any single
sheet's own checker -- it exists to keep verifying the real, exported artifact even if
hardware/gen/'s own verification machinery has a latent bug, or is simply unavailable (this
package is not installed, hardware/gen/ is not on sys.path by default for a test run from
the repo root).

THIS FILE READS A COMMITTED SNAPSHOT, NOT THE RAW EXPORTED NETLIST (Task 12 fix round 1 --
see hardware/README.md's "Whole-board netlist contract" section and
.superpowers/sdd/2026-08-13-breakout-pcb/task-12-report.md's "Fix round 1" for the full
account of why this changed). The first version of this file parsed
`hardware/breakout/breakout.net` directly, with its own small self-contained regexes -- but
that file is `*.net`-gitignored on purpose (mechanical, fully re-derivable from the checked-
in schematic; see hardware/.gitignore's own comment) and this project's CI has no
`kicad-cli` to produce it, so the assertions below (26 at the time; 34 now) SKIPPED on every single CI run. A skip
reports green and reads as coverage while testing nothing -- worse than no test at all for a
contract whose entire reason to exist is that every one of these properties was actually
violated at least once, by omission, during this board's own build (see each check's own
docstring below for which task, which sheet). Skips do not catch regressions.

The fix: `hardware/gen/gen_breakout_netlist_contract.py` renders the exported netlist into
`hardware/breakout/netlist-contract.json` -- a sorted, UUID-free `{net: [(ref, pin,
pinfunction, pintype), ...]}` + `{ref: value}` snapshot, committed to the repository (NOT
gitignored, unlike the raw `.net` it is derived from). This file loads THAT committed
snapshot below (`_load_snapshot()`), so all 34 assertions run unconditionally in every
environment, CI included, with zero dependency on KiCad or `hardware/gen/` being
importable -- an even stronger form of the isolation the paragraph above already wanted:
previously this file still depended on correctly guessing kicad-cli's own export
formatting (see the "found the hard way" gotcha this docstring used to carry); now it
depends on nothing but a static, versioned data file with a two-key JSON schema.

This intentionally moves the "is the committed snapshot still an accurate rendering of the
CURRENT schematic" question out of this file entirely -- that is a claim about tooling
freshness, not about the board, and belongs in a check that is allowed to be unavailable in
an environment with no KiCad. See `test_netlist_contract_freshness.py`, right beside this
file, which regenerates a netlist and a snapshot with real `kicad-cli` and diffs the result
against what's committed here -- skipping (with an explicit reason) only when `kicad-cli`
itself is not on `PATH`. THAT file may skip. This one must not, and does not: every
assertion below runs against already-committed data every single time `pytest` runs,
including in CI, with nothing gating collection or execution.

THE CONTRACT, PER THIS TASK'S OWN BRIEF (task-12-brief.md, Step 3) -- the first five
checks below reproduce that brief's own literal assertions, refactored into small,
independently-callable checker functions so each one can carry its own negative control
(this task's own instruction: "every assertion needs one proving it fires. A checker that
passes vacuously has happened three times on this project"):

  1. All 16 event-code lines reach both the sync module and NI; the strobe reaches module,
     NI, AND Intan.
  2. Intan gets EXACTLY 8 analog outputs -- the 9th must not exist.
  3. All 16 analog sources reach NI.
  4. Reward is recorded TWICE -- commanded and delivered as distinct nets.
  5. AGND and DGND are distinct nets.

THEN, GOING FURTHER THAN THE BRIEF (this task's own instruction, because this session
knows things the brief's own author did not -- the properties that have actually been at
risk on THIS board, each one a real, previously-caught defect on a sibling sheet):

  6. No +5V net may reach a sync-module GPIO pin -- the module is 3.3V and not 5V
     tolerant, and this hazard reached two sheets by omission before being caught
     (RWD_DLVR's own +5V origin, pi-interface.kicad_sch/Task 9; the comparator pull-up
     domain, comparators.kicad_sch/Task 10d).
  7. Every comparator pull-up on +3V3, not +5V (the same destroy-hardware class of defect
     as #6, for a different net family: PD1_COMP/PD2_COMP/ACC_TRIG wire DIRECTLY into the
     sync module's own GPIO).
  8. Every I2C bus pull-up (this task's OWN new bus) on +3V3, not +5V -- the identical
     hazard class, extended to control-usb-i2c.kicad_sch's own new devices.
  9. AISENSE tied to AGND on every NI connector (both the task-PC's own NI card and the
     recording NI card each carry one) -- "the single wire that makes NRSE work"
     (gen_breakout_analog_ni.py's own module docstring), easy to omit by accident (it
     already was, once, at Task 8, caught only in fix round 1).
  10. Both isolated domains (NI_5V/NI_GND, and ISO_P12/ISO_N12/INTAN_GND/ISO_5V) pin-
      disjoint from every non-isolated rail -- checked at PIN level, not reference level,
      so a component that legitimately straddles the barrier BY DESIGN (an optocoupler's
      LED side vs. detector side, an isolated DC-DC's primary vs. secondary, a difference
      amplifier's "-" input vs. its own REF/power) never trips this by construction; only
      a single PIN genuinely present on both sides would, which is always a real short.
  11. AGND and DGND are not merely both PRESENT (brief check #5, name-only) but genuinely
      DISTINCT -- share no PIN directly (mirrors check_breakout_power_netlist.py's own
      star-point check, re-derived independently at the whole-board level).
  12. RWD_CMD and RWD_DLVR are not merely both PRESENT (brief check #4, name-only) but
      genuinely DISTINCT nets -- share no PIN (a silently collapsed pair would make
      commanded and delivered indistinguishable in every recording).

THEN TWO MORE, ADDED AFTER A WHOLE-BRANCH REVIEW FOUND THAT CHECKS 1-12 ALL SHARE ONE
BLIND SPOT: they ask ONE-HOP questions about NETS ("is this node on that net"), and the
hazards that got through are TWO-HOP questions about PATHS. Check 6 matches only a literal
"+5V" node on a GPIO pin; check 7 sees only resistor bridges; neither can see
`+5V -> 430R -> optocoupler LED -> GPIO`. Nothing anywhere examined a driver's own
NEGATIVE rail, or summed a net's total sink load across sheets.

  13. No pin on a sync-module GPIO net can impose a voltage outside 0V..+3V3 on it --
      evaluated PER PINTYPE, because that is the whole difficulty. An open-collector
      output cannot source, so an LM339 on +12V is correct by design while the same part
      on -12V puts ~-11.9V straight onto GPIO20/21/25; a passive pin's reach runs through
      one two-terminal passive, which is what sees an optocoupler LED whose anode is one
      430R resistor from +5V. Validated against the real pre-fix netlist: exactly 5
      hazard paths, zero false positives.
  14. No driver pin is asked to sink more than this board allows that part -- LED cathodes
      plus pull-ups, SUMMED ACROSS SHEETS. The defect was five nets each carrying two
      optocoupler LEDs, which is structurally invisible to any per-sheet checker: opto-ni
      sees one LED on the net and opto-intan sees one LED on the same net.

This file reads the committed snapshot:
    hardware/breakout/netlist-contract.json

Regenerate it (after regenerating the netlist it is derived from) via:
    kicad-cli sch export netlist --format kicadsexpr \\
        -o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch
    python3 hardware/gen/gen_breakout_netlist_contract.py
"""
from __future__ import annotations

import json
import math
import re
import tomllib
from pathlib import Path

import pytest

SNAPSHOT = Path(__file__).parents[2] / "hardware" / "breakout" / "netlist-contract.json"
PARAMS = Path(__file__).parents[2] / "hardware" / "datasheet-params.toml"

Node = tuple[str, str, str, str]  # (ref, pin, pinfunction, pintype)


def _load_snapshot() -> dict:
    """Load the committed contract snapshot -- see module docstring for why this file
    reads this instead of parsing hardware/breakout/breakout.net directly. Unlike the old
    `pytest.mark.skipif`, a MISSING snapshot is not a tolerated, informatively-skipped
    condition: this file is committed (not gitignored -- see hardware/.gitignore, which
    excludes only `*.net`), so its absence means the repository itself is broken, not that
    some optional local tool wasn't run. Let that fail loudly, at fixture setup, with a
    concrete regenerate command, rather than skip."""
    assert SNAPSHOT.exists(), (
        f"{SNAPSHOT} is missing. Unlike hardware/breakout/breakout.net, this file IS "
        f"committed to the repository -- its absence means the checkout is broken, not "
        f"that a tool needs to be run. If it is genuinely gone, regenerate with:\n"
        f"    kicad-cli sch export netlist --format kicadsexpr "
        f"-o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch\n"
        f"    python3 hardware/gen/gen_breakout_netlist_contract.py"
    )
    return json.loads(SNAPSHOT.read_text())


def nets() -> set[str]:
    """Every distinct net name present in the committed snapshot -- this task's own brief
    (task-12-brief.md, Step 3) names this exact helper and its exact signature; kept
    name-for-name so the first five checks below read the same way the brief itself
    specifies them, but built on top of the snapshot-backed `net_nodes()` below rather
    than re-parsing anything."""
    return set(net_nodes())


def net_nodes() -> dict[str, list[Node]]:
    """{net_name: [(ref, pin, pinfunction, pintype), ...]} -- the richer, node-level view
    the extended (beyond-the-brief) checks below need, to tell "this net exists" apart
    from "this net is driven by the RIGHT physical pin and shares no pin with that OTHER
    net" -- the same distinction every hardware/gen/*_netlist.py checker in this project
    draws between ERC-silent and actually-correct. Each JSON node array is converted back
    to a real tuple so callers get the exact `Node` shape this file has always used,
    regardless of whether the data originated from a live parse (the old implementation)
    or a committed snapshot (this one)."""
    raw = _load_snapshot()["nets"]
    return {name: [tuple(node) for node in node_list] for name, node_list in raw.items()}


def component_values() -> dict[str, str]:
    """{reference: Value property text} -- straight from the snapshot's own
    `component_values` mapping (built by the same technique
    check_mule_netlist.py's own parse_component_values() uses -- see
    hardware/gen/gen_breakout_netlist_contract.py)."""
    return dict(_load_snapshot()["component_values"])


def _pins(nodes: dict[str, list[Node]], net: str) -> set[tuple[str, str]]:
    return {(ref, pin) for ref, pin, _pf, _pt in nodes.get(net, [])}


def _bridging_resistor_refs(nodes: dict[str, list[Node]], net_a: str, net_b: str) -> set[str]:
    """Reference designators of 2-terminal resistors with a pin on EACH of net_a/net_b --
    restricted to R-prefixed references specifically, the same `_find_bridging_resistor()`
    -style filtering every hardware/gen/*_netlist.py checker in this project already uses.
    Found necessary the hard way while writing this file, not assumed: an unrestricted
    "any reference present on both nets" check false-positived on U11 (SN74AHCT541PW, the
    task-PC's own outbound buffer, taskpc-digital.kicad_sch) -- its OWN pin 20 (VCC)
    legitimately sits on +5V while a DIFFERENT, electrically unrelated pin (one buffer
    channel's own input) legitimately sits on PD1_COMP, and the two are not connected to
    each other inside the part. Restricting to resistor references specifically (true
    2-terminal parts, where "this reference is on both nets" DOES mean "this part
    bridges them") is what a bridging component actually looks like on this project's own
    boards -- every pull-up here is a discrete resistor, never a multi-pin IC."""
    a_refs = {ref for ref, _pin, _pf, _pt in nodes.get(net_a, []) if ref.startswith("R")}
    b_refs = {ref for ref, _pin, _pf, _pt in nodes.get(net_b, []) if ref.startswith("R")}
    return a_refs & b_refs


# ---------------------------------------------------------------------------
# Fixtures -- parsed once per test session (the file is large; nothing below mutates
# these in place, every negative control below builds its own modified COPY).
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def all_nets() -> set[str]:
    return nets()


@pytest.fixture(scope="module")
def nodes() -> dict[str, list[Node]]:
    return net_nodes()


@pytest.fixture(scope="module")
def values() -> dict[str, str]:
    return component_values()


# ===========================================================================
# 1-5: this task's own brief, Step 3 -- literal contract, refactored into checker
# functions so each one carries its own negative control.
# ===========================================================================


def _check_event_code_lines_reach_pi_and_ni(present: set[str]) -> None:
    for i in range(16):
        assert f"EVT_D{i}_PI" in present, f"EVT_D{i}_PI missing -- event code bit {i} does not reach the sync module"
        assert f"EVT_D{i}_NI" in present, f"EVT_D{i}_NI missing -- event code bit {i} does not reach the recording NI"
    # Rev B (2026-12-07, design §3.1): the strobe reaches the module and the NI. Rev A also
    # sent it to the Intan; that leg left with opto-intan's U64.
    assert {"EVT_STROBE_PI", "EVT_STROBE_NI"} <= present, (
        "the strobe does not reach both the module and the NI"
    )


def test_event_code_lines_reach_pi_and_ni(all_nets):
    _check_event_code_lines_reach_pi_and_ni(all_nets)


def test_event_code_lines_reach_pi_and_ni_fires_on_missing_line(all_nets):
    corrupted = set(all_nets) - {"EVT_D7_NI"}
    with pytest.raises(AssertionError, match="EVT_D7_NI"):
        _check_event_code_lines_reach_pi_and_ni(corrupted)


def test_event_code_lines_reach_pi_and_ni_fires_on_missing_strobe_leg(all_nets):
    corrupted = set(all_nets) - {"EVT_STROBE_NI"}
    with pytest.raises(AssertionError, match="strobe"):
        _check_event_code_lines_reach_pi_and_ni(corrupted)


# Rev B (2026-12-07, design §3.2): two Intan analog outputs (PD1, PD2), not eight. The
# Intan base controller's own 8-input ceiling still bounds it; rev B uses 2 of 8.
def _check_intan_gets_exactly_two_analog_outputs(present: set[str]) -> None:
    assert {"INTAN_AO1", "INTAN_AO2"} <= present, "INTAN_AO1 and INTAN_AO2 are not both present"
    extra = sorted(n for n in present if re.fullmatch(r"INTAN_AO([3-9]|\d\d+)", n))
    assert not extra, f"{extra} exist -- rev B sends the Intan PD1 and PD2 only"


def test_intan_gets_exactly_two_analog_outputs(all_nets):
    _check_intan_gets_exactly_two_analog_outputs(all_nets)


def test_intan_gets_exactly_two_analog_outputs_fires_on_third_output(all_nets):
    corrupted = set(all_nets) | {"INTAN_AO3"}
    with pytest.raises(AssertionError, match="INTAN_AO3"):
        _check_intan_gets_exactly_two_analog_outputs(corrupted)


def test_intan_gets_exactly_two_analog_outputs_fires_on_missing_output(all_nets):
    corrupted = set(all_nets) - {"INTAN_AO2"}
    with pytest.raises(AssertionError):
        _check_intan_gets_exactly_two_analog_outputs(corrupted)


ALL_16_SOURCES = [
    "A_EYE_LX", "A_EYE_LY", "A_EYE_RX", "A_EYE_RY", "A_EYE_LP", "A_EYE_RP",
    "A_PD1", "A_PD2", "A_AMB", "A_ACC", "A_JOY_X", "A_JOY_Y", "A_MIC",
    "A_MIC2", "A_MISC2", "A_MISC3",   # rev B three-sided, Task 2: A_MIC2 took MISC1's place
]
assert len(ALL_16_SOURCES) == 16


def _check_all_sixteen_sources_reach_ni(present: set[str]) -> None:
    for s in ALL_16_SOURCES:
        assert f"{s}_NI" in present, f"{s} does not reach NI"


def test_all_sixteen_sources_reach_ni(all_nets):
    _check_all_sixteen_sources_reach_ni(all_nets)


def test_all_sixteen_sources_reach_ni_fires_on_missing_source(all_nets):
    corrupted = set(all_nets) - {"A_JOY_X_NI"}
    with pytest.raises(AssertionError, match="A_JOY_X"):
        _check_all_sixteen_sources_reach_ni(corrupted)


def _check_reward_is_recorded_twice(present: set[str]) -> None:
    assert {"RWD_CMD", "RWD_DLVR"} <= present, "reward is not recorded as two distinct named nets (commanded, delivered)"


def test_reward_is_recorded_twice(all_nets):
    _check_reward_is_recorded_twice(all_nets)


def test_reward_is_recorded_twice_fires_on_missing_net(all_nets):
    corrupted = set(all_nets) - {"RWD_DLVR"}
    with pytest.raises(AssertionError):
        _check_reward_is_recorded_twice(corrupted)


def _check_agnd_and_dgnd_are_distinct_nets(present: set[str]) -> None:
    assert "AGND" in present and "DGND" in present, "AGND and/or DGND missing entirely"


def test_agnd_and_dgnd_are_distinct_nets(all_nets):
    _check_agnd_and_dgnd_are_distinct_nets(all_nets)


def test_agnd_and_dgnd_are_distinct_nets_fires_on_missing_rail(all_nets):
    corrupted = set(all_nets) - {"AGND"}
    with pytest.raises(AssertionError):
        _check_agnd_and_dgnd_are_distinct_nets(corrupted)


# ===========================================================================
# 6-12: beyond the brief -- the properties that have actually been at risk on this
# board, each with its own negative control.
# ===========================================================================

# --- 6: no +5V net may reach a sync-module GPIO pin. -----------------------------------

_GPIO_PINFUNCTION_RE = re.compile(r"^GPIO\d+_\d+$")


def _non_module_gpio_refs(nodes) -> set[str]:
    """Rev B three-sided, Task 4: the booth-fiber microcontroller (U78, RP2354A) names its pins
    "GPIOn" too, so the pattern below no longer identifies the sync module's header alone. The
    MCU is told apart by its own core-regulator pins (VREG_*), which no header has; its pads
    are checked against their own rules in tests/hardware/test_booth_fiber.py."""
    return {r for nl in nodes.values() for r, _p, pf, _pt in nl if pf and pf.startswith("VREG_")}
# 'GPIOn_m' is this project's own unique pinfunction shape for the sync-module header's
# own GPIO-named pins (hardware/README.md's own "pinfunction" gotcha: kicad-cli's export
# always writes "{pin name}_{pin number}", confirmed directly against the real exported
# netlist while writing this test -- e.g. "GPIO25_22" for GPIO25 landing on physical pin
# 22). No other symbol in this whole project names a pin "GPIOn" (MCP23017's own pins are
# "GPA"/"GPB"-prefixed, MCP2221A's own are bare "GP0".."GP3" -- neither collides with this
# pattern), so a pinfunction match alone identifies a sync-module GPIO pin without first
# needing to look up the header's own reference designator.


def _check_no_5v_on_sync_module_gpio(nodes: dict[str, list[Node]]) -> None:
    mcu = _non_module_gpio_refs(nodes)
    hits = [(ref, pin, pf) for ref, pin, pf, _pt in nodes.get("+5V", [])
            if pf and _GPIO_PINFUNCTION_RE.match(pf) and ref not in mcu]
    assert not hits, (
        f"+5V reaches a sync-module GPIO pin directly: {hits} -- the module is 3.3V and "
        f"NOT 5V tolerant (this hazard reached two sheets by omission before being "
        f"caught: RWD_DLVR's own +5V origin at pi-interface.kicad_sch/Task 9, and the "
        f"comparator pull-up domain at comparators.kicad_sch/Task 10d)"
    )


def test_no_5v_reaches_sync_module_gpio(nodes):
    _check_no_5v_on_sync_module_gpio(nodes)


def test_no_5v_reaches_sync_module_gpio_fires_on_direct_short(nodes):
    corrupted = dict(nodes)
    corrupted["+5V"] = list(nodes.get("+5V", [])) + [("J7", "38", "GPIO20_38", "passive")]
    with pytest.raises(AssertionError, match="GPIO20_38"):
        _check_no_5v_on_sync_module_gpio(corrupted)


# --- 7: every comparator pull-up on +3V3, never +5V. ------------------------------------

# Rev B three-sided, Task 2: PD1_COMP and PD2_COMP lose their comparators (and pull-ups) here; plan
# Task 5 drives them from the fiber receivers and gives them pull-ups chosen for the fail-safe
# level. Until then only ACC_TRIG has a comparator, so only it is checked here.
COMPARATOR_OUTPUTS = ["ACC_TRIG"]


def _check_comparator_pullups_on_3v3_never_5v(nodes: dict[str, list[Node]]) -> None:
    for out_net in COMPARATOR_OUTPUTS:
        bridging_3v3 = _bridging_resistor_refs(nodes, "+3V3", out_net)
        assert bridging_3v3, f"{out_net}: no resistor bridges +3V3<->{out_net} -- a pull-up is missing"
        bridging_5v = _bridging_resistor_refs(nodes, "+5V", out_net)
        assert not bridging_5v, (
            f"{out_net}: a resistor bridges +5V<->{out_net} directly ({bridging_5v}) -- "
            f"this line wires DIRECTLY into the sync module's own 3.3V-only GPIO "
            f"(pi-interface.kicad_sch); a +5V pull-up would destroy it the first time "
            f"this line goes idle-high"
        )


def test_comparator_pullups_on_3v3_never_5v(nodes):
    _check_comparator_pullups_on_3v3_never_5v(nodes)


def test_comparator_pullups_on_3v3_never_5v_fires_on_5v_pullup(nodes):
    r_ref = next(iter(_bridging_resistor_refs(nodes, "+3V3", "ACC_TRIG")))
    stray = next(n for n in nodes["+3V3"] if n[0] == r_ref)
    corrupted = dict(nodes)
    corrupted["+5V"] = list(nodes.get("+5V", [])) + [stray]
    with pytest.raises(AssertionError, match="ACC_TRIG"):
        _check_comparator_pullups_on_3v3_never_5v(corrupted)


# --- 8: every I2C bus pull-up (this task's own new bus) on +3V3, never +5V. ------------

I2C_BUS_NETS = ["I2C_SDA", "I2C_SCL"]


def _check_i2c_pullups_on_3v3_never_5v(nodes: dict[str, list[Node]]) -> None:
    for bus_net in I2C_BUS_NETS:
        bridging_3v3 = _bridging_resistor_refs(nodes, "+3V3", bus_net)
        assert bridging_3v3, f"{bus_net}: no resistor bridges +3V3<->{bus_net} -- a bus pull-up is missing"
        bridging_5v = _bridging_resistor_refs(nodes, "+5V", bus_net)
        assert not bridging_5v, (
            f"{bus_net}: a resistor bridges +5V<->{bus_net} directly ({bridging_5v}) -- "
            f"this bus runs every device (MCP2221A, both MCP23017s, the MCP4728) at "
            f"+3V3 specifically for logic-level consistency (control-usb-i2c.kicad_sch's "
            f"own module docstring); a +5V pull-up would push an out-of-spec high onto "
            f"every 3.3V-VDD device's own SDA/SCL input"
        )


def test_i2c_pullups_on_3v3_never_5v(nodes):
    _check_i2c_pullups_on_3v3_never_5v(nodes)


def test_i2c_pullups_on_3v3_never_5v_fires_on_5v_pullup(nodes):
    r_ref = next(iter(_bridging_resistor_refs(nodes, "+3V3", "I2C_SDA")))
    stray = next(n for n in nodes["+3V3"] if n[0] == r_ref)
    corrupted = dict(nodes)
    corrupted["+5V"] = list(nodes.get("+5V", [])) + [stray]
    with pytest.raises(AssertionError, match="I2C_SDA"):
        _check_i2c_pullups_on_3v3_never_5v(corrupted)


# --- 9: AISENSE tied to AGND on every NI connector. -------------------------------------

NI_CONNECTOR_VALUES = [
    "Connector 0 (analog + AISENSE, task PC NI)",       # taskpc-digital.kicad_sch, Task 8
    "Connector 0 (analog + AISENSE, recording NI)",     # analog-ni.kicad_sch, Task 10b
]
AISENSE_PIN = "62"  # NI's own "AI SENSE" physical pin on this connector family, both cards


def _check_aisense_tied_to_agnd(nodes: dict[str, list[Node]], values: dict[str, str]) -> None:
    for value in NI_CONNECTOR_VALUES:
        refs = [r for r, v in values.items() if v == value]
        assert len(refs) == 1, f"{value!r}: expected exactly 1 instance, found {refs}"
        ref = refs[0]
        hit = any(r == ref and pin == AISENSE_PIN for r, pin, _pf, _pt in nodes.get("AGND", []))
        assert hit, f"{value!r} ({ref}) pin {AISENSE_PIN} (AISENSE) is not tied to AGND"


def test_aisense_tied_to_agnd_on_every_ni_connector(nodes, values):
    _check_aisense_tied_to_agnd(nodes, values)


def test_aisense_tied_to_agnd_on_every_ni_connector_fires_on_dropped_tie(nodes, values):
    ref = next(r for r, v in values.items() if v == "Connector 0 (analog + AISENSE, recording NI)")
    corrupted = dict(nodes)
    corrupted["AGND"] = [n for n in nodes.get("AGND", []) if not (n[0] == ref and n[1] == AISENSE_PIN)]
    with pytest.raises(AssertionError, match="AISENSE"):
        _check_aisense_tied_to_agnd(corrupted, values)


# --- 10: both isolated domains pin-disjoint from every non-isolated rail. --------------

ISOLATED_RAILS = {"NI_5V", "NI_GND", "ISO_P12", "ISO_N12", "INTAN_GND", "ISO_5V",
                  "ISO_5V_RTN"}  # ISO_5V_RTN added at finding F5 -- see RAIL_VOLTS.
NON_ISOLATED_RAILS = {"+12V", "-12V", "+5V", "+3V3", "AGND", "DGND"}


def _check_isolated_domains_pin_disjoint(nodes: dict[str, list[Node]]) -> None:
    """Checked at PIN level, not reference level -- see module docstring, #10. A
    component that legitimately straddles BY DESIGN (an ACSL optocoupler's LED pins vs.
    its own detector pins, an isolated DC-DC's primary vs. secondary, an INA105
    difference amplifier's '-' input vs. its own REF/power) has SOME pins on each side,
    which this check does not and structurally cannot flag; only a single PIN present in
    both sets at once would, which is always a real short, independent of which
    reference it belongs to -- so this needs no per-component exception list at all."""
    iso_pins = {p for rail in ISOLATED_RAILS for p in _pins(nodes, rail)}
    non_iso_pins = {p for rail in NON_ISOLATED_RAILS for p in _pins(nodes, rail)}
    overlap = iso_pins & non_iso_pins
    assert not overlap, (
        f"pin(s) {overlap} appear on both an isolated-domain rail ({sorted(ISOLATED_RAILS)}) "
        f"and a non-isolated rail ({sorted(NON_ISOLATED_RAILS)}) -- a single pin cannot "
        f"legitimately be on both sides of a galvanic barrier"
    )


def test_isolated_domains_pin_disjoint_from_non_isolated(nodes):
    _check_isolated_domains_pin_disjoint(nodes)


def test_isolated_domains_pin_disjoint_from_non_isolated_fires_on_shared_pin(nodes):
    phantom = ("DBG99", "1", "", "passive")
    corrupted = dict(nodes)
    corrupted["NI_GND"] = list(nodes.get("NI_GND", [])) + [phantom]
    corrupted["DGND"] = list(nodes.get("DGND", [])) + [phantom]
    with pytest.raises(AssertionError, match="DBG99"):
        _check_isolated_domains_pin_disjoint(corrupted)


# --- 11: AGND and DGND are genuinely distinct nets (not merely both present). ----------


def _check_agnd_dgnd_share_no_pin(nodes: dict[str, list[Node]]) -> None:
    agnd_pins = _pins(nodes, "AGND")
    dgnd_pins = _pins(nodes, "DGND")
    assert agnd_pins, "AGND has no nodes at all"
    assert dgnd_pins, "DGND has no nodes at all"
    shared = agnd_pins & dgnd_pins
    assert not shared, f"AGND and DGND share pin(s) {shared} directly -- not genuinely distinct nets"


def test_agnd_dgnd_share_no_pin(nodes):
    _check_agnd_dgnd_share_no_pin(nodes)


def test_agnd_dgnd_share_no_pin_fires_on_direct_short(nodes):
    phantom = ("DBG98", "1", "", "passive")
    corrupted = dict(nodes)
    corrupted["AGND"] = list(nodes.get("AGND", [])) + [phantom]
    corrupted["DGND"] = list(nodes.get("DGND", [])) + [phantom]
    with pytest.raises(AssertionError, match="DBG98"):
        _check_agnd_dgnd_share_no_pin(corrupted)


# --- 12: RWD_CMD and RWD_DLVR are genuinely distinct nets (not merely both present). ---


def _check_reward_nets_electrically_distinct(nodes: dict[str, list[Node]]) -> None:
    cmd_pins = _pins(nodes, "RWD_CMD")
    dlvr_pins = _pins(nodes, "RWD_DLVR")
    assert cmd_pins, "RWD_CMD has no nodes at all"
    assert dlvr_pins, "RWD_DLVR has no nodes at all"
    assert cmd_pins != dlvr_pins, (
        "RWD_CMD and RWD_DLVR have IDENTICAL node sets -- they are the same physical net "
        "under two different labels, which would make commanded and delivered "
        "indistinguishable in every recording"
    )


def test_reward_cmd_and_dlvr_are_electrically_distinct(nodes):
    _check_reward_nets_electrically_distinct(nodes)


def test_reward_cmd_and_dlvr_are_electrically_distinct_fires_on_collapsed_nets(nodes):
    corrupted = dict(nodes)
    corrupted["RWD_DLVR"] = list(nodes["RWD_CMD"])  # simulate the two nets merging
    with pytest.raises(AssertionError, match="IDENTICAL node sets"):
        _check_reward_nets_electrically_distinct(corrupted)


# ===========================================================================
# 13-14: TWO-HOP questions about PATHS, which no one-hop question about a NET can
# answer.
#
# Every verification blind spot found on this branch has had the same shape. Checks 6
# and 7 above are the two clearest examples, and they sit right next to each other:
# `_check_no_5v_on_sync_module_gpio` matches only a LITERAL "+5V" node on a GPIO pin, and
# `_check_comparator_pullups_on_3v3_never_5v` sees only resistor BRIDGES. Neither can see
# `+5V -> 430R -> optocoupler LED -> GPIO`, which is the same hazard two hops out; nothing
# anywhere examined a DRIVER'S OWN NEGATIVE RAIL (an open-collector output's LOW level is
# its part's V-, so an LM339 on -12V put -11.9V onto GPIO20/21/25 through no protection at
# all); and nothing summed a net's total sink load ACROSS SHEETS, so five nets each carried
# two optocoupler LEDs -- invisible to any checker reasoning one sheet at a time, because
# opto-ni sees one LED on the net and opto-intan sees one LED on the net.
#
# Both checks below are deliberately written over the WHOLE snapshot rather than over an
# enumerated list of known-interesting nets: the defects they exist to catch all arrived
# as a LATER sheet adding a node to an EARLIER sheet's net, which no enumerated list
# written before that sheet existed could have anticipated.
# ===========================================================================

# Rails, and what each one actually is in volts. Hardcoded on purpose: this board has a
# small, fixed rail set, and the whole point of check 13 is to reason about VOLTAGE, which
# a netlist does not carry. `_rail_nets()` below cross-checks this table against the
# snapshot so a new rail cannot be added to the board without being given a voltage here.
RAIL_VOLTS = {
    "+3V3": 3.3, "+5V": 5.0, "+12V": 12.0, "-12V": -12.0,
    "AGND": 0.0, "DGND": 0.0,
    "NI_5V": 5.0, "NI_5V_FB_RAW": 5.0, "NI_GND": 0.0,
    "ISO_5V": 5.0, "INTAN_GND": 0.0,
    # ISO_5V_RTN: the F5 converter's own secondary return, joined to INTAN_GND at NT4
    # rather than merged into it, so the switcher's return current reaches the Intan
    # reference through one controlled tie. Same net at 0 V for every purpose here.
    "ISO_5V_RTN": 0.0,
    # U63_VIN: the F5 converter's own +Vin, downstream of the series inductor (L1) of
    # Traco's EN 55032 class A input filter (layout task L1, 2026-11-20). It is +5V
    # through 4.7 uH and 0.15 ohm, so +5 V for every purpose here.
    "U63_VIN": 5.0,
    "ISO_P12": 12.0, "ISO_N12": -12.0,
    "ISO_P15_RAW": 15.0, "ISO_P15_FILT": 15.0,
    "ISO_N15_RAW": -15.0, "ISO_N15_FILT": -15.0,
    # Rev B three-sided, Task 4 (booth-fiber): the fiber branch's +5 V (Task 6 fuses it), the
    # MCU's 3.3 V from U79, its core's 1.1 V, the filtered VREG_AVDD, and the regulator's
    # switch node, which swings between 0 and VREG_VIN (3.3 V).
    "+5V_FIB": 5.0, "+3V3_FIB": 3.3, "+1V1_FIB": 1.1, "MCU_VREG_AVDD": 3.3, "MCU_VREG_LX": 3.3,
    # Task 4 fix round 3 (comparators): U91's V-, two BAT54 drops below AGND ([acc_clamp] vn_v,
    # -0.9 to -0.3 V), priced at its most negative.
    "ACC_CLAMP_VN": -0.9,
    # Task 5 fix round 1 (ruling 160 (j)): the reward LED's anode supply, +5V_FIB through U104's
    # switch (TPS22918), so at most +5V_FIB.
    "RWD_TX_VOUT": 5.0,
    # Task 5b item 3 (ruling 162 (d)): the hub link's AFBR pair's VCC nodes, +3V3_FIB through 1 uH.
    "U109_VCC": 3.3, "U110_VCC": 3.3,
    "U111_VCC": 3.3, "U112_VCC": 3.3,     # Task 5b item 4: the spare pair's (DNP)
}

# What a sync-module GPIO pad tolerates: 0V to +3V3. The module is 3.3V and NOT 5V
# tolerant, and its pads' absolute minimum is -0.5V (spec Sec.4; pi-interface.kicad_sch's
# own GPIO_PIN_SPEC records that several of these nets reach the header with kind="direct"
# -- no series resistance, no clamp, nothing).
GPIO_SAFE_MIN_V, GPIO_SAFE_MAX_V = 0.0, 3.3


def _rail_nets(nodes: dict[str, list[Node]]) -> set[str]:
    """Every net carrying at least one power pin -- derived from the snapshot, not listed
    by hand, so a rail that appears on a future sheet is picked up automatically. Asserts
    each one has a voltage in RAIL_VOLTS: a rail nobody has assigned a voltage to would
    otherwise be silently treated as harmless by check 13."""
    rails = {
        name for name, nl in nodes.items()
        if any("power" in pt for _ref, _pin, _pf, pt in nl)
    }
    unpriced = rails - set(RAIL_VOLTS)
    assert not unpriced, (
        f"rail(s) {sorted(unpriced)} carry power pins but have no entry in RAIL_VOLTS -- "
        f"add one. Check 13 reasons about VOLTAGE, and an unpriced rail would be silently "
        f"treated as safe to put on a 3.3V-only GPIO pad."
    )
    return rails


def _series_fet_channels(nodes: dict[str, list[Node]]) -> dict[str, set[str]]:
    """{reference: {drain net, source net}} for every MOSFET, read from the pin functions
    ("D_n", "S_n"): the channel a rail passes through when the FET is a series switch, as Q9
    (rev B three-sided Task 6) is between F6 and +5V_FIB. The gate is not a current path."""
    out: dict[str, dict[str, str]] = {}
    for name, nl in nodes.items():
        for ref, _pin, pf, _pt in nl:
            role = pf.split("_")[0]
            if ref.startswith("Q") and role in ("D", "S"):
                out.setdefault(ref, {})[role] = name
    return {ref: set(ds.values()) for ref, ds in out.items() if len(ds) == 2 and len(set(ds.values())) == 2}


def _two_terminal_passive_refs(nodes: dict[str, list[Node]]) -> dict[str, set[str]]:
    """{reference: {net, net}} for every component with EXACTLY two pins in the whole
    snapshot -- resistors, capacitors, ferrites, 2-pin headers. These are the parts a
    voltage can propagate straight through (a resistor to a rail IS that rail, softened),
    which is what makes them the right unit for "one hop"."""
    pins: dict[str, set[tuple[str, str]]] = {}
    nets_of: dict[str, set[str]] = {}
    for name, nl in nodes.items():
        for ref, pin, _pf, _pt in nl:
            pins.setdefault(ref, set()).add((ref, pin))
            nets_of.setdefault(ref, set()).add(name)
    return {ref: nets_of[ref] for ref, p in pins.items() if len(p) == 2}


def _part_nets(nodes: dict[str, list[Node]]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for name, nl in nodes.items():
        for ref, _pin, _pf, _pt in nl:
            out.setdefault(ref, set()).add(name)
    return out


def _reachable_rails(node: Node, rails, part_nets, two_pin) -> set[str]:
    """Which rails the given pin can actually impose on the net it sits on.

    PINTYPE-AWARE, and that is the entire point. The naive version of this check -- "does
    this pin's part touch a rail outside {+3V3, GND}" -- flags the LM339 comparator for
    its +12V supply, which is correct BY DESIGN: an open-collector output cannot source at
    all, so it can never pull its net above the +3V3 its own external pull-up provides. The
    same naive version therefore has to be relaxed until it stops seeing the real -12V
    defect too. Distinguishing the two is exactly the "examine the driver's NEGATIVE rail"
    question nothing on this board was asking:

      - open_collector: pulls DOWN only, to its part's most-negative supply. That rail,
        and only that rail, is what this pin can impose.
      - output / tri_state / bidirectional (push-pull): can drive to EITHER of its part's
        supplies.
      - power_in / power_out: the rail itself.
      - passive: no supply of its own, so the reach is structural -- any rail its part
        touches, plus any rail ONE two-terminal passive away from a net its part touches.
        That second clause is what sees `+5V -> 430R -> LED anode ... LED cathode -> GPIO`:
        the optocoupler is not a two-terminal part, so no bridge-shaped check can see
        through it, but its LED's anode net is one resistor from +5V.
      - input: nothing. A receiver imposes no voltage, which is why the HCT541/HCT32 input
        pins legitimately sitting on these nets are not false positives.
    """
    ref, _pin, _pf, pintype = node
    own = {n for n in part_nets.get(ref, set()) if n in rails}
    if "no_connect" in pintype:
        return set()
    if "power" in pintype:
        return own
    if "open_collector" in pintype:
        return {min(own, key=lambda n: RAIL_VOLTS[n])} if own else set()
    if any(k in pintype for k in ("output", "tri_state", "bidirectional")):
        return own
    # passive
    reach = set(own)
    for net in part_nets.get(ref, set()):
        for other_ref, other_nets in two_pin.items():
            if other_ref == ref or net not in other_nets:
                continue
            reach |= {n for n in other_nets if n in rails}
    return reach


def _check_gpio_nets_reach_no_unsafe_rail(nodes: dict[str, list[Node]]) -> None:
    rails = _rail_nets(nodes)
    part_nets = _part_nets(nodes)
    two_pin = _two_terminal_passive_refs(nodes)
    mcu = _non_module_gpio_refs(nodes)
    header_refs = {
        ref for nl in nodes.values() for ref, _p, pf, _pt in nl
        if pf and _GPIO_PINFUNCTION_RE.match(pf) and ref not in mcu
    }
    hazards = []
    for name, nl in nodes.items():
        if not any(pf and _GPIO_PINFUNCTION_RE.match(pf) and r not in mcu for r, _p, pf, _pt in nl):
            continue
        for node in nl:
            ref, pin, _pf, pintype = node
            if ref in header_refs or "input" in pintype:
                continue
            unsafe = sorted(
                r for r in _reachable_rails(node, rails, part_nets, two_pin)
                if not (GPIO_SAFE_MIN_V <= RAIL_VOLTS[r] <= GPIO_SAFE_MAX_V)
            )
            if unsafe:
                hazards.append((name, ref, pin, pintype, unsafe))
    assert not hazards, (
        f"{len(hazards)} path(s) can impose an out-of-range voltage on a sync-module GPIO "
        f"net (safe range {GPIO_SAFE_MIN_V}V..{GPIO_SAFE_MAX_V}V; the module is 3.3V, is "
        f"NOT 5V tolerant, and its pads' absolute minimum is -0.5V):\n  "
        + "\n  ".join(
            f"{net}: {ref} pin {pin} ({pintype}) reaches {rs}" for net, ref, pin, pintype, rs in hazards
        )
        + "\n(net, pin, pintype, reachable rails). Two real defects had exactly this "
        "shape and neither was visible to any existing check: an LM339 whose V- was -12V, "
        "making every open-collector output LOW ~-11.9V straight into GPIO20/21/25; and "
        "ACSL-6400 LEDs on PD1_COMP/PD2_COMP whose anodes sat on +5V through 430R, so "
        "GPIO20/21 idled ~3.6-3.8V and took ~7mA into an unpowered pad."
    )


def test_gpio_nets_reach_no_unsafe_rail(nodes):
    _check_gpio_nets_reach_no_unsafe_rail(nodes)


def test_gpio_nets_reach_no_unsafe_rail_fires_on_negative_driver_rail(nodes):
    """The LM339-on--12V defect, reproduced exactly: move the comparator's V- pin from
    AGND to -12V and nothing else. Every output stays open-collector, every pull-up stays
    on +3V3, every net keeps the same node count -- the ONLY difference is one power pin's
    net, which is all the real defect ever was."""
    lm_vneg = next(n for n in nodes["AGND"] if n[0] == "U54" and n[1] == "12")
    corrupted = dict(nodes)
    corrupted["AGND"] = [n for n in nodes["AGND"] if n != lm_vneg]
    corrupted["-12V"] = list(nodes.get("-12V", [])) + [lm_vneg]
    with pytest.raises(AssertionError, match=r"open_collector.*-12V"):
        _check_gpio_nets_reach_no_unsafe_rail(corrupted)


def test_gpio_nets_reach_no_unsafe_rail_fires_on_led_two_hops_from_5v(nodes):
    """The other half: an optocoupler LED cathode put back onto PD1_COMP. +5V is TWO hops
    away (rail -> 430R -> LED anode net, then through the LED to the cathode), so neither
    check 6 (literal +5V node on a GPIO pin) nor check 7 (resistor bridge) sees it.

    Matches on '+5V' specifically, not just 'U61 pin 6' -- U61 (the whole ACSL-6400
    package) already has OTHER pins on NI_5V (its own VDD, unrelated to this test's
    fabricated cathode), and NI_5V is unsafe too, so `own` alone (the zero-hop "does this
    REF touch a rail anywhere" half of _reachable_rails, not the two-hop bridge-through-a-
    passive half this test exists to exercise) already makes ANY U61 pin report a hazard.
    A match on 'U61 pin 6' alone is satisfied by that alone and stays green even with the
    whole two-hop clause deleted from _reachable_rails (confirmed by deleting it: all 34
    tests in this file, including this one, still pass). '+5V' is reachable only via the
    LED-anode-resistor bridge (U61's own package never has a pin directly on '+5V'), so
    requiring it actually depends on the two-hop logic."""
    corrupted = dict(nodes)
    corrupted["PD1_COMP"] = list(nodes["PD1_COMP"]) + [("U61", "6", "CATHODE3_6", "passive")]
    with pytest.raises(AssertionError, match=r"U61 pin 6.*\+5V"):
        _check_gpio_nets_reach_no_unsafe_rail(corrupted)


def test_gpio_nets_reach_no_unsafe_rail_does_not_fire_on_12v_comparator_supply(nodes):
    """The false positive this check is specifically shaped to avoid, asserted rather
    than assumed. The LM339 runs from +12V and its outputs wire straight to GPIO20/21/25;
    that is correct, because an open-collector output cannot source, so its net is pulled
    up only by the +3V3 resistor. A check that flagged it would have to be loosened until
    it stopped seeing the -12V defect as well."""
    lm_out = next(n for n in nodes["ACC_TRIG"] if n[0] == "U54")
    assert "open_collector" in lm_out[3]
    assert "+12V" in _part_nets(nodes)["U54"]
    _check_gpio_nets_reach_no_unsafe_rail(nodes)


# --- 14: per-driver-pin sink load, summed across sheets. --------------------------------

# Maximum sink current this board may ASK OF a given part's output pin, in mA -- datasheet
# IOL figures, one per part actually placed:
#
#   SN74AHCT541PW is rated IOL = 8mA, and every one of its LED-driving pins is asked for
#   7.33mA -- fully compliant, with margin. The LED current itself is not a free choice
#   (the ACSL-6400's own requirements: 7-15mA recommended, 7.0mA WORST-CASE switching
#   threshold, so anything much lower risks a marginal part not switching at all --
#   gen_breakout_opto_ni.py's own derivation), so the part is what had to give: the
#   original SN74HCT541PW (6mA rated IOL) put 7.33mA 22% over its own rated sink, still
#   far inside its 25mA per-pin absolute maximum but past the datasheet's own guaranteed-
#   VOL condition -- and self-consistently against the part's own ~55 ohm output
#   impedance (not the single 6mA test point), the real current is closer to ~7.18mA,
#   uncomfortably close to the LED's own 7.0mA floor. SN74AHCT541PW -- identical pinout
#   and TSSOP-20 footprint, a Value/MPN swap with zero refdes churn -- is what is placed
#   on U8-U11 (taskpc-digital.kicad_sch) and U15 (pi-interface.kicad_sch) now. The budget
#   below is kept at 7.5mA (comfortably under the new 8mA rating, not loosened to it) so
#   a SECOND LED on the same pin (14.7mA) still fails hard either way.
MAX_SINK_MA = {
    "SN74AHCT541PW": 7.5,
    "SN74AHCT540PW": 7.5,  # rev B Task 4: U75, the '541's inverting twin (SCLS268N p.4)
    "SN74HCT32D": 4.0,
    "SN74HCT14D": 4.0,
    "SN74LVC541APW": 24.0,
    "ACSL-6400-00TE": 13.0,
    "ACSL-6420-00TE": 13.0,
    "LM339": 6.0,
}

LED_VF_V = 1.52   # ACSL-6400 typ at I_F=10mA, the closest datasheet test point
DRIVER_VOL_V = 0.33  # SN74HCT541's own max at IOL=6mA -- the same approximation
# gen_breakout_opto_ni.py used to pick 430R in the first place.


def _parse_ohms(value: str) -> float | None:
    v = value.strip().replace("R", "").replace("Ω", "")
    mult = 1.0
    if v.endswith("k"):
        v, mult = v[:-1], 1e3
    elif v.endswith("M"):
        v, mult = v[:-1], 1e6
    try:
        return float(v) * mult
    except ValueError:
        return None


def _net_sink_ma(name, nl, nodes, values, rails, two_pin) -> tuple[float, list[str]]:
    """Total current a driver pulling this net LOW has to sink, and how it breaks down."""
    total, why = 0.0, []
    for ref, pin, pf, _pt in nl:
        # Optocoupler LED: current is set by the series resistor on the MATCHING channel's
        # anode net, found via the pinfunction's own channel index ("CATHODE3_6" pairs with
        # "ANODE3_*" on the same package) -- derived, not assumed to be 7.33mA, so a
        # resistor-value edit moves this number instead of silently invalidating it.
        if not (pf or "").startswith("CATHODE"):
            continue
        chan = pf[len("CATHODE"):].split("_")[0]
        anode = next(
            (
                (n2, r2, p2) for n2, nl2 in nodes.items() for r2, p2, pf2, _t2 in nl2
                if r2 == ref and (pf2 or "").startswith(f"ANODE{chan}_")
            ),
            None,
        )
        assert anode, f"{name}: LED cathode {ref}.{pin} ({pf}) has no matching ANODE{chan} pin on {ref}"
        anode_net = anode[0]
        for r_ref in {r for r, _p, _pf, _t in nodes[anode_net]} & set(two_pin):
            rail = next((n for n in two_pin[r_ref] if n in rails), None)
            ohms = _parse_ohms(values.get(r_ref, ""))
            if rail is None or not ohms:
                continue
            ma = (RAIL_VOLTS[rail] - DRIVER_VOL_V - LED_VF_V) / ohms * 1000
            total += ma
            why.append(f"LED {ref}.{pin} via {r_ref} from {rail}: {ma:.2f}mA")
    for r_ref in {r for r, _p, _pf, _t in nl} & set(two_pin):
        rail = next((n for n in two_pin[r_ref] if n in rails and RAIL_VOLTS[n] > 0), None)
        ohms = _parse_ohms(values.get(r_ref, ""))
        if rail is None or not ohms:
            continue
        ma = (RAIL_VOLTS[rail] - DRIVER_VOL_V) / ohms * 1000
        total += ma
        why.append(f"pull-up {r_ref} to {rail}: {ma:.2f}mA")
    # A SOURCED LED (rev B Task 4, the stim trigger) loads its driver pins too, from the
    # high side: same formula, the driver's own VCC in place of the anode rail.
    for b in _sourced_led_branches(nodes, values, two_pin):
        if b["drive_net"] != name:
            continue
        ma = (RAIL_VOLTS[b["rail"]] - DRIVER_VOL_V - LED_VF_V) / b["ohms"] * 1000
        total += ma
        why.append(f"sourced LED {b['opto']}.{b['pin']} via {b['r_ref']} from {b['rail']}: {ma:.2f}mA")
    return total, why


def _check_driver_pin_sink_load(nodes: dict[str, list[Node]], values: dict[str, str]) -> None:
    """Per-PIN, which after finding F1 is not the same number as per-NET.

    When two buffer outputs are tied together and both pull low, each sinks roughly half
    the branch current -- so the load a PIN carries is the net total divided by the number
    of outputs actually driving that net. Charging the whole branch to each pin (which is
    what this check did before F1) rejects a design that is genuinely inside spec: 249R
    delivers ~12.7mA, which is over one AHCT541 pin's 7.5mA budget and comfortably inside
    two.

    The division is deliberately by the count of DRIVING OUTPUTS ON THE NET, not by a
    per-part assumption, and check 18b asserts separately that those outputs have tied
    inputs -- without which they are not a parallel pair at all and the division would be
    unearned. Splitting the two makes this check safe to divide: nothing can lower its
    reported load except a second output that check 18b has already proved is wired to
    drive in lockstep with the first.
    """
    rails = _rail_nets(nodes)
    two_pin = _two_terminal_passive_refs(nodes)
    overloaded = []
    for name, nl in nodes.items():
        drivers = [
            (ref, pin) for ref, pin, _pf, pt in nl
            if values.get(ref) in MAX_SINK_MA
            and any(k in pt for k in ("output", "tri_state", "open_collector"))
            and "no_connect" not in pt
        ]
        if not drivers:
            continue
        total, why = _net_sink_ma(name, nl, nodes, values, rails, two_pin)
        share = total / len(drivers)
        for ref, pin in drivers:
            budget = MAX_SINK_MA[values[ref]]
            if share > budget + 1e-6:
                overloaded.append((
                    name, ref, pin, values[ref], round(share, 2), budget, len(drivers),
                    round(total, 2), why,
                ))
    assert not overloaded, (
        f"{len(overloaded)} driver pin(s) are asked to sink more than this board allows "
        f"that part:\n  "
        + "\n  ".join(
            f"{ref} pin {pin} ({part}) on {net}: {sh}mA/pin > {budget}mA "
            f"({tot}mA across {n} paralleled output(s)) -- " + "; ".join(why)
            for net, ref, pin, part, sh, budget, n, tot, why in overloaded
        )
        + "\nThis is summed ACROSS SHEETS on purpose. The real defect was five nets each "
        "carrying two optocoupler LEDs (~14.7mA against a 6mA or 4mA IOL), and no checker "
        "reasoning one sheet at a time could see it: opto-ni saw one LED on the net and "
        "opto-intan saw one LED on the same net. The worst case, RWD_DLVR off a 4mA "
        "74HCT32, would have left RWD_DLVR_PI stuck HIGH -- the sync module recording "
        "reward-delivered continuously."
    )


def test_driver_pin_sink_load(nodes, values):
    _check_driver_pin_sink_load(nodes, values)


def test_driver_pin_sink_load_fires_on_doubled_led(nodes, values):
    """The defect verbatim: opto-intan's own LED put back onto the net opto-ni's LED is
    already on, so one HCT541 pin drives both. Rev B: U64 is gone, and since Task 4 the
    stim trigger's Intan LED is sourced rather than sunk, so the barcode's Intan LED
    (U65 channel 1, still sunk) is the one moved onto STIM_TRIG_BUF, which U61's NI LED
    is on."""
    led = ("U65", "6", "CATHODE1_6", "passive")
    corrupted = dict(nodes)
    corrupted["BARCODE_INTAN_BUF"] = [n for n in nodes["BARCODE_INTAN_BUF"] if tuple(n) != led]
    corrupted["STIM_TRIG_BUF"] = list(nodes["STIM_TRIG_BUF"]) + [led]
    # ruling 117 (2026-12-10): STIM_TRIG_BUF is U10's channel 6 (pin 12), was channel 2 (16)
    with pytest.raises(AssertionError, match=r"U10 pin 12"):
        _check_driver_pin_sink_load(corrupted, values)


def test_driver_pin_sink_load_fires_on_led_on_the_4ma_or_gate(nodes, values):
    """A SINGLE LED back on the 74HCT32 reward-OR output. One LED is inside the HCT541
    budget, so this can only fail on the per-part table actually being per-part."""
    corrupted = dict(nodes)
    corrupted["RWD_DLVR"] = list(nodes["RWD_DLVR"]) + [("U60", "8", "CATHODE4_8", "passive")]
    with pytest.raises(AssertionError, match=r"U12 pin 3 \(SN74HCT32D\)"):
        _check_driver_pin_sink_load(corrupted, values)


def test_driver_pin_sink_load_fires_on_dropping_one_of_a_parallel_pair(nodes, values):
    """FINDING F1's OWN TRAP, made executable: keep the 249R resistor and ship only one
    output per LED. That combination -- which is exactly what an earlier attempt at F1
    did, and why it was reverted -- puts ~12.7mA on a pin budgeted at 7.5mA.

    This is the control that keeps the per-pin division honest. The division is the one
    thing F1 loosened in this check, so it needs a test proving it does not simply make
    the check unfailable."""
    corrupted = dict(nodes)
    drivers = [n for n in nodes["EVT_D0_BUF"] if values.get(n[0]) == "SN74AHCT541PW"]
    assert len(drivers) == 2, f"expected a paralleled pair on EVT_D0_BUF, found {drivers}"
    corrupted["EVT_D0_BUF"] = [n for n in nodes["EVT_D0_BUF"] if n != drivers[-1]]
    with pytest.raises(AssertionError, match=r"EVT_D0_BUF.*1 paralleled output"):
        _check_driver_pin_sink_load(corrupted, values)


def test_driver_pin_sink_load_fires_on_a_third_led_across_a_parallel_pair(nodes, values):
    """The other way to abuse the division: keep the pair, add a third LED to the net.
    Two outputs sharing three LEDs is ~19mA/pin. Proves the division scales the load
    rather than excusing it."""
    corrupted = dict(nodes)
    corrupted["EVT_D0_BUF"] = list(nodes["EVT_D0_BUF"]) + [("U64", "2", "CATHODE1_2", "passive")]
    with pytest.raises(AssertionError, match=r"EVT_D0_BUF"):
        _check_driver_pin_sink_load(corrupted, values)


def test_driver_pin_sink_load_fires_on_pullup_value_drift(nodes, values):
    """Not only LEDs: an NI-side pull-up edited from 3.9k to 100R, which alone puts the
    optocoupler's own output stage over its 13mA."""
    r_ref = next(iter(_bridging_resistor_refs(nodes, "NI_5V", "EVT_D5_NI")))
    corrupted_values = dict(values)
    corrupted_values[r_ref] = "100"
    with pytest.raises(AssertionError, match=r"EVT_D5_NI"):
        _check_driver_pin_sink_load(nodes, corrupted_values)


# ===========================================================================
# 15-18: THE OTHER HALF OF EVERY TWO-SIDED CONSTRAINT (finding F1,
# hardware/breakout/parametric-audit.md).
#
# Check 14 above verifies that LED current does not EXCEED what the driver can sink.
# Nobody checked that it REACHES what the optocoupler needs to switch. Half a two-sided
# constraint was tested, and the untested half was wrong on 30 channels for seventy-three
# commits: 430R against a 7.0mA I_FH minimum delivers 4.4mA worst case, so those channels
# were never guaranteed to switch at all. Check 14 could not have caught it -- an
# under-driven LED sinks LESS than the budget, which is exactly what check 14 calls
# "pass".
#
# Every assertion below reads a VALUE and compares it against a DATASHEET LIMIT, rather
# than reading a net and comparing it against an expected name. The limits come from
# hardware/datasheet-params.toml -- a committed, static data file whose whole stated
# purpose is that "parametric checkers import limits from here rather than re-typing
# them, so a datasheet revision is a one-line change that propagates to every assertion".
# Reading it keeps this file's own hard-won independence intact (no KiCad, no import of
# hardware/gen/, runs unconditionally in CI): tomllib is stdlib, and the .toml is
# committed exactly like the snapshot beside it.
#
#   15. Every LED branch's WORST-CASE forward current clears the ACSL-6xx0's own
#       guardbanded switching floor -- the assertion whose absence let F1 survive.
#   16. Every LED branch's BEST-CASE forward current stays under the part's ABSOLUTE
#       MAXIMUM I_F. 15mA is an absolute maximum, not a recommendation; both ends of the
#       7-15mA window are hard, so shrinking the resistor to fix check 15 has to be
#       stopped from overshooting the other way.
#   17. Package GROUND-pin current, summed across every channel of a package. The
#       AHCT541's GND absolute maximum is 75mA, and the event bus idles at 0x0000 --
#       active-low drive means sixteen LEDs are lit CONTINUOUSLY, a steady state rather
#       than a transient. This is a per-PACKAGE limit that no per-PIN check can see.
#   18. Outputs wired in parallel onto one net must have their INPUTS tied to one net
#       too. Paralleling is what makes check 14 pass at 249R (the current divides), and
#       it is only safe while both outputs are guaranteed to drive the same direction --
#       two push-pull outputs disagreeing is a supply-to-ground short through the die,
#       not a marginal load.
# ===========================================================================


def _load_params() -> dict:
    """Datasheet limits, from the committed hardware/datasheet-params.toml. Missing is a
    broken checkout, not a skippable condition -- same reasoning as `_load_snapshot()`."""
    assert PARAMS.exists(), (
        f"{PARAMS} is missing. It is committed to the repository -- its absence means the "
        f"checkout is broken. Every limit below is a datasheet fact, not a preference."
    )
    return tomllib.loads(PARAMS.read_text())


@pytest.fixture(scope="module")
def params() -> dict:
    return _load_params()


# What sits in series BETWEEN a rail's nominal voltage and an LED anode fed from it, as
# (typical, maximum) volts. This is the "and the series drops in front of the rail" clause
# of the audit's own proposed assertion, and it is the entire reason F1 needs TWO resistor
# values rather than one:
#
#   +5V   arrives at the LEDs through F4 (1206L050 polyfuse) and D3 (SS14 reverse-polarity
#         diode), so the anode rail is NOT 5.00V. SS14's V_F is specified at 1.0A, not at
#         the ~0.45-0.50A this rail carries (datasheet-params.toml's own `note` on [ss14]
#         warns that using the 0.50V headline directly over-estimates the drop by enough
#         to change the resistor), so the estimated-at-450mA figures are the right ones.
#         The fuse contributes I x R_min.
#   ISO_5V is regulated locally, on the isolated side of the barrier, with nothing in
#         series -- so an LED fed from it sees the full 5.00V and the SAME resistor would
#         push it past the absolute maximum. Hence 249R on +5V and 301R on ISO_5V.
#   NI_5V  feeds no LED anode on this board (it feeds the NI-side pull-ups only), but is
#         priced here so the guard below cannot be satisfied vacuously if that changes.
#
# Derived from datasheet-params.toml at call time rather than written as literals here --
# see `_rail_series_drop_v()`.
# +5V worst-case rail load -- the current the series drop is evaluated AT. Rev A's was
# parametric-audit.md M7's "392 / 495 mA" on-board figure; rev B's (task 13, ruling R1) is
# the whole rail at 26 lit LEDs, the TMR's input included, from datasheet-params.toml
# [plus5v_budget], where its arithmetic is.
LED_RAIL_RATED_CURRENT_A = tomllib.loads(PARAMS.read_text())["plus5v_budget"]["rail_max_a"]

# The external +5V supply's tolerance. F1 makes this LOAD-BEARING rather than incidental:
# at a +-5% supply the LED tolerance spread is 1.95:1 against a 2.14:1 window, which fits
# with nothing to spare, so the fix shrinks the SPREAD rather than chasing the resistor.
# This number is therefore a specification the rig must meet, not an observation -- it
# belongs beside the current rating in the spec, and this assertion is what holds the
# design to it.
SUPPLY_TOL = 0.02
# E96 values (249, 301) are 1% parts; E24 (430) is nominally 5% but is held to the same
# 1% here deliberately, so a regression to a loose value cannot hide behind a wider
# tolerance band than the part it replaced.
R_LED_TOL = 0.01


GROUND_NETS = {"AGND", "DGND", "NI_GND", "INTAN_GND", "FAN_RTN", "ISO_5V_RTN"}


def _series_graph(nodes, values):
    """(series edges, supply-inlet nets) for the board's power tree.

    A SERIES element is a two-terminal part with both pins on non-ground nets -- a fuse or
    a reverse-polarity diode. A decoupling capacitor has one pin on ground and is a SHUNT;
    including it would bridge every rail to every other through the ground net and make
    any walk over this graph meaningless.

    The inlet is derived as the connector feeding two or more fuse input nets, rather than
    named: `+12V` (every op-amp's V+) and `FAN_12V` (four 3-pin fan headers) both look like
    "a net with a multi-pin part on it", and treating either as a supply source silently
    makes the cut tests below unfailable.
    """
    two_pin = _two_terminal_passive_refs(nodes)
    series = {
        ref: nets for ref, nets in two_pin.items()
        if len(nets) == 2 and not (nets & GROUND_NETS)
    }
    # A MOSFET's channel is a series element too when neither end is ground: Q9 and Q10, the
    # reverse-polarity PFETs (ruling 161); the low-side drivers have their sources on DGND.
    series |= {ref: nets for ref, nets in _series_fet_channels(nodes).items() if not (nets & GROUND_NETS)}
    fuse_nets = {
        name for name, nl in nodes.items()
        for ref, _p, _pf, _t in nl
        if ref.startswith("F") and not ref.startswith("FB") and values.get(ref) in POLYFUSE_PARAMS
    }
    conn_hits: dict[str, set[str]] = {}
    for name in fuse_nets:
        for ref, _p, _pf, _t in nodes[name]:
            if ref.startswith("J"):
                conn_hits.setdefault(ref, set()).add(name)
    source_nets = {n for ref, hits in conn_hits.items() if len(hits) >= 2 for n in hits}
    return series, source_nets


def _reachable_from_source(series, source_nets, without=None) -> set[str]:
    seen, frontier = set(source_nets), set(source_nets)
    while frontier:
        nxt = set()
        for ref, nets in series.items():
            if ref == without:
                continue
            if nets & frontier:
                nxt |= nets - seen
        seen |= nxt
        frontier = nxt
    return seen


def _supply_series_parts(nodes, values, rail: str) -> set[str]:
    """Every series part whose removal disconnects `rail` from the supply inlet -- i.e.
    the parts genuinely carrying that rail's current, found by a cut test rather than by
    following net names. Empty for a rail the inlet cannot reach at all (the isolated
    domains), which is the correct answer for them."""
    series, source_nets = _series_graph(nodes, values)
    if not source_nets or rail not in _reachable_from_source(series, source_nets):
        return set()
    return {
        ref for ref in series
        if rail not in _reachable_from_source(series, source_nets, without=ref)
    }


def _rail_series_drop_v(params: dict, nodes=None, values=None) -> dict[str, tuple[float, float]]:
    """{rail: (typical, maximum) volts dropped between the rail's nominal voltage and an
    LED anode fed from it} -- computed from the pinned datasheet parameters of the parts
    ACTUALLY IN THE PATH, found from the netlist, never written down as a literal and
    never named.

    Deriving the fuse rather than naming it is not fussiness. This function used to read
    `polyfuse_1206l050` by name, and finding M7 then changed `F4` to a `1206L110-C` whose
    R_min is 0.040 Ω instead of 0.150 Ω. A named lookup keeps returning the old part's
    drop forever: silently pessimistic here, but the identical pattern pointed the other
    way is how finding F1 happened in the first place -- a number that stayed true to a
    part the board no longer had.

    `nodes`/`values` are optional only so the pre-existing callers that pass just
    `params` keep working; when they are supplied the path is derived, and when they are
    not the conservative +5 V figures are used.
    """
    diode = params["ss14"]
    pfet = params["sqd50p04"]

    def drops_for(rail: str) -> tuple[float, float] | None:
        if nodes is None or values is None:
            return None
        parts = _supply_series_parts(nodes, values, rail)
        if not parts:
            return None
        fuse_r = sum(
            params[POLYFUSE_PARAMS[values[ref]]]["r_min_ohm"]
            for ref in parts if values.get(ref) in POLYFUSE_PARAMS
        )
        n_diodes = sum(1 for ref in parts if values.get(ref) == "SS14")
        # A series PFET (Q10 in D3's place, ruling 161 (l)) drops I x RDS(on): typical at 25 C,
        # maximum hot, both at -4.5 V (|VGS| is the rail, 4.9 V or more).
        fets = [params[PFET_SECTIONS[values[ref]]] for ref in parts if values.get(ref) in PFET_SECTIONS]
        fet_typ = sum(q["rds_on_typ_ohm_vgs_4v5"] for q in fets)
        fet_max = sum(q["rds_on_max_ohm_vgs_4v5"] * q["rds_hot_factor"] for q in fets)
        i = LED_RAIL_RATED_CURRENT_A
        return (n_diodes * diode["v_f_estimated_at_450ma_typ_v"] + i * (fuse_r + fet_typ),
                n_diodes * diode["v_f_estimated_at_450ma_max_v"] + i * (fuse_r + fet_max))

    # Fallback figures, used only when the caller supplies no netlist: today's F4 plus Q10.
    fallback_r = params["polyfuse_1206l110thyr"]["r_min_ohm"]
    out = {
        "+5V": (LED_RAIL_RATED_CURRENT_A * (fallback_r + pfet["rds_on_typ_ohm_vgs_4v5"]),
                LED_RAIL_RATED_CURRENT_A * (fallback_r + pfet["rds_on_max_ohm_vgs_4v5"] * pfet["rds_hot_factor"])),
        # Both regulated locally, on the isolated side of the barrier, with nothing in
        # series -- and structurally unreachable from the supply inlet, so the derivation
        # below returns nothing for them and these zeros stand.
        "ISO_5V": (0.0, 0.0),
        "NI_5V": (0.0, 0.0),
    }
    for rail in list(out):
        derived = drops_for(rail)
        if derived is not None:
            out[rail] = derived
    return out


def _led_branches(nodes: dict[str, list[Node]], values: dict[str, str], two_pin) -> list[dict]:
    """Every optocoupler LED on the board, with the rail and resistor that set its current.

    Found structurally, from the ACSL symbols' own ANODEn/CATHODEn pinfunctions, rather
    than from any enumerated list of channels -- the same decision checks 13 and 14 above
    already made and for the same reason: every defect these exist to catch arrived as a
    LATER sheet adding a channel an earlier list could not have anticipated. All 32 LED
    positions on this board (30 on +5V, 2 on ISO_5V) are picked up automatically.
    """
    out = []
    for name, nl in nodes.items():
        for ref, pin, pf, _pt in nl:
            if not (pf or "").startswith("CATHODE"):
                continue
            chan = pf[len("CATHODE"):].split("_")[0]
            anode_net = next(
                (n2 for n2, nl2 in nodes.items() for r2, _p2, pf2, _t2 in nl2
                 if r2 == ref and (pf2 or "").startswith(f"ANODE{chan}_")),
                None,
            )
            assert anode_net, f"{name}: LED cathode {ref}.{pin} ({pf}) has no matching ANODE{chan} pin"
            for r_ref in {r for r, _p, _pf, _t in nodes[anode_net]} & set(two_pin):
                rail = next((n for n in two_pin[r_ref] if n in ("+5V", "ISO_5V", "NI_5V")), None)
                ohms = _parse_ohms(values.get(r_ref, ""))
                if rail is None or not ohms:
                    continue
                # SERIES RESISTANCE ON THE CATHODE SIDE COUNTS TOO -- finding F2.
                # The LED's current is set by everything in the loop, not just the anode
                # resistor, and this board has one channel (the inbound stim input) whose
                # 100R panel-protection resistor sits INSIDE the current path rather than
                # beside it. Counting only the anode resistor reported 8.75 mA on that
                # branch where the truth is 6.57 mA -- i.e. it declared a starved channel
                # healthy, which is precisely the failure mode check 15 exists to prevent.
                #
                # Derived, not special-cased: a resistor on the cathode net whose OTHER
                # terminal is not a rail is in the loop. A pull-up returns to a rail and is
                # not; a driver output is not a two-terminal part at all. Every ordinary
                # channel yields 0 here, which is the correct answer for them.
                cathode_r = sum(
                    o for r2 in {rr for rr, _p2, _pf2, _t2 in nl} & set(two_pin)
                    if r2.startswith("R") and not (two_pin[r2] & set(RAIL_VOLTS))
                    and (o := _parse_ohms(values.get(r2, "")))
                )
                out.append({
                    "cathode_net": name, "opto": ref, "pin": pin,
                    "rail": rail, "r_ref": r_ref, "ohms": ohms,
                    "cathode_ohms": cathode_r, "total_ohms": ohms + cathode_r,
                    "mode": "sink", "drive_net": name,
                })
    out.extend(_sourced_led_branches(nodes, values, two_pin))
    return out


def _sourced_led_branches(nodes, values, two_pin) -> list[dict]:
    """LEDs lit by a buffer driving HIGH: cathode on a ground net, anode fed through one
    resistor from a buffer's OUTPUT net -- rev B Task 4's stim trigger, the one channel on
    the board wired so that "LED on" means "trigger". The current comes from the buffer's
    own VCC rail through its high side, so that rail is the branch's `rail` and the
    buffer's output net is its `drive_net`.

    Without this the stim LED simply vanished from checks 14-17 when it moved to a
    sourced drive: its cathode is on DGND and its resistor's far end is no rail, so the
    sink-only walk above skipped it silently."""
    out = []
    for name, nl in nodes.items():
        if name not in GROUND_NETS:
            continue
        for ref, pin, pf, _pt in nl:
            if not (pf or "").startswith("CATHODE"):
                continue
            chan = pf[len("CATHODE"):].split("_")[0]
            anode_net = next(
                (n2 for n2, nl2 in nodes.items() for r2, _p2, pf2, _t2 in nl2
                 if r2 == ref and (pf2 or "").startswith(f"ANODE{chan}_")),
                None,
            )
            assert anode_net, f"{name}: LED cathode {ref}.{pin} ({pf}) has no matching ANODE{chan} pin"
            for r_ref in {r for r, _p, _pf, _t in nodes[anode_net]} & set(two_pin):
                if not r_ref.startswith("R"):
                    continue
                (drive,) = two_pin[r_ref] - {anode_net} or {None}
                drivers = [r for r, _p, pf2, pt in nodes.get(drive, [])
                           if values.get(r) in MAX_SINK_MA and ("tri_state" in pt or "output" in pt)
                           and "no_connect" not in pt]
                ohms = _parse_ohms(values.get(r_ref, ""))
                if not drivers or not ohms:
                    continue
                vcc = {n2 for n2, nl2 in nodes.items() for r2, _p2, pf2, _t2 in nl2
                       if r2 == drivers[0] and (pf2 or "").startswith("VCC")}
                rail = next(iter(vcc & {"+5V", "ISO_5V", "NI_5V"}), None)
                assert rail, f"{drive}: sourced LED driver {drivers[0]} has no priced VCC rail ({vcc})"
                out.append({
                    "cathode_net": name, "opto": ref, "pin": pin,
                    "rail": rail, "r_ref": r_ref, "ohms": ohms,
                    "cathode_ohms": 0.0, "total_ohms": ohms,
                    "mode": "source", "drive_net": drive,
                })
    return out


def _led_current_bounds_ma(branch: dict, params: dict, drops: dict) -> tuple[float, float]:
    """(worst-case minimum, best-case maximum) forward current for one LED branch, in mA.

    The minimum stacks every tolerance the wrong way at once -- low supply, maximum
    series drop in front of the rail, maximum LED V_F, maximum driver V_OL, high
    resistor -- because that is the corner in which a marginal part fails to switch, and
    "it works on the bench" is exactly how F1 survived. The maximum stacks them the other
    way against an ABSOLUTE maximum, where a single overshooting unit is a dead part.
    """
    acsl, drv = params["acsl_6xx0"], params["sn74ahct541"]
    nominal = RAIL_VOLTS[branch["rail"]]
    drop_typ, drop_max = drops[branch["rail"]]
    r_total = branch.get("total_ohms", branch["ohms"])
    # A SOURCED LED (rev B Task 4) loses the driver's high-side drop instead of V_OL:
    # VCC - VOH at -8 mA, 4.5 - 3.8 = 0.7 V (SCLS269Q p.5, full temperature range).
    drv_drop = (drv["v_oh_test_vcc_v"] - drv["v_oh_min_v"]) if branch.get("mode") == "source" else drv["v_ol_max_v"]
    i_min = (
        (nominal * (1 - SUPPLY_TOL) - drop_max - acsl["v_f_max_v"] - drv_drop)
        / (r_total * (1 + R_LED_TOL))
    ) * 1000
    # Best case: the driver is barely conducting, so V_OL falls toward zero rather than
    # its rated value at full I_OL -- not a tolerance that can be stacked favourably here.
    i_max = (
        (nominal * (1 + SUPPLY_TOL) - drop_typ - acsl["v_f_min_v"])
        / (r_total * (1 - R_LED_TOL))
    ) * 1000
    return i_min, i_max


def _check_led_current_clears_switching_floor(nodes, values, params) -> None:
    two_pin = _two_terminal_passive_refs(nodes)
    drops = _rail_series_drop_v(params, nodes, values)
    floor = params["acsl_6xx0"]["i_fh_recommended_min_ma"]
    branches = _led_branches(nodes, values, two_pin)
    assert branches, "no optocoupler LED branches found at all -- this check would pass vacuously"
    unpriced = {b["rail"] for b in branches} - set(drops)
    assert not unpriced, (
        f"LED anode rail(s) {sorted(unpriced)} have no series-drop entry -- add one. A rail "
        f"with drops in front of it that nobody priced is precisely how F1 happened: the "
        f"resistor was sized against 5.00V at the anode, and the anode never saw 5.00V."
    )
    starved = []
    for b in branches:
        i_min, _ = _led_current_bounds_ma(b, params, drops)
        if i_min < floor - 1e-9:
            starved.append((b, round(i_min, 2)))
    assert not starved, (
        f"{len(starved)} optocoupler LED branch(es) are not guaranteed to switch -- "
        f"worst-case forward current below the ACSL-6xx0's own {floor}mA recommended "
        f"minimum (Broadcom AV02-0235EN Recommended Operating Conditions, footnote b: "
        f"'It is recommended that minimum 8 mA be used for best performance and to permit "
        f"guardband for LED degradation'; the hard I_FH minimum below which the part is "
        f"not specified to switch at all is "
        f"{params['acsl_6xx0']['i_fh_min_ma']}mA):\n  "
        + "\n  ".join(
            f"{b['cathode_net']}: LED {b['opto']}.{b['pin']} via {b['r_ref']}={b['ohms']:.0f}R "
            f"from {b['rail']}"
            + (f" (+{b['cathode_ohms']:.0f}R in the cathode path, {b['total_ohms']:.0f}R total)"
               if b.get("cathode_ohms") else "")
            + f": {ma}mA worst case"
            for b, ma in starved
        )
        + "\nThis is the OTHER HALF of check 14 above. That check verifies current does "
        "not EXCEED what the driver can sink; this one verifies it REACHES what the "
        "optocoupler needs to switch. Half of a two-sided constraint was tested and the "
        "untested half was wrong on 30 channels for seventy-three commits."
    )


def test_led_current_clears_switching_floor(nodes, values, params):
    _check_led_current_clears_switching_floor(nodes, values, params)


def test_led_current_clears_switching_floor_fires_on_resistor_drift(nodes, values, params):
    """The defect verbatim: one LED resistor back at the original 430R, which delivers
    ~5mA worst case against an 8mA floor."""
    b = next(b for b in _led_branches(nodes, values, _two_terminal_passive_refs(nodes))
             if b["cathode_net"] == "EVT_D0_BUF")
    corrupted = dict(values)
    corrupted[b["r_ref"]] = "430"
    with pytest.raises(AssertionError, match=r"EVT_D0_BUF.*430R"):
        _check_led_current_clears_switching_floor(nodes, corrupted, params)


def test_led_current_clears_switching_floor_fires_on_iso_rail_using_the_main_value(nodes, values, params):
    """The reason F1 needs TWO resistor values and not one. `+5V` reaches its LEDs through
    F4 and D3; `ISO_5V` is regulated locally with nothing in series. This control proves
    the check is genuinely rail-aware -- it moves an ISO_5V branch's resistor to the +5V
    value, which is a real over-drive on that rail, and must be caught by check 16 rather
    than passing because 'it is the same part'."""
    # A branch with NOTHING extra in the cathode path, so this control isolates the rail
    # difference it exists to test. The inbound stim channel carries 100R of panel
    # protection inside its own loop (finding F2), which would confound the comparison.
    iso = next(b for b in _led_branches(nodes, values, _two_terminal_passive_refs(nodes))
               if b["rail"] == "ISO_5V" and not b["cathode_ohms"])
    _, i_max_iso = _led_current_bounds_ma({**iso, "ohms": 249.0, "total_ohms": 249.0}, params,
                                          _rail_series_drop_v(params, nodes, values))
    assert i_max_iso > params["acsl_6xx0"]["i_f_abs_max_ma"], (
        f"a 249R resistor on ISO_5V gives {i_max_iso:.1f}mA best case, which must exceed "
        f"the part's absolute maximum for the two-value split to be load-bearing"
    )


# --- 16: LED current stays under the part's ABSOLUTE MAXIMUM I_F. ----------------------


def _check_led_current_under_absolute_maximum(nodes, values, params) -> None:
    two_pin = _two_terminal_passive_refs(nodes)
    drops = _rail_series_drop_v(params, nodes, values)
    ceiling = params["acsl_6xx0"]["i_f_abs_max_ma"]
    branches = _led_branches(nodes, values, two_pin)
    assert branches, "no optocoupler LED branches found at all -- this check would pass vacuously"
    overdriven = []
    for b in branches:
        _, i_max = _led_current_bounds_ma(b, params, drops)
        if i_max > ceiling + 1e-9:
            overdriven.append((b, round(i_max, 2)))
    assert not overdriven, (
        f"{len(overdriven)} optocoupler LED branch(es) can exceed the ACSL-6xx0's "
        f"ABSOLUTE MAXIMUM forward current of {ceiling}mA (Broadcom AV02-0235EN Absolute "
        f"Maximum Ratings, 'Average Forward Input Current (per channel) I_F'):\n  "
        + "\n  ".join(
            f"{b['cathode_net']}: LED {b['opto']}.{b['pin']} via {b['r_ref']}={b['ohms']:.0f}R "
            f"from {b['rail']}: {ma}mA best case"
            for b, ma in overdriven
        )
        + "\n15mA is an absolute maximum, not a recommendation, so BOTH ends of the "
        "7-15mA window are hard. This check exists so that shrinking the resistor to "
        "clear the switching floor (check 15) cannot overshoot the other way -- 240R was "
        "rejected during the audit for landing at 99% of this limit."
    )


def test_led_current_under_absolute_maximum(nodes, values, params):
    _check_led_current_under_absolute_maximum(nodes, values, params)


def test_led_current_under_absolute_maximum_fires_on_undersized_resistor(nodes, values, params):
    """Overshooting the other way: 150R, comfortably clear of the switching floor and
    straight past the absolute maximum."""
    b = next(b for b in _led_branches(nodes, values, _two_terminal_passive_refs(nodes))
             if b["cathode_net"] == "EVT_D0_BUF")
    corrupted = dict(values)
    corrupted[b["r_ref"]] = "150"
    with pytest.raises(AssertionError, match=r"EVT_D0_BUF.*150R"):
        _check_led_current_under_absolute_maximum(nodes, corrupted, params)


# --- 17/18: paralleled outputs -- the second half of F1. -------------------------------

_BUFFER_OUT_RE = re.compile(r"^Y(\d+)_")
_BUFFER_IN_RE = re.compile(r"^A(\d+)_")

# Parts whose outputs this board is allowed to wire in parallel, and their per-package
# ground-pin absolute maximum in mA. Restricted to the octal buffers on purpose: an
# open-collector optocoupler output and a push-pull gate output have completely different
# paralleling rules, and neither is paralleled anywhere on this board.
PARALLELABLE_PARTS = {"SN74AHCT541PW", "SN74AHCT540PW", "SN74LVC541APW"}
# SN74AHCT540PW (rev B Task 4, U75): the '541's inverting twin -- same pinout, same output
# ratings (TI SCLS268N p.4-5) -- so it parallels and is budgeted exactly like one.


def _buffer_channels(nodes, values) -> dict[str, dict[int, dict[str, str]]]:
    """{package ref: {channel index: {"in": net, "out": net}}} for every octal buffer,
    read from the symbols' own A{n}_/Y{n}_ pinfunctions rather than from pin arithmetic --
    so this does not silently rot if a future package has a different pinout."""
    out: dict[str, dict[int, dict[str, str]]] = {}
    for name, nl in nodes.items():
        for ref, _pin, pf, _pt in nl:
            if values.get(ref) not in PARALLELABLE_PARTS:
                continue
            m_out, m_in = _BUFFER_OUT_RE.match(pf or ""), _BUFFER_IN_RE.match(pf or "")
            if m_out:
                out.setdefault(ref, {}).setdefault(int(m_out.group(1)), {})["out"] = name
            elif m_in:
                out.setdefault(ref, {}).setdefault(int(m_in.group(1)), {})["in"] = name
    return out


def _parallel_driver_count(nodes, values) -> dict[str, int]:
    """{net: how many buffer outputs drive it}. 1 for an ordinary net; 2 for an LED
    branch after F1. This is what makes check 14 correct rather than merely strict: when
    two outputs are tied together and both pull low, each sinks about half the current,
    and a checker that charges the whole branch to one pin would reject a design that is
    actually inside spec."""
    counts: dict[str, int] = {}
    for ref, chans in _buffer_channels(nodes, values).items():
        for _idx, c in chans.items():
            net = c.get("out")
            if net and not net.startswith("unconnected-"):
                counts[net] = counts.get(net, 0) + 1
    return counts


def _check_led_drivers_are_paralleled(nodes, values, params) -> None:
    """Finding F1(b). Every optocoupler LED driven by an on-board buffer must be driven by
    at least TWO paralleled outputs, and those outputs must take their inputs from ONE
    net.

    The two halves of F1 are not independently shippable and this assertion is why: 430R
    starves the LED below its switching threshold, and 249R on a SINGLE output asks
    ~12.7mA of a pin budgeted at 7.5mA. Only both together land inside every bound.

    The tied-input requirement is not bookkeeping. Two tri-state outputs wired together
    are safe only while they are guaranteed to drive the same direction; if their inputs
    ever differ, one sources and the other sinks and the current is limited by nothing but
    the two output stages, which is a short across the die rather than a marginal load.
    """
    two_pin = _two_terminal_passive_refs(nodes)
    chans = _buffer_channels(nodes, values)
    counts = _parallel_driver_count(nodes, values)
    branches = _led_branches(nodes, values, two_pin)
    assert branches, "no optocoupler LED branches found at all -- this check would pass vacuously"

    single = []
    for b in branches:
        net = b["drive_net"]
        n = counts.get(net, 0)
        if n == 0:
            continue  # not buffer-driven (a spare position, or an external/opto source)
        if n < 2:
            single.append((net, b))

    assert not single, (
        f"{len(single)} optocoupler LED(s) are driven by a SINGLE buffer output:\n  "
        + "\n  ".join(
            f"{net}: LED {b['opto']}.{b['pin']} via {b['r_ref']}={b['ohms']:.0f}R from {b['rail']}"
            for net, b in single
        )
        + f"\nFinding F1(b): at the resistor value that actually switches the "
        f"optocoupler, one output is asked for more than its budget, and the package's "
        f"{params['sn74ahct541']['i_gnd_abs_max_ma']}mA ground-pin absolute maximum is "
        f"exceeded on the packages driving the event bus, which idles at 0x0000 with "
        f"sixteen LEDs lit CONTINUOUSLY. Parallel two outputs per LED, from tied inputs."
    )


def test_led_drivers_are_paralleled(nodes, values, params):
    _check_led_drivers_are_paralleled(nodes, values, params)


def test_led_drivers_are_paralleled_fires_on_a_dropped_second_leg(nodes, values, params):
    """Half of F1 shipped alone -- the second leg removed from one LED, leaving the
    resistor value that only a paralleled pair can carry."""
    net = "EVT_D0_BUF"
    chans = _buffer_channels(nodes, values)
    victims = [r for r, c in chans.items() if any(v.get("out") == net for v in c.values())]
    corrupted = dict(nodes)
    corrupted[net] = [n for n in nodes[net] if n[0] != victims[-1]]
    with pytest.raises(AssertionError, match=r"EVT_D0_BUF"):
        _check_led_drivers_are_paralleled(corrupted, values, params)


# --- 18b: paralleled outputs must take their inputs from ONE net. ----------------------


def _check_paralleled_outputs_have_tied_inputs(nodes, values) -> None:
    """Two tri-state outputs wired together are safe only while both are guaranteed to
    drive the same direction. If their inputs ever differ, one sources while the other
    sinks and the current is limited by nothing but the two output stages -- a short
    across the die, not a marginal load. Separate from 18a on purpose: 18a asks whether
    the paralleling EXISTS, this asks whether it is WIRED SAFELY, and a checker that
    bundled them would report one when it meant the other."""
    chans = _buffer_channels(nodes, values)
    by_net: dict[str, set[str]] = {}
    for _ref, cs in chans.items():
        for c in cs.values():
            net, src = c.get("out"), c.get("in")
            if net and src and not net.startswith("unconnected-"):
                by_net.setdefault(net, set()).add(src)
    mismatched = {net: sorted(ins) for net, ins in by_net.items() if len(ins) > 1}
    assert not mismatched, (
        f"{len(mismatched)} net(s) have paralleled buffer outputs whose INPUTS are not "
        f"tied together: "
        + "; ".join(f"{net} <- inputs {ins}" for net, ins in sorted(mismatched.items()))
        + "\nTwo tri-state outputs on one net are safe only while both are guaranteed to "
        "drive the same direction. Different inputs means one sources while the other "
        "sinks, limited by nothing but the two output stages."
    )


def test_paralleled_outputs_have_tied_inputs(nodes, values):
    _check_paralleled_outputs_have_tied_inputs(nodes, values)


def test_paralleled_outputs_have_tied_inputs_fires_on_untied_input(nodes, values):
    """The hazard paralleling introduces, asserted rather than assumed: a second output
    on the same net taking its input from somewhere else.

    Fabricated as a WHOLLY SYNTHETIC package rather than on a spare channel of a real
    one -- found necessary the hard way: borrowing a real package's channel index
    silently overwrites that channel's genuine output in `_buffer_channels`, so the
    control passed or failed depending on dict ordering rather than on the property under
    test, and would have rotted the moment F1 filled the spare channels it borrowed."""
    corrupted_values = dict(values) | {"UDBG97": "SN74AHCT541PW"}
    corrupted = dict(nodes)
    corrupted["EVT_D0_BUF"] = list(nodes["EVT_D0_BUF"]) + [("UDBG97", "18", "Y0_18", "tri_state")]
    corrupted["RWD_DLVR"] = list(nodes["RWD_DLVR"]) + [("UDBG97", "2", "A0_2", "input")]
    with pytest.raises(AssertionError, match=r"EVT_D0_BUF <- inputs"):
        _check_paralleled_outputs_have_tied_inputs(corrupted, corrupted_values)


# --- 17: per-PACKAGE ground-pin current, which no per-PIN check can see. ---------------


def _check_package_ground_current(nodes, values, params) -> None:
    """The AHCT541's absolute maximum through its GND pin is 75mA (SCLS269Q Sec.4.1), and
    U8/U9 each drive EIGHT LEDs. Because the drive is active-low and the event bus idles
    at 0x0000, sixteen LEDs are lit continuously -- a steady state, not a transient.

    This is a per-PACKAGE limit, so check 14 (per-PIN) cannot see it: eight pins each
    comfortably inside their own budget still add up to a package that is not.
    """
    two_pin = _two_terminal_passive_refs(nodes)
    drops = _rail_series_drop_v(params, nodes, values)
    counts = _parallel_driver_count(nodes, values)
    limit = params["sn74ahct541"]["i_gnd_abs_max_ma"]

    per_pkg: dict[str, list[tuple[str, float]]] = {}
    for b in _led_branches(nodes, values, two_pin):
        net = b["drive_net"]
        n = counts.get(net, 0)
        if not n:
            continue
        _, i_max = _led_current_bounds_ma(b, params, drops)
        share = i_max / n
        for ref, chans in _buffer_channels(nodes, values).items():
            for c in chans.values():
                if c.get("out") == net:
                    per_pkg.setdefault(ref, []).append((net, share))

    over = [
        (ref, round(sum(ma for _n, ma in legs), 2), len(legs))
        for ref, legs in per_pkg.items()
        if sum(ma for _n, ma in legs) > limit + 1e-9
    ]
    assert not over, (
        f"{len(over)} buffer package(s) exceed the {limit}mA ground-pin absolute maximum "
        f"with every LED they drive lit simultaneously:\n  "
        + "\n  ".join(f"{ref}: {ma}mA across {n} LED-driving channel(s)" for ref, ma, n in over)
        + "\nThe event bus idles at 0x0000 and the drive is active-low, so this is a "
        "STEADY STATE, not a transient. A per-pin check cannot see it: eight pins each "
        "inside their own budget still add up to a package that is not."
    )


def test_package_ground_current(nodes, values, params):
    _check_package_ground_current(nodes, values, params)


def test_package_ground_current_fires_when_paralleling_is_removed(nodes, values, params):
    """F1's two halves are not independently shippable, asserted rather than asserted-in-
    prose: keep the resistor value and drop the paralleling, and the packages driving the
    event bus go over their ground-pin absolute maximum. This is the failure that made an
    earlier resistor-only attempt get reverted."""
    chans = _buffer_channels(nodes, values)
    evt_nets = {f"EVT_D{i}_BUF" for i in range(8)}
    # Strip every second driver from the D0-D7 LED nets, leaving one output per LED.
    seen, corrupted = set(), dict(nodes)
    for ref, cs in chans.items():
        for c in cs.values():
            net = c.get("out")
            if net in evt_nets:
                if net in seen:
                    corrupted[net] = [n for n in corrupted[net] if n[0] != ref]
                seen.add(net)
    with pytest.raises(AssertionError, match=r"ground-pin absolute maximum"):
        _check_package_ground_current(corrupted, values, params)


# ===========================================================================
# 19-20: FUSES (findings F7 and M7, hardware/breakout/parametric-audit.md).
#
# Two questions no structural checker asks, and they fail in opposite directions:
#
#   19. SELECTIVITY. Two protective devices in series only "coordinate" if the upstream
#       one holds more current than the downstream one trips at. Two IDENTICAL parts in
#       series have NO selectivity, and the board shipped exactly that: `F1` (the fan
#       feed) sat downstream of `F2` (main +12 V) at the same 0.5 A hold / 1.0 A trip, so
#       a fan fault at 0.9 A is below `F1`'s trip and well over `F2`'s hold -- `F2` can
#       trip first and kill the analog rails to protect the fans, inverting the entire
#       purpose of giving the fans their own fuse.
#
#   20. CAPACITY. A fuse must hold the rail's real maximum load at the real ambient, not
#       at the datasheet's 20-23 C. `F4` protects +5 V, which carries 495 mA maximum after
#       finding F1 raised the optocoupler drive; a 1206L050 holds ~0.44 A derated. It
#       trips in normal operation.
#
# Both read a VALUE and compare it against a DATASHEET LIMIT, like checks 15-18 above.
# ===========================================================================

# Which datasheet-params.toml section describes each polyfuse part number actually placed.
# Keyed by the Value string so the netlist itself selects the limits -- a fuse whose value
# is edited without a matching entry here fails loudly rather than being scored against
# whatever part the previous value happened to be.
POLYFUSE_PARAMS = {
    "1206L050/15YR": "polyfuse_1206l050",
    # F4's schematic Value; the BOMs order 1206L110THYR, the same device's current number,
    # so it is priced by that part's own (2022) sheet (task 13). [polyfuse_1206l110] stays
    # as rev A's record.
    "1206L110-C": "polyfuse_1206l110thyr",
}

# Ambient inside the sealed 2U chassis, in C. Spec §9.4 budgets 10-15 W of thermal load
# and the audit's own thermal check measures under 3 C rise at 12 CFM, so 35 C is a
# deliberately pessimistic operating ambient for a room-temperature rig room -- and PPTC
# hold current derates steeply, so this is the number the capacity check turns on.
FUSE_AMBIENT_C = 35.0

# Per-rail load, mA (typical, maximum). NOT derivable from a netlist -- it is the sum of
# every consumer's operating current, which no connectivity export carries -- so it is
# declared here, in one reviewable place, rather than left scattered through prose.
# Figures are finding M7's, recomputed there with every audit fix applied.
# `_check_fuse_capacity` guards that every fused rail has an entry, and separately
# cross-checks the +5 V figure against the LED current DERIVED from the netlist, so the
# half of it that moves when someone edits a resistor cannot silently go stale.
_PLUS5V = tomllib.loads(PARAMS.read_text())["plus5v_budget"]
_PM12V = tomllib.loads(PARAMS.read_text())["pm12v_budget"]
RAIL_LOAD_MA = {
    # +5V: rev A's was 392/495 mA of on-board load (M7), PLUS the input current of finding
    # F5's TMR 1-0511, which moved the ISO_5V branch onto this rail from ISO_P12 (at 76%
    # efficiency its 63/91 mA output costs 83/120 mA in): 475/615 mA. Rev B's (task 13,
    # ruling R1) is the same sum at 26 lit LEDs, each at its best-case maximum, written out
    # in datasheet-params.toml [plus5v_budget]: 431/642 mA. F4's 1206L110THYR holds ~965 mA
    # derated (its 2022 sheet, 20 and 40 C columns), so 642 mA clears by 1.50x.
    "+5V": (_PLUS5V["rail_typ_ma"], _PLUS5V["rail_max_ma"]),
    # Rev B three-sided, Task 2: derived, not declared. M7's hand-declared 97/121 and 54/66 mA
    # are replaced by [pm12v_budget], which test_pm12v_budget_within_fuses re-derives from the
    # netlist's part counts.
    "+12V": (_PM12V["p12_typ_ma"], _PM12V["p12_max_ma"]),
    "-12V": (_PM12V["n12_typ_ma"], _PM12V["n12_max_ma"]),
    "FAN_12V": (240.0, 240.0),
    # Rev B three-sided, Task 6 (ruling 161): the fused fiber branch, F6 then Q9 from P5_RAW.
    # Derived, not declared: [plus5v_fib_budget], which test_fib_fuse_margin re-derives part by
    # part from the netlist.
    "+5V_FIB": (tomllib.loads(PARAMS.read_text())["plus5v_fib_budget"]["p5v_fib_typ_ma"],
                tomllib.loads(PARAMS.read_text())["plus5v_fib_budget"]["p5v_fib_max_ma"]),
}


def _fuse_hold_at(params: dict, section: str, ambient_c: float) -> float:
    """Hold current at `ambient_c`, linearly interpolated between the two bracketing
    columns of the part's own Temperature Rerating table. Interpolated rather than
    rounded to the nearest column because the derating is steep: 1206L050/15 falls from
    0.50 A at 23 C to 0.42 A at 40 C, so picking the wrong column moves the answer by
    nearly 20%."""
    table = sorted((float(k), v) for k, v in params[section]["i_hold_vs_ambient_a"].items())
    assert table, f"{section}: no i_hold_vs_ambient_a table"
    if ambient_c <= table[0][0]:
        return table[0][1]
    for (t0, a0), (t1, a1) in zip(table, table[1:]):
        if t0 <= ambient_c <= t1:
            return a0 + (a1 - a0) * (ambient_c - t0) / (t1 - t0)
    return table[-1][1]


def _fuses(nodes, values) -> dict[str, dict]:
    """{fuse ref: {"value", "section", "nets"}} for every polyfuse on the board."""
    out = {}
    for name, nl in nodes.items():
        for ref, _pin, _pf, _pt in nl:
            v = values.get(ref, "")
            if not ref.startswith("F") or ref.startswith("FB") or v not in POLYFUSE_PARAMS:
                continue
            out.setdefault(ref, {"value": v, "section": POLYFUSE_PARAMS[v], "nets": set()})
            out[ref]["nets"].add(name)
    return out


def _check_every_polyfuse_is_priced(nodes, values) -> None:
    """A fuse whose Value has no entry in POLYFUSE_PARAMS would be silently skipped by
    both checks below -- the vacuous-pass failure mode this project has hit three times."""
    placed = {
        ref: values.get(ref, "")
        for nl in nodes.values() for ref, _p, _pf, _t in nl
        if ref.startswith("F") and not ref.startswith("FB")
    }
    unpriced = {r: v for r, v in placed.items() if v not in POLYFUSE_PARAMS}
    assert not unpriced, (
        f"polyfuse(s) {unpriced} have no POLYFUSE_PARAMS entry -- add one pointing at "
        f"their datasheet-params.toml section. Without it both fuse checks below skip "
        f"them entirely and pass vacuously."
    )


def test_every_polyfuse_is_priced(nodes, values):
    _check_every_polyfuse_is_priced(nodes, values)


def test_every_polyfuse_is_priced_fires_on_unknown_part(nodes, values):
    corrupted = dict(values) | {"F4": "SOME-OTHER-PPTC"}
    with pytest.raises(AssertionError, match=r"F4"):
        _check_every_polyfuse_is_priced(nodes, corrupted)


# --- 19: series fuse coordination. -----------------------------------------------------


def _check_series_fuse_coordination(nodes, values, params) -> None:
    """Finding F7. For any two fuses in series, the UPSTREAM one's hold current must
    exceed the DOWNSTREAM one's TRIP current -- otherwise a downstream fault can open the
    upstream device first, and the fuse that was supposed to isolate one branch takes out
    everything the upstream device protects.

    "In series" is derived structurally, by a CUT TEST rather than by reachability: fuse A
    is upstream of fuse B when removing A disconnects B from the supply inlet. That is the
    exact meaning of "all of B's current flows through A", and it gets the DIRECTION right
    for free -- removing the fan fuse does not disconnect the main rail, so the pair is
    reported once, the right way round.

    Direction matters more than it sounds. Plain reachability calls every fuse upstream of
    every other, because the graph is undirected and each rail reaches every other rail
    through the ground net via any two decoupling capacitors. Two guards handle that: only
    SERIES elements are edges (a two-terminal part with BOTH pins on non-ground nets -- a
    decoupling cap has one pin on ground and is a shunt, not a series element), and the cut
    test supplies the direction the graph itself does not carry.

    This is also where finding F7's own published fix went wrong. It names `P12_FUSED` as
    "upstream of `F2`", but `P12_FUSED` is `F2`'s OUTPUT -- so tapping the fan there would
    leave fan current still flowing through `F2` while removing the fan branch's
    reverse-polarity protection. Reasoning from net NAMES rather than from topology is
    exactly the error this check exists to make impossible.
    """
    fuses = _fuses(nodes, values)
    assert fuses, "no polyfuses found at all -- this check would pass vacuously"
    series, source_nets = _series_graph(nodes, values)
    assert source_nets, (
        "could not identify the supply inlet's own rails (a connector feeding two or more "
        "fuse input nets) -- this check would pass vacuously"
    )

    bad = []
    for a_ref, a in fuses.items():
        without_a = _reachable_from_source(series, source_nets, without=a_ref)
        for b_ref, b in fuses.items():
            if b_ref == a_ref:
                continue
            # All of B's current flows through A iff removing A strands B entirely.
            if b["nets"] & without_a:
                continue
            a_p, b_p = params[a["section"]], params[b["section"]]
            if a_p["i_hold_a"] <= b_p["i_trip_a"]:
                bad.append((a_ref, a["value"], a_p["i_hold_a"], b_ref, b["value"], b_p["i_trip_a"]))
    bad = sorted(set(bad))
    assert not bad, (
        f"{len(bad)} fuse pair(s) in series have no selectivity -- the upstream device's "
        f"hold current does not exceed the downstream device's trip current:\n  "
        + "\n  ".join(
            f"{au} ({av}, hold {ah} A) upstream of {bu} ({bv}, trip {bt} A)"
            for au, av, ah, bu, bv, bt in bad
        )
        + "\nFinding F7: a fault below the DOWNSTREAM device's trip point but above the "
        "UPSTREAM device's hold point opens the upstream one first, so the fuse that "
        "exists to isolate one branch instead takes out everything upstream protects. On "
        "this board that meant a fan fault killing the analog rails."
    )


def test_series_fuse_coordination(nodes, values, params):
    _check_series_fuse_coordination(nodes, values, params)


def test_series_fuse_coordination_fires_on_identical_parts_in_series(nodes, values, params):
    """The defect verbatim: put the fan feed back downstream of the main +12 V fuse, two
    identical 0.5 A/1.0 A parts in series. Fabricated by moving F1's input from its own
    branch onto the main rail's output net."""
    f1_in = next(n for n in nodes["P12_RAW"] if n[0] == "F1") if any(
        n[0] == "F1" for n in nodes.get("P12_RAW", [])
    ) else None
    corrupted = dict(nodes)
    if f1_in:  # post-fix board: move F1 back downstream of F2
        corrupted["P12_RAW"] = [n for n in nodes["P12_RAW"] if n[0] != "F1"]
        corrupted["+12V"] = list(nodes["+12V"]) + [f1_in]
    with pytest.raises(AssertionError, match=r"no selectivity"):
        _check_series_fuse_coordination(corrupted, values, params)


# --- 20: fuse capacity against the real rail load at the real ambient. -----------------


def _check_fuse_capacity(nodes, values, params) -> None:
    """Finding M7. Each fuse's hold current, DERATED to the operating ambient, must cover
    the maximum load of the rail it protects.

    PPTC hold current is characterised at 20-23 C and falls steeply -- a 1206L050 holds
    0.50 A at 23 C and 0.42 A at 40 C -- so checking against the headline number is
    checking against a condition the board never operates in.
    """
    fuses = _fuses(nodes, values)
    assert fuses, "no polyfuses found at all -- this check would pass vacuously"

    # Which rail each fuse protects: the one of its two nets that a declared load names,
    # directly or through the reverse-polarity diode that follows it -- or (Task 6, ruling 161)
    # through a reverse-polarity MOSFET's drain and source, F6's Q9: a three-pin part, so the
    # two-pin map alone left F6 unpriced.
    two_pin = dict(_two_terminal_passive_refs(nodes))
    two_pin |= _series_fet_channels(nodes)
    undersized, unpriced = [], []
    for ref, f in fuses.items():
        rails = set()
        for net in f["nets"]:
            if net in RAIL_LOAD_MA:
                rails.add(net)
            for other, othernets in two_pin.items():
                if other != ref and net in othernets:
                    rails |= {n for n in othernets if n in RAIL_LOAD_MA}
        if not rails:
            unpriced.append((ref, sorted(f["nets"])))
            continue
        hold_ma = _fuse_hold_at(params, f["section"], FUSE_AMBIENT_C) * 1000
        for rail in sorted(rails):
            _typ, mx = RAIL_LOAD_MA[rail]
            if hold_ma < mx:
                undersized.append((ref, f["value"], rail, round(hold_ma, 1), mx))

    assert not unpriced, (
        f"fuse(s) {unpriced} protect no rail named in RAIL_LOAD_MA -- add the rail and its "
        f"load, or this fuse's sizing is never checked at all."
    )
    assert not undersized, (
        f"{len(undersized)} fuse(s) cannot hold their rail's maximum load at "
        f"{FUSE_AMBIENT_C} C:\n  "
        + "\n  ".join(
            f"{ref} ({val}) on {rail}: holds {hold} mA derated, rail draws up to {mx} mA"
            for ref, val, rail, hold, mx in undersized
        )
        + "\nFinding M7. PPTC hold current is characterised at room temperature (20 C "
        "still air on F4's 2022 1206L sheet; 23 C on the older sheets) and derates steeply, "
        "so a fuse chosen against the headline number is chosen against a condition the "
        "board never operates in."
    )


def test_fuse_capacity(nodes, values, params):
    _check_fuse_capacity(nodes, values, params)


def test_plus5v_budget_f4_hold_matches_the_derating_table(nodes, values, params):
    """[plus5v_budget]'s written F4 hold and margin re-derive: the hold is this file's own
    interpolation of F4's derating table at FUSE_AMBIENT_C, and the margin is that hold over
    the rail's maximum. Written after the hold was first taken from the wrong sheet's 23 C
    column (task 13)."""
    budget = params["plus5v_budget"]
    section = POLYFUSE_PARAMS[values["F4"]]
    hold_a = _fuse_hold_at(params, section, FUSE_AMBIENT_C)
    assert budget["f4_hold_35c_a"] == pytest.approx(hold_a, abs=5e-4), (section, hold_a)
    assert budget["f4_margin"] == pytest.approx(hold_a / (budget["rail_max_ma"] / 1000), abs=5e-3)


def test_fuse_capacity_fires_on_undersized_fuse(nodes, values, params):
    """The defect verbatim: F4 back at 1206L050, whose ~0.44 A derated hold does not cover
    the +5 V rail's 495 mA maximum."""
    corrupted = dict(values) | {"F4": "1206L050/15YR"}
    with pytest.raises(AssertionError, match=r"F4.*\+5V"):
        _check_fuse_capacity(nodes, corrupted, params)


def test_fuse_capacity_derates_rather_than_using_the_headline_rating(params):
    """The derating is the whole point, asserted rather than assumed.

    Stated as a property of the PART, not against `RAIL_LOAD_MA["+5V"]`. It was written
    the other way first -- "the headline accepts the rail's 495 mA and the derated figure
    rejects it" -- which was true and stopped being true the moment finding F5 moved the
    ISO_5V branch onto this rail and took it to 615 mA. A demonstration pinned to a number
    that legitimately moves is a demonstration that breaks for the wrong reason.

    The historical fact it was capturing is worth keeping in prose: when M7 was
    implemented the +5 V rail was 495 mA, which sat between the 1206L050's 500 mA headline
    and its ~443 mA figure at 35 C -- accepted by the first, rejected by the second. That
    gap is exactly why F4 had to change part, and the assertions below hold it open.
    """
    at_23 = _fuse_hold_at(params, "polyfuse_1206l050", 23.0) * 1000
    at_amb = _fuse_hold_at(params, "polyfuse_1206l050", FUSE_AMBIENT_C) * 1000
    assert at_amb < at_23 * 0.95, (
        f"derating at {FUSE_AMBIENT_C} C ({at_amb:.0f} mA) is within 5% of the 23 C "
        f"headline ({at_23:.0f} mA) -- if that ever became true, checking against the "
        f"headline would be harmless and this whole check would be pointless"
    )
    midpoint = (at_23 + at_amb) / 2
    assert at_amb < midpoint < at_23, (
        "there must exist a load the headline rating accepts and the derated rating "
        "rejects -- that band is the entire failure mode finding M7 caught"
    )


def test_rail_load_table_matches_the_led_current_derived_from_the_netlist(nodes, values, params):
    """Keeps the declared +5 V figure honest. The LED share of that rail IS derivable, so
    it is derived here and compared against the declaration -- if someone edits a resistor
    or adds a channel, the hand-written rail total is caught drifting instead of quietly
    under-reporting what the fuse has to hold."""
    two_pin = _two_terminal_passive_refs(nodes)
    drops = _rail_series_drop_v(params, nodes, values)
    led_max = sum(
        _led_current_bounds_ma(b, params, drops)[1]
        for b in _led_branches(nodes, values, two_pin)
        if b["rail"] == "+5V"
    )
    declared_max = RAIL_LOAD_MA["+5V"][1]
    assert led_max <= declared_max, (
        f"+5 V LEDs alone draw up to {led_max:.0f} mA, but RAIL_LOAD_MA declares the whole "
        f"rail at {declared_max} mA -- the declared total no longer covers its own LED "
        f"share, so every fuse decision resting on it is stale."
    )
    assert led_max > 0.5 * declared_max, (
        f"+5 V LEDs draw {led_max:.0f} mA of a declared {declared_max} mA. If the LED "
        f"share has fallen below half the rail, RAIL_LOAD_MA was probably not updated "
        f"alongside whatever change caused that -- re-derive it rather than loosening "
        f"this bound."
    )


# ===========================================================================
# 21: ISOLATED SUPPLY LOADING AND BALANCE (finding F5).
#
# The isolated +/-12 V module is an IH1215D: 66 mA per rail, UNREGULATED. Two things
# about it are checkable and neither was:
#
#   - Its per-rail load against that 66 mA. `ISO_P12` carried 114-162% of it, because the
#     linear regulator making `ISO_5V` drew that whole digital branch THROUGH the isolated
#     module. A linear regulator passes its output current straight to its input, so the
#     load simply appears one rail upstream -- which is exactly the kind of hop a
#     per-sheet, per-net checker cannot see.
#
#   - The BALANCE between the two rails. Cross-regulation on an unregulated dual module is
#     only characterised when the lighter rail carries 25-100% of rating
#     (`ih_series.cross_regulation_valid_range_pct`); at 162% on one rail and 24% on the
#     other, the datasheet's +/-5% cross-regulation figure does not describe this board at
#     all. Every rail can be individually "within rating" and the pair still be outside
#     the conditions its specs were measured under.
#
# WHERE ISO_5V'S LOAD LANDS IS DERIVED, NOT DECLARED. The check finds what feeds `ISO_5V`
# and asks which side of the barrier it draws from: a linear regulator bridging
# `ISO_P12 -> ISO_5V` puts the load on the isolated module, an isolated converter with its
# primary on `+5V` does not. That single structural question is the whole of finding F5,
# so the check turns on it rather than on a hand-maintained number.
# ===========================================================================

ISO_SUPPLY_RATED_MA = 66.0  # IH1215D per rail -- cross-checked against params below.


def _iso_5v_load_ma(nodes, values, params) -> tuple[float, float]:
    """(typical, maximum) mA drawn from ISO_5V, derived from the netlist.

    Three consumers, each counted structurally: the optocoupler detector stages whose VDD
    sits on ISO_5V (I_DDL, the LED-on case, which is the worst one), the pull-ups bridging
    ISO_5V to a channel's output net, and any LED anode fed from ISO_5V.
    """
    acsl = params["acsl_6xx0"]
    two_pin = _two_terminal_passive_refs(nodes)
    iso_refs = {r for r, _p, _pf, _t in nodes.get("ISO_5V", [])}

    # Detector channels on ISO_5V: a VO pin whose own package has VDD on ISO_5V. Counted
    # per CHANNEL, not per package -- the ACSL-6420 straddles the barrier by design, with
    # only two of its four channels' detectors on this rail.
    # `VO\d+_` -- a NUMBERED channel output, not a bare "VO". Found the hard way: the
    # LD1117S50 regulator's own output pin is `VO_2`, so a plain startswith("VO") counted
    # the supply itself as a seventh detector channel drawing 10.5 mA from the rail it
    # produces.
    vo_re = re.compile(r"^VO\d+_")
    chans = 0
    for _name, nl in nodes.items():
        for ref, _pin, pf, _pt in nl:
            if not vo_re.match(pf or "") or ref not in iso_refs:
                continue
            # This VO belongs to ISO_5V's side only if its own pull-up returns to ISO_5V.
            # That is what separates the ACSL-6420's two ISO_5V-side channels from its two
            # +5V-side ones -- the package straddles the barrier by design.
            pu = {r for r, _p, _pf2, _t2 in nl} & set(two_pin)
            if any("ISO_5V" in two_pin[r] for r in pu):
                chans += 1

    pullup_ma = sum(
        (RAIL_VOLTS["ISO_5V"] - DRIVER_VOL_V) / ohms * 1000
        for r in iso_refs & set(two_pin)
        if (ohms := _parse_ohms(values.get(r, ""))) and ohms > 1000
    )
    drops = _rail_series_drop_v(params, nodes, values)
    led_ma = sum(
        _led_current_bounds_ma(b, params, drops)[1]
        for b in _led_branches(nodes, values, two_pin) if b["rail"] == "ISO_5V"
    )
    return (chans * acsl["i_ddl_typ_ma"] + pullup_ma + led_ma,
            chans * acsl["i_ddl_max_ma"] + pullup_ma + led_ma)


def _iso_5v_drawn_from(nodes, values) -> str | None:
    """Which rail ISO_5V's supply draws its input current from.

    A LINEAR regulator passes output current to its input, so its input rail carries the
    ISO_5V load. An ISOLATED converter's primary is a different net on the other side of
    the barrier, and the isolated module never sees that current. Distinguished by whether
    the part feeding ISO_5V also has a pin on an isolated 12 V rail.
    """
    # The SUPPLY is the part with a power_out pin on ISO_5V -- not merely any part
    # connected to it. Found the hard way: both ACSL optocouplers have pins on ISO_5V AND
    # on +5V (they straddle the barrier by design), so "first U-ref touching a candidate
    # rail" returned +5V from an optocoupler and silently declared the load already moved.
    sources = [
        r for r, _p, _pf, pt in nodes.get("ISO_5V", [])
        if r.startswith("U") and "power_out" in pt
    ]
    if len(sources) != 1:
        return None
    nets_of = set(_part_nets(nodes).get(sources[0], set()))
    # One hop further through a SERIES element on the supply's own pins. Needed since
    # layout task L1 (2026-11-20): the converter's +Vin now reaches +5V through the input
    # filter's inductor, so its own nets no longer include a candidate rail directly, and
    # without this hop the function returned None and the check below stopped on its own
    # "would pass vacuously" guard. A series element is a two-terminal part with neither
    # pin on a ground -- the same definition `_series_graph()` uses -- so a decoupling
    # capacitor cannot carry this walk onto a rail the supply does not draw from.
    for ref, two in _two_terminal_passive_refs(nodes).items():
        if len(two) == 2 and not (two & GROUND_NETS) and (two & nets_of):
            nets_of |= two
    for candidate in ("ISO_P12", "ISO_N12", "+5V", "+12V"):
        if candidate in nets_of:
            return candidate
    return None


def _check_isolated_supply_loading(nodes, values, params) -> None:
    ih = params["ih_series"]
    assert ih["i_out_per_rail_ma"] == ISO_SUPPLY_RATED_MA, (
        f"IH1215D per-rail rating moved to {ih['i_out_per_rail_ma']} mA in "
        f"datasheet-params.toml but this check still uses {ISO_SUPPLY_RATED_MA}"
    )
    ina = params["ina105"]
    n_ina = len({
        r for r, _p, _pf, _t in nodes.get("ISO_P12", [])
        if values.get(r, "").startswith("INA105")
    })
    assert n_ina, "no INA105 found on ISO_P12 -- this check would pass vacuously"

    iso5v_typ, iso5v_max = _iso_5v_load_ma(nodes, values, params)
    source = _iso_5v_drawn_from(nodes, values)
    assert source, "could not determine what supplies ISO_5V -- this check would pass vacuously"
    passes_through = source in ("ISO_P12", "ISO_N12")

    p12 = (n_ina * ina["i_q_typ_ma"] + (iso5v_typ if passes_through else 0.0),
           n_ina * ina["i_q_max_ma"] + (iso5v_max if passes_through else 0.0))
    n12 = (n_ina * ina["i_q_typ_ma"], n_ina * ina["i_q_max_ma"])

    over = [
        (rail, round(mx, 1))
        for rail, (_t, mx) in (("ISO_P12", p12), ("ISO_N12", n12))
        if mx > ISO_SUPPLY_RATED_MA
    ]
    assert not over, (
        f"isolated rail(s) over the IH1215D's {ISO_SUPPLY_RATED_MA} mA per-rail rating: "
        + "; ".join(f"{r} at {ma} mA ({ma / ISO_SUPPLY_RATED_MA:.0%})" for r, ma in over)
        + f"\nISO_5V draws {iso5v_max:.0f} mA max and is supplied from {source!r}"
        + (", a LINEAR regulator -- so that entire digital branch is drawn THROUGH the "
           "isolated module. Finding F5: supply ISO_5V across the barrier from +5V "
           "instead, and the isolated module carries only the INA105 analog load."
           if passes_through else ".")
    )

    # Balance: cross-regulation is only characterised over this range on the LIGHTER rail.
    lo, hi = min(p12[1], n12[1]), max(p12[1], n12[1])
    assert hi <= 2.0 * lo, (
        f"the isolated module's two rails are unbalanced {hi:.0f} mA vs {lo:.0f} mA "
        f"({hi / max(lo, 1e-9):.1f}:1). It is UNREGULATED, and its cross-regulation figure "
        f"({ih['cross_regulation_pct']}%) is characterised only with the lighter rail at "
        f"{ih['cross_regulation_valid_range_pct'][0]}-"
        f"{ih['cross_regulation_valid_range_pct'][1]}% of rating -- so at this imbalance "
        f"the datasheet does not describe this board. This is a PAIRWISE property: both "
        f"rails can be individually within rating and still be outside the conditions "
        f"their specs were measured under."
    )


def test_isolated_supply_loading(nodes, values, params):
    _check_isolated_supply_loading(nodes, values, params)


def test_isolated_supply_loading_fires_when_iso_5v_is_drawn_through_the_module(nodes, values, params):
    """The defect verbatim: ISO_5V supplied by a linear regulator off ISO_P12, so the
    whole digital branch is drawn through the isolated module's positive rail.

    Rev B (2026-12-07): with two INA105s instead of eight, that branch no longer takes
    ISO_P12 over the module's 66 mA rating (about 53 mA), so the rating assertion no longer
    fires. The same defect is caught by the balance assertion instead: ISO_P12 at ~53 mA
    against ISO_N12 at ~4 mA is far outside the range cross-regulation is specified for."""
    ldo = "UDBG96"
    corrupted_values = dict(values) | {ldo: "LD1117S50TR_SOT223"}
    corrupted = dict(nodes)
    # Swap whatever currently sources ISO_5V for a linear regulator fed from ISO_P12.
    # Identified by pintype rather than by refdes so this control keeps testing the
    # property rather than a particular part number.
    corrupted["ISO_5V"] = [
        n for n in nodes["ISO_5V"] if not (n[0].startswith("U") and "power_out" in n[3])
    ] + [(ldo, "2", "VO_2", "power_out")]
    corrupted["ISO_P12"] = list(nodes.get("ISO_P12", [])) + [(ldo, "3", "VI_3", "power_in")]
    with pytest.raises(AssertionError, match=r"unbalanced"):
        _check_isolated_supply_loading(corrupted, corrupted_values, params)


# ===========================================================================
# 22-25: THE ANALOG FRONT END (findings F3, M1, M2, M4).
#
# Four more rows of the audit's own proposed-checker table, and they share a shape with
# F1: each asks whether a VALUE that was chosen once, correctly, against one set of
# assumptions still holds against the real ones.
#
#   22. F3 -- the photodiode transimpedance stage's output at full-scale light, against
#       the system's own +/-5 V convention. A 1 Mohm feedback resistor demanded 11 V out
#       of an amplifier that cannot produce it and a system that could not accept it.
#   23. M1 -- that stage's compensation, against the input capacitance it actually sees.
#       The photodiode is run at ZERO bias, where its capacitance is at maximum and
#       Thorlabs publish nothing; the fitted 3.3 pF was optimal for a number the design
#       never operates at.
#   24. M2 -- where the mux taps the photodiode channels. Tapping behind the anti-alias
#       resistor unbalances the difference amplifier that receives it.
#   25. M4 -- pull-up RC against the timing requirement of the signal it carries. A
#       comparator whose entire purpose is precise stimulus-onset timing had a 2.2 us
#       rise on its output.
# ===========================================================================

# Irradiance at the photodiode from a display flip patch, W/cm^2. NOT a datasheet number
# -- it is this design's own stated operating assumption (parametric-audit.md, F3), and it
# is declared here so the assertion below is honest about what it rests on. A brighter
# panel scales the answer linearly; the 180k value has ~2.5x headroom to the +/-5 V
# convention, which is the real margin against this estimate being wrong.
DISPLAY_IRRADIANCE_W_PER_CM2 = 0.29e-3

# The system-wide analog convention (spec Sec.5): every analog signal on this board is
# carried as +/-5 V, which is what both NI and Intan are configured to accept.
ANALOG_CONVENTION_V = 5.0

# Worst-case total input capacitance at the TIA summing junction, F. Photodiode junction
# capacitance at ZERO bias (unpublished, estimated 130-380 pF -- see fds100's own note)
# plus 3-5 m of coax at ~100 pF/m. The compensation has to be robust across this range
# rather than tuned to a point in it.
TIA_C_IN_WORST_F = 900e-12

# The photodiode channels carry a display flip edge; ~10 kHz is what the timing analysis
# needs from them (parametric-audit.md, M1).
TIA_SIGNAL_BW_HZ = 10e3


def _tia_stages(nodes, values):
    """[(feedback resistor ref, feedback capacitor ref, output net)] for every
    transimpedance stage -- found structurally, as an R and a C sharing BOTH nodes (the
    summing junction and the amplifier output). That parallel RC across an op-amp is what
    a TIA feedback network IS, so this needs no list of which channels are photodiodes."""
    two_pin = _two_terminal_passive_refs(nodes)
    out = []
    for r_ref, r_nets in two_pin.items():
        if not r_ref.startswith("R") or not _parse_ohms(values.get(r_ref, "")):
            continue
        for c_ref, c_nets in two_pin.items():
            if not c_ref.startswith("C") or c_nets != r_nets:
                continue
            # The output side is whichever of the two nets an op-amp output pin sits on.
            for net in sorted(r_nets):
                if any("output" in pt for ref, _p, _pf, pt in nodes[net] if ref.startswith("U")):
                    out.append((r_ref, c_ref, net))
                    break
    return sorted(set(out))


def _parse_farads(value: str) -> float | None:
    v = value.strip().replace("F", "")
    mult = {"p": 1e-12, "n": 1e-9, "u": 1e-6}.get(v[-1:] if v[-1:].isalpha() else "", None)
    if mult is None:
        return None
    try:
        return float(v[:-1]) * mult
    except ValueError:
        return None


# Findings F3 (TIA output swing) and M1 (TIA compensation) had checks here. The photodiode TIAs are
# gone (rev B three-sided, Task 2; AMD2 goal 5): the hub amplifies in the booth and a DAC drives
# A_PD1 and A_PD2. Both checks asserted "a transimpedance stage exists" and so would fail
# vacuously; `test_pd_tia_and_comparators_removed` below asserts the opposite, with a control that
# puts a TIA back (using `_tia_stages`).


# --- 24: the Intan amplifiers must tap a BUFFERED node (M2). --------------------------


def _check_intan_taps_are_buffered(nodes, values) -> None:
    """Finding M2, restated for rev B (2026-12-07). Rev A asked it of every ADG1206 mux
    input; rev B has no muxes, and the INA105s tap their sources directly, so it is asked
    of every INA105's non-inverting input (pin 3) instead. That input must sit on a node
    driven by an amplifier output, never on a passive node behind a series resistor.

    The INA105 receives the source on IN+ with AGND on IN-, so ANY series resistance in
    that leg unbalances its 25k/25k bridge and drops its CMRR by 1/(R_series/50k). Tapping
    BEHIND the photodiodes' 1.6k anti-alias resistor would take it to ~30 dB, and would
    load the 1.6k / 6.8nF filter with 50k (design §4a item 10).
    """
    two_pin = _two_terminal_passive_refs(nodes)
    # The Intan-side INA105s: the ones referenced to the isolated INTAN_GND. The front
    # end's own INA105s receive the panel inputs behind their clamps, by design.
    amps = {r for r, v in values.items() if v.startswith("INA105")
            and any(r == rr for rr, *_ in nodes.get("INTAN_GND", []))}
    assert amps, "no INTAN_GND-referenced INA105 found -- this check would pass vacuously"

    unbuffered = []
    for name, nl in nodes.items():
        here = {ref for ref, p, _pf, _t in nl if ref in amps and p == "3"}
        if not here:
            continue
        driven = any(
            "output" in pt for ref, _p, _pf, pt in nl
            if ref.startswith("U") and ref not in amps
        )
        if driven:
            continue
        series = sorted(
            r for r in {rr for rr, _p, _pf, _t in nl} & set(two_pin)
            if r.startswith("R") and not ({n for n in two_pin[r]} & set(RAIL_VOLTS))
        )
        unbuffered.append((name, sorted(here), series))
    assert not unbuffered, (
        f"{len(unbuffered)} INA105 input net(s) are not driven by an amplifier output:\n  "
        + "\n  ".join(
            f"{net}: INA105 {m} behind series resistor(s) {s or 'none'}"
            for net, m, s in unbuffered
        )
        + "\nFinding M2. Series resistance in the INA105's IN+ leg unbalances its bridge "
        "-- CMRR falls to 1/(R_series/50k). Tap the unity-gain buffer output instead."
    )


def test_intan_taps_are_buffered(nodes, values):
    _check_intan_taps_are_buffered(nodes, values)


def test_intan_taps_are_buffered_fires_on_the_filter_node(nodes, values):
    """Design §4a item 10's rejected option: PD1's INA105 retapped to A_PD1, the node
    between the 1.6k anti-alias resistor and its 6.8nF capacitor."""
    amp = next(r for r, v in sorted(values.items()) if v.startswith("INA105")
               and any(r == rr for rr, *_ in nodes["INTAN_GND"]))
    src = next(n for n, nl in nodes.items() if any(r == amp and p == "3" for r, p, *_ in nl))
    pin = next(tuple(x) for x in nodes[src] if x[0] == amp and x[1] == "3")
    corrupted = dict(nodes)
    corrupted[src] = [x for x in nodes[src] if tuple(x) != pin]
    corrupted["A_PD1"] = list(nodes["A_PD1"]) + [pin]
    with pytest.raises(AssertionError, match=r"A_PD1: INA105"):
        _check_intan_taps_are_buffered(corrupted, values)


# --- 25: pull-up RC against the timing the signal actually needs (M4). -----------------

# Capacitance a comparator output drives: a sync-module GPIO pad, two AHCT541 inputs, the
# 1 Mohm hysteresis leg and trace. ~100 pF (parametric-audit.md, M4) -- an estimate, and
# declared as one.
COMPARATOR_LOAD_PF = 100.0

# DESIGN RULE, not a datasheet limit: a comparator edge used to timestamp stimulus onset
# must rise in under 1 us. These channels exist precisely so NI gets a clean digital edge
# instead of having to scan the analog waveform fast enough to find one (spec Sec.3.1), so
# an edge slower than the analog path's own ~10 kHz (100 us) resolution by less than two
# decades is not buying what it was added to buy.
COMPARATOR_RISE_MAX_US = 1.0


def _check_comparator_pullup_rise_time(nodes, values, params) -> None:
    lm = params["lm339"]
    outputs = [n for n in COMPARATOR_OUTPUTS]
    slow, sinks = [], []
    for out_net in outputs:
        for r_ref in _bridging_resistor_refs(nodes, "+3V3", out_net):
            ohms = _parse_ohms(values.get(r_ref, ""))
            if not ohms:
                continue
            # 10-90% rise through an RC is 2.2*R*C.
            rise_us = 2.2 * ohms * COMPARATOR_LOAD_PF * 1e-12 * 1e6
            if rise_us > COMPARATOR_RISE_MAX_US:
                slow.append((out_net, r_ref, ohms, rise_us))
            sink_ma = RAIL_VOLTS["+3V3"] / ohms * 1000
            if sink_ma > lm["i_o_abs_max_ma"]:
                sinks.append((out_net, r_ref, ohms, sink_ma))
    assert not slow, (
        f"{len(slow)} comparator output(s) rise too slowly for the timing they carry "
        f"(limit {COMPARATOR_RISE_MAX_US} us into an estimated {COMPARATOR_LOAD_PF:.0f} pF):\n  "
        + "\n  ".join(
            f"{net}: {r}={ohms / 1e3:.1f}k gives {us:.2f} us" for net, r, ohms, us in slow
        )
        + "\nFinding M4. These outputs exist to give a clean, precisely-timed digital edge "
        "for stimulus onset; a pull-up chosen for low current instead of for edge rate "
        "gives away the thing they were added for."
    )
    assert not sinks, (
        f"lowering the pull-up must not exceed the LM339's own "
        f"{lm['i_o_abs_max_ma']} mA output absolute maximum: "
        + "; ".join(f"{net}: {r}={ohms:.0f} draws {ma:.1f} mA" for net, r, ohms, ma in sinks)
    )


def test_comparator_pullup_rise_time(nodes, values, params):
    _check_comparator_pullup_rise_time(nodes, values, params)


def test_comparator_pullup_rise_time_fires_on_slow_pullup(nodes, values, params):
    """The defect verbatim: 10k pull-ups, 2.2 us into ~100 pF."""
    corrupted = dict(values)
    for out_net in COMPARATOR_OUTPUTS:
        for r_ref in _bridging_resistor_refs(nodes, "+3V3", out_net):
            corrupted[r_ref] = "10k"
    with pytest.raises(AssertionError, match=r"2\.20 us"):
        _check_comparator_pullup_rise_time(nodes, corrupted, params)


def test_comparator_pullup_rise_time_fires_on_overloading_the_comparator(nodes, values, params):
    """The other bound: a pull-up small enough to be fast and too small for the LM339 to
    sink. Both ends matter -- the same two-sided-constraint lesson as finding F1."""
    corrupted = dict(values)
    for out_net in COMPARATOR_OUTPUTS:
        for r_ref in _bridging_resistor_refs(nodes, "+3V3", out_net):
            corrupted[r_ref] = "100"
    # Matches on "output absolute maximum", the durable part of the complaint -- the
    # numeric limit is read from datasheet-params.toml and moves with a datasheet revision.
    with pytest.raises(AssertionError, match=r"output absolute maximum"):
        _check_comparator_pullup_rise_time(nodes, corrupted, params)


# ===========================================================================
# 26: PANEL OUTPUTS -- fan-out and series termination (findings F4 and M3).
#
# Two properties of the same wire, and the board violated both on the same six pins:
#
#   - HOW MANY panel connectors one logic output drives. `CAM_SYNC_BEH` drove FOUR BNCs
#     from a single SN74AHCT541 output: four parallel coax runs are ~12.5 ohm of
#     transmission line, and the initial edge into that draws roughly 118 mA against the
#     part's 25 mA per-output ABSOLUTE MAXIMUM. Short, but on every edge for the life of
#     the board.
#
#   - WHETHER there is series resistance between the driver and the connector. Without it
#     the cameras see reflections that can double-trigger -- and a double-triggered
#     behaviour camera is corrupted frame timing, not a cosmetic fault. The same omission
#     left `J6` (reward driver out) with a 74HCT32 gate wired straight onto a panel BNC
#     that runs to a solenoid driver, where an inductive kick or a mis-plug feeds directly
#     into the gate.
#
# Every OTHER panel connection on this board already has series resistance -- every input
# has it plus a BAT54S, and every Intan output has it. These six were the exception, which
# is why stating the rule over ALL panel outputs is the point rather than fixing six nets.
# ===========================================================================

# Series resistance expected between a logic driver and a panel BNC, in ohms.
#   Camera triggers: ~47 ohm, to bring source impedance near the 50 ohm coax. This ERRS
#   HIGH on purpose. An AHCT541's own output impedance is ~25-35 ohm, so the textbook
#   series-termination value would be nearer 20 ohm; 47 ohm over-damps, which costs a
#   little edge rate and buys margin against the failure that actually matters here
#   (a reflection re-crossing the camera's input threshold and triggering a second frame).
#   The first step at a high-impedance camera input is ~77% of the swing before settling,
#   still far above any TTL V_IH.
#   Reward out: 100 ohm, this board's own established panel-series value -- that pin's
#   problem is fault protection, not transmission-line matching.
PANEL_SERIES_MIN_OHM = 20.0
PANEL_SERIES_MAX_OHM = 220.0


# A dual BNC body's Value always begins with this marker -- written by
# hardware/gen/bnc_dual.py's own place_port(), which composes both ports' descriptions into
# one body-level value. See _panel_bnc_refs() for why the marker is what these checks key on.
BNC_BODY_VALUE_MARKER = "Dual panel BNC:"

# Centre-conductor pads of the dual BNC. Pads 2 and 4 are the two ports' own shells.
BNC_CENTRE_PADS = ("1", "3")


def _panel_bnc_refs(values) -> set[str]:
    """Every panel BNC BODY on the board.

    Keys on the `Dual panel BNC:` value marker rather than on `"(BNC)" in v`, which is what
    this did before finding F6 and which was wrong in both directions once the connectors
    were repackaged. It matched J28/J30/J32 -- the /1//2 shunt HEADERS, whose descriptions
    quote the BNC they belong to -- and it would have gone on matching a body whose value
    happened to mention a BNC for any other reason. Harmless here only because those headers
    never sit on a driver net.
    """
    return {
        r for r, v in values.items()
        if r.startswith("J") and v.startswith(BNC_BODY_VALUE_MARKER)
    }


def _panel_bnc_ports_on(nl, bncs) -> list[tuple[str, str]]:
    """The panel BNC PORTS present on one net, as (reference, centre pad).

    Ports, not bodies. Finding F6 put two ports in each connector, and every argument these
    checks make is about cable runs: two coax runs leaving one body are still two loads on
    the driver, and the F4 transmission-line arithmetic counts them as two. Counting distinct
    references instead -- which is what this did before F6 -- would let a driver feed both
    ports of one body and report a fan-out of 1.
    """
    return sorted({
        (ref, pin) for ref, pin, _pf, _t in nl
        if ref in bncs and pin in BNC_CENTRE_PADS
    })


def _check_panel_outputs_have_one_driver_and_series_r(nodes, values) -> None:
    two_pin = _two_terminal_passive_refs(nodes)
    bncs = _panel_bnc_refs(values)
    assert bncs, "no panel BNCs found at all -- this check would pass vacuously"

    fanout, unterminated = [], []
    for name, nl in nodes.items():
        bnc_here = _panel_bnc_ports_on(nl, bncs)
        if not bnc_here:
            continue
        drivers = sorted({
            (ref, pin) for ref, pin, _pf, pt in nl
            if values.get(ref) in MAX_SINK_MA
            and any(k in pt for k in ("output", "tri_state", "open_collector"))
            and "no_connect" not in pt
        })
        if not drivers:
            continue  # an input net, or driven from off-board
        # F4: one logic output must not drive several panel connectors.
        if len(bnc_here) > 1:
            fanout.append((name, drivers, bnc_here))
        # M3: a driver and a connector on the SAME net means no series resistance between
        # them. With a series resistor the two sit on different nets by construction.
        unterminated.append((name, drivers, bnc_here))

    assert not fanout, (
        f"{len(fanout)} logic output(s) drive more than one panel connector:\n  "
        + "\n  ".join(
            f"{net}: {[f'{r}.{p}' for r, p in d]} drives {len(b)} BNC ports "
            f"{[f'{r}.{p}' for r, p in b]}"
            for net, d, b in fanout
        )
        + "\nFinding F4. N parallel coax runs are Z0/N of transmission line; four is "
        "~12.5 ohm, and the initial edge into that draws ~118 mA against the AHCT541's "
        "25 mA per-output ABSOLUTE maximum -- on every edge, for the life of the board. "
        "Give each connector its own buffer channel."
    )
    assert not unterminated, (
        f"{len(unterminated)} panel connector(s) sit on the SAME net as their logic "
        f"driver, so there is no series resistance between them:\n  "
        + "\n  ".join(
            f"{net}: {[f'{r}.{p}' for r, p in d]} -> {[f'{r}.{p}' for r, p in b]} directly"
            for net, d, b in unterminated
        )
        + "\nFinding M3. Every other panel connection on this board carries series "
        "resistance -- every input has it plus a BAT54S clamp, every Intan output has it. "
        "Without it a trigger's reflections can double-trigger a camera, and a mis-plug or "
        "an inductive kick on an output feeds straight back into the driving gate."
    )


def test_panel_outputs_have_one_driver_and_series_r(nodes, values):
    _check_panel_outputs_have_one_driver_and_series_r(nodes, values)


def _check_panel_series_resistor_values(nodes, values) -> None:
    """The series resistors that check 26 requires must actually be resistors of a
    sensible value -- a 0 ohm link would satisfy the topology and terminate nothing."""
    two_pin = _two_terminal_passive_refs(nodes)
    bncs = _panel_bnc_refs(values)
    bad = []
    for name, nl in nodes.items():
        bnc_here = {ref for ref, _p, _pf, _t in nl if ref in bncs}
        # A ground net carries the BNC SHELLS, and a resistor from it to a driven net is a
        # pull-down, not a series resistor (rev B Task 4's R263, STIM_TRIG_INTAN to
        # INTAN_GND, is the first such one beside a panel output).
        if not bnc_here or name in GROUND_NETS:
            continue
        for r_ref in {r for r, _p, _pf, _t in nl} & set(two_pin):
            if not r_ref.startswith("R"):
                continue
            other = next((n for n in two_pin[r_ref] if n != name), None)
            if other is None:
                continue
            driven = any(
                values.get(ref) in MAX_SINK_MA
                and any(k in pt for k in ("output", "tri_state", "open_collector"))
                for ref, _p, _pf, pt in nodes[other]
            )
            if not driven:
                continue
            ohms = _parse_ohms(values.get(r_ref, ""))
            if ohms is None or not (PANEL_SERIES_MIN_OHM <= ohms <= PANEL_SERIES_MAX_OHM):
                bad.append((name, r_ref, values.get(r_ref)))
    assert not bad, (
        "panel-output series resistor(s) outside the usable "
        f"{PANEL_SERIES_MIN_OHM:.0f}-{PANEL_SERIES_MAX_OHM:.0f} ohm window: "
        + "; ".join(f"{net}: {r}={v!r}" for net, r, v in bad)
        + "\nToo low terminates nothing (a 0 ohm link satisfies the topology and does no "
        "work); too high droops the edge into the receiver's own input current."
    )


def test_panel_series_resistor_values(nodes, values):
    _check_panel_series_resistor_values(nodes, values)


def test_panel_outputs_fires_on_shared_driver(nodes, values):
    """The F4 defect verbatim: the four behaviour-trigger BNCs put back onto the single
    buffer output that used to drive them all.

    Corrupts the net carrying the DRIVER (`CAM_SYNC_BEH1_BUF`), not the post-resistor net
    the connector now sits on -- a net with no driver on it is skipped by the check, so
    corrupting that one would have proved nothing."""
    corrupted = dict(nodes)
    bncs = _panel_bnc_refs(values)
    # Found through the four CAM_SYNC_BEH* nets rather than by matching "Behavior camera
    # trigger" in a Value. Finding F6 merged the four triggers onto three dual bodies and
    # composed both ports' text into one body-level Value, so the old value-matching version
    # returned 3 references for 4 triggers and this control stopped being able to build its
    # corruption at all. A port is (reference, centre pad); the nets know which is which.
    beh_ports = []
    for i in (1, 2, 3, 4):
        beh_ports += _panel_bnc_ports_on(nodes[f"CAM_SYNC_BEH{i}"], bncs)
    beh_ports = sorted(set(beh_ports))
    assert len(beh_ports) == 4, f"expected 4 behaviour-trigger BNC ports, found {beh_ports}"
    corrupted["CAM_SYNC_BEH1_BUF"] = (
        list(nodes["CAM_SYNC_BEH1_BUF"]) + [(r, p, "", "passive") for r, p in beh_ports]
    )
    with pytest.raises(AssertionError, match=r"more than one panel connector"):
        _check_panel_outputs_have_one_driver_and_series_r(corrupted, values)


def test_panel_outputs_fanout_counts_ports_not_bodies(nodes, values):
    """Both ports of ONE dual body on a single driver is still a fan-out of two.

    New with finding F6, and the reason `_panel_bnc_ports_on()` exists. Two coax runs
    leaving one connector load the driver exactly as two runs leaving two connectors do --
    the F4 transmission-line arithmetic does not care that they share a shell. A version of
    this check that counted references would report a fan-out of 1 here and stay silent.
    """
    corrupted = dict(nodes)
    bncs = _panel_bnc_refs(values)
    body = sorted(bncs)[0]
    corrupted["CAM_SYNC_BEH1_BUF"] = (
        list(nodes["CAM_SYNC_BEH1_BUF"])
        + [(body, pad, "", "passive") for pad in BNC_CENTRE_PADS]
    )
    with pytest.raises(AssertionError, match=r"more than one panel connector"):
        _check_panel_outputs_have_one_driver_and_series_r(corrupted, values)


def test_panel_outputs_fires_on_missing_series_resistance(nodes, values):
    """The M3 half, on its own: ONE connector moved onto its driver's net, so the fan-out
    assertion stays silent and only the missing-series-resistance one can fire."""
    corrupted = dict(nodes)
    # Found through CAM_SYNC_EYE, the net the eye-trigger connector sits on, one 47R from
    # its driver's net CAM_SYNC_EYE_BUF. This used to use RWD_DLVR_BNC, the reward-driver
    # BNC, until rev B three-sided Task 5 moved the reward onto fiber and removed that
    # connector: a control found through a net that no longer exists raises KeyError, the
    # lucky failure mode. The unlucky one is a control that silently stops corrupting
    # anything, which has happened five times on this project.
    bncs = _panel_bnc_refs(values)
    ports = _panel_bnc_ports_on(nodes["CAM_SYNC_EYE"], bncs)
    assert len(ports) == 1, f"expected exactly 1 BNC port on CAM_SYNC_EYE, found {ports}"
    victim_ref, victim_pad = ports[0]
    corrupted["CAM_SYNC_EYE_BUF"] = list(nodes["CAM_SYNC_EYE_BUF"]) + [(victim_ref, victim_pad, "", "passive")]
    with pytest.raises(AssertionError, match=r"no series resistance between them"):
        _check_panel_outputs_have_one_driver_and_series_r(corrupted, values)


# ===========================================================================
# LAYOUT TASK L1 (2026-11-20): three schematic gaps closed before layout.
#
# A blind layout trial found three places where the drawing left layout to guess: an
# isolated converter whose datasheet-required input filter was not drawn, a connector
# shell with no net, and two exposed pads with no net. Each is pinned here against the
# committed snapshot, so it holds in CI, where no KiCad exists and the per-sheet checkers
# under hardware/gen/ never run.
#
# Sources, restated rather than imported from any generator:
#   - U63 filter: Traco "TMR 1(SM) Series -- EMI Consideration", rev. 2021-12-15, p.1,
#     figure "Single output models" and table row "TMR 1-05xx" -- C1 4.7 uF / 50 V across
#     the input on the source side of L1, L1 4.7 uH / 1.2 A in series with +Vin, C2
#     220 pF / 2 kV from -Vin to -Vout. Recorded in datasheet-params.toml [tmr_1_0511].
#   - J19 shell: hardware/breakout/parametric-audit.md, ruling R2.
#   - U3/U4 PowerPAD: the same file, ruling R3; TI SBVS121E p.4 and SBVS125D p.4.
# ===========================================================================

U63_FILTER_VALUES = {"C1": "4.7uF/50V", "L1": "4.7uH/1.2A", "C2": "220pF/2kV"}


def _nets_of_ref(nodes, ref: str) -> set[str]:
    return {name for name, nl in nodes.items() if any(r == ref for r, _p, _pf, _t in nl)}


def _net_of_pin(nodes, ref: str, pin: str) -> set[str]:
    return {name for name, nl in nodes.items() if any(r == ref and p == pin for r, p, _pf, _t in nl)}


def _check_u63_input_filter(nodes, values, params) -> None:
    rec = params["tmr_1_0511"]
    # The values on the board are the values on record, and the record is Traco's row.
    assert (rec["emc_filter_c1_uf"], rec["emc_filter_c1_v"]) == (4.7, 50.0)
    assert (rec["emc_filter_l1_uh"], rec["emc_filter_l1_a"]) == (4.7, 1.2)
    assert (rec["emc_filter_c2_pf"], rec["emc_filter_c2_v"]) == (220.0, 2000.0)
    assert rec["emc_filter_c2_v"] >= rec["isolation_vdc"], (
        "the filter's C2 crosses the converter's isolation barrier and must be rated at "
        "least the converter's own isolation test voltage"
    )

    supply = [r for r, v in values.items() if v == rec["part"]]
    assert len(supply) == 1, f"expected exactly one {rec['part']}, found {supply}"
    u = supply[0]
    part = {}
    for role, value in U63_FILTER_VALUES.items():
        refs = [r for r, v in values.items() if v == value]
        assert len(refs) == 1, f"expected exactly one {value!r} (filter {role}), found {refs}"
        part[role] = refs[0]

    vin = _net_of_pin(nodes, u, "2")
    assert len(vin) == 1 and vin != {"+5V"}, (
        f"{u} +Vin is on {sorted(vin)} -- it must sit behind the filter inductor, not "
        f"directly on +5V"
    )
    (vin_net,) = vin
    assert _nets_of_ref(nodes, part["L1"]) == {"+5V", vin_net}, (
        f"filter L1 ({part['L1']}) must be in series between +5V and {u}'s +Vin"
    )
    assert {r for r, _p, _pf, _t in nodes[vin_net]} == {u, part["L1"]}, (
        f"{vin_net} must carry only {part['L1']} and {u}: Traco's figure draws nothing "
        f"between L1 and +Vin"
    )
    assert _nets_of_ref(nodes, part["C1"]) == {"+5V", "DGND"}, (
        f"filter C1 ({part['C1']}) must be across the incoming supply, +5V to DGND"
    )
    assert _nets_of_ref(nodes, part["C2"]) == {"DGND", "ISO_5V_RTN"}, (
        f"filter C2 ({part['C2']}) must run -Vin to -Vout: DGND to ISO_5V_RTN"
    )
    assert _net_of_pin(nodes, u, "1") == {"DGND"} and _net_of_pin(nodes, u, "6") == {"ISO_5V_RTN"}, (
        f"{u}'s -Vin/-Vout are no longer on DGND/ISO_5V_RTN, so C2 is no longer across them"
    )


def test_u63_input_filter(nodes, values, params):
    _check_u63_input_filter(nodes, values, params)


def test_u63_input_filter_fires_when_the_inductor_is_bypassed(nodes, values, params):
    """The pre-L1 board verbatim: the converter's +Vin straight on +5V."""
    u = next(r for r, v in values.items() if v == params["tmr_1_0511"]["part"])
    (vin_net,) = _net_of_pin(nodes, u, "2")
    corrupted = dict(nodes)
    pin = next(n for n in nodes[vin_net] if n[0] == u)
    corrupted[vin_net] = [n for n in nodes[vin_net] if n != pin]
    corrupted["+5V"] = list(nodes["+5V"]) + [pin]
    with pytest.raises(AssertionError, match=r"behind the filter inductor"):
        _check_u63_input_filter(corrupted, values, params)


def test_u63_input_filter_fires_when_c2_leaves_the_converter_return(nodes, values, params):
    c2 = next(r for r, v in values.items() if v == U63_FILTER_VALUES["C2"])
    corrupted = dict(nodes)
    pin = next(n for n in nodes["ISO_5V_RTN"] if n[0] == c2)
    corrupted["ISO_5V_RTN"] = [n for n in nodes["ISO_5V_RTN"] if n != pin]
    corrupted["INTAN_GND"] = list(nodes["INTAN_GND"]) + [pin]
    with pytest.raises(AssertionError, match=r"-Vin to -Vout"):
        _check_u63_input_filter(corrupted, values, params)


J19_VALUE_MARKER = "ACCES I/O USB-AO16-8A mating DB37"


def _check_db37_shell_has_one_selectable_bond(nodes, values) -> None:
    conn = [r for r, v in values.items() if v.startswith(J19_VALUE_MARKER)]
    assert len(conn) == 1, f"expected exactly one ACCESIO DB37, found {conn}"
    j = conn[0]
    shell = _net_of_pin(nodes, j, "SH")
    assert shell == {"ACCESIO_SHELL"}, (
        f"{j}'s shell is on {sorted(shell) or 'no net at all'} -- ruling R2 gives it its "
        f"own net, with one selectable resistor position to AGND"
    )
    others = {r for r, _p, _pf, _t in nodes["ACCESIO_SHELL"]} - {j}
    assert len(others) == 1, f"ACCESIO_SHELL should carry {j} and one resistor, found {sorted(others)}"
    (r,) = others
    assert r.startswith("R") and _nets_of_ref(nodes, r) == {"ACCESIO_SHELL", "AGND"}, (
        f"{r} should be the one position between the shell and AGND"
    )
    assert values[r] == "0R/10R", (
        f"{r} should carry the ruling's two populate options as its value, found {values[r]!r}"
    )


def test_db37_shell_has_one_selectable_bond(nodes, values):
    _check_db37_shell_has_one_selectable_bond(nodes, values)


def test_db37_shell_fires_when_the_shell_floats(nodes, values):
    """The as-built board verbatim: the shell pad with no net."""
    corrupted = dict(nodes)
    corrupted["ACCESIO_SHELL"] = [n for n in nodes["ACCESIO_SHELL"] if n[1] != "SH"]
    with pytest.raises(AssertionError, match=r"no net at all"):
        _check_db37_shell_has_one_selectable_bond(corrupted, values)


def _check_ldo_powerpads_on_their_own_ground(nodes, values) -> None:
    # Rev B (2026-12-07): U4 is an ADP7182 (TSOT-23-5, no exposed pad), so U3 is the only
    # PowerPAD part left. U4's own ground, its GND pin 1, must still be on INTAN_GND.
    ldos = sorted(r for r, v in values.items() if v == "TPS7A4901")
    assert ldos == ["U3"], f"expected the TPS7A4901 at U3, found {ldos}"
    assert values.get("U4", "").startswith("ADP7182"), f"U4 is {values.get('U4')!r}"
    assert _net_of_pin(nodes, "U4", "1") == {"INTAN_GND"}, (
        f"U4 ({values['U4']}) GND pin 1 is on {sorted(_net_of_pin(nodes, 'U4', '1'))}"
    )
    for u in ldos:
        pad, gnd = _net_of_pin(nodes, u, "9"), _net_of_pin(nodes, u, "4")
        assert pad == {"INTAN_GND"}, (
            f"{u} ({values[u]}) PowerPAD is on {sorted(pad) or 'no net at all'} -- ruling "
            f"R3 ties it to INTAN_GND; the datasheet permits only open or ground"
        )
        assert pad == gnd, f"{u} PowerPAD on {sorted(pad)} but its GND pin on {sorted(gnd)}"


def test_ldo_powerpads_on_their_own_ground(nodes, values):
    _check_ldo_powerpads_on_their_own_ground(nodes, values)


def test_ldo_powerpads_fires_when_a_pad_has_no_net(nodes, values):
    """The as-built board verbatim: pad 9 with no net."""
    corrupted = dict(nodes)
    corrupted["INTAN_GND"] = [n for n in nodes["INTAN_GND"] if not (n[0] == "U3" and n[1] == "9")]
    with pytest.raises(AssertionError, match=r"U3 .*no net at all"):
        _check_ldo_powerpads_on_their_own_ground(corrupted, values)


# ===========================================================================
# Rev B (2026-12-07): docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md §3.1,
# §3.2 and §4a. The Intan is the base RHS controller (two analog inputs, two digital
# inputs, one digital output), so the mux bank and the MCP23017s that addressed it leave
# the board. The design review's digital and power fixes land in the same change.
# ===========================================================================

# Every task-PC inbound buffer: U5-U7 (LVC541, the module/NI legs), U8-U10 (AHCT541, the
# LED-driving legs) and U70-U72 (their parallel halves). A clamp net that reaches any of
# them is a task-PC input that floats when J3 is unplugged.
TASK_PC_INPUT_BUFFERS = {"U5", "U6", "U7", "U8", "U9", "U10", "U70", "U71", "U72"}
REV_B_INTAN_ANALOG_SOURCES = {"A_PD1_NI_BUF", "A_PD2_NI_BUF"}
REV_B_DROPPED_INTAN_NET = re.compile(r"(EVT_STROBE|RWD_CMD|RWD_DLVR)_INTAN")
REV_B_TEST_POINT_NETS = {
    "AGND", "DGND", "NI_GND", "NI_5V", "ISO_5V", "BARCODE_RAW", "RWD_DLVR", "STIM_TRIG_INTAN",
}


def test_no_mux_bank(nodes, values):
    muxes = sorted(r for r, v in values.items() if re.search(r"ADG1206|MUX506", v))
    assert not muxes, f"rev B has no Intan mux bank, found {muxes}"
    addr = sorted(n for n in nodes if re.fullmatch(r"MUX\d+_A[0-3]", n))
    assert not addr, f"mux address nets left behind: {addr}"


def _check_intan_has_two_analog_outputs(nodes, values) -> None:
    inas = sorted(r for r, v in values.items() if v.startswith("INA105"))
    driving = [
        u for u in inas
        if any(re.fullmatch(r"INTAN_AO\d+(_BUF)?", n) for n in _net_of_pin(nodes, u, "6"))
    ]
    assert len(driving) == 2, f"expected 2 INA105s driving INTAN_AO*, found {driving}"
    plus = set().union(*(_net_of_pin(nodes, u, "3") for u in driving))
    assert plus == REV_B_INTAN_ANALOG_SOURCES, (
        f"the Intan amplifiers' +In nets are {sorted(plus)}; design §4a item 10 taps "
        f"{sorted(REV_B_INTAN_ANALOG_SOURCES)} (the U32 outputs), not the filtered A_PD nodes"
    )
    outs = sorted(n for n in nodes if re.fullmatch(r"INTAN_AO\d+", n))
    assert outs == ["INTAN_AO1", "INTAN_AO2"], f"Intan analog output nets: {outs}"


def test_intan_has_two_analog_outputs(nodes, values):
    _check_intan_has_two_analog_outputs(nodes, values)


def test_intan_has_two_analog_outputs_fires_on_the_filtered_tap(nodes, values):
    """Design §4a item 10: tapping A_PD1 would load the 1.6k / 6.8nF filter with 50k."""
    corrupted = {k: list(v) for k, v in nodes.items()}
    for net in REV_B_INTAN_ANALOG_SOURCES:
        moved = [n for n in corrupted[net] if values.get(n[0], "").startswith("INA105")]
        corrupted[net] = [n for n in corrupted[net] if n not in moved]
        corrupted.setdefault("A_PD1", []).extend(moved)
    with pytest.raises(AssertionError, match=r"\+In nets"):
        _check_intan_has_two_analog_outputs(corrupted, values)


def _opto_outputs_pulled_to(nodes, values, rail: str) -> set[str]:
    """Open-collector optocoupler outputs whose net is pulled up to `rail`, spares excluded."""
    optos = {r for r, v in values.items() if v.startswith("ACSL-")}
    out = set()
    for net, nl in nodes.items():
        if net.startswith("OPTO_INTAN_SPARE") or net.startswith("unconnected-"):
            continue
        if any(r in optos and pt == "open_collector" for r, _p, _pf, pt in nl):
            if _bridging_resistor_refs(nodes, net, rail):
                out.add(net)
    return out


def _check_intan_digital(nodes, values) -> None:
    to_intan = _opto_outputs_pulled_to(nodes, values, "ISO_5V")
    # STIM_TRIG_INTAN_N: since rev B Task 4 the stim channel's VO2 is active LOW and U75
    # inverts it onto STIM_TRIG_INTAN (test_stim_trigger_failsafe_topology).
    assert to_intan == {"BARCODE_INTAN", "STIM_TRIG_INTAN_N"}, (
        f"Intan-side opto outputs are {sorted(to_intan)}; rev B sends the Intan exactly the "
        f"barcode and the stim trigger (design §3.1)"
    )
    # The inbound channel's output is on the main side; the NI optos' outputs are on NI_5V.
    acsl6420 = sorted(r for r, v in values.items() if v.startswith("ACSL-6420"))
    from_intan = {
        n for n in _opto_outputs_pulled_to(nodes, values, "+5V")
        if any(r in acsl6420 for r, *_ in nodes[n])
    }
    assert from_intan == {"RHS_STIM_OUT"}, f"Intan inbound opto channels: {sorted(from_intan)}"
    dropped = sorted(n for n in nodes if REV_B_DROPPED_INTAN_NET.match(n))
    assert not dropped, f"nets rev B drops from the Intan still exist: {dropped}"


def test_intan_digital_is_barcode_stim_in_stim_out(nodes, values):
    _check_intan_digital(nodes, values)


def test_intan_digital_fires_on_a_third_output(nodes, values):
    corrupted = dict(nodes)
    corrupted["EVT_STROBE_INTAN"] = [("U65", "10", "VO2_10", "open_collector"), ("R999", "2", "", "passive")]
    corrupted["ISO_5V"] = list(nodes["ISO_5V"]) + [("R999", "1", "", "passive")]
    with pytest.raises(AssertionError, match=r"Intan-side opto outputs"):
        _check_intan_digital(corrupted, values)


def _intan_bnc_bodies(nodes, values) -> list[str]:
    bodies = _panel_bnc_refs(values)
    return sorted(r for r in bodies if any(ref == r for ref, *_ in nodes.get("INTAN_GND", [])))


def test_intan_bnc_bodies(nodes, values):
    bodies = _intan_bnc_bodies(nodes, values)
    assert len(bodies) == 3, f"rev B has 3 Intan BNC bodies (design §3.2), found {bodies}"
    centre = {}
    for body in bodies:
        for pad in BNC_CENTRE_PADS:
            (net,) = _net_of_pin(nodes, body, pad) or {"<no net>"}
            centre[(body, pad)] = net
    named = {"BARCODE_INTAN_BNC", "STIM_TRIG_INTAN_BNC", "RHS_STIM_BNC", "INTAN_AO1", "INTAN_AO2"}
    assert named <= set(centre.values()), f"Intan BNC ports carry {sorted(centre.values())}"
    pairs = {frozenset(centre[(b, p)] for p in BNC_CENTRE_PADS) for b in bodies}
    assert frozenset({"BARCODE_INTAN_BNC", "STIM_TRIG_INTAN_BNC"}) in pairs
    assert frozenset({"INTAN_AO1", "INTAN_AO2"}) in pairs
    spare = [k for k, n in centre.items() if n not in named]
    assert len(spare) == 1 and centre[spare[0]].startswith("unconnected-"), (
        f"the sixth port is the one spare, with no net: {spare}"
    )


def test_no_mcp23017(values):
    expanders = sorted(r for r, v in values.items() if "MCP23017" in v)
    assert not expanders, f"rev B has no MCP23017 (they only drove mux addresses): {expanders}"


def _check_mcp4728_ldac(nodes, values) -> None:
    """~LDAC tied to AGND, as in rev A (controller ruling, 2026-12-07). With ~LDAC low a Fast
    Write updates the outputs at once (DS22187E Table 5-1 Note 1, p.34), with no firmware
    step. Rev B briefly put it on MCP2221A GP0 to re-address the DAC, but that needs ~LDAC
    to fall during the 8th clock of an I2C byte (Section 5.4.4, p.33), which a USB-HID GPIO
    command cannot time; a second DAC is ordered with factory-set address bits (p.30, p.65).
    """
    (dac,) = [r for r, v in values.items() if v == "MCP4728"]
    ldac = [(n, nl) for n, nl in nodes.items()
            if any(r == dac and pf.startswith("~{LDAC}") for r, _p, pf, _t in nl)]
    assert len(ldac) == 1, f"{dac} LDAC on {[n for n, _ in ldac]}"
    net, _nl = ldac[0]
    assert net == "AGND", (
        f"{dac} LDAC is on {net}, not AGND: a Fast Write then leaves the outputs unchanged "
        f"until something drives LDAC low (DS22187E Table 5-1 Note 1)"
    )


def test_mcp4728_ldac_tied_low(nodes, values):
    _check_mcp4728_ldac(nodes, values)


def test_mcp4728_ldac_tied_low_fires_on_a_gpio_net(nodes, values):
    corrupted = {k: [n for n in v if not (n[0] == "U55" and n[1] == "4")] for k, v in nodes.items()}
    corrupted["DAC_LDAC"] = [("U55", "4", "~{LDAC}_4", "input"), ("U66", "2", "GP0_2", "bidirectional")]
    with pytest.raises(AssertionError, match=r"LDAC is on DAC_LDAC, not AGND"):
        _check_mcp4728_ldac(corrupted, values)


# 47k 1%, not the design's "about 100k" (controller ruling, 2026-12-07): at the datasheets'
# worst-case leakage, 11 uA on STIM_TRIG_CLAMP, 100k holds the node at 1.1 V, over the
# LVC541's 0.8 V V_IL; 47k holds it at 0.52 V. Both sides of the calculation are in
# datasheet-params.toml [task_pc_input_pulldown].
TASK_PC_PULLDOWN_OHMS = 47e3
# J5B's reward-witness input (task 6b, 2026-12-07) shares U7 with RWD_CMD but is not a
# task-PC input: it is pulled UP, and test_reward_witness_input checks it.
REWARD_WITNESS_CLAMP = "RWD_WIT_CLAMP"


def _check_task_pc_inputs_pulled_down(nodes, values) -> None:
    clamps = sorted(
        n for n, nl in nodes.items()
        if n.endswith("_CLAMP") and n != REWARD_WITNESS_CLAMP
        and any(r in TASK_PC_INPUT_BUFFERS for r, *_ in nl)
    )
    assert len(clamps) == 19, f"expected 19 task-PC input clamp nets, found {len(clamps)}: {clamps}"
    floating = []
    for net in clamps:
        pd = [r for r in _bridging_resistor_refs(nodes, net, "DGND")
              if (ohms := _parse_ohms(values.get(r, ""))) and abs(ohms - TASK_PC_PULLDOWN_OHMS) <= 1]
        if not pd:
            floating.append(net)
    assert not floating, (
        f"task-PC inputs with no 47k pull-down to DGND: {floating} -- with J3 unplugged they "
        f"float, and STIM_TRIG fires stimulation on the RHS (design §4a item 1)"
    )


def test_task_pc_inputs_pulled_down(nodes, values):
    _check_task_pc_inputs_pulled_down(nodes, values)


def test_task_pc_inputs_pulled_down_fires_on_a_missing_pulldown(nodes, values):
    victims = _bridging_resistor_refs(nodes, "STIM_TRIG_CLAMP", "DGND")
    corrupted = {k: [n for n in v if n[0] not in victims] for k, v in nodes.items()}
    with pytest.raises(AssertionError, match=r"STIM_TRIG_CLAMP"):
        _check_task_pc_inputs_pulled_down(corrupted, values)


def test_task_pc_inputs_pulled_down_fires_on_100k(nodes, values):
    """The design's first-draft value, which fails the worst-case low (1.1 V > 0.8 V)."""
    victims = _bridging_resistor_refs(nodes, "STIM_TRIG_CLAMP", "DGND")
    corrupted = dict(values) | {r: "100k" for r in victims}
    with pytest.raises(AssertionError, match=r"STIM_TRIG_CLAMP"):
        _check_task_pc_inputs_pulled_down(nodes, corrupted)


def test_fan_headers_two(nodes, values):
    fans = sorted({r for r, *_ in nodes.get("FAN_RTN", []) if values.get(r, "").startswith("Chassis fan")})
    assert len(fans) == 2, f"rev B has two fan headers (design §4a item 8), found {fans}"


def _led_on_rail(nodes, values, rail: str, ret: str) -> list[tuple[str, str]]:
    """(resistor, LED) pairs forming rail -> R -> LED -> ret."""
    part_nets = _part_nets(nodes)
    found = []
    for r in _two_terminal_passive_refs(nodes):
        if not r.startswith("R") or rail not in part_nets[r]:
            continue
        (mid,) = part_nets[r] - {rail} or {None}
        for d, dn in part_nets.items():
            if values.get(d) == "LED" and dn == {mid, ret}:
                found.append((r, d))
    return found


def test_status_leds(nodes, values):
    for rail, ret in (("ISO_5V", "INTAN_GND"), ("NI_5V", "NI_GND")):
        assert _led_on_rail(nodes, values, rail, ret), f"no status LED (with series R) on {rail}"


def _check_test_points(nodes, values) -> None:
    tp_nets = {n for n, nl in nodes.items() if any(r.startswith("TP") for r, *_ in nl)}
    dac_outs = {n for n, nl in nodes.items()
                if any(values.get(r) == "MCP4728" and pf.startswith("VOUT") for r, _p, pf, _t in nl)}
    # The threshold comparators are the LM339 the DAC feeds; the frame-time LM339 has none.
    comparators = {r for n in dac_outs for r, *_ in nodes[n] if values.get(r) == "LM339"}
    comp_outs = {n for n, nl in nodes.items()
                 if any(r in comparators and t == "open_collector" for r, _p, _pf, t in nl)}
    # Rev B three-sided, Task 2: VOUTA/B/D drive nothing (their nets are lone no-connects, which
    # need no probe), and the comparator outputs left are ACC_TRIG's. TP20/TP21 stay on PD1_COMP
    # and PD2_COMP so a bring-up probe sees what plan Task 5's receivers drive.
    dac_outs = {n for n in dac_outs if not n.startswith("unconnected-")}
    comp_outs = {n for n in comp_outs if not n.startswith("unconnected-")}
    assert dac_outs == {"ACC_TRIG_THR"} and comp_outs == {"ACC_TRIG"}, (dac_outs, comp_outs)
    missing = sorted((REV_B_TEST_POINT_NETS | dac_outs | comp_outs | {"PD1_COMP", "PD2_COMP"}) - tp_nets)
    assert not missing, f"no test point on {missing} (design §4a item 6)"


def test_test_points(nodes, values):
    _check_test_points(nodes, values)


def test_test_points_fire_on_a_missing_point(nodes, values):
    corrupted = {k: [n for n in v if not (n[0].startswith("TP") and k == "ACC_TRIG_THR")]
                 for k, v in nodes.items()}
    with pytest.raises(AssertionError, match=r"ACC_TRIG_THR"):
        _check_test_points(corrupted, values)


def _check_ih1215d_preload_pads(nodes, values) -> None:
    (dcdc,) = [r for r, v in values.items() if v == "IH1215D"]
    pins = {pf: n for n, nl in nodes.items() for r, _p, pf, _t in nl if r == dcdc}
    ret = pins["0V_6"]
    for out in ("+Vout_5", "-Vout_4"):
        assert _bridging_resistor_refs(nodes, pins[out], ret), (
            f"no preload pad from {dcdc} {out} ({pins[out]}) to {ret}: cross regulation is "
            f"specified only from 25% load (design §4a item 4)"
        )


def test_ih1215d_preload_pads(nodes, values):
    _check_ih1215d_preload_pads(nodes, values)


def test_ih1215d_preload_pads_fire_on_a_missing_pad(nodes, values):
    victims = _bridging_resistor_refs(nodes, "ISO_N15_RAW", "INTAN_GND")
    corrupted = {k: [n for n in v if n[0] not in victims] for k, v in nodes.items()}
    with pytest.raises(AssertionError, match=r"-Vout_4"):
        _check_ih1215d_preload_pads(corrupted, values)


def test_u4_is_not_tps7a3001(nodes, values):
    assert "TPS7A3001" not in values.values(), (
        "TPS7A3001 has no stock at any distributor and a 26-week lead (design §4a item 3)"
    )
    assert any(r == "U4" for r, *_ in nodes["ISO_N12"]), "U4 no longer makes ISO_N12"


# ===========================================================================
# Rev B (2026-12-07), Task 3: the approved rev-A analog fixes, carried in. Source:
# .superpowers/sdd/2026-11-22-breakout-routing/prefab/eco/DESIGN.md §1 rows 1-5 and 7
# (git-ignored; main checkout), with the SPICE testbenches beside it in ../spice/eco/ and
# the first-pass findings in ../spice/REPORT.md §2.1-2.5. Row 6 (the MUX506) does not
# apply: Task 2 removed the whole mux bank.
# ===========================================================================

EYE_CHANNELS = ("LX", "LY", "RX", "RY", "LP", "RP")
SHIELD_LEG_MISC = ("A_MISC2", "A_MISC3")
SHIELD_LEG_REFS = {f"R{n}" for n in range(225, 231)}  # R225-R230, the six eye channels
# Rev B three-sided, Task 2: R231-R237 (the BNC-fed channels' legs) left with the coax side.


def _shield_leg_specs() -> list[tuple[str, str, str]]:
    """(channel, shield net, -In net) for the six INA105 channels that still have a cable
    shield: the ACCESIO eyes. MISC2/MISC3's shield leg is AO_GND_TPC, with no 1k."""
    return [(f"A_EYE_{c}", "ACCESIO_AGND", f"A_EYE_{c}_INN") for c in EYE_CHANNELS]


def _pin_is_on(nodes, net: str, ref: str, pin: str) -> bool:
    return any(r == ref and p == pin for r, p, _pf, _t in nodes.get(net, []))


def _check_shield_legs(nodes, values) -> None:
    """Each of the six ACCESIO INA105 channels reaches its -In pin through one 1k in the
    shield leg. SPICE (REPORT.md 2.2): 1k in the signal leg only gave 34 dB CMRR; 1k in both
    legs gives 86 dB. The seven BNC-fed channels' legs (R231-R237) are gone with the coax
    side; MISC2 and MISC3 divide AO_GND_TPC straight through the header's pin 2 and the
    shield-leg divider's upper resistor, and the INA105's -In pin is never on that raw net."""
    legs = []
    for ch, shield, inn in _shield_leg_specs():
        assert inn in nodes, f"{ch}: no net {inn!r} -- the shield leg is not cut"
        rs = _bridging_resistor_refs(nodes, shield, inn)
        assert len(rs) == 1, f"{ch}: expected one resistor from {shield} to {inn}, found {sorted(rs)}"
        (r,) = rs
        assert values[r] == "1k", f"{ch}: shield-leg resistor {r} is {values[r]!r}, not 1k"
        legs.append(r)
        ina = [x for x in nodes[inn] if values.get(x[0]) == "INA105KU" and x[1] == "2"]
        assert len(ina) == 1, f"{ch}: the INA105's -In pin (2) is not on {inn}"
        assert not any(values.get(x[0]) == "INA105KU" and x[1] == "2" for x in nodes[shield]), (
            f"{ch}: the INA105's -In pin is still on {shield}, bypassing the 1k"
        )
    assert len(set(legs)) == 6 and set(legs) == SHIELD_LEG_REFS, (
        f"the 6 shield-leg resistors should be R225-R230, found {sorted(legs)}"
    )
    gone = sorted(f"R{n}" for n in range(231, 238) if f"R{n}" in values)
    assert not gone, f"shield-leg resistors of the removed coax side survive: {gone}"
    for ch in SHIELD_LEG_MISC:
        aog = f"{ch}_AOG"
        # Fix round 1: AO_GND_TPC reaches the receiver through its own 1k (R274 / R275), the mirror
        # of the tap's R222 / R221, and the header's pin 2 and the shield divider hang off that net.
        rs = _bridging_resistor_refs(nodes, "AO_GND_TPC", aog)
        assert len(rs) == 1 and values[next(iter(rs))] == "1k", (
            f"{ch}: expected one 1k from AO_GND_TPC to {aog}, found {sorted(rs)}"
        )
        assert any(_pin_is_on(nodes, aog, j, "2") for j in {x[0] for x in nodes[f"{ch}_SHLD_DIV"] if x[0].startswith("J")}), (
            f"{ch}: header pin 2 is not on {aog} -- the divider would bypass the leg"
        )
        hi = _bridging_resistor_refs(nodes, aog, f"{ch}_SHLD_MID")
        assert len(hi) == 1, f"{ch}: divider's upper resistor is not on {aog}: {sorted(hi)}"
        assert not any(values.get(x[0]) == "INA105KU" and x[1] == "2" for x in nodes["AO_GND_TPC"] + nodes[aog]), (
            f"{ch}: the INA105's -In pin is on the raw AO_GND_TPC / {aog} net"
        )


def test_shield_legs(nodes, values):
    _check_shield_legs(nodes, values)


def test_shield_legs_fire_when_minus_in_returns_to_the_shield(nodes, values):
    corrupted = dict(nodes)
    inn = [x for x in nodes["A_EYE_LX_INN"] if values.get(x[0]) == "INA105KU"]
    corrupted["A_EYE_LX_INN"] = [x for x in nodes["A_EYE_LX_INN"] if x not in inn]
    corrupted["ACCESIO_AGND"] = list(nodes["ACCESIO_AGND"]) + inn
    with pytest.raises(AssertionError, match=r"A_EYE_LX: .*(-In pin|bypassing)"):
        _check_shield_legs(corrupted, values)


def test_shield_legs_fire_on_a_missing_leg(nodes, values):
    corrupted = dict(values) | {"R226": "0"}
    with pytest.raises(AssertionError, match=r"shield-leg resistor R226"):
        _check_shield_legs(nodes, corrupted)


def test_shield_legs_fire_when_a_coax_leg_returns(nodes, values):
    corrupted = dict(values) | {"R232": "1k"}
    with pytest.raises(AssertionError, match=r"R232"):
        _check_shield_legs(nodes, corrupted)


def test_shield_legs_fire_when_a_misc_divider_skips_the_leg(nodes, values):
    corrupted = dict(nodes)
    hdr = [x for x in nodes["A_MISC2_AOG"] if x[:2] == ("J30", "2")]
    corrupted["A_MISC2_AOG"] = [x for x in nodes["A_MISC2_AOG"] if x not in hdr]
    corrupted["A_MISC2_SHLD_DIV"] = list(nodes["A_MISC2_SHLD_DIV"]) + hdr
    with pytest.raises(AssertionError, match=r"A_MISC2: header pin 2"):
        _check_shield_legs(corrupted, values)


MISC_DIVIDER_LOWER_LEGS = {
    "R69": ("A_MISC2_MID", "signal"), "R71": ("A_MISC2_SHLD_MID", "shield"),
    "R75": ("A_MISC3_MID", "signal"), "R77": ("A_MISC3_SHLD_MID", "shield"),
}  # R63 and R65 (MISC1's) left with MISC1


def _check_misc_dividers_19k6(nodes, values) -> None:
    """Both legs' lower resistors are 19.6k 0.1 %: with 1k in each leg's source resistance the
    divider must come out at /2 (SPICE: 0.4997; 0.395 with the rev-A 10k, REPORT.md 2.1). The
    ECO's own 18.7k/16.5k pair was wrong once the 1k is in. On MISC2 and MISC3 (the line-out
    taps, rev B three-sided Task 2) those 1k are R222/R221 (signal leg) and R274/R275 (shield
    leg), which `test_line_out_tap_legs_balanced` pins; with 100 ohm and 0 ohm instead the
    same dividers gave /2 = 0.5213 and /1 = 0.9947."""
    for r, (mid, leg) in MISC_DIVIDER_LOWER_LEGS.items():
        assert r in _bridging_resistor_refs(nodes, mid, "AGND"), f"{r} is not the {leg} leg's {mid}->AGND resistor"
        assert values[r] == "19.6k 0.1%", f"{r} ({leg} lower leg) is {values[r]!r}, not 19.6k 0.1%"


def test_misc_dividers_19k6(nodes, values):
    _check_misc_dividers_19k6(nodes, values)


def test_misc_dividers_fire_on_the_rev_a_value(nodes, values):
    corrupted = dict(values) | {"R71": "10.0k 0.1%"}
    with pytest.raises(AssertionError, match=r"R71 .*19\.6k"):
        _check_misc_dividers_19k6(nodes, corrupted)


def _check_mic_polarity(nodes, values) -> None:
    """A_MIC is non-inverting: the signal (the DAC net since rev B three-sided Task 2, the clamp
    node before) drives the + node, AGND (the shield before) the - node. Rev A had them swapped, giving -0.909 (REPORT.md §2.3, SPICE)."""
    assert _net_of_pin(nodes, "R44", "1") == {"A_MIC_DAC"}
    assert _net_of_pin(nodes, "R44", "2") == {"A_MIC_DAP"}, (
        f"R44 pad 2 is on {sorted(_net_of_pin(nodes, 'R44', '2'))}, not A_MIC_DAP"
    )
    assert _net_of_pin(nodes, "R46", "1") == {"AGND"}
    assert _net_of_pin(nodes, "R46", "2") == {"A_MIC_DAN"}, (
        f"R46 pad 2 is on {sorted(_net_of_pin(nodes, 'R46', '2'))}, not A_MIC_DAN"
    )
    assert values["R47"] == "10.0k 0.1%", f"R47 is {values['R47']!r}, not 10.0k 0.1%"
    assert "R47" in _bridging_resistor_refs(nodes, "A_MIC_DAP", "AGND")


def test_mic_polarity(nodes, values):
    _check_mic_polarity(nodes, values)


def test_mic_polarity_fires_on_the_rev_a_wiring(nodes, values):
    """Rev A verbatim: R44 pad 2 on A_MIC_DAN."""
    moved = [x for x in nodes["A_MIC_DAP"] if x[:2] == ("R44", "2")]
    corrupted = dict(nodes)
    corrupted["A_MIC_DAP"] = [x for x in nodes["A_MIC_DAP"] if x not in moved]
    corrupted["A_MIC_DAN"] = list(nodes["A_MIC_DAN"]) + moved
    with pytest.raises(AssertionError, match=r"R44 pad 2"):
        _check_mic_polarity(corrupted, values)


def test_mic_polarity_fires_on_the_rev_a_r47(nodes, values):
    corrupted = dict(values) | {"R47": "11.0k 0.1%"}
    with pytest.raises(AssertionError, match=r"R47 is"):
        _check_mic_polarity(nodes, corrupted)


def _check_mic_caps_c0g(values) -> None:
    """The mic filter's four capacitors are C0G/NP0: X7R lost 20-30 % of its capacitance
    over temperature and bias and moved the 15 kHz attenuation to 4.6 dB (REPORT.md §2.3)."""
    for c in ("C54", "C55", "C56", "C57"):
        assert re.search(r"C0G|NP0", values[c]), f"{c} is {values[c]!r}, not C0G/NP0"


def test_mic_caps_c0g(values):
    _check_mic_caps_c0g(values)


def test_mic_caps_c0g_fires_on_x7r(values):
    corrupted = dict(values) | {"C56": "1.5nF X7R"}
    with pytest.raises(AssertionError, match=r"C56 is"):
        _check_mic_caps_c0g(corrupted)


def _check_u69_powerup(nodes, values) -> None:
    """U69 cannot fire at power-up (rev A's one-shot gave a ~199 ms reward pulse 1-6 ms after
    power-up; Nexperia 74HC123/74HCT123 §12.2). Since Task 5g (ruling 192) its nRD (pin 3) is SEQ_RUN,
    the run flip-flop's Q, whose clear is low while the reward enable is not good (RWD_EN_OK through
    U122); R238 and C163, nRD's own RC, are retired. Pin 14 (1CEXT) is grounded externally to pin 8,
    per that datasheet's Fig 13 note."""
    assert _net_of_pin(nodes, "U69", "14") == {"DGND"}, (
        f"U69 pin 14 is on {sorted(_net_of_pin(nodes, 'U69', '14'))}, not DGND"
    )
    assert "U69_CEXT" not in nodes and "U69_RD" not in nodes
    for ref, pin, net in (("U69", "3", "SEQ_RUN"), ("U120", "9", "SEQ_RUN"), ("U120", "13", "SEQ_CLR_N"),
                          ("U122", "8", "SEQ_CLR_N"), ("U122", "9", "SEQ_CLR_A"), ("U122", "6", "SEQ_CLR_A"),
                          ("U122", "4", "RWD_EN_OK"), ("U102", "14", "RWD_EN_OK")):
        assert _net_of_pin(nodes, ref, pin) == {net}, f"{ref} pin {pin} is on {sorted(_net_of_pin(nodes, ref, pin))}, not {net}"
    assert "R238" not in values and "C163" not in values, "R238 and C163 are retired (Task 5g)"


def test_u69_powerup(nodes, values):
    _check_u69_powerup(nodes, values)


def test_u69_powerup_fires_when_pin_3_returns_to_5v(nodes, values):
    with pytest.raises(AssertionError, match=r"U69 pin 3"):
        _check_u69_powerup(_move_pin(nodes, "U69", "3", "+5V"), values)


def test_u69_powerup_fires_when_the_clear_leaves_the_enable(nodes, values):
    with pytest.raises(AssertionError, match=r"U122 pin 4"):
        _check_u69_powerup(_move_pin(nodes, "U122", "4", "+5V"), values)


def test_u69_powerup_fires_when_pin_14_leaves_ground(nodes, values):
    corrupted = dict(nodes)
    p14 = [x for x in nodes["DGND"] if x[:2] == ("U69", "14")]
    corrupted["DGND"] = [x for x in nodes["DGND"] if x not in p14]
    corrupted["U69_CEXT"] = p14
    with pytest.raises(AssertionError, match=r"U69 pin 14"):
        _check_u69_powerup(corrupted, values)


def _check_chassis_single_tie(nodes, values) -> None:
    """CHASSIS_GND meets DGND at one place, the net tie NT3, and the earth stud is on it."""
    chassis = {r for r, *_ in nodes["CHASSIS_GND"]}
    dgnd = {r for r, *_ in nodes["DGND"]}
    assert chassis & dgnd == {"NT3"}, f"CHASSIS_GND and DGND share {sorted(chassis & dgnd)}, not just NT3"
    assert _net_of_pin(nodes, "NT3", "1") == {"CHASSIS_GND"} and _net_of_pin(nodes, "NT3", "2") == {"DGND"}
    studs = [r for r, v in values.items() if v == "Chassis earth stud"]
    assert studs == ["J56"] and "J56" in chassis, f"the chassis earth stud {studs} is not on CHASSIS_GND"


def test_chassis_single_tie(nodes, values):
    _check_chassis_single_tie(nodes, values)


def test_chassis_single_tie_fires_on_a_second_bond(nodes, values):
    corrupted = dict(nodes)
    corrupted["DGND"] = list(nodes["DGND"]) + [x for x in nodes["CHASSIS_GND"] if x[0] == "J56"]
    with pytest.raises(AssertionError, match=r"share"):
        _check_chassis_single_tie(corrupted, values)


# ===========================================================================
# Rev B Task 4 (2026-12-07): THE STIM TRIGGER FAILS SAFE.
#
# STIM_TRIG_INTAN fires electrical microstimulation in a live animal through the Intan,
# so nothing but the task PC may ever assert it: not power-up, not power-down, not an
# unplugged J3. The ACSL-6420's output is HIGH with its LED OFF (AV02-0235EN p.4), so the
# rev-A wiring -- LED anode on +5V, cathode on the buffer, VO2 straight to the BNC -- made
# "LED off" mean "trigger": +5V lost while ISO_5V held up drove the BNC to 5 V for ms
# (prefab/spice/revb_stim, task-4-report.md). Rev B lights the LED only to trigger
# (sourced from the +5V buffer pair, cathode on DGND) and inverts VO2 on the isolated side
# with U75, an SN74AHCT540: an inverter whose input sits at its own VCC (R180 holds it
# there whenever the LED is dark) cannot drive HIGH at any VCC.
# ===========================================================================

STIM_OPTO, STIM_ANODE, STIM_CATHODE, STIM_VO = "U65", "7", "8", "10"
STIM_INVERTER_VALUE = "SN74AHCT540PW"
STIM_LED_BUFFER_VALUE = "SN74AHCT541PW"


def _pin_net(nodes, ref: str, pin: str) -> str:
    found = _net_of_pin(nodes, ref, pin)
    assert len(found) == 1, f"{ref}.{pin} is on {sorted(found)}, expected exactly one net"
    return next(iter(found))


def _pin_by_function(nodes, ref: str, prefix: str) -> tuple[str, str] | None:
    """(net, pin) of `ref`'s pin whose pinfunction starts with `prefix` ('VCC_', 'Y3_')."""
    for name, nl in nodes.items():
        for r, p, pf, _t in nl:
            if r == ref and (pf or "").startswith(prefix):
                return name, p
    return None


def _check_stim_trigger_failsafe(nodes, values) -> None:
    assert values.get(STIM_OPTO, "").startswith("ACSL-6420"), f"{STIM_OPTO} is {values.get(STIM_OPTO)!r}"

    # 1. LED ON means TRIGGER: cathode on DGND, anode fed through ONE resistor from the
    #    trigger's own buffer pair -- never from a rail, which would light it at idle.
    cathode = _pin_net(nodes, STIM_OPTO, STIM_CATHODE)
    assert cathode == "DGND", (
        f"{STIM_OPTO} CATHODE2 is on {cathode}, not DGND: the stim LED is sunk by its driver, "
        f"so it is lit at idle and 'LED off' (no +5V, no J3) means TRIGGER"
    )
    anode = _pin_net(nodes, STIM_OPTO, STIM_ANODE)
    two_pin = _two_terminal_passive_refs(nodes)
    feeds = [r for r, *_ in nodes[anode] if r in two_pin and r.startswith("R")]
    assert len(feeds) == 1, f"{anode}: expected one LED resistor, found {feeds}"
    (src,) = two_pin[feeds[0]] - {anode}
    assert src == "STIM_TRIG_INTAN_BUF", (
        f"the stim LED is fed from {src} through {feeds[0]}, not from STIM_TRIG_INTAN_BUF -- "
        f"from a rail it would be lit at idle"
    )
    drivers = [(r, pf) for r, _p, pf, pt in nodes[src] if "tri_state" in pt or "output" in pt]
    assert len(drivers) == 2 and all(values.get(r) == STIM_LED_BUFFER_VALUE for r, _ in drivers), (
        f"STIM_TRIG_INTAN_BUF: expected the paralleled {STIM_LED_BUFFER_VALUE} pair, found {drivers}"
    )
    for r, pf in drivers:
        ch = pf.split("_")[0][1:]
        assert _pin_by_function(nodes, r, f"A{ch}_")[0] == "STIM_TRIG_CLAMP", f"{r} ch{ch} input is not STIM_TRIG_CLAMP"
        assert _pin_by_function(nodes, r, "VCC_")[0] == "+5V", f"{r} is not powered from +5V"
    assert any(
        "DGND" in two_pin.get(r, set()) for r, *_ in nodes["STIM_TRIG_CLAMP"] if r.startswith("R")
    ), "STIM_TRIG_CLAMP has no pull-down to DGND: an unplugged J3 floats the trigger"

    # 2. VO2 is ACTIVE LOW, held at ISO_5V by its pull-up, and read by exactly one input of
    #    an INVERTING buffer on ISO_5V that is permanently enabled.
    vo = _pin_net(nodes, STIM_OPTO, STIM_VO)
    assert _bridging_resistor_refs(nodes, "ISO_5V", vo), f"{vo} (VO2) has no pull-up to ISO_5V"
    assert not any(r.startswith("J") for r, *_ in nodes[vo]), f"{vo} (VO2) reaches a connector directly"
    readers = [(r, pf) for r, _p, pf, pt in nodes[vo] if pt == "input"]
    assert len(readers) == 1, f"{vo} (VO2): expected one buffer input reading it, found {readers}"
    inv, in_pf = readers[0]
    assert values.get(inv) == STIM_INVERTER_VALUE, (
        f"{vo} is read by {inv} ({values.get(inv)!r}), not an {STIM_INVERTER_VALUE}: without the "
        f"inversion the BNC is HIGH whenever the LED is dark"
    )
    assert _pin_by_function(nodes, inv, "VCC_")[0] == "ISO_5V", f"{inv} is not on ISO_5V"
    for g in ("G1_", "G2_", "GND_"):
        assert _pin_by_function(nodes, inv, g)[0] == "INTAN_GND", f"{inv} {g[:-1]} is not on INTAN_GND"

    # 3. The inverter's output for that channel -- and nothing else -- drives the Intan's
    #    BNC, through its 100R.
    ch = in_pf.split("_")[0][1:]
    out = _pin_by_function(nodes, inv, f"Y{ch}_")[0]
    assert out == "STIM_TRIG_INTAN", f"{inv} channel {ch} drives {out}, not STIM_TRIG_INTAN"
    other = [(r, pf) for r, _p, pf, pt in nodes[out]
             if pt in ("output", "tri_state", "open_collector", "bidirectional") and r != inv]
    assert not other, f"STIM_TRIG_INTAN has another driver besides {inv}: {other}"
    # 4. ...and with ISO_5V off, U75 drives nothing: a pull-down to INTAN_GND holds the line
    #    against the Intan's own 1 Mohm input, whose return the Intan guide (p.3) leaves
    #    unspecified. Simulated: without it, up to 5.0 V for up to 136 ms (task-4-report).
    pd = _bridging_resistor_refs(nodes, out, "INTAN_GND")
    assert pd and all(_parse_ohms(values[r]) <= 47e3 for r in pd), (
        f"STIM_TRIG_INTAN has no pull-down to INTAN_GND ({pd}): with ISO_5V off it floats, "
        f"and an Intan input that returns to its own 5 V reads it as a TRIGGER"
    )
    (r_bnc,) = _bridging_resistor_refs(nodes, out, "STIM_TRIG_INTAN_BNC") or {None}
    assert r_bnc and values.get(r_bnc) == "100", f"STIM_TRIG_INTAN -> BNC series resistor: {r_bnc}"
    assert any(r == "J46" for r, *_ in nodes["STIM_TRIG_INTAN_BNC"]), "STIM_TRIG_INTAN_BNC is not on J46"


def test_stim_trigger_failsafe_topology(nodes, values):
    _check_stim_trigger_failsafe(nodes, values)


def _move_pin(nodes, ref, pin, to_net):
    out = {k: [n for n in v if not (n[0] == ref and n[1] == pin)] for k, v in nodes.items()}
    moved = next(n for v in nodes.values() for n in v if n[0] == ref and n[1] == pin)
    out.setdefault(to_net, []).append(moved)
    return out


def test_stim_trigger_failsafe_fires_on_the_rev_a_led(nodes, values):
    """Negative control: rev A's LED wiring -- R179 back on +5V, cathode on the buffer pair,
    so the LED is lit at idle and dark (TRIGGER) without +5V."""
    corrupted = _move_pin(nodes, STIM_OPTO, STIM_CATHODE, "STIM_TRIG_INTAN_BUF")
    r179 = next(r for r, *_ in nodes["STIM_TRIG_INTAN_BUF"] if r.startswith("R"))
    pin = next(p for r, p, *_ in nodes["STIM_TRIG_INTAN_BUF"] if r == r179)
    corrupted = _move_pin(corrupted, r179, pin, "+5V")
    with pytest.raises(AssertionError, match=r"CATHODE2 is on STIM_TRIG_INTAN_BUF"):
        _check_stim_trigger_failsafe(corrupted, values)


def test_stim_trigger_failsafe_fires_on_the_led_fed_from_a_rail(nodes, values):
    """Cathode left on DGND but the anode resistor tied to +5V: lit permanently."""
    r179 = next(r for r, *_ in nodes["STIM_TRIG_INTAN_BUF"] if r.startswith("R"))
    pin = next(p for r, p, *_ in nodes["STIM_TRIG_INTAN_BUF"] if r == r179)
    with pytest.raises(AssertionError, match=r"fed from \+5V"):
        _check_stim_trigger_failsafe(_move_pin(nodes, r179, pin, "+5V"), values)


def test_stim_trigger_failsafe_fires_on_a_non_inverting_u75(nodes, values):
    """U75 fitted as the '541 it replaced: the BNC follows VO2, HIGH whenever the LED is dark."""
    inv = next(r for r, _p, _pf, pt in nodes["STIM_TRIG_INTAN_N"] if pt == "input")
    with pytest.raises(AssertionError, match=r"not an SN74AHCT540PW"):
        _check_stim_trigger_failsafe(nodes, dict(values) | {inv: "SN74AHCT541PW"})


def test_stim_trigger_failsafe_fires_on_vo2_straight_to_the_bnc(nodes, values):
    """Rev A's output wiring: VO2 and its pull-up on the BNC's own driver net, the inverter
    bypassed."""
    pu = next(r for r, *_ in nodes["STIM_TRIG_INTAN_N"] if r.startswith("R"))
    pin = next(p for r, p, *_ in nodes["STIM_TRIG_INTAN_N"] if r == pu)
    corrupted = _move_pin(nodes, STIM_OPTO, STIM_VO, "STIM_TRIG_INTAN")
    corrupted = _move_pin(corrupted, pu, pin, "STIM_TRIG_INTAN")
    with pytest.raises(AssertionError, match=r"has another driver|expected one buffer input"):
        _check_stim_trigger_failsafe(corrupted, values)


def test_stim_trigger_failsafe_fires_without_the_pull_down(nodes, values):
    """R263 removed: with ISO_5V off nothing holds STIM_TRIG_INTAN low."""
    pd = next(r for r, *_ in nodes["STIM_TRIG_INTAN"] if r.startswith("R") and r in
              _bridging_resistor_refs(nodes, "STIM_TRIG_INTAN", "INTAN_GND"))
    corrupted = {k: [n for n in v if n[0] != pd] for k, v in nodes.items()}
    with pytest.raises(AssertionError, match=r"no pull-down to INTAN_GND"):
        _check_stim_trigger_failsafe(corrupted, values)


# ===========================================================================
# Rev B Task 6b (2026-12-07) put wl-juicer's "reward delivered" witness on J5B, read on
# GPIO18 (controller ruling R15; wl-juicer's R-L73). REV B THREE-SIDED TASK 5 (2026-12-16,
# ruling 160 (c)) moves it onto fiber: an HFBR-2412TZ (open-collector DATA, LOW when lit;
# AV02-0176EN p.25) pulls RWD_WIT_CLAMP low, a 2.2k 1% PULL-UP to +3V3 sets the dark level
# (wl-juicer draft 8750b11 2.2's rule, [reward_witness_pullup]), the BAT54S stays on the
# inbound channels' rails, and the same free SN74LVC541A input on +3V3 carries it to GPIO18.
# J5B carries the remote button's common since Task 5h (ruling 193), and never the witness; its 100 ohm
# panel series resistor (R264) left with the BNC. Every
# fault -- a pulled fiber, a dark or unpowered receiver -- must still read HIGH.
# ===========================================================================

WITNESS_BNC, WITNESS_BNC_PIN = "J5", "3"        # J5B's centre conductor (B_In)
WITNESS_HEADER, WITNESS_HEADER_PIN = "J7", "12"  # GPIO18
WITNESS_CLAMP = "RWD_WIT_CLAMP"
WITNESS_PULLUP_OHMS = 2.2e3
WITNESS_RX_VALUE, WITNESS_RX_DATA = "HFBR-2412TZ", "6"


def _check_reward_witness(nodes, values) -> None:
    panel = _pin_net(nodes, WITNESS_BNC, WITNESS_BNC_PIN)
    assert panel == "RWD_REM_COM", (
        f"J5B's centre is on {panel}: it is the remote's common since Task 5h (the witness arrives on fiber)"
    )
    clamp = WITNESS_CLAMP
    # The clamp node: the receiver's DATA, one BAT54S, one pull-up, one LVC541 input, and two
    # AHCT541 inputs: U10 channel 4, the dose sequencer's (Task 5g), and U72 channel 5, its second lit
    # timer's, on another chip (Task 5h, ruling 193). Nothing else.
    cn = nodes[clamp]
    assert len(cn) == 6, f"{clamp}: expected the receiver DATA, BAT54S, pull-up and three buffer inputs, found {cn}"
    assert [(r, p) for r, p, *_ in cn if values.get(r) == "SN74AHCT541PW"] == [("U10", "6"), ("U72", "6")], f"{clamp}: the sequencer reads it on U10 pin 6 and U72 pin 6"
    rx = [r for r, p, *_ in cn if values.get(r) == WITNESS_RX_VALUE and p == WITNESS_RX_DATA]
    assert len(rx) == 1, f"{clamp}: expected one {WITNESS_RX_VALUE} DATA (pin 6), found {cn}"
    diodes = [r for r, p, *_ in cn if r.startswith("D") and p == "3"]
    assert len(diodes) == 1 and values[diodes[0]] == "BAT54S", f"{clamp}: clamp diode {diodes}"
    # the same rails as the RWD_CMD inbound channel's clamp
    (ref_d,) = [r for r, p, *_ in nodes["RWD_CMD_CLAMP"] if r.startswith("D") and p == "3"]
    for pin in ("1", "2"):
        assert _net_of_pin(nodes, diodes[0], pin) == _net_of_pin(nodes, ref_d, pin), (
            f"{diodes[0]} pin {pin} is on {_net_of_pin(nodes, diodes[0], pin)}, the inbound "
            f"channels' clamp ({ref_d}) on {_net_of_pin(nodes, ref_d, pin)}"
        )
    down = _bridging_resistor_refs(nodes, clamp, "DGND")
    assert not down, f"{clamp} has a pull-down to DGND ({sorted(down)}): a dark or unpowered receiver must read HIGH"
    up = _bridging_resistor_refs(nodes, clamp, "+3V3")
    assert len(up) == 1, f"{clamp}: expected one pull-up to +3V3, found {sorted(up)}"
    (pu,) = up
    assert _parse_ohms(values[pu]) == WITNESS_PULLUP_OHMS, f"pull-up {pu} is {values[pu]!r}, not 2.2k"

    # One input of the LVC541 that already carries RWD_CMD (U7), on +3V3.
    us = [(r, p, pf) for r, p, pf, _t in cn if r.startswith("U") and values.get(r) not in (WITNESS_RX_VALUE, "SN74AHCT541PW")]
    assert len(us) == 1, f"{clamp}: expected one buffer input, found {us}"
    u, a_pin, a_pf = us[0]
    assert values[u] == "SN74LVC541APW", f"{clamp} is read by {u} ({values[u]!r}), not an SN74LVC541APW"
    (rwd_u,) = [r for r, *_ in nodes["RWD_CMD_CLAMP"] if values.get(r) == "SN74LVC541APW"]
    assert u == rwd_u, f"{clamp} is read by {u}, not by {rwd_u}, the LVC541 with RWD_CMD's free channels"
    assert _pin_by_function(nodes, u, "VCC_")[0] == "+3V3", f"{u} is not on +3V3"
    ch = a_pf.split("_")[0][1:]
    out, y_pin = _pin_by_function(nodes, u, f"Y{ch}_")
    assert int(a_pin) + int(y_pin) == 20, f"{u} A{ch}={a_pin}, Y{ch}={y_pin}: not one 74x541 channel"
    assert out == "RWD_WIT_PI", f"{u} channel {ch} drives {out}, not RWD_WIT_PI"
    assert {(r, p) for r, p, *_ in nodes[out]} == {(u, y_pin), (WITNESS_HEADER, WITNESS_HEADER_PIN)}, (
        f"{out}: expected {u}.{y_pin} and J7.12 (GPIO18) only, found {nodes[out]}"
    )


def test_reward_witness_input(nodes, values):
    _check_reward_witness(nodes, values)


def test_reward_witness_fires_on_a_pull_down(nodes, values):
    """Negative control: the pull-up returned to DGND, the other inbound channels' pattern."""
    (pu,) = _bridging_resistor_refs(nodes, WITNESS_CLAMP, "+3V3")
    pin = next(p for r, p, *_ in nodes["+3V3"] if r == pu)
    with pytest.raises(AssertionError, match=r"pull-down to DGND"):
        _check_reward_witness(_move_pin(nodes, pu, pin, "DGND"), values)


def test_reward_witness_fires_on_a_47k_pull_down_added(nodes, values):
    corrupted = dict(nodes)
    corrupted[WITNESS_CLAMP] = list(nodes[WITNESS_CLAMP]) + [("R999", "1", "", "passive")]
    corrupted["DGND"] = list(nodes["DGND"]) + [("R999", "2", "", "passive")]
    with pytest.raises(AssertionError, match=r"expected the receiver DATA, BAT54S"):
        _check_reward_witness(corrupted, dict(values) | {"R999": "47k"})


def test_reward_witness_fires_on_the_bnc_put_back(nodes, values):
    """Rev B's task 6b state: J5B's centre wired to the witness front end again."""
    corrupted = _move_pin(nodes, WITNESS_BNC, WITNESS_BNC_PIN, "RWD_WIT_BNC")
    with pytest.raises(AssertionError, match=r"the remote's common since Task 5h"):
        _check_reward_witness(corrupted, values)


def test_reward_witness_fires_on_the_wrong_pull_up(nodes, values):
    """The task 6b value, 15k: with the receiver's 250 uA IOH it would read 3.135 - 15k x
    257 uA < 0 V, LOW, with the fiber dark (ruling 160 (c))."""
    (pu,) = _bridging_resistor_refs(nodes, WITNESS_CLAMP, "+3V3")
    with pytest.raises(AssertionError, match=r"not 2.2k"):
        _check_reward_witness(nodes, dict(values) | {pu: "15k"})


# ===========================================================================
# REV B THREE-SIDED, TASK 2 (2026-12-13): the analog channels onto DAC inputs, mic 1 at 20 kHz,
# mic 2 on AI13, MISC1 and the coax side removed (plan docs/superpowers/plans/
# 2026-12-13-breakout-rev-b-three-sided.md, Task 2; AMD1 goals 1-3, AMD2 goals 2, 3, 5).
# ===========================================================================

FROZEN_REFS = Path(__file__).parent / "data" / "contract-refs-e7f0248.json"
MIC_NAMES = ("A_MIC", "A_MIC2")
DAC_STAGES = ("A_MIC", "A_MIC2", "A_ACC", "A_JOY_X", "A_JOY_Y", "A_PD1", "A_PD2", "A_AMB")
DAC_NETS = tuple(f"{n}_DAC" for n in DAC_STAGES)

# What ERC may report. The only entries are named here, so a new finding of any class fails
# `test_erc_findings_are_the_named_transitional_ones` instead of being absorbed. Task 4's
# booth-fiber DACs now drive the eight `<src>_DAC` labels, so their warnings are gone.
ERC_BASELINE_WARNINGS = {
    ("isolated_pin_label", "USB_VBUS_PI"), ("isolated_pin_label", "OPTO_INTAN_SPARE2_ISO"),
}
# Task 2 left PD1_COMP and PD2_COMP with every consumer and no driver; Task 5 (ruling 160 (f))
# drives them from the fiber receivers, through U14's channels 2 and 3, so no net is left on
# this allow-list. It stays, empty, so a future task that strips a driver names it here.
TASK_5_DRIVERLESS_NETS: tuple[str, ...] = ()
# The one driver each PD net gained in Task 5: U14 Y2 (pin 16) and Y3 (pin 15).
PD_COMP_DRIVERS = {"PD1_COMP": ("U14", "16"), "PD2_COMP": ("U14", "15")}


# --- mic 1 at 20 kHz, mic 2 identical ----------------------------------------------------


def _mic_resistor(nodes, a: str, b: str) -> str:
    rs = _bridging_resistor_refs(nodes, a, b)
    assert len(rs) == 1, f"expected one resistor between {a} and {b}, found {sorted(rs)}"
    return next(iter(rs))


def _check_mic1_values(values) -> None:
    for r in ("R48", "R49"):
        assert values[r] == "7.32k 0.1%", f"{r} is {values[r]!r}, not 7.32k 0.1% (20 kHz section 1)"
    for r in ("R50", "R51"):
        assert values[r] == "14.0k 0.1%", f"{r} is {values[r]!r}, not 14.0k 0.1% (20 kHz section 2)"
    for c, want in (("C54", "1.2nF"), ("C55", "1.0nF"), ("C56", "1.5nF"), ("C57", "220pF")):
        assert values[c] == f"{want} C0G", f"{c} is {values[c]!r}, not {want} C0G"


def test_mic1_values(values):
    _check_mic1_values(values)


def test_mic1_values_fires_on_12k1(values):
    """Rev A / rev B's 12 kHz resistors back on section 1."""
    corrupted = dict(values) | {"R48": "12.1k", "R49": "12.1k"}
    with pytest.raises(AssertionError, match=r"R48 is '12\.1k'"):
        _check_mic1_values(corrupted)


def _check_mic_chain(nodes, values, name: str) -> None:
    """One OPA4197 per mic: a 0.1 % difference receiver (three 10.0k, one 11.0k) with its +
    leg on `{name}_DAC` and its - leg on AGND; two Sallen-Key sections, 7.32k/7.32k with
    1.2nF/1.0nF and 14.0k/14.0k with 1.5nF/220pF C0G; the fourth unit tied off; output `name`."""
    dac, dap, dan, da, s1 = f"{name}_DAC", f"{name}_DAP", f"{name}_DAN", f"{name}_DA", f"{name}_S1"
    quads = {r for r, *_ in nodes[name] if values.get(r) == "OPA4197IDR"}
    assert len(quads) == 1, f"{name}: expected one OPA4197 on the output net, found {sorted(quads)}"
    (u,) = quads
    r_plus = _mic_resistor(nodes, dac, dap)      # + leg: DAC -> + node
    r_minus = _mic_resistor(nodes, "AGND", dan)  # - leg: AGND -> - node
    r_fb = _mic_resistor(nodes, dan, da)
    r_gnd = _mic_resistor(nodes, dap, "AGND")
    assert [values[r] for r in (r_plus, r_minus, r_fb)] == ["10.0k 0.1%"] * 3, (
        f"{name}: difference receiver's three 10.0k are {[values[r] for r in (r_plus, r_minus, r_fb)]}"
    )
    assert values[r_gnd] == "10.0k 0.1%", f"{name}: {r_gnd} is {values[r_gnd]!r}, not 10.0k 0.1%"
    # section 1 (DA -> SKN -> SKP) and section 2 (S1 -> SKN -> SKP)
    sec1 = [_mic_resistor(nodes, da, f"{name}_S1_SKN"), _mic_resistor(nodes, f"{name}_S1_SKN", f"{name}_S1_SKP")]
    sec2 = [_mic_resistor(nodes, s1, f"{name}_SKN"), _mic_resistor(nodes, f"{name}_SKN", f"{name}_SKP")]
    assert [values[r] for r in sec1] == ["7.32k 0.1%"] * 2, f"{name}: section 1 resistors {[values[r] for r in sec1]}"
    assert [values[r] for r in sec2] == ["14.0k 0.1%"] * 2, f"{name}: section 2 resistors {[values[r] for r in sec2]}"

    def cap_on(net):
        cs = {r for r, *_ in nodes[net] if r.startswith("C")}
        assert len(cs) == 1, f"{net}: expected one capacitor, found {sorted(cs)}"
        return values[next(iter(cs))]

    assert (cap_on(f"{name}_S1_SKN"), cap_on(f"{name}_S1_SKP")) == ("1.2nF C0G", "1.0nF C0G"), f"{name}: section 1 capacitors"
    assert (cap_on(f"{name}_SKN"), cap_on(f"{name}_SKP")) == ("1.5nF C0G", "220pF C0G"), f"{name}: section 2 capacitors"
    # fourth unit (pins 12, 13, 14) tied off: + on AGND, - and output on a private net
    assert _pin_is_on(nodes, "AGND", u, "12"), f"{name}: unit 4's + input (pin 12) is not on AGND"
    spare = {p for r, p, *_ in nodes.get(f"{name}_SPARE_FB", []) if r == u}
    assert spare == {"13", "14"}, f"{name}: unit 4's - and output are {sorted(spare)}, not tied together on their own net"
    assert {p for r, p, *_ in nodes[name] if r == u} == {"8", "9"}, f"{name}: the output net is not unit 3's output and feedback"


def test_mic2_chain(nodes, values):
    _check_mic_chain(nodes, values, "A_MIC2")
    _check_mic_chain(nodes, values, "A_MIC")


def test_mic2_chain_fires_on_a_12k_resistor(nodes, values):
    corrupted = dict(values) | {"R271": "12.1k"}
    with pytest.raises(AssertionError, match=r"A_MIC2: section 1 resistors"):
        _check_mic_chain(nodes, corrupted, "A_MIC2")


def test_mic2_chain_fires_when_the_minus_leg_leaves_agnd(nodes, values):
    """The - leg's resistor moved onto the DAC net: the receiver would subtract the signal from itself."""
    moved = [x for x in nodes["AGND"] if x[:2] == ("R268", "1")]
    corrupted = dict(nodes)
    corrupted["AGND"] = [x for x in nodes["AGND"] if x not in moved]
    corrupted["A_MIC2_DAC"] = list(nodes["A_MIC2_DAC"]) + moved
    with pytest.raises(AssertionError, match=r"expected one resistor between AGND and A_MIC2_DAN"):
        _check_mic_chain(corrupted, values, "A_MIC2")


def _check_mic2_on_ai13(nodes, values) -> None:
    """J36 pin 26 (AI13) is on A_MIC2_NI, which reaches A_MIC2 through one 100 ohm and one
    follower (U34, R91): the buffer and resistor that served A_MISC1."""
    assert _net_of_pin(nodes, "J36", "26") == {"A_MIC2_NI"}, (
        f"J36 pin 26 is on {sorted(_net_of_pin(nodes, 'J36', '26'))}, not A_MIC2_NI"
    )
    r = _bridging_resistor_refs(nodes, "A_MIC2_NI", "A_MIC2_NI_BUF")
    assert r == {"R91"} and values["R91"] == "100", f"A_MIC2_NI's series resistor is {sorted(r)}"
    drivers = [x for x in nodes["A_MIC2_NI_BUF"] if x[0].startswith("U")]
    assert {(x[0], x[1]) for x in drivers} == {("U34", "6"), ("U34", "7")}, f"follower pins {drivers}"
    assert _pin_is_on(nodes, "A_MIC2", "U34", "5"), "U34's + input is not on A_MIC2"
    assert not any("MISC1" in n for n in nodes), "a net naming MISC1 survives"


def test_mic2_on_ai13(nodes, values):
    _check_mic2_on_ai13(nodes, values)


def test_mic2_on_ai13_fires_on_misc1(nodes, values):
    """AI13 back on A_MISC1_NI."""
    corrupted = dict(nodes)
    pin = [x for x in nodes["A_MIC2_NI"] if x[:2] == ("J36", "26")]
    corrupted["A_MIC2_NI"] = [x for x in nodes["A_MIC2_NI"] if x not in pin]
    corrupted["A_MISC1_NI"] = pin
    with pytest.raises(AssertionError, match=r"J36 pin 26 is on \['A_MISC1_NI'\]"):
        _check_mic2_on_ai13(corrupted, values)


def _check_mic2_not_to_task_pc(nodes) -> None:
    for net, nl in nodes.items():
        if net.startswith("A_MIC2"):
            assert not any(x[0] == "J2" for x in nl), f"{net} reaches J2 (the task-PC connector): {nl}"
    assert not any(n.startswith("A_MIC2_TPC") for n in nodes), "a task-PC copy of mic 2 exists"
    # J2 pin 25 (AI6, MISC1's old input) was a lone no-connect from Task 2 until Task 5d gave it
    # the lever's position (ruling 178): it is A_LEVER_TPC, never a mic.
    pin25 = [net for net, nl in nodes.items() if any(x[:2] == ("J2", "25") for x in nl)]
    assert pin25 == ["A_LEVER_TPC"], f"J2 pin 25 (AI6) is on {pin25}, not A_LEVER_TPC (Task 5d)"


def test_mic2_not_to_task_pc(nodes):
    _check_mic2_not_to_task_pc(nodes)


def test_mic2_not_to_task_pc_fires_on_a_copy(nodes):
    corrupted = dict(nodes)
    pin = [x for x in nodes[next(n for n, nl in nodes.items() if any(x[:2] == ("J2", "25") for x in nl))]]
    corrupted["A_MIC2_TPC"] = pin
    with pytest.raises(AssertionError, match=r"A_MIC2"):
        _check_mic2_not_to_task_pc(corrupted)


# --- the eight DAC inputs ----------------------------------------------------------------


def _stage_input_pin(nodes, values, stage: str) -> tuple[str, str]:
    """The one pin of the stage's own input part: the + leg's resistor (mics), the Sallen-Key's
    first 10k ahead of the INA105's + pin (ACC, JOY_X, JOY_Y, AMB; task 5b item 5) or the
    reconstruction Sallen-Key's Ra, 10k since Task 5c (1.6k before; PD1, PD2)."""
    if stage in MIC_NAMES:
        r = _mic_resistor(nodes, f"{stage}_DAC", f"{stage}_DAP")
        pin = next(p for r2, p, *_ in nodes[f"{stage}_DAC"] if r2 == r)
        return r, pin
    if stage in ("A_PD1", "A_PD2"):
        r = _mic_resistor(nodes, f"{stage}_DAC", f"{stage}_RC1")
        assert values[r] == "10k", f"{stage}: reconstruction resistor {r} is {values[r]!r}"
        return r, next(p for r2, p, *_ in nodes[f"{stage}_DAC"] if r2 == r)
    ina = next(r for r, p, *_ in nodes[stage] if values.get(r) == "INA105KU" and p == "6")
    assert _pin_is_on(nodes, "AGND", ina, "2"), f"{stage}: the INA105's - input is not AGND"
    assert _pin_is_on(nodes, f"{stage}_RCF", ina, "3"), f"{stage}: the INA105's + input is not the reconstruction filter's output"
    r = _mic_resistor(nodes, f"{stage}_DAC", f"{stage}_RCF_SKN")
    return r, next(p for r2, p, *_ in nodes[f"{stage}_DAC"] if r2 == r)


def _check_dac_inputs_are_the_only_inputs(nodes, values) -> None:
    for stage in DAC_STAGES:
        net = f"{stage}_DAC"
        assert net in nodes, f"missing {net}"
        want = _stage_input_pin(nodes, values, stage)
        # Task 4 fix round 2: the net is the D of its sentinel-gate TMUX6234 channel, behind
        # which sit the DAC81404's OUT and SENSEP; tests/hardware/test_booth_fiber.py pins those.
        found = {(r, p) for r, p, *_ in nodes[net] if values.get(r) not in ("DAC81404RHBT", "TMUX6234PWR")}
        assert found == {want}, f"{net}: expected only {want} (the stage's own input), found {sorted(found)}"


def test_dac_inputs_are_the_only_inputs(nodes, values):
    _check_dac_inputs_are_the_only_inputs(nodes, values)


def test_dac_inputs_are_the_only_inputs_fires_on_a_second_pin(nodes, values):
    corrupted = dict(nodes)
    corrupted["A_PD1_DAC"] = list(nodes["A_PD1_DAC"]) + [("TP9001", "1", "", "passive")]
    with pytest.raises(AssertionError, match=r"A_PD1_DAC: expected only"):
        _check_dac_inputs_are_the_only_inputs(corrupted, values)


# AMD2 section 4: no cable reaches these inputs, so no protection for one.
COAX_SIDE_REFS = ("J20", "J22", "J24", "J26", "J28", "J29", "J57")


def _check_no_coax_protection(nodes, values) -> None:
    for ref in ("J20", "J22", "J24", "J26"):
        assert ref not in values, f"{ref} (a booth BNC body) is still on the board"
    for stage in DAC_STAGES + ("A_MISC2", "A_MISC3"):
        for suffix in ("_RAW", "_CLAMP", "_SHLD", "_SHLD_IN"):
            assert f"{stage}{suffix}" not in nodes, f"{stage}{suffix} survives the coax side"
    for net in list(DAC_NETS) + ["AO_R_BNC", "AO_L_BNC"]:
        for r, p, *_ in nodes[net]:
            v = values.get(r, "")
            assert not v.startswith(("BAT54S", "BAV199")) and (v != "1k" or r in ("R221", "R222")), (
                f"{net}: {r} ({v!r}) is a clamp or a 1k series part on a DAC-fed or line-out node"
            )
    assert not any(n.endswith("_SHLD") or n.endswith("_SHLD_IN") for n in nodes), (
        f"shield nets survive: {sorted(n for n in nodes if n.endswith(('_SHLD', '_SHLD_IN')))}"
    )


def test_no_coax_protection_on_dac_fed_channels(nodes, values):
    _check_no_coax_protection(nodes, values)


def test_no_coax_protection_on_dac_fed_channels_fires_when_a_clamp_returns(nodes, values):
    """One BAT54S put back on A_ACC_DAC."""
    corrupted = dict(nodes)
    corrupted["A_ACC_DAC"] = list(nodes["A_ACC_DAC"]) + [("D9001", "3", "", "passive")]
    with pytest.raises(AssertionError, match=r"D9001 \('BAT54S'\)"):
        _check_no_coax_protection(corrupted, dict(values) | {"D9001": "BAT54S"})


def test_no_coax_protection_on_dac_fed_channels_fires_when_a_shield_net_returns(nodes, values):
    corrupted = dict(nodes)
    corrupted["A_JOY_X_SHLD"] = [("R9002", "1", "", "passive"), ("R9002", "2", "", "passive")]
    with pytest.raises(AssertionError, match=r"A_JOY_X_SHLD survives"):
        _check_no_coax_protection(corrupted, values)


def test_no_coax_protection_on_dac_fed_channels_fires_when_a_body_returns(nodes, values):
    with pytest.raises(AssertionError, match=r"J22 \(a booth BNC body\)"):
        _check_no_coax_protection(nodes, dict(values) | {"J22": "Dual panel BNC"})


# --- the removed photodiode TIAs and comparators ------------------------------------------

PD_TIA_REMOVED_REFS = (
    "U22", "R34", "R35", "R36", "R37", "R38", "R40", "C48", "C50", "D29", "D30", "R196", "R197", "J20",
    "R111", "R112", "R113", "R114", "R115", "R116", "TP16", "TP17",
)
# ACC_TRIG, U54 section 3 and U55 VOUTC, unchanged since e7f0248.
ACC_TRIG_NODES = {
    "ACC_TRIG": {("J7", "22"), ("R118", "1"), ("R119", "2"), ("TP22", "1"), ("U11", "4"), ("U54", "13")},
    # Task 4 fix rounds 1-3 (ruling 159 (p)): the active clamp holding IN4+ above -0.25 V. Since
    # fix round 3 it reaches the node only through R312 (from ACC_CLAMP_FB: D50's cathode and
    # U91's -IN), with C223 on the node outside the loop.
    "ACC_TRIG_FB": {("R117", "2"), ("R118", "2"), ("U54", "11"), ("R312", "2"), ("C223", "1")},
    "ACC_TRIG_THR": {("TP18", "1"), ("U54", "10"), ("U55", "8")},
}


def _lone_no_connect(nodes, ref: str, pin: str) -> bool:
    nets = [n for n, nl in nodes.items() if any(x[:2] == (ref, pin) for x in nl)]
    return len(nets) == 1 and nets[0].startswith("unconnected-") and len(nodes[nets[0]]) == 1


def _check_pd_tia_and_comparators_removed(nodes, values) -> None:
    present = sorted(r for r in PD_TIA_REMOVED_REFS if r in values)
    assert not present, f"parts of the photodiode TIAs and comparators survive: {present}"
    assert not _tia_stages(nodes, values), f"a transimpedance stage survives: {_tia_stages(nodes, values)}"
    assert not any(v.startswith("OPA2197") for v in values.values()), "an OPA2197 survives"
    # U54 sections 1 (pins 4, 5, 2) and 2 (pins 6, 7, 1) are tied off: + on AGND, - on +3V3, OUT a lone no-connect.
    for minus, plus, out in (("4", "5", "2"), ("6", "7", "1")):
        assert _pin_is_on(nodes, "+3V3", "U54", minus) and _pin_is_on(nodes, "AGND", "U54", plus), (
            f"U54 pins {minus}/{plus} are not tied off to +3V3/AGND"
        )
        assert _lone_no_connect(nodes, "U54", out), f"U54 pin {out} drives something"
    # U55 VOUTA (pin 6) and VOUTB (pin 7) drive nothing
    for pin in ("6", "7"):
        assert _lone_no_connect(nodes, "U55", pin), f"U55 pin {pin} drives something"
    for net, pins in ACC_TRIG_NODES.items():
        assert {(r, p) for r, p, *_ in nodes[net]} == pins, f"{net} changed: {sorted((r, p) for r, p, *_ in nodes[net])}"


def test_pd_tia_and_comparators_removed(nodes, values):
    _check_pd_tia_and_comparators_removed(nodes, values)


def test_pd_tia_and_comparators_removed_fires_on_a_returning_op_amp(nodes, values):
    with pytest.raises(AssertionError, match=r"U22"):
        _check_pd_tia_and_comparators_removed(nodes, dict(values) | {"U22": "OPA2197IDR"})


def test_pd_tia_and_comparators_removed_fires_on_a_returning_tia(nodes, values):
    """A feedback R and C across an op-amp output: what _tia_stages() reads as a TIA."""
    corrupted = dict(nodes)
    corrupted["A_PD1_FB_OUT"] = [("U9001", "1", "", "output"), ("R9001", "1", "", "passive"), ("C9001", "1", "", "passive")]
    corrupted["A_PD1_FB_IN"] = [("U9001", "2", "", "input"), ("R9001", "2", "", "passive"), ("C9001", "2", "", "passive")]
    vals = dict(values) | {"R9001": "180k", "C9001": "22pF", "U9001": "OPA2197IDR"}
    with pytest.raises(AssertionError, match=r"(OPA2197|transimpedance)"):
        _check_pd_tia_and_comparators_removed(corrupted, vals)


def test_pd_tia_and_comparators_removed_fires_when_acc_trig_loses_its_pull_up(nodes, values):
    corrupted = dict(nodes)
    corrupted["ACC_TRIG"] = [x for x in nodes["ACC_TRIG"] if x[0] != "R119"]
    with pytest.raises(AssertionError, match=r"ACC_TRIG changed"):
        _check_pd_tia_and_comparators_removed(corrupted, values)


def test_pd_comp_nets_keep_consumers_and_have_no_driver(nodes, values):
    """PD1_COMP and PD2_COMP keep every consumer and have exactly one driver each, U14's Y2/Y3
    (Task 5, ruling 160 (f)), and no pull-up (U14 is push-pull). `TASK_5_DRIVERLESS_NETS` is
    empty: no net is waiting for a driver any more."""
    assert TASK_5_DRIVERLESS_NETS == (), f"nets still waiting for a driver: {TASK_5_DRIVERLESS_NETS}"
    consumers = {
        "PD1_COMP": {("J7", "38"), ("TP20", "1"), ("U11", "2"), ("U11", "8"), ("U14", "3"), ("U73", "2")},
        "PD2_COMP": {("J7", "40"), ("TP21", "1"), ("U11", "3"), ("U11", "9"), ("U73", "3")},
    }
    for net, driver in PD_COMP_DRIVERS.items():
        assert {(r, p) for r, p, *_ in nodes[net]} == consumers[net] | {driver}, f"{net}: consumers changed"
        drivers = [(x[0], x[1]) for x in nodes[net] if x[3] in ("open_collector", "output", "tri_state", "power_out")]
        assert drivers == [driver], f"{net} has drivers {drivers}, expected only {driver} (U14)"
        assert values[driver[0]] == "SN74LVC541APW", f"{driver[0]} is {values[driver[0]]!r}, not the +3V3 LVC541"
        assert not any(x[0].startswith("R") for x in nodes[net]), f"{net} has a resistor (a pull-up) on it"


def test_pd_comp_nets_fire_when_a_comparator_returns(nodes, values):
    corrupted = dict(nodes)
    corrupted["PD1_COMP"] = list(nodes["PD1_COMP"]) + [("U54", "2", "", "open_collector")]
    with pytest.raises(AssertionError, match=r"consumers changed"):
        test_pd_comp_nets_keep_consumers_and_have_no_driver(corrupted, values)


def test_pd_comp_nets_fire_when_the_fiber_driver_is_missing(nodes, values):
    """Task 5's control: U14's Y3 taken off PD2_COMP, Task 2's driverless state."""
    corrupted = dict(nodes)
    corrupted["PD2_COMP"] = [x for x in nodes["PD2_COMP"] if (x[0], x[1]) != ("U14", "15")]
    with pytest.raises(AssertionError, match=r"consumers changed"):
        test_pd_comp_nets_keep_consumers_and_have_no_driver(corrupted, values)


# --- MISC1 removed ---------------------------------------------------------------------

MISC1_REMOVED_REFS = (
    "R60", "R61", "R62", "R63", "R64", "R65", "R100", "R120", "R121", "R190", "R235", "D36", "J28", "U28",
    "TP19", "TP23",
)


def _check_misc1_removed(nodes, values) -> None:
    assert not any("MISC1" in n for n in nodes), f"nets naming MISC1: {sorted(n for n in nodes if 'MISC1' in n)}"
    present = sorted(r for r in MISC1_REMOVED_REFS if r in values)
    assert not present, f"MISC1's parts survive: {present}"
    assert _lone_no_connect(nodes, "U54", "14"), "U54's fourth section drives something"
    assert _lone_no_connect(nodes, "U55", "9"), "U55 VOUTD drives something"
    assert _pin_is_on(nodes, "+3V3", "U54", "8") and _pin_is_on(nodes, "AGND", "U54", "9"), "U54's fourth section is not tied off"


def test_misc1_removed(nodes, values):
    _check_misc1_removed(nodes, values)


def test_misc1_removed_fires_on_a_net_name(nodes, values):
    corrupted = dict(nodes)
    corrupted["A_MISC1_COMP"] = nodes["A_MIC2_NI"]
    with pytest.raises(AssertionError, match=r"nets naming MISC1"):
        _check_misc1_removed(corrupted, values)


def test_misc1_removed_fires_on_a_returning_part(nodes, values):
    with pytest.raises(AssertionError, match=r"MISC1's parts survive: \['R100'\]"):
        _check_misc1_removed(nodes, dict(values) | {"R100": "100"})


# --- the audio taps are internal (AMD2 goal 3) ------------------------------------------


def _check_audio_taps_internal(nodes, values) -> None:
    """MISC2's receiver (U29) takes AO 1 (right) and MISC3's (U30) takes AO 0 (left), each
    against AO_GND_TPC; the BNC bodies J29 and J57 are gone; the /1//2 headers J30 and J32 stay."""
    for ref in ("J29", "J57"):
        assert ref not in values, f"{ref} is still on the board"
    for hdr in ("J30", "J32"):
        assert hdr in values and values[hdr].startswith("Misc analog input"), f"{hdr} (the /1//2 header) is missing"
    # Rev B three-sided Task 4 (ruling 159 (g)): the audio ADC's difference amplifiers take
    # 100k from each raw AO net (R286 left, R291 right) and from AO_GND_TPC (R288, R293).
    taps = {
        "A_MISC2": ("AO_R_BNC", "R222", "J30", "R68", "U29", "AO_R_TPC", "21", "R291"),   # AO 1 = MDR68 pin 21
        "A_MISC3": ("AO_L_BNC", "R221", "J32", "R74", "U30", "AO_L_TPC", "22", "R286"),   # AO 0 = pin 22
    }
    for stage, (net, series, hdr, divider, ina, raw, pin, adc_leg) in taps.items():
        assert {(r, p) for r, p, *_ in nodes[net]} == {(series, "2"), (hdr, "1"), (divider, "1")}, (
            f"{net}: expected {series}, {hdr} pin 1 and {divider} only, found {nodes[net]}"
        )
        assert {(r, p) for r, p, *_ in nodes[raw]} == {("J2", pin), (series, "1"), (adc_leg, "1")}, (
            f"{raw} is not AO on J2 pin {pin}, {series} and the audio ADC's {adc_leg}")
        assert _pin_is_on(nodes, f"{stage}_AOG", hdr, "2"), f"{stage}: the shield leg ({hdr} pin 2) is not on {stage}_AOG"
        assert _pin_is_on(nodes, f"{stage}_DIV", hdr, "3") and _pin_is_on(nodes, f"{stage}_DIV", ina, "3"), (
            f"{stage}: {ina}'s + input is not on the header's common"
        )
    assert {(r, p) for r, p, *_ in nodes["AO_GND_TPC"]} == {("J2", "54"), ("J2", "55"), ("R274", "1"), ("R275", "1"),
                                                             ("R288", "1"), ("R293", "1")}
    keep = {
        "A_MISC2_NI": {("J36", "58"), ("R92", "2")}, "A_MISC3_NI": {("J36", "23"), ("R93", "2")},
        "A_MISC2_TPC": {("J2", "57"), ("R101", "2")}, "A_MISC3_TPC": {("J2", "34"), ("R102", "2")},
    }
    for net, pins in keep.items():
        assert {(r, p) for r, p, *_ in nodes[net]} == pins, f"{net} changed: {nodes[net]}"


def test_audio_taps_internal(nodes, values):
    _check_audio_taps_internal(nodes, values)


def test_audio_taps_internal_fires_on_swapped_channels(nodes, values):
    """Left and right swapped at the receivers: R68 onto the left tap, R74 onto the right."""
    corrupted = dict(nodes)
    r68 = [x for x in nodes["AO_R_BNC"] if x[:2] == ("R68", "1")]
    r74 = [x for x in nodes["AO_L_BNC"] if x[:2] == ("R74", "1")]
    corrupted["AO_R_BNC"] = [x for x in nodes["AO_R_BNC"] if x not in r68] + r74
    corrupted["AO_L_BNC"] = [x for x in nodes["AO_L_BNC"] if x not in r74] + r68
    with pytest.raises(AssertionError, match=r"AO_R_BNC: expected"):
        _check_audio_taps_internal(corrupted, values)


def test_audio_taps_internal_fires_when_the_body_returns(nodes, values):
    with pytest.raises(AssertionError, match=r"J57 is still on the board"):
        _check_audio_taps_internal(nodes, dict(values) | {"J57": "Dual panel BNC"})


# --- the camera-PC copies (rev B three-sided, Task 3) ---------------------------------------

CAM_SOURCES = ("A_MIC", "A_MIC2", "A_ACC")
_QUAD_OUT_TO_IN = {"1": ("3", "2"), "7": ("5", "6"), "8": ("10", "9"), "14": ("12", "13")}  # out -> (+, -)


def _check_cam_copies(nodes, values) -> None:
    """Each camera copy is one OPA4192 follower on `+` = the source, then one 100 ohm, onto
    `<src>_CAM`. Nothing else is on `<src>_CAM_BUF`: one buffer per cable
    (gen_breakout_analog_ni.py: never one op-amp output into two cables)."""
    for src in CAM_SOURCES:
        buf, cam = f"{src}_CAM_BUF", f"{src}_CAM"
        on_buf = {(r, p) for r, p, *_ in nodes[buf]}
        amps = {(r, p) for r, p in on_buf if values.get(r) == "OPA4192IDR"}
        assert len(amps) == 2, f"{buf}: expected one follower (its output and its - input), found {sorted(amps)}"
        outs = [(r, p) for r, p in amps if p in _QUAD_OUT_TO_IN]
        assert len(outs) == 1, f"{buf}: the follower's output pin is not on it exactly once: {sorted(amps)}"
        u, out = outs[0]
        plus, minus = _QUAD_OUT_TO_IN[out]
        assert amps == {(u, out), (u, minus)}, f"{buf}: the follower is not wired as a unity-gain buffer: {sorted(amps)}"
        assert _pin_is_on(nodes, src, u, plus), f"{u} pin {plus} (the + input of the {src} copy) is not on {src}"
        rest = on_buf - amps
        assert len(rest) == 1 and next(iter(rest))[1] == "1" and values[next(iter(rest))[0]] == "100", (
            f"{buf}: expected exactly one 100 ohm (pin 1) besides the follower, found {sorted(rest)}"
        )
        series = next(iter(rest))[0]
        assert {(r, p) for r, p, *_ in nodes[cam]} >= {(series, "2")}, f"{series} does not reach {cam}"
        assert [r for r, _p, *_ in nodes[cam] if r.startswith("R")] == [series], f"{cam} has more than {series} on it"
        loads = [x for x in nodes[src] if values.get(x[0]) == "OPA4192IDR" and x[1] == plus and x[0] == u]
        assert len(loads) == 1


def test_cam_copies(nodes, values):
    _check_cam_copies(nodes, values)


def test_cam_copies_fire_on_a_shared_follower(nodes, values):
    """Two cables on one follower: mic 2's 100 ohm (R277) moved onto mic 1's buffer net."""
    corrupted = dict(nodes)
    r277 = [x for x in nodes["A_MIC2_CAM_BUF"] if x[0] == "R277"]
    corrupted["A_MIC_CAM_BUF"] = list(nodes["A_MIC_CAM_BUF"]) + r277
    with pytest.raises(AssertionError, match=r"A_MIC_CAM_BUF: expected exactly one 100 ohm"):
        _check_cam_copies(corrupted, values)


def test_cam_copies_fire_on_a_follower_off_its_source(nodes, values):
    corrupted = dict(nodes)
    corrupted["A_ACC"] = [x for x in nodes["A_ACC"] if not (x[0] == "U37" and x[1] == "12")]
    with pytest.raises(AssertionError, match=r"A_ACC copy\) is not on A_ACC"):
        _check_cam_copies(corrupted, values)


CAM_BODY_PADS = {
    "J58": {"1": "A_MIC_CAM", "2": "AGND", "3": "A_MIC2_CAM", "4": "AGND"},
    "J59": {"1": "A_ACC_CAM", "2": "AGND", "3": "BARCODE_CAM", "4": "DGND"},
}
SHEETS_DIR = Path(__file__).parents[2] / "hardware" / "breakout" / "sheets"


def _symbol_footprint(ref: str) -> str:
    """The Footprint property of the placed symbol `ref`, read from the sheets (the contract
    snapshot carries no footprints)."""
    for sheet in sorted(SHEETS_DIR.glob("*.kicad_sch")):
        text = sheet.read_text()
        for m in re.finditer(r'\(property "Reference" "%s"' % re.escape(ref), text):
            start = text.rfind("(symbol (lib_id", 0, m.start())
            if start < 0:
                start = text.rfind("(symbol\n", 0, m.start())
            fp = re.search(r'\(property "Footprint" "([^"]*)"', text[start:m.start() + 400])
            if fp:
                return fp.group(1)
    raise AssertionError(f"{ref} has no placed symbol with a footprint on any sheet")


def _check_cam_copy_bodies(nodes, footprint_of) -> None:
    for body, pads in CAM_BODY_PADS.items():
        assert footprint_of(body) == "wl-sync:BNC_Dual_RA_Isolated", f"{body} is not a BNC_Dual_RA_Isolated"
        for pad, net in pads.items():
            assert _pin_is_on(nodes, net, body, pad), f"{body} pad {pad} is not on {net}"
        on_body = {n for n, v in nodes.items() if any(r == body for r, *_ in v)}
        assert on_body == set(pads.values()), f"{body} reaches {sorted(on_body)}, expected {sorted(set(pads.values()))}"


def test_cam_copy_bodies(nodes):
    _check_cam_copy_bodies(nodes, _symbol_footprint)


def test_cam_copy_bodies_fire_on_shells_swapped(nodes):
    """J59's shells swapped: the ACC port's shell on DGND and the barcode port's on AGND."""
    corrupted = dict(nodes)
    corrupted["AGND"] = [x for x in nodes["AGND"] if x[:2] != ("J59", "2")] + [x for x in nodes["DGND"] if x[:2] == ("J59", "4")]
    corrupted["DGND"] = [x for x in nodes["DGND"] if x[:2] != ("J59", "4")] + [x for x in nodes["AGND"] if x[:2] == ("J59", "2")]
    with pytest.raises(AssertionError, match=r"J59 pad 2 is not on AGND"):
        _check_cam_copy_bodies(corrupted, _symbol_footprint)


def test_cam_copy_bodies_fire_on_a_plain_footprint(nodes):
    with pytest.raises(AssertionError, match=r"J58 is not a BNC_Dual_RA_Isolated"):
        _check_cam_copy_bodies(nodes, lambda ref: "wl-sync:BNC_Dual_RA")


def _check_barcode_cam_copy(nodes, values) -> None:
    assert _pin_is_on(nodes, "BARCODE_RAW", "U74", "5"), "U74 pin 5 (A3) is not on BARCODE_RAW"
    assert _pin_is_on(nodes, "BARCODE_CAM_BUF", "U74", "15"), "U74 pin 15 (Y3) is not on BARCODE_CAM_BUF"
    bridges = _bridging_resistor_refs(nodes, "BARCODE_CAM_BUF", "BARCODE_CAM")
    assert len(bridges) == 1 and values[next(iter(bridges))] == "47", (
        f"expected one 47 ohm from BARCODE_CAM_BUF to BARCODE_CAM, found {sorted(bridges)}"
    )
    assert {r for r, *_ in nodes["BARCODE_CAM_BUF"]} == {"U74", next(iter(bridges))}, "BARCODE_CAM_BUF has another load"
    for y, net in (("18", "CAM_SYNC_BEH2_BUF"), ("17", "CAM_SYNC_BEH3_BUF"), ("16", "CAM_SYNC_BEH4_BUF")):
        assert _pin_is_on(nodes, net, "U74", y), f"U74 channel on pin {y} is no longer on {net}"


def test_barcode_cam_copy(nodes, values):
    _check_barcode_cam_copy(nodes, values)


def test_barcode_cam_copy_fires_on_a_100_ohm(nodes, values):
    with pytest.raises(AssertionError, match=r"expected one 47 ohm"):
        _check_barcode_cam_copy(nodes, dict(values) | {"R279": "100"})


def test_barcode_cam_copy_fires_on_a_moved_channel(nodes, values):
    corrupted = dict(nodes)
    corrupted["CAM_SYNC_BEH3_BUF"] = [x for x in nodes["CAM_SYNC_BEH3_BUF"] if x[:2] != ("U74", "17")]
    with pytest.raises(AssertionError, match=r"U74 channel on pin 17"):
        _check_barcode_cam_copy(corrupted, values)


# Parts that legitimately straddle AGND and DGND with separate pins, by their datasheets: the
# DACs (U80, U81, DAC81404) and the audio ADC (U82, PCM1808), added by Task 4.
# Task 5d (ruling 178): the third DAC81404, U116, the same way.
AGND_DGND_STRADDLERS_TASK_4: set[str] = {"U80", "U81", "U82", "U116"}


def _check_only_nt1_and_j59_join_agnd_and_dgnd(nodes) -> None:
    joined = {r for r, *_ in nodes["AGND"]} & {r for r, *_ in nodes["DGND"]}
    allowed = {"NT1", "J59"} | AGND_DGND_STRADDLERS_TASK_4
    assert joined == allowed, f"parts on both AGND and DGND: {sorted(joined)}, expected {sorted(allowed)}"


def test_only_nt1_and_j59_join_agnd_and_dgnd(nodes):
    _check_only_nt1_and_j59_join_agnd_and_dgnd(nodes)


def test_only_nt1_and_j59_join_agnd_and_dgnd_fires_on_any_other_part(nodes):
    corrupted = dict(nodes)
    corrupted["DGND"] = list(nodes["DGND"]) + [("J58", "2", "", "passive")]  # J58's AGND shell also on DGND
    with pytest.raises(AssertionError, match=r"parts on both AGND and DGND"):
        _check_only_nt1_and_j59_join_agnd_and_dgnd(corrupted)


def test_only_nt1_and_j59_join_agnd_and_dgnd_fires_when_j59_is_missing(nodes):
    corrupted = dict(nodes)
    corrupted["DGND"] = [x for x in nodes["DGND"] if x[0] != "J59"]
    with pytest.raises(AssertionError, match=r"parts on both AGND and DGND"):
        _check_only_nt1_and_j59_join_agnd_and_dgnd(corrupted)


def _check_task_pc_bank_refs_kept(nodes, values) -> None:
    for u in ("U35", "U36", "U37"):
        assert values.get(u) == "OPA4192IDR", f"{u} is not the OPA4192 it was"
    # unit 1 of U37 is still the last task-PC channel; units 2-4 (outputs 7, 8, 14) are the copies
    assert _pin_is_on(nodes, "A_MISC3_TPC_BUF", "U37", "1"), "U37 unit 1 is no longer the A_MISC3 task-PC follower"
    for pin, src in (("7", "A_MIC"), ("8", "A_MIC2"), ("14", "A_ACC")):
        assert _pin_is_on(nodes, f"{src}_CAM_BUF", "U37", pin), f"U37 pin {pin} is not the {src} camera follower"


def test_task_pc_bank_refs_kept(nodes, values):
    _check_task_pc_bank_refs_kept(nodes, values)


def test_task_pc_bank_refs_kept_fires_on_a_renumbered_bank(nodes, values):
    renumbered = {k: v for k, v in values.items() if k != "U37"} | {"U137": values["U37"]}
    with pytest.raises(AssertionError, match=r"U37 is not the OPA4192"):
        _check_task_pc_bank_refs_kept(nodes, renumbered)


def test_task_pc_bank_refs_kept_fires_on_a_follower_in_the_wrong_unit(nodes, values):
    corrupted = dict(nodes)
    corrupted["A_MIC_CAM_BUF"] = [x for x in nodes["A_MIC_CAM_BUF"] if x[:2] != ("U37", "7")] + [("U37", "14", "", "output")]
    with pytest.raises(AssertionError, match=r"U37 pin 7 is not the A_MIC camera follower"):
        _check_task_pc_bank_refs_kept(corrupted, values)


# --- the ref delta ------------------------------------------------------------------------

# The refs rev B three-sided Task 2 removes from e7f0248's 555 (the frozen map): the coax side of
# the DAC-fed channels and the taps (4 + 1 BNC bodies, 15 resistors, 10 clamps), the photodiode
# TIAs and their op-amp's decouplers, MISC1 and its sections, J57, and the test points and
# resistors of the removed comparator channels.
REVB3_REMOVED = {
    "C46", "C47", "C48", "C50", "C66", "C67",
    "D29", "D30", "D31", "D32", "D33", "D34", "D35", "D36", "D37", "D38",
    "J20", "J22", "J24", "J26", "J28", "J29", "J57",
    "R34", "R35", "R36", "R37", "R38", "R40", "R42", "R43", "R52", "R53", "R54", "R55", "R56", "R57",
    "R58", "R59", "R60", "R61", "R62", "R63", "R64", "R65", "R66", "R67", "R72", "R73", "R100",
    "R111", "R112", "R113", "R114", "R115", "R116", "R120", "R121", "R190", "R196", "R197",
    "R231", "R232", "R233", "R234", "R235", "R236", "R237",
    "TP16", "TP17", "TP19", "TP23", "U22", "U28",
    # Task 5 (ruling 160): the frame-time LM339 and its front end (U76, C159, C160, R209-R220,
    # D45, D46), the reward-driver BNC and its series resistor (J6, R203), and the witness
    # BNC's series resistor R264. The paths they served arrive or leave on fiber now.
    "U76", "C159", "C160", "D45", "D46", "J6", "R203", "R264",
    # Task 6, fix before review (ruling 161 (l), the user's decision of 2026-12-19): +5V's SS14,
    # replaced by Q10; its number is burned.
    "D3",
    # Task 5g (ruling 192): U69's own power-up RC. The run flip-flop holds nRD now.
    "R238", "C163",
} | {f"R{n}" for n in range(209, 221)}
REVB3_NEW_FLOOR = {"R": 266, "C": 165, "D": 50, "U": 77, "J": 58, "L": 2, "Q": 1, "Y": 1, "SW": 1, "F": 6, "TP": 24}   # SW2 (Task 5g) and TP25/TP26 are above too
# R47: 11.0k -> 10.0k 0.1 % (fix round 1: the 1k it was sized for left, gain 1.048 -> 1.000).
# R221, R222: 100 -> 1k (fix round 1: matched to the shield legs R274/R275).
# Task 2: mic 2 (R266-R273, C165-C170, U77) and the taps' shield legs R274/R275. Task 3: the
# camera copies' 100 ohms R276-R278, the barcode copy's 47 ohm R279, and bodies J58, J59.
# Task 4 (booth-fiber): R280-R303, C171-C214, U78-U86, the SWD header J60, the MCU's
# inductor L2, the fiber drivers' MOSFETs Q1 and Q2, the crystal Y1 and BOOTSEL's SW1. Task 4
# fix round 1: D50, ACC_TRIG_FB's clamp (ruling 159 (p)). Task 4 fix round 2: the sentinel gate
# on booth-fiber (R304-R309, C215-C222, U87-U90, D51, D52; ruling 159 (r)) and the active clamp
# on comparators (U91, R310, R311, C223-C225). Fix round 3: the clamp's isolation resistor R312,
# and its shallow V- rail, D53 and R313.
REVB3_ADDED = (
    {f"R{n}" for n in range(266, 280)} | {f"C{n}" for n in range(165, 171)} | {"U77", "J58", "J59"}
    | {f"R{n}" for n in range(280, 304)} | {f"C{n}" for n in range(171, 215)}
    | {f"U{n}" for n in range(78, 87)} | {"J60", "L2", "Q1", "Q2", "Y1", "SW1"} | {"D50"}
    | {f"R{n}" for n in range(304, 312)} | {f"C{n}" for n in range(215, 226)} | {f"U{n}" for n in range(87, 92)}
    | {"D51", "D52"} | {"R312", "R313", "D53"}
    | {"R314", "R315", "R316"}       # fix round 4: DAC_MISO's and the two SYNCs' pull-ups (ruling 159 (o))
    # Task 5 (ruling 160), on booth-fiber: six HFBR-2412TZ receivers U92-U97 (U95 DNP), the PD
    # inverter U98, the status MCP2221A U99 and its USB-B J61 (J60 is the SWD header), the
    # eye-box and reward HFBR-1414TZ U100/U101, the reward enable's LM339B U102 and LM4040 U103,
    # the transmitters' MOSFETs Q3/Q4, R317-R333 and C226-C237. Fix round 1 (ruling 160 (h)-(j)):
    # U99's reset stage R336-R338, Q7, Q8; the reward's load switch U104, its supervisor U105, ON's
    # divider R339/R340; J61's ESD clamp U106. (g)'s enables Q5/Q6 and RC hold R334, R335, C238,
    # C239, D54 are gone, their numbers burned. Fix round 2 (ruling 160 (m), (n)): RWD_EN_N's
    # release-only filter C240, and STATUS_VBUS's own clamp U107.
    | {f"U{n}" for n in range(92, 108)} | {"J61", "Q3", "Q4", "Q7", "Q8", "C240"}
    | {f"R{n}" for n in range(317, 334)} | {f"R{n}" for n in range(336, 341)} | {f"C{n}" for n in range(226, 238)}
    # Task 6 (ruling 161), on power: the fiber branch's fuse F6, its reverse-polarity PFET Q9 with
    # the gate resistor R341, and +5V_FIB's test point TP24 (TP23's number stays burned).
    | {"F6", "Q9", "R341", "TP24"}
    # Fix before review (ruling 161 (l)): Q10 in D3's place on +5V, and its gate resistor R342.
    | {"Q10", "R342"}
    # Task 5b items 2 and 6 (ruling 162 (c)): U108 (SN74LVC541A, U78's taps), its bypass C241 and
    # RWD_TX_VOUT's 47k R343.
    | {"U108", "C241", "R343"}
    # Task 5b item 3 (ruling 162 (d)): the hub link's AFBR-1624Z U109 and AFBR-2624Z U110, each with
    # Figure 2's 1 uH (L3, L4) and 10 uF / 100 nF / 10 uF (C242-C244, C245-C247); the Tx's 4.7k R344.
    | {"U109", "U110", "L3", "L4", "R344"} | {f"C{n}" for n in range(242, 248)}
    # Task 5b item 4 (ruling 162 (e)): the spare fiber positions, every part DNP -- U111 AFBR-1624Z
    # (L5, C248-C250, R345), U112 AFBR-2624Z (L6, C251-C253), U113 HFBR-1414TZ (R346, Q11, R347)
    # and U114 HFBR-2412TZ (C254, R348).
    | {f"U{n}" for n in range(111, 115)} | {"L5", "L6", "Q11"} | {f"R{n}" for n in range(345, 349)}
    | {f"C{n}" for n in range(248, 255)}
    # Task 5b item 5 (ruling 162 (f)), on analog-frontend: the reconstruction filters -- U115
    # (OPA4192) with its decouplers C255/C256, the four Sallen-Keys R349-R356 / C257-C264, and the
    # photodiodes' second poles R357/R358, C265/C266.
    | {"U115"} | {f"R{n}" for n in range(349, 359)} | {f"C{n}" for n in range(255, 267)}
    # Task 5d (ruling 178): the lever and the button. booth-fiber: the third DAC81404 U116, its gate
    # switch U117, DAC_CS2's pull-up R359, C267-C273; pi-interface: the barcode tap's 47 ohm R360;
    # analog-frontend: the Sallen-Keys' OPA4192 U118, R361-R364, C274-C279; analog-ni: the
    # followers' OPA4192 U119, the lever's task-PC 100 ohm R365 (R100 stays burned), R366-R368,
    # C280, C281.
    | {f"U{n}" for n in range(116, 120)} | {f"R{n}" for n in range(359, 369)} | {f"C{n}" for n in range(267, 282)}
    # Task 5g (ruling 192): the dose sequencer and the lockout, on taskpc-digital (R377 and R378 on
    # booth-fiber): U120-U125 and their decouplers, R369-R379, C282-C284, C291, C292, the dial SW2 and
    # the test points of the two dose limits.
    | {f"U{n}" for n in range(120, 126)} | {f"R{n}" for n in range(369, 380)} | {f"C{n}" for n in range(282, 293)}
    | {"SW2", "TP25", "TP26"}
    # Task 5h (ruling 193): the button's latch, the second lit timer, the dark timer, the second lockout and the
    # alarm lines: U126-U129, R380-R402, C293-C301, D55-D58 and D61 (D54 is burned; D59 and D60 were in the
    # simulation only, and are left unused).
    | {f"U{n}" for n in range(126, 130)} | {f"R{n}" for n in range(380, 403)} | {f"C{n}" for n in range(293, 302)}
    | {"D55", "D56", "D57", "D58", "D61"}
    # Task 5j (ruling 199): the button's stop. U130 counts a press's doses, D62 and D63 hold the first pulse low,
    # R403 and C302 delay it, C303 is U130's decoupler, and R404 and R405 put the two limits on the alarm lines.
    | {"U130", "D62", "D63", "R403", "R404", "R405", "C302", "C303"}
    # Task 5k (ruling 200): the pulse and the breath: two Sallen-Keys on U118 (R406-R409, C304-C307), the card's 100 ohm (R410, R411), the
    # camera outputs' 1k, 33 nF and 330 ohm (R412-R415, C309, C310) and header J62; C308 is U55's decoupler.
    | {f"R{n}" for n in range(406, 416)} | {f"C{n}" for n in range(304, 311)} | {"J62"}
    # Task 5l (ruling 201): the probes' sync input: the header of its panel BNC and the 1k to J36 pin 48.
    | {"J63", "R416"}
) - (REVB3_BURNED_T5B := {
    # Task 5b item 1 (ruling 162 (b)): the status line goes to the CM5's GPIO19 through U7, so its
    # USB adapter leaves: U99 (MCP2221A) and its caps C233/C234, J61 (USB-B), the reset stage
    # Q7, Q8, R336-R338, and the clamps U106/U107. Their numbers are burned, never reused.
    "U99", "C233", "C234", "J61", "Q7", "Q8", "R336", "R337", "R338", "U106", "U107",
    # Task 5b item 3 (ruling 162 (d)): the hub link's HFBR parts and what existed only for them --
    # the Tx U84, its 43 ohm R299, AO3400A Q1 and 100k R300; the Rx U86, its 470 ohm R303, 100 nF C214.
    "U84", "R299", "Q1", "R300", "U86", "R303", "C214", "D54"})
# D54 (Task 5's RC hold, gone in its fix round 1) is burned too.
# Task 5 (ruling 160): R265 15k -> 2.2k (the witness pull-up, wl-juicer draft 8750b11 2.2's
# rule), and the descriptions of J5 and J17, whose second ports (J5B, J17B) are spares now.
# Task 6, fix before review (ruling 161 (l)): with Q10 in D3's place, +5V's 25 sunk LED resistors
# 249 -> 301 and R179 237 -> 274 ([plus5v_budget]).
REVB3_LED_RESISTORS = {f"R{n}" for n in range(122, 169, 2)} | {"R173", "R179"}
# Task 5c (ruling 174): the photodiodes' filter becomes a Sallen-Key around the NI buffer, so R39/R41
# (1.6k -> 10k, Ra) and C49/C51 (6.8nF -> 1nF C0G, Ca, now to <pd>_NI_BUF) keep their refs, new values.
REVB3_PD_SALLEN_KEY = {"R39", "R41", "C49", "C51"}
# Task 5g (ruling 192): the button's pull-up 10k -> 49.9k and the one-shot's capacitor 1uF -> 22nF C0G.
# (R339, 100k -> 80.6k, is newer than the frozen map.) Task 5h (ruling 193): R24 a 30.9k pull-down, J4 the changeover button.
# Task 5i (ruling 197): the one-shot's resistor R191 442k -> 953k.
REVB3_CHANGED = ({"R24", "C149", "R191", "J4"} | {"R47", "R48", "R49", "R50", "R51", "R221", "R222", "R265", "J5", "J17"} | REVB3_LED_RESISTORS
                 | REVB3_PD_SALLEN_KEY)


def _check_revb3_ref_delta(contract_values: dict[str, str]) -> None:
    frozen = json.loads(FROZEN_REFS.read_text())
    assert len(frozen) == 555, f"the frozen map has {len(frozen)} refs, not 555"
    removed = set(frozen) - set(contract_values)
    assert removed == REVB3_REMOVED, (
        f"removed refs differ: unexpected {sorted(removed - REVB3_REMOVED)}, missing {sorted(REVB3_REMOVED - removed)}"
    )
    added = set(contract_values) - set(frozen)
    for ref in added:
        prefix, n = re.fullmatch(r"([A-Z]+)(\d+)", ref).groups()
        assert prefix in REVB3_NEW_FLOOR and int(n) >= REVB3_NEW_FLOOR[prefix], (
            f"{ref} is new but below the out-of-band floor {REVB3_NEW_FLOOR.get(prefix)} (removed refs are not reused)"
        )
    changed = {r for r in set(frozen) & set(contract_values) if frozen[r] != contract_values[r]}
    assert changed == REVB3_CHANGED, f"values changed on {sorted(changed)}, expected only {sorted(REVB3_CHANGED)}"
    assert added == REVB3_ADDED, f"new refs differ: unexpected {sorted(added - REVB3_ADDED)}, missing {sorted(REVB3_ADDED - added)}"
    burned = sorted(REVB3_BURNED_T5B & set(contract_values))
    assert not burned, f"{burned} are burned (Task 5b) and must not be reused"
    assert len(added) == 23 + 83 + 1 + 26 + 3 + 3 + 56 + 4 + 2 - 11 + 3 - 7 + 11 + 18 + 23 + 29 + 31 + 41 + 8 + 18 + 2


def test_revb3_ref_delta(values):
    _check_revb3_ref_delta(values)


def test_revb3_ref_delta_fires_on_a_renumbered_survivor(values):
    """A survivor renumbered: R91 moved to R9001."""
    corrupted = {k: v for k, v in values.items() if k != "R91"} | {"R9001": values["R91"]}
    with pytest.raises(AssertionError, match=r"removed refs differ"):
        _check_revb3_ref_delta(corrupted)


def test_revb3_ref_delta_fires_on_a_changed_value(values):
    with pytest.raises(AssertionError, match=r"values changed on \['C149', 'C49', 'C51', 'J17', 'J4', 'J5', 'R122', .*'R51', 'R91'\], expected only"):
        _check_revb3_ref_delta(dict(values) | {"R91": "1k"})


def test_revb3_ref_delta_fires_on_a_burned_t5b_ref(values):
    """Task 5b item 1's burned refs: a new part taking J61's number."""
    with pytest.raises(AssertionError, match=r"unexpected \['J61'\]"):
        _check_revb3_ref_delta(dict(values) | {"J61": "Conn_01x02"})


def test_revb3_ref_delta_fires_on_a_reused_ref(values):
    """A new part taking a removed ref's number (R42, which the 1k of mic 1's coax side held)."""
    with pytest.raises(AssertionError, match=r"removed refs differ"):
        _check_revb3_ref_delta(dict(values) | {"R42": "1k"})


# --- the +-12 V budget --------------------------------------------------------------------


def _pm12v_loads(nodes, values, params) -> dict[str, float]:
    """Worst-case and typical current on each of +12V and -12V, derived from the netlist's part
    counts and the per-part figures in [pm12v_budget]. See that section's comments for every
    figure's source."""
    b = params["pm12v_budget"]
    ih = params["ih_series"]

    def count(net: str, value: str) -> int:
        return len({r for r, *_ in nodes[net] if values.get(r) == value})

    out = {}
    for rail, sign in (("+12V", "p12"), ("-12V", "n12")):
        n_ina = count(rail, "INA105KU")
        n_97, n_92 = count(rail, "OPA4197IDR"), count(rail, "OPA4192IDR")
        n_lm = count(rail, "LM339")
        n_dac = count(rail, "DAC81404RHBT")
        n_192 = count(rail, "OPA192IDBVR")           # fix round 2: ACC_TRIG_FB's clamp amplifier
        n_tmux = count(rail, "TMUX6234PWR")          # fix round 2: the sentinel gate
        # loaded outputs: every INA105, 3 per OPA4197 package, one per buffered NI or task-PC net,
        # (Task 4) the four channels of each DAC81404 and the audio ADC's two difference amps,
        # (fix round 2) the gate's reference follower once per channel it can drive (counted on
        # top of the DAC channels it replaces, which is conservative) and the clamp amplifier
        bufs = len([n for n in nodes if n.endswith("_NI_BUF") or n.endswith("_TPC_BUF")])
        aadc = len([n for n in nodes if n.startswith("AADC_") and n.endswith("_AMP")])
        gated = len([n for n in nodes if n.endswith("_DACO")])
        # (task 5b item 5) the four reconstruction Sallen-Keys, each into an INA105's 50 k
        rcf = len([n for n in nodes if n.endswith("_RCF")])
        # (task 5k) U118's two amplifiers that drive the recording card and the camera output themselves
        cam = len([n for n in nodes if n.endswith("_CAMF")])
        outputs = n_ina + 3 * n_97 + bufs + 4 * n_dac + aadc + gated + n_192 + rcf + cam
        amps = b["amps_per_quad"] * (n_97 + n_92) + n_192
        dac_max = b["dac81404_aidd_max_ma"] if rail == "+12V" else b["dac81404_aiss_max_ma"]
        dac_typ = b["dac81404_aidd_typ_ma"] if rail == "+12V" else b["dac81404_aiss_typ_ma"]
        tmux_max = b["tmux6234_idd_max_ma"] if rail == "+12V" else b["tmux6234_iss_max_ma"]
        tmux_typ = b["tmux6234_idd_typ_ma"] if rail == "+12V" else b["tmux6234_iss_typ_ma"]
        mx = (n_ina * b["ina105_iq_max_ma"] + amps * b["opa4197_iq_max_ma_per_amp"] + n_lm * b["lm339_icc_max_ma"]
              + n_dac * dac_max + n_tmux * tmux_max
              + outputs * b["signal_load_ma_per_output"] + b["rail_v_max_v"] / b["led_resistor_kohm"] / 0.99)
        ty = (n_ina * b["ina105_iq_typ_ma"] + amps * b["opa4197_iq_typ_ma_per_amp"] + n_lm * b["lm339_icc_typ_ma"]
              + n_dac * dac_typ + n_tmux * tmux_typ + 12.0 / b["led_resistor_kohm"])
        if rail == "-12V":
            # fix round 2: the LM4040's bias resistor (to its -5.0 V anode) and the clamp level's
            # divider (to about 0 V); fix round 3: the clamp amplifier's V- bias, R313, to
            # ACC_CLAMP_VN ([acc_clamp] vn_v, -0.9 to -0.3 V; the amplifier itself has left -12V,
            # its IQ is inside R313's current). Each read from the netlist, at 1 % low, the far
            # end at its least negative for the maximum and mid-range for the typical.
            vn = params["acc_clamp"]["vn_v"]
            sent = -params["lm4040"]["v_r_v"]
            for far, v_mx, v_ty in (("SENT_REF", sent, sent), ("ACC_CLAMP_LVL", 0.0, 0.0),
                                    ("ACC_CLAMP_VN", max(vn), sum(vn) / 2)):
                (r,) = [x for x, *_ in nodes["-12V"] if x.startswith("R") and any(y == x for y, *_ in nodes[far])]
                r_ohm = _ohms_of(values[r])
                mx += (b["rail_v_max_v"] + v_mx) / (r_ohm * 0.99) * 1e3
                ty += (12.0 + v_ty) / r_ohm * 1e3
        if rail == "+12V":
            p_out = 2 * b["iso_rail_v_max_v"] * b["iso_rail_load_ma"] / 1000
            mx += ih["no_load_input_current_ma"] + p_out / (ih["efficiency_pct"] / 100 * b["u2_v_in_min_v"]) * 1000
            p_typ = 2 * ih["v_out_v"] * b["iso_board_load_ma_per_rail"] / 1000
            ty += ih["no_load_input_current_ma"] + p_typ / (ih["efficiency_pct"] / 100 * ih["v_in_nom_v"]) * 1000
        out[f"{sign}_max_ma"], out[f"{sign}_typ_ma"] = mx, ty
    return out


def _check_pm12v_budget_within_fuses(nodes, values, params) -> dict[str, float]:
    b = params["pm12v_budget"]
    loads = _pm12v_loads(nodes, values, params)
    for key, got in loads.items():
        assert b[key] == pytest.approx(got, abs=0.06), f"[pm12v_budget] {key} = {b[key]} but the netlist gives {got:.2f}"
    hold_a = _fuse_hold_at(params, "polyfuse_1206l050", b["fuse_ambient_c"])
    assert FUSE_AMBIENT_C == b["fuse_ambient_c"]
    assert b["f2_f3_hold_35c_a"] == pytest.approx(hold_a, abs=5e-4)
    assert values["F2"] == values["F3"] == "1206L050/15YR"
    for fuse, key in (("F2", "p12_max_ma"), ("F3", "n12_max_ma")):
        margin = hold_a * 1000 / loads[key]
        assert margin >= b["margin_floor"], (
            f"{fuse} holds {hold_a * 1000:.0f} mA at {FUSE_AMBIENT_C} C against {loads[key]:.0f} mA: "
            f"{margin:.2f}x, under the {b['margin_floor']}x floor"
        )
    assert b["f2_margin"] == pytest.approx(hold_a * 1000 / loads["p12_max_ma"], abs=0.01)
    assert b["f3_margin"] == pytest.approx(hold_a * 1000 / loads["n12_max_ma"], abs=0.01)
    # the isolated side's own load stays under the preload bound the budget assumes
    assert b["iso_board_load_ma_per_rail"] <= b["iso_rail_load_ma"]
    return loads


def test_pm12v_budget_within_fuses(nodes, values, params):
    _check_pm12v_budget_within_fuses(nodes, values, params)


def test_pm12v_budget_within_fuses_fires_on_added_op_amps(nodes, values, params):
    """Ten more INA105s on each rail: the table goes stale and the margin falls."""
    extra = [(f"U9{i:03d}", "7", "", "power_in") for i in range(10)]
    extra_n = [(f"U9{i:03d}", "4", "", "power_in") for i in range(10)]
    corrupted = dict(nodes)
    corrupted["+12V"] = list(nodes["+12V"]) + extra
    corrupted["-12V"] = list(nodes["-12V"]) + extra_n
    vals = dict(values) | {f"U9{i:03d}": "INA105KU" for i in range(10)}
    with pytest.raises(AssertionError, match=r"\[pm12v_budget\] p12_max_ma"):
        _check_pm12v_budget_within_fuses(corrupted, vals, params)


def test_pm12v_budget_within_fuses_fires_when_the_margin_falls(nodes, values, params):
    """The budget's own numbers kept in step but a 0.25 A (derated) fuse in F2: under the floor."""
    corrupted = copy_params = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    corrupted["polyfuse_1206l050"]["i_hold_vs_ambient_a"] = {"-40": 0.25, "85": 0.25}
    corrupted["pm12v_budget"]["f2_f3_hold_35c_a"] = 0.25
    with pytest.raises(AssertionError, match=r"under the 1\.5x floor"):
        _check_pm12v_budget_within_fuses(nodes, values, corrupted)


# --- ERC: only the named transitional findings ------------------------------------------------

ERC_REPORT = Path(__file__).parents[2] / "hardware" / "breakout" / "erc.rpt"


def _erc_findings(text: str) -> tuple[list[str], set[tuple[str, str]]]:
    """(severities, {(rule, global label)}) for every finding in an ERC report."""
    findings, severities = set(), []
    for m in re.finditer(r"\[(\w+)\]: [^\n]*\n\s*; (\w+)\n\s*@[^\n]*?(?:Global Label '([^']+)')?\n", text):
        findings.add((m.group(1), m.group(3) or ""))
        severities.append(m.group(2))
    return severities, findings


def _check_erc_findings(text: str) -> None:
    severities, findings = _erc_findings(text)
    assert "error" not in severities, "ERC reports an error"
    allowed = ERC_BASELINE_WARNINGS
    assert findings <= allowed, (
        f"ERC findings beyond the baseline: {sorted(findings - allowed)}"
    )
    assert len(severities) == len(findings), "an ERC finding is reported twice"


def test_erc_findings_are_the_named_transitional_ones():
    """ERC reports no error and the two baseline warnings; since Task 4 no `<src>_DAC` label
    is isolated. Any other finding fails here; nothing is silenced by class."""
    text = ERC_REPORT.read_text()
    _check_erc_findings(text)
    _sev, found = _erc_findings(text)
    assert found == ERC_BASELINE_WARNINGS, "a named finding is missing (update the list)"


def test_erc_findings_fire_on_an_unnamed_warning():
    text = ERC_REPORT.read_text() + "[unconnected_wire_endpoint]: x\n    ; warning\n    @(1 mm, 2 mm): Wire\n"
    with pytest.raises(AssertionError, match=r"beyond the baseline"):
        _check_erc_findings(text)


def test_erc_findings_fire_on_an_isolated_dac_label():
    """Task 4's DACs drive every `<src>_DAC` label: one reported isolated again fails."""
    text = ERC_REPORT.read_text() + (
        "[isolated_pin_label]: Label connected to only one pin\n    ; warning\n"
        "    @(1 mm, 2 mm): Global Label 'A_MIC_DAC'\n")
    with pytest.raises(AssertionError, match=r"beyond the baseline"):
        _check_erc_findings(text)


def test_erc_findings_fire_on_an_error():
    text = ERC_REPORT.read_text() + "[pin_not_driven]: x\n    ; error\n    @(1 mm, 2 mm): Pin 1\n"
    with pytest.raises(AssertionError, match=r"ERC reports an error"):
        _check_erc_findings(text)


# --- the line-out taps' two legs are balanced (task 2, fix round 1) ----------------------------


def _ohms_of(value: str) -> float:
    """"1k" / "10.0k 0.1%" / "100" / "0" -> ohms (the tolerance suffix dropped)."""
    v = value.split()[0]
    mult = {"k": 1e3, "M": 1e6}.get(v[-1:], 1.0)
    return float(v[:-1] if v[-1:] in ("k", "M") else v) * mult


def _solve_linear(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting: a small pure-Python solve so the test needs no
    numerical package."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][k] * x[k] for k in range(r + 1, n))) / m[r][r]
    return x


def _ina105_tap_response(r_sig: float, r_gnd: float, r_hi: float, r_lo: float, mode: str) -> tuple[float, float]:
    """(difference gain, common-mode gain) of a line-out tap: AO through `r_sig`, AO GND through
    `r_gnd`, each into its own divider (r_hi over r_lo to AGND, taken at the tap in /2 and raw in
    /1), then an INA105 (four 25k resistors, REF on AGND; an ideal op-amp, gain 1e9). The common-
    mode gain is the output for an AO GND offset of 1 V with no signal: what the task PC's ground
    cable adds. Reproduces the old SPICE for 1k/1k/10.0k/19.6k: /2 0.4997, /1 0.931."""
    # nodes: 0 AO, 1 AO GND, 2 signal divider top, 3 ground divider top, 4 signal mid, 5 ground mid,
    # 6 +In, 7 -In, 8 op-amp +, 9 op-amp -, 10 out
    def build(vs: float, e: float) -> float:
        n = 11
        g = [[0.0] * n for _ in range(n)]
        b = [0.0] * n

        def res(i, j, r):
            c = 1.0 / r
            for k in (i, j):
                if k is not None:
                    g[k][k] += c
            if i is not None and j is not None:
                g[i][j] -= c
                g[j][i] -= c

        res(0, 2, r_sig); res(1, 3, r_gnd)
        res(2, 4, r_hi); res(4, None, r_lo); res(3, 5, r_hi); res(5, None, r_lo)
        tap_s, tap_g = (4, 5) if mode == "/2" else (2, 3)
        res(tap_s, 6, 1e-3); res(tap_g, 7, 1e-3)
        res(6, 8, 25e3); res(8, None, 25e3); res(7, 9, 25e3); res(9, 10, 25e3)
        g[10] = [0.0] * n; g[10][10] = 1.0; g[10][8] = -1e9; g[10][9] = 1e9
        for k, v in ((0, e + vs), (1, e)):
            g[k] = [0.0] * n; g[k][k] = 1.0; b[k] = v
        return _solve_linear(g, b)[10]

    return build(1, 0) - build(0, 0), build(0, 1)


def _check_line_out_tap_legs_balanced(nodes, values) -> None:
    """MISC2 and MISC3 receive an AO line against AO_GND_TPC, the task PC's ground arriving over a
    cable, so a difference between the two legs' source resistances turns that offset into signal.
    With R222/R221 at 100 ohm and 0 ohm in the AO GND leg, /2 was 0.5213, /1 0.9947 and CMRR
    about 47.6 / 45.4 dB; with both at 1k it is 0.4997, 0.931 and the INA105's own matching.
    Read from the netlist: the signal leg's series resistor, the shield leg's, the dividers."""
    for ch, (tap, r_sig, r_gnd) in {
        "A_MISC2": ("AO_R_BNC", "R222", "R274"), "A_MISC3": ("AO_L_BNC", "R221", "R275"),
    }.items():
        assert {r for r, *_ in nodes[tap]} >= {r_sig}, f"{ch}: {r_sig} is not on {tap}"
        assert r_gnd in _bridging_resistor_refs(nodes, "AO_GND_TPC", f"{ch}_AOG"), f"{ch}: {r_gnd} is not the AO GND leg's resistor"
        vals = [_ohms_of(values[r]) for r in (r_sig, r_gnd)]
        assert vals[0] == vals[1], (
            f"{ch}: the legs' source resistances differ: {r_sig} {values[r_sig]!r} against {r_gnd} {values[r_gnd]!r} -- "
            f"an unbalanced INA105 bridge turns the AO GND offset into signal"
        )
        hi = [_ohms_of(values[r]) for r in _bridging_resistor_refs(nodes, tap, f"{ch}_MID")]
        shi = [_ohms_of(values[r]) for r in _bridging_resistor_refs(nodes, f"{ch}_AOG", f"{ch}_SHLD_MID")]
        lo = [_ohms_of(values[r]) for r in _bridging_resistor_refs(nodes, f"{ch}_MID", "AGND")]
        slo = [_ohms_of(values[r]) for r in _bridging_resistor_refs(nodes, f"{ch}_SHLD_MID", "AGND")]
        assert hi == shi and lo == slo and len(hi) == len(lo) == 1, f"{ch}: the two dividers are not matched: {hi} {shi} {lo} {slo}"
        g2, cm2 = _ina105_tap_response(vals[0], vals[1], hi[0], lo[0], "/2")
        g1, cm1 = _ina105_tap_response(vals[0], vals[1], hi[0], lo[0], "/1")
        assert g2 == pytest.approx(0.500, abs=0.002), f"{ch}: /2 gain is {g2:.4f}, not 0.500 within 0.002"
        assert g1 == pytest.approx(0.931, abs=0.002), f"{ch}: /1 gain is {g1:.4f}, not the stated 0.931"
        for mode, g, cm in (("/2", g2, cm2), ("/1", g1, cm1)):
            assert abs(cm) < abs(g) * 1e-4, (
                f"{ch}: a 1 V AO GND offset gives {cm:.2e} V out in {mode} against a gain of {g:.3f}: "
                f"CMRR {20 * math.log10(abs(g / cm)):.1f} dB, under 80 dB"
            )


def test_line_out_tap_legs_balanced(nodes, values):
    _check_line_out_tap_legs_balanced(nodes, values)


def test_line_out_tap_model_reproduces_the_old_spice_and_the_review():
    """The model itself: the old SPICE's 0.4997 and 0.931 for 1k/1k, and the review's 0.5213,
    0.9947, 47.6 dB and 45.4 dB for the first Task 2 commit (100 ohm in the signal leg only)."""
    g2, _ = _ina105_tap_response(1e3, 1e3, 10e3, 19.6e3, "/2")
    g1, _ = _ina105_tap_response(1e3, 1e3, 10e3, 19.6e3, "/1")
    assert (round(g2, 4), round(g1, 3)) == (0.4997, 0.931)
    g2, cm2 = _ina105_tap_response(100.0, 1e-3, 10e3, 19.6e3, "/2")
    g1, cm1 = _ina105_tap_response(100.0, 1e-3, 10e3, 19.6e3, "/1")
    assert (round(g2, 4), round(g1, 4)) == (0.5213, 0.9947)
    assert round(20 * math.log10(abs(g2 / cm2)), 1) == 47.6 and round(20 * math.log10(abs(g1 / cm1)), 1) == 45.4


def test_line_out_tap_legs_balanced_fires_on_the_first_commits_values(nodes, values):
    """R222 at 100 ohm and R274 and R221/R275 as built: the legs differ."""
    with pytest.raises(AssertionError, match=r"A_MISC2: the legs' source resistances differ"):
        _check_line_out_tap_legs_balanced(nodes, dict(values) | {"R222": "100"})


def test_line_out_tap_legs_balanced_fires_when_the_shield_leg_has_no_resistor(nodes, values):
    """R275 at 0 ohm (a link): the review's 100 / 0 ohm case on MISC3."""
    with pytest.raises(AssertionError, match=r"A_MISC3: the legs' source resistances differ"):
        _check_line_out_tap_legs_balanced(nodes, dict(values) | {"R275": "0"})


def test_line_out_tap_legs_balanced_fires_when_both_legs_are_100_ohm(nodes, values):
    """Balanced but not sized for the dividers: both legs at 100 ohm leaves /2 at 0.521."""
    with pytest.raises(AssertionError, match=r"/2 gain is 0\.52"):
        _check_line_out_tap_legs_balanced(nodes, dict(values) | {"R222": "100", "R274": "100"})


def test_mic_gain_is_unity(nodes, values):
    """Each mic's difference receiver is 2 x R_gnd / (R_in + R_gnd) = 1.000: the + leg's divider
    (DAC through R44/R266, then R47/R269 to AGND) halves the signal and the - leg doubles it. With
    the 11.0k that was sized for the removed 1k series resistor it was 1.048, which puts a +-10 V
    DAC past the NI's +-10 V range."""
    for name, r_in, r_gnd, r_fb, r_m in (("A_MIC", "R44", "R47", "R45", "R46"), ("A_MIC2", "R266", "R269", "R268", "R267")):
        ins = _ohms_of(values[r_in]); gnd = _ohms_of(values[r_gnd])
        fb = _ohms_of(values[_mic_resistor(nodes, f"{name}_DAN", f"{name}_DA")])
        rm = _ohms_of(values[_mic_resistor(nodes, "AGND", f"{name}_DAN")])
        gain = (1 + fb / rm) * gnd / (ins + gnd)
        assert gain == pytest.approx(1.000, abs=1e-3), f"{name}: difference receiver gain {gain:.4f}, not 1.000"


def test_mic_gain_is_unity_fires_on_the_11k(nodes, values):
    with pytest.raises(AssertionError, match=r"A_MIC: difference receiver gain 1\.04"):
        test_mic_gain_is_unity(nodes, dict(values) | {"R47": "11.0k 0.1%"})


# --- the fused +5 V fiber branch (rev B three-sided Task 6, ruling 161) --------------------

FIB_RAIL, FIB_3V3 = "+5V_FIB", "+3V3_FIB"
# Edges a supply current can take at low impedance: fuses, inductors and ferrites, diodes,
# resistors of 100 ohm or less, and a MOSFET's channel. A pull-up is not a power path.
_LOW_Z_OHMS = 100.0


def _pin_nets(nodes) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for net, nl in nodes.items():
        for ref, pin, _pf, _pt in nl:
            out.setdefault(ref, {})[pin] = net
    return out


def _pin_roles(nodes) -> dict[str, dict[str, str]]:
    """{ref: {pin function's name ("D", "VCC", ...): net}}."""
    out: dict[str, dict[str, str]] = {}
    for net, nl in nodes.items():
        for ref, _pin, pf, _pt in nl:
            if pf:
                out.setdefault(ref, {})[pf.rsplit("_", 1)[0]] = net
    return out


def _power_edges(nodes, values) -> dict[str, set[str]]:
    edges = {}
    for ref, nets in _two_terminal_passive_refs(nodes).items():
        if len(nets) != 2 or nets & GROUND_NETS:
            continue
        prefix = re.match(r"[A-Z]+", ref).group(0)
        if prefix in ("F", "L", "FB", "D") or (prefix == "R" and _ohms_of(values[ref]) <= _LOW_Z_OHMS):
            edges[ref] = nets
    edges |= {r: n for r, n in _series_fet_channels(nodes).items() if not n & GROUND_NETS}
    return edges


# The reverse-polarity PFETs (Q9 on +5V_FIB; Q10 on +5V, D3's place since ruling 161 (l)), by
# Value, and their datasheet-params.toml sections. Task 6's fix before review replaced the
# AO3401A, whose body diode does not carry a short until the fuse trips; it stays here so the
# short-circuit check's control can put it back.
PFET_SECTIONS = {"SQD50P04-09L": "sqd50p04", "AO3401A": "ao3401a"}


def _rail_fet(nodes, rail: str = None) -> str:
    rail = rail or FIB_RAIL
    fets = [r for r, nets in _series_fet_channels(nodes).items() if rail in nets]
    assert len(fets) == 1, f"{rail}: {len(fets)} series MOSFETs {fets}, expected one"
    return fets[0]


def _check_fib_branch_isolated_from_plus5v(nodes, values, params) -> dict:
    """+5V_FIB is its own fused branch off the inlet (AMD2 goal 8): J1's P5_RAW -> F6 -> Q9 ->
    +5V_FIB, where Q9 is a PFET (PFET_SECTIONS) with its drain toward the fuse, its source on the
    rail and its gate pulled to DGND (reverse-polarity protection: the body diode's anode is the
    drain). No low-impedance path joins +5V_FIB to +5V except back through P5_RAW, so F4, D3
    and +5V's budget do not carry the fiber branch, and a fault on one rail opens only its own
    fuse."""
    fet = _rail_fet(nodes)
    assert values[fet] in PFET_SECTIONS, f"{fet} ({values[fet]}): no section in PFET_SECTIONS"
    q = params[PFET_SECTIONS[values[fet]]]
    assert q["channel"] == "P", f"{fet} ({values[fet]}): not a P-channel part"
    pins, roles = _pin_nets(nodes), _pin_roles(nodes)
    edges = _power_edges(nodes, values)
    d, s, g = roles[fet]["D"], roles[fet]["S"], roles[fet]["G"]
    assert s == FIB_RAIL, f"{fet}: source on {s}, drain on {d}: reversed, the body diode would conduct a reversed supply"
    fuses = [r for r, nets in edges.items() if r.startswith("F") and d in nets]
    assert len(fuses) == 1, f"{fet}'s drain {d} has fuses {fuses}"
    (fuse,) = fuses
    (inlet,) = edges[fuse] - {d}
    assert any(r == "J1" for r, *_ in nodes[inlet]), f"{fuse} takes its input from {inlet}, not the inlet J1"
    assert inlet == "P5_RAW", f"{fuse} on {inlet}"
    gate_r = [r for r, nets in _two_terminal_passive_refs(nodes).items()
              if r.startswith("R") and nets == {g, "DGND"}]
    assert gate_r, f"{fet}'s gate {g} has no resistor to DGND: the channel never turns on"
    assert set(pins[fet].values()) == {d, s, g}
    # No path from +5V_FIB to +5V that avoids the inlet.
    seen, frontier = {FIB_RAIL}, {FIB_RAIL}
    while frontier:
        nxt = set()
        for _ref, nets in edges.items():
            if nets & frontier:
                nxt |= nets - seen - {inlet}
        seen |= nxt
        frontier = nxt
    assert "+5V" not in seen, f"{FIB_RAIL} reaches +5V without passing the inlet: {sorted(seen)}"
    # And +5V's chain (F4, D3) is not on the branch.
    assert not ({"P5_FUSED", "+5V"} & seen), sorted(seen)
    return {"fuse": fuse, "fet": fet, "gate_r": gate_r[0], "inlet": inlet}


def test_fib_branch_isolated_from_plus5v(nodes, values, params):
    got = _check_fib_branch_isolated_from_plus5v(nodes, values, params)
    assert got == {"fuse": "F6", "fet": "Q9", "gate_r": "R341", "inlet": "P5_RAW"}


def _move_node(nodes, ref, pin, to):
    out = {k: [n for n in v if not (n[0] == ref and n[1] == pin)] for k, v in nodes.items()}
    (node,) = [n for v in nodes.values() for n in v if n[0] == ref and n[1] == pin]
    out.setdefault(to, []).append(node)
    return out


def test_fib_branch_isolated_fires_on_a_tap_after_f4(nodes, values, params):
    """F6 fed from P5_FUSED (F4's output) instead of P5_RAW: F4 then carries both branches."""
    with pytest.raises(AssertionError, match=r"F6 takes its input from P5_FUSED, not the inlet"):
        _check_fib_branch_isolated_from_plus5v(_move_node(nodes, "F6", "1", "P5_FUSED"), values, params)


def test_fib_branch_isolated_fires_on_a_reversed_fet(nodes, values, params):
    """Q9's drain and source swapped: its body diode would pass a reversed supply."""
    pins = _pin_nets(nodes)["Q9"]
    roles = {pf.rsplit("_", 1)[0]: p for v in nodes.values() for r, p, pf, _t in v if r == "Q9"}
    bad = _move_node(_move_node(nodes, "Q9", roles["D"], FIB_RAIL), "Q9", roles["S"], pins[roles["D"]])
    with pytest.raises(AssertionError, match=r"Q9: source on P5_FIB_FUSED"):
        _check_fib_branch_isolated_from_plus5v(bad, values, params)


def test_fib_branch_isolated_fires_on_a_bridge_to_plus5v(nodes, values, params):
    """A 0 ohm link from +5V_FIB to +5V."""
    bad = {k: list(v) for k, v in nodes.items()}
    bad[FIB_RAIL].append(("R9999", "1", "", "passive"))
    bad["+5V"].append(("R9999", "2", "", "passive"))
    with pytest.raises(AssertionError, match=r"\+5V_FIB reaches \+5V without passing the inlet"):
        _check_fib_branch_isolated_from_plus5v(bad, dict(values) | {"R9999": "0"}, params)


# What each IC on the fiber branch draws, (section, typical key, maximum key) per rail; a
# pair [typ, max] under one key is read as such. Every IC with a pin on either rail must be
# here, or the budget fails as incomplete.
FIB_IC_LOADS = {
    ("RP2354A", FIB_3V3): [("rp2350", "i_typ_ma", "i_max_ma"),
                           ("sentinel_gate", "p3v3_fib_added_typ_ma", "p3v3_fib_added_max_ma"),
                           # Task 5b item 3: GPIO0 sourcing HUB_TX into R344 and Data In's RIN
                           ("afbr_1624z", "din_load_typ_ma", "din_load_max_ma")],
    # Task 5b item 3: the AFBR pair, each behind its own 1 uH (the L carries the part's current).
    ("AFBR-1624Z", FIB_3V3): [("afbr_1624z", "icc_typ_ma", "icc_max_ma")],
    ("AFBR-2624Z", FIB_3V3): [("afbr_2624z", "icc_typ_ma", "icc_max_ma")],
    ("DAC81404RHBT", FIB_3V3): [("hub_dac", "iiovdd_max_ma", "iiovdd_max_ma")],
    ("DAC81404RHBT", FIB_RAIL): [("hub_dac", "didd_max_ma", "didd_max_ma")],
    ("PCM1808PW", FIB_3V3): [("audio_adc", "idd_typ_ma", "idd_max_ma")],
    ("PCM1808PW", FIB_RAIL): [("audio_adc", "icc_typ_ma", "icc_max_ma")],
    ("HFBR-2412TZ", FIB_RAIL): [("hfbr_2412tz", "iccl_typ_ma", "iccl_max_ma")],
    ("74HCT123D", FIB_RAIL): [("sentinel_gate", "p5v_fib_added_typ_ma", "p5v_fib_added_max_ma")],
    # Task 5b items 2 and 6: U108, the U78 taps' SN74LVC541A (ICC 10 uA, SCAS298O p.7).
    ("SN74LVC541APW", FIB_3V3): [("sn74lvc541a", "icc_max_ma", "icc_max_ma")],
}
# Each IC's supply range on +5V_FIB: (section, key of [lo, hi]) or a callable of params.
FIB_SUPPLY_RANGES = {
    "HFBR-2412TZ": lambda p: p["hfbr_2412tz"]["vcc_range_v"],
    "HFBR-1414TZ": lambda p: p["hfbr_1414tz"]["supply_v"],
    "DAC81404RHBT": lambda p: p["hub_dac"]["dvdd_v"],
    "PCM1808PW": lambda p: p["audio_adc"]["vcc_v"],
    "74HCT123D": lambda p: [p["sentinel_gate"]["p5v_fib_min_v"], p["sentinel_gate"]["p5v_fib_max_v"]],
    "TPS22918DBVR": lambda p: p["tps22918"]["vin_recop_v"],
    # U79 needs its output's maximum plus its dropout; its input maximum is far over 5.10 V.
    "LD1117S33TR_SOT223": lambda p: [p["st_rx_pullups"]["rail_v"][FIB_3V3][1] + p["ld1117_fib"]["dropout_max_v"],
                                     math.inf],
}


def _ic_figure(params, section, key, which):
    v = params[section][key]
    if isinstance(v, list):
        v = v[0 if which == "typ" else 1]
    return v / 1e6 if key.endswith("_na") else v


def _fib_led_ma(params, r_ohm, v_typ, v_max) -> tuple[float, float]:
    tx, ac = params["hfbr_1414tz"], params["yageo_ac2010"]
    tol = tx["r_tol"] + ac["tcr_ppm_per_c"] * 1e-6 * ac["tcr_span_c"]
    return (v_typ - tx["vf_typ_v"]) / r_ohm * 1e3, (v_max - tx["vf_min_v"]) / (r_ohm * (1 - tol)) * 1e3


def _fib_budget(nodes, values, params, *, fitted: bool = False) -> dict:
    """Every part on +3V3_FIB and +5V_FIB and what it draws, (typ, max) mA, derived from the
    netlist and the parts' own sections; see [plus5v_fib_budget] for the method."""
    b, sup = params["plus5v_fib_budget"], params["external_supply_5v"]
    pins = _pin_nets(nodes)
    two = _two_terminal_passive_refs(nodes)
    # Over the supply's envelope (5.0 V typical, 5.10 V maximum; ruling 161 (l)), not its rating,
    # so the budget and F6's margin hold for any rating inside it.
    v = {FIB_RAIL: (sup["envelope_nom_v"], sup["envelope_v"][1]),
         FIB_3V3: (b["p3v3_fib_typ_v"], params["st_rx_pullups"]["rail_v"][FIB_3V3][1])}
    sources = {FIB_RAIL: set(b["sources"][FIB_RAIL]), FIB_3V3: set(b["sources"][FIB_3V3])}
    inside = b["inside"]
    # Task 5b item 4: the spare fiber positions are DNP and drawn only if fitted (fitted=True).
    spares = set() if fitted else set(params["fiber_spares"]["refs"])
    out = {FIB_3V3: {}, FIB_RAIL: {}}
    for rail in (FIB_3V3, FIB_RAIL):
        v_typ, v_max = v[rail]
        for ref in sorted({r for r, *_ in nodes[rail]}):
            if ref.startswith("C") or ref in sources[rail] or ref in spares:
                continue
            val = values[ref]
            if ref in inside:
                (far,) = two[ref] - {rail}
                # the net itself, or one part beyond it (R308 reaches U90 through D51/D52)
                hop = {far} | {n for x, *_ in nodes[far] if x != ref for n in pins[x].values()
                               if n not in GROUND_NETS and n not in (FIB_RAIL, FIB_3V3)}
                assert any(r == inside[ref] for net in hop for r, *_ in nodes[net]), (
                    f"{ref}: {far} does not reach {inside[ref]}, whose figure is to include it")
                out[rail][ref] = (0.0, 0.0)
            elif ref.startswith("R"):
                (far,) = two[ref] - {rail}
                r_ohm = _ohms_of(val)
                members = nodes[far]
                if any(values.get(r) == "HFBR-1414TZ" for r, *_ in members):
                    out[rail][ref] = _fib_led_ma(params, r_ohm, v_typ, v_max)
                elif (rb := [x for x, nets in two.items() if x != ref and x.startswith("R") and nets == {far, "DGND"}]):
                    dt = params["reward_enable"]["divider_tol"]
                    rt = r_ohm + _ohms_of(values[rb[0]])
                    out[rail][ref] = (v_typ / rt * 1e3, v_max / (rt * (1 - dt)) * 1e3)
                else:   # a pull-up: it draws only while its line is held low
                    mx = v_max / (r_ohm * 0.99) * 1e3
                    rx = any(values.get(r) == "HFBR-2412TZ" for r, *_ in members)
                    out[rail][ref] = (mx / 2 if rx else 0.0, mx)
            elif ref == b["switch"]:   # the reward LED's load switch: its LED, and its IQ
                vout = pins[ref][params["tps22918"]["pins"]["VOUT"]]
                # the LED's resistor: the one on VOUT whose far end reaches the transmitter (Task 5b
                # item 2 adds R343, VOUT's tap to U108, which draws only U108's leakage)
                (rd,) = [r for r, nets in two.items() if vout in nets and r.startswith("R")
                         and any(values.get(x) == "HFBR-1414TZ" for n in nets - {vout} for x, *_ in nodes[n])]
                typ, mx = _fib_led_ma(params, _ohms_of(values[rd]), v_typ, v_max)
                iq = params["tps22918"]["iq_max_ua"] / 1e3
                out[rail][ref] = (typ + iq, mx + iq)
            elif ref == b["regulator"]:   # U79: all of +3V3_FIB, and its IQ
                out[rail][ref] = None
            elif ref.startswith("L"):     # a supply filter's inductor: the ICs on its far node
                (far,) = two[ref] - {rail}
                ics = sorted({x for x, *_ in nodes[far] if x.startswith("U")})
                figs = [f for x in ics for f in (FIB_IC_LOADS.get((values[x], rail)) or [None])]
                assert ics and None not in figs, f"{ref} ({val}) feeds {ics} on {far}: no figure in FIB_IC_LOADS"
                out[rail][ref] = (sum(_ic_figure(params, s, kt, "typ") for s, kt, _ in figs),
                                  sum(_ic_figure(params, s, km, "max") for s, _, km in figs))
            else:
                figs = FIB_IC_LOADS.get((val, rail))
                assert figs, f"{ref} ({val}) on {rail}: no figure in FIB_IC_LOADS, the budget is incomplete"
                out[rail][ref] = (sum(_ic_figure(params, s, kt, "typ") for s, kt, _ in figs),
                                  sum(_ic_figure(params, s, km, "max") for s, _, km in figs))
    t33 = sum(x[0] for x in out[FIB_3V3].values())
    m33 = sum(x[1] for x in out[FIB_3V3].values())
    ld = params["ld1117_fib"]
    out[FIB_RAIL][b["regulator"]] = (t33 + ld["iq_typ_ma"], m33 + ld["iq_max_ma"])
    return {"parts": out,
            "p3v3_fib": (t33, m33),
            "p5v_fib": (sum(x[0] for x in out[FIB_RAIL].values()), sum(x[1] for x in out[FIB_RAIL].values()))}


def _fib_window(params, i_max_ma, *, r1max=False) -> tuple[float, float]:
    """+5V_FIB's window: the supply's minimum less the maximum load through F6 (R_min, or its
    one-hour R_1max after a trip or reflow) and Q9 hot; the top is the supply's maximum."""
    sup, q, f = params["external_supply_5v"], params[params["plus5v_fib_budget"]["fet_section"]], params["polyfuse_1206l110thyr"]
    r = (f["r_1max_ohm"] if r1max else f["r_min_ohm"]) + q["rds_on_max_ohm_vgs_4v5"] * q["rds_hot_factor"]
    return sup["v_v"][0] - i_max_ma / 1e3 * r, sup["v_v"][1]


def _check_fib_fuse_margin(nodes, values, params) -> dict:
    b, sup = params["plus5v_fib_budget"], params["external_supply_5v"]
    got = _fib_budget(nodes, values, params)
    table = {FIB_3V3: b["p3v3_fib_ma"], FIB_RAIL: b["p5v_fib_ma"]}
    for rail, parts in got["parts"].items():
        assert set(parts) == set(table[rail]), (
            f"[plus5v_fib_budget] on {rail}: missing {sorted(set(parts) - set(table[rail]))}, "
            f"stale {sorted(set(table[rail]) - set(parts))}")
        for ref, (typ, mx) in parts.items():
            assert table[rail][ref] == pytest.approx([typ, mx], abs=0.006), (
                f"[plus5v_fib_budget] {rail} {ref} = {table[rail][ref]} but the netlist gives [{typ:.3f}, {mx:.3f}]")
    for key, (typ, mx) in (("p3v3_fib", got["p3v3_fib"]), ("p5v_fib", got["p5v_fib"])):
        assert [b[f"{key}_typ_ma"], b[f"{key}_max_ma"]] == pytest.approx([typ, mx], abs=0.06), (
            f"[plus5v_fib_budget] {key}_max_ma = {b[f'{key}_max_ma']} but the parts sum to {mx:.2f}")
    iso = _check_fib_branch_isolated_from_plus5v(nodes, values, params)
    fuse = iso["fuse"]
    assert PFET_SECTIONS[values[iso["fet"]]] == b["fet_section"], (
        f"[plus5v_fib_budget] fet_section is {b['fet_section']} but {iso['fet']} is {values[iso['fet']]}")
    hold_a = _fuse_hold_at(params, POLYFUSE_PARAMS[values[fuse]], FUSE_AMBIENT_C)
    i_max = got["p5v_fib"][1]
    margin = hold_a * 1e3 / i_max
    assert margin >= b["f6_margin_floor"], (
        f"{fuse} holds {hold_a * 1e3:.0f} mA at {FUSE_AMBIENT_C} C against {i_max:.0f} mA: "
        f"{margin:.2f}x, under the {b['f6_margin_floor']}x floor")
    assert b["f6_margin"] == pytest.approx(margin, abs=0.005)
    # The drop at that current keeps every part on the rail inside its supply range.
    lo, hi = _fib_window(params, i_max)
    assert [round(lo, 3), round(hi, 3)] == sup["plus5v_fib_v"], f"[external_supply_5v] plus5v_fib_v is stale: {lo:.3f}-{hi:.3f}"
    corner = _fib_window(params, i_max, r1max=True)[0]
    assert round(corner, 3) == sup["plus5v_fib_r1max_corner_v"], f"[external_supply_5v] plus5v_fib_r1max_corner_v is stale: {corner:.3f}"
    for ref in sorted({r for r, *_ in nodes[FIB_RAIL]} | {r for r, *_ in nodes.get("RWD_TX_VOUT", [])}):
        val = values[ref]
        if not ref.startswith("U"):
            continue
        rng = FIB_SUPPLY_RANGES.get(val)
        assert rng, f"{ref} ({val}) on {FIB_RAIL}: no supply range in FIB_SUPPLY_RANGES"
        r_lo, r_hi = rng(params)
        assert lo >= r_lo, f"{ref} ({val}): {FIB_RAIL} falls to {lo:.3f} V at {i_max:.0f} mA, under its {r_lo} V minimum"
        assert hi <= r_hi, f"{ref} ({val}): {FIB_RAIL} reaches {hi:.3f} V, over its {r_hi} V maximum"
    # The LEDs, through their resistors, are the transmitters' supply range.
    for r, *_ in nodes[FIB_RAIL]:
        if r.startswith("R") and got["parts"][FIB_RAIL].get(r, (0.0, 0.0))[1] > 50:   # a DNP spare's: absent
            r_lo, r_hi = FIB_SUPPLY_RANGES["HFBR-1414TZ"](params)
            assert r_lo <= lo and hi <= r_hi, f"{r}: the transmitter's window [{r_lo}, {r_hi}] V"
    # The reward stays available: +5V_FIB's minimum over the enable's +5V_FIB trip top, with F6 at
    # its one-hour R_1max (Task 6 fix round 1: a PPTC recovering from a trip or reflow is in
    # service), so at R_min as well.
    trip_hi = params["reward_enable"]["trip_v"][FIB_RAIL][1]
    assert corner > trip_hi, (
        f"{FIB_RAIL} falls to {corner:.3f} V with F6 at its R_1max, under the reward enable's {trip_hi} V trip top: no reward")
    return {"i_max_ma": i_max, "margin": margin, "window": (lo, hi), "budget": got}


def test_fib_fuse_margin(nodes, values, params):
    got = _check_fib_fuse_margin(nodes, values, params)
    assert got["margin"] >= 1.5


def test_fib_fuse_margin_fires_on_a_small_fuse(nodes, values, params):
    """F6 at 1206L050 (0.44 A at 35 C) against about 0.5 A (0.54 A at Task 6's budget, 0.50 A since
    Task 5b item 3 moved the hub transmitter off +5V_FIB)."""
    with pytest.raises(AssertionError, match=r"F6 holds 44\d mA at 35\.0 C against [45]\d\d mA"):
        _check_fib_fuse_margin(nodes, dict(values) | {"F6": "1206L050/15YR"}, params)


def test_fib_fuse_margin_fires_on_an_added_transmitter(nodes, values, params):
    """One more 43 ohm transmitter resistor on +5V_FIB (beside the speaker link's): the table goes stale."""
    bad = {k: list(v) for k, v in nodes.items()}
    bad[FIB_RAIL].append(("R9999", "1", "", "passive"))
    bad["U85_A"].append(("R9999", "2", "", "passive"))
    with pytest.raises(AssertionError, match=r"missing \['R9999'\]"):
        _check_fib_fuse_margin(bad, dict(values) | {"R9999": "43"}, params)


def test_fib_fuse_margin_fires_on_an_unpriced_ic(nodes, values, params):
    bad = {k: list(v) for k, v in nodes.items()}
    bad[FIB_RAIL].append(("U9999", "1", "VCC_1", "power_in"))
    with pytest.raises(AssertionError, match=r"U9999 \(SN74AHCT541PW\) on \+5V_FIB: no figure"):
        _check_fib_fuse_margin(bad, dict(values) | {"U9999": "SN74AHCT541PW"}, params)


def _fib_spares_fitted_figures(nodes, values, params) -> tuple[float, float, float]:
    """+5V_FIB's maximum, F6's margin and the R_1max corner with every spare fiber position fitted."""
    got = _fib_budget(nodes, values, params, fitted=True)
    i_max = got["p5v_fib"][1]
    iso = _check_fib_branch_isolated_from_plus5v(nodes, values, params)
    margin = _fuse_hold_at(params, POLYFUSE_PARAMS[values[iso["fuse"]]], FUSE_AMBIENT_C) * 1e3 / i_max
    return i_max, margin, _fib_window(params, i_max, r1max=True)[0]


def _check_fib_spares_fitted_recorded(nodes, values, params) -> None:
    """Task 5d fix round 1 (the reviewer's finding 3): [fiber_spares]' recorded all-fitted figures,
    checked on their own so a stale figure and a broken floor are told apart."""
    sp = params["fiber_spares"]
    i_max, margin, corner = _fib_spares_fitted_figures(nodes, values, params)
    assert (round(i_max, 2), round(margin, 3), round(corner, 3)) == (
        sp["all_fitted_p5v_fib_max_ma"], sp["all_fitted_f6_margin"], sp["all_fitted_r1max_corner_v"]), (
        f"[fiber_spares] all_fitted_* are stale: {i_max:.2f} mA, {margin:.3f}x, {corner:.3f} V")


def _check_fib_spares_fitted(nodes, values, params) -> dict:
    """Task 5b item 4 (ruling 162 (e)): the spare fiber positions are DNP and out of the budget. If
    every one were fitted: F6 still holds its 1.5x floor (fix round 1, the controller's ruling:
    a spare must be fittable without a re-budget), and +5V_FIB's R_1max corner is still over the
    reward enable's trip top. Since Task 5d fix round 1 (ruling 178 (i)) it holds with U116's DVDD
    on +5V: 1.509x."""
    b = params["plus5v_fib_budget"]
    i_max, margin, corner = _fib_spares_fitted_figures(nodes, values, params)
    assert margin >= b["f6_margin_floor"], (
        f"every spare fitted: {i_max:.1f} mA, F6 at {margin:.3f}x, under its {b['f6_margin_floor']}x floor")
    trip_hi = params["reward_enable"]["trip_v"][FIB_RAIL][1]
    assert corner > trip_hi, f"every spare fitted: {FIB_RAIL} falls to {corner:.3f} V, under the {trip_hi} V trip top"
    return {"margin": margin, "corner": corner}


def test_fib_spares_fitted(nodes, values, params):
    got = _check_fib_spares_fitted(nodes, values, params)
    assert got["margin"] >= 1.5


def test_fib_spares_fitted_recorded(nodes, values, params):
    _check_fib_spares_fitted_recorded(nodes, values, params)


def test_fib_spares_fitted_fires_on_the_reward_drive(nodes, values, params):
    """The spare ST transmitter at the reward-class 43 ohm (Task 5b item 4): 662.47 mA fitted, F6 1.457x
    (670.91 mA, 1.438x in Task 5d; 662.91 mA, 1.456x since its fix round 1 moved U116's DVDD to +5V)."""
    with pytest.raises(AssertionError, match=r"every spare fitted: 662\.9 mA, F6 at 1\.456x, under its 1\.5x floor"):
        _check_fib_spares_fitted(nodes, dict(values) | {"R346": "43"}, params)


def test_fib_spares_fitted_fires_on_u116_dvdd_back_on_fib(nodes, values, params):
    """Control for ruling 178 (i): U116's DVDD back on +5V_FIB (Task 5d as committed, 6d0ea7c) puts
    its 8 mA through F6: 647.59 mA with every spare fitted, 1.490x, under the floor."""
    bad = {k: list(v) for k, v in nodes.items()}
    bad["+5V"] = [n for n in bad["+5V"] if not (n[0] == "U116" and n[1] == "30")]
    bad[FIB_RAIL] = bad[FIB_RAIL] + [n for n in nodes["+5V"] if n[0] == "U116" and n[1] == "30"]
    with pytest.raises(AssertionError, match=r"every spare fitted: 647\.6 mA, F6 at 1\.490x, under its 1\.5x floor"):
        _check_fib_spares_fitted(bad, values, params)


def test_fib_spares_fitted_fires_on_a_stale_figure(nodes, values, params):
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["fiber_spares"]["all_fitted_f6_margin"] = 1.6
    with pytest.raises(AssertionError, match=r"all_fitted_\* are stale: \d+\.\d\d mA, 1\.\d\d\dx"):
        _check_fib_spares_fitted_recorded(nodes, values, bad)


def test_fib_budget_leaves_the_spares_out(nodes, values, params):
    """Control: with the spares counted, the fitted table goes stale (missing U114 and the rest)."""
    got = _fib_budget(nodes, values, params, fitted=True)
    assert {"L5", "L6", "R348"} <= set(got["parts"][FIB_3V3]) and {"R346", "U114"} <= set(got["parts"][FIB_RAIL])
    assert not set(params["fiber_spares"]["refs"]) & set(params["plus5v_fib_budget"]["p5v_fib_ma"])


def test_fib_fuse_margin_fires_on_a_low_supply(nodes, values, params):
    """The supply's minimum at 4.83 V (4.90 V less 70 mV of harness): with F6 at its R_1max +5V_FIB
    falls to about 4.71 V (4.708 V at Task 5b item 3's budget), under the enable's 4.717 V (fix round 1;
    4.93 V against 4.902 V before (m)). At Task 6's budget 4.84 V was enough (4.705 V); item 3 took the
    hub transmitter off +5V_FIB, and at 4.84 V the corner is 4.718 V. The match allows 4.70-4.716."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["external_supply_5v"]["v_v"] = [4.83, 5.10]
    i_max = params["plus5v_fib_budget"]["p5v_fib_max_ma"]
    lo = _fib_window(bad, i_max)[0]
    bad["external_supply_5v"]["plus5v_fib_v"] = [round(lo, 3), 5.1]
    bad["external_supply_5v"]["plus5v_fib_r1max_corner_v"] = round(_fib_window(bad, i_max, r1max=True)[0], 3)
    with pytest.raises(AssertionError, match=r"\+5V_FIB falls to 4\.(70\d|71[0-6]) V with F6 at its R_1max, under the reward enable's 4\.717 V trip top"):
        _check_fib_fuse_margin(nodes, values, bad)


def _check_supply_current_limit(nodes, values, params) -> dict:
    """Ruling 161 (m), Task 6 concern 7, fix round 1: the supply's current limit is a foldback or
    hiccup type whose average current into a short is at most the PFETs' steady body-diode figure
    ([sqd50p04] steady_short_max_a, for Q9 and Q10 alike), with its knee at or under the M12
    contact's rating. A constant-current limit is not allowed: under the sum of the trip currents of
    the fuses on P5_RAW (F4 and F6, from the netlist) it would hold a short in a body diode, and at
    or over it, it passes the contact's rating, for which no short-time figure is on file. The
    supply's current rating is at least 1.25 times both branches' maxima [engineering judgment],
    and the two ambients are the ones the checks use."""
    sup, m12 = params["external_supply_5v"], params["m12_inlet"]
    fet = params[params["plus5v_fib_budget"]["fet_section"]]
    fuses = {r: f for r, f in _fuses(nodes, values).items() if "P5_RAW" in f["nets"]}
    assert len(fuses) == 2, f"P5_RAW's fuses: {sorted(fuses)}"
    i_trip = sum(params[f["section"]]["i_trip_a"] for f in fuses.values())
    assert set(sup["current_limit_types"]) <= {"foldback", "hiccup"}, (
        f"[external_supply_5v] current_limit_types {sup['current_limit_types']}: a constant-current limit "
        f"under {' + '.join(sorted(fuses))}'s {i_trip:.1f} A trip holds a short, over it passes J1's "
        f"{m12['rated_current_a']} A contact")
    # Task 5b item 0 (the controller's ruling after the Task 6 re-review): the average into a short
    # sits short_avg_margin_floor (1.5) times under the PFETs' steady figure, not at it.
    assert sup["short_avg_max_a"] * sup["short_avg_margin_floor"] <= fet["steady_short_max_a"] + 1e-9, (
        f"a short averages up to {sup['short_avg_max_a']} A, under {sup['short_avg_margin_floor']}x margin "
        f"to the PFETs' {fet['steady_short_max_a']} A steady figure")
    assert sup["short_avg_margin_floor"] >= 1.5
    assert sup["current_limit_knee_max_a"] <= m12["rated_current_a"], (
        f"the limit's knee, {sup['current_limit_knee_max_a']} A, over J1's {m12['rated_current_a']} A contact")
    load = (params["plus5v_budget"]["rail_max_ma"] + params["plus5v_fib_budget"]["p5v_fib_max_ma"]) / 1e3
    assert sup["i_min_a"] >= 1.25 * load, f"the supply's {sup['i_min_a']} A is under 1.25 x {load:.3f} A"
    assert sup["fuse_hold_ambient_c"] == FUSE_AMBIENT_C
    assert sup["fet_short_ambient_c"] == params["plus5v_fib_budget"]["short_ambient_c"]
    return {"fuses": sorted(fuses), "i_trip_a": i_trip, "load_a": load}


def test_supply_current_limit(nodes, values, params):
    got = _check_supply_current_limit(nodes, values, params)
    assert got["fuses"] == ["F4", "F6"] and got["i_trip_a"] == pytest.approx(4.4)


def test_supply_current_limit_fires_on_a_constant_current_limit(nodes, values, params):
    """A 4.4 A constant-current limit, the option dropped in fix round 1."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["external_supply_5v"]["current_limit_types"] = ["foldback", "hiccup", "constant-current"]
    with pytest.raises(AssertionError, match=r"under F4 \+ F6's 4\.4 A trip holds a short, over it passes J1's 4\.0 A contact"):
        _check_supply_current_limit(nodes, values, bad)


def test_supply_current_limit_fires_on_a_stiff_foldback(nodes, values, params):
    """A foldback that still averages 2.0 A into a short: over the PFETs' 1.2 A."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["external_supply_5v"]["short_avg_max_a"] = 2.0
    with pytest.raises(AssertionError, match=r"averages up to 2\.0 A, under 1\.5x margin to the PFETs' 1\.2 A"):
        _check_supply_current_limit(nodes, values, bad)


def test_supply_current_limit_fires_on_task_6s_1_2_a_average(nodes, values, params):
    """Task 6's 1.2 A average: equal to the PFETs' steady figure, 1.0x (the re-review's minor (iii))."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["external_supply_5v"]["short_avg_max_a"] = 1.2
    with pytest.raises(AssertionError, match=r"averages up to 1\.2 A, under 1\.5x margin"):
        _check_supply_current_limit(nodes, values, bad)


def test_supply_current_limit_fires_on_a_1_2_a_supply(nodes, values, params):
    """The rating's earlier 1.2 A: only 3 % over the board's 1.163 A at Task 6 (the load moves with
    Task 5b; the match allows any 1.0-1.2 A load)."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["external_supply_5v"]["i_min_a"] = 1.2
    with pytest.raises(AssertionError, match=r"the supply's 1\.2 A is under 1\.25 x 1\.[01]\d\d A"):
        _check_supply_current_limit(nodes, values, bad)


def _check_m12_contact_current(nodes, values, params) -> dict:
    """J1 (the M12 inlet's five-way header): its pins against [m12_inlet] pin_map, and each
    contact's current against rated_current_a over contact_margin_floor. The +5 V contact
    carries both +5 V branches; the ground contacts are taken as if one carried every return."""
    m = params["m12_inlet"]
    pins = _pin_nets(nodes)["J1"]
    assert pins == m["pin_map"], f"J1's pins {pins} differ from [m12_inlet] pin_map {m['pin_map']}"
    assert len(pins) == m["positions"]
    p5 = params["plus5v_budget"]["rail_max_ma"] + params["plus5v_fib_budget"]["p5v_fib_max_ma"]
    p12 = params["pm12v_budget"]["p12_max_ma"] + RAIL_LOAD_MA["FAN_12V"][1]
    n12 = params["pm12v_budget"]["n12_max_ma"]
    per_net = {"P5_RAW": p5, "P12_RAW": p12, "N12_RAW": n12, "AGND": p5 + p12 + n12}
    limit = m["rated_current_a"] * 1e3 / m["contact_margin_floor"]
    over = {pin: (net, round(per_net[net])) for pin, net in pins.items() if per_net[net] > limit}
    assert not over, f"J1 contacts over {limit:.0f} mA ([m12_inlet] {m['rated_current_a']} A / {m['contact_margin_floor']}): {over}"
    assert m["p5_contact_ma"] == pytest.approx(p5, abs=0.06)
    return per_net


def test_m12_contact_current(nodes, values, params):
    got = _check_m12_contact_current(nodes, values, params)
    assert got["P5_RAW"] < params["m12_inlet"]["rated_current_a"] * 1e3


def test_m12_contact_current_fires_on_a_small_contact(nodes, values, params):
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["m12_inlet"]["rated_current_a"] = 1.5
    with pytest.raises(AssertionError, match=r"J1 contacts over 1000 mA .*'3': \('P5_RAW', 1[01]\d\d\)"):
        _check_m12_contact_current(nodes, values, bad)


def test_m12_contact_current_fires_on_a_moved_pin(nodes, values, params):
    """+5 V on pin 5, the centre contact, where the brick's cable has a ground."""
    bad = _move_node(_move_node(nodes, "J1", "3", "AGND"), "J1", "5", "P5_RAW")
    with pytest.raises(AssertionError, match=r"J1's pins .* differ from \[m12_inlet\] pin_map"):
        _check_m12_contact_current(bad, values, params)


def _check_plus5v_budget(nodes, values, params) -> dict:
    """+5V's window at the external supply's rating, after ruling 161 (l) (the user's decision of
    2026-12-19): Q10, a PFET, replaced D3, so +5V arrives through F4 and Q10 at a few tens of mV,
    not D3's 0.38-0.45 V. Until then this was test_plus5v_budget_unchanged, which held ruling
    161 (a)'s interim 5.075 V +-25 mV to [plus5v_budget] as derived with D3. What changed: the
    LED figures, R179 and the 25 sunk LEDs' resistors, the rail's maximum and F4's margin are
    re-derived (test_plus5v_budget_led_figures), over the same 5.0 V +-2 % envelope
    (SUPPLY_TOL); the rating (5.0 V +-1 % under (l), +-2 %, the envelope itself, since (m)) must lie
    inside that envelope, and +5V must clear the
    AHCT parts' minimum and the reward enable's trip top at its minimum, the AHCT maximum at
    its maximum, and the trip top at F4's R_1max too."""
    sup, b = params["external_supply_5v"], params["plus5v_budget"]
    lo5, hi5 = 5.0 * (1 - SUPPLY_TOL), 5.0 * (1 + SUPPLY_TOL)
    assert sup["envelope_v"] == pytest.approx([lo5, hi5]) and sup["envelope_nom_v"] == 5.0, (
        f"[external_supply_5v] envelope_v {sup['envelope_v']} is not 5.0 V +-{SUPPLY_TOL:.0%}, the LED analysis's")
    assert lo5 - 1e-9 <= sup["v_v"][0] and sup["v_v"][1] <= hi5 + 1e-9, (
        f"the supply {sup['v_v']} V leaves the 5.0 V +-{SUPPLY_TOL:.0%} envelope [plus5v_budget] was derived over")
    assert sup["v_v"][0] == pytest.approx(sup["v_nom_v"] - sup["tol_v"]) and sup["v_v"][1] == pytest.approx(sup["v_nom_v"] + sup["tol_v"])
    # F6's branch is not on +5V: the rail's load is the one [plus5v_budget] priced.
    assert RAIL_LOAD_MA["+5V"] == (b["rail_typ_ma"], b["rail_max_ma"])
    parts = _supply_series_parts(nodes, values, "+5V")
    assert not any(values.get(r) == "SS14" for r in parts), f"+5V's path {sorted(parts)} has an SS14 again"
    assert any(values.get(r) in PFET_SECTIONS for r in parts), f"+5V's path {sorted(parts)} has no PFET"
    _drop_typ, drop_max = _rail_series_drop_v(params, nodes, values)["+5V"]
    lo, hi = sup["v_v"][0] - drop_max, sup["v_v"][1]   # a light load drops nothing
    assert [round(lo, 3), round(hi, 3)] == sup["plus5v_v"], f"[external_supply_5v] plus5v_v is stale: {lo:.3f}-{hi:.3f}"
    ahct = params["sn74ahct541"]
    assert lo >= ahct["vcc_min_v"], f"+5V falls to {lo:.3f} V, under the AHCT parts' {ahct['vcc_min_v']} V"
    assert hi <= ahct["vcc_max_v"], f"+5V reaches {hi:.3f} V, over the AHCT parts' {ahct['vcc_max_v']} V"
    trip_hi = params["reward_enable"]["trip_v"]["+5V"][1]
    assert lo > trip_hi, f"+5V falls to {lo:.3f} V, under the reward enable's {trip_hi} V trip top: no reward"
    # F4 at its one-hour R_1max (reported in [external_supply_5v]; since Q10 it clears the trip).
    fuse = next(r for r in parts if values.get(r) in POLYFUSE_PARAMS)
    q = params[PFET_SECTIONS[values[next(r for r in parts if values.get(r) in PFET_SECTIONS)]]]
    r1 = params[POLYFUSE_PARAMS[values[fuse]]]["r_1max_ohm"] + q["rds_on_max_ohm_vgs_4v5"] * q["rds_hot_factor"]
    corner = sup["v_v"][0] - b["rail_max_a"] * r1
    assert round(corner, 3) == sup["plus5v_r1max_corner_v"], f"[external_supply_5v] plus5v_r1max_corner_v is stale: {corner:.3f}"
    assert corner > trip_hi, f"+5V at {fuse}'s R_1max falls to {corner:.3f} V, under the enable's {trip_hi} V"
    # Task 5d fix round 1 (ruling 178 (i)): a DAC81404's DVDD on +5V stays inside its recommended
    # range at the rail's top and at F4's R_1max corner.
    d_lo, d_hi = params["hub_dac"]["dvdd_v"]
    for ref in sorted({r for r, *_ in nodes["+5V"] if values.get(r) == "DAC81404RHBT"}):
        assert d_lo <= corner and hi <= d_hi, (
            f"{ref} DVDD on +5V: {corner:.3f}-{hi:.3f} V leaves its {d_lo}-{d_hi} V range")
    return {"plus5v_v": (lo, hi), "r1max_corner": corner}


def test_plus5v_budget_rederived_for_q10(nodes, values, params):
    _check_plus5v_budget(nodes, values, params)


def test_plus5v_budget_fires_on_a_higher_supply(nodes, values, params):
    """A 5.2 V +-1 % supply: outside the +-2 % envelope the LED figures were derived over."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["external_supply_5v"] |= {"v_nom_v": 5.2, "tol_v": 0.052, "v_v": [5.148, 5.252]}
    with pytest.raises(AssertionError, match=r"leaves the 5\.0 V \+-2% envelope"):
        _check_plus5v_budget(nodes, values, bad)


def test_plus5v_budget_fires_on_d3_back(nodes, values, params):
    """D3's SS14 back in Q10's place: +5V's path has an SS14 again."""
    with pytest.raises(AssertionError, match=r"\+5V's path \['F4', 'Q10'\] has an SS14 again"):
        _check_plus5v_budget(nodes, dict(values) | {"Q10": "SS14"}, params)


def test_plus5v_budget_fires_on_a_dac_dvdd_out_of_range(nodes, values, params):
    """Control: with DVDD's recommended minimum at 4.8 V, U116 on +5V's 4.746 V corner fails."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["hub_dac"]["dvdd_v"] = [4.8, 5.5]
    with pytest.raises(AssertionError, match=r"U116 DVDD on \+5V: 4\.746-5\.100 V leaves its 4\.8-5\.5 V range"):
        _check_plus5v_budget(nodes, values, bad)


def test_plus5v_budget_fires_on_a_lossy_pfet(nodes, values, params):
    """Q10 at 0.5 ohm hot, about D3's drop: +5V falls to 4.306 V (4.313 V before Task 5h, 4.316 V before Task 5g, 4.324 V before Task 5d fix round 1
    moved U116's DVDD onto +5V), under the AHCT minimum."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["sqd50p04"] |= {"rds_on_max_ohm_vgs_4v5": 0.5, "rds_hot_factor": 1.81}
    lo = bad["external_supply_5v"]["v_v"][0] - _rail_series_drop_v(bad, nodes, values)["+5V"][1]
    bad["external_supply_5v"]["plus5v_v"] = [round(lo, 3), bad["external_supply_5v"]["v_v"][1]]
    with pytest.raises(AssertionError, match=r"\+5V falls to 4\.306 V, under the AHCT parts' 4\.5 V"):
        _check_plus5v_budget(nodes, values, bad)


def _supply_pin(nodes, ref: str) -> str:
    """The highest-numbered pin: VCC or VDD on every 14- and 16-pin logic part of this board."""
    return str(max(int(p) for nl in nodes.values() for r, p, *_ in nl if r == ref))


def _check_plus5v_budget_led_figures(nodes, values, params) -> dict:
    """[plus5v_budget], re-derived from the netlist after Q10 replaced D3 (ruling 161 (l)): every
    +5V LED's worst and best current (check 15's and 16's bounds, at the rail's own maximum, to
    which the series drop is iterated), their sum and typical sum, the rail's totals, F4's margin,
    and R179's and the sunk LEDs' windows (8 mA floor to the 15 mA absolute maximum)."""
    b, acsl, drv = params["plus5v_budget"], params["acsl_6xx0"], params["sn74ahct541"]
    two = _two_terminal_passive_refs(nodes)
    brs = [x for x in _led_branches(nodes, values, two) if x["rail"] == "+5V"]
    sink = [x for x in brs if x.get("mode") != "source"]
    src = [x for x in brs if x.get("mode") == "source"]
    assert (len(sink), len(src)) == (b["led_sink_count"], b["led_source_count"]), (
        f"+5V LEDs: {len(sink)} sunk, {len(src)} sourced; [plus5v_budget] counts {b['led_sink_count']}, {b['led_source_count']}")
    drops = _rail_series_drop_v(params, nodes, values)
    dt, dm = drops["+5V"]
    bounds = {x["r_ref"]: _led_current_bounds_ma(x, params, drops) for x in brs}
    led_max = sum(h for _l, h in bounds.values())
    v_drv = {"sink": drv["v_ol_max_v"], "source": drv["v_oh_test_vcc_v"] - drv["v_oh_min_v"]}
    hi_ceiling = 5.0 * (1 + SUPPLY_TOL) - dt - acsl["v_f_min_v"]
    r_lo = hi_ceiling / (acsl["i_f_abs_max_ma"] / 1e3 * (1 - R_LED_TOL))
    floor = acsl["i_fh_recommended_min_ma"] / 1e3 * (1 + R_LED_TOL)
    base = 5.0 * (1 - SUPPLY_TOL) - dm - acsl["v_f_max_v"]
    windows = {"source": [r_lo, (base - v_drv["source"]) / floor], "sink": [r_lo, (base - v_drv["sink"]) / floor]}
    assert b["r179_window_ohm"] == pytest.approx(windows["source"], abs=0.06), f"R179's window is {windows['source']}"
    assert b["sink_window_ohm"] == pytest.approx(windows["sink"], abs=0.06), f"the sunk LEDs' window is {windows['sink']}"
    for x in brs:
        lo_w, hi_w = windows["source" if x in src else "sink"]
        r = x.get("total_ohms", x["ohms"])
        assert lo_w <= r <= hi_w, f"{x['r_ref']} ({r:g} R) is outside its window {lo_w:.1f}-{hi_w:.1f} R"
    led_typ = sum((5.0 - dt - acsl["v_f_typ_v"] - v_drv["source" if x in src else "sink"])
                  / x.get("total_ohms", x["ohms"]) * 1e3 for x in brs)
    # The logic share at +5V's 5.10 V top (Task 6 fix round 1): rev A's 155 mA bound was taken at
    # D3's 4.724 V top; every non-optocoupler resistor on +5V, taken as if its far end were at
    # DGND (a pull-up with its line low, a divider, D42's 680 R), at -1 %, draws more by
    # (5.10 - 4.724) / R. The ICs' supply currents do not rise with VCC in their tables, and the
    # TMA-0505S's input current falls as its input rises, so they stay at rev A's bound.
    acsl_nets = {n for n, nl in nodes.items() if any(values.get(x, "").startswith("ACSL") for x, *_ in nl)}
    res = [r for r, *_ in nodes["+5V"] if r.startswith("R") and not (two[r] - {"+5V"}) & acsl_nets]
    g = sum(1 / (_ohms_of(values[r]) * (1 - R_LED_TOL)) for r in res)
    logic = b["logic_max_rev_a_ma"] + (b["logic_top_v"] - b["logic_rev_a_top_v"]) * g * 1e3
    assert b["logic_max_ma"] == pytest.approx(logic, abs=0.06), (
        f"[plus5v_budget] logic_max_ma {b['logic_max_ma']}: rev A's {b['logic_max_rev_a_ma']} mA plus {len(res)} "
        f"resistive loads at {b['logic_top_v']} V give {logic:.2f}")
    # Task 5d fix round 1 (ruling 178 (i)): a DAC81404's DVDD moved off +5V_FIB onto +5V (U116), at
    # [hub_dac] didd_max_ma each, typical = maximum as on +5V_FIB ([engineering judgment], ruling 159 (c)).
    dacs = sorted({r for r, *_ in nodes["+5V"] if values.get(r) == "DAC81404RHBT"})
    dvdd = len(dacs) * params["hub_dac"]["didd_max_ma"]
    assert b["dac_dvdd_refs"] == dacs and b["dac_dvdd_ma"] == pytest.approx([dvdd, dvdd], abs=0.006), (
        f"[plus5v_budget] dac_dvdd_*: the netlist has {dacs} on +5V, {dvdd:.1f} mA")
    # Task 5g (ruling 192): the dose sequencer, from its parts: each new IC's ICC maximum, each buffer
    # input at 3.3 V (the witness on U10, and U72 since Task 5h, delta ICC), and each CD4541B's oscillator node taken as if it stood
    # at the far rail all the time. Its pull-ups are among the resistors above. Typical = maximum.
    rs = params["reward_sequencer"]
    seq = sum(rs["icc_max_ma"][values[r]] for r, p, *_ in nodes["+5V"]
              if values.get(r) in rs["icc_max_ma"] and _supply_pin(nodes, r) == p)
    seq += sum(rs["delta_icc_ma"] for r, *_ in nodes["RWD_WIT_CLAMP"] if values.get(r) == "SN74AHCT541PW")
    seq += sum(b["logic_top_v"] * 1e3 / (_ohms_of(values[r]) * (1 - R_LED_TOL))
               for n in ("LIT_OSC", "STEP_OSC", "DARK_OSC") for r, *_ in nodes[n] if r.startswith("R"))
    # Task 5h (ruling 193): the two buttons' commons rest on ground, all the time, so their pull-ups' whole current
    # counts (rev A's bound has no such load; the logic share above takes part of it a second time). And each new pull-down as if
    # its net stood at the rail, but an alarm line's through its sources' resistors, all high: more cannot flow.
    commons = [r for n in ("RWD_BTN_COM", "RWD_REM_COM") for r, *_ in nodes[n] if r.startswith("R") and "+5V" in two[r]]
    downs = sorted(r for r in rs["pulldown_refs"] if "DGND" in two[r])
    assert len(commons) == 2 and downs == sorted(rs["pulldown_refs"]), f"the button's pull-ups {commons}, the pull-downs {downs}"
    alarms = set(params["mcu_status_inputs"]["alarm_gpio"].values())

    def path_ohms(ref: str) -> float:
        (net,) = two[ref] - ({"+5V"} if ref in commons else {"DGND"})
        ups = [_ohms_of(values[r]) for r, *_ in nodes[net] if net in alarms and r.startswith("R") and r != ref]
        return _ohms_of(values[ref]) + (1 / sum(1 / u for u in ups) if ups else 0.0)
    seq += sum(b["logic_top_v"] * 1e3 / (path_ohms(r) * (1 - R_LED_TOL)) for r in [*commons, *downs])
    assert b["sequencer_ma"] == pytest.approx(seq, abs=0.006), (
        f"[plus5v_budget] sequencer_ma {b['sequencer_ma']}: the netlist's parts give {seq:.3f} mA")
    rail_max = led_max + b["logic_max_ma"] + b["tmr_input_max_ma"] + b["dac_dvdd_ma"][1] + seq
    rail_typ = led_typ + b["logic_typ_ma"] + b["tmr_input_typ_ma"] + b["dac_dvdd_ma"][0] + seq
    assert b["rail_max_a"] == pytest.approx(rail_max / 1e3, abs=6e-4), (
        f"[plus5v_budget] rail_max_a {b['rail_max_a']}: the drop is evaluated at {rail_max / 1e3:.4f} A")
    each = sorted({round(h, 2) for _l, h in bounds.values()})
    assert b["led_max_ma_each"] == each, f"[plus5v_budget] led_max_ma_each is stale: {each}"
    for key, got in (("led_max_ma", led_max), ("led_typ_ma", led_typ), ("rail_max_ma", rail_max), ("rail_typ_ma", rail_typ)):
        assert b[key] == pytest.approx(got, abs=0.06), f"[plus5v_budget] {key} = {b[key]} but the netlist gives {got:.2f}"
    assert b["f4_margin"] == pytest.approx(b["f4_hold_35c_a"] * 1e3 / rail_max, abs=5e-3)
    (r179,) = src
    assert r179["r_ref"] == "R179"
    assert b["r179_worst_ma"] == pytest.approx(bounds["R179"][0], abs=0.006)
    return {"bounds": bounds, "rail_max_ma": rail_max, "windows": windows}


def test_plus5v_budget_led_figures(nodes, values, params):
    got = _check_plus5v_budget_led_figures(nodes, values, params)
    assert all(8.0 <= lo and hi <= 15.0 for lo, hi in got["bounds"].values())


def test_plus5v_budget_led_figures_fire_on_the_d3_era_resistor(nodes, values, params):
    """R179 back at 237 R, D3's value: 16.3 mA best case, outside the 257.1-291.2 R window
    (291.3 R before Task 5h, 291.4 R before Task 5d fix round 1 put U116's 8 mA on +5V)."""
    with pytest.raises(AssertionError, match=r"R179 \(237 R\) is outside its window 257\.1-291\.2 R"):
        _check_plus5v_budget_led_figures(nodes, dict(values) | {"R179": "237"}, params)


def test_plus5v_budget_logic_share_fires_on_a_stiffer_pullup(nodes, values, params):
    """R380 (the panel button's 2.2k pull-up on +5V) at 100 R: 51.5 mA at 5.10 V, the logic share stale."""
    with pytest.raises(AssertionError, match=r"logic_max_ma 156\.6: rev A's 155\.0 mA plus \d+ resistive loads at 5\.1 V give 160\.\d\d"):
        _check_plus5v_budget_led_figures(nodes, dict(values) | {"R380": "100"}, params)


def test_plus5v_budget_fires_on_an_unpriced_sequencer_part(nodes, values, params):
    """Control: a third CD4541B on +5V, not in sequencer_ma."""
    extra = dict(nodes) | {"+5V": [*nodes["+5V"], ("U999", "14", "V_{DD}_14", "power_in")]}
    with pytest.raises(AssertionError, match=r"sequencer_ma 10\.48: the netlist's parts give 10\.62\d mA"):
        _check_plus5v_budget_led_figures(extra, dict(values) | {"U999": "CD4541BM96"}, params)


def test_plus5v_budget_counts_an_alarm_line_through_its_divider(nodes, values, params):
    """Control (Task 5h step 3, fix round 1): R391 at 1k passes 0.90 mA into R392, where 100k and the 200k beside it pass 0.07."""
    with pytest.raises(AssertionError, match=r"sequencer_ma 10\.48: the netlist's parts give 11\.\d\d\d mA"):
        _check_plus5v_budget_led_figures(nodes, dict(values) | {"R391": "1k"}, params)


def test_plus5v_budget_led_figures_fire_on_a_stale_rail(nodes, values, params):
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["plus5v_budget"]["rail_max_ma"] = 642.2
    with pytest.raises(AssertionError, match=r"rail_max_ma = 642\.2 but the netlist gives 629\.40"):
        _check_plus5v_budget_led_figures(nodes, values, bad)


def _check_pm12v_includes_the_dacs(nodes, values, params) -> None:
    """Every DAC81404 on the board takes AVDD from +12V and AVSS from -12V, so the count
    _pm12v_loads makes on each rail is the board's count (Task 6: the DACs' analog supplies
    are in the budget, not beside it)."""
    roles = _pin_roles(nodes)
    dacs = sorted(r for r, v in values.items() if v == "DAC81404RHBT")
    assert dacs, "no DAC81404 on the board: this check would pass vacuously"
    for r in dacs:
        assert roles[r].get("AVDD") == "+12V" and roles[r].get("AVSS") == "-12V", (
            f"{r}: AVDD on {roles[r].get('AVDD')}, AVSS on {roles[r].get('AVSS')}: outside [pm12v_budget]")


def test_pm12v_budget_includes_the_dacs(nodes, values, params):
    _check_pm12v_includes_the_dacs(nodes, values, params)
    _check_pm12v_budget_within_fuses(nodes, values, params)


def test_pm12v_budget_includes_the_dacs_fires_on_a_dac_off_the_rail(nodes, values, params):
    (avdd,) = [p for v in nodes.values() for r, p, pf, _t in v if r == "U80" and pf.startswith("AVDD")][:1]
    with pytest.raises(AssertionError, match=r"U80: AVDD on \+15V"):
        _check_pm12v_includes_the_dacs(_move_node(nodes, "U80", avdd, "+15V"), values, params)


def _check_fiber_branch_off_does_not_load_i2c(nodes, values, params) -> dict:
    """With the fiber branch off (+5V_FIB and +3V3_FIB at 0 V) the board's I2C bus stays up:
    every part on I2C_SCL or I2C_SDA powered from a fiber rail is the RP2350, on fail-safe (FT)
    pads, which draw at most i_in_leak_max_ua below ft_unpowered_max_v with IOVDD at 0 V
    ([rp2350], datasheet p.1331-1332 and Table 1683). So the bus's pull-ups must sit on a rail
    whose maximum is under that voltage, and the high level they make holds."""
    rp, pu = params["rp2350"], params["st_rx_pullups"]["rail_v"]
    roles, pins = _pin_roles(nodes), _pin_nets(nodes)
    fib_parts = {r for r, *_ in nodes[FIB_3V3]} | {r for r, *_ in nodes[FIB_RAIL]}
    got = {}
    for net in ("I2C_SCL", "I2C_SDA"):
        leak_ua = 0.0
        pullups = []
        for ref, pin, pf, _t in nodes[net]:
            if ref.startswith("R"):
                (rail,) = _two_terminal_passive_refs(nodes)[ref] - {net}
                pullups.append((ref, rail))
                continue
            if ref not in fib_parts:
                continue
            assert values[ref] == "RP2354A", f"{net}: {ref} ({values[ref]}) is powered from the fiber branch"
            gpio = int(re.match(r"GPIO(\d+)", pf).group(1))
            assert gpio <= rp["ft_gpio_max"], f"{net}: {ref} GPIO{gpio} is not a fail-safe pad"
            leak_ua += rp["i_in_leak_max_ua"]
        assert pullups, f"{net}: no pull-up"
        for ref, rail in pullups:
            assert rail in pu, f"{net}: {ref} pulls up to {rail}, whose window is not known"
            assert pu[rail][1] < rp["ft_unpowered_max_v"], (
                f"{net}: {ref} pulls up to {rail}, up to {pu[rail][1]} V, over the unpowered pad's {rp['ft_unpowered_max_v']} V")
        r_par = 1 / sum(1 / (_ohms_of(values[r]) * 1.01) for r, _ in pullups)
        drop_mv = leak_ua * 1e-3 * r_par
        lim = params["plus5v_fib_budget"]["i2c_leak_drop_max_mv"]
        assert drop_mv <= lim, f"{net}: the unpowered pads pull the high level down {drop_mv:.1f} mV, over {lim} mV"
        got[net] = drop_mv
    return got


def test_fiber_branch_off_does_not_load_i2c(nodes, values, params):
    _check_fiber_branch_off_does_not_load_i2c(nodes, values, params)


def test_fiber_branch_off_fires_on_a_pullup_to_plus5v(nodes, values, params):
    bad = _move_node(nodes, "R188", "1", "+5V")
    with pytest.raises(AssertionError, match=r"I2C_SCL: R188 pulls up to \+5V, up to 5\.1 V, over the unpowered pad's 3\.63 V"):
        _check_fiber_branch_off_does_not_load_i2c(bad, values, params)


def test_fiber_branch_off_fires_on_a_non_fail_safe_pad(nodes, values, params):
    """SDA on GPIO26 (an ADC pin, not FT)."""
    bad = {k: [n if not (n[0] == "U78" and n[1] == "7") else ("U78", "7", "GPIO26_7", n[3]) for n in v]
           for k, v in nodes.items()}
    with pytest.raises(AssertionError, match=r"I2C_SDA: U78 GPIO26 is not a fail-safe pad"):
        _check_fiber_branch_off_does_not_load_i2c(bad, values, params)


def test_fiber_branch_off_fires_on_another_fiber_part(nodes, values, params):
    bad = {k: list(v) for k, v in nodes.items()}
    bad["I2C_SDA"].append(("U82", "9", "DOUT_9", "output"))
    with pytest.raises(AssertionError, match=r"I2C_SDA: U82 \(PCM1808PW\) is powered from the fiber branch"):
        _check_fiber_branch_off_does_not_load_i2c(bad, values, params)


def _check_audio_adc_backdrive(nodes, values, params) -> float:
    """With +5V_FIB off and the task PC's AO live, U83 (on +-12V) still drives the PCM1808's
    inputs through 1k and the 1 uF coupling capacitor, and the input's clamp to VCC conducts:
    VIN's -0.3 to VCC + 0.3 V absolute maximum is exceeded. The datasheet also limits the input
    current, +-10 mA on any pin but the supplies (SLES177B p.4), and that bounds it: the 1 uF
    passes only changes, and the largest change the difference amplifier can make is a full
    swing of the AO range times its gain, across the 1k at its low tolerance. Fix round 1: plus
    the coupling capacitor's stored bias, the input's centre voltage VREF = 0.5 VCC (p.6) at
    +5V_FIB's 5.10 V top, which the 1 uF holds when VCC falls."""
    a = params["audio_adc"]
    bias = a["vref_fraction"] * params["external_supply_5v"]["v_v"][1]
    worst = 0.0
    for side in ("L", "R"):
        amp, filt = f"AADC_{side}_AMP", f"AADC_{side}_F"
        (rs,) = [r for r, nets in _two_terminal_passive_refs(nodes).items() if nets == {amp, filt}]
        n = f"AADC_{side}_N"
        (rg,) = [r for r, nets in _two_terminal_passive_refs(nodes).items() if nets == {n, amp}]
        (rin,) = [r for r, nets in _two_terminal_passive_refs(nodes).items() if n in nets and r != rg]
        gain = _ohms_of(values[rg]) / _ohms_of(values[rin])
        step = 2 * a["ao_range_v"] * gain + bias
        i_ma = step / (_ohms_of(values[rs]) * 0.99) * 1e3
        assert i_ma * a["backdrive_margin_floor"] <= a["input_current_abs_max_ma"], (
            f"{rs}: a {step:.2f} V swing drives up to {i_ma:.2f} mA into the unpowered PCM1808, "
            f"over {a['input_current_abs_max_ma']} mA / {a['backdrive_margin_floor']}")
        worst = max(worst, i_ma)
    assert a["backdrive_max_ma"] == pytest.approx(worst, abs=0.006)
    return worst


def test_audio_adc_backdrive_bounded(nodes, values, params):
    assert _check_audio_adc_backdrive(nodes, values, params) < 6.0


def test_audio_adc_backdrive_fires_on_a_small_series_resistor(nodes, values, params):
    with pytest.raises(AssertionError, match=r"R290: a 5\.\d\d V swing drives up to 5\d\.\d\d mA"):
        _check_audio_adc_backdrive(nodes, dict(values) | {"R290": "100"}, params)


def test_audio_adc_backdrive_fires_at_the_old_floor(nodes, values, params):
    """With the stored bias the bound is 5.26 mA, 1.90x: under Task 6's first floor, 3.0x."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["audio_adc"]["backdrive_margin_floor"] = 3.0
    with pytest.raises(AssertionError, match=r"R290: a 5\.21 V swing drives up to 5\.26 mA into the unpowered PCM1808, over 10\.0 mA / 3\.0"):
        _check_audio_adc_backdrive(nodes, values, bad)


def _zth_c_per_w(table: dict, t_s: float) -> float:
    """Single-pulse junction-to-ambient thermal impedance at t_s, log-log between the points
    read off the datasheet's curve ({seconds: C/W}); outside them, refused."""
    pts = sorted((float(k), v) for k, v in table.items())
    assert pts[0][0] <= t_s <= pts[-1][0], f"{t_s} s is outside the table {pts}"
    for (t0, z0), (t1, z1) in zip(pts, pts[1:]):
        if t0 <= t_s <= t1:
            f = math.log(t_s / t0) / math.log(t1 / t0) if t1 > t0 else 0.0
            return math.exp(math.log(z0) + f * (math.log(z1) - math.log(z0)))
    raise AssertionError("unreachable")


def _check_fib_fet_survives_a_short(nodes, values, params, rail: str = None) -> dict:
    """Ruling 161 (e), the controller's ruling before review: Q9 survives a short on +5V_FIB
    until F6 trips; and (l), Q10 a short on +5V until F4 trips (rail="+5V"). Shorted, the source
    is at 0 V and so is the gate (R341, R342 to DGND): VGS = 0, the
    channel is off and the body diode carries the fault. Two points of F6's curve: its one
    guaranteed time-to-trip (8 A, 0.1 s) and its trip current on the average curve (2.2 A,
    2.6 s). At each, the current is within the diode's continuous rating, VSD is bounded by its
    specified maximum at a higher current (it rises with current), and the junction rise is
    that power times the single-pulse thermal impedance at that width, from the board's hottest
    ambient to TJ(max), with short_margin_floor to spare."""
    b = params["plus5v_fib_budget"]
    rail = rail or FIB_RAIL
    fet = _rail_fet(nodes, rail)
    sec = PFET_SECTIONS.get(values[fet])
    assert sec, f"{fet} ({values[fet]}): no section in PFET_SECTIONS"
    q = params[sec]
    drain = _pin_roles(nodes)[fet]["D"]
    fuses = [r for r, nets in _power_edges(nodes, values).items() if r.startswith("F") and drain in nets]
    assert len(fuses) == 1, f"{fet}'s drain {drain}: fuses {fuses}, expected one"
    (fuse,) = fuses
    f = params[POLYFUSE_PARAMS[values[fuse]]]
    ta = b["short_ambient_c"]
    cases = ((f"{fuse}'s guaranteed trip", f["time_to_trip_test_a"], f["time_to_trip_s"]),
             (f"near {fuse}'s trip current", f["i_trip_a"], f["t_trip_at_i_trip_avg_s"]))
    got = {}
    for label, i_a, t_s in cases:
        assert i_a <= q["is_max_a"], (
            f"{fet} ({values[fet]}): {i_a:g} A in the body diode {label}, over its {q['is_max_a']:g} A continuous rating")
        assert i_a <= q["vsd_max_at_a"], (
            f"{fet} ({values[fet]}): VSD's maximum is given only to {q['vsd_max_at_a']:g} A, not {i_a:g} A ({label})")
        rise = i_a * q["vsd_max_v"] * _zth_c_per_w(q["zth_ja_single_pulse_c_per_w"], t_s)
        margin = (q["tj_max_c"] - ta) / rise
        # Fix round 1: the guaranteed point is the gate; the near-trip point, read off the average
        # curve, is reported ([sqd50p04]: under the diode-only current the channel conducts).
        if label.endswith("guaranteed trip"):
            assert margin >= b["short_margin_floor"], (
                f"{fet} ({values[fet]}): {label}, {i_a:g} A for {t_s:g} s raises the junction {rise:.0f} C "
                f"from {ta:g} C: {margin:.2f}x to TJ(max) {q['tj_max_c']:g} C, under {b['short_margin_floor']}x")
        got[label] = margin
    assert q["short_soa_ok"] is True
    assert q["short_margin"] == pytest.approx(got[cases[0][0]], abs=0.01), f"[{sec}] short_margin is stale: {got}"
    assert q["short_margin_near_trip"] == pytest.approx(got[cases[1][0]], abs=0.01), f"[{sec}] short_margin_near_trip is stale: {got}"
    # The diode-only current: the rail under |VGS(th)| max with a stiff supply at its minimum.
    v_min = params["external_supply_5v"]["v_v"][0]
    head = v_min - q["vgs_th_max_abs_v"]
    assert q["vgs_th_max_abs_v"] == max(abs(v) for v in q["vgs_th_v"])
    i_typ = (head - q["vsd_typ_at_8a_v"]) / f["r_1max_ohm"]
    i_bound = (head - q["vsd_max_v"]) / f["r_1max_ohm"]
    assert (round(i_typ, 1), round(i_bound, 1)) == (q["i_diode_only_r1max_typ_a"], q["i_diode_only_r1max_bound_a"]), (
        f"[{sec}] the diode-only currents are stale: {i_typ:.2f}, {i_bound:.2f} A")
    got["i_diode_only_a"] = (i_bound, i_typ)
    # Reported, not asserted: the steady fault current the diode carries at TJ(max) from the
    # hottest ambient on its datasheet's 1 in^2 copper (a supply current limit between F6's hold
    # and trip could hold a short there).
    steady = (q["tj_max_c"] - ta) / (q["rth_ja_c_per_w"] * q["vsd_max_v"])
    assert q["steady_short_max_a"] == pytest.approx(steady, abs=0.01), f"[{sec}] steady_short_max_a is stale: {steady:.2f}"
    return got


def test_fib_fet_survives_a_short(nodes, values, params):
    got = _check_fib_fet_survives_a_short(nodes, values, params)
    assert got["F6's guaranteed trip"] >= 2.0 and got["i_diode_only_a"][1] >= 7.5


def test_fib_fet_survives_a_short_fires_on_the_ao3401a(nodes, values, params):
    """The part Task 6 first fitted: its body diode is rated 2 A continuous, and the fault is 8 A."""
    with pytest.raises(AssertionError, match=r"Q9 \(AO3401A\): 8 A in the body diode F6's guaranteed trip, over its 2 A"):
        _check_fib_fet_survives_a_short(nodes, dict(values) | {"Q9": "AO3401A"}, params)


def test_fib_fet_survives_a_short_fires_without_thermal_margin(nodes, values, params):
    """The SQD50P04-09L at a 150 C ambient: 25 C of headroom over a 36 C rise."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["plus5v_fib_budget"]["short_ambient_c"] = 150.0
    with pytest.raises(AssertionError, match=r"F6's guaranteed trip, 8 A for 0\.1 s raises the junction 36 C from 150 C"):
        _check_fib_fet_survives_a_short(nodes, values, bad)


def test_plus5v_fet_survives_a_short(nodes, values, params):
    """Q10 (ruling 161 (l)), D3's place on +5V: the same part and fuse as Q9 and F6, so the same
    two cases and margins, now against F4."""
    got = _check_fib_fet_survives_a_short(nodes, values, params, "+5V")
    assert got["F4's guaranteed trip"] >= 2.0


def test_plus5v_fet_survives_a_short_fires_on_the_ao3401a(nodes, values, params):
    with pytest.raises(AssertionError, match=r"Q10 \(AO3401A\): 8 A in the body diode F4's guaranteed trip, over its 2 A"):
        _check_fib_fet_survives_a_short(nodes, dict(values) | {"Q10": "AO3401A"}, params, "+5V")


# ---------------------------------------------------------------------------
# Task 5l (ruling 201): the probes' sync wave to the recording NI's P0.7
# ---------------------------------------------------------------------------


def _check_probe_sync(nodes, values, params) -> dict[str, float]:
    """`J63` pin 1 -> one resistor -> `J36` pin 48, and nothing else on either net, so nothing of ours drives, clamps or
    grounds the wave; pin 2, the shell's, is open; the label names the voltage. With that resistor a TTL high (2.4 V) still
    passes the card's 2.2 V into its strongest pull-down. [probe_sync] holds the levels."""
    ps = params["probe_sync"]
    pins = {n: sorted((r, p) for r, p, *_ in nodes[n]) for n in ("PROBE_SYNC_IN", "PROBE_SYNC_NI")}
    (rs,) = [r for r, _p in pins["PROBE_SYNC_IN"] if r.startswith("R")]
    assert pins == {"PROBE_SYNC_IN": [("J63", "1"), (rs, "1")], "PROBE_SYNC_NI": [("J36", "48"), (rs, "2")]}, pins
    shell = [n for n, v in nodes.items() if ("J63", "2") in {(r, p) for r, p, *_ in v}]
    assert len(shell) == 1 and shell[0].startswith("unconnected-"), f"J63 pin 2 (the shell) is on {shell}"
    assert "PROBE SYNC IN 0-5 V" in values["J63"], values["J63"]
    k, pd = _ohms_of(values[rs]) / 1e3, ps["pull_down_min_kohm"]
    need = ps["vih_min_v"] * (1 + k * (1 + ps["series_tol"]) / pd)
    assert need <= ps["ttl_high_min_v"], f"{rs}, {values[rs]}: the card needs {need:.2f} V at the SMA, over a TTL high"
    out = {"high_at_card_v": ps["wave_high_v"] * pd / (pd + k), "high_needed_at_sma_v": need,
           "off_at_card_v": ps["wave_high_v"] * pd / (pd + k + ps["sma_pull_up_kohm"]), "wrong_output_ma": ps["wave_high_v"] / k}
    for name, v in out.items():
        assert ps[name] == pytest.approx(v, abs=0.006), f"[probe_sync] {name}: {v:.3f}"
    assert ps["wave_high_v"] <= ps["vih_max_v"] < ps["survive_v"]
    return out


def test_probe_sync(nodes, values, params):
    _check_probe_sync(nodes, values, params)


def test_probe_sync_fires(nodes, values, params):
    """The controls: 2.2k, the shell on AGND, a part more on the card's side, and a label without the voltage."""
    with pytest.raises(AssertionError, match="over a TTL high"):
        _check_probe_sync(nodes, dict(values) | {"R416": "2.2k"}, params)
    grounded = {n: [x for x in v if x[:2] != ("J63", "2")] for n, v in nodes.items()}
    grounded["AGND"] = grounded["AGND"] + [("J63", "2", "", "passive")]
    with pytest.raises(AssertionError, match=r"\(the shell\) is on \['AGND'\]"):
        _check_probe_sync(grounded, values, params)
    with pytest.raises(AssertionError, match="D999"):
        _check_probe_sync(dict(nodes) | {"PROBE_SYNC_NI": nodes["PROBE_SYNC_NI"] + [("D999", "1", "", "passive")]}, values, params)
    with pytest.raises(AssertionError, match="one insulated panel BNC"):
        _check_probe_sync(nodes, dict(values) | {"J63": "one insulated panel BNC"}, params)
