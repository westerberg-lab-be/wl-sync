"""Stage 9 (task R10; re-planned for rev B by task 10): the analog distribution,
routing-brief §3 step 9 (K-18 to K-22, G-16, G-17).

The sixteen A_* distribution nets run from each front-end amplifier's output (U16-U30,
pins 5 and 6) to three places: its comparator input (A_PD1, A_PD2, A_ACC, A_MISC1), its NI
buffer (U31-U34) and, for nine of them, its task-PC buffer (U35-U37). Rev B has no mux bank
(ruling 83), so rev A's fourth place, the eight muxes U38-U52 and their bus, is gone, and
with it the bank's fixed copper, R13's rail and cap sites and the eight -12V branches on
In1.Cu (ruling 94: In1.Cu carries no track). The photodiodes' NI buffer outputs,
A_PD1_NI_BUF and A_PD2_NI_BUF, cross to the Intan island's buffers U39 and U41 and are
stage 7's (B-17, B-18). The stage also routes:
- the buffered copies, each buffer output through its own 100 Ohm to its own connector pin
  (K-19): A_*_NI_BUF and A_*_NI to J36 (front), A_*_TPC_BUF and A_*_TPC to J2 (back);
- AISENSE (J2 and J36 pin 62, AGND), each by its own trace to the plane at its buffer bank
  (K-20);
- the audio pair AO_L_* and AO_R_* beside its own return AO_GND_TPC (K-22), a trace that no
  pour touches (G-17);
- PD1_COMP_PFI, the one digital line on J2, kept away from the AI and AO traces (K-21).

70 nets are completed (rev A's 72 less the two that stage 7 completes). AGND (the two
AISENSE traces) is touched only.

Board frame, mm, y down. Every place below is read from the placed pads or stage 2's
outlines (placed.py, s02_planes); the numbers written here are clearances and offsets. Rules
every track and via keeps:
- every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm of an SMD pad (N-16);
- every A_* and AO_L/AO_R track 0.25 mm (N-7, ANALOG);
- N-13's 0.6 mm round every panel net (A_*_NI, A_*_TPC, the AO nets, PD1_COMP_PFI) is the
  engine's, from the rules;
- every engine path is held inside the AGND region (K-18: AGND_REGION, stage 2's AGND domain
  less 0.3 mm), so none enters DGND or the Intan island, and every A_* path off stage 2's
  K-20 notches round J2.62 and J36.62 (notch_keep);
- no engine via in NO_VIA: rev B's is a band along the south edge of the -12V plane's bar over
  the NI bank, which a line of this stage's vias cut to 1.55 mm (ruling 100; S-7's floor is
  2.0, measured after the stage).

THE AUDIO PAIR AND ITS RETURN (audio_copper(), from the pads' centres, laid first by
route()): AO_GND_TPC runs on F.Cu from J2 north into the edge channel, west, down east of
J2's west mounting hole and west to J57, with AO_L beside it on its outer side and AO_R on its
inner side, on its own layer (K-22, read as same layer, side by side), and G-17 (a trace,
no pour). Rev B (ruling 100): west of R221 the three lanes step north by one 45-degree run
each, clear of stage 3's AGND via at C1.2, and at J57 AO_R_BNC drops to B.Cu (J57's pins
are through-hole) and reaches J57.3 there, AO_L_BNC passes between J57.3 and J57.4 to J57.1,
and AO_GND_TPC joins J57.4 to J57.2 south of J57.1.

THE ENGINE, in the order routed (route(); each step says why it comes where it does):
0. The audio copper (above).
1. J2's AISENSE (K-20): its own trace to a via at the task-PC buffer bank. Then every
   buffer input's way out is found and reserved (input_ways), with the ways out of the
   later stages' pads that this stage walled in development (PROTECT).
2. The buffer outputs, A_*_NI_BUF and A_*_TPC_BUF (op-amp output, its feedback pin, its
   100 Ohm, K-19), all within 4 mm.
3. The north branches: each task-PC buffer input and comparator input to its amplifier's
   output, with F.Cu run north-south and B.Cu east-west (HV), so that one branch crosses
   another's bundle by a via, never meets a wall of both layers.
4. J2's pin field (N-13), in order: the nine A_*_TPC, then PD1_COMP_PFI, held K21_KEEP from
   the AI and AO copper (K-21).
5. J36's AISENSE (K-20), to a via at the NI buffer bank.
6. A_PD1 and A_PD2 whole.
7. The NI outputs to the resistors north of the NI bank (north_ni()), HV.
8. The trunks (HV): each amplifier's output and branches joined to its NI buffer; each
   buffer input's reserved way is released once its trunk lands. Rev B (ruling 100): before
   J36's other outputs, not after them as on rev A. The NI bank sits 8 mm north of J36, and
   J36's outputs to the resistors at the bank's ends, laid first, ring the bank on both outer
   layers and wall its inputs off from the north (eight trunks failed so).
9. J36's other NI outputs (N-13), HV: the two over or beside J36.62's notch and the two to
   the bank's west end first, then EAST_NI (the outputs that the later ones, run round J36's
   east end to its front rows, wall in), then the rest shortest first. HV (as the trunks)
   because the outputs west to the EYE resistors run east-west between the bank and J36,
   and an output north from J36 must cross that bundle by a via, not meet both layers.
   From step 7 on, each output not yet routed has its two ends' ways out reserved (its
   100 Ohm pad's, resistor_ways(), and its J36 pin's, j36_ways()), released when it lands.
   An output the reservations wall in goes at once over them (the earlier output wins); an
   output that then fails keeps its reservations and goes again after all the others.

Then the escape probe of stages 4 to 8: no later stage's pad walled off, but PRE_STUCK (U55's
pins 7 to 9, walled since stage 7). PROTECT's pads (the NI buffers' bypass capacitors C73,
C76, C77 and C79, U33's -12V pin 4, C68.1 at the front ends, C82.2 and D38.2), which this
stage's copper walled in development, have their ways out reserved before anything is laid,
each via site held PANEL_KEEP (a panel net's N-13 room) round.

A panel net held 0.6 mm from every other pin can leave neither connector's inner rows on an
outer layer: the pins are 2.54 mm apart with 1.4 mm pads, so 1.14 mm between pins, against
N-13's 1.45 mm. Those escapes run on In2.Cu from the pin to a via outside the field
(INNER_AREAS, the stage's named N-13 areas, as R1d's ruling asks), at a layer cost of 3
(1.2 for J36's outputs, IN2_COST_J36).

COMPLETE: the 70 nets. Partial: AGND. DUE: G-16, G-17 (the R10 row).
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

BW, BH = chk.BOARD_W + 1.0, chk.BOARD_H + 1.0     # beyond the board, for areas that run off it

STAGE = 9
NAME = "analog-distribution"
DUE = ["G-16", "G-17"]

F, B, I1, I2 = "F.Cu", "B.Cu", "In1.Cu", "In2.Cu"
VIA = {"size": 0.6, "drill": 0.3}
W_AN, W_RAIL = 0.25, 0.4

CH16 = ["PD1", "PD2", "AMB", "MIC", "ACC", "JOY_X", "JOY_Y", "MISC1", "MISC2", "MISC3",
        "EYE_LX", "EYE_LY", "EYE_RX", "EYE_RY", "EYE_LP", "EYE_RP"]
TPC9 = ["EYE_LX", "EYE_LY", "EYE_RX", "EYE_RY", "JOY_X", "JOY_Y", "MISC1", "MISC2", "MISC3"]
A16 = [f"A_{c}" for c in CH16]
NI = [f"A_{c}_NI" for c in CH16]
# the photodiodes' NI buffer outputs are stage 7's (B-17, ruling 83)
PD_BUS = ["A_PD1_NI_BUF", "A_PD2_NI_BUF"]
NI_BUF = [f"A_{c}_NI_BUF" for c in CH16 if f"A_{c}_NI_BUF" not in PD_BUS]
TPC = [f"A_{c}_TPC" for c in TPC9]
TPC_BUF = [f"A_{c}_TPC_BUF" for c in TPC9]
AO = ["AO_L_TPC", "AO_L_BNC", "AO_R_TPC", "AO_R_BNC"]
COMPLETE = sorted(A16 + NI + NI_BUF + TPC + TPC_BUF + AO + ["AO_GND_TPC", "PD1_COMP_PFI"])
NETS = COMPLETE + ["AGND"]

FRONT_END = [f"U{k}" for k in range(16, 31)] + ["C49", "R39", "C51", "R41", "C56"]
TPC_BANK = ["U35", "U36", "U37"]
NI_BANK = ["U31", "U32", "U33", "U34"]
COMPARATORS = ["R111", "R114", "R117", "R190"]
BUFFERS = NI_BANK + TPC_BANK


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


def _inner_areas():
    """The N-13 areas where a panel net leaves a connector's inner rows on In2.Cu: each pin
    field's pad centres, 1.645 mm wider each side, 2.585 mm beyond its inner row (toward the
    board) and to 1.0 mm from the back edge (J2): rev A's areas, as margins round its
    fields. J36's ends at its outer row's centres (rev B, ruling 100: rev A's 1.7 mm beyond
    it let the outputs run round J36's front row on In2.Cu, and they cut the +12V plane's
    strip along the front edge to 1.9 mm)."""
    j2, j36 = _field("J2"), _field("J36")
    return {"J2": (_r(j2[0] - 1.645), 1.0, _r(j2[2] + 1.645), _r(j2[3] + 2.585)),
            "J36": (_r(j36[0] - 1.645), _r(j36[1] - 2.585), _r(j36[2] + 1.645),
                    _r(j36[3]))}


INNER_AREAS = _inner_areas()


def _bank_box(refs, m=4.0):
    ps = [p for r in refs for p in placed.footprint(r).pads]
    return (_r(min(p.x for p in ps) - m), _r(min(p.y for p in ps) - m),
            _r(max(p.x for p in ps) + m), _r(max(p.y for p in ps) + m))


# K-20: where each AISENSE trace may meet the plane: its buffer bank (J2's the task-PC
# buffers, J36's the NI buffers), their pads' box 4 mm wider all round
AISENSE_VIA_BOX = {"J2": _bank_box(TPC_BANK), "J36": _bank_box(NI_BANK)}


# ---- the audio pair and its return (K-22, G-17), laid first in route() ---------------------
# K-22: "Route AO_L_* and AO_R_* beside the AO_GND_TPC trace, out and back on adjacent
# conductors": read as the same layer, side by side (task R10 fix round 1, I-3). AO_GND_TPC
# runs on F.Cu from J2 (pins 54 and 55) to J57 (pins 2 and 4) as three legs, with AO_L on
# its outer side and AO_R on its inner side all the way:
# - north of J2's first row, west along an edge channel: AO_L north of it, AO_R south of it
#   (between it and the row);
# - south, east of J2's west mounting hole: AO_L west of it, AO_R east;
# - west, to J57: AO_L north of it (R221 is on that side), AO_R south.
# The pins are J2's inner rows (N-13 keeps panel nets 0.6 mm apart on the outer layers, and
# J2's pins are 1.14 mm apart), so AO_L_TPC (pin 22, row 3) and AO_R_TPC (pin 21, row 4)
# leave J2 on In2.Cu, between the pins, each to a via in its own lane. AO_R_TPC goes on to
# R222 (east of AO_GND's descent, at its foot), and AO_R_BNC back from R222 round AO_GND's
# corner to the west leg's south lane.
# Rev B (ruling 100): J2, R221, R222 and J57 moved together (2.70 to 3.00 mm east), so the
# channel, the descents and the run to R222 keep rev A's offsets from J2's pads and its west
# mounting hole. Stage 3's AGND via north of C1.2 now sits in rev A's west leg: west of R221
# each lane steps north by a 45-degree run (X_DIAG), to W_R, 0.6 mm (N-13) plus its half
# width and a margin north of the end of stage 3's 0.8 mm track into that via, and W_G, W_L
# one pitch (0.85) each further north. At J57: AO_GND_TPC ends in J57.4 from the east and joins J57.2 by a run south of
# J57.1 (AO_J57_G); AO_L_BNC rises to L_J57 and passes between J57.3 and J57.4, square to
# them, to J57.1; AO_R_BNC drops by a via south of its lane to B.Cu and runs north, east of
# J57.4, and west into J57.3 (through-hole) on B.Cu, the one planned crossing.
# Every value below is a pad centre (read from the board in route()) or one of these lanes,
# each 0.85 mm or more (centre to centre) from its neighbour: 0.6 mm (N-13) plus half of a
# 0.25 mm track and half of AO_GND's 0.2 mm, rounded up.
AO_CH_L, AO_CH_G, AO_CH_R = -3.6, -2.45, -1.5   # the channel's lanes, y from J2's first row
                                    # (AO_R's: the row's pads (half 0.7) less 0.6 + 0.125 = -1.425)
AO_DN_L, AO_DN_G, AO_DN_R = 1.815, 2.715, 3.615  # the descents, x from J2's west hole
AO_W_L, AO_W_G, AO_W_R = 0.0, 1.2, 2.05   # the west leg's lanes east of X_DIAG, y from R221's
                                          # row (AO_L's: R221's own row)
AO_J57_G = 1.55      # AO_GND under J57.1 (half 0.8): 0.8 + 0.6 + 0.1 + 0.05 below its centre
AO_R_VIA = -1.3      # AO_R_TPC's surfacing via, in the row-1 gap west of pin 54, y from the
                     # row: 0.82 mm off the pads diagonally, 0.75 mm off AO_GND's lane (N-13)
AO_R_RUN = -1.22     # AO_R_TPC's run east to R222.1, y from R222's row: north of R222.2 (pad
                     # top -0.475) by 0.6 + 0.125 + 0.02, south of J2's fourth row
J2_PX, J2_PY = 1.27, 1.905    # J2's half pitch across and its row pitch
X_DIAG = -1.175      # the west leg's step north starts here, x from R221.2: 0.775 mm west
                     # of its pad's west end
W_PITCH = 0.85
R_VIA_DX, R_VIA_DY = 2.46, 0.95    # AO_R_BNC's via, from J57.4: 2.46 east (1.0 mm off J57.4's
                     # pad, 0.3 + 0.6 + 0.1), 0.95 south (1.35 mm off AO_GND's lane)
R_B_X = 2.46         # its B.Cu run north, x from J57.4 (0.6 + 0.125 + 0.8 off the pin and more)
L_J57 = 0.31         # AO_L_BNC's last lane, y from J57.3: 2.25 mm off J57.3's and J57.4's
                     # centres where it meets the line through their midpoint
L_J57_RUN = 2.0      # and its run east from that line before it drops to its west-leg lane


def audio_copper(at, hole, agnd_via):
    """The audio copper, from the pad centres `at(key)`, J2's west mounting hole and stage
    3's AGND via north of C1.2: [{"track"|"via": ...}]."""
    out = []

    def t(net, layer, width, pts):
        out.append({"track": {"net": net, "layer": layer, "width": width,
                              "pts": [[_r(x), _r(y)] for x, y in pts]}})

    def v(net, x, y):
        out.append({"via": {"net": net, "at": [_r(x), _r(y)], **VIA}})
    j54, j55, j21, j22 = at("J2.54"), at("J2.55"), at("J2.21"), at("J2.22")
    m1, m2, m3, m4 = at("J57.1"), at("J57.2"), at("J57.3"), at("J57.4")
    rl1, rl2, rr1, rr2 = at("R221.1"), at("R221.2"), at("R222.1"), at("R222.2")
    px = J2_PX
    row1 = j54[1]
    ch_l, ch_g, ch_r = row1 + AO_CH_L, row1 + AO_CH_G, row1 + AO_CH_R
    dn_l, dn_g, dn_r = hole[0] + AO_DN_L, hole[0] + AO_DN_G, hole[0] + AO_DN_R
    wl, wg, wr = rl1[1] + AO_W_L, rl1[1] + AO_W_G, rl1[1] + AO_W_R
    # the lanes west of the step: AO_R 0.6 (N-13) + 0.125 + 0.025 north of the end of stage
    # 3's 0.8 mm AGND track into that via (0.4 north of its centre), the others a pitch
    # further each
    w_r = agnd_via[1] - 1.15
    w_g, w_l = w_r - W_PITCH, w_r - 2 * W_PITCH
    # the step: every lane on one 45-degree line x - y = c, c one pitch x sqrt 2 apart
    xd = rl2[0] + X_DIAG
    c_l = xd - wl
    c_g, c_r = c_l - 1.2, c_l - 2.4

    def on(c, y):
        return (c + y, y)
    g = "AO_GND_TPC"
    j57g = m4[1] + AO_J57_G
    t(g, F, 0.2, [j55, j54])
    t(g, F, 0.2, [j54, (j54[0], ch_g), (dn_g, ch_g), (dn_g, wg), on(c_g, wg), on(c_g, w_g),
                  (m4[0], w_g), m4])
    t(g, F, 0.2, [m4, (m4[0], j57g), (m2[0], j57g), m2])
    # AO_L_TPC: In2.Cu from pin 22 north between row 2's pins, through row 1's gap west of
    # its own column, to a via in the channel's north lane; F.Cu on to R221.1
    lt = "AO_L_TPC"
    xl = j22[0] - px
    t(lt, I2, W_AN, [j22, (j22[0], j54[1] + 1.25), (xl, j54[1] + 0.75), (xl, ch_l)])
    v(lt, xl, ch_l)
    t(lt, F, W_AN, [(xl, ch_l), (dn_l, ch_l), (dn_l, rl1[1]), rl1])
    # AO_L_BNC: west from R221.2 on R221's row, the step north, then 45 degrees up to L_J57
    # south of J57.3's centre, west to the line through J57.3 and J57.4's midpoint square to
    # them, and down that line through the gap to J57.1
    lb = "AO_L_BNC"
    mid = ((m3[0] + m4[0]) / 2, (m3[1] + m4[1]) / 2)
    l57 = m3[1] + L_J57
    a = (mid[0] + (mid[1] - l57), l57)           # on the line, at L_J57
    b = (a[0] + L_J57_RUN, l57)                  # the rise's top
    t(lb, F, W_AN, [rl2, on(c_l, wl), on(c_l, w_l), (b[0] + (w_l - l57), w_l), b, a, mid,
                    m1])
    # AO_R_TPC: In2.Cu from pin 21 north through row 3's gap, round pin 55 by row 2's gap
    # east of it and back through row 1's gap west of pin 54, to a via in the channel's south
    # lane; F.Cu west, down the descent's east lane and east to R222.1
    rt = "AO_R_TPC"
    run = rr1[1] + AO_R_RUN
    t(rt, I2, W_AN, [j21, (j21[0], j21[1] - 2.215), (j21[0] + px / 2, j55[1] + J2_PY / 2),
                     (j21[0] + px, j55[1]), (j21[0] + px / 2, j54[1] + J2_PY / 2),
                     (j21[0], j54[1]), (j21[0], row1 + AO_R_VIA)])
    v(rt, j21[0], row1 + AO_R_VIA)
    t(rt, F, W_AN, [(j21[0], row1 + AO_R_VIA), (j21[0] - 0.2, ch_r), (dn_r, ch_r),
                    (dn_r, run), (rr1[0], run), rr1])
    # AO_R_BNC: from R222.2 west to the descent's east lane, round AO_GND's corner into the
    # west leg's south lane, the step north, to its via south of the lane east of J57.4;
    # B.Cu north and west into J57.3
    rb = "AO_R_BNC"
    va = (m4[0] + R_VIA_DX, m4[1] + R_VIA_DY)
    bx = m4[0] + R_B_X
    t(rb, F, W_AN, [rr2, (dn_r, rr2[1]), (dn_r, wr - 0.45), (dn_r - 0.45, wr), on(c_r, wr),
                    on(c_r, w_r), (va[0] + (va[1] - w_r), w_r), va])
    v(rb, *va)
    t(rb, B, W_AN, [va, (bx, m3[1] + 0.89), (bx - 0.89, m3[1]), m3])
    return out


