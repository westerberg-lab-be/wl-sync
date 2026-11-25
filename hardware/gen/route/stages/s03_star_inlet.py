"""Stage 3 (task R4): the star and the inlet, routing-brief §3 step 3.

One small area at (150-197, 72-104), where two ground domains, four ties and the fuse
chains meet, and the two forced split crossings P5_RAW and FAN_12V_RAW pass through it
(G-1 to G-8, G-14, G-15, P-1, P-2, N-1 to N-3; G-10, G-11 as amended by ruling R45). Every
piece but one is hand-planned and lives in fixed(), where a reviewer can read it; the area
is dense and each piece has one right place. route(ctx) adds only CHASSIS_GND, the one long
net (J56 to NT3, 50.4 mm by the judge), searched by the engine on its default interface.

The pieces, by rule (board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill, N-14; no
via in or within 0.2 mm of an SMD pad, N-16; no via in the agnd_dgnd_gap, x 169.5-170.5):

- P-2, the chains in netlist order at J1, nothing else on a *_RAW or *_FUSED net:
  - P12_RAW (INLET, 1.0 mm, N-1): J1.1 -> F2.1, and F2.1 -> F1.1 under F1.2 at y 77;
  - P12_FUSED (1.0): F2.2 -> D1.2;  N12_RAW (INLET_N12, 0.8, N-2): J1.2 -> F3.1;
  - N12_FUSED (0.8): F3.2 -> D2.1;  P5_FUSED (1.0): F4.2 -> D3.2.
- G-10/G-11, the two forced crossings, each an F.Cu track crossing x = 170 once:
  - P5_RAW (1.0): J1.3 -> F4.1, straight along y 85.08 (9.4 mm from NT1);
  - FAN_12V_RAW (FAN, 0.8, N-3): F1.2 west along y 75 to x 171.3, south past J1's west
    side, and across x = 170 at y 81.3 (13.2 mm from NT1) to D44.2. Crossing at y 75
    would be the shorter path, but it would leave a 10 mm gap to P5_RAW's crossing that
    R8's corridor (no gap over 5 mm) would have to fill under J1; at 81.3 the two forced
    crossings are 3.8 mm apart.
- G-1, G-8, G-15, the star at NT1 (pads 2 mm round; the tie's bridge is 2 mm): every
  track joined to NT1 is 2.0 mm wide. The DGND bar joins NT2.2 and NT3.2 to NT1.2 on
  copper, so G-8's "no connection narrower than 2 mm" holds at those two pads as well:
  later DGND copper reaches them by a via or at 2 mm (plan, Notes from R4).
  - AGND side: J1.4 -> J1.5 -> NT1.1, "full-width copper" from both AGND pins of J1 (G-15).
    J1's barrels join the AGND plane solid (stage 2), so the AGND return of the whole
    digital side reaches J1 through NT1 on this copper (G-8).
  - DGND side: from NT1.2 west to four vias (x 165.3/166.3, y 93.9/95.1) to the DGND plane,
    and a bar south through NT2.2 to NT3.2 with a fifth via between NT1 and NT2, so the
    three ties' DGND sides meet at the star on copper as well as through the plane (G-4:
    "the fan feed and return are star-connected there"). Five vias, by the via rule below.
  - Nothing crosses x = 170 here: NT1's own pads straddle it.
- N-1, +5V from D3 to its In2.Cu plane at 1.0 mm: D3.1 -> three vias south of the pad,
  with the entry capacitors C5.1 and C6.1 on the same 1.0 mm copper (G-14), so every +5V
  track before the plane is 1.0 mm.
- N-2, -12V from D2 to its plane at 0.8 mm: D2.2 -> C4.1 and C3.1, and two vias on a
  0.8 mm cross-piece between D2.2 and C3.1, in the -12V inlet finger.
- +12V from D1 (routing-brief §2: "its width is yours"): 0.8 mm, N-2's width for the same
  0.5 A fuse hold, D1.1 -> C2.1 and C1.1, two vias on a cross-piece.
- G-14, each entry group's return on its own side of NT1: C5.2 and C6.2 to DGND, C1.2 to
  C4.2 to AGND, each by a short stub and one via (1.0 mm on the +5V side, 0.8 mm on the
  +-12V side, the widths of the rails they bypass).
- G-5, CHASSIS_GND: NT3.1 to J56 by its own track (route(ctx), below), never poured (G-3).
  1.0 mm, [engineering judgment]: CHASSIS_GND is a Default-class net, and the chassis bond
  should not be the thinnest conductor in its path. It runs on B.Cu west of x 160, out of
  the corridor's western approach (fix round 1, M-4; route(), below).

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
- G-6 holds as placed (NT4 pad 1 is 4.9 mm from U63 pad 6, and ISO_5V_RTN has its five
  pins): ISO_5V_RTN's copper is U63's input loop, R5's ("C162 and NT4 are tight and fixed
  in shape", routing-brief §3 step 4).
- G-4 holds as placed (NT2 6.0 mm from NT1). FAN_12V (D44.1 on) and FAN_RTN (NT2.1 on) are
  the fan pair, R13's (G-24, N-3, P-14; floorplan.md Open question 6 is the user's).
- The PGOOD LEDs and resistors (D40-D42, R192-R194), U1, and every other rail branch are
  R12's and R13's (N-6).

COMPLETE: the eight nets this stage finishes. The plane nets it extends (AGND, DGND,
+12V, -12V, +5V) are only touched.
"""
from __future__ import annotations

