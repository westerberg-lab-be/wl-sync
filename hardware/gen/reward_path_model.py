"""A behavioural model of the reward path (rev B three-sided Tasks 5g to 5j), for
tests/hardware/test_reward_path.py: the manual button, the 1 to 8 dose sequence and the lockout.

WHAT IT SIMULATES. `CIRCUIT` is the board's netlist, by pin (rulings 192, 193 and 199: the dose sequencer, the changeover
button and its remote, two lit timers, the dark timer, two lockouts, the alarm resistors, and the stop: a counter that ends a press's own pulses after eight).
`CIRCUIT_5I` is the one before that stop (f2b5e9d), its failing control. `CIRCUIT_5G` is the one before Task 5h
(c694e47), kept as the failing control and as the table that CIRCUIT is written against. The simulator is built from either:
each part is instantiated from its pins, so a test's control is a rewired pin or a changed value,
not a different program. test_reward_path.py's test_board_is_the_model holds the committed contract
and this netlist equal, pin by pin and value by value. `TODAY`
is the board at ec4897e, for the controls.

TRIGGER RULES, from the datasheets (all in the prefab folder; sha256 in task-5g-report.md):
- 74HCT123 (Nexperia 74HC_HCT123 Rev. 10, Table 3 p.4): the one-shot fires when (A low AND B high AND
  RD high) becomes true by ANY of the three inputs, so also on A falling and on RD rising. RD low
  ends the pulse. It is retriggerable. K is typical only; k_bounds [0.30, 0.60] as [sentinel_gate].
- SN74HC74 (TI SCLS094F p.4-7): D is taken on CLK rising; CLR low overrides CLK. D moving inside
  set-up (25 ns), or CLR released within 6 ns before CLK, gives a random Q.
- SN74HC193 (TI SCLS122D p.2, p.3): counts when UP AND DOWN rises, so not at all while either is held
  low; LOAD low is asynchronous, transparent and overrides the clock, and CLR high overrides LOAD.
- CD4541B (TI SCHS085E p.1-4): single-transition mode. MASTER RESET high clears the counter and
  stops the oscillator; the output moves 2^(N-1) counts after its release and stays. A reset under
  900 ns (25 C) is not guaranteed: taken as 2 us [engineering judgment], and one shorter than that
  either resets it or does nothing, at random. Period = K x RTC x CTC; the datasheet gives K = 2.3
  and no limits. [engineering judgment] 1.85 to 2.50: the oscillator's own equation at a threshold
  of 30 to 70 % of VDD (its VIL and VIH) gives 1.93 (the input clamping, RS = 2 RTC) to 2.36 (no
  clamping), widened for its delay. A bench item.
- SN74HC74 also: PRE low sets Q over CLR; PRE released while CLR is low leaves it cleared.
- SN74HCT14 (TI): VT+ 1.2 to 2.1 V, VT- 0.5 to 1.4 V over 4.5 to 5.5 V; +-1 uA into an input.
- RCs into a Schmitt input (`_drain`, `_follow`, `_rc_inverter`, `Contacts`) carry the node's voltage, so a short
  pulse moves it in part. Diodes (BAV70, BAT54S) are an OR or an AND with a delay; their drops are in the RCs.
- Gates: transport delays, so a hazard is passed on, never hidden.
Below 2.0 V on +5V the 74HC parts, and below 3.0 V the CD4541Bs, lose their state: on the way back
every flip-flop, counter and timer takes a random one.

THE ENABLE (ruling 160 (j), (m)) is integrated over each dip: C240 on RWD_EN_N, U102, U105 and U104,
each threshold and delay anywhere in its range. Its own faults are ENABLE_FAULTS. Existing test_booth_fiber.py
stays the proof of the enable alone; this one adds what the lockout's clear sees.

Time is in microseconds.
"""
from __future__ import annotations

import copy
import heapq
import itertools
import math
import random
import re
from collections import defaultdict

MS = 1000.0
INF = math.inf

# ---------------------------------------------------------------------------
# The circuit. type, value or None, {pin: net}. "nc" pins are left out.
# ---------------------------------------------------------------------------
CIRCUIT_5G: dict[str, tuple[str, dict[str, str]]] = {
    # on the board before Task 5g; the pins marked * changed then
    "U10": ("SN74AHCT541", {"5": "RWD_DLVR_TX",                       # * was RWD_DLVR
                            "15": "RWD_DLVR_FIB",
                            "6": "RWD_WIT_CLAMP", "14": "RWD_WIT_DARK"}),   # * was DGND, nc
    "U12": ("SN74HCT32", {"1": "RWD_CMD", "2": "RWD_BTN_PULSE", "3": "RWD_DLVR",
                          "4": "RWD_WIT_DARK", "5": "RWD_EN_BAD", "6": "SEQ_LIT_MR",       # *
                          "9": "RWD_BTN_PULSE", "10": "SEQ_RUN_N", "8": "SEQ_STEP_MR",     # *
                          "12": "SEQ_LIT_OK", "13": "SEQ_RUN", "11": "SEQ_D"}),            # *
    "U13": ("SN74HCT14", {"1": "RWD_BTN", "2": "RWD_BTN_DEB",
                          "3": "RWD_EN_OK", "4": "RWD_EN_BAD",        # *
                          "5": "SEQ_DONE", "6": "SEQ_DONE_N",         # *
                          "9": "SEQ_LIT_OK", "8": "SEQ_LIT_N",        # *
                          "11": "SEQ_LIT_RC", "10": "SEQ_LIT_DLY",    # *
                          "13": "DGND"}),
    "U69": ("74HCT123", {"1": "SEQ_DONE", "2": "SEQ_LIT_DLY", "3": "SEQ_RUN",   # * DGND, BTN_DEB, RD RC
                         "13": "SEQ_PULSE", "4": "SEQ_PULSE_N",                # * RWD_BTN_PULSE, nc
                         "14": "DGND", "15": "U69_RCEXT",
                         "9": "DGND", "10": "RWD_BTN_DEB", "11": "+5V",        # * unit B, spare until now
                         "12": "BGT_LOAD_N", "6": "DGND", "7": "BGT_RCEXT"}),
    "R191": ("R", {"1": "+5V", "2": "U69_RCEXT"}),
    "C149": ("C", {"1": "U69_RCEXT", "2": "DGND"}),                   # * 22 nF, was 1 uF; R191 953k (5i), was 442k
    "R24": ("R", {"1": "+5V", "2": "RWD_BTN"}),                       # * 49.9k, was 10k
    "C29": ("C", {"1": "RWD_BTN", "2": "DGND"}),
    "C292": ("C", {"1": "RWD_BTN", "2": "DGND"}),                     # new: C29's double, so one may open
    # new
    "U120": ("SN74HC74", {"1": "RWD_EN_OK", "2": "+5V", "3": "RWD_DLVR", "4": "+5V", "5": "RWD_LOCK_Q",
                          "13": "SEQ_CLR_N", "12": "SEQ_D", "11": "RWD_BTN_DEB", "10": "+5V",
                          "9": "SEQ_RUN", "8": "SEQ_RUN_N"}),
    "U121": ("SN74HC193", {"15": "DOSE_1", "1": "DOSE_2", "10": "DOSE_4", "9": "DGND",
                           "11": "SEQ_RUN", "5": "SEQ_LIT_OK", "4": "+5V", "14": "DGND",
                           "7": "SEQ_DONE"}),
    "U122": ("SN74HC08", {"1": "RWD_LOCK_Q", "2": "RWD_DLVR", "3": "RWD_DLVR_TX",
                          "4": "RWD_EN_OK", "5": "SEQ_STEP_N", "6": "SEQ_CLR_A",
                          "9": "SEQ_CLR_A", "10": "SEQ_DONE_N", "8": "SEQ_CLR_N",
                          "12": "SEQ_PULSE", "13": "BGT_LEFT", "11": "RWD_BTN_PULSE"}),
    # the second limit: N commands granted by the press edge alone, one spent by each pulse. QD is high
    # while any is left and feeds DOWN, so at zero the counter takes no more UP edges.
    "U125": ("SN74HC193", {"15": "DOSE_1", "1": "DOSE_2", "10": "DOSE_4", "9": "+5V",
                           "11": "BGT_LOAD_N", "5": "SEQ_PULSE_N", "4": "BGT_LEFT", "14": "RWD_EN_BAD",
                           "7": "BGT_LEFT"}),
    "R379": ("R", {"1": "+5V", "2": "BGT_RCEXT"}),
    "C291": ("C", {"1": "BGT_RCEXT", "2": "DGND"}),
    "U123": ("CD4541B", {"1": "LIT_RTC", "2": "LIT_CTC", "3": "LIT_RS", "5": "+5V", "6": "SEQ_LIT_MR",
                         "8": "SEQ_LIT_OK", "9": "DGND", "10": "DGND", "12": "DGND", "13": "DGND"}),
    "R369": ("R", {"1": "LIT_RTC", "2": "LIT_OSC"}),
    "R370": ("R", {"1": "LIT_RS", "2": "LIT_OSC"}),
    "C282": ("C", {"1": "LIT_CTC", "2": "LIT_OSC"}),
    "U124": ("CD4541B", {"1": "STEP_RTC", "2": "STEP_CTC", "3": "STEP_RS", "5": "+5V", "6": "SEQ_STEP_MR",
                         "8": "SEQ_STEP_N", "9": "+5V", "10": "DGND", "12": "DGND", "13": "DGND"}),
    "R371": ("R", {"1": "STEP_RTC", "2": "STEP_OSC"}),
    "R372": ("R", {"1": "STEP_RS", "2": "STEP_OSC"}),
    "C283": ("C", {"1": "STEP_CTC", "2": "STEP_OSC"}),
    "R373": ("R", {"1": "SEQ_LIT_N", "2": "SEQ_LIT_RC"}),
    "C284": ("C", {"1": "SEQ_LIT_RC", "2": "DGND"}),
    "SW2": ("DIAL", {"C": "DGND", "1": "DOSE_1", "2": "DOSE_2", "4": "DOSE_4"}),
    "R374": ("R", {"1": "+5V", "2": "DOSE_1"}),
    "R375": ("R", {"1": "+5V", "2": "DOSE_2"}),
    "R376": ("R", {"1": "+5V", "2": "DOSE_4"}),
    # the enable's clear: U102's spare section D (IN- already on the 2.048 V reference)
    "U102": ("LM339B_D", {"9": "RWD_EN_TAP", "8": "RWD_EN_REF", "14": "RWD_EN_OK"}),   # * was DGND, nc
    "R377": ("R", {"1": "+5V", "2": "RWD_EN_OK"}),
    "R378": ("R", {"1": "RWD_EN_N", "2": "RWD_EN_TAP"}),
    "R339": ("R", {"1": "RWD_EN_TAP", "2": "RWD_EN_ON"}),             # * 80.6k, was 100k from RWD_EN_N
    "R340": ("R", {"1": "RWD_EN_ON", "2": "DGND"}),
}
# ---------------------------------------------------------------------------
# Task 5h (ruling 193). Protection against single faults in the button's wiring, "ready" stuck on, the step
# timer dead and the lockout lost, as the changes to CIRCUIT_5G above. "Task 5h" and "5h" below mean this one.
# ---------------------------------------------------------------------------
def _moved(circuit: dict, moves: dict[tuple[str, str], str], drop: tuple = ()) -> dict:
    c = {r: (t, dict(p)) for r, (t, p) in circuit.items() if r not in drop}
    for (ref, pin), net in moves.items():
        c[ref][1][pin] = net
    return c


