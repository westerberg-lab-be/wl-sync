"""Parse hardware/breakout's exported netlist (and, for the two checks the exported netlist
provably cannot answer -- coordinate collisions and the instance-path ancestor chain -- the
raw .kicad_sch sources) and verify opto-intan.kicad_sch's contract nets and topology are
electrically correct -- not just that ERC was silent. Same reasoning every prior checker in
this project gives, restated because it is why THIS file exists too.

REV B (2026-12-07, docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md §3.2): the
Intan no longer receives the strobe, reward-commanded or reward-delivered, so U64 (the
ACSL-6400 that carried them and the barcode) is gone. U65, the ACSL-6420, carries all
three remaining crossings: channel 1 the barcode out, channel 2 the stim trigger out,
channel 3 RHS_STIM_OUT in; channel 4 is spare. Risk 1 below states the rev-B channel
set, and risk 1b holds the removals.

THE CENTRAL RISKS this file exists to catch, named explicitly by this task's own brief:

  1. All 3 channels must exist and cross the barrier they should -- 2 outbound
     (DGND -> INTAN_GND: barcode, stim trigger) and 1 inbound (INTAN_GND -> DGND,
     RHS_STIM_OUT), all on the one ACSL-6420. Walked end to end per channel, not assumed
     from net names alone.
  1b. Nothing of rev A's U64 remains: no ACSL-6400 on the Intan side, and no
     EVT_STROBE_INTAN / RWD_CMD_INTAN / RWD_DLVR_INTAN net (or their _BUF legs) anywhere.
  2. The Intan-isolated domain (INTAN_GND, ISO_5V, every *_INTAN net, RHS_STIM_RAW) must
     be PIN-DISJOINT from every non-isolated rail and from every *_BUF/source net, except
     the ACSL-6420 package itself (the barrier component, straddling by design). RHS_STIM_OUT itself is the DGND-side name for the inbound channel's own
     output -- it is NOT part of the isolated set (it lives on the non-isolated side, by
     definition, once past the barrier).
  3. Every pull-up on this sheet is 3.9k -- FIX ROUND 2 (see .superpowers/sdd/
     2026-08-13-breakout-pcb/task-11-report.md's own "Fix round 2" section): the
     original 10k exceeded ACSL-6400/ACSL-6420's own shared datasheet RL-max (4k,
     Broadcom AV02-0235EN's ONE "Recommended Operating Conditions" table for the
     whole ACSL-6xx0 family) -- the same violation fix round 1 already corrected on
     opto-ni.kicad_sch, independently RE-VERIFIED against the datasheet here rather
     than inferred from that sibling sheet. 3.9k is the largest E24 value at or under
     that limit, on whichever rail (ISO_5V or +5V) each channel's own output side
     actually sits -- never 10k (this sheet's own former, now-stale value) and never
     the mule's own 1k.
  4. LED current-setting resistors are RAIL-AWARE (finding F1): 249R on +5V, 301R on
     ISO_5V. This is the only sheet with LEDs on both rails, so it is the only one
     where a single value is actually wrong -- see LED_R_OHMS_MAIN/LED_R_OHMS_ISO. The
     +5V figure matches opto-ni.kicad_sch's own value (the
     ACSL-6400/6420 family shares one set of electrical specs).
  5. ACSL-6420's own bi-directional (2/2) pin map is correct, per channel -- the SPECIFIC
     risk this task's own pin-level verification found: an all-in-one part cannot serve
     this sheet's own mixed-direction second package, and a bidirectional part's own
     "which two channels go which way" is exactly the kind of fact a permutation could
     silently get wrong while still looking fully connected.
  5b. THE STIM TRIGGER FAILS SAFE (rev B Task 4, 2026-12-07). Channel 2 is the one
     channel where "LED on" means "trigger": its LED is SOURCED from STIM_TRIG_INTAN_BUF
     through 237R with the cathode on DGND, and its VO2 (STIM_TRIG_INTAN_N, active LOW,
     pulled to ISO_5V) is inverted by U75 -- now an SN74AHCT540PW -- onto STIM_TRIG_INTAN.
     Losing +5V, J3 or ISO_5V then leaves the LED dark and the BNC LOW (simulated in
     prefab/spice/revb_stim). U75 inverts RHS_STIM twice (ch0, then ch1/ch2) so that
     channel keeps its rev-A polarity and LED wiring.
  6. No same-column real 2-pin part may have its own pin-to-pin reach overlap another's --
     the GENERAL form of opto-ni.kicad_sch's own real coordinate-collision defect
     (CH_ROW_DY's own account in gen_breakout_opto_ni.py), checked structurally (from real,
     rendered pin geometry) rather than only after an actual duplicate coordinate appears
     -- see check_row_pitch_guard.py's own check_row_pitch_exceeds_2pin_span(), imported
     below (added directly in this file at fix round 1, factored into that shared module
     at fix round 2 once three more checkers needed the identical guard).

`verify()` below re-derives the full channel/pin contract independently of
gen_breakout_opto_intan.py's own choices -- same "a checker that trusted the generator
would only be checking the generator against itself" discipline every prior checker in this
project already follows.

Regenerate the netlist this reads via:
    kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net \\
        hardware/breakout/breakout.kicad_sch

Usage:
    python3 hardware/gen/check_breakout_opto_intan_netlist.py [path/to/breakout.net]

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
DEFAULT_OPTO_INTAN_SCH = DEFAULT_BREAKOUT_SCH.parent / "sheets" / "opto-intan.kicad_sch"
OPTO_INTAN_SHEETFILE = "sheets/opto-intan.kicad_sch"

# ---------------------------------------------------------------------------
# Channel/contract constants -- redefined here from this task's own brief and Broadcom's
# own AV02-0235EN, NEVER imported from the generator.
# ---------------------------------------------------------------------------
ACSL6400_VALUE = "ACSL-6400-00TE"
ACSL6420_VALUE = "ACSL-6420-00TE"
ISO5V_SUPPLY_VALUE = "TMR 1-0511"  # FINDING F5, 2026-08-16 -- was LD1117S50TR_SOT223,
# a linear regulator off ISO_P12, which drew this sheet's whole 63-96 mA digital branch
# THROUGH the isolated +-12 V module and left it at 114-170% of its 66 mA per-rail
# rating. The TMR 1-0511 is an isolated DC/DC fed from +5V/DGND instead, so that load
# never touches ISO_P12. Regulated, unlike the TMA-0505S the audit originally named --
# see gen_breakout_opto_intan.py's own place_iso_5v_supply() for why that matters.
BAT54S_VALUE = "BAT54S"

# U63's EN 55032 class A INPUT FILTER -- layout task L1, 2026-11-20. Restated here from
# Traco's own document, never imported from the generator: "TMR 1(SM) Series -- EMI
# Consideration", rev. 2021-12-15, p.1 (the "External filter proposal" the TMR 1 datasheet
# links from its EMC Specifications, p.3). Figure "Suggested filter to comply with EN 55032
# Conducted Emissions Class A limits -- Single output models": C1 across the input on the
# source side of L1; L1 in series with +Vin; C2 from -Vin to -Vout. Table row "TMR 1-05xx":
# C1 4.7 uF / 50 V 1210 X7R, C2 220 pF / 2 kV 1808 X7R, L1 4.7 uH / 1.2 A SR0302.
ISO5V_FILTER_L_VALUE = "4.7uH/1.2A"
ISO5V_FILTER_C1_VALUE = "4.7uF/50V"
ISO5V_FILTER_C2_VALUE = "220pF/2kV"

ACSL6400_CH_PINS = {
    0: ("1", "2", "14"),
    1: ("3", "4", "13"),
    2: ("5", "6", "12"),
    3: ("7", "8", "11"),
}
ACSL6400_PIN_GND = ["9", "16"]
ACSL6400_PIN_VDD = ["10", "15"]

# ACSL-6420, Broadcom AV02-0235EN Figure 6/12 (both agree exactly) -- see
# gen_wl_sync_lib.py's own "ACSL-6420" comment. channel -> (anode, cathode, vo).
ACSL6420_DIR_1TO2 = {1: ("5", "6", "11"), 2: ("7", "8", "10")}
ACSL6420_DIR_2TO1 = {3: ("14", "13", "3"), 4: ("16", "15", "2")}
ACSL6420_PIN_GND1 = "1"
ACSL6420_PIN_VDD1 = "4"
ACSL6420_PIN_GND2 = "9"
ACSL6420_PIN_VDD2 = "12"

# FINDING F1, 2026-08-16 -- TWO values, one per anode rail. +5V reaches its LEDs
# through F4 and D3 (0.38-0.45V of series drop), ISO_5V is regulated locally with
# nothing in series, so the same resistor on both would over-drive the ISO_5V channels
# past the part's 15mA ABSOLUTE maximum. See gen_breakout_opto_intan.py's own
# LED_R_OHMS_MAIN/LED_R_OHMS_ISO comment for the derivation.
LED_R_OHMS_MAIN = "301"  # E96 -- LEDs fed from +5V (249 until ruling 161 (l), 2026-12-19: Q10 replaced D3)
LED_R_OHMS_ISO = "301"   # E96 -- LEDs fed from ISO_5V
# Rev B Task 4: the stim LED is SOURCED by a '541 pair on +5V, so its loop loses the
# high-side drop (VCC - VOH = 4.5 - 3.8 = 0.7 V at -8 mA, TI SCLS269Q p.5) instead of VOL;
# 249R falls to 7.8 mA worst case, and the 8-15 mA window then holds only 235-242R.
LED_R_OHMS_STIM_SOURCED = "274"  # 237 until ruling 161 (l)
PULLUP_OHMS = "3.9k"  # fix round 2 -- corrected from 10k, which exceeded ACSL-6400/
# ACSL-6420's own shared datasheet RL-max (4k). See module docstring, risk 3.

# Rev B: (ACSL-6420 channel, source net, Intan-side final net), direction 1->2.
OUTBOUND_CHANNELS = [
    (1, "BARCODE_INTAN_BUF", "BARCODE_INTAN"),
    (2, "STIM_TRIG_INTAN_BUF", "STIM_TRIG_INTAN"),
]
STIM_TRIG_CHANNEL = ("STIM_TRIG_INTAN_BUF", "STIM_TRIG_INTAN")
# Rev B Task 4 (risk 5b): VO2 is active LOW on its own net; U75 inverts it onto
# STIM_TRIG_INTAN. TI SCLS268N p.7: OE1 = OE2 = L -> Y = NOT A.
STIM_TRIG_VO_NET = "STIM_TRIG_INTAN_N"
STIM_INVERTER_VALUE = "SN74AHCT540PW"
STIM_LED_DRIVER_VALUE = "SN74AHCT541PW"
# ...and with ISO_5V off U75 drives nothing, so STIM_TRIG_INTAN needs its own pull-down
# to INTAN_GND against the Intan's 1 Mohm input, whose return the Intan guide (p.3) leaves
# unspecified: 10k holds it at 0.054 V against 1 Mohm to 5.5 V, under the 0.8 V VIL.
STIM_TRIG_PULLDOWN_OHMS = "10k"
# Rev A's U64 nets, which rev B removes (risk 1b).
REMOVED_INTAN_NETS = [f"{base}_INTAN{sfx}" for base in ("EVT_STROBE", "RWD_CMD", "RWD_DLVR") for sfx in ("", "_BUF", "_BNC")]
# FINDING F2, 2026-08-16 -- the inbound channel's LED is driven by a LOCAL BUFFER on
# ISO_5V (U75), not by Intan's own output pin through the 100R panel resistor. That
# resistor used to sit INSIDE the LED loop, making it 401R and the current 6.57 mA
# against a 7.0 mA switching minimum; it now does protection only. The buffer's TTL
# thresholds also retire the design's dependence on Intan's undocumented CONFIG4 switch
# position, which selected 3.3 V or 5.0 V outputs and silently broke the off-state at
# 3.3 V. See gen_breakout_opto_intan.py's own RHS_STIM_BUF_REF for the full account.
RHS_STIM_BUF_NET = "RHS_STIM_ISO_BUF"
RHS_STIM_BUF_VALUE = STIM_INVERTER_VALUE  # U75, inverting since rev B Task 4 (risk 5b)
RHS_STIM_INV_NET = "RHS_STIM_RAW_N"       # U75 ch0 output: RHS_STIM inverted once
RHS_STIM_CHANNEL = (RHS_STIM_BUF_NET, "RHS_STIM_OUT")

ALL_SOURCE_NETS = {c[1] for c in OUTBOUND_CHANNELS}  # DGND-side sources
ALL_OUTBOUND_FINAL = {c[2] for c in OUTBOUND_CHANNELS}  # INTAN-side finals

NON_ISOLATED_RAILS = {"+5V", "+3V3", "+12V", "-12V", "AGND", "DGND"}
ISOLATED_RAILS = {"ISO_5V", "INTAN_GND", "ISO_5V_RTN"}  # ISO_5V_RTN (the converter's own
# -Vout, joined to INTAN_GND at NT4) added 2026-11-20: the input filter's C2 lands on it,
# and a barrier-crossing part on a net this set did not list would have been invisible to
# _check_domain_pin_disjoint() rather than declared.
# RHS_STIM_OUT is the DGND-side (non-isolated) name for the inbound channel's own output
# -- NOT part of the isolated net set. RHS_STIM_RAW is the Intan-side (isolated) name for
# its own source, upstream of the LED.
ISOLATED_NETS = ISOLATED_RAILS | ALL_OUTBOUND_FINAL | {"RHS_STIM_RAW", RHS_STIM_BUF_NET,
                                                       RHS_STIM_INV_NET, STIM_TRIG_VO_NET}
NON_ISOLATED_NETS = NON_ISOLATED_RAILS | ALL_SOURCE_NETS | {"RHS_STIM_OUT"}


# ---------------------------------------------------------------------------
# Shared helpers -- duplicated from prior checkers' own technique, not imported.
# ---------------------------------------------------------------------------


def _find_bridging_resistor(nets: dict[str, list[Node]], net_a: str, net_b: str) -> str:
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


def _node_net(nets: dict[str, list[Node]], ref: str, pin: str) -> str:
    hits = [name for name, nodelist in nets.items() if any(n.ref == ref and n.pin == pin for n in nodelist)]
    check(len(hits) == 1, f"{ref}.{pin}: expected to be on exactly 1 net, found {hits}")
    return hits[0]


def _single_ref(values: dict[str, str], value: str) -> str:
    refs = [r for r, v in values.items() if v == value]
    check(len(refs) == 1, f"expected exactly 1 {value!r} instance, found {len(refs)}: {refs}")
    return refs[0]


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def _walk_outbound(nets, values, pkg_ref, ch_pins, led_hi, source_net, pu_hi, final_net, expect_pintype="open_collector") -> tuple[str, str]:
    """One outbound-style channel's own LED->pull-up walk. Returns (r_led, r_pu); raises
    on any mismatch. `pkg_ref` is asserted (not assumed) to actually drive `final_net`."""
    anode_pin, cathode_pin, vo_pin = ch_pins
    check(final_net in nets, f"missing contract net: {final_net!r}")
    oc_nodes = [n for n in nets[final_net] if n.pintype == expect_pintype]
    check(len(oc_nodes) == 1, f"{final_net}: expected exactly 1 {expect_pintype} VOx pin, found {oc_nodes} (all nodes: {nets[final_net]})")
    check(oc_nodes[0].ref == pkg_ref and oc_nodes[0].pin == vo_pin, f"{final_net}: expected {pkg_ref}.{vo_pin}, found {oc_nodes[0]}")

    r_pu = _find_bridging_resistor(nets, pu_hi, final_net)
    check(values.get(r_pu) == PULLUP_OHMS, f"{r_pu} ({final_net}'s own pull-up): expected {PULLUP_OHMS!r}, found {values.get(r_pu)!r}")
    other_hi_rails = (NON_ISOLATED_RAILS | ISOLATED_RAILS) - {pu_hi}
    on_other_rail = [rail for rail in other_hi_rails if any(n.ref == r_pu for n in nets.get(rail, []))]
    check(not on_other_rail, f"{r_pu} ({final_net}'s own pull-up) also has a pin on {on_other_rail} -- must be {pu_hi} only")

    check(source_net in nets, f"missing contract net: {source_net!r}")
    check(
        any(n.ref == pkg_ref and n.pin == cathode_pin for n in nets[source_net]),
        f"{source_net}: {pkg_ref} pin {cathode_pin} (CATHODE) not found -- expected the "
        f"LED's cathode driven directly from the source net",
    )
    anode_net = _node_net(nets, pkg_ref, anode_pin)
    check(anode_net != source_net, f"{pkg_ref} pin {anode_pin} (ANODE) is on the same net as CATHODE/source -- LED shorted")
    r_led = _find_bridging_resistor(nets, led_hi, anode_net)
    # Rail-aware, per F1 -- expected from the rail this LED's anode is ACTUALLY on
    # (`led_hi`, read from the same walk that verified the wiring), so the checker
    # cannot agree with a generator that picked the right value for the wrong rail.
    expect_r = LED_R_OHMS_ISO if led_hi == "ISO_5V" else LED_R_OHMS_MAIN
    check(values.get(r_led) == expect_r, f"{r_led} ({final_net}'s own LED resistor, anode on {led_hi}): expected {expect_r!r}, found {values.get(r_led)!r}")
    return r_led, r_pu


def _walk_stim_failsafe(nets, values, pkg_ref, ch_pins, source_net, final_net) -> set[str]:
    """Risk 5b: the stim trigger's channel, walked end to end. Returns its own refs
    (LED resistor, pull-up, inverter)."""
    anode_pin, cathode_pin, vo_pin = ch_pins
    cathode_net = _node_net(nets, pkg_ref, cathode_pin)
    check(
        cathode_net == "DGND",
        f"{pkg_ref} pin {cathode_pin} (CATHODE2, the stim LED) is on {cathode_net}, not DGND -- "
        f"a SUNK stim LED is lit at idle, so losing +5V or J3 darkens it and the Intan sees "
        f"a TRIGGER (risk 5b)",
    )
    anode_net = _node_net(nets, pkg_ref, anode_pin)
    r_led = _find_bridging_resistor(nets, source_net, anode_net)
    check(
        values.get(r_led) == LED_R_OHMS_STIM_SOURCED,
        f"{r_led} (the stim LED's sourced resistor): expected {LED_R_OHMS_STIM_SOURCED!r}, found {values.get(r_led)!r}",
    )
    on_rail = [rail for rail in NON_ISOLATED_RAILS | ISOLATED_RAILS if any(n.ref == r_led for n in nets.get(rail, []))]
    check(not on_rail, f"{r_led} (the stim LED's resistor) has a pin on {on_rail} -- it must hang from {source_net} only")
    drivers = [n for n in nets[source_net] if "tri_state" in n.pintype or "output" in n.pintype]
    check(
        len(drivers) == 2 and all(values.get(n.ref) == STIM_LED_DRIVER_VALUE for n in drivers),
        f"{source_net}: expected 2 paralleled {STIM_LED_DRIVER_VALUE} outputs sourcing the stim LED, found {drivers}",
    )

    vo_net = _node_net(nets, pkg_ref, vo_pin)
    check(vo_net == STIM_TRIG_VO_NET, f"{pkg_ref} pin {vo_pin} (VO2) is on {vo_net}, expected {STIM_TRIG_VO_NET}")
    r_pu = _find_bridging_resistor(nets, "ISO_5V", vo_net)
    check(values.get(r_pu) == PULLUP_OHMS, f"{r_pu} ({vo_net}'s own pull-up): expected {PULLUP_OHMS!r}, found {values.get(r_pu)!r}")
    other_hi_rails = (NON_ISOLATED_RAILS | ISOLATED_RAILS) - {"ISO_5V"}
    on_other_rail = [rail for rail in other_hi_rails if any(n.ref == r_pu for n in nets.get(rail, []))]
    check(not on_other_rail, f"{r_pu} ({vo_net}'s own pull-up) also has a pin on {on_other_rail} -- must be ISO_5V only")

    readers = [n for n in nets[vo_net] if n.pintype == "input"]
    check(len(readers) == 1, f"{vo_net}: expected exactly 1 buffer input reading VO2, found {readers}")
    inv = readers[0].ref
    check(
        values.get(inv) == STIM_INVERTER_VALUE,
        f"{vo_net} is read by {inv} ({values.get(inv)!r}), not an {STIM_INVERTER_VALUE} -- without the "
        f"inversion the Intan's stim input is HIGH whenever the LED is dark (risk 5b)",
    )
    ch = readers[0].pinfunction.split("_")[0][1:]
    out = [k for k, nl in nets.items() if any(n.ref == inv and (n.pinfunction or "").startswith(f"Y{ch}_") for n in nl)]
    check(out == [final_net], f"{inv} channel {ch} (input {vo_net}) drives {out}, expected [{final_net!r}]")
    drivers_out = [n for n in nets[final_net] if n.pintype in ("output", "tri_state", "open_collector", "bidirectional")]
    check(
        len(drivers_out) == 1 and drivers_out[0].ref == inv,
        f"{final_net}: expected {inv} Y{ch} as its only driver, found {drivers_out}",
    )
    for net, pins in (("ISO_5V", ("20",)), ("INTAN_GND", ("1", "10", "19"))):
        for pin in pins:
            check(any(n.ref == inv and n.pin == pin for n in nets.get(net, [])), f"{inv} pin {pin} not on {net}")
    on_gnd = {n.ref for n in nets.get("INTAN_GND", [])}
    pds = [n.ref for n in nets[final_net] if n.ref.startswith("R") and n.ref in on_gnd]
    check(
        len(pds) == 1 and values.get(pds[0]) == STIM_TRIG_PULLDOWN_OHMS,
        f"{final_net}: expected one {STIM_TRIG_PULLDOWN_OHMS} pull-down to INTAN_GND, found "
        f"{[(r, values.get(r)) for r in pds]} -- with ISO_5V off nothing else holds the stim "
        f"trigger LOW (risk 5b)",
    )
    return {r_led, r_pu, inv, pds[0]}


def _check_u64_removed(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Rev B risk 1b: no ACSL-6400 on the Intan side, and none of U64's nets left."""
    intan_6400 = sorted({n.ref for n in nets.get("INTAN_GND", []) + nets.get("ISO_5V", [])
                         if values.get(n.ref) == ACSL6400_VALUE})
    check(not intan_6400, f"ACSL-6400 package(s) {intan_6400} on INTAN_GND/ISO_5V -- rev B removed U64")
    left = sorted(n for n in REMOVED_INTAN_NETS if n in nets)
    check(not left, f"rev A Intan net(s) {left} remain -- rev B removed the strobe and reward legs to the Intan")
    return "No ACSL-6400 on the Intan side and none of U64's strobe/reward nets remain (rev B)."


