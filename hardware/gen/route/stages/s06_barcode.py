"""Stage 6 (task R7): the barcode family, routing-brief §3 step 6.

The barcode is the sync box's core product: every downstream system aligns on it. Its nets
(constraints.md §5.1, K-1 to K-10; the judge's K-2 reading: every BARCODE_* and CAM_SYNC_*
net, 21 here) are routed before the rest of the digital nets so that they take the short
paths, all in DGND (the strip, x 75 to 110, and the open field north of it) and the two
isolated islands, nowhere near AGND (K-2: every barcode copper is at x <= 133, AGND starts at
x 170). Board frame, mm, y down; every track 0.2 mm (Default class); every via 0.6 mm on a
0.3 mm drill (N-14), none in or within 0.2 mm of an SMD pad (N-16); N-13's 0.6 mm round the
panel nets (CAM_SYNC_*, BARCODE_INTAN_BNC) is the engine's, from the rules.

THE BUFFERS (U15, U74: TSSOP-20 at 0.65 mm pitch, so a 0.2 mm track enters a pin only along
its centre line, from its outer or inner end), hand-planned in fixed():
- BARCODE_RAW (K-6: one driver, eleven inputs, short): U15 pins 2-9 and U74 pins 2-4 joined
  along their centre lines; the two groups joined by one B.Cu run under both packages, a via
  at each end (west of U15 on pin 3's line, and inside U74's body); J7.11 by the engine on
  B.Cu from that run.
- BARCODE_PI (K-8): pin 18 west through U15's body and out of its top between pins 1 and 20,
  over pin 1 to J12, then J12 to J8 along the headers' pin-1 row (short stubs; the headers
  are the stubs).
- BARCODE_HB (K-10): pin 13 straight to R195.1; R195.2 to D43.2 by the engine. Its own leg:
  no other barcode net touches R195 or D43.
- BARCODE_BUF (pins 12, 15) by a C inside U15's body, with a via on it; BARCODE_INTAN_BUF
  (pins 11, 14) round R195.1 between its pads, then south on F.Cu through J7's column gaps.
  The paralleled outputs are interleaved, so one pair is joined on the inner ends, the other
  on the outer.
- The camera-sync buffer legs (K-7: the 47 Ohm R198 to R202 at the buffers): U15.17 straight
  to R198.1; U15.16 through the body to R199.1; U74.16 to 18 to R200 to R202 by the engine.

THE LONG LEGS, by the engine, each inside a corridor (CORRIDOR):
- BARCODE_BUF to U60.4 (K-9, across DGND only): B.Cu from its via in U15's body, down the
  barcode strip at x 101, west along the row gap between U11/U73 and U10/U72 (y 166), to a
  via beside U60.4, which it enters from its outer end (B-13-ALL).
- BARCODE_INTAN_BUF to U64.4 (K-9): F.Cu straight down x 120 into the pin's outer end.
- The five camera syncs to the back-face BNCs (J13, J15, J17; K-5 puts them at the CM5 end):
  a riser from each 47 Ohm, a lane west, a 45-degree diagonal, and a short column into the
  pin, the five parallel, so that no two cross and none runs along the BNC row (whose J6 and
  J17.3 nets and their clamps a later stage routes). CAM_SYNC_BEH1 runs on F.Cu (it crosses
  no other barcode net); the other four on B.Cu with a via at their resistor, leaving F.Cu to
  the event nets that descend from U5 to U7 to J7 across the lanes.
- BARCODE_INTAN (K-4), extended from stage 4's U64.13-R174.2 copper: R174.2 is walled in on
  F.Cu by stage 4's RWD_CMD_INTAN and ISO_5V, so it drops by a via (placed in fixed(), where
  it keeps INTAN_GND's narrowest neck at 4 mm), runs south down the island's left edge (x 123.65
  to 124.35, past TP7's east side) to R205.1, 49 mm from the nearest INA105 pad (U39.5) and
  45.6 mm from the nearest INTAN_AO* pad (R103.2), against K-4's 2.5. BARCODE_INTAN_BNC
  (R205.2 to J46.3) passes east of J46.2 (N-13 leaves no way between J46's pads).
- BARCODE_NI_LEDA and BARCODE_INTAN_LEDA (U60.3 to R156.2, U64.3 to R173.2): each a short F.Cu
  stub from the pin's outer end. These and the two cathode joins are the barcode channel of
  each optocoupler's LED side, which the plan's Notes from R5 left to R12 with the other
  channels; the barcode family is this stage's (routing-brief §3 step 6, K-9), so they are
  routed here, and the escape probe below holds every other LED-side pad open for R12.
- BARCODE_NI is stage 4's (the NI island, R5), complete there; this stage does not touch it.

THE ESCAPE PROBE (stage 4's, extended): every straddler pad left without copper, and every
other SMD pad within 3 mm of this stage's copper that no copper touches yet (50 on this
board: U15's and U74's DGND and +5V pins, D43.1, the 47 Ohm's and LED resistors' neighbours,
U10's and U72's top pins), must still reach a via site by an F.Cu stub of at most 5 mm. A pad
that cannot is a failure of this stage.

COMPLETE: the 20 family nets other than BARCODE_NI. DUE: K-2 and K-4 (the R7 row).
"""
from __future__ import annotations

