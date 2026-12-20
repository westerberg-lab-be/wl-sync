"""Stage 2 (task R3; re-planned for rev B, task 9, 2026-12-07; re-cut for the four-sided fiber
board, task 11, 2026-12-20): the fences and the planes, routing-brief §3 steps 1 and 2.

Step 1 draws nothing: the rule areas (the bands, the slots' keep-outs, the AGND/DGND gap and
the mounting-hole keep-outs, floorplan.md §S) are the placed board's, and every plane below is
held clear of them by its outline and by KiCad's keep-outs both. Step 2 draws the twelve
planes, one zone each, and nothing else: no track, no via. A zone completes no net, so
COMPLETE is empty and every plane net is only touched.

L2 (In1.Cu), S-6: AGND, DGND, NI_GND and INTAN_GND, each over its whole domain.
L5 (In4.Cu), S-7 (L3 until ruling 122): in each domain its rails, the splits in the same places
as L2's (S-6), because every outline below is its domain's REGIONS rectangle(s) less the
barrier bands (B-7) and the AGND/DGND gap (G-9, 1.0 mm on x = SPLIT_X), so no domain's plane
lies over or under another's. Every number is check_breakout_placement's (floorplan §S.4) or a
placed pad's or courtyard's (placed.py); the offsets written here are margins.

The four-sided board (task 9): the NI island is x 145 to 213, y 0 to 90 and the Intan island x
232 to 286.5, y 0 to 70, both on the rack edge y = 0; DGND is everything west of the split
x = 232 outside the NI island (the DGND strip x 213 to 232 between the islands included), and
AGND the column east of it outside the Intan island.

- NI: NI_5V alone, over the island's window (ni_island.plane_zones()), less B-24's corner
  (ni_island.b24_cut(): no NI copper within 2.5 mm of the trio's way from x = 213 to J45's
  pins 62, 68 and 33, ruling 184 (a));
- DGND: +5V over the domain, and +3V3 a tree inside it (priority 1);
- AGND: +12V over the domain, and -12V a tree inside it (priority 1);
- INTAN: ISO_P12 over the domain, ISO_5V a block in its north-west (priority 1) and ISO_N12 a
  tree (priority 2).

How a domain's L5 is divided between its rails is the router's (S-7, [engineering judgment]).
As in rev A, the primary rail fills the domain and the secondary rail is a tree of fingers,
one along each cluster's row of its pins, joined by spines through open board. A tree has no
loop (placed.rect_union refuses one with a hole) and meets the domain's edge along one stretch
at most, so the primary is left in one piece. On In4.Cu only through-hole pads and vias are
obstacles, so a finger may run under SMD parts; its width is set by the through-hole pads
beside it. The pads a finger does not reach are later stages' branches (R13's RAIL_BRANCH,
N-6), as in rev A. Each tree's rectangles are listed in a fixed order (the docstrings below),
because later stages name them by index.

Isolated planes. No via is placed, and island removal is unchanged: each rail's plane holds a
through-hole pad of its net (TP1 +12V, TP2 -12V, TP3 and U62.1 +5V, TP4 +3V3, TP5 ISO_P12,
TP6 ISO_N12, U63.4 ISO_5V, J45 pins 8 and 14 NI_5V, and each ground's connector pins).

K-20 and G-15 on the AGND plane. J2 and J36 pin 62 (AISENSE), both on the rack-end edge
x = BOARD_W, must reach AGND by a trace, not by a pour contact at the connector (K-20), so the
AGND plane's outline is notched 0.75 mm clear of each pad, from that edge. J1's pins 4 and 5
(the inlet's AGND) are full-width copper (G-15), so the AGND plane connects solid. Every other
plane uses the NI island's settings (ni_island.PLANE_ZONE) with a 0.4 mm relief gap
(THERMAL_GAP). Priorities are fixed per zone, and board_io removes unconnected islands, so a
fill is deterministic.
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
# mm, y down). The NI island's is ni_island.WIN, drawn by plane_zones(). The NI island (x 145 to
# 213, y 0 to 90) and the Intan island (x 232 to 286.5, y 0 to 70, its left side on the split)
# both stand on the rack edge; DGND goes round the NI island and stops at the Intan island's
# band, then at the gap below it; AGND is the rest east of the gap.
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
    """AGND_OUTLINE with K-20's two notches. Task 11: J36 and J2 stand on the rack-end edge
    x = W (J36 north of J2), so each notch runs in from that edge round its pin 62."""
    (fx, fy), (bx, by) = placed.at("J36.62"), placed.at("J2.62")
    assert fy < by, "J36 is north of J2 on the rack-end edge (floorplan §S.1)"
    return [
        (X_I1 + _H, 0.0), (W, 0.0),
        (W, fy - _P62), (fx - _P62, fy - _P62), (fx - _P62, fy + _P62), (W, fy + _P62),
        (W, by - _P62), (bx - _P62, by - _P62), (bx - _P62, by + _P62), (W, by + _P62),
        (W, D), (XE, D), (XE, Y_INTAN + _H), (X_I1 + _H, Y_INTAN + _H)]


def _x(key):
    return placed.at(key)[0]


def _y(key):
    return placed.at(key)[1]


def _bx(key, i):
    """Pad 'REF.NUM''s box edge i (0 x0, 1 y0, 2 x1, 3 y1)."""
    return placed.box(key)[i]


