"""Stage 10 (task R11; rev B task 10; re-planned for the fiber board, ruling 202): the event
comparator, its threshold and clamp, the two photodiode event lines, I2C and USB, routing-brief
§3 step 10 (K-24 to K-30, N-9).

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm of
an SMD pad (N-16); every track 0.2 mm, 0.25 mm on the ANALOG nets (ACC_TRIG_THR, ACC_CLAMP_*;
N-7); outer layers only; nothing but hub2's two nets crosses the split (G-10). The nets:
- ACC_TRIG from its stage-7 copper to U54.13, R118, R119 and J7.22; ACC_TRIG_THR from U55
  (MCP4728, MSOP-10) to U54.10 and TP18 (K-25); ACC_TRIG_FB, the hysteresis node (K-26);
- the comparator input's clamp round U91: ACC_CLAMP_FB, _LVL, _OUT and _VN;
- PD1_COMP and PD2_COMP from U14 (which drives them since the photodiodes came to the hub) to
  U73, U11, J7 and their test points (K-24);
- I2C_SCL and I2C_SDA from their stage-7 copper to R188, R189 and the MCU, U78 (K-29);
- the USB pair from J18 to U66 (N-9, K-30);
- the pulse's and the breath's sixteen nets and the supply pins beside them, recorded in hub2.py
  (task 5k, ruling 200): fixed copper, laid with this stage because stages 2 to 9 were locked;
- the probes' sync input's two, recorded in probe_sync.py (task 5l, ruling 201), for the same reason.

FIXED COPPER, from the placed pads:
- U55 (fanout()): pin 8, an S-5 neck-down that ends inside the courtyard, then 0.25 mm. Its other
  three outputs are not connected. Its AGND pins 4 and 10 are stage 12's, held like every other.
- U11 (u11()): its inputs, on its west side now, interleave (2 PD1, 3 PD2, 4 ACC, 5 to 7 RHS, 8
  PD1, 9 PD2). Both pairs join in U11's body: PD1_COMP by two vias and B.Cu, PD2_COMP on F.Cu,
  both past stage 7's ACC_TRIG via. RHS_STIM_OUT keeps two via sites there (r12_sites()).
- the USB pair (usb()): round U66's north end on F.Cu, 0.4 mm apart, so that the pins' order
  flips without a crossing; the north run lies between C143.1 and R188.1.
- U78 (mcu()): pins 7 and 8 of its 0.4 mm row, which the grid cannot leave (escape.fanout()):
  I2C_SDA west past C174 and C175, I2C_SCL by a via in the body and north on L6.

THE ENGINE (route(ctx), LEGS) lays the rest. Before it, every way that stage 12 will lay from a
rail or ground pad to its plane is planned as stage 12 does and held as copper (plane_ways.lay()),
as stage 9 does it. Kept out of: the split (stage 7's walls()), the PFETs' drain pours (P-16, no
track and no via: stage 7's pour_keep()), each net's no_via(net), r12_sites(), stage 11's K-33 ways
between U11 and U73 (k33_keep()), and the monostable's timing node (rcext_keep(), ruling 194 (j)).
At the end the escape probe of stages 4 to 9 runs, and U11's output column is probed by the way
stage 11 fans it out, under N-13's U11 exemption (u11_fanout(), ruling 104).

COMPLETE: the 13 nets above, hub2's 16 and probe_sync's 2. Partial: hub2's rails, LINK_VALID and
SENT_N5V. DUE: N-9 (the R11 row) and G-10, whole.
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
# MSOP-10, 0.5 mm pitch, pads 1.5 x 0.35 mm; the courtyard reaches 0.245 mm past the pads' outer
# ends. A 0.25 mm ANALOG track cannot leave a pad between its neighbours (0.2 mm edge to edge, no
# margin), so pin 8 starts as an S-5 neck-down (NECK_W) that ends NECK_OUT past the pad's outer
# end, its copper 0.145 mm inside the courtyard, then 0.25 mm for THR_OUT more.
NECK_W = 0.2
NECK_OUT = 0.1
THR_OUT = 0.35


def fanout() -> list[dict]:
    """ACC_TRIG_THR's way out of U55 pin 8 (above)."""
    q = next(q for q in placed.footprint("U55").pads if q.num == "8")
    assert q.net == "ACC_TRIG_THR", q.net
    neck = (placed.box("U55.8")[2] + NECK_OUT, q.y)
    return [_t(q.net, (q.x, q.y), neck, width=NECK_W),
            _t(q.net, neck, (neck[0] + THR_OUT, q.y), width=W_AN)]


