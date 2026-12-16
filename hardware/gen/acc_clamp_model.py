"""A macro-model of ACC_TRIG_FB's active clamp (U91, an OPA192, with D50 and C223), for
tests/hardware/test_booth_fiber.py: rev B three-sided Task 4 fix round 3, ruling 159 (p).

WHAT THIS IS, AND WHAT IT IS NOT. It is not TI's OPA192 PSpice model. It is a two-pole
macro-model built from the datasheet's own curves (TI SBOS620E, [acc_clamp] in
hardware/datasheet-params.toml): unity-gain bandwidth 10 MHz (p.8, Figure 16), a second pole
for the phase Figure 16 shows falling above about 2 MHz, and an open-loop output impedance of
375 ohm (p.8, Figure 31) that may roll off above a corner frequency. Those three figures are
bracketed by a family of models, not fitted to one, and every check runs over the whole family.

HOW FAR IT IS TRUSTED. TI's Table 3 (SBOS620E p.27) gives TI's own calculated phase margin for
eight isolation-resistor / capacitive-load pairs. `table3_optimism()` runs each family member
through those same eight circuits and returns, per member, the most that member's phase margin
exceeds TI's. The test's rule (test_acc_trig_defined_at_sentinel, fix round 4): every member
must give at least 45 degrees, flat, at every operating point; and the family is accepted only
if at least one member is no more than 2 degrees more optimistic than Table 3 anywhere
([acc_clamp] calibrated_optimism_max_deg), so the family cannot consist only of models that
flatter the OPA192. A linear model cannot reproduce the OPA192's patented output stage at 1 nF
(it is pessimistic there), which is the direction that only makes the check harder.

THE TIME DOMAIN. `simulate()` integrates the step to the sentinel: an integrator for the first
pole limited to the slew rate (and, for small errors, by GBW times the error), the second pole,
the output resistance, the diode (Shockley, fitted to the BAV199's maximum VF rows), the
isolation resistor and the node's capacitor and resistors. Saturation is modelled as the
integrator winding past the rail by SR x tOR, so leaving the rail takes tOR at full overdrive
and longer at small overdrive, as an integrator would. Typical SR and tOR are derated by the
caller.
"""
from __future__ import annotations

import cmath
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Amp:
    gbw_hz: float
    fp2_hz: float
    fz_zo_hz: float      # the output impedance's roll-off corner; float("inf") for none
    ro_ohm: float


def family(m: dict) -> list[Amp]:
    """Every combination of the bracketed figures in [acc_clamp] (model_*)."""
    return [Amp(m["gbw_hz"], fp2, fz, ro)
            for fp2 in m["model_fp2_hz"] for fz in m["model_fz_zo_hz"] for ro in m["model_ro_ohm"]]


def _freqs(lo: float = 1.0, hi: float = 1e9, per_decade: int = 200) -> list[float]:
    n = int(round(math.log10(hi / lo) * per_decade))
    return [lo * 10 ** (k / per_decade) for k in range(n + 1)]


FREQS = _freqs()


def loop_gain(f: float, a: Amp, *, rd: float, riso: float, c_node: float, r_node: float,
              c_d: float = 0.0, c_x: float = 0.0) -> complex:
    """The clamp's loop gain with D50 conducting: the amplifier (open-loop gain A(s), output
    impedance Zo) drives D50 (small-signal resistance rd, in parallel with its capacitance
    c_d) into the feedback node X (capacitance c_x, the -IN pin), which reaches the node through
    riso; the node carries c_node and r_node (R117 || R118) to AC ground. Unity feedback from X."""
    s = 2j * math.pi * f
    av = (2 * math.pi * a.gbw_hz) / s / (1 + s / (2 * math.pi * a.fp2_hz))
    zo = a.ro_ohm if math.isinf(a.fz_zo_hz) else a.ro_ohm / (1 + s / (2 * math.pi * a.fz_zo_hz))
    zd = rd if c_d == 0 else rd / (1 + s * rd * c_d)
    zn = 1 / (s * c_node)
    zn = zn * r_node / (zn + r_node)
    zl = riso + zn
    if c_x:
        zcx = 1 / (s * c_x)
        zl = zl * zcx / (zl + zcx)
    return av * zl / (zo + zd + zl)


class OutOfBand(ValueError):
    """The loop gain's unity crossing is not inside FREQS, so no phase margin can be read."""


