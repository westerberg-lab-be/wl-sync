"""Stage 7 (task R8): the split crossings, routing-brief §3 step 7.

Every net G-11 allows across the AGND/DGND split at x = 170 crosses it once, in one
corridor beside NT1 (G-10; the judge's accepted reading: every crossing on x = 170 between
y 50 and 165, no gap over 5 mm). That is G-11's 46 nets and the two rails it names, +12V to
U2 (P-3) and +3V3 to U55 (G-12): 48, the judge's G11_NETS. P5_RAW and FAN_12V_RAW cross at
y 85.08 and 81.3 (stage 3). Then the 16 traces into the Intan INA105s across y = 165:
each MUX_OUTn beside its own AGND sense trace (B-17, B-18). Board frame, mm, y down; every
via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm of an SMD pad (N-16).

THE CROSSINGS, north to south (GATES; the corridor spans y 57.0 to 150.55, widest gap
4.6 mm):
- North of the inlet, y 57 to 77: A_MISC1_COMP, PD1_COMP, PD1_COMP_PFI_BUF,
  CAM_FRAME_EYE_CLAMP, +3V3, CAM_FRAME_BEH_CLAMP, all F.Cu.
- Between the inlet and the bus, beside NT1, y 88.8 to 110.8: PD2_COMP, ACC_TRIG,
  CAM_FRAME_BEH, CAM_FRAME_EYE, CAM_FRAME_THR, I2C_SCL, I2C_SDA, all B.Cu (the star's
  F.Cu fills x 160-173 there), the nets whose DGND loads lie at that depth (J7's east
  end, R209/R210, U66).
- The bus, y 114.5 to 147.27 (bus()), and +12V at 150.55 (feed12()).

ALL HAND-PLANNED (fixed()), because every one of them is a choice of order:
- bus(): the 32 mux address lines, one bundle (K-31). U67 and U68 (SOIC-28) carry them on
  both columns, the west columns facing away from the bank, and U67's lines (MUX1-4) go to
  the bank's west half while U68's (MUX5-8) go to its east half, so the two groups must
  pass each other. F.Cu runs north-south and B.Cu east-west on the AGND side; each line
  ends on F.Cu in its pin from the north (A0/A1 down the 1.0 mm gap west of the mux, A2/A3
  down the gap between its bypass capacitors), clear of the analog inputs below. MUX1/MUX2
  (U67's east column) are F.Cu only; the other 24 take a via at each end: 48 in all.
- pairs(): B-18, each MUX_OUTn and its AGND sense trace cross y = 165 vertically, 1.27 mm
  apart with nothing between; the sense via into the AGND plane sits under the mux,
  3.4 mm from its centre, where the two lengths are equal (7.72 mm each).
- field(): the comparator field's side of the other crossings. U54, U76 and U55 sit
  4.5 mm east of the split behind their bypasses; the nets crossing beside NT1 leave them
  by vias in the packages' bodies (U55's by vias at its pins' ends) and run south on B.Cu in
  five lanes beside the split (x 170.45-172.05, west of J1's pins) and two east of the
  comparators (x 183.2, 184.0); the nets crossing north of the inlet cross the lanes on
  F.Cu. In each group the lane nearest the split turns first, so no two cross. U54.11 and
  U54.12 keep their outer ends (ACC_TRIG_FB to R117.2, AGND to a via at (182.0, 50.73)).
  The field is left so that U55's four threshold outputs still reach U54 on F.Cu (R8 fix
  round 1, I-1): +3V3 reaches U55.1 round the outside of U55's east column, not through its
  body, and A_MISC1_COMP passes under U54 on B.Cu, not through its body round U54.4.
- feed12(): +12V from its own plane via south of the -12V strip, B.Cu into U2.3's barrel.

THE ENGINE (route(ctx), LEGS) only finishes nets the plan has taken across: each from its
copper on the DGND side to its loads, with x = 170 walled (so nothing crosses twice) and
y = 165 walled east of the split (B-17), and the two AGND pull-up joins of the frame inputs
(R214, R219). Three zones keep F.Cu free where R11's and R12's nets must cross (R8 fix
round 1, I-2): the frame clamps cross the band between J7 and U5-U7 on B.Cu ("band"), and
so do PD1_COMP and PD1_COMP_PFI_BUF on their way to U14 ("u14"); the nets crossing beside
NT1 reach J7 and the resistors south of it on B.Cu ("j7"). Then the escape probe of stages
4 and 6: every SMD pad within 3 mm of this stage's copper that no copper touches still
reaches a via site by a 5 mm F.Cu stub.

COMPLETE: the bus, the eight MUX_OUTn, A_MISC1_COMP, PD1_COMP_PFI_BUF, the three frame
inputs and their two clamp nets (47). Partial: PD1_COMP, PD2_COMP, ACC_TRIG (to U14.3,
J7.40, J7.22: U11, U73 and their resistors are R11's, K-24), I2C_SCL, I2C_SDA (to U66:
R188, R189, U67, U68 are R11's, K-29), and the plane nets AGND, +3V3, +12V.
DUE: G-10 (whole), B-16, B-18 (the R8 row).
"""
from __future__ import annotations