def _cy(ref, i):
    """Footprint `ref`'s courtyard box edge i."""
    return placed.footprint(ref).crtyd[i]


# The op-amp rows of the -12V tree (task 11): each row's westmost -12V pin and its capacitor, and
# its eastmost capacitor, read from the placed board
NEG12_ROWS = (("U16.4", "C35.1", "C41.1"), ("U20.4", "C43.1", "C61.1"),
              ("U26.4", "C63.1", "C71.1"))
# the comb's fingers off the strip: (the pin, its capacitor, the second unit's pin and capacitor
# sharing the finger, or None)
NEG12_COMB = (("U83.11", "C207.2", ("U23.11", "C53.1")),
              ("U115.11", "C256.1", ("U77.11", "C166.1")),
              ("U118.11", "C275.1", None))
NEG12_STRIP = ("U31", "U32", "U33", "U34", "U35", "U36", "U37")
NEG12_STRIP_CAPS = ("C73.1", "C75.1", "C77.1", "C79.1", "C81.1", "C83.1", "C85.1")


def neg12_rects():
    """-12V's tree inside AGND (task 11), from the placed parts. In order:
    0 the inlet finger (D2.2, C3.1, C4.1, TP2: the plane's through-hole contact);
    1 the corridor east from it to the strip;
    2 the strip down the U31-U37 column's -12V side (their pin 11 and capacitors; their +12V
      pin 4 and capacitors stay west of it), from U31 to the first op-amp row;
    3 the first op-amp row (U16-U19's pin 4 and capacitors), from the west spine east under the
      strip's foot, which it meets along 3.5 mm, to 0.5 mm short of D28's +12V pad;
    4 the west spine (U88, U89, U117's pin 5 and the gate capacitors west of them), from the
      first row's top to the third row's bottom, west of the U88 family's +12V pin 16;
    5, 6 the second and third rows (U20-U25, U26-U30), off the spine, ending east of their last
      capacitor, short of the strip (a row that met both would close a loop);
    7, 8 the hook to U119's pin 11 and C281, off the spine's north end;
    9-13 the comb off the strip: U83 and U23 (y 147 and 150), U115 and U77 (160 and 165), U118
      (173), each finger ending 0.75 mm west of its westmost pin. Each unit's +12V pin 4 stays
      west of its finger, U23's and U77's below it.
    The DACs' pin 27 and capacitors (beside their +12V pin 28), R310, R313, the clamp diodes
    D23-D28 and D41 are later stages' branches (N-6)."""
    tp2 = placed.box("TP2.1")
    d2 = placed.box("D2.2")
    inlet = (d2[0] - 1.0, d2[1] - 1.0, tp2[2] + 1.5, tp2[3] + 1.5)
    xs0 = min(_bx(f"{u}.11", 0) for u in NEG12_STRIP) - 0.75
    xs1 = max(_bx(c, 2) for c in NEG12_STRIP_CAPS) + 0.75
    corridor = (inlet[2], inlet[1], xs0, inlet[1] + 4.0)
    rows = [(_bx(pin, 1) - 1.0, _bx(cap, 3) + 1.0, _bx(last, 2) + 1.25)
            for pin, cap, last in NEG12_ROWS]
    strip = (xs0, _bx("U31.11", 1) - 1.5, xs1, rows[0][0])
    # the first row runs on under the strip's foot, to 0.5 mm short of D28's +12V pad
    xr1 = min(xs1, _bx("D28.2", 0) - 0.5)
    gate5 = ("U88.5", "U89.5", "U117.5")
    gcaps = ("C201.2", "C218.2", "C273.2")
    xw0 = min(_bx(k, 0) for k in gate5 + gcaps) - 0.8
    xw1 = min(_bx(f"{u}.16", 0) for u in ("U88", "U89", "U117")) - 1.0
    yw0 = min(_bx(c, 1) for c in gcaps) - 1.0
    spine = (xw0, yw0, xw1, rows[2][1])
    hook = (_bx("U119.11", 0) - 0.75, _bx("C281.1", 1) - 1.25, _bx("C281.1", 2) + 0.75, yw0 + 1.0)
    join = (xw0, yw0 - 2.0, hook[2], yw0 + 1.0)
    out = [inlet, corridor, strip,
           (xw0, rows[0][0], xr1, rows[0][1]), spine,
           (xw0, rows[1][0], rows[1][2], rows[1][1]),
           (xw0, rows[2][0], rows[2][2], rows[2][1]),
           join, hook]
    for pin, cap, second in NEG12_COMB:
        y = _y(pin)
        out.append((_bx(pin, 0) - 0.75, y - 1.75, xs0, y + 1.75))
        if second:
            p2, c2 = second
            out.append((_bx(p2, 0) - 0.75, y - 1.75, xs0, max(_bx(c2, 3), _bx(p2, 3)) + 1.45))
    return out


