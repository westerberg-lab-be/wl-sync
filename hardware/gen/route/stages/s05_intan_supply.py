"""Stage 5 (task R6): the Intan supply chain, routing-brief §3 step 5.

U2's isolated secondary through the two pi filters to the LDOs U3 (TPS7A4901, +12 V) and U4
(TPS7A3001, -12 V), the LDOs' PowerPADs, FB and NR/SS parts, and every ISO_PWR branch stage
2's planes do not reach (P-4 to P-6, N-5, N-12; plan, Notes from R3). Every piece is
hand-planned in fixed(), where a reviewer can read it: the area is small, each piece has one
right place, and the INA105 row's supply pins repeat one pattern eight times. Board frame,
mm, y down; every via 0.6 mm on a 0.3 mm drill (N-14); no via in, or within 0.2 mm of, an
SMD pad (N-16), except the vias in U3 and U4 pad 9, which N-16 exempts.

THE PI FILTERS (P-4: "U2 pin 5 -> C10 -> FB1 -> C11 -> U3 ... U2 pin 4 -> C16 -> FB2 -> C17
-> U4. No branch is taken off before the LDOs"). Each capacitor sits in line: the copper
arriving at its pad 1 and the copper leaving it touch only through the pad, entering from
opposite sides. Both ferrites are placed with pad 1 (the raw side) to the west, so the raw
copper (C10.1 east of FB1) and the filtered copper (C11.1 west of FB1) cross over the
ferrite. They pass it on opposite sides, the raw arc north of the ferrite and the
filtered arc south of it, 0.75 mm clear of its pads, so input and output never run side by
side (P-4's [engineering judgment] "must not couple round the ferrite").
- ISO_P15_RAW: U2.5 (a through-hole pin) on B.Cu, west round U2.6, south to a via under
  C10.1, which enters C10.1 from the south; the arc to FB1.1 leaves C10.1 north.
- ISO_N15_RAW: U2.4 on B.Cu east of U2.5 and U2.6 (x 162.5), south to a via under C16.1;
  the same arcs as the +15 V side, 8.5 mm south.
- ISO_P15_FILT / ISO_N15_FILT: the arc from FB1.2 enters C11.1 from the south. From C11.1,
  U3 pin 8 is fed on F.Cu (from its outer end, along the pin's top half, 0.325 mm clear of
  pin 7), and pin 5 from its free (south) end through a via pair and B.Cu (a via west of
  C11.1, a via south-west of pin 5): an F.Cu join of pins 5 and 8 round the east end would
  enclose pin 6, whose NR/SS capacitor C12 lies south of pin 5.
- N-12 (0.6 mm on the outer layers between the +15 V and -15 V nets): the two filters are
  8.5 mm apart; the two raw B.Cu runs are 3.9 mm apart at their closest (x 158.6 and 162.5),
  and ISO_N15_RAW passes U2.5's pad 1.2 mm clear.

THE LDOs (P-5, P-6; U3 and U4 are HVSSOP-8, 0.5 mm pads at 0.65 mm pitch, 0.15 mm apart).
- S-5: no pad needs 0.15 mm, and no track is narrower than its class. Each ISO_PWR pin is
  entered at 0.5 mm where it has no neighbour (pin 1 from the north, pin 5 from the south,
  pin 8 along its top half), with the nearest other pad 0.275 mm (pins 1, 5) or 0.325 mm
  (pin 8) from the track; FB (pin 2) and NR/SS (pin 6) leave along their pin's centre line
  at 0.25 mm, 0.275 mm from the pins either side. S-5's courtyard relaxation is never
  used.
- P-5: C11/C14 (U3) and C17/C20 (U4) as placed. FB (U3_FB: pin 2 -> C13.1 -> R2.1 -> R1.2;
  U4_FB: pin 2 -> C19.1 -> R4.1 and R3.2) and NR/SS (pin 6 -> C12.1, C18.1) on 0.25 mm F.Cu,
  no via. Pin 7 (DNC) gets no copper.
- P-6: pad 9 is soldered to an INTAN_GND area on L1 (the pad itself, joined on F.Cu to
  pin 4, to the output capacitors' ground pads C15.2 and C14.2 (C21.2, C20.2) and to the
  NR/SS capacitor's C12.2 (C18.2), so the LDO's local grounds meet at its PowerPAD and
  need no via of their own in the ISO_N12 band) and tied to the L2 INTAN_GND
  plane by four vias under the pad, 2 x 2 at 0.8 x 1.0 mm (the count and size are
  [engineering judgment]: the sources give neither; four N-14 vias fit inside the
  1.57 x 1.89 mm pad with 0.5 mm of laminate between drills). "No other net's copper
  passes under either part" (all four layers, the ruling of R3 fix round 1): inside each
  courtyard every track, via and fill is on one of the part's own nets; In1.Cu there is
  INTAN_GND and In2.Cu the part's own output (ISO_P12 under U3, ISO_N12 under U4).
- The outputs: pin 1 north to R1.1 / its via, with the feed-forward capacitor C13.2 / C19.2
  on it; the output capacitors C14.1 and C15.1 (C20.1, C21.1) joined, with a via of their
  own between them. Pin 1 and the output capacitors meet on the output plane under the
  part (ISO_P12 under U3, ISO_N12 under U4), their vias 5.5 mm (U3) and 5.2 mm (U4) apart:
  the FB track from pin 2 and the feed-forward capacitor lie between pin 1 and the output
  capacitors on F.Cu.

THE ISO_PWR BRANCHES THE PLANES DO NOT REACH (Notes from R3).
- ISO_5V: one plane via at (154.2, 174.0) in the ISO_5V block's south-east, feeding C158.1
  and U75.20 on F.Cu (east along y 180, over the raw B.Cu runs) and D39.2 on B.Cu (south
  along x 154.2, 44 mm, then a via beside D39.2). R183.1 and R185.1 (U65's LED resistors)
  take the plane by a via each, south of the pad, leaving the resistor's LED end free for
  R12.
- The INA105 row (U39 to U53): pin 7 (ISO_P12) to its capacitor pad 1 and on to a plane via
  beyond it; pin 4 (ISO_N12) to a via in the ISO_N12 strip just south-west of the pin; each
  ISO_N12 capacitor south of the row (C93, C101, C105, C109, C113, C117) up the gap west of
  its INA105's pin-5 column to that via, and C89 and C97 (in the strip, beside pin 4) to the
  pin by a 1.4 mm track. Nothing is placed north of the row's top pins, where R8's MUX_OUT
  and AGND sense traces arrive (B-17, B-18), or between the pins 5 and 6 and their
  resistors, R9's and R10's.
- Every other capacitor and resistor ground pad this stage routes (the filters', R2.2,
  R4.2, C158.2, the INA105 bypasses') takes INTAN_GND by a via of its own. None of these
  vias sits in the ISO_N12 strip or in the U4 band where it would narrow ISO_N12: C89.2's
  and C97.2's vias are south of the strip, C11.2's and C17.2's between the capacitor and
  its ferrite (plane necks unchanged from stage 4).

ISO_PWR widths (N-5): every ISO_PWR track is 0.5 mm. FB and NR/SS are Default class at
0.25 mm; the INTAN_GND ties at the LDOs are 0.3 mm (pin 4 to pad 9 passes pin 3 at
0.25 mm), and the ground-pad stubs 0.5 mm.

COMPLETE: the seven ISO_PWR nets this stage finishes (ISO_P15_RAW, ISO_N15_RAW,
ISO_P15_FILT, ISO_N15_FILT, ISO_P12, ISO_N12, ISO_5V; ISO_5V_RTN and U63_VIN are stage 4's)
and the four FB and NR/SS nets. INTAN_GND is touched, not complete.
"""
from __future__ import annotations

