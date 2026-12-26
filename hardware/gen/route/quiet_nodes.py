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
- a fuse conducts (FUSE_OHM; ruling 200: F1, left open, put FAN_12V_RAW at megohms);
- a part with no value the solver knows (a diode, a comparator, a switch's off side) is open,
  which leaves its net the higher impedance.

HIGH_OHM and more is a high-impedance node: ruling 196's keep-away list, so nobody writes it by
hand. `sums()` adds up what every analog net couples into each node, on every layer, vias and
pads included, and `faults()` holds MAX_STEPS on it; reading L4 alone hid 13 steps on L1 and L3
(ruling 198). `steps()` is the noise figure the user agreed to: a neighbour of FULL_SCALE volts at FREQ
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

# the same between two on one layer, L3 or L4, and L1 or L6 (facing_capacitance.beside())
BESIDE_INNER = ((0.35, 0.0638), (0.4, 0.0479), (0.45, 0.0380), (0.5, 0.0311), (0.6, 0.0217),
                (0.75, 0.0133), (1.0, 0.0062), (1.25, 0.0029), (1.5, 0.0014), (2.0, 0.0003))
BESIDE_OUTER = ((0.35, 0.0219), (0.4, 0.0147), (0.45, 0.0104), (0.5, 0.0076), (0.6, 0.0043),
                (0.75, 0.0021), (1.0, 0.0009), (1.25, 0.0005), (1.5, 0.0003), (2.0, 0.0001))
LAYERS = ("F.Cu", "In2.Cu", "In3.Cu", "B.Cu")
OUTER = ("F.Cu", "B.Cu")
FACES = {"In2.Cu": ("In3.Cu",), "In3.Cu": ("In2.Cu",)}      # no plane between
# ACC_TRIG's clamp op-amp: its loop closes through a diode (D50), which this model leaves open, and
# at its open gain of 1000 A_ACC's own filter nodes read as megohms. Left out; its output is held
OPEN = ("U91",)
JUMPERS = ("J30", "J32")          # shunt headers: their pins are no source

FUSE_OHM = 1e-3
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
            amp = v.startswith(("OPA", "INA105")) and ref not in OPEN
            if kind.startswith("power") or (ref.startswith("J") and ref not in JUMPERS) \
                    or (kind == "output" and not amp) \
                    or v.startswith(("TMUX", "DAC8")):
                held.add(net)
    nets = [n for n in contract["nets"] if n not in held]
    ix = {n: k for k, n in enumerate(nets)}
    amps, two = [], []
    for ref, pin in sorted(parts.items()):
        v = val.get(ref, "")
        if v.startswith("OPA") and ref not in OPEN:
            size = 14 if "14" in pin else 8 if "8" in pin else 5
            amps += [(pin.get(str(o)), pin.get(str(m)), pin.get(str(p)), GBW["OPA"])
                     for o, m, p in UNITS[size]]
        elif v.startswith("INA105"):
            m, p = (ref, "-"), (ref, "+")
            ix[m], ix[p] = len(ix), len(ix) + 1
            two += [(pin["2"], m, 1 / 25e3), (m, pin["5"], 1 / 25e3), (pin["3"], p, 1 / 25e3),
                    (p, pin["1"], 1 / 25e3)]
            amps.append((pin["6"], m, p, GBW["INA105"]))
        elif ref[0] == "F" and ref[1:].isdigit() and len(pin) == 2:
            two.append((*pin.values(), 1 / FUSE_OHM))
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
    return _read(FACING_PF_PER_MM, d)


def _read(table: tuple, d: float) -> float:
    for (a, x), (b, y) in zip(table, table[1:]):
        if d < b:
            return x + (y - x) * (d - a) / (b - a)
    return 0.0


def beside(d: float, outer: bool) -> float:
    """pF/mm between two tracks on one layer, `d` mm centre to centre. Nearer than the table
    starts (no two nets are) it is the table's first figure or the facing one, the larger."""
    t = BESIDE_OUTER if outer else BESIDE_INNER
    if d < t[0][0]:
        return t[0][1] if outer else FACING_PF_PER_MM[0][1]
    return _read(t, d)


def _segs(route: dict, layer: str) -> list:
    return [(t["net"], tuple(a), tuple(b))
            for t in route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
            if t["layer"] == layer for a, b in zip(t["pts"], t["pts"][1:]) if a != b]


def _pad(pad) -> tuple:
    """`pad` as (net, ((x0, y0), (x1, y1)), layers or None where plated), or a ValueError. A box
    of four plain numbers would be read as a track, a thin diagonal across the pad: a review's
    figures were 0.2 to 0.3 steps wrong by it (ruling 202 (g))."""
    try:
        net, ((x0, y0), (x1, y1)), layers = pad
        ok = isinstance(net, str) and x0 <= x1 and y0 <= y1 \
            and (layers is None or (not isinstance(layers, str) and set(layers) <= set(LAYERS)))
    except (TypeError, ValueError):
        ok = False
    if not ok:
        raise ValueError(f"quiet_nodes: {pad!r} is not a pad: (net, ((x0, y0), (x1, y1)), layers "
                         f"of {LAYERS} or None where plated)")
    return net, ((x0, y0), (x1, y1)), LAYERS if layers is None else layers


def _discs(routes: list, pads: list) -> list:
    """[(net, box, layers)]: every via, as the square its ring stands in, and every pad."""
    out = []
    for r in routes:
        for v in r["vias"] + [f["via"] for f in r["fixed"] if "via" in f]:
            (x, y), h = v["at"], v["size"] / 2
            out.append((v["net"], (x, y, h), LAYERS))
    return out + [_pad(p) for p in pads]


def _off(x, y, shape) -> float:
    """From a point to a piece of copper as if it were a 0.25 mm track there: a segment
    (ax, ay, bx, by), a disc (x, y, r) or a box ((x0, y0), (x1, y1))."""
    if len(shape) == 4:
        ax, ay, bx, by = shape
        q = (bx - ax) ** 2 + (by - ay) ** 2
        s = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / q))
        return math.hypot(x - ax - s * (bx - ax), y - ay - s * (by - ay))
    if len(shape) == 3:
        return max(0.0, math.hypot(x - shape[0], y - shape[1]) - shape[2] + 0.125)
    (x0, y0), (x1, y1) = shape
    return math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1)) + 0.125


