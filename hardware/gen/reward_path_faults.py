"""The reward path's single-fault sweep (rev B three-sided Tasks 5g to 5j).

    python3 hardware/gen/reward_path_faults.py [--5i | --5g | --one-limit | --pairs | --runaways] [--old-pump]

It runs against wl-juicer's new pump (FastJuicer), with commands of 12.5 ms; --old-pump, and the two older circuits, against the
present box's (Juicer), with commands of 1 ms, as ruling 193's figures were taken.
WL_SWEEP_WORKERS in the environment sets the worker processes (workers()); without it, as many as the slots labrun holds,
its share of them inside a parallel pytest, else one for each core.

Every fault of `reward_path_model.faults()`, one at a time: each logic input open (both levels), each
net stuck (both levels; an open output is this), each IC with all its outputs at one level, and each
timing part or node at both extremes; on 5h's circuit also each fault of the button's leads and each pin of the
board MCU's alarm lines held at either level. From power-up, appearing while idle, and appearing in a dose.
Each at dial 1, 4 and 8 (1 turn), with:
  tasks    no press, a task command every 1.3 s
  press    one press
  both     one press, with task commands every 1.3 s from 0.65 s on
  second   a second press 14 s after the first
  held     the button held 20 s, its contact bouncing open for 5 ms as it is let go; task commands
  dip      no press; one task command held high through each of DIPS, at an ordinary enable and at WEAKEST; the worst
           (dial 1 only). The Enable is simulated here, so a fault of its own works through U104 and both clears
  disarm   one press; PRIME 1 s later, and the box re-armed at once: "late" doses are those asked for after it
  disarmed five presses while the box is disarmed: soon after it, long after it, in a 20 ms and a 176 ms lit pulse and
           in the frame before the re-arm; "extra" doses are those that follow
  wait     one press, and task commands from 12 s on: "stale" doses are ours that come after the first of them
  taps     eight presses 0.7 s apart, most of them inside a sequence; "extra" doses are those over N for each press
           that found no sequence open
  train    no press; 40 task commands 62.5 to 75 ms apart (the new pump only, as is the next)
  stall    one press whose second dose fails (the first, at dial 1), and a task command 16 s later: "late" doses are ours after
           the failure
"Extra" doses are requests the Juicer took from light that did not begin with a task command.
One draw of the timers, gates and thresholds for each run: a fault that gives too many only at some corners can be missed.
It runs the board's circuit, with 5h's protections and 5j's stop. `--pairs`: the faults that change nothing at dial 4, two at a time (see pairs()). `--runaways`: every two
faults, and which of them never stop giving doses (see runaways()). The controls:
`--5i`, the board before Task 5j's stop (f2b5e9d; it goes with --runaways too); `--5g`, the committed board's (c694e47), and `--one-limit`, commit c7c0f5e's.
"""
from __future__ import annotations

import itertools
import os
import sys
import tomllib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import reward_path_model as rpm  # noqa: E402



