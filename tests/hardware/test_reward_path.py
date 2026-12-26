"""The reward path's design (rev B three-sided Tasks 5g to 5j, rulings 192, 193, 197 and 199): requirements A1-A6, B1-B6 and
C1-C7 of task-5g-brief.md, and 5h's four protections, against a behavioural model of the board's netlist
(hardware/gen/reward_path_model.py, whose docstring gives each part's trigger rules), and that netlist against the committed contract.

Every safety check is a function that takes the circuit, and has a control: today's board, a plain
gate, or the netlist with one pin moved. Seeds draw every delay, timer and threshold from
its range, at an end as often as in the middle.

Three circuits: rpm.CIRCUIT is the board, and what a check gets when it is given none. rpm.CIRCUIT_5I is the board before 5j's
stop (f2b5e9d), the control of the last section. rpm.CIRCUIT_5G is the board before 5h's parts (c694e47). 5g's controls are cut from that one, because in
5h's the second timer, latch and lockout hide a single cut; and it is itself the control of 5h's own tests.

Two pumps: rpm.Juicer, the present box's, which every check gets when it is given none, and rpm.FastJuicer, wl-juicer's
new one (Task 5i, the last section, and the sweep "fast").
"""
from __future__ import annotations

import functools
import itertools
import math
import random
import re
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
sys.path.insert(0, str(REPO / "hardware" / "gen"))
sys.path.insert(0, str(Path(__file__).parent))
import reward_path_faults as rpf  # noqa: E402
import reward_path_model as rpm  # noqa: E402
import test_booth_fiber as tbf  # noqa: E402

MS = rpm.MS
SEEDS = range(12)
STALL_ONSET_MS = 143.7 + 0.3        # wl-juicer draft 6: at most 144.0 ms from the request, stalled
DARK_4_TURNS_MS = 1188.0            # the brief, C3
REARM_HELD_LIT_MS = 319.7           # wl-juicer draft 6: a re-arm with doses held, stalled
FRAME_DARK_MS = 3400.0              # the brief, C3
JUICER_MIN_LIT_MS, JUICER_MIN_DARK_MS = 1.0, 5.0
FAST = rpm.FastJuicer
OLD_R191 = rpm.VALUES | {"R191": (442e3, 0.01)}         # the board's until Task 5i: the control of the 3 ms rule

# A plain gate: the one-shot's B is the button AND the witness (requirement A2's control).
PLAIN_GATE = rpm.rewire(rpm.TODAY, {("U69", "2"): "GATED", ("U10", "6"): "RWD_WIT_CLAMP", ("U10", "14"): "RWD_WIT_DARK",
                                    ("U13", "3"): "RWD_WIT_DARK", ("U13", "4"): "WIT_LIT"})
PLAIN_GATE["U122"] = ("SN74HC08", {"1": "RWD_BTN_DEB", "2": "WIT_LIT", "3": "GATED"})
# Commit c7c0f5e's sequencer, one limit only: the controls of the first limit are cut from this, because
# the second one hides them (test_either_limit_alone_gives_n).
ONE = rpm.one_limit(rpm.CIRCUIT_5G)
# The count loaded at each press, not only between sequences (C4's and C5's control).
RELOAD_ON_PRESS = rpm.rewire(ONE, {("U13", "13"): "RWD_BTN_DEB", ("U13", "12"): "BTN_N", ("U121", "11"): "BTN_N"})
NO_STEP_TIMER = rpm.rewire(rpm.CIRCUIT_5G, {("U122", "5"): "+5V"})
NO_DARK_RESET = rpm.rewire(rpm.CIRCUIT_5G, {("U12", "4"): "DGND"})
NO_HOLD_OF_RUN = rpm.rewire(rpm.CIRCUIT_5G, {("U12", "13"): "DGND"})
NO_DELAY = rpm.rewire(ONE, {("U69", "2"): "SEQ_LIT_OK"})      # the one-shot sees the edge before the count
NO_ENABLE_RESET = rpm.rewire(rpm.CIRCUIT_5G, {("U12", "5"): "DGND"})
OLD, BEFORE_STOP, BOARD = rpm.CIRCUIT_5G, rpm.CIRCUIT_5I, rpm.CIRCUIT
NO_COUNT = {("U122", "10"): "+5V", ("U69", "1"): "DGND"}
NO_DONE = rpm.rewire(ONE, NO_COUNT)
CUT_BY_DARK = rpm.rewire(rpm.CIRCUIT_5G, {("U69", "3"): "RUN_LIT"}) | {
    "X1": ("SN74HC08", {"1": "SEQ_RUN", "2": "SEQ_LIT_OK", "3": "RUN_LIT"})}


@pytest.fixture(scope="module")
def params() -> dict:
    return tomllib.loads((REPO / "hardware" / "datasheet-params.toml").read_text())


def _today(**kw) -> rpm.Rig:
    return rpm.Rig(rpm.TODAY, rpm.TODAY_VALUES, **kw)


def _rig(circuit=None, **kw) -> rpm.Rig:
    if circuit is rpm.TODAY or circuit is PLAIN_GATE:
        return rpm.Rig(circuit, rpm.TODAY_VALUES, **kw)
    return rpm.Rig(circuit, **kw)


def _full_pulses(rig) -> None:
    """Every button pulse is a full one: at least the Juicer's 1 ms, at least 5 ms after the last."""
    got = rig.button_pulses()
    for a, b in got:
        assert b - a >= JUICER_MIN_LIT_MS * MS, f"a {b - a:.3f} us runt on RWD_BTN_PULSE"
    for (_, b), (a, _) in zip(got, got[1:]):
        assert a - b >= JUICER_MIN_DARK_MS * MS


# ---------------------------------------------------------------------------
# the timers
# ---------------------------------------------------------------------------
def _check_timers(circuit, values) -> dict:
    c = {k: (lo / MS, hi / MS) for k, (lo, hi) in rpm.corners(circuit, values).items()}
    lit, step, pulse = c["lit"], c["step"], c["pulse"]
    assert lit[0] >= 200.0, f"lit timer {lit[0]:.0f} ms at its shortest"
    assert lit[0] > 350.0 and lit[0] > REARM_HELD_LIT_MS, f"lit timer {lit[0]:.0f} ms: under A6's preferred 350 ms"
    assert lit[1] < 1000.0
    assert pulse[0] >= 2 * JUICER_MIN_LIT_MS, f"the button's pulse is {pulse[0]:.2f} ms at its shortest"
    assert step[0] > 1400.0
    assert step[1] + pulse[1] < 3000.0, f"the step timer runs {step[1]:.0f} ms"
    # one timer per step: it covers the longest healthy step, at uncorrelated corners
    longest = STALL_ONSET_MS + DARK_4_TURNS_MS + lit[1]
    assert step[0] > longest, f"the step timer's shortest, {step[0]:.0f} ms, is under a healthy step's {longest:.0f}"
    # a disarm just after a command, then the frame, cannot complete the lit timer in time
    assert step[1] + pulse[1] < FRAME_DARK_MS + lit[0]
    if "lit2" in c:
        lit2, dark = c["lit2"], c["dark"]
        assert lit2[0] >= 200.0, f"the second lit timer {lit2[0]:.0f} ms at its shortest"      # 176 is the frame's longest
        assert step[0] > STALL_ONSET_MS + DARK_4_TURNS_MS + lit2[1], f"the second lit timer runs {lit2[1]:.0f} ms"
        assert dark[0] > DARK_4_TURNS_MS + lit2[1], f"the dark timer's shortest, {dark[0]:.0f} ms, is inside a healthy step"
    return c


def test_timers():
    for circuit in (OLD, BOARD):
        c = _check_timers(circuit, rpm.values_for(circuit))
        assert [round(x) for x in c["lit"]] == [362, 552]
        assert [round(x) for x in c["step"]] == [1940, 2957]
        assert [round(x, 1) for x in c["pulse"]] == ([2.7, 6.2] if circuit is OLD else [5.9, 13.3])
    assert [round(x) for x in c["lit2"]] == [204, 548] and [round(x) for x in c["dark"]] == [1940, 2957]


@pytest.mark.parametrize("ref,nom", [("R369", 13.7e3), ("R369", 18.2e3), ("R371", 75e3), ("R371", 90.9e3)])
def test_timers_fire_on_a_wrong_resistor(ref, nom):
    with pytest.raises(AssertionError):
        _check_timers(BOARD, rpm.VALUES | {ref: (nom, 0.01)})


# (nominal uF, spread): the capacitor's tolerance, temperature, voltage and age together
@pytest.mark.parametrize("cap", [(1e-6 * 0.945, 0.344), (10e-6 * 1.03, 0.292)], ids=["X7R", "tantalum"])
def test_lit2_corners_need_a_film_capacitor(cap):
    """At any resistance, X7R (0.62 to 1.27 of nominal) and tantalum (10 %, 10 % heat, 10 % life) are too wide."""
    for k in range(30, 200):
        r386 = 0.01 * k * 0.215 / cap[0]
        with pytest.raises(AssertionError, match="second lit timer|dark timer"):
            _check_timers(BOARD, rpm.VALUES | {"C295": cap, "R386": (r386, 0.01)})


def test_lit2_corners_really_are_the_ends():
    names = ("vcc_lit2", "vtm_lit2", "ileak_lit2", "vf_lit2", "R386", "C295")
    got = [rpm.Circuit(rpm.Engine(), BOARD, rpm.VALUES, rpm.Corner(random.Random(0), dict(zip(names, u)), 0.5),
                       random.Random(0)).lit2_us for u in itertools.product((0.0, 0.5, 1.0), repeat=len(names))]
    assert (min(got), max(got)) == pytest.approx(rpm.corners(BOARD)["lit2"])


# ---------------------------------------------------------------------------
# A: the button
# ---------------------------------------------------------------------------
def _check_press_needs_the_witness(circuit=None):
    """A1, A5: nothing for a press while the witness is dark (a dose, a disarm, a cut fiber), nor until
    it has been lit for the lit timer; a sequence once it has."""
    for seed in SEEDS:
        lit = rpm.corners()["lit"]
        for cut in (True, False):                           # a cut fiber; a box that is not armed
            r = _rig(circuit, seed=seed, witness_cut=cut, armed=cut, doses=1)
            r.tap()
            r.run(5000)
            assert not r.button_pulses(), f"seed {seed}: a press with the witness dark sent a command"
        for wait, want in ((lit[0] / MS - 5, 0), (lit[1] / MS + 5, 1)):
            r = _rig(circuit, seed=seed, armed=False, doses=1)
            r.at(0, r.j._wit, False)                        # the witness lights at 0
            r.at(0, setattr, r.j, "armed", True)
            r.tap(wait)
            r.run(4000)
            assert len(r.button_pulses()) == want, f"seed {seed}: lit {wait:.0f} ms, {len(r.button_pulses())} commands"


def test_press_needs_the_witness():
    _check_press_needs_the_witness()


@pytest.mark.parametrize("circuit", [rpm.TODAY, PLAIN_GATE, NO_DARK_RESET], ids=["today", "plain gate", "no dark reset"])
def test_press_needs_the_witness_fires(circuit):
    with pytest.raises(AssertionError, match="witness dark sent a command|lit [0-9]+ ms, 1 commands"):
        _check_press_needs_the_witness(circuit)


def _check_one_sequence_per_press(circuit=None):
    """A2: the button held for 30 s, through the doses, a disarm and re-arm, and the enable's loss and
    return: one sequence. And held from before the box is ready: none."""
    for seed in SEEDS:
        r = _rig(circuit, seed=seed, doses=3)
        r.at(0, r.c.press)
        r.at(9000, r.j.disarm)
        r.at(9500, r.j.rearm)
        r.at(17000, r.e.set, "RWD_EN_OK", 0)
        r.at(17001, r.e.set, "RWD_EN_OK", 1)
        r.at(30000, r.c.release)
        r.run(36000)
        want = 3 if "SW2" in r.c.c else 1
        assert len(r.button_pulses()) == want, f"seed {seed}: one long press sent {len(r.button_pulses())} commands"
        r = _rig(circuit, seed=seed, armed=False)
        r.at(0, r.c.press)
        r.at(100, r.j.rearm)
        r.run(12000)
        assert not r.button_pulses(), f"seed {seed}: a button held since before the arm fired at it"


def test_one_sequence_per_press():
    _check_one_sequence_per_press()


def test_one_sequence_per_press_fires_on_a_plain_gate():
    with pytest.raises(AssertionError, match="held since before the arm|one long press"):
        _check_one_sequence_per_press(PLAIN_GATE)


def _check_release_bounce(circuit=None, values=None):
    """A2: the contact opens and closes again for up to 15 ms as a held button is let go."""
    for seed in SEEDS:
        for gap in (1.0, 3.0, 8.0, 15.0):
            r = rpm.Rig(circuit, values, seed=seed, doses=1)
            r.at(0, r.c.press)
            r.at(6000, r.c.release)
            r.at(6000 + gap, r.c.press)
            r.at(6000 + gap + 3, r.c.release)
            r.run(12000)
            assert len(r.button_pulses()) == 1, f"seed {seed}: a {gap} ms release bounce sent a second sequence"


def test_release_bounce():
    _check_release_bounce()


@pytest.mark.parametrize("circuit,values", [(OLD, rpm.VALUES_5G | {"R24": (5e3, 0.01)}),
                                            (BOARD, rpm.VALUES | {"R24": (5.1e3, 0.01), "R382": (5.1e3, 0.01)})])
def test_release_bounce_fires_on_a_quick_release(circuit, values):
    with pytest.raises(AssertionError, match="release bounce"):
        _check_release_bounce(circuit, values)


def _check_pulse_runs_its_length(circuit=None):
    """A3: the witness goes dark as early as the Juicer can make it; the pulse is as long as ever."""
    for seed in SEEDS:
        r = _rig(circuit, seed=seed, doses=1, pinned={"onset": 0.0})
        r.tap()
        r.run(100)
        (a, b), = r.button_pulses()
        assert r.j.doses and r.j.doses[0] < a + r.c.tw_us, "the witness did not go dark inside the pulse"
        assert abs((b - a) - r.c.tw_us) < 1.0, f"seed {seed}: the pulse was cut to {b - a:.0f} us"


def test_pulse_runs_its_length():
    _check_pulse_runs_its_length()


def test_pulse_runs_its_length_fires_when_dark_resets_the_one_shot():
    with pytest.raises(AssertionError, match="cut to"):
        _check_pulse_runs_its_length(CUT_BY_DARK)


def _check_frame_never_passes(circuit=None):
    """A6: the frame's 20 ms lit pulses and its terminator, stretched to 176 ms, never add up to a press."""
    for seed in SEEDS:
        r = _rig(circuit, seed=seed, armed=False, pinned={"terminator": 1.0})
        r.at(0, r.j.rearm)
        for k in range(38):
            r.tap(5 + 90 * k, 30)
        r.run(3415 + 176)
        assert not r.button_pulses(), f"seed {seed}: a press inside the configuration frame was accepted"
        assert not r.e.v["SEQ_LIT_OK"]


def test_frame_never_passes():
    _check_frame_never_passes()


def test_frame_never_passes_fires_when_dark_does_not_reset():
    with pytest.raises(AssertionError, match="inside the configuration frame was accepted"):
        _check_frame_never_passes(NO_DARK_RESET)


def test_shortest_dark_resets_the_lit_timer():
    """A6: a dark of MR_MIN_US plus the two gates' skew restarts the timer from zero, wherever it falls."""
    for seed, before in itertools.product(SEEDS, (50.0, 340.0, 900.0)):
        r = rpm.Rig(seed=seed, armed=False)
        r.at(0, r.j._wit, False)
        r.at(before, r.j._wit, True)
        r.at(before + (rpm.MR_MIN_US + 0.1) / MS, r.j._wit, False)
        r.run(before + 1000)
        relit = r.t0 + before * MS
        ups = [t for t in r.e.edges("SEQ_LIT_OK") if t > relit + 25]
        assert len(ups) == 1 and ups[0] - relit >= rpm.corners()["lit"][0] - 1, f"seed {seed}, dark at {before} ms"


