"""Parse hardware/breakout's exported netlist (and, for the two checks the exported netlist
provably cannot answer -- coordinate collisions and the instance-path ancestor chain -- the
raw .kicad_sch sources) and verify the comparators sheet's contract nets and topology are
electrically correct -- not just that ERC was silent. Same reasoning check_mule_netlist.py's,
check_breakout_power_netlist.py's, check_taskpc_digital_netlist.py's,
check_breakout_pi_interface_netlist.py's, check_breakout_analog_frontend_netlist.py's,
check_breakout_analog_ni_netlist.py's, and check_breakout_mux_intan_netlist.py's own
docstrings all give, restated because it is the reason THIS file exists too:
gen_breakout_comparators.py's own lib_symbols entries are keyed by full lib id, which
resolves correctly -- but "resolves correctly" is proven empirically per run, not
guaranteed by construction for every future edit. Keyed bare, or with a channel wired to
the wrong physical pin, KiCad loads the file without error and silently produces a
plausible, wrong netlist. So ERC passing is necessary but not sufficient evidence.

THE central risks this file exists to catch, named explicitly by this task's own brief:

  1. PD1_COMP/PD2_COMP/ACC_TRIG must exist and originate at a REAL comparator output pin
     (the LM339's own open_collector pin for that channel), not merely be present as a
     label with no real driver -- the exact gap this sheet's own job is to close (Tasks
     8/9 already named these nets; this sheet is the first to actually drive them).
  2. EVERY pull-up (all three populated ones, AND the fourth, DNP one) must land on +3V3
     and NEVER +5V -- task-10-brief.md's own "destroy-the-module constraint": these three
     outputs wire DIRECTLY into the sync module's own 3.3V-only GPIO (pi-interface.kicad_
     sch's own GPIO_PIN_SPEC, kind="direct", confirmed by reading that file), so a pull-up
     silently wired to +5V would be a fully-connected, ERC-clean netlist that destroys the
     module the first time that GPIO goes idle-high. Checked at the PIN level (which net a
     specific reference's own pin lands on), not merely "a net named +3V3 exists somewhere
     on this sheet".
  3. Hysteresis feedback (a 1M resistor from the comparator's own output back to its own
     '+' input, or to the '+'-node network on a populated channel) must exist on EVERY one
     of the 4 channels, including the unpopulated 4th -- "hysteresis is mandatory" applies
     to the DESIGN, not just to whichever channels happen to be stuffed.
  4. The MCP4728 must drive each comparator's own '-' (inverting) input from the RIGHT
     VOUT channel -- a silently permuted VOUTA<->VOUTB (say) would still produce a fully-
     connected, plausible netlist (every node present, every net named) while setting
     PD1_COMP's own threshold from the channel meant for PD2_COMP and vice versa.
  5. The 4th (A_MISC1) channel must be PRESENT (a real LM339 section, wired, ready to
     drive a real output net) but its own pull-up and hysteresis-feedback resistors must
     be DNP (Do Not Populate) -- "a populate option, not a respin": if a future edit
     silently un-marks the DNP flag (stuffing invisible, uncosted parts) or, the opposite
     failure, silently marks one of the three REAL channels' own resistors DNP (breaking a
     channel nobody asked to disable), neither should pass silently.
  6. Coordinate collisions -- this project has hit a real rail short from exactly this
     defect class before (analog-frontend.kicad_sch's own task-10a-report.md). Checked by
     parsing this sheet's own raw rendered text for every global-label (x, y),
     independently of the exported netlist (which only reports CONNECTIVITY, not the
     geometry that could have accidentally created it).
  7. No same-column real 2-pin part may have its own pin-to-pin reach overlap another's --
     the GENERAL form of risk 6 above (a two-pin part's own real pin-to-pin span landing on
     a row that is some integer multiple of a shared column's own row pitch away, which
     silently merged NI_5V into a channel's own data net on opto-ni.kicad_sch -- CH_ROW_DY's
     own account in gen_breakout_opto_ni.py), checked structurally (from real, rendered pin
     geometry) rather than only after an actual duplicate coordinate appears -- BACK-PORTED
     here at Task 11 fix round 2 from check_row_pitch_guard.py's own shared
     check_row_pitch_exceeds_2pin_span(), imported below (this sheet previously carried
     only risk 6's exact-duplicate-only scan, the same latent exposure task-11-report.md's
     own "Fix round 1" section flagged as a well-scoped follow-up).
  8. The 4th channel's own series resistor (R190) must be REAL and POPULATED, never DNP,
     unlike that channel's pull-up/feedback -- A_MISC1 is a live +-5V net permanently
     wired to this channel's '+' input regardless of populate state (analog-frontend.
     kicad_sch's own INA105, also fanned out to every ADG1206 mux's own S14), so with
     V- = AGND its negative half is outside the LM339's own input range on EVERY
     assembled board. A silently-DNP'd R190 would leave pin 9 a bare wire into the input
     protection diode -- the exact hazard this resistor exists to bound.

`verify()` below re-derives, independently of gen_breakout_comparators.py's own choices,
the full channel/pin contract -- same "a checker that trusted the generator would only be
checking the generator against itself" discipline every prior checker in this project
already follows. The LM339 unit->pin table and MCP4728 pin table are redefined here from
the real datasheets (TI SLCS006Z Table 5-1; Microchip DS22187E page 2) independently of
gen_breakout_comparators.py's own module-docstring account of the same sourcing.

Regenerate the netlist this reads via:
    kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net \\
        hardware/breakout/breakout.kicad_sch

Usage:
    python3 hardware/gen/check_breakout_comparators_netlist.py [path/to/breakout.net]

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

DEFAULT_NET_PATH = Path("/tmp/breakout.net")
DEFAULT_BREAKOUT_SCH = Path(__file__).resolve().parent.parent / "breakout" / "breakout.kicad_sch"
DEFAULT_COMPARATORS_SCH = DEFAULT_BREAKOUT_SCH.parent / "sheets" / "comparators.kicad_sch"
COMPARATORS_SHEETFILE = "sheets/comparators.kicad_sch"  # exactly as breakout.kicad_sch's own
# Sheetfile property spells it -- must match gen_breakout_comparators.py's own constant.

# ---------------------------------------------------------------------------
# Channel/contract constants -- redefined here from this task's own brief and spec
# Sec.6.5, NEVER imported from the generator (same independence discipline every checker
# in this project already follows for its own contract nets/pin tables).
# ---------------------------------------------------------------------------
LM339_VALUE = "LM339"
MCP4728_VALUE = "MCP4728"

# LM339 unit -> (minus_pin, plus_pin, out_pin) -- TI SLCS006Z, Table 5-1 "Pin Functions",
# D/DB/N/NS/PW/DYY/J (14-pin) column, grouped into 4 real comparators by DESCRIPTION text
# ("comparator 1".."comparator 4"), cross-checked directly against KiCad's own
# Comparator:LM339 library entry (its 5 sub-units' own pin groupings match Table 5-1's own
# 4 real comparators, plus VCC=3/GND=12, exactly -- see gen_breakout_comparators.py's own
# module docstring for the full account, including why TI's own "comparator N" numbering
# does not match KiCad's own unit index 1:1 and why that mismatch is immaterial
# electrically). Keyed here, independently, by KiCad's own unit index (1-4) -- the number
# this checker uses to independently identify which physical pins a given `sch.place(...,
# unit=N)` call actually wired, the same number the generator's own placement calls use.
LM339_UNIT_PINS = {
    1: ("4", "5", "2"),     # TI's own "comparator 1": IN2-, IN2+, OUT2
    2: ("6", "7", "1"),     # TI's own "comparator 2": IN1-, IN1+, OUT1
    3: ("10", "11", "13"),  # TI's own "comparator 4": IN4-, IN4+, OUT4
    4: ("8", "9", "14"),    # TI's own "comparator 3": IN3-, IN3+, OUT3
}
LM339_PIN_VPOS = "3"
LM339_PIN_VNEG = "12"
# All 14 physical pins -- used by the completeness check below to confirm every one of
# them carries a real net (no accidentally-dropped pin), independent of which ROLE each
# plays.
LM339_ALL_PINS = {p for triplet in LM339_UNIT_PINS.values() for p in triplet} | {LM339_PIN_VPOS, LM339_PIN_VNEG}
assert LM339_ALL_PINS == {str(n) for n in range(1, 15)}, sorted(LM339_ALL_PINS, key=int)

# MCP4728 pin map -- Microchip DS22187E, page 2, "Package Type" (10-lead MSOP), transcribed
# verbatim.
MCP4728_PIN_VDD = "1"
MCP4728_PIN_SCL = "2"
MCP4728_PIN_SDA = "3"
MCP4728_PIN_LDAC = "4"
MCP4728_PIN_RDYBSY = "5"
MCP4728_PIN_VOUTA = "6"
MCP4728_PIN_VOUTB = "7"
MCP4728_PIN_VOUTC = "8"
MCP4728_PIN_VOUTD = "9"
MCP4728_PIN_VSS = "10"

# (LM339 unit, analog source net, produced/local output net, this channel's own MCP4728
# VOUT pin, populated?) -- this task's own literal net-name contract for the first three
# (PD1_COMP/PD2_COMP/ACC_TRIG, already referenced by pi-interface.kicad_sch and
# taskpc-digital.kicad_sch); A_MISC1_COMP is this sheet's own choice for the unpopulated
# 4th, since the brief names no contract net for it.
# REV B THREE-SIDED, TASK 2: one channel is left. A_PD1 -> PD1_COMP and A_PD2 -> PD2_COMP left
# with the photodiode TIAs (AMD2 goal 5: the hub holds the photodiode comparators; plan Task 5
# drives PD1_COMP/PD2_COMP from fiber receivers) and A_MISC1 -> A_MISC1_COMP left with MISC1
# (AMD1 goal 3). ACC_TRIG, the DAC's VOUTC and TP18/TP22 stay: A_ACC still needs them.
CHANNELS = [
    (3, "A_ACC", "ACC_TRIG", MCP4728_PIN_VOUTC, True),
]
assert len(CHANNELS) == 1
CONTRACT_OUTPUT_NETS = ["ACC_TRIG"]
# The three LM339 sections the removed channels used are placed and tied off, and the DAC's
# VOUTA, VOUTB and VOUTD drive nothing.
FREED_UNITS = (1, 2, 4)
FREED_DAC_PINS = {"VOUTA": MCP4728_PIN_VOUTA, "VOUTB": MCP4728_PIN_VOUTB, "VOUTD": MCP4728_PIN_VOUTD}
# Refs the removed channels held, all of them absent: R111-R116 (PD1, PD2: series, feedback,
# pull-up), R120, R121 and R190 (MISC1's feedback, pull-up and series), the test points on the
# removed thresholds (TP16, TP17, TP19) and on A_MISC1_COMP (TP23).
REMOVED_REFS = ("R111", "R112", "R113", "R114", "R115", "R116", "R120", "R121", "R190",
                "TP16", "TP17", "TP19", "TP23")
# PD1_COMP and PD2_COMP keep every consumer and lose their driver here (plan Task 5 adds the
# fiber receivers). The consumers, from the baseline netlist (J7 = GPIO20/21; U11, U14, U73 =
# the task-PC and optocoupler buffers; TP20/TP21 the probe pads):
PD_COMP_CONSUMERS = {
    "PD1_COMP": {("J7", "38"), ("TP20", "1"), ("U11", "2"), ("U11", "8"), ("U14", "3"), ("U73", "2")},
    "PD2_COMP": {("J7", "40"), ("TP21", "1"), ("U11", "3"), ("U11", "9"), ("U73", "3")},
}

# FINDING M4, 2026-08-16 -- the OUTPUT pull-up fell 10k -> 2.2k. These outputs drive
# five loads each (~100 pF), and 10k into 100 pF is a 2.2 us rise (10-90% = 2.2*R*C) from
# a comparator whose entire purpose is precise stimulus-onset timing. 2.2k gives ~0.5 us
# for 1.5 mA, well inside the LM339's own 20 mA output absolute maximum.
#
# SERIES_VALUE IS DELIBERATELY STILL 10k AND MUST NOT FOLLOW IT. That resistor sets
# hysteresis against the 1M feedback (10k/1010k x V_OH = 32.7 mV, the documented figure);
# it is a different resistor doing a different job that happened to share a value. The two
# are named separately here precisely so a future "these are all 10k" tidy-up cannot move
# both.
PULLUP_VALUE = "2.2k"
FEEDBACK_VALUE = "1M"
SERIES_VALUE = "10k"


# ---------------------------------------------------------------------------
# Shared helpers -- duplicated from prior checkers' own technique, not imported (this
# project's own "never import from a sibling generator/checker" discipline, beyond the
# explicitly shared check_mule_netlist.py infra).
# ---------------------------------------------------------------------------


def _find_bridging_resistor(nets: dict[str, list[Node]], net_a: str, net_b: str) -> str:
    """The single R-prefixed reference with one pin on net_a and the other on net_b."""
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


# ---------------------------------------------------------------------------
# FRAME-TIME INPUTS (2026-08-16) -- the SECOND LM339 on this sheet. See
# hardware/breakout/frame-time-inputs.md and gen_breakout_comparators.py's own
# FRAME_LM339_REF block comment. (key, LM339 unit, BNC net, output net to the Pi).
# ---------------------------------------------------------------------------
FRAME_CHANNELS = [
    ("EYE", 1, "CAM_FRAME_EYE_BNC", "CAM_FRAME_EYE"),
    ("BEH", 2, "CAM_FRAME_BEH_BNC", "CAM_FRAME_BEH"),
]
FRAME_THR_NET = "CAM_FRAME_THR"
FRAME_SPARE_UNITS = (3, 4)
FRAME_PANEL_SERIES_VALUE = "100"    # BNC -> clamp node
FRAME_OPTO_PULLUP_VALUE = "1k"      # clamp node -> +5V, FLIR's own published row
FRAME_DIVIDER_VALUE = "10k"         # the 10k/10k threshold divider, both legs
BAT54S_VALUE = "BAT54S"
# ACC_TRIG_FB's active clamp (rev B three-sided Task 4 fix round 2, ruling 159 (p)).
ACC_CLAMP_DIODE_VALUE = "BAV199"
ACC_CLAMP_AMP_VALUE = "OPA192IDBVR"
ACC_CLAMP_CAP_VALUE = "6.8nF C0G"
ACC_CLAMP_RISO_VALUE = "200"       # fix round 3: the isolation resistor
ACC_CLAMP_VN_R_VALUE = "4.7k"      # fix round 3: ACC_CLAMP_VN's bias from -12V
ACC_CLAMP_VN_CAP_VALUE = "100nF"   # fix round 3: U91's V- decoupling, on ACC_CLAMP_VN


def _lm339_refs(values: dict[str, str]) -> list[str]:
    """BOTH LM339 packages. There are two as of 2026-08-16: the original DAC-thresholded
    quad (three populated analog channels plus the DNP A_MISC1 one) and the frame-time
    pair. They are the same PART -- same value, same footprint -- so they cannot be told
    apart by value, and each accessor below discriminates by the nets its own package
    owns rather than by refdes, so neither is pinned to a literal U-number here."""
    refs = sorted(r for r, v in values.items() if v == LM339_VALUE)
    check(
        len(refs) == 2,
        f"expected exactly 2 {LM339_VALUE!r} instances (the DAC-thresholded quad and the "
        f"frame-time pair), found {len(refs)}: {refs}",
    )
    return refs


def _ref_owning_net(nets: dict[str, list[Node]], candidates: list[str], net: str, role: str) -> str:
    check(net in nets, f"missing net: {net!r}")
    owning = sorted({n.ref for n in nets[net]} & set(candidates))
    check(
        len(owning) == 1,
        f"expected exactly 1 {LM339_VALUE!r} instance on {net!r} (the {role}), found {owning}",
    )
    return owning[0]


def _lm339_ref(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """The DAC-thresholded quad -- the package whose one live section's '-' input is on ACC_TRIG_THR."""
    return _ref_owning_net(nets, _lm339_refs(values), "ACC_TRIG_THR", "DAC-thresholded quad")


