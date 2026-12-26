"""Stage 7 (task R8; rev B, task 9; re-cut by task 11 for the four-sided fiber board): the
split crossings, routing-brief §3 step 7.

Every net G-11 allows across the AGND/DGND split crosses it once (G-10), on an outer layer
(ruling 188 (a): agnd_dgnd_gap keeps In1 to In4 clear at x 231.5 to 232.5 from the Intan band
down, so L3 and L4 cannot cross there), in one corridor beside NT1, y 74 to 126 with no gap
over 5 mm. The corridor, north to south: A_ACC_CAM on L1 (74.15) with J59's shell beside
it on L1 (75.35, ruling 191); stage 3's FAN_12V_RAW; J45's trio on L6, lever, sense, button
at 1.25 mm (82.9, 84.15, 85.4); +12V on L6 (88.9); ACC_TRIG (93.5); stage 3's P5_RAW; +3V3, I2C_SCL,
I2C_SDA, LINK_VALID on L1 (98.9 to 112.0); PD1_COMP_PFI on L6 (116.0, K-21). The two AGND
traces are their signals' returns, set aside by G-10 (ruling 187 (b)). The package nets
cross under their straddlers (ruling 179 (b), (c)): each DAC's DAC_RST_N, DAC_FAULT and DVDD
(+5V_FIB, U116's +5V) on L6 under its body, and U82's +5V_FIB and AADC_FMT on L1 under its
own; nine of them at the DACs.

THE FIXED PIECES (fixed(), hand-planned; arrangement() asserts the parts they were planned
for). A_ACC_CAM and its shell side by side on L1, down the DGND strip's west edge from J59 and
across the split, the shell into L2's AGND by a via 1.1 mm past it (rulings 176 (c) to (e),
191); the trio from vias east of the split, across on L6, and by L3 up the strip to J45, its
sense by L4 round J45's first row into pin 62 (rulings 178 (c), 179 (k)); +12V's via
pair and its L4 run to U2.3 (P-3); each engine net's crossing stub (STUBS: a DGND-side via,
the crossing, an AGND-side end); the DACs' and U82's package crossings; P-16's thermal vias;
and the pairs (below).

THE ENGINE (route()) joins each stub's two ends to a pad of its net on each side: first the
trio's two signals on L1 and L3 to R366 and R367, and A_ACC_CAM on L1 to R278, which stand at
their op-amps' outputs (K-19, ruling 190); then the rest. The split is walled on
every signal layer and the Intan line from the split east (B-17), so nothing crosses twice.
DGND-side legs keep off L1 and L6 over P-16's pours (the user, 2026-12-20:
crossing nets go to the inner layers) and off each DAC's west row's way out.

THE PAIRS (B-17, B-18, ruling 83; pairs()). U32's two buffer outputs into the INA105s' pin 3,
each sense trace from pin 2 beside it, through vias inside the Intan box (In1 is INTAN_GND
there, so the sense meets no AGND pour), across the Intan line on L3, east under the band,
north east of intan_band_right, and east along U32's pin rows to the signal's via between U32's pin
rows (joined along the row on L1) and the sense's via into L2's AGND beside it. A meander
on each sense trace takes up the signal's joins: equal to 0.01 mm.

P-16 (the user, 2026-12-20; zones()). Each PFET tab's drain net (Q10: P5_FUSED, Q9:
P5_FIB_FUSED) poured on L1 and on L6 over the DGND field west of the tabs, Q10's north of
y 110.6 and Q9's south of 111.1, joined by thermal vias beside each tab; at least
P16_MIN_MM2 a tab a layer and P16_MIN_VIAS vias, measured on the built board by stage 7's
test (tests/hardware/test_route_breakout.py, P16_COPPER).

COMPLETE: A_ACC_CAM, A_LEVER_NI, A_BUTTON_NI, the two pairs' signals, PD1_COMP_PFI, AADC_FMT,
DAC_RST_N. DUE: G-10 (whole), B-16, B-18.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402

STAGE = 7
NAME = "split-crossings"
# G-10 but for "every G-11 net crosses" and "one corridor", which need A_PULSE_NI's and A_BREATH_NI's crossings: those come with
# stage 10's recorded copper (hub2.py), and that stage makes the whole rule due (ruling 200 (j)). Until then the tests of stages
# 7, 8 and 9 accept those two nets as waiting and no other, and stage 7's measures the corridor of the rest.
DUE = ["G-10/foreign", "G-10/once", "G-10/stretch", "G-10/each-pkg", "B-16", "B-18"]

F, B = "F.Cu", "B.Cu"
L3, L4 = chk.SIGNAL_INNER          # In2.Cu, In3.Cu (ruling 122)
FB = (F, B)
SIGNALS = (F, L3, L4, B)
W = 0.2                 # Default
W_AN = 0.25             # ANALOG: A_ACC_CAM, the trio, A_PDn_NI_BUF, and their AGND traces
W_RAIL = 0.4            # RAIL_BRANCH (N-6): +12V, +3V3, +5V_FIB, +5V
VIA = {"size": 0.6, "drill": 0.3}
SPLIT_X = chk.SPLIT_X
LINE_Y = chk.INTAN_LINE_Y


def _r(v):
    return round(v, 4)


def _t(net, *pts, layer=F, width=W):
    q = [[_r(p[0]), _r(p[1])] for p in pts]
    q = [p for k, p in enumerate(q) if k == 0 or p != q[k - 1]]
    return {"track": {"net": net, "layer": layer, "width": width, "pts": q}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


def _at(key):
    return placed.at(key)


def _box(key):
    return placed.box(key)


def _len(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def _near(a, b, tol=0.02):
    return abs(a - b) <= tol


# ---- the corridor's hand-planned crossings ------------------------------------------------
ACC_X = 215.5                       # down the DGND strip's west edge (ruling 176 (d))
ACC_Y = 73.0                        # A_ACC_CAM east, south of the Intan band (task 11c: 0.1
#                                     north of task 11's 73.1, so the shell clears C148.2)
ACC_DIP = (232.05, 74.2)            # its V's foot, just east of the split: the corridor
#                                     starts at y 74 (G-10)
ACC_END = (232.75, 73.5)            # the fixed piece's end; the engine takes it on to R278.2
# Task 11c (ruling 191, amending 187): R278 and R366 have left the corridor's north end (K-19
# put each at its op-amp's output), so J59's shell is back on L1 beside A_ACC_CAM, as ruling
# 176 (c) to (e) laid it: SHELL_D off its centre line (N-13's 0.6 mm edge to edge, plus the
# two half widths), on its outer side (west, then south), and into L2's AGND by one via on
# the shell's diagonal past the split. C148.2 (FAN_RTN, top 74.275) stands 0.3 mm south of
# the shell's run at ACC_Y + SHELL_D.
SHELL_D = 0.85
SHELL_VIA_X = 233.1                 # 1.1 mm past the split (176 (d): within 3), clear of
#                                     agnd_dgnd_gap's In1 to In4 keep-out (x <= 232.5)


def acc_cam() -> list[dict]:
    """A_ACC_CAM (L1, ANALOG) to just past the split, and J59's shell beside it on L1 (AGND,
    ANALOG width) to its via into L2's AGND. The engine joins ACC_END to R278.2 on L1."""
    j1, j2 = _at("J59.1"), _at("J59.2")
    y0 = _box("J59.1")[3] + 1.35                    # below J59's pad row
    dip0 = (ACC_DIP[0] - (ACC_DIP[1] - ACC_Y), ACC_Y)
    sig = [j1, (j1[0], y0), (ACC_X, y0), (ACC_X, ACC_Y), dip0, ACC_DIP, ACC_END]
    off = _offset([(ACC_X, y0), (ACC_X, ACC_Y), dip0, ACC_DIP], SHELL_D)
    sv = (SHELL_VIA_X, off[-1][1] + (SHELL_VIA_X - off[-1][0]))     # on its diagonal
    return [_t("A_ACC_CAM", *sig, width=W_AN),
            _t("AGND", j2, (off[0][0], j2[1]), *off[1:], sv, width=W_AN),
            _v("AGND", *sv)]


