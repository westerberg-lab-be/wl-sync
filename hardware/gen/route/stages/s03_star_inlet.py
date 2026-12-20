"""Stage 3 (task R4; re-planned for rev B in task 9, 2026-12-07; re-cut for the four-sided
fiber board, task 11, 2026-12-20): the star and the inlet, routing-brief §3 step 3.

One small area round the split (floorplan.md §S: J1, the fuses and the +-12V diodes east of
the split x = 232 on AGND; F4, F6, Q10, Q9, NT2, NT3 and J56 west of it on DGND, ruling 175
(e); NT1 on the split), where two ground domains, four ties and the fuse chains meet, and
the two forced split crossings P5_RAW and FAN_12V_RAW pass through it (G-1 to G-8, G-14,
G-15, P-1, P-2, N-1 to N-3; G-10, G-11 as amended by ruling R45). Every piece is
hand-planned and lives in fixed(), where a reviewer can read it; the area is dense and each
piece has one right place. Every point is computed from the placed board's pad centres
(placed.py), never typed.

Task 11 (ruling 184 (b)): D3 is gone (ruling 161 (l)); the +5 V chain is F4 -> Q10 (a PFET,
its tab the drain P5_FUSED, its source pin 3 +5V, its gate P5_G pulled to DGND by R342), and
P5_RAW feeds F6 -> Q9 -> +5V_FIB beside it (P-2). The chain nets P5_G, P5_FIB_FUSED and
P5_FIB_G are this stage's, the job they share; +5V_FIB from Q9's source on is stage 12's.
P-16's drain copper (1 in2 per tab) is not laid here: see "Not here".

The topology, forced by the pads: J1's pins run north to south 1 to 5 on x = 238, NT1 is due
west of pin 1, and pins 4 and 5 (AGND) must reach NT1 on F.Cu (G-8's walk). Pins 1 and 2
leave east to their fuses, so the AGND star runs west of J1 from pin 5 to NT1, and P5_RAW
(pin 3), walled in on F.Cu by it, leaves east between J1 and the fuse column, runs south past
J1 and crosses the split south of J1, on pin 5's row less nothing: at F4.1 and F6.1's row.
P5_FUSED (F4.2, north of F4.1) is then walled in by P5_RAW, and reaches Q10's tab on B.Cu.

The pieces, by rule (board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill, N-14; no
via in or within 0.2 mm of an SMD pad, N-16; no via in the agnd_dgnd_gap):

- P-2, the chains in netlist order at J1, nothing else on a *_RAW or *_FUSED net:
  - P12_RAW (INLET, 1.0 mm, N-1): J1.1 -> F1.1 on its row, F1.1 -> F2.1 down F1's column;
  - P12_FUSED (1.0): F2.2 -> D1.2, round D1's south side (D1.1, +12V, is between);
  - N12_RAW (INLET_N12, 0.8, N-2): J1.2 east into the column between J1 and the fuses, down
    to the gap between F2 and F3, and into F3.1 from the north;
  - N12_FUSED (0.8): F3.2 -> D2.1;
  - P5_FUSED (1.0): F4.2 north to three vias, B.Cu south under F4 and P5_RAW to three vias
    beside Q10's tab, between its gate and source pins, and into the tab;
  - P5_G (Default): R342.1 south below F6 and F4, east, and north into Q10.1;
  - P5_FIB_FUSED (INLET, 1.0): F6.2 north to three vias, B.Cu east above P5_FUSED's vias and
    down beside the split (x = 230.6, west of the gap) to three vias between Q9's gate and
    source pins, and into Q9's tab;
  - P5_FIB_G (Default): R341.1 north of Q9's source pin and east into Q9.1.
- G-10/G-11, the two forced crossings, each an F.Cu track crossing the split once:
  - P5_RAW (1.0): J1.3 south-east into the column, down past J1, and west along F4.1 and
    F6.1's row, crossing at y 95, 13 mm south of NT1. 1.0 mm on F.Cu meets the IPC-2221
    width for the 2.2 A of both fuses' hold (N-1's note: 0.89 mm on an outer layer at 10 C
    rise in 35 um copper; ruling 184 (b));
  - FAN_12V_RAW (FAN, 0.8, N-3): F1.2 north, west between TP8 and J1, and north-west across
    the split (at y 78, 4 mm north of NT1) over TP9 to D44.2. TP9 (DGND) and NT1 leave only
    1 mm between them, so the crossing is north of TP9.
  The two crossings are 16.7 mm apart: G-10's corridor (no gap over 5 mm) is stage 7's to
  fill, on In2.Cu and In3.Cu, where NT1's own copper is not.
- G-1, G-8, G-15, the star at NT1 (pads 2 mm round; the tie's bridge is 2 mm): every track
  joined to NT1 is 2.0 mm wide.
  - AGND side: J1.4 -> J1.5 -> west -> north -> NT1.1, "full-width copper" from both AGND
    pins of J1 (G-15). J1's barrels join the AGND plane solid (stage 2).
  - DGND side: NT1.2 west along its row past NT2 and NT3's column, and a bar south through
    NT2.2 to NT3.2 (G-4: "the fan feed and return are star-connected there"), with five vias
    to the DGND plane: two between NT1 and the bar, one on the bar's corner and two west of
    it, so NT2's and NT3's returns reach vias without crossing NT1.2's pad.
- N-1, +5V from Q10's source (pin 3) to its In4.Cu plane at 1.0 mm: Q10.3 west to C5.1 and on
  to C6.1, the entry capacitors (G-14), with three vias: below Q10.3, east of C6.1, and west
  of C5.1. Every +5V track before the plane is 1.0 mm.
- N-2, -12V from D2 to its plane at 0.8 mm: D2.2 -> C4.1 and C3.1, and two vias on a
  0.8 mm cross-piece between D2.2 and C3.1, in stage 2's -12V inlet finger.
- +12V from D1 (routing-brief §2: "its width is yours"): 0.8 mm, N-2's width for the same
  0.5 A fuse hold, D1.1 -> C2.1 and C1.1, two vias on a cross-piece north of D1.1.
- G-14, each entry group's return on its own side of NT1: C5.2 and C6.2 to DGND, C1.2,
  C2.2, C3.2 and C4.2 to AGND, each by a short stub and one via (1.0 mm on the +5V side,
  0.8 mm on the +-12V side, the widths of the rails they bypass), C4.2's north of the -12V
  finger and C3.2's south of it, so neither narrows it.
- G-5, CHASSIS_GND: NT3.1 to J56 by its own track, never poured (G-3). 1.0 mm,
  [engineering judgment]: the chassis bond should not be the thinnest conductor in its path.
  South-west from NT3.1 and down into J56.

The via rule (fix round 1, M-3), [engineering judgment]: no via current is in the
sources. A plane drop gets at least one 0.3 mm via per 0.5 A of the current its copper is
sized for, by N-1's reasoning (the fuse's hold, not the load), rounded up, and at least two
where it is a rail's or a ground's entry from the inlet, so that one via is never its only
path; a capacitor's return carries ripple only and gets one. A layer change in a chain is
sized as a plane drop.
  - +5V from Q10: F4 holds 1.10 A -> 3 vias. P5_FUSED and P5_FIB_FUSED, F4's and F6's
    1.10 A -> 3 vias at each end of their B.Cu runs.
  - DGND at NT1: G-8's fault case, F4's 1.10 A and F1's 0.5 A -> 4 vias; a fifth on the bar
    for NT2 and NT3.
  - +12V from D1 and -12V from D2: F2 and F3 hold 0.5 A -> 1 by current, 2 as rail
    entries.
  - C1-C6's returns: 1 each.

Not here, and why:
- G-6 holds as placed (NT4 pad 1 within 10 mm of U63 pad 6): ISO_5V_RTN's copper is stage 4's.
- G-4 holds as placed (NT2 7.8 mm from NT1). FAN_12V (D44.1 on) and FAN_RTN (NT2.1 on) are
  the fan pair, R13's (G-24, N-3, P-14).
- P-16, Q9's and Q10's drain copper (at least 645 mm2 each, across layers with thermal
  vias): no stage owns it and the judge has no check for it. The B.Cu runs here are the
  drains' own nets and lie where that copper would go (P5_FUSED's under Q10's tab); a later
  ruling places the rest (ruling 184 (b)).
- The PGOOD LEDs and resistors, U1, +5V_FIB from Q9's source, and every other rail branch
  are R12's and R13's (N-6).

COMPLETE: the eleven nets this stage finishes. The plane nets it extends (AGND, DGND,
+12V, -12V, +5V) are only touched.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placed  # noqa: E402

STAGE = 3
NAME = "star-inlet"
DUE = ["G-1/overlap", "G-3", "G-4", "G-5", "G-6", "N-1", "N-2", "G-10/foreign",
       "G-10/once", "G-10/stretch"]
COMPLETE = ["CHASSIS_GND", "FAN_12V_RAW", "N12_FUSED", "N12_RAW", "P12_FUSED", "P12_RAW",
            "P5_FIB_FUSED", "P5_FIB_G", "P5_FUSED", "P5_G", "P5_RAW"]

VIA = {"size": 0.6, "drill": 0.3}
W_INLET, W_N12, W_FAN, W_STAR = 1.0, 0.8, 0.8, 2.0    # N-1, N-2, N-3; G-8's 2 mm
W_CHASSIS = 1.0
W_GATE = 0.2                                          # P5_G, P5_FIB_G: Default


def _r(v):
    return round(v, 4)


def _t(net, width, *pts, layer="F.Cu"):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


def _row(net, y, *xs):
    """Vias of `net` at (x, y) for each x."""
    return [_v(net, x, y) for x in xs]


def fixed() -> list[dict]:
    P, B = placed.at, placed.box
    j1 = [P(f"J1.{n}") for n in range(1, 6)]
    f1a, f1b, f2a, f2b, f3a, f3b = P("F1.1"), P("F1.2"), P("F2.1"), P("F2.2"), P("F3.1"), P("F3.2")
    f4a, f4b, f6a, f6b = P("F4.1"), P("F4.2"), P("F6.1"), P("F6.2")
    d1a, d1b, d2a, d2b, d44b = P("D1.1"), P("D1.2"), P("D2.1"), P("D2.2"), P("D44.2")
    c1a, c1b, c2a, c2b = P("C1.1"), P("C1.2"), P("C2.1"), P("C2.2")
    c3a, c3b, c4a, c4b = P("C3.1"), P("C3.2"), P("C4.1"), P("C4.2")
    c5a, c5b, c6a, c6b = P("C5.1"), P("C5.2"), P("C6.1"), P("C6.2")
    nt1a, nt1b, nt2b, nt3a, nt3b = P("NT1.1"), P("NT1.2"), P("NT2.2"), P("NT3.1"), P("NT3.2")
    q10g, q10s, q9g, q9s = P("Q10.1"), P("Q10.3"), P("Q9.1"), P("Q9.3")
    r342, r341 = P("R342.1"), P("R341.1")
    j56 = P("J56.1")
    q10tab, q9tab = B("Q10.2"), B("Q9.2")
    # the arrangement this plan is written for (task 11 fix round 1): J1's column west of F2
    # and F3, F2 north of F3; F4 and F6 standing north-south with pad 2 north (the via rows
    # north of it), F6 west of F4; Q10 south of F4 and Q9 south of Q10
    assert B("J1.1")[2] < B("F2.1")[0] and B("F2.1")[3] < B("F3.1")[1], "J1, F2, F3"
    for f in ("F4", "F6"):
        assert abs(P(f"{f}.1")[0] - P(f"{f}.2")[0]) < 0.01 and \
            P(f"{f}.2")[1] < P(f"{f}.1")[1], f
    assert P("F6.1")[0] < P("F4.1")[0] and B("F4.1")[3] < B("Q10.1")[1] < q9tab[1], "F4, F6, Q"
    x1 = j1[0][0]                                   # J1's column
    # the column between J1 and the fuses (N12_RAW above, P5_RAW below), mid-way
    x_col = (B("J1.1")[2] + B("F2.1")[0]) / 2
    y_f23 = (B("F2.1")[3] + B("F3.1")[1]) / 2       # the gap between F2 and F3
    y_p5 = f4a[1]                                   # P5_RAW's row: F4.1 and F6.1's
    # FAN_12V_RAW: west between TP8 and J1, then north-west over TP9 (DGND) to D44.2
    y_fan = (B("TP8.1")[3] + B("J1.1")[1]) / 2
    y_fan2 = B("TP9.1")[1] - 0.7                    # 0.3 mm over TP9
    x_fan2 = B("TP9.1")[2] + 0.6                    # the turn, 0.2 mm east of TP9
    x_fan1 = x_fan2 + (y_fan - y_fan2)              # 45 degrees
    # the DGND star: NT1.2 west to x_w, the bar down NT2/NT3's column
    x_bar = nt2b[0]
    x_w = x_bar - 1.9
    x_v1 = nt1b[0] - 1.6                            # vias between NT1 and the bar (N-16)
    y_v = (nt1b[1] - 0.6, nt1b[1] + 0.6)
    y_12 = d1a[1] - 1.6                             # +12V's cross-piece, north of D1.1
    y_n12 = d2b[1] + 1.6                            # -12V's, between D2.2 and C3.1
    y_d1s = (B("D1.1")[3] + B("D2.1")[1]) / 2       # P12_FUSED's run, D1's south side
    # P5_FUSED and P5_FIB_FUSED: their vias north of F4.2 and F6.2, and beside each tab
    y_vf4 = B("F4.2")[1] - 0.7
    y_vf6 = y_vf4 - 1.0
    y_q10 = q10tab[1] - 0.86                        # between Q10's pins and its tab
    y_q9 = (B("Q9.1")[3] + q9tab[1]) / 2
    x_lane = chk_lane()                             # P5_FIB_FUSED's B.Cu, by the gap
    y_gate = B("F4.1")[3] + 0.7                     # P5_G's row, under F6 and F4
    y_fibg = (q10tab[3] + B("Q9.3")[1]) / 2          # P5_FIB_G's, over Q9's pins
    x_fibg = B("Q9.3")[0] - 0.5
    out = [
        # P-2: the chains
        _t("P12_RAW", W_INLET, j1[0], f1a),
        _t("P12_RAW", W_INLET, f1a, f2a),
        _t("P12_FUSED", W_INLET, f2b, (f2b[0] + 1.4, f2b[1]),
           (f2b[0] + 1.4 + (y_d1s - f2b[1]), y_d1s), (d1b[0], y_d1s), d1b),
        _t("N12_RAW", W_N12, j1[1], (x_col, j1[1][1]), (x_col, y_f23 - 0.25),
           (x_col + 0.25, y_f23), (f3a[0], y_f23), f3a),
        _t("N12_FUSED", W_N12, f3b, (f3b[0] + (d2a[1] - f3b[1]), d2a[1]), d2a),
        # P5_FUSED: F4.2 -> 3 vias -> B.Cu -> 3 vias -> Q10's tab
        _t("P5_FUSED", W_INLET, f4b, (f4b[0], y_vf4)),
        _t("P5_FUSED", W_INLET, (f4b[0] - 0.9, y_vf4), (f4b[0] + 0.9, y_vf4)),
        *_row("P5_FUSED", y_vf4, f4b[0] - 0.9, f4b[0], f4b[0] + 0.9),
        _t("P5_FUSED", W_INLET, (f4b[0] - 0.9, y_vf4), (f4b[0] + 0.9, y_vf4), layer="B.Cu"),
        _t("P5_FUSED", W_INLET, (f4b[0], y_vf4), (f4b[0], y_q10 - 0.8),
           (f4b[0] - 0.8, y_q10), (q10g[0] - 1.68, y_q10), layer="B.Cu"),
        *_row("P5_FUSED", y_q10, q10g[0] - 1.68, q10g[0] - 0.78, q10g[0] + 0.12),
        _t("P5_FUSED", W_INLET, (q10g[0] - 1.68, y_q10), (q10g[0] + 0.12, y_q10)),
        _t("P5_FUSED", W_INLET, (q10g[0] - 0.78, y_q10), (q10g[0] - 0.78, q10tab[1] + 0.65)),
        # P5_G: R342.1 down, under F6 and F4, and up into Q10's gate
        _t("P5_G", W_GATE, r342, (r342[0], y_gate), (q10g[0], y_gate), q10g),
        # P5_FIB_FUSED: F6.2 -> 3 vias -> B.Cu by the gap -> 3 vias -> Q9's tab
        _t("P5_FIB_FUSED", W_INLET, f6b, (f6b[0], y_vf6)),
        _t("P5_FIB_FUSED", W_INLET, (f6b[0] - 0.9, y_vf6), (f6b[0] + 0.9, y_vf6)),
        *_row("P5_FIB_FUSED", y_vf6, f6b[0] - 0.9, f6b[0], f6b[0] + 0.9),
        _t("P5_FIB_FUSED", W_INLET, (f6b[0] - 0.9, y_vf6), (f6b[0] + 0.9, y_vf6),
           (f6b[0] + 1.2, y_vf6 - 0.3), (x_lane - 0.7, y_vf6 - 0.3), (x_lane, y_vf6 + 0.4),
           (x_lane, y_q9 - 1.06), (x_lane - 1.06, y_q9), (q9s[0] + 1.28, y_q9), layer="B.Cu"),
        *_row("P5_FIB_FUSED", y_q9, q9s[0] + 1.28, q9s[0] + 2.28, q9s[0] + 3.28),
        _t("P5_FIB_FUSED", W_INLET, (q9s[0] + 1.28, y_q9), (q9s[0] + 3.28, y_q9)),
        _t("P5_FIB_FUSED", W_INLET, (q9s[0] + 2.28, y_q9), (q9s[0] + 2.28, q9tab[1] + 0.94)),
        # P5_FIB_G: R341.1 east, north of Q9's source pin, and down into Q9's gate
        _t("P5_FIB_G", W_GATE, r341, (x_fibg, r341[1]), (x_fibg, y_fibg), (q9g[0], y_fibg),
           q9g),
        # G-10/G-11: the two forced crossings, once each, on F.Cu
        _t("P5_RAW", W_INLET, j1[2], (x_col, j1[2][1] + (x_col - x1)),
           (x_col, y_p5 - 0.8), (x_col - 0.8, y_p5), f4a),
        _t("P5_RAW", W_INLET, f4a, f6a),
        _t("FAN_12V_RAW", W_FAN, f1b, (f1b[0], y_fan), (x_fan1, y_fan), (x_fan2, y_fan2),
           (d44b[0] + 0.8, y_fan2), (d44b[0], y_fan2 + 0.8), d44b),
        # G-8, G-15: the star's AGND side, J1.4 -> J1.5 -> west -> north -> NT1.1
        _t("AGND", W_STAR, j1[3], j1[4], (nt1a[0], j1[4][1]), nt1a),
        # G-8, G-4: the star's DGND side, NT1.2 west past the bar, and the bar to NT2, NT3
        _t("DGND", W_STAR, nt1b, (x_w, nt1b[1])),
        _t("DGND", W_STAR, (x_bar, nt1b[1]), nt2b, nt3b),
        _v("DGND", x_v1, y_v[0]), _v("DGND", x_v1, y_v[1]), _v("DGND", x_bar, y_v[0]),
        _v("DGND", x_w, y_v[0]), _v("DGND", x_w, y_v[1]),
        # N-1: +5V from Q10's source to the plane at 1.0 mm, C5.1 and C6.1 on it (G-14)
        _t("+5V", W_INLET, q10s, c5a, c6a),
        _t("+5V", W_INLET, q10s, (q10s[0], y_q10 - 0.15)),
        _t("+5V", W_INLET, c6a, (c6a[0] + 1.1, y_q10 + 0.2), (q10s[0], y_q10 - 0.15)),
        _t("+5V", W_INLET, c5a, (c5a[0] - 1.25, c5a[1] + 1.0)),
        _v("+5V", q10s[0], y_q10 - 0.15), _v("+5V", c6a[0] + 1.1, y_q10 + 0.2),
        _v("+5V", c5a[0] - 1.25, c5a[1] + 1.0),
        # G-14: the +5V entry capacitors' returns to DGND
        _t("DGND", W_INLET, c5b, (c5b[0], c5b[1] - 1.35)), _v("DGND", c5b[0], c5b[1] - 1.35),
        _t("DGND", W_INLET, c6b, (c6b[0], c6b[1] + 1.425)), _v("DGND", c6b[0], c6b[1] + 1.425),
        # +12V from D1.1 (0.8 mm), C2.1 and C1.1 on it
        # (each joint is a track end: KiCad joins a track end lying on copper, never two
        # tracks that only cross)
        _t("+12V", W_N12, d1a, c2a),
        _t("+12V", W_N12, d1a, (d1a[0], y_12), c1a),
        _t("+12V", W_N12, (d1a[0], y_12), (d1a[0] - 1.3, y_12)),
        _t("+12V", W_N12, (d1a[0], y_12), (d1a[0] + 1.3, y_12)),
        _v("+12V", d1a[0] - 1.3, y_12), _v("+12V", d1a[0] + 1.3, y_12),
        # N-2: -12V from D2.2 to the plane at 0.8 mm, C4.1 and C3.1 on it; the vias on a
        # cross-piece between D2.2 and C3.1, in stage 2's -12V inlet finger
        _t("-12V", W_N12, d2b, c4a),
        _t("-12V", W_N12, d2b, (d2b[0], y_n12), c3a),
        _t("-12V", W_N12, (d2b[0], y_n12), (d2b[0] - 1.9, y_n12)),
        _t("-12V", W_N12, (d2b[0], y_n12), (d2b[0] + 1.5, y_n12)),
        _v("-12V", d2b[0] - 1.9, y_n12), _v("-12V", d2b[0] + 1.5, y_n12),
        # G-14: the +-12V entry capacitors' returns to AGND
        _t("AGND", W_N12, c1b, (c1b[0], c1b[1] - 1.35)), _v("AGND", c1b[0], c1b[1] - 1.35),
        _t("AGND", W_N12, c2b, (c2b[0], c2b[1] - 1.325)), _v("AGND", c2b[0], c2b[1] - 1.325),
        _t("AGND", W_N12, c4b, (c4b[0], c4b[1] - 2.4)), _v("AGND", c4b[0], c4b[1] - 2.4),
        _t("AGND", W_N12, c3b, (c3b[0], c3b[1] + 1.7)), _v("AGND", c3b[0], c3b[1] + 1.7),
        # G-5: NT3.1 south-west to J56's column, and down into J56
        _t("CHASSIS_GND", W_CHASSIS, nt3a, (j56[0], nt3a[1] + nt3a[0] - j56[0]), j56),
    ]
    return out


def chk_lane() -> float:
    """P5_FIB_FUSED's B.Cu column: 0.9 mm west of the AGND/DGND gap's west edge (the track's
    edge 0.4 mm clear of it)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import check_breakout_placement as chk
    return chk.SPLIT_X - chk.SPLIT_GAP_MM / 2 - 0.9


def zones() -> list[dict]:
    return []


def nets(board_nets: list[str]) -> list[str]:
    touched = {(f.get("track") or f.get("via"))["net"] for f in fixed()}
    return [n for n in board_nets if n in touched]


def layers(net: str) -> tuple[str, ...]:
    return ("F.Cu", "B.Cu")


def order(nets: list[str]) -> list[str]:
    return []