import time

STAGE = 6
NAME = "barcode"
DUE = ["K-2", "K-4"]

F, B = "F.Cu", "B.Cu"
FB = (F, B)
W = 0.2
VIA = {"size": 0.6, "drill": 0.3}

FAMILY = sorted([
    "BARCODE_RAW", "BARCODE_BUF", "BARCODE_INTAN_BUF", "BARCODE_PI", "BARCODE_HB",
    "BARCODE_HB_LED", "BARCODE_NI", "BARCODE_NI_LEDA", "BARCODE_INTAN", "BARCODE_INTAN_LEDA",
    "BARCODE_INTAN_BNC", "CAM_SYNC_EYE", "CAM_SYNC_EYE_BUF", "CAM_SYNC_BEH1",
    "CAM_SYNC_BEH1_BUF", "CAM_SYNC_BEH2", "CAM_SYNC_BEH2_BUF", "CAM_SYNC_BEH3",
    "CAM_SYNC_BEH3_BUF", "CAM_SYNC_BEH4", "CAM_SYNC_BEH4_BUF"])
COMPLETE = [n for n in FAMILY if n != "BARCODE_NI"]     # BARCODE_NI is stage 4's


def _t(net, *pts, layer=F, width=W):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[round(p[0], 4), round(p[1], 4)] for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [round(x, 4), round(y, 4)], **VIA}}


BUF_VIA = (114.4, 85.3)            # BARCODE_BUF's drop to B.Cu, inside U15's body
RAW_VIA = (123.0, 83.025)          # BARCODE_RAW's drop to B.Cu, inside U74's body
RAW_VIA_W = (108.6, 82.375)        # and west of U15, on pin 3's line
INTAN_BUF_END = (116.925, 99.0)    # where the hand-planned BARCODE_INTAN_BUF run ends
INTAN_VIA = (123.5, 172.0)         # BARCODE_INTAN's drop to B.Cu, out of R174.2's F.Cu pocket