import math
import time

STAGE = 7
NAME = "split-crossings"
DUE = ["G-10", "B-16", "B-18"]

F, B = "F.Cu", "B.Cu"
W = 0.2                 # Default class: the mux address lines
W_AN = 0.25             # ANALOG (MUX_OUTn), and its AGND sense trace beside it (B-18)
W_RAIL = 0.4            # RAIL_BRANCH (N-6): the +12V feed to U2
VIA = {"size": 0.6, "drill": 0.3}
SPLIT_X = 170.0


def _r(v):
    return round(v, 4)


def _t(net, *pts, layer=F, width=W):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(p[0]), _r(p[1])] for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


# ---- the mux bank, as placed (board frame, mm) ---------------------------------------------
MUX_XW = [172.1375 + 8.2 * k for k in range(8)]     # U38, U40, ... U52: pins 15-28
MUX_DX = 5.725                                       # to the east column, pins 1-14
PAD_HALF = 0.7375                                    # TSSOP-28 pad half-length (x)
MUX_PIN_Y = {14: 153.275, 15: 153.275, 16: 153.925, 17: 154.575}
INA_DX3, INA_DX2 = 2.2275, 3.4975                    # INA105 pins 3 and 2 from the mux's xw
INA_Y = 168.525
OUT_Y = 161.725                                      # mux pin 28 (MUX_OUTn)
U67_PIN1 = 117.745                                   # U67 pin 1 / pin 28; U68 is 20 mm south
PITCH = 1.27
U_XW, U_XE = 157.35, 166.65                          # U67/U68 pin columns
VIA_W, VIA_E = 155.75, 168.6                         # their outer-end via columns


def u_pin_y(u: int, pin: int) -> float:
    """y of U67 (u=0) or U68 (u=1) pin 1-28 (SOIC-28: 1-14 west, top down; 15-28 east,
    bottom up)."""
    k = pin - 1 if pin <= 14 else 28 - pin
    return U67_PIN1 + 20.0 * u + PITCH * k


def drop_x(m: int, a: int) -> float:
    """The x of the F.Cu drop into mux m's address pin A<a>: A0 and A1 down the 1.0 mm gap
    west of the west column (A1 0.2 mm from the pads, A0 0.4 mm west of it), A2 down the cap
    gap to pin 15's inner end, A3 down it to pin 14's inner end."""
    xw = MUX_XW[m]
    return {0: xw - PAD_HALF - 0.7, 1: xw - PAD_HALF - 0.3,
            2: xw + PAD_HALF + 0.425, 3: xw + MUX_DX - PAD_HALF - 0.425}[a]


def tail(m: int, a: int):
    """The drop's last two points: down to the pin's row, then into the pad (A0, A1 from the
    outer end; A2, A3 from the inner end)."""
    xw = MUX_XW[m]
    x = drop_x(m, a)
    y = MUX_PIN_Y[{0: 17, 1: 16, 2: 15, 3: 14}[a]]
    end = {0: xw - 0.45, 1: xw - 0.45, 2: xw + 0.45, 3: xw + MUX_DX - 0.45}[a]
    return [(x, y), (end, y)]


# The address lines: (net, mux index, A-bit, source chip u, source pin)
def address_lines():
    out = []
    for m in range(8):
        u = 0 if m < 4 else 1
        for a in range(4):
            if m in (0, 1, 4, 5):          # east column: MUX1/2 on U67, MUX5/6 on U68
                pin = {0: 21, 1: 25, 4: 21, 5: 25}[m] + a
            else:                          # west column: MUX3/4 on U67, MUX7/8 on U68
                pin = {2: 1, 3: 5, 6: 1, 7: 5}[m] + a
            out.append((f"MUX{m + 1}_A{a}", m, a, u, pin))
    return out


