"""Stage 11 (task R12): the remaining digital nets, routing-brief §3 step 11 (K-32 to K-37,
G-23), the escapes from J3, the optocouplers' LED sides, and every other net that is not a
rail, a ground or the fan pair (the controller's ruling on scope, 2026-11-29).

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm
of an SMD pad (N-16); every track 0.2 mm (Default) or its class's width (INTAN_AO* 0.25, N-7);
N-13's 0.6 mm round every panel net is the engine's, from the rules; nothing crosses x = 170
or y = 165 east of it (stage 7's walls, G-10, B-17); no via in stage 9's NO_VIA areas; stage
9's rail and bypass sites, stage 10's PROTECT_WAYS and R12_SITES, this stage's r13_sites()
and FAN_WAY are held free.

HAND-PLANNED (fixed()):
- The four LED-driver pairs (K-33): Pair, U11/U73 (u11_copper). Each paralleled output's two
  legs are equal by construction and at most 9.9 mm (leg_lengths); see the comments there.
  Each input leaves U_a north or south through its gap or body channel and taps its U_b pad
  from the inner end; row 4's two north pieces join on B.Cu north of the pair (Pair.build).
  U10 and U72 take each input on two rows, which interleave: u10_inputs joins their four
  pins by hand, with one exit per net.
- U11's fan-out under N-13's extended exemption (constraints.md N-13, [extended since the
  ruling, task R12, 2026-11-29]): pads carrying panel nets leave on alternate sides, so that
  two U11 nets' tracks are never within 0.6 mm outside the pads' fan-out.
- The four J3 outputs from U11 (TPC_PLAN), east under U11 and U73 and north on their own
  lanes between the driver pairs and BARCODE_BUF.
- The optocouplers' pin-6 cathodes (and U61's pin 8), boxed in by their neighbours' LED
  resistors, drop to B.Cu by their pads (pin6_copper).

THE ENGINE (route(ctx), Joiner): every other connection, net by net, nearest terminal first,
from the pads and the fixed copper's ends (exits()). The groups and their order (plan()):
the optocouplers' anodes and their cathodes' first legs (short, in front of the LED-side
pads), the cathodes from the pairs' exits, the other buffered outputs, J3's escapes (In2.Cu
allowed only inside J3_AREA, J3's pin field and its series resistors, where N-13 leaves no
outer-layer way out of J3's inner rows), the clamp ends of the inputs (series resistor, clamp
diode, input-buffer pin), the inputs from the buffers to the pairs, the Pi and header nets,
U11's J3 outputs from their lanes, and the rest. Every LED-side pad, input-buffer pin and
series resistor pad has an approach lane only its own net may enter (lanes()). A group that
fails is undone and tried in other orders (Joiner.group). Then the escape probe of stages 4
to 10 (escape.probe_near) over every later stage's pad round this stage's copper; the pads it
found walled in development have their ways reserved first (PROTECT).

THE PLANES AND R13's WAYS (task R12 fix round 1, the controller's ruling of 2026-11-30):
- J3's In2.Cu escapes stay inside stage 2's hole in +5V over J3's pin field (J3_AREAS, the
  same polygon as s02_planes.J3_FIELD), so they leave no slivers of plane; no via of this
  stage stands in the +5V band north of the hole (NORTH_BAND).
- U8's and U9's inputs take their In2.Cu crossing only when the outer layers fail their pair's
  group (Joiner.in2_group).
- The LED sides' vias beside the U8 and U9 pairs keep to two columns (CANYON_KEEPS), so that
  DGND and +5V run whole between them.
- R13's ways (r13_sites(), stage 10's PROTECT_WAYS, FAN_RTN's way into NT2.1, FAN_WAY, and its
  hop north under stage 7's wall on In2.Cu, FAN_HOP in FAN_RTN_IN2_AREA) are held 0.2 mm
  clear, edge to edge, of this stage's copper (keep_areas(), keep_vias()).
- plane_check(): the stage fails if +5V, +3V3 or DGND holds a piece of 5 mm2 or more behind a
  neck under 2.0 mm (the judge's erosion and floor), or a second island of any size; every
  neck under 2.5 mm is logged.

TASK R12c (stage 6 re-planned first: CAM_SYNC_BEH1 and BARCODE_PI on B.Cu):
- U11's four J3 outputs go before the outputs to J7, three west of the outputs' field and
  PD2_COMP_TPC across it on F.Cu (TPC_ORDER, TPC_GO_WEST); the outputs' group starts in
  PI_FIRST; U6's input lanes reach across stages 6 and 7's B.Cu rows (LANE_BOTTOM).
- The planes' necks that this stage's vias made are kept open by via keeps (NECK_VIA_KEEPS,
  J3_NECK_KEEPS), each traced to its via by measurement.
- Last, late_relay lays again the parts of three runs (LATE_RELAY), off U15.1's way
  (LATE_WAYS) and a via site that islanded DGND by J10.2.

TASK R13-CORNER (the user's decision of 2026-12-03, "Router tries the corner"): after
late_relay, corner() negotiates the corner under U11/U73 (negotiate.py's PathFinder loop):
this stage's engine copper in CORNER_WINDOW is taken up and laid again together with escape
placeholders for C154.2, R113.1 and C27.2, so that all three reach their planes; the escapes
that converge are R13's held ways (CORNER_WAYS in r13_sites(), and R13_ROUTES: R113.1 to
R116.1 at N-6's 0.4 mm).

FAB FIX ROUND 1 (2026-12-05): the engine ended J3.1's and J3.46's runs on vias in the pads' own
rings, 0.26 mm from their holes, under JLCPCB's pad hole-to-hole 0.45 mm. After bridges(),
pad_vias.drop_pad_vias() takes them out with their In2.Cu stubs, and carries J3.1's F.Cu and
J3.46's B.Cu ends into their pads. Stage 10's removed via at J7.22 keeps its place in this
stage's grid (pad_vias.hold_removed), so the search lays what it laid before.

COMPLETE: every net the stage touches; no rail, ground or fan net is touched (R13's).
DUE: N-4 and K-33 (the R12 row); K-2 is due from R7 and stays due.
"""
from __future__ import annotations

import math
import time
import types
from pathlib import Path

STAGE = 11
NAME = "remaining-digital"
DUE = ["N-4", "K-33"]

F, B, I1, I2 = "F.Cu", "B.Cu", "In1.Cu", "In2.Cu"
W = 0.2
VIA = {"size": 0.6, "drill": 0.3}


def _r(v):
    return round(v + 0.0, 4)


def _t(net, *pts, layer=F, width=W):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


# ---- the LED-driver pairs (K-33) ------------------------------------------------------------
# Each pair is two SN74AHCT541 (TSSOP-20, 0.65 mm pitch) side by side: U_a's pads at x 81.1
# (outputs, pins 11 to 18) and 86.9 (inputs, pins 9 to 2), U_b's at 90.1 (outputs) and 95.9
# (inputs). Row r (0 to 9) is at y0 + 0.65 r: on the west columns pin 11 + r, on the east
# columns pin 10 - r. Channel r's output is row r on both parts; its input is row r + 1.
# Each U_b output must cross U_a's input column to meet its U_a twin, and each U_a input must
# cross U_b's output column to meet its U_b twin. With two signal layers both crossings
# cannot sit in the rows, so the outputs cross on B.Cu in the rows and the inputs leave U_a
# at the package ends, through the gap (rows 1-3 north, 5-7 south) and U_a's body (rows 4
# and 8). K-33's legs (the judge: each leg at most 10 mm, the two within 1.0 mm, measured
# along the copper from where it leaves the pad) are made equal by construction:
#   U_a's output: an F.Cu stub west from its outer end to a via at XV_A; B.Cu east along the
#   row to the junction via at XJ, in U_a's body;
#   U_b's output: an F.Cu stub east from its inner end into U_b's body to a via at XV_B; B.Cu
#   west along the row to the same junction.
# So leg_a = (STUB_A - XV_A) + (XJ - XV_A) and leg_b = (XV_B - STUB_B) + (XV_B - XJ), equal
# when XJ = XV_A + XV_B - (STUB_A + STUB_B) / 2. Adjacent rows alternate (A, B, J) so that
# their vias are 0.8 mm or more apart; a row is 7.99 or 9.74 mm a leg.
# The LED branch rises at the junction and leaves U_a's body on F.Cu through four nested
# channels at each end: rows 0-3 north, rows 4-7 south.
XO_A, XI_A, XO_B, XI_B = 81.1, 86.9, 90.1, 95.9      # the four pad columns
STUB_A, STUB_B = 80.45, 90.75                         # where each output's stub leaves its pad
# (XV_A, XV_B, XJ) for rows 0 to 7, found by a search (task R12's report): every via 0.82 mm
# or more from the next row's, 0.52 mm or more from every pad (R134.1 and R150.1, the LED
# resistors' +5V pads, sit west of rows 6 and 7), and 0.82 mm or more from R13's rail-pin
# via sites (r13_sites); each junction west of the input channel in U_a's body where that
# channel passes (rows 0 to 4), and east of the four LED channels.
ROW = [(78.95, 91.37, 84.72), (77.95, 91.87, 84.22), (78.95, 91.37, 84.72),
       (77.85, 91.87, 84.12), (78.85, 91.37, 84.62), (79.35, 91.87, 85.62),
       (78.85, 91.37, 84.62), (79.35, 91.87, 85.62)]
LED_CH = (83.35, 82.95, 82.55, 82.15)                 # LED channels, nearest the end first
GAP_CH = (87.96, 88.505, 89.05)   # input channels in the gap, 0.545 apart: room to continue them
BODY_CH = 85.35                                       # input channel in U_a's body
UB_CH = (92.65, 93.2, 93.75, 94.3)                    # input channels in U_b's body
EXIT_X = 80.0                                         # the north LED branches' vias
# one of U10's LED branches ends without its via: closed in on B.Cu but along its own core
# (which would move the K-33 junction), its run continues on F.Cu, where the via would be
# joined on one layer only (DRC via_dangling)
NO_BRANCH_VIA = frozenset(["EVT_STROBE_BUF"])
SOUTH_VX = 84.2                                       # the south LED branches' vias


def rows(y0):
    return [_r(y0 + 0.65 * k) for k in range(10)]


def leg_lengths(row):
    """(leg_a, leg_b) of a row's construction, in mm: K-33's two legs."""
    xa, xb, xj = ROW[row]
    return (STUB_A - xa) + (xj - xa), (xb - STUB_B) + (xb - xj)


class Pair:
    """One LED-driver pair's fixed copper and the points the engine continues from."""

    def __init__(self, a, b, y0, out_nets, in_nets, south_clear, north_h=None):
        self.a, self.b, self.y = a, b, rows(y0)
        self.out_nets = out_nets        # row r -> output net (rows 0-7)
        self.in_nets = in_nets          # row r -> input net (rows 1-8)
        self.south_clear = south_clear  # the y the south exits run to (past the bypass caps)
        top = self.y[0] - 0.725
        # the north LED branches' turns (rows 0 to 3) and vias, (y, x), 0.8 mm apart
        self.north_h = north_h or [(top - 0.8 * (3 - r), EXIT_X) for r in range(4)]
        self.copper, self.exits = [], {}
        self.join_lanes = []           # (net, box): each joined input's approach (lanes())

    def exit(self, net, x, y):
        self.exits.setdefault(net, []).append((_r(x), _r(y)))

    def build(self):
        y = self.y
        top = y[0] - 0.725                           # 0.5 mm north of the pads' top edge
        bot = y[9] + 0.6                             # 0.375 mm south of their bottom edge
        for r in range(8):
            net = self.out_nets[r]
            xa, xb, xj = ROW[r]
            yr = y[r]
            self.copper += [_t(net, (STUB_A, yr), (xa, yr)), _v(net, xa, yr),
                            _t(net, (xa, yr), (xj, yr), layer=B),
                            _t(net, (xj, yr), (xb, yr), layer=B), _v(net, xb, yr),
                            _t(net, (STUB_B, yr), (xb, yr)), _v(net, xj, yr)]
            # the LED branch: west to its channel, along it out of the body, and west
            if r < 4:                               # north: row 3, the westmost, turns first
                ch = LED_CH[r]
                h, vx = self.north_h[r]
                pts = [(xj, yr), (ch, yr), (ch, h), (vx, h)]
            else:                                   # south: out of the body, east to a via
                ch = LED_CH[7 - r]
                h = bot + 0.8 * (7 - r)
                pts = [(xj, yr), (ch, yr), (ch, h), (SOUTH_VX, h)]
            self.copper.append(_t(net, *pts))
            if net not in NO_BRANCH_VIA:
                self.copper.append(_v(net, *pts[-1]))
            self.exit(net, *pts[-1])
        # the inputs: rows 1-3 north and 5-7 south through the gap, 4 and 8 through U_a's body
        for r in range(1, 9):
            net, yr = self.in_nets[r], y[r]
            if r in (1, 2, 3):
                ch = GAP_CH[r - 1]
                pts = [(XI_A + 0.65, yr), (ch, yr), (ch, top)]
            elif r in (5, 6, 7):
                ch = GAP_CH[7 - r]
                pts = [(XI_A + 0.65, yr), (ch, yr), (ch, bot)]
            elif r == 4:
                pts = [(XI_A - 0.65, yr), (BODY_CH, yr), (BODY_CH, top)]
            else:
                pts = [(XI_A - 0.65, yr), (BODY_CH, yr), (BODY_CH, bot)]
            self.copper.append(_t(net, *pts))
            self.exit(net, *pts[-1])
        # each input's U_b pad from its inner end, through U_b's body: rows 1-4 north, 5-8
        # south, each on its own channel, nested so that no tap crosses another's channel
        # A doubled input (two rows of each part: U10 and U72) has no tap: u10_inputs joins
        # its U_b pads.
        vals = list(self.in_nets.values())
        for r in range(1, 9):
            net, yr = self.in_nets[r], y[r]
            if vals.count(net) > 1 or r == 4:
                continue
            if r <= 4:
                ch, end = UB_CH[4 - r], top             # row 4 westmost, row 1 eastmost
            else:
                ch, end = UB_CH[r - 5], bot             # row 5 westmost, row 8 eastmost
            pts = [(XI_B - 0.65, yr), (ch, yr), (ch, end)]
            self.copper.append(_t(net, *pts))
            self.exit(net, *pts[-1])
        if all(vals.count(n) == 1 for n in vals):
            self.join_inputs(top, bot)
        return self

    def join_inputs(self, top, bot):
        """Each input's U_a piece joined to its U_b pin here, and every input taken on from
        its U_b pad's outer end, east of the pair, where the eight arrive one under another
        (task R12: the inputs' joins at the pairs walled each other off). North, rows 3, 2
        and 1 nest (gap channel to U_b tap, row 3 innermost) in arcs 0.6 mm apart; row 4's
        U_a piece (the body channel, west of them) drops to B.Cu north of the pair (0.775 mm
        off the R13 vias at pins 10), runs east under the arcs and down U_b's body, east of
        the output legs, and rises to its tap. South, rows 5, 6, 7 and 8 nest likewise
        below the bypass capacitor, row 8 turning east before the mounting hole's keep-out
        (mh_H6, south of U8). Each U_b pad's outer end has a stub east to its lane, which
        runs east and turns north (join_lane_x)."""
        y = self.y
        cu = self.copper
        xo = XI_B + 0.5
        hn = {3: top - 0.6, 2: top - 1.2, 1: top - 1.8}
        for r in (1, 2, 3):
            net = self.in_nets[r]
            cu.append(_t(net, (GAP_CH[r - 1], top), (GAP_CH[r - 1], hn[r]),
                         (UB_CH[4 - r], hn[r]), (UB_CH[4 - r], top)))
        net = self.in_nets[4]
        yb, x4 = top - 0.85, UB_CH[0]
        cu += [_t(net, (XI_B - 0.65, y[4]), (x4, y[4])), _v(net, x4, y[4]),
               _t(net, (x4, y[4]), (x4, yb), (BODY_CH, yb), layer=B),
               _v(net, BODY_CH, yb), _t(net, (BODY_CH, top), (BODY_CH, yb))]
        s0 = y[9] + 3.875
        hs = {5: s0, 6: s0 + 0.6, 7: s0 + 1.2, 8: s0 + 1.8}
        for r in (5, 6, 7):
            net = self.in_nets[r]
            ch = GAP_CH[7 - r]
            cu.append(_t(net, (ch, bot), (ch, hs[r]), (UB_CH[r - 5], hs[r]), (UB_CH[r - 5], bot)))
        net = self.in_nets[8]
        turn = y[9] + 4.075
        cu.append(_t(net, (BODY_CH, bot), (BODY_CH, turn), (BODY_CH + hs[8] - turn, hs[8]),
                     (UB_CH[3], hs[8]), (UB_CH[3], bot)))
        for r in range(1, 9):
            net = self.in_nets[r]
            xl = join_lane_x(r, self.a)
            cu.append(_t(net, (xo, y[r]), (JOIN_XS, y[r])))
            self.exits[net] = [(JOIN_XS, y[r])]
            self.join_lanes += [(net, (JOIN_XS - 0.2, y[r] - 0.2, xl + 0.2, y[r] + 0.2)),
                                (net, (xl - 0.2, JOIN_LANE_TOP + LANE_STEP * (r - 1),
                                       xl + 0.2, y[r] + 0.2))]

    def r13_sites(self):
        """R13's ways for the pair's rail pins, held free here: {pad: (net, stub, via)}."""
        y = self.y
        a, b = self.a, self.b
        return {
            f"{a}.10": ("DGND", [(87.0, y[0] - 0.15), (87.0, y[0] - 0.8)], (87.0, y[0] - 0.8)),
            f"{a}.1": ("DGND", [(87.0, y[9] + 0.15), (87.0, y[9] + 0.8)], (87.0, y[9] + 0.8)),
            f"{a}.19": ("DGND", [(80.45, y[8]), (79.85, y[8])], (79.85, y[8])),
            f"{a}.20": ("+5V", [(80.45, y[9]), (79.05, y[9])], (79.05, y[9])),
            f"{b}.10": ("DGND", [(95.9, y[0] - 0.15), (95.9, y[0] - 0.8)], (95.9, y[0] - 0.8)),
            f"{b}.1": ("DGND", [(95.9, y[9] + 0.15), (95.9, y[9] + 0.8)], (95.9, y[9] + 0.8)),
            f"{b}.19": ("DGND", [(90.95, y[8]), (91.6, y[8] + 0.25)], (91.6, y[8] + 0.25)),
        }


def _evt(k, kind):
    return f"EVT_D{k}_{kind}"