def fixed():
    return []


def nets(board_nets):
    return [n for n in board_nets if n in NETS]


def zones():
    return []


def layers(net):
    return (F, B)


def order(nets):
    return []


# ---- the engine ------------------------------------------------------------------------------
K21_KEEP = 5.0          # PD1_COMP_PFI's keep-off from the AI and AO copper
IN2_COST = 3.0
# J36's NI outputs take In2.Cu at a lower cost (task R10 fix round 2): with J36.62's notch
# held (K-18), the front strip no longer carries them west past J36's middle, and at 3.0 the
# outputs of J36's east half wall each other in north of the field (A_EYE_LP_NI and
# A_EYE_RX_NI fail in every order tried).
IN2_COST_J36 = 1.2
# Where no via of this stage's engine may go, whatever the net (Notes from R10's areas were
# the mux bank's; rev B's are set from the necks measured after the stage). Rev B: the
# -12V plane's bar over the NI bank (stage 2's last -12V rectangle, which joins U31-U34's
# -12V pins to the spine) was cut to 1.55 mm by a line of the trunks' and outputs' vias
# across it (task 10, ruling 100). A band along its south edge NEG12_BAND tall keeps no via:
# 2.2 mm of plane or more once the vias beside it take their 0.3 + 0.2 mm (S-7 floor 2.0).
NEG12_BAND = 3.2


