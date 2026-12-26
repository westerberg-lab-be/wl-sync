"""Stage 9 (task R10; re-planned for rev B by task 10; re-cut for the fiber board by task 11
batch 4, ruling 190): the analog distribution, routing-brief §3 step 9 (K-18 to K-22, G-16,
G-17). L4 joined the lane on 2026-12-24 (ruling 196, the user's decision).

The fiber board has no coax front end and no mux bank (rulings 83, 157). Each analog channel
leaves its receiver or filter (stage 8 lays everything up to there, ruling 189 (a)) and this
stage takes it on:
- THE DISTRIBUTION (DIST): each receiver's output (pins 5 and 6, and the filter capacitor on
  it where the chain has one) to its NI buffer input (U31 to U34, U119) and, for the task-PC
  channels, its task-PC buffer input (U35 to U37); A_ACC also to its comparator's resistor
  R117, A_LEVER to U36 and U119, A_BUTTON to U119's two inputs, A_PD1 and A_PD2 from their
  RC parts at U32 into U32.
- THE BUFFERED COPIES: each buffer output (the op-amp's output and its feedback pin) to its
  own 100 Ohm (K-19), *_NI_BUF, *_TPC_BUF and the camera PCs' *_CAM_BUF; then each 100 Ohm
  to its connector pin, *_NI to J36 (rack-end, north), *_TPC to J2 (rack-end, south), and
  A_MIC_CAM and A_MIC2_CAM to J58. A_LEVER_NI, A_BUTTON_NI and A_ACC_CAM (the trio and the
  camera pair across the split), and A_PD1_NI_BUF and A_PD2_NI_BUF (B-17), are stage 7's.
- AISENSE (J2.62, J36.62, AGND): each by its own trace to a via at its buffer bank (K-20).
- THE AUDIO (K-22, G-17, rulings 157 (h), 167): AO_GND_TPC from J2 pins 54 and 55 to the
  references R274, R275, R288 and R293, a trace with no pour; AO_L_TPC and AO_R_TPC beside
  it from J2 to R221/R286 and R222/R291; and the two line-out taps to the MISC headers,
  AO_R_BNC beside its shield leg A_MISC2_AOG to J30 and R68/R70, AO_L_BNC beside
  A_MISC3_AOG to J32 and R74/R76.
PD1_COMP_PFI is stage 7's (it completes it, on L6, ruling 188 (c)); this stage keeps the J2
AI and AO traces off it (K-21, below). MISC1 is gone (task 2).

Board frame, mm, y down; every place is read from the placed pads or stage 2's outlines.
Rules every track and via keeps:
- THE LANE (ruling 172 (b), 190 (b), 196 (a)): every net on L1 (F.Cu) or L3 (In2.Cu), each
  over L2's AGND, and the nets of L4_NETS also on L4 (In3.Cu), over L5's +/-12 V, where they
  find no cheaper way (L4_COST); all at x >= LANE_X; but where a pad of the net stands west
  of it (R278.1, A_ACC_CAM_BUF's 100 Ohm beside J59, and R366.1, A_LEVER_NI_BUF's beside the trio), in a window from the pad
  east to the lane, the pad's height and LANE_WIN more each side;
- ruling 196 (c): no L4 track within quiet_nodes.KEEP_MM, in plan, of a high-impedance node's
  L3 or L4 copper, vias or plated pads, and no node takes more than quiet_nodes.MAX_STEPS from
  all the analog nets together, on every layer (the five of quiet_nodes.LISTED excepted): a
  layout that does fails the stage. The last step (quiet_up()) is for this;
- K-18: inside stage 2's AGND domain less 0.3 mm (AGND_REGION), and off the K-20 notches
  round J2.62 and J36.62 (notch_keep), so every A_* track on L1 or
  L3 lies over L2's AGND for its whole length;
- every via 0.6 mm on a 0.3 mm drill (N-14), none within 0.2 mm of an SMD pad (N-16), and
  none in the -12V tree's via bands (keeps.neg12_via_bands(), ruling 189 (d): S-8 and
  stage 2's NECK on In4), and no searched one inside mouths(), the +12V pour's narrow places.
  Recorded vias stand there (ruling 202 (h)); later stages import no_via(net), which adds
  quiet_mouths();
- N-13's 0.6 mm round every panel net (the *_NI, *_TPC and *_CAM nets, AO_*_TPC and
  AO_GND_TPC) is the engine's, from the rules, on the outer layers; on In2.Cu 0.2 mm, which
  is how J2's and J36's inner columns are left (1.14 mm between pins);
- K-21 (rev B fiber, §15): PD1_COMP_PFI runs on L6 at constant y to J2 pin 38. Every J2 AI
  or AO trace keeps K21_GAP from it outside J2's pin field, but where it crosses it: there
  each crossing net passes through a window square to PFI's run (k21_keep()).

In the order routed (route()):
0. BY HAND: the audio trio and pairs, J2's entries (fixed()); the lanes of the crowded places,
   J36's and U32's entries, the eye gate and the south-east corner (lanes(), the stage's own
   copper, so that the driver trims what a run leaves unused).
1. RESERVATIONS: every pad of this stage's nets, and every signal pad of the later stages' nets
   in the lane, has its way out found and reserved, each net keeping out of every way but its
   own; and stage 12's rail and ground pads there have their ways to the planes planned all
   together, as stage 12 plans them (plane_ways.lay()), and held as copper until the stage is
   done. Without this the trunks walled pads in (U36.11, U20.1: HOLD_FIRST).
2. AISENSE, J2's and J36's (K-20).
3. THE AUDIO: what fixed() left open of it (K-22).
4. THE AUDIO ADC AND THE INTAN'S COPIES: AADC_L_AMP and AADC_R_AMP first, then the parts at
   the ADC, the Intan's two, then the four long inputs.
5. A_PD1, A_PD2 and the buffer outputs, the shortest first.
6. THE CONNECTOR OUTPUTS: *_CAM, *_NI, *_TPC; 7. A_BUTTON, then THE TRUNKS, each receiver
   output to its buffer inputs, then the TAPS to their other pads. In the groups *_NI, *_TPC,
   trunks and taps a net that finds no way takes up those in its way, and they are routed
   again after it (together()). 8. square_up(): the crossing of PD1_COMP_PFI made square (K-21).
9. quiet_up() (ruling 198), for the noise: A_BUTTON, A_EYE_LP_NI and A_PD2 routed again with
room round them; five of the audio ADC's nets (AUDIO) and one piece each of A_EYE_LP and A_AMB
are RECORDED PATHS, laid as written.

Then the escape probe (stages 4 to 8's): no later stage's pad walled off, but stage 7's
PRE_STUCK. Then ruling 196 (c) over all the copper.

COMPLETE: the nets of COMPLETE. Partial: AGND. DUE: G-16, G-17 (the R10 row).
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402
from keeps import neg12_via_bands  # noqa: E402

BW, BH = chk.BOARD_W + 1.0, chk.BOARD_H + 1.0     # beyond the board, for areas that run off it

STAGE = 9
NAME = "analog-distribution"
DUE = ["G-16", "G-17"]

F, B, I1, I2, I3 = "F.Cu", "B.Cu", "In1.Cu", "In2.Cu", "In3.Cu"
AN = (F, I2)               # ruling 172 (b): L1 and L3, each over L2's AGND (L4: L4_NETS)
ALL = (F, B, I2, I3)
VIA = {"size": 0.6, "drill": 0.3}
W_AN = 0.25
LANE_X = 236.0             # ruling 172 (b)
LANE_WIN = 0.6             # a lane window's margin round its pad

# ---- the nets (ruling 190 (a)) --------------------------------------------------------------
EYE4 = ["EYE_LX", "EYE_LY", "EYE_RX", "EYE_RY"]
CH = EYE4 + ["EYE_LP", "EYE_RP", "AMB", "ACC", "JOY_X", "JOY_Y", "MISC2", "MISC3", "MIC",
             "MIC2", "LEVER", "BUTTON", "PD1", "PD2"]
DIST = [f"A_{c}" for c in CH]
# the NI buffer outputs (A_PD1_NI_BUF and A_PD2_NI_BUF are stage 7's, B-17)
NI_BUF = [f"A_{c}_NI_BUF" for c in CH if c not in ("PD1", "PD2")]
# the NI connector nets (A_LEVER_NI and A_BUTTON_NI are stage 7's, the trio to J45)
NI = [f"A_{c}_NI" for c in CH if c not in ("LEVER", "BUTTON")]
TPC_CH = EYE4 + ["JOY_X", "JOY_Y", "MISC2", "MISC3", "LEVER", "BUTTON"]
TPC_BUF = [f"A_{c}_TPC_BUF" for c in TPC_CH]
TPC = [f"A_{c}_TPC" for c in TPC_CH]
CAM_BUF = ["A_ACC_CAM_BUF", "A_MIC_CAM_BUF", "A_MIC2_CAM_BUF"]
CAM = ["A_MIC_CAM", "A_MIC2_CAM"]          # A_ACC_CAM is stage 7's (ruling 187)
AO_TPC = ["AO_L_TPC", "AO_R_TPC"]
AO_BNC = ["AO_L_BNC", "AO_R_BNC"]
AOG = ["A_MISC2_AOG", "A_MISC3_AOG"]
# K-22: each audio signal and the return it runs beside
PAIRS = {"AO_L_TPC": "AO_GND_TPC", "AO_R_TPC": "AO_GND_TPC",
         "AO_R_BNC": "A_MISC2_AOG", "AO_L_BNC": "A_MISC3_AOG"}
AUDIO = ["AO_GND_TPC"] + AO_TPC + AOG + AO_BNC
AADC_AMP = ["AADC_L_AMP", "AADC_R_AMP"]
AADC_LOCAL = ["AADC_L_F", "AADC_R_F", "AADC_VINL", "AADC_VINR", "AADC_VREF"]
AADC_IN = ["AADC_L_P", "AADC_L_N", "AADC_R_P", "AADC_R_N"]
INTAN_BUF = ["INTAN_AO1_BUF", "INTAN_AO2_BUF"]
INTAN = ["INTAN_AO1", "INTAN_AO2"]
BUF_OUT = NI_BUF + TPC_BUF + CAM_BUF
CONN = NI + TPC + CAM
COMPLETE = sorted(DIST + BUF_OUT + CONN + AUDIO + AADC_AMP + AADC_LOCAL + AADC_IN + INTAN_BUF
                  + INTAN)
NETS = COMPLETE + ["AGND"]

# ruling 196 (the user, 2026-12-24): the nets that may use L4 (In3.Cu), over L5's +/-12 V: the
# long trunks, in the order laid, and the NI outputs, at a price that leaves them on L1 and L3
# where they have a way there
TRUNKS = [f"A_{c}" for c in ("MISC3", "EYE_LP", "EYE_RP", "AMB", "EYE_RY", "EYE_RX", "EYE_LY",
                             "EYE_LX", "JOY_Y", "MISC2", "ACC", "JOY_X", "MIC", "MIC2", "LEVER")]
L4_NETS = TRUNKS + NI
# against L1 and L3, a mm for a mm. With no preference for its direction the trunks took 1190 mm
# of L4, not 620; at 3.0 they shut each other in
L4_COST = {n: 4.0 if n in NI else 1.5 for n in L4_NETS}
QUIET_MARGIN = 0.02        # the grid's own
HOLD_FIRST = ("U36.11", "U20.1")    # stage 12's pads the trunks walled in: planned first

NI_BANK = ["U31", "U32", "U33", "U34"]
TPC_BANK = ["U35", "U36", "U37"]
BUFFERS = NI_BANK + TPC_BANK + ["U119"]


def _r(v):
    return round(v + 0.0, 4)


def _inset(poly, d):
    """A rectilinear polygon moved d inward, edge by edge (each vertex by the sum of its two
    edges' inward normals)."""
    n = len(poly)
    area = sum(poly[k][0] * poly[(k + 1) % n][1] - poly[(k + 1) % n][0] * poly[k][1]
               for k in range(n))
    sgn = 1.0 if area > 0 else -1.0

    def normal(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        return (-dy / L * sgn, dx / L * sgn)
    out = []
    for k in range(n):
        a, v, b = poly[k - 1], poly[k], poly[(k + 1) % n]
        n1, n2 = normal(a, v), normal(v, b)
        out.append((_r(v[0] + d * (n1[0] + n2[0])), _r(v[1] + d * (n1[1] + n2[1]))))
    return out


def _agnd_region():
    from hardware.gen.route.stages.s02_planes import AGND_OUTLINE
    return _inset(AGND_OUTLINE, 0.3)


# K-18: stage 2's AGND domain (s02_planes.AGND_OUTLINE), held 0.3 mm inside its edges
AGND_REGION = _agnd_region()


def _field(ref):
    ps = [p for p in placed.footprint(ref).pads if p.num.isdigit()]
    return (min(p.x for p in ps), min(p.y for p in ps), max(p.x for p in ps),
            max(p.y for p in ps))


def _bank_box(refs, m=4.0):
    ps = [p for r in refs for p in placed.footprint(r).pads]
    return (_r(min(p.x for p in ps) - m), _r(min(p.y for p in ps) - m),
            _r(max(p.x for p in ps) + m), _r(max(p.y for p in ps) + m))


# K-20: where each AISENSE trace may meet the plane: its buffer bank (J2's the task-PC
# buffers, J36's the NI buffers), their pads' box 4 mm wider all round
AISENSE_VIA_BOX = {"J2": _bank_box(TPC_BANK), "J36": _bank_box(NI_BANK)}
# J2's and J36's pin fields, their pad centres 1.0 mm wider all round (K-21's "outside the pin
# field"; the connectors' escapes run on In2.Cu inside them)
PIN_FIELD_M = 1.0


def pin_field(ref):
    x0, y0, x1, y1 = _field(ref)
    return (_r(x0 - PIN_FIELD_M), _r(y0 - PIN_FIELD_M), _r(x1 + PIN_FIELD_M),
            _r(y1 + PIN_FIELD_M))


# S-8 and stage 2's NECK on In4 (ruling 189 (d)): the -12V tree's via bands, from keeps.py.
# no_via() is what the later stages import from here.

def no_via(net=None):
    """Where a later stage lays no via of `net`: the -12V tree's bands, and the narrow places of
    the +12V pour (mouths() and quiet_mouths()), which bind every net but +12V itself."""
    return neg12_via_bands() + ([] if net == "+12V" else mouths() + quiet_mouths())


def mouths():
    """Where stage 2's +12V pour (L5) passes between a -12V pour or the board's parts in under
    5 mm: no via of this stage there, so that stage 2's NECK (2.0 mm) holds."""
    # the third: a via there and one of J2's west rows leave the pour 1.9 mm. The last: west of
    # stage 8's A_PD1_DAC via, the pour's way round once stage 12's vias are in (1.81 mm with
    # A_EYE_LX_NI's there)
    return [_rect(258.4, 141.0, 261.2, 147.2, ALL), _rect(303.2, 121.5, 308.6, 149.0, ALL),
            _rect(305.4, 112.0, 308.6, 121.5, ALL), _rect(303.2, 23.0, 307.3, 33.0, ALL),
            _rect(287.5, 28.0, 291.9, 33.5, ALL)]


# ---- K-22: the audio trio J2 to the resistors, by hand ---------------------------------------
TRIO = (("R", "AO_R_TPC", 0.25), ("G", "AO_GND_TPC", 0.2), ("L", "AO_L_TPC", 0.25))


# the parts the hand-laid pieces (fixed(), lanes()) start from or pass within 0.45 mm of: two
# pads of each and where they stood when the pieces were planned
PLANNED_AT = {
    "C37": ("1", 260.5, 189.725, "2", 260.5, 191.275),
    "C279": ("1", 257.5, 178.725, "2", 257.5, 180.275),
    "J2": ("1", 309.185, 102.045, "68", 314.9, 143.955),
    "J30": ("1", 274.0, 222.0, "6", 276.54, 227.08),
    "J32": ("1", 286.0, 222.0, "6", 288.54, 227.08),
    "J36": ("1", 309.185, 15.045, "68", 314.9, 56.955),
    "R28": ("1", 303.575, 212.5, "2", 301.925, 212.5),
    "R39": ("1", 292.25, 29.825, "2", 292.25, 28.175),
    "R93": ("1", 301.675, 50.75, "2", 303.325, 50.75),
    "R221": ("1", 310.5, 154.575, "2", 310.5, 152.925),
    "R222": ("1", 318.0, 153.325, "2", 318.0, 151.675),
    "R274": ("1", 315.5, 153.075, "2", 315.5, 151.425),
    "R275": ("1", 308.825, 152.0, "2", 307.175, 152.0),
    "R286": ("1", 314.25, 148.325, "2", 314.25, 146.675),
    "R288": ("1", 312.5, 149.575, "2", 312.5, 147.925),
    "R291": ("1", 309.575, 147.0, "2", 307.925, 147.0),
    "R293": ("1", 310.825, 148.75, "2", 309.175, 148.75),
    "U16": ("1", 247.525, 184.095, "8", 252.475, 184.095),
    "U20": ("1", 247.525, 197.095, "8", 252.475, 197.095),
    "U26": ("1", 247.525, 210.095, "8", 252.475, 210.095),
    "U32": ("1", 294.525, 22.19, "14", 299.475, 22.19)}


def arrangement():
    """fixed() and lanes() are drawn for the parts as they stand: a part of PLANNED_AT turned or
    moved stops the stage here rather than laying copper across its pads."""
    for ref, (a, ax, ay, b, bx, by) in PLANNED_AT.items():
        for k, x, y in ((a, ax, ay), (b, bx, by)):
            assert math.dist(placed.at(f"{ref}.{k}"), (x, y)) < 0.02, (ref, k)


def audio_trio():
    out = []

    def t(net, layer, *pts):
        w = 0.2 if net == "AO_GND_TPC" else 0.25
        out.append({"track": {"net": net, "layer": layer, "width": w,
                              "pts": [[_r(x), _r(y)] for x, y in pts]}})

    def v(net, x, y):
        out.append({"via": {"net": net, "at": [_r(x), _r(y)], **VIA}})
    R, G, L = "AO_R_TPC", "AO_GND_TPC", "AO_L_TPC"
    at = placed.at
    j21, j22, j54, j55 = (at(f"J2.{k}") for k in (21, 22, 54, 55))
    xl = j21[0] - 2.35
    xg, xr = xl - 0.63, xl - 1.26
    # out of the field
    yl = j22[1] + 0.155
    yg = yl - 0.425
    t(R, I2, j21, (xr + 0.6, j21[1]), (xr, j21[1] + 0.6), (xr, 155.7), (xr + 0.755, 156.455),
      (317.0, 156.455), (at("R222.1")[0], 155.455), (at("R222.1")[0], at("R222.1")[1] + 0.9))
    v(R, at("R222.1")[0], at("R222.1")[1] + 0.9)
    t(R, F, (at("R222.1")[0], at("R222.1")[1] + 0.9), at("R222.1"))
    t(G, I2, j54, j55, (310.565, j55[1]), (309.9, yg), (xg + 0.6, yg), (xg, yg + 0.6),
      (xg, 155.2), (xg + 0.63, 155.83), (315.0, 155.83), (at("R274.1")[0], 155.33),
      (at("R274.1")[0], at("R274.1")[1] + 0.9))
    v(G, at("R274.1")[0], at("R274.1")[1] + 0.9)
    t(G, F, (at("R274.1")[0], at("R274.1")[1] + 0.9), at("R274.1"))
    t(L, I2, j22, (j22[0] - 0.155, yl), (xl + 0.6, yl), (xl, yl + 0.6), (xl, 154.7), (xl + 0.5, 155.2),
      (311.13, 155.2), (311.5, 154.83), (311.5, 154.57))
    v(L, 311.5, 154.57)
    t(L, F, (311.5, 154.57), at("R221.1"))
    # R275.1 from the return's south lane
    x, y = at("R275.1")
    v(G, x, 155.83)
    t(G, F, (x, 155.83), (x, y))
    # the north branch: R291, R293 and R288, R286
    x, y = at("R291.1")
    v(R, xr, 145.6)
    t(R, F, (xr, 145.6), (x - 0.5, 145.6), (x, 146.1), (x, y))
    t(L, I2, (xl, 147.05), (xl + 0.8, 147.85), (308.6, 147.85), (309.83, 149.08), (313.8, 149.08),
      (314.25, 149.23))
    v(L, 314.25, 149.23)
    t(L, F, (314.25, 149.23), at("R286.1"))
    v(G, xg, 148.5)
    t(G, F, (xg, 148.5), (307.6, 148.5))
    v(G, 307.6, 148.5)
    x, y = at("R293.1")
    t(G, I2, (307.6, 148.5), (308.4, 148.5), (309.6, 149.7), (x, 149.73))
    v(G, x, 149.73)
    t(G, F, (x, 149.73), (x, y), at("R288.1"))
    return out


PAIR_P = 0.46        # a pair's pitch: 0.25 + 0.2 and the grid's 0.01


def audio_pairs():
    """AO_L_BNC beside A_MISC3_AOG to J32, AO_R_BNC beside A_MISC2_AOG to J30, on L3."""
    from hardware.gen.route.stages.s08_analog_front_ends import _offset
    out = []

    def t(net, layer, *pts):
        out.append({"track": {"net": net, "layer": layer, "width": W_AN,
                              "pts": [[_r(x), _r(y)] for x, y in pts]}})

    def v(net, x, y):
        out.append({"via": {"net": net, "at": [_r(x), _r(y)], **VIA}})
    at = placed.at
    LB, LG, RB, RG = "AO_L_BNC", "A_MISC3_AOG", "AO_R_BNC", "A_MISC2_AOG"
    # pair L: out of the trio's bay south of the board's hole, a hop on F.Cu over the trio
    v(LB, 310.5, 152.02)
    t(LB, F, at("R221.2"), (310.5, 152.02))
    t(LB, I2, (310.5, 152.02), (311.0, 152.53), (312.27, 153.8), (313.5, 153.8), (313.9, 154.2))
    v(LB, 313.9, 154.2)
    t(LB, F, (313.9, 154.2), (313.9, 157.15))
    v(LB, 313.9, 157.15)
    v(LG, 307.5, 153.1)
    t(LG, F, at("R275.2"), (307.5, 153.1))
    t(LG, I2, (307.5, 153.1), (307.8, 153.4), (311.227, 153.4), (312.7, 154.873))
    v(LG, 312.7, 154.9)
    t(LG, F, (312.7, 154.9), (312.7, 157.15))
    v(LG, 312.7, 157.15)
    p1, p2, r1, r2 = at("J32.1"), at("J32.2"), at("J30.1"), at("J30.2")
    ym = p1[1] + 1.27          # between the header's first two rows
    lane = [(313.0, 157.45), (313.0, 216.6), (312.0, 217.6), (291.2, 217.6), (290.2, 218.6),
            (290.2, 221.2)]
    t(LG, I2, (312.7, 157.15), *lane, (289.4, p2[1]), p2)
    q = _offset(lane, PAIR_P)
    t(LB, I2, (313.9, 157.15), (q[0][0], 157.6), *q[1:-1], (q[-1][0], ym - 0.65),
      (q[-1][0] - 0.65, ym), (286.8, ym), (286.2, 222.67), p1)
    # pair R: by the board's rack-end edge
    x, y = at("R274.2")
    v(RG, x + 1.0, y)
    t(RG, F, (x, y), (x + 1.0, y))
    lane = [(318.7, y + 1.3), (318.7, 224.6), (317.7, 225.6), (292.5, 225.6), (289.7, 228.4),
            (279.4, 228.4), (278.8, 227.8), (278.8, 222.5)]
    t(RG, I2, (x + 1.0, y), (317.6, y), (318.1, y + 0.5), (318.1, y + 0.7), *lane,
      (278.3, r2[1]), r2)
    q = _offset(lane, PAIR_P)
    x, y = at("R222.2")
    v(RB, x + 1.0, y)
    t(RB, F, (x, y), (x + 1.0, y))
    t(RB, I2, (x + 1.0, y), (q[0][0], y + q[0][0] - x - 1.0), *q[1:-1], (q[-1][0], ym + 0.45),
      (q[-1][0] - 0.45, ym), (274.8, ym), (274.2, 222.67), r1)
    return out


J2_VX = -1.64         # the entries' vias, from J2's first column: between it and the trio
J2_WX = -4.29         # the hops' west end


def j2_entries():
    """The ten A_*_TPC nets' last run into J2, over the audio trio."""
    out = []

    def t(net, layer, *pts):
        out.append({"track": {"net": net, "layer": layer, "width": W_AN,
                              "pts": [[_r(x), _r(y)] for x, y in pts]}})
    p = {k: placed.at(f"J2.{k}") for k in (25, 28, 30, 33, 34, 57, 60, 65, 66, 68)}
    c1, c2, c3 = p[25][0], p[28][0], p[57][0]
    xv, xw, h = c1 + J2_VX, c1 + J2_WX, 1.27
    y0 = p[57][1]            # the rows, from pin 57's
    d = 0.345                # two tracks in one gap part 0.23 mm either side of its middle here
    y5, y6, y8 = p[66][1], p[66][1] - 0.14, p[68][1]
    ways = {
        57: [(xv, y0 + h), (c1, y0 + h), (c2, y0), p[57]],
        60: [(xv, p[60][1]), (c1, p[60][1]), (c2, p[60][1] - h), (c3, p[60][1]), p[60]],
        28: [(xv, p[28][1]), p[28]],
        30: [(xv, p[30][1] - 0.02), (c1, p[30][1]), p[30]],
        65: [(xv, y5 - 1.35), (xv + 1.12, y5 - 0.23), (c1 + d, y5 - 0.23), (c2, p[65][1]), p[65]],
        66: [(xv, y6), (xv + 0.37, y5 + 0.23), (c1 + d, y5 + 0.23), (c2, y5 + h), (c3, y5), p[66]],
        34: [(xv, y8 - 0.6), (xv + 0.6, y8), p[34]],
        68: [(xv, y8 + 0.605), (xv + 0.55, y8 + 1.155), (p[68][0] - 0.6, y8 + 1.155),
             (p[68][0], y8 + 0.555), p[68]]}
    for k, pts in ways.items():
        net = placed.pad(f"J2.{k}").net
        t(net, I2, *pts)
        out.append({"via": {"net": net, "at": [_r(xv), _r(pts[0][1])], **VIA}})
        t(net, F, (xw, pts[0][1]), pts[0])
    t(placed.pad("J2.25").net, F, (xw, p[25][1]), p[25])
    t(placed.pad("J2.33").net, F, (xw, p[33][1] - 0.37), (c1, p[33][1] - 0.37))
    return out


J36_WX = -1.2          # the entries' west ends, from J36's first column


def j36_entries():
    """The A_*_NI nets that go past J36's first column, their last run into it on L3: two
    tracks a gap, in the order of the pins, no two crossing."""
    out = []
    p = {k: placed.at(f"J36.{k}") for k in (23, 25, 26, 28, 30, 31, 33, 34, 57, 58, 60, 61, 63,
                                            65, 66, 68)}
    c1, c2, c3 = p[23][0], p[26][0], p[57][0]
    xw, h, d = c1 + J36_WX, 1.27, 0.23
    f = 0.42
    e = 0.345                             # a pair keeps its lane this far past the column
    r = lambda n: p[23][1] + 1.27 * n     # noqa: E731  row n, half a pin pitch each
    y = {57: r(-1), 58: r(1), 60: r(3) - d, 26: r(3) + d, 61: r(5) - d, 28: r(5) + d,
         63: r(7) - d, 30: r(7) + d, 65: r(9) - d, 66: r(9) + d, 68: r(11) - d, 34: r(11) + d}
    via2 = {57: [(c2, r(0))], 58: [(c2 - f, r(2) - d), (c2 + f, r(2) - d), (c3, r(1))], 60: [(c2 - f, r(2) + d), (c2 + f, r(2) + d), (c3, r(3))],
            61: [(c2, r(4))], 63: [(c2, r(6))], 65: [(c2, r(8))],
            66: [(c2 - f, r(10) - d), (c2 + f, r(10) - d), (c3, r(9))], 68: [(c2 - f, r(10) + d), (c2 + f, r(10) + d), (c3, r(11))]}
    y.update({k: p[k][1] for k in (25, 31, 33)})
    # each net's column on L3, west of the field: the nets that enter first (north) furthest
    # east, so that no entry crosses a column; 0.65 mm apart, so that a via fits any of them
    col = {57: (-1.29, 36.0), 25: (-1.83, 37.0), 60: (-2.49, 38.4), 61: (-3.14, 41.5),
           28: (-3.79, 36.0), 63: (-4.44, 36.75), 30: (-5.09, 36.0), 31: (-5.74, 47.33),
           65: (-6.39, 36.0), 66: (-7.04, 43.0), 33: (-7.69, 36.0), 68: (-8.14, 36.0),
           34: (-8.59, 50.0)}

    def t(k, layer, *pts):
        out.append({"track": {"net": placed.pad(f"J36.{k}").net, "layer": layer, "width": W_AN,
                              "pts": [[_r(a), _r(b)] for a, b in pts]}})
    for k, yk in y.items():
        pts = [(c1 + (e if k in (26, 28, 30, 34, 60, 61, 63, 65, 66, 68) else 0), yk)]
        pts += via2.get(k, []) + [p[k]]
        if pts[0] == pts[1]:
            pts = pts[1:]
        if k in col:
            x = c1 + col[k][0]
            pts = [(x, col[k][1]), (x, yk - 0.5), (x + 0.5, yk)] + pts
            t(k, I2, *pts)
        else:                             # MIC2 and MISC2, from the south on L1
            xv = c1 - 1.43 if k == 26 else xw
            yv = yk + 0.23 if k == 26 else yk
            t(k, I2, (xv, yv), *(((xv + 0.23, yk),) if k == 26 else ()), *pts)
            out.append({"via": {"net": placed.pad(f"J36.{k}").net, "at": [_r(xv), _r(yv)],
                                **VIA}})
            if k == 26:
                t(k, F, (xv, yv), (xv, 57.0))
            else:
                t(k, F, (xv, yv), (c1 - 2.47 + 0.5, yv), (c1 - 2.47, yv + 0.5), (c1 - 2.47, 57.0))
    a = placed.at("R93.2")
    x = c1 - 3.32
    t(23, F, a, (x - 0.5, a[1]), (x, a[1] - 0.5), (x, p[23][1] + 0.5), (x + 0.5, p[23][1]), p[23])
    return out


def u32_ends():
    """A_EYE_LP's and A_EYE_RP's north ends: from U32.3 and .5 west on L1, then south down
    the free column west of the NI bank. Either of them, routed first, walled the other in."""
    out = []
    for key, x, y, xv in (("U32.3", 288.2, 60.0, 292.2), ("U32.5", 288.65, 59.5, 293.05)):
        a = placed.at(key)
        out.append({"track": {"net": placed.pad(key).net, "layer": F, "width": W_AN,
                              "pts": [[_r(a[0]), _r(a[1])], [_r(x + 0.5), _r(a[1])],
                                      [_r(x), _r(a[1] + 0.5)], [_r(x), y], [xv, _r(y + xv - x)]]}})
        out.append({"via": {"net": placed.pad(key).net, "at": [xv, _r(y + xv - x)], **VIA}})
        out.append({"track": {"net": placed.pad(key).net, "layer": I2, "width": W_AN,
                              "pts": [[xv, _r(y + xv - x)], [xv, 76.0]]}})
    return out


EAST = ["A_JOY_Y", "A_MISC3", "A_ACC", "A_MISC2"]     # round the eye bundle's east end
# the trunks from the eye and joystick receivers up to both buffer banks: all by the open
# board between the microphone block and J2, none through the crowded side west of it
LONG_RUN = [f"A_{c}" for c in EYE4 + ["EYE_LP", "EYE_RP", "AMB", "JOY_X", "JOY_Y", "MISC2",
                                      "MISC3"]]
# where each long run's hand-laid piece takes up its way: (north side, south side)
_GATE_N, _GATE_S = (240.0, 176.0, 266.0, 194.0), (252.0, 203.0, 262.0, 208.0)
_SE_N, _SE_S = (301.0, 188.0, 305.0, 214.0), (294.0, 215.0, 300.5, 218.0)
STOPS = {"A_JOY_X": (_GATE_N, None), "A_EYE_LP": (_GATE_N, None), "A_EYE_LX": (_GATE_N, None),
         "A_AMB": (_GATE_N, _GATE_S), "A_EYE_RP": (_GATE_N, _GATE_S),
         "A_ACC": (_SE_N, _SE_S), "A_MISC2": (_SE_N, _SE_S)}
GATE = ["A_JOY_X", "A_AMB", "A_EYE_RP", "A_EYE_LP"]    # A_JOY_X on L4, the rest west to east


def eye_gate():
    """The way north for the outputs south of stage 8's eye bundle (L3, y 193.5 to 194.6):
    three tracks on L1 between U20's two pad rows, nested so that none crosses another, with
    room on each side of them for U20.1's and U20.7's vias (stage 12), and A_JOY_X under them
    on L4 (with it on L1 too, U20.1 had no way); then each one's way on. A_EYE_LX, shut in
    with them by A_JOY_X_RCF, goes out beside them."""
    out = []

    def t(net, layer, *pts):
        out.append({"track": {"net": net, "layer": layer, "width": W_AN,
                              "pts": [[_r(x), _r(y)] for x, y in pts]}})

    def v(net, x, y):
        out.append({"via": {"net": net, "at": [_r(x), _r(y)], **VIA}})
    jx, amb, rp, lp = GATE
    u20 = placed.at("U20.6")
    lane = [None] + [249.48 + 0.45 * k for k in range(3)]
    # north of it: A_AMB to a via; A_EYE_RP and A_EYE_LP on along C37, each to a via between
    # the bundle and the -12V band (s8 bans vias from y 188.4 to 191.8 there)
    north = {1: [(lane[1], 443.855 - lane[1]), (251.455, 192.4)]}
    for k, y1, y2, xj, xe in ((2, 191.755, 192.085, 259.025, 262.0), (3, 192.215, 192.73, 258.825, 262.95)):
        m = 442.955 + 0.9 * k
        north[k] = [(lane[k], m - lane[k]), (m - y1, y1), (xj, y1), (xj + y2 - y1, y2)]
        if k == 3:
            north[k] += [(xe - y2 + 192.1, y2), (xe, 192.1)]
        else:
            north[k] += [(xe, y2)]
        x, y = north[k][-1]
        v(GATE[k], x, y)
        t(GATE[k], I2, (x, y), (x, 186.0))
    v(amb, 251.455, 192.4)
    # south of the bundle
    b = placed.at("U26.6")
    t(jx, F, b, (251.375, b[1]), (250.875, b[1] - 0.5), (250.875, 206.1))
    v(jx, 250.875, 206.1)           # between two of the via bands, and off L3's A_JOY_Y_RCF
    t(jx, I3, (250.875, 206.1), (250.0, 205.225), (250.0, 192.955), (250.555, 192.4))
    v(jx, 250.555, 192.4)
    for k, net, xs, ys, yl in ((1, amb, 252.975, 205.035, 205.695), (2, rp, 253.875, 205.035, 205.035)):
        v(net, xs, ys)
        t(net, I2, (xs, ys), *(((xs + yl - ys, yl),) if yl != ys else ()), (260.0, yl))
        yh = 204.285 - 0.46 * k
        t(net, F, (xs, ys), (xs, yh + 0.3), (xs - 0.3, yh), (lane[k] + 0.3, yh), (lane[k], yh - 0.3),
          *north[k])
    # the pocket north of the bundle, between L3's A_JOY_Y_RCF and A_AMB_RCF: three out over
    # the second on L1, abreast at 45 degrees between C279.2 and A_JOY_X_RCF's via
    b = placed.at("U16.6")
    t("A_EYE_LX", F, b, (250.95, b[1]))
    v("A_EYE_LX", 250.95, b[1])
    for net, col, (x1, y1), m, xb, d, x2 in (
            (jx, ((250.555, 192.4), (249.4, 191.245), (249.4, 185.6), (249.75, 185.25),
                  (249.75, 184.55), (251.945, 182.355)), (252.655, 182.355), 439.185, 258.755, 0.6,
             259.305),
            (amb, ((251.455, 192.4), (249.85, 190.795), (249.85, 186.0), (250.4, 185.45),
                   (250.4, 184.8), (252.2, 183.0)), (253.605, 183.005), 439.825, 259.305, 0.33,
             260.305),
            ("A_EYE_LX", ((250.95, b[1]), (250.95, 185.2), (251.95, 184.2), (254.05, 184.2)),
             (254.605, 183.645), 440.465, 260.475, 0.05, 261.305)):
        t(net, I2, *col, (x1, y1))
        v(net, x1, y1)
        t(net, F, (x1, y1), (m - y1, y1), (xb, m - xb), (xb, m - xb - d), (x2, m - d - x2))
        v(net, x2, m - d - x2)
        t(net, I2, (x2, m - d - x2), (x2, m - d - x2 - 3.0))
    t(lp, F, u20, (251.0, u20[1]), (lane[3], u20[1] - 251.0 + lane[3]), *north[3])
    return out


def south_east():
    """A_ACC and A_MISC2 past the bundle's columns (x 299.9 to 301.6): on L3 south of J19.1's
    ACCESIO_AGND, over it on L1 between R27 and R28, and north on L3 between the columns and
    J19's DAC vias."""
    out = []
    for net, yl, xv, yt, xn in (("A_MISC2", 216.2, 300.0, 213.53, 302.45),
                                ("A_ACC", 216.85, 300.9, 214.2, 303.35)):
        def add(layer, *pts, net=net):
            out.append({"track": {"net": net, "layer": layer, "width": W_AN,
                                  "pts": [[_r(x), _r(y)] for x, y in pts]}})
        add(I2, (295.0, yl), (xv, yl))
        add(F, (xv, yl), (xv, yt + 0.5), (xv + 0.5, yt), (xn, yt))
        add(I2, (xn, yt), (xn, 190.0))
        for x, y in ((xv, yl), (xn, yt)):
            out.append({"via": {"net": net, "at": [_r(x), _r(y)], **VIA}})
    return out


def fixed():
    arrangement()
    return audio_trio() + audio_pairs() + j2_entries()


def lanes():
    """The hand-laid pieces the engine joins somewhere along their length: route() lays them as
    the stage's own copper, so that the driver cuts off what is left past each join."""
    return j36_entries() + u32_ends() + eye_gate() + south_east()


def nets(board_nets):
    return [n for n in board_nets if n in NETS]


def zones():
    return []


def layers(net):
    return AN


def order(nets):
    return []


def _rect(x0, y0, x1, y1, lays):
    from hardware.gen.route.search import rect_area
    return rect_area(x0, y0, x1, y1, tuple(lays))


def agnd_within():
    """K-18: the path stays over the AGND plane (In1.Cu), on every layer it may use."""
    from hardware.gen.route.search import Area
    return [Area(tuple(AGND_REGION), ALL)]


def via_window_avoid(x0, y0, x1, y1):
    """Everywhere but the rectangle, as via_avoid areas (a via site only inside it)."""
    lay = (F, B)
    return [_rect(-1.0, -1.0, BW, y0, lay), _rect(-1.0, y1, BW, BH, lay),
            _rect(-1.0, -1.0, x0, BH, lay), _rect(x1, -1.0, BW, BH, lay)]


# K-18 against the fill: stage 2's AGND plane is notched from the board's edge round J2.62 and
# J36.62 (K-20; s02_planes.K20_CLEAR). No track of this stage but AISENSE's own may cross
# either: each is held NOTCH_MARGIN beyond the notch, a track's half width and a little.
NOTCH_MARGIN = 0.15


def notch_keep():
    from hardware.gen.route.stages.s02_planes import _P62
    out = []
    h = _P62 + NOTCH_MARGIN
    for key in ("J2.62", "J36.62"):
        x, y = placed.at(key)
        out.append(_rect(x - h, y - h, BW, y + h, ALL))
    return out


def intan_within():
    """The two Intan analog outputs stay over the island's own plane, 0.3 mm inside it."""
    from hardware.gen.route.search import Area
    from hardware.gen.route.stages.s02_planes import INTAN_OUTLINE
    return [Area(tuple(_inset(INTAN_OUTLINE, 0.3)), ALL)]


def lane_windows(net):
    """Ruling 190 (b): for each pad of `net` west of LANE_X, a window (x0, y0, x1, y1) from
    the pad east to the lane, the pad's height and LANE_WIN more each side."""
    out = []
    for p in placed.net_pads(net):
        if p.x < LANE_X:
            b = p.box
            out.append((_r(b[0] - LANE_WIN), _r(b[1] - LANE_WIN), LANE_X,
                        _r(b[3] + LANE_WIN)))
    return out


def lane_avoid(net):
    """Ruling 172 (b), 190 (b): west of LANE_X on L1 and L3, but the net's own windows."""
    if net.startswith(("AADC_", "INTAN_")):
        return []          # not A_* nets: the AGND region alone holds them
    wins = sorted(lane_windows(net), key=lambda w: w[1])
    out, y = [], -1.0
    for x0, y0, x1, y1 in wins:
        out.append(_rect(-1.0, y, LANE_X, y0, AN))
        out.append(_rect(-1.0, y0, x0, y1, AN))
        y = y1
    out.append(_rect(-1.0, y, LANE_X, BH, AN))
    return out


# ---- K-21: PD1_COMP_PFI (stage 7's, L6) and the J2 AI and AO traces -----------------------
K21_GAP = 3.0        # §15: 3 mm from every J2 AI or AO trace outside the pin field
K21_WIN = 0.5        # a crossing window's half width: square to PFI's run within 5 degrees
K21_PITCH = 1.6      # the windows' spacing along PFI's run
K21_NETS = TPC + AO_TPC + ["AO_GND_TPC"]


def pfi_segments(earlier):
    """PD1_COMP_PFI's L6 copper east of the split, from the earlier route files: [(a, b)]."""
    out = []
    for r in earlier:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if t["net"] == "PD1_COMP_PFI":
                out += [(tuple(a), tuple(b)) for a, b in zip(t["pts"], t["pts"][1:])
                        if max(a[0], b[0]) > chk.SPLIT_X]
    return out


def k21_keep(earlier, crossing=True, round_ends=False):
    """K-21's keep for a J2 AI or AO net: a band K21_GAP (plus a 0.25 mm track's half width
    and a margin) round each run of PFI outside J2's pin field; with `crossing`, the
    horizontal runs' bands are cut by windows 2 * K21_WIN wide every K21_PITCH mm, through
    which a trace crosses square. seg_area()'s square ends reach r * (sqrt(2) - 1) past the
    gap at their corners; `round_ends` leaves the corners out. [Area]."""
    from hardware.gen.route.search import Area
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area

    def rounded(a, b, r, layers):
        t0 = math.atan2(b[1] - a[1], b[0] - a[0])
        q = r / math.cos(math.pi / 32)          # the arcs' chords no nearer than r
        return Area(tuple((e[0] + q * math.cos(t0 + s + k * math.pi / 16),
                           e[1] + q * math.sin(t0 + s + k * math.pi / 16))
                          for e, s in ((b, -math.pi / 2), (a, math.pi / 2))
                          for k in range(17)), layers)
    area = rounded if round_ends else seg_area
    r = K21_GAP + 0.125 + 0.05
    fx0, fy0, fx1, fy1 = pin_field("J2")
    out = []
    for a, b in pfi_segments(earlier):
        horiz = abs(a[1] - b[1]) < 1e-6 and abs(a[0] - b[0]) > 4 * K21_PITCH
        if not (crossing and horiz):
            out.append(area(a, b, r, AN))
            continue
        x0, x1 = sorted((a[0], b[0]))
        y = a[1]
        # the band's ends (their corners, where PFI turns) whole; between them, columns
        # K21_PITCH apart with a window between each two
        out.append(_rect(x0 - r, y - r, x0 + r, y + r, AN))
        out.append(_rect(x1 - r, y - r, x1 + r, y + r, AN))
        x = x0 + r
        while x < x1 - r:
            xe = min(x + K21_PITCH - 2 * K21_WIN, x1 - r)
            out.append(_rect(x, y - r, xe, y + r, AN))
            x = xe + 2 * K21_WIN
    # inside J2's pin field the keep does not apply: K-21's "outside the pin field". The
    # band round PFI's last run into J2.38 is left out where it lies in the field
    return [a for a in out if not _inside_box(a, (fx0, fy0, fx1, fy1))]


def _inside_box(a, box):
    x0, y0, x1, y1 = a.bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return box[0] <= cx <= box[2] and box[1] <= cy <= box[3]


# ---- K-22 ------------------------------------------------------------------------------------
K22_R = 1.2          # "beside": the signal's centre within this of its return's copper
K22_ENTRY = 3.0      # and free this far round its own pads, where it leaves the return


def plen(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def net_len(result, net):
    return sum(plen(t["pts"]) for t in result.tracks + [f["track"] for f in result.fixed
                                                         if "track" in f] if t["net"] == net)


def net_vias(result, net):
    return len([v for v in result.vias + [f["via"] for f in result.fixed if "via" in f]
                if v["net"] == net])


def half_perimeter(net):
    ps = placed.net_pads(net)
    xs = [p.x for p in ps]
    ys = [p.y for p in ps]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def span(net):
    ps = placed.net_pads(net)
    return max(math.dist((p.x, p.y), (q.x, q.y)) for p in ps for q in ps)


LONG = 1.5                 # ruling 179 (f)

# the layers' directions where a net prefers them: north-south on F.Cu, east-west on In2.Cu
# (the trial router's HV scheme, as rev B's stage 9): a trunk crosses an output's bundle by
# layer, never meets a wall of both
HV = {F: "v", I2: "h"}

# quiet_up(): the nets laid again at the end with room round them, in this order: (net, mm kept
# from another signal's L3 and L4 copper, mm on L1, the layers). A pair is left out where neither
# net is a node of QUIET_OHM or more, and within QUIET_END of the net's own pads. A_PD2 is 25.9k
# and stays on L1; the rest pass a node like it.
QUIET_OHM, QUIET_END = 900.0, 1.5
QUIET_UP = [("A_BUTTON", 1.0, 0.8, AN), ("A_EYE_LP_NI", 1.3, 0.5, AN + (I3,)),
            ("A_PD2", 1.0, 0.6, (F,))]
# The audio ADC's four inputs (13.3k) and the amplifier output beside them, as planned: the engine
# found the four with 1.2 to 2.0 mm of room, and AADC_R_AMP's east end was drawn. Kept as drawn,
# since another order of the same searches leaves one of them no way or over 2 steps.
AUDIO = {
    "AADC_L_P": ([
        (F, [(256.65, 145.5), (256.5, 145.35), (253.2, 145.35), (252.8, 145.75), (252.8,
              146.5)]),
        (F, [(255.1, 144.15), (255.1, 145.3)]),
        (F, [(312.35, 158.5), (313.05, 157.8), (314.15, 157.8), (315.1, 156.85), (315.1,
              155.85), (316.75, 154.2), (316.75, 152.1), (317.15, 151.7), (317.15,
              150.85), (315.5, 149.2), (315.5, 147.75), (314.65, 146.9)]),
        (I2, [(252.8, 146.5), (254.5, 148.2), (254.5, 151.15), (256.15, 152.8), (257.1,
              152.8), (257.5, 153.2), (258.75, 153.2), (259.15, 153.6), (260.3, 153.6),
              (260.5, 153.8), (263.5, 153.8), (263.65, 153.65), (267.95, 153.65), (270.7,
              156.4), (274.7, 156.4), (276.1, 157.8), (278.1, 157.8), (278.9, 158.6),
              (284.65, 158.6), (285.65, 159.6), (301.35, 159.6), (304.15, 162.4), (304.95,
              162.4), (306.05, 161.3), (309.55, 161.3), (312.35, 158.5)]),
    ], [(252.8, 146.5), (312.35, 158.5)]),
    "AADC_L_N": ([
        (F, [(257.25, 141.0), (256.8, 140.55)]),
        (F, [(258.35, 144.7), (260.0, 146.35), (260.0, 150.35), (261.55, 151.9), (267.75,
              151.9), (270.9, 155.05), (270.9, 155.35)]),
        (F, [(262.4, 142.2), (261.75, 142.2), (258.85, 145.1)]),
        (F, [(304.4, 161.75), (305.6, 160.55), (305.6, 157.45), (306.4, 156.65), (306.4,
              151.5), (307.5, 150.4)]),
        (F, [(313.3, 147.2), (312.85, 147.65)]),
        (I2, [(256.8, 140.55), (257.0, 140.55), (257.8, 141.35), (257.8, 141.4), (258.6,
              142.2), (262.4, 142.2)]),
        (I2, [(270.9, 155.35), (271.45, 155.9), (274.9, 155.9), (275.9, 156.9), (277.9,
              156.9), (278.7, 157.7), (300.35, 157.7), (304.4, 161.75)]),
        (I2, [(307.5, 150.4), (311.45, 150.4), (311.95, 149.9), (314.5, 149.9), (314.9,
              149.5), (314.9, 148.8), (313.3, 147.2)]),
    ], [(256.8, 140.55), (262.4, 142.2), (270.9, 155.35), (304.4, 161.75), (307.5, 150.4),
         (313.3, 147.2)]),
    "AADC_R_P": ([
        (F, [(255.65, 149.15), (256.05, 149.15)]),
        (F, [(256.65, 148.5), (256.2, 148.95)]),
        (F, [(302.4, 146.7), (307.6, 146.7)]),
        (I2, [(256.2, 148.95), (257.75, 148.95), (259.65, 150.85), (271.15, 150.85),
              (271.95, 151.65), (273.1, 151.65), (273.2, 151.75), (273.85, 151.75),
              (275.55, 153.45), (276.65, 153.45), (276.85, 153.65), (277.15, 153.65),
              (277.75, 153.05), (278.5, 153.05), (281.55, 150.0), (281.55, 148.95),
              (283.6, 146.9), (301.25, 146.9), (301.45, 146.7), (302.4, 146.7)]),
    ], [(256.2, 148.95), (302.4, 146.7)]),
    "AADC_R_N": ([
        (F, [(256.65, 149.75), (256.2, 150.2)]),
        (F, [(260.15, 152.4), (260.65, 151.9)]),
        (F, [(304.9, 151.25), (306.6, 149.55), (308.4, 149.55), (308.85, 149.1)]),
        (I2, [(256.2, 150.2), (256.4, 150.4), (258.35, 150.4), (259.7, 151.75), (260.45,
              151.75)]),
        (I2, [(260.65, 151.9), (261.05, 151.5), (271.1, 151.5), (273.05, 153.45), (274.85,
              153.45), (275.55, 154.15), (278.1, 154.15), (282.05, 150.2), (282.05,
              149.15), (282.5, 148.7), (282.95, 148.7), (283.4, 148.25), (299.7, 148.25),
              (302.7, 151.25), (304.9, 151.25)]),
    ], [(256.2, 150.2), (260.65, 151.9), (304.9, 151.25)]),
    "AADC_R_AMP": ([
        (F, [(241.15, 135.85), (241.65, 136.35)]),
        (F, [(246.4, 139.4), (248.25, 141.25), (253.65, 141.25), (254.9, 142.5), (254.9,
              142.8)]),
        (F, [(257.9, 151.05), (257.9, 152.35)]),
        (F, [(259.2, 146.85), (258.85, 147.2), (258.85, 150.15), (258.4, 150.6)]),
        (I2, [(241.65, 136.35), (243.0, 137.7), (244.7, 137.7), (246.4, 139.4)]),
        (I2, [(254.9, 142.8), (255.15, 142.8), (259.2, 146.85)]),
    ], [(241.65, 136.35), (246.4, 139.4), (254.9, 142.8), (259.2, 146.85)]),
}
# The +12V pour's other two narrow places: round the first of mouths(), and within J19_M west of
# J19's north shell pin, where the pour was 1.81 mm wide with stage 12's vias in (4.48 mm, centre
# to centre). No later stage's via of another net goes in either, nor in mouths() (no_via()). Of the
# AADC lanes above two vias stand in the first: AADC_R_AMP's at (259.2, 146.85), inside mouths()'s
# too, and AADC_L_N's at (262.4, 142.2), on its edge. S-8 holds with both (ruling 202 (h)).
QUIET_MOUTH, J19_SHELL, J19_M = (257.0, 140.9, 262.4, 147.5), (308.36, 158.95), 4.75


def quiet_mouths(net=None):
    """The two above; for AADC_L_N the pin's east side too, which is AADC_L_P's only way in."""
    from hardware.gen.route.search import Area
    x, y = J19_SHELL
    r = J19_M / math.cos(math.pi / 8)
    ring = [(x + r * math.cos(k * math.pi / 8), y + r * math.sin(k * math.pi / 8))
            for k in range(5, 20, 2)]
    if net != "AADC_L_N":
        ring = [(x, y + J19_M)] + ring[:4] + [(x, y - J19_M)]
    return [_rect(*QUIET_MOUTH, ALL), Area(tuple(ring), ALL)]


# A_AMB's trunk on L3 passed 0.46 mm from A_MIC2_DAP's east via (10k): 1.4 mm further off, by hand
AMB_WAS = [[282.95, 162.85], [275.65, 162.85], [272.7, 165.8], [270.55, 165.8], [267.35, 169.0]]
AMB_NOW = [[282.95, 162.85], [277.6, 162.85], [273.25, 167.2], [269.15, 167.2], [267.35, 169.0]]
# A_EYE_LP's last run on L1 beside A_MIC2_SKN (17k): 0.15 mm further off, by hand
LP_WAS = [[289.6, 149.1], [289.6, 167.8], [288.2, 169.2], [288.2, 170.9]]
LP_NOW = [[289.6, 149.1], [289.6, 161.2], [289.75, 161.35], [289.75, 167.95], [288.35, 169.35],
          [288.35, 170.75], [288.2, 170.9]]

PAD_WAY = 4.0              # an SMD pad's reserved way out: at most this much F.Cu stub
J_WAY = 12.0               # a connector pin's: at most this much run out of the field
IN2_COST = 1.5             # In2.Cu against F.Cu for the connector nets
VIA_COST = 8.0             # a via's price on the long runs, mm
PAD_STUB = 0.45            # round an SMD pad's reserved stub, and its via site
PAD_KEEP = 0.65
PANEL_STUB = 0.9           # round a panel net's reserved stub: N-13's 0.6, a 0.25 track
PANEL_KEEP = 1.06          # round a reserved via site, held against panel nets
IN2_STUB = 0.5             # round a reserved In2.Cu run


def route(ctx):
    import json
    from hardware.gen.route import quiet_nodes
    from hardware.gen.route.negotiate import Connection, _holders, _Laid
    from hardware.gen.route.search import Congestion, Copper, ViaSite, route_connection
    from hardware.gen.route.stages import plane_ways
    from hardware.gen.route.stages.escape import way
    from hardware.gen.route.stages.s04_barrier_parts import LINES, IntanLine
    from hardware.gen.route.stages.s07_split_crossings import PRE_STUCK, walls
    from hardware.gen.route.stages.s08_analog_front_ends import draw, seg_area
    from hardware.gen.route.stages.s11_remaining_digital import on_inner
    say = print
    t0 = time.time()
    g = ctx.grid
    res = ctx.result
    origin = f"stage-{STAGE:02d}"
    for q in lanes():
        if "track" in q:
            t = q["track"]
            res.add_track(t["net"], t["layer"], t["width"], t["pts"])
        else:
            v = q["via"]
            res.add_via(v["net"], v["at"], v["size"], v["drill"])
    g.add_copper(res, origin=origin)
    P = {p.key: p for p in g.pads}
    bands = neg12_via_bands() + mouths()
    notch = notch_keep()
    k21 = k21_keep(ctx.earlier)
    stats = {}
    ohm = quiet_nodes.transimpedance(
        json.loads((ROOT / "hardware/breakout/netlist-contract.json").read_text()))
    quiet = [n for n, z in ohm.items() if z >= quiet_nodes.HIGH_OHM]

    # 0. the reservations: {pad key: (net, [Area], [Area for a panel net])}
    def j_way(p, acc):
        path = route_connection(g, p.net, [p], [ViaSite()], AN, allow_via=False,
                                max_cost=J_WAY, within=agnd_within(),
                                avoid=notch + acc, via_avoid=bands,
                                layer_cost={F: 2.0})
        if path is None:
            return None
        areas = []
        for t in path.tracks():
            r = IN2_STUB if t["layer"] == I2 else PANEL_STUB
            areas += [seg_area(a, b, r, (t["layer"],)) for a, b in zip(t["pts"], t["pts"][1:])]
        end = path.cells[-1][1:]
        areas.append(seg_area(end, end, PANEL_KEEP, ALL))
        return areas, areas

    def smd_way(p):
        path = way(g, p, PAD_WAY, via_avoid=bands)
        if path is None:
            return None
        end = path.cells[-1][1:]
        segs = [(a, b) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:])]
        r = PAD_STUB if g.rules.clearance(p.net, "A_AMB", F) < 0.5 else PANEL_STUB
        lays = (F, B) if p.net in COMPLETE and p.net not in DIST else ALL
        a = [seg_area(*q, r, (F,)) for q in segs] + [seg_area(end, end, PAD_KEEP, lays)]
        if p.net in COMPLETE:
            return a, a
        return a, [seg_area(*q, PANEL_STUB, (F,)) for q in segs] + [
            seg_area(end, end, PANEL_KEEP, (F, B)), seg_area(end, end, PAD_KEEP, ALL)]

    prot = {}
    acc = []
    # the connectors' pins first, the deepest column (the board edge's) first, each way
    # avoiding those found before it
    for p in sorted((p for p in g.pads if p.net in COMPLETE and not p.smd),
                    key=lambda p: (-p.at[0], p.at[1])):
        a = j_way(p, acc)
        if a is None:
            say(f"  reserve {p.key} ({p.net}): no way")
            continue
        prot[p.key] = (p.net, *a)
        acc += a[0]
    later = [P[k] for k in later_ways(ctx)]
    for p in sorted([p for p in g.pads if p.net in COMPLETE and p.smd]
                    + [p for p in later if p.net not in plane_ways.PLANE], key=lambda p: p.key):
        a = smd_way(p)
        if a is None:
            say(f"  reserve {p.key} ({p.net}): no way")
            continue
        prot[p.key] = (p.net, *a)
    # stage 12's rail and ground pads: every one's way to its plane, planned together as
    # stage 12 lays them, on the grid as copper until this stage is done
    line = IntanLine(g, res, ctx.rules, log=say)
    line.add_fences(sorted(LINES))
    keys = {p.key for p in later if p.net in plane_ways.PLANE}
    pads = [p for p in plane_ways.todo(ctx) if p.key in keys]
    held, _alone, none = plane_ways.lay(
        ctx, plane_ways.fills(ctx), line, pads, first=HOLD_FIRST, say=say,
        avoid=lambda net: on_inner(walls()) + [a for _, w, _ in prot.values() for a in w],
        via_avoid=no_via)
    say(f"  reserved {len(prot)} ways; {len(held)} of {len(pads)} plane pads' held, none for "
        f"{sorted(p.key for p in none)} ({time.time() - t0:.0f} s)", flush=True)

    def release(net):
        for k in [k for k, (n, *_) in prot.items() if n == net]:
            del prot[k]

    def others(net):
        panel = net in TPC + NI
        return [a for n, w, wide in prot.values() if n != net for a in (wide if panel else w)]

    def quiet_keep():
        """Ruling 196 (c): no L4 track within quiet_nodes.KEEP_MM, in plan, of L3 copper of a
        high-impedance node, as laid so far."""
        r = quiet_nodes.KEEP_MM + QUIET_MARGIN
        return [seg_area(a, b, r, (I3,)) for x in list(ctx.earlier) + [res]
                for n, a, b in quiet_nodes._segs(x.as_dict(), I2) if n in quiet]

    def lays(net):
        return AN + (I3,) if net in L4_NETS else AN

    def kw_for(net, avoid=(), via_avoid=(), within=None, **kw):
        # (A_LEVER's rectangle: its via south of C82 closed L2's AGND round C82.2 to 1.65 mm)
        if net in INTAN + INTAN_BUF:
            within = intan_within()
        k = dict(within=agnd_within() if within is None else within,
                 avoid=list(avoid) + others(net) + lane_avoid(net)
                 + ([_rect(236.0, 176.0, 262.0, 216.0, AN)] if net in EAST else [])
                 + ([_rect(236.0, 77.0, 288.5, 160.0, AN)] if net in LONG_RUN else [])
                 + ([] if net == "AGND" else notch)
                 + (quiet_keep() if net in L4_NETS else [])
                 + (k21 if net in K21_NETS else []),
                 via_avoid=list(via_avoid) + bands + lane_avoid(net)
                 + ([_rect(289.4, 124.0, 293.4, 127.5, ALL)] if net == "A_LEVER" else []))
        k.update(kw)
        if net in L4_NETS:
            k["layer_cost"] = {**(k.get("layer_cost") or {}), I3: L4_COST[net]}
            k["prefer"] = {**(k.get("prefer") or {}), I3: "h"}
        return k

    def note(net, t):
        L, v = net_len(res, net), net_vias(res, net)
        hp = half_perimeter(net)
        stats[net] = (round(L, 1), v, round(hp, 1))
        bad = ctx.failed.get(net)
        say(f"  {net}: {'ok' if not bad else 'FAILED ' + str(bad)} {time.time() - t:.1f}s "
            f"{L:.1f} mm {v} vias (half-perimeter {hp:.1f})", flush=True)

    def tree(net, **kw):
        t = time.time()
        bad = ctx.route_net(g, res, net, lays(net), ctx.earlier_nets, **kw_for(net, **kw))
        if bad:
            ctx.failed.setdefault(net, []).extend(bad)
        release(net)
        note(net, t)

    def beside(ret, own):
        """K-22: where `own` may run: within K22_R of `ret`'s copper (any layer, so the
        same-layer share is the engine's choice of layer) and round its own pads."""
        segs = [(a, b) for t in res.tracks if t["net"] == ret
                for a, b in zip(t["pts"], t["pts"][1:])]
        segs += [(tuple(v["at"]), tuple(v["at"])) for v in res.vias if v["net"] == ret]
        segs += [(p.at, p.at) for p in g.pads if p.net == ret]
        out = [seg_area(a, b, K22_R, ALL) for a, b in segs]
        rp = [p for p in g.pads if p.net == ret]
        for p in (p for p in g.pads if p.net == own):
            q = min(rp, key=lambda q: math.dist(p.at, q.at))     # its partner's like pad
            b = [min(p.bbox[0], q.bbox[0]), min(p.bbox[1], q.bbox[1]),
                 max(p.bbox[2], q.bbox[2]), max(p.bbox[3], q.bbox[3])]
            out.append(_rect(b[0] - K22_R, b[1] - K22_R, b[2] + K22_R, b[3] + K22_R, ALL))
        return out

    def to_plane(src, box):
        """K-20: a dedicated trace from `src` to its own via inside `box`."""
        t = time.time()
        k = kw_for("AGND")
        k["via_avoid"] = via_window_avoid(*box) + bands
        path = route_connection(g, "AGND", [src], [ViaSite()], AN, allow_via=False,
                                max_cost=60.0, **k)
        if path is None:
            ctx.failed.setdefault("AGND", []).append(src.key)
        else:
            res.add_path(path)
            g.add_copper(res, origin=origin)
        say(f"  AGND from {src.key}: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s",
            flush=True)

    laid = {q["track"]["net"] for q in fixed() + lanes() if "track" in q}

    def parts(n):
        """The connections that make net `n`'s long runs: [(key, source, goal)]. A hand-laid
        piece stands for the pad it starts from, or is a stop on the way."""
        own = sorted((p for p in g.pads if p.net == n), key=lambda p: (p.at[1], p.key))
        if len(own) == 2:
            a, b = sorted(own, key=lambda p: p.key)
            if n in laid:
                a, b = (Copper(n), b) if a.ref in ("J2", "J36") else (Copper(n), a)
            return [(n, a, b)]
        top = Copper(n, clip=(280.0, 20.0, 300.0, 80.0)) if n in ("A_EYE_LP", "A_EYE_RP") \
            else own[0]
        # by way of its buffer in the TPC bank: pad to pad, so that a run taken up leaves no
        # tap hanging
        mid = [p for p in own if p.ref in TPC_BANK]
        out = []
        if mid and mid[0] is not top:
            out, top = [(n + " top", top, mid[0])], mid[0]
        if n not in STOPS:
            return out + [(n, top, own[-1])]
        north, south = STOPS[n]
        return out + [(n + " north", top, Copper(n, clip=north))] + (
            [(n + " south", Copper(n, clip=south), own[-1])] if south else [])

    def open_pads(n):
        """The pads of `n` that no copper of this net ends in yet."""
        d = res.as_dict()
        ends = [q for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]
                if t["net"] == n for q in t["pts"]]
        return [p for p in g.pads if p.net == n and not any(
            p.bbox[0] <= x <= p.bbox[2] and p.bbox[1] <= y <= p.bbox[3] for x, y in ends)]

    def slanted(key, path):
        """Whether a K-21 net's path has a track on L3 that is not north-south within the gap
        of PFI's long run."""
        if key not in K21_NETS:
            return False
        run = max(pfi_segments(ctx.earlier), key=lambda q: math.dist(*q))
        ys = run[0][1]
        x0, x1 = sorted((run[0][0], run[1][0]))
        return any(q["layer"] == I2 and abs(a[0] - b[0]) > 1e-6
                   and min(a[1], b[1]) < ys + K21_GAP and max(a[1], b[1]) > ys - K21_GAP
                   and min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0
                   for q in path.tracks() for a, b in zip(q["pts"], q["pts"][1:]))

    def together(names, name, steps=150, **kw):
        """Long runs routed in turn; one that finds no way takes the way that costs the
        fewest of the others (their copper soft, a price for meeting each that grows every
        time the two meet), and those it crosses are taken up and routed again after it.
        The trunks' own pads keep their ways until TAP has joined them."""
        t = time.time()
        conns, limit = {}, {}
        for n in names:
            if name not in ("TRUNK", "TAP"):
                release(n)
            ps = [(f"{n} {p.key}", p, Copper(n)) for p in open_pads(n)] if name == "TAP" \
                else parts(n)
            k = tuple(kw_for(n, **kw).items())
            for key, a, b in ps:
                conns[key] = Connection(key, n, (a,), (b,), lays(n), k)
                limit[key] = LONG * half_perimeter(n) if len(ps) == 1 and name != "TAP" else 1e9
        todo, paths, met, lost, k = list(conns), {}, {}, {}, 0
        while todo and k < steps:
            k += 1
            key = todo.pop(0)
            c = conns[key]
            path = route_connection(g, c.net, list(c.sources), list(c.goals), c.layers,
                                    **dict(c.kwargs))
            L = sum(plen(q["pts"]) for q in path.tracks()) if path else 0.0
            if path is None or L > limit[key]:
                w = {conns[o].net: 1.0 + h for (m, o), h in sorted(met.items()) if m == key}
                soft = route_connection(
                    g, c.net, list(c.sources), list(c.goals), c.layers,
                    **dict(c.kwargs, max_pops=12_000_000),
                    congestion=Congestion(name, {}, None, 2.0, 15.0, w or None))
                if soft is None and path is None:
                    lost[key] = lost.get(key, 0) + 1
                    say(f"  {name} {k}: {key} found no way ({lost[key]})", flush=True)
                    if lost[key] < 4:
                        todo.append(key)
                    continue
                path = soft if soft is not None else path
            hit = sorted(set(_holders(g, name, c, path)))
            for o in hit:
                g.remove_soft(name, conns[o].net, o)
                del paths[o]
                todo.append(o)
                for q in ((key, o), (o, key)):
                    met[q] = met.get(q, 0.0) + 1.0
            say(f"  {name} {k}: {key} {time.time() - t:.0f}s"
                + (f" takes up {hit}" if hit else ""), flush=True)
            paths[key] = path
            g.add_copper(_Laid(path.tracks(), path.vias()), group=name, key=key)
        for key in [k for k in paths if slanted(k, paths[k])]:
            slant[key] = (conns.pop(key), paths.pop(key), dict(kw))      # square_up()
        for key in conns:
            if key in paths:
                g.remove_soft(name, conns[key].net, key)
                res.add_path(paths[key])
            else:
                ctx.failed.setdefault(conns[key].net, []).append(key)
        g.add_copper(res, origin=origin)
        say(f"  {name}: {len(paths)} of {len(conns)} runs, {k} searches", flush=True)
        for n in names:
            if n not in slant:
                note(n, t)

    slant = {}

    def square_up(name):
        """K-21: a net that crossed PD1_COMP_PFI in a zigzag on L3 (it prefers east-west there)
        crosses it again on one column of the grid, the free one nearest, the rest of the run
        as it was. Last of all: until the trunks are laid, the ways kept for U35's pins stand
        on every such column. Its copper kept its place in the soft group till now."""
        for n in TRUNKS:            # laid to their last pad: nothing left to reserve
            release(n)
        run = max(pfi_segments(ctx.earlier), key=lambda q: math.dist(*q))
        y, r = run[0][1], K21_GAP + 0.125 + 0.05
        exact = k21_keep(ctx.earlier, round_ends=True)
        for key, (c, old, kw) in slant.items():
            t = time.time()
            g.remove_soft(name, c.net, key)
            segs = [(a, b) for q in old.tracks() for a, b in zip(q["pts"], q["pts"][1:])]
            xs = [x for a, b in segs for x, yy in (a, b) if abs(yy - y) < K21_GAP]
            mid = round(sum(xs) / len(xs) / 0.05) * 0.05
            path = None
            for k in sorted(range(-30, 31), key=abs):
                x = mid + 0.05 * k
                k2 = kw_for(c.net, **kw)
                k2["avoid"] = [a for a in k2["avoid"] if a not in k21] + exact + [
                    _rect(x - 4.0, y - r, x - 0.02, y + r, (I2,)),
                    _rect(x + 0.02, y - r, x + 4.0, y + r, (I2,))]
                k2["within"] = [seg_area(a, b, 1.5, ALL) for a, b in segs]
                path = route_connection(g, c.net, list(c.sources), list(c.goals), c.layers, **k2)
                if path is not None and not slanted(key, path):
                    break
                path = None
            say(f"  {key} square to PD1_COMP_PFI: {f'x {x:.2f}' if path else 'NO WAY'}")
            if path is None:
                ctx.failed.setdefault(c.net, []).append(key + " K-21")
            res.add_path(path or old)
            g.add_copper(res, origin=origin)
            note(key, t)

    def lift(net):
        """Take `net`'s copper of this stage off the grid and out of the result."""
        g.remove_net(net, origin)
        res.tracks[:] = [t for t in res.tracks if t["net"] != net]
        res.vias[:] = [v for v in res.vias if v["net"] != net]

    def room(net, r3, r1):
        """[Area]: round other signals' copper, for `net` or them a quiet node."""
        mine = [p.at for p in g.pads if p.net == net]

        def near(net2):
            return net2 != net and quiet_nodes.is_analog(net2) \
                and quiet_nodes.channel(net2) != quiet_nodes.channel(net) \
                and max(ohm.get(net, 0.0), ohm.get(net2, 0.0)) >= QUIET_OHM
        out = []
        for x in list(ctx.earlier) + [res]:
            d = x.as_dict()
            for layer, r, on in ((F, r1, (F,)), (I2, r3, (I2, I3)), (I3, r3, (I2, I3))):
                for n, a, b in quiet_nodes._segs(d, layer):
                    if not near(n):
                        continue
                    k = max(1, math.ceil(math.dist(a, b) / 2.0))
                    at = [tuple(a[i] + (b[i] - a[i]) * j / k for i in (0, 1))
                          for j in range(k + 1)]
                    out += [seg_area(u, v, r, on) for u, v in zip(at, at[1:])
                            if min(math.dist(m, q) for m in mine for q in (u, v)) >= QUIET_END]
            for v in d["vias"]:
                x0, y0 = v["at"]
                if near(v["net"]) and min(math.dist(m, v["at"]) for m in mine) >= QUIET_END:
                    q = r3 + 0.1
                    out.append(_rect(x0 - q, y0 - q, x0 + q, y0 + q, (I2, I3)))
        return out

    def drawn(net, tracks, vias=(), keep=()):
        """Recorded copper in place of `net`'s: a piece that meets other copper is a failure."""
        bad = draw(g, res, net, tracks, vias, origin, keep)
        g.add_copper(res, origin=origin)
        ctx.failed.pop(net, None)
        if bad:
            say(f"  {net}: drawn copper blocked by {bad}", flush=True)
            ctx.failed.setdefault(net, []).append(f"drawn: {bad}")

    def quiet_up():
        """Ruling 196 (c) on every layer: QUIET_UP's nets laid again, each with room round it,
        everything else where it is. Last, when all they must keep from is there."""
        for net in [*AUDIO, "A_BUTTON"]:
            lift(net)
        for net, (tracks, vias) in AUDIO.items():
            drawn(net, tracks, vias)
        for net, r3, r1, layers in QUIET_UP:
            t = time.time()
            old = [t_ for t_ in res.tracks if t_["net"] == net], \
                [v for v in res.vias if v["net"] == net]
            lift(net)
            kw = kw_for(net, avoid=room(net, r3, r1),
                        via_avoid=quiet_mouths(net), greedy="only")
            for k in ("layer_cost", "prefer"):
                kw.pop(k, None)
            todo = [p for p in g.pads if p.net == net]
            have = [todo.pop(0)]
            while todo:
                p = min(todo, key=lambda p: min(math.dist(p.at, q.at) for q in have))
                path = route_connection(g, net, [p], have + ([Copper(net)] if have[1:] else []),
                                        layers, **kw)
                if path is None:
                    break
                res.add_path(path)
                g.add_copper(res, origin=origin)
                todo.remove(p)
                have.append(p)
            if todo:
                say(f"  {net} with {r3} mm of room: NO WAY from {todo[0].key}", flush=True)
                lift(net)
                res.tracks += old[0]
                res.vias += old[1]
                g.add_copper(res, origin=origin)
            if not any(t_["net"] == net for t_ in res.tracks):
                ctx.failed.setdefault(net, []).append("quiet_up")
            else:
                ctx.failed.pop(net, None)
            note(net, t)
        for net, layer, was, now in (("A_EYE_LP", F, LP_WAS, LP_NOW),
                                     ("A_AMB", I2, AMB_WAS, AMB_NOW)):
            segs = [(t["layer"], t["width"], [list(a), list(b)]) for t in res.tracks
                    if t["net"] == net for a, b in zip(t["pts"], t["pts"][1:])]
            off = [q for q in segs if q[0] == layer and all(e in was for e in q[2])]
            if len(off) != len(was) - 1:
                raise ValueError(f"{net} does not run as quiet_up()'s hand-drawn change has it")
            keep = [{"net": net, "layer": q[0], "width": q[1], "pts": q[2]}
                    for q in segs if q not in off] + [v for v in res.vias if v["net"] == net]
            drawn(net, [(layer, now)], keep=keep)
    def short_first(ns):
        return sorted(ns, key=lambda n: (span(n), n))
    # 1. AISENSE (K-20); 2. the audio (K-22)
    for j in ("J2", "J36"):
        to_plane(P[f"{j}.62"], AISENSE_VIA_BOX[j])
    for n in ["AO_GND_TPC"] + AO_TPC:
        tree(n)
    for n in ("AO_L_BNC", "AO_R_BNC"):
        tree(PAIRS[n])
        tree(n, within=beside(PAIRS[n], n))
    # 3. the audio ADC and the Intan's copies
    for n in AADC_AMP + AADC_LOCAL + INTAN_BUF + INTAN:
        tree(n)
    for n in AADC_IN:
        tree(n, prefer=HV)
    # 4. the photodiodes' ends and the buffer outputs
    for n in ["A_PD1", "A_PD2"] + short_first(BUF_OUT):
        tree(n)
    # 5. the connector outputs
    for n in CAM:
        tree(n)
    together(short_first(NI), "NI", prefer={F: "h", I2: "v"})
    together(short_first(TPC), "TPC", prefer=HV, layer_cost={I2: IN2_COST}, via_cost=VIA_COST)
    # 6. the distribution
    tree("A_BUTTON", prefer=HV)
    together(TRUNKS, "TRUNK", prefer=HV, greedy="only", via_cost=VIA_COST)
    together(short_first(TRUNKS), "TAP", steps=250, prefer=HV, layer_cost={I2: IN2_COST},
             via_cost=VIA_COST)
    square_up("TPC")
    quiet_up()
    say(f"stage 9: {time.time() - t0:.0f} s, failed {sorted(ctx.failed)}", flush=True)
    for n in sorted(stats):
        L, v, hp = stats[n]
        flag = "  LONG" if hp and L > LONG * hp else ""
        say(f"  {n}: {L} mm, {v} vias, {L / hp if hp else 0:.2f} x half-perimeter{flag}")
    # the escape probe (stages 4 to 8's): no later stage's pad walled off
    plane_ways.clear(ctx, held)
    stuck = line.probe()
    stuck += [k for k in probe_near(ctx, line) if k not in PRE_STUCK]
    say(f"escape probe: {len(stuck)} pads walled off {stuck}", flush=True)
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]
    # ruling 196 (c): what this stage's copper couples into the quiet nodes
    contract = json.loads((ROOT / "hardware/breakout/netlist-contract.json").read_text())
    pads = [(p.net, ((p.bbox[0], p.bbox[1]), (p.bbox[2], p.bbox[3])), (F,) if p.smd else None)
            for p in g.pads if p.net]
    for f in quiet_nodes.faults([r.as_dict() for r in ctx.earlier], res.as_dict(), contract, pads):
        say(f"  ruling 196: {f}", flush=True)
        ctx.failed.setdefault("quiet", []).append(str(f))