def pairs():
    out = []
    for a, b, y0, base, south in (("U8", "U70", 112.075, 0, 121.9),
                                  ("U9", "U71", 136.075, 8, 145.9)):
        outs = {r: _evt(base + 7 - r, "BUF") for r in range(8)}
        ins = {r: _evt(base + 8 - r, "CLAMP") for r in range(1, 9)}
        out.append(Pair(a, b, y0, outs, ins, south).build())
    outs = {0: "RWD_DLVR_INTAN_BUF", 1: "RWD_DLVR_BUF", 2: "STIM_TRIG_INTAN_BUF",
            3: "RWD_CMD_INTAN_BUF", 4: "EVT_STROBE_INTAN_BUF", 5: "STIM_TRIG_BUF",
            6: "RWD_CMD_BUF", 7: "EVT_STROBE_BUF"}
    ins = {1: "RWD_DLVR", 2: "RWD_DLVR", 3: "STIM_TRIG_CLAMP", 4: "RWD_CMD_CLAMP",
           5: "EVT_STROBE_CLAMP", 6: "STIM_TRIG_CLAMP", 7: "RWD_CMD_CLAMP",
           8: "EVT_STROBE_CLAMP"}
    # U10's north turns keep clear of R184 (x 83.03 to 85.47, y to 164.47), and their vias of
    # stage 6's BARCODE_BUF on B.Cu (y 166.35 from x 79.1 east, then south-west)
    u10 = Pair("U10", "U72", 168.575, outs, ins, 178.4,
               north_h=[(165.15, 80.0), (165.95, 77.8), (167.05, 80.0),
                        (167.85, 80.0)]).build()
    u10_inputs(u10)
    out.append(u10)
    return out


def u10_inputs(p):
    """U10 and U72 take each input on two rows (RWD_DLVR 1 and 2, STIM_TRIG_CLAMP 3 and 6,
    RWD_CMD_CLAMP 4 and 7, EVT_STROBE_CLAMP 5 and 8), and three of those pairs interleave,
    so no one layer can join them: each net's four pins are joined here, by hand, and the
    engine continues from one end (the net's exit). U_a's channels (north: RWD_CMD in the
    body, RWD_DLVR and STIM_TRIG in the gap; south: RWD_CMD, STIM_TRIG and EVT_STROBE in the
    gap, EVT_STROBE in the body) are the Pair's. Here:
    - RWD_DLVR: its two north channels meet and run east on F.Cu over U_b and down U_b's east
      side into pins 1 and 2's outer ends. Exit: the run's middle (no via).
    - STIM_TRIG_CLAMP: the north channel runs east to a channel in U_b's body (x 93.2) that
      takes pins 3 and 6 from their inner ends; the south channel drops past C153's west side,
      runs east under it and rises into the same channel. It is closed in by the others, so
      it drops to B.Cu at its south corner and leaves south-east. Exit: there (one via).
    - RWD_CMD_CLAMP: the body channel drops to B.Cu north of the pair and runs east under the
      others (between stage 6's BARCODE_BUF at y 166.35 and U72.10's R13 via) to a riser
      east of U_b (x 98.5) that takes pins 4 and 7's outer ends; the south channel drops past
      C153, runs east under STIM_TRIG and joins the riser. Exit: the riser (two vias).
    - EVT_STROBE_CLAMP: both U_a channels drop to B.Cu south of the pair (the body one west
      of U10.1's R13 via, the gap one past C153) and run east on B.Cu to vias in front of
      pins 5 and 8's outer ends. Exit: the B.Cu riser (four vias)."""
    y = p.y
    top, bot = y[0] - 0.725, y[9] + 0.6
    d, sg, c, e = "RWD_DLVR", "STIM_TRIG_CLAMP", "RWD_CMD_CLAMP", "EVT_STROBE_CLAMP"
    for n in (d, sg, c, e):
        p.exits.pop(n, None)
    xo = XI_B + 0.5                 # inside U_b's pads, at their outer ends
    xi = XI_B - 0.55                # inside U_b's pads, at their inner ends
    dy, sy, cy = top - 0.9, top - 0.4, top - 0.85       # the north runs
    cu = []
    # RWD_DLVR
    cu += [_t(d, (GAP_CH[0], top), (GAP_CH[0], dy), (U10_DX, dy), (U10_DX, y[2]), (xo, y[2])),
           _t(d, (GAP_CH[1], top), (GAP_CH[1], dy)),
           _t(d, (U10_DX, y[1]), (xo, y[1]))]
    p.exits[d] = [(_r(UB_CH[1] - 1.2), _r(dy))]
    # STIM_TRIG_CLAMP
    s_lo = U10_SY
    cu += [_t(sg, (GAP_CH[2], top), (GAP_CH[2], sy), (UB_CH[1], sy), (UB_CH[1], y[6]),
              (xi, y[6])),
           _t(sg, (UB_CH[1], y[3]), (xi, y[3])),
           _t(sg, (GAP_CH[1], bot), (GAP_CH[1], s_lo), (UB_CH[1], s_lo), (UB_CH[1], y[6])),
           _v(sg, UB_CH[1], s_lo),
           _t(sg, (UB_CH[1], s_lo), (UB_CH[1], U10_SX_Y), (U10_EXIT_X, U10_SX_Y), layer=B)]
    p.exits[sg] = [(U10_EXIT_X, U10_SX_Y)]
    # RWD_CMD_CLAMP
    c_lo = U10_CY
    cu += [_t(c, (BODY_CH, top), (BODY_CH, cy)), _v(c, BODY_CH, cy),
           _t(c, (BODY_CH, cy), (U10_CX, cy), layer=B), _v(c, U10_CX, cy),
           _t(c, (U10_CX, cy), (U10_CX, c_lo), (GAP_CH[0], c_lo), (GAP_CH[0], bot)),
           _t(c, (U10_CX, y[4]), (xo, y[4])),
           _t(c, (U10_CX, y[7]), (xo, y[7]))]
    p.exits[c] = [(U10_CX, _r(y[9] + 2.0))]
    # EVT_STROBE_CLAMP
    ev = U10_EVX
    cu += [_t(e, (BODY_CH, bot), (BODY_CH, U10_EBY)), _v(e, BODY_CH, U10_EBY),
           _t(e, (GAP_CH[2], bot), (GAP_CH[2], U10_EGY - 0.45), (U10_EGX, U10_EGY)),
           _v(e, U10_EGX, U10_EGY),
           _t(e, (xo, y[5]), (ev, y[5])), _v(e, ev, y[5]),
           _t(e, (xo, y[8]), (ev, y[8])), _v(e, ev, y[8]),
           _t(e, (BODY_CH, U10_EBY), (BODY_CH, U10_EBY + 0.6),
              (BODY_CH + U10_EGY - U10_EBY - 0.6, U10_EGY), (ev, U10_EGY), (ev, y[5]),
              layer=B)]
    p.exits[e] = [(ev, _r(y[9] + 2.0))]
    p.copper += cu


# U10's hand-joined inputs (u10_inputs): RWD_DLVR's riser east of U_b, RWD_CMD's riser and
# north run's y, STIM_TRIG's south run and its exit, EVT_STROBE's vias
U10_DX, U10_CX = 97.6, 98.5
U10_SY, U10_SX_Y, U10_EXIT_X = 179.4, 181.0, 100.5
U10_CY = 180.0
U10_EVX, U10_EBY, U10_EGX, U10_EGY = 97.5, 176.2, 89.4, 178.75


# ---- U11 and U73 ----------------------------------------------------------------------------
# U11's west column (x 81.1, pins 11 to 18 at y 154.075 + 0.65 k): RHS_STIM_OUT_BUF (11, 12),
# PD2_COMP_BUF (13), PD1_COMP_BUF (14) and the four J3 outputs (15 to 18), with pin 19
# (DGND) below them. N-13's 0.6 mm holds between two U11 nets' tracks (only a U11 pad against
# its fan-out is exempt: constraints.md N-13, task R12), so neighbouring pads that carry a
# panel net leave on opposite sides: 15 and 17 west, 16 and 18 east into the body, and so 14
# east and 19 west. Each J3 output drops to B.Cu at once and runs north on its own lane
# (x 77.85, 78.9, 80.0 and 81.0), 0.8 mm or more apart.
# K-33's two pairs here, PD1_COMP_BUF (U11.14 and U73.18 to U61.6) and PD2_COMP_BUF (U11.13
# and U73.17 to U61.8), meet on B.Cu, in a corridor that stage 10's copper leaves: north of
# PD1_COMP's via at (85.6, 156.675), and between the two R12 via sites at U11 (s10
# R12_SITES), which stay free. U11's legs are F.Cu stubs into the body to a via each (V11),
# then B.Cu east to the junction under U11's east column; U73's are F.Cu stubs into its body
# to a via each (V73), then B.Cu north-west to the junction. From each junction the LED
# branch runs north on B.Cu and rises to F.Cu north of U11.
# RHS_STIM_OUT's three pins (5, 8, 9) sit in the pocket stage 10's ACC_TRIG closes: an F.Cu
# track joins their outer ends there, and the north R12 site takes it to B.Cu.
U11_Y = [_r(154.075 + 0.65 * k) for k in range(10)]        # pins 11 to 20
# Each J3 output drops to B.Cu by U11 and runs south, then east under U11 and U73 on its own
# level (y), then north on its own lane (x) between the driver pairs' east side (U70 to U73,
# pads to x 96.65) and stage 6's BARCODE_BUF on B.Cu at x 101: 0.9 mm apart, N-13's 0.6 mm
# between them. The west of the pairs is the LED side's (the optocouplers' resistors and
# cathode bundles), with no room for four panel nets.
# (net, pin, side of U11 it leaves, via x, its run south at x, its level east, its lane north)
TPC_PLAN = [("PD1_COMP_TPC", 18, "e", 82.9, 82.9, 161.6, 97.5),
            ("ACC_TRIG_TPC", 16, "e", 82.9, 81.6, 162.4, 98.4),
            ("RHS_STIM_OUT_TPC", 15, "w", 78.4, 78.4, 163.2, 99.3),
            ("PD2_COMP_TPC", 17, "w", 77.3, 77.3, 164.0, 100.2)]
TPC_TOP = 102.0                       # where each lane ends, for the engine
V11A, V11B = (84.0, 156.05), (85.6, 154.775)               # PD1, PD2's U11 vias
V73A, V73B = (91.37, 158.625), (92.2, 157.975)              # PD1, PD2's U73 vias
J1, J2 = (87.3, 156.05), (87.6, 155.55)                     # the junctions (B.Cu)
N1V, N2V = (84.6, 153.45), (85.6, 152.75)                   # the LED branches' rise to F.Cu
S1 = (88.25, 154.9)                   # s10 R12_SITES[1]: RHS_STIM_OUT's way to B.Cu


def u11_copper():
    y = U11_Y
    out = []
    # the J3 outputs (TPC_PLAN)
    for net, pin, side, vx, sx, level, lane in TPC_PLAN:
        yy = y[pin - 11]
        if side == "w":
            out += [_t(net, (STUB_A, yy), (vx, yy)), _v(net, vx, yy)]
        else:
            out += [_t(net, (81.75, yy), (vx, yy)), _v(net, vx, yy)]
        out.append(_t(net, (vx, yy), (sx, yy), (sx, level), (lane, level), (lane, TPC_TOP),
                      layer=B))
    # K-33: PD1_COMP_BUF and PD2_COMP_BUF
    p1, p2 = "PD1_COMP_BUF", "PD2_COMP_BUF"
    out += [_t(p1, (81.75, y[3]), V11A), _v(p1, *V11A),
            _t(p1, V11A, J1, layer=B),
            _t(p1, (90.75, 158.625), V73A), _v(p1, *V73A),
            _t(p1, V73A, (V73A[0] - (V73A[1] - J1[1]), J1[1]), J1, layer=B),
            _t(p1, J1, (J1[0] - 0.5, J1[1] - 0.5), (N1V[0], J1[1] - 0.5), N1V, layer=B),
            _v(p1, *N1V), _t(p1, N1V, (EXIT_X, N1V[1]))]
    out += [_t(p2, (81.75, y[2]), (85.0, y[2]), V11B), _v(p2, *V11B),
            _t(p2, V11B, (86.0, 155.15), (87.2, 155.15), J2, layer=B),
            _t(p2, (90.75, 157.975), V73B), _v(p2, *V73B),
            _t(p2, V73B, (V73B[0] - (V73B[1] - J2[1]), J2[1]), J2, layer=B),
            _t(p2, J2, (J2[0], N2V[1]), N2V, layer=B), _v(p2, *N2V),
            _t(p2, N2V, (EXIT_X, N2V[1]))]
    # RHS_STIM_OUT_BUF: pins 11 and 12 joined along their outer ends, out west
    out.append(_t("RHS_STIM_OUT_BUF", (STUB_A, y[0]), (STUB_A, y[1])))
    out.append(_t("RHS_STIM_OUT_BUF", (STUB_A, 154.4), (79.6, 154.4)))
    # RHS_STIM_OUT: pins 9, 8 and 5 joined in the pocket, to B.Cu at S1, and north
    rhs = "RHS_STIM_OUT"
    out += [_t(rhs, (87.55, 154.725), (88.25, 154.725), (88.25, 157.325), (87.55, 157.325)),
            _t(rhs, (87.55, 155.375), (88.25, 155.375)), _v(rhs, *S1),
            _t(rhs, S1, (S1[0], 152.0), layer=B)]
    return out


U11_EXITS = {**{n: (lane, TPC_TOP) for n, *_, lane in TPC_PLAN},
             "PD1_COMP_BUF": (EXIT_X, N1V[1]), "PD2_COMP_BUF": (EXIT_X, N2V[1]),
             "RHS_STIM_OUT_BUF": (79.6, 154.4), "RHS_STIM_OUT": (S1[0], 152.0)}


# ---- the optocouplers' pin 6 ------------------------------------------------------------------
# On U56 to U59 and U61, pin 6 (an LED cathode) has another channel's LED resistor directly in
# front of its outer end (R124, R132, R140, R148, R164: pads x 74.28 to 75.22, their gap
# 0.84 mm wide at y pin - 0.595), and the anode of pin 7 must pass south of it to its own
# resistor. So pin 6 leaves its outer end, turns north into that gap, runs east between the
# resistor's pads and drops to B.Cu by a via of its own beyond them.
PIN6 = {"U56": "EVT_D2_BUF", "U57": "EVT_D6_BUF", "U58": "EVT_D10_BUF",
        "U59": "EVT_D14_BUF", "U61": "PD1_COMP_BUF"}
PIN6_Y = {"U56": 107.095, "U57": 119.095, "U58": 131.095, "U59": 143.095, "U61": 155.095}
# Each pin-6 via stands east of its resistor: at x 77.0 beside the U8 and U9 pairs, against
# the pairs' west via wall, where CANYON_KEEPS leave the canyon's middle free of vias (task
# R12 fix round 1); U61's at 75.95, as before (no keep there).
PIN6_VIA_X = {"U56": 77.0, "U57": 77.0, "U58": 77.0, "U59": 77.0, "U61": 75.95}


# U61.8 (PD2_COMP_BUF) has R166.2 in front of it and shares the only gap south of it (between
# R166 and R164) with U61.7's anode: it leaves north off its pad's outer half, in front of
# R166, and drops to B.Cu at once (0.6 mm off R166.2, 1.0 mm off U59.1), leaving the gap and
# the pocket between the pads' ends and R166/R164 to U61.7 and the way north of R166.2 to U61.5.
PIN8_NORTH = {"U61": ("PD2_COMP_BUF", ((72.9, 152.555), (72.9, 151.0)))}


def pin6_copper():
    out = []
    for ref, (net, pts) in PIN8_NORTH.items():
        out += [_t(net, *pts), _v(net, *pts[-1])]
    for ref, net in PIN6.items():
        y = PIN6_Y[ref]
        g = _r(y - 0.595)
        out += [_t(net, (73.35, y), (73.95, y), (73.95, g), (PIN6_VIA_X[ref], g)),
                _v(net, PIN6_VIA_X[ref], g)]
    return out


def fixed() -> list[dict]:
    out = []
    for p in pairs():
        out += p.copper
    return out + u11_copper() + pin6_copper() + out_fan()[0] + buffer_fans()[0]


def zones() -> list[dict]:
    return []


# ---- the nets ---------------------------------------------------------------------------------
# Every net with two or more pads that no earlier stage completes, but the rails, the grounds
# and the fan pair (R13's): the controller's ruling on scope (2026-11-29).
R13_NETS = frozenset(["+12V", "-12V", "+5V", "+3V3", "AGND", "DGND", "INTAN_GND", "NI_GND",
                      "NI_5V", "ISO_P12", "ISO_N12", "ISO_5V", "FAN_12V", "FAN_RTN"])
# J3's In2.Cu escape field: In2.Cu for J3's escapes only here. It is stage 2's hole in the
# +5V plane (s02_planes.J3_FIELD, task R12 fix round 1), as rectangles: the pin field (north
# rows to the fourth's escapes) and, east of x 104.5, the escapes' via rows between the series
# resistors. Under the hole no plane is left between the escapes to sliver; outside it the
# escapes keep to the outer layers.
J3_AREAS = ((84.5, 3.9, 130.3, 12.6), (104.5, 12.6, 130.3, 17.6))
# The +5V band north of the hole (y 0 to 3.9, 3.4 mm of fill): one of the two links between
# +5V's north-east and the rest (s02_planes.J3_FIELD). No via of this stage stands in it.
NORTH_BAND = (84.0, 0.0, 131.0, 4.0)
# The inputs' In2.Cu crossing (the controller's ruling, task R12): U8's and U9's inputs may
# cross the field between the input buffers and the driver pairs, where the buffers' outputs
# to J7 run and J7's row stands, on In2.Cu (the DGND region's +5V/+3V3 pours, S-7), here only
INPUTS_IN2_AREA = (92.0, 38.0, 118.0, 104.0)
IN2_INPUTS = frozenset(f"EVT_D{k}_CLAMP" for k in range(16))
# In2.Cu dearer than either outer layer (6, against B.Cu's 3; it was 2.5, under B.Cu, until
# task R12 fix round 1): an input that takes the crossing takes it only where the outer
# layers have no way, in short hops under the stage-6/7 rows and J7's row, not as a highway
# along the field, where runs side by side left slivers of +5V on necks of 0.3 to 1.9 mm
IN2_COST = 6.0


def exits():
    """{net: [(x, y)]}: where each piece of this stage's fixed copper ends for the engine."""
    out = {}
    for p in pairs():
        for n, pts in p.exits.items():
            out.setdefault(n, []).extend(pts)
    for n, pt in U11_EXITS.items():
        out.setdefault(n, []).append(pt)
    for ref, net in PIN6.items():
        out.setdefault(net, []).append((PIN6_VIA_X[ref], _r(PIN6_Y[ref] - 0.595)))
    for ref, (net, pts) in PIN8_NORTH.items():
        out.setdefault(net, []).append(pts[-1])
    for n, pts in out_fan()[1].items():
        out.setdefault(n, []).extend(pts)
    for n, pts in buffer_fans()[1].items():
        out.setdefault(n, []).extend(pts)
    return out


def r13_sites():
    """R13's ways for the rail pins this stage's copper surrounds, held free (test):
    {pad: (net, F.Cu stub, via)}."""
    out = {}
    for p in pairs():
        out.update(p.r13_sites())
    # later pads this stage's copper walled in development (the escape probe), held from
    # the start (R13_WAYS): clamp diodes' rail pins by J3, each via tucked between the
    # diode's own pins where it can, an LED resistor's +5V pin and U6's DGND pin 1
    out.update(R13_WAYS)
    out.update(LATE_WAYS)          # held from the last step only (late_relay)
    out.update(CORNER_WAYS)        # found by the corner's negotiation (corner()), last
    out["U11.10"] = ("DGND", [(86.05, 154.075), (85.5, 153.95)], (85.5, 153.95))
    out["U11.19"] = ("DGND", [(80.45, 159.275), (79.75, 159.275)], (79.75, 159.275))
    return out


def complete(touched):
    return sorted(n for n in touched if n not in R13_NETS)


COMPLETE = complete


