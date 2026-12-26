"""Stage 10 (task R11; re-planned for rev B by task 10): comparators, thresholds, I2C and USB,
routing-brief §3 step 10 (K-24 to K-31, N-9).

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm
of an SMD pad (N-16); every track 0.2 mm (Default), 0.25 mm on the ANALOG *_THR nets (N-7);
nothing crosses the split (G-10: the G-11 nets crossed at stage 7). The nets:
- the comparator outputs (K-24), from their stage-7 copper on: PD1_COMP to J7.38, U14.3,
  TP20, U73.2, U11.2/U11.8 and R113; PD2_COMP to J7.40, TP21, U54.1, U73.3, U11.3/U11.9 and
  R116; ACC_TRIG to J7.22, TP22, U54.13, U11.4 and R119 (U11's pins by ruling 117);
- the four threshold nets from U55 (MCP4728, MSOP-10) to U54 (K-25) and their test points
  (TP16 to TP19, rev B), and the six hysteresis nodes of U54 and U76 (K-26:
  PD1/PD2/ACC_TRIG/A_MISC1_COMP_FB, CAM_FRAME_EYE/BEH_FB);
- the frame-time inputs' connector legs, J17.3 to R211 and J6.3 to R216 (K-28);
- I2C_SCL and I2C_SDA from their stage-7 copper on to U55, R188/R189 and U66 (K-29; rev B
  has no U67/U68);
- the USB pair from J18 to U66 (N-9, K-30);
- U55's two AGND pins (4 and 10), each to its own via;
- the pulse's and the breath's sixteen nets and the supply pins beside them, recorded in hub2.py
  (task 5k, ruling 200): fixed copper, laid with this stage because stages 2 to 9 were locked;
- the probes' sync input's two, recorded in probe_sync.py (task 5l, ruling 201), for the same reason.

Rev B (ruling 102): rev A's hand-planned comparator field is gone with rev A's places (U54,
U55 and their resistors moved, test points were added and stage 7's copper round them is new),
and the engine routes the field from U55's fan-out (fanout()) on. Fixed copper:
- U55 (fanout(), from its pads): stage 7's I2C_SDA via in U55's body and its ACC_TRIG run
  round the east column leave two ways out. Pins 9 (A_MISC1_COMP_THR) and 8 (ACC_TRIG_THR),
  on S-5 neck-downs that end inside the courtyard, and the AGND pin 10 go east to a column
  of vias in the pocket between the pads' ends and ACC_TRIG, 0.8 mm apart; pins 7
  (PD2_COMP_THR) and 6 (PD1_COMP_THR) go west on necks to vias in the body, 0.8 mm apart.
- U11 (u11(), from its pads and their nets): its inputs interleave (ruling 117: 2 PD1, 3 PD2,
  4 ACC, 5 to 7 RHS, 8 PD1, 9 PD2; rev A's and ruling 117's predecessor had 6 PD1, 7 PD2, 8
  and 9 RHS), so both pairs join on the inner side: PD1_COMP by two vias in the body and B.Cu
  between, PD2_COMP by F.Cu through the body west of them. The pins between keep their outer
  ends, and R12's RHS_STIM_OUT keeps two via sites east of its first pin and of its last two
  (r12_sites(), held clear). Rev B moved U11 as a body (5 mm east, 26 mm north): the offsets
  are rev A's.
- THE USB PAIR (usb(), from the pads): round U66's north end on F.Cu, 0.2 mm tracks 0.4 mm
  apart, so that the pins' order flips (DM north at J18, south at U66) without a crossing;
  the pair reaches pins 13 and 12 from the east, which is why stage 7's I2C keeps out of
  the 1.3 mm east of U66's east column down to pin 12 (s07 usb_keep(), ruling 101). J18 and
  U66 did not move in rev B, but C143 did, onto rev A's north run: the north run now lies in
  the gap between C143.1 and U66's first pins.

THE ENGINE (route(ctx), LEGS) lays U55.4's own AGND via, then two hysteresis legs
(ACC_TRIG_FB, PD1_COMP_FB), the thresholds, the other hysteresis nodes, the comparator
outputs from their stage-7 copper, the frame inputs and I2C. The split is walled (stage 7's
walls()); no via goes in stage 9's NO_VIA areas; r12_sites() are kept clear; PROTECT's pad
(U54.12) keeps its way out. Then a via the engine put in a plated pad's ring is taken out
(pad_vias.py, fab fix round 1, 2026-12-05; none on rev B), and the escape probe of stages 4
to 9 runs. U11's west column (pins 11 to 19) is probed instead by the way stage 11 fans it
out, under N-13's U11 exemption (u11_fanout, ruling 104): each pin's way, found as the stage
starts, is reserved from every leg (u11_keep) and must still be there at the end; PRE_STUCK
names the one pin placement walled (U11.17).

COMPLETE: the 19 nets above, hub2's 16 and probe_sync's 2. Partial: AGND (U55's two pins), hub2's rails, LINK_VALID
and SENT_N5V. DUE: N-9 (the R11 row).
"""
from __future__ import annotations

