"""Stage 10 (task R11): comparators, thresholds, I2C and USB, routing-brief §3 step 10
(K-24 to K-31, N-9).

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm
of an SMD pad (N-16); every track 0.2 mm (Default), 0.25 mm on the ANALOG *_THR nets (N-7)
except S-5's neck-downs inside U55's courtyard; nothing crosses x = 170 (G-10: the G-11 nets
crossed at stage 7). The nets:
- the comparator outputs (K-24), from their stage-7 copper on: PD1_COMP to J7.38, U73.2,
  U11.2/U11.6 and R113; PD2_COMP to U73.3, U11.3/U11.7 and R116; ACC_TRIG to U11.4 and R119;
- the four threshold nets from U55 (MCP4728, MSOP-10) to U54 (K-25), and the six hysteresis
  nodes of U54 and U76 (K-26: PD1/PD2/ACC_TRIG/A_MISC1_COMP_FB, CAM_FRAME_EYE/BEH_FB);
- the frame-time inputs' connector legs, J17.3 to R211 and J6.3 to R216 (K-28);
- I2C_SCL and I2C_SDA from U66 on to R188/R189, U67 and U68 (K-29);
- the USB pair from J18 to U66 (N-9, K-30);
- U55's two AGND pins (4 and 10), which only its body can reach, to their own via.

THE COMPARATOR FIELD (field(), hand-planned: the engine walls the middle threshold pins and
takes 18 vias). Stage 7's +3V3 feed closes U55's east column (x 191.05) and top (y 46.4), so
U55's threshold outputs (pins 6 to 9, east column) leave only through its body's south face.
Below it, stage 9's A_MISC1 diagonal (R190.1 to its via at (188.8, 53.0)) and stage 7's
ACC_TRIG L (to R118.1) leave one F.Cu corridor south-west to U54, three 0.25 mm tracks wide
at 0.2005 mm least gap (the two threshold diagonals lean 0.01 to 0.08 mm), one of them
A_MISC1_COMP_FB, which must reach R120.2 at the corridor's mouth. And B.Cu
is walled across the field by the I2C lanes (x 183.2, 184.0, y 47.5 to 107) and stage 7's
two rows under U54 (y 48.8, 49.46): north of y 47.2 is the only way over the lanes, and one
0.25 mm channel (x 182.45 to 182.75, between A_MISC1_COMP's and ACC_TRIG's vias and the SCL
lane) the only way down into the B.Cu under U54. So:
- U55 (S-5, fanout()): pins 9 (A_MISC1_COMP_THR) and 6 (PD1_COMP_THR) leave through the
  body's south face on 0.2 mm necks; pins 8 (ACC_TRIG_THR) and 7 (PD2_COMP_THR) go on
  0.15 mm necks to vias in the body. Every neck ends inside U55's courtyard; the 0.25 mm
  track begins there. Pins 4 and 10 (AGND) join across the body's west and north edges to an
  AGND via in it.
- A_MISC1_COMP_THR: the corridor, then the strip under R117/R118, to U54.8. 0 vias.
- PD1_COMP_THR: the corridor and the strip (the southmost), then a via near R190.2, B.Cu
  west under R111/R114, a via at the slot west of U54's west column, and up that slot to
  U54.4. 2 vias.
- ACC_TRIG_THR: from its body via on B.Cu north, west over the SCL via, to a via north-east
  of R112, then F.Cu under R112.2 and down the east lane of U54's body to U54.10. 2 vias.
- PD2_COMP_THR: from its body via on B.Cu north, west, down the channel and south-west under
  U54 to a via in U54's body, beside U54.6. 2 vias.
- ACC_TRIG_FB: U54.11 to R117.2 to R118.2. A_MISC1_COMP_FB: U54.9 out of its outer end along
  the corridor's north-west side to R120.2, and out of its inner end down U54's body and east
  along the passage under U54.8 to R190.2. PD1_COMP_FB: R112.2 down the west lane of U54's
  body to U54.5; R111.2 by a via pair (B.Cu, 2 vias). PD2_COMP_FB: R115.2 round the north of
  R112, under R112.2 and down the middle lane to U54.7 and on to R114.2 (0 vias, 25 mm).
Nine vias in the field: six on the threshold nets (their floor once A_MISC1_COMP_FB's two
branches are laid: task R11's report), two on PD1_COMP_FB, and U55's AGND via. The hysteresis
nodes are short but PD2_COMP_FB (25 mm, its R115 lies north of the comparator).

U11 (u11()): its inputs interleave (2 PD1, 3 PD2, 4 ACC, 5 RHS, 6 PD1, 7 PD2, 8 and 9 RHS), so
both pairs join on the inner side: PD1_COMP by two vias in the body and B.Cu between, PD2_COMP
by F.Cu through the body west of them. U11.4 to U11.9 keep their outer ends, and R12's
RHS_STIM_OUT keeps two via sites east of pin 5 and of pins 8/9 (R12_SITES, held clear).

THE USB PAIR (usb(), hand-drawn): round U66's north end on F.Cu, 0.2 mm tracks 0.4 mm apart,
so that the pins' order flips (DM north at J18, south at U66) without a crossing.

THE ENGINE (route(ctx), LEGS) finishes the comparator outputs from their stage-7 copper, the
frame hysteresis nodes, the frame connector legs and I2C. x = 170 is walled (stage 7's
walls()); no via goes in stage 9's NO_VIA areas; R13's rail and bypass sites at the mux bank
(stage 9's rail_sites(), cap_sites(), each mux's pin-27 stub) and R12_SITES are kept clear.
Then ACC_TRIG's via in J7.22's ring (the engine's, 0.27 mm from the pad's hole, under
JLCPCB's pad hole-to-hole 0.45 mm) is taken out (pad_vias.py, fab fix round 1, 2026-12-05),
and the escape probe of stages 4 to 9 runs.

COMPLETE: the 19 nets above. Partial: AGND (U55's two pins). DUE: N-9 (the R11 row).
"""
from __future__ import annotations

