"""Parse hardware/breakout's exported netlist (and, for the two checks the exported netlist
provably cannot answer -- coordinate collisions and the instance-path ancestor chain -- the
raw .kicad_sch source) and verify control-usb-i2c.kicad_sch's contract nets and topology are
electrically correct -- not just that ERC was silent. Same reasoning every prior checker in
this project gives, restated because it is why THIS file exists too: this is the LAST
schematic-capture sheet, and task-12-brief.md's own non-negotiable #5 ("verify every pin map
against the real datasheet... never hedge") applies here exactly as it did to every sheet
before it.

THE CENTRAL RISKS this file exists to catch, named explicitly by this task's own brief and
by this project's own recurring defect history:

  REV B (2026-12-07, docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md §3.2 and
  §4a item 9) removed the mux bank and with it both MCP23017 expanders. Rev A's risks 1-3
  (the 32 MUX{n}_A{bit} lines walked to the right GPIO, two distinct decoded expander
  addresses, no ambiguous address bit) are replaced by the rev-B facts:

  1. No MCP23017 remains, and no MUX{n}_A{bit} net exists anywhere on the board -- a
     leftover label would be a dangling net with nothing to drive it.
  2. The MCP4728's ~LDAC is tied to AGND, as in rev A, so a Fast Write updates the
     outputs at once (DS22187E Table 5-1 Note 1, p.34) with no firmware step. Rev B
     briefly moved it to the MCP2221A's GP0 to re-address the DAC; that needs ~LDAC to
     fall during the 8th clock of an I2C byte (Section 5.4.4, p.33), which a USB-HID GPIO
     command cannot time. A second DAC is ordered with factory-set address bits instead
     (Section 5.3, p.30; Product Identification System, p.65).
  3. The MCP2221A's GP0 (pin 2, DS20005565C Table 1-1, p.3) is unconnected again, and no
     DAC_LDAC net exists: nothing can drive ~LDAC against the ground tie.
  4. Every I2C bus pull-up (2 of them: SDA, SCL) must land on +3V3 and NEVER +5V -- this
     sheet's own bus runs every device at 3.3V specifically to keep logic levels consistent
     (see gen_breakout_control_usb_i2c.py's own module docstring, MCP2221A POWER MODE); a
     +5V pull-up here would push an out-of-spec high onto every 3.3V-VDD device's own SDA/
     SCL input, the same class of hazard comparators.kicad_sch's own +3V3-not-+5V pull-up
     rule already guards against for a different net family.
  5. The MCP2221A's own VDD and VUSB must BOTH land on +3V3 and NEVER +5V (module docstring,
     MCP2221A POWER MODE) -- a silent drift to USB_VBUS_PI or +5V would push this bus's own
     master onto a mismatched logic-level domain from every other device on it.
  6. USB_DP_PI/USB_DM_PI must reach the MCP2221A's own real D+/D- pins (not merely be
     labelled) -- confirming this sheet actually "drives those nets" (task-12-brief.md's
     own Part A instruction), for the two USB signal pins this sheet DOES consume.
  7. No same-column real 2-pin part may have its own pin-to-pin reach overlap another's --
     the GENERAL form of this project's own recurring row-pitch-vs-2-pin-span defect class
     (CH_ROW_DY's own account in gen_breakout_opto_ni.py), checked structurally via the
     shared check_row_pitch_guard.py guard.

`verify()` below re-derives the full channel/address/pin contract independently of
gen_breakout_control_usb_i2c.py's own choices -- same "a checker that trusted the generator
would only be checking the generator against itself" discipline every prior checker in this
project already follows.

Regenerate the netlist this reads via:
    kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net \\
        hardware/breakout/breakout.kicad_sch

Usage:
    python3 hardware/gen/check_breakout_control_usb_i2c_netlist.py [path/to/breakout.net]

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
DEFAULT_CONTROL_SCH = DEFAULT_BREAKOUT_SCH.parent / "sheets" / "control-usb-i2c.kicad_sch"
CONTROL_SHEETFILE = "sheets/control-usb-i2c.kicad_sch"  # exactly as breakout.kicad_sch's own
# Sheetfile property spells it -- must match gen_breakout_control_usb_i2c.py's own constant.

# ---------------------------------------------------------------------------
# Contract constants -- redefined here from this task's own brief and the real Microchip
# datasheets, NEVER imported from the generator (same independence discipline every checker
# in this project already follows for its own contract nets/pin tables).
# ---------------------------------------------------------------------------
MCP2221A_VALUE = "MCP2221A"

MCP2221A_PIN_VDD = "1"
MCP2221A_PIN_VSS = "14"
MCP2221A_PIN_SDA = "9"
MCP2221A_PIN_SCL = "10"
MCP2221A_PIN_VUSB = "11"
MCP2221A_PIN_DM = "12"
MCP2221A_PIN_DP = "13"

MCP2221A_PIN_GP0 = "2"   # DS20005565C Table 1-1, p.3 (SOIC column)
MCP4728_PIN_LDAC = "4"   # DS22187E p.2, "Package Type" (10-lead MSOP)
LDAC_NET = "AGND"
REMOVED_LDAC_NET = "DAC_LDAC"

PULLUP_OHMS = "2.2k"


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


# Rev B three-sided Task 5 (ruling 160 (e)): a second MCP2221A on booth-fiber read the Juicer's
# status line on its URx, recognised by its URx on JUICER_STATUS. Task 5b item 1 (2026-12-19)
# removed it (the line goes to the CM5's GPIO19 through U7); the exemption stays so that a
# status adapter put back is not mistaken for this sheet's bridge, and test_booth_fiber.py
# refuses an MCP2221A on JUICER_STATUS.
STATUS_UART_NET = "JUICER_STATUS"
MCP2221A_PIN_URX = "5"


def _bridge_ref(values: dict[str, str], nets: dict[str, list[Node]]) -> str:
    status = {n.ref for n in nets.get(STATUS_UART_NET, []) if n.pin == MCP2221A_PIN_URX}
    refs = sorted(r for r, v in values.items() if v == MCP2221A_VALUE and r not in status)
    check(len(refs) == 1, f"expected exactly 1 {MCP2221A_VALUE!r} instance besides the status adapter "
                          f"{sorted(status)}, found {len(refs)}: {refs}")
    return refs[0]


def _mcp4728_ref(values: dict[str, str]) -> str:
    refs = [r for r, v in values.items() if v.startswith("MCP4728")]
    check(len(refs) == 1, f"expected exactly 1 MCP4728 instance, found {len(refs)}: {refs}")
    return refs[0]


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def _check_no_expanders(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Rev B fact 1: the mux bank and its two expanders are gone, and so are their nets."""
    expanders = sorted(r for r, v in values.items() if v.startswith("MCP23017"))
    check(not expanders, f"MCP23017 instance(s) {expanders} remain -- rev B removed the mux bank they addressed")
    mux_nets = sorted(n for n in nets if re.fullmatch(r"MUX\d+_A\d", n))
    check(not mux_nets, f"mux address net(s) {mux_nets[:6]} remain with no mux to address")
    return "No MCP23017 and no MUX{n}_A{bit} net anywhere on the board (rev B removed the mux bank)."