def workers(env=os.environ) -> int | None:
    """How many processes a sweep may start; None is one for each core. The computer is shared: inside `pytest -n 4` under
    `labrun -j 4` a sweep once started 14 more, and the load went to 179 (2026-12-26). The results don't depend on it."""
    if env.get("WL_SWEEP_WORKERS"):
        return int(env["WL_SWEEP_WORKERS"])
    held = int(env.get("LABRUN_HELD") or 0)
    if env.get("PYTEST_XDIST_WORKER"):      # its share of the slots; `labrun -j 8 -- pytest -n 4` gives a sweep two
        return max(1, held // int(env.get("PYTEST_XDIST_WORKER_COUNT") or 1)) if held else 1
    return held or None


WORKERS = workers()
SCENARIOS = ("tasks", "press", "both", "second", "held", "dip", "disarm", "disarmed", "wait", "taps")
FAST_SCENARIOS = (*SCENARIOS, "train", "stall")
TRAIN, TRAIN_GAP_MS, STALL_COMMAND_MS = 40, (62.5, 75.0), 16000.0
DIALS = (1, 4, 8)
ONSETS = (None, 900.0, 1500.0)      # ms after power-up; the press is at 1200
PERIOD_MS, SECOND_MS, END_MS = 1300.0, 14000.0, 27000.0
DISARM_MS = 1000.0
WAIT_MS = 12000.0
PARAMS = tomllib.loads((Path(__file__).parents[1] / "datasheet-params.toml").read_text())
# (rail, depth V, fall V/ms, held us, rise V/ms), at the tests' slopes: today's; a trip and back at once; each
# rail to where its load just goes dark; and both 5 V rails together
RAIL_TOP = {"+5V": 5.0, "+5V_FIB": 5.0, "+3V3": 3.3}
DIPS = (("+5V", 3.0, 20.0, 60.0, 20.0), ("+5V", 1.95, 20.0, 400.0, 20.0), ("+5V_FIB", 4.5, 100.0, 0.0, 300.0),
        ("+5V_FIB", 1.95, 20.0, 60.0, 20.0), ("+3V3", 1.29, 20.0, 60.0, 20.0), ("+5V and +5V_FIB", 2.4, 20.0, 300.0, 20.0))
# The new pump's filter is 3 ms, so a relight can only count again once it has counted the command, and after a dark as long: the
# same dips held for 5 ms, from 4 ms after the command
LONG_DIPS = tuple((rail, depth, fall, 5000.0, rise) for rail, depth, fall, _held, rise in DIPS)
# U102 at its slowest and weakest, U104 at its quickest to return: the corner that lets a relight through
WEAK = {"resp+5V": 1.0, "respD": 1.0, "isink": 0.0, "trip+5V": 0.0, "ton": 0.0}
# and the LED and U7 go dark at the highest rail; U104 opens early and U126 sees RWD_EN_N low late, on a middling U102
WEAKEST = WEAK | {"ledmin": 1.0, "cmdmin": 1.0, "von": 1.0, "vtm_en": 0.0, "vtp_en": 0.0, "trip+5V_FIB": 0.5, "resp+5V_FIB": 0.5}
DOSE_LINES = {"DOSE_1", "DOSE_2", "DOSE_4"}


def label(fault: tuple, circuit: dict) -> str:
    kind, name, *lv = fault
    if kind == "mcu":
        return f"U78 pin {name} held {('low', 'high')[lv[0]]}"
    lvl = ("low", "high")[lv[0]] if lv else ""
    if kind == "pin":
        ref, pin = name.split(".")
        return f"{ref} pin {pin} ({circuit[ref][1][pin]}) open, reads {lvl}"
    if kind == "package":
        return f"{name} all outputs {lvl}"
    return f"{name} stuck {lvl}" if kind == "net" else name


def scenarios(pump) -> tuple:
    return FAST_SCENARIOS if pump is rpm.FastJuicer else SCENARIOS


def run(circuit, fault, scenario: str, dial: int, onset, seed=0, pump=rpm.Juicer) -> dict:
    """extra: doses not asked for by a command, by press (`first`: before the second press); lost: none of
    the last five commands was answered; what the box's records then show."""
    if scenario == "dip":
        dips = [(1, dip) for dip in DIPS] + ([(4, dip) for dip in LONG_DIPS] if pump is rpm.FastJuicer else [])
        return max((_dip(rpm.Rig(circuit, seed=seed, doses=dial, fault=fault, onset_ms=onset, params=PARAMS, pinned=pin, pump=pump),
                         dip, at) for at, dip in dips for pin in (None, WEAKEST)), key=lambda x: x["extra"])
    r = rpm.Rig(circuit, seed=seed, doses=dial, fault=fault, onset_ms=onset, pump=pump,
                stall_at=min(2, dial) if scenario == "stall" else None)
    if scenario == "disarmed":
        return _disarmed(r)
    cmds = []
    if scenario == "wait":
        for t in (WAIT_MS, WAIT_MS + 6000.0):
            r.command(t)
            cmds.append(r.t0 + t * rpm.MS)
    if scenario == "stall":
        r.command(STALL_COMMAND_MS)
        cmds.append(r.t0 + STALL_COMMAND_MS * rpm.MS)
    if scenario == "train":
        t = 500.0
        for _ in range(TRAIN):
            r.command(t)
            cmds.append(r.t0 + t * rpm.MS)
            t += r.rng.uniform(*TRAIN_GAP_MS)
    if scenario in ("tasks", "both", "held"):
        for k in range(int((END_MS - 1000) / PERIOD_MS)):
            t = (PERIOD_MS / 2 if scenario != "tasks" else 0.0) + PERIOD_MS * k
            r.command(t)
            cmds.append(r.t0 + t * rpm.MS)
    if scenario == "held":
        r.at(0, r.c.press)
        for t, f in ((20000, r.c.release), (20005, r.c.press), (20008, r.c.release)):
            r.at(t, f)
    elif scenario == "taps":
        for k in range(8):
            r.tap(700 * k, 60)
    elif scenario not in ("tasks", "train"):
        r.tap()
    if scenario == "disarm":
        r.at(DISARM_MS, r.j.disarm)
        r.at(DISARM_MS, r.j.rearm)
    if scenario == "second":
        r.tap(SECOND_MS)
    r.run(END_MS)
    e, j = r.e, r.j
    extra = [t for t in j.request_from if not any(0 <= t - c < 1.0 for c in cmds)]
    if scenario == "taps":
        extra = extra[dial * _openers(r):]
    out = {"extra": len(extra), "first": sum(t < r.t0 + SECOND_MS * rpm.MS for t in extra)}
    out["late"] = sum(t > r.t0 + (DISARM_MS + 10) * rpm.MS for t in extra) if scenario == "disarm" else 0
    out["stale"] = sum(t > r.t0 + WAIT_MS * rpm.MS for t in extra) if scenario == "wait" else 0
    if scenario == "stall":
        out["late"] = sum(t > j.doses[j.failed_at - 1] + 100 * rpm.MS for t in extra) if j.failed_at else 0
    if scenario == "train":
        out["given"] = len(j.given)
    late = cmds[-5:] if scenario not in ("wait", "train", "stall") else []
    out["lost"] = bool(late) and not any(0 <= t - c < 1.0 for c in late for t in j.request_from)
    if out["lost"]:
        t = late[0] - 1.0
        out["sees"] = (sum(x > t for x in e.edges("RWD_DLVR")), e.v["RWD_DLVR"], e.v["RWD_WIT_CLAMP"], e.v["U104_ON"])
    return out


def _openers(r) -> int:
    """The presses that found no sequence open. From r.t0 on: as it powers up the latch goes high and low once by itself, which
    is no press."""
    n = running = 0
    for t, net, v in r.e.log:
        n += t >= r.t0 and net == "RWD_BTN_DEB" and v == 1 and not running
        running = v if net == "SEQ_RUN" else running
    return n


def _dip(r, dip, at_ms) -> dict:
    rails, depth, fall, held, rise = dip
    r.at(0, r.en.set_cmd, 1)
    r.run(at_ms)
    r.at(0, r.en.dip, {x: rpm.dip_wave(RAIL_TOP[x], depth, fall, held, rise) for x in rails.split(" and ")})
    r.run(6 if at_ms == 1 else 14)
    n = sum(t > r.t0 + 10 for t in r.j.request_from)        # the command itself is not one of them
    return {"extra": n, "first": n, "late": 0, "stale": 0, "lost": False}


def _disarmed(r) -> dict:
    r.at(400, r.j.disarm)
    for t, width in ((5000, 20), (6500, 176)) if not isinstance(r.j, rpm.FastJuicer) else ():     # no message in its light
        r.at(t, r.j._wit, False)
        r.at(t + width, r.j._wit, True)
    r.at(10000, r.j.rearm)                                  # the light returns 3415.8 ms later, or 3.4 to 5 s with the new pump
    for t in (900, 2400, 5005, 6620, 13440):
        r.tap(t, 40)
    r.run(END_MS)
    n = sum(t > r.t0 + 405 * rpm.MS for t in r.j.request_from)
    return {"extra": n, "first": n, "late": 0, "stale": 0, "lost": False}


def allowed(scenario: str, dial: int) -> int:
    return {"tasks": 0, "dip": 0, "disarmed": 0, "taps": 0, "train": 0, "second": 2 * dial}.get(scenario, dial)


def sweep_one(job) -> tuple:
    """(fault, {(dial, scenario, onset): result}) for one fault."""
    name, fault, pump = job
    circuit = circuits()[name]
    kind, name, *_ = fault
    boot_only = kind in ("part", "mcu", "enable") or kind == "pin" and (circuit[name.split(".")[0]][0], name.split(".")[1]) in rpm.CONFIG_PINS
    out = {}
    for d in DIALS:
        for s in scenarios(pump):
            if s == "dip" and d != DIALS[0] or kind == "enable" and s != "dip":
                continue                                    # without a dip the enable's own faults do nothing
            for on in ONSETS[:1] if boot_only else ONSETS:
                out[d, s, on] = run(circuit, fault, s, d, on, pump=pump)
    return fault, out


def excess(res: dict) -> tuple[int, tuple | None]:
    """The most doses over what was asked, and where."""
    worst, at = 0, None
    for (d, s, on), x in res.items():
        over = x["extra"] - allowed(s, d)
        if s == "second":
            over = max(over, x["first"] - d)
        if over > worst:
            worst, at = over, (d, s, on, x["extra"])
    return worst, at


def stale(res: dict) -> int:
    """The most doses of one press that waited for the next task command."""
    return max(x["stale"] for x in res.values())


def disarmed(res: dict) -> int:
    """The most doses that presses made while disarmed gave."""
    return max(x["extra"] for (_d, s, _o), x in res.items() if s == "disarmed")


def late(res: dict) -> int:
    """The most doses asked for after a disarm (C3: none)."""
    return max(x["late"] for x in res.values())


def circuits() -> dict[str, dict]:
    return {"board": rpm.CIRCUIT, "5i": rpm.CIRCUIT_5I, "5g": rpm.CIRCUIT_5G, "one": rpm.one_limit(rpm.CIRCUIT_5G)}


def sweep(name: str = "board", pump=rpm.FastJuicer) -> dict:
    with ProcessPoolExecutor(WORKERS) as ex:
        return dict(ex.map(sweep_one, [(name, f, pump) for f in rpm.faults(circuits()[name])], chunksize=2))


def _states(fault, pump) -> list[tuple]:
    """What the four alarm lines are made of: as the enable first releases, then every 50 ms through a sequence, a
    disarm and a re-arm."""
    r = rpm.Rig(rpm.CIRCUIT, seed=0, doses=4, fault=fault, params=PARAMS, settle_ms=5, pump=pump)
    nets = ("SEQ_LIT_OK", "LIT2", "SEQ_RUN", "DARK_LONG", "RWD_LOCK_Q", "RWD_LOCK2_Q")
    out = [tuple(r.e.v[n] for n in nets)]
    r.run(1200)
    r.tap()
    r.at(6000, r.j.disarm)
    r.at(12000, r.j.rearm)
    for _ in range(400):
        r.run(50)
        out.append(tuple(r.e.v[n] for n in nets))
    return out


def _at_dial_4(fault, pump) -> dict:
    return {s: {k: x[k] for k in ("extra", "late", "stale", "lost")} for s in scenarios(pump)
            for x in [run(rpm.CIRCUIT, fault, s, 4, None, pump=pump)]}


def _wrong(pair, pump) -> dict:
    """A pair's wrong doses, by kind."""
    out = {}
    for s, x in _at_dial_4(("both", *pair), pump).items():
        for k, v in (("over", x["extra"] - allowed(s, 4)), ("late", x["late"]), ("stale", x["stale"])):
            if v > 0:
                out[k] = max(out.get(k, 0), v)
    return out


def pairs(pump=rpm.FastJuicer) -> tuple[list, set, dict]:
    """(the logic and timing faults that change nothing at dial 4, those of them that move an alarm line for over
    300 ms or as the enable first releases, {pair: its wrong doses}). One draw, both from power-up; a pin or net is not
    paired with itself at the other level.
    LEFT OUT: a pair in which either fault alone changes any dose count at dial 4. Someone may notice the first one, but nothing
    says so, and such a pair can still run without end: runaways() covers those. Also left out are lead, enable and MCU faults."""
    faults = [f for f in rpm.faults(rpm.CIRCUIT) if f[0] not in ("lead", "mcu", "enable")]
    with ProcessPoolExecutor(WORKERS) as ex:
        good, sound = _at_dial_4(None, pump), _states(None, pump)
        silent = [f for f, x in zip(faults, ex.map(_at_dial_4, faults, itertools.repeat(pump), chunksize=4)) if x == good]
        shown = {f for f, x in zip(silent, ex.map(_states, silent, itertools.repeat(pump), chunksize=4))
                 if x[0] != sound[0] or sum(a != b for a, b in zip(x, sound)) > 6}
        both = [(a, b) for a, b in itertools.combinations(silent, 2) if a[:2] != b[:2]]
        return silent, shown, dict(zip(both, ex.map(_wrong, both, itertools.repeat(pump), chunksize=20)))


def runaway(pair, pump=rpm.FastJuicer, seed=0, dial=4, press=True, restart=False, circuit=None) -> bool:
    """Whether doses still come 60 to 75 s after one press (or with none). A sequence that does end can take 41 s: at dial 8, with a
    pulse that never ends and a budget always reloaded. `restart`: the pump is switched off and on first, a long dark that
    some pairs need before they run. `circuit`: the board's, unless given."""
    r = rpm.Rig(circuit, seed=seed, doses=dial, fault=("both", *pair), pump=pump)
    at = 12000.0 if restart else 0.0
    if restart:
        r.at(0, r.j.disarm)
        r.at(1000, r.j.rearm)
    if press:
        r.tap(at)
    r.run(at + 75000)
    return any(t > r.t0 + (at + 60000) * rpm.MS for t in r.j.doses)


def _runaway_draws(job) -> int:
    pair, pump, draws, name = job
    return sum(runaway(pair, pump, seed=k, dial=(4, 1, 8, 2)[k // 2 % 4], restart=bool(k % 2), circuit=circuits()[name]) for k in range(draws))


def runaways(pump=rpm.FastJuicer, draws=8, name: str = "board") -> tuple[int, dict]:
    """(how many pairs were run, {pair: in how many of `draws` it never stopped}), of ALL the single faults, noticed or not, two at
    a time from power-up, one press, dials 4, 1, 8 and 2 by turns, each also after the pump was off and on. The enable's faults are
    left out: without a dip of a rail they do nothing. A pair that runs only at a corner that no draw reached is missed."""
    faults = [f for f in rpm.faults(circuits()[name]) if f[0] != "enable"]
    both = [(a, b) for a, b in itertools.combinations(faults, 2) if a[:2] != b[:2]]
    with ProcessPoolExecutor(WORKERS) as ex:
        got = dict(zip(both, ex.map(_runaway_draws, [(p, pump, draws, name) for p in both], chunksize=50)))
    return len(both), {p: n for p, n in got.items() if n}


def _print_runaways(pump, name) -> None:
    n, res = runaways(pump, name=name)
    print(f"{n} pairs of all faults, {len(res)} never stop. Pair | draws of 8")
    for (a, b), k in res.items():
        print(label(a, circuits()[name]), "+", label(b, circuits()[name]), "|", k)


def _print_pairs(pump) -> None:
    silent, shown, res = pairs(pump)
    bad = {p: w for p, w in res.items() if w}
    print(f"{len(silent)} faults change nothing at dial 4; {len(shown)} of them move an alarm line. {len(res)} pairs, {len(bad)} wrong")
    for what, group in (("with a fault an alarm line shows", [w for p, w in bad.items() if shown & set(p)]),
                        ("without", [w for p, w in bad.items() if not shown & set(p)])):
        print(f"{len(group)} {what}: worst " + str({k: max((w.get(k, 0) for w in group), default=0) for k in ("over", "late", "stale")}))


def main() -> None:
    old = {"--old-pump", "--5g", "--one-limit"} & set(sys.argv)
    pump = rpm.Juicer if old else rpm.FastJuicer
    if "--pairs" in sys.argv:
        return _print_pairs(pump)
    if "--runaways" in sys.argv:
        return _print_runaways(pump, "5i" if "--5i" in sys.argv else "board")
    name = "5i" if "--5i" in sys.argv else "one" if "--one-limit" in sys.argv else "5g" if "--5g" in sys.argv else "board"
    circuit = circuits()[name]
    res = sweep(name, pump)
    print(f"{len(res)} faults, {sum(map(len, res.values()))} runs. Worst extra doses in a run at dial 1, 4, 8, by scenario")
    print("fault | " + " | ".join(scenarios(pump)) + " | over | after a disarm | waited for a task command | task rewards lost: "
          "DLVR edges, DLVR, witness dark, U104 on")
    for f, out in res.items():
        over, at = excess(out)
        cells = ["/".join(str(max(x["extra"] for (d, s, _o), x in out.items() if (d, s) == (dd, ss))) for dd in DIALS if (dd, ss, None) in out)
                 for ss in scenarios(pump)]
        lost = sorted({x["sees"] for x in out.values() if x["lost"]})
        where = sorted({s for (_d, s, _o), x in out.items() if x["lost"]})
        print(label(f, circuit), "|", " | ".join(cells), "|", f"+{over} {at}" if over else "", "|", late(out) or "", "|", stale(out) or "",
              "|", f"{lost} in {','.join(where)}" if lost else "")


if __name__ == "__main__":
    main()