import math
import time

STAGE = 10
NAME = "comparators"
DUE = ["N-9"]

F, B = "F.Cu", "B.Cu"
W, W_AN = 0.2, 0.25
VIA = {"size": 0.6, "drill": 0.3}


def _r(v):
    return round(v + 0.0, 4)


def _t(net, *pts, layer=F, width=W):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


# ---- U55's fan-out (S-5) ---------------------------------------------------------------------
# MSOP-10: east column pads (centre x 189.6, x 188.85 to 190.35, 0.35 mm tall, 0.5 mm pitch),
# pin 10 at y 47.0 to pin 6 at 49.0. The courtyard is the body (x 185.755 to 189.245, y 46.255
# to 49.745) and the pad rows (x 184.405 to 190.595, y 46.575 to 49.425).
U55_X = 189.6
NECK_W = {"A_MISC1_COMP_THR": 0.2, "PD1_COMP_THR": 0.2, "ACC_TRIG_THR": 0.15,
          "PD2_COMP_THR": 0.15}
NECK_Y, STUB_Y = 49.6, 49.7       # a south-face neck ends at NECK_Y; its 0.25 mm stub at STUB_Y
VA, VB = (188.2, 48.13), (188.2, 49.0)      # pins 8 and 7's vias in the body
U55_AGND_VIA = (186.75, 47.75)
U55_COURTYARD = [(189.245, 46.255), (189.245, 46.575), (190.595, 46.575), (190.595, 49.425),
                 (189.245, 49.425), (189.245, 49.745), (185.755, 49.745), (185.755, 49.425),
                 (184.405, 49.425), (184.405, 46.575), (185.755, 46.575), (185.755, 46.255)]


