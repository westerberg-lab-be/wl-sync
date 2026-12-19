"""Stage 2 (task R3; re-planned for rev B, task 9, 2026-12-07): the fences and the planes,
routing-brief §3 steps 1 and 2.

Step 1 draws nothing: the rule areas (the bands, the slots' keep-outs, the AGND/DGND gap and
the eight mounting-hole keep-outs, floorplan.md §R) are the placed board's, and every plane
below is held clear of them by its outline and by KiCad's keep-outs both. Step 2 draws the
twelve planes, one zone each, and nothing else: no track, no via. A zone completes no net, so
COMPLETE is empty and every plane net is only touched.

L2 (In1.Cu), S-6: AGND, DGND, NI_GND and INTAN_GND, each over its whole domain.
L5 (In4.Cu), S-7 (L3 until ruling 122): in each domain its rails, the splits in the same places as L2's (S-6),
because every outline below is its domain's REGIONS rectangle(s) less the barrier bands
(B-7) and the AGND/DGND gap (G-9, 1.0 mm on x = SPLIT_X), so no domain's plane lies over or
under another's. Every number is check_breakout_placement's (rev B's floorplan §R) or a
placed pad's (placed.py); none is rev A's.

- NI: NI_5V alone, over the island's window (ni_island.plane_zones());
- DGND: +5V over the domain, and +3V3 a tree inside it (priority 1). Until ruling 122 +5V had
  a hole over J3's escape field, whose tracks ran on the power layer; they are on L3 now;
- AGND: +12V over the domain, and -12V a tree inside it (priority 1);
- INTAN: ISO_P12 over the domain, ISO_5V a block in its north-west corner (priority 1) and
  ISO_N12 a tree (priority 2).

How a domain's L5 is divided between its rails is the router's (S-7, [engineering
judgment]). As in rev A, the primary rail fills the domain and the secondary rail is a tree
of fingers, one along each cluster's row of its pins, joined by a spine through open board;
a tree that meets the domain's edge along one stretch at most leaves the primary in one
piece. On In4.Cu only through-hole pads and vias are obstacles, so a finger's width is set by
the through-hole pads in it: none leaves a neck under 2 mm. The pads a finger does not reach
are later stages' branches (R13's RAIL_BRANCH, N-6, and R9's clamp ends), as in rev A.

Rev B's trees, each the union of the rectangles below (placed.rect_union):
- -12V (AGND): the inlet's -12V side (TP2, D2.2's west half, C3.1) in a finger west of TP1
  (the +12V test point, the +12V plane's only through-hole contact, stays outside it), joined by a
  corridor south of H3 and of U35-U37's +12V row to a spine east of U37; from the spine the
  U35-U37 finger (their -12V row and C81, C83, C85), the U16-U30 finger along the back strip
  (their -12V row and its capacitors, south of the +12V row), and the U31-U34 finger at the
  NI buffers (their -12V row and C73-C79). The +12V pocket round TP1 and U35-U37's +12V row
  opens north between the inlet finger and H3's keep-out, past TP1's west and south sides
  (neg12_rects()).
- +3V3 (DGND): U1's block (U1, C7, C8, TP4), from the split's gap edge, with the U5-U7 finger
  west along their pin-20 row and a spine down the gap edge to the Intan band (U66, C143,
  C144, R188, R189). J56 and J18 stand in the spine as holes, each with
  2 mm of plane or more beside it, and an arm to U14. R113, R116, R119, R121, R215 and
  R220 are R13's branches.
- ISO_5V (INTAN): the island's north-west block (U65's isolated side, U63.4, C137, C138,
  C142, the pull-ups and LED resistors), west of U2's secondary column.
- ISO_N12 (INTAN): the INA105s' pin-4 strip along the island's back from east of U2's
  secondary pins, a spine down beside them, and the U4 band (U4, C20, C21, R3, R262, TP6)
  west to TP7's east side. U2's secondary column stays in ISO_P12, between the two.

Isolated planes. No via is placed, and island removal is unchanged: each rail's plane holds
a through-hole pad of its net (TP1 +12V, TP2 -12V, TP3 and U62.1 +5V, TP4 +3V3, TP5 ISO_P12,
TP6 ISO_N12, U63.4 ISO_5V, J45 pins 8 and 14 NI_5V, and each ground's connector pins).

K-20 and G-15 on the AGND plane. J2 and J36 pin 62 (AISENSE) must reach AGND by a trace, not
by a pour contact at the connector (K-20), so the AGND plane's outline is notched 0.75 mm
clear of each pad, from the board edge. That leaves J1 pins 4 and 5 as the plane's only
through-hole pads, and G-15 asks for full-width copper there, so the AGND plane connects
solid. Every other plane uses the NI island's settings (ni_island.PLANE_ZONE) with a 0.4 mm
relief gap (THERMAL_GAP). Priorities are fixed per zone, and board_io removes unconnected
islands, so a fill is deterministic.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402  (REGIONS, the bands, the split)

from hardware.gen.route.stages import placed  # noqa: E402

STAGE = 2
NAME = "planes"
DUE = ["S-7", "G-1/overlap", "G-3"]
COMPLETE: list[str] = []          # a zone never completes a net

GROUNDS = ("AGND", "DGND", "NI_GND", "INTAN_GND")
RAILS = ("+12V", "-12V", "+5V", "+3V3", "NI_5V", "ISO_P12", "ISO_N12", "ISO_5V")
PLANE_NETS = GROUNDS + RAILS

_H = chk.BAND_MM / 2              # 1.25: half of a barrier band (B-7)
_G = chk.SPLIT_GAP_MM / 2         # 0.5: half of the AGND/DGND gap (G-9)
W, D = chk.BOARD_W, chk.BOARD_H
X_SPLIT, Y_INTAN = chk.SPLIT_X, chk.INTAN_LINE_Y
X_NI0, X_NI1, Y_NI1 = chk.NI_X0, chk.NI_X1, chk.NI_Y1
X_I0, X_I1 = chk.INTAN_X0, chk.INTAN_X1
XW, XE = X_SPLIT - _G, X_SPLIT + _G     # the gap's two edges

# Each domain's REGIONS outline less the bands and the gap, as one polygon (board frame,
# mm, y down). The NI island's is ni_island.WIN, drawn by plane_zones(). Rev B fiber (task 9
# fix round 1): the NI island (x 145 to 213, y 0 to 90) and the Intan island (x 232 to
# 286.5, y 0 to 70, its left side on the split) both stand on the rack edge; DGND goes round
# the NI island and stops at the Intan island's band, then at the gap below it.
DGND_OUTLINE = [(0.0, 0.0), (X_NI0 - _H, 0.0), (X_NI0 - _H, Y_NI1 + _H),
                (X_NI1 + _H, Y_NI1 + _H), (X_NI1 + _H, 0.0), (X_I0 - _H, 0.0),
                (X_I0 - _H, Y_INTAN + _H), (XW, Y_INTAN + _H), (XW, D), (0.0, D)]
AGND_OUTLINE = [(X_I1 + _H, 0.0), (W, 0.0), (W, D), (XE, D), (XE, Y_INTAN + _H),
                (X_I1 + _H, Y_INTAN + _H)]
INTAN_OUTLINE = [(X_I0 + _H, 0.0), (X_I1 - _H, 0.0), (X_I1 - _H, Y_INTAN - _H),
                 (X_I0 + _H, Y_INTAN - _H)]

# K-20: the AGND plane keeps 0.75 mm clear of J2 and J36 pin 62 (AISENSE), by a notch from
# the board edge round each pad (each 1.4 mm across).
K20_CLEAR = 0.75
_P62 = 0.7 + K20_CLEAR


def agnd_l2_outline() -> list[tuple[float, float]]:
    (bx, by), (fx, fy) = placed.at("J2.62"), placed.at("J36.62")
    return [
        (XE, 0.0), (bx - _P62, 0.0), (bx - _P62, by + _P62), (bx + _P62, by + _P62),
        (bx + _P62, 0.0), (W, 0.0), (W, D), (fx + _P62, D), (fx + _P62, fy - _P62),
        (fx - _P62, fy - _P62), (fx - _P62, D), (X_I1 + _H, D), (X_I1 + _H, Y_INTAN - _H),
        (XE, Y_INTAN - _H)]


def _x(key):
    return placed.at(key)[0]


def _y(key):
    return placed.at(key)[1]


def neg12_rects():
    """-12V's tree inside AGND (module docstring), from the placed parts."""
    tp1 = placed.box("TP1.1")                       # +12V's through-hole contact
    tp2 = placed.box("TP2.1")
    d2 = placed.box("D2.2")
    h3 = placed.footprint("H3")                     # the M3 hole beside the inlet
    u37 = placed.footprint("U37")
    # The finger keeps 3 mm of plane west of TP2, and leaves 3.25 mm of +12V west of TP1:
    # the +12V pocket round TP1 and U35-U37's +12V row is joined to the rest of +12V only
    # past TP1's west and south sides (H3's keep-out closes its north-east), so those two
    # ways are kept 2.5 mm wide or more after the relief and clearances
    x_inlet0 = tp2[0] - 3.5
    x_inlet1 = tp1[0] - 3.25
    y_inlet0 = d2[1] - 0.9                          # D2.2 and C4.1's row
    y_corr0 = max(tp1[3], h3.y + chk.MOUNTING_KEEPOUT_R_MM) + 3.5   # south of TP1 and H3
    y_corr1 = y_corr0 + 6.0
    x_spine0 = u37.crtyd[2] + 0.5                   # just east of U37
    x_spine1 = x_spine0 + 12.0
    # U35-U37: their -12V pins (11) and capacitors north, +12V pins (4) south of the row's
    # middle; the finger starts east of H3's keep-out
    y_35 = (_y("U35.11") + _y("U35.4")) / 2
    x_35 = h3.x + chk.MOUNTING_KEEPOUT_R_MM + 0.5
    y_back = _y("C81.1") - 3.7
    # U16-U21: -12V pin 4 and its capacitor south of the +12V row; U22-U30 the same, 3 mm
    # further south; the finger ends 5 mm short of the board's right edge
    y_16 = _y("U16.4") - 1.2
    y_22 = _y("U29.4") - 1.2
    x_step = (placed.footprint("U21").crtyd[2] + placed.footprint("U29").crtyd[0]) / 2
    y_16b = _y("C69.1") + 6.3
    # U31-U34: -12V pin 11 and capacitors north of the +12V row
    u31, u34 = placed.footprint("U31"), placed.footprint("U34")
    y_31a = _y("C73.1") - 3.2
    y_31b = (_y("U31.11") + _y("U31.4")) / 2 - 0.5
    return [
        (x_inlet0, y_inlet0, x_inlet1, y_corr1),            # the inlet finger
        (x_inlet0, y_corr0, x_spine1, y_corr1),             # the corridor to the spine
        (x_35, y_back, x_spine1, y_35),                     # U35-U37's finger
        (x_spine0, y_back, x_spine1, y_31b),                # the spine
        (x_spine1, y_16, x_step, y_16b),                    # U16-U21
        (x_step, y_22, W - 5.0, y_16b),                     # U22-U30
        (u31.crtyd[0] - 1.5, y_31a, u34.crtyd[2] + 1.5, y_31b),   # U31-U34
    ]