# +12V north on L4, west of U2.1 (the Intan slot's keep-out is 0.64 mm east of U2.1)
X12_L4 = 226.8


def rail12() -> list[dict]:
    """+12V from its In4.Cu plane east of the split, across on L6 at y 88.9, and north on L4
    under A_ACC_CAM at right angles (ruling 179 (j)) to U2.3."""
    u3 = _at("U2.3")
    # north-west from the via, parallel to the trio's staircase, and north between stage 3's
    # DGND vias at x 226.5 and 228.4, then to X12_L4 past U2.1
    xg = 227.45
    yg = V12_W[1] - (V12_W[0] - xg)
    return [_v("+12V", *V12_E),
            _t("+12V", V12_E, V12_W, layer=B, width=W_RAIL),
            _v("+12V", *V12_W),
            _t("+12V", V12_W, (xg, yg), (xg, 77.6), (X12_L4, 77.6 - (xg - X12_L4)),
               (X12_L4, u3[1] + (u3[0] - X12_L4)), u3, layer=L4, width=W_RAIL)]


# The trio (ruling 179 (k)): lever, sense, button at TRIO_PITCH on L3; across on L6 at
# 1.25 mm (N-13 holds the two signals 0.6 mm from everything on the outer layers)
TRIO_PITCH = 0.65
TRIO_Y = {"A_LEVER_NI": 82.9, "AGND": 84.15, "A_BUTTON_NI": 85.4}      # across, on L6
TRIO_XE = 235.95                    # the vias east of the split (x >= NT1.1 + 0.95)
# the vias west of it, a 45-degree staircase south-west of NT1.2 (the DGND side's only via
# room for the panel nets there, between NT1.2, D44's DGND copper and stage 3's L6)
TRIO_VW = {"A_LEVER_NI": (228.8, 84.45), "AGND": (229.9, 85.7),
           "A_BUTTON_NI": (231.0, 86.35)}      # each signal's crossing straight, at its row:
#                                     G-10 reads the sense between them within 1.5 mm
TRIO_X0 = 227.6                     # west of the vias, the three at TRIO_PITCH on L3
TRIO_COL = 222.55                   # the sense trace's column up the DGND strip
TRIO_JOG = (28.0, 0.35)             # north of stage 4's vias at x 221 (y 29.3, 30.3), the
#                                     column steps west by 0.35 mm: U65.7's way out west
#                                     takes a via at x 223.6 (the escape probe)
TRIO_TOP = 19.05                    # its row west across x = 213 (B-24: y 18 to 20)
TRIO_CH = 1.0                       # the sense trace's 45-degree corners
SENSE_VIA_J45 = (203.0, TRIO_TOP)   # the sense trace to L4, round J45's rows to pin 62
SENSE_L4_Y = 3.6                    # north of J45's first row (y 4.4)
LEVER_X_J45 = 201.6                 # the lever north beside J45's last column (x <= 200.66)