JOG_X = {3: 169.18, 2: 168.78, 1: 168.38, 0: 167.98}      # MUX1's jog columns, by A-bit
JOG_Y = {3: 130.0, 2: 131.27, 1: 132.54, 0: 133.81}        # and its crossings of x = 170
OFFSET = 0.7            # a gap-pair via moved off its neighbour's drop
A3_JOG_X, A3_JOG_Y = 169.2, 114.5                          # MUX2_A3's jog north


def bus() -> list[dict]:
    """The 32 mux address lines (K-31: one bundle across the corridor, clear of the muxes'
    analog inputs). Each line ends on F.Cu, from the north, in its pin: A0/A1 from the
    outer end down the gap west of the mux, A2/A3 from the inner end down the gap between
    the bypass capacitors. On the AGND side F.Cu runs north-south (the drops) and B.Cu
    east-west (the rows), so the four groups pass each other:
    - MUX1, MUX2 (U67's east column): F.Cu only, nested L's, no via. MUX2 crosses at its
      pins' y; MUX1 jogs south beside U67's east column first and crosses at y 130-133.8,
      filling the corridor between U67's and U68's rows.
    - MUX3, MUX4 (U67's west column): a via at each pin's outer end, B.Cu east under U67
      at the pin's y, a via above the mux, an F.Cu drop.
    - MUX5, MUX6 (U68's east column): a via just east of the pin, then as MUX3/4.
    - MUX7, MUX8 (U68's west column): as MUX3/4, the B.Cu rows half a pitch south of the
      pins' y, between MUX5/6's vias and rows."""
    out = []
    for net, m, a, u, pin in address_lines():
        y = u_pin_y(u, pin)
        xd = drop_x(m, a)
        if m in (0, 1):                                   # F.Cu, U67 east column
            if m == 1 and a == 3:
                # MUX2_A3 jogs north beside U67's top pin and crosses at y 114.5, closing the
                # corridor between the last crossing north of the bus and the bus itself
                pts = [(U_XE, y), (A3_JOG_X, y), (A3_JOG_X, A3_JOG_Y), (xd, A3_JOG_Y)]
            elif m == 1:
                pts = [(U_XE, y), (xd, y)]
            else:
                pts = [(U_XE, y), (JOG_X[a], y), (JOG_X[a], JOG_Y[a]), (xd, JOG_Y[a])]
            out.append(_t(net, *pts, *tail(m, a)))
            continue
        east = m in (4, 5)
        if east:
            out.append(_t(net, (U_XE, y), (VIA_E, y)))
            out.append(_v(net, VIA_E, y))
            row = y
            b_pts = [(VIA_E, row)]
        else:
            out.append(_t(net, (U_XW, y), (VIA_W, y)))
            out.append(_v(net, VIA_W, y))
            row = y + (PITCH / 2 if m in (6, 7) else 0.0)
            b_pts = [(VIA_W, y)] + ([(VIA_W + PITCH / 2, row)] if row != y else [])
        # the via up: on the drop, except the gap pair's southern line, which goes 0.7 mm
        # off its neighbour's drop (a via 0.4 mm from a track would touch it)
        south_of_pair = (a == 0) if east else (a == 1)
        if south_of_pair:
            xv = xd - OFFSET if east else xd + OFFSET
            f_pts = [(xv, row), (xd, row + OFFSET)]
        else:
            xv = xd
            f_pts = [(xv, row)]
        out.append(_t(net, *b_pts, (xv, row), layer=B))
        out.append(_v(net, xv, row))
        out.append(_t(net, *f_pts, *tail(m, a)))
    return out


def pairs() -> list[dict]:
    """B-18: each MUX_OUTn from mux pin 28 to its INA105's pin 3, and beside it its own AGND
    sense trace from the INA105's pin 2 north to a via into the AGND plane under the mux,
    the via placed so that the two are the same length. Both cross y = 165 vertically,
    1.27 mm apart (the INA105's pin pitch), with nothing between (B-17, B-18)."""
    out = []
    for m in range(8):
        xw = MUX_XW[m]
        x3, x2 = xw + INA_DX3, xw + INA_DX2
        p1 = (xw, 162.2)
        p2 = (x3, p1[1] + (x3 - xw))                       # 45 degrees
        pts = [(xw, OUT_Y), p1, p2, (x3, INA_Y)]
        length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        out.append(_t(f"MUX_OUT{m + 1}", *pts, width=W_AN))
        yv = INA_Y - length
        out.append(_t("AGND", (x2, INA_Y), (x2, yv), width=W_AN))
        out.append(_v("AGND", x2, yv))
    return out