def fixed() -> list[dict]:
    """U15's and U74's fan-out (TSSOP-20, 0.65 mm pitch: a 0.2 mm track enters a pin only
    along its centre line, from its outer or inner end)."""
    return [
        # BARCODE_RAW: U15 pins 2-9 along their centre line; pin 3 out of its outer end to a
        # via, then B.Cu east under both buffers to a via in U74's body, which feeds U74 pins
        # 2-4 (along their centre line) on F.Cu; J7.11 is the engine's, from this B.Cu run
        _t("BARCODE_RAW", (110.1, 81.725), (110.1, 86.275)),
        _t("BARCODE_RAW", (110.1, 82.375), RAW_VIA_W),
        _v("BARCODE_RAW", *RAW_VIA_W),
        _t("BARCODE_RAW", RAW_VIA_W, (122.35, 82.375), RAW_VIA, layer=B),
        _t("BARCODE_RAW", (121.1, 81.725), (121.1, 83.025), RAW_VIA),
        _v("BARCODE_RAW", *RAW_VIA),
        # BARCODE_PI: pin 18 into the body, out of its top between pins 1 and 20, west over
        # pin 1 to J12, then J12 -> J8 along the pins' row
        _t("BARCODE_PI", (115.6, 82.375), (112.8, 82.375), (112.8, 80.3), (112.4, 79.9),
           (104.6, 79.9), (102.0, 82.5), (82.0, 82.5)),
        # CAM_SYNC_EYE_BUF: pin 17 east to R198.1
        _t("CAM_SYNC_EYE_BUF", (116.3, 83.025), (118.6, 83.025)),
        # BARCODE_HB: pin 13 east to R195.1
        _t("BARCODE_HB", (116.3, 85.65), (117.8, 85.65)),
        # CAM_SYNC_BEH1_BUF: pin 16 into the body, down its middle, out between pins 10/11
        _t("CAM_SYNC_BEH1_BUF", (115.25, 83.675), (113.5, 83.675), (113.5, 87.6),
           (114.325, 88.425), (114.65, 88.425)),
        # BARCODE_BUF: pins 15 and 12 joined by a C inside the body, a via on it
        _t("BARCODE_BUF", (115.6, 84.325), (114.4, 84.325), (114.4, 86.275), (115.6, 86.275)),
        _v("BARCODE_BUF", *BUF_VIA),
        # BARCODE_INTAN_BUF: pins 14 and 11 joined round R195.1 (between its pads), then south
        # through J7's 12/14 and 11/13 gaps
        _t("BARCODE_INTAN_BUF", (116.3, 84.975), (117.0, 84.975), (117.15, 84.825),
           (118.7, 84.825), (119.2, 85.325), (119.2, 86.05), (118.75, 86.5), (117.35, 86.5),
           (116.925, 86.925), (116.3, 86.925)),
        _t("BARCODE_INTAN_BUF", (116.925, 86.925), INTAN_BUF_END),
        # BARCODE_INTAN: R174.2 is walled in on F.Cu by stage 4's RWD_CMD_INTAN (west and
        # south) and ISO_5V (east), so the run south starts with a via. It sits against the
        # pocket's east side, 0.25 mm from the ISO_5V track: between the two ISO_5V vias
        # (118.9, 172.0) and (124.2, 170.5) it leaves INTAN_GND's L2 channel out of the plane
        # pocket under U64 3.6 mm wide (a via midway left two channels of 2.5 and 2.85 mm,
        # and the plane's narrowest neck fell from 4 to 3 mm)
        _t("BARCODE_INTAN", (121.0, 172.75), (121.75, 172.0), INTAN_VIA),
        _v("BARCODE_INTAN", *INTAN_VIA),
    ]


def zones() -> list[dict]:
    return []


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in FAMILY]


def layers(net: str) -> tuple[str, ...]:
    return FB


def order(nets: list[str]) -> list[str]:
    return []


# Corridors (polygons, on both outer layers) that a long leg must stay inside.
SQ2 = 2 ** 0.5


def _diag(x0, y0, x1, y1, half=0.7):
    """A 45-degree band from (x0, y0) to (x1, y1), `half` mm either side of its centre line,
    as a polygon."""
    a = half * SQ2
    return ((x0 - a, y0), (x0 + a, y0), (x1 + a, y1), (x1 - a, y1))