def fanout() -> list[dict]:
    """U55's threshold outputs and AGND pins, inside its courtyard. The verticals of pins 9 and
    6 are at x 187.5 and 189.0; the column of vias for pins 8 and 7 lies between (x 188.2),
    0.2 mm or more from both and from the pads (N-16). Pin 7's neck threads between pin 8's via
    and pin 6's pad (0.2 mm each side at 0.15 mm wide)."""
    n = NECK_W
    return [
        _t("A_MISC1_COMP_THR", (U55_X, 47.5), (187.5, 47.5), (187.5, NECK_Y),
           width=n["A_MISC1_COMP_THR"]),
        _t("A_MISC1_COMP_THR", (187.5, NECK_Y), (187.5, STUB_Y), width=W_AN),
        _t("PD1_COMP_THR", (U55_X, 49.0), (189.0, 49.0), (189.0, NECK_Y),
           width=n["PD1_COMP_THR"]),
        _t("PD1_COMP_THR", (189.0, NECK_Y), (189.0, STUB_Y), width=W_AN),
        _t("ACC_TRIG_THR", (U55_X, 48.0), (188.85, 48.0), VA, width=n["ACC_TRIG_THR"]),
        _v("ACC_TRIG_THR", *VA),
        _t("PD2_COMP_THR", (U55_X, 48.5), (188.85, 48.5), (188.6, 48.546), VB,
           width=n["PD2_COMP_THR"]),
        _v("PD2_COMP_THR", *VB),
        _t("AGND", (U55_X, 47.0), (186.75, 47.0), U55_AGND_VIA, (186.75, 48.5), (185.4, 48.5)),
        _v("AGND", *U55_AGND_VIA),
    ]


# ---- the comparator field --------------------------------------------------------------------
U54_E, U54_W = 180.475, 175.525                       # U54's pad columns (SOIC-14)
PIN = {k: _r(48.19 + 1.27 * (k - 1)) for k in range(1, 8)}
PIN.update({15 - k: PIN[k] for k in range(1, 8)})     # 14..8 opposite 1..7
# The corridor's three ANALOG tracks (0.25 mm), on diagonals x + y = c: A_MISC1_COMP_FB at
# C_FB, 0.2 mm off ACC_TRIG's corner (185.3, 53.75); A_MISC1_COMP_THR and PD1_COMP_THR each
# from (c0) to (c1), 0.2 mm off the one before and PD1_COMP_THR 0.2 mm off A_MISC1's via (188.8,
# 53.0) and diagonal (x + y = 241.8). Three 0.25 mm tracks need 1.95 mm there and have
# 1.9445 mm on one straight line, so the two threshold diagonals lean 0.01 to 0.08 mm across
# the corridor: least gap 0.2005 mm (task R11's report, fab look).
C_FB = 239.652
C_M = (240.287, 240.296)
C_P = (240.9, 240.98)
Y_FB, Y_M, Y_P = 54.565, 55.21, 55.9      # their runs west along the strip under R117/R118
SV, LV = (182.4, 56.0), (174.15, 57.4)      # PD1_COMP_THR's vias: by R190.2, at the slot
PV = (177.2, PIN[6])                        # PD2_COMP_THR's via, beside U54.6
AV = (182.0, 46.0)                          # ACC_TRIG_THR's via, north-east of R112
FV, RV = (177.3, PIN[5]), (176.175, 56.65)  # PD1_COMP_FB's vias: beside U54.5, above R111.2


