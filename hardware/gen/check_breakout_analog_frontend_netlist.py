"""Parse hardware/breakout's exported netlist (and, for the instance-path check the
exported netlist provably cannot answer -- see below, the raw .kicad_sch sources) and
verify the analog front-end sheet's contract nets and topology are electrically correct --
not just that ERC was silent.

Why this exists, not just ERC (same reasoning check_mule_netlist.py's,
check_breakout_power_netlist.py's, check_taskpc_digital_netlist.py's, and
check_breakout_pi_interface_netlist.py's own docstrings all give, restated because it is the
reason THIS file exists too): gen_breakout_analog_frontend.py's own lib_symbols entries are
keyed by full lib id, which resolves correctly -- but "resolves correctly" is proven
empirically per run, not guaranteed by construction for every future edit. Keyed bare, or
with a channel accidentally wired to the wrong pin, KiCad loads the file without error and
silently produces a plausible, wrong netlist. So ERC passing is necessary but not sufficient.

THE central risk this file exists to catch, named explicitly by this task's own brief: this
sheet's entire reason for existing is that every one of the 16 sources is received
DIFFERENTIALLY (sensing centre against shield/ACCESIO_AGND, not against board AGND) so that a
Faraday-cage bulkhead-bonding decision can be made or reversed later without touching the
board (spec Sec.5.6). A front end that got silently simplified into a plain AGND-referenced
buffer -- one wrong net label, invisible to ERC (still a fully-connected, 0-error netlist) --
would defeat the entire point of this sheet while looking correct at a glance. `verify()`
below re-derives, independently of gen_breakout_analog_frontend.py's own choices, exactly
which pin of which part is allowed to touch AGND directly (INA105's REF pin, the shell-bond
resistor's far end, the MIC discrete diff-amp's R4) and which pin must NOT (every difference/
transimpedance amplifier's own reference input) -- same "a checker that trusted the generator
would only be checking the generator against itself" discipline every prior checker in this
project already follows for its own contract nets.

FIX ROUND 2 (task-10b-report.md): MISC1-3's own /1//2 attenuator jumpers, previously two
INDEPENDENT Conn_01x03 headers per channel (one per leg) that fix round 1's own leg-symmetry
checks below could confirm were WIRED symmetrically but never confirm were physically
GANGED (nothing stopped the two shunts from being left in disagreeing positions -- a real
field-reconfiguration risk, not just an initial-assembly one), are now ONE Conn_02x03 header
per channel populated with a single 2-gang shorting block. `_check_misc_leg_symmetry()`'s own
checks (2), (3) below are unchanged in substance; check (1) and a NEW check (4) close the gap
fix round 1 left open by confirming both legs' own jumper headers resolve to the SAME
component reference, not merely the same topology.

FIX ROUND 3 (task-10b-report.md, this round): fix round 2's own Conn_02x03_Top_Bottom pin
assignment (row 1 = signal leg pins 1-3, row 2 = shield leg pins 4-6) assumed a physical pad
adjacency the REAL footprint (PinHeader_2x03_P2.54mm_Vertical) does not have -- confirmed by
rendering the real .kicad_mod (`kicad-cli fp export svg`) and reading its pad coordinates
directly (`hardware/gen/kicad_pcb.py`'s own `footprint_pads()`): the real part is
COLUMN-paired (pins (1,2)/(3,4)/(5,6) adjacent at the header's own 2.54mm pitch), not
row-paired the way Top_Bottom's own SCHEMATIC SYMBOL drawing suggested -- Conn_02x03_Top_
Bottom's own pin N/pin N+3 pairing sits 3.59mm apart on the diagonal, not adjacent at all.
Under fix round 2's assignment, NO shunt position on the real part achieved "both legs at
the same tap" -- worse than the leg-asymmetry defect fix round 1 closed out.
`gen_breakout_analog_frontend.py` now uses Conn_02x03_Odd_Even with pins INTERLEAVED
(column A = pins 1,3,5 = signal leg's own raw/div/mid, column B = pins 2,4,6 = shield leg's),
matching the real footprint's actual geometry; `_check_header_pin_roles()`'s own calls below
are updated to the new pin numbers, and a NEW check, `verify_footprint_pad_adjacency()`
(bottom of this file, parallel to `verify_instance_paths()`), reads the real footprint's pad
geometry directly and asserts the pin pairs this generator relies on being physically
bridgeable actually are -- closing the process gap (nothing in this toolchain previously
read footprint geometry at all; ERC and every netlist-based check, including every other one
in this file, can only ever see electrical connectivity, which is orthogonal to a jumper
header's physical pad layout by construction), not just this one instance.

Regenerate the netlist this reads via:
    kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net \\
        hardware/breakout/breakout.kicad_sch

Usage:
    python3 hardware/gen/check_breakout_analog_frontend_netlist.py [path/to/breakout.net]

Exits 0 and prints a summary if every check (including the self-tests) passes; exits 1 with
a description of the first failure otherwise.
"""
from __future__ import annotations

import copy
import math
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
# DNP state is needed as of finding F3: the TIA feedback network now has a populated
# resistor AND a DNP gain-trim position in parallel, and only the populate decision
# tells them apart.
from check_breakout_comparators_netlist import parse_dnp_refs  # noqa: E402
from kicad_pcb import footprint_pads  # noqa: E402
from kicad_sch import (  # noqa: E402
    find_all_instance_paths,
    find_root_uuid,
    find_sheet_instance_path,
)

DEFAULT_NET_PATH = Path("/tmp/breakout.net")
DEFAULT_BREAKOUT_SCH = Path(__file__).resolve().parent.parent / "breakout" / "breakout.kicad_sch"
DEFAULT_AF_SCH = DEFAULT_BREAKOUT_SCH.parent / "sheets" / "analog-frontend.kicad_sch"
ANALOG_FRONTEND_SHEETFILE = "sheets/analog-frontend.kicad_sch"  # exactly as breakout.kicad_sch's
# own Sheetfile property spells it -- must match gen_breakout_analog_frontend.py's own constant.

# ---------------------------------------------------------------------------
# Channel classification -- spec Sec.3.2's "16 sources" table, redefined here from the spec
# rather than imported from the generator's own CONTRACT_NETS_PRODUCED/ACCESIO_MAP/etc, same
# independence discipline every other checker in this project already follows for GPIO maps,
# physical pin tables, and the like.
# ---------------------------------------------------------------------------
ALL_16_NETS = [
    "A_EYE_LX", "A_EYE_LY", "A_EYE_RX", "A_EYE_RY", "A_EYE_LP", "A_EYE_RP",
    "A_PD1", "A_PD2", "A_AMB", "A_ACC", "A_JOY_X", "A_JOY_Y", "A_MIC",
    "A_MIC2", "A_MISC2", "A_MISC3",
]
assert len(ALL_16_NETS) == 16
# REV B THREE-SIDED, TASK 2: A_MISC1 is gone and A_MIC2 takes its place in the contract.

ACCESIO_CHANNELS = ["A_EYE_LX", "A_EYE_LY", "A_EYE_RX", "A_EYE_RY", "A_EYE_LP", "A_EYE_RP"]
# The eight channels the booth-fiber DAC drives (AMD2 goal 2): each has a `<src>_DAC` input net
# and no cable, clamp, series 1k, shield net or shield leg.
DAC_CHANNELS = ["A_MIC", "A_MIC2", "A_ACC", "A_JOY_X", "A_JOY_Y", "A_PD1", "A_PD2", "A_AMB"]
DAC_NETS = [f"{n}_DAC" for n in DAC_CHANNELS]
assert len(DAC_CHANNELS) == 8 and all(n in ALL_16_NETS for n in DAC_CHANNELS)

PHOTODIODE_CHANNELS = ["A_PD1", "A_PD2"]
MIC_CHANNELS = ["A_MIC", "A_MIC2"]
# The two internal line-out taps: AO 1 (right) -> MISC2 after R222, AO 0 (left) -> MISC3 after
# R221, each against AO_GND_TPC (AMD2 goal 3). The nets keep their rev A `_BNC` names.
MISC_CHANNELS = ["A_MISC2", "A_MISC3"]  # the only 2 of 16 with a jumper-selectable divider
MISC_TAP_NET = {"A_MISC2": "AO_R_BNC", "A_MISC3": "AO_L_BNC"}
MISC_TAP_SERIES = {"A_MISC2": "R222", "A_MISC3": "R221"}
AO_GND_NET = "AO_GND_TPC"
assert all(n in ALL_16_NETS for n in MISC_CHANNELS)
DIVIDER_R_VALUE = "10.0k 0.1%"  # both legs' /1//2 divider UPPER resistors (fix round 1) --
# must match EXACTLY between legs, or a shield disturbance leaks through in /2 mode again.
DIVIDER_LOWER_R_VALUE = "19.6k 0.1%"  # both legs' LOWER resistors (R69/R71/R75/R77),
# rev B Task 3 (ECO row 2): with the shield 1k in, /2 comes out at 0.4997 (rev A's 10.0k: 0.395).
SHIELD_LEG_R_VALUE = "1k"  # rev B Task 3 (ECO row 1): one 1k in each ACCESIO channel's shield
# leg, ahead of the -In pin (CMRR 34 dB -> 86 dB, SPICE REPORT.md 2.2). Restated here from the
# ECO, not imported from the generator. The seven BNC-fed channels' legs (R231-R237) are gone.
SHIELD_LEG_REFS = {f"R{n}" for n in range(225, 231)}  # R225-R230, the six eye channels
MIC_R47_VALUE = "10.0k 0.1%"  # fix round 1: 10.0k / (10.0k + 10.0k) = 1/2 once the 1k series resistor
# left, so the stage gain is 1.000; it was 11.0k while the 1k stood ahead of it (gain 1.048 without it).
# The line-out taps' two legs carry matched 1k source resistances (fix round 1): the signal leg's R221/R222,
# the shield leg's R274/R275 on the {name}_AOG net, so the INA105's bridge stays balanced.
TAP_LEG_R_VALUE = "1k"
MISC_SHIELD_LEG_REF = {"A_MISC2": "R274", "A_MISC3": "R275"}
# AMD1 goal 1, restated from the design (not imported): 20 kHz.
MIC_SK1_R_VALUE = "7.32k 0.1%"   # R48, R49 and mic 2's twins
MIC_SK2_R_VALUE = "14.0k 0.1%"   # R50, R51 and mic 2's twins
MIC_SK_CAPS = {"1.2nF C0G", "1.0nF C0G", "1.5nF C0G", "220pF C0G"}
# Task 5c (ruling 174), restated from the design (not imported): the photodiodes' filter is a
# unity-gain Sallen-Key around the NI buffer: Ra 10k (R39/R41), Ca 1nF C0G to `{name}_NI_BUF`
# (C49/C51), then Rb 15k (R357/R358) and Cb 470pF C0G (C265/C266). Until Task 5c, 1.6k and 6.8nF
# to AGND.
PD_FILTER_R_VALUE = "10k"
PD_FILTER_C_VALUE = "1nF C0G"
# Rev B task 5b item 5 (ruling 162 (f)), restated from the design (not imported): the photodiodes'
# second pole behind R39/C49 (R41/C51), and the Sallen-Key between each DAC-fed INA105 channel's
# `{name}_DAC` and its +In (`{name}_RCF`), all four on one OPA4192.
PD_POLE2_R_VALUE = "15k"
PD_POLE2_C_VALUE = "470pF C0G"
RCF_R_VALUE = "10k"
RCF_CA_VALUE = "2.2nF C0G"   # Ra/Rb node to the output
RCF_CB_VALUE = "1nF C0G"     # + input to AGND
RCF_OPAMP_VALUE = "OPA4192IDR"
# Rev B three-sided Task 5d (ruling 178 (a), (b)), restated from the ruling (not imported): the
# lever's and the button's reconstruction, the joysticks' Sallen-Key values, on units 1 and 2 of
# one OPA4192 (U118): (unit, +, -, out). Units 3 and 4 are tied off: + on AGND, - on the output,
# on their own net. The stage's input is Ra alone, besides the gate switch's D pin.
LEVER_BUTTON_SK = {"A_LEVER": ("1", "3", "2", "1"), "A_BUTTON": ("2", "5", "6", "7")}
LEVER_BUTTON_SPARE = {"RCF5D_SPARE3_FB": ("10", "9", "8"), "RCF5D_SPARE4_FB": ("12", "13", "14")}