def nets(board_nets):
    """None for the driver's default loop: route(ctx) lays every net this stage takes
    (remaining(): every net of two or more pads not yet complete, but R13's)."""
    return []


def layers(net):
    return (F, B)


def order(nets):
    return []


# ---- the engine ------------------------------------------------------------------------------
def remaining(ctx) -> list[str]:
    """The nets this stage routes: two or more pads, complete in no earlier stage, not R13's."""
    done = set()
    for r in ctx.earlier:
        done |= set(r.complete_nets())
    count = {}
    for p in ctx.grid.pads:
        if p.net:
            count[p.net] = count.get(p.net, 0) + 1
    return sorted(n for n, k in count.items() if k >= 2 and n not in done and n not in R13_NETS
                  and not n.startswith("unconnected-"))


def _in_poly_pt(x, y, poly):
    from hardware.gen.route.stage import _in_poly
    return _in_poly(x, y, poly)


def _seg_areas(path):
    """Areas along a routed path's copper (its cells' runs and vias), as sources."""
    from hardware.gen.route.search import rect_area
    out = []
    for t in path.tracks():
        for a, b in zip(t["pts"], t["pts"][1:]):
            if a[0] == b[0] or a[1] == b[1]:
                out.append(rect_area(min(a[0], b[0]) - 0.03, min(a[1], b[1]) - 0.03,
                                     max(a[0], b[0]) + 0.03, max(a[1], b[1]) + 0.03,
                                     (t["layer"],)))
                continue
            # a diagonal run: its cells, not its bounding box (which holds cells off the
            # copper, where a later leg would start from nothing)
            n = max(1, int(round(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / 0.05)))
            for k in range(n + 1):
                x = a[0] + (b[0] - a[0]) * k / n
                y = a[1] + (b[1] - a[1]) * k / n
                out.append(rect_area(x - 0.03, y - 0.03, x + 0.03, y + 0.03, (t["layer"],)))
    for v in path.vias():
        x, y = v["at"]
        out.append(rect_area(x - 0.05, y - 0.05, x + 0.05, y + 0.05, (F, B)))
    return out


def early_pieces(ctx, net) -> list:
    """The earlier stages' copper of `net` in its pieces (joined as islands() joins them,
    pads included): [[point, ...], ...], each piece's track points and via centres."""
    from hardware.gen.route.stage import RouteResult
    sub = types.SimpleNamespace(earlier=[], result=RouteResult(stage=0, name="early"),
                                grid=ctx.grid)
    for r in ctx.earlier:
        d = r.as_dict()
        for t in d["tracks"] + [x["track"] for x in d["fixed"] if "track" in x]:
            if t["net"] == net:
                sub.result.add_track(t["net"], t["layer"], t["width"], t["pts"])
        for v in d["vias"] + [x["via"] for x in d["fixed"] if "via" in x]:
            if v["net"] == net:
                sub.result.add_via(v["net"], v["at"], v["size"], v["drill"])
    if not sub.result.tracks and not sub.result.vias:
        return []
    return [pts for pts in _pieces(sub, net) if pts]


def _groups(ctx, net) -> list:
    """The pieces of `net`'s copper (this stage's and every earlier stage's) and pads as
    KiCad's connectivity joins them: an item's anchor (a track's ends, a via's or a pad's
    centre) inside another item of the net on a shared layer, and a part's pads of one
    number as one terminal. [(pad keys, copper points)], one per piece."""
    from hardware.gen.route.stage import _in_poly, _pt_seg
    S, V = [], []
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if t["net"] == net:
                S += [(t["layer"], t["width"] / 2, a, b) for a, b in zip(t["pts"], t["pts"][1:])]
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            if v["net"] == net:
                V.append((v["at"], v["size"] / 2))
    P = sorted((p for p in ctx.grid.pads if p.net == net), key=lambda p: p.key)
    items = [("s", o) for o in S] + [("v", o) for o in V] + [("p", o) for o in P]
    up = list(range(len(items)))

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    def anchors(it):
        k, o = it
        if k == "s":
            return [(o[0], o[2]), (o[0], o[3])]
        return [(None, o[0] if k == "v" else o.at)]

    def meets(a, la, q, b):
        """Does anchor q of item a (on layer la, None for every layer) lie in item b?"""
        kb, o = b
        if kb == "s":
            lays = a[1].layers if a[0] == "p" else (la,) if la else (o[0],)
            return o[0] in lays and _pt_seg(q[0], q[1], *o[2], *o[3])[0] <= o[1] + 1e-6
        if kb == "v":
            return math.hypot(q[0] - o[0][0], q[1] - o[0][1]) <= o[1] + 1e-6
        if a[0] == "s" and la not in o.layers:
            return False
        return _in_poly(q[0], q[1], list(o.polygon))

    for i, a in enumerate(items):
        for la, q in anchors(a):
            for j, b in enumerate(items):
                if i != j and find(i) != find(j) and meets(a, la, q, b):
                    up[find(i)] = find(j)
    first = {}
    for i, it in enumerate(items):
        if it[0] == "p":
            up[find(i)] = find(first.setdefault(it[1].key, i))
    out = {}
    for i, (k, o) in enumerate(items):
        keys, pts = out.setdefault(find(i), ([], []))
        if k == "p":
            if o.key not in keys:
                keys.append(o.key)
        elif k == "s":
            pts += [o[2], o[3]]
        else:
            pts.append(o[0])
    return list(out.values())


def undouble(ctx, say=print) -> int:
    """Drop each piece of the engine's runs that lies along its own net's fixed copper on the
    same layer (both ends on one fixed segment, within half its width, and neither within
    0.5 mm of a fixed track's end, which bridges() closes from the piece): the run's next piece
    then tees off the fixed track, which KiCad and the judge both join, where a doubled
    stretch is a track KiCad reports dangling. Runs are split into single segments first."""
    from hardware.gen.route.stage import _pt_seg
    r = ctx.result
    fx = [(t["net"], t["layer"], t["width"] / 2, a, b) for f in r.fixed if "track" in f
          for t in [f["track"]] for a, b in zip(t["pts"], t["pts"][1:])]
    vias = [(v["net"], v["at"]) for v in r.vias] + [(f["via"]["net"], f["via"]["at"])
                                                   for f in r.fixed if "via" in f]
    # the fixed tracks' ends: a piece near one stays (bridges() closes the end from it)
    fends = [q for f in r.fixed if "track" in f for q in (f["track"]["pts"][0],
                                                          f["track"]["pts"][-1])]
    keep, n = [], 0
    for t in r.tracks:
        for a, b in zip(t["pts"], t["pts"][1:]):
            held = any(net == t["net"] and min(math.dist(at, a), math.dist(at, b)) < 0.35
                       for net, at in vias)
            on = not held and any(net == t["net"] and la == t["layer"] and
                     _pt_seg(a[0], a[1], *c, *d)[0] <= hw + 1e-6 and
                     _pt_seg(b[0], b[1], *c, *d)[0] <= hw + 1e-6 and
                     min(math.dist(q, e) for q in (a, b) for e in fends) > 0.5
                     for net, la, hw, c, d in fx)
            if on:
                n += 1
            else:
                keep.append(dict(t, pts=[list(a), list(b)]))
    r.tracks[:] = keep
    say(f"undouble: {n} pieces along their own fixed copper dropped", flush=True)
    return n


def bridges(ctx, say=print) -> int:
    """Close each end of this stage's fixed copper that the engine's copper meets short of
    it: an exit is taken anywhere within its box (terms()), so a run may end on the fixed
    track a little before its end, which KiCad reports as a dangling end (or, within the
    track's width, KiCad joins but the judge's graph, which joins a track end only to another
    end or a track's middle, does not). A short track from the run's end to the fixed end,
    along the fixed track, on its layer."""
    from hardware.gen.route.stage import _pt_seg
    r = ctx.result
    n = 0
    for f in list(r.fixed):
        t = f.get("track")
        if not t:
            continue
        for e in (t["pts"][0], t["pts"][-1]):
            near = any(u["net"] == t["net"] and u["layer"] == t["layer"] and
                       any(0 < math.dist(q, e) <= 0.4 for q in (u["pts"][0], u["pts"][-1]))
                       and not any(math.dist(q, e) < 1e-6 for q in (u["pts"][0], u["pts"][-1]))
                       for u in r.tracks)
            if _anchored(ctx, t, e) and not near:
                continue
            if any(math.dist(u["pts"][0], e) < 1e-6 or math.dist(u["pts"][-1], e) < 1e-6
                   for u in r.tracks if u["net"] == t["net"] and u["layer"] == t["layer"]):
                continue
            best = None
            for u in r.tracks:
                if u["net"] != t["net"] or u["layer"] != t["layer"]:
                    continue
                for q in (u["pts"][0], u["pts"][-1]):
                    d = math.dist(q, e)
                    on = min(_pt_seg(q[0], q[1], *a, *b)[0]
                             for a, b in zip(t["pts"], t["pts"][1:]))
                    if d <= 0.4 and on <= t["width"] / 2 + 0.06 and (best is None or d < best[0]):
                        best = (d, q)
            if best is not None:
                r.add_track(t["net"], t["layer"], t["width"], [list(best[1]), list(e)])
                n += 1
    say(f"bridges: {n} fixed ends closed", flush=True)
    return n


def _anchored(ctx, t, e) -> bool:
    """Is the end `e` of track `t` inside other copper of its net (KiCad's anchor rule)?"""
    from hardware.gen.route.stage import _in_poly, _pt_seg
    net, layer = t["net"], t["layer"]
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for u in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if u is t or u["net"] != net or u["layer"] != layer:
                continue
            if u["pts"] == t["pts"]:
                continue
            if any(_pt_seg(e[0], e[1], *a, *b)[0] <= u["width"] / 2 + 1e-6
                   for a, b in zip(u["pts"], u["pts"][1:])):
                return True
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            if v["net"] == net and math.dist(v["at"], e) <= v["size"] / 2 + 1e-6:
                return True
    return any(p.net == net and layer in p.layers and _in_poly(e[0], e[1], list(p.polygon))
               for p in ctx.grid.pads)


def islands(ctx, nets) -> dict:
    """{net: [[pad key, ...], ...]} for each of `nets` whose pads lie in more than one piece
    of copper as KiCad joins it (_groups())."""
    out = {}
    for net in sorted(set(nets)):
        parts = [keys for keys, _ in _groups(ctx, net) if keys]
        if len(parts) > 1:
            out[net] = sorted(parts, key=len, reverse=True)
    return out


def _pieces(sub, net) -> list:
    return [pts for _, pts in _groups(sub, net)]


