"""Stage 7 (task R8; rev B, task 9): the split crossings, routing-brief §3 step 7.

Every net G-11 allows across the AGND/DGND split crosses it once, in one corridor beside
NT1 (G-10). Rev B's split is x = SPLIT_X (172, ruling 74) from the back edge to the Intan
line, and its corridor is the stretch y = CORRIDOR_Y (16 to 70) beside the star at the
back edge (ruling 75): every crossing lies there, sorted by y with no gap over 5 mm. The
nets are the judge's G11_NETS: the comparator outputs PD1_COMP, PD2_COMP, ACC_TRIG,
CAM_FRAME_EYE, CAM_FRAME_BEH and A_MISC1_COMP, I2C_SCL and I2C_SDA to U55, the frame-time
inputs CAM_FRAME_EYE_CLAMP, CAM_FRAME_BEH_CLAMP and CAM_FRAME_THR into U76,
PD1_COMP_PFI_BUF (R223 at J2), the rails +3V3 to U55 (G-12) and +12V to U2 (P-3), and the
inlet's P5_RAW and FAN_12V_RAW, which stage 3 laid (y 28.08 and 24.3). Rev B has no mux
bank (ruling 83), so rev A's 32 address lines and their bundle are gone with it.

Then B-17 and B-18 (ruling 83): A_PD1_NI_BUF and A_PD2_NI_BUF, U32's two buffer outputs,
into the Intan INA105s' pin 3 (U39, U41), each beside its own AGND sense trace into pin 2,
taken from the AGND pour within 10 mm of U32 and the same length as the signal. These four
traces are the only copper across the Intan line's AGND-facing stretch (y = 120, x 172 to
192). Board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill (N-14), none in or
within 0.2 mm of an SMD pad (N-16). Every point below is read from the placed pads (the
`placed` module); nothing is typed from rev A.

THE PAIRS (pairs(), hand-planned, because B-18's length clause is a hand-balanced sum).
Each signal leaves U32's pin row north (A_PD1_NI_BUF from pin 8, the row's east pin, pin 9
and R84.1 joined along the row; A_PD2_NI_BUF from pin 14, whose way north C75 covers, so it
steps west first, pin 13 joined along the row and R85.1 reached from pin 13 between C75.1
and pin 12), runs north to its lane over the empty AGND field north of the analog rows, west
to its INA105 and south across the line into pin 3. Its sense trace runs beside it the whole
way, one INA105 pin pitch (1.27 mm) inside it, because the INA105's pin 2 is east of its pin
3 (east of it on the drops, south on the lanes, west on the risers), from pin 2 to a via
into the AGND pour west of the signal's riser at U32's pin row (over pin 9 for A_PD1, beside
the step for A_PD2: the "taken from the pour within 10 mm of U32"). The sense trace is the
shorter by the turns and the signal's joins at U32; square bumps on its lane, south, away
from the signal, take up the difference, so the two lengths are equal to 0.01 mm. A_PD1's
lanes are the northern (U39 is the farther west, and A_PD1's span holds A_PD2's), so the
two pairs never cross. Both pairs are ANALOG (0.25 mm), the sense trace too.

THE CROSSINGS (route(), the engine, LEGS). Each crossing net is routed with x = SPLIT_X
walled from the back edge to the Intan line except at its own gate, a 0.8 mm window at the
y GATES gives it, so it crosses exactly once and where the plan says: the gates fill the
corridor from y 20.5 to 69.0 at most 4.4 mm apart, with stage 3's two inlet crossings
among them. On the AGND side a net's pads are joined first (each comparator output to its
pull-up and its test point, TP20 to TP23, ruling 86), inside the comparator field (U54,
U76 and U55, 3.5 mm east of the split, y 41 to 71); then it is taken to its gate inside the
field and on from the gate to its DGND loads, in two searches. No via stands within 2.6 mm
west of the split along the gates (the apron), and each net keeps the other gates' lanes
(2.6 mm west to 1 mm east, 0.45 mm either side) free, so each leaves its gate square before
it turns. The DGND side is planar by the gates' order and the layers: I2C_SCL and I2C_SDA
cross just south of NT3 on F.Cu and run south on F.Cu between J56 and the split to U66,
entering pins 10 and 9 south of the 1.3 mm east of U66's east column that stage 10's USB
pair takes (usb_keep(), task 10, ruling 101); every net south of them crosses on B.Cu, under them; the frame clamps, whose resistors are
at the field's south end but whose loads are at the board's north-west, cross south of the
J7 nets and run north-west on F.Cu (clamp_field(), kept from the other nets) over the nets
north of them, which leave south-west on B.Cu, into the band north of PD1_COMP and
PD1_COMP_PFI_BUF; +12V crosses last, south of the clamps, and runs south under them. As in
rev A, a net is completed (A_MISC1_COMP, PD1_COMP_PFI_BUF, the frame inputs and clamps) or
taken to its nearest DGND load (PD1_COMP to U14.3, PD2_COMP to J7.40, ACC_TRIG to J7.22,
I2C_SCL and I2C_SDA to U66), the rest being the comparator and digital stages' (K-24,
K-29). +3V3 leaves U55's C120 by a via and ends in a via into its DGND plane (In4.Cu, x
154.75 to 171.5), and +12V leaves its AGND plane by a via beside the corridor's south end
and joins stage 4's C9.1-U2.3 copper.

Two zones keep F.Cu free on the DGND side (rev A's "band" and "j7", re-derived from rev
B's pads): band(), between the event buffers U5 to U7 and J7's north row, from 3 mm west of
U5 to 3 mm east of J7, which stage 11's J7 event nets cross north to their buffers on F.Cu,
kept from the clamps and the two nets to U14 (U14 keeps a hole); and j7_zone(), round J7's
rows, kept from the nets that reach J7 and its resistors (R209/R210/C160, R220 and R215
keep a hole each). As in rev A, the J7 nets are not kept out of band(): in rev B they come
from the north-east across it, and about 95 mm of their F.Cu lies in it (task 9 report).
No via stands at the root of +3V3's U5-U7 finger. Then the escape probe of stages 4 and 6.

COMPLETE: A_MISC1_COMP, PD1_COMP_PFI_BUF, the three frame inputs and the two clamps, and
A_PD1_NI_BUF and A_PD2_NI_BUF. Partial: PD1_COMP, PD2_COMP, ACC_TRIG, I2C_SCL, I2C_SDA,
and the plane nets AGND, +3V3 and +12V. DUE: G-10 (whole), B-16, B-18 (the R8 row).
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
DUE = ["G-10", "B-16", "B-18"]

F, B = "F.Cu", "B.Cu"
FB = (F, B)
SIGNALS = (F, *chk.SIGNAL_INNER, B)    # L1, L3, L4 and L6 (ruling 122)
W_AN = 0.25             # ANALOG: A_PDn_NI_BUF, and its AGND sense trace beside it (B-18)
W_RAIL = 0.4            # RAIL_BRANCH (N-6): +3V3 to U55, +12V to U2
VIA = {"size": 0.6, "drill": 0.3}
SPLIT_X = chk.SPLIT_X
LINE_Y = chk.INTAN_LINE_Y


def _r(v):
    return round(v, 4)


def _t(net, *pts, layer=F, width=W_AN):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(p[0]), _r(p[1])] for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


def _at(key):
    return placed.at(key)


def _box(key):
    return placed.box(key)


def _len(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


# ---- the pairs (B-17, B-18) ----------------------------------------------------------------
CHAMFER = 2.0           # the sense trace's 45-degree corners (the inner trace's)
# the lanes: each pair's signal (the outer) on the first y, its sense trace one pitch south
LANE_GAP = 2.73         # A_PD1's sense lane to A_PD2's signal lane (a 2.48 mm edge gap)
LANE_N = 10.0           # A_PD1's signal lane, this far north of the Intan line's keep-out
BUMP_W = 3.0            # the sense trace's square bump: this long, on its lane, south


def pair_plan() -> list[dict]:
    """Each pair's signal and sense polylines, joins, sense via and bump (module docstring).
    A dict per pair: net, ina, signal (pts), joins ([pts]), sense (pts, pin 2 first, via
    last), via, and the two lengths.

    The INA105's pin 2 (sense) is east of its pin 3 (signal), so the sense trace runs inside
    the signal the whole way (south on the lanes, east of it on the west drops, west of it
    on the east risers): its via into the pour is west of the signal's riser at U32."""
    out = []
    band_top = LINE_Y - chk.BAND_MM / 2            # the band's north edge, y 118.75
    lane_sig1 = band_top - LANE_N
    s = _at("U39.2")[0] - _at("U39.3")[0]          # the INA105's pin pitch, 1.27
    plans = [
        # A_PD1_NI_BUF: U32.8 north (the row's east pin); pin 9 and R84.1 joined along the
        # row; the sense via over pin 9
        dict(net="A_PD1_NI_BUF", ina="U39", start="U32.8",
             joins=[[_at("U32.9"), _at("R84.1")]], sig_y=lane_sig1, bump_x=None),
        # A_PD2_NI_BUF: U32.14, stepped west of C75 (its AGND pad covers pin 14's way north)
        dict(net="A_PD2_NI_BUF", ina="U41", start="U32.14", joins=None,
             sig_y=lane_sig1 + s + LANE_GAP, bump_x=None),
    ]
    for pl in plans:
        x3, y3 = _at(f"{pl['ina']}.3")
        x2, y2 = _at(f"{pl['ina']}.2")
        px, py = _at(pl["start"])
        c = CHAMFER
        d = c + s * (2 - math.sqrt(2))             # the outer trace's chamfer, same diagonal
        ys = pl["sig_y"]                           # the signal's lane
        ysn = ys + s                               # the sense trace's, inside it
        if pl["net"] == "A_PD1_NI_BUF":
            xs = px                                # the signal's riser: straight up from pin 8
            head = [(px, py)]
            x_sense = xs - s                       # over pin 9
            top = _box("U32.9")[1]                 # pin 9's north end
            via = (x_sense, top - 0.35 - VIA["size"] / 2)
            # the bump: east of A_PD2's lanes, which end at x 222.3
            bump_x = x_sense - c - 1.0 - BUMP_W
        else:
            c75 = _box("C75.2")
            xs = c75[0] - 0.2 - VIA["size"] / 2 - 0.005 - s    # as before C75.2's clearance
            x_sense = xs - s
            jog_y = c75[3] + 0.2 + W_AN / 2 + 0.2               # 0.4 mm under C75's pads
            head = [(px, py), (px, jog_y), (xs, jog_y)]
            via = (x_sense, jog_y - W_AN / 2 - 0.4 - VIA["size"] / 2)
            bump_x = (x2 + x_sense) / 2 - BUMP_W / 2
            p13 = _at("U32.13")
            r85 = _at("R85.1")
            c75_1 = _box("C75.1")
            pin12 = _box("U32.12")
            # pin 13 to R85.1: out of pin 13's north-east corner at 45 degrees between C75.1
            # and pin 12, north beside C75.1 (0.265 mm clear), and on into R85.1's west end
            xr = (c75_1[2] + pin12[0]) / 2 + 0.16
            y0 = p13[1] - 0.525
            k = xr - p13[0]
            y_up = _box("R85.1")[3] + 0.075
            pl["joins"] = [[p13, _at("U32.14")],
                           [(p13[0], y0), (xr, y0 - k), (xr, y_up),
                            (xr + (y_up - r85[1]), r85[1]), r85]]
        signal = head + [(xs, ys + d), (xs - d, ys), (x3 + d, ys), (x3, ys + d), (x3, y3)]
        sense_a = [(x2, y2), (x2, ysn + c), (x2 + c, ysn)]
        sense_b = [(x_sense - c, ysn), (x_sense, ysn + c), via]
        L_sig = _len(signal) + sum(_len(j) for j in pl["joins"])
        L_sense0 = _len(sense_a + sense_b)
        # square bumps south of the lane, clear of the Intan line's band: n of them, each
        # adding twice its height, BUMP_W long and 2 mm apart
        total = (L_sig - L_sense0) / 2
        h_max = band_top - ysn - W_AN / 2 - 0.25
        n = max(1, math.ceil(total / h_max))
        h = total / n
        assert 0.0 <= total, (pl["net"], total)
        bumps = []
        for i in range(n):
            xb = bump_x + i * (BUMP_W + 2.0) - (n - 1) * (BUMP_W + 2.0) / 2
            bumps += [(xb, ysn), (xb, ysn + h), (xb + BUMP_W, ysn + h), (xb + BUMP_W, ysn)]
        sense = sense_a + bumps + sense_b
        out.append(dict(net=pl["net"], ina=pl["ina"], signal=signal, joins=pl["joins"],
                        sense=sense, via=via, L_sig=L_sig, L_sense=_len(sense)))
    return out