def phase_margin(**kw) -> float:
    """The smallest phase margin at any 0 dB crossing of the loop gain (degrees), over FREQS
    (1 Hz to 1 GHz). Raises OutOfBand if the gain is already under unity at the band's foot (a
    crossing below 1 Hz) or never falls through unity in the band (fix round 4: it returned 90
    degrees for both, which would have passed a loop it had not looked at)."""
    prev = None
    pms = []
    for f in FREQS:
        t = loop_gain(f, **kw)
        if prev is None and abs(t) < 1:
            raise OutOfBand(f"the loop gain is {abs(t):.3g} at {f:g} Hz: its crossing is below the band")
        if prev is not None and abs(prev) >= 1 > abs(t):
            pms.append(180 + math.degrees(cmath.phase(t)))
        prev = t
    if not pms:
        raise OutOfBand(f"the loop gain never falls through unity below {FREQS[-1]:g} Hz")
    return min(pms)


def table3_optimism(a: Amp, rows: list[list[float]]) -> float:
    """The most this member's phase margin exceeds TI's calculated one over Table 3's circuits
    (unity gain, RISO in series with the output, feedback from the amplifier's pin, CL only).
    rows: [C_load F, RISO ohm, TI's calculated PM deg]."""
    worst = -math.inf
    for c, riso, pm_ti in rows:
        pm = phase_margin(a=a, rd=0.0, riso=riso, c_node=c, r_node=1e12)
        worst = max(worst, pm - pm_ti)
    return worst


def simulate(*, a: Amp, riso: float, c_node: float, r117: float, r118: float, v_trig: float,
             lvl: float, v_src: float, rail_pos: float, rail_neg: float, sr: float, t_or: float,
             nvt: float, vf_1ma: float, fb_on_node: bool = False, t_end: float = 30e-6,
             dt: float = 0.25e-9, every: int = 40) -> list[tuple[float, float, float, float]]:
    """The step to the sentinel: the node idle at the level (the worst start), the amplifier
    saturated at rail_neg and wound past it by SR x tOR, A_ACC stepping at t = 0 to v_src.
    Returns (t, node, diode current, amplifier output) every `every` steps. fb_on_node puts the
    amplifier's -IN on the node itself (fix round 2's topology)."""
    i_s = 1e-3 / math.exp(vf_1ma / nvt)
    rt = a.ro_ohm + riso
    wu, w2 = 2 * math.pi * a.gbw_hz, 2 * math.pi * a.fp2_hz
    v1, vo = rail_neg - sr * t_or, rail_neg
    n, i = lvl, 0.0
    out = []
    for k in range(int(t_end / dt)):
        vout = max(rail_neg, min(rail_pos, vo))
        u = vout - n
        if u <= 0:
            i = 0.0
        else:
            i = max(i, 1e-12)
            for _ in range(40):
                g = i * rt + nvt * math.log1p(i / i_s) - u
                step = g / (rt + nvt / (i_s + i))
                nxt = i - step
                if nxt <= 0:
                    nxt = i / 2
                if abs(nxt - i) < 1e-13:
                    i = nxt
                    break
                i = nxt
        x = n + i * riso
        vm = n if fb_on_node else x
        dv1 = max(-sr, min(sr, wu * (lvl - vm)))
        v1 = max(rail_neg - sr * t_or, min(rail_pos + sr * t_or, v1 + dv1 * dt))
        vo += w2 * (v1 - vo) * dt
        n += (i + (v_src - n) / r117 + (v_trig - n) / r118) / c_node * dt
        if k % every == 0:
            out.append((k * dt, n, i, vout))
    return out


def summarize(trace, t_tail: float = 5e-6) -> dict:
    """The node's minimum, its final value and its peak-to-peak over the last t_tail, the final
    diode current, when the diode first conducted, and whether it cut off again afterwards (a
    relaxation, which is what an unstable clamp does)."""
    t_end = trace[-1][0]
    tail = [r for r in trace if r[0] >= t_end - t_tail]
    on = [r[0] for r in trace if r[2] > 1e-6]
    t_on = on[0] if on else None
    cut = t_on is not None and any(r[2] < 1e-7 for r in trace if r[0] > t_on + 2e-6)
    return {"n_min": min(r[1] for r in trace), "n_end": tail[-1][1],
            "tail_pp": max(r[1] for r in tail) - min(r[1] for r in tail),
            "i_end": tail[-1][2], "t_on": t_on, "cut_off_again": cut}