class Joiner:
    """Join each net's terminals (pads, and the ends of fixed or earlier copper) one at a time,
    nearest first, from what is joined so far."""

    def __init__(self, ctx, avoid, via_avoid, log=print):
        from hardware.gen.route.stages.s04_barrier_parts import LINES, IntanLine
        self.ctx, self.g, self.say = ctx, ctx.grid, log
        self.firsts = {}                   # {net: [track or via]}: front()'s legs (rip())
        self.line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=log)
        self.line.add_fences(sorted(LINES))
        self.avoid = list(avoid) + self.line.fences
        self.via_avoid = via_avoid
        self.LINES = LINES
        self.P = {p.key: p for p in ctx.grid.pads}
        self.ex = exits()
        self.exbox = {}                 # an exit's copper box, where not 0.25 mm round it
        self.stats = {}
        self.lanes = lanes(ctx.grid)
        self.in2_ok = set()             # inputs allowed the In2.Cu crossing (in2_group())

    def terms(self, net):
        """[(point, terminal)] of `net`: each fixed piece's end, the earlier copper (one
        piece, clipped to its box), and every pad no fixed or earlier copper ends in."""
        from hardware.gen.route.search import Copper
        out, covered = [], set()
        ends = []
        for f in self.ctx.result.fixed:
            t = f.get("track")
            if t and t["net"] == net:
                ends += [t["pts"][0], t["pts"][-1]]
        for t in self.ctx.result.tracks:
            if t["net"] == net:
                ends += [t["pts"][0], t["pts"][-1]]
        early, pieces = [], early_pieces(self.ctx, net)
        for piece in pieces:
            early += piece
        for p in sorted((p for p in self.g.pads if p.net == net), key=lambda p: p.key):
            x0, y0, x1, y1 = p.bbox
            if any(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in ends + early):
                covered.add(p.key)
        for (x, y) in self.ex.get(net, []):
            box = self.exbox.get((net, (x, y)), (x - 0.25, y - 0.25, x + 0.25, y + 0.25))
            out.append(((x, y), Copper(net, layers=self.exit_layers(net, (x, y)), clip=box)))
        for piece in pieces:                     # each piece of earlier copper its own term
            xs = [q[0] for q in piece]
            ys = [q[1] for q in piece]
            box = (min(xs) - 0.3, min(ys) - 0.3, max(xs) + 0.3, max(ys) + 0.3)
            out.append((((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), Copper(net, clip=box)))
        for p in sorted((p for p in self.g.pads if p.net == net), key=lambda p: p.key):
            if p.key in covered:
                continue
            t = self.line.term(p.key, ("F.Cu", "B.Cu")) if p.ref in self.LINES else p
            out.append((tuple(p.at), t))
        return out

    def snapshot(self):
        r = self.ctx.result
        return (len(self.g.objs), set(self.g._added), len(r.tracks), len(r.vias), list(r.nets),
                {k: list(v) for k, v in self.ctx.failed.items()}, dict(self.stats))

    def restore(self, snap):
        n, added, nt, nv, nets, failed, stats = snap
        r = self.ctx.result
        del self.g.objs[n:]
        self.g._added = set(added)
        self.g._arr = None
        del r.tracks[nt:]
        del r.vias[nv:]
        r.nets[:] = nets
        self.ctx.failed.clear()
        self.ctx.failed.update({k: list(v) for k, v in failed.items()})
        self.stats = dict(stats)

    def group(self, nets, opts, tries=8, nested=False):
        """Join `nets` in order; if any fails, undo them and try again with the failures
        first (then other permutations), at most `tries` orders, keeping the first that joins
        all, else the order that failed fewest. A failure that failed first too goes last
        instead (its way is then not one an empty board shows the search). An item
        "front:NET:PAD" is a cathode's first leg (front)."""
        import itertools
        snap = self.snapshot()
        ex0 = {k: list(v) for k, v in self.ex.items()}
        best = None
        order, tried, firsts = list(nets), set(), set()
        for k in range(tries):
            if tuple(order) in tried:                 # then the permutations not yet tried
                order = next((list(o) for o in itertools.permutations(nets)
                              if o not in tried), None)
                if order is None:
                    break
            tried.add(tuple(order))
            if k:
                self.restore(snap)
                self.ex = {n: list(v) for n, v in ex0.items()}
                self.say(f"  retry {k}: {list(order)}", flush=True)
            bad = [n for n in order if not self.item(n, opts)]
            if not bad:
                return []
            if best is None or len(bad) < len(best[1]):
                best = (list(order), bad)
            last = list(order)
            if nested:
                # a nested bundle (a pair's inputs: each run passes outside those before
                # it): the first failure trades places with the run before it, so that
                # the nesting holds but for that pair of runs
                k = order.index(bad[0])
                order = list(order)
                if k:
                    order[k - 1], order[k] = order[k], order[k - 1]
                else:
                    order = order[1:] + order[:1]
                continue
            if order[0] in bad:
                firsts.add(order[0])
            head = [n for n in bad if n not in firsts]          # the failures first
            tail = [n for n in bad if n in firsts]              # but those that failed first
            order = head + [n for n in order if n not in bad] + tail
        if best[0] == last:                      # the board holds the best order already
            return best[1]
        self.restore(snap)
        self.ex = {n: list(v) for n, v in ex0.items()}
        for n in best[0]:
            self.item(n, opts)
        return best[1]

    def front(self, net, key):
        """An optocoupler cathode's first leg: from its pad's outer end on F.Cu to a via of
        its own within FRONT_MM, where the long leg from its driver pair takes it on."""
        from hardware.gen.route.search import ViaSite, route_connection
        from hardware.gen.route.search import rect_area
        avoid = self.avoid + [a for n, a in self.lanes if n != net]
        p = self.P[key]
        # the via stands clear of the optocoupler's own pad column, where the long leg
        # can leave it: east of x 75 on the NI line, north of y 161 on the Intan line
        if p.ref in ("U64", "U65"):
            near = [rect_area(p.at[0] - 20, 161.0, p.at[0] + 20, 170.0, (F, B))]
        else:
            near = [rect_area(60.0, p.at[1] - 20, 75.0, p.at[1] + 20, (F, B))]
        path = None
        for va in (self.via_avoid + near, self.via_avoid):   # clear of the column, else any
            path = route_connection(self.g, net, [self.line.term(key)], [ViaSite()], (F,),
                                    allow_via=False, max_cost=FRONT_MM, avoid=avoid,
                                    via_avoid=va, max_pops=MAX_POPS)
            if path is not None:
                break
        if path is None:
            self.ctx.failed.setdefault(net, []).append(f"front {key}")
            self.say(f"  front {key} {net}: FAILED", flush=True)
            return False
        n0, v0 = len(self.ctx.result.tracks), len(self.ctx.result.vias)
        self.ctx.result.add_path(path)
        self.firsts.setdefault(net, []).extend(
            [dict(t) for t in self.ctx.result.tracks[n0:]]
            + [dict(v) for v in self.ctx.result.vias[v0:]])
        self.g.add_copper(self.ctx.result)
        end = path.cells[-1]
        self.ex.setdefault(net, []).append((_r(end[1]), _r(end[2])))
        self.say(f"  front {key} {net}: ok", flush=True)
        return True

    def j3_front(self, net, key):
        """A U11 J3 output's end at J3: from its J3 pin to a via of its own within
        J3_FRONT_MM (In2.Cu allowed in J3's area), laid with J3's other escapes, while the
        pin field is open; the run from U11's lanes joins it there later."""
        from hardware.gen.route.search import ViaSite, route_connection
        avoid = self.avoid + [a for n, a in self.lanes if n != net] + inner_avoid() + [
            tpc_keep()]
        path = route_connection(self.g, net, [self.P[key]], [ViaSite()], (F, B, I2),
                                max_cost=J3_FRONT_MM, avoid=avoid, via_avoid=self.via_avoid,
                                layer_cost={I2: 1.0, F: 1.5, B: 1.5}, max_pops=MAX_POPS)
        if path is None:
            self.ctx.failed.setdefault(net, []).append(f"front {key}")
            self.say(f"  front {key} {net}: FAILED", flush=True)
            return False
        n0, v0 = len(self.ctx.result.tracks), len(self.ctx.result.vias)
        self.ctx.result.add_path(path)
        self.firsts.setdefault(net, []).extend(            # kept by rip() (LATE_RELAY)
            [dict(t) for t in self.ctx.result.tracks[n0:]]
            + [dict(v) for v in self.ctx.result.vias[v0:]])
        self.g.add_copper(self.ctx.result)
        end = path.cells[-1]
        self.ex.setdefault(net, []).append((_r(end[1]), _r(end[2])))
        self.say(f"  front {key} {net}: ok", flush=True)
        return True

    def item(self, it, opts):
        if it.startswith("jfront:"):
            _, net, key = it.split(":")
            return self.j3_front(net, key)
        if it.startswith("front:"):
            _, net, key = it.split(":")
            return self.front(net, key)
        if it.startswith("local:"):
            _, net = it.split(":")
            return self.local(net)
        if it in IN2_INPUTS and it in self.in2_ok:
            # the In2.Cu crossing, for a driver pair's inputs that need it (in2_group())
            return self.join(it, **options(it, in2=True))
        return self.join(it, **opts(it))

    def in2_group(self, grp, opts, tries):
        """A driver pair's inputs (U8's or U9's) with the In2.Cu crossing only if they need
        it (the controller's ruling, task R12 fix round 1): the group is joined on the outer
        layers first, in its own order; if an input fails there, the group is taken up
        and joined again with the crossing allowed to all of its inputs. (Allowed one input
        at a time, as each failed, the inputs that took it closed the next ones' way to their
        fans: U9's EVT_D11, D10 and D9 failed with it too.) Returns the inputs that failed."""
        snap = self.snapshot()
        ex0 = {k: list(v) for k, v in self.ex.items()}
        bad = []
        for n in grp:                       # in its own order, to the first failure
            if not self.item(n, opts):
                bad.append(n)
                break
        if not bad:
            self.say(f"  {grp[0]}..: the outer layers serve all {len(grp)}", flush=True)
            return []
        self.say(f"  {grp[0]}..: {bad} fail on the outer layers; the group with the In2.Cu "
                 f"crossing", flush=True)
        self.restore(snap)
        self.ex = ex0
        self.in2_ok |= set(grp)
        return self.group(grp, opts, tries=tries,
                          nested=True)

    def local(self, net):
        """An input's clamp end: its series resistor, clamp diode and input-buffer pin joined
        first, while the field round J3 is open; the rest of the net joins it later from the
        buffer pin (an exit there)."""
        keys = [p.key for p in self.g.pads if p.net == net and p.ref[0] in "RDU"
                and p.at[1] < 45.0]
        fan = net in fan_nets()
        if fan:
            # the buffer pin carries its fan (fixed copper), so it is no pad term: the clamp
            # end joins the fan's copper on the pin instead
            u = [p for p in self.g.pads if p.key in keys and p.ref.startswith("U")][0]
            at = (_r(u.at[0]), _r(u.at[1]))
            self.ex.setdefault(net, []).append(at)
            self.exbox[(net, at)] = tuple(v + d for v, d in zip(u.bbox, (-0.3, -0.3, 0.3, 0.3)))
        # a clamp end may leave its fan anywhere along it (a tee, which the input's run
        # later continues from the fan's far end): no own_fixed() keep here
        ok = self.join(net, only=keys, prefer=HV, max_pops=3_000_000, own=False)
        if fan:
            self.ex[net].remove(at)
        if ok and not fan:
            # the rest of the net may join this end anywhere along it: an input-buffer pin
            # leaves only through its lane, which this end already takes
            pads = [p for p in self.g.pads if p.key in keys]
            box = (min(p.bbox[0] for p in pads) - 0.5, min(p.bbox[1] for p in pads) - 0.5,
                   max(p.bbox[2] for p in pads) + 0.5, max(p.bbox[3] for p in pads) + 0.5)
            u = [p for p in pads if p.ref.startswith("U")]
            for p in u:
                self.ex.setdefault(net, []).append((_r(p.at[0]), _r(p.at[1])))
                self.exbox[(net, (_r(p.at[0]), _r(p.at[1])))] = box
        return ok

    own_on = False                     # own_fixed() in force (route(): the last pass)

    def deep_snapshot(self):
        """The whole state, for an undo across rip(): copies, not lengths."""
        r, g = self.ctx.result, self.g
        return (list(g.objs), set(g._added), [dict(t) for t in r.tracks],
                [dict(v) for v in r.vias], list(r.nets),
                {k: list(v) for k, v in self.ctx.failed.items()}, dict(self.stats),
                {k: list(v) for k, v in self.firsts.items()},
                {k: list(v) for k, v in self.ex.items()}, list(self.avoid), list(self.via_avoid))

    def deep_restore(self, snap):
        objs, added, tracks, vias, nets, failed, stats, firsts, ex, avoid, vavoid = snap
        r, g = self.ctx.result, self.g
        g.objs[:] = objs
        g._added = set(added)
        g._arr = None
        r.tracks[:], r.vias[:], r.nets[:] = tracks, vias, nets
        self.ctx.failed.clear()
        self.ctx.failed.update(failed)
        self.stats, self.firsts, self.ex = stats, firsts, ex
        self.avoid[:], self.via_avoid[:] = avoid, vavoid

    def rip_all(self, net):
        """rip(), its cathode's first legs (front()) too."""
        self.firsts.pop(net, None)
        self.rip(net)

    def rip(self, net):
        """Take up this stage's engine copper of `net` (its fixed copper stays)."""
        from hardware.gen.route.stage import RouteResult
        r, g = self.ctx.result, self.g
        keep = self.firsts.get(net, [])        # its first legs (front()) stay
        r.tracks[:] = [t for t in r.tracks if t["net"] != net or t in keep]
        r.vias[:] = [v for v in r.vias if v["net"] != net or v in keep]
        g.objs[:] = [o for o in g.objs if not (o.netname == net and
                                               o.kind in ("track", "via", "hole"))]
        g._added = {k for k in g._added if k[1] != net}
        g._arr = None
        mine = RouteResult(stage=r.stage, name=r.name)
        mine.fixed = [f for f in r.fixed
                      if (f.get("track") or f.get("via"))["net"] == net]
        mine.tracks = [t for t in r.tracks if t["net"] == net]
        mine.vias = [v for v in r.vias if v["net"] == net]
        g.add_copper(mine)
        for e in self.ctx.earlier:
            d = e.as_dict()
            if any(t["net"] == net for t in d["tracks"]) or any(v["net"] == net
                                                                 for v in d["vias"]):
                g.add_copper(e)
        self.ctx.failed.pop(net, None)

    def own_fixed(self, net):
        """Areas the net's own runs keep out of: its fixed copper but round its exits. The
        engine treats a net's own copper as free, so a run could leave an exit along the
        fixed track it ends, or start part-way along one; it would then double the track,
        move a K-33 junction, or leave the fixed end dangling. [Area]"""
        from hardware.gen.route.stages.s08_analog_front_ends import seg_area
        g = OWN_KEEP + OWN_GAP
        boxes = []
        for e in self.ex.get(net, []):
            x0, y0, x1, y1 = self.exbox.get((net, e), (e[0] - 0.25, e[1] - 0.25,
                                                       e[0] + 0.25, e[1] + 0.25))
            boxes.append((x0 - g, y0 - g, x1 + g, y1 + g))
        out = []
        for f in self.ctx.result.fixed:
            t = f.get("track")
            if not t or t["net"] != net:
                continue
            for a, b in zip(t["pts"], t["pts"][1:]):
                n = max(1, int(math.dist(a, b) / 0.1))
                run = []
                for k in range(n + 1):
                    q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                    if not any(b[0] <= q[0] <= b[2] and b[1] <= q[1] <= b[3] for b in boxes):
                        run.append(q)
                        continue
                    if len(run) > 1:
                        out.append(seg_area(run[0], run[-1], OWN_KEEP, (t["layer"],)))
                    run = []
                if len(run) > 1:
                    out.append(seg_area(run[0], run[-1], OWN_KEEP, (t["layer"],)))
        return out

    def exit_layers(self, net, at):
        """The layers an exit at `at` is taken on: every layer, but where this stage's fixed
        copper ends there in a via, the layers its fixed tracks do not arrive on (so that the
        via is used on two layers, not left joined on one)."""
        fx = self.ctx.result.fixed
        if not any("via" in f and f["via"]["net"] == net and
                   math.dist(f["via"]["at"], at) < 1e-6 for f in fx):
            return (F, B, I1, I2)
        came = {f["track"]["layer"] for f in fx if "track" in f and f["track"]["net"] == net
                and any(math.dist(q, at) < 1e-6 for q in (f["track"]["pts"][0],
                                                          f["track"]["pts"][-1]))}
        return tuple(la for la in (F, B, I2) if la not in came) or (F, B, I2)

    def _on_copper(self, net, layer, x, y):
        """Does (x, y) on `layer` lie on copper of `net` (a track, a via or a pad)?"""
        from hardware.gen.route.stage import _in_poly, _pt_seg
        for r in list(self.ctx.earlier) + [self.ctx.result]:
            d = r.as_dict()
            for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
                if t["net"] == net and t["layer"] == layer and any(
                        _pt_seg(x, y, *a, *b)[0] <= t["width"] / 2 + 0.03
                        for a, b in zip(t["pts"], t["pts"][1:])):
                    return True
            for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
                if v["net"] == net and math.hypot(x - v["at"][0], y - v["at"][1]) <= v["size"] / 2:
                    return True
        return any(p.net == net and layer in p.layers and _in_poly(x, y, list(p.polygon))
                   for p in self.g.pads)

    def _twin(self, term, joined):
        """Is `term` a pad whose part has another pad of its number (J4's two pin-1 pads),
        which KiCad counts as one terminal, and does this stage's copper of its net cross
        it?"""
        key = getattr(term, "key", None)
        if key is None or not hasattr(term, "polygon"):
            return False
        if sum(1 for p in self.g.pads if p.key == key) < 2:
            return False
        from hardware.gen.route.stage import _poly_dist
        poly = list(term.polygon)
        return any(t["net"] == term.net and t["layer"] in term.layers and any(
            _poly_dist(x, y, poly) <= t["width"] / 2 or _in_poly_pt(x, y, poly)
            for a, b in zip(t["pts"], t["pts"][1:])
            for x, y in [(a[0] + (b[0] - a[0]) * k / 20, a[1] + (b[1] - a[1]) * k / 20)
                         for k in range(21)]) for t in self.ctx.result.tracks)

    def _crossed(self, net, term):
        """True if `term` is a pad of `net` that this stage's copper of the net already joins
        as KiCad does (a run passing over a second pad of the same net, as J4's two pin-1
        pads): the pad's centre on a track, or a track's end inside the pad."""
        from hardware.gen.route.stage import _in_poly, _pt_seg
        if not hasattr(term, "num") or not hasattr(term, "polygon"):
            return False
        poly = list(term.polygon)
        for t in self.ctx.result.tracks:
            if t["net"] != net or t["layer"] not in term.layers:
                continue
            if any(_in_poly(q[0], q[1], poly) for q in (t["pts"][0], t["pts"][-1])):
                return True
            if any(_pt_seg(term.at[0], term.at[1], *a, *b)[0] <= t["width"] / 2
                   for a, b in zip(t["pts"], t["pts"][1:])):
                return True
        return False

    def join(self, net, lays=(F, B), first=None, only=None, own=True, **kw):
        from hardware.gen.route.search import rect_area, route_connection
        t0 = time.time()
        terms = self.terms(net)
        if only is not None:                     # only these pads (local)
            P = {p.key: tuple(p.at) for p in self.g.pads if p.net == net}
            want = {P[k] for k in only}
            terms = [t for t in terms if t[0] in want]
        if len(terms) < 2:
            return True
        if first is not None:
            terms.sort(key=lambda q: math.dist(q[0], first))
        joined, left = [terms[0]], terms[1:]
        sources = [terms[0][1]]
        ok, vias, mm = True, 0, 0.0
        kw.setdefault("avoid", [])
        kw["avoid"] = list(kw["avoid"]) + self.avoid + [a for n, a in self.lanes if n != net]
        for nets_, box, early in shared_keeps():
            if net not in nets_ and (early or not net.endswith(("_BUF", "_LEDA"))):
                kw["avoid"].append(rect_area(*box, (F,)))
        if own and (net in OWN_EARLY or (self.own_on and net in OWN_NETS)):
            kw["avoid"] += self.own_fixed(net)
        kw.setdefault("via_avoid", self.via_avoid)
        kw.setdefault("max_pops", MAX_POPS)
        missed = []
        while left:
            left.sort(key=lambda q: min(math.dist(q[0], j[0]) for j in joined))
            goal = left.pop(0)
            if self._crossed(net, goal[1]) or self._twin(goal[1], joined):
                joined.append(goal)                    # a run already joins this pad
                continue
            path = route_connection(self.g, net, sources, [goal[1]], tuple(lays), **kw)
            if path is None:
                missed.append(goal)
                continue
            self.ctx.result.add_path(path)
            self.g.add_copper(self.ctx.result)
            sources += [goal[1]] + _seg_areas(path)
            joined.append(goal)
            vias += len(path.vias())
            mm += sum(math.dist(a, b) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:]))
        for goal in missed:                            # a later run may cross the pad
            if not (self._crossed(net, goal[1]) or self._twin(goal[1], joined)):
                self.ctx.failed.setdefault(net, []).append(f"{goal[0]}")
                ok = False
        self.stats[net] = (round(mm, 1), vias)
        self.say(f"  {net}: {'ok' if ok else 'FAILED'} {mm:.1f} mm {vias}v "
                 f"{time.time() - t0:.1f}s" + ("" if ok else f" {self.ctx.failed.get(net)}"
                                               f" from {[j[0] for j in joined]}"), flush=True)
        return ok


JOIN_XS = 97.05     # Pair.join_inputs: each input's stub from its U_b pad's outer end
JOIN_LANE_X = {"U8": 101.6, "U9": 107.0}   # and its lane east to here (row 8's)
# Side-by-side lanes are 0.6 mm apart: a lane is 0.4 mm wide and its track may lie anywhere
# in it, so that two tracks in neighbouring lanes are 0.2 mm or more apart
LANE_PITCH = 0.6


def join_lane_x(r, part):
    """Where an input's approach lane at U8 or U9 turns north, to JOIN_LANE_TOP, south of
    J7: row 1's (the northmost) the westmost, 0.6 mm apart, so that the eight lanes nest
    and the eight runs come down beside each other in row order; U9's east of U8's."""
    return _r(JOIN_LANE_X[part] - LANE_PITCH * (8 - r))


JOIN_LANE_TOP = 104.0
# Lanes side by side end 0.45 mm apart along their length too (the eastmost the southmost,
# at the pairs and at the fans), so that runs leaving or reaching them at 45 degrees from the
# north-east keep 0.64 mm apart
LANE_STEP = 0.45


FRONT_MM = 8.0        # a cathode's first leg, from its pad to its via
# Later stages' pads that this stage walled in development (the escape probe): the LED
# resistors' +5V pads in front of the optocouplers, and rail pads round the driver pairs.
PROTECT = ["C154.2", "D10.2", "R122.1", "R132.1", "R138.1", "R140.1", "R148.1",
           "R177.1", "U73.1", "U5.1", "U5.10", "R164.1", "R166.1",
           # +5V pads south-west of U11 that RWD_DLVR's run walled once stage 6's re-plan
           # (task R12c) gave it a way: its via beside U11.20 and its diagonal to x 77
           "C28.1", "R158.1", "R160.1", "U11.20",
           # and R179.1 (+5V, north of U65), once STIM_TRIG_INTAN_BUF's via is held out of
           # the strip in front of U65 (NECK_VIA_KEEPS)
           "R179.1",
           # C27.2 (DGND, under U10) and R220.1 (+3V3, south of J7), walled by the inputs to
           # U10 and the outputs to J7 once all of them joined (task R12c)
           "C27.2", "R220.1"]
PROTECT_LATE = ["C33.1", "D43.1", "U14.19", "U14.20", "U15.20", "U74.19", "U74.20"]
R13_WAYS = {"D11.2": ("+5V", [(124.85, 22.75), (124.85, 23.4)], (124.85, 23.4)),
            "D6.2": ("+5V", [(117.5, 24.1), (116.85, 24.1)], (116.85, 24.1)),
            "D7.1": ("DGND", [(119.35, 25.35), (119.35, 25.95)], (119.35, 25.95)),
            "D7.2": ("+5V", [(121.25, 24.1), (120.6, 24.1)], (120.6, 24.1)),
            "D13.2": ("+5V", [(120.1, 29.8), (120.55, 29.35)], (120.55, 29.35)),
            "R124.1": ("+5V", [(75.0, 105.35), (75.45, 104.9)], (75.45, 104.9)),
            "U6.1": ("DGND", [(110.05, 31.1), (110.7, 31.1)], (110.7, 31.1)),
            # U6's +3V3 pin: its stage-10 way, to a site inside the +3V3 pour's strip
            # (y 34 to 40), which RWD_DLVR's run took in development
            # (110.7, 36.25): 0.55 mm clear of EVT_D15_CLAMP's fan track at y 35.3, where
            # (110.5, 35.8) stood 0.2 mm short (task R12's report)
            "U6.20": ("+3V3", [(110.05, 36.25), (110.7, 36.25)], (110.7, 36.25))}
# U11.19 (DGND) leaves west under N-13's U11 exemption (r13_sites), which the engine cannot
# model (it does not know a track's courtyard), so the probe cannot see that way: excused.
PROBE_EXCUSED = frozenset(["U11.19"])
BUFFERS = ("U5", "U6", "U7")
SERIES_R = tuple(f"R{k}" for k in range(5, 24))
BUFFER_MID = {"U5": 34.0, "U6": 34.0, "U7": 34.0}     # between their two pad rows
MAX_POPS = 700_000     # the search's bound per window (a failure costs about 10 s)
LANE = 0.95            # each LED-side pad's approach, from its outer end outward