# ---- U11's inputs ----------------------------------------------------------------------------
# offsets east of the input column, into U11's body. Stage 7's ACC_TRIG via stands there, 1.3 mm
# in at pin 4's level (its run goes on east on L3), so PD1_COMP's B.Cu passes east of it, under
# PD2_COMP's F.Cu.
P_DX = 1.3                 # PD1_COMP's vias
LANE_DX = 2.1              # PD2_COMP's lane, and PD1_COMP's B.Cu between its vias
# RHS_STIM_OUT's via sites (R12), kept clear: east of its pins, between stage 7's ACC_TRIG via and
# PD1_COMP's second one ("first", "last": of its input pins, ruling 117). Held from this stage's
# copper, and from a later stage's until the net has its own via there (ruling 130)
R12_AT = [("first", 1.4, 0.3), ("last", 1.4, -0.3)]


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
    c = LANE_DX - P_DX
    return [_t("PD1_COMP", p1a, a), _v("PD1_COMP", *a),
            _t("PD1_COMP", a, (xl, a[1] + c), (xl, b[1] - c), b, layer=B), _v("PD1_COMP", *b),
            _t("PD1_COMP", b, p1b),
            _t("PD2_COMP", p2a, (xl, p2a[1]), (xl, p2b[1]), p2b)]


# ---- U78's two I2C pins ----------------------------------------------------------------------
# Pins 7 (I2C_SDA) and 8 (I2C_SCL) stand between pins 6 and 9, 0.4 mm apart, which later stages
# bring out west. So only I2C_SDA goes west, between C174 and C175 and midway between pins 6's and
# 9's ways once past the pads; I2C_SCL goes the other way, to a via in the body, and north on L6.
MCU_PAST = 0.4             # I2C_SDA's stub ends this far past C174's and C175's far pads
MCU_IN = 0.7               # I2C_SCL's via, from the pads' inner ends
MCU_FIELD = 4.0            # round U78's courtyard, the field its other pins leave through


def mcu_ends() -> dict:
    """{net: (layer, x, y)}: where the two fixed stubs end, outside U78's field."""
    y = (placed.at("U78.6")[1] + placed.at("U78.9")[1]) / 2
    return {"I2C_SDA": (F, _r(min(placed.box("C174.2")[0], placed.box("C175.2")[0]) - MCU_PAST), _r(y)),
            "I2C_SCL": (B, _r(placed.box("U78.8")[2] + MCU_IN),
                        _r(placed.footprint("U78").crtyd[1] - MCU_FIELD - 0.3))}


def mcu() -> list[dict]:
    """U78's I2C pins' ways out (above)."""
    assert [placed.pad(f"U78.{n}").net for n in (7, 8)] == ["I2C_SDA", "I2C_SCL"]
    (ax, ay), (cx, cy) = placed.at("U78.7"), placed.at("U78.8")
    ends = mcu_ends()
    _, x, y = ends["I2C_SDA"]
    _, vx, vy = ends["I2C_SCL"]
    out = placed.box("U78.7")[0] - 0.2
    return [_t("I2C_SDA", (ax, ay), (out, ay), (out - (y - ay), y), (x, y)),
            _t("I2C_SCL", (cx, cy), (vx, cy)), _v("I2C_SCL", vx, cy),
            _t("I2C_SCL", (vx, cy), (vx, vy), layer=B)]