CIRCUIT_5I: dict[str, tuple[str, dict[str, str]]] = _moved(CIRCUIT_5G, {
    ("R24", "1"): "RWD_BTN", ("R24", "2"): "DGND",                    # a pull-down now
    ("C292", "1"): "RWD_BTN_COM",                                     # from C29's side to the common's
    ("U13", "1"): "BTN_NO_IN", ("U13", "2"): "BTN_NO_N", ("U13", "13"): "BTN_COM_IN", ("U13", "12"): "BTN_COM_N",
    ("U10", "5"): "RWD_DLVR_TX2",
    ("U69", "1"): "SEQ_HOLD", ("U69", "9"): "SEQ_RUN_DLY",
    ("U125", "14"): "BGT_CLR",
}) | {
    # The button. Panel and remote are each a changeover switch: common to its own pulled-up wire, NC to
    # ground, NO to RWD_BTN, which is pulled DOWN. Pressed, the common rises and takes RWD_BTN with it. So
    # RWD_BTN is high only through a common, and no short to ground anywhere can look like a press. That holds only
    # for a switch wired right: with NO and NC exchanged it rests as pressed. So J4's holes are NO, ground, common
    # (Contacts.J4_FITS), and the bring-up check holds each button down, twice (test_bring_up_check_of_each_button).
    "R380": ("R", {"1": "+5V", "2": "RWD_BTN_COM"}),
    "R381": ("R", {"1": "+5V", "2": "RWD_REM_COM"}),
    "C293": ("C", {"1": "RWD_REM_COM", "2": "DGND"}),
    "D61": ("BAV70", {"1": "RWD_BTN_COM", "2": "RWD_REM_COM", "3": "BTN_COM_OR"}),
    "R382": ("R", {"1": "BTN_COM_OR", "2": "DGND"}), "C297": ("C", {"1": "BTN_COM_OR", "2": "DGND"}),
    # 1k into U13, for a charged cable on J5 (test_lead_figures). No clamp: it would tie an outside jack to +5V
    "R401": ("R", {"1": "RWD_BTN", "2": "BTN_NO_IN"}), "R402": ("R", {"1": "BTN_COM_OR", "2": "BTN_COM_IN"}),
    # the latch: set with both high, cleared with both low, else it holds
    "U126": ("SN74HCT14", {"1": "BTN_NO_N", "2": "BTN_NO_B", "3": "BTN_COM_N", "4": "BTN_COM_B",
                           "5": "RWD_EN_N", "6": "EN_BAD2", "13": "EN_BAD2", "12": "EN_OK2",
                           "11": "LIT2_RC", "10": "LIT2", "9": "LIT2", "8": "LIT2_N"}),
    "U127": ("SN74HCT32", {"1": "BTN_NO_N", "2": "BTN_COM_N", "3": "BTN_SET_N",
                           "4": "BTN_NO_B", "5": "BTN_COM_B", "6": "BTN_RST_N",
                           "9": "SEQ_DONE", "10": "SEQ_WAIT", "8": "SEQ_HOLD",
                           "12": "RWD_EN_BAD", "13": "DARK_LONG", "11": "BGT_CLR"}),
    "U128": ("SN74HC74", {"4": "BTN_SET_N", "1": "BTN_RST_N", "2": "DGND", "3": "DGND", "5": "RWD_BTN_DEB",
                          "13": "LOCK2_CLR_N", "12": "+5V", "11": "RWD_DLVR", "10": "+5V", "9": "RWD_LOCK2_Q"}),
    # the second lit timer, of another kind on another copy of the witness: C295 is filled while it is dark and
    # drains through R386 while it is lit. A film capacitor, because X7R's and tantalum's spreads are too wide
    # (test_lit2_corners), and enough of it that the inverter's leakage does not matter
    "U72": ("SN74AHCT541", {"6": "RWD_WIT_CLAMP", "14": "WIT_DARK2"}),
    "R385": ("R", {"1": "WIT_DARK2", "2": "LIT2_CHG"}),
    "D58": ("BAV70", {"1": "LIT2_CHG", "2": "LIT2_CHG", "3": "LIT2_RC"}),
    "R386": ("R", {"1": "LIT2_RC", "2": "DGND"}),
    "C295": ("C", {"1": "LIT2_RC", "2": "DGND"}),
    # a pulse needs a sequence (SEQ_RUN_N low) and the second timer, besides what it needed before
    "D55": ("BAV70", {"1": "LIT2_N", "2": "SEQ_RUN_N", "3": "SEQ_WAIT"}),
    "R383": ("R", {"1": "SEQ_WAIT", "2": "DGND"}),
    # a press grants a budget only if no sequence was open: SEQ_RUN, delayed past the one-shot's own trigger
    "R384": ("R", {"1": "SEQ_RUN", "2": "SEQ_RUN_DLY"}),
    "C294": ("C", {"1": "SEQ_RUN_DLY", "2": "DGND"}),
    # no steady light for this long empties the budget
    "U129": ("CD4541B", {"1": "DARK_RTC", "2": "DARK_CTC", "3": "DARK_RS", "5": "+5V", "6": "LIT2",
                         "8": "DARK_LONG", "9": "DGND", "10": "DGND", "12": "DGND", "13": "DGND"}),
    "R387": ("R", {"1": "DARK_RTC", "2": "DARK_OSC"}),
    "R388": ("R", {"1": "DARK_RS", "2": "DARK_OSC"}),
    "C296": ("C", {"1": "DARK_CTC", "2": "DARK_OSC"}),
    # the second lockout: its clear is low if either view of the enable is, and it holds the light off
    "R390": ("R", {"1": "EN_OK2", "2": "LOCK2_CLR_N"}),
    "D57": ("BAT54S", {"1": "LOCK2_CLR_N", "3": "RWD_EN_OK"}),
    "R389": ("R", {"1": "RWD_DLVR_TX", "2": "RWD_DLVR_TX2"}),
    "D56": ("BAT54S", {"1": "RWD_DLVR_TX2", "3": "RWD_LOCK2_Q"}),
    # the alarm lines to the board MCU: resistors only
    "U78": ("RP2354A", {"40": "MCU_LIT", "41": "MCU_LIT2", "42": "MCU_SEQ", "43": "MCU_LOCK"}),
    "R391": ("R", {"1": "SEQ_LIT_OK", "2": "MCU_LIT"}), "R392": ("R", {"1": "MCU_LIT", "2": "DGND"}),
    "R393": ("R", {"1": "LIT2", "2": "MCU_LIT2"}), "R394": ("R", {"1": "MCU_LIT2", "2": "DGND"}),
    "R395": ("R", {"1": "SEQ_RUN", "2": "MCU_SEQ"}), "R396": ("R", {"1": "DARK_LONG", "2": "MCU_SEQ"}),
    "R397": ("R", {"1": "MCU_SEQ", "2": "DGND"}),
    "R398": ("R", {"1": "RWD_LOCK_Q", "2": "MCU_LOCK"}), "R399": ("R", {"1": "RWD_LOCK2_Q", "2": "MCU_LOCK"}),
    "R400": ("R", {"1": "MCU_LOCK", "2": "DGND"}),
}
# ---------------------------------------------------------------------------
# Task 5j (ruling 199): THE BOARD. The board's own stop, as the changes to CIRCUIT_5I above.
# ---------------------------------------------------------------------------
CIRCUIT: dict[str, tuple[str, dict[str, str]]] = _moved(CIRCUIT_5I, {("U12", "2"): "BTN_PULSE2"}) | {
    # the third dose counter. While no sequence is open it is loaded with 8. In one it counts down each pulse of our own
    # that reaches U12, on the node itself, and when the 8th has ended its borrow (pin 13) holds that node low through
    # D62. Its clock is the same node, so it stays there until the sequence ends
    "U130": ("SN74HC193", {"15": "DGND", "1": "DGND", "10": "DGND", "9": "+5V", "11": "SEQ_RUN", "5": "+5V",
                           "4": "BTN_PULSE2", "14": "DGND", "13": "MAX_LEFT"}),
    "R403": ("R", {"1": "RWD_BTN_PULSE", "2": "BTN_PULSE2"}),
    # C302 keeps the first pulse clear of LOAD's release (28 ns, SCLS122D p.6). Not larger: the node is a clock, and an
    # HC input takes no edge slower than 450 ns at 5.25 V (p.5)
    "C302": ("C", {"1": "BTN_PULSE2", "2": "DGND"}),
    "D62": ("BAT54S", {"1": "BTN_PULSE2", "3": "MAX_LEFT"}),
    "D63": ("BAT54S", {"1": "BTN_PULSE2", "3": "SEQ_RUN"}),           # no pulse outside a sequence
    # two more sources on the alarm lines, told from the others by their size
    "R404": ("R", {"1": "BGT_LEFT", "2": "MCU_LIT2"}), "R405": ("R", {"1": "MAX_LEFT", "2": "MCU_LIT"}),
}
# The one table of values: each passive's Value as the board writes it, and its tolerance; and the board's
# part for each model type. check_taskpc_digital_netlist.py and test_reward_path.py import both.
PASSIVES_5G = {
    "R191": ("442k", 0.01), "C149": ("22nF C0G", 0.05),
    "R24": ("49.9k", 0.01), "C29": ("1uF", 0.30), "C292": ("1uF", 0.30),   # X7R: 10 %, temperature, bias [engineering judgment]
    "R369": ("15.4k", 0.01), "R370": ("30.9k", 0.01), "C282": ("3.3nF C0G", 0.05),
    "R371": ("82.5k", 0.01), "R372": ("165k", 0.01), "C283": ("3.3nF C0G", 0.05),
    "R373": ("10k", 0.01), "C284": ("1nF C0G", 0.05),
    "R374": ("10k", 0.01), "R375": ("10k", 0.01), "R376": ("10k", 0.01), "R377": ("3.3k", 0.01),
    "R379": ("10k", 0.01), "C291": ("1nF C0G", 0.05),
    "R378": ("20.0k", 0.01), "R339": ("80.6k", 0.01), "R340": ("100k", 0.01),
}
PASSIVES = PASSIVES_5G | {
    "R24": ("30.9k", 0.01), "R380": ("2.2k", 0.01), "R381": ("2.2k", 0.01), "R382": ("30.9k", 0.01),
    # Task 5i (ruling 197): 442k until then. wl-juicer's fast pump counts a pulse only from 3.1 ms on
    "R191": ("953k", 0.01),
    "C293": ("1uF", 0.30), "C297": ("1uF", 0.30),
    "R401": ("1k", 0.01), "R402": ("1k", 0.01),
    "R383": ("10k", 0.01), "R384": ("10k", 0.01), "C294": ("1nF C0G", 0.05),
    "R385": ("1k", 0.01), "R386": ("97.6k", 0.01), "C295": ("2.2uF PET film", 0.10),    # 5 %, and 5 % for heat and age
    "R387": ("82.5k", 0.01), "R388": ("165k", 0.01), "C296": ("3.3nF C0G", 0.05),
    "R389": ("2.2k", 0.01), "R390": ("20.0k", 0.01),     # R390: RWD_EN_OK's open collector sinks it too
    # the alarm lines: under U78's 0.5 V limit with it off (RP2350 datasheet, Table 1680), and 4.7k is under erratum E9's 8.2k
    "R391": ("100k", 0.01), "R392": ("4.7k", 0.01), "R393": ("100k", 0.01), "R394": ("4.7k", 0.01),
    "R395": ("100k", 0.01), "R396": ("100k", 0.01), "R397": ("4.7k", 0.01),
    "R398": ("100k", 0.01), "R399": ("100k", 0.01), "R400": ("4.7k", 0.01),
    "R403": ("2.2k", 0.01), "C302": ("27pF C0G", 0.05), "R404": ("200k", 0.01), "R405": ("200k", 0.01),
}
BOARD_VALUE = {"SN74AHCT541": "SN74AHCT541PW", "SN74HCT32": "SN74HCT32D", "SN74HCT14": "SN74HCT14D",
               "74HCT123": "74HCT123D", "SN74HC74": "SN74HC74DR", "SN74HC193": "SN74HC193DR",
               "SN74HC08": "SN74HC08DR", "CD4541B": "CD4541BM96", "LM339B_D": "LM339BIDR",
               "BAV70": "BAV70", "BAT54S": "BAT54S", "RP2354A": "RP2354A"}


def value_of(text: str) -> float:
    """'3.3nF C0G' is 3.3e-9, '49.9k' is 49.9e3."""
    m = re.match(r"([\d.]+)\s*([munpkMR]?)F?\b", text)
    return float(m[1] + {"": "", "R": "", "k": "e3", "M": "e6", "m": "e-3", "u": "e-6", "n": "e-9", "p": "e-12"}[m[2]])