def _check_package_b(nets: dict[str, list[Node]], values: dict[str, str]) -> tuple[str, str, set[str]]:
    """ACSL-6420, bi-directional 2/2. Rev B: channel 1 (BARCODE_INTAN) and channel 2
    (STIM_TRIG_INTAN), direction 1->2; channel 3 (RHS_STIM_OUT), direction 2->1.
    Returns (summary, pkg_ref, own_refs)."""
    check(STIM_TRIG_VO_NET in nets, f"missing contract net: {STIM_TRIG_VO_NET!r}")
    oc_nodes = [n for n in nets[STIM_TRIG_VO_NET] if n.pintype == "open_collector"]
    check(len(oc_nodes) == 1, f"{STIM_TRIG_VO_NET}: expected exactly 1 open_collector VOx pin, found {oc_nodes}")
    pkg_ref = oc_nodes[0].ref
    check(values.get(pkg_ref) == ACSL6420_VALUE, f"{pkg_ref}: expected Value {ACSL6420_VALUE!r}, found {values.get(pkg_ref)!r}")
    own_refs = {pkg_ref}

    # Channels 1-2: direction 1->2 -- LED on +5V/DGND, output (pull-up) on ISO_5V.
    for ch, source, final in OUTBOUND_CHANNELS:
        if (source, final) == STIM_TRIG_CHANNEL:
            own_refs.update(_walk_stim_failsafe(nets, values, pkg_ref, ACSL6420_DIR_1TO2[ch], source, final))
            continue
        r_led, r_pu = _walk_outbound(nets, values, pkg_ref, ACSL6420_DIR_1TO2[ch], "+5V", source, "ISO_5V", final)
        own_refs.update((r_led, r_pu))

    # Channel 3: direction 2->1 -- LED on ISO_5V/INTAN_GND, output (pull-up) on +5V.
    # RHS_STIM_RAW is the ISO-side protected signal (upstream of this channel's own
    # LED); RHS_STIM_OUT is the DGND-side output -- the ALREADY-ESTABLISHED bare
    # contract net (Task 8).
    source3, final3 = RHS_STIM_CHANNEL
    r_led3, r_pu3 = _walk_outbound(nets, values, pkg_ref, ACSL6420_DIR_2TO1[3], "ISO_5V", source3, "+5V", final3)
    own_refs.update((r_led3, r_pu3))

    check(any(n.ref == pkg_ref and n.pin == ACSL6420_PIN_GND1 for n in nets.get("DGND", [])), f"{pkg_ref} pin {ACSL6420_PIN_GND1} (GND1) not found on DGND")
    check(any(n.ref == pkg_ref and n.pin == ACSL6420_PIN_VDD1 for n in nets.get("+5V", [])), f"{pkg_ref} pin {ACSL6420_PIN_VDD1} (VDD1) not found on +5V")
    check(any(n.ref == pkg_ref and n.pin == ACSL6420_PIN_GND2 for n in nets.get("INTAN_GND", [])), f"{pkg_ref} pin {ACSL6420_PIN_GND2} (GND2) not found on INTAN_GND")
    check(any(n.ref == pkg_ref and n.pin == ACSL6420_PIN_VDD2 for n in nets.get("ISO_5V", [])), f"{pkg_ref} pin {ACSL6420_PIN_VDD2} (VDD2) not found on ISO_5V")

    return (
        f"Package B ({pkg_ref}, {ACSL6420_VALUE!r}): channels 1-2 (BARCODE_INTAN, "
        f"STIM_TRIG_INTAN; direction 1->2, LED on +5V/DGND -- the stim LED sourced, VO2 "
        f"inverted by {STIM_INVERTER_VALUE}, risk 5b) and channel 3 (RHS_STIM_OUT, direction "
        f"2->1, LED on ISO_5V/INTAN_GND) both walked end to end; VDD1/GND1 on +5V/DGND, "
        f"VDD2/GND2 on ISO_5V/INTAN_GND.",
        pkg_ref,
        own_refs,
    )