# ---------------------------------------------------------------------------
# C: N doses
# ---------------------------------------------------------------------------
def _check_n_doses(circuit=None, turns=(1, 4)):
    """C1, C2: N from the dial, one at a time, each sent only after the last was seen; all of them on a
    healthy box, at every corner."""
    for seed, n, t in itertools.product(SEEDS, range(1, 9), turns):
        r = _rig(circuit, seed=seed, doses=n, turns=t)
        r.tap()
        r.run(n * (1192 * t / 4 + 600) + 4000)
        assert len(r.button_pulses()) == n and len(r.j.doses) == n, (
            f"seed {seed}: dial {n} at {t} turns gave {len(r.button_pulses())} commands, {len(r.j.doses)} doses")
        assert r.j.max_queue <= 1 and not r.e.v["SEQ_RUN"]
        _full_pulses(r)
        for (a, _b), onset in zip(r.button_pulses()[1:], r.j.doses):
            assert a >= onset + r.j.dark_dose_us + r.c.timer_us["U123"], "a command before the last dose was seen"


def test_n_doses():
    _check_n_doses()


def test_n_doses_at_every_corner():
    """Each timer and the one-shot at both ends of its range, together."""
    names = ("k4541:U123", "k4541:U124", "k123", "R369", "C282", "R371", "C283")
    for ends in itertools.product((0.0, 1.0), repeat=len(names)):
        r = rpm.Rig(seed=0, doses=2, turns=4, pinned=dict(zip(names, ends)))
        r.tap()
        r.run(9000)
        assert len(r.j.doses) == 2, dict(zip(names, ends))


@pytest.mark.parametrize("circuit,why", [(NO_DONE, "dial 1 at 1 turns gave ([2-9]|[1-9][0-9]+) commands"),
                                         (NO_DELAY, "dial 1 at 1 turns gave 2 commands, 1 doses")],
                         ids=["no count", "no delay after the count"])
def test_n_doses_fires(circuit, why):
    with pytest.raises(AssertionError, match=why):
        _check_n_doses(circuit)


def test_either_limit_alone_gives_n():
    """I1: with the first limit's count cut out, the second still gives exactly N; and the reverse."""
    _check_n_doses(rpm.rewire(OLD, NO_COUNT), turns=(1,))
    _check_n_doses(rpm.rewire(BOARD, {("U122", "10"): "+5V", ("U127", "9"): "DGND"}), turns=(1,))
    _check_n_doses(ONE, turns=(1,))


def test_second_limit_stops_at_zero():
    """The '193 fed its own QD on DOWN: loaded with N it takes N UP edges, then none, however many come;
    without that it wraps and lets more through."""
    for base, n, stop in itertools.product((OLD, BOARD), range(1, 9), (True, False)):
        circuit = rpm.rewire(base, {} if stop else {("U125", "4"): "+5V"})
        r = rpm.Rig(circuit, seed=n, doses=n)
        r.e.stick("SEQ_PULSE_N", 1)
        r.tap()
        r.run(5)
        assert r.e.v["BGT_LEFT"] and r.c.counters["U125"]["n"] == 16 - n
        left = []
        for _ in range(24):
            r.e.stick("SEQ_PULSE_N", 0)
            r.run(1)
            left.append(r.e.v["BGT_LEFT"])
            r.e.stick("SEQ_PULSE_N", 1)
            r.run(1)
        assert (sum(left) == n) == stop, f"dial {n}, stop {stop}: {sum(left)} pulses let through"


# ---------------------------------------------------------------------------
# I1, I2, and 5h: every single fault
# ---------------------------------------------------------------------------
# What stays on 5h's circuit: doses over what was asked, at most. The dial lines (capped at 8 a press); a button
# that reads pressed, which is a press; and a level stuck on in the light path, one dose as it sticks.
LIGHT_ON = {"RWD_BTN_PULSE stuck high", "RWD_CMD stuck high", "RWD_DLVR stuck high", "RWD_DLVR_FIB stuck high",
            "RWD_DLVR_TX stuck high", "RWD_DLVR_TX2 stuck high", "U10 pin 5 (RWD_DLVR_TX2) open, reads high",
            "U10 all outputs high", "U12 pin 1 (RWD_CMD) open, reads high", "U12 pin 2 (BTN_PULSE2) open, reads high",
            "BTN_PULSE2 stuck high", "U12 all outputs high", "U122 pin 2 (RWD_DLVR) open, reads high", "U122 all outputs high"}
PRESSED = {"RWD_BTN_DEB stuck high", "BTN_SET_N stuck low", "U127 all outputs low", "U128 all outputs high",
           "U128 pin 4 (BTN_SET_N) open, reads low"}
DIAL = {"DOSE_1 stuck low", "DOSE_2 stuck low", "DOSE_4 stuck low"}
# A pulse that never ends: one dose more than a dial of 1, until Task 5j's stop took it away
PULSE_ON = {"SEQ_PULSE stuck high", "U122 pin 12 (SEQ_PULSE) open, reads high"}
# The witness reads lit for good, before both timers: a press while disarmed is held in the Juicer, one dose a press
WITNESS_LIT = {"RWD_WIT_CLAMP stuck low"}
# Ahead of both lockouts, in the enable that clears them: a command held high through a dip of the rail concerned
# lights the LED twice. RWD_EN_OK stuck high is behind it, but leaves only U126's low threshold on RWD_EN_N.
AHEAD = {"RWD_EN_N stuck high", "U102 dead: its outputs never pull low", "+5V_FIB trip never fires", "+3V3 trip never fires"}
ENABLE = AHEAD | {"RWD_EN_OK stuck high"}
ACCEPTED = LIGHT_ON | PRESSED | DIAL | WITNESS_LIT | ENABLE
# The task's rewards stopped: (its last five commands' edges on RWD_DLVR, RWD_DLVR then, the witness dark, U104 on)
ASKED_NOT_SENT, HELD_ON, NO_COMMAND, SWITCH_OFF = (5, 0, 0, 1), (0, 1, 0, 1), (0, 0, 0, 1), (5, 0, 0, 0)
LOST = {ASKED_NOT_SENT: {
            "RWD_DLVR_FIB stuck low", "RWD_DLVR_FIB stuck high", "RWD_DLVR_TX stuck low", "RWD_DLVR_TX stuck high",
            "RWD_EN_OK stuck low", "RWD_LOCK_Q stuck low", "U10 pin 5 (RWD_DLVR_TX) open, reads low",
            "U10 pin 5 (RWD_DLVR_TX) open, reads high", "U10 all outputs low", "U10 all outputs high",
            "U120 pin 1 (RWD_EN_OK) open, reads low", "U120 pin 2 (+5V) open, reads low",
            "U120 pin 3 (RWD_DLVR) open, reads low", "U120 pin 3 (RWD_DLVR) open, reads high", "U120 all outputs low",
            "U122 pin 1 (RWD_LOCK_Q) open, reads low", "U122 pin 2 (RWD_DLVR) open, reads low",
            "U122 pin 2 (RWD_DLVR) open, reads high", "U122 all outputs low"},
        HELD_ON: {
            "RWD_BTN_PULSE stuck high", "RWD_CMD stuck high", "RWD_DLVR stuck high", "SEQ_PULSE stuck high",
            "U12 pin 1 (RWD_CMD) open, reads high", "U12 pin 2 (RWD_BTN_PULSE) open, reads high", "U12 all outputs high",
            "U69 all outputs high", "U122 pin 12 (SEQ_PULSE) open, reads high", "U122 all outputs high",
            "U69 pin 15 net, R191 or C149: pulse never ends"},
        NO_COMMAND: {"RWD_CMD stuck low", "RWD_DLVR stuck low", "U12 pin 1 (RWD_CMD) open, reads low",
                     "U12 all outputs low"},
        SWITCH_OFF: {"U104_ON stuck low"}}
# What 5h adds: all in the second lockout, all "asked and not sent", so what shows today's lockout faults shows these.
LOST_BY_5H = {"EN_BAD2 stuck high", "EN_OK2 stuck low", "LOCK2_CLR_N stuck low",
              "RWD_LOCK2_Q stuck low", "RWD_DLVR_TX2 stuck low", "RWD_DLVR_TX2 stuck high",
              "U126 pin 5 (RWD_EN_N) open, reads low", "U126 pin 13 (EN_BAD2) open, reads high", "U126 all outputs low",
              "U128 pin 11 (RWD_DLVR) open, reads low", "U128 pin 11 (RWD_DLVR) open, reads high",
              "U128 pin 12 (+5V) open, reads low", "U128 pin 13 (LOCK2_CLR_N) open, reads low", "U128 all outputs low"}
# And what 5j changes: pin 2 is on the stop's node, and U122's outputs stuck high also lose commands, a pulse merged with each
LOST_BY_5J = {ASKED_NOT_SENT: {"U122 all outputs high"}, HELD_ON: {"BTN_PULSE2 stuck high", "U12 pin 2 (BTN_PULSE2) open, reads high"}}
# The board's own list of what 5h takes away: (more than N, or an unasked dose), a disarm outlived, a press that waited
BOARD_ONLY = {"over": ("SEQ_LIT_OK stuck high", "U12 pin 12 (SEQ_LIT_OK) open, reads high", "SEQ_RUN stuck high",
                       "U123 pin 12 (DGND) open, reads high", "RWD_LOCK_Q stuck high",
                       "U120 pin 1 (RWD_EN_OK) open, reads high", "U122 pin 1 (RWD_LOCK_Q) open, reads high",
                       "U120 pin 4 (+5V) open, reads low",
                       "SEQ_DONE stuck low", "U121 all outputs low", "U121 pin 11 (SEQ_RUN) open, reads low"),
              "late": ("U124 oscillator (pins 1 to 3, R371, R372, C283): stopped", "SEQ_STEP_N stuck high",
                       "SEQ_CLR_N stuck high", "SEQ_RUN_N stuck high", "SEQ_RUN stuck high"),
              "stale": ("SEQ_RUN stuck high", "U69 pin 3 (SEQ_RUN) open, reads high", "U120 pin 10 (+5V) open, reads low")}


def _lost(res: dict) -> dict:
    lost = {}
    for name, out in res.items():
        for x in out.values():
            if x["lost"]:
                lost.setdefault(x["sees"], set()).add(name)
    return lost


@pytest.fixture(scope="module")
def sweeps() -> dict:
    """The present pump on the board and on its two controls, and "fast": the new pump on the board."""
    return {key: {rpf.label(f, rpf.circuits()[name]): out for f, out in rpf.sweep(name, pump).items()}
            for key, name, pump in (("board", "board", rpm.Juicer), ("5g", "5g", rpm.Juicer), ("one", "one", rpm.Juicer), ("fast", "board", FAST))}


def _check_single_faults(res, accepted=ACCEPTED) -> None:
    """Never more than N from one press, none unasked, none after a disarm, none for a press made while
    disarmed, none that waited for the next task command."""
    over = {n: rpf.excess(out) for n, out in res.items()}
    bad = [f"{n}: over {x}" for n, x in over.items() if x[0] and n not in accepted]
    bad += [f"{n}: late {rpf.late(out)}" for n, out in res.items() if rpf.late(out)]
    bad += [f"{n}: stale {rpf.stale(out)}" for n, out in res.items() if rpf.stale(out)]
    assert not bad, f"{len(bad)} faults: " + "; ".join(bad)


def test_a_sweep_starts_no_more_processes_than_it_was_given():
    """Its share of labrun's slots inside a parallel pytest, all of them outside one, one for each core only when nobody
    says otherwise; and the sweeps use it."""
    assert rpf.WORKERS == rpf.workers()
    assert rpf.workers({}) is None
    assert rpf.workers({"LABRUN_HELD": "4"}) == 4
    four = {"PYTEST_XDIST_WORKER": "gw0", "PYTEST_XDIST_WORKER_COUNT": "4"}
    assert rpf.workers(four) == rpf.workers({"LABRUN_HELD": "4", **four}) == 1
    assert rpf.workers({"LABRUN_HELD": "8", **four}) == 2
    assert rpf.workers({"LABRUN_HELD": "4", "PYTEST_XDIST_WORKER": "gw0", "WL_SWEEP_WORKERS": "1"}) == 1


def test_single_faults(sweeps):
    res = sweeps["board"]
    _check_single_faults(res)
    assert len(res) == len(rpm.faults(BOARD)) >= 340
    for name in ACCEPTED:                                   # and no more than claimed
        for (dial, scenario, _on), x in res[name].items():
            presses = {"tasks": 0, "dip": 0, "second": 2, "taps": 1, "disarmed": 5 if name in WITNESS_LIT else 0}.get(scenario, 1)
            most = (8 * presses if name in DIAL else dial * max(1, presses) if name in PRESSED else dial * presses + 1)
            if scenario == "disarmed" and name in WITNESS_LIT:
                most = presses                              # one a press, whatever the dial
            assert x["extra"] <= most, f"{name}, dial {dial}, {scenario}: {x['extra']}"
        if name in ENABLE:                                  # nothing but the dip shows it
            assert rpf.excess(res[name])[0] == 1
            assert not any(x["extra"] > rpf.allowed(sc, d) for (d, sc, _o), x in res[name].items() if sc != "dip")
    for name in ("U105 dead: its output never pulls low", "+5V trip never fires"):       # each covers the other
        assert rpf.excess(res[name])[0] == 0


def test_taps_in_a_sequence_with_the_count_lost():
    """The sweep's "taps" on the design with and without R384 and C294: a press inside a sequence loads no new budget."""
    for fault in (("net", "SEQ_DONE", 0), ("net", "SEQ_LIT_OK", 1)):
        assert rpf.run(BOARD, fault, "taps", 4, None)["extra"] == 0
        assert rpf.run(rpm.rewire(BOARD, {("U69", "9"): "DGND"}), fault, "taps", 4, None)["extra"] >= 3, fault


def test_worst_pair_of_unseen_faults_had_no_end():
    """Two faults that nobody would notice one at a time: with both dose limits' ends lost, one press gave doses
    for as long as the box is lit, until Task 5j's stop, which ends it at 8."""
    r = rpm.Rig(BEFORE_STOP, seed=0, doses=4, fault=("both", ("net", "BGT_LEFT", 1), ("net", "RWD_WIT_DARK", 0)))
    r.tap()
    r.run(60000)
    half = len([t for t in r.j.request_from if t < r.t0 + 30000 * MS])
    assert half > 50 and len(r.j.request_from) > 1.9 * half
    r = rpm.Rig(seed=0, doses=4, fault=("both", ("net", "BGT_LEFT", 1), ("net", "RWD_WIT_DARK", 0)))
    r.tap()
    r.run(60000)
    assert len(r.j.request_from) <= 8


def test_single_faults_that_stop_the_tasks_rewards(sweeps):
    """Before and after: the board's 35; 14 more in the second lockout, all of one kind; and RWD_EN_N low, which holds
    U104 off (true of the board too, where no logic reads that net and the sweep does not list it). One more since 5j: its node."""
    assert _lost(sweeps["5g"]) == LOST
    moved = {n.replace("U10 pin 5 (RWD_DLVR_TX)", "U10 pin 5 (RWD_DLVR_TX2)") for n in LOST[ASKED_NOT_SENT]}
    assert _lost(sweeps["board"]) == LOST | {ASKED_NOT_SENT: moved | LOST_BY_5H | LOST_BY_5J[ASKED_NOT_SENT],
                                    HELD_ON: LOST[HELD_ON] - {"U12 pin 2 (RWD_BTN_PULSE) open, reads high"} | LOST_BY_5J[HELD_ON],
                                    SWITCH_OFF: LOST[SWITCH_OFF] | {"RWD_EN_N stuck low"}}
    assert not LOST_BY_5H & moved and len(LOST_BY_5H) == 14