def pos3v3_rects():
    """+3V3's tree inside DGND (task 11). In order:
    0 U1's block (U1, C7, C8, TP4: the plane's through-hole contact), to the gap's edge;
    1 the spine down the gap's edge to U66 (U66, C143, C144, R188, R189), J18 west of it;
    2 the arm west from U1's block, between the U70/U8 row and H7's keep-out;
    3 the column north from the arm's west end to U5-U7's row, east of R119 and R184;
    4 the U5-U7 finger along their pin-20 row (with C22-C24, R265 and R321);
    5, 6 the U14 arm south, east of J12, and its foot west to U14's pin 20 and C32.
    R119, R331 and the +3V3 pads on AGND (U54, U55, C120: G-12) are later stages' branches."""
    tp4 = placed.box("TP4.1")
    u1y1 = _cy("U1", 3) + 1.0
    # 3 mm of plane west of TP4, where the arm comes in: TP4's relief and H4's keep-out leave
    # less than 2 mm north and south of it
    block = (tp4[0] - 3.0, tp4[1] - 1.5, XW, u1y1)
    spine = (_cy("J18", 2) + 0.5, u1y1, XW, _bx("R189.1", 3) + 1.5)
    hx, hy = chk.MOUNTING_HOLES["H7"]
    ya0 = max(_cy("U70", 3), _cy("U8", 3)) + 0.3
    ya1 = hy - chk.MOUNTING_KEEPOUT_R_MM - 0.4
    xc0 = max(_bx("R119.1", 2), _bx("R184.1", 2)) + 0.8
    xc1 = xc0 + 6.0
    arm = (xc0, ya0, block[0], ya1)
    yr0 = min(_bx(f"U{n}.20", 1) for n in (5, 6, 7)) - 0.75
    yr1 = max(_bx("R321.2", 3), _bx("R265.2", 3)) + 0.4
    row = (_bx("U5.20", 0) - 2.0, yr0, _bx("C24.1", 2) + 1.0, yr1)
    column = (xc0, yr0, xc1, ya1)
    xu0 = _cy("J12", 2) + 0.75
    yu1 = _bx("U14.20", 3) + 1.0
    u14 = (xu0, ya0, xu0 + 4.0, yu1)
    foot = (_bx("C32.1", 0) - 1.0, _bx("C32.1", 1) - 0.75, xu0 + 4.0, yu1)
    return [block, spine, arm, column, row, u14, foot]


def iso5v_rects():
    """ISO_5V's block in the Intan island's north-west (task 11): from the band west of it and
    the rack edge to 1 mm east of R260 and 1.45 mm south of TP12 (U63.4, the plane's through-hole
    contact, U65.12, C137, C138, C142, the pull-ups, U75.20, C158, D39, R260)."""
    return [(X_I0 + _H, 0.0, _bx("R260.1", 2) + 1.0, _bx("TP12.1", 3) + 1.45)]


def ison12_rects():
    """ISO_N12's tree (task 11). In order:
    0 the U4 band (U4 whole, R262, C20, R3, C21's row north of U39's ISO_P12 pin 7);
    1 its tail west of U39 to C21 and R3;
    2 the arm east from the band to the spine;
    3 the spine down past TP6 (the plane's through-hole contact) to the island's band;
    4 the INA105s' pin-4 strip (U39, U41, C89, C93) along the band, east to the island's side.
    U4's courtyard is inside 0 (P-6: no other net's fill under it); U3 stays in ISO_P12."""
    u4 = placed.footprint("U4").crtyd
    yb0 = _bx("R262.1", 1) - 0.6
    yb1 = u4[3] + 0.47
    xb0 = _bx("R3.1", 0) - 0.55
    xb1 = _bx("C20.1", 2) + 0.5
    band = (xb0, yb0, xb1, yb1)
    tail = (xb0, yb1, _cy("U39", 0) + 0.4, max(_bx("C21.1", 3), _bx("R3.1", 3)) + 0.55)
    tp6 = placed.box("TP6.1")
    spine = (tp6[0] - 1.5, tp6[1] - 1.5, tp6[2] + 1.5, Y_INTAN - _H)
    arm = (xb1, yb0, spine[0], yb0 + 3.0)
    strip = (_bx("U39.4", 0) - 1.0, _bx("U39.4", 1) - 1.0, X_I1 - _H, Y_INTAN - _H)
    return [band, tail, arm, spine, strip]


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