def _offset(pts, d):
    """A polyline offset by d to its right (y down: heading +x, right is +y), mitred."""
    out = []
    n = len(pts)
    for i in range(n):
        nrm = []
        for a, b in ([(pts[i - 1], pts[i])] if i > 0 else []) + \
                    ([(pts[i], pts[i + 1])] if i < n - 1 else []):
            L = math.dist(a, b)
            nrm.append((-(b[1] - a[1]) / L, (b[0] - a[0]) / L))
        if len(nrm) == 1:
            (nx, ny), k = nrm[0], 1.0
        else:
            nx, ny = nrm[0][0] + nrm[1][0], nrm[0][1] + nrm[1][1]
            m = math.hypot(nx, ny)
            nx, ny = nx / m, ny / m
            k = 1.0 / (nx * nrm[0][0] + ny * nrm[0][1])
        out.append((pts[i][0] + d * k * nx, pts[i][1] + d * k * ny))
    return out


def _chamfer(pts, c):
    """Each inner corner of a polyline cut at 45 degrees, c along each side."""
    out = [pts[0]]
    for a, b, e in zip(pts, pts[1:], pts[2:]):
        u = ((a[0] - b[0]) / math.dist(a, b), (a[1] - b[1]) / math.dist(a, b))
        v = ((e[0] - b[0]) / math.dist(e, b), (e[1] - b[1]) / math.dist(e, b))
        out += [(b[0] + c * u[0], b[1] + c * u[1]), (b[0] + c * v[0], b[1] + c * v[1])]
    return out + [pts[-1]]


def trio_dgnd():
    """The sense trace's L3 centreline on the DGND side, from TRIO_X0 to J45, and the two
    signals beside it (the lever on its right, north then east; the button on its left)."""
    ys = TRIO_VW["AGND"][1]
    jy, jd = TRIO_JOG
    col = TRIO_COL - jd
    sense = _chamfer([(TRIO_X0, ys), (TRIO_COL, ys), (TRIO_COL, jy + jd), (col, jy),
                      (col, TRIO_TOP), (SENSE_VIA_J45[0] + 1.0, TRIO_TOP)], TRIO_CH)
    # the jog's two corners are 45 degrees already: keep them, not their chamfers
    k = sense.index((TRIO_COL, jy + jd + TRIO_CH))
    sense = sense[:k + 1] + [(TRIO_COL, jy + jd), (col, jy)] + sense[k + 4:]
    return sense, _offset(sense, TRIO_PITCH), _offset(sense, -TRIO_PITCH)


def trio() -> list[dict]:
    out = []
    # east of the split: each signal's L6 crossing ends in a via at TRIO_XE, which the engine
    # joins to its resistor (task 11c: R366 and R367 stand at U119's outputs, K-19)
    # across on L6, from the east vias west and down at 45 degrees to the staircase
    for n, y in TRIO_Y.items():
        vw = TRIO_VW[n]
        d = vw[1] - y
        out += [_v(n, TRIO_XE, y),
                _t(n, (TRIO_XE, y), (vw[0] + d, y), vw, layer=B, width=W_AN),
                _v(n, *vw)]
    # west of the staircase, on L3: the three close to the pitch at 45 degrees
    sense, lever, button = trio_dgnd()
    vl, vs, vb = (TRIO_VW[n] for n in ("A_LEVER_NI", "AGND", "A_BUTTON_NI"))
    d = vs[1] - TRIO_PITCH - vl[1]
    out.append(_t("A_LEVER_NI", vl, (vl[0] - d, vl[1] + d), *lever, layer=L3, width=W_AN))
    out.append(_t("AGND", vs, *sense, layer=L3, width=W_AN))
    d = vb[1] - vs[1] - TRIO_PITCH
    out.append(_t("A_BUTTON_NI", vb, (vl[0] + 0.1 + d, vb[1]), (vl[0] + 0.1, vb[1] - d),
                  *button, layer=L3, width=W_AN))
    # at J45: the lever north beside its last column into pin 68, the button into pin 33
    # from the south, the sense trace by L4 round the first row into pin 62
    le, be = lever[-1], button[-1]
    p68, p33, p62 = _at("J45.68"), _at("J45.33"), _at("J45.62")
    out.append(_t("A_LEVER_NI", le, (LEVER_X_J45 + 0.5, le[1]), (LEVER_X_J45, le[1] - 0.5),
                  (LEVER_X_J45, p68[1]), p68, layer=L3, width=W_AN))
    out.append(_t("A_BUTTON_NI", be, (p33[0] + 0.5, be[1]), (p33[0], be[1] - 0.5), p33,
                  layer=L3, width=W_AN))
    sv = SENSE_VIA_J45
    out += [_t("AGND", sense[-1], sv, layer=L3, width=W_AN), _v("AGND", *sv),
            _t("AGND", sv, (sv[0], SENSE_L4_Y), (p62[0], SENSE_L4_Y), p62, layer=L4,
               width=W_AN)]
    return out