def pairs() -> list[dict]:
    out = []
    for p in pair_plan():
        out.append(_t(p["net"], *p["signal"]))
        for j in p["joins"]:
            out.append(_t(p["net"], *j))
        out.append(_t("AGND", *p["sense"]))
        out.append(_v("AGND", *p["via"]))
    return out


# ---- the rails' hand-placed vias -----------------------------------------------------------
def v12() -> tuple[float, float]:
    """+12V's drop from its AGND plane (In4.Cu): beside the corridor's south end, 1.0 mm east
    of the split's gap, west of R213 (the frame clamp's pull-down column)."""
    return (SPLIT_X + 1.0, GATES["+12V"])


def v33() -> tuple[float, float]:
    """+3V3's via beside U55's bypass C120.1 (west of it, on the capacitor's row), from
    which the rail leaves on B.Cu."""
    x0, y0, x1, y1 = _box("C120.1")
    return (x0 - 0.2 - VIA["size"] / 2 - 0.05, (y0 + y1) / 2)


def rails() -> list[dict]:
    """The two rail vias, and +3V3's F.Cu from its via through C120.1 into U55.1, ending
    0.2 mm inside the pad's north edge so that the 0.4 mm track's end keeps 0.2 mm from
    pin 2 (U55's pitch is 0.5 mm)."""
    c120 = _at("C120.1")
    u1 = _at("U55.1")
    end = (u1[0], _box("U55.1")[1] + W_RAIL / 2 - 0.1)
    return [_v("+12V", *v12()),
            _v("+3V3", *v33()), _t("+3V3", v33(), c120, width=W_RAIL),
            _t("+3V3", c120, (c120[0], end[1] - (u1[0] - c120[0])), end, width=W_RAIL)]