# P-3: U2's +12V feed, from its own via into the +12V plane (In2.Cu, x > 170.5) between
# MUX1's drops and below C86, south of the -12V strip (In2.Cu y 143-149.5), so the via
# narrows neither that strip nor the 5.5 mm of +12V west of it; on B.Cu across x = 170 at
# y 150.55, down beside U68's east column (x 169.5, clear of its power pins' outer ends)
# and into U2.3's barrel from the north-east (B-13-ALL: the track ends at the pad's
# centre). Stage 4's C9.1 -> U2.3 F.Cu track joins it there.
V12 = (172.2, 152.25)


def feed12() -> list[dict]:
    return [_v("+12V", *V12),
            _t("+12V", V12, (170.5, 150.55), (169.5, 150.55), (169.5, 155.5), (165.0, 160.0),
               (161.31, 160.0), (160.12, 161.19), layer=B, width=W_RAIL)]


# ---- the comparator field: the other crossings' AGND side, hand-planned --------------------
# U54 (LM339: PD2_COMP pin 1, PD1_COMP pin 2, ACC_TRIG pin 13, A_MISC1_COMP pin 14), U76
# (CAM_FRAME_BEH pin 1, CAM_FRAME_EYE pin 2, CAM_FRAME_THR pins 4, 6, 8, 10) and U55 (I2C_SCL
# pin 2, I2C_SDA pin 3, +3V3 pin 1) sit 4.5 mm east of the split with their bypasses between
# (C118, C159, C119, R213 at x 172.8-173.7) and their pull-ups round them. The nets that
# cross between the inlet and the bus (y 85 to 114.5, beside NT1) run south from them on
# B.Cu in five lanes beside the split (x 170.45-172.05, west of J1's pins) and two east of
# the comparators (x 183.2, 184.0); the nets that cross north of the inlet cross the lanes
# on F.Cu. In each group the lane nearest the split turns first, so no two cross.
# Every crossing here ends at x 169.4 on the DGND side; the engine takes it on.
END_X = 169.4
GATES = {                       # y of each crossing of x = 170 (fixed or the engine's)
    "A_MISC1_COMP": 57.0, "PD1_COMP": 61.4, "PD1_COMP_PFI_BUF": 65.8,
    "CAM_FRAME_EYE_CLAMP": 69.82, "+3V3": 72.4, "CAM_FRAME_BEH_CLAMP": 77.0,
    "PD2_COMP": 88.76, "ACC_TRIG": 92.44, "CAM_FRAME_BEH": 96.12, "CAM_FRAME_EYE": 99.8,
    "CAM_FRAME_THR": 103.48, "I2C_SCL": 107.16, "I2C_SDA": 110.84,
}
LANE = {"PD2_COMP": 170.45, "ACC_TRIG": 170.85, "CAM_FRAME_BEH": 171.25,
        "CAM_FRAME_EYE": 171.65, "CAM_FRAME_THR": 172.05,
        "I2C_SCL": 183.2, "I2C_SDA": 184.0}
PFI_VIA = (185.8, 60.6)
MISC1_VIA_E, MISC1_VIA_W = (182.0, 48.19), (171.6, 48.8)   # A_MISC1_COMP's B.Cu leg