def test_single_faults_fire_on_the_board(sweeps):
    """c694e47 fails for each of the four that 5h protects against (the button's wire: test_chatter_fires_on_the_board)."""
    with pytest.raises(AssertionError) as e:
        _check_single_faults(sweeps["5g"])
    for kind, names in BOARD_ONLY.items():
        for name in names:
            assert f"{name}: {kind}" in str(e.value), (name, kind)


def test_single_faults_fire_on_one_limit(sweeps):
    with pytest.raises(AssertionError) as e:
        _check_single_faults(sweeps["one"])
    for name in ("U121 pin 5 (SEQ_LIT_OK) open", "U121 pin 11 (SEQ_RUN) open, reads low", "SEQ_DONE stuck low",
                 "SEQ_CLR_N stuck high", "U69 pin 3 (SEQ_RUN) open, reads high"):
        assert name in str(e.value)


@pytest.mark.parametrize("circuit,doses", [(OLD, 5), (BOARD, 0)], ids=["5g", "board"])
def test_press_while_disarmed_with_the_lit_timer_stuck(circuit, doses):
    """M4: SEQ_LIT_OK stuck high. On the board each press while disarmed is held in the Juicer and all play at
    the re-arm; the second lit timer refuses them."""
    r = rpm.Rig(circuit, seed=1, doses=4, fault=("net", "SEQ_LIT_OK", 1), armed=False)
    for k in range(5):
        r.tap(3500 * k)
    r.at(20000, r.j.rearm)
    r.run(40000)
    assert len(r.button_pulses()) == doses == len(r.j.doses)


# Either fault that leaves SEQ_RUN reading high at the one-shot
WAITING = [("net", "SEQ_RUN", 1), ("pin", "U69.3", 1)]


def _waiting(circuit, fault, n, presses, go_on, seed) -> int:
    """Our doses after a task command that comes 10 s after the last of `presses`, no others or 12 more meanwhile."""
    r = rpm.Rig(circuit, seed=seed, doses=n, fault=fault)
    for i in range(presses):
        r.tap(700 * i, 60)
    at = 700 * presses + 10000
    r.command(at)
    for i in range(12 if go_on else 0):
        r.tap(at + 150 + 700 * i, 60)
    r.run(at + 25000)
    return sum(a > r.t0 + at * MS for a, _ in r.button_pulses())


def _check_no_press_waits(circuit=None):
    for fault, n, presses, seed in itertools.product(WAITING, (1, 4, 8), (2, 5, 15), range(4)):
        got = _waiting(circuit, fault, n, presses, False, seed)
        assert not got, f"{fault}: {presses} presses at dial {n} gave {got} doses after the next task dose"


def test_no_press_waits_for_a_task_dose():
    _check_no_press_waits()


def test_no_press_waits_fires_on_the_board():
    with pytest.raises(AssertionError, match="after the next task dose"):
        _check_no_press_waits(OLD)


def test_worst_total_of_presses_that_wait():
    """The Juicer side's question 1. On the board: never more than N, however many presses came before; with 12
    more while those run, up to 19 at dial 8. With 5h: none waits, and one that opens a sequence gives N."""
    def worst(circuit, go_on):
        return {n: max(_waiting(circuit, f, n, p, go_on, s) for f in WAITING for p in (2, 5, 15) for s in range(4)) for n in (1, 4, 8)}
    assert worst(OLD, False) == {1: 1, 4: 4, 8: 8}
    assert worst(OLD, True) == {1: 12, 4: 15, 8: 19}
    assert max(worst(BOARD, False).values()) == 0
    got = worst(BOARD, True)
    assert all(got[n] <= 12 * n for n in got)               # 12 presses, each at most N
    assert got == {1: 6, 4: 12, 8: 16}


# ---------------------------------------------------------------------------
# 5h: the dark timer against the frame, and the alarm lines
# ---------------------------------------------------------------------------
def _check_dark_timer(circuit=None, values=None):
    """The Juicer side's question 2. A healthy sequence at four turns never runs U129 out. After a disarm it runs out
    before the re-arm, and nothing in the frame, its 20 ms flashes nor a 100 to 176 ms one, starts it again."""
    names = ("k4541:U129", "R387", "C296", "vcc_lit2", "vtm_lit2", "vtp_lit2", "ileak_lit2", "vf_lit2", "R386", "C295")
    for u, v, term in itertools.product((0.0, 1.0), (0.0, 1.0), (0.0, 1.0)):
        pin = {n: u if i < 3 else v for i, n in enumerate(names)} | {"terminator": term}
        for seed in range(3):
            r = rpm.Rig(circuit, values, seed=seed, doses=3, turns=4, pinned=pin)
            r.tap()
            r.run(9000)
            assert not [t for t in r.e.edges("DARK_LONG") if t > r.t0], "the dark timer ran out in a healthy sequence"
            assert len(r.j.doses) == 3
            r.at(0, r.j.disarm)
            r.at(0, r.j.rearm)
            t0 = r.e.t
            r.run(3415 + 100 + 76 * term)                   # to the end of the terminator
            assert not [t for t in r.e.edges("LIT2") if t > t0], "a flash of the frame counted as steady light"
            ran = [t for t in r.e.edges("DARK_LONG") if t > t0]
            assert len(ran) == 1 and r.e.v["DARK_LONG"], "a flash of the frame started the dark timer again"
            assert ran[0] - t0 < FRAME_DARK_MS * MS


def test_dark_timer():
    _check_dark_timer()


RAW_WITNESS = rpm.rewire(BOARD, {("U129", "6"): "WIT_LIT"}) | {"X1": ("SN74HCT14", {"1": "WIT_DARK2", "2": "WIT_LIT"})}


@pytest.mark.parametrize("circuit,values,why", [
    (RAW_WITNESS, rpm.VALUES, "started the dark timer again"),
    (BOARD, rpm.VALUES | {"R387": (50e3, 0.01)}, "ran out in a healthy sequence"),
    (BOARD, rpm.VALUES | {"C295": (1e-6, 0.3)}, "counted as steady light")],
    ids=["witness straight to it", "timer too short", "1 uF X7R"])
def test_dark_timer_fires(circuit, values, why):
    with pytest.raises(AssertionError, match=why):
        _check_dark_timer(circuit, values)


def _check_alarm_resistors(values, params) -> dict:
    """U78's pin driven to either rail, or dead and clamping a volt up: no net moves out of its logic level. No pin sees
    over 0.5 V (U78's limit when it is off) with +5V at its top. And its levels and smallest step are those the parameters
    give the firmware. Returns {pin: [(least, most) V with 0, 1, ... sources high]}."""
    for pin, volts in itertools.product(BOARD["U78"][1], (0.0, 1.0, 3.3)):
        assert not rpm.mcu_upsets(BOARD, values, pin, volts), f"U78 pin {pin} at {volts} V upsets {rpm.mcu_upsets(BOARD, values, pin, volts)}"
    m = params["mcu_status_inputs"]
    levels = rpm.alarm_levels(BOARD, values)
    for pin, got in levels.items():
        assert got[-1][1] < m["alarm_off_limit_v"], f"U78 pin {pin} sees {got[-1][1]:.3f} V"
        step = min(b[0] - a[1] for a, b in zip(got, got[1:]))
        assert step >= m["alarm_step_min_v"], f"U78 pin {pin}: two states are only {step:.3f} V apart"
        want = m["alarm_levels_v"]["unequal_sources" if len(got) == 4 else "two_sources"]
        assert all(v == pytest.approx(w, abs=1.1e-3) for v, w in zip(got, want, strict=True)), f"U78 pin {pin}: {got}, the parameters {want}"
    return levels


def test_alarm_resistors(params):
    got = _check_alarm_resistors(rpm.VALUES, params)
    assert {p: len(v) for p, v in got.items()} == {"40": 4, "41": 4, "42": 3, "43": 3}


@pytest.mark.parametrize("values,why", [
    ({"R391": (100.0, 0.01)}, "upsets"), ({"R392": (47e3, 0.01)}, "pin 40 sees"), ({"R397": (5.6e3, 0.01)}, "pin 42 sees"),
    ({"R398": (30e3, 0.01), "R400": (1e3, 0.01)}, "pin 43: two states are only"), ({"R405": (130e3, 0.01)}, "pin 40: two states are only"), ({"R394": (5.1e3, 0.01)}, "the parameters")])
def test_alarm_resistors_fire(params, values, why):
    with pytest.raises(AssertionError, match=why):
        _check_alarm_resistors(rpm.VALUES | values, params)


def test_flip_flop_rule():
    """SN74HC74, function table: PRE low sets it, over CLR; PRE released while CLR is low leaves it cleared."""
    for circuit, pre, clr, q in ((BOARD, "BTN_SET_N", "BTN_RST_N", "RWD_BTN_DEB"),):
        r = rpm.Rig(circuit, seed=0)
        r.e.stick(clr, 0)
        r.e.stick(pre, 0)
        r.run(1)
        assert r.e.v[q] == 1
        r.e.stick(pre, 1)
        r.run(1)
        assert r.e.v[q] == 0


# ---------------------------------------------------------------------------
# 5h: the button's wires, and the remote on J5
# ---------------------------------------------------------------------------
def _no_press(fit, seed, act) -> int:
    r = rpm.Rig(seed=seed, doses=2, fit=fit)
    act(r)
    r.run(9000)
    return len(r.j.request_from)


def _chatter(r, on, off, seed, until_ms, start_ms=100.0):
    """`on` and `off` by turns, 0.5 to 700 ms each."""
    rng, t = random.Random(seed), start_ms
    while t < until_ms:
        r.at(t, on)
        t += rng.choice((0.5, 3, 12, 40, 150, 700))
        r.at(t, off)
        t += rng.choice((0.5, 3, 12, 40, 150, 700))


PROPER = ("cap", "remote", "only B")            # what a careful person can leave on J5 with the panel working


def test_no_press_no_dose_with_any_lead_fault():
    for fit, name, seed in itertools.product(PROPER, rpm.LEAD_FAULTS, range(6)):
        def steady(r):
            r.at(100, r.c.contacts.fault, name)

        def chatter(r):
            _chatter(r, lambda: r.c.contacts.fault(name), lambda: r.c.contacts.fault(name, False), seed, 6000)
        for act in (steady, chatter):
            assert not _no_press(fit, seed, act), f"{fit}, {name}, {act.__name__}, seed {seed}: a dose with no press"


def _set_fit(r, fit):
    r.c.contacts.fit = fit
    r.c.contacts.change()


def test_no_press_no_dose_whatever_is_plugged_in():
    """From any fitting to any other while the box runs, by way of nothing at all and straight. Two things are a
    press: a cable from J5A to J5B, since that is what the remote's press does, and a remote with NO and NC exchanged
    inside, whose rest is one."""
    gave = set()
    for a, b, seed in itertools.product(rpm.Contacts.FITS, rpm.Contacts.FITS, range(3)):
        def swap(r):
            r.at(100, _set_fit, r, "none")
            r.at(900, _set_fit, r, b)

        def straight(r):
            _chatter(r, lambda: _set_fit(r, b), lambda: _set_fit(r, a), seed, 5000)
        for act in (swap, straight):
            if _no_press(a, seed, act):
                gave.add(b if a not in ("jumper", "miswired") else a)
    assert gave == {"jumper", "miswired"}


# doses for three presses 6 s apart: (of the panel button, of the remote)
FITS = {"cap": ((2, 2, 2), (0, 0, 0)), "none": ((2, 0, 0), (0, 0, 0)), "remote": ((2, 2, 2), (2, 2, 2)),
        "only A": ((2, 0, 0), (0, 0, 0)), "only B": ((2, 2, 2), (0, 0, 0)), "swapped": ((0, 0, 0), (2, 0, 0)),
        "cap on A": ((0, 0, 0), (0, 0, 0)), "two-wire on A": ((2, 2, 2), (0, 0, 0)),
        "two-wire on A, no cap": ((2, 0, 0), (0, 0, 0)), "two-wire on B": ((2, 0, 0), (0, 0, 0)),
        "jumper": ((0, 0, 0), (0, 0, 0)), "miswired": ((0, 0, 0), (2, 2, 2))}


def _presses(circuit, fit, who, seed, act=None, hold_ms=80) -> tuple:
    r = rpm.Rig(circuit, seed=seed, doses=2, **({"fit": fit} if fit else {}))
    if act:
        act(r)
    for k in range(3):
        r.tap(2000 + 6000 * k, hold_ms, who)
    r.run(21000)
    at = [(t - r.t0) / MS for t in r.j.request_from]
    assert not [t for t in at if t < 2000], "a dose with no press"
    return tuple(sum(2000 + 6000 * k <= t < 8000 + 6000 * k for t in at) for k in range(3))


def test_what_each_fitting_does():
    assert set(FITS) == set(rpm.Contacts.FITS)
    for fit, want in FITS.items():
        for who, w in zip(("panel", "remote"), want):
            for seed in range(8):
                # miswired, its press is a release, which takes up to 89 ms to be read
                assert _presses(None, fit, who, seed, hold_ms=300 if fit == "miswired" else 80) == w, f"{fit}, {who}, seed {seed}"


def test_a_press_with_any_lead_fault_gives_at_most_n():
    for fit, who, name, seed in itertools.product(("cap", "remote"), ("panel", "remote"), rpm.LEAD_FAULTS, range(3)):
        got = _presses(None, fit, who, seed, lambda r: r.at(100, r.c.contacts.fault, name))
        assert max(got) <= 2, f"{fit}, {who}, {name}: {got}"


def _held_with_chatter(circuit, seed, wire) -> int:
    """The button held 20 s at dial 2 while one of its wires opens and closes."""
    r = rpm.Rig(circuit, seed=seed, doses=2)
    r.at(0, r.c.press)
    if circuit is OLD:
        on, off = r.c.release, r.c.press
    else:
        on, off = (lambda: r.c.contacts.fault(wire)), (lambda: r.c.contacts.fault(wire, False))
    _chatter(r, on, off, seed, 18000)
    r.at(20000, r.c.release)
    r.run(26000)
    return len(r.button_pulses())


OPENS = [n for n, what in rpm.LEAD_FAULTS.items() if what[0] == "cut" and "remote" not in n and "D61" not in n]


def test_chatter_on_a_held_buttons_wire():
    """5h's first fault: any one wire of the panel's three opening and closing while the button is held is one press."""
    assert len(OPENS) == 3
    for wire, seed in itertools.product(OPENS, range(12)):
        assert _held_with_chatter(BOARD, seed, wire) == 2, f"{wire}, seed {seed}"


def test_chatter_fires_on_the_board():
    got = [_held_with_chatter(OLD, seed, "") for seed in range(12)]
    assert min(got) >= 6, got                               # three sequences or more for one press


def _more_than_n(fit, who, name) -> bool:
    """Whether a button held 18 s gives more than N while a lead fault comes and goes."""
    for seed in range(6):
        r = rpm.Rig(seed=seed, doses=2, fit=fit)
        r.at(0, r.c.press, who)
        _chatter(r, lambda: r.c.contacts.fault(name), lambda: r.c.contacts.fault(name, False), seed, 18000)
        r.at(20000, r.c.release, who)
        r.run(26000)
        if len(r.button_pulses()) > 2:
            return True
    return False