def fixed() -> list[dict]:
    return pairs() + rails()


def zones() -> list[dict]:
    return []


# ---- the crossings -------------------------------------------------------------------------
# Each crossing's gate on x = SPLIT_X (G-10), north to south, beside its AGND-side source.
# Stage 3's two inlet nets cross at y 24.3 (FAN_12V_RAW) and 28.08 (P5_RAW). No two
# successive crossings are more than 4.4 mm apart, so the corridor's 5 mm holds with each
# crossing anywhere in its 0.8 mm window.
GATES = {
    "PD1_COMP_PFI_BUF": 20.5,       # to R223 at J2: the back edge's row, east
    "A_MISC1_COMP": 32.4,           # from R120/TP23 to R121, just west of the split at y 32
    "PD1_COMP": 36.0,               # TP20's row; to U14
    "PD2_COMP": 39.8,               # R115's row
    "+3V3": 43.0,                   # C120's via, west on B.Cu along its row
    # U55's pins 2 and 3, west under U54; just south of NT3, so that they turn south on F.Cu
    # at once, between J56 and the split, under which every net south of them leaves on B.Cu
    "I2C_SCL": 47.0, "I2C_SDA": 48.0,
    "ACC_TRIG": 50.6,               # U54.13, west under U54
    # U76's: each source's lane nearer the split the farther south its pin, so they nest
    "CAM_FRAME_BEH": 53.4, "CAM_FRAME_EYE": 56.4, "CAM_FRAME_THR": 59.6,
    # R213, R218: north-west on F.Cu, over the nets above, which leave on B.Cu
    "CAM_FRAME_EYE_CLAMP": 63.0, "CAM_FRAME_BEH_CLAMP": 66.0,
    "+12V": 69.0,                   # its via beside R213; south, to U2, under the clamps
}
GATE_HALF = 0.4