def pos3v3_rects():
    """+3V3's tree inside DGND (module docstring)."""
    u1 = placed.footprint("U1")
    y_u1a = u1.crtyd[1] - 1.0
    x_u1 = min(_x("C7.1"), _x("C8.1")) - 1.0
    y_u1b = _y("TP4.1") + 4.0
    j18 = placed.footprint("J18")
    x_spine = max(x_u1, j18.crtyd[2] + 0.5)       # J18 stays west of the spine
    y_57 = _y("U5.20")
    x_57 = _x("U5.20") - 5.0
    y_14a = placed.box("C32.1")[1] - 0.5
    y_14b = _y("U14.20") + 3.4
    x_14 = _x("U14.20") - 3.0
    return [
        (x_u1, y_u1a, XW, y_u1b),                            # U1, C7, C8, TP4
        (x_57, y_57 - 1.6, x_u1, y_57 + 3.4),                # U5-U7's pin-20 row
        (x_spine, y_u1b, XW, Y_INTAN - _H),                  # the spine to the band
        (x_u1, y_u1b, x_spine, j18.crtyd[1] - 1.0),          # its width north of J18
        (x_14, y_14a, x_u1, y_14b),                          # U14 and C32
    ]


def iso5v_rects():
    """ISO_5V's block in the Intan island's north-west corner, west of U2's secondary."""
    return [(X_I0 + _H, Y_INTAN + _H, placed.box("U2.2")[0] - 1.5,
             placed.box("U2.2")[1] + 0.9)]


