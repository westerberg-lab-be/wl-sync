"""Stage 11 (rev B, task 11c): the remaining digital nets, routing-brief §3 step 11 (K-32 to
K-37, G-23): J7's buffered outputs and header nets, J3's escapes, the inputs from J3's clamps to
the input buffers and on to the LED-driver pairs, the pairs' outputs to the optocouplers' LED
sides, and every other net that is not a rail, a ground or the fan pair (R13's: the
controller's ruling on scope, 2026-11-29).

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm
of an SMD pad (N-16); every track 0.2 mm (Default) or its class's width; N-13's 0.6 mm round
every panel net is the engine's, from the rules; nothing crosses stage 7's walls; no via in
stage 9's NO_VIA areas; stage 10's PROTECT_WAYS and this stage's PROTECT ways are held free.
Every figure below is an offset from a placed pad (placed.py), not a board coordinate.

HAND-PLANNED (fixed()):
- The three buffer pairs U8/U70, U9/U71 and U10/U72 (K-33): rev A's in-body construction
  (Pair), moved as a body with each pair's U_a (rev A's frame, x from U_a's pin 11; ruling
  108 found it DRC-clean on the re-spaced placement). Each paralleled output's two legs are
  equal by construction: an F.Cu stub from each pad to a via, B.Cu between, the junction
  via on the row; the LED branch leaves through U_a's body to the pair's north or south
  edge. Each input leaves U_a through its gap or body channel and taps its U_b pad from the
  inner end through U_b's body, to the pair's edge.
- U11 and U73 (u11()): U11's west column leaves under N-13's extended exemption, panel
  pads' neighbours on opposite sides (s10 U11_FAN): the four J3 outputs (15 to 18) by F.Cu
  stubs to vias U11_FAN_DX either side of the column (the ways s10.u11_fanout finds), then
  B.Cu north out of U11's courtyard to their own rows (TPC_ROW0, TPC_PITCH apart), where the
  engine takes each on. K-33's two pairs (ruling 117): PD2_COMP_BUF (U11.11, U73.17) and
  PD1_COMP_BUF (U11.12, U73.18) each run east on B.Cu along their own U11 row to a via in
  U73's body, which U73's pin reaches on F.Cu up the body, PD2's inside PD1's; each
  junction is placed where its two legs are equal.

THE ENGINE (route(ctx)), in groups, each connection from the net's pads and copper to its
next pad, nearest first:
1. J7's legs, in J7 pin-x order (task 11b's probe: all 23 close in that order on stages 2 to
   10), RWD_WIT_CLAMP last (task 11's KRT report: kept off the fast nets);
2. J3's escapes to their series resistors (In2.Cu only inside stage 2's J3 field);
3. each input's clamp chain (ruling 114 (e)): every input-buffer pin to its pulldown, then
   every pulldown to its diode, then every diode to its series resistor, each pass shortest
   first (rulings 110 to 113 place the chains in rows that do not cross);
4. each input from its clamp end to its pair's pins;
5. U11's J3 outputs from their rows (In2.Cu only inside the J3 field);
6. K-33's LED branches at U11 from their junctions;
7. the rest, shortest net first.
Then the escape probe of stages 4 to 10 (escape.probe_near) over every later stage's pad
round this stage's copper (PROTECT's ways, found walled in development, are reserved from
the start), U11's fan-out probe for the pins stage 12 takes (U11_R13), and plane_check().

COMPLETE: every net the stage touches; no rail, ground or fan net is touched (R13's).
DUE: N-4 and K-33 (the R12 row).
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import placed  # noqa: E402

STAGE = 11
NAME = "remaining-digital"
DUE = ["N-4", "K-33"]

F, B, I1, I2 = "F.Cu", "B.Cu", "In1.Cu", "In2.Cu"
W = 0.2
VIA = {"size": 0.6, "drill": 0.3}


def _r(v):
    v = round(float(v), 4)
    return 0.0 if v == 0 else v


def _t(net, *pts, layer=F, width=W):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


# ---- the buffer pairs (K-33) ---------------------------------------------------------------
# Rev A's in-body construction, in rev A's frame: U_a's output pads' centre column at XO_A
# (pins 11 to 18 at rows y0 + 0.65 r), its input column XI_A, U_b's XO_B and XI_B. Rev B
# moves each pair as a body: every x below is offset by U_a's pin 11's placed x - XO_A, every
# row is U_a's pin 11's placed y + 0.65 r.
XO_A, XI_A, XO_B, XI_B = 81.1, 86.9, 90.1, 95.9
STUB_A, STUB_B = 80.45, 90.75      # each output stub's start, inside its pad's outer end
# (U_a's via x, U_b's via x, the junction x) per output row: the two legs equal
ROW = [(78.95, 91.37, 84.72), (77.95, 91.87, 84.22), (78.95, 91.37, 84.72),
       (77.85, 91.87, 84.12), (78.85, 91.37, 84.62), (79.35, 91.87, 85.62),
       (78.85, 91.37, 84.62), (79.35, 91.87, 85.62)]
LED_CH = (83.35, 82.95, 82.55, 82.15)                 # LED channels, nearest the end first
GAP_CH = (87.96, 88.505, 89.05)                       # input channels in the gap
BODY_CH = 85.35                                       # input channel in U_a's body
UB_CH = (92.65, 93.2, 93.75, 94.3)                    # input channels in U_b's body
TOP_DY, BOT_DY = -0.725, 0.6       # the channels' ends, off the first and last rows (0, 9)
# Rev A's staggered LED-branch fan-out (b27d0ff), in rev A's frame: each output's branch
# leaves U_a's body along its LED channel and turns TURN_PITCH past the previous one's turn,
# the westmost channel first, to a via: north (rows 0 to 3) west to NORTH_VX, south (rows 4 to
# 7) east to SOUTH_VX. The south strip is kept clear of parts (ruling 116, gen_breakout_pcb's
# _exit_strip(), whose EXIT_SOUTH is BOT_DY less half a pad, three turns and a via's radius).
TURN_PITCH = 0.8
NORTH_VX, SOUTH_VX = 80.0, 84.2
# Rev B: U10's south channels are closed in. Stage 6's BARCODE_BUF crosses under them on
# B.Cu (y 163.0, 0.725 mm south of U10's last row), C153 stands east of them (its DGND pad
# from x 89.25), H10's keep-out (3.6 mm round (84, 166)) west and C27 south: no via fits
# there, three turns 0.8 mm apart. So U10's south branches end, as task 11d's did, at the
# channels' ends with no via (rev A left EVT_STROBE_BUF's without one too, NO_BRANCH_VIA),
# and are taken on F.Cu from there.
NO_SOUTH_FAN = frozenset(["U10"])


class Pair:
    """One LED-driver pair's fixed copper and the points the engine continues from."""

    def __init__(self, a, b, outs, ins):
        x, y = placed.at(f"{a}.11")
        self.dx = x - XO_A
        self.y = [_r(y + 0.65 * k) for k in range(10)]
        self.a, self.b, self.outs, self.ins = a, b, outs, ins
        self.copper, self.exits = [], {}
        self.exit_lays = {}     # (net, exit): the layers it is taken on, where not every one

    def X(self, v):
        return _r(v + self.dx)

    def exit(self, net, x, y, lays=None):
        self.exits.setdefault(net, []).append((_r(x), _r(y)))
        if lays:
            self.exit_lays[(net, (_r(x), _r(y)))] = lays

    def build(self):
        y, X = self.y, self.X
        top, bot = y[0] + TOP_DY, y[9] + BOT_DY
        for r, net in sorted(self.outs.items()):
            xa, xb, xj = (X(v) for v in ROW[r])
            yr = y[r]
            self.copper += [_t(net, (X(STUB_A), yr), (xa, yr)), _v(net, xa, yr),
                            _t(net, (xa, yr), (xj, yr), layer=B),
                            _t(net, (xj, yr), (xb, yr), layer=B), _v(net, xb, yr),
                            _t(net, (X(STUB_B), yr), (xb, yr)), _v(net, xj, yr)]
            # the LED branch: along its channel out of the body, then a staggered turn to a via
            if r < 4:                       # north: row 3, the westmost channel, turns first
                ch, h, vx = X(LED_CH[r]), top - TURN_PITCH * (3 - r), X(NORTH_VX)
            elif self.a in NO_SOUTH_FAN:    # south, closed in: the channel's end, no via
                ch = X(LED_CH[7 - r])
                pts = [(xj, yr), (ch, yr), (ch, bot)]
                self.copper.append(_t(net, *pts))
                self.exit(net, *pts[-1])
                continue
            else:                           # south: row 4, the westmost, turns last
                ch, h, vx = X(LED_CH[7 - r]), bot + TURN_PITCH * (7 - r), X(SOUTH_VX)
            pts = [(xj, yr), (ch, yr), (ch, _r(h)), (vx, _r(h))]
            self.copper += [_t(net, *pts), _v(net, *pts[-1])]
            # taken on from the via on the layers its branch does not arrive on (rev A's
            # exit_layers()), so that the via is used on two layers, not joined on F.Cu alone
            self.exit(net, *pts[-1], lays=(B, I2))
        for r, net in sorted(self.ins.items()):
            yr = y[r]
            if r in (1, 2, 3):
                ch = X(GAP_CH[r - 1])
                pts = [(X(XI_A + 0.65), yr), (ch, yr), (ch, top)]
            elif r in (5, 6, 7):
                ch = X(GAP_CH[7 - r])
                pts = [(X(XI_A + 0.65), yr), (ch, yr), (ch, bot)]
            elif r == 4:
                pts = [(X(XI_A - 0.65), yr), (X(BODY_CH), yr), (X(BODY_CH), top)]
            else:
                pts = [(X(XI_A - 0.65), yr), (X(BODY_CH), yr), (X(BODY_CH), bot)]
            self.copper.append(_t(net, *pts))
            self.exit(net, *pts[-1])
        # each input's U_b pad from its inner end, through U_b's body, rows 1-3 north and
        # 5-8 south, nested; a net on two rows (U10's STIM_TRIG_CLAMP) and row 4 have none
        vals = list(self.ins.values())
        for r, net in sorted(self.ins.items()):
            if vals.count(net) > 1 or r == 4:
                continue
            yr = y[r]
            ch, end = (X(UB_CH[4 - r]), top) if r < 4 else (X(UB_CH[r - 5]), bot)
            pts = [(X(XI_B - 0.65), yr), (ch, yr), (ch, end)]
            self.copper.append(_t(net, *pts))
            self.exit(net, *pts[-1])
        return self