def walls(gate: str | None = None):
    """What the engine may not cross: x = SPLIT_X on every signal layer from the back edge to
    the Intan line (every crossing is planned, G-10: once each), except at `gate`'s window
    when one is named; and the Intan line from the split to the island's east side (B-17:
    only the pairs cross it)."""
    from hardware.gen.route.search import rect_area
    y_end = LINE_Y + chk.BAND_MM / 2
    out = []
    if gate is None:
        out.append(rect_area(SPLIT_X - 0.12, -1.0, SPLIT_X + 0.12, y_end, SIGNALS))
    else:
        g = GATES[gate]
        out += [rect_area(SPLIT_X - 0.12, -1.0, SPLIT_X + 0.12, g - GATE_HALF, SIGNALS),
                rect_area(SPLIT_X - 0.12, g + GATE_HALF, SPLIT_X + 0.12, y_end, SIGNALS)]
    out.append(rect_area(SPLIT_X - 0.5, LINE_Y - 0.15, chk.INTAN_X1 + chk.BAND_MM / 2,
                         LINE_Y + 0.15, SIGNALS))
    return out


def _hole_rects(outer, holes):
    """`outer` less `holes` (rectangles), as rectangles on the grid of their edges."""
    xs = sorted({outer[0], outer[2]} | {v for h in holes for v in (h[0], h[2])
                                       if outer[0] < v < outer[2]})
    ys = sorted({outer[1], outer[3]} | {v for h in holes for v in (h[1], h[3])
                                       if outer[1] < v < outer[3]})
    out = []
    for xa, xb in zip(xs, xs[1:]):
        for ya, yb in zip(ys, ys[1:]):
            cx, cy = (xa + xb) / 2, (ya + yb) / 2
            if not any(h[0] <= cx <= h[2] and h[1] <= cy <= h[3] for h in holes):
                out.append((xa, ya, xb, yb))
    return out


def _parts_box(refs, grow):
    bs = [placed.box(f"{r}.{p.num}") for r in refs for p in placed.pads_of(r)]
    return (min(b[0] for b in bs) - grow, min(b[1] for b in bs) - grow,
            max(b[2] for b in bs) + grow, max(b[3] for b in bs) + grow)


def band():
    """Rev A's "band", from rev B's pads: F.Cu kept free, for the nets that cross the field
    between the event buffers U5-U7 and J7 (the frame clamps, and PD1_COMP and
    PD1_COMP_PFI_BUF to U14), from the buffers' south side to J7's north row and from 3 mm
    west of U5 to 3 mm east of J7, which stage 11's J7 event nets cross north to their
    buffers on F.Cu. U14 keeps a 1.5 mm hole."""
    from hardware.gen.route.search import rect_area
    bufs = _parts_box(("U5", "U6", "U7"), 0.0)
    j7 = _parts_box(("J7",), 0.0)
    outer = (bufs[0] - 3.0, bufs[3] + 1.0, j7[2] + 3.0, j7[1] + 0.2)
    return [rect_area(*r, (F,)) for r in _hole_rects(outer, [_parts_box(("U14",), 1.5)])]