def test_a_held_button_grounded_by_turns_is_a_residual():
    """What a changeover switch cannot tell from its own release: held down, its live side touching ground and letting
    go is a release and a press. Each gives N, never more. The live side is RWD_BTN and the held button's common, and
    ground is also the other button's common, at rest. These, and no other lead fault."""
    got = {(fit, who, name) for fit, who in (("cap", "panel"), ("remote", "panel"), ("remote", "remote"))
           for name in rpm.LEAD_FAULTS if _more_than_n(fit, who, name)}
    panel = {"NO to ground", "panel common to ground", "remote leads A and B together", "panel common to remote lead B"}
    remote = {"NO to ground", "remote lead B to ground", "NO to panel common", "panel common to remote lead B"}
    assert got == {(f, "panel", n) for f in ("cap", "remote") for n in panel} | {("remote", "remote", n) for n in remote}


def _wired(lead, seed, live=False, fit="cap", **kw):
    """A box whose panel button is wired as `lead`, from power-up or plugged in while it runs."""
    r = rpm.Rig(seed=seed, doses=2, fit=fit, settle_ms=1)

    def wire():
        r.c.contacts.lead = lead
        r.c.contacts.change()
    r.at(1400 if live else 0, wire)
    r.run(1300)
    r.t0 = r.e.t
    return r


# J4's holes in the order NO, ground, common: doses for three presses 6 s apart, from power-up
J4_GIVES = {"right": (2, 2, 2), "reversed": (2, 0, 0), "one along": (0, 0, 0), "one back": (0, 0, 0)}


def _check_j4(fits):
    for name, seed, live in itertools.product(fits, range(6), (False, True)):
        r = _wired(rpm.Contacts.J4_FITS.get(name, name), seed, live)
        r.run(9000)
        assert not r.j.request_from, f"{name}, live {live}, seed {seed}: a dose with no press"
        for k in range(3):
            r.tap(6000 * k, 300)
        t0 = r.e.t
        r.run(20000)
        got = tuple(sum(6000 * k <= (t - t0) / MS < 6000 * (k + 1) for t in r.j.request_from) for k in range(3))
        assert max(got) <= 2
        assert live or name not in J4_GIVES or got == J4_GIVES[name], f"{name}, seed {seed}: {got}"


def test_j4_put_on_wrongly():
    """Reversed or one hole along: no dose without a press, and a button that is dead by its second press."""
    _check_j4(J4_GIVES)


def test_j4_fires_with_the_common_in_the_middle():
    """The order NO, common, NC: reversed, the button rests as pressed."""
    with pytest.raises(AssertionError, match="a dose with no press"):
        _check_j4([rpm.Contacts.J4_FITS["NO and NC exchanged"]])


def _bring_up(r, who, times=2) -> bool:
    """The bench check of a button: hold it 5 s at dial 2, twice. Each time the doses must start within 100 ms, while it
    is held, and none may come on or after its release."""
    t0 = r.e.t
    for k in range(times):
        r.tap(500 + 12000 * k, 5000, who)
    r.run(12000 * times)
    at = [[a for a in ((t - t0) / MS - 12000 * k for t in r.j.request_from) if 0 < a < 12000] for k in range(times)]
    return all(len(a) == 2 and 500 < a[0] < 600 and a[-1] < 5500 for a in at)


def test_bring_up_check_of_each_button():
    """It passes a right one and no other. NO and NC exchanged gives exactly N a press, so counting doses is not enough;
    J4 reversed passes one hold, so one is not enough."""
    assert _bring_up(_wired(rpm.Contacts.J4_FITS["reversed"], 0), "panel", times=1)
    for seed in range(6):
        for name, lead in rpm.Contacts.J4_FITS.items():
            assert _bring_up(_wired(lead, seed), "panel") == (name == "right"), (name, seed)
        for fit in rpm.Contacts.FITS:
            assert _bring_up(_wired("APG", seed, fit=fit), "remote") == (fit == "remote"), (fit, seed)


def test_exchanged_no_and_nc_bring_the_first_fault_back():
    """Why the check matters: such a button, untouched, gives doses while its wire touches ground on and off."""
    for lead, some in (("GPA", True), ("APG", False)):
        got = []
        for seed in range(6):
            r = _wired(lead, seed)
            _chatter(r, lambda: r.c.contacts.fault("NO to ground"), lambda: r.c.contacts.fault("NO to ground", False), seed, 18000)
            r.run(24000)
            got.append(len(r.j.request_from))
        assert min(got) >= 6 if some else max(got) == 0, (lead, got)


def test_panel_button_and_remote_together():
    """The Juicer side's question 3: either first, together, one pressed and let go while the other is held, and
    let go in either order: one sequence of N for one overlapping press."""
    for seed, (first, other) in itertools.product(range(6), (("panel", "remote"), ("remote", "panel"))):
        for gap, held in itertools.product((0.0, 0.3, 2.0, 5.0, 20.0, 45.0, 150.0, 2500.0), (60.0, 400.0, 6000.0)):
            for order in ("first out first", "last out first", "together", "tapped three times"):
                r = rpm.Rig(seed=seed, doses=3, fit="remote")
                r.at(0, r.c.press, first)
                r.at(gap, r.c.press, other)
                end = gap + held
                if order == "tapped three times":
                    for k in range(3):
                        r.at(end + 200 * k, r.c.release, other)
                        r.at(end + 200 * k + 100, r.c.press, other)
                    end += 700
                out = {"first out first": (0, 30), "last out first": (30, 0), "together": (0, 0)}.get(order, (0, 300))
                r.at(end + out[0], r.c.release, first)
                r.at(end + out[1], r.c.release, other)
                r.run(end + 8000)
                assert len(r.button_pulses()) == 3, f"seed {seed}, {first} then {other} after {gap} ms, held {held}, {order}"
                assert not r.e.v["RWD_BTN_DEB"]


def test_lead_figures():
    """Long leads, static, a charged cable, a 50 ohm cap and a remote whose shield is off ground."""
    val = {ref: x for ref, (x, _t) in rpm.VALUES.items()}
    c = val["C293"] * (1 - rpm.VALUES["C293"][1])
    assert 30 * 100e-12 / c < 0.005                         # 30 m of coax
    assert 1.6 < 150e-12 * 8000 / c < 1.8                   # a person: IEC 61000-4-2, 8 kV, V on the capacitor
    # 30 m of coax charged to 1 kV, plugged onto a wire already at 5 V
    over = 30 * 100e-12 * 1000 / c
    assert 4.2 < over < 4.4
    # a line that rings can put twice that on the capacitor: 13.6 V, on 16 V parts. U13 behind 1k: 20 mA is its input
    # clamp's limit. No clamp diode at J5, so nothing ties the jack to +5V
    peak = 5.0 + 2 * over
    assert 13.4 < peak < 13.7 < 16
    low = val["R401"] * 0.99
    assert 0.007 < (peak - 4.75 - 0.5) / low < 0.009
    # a 24 V supply plugged into J5 by mistake: U13 survives (under 20 mA), the 16 V capacitors are over their rating
    assert (24 - 4.75 - 0.5) / low < 0.020 and 24 > 16
    # the levels: pressed, with both pull-downs and the 1k; at rest, with U13's leakage; and a 50 ohm terminator as the cap
    up, down = val["R380"], 1 / (1 / val["R24"] + 1 / val["R382"])
    assert 4.75 * down / (up + down) - (rpm.VTP_HCT14[1] + 0.75) > 1.0
    assert 1e-6 * (val["R24"] + val["R401"]) < rpm.VTM_HCT14[0] / 2
    assert 5.25 * 50 / (50 + val["R381"]) < 0.12
    # RWD_BTN is pulled down on the board, not at the remote: a shield off ground moves only the common
    assert rpm.VTP_HCT14[0] + 0.35 > 1.5                    # its volts before it even reads as not at rest
    assert 5.25 / up < 0.0025


def test_small_resistors_of_5h(params):
    """M3 to M5: edges into gates (500 ns at 4.5 V, 10 to 90 %), U72's load, and D56's low level into U10."""
    val = {ref: x for ref, (x, _t) in rpm.VALUES.items()}
    assert 2.2 * val["R383"] * rpm.C_OR < 500e-9 < 2.2 * val["R390"] * rpm.C_CLAMP      # the second is a known exception:
    # LOCK2_CLR_N rises in 1.3 us, into a clear, with U128's clock still; U102 cannot sink a stiffer R390.
    # So is RWD_DLVR_TX2's fall, into U10: 44 ns/V at 30 pF, where AHCT541 asks for 20. A few ns of chatter as the
    # light ends, far under the Juicer's 55 us filter
    slope = 1e9 * val["R389"] * rpm.C_CLAMP * math.log(2.0 / 0.8) / (2.0 - 0.8)
    assert 40 < slope < 60
    assert 5.25 * (1 / rpm.VALUES["R377"][0] + 1 / 13e3) / 0.99 * 1e3 > params["reward_enable"]["lm339b_isink_at_vol_ma"] / 2
    assert (5.25 - 0.35) / val["R385"] < 8e-3               # U72, AHCT541
    ma = (5.25 - 0.4) / val["R389"] * 1e3
    low = 0.33 * ma / 4 + 0.32 + 0.08 * (ma - 1) / 9        # U128's VOL at 4 mA, 85 C; BAT54S 0.32 V at 1 mA, 0.40 at 10
    assert 2.0 < ma < 2.4 and low < 0.55                    # U10's VIL is 0.8


def _check_unseen_dose_ends_it(circuit=None):
    """C2: a dead reward fiber, or a witness stuck lit: one command, and the sequence ends."""
    for seed, kind in itertools.product(SEEDS, ("reward_cut", "witness_stuck_lit")):
        r = _rig(circuit, seed=seed, doses=8, **{kind: True})
        r.tap()
        r.run(15000)
        assert len(r.button_pulses()) == 1, f"seed {seed}, {kind}: {len(r.button_pulses())} commands"
        assert not r.e.v["SEQ_RUN"], f"seed {seed}, {kind}: the sequence never ended"


def test_unseen_dose_ends_it():
    _check_unseen_dose_ends_it()


def test_unseen_dose_ends_it_fires_without_the_step_timer():
    with pytest.raises(AssertionError, match="never ended"):
        _check_unseen_dose_ends_it(NO_STEP_TIMER)


def _check_interruption_drops_the_rest(circuit=None):
    """C3: a jam, a PRIME or PURGE, and an ARM_SW disarm that freezes the dose, at any point of a step,
    each re-armed as soon as the Juicer can: no command after it, ever."""
    for seed, turns in itertools.product(SEEDS, (1, 4)):
        r = _rig(circuit, seed=seed, doses=6, turns=turns, stall_at=2)
        r.tap()
        r.run(1192 * turns / 4 + 600 + 200)                 # into the second dose, stalled
        r.at(0, r.j.rearm)
        r.run(20000)
        assert len(r.button_pulses()) == 2, f"seed {seed}: {len(r.button_pulses())} commands around a jam"
        for prime, at in itertools.product((True, False), (0.02, 2.0, 100.0, 297.0 * turns + 50, 297.0 * turns + 330)):
            r = _rig(circuit, seed=seed, doses=6, turns=turns)
            r.tap()
            r.at(at, lambda r=r, p=prime: r.j.disarm(prime=p))
            r.at(at, r.j.rearm)
            r.run(25000)
            late = [a for a, _ in r.button_pulses() if a > r.t0 + (at + 10) * MS]
            assert not late, f"seed {seed}: {len(late)} commands after a disarm at {at} ms (prime {prime}, {turns} turns)"


def test_interruption_drops_the_rest():
    _check_interruption_drops_the_rest()


def test_interruption_drops_the_rest_fires_without_the_step_timer():
    with pytest.raises(AssertionError, match="commands (around|after)"):
        _check_interruption_drops_the_rest(NO_STEP_TIMER)


def test_enable_loss_drops_the_rest():
    """C3: RWD_EN_N lost for 5 us at any point: the sequence is over, and no press works for A6's time."""
    for seed, at in itertools.product(SEEDS, (1.0, 200.0, 500.0, 900.0)):
        r = rpm.Rig(seed=seed, doses=6)
        r.tap()
        r.at(at, r.e.set, "RWD_EN_OK", 0)
        r.at(at + 0.005, r.e.set, "RWD_EN_OK", 1)
        r.tap(at + 200)
        r.run(12000)
        assert not [a for a, _ in r.button_pulses() if a > r.t0 + (at + 0.1) * MS], f"seed {seed}, {at} ms"


def _check_presses_in_a_sequence(circuit=None):
    """C4: a press anywhere in a sequence neither restarts, extends, ends nor queues one."""
    for seed in SEEDS:
        for at in (20.0 + 77.0 * seed, 650.0, 1100.0, 1700.0):
            r = _rig(circuit, seed=seed, doses=4)
            r.tap(0, 20)                                    # 5h reads the contact 1.5 to 6 ms after it starts to move
            for k in range(3):
                r.tap(max(at, 100) + 160 * k, 5)
            r.run(12000)
            assert len(r.button_pulses()) == 4, f"seed {seed}: presses at {at} ms made {len(r.button_pulses())} commands of 4"


def test_presses_in_a_sequence():
    _check_presses_in_a_sequence()


@pytest.mark.parametrize("circuit", [RELOAD_ON_PRESS, NO_HOLD_OF_RUN], ids=["reload on press", "run not held"])
def test_presses_in_a_sequence_fire(circuit):
    with pytest.raises(AssertionError, match="commands of 4"):
        _check_presses_in_a_sequence(circuit)


def _check_dial_turned(circuit=None):
    """C5: the dial turned at any time, with or without a press beside it: at most the larger setting. With
    no second press, exactly the setting at the press."""
    rng = random.Random(5)
    for again, seed in itertools.product((True, False), range(16)):
        a, b = rng.randint(3, 8), rng.randint(1, 8)         # 3 or more: still running at the second press
        r = _rig(circuit, seed=seed, doses=a)
        r.tap(0, 400)
        for k in range(6):                                  # contacts making and breaking on the way
            r.at(300 + k * 700, r.c.dial_code, rng.randrange(8) & max(a - 1, b - 1))
        r.at(4600, r.c.dial, b)
        if again:
            r.tap(900, 30)
            r.tap(1500, 30)
        r.run(20000)
        got = len(r.button_pulses())
        assert got <= max(a, b), f"seed {seed}: dial {a} to {b} gave {got}, more than the larger setting"
        assert again or got == a, f"seed {seed}: dial {a} to {b} gave {got}, not {a}"


def test_dial_turned():
    _check_dial_turned()


def test_dial_turned_fires_on_a_live_count():
    with pytest.raises(AssertionError, match="more than the larger setting"):
        _check_dial_turned(RELOAD_ON_PRESS)


def test_dial_faults():
    """C5: every setting with any one line open or shorted, the common open, and every contact open
    (between detents): 1 to 8 doses. An open line never adds a dose."""
    for n in range(1, 9):
        cases = [({b: lvl}, b, lvl) for b in "124" for lvl in (0, 1)] + [({b: 1 for b in "124"}, "C", 1)]
        for fault, line, lvl in cases:
            r = rpm.Rig(seed=n, doses=n)
            r.c.line_fault = fault
            r.c.dial(n)
            r.tap()
            r.run(12000)
            got = len(r.button_pulses())
            code = n - 1
            for b, v in fault.items():
                code = code & ~int(b) if v else code | int(b)
            assert got == code + 1 <= 8, f"dial {n}, line {line} at {lvl}: {got}"
            assert got <= n if lvl else got >= n


# ---------------------------------------------------------------------------
# C6: a command during a sequence
# ---------------------------------------------------------------------------
def _command_case(seed, turns, at_ms, n=3, **kw) -> rpm.Rig:
    r = rpm.Rig(seed=seed, doses=n, turns=turns, **kw)
    r.tap()
    r.command(at_ms)
    r.run(n * (1192 * turns / 4 + 600) * 2 + 4000)
    return r