def _evt(k, kind):
    return f"EVT_D{k}_{kind}"


def _pair_nets(a, b):
    """{row: net} of a pair's outputs (pin 11 + r, rows 0-7) and inputs (pin 10 - r, rows
    1-8), from the placed pads' nets; a pin on neither part's net (no connect) or a ground is
    left out."""
    def net(ref, n):
        return placed.pad(f"{ref}.{n}").net
    outs, ins = {}, {}
    for r in range(8):
        n = net(a, 11 + r)
        if n == net(b, 11 + r) and not n.startswith("unconnected"):
            outs[r] = n
    for r in range(1, 9):
        n = net(a, 10 - r)
        if n == net(b, 10 - r) and n not in ("DGND",):
            ins[r] = n
    return outs, ins


PAIRS = (("U8", "U70"), ("U9", "U71"), ("U10", "U72"))


def pairs():
    return [Pair(a, b, *_pair_nets(a, b)).build() for a, b in PAIRS]


# ---- U11 and U73 -----------------------------------------------------------------------------
# U11's west column (pins 11 to 20, rows 0.65 apart): PD2_COMP_BUF (11), PD1_COMP_BUF (12),
# RHS_STIM_OUT_BUF (13, 14) by ruling 117 (the order of U61's LED pins), the four J3 outputs (15 to 18, panel nets), DGND (19, stage 12's)
# and +5V (20). N-13's 0.6 mm holds between two U11 nets' tracks; only a U11 pad against its
# own fan-out inside the courtyard is exempt (.kicad_dru, task R12), so each stub starts
# U11_IN_PAD inside its pad's end on the side it leaves, and the panel pins' neighbours leave
# on opposite sides (s10 U11_FAN): 15 and 17 west, 16 and 18 east, 13 and 14 east.
U11_IN_PAD = 0.2           # each stub's start, inside its pad's end
U11_FAN_DX = 1.55          # the J3 outputs' vias, from the pad centres (s10.u11_fanout's ways)
TPC_JOG = 1.1              # 17's run north, west of 15's via; 18's, west of 16's
TPC_ROW0 = -4.675          # the northmost J3 output's row, off U11.11's row (y 125.9)
TPC_PITCH = 0.8            # the rows north of U11, N-13's 0.6 mm between them
# K-33 at U11/U73 (ruling 117): PD2_COMP_BUF on U11's first row and PD1_COMP_BUF on its
# second, U73's 17 and 18 on its seventh and eighth. Each leaves U11 east to a via in the
# body and runs east on B.Cu along its own row to a via in U73's body, which U73's pin
# reaches on F.Cu, east from its pad and north up the body: PD2 inside (U73_BODY_DX east of
# the west column's inner end), PD1 outside it (U73_NEST_DX further east), so neither crosses
# the other. Each junction is where its two legs are equal.
PD2_A_DX = 2.6             # PD2_COMP_BUF's via east of its U11 pin's centre (U11's body)
PD1_A_DX = 3.15            # PD1_COMP_BUF's, east of its own (0.85 mm from PD2's)
U73_BODY_DX = 0.75         # PD2's U73 via, east of the west column's inner end
U73_NEST_DX = 0.65         # PD1's, east of PD2's
TPC_PINS = {"RHS_STIM_OUT_TPC": 15, "ACC_TRIG_TPC": 16, "PD2_COMP_TPC": 17,
            "PD1_COMP_TPC": 18}
TPC_ORDER = ("PD2_COMP_TPC", "RHS_STIM_OUT_TPC", "PD1_COMP_TPC", "ACC_TRIG_TPC")  # west first