# ---- the USB pair (N-9) ----------------------------------------------------------------------
# J18 (DM pin 2, DP pin 3) to U66's east column (DP pin 13, DM pin 12), read from the placed
# pads. The pair runs east from J18, north on DM's west run, east along the north run, and
# south on DM's east run to pin 13's level, DM outside, DP inside, USB_G apart. The corners
# are chamfered, DM's end runs beside DP's to pin 13's level, and DP's approach from J18 is
# an L, so the two lengths match. The east run keeps DM's copper inside the In1.Cu DGND fill
# (R11 fix round 1). The north run lies in the gap between C143.1 and the topmost of U66's first
# pins and R188.1, centred in it.
USB_G = 0.4                   # centre to centre: a 0.2 mm edge gap
USB_C = 0.4                   # the chamfer
USB_XW_DX = 1.6               # DM's west run, east of J18's pads' centres
USB_XA_DX = 1.5               # DP's run east from J18, to its turn north
USB_YJ_DY = 0.46              # DM's turn north, below its J18 pad's centre
USB_XE_DX = 0.85              # DM's east run, east of U66's east pads' outer ends
USB_IN_J18 = 0.55             # each track starts this far from its J18 pad's centre, inside it
USB_IN_U66 = 0.25             # and ends this far inside its U66 pad's outer end


def _usb_yn():
    """DM's north run: the pair centred in the gap between C143.1 and U66.1, U66.14 and R188.1,
    on the 0.05 mm grid."""
    gap = (placed.box("C143.1")[3], min(placed.box(k)[1] for k in ("U66.1", "U66.14", "R188.1")))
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
    return fanout() + u11() + usb() + mcu() + hub2.fixed() + probe_sync.fixed()


def zones() -> list[dict]:
    return []


# ---- the engine ------------------------------------------------------------------------------
# (net, from, to): "cu" is the net's copper so far; "at:REF" its copper within 1.5 mm of REF's
# pads; "end:REF" the far end of its fixed stub at REF; otherwise a pad. A leg to a pad that
# already has the net's copper is skipped. The comparator's output goes to its resistor first,
# then its hysteresis node, the threshold and the clamp; the photodiode lines reach U73 from U14,
# then join U11's fixed copper, which is an island until then. The legs of LONG run on L6 where
# they can (LONG_COST): L1 is where stage 11 leaves the parts they pass.
LONG = (("PD1_COMP", "at:U14", "U73.2"), ("PD2_COMP", "at:U14", "U73.3"),
        ("PD1_COMP", "cu", "J7.38"), ("PD2_COMP", "cu", "J7.40"), ("ACC_TRIG", "cu", "J7.22"),
        ("I2C_SDA", "end:U78", "at:R189"), ("I2C_SCL", "end:U78", "at:U66"))