import dataclasses
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import hub2  # noqa: E402
import placed  # noqa: E402
import probe_sync  # noqa: E402

STAGE = 10
NAME = "comparators"
DUE = ["N-9", "G-10"]          # G-10 whole: hub2 lays its last two crossings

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
# MSOP-10, pins 1-5 west, 6-10 east (pin 10 north), 0.5 mm pitch, pads 1.5 x 0.35 mm; the
# courtyard reaches 0.245 mm past the pads' outer ends. A 0.25 mm ANALOG track cannot leave
# a pad between its neighbours (0.2 mm edge to edge, no margin), so each threshold output
# starts as an S-5 neck-down (NECK_W) that ends inside the courtyard:
# - pins 9 and 8 east, the neck ending NECK_OUT past the pads' outer end (its copper 0.145 mm
#   inside the courtyard), then 0.25 mm to a column of vias in the pocket between the pads'
#   ends and stage 7's ACC_TRIG (POCKET_DX past the pads' ends: 0.3 for the via, 0.2 for
#   N-16, 0.025 over); pin 10 (AGND, 0.2 mm) to its own via at the column's north end;
#   the vias 0.8 mm apart (0.6 + 0.2), from pin 10's y (POCKET_DY);
# - pins 7 and 6 west, the neck running on to a via in U55's body (BODY_DX west of the pads'
#   inner end: 0.3 for the via, 0.6 clear of the pads), pin 6's 0.3 mm south of its own y so
#   that the two vias are 0.8 mm apart; both inside the courtyard.
NECK_W = 0.2
NECK_OUT = 0.1
POCKET_DX = 0.525
POCKET_DY = {"AGND": -0.4, "A_MISC1_COMP_THR": 0.4, "ACC_TRIG_THR": 1.2}
BODY_DX = 0.9
BODY_DY = {"PD2_COMP_THR": 0.0, "PD1_COMP_THR": 0.3}


def fanout() -> list[dict]:
    """U55's threshold outputs and pin-10 AGND (above), from its pads."""
    pad = {q.num: q for q in placed.footprint("U55").pads}
    x0, _, x1, _ = placed.box("U55.10")
    y10 = pad["10"].y
    px = x1 + POCKET_DX
    out = []
    q = pad["10"]
    at = (px, y10 + POCKET_DY["AGND"])
    out += [_t("AGND", (q.x, q.y), (x1, q.y), at), _v("AGND", *at)]
    for net, num in (("A_MISC1_COMP_THR", "9"), ("ACC_TRIG_THR", "8")):
        q = pad[num]
        at = (px, y10 + POCKET_DY[net])
        neck = (x1 + NECK_OUT, q.y)
        out += [_t(net, (q.x, q.y), neck, width=NECK_W), _t(net, neck, at, width=W_AN),
                _v(net, *at)]
    bx = x0 - BODY_DX
    for net, num in (("PD2_COMP_THR", "7"), ("PD1_COMP_THR", "6")):
        q = pad[num]
        at = (bx, q.y + BODY_DY[net])
        pts = [(q.x, q.y), (x0, q.y)]
        if BODY_DY[net]:
            pts.append((x0 - 0.6, at[1]))
        out += [_t(net, *pts, at, width=NECK_W), _v(net, *at)]
    return out


# ---- U11's inputs ----------------------------------------------------------------------------
# rev A's offsets from U11's pads (U11 moved as a body in rev B)
P_DX = -1.3                # PD1_COMP's vias in U11's body, west of its two input pins
LANE_DX = -2.0             # PD2_COMP's lane through the body, west of the pin column
# RHS_STIM_OUT's via sites (R12), kept clear: east of its first input pin, and east of its
# last, toward the one before it ("first", "last": of RHS_STIM_OUT's input pins, ruling 117).
# Held from this stage's copper, and from a later stage's until the net has its own via there
# (ruling 130)
R12_AT = [("first", 1.4, 0.0), ("last", 1.35, 0.175)]


def _u11(num):
    return placed.at(f"U11.{num}")


def _u11_inputs(net) -> list[str]:
    """U11's input pins (2 to 9) on `net`, in pin order, from the placed pads (ruling 117
    reordered them; nothing here types a pin)."""
    return [str(n) for n in range(2, 10) if placed.pad(f"U11.{n}").net == net]


