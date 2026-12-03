"""Stage 4 (task R5): the parts on the barriers, routing-brief §3 step 4.

The straddlers that sit across the two isolation slots, their bypasses and pull-ups, and
the optocouplers' output escapes (B-12, B-13, P-3, P-7 to P-10, K-34, K-35, G-6). Board
frame, mm, y down; every via 0.6 mm on a 0.3 mm drill (N-14); no via in, or within 0.2 mm
of, an SMD pad (N-16); every straddler pad left from its outer end, away from its slot
(B-13, routing-brief §4.1).

THE NI ISLAND (U56-U62 and everything west of x = 70) is task R1d's tuned plan,
`ni_island.NiIsland(...).route(planes=False)`, unchanged: its planes are stage 2's (plan,
Notes from R3). It routes each bypass to its own pin pair on F.Cu (K-35), each output to
its own pull-up (K-34), each of pins 11-14 out of its outer end along its own line, through
J2's via window x 65.80-66.05 (routing-brief §6; the via there is permitted, not required),
pin 16 to its bypass on F.Cu (J3), the U62 output filter (B-22, DNP, routed as fitted), and
every J45 escape and join, so it completes every net of the island. It is searched on a
grid of its own over ni_island.WIN, as R1d tuned it: the engine clips each search window to
its grid, so on the board-wide grid the same plan meets other windows and lays other
(equally legal) copper (98 of 119 vias in common, 120 vias in all). On the island's grid
it lays R1d's tuned candidate's copper exactly (bakeoff/tuned/route-ni.json: 436 track
segments and 119 vias, all identical).

THE INTAN LINE (y = 165), hand-planned in fixed(), because routing-brief §3 step 4 asks for
it "tight and fixed in shape":

- P-8, U63_VIN: L1.2 -> U63.2, one 0.5 mm F.Cu track (ISO_PWR, N-5), 5.5 mm, no via, no
  pour, nothing else on the node; it enters U63.2 north of its centre (B-13).
- P-9, the input loop C161 -> L1 -> U63.2 -> U63.1 -> C161 on L1 (F.Cu): C161.2's DGND
  return runs to U63.1 on F.Cu with no via, west between L1's two pads (y 158.0, 0.3 mm,
  0.25 mm clear of each), so the return lies inside the loop C161/L1/U63 rather than round
  it, and enters U63.1 from the north-east. C155.2 and C156.2, in parallel with C161 on the
  source side of L1, join C161.2 by F.Cu; their +5V pads join C161.1 and L1.1 the same way.
  No DGND via is placed on the loop: U63.1's own barrel is where it meets the plane.
- P-7 holds as placed (C161 on the source side, L1 in series, nothing between L1 and pin 2).
- P-10: the converter's +5V feed is its own branch from the plane: C155.1 to two vias of
  its own at x 147.6, which nothing else uses. The LED resistors' +5V is not routed here.
- B-13, C162: pad 1 (DGND) to U63.1 by the shortest trace. U63_VIN lies between them on
  F.Cu, so pad 1 leaves its outer (north) end by a 1.3 mm F.Cu stub to a via and crosses
  to U63.1 on B.Cu (the judge: 6.13 mm against 5.41 mm straight, allowance 2.0). Pad 2
  (ISO_5V_RTN) leaves its outer (south) end and runs to U63.6 on F.Cu (6.69 mm of track
  against 7.14 mm between centres), never touching INTAN_GND.
- G-6, G-3: ISO_5V_RTN is a trace net of five pins (U63.6, C137.2, C138.2, C162.2, NT4.1),
  all on F.Cu, never poured. NT4.2 enters INTAN_GND by two vias beside the tie: the
  converter's switching return meets the plane at that one point.
- The output capacitors: C138 (10 uF) across U63.4/U63.6 by two parallel F.Cu tracks;
  C137 (100 nF), whose ISO_5V pad cannot reach U63.4 without crossing the C162.2 return,
  takes the ISO_5V plane by a via beside its pad (U63.4's barrel is on that plane).
- P-3, U2's primary: C9.1 (+12V) to U2.3 by a 3.1 mm F.Cu track, entering on the pin's
  centre line; C9.2 to the DGND plane by its own via. U2.1 is on the DGND plane by its
  barrel. The +12V feed across the split is R8's (G-10 corridor, P-3); U2's secondary
  (ISO_P15_RAW, ISO_N15_RAW) is R6's (P-4, N-12).

THE INTAN OPTOCOUPLERS U64 (ACSL-6400) and U65 (ACSL-6420), searched by the engine on
the island's primitives: each straddler pad a terminal only in its outer half, and F.Cu
fenced between neighbouring pads from their outer ends toward the slot (as NiIsland does
on the NI line), so no track runs into a pad's inner half.
- K-35: U64 pins 10/9 to C140 and 15/16 to C139 (task J3's), and U65 pin 12 to C142.1, each
  pin to its own capacitor pad on F.Cu with no via; then each capacitor pad to its plane by
  a via of its own. U65's supply pins are not adjacent (9/12, and 1/4 on the DGND side), so
  U65.9, C142.2, U65.1, U65.4 and both pads of C141 each take their plane by their own via:
  a track from pin 9 to C142.2 would wall off outputs 10 and 11, one from pin 4 to C141.1
  pin 3, and one from pin 1 to C141.2 pin 2 (PLANE_ONLY). K-35/other-part (U65's clause,
  NOT CHECKED once judged) stays PENDING to R13.
- K-34: each isolated-side output to its own 3.9 kOhm pull-up (U64 pins 11-14: R178, R176,
  R174, R172; U65 pins 10 and 11: R182, R180), and U65's DGND-side output pin 2 to R186;
  each pull-up's supply pad onto its net's copper within 5 mm (6 mm of track at most),
  else to its plane by a via of its own. The plane vias are laid before the pull-up runs,
  so that no run boxes a capacitor in (C140.1, between U64.9's and U64.11's tracks, could
  not otherwise reach a via site). The outputs' runs on to their series resistors
  at the front connectors are later stages' (BARCODE_INTAN K-4, R7; the rest R12): these
  nets are touched, not complete, except OPTO_INTAN_SPARE1_ISO and OPTO_INTAN_SPARE2_OUT,
  whose pull-up is the only other pin.

NOT HERE, and why: the optocouplers' LED sides (each LED's anode to its 249/301 Ohm
resistor, its cathode to a buffer) are the remaining digital nets (R12). On every
optocoupler the anode pins (1, 3, 5, 7) alternate with the cathode pins, and an anode's
resistor and its neighbour cathode's buffer lie on opposite sides, so the two cross; laying
the anodes alone would decide every crossing against nets this stage does not route. So
that no copper here walls a later stage off, route(ctx) ends by probing every straddler SMD
pad left without copper: each must still reach a via site by an F.Cu stub of at most 5 mm
from its outer end. A pad that cannot is a failure of this stage.

COMPLETE: the island's nets (NiIsland completes them, NI_5V and NI_GND with stage 2's
planes), U63_VIN, ISO_5V_RTN, and the two U65 channels above. Every other net with copper
here is a plane net or a later stage's, touched only.
"""
from __future__ import annotations