# ---- the engine nets' crossing stubs --------------------------------------------------------
# net: (layer across, y, the DGND-side via, the AGND-side end, an AGND-side via or None).
# Each crosses x = SPLIT_X once, here, and the engine joins its two ends with the split
# walled (route()), so nothing crosses twice. X_E: the AGND-side ends, east of the gap; X_W:
# the vias, west of it.
X_E = 232.75
X_W = 229.55            # between Q10/Q9 (x <= 228.9) and stage 3's L6 P5_FIB_FUSED (x >= 230.1)
STUBS = {
    "ACC_TRIG": (F, 93.5, (226.75, 93.5), (232.85, 93.5), (232.85, 93.5)),   # between F4's pads
    "+3V3": (F, 98.9, (X_W, 98.9), (X_E, 98.9), None),
    "I2C_SCL": (F, 103.3, (X_W, 103.3), (X_E, 103.3), None),
    "I2C_SDA": (F, 107.7, (X_W, 107.7), (X_E, 107.7), None),
    "LINK_VALID": (F, 112.0, (X_W, 112.0), (X_E, 112.0), None),
    # K-21: on AGND, L6 only; its DGND via 0.65 mm off Q9's tab (N-13)
    "PD1_COMP_PFI": (B, 116.0, (229.85, 116.0), (X_E, 116.0), None),
}
# +12V's crossing on L6 at y 88.9 (rail12()), the trio's above it
V12_E = (235.8, 88.9)               # in +12V's In4.Cu plane, between NT1's AGND copper and J1
V12_W = (231.0, 88.9)               # west of the gap, north of stage 3's L6 P5_FIB_FUSED


def stubs() -> list[dict]:
    out = []
    for net, s in STUBS.items():
        lay, y, vw, end, ve = s
        w = W_RAIL if net == "+3V3" else W
        out += [_v(net, *vw), _t(net, vw, (vw[0] + 0.3, y), end, layer=lay, width=w)]
        if ve:
            out.append(_v(net, *ve))
    return out


# ---- the package crossings (ruling 179 (b), (c)) ---------------------------------------------
DACS = {"U80": 0.0, "U81": 13.0, "U116": 26.0}    # each DAC's y offset from U80
DVDD_CAP = {"U80": "C192", "U81": "C197", "U116": "C269"}
RST_X, FAULT_X = 236.83, 237.26     # each line's run north from its pin's outer end
RST_VIA = (236.55, 143.5)           # north of the pin-1 edge (U80's frame)
FAULT_VIA = (FAULT_X, 142.75)       # north of RST's, 0.215 mm off C200.2
DVDD_VIA_X = 239.05                 # east of the 100 nF's rail pad
DVDD_L6_Y = 144.45                  # DVDD's L6 run, between RST's and the thermal lands
RST_VIA_W = (230.75, 143.5)         # the DGND side: beside R284.1
FAULT_VIA_W = (230.75, 142.25)
DVDD_VIA_W = (231.0, DVDD_L6_Y)     # north-west of pin 9, clear of the west row's way out


def dacs() -> list[dict]:
    out = []
    for u, dy in DACS.items():
        rst, flt = _at(f"{u}.32"), _at(f"{u}.31")
        rv, fv = (RST_VIA[0], RST_VIA[1] + dy), (FAULT_VIA[0], FAULT_VIA[1] + dy)
        rw, fw = (RST_VIA_W[0], RST_VIA_W[1] + dy), (FAULT_VIA_W[0], FAULT_VIA_W[1] + dy)
        out += [_t("DAC_RST_N", rst, (RST_X, rst[1]), (RST_X, rv[1] + 0.28), rv),
                _v("DAC_RST_N", *rv),
                _t("DAC_RST_N", rv, rw, layer=B),
                _v("DAC_RST_N", *rw)]
        out += [_t("DAC_FAULT", flt, (FAULT_X, flt[1]), fv),
                _v("DAC_FAULT", *fv),
                _t("DAC_FAULT", fv, (fw[0] + 0.5, fv[1]), fw, layer=B),
                _v("DAC_FAULT", *fw)]
        cap = _at(f"{DVDD_CAP[u]}.1")
        net = placed.pad(f"{DVDD_CAP[u]}.1").net
        dv = (DVDD_VIA_X, cap[1])
        dw = (DVDD_VIA_W[0], DVDD_VIA_W[1] + dy)
        yl = DVDD_L6_Y + dy
        out += [_t(net, cap, dv, width=W_RAIL), _v(net, *dv),
                _t(net, dv, (dv[0] - (dv[1] - yl), yl), dw, layer=B, width=W_RAIL)]
        if net == "+5V":                # U116's: down to the In4.Cu +5V plane; the others'
            out.append(_v(net, *dw))    # L6 run is the engine's to go on from

    # U80's RST into R284.1 (U81's and U116's are the engine's, to it)
    out.append(_t("DAC_RST_N", RST_VIA_W, _at("R284.1")))
    return out


U82_VIA_X = 231.0                   # the DGND side, under U82's body
U82_VCC_Y, U82_FMT_Y = 132.7, 135.6     # between the pin rows (y 131.875 and 136.125)


def u82() -> list[dict]:
    p3, p12 = _at("U82.3"), _at("U82.12")
    return [_t("+5V_FIB", p3, (p3[0], U82_VCC_Y), (U82_VIA_X, U82_VCC_Y), width=W_RAIL),
            _v("+5V_FIB", U82_VIA_X, U82_VCC_Y),
            _t("AADC_FMT", p12, (p12[0], U82_FMT_Y), (U82_VIA_X, U82_FMT_Y)),
            _v("AADC_FMT", U82_VIA_X, U82_FMT_Y)]