STAGE = 5
NAME = "intan-supply"
DUE = ["P-5", "P-8"]
COMPLETE = ["ISO_5V", "ISO_N12", "ISO_N15_FILT", "ISO_N15_RAW", "ISO_P12", "ISO_P15_FILT",
            "ISO_P15_RAW", "U3_FB", "U3_NRSS", "U4_FB", "U4_NRSS"]

VIA = {"size": 0.6, "drill": 0.3}
W_ISO = 0.5          # ISO_PWR (N-5)
W_SIG = 0.25         # FB and NR/SS (Default class, 0.2 minimum)
W_TIE = 0.3          # pin 4 to pad 9 (passes pin 3 at 0.25 mm)
W_GND = 0.5          # a ground pad's stub to its via
GND = "INTAN_GND"
DY = 8.5             # U4's chain is U3's, 8.5 mm south (FB2, C16, C17, C18 likewise)


def _t(net, width, *pts, layer="F.Cu"):
    return {"track": {"net": net, "layer": layer, "width": width,
                      "pts": [[round(p[0], 4), round(p[1], 4)] for p in pts]}}


def _v(net, x, y):
    return {"via": {"net": net, "at": [round(x, 4), round(y, 4)], **VIA}}


def _gnd(pad, via):
    """A ground pad's stub to its own INTAN_GND via."""
    return [_t(GND, W_GND, pad, via), _v(GND, *via)]