def lanes(grid):
    """[(net, Area)]: in front of every optocoupler LED-side pad (pins 1 to 8 of U56 to
    U61 and U64; U65's LED-side pins), a lane LANE mm long and 0.6 mm wide on F.Cu that only
    that pad's net may enter, so that no track passes across a pad's outer end on its way
    to another (B-13: every pad leaves from its outer end)."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    out = []
    for p in grid.pads:
        if p.ref not in LINES or not p.smd or not p.net or p.ref in ("U62", "U63", "U2", "C162"):
            continue
        axis, line = LINES[p.ref]
        x0, y0, x1, y1 = p.bbox
        if axis == "x":                      # NI line: pads east (LED side) or west of x = 70
            if p.at[0] < line:
                continue
            out.append((p.net, rect_area(x1, p.at[1] - 0.3, x1 + LANE, p.at[1] + 0.3, (F,))))
        else:                                # Intan line: the LED side is north of y = 165
            if p.at[1] > line:
                continue
            out.append((p.net, rect_area(p.at[0] - 0.3, y0 - LANE, p.at[0] + 0.3, y0, (F,))))
    # each input's run up its own column to its buffer fan (buffer_fans)
    out += [(n, rect_area(*box, (F,))) for n, box in fan_lanes()]
    # each joined input's end at U8 and U9 (Pair.join_inputs), approached from the east
    for p in pairs():
        out += [(n, rect_area(*box, (F,))) for n, box in p.join_lanes]
    # the input buffers' pins (U5 to U7, TSSOP-20 on a 0.65 mm pitch): every signal pin's
    # approach from its outer end, so that no track crosses in front of a neighbour
    for p in grid.pads:
        if p.ref in BUFFERS and p.smd and p.net and p.net not in R13_NETS:
            x0, y0, x1, y1 = p.bbox
            if p.at[1] < BUFFER_MID[p.ref]:
                out.append((p.net, rect_area(p.at[0] - 0.2, y0 - LANE, p.at[0] + 0.2, y0, (F,))))
            else:
                out.append((p.net, rect_area(p.at[0] - 0.2, y1, p.at[0] + 0.2, y1 + LANE, (F,))))
    # the series resistors by J3 (R5 to R23): pad 1 (J3's side) approached from the north,
    # pad 2 (the clamp's) left to the south, so that J3's escapes do not wall the clamps off
    for p in grid.pads:
        if p.ref in SERIES_R and p.smd:
            x0, y0, x1, y1 = p.bbox
            if p.num == "1":
                out.append((p.net, rect_area(p.at[0] - 0.3, y0 - LANE, p.at[0] + 0.3, y0, (F,))))
            else:
                out.append((p.net, rect_area(p.at[0] - 0.3, y1, p.at[0] + 0.3, y1 + LANE, (F,))))
    return out


def _seg_d(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    ll = vx * vx + vy * vy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / ll))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def _inside(x, y, poly):
    inside = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


# The keeps' radii (task R12 fix round 1): a way's copper is held 0.2 mm clear, edge to edge,
# of every other net's (test_stage_11_r13_sites_stay_free, test_stage_11_fan_way_stays_free).
# An avoid area holds a track's centre out (and a via's, on its layers); via_avoid holds a
# via's centre. So round a way's piece of half-width h: tracks (half-width 0.1, 0.125 for
# INTAN_AO*) at h + 0.2 + 0.1, vias (radius 0.3) at h + 0.2 + 0.3, each with KEEP_MARGIN for
# the grid. (Until this round every site was held at 0.55 mm, and ten were not clear.)
CLEAR, KEEP_MARGIN = 0.2, 0.0
TRACK_H, VIA_R = 0.1, 0.3


def _way_keeps(w, pts, via, layers=(F,)):
    """(avoid, via_avoid) round a way: its stub `pts` (width w, on `layers`) and its via."""
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    h, m = w / 2, KEEP_MARGIN
    avoid = [seg_area(a, b, h + CLEAR + TRACK_H + m, layers) for a, b in zip(pts, pts[1:])]
    vavoid = [seg_area(a, b, h + CLEAR + VIA_R + m, (F, B)) for a, b in zip(pts, pts[1:])]
    if via is not None:
        avoid.append(seg_area(via, via, VIA_R + CLEAR + TRACK_H + m, (F, B, I2)))
        vavoid.append(seg_area(via, via, VIA_R + CLEAR + VIA_R + m, (F, B)))
    return avoid, vavoid


def keep_areas():
    """Areas no copper of this stage's engine enters: stage 10's reserved ways (PROTECT_WAYS)
    and sites (site_keep), R13's ways at this stage's driver pairs and U11 (r13_sites), and
    FAN_RTN's way into NT2.1 (FAN_WAY)."""
    from hardware.gen.route.stages import s10_comparators as s10
    out = list(s10.site_keep())
    ways = dict(s10.PROTECT_WAYS)
    ways.update({k: (n, 0.2, pts, via) for k, (n, pts, via) in r13_sites().items()
                 if k not in LATE_WAYS and k not in CORNER_WAYS})
    for net, w, pts, via in ways.values():
        out += _way_keeps(w, pts, via)[0]
    for layer, pts, via in fan_way():
        out += _way_keeps(FAN_W, pts, via, (layer,))[0]
    for layer, pts, via, w in fan_hop():
        out += _way_keeps(w, pts, via, (layer,))[0]
    # P-6: no other net's copper under U3 or U4 (courtyards, F.CrtYd), on any layer
    from hardware.gen.route.search import rect_area
    # (grown by 0.3 mm: the keep holds a track's centre, the courtyard its copper)
    out += [rect_area(x0 - 0.3, y0 - 0.3, x1 + 0.3, y1 + 0.3, (F, B, I2))
            for x0, y0, x1, y1 in P6_COURTYARDS]
    return out


# The LED sides' canyon (task R12 fix round 1, the planes' necks). Between DGND's and +5V's
# west edge on the NI island's barrier band (fill edge x 72.0) and the U8 and U9 pairs' west
# via wall (XV_A, x 77.85 to 79.35; antipads from 77.35) the planes are a canyon 5.35 mm wide,
# and the optocouplers' anodes and cathodes cross in it by vias. In three columns (x 73.8,
# 75 to 76 and 77.25) those vias cut it into chambers of 10 mm2 and more on necks of 1.5 to
# 2.0 mm (task R12's report). So vias here keep to two columns, in front of the pads (x 73.9
# or less) and against the pairs' wall (x 77.0 or more), and the canyon's middle between their
# antipads (x 74.4 to 76.5, 2.1 mm) runs whole from end to end; the west strip (to x 73.3)
# and the east one are thin, and come away whole at once, as no piece. Over the U56/U57 and
# U58/U59 LED sides, beside the U8 and U9 pairs.
CANYON_KEEPS = [(73.9, 107.5, 77.0, 122.5), (73.9, 128.5, 77.0, 146.5)]

# The planes' necks that this stage's engine vias made (task R12c), each closed by keeping
# vias out of one box (centres; rect_area on F.Cu and B.Cu), found by taking the vias out of
# a full route one at a time and measuring the planes again (plane_necks):
# - +5V at U65: STIM_TRIG_INTAN_BUF's via north of U65.5/U65.6 (129.5, 160.35) closed a ring
#   of vias (with RHS_STIM_OUT's, OPTO_INTAN_SPARE1_ISO_LEDA's and stage 4's DGND via at
#   C141.2) round a 9.4 mm2 piece, on necks of 1.7 mm; with the via anywhere outside the box
#   (three places tried) no neck under 2.5 mm is left there.
# - +3V3 in U6's west strip: EVT_D8_PI's via west of U6's body (104.15, 35.55), 2.85 mm from
#   the output fan's via at (104.075, 38.4), left the strip x 87-104, y 35-39 (55 mm2) hung on
#   1.9 mm; without it, no split.
# - +5V south-west of U15: EVT_D14_PI's via under U15's pin 10 (111.4, 87.45) closed a
#   14.5 mm2 piece between U9's inputs' In2.Cu runs (x 107.25 to 107.95 and 113.75) on necks
#   of 1.8 mm; without it, no neck under 2.5 mm there.
NECK_VIA_KEEPS = [(128.6, 159.8, 130.8, 161.9),        # +5V, north of U65.5/U65.6
                  (103.3, 34.8, 104.9, 37.2),          # +3V3, west of U6's body
                  (110.8, 86.8, 111.9, 88.0)]          # +5V, south-west of U15
# - Under J3's escape field (J3_NECK_KEEPS, held once J3's escapes are laid, so that their
#   own vias are not moved): the escapes' two via rows (y 13.5 and 16.75) enclose a piece of
#   DGND (In1.Cu, 15.8 mm2, x 114.5-121.3, y 12-17.7) whose two ways out, south between the
#   escape vias at x 115.4 and 118.65 and east between those at (120.65, 13.5) and (120.95,
#   16.75), are about 2.25 mm wide; the clamp ends' hop vias at (117.0, 18.75) and (122.25,
#   15.5) closed them to 1.6 mm. And +5V's band south of the J3 hole (y 17.6 to the clamps'
#   via row near y 20.5) hung on 1.9 mm at its east end, where a clamp via stood at (127.05,
#   19.95), 2.4 mm from the hole's corner. With those three vias out, DGND splits at 2.5 mm
#   only and the band not at all. The boxes are as small as hold that: with the +5V box at
#   x 126-128.6, y 17.6-20.6 the clamp ends EVT_D11, D13 and D15 failed (their resistors'
#   pads are beside it) and their group did not join in three orders.
J3_NECK_KEEPS = [(116.0, 17.6, 117.9, 19.3),           # DGND, the chamber's south way
                 (121.5, 14.3, 122.7, 15.9),           # DGND, its east way
                 (126.4, 18.2, 127.7, 20.3)]           # +5V, the band's east end


# A via keep box holds its edges too (task R12 fix round 1, M-3): vias stood exactly on four
# boxes' east or south edges (x1, y1; the review found none on a west or north one), which the
# search leaves open. Every box of NECK_VIA_KEEPS, J3_NECK_KEEPS and LATE_RELAY is held
# KEEP_EDGE past those two edges (as NORTH_BAND's south edge is), so that no via stands on
# them or within KEEP_EDGE past them; and each box's east and south edges are KEEP_EDGE inside where they were,
# so that the region held is the one the necks were measured with. (Held KEEP_EDGE further
# instead, on all four sides or on the two open ones, the +5V box at J3's band end failed the
# clamp ends EVT_D11, D13 and D15, whose group did not join in three orders.) CANYON_KEEPS'
# edges stay as they are: its columns are "x 73.9 or less and x 77.0 or more", edges
# included.
KEEP_EDGE = 0.1


def _keep_box(b, layers=(F, B)):
    from hardware.gen.route.search import rect_area
    x1, y1 = round(b[2] + KEEP_EDGE, 6), round(b[3] + KEEP_EDGE, 6)
    return rect_area(b[0], b[1], x1, y1, layers)


def keep_vias():
    """Where no via of this stage's engine goes: round the ways of keep_areas() (a via
    reaches farther than a track), the +5V band north of J3 (NORTH_BAND) and the LED sides'
    canyon (CANYON_KEEPS)."""
    from hardware.gen.route.stages import s10_comparators as s10
    from hardware.gen.route.search import rect_area
    # (the band's south edge itself included: the stage test holds a via centred on it as
    # in the band, and the search's rectangle leaves its edge open; task R12c)
    nb = NORTH_BAND
    out = [rect_area(nb[0], nb[1], nb[2], nb[3] + 0.1, (F, B))]
    out += [rect_area(*b, (F, B)) for b in CANYON_KEEPS]
    out += [_keep_box(b) for b in NECK_VIA_KEEPS]
    ways = dict(s10.PROTECT_WAYS)
    ways.update({k: (n, 0.2, pts, via) for k, (n, pts, via) in r13_sites().items()
                 if k not in LATE_WAYS and k not in CORNER_WAYS})
    for net, w, pts, via in ways.values():
        out += _way_keeps(w, pts, via)[1]
    for layer, pts, via in fan_way():
        out += _way_keeps(FAN_W, pts, via, (layer,))[1]
    for layer, pts, via, w in fan_hop():
        out += _way_keeps(w, pts, via, (layer,))[1]
    return out


# FAN_RTN's way into NT2.1 (the controller's ruling, task R12 fix round 1). NT2.1 (163.5,
# 98.5) sits in a pocket: stage 7's CAM_FRAME tracks and stage 10's comparator outputs close
# it to the north (y 93 to 96.2), stage 3's CHASSIS_GND to the south, the x = 170 wall to the
# east. Its one way out is west, south of J7 (task R12's report; no way east of J7 exists on
# the board through stage 10). This is the way the search finds for FAN_RTN there (r12b's
# fanway3.py: NT2.1 to the fan circuit, its class width 0.8 mm, F.Cu and B.Cu, x = 170
# walled, no via in NO_VIA) with B.Cu kept out of J7's south band (x 100 to 156, y 97.5 to
# 104), which the outputs to J7 need to reach its pins from the south: F.Cu out of the
# pocket, a via, and B.Cu west along y 104.05 to a via at (117.95, 104.05), from which R13
# goes on on either layer. (layer, points, the via at its far end or None.) Held in the band
# instead (the search's way without that keep, y 98.5 to 102.4 on B.Cu), it left the outputs
# to J7 failing in every order the group tried.
FAN_W = 0.8
FAN_WAY = [
    (F, [(162.6, 98.8), (160.85, 98.8), (159.1, 100.55), (157.3, 100.55), (155.1, 102.75),
         (149.9, 102.75), (148.6, 104.05)], (148.6, 104.05)),
    (B, [(148.6, 104.05), (117.95, 104.05)], (117.95, 104.05)),
]


def fan_way():
    return FAN_WAY


# FAN_RTN's hop under the wall (the controller's ruling, task R12 fix round 1, on the fan
# probe's option 1, fan-rtn-probe.md). FAN_WAY's west way ends in a dead end at (117.95,
# 104.05): stage 11's copper closes every way on round J7's west end. North of NT2.1's pocket
# stand stage 7's three wall tracks (PD2_COMP, ACC_TRIG, CAM_FRAME_BEH, y 93.2 to 95.8, layers
# alternating), with no room for a via between them. So R13 takes FAN_RTN from NT2.1 on F.Cu
# to a via in the pocket, north under the wall on In2.Cu (inside the +3V3 pour, in the DGND
# region) to a via north of it, and on to C148 on the outer layers. FAN_RTN_IN2_AREA is a
# named In2.Cu area, as J3's field and the U8/U9 inputs' crossing are, and its In2.Cu counts in
# the In2 metric. The In2.Cu run is FAN_HOP_W wide, over N-3's 0.8 mm for margin (N-3's curve
# fit gives 0.78 mm inner at F1's 1.0 A trip). On In2.Cu only the +3V3 fill, which yields,
# and stage 7's two wall vias at (160.5, 95.8) and (160.5, 93.6) stand near it: the run is at
# x 161.6, 0.3 mm clear of both (the fan probe's 0.8 mm run at x 161.45 would be 0.15 mm at
# 1.0 mm). Its north via is at (161.6, 90.0), clear of U1's tab (pad 2, +3V3, x 161.65 to
# 163.65, y 90.6 to 94.4; N-16) by 0.3 mm: the probe's via at (161.0, 92.8) is 0.14 mm from
# PD2_COMP's via with a 1.0 mm run ending in it, and none fits beside the tab further south.
# So the area runs from y 89.5 (the probe's had 92.3), and 1.0 mm fits with one via at each
# end. R13 lays this copper; stage 11
# holds it free, 0.2 mm edge to edge, like FAN_WAY: (layer, points, the via at its far end,
# width). FAN_WAY stays held as R13's spare.
FAN_RTN_IN2_AREA = (160.5, 89.5, 162.0, 97.0)
FAN_HOP_W = 1.0
FAN_HOP = [
    (F, [(162.85, 97.85), (161.45, 96.45)], (161.45, 96.45), FAN_W),
    (I2, [(161.45, 96.45), (161.6, 96.3), (161.6, 90.0)], (161.6, 90.0), FAN_HOP_W),
]


def fan_hop():
    return FAN_HOP


def inner_avoid(area=None):
    """In2.Cu everywhere but `area`, a rectangle, or by default J3's escape field (the union
    of J3_AREAS): the complement, sliced at the rectangles' y edges."""
    from hardware.gen.route.search import rect_area
    rects = [area] if area is not None else list(J3_AREAS)
    ys = sorted({-1.0, 241.0} | {r[1] for r in rects} | {r[3] for r in rects})
    out = []
    for y0, y1 in zip(ys, ys[1:]):
        xs = sorted((r[0], r[2]) for r in rects if r[1] <= y0 and y1 <= r[3])
        x = -1.0
        for a0, a1 in xs:
            if a0 > x:
                out.append(rect_area(x, y0, a0, y1, (I2,)))
            x = max(x, a1)
        out.append(rect_area(x, y0, 431.0, y1, (I2,)))
    return out


def in_j3_field(pts) -> bool:
    """Do all of `pts` lie in J3's In2.Cu escape field (J3_AREAS)?"""
    return all(any(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for x0, y0, x1, y1 in J3_AREAS)
               for q in pts)


# The LED cathodes of the U8/U70 and U9/U71 pairs: each pair's north branches (rows 0 to 3)
# go to the optocoupler south-west of it and its south branches (rows 4 to 7) to the one
# north-west of it, so the two bundles cross. The north bundle keeps to F.Cu, innermost
# (row 3) first; the south bundle to B.Cu, rising by a via at its optocoupler.
CATHODE_ORDER = ([_evt(k, "BUF") for k in (7, 6, 5, 4, 3, 2, 1, 0)]
                 + [_evt(k, "BUF") for k in (15, 14, 13, 12, 11, 10, 9, 8)])
PREFER_F = {_evt(k, "BUF") for k in (4, 5, 6, 7, 12, 13, 14, 15)}
PREFER_B = {_evt(k, "BUF") for k in (0, 1, 2, 3, 8, 9, 10, 11)}


# The anodes, by optocoupler (top to bottom on its LED side): they contend in front of its
# pads, so each optocoupler's are one group.
ANODE_GROUPS = ([[_evt(k + 4 * j, "NI_LEDA") for k in (3, 2, 1, 0)] for j in range(4)]
                + [["RWD_DLVR_NI_LEDA", "RWD_CMD_NI_LEDA", "EVT_STROBE_NI_LEDA"],
                   ["PD2_COMP_NI_LEDA", "PD1_COMP_NI_LEDA", "RHS_STIM_OUT_NI_LEDA",
                    "STIM_TRIG_NI_LEDA"],
                   ["EVT_STROBE_INTAN_LEDA", "RWD_CMD_INTAN_LEDA", "RWD_DLVR_INTAN_LEDA"],
                   ["STIM_TRIG_INTAN_LEDA", "OPTO_INTAN_SPARE1_ISO_LEDA", "RHS_STIM_OUT_LEDA",
                    "OPTO_INTAN_SPARE2_OUT_LEDA"]])


def opto_groups(grid, nets):
    """Per optocoupler, its LED side's anodes (joined whole) and cathodes' first legs
    ("front:NET:PAD"), top to bottom: they contend in front of its pads."""
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    out = []
    for ref in ("U56", "U57", "U58", "U59", "U61", "U60", "U64", "U65"):
        axis, line = LINES[ref]
        ps = [p for p in grid.pads if p.ref == ref and p.smd and p.net in nets
              and (p.at[0] > line if axis == "x" else p.at[1] < line)]
        ps.sort(key=lambda p: (p.at[1], p.at[0]))
        g = []
        for p in ps:
            if p.net.endswith("_LEDA"):
                g.append(p.net)
            elif p.net not in PIN6.values() and p.net not in [v[0] for v in PIN8_NORTH.values()]:
                g.append(f"front:{p.net}:{p.key}")
        out.append(g)
    return out


OPTO_GROUPS: list = []      # set by route() from the board (opto_groups)


HV = {F: "v", B: "h"}     # the input and output buses: F.Cu north-south, B.Cu east-west


def options(net, in2=False):
    """The engine's keyword options for one net (`in2`: with U8's and U9's inputs' In2.Cu
    crossing, which Joiner.item allows an input only when the outer layers fail it)."""
    # The inputs (clamps to driver pairs, north to south) and the buffers' outputs to the Pi
    # header (west to south-east) cross in the north field: the inputs keep to F.Cu there and
    # the outputs to B.Cu, so that neither walls the other off on both layers.
    if net in IN2_INPUTS and in2:
        # U8's and U9's inputs may cross the outputs' field and J7's row on In2.Cu, inside
        # their own named area only (the controller's ruling, task R12), at a cost that
        # keeps them on the outer layers where those serve
        return {"max_pops": 2_500_000, "lays": (F, B, I2),
                "layer_cost": {B: 3.0, I2: IN2_COST},
                "avoid": [j7_b_keep()] + inner_avoid(INPUTS_IN2_AREA)}
    if net == "RWD_DLVR":
        # the last input, laid after the outputs to J7: J7's B.Cu, which the inputs leave to
        # those outputs, it may take (task R12 fix round 1: FAN_WAY holds B.Cu south of J7,
        # and without J7's B.Cu it found no way north to U12)
        return {"max_pops": 2_500_000, "layer_cost": {B: 3.0}}
    if net.endswith("_CLAMP"):
        # the inputs' runs from the north field to the driver pairs are 90 to 240 mm long
        return {"max_pops": 2_500_000, "layer_cost": {B: 3.0}, "avoid": [j7_b_keep()]}
    if net.endswith("_PI") or net.endswith("_HDR") or net in ("RWD_CMD", "STIM_TRIG"):
        return {"prefer": HV, "layer_cost": {F: 4.0}, "avoid": out_field()}
    if net in PREFER_F:
        return {"layer_cost": {B: 4.0}}
    if net in PREFER_B:
        return {"layer_cost": {F: 4.0}}
    return {}