def r12_sites():
    rhs = _u11_inputs("RHS_STIM_OUT")
    pins = {"first": rhs[0], "last": rhs[-1]}
    return [(_r(_u11(pins[k])[0] + dx), _r(_u11(pins[k])[1] + dy)) for k, dx, dy in R12_AT]


def u11() -> list[dict]:
    (n1a, n1b), (n2a, n2b) = _u11_inputs("PD1_COMP"), _u11_inputs("PD2_COMP")
    assert int(n1a) + 1 == int(n2a) and int(n1b) + 1 == int(n2b), (n1a, n1b, n2a, n2b)
    p1a, p2a, p1b, p2b = _u11(n1a), _u11(n2a), _u11(n1b), _u11(n2b)
    a, b = (p1a[0] + P_DX, p1a[1]), (p1b[0] + P_DX, p1b[1])
    xl = p2a[0] + LANE_DX
    return [_t("PD1_COMP", p1a, a), _v("PD1_COMP", *a),
            _t("PD1_COMP", a, b, layer=B), _v("PD1_COMP", *b),
            _t("PD1_COMP", b, p1b),
            _t("PD2_COMP", p2a, (xl, p2a[1]), (xl, p2b[1]), p2b)]


# ---- the USB pair (N-9) ----------------------------------------------------------------------
# J18 (DM pin 2, DP pin 3) to U66's east column (DP pin 13, DM pin 12), read from the placed
# pads. The pair runs east from J18, north on DM's west run, east along the north run, and
# south on DM's east run to pin 13's level, DM outside, DP inside, USB_G apart. The corners
# are chamfered, DM's end runs beside DP's to pin 13's level, and DP's approach from J18 is
# an L, so the two lengths match. The east run keeps DM's copper inside the In1.Cu DGND fill
# (R11 fix round 1), which on rev B ends at x 171.5 (s02_planes.XW). Rev B (ruling 102): the
# north run lies in the gap between C143.1 (moved there by rev B) and U66's first pins,
# centred in it; rev A's ran 1.25 mm further north, across C143.1.
USB_G = 0.4                   # centre to centre: a 0.2 mm edge gap
USB_C = 0.4                   # the chamfer
USB_XW_DX = 1.6               # DM's west run, east of J18's pads' centres
USB_XA_DX = 1.5               # DP's run east from J18, to its turn north
USB_YJ_DY = 0.46              # DM's turn north, below its J18 pad's centre
USB_XE_DX = 0.85              # DM's east run, east of U66's east pads' outer ends
USB_IN_J18 = 0.55             # each track starts this far from its J18 pad's centre, inside it
USB_IN_U66 = 0.25             # and ends this far inside its U66 pad's outer end


def _usb_yn():
    """DM's north run: the pair centred in the gap between C143.1 and U66.1/U66.14, on the
    0.05 mm grid."""
    gap = (placed.box("C143.1")[3], min(placed.box("U66.1")[1], placed.box("U66.14")[1]))
    return round(((gap[0] + gap[1]) / 2 - USB_G / 2) * 20) / 20


def _from_pad(pts, r):
    """pts, starting where its first segment is r from pts[0], inside the pad: the copper
    under the pad is the pad's, and only the trace beyond it counts toward N-9."""
    (ax, ay), (bx, by) = pts[0], pts[1]
    d = math.hypot(bx - ax, by - ay)
    return [(ax + (bx - ax) * r / d, ay + (by - ay) * r / d)] + list(pts[1:])


def usb() -> list[dict]:
    G, C = USB_G, USB_C
    jx, dm_y = placed.at("J18.2")
    dp_y = placed.at("J18.3")[1]
    dp_end = placed.at("U66.13")[1]
    x_out = placed.box("U66.13")[2]
    end_x = _r(x_out - USB_IN_U66)
    XW, XA, YJ = _r(jx + USB_XW_DX), _r(jx + USB_XA_DX), _r(dm_y + USB_YJ_DY)
    XE, YN = _r(x_out + USB_XE_DX), _usb_yn()
    dm_turn = _r(dp_end + G)                  # DM's end, beside DP's, then into pin 12
    c2 = C - G * (2 - math.sqrt(2))           # DP's chamfers keep the diagonals G apart
    xv = XW + G
    dm = [(jx, dm_y), (jx + (YJ - dm_y), YJ), (XW, YJ), (XW, YN + C), (XW + C, YN), (XE - C, YN),
          (XE, YN + C), (XE, dm_turn), (_r(XE - 0.55), dm_turn), (_r(XE - 1.05), _r(dm_turn + 0.6)),
          (end_x, _r(dm_turn + 0.6))]
    dp = [(jx, dp_y), (XA, dp_y), (xv, dp_y - (xv - XA)), (xv, YN + G + c2), (xv + c2, YN + G),
          (XE - G - c2, YN + G), (XE - G, YN + G + c2), (XE - G, dp_end), (end_x, dp_end)]
    return [_t("USB_DM_PI", *_from_pad(dm, USB_IN_J18)),
            _t("USB_DP_PI", *_from_pad(dp, USB_IN_J18))]


