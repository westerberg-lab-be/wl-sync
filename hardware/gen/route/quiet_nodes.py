"""How far a net of the analog part moves the board's readings when a little current is
coupled into it, from the netlist (rev B fiber, task 11d part B3, ruling 196 (c)).

An L4 track of an A_* net faces L3 with no plane between (0.126 mm of prepreg). The current a
neighbour couples into a net is w C V; what it does there is that current times the net's
TRANSIMPEDANCE: the largest voltage 1 A into the net makes at the net itself or at any op-amp's
output, at FREQ. A driven net has almost none, a filter or summing node has kilohms.
`transimpedance()` solves it for every net at once by nodal analysis of the contract's R, C,
op-amps and INA105s:

- grounds, supplies, connector nets and the outputs of every other part are held at 0;
- an op-amp's gain is its gain-bandwidth over FREQ (GBW), its output has no resistance of its
  own; an INA105 is an op-amp and its four 25k;
- a part with no value the solver knows (a diode, a comparator, a switch's off side) is open,
  which leaves its net the higher impedance.

HIGH_OHM and more is a high-impedance node: ruling 196's keep-away list, so nobody writes it by
hand. `steps()` is the noise figure the user agreed to: a neighbour of FULL_SCALE volts at FREQ
over a facing capacitance, in the recording card's 16-bit steps on +/-10 V.
"""
from __future__ import annotations

import math
import re

FREQ = 10e3                       # Hz, the neighbour's
FULL_SCALE = 10.0                 # V, its amplitude
STEP_V = 20.0 / 65536             # the PXIe-6353's step at 16 bits on +/-10 V
HIGH_OHM = 1000.0
MAX_STEPS = 2.0                   # the user, 2026-12-24
KEEP_MM = 1.0                     # an L4 track to a high-impedance node on L3: centre to centre, in plan

# pF/mm between an L3 and an L4 track of 0.25 mm at a distance in plan, mm: the judge's table
# (judge_layout.FACING_PF_PER_MM; a test holds the two equal)
FACING_PF_PER_MM = ((0.0, 0.1161), (0.05, 0.1134), (0.1, 0.1060), (0.2, 0.0832), (0.3, 0.0585),
                    (0.4, 0.0402), (0.5, 0.0284), (0.6, 0.0205), (0.75, 0.0129), (1.0, 0.0061),
                    (1.25, 0.0029), (1.5, 0.0014), (2.0, 0.0003))

GBW = {"OPA": 10e6, "INA105": 2e6}   # Hz: the OPA192/197's; the INA105's is 1 MHz at a noise gain of 2
UNITS = {14: ((1, 2, 3), (7, 6, 5), (8, 9, 10), (14, 13, 12)),     # (out, -, +) by package
         8: ((1, 2, 3), (7, 6, 5)), 5: ((1, 4, 3),)}
MULT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "k": 1e3, "M": 1e6}


def value(text: str):
    """'7.32k 0.1%' -> 7320.0, '2.2nF C0G' -> 2.2e-9; None when it is no value (DNP)."""
    m = re.match(r"([\d.]+)\s*([pnukM]?)", text or "")
    return float(m[1]) * MULT.get(m[2], 1.0) if m else None


def transimpedance(contract: dict, freq: float = FREQ) -> dict:
    """{net: ohms}, as the module docstring defines it."""
    parts, held = {}, set()
    val = contract["component_values"]
    for net, pins in contract["nets"].items():
        for ref, num, _func, kind in pins:
            parts.setdefault(ref, {})[num] = net
            v = val.get(ref, "")
            amp = v.startswith(("OPA", "INA105"))
            if kind.startswith("power") or ref.startswith("J") or (kind == "output" and not amp) \
                    or v.startswith(("TMUX", "DAC8")):
                held.add(net)
    nets = [n for n in contract["nets"] if n not in held]
    ix = {n: k for k, n in enumerate(nets)}
    amps, two = [], []
    for ref, pin in sorted(parts.items()):
        v = val.get(ref, "")
        if v.startswith("OPA"):
            size = 14 if "14" in pin else 8 if "8" in pin else 5
            amps += [(pin.get(str(o)), pin.get(str(m)), pin.get(str(p)), GBW["OPA"])
                     for o, m, p in UNITS[size]]
        elif v.startswith("INA105"):
            m, p = (ref, "-"), (ref, "+")
            ix[m], ix[p] = len(ix), len(ix) + 1
            two += [(pin["2"], m, 1 / 25e3), (m, pin["5"], 1 / 25e3), (pin["3"], p, 1 / 25e3),
                    (p, pin["1"], 1 / 25e3)]
            amps.append((pin["6"], m, p, GBW["INA105"]))
        elif ref[0] in "RC" and ref[1:].isdigit() and len(pin) == 2:
            x = value(v)
            if x is not None:
                y = 1 / max(x, 1e-3) if ref[0] == "R" else 2j * math.pi * freq * x
                two.append((*pin.values(), y))
    amps = [a for a in amps if a[0] in ix]
    # the parts of the circuit that share no node but a held one, each solved by itself
    root = {k: k for k in ix}

    def find(k):
        while root[k] != k:
            root[k] = root[root[k]]
            k = root[k]
        return k
    for a, b, *_ in two + amps + [(m, p) for _, m, p, _ in amps]:
        if a in ix and b in ix:
            root[find(a)] = find(b)
    for o, _, p, _ in amps:
        if p in ix:
            root[find(o)] = find(p)
    groups = {}
    for k in ix:
        groups.setdefault(find(k), []).append(k)
    out = {net: 0.0 for net in held}
    for keys in groups.values():
        at = {k: i for i, k in enumerate(keys)}
        own = [a for a in amps if a[0] in at]
        n, size = len(keys), len(keys) + len(own)
        A = [[0j] * size for _ in range(size)]
        for i in range(n):
            A[i][i] = 1e-9 + 0j
        for a, b, y in two:
            i, j = at.get(a), at.get(b)
            if i is not None:
                A[i][i] += y
            if j is not None:
                A[j][j] += y
            if i is not None and j is not None:
                A[i][j] -= y
                A[j][i] -= y
        for k, (o, m, p, gbw) in enumerate(own):
            r = n + k
            A[at[o]][r] = 1.0                     # its output current
            A[r][at[o]] = 1j * freq / gbw         # Vo / gain = V+ - V-
            if m in at:
                A[r][at[m]] += 1.0
            if p in at:
                A[r][at[p]] -= 1.0
        Z = _inverse(A)
        outs = {at[a[0]] for a in own}
        for k in keys:
            if isinstance(k, str):
                out[k] = max(abs(Z[i][at[k]]) for i in outs | {at[k]})
    return out