def _inn_net(name: str) -> str:
    """The net the INA105's -In pin (or, for MISC, the shield-leg divider) hangs off:
    A_EYE_xx_INN on the six eye channels, one 1k past ACCESIO_AGND."""
    return f"{name}_INN"


# The 12 channels whose input stage is a plain INA105 unity-gain difference receiver: the six
# eyes, the four DAC-fed ones (ACC, JOY_X, JOY_Y, AMB) and the two line-out taps.
PLAIN_DIFFAMP_CHANNELS = (
    ACCESIO_CHANNELS + ["A_AMB", "A_ACC", "A_JOY_X", "A_JOY_Y"] + MISC_CHANNELS
)
assert len(PLAIN_DIFFAMP_CHANNELS) == 12
# DAC-fed INA105 channels: + on `{name}_DAC`, - on AGND.
DAC_INA_CHANNELS = ["A_AMB", "A_ACC", "A_JOY_X", "A_JOY_Y"]

# Real TI INA105 datasheet pinout (SOIC-8/DIP-8, standard unity-gain application circuit) --
# re-derived from the part's own datasheet-standard pin assignment, not imported from the
# generator's own placement code. REF is the ONLY pin of this part legitimately tied to AGND
# (plus, on the DAC-fed channels, the - input, which has nothing to reject: AGND is its reference).
INA105 = {"ref_pin": "1", "minus": "2", "plus": "3", "vneg": "4", "sense": "5", "out": "6", "vpos": "7"}

def _refs_on(nets: dict[str, list[Node]], net: str) -> set[str]:
    return {n.ref for n in nets.get(net, [])}


def _nodes_on(nets: dict[str, list[Node]], net: str, ref: str) -> list[Node]:
    return [n for n in nets.get(net, []) if n.ref == ref]


def _find_bridging_resistor(nets: dict[str, list[Node]], net_a: str, net_b: str) -> str:
    """The single R-prefixed reference with one pin on net_a and the other on net_b --
    same "identify by walking two known nets" technique every checker in this project uses
    (e.g. check_breakout_pi_interface_netlist.py's own GPIO0/1 series-resistor check).
    """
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
# Checks
# ---------------------------------------------------------------------------


def _check_16_contract_nets(nets: dict[str, list[Node]]) -> str:
    for name in ALL_16_NETS:
        check(name in nets, f"missing contract net: {name!r}")
        check(len(nets[name]) >= 2, f"{name}: suspiciously small, only {nets[name]}")
    check(
        not any("MISC1" in n for n in nets),
        f"a net with MISC1 in its name survives: {sorted(n for n in nets if 'MISC1' in n)}",
    )
    return "All 16 A_* contract nets present and populated (>=2 nodes each); no MISC1 net."