def fixed() -> list[dict]:
    return fanout() + u11() + usb() + hub2.fixed() + probe_sync.fixed()


def zones() -> list[dict]:
    return []


# ---- the engine ------------------------------------------------------------------------------
# (net, from, to): "cu" is the net's copper so far; "main" its copper east of U73 (the tree
# from stage 7 on, not U11's fixed copper, which is an island until joined); "at:REF" its
# copper within 1.5 mm of REF's pads; otherwise a pad. A leg to a pad that already has the
# net's copper is skipped. The comparator outputs reach U73 from the tree first, then U73's
# copper joins U11's. Rev B (ruling 102): the two hysteresis legs that cross U54's body or
# pass between its threshold pins go first, ACC_TRIG_FB (pin 11) and PD1_COMP_FB (pin 5, to
# R111 and R112 east of U54), then the threshold legs, then the other two (the one order of
# five tried that routes them all; each other walled pin 5's leg, pin 11's or pin 4's).
LEGS = [
    ("ACC_TRIG_FB", "U54.11", "R117.2"), ("ACC_TRIG_FB", "cu", "R118.2"),
    ("PD1_COMP_FB", "U54.5", "R112.2"), ("PD1_COMP_FB", "cu", "R111.2"),
    ("A_MISC1_COMP_THR", "cu", "U54.8"), ("A_MISC1_COMP_THR", "cu", "TP19.1"),
    ("ACC_TRIG_THR", "cu", "U54.10"), ("ACC_TRIG_THR", "cu", "TP18.1"),
    ("PD2_COMP_THR", "cu", "U54.6"), ("PD2_COMP_THR", "cu", "TP17.1"),
    ("PD1_COMP_THR", "cu", "U54.4"), ("PD1_COMP_THR", "cu", "TP16.1"),
    ("A_MISC1_COMP_FB", "U54.9", "R190.2"), ("A_MISC1_COMP_FB", "cu", "R120.2"),
    ("PD2_COMP_FB", "U54.7", "R114.2"), ("PD2_COMP_FB", "cu", "R115.2"),
    ("ACC_TRIG", "cu", "U54.13"), ("ACC_TRIG", "cu", "TP22.1"), ("ACC_TRIG", "cu", "J7.22"),
    ("ACC_TRIG", "main", "U11.4"), ("ACC_TRIG", "cu", "R119.2"),
    ("PD2_COMP", "cu", "U54.1"), ("PD2_COMP", "cu", "TP21.1"), ("PD2_COMP", "cu", "J7.40"),
    ("PD2_COMP", "main", "U73.3"), ("PD2_COMP", "at:U73", "at:U11"), ("PD2_COMP", "cu", "R116.2"),
    ("PD1_COMP", "cu", "U54.2"), ("PD1_COMP", "cu", "TP20.1"), ("PD1_COMP", "cu", "U14.3"),
    ("PD1_COMP", "cu", "J7.38"),
    ("PD1_COMP", "main", "U73.2"), ("PD1_COMP", "at:U73", "at:U11"), ("PD1_COMP", "cu", "R113.2"),
    ("CAM_FRAME_EYE_FB", "U76.5", "R213.2"), ("CAM_FRAME_EYE_FB", "cu", "R214.2"),
    ("CAM_FRAME_BEH_FB", "U76.7", "R219.2"), ("CAM_FRAME_BEH_FB", "cu", "R218.2"),
    ("CAM_FRAME_EYE_BNC", "J17.3", "R211.1"), ("CAM_FRAME_BEH_BNC", "J6.3", "R216.1"),
    ("I2C_SCL", "cu", "U55.2"), ("I2C_SCL", "cu", "R188.2"), ("I2C_SCL", "cu", "U66.10"),
    ("I2C_SDA", "cu", "U55.3"), ("I2C_SDA", "cu", "R189.2"), ("I2C_SDA", "cu", "U66.9"),
]
COMPLETE = sorted(["PD1_COMP", "PD2_COMP", "ACC_TRIG", "PD1_COMP_THR", "PD2_COMP_THR",
                   "ACC_TRIG_THR", "A_MISC1_COMP_THR", "PD1_COMP_FB", "PD2_COMP_FB",
                   "ACC_TRIG_FB", "A_MISC1_COMP_FB", "CAM_FRAME_EYE_FB", "CAM_FRAME_BEH_FB",
                   "CAM_FRAME_EYE_BNC", "CAM_FRAME_BEH_BNC", "I2C_SCL", "I2C_SDA",
                   "USB_DP_PI", "USB_DM_PI"] + hub2.COMPLETE + probe_sync.COMPLETE)
