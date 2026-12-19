"""Stage 6 (task R7): the barcode family, routing-brief §3 step 6.

The barcode is the sync box's core product: every downstream system aligns on it. Its nets
(constraints.md §5.1, K-1 to K-10; the judge's K-2 reading: every BARCODE_* and CAM_SYNC_*
net, 21 here) are routed before the rest of the digital nets so that they take the short
paths, all in DGND (the strip, x 75 to 110, and the open field north of it) and the two
isolated islands, nowhere near AGND (K-2: every barcode copper is at x <= 133, AGND starts at
x 170). Board frame, mm, y down; every track 0.2 mm (Default class); every via 0.6 mm on a
0.3 mm drill (N-14), none in or within 0.2 mm of an SMD pad (N-16); N-13's 0.6 mm round the
panel nets (CAM_SYNC_*, BARCODE_INTAN_BNC) is the engine's, from the rules.

REV B (task 9, 2026-12-07). Every fixed point and corridor below is read from the placed
pads (rev A's coordinates are gone); where the text below names rev A's parts and places,
rev B's are: U65 for U64 (its pins 6, 5 and 11 for U64's 4, 3 and 13), its Intan barcode
leg (BARCODE_INTAN_BUF) reaching U65.6 on B.Cu and rising by a via, since U65.5's anode
resistor R173 lies across the pin's way in (the anode stubs are laid first); BARCODE_INTAN
from stage 4's U65.11-R174.2 copper down the island's west edge, west of U75, to R205.1, with
no fixed via; TP13, a BARCODE_RAW test pad west of U15, joined along pin 3's line, the drop
via midway between it and the pins; R199 east-west under U15's pin 11, so BEH1_BUF passes
R199.2 at N-13's 0.6 mm; R202 beside R201; D43 (the heartbeat LED) at the front edge, so
BARCODE_HB_LED runs 90 mm on B.Cu. BARCODE_BUF and BARCODE_HB_LED keep to a column at the
DGND strip's east edge (10 mm west of the Intan line's band), leaving the strip's buffer and
comparator fields to stage 11, and then run west along U60.4's row and the front edge.

THE BUFFERS (U15, U74: TSSOP-20 at 0.65 mm pitch, so a 0.2 mm track enters a pin only along
its centre line, from its outer or inner end), hand-planned in fixed():
- BARCODE_RAW (K-6: one driver, eleven inputs, short): U15 pins 2-9 and U74 pins 2-4 joined
  along their centre lines; the two groups joined by one B.Cu run under both packages, a via
  at each end (west of U15 on pin 3's line, and inside U74's body); J7.11 by the engine on
  B.Cu from that run.
- BARCODE_PI (K-8): pin 18 west through U15's body and out of its top between pins 1 and 20,
  to a via north of pin 1 (PI_VIA), then on B.Cu west to J12 and J12 to J8 along the headers'
  pin-1 row (short stubs; the headers are the stubs). On B.Cu, not F.Cu (task R12c, the R12
  placement probe's run E2): an F.Cu run along the row walled off the F.Cu way west of J7 for
  stage 11's twenty buffer inputs, so twelve of them crossed through J7's pin rows.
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
  J17.3 nets and their clamps a later stage routes). All five run on B.Cu (F.Cu costs 5x),
  with a via at their resistor, leaving F.Cu to the event nets that descend from U5 to U7 to
  J7 across the lanes. CAM_SYNC_BEH1 rises north beside J12 (x 103.4-105.2) to its lane at
  y 65.3, taking short F.Cu hops over BARCODE_BUF's and BARCODE_PI's B.Cu runs (task R12c:
  until then it ran on F.Cu south of J8-J12 along y 89.8 and up x 78, the other half of the
  F.Cu wall west of J7 that BARCODE_PI's row made).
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

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402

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


def _p(key, dx=0.0, dy=0.0):
    x, y = placed.at(key)
    return (x + dx, y + dy)


def _x(key):
    return placed.at(key)[0]


def _y(key):
    return placed.at(key)[1]


def _box(key):
    return placed.box(key)


def u15_cx():
    """U15's body centre line (between its pin columns)."""
    return (_x("U15.1") + _x("U15.20")) / 2