# ---- the pi filters and the LDOs' east side (U4's is U3's, DY south) ------------------------
def _chain(dy: float, filt: str, nrss: str) -> list[dict]:
    """FB1 (FB2) -> C11 (C17) -> U3 (U4) pins 5 and 8, the raw arc C10 (C16) -> FB1 (FB2),
    NR/SS, the P-6 vias and pad 9's ground ties, for the LDO at y offset dy."""
    raw = "ISO_P15_RAW" if dy == 0 else "ISO_N15_RAW"
    y = lambda v: v + dy                                       # noqa: E731
    out = [
        # the raw arc, north of the ferrite: C10.1 (from its north end) -> FB1.1
        _t(raw, W_ISO, (159.05, y(183.2)), (159.05, y(182.4)), (158.55, y(181.9)),
           (154.65, y(181.9)), (154.15, y(182.4)), (154.15, y(183.2))),
        # the raw input: a via south of C10.1, into the pad from its south end
        _t(raw, W_ISO, (159.05, y(185.0)), (159.05, y(183.8))),
        _v(raw, 159.05, y(185.0)),
        # the filtered arc, south of the ferrite: FB1.2 -> C11.1 (from its south end)
        _t(filt, W_ISO, (156.45, y(183.8)), (156.45, y(184.6)), (155.95, y(185.1)),
           (150.15, y(185.1)), (149.65, y(184.6)), (149.65, y(183.8))),
        # C11.1 -> U3.8, entering the pin's top half from its outer (east) end; pin 7 is
        # 0.325 mm below the track
        _t(filt, W_ISO, (149.3, y(182.9)), (148.75, y(182.35)), (146.3, y(182.35))),
        # C11.1 -> a via west of it -> B.Cu -> a via south-west of pin 5 -> U3.5 (south end)
        _t(filt, W_ISO, (149.4, y(183.5)), (148.35, y(183.5))),
        _v(filt, 148.35, y(183.5)),
        _t(filt, W_ISO, (148.35, y(183.5)), (145.0, y(185.35)), layer="B.Cu"),
        _v(filt, 145.0, y(185.35)),
        _t(filt, W_ISO, (145.0, y(185.35)), (145.7, y(184.65))),
        # NR/SS: pin 6 east, round pin 5's end, into C12.1 from the north-east
        _t(nrss, W_SIG, (146.75, y(183.825)), (147.25, y(183.825)), (147.25, y(185.6)),
           (146.65, y(186.2))),
        # P-6: pin 4 -> pad 9 -> C15.2, on F.Cu
        _t(GND, W_TIE, (142.2, y(184.475)), (142.9, y(184.475)), (143.4, y(184.2))),
        _t(GND, W_TIE, (142.9, y(184.475)), (143.275, y(185.9))),
        # the LDO's ground pads on the same L1 area: C12.2 (NR/SS) and the output
        # capacitor C14.2 join C15.2 on F.Cu, so pad 9's vias are their plane contact
        _t(GND, W_GND, (145.9, y(187.8)), (143.8, y(187.8)), (143.275, y(187.275)),
           (143.275, y(186.5))),
    ]
    # P-6: four vias under pad 9 to the L2 INTAN_GND plane
    out += [_v(GND, x, y(yy)) for x in (143.6, 144.4) for yy in (183.0, 184.0)]
    # the filters' ground pads, each by its own via: C10.2's north, C11.2's east, in the gap
    # to the ferrite (north of C17.2, U4's twin would leave ISO_N12 a 3.1 mm neck under the
    # U4 band's top edge)
    out += _gnd((160.95, y(183.2)), (160.95, y(182.1)))
    out += _gnd((151.8, y(183.5)), (152.65, y(183.5)))
    return out