def _frame_lm339_ref(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """The frame-time pair -- the package whose sections sit on CAM_FRAME_EYE."""
    return _ref_owning_net(nets, _lm339_refs(values), "CAM_FRAME_EYE", "frame-time pair")


def _mcp4728_ref(values: dict[str, str]) -> str:
    refs = [r for r, v in values.items() if v == MCP4728_VALUE]
    check(len(refs) == 1, f"expected exactly 1 {MCP4728_VALUE!r} instance, found {len(refs)}: {refs}")
    return refs[0]


_COMP_BLOCK_RE = re.compile(r'\(comp\s+\(ref\s+"([^"]+)"\)', re.S)
_DNP_PROPERTY_RE = re.compile(r'\(property\s*\(name\s+"dnp"\)\s*\)')


def parse_dnp_refs(text: str) -> set[str]:
    """{reference} for every component whose own `(comp ...)` block in the EXPORTED
    NETLIST carries a `(property (name "dnp"))` marker -- kicad-cli's own real export
    shape for a DNP="yes" symbol, confirmed directly against this sheet's own real
    export (not assumed): the property is emitted, value-less, ONLY when dnp=yes, and
    omitted entirely (not "(value \"no\")") otherwise -- checked against every one of
    this project's other 376+ components, all DNP="no", none of which carry this
    property at all. This is what lets a checker confirm the 4th channel's own pull-up/
    feedback resistors are genuinely marked "populate option" rather than merely
    "unconnected" or "value zero" -- kicad_sch.py's own `dnp` field on `Sch.place()`
    (added this task) is a generation-time-only property with no effect on
    connectivity (see that function's own docstring) but a real, distinctly-shaped
    effect on the exported netlist's own component metadata, which is what this
    function reads.
    """
    matches = list(_COMP_BLOCK_RE.finditer(text))
    out: set[str] = set()
    for idx, m in enumerate(matches):
        ref = m.group(1)
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        block = text[m.end():end]
        if _DNP_PROPERTY_RE.search(block):
            out.add(ref)
    return out


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def _check_outputs_originate_at_comparator(nets: dict[str, list[Node]], lm_ref: str) -> str:
    """ACC_TRIG exists and has exactly one open_collector
    pin belonging to the LM339, at that channel's own real physical OUT pin (not merely
    present as a label with only a downstream LOAD pin, the state these nets were in
    before this sheet existed -- see module docstring, risk 1)."""
    for unit, _src, out_net, _dac_pin, _pop in CHANNELS:
        if out_net not in CONTRACT_OUTPUT_NETS:
            continue
        _minus, _plus, out_pin = LM339_UNIT_PINS[unit]
        check(out_net in nets, f"missing contract net: {out_net!r}")
        oc_nodes = [n for n in nets[out_net] if n.ref == lm_ref and n.pintype == "open_collector"]
        check(
            len(oc_nodes) == 1,
            f"{out_net}: expected exactly 1 open_collector pin belonging to {lm_ref}, "
            f"found {oc_nodes} (all nodes on this net: {nets[out_net]})",
        )
        check(
            oc_nodes[0].pin == out_pin,
            f"{out_net}: {lm_ref}'s open_collector pin is {oc_nodes[0].pin}, expected "
            f"pin {out_pin} (channel {unit}'s own real physical OUT pin, TI SLCS006Z "
            f"Table 5-1) -- a permuted channel-to-pin assignment",
        )
    return (
        f"The live contract net ({CONTRACT_OUTPUT_NETS}) originates at {lm_ref}'s own "
        f"open_collector output pin, each at its own real physical OUT pin."
    )


def _check_pullups_on_3v3_never_5v(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """THE destroy-hardware constraint (module docstring, risk 2): the remaining pull-up
    (ACC_TRIG's; the PD1/PD2/MISC1 ones are gone, rev B three-sided Task 2) bridges +3V3<->out_net, and
    NONE has any pin on +5V. Checked at the pin/reference level, not merely "a net named
    +3V3 exists somewhere on this sheet"."""
    check("+3V3" in nets, "missing net: '+3V3'")
    for unit, _src, out_net, _dac_pin, _pop in CHANNELS:
        r_ref = _find_bridging_resistor(nets, "+3V3", out_net)
        check(
            values.get(r_ref) == PULLUP_VALUE,
            f"{r_ref} (channel {unit} pull-up): expected Value {PULLUP_VALUE!r}, found "
            f"{values.get(r_ref)!r}",
        )
        on_5v = [n for n in nets.get("+5V", []) if n.ref == r_ref]
        check(
            not on_5v,
            f"{r_ref} (channel {unit} pull-up, out_net={out_net!r}): also has a pin on "
            f"+5V ({on_5v}) -- pull-ups MUST go to +3V3, NEVER +5V. All three comparator "
            f"outputs wire directly into the sync module's own 3.3V-only GPIO; a +5V "
            f"pull-up would destroy it the first time this line goes idle-high.",
        )
    return (
        f"The pull-up of the live channel ({[c[0] for c in CHANNELS]}) bridges +3V3<->their own "
        f"output net, value {PULLUP_VALUE!r}, and none has any pin on +5V."
    )


def _check_hysteresis_feedback(nets: dict[str, list[Node]], values: dict[str, str], dnp_refs: set[str]) -> str:
    """Hysteresis feedback (1M) exists on EVERY live channel (ACC_TRIG only, since rev B
    three-sided Task 2; module docstring, risk 3) -- bridging out_net to the '+'-node network, a real, separate f"{out_net}_FB"
    node reached from the analog source through its own 10k series resistor, on EVERY
    channel INCLUDING the 4th: A_MISC1 is a live net permanently wired to that channel's
    own '+' input regardless of populate state, so it gets a real, POPULATED series
    resistor (R190) too -- see module docstring risk 8 and gen_breakout_comparators.py's
    own CHANNEL4_SERIES_REF. Every channel's own series resistor must be present and
    NEVER DNP; only the 4th channel's own feedback/pull-up stay DNP (checked separately,
    _check_fourth_channel_dnp)."""
    for unit, source_net, out_net, _dac_pin, _populated in CHANNELS:
        fb_net = f"{out_net}_FB"
        r_ref = _find_bridging_resistor(nets, out_net, fb_net)
        check(
            values.get(r_ref) == FEEDBACK_VALUE,
            f"{r_ref} (channel {unit} hysteresis feedback): expected Value "
            f"{FEEDBACK_VALUE!r}, found {values.get(r_ref)!r}",
        )
        r_ser = _find_bridging_resistor(nets, source_net, fb_net)
        check(
            values.get(r_ser) == SERIES_VALUE,
            f"{r_ser} (channel {unit} hysteresis series resistor): expected Value "
            f"{SERIES_VALUE!r}, found {values.get(r_ser)!r}",
        )
        check(
            r_ser not in dnp_refs,
            f"{r_ser} (channel {unit} series resistor): unexpectedly marked DNP -- every "
            f"channel's own series resistor is POPULATED, including the 4th channel "
            f"(A_MISC1 is a live net wired to its '+' input regardless of populate state; "
            f"see module docstring risk 8)",
        )
    return (
        f"Hysteresis feedback ({FEEDBACK_VALUE!r}) present on the live channel "
        f"({[c[0] for c in CHANNELS]}), also confirmed on its own "
        f"POPULATED {SERIES_VALUE!r} series resistor."
    )


def _check_dac_drives_inverting_inputs(nets: dict[str, list[Node]], values: dict[str, str], lm_ref: str, dac_ref: str) -> str:
    """Every comparator's own '-' (inverting) input is driven by THIS channel's own
    MCP4728 VOUT pin -- not a permuted one (module docstring, risk 4). Checked per
    channel: the thr_net has exactly 2 real nodes, the LM339's own minus pin AND the
    MCP4728's own expected VOUT pin, nothing else."""
    for unit, _src, out_net, dac_pin, _pop in CHANNELS:
        minus_pin, _plus, _out = LM339_UNIT_PINS[unit]
        thr_net = f"{out_net}_THR"
        check(thr_net in nets, f"missing net: {thr_net!r}")
        lm_nodes = [n for n in nets[thr_net] if n.ref == lm_ref]
        dac_nodes = [n for n in nets[thr_net] if n.ref == dac_ref]
        check(
            len(lm_nodes) == 1 and lm_nodes[0].pin == minus_pin,
            f"{thr_net}: expected exactly 1 {lm_ref} node at pin {minus_pin} (channel "
            f"{unit}'s own '-' input), found {lm_nodes}",
        )
        check(
            len(dac_nodes) == 1 and dac_nodes[0].pin == dac_pin,
            f"{thr_net}: expected exactly 1 {dac_ref} node at pin {dac_pin} (channel "
            f"{unit}'s own VOUT), found {dac_nodes} -- a permuted DAC-channel-to-"
            f"comparator assignment",
        )
        # Rev B (2026-12-07, design §4a item 6): each threshold also carries one test
        # point. Rev A asserted exactly 2 nodes; the third is that TP and nothing else.
        tp_nodes = [n for n in nets[thr_net] if n.ref.startswith("TP")]
        check(
            len(tp_nodes) == 1,
            f"{thr_net}: expected exactly 1 test point (rev B), found {tp_nodes}",
        )
        check(
            len(nets[thr_net]) == 3,
            f"{thr_net}: expected exactly 3 nodes (the DAC's own VOUT pin, the "
            f"comparator's own '-' pin, its test point), found {len(nets[thr_net])}: "
            f"{nets[thr_net]}",
        )
    return (
        f"The live channel's own '-' input is driven by {dac_ref}'s own expected VOUT pin "
        f"(VOUTC), its thr_net carrying exactly the 3 expected nodes (rev B adds one test point)."
    )


def _check_freed_sections_tied_off(nets: dict[str, list[Node]], values: dict[str, str], dnp_refs: set[str], lm_ref: str, dac_ref: str) -> str:
    """Rev B three-sided, Task 2. The three LM339 sections the removed channels used (units
    1, 2 and 4: PD1, PD2, MISC1) are placed and tied off as the frame-time package's unused
    sections are: '+' on AGND, '-' on +3V3 (both inside the part's input range), the output
    on a lone no-connect. The DAC's VOUTA, VOUTB and VOUTD each sit alone on a no-connect.
    No resistor of the removed channels (R111-R116, R120, R121, R190) and none of the test
    points on the removed thresholds (TP16, TP17, TP19, TP23) is placed; TP20 and TP21 stay."""
    for unit in FREED_UNITS:
        minus_pin, plus_pin, out_pin = LM339_UNIT_PINS[unit]
        check(
            any(n.ref == lm_ref and n.pin == plus_pin for n in nets.get("AGND", [])),
            f"freed section {unit}: {lm_ref} pin {plus_pin} ('+') is not tied to AGND -- an LM339 "
            f"input must never float",
        )
        check(
            any(n.ref == lm_ref and n.pin == minus_pin for n in nets.get("+3V3", [])),
            f"freed section {unit}: {lm_ref} pin {minus_pin} ('-') is not tied to +3V3 -- an LM339 "
            f"input must never float",
        )
        out_nets = [name for name, nl in nets.items() if any(n.ref == lm_ref and n.pin == out_pin for n in nl)]
        check(
            len(out_nets) == 1 and out_nets[0].startswith("unconnected-") and len(nets[out_nets[0]]) == 1,
            f"freed section {unit}: {lm_ref} pin {out_pin} (OUT) should be a lone no-connect, found {out_nets}",
        )
    for label, pin in FREED_DAC_PINS.items():
        dac_nets = [name for name, nl in nets.items() if any(n.ref == dac_ref and n.pin == pin for n in nl)]
        check(
            len(dac_nets) == 1 and dac_nets[0].startswith("unconnected-") and len(nets[dac_nets[0]]) == 1,
            f"{dac_ref} {label} (pin {pin}) should drive nothing (a lone no-connect), found {dac_nets}",
        )
    present = sorted(r for r in REMOVED_REFS if r in values)
    check(not present, f"parts of the removed channels survive: {present}")
    check("TP20" in values and "TP21" in values, "TP20/TP21 (the PD1_COMP/PD2_COMP probe pads) must stay")
    leftovers = sorted(n for n in nets if re.match(r"(PD1_COMP|PD2_COMP|A_MISC1_COMP)_(FB|THR)$|A_MISC1_COMP", n))
    check(not leftovers, f"nets of the removed channels survive: {leftovers}")
    return (
        f"Freed sections (units {list(FREED_UNITS)}) tied off ('+' AGND, '-' +3V3, OUT lone no-connect); "
        f"{dac_ref} VOUTA/VOUTB/VOUTD drive nothing; the removed channels' resistors and test points are gone."
    )


def _check_pd_comp_driverless(nets: dict[str, list[Node]], values: dict[str, str], lm_ref: str) -> str:
    """PD1_COMP and PD2_COMP keep every consumer and lose their driver (plan Task 5 adds the
    fiber receivers): exactly the baseline consumers, no LM339 pin of this package, no
    resistor (the pull-ups R113/R116 left with the comparators), no open-collector or
    push-pull driver pin of any part."""
    for net, consumers in PD_COMP_CONSUMERS.items():
        check(net in nets, f"missing net: {net!r} (it keeps every consumer)")
        found = {(n.ref, n.pin) for n in nets[net]}
        check(found == consumers, f"{net}: expected exactly the consumers {sorted(consumers)}, found {sorted(found)}")
        check(
            not any(n.ref == lm_ref for n in nets[net]),
            f"{net}: still has a pin of {lm_ref} -- its comparator section is removed",
        )
        check(
            not any(n.ref.startswith("R") for n in nets[net]),
            f"{net}: has a resistor on it -- the pull-up left with the comparator; Task 5's receivers set the idle level",
        )
        drivers = [n for n in nets[net] if n.pintype in ("open_collector", "output", "tri_state", "power_out")]
        check(not drivers, f"{net}: has a driver pin {drivers} -- Task 5 adds the drivers, not Task 2")
    return "PD1_COMP and PD2_COMP keep their exact consumers and have no driver and no pull-up (plan Task 5 drives them)."


def _check_acc_channel_populated(nets: dict[str, list[Node]], values: dict[str, str], dnp_refs: set[str]) -> str:
    """The one live channel's own pull-up and feedback are populated (not DNP)."""
    for unit, _src, out_net, _dac, _pop in CHANNELS:
        r_pu = _find_bridging_resistor(nets, "+3V3", out_net)
        r_fb = _find_bridging_resistor(nets, out_net, f"{out_net}_FB")
        check(r_pu not in dnp_refs, f"channel {unit}'s own pull-up {r_pu}: unexpectedly marked DNP")
        check(r_fb not in dnp_refs, f"channel {unit}'s own hysteresis feedback {r_fb}: unexpectedly marked DNP")
    return "ACC_TRIG's pull-up and hysteresis feedback are populated."


def _check_acc_fb_clamp(nets: dict[str, list[Node]], values: dict[str, str], dnp_refs: set[str]) -> str:
    """ACC_TRIG_FB's negative clamp (rev B three-sided Task 4 fix rounds 1-3, ruling 159 (p)):
    the active clamp. One fitted BAV199 section, anode (pin 1) on ACC_CLAMP_OUT, cathode (pin 3)
    on ACC_CLAMP_FB, pin 2 on nothing; an OPA192 (SBOS620E p.4, DBV: 1 OUT, 2 V-, 3 +IN, 4 -IN,
    5 V+) with OUT on ACC_CLAMP_OUT, -IN on ACC_CLAMP_FB, +IN on ACC_CLAMP_LVL, V+ on +12V and
    V- on ACC_CLAMP_VN; ACC_CLAMP_FB reaching the node only through one 200 ohm (fix round 3:
    the node's capacitor is outside the loop); ACC_CLAMP_VN two Schottky drops below AGND (a
    BAT54S series pair, pin 1 on AGND, pin 2 on the rail, pin 3 open) with 4.7k to -12V and
    100 nF to AGND; ACC_CLAMP_LVL a divider of 100k from -12V and 470 to AGND; a 6.8 nF C0G
    from the node to AGND; and no diode or amplifier pin on the node itself.
    tests/hardware/test_booth_fiber.py bounds the level, the leakage, the loop's phase margin
    and the step to the sentinel."""
    fb, cfb, vn = "ACC_TRIG_FB", "ACC_CLAMP_FB", "ACC_CLAMP_VN"
    pins = {}
    for net, nodes in nets.items():
        for n in nodes:
            pins.setdefault(n.ref, {})[n.pin] = net
    old = sorted({n.ref for n in nets[fb] if values.get(n.ref) in (BAT54S_VALUE, ACC_CLAMP_DIODE_VALUE, ACC_CLAMP_AMP_VALUE)})
    check(not old, f"{fb}: {old} on the node itself; the clamp reaches it only through the isolation resistor (fix round 3)")
    check(cfb in nets, f"missing net: {cfb!r} (fix round 3: the clamp's own feedback node)")
    clamps = sorted({n.ref for n in nets[cfb] if values.get(n.ref) == ACC_CLAMP_DIODE_VALUE and n.pin == "3"})
    check(len(clamps) == 1, f"{cfb}: expected exactly 1 {ACC_CLAMP_DIODE_VALUE} cathode (pin 3), found {clamps}")
    (d,) = clamps
    check(d not in dnp_refs, f"{d}: {fb}'s clamp is DNP")
    check(pins[d].get("1") == "ACC_CLAMP_OUT", f"{d} pin 1 (anode) is on {pins[d].get('1')!r}, not ACC_CLAMP_OUT")
    check(pins[d].get("2", "unconnected-").startswith("unconnected-"), f"{d} pin 2 on {pins[d].get('2')}: the second section must carry nothing")
    amps = sorted({n.ref for n in nets["ACC_CLAMP_OUT"] if values.get(n.ref) == ACC_CLAMP_AMP_VALUE})
    check(len(amps) == 1, f"ACC_CLAMP_OUT: expected exactly 1 {ACC_CLAMP_AMP_VALUE}, found {amps}")
    (u,) = amps
    check(u not in dnp_refs, f"{u}: the clamp amplifier is DNP")
    want = {"1": "ACC_CLAMP_OUT", "2": vn, "3": "ACC_CLAMP_LVL", "4": cfb, "5": "+12V"}
    check(pins[u] == want, f"{u} ({ACC_CLAMP_AMP_VALUE}) pins {pins[u]}, expected {want}")
    others = sorted((n.ref, n.pin) for n in nets[cfb] if n.ref not in (d, u))
    check(len(others) == 1 and values.get(others[0][0]) == ACC_CLAMP_RISO_VALUE
          and set(pins[others[0][0]].values()) == {cfb, fb},
          f"{cfb}: expected only {d}, {u} and one {ACC_CLAMP_RISO_VALUE} to {fb}, found {others}")
    lvl = sorted((values.get(n.ref), {pins[n.ref][p] for p in pins[n.ref]} - {"ACC_CLAMP_LVL"})
                 for n in nets["ACC_CLAMP_LVL"] if n.ref != u)
    check(lvl == [("100k", {"-12V"}), ("470", {"AGND"})],
          f"ACC_CLAMP_LVL: expected 100k to -12V and 470 to AGND, found {lvl}")
    vns = sorted((n.ref, n.pin, values.get(n.ref)) for n in nets[vn] if n.ref != u)
    sch = [r for r, p, v in vns if v == BAT54S_VALUE and p == "2"]
    check(len(sch) == 1 and pins[sch[0]].get("1") == "AGND"
          and pins[sch[0]].get("3", "unconnected-").startswith("unconnected-"),
          f"{vn}: expected one BAT54S series pair, pin 1 on AGND, pin 2 on the rail, pin 3 open; found {vns}")
    rest = sorted((v, {pins[r][q] for q in pins[r]} - {vn}) for r, p, v in vns if r != sch[0])
    check(rest == [(ACC_CLAMP_VN_CAP_VALUE, {"AGND"}), (ACC_CLAMP_VN_R_VALUE, {"-12V"})],
          f"{vn}: expected {ACC_CLAMP_VN_R_VALUE} to -12V and {ACC_CLAMP_VN_CAP_VALUE} to AGND beside the diodes, found {rest}")
    caps = sorted(n.ref for n in nets[fb] if values.get(n.ref) == ACC_CLAMP_CAP_VALUE and set(pins[n.ref].values()) == {fb, "AGND"})
    check(len(caps) == 1, f"{fb}: expected one {ACC_CLAMP_CAP_VALUE} to AGND, found {caps}")
    return (f"{fb} clamped actively: {u} ({ACC_CLAMP_AMP_VALUE}, V- on {vn} from {sch[0]}) against ACC_CLAMP_LVL "
            f"through {d} ({ACC_CLAMP_DIODE_VALUE}) onto {cfb}, {others[0][0]} {ACC_CLAMP_RISO_VALUE} to the node, "
            f"{caps[0]} {ACC_CLAMP_CAP_VALUE} on the node outside the loop.")


def _check_lm339_pin_completeness(nets: dict[str, list[Node]], lm_ref: str) -> str:
    """All 14 physical LM339 pins carry a real net -- confirms no pin was silently
    dropped (a channel missing its own '-' or '+' input, say) even though this sheet's
    own generator wires every one of them by construction.

    ALSO asserts the supply pair itself: V+ on +12V and V- on AGND, and V- on NOTHING
    ELSE -- specifically never -12V. That is not a stylistic preference. LM339 pin 12 is
    the common emitter of all four open-collector output transistors, so it IS this
    sheet's own output LOW level; on -12V an output LOW is ~-11.9V, which reaches
    J7/GPIO20/21/25 and U11's HCT541 inputs with no series resistance and no clamp
    anywhere on the path (both rated -0.5V absolute minimum). This checker's own reason
    to exist is defects ERC cannot see, and a power_in pin on a valid, correctly-typed
    power net is never an ERC violation regardless of WHICH power net -- exactly the
    shape of the pull-up-to-+5V defect one function above. See
    gen_breakout_comparators.py's own "THE SECOND DESTROY-HARDWARE CONSTRAINT"."""
    check("+12V" in nets, "missing net: '+12V'")
    check("AGND" in nets, "missing net: 'AGND'")
    found_pins = {
        n.pin for name, nodes in nets.items() for n in nodes if n.ref == lm_ref
    }
    check(
        found_pins == LM339_ALL_PINS,
        f"{lm_ref}: expected all 14 physical pins ({sorted(LM339_ALL_PINS, key=int)}) "
        f"to carry a net, found {sorted(found_pins, key=int)} -- missing: "
        f"{sorted(LM339_ALL_PINS - found_pins, key=int)}",
    )
    check(
        any(n.ref == lm_ref and n.pin == LM339_PIN_VPOS for n in nets["+12V"]),
        f"{lm_ref}: VCC (pin {LM339_PIN_VPOS}) is not on +12V",
    )
    check(
        any(n.ref == lm_ref and n.pin == LM339_PIN_VNEG for n in nets["AGND"]),
        f"{lm_ref}: negative supply (pin {LM339_PIN_VNEG}) is not on AGND -- this pin is "
        f"the common emitter of all four open-collector outputs, so it IS this sheet's "
        f"own output LOW level; anything but AGND puts that level onto GPIO20/21/25 and "
        f"U11's HCT541 inputs directly",
    )
    vneg_nets = sorted(
        name for name, nodes in nets.items()
        if any(n.ref == lm_ref and n.pin == LM339_PIN_VNEG for n in nodes)
    )
    check(
        vneg_nets == ["AGND"],
        f"{lm_ref}: negative supply (pin {LM339_PIN_VNEG}) is on {vneg_nets} -- expected "
        f"AGND and nothing else. A NEGATIVE rail here (-12V was the original, "
        f"hardware-destroying choice) makes every open-collector output LOW ~-11.9V, "
        f"which reaches J7's own GPIO20/21/25 (pad absolute minimum -0.5V) and U11's "
        f"SN74HCT541 inputs (likewise) with no series resistance and no clamp anywhere",
    )
    return (
        f"{lm_ref}: all 14 physical pins carry a real net; V+ (pin {LM339_PIN_VPOS}) on "
        f"+12V, V- (pin {LM339_PIN_VNEG}) on AGND and on nothing else -- never a "
        f"negative rail, which would BE the output LOW level."
    )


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
    check(len(coords) > 20, f"suspiciously few distinct label coordinates found ({len(coords)}) -- is this really comparators.kicad_sch's own rendered text?")
    collisions = {k: v for k, v in coords.items() if len(v) > 1}
    check(
        not collisions,
        f"{len(collisions)} coordinate(s) in comparators.kicad_sch carry more than one "
        f"DISTINCT global-label net name -- a real electrical short between those nets: "
        f"{list(collisions.items())[:5]}",
    )
    return (
        f"No coordinate collisions: all {len(coords)} distinct global-label positions in "
        f"comparators.kicad_sch carry exactly one net name each."
    )


def _check_component_values(values: dict[str, str], lm_ref: str, dac_ref: str) -> str:
    check(values.get(lm_ref) == LM339_VALUE, f"{lm_ref}: expected Value {LM339_VALUE!r}, found {values.get(lm_ref)!r}")
    check(values.get(dac_ref) == MCP4728_VALUE, f"{dac_ref}: expected Value {MCP4728_VALUE!r}, found {values.get(dac_ref)!r}")
    return f"Component values confirmed: {lm_ref}={LM339_VALUE!r}, {dac_ref}={MCP4728_VALUE!r}."


def _check_frame_time_inputs(nets: dict[str, list[Node]], values: dict[str, str], frame_ref: str) -> str:
    """The frame-time front end, end to end, on both channels.

    Four properties here are the ones that would be silent on a scope or in ERC, and each
    is the reason this function exists rather than a restatement of the generator:

    1. THE CLAMP'S HIGH SIDE IS +5V, NOT +3V3. The strobe's HIGH is 5.0 V by construction
       (it is pulled up to +5V through 1k, FLIR's own published row). A BAT54S clamping to
       +3V3 would therefore conduct CONTINUOUSLY on every idle-high strobe -- forward-biased
       for the majority of every frame period, dragging the input below its own threshold
       and heating a SOT-23. ERC cannot see it: a diode to a valid power net is legal.

    2. THE OPEN-COLLECTOR PULL-UPS GO TO +3V3, NEVER +5V. Same destroy-hardware constraint
       the three original channels carry, and for the same reason -- these outputs reach
       GPIO26/27 directly on a module that is 3.3V and not 5V tolerant.

    3. THE PACKAGE HAS NO PIN ON DGND. gen_breakout_power.py's own checker asserts that
       EXACTLY ONE component board-wide bridges AGND and DGND (NT1, the star-point NetTie).
       This package is deliberately AGND-referenced while the signals it receives are
       DGND-referenced through their own passives; a stray DGND pin on it -- which is
       precisely what tying its spare inputs to DGND did on the first attempt -- turns a
       single-point ground into a two-point one. Asserted locally as well as globally
       because the global check names no reason, and a future edit here should fail HERE.

    4. THE INPUT CHAIN IS UNBROKEN AND IN ORDER: BNC -> 100R -> clamp node (which carries
       both the BAT54S and the 1k pull-up) -> 10k -> the comparator's own '+' pin. A
       missing 100R or a pull-up landing on the wrong side of it are both fully-connected,
       0-error netlists that behave wrongly.
    """
    check(FRAME_THR_NET in nets, f"missing net: {FRAME_THR_NET!r}")

    # The shared 2.50 V threshold: 10k/10k off +5V to DGND, DGND-referenced so it shares a
    # reference with the signal it is compared against.
    r_top = _find_bridging_resistor(nets, "+5V", FRAME_THR_NET)
    r_bot = _find_bridging_resistor(nets, FRAME_THR_NET, "DGND")
    for r_ref, leg in ((r_top, "upper"), (r_bot, "lower")):
        check(
            values.get(r_ref) == FRAME_DIVIDER_VALUE,
            f"{r_ref} (threshold divider {leg} leg): expected Value "
            f"{FRAME_DIVIDER_VALUE!r}, found {values.get(r_ref)!r} -- the two legs must "
            f"match or the threshold is not 2.50 V",
        )

    for key, unit, bnc_net, out_net in FRAME_CHANNELS:
        minus_pin, plus_pin, out_pin = LM339_UNIT_PINS[unit]
        clamp_net, fb_net = f"{out_net}_CLAMP", f"{out_net}_FB"

        # 4: BNC -> 100R -> clamp node.
        r_ser = _find_bridging_resistor(nets, bnc_net, clamp_net)
        check(
            values.get(r_ser) == FRAME_PANEL_SERIES_VALUE,
            f"{r_ser} ({key} panel series resistor): expected Value "
            f"{FRAME_PANEL_SERIES_VALUE!r}, found {values.get(r_ser)!r}",
        )
        # The 1k opto pull-up sits on the CLAMP-node side of that resistor, not the panel
        # side -- on the panel side it would pull up through 100R of extra source impedance
        # and sit outside FLIR's own published operating row.
        r_pu5 = _find_bridging_resistor(nets, "+5V", clamp_net)
        check(
            values.get(r_pu5) == FRAME_OPTO_PULLUP_VALUE,
            f"{r_pu5} ({key} opto pull-up): expected Value {FRAME_OPTO_PULLUP_VALUE!r}, "
            f"found {values.get(r_pu5)!r} -- [flir_bfs_gpio]'s 5V/1k row is the lowest low "
            f"FLIR publishes anywhere, and a STIFFER pull-up makes V_low WORSE, not better",
        )

        # 1: the clamp, and its high side.
        clamp_refs = sorted({n.ref for n in nets[clamp_net] if values.get(n.ref) == BAT54S_VALUE})
        check(
            len(clamp_refs) == 1,
            f"{clamp_net}: expected exactly 1 {BAT54S_VALUE} clamp, found {clamp_refs}",
        )
        d_ref = clamp_refs[0]
        d_nets = sorted(name for name, nodes in nets.items() if any(n.ref == d_ref for n in nodes))
        check(
            d_nets == sorted(["+5V", "DGND", clamp_net]),
            f"{d_ref} ({key} clamp): sits on {d_nets}, expected exactly "
            f"{sorted(['+5V', 'DGND', clamp_net])} -- the high side MUST be +5V. On +3V3 it "
            f"would conduct continuously against a 5.0 V idle-high strobe.",
        )

        # 4 (cont.): clamp node -> 10k -> '+' pin, and 1M feedback across the same node.
        r_hyst = _find_bridging_resistor(nets, clamp_net, fb_net)
        check(
            values.get(r_hyst) == SERIES_VALUE,
            f"{r_hyst} ({key} hysteresis series): expected Value {SERIES_VALUE!r}, found "
            f"{values.get(r_hyst)!r} -- it also bounds input current to ~40 uA when the "
            f"clamp holds the node at -0.7 V, below the LM339's own -0.3 V input abs max",
        )
        r_fb = _find_bridging_resistor(nets, out_net, fb_net)
        check(
            values.get(r_fb) == FEEDBACK_VALUE,
            f"{r_fb} ({key} hysteresis feedback): expected Value {FEEDBACK_VALUE!r}, "
            f"found {values.get(r_fb)!r}",
        )

        # The comparator's own three pins are where they are supposed to be.
        for net_name, pin, role in ((fb_net, plus_pin, "'+'"), (FRAME_THR_NET, minus_pin, "'-'"),
                                    (out_net, out_pin, "output")):
            check(
                any(n.ref == frame_ref and n.pin == pin for n in nets.get(net_name, [])),
                f"{net_name}: {frame_ref} pin {pin} ({role} of the {key} channel) is not on "
                f"it -- the frame-time channel is not wired to the section it claims",
            )

        # 2: the open-collector pull-up.
        r_pu3 = _find_bridging_resistor(nets, "+3V3", out_net)
        check(
            values.get(r_pu3) == PULLUP_VALUE,
            f"{r_pu3} ({key} output pull-up): expected Value {PULLUP_VALUE!r}, found "
            f"{values.get(r_pu3)!r}",
        )
        on_5v = [n for n in nets.get("+5V", []) if n.ref == r_pu3]
        check(
            not on_5v,
            f"{r_pu3} ({key} output pull-up, out_net={out_net!r}): also has a pin on +5V "
            f"({on_5v}) -- this output reaches GPIO26/27 directly on a 3.3V-only module",
        )

    # 3: no DGND pin anywhere on the package.
    on_dgnd = sorted({n.pin for n in nets.get("DGND", []) if n.ref == frame_ref})
    check(
        not on_dgnd,
        f"{frame_ref} has pin(s) {on_dgnd} on DGND. This package is AGND-referenced; a DGND "
        f"pin on it makes it a SECOND AGND/DGND bridge alongside NT1, the star-point "
        f"NetTie, which is what gen_breakout_power.py's own checker forbids board-wide. "
        f"Spare-section inputs go to AGND (this part's own V-), never DGND.",
    )

    # The spare sections are tied off, not floating.
    for unit in FRAME_SPARE_UNITS:
        minus_pin, plus_pin, _out_pin = LM339_UNIT_PINS[unit]
        check(
            any(n.ref == frame_ref and n.pin == plus_pin for n in nets["AGND"]),
            f"{frame_ref}: spare section {unit}'s '+' (pin {plus_pin}) is not on AGND -- an "
            f"LM339 input must never float, and AGND is this part's own V-",
        )
        check(
            any(n.ref == frame_ref and n.pin == minus_pin for n in nets[FRAME_THR_NET]),
            f"{frame_ref}: spare section {unit}'s '-' (pin {minus_pin}) is not on "
            f"{FRAME_THR_NET} -- an LM339 input must never float",
        )

    return (
        f"Frame-time inputs ({frame_ref}, {[c[0] for c in FRAME_CHANNELS]}): BNC -> "
        f"{FRAME_PANEL_SERIES_VALUE}R -> clamp node ({BAT54S_VALUE} to +5V/DGND, "
        f"{FRAME_OPTO_PULLUP_VALUE} pull-up to +5V) -> {SERIES_VALUE} -> '+', '-' on a "
        f"shared {FRAME_DIVIDER_VALUE}/{FRAME_DIVIDER_VALUE} 2.50 V divider, output "
        f"open-collector to +3V3 through {PULLUP_VALUE} and never +5V; no pin on DGND; "
        f"both spare sections tied off."
    )


def verify(nets: dict[str, list[Node]], values: dict[str, str], dnp_refs: set[str]) -> list[str]:
    summary = []
    lm_ref = _lm339_ref(nets, values)
    frame_ref = _frame_lm339_ref(nets, values)
    dac_ref = _mcp4728_ref(values)

    summary.append(_check_outputs_originate_at_comparator(nets, lm_ref))
    summary.append(_check_pullups_on_3v3_never_5v(nets, values))
    summary.append(_check_hysteresis_feedback(nets, values, dnp_refs))
    summary.append(_check_dac_drives_inverting_inputs(nets, values, lm_ref, dac_ref))
    summary.append(_check_freed_sections_tied_off(nets, values, dnp_refs, lm_ref, dac_ref))
    summary.append(_check_pd_comp_driverless(nets, values, lm_ref))
    summary.append(_check_acc_channel_populated(nets, values, dnp_refs))
    summary.append(_check_acc_fb_clamp(nets, values, dnp_refs))
    summary.append(_check_lm339_pin_completeness(nets, lm_ref))
    # The SAME supply-pin assertions on the frame-time package. V+ on +12V is what buys the
    # input common-mode headroom for a 5.0 V strobe high (on +5V the ceiling is 3.0-3.5 V and
    # the LM339 can invert its output); V- on AGND and nothing else is the common-emitter
    # constraint, identical to the original package's.
    summary.append(_check_lm339_pin_completeness(nets, frame_ref))
    summary.append(_check_frame_time_inputs(nets, values, frame_ref))
    summary.append(_check_component_values(values, lm_ref, dac_ref))
    check(
        values.get(frame_ref) == LM339_VALUE,
        f"{frame_ref}: expected Value {LM339_VALUE!r}, found {values.get(frame_ref)!r}",
    )

    # -12V is deliberately NOT in this list any more: neither LM339 consumes it (see
    # _check_lm339_pin_completeness above and gen_breakout_comparators.py's own "THE SECOND
    # DESTROY-HARDWARE CONSTRAINT"). Since Task 4 fix round 2 this sheet's -12V reaches only the
    # ACC clamp's level divider (R310) and, since fix round 3, the bias resistor of the clamp
    # amplifier's shallow V- rail (R313, ACC_CLAMP_VN); both are checked in _check_acc_fb_clamp.
    # The amplifier's output reaches ACC_TRIG_FB only through D50's anode and 200 ohm, so it can
    # source current into the node and never pull it negative. It still exists board-wide -- the analog
    # front end's own op-amps run on it -- so its presence in `nets` says nothing about
    # THIS sheet either way, which is exactly why the V- assertion above is pin-level.
    for rail in ("+12V", "+3V3", "AGND"):
        check(rail in nets, f"missing consumed rail: {rail!r}")
        check(len(nets[rail]) >= 10, f"{rail}: suspiciously small population ({len(nets[rail])} nodes)")
    summary.append("Consumed rails (+12V/+3V3/AGND -- NOT -12V) present with substantial populations.")

    return summary


# ---------------------------------------------------------------------------
# Self-test: negative controls confirming the checks above actually fire, rather than
# passing vacuously -- same convention every other checker in this project establishes.
# ---------------------------------------------------------------------------


def _assert_fails(nets, values, dnp_refs, expect_substring: str, label: str) -> str:
    try:
        verify(nets, values, dnp_refs)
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


def self_test(good_nets: dict[str, list[Node]], good_values: dict[str, str], good_dnp: set[str]) -> list[str]:
    """Negative controls. `good_nets`/`good_values`/`good_dnp` must already pass verify()
    cleanly -- each corruption below is a minimal, targeted mutation of that known-good
    structure."""
    results = []
    lm_ref = _lm339_ref(good_nets, good_values)
    frame_ref = _frame_lm339_ref(good_nets, good_values)
    dac_ref = _mcp4728_ref(good_values)

    # (1) THE central negative control this task's own brief explicitly asks for: a
    # pull-up ALSO wired to +5V -- the destroy-hardware defect. ADDS a stray +5V node for
    # the SAME reference while LEAVING its own genuine +3V3 node in place, so this
    # specifically exercises the "must NOT also be on +5V" assertion (a stray second label
    # call adds a node, it does not silently move one). The one live channel's pull-up.
    also_5v = copy.deepcopy(good_nets)
    r_pu = _find_bridging_resistor(good_nets, "+3V3", "ACC_TRIG")
    stray_node = next(n for n in good_nets["+3V3"] if n.ref == r_pu)
    also_5v.setdefault("+5V", []).append(stray_node)
    msg = _assert_fails(also_5v, good_values, good_dnp, "also has a pin on +5V", f"{r_pu} (ACC_TRIG's own pull-up) also wired to +5V")
    results.append(f"Pull-up also wired to +5V (the destroy-hardware defect, ACC_TRIG's own {r_pu}): caught -- {msg}")

    # (2) A comparator output silently missing its own real driver: ACC_TRIG's own LM339
    # node removed.
    no_driver = copy.deepcopy(good_nets)
    victim_node = next(n for n in good_nets["ACC_TRIG"] if n.ref == lm_ref)
    no_driver["ACC_TRIG"] = [n for n in no_driver["ACC_TRIG"] if n != victim_node]
    msg = _assert_fails(no_driver, good_values, good_dnp, "expected exactly 1 open_collector pin", f"ACC_TRIG's own {lm_ref} driver pin removed")
    results.append(f"Comparator output with no real driver (ACC_TRIG, {lm_ref}'s own pin removed): caught -- {msg}")

    # (3) Hysteresis feedback removed from ACC_TRIG.
    no_hyst = copy.deepcopy(good_nets)
    r_fb1 = _find_bridging_resistor(good_nets, "ACC_TRIG", "ACC_TRIG_FB")
    no_hyst["ACC_TRIG_FB"] = [n for n in no_hyst["ACC_TRIG_FB"] if n.ref != r_fb1]
    msg = _assert_fails(no_hyst, good_values, good_dnp, "expected exactly 1 resistor bridging", f"ACC_TRIG's own hysteresis feedback ({r_fb1}) dropped")
    results.append(f"Hysteresis feedback resistor dropped (ACC_TRIG, {r_fb1}): caught -- {msg}")

    # (3b) ACC_TRIG_FB's clamp: the diode dropped, its anode on AGND, the old BAT54S put back,
    # the amplifier's inputs swapped, and (fix round 3) the round-2 topology with the feedback
    # on the node itself, and the amplifier's V- back on -12V.
    no_clamp = copy.deepcopy(good_nets)
    no_clamp["ACC_CLAMP_FB"] = [n for n in no_clamp["ACC_CLAMP_FB"] if good_values.get(n.ref) != ACC_CLAMP_DIODE_VALUE]
    msg = _assert_fails(no_clamp, good_values, good_dnp, "expected exactly 1 BAV199 cathode", "ACC_TRIG_FB's clamp dropped")
    results.append(f"ACC_TRIG_FB's BAV199 clamp dropped: caught -- {msg}")
    (d_clamp,) = {n.ref for n in good_nets["ACC_CLAMP_FB"] if good_values.get(n.ref) == ACC_CLAMP_DIODE_VALUE}
    to_agnd = copy.deepcopy(good_nets)
    hit = [n for n in to_agnd["ACC_CLAMP_OUT"] if n.ref == d_clamp]
    to_agnd["ACC_CLAMP_OUT"] = [n for n in to_agnd["ACC_CLAMP_OUT"] if n.ref != d_clamp]
    to_agnd["AGND"] = list(to_agnd["AGND"]) + hit
    msg = _assert_fails(to_agnd, good_values, good_dnp, "pin 1 (anode) is on 'AGND'", f"{d_clamp}'s anode on AGND (the passive clamp)")
    results.append(f"ACC_TRIG_FB clamp's anode on AGND instead of the amplifier: caught -- {msg}")
    back = copy.deepcopy(good_nets)
    back["ACC_TRIG_FB"] = list(back["ACC_TRIG_FB"]) + [Node("D9050", "3", "", "passive")]
    msg = _assert_fails(back, good_values | {"D9050": BAT54S_VALUE}, good_dnp, "on the node itself", "the BAT54S put back")
    results.append(f"The passive BAT54S clamp put back on ACC_TRIG_FB: caught -- {msg}")
    swapped = copy.deepcopy(good_nets)
    for net in ("ACC_CLAMP_LVL", "ACC_CLAMP_FB"):
        for n in swapped[net]:
            if good_values.get(n.ref) == ACC_CLAMP_AMP_VALUE:
                n.pin = {"3": "4", "4": "3"}[n.pin]
    msg = _assert_fails(swapped, good_values, good_dnp, "OPA192IDBVR) pins", "the clamp amplifier's inputs swapped")
    results.append(f"The clamp amplifier's inputs swapped (a latch, not a clamp): caught -- {msg}")
    in_loop = copy.deepcopy(good_nets)
    moved = [n for n in in_loop["ACC_CLAMP_FB"] if good_values.get(n.ref) in (ACC_CLAMP_DIODE_VALUE, ACC_CLAMP_AMP_VALUE)]
    in_loop["ACC_CLAMP_FB"] = [n for n in in_loop["ACC_CLAMP_FB"] if n not in moved]
    in_loop["ACC_TRIG_FB"] = list(in_loop["ACC_TRIG_FB"]) + moved
    msg = _assert_fails(in_loop, good_values, good_dnp, "on the node itself", "the round-2 topology (feedback on the node)")
    results.append(f"The clamp's feedback on the node itself, C223 inside the loop: caught -- {msg}")
    deep = copy.deepcopy(good_nets)
    (u_clamp,) = {n.ref for n in good_nets["ACC_CLAMP_OUT"] if good_values.get(n.ref) == ACC_CLAMP_AMP_VALUE}
    vpin = [n for n in deep["ACC_CLAMP_VN"] if n.ref == u_clamp]
    deep["ACC_CLAMP_VN"] = [n for n in deep["ACC_CLAMP_VN"] if n.ref != u_clamp]
    deep["-12V"] = list(deep["-12V"]) + vpin
    msg = _assert_fails(deep, good_values, good_dnp, "OPA192IDBVR) pins", "the clamp amplifier's V- on -12V")
    results.append(f"The clamp amplifier's V- back on -12V (its recovery from -12.6 V): caught -- {msg}")

    # (4) ACC_TRIG's threshold loses the DAC's VOUTC: moved onto a freed output's pin, i.e.
    # the permutation the old VOUTA/VOUTB swap control caught.
    swapped_dac = copy.deepcopy(good_nets)
    dac_node = next(n for n in good_nets["ACC_TRIG_THR"] if n.ref == dac_ref)
    swapped_dac["ACC_TRIG_THR"] = [n for n in swapped_dac["ACC_TRIG_THR"] if n != dac_node]
    msg = _assert_fails(swapped_dac, good_values, good_dnp, "a permuted DAC-channel-to-comparator assignment", f"{dac_ref}'s VOUTC dropped from ACC_TRIG_THR")
    results.append(f"ACC_TRIG's threshold no longer driven by VOUTC: caught -- {msg}")

    # (5) THE other half: the live channel's own resistor accidentally marked DNP.
    over_marked = set(good_dnp)
    r_pu1 = _find_bridging_resistor(good_nets, "+3V3", "ACC_TRIG")
    over_marked.add(r_pu1)
    msg = _assert_fails(good_nets, good_values, over_marked, "unexpectedly marked DNP", f"ACC_TRIG's own real pull-up ({r_pu1}) accidentally marked DNP")
    results.append(f"Live channel's own pull-up accidentally marked DNP (ACC_TRIG, {r_pu1}): caught -- {msg}")

    # (6) Rev B three-sided, Task 2: a freed section's '+' input left floating (AGND tie removed).
    for unit in FREED_UNITS:
        _m, plus_pin, _o = LM339_UNIT_PINS[unit]
        floating = copy.deepcopy(good_nets)
        floating["AGND"] = [n for n in good_nets["AGND"] if not (n.ref == lm_ref and n.pin == plus_pin)]
        msg = _assert_fails(floating, good_values, good_dnp, "an LM339 input must never float", f"freed section {unit}: {lm_ref} pin {plus_pin} off AGND")
        results.append(f"Freed LM339 section {unit}'s '+' input left floating ({lm_ref} pin {plus_pin}): caught -- {msg}")

    # (7) PD1_COMP's comparator section put back: an open-collector LM339 pin on PD1_COMP.
    driven = copy.deepcopy(good_nets)
    driven["PD1_COMP"] = driven["PD1_COMP"] + [Node(lm_ref, "2", "OUT", "open_collector")]
    msg = _assert_fails(driven, good_values, good_dnp, "should be a lone no-connect", f"{lm_ref} pin 2 back on PD1_COMP")
    results.append(f"PD1_COMP's LM339 section put back (its output no longer a lone no-connect): caught -- {msg}")
    try:
        _check_pd_comp_driverless(driven, good_values, lm_ref)
    except CheckFailure as e:
        check("PD1_COMP: expected exactly the consumers" in str(e), f"driverless check fired with the wrong message: {e}")
        results.append(f"PD1_COMP given a driver pin (checked directly): caught -- {e}")
    else:
        raise CheckFailure("_check_pd_comp_driverless did NOT raise on a driven PD1_COMP -- passing vacuously")

    # (7b) PD2_COMP loses a consumer (U11 pin 9): the net must keep every consumer.
    lost = copy.deepcopy(good_nets)
    lost["PD2_COMP"] = [n for n in lost["PD2_COMP"] if not (n.ref == "U11" and n.pin == "9")]
    msg = _assert_fails(lost, good_values, good_dnp, "PD2_COMP: expected exactly the consumers", "U11 pin 9 dropped from PD2_COMP")
    results.append(f"PD2_COMP losing a consumer (U11 pin 9): caught -- {msg}")

    # (7c) A removed channel's part returns (the PD1 pull-up, R113; and TP16; and R190).
    for ref, val in (("R113", "2.2k"), ("TP16", "PD1_COMP_THR"), ("R190", "10k")):
        back = dict(good_values)
        back[ref] = val
        msg = _assert_fails(good_nets, back, good_dnp, "parts of the removed channels survive", f"{ref} placed again")
        results.append(f"Removed part {ref} placed again: caught -- {msg}")

    # (7d) VOUTA given a load again.
    loaded = copy.deepcopy(good_nets)
    loaded["PD1_COMP_THR"] = [Node(dac_ref, MCP4728_PIN_VOUTA, "VOUTA", "output"), Node(lm_ref, "4", "IN2-", "input")]
    loaded = {k: [n for n in v if not (n.ref == dac_ref and n.pin == MCP4728_PIN_VOUTA) or k == "PD1_COMP_THR"] for k, v in loaded.items()}
    msg = _assert_fails(loaded, good_values, good_dnp, "VOUTA", f"{dac_ref} VOUTA wired to PD1_COMP_THR again")
    results.append(f"{dac_ref} VOUTA wired to a threshold again: caught -- {msg}")

    # (8) Series resistor value drift (10k -> 1k on ACC's own series R).
    drifted = dict(good_values)
    r_ser2 = _find_bridging_resistor(good_nets, "A_ACC", "ACC_TRIG_FB")
    drifted[r_ser2] = "1k"
    msg = _assert_fails(good_nets, drifted, good_dnp, "expected Value", f"{r_ser2} (ACC's own hysteresis series resistor) value drift 10k->1k")
    results.append(f"Hysteresis series resistor value drift (10k -> 1k, ACC, {r_ser2}): caught -- {msg}")

    # (9) THE OTHER destroy-hardware defect on this sheet, and the one that was actually
    # committed: the LM339's own V- MOVED from AGND back to -12V. Simulated as a real
    # move (delete the AGND node, add the same pin to -12V) rather than an addition,
    # because that is exactly the shape of the defect -- one net label on one pin -- and
    # it must be caught by the "is it on AGND" half of the assertion.
    neg_rail = copy.deepcopy(good_nets)
    vneg_node = next(n for n in good_nets["AGND"] if n.ref == lm_ref and n.pin == LM339_PIN_VNEG)
    neg_rail["AGND"] = [n for n in neg_rail["AGND"] if n != vneg_node]
    neg_rail.setdefault("-12V", []).append(vneg_node)
    msg = _assert_fails(neg_rail, good_values, good_dnp, f"pin {LM339_PIN_VNEG}) is not on AGND", f"{lm_ref}'s own V- moved from AGND to -12V")
    results.append(f"LM339 V- on a NEGATIVE rail (the destroy-hardware defect: V- IS the output LOW level, {lm_ref} pin {LM339_PIN_VNEG}): caught -- {msg}")

    # (10) The subtler half of (9): V- correctly on AGND but ALSO shorted to -12V (a
    # stray second label, this project's own recurring defect class -- the same reason
    # negative control (1) above ADDS a +5V node rather than moving one). "On AGND" alone
    # would pass this; only the "and on nothing else" half catches it.
    also_neg = copy.deepcopy(good_nets)
    also_neg.setdefault("-12V", []).append(vneg_node)
    msg = _assert_fails(also_neg, good_values, good_dnp, "expected AGND and nothing else", f"{lm_ref}'s own V- on AGND but ALSO on -12V")
    results.append(f"LM339 V- also shorted to a negative rail ({lm_ref} pin {LM339_PIN_VNEG} on AGND AND -12V): caught -- {msg}")

    # --- Frame-time inputs (2026-08-16) ---

    # (11) THE defect this design's first attempt actually had, and the reason the check
    # exists: a DGND pin on the frame-time package, making it a SECOND AGND/DGND bridge
    # alongside NT1. Simulated exactly as it occurred -- a spare section's own '+' input
    # tied to DGND instead of to AGND (this part's own V-).
    _minus3, plus3, _out3 = LM339_UNIT_PINS[FRAME_SPARE_UNITS[0]]
    second_bridge = copy.deepcopy(good_nets)
    spare_node = next(
        n for n in good_nets["AGND"] if n.ref == frame_ref and n.pin == plus3
    )
    second_bridge["AGND"] = [n for n in second_bridge["AGND"] if n != spare_node]
    second_bridge.setdefault("DGND", []).append(spare_node)
    msg = _assert_fails(second_bridge, good_values, good_dnp, "on DGND", f"{frame_ref}'s own spare section '+' tied to DGND instead of AGND")
    results.append(f"Frame-time package given a DGND pin (a SECOND AGND/DGND bridge beside NT1 -- the defect the first attempt had, {frame_ref} pin {plus3}): caught -- {msg}")

    # (12) The frame-time clamp's high side moved from +5V to +3V3. Invisible to ERC (a
    # diode to a valid power net is legal) and invisible on a scope until the strobe idles
    # high, at which point the BAT54S conducts continuously against a 5.0 V source.
    eye_clamp_net = f"{FRAME_CHANNELS[0][3]}_CLAMP"
    d_ref = next(n.ref for n in good_nets[eye_clamp_net] if good_values.get(n.ref) == BAT54S_VALUE)
    clamp_on_3v3 = copy.deepcopy(good_nets)
    clamp_hi_node = next(n for n in good_nets["+5V"] if n.ref == d_ref)
    clamp_on_3v3["+5V"] = [n for n in clamp_on_3v3["+5V"] if n != clamp_hi_node]
    clamp_on_3v3.setdefault("+3V3", []).append(clamp_hi_node)
    msg = _assert_fails(clamp_on_3v3, good_values, good_dnp, "the high side MUST be +5V", f"{d_ref} (eye frame-time clamp) high side moved to +3V3")
    results.append(f"Frame-time clamp high side on +3V3 instead of +5V (continuous conduction against a 5.0 V idle-high strobe, {d_ref}): caught -- {msg}")

    # (13) The 1k opto pull-up moved to the PANEL side of the 100R series resistor. Fully
    # connected, 0-error, and wrong: it would pull up through an extra 100R of source
    # impedance, off FLIR's own published 5V/1k operating row.
    eye_bnc_net = FRAME_CHANNELS[0][2]
    r_pu5 = _find_bridging_resistor(good_nets, "+5V", eye_clamp_net)
    moved_pullup = copy.deepcopy(good_nets)
    pu_node = next(n for n in good_nets[eye_clamp_net] if n.ref == r_pu5)
    moved_pullup[eye_clamp_net] = [n for n in moved_pullup[eye_clamp_net] if n != pu_node]
    moved_pullup.setdefault(eye_bnc_net, []).append(pu_node)
    msg = _assert_fails(moved_pullup, good_values, good_dnp, "expected exactly 1 resistor bridging", f"{r_pu5} (eye opto pull-up) moved to the panel side of the series resistor")
    results.append(f"Opto pull-up on the panel side of the 100R (off FLIR's published operating row, {r_pu5}): caught -- {msg}")

    # (14) A frame-time output pull-up ALSO on +5V -- the destroy-hardware constraint, now
    # on the two channels that reach GPIO26/27. Same shape as control (1), different package.
    frame_out = FRAME_CHANNELS[1][3]
    r_pu3 = _find_bridging_resistor(good_nets, "+3V3", frame_out)
    frame_also_5v = copy.deepcopy(good_nets)
    frame_also_5v.setdefault("+5V", []).append(next(n for n in good_nets["+3V3"] if n.ref == r_pu3))
    msg = _assert_fails(frame_also_5v, good_values, good_dnp, "also has a pin on +5V", f"{r_pu3} ({frame_out}'s own pull-up) also wired to +5V")
    results.append(f"Frame-time output pull-up also wired to +5V (reaches GPIO26/27 on a 3.3V-only module, {r_pu3}): caught -- {msg}")

    return results


def self_test_collision(good_sch_text: str) -> str:
    """Negative control for _check_no_coordinate_collisions(): splices a SECOND global
    label's own (x, y) onto a FIRST label's coordinate and confirms the check fires on
    the resulting synthetic short."""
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


def verify_instance_paths(comp_sch_text: str, breakout_sch_text: str) -> str:
    breakout_root_uuid = find_root_uuid(breakout_sch_text)
    own_root_uuid = find_root_uuid(comp_sch_text)
    check(
        own_root_uuid != breakout_root_uuid,
        f"comparators.kicad_sch's own file-identity uuid ({own_root_uuid}) collides with "
        f"breakout.kicad_sch's root uuid ({breakout_root_uuid}) -- regenerate",
    )
    expected_prefix = find_sheet_instance_path(breakout_sch_text, breakout_root_uuid, COMPARATORS_SHEETFILE)

    paths = find_all_instance_paths(comp_sch_text)
    check(
        len(paths) >= 18,
        f"only found {len(paths)} (instances (path ...)) entries in comparators.kicad_sch "
        f"-- expected >=18 (recomputed directly against this task's own real output: 21 "
        f"placed instances -- 5 LM339 unit placements (each `sch.place(unit=N)` call is "
        f"its own instance, same as mux-intan.kicad_sch's own 8 ADG1206YRUZ) + 1 MCP4728 "
        f"+ 12 resistors (3 populated channels x 3 -- series/feedback/pullup -- + the 4th "
        f"channel's own 3 -- series (R190, populated), feedback, pullup, both DNP) + 3 "
        f"decoupling caps. No PWR_FLAG (I2C_SCL's own was deleted at Task 12, once "
        f"control-usb-i2c.kicad_sch gave it a real driver). The >=18 floor is "
        f"intentionally left below that real count so a future small edit doesn't need "
        f"this floor bumped in lockstep)",
    )
    bad = [p for p in paths if p != expected_prefix]
    check(
        not bad,
        f"{len(bad)}/{len(paths)} component instance paths in comparators.kicad_sch do not "
        f"resolve to the real ancestor chain ({expected_prefix!r}) -- e.g. found {bad[:3]!r}",
    )
    return (
        f"All {len(paths)} component instance paths in comparators.kicad_sch resolve to "
        f"the real ancestor chain {expected_prefix!r} (breakout's own root uuid + the "
        f"'comparators' sheet symbol's own uuid), not a self-referential one."
    )


def _assert_instance_paths_fail(comp_text: str, breakout_text: str, expect_substring: str, label: str) -> str:
    try:
        verify_instance_paths(comp_text, breakout_text)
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


def self_test_instance_paths(good_comp_text: str, good_breakout_text: str) -> list[str]:
    own_root_uuid = find_root_uuid(good_comp_text)
    breakout_root_uuid = find_root_uuid(good_breakout_text)
    real_prefix = find_sheet_instance_path(good_breakout_text, breakout_root_uuid, COMPARATORS_SHEETFILE)

    corrupted = good_comp_text.replace(f'(path "{real_prefix}"', f'(path "/{own_root_uuid}"', 1)
    check(
        corrupted != good_comp_text,
        "self-test setup failed: no occurrence of the expected ancestor path found to "
        "corrupt -- good_comp_text may not actually be passing verify_instance_paths() cleanly",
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
    dnp_refs = parse_dnp_refs(text)
    print(f"parsed {len(nets)} nets, {len(values)} component values, {len(dnp_refs)} DNP refs from {net_path}")
    try:
        summary = verify(nets, values, dnp_refs)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print("PASS:")
    for line in summary:
        print(f"  - {line}")

    try:
        self_test_results = self_test(nets, values, dnp_refs)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in self_test_results:
        print(f"  - {line}")

    if not DEFAULT_BREAKOUT_SCH.exists() or not DEFAULT_COMPARATORS_SCH.exists():
        print(
            f"error: {DEFAULT_BREAKOUT_SCH} and/or {DEFAULT_COMPARATORS_SCH} do not exist -- "
            f"run gen_breakout.py and gen_breakout_comparators.py first"
        )
        return 1
    breakout_sch_text = DEFAULT_BREAKOUT_SCH.read_text()
    comp_sch_text = DEFAULT_COMPARATORS_SCH.read_text()

    try:
        collision_summary = _check_no_coordinate_collisions(comp_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {collision_summary}")

    try:
        collision_self_test_msg = self_test_collision(comp_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: coordinate collision reintroduced: caught -- {collision_self_test_msg}")

    try:
        row_pitch_summary = check_row_pitch_exceeds_2pin_span(comp_sch_text, "comparators.kicad_sch")
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {row_pitch_summary}")

    try:
        row_pitch_self_test_msg = self_test_row_pitch(comp_sch_text, "comparators.kicad_sch", min_instances=10)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: row-pitch collision reintroduced: caught -- {row_pitch_self_test_msg}")

    try:
        path_summary = verify_instance_paths(comp_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {path_summary}")

    try:
        path_self_test_results = self_test_instance_paths(comp_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in path_self_test_results:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