VALUES_5G = {ref: (value_of(text), tol) for ref, (text, tol) in PASSIVES_5G.items()}      # nominal, relative tolerance
VALUES = {ref: (value_of(text), tol) for ref, (text, tol) in PASSIVES.items()}


def values_for(circuit: dict) -> dict:
    """The passives' values that go with a circuit: 5h's button has U126 behind it."""
    return VALUES if "U126" in circuit else VALUES_5G

# The board at ec4897e: the button straight into the one-shot, RWD_DLVR straight to the transmitter.
TODAY = {
    "U10": ("SN74AHCT541", {"5": "RWD_DLVR", "15": "RWD_DLVR_FIB"}),
    "U12": ("SN74HCT32", {"1": "RWD_CMD", "2": "RWD_BTN_PULSE", "3": "RWD_DLVR"}),
    "U13": ("SN74HCT14", {"1": "RWD_BTN", "2": "RWD_BTN_DEB"}),
    "U69": ("74HCT123", {"1": "DGND", "2": "RWD_BTN_DEB", "3": "+5V", "13": "RWD_BTN_PULSE", "15": "U69_RCEXT"}),
    "R191": CIRCUIT_5G["R191"], "C149": CIRCUIT_5G["C149"], "R24": CIRCUIT_5G["R24"], "C29": CIRCUIT_5G["C29"],
}
TODAY_VALUES = {"R191": (442e3, 0.01), "C149": (1e-6, 0.10), "R24": (10e3, 0.01), "C29": (1e-6, 0.30)}

K_123 = (0.30, 0.60)            # [sentinel_gate] k_bounds
K_4541 = (1.85, 2.50)           # [engineering judgment], the module docstring
STAGE_4541 = {(0, 0): 13, (0, 1): 10, (1, 0): 8, (1, 1): 16}    # (A pin 12, B pin 13), SCHS085E p.2
MR_MIN_US = 2.0                 # 900 ns at 25 C, SCHS085E p.4; doubled for temperature [eng. judgment]
VTP_HCT14 = (1.2, 2.1)
VTM_HCT14 = (0.5, 1.4)

# gate delays, us (min, max): datasheet maxima at 4.5 V, -40..85 C, rounded up; the minima
# are [engineering judgment], a tenth of the maximum
D_GATE = (0.003, 0.040)         # HCT32 30 ns, HCT14 40 ns, HC08 25 ns, AHCT541 10 ns
C_OR = 20e-12                   # a gate, D55 and a track on R383: it falls to HCT's 0.8 V in 1.9 RC [engineering judgment]
C_CLAMP = 30e-12                # for each BAT54S on a node, it and a gate, after 2.2k or 20k; it rises to HC's 3.5 V in 1.2 RC [engineering judgment]
D_FF = (0.005, 0.050)           # HC74
D_123 = (0.007, 0.064)
D_193 = (0.007, 0.065)
D_4541 = (0.5, 18.0)            # clock to Q, 2^16; the reset's delay is not given, taken as the same
TSU_74, TREC_74 = 0.025, 0.006


# Commit c7c0f5e's sequencer: the lit-return count alone. The fault sweep's control.
def one_limit(circuit: dict) -> dict:
    c = rewire(circuit, {("U69", "13"): "RWD_BTN_PULSE", ("U122", "12"): "DGND", ("U122", "13"): "DGND"},
               drop=("U125", "R379", "C291"))
    for ref, pin in (("U122", "11"), *(("U69", p) for p in ("4", "6", "7", "9", "10", "11", "12"))):
        del c[ref][1][pin]
    return c


# Inputs by type, for the open-pin sweep. An open output is its net stuck (one driver each).
INPUTS = {"SN74AHCT541": ("5", "6"), "SN74HCT32": ("1", "2", "4", "5", "9", "10", "12", "13"),
          "SN74HCT14": ("1", "3", "5", "9", "11", "13"), "BAV70": ("1", "2"), "BAT54S": ("3",), "74HCT123": ("1", "2", "3", "9", "10", "11"),
          "SN74HC74": ("1", "2", "3", "4", "10", "11", "12", "13"),
          "SN74HC193": ("1", "4", "5", "9", "10", "11", "14", "15"),
          "SN74HC08": ("1", "2", "4", "5", "9", "10", "12", "13"), "CD4541B": ("5", "6", "9", "10", "12", "13")}
OUTPUTS = {"SN74AHCT541": ("14", "15"), "SN74HCT32": ("3", "6", "8", "11"), "SN74HCT14": ("2", "4", "6", "8", "10", "12"),
           "BAV70": ("3",), "BAT54S": ("1",),
           "74HCT123": ("4", "12", "13"), "SN74HC74": ("5", "8", "9"), "SN74HC193": ("7", "13"),
           "SN74HC08": ("3", "6", "8", "11"), "CD4541B": ("8",)}
HCT14_OUT = {"1": "2", "3": "4", "5": "6", "9": "8", "11": "10", "13": "12"}
DIODE_OPEN = {"BAV70": 0, "BAT54S": 1}         # a diode with its pin off stops pulling: an OR's reads low, an AND's high
CONFIG_PINS = {("CD4541B", p) for p in ("5", "9", "10", "12", "13")}        # read once: a fault from power-up only
# Analog nodes, by what a fault on any of their parts, pins or nets does: a time gone to an extreme, us.
# A lost CTC leaves the CD4541B's oscillator on its stray capacitance: 5 ms a timer [engineering judgment].
ANALOG_FAULTS = {
    "U69 pin 15 net, R191 or C149: pulse never ends": {"U69.A": INF},
    "U69 pin 15 net, R191 or C149: pulse 4 us": {"U69.A": 4.0},
    "U69 pin 7 net, R379 or C291: load never ends": {"U69.B": INF},
    "U69 pin 7 net, R379 or C291: load 0.05 us": {"U69.B": 0.05},
    "U123 oscillator (pins 1 to 3, R369, R370, C282): stopped": {"U123": INF},
    "U123 oscillator (pins 1 to 3, R369, R370, C282): fast": {"U123": 5000.0},
    "U124 oscillator (pins 1 to 3, R371, R372, C283): stopped": {"U124": INF},
    "U124 oscillator (pins 1 to 3, R371, R372, C283): fast": {"U124": 5000.0},
    "R24 open: the button never reads released": {"button": INF},
    "C29 or C292 open": {"C292": 1e-12},
    "C284 open: no delay after the count": {"C284": 1e-12},
}
ANALOG_FAULTS_5H = {k: v for k, v in ANALOG_FAULTS.items() if not k.startswith(("R24", "C29"))} | {
    "LIT2_RC never empties (R386 open)": {"LIT2_RC": INF},
    "LIT2_RC never fills (D58 or R385 open, C295 or the net shorted)": {"LIT2_RC": -INF},
    "C295 open: no second lit time": {"C295": 1e-12},
    "U129 oscillator (pins 1 to 3, R387, R388, C296): stopped": {"U129": INF},
    "U129 oscillator (pins 1 to 3, R387, R388, C296): fast": {"U129": 5000.0},
    "C294 open: no delay on SEQ_RUN": {"C294": 1e-12},
    "R384 open, or C294 shorted: SEQ_RUN_DLY stays low": {"SEQ_RUN_DLY": INF},
    "C29 open": {"C29": 1e-12}, "C292 open": {"C292": 1e-12}, "C293 open": {"C293": 1e-12}, "C297 open": {"C297": 1e-12},
}
# Faults of the button's two leads and of D61 behind them, as Contacts takes them: a broken wire, or two wires (or a
# wire and ground or +5V) shorted. Steady; test_lead_faults runs each one chattering, and with every way to fit the remote.
LEAD_FAULTS = {
    "panel NO wire broken": ("cut", "NO"), "panel common broken": ("cut", "COM"), "panel NC wire broken": ("cut", "NC"),
    "NO to ground": ("short", "A", "G"), "panel common to ground": ("short", "P", "G"),
    "NO to panel common": ("short", "A", "P"),
    "remote lead A broken": ("cut", "RA"), "remote lead B broken": ("cut", "RB"), "remote ground broken": ("cut", "RG"),
    "remote lead B to ground": ("short", "R", "G"), "remote leads A and B together": ("short", "A", "R"),
    "panel common to remote lead B": ("short", "P", "R"),
    "NO to +5V": ("short", "A", "V"), "panel common to +5V": ("short", "P", "V"), "remote lead B to +5V": ("short", "R", "V"),
    "D61 pin 1 open": ("cut", "DP"), "D61 pin 2 open": ("cut", "DR"),
}


# Faults ahead of both lockouts, in the enable that clears them, as Enable takes them. An output that fails is taken
# as open: it never pulls low. (RWD_EN_N held low, or an output that always does, stops the task's rewards.)
ENABLE_FAULTS = ("RWD_EN_N stuck high", "U102 dead: its outputs never pull low", "U105 dead: its output never pulls low",
                 "+5V trip never fires", "+5V_FIB trip never fires", "+3V3 trip never fires")


def mcu_upsets(circuit: dict, values: dict, pin: str, volts: float) -> list[str]:
    """The nets that an MCU pin held at `volts` pulls out of their logic level through its resistors. Each net's
    driver is taken as 500 ohm (a CD4541B; the 74HC parts are stiffer) [engineering judgment], and the
    other nets on the same pin as at whichever level helps the upset."""
    node = circuit["U78"][1][pin]
    out = []
    for ref, (t, p) in circuit.items():
        if t != "R" or node not in p.values() or "DGND" in p.values():
            continue
        net = next(n for n in p.values() if n != node)
        rs = values[ref][0]
        high, low = 5.0 - (5.0 - volts) * 500 / (500 + rs), volts * 500 / (500 + rs)
        if high < 4.2 or low > 0.4:                         # HC's VIH at 5.5 V is 3.85, HCT's VIL 0.8
            out.append(net)
    return out


def alarm_levels(circuit: dict, values: dict, high=(4.646, 5.10), low=(0.0, 0.1), leak_a: float = 1e-6) -> dict[str, list]:
    """{U78's pin: [(least, most) V, in rising order, for each sum its high sources can make]}: none, one, two where its
    sources weigh the same, and none, the 200k one, the 100k one, both where they do not (Task 5j). At every corner of the
    resistors, of a source's high and low, and of the pin's leakage (RP2350 datasheet: 1 uA). A high is +5V, 4.746 to 5.10 V
    ([external_supply_5v]), less 0.1 V at its least [engineering judgment: 50 uA from an HC part or a CD4541B]."""
    out = {}
    for pin, node in circuit["U78"][1].items():
        rs = [(next(n for n in p.values() if n != node), *values[ref]) for ref, (t, p) in circuit.items()
              if t == "R" and node in p.values()]
        ups = [(r, tol) for net, r, tol in rs if net != "DGND"]
        ((down, tol_d),) = [(r, tol) for net, r, tol in rs if net == "DGND"]
        levels = {}
        for state in itertools.product((0, 1), repeat=len(ups)):
            for signs in itertools.product((-1, 1), repeat=len(ups) + 1):
                gs = [1 / (r * (1 + s * tol)) for (r, tol), s in zip([*ups, (down, tol_d)], signs)]
                for hi, lo, leak in itertools.product(high, low, (-leak_a, leak_a)):
                    v = (sum(g * (hi if x else lo) for g, x in zip(gs, state)) + leak) / sum(gs)
                    levels.setdefault(sum(round(1e9 / r) for (r, _t), x in zip(ups, state) if x), []).append(max(0.0, v))
        out[pin] = [(min(v), max(v)) for _g, v in sorted(levels.items())]
    return out