def buf_via():
    """BARCODE_BUF's drop to B.Cu, inside U15's body, between pins 13 and 14's lines."""
    return (u15_cx() + 1.4, (_y("U15.13") + _y("U15.14")) / 2)


def raw_via():
    """BARCODE_RAW's drop to B.Cu inside U74's body, on pin 4's line."""
    return _p("U74.4", 1.9)


def raw_via_w():
    """And west of U15, on pin 3's line: rev B (task 9) puts TP13, a BARCODE_RAW test pad,
    west of U15, so the via stands midway between TP13's east edge and U15's pins (0.25 mm
    of laminate to each, N-16's 0.2 included)."""
    return ((_box("TP13.1")[2] + _box("U15.3")[0]) / 2, _y("U15.3"))


def pi_via():
    """BARCODE_PI's drop to B.Cu, north of U15's pin 1 (R12c)."""
    return _p("U15.1", 2.7, -1.175)


def j7_gap_x():
    """The column between J7's pins 11/12 and 13/14 that BARCODE_INTAN_BUF runs down."""
    return round((_box("J7.11")[2] + _box("J7.13")[0]) / 2 / 0.025) * 0.025


def intan_buf_end():
    """Where the hand-planned BARCODE_INTAN_BUF run ends, 2 mm south of J7's row."""
    return (j7_gap_x(), _y("J7.11") + 2.0)