NETS = COMPLETE + ["AGND"]


def nets(board_nets):
    return [n for n in board_nets if n in NETS]


def layers(net):
    return (F, B)


def order(nets):
    return []


def site_keep():
    """R12's sites at U11, as areas no copper of this stage enters: each via grown by 0.2 mm
    plus half a 0.2 mm track and a margin."""
    from hardware.gen.route.search import rect_area
    return [rect_area(x - 0.62, y - 0.62, x + 0.62, y + 0.62, (F, B)) for x, y in r12_sites()]


# Ruling 117: stage 11's K-33 at U11/U73 runs PD2_COMP_BUF and PD1_COMP_BUF east on B.Cu
# along their own U11 rows (the first two, pins 11 and 12) to vias in U73's body, which U73's
# pins 17 and 18 reach on F.Cu up the body's west side. This stage keeps out of both: B.Cu
# over the two rows, from U11's west column's inner end to K33_U73_DX into U73's body, and
# F.Cu up that strip of U73's body to U73's pins' rows, each K33_KEEP_MARGIN past the rows
# (a via's radius, N-16's 0.2 mm and half a track); no via of this stage goes in either.
K33_LEGS = ("PD2_COMP_BUF", "PD1_COMP_BUF")
K33_U73_DX = 2.0
K33_KEEP_MARGIN = 0.6


def k33_keep():
    """([Area] no track enters, [Area] no via goes in): ruling 117's K-33 ways at U11/U73."""
    from hardware.gen.route.search import rect_area
    a = [placed.at(f"U11.{n}") for n in range(11, 15)
         if placed.pad(f"U11.{n}").net in K33_LEGS]
    b = [placed.at(f"U73.{n}") for n in range(11, 19)
         if placed.pad(f"U73.{n}").net in K33_LEGS]
    assert len(a) == len(b) == 2, (a, b)
    m = K33_KEEP_MARGIN
    x0 = placed.box("U11.11")[2]
    xu0 = placed.box("U73.17")[2]
    xu1 = xu0 + K33_U73_DX
    y0, y1 = min(q[1] for q in a) - m, max(q[1] for q in a) + m
    yb = max(q[1] for q in b) + m
    band = rect_area(x0, y0, xu1, y1, (B,))
    col = rect_area(xu0, y0, xu1, yb, (F,))
    allc = chk.COPPER_LAYERS
    return [band, col], [rect_area(x0, y0, xu1, y1, allc), rect_area(xu0, y0, xu1, yb, allc)]


# Later stages' pads that this stage's legs walled in development (the escape probe): their
# ways out are found on the board before the legs and reserved (stage 9's protect_ways), and
# must be PROTECT_WAYS's. Rev A's were round its U11, U68, U73 and U76; rev B's are found
# again by the probe.
# Rev B's (task 10): U54.12 (AGND, between the hysteresis legs east of U54), with the one way
# out the probe finds on the stage-9 board, reserved before anything is laid.
# Task 11b (ruling 108's re-spaced pairs, ruling 109's pull-ups east of U73's main copper):
# PD2_COMP's at:U73-to-at:U11 leg, now 2.5 mm further south, passes under U73.20 (+5V) on
# F.Cu; and the ACC_TRIG and PD2_COMP legs toward the main copper pass U65.7 and R179.2
# (STIM_TRIG_INTAN_LEDA, stage 11's). Each one's way, as the probe finds it on the stage-9
# board, is reserved likewise.
# Ruling 120 (task 11j, ruling 119's placement): U73.20's way moved with U73 (the same shape,
# found again by the probe at U73's new place), and two pads at U11's new place that this
# stage's legs from the comparator outputs' "main" copper wall: R113.1 (+3V3, the rail pad of
# PD1_COMP's pull-up, between the legs to R113.2 and R116.2) and U11.1 (DGND, at the south
# end of U11's input column, where PD1_COMP's leg to U11.2 passes). Each way as the probe
# finds it on the stage-9 board.
PROTECT: list = ["U54.12", "U65.7", "R179.2", "U73.20", "R113.1", "U11.1"]
PROTECT_WAYS: dict = {
    "U54.12": ("AGND", 0.2, [[181.35, 48.55], [183.25, 48.55], [183.85, 47.95]], (183.85, 47.95)),
    "U65.7": ("STIM_TRIG_INTAN_LEDA", 0.2, [[120.6, 116.85], [120.0, 116.25], [120.0, 114.25]],
              (120.0, 114.25)),
    "R179.2": ("STIM_TRIG_INTAN_LEDA", 0.2, [[119.55, 114.85], [119.55, 114.25]],
               (119.55, 114.25)),
    "U73.20": ("+5V", 0.4, [[146.95, 56.55], [146.5, 57.0]], (146.5, 57.0)),
    "R113.1": ("+3V3", 0.2, [[160.0, 52.25], [159.55, 52.7]], (159.55, 52.7)),
    "U11.1": ("DGND", 0.2, [[143.75, 56.55], [143.3, 57.0]], (143.3, 57.0)),
}