LONG_COST = {F: 3.0}
LEGS = [
    ("ACC_TRIG", "cu", "TP22.1"), ("ACC_TRIG", "TP22.1", "R118.1"), ("ACC_TRIG", "cu", "U54.13"),
    ("ACC_TRIG_FB", "U54.11", "C223.1"), ("ACC_TRIG_FB", "cu", "R117.2"),
    ("ACC_TRIG_FB", "cu", "R118.2"),
    ("ACC_TRIG_THR", "cu", "U54.10"),
    ("ACC_CLAMP_VN", "C225.2", "U91.2"), ("ACC_CLAMP_VN", "cu", "D53.2"),
    ("ACC_CLAMP_VN", "cu", "R313.1"),
    ("ACC_CLAMP_FB", "D50.3", "U91.4"), ("ACC_CLAMP_FB", "cu", "R312.1"),
    ("ACC_CLAMP_OUT", "U91.1", "D50.1"),
    ("ACC_CLAMP_LVL", "R310.2", "R311.1"), ("ACC_CLAMP_LVL", "cu", "U91.3"),
    ("ACC_TRIG_FB", "cu", "R312.2"),
    ("ACC_TRIG_THR", "cu", "TP18.1"),
    ("PD1_COMP", "U14.16", "TP20.1"), ("PD1_COMP", "at:U14", "U14.3"),
    ("PD2_COMP", "U14.15", "TP21.1"),
    ("PD1_COMP", "at:U14", "U73.2"), ("PD1_COMP", "at:U73", "at:U11"),
    ("PD2_COMP", "at:U14", "U73.3"), ("PD2_COMP", "at:U73", "at:U11"),
    ("PD1_COMP", "cu", "J7.38"), ("PD2_COMP", "cu", "J7.40"),
    ("ACC_TRIG", "cu", "R119.2"), ("ACC_TRIG", "cu", "J7.22"),
    ("I2C_SCL", "at:U66", "R188.2"), ("I2C_SDA", "at:U66", "R189.2"),
    ("I2C_SDA", "end:U78", "at:R189"), ("I2C_SCL", "end:U78", "at:U66"),
]
COMPLETE = sorted(["PD1_COMP", "PD2_COMP", "ACC_TRIG", "ACC_TRIG_THR", "ACC_TRIG_FB",
                   "ACC_CLAMP_FB", "ACC_CLAMP_LVL", "ACC_CLAMP_OUT", "ACC_CLAMP_VN",
                   "I2C_SCL", "I2C_SDA", "USB_DP_PI", "USB_DM_PI"]
                  + hub2.COMPLETE + probe_sync.COMPLETE)
NETS = COMPLETE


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


# Stage 11's K-33 at U11/U73 (ruling 117) joins PD2_COMP_BUF and PD1_COMP_BUF, U11's pins 11 and
# 12, to U73's 17 and 18. U73 stands west of U11 with its outputs facing U11's inputs: west along
# the two rows on B.Cu, under U11, to vias in the gap between the two parts, and up it to the pins.
# This stage keeps out of both: B.Cu over the two rows, F.Cu over the gap beside them, each
# K33_KEEP_MARGIN past the rows (a via's radius, N-16's 0.2 mm and half a track); no via in either.
K33_LEGS = ("PD2_COMP_BUF", "PD1_COMP_BUF")
K33_KEEP_MARGIN = 0.6


def k33_keep():
    """([Area] no track enters, [Area] no via goes in): the K-33 ways at U11/U73 (above)."""
    from hardware.gen.route.search import rect_area
    a = [placed.at(f"U11.{n}") for n in range(11, 15)
         if placed.pad(f"U11.{n}").net in K33_LEGS]
    b = [placed.at(f"U73.{n}") for n in range(11, 19)
         if placed.pad(f"U73.{n}").net in K33_LEGS]
    assert len(a) == len(b) == 2, (a, b)
    m = K33_KEEP_MARGIN
    gap = placed.box("U73.17")[2], placed.box("U11.9")[0]
    assert 1.0 < gap[1] - gap[0] < 3.0, gap
    y0, y1 = min(q[1] for q in a) - m, max(q[1] for q in a) + m
    yt = min(q[1] for q in b) - m
    row, col = (gap[0], y0, placed.box("U11.11")[0], y1), (gap[0], yt, gap[1], y1)
    allc = chk.COPPER_LAYERS
    return ([rect_area(*row, (B,)), rect_area(*col, (F,))],
            [rect_area(*row, allc), rect_area(*col, allc)])


# C32's ground pin: its way to the plane stands between BARCODE_HB_LED's via (stage 7's) and U14's
# rail via. With a via of this stage beside it the DGND pour reached it through 1.49 mm (S-8: 2.0).
C32_KEEP = (-1.7, -2.9, 1.7, 0.7)     # from C32.2's centre


def c32_keep():
    """[Area] this stage lays no via in: round C32's ground way (above)."""
    from hardware.gen.route.search import rect_area
    x, y = placed.at("C32.2")
    a, b, c, d = C32_KEEP
    return [rect_area(x + a, y + b, x + c, y + d, chk.COPPER_LAYERS)]