def test_command_inside_the_pulse_merges():
    """One light pulse, one dose for the two; RWD_CMD and RWD_DLVR show it."""
    for seed in SEEDS:
        r = rpm.Rig(seed=seed, doses=3)                     # 5h: the press is read up to 4 ms after the contact
        on = []
        r.e.listen["RWD_BTN_PULSE"].append(lambda _n, v, r=r: v and not on and (on.append(1), r.command(1.0)))
        r.tap()
        r.run(3 * 1192 + 4000)
        assert len(r.button_pulses()) == 3 and len(r.lights()) == 3 and len(r.j.doses) == 3
        assert len([t for t in r.e.edges("RWD_CMD") if t > r.t0]) == 1
        assert len([t for t in r.e.edges("RWD_DLVR") if t > r.t0]) == 3


def test_command_during_or_after_a_button_dose():
    """After the pulse: the command's own light and dose. At one turn the sequence always completes, and at
    four turns the longer step may end it early; never more than N of ours."""
    ended = {}
    for turns in (1, 2, 3, 4):
        for seed, where in itertools.product(SEEDS, ("during", "between")):
            at = 150.0 if where == "during" else 297.0 * turns + 200
            r = _command_case(seed, turns, at)
            ours = len(r.button_pulses())
            assert 1 <= ours <= 3 and len(r.lights()) == ours + 1 and len(r.j.doses) == ours + 1
            assert r.j.max_queue <= 1
            ended.setdefault((turns, where), []).append(ours < 3)
    assert not any(ended[1, "during"] + ended[1, "between"])
    assert not any(ended[2, "during"])
    assert any(ended[4, "during"]) and any(ended[4, "between"])


def test_a_stream_of_commands_ends_the_sequence():
    """wl-xcon pacing doses back to back never leaves the witness lit for A6's time: the rest is dropped."""
    for seed in SEEDS:
        r = rpm.Rig(seed=seed, doses=5)
        r.tap()
        for k in range(12):
            r.command(20 + 352 * k)
        r.run(15000)
        assert len(r.button_pulses()) == 1 and len(r.j.doses) == 13


def test_command_path_is_never_blocked():
    """A4, C6: RWD_DLVR and the light follow every command, whatever the button does: fuzzed. Never more
    than N button pulses a press; never a runt; at most one of ours waiting in the Juicer."""
    rng = random.Random(99)
    for seed in range(60):
        n, turns = rng.randint(1, 8), rng.randint(1, 4)
        r = rpm.Rig(seed=seed, doses=n, turns=turns)
        t, cmds = 0.0, []
        while t < 25000:
            t += rng.choice((7, 60, 360, 900, 3000)) * rng.uniform(0.8, 1.5)
            r.command(t)
            cmds.append(r.t0 + t * MS)
        r.tap(rng.uniform(0, 10000), rng.uniform(1, 8000))
        if rng.random() < 0.5:
            at = rng.uniform(0, 12000)
            r.at(at, lambda r=r: r.j.disarm(prime=False))
            r.at(at + rng.uniform(0, 500), r.j.rearm)
        r.run(40000)
        assert len(r.button_pulses()) <= n, f"seed {seed}"
        _full_pulses(r)
        for c in cmds:
            assert any(a <= c + 0.5 and b >= c + 1.0 * MS for a, b in r.lights()), f"seed {seed}: a command was blocked"


# ---------------------------------------------------------------------------
# B: the lockout
# ---------------------------------------------------------------------------
RAIL_TOP, WEAK = rpf.RAIL_TOP, rpf.WEAK


def _dips(params) -> list[tuple[str, float, float, float, float]]:
    """(rail, depth V, fall V/ms, held us, rise V/ms). Falls to 150 V/ms: 6 times +5V's design slew (23.3), 1.6 times +3V3's."""
    trip = params["reward_enable"]["trip_v"]
    out = []
    for rail, top in RAIL_TOP.items():
        lo, hi = trip[rail]
        for depth in (hi, (lo + hi) / 2, lo - 0.02, lo - 0.2, 0.6 * top, 0.39 * top, 0.2 * top, 0.0):
            for fall, rise in ((20.0, 20.0), (100.0, 300.0), (150.0, 290.0)):
                for held in (0.0, 5.0, 60.0, 400.0):
                    out.append((rail, depth, fall, held, rise))
    return out



def _dip_rig(circuit, params, seed, dip, clear=None, lit_ms=0.02) -> rpm.Rig:
    rail, depth, fall, held, rise = dip
    r = rpm.Rig(circuit, rpm.TODAY_VALUES if circuit is rpm.TODAY else None, seed=seed, params=params, settle_ms=800.0,
                pinned=WEAK if seed % 2 else None)
    r.en.clear = clear
    r.at(0, r.en.set_cmd, 1)                                # one command, high through the dip
    r.run(lit_ms)
    r.at(0, r.en.dip, {rail: rpm.dip_wave(RAIL_TOP[rail], depth, fall, held, rise)})
    return r


def _check_lockout(params, circuit=None, clear=None, every=1):
    """B1, B2: one command held high through every dip: the light comes on once. Then a new command lights it."""
    killed = 0
    for i, dip in enumerate(_dips(params)[::every]):
        r = _dip_rig(circuit, params, i, dip, clear)
        r.run(5)
        assert len(r.lights()) == 1, f"{dip}: the light came on {len(r.lights())} times for one command"
        killed += r.lights()[0][1] < r.e.t
        r.at(0, r.en.set_cmd, 0)
        r.at(6, r.en.set_cmd, 1)
        r.run(10)
        assert len(r.lights()) == 2, f"{dip}: a new command did not light it"
    return killed


def test_lockout(params):
    assert _check_lockout(params) > 100                     # most of these dips do cut the pulse


def test_lockout_fires_on_todays_circuit(params):
    with pytest.raises(AssertionError, match="times for one command"):
        _check_lockout(params, rpm.TODAY)


# The lockout's own faults, as the board's nets and pins are called; 5h's own follow
LOCKOUT_LOST = [("net", "RWD_EN_OK", 1), ("net", "RWD_LOCK_Q", 1), ("pin", "U120.1", 1), ("pin", "U120.4", 0),
                ("package", "U120", 1), ("pin", "U122.1", 1)]
LOCKOUT2_LOST = [("net", "EN_OK2", 1), ("net", "LOCK2_CLR_N", 1), ("net", "RWD_LOCK2_Q", 1), ("pin", "U128.13", 1),
                 ("pin", "U128.10", 0), ("package", "U126", 0), ("pin", "D56.3", 1), ("pin", "D57.3", 1)]


def _second_requests(params, circuit, fault, every=7) -> tuple[int, int]:
    """One command held high through every `every`th dip: (dips after which the Juicer counted it twice, dips)."""
    twice, dips = 0, list(enumerate(_dips(params)))[::every]
    for i, (rail, depth, fall, held, rise) in dips:
        r = rpm.Rig(circuit, seed=i, params=params, settle_ms=800.0, pinned=WEAK if i % 3 else None, fault=fault)
        r.at(0, r.en.set_cmd, 1)
        r.run(0.6)                                          # the Juicer has counted the first
        r.at(0, r.en.dip, {rail: rpm.dip_wave(RAIL_TOP[rail], depth, fall, held, rise)})
        r.run(5)
        twice += len(r.j.request_from) > 1
    return twice, len(dips)


def test_lockout_with_a_fault_behind_the_enable(params):
    """5h's fourth fault, for the lockouts' own parts; test_lockout_with_a_fault_ahead_of_it has the enable's. On the board, each of the lockout's own faults gives a second dose after most dips and
    nothing else shows it. With the second lockout none does, but for a few dips with RWD_EN_OK stuck high: U104
    opens and closes again without RWD_EN_N falling to the inverter's threshold, the clear that is left."""
    for fault in LOCKOUT_LOST:
        twice, dips = _second_requests(params, OLD, fault)
        assert twice > dips / 2, (fault, twice)
        assert _second_requests(params, BOARD, fault)[0] <= (1 if fault[1] == "RWD_EN_OK" else 0), fault
    for fault in LOCKOUT2_LOST:
        assert _second_requests(params, BOARD, fault)[0] == 0, fault


def test_lockout_with_a_fault_ahead_of_it(params):
    """What remains: both lockouts are cleared from RWD_EN_N, so a fault in what makes it defeats both. +5V alone is
    covered twice, by U102 and U105."""
    for name in rpm.ENABLE_FAULTS:
        fault = ("net", "RWD_EN_N", 1) if name == "RWD_EN_N stuck high" else ("enable", name)
        got = rpf.run(BOARD, fault, "dip", 1, None)["extra"]
        assert got == (name in AHEAD), (name, got)


@pytest.mark.parametrize("rail,name", [("+5V_FIB", "+5V_FIB trip never fires"), ("+3V3", "+3V3 trip never fires"),
                                       ("+5V_FIB", "U102 dead: its outputs never pull low"), ("+5V_FIB", "RWD_EN_N stuck high"),
                                       ("+3V3", "RWD_EN_OK stuck high"), ("+5V", None), ("+5V_FIB", None), ("+3V3", None)])
def test_bring_up_check_of_the_lockouts(params, rail, name):
    """The check at the bench: RWD_CMD held high, one rail at a time taken 0.5 V under its trip for 1 ms and back. Both
    lockouts must be low after it. A healthy board passes on every rail; each fault ahead of the lockouts fails."""
    fault = None if name is None else ("net", name.split()[0], 1) if name.startswith("RWD_") else ("enable", name)
    for seed in range(6):
        r = rpm.Rig(seed=seed, params=params, fault=fault)
        r.at(0, r.en.set_cmd, 1)
        r.run(2)
        assert r.e.v["RWD_LOCK_Q"] and r.e.v["RWD_LOCK2_Q"]
        r.at(0, r.en.dip, {rail: rpm.dip_wave(RAIL_TOP[rail], params["reward_enable"]["trip_v"][rail][0] - 0.5, 20.0, 1000.0, 20.0)})
        r.run(6)
        assert (not r.e.v["RWD_LOCK_Q"] and not r.e.v["RWD_LOCK2_Q"]) == (name is None), (seed, name)


def test_lockout_fires_on_a_clear_under_the_switchs_threshold(params):
    """An HCT14 on RWD_EN_N (VT- as low as 0.5 V): U104 opens and closes again with the flip-flop still set."""
    with pytest.raises(AssertionError, match="times for one command"):
        _check_lockout(params, OLD, clear=0.5)


def _check_one_request(params, falls, lit_ms, circuit=None, seeds=4):
    """Residual 2, on the Juicer's own filter: +5V collapses, back at a rate the supply can make (to 300 V/ms).
    One command makes one request, at every corner of the filter."""
    relights, closest = 0, rpm.INF
    for seed, fall, depth, (held, rise) in itertools.product(range(seeds), falls, (0.8, 1.5, 1.8, 1.95),
                                                             ((0.0, 20.0), (20.0, 20.0), (40.0, 100.0), (60.0, 300.0))):
        r = _dip_rig(circuit, params, seed, ("+5V", depth, fall, held, rise), lit_ms=lit_ms)
        r.run(2)
        assert not r.e.v["LIGHT"]
        if len(r.lights()) > 1:
            relights += 1
            closest = min(closest, rpm.filter_shortfall(r.lights()))
    assert closest > 0, f"a second request: the relight was {-closest:.1f} us longer than it takes"
    return relights, closest


def test_collapse_up_to_200_v_per_ms(params):
    for circuit in (OLD, BOARD):
        assert _check_one_request(params, (150.0, 200.0), 0.08, circuit) == (0, rpm.INF)     # the light never comes back


def test_collapse_after_the_filter_has_settled(params):
    """Any collapse from 250 us after the command's start: it relights, and the Juicer does not count it."""
    for circuit, falls, seeds in ((OLD, (300.0, 1000.0, 5000.0), 4), (BOARD, (1000.0, 5000.0), 12)):
        relights, closest = _check_one_request(params, falls, 0.23, circuit, seeds)
        assert relights and closest > 5.0


@pytest.mark.parametrize("circuit,falls,seeds", [(OLD, (300.0, 1000.0), 4), (BOARD, (1000.0,), 12)], ids=["5g", "board"])
def test_collapse_inside_the_filters_delay_is_a_residual(params, circuit, falls, seeds):
    """The residual itself, so that it is not forgotten: over 200 V/ms, 70 to 190 us after the command's start,
    the first light is cut just as the Juicer counts it and the relight can count again. Accepted by the user for 5h,
    which has it more seldom: the second lockout must wake set as well."""
    with pytest.raises(AssertionError, match="a second request"):
        _check_one_request(params, falls, 0.08, circuit, seeds)


def test_juicer_filter():
    """The filter model against the Juicer draft 2.3: nothing under 54.9 us, 1 ms always, within 238 us."""
    assert rpm.filter_shortfall([(0, 1000), (3000, 3054.8)]) > 0 > rpm.filter_shortfall([(0, 1000), (3000, 3080)])
    for u in (0.0, 1.0):
        lit = [rpm.InputFilter(rpm.Corner(random.Random(0), dict(zip(("jv5", "jdrop", "jtl", "jvp", "jvm"), c)), u)).turn(0, 1)
               for c in itertools.product((0.0, 1.0), repeat=5)]
        assert 54.9 <= min(lit) and max(lit) <= 238


def _check_clear_margins(params, values, leak_ua=0.0) -> dict:
    """The clear is asserted at any RWD_EN_N at which U104 might not be on, and released at any it has
    when every rail is over its trip."""
    en, sw, t = params["reward_enable"], params["tps22918"], params["reward_enable"]["on_divider_tol"]
    r1, r2, r3 = (values[r][0] for r in ("R378", "R339", "R340"))
    err = (en["vref_err_mv"] + en["lm339b_vio_mv"]) / 1e3
    lo, hi = 1 - t, 1 + t
    v_on = sw["vih_on_min_v"] * (1 + (r1 + r2) * hi / (r3 * lo)) + sw["ion_leak_max_ua"] * 1e-6 * (r1 + r2) * hi
    clr_lo = (en["vref_v"] - err) * (1 + r1 * lo / ((r2 + r3) * hi))
    clr_hi = (en["vref_v"] + err) * (1 + r1 * hi / ((r2 + r3) * lo))
    low = (r1 + r2 + r3) * lo
    top = low / (low + 150e3 * hi)
    steady = top * en["trip_v"]["+5V"][1] - leak_ua * 1e-6 * top * 150e3 * hi     # an input drawing on the settled node
    assert clr_lo - v_on >= 0.1, f"cleared under {clr_lo:.3f} V, but U104 may be off up to {v_on:.3f} V"
    assert steady - clr_hi >= 0.1, f"released over {clr_hi:.3f} V, but RWD_EN_N settles at {steady:.3f} V"
    return {"u104_on_by": v_on, "clear": (clr_lo, clr_hi), "steady": steady}


def test_clear_margins(params):
    got = _check_clear_margins(params, rpm.VALUES_5G)
    assert [round(x, 2) for x in (got["u104_on_by"], *got["clear"], got["steady"])] == [2.04, 2.24, 2.31, 2.61]
    got = _check_clear_margins(params, rpm.VALUES, leak_ua=1.0)      # 5h: U126 pin 5, +-1 uA
    assert round(got["steady"], 2) == 2.52 and round(got["steady"] - got["clear"][1], 2) == 0.21
    with pytest.raises(AssertionError, match="settles at"):
        _check_clear_margins(params, rpm.VALUES, leak_ua=3.0)


def test_clear_margins_fire_without_the_tap(params):
    with pytest.raises(AssertionError, match="U104 may be off"):
        _check_clear_margins(params, rpm.VALUES_5G | {"R378": (0.0, 0.01), "R339": (100e3, 0.01)})


