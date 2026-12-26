"""Stage 8 (task R9; re-planned for rev B by task 10; re-cut for the fiber board by task 11
batch 3, ruling 189): the analog front ends, routing-brief §3 step 8 (K-14, K-15, K-23).

The fiber board has no coax inputs (ruling 157): the BNC centres, shields, clamps and shield
legs, the photodiode TIA (U22, K-11, K-12) and MISC1 are gone. Each analog channel is now
driven from a DAC81404 channel on the fiber link (rulings 159, 172, 178). Stage 8 completes
every net between a DAC output and the receiver or filter that takes it, and the eye inputs
from J19 as before (ruling 189 (a)). The A_* outputs of the receivers and filters are
stage 9's (the distribution). Board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill
(N-14), none in or within 0.2 mm of an SMD pad (N-16); every A_* track 0.25 mm (N-7), -12V
0.4 (N-6); N-13's 0.6 mm round J19's panel nets is the engine's, from the rules.

THE LANE (ruling 172 (b), 189 (b)): every A_* net of this stage runs on L1 (F.Cu) or L3
(In2.Cu), each over L2's AGND (K-18's reason), and east of x 236 (B-7's band and 1.5 mm more
inside AGND), but a DAC's own outputs (*_DACO) in its column: a DAC stands on the split in the
straddler slot, its output pins at x 232.19 to 235.69, and stage 7's package crossings run on
L6 north of its pin-1 edge, so its outputs leave their rows and take their vias within 2.6 mm
north or south of them, east of the split (dac_boxes(), lane_avoid()). ACCESIO_AGND and the
-12V branches are not A_* nets and take F.Cu and B.Cu.

THE RESERVED WAYS: the escape probe's stub to a via site for every other pad of the hub
chain's parts (U88, U89, U117, U115, U118: later stages' nets, and U115's four filter outputs
and U89's two photodiode outputs, routed last) is reserved (escape.ways) while this stage's
nets are laid; each filter or photodiode output keeps out of every way but its own pin's.
Each filter receiver's "+" pin 3 is reserved the same way (its way in from the outer end,
and its body) until its filter output is laid.

In the order routed:

0. A_MIC_DAC, straight on F.Cu before U88's ways are reserved, and the four op-amps' spare
   sections' feedback links (SPARE_FB, ruling 190 (d)).
1. THE DIVIDERS' LEGS (K-23): MISC2 and MISC3's four nets each, A_MISCn_DIV, _SHLD_DIV, _MID
   and _SHLD_MID, on F.Cu with no via, so every leg has 0 vias (K-23/vias); then in each pair
   the shorter leg is lengthened to its twin (match): a serpentine of square bumps on one of
   its straight runs, the smallest amplitude that fits, or on a run too short for one, a
   single bump across it (span_bump). First, while the area round J30 and J32 is clear.
2. THE EYE INPUTS FROM J19 (rotated on the fiber board: its rows run north-south along the
   east edge, row 1 the 19 ACCESIO_AGND pins at x 306.94, row 2 at x 309.78): the six
   A_EYE_*_DAC from row 2 to their resistors R28 to R33; the eye legs A_EYE_*_INN (R225 to
   R230 into the receiver's -In, on F.Cu with no via); the eye clamps' -12V branches (D23 to
   D28, kept off the amplifiers' input pins and east columns), each from the diode's pad 1
   to its own via in the -12V plane (stage 2's neg12_rects(), 1 mm in), on F.Cu where it
   can, else a via beside the pad and B.Cu to a second via in the plane; the eye clamp
   nodes, each beside J19's ground ACCESIO_AGND from J19 to its receiver (K-15, ruling 195
   (a)): that ground and five of the six nodes' long runs are hand-laid on L3, side by side
   (acces_return(), eye_lanes(), in fixed()), and the engine joins them to their pads and lays
   the sixth (RY), all within 1.6 mm of the return (pair_corridor()); then the rest of J19's
   ground (its 19 pins and R27). Before the hub chain, whose long filter nets cross the
   receivers' rows. The -12V branches of D27 and D28 go before RP's node, D25's before RY's
   (by its own via and B.Cu, leaving RY the F.Cu north of it), the other three after.
3. THE HUB CHAIN'S SHORT NETS: U116's channels C and D (OUT on SENSEP, F.Cu; HUB2_LINKS); each DAC
   channel's output and sense to its gate switch (*_DACO: U80, U81, U116 to U88, U89, U117),
   each DAC row's east pair first; each switch's output to its filter's or receiver's series
   resistor (*_DAC), but the photodiodes' (step 5); the four Sallen-Key filters on U115
   (*_RCF_SKN, *_RCF_SKP), the lever's and the button's on U118 (*_SKN, *_SKP); and the two
   microphone chains' inner nets (U23, U77).
4. THE FILTER OUTPUTS INTO THE RECEIVERS: A_AMB_RCF, A_ACC_RCF, A_JOY_X_RCF and A_JOY_Y_RCF,
   from U115 to U24, U25, U26 and U27's "+" pin 3, entered from the outer end (each
   amplifier's body kept out of the search).
5. THE PHOTODIODE RC NODES at U32 (A_PD1_RC1, A_PD2_RC1: R39/R41, C49/C51, R357/R358), then
   the switch outputs A_PD1_DAC and A_PD2_DAC, from U89 north to R39 and R41 beside U32, the
   longest runs of the stage.
6. ACCESIO_SHELL: J19's two shells (both numbered SH) joined by one straight run east of
   row 2 (shell_run(), checked free for N-13 before it is laid), and the south shell on to
   R224.1.
7. RECORDED PATHS (ruling 198): A_MIC_DAP, A_JOY_Y_DAC, A_PD1_DAC and A_PD2_DAC are laid again
   as written in QUIET_DRAWN, to leave the two microphones' nodes quiet (quiet_apart()).

THE ESCAPE PROBE (stages 4, 6 and 7's): every SMD pad within 3 mm of this stage's copper on
a net it does not complete (the amplifiers' AGND, +12V and -12V pins and bypass capacitors,
the DACs' and switches' other pins, the A_* outputs) must still reach a via site by an F.Cu
stub of at most 5 mm. Stage 7's PRE_STUCK (the DACs' rail pins 27, 28 and 30, walled on the
board of stages 2 to 6 alone) are not this stage's.

COMPLETE: 90 nets. Partial: -12V. DUE: K-23/length, K-23/vias (the R9 row).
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

STAGE = 8
NAME = "analog-front-ends"
DUE = ["K-23/length", "K-23/vias"]

F, B, I2 = "F.Cu", "B.Cu", "In2.Cu"
AN = (F, I2)               # ruling 172 (b): L1 and L3, each over L2's AGND
W_AN = 0.25
VIA = {"size": 0.6, "drill": 0.3}
LANE_X = 236.0             # ruling 172 (b)

EYE = ["LX", "LY", "RX", "RY", "LP", "RP"]
MISC = ["MISC2", "MISC3"]
# each filter's SKP before its SKN (ruling 195 (c)): SKP is two pads and the op-amp's
# pin, and SKN, which goes round it, took its way
MIC_INT = ["DA", "DAN", "DAP", "S1", "S1_SKP", "S1_SKN", "SKP", "SKN", "SPARE_FB"]
# the hub channels (ruling 159 (r), 178 (a), (b)): each DAC channel's output (OUT and SENSEP,
# *_DACO) through its gate switch (U88, U89, U117) to *_DAC
HUB = ["MIC", "MIC2", "ACC", "JOY_X", "AMB", "JOY_Y", "PD1", "PD2", "LEVER", "BUTTON"]
RCF_CH = ["AMB", "ACC", "JOY_X", "JOY_Y"]          # U115's four Sallen-Keys into the INA105s
DACS = ("U80", "U81", "U116")

DACO = [f"A_{c}_DACO" for c in HUB]
# U116's channels C and D and U118's units 3 and 4, laid here as spares (each two pins of one part,
# joined) and given their nets by Task 5k (ruling 200): the pulse and the breath. Stage 10's
# hub2 piece (hub2.py) lays the rest of them, so they are touched here and complete there.
HUB2_LINKS = {"A_PULSE_DACO": "U116", "A_BREATH_DACO": "U116", "A_PULSE": "U118", "A_BREATH": "U118"}
# the op-amps' spare sections' feedback links (ruling 190 (d)): U119's and U83's, each one pin
# to the next
SPARE_FB = ["NI5D_SPARE4_FB", "AADC_SPARE4_FB"]
SW_OUT = [f"A_{c}_DAC" for c in HUB if c not in ("PD1", "PD2")]
PD_DAC = ["A_PD1_DAC", "A_PD2_DAC"]
PD_RC1 = ["A_PD1_RC1", "A_PD2_RC1"]
RCF_INNER = [f"A_{c}_RCF_{s}" for c in RCF_CH for s in ("SKP", "SKN")]
RCF_OUT = [f"A_{c}_RCF" for c in RCF_CH]
LB_INNER = [f"A_{c}_{s}" for c in ("LEVER", "BUTTON") for s in ("SKP", "SKN")]
MIC = [f"A_{m}_{s}" for m in ("MIC", "MIC2") for s in MIC_INT]
DIVIDER = [f"A_{m}_{s}" for m in MISC for s in ("MID", "SHLD_MID", "DIV", "SHLD_DIV")]
DAC = [f"A_EYE_{e}_DAC" for e in EYE]
EYE_CLAMP = [f"A_EYE_{e}_CLAMP" for e in EYE]
EYE_INN = [f"A_EYE_{e}_INN" for e in EYE]
ACCES = ["ACCESIO_AGND", "ACCESIO_SHELL"]
COMPLETE = sorted(set(DACO + SPARE_FB + SW_OUT + PD_DAC + PD_RC1 + RCF_INNER + RCF_OUT
                      + LB_INNER + MIC + DIVIDER + DAC + EYE_CLAMP + EYE_INN + ACCES))
NETS = COMPLETE + sorted(HUB2_LINKS) + ["-12V"]
CLAMP_DIODES = [f"D{k}" for k in range(23, 29)]
EYE_U = ("U16", "U17", "U18", "U19", "U20", "U21")
RCF_U = ("U24", "U25", "U26", "U27")


def arrangement() -> None:
    """The part arrangement shell_run() was planned for (task 11: a hand-planned piece
    written in a part's old frame routes cleanly and shorts). J19's rows run north-south,
    row 1 (pins 1-19) west of row 2 (20-37), pin 1 south; its two shells straddle the rows
    north and south; R224 is south of the south shell. Raises AssertionError if it moved."""
    p1, p19 = placed.at("J19.1"), placed.at("J19.19")
    p20, p37 = placed.at("J19.20"), placed.at("J19.37")
    assert abs(p1[0] - p19[0]) < 1e-3 and p1[1] > p19[1], (p1, p19)
    assert abs(p20[0] - p37[0]) < 1e-3 and p20[1] > p37[1], (p20, p37)
    assert p20[0] > p1[0] + 2.0, (p1, p20)
    sh = sorted((p for p in placed.footprint("J19").pads if p.num == "SH"), key=lambda p: p.y)
    assert len(sh) == 2 and sh[0].y < p37[1] and sh[1].y > p1[1], [(p.x, p.y) for p in sh]
    r = placed.at("R224.1")
    assert r[1] > sh[1].box[3] and abs(r[0] - sh[1].x) < 1.0, (r, sh[1].x)


def shell_run():
    """ACCESIO_SHELL's run (rev B fiber): from inside the north shell east to 0.85 mm past
    row 2's pads (N-13's 0.6 mm plus the half width and a margin), south past row 2, and west
    into the south shell; then the south shell straight on to R224.1. Two polylines."""
    arrangement()
    sh = sorted((p for p in placed.footprint("J19").pads if p.num == "SH"), key=lambda p: p.y)
    row2 = [placed.box(f"J19.{k}") for k in range(20, 38)]
    x_s = round(max(b[2] for b in row2) + 0.85, 2)
    xi = round(sh[0].x + 1.0, 2)
    rx, ry = placed.at("R224.1")
    run = [(xi, sh[0].y), (x_s, sh[0].y), (x_s, sh[1].y), (xi, sh[1].y)]
    tail = [(round(rx, 2), sh[1].y + 1.0), (round(rx, 2), ry)]
    return run, tail


# ---- K-15's pair, J19 to the receivers (ruling 195 (a), (b)) -----------------------------------
# J19's ground ACCESIO_AGND is the return of the six eye inputs. It is laid first, by hand: a
# column down the west side of R28 to R33 and a trunk west between the two receiver rows, both
# on L3; a B.Cu branch off the trunk to each receiver's shield 1k; a B.Cu run up the column's
# north half from J19.10; and a B.Cu spur between the column and the trunk, past D26, the one
# clamp diode the column does not reach. Five clamp nodes run on L3 in their own lanes beside
# it, in the order that lets each leave without crossing another: from the south LP, LX, the
# return, LY, RX, RP. RY's comes in on F.Cu, by D26. The engine joins the lanes to the pads.
ACC_X = 300.5            # the column: R28.2 to R33.2 (x 301.93) are 1.43 mm east of it
ACC_Y = 193.5            # the trunk: its vias stand north of the +12V strip's lane (y 193.6)
ACC_XW = 246.6           # the trunk's west end
ACC_C = 3.5              # the corner's chamfer: brings LP's via (LP_VIA) within K-15
SPUR_X = 297.3           # the spur: within 1.6 mm of what the column does not reach, to D26.3
SPUR_Y = 204.1
W_ACC = 0.25
# the lanes' offsets from the return: past its vias (0.3 + 0.2 + 0.125), then an A_* track's
# pitch (0.25 + 0.2) each, with 5 um over
LANE_1, LANE_P = 0.63, 0.455
LP_VIA = (298.42, 196.7)     # between D27.2 and D27.3, clear of LX's lane
RP_VIA = 1.715           # RP's via north of the trunk: clear of RX's lane, and south of the
#                          -12V row's via band (y 191.78)

# the pads the pieces below pass or end at, where they were planned against (moved-part check)
EYE_PLANNED_AT = {
    "J19.1": (306.94, 215.63), "J19.10": (306.94, 190.7), "R28.2": (301.925, 212.5),
    "R29.2": (301.925, 209.25), "R30.2": (301.925, 206), "R31.2": (301.925, 202.75),
    "R32.2": (301.925, 199.5), "R33.2": (301.925, 196.25), "D23.3": (299.938, 212.5),
    "D24.3": (299.938, 207.25), "D25.1": (300.2, 200.812), "D25.2": (298.3, 200.812),
    "D25.3": (299.25, 202.688), "D26.3": (296.188, 202.75), "D27.1": (300.2, 195.062),
    "D27.2": (298.3, 195.062), "D27.3": (299.25, 196.938), "D28.2": (301.05, 189.312),
    "D28.3": (302, 191.188), "R225.1": (243.675, 185.25), "R225.2": (245.325, 185.25),
    "R226.1": (256.675, 187), "R226.2": (258.325, 187), "R227.1": (271.25, 183.675),
    "R227.2": (271.25, 185.325), "R228.1": (284.25, 183.675), "R228.2": (284.25, 185.325),
    "R229.1": (243.675, 198.25), "R229.2": (245.325, 198.25), "R230.1": (258.25, 196.675),
    "R230.2": (258.25, 198.325), "U16.3": (247.525, 186.635), "U17.3": (260.525, 186.635),
    "U17.4": (260.525, 187.905), "U18.3": (273.525, 186.635), "U19.3": (286.525, 186.635),
    "U20.3": (247.525, 199.635), "U21.3": (260.525, 199.635), "C34.2": (256.275, 185.25),
    "C42.2": (256.275, 198.25)}


def eye_arrangement() -> None:
    """The eye block as acces_return() and eye_lanes() were planned against it: their free
    ends are read from the pads, but what they pass between is not, and a moved neighbour
    would be shorted or walled in silence. Raises AssertionError if a pad moved."""
    for key, was in EYE_PLANNED_AT.items():
        assert math.dist(placed.at(key), was) < 0.01, (key, placed.at(key), was)


def _offset(pts, d):
    """The polyline `pts` moved d mm to its left (seen with y down: to the right if d < 0), its
    corners mitred."""
    def shift(a, b):
        L = math.dist(a, b)
        n = ((b[1] - a[1]) / L * d, -(b[0] - a[0]) / L * d)
        return (a[0] + n[0], a[1] + n[1]), (b[0] + n[0], b[1] + n[1])
    s_ = [shift(a, b) for a, b in zip(pts, pts[1:])]
    out = [s_[0][0]]
    for (p, q), (r, t) in zip(s_, s_[1:]):
        d1, d2 = (q[0] - p[0], q[1] - p[1]), (t[0] - r[0], t[1] - r[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        u = ((r[0] - p[0]) * d2[1] - (r[1] - p[1]) * d2[0]) / den
        out.append((p[0] + d1[0] * u, p[1] + d1[1] * u))
    return out + [s_[-1][1]]


def _bevel(pts, k, c):
    """The polyline `pts` with its corner k cut off c mm back along both sides."""
    q = pts[k]

    def back(o):
        L = math.dist(q, o)
        return (q[0] + (o[0] - q[0]) / L * c, q[1] + (o[1] - q[1]) / L * c)
    return pts[:k] + [back(pts[k - 1]), back(pts[k + 1])] + pts[k + 1:]


def acces_return() -> list[dict]:
    """ACCESIO_AGND's hand-planned copper, one connected piece."""
    out = []

    def t(layer, *pts):
        out.append({"track": {"net": "ACCESIO_AGND", "layer": layer, "width": W_ACC,
                              "pts": [[round(x, 4), round(y, 4)] for x, y in pts]}})

    def v(x, y):
        out.append({"via": {"net": "ACCESIO_AGND", "at": [round(x, 4), round(y, 4)], **VIA}})
    j1, j10 = placed.at("J19.1"), placed.at("J19.10")
    Y = ACC_Y
    t(I2, j1, (ACC_X + 2.0, j1[1]), (ACC_X, j1[1] - 2.0), (ACC_X, Y + ACC_C), (ACC_X - ACC_C, Y),
      (ACC_XW, Y))
    # J19.10 past D28.3 to the column, on B.Cu
    t(B, j10, (ACC_X + 2.0, j10[1]), (ACC_X, j10[1] + 2.0), (ACC_X, SPUR_Y))
    # the spur past D26
    sx, sy = SPUR_X, SPUR_Y
    v(ACC_X, sy)
    v(ACC_X - ACC_C, Y)
    t(B, (ACC_X, sy), (sx + 1.0, sy), (sx, sy - 1.0), (sx, Y + sx - (ACC_X - ACC_C)),
      (ACC_X - ACC_C, Y))
    # U19 (R228) and U18 (R227), the shield 1k on end west of pin 2
    x, y = placed.at("R228.1")
    v(x + 0.15, Y)
    t(B, (x + 0.15, Y), (x + 0.15, y + 3.3), (x - 1.05, y + 2.1), (x - 1.05, y))
    v(x - 1.05, y)
    t(F, (x - 1.05, y), (x, y))
    x, y = placed.at("R227.1")
    v(x - 0.85, Y)
    t(B, (x - 0.85, Y), (x - 0.85, y + 2.3), (x - 1.05, y + 2.1), (x - 1.05, y))
    v(x - 1.05, y)
    t(F, (x - 1.05, y), (x, y))
    # U17 (R226, below pin 2's row) and U21 (R230, on end), from one via
    x, y = placed.at("R226.1")
    xb = x + 1.22
    v(xb, Y)
    t(B, (xb, Y), (xb, y + 2.27), (x, y + 1.05))
    v(x, y + 1.05)
    t(F, (x, y + 1.05), (x, y))
    x, y = placed.at("R230.1")
    xv, yv = x - 1.05, y + 0.42
    t(B, (xb, Y), (xb, Y + 1.0), (xv, Y + 1.0 + xb - xv), (xv, yv))
    v(xv, yv)
    t(F, (xv, yv), (xv + 0.42, y), (x, y))
    # U16 (R225) and U20 (R229), lying in pin 2's row, from the trunk's west end
    v(ACC_XW, Y)
    x, y = placed.at("R225.1")
    xb = x + 1.17
    d = ACC_XW - xb
    t(B, (ACC_XW, Y), (xb, Y - d), (xb, y + 2.22), (x, y + 1.05))
    v(x, y + 1.05)
    t(F, (x, y + 1.05), (x, y))
    x, y = placed.at("R229.1")
    t(B, (ACC_XW, Y), (xb, Y + d), (xb, y - 0.12), (x, y + 1.05))
    v(x, y + 1.05)
    t(F, (x, y + 1.05), (x, y))
    return out


