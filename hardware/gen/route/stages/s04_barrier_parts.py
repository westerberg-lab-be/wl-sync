"""Stage 4 (task R5; re-planned for rev B in task 9, 2026-12-07; re-cut for the four-sided
fiber board, task 11, 2026-12-20): the parts on the barriers, routing-brief §3 step 4.

The straddlers that sit across the two isolation slots, their bypasses and pull-ups, and
the optocouplers' output escapes (B-12, B-13, P-3, P-7 to P-10, K-34, K-35, G-6). Board
frame, mm, y down; every via 0.6 mm on a 0.3 mm drill (N-14); no via in, or within 0.2 mm
of, an SMD pad (N-16); every straddler pad left from its outer end, away from its slot
(B-13, routing-brief §4.1). Rev B: every barrier line is check_breakout_placement's
STRADDLER_LINE (the NI side line x = NI_X0 with U56-U61, the NI back line y = NI_Y1 with
U62, and the split x = SPLIT_X with U65, U63, C162 and U2), and every hand-planned point is
computed from the placed pads (placed.py).

THE NI ISLAND (U56-U62 and everything in the NI region) is task R1d's tuned plan,
`ni_island.NiIsland(...).route(planes=False)`, parametrized for rev B's island and turned half
a turn for the four-sided board's (ni_island's docstring, ruling 184 (c)): its planes are
stage 2's (plan, Notes from R3). It routes each bypass to its own
pin pair on F.Cu (K-35), each output to its own pull-up (K-34), each of pins 11-14 out of its
outer end along its own line, through J2's via column (routing-brief §6; the via there is
permitted, not required; every pin has a site since C131 moved, ruling 181 (i) amended),
pin 16 to its bypass on F.Cu (J3), the U62 output filter (B-22,
DNP, routed as fitted), rev B's NI_5V power-good LED (R261, D48, PGOOD_D48) and test points
(TP10, TP11), and every J45 escape and join, so it completes every net of the island.
It is searched on a grid of its own over ni_island.WIN, as R1d tuned it: the engine clips
each search window to its grid, so on the board-wide grid the same plan meets other
windows and lays other (equally legal) copper.

THE INTAN CONVERTER (U63 and its parts, across the split x = 232), hand-planned in fixed(),
because routing-brief §3 step 4 asks for it "tight and fixed in shape". Task 11 (ruling
184 (d)): the four-sided board stands U63 across the split with its pins in one row on
y 30.25 (1 and 2 DGND-side to the west, 4 and 6 Intan-side to the east), L1 north of pins 1
and 2, C161 west of L1 on its row, C155 west of U63.1's row and C156 north of C161; C162
straddles the split south of U63. "Outer" is away from x = 232: west on the DGND side, east
on the Intan side.

- P-8, U63_VIN: L1.2 -> U63.2, one 0.5 mm F.Cu track (ISO_PWR, N-5), no via, no pour,
  nothing else on the node; south-east from L1.2 at 45 degrees into the 1.04 mm between
  U63.1's and U63.2's pads, and into U63.2's west (outer) half (B-13).
- P-9, the input loop C161 -> L1 -> U63.2 -> U63.1 -> C161 on F.Cu: C161.2's DGND return
  runs south past C155 (west of it) into C155.2 and east along C155.2's row into U63.1's
  west (outer) half, with no via: C155's own loop is the tight one, C161's encloses it. C156.2
  joins C161.2 by F.Cu; the +5V pads C156.1 and C155.1 join C161.1, and C161.1 joins L1.1,
  by F.Cu along their row. No DGND via is placed on the loop: U63.1's barrel meets the plane.
- P-7 holds as placed (C161 on the source side, L1 in series, nothing between L1 and pin 2).
- P-10: the converter's +5V feed is its own branch from the plane: C155.1 to two vias of
  its own east of it, which nothing else uses; U65's and its pull-ups' +5V pads are kept off
  the branch (IntanLine.keep_off).
- B-13, C162: pad 1 (DGND) to U63.1 by the shortest trace on F.Cu, from its west (outer)
  half north-west into U63.1's west half (U63_VIN no longer lies between them). Pad 2
  (ISO_5V_RTN) leaves its east (outer) half north-east into U63.6's east (outer) half,
  never touching INTAN_GND.
- G-6, G-3: ISO_5V_RTN is a trace net of five pins (U63.6, C137.2, C138.2, C162.2, NT4.1),
  all on F.Cu, never poured: U63.6 east to NT4.1; C138.2 east of C138 and south onto that
  run; C137.2 north and east between C138's pads onto C138.2's. NT4.2 enters INTAN_GND by two
  vias beside the tie: the converter's switching return meets the plane at that one point.
- The output capacitors: C138.1 (10 uF) to U63.4 on F.Cu, between C137 and U63's pads and
  into U63.4's east (outer) half; C137.1 (100 nF) onto that run. U63.4's barrel is on the
  ISO_5V plane.
- P-3, U2's primary: C9.1 (+12V) to U2.3 on F.Cu along the pin's row, into its west (outer)
  half; C9.2 to the DGND plane by its own via. U2.1 is on the DGND plane by its barrel. The
  +12V feed across the split is stage 7's (G-10 corridor, P-3); U2's secondary
  (ISO_P15_RAW, ISO_N15_RAW) is stage 5's (P-4, N-12).

THE INTAN OPTOCOUPLER U65 (ACSL-6420; rev B removed U64, and U65 now carries the barcode
and the stim trigger, ruling 77), searched by the engine on the island's primitives: each
straddler pad a terminal only in its outer half, and F.Cu fenced between neighbouring pads
from their outer ends toward the slot (as NiIsland does on the NI line), so no track runs
into a pad's inner half.
- K-35: U65 pin 12 to C142.1 on F.Cu with no via; then C142.1 to its plane by a via of its
  own. U65's supply pins are not adjacent (9/12 on the Intan side, 1/4/8 on the DGND side),
  so U65.9, C142.2, U65.1, U65.4, U65.8 and both pads of C141 each take their plane by
  their own via: a track from pin 9 to C142.2 would wall off outputs 10 and 11, one from
  pin 4 to C141.1 pin 3, and one from pin 1 to C141.2 pin 2 (PLANE_ONLY). K-35/other-part
  (U65's clause, NOT CHECKED once judged) stays PENDING to R13.
- K-34: each isolated-side output to its own 3.9 kOhm pull-up (U65 pin 11 BARCODE_INTAN:
  R174; pin 10 STIM_TRIG_INTAN_N: R180), and U65's DGND-side output pin 2 to R186; each
  pull-up's supply pad onto its net's copper within 5 mm (6 mm of track at most), else to
  its plane by a via of its own. The outputs' runs on to their series resistors and
  connectors are later stages' (BARCODE_INTAN K-4, stage 6; the rest R12): these nets are
  touched, not complete, except OPTO_INTAN_SPARE2_OUT, whose pull-up is the only other pin.
  Rev B: the supply pads go to their planes before the output runs, as the plane vias do,
  so that no run boxes a supply pad in.
  (Rev A's OPTO_INTAN_SPARE1_ISO is not on rev B's board.)

NOT HERE, and why: the optocouplers' LED sides (each LED's anode to its 249/301 Ohm
resistor, its cathode to a buffer) are the remaining digital nets (R12). On every
optocoupler the anode pins alternate with the cathode pins, and an anode's resistor and its
neighbour cathode's buffer lie on opposite sides, so the two cross; laying the anodes alone
would decide every crossing against nets this stage does not route. So that no copper here
walls a later stage off, route(ctx) ends by probing every straddler SMD pad left without
copper: each must still reach a via site by an F.Cu stub of at most 5 mm from its outer end.
A pad that cannot is a failure of this stage.

COMPLETE: the island's nets (NiIsland completes them, NI_5V and NI_GND with stage 2's
planes), U63_VIN, ISO_5V_RTN, and OPTO_INTAN_SPARE2_OUT. Every other net with copper here
is a plane net or a later stage's, touched only.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402

STAGE = 4
NAME = "barrier-parts"
DUE = ["B-13", "B-13-ALL", "K-35/joined", "P-8"]

NI_ISLAND_NETS = (["BARCODE_NI", "EVT_STROBE_NI", "NI_5V", "NI_5V_FB_FILT", "NI_5V_FB_RAW",
                   "NI_GND", "PD1_COMP_NI", "PD2_COMP_NI", "RHS_STIM_OUT_NI", "RWD_CMD_NI",
                   "RWD_DLVR_NI", "STIM_TRIG_NI", "PGOOD_D48"]
                  + [f"EVT_D{k}_NI" for k in range(16)])
COMPLETE = sorted(NI_ISLAND_NETS + ["ISO_5V_RTN", "OPTO_INTAN_SPARE2_OUT", "U63_VIN"])

VIA = {"size": 0.6, "drill": 0.3}
W_ISO = 0.5          # ISO_PWR (N-5): U63_VIN, ISO_5V_RTN, ISO_5V
W_RET = 0.3          # C161's DGND return between L1's pads (0.8 mm gap, 0.25 mm each side)


def _r(v):
    return round(v, 4)


def _t(net, width, *pts, layer="F.Cu"):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


def fixed() -> list[dict]:
    P, Bx = placed.at, placed.box
    l1a, l1b = P("L1.1"), P("L1.2")
    c161a, c161b = P("C161.1"), P("C161.2")
    c155a, c155b, c156a, c156b = P("C155.1"), P("C155.2"), P("C156.1"), P("C156.2")
    c162a, c162b = P("C162.1"), P("C162.2")
    c137a, c137b, c138a, c138b = P("C137.1"), P("C137.2"), P("C138.1"), P("C138.2")
    u1, u2, u4, u6 = P("U63.1"), P("U63.2"), P("U63.4"), P("U63.6")
    nt4a, nt4b = P("NT4.1"), P("NT4.2")
    c9a, c9b, u2_3 = P("C9.1"), P("C9.2"), P("U2.3")
    # the arrangement this plan is written for (task 11 fix round 1): U63 across its line
    # with pins 1 and 2 west of it (DGND), 4 and 6 east (Intan), all in one row; C162 in a
    # row of its own, pad 1 west; C9 in U2.3's row, west of U2's line, pad 2 west of pad 1
    from types import SimpleNamespace as _NS
    for k, side in (("U63.1", -1), ("U63.2", -1), ("U63.4", 1), ("U63.6", 1), ("U2.3", -1)):
        got = IntanLine.outer(_NS(ref=k.split(".")[0], at=P(k)))
        assert got == (0, side), (k, got)
    assert len({P(f"U63.{n}")[1] for n in (1, 2, 4, 6)}) == 1, "U63's row"
    assert abs(c162a[1] - c162b[1]) < 0.01 and c162a[0] < c162b[0], "C162"
    assert abs(c9a[1] - u2_3[1]) < (Bx("U2.3")[3] - Bx("U2.3")[1]) / 2 and \
        c9b[0] < c9a[0] < Bx("U2.3")[0], "C9"
    # the outer halves: 0.3 to 0.6 mm from each U63 pin's centre, away from the split
    o1, o2 = u1[0] - 0.42, u2[0] - 0.46               # west (DGND side)
    o4, o6 = u4[0] + 0.31, u6[0] + 0.38               # east (Intan side)
    y_in = Bx("U63.1")[3] - 0.35                       # 0.35 mm inside the pads' south end
    # U63_VIN: from L1.2 at 45 degrees to the column between U63.1 and U63.2, down it, and
    # into U63.2's west half
    x_vin = (Bx("U63.1")[2] + Bx("U63.2")[0]) / 2
    vin_turn = (x_vin, l1b[1] + x_vin - l1b[0])
    vin_end = (o2, u2[1])
    # C161.2's return: south, west of C155, into C155.2, and east into U63.1's west half
    # ISO_5V and ISO_5V_RTN round C137 and C138: the output run between C137 and U63's pads,
    # the returns east of C138 and between its pads
    y_out = (Bx("C137.1")[3] + Bx("U63.6")[1]) / 2
    y_mid = (Bx("C138.2")[3] + Bx("C138.1")[1]) / 2
    x_rtn = Bx("C138.2")[2] + 0.6
    y_rtn = u6[1] - 0.25
    # C162: each pad from its outer half at 45 degrees toward its U63 pin, then straight in
    s1 = (c162a[0] - 0.43, c162a[1])
    s2 = (c162b[0] + 0.53, c162b[1])
    e1 = (o1 - 0.12, y_in - 0.0)
    e2 = (o6, y_in)
    k1 = (e1[0], s1[1] - (s1[0] - e1[0]))
    k2 = (e2[0], s2[1] - (e2[0] - s2[0]))
    x_p10 = Bx("C155.1")[2] + 0.85                     # P-10's vias, east of C155.1
    y_nt4 = (nt4b[1] + 0.25, nt4b[1] + 1.25)
    x_nt4 = Bx("NT4.2")[2] + 0.9
    return [
        # P-8: U63_VIN, L1.2 -> U63.2 on F.Cu, into pin 2's west (outer) half (B-13)
        _t("U63_VIN", W_ISO, l1b, vin_turn, (x_vin, u2[1] - 0.81), vin_end),
        # P-9: C161.2's return to U63.1 on F.Cu by C155.2, no via
        _t("DGND", W_ISO, c161b, (c161b[0], c155b[1]), c155b, (o1, c155b[1])),
        # P-9: C156.2 -> C161.2 on F.Cu
        _t("DGND", 0.4, c156b, (c161b[0], c156b[1] + c161b[0] - c156b[0]), c161b),
        # P-7, P-9: +5V, C161.1 -> L1.1 on their row; C155.1 and C156.1 onto C161.1
        _t("+5V", 0.8, c161a, (l1a[0], c161a[1])),
        _t("+5V", 0.8, c155a, (c161a[0], c155a[1] - (c161a[0] - c155a[0])), c161a),
        _t("+5V", 0.6, c156a, (c161a[0] - 0.79, c156a[1]), (c161a[0], c156a[1] + 0.79),
           c161a),
        # P-10: the converter's own +5V branch to the plane, two vias east of C155.1
        _t("+5V", 0.6, c155a, (x_p10, c155a[1]), (x_p10, c155a[1] + 2.03)),
        _v("+5V", x_p10, c155a[1] + 1.03), _v("+5V", x_p10, c155a[1] + 2.03),
        # B-13: C162.1 (DGND) from its west half to U63.1's west half, on F.Cu
        _t("DGND", W_ISO, s1, k1, e1),
        # B-13, G-6: ISO_5V_RTN, C162.2 from its east half to U63.6's east half; U63.6 ->
        # NT4.1; C138.2 east of C138 and down onto it; C137.2 between C138's pads onto that
        _t("ISO_5V_RTN", W_ISO, s2, k2, e2),
        _t("ISO_5V_RTN", W_ISO, (o6, y_rtn), (nt4a[0] - 0.6, y_rtn)),
        _t("ISO_5V_RTN", W_ISO, c138b, (x_rtn, c138b[1]), (x_rtn, y_rtn)),
        _t("ISO_5V_RTN", W_ISO, c137b, (c137b[0], y_mid), (x_rtn, y_mid)),
        # the output capacitors' ISO_5V: C138.1 -> U63.4's east half, between C137 and U63's
        # pads; C137.1 onto that run
        _t("ISO_5V", W_ISO, c138a, (c138a[0], y_out), (o4 + 0.45, y_out),
           (o4, y_out + 0.45), (o4, u4[1] - 1.05)),
        _t("ISO_5V", W_ISO, c137a, (c137a[0], y_out)),
        # G-6: NT4.2 into INTAN_GND by two vias beside the tie
        _t("INTAN_GND", W_ISO, nt4b, (x_nt4, nt4b[1]), (x_nt4, y_nt4[1])),
        _v("INTAN_GND", x_nt4, y_nt4[0]), _v("INTAN_GND", x_nt4, y_nt4[1]),
        # P-3: C9 at U2's primary; C9.1 -> U2.3's west (outer) half on its row, C9.2 to DGND
        _t("+12V", W_ISO, c9a, (u2_3[0] - 0.3, c9a[1])),
        _t("DGND", W_ISO, c9b, (c9b[0] - 1.125, c9b[1])),
        _v("DGND", c9b[0] - 1.125, c9b[1]),
    ]


def keep_off() -> list[tuple]:
    """P-10: the converter's +5V branch's outer-layer copper, as rectangles (x0, y0, x1, y1)
    that no other +5V pad's way to its plane may enter: each of fixed()'s +5V segments and
    vias, KEEP_OFF mm round (the clearance, and a via's or a track's half-width)."""
    out = []
    for f in fixed():
        if "track" in f and f["track"]["net"] == "+5V":
            pts = f["track"]["pts"]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                out.append((min(ax, bx) - KEEP_OFF, min(ay, by) - KEEP_OFF,
                            max(ax, bx) + KEEP_OFF, max(ay, by) + KEEP_OFF))
        if "via" in f and f["via"]["net"] == "+5V":
            x, y = f["via"]["at"]
            out.append((x - KEEP_OFF, y - KEEP_OFF, x + KEEP_OFF, y + KEEP_OFF))
    return out


KEEP_OFF = 0.8


def zones() -> list[dict]:
    return []                      # every plane is stage 2's


# The engine's part on the Intan line: (pin, its partner pad), each pin on F.Cu only.
BYPASS = [("U65.12", "C142.1")]
# U65's supply pins are not adjacent (9 and 12 on the Intan side, 1, 4 and 8 on the DGND
# side), and a track from one of them to its capacitor would wall off the output between:
# U65.9 -> C142.2 crosses pins 10 and 11, U65.4 -> C141.1 pin 3 (RHS_STIM_OUT, R12's) and
# U65.1 -> C141.2 pin 2. So pins 9, 8, 4 and 1, and C142.2 and C141, take their planes by
# vias of their own (K-35/other-part, U65's clause, is NOT CHECKED: no source pairs its pins).
PLANE_ONLY = ["U65.9", "C142.2", "U65.4", "U65.1", "U65.8", "C141.1", "C141.2"]
PULLUPS = [("U65.11", "R174"), ("U65.10", "R180"), ("U65.2", "R186")]
INTAN_OPTOS = ("U65",)
# every straddler and the barrier line it is on
LINES = dict(chk.STRADDLER_LINE)
PROBE_TRACK = 5.0                 # a later stage's escape: an F.Cu stub to a via site
RESERVE_TRACK = 0.45              # reserve(): the stub's half-width, clearance and margin
RESERVE_VIA = 0.75                # reserve(): the via's radius, clearance and margin


def nets(board_nets: list[str]) -> list[str]:
    touched = {(f.get("track") or f.get("via"))["net"] for f in fixed()}
    touched |= set(NI_ISLAND_NETS)
    return [n for n in board_nets if n in touched]


def layers(net: str) -> tuple[str, ...]:
    return ("F.Cu", "B.Cu")


def order(nets: list[str]) -> list[str]:
    return []                      # route(ctx) lays everything


class IntanLine:
    """U64's and U65's bypasses and pull-ups on the engine, with NiIsland's primitives
    turned for any barrier line: a straddler pad is a terminal only in its half away from
    its line, and F.Cu is fenced between neighbouring pads from their outer ends toward the
    slot (NiIsland.add_fences, for both sides of a part and either axis)."""

    def __init__(self, grid, result, rules, log=print):
        self.g, self.res, self.R, self.say = grid, result, rules, log
        self.P = {p.key: p for p in grid.pads}
        self.failed, self.fences = [], []
        self.reserved = []          # [(net, Area)]: later stages' escapes (reserve())

    @staticmethod
    def outer(p):
        """(axis index, sign): the pad's outer direction, away from its barrier line."""
        axis, line = LINES[p.ref]
        i = 0 if axis == "x" else 1
        return i, (1 if p.at[i] > line else -1)

    def term(self, key, layers=("F.Cu",)):
        from hardware.gen.route.search import Area
        p = self.P[key]
        layers = [la for la in layers if la in p.layers]  # an SMD pad is on F.Cu only
        if p.ref not in LINES:
            return p
        i, s = self.outer(p)
        c = p.at[i]
        poly = [tuple(p.at[k] + 0.9 * (q[k] - p.at[k]) for k in (0, 1)) for q in p.polygon]
        out = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            ina, inb = s * (a[i] - c) >= 0, s * (b[i] - c) >= 0
            if ina:
                out.append(a)
            if ina != inb:
                t = (c - a[i]) / (b[i] - a[i])
                q = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
                q[i] = c
                out.append(tuple(q))
        return Area(tuple(out), tuple(layers))

    def add_fences(self, refs):
        from hardware.gen.route.search import rect_area
        for ref in refs:
            axis, line = LINES[ref]
            i = 0 if axis == "x" else 1
            j = 1 - i
            for side in (-1, 1):
                pads = [p for p in self.P.values() if p.ref == ref and p.smd
                        and side * (p.at[i] - line) > 0]
                if not pads:
                    continue
                bb = [p.bbox for p in pads]
                bands = sorted((b[j], b[j + 2]) for b in bb)
                edges = [bands[0][0] - 1.5] + [v for b in bands for v in b] + \
                    [bands[-1][1] + 1.5]
                if side > 0:          # pads beyond the line: from the line to their outer end
                    lo, hi = line, max(b[i + 2] for b in bb) - 0.35
                else:
                    lo, hi = min(b[i] for b in bb) + 0.35, line
                for a, b in zip(edges[0::2], edges[1::2]):
                    if b - a > 1e-6:
                        r = [0.0] * 4
                        r[i], r[i + 2] = lo, hi
                        r[j], r[j + 2] = a + 0.01, b - 0.01
                        self.fences.append(rect_area(*r, ["F.Cu"]))

    def go(self, label, net, src, dst, layers, quiet=False, commit=True, **kw):
        from hardware.gen.route.search import route_connection
        kw["avoid"] = list(kw.get("avoid", [])) + self.fences + [
            a for n, a in self.reserved if n != net]
        t = time.time()
        path = route_connection(self.g, net, src, dst, layers, **kw)
        if path is None:
            if not quiet:
                self.failed.append(label)
                self.say(f"FAILED {label} ({time.time() - t:.1f}s)")
            return None
        if commit:
            self.res.add_path(path)
            self.g.add_copper(self.res)
        return path

    def connect(self, a, b, layers=("F.Cu",), **kw):
        net = self.P[a].net
        assert net == self.P[b].net, (a, b)
        return self.go(f"{a}-{b}", net, [self.term(a, layers)], [self.term(b, layers)],
                       layers, **kw)

    def to_plane(self, key, tree=False, reach=5.0, max_track=6.0, max_cost=6.0):
        """An SMD pad to its plane by an F.Cu stub to a via of its own (NiIsland.to_plane);
        with `tree` (R1d's pull-up form), first onto its net's copper within `reach` mm for
        at most `max_track` mm of track. A capacitor's pads never take the tree: their own
        copper (the bypass track) is that copper, and the plane would be left unreached."""
        from hardware.gen.route.search import Copper, ViaSite
        from hardware.gen.route.search import rect_area
        net = self.P[key].net
        x0, y0, x1, y1 = self.P[key].bbox
        # P-10 (task 11): no other +5V pad reaches the plane over the converter's branch
        avoid = [rect_area(*r, ["F.Cu"]) for r in keep_off()] if net == "+5V" else []
        if tree:
            near = Copper(net, clip=(x0 - reach, y0 - reach, x1 + reach, y1 + reach))
            p = self.go(f"plane-{key}", net, [self.term(key)], [near], ("F.Cu",),
                        allow_via=False, max_cost=max_track, quiet=True, avoid=avoid)
            if p is not None:
                return p
        return self.go(f"plane-{key}", net, [self.term(key)], [ViaSite()], ("F.Cu",),
                       allow_via=False, max_cost=max_cost, avoid=avoid)

    def route(self):
        self.add_fences(INTAN_OPTOS)
        for pin, cap in BYPASS:                       # K-35: pin to its own capacitor
            self.connect(pin, cap, ("F.Cu",), allow_via=False)
        own = {self.P[k].net for k in [c for _, c in BYPASS] + PLANE_ONLY} | {
            self.P[k].net for k, _ in PULLUPS}
        self.reserve()
        self.reserved = [(n, a) for n, a in self.reserved if n not in own]
        for key in [cap for _, cap in BYPASS] + PLANE_ONLY:   # each to its plane, own via
            self.to_plane(key)
        # each pull-up's supply to its plane, then each output to its own pull-up (K-34).
        # Rev B: supply first, as the plane vias above, so that no output run boxes a supply
        # pad in (R186's run from U65.2 otherwise closes round R186.1 against U65.1's via)
        for _, r in PULLUPS:
            self.to_plane(f"{r}.1", tree=True)
        for pin, r in PULLUPS:
            self.connect(pin, f"{r}.2", ("F.Cu", "B.Cu"))
        return self.failed

    def reserve(self):
        """Task 11 (ruling 184 (d)): before this stage's plane vias and pull-ups, each
        straddler pad that probe() will ask about gets its escape found now and kept clear
        of this stage's other copper: the F.Cu stub and its via site, RESERVE_TRACK and
        RESERVE_VIA mm round (nothing is committed; the later stage finds its own way, and
        this one is left it). On the fiber board U65's pin 3 (RHS_STIM_OUT) has C141 0.8 mm
        beyond its outer end and pins 2 and 4's copper either side, and was walled off."""
        from hardware.gen.route.search import ViaSite, rect_area, route_connection
        from hardware.gen.route.stages.ni_island import band
        fences, self.fences = self.fences, []
        self.add_fences(sorted(r for r in LINES if r != "C162"))
        for key in self.unrouted():
            p = self.P[key]
            path = route_connection(self.g, p.net, [self.term(key)], [ViaSite()], ("F.Cu",),
                                    allow_via=False, max_cost=PROBE_TRACK, avoid=self.fences)
            if path is None:
                continue
            for t in path.tracks():
                for a, b in zip(t["pts"], t["pts"][1:]):
                    self.reserved.append((p.net, band(a, b, RESERVE_TRACK)))
            for v in path.vias():
                x, y = v["at"]
                h = RESERVE_VIA
                self.reserved.append((p.net, rect_area(x - h, y - h, x + h, y + h,
                                                       ["F.Cu", "B.Cu"])))
        self.fences = fences

    def unrouted(self):
        """The straddler SMD pads of nets of two or more pins with no copper yet."""
        count = {}
        for p in self.g.pads:
            count[p.net] = count.get(p.net, 0) + 1
        out = []
        for key, p in sorted(self.P.items()):
            if p.ref not in LINES or not p.smd or not p.net or count[p.net] < 2:
                continue
            if any(self.g.objs[i].kind != "pad" for i in self.g.copper_objs(p.net)):
                continue                              # it has copper: it has left
            out.append(key)
        return out

    def probe(self):
        """Every straddler SMD pad of a net of two or more pins, still without copper,
        reaches a via site by an F.Cu stub of at most PROBE_TRACK mm from its outer end,
        inside every straddler's fences (nothing is committed). Returns those that
        cannot."""
        from hardware.gen.route.search import ViaSite, route_connection
        self.fences = []
        self.add_fences(sorted(r for r in LINES if r != "C162"))
        stuck = []
        for key in self.unrouted():
            p = self.P[key]
            path = route_connection(self.g, p.net, [self.term(key)], [ViaSite()], ("F.Cu",),
                                    allow_via=False, max_cost=PROBE_TRACK,
                                    avoid=self.fences)
            if path is None:
                stuck.append(key)
        return stuck