def _u3_west() -> list[dict]:
    """U3's output (ISO_P12) and feedback (U3_FB), west of the part."""
    out = [
        # pin 1 from its free (north) end to R1.1, a plane via on the way, C13.2 off it
        # (a branch and a via each join at a vertex: KiCad joins a track end to another
        # track's end, and the judge's net graph joins a via only to a track end)
        _t("ISO_P12", W_ISO, (141.85, 182.4), (141.85, 181.5), (141.85, 180.6),
           (141.85, 179.0)),
        _v("ISO_P12", 141.85, 180.6),
        _t("ISO_P12", W_ISO, (141.85, 181.5), (141.375, 181.975), (140.0, 181.975)),
        # the output capacitors C14.1 and C15.1, joined, with a plane via between them
        _t("ISO_P12", W_ISO, (139.9, 185.4), (140.45, 185.95), (140.75, 185.95),
           (141.05, 186.25), (141.5, 186.25)),
        _v("ISO_P12", 140.75, 185.95),
        # U3_FB: pin 2 -> C13.1 -> R2.1, and R2.1 north round C13's west to R1.2
        _t("U3_FB", W_SIG, (141.6, 183.175), (140.0, 183.175)),
        _t("U3_FB", W_SIG, (139.5, 183.3), (138.2, 183.3)),
        _t("U3_FB", W_SIG, (138.1, 182.9), (138.1, 179.25), (138.6, 178.75), (139.9, 178.75)),
    ]
    # C14.2 east under C15.1 to C15.2, on pad 9's L1 ground area
    out.append(_t(GND, W_GND, (140.0, 187.45), (142.7, 187.45), (143.275, 186.875),
                  (143.275, 186.5)))
    out += _gnd((136.2, 183.25), (135.35, 183.25))             # R2.2
    return out


def _u4_west() -> list[dict]:
    """U4's output (ISO_N12) and feedback (U4_FB), west of the part."""
    out = [
        # pin 1 from its free (north) end to a plane via, C19.2 off it
        _t("ISO_N12", W_ISO, (141.85, 190.9), (141.85, 190.3), (141.85, 189.4)),
        _v("ISO_N12", 141.85, 189.4),
        _t("ISO_N12", W_ISO, (141.85, 190.3), (140.0, 190.3)),
        # the output capacitors C20.1 and C21.1, joined, with a plane via between them
        _t("ISO_N12", W_ISO, (139.9, 193.9), (140.45, 194.45), (140.75, 194.45),
           (141.05, 194.75), (141.5, 194.75)),
        _v("ISO_N12", 140.75, 194.45),
        # R3.1 to the plane by its own via, west
        _t("ISO_N12", W_ISO, (137.3, 192.925), (136.4, 192.925)),
        _v("ISO_N12", 136.4, 192.925),
        # U4_FB: pin 2 -> C19.1 -> west and north to R4.1, and south to R3.2
        _t("U4_FB", W_SIG, (141.6, 191.675), (140.1, 191.675)),
        _t("U4_FB", W_SIG, (139.5, 192.1), (138.375, 192.1), (138.375, 190.65),
           (137.3, 189.575)),
        _t("U4_FB", W_SIG, (138.375, 192.1), (138.375, 194.05), (137.85, 194.575)),
    ]
    # C20.2 east under C21.1 to C21.2, on pad 9's L1 ground area
    out.append(_t(GND, W_GND, (140.0, 195.95), (142.7, 195.95), (143.275, 195.375),
                  (143.275, 195.0)))
    out += _gnd((135.2, 189.5), (134.35, 189.5))               # R4.2
    return out