STAGE = 3
NAME = "star-inlet"
DUE = ["G-1/overlap", "G-3", "G-4", "G-5", "G-6", "N-1", "N-2", "G-10/foreign",
       "G-10/once", "G-10/stretch"]
COMPLETE = ["CHASSIS_GND", "FAN_12V_RAW", "N12_FUSED", "N12_RAW", "P12_FUSED", "P12_RAW",
            "P5_FUSED", "P5_RAW"]

VIA = {"size": 0.6, "drill": 0.3}
W_INLET, W_N12, W_FAN, W_STAR = 1.0, 0.8, 0.8, 2.0    # N-1, N-2, N-3; G-8's 2 mm
W_CHASSIS = 1.0


def _t(net, width, *pts, layer="F.Cu"):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [list(p) for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [x, y], **VIA}}


def fixed() -> list[dict]:
    out = [
        # P-2: the chains (pad centres from the placed board)
        _t("P12_RAW", W_INLET, (173.5, 80.0), (174.5, 79.0), (177.512, 79.0)),
        _t("P12_RAW", W_INLET, (177.512, 79.0), (177.512, 77.0), (180.488, 77.0),
           (180.488, 75.0)),
        _t("P12_FUSED", W_INLET, (180.488, 79.0), (185.5, 79.0)),
        _t("N12_RAW", W_N12, (173.5, 82.54), (174.96, 82.54), (175.42, 83.0),
           (177.512, 83.0)),
        _t("N12_FUSED", W_N12, (180.488, 83.0), (185.5, 83.0)),
        _t("P5_FUSED", W_INLET, (164.012, 85.08), (159.5, 85.08)),
        # G-10/G-11: the two forced crossings, once each, on F.Cu
        _t("P5_RAW", W_INLET, (173.5, 85.08), (166.988, 85.08)),
        _t("FAN_12V_RAW", W_FAN, (177.512, 75.0), (171.3, 75.0), (171.3, 80.5),
           (170.5, 81.3), (160.5, 81.3), (159.5, 80.3), (159.5, 79.5)),
        # G-8, G-15: the star's AGND side, J1.4 -> J1.5 -> NT1.1
        _t("AGND", W_STAR, (173.5, 87.62), (173.5, 90.16), (173.5, 93.0), (172.0, 94.5)),
        # G-8, G-4: the star's DGND side, NT1.2 west to the vias and south to NT2.2, NT3.2
        _t("DGND", W_STAR, (168.0, 94.5), (165.3, 94.5)),
        _t("DGND", W_STAR, (168.0, 94.5), (168.0, 98.5), (168.0, 101.5)),
        _v("DGND", 165.3, 93.9), _v("DGND", 165.3, 95.1),
        _v("DGND", 166.3, 93.9), _v("DGND", 166.3, 95.1),
        _v("DGND", 168.0, 96.5),
        # N-1: +5V from D3.1 to the plane at 1.0 mm, C5.1 and C6.1 on it (G-14)
        _t("+5V", W_INLET, (151.45, 85.08), (154.5, 85.08)),
        _t("+5V", W_INLET, (155.6, 85.08), (155.6, 86.85), (156.75, 86.85)),
        _t("+5V", W_INLET, (154.0, 87.975), (154.0, 86.85), (155.6, 86.85)),
        _v("+5V", 154.0, 86.85), _v("+5V", 155.6, 86.85), _v("+5V", 156.75, 86.85),
        # G-14: the +5V entry capacitors' returns to DGND
        _t("DGND", W_INLET, (149.55, 85.0), (149.55, 83.35)), _v("DGND", 149.55, 83.35),
        _t("DGND", W_INLET, (154.0, 89.525), (154.0, 90.9)), _v("DGND", 154.0, 90.9),
        # +12V from D1.1 (0.8 mm), C2.1 and C1.1 on it
        _t("+12V", W_N12, (190.5, 79.0), (193.475, 79.0)),
        # (each joint is a track end: KiCad joins a track end lying on copper, never two
        # tracks that only cross)
        _t("+12V", W_N12, (190.5, 79.0), (190.5, 77.4), (190.5, 76.2)),
        _t("+12V", W_N12, (190.5, 77.4), (189.2, 77.4)),
        _t("+12V", W_N12, (190.5, 77.4), (191.8, 77.4)),
        _v("+12V", 189.2, 77.4), _v("+12V", 191.8, 77.4),
        # N-2: -12V from D2.2 to the plane at 0.8 mm, C4.1 and C3.1 on it
        _t("-12V", W_N12, (190.5, 83.0), (193.475, 83.0)),
        _t("-12V", W_N12, (190.5, 83.0), (190.5, 84.6), (190.5, 85.8)),
        _t("-12V", W_N12, (190.5, 84.6), (189.1, 84.6)),
        _t("-12V", W_N12, (190.5, 84.6), (191.9, 84.6)),
        _v("-12V", 189.1, 84.6), _v("-12V", 191.9, 84.6),
        # G-14: the +-12V entry capacitors' returns to AGND
        _t("AGND", W_N12, (190.5, 74.3), (190.5, 72.95)), _v("AGND", 190.5, 72.95),
        _t("AGND", W_N12, (195.025, 79.0), (196.4, 79.0)), _v("AGND", 196.4, 79.0),
        _t("AGND", W_N12, (195.025, 83.0), (196.4, 83.0)), _v("AGND", 196.4, 83.0),
        _t("AGND", W_N12, (190.5, 87.7), (190.5, 89.05)), _v("AGND", 190.5, 89.05),
    ]
    return out