def buffer_fans():
    """U5's, U6's and U7's inputs (U8's, U9's and U10's, pins 2 to 9 at y 31.1) leave their
    pads twice:
    the clamp ends (local legs) through their lanes north, and the runs to the driver pairs
    through the buffer's body, south off each pad's inner end and east between the two pad
    rows (0.45 mm apart, the eastmost pin the northmost) past the buffer's east end, and south
    on columns 0.6 mm apart (the northmost the eastmost, so that none crosses another),
    past the buffer's bypass capacitor to y 39.0, where each run takes it on. The clamp ends' legs run across the field among each other's, where
    no run from the pairs reaches them (in development). [(fixed copper)], {net: [exit]}."""
    cu, ex = [], {}
    for pins, x_col, _ in BUFFER_FANS:
        n = len(pins)
        for k, (x, net) in enumerate(sorted(pins, reverse=True)):
            y = _r(FAN_Y0 + 0.45 * k)
            c = _r(x_col + LANE_PITCH * (n - 1 - k))   # the northmost run's column the eastmost
            cu.append(_t(net, (x, 31.6), (x, y), (c, y), (c, FAN_END_Y)))
            ex[net] = [(c, FAN_END_Y)]
    return cu, ex


def lane_via_keep():
    """[Area]: no via over the inputs' lanes (the buffer fans' columns, the U8 and U9
    approach lanes): a via there, 0.6 mm wide, would stand across a neighbouring lane, and
    each run is to arrive up or down its lane on F.Cu."""
    from hardware.gen.route.search import rect_area
    out = []
    for pins, x_col, keep in BUFFER_FANS:
        x1 = x_col + LANE_PITCH * (len(pins) - 1)
        out.append(rect_area(x_col - 0.5, FAN_END_Y - 0.5, x1 + 0.5, keep[3], (F, B)))
    for q in pairs()[:2]:
        x1 = JOIN_LANE_X[q.a]
        out.append(rect_area(JOIN_XS - 0.3, JOIN_LANE_TOP, x1 + 0.5, q.y[8] + 0.5, (F, B)))
    return out


# U6's lanes reach on below its keep, across stages 6 and 7's B.Cu rows (y 57.1 to 65.3),
# where the outputs to J7 rise to F.Cu: their hops right under the columns (x 117.3 to 118)
# walled U9's EVT_D9 to D11 off their columns in every order their group tried (task R12c).
# Only the lanes, 0.4 mm each: with U6's whole keep taken down to y 66, the outputs had too
# few places left to rise, and their group failed.
LANE_BOTTOM = {114.2: 66.0}            # by the fan's westmost column (U6's)


def fan_lanes():
    """[(net, box)]: below each fan column's end, a lane 0.4 mm wide down to the keep's
    bottom (or LANE_BOTTOM) that only its net may enter, so that each run comes up its own
    column."""
    out = []
    for pins, x_col, keep in BUFFER_FANS:
        n = len(pins)
        bottom = LANE_BOTTOM.get(x_col, keep[3])
        for k, (x, net) in enumerate(sorted(pins, reverse=True)):
            c = _r(x_col + LANE_PITCH * (n - 1 - k))
            out.append((net, (c - 0.2, FAN_END_Y - 0.3, c + 0.2,
                              bottom - LANE_STEP * k)))
    return out


def shared_keeps():
    """[(nets, box, early)]: F.Cu areas only these nets may enter (the LED sides' nets too,
    unless early): round each buffer fan's columns (buffer_fans)."""
    return [({n for _, n in pins}, keep, True) for pins, _, keep in BUFFER_FANS]


def fan_nets():
    return {n for pins, _, _ in BUFFER_FANS for _, n in pins}


# (pins (x, net) west to east, the fan's westmost column, the keep round the columns and
# below them: other nets keep off it on F.Cu, where the runs come up to the fan's ends)
BUFFER_FANS = [
    ([(85.725, "EVT_D7_CLAMP"), (86.375, "EVT_D6_CLAMP"), (87.025, "EVT_D5_CLAMP"),
      (87.675, "EVT_D4_CLAMP"), (88.325, "EVT_D3_CLAMP"), (88.975, "EVT_D2_CLAMP"),
      (89.625, "EVT_D1_CLAMP"), (90.275, "EVT_D0_CLAMP")], 94.9, (91.6, 31.4, 99.7, 42.5)),
    ([(104.725, "EVT_D15_CLAMP"), (105.375, "EVT_D14_CLAMP"), (106.025, "EVT_D13_CLAMP"),
      (106.675, "EVT_D12_CLAMP"), (107.325, "EVT_D11_CLAMP"), (107.975, "EVT_D10_CLAMP"),
      (108.625, "EVT_D9_CLAMP"), (109.275, "EVT_D8_CLAMP")], 114.2,
     # U6's to y 56.5 (52.0 until task R12 fix round 1): the lanes below its columns then
     # reach down past the field where U9's inputs turn north, so that each comes up its own
     (110.6, 31.4, 118.9, 56.5)),
    ([(126.975, "STIM_TRIG_CLAMP"), (127.625, "RWD_CMD_CLAMP"), (128.275, "EVT_STROBE_CLAMP")],
     132.9, (129.4, 31.4, 134.6, 42.5)),
]
FAN_Y0, FAN_END_Y = 32.15, 39.0


def j7_b_keep():
    """B.Cu round J7's pins, which the inputs (crossing J7's row on F.Cu, between its pins)
    leave to the outputs to J7, which reach its pins on B.Cu after them."""
    from hardware.gen.route.search import rect_area
    return rect_area(*J7_B_KEEP, (B,))


J7_B_KEEP = (100.0, 91.5, 151.0, 100.0)


def out_field():
    """F.Cu in the field between the input buffers and J7, which the outputs to J7 leave to
    the inputs running north to south: the outputs cross it on B.Cu, and rise to F.Cu only
    where stages 6 and 7's B.Cu runs cross their way (the CAM_* diagonals under U5, the
    CAM_* rows at y 57.1 to 63.8, CAM_SYNC_BEH1's lane at y 65.3, BARCODE_RAW at y 82.4).
    The third field starts at y 67.3 (65.5 until task R12c): stage 6's re-plan put
    CAM_SYNC_BEH1's B.Cu lane at y 65.3 with its corner down to 66.85, and the outputs rise
    to F.Cu to cross it."""
    from hardware.gen.route.search import rect_area
    return [rect_area(*r, (F,)) for r in OUT_FIELD]


OUT_FIELD = [(95.0, 40.0, 150.0, 55.5), (110.9, 38.0, 150.0, 40.0), (78.0, 67.3, 150.0, 80.0)]


def out_fan():
    """The input buffers' outputs to J7 (U5 to U7, pins 11 to 18 at y 36.9, 0.65 mm apart):
    each leaves its pad south on F.Cu and drops to B.Cu at once, odd pins at y 38.4 and even
    pins at y 39.3 (0.2 mm or more off the pads, 1.1 mm between neighbours' vias), and runs
    on south on B.Cu to y 41.5, where the engine takes it on. The inputs pass the buffers on
    F.Cu south of the vias. [(fixed copper)], {net: [exit]}."""
    cu, ex = [], {}
    for x, num, net in OUT_PINS:
        if x < 95.0:
            # under U5, stage 7's CAM_FRAME_BEH_CLAMP crosses on B.Cu (y = x - 43.7): U5's
            # outputs cross it on F.Cu and drop to B.Cu beyond it (0.7 mm off it; the vias
            # step down with the pins, 0.92 mm apart)
            vy = _r(x - 42.7)
            cu += [_t(net, (x, 37.4), (x, vy)), _v(net, x, vy)]
            ex.setdefault(net, []).append((x, vy))
            continue
        vy = OUT_VIA_Y[num % 2]
        cu += [_t(net, (x, 37.4), (x, vy)), _v(net, x, vy),
               _t(net, (x, vy), (x, OUT_EXIT_Y), layer=B)]
        ex.setdefault(net, []).append((x, OUT_EXIT_Y))
    return cu, ex


OUT_VIA_Y = {1: 38.4, 0: 39.3}      # odd pins, even pins
OUT_EXIT_Y = 41.5
# (pad x, pin, net) of U5, U6 and U7's outputs to J7 (netlist-contract; pads from the board)
OUT_PINS = [(85.075, 11, "EVT_D7_PI"), (85.725, 12, "EVT_D6_PI"), (86.375, 13, "EVT_D5_PI"),
            (87.025, 14, "EVT_D4_PI"), (87.675, 15, "EVT_D3_PI"), (88.325, 16, "EVT_D2_PI"),
            (88.975, 17, "EVT_D1_PI"), (89.625, 18, "EVT_D0_PI"),
            (104.075, 11, "EVT_D15_PI"), (104.725, 12, "EVT_D14_PI"),
            (105.375, 13, "EVT_D13_PI"), (106.025, 14, "EVT_D12_PI"),
            (106.675, 15, "EVT_D11_PI"), (107.325, 16, "EVT_D10_PI"),
            (107.975, 17, "EVT_D9_PI"), (108.625, 18, "EVT_D8_PI"),
            (126.325, 16, "STIM_TRIG"), (126.975, 17, "RWD_CMD"), (127.625, 18, "EVT_STROBE_PI")]


# a J3 output's pin to its via: 20 mm, since no via stands in the +5V band north of J3
# (NORTH_BAND), where PD1_COMP_TPC's and ACC_TRIG_TPC's had stood; their vias are at the
# field's ends, along In2.Cu in the hole
J3_FRONT_MM = 20.0
P6_COURTYARDS = [(140.825, 181.705, 147.175, 185.295),      # U3's F.CrtYd (P-6)
                 (140.825, 190.205, 147.175, 193.795)]      # U4's
# own_fixed() holds for the two of U10's paralleled outputs whose runs, in development,
# doubled their K-33 cores and so moved the junction (EVT_STROBE_BUF, STIM_TRIG_INTAN_BUF),
# in a last pass: each is laid first as the others are, then taken up and laid again held
# off its core (held off it from the start, either closed the U9 inputs' way to their fans).
# Elsewhere a run may tee off its fixed copper, which the clamp ends, the J7 outputs and the
# cathodes need in their fields; a stretch of a run that lies along its own fixed copper is
# dropped after (undouble()). U11's J3 outputs in particular: with ACC_TRIG_TPC laid first,
# PD2_COMP_TPC's lane top is closed from the north, and it reaches it only from the south,
# back along its own lane (task R12's report, concerns).
OWN_NETS = frozenset(["EVT_STROBE_BUF", "STIM_TRIG_INTAN_BUF"])
TPC_U11 = ("RHS_STIM_OUT_TPC", "ACC_TRIG_TPC", "PD2_COMP_TPC", "PD1_COMP_TPC")
# U11's four J3 outputs are held off their own lanes from the start (task R12 fix round 1):
# free of them, PD2_COMP_TPC's run came back south along its whole lane (about 135 mm
# doubled, 390 mm in all) to reach its lane's top from below.
OWN_EARLY = frozenset(TPC_U11)
OWN_KEEP, OWN_GAP = 0.35, 0.15     # own_fixed(): the keep's radius; its clearance of an exit box
J3_PIN = {"RHS_STIM_OUT_TPC": "J3.1", "ACC_TRIG_TPC": "J3.40", "PD2_COMP_TPC": "J3.2",
          "PD1_COMP_TPC": "J3.46"}     # U11's J3 outputs' pins (netlist-contract)
# U11's J3 outputs reach J3 round the east of the clamps and series resistors (R5 to R23, D4
# to D22: x 99 to 143, y 11 to 31) and the input buffers, entering J3's east end and its north
# edge, so that J3's other escapes keep their way down to their resistors.
TPC_KEEP = (98.0, 11.6, 144.5, 40.0)


def tpc_keep():
    from hardware.gen.route.search import rect_area
    return rect_area(*TPC_KEEP, (F, B))


# U11's J3 outputs and the outputs to J7 (task R12c). The four lanes end side by side at
# TPC_TOP, 0.9 mm apart, beside J7's west end, where the outputs to J7 wrap round to J7's
# south row; panel nets, they have no room there for a via each.
# - Laid after the outputs to J7 (the order until R12c), PD2_COMP_TPC's lane top was walled
#   in all 24 orders of its group (the placement probe's run E2).
# - Laid before them and free, all four crossed the outputs' field, and the outputs' group
#   did not join in 24 orders (probe run E4; also this task's runs with the east two held to
#   F.Cu in the field).
# - Kept west of the field (out of x 88 on, y 40 to 88, and of J7's west end, TPC_WEST), at
#   most three of the four reach J3: the way in along J3's north edge holds three panel nets.
# - PD2_COMP_TPC alone before the outputs, the other three after them: the outputs' group
#   joins (third retry), but then one lane top (RHS_STIM_OUT_TPC's, or with a via of its own
#   placed first, ACC_TRIG_TPC's) is walled.
# So all four go first, in TPC_ORDER's order (the group's own retries reorder it): PD2_COMP_TPC
# north-east across the field, held to F.Cu there as the inputs are, leaving its B.Cu and
# J7's (OUT_FIELD, J7_B_KEEP) to the outputs; the other three west of the field (TPC_GO_WEST),
# B.Cu north-west from their tops, F.Cu north west of U5, and in along J3's north edge. The
# outputs' group then starts with PI_FIRST, the order in which it joined on the board of the
# probe's run E2 (its third retry), and joins on its third retry here too.
TPC_WEST = [(88.0, 40.0, 151.0, 88.0), (100.8, 88.0, 151.0, 101.0)]
TPC_GO_WEST = frozenset(["PD1_COMP_TPC", "ACC_TRIG_TPC", "RHS_STIM_OUT_TPC"])
TPC_ORDER = ("PD2_COMP_TPC", "PD1_COMP_TPC", "ACC_TRIG_TPC", "RHS_STIM_OUT_TPC")
PI_FIRST = ("EVT_D15_PI", "EVT_D14_PI", "EVT_D9_PI", "STIM_TRIG", "EVT_D1_PI")


def tpc_field_keep(net):
    from hardware.gen.route.search import rect_area
    if net in TPC_GO_WEST:
        return [rect_area(*r, (F, B)) for r in TPC_WEST]
    return [rect_area(*r, (B,)) for r in OUT_FIELD] + [j7_b_keep()]


def clamp_groups():
    """The inputs, one group per driver pair, in row order: at U8 and U9 their ends'
    approach lanes stack in that order north to south (Pair.join_inputs), and their input
    buffer's pins run in it west to east, so that each run passes outside those before it
    at both ends. At U10 (u10_inputs) in row order too."""
    out = []
    for p in pairs():
        vals = list(p.in_nets.values())
        rows = (1, 2, 3, 4, 5, 6, 7, 8) if all(vals.count(n) == 1 for n in vals) else \
            (1, 3, 4, 5)
        out.append([p.in_nets[r] for r in rows])
    return out


def plan(nets):
    """The groups of nets in the order they are joined (task R12's report says why). Each
    group is tried in its own order first, then in others (Joiner.group)."""
    nets = set(nets)
    tpc_u11 = list(TPC_U11)
    groups = list(OPTO_GROUPS)
    groups += [CATHODE_ORDER[k:k + 4] for k in range(0, 16, 4)]
    rest_c = sorted(n for n in nets if n.endswith("_BUF") and n not in CATHODE_ORDER
                    and n.startswith(("EVT_", "RWD_", "STIM_TRIG", "PD1_COMP", "PD2_COMP",
                                      "RHS_STIM_OUT")))
    groups += [[n] for n in rest_c]
    groups += [sorted(n for n in nets if n.endswith("_TPC") and n not in tpc_u11)
               + [f"jfront:{n}:{J3_PIN[n]}" for n in tpc_u11 if n in nets]]
    # (J3_NECK_KEEPS hold from here on: route())
    # the clamp ends: EVT_D6's, D7's and D9's, then EVT_D12's, D14's, D15's and D8's (to U6)
    # and STIM_TRIG's (to U7), then the rest by name: the order the group's own retries found
    # in development (each failure first), which joins all of them on its first pass (task
    # R12 fix round 1; by name, D3, D6, D7 and D9 close each other in, and a retry costs
    # about 5 minutes)
    local = sorted({n for g in clamp_groups() for n in g if n.endswith("_CLAMP")})
    first = [n for n in ("EVT_D6_CLAMP", "EVT_D7_CLAMP", "EVT_D9_CLAMP", "EVT_D12_CLAMP",
                         "EVT_D14_CLAMP", "EVT_D15_CLAMP", "EVT_D8_CLAMP", "STIM_TRIG_CLAMP")
             if n in local]
    groups += [[f"local:{n}" for n in first + [n for n in local if n not in first]]]
    # U11's four J3 outputs from their lanes (TPC_PLAN) to J3, 100 mm and more, before the
    # inputs cross their way, and before the outputs to J7, which wrap round J7's west end
    # over the lanes' tops (task R12c: TPC_ORDER, TPC_GO_WEST and PI_FIRST say how)
    groups += [[n for n in TPC_ORDER if n in tpc_u11]]
    # the buffers' outputs to the Pi header (J7) from their fans (out_fan), on B.Cu between
    # the buffers and J7 (OUT_FIELD), before the inputs, which may cross them on In2.Cu;
    # PI_FIRST first (see there), then by name
    pi = sorted(n for n in nets if n.endswith("_PI") or n.endswith("_HDR")
                or n in ("RWD_CMD", "STIM_TRIG"))
    groups += [[n for n in PI_FIRST if n in pi] + [n for n in pi if n not in PI_FIRST]]
    # RHS_STIM_OUT (U65.3 to U11 and R184) next, before the inputs: laid among the rest, after
    # them, it found U65.3 closed off (task R12 fix round 1)
    groups += [["RHS_STIM_OUT"]]
    # U10's inputs from U7 first (the eastmost buffer to the southmost pair: their runs pass
    # east of all the others'), then U8's (straight down to the nearest pair, west of
    # U9's), then U9's, then RWD_DLVR (R203 by J6 to U10, U12 and U14: across the field)
    u8, u9, u10 = clamp_groups()
    groups += [[n for n in u10 if n != "RWD_DLVR"], u8, u9, ["RWD_DLVR"]]
    seen = {n for g in groups for n in g}
    # then the rest one by one: among them the anodes of U65's Intan-side LED (pins 14 and
    # 16, south of the line, so in no optocoupler group)
    groups += [[n] for n in sorted(nets - seen)]

    def keep(n):
        return n.split(":")[1] in nets if ":" in n else n in nets
    return [[n for n in g if keep(n)] for g in groups if any(keep(n) for n in g)]