def faults(circuit: dict) -> list[tuple]:
    """Every single fault: ("net", net, level), ("pin", "U1.2", level), ("part", name), ("package", ref,
    level: all its outputs), ("enable", name), and for 5h ("lead", name) and ("mcu", U78's pin, level it is held at).
    U13 pin 11 (and pin 1 on the first circuit, U126 pin 11 on 5h's) are RC inputs: open, they are their output's net stuck."""
    rc = {("U13", "11")} | ({("D61", "1"), ("D61", "2"), ("D58", "1"), ("D58", "2"), ("U126", "11")} if "U126" in circuit else {("U13", "1")})
    logic = {p[k] for ref, (t, p) in circuit.items() if t in OUTPUTS for k in (*OUTPUTS[t], *INPUTS[t])
             if k in p and (ref, k) not in rc} - {"LIT2_RC"}
    nets = sorted(logic - {"+5V", "DGND"}) + ["U104_ON"]
    out = [("net", n, lv) for n in nets for lv in (0, 1)]
    for ref, (t, p) in circuit.items():
        out += [("pin", f"{ref}.{k}", lv) for k in INPUTS.get(t, ()) if k in p and (ref, k) not in rc for lv in (0, 1)
                if p[k] != ("DGND", "+5V")[lv] and not (t == "SN74HCT14" and HCT14_OUT[k] not in p)
                and DIODE_OPEN.get(t, lv) == lv]
        out += [("package", ref, lv) for lv in (0, 1) if t in OUTPUTS and t not in DIODE_OPEN]
    out += [("enable", n) for n in ENABLE_FAULTS if not ("U126" in circuit and n == "RWD_EN_N stuck high")]
    if "U126" not in circuit:
        return out + [("part", n) for n in ANALOG_FAULTS if "U69 pin 7" not in n or "U125" in circuit]
    out += [("part", n) for n in ANALOG_FAULTS_5H] + [("lead", n) for n in LEAD_FAULTS]
    return out + [("mcu", pin, lv) for pin in circuit["U78"][1] for lv in (0, 1)]


def rewire(circuit: dict, moves: dict[tuple[str, str], str], drop=()) -> dict:
    """A copy with (ref, pin) moved to another net, for the controls."""
    c = copy.deepcopy({r: v for r, v in circuit.items() if r not in drop})
    for (ref, pin), net in moves.items():
        c[ref][1][pin] = net
    return c


class Corner:
    """Each uncertain figure's place in its range: 0 to 1, by name; random where not pinned."""

    def __init__(self, rng: random.Random, pinned: dict[str, float] | None = None, default: float | None = None):
        self.rng, self.pinned, self.default, self.seen = rng, pinned or {}, default, {}

    def at(self, name: str, lo: float, hi: float) -> float:
        if name not in self.seen:
            u = self.pinned.get(name, self.default)
            self.seen[name] = self.rng.choice((0.0, 1.0, self.rng.random())) if u is None else u
        return lo + self.seen[name] * (hi - lo)


class Engine:
    def __init__(self):
        self.t, self.heap, self.n = 0.0, [], itertools.count()
        self.v: dict[str, int] = defaultdict(int, {"+5V": 1, "DGND": 0})
        self.listen = defaultdict(list)
        self.log: list[tuple[float, str, int]] = []
        self.dead = False                   # +5V too low for logic
        self.stuck: set[str] = set()

    def at(self, t: float, fn, *a) -> None:
        heapq.heappush(self.heap, (t, next(self.n), fn, a))

    def after(self, dt: float, fn, *a) -> None:
        self.at(self.t + dt, fn, *a)

    def set(self, net: str, val: int) -> None:
        if net in ("+5V", "DGND") or net in self.stuck or self.v[net] == val:
            return
        self.v[net] = val
        self.log.append((self.t, net, val))
        for fn in self.listen[net]:
            fn(net, val)

    def stick(self, net: str, val: int) -> None:
        self.stuck.discard(net)
        self.set(net, val)
        self.stuck.add(net)

    def run(self, until: float) -> None:
        while self.heap and self.heap[0][0] <= until:
            self.t, _, fn, a = heapq.heappop(self.heap)
            fn(*a)
        self.t = until

    def edges(self, net: str, val: int = 1) -> list[float]:
        return [t for t, n, v in self.log if n == net and v == val]

    def pulses(self, net: str) -> list[tuple[float, float]]:
        out, up = [], None
        for t, n, v in self.log:
            if n == net and v:
                up = t
            elif n == net and up is not None:
                out.append((up, t))
                up = None
        return out + ([(up, self.t)] if up is not None else [])