# ---- the pairs (B-17, B-18; ruling 83) -------------------------------------------------------
# Each of U32's two buffer outputs into its INA105's pin 3, its AGND sense trace from pin 2
# beside it. Both leave the INA105 by F stubs to vias inside the Intan box (In1 there is
# INTAN_GND, so the sense trace meets no AGND pour), cross the Intan line on L3, run east
# under the band, north up lanes east of intan_band_right (x 287.75), and east along U32's
# pin rows: the signal to a via between U32's pin rows and an F stub into its first pin, joined
# along the row on F; the sense trace to a via in L2's AGND within 5 mm of U32 (B-18's "taken
# at the source"). A_PD1 (U39, the farther west) is the outer pair, A_PD2 inside it, so the
# two never cross; in each pair the sense trace is the outer line (west at the INA105).
# The sense trace is shorter by the signal's joins at U32; a meander on it takes up the
# difference to 0.01 mm.
PAIR_VIA_Y = 68.0                   # inside the Intan box, north of band_back's via ban
PAIR_RUN = {"A_PD2_NI_BUF": 72.5, "A_PD1_NI_BUF": 73.8}      # the signals' runs east
PAIR_LANE = {"A_PD2_NI_BUF": 288.6, "A_PD1_NI_BUF": 289.9}   # their lanes north
PAIR_PITCH = 0.65
PAIR_CH = 1.0
PAIR_VIA_X = 297.0                  # the signal's via between U32's pin rows
PAIR_SENSE_X = 296.0                # the sense trace's via, 0.3 mm off U32's west row
PAIRS = {"A_PD1_NI_BUF": ("U39", "U32.8"), "A_PD2_NI_BUF": ("U41", "U32.13")}


def _pair_joins(net):
    """F joins along U32's row to the rest of the signal's pads."""
    if net == "A_PD1_NI_BUF":
        p8, p9, c, r = _at("U32.8"), _at("U32.9"), _at("C49.2"), _at("R84.1")
        return [[p8, p9], [p8, c], [c, (r[0] - 0.55, c[1]), (r[0], c[1] + 0.55), r]]
    p13, p14, c, r = _at("U32.13"), _at("U32.14"), _at("C51.2"), _at("R85.1")
    return [[p13, p14], [p13, c], [p14, (r[0] - 0.65, p14[1]), (r[0], p14[1] - 0.65), r]]


def pair_paths() -> dict:
    """net: (signal L3 pts, sense L3 pts, signal stub, sense stub, joins, bump depth)."""
    out = {}
    c = PAIR_CH
    for net, (ina, first) in PAIRS.items():
        p3, p2 = _at(f"{ina}.3"), _at(f"{ina}.2")
        pin = _at(first)
        ys, xs = PAIR_RUN[net], PAIR_LANE[net]
        yn, xn = ys + PAIR_PITCH, xs + PAIR_PITCH
        sig = [(p3[0], PAIR_VIA_Y), (p3[0], ys - c), (p3[0] + c, ys), (xs - c, ys),
               (xs, ys - c), (xs, pin[1] + c), (xs + c, pin[1]), (PAIR_VIA_X, pin[1])]
        top = pin[1] + PAIR_PITCH
        sense = [(p2[0], PAIR_VIA_Y), (p2[0], yn - c), (p2[0] + c, yn), (xn - c, yn),
                 (xn, yn - c), (xn, top + c), (xn + c, top)]
        stub_s = [p3, (p3[0], PAIR_VIA_Y)]
        stub_n = [p2, (p2[0], PAIR_VIA_Y)]
        joins = _pair_joins(net)
        L_sig = _len(stub_s) + _len(sig) + _len([(PAIR_VIA_X, pin[1]), pin]) \
            + sum(_len(j) for j in joins)
        L_sense0 = _len(stub_n) + _len(sense + [(PAIR_SENSE_X, top)])
        depth = (L_sig - L_sense0) / 2          # one square bump: 2 x depth longer
        if net == "A_PD1_NI_BUF":
            # south off the run under the band, away from every other line
            bx = 280.0
            i = 3
            sense = sense[:i] + [(bx, yn), (bx, yn + depth), (bx + 1.0, yn + depth),
                                 (bx + 1.0, yn)] + sense[i:]
        else:
            # south off the run west under U32, between A_PD2's and A_PD1's rows
            bx = xn + c + 1.0
            sense = sense + [(bx, top), (bx, top + depth), (bx + 1.0, top + depth),
                             (bx + 1.0, top)]
        sense = sense + [(PAIR_SENSE_X, top)]
        out[net] = (sig, sense, stub_s, stub_n, joins, depth, L_sig)
    return out


def pairs() -> list[dict]:
    out = []
    for net, (sig, sense, stub_s, stub_n, joins, _d, _L) in pair_paths().items():
        pin = _at(PAIRS[net][1])
        out += [_t(net, *stub_s, width=W_AN), _v(net, *sig[0]),
                _t(net, *sig, layer=L3, width=W_AN), _v(net, *sig[-1]),
                _t(net, sig[-1], pin, width=W_AN)]
        out += [_t(net, *j, width=W_AN) for j in joins]
        out += [_t("AGND", *stub_n, width=W_AN), _v("AGND", *sense[0]),
                _t("AGND", *sense, layer=L3, width=W_AN), _v("AGND", *sense[-1])]
    return out