def field() -> list[dict]:
    g = GATES
    out = []

    def lane(net, via, entry_y):
        """B.Cu from `via` west at entry_y to the net's lane, down it to its gate, and across
        x = 170 to END_X."""
        x = LANE[net]
        out.append(_v(net, *via))
        out.append(_t(net, via, (x, entry_y), (x, g[net]), (END_X, g[net]), layer=B))

    # PD2_COMP: U54.1 -> R115.1 straight north; a via 1.6 mm west of the link, clear of C118
    out.append(_t("PD2_COMP", (175.2, 45.0), (175.2, 48.19)))
    out.append(_t("PD2_COMP", (175.2, 46.9), (173.6, 46.9)))
    lane("PD2_COMP", (173.6, 46.9), 46.9)
    # ACC_TRIG: U54.13 east to a via beside it; R118.1 from the east, round the north of R117,
    # leaving U54.11's and U54.12's outer ends free (ACC_TRIG_FB straight east to R117.2, and
    # AGND's via site at (182.0, 50.73)): it passes between that site and the via at 50.06
    out.append(_t("ACC_TRIG", (180.475, 49.46), (182.0, 49.46), (182.6, 50.06),
                  (185.3, 50.06), (185.3, 53.75), (184.4, 53.75)))
    lane("ACC_TRIG", (182.0, 49.46), 49.46)
    # CAM_FRAME_BEH, CAM_FRAME_EYE: from pins 1 and 2 into U76's body, a via each
    for net, y in (("CAM_FRAME_BEH", 62.19), ("CAM_FRAME_EYE", 63.46)):
        out.append(_t(net, (175.525, y), (177.05, y)))
        lane(net, (177.05, y), y)
    # CAM_FRAME_THR: its four pins joined inside U76's body, a via between the columns
    out.append(_t("CAM_FRAME_THR", (175.525, 66.0), (177.05, 66.0), (177.05, 68.54),
                  (175.525, 68.54)))
    out.append(_t("CAM_FRAME_THR", (180.475, 67.27), (178.95, 67.27), (178.95, 69.81),
                  (180.475, 69.81)))
    out.append(_t("CAM_FRAME_THR", (177.05, 67.27), (178.95, 67.27)))
    out.append(_t("CAM_FRAME_THR", (178.0, 67.27), (178.0, 68.6)))
    lane("CAM_FRAME_THR", (178.0, 68.6), 68.6)
    # I2C_SCL, I2C_SDA: out of U55's pins along their centre lines (MSOP-10, 0.5 mm pitch) to
    # a via each, then B.Cu south east of the comparators and west under J1's south end
    out.append(_t("I2C_SCL", (185.4, 47.5), (183.2, 47.5)))
    out.append(_t("I2C_SDA", (185.4, 48.0), (184.45, 48.0), (184.0, 48.45)))
    for net, via in (("I2C_SCL", (183.2, 47.5)), ("I2C_SDA", (184.0, 48.45))):
        x = LANE[net]
        out.append(_v(net, *via))
        out.append(_t(net, via, (x, g[net]), (END_X, g[net]), layer=B))
    # The nets crossing north of the inlet, on F.Cu over the lanes:
    # PD1_COMP: U54.2 through the body to R112.1 (north) and out between pins 3 and 4 (west)
    out.append(_t("PD1_COMP", (175.525, 49.46), (177.6, 49.46), (177.6, 44.675),
                  (180.5, 44.675)))
    out.append(_t("PD1_COMP", (177.6, 49.46), (177.6, 51.365), (170.8, 51.365),
                  (170.8, g["PD1_COMP"]), (END_X, g["PD1_COMP"])))
    # A_MISC1_COMP (ANALOG, 0.25 mm): U54.14 east past U55 to R120.1, through its via
    out.append(_t("A_MISC1_COMP", (180.475, 48.19), (182.6, 48.19), (184.0, 49.59),
                  (186.1, 49.59), (186.5, 49.99), (186.5, 50.6), width=W_AN))
    # West on B.Cu under U54 (R8 fix round 1: through the body it walled U54.4, the threshold
    # input PD1_COMP_THR, off from U55.6), between PD2_COMP's and ACC_TRIG's rows, to a via
    # past the bypass column, then F.Cu over the lanes to the split
    out.append(_v("A_MISC1_COMP", *MISC1_VIA_E))
    out.append(_t("A_MISC1_COMP", MISC1_VIA_E, (181.4, 48.8), MISC1_VIA_W, layer=B,
                  width=W_AN))
    out.append(_v("A_MISC1_COMP", *MISC1_VIA_W))
    out.append(_t("A_MISC1_COMP", MISC1_VIA_W, (170.35, 48.8), (170.35, g["A_MISC1_COMP"]),
                  (END_X, g["A_MISC1_COMP"]), width=W_AN))
    # PD1_COMP_PFI_BUF: east along the lane between U54's and U76's resistor rows to a via,
    # then B.Cu under +3V3 (the engine takes it on to R223 at J2)
    out.append(_t("PD1_COMP_PFI_BUF", (END_X, g["PD1_COMP_PFI_BUF"]),
                  (171.25, g["PD1_COMP_PFI_BUF"]), (171.25, PFI_VIA[1]), PFI_VIA))
    out.append(_v("PD1_COMP_PFI_BUF", *PFI_VIA))
    # CAM_FRAME_EYE_CLAMP: R213.1 straight west; CAM_FRAME_BEH_CLAMP: R218.1 west, then south
    # between the split and FAN_12V_RAW's leg
    out.append(_t("CAM_FRAME_EYE_CLAMP", (173.25, 69.82), (END_X, 69.82)))
    out.append(_t("CAM_FRAME_BEH_CLAMP", (173.925, 73.0), (170.55, 73.0),
                  (170.55, g["CAM_FRAME_BEH_CLAMP"]), (END_X, g["CAM_FRAME_BEH_CLAMP"])))
    # +3V3 (RAIL_BRANCH, 0.4 mm) to U55: from its own via into the +3V3 plane, across at
    # y 72.4, east along the lane between R213 and R218, a diagonal north-east clear of R219,
    # north outside U55's east column (x 191.05), and west over the top of U55 into U55.1's
    # inner end; C120.1 straight down into U55.1. It stays out of U55's body and of the
    # field between U55 and U54, so U55's four threshold outputs keep their F.Cu way to
    # U54 (R8 fix round 1, I-1: the engine's route, found by the review, hand-copied here)
    out.append(_t("+3V3", V33, (169.3, 72.4), (170.4, 72.4), (170.7, 72.1), (181.35, 72.1),
                  (191.05, 62.4), (191.05, 46.95), (190.5, 46.4), (186.55, 46.4),
                  (186.05, 46.9), width=W_RAIL))
    out.append(_t("+3V3", (185.0, 45.275), (185.0, 46.9), width=W_RAIL))
    out.append(_v("+3V3", *V33))
    return out


