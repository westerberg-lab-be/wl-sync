"""The capacitance between two tracks on the breakout's facing signal layers, L3 and L4
(constraints.md N-17, ruling 125). Prints the two tables judge_layout holds (FACING_PF_PER_MM,
FACING_WIDE_PF_PER_MM) and the
capacitance of a track with nothing facing it (OWN_PF_PER_MM's inner figure).

    python3 hardware/gen/facing_capacitance.py

A 2-D finite-volume solution of Laplace's equation in the stack's cross-section between the L2
and L5 planes, both grounded: core, the L3 copper in prepreg, the gap, the L4 copper, core. One
track at 1 V, the other grounded; the charge on the second is the mutual capacitance. Uniform
12.5 um mesh; halving it moves the aligned figure by under 1%. Needs numpy only.
"""
from __future__ import annotations

import numpy as np

E0 = 8.8541878e-3                 # pF/mm
CORE, CORE_DK = 0.430, 4.6        # PCBWay's 6-layer build no. 2 (constraints.md S-3)
PP_DK, CU = 4.74, 0.035
H = 0.0125
# PCBWay's published L3-L4 prepreg, pressed between two half-full layers. Between bare ones the
# same resin also fills the other half of both: PUBLISHED - 2 * CU / 2, on the mesh. A test
# holds these four figures to the board's own STACKUP, and judge_layout's tables to this solver.
PUBLISHED = 0.161
GAP = round((PUBLISHED - CU) / H) * H       # 0.125
OUTER_PP = 0.1785                 # L1 to L2 and L5 to L6
BESIDE = (0.35, 0.4, 0.45, 0.5, 0.6, 0.75, 1.0, 1.25, 1.5, 2.0)     # one layer's centres apart
OFFSETS = (0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.75, 1.0, 1.25, 1.5, 2.0)
# the bound for a wider aggressor: one this wide, by its near edge (past 1.0 mm of width the
# coupling moves by under 0.2%), in a domain wide enough to hold it
WIDE, WIDE_HALF = 3.0, 6.0
EDGES = (-1.5, -1.0, -0.75, -0.5, -0.375, -0.3, -0.25, -0.2, -0.125, -0.05, 0.0, 0.05, 0.125,
         0.2, 0.25, 0.3, 0.375, 0.5, 0.625, 0.8, 1.0, 1.25, 1.5, 2.0)


def solve(offset: float, w: float = 0.25, gap: float = GAP, half: float = 2.0,
          rounds: int = 20000, tol: float = 1e-7, wa: float | None = None) -> tuple[float, float]:
    """(total, mutual) capacitance, pF/mm, of a `w` mm victim and a `wa` mm aggressor (`w`
    unless given) `offset` apart in plan, centre to centre, by red-black successive
    over-relaxation."""
    wa = w if wa is None else wa
    def n(t):
        return int(round(t / H))
    c, k, g = n(CORE), n(CU), n(gap)
    rows, cols = 2 * c + 2 * k + g, 2 * n(half)
    dk = np.full(rows, PP_DK)
    dk[:c] = dk[c + k + g + k:] = CORE_DK
    x = np.arange(cols + 1) * H - half
    v = np.zeros((rows + 1, cols + 1))
    held = np.zeros_like(v, bool)
    held[[0, -1]] = held[:, [0, -1]] = True
    one, two = np.zeros_like(held), np.zeros_like(held)
    one[c:c + k + 1, np.abs(x) <= w / 2 + 1e-9] = True
    two[c + k + g:c + 2 * k + g + 1, np.abs(x - offset) <= wa / 2 + 1e-9] = True
    return _charges(v, held, one, two, dk, rounds, tol)


def beside(offset: float, outer: bool, w: float = 0.25, rounds: int = 20000,
           tol: float = 1e-7) -> tuple[float, float]:
    """(total, mutual) capacitance, pF/mm, of two `w` mm tracks on ONE layer, `offset` apart
    centre to centre: on L3 or L4 between the L2 and L5 planes, or on an outer layer (`outer`)
    over its prepreg and plane, bare copper with 2 mm of air above it."""
    def n(t):
        return int(round(t / H))
    below, k = n(OUTER_PP if outer else CORE), n(CU)
    above = n(2.0 if outer else GAP + CU + CORE)
    rows, cols = below + k + above, 2 * n(3.0)
    dk = np.full(rows, 1.0 if outer else PP_DK)
    if outer:
        dk[:below] = PP_DK
    else:
        dk[:below] = dk[rows - n(CORE):] = CORE_DK
    x = np.arange(cols + 1) * H - 3.0 + offset / 2
    v = np.zeros((rows + 1, cols + 1))
    held = np.zeros_like(v, bool)
    held[[0, -1]] = held[:, [0, -1]] = True
    one, two = np.zeros_like(held), np.zeros_like(held)
    one[below:below + k + 1, np.abs(x) <= w / 2 + 1e-9] = True
    two[below:below + k + 1, np.abs(x - offset) <= w / 2 + 1e-9] = True
    return _charges(v, held, one, two, dk, rounds, tol)


def _charges(v, held, one, two, dk, rounds, tol) -> tuple[float, float]:
    """The charge on `one` at 1 V and, turned round, on `two` at 0 V: successive over-relaxation
    from the start `v`, `held` nodes at 0."""
    rows, cols = len(dk), v.shape[1] - 1
    held |= one | two
    v[one] = 1.0
    up = np.concatenate([[0.0], dk])[:, None]          # the edge above each row of nodes
    dn = np.concatenate([dk, [0.0]])[:, None]
    side = (up + dn) / 2
    total = up + dn + 2 * side
    i, j = np.indices(v.shape)
    sor = 2 / (1 + np.sin(np.pi / max(rows, cols)))
    pad = ((1, 1), (1, 1))

    def around():
        q = np.pad(v, pad)
        return up * q[:-2, 1:-1] + dn * q[2:, 1:-1] + side * (q[1:-1, :-2] + q[1:-1, 2:])
    for _ in range(rounds):
        worst = 0.0
        for colour in (0, 1):
            m = ~held & ((i + j) % 2 == colour)
            step = (around() / total - v)[m]
            v[m] += sor * step
            worst = max(worst, np.abs(step).max())
        if worst < tol:
            break
    charge = (total * v - around()) * E0
    return float(charge[one].sum()), float(-charge[two].sum())


if __name__ == "__main__":
    for d in OFFSETS:
        print(f"two 0.25 mm tracks, {d:.2f} mm apart: {solve(d, half=WIDE_HALF)[1]:.4f} pF/mm")
    for e in EDGES:
        c = solve(e + WIDE / 2, wa=WIDE, half=WIDE_HALF, tol=1e-8)[1]
        print(f"a {WIDE:g} mm aggressor, its near edge {e:.3f} mm from the victim's centre: "
              f"{c:.4f} pF/mm")
    for outer in (False, True):
        for d in BESIDE:
            print(f"two on {'L1 or L6' if outer else 'L3 or L4'}, {d:.2f} mm apart: "
                  f"{beside(d, outer)[1]:.4f} pF/mm")
    print(f"0.2 mm track, nothing facing it: {solve(1.9, w=0.2)[0]:.4f} pF/mm")
