"""The reward path's design (rev B three-sided Task 5g, ruling 192): requirements A1-A6, B1-B6 and C1-C7
of task-5g-brief.md against a behavioural model of the board's netlist
(hardware/gen/reward_path_model.py, whose docstring gives each part's trigger rules), and that netlist against the committed contract.

Every safety check is a function that takes the circuit, and has a control: today's board, a plain
gate, or the netlist with one pin moved. Seeds draw every delay, timer and threshold from
its range, at an end as often as in the middle.
"""
from __future__ import annotations

import itertools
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

# A plain gate: the one-shot's B is the button AND the witness (requirement A2's control).
PLAIN_GATE = rpm.rewire(rpm.TODAY, {("U69", "2"): "GATED", ("U10", "6"): "RWD_WIT_CLAMP", ("U10", "14"): "RWD_WIT_DARK",
                                    ("U13", "3"): "RWD_WIT_DARK", ("U13", "4"): "WIT_LIT"})
PLAIN_GATE["U122"] = ("SN74HC08", {"1": "RWD_BTN_DEB", "2": "WIT_LIT", "3": "GATED"})
# Commit c7c0f5e's sequencer, one limit only: the controls of the first limit are cut from this, because
# the second one hides them (test_either_limit_alone_gives_n).
ONE = rpm.one_limit(rpm.CIRCUIT)
# The count loaded at each press, not only between sequences (C4's and C5's control).
RELOAD_ON_PRESS = rpm.rewire(ONE, {("U13", "13"): "RWD_BTN_DEB", ("U13", "12"): "BTN_N", ("U121", "11"): "BTN_N"})
NO_STEP_TIMER = rpm.rewire(rpm.CIRCUIT, {("U122", "5"): "+5V"})
NO_DARK_RESET = rpm.rewire(rpm.CIRCUIT, {("U12", "4"): "DGND"})
NO_HOLD_OF_RUN = rpm.rewire(rpm.CIRCUIT, {("U12", "13"): "DGND"})
NO_DELAY = rpm.rewire(ONE, {("U69", "2"): "SEQ_LIT_OK"})      # the one-shot sees the edge before the count
NO_ENABLE_RESET = rpm.rewire(rpm.CIRCUIT, {("U12", "5"): "DGND"})
NO_COUNT = {("U122", "10"): "+5V", ("U69", "1"): "DGND"}
NO_DONE = rpm.rewire(ONE, NO_COUNT)
CUT_BY_DARK = rpm.rewire(rpm.CIRCUIT, {("U69", "3"): "RUN_LIT"}) | {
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
def _check_timers(values) -> dict:
    c = {k: (lo / MS, hi / MS) for k, (lo, hi) in rpm.corners(values=values).items()}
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
    return c


def test_timers():
    c = _check_timers(rpm.VALUES)
    assert [round(x) for x in c["lit"]] == [362, 552]
    assert [round(x) for x in c["step"]] == [1940, 2957]
    assert [round(x, 1) for x in c["pulse"]] == [2.7, 6.2]


@pytest.mark.parametrize("ref,nom", [("R369", 13.7e3), ("R369", 18.2e3), ("R371", 75e3), ("R371", 90.9e3)])
def test_timers_fire_on_a_wrong_resistor(ref, nom):
    with pytest.raises(AssertionError):
        _check_timers(rpm.VALUES | {ref: (nom, 0.01)})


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


def _check_release_bounce(values):
    """A2: the contact opens and closes again for up to 15 ms as a held button is let go."""
    for seed in SEEDS:
        for gap in (1.0, 3.0, 8.0, 15.0):
            r = rpm.Rig(values=values, seed=seed, doses=1)
            r.at(0, r.c.press)
            r.at(6000, r.c.release)
            r.at(6000 + gap, r.c.press)
            r.at(6000 + gap + 3, r.c.release)
            r.run(12000)
            assert len(r.button_pulses()) == 1, f"seed {seed}: a {gap} ms release bounce sent a second sequence"


def test_release_bounce():
    _check_release_bounce(rpm.VALUES)


def test_release_bounce_fires_on_todays_10k():
    with pytest.raises(AssertionError, match="release bounce"):
        _check_release_bounce(rpm.VALUES | {"R24": (5e3, 0.01)})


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
    _check_n_doses(rpm.rewire(rpm.CIRCUIT, NO_COUNT), turns=(1,))
    _check_n_doses(ONE, turns=(1,))


def test_second_limit_stops_at_zero():
    """The '193 fed its own QD on DOWN: loaded with N it takes N UP edges, then none, however many come;
    without that it wraps and lets more through."""
    for n, stop in itertools.product(range(1, 9), (True, False)):
        circuit = rpm.rewire(rpm.CIRCUIT, {} if stop else {("U125", "4"): "+5V"})
        r = rpm.Rig(circuit, seed=n, doses=n)
        r.e.stick("SEQ_PULSE_N", 1)
        r.tap()
        r.run(1)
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
# I1, I2: every single fault
# ---------------------------------------------------------------------------
# What stays: doses over what was asked, at most. The dial lines (capped at 8 a press); a button that
# reads pressed, which is a press; and a level stuck on in the light path, one dose as it sticks.
LIGHT_ON = ("RWD_BTN_PULSE stuck high", "RWD_CMD stuck high", "RWD_DLVR stuck high", "RWD_DLVR_FIB stuck high",
            "RWD_DLVR_TX stuck high", "U10 pin 5 (RWD_DLVR_TX) open, reads high", "U10 all outputs high",
            "U12 pin 1 (RWD_CMD) open, reads high", "U12 pin 2 (RWD_BTN_PULSE) open, reads high",
            "U12 all outputs high", "U122 pin 2 (RWD_DLVR) open, reads high", "U122 all outputs high")
# The lockout lost, in silence: a command held through a rail dip lights the LED twice (B's fault, back again)
UNLOCKED = {"RWD_EN_OK stuck high", "RWD_LOCK_Q stuck high", "U120 pin 1 (RWD_EN_OK) open, reads high",
            "U120 pin 4 (+5V) open, reads low", "U120 all outputs high", "U122 pin 1 (RWD_LOCK_Q) open, reads high"}
ACCEPTED = {"DOSE_1 stuck low", "DOSE_2 stuck low", "DOSE_4 stuck low", "RWD_BTN_DEB stuck high", *LIGHT_ON, *UNLOCKED}
# C3 lost: a sequence that a disarm did not end goes on after the re-arm, still at most N in all
RESUMES = {"SEQ_CLR_A stuck high", "SEQ_CLR_N stuck high", "SEQ_RUN stuck high", "SEQ_RUN_N stuck high",
           "SEQ_STEP_MR stuck high", "SEQ_STEP_N stuck high", "U12 pin 9 (RWD_BTN_PULSE) open, reads high",
           "U12 pin 10 (SEQ_RUN_N) open, reads high", "U69 pin 3 (SEQ_RUN) open, reads high",
           "U120 pin 10 (+5V) open, reads low", "U120 pin 13 (SEQ_CLR_N) open, reads high", "U120 all outputs high",
           "U122 pin 5 (SEQ_STEP_N) open, reads high", "U122 pin 9 (SEQ_CLR_A) open, reads high",
           "U123 pin 12 (DGND) open, reads high", "U124 pin 6 (SEQ_STEP_MR) open, reads high", "U124 all outputs high",
           "U123 oscillator (pins 1 to 3, R369, R370, C282): fast",
           "U124 oscillator (pins 1 to 3, R371, R372, C283): stopped"}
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


def _check_single_faults(one=False) -> dict:
    res = rpf.sweep(one)
    circuit = ONE if one else rpm.CIRCUIT
    over = {rpf.label(f, circuit): rpf.excess(out) for f, out in res.items()}
    bad = {n: x for n, x in over.items() if x[0] and n not in ACCEPTED}
    assert not bad, f"{len(bad)} faults give more than N doses: " + "; ".join(f"{n}: {x}" for n, x in bad.items())
    return {rpf.label(f, circuit): out for f, out in res.items()}


def test_single_faults():
    res = _check_single_faults()
    assert len(res) == len(rpm.faults(rpm.CIRCUIT)) >= 200
    for name in ACCEPTED:                                   # and no more than claimed
        for (dial, scenario, _on), x in res[name].items():
            presses = {"tasks": 0, "dip": 0, "second": 2}.get(scenario, 1)
            most = (8 * presses if name.startswith("DOSE") else dial * max(1, presses) if "BTN_DEB" in name
                    else dial * presses + 1)
            assert x["extra"] <= most, f"{name}, dial {dial}, {scenario}: {x['extra']}"
        if name in UNLOCKED:                                # nothing but the dip shows it
            assert not any(x["extra"] > rpf.allowed(sc, d) for (d, sc, _o), x in res[name].items() if sc != "dip")
    assert {n for n, out in res.items() if rpf.late(out)} == RESUMES
    lost = {}
    for name, out in res.items():
        for x in out.values():
            if x["lost"]:
                lost.setdefault(x["sees"], set()).add(name)
    assert lost == LOST


def test_single_faults_fire_on_one_limit():
    with pytest.raises(AssertionError) as e:
        _check_single_faults(one=True)
    for name in ("U121 pin 5 (SEQ_LIT_OK) open", "U121 pin 11 (SEQ_RUN) open, reads low", "SEQ_DONE stuck low",
                 "SEQ_CLR_N stuck high", "U69 pin 3 (SEQ_RUN) open, reads high"):
        assert name in str(e.value)


def test_press_while_disarmed_with_the_lit_timer_stuck():
    """M4: SEQ_LIT_OK stuck high: each press while disarmed is held in the Juicer, one command a press, and
    all of them play at the re-arm."""
    r = rpm.Rig(seed=1, doses=4, fault=("net", "SEQ_LIT_OK", 1), armed=False)
    for k in range(5):
        r.tap(3500 * k)
    r.at(20000, r.j.rearm)
    r.run(40000)
    assert len(r.button_pulses()) == 5 == len(r.j.doses)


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
            r.tap(0, 5)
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
        r = _command_case(seed, 1, 1.0)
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
RAIL_TOP = {"+5V": 5.0, "+5V_FIB": 5.0, "+3V3": 3.3}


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


# U102 at its slowest and weakest, U104 at its quickest to return: the corner that lets a relight through
WEAK = {"resp+5V": 1.0, "respD": 1.0, "isink": 0.0, "trip+5V": 0.0, "ton": 0.0}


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


def test_lockout_fires_on_a_clear_under_the_switchs_threshold(params):
    """An HCT14 on RWD_EN_N (VT- as low as 0.5 V): U104 opens and closes again with the flip-flop still set."""
    with pytest.raises(AssertionError, match="times for one command"):
        _check_lockout(params, clear=0.5)


def _check_one_request(params, falls, lit_ms):
    """Residual 2, on the Juicer's own filter: +5V collapses, back at a rate the supply can make (to 300 V/ms).
    One command makes one request, at every corner of the filter."""
    relights, closest = 0, rpm.INF
    for seed, fall, depth, (held, rise) in itertools.product(range(4), falls, (0.8, 1.5, 1.8, 1.95),
                                                             ((0.0, 20.0), (20.0, 20.0), (40.0, 100.0), (60.0, 300.0))):
        r = _dip_rig(None, params, seed, ("+5V", depth, fall, held, rise), lit_ms=lit_ms)
        r.run(2)
        assert not r.e.v["LIGHT"]
        if len(r.lights()) > 1:
            relights += 1
            closest = min(closest, rpm.filter_shortfall(r.lights()))
    assert closest > 0, f"a second request: the relight was {-closest:.1f} us longer than it takes"
    return relights, closest


def test_collapse_up_to_200_v_per_ms(params):
    assert _check_one_request(params, (150.0, 200.0), 0.08) == (0, rpm.INF)      # the light never comes back


def test_collapse_after_the_filter_has_settled(params):
    """Any collapse from 250 us after the command's start: it relights, and the Juicer does not count it."""
    relights, closest = _check_one_request(params, (300.0, 1000.0, 5000.0), 0.23)
    assert relights and closest > 5.0


def test_collapse_inside_the_filters_delay_is_a_residual(params):
    """The residual itself, so that it is not forgotten: over 200 V/ms, 70 to 190 us after the command's start,
    the first light is cut just as the Juicer counts it and the relight can count again."""
    with pytest.raises(AssertionError, match="a second request"):
        _check_one_request(params, (300.0, 1000.0), 0.08)


def test_juicer_filter():
    """The filter model against the Juicer draft 2.3: nothing under 54.9 us, 1 ms always, within 238 us."""
    assert rpm.filter_shortfall([(0, 1000), (3000, 3054.8)]) > 0 > rpm.filter_shortfall([(0, 1000), (3000, 3080)])
    for u in (0.0, 1.0):
        lit = [rpm.InputFilter(rpm.Corner(random.Random(0), dict(zip(("jv5", "jdrop", "jtl", "jvp", "jvm"), c)), u)).turn(0, 1)
               for c in itertools.product((0.0, 1.0), repeat=5)]
        assert 54.9 <= min(lit) and max(lit) <= 238


def _check_clear_margins(params, values) -> dict:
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
    steady = low / (low + 150e3 * hi) * en["trip_v"]["+5V"][1]
    assert clr_lo - v_on >= 0.1, f"cleared under {clr_lo:.3f} V, but U104 may be off up to {v_on:.3f} V"
    assert steady - clr_hi >= 0.1, f"released over {clr_hi:.3f} V, but RWD_EN_N settles at {steady:.3f} V"
    return {"u104_on_by": v_on, "clear": (clr_lo, clr_hi), "steady": steady}


def test_clear_margins(params):
    got = _check_clear_margins(params, rpm.VALUES)
    assert [round(x, 2) for x in (got["u104_on_by"], *got["clear"], got["steady"])] == [2.04, 2.24, 2.31, 2.61]


def test_clear_margins_fire_without_the_tap(params):
    with pytest.raises(AssertionError, match="U104 may be off"):
        _check_clear_margins(params, rpm.VALUES | {"R378": (0.0, 0.01), "R339": (100e3, 0.01)})


def _check_enable_ok_edge(params, r_pull: float):
    """M1: RWD_EN_OK through its pull-up into three CMOS inputs and the open collector: under the 74HC's 500 ns
    (4.5 V, 10 to 90 %) at 50 pF [engineering judgment]; and U102 sinks it inside its VOL row."""
    rise_ns = 2.2 * r_pull * 1.01 * 50e-12 * 1e9
    sink_ma = 5.25 / (r_pull * 0.99) * 1e3
    assert rise_ns < 500, f"RWD_EN_OK rises in {rise_ns:.0f} ns"
    assert sink_ma < params["reward_enable"]["lm339b_isink_at_vol_ma"] / 2, f"U102 sinks {sink_ma:.2f} mA"


def test_enable_ok_edge(params):
    _check_enable_ok_edge(params, rpm.VALUES["R377"][0])


@pytest.mark.parametrize("r_pull,why", [(10e3, "rises in"), (1e3, "sinks")])
def test_enable_ok_edge_fires(params, r_pull, why):
    with pytest.raises(AssertionError, match=why):
        _check_enable_ok_edge(params, r_pull)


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


def _check_power_up(params, circuit=None):
    """B1, B3: +5V from 0 V with RWD_CMD high and the button held, slow and fast, every state random as the logic wakes:
    no light, no command."""
    for seed, ms in itertools.product(SEEDS, (0.1, 1.0)):
        r = _rig(circuit, seed=seed, params=params, settle_ms=800.0)
        r.at(0, r.en.dip, {"+5V": rpm.dip_wave(5.0, 0.0, 50.0, 2000.0, 5.0 / ms)})
        r.at(1, r.en.set_cmd, 1)                            # while the board is off
        r.at(1, r.c.press)
        r.run(6000)
        assert not r.lights(), f"seed {seed}: lit at power-up ({ms} ms ramp)"
        assert not [p for p in r.button_pulses() if p[1] - p[0] > 1.0], f"seed {seed}: a button command at power-up"


def test_power_up(params):
    _check_power_up(params)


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
               "LM339B_D": ("3", "12")}