def field() -> list[dict]:
    out = fanout()
    # ACC_TRIG_FB (K-26): U54.11 -> R117.2 -> R118.2
    out.append(_t("ACC_TRIG_FB", (U54_E, PIN[11]), (182.675, 52.0), (182.675, 53.75)))
    # A_MISC1_COMP_FB (K-26): U54.9 along the corridor's north-west side to R120.2; and from
    # its inner end down U54's body and east along the passage under U54.8 to R190.2
    y9 = PIN[9]
    out.append(_t("A_MISC1_COMP_FB", (U54_E, Y_FB), (C_FB - Y_FB, Y_FB), (186.5, C_FB - 186.5),
                  (186.5, 52.325), width=W_AN))
    out.append(_t("A_MISC1_COMP_FB", (U54_E, y9), (179.15, y9), (179.15, 56.75), (182.6, 56.75),
                  (183.175, 57.0), width=W_AN))
    # A_MISC1_COMP_THR: the corridor, the strip, U54.8
    out.append(_t("A_MISC1_COMP_THR", (187.5, STUB_Y), (187.5, C_M[0] - 187.5),
                  (C_M[1] - Y_M, Y_M), (182.0, Y_M), (181.4, 55.81), (U54_E, PIN[8]), width=W_AN))
    # PD1_COMP_THR: the corridor, the strip (the southmost), a via, B.Cu west, a via, the slot
    out.append(_t("PD1_COMP_THR", (189.0, STUB_Y), (189.0, C_P[0] - 189.0), (C_P[1] - Y_P, Y_P),
                  (182.55, Y_P), SV, width=W_AN))
    out.append(_v("PD1_COMP_THR", *SV))
    out.append(_t("PD1_COMP_THR", SV, (181.0, 57.4), LV, layer=B, width=W_AN))
    out.append(_v("PD1_COMP_THR", *LV))
    out.append(_t("PD1_COMP_THR", LV, (174.15, PIN[4]), (U54_W, PIN[4]), width=W_AN))
    # PD2_COMP_THR: B.Cu from its body via west, north, west over the SCL via (183.2, 47.5),
    # down the channel and south-west under U54, to its via beside U54.6
    out.append(_t("PD2_COMP_THR", VB, (185.7, VB[1]), (185.7, 46.85), (182.45, 46.85),
                  (182.75, 48.9), (182.75, 51.5), (179.5, PIN[6]), PV, layer=B, width=W_AN))
    out.append(_v("PD2_COMP_THR", *PV))
    out.append(_t("PD2_COMP_THR", PV, (U54_W, PIN[6]), width=W_AN))
    # ACC_TRIG_THR: B.Cu from its body via north and west, to its via; F.Cu under R112.2 and
    # down the east lane of U54's body
    out.append(_t("ACC_TRIG_THR", VA, (188.2, 46.25), (182.25, 46.25), AV, layer=B, width=W_AN))
    out.append(_v("ACC_TRIG_THR", *AV))
    out.append(_t("ACC_TRIG_THR", AV, (182.0, 47.0), (181.5, 47.5), (179.0, 47.5),
                  (179.0, PIN[10]), (U54_E, PIN[10]), width=W_AN))
    # PD1_COMP_FB (K-26): R112.2 down the west lane to U54.5; R111.2 by a via pair
    out.append(_t("PD1_COMP_FB", (180.5, 46.325), (178.05, 46.325), (178.05, PIN[5]),
                  (U54_W, PIN[5])))
    out.append(_v("PD1_COMP_FB", *FV))
    out.append(_t("PD1_COMP_FB", FV, (176.3, 54.27), (176.3, 56.3), RV, layer=B))
    out.append(_v("PD1_COMP_FB", *RV))
    out.append(_t("PD1_COMP_FB", RV, (176.175, 57.75)))
    # PD2_COMP_FB (K-26): R115.2 round the north of R112, under R112.2, down the middle lane
    # to U54.7 and on to R114.2
    out.append(_t("PD2_COMP_FB", (176.825, 45.0), (176.825, 43.7), (181.3, 43.7), (181.3, 47.05),
                  (178.5, 47.05), (178.5, 56.5), (178.9, 57.3), (179.925, 57.75)))
    out.append(_t("PD2_COMP_FB", (178.5, PIN[7]), (U54_W, PIN[7])))
    return out


# ---- U11's inputs ----------------------------------------------------------------------------
P1A, P1B = (85.6, 159.275), (85.6, 156.675)       # PD1_COMP's vias in U11's body
R12_SITES = [(88.3, 157.325), (88.25, 154.9)]     # RHS_STIM_OUT's via sites (R12), kept clear


def u11() -> list[dict]:
    return [_t("PD1_COMP", (86.9, 159.275), P1A), _v("PD1_COMP", *P1A),
            _t("PD1_COMP", P1A, P1B, layer=B), _v("PD1_COMP", *P1B),
            _t("PD1_COMP", P1B, (86.9, 156.675)),
            _t("PD2_COMP", (86.9, 158.625), (84.9, 158.625), (84.9, 156.025), (86.9, 156.025))]