class Circuit:
    """The netlist, live on an Engine. Inputs set by the caller: RWD_CMD, RWD_WIT_CLAMP, RWD_EN_OK,
    U104_ON, `press()`, `release()`, `dial()`. Output: LIGHT (Q4 and U104 both on)."""

    def __init__(self, eng: Engine, circuit: dict, values: dict, corner: Corner, rng: random.Random,
                 override: dict[str, float] | None = None):
        self.over = override or {}
        self.t_open_us, self.btn_out = INF, "nc"
        self.e, self.c, self.val, self.k, self.rng = eng, circuit, values, corner, rng
        self.outs: list = []                # re-evaluated when power returns
        self.state: list = []               # randomised when power is lost
        self.closed = {b: False for b in "124"}
        self.line_fault: dict[str, int] = {}
        self.contacts = Contacts(self) if "U126" in circuit else None
        for ref, (typ, pins) in circuit.items():
            build = getattr(self, "_" + typ.lower(), None)
            if build:
                build(ref, pins)
        for ref in ("R401", "R402") if self.contacts else ():
            self.gate(ref, [circuit[ref][1]["1"]], circuit[ref][1]["2"], lambda a: a, D_FF)     # 1k into a gate's 10 pF
        if "R384" in circuit:
            self._follow("SEQ_RUN", "SEQ_RUN_DLY")
        self._light()

    # -- helpers
    def rc(self, r: str, c: str) -> float:
        """R x C, us, at this corner."""
        def value(ref):
            nom, tol = self.val[ref]
            return self.over.get(ref, nom) * self.k.at(ref, 1 - tol, 1 + tol)
        caps = [x for x, (t, p) in self.c.items() if t == "C" and p == self.c[c][1]]    # in parallel
        return 1e6 * value(r) * sum(value(x) for x in caps)

    def on_net(self, net: str, kind: str, other: str | None = None) -> str:
        """The one R or C between `net` and `other`."""
        got = [r for r, (t, p) in self.c.items() if t == kind and net in p.values()
               and (other is None or other in p.values())]
        got = got[:1] if kind == "C" and all(self.c[g][1] == self.c[got[0]][1] for g in got) else got
        assert len(got) == 1, f"{net}: {kind} {got}"
        return got[0]

    def gate(self, name: str, ins: list[str], out: str, fn, delay=D_GATE) -> None:
        d = self.k.at("d:" + name, *delay)

        def ev(*_):
            if not self.e.dead:
                self.e.after(d, lambda x: None if self.e.dead else self.e.set(out, x), fn(*(self.e.v[i] for i in ins)))
        for i in set(ins):
            self.e.listen[i].append(ev)
        self.outs.append((out, ev))
        ev()

    def _units(self, ref, pins, units, fn, delay=D_GATE):
        for *i, o in units:
            if o in pins:
                self.gate(f"{ref}.{o}", [pins[p] for p in i], pins[o], fn, delay)

    # -- parts
    def _sn74hct32(self, ref, pins):
        self._units(ref, pins, (("1", "2", "3"), ("4", "5", "6"), ("9", "10", "8"), ("12", "13", "11")), lambda a, b: a | b)

    def _sn74hc08(self, ref, pins):
        self._units(ref, pins, (("1", "2", "3"), ("4", "5", "6"), ("9", "10", "8"), ("12", "13", "11")), lambda a, b: a & b)

    def _sn74ahct541(self, ref, pins):
        self._units(ref, pins, [(str(a), str(20 - a)) for a in range(2, 10)], lambda a: a)

    def _sn74hct14(self, ref, pins):
        for i, o in HCT14_OUT.items():
            if o not in pins:
                continue
            src = pins[i]
            r = [x for x, (t, p) in self.c.items() if t == "R" and src in p.values()]
            if src == "RWD_BTN" and not self.contacts:
                self._button(src, pins[o])
            elif src == "LIT2_RC":
                self._drain(src, pins[o])
            elif src == "SEQ_LIT_RC" and r:
                self._rc_inverter(ref, src, pins[o], r[0])
            else:
                self.gate(f"{ref}.{o}", [src], pins[o], lambda a: 1 - a)

    def _button(self, net, out):
        """A closed contact empties C29 at once; an open one lets R24 charge it to VT+."""
        tau = self.rc(self.on_net(net, "R"), self.on_net(net, "C"))
        self.t_open_us = tau * -math.log(1 - self.k.at("vtp_btn", *VTP_HCT14) / 5.0)
        self.t_open_us = self.over.get("button", self.t_open_us)
        self.contact, self._gen = 0, 0
        self.btn_out = out
        self.outs.append((out, lambda *_: self.e.set(out, self.contact)))

    def press(self, who="panel"):
        if self.contacts:
            return self.contacts.move(who, 1)
        self.contact, self._gen = 1, self._gen + 1
        if not self.e.dead:
            self.e.set(self.btn_out, 1)

    def release(self, who="panel"):
        if self.contacts:
            return self.contacts.move(who, 0)
        self.contact, self._gen = 0, self._gen + 1
        g = self._gen
        self.e.after(self.t_open_us, lambda: self.e.set(self.btn_out, 0) if g == self._gen else None)

    def _rc_inverter(self, ref, node, out, r):
        """R373 / C284 into a Schmitt inverter: the node carried as a voltage."""
        src = next(n for n in self.c[r][1].values() if n != node)
        tau = self.rc(r, self.on_net(node, "C"))
        vp, vm = self.k.at("vtp_rc", *VTP_HCT14), self.k.at("vtm_rc", *VTM_HCT14)
        vm = min(vm, vp - 0.4)                              # hysteresis, 0.4 V min
        st = {"v": 0.0, "t": 0.0, "gen": 0, "to": 0.0}

        def volt():
            return st["to"] + (st["v"] - st["to"]) * math.exp(-(self.e.t - st["t"]) / tau)

        def ev(*_):
            st.update(v=volt(), t=self.e.t, gen=st["gen"] + 1)
            st["to"] = 5.0 * self.e.v[src]
            th, val = (vp, 0) if st["to"] else (vm, 1)
            g = st["gen"]
            if (st["v"] < th) == bool(st["to"]):
                dt = tau * math.log((st["v"] - st["to"]) / (th - st["to"]))
                self.e.after(dt, lambda: self.e.set(out, val) if g == st["gen"] and not self.e.dead else None)
            else:
                self.e.set(out, val)
        self.e.listen[src].append(ev)
        self.outs.append((out, ev))
        ev()

    def _drain(self, node, out):
        """The second lit timer: C295, filled through R385 and D58 while the witness is dark, drained by R386 while
        it is lit, into a Schmitt inverter. The node is carried as a voltage, so a short dark fills it in part."""
        k, dark = self.k, self.c[self.on_net("LIT2_CHG", "R")][1]["1"]
        r, c = self.on_net(node, "R"), self.on_net(node, "C")
        vcc = k.at("vcc_lit2", 4.75, 5.25)
        vm = k.at("vtm_lit2", 1.2 + 0.2 * (vcc - 4.5), 0.5 + 0.1 * (vcc - 4.5))      # the 4.5 V and 5.5 V rows
        vp = max(k.at("vtp_lit2", *VTP_HCT14), vm + 0.4)
        # 1 uA of the inverter's, either way; and up to 0.5 uA back through D58 [engineering judgment, under 50 C]
        leak = k.at("ileak_lit2", -1.5e-6, 1e-6) * self.val[r][0]
        fill, drain = self.rc(self.on_net("LIT2_CHG", "R"), c), self.rc(r, c)
        full = vcc - 0.05 - k.at("vf_lit2", 0.8, 0.35)
        self.lit2_us = drain * math.log((full - leak) / (vm - leak))
        st, over = {"v": 0.0, "t": 0.0, "gen": 0, "to": 0.0, "tau": drain}, self.over.get(node)
        if over:                                            # stuck full, or stuck empty
            self.outs.append((out, lambda *_: self.e.set(out, int(over < 0))))
            self.e.v[out] = int(over < 0)
            return

        def ev(*_):
            v = st["to"] + (st["v"] - st["to"]) * math.exp(-(self.e.t - st["t"]) / st["tau"])
            up = self.e.v[dark]
            st.update(v=v, t=self.e.t, gen=st["gen"] + 1, to=full if up else leak, tau=fill if up else drain)
            g, past = st["gen"], v >= vp if up else v <= vm
            dt = 0.0 if past else st["tau"] * math.log((v - st["to"]) / ((vp if up else vm) - st["to"]))
            if up and v > st["to"]:
                dt = 0.0
            self.e.after(dt, lambda: self.e.set(out, 1 - up) if g == st["gen"] and not self.e.dead else None)
        self.e.listen[dark].append(ev)
        self.state.append(lambda: st.update(v=0.0, t=self.e.t))      # power lost: empty through its own clamp, the unsafe way
        self.outs.append((out, ev))
        ev()

    def _bav70(self, ref, pins):
        if pins["3"] in ("BTN_COM_OR", "LIT2_RC"):
            return                                          # D61: part of Contacts; D58: of _drain
        self.gate(f"{ref}.3", [pins["1"], pins["2"]], pins["3"], lambda a, b: a | b,
                  (0.003, 1.9e6 * self.val[self.on_net(pins["3"], "R")][0] * C_OR))

    def _bat54s(self, ref, pins):
        """One diode of the pair, from a node its resistor feeds down to pin 3: the node is low if either is. Several such
        diodes may hang on one node, and a capacitor, which delays its rise and, unless a diode pulls it, its fall."""
        node, r = pins["1"], self.on_net(pins["1"], "R")
        src = next(n for n in self.c[r][1].values() if n != node)
        diodes = [p for t, p in self.c.values() if t == "BAT54S" and p["1"] == node]
        if pins is not diodes[0]:
            return                                          # the node's first diode has built them all
        mine = [p["3"] for p in diodes]
        c = [self.val[x][0] for x, (t, p) in self.c.items() if t == "C" and p["1"] == node]
        slow = 1.2e6 * self.val[r][0] * (C_CLAMP * len(diodes) + sum(c))
        # at the soonest it passes HC's VIL (1.35 V, 0.3 RC) with no stray at all; a node with no capacitor has one delay
        d = {1: self.k.at(f"d:{ref}.1", 0.3e6 * self.val[r][0] * sum(c) if c else 0.003, slow),
             0: self.k.at(f"f:{ref}.1", 0.003, slow) if c else None}
        st = {"g": 0}

        def ev(*_):
            if self.e.dead:
                return
            x = int(all(self.e.v[i] for i in (src, *mine)))
            st["g"] += 1
            pulled = not all(self.e.v[i] for i in mine)     # through a diode the node falls at once
            dt = d[1] if x or not c else 0.003 if pulled else d[0]
            self.e.after(dt, lambda g: None if self.e.dead or c and g != st["g"] else self.e.set(node, x), st["g"])
        for i in {src, *mine}:
            self.e.listen[i].append(ev)
        self.outs.append((node, ev))
        ev()

    def _follow(self, src, dst):
        """An RC into the 74HCT123's Schmitt nA input (0.8 to 2.0 V, its VIL and VIH)."""
        tau = self.rc(self.on_net(dst, "R", src), self.on_net(dst, "C"))
        st = {"v": 0.0, "t": 0.0, "to": 0.0, "gen": 0}
        th = {1: self.k.at("vt_dly_up", 0.8, 2.0), 0: self.k.at("vt_dly_dn", 0.8, 2.0)}

        def ev(*_):
            v = st["to"] + (st["v"] - st["to"]) * math.exp(-(self.e.t - st["t"]) / tau)
            up = self.e.v[src]
            st.update(v=v, t=self.e.t, to=5.0 * up, gen=st["gen"] + 1)
            g = st["gen"]
            past = v >= th[1] if up else v <= th[0]
            dt = 0.0 if past else tau * math.log((v - st["to"]) / (th[up] - st["to"]))
            self.e.after(dt, lambda: self.e.set(dst, up) if g == st["gen"] and not self.e.dead else None)
        if self.over.get(dst) == INF:
            return
        self.e.listen[src].append(ev)
        self.outs.append((dst, ev))
        ev()

    def _sn74hc74(self, ref, pins):
        for clr, d, clk, pre, q, qn in (("1", "2", "3", "4", "5", "6"), ("13", "12", "11", "10", "9", "8")):
            if clk in pins:
                self._ff(f"{ref}.{q}", pins[clr], pins[d], pins[clk], pins[pre], pins.get(q), pins.get(qn))

    def _ff(self, name, clr, d, clk, pre, q, qn):
        e, dly = self.e, self.k.at("d:" + name, *D_FF)
        st = {"q": 0, "td": -INF, "tc": -INF}

        def put(x):
            x = x if e.v[pre] else 1
            st["q"] = x
            for net, val in ((q, x), (qn, 1 - x if e.v[pre] or e.v[clr] else 1)):    # both low: both high
                if net:
                    e.after(dly, lambda net=net, val=val: None if e.dead else e.set(net, val))

        def on_clk(_n, v):
            if e.dead or not v or not e.v[clr]:
                return
            x = e.v[d]
            if d not in ("+5V", "DGND") and e.t - st["td"] < TSU_74 or e.t - st["tc"] < TREC_74:
                x = self.rng.randint(0, 1)
            put(x)

        def on_clr(_n, v):
            st["tc"] = e.t
            if not v and not e.dead:
                put(0)
        e.listen[clk].append(on_clk)
        # CLR still low as PRE goes high: Q falls (SCLS094F, function table)
        e.listen[pre].append(lambda _n, v: None if e.dead else put(1) if not v else None if e.v[clr] else put(0))
        e.listen[clr].append(on_clr)
        e.listen[d].append(lambda *_: st.update(td=e.t))
        self.state.append(lambda: st.update(q=self.rng.randint(0, 1)))
        self.outs.append((q, lambda *_: put(st["q"] if e.v[clr] else 0)))
        put(0)

    def _74hct123(self, ref, pins):
        self.tw_us = self._shot(ref + ".A", *(pins.get(p) for p in ("1", "2", "3", "13", "4", "15")))
        if "10" in pins:
            self.tw_b_us = self._shot(ref + ".B", *(pins.get(p) for p in ("9", "10", "11", "5", "12", "7")))

    def _shot(self, name, a, b, rd, q, qn, rc):
        e = self.e
        tw = self.k.at("k123", *K_123) * self.rc(self.on_net(rc, "R"), self.on_net(rc, "C"))
        tw, dly = self.over.get(name, tw), self.k.at("d:" + name, *D_123)
        st = {"trig": 0, "gen": 0}

        def out(val):
            for net, x in ((q, val), (qn, 1 - val)):
                if net and not e.dead:
                    e.set(net, x)

        def q_to(val, gen):
            if gen == st["gen"]:
                out(val)

        def ev(*_):
            if e.dead:
                return
            trig = int(not e.v[a] and e.v[b] and e.v[rd])
            if not e.v[rd]:
                st["gen"] += 1
                e.after(dly, out, 0)
            elif trig and not st["trig"]:
                st["gen"] += 1
                e.after(dly, q_to, 1, st["gen"])
                e.after(dly + tw, q_to, 0, st["gen"])
            st["trig"] = trig
        for n in {a, b, rd}:
            e.listen[n].append(ev)
        for net in (q, qn):
            if net:
                self.outs.append((net, lambda *_: (out(0), ev())))
        out(0)
        ev()
        return tw

    def _sn74hc193(self, ref, pins):
        """SCLS122D p.3: the four flip-flops share one clock, UP AND DOWN rising; a latch set by UP low and
        reset by DOWN low gives the direction. So with DOWN held low an UP edge does nothing. LOAD low and
        CLR high are asynchronous and override the clock; CLR overrides LOAD."""
        e, dly = self.e, self.k.at("d:" + ref, *D_193)
        data, qd = [pins[p] for p in ("15", "1", "10", "9")], pins.get("7")
        load, up, down, clr = (pins[p] for p in ("11", "5", "4", "14"))
        st = {"n": 0, "ck": 0, "dir": 1}
        self.counters = getattr(self, "counters", {}) | {ref: st}

        bo = pins.get("13")

        def put():
            bit = st["n"] >> 3 & 1
            if qd:
                e.after(dly, lambda: None if e.dead else e.set(qd, bit))
            if bo:                                          # the borrow: low at 0 while DOWN is low
                e.after(dly, lambda x: None if e.dead else e.set(bo, x), int(st["n"] != 0 or e.v[down]))

        def ld(*_):
            if e.dead:
                return
            if e.v[clr]:
                st["n"] = 0
                put()
            elif not e.v[load]:
                st["n"] = sum(e.v[p] << i for i, p in enumerate(data))
                put()

        def count(*_):
            if e.dead:
                return
            ck, was = e.v[up] & e.v[down], st["ck"]
            st["ck"] = ck
            if not e.v[up]:
                st["dir"] = 1
            if not e.v[down]:
                st["dir"] = -1
            if ck and not was and e.v[load] and not e.v[clr]:
                st["n"] = (st["n"] + st["dir"]) % 16
                put()
            elif bo:
                put()
        for n in {load, clr, *data}:
            e.listen[n].append(ld)
        for n in {up, down}:
            e.listen[n].append(count)
        self.state.append(lambda: st.update(n=self.rng.randrange(16)))
        for out in filter(None, (qd, bo)):
            self.outs.append((out, lambda *_: (ld(), put())))
        count()
        ld()

    def _cd4541b(self, ref, pins):
        e = self.e
        mr, q, first = pins["6"], pins["8"], e.v[pins["9"]]
        recycle = e.v[pins["10"]]                           # MODE high: a square wave (a fault only)
        n = STAGE_4541[e.v[pins["12"]], e.v[pins["13"]]]
        r, c = self.on_net(pins["1"], "R"), self.on_net(pins["2"], "C")
        time = 2 ** (n - 1) * self.k.at("k4541:" + ref, *K_4541) * self.rc(r, c)
        time = self.over.get(ref, time)
        dly = self.k.at("d:" + ref, *D_4541)
        st = {"gen": 0, "up": -INF, "fired": False, "zero": -INF}
        self.timer_us = getattr(self, "timer_us", {}) | {ref: time}

        def expire(gen):
            if gen == st["gen"] and not e.dead:
                st["fired"] = not st["fired"] if recycle else True
                e.set(q, 1 - first if st["fired"] else first)
                if recycle:
                    e.after(time, expire, gen)

        def start(t0):
            st.update(gen=st["gen"] + 1, fired=False, zero=t0)
            e.at(max(e.t, t0 + time), expire, st["gen"])

        def ev(_n, v):
            if e.dead:
                return
            if v:
                st["up"] = e.t
                g = st["gen"]
                st["was"] = (st["fired"], st["zero"], g)
                st["gen"] += 1                              # the oscillator stops
                e.after(dly, reset_out, st["gen"])
            else:
                fired, zero, _g = st["was"]
                if e.t - st["up"] >= MR_MIN_US or self.rng.random() < 0.5:
                    start(e.t)
                    e.after(dly, lambda: None if e.dead or st["fired"] else e.set(q, first))
                else:                                       # too short a reset: it did nothing
                    st.update(gen=st["gen"] + 1, fired=fired, zero=zero)
                    if not fired:
                        e.at(max(e.t, zero + time), expire, st["gen"])

        def reset_out(gen):
            if gen == st["gen"] and not e.dead:
                st["fired"] = False
                e.set(q, first)

        def upset():                                        # power lost: any count, any output
            st.update(fired=self.rng.random() < 0.5, zero=e.t - self.rng.random() * time, was=(False, e.t, 0), up=e.t)

        def resume(*_):
            if e.v[mr]:
                st.update(gen=st["gen"] + 1, up=e.t, was=(st["fired"], st["zero"], 0))
                e.after(dly, reset_out, st["gen"])
            elif not st["fired"]:
                start(st["zero"])
            e.set(q, 1 - first if st["fired"] else first)
        e.listen[mr].append(ev)
        self.state.append(upset)
        self.outs.append((q, resume))
        e.v[q] = e.v[q] if q in e.stuck else first
        if e.v[mr]:
            ev(mr, 1)
        else:
            start(e.t)

    def _dial(self, ref, pins):
        self.dial_pins = pins
        self.dial_code(3)

    def dial_code(self, code: int):
        """Closed contacts: bit b of `code` ties its terminal to common (Grayhill 26ASD, truth table)."""
        self.closed = {b: bool(code & int(b)) for b in "124"}
        self._lines()

    def _lines(self):
        for b in "124":
            level = 1 - self.closed[b]                      # a pull-up; closed is DGND
            self.e.set(self.dial_pins[b], self.line_fault.get(b, level))

    def dial(self, doses: int):
        self.dial_code(doses - 1)

    def _light(self):
        def ev(*_):
            self.e.set("LIGHT", int(self.e.v["RWD_DLVR_FIB"] and self.e.v["U104_ON"]))
        self.e.listen["RWD_DLVR_FIB"].append(ev)
        self.e.listen["U104_ON"].append(ev)

    # -- power
    def power_lost(self):
        """+5V under the logic's minimum: every output low (Q4 dark), every state forgotten."""
        self.e.dead = True
        self.held = {n: self.e.v[n] for n in self.e.stuck}      # a stuck net is stuck again when power is back
        for out, _ in self.outs:
            self.e.v[out] = 0
            self.e.log.append((self.e.t, out, 0))
        self.e.set("RWD_DLVR_FIB", 0)
        self.e.set("LIGHT", 0)

    def power_back(self):
        self.e.dead = False
        for f in self.state:
            f()
        self.e.v.update(self.held)
        order = list(self.outs)
        self.rng.shuffle(order)
        for _out, ev in order:
            ev()