def _pad_has_cu(ctx, p) -> bool:
    """Does any copper of p's net, this stage's or an earlier one's, end in pad p or run
    through its centre?"""
    from hardware.gen.route.stage import _in_poly
    poly = list(p.polygon)
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if t["net"] != p.net:
                continue
            if any(_in_poly(q[0], q[1], poly) for q in (t["pts"][0], t["pts"][-1])):
                return True
            if any(_seg_d(p.at, a, b) < 0.05 for a, b in zip(t["pts"], t["pts"][1:])):
                return True
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            if v["net"] == p.net and _in_poly(v["at"][0], v["at"][1], poly):
                return True
    return False


def _seg_d(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    ll = vx * vx + vy * vy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / ll))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def route(ctx) -> None:
    from hardware.gen.route.search import Copper, ViaSite, route_connection
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    say = print
    P = {p.key: p for p in ctx.grid.pads}
    t0 = time.time()
    k33, k33_v = k33_keep()
    avoid = s7.walls() + site_keep() + protect_ways(ctx) + k33
    via_avoid = s9.no_via() + k33_v
    fan, fan_keep = u11_keep(ctx)

    def lay(path):
        ctx.result.add_path(path)
        ctx.grid.add_copper(ctx.result)

    # U55.4 (AGND), its own via, by the shortest F.Cu stub the engine finds
    path = route_connection(ctx.grid, "AGND", [P["U55.4"]], [ViaSite()], (F,), allow_via=False,
                            max_cost=WAY_MAX, avoid=avoid, via_avoid=via_avoid)
    say(f"  AGND U55.4: {'ok' if path else 'FAILED'}", flush=True)
    if path is None:
        ctx.failed.setdefault("AGND", []).append("U55.4")
    else:
        lay(path)

    def term(key, net):
        if key == "cu":
            return Copper(net, layers=(F, B))
        if key == "main":
            x0 = max(q.bbox[2] for q in ctx.grid.pads if q.ref == "U73") + MAIN_DX
            return Copper(net, layers=(F, B), clip=(x0, -1.0, 1e4, 1e4))
        if key.startswith("at:"):
            ps = [q for q in ctx.grid.pads if q.ref == key[3:]]
            return Copper(net, layers=(F, B), clip=(min(q.bbox[0] for q in ps) - 1.5,
                                                    min(q.bbox[1] for q in ps) - 1.5,
                                                    max(q.bbox[2] for q in ps) + 1.5,
                                                    max(q.bbox[3] for q in ps) + 1.5))
        return P[key]

    for net, a, b in LEGS:
        if not a.startswith("at:") and b in P and _pad_has_cu(ctx, P[b]):
            say(f"  {net} {a}-{b}: already joined", flush=True)
            continue
        t = time.time()
        keep, vkeep = fan_keep(net)
        path = route_connection(ctx.grid, net, [term(a, net)], [term(b, net)], (F, B),
                                avoid=avoid + keep, via_avoid=via_avoid + vkeep)
        say(f"  {net} {a}-{b}: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s", flush=True)
        if path is None:
            ctx.failed.setdefault(net, []).append(f"{a}-{b}")
            continue
        lay(path)
    say(f"stage 10: {time.time() - t0:.0f} s, {len(ctx.failed)} nets failed", flush=True)
    # a via the engine put in its own plated pad's ring goes: JLCPCB's pad hole-to-hole
    # 0.45 mm (pad_vias.py, fab fix round 1)
    from hardware.gen.route.stages.pad_vias import drop_pad_vias
    drop_pad_vias(ctx, say)
    undouble(ctx, say)
    # the escape probe (stages 4 to 9's): no later stage's pad walled off
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe() + probe_near(ctx, line)
    say(f"escape probe: {len(stuck)} pads walled off {stuck}", flush=True)
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]
    # U11's fan-out probe (fix round 1): every pin that had a way as this stage started
    # still has one
    end = u11_fanout(ctx.grid, ctx.rules)
    lost = sorted(k for k in fan if fan[k] and not end[k])
    say(f"U11 fan-out: {len(lost)} pins walled off {lost}", flush=True)
    for key in lost:
        ctx.failed[f"u11-fan-{key}"] = [key]