def _check_enable_ok_edge(params, r_pull: float, r_diode: float = rpm.VALUES["R390"][0]):
    """M1: RWD_EN_OK through its pull-up into three CMOS inputs and the open collector: under the 74HC's 500 ns
    (4.5 V, 10 to 90 %) at 50 pF [engineering judgment]; and U102 sinks it inside its VOL row."""
    rise_ns = 2.2 * r_pull * 1.01 * 50e-12 * 1e9
    sink_ma = 5.25 * (1 / r_pull + 1 / r_diode) / 0.99 * 1e3    # 5h: and EN_OK2's, through R390 and D57
    assert rise_ns < 500, f"RWD_EN_OK rises in {rise_ns:.0f} ns"
    assert sink_ma < params["reward_enable"]["lm339b_isink_at_vol_ma"] / 2, f"U102 sinks {sink_ma:.2f} mA"


def test_enable_ok_edge(params):
    _check_enable_ok_edge(params, rpm.VALUES_5G["R377"][0])


@pytest.mark.parametrize("r_pull,r_diode,why", [(10e3, 20e3, "rises in"), (1e3, 20e3, "sinks"), (3.3e3, 1.5e3, "sinks")])
def test_enable_ok_edge_fires(params, r_pull, r_diode, why):
    with pytest.raises(AssertionError, match=why):
        _check_enable_ok_edge(params, r_pull, r_diode)


def test_dip_ends_a_sequence_and_blocks_the_button(params):
    """B2, C3: a +5V or +3V3 dip that trips the enable, in the pulse or between doses: no button command
    after it, though the button is held throughout."""
    for seed, (rail, at) in enumerate(itertools.product(("+5V", "+3V3"), (1.0, 150.0, 500.0))):
        for depth in (3.0, 1.0):
            r = rpm.Rig(seed=seed, params=params, doses=5)
            r.at(0, r.c.press)
            r.at(at, r.en.dip, {rail: rpm.dip_wave(RAIL_TOP[rail], min(depth, 2.5) if rail == "+3V3" else depth, 50, 200, 50)})
            r.run(15000)
            late = [a for a, _ in r.button_pulses() if a > r.t0 + (at + 0.1) * MS]
            assert not late, f"{rail} to {depth} V at {at} ms: {len(late)} commands after"
            assert not r.e.v["SEQ_RUN"]


def _check_press_after_a_dip(params, circuit=None):
    """A1, B3: +5V lost and back with the witness lit throughout; the timers wake in any state. A press
    20 to 300 ms later is still refused: the lit timer starts again from the enable."""
    for seed, after in itertools.product(SEEDS, (20.0, 150.0, 300.0)):
        r = _rig(circuit, seed=seed, params=params)
        r.at(0, r.en.dip, {"+5V": rpm.dip_wave(5.0, 0.0, 50.0, 100.0, 50.0)})
        r.tap(after)
        r.run(5000)
        assert not [p for p in r.button_pulses() if p[1] - p[0] > 1.0], f"seed {seed}: a press {after} ms after a dip"


def test_press_after_a_dip(params):
    _check_press_after_a_dip(params)


def test_press_after_a_dip_fires_without_the_timers_reset(params):
    with pytest.raises(AssertionError, match="after a dip"):
        _check_press_after_a_dip(params, NO_ENABLE_RESET)


def _check_power_up(params, circuit=None) -> int:
    """B1, B3: +5V from 0 V with RWD_CMD high, the button held or not, slow and fast, every state random as the logic
    wakes: no light, and no sequence once the enable first releases. 5h's latch can wake set on a ramp of 1 ms or
    slower: a pulse on RWD_BTN_PULSE, and so on RWD_DLVR and its recorded copies, while U104 is off. It ends before the
    enable releases. Returns how many power-ups did that."""
    woke = 0
    for held, seed, ms in itertools.product((True, False), range(40), (0.1, 1.0, 20.0)):
        r = _rig(circuit, seed=seed, params=params, settle_ms=800.0)
        r.at(0, r.en.dip, {"+5V": rpm.dip_wave(5.0, 0.0, 50.0, 2000.0, 5.0 / ms)})
        r.at(1, r.en.set_cmd, 1)                            # while the board is off
        if held:
            r.at(1, r.c.press)
        r.run(6000)
        assert not r.lights(), f"seed {seed}: lit at power-up ({ms} ms ramp)"
        assert not r.j.request_from and not r.e.v["SEQ_RUN"]
        released = r.e.edges("RWD_EN_OK")[-1]
        late = [b for _a, b in r.button_pulses() if b >= released]
        assert released > r.t0 and not late, f"seed {seed}: a button command at power-up"
        woke += bool(r.button_pulses())
    return woke


def test_power_up(params):
    assert _check_power_up(params) > 0


def test_power_up_fires_on_todays_circuit(params):
    with pytest.raises(AssertionError, match="lit at power-up"):
        _check_power_up(params, rpm.TODAY)


def test_command_delay_and_width():
    """B6: at every corner a 1 ms command lights for 1 ms, under 1 us late."""
    worst = 0.0
    for seed, u in itertools.product(range(3), (0.0, 1.0, None)):
        r = rpm.Rig(seed=seed, default=u)
        r.command(0)
        r.run(10)
        (a, b), = r.lights()
        assert b - a > 0.999 * MS
        worst = max(worst, a - r.t0)
    assert worst < 1.0


def test_enable_kill_time_holds(params):
    """B5: ruling 160 (m)'s whole check, on the committed enable: R339 split into R378 + R339 (100.6k)."""
    nets, values = _contract()
    nets = {n: [(r, p, f) for r, p, f, _t in pins] for n, pins in nets.items()}
    model = tbf._enable_model(nets, values, params)
    got = tbf._check_reward_enable_through_power_edges(nets, values, params, model=model)
    assert got["t_kill_us"] <= params["reward_enable"]["t_kill_us"]


# --- the board is the circuit that was simulated --------------------------------------------
# Every part of reward_path_model.CIRCUIT, every one of its pins and its value, against the committed
# netlist contract. The model leaves out supply pins, unused outputs and other sheets' business; those
# are written here, so nothing on these parts or on these nets is unaccounted for.
SUPPLY_PINS = {"SN74AHCT541": ("20", "10"), "SN74HCT32": ("14", "7"), "SN74HCT14": ("14", "7"), "74HCT123": ("16", "8"),
               "SN74HC74": ("14", "7"), "SN74HC193": ("16", "8"), "SN74HC08": ("14", "7"), "CD4541B": ("14", "7"),
               "LM339B_D": ("3", "12"), "BAV70": (), "BAT54S": (), "RP2354A": ()}
UNUSED_PINS = {"U69": {"5"}, "U120": {"6"}, "U128": {"6", "8"}, "U129": {"4", "11"},
               "D56": {"2"}, "D57": {"2"}, "D62": {"2"}, "D63": {"2"},                       # open: on a rail they would clamp the line
               "U130": {"2", "3", "6", "7", "12"}, "U121": {"2", "3", "6", "12", "13"},
               "U125": {"2", "3", "6", "12", "13"}, "U123": {"4", "11"}, "U124": {"4", "11"}}
OTHER_CHANNELS = {"U10": {"1", "19", *(str(i) for i in (2, 3, 4, 7, 8, 9, 18, 17, 16, 13, 12, 11))},
                  "U72": {"1", "19", *(str(i) for i in (2, 3, 4, 5, 7, 8, 9, 18, 17, 16, 15, 13, 12, 11))},
                  "U102": {"1", "2", "4", "5", "6", "7", "10", "11", "13"},
                  "U78": {str(i) for i in range(1, 62)} - {"40", "41", "42", "43"}}
# What else sits on the model's nets (the two supplies aside).
OTHER_PINS = {
    "RWD_CMD": {("J7", "15"), ("U7", "17")},
    "RWD_DLVR": {("TP14", "1"), ("U10", "4"), ("U72", "4"), ("U14", "2")},      # the records: NI and Pi copies
    "RWD_DLVR_FIB": {("Q4", "1"), ("R325", "1")},
    "RWD_WIT_CLAMP": {("U96", "6"), ("D49", "3"), ("R265", "1"), ("U7", "5")},
    "RWD_BTN": {("J4", "1"), ("J5", "1")}, "RWD_BTN_COM": {("J4", "3")}, "RWD_REM_COM": {("J5", "3")},
    "SEQ_DONE": {("TP25", "1")}, "BGT_LEFT": {("TP26", "1")},                   # each dose limit's test point
    "RWD_EN_N": {("R333", "2"), ("C240", "1"), ("U102", "1"), ("U102", "2"), ("U102", "13"), ("U105", "1")},
    "RWD_EN_ON": {("U104", "3")},
    "RWD_EN_REF": {("R326", "2"), ("U103", "1"), ("U102", "4"), ("U102", "6"), ("U102", "10")},
}


def _contract() -> tuple[dict, dict]:
    d = tbf.json.loads(tbf.CONTRACT.read_text())
    return d["nets"], d["component_values"]


def _check_board_is_the_model(nets: dict, values: dict, circuit: dict, nominal: dict) -> int:
    """Pin by pin and value by value, both ways. Returns the number of pins compared."""
    at = {(r, p): n for n, pins in nets.items() for r, p, _f, _t in pins}
    n = 0
    for ref, (typ, pins) in circuit.items():
        assert ref in values, f"{ref} is in the model and not on the board"
        if typ in rpm.BOARD_VALUE:
            assert values[ref] == rpm.BOARD_VALUE[typ], f"{ref}: the model simulates {typ}, the board has {values[ref]}"
            pins = pins | dict(zip(SUPPLY_PINS[typ], ("+5V", "DGND")))
        elif typ in ("R", "C"):
            assert rpm.value_of(values[ref]) == pytest.approx(_nominal(ref, nominal), rel=1e-6), (
                f"{ref}: the model has {_nominal(ref, nominal):g}, the board {values[ref]}")
        for pin, net in pins.items():
            assert at.get((ref, pin)) == net, f"{ref}.{pin}: the model has {net}, the board {at.get((ref, pin))}"
            n += 1
        for pin in {p for r, p in at if r == ref} - set(pins) - OTHER_CHANNELS.get(ref, set()):
            assert pin in UNUSED_PINS.get(ref, ()) and at[ref, pin].startswith("unconnected-"), (
                f"{ref}.{pin} is on {at[ref, pin]} and not in the model")
    mine = {(r, p, net) for r, (_t, pins) in circuit.items() for p, net in pins.items()}
    for net in {net for *_x, net in mine} - {"+5V", "DGND"}:
        extra = {(r, p) for r, p, _f, _t in nets[net]} - {(r, p) for r, p, m in mine if m == net}
        assert extra == OTHER_PINS.get(net, set()), f"{net}: {sorted(extra)} on the board and not in the model"
    return n


def _nominal(ref: str, nominal: dict) -> float:
    return nominal[ref][0]


def test_board_is_the_model():
    nets, values = _contract()
    assert _check_board_is_the_model(nets, values, rpm.CIRCUIT, rpm.VALUES) == 327     # every pin the model names, and the supplies


@pytest.mark.parametrize("ref,pin,to,why", [
    ("U13", "11", "SEQ_LIT_N", "the 10 us delay bypassed"), ("U122", "13", "+5V", "the second limit off"),
    ("U69", "1", "SEQ_DONE", "the second lit timer off"), ("D61", "2", "RWD_BTN_COM", "the remote's common off its diode"),
    ("U120", "5", "SEQ_D", "the lockout's output moved"), ("SW2", "4", "DOSE_2", "a dial wire on the wrong pad")])
def test_board_is_the_model_fires_when_either_changes(ref, pin, to, why):
    """The same pin moved on the board alone, then in the model alone."""
    nets, values = _contract()
    moved = {n: [x for x in pins if tuple(x[:2]) != (ref, pin)] for n, pins in nets.items()}
    moved[to] = [*moved[to], [ref, pin, "", ""]]
    with pytest.raises(AssertionError, match=rf"{ref}\.{pin}: the model has"):
        _check_board_is_the_model(moved, values, rpm.CIRCUIT, rpm.VALUES)
    with pytest.raises(AssertionError, match=rf"{ref}\.{pin}: the model has {re.escape(to)}"):
        _check_board_is_the_model(nets, values, rpm.rewire(rpm.CIRCUIT, {(ref, pin): to}), rpm.VALUES)


def test_board_is_the_model_fires_on_a_value():
    nets, values = _contract()
    with pytest.raises(AssertionError, match=r"C149: the model has 2\.2e-08, the board 1uF"):
        _check_board_is_the_model(nets, values | {"C149": "1uF"}, rpm.CIRCUIT, rpm.VALUES)
    with pytest.raises(AssertionError, match=r"R191: the model has 953000, the board 442k"):
        _check_board_is_the_model(nets, values | {"R191": "442k"}, rpm.CIRCUIT, rpm.VALUES)
    with pytest.raises(AssertionError, match=r"R378: the model has 10000, the board 20\.0k"):
        _check_board_is_the_model(nets, values, rpm.CIRCUIT, rpm.VALUES | {"R378": (10e3, 0.01)})
    with pytest.raises(AssertionError, match=r"U121: the model simulates SN74HC193, the board has SN74HC192DR"):
        _check_board_is_the_model(nets, values | {"U121": "SN74HC192DR"}, rpm.CIRCUIT, rpm.VALUES)


def test_board_is_the_model_fires_on_a_part_the_model_has_not():
    nets, values = _contract()
    extra = nets | {"SEQ_RUN": [*nets["SEQ_RUN"], ["C999", "1", "", "passive"]]}
    with pytest.raises(AssertionError, match=r"SEQ_RUN: \[\('C999', '1'\)\] on the board and not in the model"):
        _check_board_is_the_model(extra, values, rpm.CIRCUIT, rpm.VALUES)
    with pytest.raises(AssertionError, match=r"U125: |U125\.\d+: "):
        _check_board_is_the_model(nets, values, {k: v for k, v in rpm.CIRCUIT.items()} | {"U125": rpm.CIRCUIT["U121"]}, rpm.VALUES)


# ---------------------------------------------------------------------------
# The committed sheet's own notes on this path, against the model (fix round 3: five were wrong, and
# nothing read them). Each fact must stand on one line, since KiCad does not keep the lines' order.
# ---------------------------------------------------------------------------
SHEET = REPO / "hardware" / "breakout" / "sheets" / "taskpc-digital.kicad_sch"
RANGE = re.compile(r"[\d.]+ to [\d.]+ m?s\b")
LONE = re.compile(r"\d[\d.]*\s?(?:[mu]?s|sec|seconds?|minutes?|hours?)\b(?! leg)")        # "2 second legs" is not a time


def _sheet_notes() -> list[str]:
    return re.findall(r'\(text "((?:[^"\\]|\\.)*)"', SHEET.read_text())


def _range(name: str, digits: int, per: float, unit: str) -> str:
    lo, hi = (t / MS / per for t in rpm.corners()[name])
    return f"{lo:.{digits}f} to {hi:.{digits}f} {unit}"