def later_ways(ctx) -> list[str]:
    """The pads of later stages' nets on this stage's lane that have no copper yet: each needs
    a way to a via (the escape probe's own reading of which)."""
    from hardware.gen.route.stages.escape import _inside, _seg_d
    count, ends, segs = {}, {}, {}
    for p in ctx.grid.pads:
        count[p.net] = count.get(p.net, 0) + 1
    for r in ctx.earlier:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            ends.setdefault(t["net"], []).extend((t["pts"][0], t["pts"][-1]))
            segs.setdefault(t["net"], []).extend(zip(t["pts"], t["pts"][1:]))
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            ends.setdefault(v["net"], []).append(v["at"])
    out = []
    for p in ctx.grid.pads:
        if not p.smd or not p.net or count[p.net] < 2 or p.net in COMPLETE \
                or not _inside(p.at[0], p.at[1], AGND_REGION):
            continue
        x0, y0, x1, y1 = p.bbox
        if any(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in ends.get(p.net, [])) or \
                any(_seg_d(p.at, a, b) < 0.05 for a, b in segs.get(p.net, [])):
            continue
        out.append(p.key)
    return out


PROBE_NEAR = 3.0
PROBE_TRACK = 5.0


def probe_near(ctx, line) -> list[str]:
    """The shared escape probe (escape.probe_near), for this stage's COMPLETE."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, COMPLETE, near=PROBE_NEAR, track=PROBE_TRACK)