class Contacts:
    """The panel button and the remote on J5's two ports (5h), as a network of wires with their capacitors.

    Nodes: A = RWD_BTN (both NO contacts, J5A; pulled down), P = RWD_BTN_COM (the panel's common), R =
    RWD_REM_COM (the remote's common, J5B), G = ground. Each switch joins its common to G at rest and to A
    pressed; it breaks before it makes, and bounces. O = BTN_COM_OR follows the higher common through D61 and falls
    through R382 and C297, as A does through R24 and C29: two separate delays on a release. `fit` is what is on J5:
      cap       a shorting cap on J5B        none      nothing
      remote    a changeover remote          only A, only B   one of its plugs out
      swapped   its two plugs exchanged      cap on A  the cap on the wrong port
      two-wire on A (+ cap), two-wire on B   an ordinary normally-open button, centre to shell
      jumper    a cable from J5A to J5B    miswired  a remote with NO and NC exchanged inside
    `lead` is how the panel button's three wires (NO, common, NC) land on J4, as nodes: J4_FITS.
    `cut` and `shorts` hold the lead faults (LEAD_FAULTS)."""

    NETS = {"A": "RWD_BTN", "P": "RWD_BTN_COM", "R": "RWD_REM_COM", "O": "BTN_COM_OR"}
    FITS = ("cap", "none", "remote", "only A", "only B", "swapped", "cap on A", "two-wire on A", "two-wire on A, no cap",
            "two-wire on B", "jumper", "miswired")
    REMOTE = {"remote": "ARG", "swapped": "RAG", "only B": "-RG", "miswired": "GRA"}     # its NO, common and NC
    # J4's holes are NO, ground, common. A plug or a row of wires can go in reversed, or one hole along
    J4_FITS = {"right": "APG", "reversed": "PAG", "one along": "G-P", "one back": "-GA", "NO and NC exchanged": "GPA"}

    def __init__(self, circ: Circuit):
        self.e, k = circ.e, circ.k
        self.at = {"panel": 0, "remote": 0}                 # 0 rest, 1 pressed, None between
        self.fit, self.lead, self.cut, self.shorts = "cap", "APG", set(), set()
        self.gen, self.mgen = 0, {"panel": 0, "remote": 0}

        def value(ref):
            nom, tol = circ.val[ref]
            return circ.over.get(ref, nom) * k.at(ref, 1 - tol, 1 + tol)
        self.cap = {n: value(circ.on_net(net, "C")) for n, net in self.NETS.items()}
        far = {"A": "DGND", "P": "+5V", "R": "+5V", "O": "DGND"}
        self.g = {n: 1 / value(circ.on_net(net, "R", far[n])) for n, net in self.NETS.items()}      # A's is the pull-down
        vp, vm = k.at("vtp_btn", *VTP_HCT14), k.at("vtm_btn", *VTM_HCT14)
        self.vp, self.vm, self.drop = vp, min(vm, vp - 0.4), k.at("vf_btn", 0.35, 0.75)     # BAV70 at up to 0.2 mA [eng. judgment]
        self.travel = k.at("travel", 0.2, 2.0) * MS
        self.bounce = [k.at(f"bounce{i}", 0.0, 0.6) * MS for i in range(4)]
        self.v = dict.fromkeys("APRO", 0.0)
        self.t, self.sol = 0.0, {n: (0.0, 1.0) for n in "APRO"}
        circ.state.append(lambda: self.v.update(dict.fromkeys("APRO", 0.0)))
        for n in "AO":
            circ.outs.append((self.NETS[n], self.change))
        self.change()

    def joins(self) -> list[tuple[str, str]]:
        fit, out = self.fit, [tuple(s) for s in self.shorts]
        wires = [("-" if t in self.cut else x) for t, x in zip(("NO", "COM", "NC"), self.lead)]
        lost = {x for x, w in (("A", "RA"), ("R", "RB"), ("G", "RG")) if w in self.cut}
        remote = ["-" if x in lost else x for x in self.REMOTE.get(fit, "---")]
        for at, (no, com, nc) in ((self.at["panel"], wires), (self.at["remote"], remote)):
            out += [(com, nc)] if at == 0 else [(com, no)] if at else []
        out += {"cap": [("R", "G")], "two-wire on A": [("R", "G")], "cap on A": [("A", "G")], "jumper": [("A", "R")]}.get(fit, [])
        if fit.startswith("two-wire") and self.at["remote"]:
            out += [("R" if "on B" in fit else "A", "G")]
        return [j for j in out if "-" not in j]

    def _advance(self):
        dt, self.t = self.e.t - self.t, self.e.t
        for n, (to, tau) in self.sol.items():
            self.v[n] = to + (self.v[n] - to) * math.exp(-dt / tau)

    def change(self, *_):
        self._advance()
        group = {n: {n} for n in "APRGV"}
        for a, b in self.joins():
            both = group[a] | group[b]
            for n in both:
                group[n] = both
        self.gen += 1
        old, top = dict(self.v), {}
        for n in "APR":
            nodes = group[n] & set("APR")
            if "G" in group[n] or "V" in group[n]:
                x = 0.0 if "G" in group[n] else 5.0
                self.v[n], self.sol[n] = x, (x, 1.0)
                continue
            feeds = any(x in nodes and "D" + x not in self.cut for x in "PR")
            c = sum(self.cap[x] for x in nodes) + (self.cap["O"] if feeds else 0.0)
            up = sum(self.g[x] for x in nodes if x != "A")
            down = (self.g["A"] if "A" in nodes else 0.0) + (self.g["O"] if feeds and up else 0.0)
            self.sol[n] = (5.0 * up / (up + down), 1e6 * c / (up + down))
            self.v[n] = sum(old[x] * self.cap[x] for x in nodes) / sum(self.cap[x] for x in nodes)  # joined, they share charge
        for n in "PR":
            if "D" + n not in self.cut and self.sol[n][0] > 1.0:
                top[n] = self.sol[n]
        if top:                                             # fed by the higher common, a diode drop down
            to, tau = max(top.values())
            self.sol["O"] = (to - self.drop, tau)
        else:
            self.sol["O"] = (0.0, 1e6 * self.cap["O"] / self.g["O"])
        for n in "AO":
            (to, tau), v, net = self.sol[n], self.v[n], self.NETS[n]
            if v >= self.vp:
                self.e.set(net, 1)
            elif v <= self.vm:
                self.e.set(net, 0)
            th = self.vp if to > v else self.vm
            if (to > th > v) or (to < th < v):
                self.e.after(tau * math.log((v - to) / (th - to)), self._cross, self.gen, net, int(to > v))

    def _cross(self, g, net, val):
        if g == self.gen and not self.e.dead:
            self.e.set(net, val)

    def move(self, who: str, to: int):
        """Leaves one contact at once, reaches the other after its travel, and bounces twice there."""
        self.mgen[who] += 1
        g, t = self.mgen[who], self.travel
        self._put(who, None, g)
        for i, x in enumerate((to, None, to, None, to)):
            self.e.after(t, self._put, who, x, g)
            t += self.bounce[i] if i < 4 else 0.0

    def _put(self, who, x, g):
        if g == self.mgen[who]:
            self.at[who] = x
            self.change()

    def fault(self, name: str, on: bool = True):
        kind, *what = LEAD_FAULTS[name]
        where, item = (self.cut, what[0]) if kind == "cut" else (self.shorts, tuple(what))
        (where.add if on else where.discard)(item)
        self.change()


# The Juicer's own input (draft 2.3; the figures are its hardware/gen/fiber_links.py's): the receiver's
# DATA, R19 2.2k to +5V, R218 10k, C214 10 nF, a CD74HC14. Lit empties C214 through R218, dark fills it
# through both. A request is the 74HC14's output rising. The edge monostable behind it, which needs
# about 10 us more, is left out: that makes a request easier.
F_TAU_LIT = (9.9e3 * 9.5e-9 * 1e6, 10.1e3 * 10.5e-9 * 1e6)
F_TAU_DARK = (12.078e3 * 9.5e-9 * 1e6, 12.322e3 * 10.5e-9 * 1e6)
F_DROP = (0.0, 0.235)               # the receiver's and the gate's leakage through R19 and R218
F_VTP = ((1.7, 3.15), (2.1, 4.2))   # at 4.5 V and 6 V, linear between; VT- likewise; 0.4 V apart or more
F_VTM = ((0.9, 2.2), (1.2, 3.0))


def f_vt(row, v5: float) -> tuple[float, float]:
    x = (v5 - 4.5) / 1.5
    return tuple(row[0][i] + x * (row[1][i] - row[0][i]) for i in (0, 1))


class InputFilter:
    def __init__(self, corner: Corner):
        v5 = corner.at("jv5", 4.75, 5.25)
        self.top = v5 - corner.at("jdrop", *F_DROP)
        self.tl, self.tr = corner.at("jtl", *F_TAU_LIT), corner.at("jtr", *F_TAU_DARK)
        self.vp = corner.at("jvp", *f_vt(F_VTP, v5))
        self.vm = min(corner.at("jvm", *f_vt(F_VTM, v5)), self.vp - 0.4)
        self.v, self.t, self.lit, self.on, self.gen = self.top, 0.0, 0, 0, 0

    def turn(self, t: float, lit: int) -> float:
        """The light changes at t; how long until the Schmitt does (infinite if it already has)."""
        to, tau = (0.0, self.tl) if self.lit else (self.top, self.tr)
        self.v = to + (self.v - to) * math.exp(-(t - self.t) / tau)
        self.t, self.lit, self.gen = t, lit, self.gen + 1
        if lit == self.on:
            return INF
        if lit:
            return max(0.0, self.tl * math.log(self.v / self.vm))
        return max(0.0, self.tr * math.log((self.top - self.v) / (self.top - self.vp)))

    def cross(self, gen: int, lit: int) -> bool:
        if gen != self.gen or lit == self.on:
            return False
        self.on = lit
        return True


def filter_shortfall(lights: list[tuple[float, float]]) -> float:
    """How much longer, us, the nearest relight would have to be to make a second request from one command:
    the least over a grid of the filter's corners. Zero or less: it makes one."""
    best = INF
    for v5, drop, tl, tr in itertools.product((4.75, 5.25), F_DROP, F_TAU_LIT, F_TAU_DARK):
        (pl, ph), (ml, mh) = f_vt(F_VTP, v5), f_vt(F_VTM, v5)
        for i, j in itertools.product(range(25), range(9)):
            vp = pl + (ph - pl) * i / 24
            vm = min(ml + (mh - ml) * j / 8, vp - 0.4)
            top = v5 - drop
            v, on, got, last = top, 0, 0, None
            for a, b in lights:
                if last is not None:
                    v = top + (v - top) * math.exp(-(a - last) / tr)
                    on = on and v < vp
                end = v * math.exp(-(b - a) / tl)
                if not on:
                    short = tl * math.log(end / vm)
                    if got:
                        best = min(best, short)
                    if short <= 0:
                        on, got = 1, got + 1
                v, last = end, b
    return best