def _neg12_band():
    from hardware.gen.route.stages.s02_planes import neg12_rects
    x0, _, x1, y1 = neg12_rects()[-1]
    return (_r(x0), _r(y1 - NEG12_BAND), _r(x1), _r(y1))


NO_VIA: list = [_neg12_band()]


def _rect(x0, y0, x1, y1, lays):
    from hardware.gen.route.search import rect_area
    return rect_area(x0, y0, x1, y1, tuple(lays))


def agnd_within(lays=(F, B, I2)):
    """K-18: the path stays over the AGND plane (In1.Cu), on every layer it may use."""
    from hardware.gen.route.search import Area
    return [Area(tuple(AGND_REGION), tuple(lays))]


def via_window_avoid(x0, y0, x1, y1):
    """Everywhere but the rectangle, as via_avoid areas (a via site only inside it)."""
    lay = (F, B)
    return [_rect(-1.0, -1.0, BW, y0, lay), _rect(-1.0, y1, BW, BH, lay),
            _rect(-1.0, -1.0, x0, BH, lay), _rect(x1, -1.0, BW, BH, lay)]


# K-18 against the fill (task R10 fix rounds 1 and 2): stage 2's AGND plane is notched from
# the board's edge round J2.62 and J36.62 (K-20; s02_planes.K20_CLEAR, 0.7 + 0.75 mm round
# each pin: J2.62's from the back edge, J36.62's from the front edge). No A_* track may cross
# either (K-18: "whole length", "the only place" is S-6's branches): each is held NOTCH_MARGIN
# beyond the notch, a track's half width and a little, so that its edge stays over the fill.
NOTCH_MARGIN = 0.15