def eye_lanes() -> list[dict]:
    """Five clamp nodes' own lanes on L3 beside the return, each from beside its resistor (R28 to R33)
    to beside its receiver's pin 3, LP's first via and RP's second (a hop to F.Cu before RX's lane turns
    north across its way)."""
    Y, X = ACC_Y, ACC_X

    def path(y0, xw):
        return [(X, y0), (X, Y + ACC_C), (X - ACC_C, Y), (xw, Y)]
    o1, o2, o3 = LANE_1, LANE_1 + LANE_P, LANE_1 + 2 * LANE_P
    ends = {}
    # south of the return (inside the corner): LX, LP; north: LY, RX, RP
    xw = placed.at("U16.3")[0] - 1.58
    c = 0.4
    p = _offset(path(placed.at("D23.3")[1] - 1.0, xw + c), o1)
    ends["LX"] = p + [(xw, p[-1][1] - c), (xw, placed.at("U16.3")[1] + 0.5)]
    y = Y + o2
    lx, ly = LP_VIA
    ends["LP"] = [(lx, ly), (lx - (ly - y), y), (xw + c, y), (xw, y + c),
                  (xw, placed.at("U20.3")[1] - 0.5)]
    xl = placed.at("U17.3")[0] - 1.52
    p = _offset(path(placed.at("R29.2")[1] - 1.05, xl + 1.0), -o1)
    ends["LY"] = p + [(xl, p[-1][1] - 1.0), (xl, placed.at("U17.4")[1] + 0.6)]
    xr = placed.at("U18.3")[0] - 2.02
    p = _offset(path(placed.at("R30.2")[1] - 1.6, xr + 1.0), -o2)
    p = _bevel(p, 2, 0.1)        # makes room for RP's own cut
    ends["RX"] = p + [(xr, p[-1][1] - 1.0), (xr, placed.at("U18.3")[1] + 0.5)]
    xe = placed.at("R228.1")[0] - 0.9
    p = _offset(path(Y + ACC_C + 1.0, xe + 0.3), -o3)[1:]
    p = [(299.6, p[0][1] - (p[0][0] - 299.6))] + p[1:] + [(xe, Y - RP_VIA)]
    ends["RP"] = _bevel(p, 1, 0.2)      # mitred, its corner is 1.66 mm off the return's (K-15)
    return [{"track": {"net": f"A_EYE_{e}_CLAMP", "layer": I2, "width": W_AN,
                       "pts": [[round(x, 4), round(y, 4)] for x, y in p]}}
            for e, p in ends.items()] \
        + [{"via": {"net": n, "at": [round(x, 4), round(y, 4)], **VIA}}
           for n, (x, y) in (("A_EYE_RP_CLAMP", (xe, Y - RP_VIA)), ("A_EYE_LP_CLAMP", LP_VIA))]


