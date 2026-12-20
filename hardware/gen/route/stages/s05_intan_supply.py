"""Stage 5 (task R6; rev B, task 9; re-cut for the four-sided fiber board, task 11): the
Intan supply chain, routing-brief §3 step 5.

U2's isolated secondary through the two pi filters to the LDOs U3 (TPS7A4901, +12 V) and,
rev B (ruling 89), U4 (ADP7182, -12 V, TSOT-23-5 with no PowerPAD), the LDOs' FB/ADJ and
NR parts, and every ISO_PWR branch stage 2's planes do not reach (P-4 to P-6, N-5, N-12;
plan, Notes from R3). Board frame, mm, y down; every via 0.6 mm on a 0.3 mm drill (N-14).

Rev A laid this stage as hand-planned fixed pieces at rev A's coordinates. Rev B (task 9,
2026-12-07) lays it on the engine from the placed pads: each connection below is one search
with its layers, whether it may take a via, and where it may not go, in an order that keeps
each later connection's way open. Only P-6's PowerPAD vias, U3's pin-4 tie and each pi
filter's raw drop (a stub from C10.1 and C16.1 to a via under it) are fixed pieces (the
engine places no via in a pad, N-16, the tie passes pin 3 at 0.25 mm, under the engine's
grid margin, and the drop's via is placed, not searched for), computed from the pads. What rev A's docstring argued is kept as
the plan the searches carry out:

THE PI FILTERS (P-4: "U2 pin 5 -> C10 -> FB1 -> C11 -> U3 ... U2 pin 4 -> C16 -> FB2 -> C17
-> U4. No branch is taken off before the LDOs"). Task 11: each ferrite stands north-south with
its raw pad (1) south, the input capacitor north-west of it beside U2's pin and the output
capacitor due south of it, so the filtered copper must pass the raw pad: the raw arc is
confined to the input's side (west) of the ferrite's axis and the filtered arc to the east
(`within`), so input and output never run side by side (P-4's [engineering judgment] "must
not couple round the ferrite"). Each filter capacitor's pad 1 is entered from the side
opposite its leaving copper: the raw input from U2 arrives at C10.1 (C16.1) from the south,
by B.Cu to a via under the pad; the arc leaves it by another side. Rev B's R258 and R259 (U2's
secondary loads, on the raw nets at U2's pins) take their pin by F.Cu.

THE LDOs (P-5, P-6). Each input and output capacitor joins its pin on F.Cu with no via
(SBVS121E §9.1.3, P-5/no-via): C11.1 feeds U3 pin 8 (IN); C14 and C15 are pin 1's (OUT);
C17.1 feeds U4 pin 2 (VIN); C20 and C21 are U4 pin 5's (VOUT). Each EN is tied to its IN:
U4's pin 3 beside pin 2 on F.Cu; U3's pin 5 is boxed in by pin 6's NR/SS run to C12 and by
pad 9, so it may take a via pair (rev A's B.Cu tie). FB and NR/SS (U3_FB, U3_NRSS; rev B's
U4_ADJ and U4_NR) are Default-class tracks, SHORT (P-5); NR/SS to C12 has no via. P-6: U3's
pad 9 carries four vias to the In1.Cu INTAN_GND plane (2 x 2 at 0.8 x 1.0 mm,
[engineering judgment]) and pin 4 joins it on F.Cu; C14.2 and C15.2 drop into it. Task 11:
C15 stands south of C14, its pad 2 between C14.1 and its own pad 1, so C15.1 takes pin 1 due
east, C14.1 comes onto C15.1 round C15's west side, and C15.2 joins pad 9 due east (rev B
took C15.2 through C14.2). U4 (rev B) has no PowerPAD: its GND pin 1 takes the plane by a via
of its own.

THE PLANE VIAS. A via that joins a plane must stand in that plane's own fill on In4.Cu:
ISO_5V in its block, ISO_N12 in its strip, spine and U4 band, ISO_P12 elsewhere in the
island (stage 2's rectangles, read from its module); each plane via's search is barred
from placing it anywhere else (via_avoid), 0.8 mm in from each edge. A via in passing (a
B.Cu run's) joins no plane and may stand anywhere. INTAN_GND's In1.Cu plane is the
island's whole: its vias keep out of ISO_N12's narrow rectangles (every one but U4's band,
task 11), where an antipad would neck a 3 to 5 mm plane.

THE ISO_PWR BRANCHES THE PLANES DO NOT REACH (Notes from R3). ISO_5V: TP12 to a via in its
block; C158.1, U75.20, D39.2 and R260.1 (rev B's ISO_5V power-good LED) joined onto that
copper. The INA105s (rev B: U39 and U41 only): pin 7 (ISO_P12) to its capacitor and on to a
plane via; pin 4 (ISO_N12) to its capacitor and a via in the strip. Nothing is laid north of
the INA105 rows' input pins (1 to 4) and the island's band, where B-17/B-18's sense pairs
arrive (stage 7).

COMPLETE: the ISO_PWR nets this stage finishes and the four FB/ADJ and NR/SS nets. INTAN_GND
is touched, not complete.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402

STAGE = 5
NAME = "intan-supply"
DUE = ["P-5", "P-5/no-via", "P-8"]
COMPLETE = ["ISO_5V", "ISO_N12", "ISO_N15_FILT", "ISO_N15_RAW", "ISO_P12", "ISO_P15_FILT",
            "ISO_P15_RAW", "U3_FB", "U3_NRSS", "U4_ADJ", "U4_NR"]
GND = "INTAN_GND"
F, B = "F.Cu", "B.Cu"
ALL = chk.COPPER_LAYERS
VIA = {"size": 0.6, "drill": 0.3}
W_TIE = 0.3          # U3 pin 4 to pad 9 (passes pin 3 at 0.25 mm)
W_RAW = 0.5          # the raw 15 V nets' width (their net class, read from the rules)
# each pi filter's input capacitor and its raw net: the raw input arrives by a via under
# the capacitor's pad 1
RAW_DROPS = (("C10", "ISO_P15_RAW"), ("C16", "ISO_N15_RAW"))
VIA_IN = 0.8         # a plane via stands this far inside its plane's rectangle
INA105S = (("U39", "C88", "C89"), ("U41", "C92", "C93"))


def _r(v):
    return round(v, 4)


def _t(net, width, *pts, layer=F):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[_r(p[0]), _r(p[1])] for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [_r(x), _r(y)], **VIA}}


def fixed() -> list[dict]:
    """P-6: U3's four PowerPAD vias and pin 4's F.Cu tie into pad 9, from the pads."""
    x9, y9 = placed.at("U3.9")
    out = [_v(GND, x9 + dx, y9 + dy) for dx in (-0.4, 0.4) for dy in (-0.5, 0.5)]
    x4, y4 = placed.at("U3.4")
    b4, b9 = placed.box("U3.4"), placed.box("U3.9")
    if b4[3] - b4[1] > b4[2] - b4[0]:
        # task 11: U3 turned, its pin rows east-west and pad 9 north of pins 1 to 4. Out of
        # pin 4 due north along its own axis, which is pad 9's east edge (pin 3 0.25 mm off)
        assert b4[3] > b9[3] and b9[0] < x4 - W_TIE / 2 < b9[2], (b4, b9)
        out.append(_t(GND, W_TIE, (x4, y4), (x4, b9[3] - 0.2)))
        return out + raw_drops()
    x0 = b4[2]                                     # pin 4's inner (east) end
    xp = b9[0]                                     # pad 9's west edge
    # out of pin 4 along its own line (0.25 mm under pin 3), then up into pad 9
    out.append(_t(GND, W_TIE, (x0 - 0.275, y4), (x0 + 0.325, y4),
                  (xp + 0.185, y4 - 0.275)))
    return out + raw_drops()


RAW_PIN = {"C10": "U2.5", "C16": "U2.4"}   # each input capacitor's U2 secondary pin


def raw_via(cin: str) -> tuple[float, float]:
    """The raw input's via under the filter capacitor's pad 1, 0.95 mm south of its edge.
    Planned for pad 1 standing over its U2 pin (task 11 fix round 1 asserts it): the via
    lies between the two, over the pin's width."""
    v = (placed.at(f"{cin}.1")[0], placed.box(f"{cin}.1")[3] + 0.95)
    u = placed.box(RAW_PIN[cin])
    assert u[0] < v[0] < u[2] and v[1] + VIA["size"] / 2 < u[1], (cin, v, u)
    return v