def _check_bnc_shell_bonds(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """The ACCESIO connector's 19-pin AGND bundle is bonded to board AGND through one 10R
    (spec Sec.5.6: "the same class of ground offset" as a bulkhead-bonded shield). Rev B
    three-sided, Task 2: the ten BNC channels' own 10R shell bonds are gone, because no
    BNC reaches them; this checks the ACCESIO bond and that no BNC shield net is left."""
    leftovers = sorted(n for n in nets if n.endswith("_SHLD") or n.endswith("_SHLD_IN"))
    check(
        not leftovers,
        f"shield nets of the removed coax side survive: {leftovers} -- no cable reaches the "
        f"DAC-fed channels or the line-out taps any more (rev B three-sided, Task 2)",
    )
    r_ref = _find_bridging_resistor(nets, "ACCESIO_AGND", "AGND")
    check(
        values.get(r_ref) == "10",
        f"ACCESIO_AGND: bond resistor {r_ref} should be '10' (ohms), found {values.get(r_ref)!r}",
    )
    accesio_agnd_pins = {n.pin for n in nets["ACCESIO_AGND"] if n.ref.startswith("J")}
    check(
        len(accesio_agnd_pins) == 19,
        f"ACCESIO_AGND: expected all 19 of the connector's own AGND pins present, found {len(accesio_agnd_pins)}",
    )
    return (
        "No BNC shield net survives; the ACCESIO connector's 19-pin AGND bundle is bonded "
        "to AGND through a dedicated 10R resistor."
    )


def _check_shield_legs(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Rev B Task 3 (ECO row 1): every one of the six ACCESIO channels has exactly one 1k
    between ACCESIO_AGND and the net its -In side hangs off. R225-R230. The seven BNC-fed
    channels' legs (R231-R237) left with the coax side."""
    legs = []
    for name in ACCESIO_CHANNELS:
        inn = _inn_net(name)
        check(inn in nets, f"{name}: no net {inn!r} -- the shield leg is not cut")
        r_ref = _find_bridging_resistor(nets, "ACCESIO_AGND", inn)
        check(
            values.get(r_ref) == SHIELD_LEG_R_VALUE,
            f"{name}: shield-leg resistor {r_ref} should be {SHIELD_LEG_R_VALUE!r}, found {values.get(r_ref)!r}",
        )
        legs.append(r_ref)
    check(
        len(set(legs)) == 6 and set(legs) == SHIELD_LEG_REFS,
        f"expected the 6 shield-leg resistors to be R225-R230, found {sorted(legs)}",
    )
    gone = sorted(r for r in (f"R{n}" for n in range(231, 238)) if r in values)
    check(not gone, f"shield-leg resistors of the removed coax side survive: {gone}")
    return "All 6 ACCESIO INA105 channels have one 1k in the shield leg (R225-R230); R231-R237 are gone."


ACCESIO_CONNECTOR_VALUE_MARKER = "ACCES I/O USB-AO16-8A mating DB37"
ACCESIO_SHELL_NET = "ACCESIO_SHELL"
ACCESIO_SHELL_PIN = "SH"       # Connector_Dsub DSUB-37 "...Housed_MountingHolesOffset11.32mm":
                               # its two shell/mounting pads are both named "SH"
ACCESIO_SHELL_R_VALUE = "0R/10R"


def _check_accesio_shell(nets: dict[str, list[Node]], values: dict[str, str],
                         dnp_refs: set[str] | None) -> str:
    """The DB37's metal shell lands on its OWN net, and that net reaches AGND through
    exactly one resistor position, which is DNP -- ruling R2.

    What each assertion rules out:
      - the shell pin on no net at all: the as-built state, the one connector shell on
        this board that landed nowhere;
      - the shell merged into ACCESIO_AGND or AGND: a bond committed in copper, which is
        the decision the ruling deliberately leaves to bring-up (the cable runs to a
        separate mains-powered PC);
      - anything else on the shell net: it is one connector pin and one resistor pad;
      - the position populated by default: DNP is the ruling's default, 0R and 10R are
        its bring-up options, and the value string must say so for the BOM.
    """
    conn = [r for r, v in values.items() if v.startswith(ACCESIO_CONNECTOR_VALUE_MARKER)]
    check(len(conn) == 1, f"expected exactly 1 ACCESIO DB37 connector, found {conn}")
    j_ref = conn[0]
    shell_nets = sorted(name for name, nl in nets.items()
                        if any(n.ref == j_ref and n.pin == ACCESIO_SHELL_PIN for n in nl))
    check(
        shell_nets == [ACCESIO_SHELL_NET],
        f"{j_ref} shell (pin {ACCESIO_SHELL_PIN!r}) expected on its own net "
        f"{ACCESIO_SHELL_NET!r}, found {shell_nets or 'no net at all'} -- ruling R2: the "
        f"shell gets a net of its own and ONE selectable resistor position to AGND",
    )
    r_ref = _find_bridging_resistor(nets, ACCESIO_SHELL_NET, "AGND")
    on_shell = sorted((n.ref, n.pin) for n in nets[ACCESIO_SHELL_NET])
    check(
        {ref for ref, _pin in on_shell} == {j_ref, r_ref} and len(on_shell) == 2,
        f"{ACCESIO_SHELL_NET}: expected exactly {j_ref}'s shell pin and one pad of {r_ref}, "
        f"found {on_shell} -- anything else on this net is a second bond nobody chose",
    )
    check(
        values.get(r_ref) == ACCESIO_SHELL_R_VALUE,
        f"{r_ref} (DB37 shell position) should carry the value note "
        f"{ACCESIO_SHELL_R_VALUE!r} -- the ruling's two populate options -- found "
        f"{values.get(r_ref)!r}",
    )
    if dnp_refs is not None:
        check(
            r_ref in dnp_refs,
            f"{r_ref} (DB37 shell position) must be DNP by default -- ruling R2 leaves "
            f"the shell bond to bring-up; populated in the drawing, it is a bond in copper",
        )
    return (
        f"DB37 shell (ruling R2): {j_ref} pin {ACCESIO_SHELL_PIN!r} on its own net "
        f"{ACCESIO_SHELL_NET}, one resistor position {r_ref} ({ACCESIO_SHELL_R_VALUE!r}) "
        f"to AGND"
        + (", DNP." if dnp_refs is not None else " (DNP state not checked: no DNP data supplied).")
    )


def _check_header_pin_roles(
    nets: dict[str, list[Node]], raw_net: str, mid_net: str, div_net: str,
    raw_pin: str, div_pin: str, mid_pin: str, label: str,
) -> str:
    """Confirm ONE shunt-jumper header genuinely implements "raw_pin = raw node direct,
    div_pin = COMMON (to the amplifier), mid_pin = /2 tap" across raw_net/div_net/mid_net --
    not just three nets that happen to share a component reference. Used by
    _check_misc_leg_symmetry() for BOTH legs of every MISC channel, with DIFFERENT pin
    numbers per leg since fix round 2 (task-10b-report.md) merged what were two separate
    Conn_01x03 headers (each its own pins 1/2/3) into ONE Conn_02x03 header. Fix round 3
    (task-10b-report.md, this round) corrected the pin map itself: the header is
    Conn_02x03_Odd_Even, column A (pins 1,3,5) carries the signal leg and column B (pins
    2,4,6) the shield leg -- see gen_breakout_analog_frontend.py's own _atten_leg_pair()
    docstring for the full rationale (fix round 2's original row-based
    Conn_02x03_Top_Bottom assignment assumed a pin adjacency the real footprint does not
    have -- see verify_footprint_pad_adjacency() below). Written generically (raw/mid/div,
    not "clamp/shield") so it applies identically to either leg, whatever its own pin
    numbers are.
    """
    j_raw = {n.ref for n in nets.get(raw_net, []) if n.ref.startswith("J")}
    j_mid = {n.ref for n in nets.get(mid_net, []) if n.ref.startswith("J")}
    j_div = {n.ref for n in nets.get(div_net, []) if n.ref.startswith("J")}
    common = j_raw & j_mid & j_div
    check(
        len(common) == 1,
        f"{label}: expected exactly 1 shunt-jumper header spanning {raw_net!r}/{div_net!r}/"
        f"{mid_net!r}, found {common} (raw={j_raw}, div={j_div}, mid={j_mid})",
    )
    jref = next(iter(common))
    check(any(n.ref == jref and n.pin == raw_pin for n in nets[raw_net]), f"{label}: header {jref}'s pin {raw_pin} is not on {raw_net!r}")
    check(any(n.ref == jref and n.pin == div_pin for n in nets[div_net]), f"{label}: header {jref}'s pin {div_pin} is not on {div_net!r}")
    check(any(n.ref == jref and n.pin == mid_pin for n in nets[mid_net]), f"{label}: header {jref}'s pin {mid_pin} is not on {mid_net!r}")
    return jref


def _check_misc_leg_symmetry(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Leg-to-leg gain symmetry on the two jumper-selectable channels (MISC2, MISC3), closed
    in fix round 1 and carried through every later round: BOTH legs divide by the same ratio,
    checked four ways so a regression cannot slip through any one of them alone:

    (1) The INA105's own "+"/"-" pins are fed by EACH leg's own divider COMMON pin.
    (2) Both legs' divider resistors (4 total) carry the IDENTICAL matched value.
    (3) Each leg's header genuinely implements the "raw/common/tap" jumper topology
        (via _check_header_pin_roles()).
    (4) Both legs' headers are the SAME physical component, one Conn_02x03_Odd_Even with a
        single 2-gang shorting block (column A = signal leg pins 1,3,5; column B = shield
        leg pins 2,4,6), so the two legs' positions cannot disagree.

    REV B THREE-SIDED, TASK 2 (AMD2 goal 3): these two channels are the internal line-out
    taps. Their signal leg's raw node is the AO net after R222 (MISC2, AO 1, right) or R221
    (MISC3, AO 0, left), and their shield leg's raw node is AO_GND_TPC, reached through R274 /
    R275 on `{name}_AOG`. The BNC, clamp and 10 ohm shell bond are gone. Fix round 1: the signal
    leg's R221/R222 and the shield leg's R274/R275 are both 1k, so the legs' source resistances
    match (with 0 ohm in the shield leg the INA105's bridge was unbalanced: /2 0.5213, CMRR about
    47.6 dB against the AO GND to AGND offset).
    """
    for name in MISC_CHANNELS:
        raw_net = MISC_TAP_NET[name]
        mid_net, div_net = f"{name}_MID", f"{name}_DIV"
        shld_net = f"{name}_AOG"
        shld_mid_net, shld_div_net = f"{name}_SHLD_MID", f"{name}_SHLD_DIV"
        for n in (raw_net, mid_net, div_net, shld_net, shld_mid_net, shld_div_net):
            check(n in nets, f"{name}: missing net {n!r} (expected a leg-symmetric /1//2 divider structure, fix round 1)")
        # The tap net is one 1k (R221/R222) from the task-PC AO pin and the divider/header, nothing
        # else: no BNC, no clamp. The shield leg is its mirror, one 1k from AO_GND_TPC.
        check(values.get(MISC_TAP_SERIES[name]) == TAP_LEG_R_VALUE, f"{name}: {MISC_TAP_SERIES[name]} should be {TAP_LEG_R_VALUE!r}, found {values.get(MISC_TAP_SERIES[name])!r}")
        r_leg = _find_bridging_resistor(nets, AO_GND_NET, shld_net)
        check(r_leg == MISC_SHIELD_LEG_REF[name], f"{name}: the shield leg's resistor is {r_leg}, expected {MISC_SHIELD_LEG_REF[name]}")
        check(
            values.get(r_leg) == values.get(MISC_TAP_SERIES[name]) == TAP_LEG_R_VALUE,
            f"{name}: the legs' source resistances differ ({MISC_TAP_SERIES[name]}={values.get(MISC_TAP_SERIES[name])!r}, "
            f"{r_leg}={values.get(r_leg)!r}) -- an unbalanced INA105 bridge (CMRR about 47 dB, /2 at 0.5213)",
        )
        refs_on_tap = sorted(_refs_on(nets, raw_net))
        check(
            MISC_TAP_SERIES[name] in refs_on_tap
            and not any(values.get(r, "").startswith(("BAT54S", "BAV199", "Dual panel BNC")) for r in refs_on_tap),
            f"{name}: expected {raw_net!r} to carry {MISC_TAP_SERIES[name]} and the divider, with no "
            f"BNC or clamp, found {refs_on_tap}",
        )

        ina_refs = {n.ref for n in nets[name] if values.get(n.ref) == "INA105KU"}
        check(len(ina_refs) == 1, f"{name}: expected exactly 1 INA105KU driving this net, found {ina_refs}")
        ina_ref = next(iter(ina_refs))

        plus_here = [n for n in nets[div_net] if n.ref == ina_ref and n.pin == INA105["plus"]]
        check(
            len(plus_here) == 1,
            f"{name}: {ina_ref}'s own '+' pin is not fed by the SIGNAL leg's own divider "
            f"common ({div_net!r})",
        )
        minus_here = [n for n in nets[shld_div_net] if n.ref == ina_ref and n.pin == INA105["minus"]]
        check(
            len(minus_here) == 1,
            f"{name}: {ina_ref}'s own '-' pin is not fed by the SHIELD leg's own divider "
            f"common ({shld_div_net!r}) -- if it is wired to {shld_net!r} directly instead, "
            f"this is the ORIGINAL leg-asymmetry defect (fix round 1): the shield leg "
            f"bypasses its own attenuation while the signal leg still divides, so a shield "
            f"disturbance is no longer fully cancelled in /2 mode",
        )

        leg_resistors = {
            "signal-hi (tap->mid)": _find_bridging_resistor(nets, raw_net, mid_net),
            "signal-lo (mid->AGND)": _find_bridging_resistor(nets, mid_net, "AGND"),
            "shield-hi (AO GND->mid)": _find_bridging_resistor(nets, shld_net, shld_mid_net),
            "shield-lo (mid->AGND)": _find_bridging_resistor(nets, shld_mid_net, "AGND"),
        }
        for leg, rref in leg_resistors.items():
            want = DIVIDER_LOWER_R_VALUE if "-lo" in leg else DIVIDER_R_VALUE
            check(
                values.get(rref) == want,
                f"{name}: {leg} divider resistor {rref} should be {want!r} "
                f"(matched across both legs so a shield disturbance still cancels in /2 "
                f"mode), found {values.get(rref)!r}",
            )

        sig_jref = _check_header_pin_roles(nets, raw_net, mid_net, div_net, "1", "3", "5", f"{name} signal leg")
        shld_jref = _check_header_pin_roles(nets, shld_net, shld_mid_net, shld_div_net, "2", "4", "6", f"{name} shield leg")
        check(
            sig_jref == shld_jref,
            f"{name}: signal-leg jumper header ({sig_jref}) and shield-leg jumper header "
            f"({shld_jref}) are NOT the same component. Fix round 2's entire point is that "
            f"ONE physical Conn_02x03 header carries both legs, populated with a single "
            f"2-gang shorting block, so the two legs' own jumper positions CANNOT disagree "
            f"-- two different refs here means fix round 1's own original defect (two "
            f"independently-settable jumpers) is back.",
        )

    return (
        f"Both /1//2-switchable channels (MISC2, MISC3: the line-out taps) confirmed leg-"
        f"symmetric: the tap and AO_GND_TPC each feed the INA105 through their own matched "
        f"({DIVIDER_R_VALUE} over {DIVIDER_LOWER_R_VALUE}) divider, selected by ONE mechanically-ganged "
        f"Conn_02x03_Odd_Even jumper header per channel (signal leg on pins 1,3,5, shield "
        f"leg on pins 2,4,6, the SAME physical component) -- so /2 mode divides both legs "
        f"equally in either jumper position, and the two legs' jumper positions cannot disagree."
    )


def _check_no_direct_agnd_reference(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Where each stage's differential-reference input sits, three shapes (a checker asserting
    only one would miss defects in the others):

    (1) The six ACCESIO eyes and the two line-out taps are still received DIFFERENTIALLY
        against a cable-side reference: the INA105's "-" pin must be on its own reference node
        (A_EYE_xx_INN, or the tap's SHLD_DIV) and must NOT be AGND (spec Sec.5.6). Pin 1 (REF)
        is the one pin allowed on AGND.
    (2) The four DAC-fed INA105 channels (AMB, ACC, JOY_X, JOY_Y; rev B three-sided, Task 2)
        have nothing to reject, so the opposite holds: "+" is on `{name}_RCF` (the DAC's
        reconstruction filter, task 5b item 5) and "-" IS AGND.
    (3) The two mics' discrete difference receivers: the + leg's resistor (R44 / its twin)
        joins `{name}_DAC` to the non-inverting node, and the - leg's (R46 / its twin) joins
        AGND to the inverting node.
    """
    for name in PLAIN_DIFFAMP_CHANNELS:
        out_refs = {n.ref for n in nets[name] if values.get(n.ref) == "INA105KU"}
        check(len(out_refs) == 1, f"{name}: expected exactly 1 INA105KU driving this net, found {out_refs}")
        ref = next(iter(out_refs))
        agnd_nodes = _nodes_on(nets, "AGND", ref)
        check(
            any(n.pin == INA105["ref_pin"] for n in agnd_nodes),
            f"{name}: {ref}'s own REF pin (1) is not on AGND -- its output would not land "
            f"in the AGND domain",
        )
        if name in DAC_INA_CHANNELS:
            check(
                any(n.pin == INA105["minus"] for n in agnd_nodes),
                f"{name}: {ref}'s own '-' pin must be AGND (a DAC-fed channel has no cable "
                f"reference) -- rev B three-sided, Task 2",
            )
            plus = [n for n in nets.get(f"{name}_RCF", []) if n.ref == ref and n.pin == INA105["plus"]]
            check(len(plus) == 1, f"{name}: {ref}'s own '+' pin is not on {name}_RCF (the reconstruction filter's output)")
            continue
        check(
            not any(n.pin == INA105["minus"] for n in agnd_nodes),
            f"{name}: {ref}'s own '-' pin (reference input) is wired directly to AGND -- "
            f"it must reference its own shield/ACCESIO_AGND node instead (spec Sec.5.6); "
            f"this would defeat the whole point of receiving this channel differentially",
        )
        expected_ref_node = f"{name}_SHLD_DIV" if name in MISC_CHANNELS else _inn_net(name)
        minus_net_nodes = [n for n in nets.get(expected_ref_node, []) if n.ref == ref and n.pin == INA105["minus"]]
        check(
            len(minus_net_nodes) == 1,
            f"{name}: {ref}'s own '-' pin is not on its expected reference node "
            f"{expected_ref_node!r}",
        )

    for name in MIC_CHANNELS:
        dap, dan, dac = f"{name}_DAP", f"{name}_DAN", f"{name}_DAC"
        for net in (dap, dan, dac):
            check(net in nets, f"missing net: {net!r}")
        dap_opamp_pins = [n for n in nets[dap] if values.get(n.ref, "").startswith("OPA4197")]
        check(
            len(dap_opamp_pins) == 1 and dap_opamp_pins[0].pintype == "input",
            f"{dap}: expected exactly 1 OPA4197xD 'input'-typed pin (the diff-amp's own "
            f"non-inverting input), found {dap_opamp_pins}",
        )
        r_plus = _find_bridging_resistor(nets, dac, dap)
        r_minus = _find_bridging_resistor(nets, "AGND", dan)
        check(
            values.get(r_plus) == "10.0k 0.1%" and values.get(r_minus) == "10.0k 0.1%",
            f"{name}: the + leg ({r_plus}) and - leg ({r_minus}) resistors should be 10.0k 0.1%",
        )
        r47 = _find_bridging_resistor(nets, dap, "AGND")
        check(values.get(r47) == MIC_R47_VALUE, f"{r47} ({name} + leg to AGND) should be {MIC_R47_VALUE!r}, found {values.get(r47)!r}")
    check(
        _find_bridging_resistor(nets, "A_MIC_DAC", "A_MIC_DAP") == "R44"
        and _find_bridging_resistor(nets, "AGND", "A_MIC_DAN") == "R46",
        "A_MIC is not non-inverting from its DAC: R44 should join A_MIC_DAC to A_MIC_DAP and R46 "
        "AGND to A_MIC_DAN",
    )
    return (
        "ACCESIO eyes and the line-out taps keep a cable-side reference on the INA105's '-' pin "
        "(never AGND); the four DAC-fed INA105 channels have '+' on <src>_DAC and '-' on AGND; "
        "both mics' difference receivers take <src>_DAC on the + leg and AGND on the - leg."
    )


def _check_photodiode_tia_topology(nets: dict[str, list[Node]], values: dict[str, str],
                                   dnp_refs: set[str] | None = None) -> str:
    """The photodiode stages after rev B three-sided, Task 2 (AMD2 goal 5): the TIAs are gone
    and what is left is the DAC's reconstruction filter, since Task 5c (ruling 174) a unity-gain
    Sallen-Key around the NI buffer. For each of A_PD1/A_PD2: `{name}_DAC` -> Ra 10k ->
    `{name}_RC1`, Ca 1nF C0G from `{name}_RC1` to `{name}_NI_BUF` (the buffer's follower output,
    analog-ni), then Rb 15k -> `name` (the buffer's + input) and Cb 470pF C0G -> AGND, and nothing
    else on those nets except the filter and the downstream consumers. U22 (OPA2197), the
    feedback R/C, the DNP trim positions and the clamp are gone."""
    for name in PHOTODIODE_CHANNELS:
        dac, rc1, buf = f"{name}_DAC", f"{name}_RC1", f"{name}_NI_BUF"
        check(dac in nets and rc1 in nets and name in nets and buf in nets,
              f"missing net: {dac!r}, {rc1!r}, {name!r} or {buf!r}")
        for a, b, rv, cnet, cend, cv in ((dac, rc1, PD_FILTER_R_VALUE, rc1, buf, PD_FILTER_C_VALUE),
                                         (rc1, name, PD_POLE2_R_VALUE, name, "AGND", PD_POLE2_C_VALUE)):
            r_ref = _find_bridging_resistor(nets, a, b)
            check(
                values.get(r_ref) == rv,
                f"{name}: reconstruction resistor {r_ref} ({a} -> {b}) should be {rv!r}, found {values.get(r_ref)!r}",
            )
            c_refs = ({n.ref for n in nets[cnet] if n.ref.startswith("C")}
                      & {n.ref for n in nets[cend] if n.ref.startswith("C")})
            check(
                len(c_refs) == 1 and values.get(next(iter(c_refs))) == cv,
                f"{name}: expected exactly one {cv!r} capacitor from {cnet!r} to {cend!r}, found {sorted(c_refs)}",
            )
        stray = {n.ref for n in nets[rc1] if n.ref.startswith("C")} & {n.ref for n in nets["AGND"]}
        check(not stray, f"{rc1}: {sorted(stray)} to AGND -- Ca belongs on {buf!r} (the Sallen-Key's feedback)")
        rest = {n.ref for n in nets[rc1]} - {_find_bridging_resistor(nets, dac, rc1), _find_bridging_resistor(nets, rc1, name)}
        check(len(rest) == 1, f"{rc1}: {sorted(rest)} besides the two resistors, expected the one capacitor")
        for gone in (f"{name}_CLAMP", f"{name}_RAWOUT", f"{name}_RAW", f"{name}_SHLD"):
            check(gone not in nets, f"{gone!r} survives: the photodiode TIA and coax side are removed")
    tia = sorted(r for r, v in values.items() if v.startswith("OPA2197"))
    check(not tia, f"an OPA2197 survives on the board: {tia} (the PD TIA op-amp, U22, is removed)")
    return (
        "Both photodiode channels are the DAC's reconstruction Sallen-Key around the NI buffer (10k, "
        "1nF C0G to <pd>_NI_BUF, 15k, 470pF C0G to AGND) and nothing else: no TIA, no OPA2197, no "
        "clamp, no coax net."
    )


def _check_reconstruction_sallen_key(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Rev B task 5b item 5 (ruling 162 (f)): each DAC-fed INA105 channel's `{name}_DAC` reaches
    the INA105's +In through a unity-gain Sallen-Key: Ra (10k) `{name}_DAC` -> `{name}_RCF_SKN`,
    Rb (10k) -> `{name}_RCF_SKP` (an OPA4192 + input and Cb 1nF C0G to AGND), Ca 2.2nF C0G from
    SKN to `{name}_RCF`, which holds that unit's output and - input (a follower) and the INA105's
    +In. All four sections on one OPA4192."""
    quads = set()
    for name in DAC_INA_CHANNELS:
        dac, skn, skp, out = f"{name}_DAC", f"{name}_RCF_SKN", f"{name}_RCF_SKP", f"{name}_RCF"
        for net in (dac, skn, skp, out):
            check(net in nets, f"missing net: {net!r} ({name}'s reconstruction filter)")
        for a, b in ((dac, skn), (skn, skp)):
            r = _find_bridging_resistor(nets, a, b)
            check(values.get(r) == RCF_R_VALUE, f"{name}: Sallen-Key resistor {r} ({a} -> {b}) should be {RCF_R_VALUE!r}, found {values.get(r)!r}")
        ca = {n.ref for n in nets[skn] if n.ref.startswith("C")} & {n.ref for n in nets[out] if n.ref.startswith("C")}
        check(len(ca) == 1 and values.get(next(iter(ca))) == RCF_CA_VALUE,
              f"{name}: expected one {RCF_CA_VALUE!r} from {skn} to {out}, found {sorted((c, values.get(c)) for c in ca)}")
        cb = {n.ref for n in nets[skp] if n.ref.startswith("C")} & {n.ref for n in nets["AGND"] if n.ref.startswith("C")}
        check(len(cb) == 1 and values.get(next(iter(cb))) == RCF_CB_VALUE,
              f"{name}: expected one {RCF_CB_VALUE!r} from {skp} to AGND, found {sorted((c, values.get(c)) for c in cb)}")
        amp_plus = [n for n in nets[skp] if values.get(n.ref) == RCF_OPAMP_VALUE]
        check(len(amp_plus) == 1, f"{skp}: expected one {RCF_OPAMP_VALUE} + input, found {amp_plus}")
        amp = amp_plus[0].ref
        follower = {n.pin for n in nets[out] if n.ref == amp}
        check(len(follower) == 2, f"{out}: expected {amp}'s output and - input (a unity-gain follower), found pins {sorted(follower)}")
        ina = [n for n in nets[out] if values.get(n.ref) == "INA105KU"]
        check(len(ina) == 1 and ina[0].pin == INA105["plus"], f"{out}: expected one INA105 +In, found {ina}")
        quads.add(amp)
    check(len(quads) == 1, f"the four Sallen-Key sections sit on {sorted(quads)}, expected one OPA4192")
    return (
        "ACC, JOY_X, JOY_Y, AMB: a unity-gain Sallen-Key (10k/10k, 2.2nF/1nF C0G) on one OPA4192 between "
        "<src>_DAC and the INA105's +In."
    )


def _check_lever_button_sallen_key(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Task 5d fix round 1 (the reviewer's minor): `A_LEVER_DAC` -> `A_LEVER` and `A_BUTTON_DAC` ->
    `A_BUTTON` through the joysticks' unity-gain Sallen-Key (Ra, Rb 10k; Ca 2.2nF C0G from SKN to
    the output; Cb 1nF C0G from SKP to AGND), each on its own unit of one OPA4192, pin by pin; the
    `_DAC` net carries Ra and the gate switch alone; the quad's units 3 and 4 tied off."""
    quads = set()
    for name, (_unit, plus, minus, outp) in LEVER_BUTTON_SK.items():
        dac, skn, skp, out = f"{name}_DAC", f"{name}_SKN", f"{name}_SKP", name
        for net in (dac, skn, skp, out):
            check(net in nets, f"missing net: {net!r} ({name}'s reconstruction filter)")
        for a, b in ((dac, skn), (skn, skp)):
            r = _find_bridging_resistor(nets, a, b)
            check(values.get(r) == RCF_R_VALUE, f"{name}: Sallen-Key resistor {r} ({a} -> {b}) should be {RCF_R_VALUE!r}, found {values.get(r)!r}")
        ca = {n.ref for n in nets[skn] if n.ref.startswith("C")} & {n.ref for n in nets[out] if n.ref.startswith("C")}
        check(len(ca) == 1 and values.get(next(iter(ca))) == RCF_CA_VALUE,
              f"{name}: expected one {RCF_CA_VALUE!r} from {skn} to {out}, found {sorted((c, values.get(c)) for c in ca)}")
        cb = {n.ref for n in nets[skp] if n.ref.startswith("C")} & {n.ref for n in nets["AGND"] if n.ref.startswith("C")}
        check(len(cb) == 1 and values.get(next(iter(cb))) == RCF_CB_VALUE,
              f"{name}: expected one {RCF_CB_VALUE!r} from {skp} to AGND, found {sorted((c, values.get(c)) for c in cb)}")
        amp = [n for n in nets[skp] if values.get(n.ref) == RCF_OPAMP_VALUE]
        check(len(amp) == 1 and amp[0].pin == plus, f"{skp}: expected one {RCF_OPAMP_VALUE} + input on pin {plus}, found {amp}")
        ref = amp[0].ref
        follower = {n.pin for n in nets[out] if n.ref == ref}
        check(follower == {minus, outp}, f"{out}: expected {ref} pins {sorted({minus, outp})} (output and - input, a follower), found {sorted(follower)}")
        ra = _find_bridging_resistor(nets, dac, skn)
        stage = {(n.ref, n.pin) for n in nets[dac] if values.get(n.ref) != "TMUX6234PWR"}
        check(stage == {(ra, next(n.pin for n in nets[dac] if n.ref == ra))},
              f"{dac}: expected Ra ({ra}) and the gate switch alone, found {sorted(stage)}")
        quads.add(ref)
    check(len(quads) == 1, f"the lever's and the button's Sallen-Keys sit on {sorted(quads)}, expected one OPA4192")
    (quad,) = quads
    for fb, (plus, minus, outp) in LEVER_BUTTON_SPARE.items():
        check({n.pin for n in nets.get(fb, []) if n.ref == quad} == {minus, outp} and len(nets.get(fb, [])) == 2,
              f"{quad}: unit with pins {minus}/{outp} is not tied to its own output net {fb!r}")
        check(any(n.ref == quad and n.pin == plus for n in nets["AGND"]), f"{quad}: spare unit's + pin ({plus}) is not on AGND")
    return (
        f"A_LEVER, A_BUTTON: the joysticks' Sallen-Key (10k/10k, 2.2nF/1nF C0G) on units 1, 2 of {quad}, "
        f"Ra alone on each _DAC net besides the gate; units 3, 4 tied off."
    )


def _check_mic_4th_order(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Each mic's own low-pass is 4th order: two CASCADED Sallen-Key sections (4 frequency-
    setting capacitors total), in series, on three DISTINCT op-amp units of ONE OPA4197xD
    (the discrete difference receiver is unit 1) -- and, rev B three-sided Task 2 (AMD1 goal 1),
    set to the PI's 20 kHz: the sections' four resistors are 7.32k, 7.32k, 14.0k, 14.0k, 0.1 %,
    against the unchanged C0G 1.2nF/1.0nF and 1.5nF/220pF. The fourth unit is tied off."""
    for name in MIC_CHANNELS:
        da_out, s1_out, final_out = f"{name}_DA", f"{name}_S1", name
        for net in (da_out, s1_out, final_out):
            check(net in nets, f"missing net: {net!r}")

        quad_refs = {n.ref for n in nets[final_out] if values.get(n.ref, "").startswith("OPA4197")}
        check(len(quad_refs) == 1, f"{name}: expected exactly 1 OPA4197xD driving the final net, found {quad_refs}")
        quad_ref = next(iter(quad_refs))

        da_pins = {n.pin for n in nets[da_out] if n.ref == quad_ref}
        s1_pins = {n.pin for n in nets[s1_out] if n.ref == quad_ref}
        final_pins = {n.pin for n in nets[final_out] if n.ref == quad_ref}
        check(len(da_pins) == 1, f"{da_out}: expected exactly 1 {quad_ref} pin (the discrete diff-amp's own output), found {da_pins}")
        check(len(s1_pins) == 2, f"{s1_out}: expected exactly 2 {quad_ref} pins (Sallen-Key section 1's own out+minus follower), found {s1_pins}")
        check(len(final_pins) == 2, f"{name}: expected exactly 2 {quad_ref} pins (Sallen-Key section 2's own out+minus follower), found {final_pins}")
        check(
            da_pins.isdisjoint(s1_pins) and s1_pins.isdisjoint(final_pins) and da_pins.isdisjoint(final_pins),
            f"{name}: the discrete diff-amp and the two Sallen-Key sections must use three "
            f"DISTINCT op-amp units of {quad_ref}, found overlapping pins: DA={da_pins} "
            f"S1={s1_pins} FINAL={final_pins}",
        )

        sk_nodes = [f"{name}_S1_SKN", f"{name}_S1_SKP", f"{name}_SKN", f"{name}_SKP"]
        cap_refs = set()
        for node in sk_nodes:
            check(node in nets, f"missing net: {node!r} (mic Sallen-Key internal node)")
            caps = {n.ref for n in nets[node] if n.ref.startswith("C")}
            check(len(caps) == 1, f"{node}: expected exactly 1 capacitor, found {caps}")
            cap_refs |= caps
        check(
            len(cap_refs) == 4,
            f"{name} low-pass: expected 4 DISTINCT frequency-setting capacitors (2 Sallen-Key "
            f"sections x 2 poles each = 4th order), found {len(cap_refs)}: {sorted(cap_refs)}",
        )
        check(
            {values.get(c) for c in cap_refs} == MIC_SK_CAPS,
            f"{name}: the four filter capacitors should be {sorted(MIC_SK_CAPS)} (C0G), found "
            f"{sorted(values.get(c) for c in cap_refs)}",
        )
        r_into_s2 = {n.ref for n in nets[s1_out] if n.ref.startswith("R")} & {n.ref for n in nets[f"{name}_SKN"] if n.ref.startswith("R")}
        check(len(r_into_s2) == 1, f"{name}: section 1's own output does not feed section 2's own input resistor -- not a real cascade, found {r_into_s2}")

        # 20 kHz (AMD1 goal 1): section 1's two resistors on the DA -> SKN -> SKP chain, section 2's on S1 -> SKN -> SKP.
        sec1 = [_find_bridging_resistor(nets, da_out, f"{name}_S1_SKN"), _find_bridging_resistor(nets, f"{name}_S1_SKN", f"{name}_S1_SKP")]
        sec2 = [_find_bridging_resistor(nets, s1_out, f"{name}_SKN"), _find_bridging_resistor(nets, f"{name}_SKN", f"{name}_SKP")]
        for r in sec1:
            check(values.get(r) == MIC_SK1_R_VALUE, f"{name}: section-1 resistor {r} should be {MIC_SK1_R_VALUE!r} (20 kHz), found {values.get(r)!r}")
        for r in sec2:
            check(values.get(r) == MIC_SK2_R_VALUE, f"{name}: section-2 resistor {r} should be {MIC_SK2_R_VALUE!r} (20 kHz), found {values.get(r)!r}")

        # Unit 4 tied off: "+" on AGND, "-" on its own output, both on a private net.
        spare = f"{name}_SPARE_FB"
        check(
            {n.pin for n in nets.get(spare, []) if n.ref == quad_ref} == {"13", "14"},
            f"{name}: unit 4 ('-' pin 13 and output pin 14) is not tied to its own output net {spare!r}",
        )
        check(
            any(n.ref == quad_ref and n.pin == "12" for n in nets["AGND"]),
            f"{name}: unit 4's '+' pin (12) is not on AGND",
        )
    return (
        "Both mics: 4th-order, two cascaded Sallen-Key sections on three distinct OPA4197 units, "
        "7.32k/7.32k with 1.2nF/1.0nF and 14.0k/14.0k with 1.5nF/220pF C0G (the PI's 20 kHz), "
        "unit 4 tied off."
    )


def _check_dac_inputs(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Each of the eight `<src>_DAC` labels is the ONLY input to its stage: the net carries one
    pin of the stage's own input part and no other part's pin (no clamp, no series 1k, no
    connector, no test point). The stage's input part is R44 / R266 (the mics' + leg), the
    Sallen-Key's Ra ahead of U24-U27 (task 5b item 5) or R39 / R41 (the PD reconstruction resistors). Task 4's DAC81404s
    drive each label: one OUT pin and its SENSEP pin per net, checked pin by pin in
    check_breakout_booth_fiber_netlist.py and tests/hardware/test_booth_fiber.py, so they are
    set aside here."""
    expect = {
        "A_MIC_DAC": {("R44", "1")}, "A_MIC2_DAC": {("R266", "1")},
        "A_PD1_DAC": {("R39", "1")}, "A_PD2_DAC": {("R41", "1")},
    }
    for name in DAC_INA_CHANNELS:
        ra = _find_bridging_resistor(nets, f"{name}_DAC", f"{name}_RCF_SKN")
        pin = next(n.pin for n in nets[f"{name}_DAC"] if n.ref == ra)
        expect[f"{name}_DAC"] = {(ra, pin)}
    for net in DAC_NETS:
        check(net in nets, f"missing DAC input net {net!r}")
        # Task 4 fix round 2: the net is the D of a sentinel-gate TMUX6234 channel, which
        # check_breakout_booth_fiber_netlist.py pins exactly; the DAC itself is behind it.
        found = {(n.ref, n.pin) for n in nets[net] if values.get(n.ref) not in ("DAC81404RHBT", "TMUX6234PWR")}
        check(
            found == expect[net],
            f"{net}: expected exactly {sorted(expect[net])} (the stage's own input pin and nothing "
            f"else), found {sorted(found)}",
        )
    return "All 8 <src>_DAC nets carry exactly their stage's one input pin and, besides the sentinel gate's switch, nothing else."


def _check_no_coax_side(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """AMD2 section 4, rev B three-sided Task 2: the coax side of the DAC-fed channels and the
    line-out taps is gone. No BNC body, no BAT54S/BAV199 clamp, no 1k series part on any DAC or
    former CLAMP node, no _RAW/_CLAMP/_SHLD net for the eight sources, and J20, J22, J24, J26,
    J28 and J29 absent. (The ACCESIO channels keep their clamps: that cable is still copper.)"""
    bodies = sorted(r for r, v in values.items() if v.startswith("Dual panel BNC") and r in {"J20", "J22", "J24", "J26", "J28", "J29"})
    check(not bodies, f"BNC bodies of the removed coax side survive: {bodies}")
    gone_j = sorted(r for r in ("J20", "J22", "J24", "J26", "J28", "J29") if r in values)
    check(not gone_j, f"J-refs of the removed coax side survive: {gone_j}")
    stages = DAC_CHANNELS + MISC_CHANNELS
    for name in stages:
        for suffix in ("_RAW", "_CLAMP", "_SHLD", "_SHLD_IN"):
            check(f"{name}{suffix}" not in nets, f"{name}{suffix} survives: the coax side is removed")
    for net in DAC_NETS + [MISC_TAP_NET[n] for n in MISC_CHANNELS]:
        for n in nets[net]:
            v = values.get(n.ref, "")
            check(
                not v.startswith(("BAT54S", "BAV199")) and (v != "1k" or n.ref in MISC_TAP_SERIES.values()),
                f"{net}: {n.ref} ({v!r}) is a clamp or 1k series part on a DAC-fed or tap node",
            )
    return "No coax side survives: no BNC body, clamp, 1k series part or shield net on the eight DAC-fed stages or the taps."


def verify(nets: dict[str, list[Node]], values: dict[str, str],
           dnp_refs: set[str] | None = None) -> list[str]:
    summary = []
    summary.append(_check_16_contract_nets(nets))
    summary.append(_check_bnc_shell_bonds(nets, values))
    summary.append(_check_shield_legs(nets, values))
    summary.append(_check_accesio_shell(nets, values, dnp_refs))
    summary.append(_check_misc_leg_symmetry(nets, values))
    summary.append(_check_no_direct_agnd_reference(nets, values))
    summary.append(_check_photodiode_tia_topology(nets, values, dnp_refs))
    summary.append(_check_mic_4th_order(nets, values))
    summary.append(_check_reconstruction_sallen_key(nets, values))
    summary.append(_check_lever_button_sallen_key(nets, values))
    summary.append(_check_dac_inputs(nets, values))
    summary.append(_check_no_coax_side(nets, values))

    # +12V/-12V/AGND consumed, not produced fresh on this sheet (spec's own "Consumes"
    # list) -- present with a real population, same sanity floor every prior checker
    # applies to its own consumed contract nets.
    for rail in ("+12V", "-12V", "AGND"):
        check(rail in nets, f"missing consumed rail: {rail!r}")
        check(len(nets[rail]) >= 10, f"{rail}: suspiciously small population ({len(nets[rail])} nodes) for a rail this sheet places ~15 ICs on")
    summary.append("Consumed rails (+12V/-12V/AGND) present with substantial populations.")

    return summary


# ---------------------------------------------------------------------------
# Self-test: negative controls confirming the checks above actually fire, rather than
# passing vacuously -- same convention every other checker in this project establishes.
# ---------------------------------------------------------------------------


def _assert_fails(nets, values, expect_substring: str, label: str, dnp_refs=None) -> str:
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


def _assert_fn_fails(fn, nets, values, expect_substring: str, label: str) -> str:
    """Same as _assert_fails() for one check function called directly -- used where a later
    check in verify() would hide which of two overlapping checks is the one firing."""
    try:
        fn(nets, values)
    except CheckFailure as e:
        check(
            expect_substring in str(e),
            f"self-test {label!r}: {fn.__name__} failed, but not with the expected complaint "
            f"(expected a message containing {expect_substring!r}, got: {e})",
        )
        return str(e)
    raise CheckFailure(
        f"self-test {label!r}: {fn.__name__} did NOT raise on a corrupted netlist -- the check "
        f"this self-test exists to validate is passing vacuously"
    )


def _move_pin(nets, ref, pin, src_net, dst_net):
    """Move one node (ref, pin) from src_net to dst_net in a deep copy of `nets`."""
    out = copy.deepcopy(nets)
    idx = next(i for i, n in enumerate(out[src_net]) if n.ref == ref and n.pin == pin)
    victim = out[src_net].pop(idx)
    out.setdefault(dst_net, []).append(victim)
    return out


def self_test(good_nets: dict[str, list[Node]], good_values: dict[str, str],
              good_dnp: set[str] | None = None) -> list[str]:
    """Negative controls. `good_nets`/`good_values` must already pass verify() cleanly --
    each corruption below is a minimal, targeted mutation of that known-good structure.
    """
    results = []
    ina = lambda net: next(n.ref for n in good_nets[net] if good_values.get(n.ref) == "INA105KU")  # noqa: E731

    # (1) An ACCESIO eye channel's INA105 '-' reference pin moved from its shield-leg node onto
    # AGND: the "differential receive silently simplified to a plain AGND-referenced buffer"
    # failure spec Sec.5.6 exists to prevent, still a fully-connected 0-error netlist.
    moved = _move_pin(good_nets, ina("A_EYE_LX"), INA105["minus"], "A_EYE_LX_INN", "AGND")
    msg = _assert_fails(moved, good_values, "wired directly to AGND", "A_EYE_LX's INA105 '-' pin moved from its shield-leg node onto bare AGND", dnp_refs=good_dnp)
    results.append(f"Eye-channel diff-amp '-' pin silently AGND-referenced instead of cable-referenced: caught -- {msg}")

    # (1b) The DAC-fed mirror image: a DAC-fed INA105's '-' pin must BE AGND. Moved onto its own
    # filtered input (inputs shorted), it fires.
    moved = _move_pin(good_nets, ina("A_AMB"), INA105["minus"], "AGND", "A_AMB_RCF")
    msg = _assert_fails(moved, good_values, "must be AGND", "A_AMB's INA105 '-' pin moved off AGND onto its own DAC net", dnp_refs=good_dnp)
    results.append(f"DAC-fed INA105 '-' pin off AGND (inputs shorted together): caught -- {msg}")

    # (2) ACCESIO bond resistor value drift (10R -> 100R).
    drifted = dict(good_values)
    r_ref = _find_bridging_resistor(good_nets, "ACCESIO_AGND", "AGND")
    drifted[r_ref] = "100"
    msg = _assert_fails(good_nets, drifted, "should be '10'", f"{r_ref} (ACCESIO AGND bond) value drift 10R->100R", dnp_refs=good_dnp)
    results.append(f"ACCESIO AGND-bond resistor value drift (10R -> 100R): caught -- {msg}")

    # (3) THE finding fix round 1 added, reintroduced synthetically: a MISC channel's INA105 '-'
    # pin moved from the shield leg's own divider common back onto the raw, undivided AO GND.
    msg = _assert_fails(
        _move_pin(good_nets, ina("A_MISC2"), INA105["minus"], "A_MISC2_SHLD_DIV", "A_MISC2_AOG"),
        good_values, "SHIELD leg's own divider common",
        "A_MISC2's INA105 '-' pin moved from the shield leg's own divider common onto the raw AO GND net", dnp_refs=good_dnp,
    )
    results.append(f"MISC leg-gain asymmetry (shield leg's own attenuator bypassed, signal leg still divided): caught -- {msg}")

    # (3b) Matched topology, mismatched ratio: the shield leg's divider-hi resistor drifts.
    leg_drift = dict(good_values)
    r_shld_hi = _find_bridging_resistor(good_nets, "A_MISC2_AOG", "A_MISC2_SHLD_MID")
    leg_drift[r_shld_hi] = "20.0k 0.1%"
    msg = _assert_fails(
        good_nets, leg_drift, f"should be {DIVIDER_R_VALUE!r}",
        f"{r_shld_hi} (A_MISC2 shield-leg divider-hi resistor) value drift {DIVIDER_R_VALUE}->20.0k 0.1%", dnp_refs=good_dnp,
    )
    results.append(f"MISC shield-leg divider resistor value drift (matched topology, mismatched ratio): caught -- {msg}")

    # (3c) Fix round 2's own central defect: A_MISC3's shield-leg header pins relabelled onto a
    # fake second reference, simulating a revert to two independent headers.
    degang = copy.deepcopy(good_nets)
    real_jref = next(n.ref for n in good_nets["A_MISC3_SHLD_DIV"] if n.ref.startswith("J"))
    for net in ("A_MISC3_AOG", "A_MISC3_SHLD_DIV", "A_MISC3_SHLD_MID"):
        degang[net] = [
            Node("J9001", n.pin, n.pinfunction, n.pintype) if (n.ref == real_jref and n.pin in ("2", "4", "6")) else n
            for n in degang[net]
        ]
    msg = _assert_fails(
        degang, good_values, "NOT the same component",
        "A_MISC3's shield-leg header pins relabelled onto a fake second ref (a reverted-to-two-independent-headers defect)", dnp_refs=good_dnp,
    )
    results.append(f"Shield-leg jumper header split back onto a second (fake) physical part, un-ganging the two legs: caught -- {msg}")

    # (3a) Fix round 1: the shield leg's 1k removed (0 ohm in the AO GND leg again), and the tap's 1k
    # back at the old 100 ohm: each unbalances the INA105's bridge.
    no_leg = copy.deepcopy(good_nets)
    no_leg["A_MISC2_AOG"] = [n for n in no_leg["A_MISC2_AOG"] if n.ref != "R274"]
    no_leg[AO_GND_NET] = [n for n in no_leg[AO_GND_NET] if n.ref != "R274"]
    msg = _assert_fn_fails(_check_misc_leg_symmetry, no_leg, good_values, "expected exactly 1 resistor bridging", "A_MISC2's shield-leg 1k (R274) removed")
    results.append(f"MISC2 shield leg without its 1k (the 47.6 dB unbalance): caught -- {msg}")
    for ref, label in (("R222", "signal"), ("R274", "shield")):
        vals = dict(good_values) | {ref: "100"}
        msg = _assert_fn_fails(_check_misc_leg_symmetry, good_nets, vals, "should be '1k'" if ref == "R222" else "source resistances differ", f"{ref} ({label} leg) at 100 ohm")
        results.append(f"MISC2 {label}-leg resistor {ref} at 100 ohm (legs unbalanced): caught -- {msg}")

    # (3d) A_MISC2's tap net takes its signal from the wrong AO line: R222 (AO 1) replaced by R221.
    swapped = copy.deepcopy(good_nets)
    swapped["AO_R_BNC"] = [n for n in swapped["AO_R_BNC"] if n.ref != "R222"]
    msg = _assert_fn_fails(_check_misc_leg_symmetry, swapped, good_values, "R222", "A_MISC2's tap net loses R222")
    results.append(f"MISC2 tap without R222 (AO 1 not on its signal leg): caught -- {msg}")

    # (4) ECO row 1: one eye channel's shield leg cut back out.
    bypass = copy.deepcopy(good_nets)
    r_leg = _find_bridging_resistor(good_nets, "ACCESIO_AGND", "A_EYE_LX_INN")
    bypass["A_EYE_LX_INN"] = [n for n in bypass["A_EYE_LX_INN"] if n.ref != r_leg]
    bypass["ACCESIO_AGND"] = [n for n in bypass["ACCESIO_AGND"] if n.ref != r_leg]
    msg = _assert_fails(bypass, good_values, "expected exactly 1 resistor bridging", f"A_EYE_LX shield-leg 1k ({r_leg}) removed", dnp_refs=good_dnp)
    results.append(f"Shield-leg 1k removed from A_EYE_LX (the rev-A 34 dB front end): caught -- {msg}")

    # (4b) ECO row 4: A_MIC's polarity back to inverting (R44 pad 2 on A_MIC_DAN).
    inv = copy.deepcopy(good_nets)
    p2 = [n for n in inv["A_MIC_DAP"] if n.ref == "R44"]
    inv["A_MIC_DAP"] = [n for n in inv["A_MIC_DAP"] if n not in p2]
    inv["A_MIC_DAN"] = inv["A_MIC_DAN"] + p2
    msg = _assert_fails(inv, good_values, "expected exactly 1 resistor bridging", "A_MIC R44 pad 2 on A_MIC_DAN (rev A, inverting)", dnp_refs=good_dnp)
    results.append(f"A_MIC polarity back to inverting (rev A wiring): caught -- {msg}")

    # (4c) ECO row 2: a misc lower divider resistor back at the rev-A value.
    rev_a = dict(good_values)
    r_lo = _find_bridging_resistor(good_nets, "A_MISC3_SHLD_MID", "AGND")
    rev_a[r_lo] = DIVIDER_R_VALUE
    msg = _assert_fails(good_nets, rev_a, f"should be {DIVIDER_LOWER_R_VALUE!r}", f"{r_lo} (A_MISC3 shield-leg lower resistor) back at 10.0k", dnp_refs=good_dnp)
    results.append(f"MISC lower divider resistor at the rev-A 10.0k: caught -- {msg}")

    # (5) A photodiode channel's reconstruction resistor deleted (the DAC no longer reaches A_PD2).
    no_r = copy.deepcopy(good_nets)
    r_pd = _find_bridging_resistor(good_nets, "A_PD2_DAC", "A_PD2_RC1")
    no_r["A_PD2_DAC"] = [n for n in no_r["A_PD2_DAC"] if n.ref != r_pd]
    no_r["A_PD2_RC1"] = [n for n in no_r["A_PD2_RC1"] if n.ref != r_pd]
    msg = _assert_fails(no_r, good_values, "expected exactly 1 resistor bridging", "A_PD2's reconstruction resistor deleted", dnp_refs=good_dnp)
    results.append(f"Photodiode reconstruction resistor deleted (the DAC no longer reaches A_PD2): caught -- {msg}")

    # (5a) Task 5b item 5: the photodiode's second pole taken out (R and C gone, A_PD1 back on
    # R39/C49's node), and a Sallen-Key capacitor at the wrong value.
    one_pole = copy.deepcopy(good_nets)
    r2 = _find_bridging_resistor(good_nets, "A_PD1_RC1", "A_PD1")
    c2 = next(n.ref for n in good_nets["A_PD1"] if n.ref.startswith("C"))
    one_pole["A_PD1"] = [n for n in good_nets["A_PD1_RC1"] if n.ref != r2] + [n for n in good_nets["A_PD1"] if n.ref not in (r2, c2)]
    del one_pole["A_PD1_RC1"]
    one_pole["AGND"] = [n for n in good_nets["AGND"] if n.ref != c2]
    msg = _assert_fn_fails(lambda n, v: _check_photodiode_tia_topology(n, v), one_pole, good_values, "missing net", "A_PD1's second pole removed")
    results.append(f"Photodiode second pole removed (the single 14.6 kHz pole, images 33.6 dB down): caught -- {msg}")
    # (5a') Task 5c (ruling 174): Ca back on AGND, Task 5b's RC-RC (3.1 dB of droop at 10 kHz).
    ca = next(n for n in good_nets["A_PD1_RC1"] if n.ref.startswith("C"))
    rc_rc = copy.deepcopy(good_nets)
    rc_rc["A_PD1_NI_BUF"] = [n for n in good_nets["A_PD1_NI_BUF"] if n.ref != ca.ref]
    rc_rc["AGND"] = good_nets["AGND"] + [n for n in good_nets["A_PD1_NI_BUF"] if n.ref == ca.ref]
    msg = _assert_fn_fails(lambda n, v: _check_photodiode_tia_topology(n, v), rc_rc, good_values, "capacitor from 'A_PD1_RC1' to 'A_PD1_NI_BUF'",
                           f"{ca.ref} (A_PD1's Ca) back on AGND (Task 5b's RC-RC)")
    results.append(f"Photodiode Ca back on AGND (Task 5b's RC-RC, -3.1 dB at 10 kHz): caught -- {msg}")
    ca_ref = next(n.ref for n in good_nets["A_ACC_RCF_SKN"] if n.ref.startswith("C"))
    msg = _assert_fails(good_nets, dict(good_values) | {ca_ref: "1nF C0G"}, RCF_CA_VALUE, f"{ca_ref} (A_ACC's Ca) at 1nF (Q 0.5)", dnp_refs=good_dnp)
    results.append(f"Sallen-Key Ca at the wrong value ({ca_ref} 2.2nF -> 1nF): caught -- {msg}")
    bypass_sk = _move_pin(good_nets, ina("A_JOY_X"), INA105["plus"], "A_JOY_X_RCF", "A_JOY_X_DAC")
    msg = _assert_fails(bypass_sk, good_values, "pin is not on A_JOY_X_RCF", "A_JOY_X's INA105 +In back on A_JOY_X_DAC (the filter bypassed)", dnp_refs=good_dnp)
    results.append(f"Reconstruction filter bypassed (INA105 +In on the DAC net): caught -- {msg}")

    # (5b) A TIA op-amp put back on the board.
    tia = dict(good_values)
    tia["U9001"] = "OPA2197IDR"
    msg = _assert_fn_fails(lambda n, v: _check_photodiode_tia_topology(n, v), good_nets, tia, "OPA2197", "an OPA2197 returns")
    results.append(f"PD TIA op-amp (OPA2197) put back: caught -- {msg}")

    # (6) Mic filter quietly de-featured to 2nd order.
    flattened = copy.deepcopy(good_nets)
    flattened["A_MIC"] = list(flattened["A_MIC_S1"])
    msg = _assert_fails(flattened, good_values, "DISTINCT op-amp units", "mic filter's 2nd Sallen-Key section collapsed onto the 1st (2nd order, not 4th)", dnp_refs=good_dnp)
    results.append(f"Mic filter silently de-featured from 4th order to 2nd order: caught -- {msg}")

    # (6b) AMD1 goal 1: mic 1 back at 12.1k (12 kHz), and mic 2's section 2 at 23.2k.
    for r, old, mic in (("R48", "12.1k", "A_MIC"), ("R50", "23.2k", "A_MIC")):
        back = dict(good_values)
        back[r] = old
        msg = _assert_fails(good_nets, back, "(20 kHz)", f"{r} back at {old} (12 kHz)", dnp_refs=good_dnp)
        results.append(f"Mic filter resistor {r} back at the 12 kHz value {old}: caught -- {msg}")
    back = dict(good_values)
    back["R271"] = "23.2k"
    msg = _assert_fails(good_nets, back, "(20 kHz)", "mic 2's R271 at 23.2k", dnp_refs=good_dnp)
    results.append(f"Mic 2 filter resistor R271 at 23.2k: caught -- {msg}")

    # (7) Rule R2, the as-built defect verbatim: the DB37 shell on no net at all.
    conn = next(r for r, v in good_values.items() if v.startswith(ACCESIO_CONNECTOR_VALUE_MARKER))
    floating = copy.deepcopy(good_nets)
    floating[ACCESIO_SHELL_NET] = [n for n in floating[ACCESIO_SHELL_NET] if n.ref != conn]
    msg = _assert_fails(floating, good_values, "no net at all", f"{conn} shell pin dropped from {ACCESIO_SHELL_NET}", dnp_refs=good_dnp)
    results.append(f"DB37 shell floating (ruling R2's original defect): caught -- {msg}")

    # (8) Ruling R2: the shell bonded straight to AGND.
    merged = copy.deepcopy(good_nets)
    shell_node = next(n for n in good_nets[ACCESIO_SHELL_NET] if n.ref == conn)
    merged[ACCESIO_SHELL_NET] = [n for n in merged[ACCESIO_SHELL_NET] if n != shell_node]
    merged["AGND"] = merged["AGND"] + [shell_node]
    msg = _assert_fails(merged, good_values, "expected on its own net", f"{conn} shell wired directly to AGND", dnp_refs=good_dnp)
    results.append(f"DB37 shell hard-bonded to AGND: caught -- {msg}")

    # (9) Ruling R2: the shell position populated by default.
    if good_dnp is not None:
        r_shell = _find_bridging_resistor(good_nets, ACCESIO_SHELL_NET, "AGND")
        msg = _assert_fails(good_nets, good_values, "must be DNP by default", f"{r_shell} no longer DNP", dnp_refs=set(good_dnp) - {r_shell})
        results.append(f"DB37 shell position populated by default ({r_shell}): caught -- {msg}")

    # (10) Rev B three-sided, Task 2: each <src>_DAC is the ONLY input. A clamp put back on A_ACC_DAC,
    # a 1k series part on A_JOY_X_DAC, a test point on A_PD1_DAC.
    for net, ref, val, pin, expect in (
        ("A_ACC_DAC", "D9001", "BAT54S", "3", "clamp or 1k series part"),
        ("A_JOY_X_DAC", "R9002", "1k", "2", "clamp or 1k series part"),
        ("A_MIC2_DAC", "D9003", "BAV199", "3", "clamp or 1k series part"),
    ):
        nets2 = copy.deepcopy(good_nets)
        vals2 = dict(good_values)
        vals2[ref] = val
        nets2[net] = nets2[net] + [Node(ref, pin, "", "passive")]
        msg = _assert_fn_fails(_check_no_coax_side, nets2, vals2, expect, f"{ref} ({val}) on {net}")
        results.append(f"{val} put back on {net} (coax protection on a DAC-fed node): caught -- {msg}")
        msg = _assert_fails(nets2, vals2, f"{net}: expected exactly", f"{ref} on {net}", dnp_refs=good_dnp)
        results.append(f"Extra pin on {net} (the DAC is not the only input): caught -- {msg}")
    nets2 = copy.deepcopy(good_nets)
    nets2["A_AMB_SHLD"] = [Node("R9004", "1", "", "passive"), Node("R9004", "2", "", "passive")]
    msg = _assert_fn_fails(_check_no_coax_side, nets2, good_values, "A_AMB_SHLD survives", "an A_AMB_SHLD net returns")
    results.append(f"A_AMB_SHLD net returns: caught -- {msg}")
    vals2 = dict(good_values)
    vals2["J22"] = "Dual panel BNC: Microphone | Ambient"
    msg = _assert_fn_fails(_check_no_coax_side, good_nets, vals2, "J22", "J22 BNC body returns")
    results.append(f"J22 BNC body returns: caught -- {msg}")

    # (T5d) Task 5d fix round 1: the lever's and the button's Sallen-Keys and U118's spare units.
    lb = _check_lever_button_sallen_key
    cb = next(n.ref for n in good_nets["A_BUTTON_SKP"] if n.ref.startswith("C"))
    msg = _assert_fn_fails(lb, good_nets, dict(good_values) | {cb: "2.2nF C0G"}, RCF_CB_VALUE, f"{cb} (A_BUTTON's Cb) at 2.2nF")
    results.append(f"A_BUTTON's Cb at the wrong value ({cb}): caught -- {msg}")
    quad = next(n.ref for n in good_nets["A_LEVER_SKP"] if good_values.get(n.ref) == RCF_OPAMP_VALUE)
    nets2 = _move_pin(good_nets, quad, "2", "A_LEVER", "A_LEVER_SKN")
    msg = _assert_fn_fails(lb, nets2, good_values, "a follower", f"{quad} pin 2 (A_LEVER's - input) off its output")
    results.append(f"A_LEVER's follower broken ({quad} pin 2 off A_LEVER): caught -- {msg}")
    nets2 = _move_pin(good_nets, quad, "12", "AGND", "RCF5D_SPARE4_FB")
    msg = _assert_fn_fails(lb, nets2, good_values, "RCF5D_SPARE4_FB", f"{quad} pin 12 (unit 4's +) on its output net")
    results.append(f"{quad} unit 4's + off AGND: caught -- {msg}")
    nets2 = _move_pin(good_nets, quad, "10", "AGND", "RCF5D_STRAY")
    msg = _assert_fn_fails(lb, nets2, good_values, "pin (10) is not on AGND", f"{quad} pin 10 (unit 3's +) floating")
    results.append(f"{quad} unit 3's + off AGND, floating: caught -- {msg}")

    return results


# ---------------------------------------------------------------------------
# Footprint pad-adjacency check (FIX ROUND 3, task-10b-report.md) -- closes the process gap
# the pin-numbering defect above exposed, not just this one instance: nothing in this
# toolchain previously checked a symbol's assumed pin ADJACENCY against its paired
# footprint's real physical pad geometry. Same second-track-check pattern as
# verify_instance_paths()/self_test_instance_paths() below -- this doesn't fit the
# nets/values shape verify()/self_test() above take (it reads a .kicad_mod directly, not
# the exported netlist), so it gets its own top-level verify/self_test pair, wired into
# main() alongside that other pair.
# ---------------------------------------------------------------------------

JUMPER_FOOTPRINT_LIB = "Connector_PinHeader_2.54mm"
JUMPER_FOOTPRINT_MOD = "PinHeader_2x03_P2.54mm_Vertical"  # must match
# gen_breakout_analog_frontend.py's own FOOTPRINT_HDR2X03 -- re-stated here rather than
# imported from the generator, same independence discipline every fact in this file already
# follows (module docstring: "re-derives... independently of gen_breakout_analog_frontend.
# py's own choices").

# The pin pairs _atten_leg_pair() relies on a SINGLE shorting-block position bridging
# together -- signal leg's own raw-div and div-mid steps (column A, pins 1,3,5), shield
# leg's own (column B, pins 2,4,6). Restated here, independent of the generator's own
# choices, same as every other fact this file checks.
REQUIRED_ADJACENT_PIN_PAIRS = [
    ("1", "3", "signal leg raw(1)-div(3)"),
    ("3", "5", "signal leg div(3)-mid(5)"),
    ("2", "4", "shield leg raw(2)-div(4)"),
    ("4", "6", "shield leg div(4)-mid(6)"),
]
# The DISCARDED fix-round-2 assumption (Conn_02x03_Top_Bottom's own row pairing: pin N
# adjacent to pin N+3) -- must NOT hold on the real footprint, or this check would not
# actually have caught fix round 2's own defect.
DISCARDED_ADJACENCY_ASSUMPTION = [("1", "4"), ("2", "5"), ("3", "6")]


def _pad_center(pads: dict[str, list[tuple[float, float, float]]], pin: str) -> tuple[float, float]:
    entries = pads.get(pin)
    check(entries is not None and len(entries) == 1, f"footprint pad {pin!r} missing or ambiguous: {entries}")
    x, y, _angle = entries[0]
    return (x, y)


def verify_footprint_pad_adjacency(
    pads: dict[str, list[tuple[float, float, float]]] | None = None,
) -> str:
    """THE close-the-blind-spot check. gen_breakout_analog_frontend.py's own
    _atten_leg_pair() assigns symbol pin NUMBERS to nets on the assumption that certain
    pairs of them are physically adjacent on the real board, so ONE mechanical 2-gang
    shorting block can bridge each pair simultaneously. kicad_sch.py's own
    extract_symbol()/unit_pins() machinery (used by every generator in this project) reads
    ONLY the .kicad_sym symbol library -- never the .kicad_mod footprint a symbol happens
    to be paired with via `footprint=` -- so nothing in this toolchain otherwise confirms a
    symbol's assumed pin adjacency matches the REAL footprint's physical pad layout. This
    is invisible to ERC and to every OTHER check in this file by construction: they all
    reason about electrical CONNECTIVITY (which pins share a net), and physical pad
    adjacency is not a connectivity fact -- two pads sitting right next to each other on
    the real part deliberately carry NO shared net until a shunt is added; that is the
    entire point of a jumper header.

    This is exactly the shape of defect fix round 2 (task-10b-report.md) shipped with: it
    picked Conn_02x03_Top_Bottom and assigned row 1 (pins 1-3) = signal leg, row 2 (pins
    4-6) = shield leg, reasoning -- confirmed, per that version's own docstring, "directly
    against the raw Connector_Generic library text via kicad_sch.py's own
    extract_symbol()/unit_pins()" -- that pin N and pin N+3 share a physical column. That
    confirmation checked the SCHEMATIC SYMBOL's own drawn geometry, not the footprint
    actually assigned to the part. A reviewer rendered the real
    PinHeader_2x03_P2.54mm_Vertical.kicad_mod (`kicad-cli fp export svg`) and found its
    true pad layout is COLUMN-paired: pads (1,2)/(3,4)/(5,6) sit at the header's own
    2.54mm minimum pitch, while (1,4)/(2,5)/(3,6) -- the pairing Top_Bottom's row
    assignment needed -- sit 3.59mm apart on the diagonal, not adjacent at all. Fix round
    2's own netlist was fully connected and ERC-clean (0 errors) with this defect present:
    every check in this file above passed cleanly on it, because none of them reads
    footprint geometry.

    FIX ROUND 3 (task-10b-report.md, this round) corrected the pin assignment (see
    gen_breakout_analog_frontend.py's own _atten_leg_pair() docstring) to
    Conn_02x03_Odd_Even, interleaved: column A (pins 1,3,5) = signal leg's own
    raw/div/mid, column B (pins 2,4,6) = shield leg's. This function is the fix for the
    PROCESS gap, not just this one instance: it reads the REAL footprint's pad geometry
    directly, via `kicad_pcb.footprint_pads()` -- already-existing, general machinery this
    project's own PCB-layout generator (gen_mule_pcb.py) uses for placement, imported here
    rather than reimplemented, and usable against ANY footprint in either .pretty root by
    libname/modname, not hardcoded to this one part -- and asserts, in Euclidean distance
    terms, that every pin pair _atten_leg_pair() relies on being physically bridgeable
    really does sit at the header's own minimum pad pitch, AND that the discarded
    Top_Bottom-style pairing does NOT (proving this check would actually have caught fix
    round 2's own defect, not merely that it passes on whatever assignment happens to be
    current).

    NOT generalized to audit every connector this project places -- the general form of
    the gap this closes. Most connectors here (the panel BNCs, the ACCESIO DB37, the
    digital IDC headers) carry no electrical requirement that any two of their own pins be
    physically adjacent; only a jumper/shorting-block application like this one does, so a
    blanket "diff every placed connector's footprint against its symbol" pass would have
    nothing meaningful to assert for them -- there is no generic notion of "the symbol's
    pin-adjacency assumption" to compare against for a part with no adjacency assumption
    at all. Deliberately restricted to the one part in this project where physical pad
    adjacency IS an electrical-correctness precondition. A later task adding another
    shorting-block-style jumper anywhere in this project should add its own call here (or
    promote this into a shared kicad_sch.py/kicad_pcb.py helper if a second instance ever
    makes the duplication worth generalizing) -- tracked explicitly, not silently assumed
    closed by this one check existing.

    `pads` is injectable (defaults to the real footprint_pads() read) purely so
    self_test_footprint_pad_adjacency() below can exercise a corrupted layout without
    touching the real .kicad_mod on disk.
    """
    if pads is None:
        pads = footprint_pads(JUMPER_FOOTPRINT_LIB, JUMPER_FOOTPRINT_MOD)
    check(
        set(pads) == {"1", "2", "3", "4", "5", "6"},
        f"{JUMPER_FOOTPRINT_LIB}:{JUMPER_FOOTPRINT_MOD}: expected exactly pads 1-6, found {sorted(pads)}",
    )

    def dist(pin_a: str, pin_b: str) -> float:
        (xa, ya), (xb, yb) = _pad_center(pads, pin_a), _pad_center(pads, pin_b)
        return math.hypot(xa - xb, ya - yb)

    pitch = dist("1", "2")  # the header's own minimum pad spacing, re-derived from the
    # real footprint rather than hardcoded as a literal 2.54 -- stays meaningful even if a
    # future footprint swap changes the pitch, as long as it's internally consistent.
    check(0 < pitch < 10, f"{JUMPER_FOOTPRINT_MOD}: pin 1-2 spacing ({pitch}mm) is not a sane header pitch")

    for pin_a, pin_b, label in REQUIRED_ADJACENT_PIN_PAIRS:
        d = dist(pin_a, pin_b)
        check(
            abs(d - pitch) < 1e-6,
            f"{JUMPER_FOOTPRINT_MOD}: {label} (pins {pin_a}/{pin_b}) are {d:.4f}mm apart "
            f"on the REAL footprint, not the header's own {pitch:.4f}mm minimum pitch -- "
            f"_atten_leg_pair()'s own pin assignment assumes a single mechanical shorting "
            f"block can bridge these two pins directly; if this fires, that assumption no "
            f"longer holds for whatever footprint is actually assigned",
        )

    for pin_a, pin_b in DISCARDED_ADJACENCY_ASSUMPTION:
        d = dist(pin_a, pin_b)
        check(
            abs(d - pitch) > 1e-6,
            f"{JUMPER_FOOTPRINT_MOD}: pins {pin_a}/{pin_b} unexpectedly sit at the "
            f"header's own minimum pitch ({pitch:.4f}mm) -- this footprint's real "
            f"geometry has changed such that the discarded fix-round-2 Top_Bottom-style "
            f"adjacency assumption (pin N adjacent to pin N+3) would ALSO hold; "
            f"re-examine whether that changes which symbol/pin-assignment combination is "
            f"actually correct",
        )

    return (
        f"MISC1-3's own /1//2 shunt header footprint "
        f"({JUMPER_FOOTPRINT_LIB}:{JUMPER_FOOTPRINT_MOD}) pad geometry read directly from "
        f"its real .kicad_mod (not the schematic symbol) and confirmed: signal leg (pins "
        f"1-3-5) and shield leg (pins 2-4-6) each form a straight-line {pitch:.2f}mm-pitch "
        f"ladder a single shorting block can walk, and the discarded Top_Bottom-style "
        f"adjacency (pin N / pin N+3) does NOT hold on the real part."
    )


def self_test_footprint_pad_adjacency(
    good_pads: dict[str, list[tuple[float, float, float]]],
) -> list[str]:
    """Negative control: confirm verify_footprint_pad_adjacency() actually fires on a
    corrupted footprint layout, rather than passing vacuously -- same self-test discipline
    every other check in this project already establishes.
    """
    corrupted = copy.deepcopy(good_pads)
    # Move pin 3 (signal leg's own DIV/common pin) off its real adjacent position onto
    # pin 6's -- simulating a footprint swap (or a future pin-assignment edit) that breaks
    # the "signal leg raw-div-mid forms one straight adjacent ladder" assumption
    # _atten_leg_pair() relies on. Still a syntactically well-formed pads dict.
    corrupted["3"] = corrupted["6"]
    try:
        verify_footprint_pad_adjacency(corrupted)
    except CheckFailure as e:
        check(
            "signal leg raw(1)-div(3)" in str(e),
            f"self-test 'pin 3 moved off its real adjacent position': "
            f"verify_footprint_pad_adjacency() failed, but not with the expected "
            f"complaint, got: {e}",
        )
        return [f"Jumper header pin moved off its real physically-adjacent footprint position: caught -- {e}"]
    raise CheckFailure(
        "self-test 'pin 3 moved off its real adjacent position': "
        "verify_footprint_pad_adjacency() did NOT raise on a corrupted pad layout -- the "
        "check this self-test exists to validate is passing vacuously"
    )


# ---------------------------------------------------------------------------
# Instance-path ancestor-chain check -- same mechanism/rationale as every other checker in
# this project's own verify_instance_paths()/self_test_instance_paths().
# ---------------------------------------------------------------------------


def verify_instance_paths(af_sch_text: str, breakout_sch_text: str) -> str:
    breakout_root_uuid = find_root_uuid(breakout_sch_text)
    own_root_uuid = find_root_uuid(af_sch_text)
    check(
        own_root_uuid != breakout_root_uuid,
        f"analog-frontend.kicad_sch's own file-identity uuid ({own_root_uuid}) collides "
        f"with breakout.kicad_sch's root uuid ({breakout_root_uuid}) -- regenerate",
    )
    expected_prefix = find_sheet_instance_path(breakout_sch_text, breakout_root_uuid, ANALOG_FRONTEND_SHEETFILE)

    paths = find_all_instance_paths(af_sch_text)
    check(
        len(paths) >= 100,
        f"only found {len(paths)} (instances (path ...)) entries in analog-frontend.kicad_sch "
        f"-- expected >=100 (rev B three-sided, Task 2 removed the coax side and the PD TIAs and "
        f"added mic 2: 109 placed instances now; recomputed directly against this task's own real output: 134 "
        f"placed instances as originally committed at 4ecae2f, 143 after fix round 1 added 9 "
        f"more (2 divider resistors + 1 header per MISC channel's new shield leg, x3), 140 "
        f"after fix round 2 removed 3 (two Conn_01x03 headers merged into one Conn_02x03 per "
        f"MISC channel, x3) -- not guessed any of the three times; the >=120 floor itself is "
        f"intentionally left below all three real counts so a future edit that adds or "
        f"removes a handful of components doesn't need this floor bumped in lockstep)",
    )
    bad = [p for p in paths if p != expected_prefix]
    check(
        not bad,
        f"{len(bad)}/{len(paths)} component instance paths in analog-frontend.kicad_sch do "
        f"not resolve to the real ancestor chain ({expected_prefix!r}) -- e.g. found "
        f"{bad[:3]!r} instead",
    )
    return (
        f"All {len(paths)} component instance paths in analog-frontend.kicad_sch resolve to "
        f"the real ancestor chain {expected_prefix!r} (breakout's own root uuid + the "
        f"'analog-frontend' sheet symbol's own uuid), not a self-referential one."
    )


def _assert_instance_paths_fail(af_text: str, breakout_text: str, expect_substring: str, label: str) -> str:
    try:
        verify_instance_paths(af_text, breakout_text)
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


def self_test_instance_paths(good_af_text: str, good_breakout_text: str) -> list[str]:
    own_root_uuid = find_root_uuid(good_af_text)
    breakout_root_uuid = find_root_uuid(good_breakout_text)
    real_prefix = find_sheet_instance_path(good_breakout_text, breakout_root_uuid, ANALOG_FRONTEND_SHEETFILE)

    corrupted = good_af_text.replace(f'(path "{real_prefix}"', f'(path "/{own_root_uuid}"', 1)
    check(
        corrupted != good_af_text,
        "self-test setup failed: no occurrence of the expected ancestor path found to "
        "corrupt -- good_af_text may not actually be passing verify_instance_paths() "
        "cleanly to begin with",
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
    print(f"parsed {len(nets)} nets, {len(values)} component values, "
          f"{len(dnp_refs)} DNP refs from {net_path}")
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

    if not DEFAULT_BREAKOUT_SCH.exists() or not DEFAULT_AF_SCH.exists():
        print(
            f"error: {DEFAULT_BREAKOUT_SCH} and/or {DEFAULT_AF_SCH} do not exist -- run "
            f"gen_breakout.py and gen_breakout_analog_frontend.py first"
        )
        return 1
    breakout_sch_text = DEFAULT_BREAKOUT_SCH.read_text()
    af_sch_text = DEFAULT_AF_SCH.read_text()
    try:
        path_summary = verify_instance_paths(af_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {path_summary}")

    try:
        path_self_test_results = self_test_instance_paths(af_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in path_self_test_results:
        print(f"  - {line}")

    try:
        pad_summary = verify_footprint_pad_adjacency()
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {pad_summary}")

    good_pads = footprint_pads(JUMPER_FOOTPRINT_LIB, JUMPER_FOOTPRINT_MOD)
    try:
        pad_self_test_results = self_test_footprint_pad_adjacency(good_pads)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in pad_self_test_results:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