def notches():
    """{pin: (x, y, side)}: side -1 for a notch from the back edge (J2.62), +1 from the
    front edge (J36.62)."""
    out = {}
    for key in ("J2.62", "J36.62"):
        x, y = placed.at(key)
        out[key] = (x, y, -1.0 if y < chk.BOARD_H / 2 else 1.0)
    return out


def notch_keep():
    from hardware.gen.route.stages.s02_planes import _P62
    out = []
    for x, y, side in notches().values():
        h = _P62 + NOTCH_MARGIN
        y0, y1 = (-1.0, y + h) if side < 0 else (y - h, BH)
        out.append(_rect(x - h, y0, x + h, y1, (F, B, I2)))
    return out


def no_via():
    return [_rect(*r, (F, B)) for r in NO_VIA]


def inner_allowed():
    """In2.Cu only inside the named N-13 areas: every other In2.Cu cell avoided."""
    (a0, a1, a2, a3), (b0, b1, b2, b3) = INNER_AREAS["J2"], INNER_AREAS["J36"]
    return [_rect(-1.0, -1.0, BW, a1, (I2,)), _rect(-1.0, a3, BW, b1, (I2,)),
            _rect(-1.0, b3, BW, BH, (I2,)),
            _rect(-1.0, a1, a0, a3, (I2,)), _rect(a2, a1, BW, a3, (I2,)),
            _rect(-1.0, b1, b0, b3, (I2,)), _rect(b2, b1, BW, b3, (I2,))]