def _reach(shape) -> tuple:
    if len(shape) == 4:
        ax, ay, bx, by = shape
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)
    if len(shape) == 3:
        x, y, r = shape
        return x - r, y - r, x + r, y + r
    return (*shape[0], *shape[1])


# One signal under several names. J30's shunt joins A_MISC2_DIV or _MID to AO_R_BNC, the panel
# BNC of misc input 2, which AO_R_TPC drives through R222 and AADC_R records from AO_R_TPC; J32
# the same for AO_L, AADC_L and misc input 3.
ONE_SIGNAL = {"AO_R": "A_MISC2", "AADC_R": "A_MISC2", "AO_L": "A_MISC3", "AADC_L": "A_MISC3"}


def channel(net: str) -> str:
    """The signal a net carries: `A_PD2_RC1` and `A_PD2_DAC` are both PD2's. Copper of one
    signal beside its own is no crosstalk."""
    m = re.match(r"A_(?:EYE_[LR][XYP]|JOY_[XY]|[A-Z]+\d?)(?=_|$)|(?:AO|AADC)_[LR](?=_|$)"
                 r"|INTAN_AO\d", net)
    return ONE_SIGNAL.get(m[0], m[0]) if m else net


def is_analog(net: str) -> bool:
    """A net that carries an analog signal, not one that carries its return."""
    return net.startswith(("A_", "AO_", "AADC_", "INTAN_AO")) \
        and not re.search("GND|AOG|SHLD|SPARE|VREF|_BCLK|_LRCK|_DOUT|_SCKI|_MD[01]$|_FMT", net)