def _rhs_stim_clamp_ref(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """The BAT54S instance whose own pin 3 (COM) sits on RHS_STIM_RAW specifically --
    BAT54S is NOT unique project-wide (taskpc-digital.kicad_sch alone places 19 more,
    one per inbound task-PC channel), so this must be found by NET, not by a global
    Value scan (same reasoning check_breakout_opto_ni_netlist.py's own fix already
    established for ACSL-6400)."""
    check("RHS_STIM_RAW" in nets, "missing net: 'RHS_STIM_RAW'")
    candidates = [n.ref for n in nets["RHS_STIM_RAW"] if n.pin == "3" and values.get(n.ref) == BAT54S_VALUE]
    check(len(candidates) == 1, f"RHS_STIM_RAW: expected exactly 1 BAT54S pin 3 (COM), found {candidates}")
    return candidates[0]


def _check_rhs_stim_input_protection(nets: dict[str, list[Node]], values: dict[str, str]) -> tuple[str, set[str]]:
    """RHS_STIM_OUT's own inbound BNC -> 100R series -> BAT54S clamp (ISO_5V/INTAN_GND)
    -> RHS_STIM_RAW (module docstring, risk 1 / the global 'every panel input' constraint).
    Returns (summary, own_refs) -- the series resistor and clamp diode refs."""
    check("RHS_STIM_BNC" in nets, "missing net: 'RHS_STIM_BNC'")
    r_ref = _find_bridging_resistor(nets, "RHS_STIM_BNC", "RHS_STIM_RAW")
    check(values.get(r_ref) == "100", f"{r_ref} (RHS_STIM_OUT's own series resistor): expected '100', found {values.get(r_ref)!r}")

    d_ref = _rhs_stim_clamp_ref(nets, values)
    check(any(n.ref == d_ref and n.pin == "2" for n in nets.get("ISO_5V", [])), f"{d_ref} pin 2 (K, high clamp) not found on ISO_5V")
    check(any(n.ref == d_ref and n.pin == "1" for n in nets.get("INTAN_GND", [])), f"{d_ref} pin 1 (A, low clamp) not found on INTAN_GND")

    bnc_nodes = [n for n in nets["RHS_STIM_BNC"] if n.ref.startswith("J")]
    check(len(bnc_nodes) == 1, f"RHS_STIM_BNC: expected exactly 1 BNC connector pin, found {bnc_nodes}")

    # FINDING F2: the protected node feeds a LOCAL BUFFER, and NOT the LED directly. This
    # is the assertion that keeps the 100R doing protection only -- if the LED cathode ever
    # lands back on RHS_STIM_RAW, that resistor is inside the current loop again and the
    # channel is back to 6.57 mA against a 7.0 mA switching minimum.
    # Identified by RAIL, not by value: eleven SN74AHCT541PW sit on this board and only
    # this one is powered from ISO_5V. That is also the property worth asserting -- a
    # buffer for an isolated-domain signal that ended up on +5V would straddle the barrier.
    buf_candidates = sorted({
        n.ref for n in nets.get("ISO_5V", [])
        if values.get(n.ref) == RHS_STIM_BUF_VALUE
    })
    check(
        len(buf_candidates) == 1,
        f"expected exactly 1 {RHS_STIM_BUF_VALUE} powered from ISO_5V (the inbound stim "
        f"buffer, finding F2), found {buf_candidates}",
    )
    buf_ref = buf_candidates[0]
    # Rev B Task 4: U75 inverts, so RHS_STIM passes it TWICE -- ch0 onto RHS_STIM_RAW_N,
    # then the ch1/ch2 pair (finding F1's paralleled outputs: at 301R this LED draws ~10.5
    # mA, over one output's 7.5 mA budget) onto the LED's cathode -- and keeps its polarity.
    buf_inputs = [n.pin for n in nets["RHS_STIM_RAW"] if n.ref == buf_ref]
    check(len(buf_inputs) == 1, f"RHS_STIM_RAW: expected exactly 1 {buf_ref} input pin (the first inversion), found {buf_inputs}")
    check(RHS_STIM_INV_NET in nets, f"missing net: {RHS_STIM_INV_NET!r}")
    first = [n for n in nets[RHS_STIM_INV_NET] if n.ref == buf_ref and n.pintype == "tri_state"]
    second_in = [n for n in nets[RHS_STIM_INV_NET] if n.ref == buf_ref and n.pintype == "input"]
    check(len(first) == 1, f"{RHS_STIM_INV_NET}: expected 1 {buf_ref} output (the first inversion), found {first}")
    check(len(second_in) == 2, f"{RHS_STIM_INV_NET}: expected 2 {buf_ref} inputs (the paralleled second inversion), found {second_in}")
    led_drivers = [n for n in nets[RHS_STIM_BUF_NET] if n.ref == buf_ref and n.pintype == "tri_state"]
    check(
        sorted(n.pinfunction.split("_")[0][1:] for n in led_drivers)
        == sorted(n.pinfunction.split("_")[0][1:] for n in second_in),
        f"{RHS_STIM_BUF_NET}: its {buf_ref} outputs {led_drivers} are not the channels whose inputs are on "
        f"{RHS_STIM_INV_NET} ({second_in}) -- RHS_STIM would reach the LED inverted",
    )
    check(
        not [n for n in nets["RHS_STIM_RAW"] if values.get(n.ref, "").startswith("ACSL-")],
        "RHS_STIM_RAW: an optocoupler LED cathode sits on the PROTECTED node again -- it "
        "must sit on the buffer's output, or the 100R panel resistor is back inside the "
        "LED's own current loop (finding F2)",
    )
    check(
        not [n for n in nets.get("DGND", []) if n.ref == buf_ref],
        f"{buf_ref} (inbound stim buffer) has a pin on DGND -- every one of its unused "
        f"inputs and its own ground must reference INTAN_GND, this domain's own ground",
    )
    return f"RHS_STIM_OUT's own inbound protection: BNC -[100R {r_ref}]-> RHS_STIM_RAW -[BAT54S {d_ref} clamp to ISO_5V/INTAN_GND].", {r_ref, d_ref}


def _check_iso5v_supply(nets: dict[str, list[Node]], values: dict[str, str]) -> tuple[str, set[str]]:
    """ISO_5V's own source: a TMR 1-0511 isolated DC/DC -- primary on +5V/DGND, secondary
    on ISO_5V/INTAN_GND (module docstring, POWER; finding F5). Pin map verified against
    the datasheet's own Pinout table: 1 = -Vin, 2 = +Vin, 4 = +Vout, 6 = -Vout.

    THE INPUT SIDE IS THE POINT OF THIS CHECK, not decoration. The defect F5 fixed was
    invisible to every structural checker precisely because the old LDO's topology was
    perfectly correct -- VI on ISO_P12, GND on INTAN_GND, VO on ISO_5V, all as designed.
    What was wrong was WHICH RAIL its input current came from, which no connectivity
    assertion asks. So this check asserts the primary is on the NON-isolated side and
    explicitly that neither input pin has drifted back onto an isolated 12 V rail.
    Returns (summary, own_refs)."""
    ref = _single_ref(values, ISO5V_SUPPLY_VALUE)
    # +Vin is NOT on +5V any more (layout task L1, 2026-11-20): Traco's filter puts L1 in
    # series, so pin 2 sits on a net of its own and reaches +5V only through that
    # inductor. Both halves are asserted -- on its own net, AND that net is L1's far side
    # -- because "pin 2 not on +5V" alone would also pass with the converter unpowered.
    vin_nets = sorted(name for name, nl in nets.items() if any(n.ref == ref and n.pin == "2" for n in nl))
    check(len(vin_nets) == 1, f"{ref} pin 2 (+Vin) expected on exactly one net, found {vin_nets}")
    vin_net = vin_nets[0]
    check(
        vin_net != "+5V",
        f"{ref} pin 2 (+Vin) is directly on +5V -- the EN 55032 class A input filter's "
        f"series inductor (L1) has been bypassed; Traco's figure puts L1 between the "
        f"supply and +Vin",
    )
    l_ref = _single_ref(values, ISO5V_FILTER_L_VALUE)
    c1_ref = _single_ref(values, ISO5V_FILTER_C1_VALUE)
    c2_ref = _single_ref(values, ISO5V_FILTER_C2_VALUE)

    def _nets_of(part: str) -> list[str]:
        return sorted(name for name, nl in nets.items() if any(n.ref == part for n in nl))

    check(
        _nets_of(l_ref) == sorted(["+5V", vin_net]),
        f"filter inductor {l_ref} ({ISO5V_FILTER_L_VALUE}) should be in SERIES between +5V "
        f"and {ref}'s +Vin net {vin_net!r}, found it on {_nets_of(l_ref)}",
    )
    on_vin = sorted((n.ref, n.pin) for n in nets[vin_net] if not n.ref.startswith("#"))
    check(
        on_vin == sorted([(l_ref, n.pin) for n in nets[vin_net] if n.ref == l_ref] + [(ref, "2")])
        and len(on_vin) == 2,
        f"{vin_net}: expected exactly {l_ref} and {ref} pin 2, found {on_vin} -- Traco's "
        f"figure draws NOTHING between L1 and +Vin; a capacitor here turns the published "
        f"L-C into a C-L-C that was not what was tested",
    )
    check(
        _nets_of(c1_ref) == ["+5V", "DGND"],
        f"filter capacitor C1 {c1_ref} ({ISO5V_FILTER_C1_VALUE}) should be across the "
        f"incoming supply, +5V to DGND, on the SOURCE side of L1; found it on {_nets_of(c1_ref)}",
    )
    check(
        _nets_of(c2_ref) == ["DGND", "ISO_5V_RTN"],
        f"filter capacitor C2 {c2_ref} ({ISO5V_FILTER_C2_VALUE}) should run -Vin to -Vout, "
        f"DGND to ISO_5V_RTN, as Traco draw it; found it on {_nets_of(c2_ref)} -- on "
        f"INTAN_GND instead of ISO_5V_RTN its HF current returns through NT4 and the Intan "
        f"reference rather than closing at the converter",
    )
    check(any(n.ref == ref and n.pin == "1" for n in nets.get("DGND", [])), f"{ref} pin 1 (-Vin) not found on DGND")
    check(any(n.ref == ref and n.pin == "4" for n in nets.get("ISO_5V", [])), f"{ref} pin 4 (+Vout) not found on ISO_5V")
    check(any(n.ref == ref and n.pin == "6" for n in nets.get("ISO_5V_RTN", [])), f"{ref} pin 6 (-Vout) not found on ISO_5V_RTN")
    # NT4: ISO_5V_RTN joined to INTAN_GND at exactly one NetTie_2. The converter's
    # secondary return is deliberately NOT merged straight into INTAN_GND -- two isolated
    # secondaries' power_output pins on one net is a real ERC pin_to_pin error, and the
    # board's own answer to that (NT1/NT2/NT3) is an explicit single-point tie. It also
    # keeps this switcher's return current off the INA105s' reference by construction.
    tie = ({n.ref for n in nets.get("ISO_5V_RTN", [])}
           & {n.ref for n in nets.get("INTAN_GND", [])})
    check(
        tie == {"NT4"},
        f"ISO_5V_RTN and INTAN_GND should be joined by EXACTLY the net tie NT4, found "
        f"{tie or 'nothing'} -- if they are merged directly the switcher's return runs "
        f"through the Intan analog reference wherever the plane happens to connect",
    )
    for iso_rail in ("ISO_P12", "ISO_N12"):
        on_iso = [n.pin for n in nets.get(iso_rail, []) if n.ref == ref]
        check(
            not on_iso,
            f"{ref} has pin(s) {on_iso} on {iso_rail} -- ISO_5V's supply must draw its "
            f"input current from the NON-isolated side. Drawing it from an isolated rail "
            f"is finding F5's original defect: the IH1215D is rated 66 mA per rail and "
            f"this branch is 63-96 mA.",
        )
    return (
        f"ISO_5V's own source ({ref}, {ISO5V_SUPPLY_VALUE!r}, isolated DC/DC): +Vin on "
        f"{vin_net} (from +5V through {l_ref}), -Vin on DGND, +Vout on ISO_5V, -Vout on "
        f"ISO_5V_RTN (tied to INTAN_GND at NT4) -- and no pin on ISO_P12/ISO_N12, so its "
        f"input current does not load the isolated module. EN 55032 class A input filter "
        f"(Traco EMI Consideration, TMR 1-05xx row): C1 {c1_ref} {ISO5V_FILTER_C1_VALUE} "
        f"+5V/DGND, L1 {l_ref} {ISO5V_FILTER_L_VALUE} in series, C2 {c2_ref} "
        f"{ISO5V_FILTER_C2_VALUE} DGND/ISO_5V_RTN.",
        {ref, l_ref, c1_ref, c2_ref},
    )


def _check_all_bncs(nets: dict[str, list[Node]], values: dict[str, str]) -> tuple[str, set[str]]:
    """Rev B: 3 BNC ports (2 outbound + 1 inbound) on 2 dual bodies, the fourth port a
    spare with its centre unconnected; every shell on INTAN_GND, no two channels sharing
    one port. Returns (summary, own_refs)."""
    # Each of the 5 OUTBOUND connectors now sits on `<channel>_BNC`, one 100R series
    # resistor away from the channel's own output net (finding M3's class, extended
    # 2026-08-16 -- see gen_breakout_opto_intan.py's own place_bnc()). The inbound channel
    # keeps RHS_STIM_BNC, which was already behind its own 100R. So the connector is never
    # on the driver's net, which is the property that changed.
    driven_nets = set(ALL_OUTBOUND_FINAL)
    expected_center_nets = {f"{n}_BNC" for n in driven_nets} | {"RHS_STIM_BNC"}
    check(len(expected_center_nets) == 3, f"internal inconsistency: expected 3 BNC center nets, computed {len(expected_center_nets)}")
    all_bnc_refs = set()
    for net in sorted(driven_nets):
        r_ref = _find_bridging_resistor(nets, net, f"{net}_BNC")
        check(
            values.get(r_ref) == "100",
            f"{net}: series resistor {r_ref} to its connector should be '100', found "
            f"{values.get(r_ref)!r} -- every panel connection on this board carries series "
            f"resistance, and these five outbound BNCs were the exception until 2026-08-16",
        )
        check(
            not [n for n in nets[net] if n.ref.startswith("J")],
            f"{net}: a BNC connector still sits on the DRIVER's own net -- it must sit on "
            f"{net}_BNC, behind the series resistor",
        )
    all_bnc_ports = set()
    for net in expected_center_nets:
        check(net in nets, f"missing net: {net!r}")
        j_nodes = [n for n in nets[net] if n.ref.startswith("J")]
        check(len(j_nodes) == 1, f"{net}: expected exactly 1 BNC connector pin, found {j_nodes}")
        ref, centre_pin = j_nodes[0].ref, j_nodes[0].pin
        check(
            centre_pin in BNC_PORT_SHELL,
            f"{net}: lands on {ref} pin {centre_pin}, which is not a centre-conductor pad "
            f"({sorted(BNC_PORT_SHELL)}) -- a signal wired to a SHELL pad exports a clean "
            f"netlist and a dead channel",
        )
        shell_pin = BNC_PORT_SHELL[centre_pin]
        check(
            any(n.ref == ref and n.pin == shell_pin for n in nets.get("INTAN_GND", [])),
            f"{ref} port {centre_pin}/{shell_pin} (on {net}): this port's own shell is not on INTAN_GND",
        )
        all_bnc_refs.add(ref)
        all_bnc_ports.add((ref, centre_pin))
    # FINDING F6: ports, not references, because a dual body legitimately appears twice.
    # Rev B: 3 signal ports on 2 dual bodies (rev A: 6 on 3).
    check(
        len(all_bnc_ports) == 3,
        f"expected 3 DISTINCT BNC ports, found {len(all_bnc_ports)}: {sorted(all_bnc_ports)}",
    )
    check(
        len(all_bnc_refs) == 2,
        f"expected 3 ports on 2 dual bodies (finding F6, rev B), found {len(all_bnc_refs)}: {sorted(all_bnc_refs)}",
    )
    # The fourth port is a spare: centre unconnected, shell still on INTAN_GND.
    for ref in sorted(all_bnc_refs):
        for centre, shell in BNC_PORT_SHELL.items():
            if (ref, centre) in all_bnc_ports:
                continue
            centre_nets = [k for k, nl in nets.items() if any(n.ref == ref and n.pin == centre for n in nl)]
            check(
                all(k.startswith("unconnected-") for k in centre_nets),
                f"{ref} spare port {centre}/{shell}: centre is on {centre_nets}, expected unconnected",
            )
            check(
                any(n.ref == ref and n.pin == shell for n in nets.get("INTAN_GND", [])),
                f"{ref} spare port {centre}/{shell}: this port's own shell is not on INTAN_GND",
            )
    return (
        f"All 3 BNC PORTS on {len(all_bnc_refs)} dual bodies ({sorted(all_bnc_refs)}) "
        f"confirmed: each port distinct, each port's own shell on INTAN_GND, centre on "
        f"the right channel net."
    ), all_bnc_refs


def _check_domain_pin_disjoint(nets: dict[str, list[Node]], values: dict[str, str], own_refs: set[str], barrier_refs: set[str],
                               extra_non_isolated_nets: frozenset[str] = frozenset()) -> str:
    """The Intan-isolated domain must be PIN-DISJOINT from every non-isolated rail and
    source/RHS_STIM_OUT net, except the ACSL-6400/6420 packages themselves, straddling
    by design (module docstring, risk 2).

    SCOPED TO `own_refs` -- every reference the other checks in this file discovered as
    genuinely part of opto-intan.kicad_sch (both packages, every channel's own LED/
    pull-up resistor, the LDO, the clamp diode, the series resistor, all 6 BNCs) --
    DELIBERATELY NOT a blind scan of "every node on ISO_5V/INTAN_GND/+5V/DGND/etc.
    project-wide". Confirmed empirically why the blind version is wrong, not assumed:
    mux-intan.kicad_sch's own 8 INA105KU difference amplifiers EACH carry a real pin on
    BOTH INTAN_GND (isolated) and AGND (non-isolated) -- Task 10c's own already-reviewed
    analog design, which senses relative to AGND at one leg while running its own supply
    from the isolated rail, a DELIBERATE partial-isolation choice for the analog fan-out
    that is explicitly NOT the same guarantee this task's own DIGITAL optocoupler barrier
    makes (spec's own architecture note: analog fan-out uses differential receive and
    NRSE, not galvanic isolation; only the digital crossings are optocoupled). Task 7's
    own isolated DC-DC (U2) straddles +12V/DGND vs INTAN_GND identically, by design, as
    the isolated supply itself. Scanning by rail name alone pulled BOTH sets of
    already-reviewed, out-of-this-task's-scope components in as false positives before
    this fix -- restricting to own_refs excludes them correctly without re-litigating
    Task 7's or Task 10c's own, separately-reviewed designs.
    """
    isolated_nodes = {(ref, pin) for name in ISOLATED_NETS for n in nets.get(name, []) if (ref := n.ref) in own_refs for pin in (n.pin,)}
    # `extra_non_isolated_nets`: the converter's own +Vin net behind the filter inductor --
    # non-isolated, but named after the converter's refdes, so discovered by the caller
    # rather than listed in NON_ISOLATED_NETS.
    non_isolated_nodes = {(ref, pin) for name in NON_ISOLATED_NETS | extra_non_isolated_nets for n in nets.get(name, []) if (ref := n.ref) in own_refs for pin in (n.pin,)}
    isolated_refs = {ref for ref, _pin in isolated_nodes}
    non_isolated_refs = {ref for ref, _pin in non_isolated_nodes}
    straddling = isolated_refs & non_isolated_refs

    check(
        straddling == barrier_refs,
        f"unexpected straddling references, among opto-intan.kicad_sch's own {len(own_refs)} "
        f"components, between the Intan-isolated domain and non-isolated rails: "
        f"{straddling - barrier_refs or 'none'} (expected only the {len(barrier_refs)} "
        f"barrier parts {sorted(barrier_refs)}); missing expected straddlers: {barrier_refs - straddling or 'none'}",
    )
    check(
        isolated_refs | non_isolated_refs <= own_refs,
        "internal check error: a ref outside own_refs leaked into the domain scan",
    )
    return (
        f"Intan-isolated domain (ISO_5V/INTAN_GND/all *_INTAN nets/RHS_STIM_RAW) is "
        f"pin-disjoint from every non-isolated rail/*_BUF/source net/RHS_STIM_OUT, among "
        f"opto-intan.kicad_sch's own {len(own_refs)} components, except the "
        f"{len(barrier_refs)} barrier parts {sorted(barrier_refs)}, straddling by design."
    )


_GLOBAL_LABEL_RE = re.compile(r'\(global_label "([^"]+)"\s*\(shape \w+\)\s*\(at ([\-0-9.]+) ([\-0-9.]+)')


def _check_no_coordinate_collisions(sch_text: str) -> str:
    coords: dict[tuple[float, float], set[str]] = {}
    for m in _GLOBAL_LABEL_RE.finditer(sch_text):
        name, x, y = m.group(1), round(float(m.group(2)), 3), round(float(m.group(3)), 3)
        coords.setdefault((x, y), set()).add(name)
    check(len(coords) > 40, f"suspiciously few distinct label coordinates found ({len(coords)}) -- is this really opto-intan.kicad_sch's own rendered text?")
    collisions = {k: v for k, v in coords.items() if len(v) > 1}
    check(
        not collisions,
        f"{len(collisions)} coordinate(s) in opto-intan.kicad_sch carry more than one "
        f"DISTINCT global-label net name -- a real electrical short: {list(collisions.items())[:5]}",
    )
    return f"No coordinate collisions: all {len(coords)} distinct global-label positions in opto-intan.kicad_sch carry exactly one net name each."


# ---------------------------------------------------------------------------
# GENERAL row-pitch-vs-2-pin-part-span guard -- fix round 1 (added directly in this file
# and in check_breakout_opto_ni_netlist.py); FACTORED OUT to check_row_pitch_guard.py at
# fix round 2, once the identical guard needed back-porting to three more checkers that had
# never had it (see that module's own docstring for the full account of why this ONE check
# -- unlike every sheet-specific check in this file -- has no sheet-specific parameters,
# and so graduated from "duplicated" to "shared"). `_check_no_coordinate_collisions()`
# above catches an ACTUAL duplicate label coordinate, which needs the real bad schematic to
# exist first; the imported guard instead checks the STRUCTURAL property (no same-column
# 2-pin part's own real pin-reach overlaps another's) that prevents one from ever being
# possible, independently of whether THIS sheet's own current layout happens to trip an
# exact coincidence. `check_row_pitch_exceeds_2pin_span()`/`self_test_row_pitch()`,
# imported above, are called against opto-intan.kicad_sch's own real rendered text in
# main() below -- the non-vertical-2-pin-part exclusion that skips THIS sheet's own BNC
# jacks rather than force-fitting them (found necessary during fix round 1's own
# development, see task-11-report.md) lives in that shared module now, inherited
# unchanged.
# ---------------------------------------------------------------------------


def _check_one_led_per_source_net(nets, sheet_label: str, source_nets) -> str:
    """Every LED cathode net named by this sheet's own channel table carries EXACTLY ONE
    optocoupler LED cathode pin, BOARD-WIDE.

    Not a stylistic check. Each ACSL LED here is fed from +5V through 249R (or ISO_5V
    through 301R) and draws ~10-13mA -- a value chosen to sit inside the part's own
    7-15mA recommended band and clear of its 7.0mA worst-case switching threshold, so it
    cannot simply be lowered.
    Two LEDs on one net means two LEDs on one driver pin: 14.7mA against SN74HCT541's 6mA
    IOL, or against SN74HCT32's 4mA. This board shipped that defect on five nets at once
    (EVT_STROBE_BUF, RWD_CMD_BUF, STIM_TRIG_BUF, BARCODE_PI, RWD_DLVR -- each feeding an
    NI LED and an Intan LED from one pin), and it is INVISIBLE to any check that reasons
    about one sheet at a time: opto-ni sees one LED on the net, opto-intan sees one LED on
    the net, and neither can see the other. So this check deliberately counts across the
    WHOLE exported netlist, not just this sheet's own references.

    See gen_breakout_taskpc_digital.py's own SECOND_LEG_CHANNELS for the fix and the
    per-pin numbers.
    """
    # Rev B Task 4: an LED SOURCED from the net through one resistor (the stim trigger's,
    # risk 5b) counts as that net's LED exactly like a cathode sitting on it.
    def _sourced(source):
        rs = {n.ref for n in nets[source] if n.ref.startswith("R")}
        return [n for k, nl in nets.items() if k != source and any(m.ref in rs for m in nl)
                for n in nl if (n.pinfunction or "").startswith("ANODE")]
    for source in sorted(source_nets):
        check(source in nets, f"{sheet_label}: missing source net {source!r}")
        cathodes = [n for n in nets[source] if (n.pinfunction or "").startswith("CATHODE")] + _sourced(source)
        check(
            len(cathodes) == 1,
            f"{source}: carries {len(cathodes)} optocoupler LED cathode pin(s) board-wide "
            f"({[(n.ref, n.pin) for n in cathodes]}), expected exactly 1. Two LEDs on one "
            f"net is two LEDs on one driver pin -- ~14.7mA against a 6mA (SN74HCT541) or "
            f"4mA (SN74HCT32) IOL. Give the second one its own buffered leg "
            f"(gen_breakout_taskpc_digital.py's own SECOND_LEG_CHANNELS).",
        )
    return (
        f"{sheet_label}: all {len(source_nets)} LED source nets carry exactly one LED "
        f"cathode pin board-wide -- one optocoupler LED per driver pin, counted across "
        f"the whole netlist rather than this sheet alone."
    )


def verify(nets: dict[str, list[Node]], values: dict[str, str]) -> list[str]:
    summary = []
    summary.append(_check_one_led_per_source_net(nets, "opto-intan", ALL_SOURCE_NETS))
    summary.append(_check_u64_removed(nets, values))
    b_summary, pkg_b_ref, b_refs = _check_package_b(nets, values)
    summary.append(b_summary)
    supply_summary, supply_refs = _check_iso5v_supply(nets, values)
    summary.append(supply_summary)
    rhs_summary, rhs_refs = _check_rhs_stim_input_protection(nets, values)
    summary.append(rhs_summary)
    bnc_summary, bnc_refs = _check_all_bncs(nets, values)
    summary.append(bnc_summary)

    own_refs = b_refs | supply_refs | rhs_refs | bnc_refs
    # Rev B (2026-12-07): ONE package now -- U64 (package A) is gone -- so the barrier set
    # below is the ACSL-6420, the TMR 1-0511 and the filter's C2.
    #
    # THREE straddling references now, not two -- finding F5. The ISO_5V supply used
    # to be an LDO living wholly inside the Intan domain (ISO_P12 in, ISO_5V out, all
    # INTAN_GND-referenced); the TMR 1-0511 that replaced it is an isolated DC/DC whose
    # primary sits on +5V/DGND, so it crosses the barrier BY DESIGN exactly as the two
    # ACSL packages and Task 7's own IH1215D do. Listing it explicitly keeps this an
    # EXACT set comparison: an unexpected straddler is still a failure, and a missing
    # expected one is too.
    #
    # FOUR as of layout task L1 (2026-11-20): the input filter's C2 runs -Vin to -Vout,
    # DGND to ISO_5V_RTN, because that is where Traco's own EN 55032 figure draws it. It
    # is a deliberate, 2 kV-rated crossing and is listed for the same reason the converter
    # is -- so the comparison stays exact. The filter's other two parts (L1, C1) are in
    # own_refs and must NOT straddle; this check is what holds them to that.
    iso5v_supply_ref = _single_ref(values, ISO5V_SUPPLY_VALUE)
    filter_c2_ref = _single_ref(values, ISO5V_FILTER_C2_VALUE)
    vin_net = _node_net(nets, iso5v_supply_ref, "2")
    summary.append(_check_domain_pin_disjoint(
        nets, values, own_refs, {pkg_b_ref, iso5v_supply_ref, filter_c2_ref},
        extra_non_isolated_nets=frozenset({vin_net})))

    # ISO_P12 deliberately NOT listed any more (finding F5): this sheet no longer
    # consumes it at all, which is the whole point of the change. Asserting its presence
    # here would pass on a board-wide net this sheet has nothing to do with.
    for rail in ("+5V", "DGND", "ISO_5V", "INTAN_GND"):
        check(rail in nets, f"missing consumed/produced rail: {rail!r}")
    return summary


# ---------------------------------------------------------------------------
# Self-test: negative controls confirming the checks above actually fire.
# ---------------------------------------------------------------------------


def _assert_fails(nets, values, expect_substring: str, label: str) -> str:
    try:
        verify(nets, values)
    except CheckFailure as e:
        check(expect_substring in str(e), f"self-test {label!r}: wrong complaint (expected {expect_substring!r}, got: {e})")
        return str(e)
    raise CheckFailure(f"self-test {label!r}: verify() did NOT raise on a corrupted netlist")


def self_test(good_nets: dict[str, list[Node]], good_values: dict[str, str]) -> list[str]:
    results = []
    # (0) THE CROSS-SHEET LOAD DEFECT -- the mirror image of opto-ni's own control of the
    # same name: an opto-NI LED cathode landing on THIS sheet's source net, which is
    # exactly the shape of "two LEDs on one driver pin". See
    # _check_one_led_per_source_net() for why this must be counted board-wide.
    doubled = copy.deepcopy(good_nets)
    doubled["STIM_TRIG_INTAN_BUF"] = list(doubled["STIM_TRIG_INTAN_BUF"]) + [
        Node("U61", "2", "CATHODE1_2", "passive")
    ]
    msg = _assert_fails(doubled, good_values, "expected exactly 1", "a second LED cathode added to STIM_TRIG_INTAN_BUF")
    results.append(f"Two optocoupler LEDs on one driver pin (STIM_TRIG_INTAN_BUF gains opto-ni's own U61 cathode): caught -- {msg}")


    # (1) Pull-up value drift on an outbound channel -- specifically BACK to this
    # sheet's own former, now-stale, datasheet-RL-max-violating 10k (fix round 2's own
    # most meaningful regression to guard against: someone "fixing" this back to what
    # looks like the more conservative value).
    drifted = dict(good_values)
    r_pu = _find_bridging_resistor(good_nets, "ISO_5V", "BARCODE_INTAN")
    drifted[r_pu] = "10k"
    msg = _assert_fails(good_nets, drifted, "expected '3.9k'", f"{r_pu} (BARCODE_INTAN's own pull-up) drifted 3.9k->10k (the stale, RL-max-violating value)")
    results.append(f"Pull-up value drift (3.9k -> the stale 10k, BARCODE_INTAN, {r_pu}): caught -- {msg}")

    # (2) Pull-up value drift on the inbound channel (RHS_STIM_OUT's own, +5V-referenced)
    # -- the mule's own 1k, the same drift target opto-ni.kicad_sch's own analogous
    # self-test uses.
    drifted2 = dict(good_values)
    r_pu2 = _find_bridging_resistor(good_nets, "+5V", "RHS_STIM_OUT")
    drifted2[r_pu2] = "1k"
    msg = _assert_fails(good_nets, drifted2, "expected '3.9k'", f"{r_pu2} (RHS_STIM_OUT's own pull-up) drifted 3.9k->1k (the mule's own value)")
    results.append(f"Pull-up value drift (3.9k -> the mule's own 1k, RHS_STIM_OUT, {r_pu2}): caught -- {msg}")

    # (3) THE domain-defeating hazard: an outbound channel's own pull-up ALSO wired to
    # +5V (shorting the isolated rail onto the non-isolated one) -- ADD a stray node,
    # don't move the real one (same reasoning as every other checker's identical control).
    also_5v = copy.deepcopy(good_nets)
    r_pu3 = _find_bridging_resistor(good_nets, "ISO_5V", STIM_TRIG_VO_NET)
    stray = next(n for n in good_nets["ISO_5V"] if n.ref == r_pu3)
    also_5v.setdefault("+5V", []).append(stray)
    msg = _assert_fails(also_5v, good_values, "also has a pin on", f"{r_pu3} ({STIM_TRIG_VO_NET}'s own pull-up) also wired to +5V")
    results.append(f"Pull-up also wired to +5V (defeats the isolation barrier, {STIM_TRIG_VO_NET}, {r_pu3}): caught -- {msg}")

    # (4) LED resistor value drift.
    drifted4 = dict(good_values)
    pkg_ref = next(n.ref for n in good_nets["BARCODE_INTAN"] if n.pintype == "open_collector")
    anode_net = _node_net(good_nets, pkg_ref, ACSL6420_DIR_1TO2[1][0])
    r_led = _find_bridging_resistor(good_nets, "+5V", anode_net)
    drifted4[r_led] = "330"
    # Asserts on the complaint text built from LED_R_OHMS_MAIN, which changed at F1 -- a
    # control still asserting on "expected '430'" would fail as "wrong complaint".
    msg = _assert_fails(good_nets, drifted4, f"expected {LED_R_OHMS_MAIN!r}", f"{r_led} (BARCODE_INTAN's own LED resistor) drifted {LED_R_OHMS_MAIN}->330")
    results.append(f"LED resistor value drift ({LED_R_OHMS_MAIN} -> 330, BARCODE_INTAN, {r_led}): caught -- {msg}")

    # (4b) Rev B risk 1b: U64 put back (an ACSL-6400 with a pin on INTAN_GND).
    readded = copy.deepcopy(good_nets)
    readded["INTAN_GND"] = readded["INTAN_GND"] + [Node("UX64", "9", "GND", "power_in")]
    msg = _assert_fails(readded, good_values | {"UX64": ACSL6400_VALUE}, "rev B removed U64", "an ACSL-6400 put back on INTAN_GND")
    results.append(f"ACSL-6400 put back on the Intan side: caught -- {msg}")

    # (4c) Rev B risk 1b: a strobe leg to the Intan put back.
    strobe = copy.deepcopy(good_nets)
    strobe["EVT_STROBE_INTAN"] = [Node("UX64", "14", "VO1", "open_collector")]
    msg = _assert_fails(strobe, good_values, "rev A Intan net(s)", "EVT_STROBE_INTAN put back")
    results.append(f"EVT_STROBE_INTAN put back: caught -- {msg}")

    # (4d) ACSL-6420 channel swap within one direction: barcode and stim trigger VOx
    # pins exchanged (channels 1 and 2).
    swapped12 = copy.deepcopy(good_nets)
    a_idx = next(i for i, n in enumerate(swapped12["BARCODE_INTAN"]) if n.pintype == "open_collector")
    b_idx = next(i for i, n in enumerate(swapped12[STIM_TRIG_VO_NET]) if n.pintype == "open_collector")
    swapped12["BARCODE_INTAN"][a_idx], swapped12[STIM_TRIG_VO_NET][b_idx] = swapped12[STIM_TRIG_VO_NET][b_idx], swapped12["BARCODE_INTAN"][a_idx]
    msg = _assert_fails(swapped12, good_values, "expected", f"BARCODE_INTAN/{STIM_TRIG_VO_NET} VOx nodes swapped")
    results.append(f"ACSL-6420 channel 1/2 permutation (BARCODE_INTAN <-> {STIM_TRIG_VO_NET} VOx pins): caught -- {msg}")

    # (5) ACSL-6420 channel-direction permutation: swap STIM_TRIG_INTAN's own VOx node
    # with RHS_STIM_OUT's own VOx node (simulating a generator edit that assigns the
    # wrong physical channel/direction to a signal -- the exact "plausible but wrong"
    # class this task's own brief warns about).
    swapped = copy.deepcopy(good_nets)
    a_idx = next(i for i, n in enumerate(swapped[STIM_TRIG_VO_NET]) if n.pintype == "open_collector")
    b_idx = next(i for i, n in enumerate(swapped["RHS_STIM_OUT"]) if n.pintype == "open_collector")
    swapped[STIM_TRIG_VO_NET][a_idx], swapped["RHS_STIM_OUT"][b_idx] = swapped["RHS_STIM_OUT"][b_idx], swapped[STIM_TRIG_VO_NET][a_idx]
    msg = _assert_fails(swapped, good_values, "expected", "STIM_TRIG_INTAN/RHS_STIM_OUT own VOx nodes swapped (wrong-direction channel assignment)")
    results.append(f"ACSL-6420 channel/direction permutation (STIM_TRIG_INTAN <-> RHS_STIM_OUT own VOx pins): caught -- {msg}")

    # (6) RHS_STIM_OUT's own clamp diode moved off INTAN_GND (a real, silent hazard --
    # the low-side clamp reference lost).
    moved = copy.deepcopy(good_nets)
    d_ref = _rhs_stim_clamp_ref(good_nets, good_values)
    d_low_node = next(n for n in good_nets["INTAN_GND"] if n.ref == d_ref)
    moved["INTAN_GND"] = [n for n in moved["INTAN_GND"] if n != d_low_node]
    msg = _assert_fails(moved, good_values, "not found on INTAN_GND", f"{d_ref} pin 1 (A, low clamp) dropped from INTAN_GND")
    results.append(f"RHS_STIM_OUT clamp diode's own low-side reference dropped ({d_ref}): caught -- {msg}")

    # (7) A BNC shell disconnected from INTAN_GND (simulating a dropped/misrouted shell tie).
    no_shell = copy.deepcopy(good_nets)
    # BARCODE_INTAN_BNC, not BARCODE_INTAN: the connector moved behind its own 100R at
    # the M3-class extension (2026-08-16), so the driver net no longer carries a J pin.
    bnc_ref_on_barcode = next(n.ref for n in good_nets["BARCODE_INTAN_BNC"] if n.ref.startswith("J"))
    shell_node = next(n for n in good_nets["INTAN_GND"] if n.ref == bnc_ref_on_barcode)
    no_shell["INTAN_GND"] = [n for n in no_shell["INTAN_GND"] if n != shell_node]
    # Asserts on "shell is not on INTAN_GND" -- the invariant part. The old text named
    # "pin 2", which finding F6 turned into "pin 2 or pin 4 depending on which port".
    msg = _assert_fails(no_shell, good_values, "shell is not on INTAN_GND", f"{bnc_ref_on_barcode}'s own shell dropped from INTAN_GND")
    results.append(f"BNC shell disconnected from INTAN_GND ({bnc_ref_on_barcode}, BARCODE_INTAN): caught -- {msg}")

    # (8) Input filter, the pre-L1 state verbatim: the converter's +Vin straight on +5V,
    # the series inductor bypassed.
    supply = _single_ref(good_values, ISO5V_SUPPLY_VALUE)
    vin_net = _node_net(good_nets, supply, "2")
    bypassed = copy.deepcopy(good_nets)
    vin_node = next(n for n in good_nets[vin_net] if n.ref == supply)
    bypassed[vin_net] = [n for n in bypassed[vin_net] if n != vin_node]
    bypassed["+5V"] = bypassed["+5V"] + [vin_node]
    msg = _assert_fails(bypassed, good_values, "has been bypassed", f"{supply} +Vin moved back onto +5V")
    results.append(f"Input filter inductor bypassed ({supply} +Vin directly on +5V): caught -- {msg}")

    # (9) Input filter C2 returned to INTAN_GND instead of the converter's own -Vout net.
    c2 = _single_ref(good_values, ISO5V_FILTER_C2_VALUE)
    moved_c2 = copy.deepcopy(good_nets)
    c2_node = next(n for n in good_nets["ISO_5V_RTN"] if n.ref == c2)
    moved_c2["ISO_5V_RTN"] = [n for n in moved_c2["ISO_5V_RTN"] if n != c2_node]
    moved_c2["INTAN_GND"] = moved_c2["INTAN_GND"] + [c2_node]
    msg = _assert_fails(moved_c2, good_values, "should run -Vin to -Vout", f"{c2} moved from ISO_5V_RTN to INTAN_GND")
    results.append(f"Input filter C2 on INTAN_GND instead of ISO_5V_RTN ({c2}): caught -- {msg}")

    # (10) A capacitor added between L1 and +Vin -- the "obvious improvement" that turns
    # Traco's published L-C into an untested C-L-C.
    extra = copy.deepcopy(good_nets)
    extra[vin_net] = extra[vin_net] + [Node("CDBG98", "1", "", "passive")]
    extra["DGND"] = extra["DGND"] + [Node("CDBG98", "2", "", "passive")]
    msg = _assert_fails(extra, good_values, "NOTHING between L1 and +Vin", f"a capacitor added on {vin_net}")
    results.append(f"Capacitor added between L1 and +Vin: caught -- {msg}")

    # (11) Filter value drift: C2 fitted as an ordinary 220pF -- the value survives, the
    # 2 kV rating that lets it sit across a 1500 VDC barrier does not.
    derated = dict(good_values)
    derated[c2] = "220pF"
    msg = _assert_fails(good_nets, derated, f"{ISO5V_FILTER_C2_VALUE!r}", f"{c2} value drift {ISO5V_FILTER_C2_VALUE}->220pF")
    results.append(f"Input filter C2 loses its 2 kV rating ({c2}): caught -- {msg}")

    # (12) Risk 5b: the stim LED back to rev A's wiring -- sunk by its buffer pair, its
    # resistor on +5V -- so it is lit at idle and losing +5V or J3 reads as a trigger.
    pkg = next(n.ref for n in good_nets[STIM_TRIG_VO_NET] if n.pintype == "open_collector")
    anode_pin, cathode_pin, _vo = ACSL6420_DIR_1TO2[2]
    reva = copy.deepcopy(good_nets)
    cath = next(n for n in reva["DGND"] if n.ref == pkg and n.pin == cathode_pin)
    reva["DGND"] = [n for n in reva["DGND"] if n != cath]
    reva[STIM_TRIG_CHANNEL[0]] = reva[STIM_TRIG_CHANNEL[0]] + [cath]
    r_led = _find_bridging_resistor(good_nets, STIM_TRIG_CHANNEL[0], _node_net(good_nets, pkg, anode_pin))
    r_node = next(n for n in reva[STIM_TRIG_CHANNEL[0]] if n.ref == r_led)
    reva[STIM_TRIG_CHANNEL[0]] = [n for n in reva[STIM_TRIG_CHANNEL[0]] if n != r_node]
    reva["+5V"] = reva["+5V"] + [r_node]
    msg = _assert_fails(reva, good_values, "not DGND", "the stim LED sunk again (rev A wiring)")
    results.append(f"Stim LED back to rev A's sunk wiring (LED off = trigger): caught -- {msg}")

    # (13) Risk 5b: U75 fitted as the non-inverting '541 it replaced.
    inv = next(n.ref for n in good_nets[STIM_TRIG_VO_NET] if n.pintype == "input")
    msg = _assert_fails(good_nets, good_values | {inv: "SN74AHCT541PW"}, f"not an {STIM_INVERTER_VALUE}",
                        f"{inv} fitted as an SN74AHCT541PW")
    results.append(f"Stim inverter {inv} fitted as a non-inverting SN74AHCT541PW: caught -- {msg}")

    # (14) Risk 5b: VO2 straight onto the BNC's driver net, the inverter bypassed.
    bypass = copy.deepcopy(good_nets)
    vo_node = next(n for n in bypass[STIM_TRIG_VO_NET] if n.pintype == "open_collector")
    bypass[STIM_TRIG_VO_NET] = [n for n in bypass[STIM_TRIG_VO_NET] if n != vo_node]
    bypass[STIM_TRIG_CHANNEL[1]] = bypass[STIM_TRIG_CHANNEL[1]] + [vo_node]
    msg = _assert_fails(bypass, good_values, "expected", "VO2 moved onto STIM_TRIG_INTAN (inverter bypassed)")
    results.append(f"Stim VO2 wired straight to the BNC net, inverter bypassed: caught -- {msg}")

    # (15) Risk 5b: the stim trigger's pull-down removed.
    gnd_refs = {n.ref for n in good_nets["INTAN_GND"]}
    pd = next(n.ref for n in good_nets[STIM_TRIG_CHANNEL[1]] if n.ref.startswith("R") and n.ref in gnd_refs)
    no_pd = {k: [n for n in v if n.ref != pd] for k, v in good_nets.items()}
    msg = _assert_fails(no_pd, good_values, "pull-down to INTAN_GND", f"{pd} removed")
    results.append(f"Stim trigger pull-down {pd} removed (floats with ISO_5V off): caught -- {msg}")

    return results


def self_test_collision(good_sch_text: str) -> str:
    matches = list(_GLOBAL_LABEL_RE.finditer(good_sch_text))
    check(len(matches) > 20, "self-test setup failed: too few global labels found to corrupt")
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
        check("DISTINCT global-label net name" in str(e), f"self-test 'coordinate collision reintroduced': wrong failure message: {e}")
        return str(e)
    raise CheckFailure("self-test 'coordinate collision reintroduced' did NOT raise -- _check_no_coordinate_collisions() is passing vacuously")


# self_test_row_pitch() itself is imported from check_row_pitch_guard.py (see imports
# above) -- called against opto-intan.kicad_sch's own real rendered text in main() below.


# ---------------------------------------------------------------------------
# Instance-path ancestor-chain check.
# ---------------------------------------------------------------------------


def verify_instance_paths(opto_sch_text: str, breakout_sch_text: str) -> str:
    breakout_root_uuid = find_root_uuid(breakout_sch_text)
    own_root_uuid = find_root_uuid(opto_sch_text)
    check(own_root_uuid != breakout_root_uuid, f"opto-intan.kicad_sch's own file-identity uuid ({own_root_uuid}) collides with breakout.kicad_sch's root uuid ({breakout_root_uuid}) -- regenerate")
    expected_prefix = find_sheet_instance_path(breakout_sch_text, breakout_root_uuid, OPTO_INTAN_SHEETFILE)

    paths = find_all_instance_paths(opto_sch_text)
    check(
        len(paths) >= 24,
        f"only found {len(paths)} (instances (path ...)) entries in opto-intan.kicad_sch -- "
        f"expected >=24 (rev B, 2026-12-07: 31 instance paths -- U64, its 8 channel "
        f"resistors, 2 bypass caps and a BNC body left with rev A, while the TMR input "
        f"filter, U75 and the series resistors arrived after the original count. The floor "
        f"sits below the real count so a small edit needs no lockstep bump)",
    )
    bad = [p for p in paths if p != expected_prefix]
    check(not bad, f"{len(bad)}/{len(paths)} component instance paths in opto-intan.kicad_sch do not resolve to the real ancestor chain ({expected_prefix!r}) -- e.g. found {bad[:3]!r}")
    return f"All {len(paths)} component instance paths in opto-intan.kicad_sch resolve to the real ancestor chain {expected_prefix!r}."


def _assert_instance_paths_fail(opto_text: str, breakout_text: str, expect_substring: str, label: str) -> str:
    try:
        verify_instance_paths(opto_text, breakout_text)
    except CheckFailure as e:
        check(expect_substring in str(e), f"self-test {label!r}: wrong complaint: {e}")
        return str(e)
    raise CheckFailure(f"self-test {label!r}: verify_instance_paths() did NOT raise")


def self_test_instance_paths(good_opto_text: str, good_breakout_text: str) -> list[str]:
    own_root_uuid = find_root_uuid(good_opto_text)
    breakout_root_uuid = find_root_uuid(good_breakout_text)
    real_prefix = find_sheet_instance_path(good_breakout_text, breakout_root_uuid, OPTO_INTAN_SHEETFILE)
    corrupted = good_opto_text.replace(f'(path "{real_prefix}"', f'(path "/{own_root_uuid}"', 1)
    check(corrupted != good_opto_text, "self-test setup failed: no occurrence of the expected ancestor path found to corrupt")
    msg = _assert_instance_paths_fail(corrupted, good_breakout_text, "do not resolve to the real ancestor chain", "one component's instance path reverted to self-referential")
    return [f"Self-referential instance path reintroduced: caught -- {msg}"]


def main() -> int:
    net_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NET_PATH
    if not net_path.exists():
        print(f"error: {net_path} does not exist. Regenerate with:")
        print("  kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net hardware/breakout/breakout.kicad_sch")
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

    if not DEFAULT_BREAKOUT_SCH.exists() or not DEFAULT_OPTO_INTAN_SCH.exists():
        print(f"error: {DEFAULT_BREAKOUT_SCH} and/or {DEFAULT_OPTO_INTAN_SCH} do not exist")
        return 1
    breakout_sch_text = DEFAULT_BREAKOUT_SCH.read_text()
    opto_sch_text = DEFAULT_OPTO_INTAN_SCH.read_text()

    try:
        collision_summary = _check_no_coordinate_collisions(opto_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {collision_summary}")

    try:
        collision_self_test_msg = self_test_collision(opto_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: coordinate collision reintroduced: caught -- {collision_self_test_msg}")

    try:
        row_pitch_summary = check_row_pitch_exceeds_2pin_span(opto_sch_text, "opto-intan.kicad_sch")
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {row_pitch_summary}")

    try:
        row_pitch_self_test_msg = self_test_row_pitch(opto_sch_text, "opto-intan.kicad_sch", min_instances=10)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: row-pitch collision reintroduced: caught -- {row_pitch_self_test_msg}")

    try:
        path_summary = verify_instance_paths(opto_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {path_summary}")

    try:
        path_self_test_results = self_test_instance_paths(opto_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in path_self_test_results:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