def plen(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def net_len(result, net):
    return sum(plen(t["pts"]) for t in result.tracks if t["net"] == net)


def net_vias(result, net):
    return len([v for v in result.vias if v["net"] == net])


def _span(g, net):
    pts = [p.at for p in g.pads if p.net == net]
    xs = [q[0] for q in pts]
    ys = [q[1] for q in pts]
    return math.hypot(max(xs) - min(xs), max(ys) - min(ys))


def _copper_pts(res, net):
    out = []
    for t in res.tracks + [f["track"] for f in res.fixed if "track" in f]:
        if t["net"] == net:
            out += [tuple(q) for q in t["pts"]]
    out += [tuple(v["at"]) for v in res.vias + [f["via"] for f in res.fixed if "via" in f]
            if v["net"] == net]
    return out


def _has_copper(res, p) -> bool:
    """Does this stage's copper of p's net end inside pad p (a track end or a via)?"""
    from hardware.gen.route.stage import _in_poly
    return any(_in_poly(q[0], q[1], list(p.polygon)) for q in _copper_pts(res, p.net))


def split_y():
    """Halfway between the northern pads (front ends, comparators, task-PC bank) and the NI
    bank: copper north of it is a net's branches, south of it its NI buffer's."""
    north = max(q.y for r in FRONT_END + COMPARATORS + TPC_BANK for q in placed.footprint(r).pads)
    south = min(q.y for r in NI_BANK for q in placed.footprint(r).pads)
    return _r((north + south) / 2)


def north_ni():
    """The NI outputs whose 100 Ohm sits north of the NI bank's pads (R85, R89, R93): each
    crosses the bank between its buffers, so it goes first."""
    top = min(placed.box(f"{r}.{q.num}")[1] for r in NI_BANK
              for q in placed.footprint(r).pads)
    return [n for n in NI if any(q.ref.startswith("R") and q.y < top
                                 for q in placed.net_pads(n))]


def _hole():
    """J2's west mounting hole (an unnumbered pad)."""
    return min(((q.x, q.y) for q in placed.footprint("J2").pads if not q.num),
               key=lambda q: q[0])


def _agnd_via(ctx):
    """Stage 3's AGND via nearest C1.2 (the bulk capacitor's ground), from the earlier
    route files."""
    c1 = placed.at("C1.2")
    vias = []
    for r in ctx.earlier:
        d = r.as_dict()
        vias += [tuple(v["at"]) for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]
                 if v["net"] == "AGND"]
    return min(vias, key=lambda v: math.dist(v, c1))