import time

STAGE = 4
NAME = "barrier-parts"
DUE = ["B-13", "B-13-ALL", "K-35/joined", "P-8"]

NI_ISLAND_NETS = (["BARCODE_NI", "EVT_STROBE_NI", "NI_5V", "NI_5V_FB_FILT", "NI_5V_FB_RAW",
                   "NI_GND", "PD1_COMP_NI", "PD2_COMP_NI", "RHS_STIM_OUT_NI", "RWD_CMD_NI",
                   "RWD_DLVR_NI", "STIM_TRIG_NI"] + [f"EVT_D{k}_NI" for k in range(16)])
COMPLETE = sorted(NI_ISLAND_NETS + ["ISO_5V_RTN", "OPTO_INTAN_SPARE1_ISO",
                                    "OPTO_INTAN_SPARE2_OUT", "U63_VIN"])

VIA = {"size": 0.6, "drill": 0.3}
W_ISO = 0.5          # ISO_PWR (N-5): U63_VIN, ISO_5V_RTN, ISO_5V
W_RET = 0.3          # C161's DGND return between L1's pads (0.8 mm gap, 0.25 mm each side)


def _t(net, width, *pts, layer="F.Cu"):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [list(p) for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [x, y], **VIA}}


def fixed() -> list[dict]:
    return [
        # P-8: U63_VIN, L1.2 -> U63.2 on F.Cu, entering pin 2 north of its centre (B-13)
        _t("U63_VIN", W_ISO, (148.25, 159.1), (145.2, 162.15), (144.0, 162.15)),
        # P-9: C161.2's return to U63.1 on F.Cu, between L1's pads, no via
        _t("DGND", W_RET, (154.225, 157.0), (154.225, 158.0), (146.6, 158.0),
           (144.68, 159.92)),
        # P-9: C155.2 -> C156.2 -> C161.2, the source-side capacitors' DGND on F.Cu
        _t("DGND", 0.4, (149.5, 150.275), (152.5, 150.275), (153.275, 151.05),
           (153.275, 152.0)),
        _t("DGND", 0.4, (153.5, 152.0), (154.225, 152.725), (154.225, 155.0)),
        # P-7, P-9: +5V, C161.1 -> L1.1, C155.1 -> L1.1, C156.1 -> C161.1
        _t("+5V", 0.8, (151.275, 156.5), (148.25, 156.5)),
        _t("+5V", 0.8, (149.5, 153.225), (149.5, 156.5)),
        _t("+5V", 0.6, (151.6, 152.0), (151.6, 155.5)),
        # P-10: the converter's own +5V branch to the plane, two vias west of C155.1
        _t("+5V", 0.6, (149.5, 153.225), (147.6, 153.225), (147.6, 154.4)),
        _v("+5V", 147.6, 153.225), _v("+5V", 147.6, 154.4),
        # B-13: C162.1 (DGND) leaves north, crosses U63_VIN on B.Cu to U63.1
        _t("DGND", W_ISO, (148.0, 162.925), (148.0, 161.6)),
        _v("DGND", 148.0, 161.6),
        _t("DGND", W_ISO, (148.0, 161.6), (143.5, 159.92), layer="B.Cu"),
        # B-13, G-6: ISO_5V_RTN, C162.2 (from its south end) -> U63.6; C137.2 onto it;
        # C138.2 -> U63.6; U63.6 -> NT4.1
        _t("ISO_5V_RTN", W_ISO, (148.0, 167.3), (146.55, 168.75), (146.55, 170.775),
           (144.7, 172.625)),
        _t("ISO_5V_RTN", W_ISO, (148.25, 170.775), (146.55, 170.775)),
        _t("ISO_5V_RTN", W_ISO, (136.5, 172.725), (143.0, 172.725)),
        _t("ISO_5V_RTN", W_ISO, (144.0, 172.62), (144.0, 177.5)),
        # the output capacitors' ISO_5V: C138.1 -> U63.4 (south of its centre, B-13);
        # C137.1 to the ISO_5V plane by its own via
        _t("ISO_5V", W_ISO, (136.5, 169.775), (138.9, 169.775), (140.6, 168.075),
           (143.5, 168.075)),
        _t("ISO_5V", W_ISO, (148.25, 169.225), (149.35, 169.225)),
        _v("ISO_5V", 149.35, 169.225),
        # G-6: NT4.2 into INTAN_GND by two vias beside the tie
        _t("INTAN_GND", W_ISO, (148.0, 177.5), (149.8, 177.5)),
        _t("INTAN_GND", W_ISO, (149.8, 176.9), (149.8, 178.1)),
        _v("INTAN_GND", 149.8, 176.9), _v("INTAN_GND", 149.8, 178.1),
        # P-3: C9 at U2's primary; C9.1 -> U2.3 on the pin's centre line, C9.2 to DGND
        _t("+12V", W_ISO, (163.225, 161.25), (160.12, 161.19)),
        _t("DGND", W_ISO, (164.775, 161.25), (165.9, 161.25)),
        _v("DGND", 165.9, 161.25),
    ]


