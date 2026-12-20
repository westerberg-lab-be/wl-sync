"""Stage 6 (task R7; re-cut by task 11 for the four-sided fiber board): the barcode family,
routing-brief §3 step 6.

The barcode is the sync box's core product: every downstream system aligns on it. Its nets
(constraints.md §5.1, K-1 to K-10; the judge's K-2 reading, ruling 158 (c): every BARCODE_*
and CAM_SYNC_* net, 27 on this board) are routed before the rest of the digital nets so that
they take the short paths, all in DGND and the two isolated islands, never in AGND (K-2).
Board frame, mm, y down; every track 0.2 mm (Default class); every via 0.6 mm on a 0.3 mm
drill (N-14), none in or within 0.2 mm of an SMD pad (N-16); N-13's 0.6 mm round the panel
nets (CAM_SYNC_*, BARCODE_CAM, BARCODE_INTAN_BNC) is the engine's, from the rules. Every
point below is read from the placed pads (`placed`); every hand-planned piece asserts the
part arrangement it was planned for (task 11, after batch 1: rev B's pieces assumed rev B's
turns).

THE FOUR-SIDED BOARD (ruling 179 (f), task 11). U15 is at (118, 131) beside J7 (the Pi's
40-pin header), U74 at (106, 145), J8 to J12 in a row below U15 at y 139 (K-8). The panel
loads are far: the camera syncs at J13, J15 and J17 on the rack edge at the Pi end (x 13.7
to 49.7), U60 (the NI optocoupler) at the top of the NI island's slotted line (x 145), U65
(the Intan one) on the split at the top of the DGND strip, J59 (the camera PC's BNC) on the
rack edge above the strip, D43 (the heartbeat LED) on the Pi panel, Q3 (the eye tracker's
barcode driver) by the booth edge, and U108/U78 (the MCU's buffer and the MCU) in the MCU
field. Ruling 179 (f) records the long ones as long by choice: route them as recorded; a
length over 1.5 x its half-perimeter is reported. The stage test holds every net to 1.5 x
its octilinear MST (the R7 row's bound).

U15's FAN-OUT (TSSOP-20 at 0.65 mm pitch: a 0.2 mm track enters a pin only along its centre
line, from its outer or inner end), hand-planned in fixed(). Its east column, north to south:
18 BARCODE_PI, 17 CAM_SYNC_EYE_BUF, 16 CAM_SYNC_BEH1_BUF, 15 BARCODE_BUF, 14
BARCODE_INTAN_BUF, 13 BARCODE_HB, 12 BARCODE_BUF, 11 BARCODE_INTAN_BUF; R198 stands east of
pins 17/18, R195 of pin 13 and R199 of pin 11, each east-west with pad 1 toward U15.
- BARCODE_RAW (K-6: one driver, fourteen inputs, short): U15 pins 2-9 and U74 pins 2-7 each
  joined along their centre lines; pin 3 out of its outer end to TP13, a via between them;
  a via inside U74's body on pin 4's line; the engine joins the two vias, and J7.11, on B.Cu.
- BARCODE_PI (K-8): pin 18 west into the body, north to a via above it, then B.Cu due south
  under the body to J9.1 and along the headers' pin-1 row from J8 to J12 (B.Cu leaves F.Cu
  between the headers to the nets crossing them; task R12c).
- CAM_SYNC_EYE_BUF: pin 17 east and up into R198.1. BARCODE_HB: pin 13 east into R195.1.
- CAM_SYNC_BEH1_BUF: pin 16 west into the body, down it west of BARCODE_BUF's C, and east
  under pin 11 into R199.1 from the west: 9.3 mm against a 4.4 mm MST, ruling 186 (b) (R199
  stands on pin 11's row, and the way down east of the pins is taken).
- BARCODE_BUF: pins 15 and 12 joined by a C on their inner ends, with a via on it; the
  engine takes it north on B.Cu.
- BARCODE_INTAN_BUF: pin 14 out of its outer end to a via north-east of it (R195.1 stands in
  front of it), pin 11 from its inner end to a via under the C; the two joined on B.Cu, from
  which the engine takes it east.

U74's FAN-OUT (the same package; its east column, north to south: 18 CAM_SYNC_BEH2_BUF to
R200, 17 _BEH3_BUF to R201, 16 _BEH4_BUF to R202, 15 BARCODE_CAM_BUF to R279, 14
BARCODE_EYE_BUF to R323 and Q3, 13 BARCODE_MCU_BUF to R360). R202 and R323 stand under the
column, R201 east of it below R200, so the outer ends cannot reach them in order: pin 16 runs
down the body from its inner end into R202.1; pins 17, 14 and 13 drop from their inner ends
to vias in the body, 17 to a via north of R201.1 and 13 under R201 to a via west of R360.1
(R201.2 is a panel net, N-13: no track fits between R201 and R279), all in fixed(); 14 is
the engine's, to R323.1 and on to Q3. 18 and 15 leave their outer ends east (the engine).

U78's ESCAPE (BARCODE_MCU, pin 36 on the MCU's east side, QFN at 0.4 mm): in from its inner
end to a via in the ring between the pins and the exposed pad (fixed()), so that the pins
beside it keep their ways out east (ruling 186 (c), fix round 1: the first cut left by the
outer end and round pin 35's corner, and walled pins 33 to 35); the engine takes it on B.Cu
under the body, off the exposed pad's thermal field and the band outside pins 1 to 15, to
U108.15. U78's pads are probed like every other part's: a 0.4 mm pitch pad is left by the
probe's exact first step (escape.fanout).

THE LONG LEGS (the engine, each inside its corridor, CORRIDORS, on B.Cu with F.Cu at a cost):
- BARCODE_BUF to U60.4 (K-9, DGND only): north above U15, east, and north up the column
  between the pair stacks and the optocouplers' LED resistors (x 136.8 to 139.6), into the
  pin's outer end along its row between R156 and R158.
- BARCODE_INTAN_BUF to U65.6 (K-9) and BARCODE_CAM to J59.3 (K-7): east across the open
  field to the DGND strip's foot, and up the strip on L6 in its right half (ruling 176 (c),
  (d): x 220.5 to 224, L3 and L4 left empty, L1's left half the A_ACC_CAM pair's); U65.6
  by a via beside it, J59.3 passing right of pad 4 (its DGND shell).
- The camera syncs (CAM_SYNC_EYE, _BEH1 to _BEH4) to the rack-edge BNCs: south round J7's
  foot and north-west across the field under the IO Board's outline (copper is free there:
  the IO Board stands over the board on standoffs). The five keep the order of their BNCs
  (J13 west, J17 east), so the two from R198/R199 run south of the three from U74's
  resistors.
- BARCODE_HB_LED (R195.2 to D43.2), BARCODE_EYE_BUF (U74.14 and R323.1 to Q3.1): south-west
  under the camera syncs.
- BARCODE_MCU_IN (R360.2 to U108.5): south-east across the lockup's field (silk only on B).
- The three from U15's resistors cross the headers' pin-1 row and BARCODE_CAM's B.Cu on F.Cu
  with one via each (a via priced at 8 mm there, F.Cu at 3 x).
- BARCODE_INTAN (K-4), from stage 4's U65.11-R174.2 copper to R205.1, and BARCODE_INTAN_BNC
  (R205.2 to J46.1), inside the Intan island on F.Cu.
- BARCODE_NI_LEDA and BARCODE_INTAN_LEDA: a short F.Cu stub from each anode pin's outer end.
- BARCODE_NI is stage 4's (the NI island), complete there; this stage does not touch it.

THE ESCAPE PROBE (stage 4's, shared): every straddler pad left without copper, and every
other SMD pad within 3 mm of this stage's copper that no copper touches yet, must still reach
a via site by an F.Cu stub of at most 5 mm. A pad that cannot is a failure of this stage.

COMPLETE: the 26 family nets other than BARCODE_NI. DUE: K-2 and K-4 (the R7 row).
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
    "CAM_SYNC_BEH3_BUF", "CAM_SYNC_BEH4", "CAM_SYNC_BEH4_BUF",
    # the fiber board's (ruling 158 (c)): the camera PC's copy, the eye tracker's, the MCU's
    "BARCODE_CAM", "BARCODE_CAM_BUF", "BARCODE_EYE_BUF", "BARCODE_MCU", "BARCODE_MCU_BUF",
    "BARCODE_MCU_IN"])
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


PITCH = 0.65


def arrangement() -> None:
    """The part arrangement fixed() was planned for (task 11: a hand-planned piece written
    in a part's old frame routes cleanly and shorts). Raises AssertionError if it moved."""
    for ref in ("U15", "U74"):
        # west column pins 1-10 north to south, east column 11-20 south to north
        xw, xe = _x(f"{ref}.1"), _x(f"{ref}.11")
        assert xe - xw > 5.0, (ref, xw, xe)
        for n in range(1, 10):
            assert abs(_x(f"{ref}.{n}") - xw) < 1e-6, (ref, n)
            assert abs(_y(f"{ref}.{n + 1}") - _y(f"{ref}.{n}") - PITCH) < 1e-6, (ref, n)
        for n in range(11, 20):
            assert abs(_x(f"{ref}.{n}") - xe) < 1e-6, (ref, n)
            assert abs(_y(f"{ref}.{n}") - _y(f"{ref}.{n + 1}") - PITCH) < 1e-6, (ref, n)
        assert abs(_y(f"{ref}.11") - _y(f"{ref}.10")) < 1e-6, ref
    # R198, R195 and R199 east of U15, east-west, pad 1 toward U15, on pins 18, 13 and 11's
    # rows (within half a pad), each clear of the pad ends by a track and two clearances
    for r, pin in (("R198", 18), ("R195", 13), ("R199", 11)):
        a, b = _p(f"{r}.1"), _p(f"{r}.2")
        assert abs(a[1] - b[1]) < 1e-6 and b[0] > a[0], r
        assert abs(a[1] - _y(f"U15.{pin}")) < 0.5, (r, pin)
        assert _box(f"{r}.1")[0] - _box(f"U15.{pin}")[2] > 0.6, r
    # BEH1_BUF's run under pin 11 enters R199.1 from the west, inside its pad's height
    assert _box("R199.1")[1] < _box("U15.11")[3] + 0.45 < _box("R199.1")[3] - W / 2
    assert ib_via_w()[0] - 0.3 - (beh1_x() + W / 2) >= 0.25
    # TP13 west of U15's pin 3, on its row; J8 to J12 in one row below U15, pin 1 north
    assert _box("TP13.1")[2] < _box("U15.3")[0] - 0.8
    assert _box("TP13.1")[1] < _y("U15.3") < _box("TP13.1")[3]
    ys = {_y(f"J{k}.1") for k in range(8, 13)}
    assert len(ys) == 1 and ys.pop() > _box("U15.10")[3] + 2.0
    assert all(_y(f"J{k}.2") > _y(f"J{k}.1") for k in range(8, 13))
    assert [_x(f"J{k}.1") for k in range(8, 13)] == sorted(_x(f"J{k}.1") for k in range(8, 13))
    assert _box("J9.1")[0] < pi_x() < _box("J9.1")[2], pi_x()
    # U74's east column fans out to R200-R202, R279, R323 and R360: R202 (BEH4) stands
    # under the column, vertical, pad 1 north; R323 (EYE_BUF's pull-down) south-west of it,
    # east-west, pad 1 east; both north edges below pin 11 by more than a track's room
    a, b = _p("R202.1"), _p("R202.2")
    assert abs(a[0] - b[0]) < 1e-6 and b[1] > a[1], "R202"
    assert x16() + 0.6 < _box("R202.1")[0] < _box("U74.11")[0], _x("R202.1")
    # its diagonal into R202.1 clears pin 11's south-west corner and R323.1's north-east one
    c11 = _box("U74.11")[0] - _box("U74.11")[3] - (x16() - y16())
    c323 = _box("R323.1")[2] - _box("R323.1")[1] - (x16() - y16())
    assert c11 / 2 ** 0.5 - W / 2 >= 0.3 and -c323 / 2 ** 0.5 - W / 2 >= 0.3, (c11, c323)
    a, b = _p("R323.1"), _p("R323.2")
    assert abs(a[1] - b[1]) < 1e-6 and a[0] > b[0], "R323"
    assert _box("R323.1")[2] < x16() and _box("R323.1")[1] > y16() + 0.5
    # the vias in U74's body clear BEH4_BUF's run down it, and each other
    for v in (via17(), via14(), via13()):
        assert v[0] - 0.3 - (x16() + W / 2) >= 0.25 - 1e-9, v
        assert _box("U74.11")[0] - (v[0] + 0.3) >= 0.2 + 0.05 - 1e-9, v      # N-16
    assert via17()[1] + 0.3 + 0.2 + W / 2 <= _y("U74.16") + 1e-9
    # R201 (BEH3) vertical east of the column, pad 1 north, R200 north of it and R279 east
    # of it; R360 east-west, pad 1 west, south-east of R201: the via north of R201.1 clears
    # R200.1 and pin 15's way east, the via west of R360.1 clears R201.2 (a panel net) and
    # R279.1
    a, b = _p("R201.1"), _p("R201.2")
    assert abs(a[0] - b[0]) < 1e-6 and b[1] > a[1], "R201"
    assert r201_via()[1] - 0.3 - _box("R200.1")[3] > 1.0
    assert r201_via()[0] - 0.3 - _box("U74.13")[2] > 0.6
    a, b = _p("R360.1"), _p("R360.2")
    assert abs(a[1] - b[1]) < 1e-6 and b[0] > a[0], "R360"
    assert r360_via()[0] - 0.3 - _box("R201.2")[2] >= 0.6 + 0.4
    assert r360_via()[1] - 0.3 - _box("R279.1")[3] > 0.6
    assert _box("R279.1")[0] - _box("R201.1")[2] < 1.0      # no track between R201 and R279
    # U78 (the MCU, QFN, 0.4 mm): pin 36 on its east side, east of the exposed pad, 35 and
    # 37 either side at 0.4 mm; the via in the ring between them keeps N-16's 0.2 mm (and a
    # grid cell) from pin 36's inner end and from the exposed pad, and stands beside the
    # exposed pad's height, so that the B.Cu leg leaves it south round the pad's field
    for n, dy in ((35, 0.4), (34, 0.8), (37, -0.4)):
        assert abs(_x(f"U78.{n}") - _x("U78.36")) < 1e-6, n
        assert abs(_y(f"U78.{n}") - _y("U78.36") - dy) < 1e-6, n
    ep = _box("U78.61")
    assert _box("U78.36")[0] - (mcu_via()[0] + 0.3) >= 0.25 - 1e-9
    assert mcu_via()[0] - 0.3 - ep[2] >= 0.25 - 1e-9
    assert ep[1] < mcu_via()[1] < ep[3]


def u15_cx():
    """U15's body centre line (between its pin columns)."""
    return (_x("U15.1") + _x("U15.20")) / 2


def pi_x():
    """BARCODE_PI's column under U15: 2.7 mm east of the west pins, over J9.1."""
    return _x("U15.1") + 2.7


def pi_via():
    """BARCODE_PI's drop to B.Cu, north of U15's body (R12c)."""
    return (pi_x(), _y("U15.1") - 1.175)


def c_x():
    """The C joining BARCODE_BUF's pins 15 and 12 on their inner ends."""
    return _box("U15.15")[0] - 0.65


def buf_via():
    """BARCODE_BUF's drop to B.Cu, on its C between pins 13 and 14's rows."""
    return (c_x(), (_y("U15.13") + _y("U15.14")) / 2)


def ib_via_e():
    """BARCODE_INTAN_BUF's via north-east of pin 14, between pin 15's pad and R195.1."""
    return (_box("U15.14")[2] + 0.65, _y("U15.14") - 0.475)


def ib_via_w():
    """BARCODE_INTAN_BUF's via under the C, on pin 11's row."""
    return (c_x() - 0.15, _y("U15.11"))


def beh1_x():
    """CAM_SYNC_BEH1_BUF's run down U15's body, west of BARCODE_BUF's C and its vias."""
    return c_x() - 0.9


def raw_via():
    """BARCODE_RAW's drop to B.Cu inside U74's body, on pin 4's line."""
    return _p("U74.4", 1.9)


def raw_via_w():
    """And west of U15, on pin 3's line, midway between TP13's east edge and U15's pins."""
    return ((_box("TP13.1")[2] + _box("U15.3")[0]) / 2, _y("U15.3"))


def x16():
    """CAM_SYNC_BEH4_BUF's run down U74's body, from pin 16's inner end to R202.1."""
    return _box("U74.16")[0] - 1.35


def y16():
    """And where it turns south-east into R202.1's north-west corner (past R323.1's)."""
    return _box("R202.1")[1] + 0.075 - (_box("R202.1")[0] + 0.075 - x16())


def via17():
    """CAM_SYNC_BEH3_BUF's drop to B.Cu, inside U74's body on pin 17's line."""
    return (_box("U74.17")[0] - 0.55, _y("U74.17"))


def via14():
    """BARCODE_EYE_BUF's drop to B.Cu, inside U74's body on pin 14's line."""
    return (_box("U74.14")[0] - 0.7, _y("U74.14"))


def via13():
    """BARCODE_MCU_BUF's drop to B.Cu, inside U74's body south-west of pin 13's inner end."""
    return (_box("U74.13")[0] - 0.6, _y("U74.13") + 0.375)


def r201_via():
    """CAM_SYNC_BEH3_BUF's rise to F.Cu, north of R201.1 and clear of pin 15's way east."""
    return (_x("R201.1"), _box("R201.1")[1] - 0.825)


def r360_via():
    """BARCODE_MCU_BUF's rise to F.Cu, west of R360.1 (R201.2, a panel net, 1 mm west)."""
    return (_box("R360.1")[0] - 0.725, _y("R360.1"))


def mcu_via():
    """BARCODE_MCU's drop to B.Cu, west of U78.36's inner end, in the ring between the pins
    and the exposed pad (0.35 mm from the pin, 0.4 mm from the pad)."""
    return (_box("U78.36")[0] - 0.65, _y("U78.36"))


def fixed() -> list[dict]:
    """U15's and U74's fan-out (module docstring), every point from the placed pads."""
    arrangement()
    xi, xo = _box("U15.15")[0], _box("U15.15")[2]          # the east column's inner, outer end
    cx, bv, ive, ivw = c_x(), buf_via(), ib_via_e(), ib_via_w()
    rv, rvw, pv = raw_via(), raw_via_w(), pi_via()
    y_foot = _box("U15.11")[3] + 0.45                        # under pin 11, into R199.1
    return [
        # BARCODE_RAW: U15 pins 2-9 along their centre line; pin 3 out of its outer end to
        # TP13, a via on the way; U74 pins 2-7 along theirs, pin 4 to a via in the body
        _t("BARCODE_RAW", _p("U15.2"), _p("U15.9")),
        _t("BARCODE_RAW", _p("U15.3"), (_x("TP13.1") + 0.35, _y("U15.3"))),
        _v("BARCODE_RAW", *rvw),
        _t("BARCODE_RAW", _p("U74.2"), _p("U74.7")),
        _t("BARCODE_RAW", _p("U74.4"), rv),
        _v("BARCODE_RAW", *rv),
        # BARCODE_PI: pin 18 into the body, north to a via over it, B.Cu south to J9.1 and
        # along the headers' pin-1 row
        _t("BARCODE_PI", (xi + 0.25, _y("U15.18")), (pv[0], _y("U15.18")), pv),
        _v("BARCODE_PI", *pv),
        _t("BARCODE_PI", pv, (pv[0], _box("J9.1")[1] + 0.3), layer=B),
        _t("BARCODE_PI", _p("J8.1"), _p("J12.1"), layer=B),
        # CAM_SYNC_EYE_BUF: pin 17 east, then up into R198.1
        _t("CAM_SYNC_EYE_BUF", (xo - 0.45, _y("U15.17")),
           (_box("R198.1")[0] - 0.1, _y("U15.17")),
           (_box("R198.1")[0] + 0.4, _y("U15.17") - 0.5)),
        # BARCODE_HB: pin 13 east into R195.1
        _t("BARCODE_HB", (xo - 0.45, _y("U15.13")), (_x("R195.1"), _y("U15.13"))),
        # CAM_SYNC_BEH1_BUF: pin 16 into the body, down it, out of its foot, under pin 11
        # and up into R199.1
        _t("CAM_SYNC_BEH1_BUF", (xi + 0.25, _y("U15.16")), (beh1_x() + 0.4, _y("U15.16")),
           (beh1_x(), _y("U15.16") + 0.4), (beh1_x(), y_foot - 0.4), (beh1_x() + 0.4, y_foot),
           (_box("R199.1")[0] + 0.15, y_foot)),
        # BARCODE_BUF: pins 15 and 12 joined by a C on their inner ends, a via on it
        _t("BARCODE_BUF", (xi + 0.25, _y("U15.15")), (cx, _y("U15.15")), (cx, _y("U15.12")),
           (xi + 0.25, _y("U15.12"))),
        _v("BARCODE_BUF", *bv),
        # BARCODE_INTAN_BUF: pin 14 out of its outer end to a via north-east of it; pin 11
        # from its inner end to a via under the C; the two joined on B.Cu
        _t("BARCODE_INTAN_BUF", (xo - 0.45, _y("U15.14")), (ive[0] - 0.35, _y("U15.14")),
           ive),
        _v("BARCODE_INTAN_BUF", *ive),
        _t("BARCODE_INTAN_BUF", (xi + 0.25, _y("U15.11")), ivw),
        _v("BARCODE_INTAN_BUF", *ivw),
        _t("BARCODE_INTAN_BUF", ivw, (ive[0] - 0.4, ivw[1]), (ive[0], ivw[1] - 0.4), ive,
           layer=B),
        # U74: pin 16 (BEH4) from its inner end down the body and east into R202.1 from the
        # north; pins 17 (BEH3) and 14 (EYE_BUF) from their inner ends to vias in the body
        _t("CAM_SYNC_BEH4_BUF", (_box("U74.16")[0] + 0.25, _y("U74.16")), (x16(), _y("U74.16")),
           (x16(), y16()), (_box("R202.1")[0] + 0.075, _box("R202.1")[1] + 0.075)),
        _t("CAM_SYNC_BEH3_BUF", (_box("U74.17")[0] + 0.25, _y("U74.17")), via17()),
        _v("CAM_SYNC_BEH3_BUF", *via17()),
        _t("CAM_SYNC_BEH3_BUF", via17(), (_box("U74.17")[2] - 1.075, via17()[1]),
           r201_via(), layer=B),
        _v("CAM_SYNC_BEH3_BUF", *r201_via()),
        _t("CAM_SYNC_BEH3_BUF", r201_via(), (_x("R201.1"), _box("R201.1")[1] + 0.15)),
        # pin 13 (MCU_BUF) from its inner end to a via in the body, B.Cu under R201 to a via
        # west of R360.1
        _t("BARCODE_MCU_BUF", (_box("U74.13")[0] + 0.25, _y("U74.13")),
           (via13()[0] + 0.375, _y("U74.13")), via13()),
        _v("BARCODE_MCU_BUF", *via13()),
        _t("BARCODE_MCU_BUF", via13(), (via13()[0] + 1.0, via13()[1] + 1.0),
           (r360_via()[0] - 1.5, via13()[1] + 1.0), r360_via(), layer=B),
        _v("BARCODE_MCU_BUF", *r360_via()),
        _t("BARCODE_MCU_BUF", r360_via(), (_box("R360.1")[0] + 0.15, _y("R360.1"))),
        _t("BARCODE_EYE_BUF", (_box("U74.14")[0] + 0.25, _y("U74.14")), via14()),
        _v("BARCODE_EYE_BUF", *via14()),
        # U78.36 (BARCODE_MCU) in from its inner end to a via in the ring
        _t("BARCODE_MCU", (_box("U78.36")[0] + 0.25, _y("U78.36")), mcu_via()),
        _v("BARCODE_MCU", *mcu_via()),
    ]


def zones() -> list[dict]:
    return []


def nets(board_nets: list[str]) -> list[str]:
    return [n for n in board_nets if n in FAMILY]


def layers(net: str) -> tuple[str, ...]:
    return FB


def order(nets: list[str]) -> list[str]:
    return []


def _rect(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def corridors() -> dict:
    """Each long leg's corridor (polygons, any layer), from the placed pads."""
    u15 = placed.footprint("U15").crtyd
    j7 = placed.footprint("J7").crtyd
    col = (_box("R156.1")[0] - 1.1, _box("R156.1")[0] + 1.6)      # the column by U60
    strip = (chk.NI_X1 + 6.8, chk.SPLIT_X - 7.7)                  # ruling 176 (d): x 219.8-224.3
    j59 = placed.footprint("J59").crtyd
    u65 = placed.footprint("U65").crtyd
    west = [_rect(0.5, 16.5, 92.5, 175.0),                         # under the IO Board
            _rect(0.5, j7[3] + 0.3, u15[2] + 9.0, 175.0),          # round J7's foot
            _rect(_box("R198.2")[0] - 0.5, u15[1], u15[2] + 9.0, j7[3] + 1.0),
            _rect(0.5, 9.0, 58.0, 17.0),                           # the BNC row
            _rect(j7[2] + 0.2, _box("R200.1")[1] - 1.0, u15[2] + 9.0, j7[3] + 1.0)]  # U74's
    return {
        "BARCODE_BUF": [_rect(u15[0], u15[1] - 2.2, col[1], u15[3]),
                        _rect(col[0], _y("U60.4") - 1.3, col[1], u15[1] - 0.2),
                        _rect(col[0], _y("U60.4") - 1.0, _box("U60.4")[2],
                              _y("U60.4") + 1.0)],
        "BARCODE_INTAN_BUF": [_rect(u15[2] - 2.0, chk.NI_Y1 + 1.3, strip[1], u15[3] + 2.0),
                              _rect(strip[0], u65[1] - 0.5, strip[1], chk.NI_Y1 + 2.0),
                              _rect(strip[0], _y("U65.6") - 1.6, _box("U65.6")[2],
                                    _y("U65.6") + 1.6)],
        "BARCODE_CAM": [_rect(_box("R279.2")[0] - 0.5, chk.NI_Y1 + 1.3, strip[1],
                              _box("R279.2")[3] + 3.0),
                        _rect(strip[0], j59[3] - 2.0, strip[1], chk.NI_Y1 + 2.0),
                        _rect(strip[0], _y("J59.3") - 1.6, j59[2] + 0.2, j59[3] + 2.5)],
        "CAM_SYNC_EYE": west, "CAM_SYNC_BEH1": west, "CAM_SYNC_BEH2": west,
        "CAM_SYNC_BEH3": west, "CAM_SYNC_BEH4": west,
        "BARCODE_HB_LED": west + [_rect(0.5, 150.0, u15[2] + 9.0, 180.0)],
        "BARCODE_EYE_BUF": [_rect(0.5, 140.0, 115.0, 230.0)],
        "BARCODE_MCU_IN": [_rect(_box("R360.2")[0] - 1.0, 140.0, _box("U108.5")[2],
                                 placed.footprint("U108").crtyd[3] + 1.0)],
        "BARCODE_MCU": [_rect(placed.footprint("U108").crtyd[0],
                              placed.footprint("U78").crtyd[1] - 0.5,
                              placed.footprint("U78").crtyd[2] + 2.0,
                              placed.footprint("U78").crtyd[3] + 1.5)],
        "BARCODE_INTAN": [_rect(chk.INTAN_X0 + 1.3, 1.0, _x("R205.1") + 2.0, 30.0)],
    }


def keep_out():
    """Where no long leg goes: the AGND region (K-2), on every copper layer."""
    from hardware.gen.route.search import rect_area
    out = [rect_area(*r, chk.COPPER_LAYERS) for r in chk.REGIONS["AGND"]]
    return out


def ep_keep():
    """The MCU's exposed pad (U78.61), its thermal-via field kept on B.Cu."""
    from hardware.gen.route.search import rect_area
    b = _box("U78.61")
    return [rect_area(b[0] - 0.3, b[1] - 0.3, b[2] + 0.3, b[3] + 0.3, (B,))]


def u78_west():
    """B.Cu outside U78's west pins (1 to 15), where their escape vias will stand: BARCODE_MCU
    leaves the body round its south-west corner instead."""
    from hardware.gen.route.search import rect_area
    w = _box("U78.8")
    return [rect_area(_box("U108.15")[2] + 1.2, _box("U78.1")[1] - 0.6, w[2] + 0.1,
                      _box("U78.15")[3] + 0.3, (B,))]


def chain_keep():
    """Ruling 112's clamp-chain box (stage 7's frame clamps keep out of it), which the camera
    syncs keep out of too. From the shared module, not from stage 7's."""
    from hardware.gen.route.stages.keeps import chain_box
    return chain_box()


CAM = [("CAM_SYNC_BEH4", "R202.2", "J17.1"), ("CAM_SYNC_BEH3", "R201.2", "J15.3"),
       ("CAM_SYNC_BEH2", "R200.2", "J15.1"), ("CAM_SYNC_BEH1", "R199.2", "J13.3"),
       ("CAM_SYNC_EYE", "R198.2", "J13.1")]


def route(ctx) -> None:
    from hardware.gen.route.search import Area, Copper, ViaSite, rect_area
    from hardware.gen.route.stages.s04_barrier_parts import IntanLine
    say = print
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    line.add_fences(("U60", "U65"))
    corridor = corridors()
    base_avoid = keep_out()
    t0 = time.time()

    def go(net, a, b, lay=FB, src_layers=None, extra_avoid=(), **kw):
        if a == "cu":
            src = [Copper(net, layers=src_layers or lay)]
        elif isinstance(a, tuple):
            src = [Copper(net, layers=src_layers or lay, clip=a)]
        else:
            src = [line.term(a, lay)]
        dst = [line.term(b, lay)] if isinstance(b, str) else [b]
        if net in corridor:
            kw["within"] = [Area(poly, FB) for poly in corridor[net]]
        kw["avoid"] = list(base_avoid) + list(extra_avoid)
        t = time.time()
        p = line.go(f"{net}:{a}-{b}", net, src, dst, lay, **kw)
        say(f"  {net} {a}-{b}: {'ok' if p else 'FAILED'} {time.time() - t:.1f}s")
        return p

    # U74's outputs to their 47 Ohm resistors (K-7) and R323, R360: short, both layers
    # (16, 17 and 14 are fixed(): 16 whole, 17 and 14 to vias in the body)
    for pin, r in (("U74.18", "R200.1"), ("U74.15", "R279.1")):
        go(line.P[pin].net, pin, r, FB, layer_cost={B: 2.0}, max_cost=12.0)
    v = via14()
    go("BARCODE_EYE_BUF", (v[0] - 0.4, v[1] - 0.4, v[0] + 0.4, v[1] + 0.4), "R323.1", FB,
       src_layers=(B,), max_cost=20.0)
    # the LED anodes' stubs (each anode's resistor lies by its pin's outer end)
    go("BARCODE_NI_LEDA", "U60.3", "R156.2", (F,), allow_via=False)
    go("BARCODE_INTAN_LEDA", "U65.5", "R173.2", (F,), allow_via=False, max_cost=8.0)
    # BARCODE_RAW: the two vias joined on B.Cu, and J7.11 from them
    rv, rvw = raw_via(), raw_via_w()
    go("BARCODE_RAW", (rvw[0] - 0.4, rvw[1] - 0.4, rvw[0] + 0.4, rvw[1] + 0.4),
       Copper("BARCODE_RAW", layers=(B,), clip=(rv[0] - 0.4, rv[1] - 0.4, rv[0] + 0.4,
                                                 rv[1] + 0.4)), (B,), allow_via=False)
    go("BARCODE_RAW", "cu", "J7.11", (B,), src_layers=(B,), allow_via=False)
    # the long legs east and north, on B.Cu (F.Cu at 5x)
    go("BARCODE_BUF", "cu", "U60.4", FB, src_layers=(B,), layer_cost={F: 5.0})
    # BARCODE_CAM first: it takes the strip's inner lane (west, and north along the field's
    # top), so that BARCODE_INTAN_BUF, outside it, peels off east to U65.6 without crossing
    go("BARCODE_CAM", "R279.2", "J59.3", FB, layer_cost={F: 5.0})
    go("BARCODE_INTAN_BUF", "cu", "U65.6", FB, src_layers=(B,), layer_cost={F: 5.0})
    # the camera syncs to the rack-edge BNCs, the three from U74's resistors first
    # (a via costs 8 mm here: the three from U15's resistors cross the headers' pin-1 row
    # and BARCODE_CAM's B.Cu once each, on F.Cu, not by hopping between them)
    for net, a, b in CAM:
        go(net, a, b, FB, layer_cost={F: 3.0}, via_cost=8.0, extra_avoid=chain_keep())
    go("BARCODE_HB_LED", "R195.2", "D43.2", FB, layer_cost={F: 3.0}, via_cost=8.0,
       extra_avoid=chain_keep())
    go("BARCODE_EYE_BUF", "cu", "Q3.1", FB, layer_cost={F: 5.0})
    # the MCU's legs
    go("BARCODE_MCU_IN", "R360.2", "U108.5", FB, layer_cost={F: 5.0})
    mv = mcu_via()
    go("BARCODE_MCU", (mv[0] - 0.4, mv[1] - 0.4, mv[0] + 0.4, mv[1] + 0.4), "U108.15", FB,
       src_layers=(B,), layer_cost={F: 2.0}, extra_avoid=ep_keep() + u78_west())
    # the Intan barcode inside the Intan island, then to its BNC
    go("BARCODE_INTAN", "cu", "R205.1", (F,), allow_via=False)
    go("BARCODE_INTAN_BNC", "R205.2", "J46.1", (F,), allow_via=False)
    for label in line.failed:
        ctx.failed[label] = [label]
    say(f"barcode: {time.time() - t0:.0f} s, {len(line.failed)} failed")
    # the escape probe (stage 4's): no later stage walled off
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
    F.Cu stub of at most PROBE_TRACK mm (the shared probe, escape.probe_near), for the
    barcode family."""
    from hardware.gen.route.stages.escape import probe_near as shared
    return shared(ctx, line, FAMILY, near=PROBE_NEAR, track=PROBE_TRACK)
