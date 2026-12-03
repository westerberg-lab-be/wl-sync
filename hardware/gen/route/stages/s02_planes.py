"""Stage 2 (task R3): the fences and the planes, routing-brief §3 steps 1 and 2.

Step 1 draws nothing: the 17 rule areas (placement.md §3.4's nine and task R0's eight
mounting-hole keep-outs) and the two slots are the placed board's, and every plane below is
held clear of them by its outline and by KiCad's keep-outs both. Step 2 draws the twelve
planes, one zone each, and nothing else: no track, no via. A zone completes no net, so
COMPLETE is empty and every plane net is only touched.

L2 (In1.Cu), S-6: AGND, DGND, NI_GND and INTAN_GND, each over its whole domain.
L3 (In2.Cu), S-7: in each domain its rails, the splits in the same places as L2's (S-6),
because every outline below is its domain's REGIONS rectangle(s) less the barrier bands
(B-7) and the AGND/DGND gap (G-9, 1.0 mm on x = 170), so no domain's plane lies over or
under another's:

- NI: NI_5V alone, over the island's window (ni_island.plane_zones(), task R1d's, which R5
  and R12 inherit);
- DGND: +5V over the domain but J3's In2.Cu escape field (J3_FIELD, a hole), and +3V3 a
  tree inside it (priority 1);
- AGND: +12V over the domain, and -12V a tree inside it (priority 1);
- INTAN: ISO_P12 over the domain, ISO_5V a block in its north-west corner (priority 1) and
  ISO_N12 a tree (priority 2).

How a domain's L3 is divided between its rails is the router's (S-7, [engineering
judgment]). The rail pads are interleaved at a few millimetres everywhere (each op-amp's
V+ and V- pins, each clamp diode's two ends), so no division puts every pad over its own
rail, and a split fine enough to try would leave necks far under the 2 mm bound. The
division here is coarse and follows the clusters: the primary rail fills the domain, and
the secondary rail is a tree of fingers, one along each cluster's row of its pins, joined
by a spine through the empty middle. A tree that meets the domain's edge along at most one
stretch leaves the primary in one piece. The fingers are 4.5 mm wide or more as drawn
(the R113-R119 finger is the narrowest; the ISO_N12 strip, 5.05 mm drawn, fills 4.05 mm
past the Intan slot's keep-out). Each finger's edge is put between its cluster's two rows
of pins. The pads a finger cannot reach are later stages' branches, by the plan's ruling
(R3 fix round 1):
- R6 (routing-brief §3 step 5, the ISO_PWR nets, N-5): ISO_5V's D39.2 (44.5 mm through
  the Intan island), U75.20 (17.6 mm) and C158.1 (17.2 mm), and ISO_N12's INA105 bypass
  capacitors C93-C117 (4.4-7.2 mm);
- R9, with the clamps: the -12V ends of the clamp diodes D23-D38 (7.5-14.9 mm), as
  partial -12V;
- R13 (N-6, RAIL_BRANCH): the rest, among them U38-U52 pin 27 (-12V, about 11.6 mm) and
  the +3V3 resistors R220, R121, R113 and R116 (11.5-24.6 mm).

Isolated planes (task R2's concern). No via is placed, and island removal is unchanged:
each rail that no other through-hole pin reaches gets its own test point inside its own
copper, which joins the plane through its barrel: TP2 (-12V, at 193.25, 86.5) in -12V's
inlet finger, TP5 (ISO_P12, 118, 188) in ISO_P12's west column, TP6 (ISO_N12, 128, 188) in
ISO_N12's band. The other nine planes each hold a through-hole pad of their net (TP1, TP3,
TP4, U63 pin 4, J45 pins 8 and 14, J1 pins 4 and 5, the BNC shells, the connectors' DGND
pins).

K-20 and G-15 on the AGND plane. J2 and J36 pin 62 (AISENSE) must reach AGND by a trace,
not by a pour contact at the connector (K-20), so the AGND plane's outline is notched
0.75 mm clear of each, from the board edge. That leaves J1 pins 4 and 5 as the plane's only
through-hole pads, and G-15 asks for full-width copper there (routing-brief §4.7: "no
relief there"), so the AGND plane connects solid. Every other plane, the NI island's two
included, uses the NI island's settings (ni_island.PLANE_ZONE: thermal, 0.6 mm spokes,
0.2 mm clearance, 0.25 mm minimum width) with a 0.4 mm relief gap in place of its 0.5
(THERMAL_GAP, below); routing-brief §4.7 leaves thermal relief otherwise open. Priorities
are fixed per zone, and board_io removes unconnected islands, so a fill is deterministic.
R5 and R12, which lay the island with NiIsland, call its route(planes=False): the island's
planes are this stage's.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402  (REGIONS, the bands, the split)

STAGE = 2
NAME = "planes"
DUE = ["S-7", "G-1/overlap", "G-3"]
COMPLETE: list[str] = []          # a zone never completes a net

GROUNDS = ("AGND", "DGND", "NI_GND", "INTAN_GND")
RAILS = ("+12V", "-12V", "+5V", "+3V3", "NI_5V", "ISO_P12", "ISO_N12", "ISO_5V")
PLANE_NETS = GROUNDS + RAILS

_H = chk.BAND_MM / 2              # 1.25: half of a barrier band (B-7)
_G = chk.SPLIT_GAP_MM / 2         # 0.5: half of the AGND/DGND gap (G-9)
W, D = chk.BOARD_W, chk.BOARD_H   # 430 x 240
X_SPLIT, Y_INTAN = chk.SPLIT_X, chk.INTAN_LINE_Y
X_NI, Y_NI = chk.NI_X, chk.NI_BACK_Y
X_I0, X_I1 = chk.INTAN_X0, chk.INTAN_X1

# Each domain's REGIONS outline less the bands and the gap, as one polygon (board frame,
# mm, y down). The NI island's is ni_island.WIN, drawn by plane_zones().
DGND_OUTLINE = [(0.0, 0.0), (X_SPLIT - _G, 0.0), (X_SPLIT - _G, Y_INTAN - _H),
                (X_I0 - _H, Y_INTAN - _H), (X_I0 - _H, D), (X_NI + _H, D),
                (X_NI + _H, Y_NI - _H), (0.0, Y_NI - _H)]
AGND_OUTLINE = [(X_SPLIT + _G, 0.0), (W, 0.0), (W, D), (X_I1 + _H, D),
                (X_I1 + _H, Y_INTAN - _H), (X_SPLIT + _G, Y_INTAN - _H)]
INTAN_OUTLINE = [(X_I0 + _H, Y_INTAN + _H), (X_I1 - _H, Y_INTAN + _H), (X_I1 - _H, D),
                 (X_I0 + _H, D)]

# K-20: the AGND plane keeps 0.75 mm clear of J2 and J36 pin 62 (AISENSE), by a notch from
# the board edge round each pad (J2.62 at (212.665, 5.1), J36.62 at (288.335, 234.9); each
# pad 1.4 mm across). Panel connectors: they never move (Global Constraints).
K20_CLEAR = 0.75
_P62 = 0.7 + K20_CLEAR
AGND_L2_OUTLINE = [
    (X_SPLIT + _G, 0.0), (212.665 - _P62, 0.0), (212.665 - _P62, 5.1 + _P62),
    (212.665 + _P62, 5.1 + _P62), (212.665 + _P62, 0.0), (W, 0.0), (W, D),
    (288.335 + _P62, D), (288.335 + _P62, 234.9 - _P62), (288.335 - _P62, 234.9 - _P62),
    (288.335 - _P62, D), (X_I1 + _H, D), (X_I1 + _H, Y_INTAN - _H),
    (X_SPLIT + _G, Y_INTAN - _H)]

# -12V inside AGND (priority 1 over +12V): a spine x 244-256 from y 17.5 to 211.5, with
#   - the U35-U37 finger, x 201-244, y 17.5-26.5 (their -12V pins at y 21-24, +12V at 28-31;
#     the H4 keep-out bites its north edge),
#   - the inlet finger, x 183-244, y 81-97 (D2, C3, C4, D41 and TP2; D1's +12V at y 79),
#   - the INA105-row finger, x 176-244, y 143-149.5, north of U38-U52 (their -12V
#     capacitors at y 151),
#   - the U16-U30 finger, x 256-418.3, y 31.7-44 (U16-U21's -12V pins at y 33-35, +12V at
#     27-30) and y 34.7-44 from x 331.5 (U22-U30's -12V at 36-38, +12V at 30-33), ending
#     3 mm short of the H5 keep-out,
#   - the U31-U34 finger, x 256-297, y 200-211.5 (-12V at y 207-210, +12V at 214-217).
NEG12_OUTLINE = [
    (201.0, 17.5), (256.0, 17.5), (256.0, 31.7), (331.5, 31.7), (331.5, 34.7), (418.3, 34.7),
    (418.3, 44.0), (256.0, 44.0), (256.0, 200.0), (297.0, 200.0), (297.0, 211.5),
    (244.0, 211.5), (244.0, 149.5), (176.0, 149.5), (176.0, 143.0), (244.0, 143.0),
    (244.0, 97.0), (183.0, 97.0), (183.0, 81.0), (244.0, 81.0), (244.0, 26.5), (201.0, 26.5)]

# +3V3 inside DGND (priority 1 over +5V): from the gap edge (x 169.5, y 72 to the Intan
# band at 163.75), which with the band's edge is its one stretch of the domain's edge,
#   - the U1/U66-U68 block, x 151-169.5, y 97.5-140, and x 154-169.5 to the band (TP4,
#     J18, U1's tab pad at x 162.65; U1 pin 3 (+5V) and the D3/C5/C6 inlet stay west of
#     x 158.5 and north of y 97.5),
#   - the U14 arm, x 134-169.5, y 72-82.5, and from it a link x 134-144 north to
#   - the U5-U7 finger, x 86-144, y 34-40 (their +3V3 pins at y 37),
#   - the R113-R119 finger, x 86-154, y 145.5-150.
POS3V3_OUTLINE = [
    (86.0, 34.0), (144.0, 34.0), (144.0, 72.0), (X_SPLIT - _G, 72.0),
    (X_SPLIT - _G, Y_INTAN - _H), (154.0, Y_INTAN - _H), (154.0, 150.0), (86.0, 150.0),
    (86.0, 145.5), (154.0, 145.5), (154.0, 140.0), (151.0, 140.0), (151.0, 97.5),
    (158.5, 97.5), (158.5, 82.5), (134.0, 82.5), (134.0, 40.0), (86.0, 40.0)]

# +5V's hole over J3's In2.Cu escape field (the controller's ruling, task R12 fix round 1).
# N-13 leaves J3's inner rows no outer-layer way out, so stage 11 escapes them on In2.Cu,
# here only (s11_remaining_digital uses this polygon as J3's In2.Cu area). Over the +5V
# plane those escapes left slivers between the rows (necks of 0.3, 0.7 and 1.1 mm), so +5V
# is not poured here: J3's pin field (x 86.05-127.96, rows y 5.1-10.82, every pin through-
# hole and none of them +5V) and, east of x 104.5, the escapes' via rows between the series
# resistors R5-R22 (y 13.5 and 16.75; their pads are F.Cu only). No +5V pad needs plane
# inside it: the nearest, the clamp diodes' pin 2 (D8.2 at (99.06, 15.45), D4.2
# at (102.06, 19.7), D12.2 at (129.69, 21.05)), stay over the plane west of x 104.5 and
# south of y 17.6, where R13 drops them. The hole stops 3.9 mm from the board's north edge,
# so a band of +5V 3.4 mm wide (from the edge's clearance to J3's first-row antipads) runs on
# north of J3: it is one of the two links between the plane's north-east (x 130-169.5,
# y 0-34, fenced by +3V3's U5-U7 finger and its link north to the U14 arm) and the rest; the
# other is the clamp field, y 17.6-34. DGND on In1.Cu stays whole above the escapes as their
# reference.
J3_FIELD = [(84.5, 3.9), (130.3, 3.9), (130.3, 17.6), (104.5, 17.6), (104.5, 12.6),
            (84.5, 12.6)]

# ISO_5V inside INTAN (priority 1 over ISO_P12): the U63/U64/U65 corner, x 113.25-155,
# y 166.25-178 (U63 pin 4, the opto supply resistors and capacitors).
ISO5V_OUTLINE = [(X_I0 + _H, Y_INTAN + _H), (155.0, Y_INTAN + _H), (155.0, 178.0),
                 (X_I0 + _H, 178.0)]
# ISO_N12 inside INTAN (priority 2): the INA105 row's strip, x 155 to the island's east band,
# y 166.25-171.3 (their ISO_N12 pin 4 at y 169, ISO_P12 pin 7 at 173), a spine x 155-166
# down to y 197.5 (wide enough to pass U2's secondary pins at x 160), and the U4 band,
# x 125-166, y 186.9-197.5 (U4, C19-C21, R3 and TP6; U3's ISO_P12 parts end at y 186.5,
# TP5 and TP7 west of x 125).
ISON12_OUTLINE = [(155.0, Y_INTAN + _H), (X_I1 - _H, Y_INTAN + _H), (X_I1 - _H, 171.3),
                  (166.0, 171.3), (166.0, 197.5), (125.0, 197.5), (125.0, 186.9),
                  (155.0, 186.9)]


# The planes' thermal relief gap: ni_island.PLANE_ZONE's 0.5 mm leaves two 1.5 mm2 islands
# in each of NI_GND and DGND on In1.Cu, each a web joining two neighbouring ground pins of
# J45 (7 and 9, 13 and 15) or J3 (7 and 9, 13 and 15) that their neighbours' clearances cut
# off from the plane; at THERMAL_GAP every plane fills as one piece.
THERMAL_GAP = 0.4


def _plane(net, layer, outline, priority=0, **kw):
    from hardware.gen.route.stages.ni_island import PLANE_ZONE
    z = dict(PLANE_ZONE, thermal_gap=THERMAL_GAP, net=net, layer=layer,
             outline=[list(q) for q in outline],
             priority=priority, name=f"{net} plane ({'S-6' if net in GROUNDS else 'S-7'})")
    z.update(kw)
    return z


def zones() -> list[dict]:
    from hardware.gen.route.stages.ni_island import plane_zones
    L2, L3 = "In1.Cu", "In2.Cu"
    return plane_zones(thermal_gap=THERMAL_GAP) + [
        _plane("DGND", L2, DGND_OUTLINE),
        _plane("AGND", L2, AGND_L2_OUTLINE, connect="solid"),
        _plane("INTAN_GND", L2, INTAN_OUTLINE),
        _plane("+5V", L3, DGND_OUTLINE, holes=[J3_FIELD]),
        _plane("+3V3", L3, POS3V3_OUTLINE, priority=1),
        _plane("+12V", L3, AGND_OUTLINE),
        _plane("-12V", L3, NEG12_OUTLINE, priority=1),
        _plane("ISO_P12", L3, INTAN_OUTLINE),
        _plane("ISO_5V", L3, ISO5V_OUTLINE, priority=1),
        _plane("ISO_N12", L3, ISON12_OUTLINE, priority=2),
    ]


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in PLANE_NETS]


def layers(net: str) -> tuple[str, ...]:
    return ("In1.Cu",) if net in GROUNDS else ("In2.Cu",)


def order(nets: list[str]) -> list[str]:
    return []                     # nothing is routed with tracks: the planes are zones


def fixed() -> list[dict]:
    return []