UNUSED_PINS = {"U13": {"12"}, "U69": {"5"}, "U120": {"6"}, "U121": {"2", "3", "6", "12", "13"},
               "U125": {"2", "3", "6", "12", "13"}, "U123": {"4", "11"}, "U124": {"4", "11"}}
OTHER_CHANNELS = {"U10": {"1", "19", *(str(i) for i in (2, 3, 4, 7, 8, 9, 18, 17, 16, 13, 12, 11))},
                  "U102": {"1", "2", "4", "5", "6", "7", "10", "11", "13"}}
# What else sits on the model's nets (the two supplies aside).
OTHER_PINS = {
    "RWD_CMD": {("J7", "15"), ("U7", "17")},
    "RWD_DLVR": {("TP14", "1"), ("U10", "4"), ("U72", "4"), ("U14", "2")},      # the records: NI and Pi copies
    "RWD_DLVR_FIB": {("Q4", "1"), ("R325", "1")},
    "RWD_WIT_CLAMP": {("U96", "6"), ("D49", "3"), ("R265", "1"), ("U7", "5")},
    "RWD_BTN": {("J4", "1"), ("J5", "1")},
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
    assert _check_board_is_the_model(nets, values, rpm.CIRCUIT, rpm.VALUES) == 174     # every pin the model names, and the supplies


@pytest.mark.parametrize("ref,pin,to,why", [
    ("U13", "11", "SEQ_LIT_N", "the 10 us delay bypassed"), ("U122", "13", "+5V", "the second limit off"),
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


def _sheet_notes() -> list[str]:
    return re.findall(r'\(text "((?:[^"\\]|\\.)*)"', SHEET.read_text())


def _range(name: str, digits: int, per: float, unit: str) -> str:
    lo, hi = (t / MS / per for t in rpm.corners()[name])
    return f"{lo:.{digits}f} to {hi:.{digits}f} {unit}"


def _check_sheet_notes(notes: list[str]) -> None:
    want = {"THE LIT TIMER U123": _range("lit", 0, 1, "ms"), "THE STEP TIMER U124": _range("step", 2, 1000, "s"),
            "U69A's pulse": _range("pulse", 1, 1, "ms"), "Section A": _range("pulse", 1, 1, "ms"),
            "49.9k with C29 and C292": _range("button_open", 0, 1, "ms")}
    for what, limits in want.items():
        got = [RANGE.findall(n) for n in notes if what in n]
        assert got == [[limits]], f"the sheet's note on {what!r} gives {got}, the model {limits}"
    stray = {r for n in notes for r in RANGE.findall(n)} - set(want.values())
    assert not stray, f"time ranges on the sheet that are none of the model's: {sorted(stray)}"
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
    (r"19 to 71 ms", "43 ms or more", "49.9k with C29"), (r"2\.7 to 6\.2 ms", "199 ms", "U69A"),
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