def fixed():
    eye_arrangement()
    return acces_return() + eye_lanes()


PAIR_ORDER = ["LX", "LY", "RX", "LP", "RP", "RY"]
PAIR_R = 1.6             # K-15's bound


def _capsule(a, b, r, lays):
    """Every point within r of segment a-b: the rectangle beside it, and a 16-sided polygon
    inscribed in the circle round each end."""
    from hardware.gen.route.search import Area
    out = []
    L = math.dist(a, b)
    if L > 1e-9:
        nx, ny = -(b[1] - a[1]) / L * r, (b[0] - a[0]) / L * r
        out.append(Area(((a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny),
                         (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)), tuple(lays)))
    for c in (a, b):
        out.append(Area(tuple((c[0] + r * math.cos(math.pi * k / 8),
                               c[1] + r * math.sin(math.pi * k / 8)) for k in range(16)),
                        tuple(lays)))
    return out


def pair_corridor(ctx, clamp):
    """Where a clamp node may run (K-15): within PAIR_R of its return as laid, J19's ground and,
    past the shield's 1k, the receiver's shield leg (_INN), and round its own pads."""
    out = []
    leg = clamp.replace("_CLAMP", "_INN")
    segs = [f["track"]["pts"] for f in acces_return() if "track" in f]
    segs += [t["pts"] for t in ctx.result.tracks if t["net"] == leg]
    segs += [[(p.x, p.y)] * 2 for p in placed.net_pads(leg)]
    for q in segs:
        for a, b in zip(q, q[1:]):
            out += _capsule(a, b, PAIR_R, AN)
    for p in placed.net_pads(clamp):
        out += _capsule((p.x, p.y), (p.x, p.y), 0.9, AN)
    return out