def zones() -> list[dict]:
    return []                      # every plane is stage 2's


# The engine's part on the Intan line: (pin, its partner pad), each pin on F.Cu only.
BYPASS = [("U64.10", "C140.1"), ("U64.9", "C140.2"), ("U64.15", "C139.1"),
          ("U64.16", "C139.2"), ("U65.12", "C142.1")]
# U65's supply pins are not adjacent (9 and 12 on the Intan side, 1 and 4 on the DGND
# side), and a track from one of them to its capacitor would wall off the output between:
# U65.9 -> C142.2 crosses pins 10 and 11, U65.4 -> C141.1 pin 3 (RHS_STIM_OUT, R12's) and
# U65.1 -> C141.2 pin 2. So pins 9, 4 and 1, and C142.2 and C141, take their planes by vias
# of their own (K-35/other-part, U65's clause, is NOT CHECKED: no source pairs its pins).
PLANE_ONLY = ["U65.9", "C142.2", "U65.4", "U65.1", "C141.1", "C141.2"]
PULLUPS = [("U64.14", "R172"), ("U64.13", "R174"), ("U64.12", "R176"), ("U64.11", "R178"),
           ("U65.11", "R180"), ("U65.10", "R182"), ("U65.2", "R186")]
INTAN_OPTOS = ("U64", "U65")
INTAN_LINE = 165.0
# every straddler and the barrier line it is on (check_breakout_placement.STRADDLER_LINE)
LINES = {**{f"U{n}": ("x", 70.0) for n in range(56, 63)},
         **{r: ("y", INTAN_LINE) for r in ("U64", "U65", "U63", "U2", "C162")}}