# ---- the USB pair (N-9) ----------------------------------------------------------------------
# J18 (DM pin 2 at y 106.04, DP pin 3 at 108.58, x 158) to U66 (DP pin 13 at 106.46, DM pin 12
# at 107.73, east column x 166.975). The corners are chamfered, DM's end runs beside DP's to
# pin 13's level, and DP's approach from J18 is an L sized so the two lengths are within
# 0.41 mm (N-9 reading: 1.0), with DP 85.5 % and DM 92 % coupled (reading: 80 %). The east
# run (USB_XE) keeps DM's copper 0.59 mm inside the In1.Cu DGND fill, which ends at x 169.49
# where the AGND/DGND gap begins (R11 fix round 1).
USB_G = 0.4                                   # centre to centre: a 0.2 mm edge gap
USB_XW, USB_YN, USB_XE = 159.6, 102.85, 168.8  # DM's west run (x), north run (y), east run (x)
USB_YJ, USB_XA, USB_C = 106.5, 159.5, 0.4      # DM's turn north, DP's run east, the chamfer


USB_IN_J18 = 0.55     # each track starts this far from its J18 pad's centre, inside it (r 0.85)
USB_END_X = 167.7     # and ends inside its U66 pad (x 166.0 to 167.95), 0.25 mm from the outer end


def _from_pad(pts, r):
    """pts, starting where its first segment is r from pts[0], inside the pad: the copper
    under the pad is the pad's, and only the trace beyond it counts toward N-9."""
    (ax, ay), (bx, by) = pts[0], pts[1]
    d = math.hypot(bx - ax, by - ay)
    return [(ax + (bx - ax) * r / d, ay + (by - ay) * r / d)] + list(pts[1:])


def usb() -> list[dict]:
    G, XW, YN, XE, C = USB_G, USB_XW, USB_YN, USB_XE, USB_C
    c2 = C - G * (2 - math.sqrt(2))           # DP's chamfers keep the diagonals G apart
    xv = XW + G
    dm = [(158.0, 106.04), (158.0 + (USB_YJ - 106.04), USB_YJ), (XW, USB_YJ), (XW, YN + C),
          (XW + C, YN), (XE - C, YN), (XE, YN + C), (XE, 106.86), (168.25, 106.86),
          (167.75, 107.46), (USB_END_X, 107.46)]
    dp = [(158.0, 108.58), (USB_XA, 108.58), (xv, 108.58 - (xv - USB_XA)), (xv, YN + G + c2),
          (xv + c2, YN + G), (XE - G - c2, YN + G), (XE - G, YN + G + c2), (XE - G, 106.46),
          (USB_END_X, 106.46)]
    return [_t("USB_DM_PI", *_from_pad(dm, USB_IN_J18)),
            _t("USB_DP_PI", *_from_pad(dp, USB_IN_J18))]


def fixed() -> list[dict]:
    return field() + u11() + usb()


def zones() -> list[dict]:
    return []


# ---- the engine ------------------------------------------------------------------------------
# (net, from, to): "cu" is the net's copper so far; "box:x0,y0,x1,y1" its copper inside that
# rectangle; otherwise a pad. The comparator outputs start from their stage-7 copper north-east
# of the strip (TRUNK), so that each joins U73 first and U11's inner-side joins after.
TRUNK = "box:100,40,200,110"
U73_SIDE, U11_SIDE = "box:89,150,100,162", "box:84,154,88,160"
LEGS = [
    ("PD1_COMP", "cu", "J7.38"),
    ("ACC_TRIG", TRUNK, "U11.4"), ("ACC_TRIG", "cu", "R119.2"),
    ("PD2_COMP", TRUNK, "U73.3"), ("PD2_COMP", U73_SIDE, U11_SIDE), ("PD2_COMP", "cu", "R116.2"),
    ("PD1_COMP", TRUNK, "U73.2"), ("PD1_COMP", U73_SIDE, U11_SIDE), ("PD1_COMP", "cu", "R113.2"),
    ("CAM_FRAME_EYE_FB", "U76.5", "R213.2"), ("CAM_FRAME_EYE_FB", "cu", "R214.2"),
    ("CAM_FRAME_BEH_FB", "U76.7", "R219.2"), ("CAM_FRAME_BEH_FB", "cu", "R218.2"),
    ("CAM_FRAME_EYE_BNC", "J17.3", "R211.1"), ("CAM_FRAME_BEH_BNC", "J6.3", "R216.1"),
    ("I2C_SCL", "cu", "R188.2"), ("I2C_SCL", "cu", "U67.12"), ("I2C_SCL", "cu", "U68.12"),
    ("I2C_SDA", "cu", "R189.2"), ("I2C_SDA", "cu", "U67.13"), ("I2C_SDA", "cu", "U68.13"),
]
COMPLETE = sorted(["PD1_COMP", "PD2_COMP", "ACC_TRIG", "PD1_COMP_THR", "PD2_COMP_THR",
                   "ACC_TRIG_THR", "A_MISC1_COMP_THR", "PD1_COMP_FB", "PD2_COMP_FB",
                   "ACC_TRIG_FB", "A_MISC1_COMP_FB", "CAM_FRAME_EYE_FB", "CAM_FRAME_BEH_FB",
                   "CAM_FRAME_EYE_BNC", "CAM_FRAME_BEH_BNC", "I2C_SCL", "I2C_SDA",
                   "USB_DP_PI", "USB_DM_PI"])