def j7_zone():
    """Rev A's "j7", from rev B's pads: the nets that reach J7's pins and the resistors
    round it (PD2_COMP, ACC_TRIG and the three frame inputs) do it on B.Cu, F.Cu kept free
    from 3.6 mm north of J7's north row to 8 mm south of its south row and from 1 mm west of
    J7 to 4 mm east of it, so that F.Cu between and beside J7's rows stays free for stage
    11's event nets north and the comparator outputs' legs south; the SMD loads this stage
    joins there keep a 1.2 mm hole each (R209/R210/C160, R220, R215)."""
    from hardware.gen.route.search import rect_area
    j7 = _parts_box(("J7",), 0.0)
    outer = (j7[0] - 1.0, j7[1] - 3.6, j7[2] + 4.0, j7[3] + 8.0)
    holes = [_parts_box(("R209", "R210", "C160"), 1.2), _parts_box(("R220",), 1.2),
             _parts_box(("R215",), 1.2)]
    return [rect_area(*r, (F,)) for r in _hole_rects(outer, holes)]


def agnd_far():
    """The AGND side beyond the comparator field, kept from every crossing net but
    PD1_COMP_PFI_BUF: east of x 197 and south of y 76 (the front ends' and the distribution's
    field, stages 8 and 9)."""
    from hardware.gen.route.search import rect_area
    return [rect_area(197.0, -1.0, chk.BOARD_W + 1, 125.0, FB),
            rect_area(SPLIT_X + 0.12, 76.0, 197.0, 125.0, FB)]


def vias_only_in(boxes):
    """via_avoid: everywhere but `boxes`."""
    from hardware.gen.route.search import rect_area
    out = _hole_rects((-1.0, -1.0, chk.BOARD_W + 1, chk.BOARD_H + 1), boxes)
    return [rect_area(*r, chk.COPPER_LAYERS) for r in out]


RAIL_FROM = {"+3V3": lambda: v33(), "+12V": lambda: v12()}
# The +3V3 plane's DGND strip (stage 2: x 154.75 to 171.5 from y 30.9), less 0.8 mm
PLANE_3V3 = (155.55, 31.7, SPLIT_X - 0.5 - 0.8, 118.75 - 0.8)
# +12V's vias: the hand-placed drop (fixed), and the DGND side near U2 for its way on
NEAR_U2 = (145.0, 88.0, SPLIT_X - 0.6, 118.0)
# The gates' apron: no via within 2.6 mm west of the split along the gates' stretch, so a
# net's via on the DGND side cannot sit in the next net's gate (gates are 1 mm apart)
APRON = (SPLIT_X - 2.6, 16.0, SPLIT_X - 0.12, 72.0)
# No via where +3V3's U5-U7 finger (stage 2, In4.Cu) leaves U1's block: the block's only
# way south past U1's +5V pin, TP9 and stage 3's vias is beside the finger's root, and a via
# there leaves it a 1.2 mm neck
FINGER_ROOT = (152.5, 34.5, 157.5, 41.5)


def lanes(net, layers=FB):
    """The other nets' gate lanes, kept free: 2.6 mm west of the split (past NT2 and NT3,
    whose F.Cu leaves the nets that cross at y 40 to 47 B.Cu only there) and 1.0 mm east of
    it, 0.45 mm either side of each gate, so each net leaves its gate square to the split before
    it turns, and none turns across the next gate (they are 1 mm apart)."""
    from hardware.gen.route.search import rect_area
    return [rect_area(SPLIT_X - 2.6, g - 0.45, SPLIT_X + 1.0, g + 0.45, layers)
            for n, g in GATES.items() if n != net]


I2C = ("I2C_SCL", "I2C_SDA")
CLAMPS = ("CAM_FRAME_EYE_CLAMP", "CAM_FRAME_BEH_CLAMP")


def i2c_strip():
    """Where I2C_SCL and I2C_SDA run on the DGND side, F.Cu only: south from their gates
    between J56 and the split (no via in the gates' apron) to U66's east column."""
    from hardware.gen.route.search import rect_area
    u66 = _parts_box(("U66",), 0.0)
    return [rect_area(SPLIT_X - 1.8, GATES["I2C_SCL"] - 0.6, SPLIT_X - 0.12, u66[3] + 0.6, FB),
            rect_area(u66[0] + 2.0, u66[1] - 0.6, SPLIT_X - 0.12, u66[3] + 0.6, FB)]