def route(ctx):
    from hardware.gen.route.search import Copper, ViaSite, route_connection
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    say = print
    t0 = time.time()
    g = ctx.grid
    P = {p.key: p for p in g.pads}
    res = ctx.result
    stats = {}
    protect = protect_ways(ctx)
    sy = split_y()

    def note(net, t):
        stats[net] = (round(net_len(res, net), 1), net_vias(res, net))
        bad = ctx.failed.get(net)
        say(f"  {net}: {'ok' if not bad else 'FAILED ' + str(bad)} {time.time() - t:.1f}s "
            f"{stats[net][0]} mm {stats[net][1]} vias", flush=True)

    def kw_for(net, inner, within, avoid, via_avoid):
        lays = (F, B, I2) if inner else (F, B)
        w = list(within) if within is not None else agnd_within(lays)
        av = list(avoid) + protect + (inner_allowed() if inner else []) + \
            (notch_keep() if net.startswith("A_") else [])
        va = list(via_avoid) + no_via()
        return lays, dict(within=w, avoid=av, via_avoid=va,
                          layer_cost={I2: IN2_COST_J36 if net in NI else IN2_COST}
                          if inner else None)

    def join(net, pads, inner=False, within=None, avoid=(), via_avoid=(), **kw):
        """Join `pads` to the net's copper (or, with none, to each other), nearest pad
        first."""
        t = time.time()
        lays, k = kw_for(net, inner, within, avoid, via_avoid)
        k.update(kw)

        def laid():
            return bool(_copper_pts(res, net))
        joined = [p for p in pads if _has_copper(res, p)]
        left = [p for p in pads if p not in joined]
        if not joined and not laid():
            joined, left = [left[0]], left[1:]
        while left:
            refs = [q.at for q in joined] + _copper_pts(res, net)
            left.sort(key=lambda p: (min(math.dist(p.at, q) for q in refs), p.key))
            goal = left.pop(0)
            src = list(joined)
            if laid():
                src.append(Copper(net, layers=lays))
            path = route_connection(g, net, src, [goal], lays, **k)
            if path is None:
                ctx.failed.setdefault(net, []).append(goal.key)
                continue
            res.add_path(path)
            g.add_copper(res)
            joined.append(goal)
        note(net, t)

    def pads_of(net, refs=None):
        return sorted((p for p in g.pads if p.net == net and (refs is None or p.ref in refs)),
                      key=lambda p: p.key)

    def tree(net, **kw):
        join(net, pads_of(net), **kw)

    def to_plane(net, src, box):
        """A dedicated trace from `src` to its own via inside `box` (K-20)."""
        t = time.time()
        lays, k = kw_for(net, False, None, (), ())
        k["via_avoid"] = via_window_avoid(*box) + no_via()
        path = route_connection(g, net, [src], [ViaSite()], lays, allow_via=False,
                                max_cost=60.0, **k)
        if path is None:
            ctx.failed.setdefault(net, []).append(src.key)
        else:
            res.add_path(path)
            g.add_copper(res)
        say(f"  {net} from {src.key}: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s",
            flush=True)

    # 0. the audio pair and its return (K-22, G-17), from the pads' centres
    for f in audio_copper(lambda key: P[key].at, _hole(), _agnd_via(ctx)):
        if "track" in f:
            q = f["track"]
            res.add_track(q["net"], q["layer"], q["width"], q["pts"])
        else:
            q = f["via"]
            res.add_via(q["net"], q["at"], q["size"], q["drill"])
    g.add_copper(res)
    # 1. J2's AISENSE (K-20); then every buffer input's way out, reserved (input_ways)
    to_plane("AGND", P["J2.62"], AISENSE_VIA_BOX["J2"])
    keeps = input_ways(ctx)               # {input net: its pin's way out, reserved}
    rkeeps = {}                           # {output net: its 100 Ohm's way out}
    bf = buffer_fields(g)
    ikeep = [a for d in (keeps, rkeeps) for v in d.values() for a in v] + bf

    def others(n):
        return [a for d in (keeps, rkeeps) for k, v in d.items() if k != n for a in v]
    # 2. the buffer outputs, each through its own 100 Ohm (K-19): op-amp output, its
    #    feedback pin and the resistor, all within 4 mm, clear of the inputs' ways
    for n in sorted(NI_BUF + TPC_BUF, key=lambda n: (_span(g, n), n)):
        tree(n, avoid=[a for d in (keeps, rkeeps) for v in d.values() for a in v])
    # the task-PC outputs' 100 Ohm pads keep their ways out through the branches, until
    # their nets are routed in step 4 (task 10 fix round 1: with K-15's front ends, A_JOY_X's
    # branch walled R99.2 in between C82 and A_MISC1's)
    rkeeps.update(resistor_ways(ctx, TPC))
    # 3. the north branches, with the layers' directions (HV: F.Cu north-south, B.Cu
    #    east-west), so that crossings are vias, never walls of both layers, while the
    #    task-PC bank is still open: each task-PC buffer input and comparator input to its
    #    amplifier's output (the photodiodes' are step 6's), the westmost first
    def lay(path, n):
        if path is None:
            return False
        res.add_path(path)
        g.add_copper(res)
        return True
    branches = sorted(((p, n) for n in A16 if n not in ("A_PD1", "A_PD2")
                       for p in pads_of(n, TPC_BANK + COMPARATORS)),
                      key=lambda pn: (pn[0].at[0], pn[0].key))
    for p, n in branches:
        t = time.time()
        lays, k = kw_for(n, False, None, others(n), ())
        fe = pads_of(n, FRONT_END)
        src = [Copper(n, layers=lays, clip=(-1.0, -1.0, BW, sy))] \
            if any(q[1] < sy for q in _copper_pts(res, n)) else []
        path = route_connection(g, n, [p], fe + src, lays, prefer=HV, **k)
        if not lay(path, n):
            ctx.failed.setdefault(n, []).append(p.key)
        say(f"  {n} branch {p.key}: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s",
            flush=True)
    # 4. J2's nine task-PC outputs (N-13: In2.Cu out of the inner rows), then PD1_COMP_PFI,
    #    held K21_KEEP from the AI and AO copper (K-21)
    for n in sorted(TPC, key=lambda n: (_span(g, n), n)):
        tree(n, inner=True, avoid=ikeep)
        rkeeps.pop(n, None)
    ao = [t for t in list(res.tracks) + [f["track"] for f in res.fixed if "track" in f]
          if t["net"] in AO + ["AO_GND_TPC"] + TPC]
    keep = [seg_area(a, b, K21_KEEP, (F, B, I2)) for t in ao for a, b in zip(t["pts"], t["pts"][1:])]
    tree("PD1_COMP_PFI", inner=True, avoid=keep)
    # 5. J36's AISENSE (K-20)
    to_plane("AGND", P["J36.62"], AISENSE_VIA_BOX["J36"])
    # 6. the photodiodes' outputs whole (front end, NI buffer, comparator), before their
    #    buffer's own nets crowd U32's inputs (U32.10 and U32.12 sit under R84 and R85)
    for n in ("A_PD1", "A_PD2"):
        join(n, pads_of(n, FRONT_END), avoid=others(n), prefer=HV)
        join(n, pads_of(n, ["U32"]), avoid=others(n), prefer=HV)
        join(n, pads_of(n, COMPARATORS), avoid=others(n), prefer=HV)
    # 7. the NI outputs to resistors north of the NI bank, which cross the bank between its
    #    buffers
    north = north_ni()
    for n in north:
        tree(n, inner=True, avoid=others(n) + bf, prefer=HV)
    # the other NI outputs' resistor pads keep their ways out until their nets are routed
    rkeeps.update({n: v for n, v in resistor_ways(ctx).items() if n not in north})
    for n, v in j36_ways(ctx, protect).items():
        if n not in north:
            rkeeps.setdefault(n, []).extend(v)
    # 8. the trunks (HV): each amplifier's output and its branches (copper north of split_y)
    #    joined to its NI buffer input; then its other pins; the westmost front end first.
    #    Before the other NI outputs (rev B, ruling 100): the NI bank is 8 mm north of J36,
    #    and J36's outputs to resistors at the bank's ends, laid first, ring the bank on both
    #    outer layers and wall its inputs off from the north. A trunk's input way is released
    #    once the trunk is laid (its own copper holds the place from then on).
    for n in sorted((n for n in A16 if n not in ("A_PD1", "A_PD2")),
                    key=lambda n: (min(p.at[0] for p in pads_of(n, FRONT_END)), n)):
        t = time.time()
        lays, k = kw_for(n, False, None, others(n), ())
        src = pads_of(n, NI_BANK)
        goal = [Copper(n, layers=lays, clip=(-1.0, -1.0, BW, sy))] \
            if any(q[1] < sy for q in _copper_pts(res, n)) else pads_of(n, FRONT_END)
        path = route_connection(g, n, src, goal, lays, prefer=HV, **k)
        if not lay(path, n):
            ctx.failed.setdefault(n, []).append("trunk")
        say(f"  {n} trunk: {'ok' if path else 'FAILED'} {time.time() - t:.1f}s", flush=True)
        join(n, pads_of(n), avoid=others(n), prefer=HV)
        if path is not None:
            keeps.pop(n, None)
    # 9. J36's other NI outputs (N-13: In2.Cu out of the inner rows). First the two whose
    #    pins are over or beside J36.62's notch and that the front strip does not take west
    #    (A_EYE_LP_NI at J36.28, A_EYE_RX_NI at J36.65; K-18, task R10 fix round 2), then the
    #    two to the bank's west end (R78, R81), then the rest shortest first
    west = ["A_EYE_LP_NI", "A_EYE_RX_NI", "A_EYE_LX_NI", "A_EYE_RY_NI"] + EAST_NI
    for n in west + sorted((n for n in NI if n not in west + north),
                           key=lambda n: (_span(g, n), n)):
        tree(n, inner=True, avoid=others(n) + bf, prefer=HV)
        if n in ctx.failed:
            # walled in by the later outputs' reservations: it goes now over them (the
            # earlier output wins; a later one it walls in goes again below)
            ctx.failed.pop(n)
            tree(n, inner=True, avoid=[a for k, v in keeps.items() if k != n for a in v] + bf,
                 prefer=HV)
        if n not in ctx.failed:
            rkeeps.pop(n, None)
    #    an output that the others' reservations walled in keeps its own, and goes again last,
    #    once every other output has landed and released its reservation (rev B, ruling 100)
    for n in [n for n in west + sorted(NI) if n in ctx.failed and n not in north]:
        if n in ctx.failed:
            ctx.failed.pop(n)
            tree(n, inner=True, avoid=others(n) + bf, prefer=HV)
    say(f"stage 9: {time.time() - t0:.0f} s, failed {sorted(ctx.failed)}", flush=True)
    for n in sorted(stats):
        say(f"  {n}: {stats[n][0]} mm, {stats[n][1]} vias")
    # the escape probe (stages 4, 6, 7 and 8's): no later stage's pad walled off
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe() + probe_near(ctx, line)
    say(f"escape probe: {len(stuck)} pads walled off {stuck}", flush=True)
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]