def undouble(ctx, say=print) -> int:
    """Ruling 120: drop each piece of this stage's tracks that lies along an earlier stage's
    track of its net, on its layer: both ends within half that track's width of one of its
    segments. Stage 7's diagonal comparator runs lie 0.035 mm off the 0.05 mm grid, and a
    "main" leg (term()) that ends on one can run back along it, 0.035 mm off its centre
    line, to a via beside it. KiCad reports such a doubled piece as track_dangling (task 11i:
    PD1_COMP and PD2_COMP), as stage 11's undouble() records for its own fixed copper. The
    piece adds no copper: what its ends joined lies inside the earlier track, which KiCad and
    the judge both join. Runs are split into single segments first. Returns the count."""
    from hardware.gen.route.stage import _pt_seg
    old = [(t["net"], t["layer"], t["width"] / 2, a, b) for r in ctx.earlier
           for d in [r.as_dict()]
           for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]
           for a, b in zip(t["pts"], t["pts"][1:])]
    keep, n = [], 0
    for t in ctx.result.tracks:
        for a, b in zip(t["pts"], t["pts"][1:]):
            if any(net == t["net"] and la == t["layer"] and
                   _pt_seg(a[0], a[1], *c, *d)[0] <= hw + 1e-6 and
                   _pt_seg(b[0], b[1], *c, *d)[0] <= hw + 1e-6
                   for net, la, hw, c, d in old):
                n += 1
                say(f"  undouble: {t['net']} {t['layer']} {list(a)} -> {list(b)}", flush=True)
            else:
                keep.append(dict(t, pts=[list(a), list(b)]))
    ctx.result.tracks[:] = keep
    say(f"undouble: {n} pieces along an earlier stage's copper dropped", flush=True)
    return n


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
MAIN_DX = 3.0     # "main" copper: east of U73's pads by this much
PROBE_NEAR = 3.0
PROBE_TRACK = 5.0
# U11's west-column pins with no fan-out way (u11_fanout) before any copper of this stage.
# Until ruling 108, U11.17 (PD2_COMP_TPC), whose west stub met R116.2 (PD2_COMP, placed by
# task 3 1.6 mm west of the pad) inside N-13's 0.6 mm on the bare placed board and every
# stage's board through 9 (measured, fix round 1). Ruling 108 anchored R116 east of U73
# (ruling 109 moved it on to x 107.0), and U11.17 has a way at (84.55, 134.475) as this stage
# starts, so ruling 109 (task 11b, 2026-12-08) emptied PRE_STUCK: none now.
PRE_STUCK: frozenset = frozenset()


# Stage 11's U11 fan-out (rev A's plan, s11 U11_Y and TPC_PLAN): each west-column pin leaves
# on an F.Cu stub straight out of its pad to a via, the panel nets' neighbours on opposite
# sides (N-13's 0.6 mm holds between two U11 nets' tracks): 11, 12, 14, 16 and 18 east into
# the body, 15, 17 and 19 west; RHS_STIM_OUT_BUF's 13 either side. Ruling 117 put PD2_COMP_BUF
# and PD1_COMP_BUF on 11 and 12 (they were 13 and 14, which RHS_STIM_OUT_BUF now has; it had
# 11 and 12), so each pin keeps the side its net had. {pin: sides}
U11_FAN = {11: "e", 12: "e", 13: "we", 14: "e", 15: "w", 16: "e", 17: "w", 18: "e", 19: "w"}
U11_FAN_MIN, U11_FAN_MAX, U11_FAN_STEP = 0.9, 4.0, 0.05     # the via's offset from the pad
U11_PINS = frozenset(f"U11.{k}" for k in U11_FAN)