def _check_sheet_notes(notes: list[str]) -> None:
    want = {"THE LIT TIMER U123": _range("lit", 0, 1, "ms"), "THE STEP TIMER U124": _range("step", 2, 1000, "s"),
            "U69A's pulse": _range("pulse", 1, 1, "ms"), "Section A": _range("pulse", 1, 1, "ms"),
            "THE SECOND LIT TIMER": _range("lit2", 0, 1, "ms"), "THE DARK TIMER U129": _range("dark", 2, 1000, "s")}
    for what, limits in want.items():
        got = [RANGE.findall(n) for n in notes if what in n]
        assert got == [[limits]], f"the sheet's note on {what!r} gives {got}, the model {limits}"
    stray = {r for n in notes for r in RANGE.findall(n)} - set(want.values())
    assert not stray, f"time ranges on the sheet that are none of the model's: {sorted(stray)}"
    lone = {t for n in notes for t in LONE.findall(RANGE.sub("", n))}
    assert not lone, f"times on the sheet that were typed and are none of the model's: {sorted(lone)}"
    # The dial closes line b at position n when bit b of n - 1 is set, and a closed line is at ground.
    for n, bit in itertools.product(range(1, 9), (1, 2, 4)):
        opened, grounded = ((n - 1) & ~bit) + 1, ((n - 1) | bit) + 1
        assert opened <= n <= grounded <= 8
    for phrase in ("An open dial line gives the same or FEWER doses", "a line shorted to ground gives the same or MORE, up to 8"):
        assert any(phrase in n for n in notes), f"the sheet does not say {phrase!r}"
    assert not any("broken wire" in n or "changes nothing" in n for n in notes)


def test_sheet_notes_carry_the_models_limits():
    _check_sheet_notes(_sheet_notes())


@pytest.mark.parametrize("was,now,match", [
    (r"362 to 552 ms", "33 to 49 ms", "THE LIT TIMER"), (r"1\.94 to 2\.96 s", "0.2 s or so", "THE STEP TIMER"),
    (r"204 to 548 ms", "183 to 532 ms", "THE SECOND LIT"), (r"5\.9 to 13\.3 ms", "199 ms", "U69A"),
    (r"a few microseconds", "5 us or so", "were typed"), (r"THE DIAL", "THE DIAL (1 ms)", "were typed"),
    (r"THE LOCKOUT:", "THE LOCKOUT, 0.5 s:", "were typed"),
    (r"same or FEWER", "same or MORE", "FEWER"), (r"THE DIAL", "THE DIAL (5 to 6 ms)", "none of the model's")])
def test_sheet_notes_fire(was, now, match):
    """The round 2 errors put back, one at a time, and a range from nowhere."""
    notes = _sheet_notes()
    bad = [re.sub(was, now, n) for n in notes]
    assert bad != notes
    with pytest.raises(AssertionError, match=re.escape(match)):
        _check_sheet_notes(bad)


def test_sheet_notes_fire_when_the_model_moves(monkeypatch):
    moved = {ref: (rpm.VALUES | {"R369": (18.2e3, 0.01)})[ref] for ref in rpm.VALUES}
    monkeypatch.setattr(rpm, "VALUES", moved)
    with pytest.raises(AssertionError, match="THE LIT TIMER"):
        _check_sheet_notes(_sheet_notes())


# ---------------------------------------------------------------------------
# The button's wires in every text that gives them, against J4's holes (step 3, fix round 1). CIT numbers its
# terminals 1 common, 2 NO, 3 NC (CH.pdf p.4); the board's holes are NO, ground, common. Number to number is unsafe.
# ---------------------------------------------------------------------------
WIRING = re.compile(r"CIT terminal (\d) \((\w+)\) to hole (\d), (\d) \((\w+)\) to hole (\d), (\d) \((\w+)\) to hole (\d)")
CIT_TERMINALS = {"1": "COM", "2": "NO", "3": "NC"}
WIRE_NET = {"NO": "RWD_BTN", "NC": "DGND", "COM": "RWD_BTN_COM"}
WIRING_TEXTS = {"fab README": REPO / "hardware" / "breakout" / "fab" / "README.md",
                "order BOM": REPO / "hardware" / "breakout" / "breakout-bom-order.csv",
                "bring-up text": REPO / "docs" / "breakout-rev-b-followups.md", "sheet note": SHEET}


def _check_wiring_texts(texts: dict[str, str], nets: dict) -> None:
    hole = {p: net for net, nodes in nets.items() for r, p, *_ in nodes if r == "J4"}
    for where, text in texts.items():
        text = re.sub(r"\s+", " ", text)
        found = WIRING.findall(text)
        assert len(found) == 1, f"the {where} gives the button's wires {len(found)} times"
        assert "Number to number is the order that looks dead and is unsafe" in text, f"the {where} does not warn of number to number"
        assert re.search(r"by the names[^.:]*, not (?:its|the) numbers", text), f"the {where} does not say to go by the names"
        for num, name, at in (found[0][i:i + 3] for i in (0, 3, 6)):
            assert CIT_TERMINALS[num] == name, f"the {where}: CIT's terminal {num} is {CIT_TERMINALS[num]}, not {name}"
            assert hole[at] == WIRE_NET[name], f"the {where} puts {name} in hole {at}, which is on {hole[at]}"
        assert {found[0][i] for i in (2, 5, 8)} == set(hole)


def test_wiring_texts_agree_with_the_holes():
    _check_wiring_texts({k: p.read_text() for k, p in WIRING_TEXTS.items()}, _contract()[0])


@pytest.mark.parametrize("where", WIRING_TEXTS)
@pytest.mark.parametrize("was,now,match", [
    (r"terminal 2 \(NO\) to hole 1", "terminal 2 (NO) to hole 2", "puts NO in hole 2, which is on DGND"),
    (r"terminal 2 \(NO\)", "terminal 1 (NO)", "CIT's terminal 1 is COM, not NO"),
    (r"CIT terminal 2 \(NO\)", "NO", "wires 0 times"), (r"Number\s+to\s+number", "Some order", "does not warn")])
def test_wiring_texts_fire(where, was, now, match):
    text = WIRING_TEXTS[where].read_text()
    bad = re.sub(was, now, text)
    assert bad != text
    with pytest.raises(AssertionError, match=re.escape(match)):
        _check_wiring_texts({where: bad}, _contract()[0])


def test_wiring_texts_fire_on_moved_holes():
    nets = _contract()[0]
    pads = {"RWD_BTN": "DGND", "DGND": "RWD_BTN"}
    moved = {n: [x for x in nl if x[0] != "J4"] + [x for m, ml in nets.items() if pads.get(m, m) == n for x in ml if x[0] == "J4"]
             for n, nl in nets.items()}
    with pytest.raises(AssertionError, match="puts NO in hole 1, which is on DGND"):
        _check_wiring_texts({k: p.read_text() for k, p in WIRING_TEXTS.items()}, moved)


# ---------------------------------------------------------------------------
# Task 5i (ruling 197): wl-juicer's new pump, which counts a pulse only from 3.1 ms on
# ---------------------------------------------------------------------------
def _healthy_presses(values, seeds=range(40), pump=FAST) -> tuple[int, int, int]:
    """(presses, those that gave too few doses, those that gave too many), one healthy press at each dial position."""
    out = [(n, len(r.j.given), len(r.j.doses)) for n, seed in itertools.product(range(1, 9), seeds)
           for r in [rpm.Rig(values=values, seed=seed, doses=n, pump=pump)] for _ in [(r.tap(), r.run(1300 * n + 6000))]]
    return len(out), sum(given < n for n, given, _ in out), sum(doses > n for n, _, doses in out)


def test_every_pulse_is_counted():
    assert rpm.corners()["pulse"][0] > 1.5 * FAST.FILTER_MS[1] * MS
    assert _healthy_presses(rpm.VALUES) == (320, 0, 0)


def test_every_pulse_is_counted_fires_on_442k():
    """The board before Task 5i: 2.7 ms at its shortest, so the new pump misses doses; the present one does not."""
    assert rpm.corners(values=OLD_R191)["pulse"][0] < FAST.FILTER_MS[0] * MS
    n, few, many = _healthy_presses(OLD_R191)
    assert few > n // 10 and many == 0
    r = [rpm.Rig(values=OLD_R191, seed=seed, doses=1) for seed in range(40)]
    assert all((x.tap(), x.run(3000), len(x.j.doses))[2] == 1 for x in r)


def test_r191_is_inside_the_one_shots_limit(params):
    """Nexperia Table 7: REXT 2 to 1000 kohm at 5 V. At the top of the range the timing current is small, so an input leakage
    of 1 uA is added to the corners. It is the worst case checked, not a limit of the datasheet's for this pin [engineering judgment]:
    the pulse still counts, and still ends long before the light can come back (36 ms)."""
    ohms, tol = rpm.VALUES["R191"]
    assert ohms * (1 + tol) < 1000e3
    farads, ctol = rpm.VALUES["C149"]
    k_lo, k_hi = params["sentinel_gate"]["k_bounds"]

    def width(k, amps, r, c):
        v = 5.0 + amps * r                                  # where the leak lets the capacitor go
        return r * c * math.log(v / (v - 5.0 * (1 - math.exp(-k)))) * 1e3
    lo = width(k_lo, 1e-6, ohms * (1 - tol), farads * (1 - ctol))
    hi = width(k_hi, -1e-6, ohms * (1 + tol), farads * (1 + ctol))
    assert FAST.FILTER_MS[1] < 4.8 < lo < 5.0 and 18 < hi < 18.5 < FAST.DARK["middle"][0]


def test_no_break_in_a_healthy_pulse():
    """Bounces, a second press and a release inside the pulse neither cut it nor stretch it: at the light it is one of the
    one-shot's own length, and the light is dark for longer than the pump's 3 ms before the next."""
    for seed, n in itertools.product(range(30), (1, 4, 8)):
        r = rpm.Rig(seed=seed, doses=n, pump=FAST)
        r.tap(0, 8)
        r.tap(10, 5)
        r.run(1300 * n + 4000)
        lo, hi = rpm.corners()["pulse"]
        got = r.lights()
        assert len(got) == n == len(r.j.given)
        assert all(lo - 1 <= b - a <= hi + 1 for a, b in got), [b - a for a, b in got]
        assert all(a - b > 10 * FAST.FILTER_MS[1] * MS for (_, b), (a, _) in zip(got, got[1:]))


def _fast(**kw) -> rpm.Rig:
    return rpm.Rig(seed=kw.pop("seed", 3), doses=1, pump=FAST, **kw)


def test_fast_pump_counts_as_its_page_says():
    """2.9 ms never, 3.1 ms always, a break starts the count again, and 3 ms of low before the next."""
    for seed in range(30):
        for width, doses in ((2.85, 0), (3.15, 1), (12.5, 1)):
            r = _fast(seed=seed)
            r.command(100, width)
            r.run(1000)
            assert len(r.j.given) == doses, (seed, width)
        r = _fast(seed=seed)                                # 2.5 ms, a break, 2.5 ms
        r.command(100, 2.5)
        r.command(102.7, 2.5)
        r.run(1000)
        assert not r.j.doses
        for gap, doses in ((2.5, 1), (3.5, 2)):
            r = _fast(seed=seed)
            r.command(100)
            r.command(100 + 12.5 + gap)
            r.run(1000)
            assert len(r.j.given) == doses, (seed, gap)


def test_fast_pump_held_high_gives_one_dose_and_stops():
    r = _fast()
    r.command(100, 3000)
    r.run(1500)
    assert len(r.j.doses) == 1 and not r.j.armed and r.j.dark
    r.run(2550)
    assert r.j.dark, "lit again less than 1 s after the line went low"
    r.run(9000)
    assert r.j.armed and not r.j.dark and len(r.j.doses) == 1


def test_fast_pump_keeps_nothing_through_a_stop():
    r, waiting = _fast(), []
    for k in range(6):
        r.command(100 + 20 * k)
    r.at(230, r.j.disarm)
    r.at(231, lambda: waiting.append(r.j.max_queue))
    r.command(1000)                                         # refused, not kept
    r.at(2000, r.j.rearm)
    r.command(12000)                                        # what was kept would come out with this one
    r.run(16000)
    before = [t for t in r.j.doses if t < r.t0 + 230 * MS]
    assert waiting[0] >= 3 and r.j.armed and r.j.refused == 1 and len(before) <= 3
    assert len(r.j.doses) == len(before) + 1 and r.j.doses[-1] > r.t0 + 12000 * MS


# Section 1 of the pump's page, as figures of its own, ms: the model's table must not be its own proof
PAGE_DARK = {"single": (79, 84), "first": (69, 72), "middle": (36, 39), "last": (46, 51), "rest": (94, 99), "rest, last": (105, 109)}
PAGE_RUNS = {1: ["single"], 2: ["first", "last"], 16: ["first"] + 14 * ["middle"] + ["last"],
             17: ["first"] + 15 * ["middle"] + ["rest, last"], 18: ["first"] + 15 * ["middle"] + ["rest", "last"]}


@pytest.mark.parametrize("n", PAGE_RUNS)
def test_fast_pump_is_dark_as_long_as_its_page_says(n):
    for seed in range(12):
        r = _fast(seed=seed)
        for k in range(n):
            r.command(500 + 40 * k)
        r.run(4000)
        off, on = ([t / MS for t in r.e.edges("RWD_WIT_CLAMP", v) if t > r.t0] for v in (1, 0))
        assert len(off) == len(on) == n == len(r.j.given)
        for i, (a, b, place) in enumerate(zip(off, on, PAGE_RUNS[n])):
            lo, hi = PAGE_DARK[place]
            assert lo - 0.01 <= b - a <= hi + 0.01, f"dose {i + 1} of {n}: dark {b - a:.1f} ms, the page's {place} is {lo} to {hi}"
        assert all(22.39 < b - a < 22.61 for a, b in zip(on, off[1:]))


def test_a_train_of_task_commands():
    """wl-xcon's 40 doses at 62.5 to 75 ms: every one given, and the queue never full."""
    for seed in range(20):
        x = rpf.run(BOARD, None, "train", 1, None, seed, pump=FAST)
        assert x["given"] == rpf.TRAIN and x["extra"] == 0
    r = _fast()
    for k in range(40):
        r.command(500 + 62.5 * k)
    r.run(6000)
    assert len(r.j.given) == 40 and r.j.max_queue < 15


@pytest.mark.parametrize("n", [2, 4, 8])
def test_a_failed_dose_ends_the_press_and_the_pump_recovers(n):
    """The second dose of a press fails: the rest of the press is dropped here too, a later command is given, and a second
    failure within 100 doses locks the pump."""
    for seed in range(12):
        r = rpm.Rig(seed=seed, doses=n, pump=FAST, stall_at=2)
        r.tap()
        r.command(16000)
        r.run(20000)
        assert len(r.button_pulses()) == 2 and len(r.j.doses) == 3 and len(r.j.given) == 2 and not r.j.locked
        r = rpm.Rig(seed=seed, doses=n, pump=FAST, stall_at=(2, 3))
        r.tap()
        r.command(16000)
        r.command(26000)
        r.run(30000)
        assert r.j.locked and len(r.j.doses) == 3 and len(r.j.given) == 1


def _counted(lights, unit_us: float) -> int:
    """How many requests the new pump's filter makes of these light pulses."""
    n, up, last = 0, False, -rpm.INF
    for a, b in lights:
        up = up and a - last < unit_us
        if not up and b - a >= unit_us:
            n, up = n + 1, True
        last = b
    return n


def test_the_fast_collapse_is_no_second_request_to_the_new_pump(params):
    """The residual of test_collapse_inside_the_filters_delay_is_a_residual: a relight comes, but the light was not dark for
    3 ms before it. Also with the rail held down for longer than that. The present pump counts it (that test)."""
    relights = 0
    for seed, lit_ms, (held, rise) in itertools.product(range(12), (0.08, 3.2, 6.0), ((0.0, 20.0), (60.0, 300.0), (3500.0, 300.0))):
        r = _dip_rig(None, params, seed, ("+5V", 1.5, 1000.0, held, rise), lit_ms=lit_ms)
        r.at(FAST.COMMAND_MS - lit_ms, r.en.set_cmd, 0)
        r.run(16)
        relights += len(r.lights()) > 1
        assert _counted(r.lights(), FAST.FILTER_MS[0] * MS) <= 1
    assert relights
    assert _counted([(0, 3000), (6000, 9000)], 2900) == 2 and _counted([(0, 3000), (5000, 9000)], 2900) == 1