def raw_drops() -> list[dict]:
    """Each pi filter's raw input: from inside the capacitor's pad 1 south to its via."""
    out = []
    for cin, net in RAW_DROPS:
        x, y1 = placed.at(f"{cin}.1")[0], placed.box(f"{cin}.1")[3]
        v = raw_via(cin)
        out += [_t(net, W_RAW, (x, y1 - 0.3), v), _v(net, *v)]
    return out


def zones() -> list[dict]:
    return []                      # every plane is stage 2's


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in set(COMPLETE) | {GND}]


def layers(net: str) -> tuple[str, ...]:
    return (F, B)


def order(nets: list[str]) -> list[str]:
    return []                      # route(ctx) lays them


# ---- where a plane via may stand ------------------------------------------------------------
def _inset(r, d=VIA_IN):
    return (r[0] + d, r[1] + d, r[2] - d, r[3] - d)


def plane_rects() -> dict:
    """{net: [(x0, y0, x1, y1)]}: where each net's plane via may stand (stage 2's
    rectangles, VIA_IN in from each edge). ISO_P12 and INTAN_GND: the island, less the
    rectangles of the planes over ISO_P12 (ISO_P12), less ISO_N12's narrow rectangles
    (INTAN_GND: every one but U4's band, task 11). Task 11: the island stands on the rack
    edge (y 0) with its band toward the DGND strip at INTAN_LINE_Y."""
    import s02_planes as s02
    isl = (chk.INTAN_X0 + 1.25, 0.0, chk.INTAN_X1 - 1.25, chk.INTAN_LINE_Y - 1.25)
    n12 = s02.ison12_rects()
    return {"ISO_5V": [_inset(r) for r in s02.iso5v_rects()],
            "ISO_N12": [_inset(r) for r in n12],
            "ISO_P12": [_inset(isl)], "INTAN_GND": [_inset(isl)],
            "_not": {"ISO_P12": [_inset(r, -VIA_IN) for r in s02.iso5v_rects() + n12],
                     "INTAN_GND": [_inset(r, -VIA_IN) for r in n12[1:]]}}