PROBE_TRACK = 5.0                 # a later stage's escape: an F.Cu stub to a via site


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
        kw["avoid"] = list(kw.get("avoid", [])) + self.fences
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
        net = self.P[key].net
        x0, y0, x1, y1 = self.P[key].bbox
        if tree:
            near = Copper(net, clip=(x0 - reach, y0 - reach, x1 + reach, y1 + reach))
            p = self.go(f"plane-{key}", net, [self.term(key)], [near], ("F.Cu",),
                        allow_via=False, max_cost=max_track, quiet=True)
            if p is not None:
                return p
        return self.go(f"plane-{key}", net, [self.term(key)], [ViaSite()], ("F.Cu",),
                       allow_via=False, max_cost=max_cost)

    def route(self):
        self.add_fences(INTAN_OPTOS)
        for pin, cap in BYPASS:                       # K-35: pin to its own capacitor
            self.connect(pin, cap, ("F.Cu",), allow_via=False)
        for key in [cap for _, cap in BYPASS] + PLANE_ONLY:   # each to its plane, own via
            self.to_plane(key)
        for pin, r in PULLUPS:                        # K-34: output to its own pull-up
            self.connect(pin, f"{r}.2", ("F.Cu", "B.Cu"))
        for _, r in PULLUPS:                          # each pull-up's supply to its plane
            self.to_plane(f"{r}.1", tree=True)
        return self.failed

    def probe(self):
        """Every straddler SMD pad of a net of two or more pins, still without copper,
        reaches a via site by an F.Cu stub of at most PROBE_TRACK mm from its outer end,
        inside every straddler's fences (nothing is committed). Returns those that
        cannot."""
        from hardware.gen.route.search import ViaSite, route_connection
        self.fences = []
        self.add_fences(sorted(r for r in LINES if r != "C162"))
        count = {}
        for p in self.g.pads:
            count[p.net] = count.get(p.net, 0) + 1
        stuck = []
        for key, p in sorted(self.P.items()):
            if p.ref not in LINES or not p.smd or not p.net or count[p.net] < 2:
                continue
            if any(self.g.objs[i].kind != "pad" for i in self.g.copper_objs(p.net)):
                continue                              # it has copper: it has left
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
    island = {p.net for p in ctx.grid.pads if p.net and p.at[0] < 70.0 and p.at[1] > 100.0}
    island = {n for n in island if all(q.at[0] < 70.0 and q.at[1] > 100.0
                                       for q in ctx.grid.pads if q.net == n)}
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