def zones() -> list[dict]:
    return []


def nets(board_nets: list[str]) -> list[str]:
    touched = {(f.get("track") or f.get("via"))["net"] for f in fixed()} | {"CHASSIS_GND"}
    return [n for n in board_nets if n in touched]


def layers(net: str) -> tuple[str, ...]:
    return ("F.Cu", "B.Cu") if net == "CHASSIS_GND" else ("F.Cu",)


def order(nets: list[str]) -> list[str]:
    return ["CHASSIS_GND"] if "CHASSIS_GND" in nets else []


# CHASSIS_GND's search (fix round 1, M-4): its copper keeps out of the western approach to
# the G-10 corridor, the band x 160-170, y 50-165, on both outer layers, so that R8's
# crossings from J7 and U14 can change layer west of the star. Its path's centre stays in
# these areas (1.0 mm wide, so the copper is 0.5 mm wider): a lane west of the band, and
# the two places the net must enter it, its own pads. J56 (6.4 mm, centre 165, 55) is in
# the band, so the track leaves it due west; NT3.1 is in the star box (x 160-170,
# y 92-103), reached from the west along its own row.
CHASSIS_LANE = (150.0, 50.0, 159.5, 104.0)
CHASSIS_J56 = (159.5, 54.0, 165.0, 56.0)
CHASSIS_NT3 = (159.5, 100.5, 163.5, 102.5)
STAR_BOX = (160.0, 92.0, 170.0, 103.0)
APPROACH_BAND = (160.0, 50.0, 170.0, 165.0)


def route(ctx) -> None:
    from hardware.gen.route.search import rect_area
    both = ("F.Cu", "B.Cu")
    bad = ctx.route_net(ctx.grid, ctx.result, "CHASSIS_GND", layers("CHASSIS_GND"),
                        ctx.earlier_nets, width=W_CHASSIS,
                        within=[rect_area(*a, both) for a in
                                (CHASSIS_LANE, CHASSIS_J56, CHASSIS_NT3)],
                        layer_cost={"F.Cu": 3.0})
    if bad:
        ctx.failed["CHASSIS_GND"] = bad