def _rect(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


# The camera syncs: each lane runs west from its riser (y 60 to 66, the open field north of
# J8-J12), then turns 45 degrees north-west and runs parallel to the others to the BNC row,
# then north into the pin. The net that turns furthest west takes the southernmost lane, so
# no two cross (each diagonal is x - y = c, c rising lane by lane north: BEH1 -15, EYE -10.5,
# BEH2 7.5, BEH3 12.2, BEH4 22.4). BEH1 enters J13.3 from the west and BEH3 J15.3 from the
# east (N-13 leaves no way between a BNC's pins); BEH4 enters J17.1 between R211 and D45.
CORRIDOR = {
    "CAM_SYNC_BEH1": [_rect(78.0, 89.4, 116.0, 91.0), _rect(78.0, 65.3, 79.9, 91.0),
                      _rect(49.6, 65.3, 79.9, 66.8), _diag(51.0, 66.0, 5.0, 20.0),
                      _rect(4.2, 11.0, 5.8, 21.0), _rect(4.2, 11.0, 9.0, 12.8)],
    "CAM_SYNC_EYE": [_rect(117.9, 63.8, 119.6, 82.0), _rect(52.6, 63.8, 119.6, 65.2),
                     _diag(54.0, 64.5, 9.5, 20.0), _rect(8.7, 13.6, 10.3, 21.0)],
    "CAM_SYNC_BEH2": [_rect(130.1, 62.3, 131.9, 82.8), _rect(69.1, 62.3, 131.9, 63.7),
                      _diag(70.5, 63.0, 27.5, 20.0), _rect(26.7, 13.6, 28.3, 21.0)],
    "CAM_SYNC_BEH3": [_rect(130.1, 83.5, 132.9, 84.5), _rect(131.5, 60.8, 132.9, 84.5),
                      _rect(72.3, 60.8, 132.9, 62.2), _diag(73.7, 61.5, 32.2, 20.0),
                      _rect(31.5, 11.0, 32.9, 21.0), _rect(26.7, 11.0, 32.9, 12.8)],
    "CAM_SYNC_BEH4": [_rect(128.4, 88.2, 133.9, 89.6), _rect(132.5, 59.3, 133.9, 89.6),
                      _rect(81.0, 59.3, 133.9, 60.7), _diag(82.4, 60.0, 44.4, 22.0),
                      _rect(43.7, 15.6, 45.1, 23.0), _rect(43.7, 13.6, 46.3, 17.0)],
    # BARCODE_BUF: down the barcode strip (floorplan.md §4, x 75 to 110) clear of U70, U71
    # and U73's east pins (x 101 to 115), west along the row gap between U11/U73 and
    # U10/U72, then to a via beside U60.4
    "BARCODE_BUF": [_rect(101.0, 84.5, 115.2, 166.4), _rect(77.0, 165.6, 115.2, 166.4),
                    _rect(77.0, 165.6, 79.0, 170.3), _rect(72.0, 169.0, 79.0, 170.3)],
}
CAM = [("CAM_SYNC_BEH4", "R202.2", "J17.1"), ("CAM_SYNC_BEH3", "R201.2", "J15.3"),
       ("CAM_SYNC_BEH2", "R200.2", "J15.1"), ("CAM_SYNC_EYE", "R198.2", "J13.1"),
       ("CAM_SYNC_BEH1", "R199.2", "J13.3")]


def route(ctx) -> None:
    from hardware.gen.route.search import Area, Copper
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    say = print
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    line.add_fences(("U60", "U64"))
    t0 = time.time()

    def go(net, a, b, lay=FB, src_layers=None, **kw):
        src = ([Copper(net, layers=src_layers or lay)] if a == "cu"
               else [line.term(a, lay)])
        dst = [line.term(b, lay)]
        if net in CORRIDOR:
            kw["within"] = [Area(poly, FB) for poly in CORRIDOR[net]]
        t = time.time()
        p = line.go(f"{net}:{a}-{b}", net, src, dst, lay, **kw)
        say(f"  {net} {a}-{b}: {'ok' if p else 'FAILED'} {time.time() - t:.1f}s")
        return p

    # the short buffer-output legs
    go("BARCODE_HB_LED", "R195.2", "D43.2", (F,), allow_via=False)
    for pin, r in (("U74.18", "R200.1"), ("U74.17", "R201.1"), ("U74.16", "R202.1")):
        go(line.P[pin].net, pin, r, (F,), allow_via=False)
    # the long legs to the optocouplers: BARCODE_BUF from its via in U15's body, on B.Cu
    go("BARCODE_INTAN_BUF", "cu", "U64.4", (F,), allow_via=False)
    go("BARCODE_BUF", "cu", "U60.4", src_layers=(B,), layer_cost={F: 5.0})
    # BARCODE_RAW: J7.11 from the B.Cu run under the buffers
    go("BARCODE_RAW", "cu", "J7.11", (B,), allow_via=False)
    go("BARCODE_NI_LEDA", "U60.3", "R156.2", (F,), allow_via=False)
    go("BARCODE_INTAN_LEDA", "U64.3", "R173.2", (F,), allow_via=False)
    # the camera syncs to the back-face BNCs, each in its lane (BEH1's on F.Cu, crossing no
    # other barcode net; the rest on B.Cu, which J8-J12's field leaves to the event nets'
    # F.Cu)
    for net, a, b in CAM:
        if net == "CAM_SYNC_BEH1":
            go(net, a, b, (F,), allow_via=False)
        else:
            go(net, a, b, FB, layer_cost={F: 5.0})
    # the Intan barcode down the island's left edge, then round J46.2 to its BNC
    go("BARCODE_INTAN", "cu", "R205.1", src_layers=(B,))
    go("BARCODE_INTAN_BNC", "R205.2", "J46.3", (F,), allow_via=False)
    for label in line.failed:
        ctx.failed[label] = [label]
    say(f"barcode: {time.time() - t0:.0f} s, {len(line.failed)} failed")
    # the escape probe (stage 4's): no later stage walled off. Every straddler pad left
    # without copper, and every other SMD pad within PROBE_NEAR mm of this stage's copper
    # that no copper touches, must still reach a via site by an F.Cu stub of at most 5 mm.
    stuck = line.probe() + probe_near(ctx, line)
    say(f"escape probe: {len(stuck)} pads walled off {stuck}")
    for key in stuck:
        ctx.failed[f"probe-{key}"] = [key]


PROBE_NEAR = 3.0
PROBE_TRACK = 5.0


def _seg_d(p, a, b):
    import math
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


def probe_near(ctx, line) -> list[str]:
    """SMD pads within PROBE_NEAR mm of this stage's copper, on nets of two or more pads and
    not of this stage, that no track end or via touches yet: each must reach a via site by an
    F.Cu stub of at most PROBE_TRACK mm (from its outer end, if it is a straddler's)."""
    from hardware.gen.route.search import ViaSite, route_connection
    from hardware.gen.route.stages.s04_barrier_parts import LINES
    res = ctx.result.as_dict()
    mine = [(t["pts"][k], t["pts"][k + 1]) for t in res["tracks"] +
            [f["track"] for f in res["fixed"] if "track" in f]
            for k in range(len(t["pts"]) - 1)]
    mine += [(v["at"], v["at"]) for v in res["vias"] + [f["via"] for f in res["fixed"]
                                                        if "via" in f]]
    ends = []
    for r in list(ctx.earlier) + [ctx.result]:
        d = r.as_dict()
        for t in d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]:
            ends += [(t["net"], t["pts"][0]), (t["net"], t["pts"][-1])]
        for v in d["vias"] + [f["via"] for f in d["fixed"] if "via" in f]:
            ends.append((v["net"], v["at"]))
    count = {}
    for p in ctx.grid.pads:
        count[p.net] = count.get(p.net, 0) + 1
    stuck, probed = [], []
    for p in sorted(ctx.grid.pads, key=lambda p: p.key):
        if not p.smd or not p.net or count[p.net] < 2 or p.net in FAMILY or p.ref in LINES:
            continue
        x0, y0, x1, y1 = p.bbox
        half = max(x1 - x0, y1 - y0) / 2
        if min(_seg_d(p.at, a, b) for a, b in mine) > PROBE_NEAR + half:
            continue
        if any(n == p.net and _inside(q[0], q[1], list(p.polygon)) for n, q in ends):
            continue                                  # it has copper: it has left
        probed.append(p.key)
        path = route_connection(ctx.grid, p.net, [p], [ViaSite()], (F,), allow_via=False,
                                max_cost=PROBE_TRACK, avoid=line.fences)
        if path is None:
            stuck.append(p.key)
    print(f"probe near this stage's copper: {len(probed)} pads {probed}")
    return stuck