class Juicer:
    """wl-juicer at d0b9144 (docs/fiber-interface-draft.md 2.3, 3, 4, 6): a queue of 15 filled by the lit
    edge of each command that outlasts its filter, one dose at a time, a witness lit only when armed
    and idle, disarms that hold the queue, and the configuration frame before every arm. This is the present box's pump;
    FastJuicer is its successor."""

    COMMAND_MS = 1.0                    # a task's command, as every figure of rulings 192 and 193 was taken

    def __init__(self, eng: Engine, corner: Corner, turns: int = 1, *, stall_at: int | None = None,
                 witness_cut=False, reward_cut=False, witness_stuck_lit=False, armed=True):
        self.e, self.k, self.turns, self.stall_at = eng, corner, turns, stall_at
        self.cut, self.rcut, self.stuck = witness_cut, reward_cut, witness_stuck_lit
        self.armed, self.queue, self.active, self.left = armed, 0, False, 0.0
        self.doses: list[float] = []        # onsets
        self.requests: list[float] = []
        self.request_from: list[float] = []                 # when the light that made it came on
        self.max_queue, self.gen, self.ready = 0, 0, -INF
        self.dark_dose_us = 297.0 * MS * turns              # 1188 ms at four turns
        self.f = InputFilter(corner)
        self.gap = corner.at("inhibit", 49.6, 51.1) * MS
        self.onset = corner.at("onset", 0.1, 3.0) * MS
        eng.listen["LIGHT"].append(self._light)
        self._wit(not armed)

    def _wit(self, dark: bool):
        self.dark = dark
        if self.stuck:
            dark = False
        elif self.cut:
            dark = True
        self.e.set("RWD_WIT_CLAMP", int(dark))

    def _light(self, _n, v):
        if self.rcut:
            return
        dt = self.f.turn(self.e.t, v)
        if v:
            self.t_lit = self.e.t
        g = self.f.gen
        self.e.after(dt, self._cross, g, v)

    def _cross(self, gen, v):
        if not self.f.cross(gen, v) or not v:               # the light turned first; or the filter let go
            return
        self.requests.append(self.e.t)
        self.request_from.append(self.t_lit)
        self.queue = min(15, self.queue + 1)
        self.max_queue = max(self.max_queue, self.queue)
        self._start()

    def _start(self):
        if not self.armed or self.active or not self.queue or self.e.t < self.ready:
            return
        self.queue -= 1
        self.active, self.gen = True, self.gen + 1
        stalled = self.stall_at == len(self.doses) + 1
        self.e.after(143.7 * MS if stalled else self.onset, self._dark, self.gen, stalled)

    def _dark(self, gen, stalled):
        if gen != self.gen:
            return
        self.doses.append(self.e.t)
        self._wit(True)
        if stalled:
            self.armed, self.active = False, False          # the hold: dark until PRIME
            return
        self.t_end = self.e.t + self.dark_dose_us
        self.e.at(self.t_end, self._end, gen)

    def _end(self, gen):
        if gen != self.gen:
            return
        self.active = False
        self._wit(False)
        self.ready = self.e.t + self.gap
        self.e.at(self.ready, self._start)

    def disarm(self, *, prime: bool = True):
        """PRIME, PURGE or a stall ends the dose in flight; ARM_SW freezes it (prime=False)."""
        self.left = 0.0 if prime or not self.active or not self.dark else self.t_end - self.e.t
        self.armed, self.active, self.gen = False, False, self.gen + 1
        self._wit(True)

    def rearm(self):
        """The frame: 1420.9 ms dark, four fields of 20 ms lit pulses, 1420.9 ms dark; then the lit
        terminator, 100 to 176 ms, then ARM."""
        t = self.e.t + 1420.9 * MS
        for _ in range(14):
            self.e.at(t, self._wit, False)
            self.e.at(t + 20 * MS, self._wit, True)
            t += 41 * MS
        t += 1420.9 * MS
        self.e.at(t, self._wit, False)
        self.e.at(t + self.k.at("terminator", 100, 176) * MS, self._arm)

    def _arm(self):
        self.armed, self.ready = True, self.e.t
        if self.left:
            self.active, self.gen = True, self.gen + 1
            self._wit(True)
            self.t_end = self.e.t + self.left
            self.e.at(self.t_end, self._end, self.gen)
        else:
            self._start()


class FastJuicer(Juicer):
    """wl-juicer's new pump, from its page for us (2026-12-24, its sixth version; on paper, nothing
    measured). Its figures, all from that page unless marked:
    - A request is an unbroken pulse of 2.9 to 3.1 ms, counted from the start again after any break, and the line must have been
      low for as long before the next can count. (The page says 3 ms for the low; one filter, so one figure is used for both.)
    - DARK, ms, by the dose's place in a run. The light between two doses of a run is 22.4 to 22.6 ms.
    - The rest comes after the 16th dose since the motor last stood still for 45 ms, taken as light with no dose.
    - 15 requests wait at most. One that comes while the pump is not ready is refused, and a stop empties the queue.
    - Every stop is dark for at least 3.4 s, and until the line has been low for 1 s. The page's usual figure is about 5 s.
    - A line held high for 1 s stops it. A dose that fails stops it, and it recovers; a second one within 100 doses locks it.
    Not on the page, [engineering judgment]: the delay from the count to the dark (the present pump's 0.1 to 3 ms), and that a failed
    dose is noticed once it has been dark for as long as any healthy one, 120 ms (its owner's figure). Not modelled: the limit
    of 275 doses in 60 s, which only ever takes doses away, and PRIME's own length, which only adds to the dark."""

    COMMAND_MS = 12.5                   # wl-xcon's pulse
    FILTER_MS = (2.9, 3.1)
    DARK = {"single": (79, 84), "first": (69, 72), "middle": (36, 39), "last": (46, 51), "late": (46, 84), "rest": (94, 99),
            "rest and last": (105, 109)}
    LIT, STILL_MS, RUN, LONGEST_DARK_MS = (22.4, 22.6), 45.0, 16, 120.0
    STOP_MS, QUIET_MS, HELD_MS, LOCK_WITHIN = (3400.0, 5000.0), 1000.0, 1000.0, 100

    def __init__(self, eng: Engine, corner: Corner, turns: int = 1, **kw):
        self.filter_us = corner.at("jfilter", *self.FILTER_MS) * MS
        self.level, self.t_level, self.lgen, self.counted = 0, 0.0, 0, False
        self.refused, self.given, self.locked, self.run, self.up = 0, [], False, 0, 0.0
        self.failed_at: int | None = None                   # how many doses had been started at the last failure
        super().__init__(eng, corner, turns, **kw)
        self.stalls = {self.stall_at} if isinstance(self.stall_at, int) else set(self.stall_at or ())
        self.dark_dose_us = self.DARK["single"][0] * MS

    def _draw(self, span) -> float:
        return self.k.rng.uniform(*span) * MS

    def _light(self, _n, v):
        if self.rcut:
            return
        self.level, self.t_level, self.lgen = v, self.e.t, self.lgen + 1
        self.e.after(self.filter_us, self._filtered, self.lgen, v)
        if v:
            self.t_lit = self.e.t
            self.e.after(self.HELD_MS * MS, self._held, self.lgen)

    def _filtered(self, g, v):
        if g != self.lgen or self.counted == bool(v):
            return
        self.counted = bool(v)
        if not v:
            return
        if not self.armed or self.queue >= 15:
            self.refused += 1
            return
        self.requests.append(self.e.t)
        self.request_from.append(self.t_lit)
        self.queue += 1
        self.max_queue = max(self.max_queue, self.queue)
        self._start()

    def _held(self, g):
        if g == self.lgen and self.armed:
            self.stop()

    def _start(self):
        if self.armed and not self.active and self.queue:
            self.active, self.gen = True, self.gen + 1
            self.e.after(self.onset, self._dose, self.gen, "first")

    def _dose(self, gen, place):
        if gen != self.gen:
            return
        still = self.e.t - self.up >= self.STILL_MS * MS
        if place == "first" and not still:                  # asked for just after the light came back
            place = "rest" if self.run >= self.RUN else "late"
        self.run = 1 if place == "rest" or still else self.run + 1
        self.queue -= 1
        self.doses.append(self.e.t)
        self._wit(True)
        if len(self.doses) in self.stalls:
            self.e.after(self.LONGEST_DARK_MS * MS, self._fail, gen)
            return
        self.e.after(self._draw(self.DARK[place]), self._turned, gen, place)

    def _turned(self, gen, place):
        """The earliest end of this dose: with another waiting the run goes on, else the motor stops first."""
        if gen != self.gen:
            return
        if self.queue or place == "late":
            return self._light_back(gen, bool(self.queue))
        lo = {"first": self.DARK["single"], "middle": self.DARK["last"], "rest": self.DARK["rest and last"]}[place]
        self.e.after(max(0.0, self._draw(lo) - (self.e.t - self.doses[-1])), self._light_back, gen, False)

    def _light_back(self, gen, on):
        if gen != self.gen:
            return
        self.given.append(self.doses[-1])
        self.up = self.e.t
        self._wit(False)
        if not self.queue:
            self.active = False
            return
        self.gen += 1
        self.e.after(self._draw(self.LIT), self._dose, self.gen, "rest" if self.run >= self.RUN else "middle" if on else "late")

    def _fail(self, gen):
        if gen == self.gen:
            self.locked = self.failed_at is not None and len(self.doses) - self.failed_at <= self.LOCK_WITHIN
            self.failed_at = len(self.doses)
            self.stop()

    def stop(self, ready: bool = True):
        """Every stop: the queue is emptied, and the pump recovers by itself (not after a disarm, and not once locked)."""
        self.queue, self.active, self.armed, self.gen = 0, False, False, self.gen + 1
        self._wit(True)
        if ready:
            self.rearm()

    def disarm(self, *, prime: bool = True):
        """ARM_SW, PRIME or PURGE: all alike here."""
        self.stop(ready=False)

    def rearm(self):
        self.gen += 1
        self.e.after(self._draw(self.STOP_MS), self._ready, self.gen)

    def _ready(self, gen):
        if gen != self.gen or self.locked:
            return
        wait = self.QUIET_MS * MS if self.level else self.t_level + self.QUIET_MS * MS - self.e.t
        if wait > 0.01:
            self.e.after(wait, self._ready, gen)
            return
        self.armed = True
        self._wit(False)