def usb_keep():
    """F.Cu kept east of U66's east column for stage 10's USB pair (N-9), which reaches U66.13
    and U66.12 from the east: from the pads' outer ends 1.3 mm east (the pair's two tracks,
    0.2 mm, and I2C's half width), from the strip's north edge to 0.2 mm below U66.12. I2C
    enters pins 10 and 9 south of it (rev B, task 10, ruling 101)."""
    from hardware.gen.route.search import rect_area
    u66 = _parts_box(("U66",), 0.0)
    x0 = placed.box("U66.13")[2]
    return [rect_area(x0, u66[1] - 0.6, x0 + 1.3, placed.box("U66.12")[3] + 0.2, (F,))]


def clamp_field():
    """F.Cu kept for the frame clamps between the band's east end and the split, from the
    band's north edge to y 72: they cross there, NW from their gates at the south, over the
    nets that leave the gates north of theirs south-west on B.Cu, and enter the band north of
    PD1_COMP and PD1_COMP_PFI_BUF."""
    from hardware.gen.route.search import rect_area
    bufs = _parts_box(("U5", "U6", "U7"), 0.0)
    j7 = _parts_box(("J7",), 0.0)
    return [rect_area(j7[2] + 3.0, bufs[3] + 1.0, SPLIT_X - 0.12, 72.0, (F,))]


def chain_box():
    """Ruling 112 (controller ruling R23): the input clamps' rows and their buffers (the
    placement check's INPUT_CHAINS, rows by ruling 111), from J3's courtyard south to the
    buffers', across the rows' whole extent, as their courtyards stand on the placed board.
    The frame clamps (CLAMPS) keep out of it on both outer layers: run straight through it, as
    they did, each of the 19 inputs' diode-to-resistor links had to cross both of them by a
    via beside its diode, and the clamp trial laid 51 of 57 (57 with them left out)."""
    from hardware.gen.route.search import rect_area
    ch = chk.INPUT_CHAINS["input clamps"]
    refs = [r for st in ch["stages"] for r in chk.ORDERED_GROUPS[st]["parts"]]
    cs = [placed.footprint(r).crtyd for r in refs + list(ch["served"])]
    j3 = placed.footprint("J3").crtyd
    return [rect_area(min(c[0] for c in cs), j3[3], max(c[2] for c in cs),
                      max(c[3] for c in cs), FB)]


def chain_strip():
    """Ruling 112's second clause: F.Cu kept from the frame clamps south of chain_box(), over
    its x-extent, from the buffers' courtyards to J7's. Every net between the buffers and J7
    crosses there (stage 11's J7 legs, the inputs on to their pairs); with one clamp on F.Cu
    and one on B.Cu along the box's south edge, both outer layers were walled and task 11d's
    J7 probe lost EVT_D2_PI and EVT_D3_PI. On B.Cu only, F.Cu stays open to them, as it is
    to the buffers' pads."""
    from hardware.gen.route.search import rect_area
    box = chain_box()[0]
    x0, _y0, x1, y1 = box.bbox
    j7 = placed.footprint("J7").crtyd
    return [rect_area(x0, y1, x1, j7[1], (F,))]


def pos3v3_no_via():
    """Ruling 112's third clause: no frame-clamp via in +3V3's In4.Cu finger along U5 to U7's
    pin-20 row (stage 2's pos3v3_rects()[1]). Round the rows'
    south the clamps run beside that finger, and their layer changes at its east end
    (148.75, 37.95) and (150.9, 36.7) necked the plane to 1.9 mm, under the 2.0 mm that holds
    until stage 12."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages import s02_planes as s2
    return [rect_area(*s2.pos3v3_rects()[1], chk.COPPER_LAYERS)]


def clamp_field_b():
    """The clamps' own side of clamp_field(): B.Cu kept from them there, but for their way
    out of the gates' apron to their vias, so that they cross it on F.Cu."""
    from hardware.gen.route.search import rect_area
    bufs = _parts_box(("U5", "U6", "U7"), 0.0)
    j7 = _parts_box(("J7",), 0.0)
    # from 1 mm inside the field's west end, so that a via between the band (B.Cu) and the
    # field (F.Cu) has room on the boundary
    return [rect_area(j7[2] + 4.0, bufs[3] + 1.0, SPLIT_X - 3.4, 72.0, (B,))]