def route(ctx) -> None:
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    say = print
    t0 = time.time()
    # stage 10's removed via at J7.22 keeps its place in the grid (pad_vias.hold_removed)
    from hardware.gen.route.stages.pad_vias import hold_removed
    hold_removed(ctx, say)
    todo = remaining(ctx)
    say(f"stage 11: {len(todo)} nets", flush=True)
    from hardware.gen.route.stages.escape import ways
    # R13's pads that this stage's copper walled in development: their ways out, found on the
    # board as the stage starts, are reserved (as stages 9 and 10 do)
    held = ways(ctx, PROTECT, 5.0, via_avoid=s9.no_via())
    # the corner's pads' reservations among them, which corner() lifts for its own escapes
    held_corner = ways(ctx, [k for k in PROTECT if k in CORNER_PADS], 5.0,
                       via_avoid=s9.no_via())
    j = Joiner(ctx, s7.walls() + keep_areas() + held,
               s9.no_via() + lane_via_keep() + keep_vias(), log=say)
    in2 = inner_avoid()

    def opts(net):
        if any(p.ref == "J3" for p in ctx.grid.pads if p.net == net):
            # J3's escapes keep to In2.Cu under the pin field and the series resistors, so
            # that their outer-layer copper (N-13's 0.6 mm round each) leaves the clamps'
            # way to the input buffers open
            o = {"lays": (F, B, I2), "avoid": in2, "layer_cost": {I2: 1.0, F: 1.5, B: 1.5}}
            if net in TPC_U11:                    # 100 mm and more, past the stage's copper
                o["max_pops"] = 8_000_000
                o["avoid"] = in2 + [tpc_keep()] + tpc_field_keep(net)

            return o
        return options(net)
    OPTO_GROUPS[:] = opto_groups(ctx.grid, set(todo))
    for grp in plan(todo):
        if grp:
            n_try = 24 if len(grp) <= 4 or any(n.endswith(("_CLAMP", "_PI")) for n in grp) else 10
            if set(grp) <= IN2_INPUTS:
                j.in2_group(grp, opts, n_try)
            else:
                j.group(grp, opts, tries=n_try)
        if grp and any(n.startswith("jfront:") for n in grp):
            # J3's escapes are in: the planes' ways out between their vias are held from here
            j.via_avoid += [_keep_box(b) for b in J3_NECK_KEEPS]
        if grp and grp[0].startswith("local:"):
            # the later pads the inputs and outputs walled in development: their ways out,
            # found once the clamp ends are in (which those ways would otherwise close)
            j.avoid += ways(ctx, PROTECT_LATE, 5.0, via_avoid=s9.no_via())
    # OWN_NETS: laid with the others free of their own cores (where they hold the way the
    # U9 inputs later find to their fans), then taken up and laid again held off them, last
    j.own_on = True
    for net in sorted(OWN_NETS):
        j.rip(net)
    j.group(sorted(OWN_NETS), opts, tries=2)
    late_relay(ctx, j, say)
    corner(ctx, j, held_corner, say)
    say(f"stage 11: {time.time() - t0:.0f} s, {len(ctx.failed)} nets failed", flush=True)
    ctx.stats = j.stats
    undouble(ctx, say)
    bridges(ctx, say)
    # a via the engine put in its own plated pad's ring (J3.1's and J3.46's) goes: JLCPCB's
    # pad hole-to-hole 0.45 mm (pad_vias.py, fab fix round 1)
    from hardware.gen.route.stages.pad_vias import drop_pad_vias
    drop_pad_vias(ctx, say)
    # every net this stage completes is one piece as KiCad joins it (islands())
    for net, parts in islands(ctx, [n for n in todo if n not in R13_NETS]).items():
        say(f"  {net}: in {len(parts)} pieces {parts}", flush=True)
        ctx.failed.setdefault(net, []).append(f"pieces {parts[1:]}")
    used = sorted({t["net"] for t in ctx.result.tracks if t["layer"] == I2
                   and t["net"] in IN2_INPUTS})
    say(f"In2.Cu crossing: allowed to {sorted(j.in2_ok)}; taken by {used}", flush=True)
    # the escape probe (stages 4 to 10's): no later stage's pad walled off
    from hardware.gen.route.stages.escape import probe_near
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    from hardware.gen.route.stages.s09_analog_distribution import BANK_CAPS, MUX
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    stuck = line.probe() + probe_near(ctx, line, set(todo),
                                      skip_refs=frozenset(MUX + BANK_CAPS),
                                      skip_keys=PROBE_EXCUSED, near=3.0, track=5.0)
    say(f"escape probe: {len(stuck)} pads walled off {stuck}", flush=True)
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]
    bad = plane_check(ctx, say)
    for spec, width, pieces in bad:
        ctx.failed[f"neck-{spec}-{width}"] = [f"{p['mm2']} mm2 at {p['box']}" for p in pieces]


# R13's ways that this stage holds only from its last step (late_relay), not from the start:
# held from the start, they move the runs laid early, and the inputs and outputs after them
# reshuffle (task R12c). {pad: (net, F.Cu stub, via)}, as r13_sites().
# - U15.1 (U15's OE pin, DGND): its one via site west of the pin is within N-13's 0.6 mm of
#   PD2_COMP_TPC's run north-east (a panel net, laid early) and EVT_D14_CLAMP's beside it, so
#   R13 takes it into U15's body from its inner end, to a site clear of BARCODE_PI's fixed
#   run (x 112.8) and U15.2. Held from the start, the way moved EVT_D15_CLAMP, whose run up
#   U15's body it crosses, and the inputs' In2.Cu hops round U15 made +5V and DGND necks of
#   1.0 to 1.7 mm in every variant tried.
LATE_WAYS = {"U15.1": ("DGND", [(110.8, 81.075), (111.7, 81.075)], (111.7, 81.075))}
# Runs laid again last, in part (late_relay): (net, window): the net's copper of this stage
# that enters the window is taken up, and its two cut ends are joined again, held off
# LATE_WAYS, and with the In2.Cu crossing (an input's that had it) kept out of RELAY_IN2_KEEP.
# EVT_D15_CLAMP and RWD_CMD_CLAMP run north up U15's body, across U15.1's way. EVT_D15_CLAMP
# cannot be joined again on the outer layers alone; with In2.Cu anywhere in its area, its new
# run crossed under U15's west pins and left a +5V neck of 1.9 mm.
RELAY_IN2_KEEP = (105.5, 78.0, 113.5, 94.0)
# EVT_D10_CLAMP's In2.Cu hop via at (93.65, 84.05), between J10's pins 1 and 2 and 0.9 mm
# from EVT_D4_PI's hop via over BARCODE_PI's row, cut a 1 mm2 island of DGND off beside
# J10.2 (a DGND pin) on In1.Cu: its hop is laid again with no via in the box LATE_RELAY's
# third element gives. (net, window, [via keep boxes])
LATE_RELAY = [("EVT_D15_CLAMP", (110.6, 78.5, 112.5, 88.5), []),
              ("RWD_CMD_CLAMP", (110.6, 78.5, 112.5, 88.5), []),
              ("EVT_D10_CLAMP", (93.2, 83.6, 94.1, 84.5), [(91.0, 83.2, 94.5, 84.9)])]


def _in_box(q, box):
    return box[0] <= q[0] <= box[2] and box[1] <= q[1] <= box[3]


def _seg_hits(a, b, box, step=0.05):
    n = max(1, int(math.dist(a, b) / step))
    return any(_in_box((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n), box)
               for k in range(n + 1))


def late_relay(ctx, j, say=print):
    """LATE_RELAY: each run's part in its window is taken up and its two cut ends joined
    again, off LATE_WAYS and the run's via keeps. A run that cannot be (a cut without two
    ends, or no way) is put back as it was and fails the stage; and so does LATE_WAYS not
    free, 0.2 mm edge to edge, of this stage's other copper once the relays are done."""
    from hardware.gen.route.search import Copper, rect_area, route_connection
    from hardware.gen.route.stage import RouteResult
    keep_a, keep_v = [], []
    for net, pts, via in LATE_WAYS.values():
        a, v = _way_keeps(0.2, pts, via)
        keep_a += a
        keep_v += v
    for net, win, vkeeps in LATE_RELAY:
        r = ctx.result
        segs = [t for t in r.tracks if t["net"] == net]
        gone = [t for t in segs if any(_seg_hits(a, b, win)
                                       for a, b in zip(t["pts"], t["pts"][1:]))]
        if not gone:
            continue
        gone_v = [v for v in r.vias if v["net"] == net and _in_box(v["at"], win)]
        kept = [t for t in segs if t not in gone]
        kept_v = [v for v in r.vias if v["net"] == net and v not in gone_v]
        # the removed chain's two free ends (an end shared by two removed pieces is inside
        # it), each on its piece's layer
        tips = [(tuple(_r(c) for c in q), t["layer"]) for t in gone
                for q in (t["pts"][0], t["pts"][-1])]
        ends = sorted(e for e in set(tips) if sum(1 for f in tips if f[0] == e[0]) == 1)
        if len(ends) != 2:
            say(f"late relay: {net}: {len(ends)} cut ends {ends}; left as it is", flush=True)
            ctx.failed.setdefault(f"relay-{net}", []).append(f"{len(ends)} cut ends")
            continue
        snap = j.deep_snapshot()
        j.rip(net)
        r.tracks += [dict(t) for t in kept]
        r.vias += [dict(v) for v in kept_v]
        mine = RouteResult(stage=r.stage, name=r.name)
        mine.tracks, mine.vias = [dict(t) for t in kept], [dict(v) for v in kept_v]
        j.g.add_copper(mine)
        o = options(net, in2=net in j.in2_ok)
        (qa, la), (qb, lb) = ends
        h = 0.15
        src = Copper(net, layers=(la,), clip=(qa[0] - h, qa[1] - h, qa[0] + h, qa[1] + h))
        dst = Copper(net, layers=(lb,), clip=(qb[0] - h, qb[1] - h, qb[0] + h, qb[1] + h))
        avoid = list(o.get("avoid", [])) + j.avoid + [a for n, a in j.lanes if n != net] + keep_a
        if I2 in o.get("lays", ()):
            avoid.append(rect_area(*RELAY_IN2_KEEP, (I2,)))
        path = route_connection(j.g, net, [src], [dst], o.get("lays", (F, B)), avoid=avoid,
                                via_avoid=j.via_avoid + keep_v
                                + [_keep_box(b) for b in vkeeps],
                                layer_cost=o.get("layer_cost", {B: 3.0}),
                                max_pops=o.get("max_pops", MAX_POPS))
        if path is None:
            say(f"late relay: {net} cannot be joined again off LATE_WAYS; put back", flush=True)
            j.deep_restore(snap)
            ctx.failed.setdefault(f"relay-{net}", []).append("no way off LATE_WAYS")
            continue
        r.add_path(path)
        j.g.add_copper(r)
        mm = sum(math.dist(a, b) for t in path.tracks() for a, b in zip(t["pts"], t["pts"][1:]))
        say(f"late relay: {net}: {len(gone)} pieces in {win} laid again, {mm:.1f} mm, "
            f"{len(path.vias())} vias", flush=True)
    for key, (net, pts, via) in LATE_WAYS.items():
        hits = way_conflicts(ctx.result, net, pts, via)
        if hits:
            say(f"late relay: {key}'s way not free: {hits}", flush=True)
            ctx.failed.setdefault(f"way-{key}", []).extend(hits)


# ---- the corner under U11/U73 (task R13-corner, the user's decision of 2026-12-03) -------
# Three of R13's pads round U11, U73 and U10 could not all reach their planes past this stage's
# copper (task R13's report, rounds 3 to 6): C154.2 (DGND, U73's bypass) has one via site,
# south of it at (89.7, 165.05), in the one F.Cu gap under it; R113.1 (+3V3, PD1_COMP's 2.2 k
# pull-up) has no +3V3 fill within reach and needs that gap too, at any width; and its long way
# west (a 0.15 mm branch under an S-5/N-6 exception, 3439158, since dropped) walls C27.2
# (DGND, U10's bypass). In each order one of them was walled: stage 11's RWD_CMD_INTAN_BUF (F.Cu, y 165.75) and RWD_DLVR_INTAN_BUF (B.Cu,
# y 165.15 to 165.75, dodging the via site) closed the gap.
#
# So, last, the corner is negotiated (hardware/gen/route/negotiate.py, task N3): this stage's
# engine copper inside CORNER_WINDOW is taken up (cut at the window's edge; fixed copper, the
# TPC lanes and stage 10's PD2_COMP included, stays) and each net's pieces are joined again,
# routed together with an escape placeholder for each of the three pads:
# - C154.2 and C27.2: an F.Cu stub to a via inside DGND's In1.Cu fill (stage 12's way: its
#   copper 0.35 mm inside the fill, within CORNER_STUB of the pad);
# - R113.1: a route to R116.1 (+3V3, PD2_COMP's pull-up, 6 mm east, whose own way reaches the
#   +3V3 plane north of U73), at N-6's 0.4 mm if that converges, else at 0.2 mm
#   (CORNER_R113_WIDTHS).
# The group's copper is soft (each net may cross another's at a price); everything else is
# hard. When it converges the nets' paths are laid as this stage's copper (a net whose
# copper comes out where it was is put back as it was), and the escapes are R13's held ways:
# they must come out as CORNER_WAYS and R13_ROUTES say (else the stage fails, printing what
# it found). If it does not converge the copper is put back and the stage fails.
# The window is the smallest round C154.2, R113.1 and R116.1 that holds the copper in their
# way (task R13-corner's report: the brief's x 76-101, y 158-180 converges too, re-laying 14
# nets where this re-lays 4). C27.2's way is free once R113.1 goes east.
CORNER_WINDOW = (83.0, 159.0, 97.0, 168.0)
CORNER_MARGIN = 0.5            # the group's paths stay within the window grown by this
CORNER_PADS = ("C154.2", "R113.1", "C27.2")
CORNER_GROUP = "corner"
CORNER_STUB = 5.0              # an escape's stub (stage 12's STUB_MAX)
CORNER_FILL_MARGIN = 0.35      # an escape via's copper inside its plane's fill (stage 12's)
CORNER_FILL_STEP = 0.25
CORNER_R113_GOALS = ("R116.1",)
CORNER_R113_WIDTHS = (0.4, 0.2)
CORNER_ROUNDS = 40             # per constant set of negotiate()'s portfolio
CORNER_POPS = 600_000
CORNER_CUT = 0.06              # a cut end's terminal box, each side (a cell or two)
# What the negotiation found (task R13-corner), held for R13 as r13_sites() and R13_ROUTES say.
CORNER_WAYS = {"C154.2": ("DGND", [(89.7, 163.4), (89.7, 165.05)], (89.7, 165.05)),
               "C27.2": ("DGND", [(80.65, 177.2), (80.2, 176.75)], (80.2, 176.75))}
# R13's held routes (pad: (net, width, F.Cu points, via or None)): R113.1 to R116.1's pad.
R13_ROUTES = {"R113.1": ("+3V3", 0.4, [(87.0, 163.4), (89.4, 165.8), (90.0, 165.8),
                                       (93.05, 162.75), (93.05, 161.9)], None)}