# ---- P-16: the PFETs' drain copper (the user, 2026-12-20) ----------------------------------
# Each tab's thermal vias, beside it (N-16: 0.2 mm off every SMD pad, the tab's own too), each
# joining the tab's L1 pour to its L6 pour. Stage 3's three by each tab count with them: Q10's
# row north of its tab between its pins (y 101.7), Q9's between its pins (y 114.06). So each
# tab counts 12: stage 3's 3 and stage 7's 9 (fix round 1). P16_MIN_VIAS, 9, is the
# controller's [engineering judgment] (a 3 x 3 field under each tab), not P-16's text.
P16_X_WEST = 222.55                 # west of both tabs (x 223.1), east of C6, TP24 and R341
P16_VIAS = {
    "P5_FUSED": [(P16_X_WEST, y) for y in (103.0, 104.0, 105.0, 106.0, 107.0, 108.0)]
    + [(229.45, 104.5), (229.45, 105.5), (229.45, 106.5)],          # between the stubs' vias
    "P5_FIB_FUSED": [(P16_X_WEST, y) for y in (116.0, 117.0, 118.0, 119.0, 120.0, 121.0)]
    + [(x, 122.25) for x in (224.4, 226.0, 227.6)],                   # south of Q9's tab
}
P16_MIN_MM2 = 645.0                 # 1 in2 a tab a layer (the user, 2026-12-20)
P16_MIN_VIAS = 9
# The pours: each tab's net over the DGND field west of it, Q10's north of y P16_SPLIT and
# Q9's south of it, from x P16_X0 to the split's west side; on L6 west to the barcode
# family's diagonal (stage 6) and north to its run at y 93.1; on L1 north to the NI band
# (y 91.25), south to y 126.3 (H8, J18, U66 below). The fill keeps every rule (a pour gives
# way to tracks), and a later stage's track across a pour costs it area: stage 7's test
# measures the built board.
P16_X0 = 160.0
P16_SPLIT = (110.6, 111.1)          # Q10's south edge, Q9's north edge
# east of the tabs: L1 to 230.3, so the three vias at x 229.45 (edge 229.75) stand inside the
# L1 pour (fix round 1: at 229.35 their centres were outside it and none counted), short of
# the split's In1-In4 keep-out (231.5); L6 short of stage 3's L6 at x 230.6
P16_E_F, P16_E_B = 230.3, 229.95
P16_DIAG = 281.0                    # L6: x + y >= this (stage 6's diagonal is x + y ~ 277.3)
P16_DIAG2 = 276.5                   # south of y 100.65, its other run (x + y = 274.4)


def p16_vias() -> list[dict]:
    return [_v(net, *xy) for net, xys in P16_VIAS.items() for xy in xys]


def _zone(net, layer, outline, name):
    return {"net": net, "layer": layer, "outline": [[_r(x), _r(y)] for x, y in outline],
            "priority": 0, "connect": "solid", "min_width": 0.25, "clearance": 0.2,
            "name": name}


def zones() -> list[dict]:
    n, s = P16_SPLIT
    yb_n = 93.55                    # L6: south of the barcode family's run at y 93.1
    yf_n = 91.75                    # L1: south of the NI band (y 91.25)
    y_s = 126.3
    out = [
        _zone("P5_FUSED", F, [(P16_X0, yf_n), (P16_E_F, yf_n), (P16_E_F, n), (P16_X0, n)],
              "Q10 drain, L1 (P-16)"),
        _zone("P5_FIB_FUSED", F, [(P16_X0, s), (P16_E_F, s), (P16_E_F, y_s), (P16_X0, y_s)],
              "Q9 drain, L1 (P-16)"),
        _zone("P5_FUSED", B, [(P16_DIAG - yb_n, yb_n), (P16_E_B, yb_n), (P16_E_B, n),
                              (max(P16_X0, P16_DIAG - n), n)], "Q10 drain, L6 (P-16)"),
        _zone("P5_FIB_FUSED", B, [(P16_DIAG2 - s, s), (P16_E_B, s), (P16_E_B, y_s),
                                  (P16_DIAG2 - y_s, y_s)], "Q9 drain, L6 (P-16)"),
    ]
    return out


def arrangement() -> None:
    """The part arrangement fixed() was planned for (task 11: a hand-planned piece written
    in a part's old frame routes cleanly and shorts). Raises AssertionError if it moved."""
    def near(key, xy, tol=0.02):
        a = _at(key)
        assert _near(a[0], xy[0], tol) and _near(a[1], xy[1], tol), (key, a, xy)
    near("J59.1", (222.5, 14.45))
    near("J59.2", (219.96, 14.45))
    # task 11c: the shell's L1 run passes 0.3 mm north of C148.2; the engine's legs end at
    # R278.2, R366.2 and R367.2, each now at its op-amp's output (K-19)
    near("C148.2", (218.5, 74.725))
    near("R278.2", (297.25, 71.425))
    near("R366.2", (247.0, 125.675))
    near("R367.2", (243.675, 136.25))
    near("U2.3", (228.19, 41.66))
    near("J45.68", (199.955, 5.1))
    near("J45.33", (198.685, 10.815))
    near("J45.62", (192.335, 5.1))
    near("U32.8", (299.475, 29.81))
    near("U32.13", (299.475, 23.46))
    near("U39.3", (262.635, 66.475))
    near("U41.3", (271.635, 66.475))
    near("U82.3", (232.325, 131.1375))
    near("U82.12", (232.325, 136.8625))
    near("C120.1", (237.3, 104.5), 0.1)
    for u, dy in DACS.items():
        near(f"{u}.32", (236.3775, 145.25 + dy))
        near(f"{u}.31", (236.3775, 145.75 + dy))
        near(f"{DVDD_CAP[u]}.1", (238.05, 145.725 + dy))
    for key in ("Q9.2", "Q10.2"):
        b = _box(key)
        assert _near(b[0], 223.1) and _near(b[2], 228.9), (key, b)
    # fix round 1: the parts the pieces are planned tightly against
    near("F4.1", (228.5, 94.9875))          # ACC_TRIG's stub at y 93.5 between F4's pads
    near("F4.2", (228.5, 92.0125))
    near("C200.2", (238.5, 142.05))         # FAULT_VIA 0.215 mm off C200.2
    near("C200.1", (238.5, 143.95))
    near("NT1.1", (234.0, 82.0))            # the trio's staircase, south-west of NT1.2
    near("NT1.2", (230.0, 82.0))
    near("D44.1", (218.5, 79.0))            # and north-east of D44's copper
    near("D44.2", (223.5, 79.0))
    near("U65.7", (229.525, 24.875))        # TRIO_JOG: U65.7's way out west
    near("U65.1", (229.525, 17.255))
    near("C49.2", (299.5, 31.725))          # _pair_joins' fixed 0.55 and 0.65 mm offsets
    near("R84.1", (301.175, 34.25))
    near("C51.2", (301.725, 23.5))
    near("R85.1", (301.175, 20.25))
    near("U32.9", (299.475, 28.54))
    near("U32.14", (299.475, 22.19))
    near("R284.1", (229.75, 143.425))       # U80's RST into R284.1
    near("R284.2", (229.75, 145.075))
    near("R285.1", (200.25, 183.675))       # DAC_FAULT's leg to R285.1
    near("R285.2", (200.25, 185.325))
    near("C6.2", (221.5, 102.775))          # P-16's vias at x 222.55, east of C6, TP24, R341
    near("C6.1", (221.5, 101.225))
    near("TP24.1", (220.75, 109.5))
    near("R341.1", (221.575, 112.0))
    near("R341.2", (219.925, 112.0))