PROBE_NEAR = 3.0
PROBE_TRACK = 5.0
# Pads walled before this stage, which its probe excuses: stage 7's (its PRE_STUCK), U55's
# threshold outputs, pins 7 to 9, whose 0.25 mm ANALOG nets cannot leave a 0.5 mm-pitch MSOP
# pad between its neighbours at 0.2 mm (S-5's necks are stage 10's). The probe finds them
# walled on the board through stage 8, before any copper of this stage (task 10).
PRE_STUCK: tuple = ("U55.7", "U55.8", "U55.9")


def probe_near(ctx, line) -> list[str]:
    """Stage 8's probe_near (the shared escape.probe_near), for this stage: the later stages'
    pads round this stage's copper (the bypass capacitors, the buffers' and amplifiers' rail
    pins, the comparators' other pins), but PRE_STUCK."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, COMPLETE, skip_keys=frozenset(PRE_STUCK), near=PROBE_NEAR,
                  track=PROBE_TRACK)


# The NI outputs that the later ones wall in when they go after them, in the order that
# routes them all (rev B, task 10, found by trial among eight orders): A_MIC_NI (J36.61, in
# J36's third row, which the outputs round it enclose on In2.Cu), R84.2's and R92.2's (in
# the bank's gaps and at its north-east corner), then J36's east end (J36.33, J36.34) and
# A_MISC1_NI
EAST_NI = ["A_MIC_NI", "A_PD1_NI", "A_MISC2_NI", "A_EYE_LY_NI", "A_AMB_NI", "A_MISC1_NI"]


# the trunks' layer directions: F.Cu north-south, B.Cu east-west (the trial router's HV
# scheme), so that a trunk crosses another's bundle by a via, never meets a wall of both
HV = {"F.Cu": "v", "B.Cu": "h"}


# Later stages' pads that this stage's copper walled off in development (the escape probe):
# their ways out are reserved before anything is laid. Rev A's six were round the mux bank
# and its buffers' old places; rev B's are found again by the probe. C82.2 (AGND, the eye
# buffers' bypass) and D38.2 (+12V, MISC3's clamp diode, with the MISC3 shield beside it on
# B.Cu since K-15's ruling 103) joined in fix round 1 of task 10.
PROTECT: list = ["C68.1", "C73.1", "C73.2", "C76.1", "C76.2", "C77.1", "C77.2", "C79.1", "C79.2",
                 "U33.4", "C82.2", "D38.2"]


def protect_ways(ctx):
    """PROTECT's pads' ways out (the shared escape.ways: 0.45 mm round each stub, 0.65 mm
    round its via site), and each via site held PANEL_KEEP round on the outer layers too: a
    panel net (N-13, 0.6 mm from everything) passing 0.65 mm from the site walls it off, as
    A_AMB_NI and A_EYE_RY_NI did C76.2's in development (rev B, task 10). [Area]."""
    from hardware.gen.route.stages.escape import way, ways
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    out = ways(ctx, PROTECT, WAY_MAX, via_avoid=no_via())
    P = {p.key: p for p in ctx.grid.pads}
    for key in PROTECT:
        path = way(ctx.grid, P[key], WAY_MAX, via_avoid=no_via())
        if path is not None:
            end = path.cells[-1][1:]
            out.append(seg_area(end, end, PANEL_KEEP, (F, B)))
    return out