def route(ctx) -> None:
    from hardware.gen.route.stages.ni_island import NiIsland
    say = print
    t = time.time()
    def inside(q):                 # the NI region (rev B fiber: x 145 to 213, y 0 to 90)
        return chk.NI_X0 < q.at[0] < chk.NI_X1 and q.at[1] < chk.NI_Y1
    island = {p.net for p in ctx.grid.pads if p.net and inside(p)}
    island = {n for n in island if all(inside(q) for q in ctx.grid.pads if q.net == n)}
    # The island on its own grid over ni_island.WIN, as R1d tuned and proved it: the
    # engine's search windows are clipped to the grid, so the board-wide grid gives the
    # same plan different windows, and different (equally legal) copper.
    from hardware.gen.route.grid import Grid
    from hardware.gen.route.stages.ni_island import WIN
    g = Grid(WIN, rules=ctx.rules)
    g.add_obstacles(ctx.obstacles)
    for r in ctx.earlier:
        g.add_copper(r)
    g.add_copper(ctx.result)
    ni = NiIsland(g, ctx.result, ctx.rules, island, log=say)
    for label in ni.route(planes=False):
        ctx.failed[label] = [label]
    ctx.grid.add_copper(ctx.result)
    say(f"NI island: {time.time() - t:.0f} s, {len(ni.failed)} failed")
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    for label in line.route():
        ctx.failed[label] = [label]
    stuck = line.probe()
    say(f"Intan line: {len(line.failed)} failed; escape probe: {len(stuck)} pads walled off "
        f"{stuck}")
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]