# Short joins of later stages that this stage's copper passes: a 100 ohm at its op-amp's output
# (K-19), the audio input amplifier's feedback resistor at U83, and two filters' capacitors
# at their buffers. Each keeps its straight way on F.Cu with no via (ruling 195 (h)).
LATER_JOINS = [("R83.1", "U32.7"), ("R289.1", "U83.2"), ("R289.2", "U83.1"),
               ("C169.2", "U77.8"), ("C278.2", "U118.7")]


def join_keep():
    """F.Cu over the pads of each of LATER_JOINS and between them."""
    from hardware.gen.route.search import rect_area
    out = []
    for pair in LATER_JOINS:
        b = [placed.box(k) for k in pair]
        out.append(rect_area(min(q[0] for q in b), min(q[1] for q in b),
                             max(q[2] for q in b), max(q[3] for q in b), (F,)))
    return out


def nets(board_nets):
    return [n for n in board_nets if n in NETS]


def zones():
    return []


def layers(net):
    return AN if net.startswith("A_") else (F, B)


def order(nets):
    return []


DAC_MY = 2.6     # a DAC's column reaches this far north and south of its pin rows


def dac_boxes():
    """Each DAC's column (ruling 189 (b)): its pads' box, DAC_MY north and south and between
    the split and LANE_X, where its outputs (*_DACO) leave their pins. North of each DAC
    stage 7's package crossings run on L6 at y 142.75, 143.5 and 144.45 (U80's frame), so
    a via there stands north of the first, 2.0 mm off the pin row and more."""
    out = []
    for u in DACS:
        bs = [placed.box(f"{q.ref}.{q.num}") for q in placed.pads_of(u)]
        out.append((chk.SPLIT_X, min(b[1] for b in bs) - DAC_MY,
                    LANE_X, max(b[3] for b in bs) + DAC_MY))
    return out


def lane_avoid(net):
    """Ruling 172 (b), 189 (b): where an A_* track or via of this stage may not go: west of
    LANE_X, but for a DAC's own output (*_DACO) inside its DAC's column (dac_boxes()), whose
    track centres keep 0.15 mm east of the split (the pads' copper starts 0.065 mm east of
    it)."""
    from hardware.gen.route.search import rect_area
    H = chk.BOARD_H
    if net not in DACO:
        return [rect_area(-1.0, -1.0, LANE_X, H + 1.0, AN)]
    out = [rect_area(-1.0, -1.0, chk.SPLIT_X + 0.15, H + 1.0, AN)]
    y = -1.0
    for x0, y0, x1, y1 in sorted(dac_boxes(), key=lambda b: b[1]):
        out.append(rect_area(chk.SPLIT_X, y, LANE_X, y0, AN))
        y = y1
    out.append(rect_area(chk.SPLIT_X, y, LANE_X, H + 1.0, AN))
    return out