# a protected via site's hold against the panel nets: the via's 0.3 mm, N-13's 0.6 mm, half
# a 0.25 mm track and a margin
PANEL_KEEP = 1.05
PANEL_STUB = 0.9          # and round a panel net's reserved stub: N-13's 0.6, a 0.25 track


def input_ways(ctx):
    """Each buffer input pin's way out (U31-U37 pins 3, 5, 10, 12): the engine's shortest
    F.Cu stub from the pad to a via site (at most WAY_MAX mm), searched before anything else
    of this stage is laid, and reserved for that pin's net (0.45 mm round the stub, 0.65 mm
    round the via site) until its trunk arrives. Without it the connectors' outputs (panel
    nets, held 0.6 mm from everything) and the earlier trunks wall the inputs in.
    {net: [Area]}."""
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    g = ctx.grid
    out = {}
    for p in sorted(g.pads, key=lambda p: p.key):
        if p.ref not in BUFFERS or p.num not in ("3", "5", "10", "12") or p.net not in A16:
            continue
        path = route_connection(g, p.net, [p], [ViaSite()], (F,), allow_via=False,
                                max_cost=WAY_MAX, via_avoid=no_via())
        if path is None:
            continue
        areas = []
        for t in path.tracks():
            areas += [seg_area(a, b, 0.45, (F,)) for a, b in zip(t["pts"], t["pts"][1:])]
        end = path.cells[-1][1:]
        areas.append(seg_area(end, end, 0.65, (F, B)))
        out.setdefault(p.net, []).extend(areas)
    return out


WAY_MAX = 6.0


def j36_ways(ctx, protect=()):
    """Each NI output's J36 pin's way out (rev B, task 10): the engine's shortest run from
    the pin to a via site on one layer, In2.Cu only inside J36's N-13 area, the deepest row
    first, each way avoiding those found before it; reserved for that net until it is routed
    (PANEL_STUB round an outer-layer run, IN2_STUB round an In2.Cu one, PANEL_KEEP round the
    via site). Without it the outputs routed first take the In2.Cu lanes between J36's rows
    that a later output's pin needs (J36.30, J36.61, J36.26 in development). {net: [Area]}."""
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    g = ctx.grid
    pins = sorted((p for p in g.pads if p.ref == "J36" and p.net in NI),
                  key=lambda p: (-p.at[1], p.at[0]))
    out, acc = {}, []
    for p in pins:
        path = route_connection(g, p.net, [p], [ViaSite()], (F, B, I2), allow_via=False,
                                max_cost=J36_WAY_MAX, within=agnd_within(),
                                avoid=list(protect) + inner_allowed() + notch_keep() + acc,
                                via_avoid=no_via(), layer_cost={I2: IN2_COST_J36})
        if path is None:
            continue
        areas = []
        for t in path.tracks():
            r = IN2_STUB if t["layer"] == I2 else PANEL_STUB
            areas += [seg_area(a, b, r, (t["layer"],)) for a, b in zip(t["pts"], t["pts"][1:])]
        end = path.cells[-1][1:]
        areas.append(seg_area(end, end, PANEL_KEEP, (F, B, I2)))
        out.setdefault(p.net, []).extend(areas)
        acc += areas
    return out


J36_WAY_MAX = 12.0
IN2_STUB = 0.5            # round a reserved In2.Cu run: a 0.25 mm track, 0.2 mm, a margin


def resistor_ways(ctx, nets=None):
    """Each NI output's (or each of `nets`') 100 Ohm pad (R78-R93 pin 2, the A_*_NI end)
    way out, found and reserved as input_ways() does, for that net until it is routed (rev
    B, task 10: the NI
    resistors sit in the bank's gaps and rows, and the trunks and the earlier outputs fenced
    R79.2, R84.2, R86.2, R90.2 and R92.2 in, one or another in every order tried). Held as
    a panel net's (N-13): PANEL_STUB round the stub, PANEL_KEEP round the via site.
    {net: [Area]}."""
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    g = ctx.grid
    out = {}
    for p in sorted(g.pads, key=lambda p: p.key):
        if p.net not in (NI if nets is None else nets) or not p.ref.startswith("R"):
            continue
        path = route_connection(g, p.net, [p], [ViaSite()], (F,), allow_via=False,
                                max_cost=WAY_MAX, via_avoid=no_via())
        if path is None:
            continue
        areas = []
        for t in path.tracks():
            areas += [seg_area(a, b, PANEL_STUB, (F,)) for a, b in zip(t["pts"], t["pts"][1:])]
        end = path.cells[-1][1:]
        areas.append(seg_area(end, end, PANEL_KEEP, (F, B)))
        out.setdefault(p.net, []).extend(areas)
    return out


def buffer_fields(g):
    """Each buffer's pin field on F.Cu (U31-U37, 0.3 mm round their pads), kept clear of
    the connectors' outputs: an output passing between a buffer's pin rows walls in its
    inputs and its outputs' feedback joins."""
    out = []
    for ref in BUFFERS:
        ps = [p for p in g.pads if p.ref == ref]
        out.append(_rect(min(p.bbox[0] for p in ps) - 0.3, min(p.bbox[1] for p in ps) - 0.3,
                         max(p.bbox[2] for p in ps) + 0.3, max(p.bbox[3] for p in ps) + 0.3,
                         (F,)))
    return out
