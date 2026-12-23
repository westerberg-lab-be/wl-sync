"""The reward path's single-fault sweep (rev B three-sided Task 5g, fix round 1).

    python3 hardware/gen/reward_path_faults.py [--one-limit]

Every fault of `reward_path_model.faults()`, one at a time: each logic input open (both levels), each
net stuck (both levels; an open output is this), each IC with all its outputs at one level, and each
timing part or node at both extremes. From power-up, appearing while idle, and appearing in a dose.
Each at dial 1, 4 and 8 (1 turn), with:
  tasks    no press, a task command every 1.3 s
  press    one press
  both     one press, with task commands every 1.3 s from 0.65 s on
  second   a second press 14 s after the first
  held     the button held 20 s, its contact bouncing open for 5 ms as it is let go; task commands
  dip      no press; one task command held high while +5V dips to 3.0 V at 20 V/ms for 60 us (dial 1 only)
  disarm   one press; PRIME 1 s later, and the box re-armed at once: "late" doses are those asked for after it
"Extra" doses are requests the Juicer took from light that did not begin with a task command.
`--one-limit` runs commit c7c0f5e's sequencer, the control.
"""
from __future__ import annotations

import sys
import tomllib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import reward_path_model as rpm  # noqa: E402

SCENARIOS = ("tasks", "press", "both", "second", "held", "dip", "disarm")
DIALS = (1, 4, 8)
ONSETS = (None, 900.0, 1500.0)      # ms after power-up; the press is at 1200
PERIOD_MS, SECOND_MS, END_MS = 1300.0, 14000.0, 27000.0
DISARM_MS = 1000.0
PARAMS = tomllib.loads((Path(__file__).parents[1] / "datasheet-params.toml").read_text())
DOSE_LINES = {"DOSE_1", "DOSE_2", "DOSE_4"}


def label(fault: tuple, circuit: dict) -> str:
    kind, name, *lv = fault
    lvl = ("low", "high")[lv[0]] if lv else ""
    if kind == "pin":
        ref, pin = name.split(".")
        return f"{ref} pin {pin} ({circuit[ref][1][pin]}) open, reads {lvl}"
    if kind == "package":
        return f"{name} all outputs {lvl}"
    return f"{name} stuck {lvl}" if kind == "net" else name


def run(circuit, fault, scenario: str, dial: int, onset, seed=0) -> dict:
    """extra: doses not asked for by a command, by press (`first`: before the second press); lost: none of
    the last five commands was answered; what the box's records then show."""
    r = rpm.Rig(circuit, seed=seed, doses=dial, fault=fault, onset_ms=onset,
                params=PARAMS if scenario == "dip" else None)
    if scenario == "dip":
        return _dip(r)
    cmds = []
    if scenario in ("tasks", "both", "held"):
        for k in range(int((END_MS - 1000) / PERIOD_MS)):
            t = (PERIOD_MS / 2 if scenario != "tasks" else 0.0) + PERIOD_MS * k
            r.command(t)
            cmds.append(r.t0 + t * rpm.MS)
    if scenario == "held":
        r.at(0, r.c.press)
        for t, f in ((20000, r.c.release), (20005, r.c.press), (20008, r.c.release)):
            r.at(t, f)
    elif scenario != "tasks":
        r.tap()
    if scenario == "disarm":
        r.at(DISARM_MS, r.j.disarm)
        r.at(DISARM_MS, r.j.rearm)
    if scenario == "second":
        r.tap(SECOND_MS)
    r.run(END_MS)
    e, j = r.e, r.j
    extra = [t for t in j.request_from if not any(0 <= t - c < 1.0 for c in cmds)]
    out = {"extra": len(extra), "first": sum(t < r.t0 + SECOND_MS * rpm.MS for t in extra)}
    out["late"] = sum(t > r.t0 + (DISARM_MS + 10) * rpm.MS for t in extra) if scenario == "disarm" else 0
    late = cmds[-5:]
    out["lost"] = bool(late) and not any(0 <= t - c < 1.0 for c in late for t in j.request_from)
    if out["lost"]:
        t = late[0] - 1.0
        out["sees"] = (sum(x > t for x in e.edges("RWD_DLVR")), e.v["RWD_DLVR"], e.v["RWD_WIT_CLAMP"], e.v["U104_ON"])
    return out


def _dip(r) -> dict:
    r.at(0, r.en.set_cmd, 1)
    r.run(1)
    r.at(0, r.en.dip, {"+5V": rpm.dip_wave(5.0, 3.0, 20.0, 60.0, 20.0)})
    r.run(6)
    n = sum(t > r.t0 + 10 for t in r.j.request_from)        # the command itself is not one of them
    return {"extra": n, "first": n, "late": 0, "lost": False}


def allowed(scenario: str, dial: int) -> int:
    return {"tasks": 0, "dip": 0, "second": 2 * dial}.get(scenario, dial)


def sweep_one(job) -> tuple:
    """(fault, {(dial, scenario, onset): result}) for one fault."""
    one, fault = job
    circuit = rpm.one_limit(rpm.CIRCUIT) if one else rpm.CIRCUIT
    kind, name, *_ = fault
    boot_only = kind == "part" or kind == "pin" and (circuit[name.split(".")[0]][0], name.split(".")[1]) in rpm.CONFIG_PINS
    out = {}
    for d in DIALS:
        for s in SCENARIOS:
            if s == "dip" and d != DIALS[0]:
                continue
            for on in ONSETS[:1] if boot_only else ONSETS:
                out[d, s, on] = run(circuit, fault, s, d, on)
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


def late(res: dict) -> int:
    """The most doses asked for after a disarm (C3: none)."""
    return max(x["late"] for x in res.values())


def sweep(one=False) -> dict:
    circuit = rpm.one_limit(rpm.CIRCUIT) if one else rpm.CIRCUIT
    with ProcessPoolExecutor() as ex:
        return dict(ex.map(sweep_one, [(one, f) for f in rpm.faults(circuit)], chunksize=2))


def main() -> None:
    one = "--one-limit" in sys.argv
    circuit = rpm.one_limit(rpm.CIRCUIT) if one else rpm.CIRCUIT
    res = sweep(one)
    print(f"{len(res)} faults, {sum(map(len, res.values()))} runs. Worst extra doses in a run at dial 1, 4, 8, by scenario")
    print("fault | " + " | ".join(SCENARIOS) + " | over | after a disarm | task rewards lost: DLVR edges, DLVR, witness dark, U104 on")
    for f, out in res.items():
        over, at = excess(out)
        cells = ["/".join(str(max(x["extra"] for (d, s, _o), x in out.items() if (d, s) == (dd, ss))) for dd in DIALS if (dd, ss, None) in out)
                 for ss in SCENARIOS]
        lost = sorted({x["sees"] for x in out.values() if x["lost"]})
        where = sorted({s for (_d, s, _o), x in out.items() if x["lost"]})
        print(label(f, circuit), "|", " | ".join(cells), "|", f"+{over} {at}" if over else "", "|", late(out) or "", "|",
              f"{lost} in {','.join(where)}" if lost else "")


if __name__ == "__main__":
    main()