def mcu_keep():
    """The field round U78 that its other pins leave through, on both outer layers: from the I2C
    stubs' far ends to MCU_FIELD past its courtyard. The two lines leave from the stubs' ends."""
    from hardware.gen.route.search import rect_area
    x0, y0, x1, y1 = placed.footprint("U78").crtyd
    m = MCU_FIELD
    return [rect_area(mcu_ends()["I2C_SDA"][1] + 0.15, y0 - m, x1 + m, y1 + m, (F, B))]


RCEXT_M = 1.0


def rcext_keep():
    """Ruling 194 (j): BGT_RCEXT, the monostable's timing node, sits between R379, C291 and U69,
    beside J7's pins 18 (STIM_TRIG) and 22 (ACC_TRIG). No track of this stage passes through their
    field or within RCEXT_M of its pads on either outer layer, and none runs on F.Cu between it and
    those two pins, so ACC_TRIG leaves its pin on L6."""
    from hardware.gen.route.search import rect_area
    b = [placed.box(k) for k in ("R379.2", "C291.1", "U69.7")]
    j = [placed.box(k) for k in ("J7.18", "J7.22")]
    y0, y1 = min(q[1] for q in b) - RCEXT_M, max(q[3] for q in b) + RCEXT_M
    x1 = max(q[2] for q in b) + RCEXT_M
    return [rect_area(min(q[0] for q in b) - RCEXT_M, y0, x1, y1, (F, B)),
            rect_area(j[0][0] - RCEXT_M, min(y0, j[0][1] - RCEXT_M), x1,
                      max(y1, j[1][3] + RCEXT_M), (F,))]


# Later stages' signal pads that this stage's legs would wall in, with the ways reserved for them
# ({pad: (net, width, points, via)}): none on the fiber board. Stages 11 and 12 read it.
PROTECT: list = []
PROTECT_WAYS: dict = {}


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
    from hardware.gen.route.search import Copper, route_connection
    from hardware.gen.route.stages import plane_ways
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages import s11_remaining_digital as s11
    from hardware.gen.route.stages.s04_barrier_parts import LINES, IntanLine
    say = print
    P = {p.key: p for p in ctx.grid.pads}
    t0 = time.time()
    k33, k33_v = k33_keep()
    avoid = s7.walls() + s7.pour_keep() + site_keep() + protect_ways(ctx) + k33 + rcext_keep()\
        + mcu_keep()

    def via_avoid(net):
        return s9.no_via(net) + k33_v
    fan, fan_keep = u11_keep(ctx)
    # stage 12's rail and ground ways, planned together as it lays them, held as copper
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    line.add_fences(sorted(LINES))

    def with_fan(net, k):
        return [a for a in fan_keep(net)[k]]
    held, _alone, none = plane_ways.lay(
        ctx, plane_ways.fills(ctx), line, plane_ways.todo(ctx), first=s9.HOLD_FIRST, say=say,
        avoid=lambda net: s11.on_inner(s7.walls() + site_keep() + k33) + with_fan(net, 0),
        via_avoid=lambda net: via_avoid(net) + with_fan(net, 1))
    say(f"  {len(held)} plane pads' ways held, none for {sorted(p.key for p in none)} "
        f"({time.time() - t0:.0f} s)", flush=True)

    def lay(path):
        ctx.result.add_path(path)
        ctx.grid.add_copper(ctx.result)

    def term(key, net):
        if key == "cu":
            return Copper(net, layers=(F, B))
        if key.startswith("at:"):
            ps = [q for q in ctx.grid.pads if q.ref == key[3:]]
            return Copper(net, layers=(F, B), clip=(min(q.bbox[0] for q in ps) - 1.5,
                                                    min(q.bbox[1] for q in ps) - 1.5,
                                                    max(q.bbox[2] for q in ps) + 1.5,
                                                    max(q.bbox[3] for q in ps) + 1.5))
        if key.startswith("end:"):
            la, x, y = mcu_ends()[net]
            return Copper(net, layers=(la,), clip=(x - 0.05, y - 0.05, x + 0.05, y + 0.05))
        return P[key]

    for net, a, b in LEGS:
        if b in P and not a.startswith(("at:", "end:")) and _pad_has_cu(ctx, P[b]):
            say(f"  {net} {a}-{b}: already joined", flush=True)
            continue
        t = time.time()
        keep, vkeep = fan_keep(net)
        path = route_connection(ctx.grid, net, [term(a, net)], [term(b, net)], (F, B),
                                avoid=avoid + keep,
                                via_avoid=via_avoid(net) + c32_keep() + vkeep,
                                layer_cost=LONG_COST if (net, a, b) in LONG else None)
        say(f"  {net} {a}-{b}: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s", flush=True)
        if path is None:
            ctx.failed.setdefault(net, []).append(f"{a}-{b}")
            continue
        lay(path)
    say(f"stage 10: {time.time() - t0:.0f} s, {len(ctx.failed)} nets failed", flush=True)
    plane_ways.clear(ctx, held)
    # a via the engine put in its own plated pad's ring goes: JLCPCB's pad hole-to-hole
    # 0.45 mm (pad_vias.py, fab fix round 1)
    from hardware.gen.route.stages.pad_vias import drop_pad_vias
    drop_pad_vias(ctx, say)
    undouble(ctx, say)
    # the escape probe (stages 4 to 9's): no later stage's pad walled off
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    # (stage 7's PRE_STUCK: the DACs' rail pins that no stage before it could reach either)
    stuck = line.probe() + [k for k in probe_near(ctx, line) if k not in s7.PRE_STUCK]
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
PROBE_NEAR = 3.0
PROBE_TRACK = 5.0
# U11's output pins with no fan-out way (u11_fanout) before any copper of this stage: none.
PRE_STUCK: frozenset = frozenset()