V33 = (168.8, 72.9)     # +3V3's drop into its plane (In2.Cu, x 144-169.5 from y 72)


def fixed() -> list[dict]:
    return bus() + pairs() + feed12() + field()


def zones() -> list[dict]:
    return []


# The engine's legs, in order: (net, from, to). "cu" is the net's copper laid so far (on the
# DGND side, past the crossing, since x = 170 is walled for every leg); "cuB" its B.Cu only.
# The AGND-side pads of every net are joined; on the DGND side a net is taken to the pads
# this stage completes, or to its nearest load (partial: the rest is a later stage's).
# "band" (R8 fix round 1, I-2): the frame clamps cross the band between J7 (x 103-151) and
# U5-U7 (x 85-129, y 31-37), which R12's J7 event nets cross north to their buffers, on
# B.Cu only, so that those nets keep F.Cu free of them; F.Cu is kept out of x 82-154,
# y 10-93 (J3's protection field included), and out of y 10-26 west of it except at the
# two clusters (J17's at x 36-49, J6's at x 62-70). West of x 82, where no event net runs,
# the clamps may use F.Cu, and BEH_CLAMP, which leaves the corridor south of EYE_CLAMP and
# ends east of it, crosses it there.
def band():
    from hardware.gen.route.search import rect_area
    return [rect_area(*r, (F,)) for r in ((82.0, 10.0, 154.0, 93.0), (49.0, 10.0, 62.0, 26.0),
                                         (70.0, 10.0, 82.0, 26.0))]


# "u14" (R8 fix round 1): PD1_COMP and PD1_COMP_PFI_BUF cross the same band to U14 on B.Cu,
# F.Cu allowed only round U14 itself (x 134-146, y 78-89), so that the event nets from J7's
# east end north to U7 keep F.Cu free of them too.
def u14():
    from hardware.gen.route.search import rect_area
    rects = [(82.0, 10.0, 154.0, 78.0), (82.0, 78.0, 134.0, 93.0), (146.0, 78.0, 154.0, 93.0),
             (134.0, 89.0, 146.0, 93.0)]
    return [rect_area(*r, (F,)) for r in rects]


# "j7" (R8 fix round 1): the nets that cross beside NT1 reach J7's pins and the resistors
# south of it on B.Cu, F.Cu being kept out of x 103-156, y 90-106 except at their three
# SMD clusters (R220, R209/R210/C160, R215), so that F.Cu between and beside J7's rows stays
# free for R12's event nets north and for the comparator outputs' legs south to U11/U73.
def j7():
    from hardware.gen.route.search import rect_area
    rects = [(103.0, 90.0, 156.0, 99.0),
             (103.0, 99.0, 117.3, 106.0), (119.2, 99.0, 123.0, 106.0),
             (127.2, 99.0, 147.5, 106.0), (150.0, 99.0, 156.0, 106.0),
             (117.3, 102.5, 119.2, 106.0), (123.0, 103.8, 127.2, 106.0),
             (147.5, 102.5, 150.0, 106.0)]
    return [rect_area(*r, (F,)) for r in rects]