# ---- the LED lanes (ruling 121) ---------------------------------------------------------------
# Before anything else, this stage lays each optocoupler's LED anode link (odd pin to its LED
# resistor, F.Cu) and each LED output's lane: the way out of its optocoupler's even pin
# (escape.way(): an F.Cu stub to a via site within LANE_MAX), with its via. The LED resistors
# stand about a pin row south of their anodes, so each anode link crosses the next even pin's
# row on F.Cu, and an even pin can only leave by a via in the column's gap (task 11f). The
# outputs then come to those vias on B.Cu: F.Cu is kept out of the corridor (corridor()) for
# every net but the ones that end there.
LANE_MAX = 5.0             # escape.way()'s bound, as task 11f's trial laid 20 of 20
CORR_WEST = 1.5            # the corridor, west of the optocouplers' LED-side pads' centres
CORR_EAST = 2.0            # east of the LED column's courtyards
CORR_NS = 4.0              # north and south of the optocouplers' courtyards


def led_column():
    """(the LED resistors, the optocouplers they serve): the placement check's LED column."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import check_breakout_placement as chk
    g = chk.ORDERED_GROUPS["LED column"]
    return tuple(g["parts"]), tuple(g["served"])


def corridor() -> tuple:
    """(x0, y0, x1, y1): the F.Cu the through traffic keeps out of, from the placed board."""
    parts, optos = led_column()
    xs = [placed.at(f"{u}.{n}")[0] for u in optos for n in range(1, 9)]
    cy = [placed.footprint(u).crtyd for u in optos]
    x1 = max(placed.footprint(r).crtyd[2] for r in parts)
    return (_r(min(xs) - CORR_WEST), _r(min(c[1] for c in cy) - CORR_NS),
            _r(x1 + CORR_EAST), _r(max(c[3] for c in cy) + CORR_NS))


def _u11(n):
    return placed.at(f"U11.{n}")


def u11():
    """U11's and U73's fixed copper: ([item], {J3 output: its run's end}, {net: junction})."""
    out, ends = [], {}
    y11 = _u11(11)[1]
    x0, _, x1, _ = placed.box("U11.15")
    vw, ve = _r(_u11(15)[0] - U11_FAN_DX), _r(_u11(16)[0] + U11_FAN_DX)
    north = {"PD2_COMP_TPC": _r(vw - TPC_JOG), "RHS_STIM_OUT_TPC": vw,
             "PD1_COMP_TPC": _r(ve - TPC_JOG), "ACC_TRIG_TPC": ve}
    for k, net in enumerate(TPC_ORDER):
        px, py = _u11(TPC_PINS[net])
        west = TPC_PINS[net] in (15, 17)
        vx = vw if west else ve
        sx = x0 + U11_IN_PAD if west else x1 - U11_IN_PAD
        row = _r(y11 + TPC_ROW0 + TPC_PITCH * k)
        pts = [(vx, py)] + ([(north[net], py)] if north[net] != vx else []) + [(north[net], row)]
        out += [_t(net, (sx, py), (vx, py)), _v(net, vx, py), _t(net, *pts, layer=B)]
        ends[net] = pts[-1]
    # K-33 (ruling 117): each comparator leg's U11 pin and U73 pin, from the placed pads' nets
    juncs = {}
    xb = _r(placed.box("U73.17")[2] + U73_BODY_DX)
    for net, adx, xu in (("PD2_COMP_BUF", PD2_A_DX, xb), ("PD1_COMP_BUF", PD1_A_DX,
                                                          _r(xb + U73_NEST_DX))):
        na = next(n for n in range(11, 15) if placed.pad(f"U11.{n}").net == net)
        nb = next(n for n in range(11, 19) if placed.pad(f"U73.{n}").net == net)
        a, b = _u11(na), placed.at(f"U73.{nb}")
        ai = placed.box(f"U11.{na}")[2] - U11_IN_PAD   # U11's stub starts inside the inner end
        va, vb = (_r(a[0] + adx), a[1]), (xu, a[1])
        la = va[0] - a[0]
        lb = (xu - b[0]) + (b[1] - a[1])
        j = (_r((lb - la + xu + va[0]) / 2), a[1])
        out += [_t(net, (ai, a[1]), va), _v(net, *va),
                _t(net, (placed.box(f"U73.{nb}")[2] - U11_IN_PAD, b[1]), (xu, b[1]), vb),
                _v(net, *vb), _t(net, va, j, layer=B), _t(net, j, vb, layer=B)]
        juncs[net] = j
    return out, ends, juncs


def fixed() -> list[dict]:
    out = []
    for p in pairs():
        out += p.copper
    return out + u11()[0]


def zones() -> list[dict]:
    return []


# ---- the nets ---------------------------------------------------------------------------------
# Every net with two or more pads that no earlier stage completes, but the rails, the grounds
# and the fan pair (R13's): the controller's ruling on scope (2026-11-29).
R13_NETS = frozenset(["+12V", "-12V", "+5V", "+3V3", "AGND", "DGND", "INTAN_GND", "NI_GND",
                      "NI_5V", "ISO_P12", "ISO_N12", "ISO_5V", "FAN_12V", "FAN_RTN"])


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


# ---- the engine -------------------------------------------------------------------------------
J7_POPS = 1_500_000        # task 11b's probe's bound: the J7 legs close in pin-x order with it
POPS = 1_000_000
TPC_POPS = 2_000_000
INPUT_BUFFERS = ("U5", "U6", "U7")
J3_LAYER_COST = {I2: 1.0, F: 1.5, B: 1.5}    # rev A's (task R12)
# Ruling 121: after the lanes, J7's legs, J3's escapes and the clamp chains, the steps in this
# order, and the pairs' inputs in INPUT_PAIRS's.
STEP_ORDER = ("outputs", "inputs", "u11")
INPUT_PAIRS = ("U10", "U9", "U8")
GROUP_TRIES = 3            # a group's orders (group()): a failed search costs minutes
LAST_J7 = "RWD_WIT_CLAMP"  # after the fast nets (task 11's KRT report)
# Later stages' pads this stage's copper walled in development (the escape probe): their ways
# out, found on the board as the stage starts, are reserved (as stages 9 and 10 do).
PROTECT: list = ["C151.1", "C151.2", "C152.1", "C152.2", "C23.2", "R24.1", "U11.10",
                  "U14.19", "U5.19", "U5.20", "U6.19", "U6.20", "U7.20", "U74.10", "U74.5",
                  "U74.6", "U74.7", "U74.8", "U74.9"]
WAY_MAX = 5.0
# U11's west-column pins whose fan-out ways stage 12 takes (s10.u11_fanout): held free.
U11_R13 = ("U11.19",)


def u11_r13_keep(ctx):
    """The fan-out ways (s10.u11_fanout) of U11_R13's pins, which stage 12 takes, on the board
    as this stage starts, held for the whole stage as stage 10 held them (s10.u11_keep):
    ({pin: way}, keep(net) -> ([Area] no track of net enters, [Area] no via of net goes
    in)). A pin with no way at the start fails the stage (u11-fan-*)."""
    from hardware.gen.route.stages import s10_comparators as s10
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    r = ctx.rules
    P = {p.key: p for p in ctx.grid.pads}
    allw = s10.u11_fanout(ctx.grid, r)
    fan = {k: allw[k] for k in U11_R13}
    for key, w in fan.items():
        if w is None:
            ctx.failed[f"u11-fan-{key}"] = [f"{key} has no way as stage 11 starts"]
    rv = r.via[0] / 2

    def keep(net):
        a, v = [], []
        w_net = r.width(net)
        for key, end in fan.items():
            p = P[key]
            if end is None or p.net == net:
                continue
            c = r.clearance(net, p.net, "F.Cu")
            hw = r.width(p.net) / 2
            a.append(seg_area(p.at, end, c + hw + w_net / 2 + 0.05, (F,)))
            a.append(seg_area(end, end, c + rv + w_net / 2 + 0.05, (F, B)))
            v.append(seg_area(p.at, end, c + hw + rv + 0.05, (F,)))
            v.append(seg_area(end, end, max(c, r.hole_to_hole) + 2 * rv + 0.05, (F, B)))
        return a, v
    return fan, keep


# ---- FAN_WAY: the fan pair's way, held for stage 12 ----------------------------------------------
# The fan pair (FAN_12V from D44, FAN_RTN from NT2.1, 0.8 mm, N-3) runs from the inlet at the
# east to J52 and J53 at the left edge, across the whole digital field. This stage's copper fills
# that field (J3's escapes, the clamp ends, J7's legs from the input buffers south to J7), so the
# pair's way is found first, on the board as this stage starts, and held (rev A's FAN_WAY and
# FAN_HOP: the controller's ruling, task R12 fix round 1, that this stage keeps R13's fan way
# free). fan_probe() finds it: FAN_12V from D44.1 to J52.2, then FAN_RTN from NT2.1 to J52.1
# within FAN_PAIR_MM of FAN_12V's copper but near its own ends; neither enters the field
# north of the input buffers' south edge (J3's and the clamp ends' field: x from U5's courtyard
# to U7's, FAN_FIELD), and neither runs on F.Cu between the buffers and J7 (J7's legs' field),
# which J7's legs cross on F.Cu. Stage 12 lays FAN_WAY as found (s12 fixed()).
#
# The pair crosses the camera-sync lanes (stage 6, B.Cu: west along y 59.3 to 65.3, then north-
# west to J13, J15 and J17) once, square, on their north-west runs (routing-brief §"Closed during
# routing": the user's decision of 2026-11-29 as task R13 carried it out; check_stage_12's
# CROSS_TOL_DEG): each net runs a straight F.Cu diagonal (fan_diag()) across the lanes, north-
# east to south-west, perpendicular to them, and its way is found in two parts, the inlet to the
# diagonal's north end and its south end to the header. The lanes are rev A's (stage 6 re-routed
# them where rev A had them: corner sums x + y from 116.4, north-west runs at x - y from -14.2 to
# 23.15), so rev A's diagonals cross them as before: FAN_DIAG_SUM and FAN_DIAG_NORTH are rev A's
# FAN_DIAG (s12, task R13); the south ends mirror the north ends about the lanes' band.
FAN_NETS = (("FAN_12V", "D44.1", "J52.2"), ("FAN_RTN", "NT2.1", "J52.1"))
FAN_HEADERS = ("J52", "J53")
FAN_ENDS = ("J52.1", "J53.1")   # FAN_RTN's header pins
FAN_W = 0.8                # N-3
FAN_PAIR_MM = 3.0          # rev A's (s12 FAN_PAIR_MM): FAN_RTN's centre within this of FAN_12V's
FAN_PAIR_STEPS = (3.0, 6.0)   # rev A's: the corridor widened until FAN_RTN fits
FAN_END_MM = 6.0           # and free this close to its own ends
FAN_PROBE_POPS = 4_000_000
LANES = ("CAM_SYNC_BEH1", "CAM_SYNC_BEH2", "CAM_SYNC_BEH3", "CAM_SYNC_BEH4", "CAM_SYNC_EYE")
FAN_DIAG_SUM = {"FAN_12V": 114.0, "FAN_RTN": 115.7}     # rev A's x + y of each diagonal
FAN_DIAG_NORTH = {"FAN_12V": 26.0, "FAN_RTN": 25.3}     # rev A's x - y at its north end


def lane_band(results) -> tuple:
    """(lowest x - y, highest x - y, lowest corner x + y) of the camera-sync lanes' north-west
    runs (each lane's longest B.Cu segment running x and y down together) in `results` (route
    results)."""
    run = {}
    for r in results:
        d = r if isinstance(r, dict) else r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            if t["net"] not in LANES or t["layer"] != B:
                continue
            for a, b in zip(t["pts"], t["pts"][1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                if abs(abs(dx) - abs(dy)) < 1e-6 and dx * dy > 0 and \
                        abs(dx) > run.get(t["net"], (0.0,))[0]:
                    run[t["net"]] = (abs(dx), a, b)
    d = [a[0] - a[1] for _, a, _ in run.values()]
    return min(d), max(d), min(max(a[0] + a[1], b[0] + b[1]) for _, a, b in run.values())


def fan_diag(band) -> dict:
    """{net: (north end, south end)} of each fan net's diagonal across the lanes: x + y =
    FAN_DIAG_SUM, from x - y = FAN_DIAG_NORTH to its mirror about the lanes' band `band`
    (lane_band()). The diagonals must lie under the lowest corner (so that they cross the
    north-west runs, not the corners) and their ends outside the band."""
    lo, hi, corner = band
    out = {}
    for net, c in FAN_DIAG_SUM.items():
        n = FAN_DIAG_NORTH[net]
        sd = lo - (n - hi)
        assert c < corner and n > hi and sd < lo, (net, band)
        out[net] = (((c + n) / 2, (c - n) / 2), ((c + sd) / 2, (c - sd) / 2))
    return {k: (tuple(_r(v) for v in a), tuple(_r(v) for v in b)) for k, (a, b) in out.items()}


def fan_fields(m):
    """The two fields the fan's way keeps out of, from the placed courtyards, grown by `m`:
    [Area]."""
    from hardware.gen.route.search import rect_area
    u5, u7, j7 = (placed.footprint(r).crtyd for r in ("U5", "U7", "J7"))
    return [rect_area(u5[0] - m, -1e4, u7[2] + m, u5[3] + m, (F, B)),
            rect_area(u5[0] - m, u5[3] + m, u7[2] + m, j7[1], (F,))]


def fan_margins(rules):
    """{net: how far its centre line keeps off the fields}: FAN_RTN leaves a 0.2 mm track's
    way out of a buffer's end between the courtyard and itself (the track, its clearance on
    each side, the fan track's half width); FAN_12V runs one pair pitch (its width and the
    clearance) further out, so that FAN_RTN can run beside it on the fields' side."""
    c = rules.clearance("FAN_12V", "FAN_RTN", F)
    w = rules.width("EVT_D0_CLAMP")
    rtn = w + 2 * c + FAN_W / 2
    return {"FAN_RTN": round(rtn, 3), "FAN_12V": round(rtn + FAN_W + c, 3)}


def fan_probe(grid, earlier) -> dict:
    """{net: (tracks [(layer, points)], vias [point])} of the fan pair's way on `grid`, the
    board through `earlier` (FAN_WAY's comment); a net with no way is left out."""
    from hardware.gen.route.search import Copper, rect_area, route_connection
    from hardware.gen.route.stage import RouteResult
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    P = {p.key: p for p in grid.pads}
    diag = fan_diag(lane_band(earlier))
    out, laid = {}, RouteResult(stage=STAGE, name="fan-probe")
    first, ends = None, []
    margin = fan_margins(grid.rules)
    for net, a, b in FAN_NETS:
        north, south = diag[net]
        d = {"track": {"net": net, "layer": F, "width": FAN_W, "pts": [list(north), list(south)]}}
        mine = RouteResult(stage=STAGE, name="fan-diag")
        mine.fixed = [d]
        grid.add_copper(mine, group="fan-probe", key=net + "-diag")
        h = 0.05
        parts = []
        for src, goal in ((P[a], north), (south, P[b])):
            if not isinstance(src, tuple):
                g = rect_area(goal[0] - h, goal[1] - h, goal[0] + h, goal[1] + h, (F,))
                srcs, goals = [src], [g]
            else:
                srcs = [Copper(net, layers=(F,), clip=(src[0] - h, src[1] - h, src[0] + h,
                                                       src[1] + h))]
                goals = [goal]
            path = None
            for r in (None,) if first is None else FAN_PAIR_STEPS:
                within = None
                if first is not None:
                    within = [seg_area(q, e, r, (F, B)) for la, pts in first[0]
                              for q, e in zip(pts, pts[1:])] + ends
                path = route_connection(grid, net, srcs, goals, (F, B), width=FAN_W,
                                        avoid=s7.walls() + fan_fields(margin[net]),
                                        within=within, via_avoid=s9.no_via(),
                                        max_pops=FAN_PROBE_POPS)
                if path is not None:
                    break
            if path is None:
                break
            parts.append(path)
            laid.add_path(path)
            grid.add_copper(laid, group="fan-probe", key=net)
        if len(parts) < 2:
            continue
        tracks = [(t["layer"], [tuple(q) for q in t["pts"]]) for t in parts[0].tracks()]
        # the diagonal, from where the first part ends (on the grid, within a cell of its
        # north end) to where the second starts
        tracks.append((F, [tuple(_r(v) for v in parts[0].cells[-1][1:]),
                           tuple(_r(v) for v in parts[1].cells[0][1:])]))
        tracks += [(t["layer"], [tuple(q) for q in t["pts"]]) for t in parts[1].tracks()]
        vias = [tuple(v["at"]) for p_ in parts for v in p_.vias()]
        out[net] = (tracks, vias)
        if first is None:
            first = out[net]
            # and the inlet's end: every fan pad there (all but the headers') and FAN_END_MM
            ps = [q for q in grid.pads if q.net in dict((n, 0) for n, _, _ in FAN_NETS)
                  and q.ref not in FAN_HEADERS]
            ends.append(rect_area(min(q.bbox[0] for q in ps) - FAN_END_MM,
                                  min(q.bbox[1] for q in ps) - FAN_END_MM,
                                  max(q.bbox[2] for q in ps) + FAN_END_MM,
                                  max(q.bbox[3] for q in ps) + FAN_END_MM, (F, B)))
            ends += [seg_area(P[k].at, P[k].at, FAN_END_MM, (F, B)) for k in FAN_ENDS]
    for net, _, _ in FAN_NETS:
        grid.remove_soft("fan-probe", net, net)
        grid.remove_soft("fan-probe", net, net + "-diag")
    return out


# {net: ([(layer, points)], [via])}
FAN_WAY = {             # fan_probe() on the board through stage 10 (task 11c, 2026-12-08)
    "FAN_12V": ([
        (F, [(154.8, 23.15), (152.9, 25.05), (146.45, 25.05)]),
        (B, [(146.45, 25.05), (127.55, 43.95), (70.05, 43.95)]),
        (F, [(70.05, 43.95), (48.4, 65.5)]),
        (F, [(48.4, 65.5), (44.2, 61.3), (9.75, 61.3), (9.55, 61.5), (8.4, 61.5), (7.25, 60.35)]),
    ], [(146.45, 25.05), (70.05, 43.95)]),
    "FAN_RTN": ([
        (F, [(164.6, 41.2), (164.1, 40.7)]),
        (B, [(164.1, 40.7), (162.25, 40.7), (160.4, 38.85), (154.15, 38.85)]),
        (F, [(154.15, 38.85), (145.5, 30.2)]),
        (B, [(145.5, 30.2), (130.55, 45.15), (70.55, 45.15)]),
        (F, [(70.55, 45.15), (49.6, 66.1)]),
        (F, [(49.6, 66.1), (49.15, 66.55), (47.6, 66.55), (43.6, 62.55), (7.6, 62.55),
             (6.55, 61.5), (5.55, 61.5), (4.8, 60.75)]),
    ], [(164.1, 40.7), (154.15, 38.85), (145.5, 30.2), (70.55, 45.15)]),
}


def fan_way_items():
    """FAN_WAY as (net, layer or None for a via, points, width)."""
    out = []
    for net, (tracks, vias) in FAN_WAY.items():
        out += [(net, la, pts, FAN_W) for la, pts in tracks]
        out += [(net, None, [v, v], 0.6) for v in vias]
    return out


def held_keep(items, rules):
    """keep(net) -> ([Area] no track of net enters, [Area] no via of net goes in): each held
    item (net, layer or None for a via, points, width) grown by its clearance to `net`."""
    from hardware.gen.route.stages.s08_analog_front_ends import seg_area
    rv = rules.via[0] / 2

    def keep(net):
        a, v = [], []
        w = rules.width(net)
        for n, layer, pts, width in items:
            if n == net:
                continue
            lays = (F, B) if layer is None else (layer,)
            c = max(rules.clearance(net, n, la) for la in (F, B))
            for q, r in zip(pts, pts[1:]):
                a.append(seg_area(q, r, c + width / 2 + w / 2 + 0.05, lays))
                v.append(seg_area(q, r, max(c, rules.hole_to_hole if layer is None else 0)
                                  + width / 2 + rv + 0.05, (F, B)))
        return a, v
    return keep


def j3_field_avoid():
    """In2.Cu outside stage 2's J3 field (s02_planes.j3_field(), an orthogonal polygon; ruling
    113 gives it a step east over the series row): [Area], the field's complement as
    rectangles on the grid of its edges."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages import s02_planes as s2
    fld = [tuple(q) for q in s2.j3_field()]
    big = 1e4
    xs = sorted({-big, big} | {q[0] for q in fld})
    ys = sorted({-big, big} | {q[1] for q in fld})

    def inside(x, y):                     # even-odd rule
        c = False
        for (ax, ay), (bx, by) in zip(fld, fld[1:] + fld[:1]):
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                c = not c
        return c
    return [rect_area(xa, ya, xb, yb, (I2,)) for xa, xb in zip(xs, xs[1:])
            for ya, yb in zip(ys, ys[1:]) if not inside((xa + xb) / 2, (ya + yb) / 2)]


def j7_legs(P, pads):
    """J7's legs (task 11b's probe): each buffered output from its J7 pin to its input
    buffer's pin, U14.18's Pi line, the two header nets, RWD_CMD to U12; in J7 pin-x order,
    then RWD_WIT_CLAMP (R264.2 to U7.5). [(net, from pad, to pad)]."""
    j7 = {p.net: p for p in pads if p.ref == "J7"}
    legs = [(p.net, j7[p.net], p) for p in sorted(pads, key=lambda p: p.key)
            if p.ref in INPUT_BUFFERS and p.net in j7 and p.net != "DGND"]
    legs.append(("RWD_DLVR_PI", j7["RWD_DLVR_PI"], P["U14.18"]))
    legs += [("GPIO0_HDR", j7["GPIO0_HDR"], P["R25.2"]),
             ("GPIO1_HDR", j7["GPIO1_HDR"], P["R26.2"]),
             ("RWD_CMD", j7["RWD_CMD"], P["U12.1"])]
    legs.sort(key=lambda l: l[1].at[0])
    return legs + [(LAST_J7, P["R264.2"], P["U7.5"])]


class State:
    """Undo for a group's retries (rev A's Joiner.snapshot and restore): the grid's copper,
    this stage's result, its failures and the pads joined so far, back to a point."""

    def __init__(self, ctx, joined):
        self.ctx, self.joined = ctx, joined

    def take(self):
        g, r = self.ctx.grid, self.ctx.result
        return (len(g.objs), set(g._added), len(r.tracks), len(r.vias), list(r.nets),
                {k: list(v) for k, v in self.ctx.failed.items()},
                {k: set(v) for k, v in self.joined.items()})

    def back(self, snap):
        n, added, nt, nv, nets, failed, joined = snap
        g, r = self.ctx.grid, self.ctx.result
        del g.objs[n:]
        g._added = set(added)
        g._arr = None
        g._on = None
        del r.tracks[nt:]
        del r.vias[nv:]
        r.nets[:] = nets
        self.ctx.failed.clear()
        self.ctx.failed.update({k: list(v) for k, v in failed.items()})
        self.joined.clear()
        self.joined.update({k: set(v) for k, v in joined.items()})


def group(state, items, tries, say=print):
    """Lay `items` [(name, fn() -> bool)] in order; if any fails, undo them and try again
    with the failures first (rev A's Joiner.group), at most `tries` orders, keeping the first
    that lays all, else the order that failed fewest. Returns the names that failed."""
    snap = state.take()
    fns = dict(items)
    order, best, tried, firsts = [n for n, _ in items], None, set(), set()
    last = None
    for k in range(tries):
        if tuple(order) in tried:
            break
        tried.add(tuple(order))
        if k:
            state.back(snap)
            say(f"  retry {k}: {order}", flush=True)
        bad = [n for n in order if not fns[n]()]
        last = list(order)
        if not bad:
            return []
        if best is None or len(bad) < len(best[1]):
            best = (list(order), bad)
        if order[0] in bad:
            firsts.add(order[0])
        head = [n for n in bad if n not in firsts]
        tail = [n for n in bad if n in firsts]
        order = head + [n for n in order if n not in bad] + tail
    if best[0] != last:
        state.back(snap)
        for n in best[0]:
            fns[n]()
    return best[1]


def route(ctx) -> None:
    from hardware.gen.route.search import LAYERS, Copper, route_connection
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages import s10_comparators as s10
    from hardware.gen.route.stages.escape import ways
    from hardware.gen.route.stages.pad_vias import hold_removed
    say = print
    t0 = time.time()
    hold_removed(ctx, say)
    g = ctx.grid
    P = {p.key: p for p in g.pads}
    todo = remaining(ctx)
    say(f"stage 11: {len(todo)} nets", flush=True)
    pads = {}
    for p in g.pads:
        if p.net in todo:
            pads.setdefault(p.net, []).append(p)
    # held free: stage 10's PROTECT_WAYS, this stage's PROTECT, U11's R13 fan-out ways
    held = ways(ctx, s10.PROTECT, WAY_MAX, via_avoid=s9.no_via())
    held += ways(ctx, PROTECT, WAY_MAX, via_avoid=s9.no_via(), failed=ctx.failed)
    fan, fan_keep = u11_r13_keep(ctx)
    way_keep = held_keep(fan_way_items(), ctx.rules)
    avoid = s7.walls() + held
    via_avoid = s9.no_via()
    in2 = j3_field_avoid()
    joined = {}
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages.escape import way
    corr = [rect_area(*corridor(), (F,))]
    led_parts, optos = led_column()
    lane_nets = {n for pr in pairs() for n in pr.outs.values() if n in todo}
    lane_nets |= {P[f"U11.{k}"].net for k in range(11, 15)} & set(todo)
    lane_nets = {n for n in lane_nets if any(p.net == n and p.ref in optos for p in g.pads)}
    in_corr = {p.net for p in g.pads if p.ref in optos + led_parts} - lane_nets

    def lay(path):
        ctx.result.add_path(path)
        g.add_copper(ctx.result)

    def conn(net, src, goal, lays=(F, B), extra=(), pops=POPS, tag="", **kw):
        keep, vkeep = fan_keep(net)
        k2, v2 = way_keep(net)
        keep, vkeep = keep + k2, vkeep + v2
        if net not in in_corr:
            keep = keep + corr
        goals = goal if isinstance(goal, list) else [goal]
        path = route_connection(g, net, list(src), goals, lays,
                                avoid=avoid + keep + list(extra), via_avoid=via_avoid + vkeep,
                                max_pops=pops, **kw)
        key = getattr(goals[0], "key", None) or type(goals[0]).__name__
        say(f"  {time.time() - t0:5.0f}s {tag:5s} {net:24s} -> {key:9s} "
            f"{'ok' if path else 'FAILED'}", flush=True)
        if path is None:
            ctx.failed.setdefault(net, []).append(key)
            return False
        lay(path)
        return True

    def mark(net, *keys):
        joined.setdefault(net, set()).update(keys)

    def own(net, lays=(F, B)):
        return [Copper(net, layers=lays)]

    # The pieces' terminals (rev A's terms()): a net's own copper is free to the engine, so a
    # leg whose source is all of it (own()) starts on any fixed piece already on its goal pad
    # and lays nothing. A piece is its pads and its copper clipped to its box; a piece that
    # holds a pair's exit (Pair.exits: the end of a fixed stub out of the pair's body) is that
    # exit only, so that the pair's construction is entered where it was built to be.
    exits, exit_lays = {}, {}
    for pr in pairs():
        for net, qs in pr.exits.items():
            exits.setdefault(net, []).extend(qs)
        exit_lays.update(pr.exit_lays)

    def pts_of(piece):
        return [P[k].at for k in piece[0]] + [tuple(q) for q in piece[1]]

    def terms(net, piece):
        ex = [q for q in exits.get(net, ()) if any(math.dist(q, c) < 1e-3 for c in piece[1])]
        if ex:
            return [Copper(net, layers=exit_lays.get((net, (x, y)), LAYERS),
                           clip=(x - 0.25, y - 0.25, x + 0.25, y + 0.25)) for x, y in ex]
        out = [P[k] for k in piece[0]]
        if piece[1]:
            xs = [q[0] for q in piece[1]]
            ys = [q[1] for q in piece[1]]
            out.append(Copper(net, clip=(min(xs) - 0.3, min(ys) - 0.3,
                                         max(xs) + 0.3, max(ys) + 0.3)))
        return out

    def join(net, anchor=None, only=None, tag="", **kw):
        """Join `net`'s pieces (_groups()) to the anchor's (the piece with pad `anchor`, else
        the one with the most pads), nearest piece first; with `only` (pad keys), only the
        pieces that hold one of them. False at the first that fails or lays nothing."""
        while True:
            ps = [q for q in _groups(ctx, net) if q[0] or q[1]]
            main = (next(q for q in ps if anchor in q[0]) if anchor else
                    max(ps, key=lambda q: (len(q[0]), len(q[1]))))
            others = [q for q in ps if q is not main and (only is None or set(q[0]) & only)]
            if not others:
                return True
            mp = pts_of(main)
            nxt = min(others, key=lambda q: min(math.dist(a, b) for a in pts_of(q)
                                                for b in mp))
            if not conn(net, terms(net, main), terms(net, nxt), tag=tag, **kw):
                return False
            if len([q for q in _groups(ctx, net) if q[0] or q[1]]) >= len(ps):
                ctx.failed.setdefault(net, []).append(f"joined nothing {sorted(nxt[0])}")
                say(f"    {net}: the leg to {sorted(nxt[0])} joined nothing", flush=True)
                return False

    def joiner(net, anchor, only, tag):
        def fn():
            ok = join(net, anchor, only, tag=tag)
            if ok:
                mark(net, *(only or ()))
            return ok
        return (f"{net}>{'+'.join(sorted(only or ()))}", fn)

    state = State(ctx, joined)

    def leg(net, src, goal, **kw):
        """An item: `goal` joined to the pads `src` (keys) and the net's copper."""
        def fn():
            js = [P[k] for k in src(net)] if callable(src) else [P[k] for k in src]
            lays = kw.get("lays", (F, B))
            if conn(net, js + own(net, lays), goal, **kw):
                mark(net, *(p.key for p in js), goal.key)
                return True
            return False
        return (f"{net}>{goal.key}", fn)

    def joined_or(first):
        return lambda net: sorted(joined.get(net, ())) or [first]

    def run(name, items, tries):
        bad = group(state, items, tries, say)
        say(f"stage 11 {name}: {len(items) - len(bad)} of {len(items)}"
            + (f"; failed {bad}" if bad else ""), flush=True)

    # 0. the LED lanes (ruling 121): the anode links, then each LED output's way out of its
    #    optocoupler's even pin, with its via
    anodes = []
    for p in g.pads:
        if p.ref in optos and p.net in todo:
            r = [q for q in g.pads if q.net == p.net and q.ref in led_parts]
            if r:
                anodes.append((p, r[0]))
    for p, r in sorted(anodes, key=lambda t: t[0].at[1]):
        if conn(p.net, [p], r, lays=(F,), tag="leda"):
            mark(p.net, p.key, r.key)
    lane_via = {}
    for n in sorted(lane_nets):
        pin = next(q for q in g.pads if q.net == n and q.ref in optos)
        path = way(g, pin, LANE_MAX, avoid=s7.walls() + held, via_avoid=via_avoid)
        say(f"  {time.time() - t0:5.0f}s lane  {n:24s} {'ok' if path else 'FAILED'}", flush=True)
        if path is None:
            ctx.failed.setdefault(n, []).append("lane")
            continue
        path.end_via = True
        lay(path)
        lane_via[n] = tuple(path.cells[-1][1:])
    say(f"stage 11 lanes: {len(lane_via)} of {len(lane_nets)}", flush=True)

    # 1. J7's legs
    run("J7", [leg(net, [a.key], b, pops=J7_POPS, tag="J7")
               for net, a, b in j7_legs(P, g.pads)], GROUP_TRIES)
    # 2. J3's escapes to their series resistors, on In2.Cu where they can (rev A's lesson,
    #    task R12): they are panel nets, N-13's 0.6 mm round their outer-layer copper, which
    #    on F.Cu walls the clamp ends' way from the series resistors to the input buffers
    u11_tpc = set(TPC_PINS)
    j3 = []
    for net in sorted((n for n in todo if n not in u11_tpc and len(pads[n]) == 2
                       and any(p.ref == "J3" for p in pads[n])),
                      key=lambda n: math.dist(*(p.at for p in pads[n]))):
        a, b = sorted(pads[net], key=lambda p: p.ref != "J3")
        j3.append(leg(net, [a.key], b, lays=(F, B, I2), extra=in2, tag="J3",
                      layer_cost=J3_LAYER_COST))
    run("J3", j3, GROUP_TRIES)
    # 3. the inputs' clamp chains, link by link (below)
    pair_refs = {r for ab in PAIRS for r in ab}
    clamps = [n for n in todo if any(p.ref in INPUT_BUFFERS for p in pads[n])
              and any(p.ref in pair_refs for p in pads[n])]
    clamps.sort(key=lambda n: min(p.at[0] for p in pads[n] if p.ref in INPUT_BUFFERS))
    j3_nets = {p.net for p in g.pads if p.ref == "J3"}

    def ends(net):
        ps = [p for p in pads[net] if p.ref not in pair_refs]
        pin = [p for p in ps if p.ref in INPUT_BUFFERS][:1]
        series = [p for p in ps if p.ref.startswith("R") and any(
            q.ref == p.ref and q.key != p.key and q.net in j3_nets for q in g.pads)][:1]
        diode = [p for p in ps if p.ref.startswith("D")][:1]
        pull = [p for p in ps if p.ref.startswith("R") and p not in series][:1]
        return pin, pull, series, diode, [p for p in ps if p not in pin + pull + series + diode]

    # Each input's chain, as ruling 111 places it in rows (the placement check's INPUT_CHAINS:
    # the buffer pin, its pulldown, its diode, its series resistor; no two chains cross),
    # laid link by link: every pin to its pulldown, then every pulldown to its diode, then
    # every diode to its series resistor, each pass shortest first. Task 11d's trial laid all
    # 57 so on stages 2 to 10 (rulings 111 to 113); any other clamp-end pad joins after.
    def span(a, b):
        return abs(a.at[0] - b.at[0]) + abs(a.at[1] - b.at[1])
    for link in range(3):
        items = []
        for net in clamps:
            pin, pull, series, diode, _other = ends(net)
            a, b = [(pin, pull), (pull, diode), (diode, series)][link]
            if a and b:
                items.append((span(a[0], b[0]), pin[0].at[0],
                              leg(net, [a[0].key], b[0], tag="clamp")))
        run(f"clamp ends, link {link + 1}", [it for _s, _x, it in sorted(
            items, key=lambda t: (t[0], t[1]))], GROUP_TRIES)
    for net in clamps:
        mark(net, *(p.key for ps in ends(net)[:4] for p in ps))
    items = []
    for net in clamps:
        for goal in ends(net)[4]:
            items.append(leg(net, joined_or(ends(net)[0][0].key), goal, tag="clamp"))
    if items:
        run("clamp ends", items, GROUP_TRIES)
    # 4. each pair's outputs (its LED branches) from their exits to their lanes' vias: short,
    #    and walled from the west by the long runs if they wait for the rest
    def step_outputs():
        outs = sorted({n for pr in pairs() for n in pr.outs.values() if n in todo})
        run("pair outputs", [joiner(n, None, None, "out") for n in outs], GROUP_TRIES)

    _, tpc_ends, junctions = u11()

    def from_end(net, xy, goal, r, **kw):
        def fn():
            x, y = xy
            src = [Copper(net, layers=(B,), clip=(x - r, y - r, x + r, y + r))]
            if conn(net, src, goal, **kw):
                mark(net, *(p.key for p in pads[net]))
                return True
            return False
        return (f"{net}>{getattr(goal, 'key', 'lane')}", fn)

    def lane_goal(n):
        if n in lane_via:
            x, y = lane_via[n]
            return [Copper(n, clip=(x - 0.35, y - 0.35, x + 0.35, y + 0.35))]
        return next(p for p in pads[n] if p.ref not in ("U11", "U73"))

    # 5. U11's legs: its J3 outputs from their rows' ends, K-33's LED branches from each
    #    junction to the lane's via, then its RHS LED pair and its input from U65 (ruling 121)
    def step_u11():
        run("U11 J3 outputs", [from_end(n, tpc_ends[n],
                                        next(p for p in pads[n] if p.ref == "J3"), 0.2,
                                        lays=(F, B, I2), extra=in2, pops=TPC_POPS, tag="TPC")
                               for n in TPC_ORDER], GROUP_TRIES)
        run("K-33", [from_end(n, xy, lane_goal(n), 0.15, tag="K-33")
                     for n, xy in sorted(junctions.items())], GROUP_TRIES)
        run("U11 legs", [joiner(n, None, None, "u11") for n in ("RHS_STIM_OUT_BUF",
                                                                "RHS_STIM_OUT")
                         if n in todo], GROUP_TRIES)

    # 6. each input from its clamp end to its pair's pins, nearest pin first, a group per pair
    #    in INPUT_PAIRS's order (join(): from the input's chain to the exits of the pair's
    #    fixed stubs)
    def step_inputs():
        for ab in sorted(PAIRS, key=lambda ab: INPUT_PAIRS.index(ab[0])):
            items = []
            for net in clamps:
                only = {p.key for p in pads[net] if p.ref in ab}
                if only:
                    items.append(joiner(net, ends(net)[0][0].key, only, "pair"))
            if items:
                run(f"{ab[0]} inputs", items, GROUP_TRIES)

    steps = {"outputs": step_outputs, "u11": step_u11, "inputs": step_inputs}
    for name in STEP_ORDER:
        steps[name]()
    # 7. the rest, shortest first, one net at a time
    def span(n):
        xs = [p.at[0] for p in pads[n]]
        ys = [p.at[1] for p in pads[n]]
        return max(xs) - min(xs) + max(ys) - min(ys)
    for net in sorted((n for n in todo if n not in joined), key=span):
        if join(net, tag="rest"):
            mark(net, *(p.key for p in pads[net]))
    say(f"stage 11: {time.time() - t0:.0f} s, {len(ctx.failed)} nets failed", flush=True)
    finish(ctx, todo, fan, say)


def finish(ctx, todo, fan, say=print) -> None:
    """The stage's checks after the search: pad vias out, islands, the escape probe, U11's
    fan-out for R13, the planes."""
    from hardware.gen.route.stages import s10_comparators as s10
    from hardware.gen.route.stages.escape import probe_near
    from hardware.gen.route.stages.pad_vias import drop_pad_vias
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    undouble(ctx, say)
    bridges(ctx, say)
    drop_pad_vias(ctx, say)
    for net, parts in islands(ctx, [n for n in todo if n not in R13_NETS]).items():
        say(f"  {net}: in {len(parts)} pieces {parts}", flush=True)
        ctx.failed.setdefault(net, []).append(f"pieces {parts[1:]}")
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    # U11_R13's pins are u11_fanout's (held above, checked below), which models their N-13
    # exemption, as stage 10's probe skips U11_FAN's (s10.probe_near)
    stuck = line.probe() + probe_near(ctx, line, set(todo), skip_keys=frozenset(U11_R13))
    say(f"escape probe: {len(stuck)} pads walled off {stuck}", flush=True)
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]
    end = s10.u11_fanout(ctx.grid, ctx.rules)
    lost = sorted(k for k in U11_R13 if fan.get(k) and not end[k])
    say(f"U11 fan-out for R13: {len(lost)} pins walled off {lost}", flush=True)
    for key in lost:
        ctx.failed[f"u11-fan-{key}"] = [key]
    for spec, width, pieces in plane_check(ctx, say):
        ctx.failed[f"neck-{spec}-{width}"] = [f"{p['mm2']} mm2 at {p['box']}" for p in pieces]


# ---- the engine's helpers (rev A's, unchanged) ----------------------------------------------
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

# The planes this stage's copper crosses (the controller's ruling, task R12 fix round 1): on
# +5V, +3V3 and DGND no piece of 5 mm2 or more (the judge's NECK_PIECE_MM2) may hang on the
# rest by a neck under NECK_FLOOR, measured as the judge measures (plane_necks: erosion in
# 0.1 mm steps), and each is one island. The other pours are measured and logged
# (NECK_LOGGED), so that the report carries every neck as the stage leaves it.
NECK_NETS = ("+5V:In2.Cu", "+3V3:In2.Cu", "DGND:In1.Cu")
NECK_LOGGED = ("+12V:In2.Cu", "-12V:In2.Cu", "NI_5V:In2.Cu", "AGND:In1.Cu")
NECK_FLOOR = 2.0


def in_j3_field(pts) -> bool:
    """Every point of `pts` inside stage 2's J3 field (s02_planes.j3_field())."""
    from hardware.gen.route.stages import s02_planes as s2
    from hardware.gen.route.stages.escape import _inside
    fld = [tuple(q) for q in s2.j3_field()]
    return all(_inside(q[0], q[1], fld) for q in pts)


def plane_check(ctx, say=print) -> list:
    """Measure NECK_NETS and NECK_LOGGED on the placed board with the earlier stages and this
    stage's copper as the driver will write it (pruned of dangling copper, as
    route_breakout.search prunes it). Logs every split up to 2.5 mm; returns
    [(NET:LAYER, width, pieces)] of NECK_NETS at NECK_FLOOR or less, and their second
    islands."""
    from hardware.gen.route import plane_necks
    from hardware.gen.route.stage import prune_dangling
    pruned, _ = prune_dangling(ctx.result, ctx.grid.pads,
                               existing=list(ctx.earlier) + [ctx.obstacles])
    specs = list(NECK_NETS) + list(NECK_LOGGED)
    got = plane_necks.measure(placed_board(ctx), list(ctx.earlier) + [pruned], specs)
    ctx.necks = got
    bad = []
    for spec in specs:
        splits = got[spec]["splits"]
        say(f"plane {spec}: " + ("no neck under 2.5 mm" if not splits else
                                  f"first split at {splits[0]['width']} mm"), flush=True)
        for sp in splits:
            for pc in sp["pieces"]:
                say(f"  neck under {sp['width']} mm: {pc['mm2']} mm2 at {pc['box']}, joined at "
                    f"{pc['necks']}", flush=True)
            if spec in NECK_NETS and sp["width"] <= NECK_FLOOR + 1e-9:
                bad.append((spec, sp["width"], sp["pieces"]))
        isl = got[spec].get("islands", [])
        if spec in NECK_NETS and len(isl) > 1:
            say(f"plane {spec}: {len(isl)} islands {isl[1:]}", flush=True)
            bad.append((spec, 0.0, isl[1:]))
    return bad