# Stage 11's U11 fan-out (rev A's plan, s11 U11_Y and TPC_PLAN): each output pin leaves on an F.Cu
# stub straight out of its pad to a via, the panel nets' neighbours on opposite sides (N-13's
# 0.6 mm holds between two U11 nets' tracks): 11, 12, 14, 16 and 18 into the body ("i"), 15, 17
# and 19 away from it ("o"), 13 either way. {pin: sides}
U11_FAN = {11: "i", 12: "i", 13: "oi", 14: "i", 15: "o", 16: "i", 17: "o", 18: "i", 19: "o"}
U11_FAN_MIN, U11_FAN_MAX, U11_FAN_STEP = 0.9, 4.0, 0.05     # the via's offset from the pad
# the via's centre off the pad's own level, where there is no way at that level: pin 16's, by
# stage 7's ACC_TRIG on L3, 0.575 mm north of the pin's level (0.6 is the least)
U11_FAN_JOG = (0.05, -0.05, 0.1, -0.1)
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
    body = 1 if P["U11.1"].at[0] > P["U11.11"].at[0] else -1      # the way into U11's body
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

        def at(m, x, y=y0):
            return bool(m[grid.iy(y) - box[1], grid.ix(x) - box[0]])

        def find(dys):
            best = None
            for side in sides:
                sgn = body if side == "i" else -body
                n = int(round((U11_FAN_MAX - U11_FAN_MIN) / U11_FAN_STEP))
                for k in range(n + 1):
                    xv = x0 + sgn * (U11_FAN_MIN + k * U11_FAN_STEP)
                    cells = range(grid.ix(min(x0, xv)), grid.ix(max(x0, xv)) + 1)
                    if any(trk_f[grid.iy(y0) - box[1], c - box[0]] for c in cells):
                        break                       # the stub is walled: farther is too
                    y = next((y for y in (y0 + d for d in dys) if not at(vblk, xv, y)
                              and not at(trk_b, xv, y) and not at(trk_f, xv, y)), None)
                    if y is not None:
                        if best is None or abs(xv - x0) < abs(best[0] - x0):
                            best = (_r(xv), _r(y))
                        break
            return best
        best = find((0.0,)) or find(U11_FAN_JOG)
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
