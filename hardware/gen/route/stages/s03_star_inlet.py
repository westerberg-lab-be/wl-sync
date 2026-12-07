"""Stage 3 (task R4; re-planned for rev B in task 9, 2026-12-07): the star and the inlet,
routing-brief §3 step 3.

One small area at the back edge (rev B, floorplan.md §R: J1, the fuses, NT1-NT3 and J56 on
the split, at x 150-198, y 14-54), where two ground domains, four ties and the fuse chains
meet, and the two forced split crossings P5_RAW and FAN_12V_RAW pass through it (G-1 to
G-8, G-14, G-15, P-1, P-2, N-1 to N-3; G-10, G-11 as amended by ruling R45). Every piece is
hand-planned and lives in fixed(), where a reviewer can read it; the area is dense and each
piece has one right place.

Rev B: every point below is computed from the placed board's pad centres (placed.py), so the
plan is written against the pads it joins, never against coordinates. Rev B moved the
cluster as a block (its parts keep rev A's relative positions) except C4 (turned a quarter
so that its return pad faces C2), the test points, NT2 and NT3 (0.5 mm west of NT1's
column) and J56 (now 5.5 mm south of NT3); the plan is rev A's where the parts are, and the
pieces those parts changed are re-planned (marked "rev B" below).

The pieces, by rule (board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill, N-14; no
via in or within 0.2 mm of an SMD pad, N-16; no via in the agnd_dgnd_gap):

- P-2, the chains in netlist order at J1, nothing else on a *_RAW or *_FUSED net:
  - P12_RAW (INLET, 1.0 mm, N-1): J1.1 -> F2.1, and F2.1 -> F1.1 between the F1 and F2 rows;
  - P12_FUSED (1.0): F2.2 -> D1.2;  N12_RAW (INLET_N12, 0.8, N-2): J1.2 -> F3.1;
  - N12_FUSED (0.8): F3.2 -> D2.1;  P5_FUSED (1.0): F4.2 -> D3.2.
- G-10/G-11, the two forced crossings, each an F.Cu track crossing the split once:
  - P5_RAW (1.0): J1.3 -> F4.1, straight along J1.3's row (9.4 mm from NT1);
  - FAN_12V_RAW (FAN, 0.8, N-3): F1.2 west along F1's row to 2.2 mm west of J1, south past
    J1's west side, and across the split 1.3 mm south of J1.1 to D44.2. Crossing on F1's
    row would be the shorter path, but it would leave a 10 mm gap to P5_RAW's crossing that
    R8's corridor (no gap over 5 mm) would have to fill under J1; here the two forced
    crossings are 3.8 mm apart.
- G-1, G-8, G-15, the star at NT1 (pads 2 mm round; the tie's bridge is 2 mm): every
  track joined to NT1 is 2.0 mm wide. The DGND bar joins NT2.2 and NT3.2 to NT1.2 on
  copper, so G-8's "no connection narrower than 2 mm" holds at those two pads as well:
  later DGND copper reaches them by a via or at 2 mm (plan, Notes from R4).
  - AGND side: J1.4 -> J1.5 -> NT1.1, "full-width copper" from both AGND pins of J1 (G-15).
    J1's barrels join the AGND plane solid (stage 2), so the AGND return of the whole
    digital side reaches J1 through NT1 on this copper (G-8).
  - DGND side: from NT1.2 west to four vias to the DGND plane, and a bar south through
    NT2.2 to NT3.2 (rev B: with a 0.5 mm jog, NT2 and NT3 being west of NT1's column) with
    a fifth via between NT1 and NT2, so the three ties' DGND sides meet at the star on copper
    as well as through the plane (G-4: "the fan feed and return are star-connected there").
    Five vias, by the via rule below.
  - Nothing crosses the split here: NT1's own pads straddle it.
- N-1, +5V from D3 to its In2.Cu plane at 1.0 mm: D3.1 -> three vias south of the pad,
  with the entry capacitors C5.1 and C6.1 on the same 1.0 mm copper (G-14), so every +5V
  track before the plane is 1.0 mm.
- N-2, -12V from D2 to its plane at 0.8 mm: D2.2 -> C4.1 and C3.1, and two vias on a
  0.8 mm cross-piece west of D2.2 and C3.1, in the -12V inlet finger (rev B: the finger
  ends 3.25 mm west of TP1, west of D2.2's centre, so the cross-piece runs west only).
- +12V from D1 (routing-brief §2: "its width is yours"): 0.8 mm, N-2's width for the same
  0.5 A fuse hold, D1.1 -> C2.1 and C1.1, two vias on a cross-piece.
- G-14, each entry group's return on its own side of NT1: C5.2 and C6.2 to DGND, C1.2,
  C2.2, C3.2 and C4.2 to AGND, each by a short stub and one via (1.0 mm on the +5V side,
  0.8 mm on the +-12V side, the widths of the rails they bypass). Rev B: C4.2 faces north,
  its via between it and C2.1 (east is H3's keep-out); C3.2's via is south-west of it in
  the -12V finger, south of TP2, because due south it would sit in the +12V plane's one
  channel west of TP1 (stage 2, neg12_rects()) and narrow that plane's neck.
- G-5, CHASSIS_GND: NT3.1 to J56 by its own track, never poured (G-3). 1.0 mm,
  [engineering judgment]: CHASSIS_GND is a Default-class net, and the chassis bond should
  not be the thinnest conductor in its path. Rev B: J56 is 5.5 mm due south of NT3, so the
  track is a fixed straight run (rev A searched a 50 mm path for it, route(ctx), with a lane
  kept out of the corridor's western approach; rev B's is inside the star's own area and
  needs neither).

The via rule (fix round 1, M-3), [engineering judgment]: no via current is in the
sources. A plane drop gets at least one 0.3 mm via per 0.5 A of the current its copper is
sized for, by N-1's reasoning (the fuse's hold, not the load), rounded up, and at least two
where it is a rail's or a ground's entry from the inlet, so that one via is never its only
path; a capacitor's return carries ripple only and gets one.
  - +5V from D3: F4 holds 1.10 A -> 3 vias.
  - DGND at NT1: G-8's fault case, F4's 1.10 A and F1's 0.5 A -> 4 vias, in the field
    west of NT1.2; a fifth on the bar for NT2 and NT3, whose return (the fans' 0.5 A
    fuse) would otherwise cross NT1.2's pad to reach the field.
  - +12V from D1 and -12V from D2: F2 and F3 hold 0.5 A -> 1 by current, 2 as rail
    entries.
  - C1-C6's returns: 1 each.

Not here, and why:
- G-6 holds as placed (NT4 pad 1 within 10 mm of U63 pad 6, and ISO_5V_RTN has its five
  pins): ISO_5V_RTN's copper is U63's input loop, stage 4's.
- G-4 holds as placed (NT2 4.0 mm from NT1). FAN_12V (D44.1 on) and FAN_RTN (NT2.1 on) are
  the fan pair, R13's (G-24, N-3, P-14; floorplan.md Open question 6 is the user's).
- The PGOOD LEDs and resistors (D40-D42, R192-R194), U1, and every other rail branch are
  R12's and R13's (N-6).

COMPLETE: the eight nets this stage finishes. The plane nets it extends (AGND, DGND,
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
            "P5_FUSED", "P5_RAW"]

VIA = {"size": 0.6, "drill": 0.3}
W_INLET, W_N12, W_FAN, W_STAR = 1.0, 0.8, 0.8, 2.0    # N-1, N-2, N-3; G-8's 2 mm
W_CHASSIS = 1.0


def _r(v):
    return round(v, 4)


def _t(net, width, *pts, layer="F.Cu"):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


def fixed() -> list[dict]:
    P = placed.at
    j1 = [P(f"J1.{n}") for n in range(1, 6)]
    f1a, f1b = P("F1.1"), P("F1.2")
    f2a, f2b = P("F2.1"), P("F2.2")
    f3a, f3b = P("F3.1"), P("F3.2")
    f4a, f4b = P("F4.1"), P("F4.2")
    d1a, d1b, d2a, d2b = P("D1.1"), P("D1.2"), P("D2.1"), P("D2.2")
    d3a, d3b, d44b = P("D3.1"), P("D3.2"), P("D44.2")
    c1a, c1b, c2a, c2b = P("C1.1"), P("C1.2"), P("C2.1"), P("C2.2")
    c3a, c3b, c4a, c4b = P("C3.1"), P("C3.2"), P("C4.1"), P("C4.2")
    c5a, c5b, c6a, c6b = P("C5.1"), P("C5.2"), P("C6.1"), P("C6.2")
    nt1a, nt1b, nt2b, nt3a, nt3b = P("NT1.1"), P("NT1.2"), P("NT2.2"), P("NT3.1"), P("NT3.2")
    j56 = P("J56.1")
    tp2 = placed.box("TP2.1")
    x1 = j1[0][0]                                   # J1's column
    y_f12 = (f1a[1] + f2a[1]) / 2                   # between the F1 and F2 rows
    x_fan = x1 - 2.2                                # FAN_12V_RAW's column west of J1
    y_fan = j1[0][1] + 1.3                          # ... and its crossing, south of J1.1
    y_12 = d1a[1] - 1.6                             # +12V's cross-piece, north of D1.1
    y_n12 = d2b[1] + 1.6                            # -12V's, south of D2.2
    y_5v = d3a[1] + 1.77                            # +5V's vias, south of D3.1
    x_5v = d3a[0] + 1.1
    y_bar = nt1b[1] + 2.1                           # the DGND bar's jog, NT1 to NT2
    out = [
        # P-2: the chains
        _t("P12_RAW", W_INLET, j1[0], (x1 + 1.0, f2a[1]), f2a),
        _t("P12_RAW", W_INLET, f2a, (f2a[0], y_f12), (f1a[0], y_f12), f1a),
        _t("P12_FUSED", W_INLET, f2b, d1b),
        _t("N12_RAW", W_N12, j1[1], (x1 + 1.46, j1[1][1]), (x1 + 1.92, f3a[1]), f3a),
        _t("N12_FUSED", W_N12, f3b, d2a),
        _t("P5_FUSED", W_INLET, f4b, d3b),
        # G-10/G-11: the two forced crossings, once each, on F.Cu
        _t("P5_RAW", W_INLET, j1[2], f4a),
        _t("FAN_12V_RAW", W_FAN, f1b, (x_fan, f1b[1]), (x_fan, y_fan - 0.8),
           (x_fan - 0.8, y_fan), (d44b[0] + 1.0, y_fan), (d44b[0], y_fan - 1.0), d44b),
        # G-8, G-15: the star's AGND side, J1.4 -> J1.5 -> NT1.1
        _t("AGND", W_STAR, j1[3], j1[4], (x1, nt1a[1] - 1.5), nt1a),
        # G-8, G-4: the star's DGND side, NT1.2 west to the vias and south to NT2.2, NT3.2
        _t("DGND", W_STAR, nt1b, (nt1b[0] - 2.7, nt1b[1])),
        _t("DGND", W_STAR, nt1b, (nt1b[0], y_bar), (nt2b[0], y_bar + nt1b[0] - nt2b[0]),
           nt2b, nt3b),
        _v("DGND", nt1b[0] - 2.7, nt1b[1] - 0.6), _v("DGND", nt1b[0] - 2.7, nt1b[1] + 0.6),
        _v("DGND", nt1b[0] - 1.7, nt1b[1] - 0.6), _v("DGND", nt1b[0] - 1.7, nt1b[1] + 0.6),
        _v("DGND", nt1b[0], nt1b[1] + 1.7),
        # N-1: +5V from D3.1 to the plane at 1.0 mm, C5.1 and C6.1 on it (G-14)
        _t("+5V", W_INLET, (c5a[0], d3a[1]), d3a),
        _t("+5V", W_INLET, (x_5v, d3a[1]), (x_5v, y_5v), (x_5v + 1.15, y_5v)),
        _t("+5V", W_INLET, c6a, (c6a[0], y_5v), (x_5v, y_5v)),
        _v("+5V", c6a[0], y_5v), _v("+5V", x_5v, y_5v), _v("+5V", x_5v + 1.15, y_5v),
        # G-14: the +5V entry capacitors' returns to DGND
        _t("DGND", W_INLET, c5b, (c5b[0], c5b[1] - 1.65)), _v("DGND", c5b[0], c5b[1] - 1.65),
        _t("DGND", W_INLET, c6b, (c6b[0], c6b[1] + 1.375)), _v("DGND", c6b[0], c6b[1] + 1.375),
        # +12V from D1.1 (0.8 mm), C2.1 and C1.1 on it
        # (each joint is a track end: KiCad joins a track end lying on copper, never two
        # tracks that only cross)
        _t("+12V", W_N12, d1a, c2a),
        _t("+12V", W_N12, d1a, (d1a[0], y_12), c1a),
        _t("+12V", W_N12, (d1a[0], y_12), (d1a[0] - 1.3, y_12)),
        _t("+12V", W_N12, (d1a[0], y_12), (d1a[0] + 1.3, y_12)),
        _v("+12V", d1a[0] - 1.3, y_12), _v("+12V", d1a[0] + 1.3, y_12),
        # N-2: -12V from D2.2 to the plane at 0.8 mm, C4.1 and C3.1 on it; the vias west,
        # in the finger (rev B)
        _t("-12V", W_N12, d2b, c4a),
        _t("-12V", W_N12, d2b, (d2b[0], y_n12), c3a),
        _t("-12V", W_N12, (d2b[0], y_n12), (d2b[0] - 3.7, y_n12)),
        _v("-12V", d2b[0] - 2.3, y_n12), _v("-12V", d2b[0] - 3.7, y_n12),
        # G-14: the +-12V entry capacitors' returns to AGND
        _t("AGND", W_N12, c1b, (c1b[0], c1b[1] - 1.35)), _v("AGND", c1b[0], c1b[1] - 1.35),
        _t("AGND", W_N12, c2b, (c2b[0] + 1.375, c2b[1])), _v("AGND", c2b[0] + 1.375, c2b[1]),
        # rev B: C4.2 faces north; its via midway to C2.1
        _t("AGND", W_N12, c4b, (c4b[0], (c4b[1] + c2a[1]) / 2)),
        _v("AGND", c4b[0], (c4b[1] + c2a[1]) / 2),
        # rev B: C3.2's via south-west, in the -12V finger south of TP2
        _t("AGND", W_N12, c3b, (c3b[0], tp2[3] + 0.4), (c3b[0] - 0.8, tp2[3] + 1.2),
           (tp2[2] - 0.75, tp2[3] + 1.2)),
        _v("AGND", tp2[2] - 0.75, tp2[3] + 1.2),
        # G-5: NT3.1 to J56 (rev B: due south)
        _t("CHASSIS_GND", W_CHASSIS, nt3a, (j56[0], nt3a[1] + j56[0] - nt3a[0]), j56),
    ]
    return out


def zones() -> list[dict]:
    return []


def nets(board_nets: list[str]) -> list[str]:
    touched = {(f.get("track") or f.get("via"))["net"] for f in fixed()}
    return [n for n in board_nets if n in touched]


def layers(net: str) -> tuple[str, ...]:
    return ("F.Cu",)


def order(nets: list[str]) -> list[str]:
    return []