# ---- geometry helpers ----------------------------------------------------------------------
def seg_area(a, b, r, lays=(F, B)):
    from hardware.gen.route.search import Area
    ax, ay = a
    bx, by = b
    L = math.hypot(bx - ax, by - ay)
    if L < 1e-9:
        return Area(((ax - r, ay - r), (ax + r, ay - r), (ax + r, ay + r), (ax - r, ay + r)),
                    tuple(lays))
    ux, uy = (bx - ax) / L, (by - ay) / L
    nx, ny = -uy, ux
    p = [(ax - ux * r + nx * r, ay - uy * r + ny * r), (bx + ux * r + nx * r, by + uy * r + ny * r),
         (bx + ux * r - nx * r, by + uy * r - ny * r), (ax - ux * r - nx * r, ay - uy * r - ny * r)]
    return Area(tuple(p), tuple(lays))


def polyline_free(grid, net, width, layer, pts) -> bool:
    """Every point of the polyline is a free track centre for `net` at `width` on `layer`."""
    from hardware.gen.route.grid import LI
    xs = [q[0] for q in pts]
    ys = [q[1] for q in pts]
    box = (max(0, grid.ix(min(xs) - 1)), max(0, grid.iy(min(ys) - 1)),
           min(grid.nx - 1, grid.ix(max(xs) + 1)), min(grid.ny - 1, grid.iy(max(ys) + 1)))
    blk, _ = grid.masks(net, width, box, [layer], None)
    m = blk[LI[layer]]
    step = grid.pitch / 2
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a, b)
        n = max(1, int(L / step))
        for k in range(n + 1):
            x = a[0] + (b[0] - a[0]) * k / n
            y = a[1] + (b[1] - a[1]) * k / n
            if m[grid.iy(y) - box[1], grid.ix(x) - box[0]]:
                return False
    return True