def u11_fanout(grid, rules) -> dict:
    """The U11 fan-out probe (fix round 1): for each U11_FAN pin, the first via, nearest the
    pad, that a stub of its net reaches on F.Cu on a side U11_FAN allows: {"U11.k": (stub
    end x, y) or None}. The stub is held to N-13's U11 fan-out exemption (.kicad_dru: a U11
    pad against a track of a U11 pad net that enters U11's courtyard, 0.2 mm), so the
    probe's track item is one that intersects U11's courtyard; the via, and every other
    clearance, are the board's own. The via must also leave a B.Cu track centre free at its
    own centre, the way stage 11's run starts."""
    import numpy as np

    from hardware.gen.route.grid import LI
    P = {p.key: p for p in grid.pads}
    vd = rules.via
    out = {}
    for pin, sides in U11_FAN.items():
        p = P[f"U11.{pin}"]
        net, w = p.net, rules.width(p.net)
        x0, y0 = p.at
        box = (max(0, grid.ix(x0 - U11_FAN_MAX - 1)), max(0, grid.iy(y0 - 1.5)),
               min(grid.nx - 1, grid.ix(x0 + U11_FAN_MAX + 1)),
               min(grid.ny - 1, grid.iy(y0 + 1.5)))
        q = grid._query(net, w, ["F.Cu", "B.Cu"], vd)
        qf = dataclasses.replace(q, a_track=dataclasses.replace(
            q.a_track, courtyards=frozenset({"U11"})))
        shape = (box[3] - box[1] + 1, box[2] - box[0] + 1)
        trk_f = np.zeros(shape, dtype=bool)
        trk_b = np.zeros(shape, dtype=bool)
        vblk = np.zeros(shape, dtype=bool)
        for i in grid.objs_in(box):
            o = grid.objs[i]
            f = grid.field_of(i)
            wsl, fsl = grid._slices(o, box)
            sub = f[fsl]
            for L, t in grid._limits(qf, o)[0]:
                if L == LI["F.Cu"]:
                    trk_f[wsl] |= sub < t
            trk, vt = grid._limits(q, o)
            for L, t in trk:
                if L == LI["B.Cu"]:
                    trk_b[wsl] |= sub < t
            if vt is not None:
                vblk[wsl] |= sub < vt
        on = grid.board_mask(box)
        trk_f |= ~on
        vblk |= ~on

        def at(m, x):
            return bool(m[grid.iy(y0) - box[1], grid.ix(x) - box[0]])
        best = None
        for side in sides:
            sgn = 1 if side == "e" else -1
            n = int(round((U11_FAN_MAX - U11_FAN_MIN) / U11_FAN_STEP))
            for k in range(n + 1):
                xv = x0 + sgn * (U11_FAN_MIN + k * U11_FAN_STEP)
                cells = range(grid.ix(min(x0, xv)), grid.ix(max(x0, xv)) + 1)
                if any(trk_f[grid.iy(y0) - box[1], c - box[0]] for c in cells):
                    break                       # the stub is walled: farther is too
                if not at(vblk, xv) and not at(trk_b, xv):
                    if best is None or abs(xv - x0) < abs(best[0] - x0):
                        best = (_r(xv), _r(y0))
                    break
        out[p.key] = best
    return out


def u11_keep(ctx):
    """U11_FAN's pins' ways (u11_fanout) on the board as this stage starts, reserved for the
    whole stage: ({pin: way or None}, keep), where keep(net) is ([Area] no track of `net`
    enters, [Area] no via of `net` goes in), each stub and via grown by its clearance to
    `net`. A pin with no way at the start fails the stage (u11-fan-*) unless PRE_STUCK
    names it."""
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    r = ctx.rules
    P = {p.key: p for p in ctx.grid.pads}
    fan = u11_fanout(ctx.grid, r)
    for key, w in fan.items():
        if w is None and key not in PRE_STUCK:
            ctx.failed[f"u11-fan-{key}"] = [f"{key} has no way as stage 10 starts"]
        if w is not None and key in PRE_STUCK:
            ctx.failed[f"u11-fan-{key}"] = [f"{key} has a way ({w}): PRE_STUCK is stale"]
    rv = r.via[0] / 2

    def keep(net):
        a, v = [], []
        w_net = r.width(net)
        for key, end in fan.items():
            if end is None:
                continue
            p = P[key]
            c = r.clearance(net, p.net, "F.Cu")
            hw = r.width(p.net) / 2
            a.append(seg_area(p.at, end, c + hw + w_net / 2 + 0.05, (F,)))
            a.append(seg_area(end, end, c + rv + w_net / 2 + 0.05, (F, B)))
            v.append(seg_area(p.at, end, c + hw + rv + 0.05, (F,)))
            v.append(seg_area(end, end, max(c, r.hole_to_hole) + 2 * rv + 0.05, (F, B)))
        return a, v
    return fan, keep


def probe_near(ctx, line) -> list[str]:
    """Stage 9's probe_near (the shared escape.probe_near), for this stage: every later-stage
    SMD pad round this stage's copper still reaches a via site. U11_FAN's pins are
    u11_fanout's, which models their N-13 exemption."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, COMPLETE, skip_keys=U11_PINS, near=PROBE_NEAR, track=PROBE_TRACK)