NETS = COMPLETE + ["AGND"]


def nets(board_nets):
    return [n for n in board_nets if n in NETS]


def layers(net):
    return (F, B)


def order(nets):
    return []


def site_keep():
    """R13's reserved sites at the mux bank (stage 9) and R12's at U11, as areas no copper of
    this stage enters: each site's tracks and via grown by 0.2 mm plus a margin."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages import s09_analog_distribution as s9
    out = []

    def seg(a, b, h, lays):
        out.append(rect_area(min(a[0], b[0]) - h, min(a[1], b[1]) - h,
                             max(a[0], b[0]) + h, max(a[1], b[1]) + h, lays))
    for net, w, pts, via in s9.rail_sites().values():
        for a, b in zip(pts, pts[1:]):
            seg(a, b, w / 2 + 0.25, (F,))
        seg(via, via, 0.55, (F, B))
    for parts in s9.cap_sites().values():
        for f in parts:
            if "track" in f:
                t = f["track"]
                for a, b in zip(t["pts"], t["pts"][1:]):
                    seg(a, b, t["width"] / 2 + 0.25, (t["layer"],))
            else:
                seg(f["via"]["at"], f["via"]["at"], 0.55, (F, B))
    for x, y in R12_SITES:              # a via's radius, 0.2 mm, half a 0.2 mm track, margin
        seg((x, y), (x, y), 0.62, (F, B))
    return out


# Later stages' pads that this stage's legs walled in development (the escape probe): their
# ways out are found on the board before the legs and reserved (stage 9's protect_ways): the
# rail pins of U68 (+3V3 pin 9, DGND pin 10) beside I2C's drops, U11.1 (DGND) and U73.20
# (+5V) beside the comparator outputs under U11 and U73, and U76.3 (+12V), U76.9 and U76.12
# (AGND) beside the frame inputs' hysteresis nodes (all R13's).
PROTECT = ["U11.1", "U68.9", "U68.10", "U73.20", "U76.3", "U76.9", "U76.12"]
# Those ways as the search finds them when this stage routes (R11 fix round 1), {pad: (net,
# width, F.Cu stub from the pad, via site)}: held free of every other net's copper by
# test_stage_10_protect_ways_stay_free at every later stage, and route() refuses a board on
# which the search finds another. U76.9 (AGND, an unused comparator input) has no other way
# out: U76.8 and U76.10 carry stage 7's CAM_FRAME_THR inward, R219 and CAM_FRAME_BEH close the
# east, so its slot to (182.0, 68.45) is the one.
PROTECT_WAYS = {
    "U11.1": ("DGND", 0.2, [(86.25, 160.05), (85.8, 160.5)], (85.8, 160.5)),
    "U68.9": ("+3V3", 0.4, [(158.3, 148.0), (158.9, 148.0)], (158.9, 148.0)),
    "U68.10": ("DGND", 0.2, [(158.3, 149.0), (158.9, 149.0)], (158.9, 149.0)),
    "U73.20": ("+5V", 0.4, [(89.45, 160.05), (89.0, 160.5)], (89.0, 160.5)),
    "U76.3": ("+12V", 0.4, [(174.65, 64.9), (174.2, 65.35)], (174.2, 65.35)),
    "U76.9": ("AGND", 0.2, [(181.35, 68.45), (182.0, 68.45)], (182.0, 68.45)),
    "U76.12": ("AGND", 0.2, [(179.85, 64.5), (179.05, 63.7), (179.05, 63.0)], (179.05, 63.0)),
}


def route(ctx) -> None:
    from hardware.gen.route.search import Copper, route_connection
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    say = print
    P = {p.key: p for p in ctx.grid.pads}
    t0 = time.time()
    avoid = s7.walls() + site_keep() + protect_ways(ctx)
    via_avoid = s9.no_via()

    def term(key, net):
        if key == "cu":
            return Copper(net, layers=(F, B))
        if key.startswith("box:"):
            return Copper(net, layers=(F, B), clip=tuple(float(v) for v in key[4:].split(",")))
        return P[key]

    for net, a, b in LEGS:
        t = time.time()
        path = route_connection(ctx.grid, net, [term(a, net)], [term(b, net)], (F, B),
                                avoid=avoid, via_avoid=via_avoid)
        say(f"  {net} {a}-{b}: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s", flush=True)
        if path is None:
            ctx.failed.setdefault(net, []).append(f"{a}-{b}")
            continue
        ctx.result.add_path(path)
        ctx.grid.add_copper(ctx.result)
    say(f"stage 10: {time.time() - t0:.0f} s, {len(ctx.failed)} nets failed", flush=True)
    # a via the engine put in its own plated pad's ring (ACC_TRIG's at J7.22) goes: JLCPCB's
    # pad hole-to-hole 0.45 mm (pad_vias.py, fab fix round 1)
    from hardware.gen.route.stages.pad_vias import drop_pad_vias
    drop_pad_vias(ctx, say)
    # the escape probe (stages 4 to 9's): no later stage's pad walled off
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe() + [k for k in probe_near(ctx, line) if k not in PRE_STUCK]
    say(f"escape probe: {len(stuck)} pads walled off {stuck}", flush=True)
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]


def protect_ways(ctx):
    """PROTECT's pads' ways out (an F.Cu stub of at most WAY_MAX mm to a via site; the shared
    escape.way), found on the board as this stage starts and reserved: [Area]. Each must be
    PROTECT_WAYS's, which the later stages' test holds; another is a failure (protect-*)."""
    from hardware.gen.route.stages.escape import way, ways
    from hardware.gen.route.stages.s09_analog_distribution import no_via
    P = {p.key: p for p in ctx.grid.pads}
    for key in PROTECT:
        path = way(ctx.grid, P[key], WAY_MAX, via_avoid=no_via())
        got = None if path is None else (
            [(_r(q[0]), _r(q[1])) for t in path.tracks() for q in t["pts"]],
            (_r(path.cells[-1][1]), _r(path.cells[-1][2])))
        net, w, pts, via = PROTECT_WAYS[key]
        if got != ([tuple(q) for q in pts], tuple(via)):
            ctx.failed[f"protect-{key}"] = [f"way {got} is not PROTECT_WAYS's"]
    return ways(ctx, PROTECT, WAY_MAX, via_avoid=no_via(), failed=ctx.failed)


WAY_MAX = 5.0
PROBE_NEAR = 3.0
PROBE_TRACK = 5.0
# Pads walled before this stage's copper, excused from its probe: none (the stage-9 board's
# pads round this stage all reach a via site; task R11's report).
PRE_STUCK = frozenset()


def probe_near(ctx, line) -> list[str]:
    """Stage 9's probe_near (the shared escape.probe_near), for this stage: every later-stage
    SMD pad round this stage's copper still reaches a via site; the mux bank's rail pins and
    caps are stage 9's sites."""
    from hardware.gen.route.stages.escape import probe_near as shared
    from hardware.gen.route.stages.s09_analog_distribution import BANK_CAPS, MUX
    return shared(ctx, line, COMPLETE, skip_refs=frozenset(MUX + BANK_CAPS),
                  skip_keys=PRE_STUCK, near=PROBE_NEAR, track=PROBE_TRACK)