class Enable:
    """RWD_EN_N, U104 and the lockout's clear through a dip, stepped (ruling 160 (j), (m))."""

    def __init__(self, eng: Engine, circ: Circuit | None, params: dict, corner: Corner, circuit: dict, values: dict):
        en, sv, sw = params["reward_enable"], params["tlv803e"], params["tps22918"]
        self.e, self.c = eng, circ
        at = corner.at
        self.trip = {r: at("trip" + r, *en["trip_v"][r]) for r in en["trip_v"]}
        self.tresp = {r: at("resp" + r, 0.3, 2.0) for r in (*en["trip_v"], "D")}   # 1 us typical [eng. judgment]
        self.vol, self.isink = en["lm339b_vol_max_v"], at("isink", en["lm339b_isink_at_vol_ma"], 16.0) * 1e-3
        self.vref_on, self.cm = en["vref_regulates_above_v"], en["lm339b_cm_headroom_v"]
        self.vref = en["vref_v"] + at("vref", -1, 1) * (en["vref_err_mv"] + en["lm339b_vio_mv"]) * 1e-3
        self.sv, self.vit = sv, sv["vit_minus_v"] * (1 + at("vit", -1, 1) * sv["vit_acc_pct"] / 100)
        t = en["on_divider_tol"]
        tapped = "R378" in circuit
        r1 = values["R378"][0] * at("R378", 1 - t, 1 + t) if tapped else 0.0
        r2 = values["R339"][0] * at("R339", 1 - t, 1 + t) if tapped else 100e3 * at("R339", 1 - t, 1 + t)
        r3, rt = 100e3 * at("R340", 1 - t, 1 + t), 150e3 * at("R333", 1 - t, 1 + t)
        low = r1 + r2 + r3
        self.d, self.tap = r3 / low, (r2 + r3) / low
        self.a = low / (low + rt)
        self.cap = 3.3e-9 * at("C240", 0.95, 1.05)
        self.tau = 1e6 * self.cap * low * rt / (low + rt)
        self.von = at("von", sw["vil_on_max_v"], sw["vih_on_min_v"])
        self.toff, self.ton = sw["toff_us"], at("ton", 10.0, 135.0)
        self.clear = None                   # a control's clear threshold on RWD_EN_N, V
        self.v = {"+5V": 5.0, "+5V_FIB": 5.0, "+3V3": 3.3}
        self.top = dict(self.v)
        self.vn, self.under = self.a * 5.0, {}
        self.t_sup, self.sup = None, False
        self.sw_t, self.want = None, 1
        self.vp14 = at("vtp_en", *VTP_HCT14)                # U126's view of RWD_EN_N, 5h
        self.vm14 = min(at("vtm_en", *VTM_HCT14), self.vp14 - 0.4)
        self.led_min = at("ledmin", en["led_emit_min_v"], 3.5)      # where the LED is dark on +5V_FIB
        self.cmd_min = at("cmdmin", 1.0, 2.7)                       # where U7 stops passing RWD_CMD
        self.cmd = 0
        self.force = None                   # RWD_EN_N shorted: its level, V

    def fault(self, name: str):
        """One of ENABLE_FAULTS."""
        if name == "RWD_EN_N stuck high":
            self.force = 5.0
        elif name.startswith("U102"):
            self.trip, self.clear = dict.fromkeys(self.trip, -1.0), -1.0
        elif name.startswith("U105"):
            self.sv = self.sv | {"vpor_max_v": -1.0, "vit_minus_v": -1.0}
            self.vit = -1.0
        else:
            self.trip = self.trip | {name.split()[0]: -1.0}

    def set_cmd(self, val: int):
        self.cmd = val
        self._cmd()

    def _cmd(self):
        self.e.set("RWD_CMD", int(self.cmd and self.v["+3V3"] >= self.cmd_min))

    def dip(self, waves: dict[str, list[tuple[float, float]]], tail_us: float = 2500.0):
        """Each rail's (time, V) points from now; stepped to `tail_us` past the last."""
        t0 = self.e.t
        end = t0 + max(p[-1][0] for p in waves.values()) + tail_us
        self._step(t0, end, waves)

    def _step(self, t0, end, waves):
        e, v, dt = self.e, self.v, 0.25
        for r, pts in waves.items():
            x = e.t - t0
            v[r] = pts[-1][1] if x >= pts[-1][0] else self.top[r]
            for (ta, va), (tb, vb) in zip(pts, pts[1:]):
                if ta <= x < tb:
                    v[r] = va + (vb - va) * (x - ta) / (tb - ta)
                    break
        v5 = v["+5V"]
        ref = self.vref if v5 >= self.vref_on else max(0.0, v5 - 0.67)
        sink = 0.0
        for r, trip in self.trip.items():
            sns = v[r] * self.vref / trip
            low = v5 >= self.vref_on and min(sns, ref) <= v5 - self.cm and v[r] < trip
            self.under[r] = self.under.get(r, 0.0) + dt if low else 0.0
            if self.under[r] >= self.tresp[r]:
                sink = max(sink, self.isink)
        if v5 < self.sv["vpor_max_v"]:
            self.t_sup, self.sup = e.t - self.sv["tpd_hl_max_us"], False    # asserted from VPOR on the way up
        elif v5 < self.vit * 0.9 or (self.sup and v5 < self.vit):
            self.t_sup = e.t if self.t_sup is None else self.t_sup
            self.sup = self.sup or e.t - self.t_sup >= self.sv["tpd_hl_max_us"]
        else:
            self.t_sup, self.sup = None, False
        if self.sup:
            sink = max(sink, max(ma for vdd, ma in self.sv["vol_sink_ma"] if v5 >= vdd) * 1e-3)
        vth = self.a * v5
        self.vn += (vth - self.vn) * (1 - math.exp(-dt / self.tau))
        if sink:
            self.vn = max(min(self.vn, self.vol), self.vn - sink / self.cap * dt * 1e-6)
        if self.force is not None:
            self.vn = min(self.force, v5)
        want = int(self.d * self.vn > self.von and v["+5V_FIB"] > self.led_min)
        if want != self.want:
            self.want, self.sw_t = want, e.t
        if self.sw_t is not None and e.t - self.sw_t >= (self.ton if want else self.toff):
            e.set("U104_ON", want)
            self.sw_t = None
        if v["+5V_FIB"] <= self.led_min:
            e.set("U104_ON", 0)
        # U102's VOL "is resistive": 0.55 V at 4 mA, so far under the inverter's 0.5 V at this node's 35 uA
        seen = self.vn if self.vn > self.vol else 0.1
        if seen >= self.vp14 or seen <= self.vm14:
            e.set("RWD_EN_N", int(seen >= self.vp14))
        if self.clear is not None:
            ok = int(self.vn > self.clear)
        else:
            valid = v5 >= 2.0 and min(self.tap * self.vn, ref) <= v5 - self.cm
            ok = int(self.tap * self.vn > ref) if valid else 1      # undefined: taken as released
        self.under["D"] = self.under.get("D", 0.0) + dt if ok != e.v["RWD_EN_OK"] else 0.0
        if self.under["D"] >= self.tresp["D"]:
            e.set("RWD_EN_OK", ok)
        if v5 < 2.0 and not e.dead:
            self.c.power_lost()
        elif v5 >= 2.0 and e.dead:
            self.c.power_back()
        self._cmd()
        if e.t < end:
            e.after(dt, self._step, t0, end, waves)


class Rig:
    """The circuit, a Juicer and the enable together, powered up and settled (armed and lit for 1.2 s)."""

    def __init__(self, circuit=None, values=None, *, seed=0, pinned=None, default=None, params=None, doses=4,
                 turns=1, settle_ms=1200.0, fault=None, onset_ms=None, fit="cap", pump=Juicer, **juicer):
        self.rng = random.Random(seed)
        k = Corner(self.rng, pinned, default)
        self.e, self.k = Engine(), k
        circuit = circuit or CIRCUIT
        values = values or values_for(circuit)
        self.e.v["RWD_WIT_CLAMP"] = 1
        override, self.fault = {}, fault
        if fault:
            circuit, override = self._fault(circuit, fault, onset_ms)
        self.c = Circuit(self.e, circuit, values, k, self.rng, override)
        if "SW2" in circuit:
            self.c.dial(doses)
        self.j = pump(self.e, k, turns, **juicer)
        self.en = Enable(self.e, self.c, params, k, circuit, values) if params else None
        for f in (fault[1:] if fault and fault[0] == "both" else [fault] if fault else ()):
            if self.en and (f[0] == "enable" or f[:2] == ("net", "RWD_EN_N")):      # the short holds U104 and U102.D's tap too
                name = f[1] if f[0] == "enable" else "RWD_EN_N stuck high"
                self.at(onset_ms or 0.0, self.en.fault, name)
                if f[2:] == (0,):
                    self.at(onset_ms or 0.0, setattr, self.en, "force", 0.0)
        if self.c.contacts:
            self.c.contacts.fit = fit
            self.c.contacts.change()
            for f in (fault[1:] if fault and fault[0] == "both" else [fault] if fault else ()):
                if f[0] == "lead":
                    self.at(onset_ms or 0.0, self.c.contacts.fault, f[1])
        self.at(10.0, self.e.set, "U104_ON", 1)
        self.at(10.0, self.e.set, "RWD_EN_N", 1)
        self.at(10.0, self.e.set, "RWD_EN_OK", 1)
        self.run(settle_ms)
        self.t0 = self.e.t

    def _fault(self, circuit, fault, onset_ms):
        """One of `faults()`, from power-up or from `onset_ms` after it."""
        kind, name, *level = fault
        e, nets = self.e, []
        if kind == "both":                                  # two faults at once, from power-up
            circuit, a = self._fault(circuit, fault[1], None)
            circuit, b = self._fault(circuit, fault[2], None)
            return circuit, a | b
        if kind == "part":
            return circuit, (ANALOG_FAULTS_5H if "U126" in circuit else ANALOG_FAULTS)[name]
        if kind in ("lead", "enable"):
            return circuit, {}
        if kind == "mcu":                                   # a pin driven, or dead and clamping at 0 V
            nets = mcu_upsets(circuit, values_for(circuit), name, 3.3 * level[0])
        elif kind == "net":
            nets = [name] + (["U104_ON", "RWD_EN_OK"] if (name, *level) == ("RWD_EN_N", 0) else [])
        elif kind == "package":
            nets = [p for k, p in circuit[name][1].items() if k in OUTPUTS[circuit[name][0]]]
        else:                                               # the pin leaves its net for one of its own
            ref, pin = name.split(".")
            net, own = circuit[ref][1][pin], name + " open"
            circuit = rewire(circuit, {(ref, pin): own})
            e.v[own] = e.v[net]
            e.listen[net].append(lambda _n, v: e.set(own, v))
            nets = [own]
        for n in nets:
            if onset_ms is None:
                e.stick(n, level[0])
            else:
                e.at(onset_ms * MS, e.stick, n, level[0])
        return circuit, {}

    def at(self, ms: float, fn, *a):
        self.e.at(self.e.t + ms * MS, fn, *a)

    def run(self, ms: float):
        self.e.run(self.e.t + ms * MS)

    def tap(self, at_ms: float = 0.0, hold_ms: float = 80.0, who: str = "panel"):
        self.at(at_ms, self.c.press, *([who] if self.c.contacts else []))
        self.at(at_ms + hold_ms, self.c.release, *([who] if self.c.contacts else []))

    def command(self, at_ms: float, width_ms: float | None = None):
        width_ms = self.j.COMMAND_MS if width_ms is None else width_ms
        self.at(at_ms, self.e.set, "RWD_CMD", 1)
        self.at(at_ms + width_ms, self.e.set, "RWD_CMD", 0)

    def button_pulses(self) -> list[tuple[float, float]]:
        return [p for p in self.e.pulses("RWD_BTN_PULSE") if p[0] >= self.t0]

    def lights(self) -> list[tuple[float, float]]:
        return [p for p in self.e.pulses("LIGHT") if p[0] >= self.t0]


def corners(circuit=None, values=None) -> dict[str, tuple[float, float]]:
    """The timers' ranges, us: every figure at its low end, then at its high end. Of the board unless told."""
    circuit = circuit or CIRCUIT
    out = {}
    for u in (0.0, 1.0):
        c = Circuit(Engine(), circuit, values or values_for(circuit), Corner(random.Random(0), default=u), random.Random(0))
        got = {"lit": c.timer_us["U123"], "step": c.timer_us["U124"], "pulse": c.tw_us}
        got |= {"lit2": c.lit2_us, "dark": c.timer_us["U129"]} if c.contacts else {"button_open": c.t_open_us}
        for name, t in got.items():
            out.setdefault(name, []).append(t)
    return {k: tuple(v) for k, v in out.items()}


def limits(name: str, unit: str = "ms", values=None) -> str:
    """One of corners() as the notes write it: limits("lit") is "362 to 552 ms"."""
    digits = 2 if unit == "s" else {"pulse": 1}.get(name, 0)
    lo, hi = (t / MS / {"ms": 1, "s": 1000}[unit] for t in corners(values=values)[name])
    return f"{lo:.{digits}f} to {hi:.{digits}f} {unit}"


def dip_wave(top: float, depth: float, fall_v_per_ms: float, low_us: float, rise_v_per_ms: float, start_us=20.0):
    """One dip: from `top` to `depth`, held, and back."""
    t1 = start_us + (top - depth) / fall_v_per_ms * MS
    t2 = t1 + low_us
    return [(0.0, top), (start_us, top), (t1, depth), (t2, depth), (t2 + (top - depth) / rise_v_per_ms * MS, top)]