LEGS = [
    # the AGND-side joins the plan above leaves: pull-ups and the frame inputs' resistors
    ("CAM_FRAME_BEH", "cu", "R219.1"), ("CAM_FRAME_EYE", "cu", "R214.1"),
    # the DGND side, inlet to bus
    ("PD2_COMP", "cu", "J7.40"), ("ACC_TRIG", "cu", "J7.22", "j7"),
    ("CAM_FRAME_BEH", "cu", "J7.13", "j7"), ("CAM_FRAME_BEH", "cu", "R220.2", "j7"),
    ("CAM_FRAME_EYE", "cu", "J7.37", "j7"), ("CAM_FRAME_EYE", "cu", "R215.2", "j7"),
    ("CAM_FRAME_THR", "cu", "R210.1", "j7"), ("CAM_FRAME_THR", "cu", "C160.1", "j7"),
    ("CAM_FRAME_THR", "cu", "R209.2", "j7"),
    ("I2C_SCL", "cu", "U66.10"), ("I2C_SDA", "cu", "U66.9"),
    # north of the inlet
    ("A_MISC1_COMP", "cu", "R121.2"),
    # the frame clamps: each to a waypoint on B.Cu beside the camera syncs' lanes (y 57.0
    # and 58.2, just north of CAM_SYNC_BEH4's at 60), then on its diagonal to its cluster,
    # parallel to the camera syncs' (BEH_CLAMP's turns first, north of EYE_CLAMP's)
    ("CAM_FRAME_BEH_CLAMP", "cu", "wp:100.4,57.0", "band"),
    ("CAM_FRAME_BEH_CLAMP", "near:100.4,57.0", "D46.3", "band"),
    ("CAM_FRAME_BEH_CLAMP", "cu", "R216.2", "band"),
    ("CAM_FRAME_BEH_CLAMP", "cu", "R217.2", "band"),
    ("CAM_FRAME_EYE_CLAMP", "cu", "wp:84.8,58.2", "band"),
    ("CAM_FRAME_EYE_CLAMP", "near:84.8,58.2", "D45.3", "band"),
    ("CAM_FRAME_EYE_CLAMP", "cu", "R211.2", "band"),
    ("CAM_FRAME_EYE_CLAMP", "cu", "R212.2", "band"),
    ("PD1_COMP", "cu", "U14.3", "u14"),
    ("PD1_COMP_PFI_BUF", "cuB", "R223.1"), ("PD1_COMP_PFI_BUF", "cu", "U14.17", "u14"),
]
# The nets this stage completes: the bus, the eight MUX_OUTn, and the nets above whose
# every pad is joined here. Partial (touched): PD1_COMP, PD2_COMP and ACC_TRIG (to U14.3,
# J7.40 and J7.22; U11, U73 and their resistors are R11's, K-24), I2C_SCL and I2C_SDA (to
# U66; R188, R189, U67 and U68 are R11's, K-29), and the plane nets AGND, +3V3 and +12V.
COMPLETE = sorted([f"MUX{m}_A{a}" for m in range(1, 9) for a in range(4)]
                  + [f"MUX_OUT{m}" for m in range(1, 9)]
                  + ["A_MISC1_COMP", "PD1_COMP_PFI_BUF", "CAM_FRAME_EYE_CLAMP",
                     "CAM_FRAME_BEH_CLAMP", "CAM_FRAME_EYE", "CAM_FRAME_BEH",
                     "CAM_FRAME_THR"])
NETS = sorted({(f.get("track") or f.get("via"))["net"] for f in fixed()})


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in NETS]


def layers(net: str) -> tuple[str, ...]:
    return (F, B)


def order(nets: list[str]) -> list[str]:
    return []


def walls():
    """What the engine may not cross: x = 170 on both outer layers from the back edge to
    y = 165 (every crossing is fixed above, G-10: once each), and y = 165 from x = 170 to
    238.5, the Intan island's AGND side (B-17: only the 16 traces of pairs() cross it)."""
    from hardware.gen.route.search import rect_area
    return [rect_area(SPLIT_X - 0.12, -1.0, SPLIT_X + 0.12, 165.2, (F, B)),
            rect_area(169.5, 164.85, 238.5, 165.15, (F, B))]