KNOWN_FAST = ACCEPTED - WITNESS_LIT           # known, not all accepted: the dial wires are not (197 (f))
PULSE_NEVER_ENDS = PULSE_ON | {"U69 all outputs high", "U69 pin 15 net, R191 or C149: pulse never ends"}


def test_single_faults_with_the_new_pump(sweeps):
    """The same residuals as with the present pump but one: with the witness stuck lit, a press while disarmed is refused by
    the pump, not kept. And a pulse that never ends no longer stops the task's rewards: the pump goes dark after 1 s, the
    dark ends the sequence, and the line falls."""
    res = sweeps["fast"]
    _check_single_faults(res, KNOWN_FAST)
    assert len(res) == len(rpm.faults(BOARD)) and {n for n, out in res.items() if rpf.excess(out)[0]} == KNOWN_FAST
    assert not any(x["extra"] for out in res.values() for (_d, sc, _o), x in out.items() if sc == "disarmed")
    for name in KNOWN_FAST:
        for (dial, sc, _o), x in res[name].items():
            presses = {"tasks": 0, "train": 0, "dip": 0, "second": 2, "taps": 1}.get(sc, 1)
            most = 8 * presses if name in DIAL else dial * max(1, presses) if name in PRESSED else dial * presses + 1
            assert x["extra"] <= most, f"{name}, dial {dial}, {sc}: {x['extra']}"

    def stopped(key):
        return set().union(*_lost(sweeps[key]).values())
    assert stopped("fast") == stopped("board") - PULSE_NEVER_ENDS and len(stopped("fast")) == 47


def test_single_faults_with_the_new_pump_fire(sweeps):
    """The present pump keeps those presses, so its sweep fails the new pump's list."""
    with pytest.raises(AssertionError, match="RWD_WIT_CLAMP stuck low: over"):
        _check_single_faults(sweeps["board"], KNOWN_FAST)


def test_one_healthy_press_counts_as_one():
    """The sweep's "taps" allows N doses for each press that found no sequence open. The latch's own edge at power-up is no press."""
    for seed, pump in itertools.product(SEEDS, (rpm.Juicer, FAST)):
        r = rpm.Rig(seed=seed, doses=1, pump=pump)
        r.run(500)
        assert rpf._openers(r) == 0
        r.tap()
        r.run(3000)
        assert rpf._openers(r) == 1 and len(r.j.doses) == 1


@pytest.mark.parametrize("dial,wire,new,present", [(1, "DOSE_1", 4, 3), (1, "DOSE_2", 6, 4), (1, "DOSE_4", 8, 8), (4, "DOSE_4", 8, 4)])
def test_a_grounded_dial_wire_under_repeated_presses(dial, wire, new, present):
    """Ruling 197 (f), NOT ACCEPTED: doses over what the dial allows, eight presses 0.7 s apart, the ruling's draw."""
    for pump, over in ((FAST, new), (rpm.Juicer, present)):
        assert rpf.run(BOARD, ("net", wire, 0), "taps", dial, None, pump=pump)["extra"] == over


# Pairs of faults that never stopped before Task 5j (ruling 197 (e)): a sample of each class, and how each ended
BOTH_COUNTERS = (("net", "SEQ_DONE", 0), ("net", "BGT_LEFT", 1))
LIT_AND_BUDGET = (("net", "SEQ_LIT_OK", 1), ("net", "BGT_LEFT", 1))
SLOW = [(("net", "SEQ_PULSE", 1), ("net", "BGT_LOAD_N", 0)), (("pin", "U122.12", 1), ("package", "U69", 0)),
        (("package", "U69", 1), ("pin", "U125.11", 0))]
SLOW_BUT_ENDS = (("part", "U69 pin 15 net, R191 or C149: pulse never ends"), ("net", "BGT_LOAD_N", 0))


def test_pairs_that_never_stopped():
    """On the board before the stop, the control of test_every_run_ends."""
    ran = functools.partial(rpf.runaway, circuit=BEFORE_STOP)
    for pair in (BOTH_COUNTERS, LIT_AND_BUDGET):
        assert ran(pair) and ran(pair, rpm.Juicer) and not ran(pair, press=False)
    for pair, seed in itertools.product(SLOW, range(4)):    # with nobody pressing, once the pump has been dark for some 3 s
        assert ran(pair, seed=seed, press=False, restart=True), (pair, seed)
        assert not ran(pair, rpm.Juicer, seed=seed, press=False, restart=True)
    for seed in range(8):
        assert not ran(SLOW_BUT_ENDS, seed=seed, dial=8, restart=bool(seed % 2))
    for fault in {f for pair in (BOTH_COUNTERS, LIT_AND_BUDGET, *SLOW, SLOW_BUT_ENDS) for f in pair}:
        assert not any(ran((fault, fault), restart=x) for x in (False, True)), fault


def test_a_lead_fault_counts_in_a_pair():
    r = rpm.Rig(seed=0, fault=("both", ("lead", "panel common broken"), ("net", "BGT_LEFT", 1)), pump=FAST)
    r.tap()
    r.run(3000)
    assert not r.button_pulses() and rpm.Rig(seed=0, fault=("net", "BGT_LEFT", 1), pump=FAST).c.contacts


def _run_and_stop(pair, seed, stop, press_before_ms=None) -> int:
    """Doses in the 30 s after `stop` ended: RWD_CMD held 5 s ("hold"), the pump off for 5 s ("off"), or the staff rule, the
    fiber out before the pump is on again ("unplug")."""
    r = rpm.Rig(BEFORE_STOP, seed=seed, fault=("both", *pair), pump=FAST)
    r.at(0, r.j.disarm)                                     # the slow ones need a long dark first
    r.at(1000, r.j.rearm)
    r.tap(8000)
    at, end = 14000 + 137 * seed, 19000 + 137 * seed
    r.at(at, *((r.e.set, "RWD_CMD", 1) if stop == "hold" else (r.j.disarm,)))
    r.at(end, *((r.e.set, "RWD_CMD", 0) if stop == "hold" else (r.j.rearm,)))
    if stop == "unplug":
        r.at(at + 1000, setattr, r.j, "rcut", True)
    if press_before_ms is not None:
        r.tap(end - press_before_ms, 60)
    r.run(at)
    assert len(r.j.doses) > 0
    r.run(end + 35000 - at)
    return sum(t >= r.t0 + end * MS for t in r.j.doses)


def test_what_ended_a_run():
    """On the board before the stop."""
    for pair, seed in itertools.product((BOTH_COUNTERS, LIT_AND_BUDGET), range(4)):
        for stop in ("hold", "off", "unplug"):
            assert not _run_and_stop(pair, seed, stop), (pair, stop)
    assert max(_run_and_stop(LIT_AND_BUDGET, seed, "hold", 300) for seed in range(4)) > 20      # a press in the hold's last second
    assert max(_run_and_stop(LIT_AND_BUDGET, seed, "off", -2500) for seed in range(4)) > 20     # or before the light is back
    for pair, seed in itertools.product(SLOW, range(2)):
        assert _run_and_stop(pair, seed, "hold") and _run_and_stop(pair, seed, "off")
        assert not _run_and_stop(pair, seed, "unplug")


# ---------------------------------------------------------------------------
# Task 5j (ruling 199): the board's own stop. U130 counts the pulses that reach U12, and after eight holds them back
# ---------------------------------------------------------------------------
EVERY_RUN = (BOTH_COUNTERS, LIT_AND_BUDGET, *SLOW, (("net", "BGT_LEFT", 1), ("net", "RWD_WIT_DARK", 0)))
NO_STOP = rpm.rewire(BOARD, {("D62", "3"): "+5V"})          # the counter's hold off the node
STOP_ALWAYS_HIGH = [("net", "MAX_LEFT", 1), ("pin", "U130.4", 0), ("pin", "U130.11", 0), ("pin", "U130.5", 0)]


def _most_per_press(circuit, pair, seed, dial, restart=False, commands=False) -> int:
    """Doses of one press in the minute after it, those that task commands asked for left out."""
    r = rpm.Rig(circuit, seed=seed, doses=dial, fault=("both", *pair), pump=FAST)
    at = 12000.0 if restart else 0.0
    if restart:
        r.at(0, r.j.disarm)
        r.at(1000, r.j.rearm)
    r.tap(at)
    cmds = [at + 1700.0 * (k + 1) for k in range(30)] if commands else []
    for t in cmds:
        r.command(t)
    r.run(at + 60000)
    return sum(t > r.t0 + at * MS and not any(0 <= t - r.t0 - c * MS < 1.0 for c in cmds) for t in r.j.request_from)


def _check_every_run_ends(circuit) -> None:
    for pair, dial, restart in itertools.product(EVERY_RUN, (1, 4, 8), (False, True)):
        assert not rpf.runaway(pair, dial=dial, restart=restart, circuit=circuit), f"{pair}: still going"
        for commands in (False, True):
            got = _most_per_press(circuit, pair, dial, dial, restart, commands)
            assert got <= 8, f"{pair}: one press gave {got} doses"


def test_every_run_ends():
    """No press gives more than 8 doses, whatever the two dial counters and the timers do."""
    _check_every_run_ends(BOARD)


@pytest.mark.parametrize("circuit", [BEFORE_STOP, NO_STOP], ids=["before the stop", "D62 off the counter"])
def test_every_run_ends_fires(circuit):
    with pytest.raises(AssertionError, match="still going|one press gave"):
        _check_every_run_ends(circuit)


def _max_left_lead(seed, dial, fault=None) -> float | None:
    """How long before a sequence's end MAX_LEFT fell in it, ms; None if it did not."""
    r = rpm.Rig(seed=seed, doses=dial, fault=fault, pump=FAST)
    r.tap()
    r.run(1300 * dial + 6000)
    up, down = [t for t in r.e.edges("SEQ_RUN") if t > r.t0], [t for t in r.e.edges("SEQ_RUN", 0) if t > r.t0]
    fell = [t for t in r.e.edges("MAX_LEFT", 0) if up and up[0] < t < down[0]]
    return (down[0] - fell[0]) / MS if fell else None


def test_a_press_at_dial_8_shows_that_the_counter_works():
    """The bring-up check, and U78's: MAX_LEFT falls 0.4 to 0.7 s before the sequence ends at dial 8, and never below 8. With the
    counter dead, or its load or clock off, it does not fall. D62 and D63 open, and R403 shorted, are not found by this."""
    for seed in range(20):
        lead = _max_left_lead(seed, 8)
        assert lead is not None and 400 < lead < 700, (seed, lead)
        assert all(_max_left_lead(seed, n) is None for n in (1, 4, 7))
        for fault in STOP_ALWAYS_HIGH:
            assert _max_left_lead(seed, 8, fault) is None, (seed, fault)


def _stop_node(params, values) -> dict:
    """BTN_PULSE2: its rise, 10 to 90 %, with the rule's length of track, and the longest track that keeps it inside U130's
    limit at 5.25 V; and U130's LOAD release (SEQ_RUN) to the first count at the soonest, ns."""
    p = params["reward_sequencer"]
    (r, r_tol), (c, c_tol) = values["R403"], values["C302"]
    e = p["hc193_edge_max_ns"]
    limit = e["4.5"] + (5.25 - 4.5) / 1.5 * (e["6.0"] - e["4.5"])
    k = math.log(9) * (r * (1 + r_tol) + p["hc08_r_high_max_ohm"]) * 1e-3            # ns for each pF
    # U12's input, U130's, D62 and D63, and the vias
    fixed = c * 1e12 * (1 + c_tol) + 10.0 + p["hc193_ci_max_pf"] + 2 * p["bat54s_ct_max_pf"] + p["stop_node_vias"] * p["stop_node_via_pf"]
    # the least of it: C302 and 12 pF of pins, diodes and track; to U130's least switching level, after U69's and U122's least delay
    soonest = -math.log(1 - 1.35 / 4.75) * r * (1 - r_tol) * (c * (1 - c_tol) + 12e-12) * 1e9 + (rpm.D_123[0] + rpm.D_GATE[0]) * 1e3
    return {"rise": k * (fixed + p["stop_node_track_max_mm"] * p["stop_node_track_pf_mm"]), "limit": limit, "soonest": soonest,
            "longest": (limit / k - fixed) / p["stop_node_track_pf_mm"]}


def _check_stop_node(params, values) -> dict:
    got = _stop_node(params, values)
    p = params["reward_sequencer"]
    assert got["rise"] < got["limit"], f"BTN_PULSE2 rises in {got['rise']:.0f} ns, over U130's {got['limit']:.0f}"
    assert got["soonest"] > p["hc193_load_setup_ns"], f"the first count comes {got['soonest']:.0f} ns after LOAD, under {p['hc193_load_setup_ns']}"
    return got


def test_stop_edge(params):
    got = _check_stop_node(params, rpm.VALUES)
    assert got["limit"] == 450 and 425 < got["rise"] < 432 and 135 < got["longest"] < 145 and 33 < got["soonest"] < 38, got
    from hardware.gen.route.stages import s11_remaining_digital as s11
    p = params["reward_sequencer"]
    assert s11.MAX_TRACK_MM == {"BTN_PULSE2": p["stop_node_track_max_mm"]}
    assert (s11.FAST_MM, s11.CROSS_MM) == (p["stop_node_fast_mm"], p["stop_node_cross_mm"])
    # with more than the bare track's capacitance the rule still holds
    assert 433 < _check_stop_node({"reward_sequencer": p | {"stop_node_track_pf_mm": 0.125}}, rpm.VALUES)["rise"] < 437


@pytest.mark.parametrize("c302,why", [(47e-12, "rises in"), (1e-12, "after LOAD")], ids=["47 pF, the first design", "none"])
def test_stop_edge_fires(params, c302, why):
    with pytest.raises(AssertionError, match=why):
        _check_stop_node(params, rpm.VALUES | {"C302": (c302, 0.05)})


@pytest.mark.parametrize("dial,ends", [(4, False), (1, True)])
def test_a_pulse_stuck_high_waits_for_a_press(dial, ends):
    """RWD_BTN_PULSE stuck high. Before the stop the reward line was high at once; now the task's rewards work until somebody presses.
    Then the sequence stays open and the line high for good (at dial 1 one dose ends it). So bring-up reads that
    net at rest, before the first press."""
    for circuit in (BEFORE_STOP, BOARD):
        r = rpm.Rig(circuit, seed=0, doses=dial, fault=("net", "RWD_BTN_PULSE", 1), pump=FAST)
        r.run(3000)
        assert r.e.v["RWD_DLVR"] == (circuit is BEFORE_STOP)
        r.command(0)
        r.run(2000)
        assert (len(r.j.given) > 0) == (circuit is BOARD)
        r.tap()
        r.run(60000)
        assert r.e.v["RWD_DLVR"] == (circuit is BEFORE_STOP or not ends)
    assert r.e.v["SEQ_RUN"] == (not ends)


def test_all_of_u122_stuck_high_shows_at_the_first_pulse():
    """Its pin 3 then holds the light on from the first command, which is given, and no later one is; or the first press leaves the
    line high. Before the stop the line was high at once."""
    for circuit in (BEFORE_STOP, BOARD):
        r = rpm.Rig(circuit, seed=0, doses=4, fault=("package", "U122", 1), pump=FAST)
        r.run(3000)
        assert r.e.v["RWD_DLVR"] == (circuit is BEFORE_STOP)
    for k in range(5):
        r.command(3000 * k)
    r.run(16000)
    assert len(r.j.given) == 1
    r = rpm.Rig(seed=0, doses=1, fault=("package", "U122", 1), pump=FAST)
    r.tap()
    r.run(60000)
    assert r.e.v["RWD_DLVR"] and len(r.j.request_from) == 1