def ison12_rects():
    """ISO_N12's tree: the INA105s' pin-4 strip, the spine east of U2's secondary column, the
    U4 band west to TP7."""
    x_sp = placed.box("U2.4")[2] + 0.85
    y_strip = _y("U39.4") + 2.5                     # pins 4 in, pins 7 (ISO_P12) out
    y_band0 = placed.box("TP6.1")[1] - 1.0
    y_band1 = placed.footprint("U4").crtyd[3] + 3.0
    x_band = placed.box("TP7.1")[2] + 1.5
    return [
        (x_sp, Y_INTAN + _H, X_I1 - _H, y_strip),          # the strip
        (x_sp, Y_INTAN + _H, x_sp + 5.0, y_band1),         # the spine
        (x_band, y_band0, x_sp + 5.0, y_band1),            # the U4 band
    ]


def j3_field():
    """J3's In2.Cu escape field, where J3's 19 escapes may leave its pins on In2.Cu (the
    controller's ruling, task R12 fix round 1). Until ruling 122 it was also a hole in +5V's
    plane, which shared the layer; In2.Cu is now L3, a signal layer, and the hole is gone. The
    field: J3's pin field and the escapes' via rows down to the series resistors' row, from 1.75
    mm west of the row's westmost pad to 1.75 mm east of its eastmost (rulings 110 and 113).
    Read from the placed pads: J3's, and the clamp series resistors' (the placement check's
    ORDERED_GROUPS; ruling 111 puts them in one row, ordered by the input buffers' pins, which
    runs east past J3's pin field, so every one of the 19 escapes may take In2.Cu: controller
    ruling R24). The row: the resistors with a pad within 1 mm of the northmost pad. Rev A's
    figures from its R5, the westmost of its row then: the field 1.75 mm west of its pads,
    2.325 mm north of them and 1.025 mm south; the same 1.75 mm east of the eastmost. Where
    the row ends inside J3's pin field's east edge, the field's east side is that edge."""
    xs = [p.x for p in placed.pads_of("J3")]
    ys = [p.y for p in placed.pads_of("J3")]
    x0, x1, y0 = min(xs) - 1.545, max(xs) + 2.345, min(ys) - 1.2
    rs = [placed.pads_of(r) for r in chk.ORDERED_GROUPS["clamp series resistors"]["parts"]]
    top = min(p.y for ps in rs for p in ps)
    row = [ps for ps in rs if min(p.y for p in ps) <= top + 1.0]
    y1 = max(p.y for ps in row for p in ps) + 1.025
    xr, yr = min(p.x for ps in row for p in ps) - 1.75, top - 2.325
    xe = max(p.x for ps in row for p in ps) + 1.75
    if xe <= x1:
        return [(x0, y0), (x1, y0), (x1, y1), (xr, y1), (xr, yr), (x0, yr)]
    return [(x0, y0), (x1, y0), (x1, yr), (xe, yr), (xe, y1), (xr, y1), (xr, yr), (x0, yr)]