# ---- ISO_5V: the branches the plane does not reach ----------------------------------------
ISO5V_VIA = (154.2, 174.0)        # in the ISO_5V block, x <= 155, y <= 178


def _iso5v() -> list[dict]:
    x, y = ISO5V_VIA
    out = [
        _v("ISO_5V", x, y),
        # F.Cu east along y 180 to C158.1, then U75.20
        _t("ISO_5V", W_ISO, (x, y), (x, 179.5), (154.7, 180.0), (168.5, 180.0),
           (169.0, 180.5), (169.0, 183.0), (169.5, 183.5), (170.75, 183.5)),
        _t("ISO_5V", W_ISO, (170.95, 183.75), (170.95, 185.0)),
        # B.Cu south along x 154.2 to a via west of D39.2
        _t("ISO_5V", W_ISO, (x, y), (x, 216.15), (147.9, 222.45), layer="B.Cu"),
        _v("ISO_5V", 147.9, 222.45),
        _t("ISO_5V", W_ISO, (147.9, 222.45), (149.2, 222.45)),
        # U65's LED resistors' ISO_5V pads, each to the plane by its own via
        _t("ISO_5V", W_ISO, (133.5, 174.8), (133.5, 175.65)), _v("ISO_5V", 133.5, 175.65),
        _t("ISO_5V", W_ISO, (136.5, 176.55), (136.5, 177.4)), _v("ISO_5V", 136.5, 177.4),
    ]
    out += _gnd((171.0, 181.75), (171.0, 180.9))               # C158.2
    return out


# ---- the raw inputs from U2 (through-hole pins, B.Cu) --------------------------------------
def _u2() -> list[dict]:
    # U2 straddles the Intan line (y 165): each track ends in its pin south of the pin's
    # centre, the pin's outer half (B-13-ALL)
    return [
        # ISO_P15_RAW: U2.5 west round U2.6 to the via south of C10.1
        _t("ISO_P15_RAW", W_ISO, (160.12, 174.0), (158.6, 175.52), (158.6, 184.55),
           (159.05, 185.0), layer="B.Cu"),
        # ISO_N15_RAW: U2.4 east of U2.5 and U2.6, then south to the via south of C16.1
        _t("ISO_N15_RAW", W_ISO, (160.12, 169.0), (161.5, 169.0), (162.5, 170.0),
           (162.5, 192.5), (161.5, 193.5), (159.05, 193.5), layer="B.Cu"),
    ]