def _check_ldac_tied_low(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Rev B facts 2-3: ~LDAC on AGND and only there; GP0 on no net; no DAC_LDAC net."""
    bridge, dac = _bridge_ref(values, nets), _mcp4728_ref(values)
    on = sorted(k for k, nl in nets.items() if any(n.ref == dac and n.pin == MCP4728_PIN_LDAC for n in nl))
    check(on == [LDAC_NET], f"{dac} pin {MCP4728_PIN_LDAC} (~LDAC) is on {on}, expected only {LDAC_NET} "
                            f"-- off the tie, a Fast Write leaves the outputs unchanged (DS22187E Table 5-1 Note 1)")
    # Rev B three-sided Task 4 reuses the name for the booth-fiber MCU's LDAC to the two
    # DAC81404s, so the net may exist; neither the MCP4728 nor the bridge may be on it.
    stray = sorted({n.ref for n in nets.get(REMOVED_LDAC_NET, [])} & {dac, bridge})
    check(not stray, f"{REMOVED_LDAC_NET} still reaches {stray}: {nets.get(REMOVED_LDAC_NET)}")
    gp0 = sorted(k for k, nl in nets.items() if any(n.ref == bridge and n.pin == MCP2221A_PIN_GP0 for n in nl)
                 and not k.startswith("unconnected-"))
    check(not gp0, f"{bridge} pin {MCP2221A_PIN_GP0} (GP0) is on {gp0} -- it has no job on this board")
    return (f"{dac} ~LDAC (pin {MCP4728_PIN_LDAC}) tied to {LDAC_NET} and nothing else; {bridge} GP0 "
            f"(pin {MCP2221A_PIN_GP0}) unconnected; neither on {REMOVED_LDAC_NET}.")


def _check_bridge_pins(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """MCP2221A: SDA/SCL on the I2C bus, D+/D- on the USB header's own contract nets,
    VDD/VUSB on +3V3 and NEVER +5V, VSS on DGND (module docstring, risks 4/5/6)."""
    ref = _bridge_ref(values, nets)
    checks = [
        ("I2C_SDA", MCP2221A_PIN_SDA), ("I2C_SCL", MCP2221A_PIN_SCL),
        ("USB_DP_PI", MCP2221A_PIN_DP), ("USB_DM_PI", MCP2221A_PIN_DM),
        ("+3V3", MCP2221A_PIN_VDD), ("+3V3", MCP2221A_PIN_VUSB),
        ("DGND", MCP2221A_PIN_VSS),
    ]
    for net, pin in checks:
        check(net in nets, f"missing net: {net!r}")
        check(
            any(n.ref == ref and n.pin == pin for n in nets[net]),
            f"{ref} pin {pin} not found on {net!r} -- expected connection missing",
        )
    on_5v = [n for n in nets.get("+5V", []) if n.ref == ref]
    check(
        not on_5v,
        f"{ref} (MCP2221A) has a pin on +5V ({on_5v}) -- this bus is deliberately run at "
        f"+3V3 for logic-level consistency across every device (module docstring, MCP2221A "
        f"POWER MODE); a +5V-referenced bridge would violate that by construction",
    )
    on_vbus = [n for n in nets.get("USB_VBUS_PI", []) if n.ref == ref]
    check(
        not on_vbus,
        f"{ref} (MCP2221A) unexpectedly has a pin on USB_VBUS_PI ({on_vbus}) -- this "
        f"design deliberately runs 3.3V self-powered and does not consume VBUS (module "
        f"docstring, MCP2221A POWER MODE)",
    )
    return (
        f"{ref} (MCP2221A): SDA/SCL on the I2C bus, D+/D- on USB_DP_PI/USB_DM_PI, VDD "
        f"and VUSB both on +3V3 (never +5V), VSS on DGND, and no pin on USB_VBUS_PI "
        f"(deliberately unconnected)."
    )


def _check_pullups(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    """Both I2C bus pull-ups (SDA, SCL) bridge +3V3<->their own net at 2.2k, and NEITHER
    has any pin on +5V (module docstring, risk 4 -- the destroy-hardware-adjacent class of
    hazard for a 3.3V-VDD bus)."""
    check("+3V3" in nets, "missing net: '+3V3'")
    for net in ("I2C_SDA", "I2C_SCL"):
        r_ref = _find_bridging_resistor(nets, "+3V3", net)
        check(values.get(r_ref) == PULLUP_OHMS, f"{r_ref} ({net}'s own pull-up): expected Value {PULLUP_OHMS!r}, found {values.get(r_ref)!r}")
        on_5v = [n for n in nets.get("+5V", []) if n.ref == r_ref]
        check(not on_5v, f"{r_ref} ({net}'s own pull-up) also has a pin on +5V ({on_5v}) -- I2C bus pull-ups MUST go to +3V3, NEVER +5V")
    return f"Both I2C bus pull-ups (I2C_SDA, I2C_SCL) confirmed at {PULLUP_OHMS!r}, bridging +3V3, neither on +5V."


_GLOBAL_LABEL_RE = re.compile(r'\(global_label "([^"]+)"\s*\(shape \w+\)\s*\(at ([\-0-9.]+) ([\-0-9.]+)')


def _check_no_coordinate_collisions(sch_text: str) -> str:
    """Scans control-usb-i2c.kicad_sch's OWN raw rendered text for every global_label's
    real (x, y) and asserts no two DIFFERENT net names ever share one -- this project has
    hit exactly this defect class before (analog-frontend.kicad_sch's own
    task-10a-report.md; gen_breakout_opto_ni.py's own CH_ROW_DY account)."""
    coords: dict[tuple[float, float], set[str]] = {}
    for m in _GLOBAL_LABEL_RE.finditer(sch_text):
        name, x, y = m.group(1), round(float(m.group(2)), 3), round(float(m.group(3)), 3)
        coords.setdefault((x, y), set()).add(name)
    # Rev B (2026-12-07): 16 distinct label positions once the two MCP23017s left (rev A
    # had well over 30). Floor kept below the real count.
    check(len(coords) > 12, f"suspiciously few distinct label coordinates found ({len(coords)}) -- is this really control-usb-i2c.kicad_sch's own rendered text?")
    collisions = {k: v for k, v in coords.items() if len(v) > 1}
    check(
        not collisions,
        f"{len(collisions)} coordinate(s) in control-usb-i2c.kicad_sch carry more than one "
        f"DISTINCT global-label net name -- a real electrical short: {list(collisions.items())[:5]}",
    )
    return f"No coordinate collisions: all {len(coords)} distinct global-label positions in control-usb-i2c.kicad_sch carry exactly one net name each."


def self_test_collision(good_sch_text: str) -> str:
    matches = list(_GLOBAL_LABEL_RE.finditer(good_sch_text))
    check(len(matches) > 12, "self-test setup failed: too few global labels found to corrupt")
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


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------


def verify(nets: dict[str, list[Node]], values: dict[str, str]) -> list[str]:
    summary = []
    summary.append(_check_no_expanders(nets, values))
    summary.append(_check_ldac_tied_low(nets, values))
    summary.append(_check_bridge_pins(nets, values))
    summary.append(_check_pullups(nets, values))

    for rail in ("+3V3", "DGND", "I2C_SDA", "I2C_SCL"):
        check(rail in nets, f"missing rail/bus net: {rail!r}")
        check(len(nets[rail]) >= 3, f"{rail}: suspiciously small population ({len(nets[rail])} nodes)")
    summary.append("Rails/bus nets (+3V3/DGND/I2C_SDA/I2C_SCL) present with substantial populations.")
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
    # (1) Rev A's expander put back (one MCP23017 on the bus).
    readded = dict(good_values) | {"UX99": "MCP23017-E/SO"}
    msg = _assert_fails(good_nets, readded, "MCP23017 instance(s)", "an MCP23017 put back")
    results.append(f"MCP23017 put back: caught -- {msg}")

    # (1b) Rev B three-sided Task 5: the status adapter is recognised by its URx on
    # JUICER_STATUS, and only it. A third MCP2221A, not on that net, is still refused.
    third = dict(good_values) | {"UX98": MCP2221A_VALUE}
    msg = _assert_fails(good_nets, third, "besides the status adapter", "a third MCP2221A")
    results.append(f"A third MCP2221A off the status line: caught -- {msg}")

    # (2) A leftover mux address label with nothing on it but the old expander pin.
    dangling = copy.deepcopy(good_nets)
    dangling["MUX1_A0"] = [Node("UX99", "21", "GPA0", "bidirectional")]
    msg = _assert_fails(dangling, good_values, "mux address net(s)", "a MUX1_A0 net left behind")
    results.append(f"Leftover MUX1_A0 net: caught -- {msg}")

    # (3) ~LDAC moved off AGND onto a GP0-driven net (the reverted rev-B draft).
    dac, bridge = _mcp4728_ref(good_values), _bridge_ref(good_values, good_nets)
    moved = copy.deepcopy(good_nets)
    ldac = next(n for n in good_nets[LDAC_NET] if n.ref == dac and n.pin == MCP4728_PIN_LDAC)
    moved[LDAC_NET] = [n for n in moved[LDAC_NET] if n != ldac]
    moved[REMOVED_LDAC_NET] = [ldac, Node(bridge, MCP2221A_PIN_GP0, "GP0", "bidirectional")]
    msg = _assert_fails(moved, good_values, "(~LDAC) is on ['DAC_LDAC']", f"{dac} ~LDAC moved to GP0")
    results.append(f"~LDAC on a GP0-driven DAC_LDAC net: caught -- {msg}")

    # (3b) ~LDAC still on AGND, but GP0 also wired to it -- the GPIO driving the ground tie.
    shorted = copy.deepcopy(good_nets)
    shorted[LDAC_NET] = shorted[LDAC_NET] + [Node(bridge, MCP2221A_PIN_GP0, "GP0", "bidirectional")]
    msg = _assert_fails(shorted, good_values, "(GP0) is on ['AGND']", f"{bridge} GP0 on AGND")
    results.append(f"GP0 wired onto the AGND tie: caught -- {msg}")

    # (4) I2C pull-up value drift.
    drifted = dict(good_values)
    r_scl = _find_bridging_resistor(good_nets, "+3V3", "I2C_SCL")
    drifted[r_scl] = "4.7k"
    msg = _assert_fails(good_nets, drifted, "expected Value", f"{r_scl} (I2C_SCL's own pull-up) value drift 2.2k->4.7k")
    results.append(f"I2C pull-up value drift (2.2k -> 4.7k, I2C_SCL, {r_scl}): caught -- {msg}")

    # (5) THE destroy-hazard-adjacent negative control this sheet's own brief-derived
    # discipline explicitly asks for: an I2C pull-up ALSO wired to +5V (would push an
    # out-of-spec high onto every 3.3V-VDD device's own SDA/SCL input).
    also_5v = copy.deepcopy(good_nets)
    r_sda = _find_bridging_resistor(good_nets, "+3V3", "I2C_SDA")
    stray = next(n for n in good_nets["+3V3"] if n.ref == r_sda)
    also_5v.setdefault("+5V", []).append(stray)
    msg = _assert_fails(also_5v, good_values, "also has a pin on +5V", f"{r_sda} (I2C_SDA's own pull-up) also wired to +5V")
    results.append(f"I2C pull-up also wired to +5V (I2C_SDA, {r_sda}): caught -- {msg}")

    # (6) MCP2221A itself drifted onto +5V (simulating a bus-powered-mode regression).
    bridge_ref = _bridge_ref(good_values, good_nets)
    bridge_5v = copy.deepcopy(good_nets)
    bridge_vdd_node = next(n for n in good_nets["+3V3"] if n.ref == bridge_ref and n.pin == MCP2221A_PIN_VDD)
    bridge_5v.setdefault("+5V", []).append(bridge_vdd_node)
    msg = _assert_fails(bridge_5v, good_values, "has a pin on +5V", f"{bridge_ref} (MCP2221A) VDD also wired to +5V")
    results.append(f"MCP2221A drifted onto +5V (bus-powered-mode regression, {bridge_ref}): caught -- {msg}")

    return results


# ---------------------------------------------------------------------------
# Instance-path ancestor-chain check -- same mechanism/rationale as every other checker.
# ---------------------------------------------------------------------------


def verify_instance_paths(control_sch_text: str, breakout_sch_text: str) -> str:
    breakout_root_uuid = find_root_uuid(breakout_sch_text)
    own_root_uuid = find_root_uuid(control_sch_text)
    check(own_root_uuid != breakout_root_uuid, f"control-usb-i2c.kicad_sch's own file-identity uuid ({own_root_uuid}) collides with breakout.kicad_sch's root uuid ({breakout_root_uuid}) -- regenerate")
    expected_prefix = find_sheet_instance_path(breakout_sch_text, breakout_root_uuid, CONTROL_SHEETFILE)

    paths = find_all_instance_paths(control_sch_text)
    check(
        len(paths) >= 4,
        f"only found {len(paths)} (instances (path ...)) entries in control-usb-i2c.kicad_sch "
        f"-- expected >=4 (rev B, 2026-12-07: 5 placed instances -- 1 MCP2221A + 2 I2C "
        f"pull-up resistors + 2 decoupling caps; rev A also had 2 MCP23017s and their 2 "
        f"caps. The floor sits below the real count so a small edit needs no lockstep bump)",
    )
    bad = [p for p in paths if p != expected_prefix]
    check(not bad, f"{len(bad)}/{len(paths)} component instance paths in control-usb-i2c.kicad_sch do not resolve to the real ancestor chain ({expected_prefix!r}) -- e.g. found {bad[:3]!r}")
    return f"All {len(paths)} component instance paths in control-usb-i2c.kicad_sch resolve to the real ancestor chain {expected_prefix!r}."


def _assert_instance_paths_fail(control_text: str, breakout_text: str, expect_substring: str, label: str) -> str:
    try:
        verify_instance_paths(control_text, breakout_text)
    except CheckFailure as e:
        check(expect_substring in str(e), f"self-test {label!r}: wrong complaint: {e}")
        return str(e)
    raise CheckFailure(f"self-test {label!r}: verify_instance_paths() did NOT raise")


def self_test_instance_paths(good_control_text: str, good_breakout_text: str) -> list[str]:
    own_root_uuid = find_root_uuid(good_control_text)
    breakout_root_uuid = find_root_uuid(good_breakout_text)
    real_prefix = find_sheet_instance_path(good_breakout_text, breakout_root_uuid, CONTROL_SHEETFILE)
    corrupted = good_control_text.replace(f'(path "{real_prefix}"', f'(path "/{own_root_uuid}"', 1)
    check(corrupted != good_control_text, "self-test setup failed: no occurrence of the expected ancestor path found to corrupt")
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

    if not DEFAULT_BREAKOUT_SCH.exists() or not DEFAULT_CONTROL_SCH.exists():
        print(f"error: {DEFAULT_BREAKOUT_SCH} and/or {DEFAULT_CONTROL_SCH} do not exist")
        return 1
    breakout_sch_text = DEFAULT_BREAKOUT_SCH.read_text()
    control_sch_text = DEFAULT_CONTROL_SCH.read_text()

    try:
        collision_summary = _check_no_coordinate_collisions(control_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {collision_summary}")

    try:
        collision_self_test_msg = self_test_collision(control_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: coordinate collision reintroduced: caught -- {collision_self_test_msg}")

    try:
        row_pitch_summary = check_row_pitch_exceeds_2pin_span(control_sch_text, "control-usb-i2c.kicad_sch")
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {row_pitch_summary}")

    try:
        row_pitch_self_test_msg = self_test_row_pitch(control_sch_text, "control-usb-i2c.kicad_sch", min_instances=3)  # rev B: 5 instances
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print(f"SELF-TEST PASS: row-pitch collision reintroduced: caught -- {row_pitch_self_test_msg}")

    try:
        path_summary = verify_instance_paths(control_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"FAIL: {e}")
        return 1
    print(f"PASS: {path_summary}")

    try:
        path_self_test_results = self_test_instance_paths(control_sch_text, breakout_sch_text)
    except CheckFailure as e:
        print(f"SELF-TEST FAIL: {e}")
        return 1
    print("SELF-TEST PASS (negative controls fired as expected):")
    for line in path_self_test_results:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