# The legs, in order: (net, from, to, options). "cu" is the net's copper so far. A leg
# with "x" crosses at the net's gate; every other leg has the split walled whole.
# Options: "band" (F.Cu kept out of band()), "j7" (out of j7_zone()), "B" (B.Cu only), "plane3" (ends in a via into
# the +3V3 plane), "v12" (vias only near U2), "far" (PD1_COMP_PFI_BUF: the AGND side's far
# field allowed).
LEGS = [
    # AGND side: each output to its pull-up and test point (TP20-TP23, ruling 86)
    ("A_MISC1_COMP", "U54.14", "R120.1", ()), ("A_MISC1_COMP", "cu", "TP23.1", ()),
    ("PD2_COMP", "U54.1", "R115.1", ()), ("PD2_COMP", "cu", "TP21.1", ()),
    ("PD1_COMP", "U54.2", "R112.1", ()), ("PD1_COMP", "cu", "TP20.1", ()),
    ("ACC_TRIG", "U54.13", "R118.1", ()), ("ACC_TRIG", "cu", "TP22.1", ()),
    ("CAM_FRAME_THR", "U76.4", "U76.6", ()), ("CAM_FRAME_THR", "U76.10", "U76.8", ()),
    ("CAM_FRAME_THR", "U76.8", "U76.6", ()),     # the two pairs (not "cu": U76.10's own)
    ("CAM_FRAME_BEH", "U76.1", "R219.1", ()), ("CAM_FRAME_EYE", "U76.2", "R214.1", ()),
    # across: the nets that leave north-west and south first, over whose F.Cu the rest
    # cross on B.Cu
    ("PD1_COMP_PFI_BUF", "R223.1", "U14.17", ("x", "band", "far")),
    ("A_MISC1_COMP", "cu", "R121.2", ("x",)),
    ("PD1_COMP", "cu", "U14.3", ("x", "band")),
    ("+3V3", "cu", "plane3", ("x", "B")),
    ("I2C_SCL", "U55.2", "U66.10", ("x", "i2c")), ("I2C_SDA", "U55.3", "U66.9", ("x", "i2c")),
    ("CAM_FRAME_EYE_CLAMP", "R213.1", "D45.3", ("x", "band")),
    ("CAM_FRAME_EYE_CLAMP", "cu", "R211.2", ("band",)),
    ("CAM_FRAME_EYE_CLAMP", "cu", "R212.2", ("band",)),
    ("CAM_FRAME_BEH_CLAMP", "R218.1", "D46.3", ("x", "band")),
    ("CAM_FRAME_BEH_CLAMP", "cu", "R216.2", ("band",)),
    ("CAM_FRAME_BEH_CLAMP", "cu", "R217.2", ("band",)),
    ("PD2_COMP", "cu", "J7.40", ("x", "j7")),
    ("ACC_TRIG", "cu", "J7.22", ("x", "j7")),
    ("CAM_FRAME_BEH", "cu", "J7.13", ("x", "j7")), ("CAM_FRAME_BEH", "cu", "R220.2", ("j7",)),
    ("CAM_FRAME_THR", "cu", "R209.2", ("x", "j7")), ("CAM_FRAME_THR", "cu", "R210.1", ("j7",)),
    ("CAM_FRAME_THR", "cu", "C160.1", ("j7",)),
    ("CAM_FRAME_EYE", "cu", "J7.37", ("x", "j7")), ("CAM_FRAME_EYE", "cu", "R215.2", ("j7",)),
    ("+12V", "cu", "cu12", ("x", "B", "v12")),
]
COMPLETE = sorted(["A_MISC1_COMP", "PD1_COMP_PFI_BUF", "CAM_FRAME_EYE_CLAMP",
                   "CAM_FRAME_BEH_CLAMP", "CAM_FRAME_EYE", "CAM_FRAME_BEH", "CAM_FRAME_THR",
                   "A_PD1_NI_BUF", "A_PD2_NI_BUF"])
NETS = sorted(set(COMPLETE) | {"PD1_COMP", "PD2_COMP", "ACC_TRIG", "I2C_SCL", "I2C_SDA",
                               "AGND", "+3V3", "+12V"})


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in NETS]


def layers(net: str) -> tuple[str, ...]:
    return FB


def order(nets: list[str]) -> list[str]:
    return []