def _clip_seg(a, b, w):
    """(t0, t1): the part of segment a-b inside the box w (Liang-Barsky), or None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - w[0]), (dx, w[2] - a[0]), (-dy, a[1] - w[1]), (dy, w[3] - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return None
    return (t0, t1) if t1 - t0 > 1e-9 else None


def _at(a, b, t):
    return (_r(a[0] + (b[0] - a[0]) * t), _r(a[1] + (b[1] - a[1]) * t))


def split_at(tracks, w):
    """(kept, gone): tracks split at the box w's edge; `kept` the polylines outside, `gone`
    the segments inside (two points each)."""
    kept, gone = [], []
    for t in tracks:
        cur = []
        pts = [tuple(q) for q in t["pts"]]
        for a, b in zip(pts, pts[1:]):
            c = _clip_seg(a, b, w)
            if c is None:
                cur = cur or [a]
                cur.append(b)
                continue
            t0, t1 = c
            if t0 > 1e-9:
                cur = cur or [a]
                cur.append(_at(a, b, t0))
            if len(cur) >= 2:
                kept.append(dict(t, pts=[list(q) for q in cur]))
            cur = []
            gone.append(dict(t, pts=[list(_at(a, b, t0)), list(_at(a, b, t1))]))
            if t1 < 1 - 1e-9:
                cur = [_at(a, b, t1), b]
        if len(cur) >= 2:
            kept.append(dict(t, pts=[list(q) for q in cur]))
    return kept, gone


def _pad_d(q, pad):
    x0, y0, x1, y1 = pad.bbox
    return math.hypot(max(x0 - q[0], 0.0, q[0] - x1), max(y0 - q[1], 0.0, q[1] - y1))


def _seg_seg_d(a, b, c, d):
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o = (orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b))
    if all(o) and (o[0] > 0) != (o[1] > 0) and (o[2] > 0) != (o[3] > 0):
        return 0.0
    return min(_seg_d(a, c, d), _seg_d(b, c, d), _seg_d(c, a, b), _seg_d(d, a, b))


def _touch(e, f) -> bool:
    """Whether two pieces of one net's copper touch: (kind, layer, geometry, half-width), kind
    "pad" (a Pad), "seg" ((a, b) on its layer) or "via" (its centre, every layer)."""
    if e[0] > f[0]:
        e, f = f, e
    k = (e[0], f[0])
    tol = 0.005
    if k == ("pad", "pad"):
        return False
    if k == ("pad", "seg"):
        a, b = f[2]
        n = max(1, int(math.dist(a, b) / 0.05))
        return f[1] in e[2].layers and min(
            _pad_d((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n), e[2])
            for i in range(n + 1)) <= f[3] - tol
    if k == ("pad", "via"):
        return _pad_d(f[2], e[2]) <= f[3] - tol
    if k == ("seg", "seg"):
        return e[1] == f[1] and _seg_seg_d(*e[2], *f[2]) <= e[3] + f[3] - tol
    if k == ("seg", "via"):
        return _seg_d(f[2], *e[2]) <= e[3] + f[3] - tol
    return math.dist(e[2], f[2]) <= e[3] + f[3] - tol


def _net_pieces(net, results, pads) -> list:
    out = []
    for r in results:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if t["net"] == net:
                out += [("seg", t["layer"], (tuple(a), tuple(b)), t["width"] / 2)
                        for a, b in zip(t["pts"], t["pts"][1:])]
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            if v["net"] == net:
                out.append(("via", None, tuple(v["at"]), v["size"] / 2))
    out += [("pad", None, p, 0.0) for p in pads if p.net == net]
    return out


def _cut_ends(net, kept, gone, gone_v) -> dict:
    """{piece index: {(point, layer or None)}}: for each piece of the net's kept copper (by
    its lowest index, joined as KiCad joins), where the copper taken up touched it."""
    root = list(range(len(kept)))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i
    for i, e in enumerate(kept):
        for k in range(i + 1, len(kept)):
            if _touch(e, kept[k]):
                root[find(i)] = find(k)
    taken = [("seg", t["layer"], (tuple(t["pts"][0]), tuple(t["pts"][1])), t["width"] / 2)
             for t in gone if t["net"] == net]
    taken += [("via", None, tuple(v["at"]), v["size"] / 2) for v in gone_v if v["net"] == net]
    def dist(q, e):
        return (_pad_d(q, e[2]) if e[0] == "pad" else math.dist(q, e[2]) if e[0] == "via"
                else _seg_d(q, *e[2]))
    cuts = {}
    for g in taken:
        for i, e in enumerate(kept):
            if not _touch(g, e):
                continue
            # where they touch: the point of the taken piece nearest the kept one (a crossing's
            # point, a run's end on a track, a via's centre), which lies in both
            if g[0] == "via":
                pts = [g[2]]
            else:
                (ax, ay), (bx, by) = g[2]
                n = max(1, int(math.dist(g[2][0], g[2][1]) / 0.01))
                pts = [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n + 1)]
            # (inside a pad, the point nearest its centre: a pad's corners are rounded)
            q = min(pts, key=lambda z: (round(dist(z, e), 4),
                                        math.dist(z, e[2].at) if e[0] == "pad" else 0.0))
            lay = g[1] if g[0] == "seg" else (e[1] if e[0] == "seg" else None)
            cuts.setdefault(find(i), set()).add((tuple(_r(c) for c in q), lay))
    return {k: cuts[k] for k in sorted(cuts)}


def corner_fill_avoid(fill, cx, cy, half):
    """via_avoid areas round (cx, cy): every raster cell where a via's copper would not lie
    CORNER_FILL_MARGIN inside `fill` (its centre and eight points round it), one rectangle per
    run of such cells in a row, and the frame beyond the raster (stage 12's fill_avoid)."""
    import numpy as np
    from hardware.gen.route.search import rect_area
    step = CORNER_FILL_STEP
    n = int(math.ceil(half / step))
    xs = cx + step * np.arange(-n, n + 1)
    ys = cy + step * np.arange(-n, n + 1)
    gx, gy = np.meshgrid(xs, ys)
    rings = []
    for poly in fill:
        for ring in poly:
            a = np.asarray(ring, dtype=float)
            if not (a[:, 0].max() < cx - half - 1 or a[:, 0].min() > cx + half + 1
                    or a[:, 1].max() < cy - half - 1 or a[:, 1].min() > cy + half + 1):
                rings.append(a)

    def inside(px, py):
        out = np.zeros(px.shape, dtype=bool)
        for a in rings:
            ax, ay = a[:, 0], a[:, 1]
            bx, by = np.roll(ax, -1), np.roll(ay, -1)
            for k in range(len(a)):
                c = (ay[k] > py) != (by[k] > py)
                if not c.any():
                    continue
                with np.errstate(divide="ignore", invalid="ignore"):
                    xi = ax[k] + (py - ay[k]) * (bx[k] - ax[k]) / (by[k] - ay[k])
                out ^= c & (px < xi)
        return out
    ok = inside(gx, gy)
    m = CORNER_FILL_MARGIN
    for k in range(8):
        a = 2 * math.pi * k / 8
        ok &= inside(gx + m * math.cos(a), gy + m * math.sin(a))
    h = step / 2
    out = []
    for j, y in enumerate(ys):
        i = 0
        while i < len(xs):
            if ok[j, i]:
                i += 1
                continue
            k = i
            while k + 1 < len(xs) and not ok[j, k + 1]:
                k += 1
            out.append(rect_area(xs[i] - h, y - h, xs[k] + h, y + h, (F, B)))
            i = k + 1
    x0, y0, x1, y1 = xs[0] - h, ys[0] - h, xs[-1] + h, ys[-1] + h
    out += [rect_area(-1.0, -1.0, 431.0, y0, (F, B)), rect_area(-1.0, y1, 431.0, 241.0, (F, B)),
            rect_area(-1.0, y0, x0, y1, (F, B)), rect_area(x1, y0, 431.0, y1, (F, B))]
    return out


def _cells(tracks, vias) -> set:
    """A set that two copper layouts share only if they lie alike: each track sampled every
    0.05 mm on its layer (and its width), each via."""
    out = set()
    for t in tracks:
        for a, b in zip(t["pts"], t["pts"][1:]):
            n = max(1, int(round(math.dist(a, b) / 0.05)))
            out |= {(t["layer"], t["width"], _r(a[0] + (b[0] - a[0]) * k / n),
                     _r(a[1] + (b[1] - a[1]) * k / n)) for k in range(n + 1)}
    return out | {("via", _r(v["at"][0]), _r(v["at"][1])) for v in vias}


def corner(ctx, j, held_corner=(), say=print) -> bool:
    """The corner's negotiation (the comment above CORNER_WINDOW). True if it converged."""
    from hardware.gen.route import plane_necks
    from hardware.gen.route.negotiate import Connection, negotiate
    from hardware.gen.route.search import Copper, ViaSite, rect_area
    from hardware.gen.route.stage import RouteResult, prune_dangling
    t0 = time.time()
    r, g, W = ctx.result, j.g, CORNER_WINDOW
    P = {p.key: p for p in g.pads}
    # DGND's fill on In1.Cu as the board stands (the escapes' vias stand inside it)
    pruned, _ = prune_dangling(r, g.pads, existing=list(ctx.earlier) + [ctx.obstacles])
    fill = plane_necks.fills(placed_board(ctx), list(ctx.earlier) + [pruned], ["DGND:In1.Cu"])
    fill = fill["DGND:In1.Cu"]
    nets = sorted({t["net"] for t in r.tracks if t["net"] not in R13_NETS and any(
        _clip_seg(tuple(a), tuple(b), W) for a, b in zip(t["pts"], t["pts"][1:]))}
        | {v["net"] for v in r.vias if v["net"] not in R13_NETS and _in_box(v["at"], W)})
    say(f"corner: {nets} in {W}", flush=True)
    snap = j.deep_snapshot()
    mine = [t for t in r.tracks if t["net"] in nets]
    kept, gone = split_at(mine, W)
    gone_v = [v for v in r.vias if v["net"] in nets and _in_box(v["at"], W)]
    orig = {n: ([dict(t) for t in r.tracks if t["net"] == n],
                [dict(v) for v in r.vias if v["net"] == n]) for n in nets}
    r.tracks[:] = [t for t in r.tracks if t["net"] not in nets] + kept
    r.vias[:] = [v for v in r.vias if v not in gone_v]
    # (as Joiner.rip does, this also drops the board's plated pad holes of the group's nets,
    # which re-adding the route results never restores: harmless here, since no such pad lies
    # in CORNER_WINDOW, and it weakens only same-net hole-to-hole checks on the grid used after
    # the corner; DRC checks the board. The corner review's M-3.)
    g.objs[:] = [o for o in g.objs if not (o.netname in nets and
                                           o.kind in ("track", "via", "hole"))]
    g._added = {k for k in g._added if k[1] not in nets}
    g._arr = None
    back = RouteResult(stage=r.stage, name=r.name)
    back.fixed = [f for f in r.fixed if (f.get("track") or f.get("via"))["net"] in nets]
    back.tracks = [t for t in r.tracks if t["net"] in nets]
    back.vias = [v for v in r.vias if v["net"] in nets]
    g.add_copper(back)
    for e in ctx.earlier:
        d = e.as_dict()
        if any(t["net"] in nets for t in d["tracks"]) or any(v["net"] in nets for v in d["vias"]):
            g.add_copper(e)
    say(f"corner: took up {len(gone)} pieces "
        f"({sum(math.dist(*t['pts']) for t in gone):.1f} mm) and {len(gone_v)} vias", flush=True)
    lifted = set(held_corner)
    avoid0 = [a for a in j.avoid if a not in lifted]
    within = [rect_area(W[0] - CORNER_MARGIN, W[1] - CORNER_MARGIN, W[2] + CORNER_MARGIN,
                        W[3] + CORNER_MARGIN, (F, B))]
    conns, ends_of = [], {}
    for net in nets:
        pieces = _net_pieces(net, list(ctx.earlier) + [r], g.pads)
        cuts = _cut_ends(net, pieces, gone, gone_v)
        comps = list(cuts)
        if len(comps) < 2:
            continue
        joined, edges = [comps[0]], []
        while len(joined) < len(comps):       # nearest piece next (a spanning tree)
            best = None
            for c2 in comps:
                if c2 in joined:
                    continue
                for c1 in joined:
                    d = min(math.dist(p[0], q[0]) for p in cuts[c1] for q in cuts[c2])
                    if best is None or d < best[0]:
                        best = (d, c1, c2)
            joined.append(best[2])
            edges.append(best)

        def terms(c):
            # the cut end itself (a few cells round it, all inside the kept copper), not the
            # net's copper round it: that would take in the group's other paths of the net,
            # soft and laid again each round, and a path could end on one that then moves
            h = CORNER_CUT
            return tuple(rect_area(q[0] - h, q[1] - h, q[0] + h, q[1] + h,
                                   (lay,) if lay else (F, B))
                         for q, lay in sorted(cuts[c], key=lambda z: (z[0], z[1] or "")))
        o = options(net)
        kw = {"avoid": list(o.get("avoid", [])) + avoid0 + [a for n, a in j.lanes if n != net],
              "via_avoid": list(j.via_avoid), "within": within, "max_pops": CORNER_POPS}
        for k in ("layer_cost", "prefer"):
            if k in o:
                kw[k] = o[k]
        for i, (d, c1, c2) in enumerate(edges):
            conns.append(Connection(f"{net}#{i}", net, terms(c1), terms(c2), (F, B),
                                    tuple(sorted(kw.items()))))
            ends_of[f"{net}#{i}"] = (sorted(cuts[c1], key=lambda z: (z[0], z[1] or "")),
                                     sorted(cuts[c2], key=lambda z: (z[0], z[1] or "")))
    esc = []
    for key in CORNER_PADS:
        p = P[key]
        if key == "R113.1":
            continue
        x0, y0, x1, y1 = p.bbox
        half = CORNER_STUB + max(x1 - x0, y1 - y0) / 2 + 0.5
        kw = {"allow_via": False, "width": 0.2, "avoid": avoid0,
              "via_avoid": list(j.via_avoid) + corner_fill_avoid(fill, p.at[0], p.at[1], half),
              "within": [rect_area(p.at[0] - half, p.at[1] - half, p.at[0] + half,
                                   p.at[1] + half, (F, B))],
              "max_pops": CORNER_POPS}
        esc.append(Connection(f"esc:{key}", p.net, (p,), (ViaSite(),), (F,),
                              tuple(sorted(kw.items()))))
    neg = None
    for w113 in CORNER_R113_WIDTHS:
        kw = {"width": w113, "avoid": avoid0, "via_avoid": list(j.via_avoid), "within": within,
              "max_pops": CORNER_POPS}
        p = P["R113.1"]
        cc = esc + [Connection("esc:R113.1", p.net, (p,), tuple(P[k] for k in CORNER_R113_GOALS),
                               (F, B), tuple(sorted(kw.items())))] + conns
        t1 = time.time()
        neg = negotiate(g, cc, group=CORNER_GROUP, max_rounds=CORNER_ROUNDS, line_bias=0.0)
        say(f"corner: R113.1 at {w113} mm: "
            f"{'converged' if neg.converged else neg.stop}"
            f"{'' if neg.complete or not neg.converged else ' but hard-blocked'}, "
            f"{neg.attempts}, {time.time() - t1:.0f} s", flush=True)
        for rl in neg.rounds:
            say(f"  round {rl.round}: {rl.contested_cells} contested cells, {rl.vias} vias, "
                f"{rl.length_mm:.1f} mm", flush=True)
        for c in cc:
            g.remove_soft(CORNER_GROUP, c.net, c.key)
        # complete, not only converged: a hard-blocked connection (an escape or a re-join no
        # search reaches, soft copper ignored) contests nothing and is missing from neg.paths
        # (the corner review's I-2); that width fails, and the next is tried
        if neg.complete:
            break
        say(f"corner: contested {[(k, len(c)) for k, c in neg.contested]}", flush=True)
        say(f"corner: walled by {neg.blockers}; hard-blocked {neg.hard_blocked}", flush=True)
    if not neg.complete:
        j.deep_restore(snap)
        ctx.failed["corner"] = [f"no convergence: {[(k, len(c)) for k, c in neg.contested]}",
                                f"walled by {neg.blockers}",
                                f"hard-blocked {neg.hard_blocked}"]
        return False
    ctx.corner = neg
    # the escapes are R13's ways: as held (CORNER_WAYS, R13_ROUTES), or the stage fails
    for key in CORNER_PADS:
        path = neg.paths[f"esc:{key}"]
        tr = path.tracks()
        pts = [tuple(q) for t in tr for q in t["pts"]]
        pts = [q for k, q in enumerate(pts) if k == 0 or q != pts[k - 1]]
        if key in CORNER_WAYS:
            got = (path.net, pts, tuple(path.cells[-1][1:]))
            want = CORNER_WAYS[key]
            same = got[0] == want[0] and got[1] == [tuple(q) for q in want[1]] and \
                got[2] == tuple(want[2])
        else:
            got = (path.net, tr[0]["width"] if tr else None, pts,
                   tuple(path.vias()[0]["at"]) if path.vias() else None)
            want = R13_ROUTES[key]
            same = (got[0], got[1], got[2], got[3]) == (want[0], want[1],
                                                       [tuple(q) for q in want[2]], want[3]) \
                and all(t["layer"] == F for t in tr)
        say(f"corner: {key}'s way {got}" + ("" if same else f", held as {want}: NOT THE SAME"),
            flush=True)
        if not same:
            ctx.failed[f"corner-way-{key}"] = [f"found {got}, held {want}"]
    # the nets' paths are this stage's copper; a net that comes out where it was goes back
    new = {}
    for c in conns:
        new.setdefault(c.net, []).append(neg.paths[c.key])
    for net in nets:
        paths = new.get(net, [])
        tr = [t for t in r.tracks if t["net"] == net]
        vi = [v for v in r.vias if v["net"] == net]
        now = _cells(tr + [t for p in paths for t in p.tracks()],
                     vi + [v for p in paths for v in p.vias()])
        if now == _cells(*orig[net]):
            r.tracks[:] = [t for t in r.tracks if t["net"] != net] + orig[net][0]
            r.vias[:] = [v for v in r.vias if v["net"] != net] + orig[net][1]
            say(f"corner: {net} as it was", flush=True)
            continue
        for p in paths:
            r.add_path(p)
        # each path's ends to the cut ends they stopped short of (a terminal is the cells
        # within CORNER_CUT of a cut end, so a path may end a grid step off it, inside the
        # copper, which KiCad joins but the judge's graph does not)
        for c in conns:
            if c.net != net:
                continue
            p = neg.paths[c.key]
            for cell, cuts in ((p.cells[0], ends_of[c.key][0]), (p.cells[-1], ends_of[c.key][1])):
                lay, x, y = cell
                q = min(cuts, key=lambda z: math.dist(z[0], (x, y)))[0]
                # (outside negotiate's legality check, by construction legal: at most
                # 3 x CORNER_CUT long, on the net's own copper, between two centres the
                # negotiation and the kept copper already hold clear; DRC checks the board.
                # The corner review's M-4.)
                if 1e-6 < math.dist(q, (x, y)) <= 3 * CORNER_CUT:
                    r.add_track(net, lay, p.width, [[_r(x), _r(y)], [q[0], q[1]]])
        mm = sum(math.dist(a, b) for p in paths for t in p.tracks()
                 for a, b in zip(t["pts"], t["pts"][1:]))
        say(f"corner: {net} laid again, {mm:.1f} mm, {sum(len(p.vias()) for p in paths)} vias",
            flush=True)
    g.add_copper(r)
    say(f"corner: {time.time() - t0:.0f} s", flush=True)
    return True


def way_conflicts(result, net, pts, via, gap=CLEAR) -> list:
    """The nets of `result`'s copper (tracks, vias, fixed) other than `net` within `gap`,
    edge to edge, of a way's 0.2 mm F.Cu stub `pts` or its via (every layer)."""
    d = result.as_dict()
    tracks = d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]
    vias = d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]
    items = [(F, a, b, 0.1) for a, b in zip(pts, pts[1:])] + [(None, via, via, VIA_R)]
    hits = set()

    def dist(a, b, c, e):                # segment to segment, by 0.05 mm samples of a-b
        n = max(1, int(math.dist(a, b) / 0.05))
        return min(_seg_d((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n), c, e)
                   for k in range(n + 1))
    for layer, a, b, h in items:
        for t in tracks:
            if t["net"] == net or (layer and t["layer"] != layer):
                continue
            if any(dist(a, b, c, e) - h - t["width"] / 2 < gap - 1e-6
                   for c, e in zip(t["pts"], t["pts"][1:])):
                hits.add(t["net"])
        for v in vias:
            if v["net"] != net and dist(a, b, v["at"], v["at"]) - h - v["size"] / 2 < gap - 1e-6:
                hits.add(v["net"])
    return sorted(hits)


# The planes' integrity (the controller's ruling, task R12 fix round 1): on +5V, +3V3 and
# DGND no piece of NECK_PIECE_MM2 (the judge's 5 mm2) or more may hang on the rest by a neck
# under 2.0 mm, measured as the judge measures (plane_necks: erosion in 0.1 mm steps). A piece
# that splits off at an erosion of 2.0 mm hangs by a neck under 2.0, so the stage fails on any
# split at 2.0 or less; the splits at 2.5 (necks of 2.0 to 2.5 mm) are listed, not failed.
NECK_NETS = ("+5V:In2.Cu", "+3V3:In2.Cu", "DGND:In1.Cu")
NECK_FLOOR = 2.0


def placed_board(ctx) -> Path:
    """The placed board this stage routes on: the driver's (ctx.placed, the generator's board in
    the build directory), refused unless it is the board ctx.obstacles was extracted from (its
    placement_sha256), so that the planes are never measured on another placement. A caller
    outside the driver (a test) gives it a ctx with `placed` and `obstacles` of its own."""
    import hashlib
    placed = Path(ctx.placed)
    sha = hashlib.sha256(placed.read_bytes()).hexdigest()
    if sha != ctx.obstacles["placement_sha256"]:
        raise RuntimeError(f"{placed} (sha256 {sha[:12]}) is not the placement the obstacles "
                           f"were extracted from ({ctx.obstacles['placement_sha256'][:12]})")
    return placed


def plane_check(ctx, say=print) -> list:
    """Measure NECK_NETS on the placed board with the earlier stages and this stage's copper
    as the driver will write it (pruned of dangling copper, as route_breakout.search prunes
    it). Logs every split up to 2.5 mm; returns [(NET:LAYER, width, pieces)] at NECK_FLOOR
    or less."""
    from hardware.gen.route import plane_necks
    from hardware.gen.route.stage import prune_dangling
    pruned, _ = prune_dangling(ctx.result, ctx.grid.pads,
                               existing=list(ctx.earlier) + [ctx.obstacles])
    got = plane_necks.measure(placed_board(ctx), list(ctx.earlier) + [pruned], list(NECK_NETS))
    ctx.necks = got
    bad = []
    for spec in NECK_NETS:
        splits = got[spec]["splits"]
        say(f"plane {spec}: " + ("no neck under 2.5 mm" if not splits else
                                  f"first split at {splits[0]['width']} mm"), flush=True)
        for sp in splits:
            for pc in sp["pieces"]:
                say(f"  neck under {sp['width']} mm: {pc['mm2']} mm2 at {pc['box']}, joined at "
                    f"{pc['necks']}", flush=True)
            if sp["width"] <= NECK_FLOOR + 1e-9:
                bad.append((spec, sp["width"], sp["pieces"]))
        # and one island (the stage test holds the judge's count to 1): a piece under
        # NECK_PIECE_MM2 cut off whole is no neck, but it is an island (task R12c)
        isl = got[spec].get("islands", [])
        if len(isl) > 1:
            say(f"plane {spec}: {len(isl)} islands {isl[1:]}", flush=True)
            bad.append((spec, 0.0, isl[1:]))
    return bad