def plen(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def net_len(result, net):
    return sum(plen(t["pts"]) for t in result.tracks + [f["track"] for f in result.fixed
                                                         if "track" in f] if t["net"] == net)


def drop_specks(ctx, nets, below=0.08):
    """Take out the engine's one-cell joins (0.05 mm) of `nets`: where a hand-laid track already
    ends in a pad, the engine still goes from the copper to the pad's nearest cell. Only a track
    whose every point lies in one pad of its own net goes."""
    boxes = [(p.net, p.bbox) for p in ctx.grid.pads if p.net in nets]

    def speck(t):
        return plen(t["pts"]) < below and any(
            n == t["net"] and all(b[0] <= x <= b[2] and b[1] <= y <= b[3] for x, y in t["pts"])
            for n, b in boxes)
    ctx.result.tracks = [t for t in ctx.result.tracks if not speck(t)]


def net_vias(result, net):
    return len([v for v in result.vias + [f["via"] for f in result.fixed if "via" in f]
                if v["net"] == net])


# ---- length matching by serpentine (K-23: the header legs) --------------------------------
SERP_P = 0.9            # a bump's half-period along the segment (leg spacing)
SERP_MIN_A = 0.3        # a bump's smallest amplitude (a 0.25 mm track's own width and more)


def _touches_interior(result, grid, net, t_idx, a, b, w):
    """Does other copper of `net` (a track end, a via, a pad) meet segment a-b away from its
    two ends? Then a serpentine there would cut it off."""
    from hardware.gen.route.stage import _pt_seg
    L = math.dist(a, b)
    pts = []
    for i, t in enumerate(result.tracks):
        if t["net"] == net and i != t_idx:
            pts += [t["pts"][0], t["pts"][-1]]
    pts += [v["at"] for v in result.vias if v["net"] == net]
    for q in pts:
        d, u = _pt_seg(q[0], q[1], a[0], a[1], b[0], b[1])
        if d <= w and 0.3 < u * L < L - 0.3:
            return True
    for p in grid.pads:
        if p.net == net:
            from hardware.gen.route.stage import _poly_dist
            for k in range(11):
                x = a[0] + (b[0] - a[0]) * (0.1 + 0.08 * k)
                y = a[1] + (b[1] - a[1]) * (0.1 + 0.08 * k)
                if _poly_dist(x, y, list(p.polygon)) < w:
                    return True
    return False


def serpentine(ctx, net, extra, say):
    """Lengthen `net` by `extra` mm: square bumps on one of its straight segments, the
    smallest amplitude that fits. Returns the mm added (0 if none fits)."""
    from hardware.gen.route.stage import norm_track
    res = ctx.result
    best = None
    for i, t in enumerate(res.tracks):
        if t["net"] != net:
            continue
        w = t["width"]
        for j, (a, b) in enumerate(zip(t["pts"], t["pts"][1:])):
            S = math.dist(a, b)
            if S < 2 * SERP_P + 0.8 or _touches_interior(res, ctx.grid, net, i, a, b, w):
                continue
            ux, uy = (b[0] - a[0]) / S, (b[1] - a[1]) / S
            for k in range(1, 8):
                if 2 * SERP_P * k + 0.8 > S:
                    break
                A = round(extra / (2 * k) / 0.05) * 0.05
                if A < SERP_MIN_A or A > 3.0:
                    continue
                m = (S - 2 * SERP_P * k) / 2
                for side in (1, -1):
                    nx, ny = -uy * side, ux * side
                    pts = [tuple(a)]
                    for q in range(k):
                        bx = a[0] + ux * (m + 2 * SERP_P * q)
                        by = a[1] + uy * (m + 2 * SERP_P * q)
                        pts += [(bx, by), (bx + nx * A, by + ny * A),
                                (bx + ux * SERP_P + nx * A, by + uy * SERP_P + ny * A),
                                (bx + ux * SERP_P, by + uy * SERP_P)]
                    pts.append(tuple(b))
                    pts = [(round(x, 4), round(y, 4)) for x, y in pts]
                    if best is not None and A >= best[0]:
                        continue
                    if polyline_free(ctx.grid, net, w, t["layer"], pts):
                        best = (A, i, j, pts, 2 * A * k)
    if best is None:
        say(f"  {net}: no serpentine fits for {extra:.2f} mm")
        return 0.0
    A, i, j, pts, added = best
    t = res.tracks[i]
    new = t["pts"][:j] + [list(q) for q in pts] + t["pts"][j + 2:]
    res.tracks[i] = norm_track({"net": net, "layer": t["layer"], "width": t["width"],
                                "pts": new})
    ctx.grid.add_copper(res)
    say(f"  {net}: serpentine, amplitude {A:.2f} mm, +{added:.2f} mm")
    return added


def span_bump(ctx, net, extra, say, inset=0.4):
    """Lengthen `net` by `extra` mm with one square bump across the whole of a segment too
    short for a serpentine (its legs `inset` mm in from the segment's ends), the smallest
    amplitude that fits. Returns the mm added (0 if none fits)."""
    from hardware.gen.route.stage import norm_track
    res = ctx.result
    A = round(extra / 2 / 0.05) * 0.05
    if A < SERP_MIN_A or A > 3.0:
        return 0.0
    best = None
    for i, t in enumerate(res.tracks):
        if t["net"] != net:
            continue
        w = t["width"]
        for j, (a, b) in enumerate(zip(t["pts"], t["pts"][1:])):
            S = math.dist(a, b)
            if S < 2 * inset + w + 0.2:
                continue
            ux, uy = (b[0] - a[0]) / S, (b[1] - a[1]) / S
            p0 = (a[0] + ux * inset, a[1] + uy * inset)
            p1 = (b[0] - ux * inset, b[1] - uy * inset)
            # only the stretch between the bump's legs is replaced
            if _touches_interior(res, ctx.grid, net, i, p0, p1, w):
                continue
            for side in (1, -1):
                nx, ny = -uy * side, ux * side
                pts = [tuple(a), p0, (p0[0] + nx * A, p0[1] + ny * A),
                       (p1[0] + nx * A, p1[1] + ny * A), p1, tuple(b)]
                pts = [(round(x, 4), round(y, 4)) for x, y in pts]
                if best is None and polyline_free(ctx.grid, net, w, t["layer"], pts):
                    best = (i, j, pts)
    if best is None:
        say(f"  {net}: no bump fits for {extra:.2f} mm")
        return 0.0
    i, j, pts = best
    t = res.tracks[i]
    new = t["pts"][:j] + [list(q) for q in pts] + t["pts"][j + 2:]
    res.tracks[i] = norm_track({"net": net, "layer": t["layer"], "width": t["width"],
                                "pts": new})
    ctx.grid.add_copper(res)
    say(f"  {net}: bump across a segment, amplitude {A:.2f} mm, +{2 * A:.2f} mm")
    return 2 * A


def match(ctx, a, b, say):
    """K-23: make a and b the same routed length (within 0.3 mm), the shorter lengthened,
    in as few serpentines as fit (a part of the difference each, if the whole does not)."""
    for _ in range(4):
        la, lb = net_len(ctx.result, a), net_len(ctx.result, b)
        if abs(la - lb) <= 0.3:
            return
        short, d = (a, lb - la) if la < lb else (b, la - lb)
        for frac in (1.0, 0.75, 0.5, 0.35):
            if serpentine(ctx, short, d * frac, say):
                break
        else:
            for frac in (1.0, 0.75, 0.5):
                if span_bump(ctx, short, d * frac, say):
                    break
            else:
                return


# ---- the -12V plane ------------------------------------------------------------------------
def neg12_via_avoid(inset=1.0):
    """Everywhere but stage 2's -12V tree (neg12_rects(), its rectangles named there, not
    indexed), `inset` mm in: a branch's via there is on its plane. The complement of the
    union of the shrunk rectangles, as rectangles over the union's grid."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages.s02_planes import neg12_rects
    rs = [(x0 + inset, y0 + inset, x1 - inset, y1 - inset) for x0, y0, x1, y1 in neg12_rects()
          if x1 - x0 > 2 * inset and y1 - y0 > 2 * inset]
    W, H = chk.BOARD_W + 1.0, chk.BOARD_H + 1.0
    xs = sorted({-1.0, W} | {v for r in rs for v in (r[0], r[2])})
    ys = sorted({-1.0, H} | {v for r in rs for v in (r[1], r[3])})
    out = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if not any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in rs):
                out.append(rect_area(xs[i], ys[j], xs[i + 1], ys[j + 1], (F, B)))
    return out


def route(ctx):
    from hardware.gen.route.search import Copper, ViaSite, rect_area, route_connection
    from hardware.gen.route.stage import pads_of
    say = print
    t0 = time.time()
    grid = ctx.grid
    P = {p.key: p for p in grid.pads}

    def body(ref):
        """The rectangle between a SOIC-8's two pad columns: an input enters its pin from the
        outer end, so the other input keeps its inner end."""
        ps = pads_of(grid, ref)
        xw = max(p.bbox[2] for p in ps if p.num in ("1", "2", "3", "4"))
        xe = min(p.bbox[0] for p in ps if p.num in ("5", "6", "7", "8"))
        ys = [p.at[1] for p in ps]
        return rect_area(xw + 0.05, min(ys) - 1.0, xe - 0.05, max(ys) + 1.0, (F,))

    def tree(net, lays=None, **kw):
        lays = layers(net) if lays is None else lays
        if net.startswith("A_"):
            kw["avoid"] = list(kw.get("avoid") or []) + lane_avoid(net)
        kw["avoid"] = list(kw.get("avoid") or []) + joins
        # S-8: no via of another net in the -12V plane's rows' middle bands
        kw["via_avoid"] = list(kw.get("via_avoid") or []) + neg12_keep
        t = time.time()
        bad = ctx.route_net(grid, ctx.result, net, lays, ctx.earlier_nets, **kw)
        say(f"  {net}: {'ok' if not bad else 'FAILED ' + str(bad)} {time.time() - t:.1f}s "
            f"{net_len(ctx.result, net):.1f} mm {net_vias(ctx.result, net)} vias")
        if bad:
            ctx.failed[net] = bad
        return not bad

    def neg12(d, avoid=None, hop_first=False, hop_avoid=None):
        """The -12V branch to clamp diode d's pad 1 (Notes from R3): on F.Cu to its own via
        in the -12V plane; where F.Cu is walled (or with hop_first), a via beside the pad, not
        in hop_avoid, and B.Cu to a second via in the plane."""
        p = P[f"{d}.1"]
        va = neg12_via_avoid()
        path = None if hop_first else route_connection(
            grid, "-12V", [p], [ViaSite()], (F,), allow_via=False, via_avoid=va,
            max_cost=30.0, avoid=avoid)
        if path is not None:
            ctx.result.add_path(path)
            grid.add_copper(ctx.result)
            say(f"  -12V {p.key}: F.Cu, {sum(plen(t['pts']) for t in path.tracks()):.1f} mm")
            return
        hop = route_connection(grid, "-12V", [p], [ViaSite()], (F,), allow_via=False,
                               max_cost=6.0, avoid=avoid, via_avoid=hop_avoid)
        if hop is not None:
            ctx.result.add_path(hop)
            grid.add_copper(ctx.result)
            v = hop.vias()[0]["at"] if hop.vias() else hop.cells[-1][1:]
            path = route_connection(
                grid, "-12V", [Copper("-12V", layers=(B,), clip=(v[0] - 0.35, v[1] - 0.35,
                                                                v[0] + 0.35, v[1] + 0.35))],
                [ViaSite()], (B,), allow_via=False, via_avoid=va, max_cost=60.0, avoid=avoid)
            if path is not None:
                ctx.result.add_path(path)
                grid.add_copper(ctx.result)
                say(f"  -12V {p.key}: via and B.Cu, "
                    f"{sum(plen(t['pts']) for t in hop.tracks() + path.tracks()):.1f} mm")
                return
        ctx.failed.setdefault("-12V", []).append(p.key)
        say(f"  -12V {p.key}: FAILED")

    from hardware.gen.route.stages.keeps import neg12_via_bands
    neg12_keep = neg12_via_bands()
    joins = join_keep()
    # no signal via within 1.5 mm of a clamp diode's -12V pad, whose branch comes in step 3,
    # and each one's way out (an F.Cu stub to a via site, escape.ways) reserved till then
    d_keep = [seg_area(P[f"{d}.1"].at, P[f"{d}.1"].at, 1.5) for d in CLAMP_DIODES]
    from hardware.gen.route.stages.escape import ways
    d_ways = ways(ctx, {f"{d}.1" for d in CLAMP_DIODES}, 3.0)

    # A_MIC_DAC first, straight on F.Cu (ruling 195 (c)): U88's reserved ways made it 10 mm
    # with two vias
    tree("A_MIC_DAC", (F,), allow_via=False)
    def link(net):                              # HUB2_LINKS: the part's two pins, no more
        a, b = [p for p in grid.pads if p.net == net and p.ref == HUB2_LINKS[net]]
        path = route_connection(grid, net, [a], [b], (F,), allow_via=False)
        if path is None:
            ctx.failed[net] = [b.key]
            return
        ctx.result.add_path(path)
        grid.add_copper(ctx.result)
    for n in SPARE_FB:
        tree(n, (F,), allow_via=False)
    for n in ("A_PULSE", "A_BREATH"):
        link(n)
    # the hub chain's parts: the ways out of their other pads (later stages' nets, and the
    # filter and photodiode outputs, which go last), reserved while this stage's short nets
    # are laid
    # (and U77, the mic 2 buffer, whose -12V pin 11 a probe walled between two of this
    # stage's F.Cu runs)
    hub_parts = {"U88", "U89", "U117", "U115", "U118", "U77"}
    prot = {p.key: (p.net, ways(ctx, {p.key}, 3.0)) for p in grid.pads
            if p.ref in hub_parts and p.net
            and (p.net not in COMPLETE or p.net in PD_DAC or p.net in RCF_OUT)}
    # and each filter output's way out of its receiver's end (U24 to U27's pin 3 and the
    # RC's capacitor beside it), the receivers' bodies kept out
    bodies = [body(r_) for r_ in RCF_U]
    for p in grid.pads:
        if p.net in RCF_OUT and p.ref != "U115":
            prot[p.key] = (p.net, ways(ctx, {p.key}, 3.0, avoid=bodies))
    protect = [a for _n, w in prot.values() for a in w]

    def protect_but(net):
        return [a for n, w in prot.values() if n != net for a in w]
    say(f"  protected {len(protect)} areas round {len(prot)} of the hub chain's other pads")

    # the dividers' four nets each first (local, on F.Cu with no via, K-23/vias: equal
    # counts), then each leg the same length as its twin: the shorter lengthened by a
    # serpentine
    for m_ in MISC:
        for s in ("DIV", "SHLD_DIV", "MID", "SHLD_MID"):
            tree(f"A_{m_}_{s}", (F,), allow_via=False)
    for m_ in MISC:
        match(ctx, f"A_{m_}_MID", f"A_{m_}_SHLD_MID", say)
        match(ctx, f"A_{m_}_DIV", f"A_{m_}_SHLD_DIV", say)

    # 1. the eye inputs from J19's row 2, the legs, the clamps' -12V branches, the clamp
    #    nodes, then J19's ground
    for n in DAC:
        tree(n, avoid=d_ways, via_avoid=d_keep)
    for n in EYE_INN:
        tree(n, (F,), allow_via=False)
    keep = []
    for r_ in EYE_U:
        ps = pads_of(grid, r_)
        x0 = min(p.bbox[0] for p in ps)
        p2, p3 = pads_of(grid, r_, "2")[0], pads_of(grid, r_, "3")[0]
        x1 = max(p.bbox[2] for p in ps)
        keep.append(rect_area(x0 - 1.5, p2.bbox[1] - 0.6, body(r_).bbox[2],
                              p3.bbox[3] + 0.6, (F, B)))
        keep.append(rect_area(x1, min(p.bbox[1] for p in ps) - 0.3, x1 + 1.25,
                              max(p.bbox[3] for p in ps) + 0.3, (F,)))

    # each filter receiver's "+" pin 3 entered from the outer end (step 4): its way in from
    # its RC's capacitor reserved on F.Cu, and its body kept out, while the clamps, J19's
    # ground and the hub chain are laid
    rcf_in = []
    for r_ in RCF_U:
        p3 = pads_of(grid, r_, "3")[0]
        rcf_in.append(rect_area(p3.bbox[0] - 1.8, p3.bbox[1] - 0.3, body(r_).bbox[2],
                                p3.bbox[3] + 0.3, (F,)))
        rcf_in.append(body(r_))

    def field(r_, m=0.6):
        ps = pads_of(grid, r_)
        return rect_area(min(p.bbox[0] for p in ps) - m, min(p.bbox[1] for p in ps) - m,
                         max(p.bbox[2] for p in ps) + m, max(p.bbox[3] for p in ps) + m, (F,))
    for n in [f"A_EYE_{e}_CLAMP" for e in PAIR_ORDER]:
        if n == "A_EYE_RP_CLAMP":
            for d in ("D27", "D28"):
                neg12(d, keep)
        if n == "A_EYE_RY_CLAMP":       # D25's via stands by its pad's south half
            neg12("D25", keep, hop_first=True,
                  hop_avoid=[rect_area(296.0, 195.0, 305.0, P["D25.1"].at[1] + 0.05, (F, B))])
        u = [p.ref for p in grid.pads if p.net == n and p.ref.startswith("U")]
        # K-15 (ruling 195 (a)): beside J19's ground all the way
        tree(n, avoid=[body(r_) for r_ in EYE_U] + [field(r_) for r_ in EYE_U if r_ not in u]
             + protect + rcf_in, within=pair_corridor(ctx, n))
    for d in ("D23", "D24", "D26"):
        neg12(d, keep)
    tree("ACCESIO_AGND", layer_cost={F: 1.5}, avoid=protect + rcf_in)
    # 2. the hub chain's short nets
    for n in ("A_PULSE_DACO", "A_BREATH_DACO"):
        link(n)
    # each DAC row's east pair first: its track turns east nearest the row, and the west pair
    # goes round it (or under it on In2.Cu)
    daco = sorted(DACO, key=lambda n: -max(p.at[0] for p in grid.pads
                                             if p.net == n and p.ref in DACS))
    # the filters' own nets first: each is a few mm inside its block
    for n in RCF_INNER + LB_INNER + MIC + daco + [n for n in SW_OUT if n != "A_MIC_DAC"]:
        tree(n, avoid=d_ways + protect + rcf_in, via_avoid=d_keep)
    # 4. the filter outputs into the receivers' "+" pin 3, from the outer end
    for n in RCF_OUT:
        tree(n, avoid=[body(r_) for r_ in RCF_U + EYE_U] + protect_but(n), via_avoid=d_keep)
    # 5. the photodiodes' RC nodes at U32, then the switch outputs north to them
    for n in PD_RC1:
        tree(n, avoid=protect_but(n))
    # the two longest runs of the stage (U89 to U32, 170 mm) on L3: on L1 they wall the pads
    # they pass (U55's east row) off their F.Cu ways out
    for n in PD_DAC:
        tree(n, avoid=protect_but(n), layer_cost={F: 4.0})
    # 6. ACCESIO_SHELL: one straight run from the north shell to the south, east of row 2,
    #    and the south shell on to R224.1
    w_sh = ctx.rules.width("ACCESIO_SHELL")
    for pts in shell_run():
        if polyline_free(grid, "ACCESIO_SHELL", w_sh, F, pts):
            ctx.result.add_track("ACCESIO_SHELL", F, w_sh, pts)
            grid.add_copper(ctx.result)
            say(f"  ACCESIO_SHELL: straight run {pts[0]}-{pts[-1]}")
    tree("ACCESIO_SHELL", (F, B))
    drop_specks(ctx, ACCES)
    quiet_apart(ctx, say)
    say(f"stage 8: {time.time() - t0:.0f} s, failed {sorted(ctx.failed)}")
    # the escape probe (stages 4, 6 and 7's): no later stage walled off
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    from hardware.gen.route.stages.s07_split_crossings import PRE_STUCK
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe()
    stuck += [k for k in probe_near(ctx, line) if k not in PRE_STUCK]
    say(f"escape probe: {len(stuck)} pads walled off {stuck}")
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]
    for m_ in MISC:
        for a, b in ((f"A_{m_}_MID", f"A_{m_}_SHLD_MID"), (f"A_{m_}_DIV", f"A_{m_}_SHLD_DIV")):
            say(f"  K-23 {a} {net_len(ctx.result, a):.2f} / {b} {net_len(ctx.result, b):.2f}"
                f" mm, vias {net_vias(ctx.result, a)} / {net_vias(ctx.result, b)}")


# ---- ruling 198: room round the microphones' nodes -----------------------------------------
# A_MIC_DAP and A_MIC2_DAP are 10k nodes, and the outputs beside them carry 10 kHz. These four
# nets are recorded paths, laid in place of the engine's once the stage is done: A_MIC_DAP on
# L1 over both photodiode lines, A_PD2_DAC and A_PD1_DAC further west of A_MIC2_DAP's via, and
# A_JOY_Y_DAC's east via 0.75 mm south. Elsewhere they are the engine's own ways. quiet_apart()
# stops the stage if any piece meets other copper.
QUIET_DRAWN = {
    "A_MIC_DAP": ([
        (F, [(273.15, 149.4), (273.6, 148.95)]),
        (F, [(274.4, 148.5), (278.65, 148.5)]),
        (F, [(245.15, 139.7), (247.9, 142.45), (253.2, 142.45)]),
        (I2, [(253.2, 142.45), (253.2, 144.6), (255.35, 146.75), (256.85, 146.75),
              (258.85, 148.75), (272.5, 148.75), (273.15, 149.4)]),
    ], [(273.15, 149.4), (253.2, 142.45)]),
    "A_JOY_Y_DAC": ([
        (F, [(243.5, 158.45), (242.85, 158.45), (242.35, 158.95)]),
        (F, [(260.25, 156.75), (262.0, 155.0), (263.7, 155.0), (264.3, 154.4), (269.0,
              154.4), (269.5, 154.9)]),
        (I2, [(242.35, 158.95), (243.6, 158.95), (243.8, 158.75), (250.25, 158.75),
              (250.45, 158.95), (251.8, 158.95), (252.35, 158.4), (252.35, 158.3), (253.5,
              157.15), (257.6, 157.15), (257.65, 157.2), (257.95, 157.2), (258.4, 156.75),
              (260.25, 156.75)]),
    ], [(242.35, 158.95), (260.25, 156.75)]),
    "A_PD1_DAC": ([
        (F, [(292.05, 30.15), (292.05, 31.1)]),
        (F, [(246.05, 157.15), (246.05, 159.9), (245.95, 160.0), (245.95, 160.55),
              (244.95, 161.55), (244.8, 161.55)]),
        (I2, [(292.05, 31.1), (291.05, 32.1), (291.05, 73.9), (247.55, 117.4), (247.55,
              143.3), (249.25, 145.0), (249.25, 149.75), (246.05, 152.95), (246.05,
              157.15)]),
    ], [(292.05, 31.1), (246.05, 157.15)]),
    "A_PD2_DAC": ([
        (F, [(251.55, 158.3), (251.1, 158.75), (251.1, 161.1), (250.65, 161.55), (250.5,
              161.55)]),
        (F, [(296.0, 32.15), (295.55, 32.6)]),
        (I2, [(295.55, 32.6), (291.55, 36.6), (291.55, 74.35), (252.85, 113.05), (252.85,
              136.0), (251.7, 137.15), (251.7, 144.2), (250.1, 145.8), (250.1, 152.1),
              (247.0, 155.2), (247.0, 156.4), (247.75, 157.15), (249.2, 157.15), (250.35,
              158.3), (251.55, 158.3)]),
    ], [(251.55, 158.3), (295.55, 32.6)]),
}


def draw(grid, result, net, tracks, vias, origin, keep=()) -> list:
    """Replace `net`'s copper of this stage by a drawn one: [(layer, points)] and via centres.
    `keep`: tracks and vias of its own to lay again as they were, not checked. Returns what
    hard copper of others blocks the drawn part (ways only held for a later stage do not)."""
    grid.remove_net(net, origin)
    result.tracks[:] = [t for t in result.tracks if t["net"] != net]
    result.vias[:] = [v for v in result.vias if v["net"] != net]
    cells = [("via", *at) for at in vias]
    for layer, pts in tracks:
        for a, b in zip(pts, pts[1:]):
            n = max(1, math.ceil(math.dist(a, b) / 0.05))
            cells += [(layer, *(a[i] + (b[i] - a[i]) * k / n for i in (0, 1)))
                      for k in range(n + 1)]
    bad = grid.blockers(cells, net, W_AN)
    for at in vias:
        result.add_via(net, at, **VIA)
    for layer, pts in tracks:
        result.add_track(net, layer, W_AN, pts)
    for d in keep:
        (result.vias if "at" in d else result.tracks).append(d)
    return bad


def quiet_apart(ctx, say) -> None:
    """QUIET_DRAWN's four nets laid as recorded, all four taken off first."""
    origin = f"stage-{STAGE:02d}"
    for net in QUIET_DRAWN:
        ctx.grid.remove_net(net, origin)
    for net, (tracks, vias) in QUIET_DRAWN.items():
        bad = draw(ctx.grid, ctx.result, net, tracks, vias, origin)
        ctx.grid.add_copper(ctx.result, origin=origin)
        say(f"  {net}: drawn, {'ok' if not bad else 'blocked by ' + str(bad)}")
        if bad:
            ctx.failed.setdefault(net, []).append(f"drawn: {bad}")


PROBE_NEAR = 3.0
PROBE_TRACK = 5.0


def probe_near(ctx, line) -> list[str]:
    """The shared escape probe (escape.probe_near), for this stage's COMPLETE."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, COMPLETE, near=PROBE_NEAR, track=PROBE_TRACK)