def fixed() -> list[dict]:
    arrangement()
    return (acc_cam() + rail12() + trio() + stubs() + dacs() + u82() + p16_vias()
            + pairs())


# ---- the engine's legs ------------------------------------------------------------------------
# Each crossing's two ends taken to a pad of its net, the split walled on every signal layer
# (each net crosses once, at its stub) and the Intan line walled from the split to the Intan
# island's east side (B-17: only the pairs cross it). DGND-side legs keep off F.Cu and B.Cu
# over P-16's pours (the user, 2026-12-20: "crossing nets go to the inner layers").
COMPLETE = sorted(["A_ACC_CAM", "A_LEVER_NI", "A_BUTTON_NI", "A_PD1_NI_BUF", "A_PD2_NI_BUF",
                   "PD1_COMP_PFI", "AADC_FMT", "DAC_RST_N"])
PARTIAL = sorted(["+12V", "ACC_TRIG", "+3V3", "I2C_SCL", "I2C_SDA", "LINK_VALID", "DAC_FAULT",
                  "+5V_FIB", "+5V", "AGND", "P5_FUSED", "P5_FIB_FUSED"])
NETS = COMPLETE + PARTIAL
MAX_POPS = 2_000_000


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in NETS]


def layers(net: str) -> tuple[str, ...]:
    return SIGNALS


def order(nets: list[str]) -> list[str]:
    return []


def walls():
    from hardware.gen.route.search import rect_area
    return [rect_area(SPLIT_X - 0.12, -1.0, SPLIT_X + 0.12, 241.0, SIGNALS),
            rect_area(SPLIT_X, LINE_Y - 0.15, chk.INTAN_X1 + chk.BAND_MM / 2, LINE_Y + 0.15,
                      SIGNALS)]


def pour_keep():
    """F.Cu and B.Cu over P-16's pours: the DGND-side legs pass under them."""
    from hardware.gen.route.search import rect_area
    return [rect_area(P16_X0, 91.75, P16_E_B + 0.3, 126.3, FB)]


def join_keep():
    """F.Cu over R367.1 and U119's pins 6 and 7, from the resistor pad's west edge to the pins'
    far ends: LINK_VALID stays out, so that A_BUTTON_NI_BUF can still be joined there on F.Cu
    with no via (K-19; ruling 191 (b))."""
    from hardware.gen.route.search import rect_area
    b = [_box(k) for k in ("R367.1", "U119.6", "U119.7")]
    return [rect_area(min(q[0] for q in b), min(q[1] for q in b),
                      max(q[2] for q in b), max(q[3] for q in b), (F,))]


def _clip(xy, r=0.35):
    return (xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r)