def _inverse(A: list) -> list:
    """Gauss-Jordan with row pivots. Plain Python: the pieces are small, and a threaded BLAS
    hung here on a loaded machine (2026-12-24)."""
    n = len(A)
    M = [list(row) + [1.0 + 0j if i == j else 0j for j in range(n)] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        d = M[c][c]
        M[c] = [x / d for x in M[c]]
        for r in range(n):
            f = M[r][c]
            if r != c and f:
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [row[n:] for row in M]


def high_nodes(contract: dict) -> dict:
    """{net: ohms} of the nets of HIGH_OHM or more."""
    return {n: z for n, z in transimpedance(contract).items() if z >= HIGH_OHM}


def steps(ohm: float, pf: float) -> float:
    return 2 * math.pi * FREQ * pf * 1e-12 * FULL_SCALE * ohm / STEP_V


def facing(d: float) -> float:
    """pF/mm at `d` mm in plan."""
    for (a, x), (b, y) in zip(FACING_PF_PER_MM, FACING_PF_PER_MM[1:]):
        if d < b:
            return x + (y - x) * (d - a) / (b - a)
    return 0.0


def _segs(route: dict, layer: str) -> list:
    return [(t["net"], tuple(a), tuple(b))
            for t in route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
            if t["layer"] == layer for a, b in zip(t["pts"], t["pts"][1:]) if a != b]


def coupled(routes: list, is_ours, step: float = 0.05) -> dict:
    """{(L4 net, L3 net): [pF, least distance in plan mm, mm run side by side]} over the route
    files `routes`, for each L4 net `is_ours(net)`: the facing table summed along the L4 track,
    at its distance from the nearest copper of the L3 net."""
    l3 = [s for r in routes for s in _segs(r, "In2.Cu")]
    l4 = [s for r in routes for s in _segs(r, "In3.Cu") if is_ours(s[0])]
    grid = {}
    for i, (_, a, b) in enumerate(l3):
        for x in range(math.floor(min(a[0], b[0]) - 2), math.floor(max(a[0], b[0]) + 2) + 1):
            for y in range(math.floor(min(a[1], b[1]) - 2), math.floor(max(a[1], b[1]) + 2) + 1):
                grid.setdefault((x, y), []).append(i)
    out = {}
    for net, a, b in l4:
        L = math.dist(a, b)
        k = max(1, math.ceil(L / step))
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for j in range(k):
            t = (j + 0.5) / k
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            best = {}
            for i in grid.get((math.floor(x), math.floor(y)), ()):
                other, p, q = l3[i]
                if other == net:
                    continue
                e = math.dist(p, q)
                vx, vy = (q[0] - p[0]) / e, (q[1] - p[1]) / e
                s = max(0.0, min(e, (x - p[0]) * vx + (y - p[1]) * vy))
                d = math.hypot(x - p[0] - s * vx, y - p[1] - s * vy)
                if d < 2.0 and d < best.get(other, (9.0,))[0]:
                    best[other] = (d, abs(ux * vx + uy * vy) > 0.94)
            for other, (d, along) in best.items():
                c = out.setdefault((net, other), [0.0, 9.0, 0.0])
                c[0] += facing(d) * L / k
                c[1] = min(c[1], d)
                c[2] += L / k if along and d <= KEEP_MM else 0.0
    return out


def faults(routes: list, contract: dict, is_ours) -> list:
    """Ruling 196 (c) and (d): [(what, L4 net, L3 net, value)] for each L4 track of `is_ours`
    that faces a high-impedance node (within KEEP_MM), and each pair over MAX_STEPS."""
    z = transimpedance(contract)
    bad = []
    for (a, v), (pf, d, _) in sorted(coupled(routes, is_ours).items()):
        if z[v] >= HIGH_OHM and d < KEEP_MM:
            bad.append(("faces", a, v, round(d, 3)))
        if steps(z[v], pf) > MAX_STEPS:
            bad.append(("steps", a, v, round(steps(z[v], pf), 2)))
    return bad