def fixed() -> list[dict]:
    """U15's and U74's fan-out (TSSOP-20, 0.65 mm pitch: a 0.2 mm track enters a pin only
    along its centre line, from its outer or inner end). Rev B (task 9): every point read
    from the placed pads; U15, U74, R195, R198 and J7 are where rev A put them, R199 is not
    (its BEH1 leg is re-planned), and TP13 is new on BARCODE_RAW."""
    cx = u15_cx()
    bv, rv, rvw, pv = buf_via(), raw_via(), raw_via_w(), pi_via()
    r195a, r195b = _box("R195.1"), _box("R195.2")
    y_top = r195a[1] - 0.45                      # BARCODE_INTAN_BUF over R195.1
    x_e = r195a[2] + 0.725                       # east of it
    y_mid = (r195a[3] + r195b[1]) / 2            # back between R195's pads
    xg = j7_gap_x()
    return [
        # BARCODE_RAW: U15 pins 2-9 along their centre line; pin 3 out of its outer end to
        # TP13, a via on the way, then B.Cu east under both buffers to a via in U74's body,
        # which feeds U74 pins 2-4 (along their centre line) on F.Cu; J7.11 is the engine's
        _t("BARCODE_RAW", _p("U15.2"), _p("U15.9")),
        _t("BARCODE_RAW", _p("U15.3"), (_x("TP13.1"), _y("U15.3"))),
        _v("BARCODE_RAW", *rvw),
        _t("BARCODE_RAW", rvw, (_x("U74.3") + 1.25, _y("U15.3")), rv, layer=B),
        _t("BARCODE_RAW", _p("U74.2"), _p("U74.4"), rv),
        _v("BARCODE_RAW", *rv),
        # BARCODE_PI: pin 18 into the body, out of its top between pins 1 and 20 to a via
        # north of pin 1, then on B.Cu west to J12 and J12 -> J8 along the pins' row (B.Cu
        # leaves F.Cu west of J7 to stage 11's buffer inputs: task R12c)
        _t("BARCODE_PI", _p("U15.18", -0.3), (pv[0], _y("U15.18")), pv),
        _v("BARCODE_PI", *pv),
        _t("BARCODE_PI", pv, (_x("J12.1") + 2.6, pv[1]), _p("J12.1"), _p("J8.1"), layer=B),
        # CAM_SYNC_EYE_BUF: pin 17 east to R198.1
        _t("CAM_SYNC_EYE_BUF", _p("U15.17", 0.4), (_x("R198.1") - 0.15, _y("U15.17"))),
        # BARCODE_HB: pin 13 east to R195.1
        _t("BARCODE_HB", (_x("U15.13") + 0.4, (_y("U15.13") + _y("R195.1")) / 2),
           (_x("R195.1") - 0.2, (_y("U15.13") + _y("R195.1")) / 2)),
        # CAM_SYNC_BEH1_BUF: pin 16 into the body, down its middle, east 0.625 mm clear of
        # R199.2 (CAM_SYNC_BEH1, a panel net: N-13's 0.6 mm), then at 45 degrees past pin
        # 11's corner down into R199.1 (rev B's R199 lies east-west under pin 11)
        _t("CAM_SYNC_BEH1_BUF", _p("U15.16", -0.65), (cx + 0.5, _y("U15.16")),
           (cx + 0.5, _box("R199.2")[1] - 0.725),
           (_x("R199.1") - 0.575, _box("R199.2")[1] - 0.725),
           (_x("R199.1"), _box("R199.2")[1] - 0.15),
           (_x("R199.1"), _box("R199.1")[1] + 0.275)),
        # BARCODE_BUF: pins 15 and 12 joined by a C inside the body, a via on it
        _t("BARCODE_BUF", _p("U15.15", -0.3), (bv[0], _y("U15.15")), (bv[0], _y("U15.12")),
           _p("U15.12", -0.3)),
        _v("BARCODE_BUF", *bv),
        # BARCODE_INTAN_BUF: pins 14 and 11 joined round R195.1 (between its pads), then
        # south through J7's 12/14 and 11/13 gaps
        _t("BARCODE_INTAN_BUF", _p("U15.14", 0.4), (_box("U15.14")[2] + 0.35, _y("U15.14")),
           (_box("U15.14")[2] + 0.5, y_top), (x_e - 0.5, y_top), (x_e, y_top + 0.5),
           (x_e, y_mid - 0.45), (x_e - 0.45, y_mid), (r195a[0] - 0.175, y_mid),
           (xg, _y("U15.11")), _p("U15.11", 0.4)),
        _t("BARCODE_INTAN_BUF", (xg, _y("U15.11")), intan_buf_end()),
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


# The camera syncs: each lane runs west from its riser in the open field north of J8-J12,
# then turns 45 degrees north-west and runs parallel to the others to the BNC row, then north
# into the pin. The net that turns furthest west takes the southernmost lane, so no two
# cross. BEH1 enters J13.3 from the west and BEH3 J15.3 from the east (N-13 leaves no way
# between a BNC's pins); BEH4 enters J17.1 between R211 and D45. Rev B (task 9): every lane,
# riser and column is placed from the pads (the lanes 16.5 to 22.5 mm north of J8-J12's
# pin-1 row, 1.5 mm apart; each column from its BNC pin); R199 and R202 moved, so BEH1's and
# BEH4's first legs are re-planned from their pads.
def corridors() -> dict:
    row = _y("J12.1")
    lane = {n: row - 16.5 - 1.5 * k for k, n in enumerate(
        ["CAM_SYNC_BEH1", "CAM_SYNC_EYE", "CAM_SYNC_BEH2", "CAM_SYNC_BEH3", "CAM_SYNC_BEH4"])}

    def run(net, riser, col_x, col_top, extra):
        """riser: (x0, x1, y1), the riser's column from the lane south to y1; col_x, col_top:
        the BNC column's centre and its top (south) end."""
        y = lane[net]
        x0 = col_x + (y - col_top)
        return [_rect(riser[0], y - 0.7, riser[1], riser[2]),
                _rect(x0 - 1.4, y - 0.7, riser[1], y + 0.7), _diag(x0, y, col_x, col_top)
                ] + extra

    j13_1, j13_3, j15_1, j15_3, j17_1 = (_p("J13.1"), _p("J13.3"), _p("J15.1"), _p("J15.3"),
                                         _p("J17.1"))
    top13 = j13_1[1] + 5.55
    r199, r198, r200, r201, r202 = (_box("R199.2"), _box("R198.2"), _box("R200.2"),
                                    _box("R201.2"), _box("R202.2"))
    beh1_x = (_box("J12.1")[2] + 0.55, _box("J12.1")[2] + 2.35)
    c1 = j13_3[0] - 4.5
    c3 = j15_3[0] + 4.7
    c4 = j17_1[0] - 1.1
    return {
        "CAM_SYNC_BEH1": run("CAM_SYNC_BEH1", (beh1_x[0], beh1_x[1], _y("R199.2") + 0.8),
                             c1, top13,
                             [_rect(beh1_x[0], _y("R199.2") - 0.8, r199[2] + 0.2,
                                    _y("R199.2") + 0.8),
                              _rect(c1 - 0.8, j13_3[1] - 0.91, c1 + 0.8, top13 + 1.0),
                              _rect(c1 - 0.8, j13_3[1] - 0.91, j13_3[0] - 0.5,
                                    j13_3[1] + 0.89)]),
        "CAM_SYNC_EYE": run("CAM_SYNC_EYE", (r198[0] - 0.375, r198[2] + 0.375, r198[3] + 0.425),
                            j13_1[0], top13,
                            [_rect(j13_1[0] - 0.8, j13_1[1] - 0.85, j13_1[0] + 0.8,
                                   top13 + 1.0)]),
        "CAM_SYNC_BEH2": run("CAM_SYNC_BEH2", (r200[0] - 0.075, r200[2] + 0.925,
                                               r200[3] + 0.075),
                             j15_1[0], top13,
                             [_rect(j15_1[0] - 0.8, j15_1[1] - 0.85, j15_1[0] + 0.8,
                                    top13 + 1.0)]),
        "CAM_SYNC_BEH3": run("CAM_SYNC_BEH3", (r201[2] + 0.525, r201[2] + 1.925, _y("R201.2") + 0.5),
                             c3, top13,
                             [_rect(r201[0] - 0.075, _y("R201.2") - 0.5, r201[2] + 1.925,
                                    _y("R201.2") + 0.5),
                              _rect(c3 - 0.7, j15_3[1] - 0.91, c3 + 0.7, top13 + 1.0),
                              _rect(j15_1[0] - 0.8, j15_3[1] - 0.91, c3 + 0.7,
                                    j15_3[1] + 0.89)]),
        "CAM_SYNC_BEH4": run("CAM_SYNC_BEH4", (r201[2] + 1.925, r201[2] + 3.325,
                                               _y("R202.2") + 0.7),
                             c4, j17_1[1] + 7.55,
                             [_rect(r202[0] - 0.4, _y("R202.2") - 0.7, r201[2] + 3.325,
                                    _y("R202.2") + 0.7),
                              _rect(c4 - 0.7, j17_1[1] + 1.15, c4 + 0.7, j17_1[1] + 8.55),
                              _rect(c4 - 0.7, j17_1[1] - 0.85, j17_1[0] + 0.8,
                                    j17_1[1] + 2.55)]),
        # BARCODE_BUF (K-9, across DGND only): from its via in U15's body down the east
        # edge of the DGND strip (from 10 mm west of the Intan line's band to it: east of
        # the strip's buffer and comparator fields, which stage 11 fans out), then west
        # along U60.4's own row to the pin, which it enters from its outer end (B-13-ALL)
        "BARCODE_BUF": [_rect(chk.INTAN_X0 - 10.5, _y("U15.1") - 1.0, chk.INTAN_X0 - 0.8,
                              _y("U60.4") + 1.5),
                        _rect(chk.NI_X1 + 1.6, _y("U60.4") - 1.5, chk.INTAN_X0 - 0.8,
                              _y("U60.4") + 1.5),
                        _rect(chk.INTAN_X0 - 14.0, _y("U15.1") - 1.0, u15_cx() + 2.5,
                              _y("U15.10") + 2.0)],
        # BARCODE_HB_LED (rev B: D43, the heartbeat LED, is at the front edge, x 82): west
        # under U15's foot (south of R199 and BEH1's lane, north of J7), down the same
        # column, and west along the front edge's band (from 2 mm north of D43's pads) to
        # D43.2
        "BARCODE_HB_LED": [_rect(chk.INTAN_X0 - 10.5, _y("U15.1") - 1.0, chk.INTAN_X0 - 0.8,
                                 chk.BOARD_H - 0.5),
                           _rect(chk.NI_X1 + 1.6, _box("D43.2")[1] - 7.5, chk.INTAN_X0 - 0.8,
                                 chk.BOARD_H - 0.5),
                           _rect(chk.INTAN_X0 - 14.0, _y("U15.1") - 1.0,
                                 _box("R195.2")[2] + 0.8, _box("J7.12")[1] - 0.5)],
        # BARCODE_INTAN (K-4): from stage 4's R174.2 copper down the Intan island's west
        # edge, west of U75, to R205.1
        "BARCODE_INTAN": [_rect(chk.INTAN_X0 + 1.3, chk.INTAN_LINE_Y + 1.0,
                                _x("R205.1") + 2.0, _y("R205.1") + 1.0)],
    }


CAM = [("CAM_SYNC_BEH4", "R202.2", "J17.1"), ("CAM_SYNC_BEH3", "R201.2", "J15.3"),
       ("CAM_SYNC_BEH2", "R200.2", "J15.1"), ("CAM_SYNC_EYE", "R198.2", "J13.1"),
       ("CAM_SYNC_BEH1", "R199.2", "J13.3")]


def route(ctx) -> None:
    from hardware.gen.route.search import Area, Copper
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    say = print
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    line.add_fences(("U60", "U65"))
    corridor = corridors()
    t0 = time.time()

    def go(net, a, b, lay=FB, src_layers=None, **kw):
        src = ([Copper(net, layers=src_layers or lay)] if a == "cu"
               else [line.term(a, lay)])
        dst = [line.term(b, lay)]
        if net in corridor:
            kw["within"] = [Area(poly, FB) for poly in corridor[net]]
        t = time.time()
        p = line.go(f"{net}:{a}-{b}", net, src, dst, lay, **kw)
        say(f"  {net} {a}-{b}: {'ok' if p else 'FAILED'} {time.time() - t:.1f}s")
        return p

    # the short buffer-output legs
    for pin, r in (("U74.18", "R200.1"), ("U74.17", "R201.1"), ("U74.16", "R202.1")):
        go(line.P[pin].net, pin, r, (F,), allow_via=False)
    # the LED anodes' stubs first: each anode's resistor lies across its neighbour
    # cathode's way in (U65: R173, the anode pin 5's, is west of pin 6), so the anode takes
    # the direct F.Cu stub and the buffer leg comes in on B.Cu, rising by a via at its pin
    go("BARCODE_NI_LEDA", "U60.3", "R156.2", (F,), allow_via=False)
    go("BARCODE_INTAN_LEDA", "U65.5", "R173.2", (F,), allow_via=False, max_cost=6.0)
    # the long legs to the optocouplers: BARCODE_BUF from its via in U15's body, on B.Cu
    go("BARCODE_INTAN_BUF", "cu", "U65.6", FB, layer_cost={F: 3.0})
    go("BARCODE_BUF", "cu", "U60.4", src_layers=(B,), layer_cost={F: 5.0})
    # BARCODE_RAW: J7.11 from the B.Cu run under the buffers
    go("BARCODE_RAW", "cu", "J7.11", (B,), allow_via=False)
    # the camera syncs to the back-face BNCs, each in its lane, on B.Cu (F.Cu at 5x), which
    # J8-J12's field and the way west of J7 leave to stage 11's F.Cu (task R12c: BEH1 too)
    for net, a, b in CAM:
        go(net, a, b, FB, layer_cost={F: 5.0})
    # the heartbeat LED's leg, rev B's 90 mm down the DGND strip to the front edge, on B.Cu
    go("BARCODE_HB_LED", "R195.2", "D43.2", FB, layer_cost={F: 5.0})
    # the Intan barcode down the island's west edge, then to its BNC
    go("BARCODE_INTAN", "cu", "R205.1", FB)
    go("BARCODE_INTAN_BNC", "R205.2", "J46.1", (F,), allow_via=False)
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


from hardware.gen.route.stages.escape import _inside, _seg_d  # noqa: E402,F401 (shared)


def probe_near(ctx, line) -> list[str]:
    """SMD pads within PROBE_NEAR mm of this stage's copper, on nets of two or more pads and
    not of this stage, that no track end or via touches yet: each must reach a via site by an
    F.Cu stub of at most PROBE_TRACK mm (from its outer end, if it is a straddler's): the shared
    probe (escape.probe_near), for the barcode family."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, FAMILY, near=PROBE_NEAR, track=PROBE_TRACK)