def route(ctx) -> None:
    from hardware.gen.route.search import Copper, ViaSite, rect_area
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    say = print
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    line.add_fences(("U2", "U63", "C162"))
    t0 = time.time()
    v12_box = (v12()[0] - 0.05, v12()[1] - 0.05, v12()[0] + 0.05, v12()[1] + 0.05)
    # the comparator field, where the AGND-side joins stay
    field = [rect_area(SPLIT_X + 0.12, 30.0, 196.0, 74.0, FB)]

    def term(key, net, lay):
        if key == "cu" and net in RAIL_FROM:        # the rail's own via, not its plane's copper
            x, y = RAIL_FROM[net]()
            return Copper(net, layers=lay, clip=(x - 0.5, y - 0.5, x + 0.5, y + 0.5))
        if key == "cu":
            return Copper(net, layers=lay)
        if key == "cu12":                   # stage 4's C9.1-U2.3 track
            return Copper(net, layers=(F,), clip=_parts_box(("C9", "U2"), 0.5))
        if key == "plane3":
            return ViaSite()
        return line.term(key, lay)

    for net, a, b, opt in LEGS:
        lay = (B,) if "B" in opt else FB
        kw = {}
        avoid = walls(net if "x" in opt else None)
        if "band" in opt:
            avoid += band()
        if "j7" in opt:
            avoid += j7_zone()
        if "far" not in opt:
            avoid += agnd_far()
        if "x" not in opt and "band" not in opt and "j7" not in opt:
            kw["within"] = field                 # an AGND-side join, on F.Cu where it can
            kw["layer_cost"] = {B: 4.0}
        if "plane3" == b:
            kw["via_avoid"] = vias_only_in([PLANE_3V3])
            kw["allow_via"] = False
        if "v12" in opt:
            lay = FB
            kw["via_avoid"] = vias_only_in([NEAR_U2, v12_box])
        if net in ("+3V3", "+12V"):
            kw["width"] = W_RAIL
        kw["via_avoid"] = kw.get("via_avoid", []) + [
            rect_area(*r, chk.COPPER_LAYERS) for r in (APRON, FINGER_ROOT)]
        kw["max_pops"] = MAX_POPS
        kw["avoid"] = avoid + lanes(net, (B,) if net in I2C else FB)
        if net not in I2C + CLAMPS and ("x" in opt or "band" in opt or "j7" in opt):
            kw["avoid"] += clamp_field()
        if net in CLAMPS:
            kw["avoid"] += clamp_field_b() + chain_box() + chain_strip()
            kw["via_avoid"] += pos3v3_no_via()
        src = [term(a, net, lay)]
        dst = [term(b, net, lay)]
        t = time.time()
        if "x" in opt:
            # across in two searches, each with a good heuristic: to the gate's DGND side,
            # then on from there (one search round the wall can run out of pops)
            g = GATES[net]
            gate = (SPLIT_X - 0.6, g - GATE_HALF, SPLIT_X - 0.25, g + GATE_HALF)
            k1 = dict(kw)
            if "far" not in opt:                 # the AGND side stays in the comparator field
                k1["within"] = [rect_area(SPLIT_X - 0.7, 30.0, 196.0, 74.0, FB)]
            # I2C crosses on F.Cu and runs south beside the split, so every net south of it
            # crosses on B.Cu, under it
            glay = (F,) if "i2c" in opt else (B,) if g > GATES["I2C_SDA"] else lay
            p = line.go(f"{net}:{a}-gate", net, src, [rect_area(*gate, glay)], lay, **k1)
            if p is not None:
                src = [Copper(net, layers=glay, clip=(gate[0] - 0.3, gate[1] - 0.3,
                                                      gate[2], gate[3] + 0.3))]
                kw["avoid"] = walls() + kw["avoid"][len(walls(net)):]
                if "i2c" in opt:
                    kw["within"] = i2c_strip()
                    kw["avoid"] = kw["avoid"] + usb_keep()
                    lay = (F,)
                    dst = [term(b, net, lay)]
                p = line.go(f"{net}:gate-{b}", net, src, dst, lay, **kw)
        else:
            p = line.go(f"{net}:{a}-{b}", net, src, dst, lay, **kw)
        say(f"  {net} {a}-{b}: {'ok' if p else 'FAILED'} {time.time() - t:.1f}s")
    for label in line.failed:
        ctx.failed[label] = [label]
    say(f"split crossings: {time.time() - t0:.0f} s, {len(line.failed)} failed")
    for p in pair_plan():
        say(f"  {p['net']}: {p['L_sig']:.3f} mm, its sense trace {p['L_sense']:.3f} mm")
    # the escape probe (stages 4 and 6's): no later stage walled off. Every straddler pad left
    # without copper, and every other SMD pad within 3 mm of this stage's copper that no
    # copper touches, must still reach a via site by an F.Cu stub of at most 5 mm.
    stuck = line.probe()
    stuck += [k for k in probe_near(ctx, line) if k not in PRE_STUCK]
    say(f"escape probe: {len(stuck)} pads walled off {stuck}")
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]


MAX_POPS = 1_500_000      # a leg that has no way fails in seconds, not minutes

PROBE_NEAR = 3.0
PROBE_TRACK = 5.0
# Pads the probe finds walled off before any copper of this stage (rev A's finding, which
# holds on rev B's U55): U55's threshold outputs, pins 7 to 9, whose ANALOG nets (0.25 mm)
# cannot leave a 0.5 mm-pitch MSOP pad between its neighbours at 0.2 mm clearance (S-5's
# 0.15 mm inside U55 is the comparator stage's to use). Pin 6, at the column's end, leaves.
PRE_STUCK = frozenset({"U55.7", "U55.8", "U55.9"})


def probe_near(ctx, line) -> list[str]:
    """The shared escape probe (escape.probe_near), for this stage's COMPLETE."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, COMPLETE, near=PROBE_NEAR, track=PROBE_TRACK)