def via_bars(net: str) -> list:
    """Areas where no via of `net` may stand: everything outside its rectangles (cut on the
    grid of their edges), and for ISO_P12 and INTAN_GND the planes' rectangles they must
    keep out of."""
    from hardware.gen.route.search import rect_area
    pr = plane_rects()
    ok = pr[net]
    bad = pr["_not"].get(net, [])
    xs = sorted({0.0, chk.BOARD_W} | {v for r in ok + bad for v in (r[0], r[2])})
    ys = sorted({0.0, chk.BOARD_H} | {v for r in ok + bad for v in (r[1], r[3])})
    inside = lambda x, y, rs: any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in rs)  # noqa
    out = []
    for xa, xb in zip(xs, xs[1:]):
        for ya, yb in zip(ys, ys[1:]):
            cx, cy = (xa + xb) / 2, (ya + yb) / 2
            if not inside(cx, cy, ok) or inside(cx, cy, bad):
                out.append(rect_area(xa, ya, xb, yb, ALL))
    return out


# ---- the searches -------------------------------------------------------------------------
class Supply:
    def __init__(self, ctx, log=print):
        from s04_barrier_parts import IntanLine
        self.line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=log)
        self.P = self.line.P
        self.say = log
        self.bars = {}
        # B-17/B-18 (stage 7): nothing of this stage between the INA105 rows' inputs (pins
        # 1 to 4, the row toward the island's band) and the band. Task 11: that row is the
        # rows' southmost, the band at INTAN_LINE_Y south of it; pin 4 (ISO_N12) is east
        from hardware.gen.route.search import rect_area
        y_in = max(self.P[f"{u}.1"].bbox[3] for u, *_ in INA105S)
        x0 = min(self.P[f"{u}.1"].bbox[0] for u, *_ in INA105S) - 2.0
        x1 = max(self.P[f"{u}.4"].bbox[2] for u, *_ in INA105S) + 3.0
        assert y_in < chk.INTAN_LINE_Y, y_in
        self.north = rect_area(x0, y_in + 0.1, x1, chk.INTAN_LINE_Y, (F, B))
        # P-6: no copper of a net not the LDO's own under its courtyard, on any layer. Task
        # 11: U4_NR's C164-R262 join (F and B) ran under U4 on B.Cu without this
        self.p6 = [(rect_area(*placed.footprint(u).crtyd, (F, B)),
                    {q.net for q in placed.pads_of(u) if q.net}) for u in ("U3", "U4")]

    def bar(self, net):
        if net not in self.bars:
            self.bars[net] = via_bars(net)
        return self.bars[net]

    @property
    def failed(self):
        return self.line.failed

    def go(self, label, net, src, dst, layers, **kw):
        kw["avoid"] = list(kw.get("avoid", [])) + [self.north] + [
            a for a, own in self.p6 if net not in own]
        return self.line.go(label, net, src, dst, layers, **kw)

    def link(self, a, b, layers=(F,), **kw):
        """Pad a to pad b."""
        net = self.P[a].net
        assert net == self.P[b].net, (a, b)
        kw.setdefault("allow_via", len(layers) > 1)
        return self.go(f"{a}-{b}", net, [self.line.term(a, layers)],
                       [self.line.term(b, layers)], layers, **kw)

    def tree(self, key, layers=(F,), **kw):
        """Pad `key` onto its net's copper (tracks, vias, and pads already joined)."""
        from hardware.gen.route.search import Copper
        net = self.P[key].net
        kw.setdefault("allow_via", len(layers) > 1)
        return self.go(f"tree-{key}", net, [self.line.term(key, layers)],
                       [Copper(net, pads=False)], layers, **kw)

    def plane(self, key, max_cost=8.0, **kw):
        """Pad `key` to a via of its own in its plane's fill, by an F.Cu stub."""
        from hardware.gen.route.search import ViaSite
        net = self.P[key].net
        return self.go(f"plane-{key}", net, [self.line.term(key)], [ViaSite()], (F,),
                       allow_via=False, max_cost=max_cost, via_avoid=self.bar(net), **kw)

    def box(self, key):
        return self.P[key].bbox

    # -- the parts ------------------------------------------------------------------------
    def filters(self):
        """Each pi filter: the raw arc on the input capacitor's side of the ferrite's axis,
        the filtered arc on the other, and the raw input from U2 into the capacitor's south
        end by a via under it. Task 11: the ferrites stand north-south (pad 1, raw, south),
        both input capacitors west of them beside U2's pins and both output capacitors south;
        +15 V's chain is laid first, and -15 V's raw arc goes round it on the north (nested
        arcs, no crossing; N-12's 0.6 mm is the rules' clearance)."""
        from hardware.gen.route.search import Copper, rect_area
        for cin, fb, cout, u2, r in (("C10", "FB1", "C11", "U2.5", "R258"),
                                     ("C16", "FB2", "C17", "U2.4", "R259")):
            raw, filt = self.P[f"{cin}.1"].net, self.P[f"{cout}.1"].net
            xa = self.P[f"{fb}.1"].at[0]                       # the ferrite's axis
            assert self.box(f"{cin}.1")[2] < xa, (cin, fb)     # the input west of it
            y0 = self.box(f"{cin}.1")[1] - 4.0
            self.link(f"{cin}.1", f"{fb}.1", (F,),
                      within=[rect_area(self.box(f"{cin}.1")[0] - 0.6, y0, xa + 0.3,
                                        self.box(f"{fb}.1")[3] + 0.1, (F,))])
            self.link(f"{fb}.2", f"{cout}.1", (F,),
                      within=[rect_area(xa - 0.3, self.box(f"{fb}.2")[1] - 0.1, xa + 3.5,
                                        self.box(f"{cout}.1")[3] + 0.1, (F,))])
            # the raw input: fixed()'s via under the capacitor's pad 1, then U2's pin to it
            # on B.Cu
            assert dict(RAW_DROPS)[cin] == raw and self.line.R.width(raw) == W_RAW
            x, _ = v = raw_via(cin)
            self.go(f"{u2}-{cin}", raw, [self.line.term(u2, (B,))],
                    [Copper(raw, layers=(B,), clip=(x - 0.5, v[1] - 0.5, x + 0.5, v[1] + 0.5))],
                    (B,), allow_via=False)
            self.link(u2, f"{r}.1", (F,), allow_via=False)

    def u3(self):
        # FB first (pin 2 west to C13.1, on to R2.1, and R1.2 onto them), then OUT
        self.link("U3.2", "C13.1", allow_via=False)
        self.link("C13.1", "R2.1", allow_via=False)
        self.tree("R1.2", allow_via=False)
        # Task 11: C15 stands south of C14, its INTAN_GND pad (2) between C14.1 and its own
        # pad 1, and both west of pin 1. C15.1 takes the pin due east; C14.1 comes down onto
        # C15.1 round C15's west side, so the run between C15 and pad 9 stays open for C15.2
        # (C14.1 straight to the pin walled C15.2 in). C13.2 then joins onto C14.1, west of
        # U3 (round R2 and R1, which R1.1's tree then meets): east of it, the run round U3
        # walls in pins 5 to 8, whose links come later
        from hardware.gen.route.search import rect_area
        self.link("C15.1", "U3.1", allow_via=False)          # P-5/no-via
        self.link("C14.1", "C15.1", allow_via=False)         # P-5/no-via, through C15.1
        west = rect_area(self.box("R1.2")[0] - 2.5, self.box("C14.1")[1] - 1.0,
                         self.box("C13.2")[2] + 0.3, self.box("C13.2")[3] + 2.5, (F,))
        self.link("C13.2", "C14.1", allow_via=False, within=[west])
        self.tree("R1.1", allow_via=False)
        # NR/SS: pin 6 to C12.1, no via; IN: C11.1 to pin 8, no via; EN (pin 5) onto IN
        self.link("U3.6", "C12.1", allow_via=False)
        self.link("C11.1", "U3.8", allow_via=False)          # P-5/no-via
        self.tree("U3.5", (F, B))
        # the PowerPAD's grounds: C14.2, C15.2 (task 11: due east, not onto C14.2, which C14.1
        # stands between) and C12.2 into pad 9
        self.link("C14.2", "U3.9", allow_via=False)
        self.link("C15.2", "U3.9", allow_via=False)
        if self.link("C12.2", "U3.9", allow_via=False, quiet=True) is None:
            self.plane("C12.2")

    def u4(self):
        self.link("C20.1", "U4.5", allow_via=False)          # P-5/no-via
        self.link("C21.1", "U4.5", allow_via=False)          # P-5/no-via
        self.tree("R262.1", allow_via=False)
        self.tree("R3.1", allow_via=False)
        self.link("C17.1", "U4.2", allow_via=False)          # P-5/no-via
        self.link("U4.3", "U4.2", allow_via=False)           # EN to VIN
        self.link("U4.4", "C164.2", allow_via=False)
        self.link("R4.1", "C164.2", allow_via=False)
        self.tree("R3.2", (F, B))
        self.link("C164.1", "R262.2", (F, B))

    def ina105(self):
        for u, cp, cn in INA105S:
            self.link(f"{u}.7", f"{cp}.1", allow_via=False)
            self.link(f"{u}.4", f"{cn}.1", allow_via=False)

    def iso5v(self):
        """TP12 to a via in the ISO_5V block; C158.1 onto that copper (before anything
        else of its own, so that it joins the block's and not U75.20's); then U75.20,
        D39.2 and R260.1 onto the net's copper, the long runs on B.Cu (F.Cu 4x the price:
        the island's south is the RHS stimulus parts' and the Intan connectors' F.Cu)."""
        self.plane("TP12.1", max_cost=12.0)
        # U65's LED resistors' ISO_5V pads (R183, R185), each to the block by a via
        self.plane("R183.1")
        self.plane("R185.1")
        cheap_b = {"layer_cost": {F: 4.0}}
        self.tree("C158.1", (F, B), **cheap_b)
        self.link("U75.20", "C158.1", allow_via=False)
        self.tree("D39.2", (F, B), **cheap_b)
        self.tree("R260.1", (F, B), **cheap_b)

    def planes(self):
        """Each plane net's copper to its plane by a via of its own, and each ground pad."""
        for key in ("R1.1", "C20.1", "C88.1", "C92.1", "C89.1", "C93.1"):
            self.plane(key)
        for key in ("C10.2", "C11.2", "C16.2", "C17.2", "C20.2", "C21.2", "R2.2", "R4.2",
                    "U4.1", "C158.2", "C88.2", "C89.2", "C92.2", "C93.2"):
            self.plane(key)

    def route(self):
        for name, fn in (("filters", self.filters), ("u3", self.u3), ("u4", self.u4),
                         ("ina105", self.ina105), ("iso5v", self.iso5v),
                         ("planes", self.planes)):
            t = time.time()
            fn()
            self.say(f"phase {name}: {time.time() - t:.1f}s, failed so far {len(self.failed)}")
        return self.failed


def route(ctx) -> None:
    s = Supply(ctx)
    for label in s.route():
        ctx.failed[label] = [label]