# (label, net, from, to, side, options). from/to: a pad key, or a point (the net's copper
# there). side "w": DGND side (inner layers under the pours); "e": AGND side.
def legs():
    dy = DACS
    lv = lambda u, v: (v[0], v[1] + dy[u])          # noqa: E731
    return [
        # AGND side. Task 11c: the trio's two signals first, from their vias at TRIO_XE to
        # R366 and R367 at U119 (K-19), preferring L3 (over L2's AGND; N-13 holds them 0.6 mm
        # from everything on the outer layers); then A_ACC_CAM on L1 (ruling 179 (j)) to R278
        # at U37
        ("A_LEVER_NI", (TRIO_XE, TRIO_Y["A_LEVER_NI"]), "R366.2", "e",
         {"layers": (F, L3), "layer_cost": {F: 1.5}}),
        ("A_BUTTON_NI", (TRIO_XE, TRIO_Y["A_BUTTON_NI"]), "R367.2", "e",
         {"layers": (F, L3), "layer_cost": {F: 1.5}}),
        ("A_ACC_CAM", ACC_END, "R278.2", "e", {"layers": (F,)}),
        ("PD1_COMP_PFI", (X_E, 116.0), "J2.38", "e", {"layers": (B,)}),     # K-21
        ("+3V3", (X_E, 98.9), "C120.1", "e", {}),
        ("ACC_TRIG", (232.85, 93.5), "TP22.1", "e", {}),
        ("I2C_SCL", (X_E, 103.3), "U55.2", "e", {}),
        ("I2C_SDA", (X_E, 107.7), "U55.3", "e", {}),
        ("LINK_VALID", (X_E, 112.0), "U88.1", "e", {"avoid": join_keep()}),
        # DGND side
        ("AADC_FMT", (U82_VIA_X, U82_FMT_Y), "R298.1", "w", {}),
        ("DAC_RST_N", lv("U81", RST_VIA_W), RST_VIA_W, "w", {}),
        ("DAC_RST_N", lv("U116", RST_VIA_W), lv("U81", RST_VIA_W), "w", {}),
        ("DAC_FAULT", lv("U81", FAULT_VIA_W), FAULT_VIA_W, "w", {}),
        ("DAC_FAULT", lv("U116", FAULT_VIA_W), lv("U81", FAULT_VIA_W), "w", {}),
        ("DAC_FAULT", lv("U116", FAULT_VIA_W), "R285.1", "w", {}),
        ("+5V_FIB", (U82_VIA_X, U82_VCC_Y), DVDD_VIA_W, "w", {}),
        ("+5V_FIB", lv("U81", DVDD_VIA_W), DVDD_VIA_W, "w", {}),
        ("+5V_FIB", lv("U81", DVDD_VIA_W), "R308.1", "w", {}),
        ("I2C_SCL", (X_W, 103.3), "U66.10", "w", {}),
        ("I2C_SDA", (X_W, 107.7), "U66.9", "w", {}),
        ("+3V3", (X_W, 98.9), "plane", "w", {}),
        ("LINK_VALID", (X_W, 112.0), "R308.2", "w", {}),
        ("PD1_COMP_PFI", (229.85, 116.0), "R223.2", "w", {}),
        ("ACC_TRIG", (226.75, 93.5), "U11.4", "w", {}),
    ]


def dac_keep():
    """West of each DAC's west row (pins 9 to 16), the row's way out to vias: no leg."""
    from hardware.gen.route.search import rect_area
    return [rect_area(228.6, 144.8 + dy, SPLIT_X - 0.12, 149.2 + dy, SIGNALS)
            for dy in DACS.values()]


def plane_3v3():
    """Where +3V3's DGND-side via may stand: inside stage 2's In4.Cu +3V3 polygon (its
    stretch east of x 215.27 to the split, y 111.5 to 139.725), clear of its edges."""
    from hardware.gen.route.search import rect_area
    return rect_area(216.0, 112.3, 230.7, 138.9, SIGNALS)


def route(ctx) -> None:
    from hardware.gen.route.search import Copper, ViaSite, rect_area
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    say = print
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    t0 = time.time()
    plane = plane_3v3()
    for net, a, b, side, opt in legs():
        lay = opt.get("layers", SIGNALS)
        avoid = (walls() + dac_keep() + (pour_keep() if side == "w" else [])
                 + opt.get("avoid", []))
        kw = {"max_pops": MAX_POPS, "avoid": avoid,
              "layer_cost": opt.get("layer_cost",
                                    {L3: 1.3, L4: 1.3} if side == "e" else {F: 1.5, B: 1.5})}
        if net in ("+3V3", "+5V_FIB", "+12V"):
            kw["width"] = W_RAIL
        src = [Copper(net, layers=lay, clip=_clip(a))]
        if b == "plane":
            dst = [ViaSite()]
            kw["via_avoid"] = [rect_area(0.0, 0.0, 320.0, plane.bbox[1], SIGNALS),
                               rect_area(0.0, plane.bbox[3], 320.0, 240.0, SIGNALS),
                               rect_area(0.0, 0.0, plane.bbox[0], 240.0, SIGNALS),
                               rect_area(plane.bbox[2], 0.0, 320.0, 240.0, SIGNALS)]
        elif isinstance(b, str):
            dst = [line.term(b, lay)]
        else:
            dst = [Copper(net, layers=lay, clip=_clip(b))]
        t = time.time()
        p = line.go(f"{net}:{a}-{b}", net, src, dst, lay, **kw)
        say(f"  {net} {a}-{b}: {'ok' if p else 'FAILED'} {time.time() - t:.1f}s")
    for label in line.failed:
        ctx.failed[label] = [label]
    say(f"split crossings: {time.time() - t0:.0f} s, {len(line.failed)} failed")
    for net, v in pair_paths().items():
        say(f"  {net}: {v[6]:.3f} mm, sense bump {v[5]:.3f} mm")
    stuck = line.probe() + [k for k in probe_near(ctx, line) if k not in PRE_STUCK]
    say(f"escape probe: {len(stuck)} pads walled off {stuck}")
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]


PROBE_NEAR = 3.0
PROBE_TRACK = 5.0
# Pads the probe finds walled off on the board of stages 2 to 6 alone, before any copper of
# this stage (measured: no F.Cu way to a via site at any length up to 30 mm), which it probes
# only because this stage's copper comes within PROBE_NEAR of them:
# - each DAC's rail pins 27 (-12V), 28 (+12V) and 30 (+5V_FIB): a 0.4 mm RAIL_BRANCH track
#   cannot leave a 0.5 mm-pitch QFN pad between its neighbours at 0.2 mm clearance (U78's
#   case, stage 12's neck ruling; escape.NECKED does not list them);
# - U11's east row, pins 14 to 19, beside ACC_TRIG's leg into U11.4.
PRE_STUCK = frozenset({f"{u}.{n}" for u in DACS for n in (27, 28, 30)}
                      | {f"U11.{n}" for n in range(14, 20)})


def probe_near(ctx, line) -> list[str]:
    """The shared escape probe (escape.probe_near), for this stage's COMPLETE."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, set(COMPLETE), near=PROBE_NEAR, track=PROBE_TRACK)