# The planes' thermal relief gap (rev A's R3: at 0.5 mm, two 1.5 mm2 webs between J45's and
# J3's neighbouring ground pins were cut off; at 0.4 every plane fills as one piece).
THERMAL_GAP = 0.4


def _plane(net, layer, outline, priority=0, **kw):
    from hardware.gen.route.stages.ni_island import PLANE_ZONE
    z = dict(PLANE_ZONE, thermal_gap=THERMAL_GAP, net=net, layer=layer,
             outline=[[round(q[0], 4), round(q[1], 4)] for q in outline],
             priority=priority, name=f"{net} plane ({'S-6' if net in GROUNDS else 'S-7'})")
    z.update(kw)
    return z


def zones() -> list[dict]:
    from hardware.gen.route.stages.ni_island import plane_zones
    L2, L5 = chk.GROUND_LAYER, chk.POWER_LAYER
    u = placed.rect_union
    return plane_zones(thermal_gap=THERMAL_GAP) + [
        _plane("DGND", L2, DGND_OUTLINE),
        _plane("AGND", L2, agnd_l2_outline(), connect="solid"),
        _plane("INTAN_GND", L2, INTAN_OUTLINE),
        _plane("+5V", L5, DGND_OUTLINE),
        _plane("+3V3", L5, u(pos3v3_rects()), priority=1),
        _plane("+12V", L5, AGND_OUTLINE),
        _plane("-12V", L5, u(neg12_rects()), priority=1),
        _plane("ISO_P12", L5, INTAN_OUTLINE),
        _plane("ISO_5V", L5, u(iso5v_rects()), priority=1),
        _plane("ISO_N12", L5, u(ison12_rects()), priority=2),
    ]


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in PLANE_NETS]


def layers(net: str) -> tuple[str, ...]:
    return (chk.GROUND_LAYER,) if net in GROUNDS else (chk.POWER_LAYER,)


def order(nets: list[str]) -> list[str]:
    return []                     # nothing is routed with tracks: the planes are zones


def fixed() -> list[dict]:
    return []