def route(ctx) -> None:
    from hardware.gen.route.search import Copper, rect_area, route_connection
    say = print
    P = {p.key: p for p in ctx.grid.pads}
    t0 = time.time()

    def term(key, net):
        if key == "cu":
            return Copper(net, layers=(F, B))
        if key.startswith(("wp:", "near:")):
            x, y = (float(v) for v in key.split(":")[1].split(","))
            if key.startswith("wp:"):                 # a waypoint: a cell on B.Cu
                return rect_area(x - 0.1, y - 0.1, x + 0.1, y + 0.1, (B,))
            return Copper(net, layers=(B,), clip=(x - 0.4, y - 0.4, x + 0.4, y + 0.4))
        if key == "cuB":
            return Copper(net, layers=(B,), clip=(PFI_VIA[0] - 0.5, PFI_VIA[1] - 0.5,
                                                  PFI_VIA[0] + 0.5, PFI_VIA[1] + 0.5))
        return P[key]

    for net, a, b, *opt in LEGS:
        t = time.time()
        avoid = (walls() + (band() if "band" in opt else []) + (j7() if "j7" in opt else [])
                         + (u14() if "u14" in opt else []))
        path = route_connection(ctx.grid, net, [term(a, net)], [term(b, net)], (F, B),
                                avoid=avoid)
        say(f"  {net} {a}-{b}: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s")
        if path is None:
            ctx.failed.setdefault(net, []).append(f"{a}-{b}")
            continue
        ctx.result.add_path(path)
        ctx.grid.add_copper(ctx.result)
    say(f"split crossings: {time.time() - t0:.0f} s, {len(ctx.failed)} nets failed")
    # the escape probe (stages 4 and 6's): no later stage walled off. Every straddler pad
    # left without copper, and every other SMD pad within 3 mm of this stage's copper that
    # no copper touches, must still reach a via site by an F.Cu stub of at most 5 mm.
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe()                    # leaves line.fences round every straddler
    stuck += [k for k in probe_near(ctx, line) if k not in PRE_STUCK]
    say(f"escape probe: {len(stuck)} pads walled off {stuck}")
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]


PROBE_NEAR = 3.0
PROBE_TRACK = 5.0
# Pads the probe finds walled off on the stage-6 board already, before any copper of this
# stage: U55's threshold outputs, pins 7 to 9, whose ANALOG nets (0.25 mm) cannot leave a
# 0.5 mm-pitch MSOP pad between its neighbours at 0.2 mm clearance (S-5's 0.15 mm inside
# U55 is R11's to use). Pin 6, at the column's end, still leaves.
PRE_STUCK = frozenset({"U55.7", "U55.8", "U55.9"})


def probe_near(ctx, line) -> list[str]:
    """Stage 6's probe_near, for this stage: SMD pads within PROBE_NEAR mm of this stage's
    copper, on nets of two or more pads that this stage does not complete, that no track end
    or via touches yet, each reaching a via site by an F.Cu stub of at most PROBE_TRACK
    mm."""
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    from hardware.gen.route.stages.s06_barcode import _inside, _seg_d
    res = ctx.result.as_dict()
    mine = [(t["pts"][k], t["pts"][k + 1]) for t in res["tracks"] +
            [f["track"] for f in res["fixed"] if "track" in f]
            for k in range(len(t["pts"]) - 1)]
    mine += [(v["at"], v["at"]) for v in res["vias"] + [f["via"] for f in res["fixed"]
                                                        if "via" in f]]
    ends = []
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            ends += [(t["net"], t["pts"][0]), (t["net"], t["pts"][-1])]
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            ends.append((v["net"], v["at"]))
    count = {}
    for p in ctx.grid.pads:
        count[p.net] = count.get(p.net, 0) + 1
    stuck, probed = [], []
    for p in sorted(ctx.grid.pads, key=lambda p: p.key):
        if not p.smd or not p.net or count[p.net] < 2 or p.net in COMPLETE or p.ref in LINES:
            continue
        x0, y0, x1, y1 = p.bbox
        half = max(x1 - x0, y1 - y0) / 2
        if min(_seg_d(p.at, a, b) for a, b in mine) > PROBE_NEAR + half:
            continue
        if any(n == p.net and _inside(q[0], q[1], list(p.polygon)) for n, q in ends):
            continue                                  # it has copper: it has left
        probed.append(p.key)
        path = route_connection(ctx.grid, p.net, [p], [ViaSite()], (F,), allow_via=False,
                                max_cost=PROBE_TRACK, avoid=line.fences)
        if path is None:
            stuck.append(p.key)
    print(f"probe near this stage's copper: {len(probed)} pads {probed}")
    return stuck