# ---- the INA105 row -------------------------------------------------------------------------
# (INA105, x of its pin-4/5 column, its ISO_P12 capacitor (pad 1 x, y; pad 2 y), its ISO_N12
# capacitor south of the row (pad 1 x, y; pad 2 y) or None, its ISO_N12 capacitor in the strip
# beside pin 4 (pad 1 x, y; pad 2 x) or None). Pad centres from the placed board.
INA105 = [
    ("U39", 173.095, (177.5, 175.725, 177.275), None, (171.275, 168.5, 169.725)),
    ("U41", 181.295, (185.75, 175.725, 177.275), (180.75, 175.725, 177.275), None),
    ("U43", 189.495, (194.0, 175.725, 177.275), None, None),
    ("U45", 197.695, (202.0, 175.725, 177.275), (196.5, 175.975, 177.525),
     (195.5, 168.475, 170.025)),
    ("U47", 205.895, (210.25, 175.725, 177.275), (205.25, 176.975, 178.525), None),
    ("U49", 214.095, (218.5, 175.725, 177.275), (213.5, 176.975, 178.525), None),
    ("U51", 222.295, (226.75, 175.725, 177.275), (221.75, 176.975, 178.525), None),
    ("U53", 230.495, (235.0, 175.975, 177.525), (230.5, 178.475, 180.025), None),
]
PIN_PITCH = 1.27
N12_VIA_Y = 170.55                # in the ISO_N12 strip (y 166.25 to 171.3), between the rows
SIDE = 1.1                        # a capacitor's plane and ground vias, east of its pads
STRIP_CLEAR_Y = 172.0             # a ground via south of the strip: its 0.5 mm antipad ends
                                  # at 171.5, clear of the strip's edge at 171.3


def _ina105() -> list[dict]:
    out = []
    for ref, x4, (px, py, py2), south, beside in INA105:
        x2 = x4 + 2 * PIN_PITCH                               # pins 2 and 7
        # ISO_P12: pin 7 (from its south end) -> the capacitor -> a plane via east of it
        d = py - 174.9
        out += [_t("ISO_P12", W_ISO, (x2, 174.2), (x2, 174.9), (x2 + d, py),
                   (px + SIDE, py)),
                _v("ISO_P12", px + SIDE, py)]
        out += _gnd((px, py2), (px + SIDE, py2))
        # ISO_N12: pin 4 (from its south end) -> a via in the strip, south-west of the pin
        xv = x4 - 1.0
        out += [_t("ISO_N12", W_ISO, (xv, N12_VIA_Y), (x4, N12_VIA_Y - 1.0), (x4, 169.3)),
                _v("ISO_N12", xv, N12_VIA_Y)]
        if south is not None:                 # the capacitor south of the row, up the gap
            cx, cy, cy2 = south
            y0 = cy - 0.25
            out.append(_t("ISO_N12", W_ISO, (cx, y0), (xv, y0 - abs(xv - cx)),
                          (xv, N12_VIA_Y)))
            out += _gnd((cx, cy2 + 0.25), (cx, cy2 + 1.075))
        if beside is not None:                # the capacitor in the strip, beside pin 4
            cx, cy, gx = beside
            out.append(_t("ISO_N12", W_ISO, (cx + 0.3, cy), (x4 - 0.2, cy)))
            # its ground pad's via goes south, out of the 5.05 mm strip: a ground via in the
            # strip would leave a 3 mm neck of ISO_N12 beside its antipad
            if ref == "U39":                  # C89.2, west of C89.1 on the same row
                out += _gnd((gx, cy + 0.25), (gx, STRIP_CLEAR_Y))
            else:                             # C97.2, south of C97.1
                out += _gnd((cx, gx + 0.25), (cx, STRIP_CLEAR_Y))
    return out


def fixed() -> list[dict]:
    return (_chain(0.0, "ISO_P15_FILT", "U3_NRSS") + _chain(DY, "ISO_N15_FILT", "U4_NRSS")
            + _u3_west() + _u4_west() + _u2() + _iso5v() + _ina105())


def zones() -> list[dict]:
    return []                      # every plane is stage 2's


def nets(board_nets: list[str]) -> list[str]:
    touched = {(f.get("track") or f.get("via"))["net"] for f in fixed()}
    return [n for n in board_nets if n in touched]


def layers(net: str) -> tuple[str, ...]:
    return ("F.Cu", "B.Cu")


def order(nets: list[str]) -> list[str]:
    return []                      # everything is in fixed()