def coupled(routes: list, victims, pads: list = (), aggressors=is_analog,
            step: float = 0.05) -> dict:
    """{victim: {aggressor: [pF, least distance in plan mm]}} over the route files `routes` and
    `pads` [(net, box, layers or None where plated)], on every layer.

    Along each track of a victim, the nearest copper of each aggressor on the same layer
    (beside()) and, for L3 and L4, on the other (facing()); then, round each via and pad of the
    victim, each aggressor track that passes on a layer the via or pad is on, and each via.
    A via is a ring on all four signal layers. Pad to pad is the part's own, and not read. L1
    and L6 have a plane between them and every other signal layer."""
    discs = _discs(routes, pads)
    grid, lines = {}, []
    for k, (net, shape, layers, kind) in enumerate(
            [(n, (*a, *b), (ly,), "t") for r in routes for ly in LAYERS for n, a, b in _segs(r, ly)]
            + [(n, b, ls, "d") for n, b, ls in discs]):
        lines.append((net, shape, kind))
        if not aggressors(net):
            continue
        x0, y0, x1, y1 = _reach(shape)
        for ly in layers:
            for x in range(math.floor(x0 - 2), math.floor(x1 + 2) + 1):
                for y in range(math.floor(y0 - 2), math.floor(y1 + 2) + 1):
                    grid.setdefault((ly, x, y), []).append(k)
    out = {}

    def add(v, a, pf, d):
        c = out.setdefault(v, {}).setdefault(a, [0.0, 9.0])
        c[0] += pf
        c[1] = min(c[1], d)

    rings = {}
    for net, shape, layers in discs:
        for ly in layers:
            rings.setdefault((net, ly), []).append(shape)

    def under(net, x, y, ly):       # a track under its own via's ring or pad: read once, there
        return any(_off(x, y, q) <= 0.125 for q in rings.get((net, ly), ()))

    def nearest(v, x, y, ly):
        best = {}
        for k in grid.get((ly, math.floor(x), math.floor(y)), ()):
            a, shape, _ = lines[k]
            if a != v and channel(a) != channel(v):
                d = _off(x, y, shape)
                if d < best.get(a, 2.0):
                    best[a] = d
        return best
    for r in routes:
        for ly in LAYERS:
            for v, a, b in _segs(r, ly):
                if v not in victims:
                    continue
                L = math.dist(a, b)
                n = max(1, math.ceil(L / step))
                for j in range(n):
                    x, y = (a[i] + (b[i] - a[i]) * (j + 0.5) / n for i in (0, 1))
                    if under(v, x, y, ly):
                        continue
                    for on in (ly,) + FACES.get(ly, ()):
                        for net, d in nearest(v, x, y, on).items():
                            c = beside(d, ly in OUTER) if on == ly else facing(d)
                            add(v, net, c * L / n, d)
    for v, shape, layers in discs:
        if v not in victims:
            continue
        x0, y0, x1, y1 = _reach(shape)
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        for ly in layers:
            seen = {k for i in range(math.floor(x0), math.floor(x1) + 1)
                    for j in range(math.floor(y0), math.floor(y1) + 1)
                    for k in grid.get((ly, i, j), ())}
            for k in seen:
                net, other, kind = lines[k]
                if net == v or channel(net) == channel(v):
                    continue
                if kind == "t":
                    ax, ay, bx, by = other
                    L = math.hypot(bx - ax, by - ay)
                    n = max(1, math.ceil(L / step))
                    for j in range(n):
                        t = (j + 0.5) / n
                        px, py = ax + (bx - ax) * t, ay + (by - ay) * t
                        d = _off(px, py, shape)
                        if d < 2.0 and not under(net, px, py, ly):
                            add(v, net, beside(d, ly in OUTER) * L / n, d)
                elif len(shape) == len(other) == 3 or (len(shape) == 3) != (len(other) == 3):
                    p, q = (shape, other) if len(shape) == 3 else (other, shape)
                    d = max(0.0, _off(p[0], p[1], q) - p[2] + 0.125)
                    if d < 2.0:
                        add(v, net, beside(d, ly in OUTER) * 2 * p[2], d)
    return out


def sums(routes: list, contract: dict, pads: list = (), **kw) -> dict:
    """{net: (steps from every aggressor together, [(steps, aggressor, mm), ...])}."""
    z = {n: o for n, o in transimpedance(contract).items()
         if o >= 30.0 and len(contract["nets"][n]) > 1}
    out = {}
    for v, d in coupled(routes, z, pads, **kw).items():
        rows = sorted(((steps(z[v], pf), a, mm) for a, (pf, mm) in d.items()), reverse=True)
        out[v] = (sum(r[0] for r in rows), rows)
    return out




# The five eye clamps (ruling 196 (c), an exception by name): {node: steps after stage 9}. Their
# aggressors are the other eye channels, the joystick and the ambient level, slow signals: at
# 500 Hz the same copper gives a twentieth of this. A later stage may add LISTED_ADD.
LISTED = {"A_EYE_LX_CLAMP": 5.26, "A_EYE_RX_CLAMP": 5.03, "A_EYE_LP_CLAMP": 4.86,
          "A_EYE_LY_CLAMP": 4.37, "A_EYE_RP_CLAMP": 2.07}
LISTED_ADD = 0.1


def faults(earlier: list, route: dict, contract: dict, pads: list = ()) -> list:
    """Ruling 196 (c) on one stage's copper, `route`, with the route files `earlier` in place:

    ("steps", node, steps, steps before, worst aggressors) where a node takes more than MAX_STEPS
    from every aggressor together and this stage added to it; for a node of LISTED, where it
    takes over LISTED_ADD more than its figure there;
    ("faces", net, node, mm) for an L4 track of this stage, or of an earlier one over this
    stage's copper, within KEEP_MM in plan of L3 or L4 copper of a node of HIGH_OHM or more."""
    z = transimpedance(contract)
    was, now = sums(earlier, contract, pads), sums(earlier + [route], contract, pads)
    bad = []
    for v, (total, rows) in sorted(now.items()):
        old = was.get(v, (0.0, ()))[0]
        limit = LISTED[v] + LISTED_ADD if v in LISTED else MAX_STEPS
        if total > limit + 1e-9 and total - old > 0.005:
            bad.append(("steps", v, round(total, 2), round(old, 2),
                        [(round(s, 2), a, round(d, 2)) for s, a, d in rows[:3]]))
    high = {n for n, o in z.items() if o >= HIGH_OHM and len(contract["nets"][n]) > 1}
    old = facing_l4(earlier, high, pads)
    for (a, v), mm in sorted(facing_l4(earlier + [route], high, pads).items()):
        if mm < KEEP_MM - 1e-6 and mm < old.get((a, v), 9.0) - 1e-6:
            bad.append(("faces", a, v, round(mm, 2)))
    return bad


def facing_l4(routes: list, nodes, pads: list = (), step: float = 0.05) -> dict:
    """{(net, node): mm}: how near, in plan and centre to centre, an analog net's L4 track comes
    to another signal's node, its L3 and L4 tracks, vias and plated pads (a pad as a via whose
    ring is the pad's edge); only those under 2 mm."""
    grid = {}
    for v, shape in [(n, (*a, *b)) for r in routes for ly in ("In2.Cu", "In3.Cu")
                     for n, a, b in _segs(r, ly) if n in nodes] \
            + [(n, q) for n, q, layers in _discs(routes, pads) if n in nodes and "In3.Cu" in layers]:
        x0, y0, x1, y1 = _reach(shape)
        for x in range(math.floor(x0 - 2), math.floor(x1 + 2) + 1):
            for y in range(math.floor(y0 - 2), math.floor(y1 + 2) + 1):
                grid.setdefault((x, y), []).append((v, shape))
    out = {}
    for net, a, b in (q for r in routes for q in _segs(r, "In3.Cu") if is_analog(q[0])):
        n = max(1, math.ceil(math.dist(a, b) / step))
        for j in range(n + 1):
            x, y = (a[i] + (b[i] - a[i]) * j / n for i in (0, 1))
            for v, shape in grid.get((math.floor(x), math.floor(y)), ()):
                if channel(v) != channel(net):
                    d = _off(x, y, shape) + (0.0 if len(shape) == 4 else 0.175)
                    if d < min(2.0, out.get((net, v), 9.0)):
                        out[net, v] = d
    return out
