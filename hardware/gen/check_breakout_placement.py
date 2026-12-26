"""Check for hardware/breakout/breakout.kicad_pcb -- the breakout's generated placement
(layout task L4, plan Task 14 Step 3).

    python3 hardware/gen/check_breakout_placement.py [pcb_path] [contract_path]

What it asserts, on the board FILE as committed (it re-reads every footprint's `(at ...)` and
every pad out of the text, so it holds for a file pcbnew has since saved, and for a routed
one):

1. Every reference in hardware/breakout/netlist-contract.json is placed exactly once, and
   nothing else is placed except what MECHANICAL names: the IO Board's two standoffs, the
   board's eight mounting holes, each at its MOUNTING_HOLES position, one unplated 3.2 mm
   hole with no net (M-16), and the three fiducials, each at its FIDUCIALS position with no
   net, off the BOM (ruling 82).
2. Every pad carries the net the contract gives its pin, and no other.
3. Each panel part (PANEL below: BNC, MDR68, DB37, ST and Versatile Link, on the rack, the
   rack-end and the booth) sits at its panel position along its edge and at its family's edge
   datum within PANEL_TOL_MM, on its layer (the underside MDR68s on B.Cu, mirrored as
   pcbnew's Flip stores them), faces outward, with an MDR68's contact 1 on the side its drawing
   and its layer give; each side's parts are in the floorplan's order (floorplan.md §S.1); no
   two panel parts' courtyards overlap but the interlocked Versatile Link pairs; and no
   underside part's through-hole pad is in a top-side courtyard, or the reverse.
4. No part is in the wrong domain region. This is the check that matters most: a part on
   the wrong side of a barrier defeats the barrier with a clean netlist and a clean DRC.
5. No copper is in any slot or in any barrier's copper-free band, and the slots themselves
   are where the constraints put them, at the widths they rule.
6. The keep-outs that guard the barriers exist as rule areas on every copper layer, and
   so does each mounting hole's, `mh_<ref>`, a circle of MOUNTING_KEEPOUT_R_MM that no
   courtyard enters, outside the NI and Intan islands and the IO Board's outline and over no
   underside body; and so do H1's, H2's and the IO Board's port-edge row's (KEEPOUT_DISCS,
   ruling 168). No
   reference text enters that circle either, about any mounting hole or IO Board standoff
   (rev B task 13, ruling 143): the label pass keeps courtyards out of a hole's disc but not
   text, and U60's text once stood 3.21 mm from H10 (ruling 139).
7. The project file carries the net classes, so that DRC is run against them. (That the
   committed project and rules file switch no check off is tested on the files themselves:
   `ignored_rules` and `ignored_dru_rules`, rulings 142 and 143.)
8. No two straight segments from an ORDERED_GROUP's parts to the pins they serve cross, nor
   two inputs' chains (INPUT_CHAINS: pin to each stage's part in turn), nor two of the
   pairs' event links (EVENT_LINKS: output pin to LED pin), so that the nets need not cross
   one another (rulings 110, 111 and 117, controller rulings R21, R22 and R26).

HOW A PART'S DOMAIN IS DERIVED (check 4). The netlist contract has no "domain" field. It has
something better: which ground and which rails each part's pins are on. constraints.md §2
gives the four domains by their ground net and rails (SEEDS below). From those:

  - a part whose pins touch the seed nets of exactly ONE domain is in that domain;
  - every net such a part touches is thereby a net of that domain;
  - a part with no seed pin at all (a series resistor between two signal nets) takes the
    domain of its nets, if they agree; and so on to a fixed point.

Three kinds of part do not come out with one domain, and each kind is DECLARED here, from
the constraint that makes it legitimate, rather than inferred:

  - STRADDLERS: the parts constraints.md B-3, B-4, B-6 and B-13 put across a galvanic
    barrier. Each has a pin-to-side map (B-10, B-12, B-13), every pad is checked against
    it, and the map itself is cross-checked against the nets wherever the nets decide.
    Straddlers are kept out of the propagation above: an optocoupler's only seed pins are
    on its isolated side, and letting it lend that domain to its LED nets is exactly the
    error this check exists to catch.
  - DECLARED_HOME: parts that legitimately carry a pin of another domain while sitting
    wholly in one region (the Intan-side INA105s, B-17; the threshold DAC, G-12; the
    comparator feedback parts, K-26; and the like).
  - the star tie NT1, which is on the AGND/DGND line by definition (G-1, G-2).

What is left over is the set of nets that cross between two domains. It is compared with
EXPECTED_CROSSINGS, which is constraints.md G-11 and B-17 written out, so a net that
crosses a boundary without a constraint behind it fails the check.

Coordinates. The board file's frame is KiCad's: x to the right, y DOWN. Rev B fiber (task 9,
floorplan.md §S, rulings 163 to 178, "Rn") has four connector sides: the RACK edge y = 0, the
RACK-END edge x = BOARD_W, the BOOTH edge y = BOARD_H (optical ports only) and the PI edge
x = 0 (the CM5 IO Board's ports). pcbnew shows the board from above with the rack at the top,
nothing mirrored. DGND is at the left, the NI island on the rack edge at x 145 to 213, the
Intan island on the rack edge at x 232 to 286.5 with its left side on the split, and AGND
the column x >= 232 outside it (R165).
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_pcb import (  # noqa: E402
    _child_at, _child_tag, _find_balanced, _split_children, place_point,
)

REPO = Path(__file__).resolve().parents[2]
PCB_PATH = REPO / "hardware" / "breakout" / "breakout.kicad_pcb"
CONTRACT_PATH = REPO / "hardware" / "breakout" / "netlist-contract.json"
PRO_PATH = REPO / "hardware" / "breakout" / "breakout.kicad_pro"
# Each capacitor's owner, as the generator placed it (gen_breakout_pcb.decoupler_owners), for
# check 10; the generator writes it beside the board it builds, and this is the committed one
OWNERS_PATH = REPO / "hardware" / "breakout" / "decoupler-owners.json"
DRU_PATH = REPO / "hardware" / "breakout" / "breakout.kicad_dru"

BOARD_W, BOARD_H = 320.0, 240.0  # S-2 rev B fiber: the user's BOARD_W (2026-12-19), ruling 164

# The four sides (floorplan.md §S, ruling 163): name -> (axis, coordinate of the edge line,
# the outward normal). The rack and booth edges are lines y = c, the rack-end and Pi edges x = c.
SIDES: dict[str, tuple[str, float, tuple[float, float]]] = {
    "rack": ("y", 0.0, (0.0, -1.0)),
    "rack-end": ("x", BOARD_W, (1.0, 0.0)),
    "booth": ("y", BOARD_H, (0.0, 1.0)),
    "pi": ("x", 0.0, (-1.0, 0.0)),
}

# ---------------------------------------------------------------------------
# The floorplan, as geometry. floorplan.md §S.1 (the table) and §S.4 (barriers, islands and
# the split); rulings 163 to 166. Rectangles are (x0, y0, x1, y1) in the board frame.
# ---------------------------------------------------------------------------
# Task 9 fix round 1: rev B's NI_X (75, the island's right side) and NI_BACK_Y (94, its
# minimum y) are renamed, so no caller reads a new value under an old meaning.
NI_X0 = 145.0         # the NI island's left (minimum x) side, its slotted line (the optocouplers)
NI_X1 = 213.0         # the NI island's right side, toward the DGND strip (B-24 crosses it)
NI_Y1 = 90.0          # the NI island's inboard (maximum y) side, and U62's slotted line
INTAN_X0, INTAN_X1 = 232.0, 286.5   # the Intan island's sides; x = 232 is on the split
INTAN_LINE_Y = 70.0   # the Intan island's inboard side, where B-17's INA105 traces cross
SPLIT_X = 232.0       # the AGND/DGND split, from the Intan island's corner to the booth edge
# G-10's crossing corridor on the split (ruling 166): every G-11 net crosses at y 74 to 126,
# by NT1 at y about 82. The judge holds the copper to it; here it is the one definition.
CORRIDOR_Y = (74.0, 126.0)

REGIONS: dict[str, list[tuple[float, float, float, float]]] = {
    "NI": [(NI_X0, 0.0, NI_X1, NI_Y1)],
    "INTAN": [(INTAN_X0, 0.0, INTAN_X1, INTAN_LINE_Y)],
    "DGND": [
        (0.0, 0.0, NI_X0, BOARD_H),
        (NI_X0, NI_Y1, SPLIT_X, BOARD_H),
        (NI_X1, 0.0, SPLIT_X, NI_Y1),       # the DGND strip between the islands
    ],
    "AGND": [
        (SPLIT_X, INTAN_LINE_Y, BOARD_W, BOARD_H),
        (INTAN_X1, 0.0, BOARD_W, INTAN_LINE_Y),
    ],
}

BAND_MM = 2.5        # B-7: the copper-free band along every barrier line
SLOT_MM = 2.5        # B-3: the slot under each straddler, at least, except the two below
SLOT_OPTO_MM = 2.0   # B-11, ruling R6 (2026-11-20): under the eight SOIC-16 optocouplers
SLOT_C162_MM = 1.5   # B-14, ruling R5 (2026-11-20): under C162 only
KEEPOUT_MARGIN_MM = 1.0  # B-8: the keep-out beyond each cutout
SPLIT_GAP_MM = 1.0   # G-9: the AGND/DGND gap on L2 and L3
_H = BAND_MM / 2
# B-24 (ruling 178 (c)): the lever/button trio's window in the NI island's right-hand band
B24_WINDOW_Y = (18.0, 20.0)

# Each barrier segment: (name, band rectangle, whether tracks may cross it). The islands'
# sides on the rack edge run to the edge itself (B-9 rev B fiber: no slot reaches it).
# B-17: the Intan island's inboard side is crossed by the INA105s' traces (A_PD*_NI_BUF and
# their AGND sense). B-24: the NI island's right side, at y 18 to 20, by J45's trio.
BANDS: list[tuple[str, tuple[float, float, float, float], bool]] = [
    ("ni_band_left", (NI_X0 - _H, 0.0, NI_X0 + _H, NI_Y1 + _H), False),
    ("ni_band_back", (NI_X0 - _H, NI_Y1 - _H, NI_X1 + _H, NI_Y1 + _H), False),
    ("ni_band_right", (NI_X1 - _H, 0.0, NI_X1 + _H, B24_WINDOW_Y[0]), False),
    ("ni_band_b24", (NI_X1 - _H, B24_WINDOW_Y[0], NI_X1 + _H, B24_WINDOW_Y[1]), True),
    ("ni_band_right_in", (NI_X1 - _H, B24_WINDOW_Y[1], NI_X1 + _H, NI_Y1 + _H), False),
    ("intan_band_left", (INTAN_X0 - _H, 0.0, INTAN_X0 + _H, INTAN_LINE_Y + _H), False),
    ("intan_band_back", (INTAN_X0 + _H, INTAN_LINE_Y - _H, INTAN_X1 + _H, INTAN_LINE_Y + _H), True),
    ("intan_band_right", (INTAN_X1 - _H, 0.0, INTAN_X1 + _H, INTAN_LINE_Y - _H), False),
]
# G-9: the AGND/DGND gap, from the Intan island's band to the booth edge
SPLIT_STRIP = (SPLIT_X - SPLIT_GAP_MM / 2, INTAN_LINE_Y + _H, SPLIT_X + SPLIT_GAP_MM / 2, BOARD_H)
# S-1 as amended 2026-12-12 (ruling 122): L1 signal, L2 the ground planes, L3 and L4 signal,
# L5 the power planes, L6 signal. The names are in physical order; every other module takes
# a layer's role from here.
COPPER_LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu")
INNER_LAYERS = COPPER_LAYERS[1:-1]
GROUND_LAYER = "In1.Cu"           # L2, S-6
SIGNAL_INNER = ("In2.Cu", "In3.Cu")     # L3 and L4, which face each other (N-17)
POWER_LAYER = "In4.Cu"            # L5, S-7

# ---------------------------------------------------------------------------
# Domains. constraints.md §2, the table "Their nets, as the netlist has them".
# ---------------------------------------------------------------------------
SEEDS: dict[str, tuple[str, ...]] = {
    "AGND": ("AGND", "+12V", "-12V"),
    "DGND": ("DGND", "+5V", "+3V3"),
    "NI": ("NI_GND", "NI_5V"),
    "INTAN": (
        "INTAN_GND", "ISO_P12", "ISO_N12", "ISO_5V",
        "ISO_P15_RAW", "ISO_N15_RAW", "ISO_P15_FILT", "ISO_N15_FILT",
    ),
}
SEED_DOMAIN = {net: dom for dom, nets in SEEDS.items() for net in nets}


def _opto(isolated: str) -> dict[str, str]:
    """B-10: pins 1 to 8 on the DGND side, pins 9 to 16 on the isolated side."""
    return {str(p): ("DGND" if p <= 8 else isolated) for p in range(1, 17)}


# The pins of the two converter families whose datasheets give them separate analog and digital
# grounds, by the datasheets' own sides (Task 4, ruling 159 (q)).
DAC81404_DIGITAL = (9, 10, 11, 12, 13, 14, 15, 16, 30, 31, 32)   # TI SLASEH2A p.3-4
PCM1808_ANALOG = (1, 2, 3, 13, 14)                                # TI SLES177B p.3


def _dac81404() -> dict[str, str]:
    """The side of x = 232 each DAC81404 pin stands on (ruling 179 (b)). TI SLASEH2A p.3-4 makes
    pins 9-16 (SDO, SCLK, SDIN, SYNC, LDAC, GND, IOVDD, CLR), 30 DVDD, 31 FAULT and 32 RST the
    digital side, but on the RHB package 30 to 32 stand on the top edge between pin 1 and
    pin 29, both analog, with the analog thermal pad (33) between them and the bottom row: no
    line, straight or stepped, puts all eleven on one side. The bottom row (9-16) faces DGND;
    30 to 32 stand on the AGND side and their nets cross at the package (FOREIGN_SEED_PADS,
    EXPECTED_CROSSINGS)."""
    return {str(p): ("DGND" if 9 <= p <= 16 else "AGND") for p in range(1, 34)}


def _pcm1808() -> dict[str, str]:
    """The side of x = 232 each PCM1808 pin stands on (ruling 179 (c)). TI SLES177B p.3: VREF,
    AGND, VCC, VINL, VINR analog (1-3, 13, 14); VDD, DGND and the clock, data and mode pins
    digital (4-12). TSSOP-14 turned 270 degrees puts pins 3 and 12 level with each other across
    the package, so the line between pins 3/12 and 4/11 puts pin 3 (VCC) on AGND (ruling 175
    (c)) and FMT, pin 12, a strap to R298, with it; AADC_FMT crosses at the package."""
    return {str(p): ("AGND" if p in (1, 2, 3, 12, 13, 14) else "DGND") for p in range(1, 15)}


# Every part that sits ACROSS a galvanic barrier, with the side each pin is on.
# B-3, B-4, B-6 (the list), B-10 (the optocouplers), B-12 (the converters), B-13 (C162).
STRADDLERS: dict[str, dict[str, str]] = {
    **{f"U{n}": _opto("NI") for n in range(56, 62)},
    "U62": {"1": "DGND", "2": "DGND", "4": "NI", "6": "NI"},
    "U65": _opto("INTAN"),
    "U63": {"1": "DGND", "2": "DGND", "4": "INTAN", "6": "INTAN"},
    # B-12: pins 1 and 3 primary; pin 2 is no-connect, sits at the secondary end, and is
    # treated as Intan-side.
    "U2": {"1": "DGND", "3": "DGND", "2": "INTAN", "4": "INTAN", "5": "INTAN", "6": "INTAN"},
    "C162": {"1": "DGND", "2": "INTAN"},
    # Rev B three-sided, Task 4 (ruling 159 (q)) and Task 5d (ruling 178 (e)): the converters
    # whose datasheets give them separate analog and digital grounds sit across the AGND/DGND
    # split, pin by pin, in their own run of it, y 130 to 180 (ruling 166 (d)). Not in
    # STRADDLER_LINE: the split has no slot, only G-9's plane gap (ruling 179 (b)).
    **{u: _dac81404() for u in ("U80", "U81", "U116")},
    "U82": _pcm1808(),
}
# The barrier line each straddler is on: ("x" or "y", coordinate). The NI island's six
# optocouplers on its left side x = 145, U62 on its inboard side y = 90; the Intan island's four
# on its left side, which is the split's line x = 232 (floorplan §S.1, ruling 165).
STRADDLER_LINE: dict[str, tuple[str, float]] = {
    **{f"U{n}": ("x", NI_X0) for n in range(56, 62)},
    "U62": ("y", NI_Y1),
    **{r: ("x", INTAN_X0) for r in ("U65", "U63", "C162", "U2")},
}
# Each slotted line is its own cutout (B-2c, B-5: one run per line, never to an edge).
SLOTTED_LINES = sorted(set(STRADDLER_LINE.values()))
# The parts under which the slot has a RULED width, which the check holds it to exactly.
RULED_SLOT_MM: dict[str, tuple[float, str]] = {
    **{f"U{n}": (SLOT_OPTO_MM, "B-11, R6") for n in (56, 57, 58, 59, 60, 61, 65)},
    "C162": (SLOT_C162_MM, "B-14, R5"),
}

# Parts that sit wholly in one region while carrying a pin of another domain, or whose
# nets alone do not decide. reference -> (region, the constraint that says so).
DECLARED_HOME: dict[str, tuple[str, str]] = {
    **{u: ("INTAN", "B-17 rev B (ruling 83): the two Intan-side INA105s are on the Intan "
                "island, with A_PD1_NI_BUF / A_PD2_NI_BUF and AGND reaching pins 3 and 2")
       for u in ("U39", "U41")},
    "U55": ("AGND", "G-12: VSS is AGND although VDD is +3V3"),
    "C120": ("AGND", "G-12: at U54's +3V3 inputs; rulings 175 (e), 200"),
    "C308": ("AGND", "G-12: directly across U55's VDD and VSS; ruling 200"),
    "C9": ("DGND", "P-3: at U2's primary pins, +12V to DGND; ruling 175 (b)"),
    "R118": ("AGND", "K-26: hysteresis network at the comparator pins; ruling 175 (e)"),
    # K-21 for the fiber board (ruling 175 (d)): R223 is U14's source termination, at pin 17
    "R223": ("DGND", "K-21 (ruling 175 (d)): PD1_COMP_PFI's source termination at U14 pin 17"),
    "F4": ("DGND", "[engineering judgment], after P-2 and G-14: the +5V chain is kept "
                   "together on the DGND side of NT1; ruling 175 (e)"),
    "D44": ("DGND", "G-24: the fan pair stays out of the AGND region; ruling 175 (e)"),
    # Ruling 175 (e): the side of each small part that decides a crossing
    "F6": ("DGND", "G-11 (ruling 175 (e)): the +5V_FIB chain's fuse, DGND side of NT1"),
    **{r: ("DGND", "G-11 (ruling 175 (e)): LINK_VALID's source, DGND side; it crosses to the "
                   "hub chain's gates in the corridor")
       for r in ("D51", "D52", "R308")},
    "Q9": ("DGND", "G-11 (ruling 175 (e)): the +5V_FIB switch at F6, DGND side of NT1"),
    **{tp: ("DGND", "ruling 175 (e); K-25, G-11: on a comparator output's DGND end")
       for tp in ("TP20", "TP21")},
    "TP22": ("AGND", "ruling 175 (e); K-25, G-11: on a comparator output, beside the comparator"),
    **{c: ("AGND", "G-11 (ruling 175 (c), (e)): U82's VCC decoupling, at pin 3 on AGND")
       for c in ("C210", "C211")},
    # ruling 179 (b), task 9 fix round 2: each DAC's DVDD 100 nF returns to its pin's own
    # ground, AGND (pin 29, pad 33), beside pins 29/30 on the package's AGND side
    **{c: ("AGND", "G-11 (ruling 179 (b)): a DAC81404's DVDD decoupling, at pins 29/30 on AGND")
       for c in ("C192", "C197", "C269")},
    # B-24 (ruling 178 (c), constraints.md §16): J45 is wholly in the NI island, with pin 62
    # (AI SENSE 2) on AGND and pins 68, 33, 65, 30 (AI16 to AI19; ruling 200) on AGND-domain nets.
    # Not a STRADDLERS entry: every J45 pad lies in the island. Home NI, the AGND pad a foreign seed
    # pad, the four signals declared crossings.
    "J45": ("NI", "B-24 (ruling 178 (c)): the recording NI's Connector 1, AI16 to AI19 NRSE against "
                  "AI SENSE 2 on AGND; its other pins on NI_GND or NI-domain nets"),
    # K-1, K-2 (ruling 176): J59, the camera PC's accelerometer and barcode copies on one body,
    # in the DGND strip; its shell (pin 2) is on AGND, its A_ACC_CAM centre crosses (G-11).
    "J59": ("DGND", "K-2 (ruling 176): the barcode's body in the DGND strip; A_ACC_CAM and the "
                    "AGND shell trace cross in the corridor (G-11)"),
    # G-12: U54, the comparator, is AGND with its VDD on +3V3, as U55
    "U54": ("AGND", "G-12: VSS is AGND although VDD is +3V3 (U54's pins 4, 6, 8)"),
    # with U54 and U55 both declared, nothing derives ACC_TRIG_THR's test point
    "TP18": ("AGND", "K-25, G-12: on ACC_TRIG_THR between U55 and U54, both AGND"),
}
# A seed-net pad that is, by a named constraint, in another domain's region, or a straddler pin
# that stands on the other side from its net's domain.
FOREIGN_SEED_PADS: dict[tuple[str, str], str] = {
    **{(u, "2"): "B-17 rev B (ruling 83)" for u in ("U39", "U41")},
    ("J45", "62"): "B-24 (ruling 178 (c)): AI SENSE 2's AGND sense trace",
    ("U55", "1"): "G-12", ("C120", "1"): "G-12", ("C308", "1"): "G-12",
    ("U2", "3"): "P-3", ("C9", "1"): "P-3",
    ("J59", "2"): "K-2 (ruling 176): the shell on AGND, the body in the DGND strip",
    **{("U54", p): "G-12: U54's +3V3 pins" for p in ("4", "6", "8")},
    # ruling 179 (b), (c): the converters' digital pins that stand on the AGND side
    **{(u, p): "G-11 (ruling 179 (b)): a DAC81404's top-edge digital pin, on the AGND side"
       for u in ("U80", "U81", "U116") for p in ("30", "31", "32")},
    ("U82", "12"): "G-11 (ruling 179 (c)): PCM1808's FMT strap, beside VCC on the AGND side",
    ("U82", "3"): "ruling 175 (c): PCM1808's VCC on +5V_FIB, decoupled to AGND",
    ("C269", "1"): "G-11 (rulings 178 (i), 179 (b)): U116's DVDD on +5V, decoupled to AGND",
}
TIE_ON_SPLIT = "NT1"  # G-1, G-2

# The nets that cross between two domains' regions, and why each may. Ruling 175 (f)'s list,
# the corridor's (G-10, y 74 to 126), and the straddlers' (ruling 179). +12V to U2 and +3V3 to
# U54/U55 cross as well, but they are seed nets, which the derivation never counts as crossing:
# FOREIGN_SEED_PADS holds their pads, and the judge adds them to G-11's list (ruling 179 (a)).
EXPECTED_CROSSINGS: dict[str, str] = {
    "ACC_TRIG": "G-11: comparator output, U54 on AGND, its load on DGND (ruling 175 (f))",
    "I2C_SCL": "G-11: to U55 (ruling 175 (f))", "I2C_SDA": "G-11: to U55 (ruling 175 (f))",
    "PD1_COMP_PFI": "K-21 (ruling 175 (d)): R223 at U14 pin 17 to J2 pin 38, on L6 over AGND",
    # B-17 rev B (ruling 83): U39 and U41 tap the NI buffers' outputs
    "A_PD1_NI_BUF": "B-17 rev B (ruling 83): U32's output to U39 pin 3, across y = 70",
    "A_PD2_NI_BUF": "B-17 rev B (ruling 83): U32's output to U41 pin 3, across y = 70",
    # B-24 (ruling 178 (c)): the trio into the NI island, across x = 213 at y 18 to 20
    "A_LEVER_NI": "B-24 (ruling 178 (c)): R366 to J45 pin 68, across x = 213 at y 18-20",
    "A_BUTTON_NI": "B-24 (ruling 178 (c)): R367 to J45 pin 33, across x = 213 at y 18-20",
    # B-24 as amended by ruling 200 (task 5k): the pulse and the breath, apart from the trio
    "A_PULSE_NI": "B-24 (ruling 200): R410 to J45 pin 65, across x = 213 at y 18-20",
    "A_BREATH_NI": "B-24 (ruling 200): R411 to J45 pin 30, across x = 213 at y 18-20",
    # G-11 as amended 2026-11-20. J1's two ground pins are both AGND (G-15), so J1 is on
    # the AGND side of the star and the digital side's supply crosses beside NT1.
    "P5_RAW": "G-11 as amended: J1 pin 3 to F4, crossing at NT1 (G-15, P-2)",
    "FAN_12V_RAW": "G-11 as amended: F1 to D44, crossing at NT1 (G-24, P-2)",
    "LINK_VALID": "G-11 (ruling 159 (q), (r); 175 (f)): D51/D52/R308 to the hub chain's gates",
    "+5V_FIB": "G-11 (ruling 175 (c), 179 (b)): to U82's VCC and U80's/U81's DVDD, at each "
               "package (PACKAGE_CROSSINGS)",
    "A_ACC_CAM": "G-11, K-2 (ruling 176): J59's accelerometer copy, from the strip to R278",
    # ruling 179 (b), (c): the converters' pins on the AGND side cross at the package, by
    # vias on L6 under its pin 1 edge, outside the corridor (PACKAGE_CROSSINGS)
    "DAC_FAULT": "G-11 (ruling 179 (b)): DAC81404 pin 31, on L6 under each package",
    "DAC_RST_N": "G-11 (ruling 179 (b)): DAC81404 pin 32, on L6 under each package",
    "AADC_FMT": "G-11 (ruling 179 (c)): PCM1808 pin 12 to R298, across the package",
}

# Ruling 179 (b), (c): the nets that cross the split AT a straddling converter, beside or
# under its package, at y 128 to 178, outside G-10's corridor (y 74 to 126). A stated
# exception to G-10's "one corridor": the judge sets these crossings aside when they lie
# within PACKAGE_CROSSING_HALF_MM of a listed package's y, and counts them as the net's
# crossing. +5V is U116's DVDD (ruling 178 (i)); it is a seed net, so it is not in
# EXPECTED_CROSSINGS, and U116's pin 30 is a FOREIGN_SEED_PADS entry.
PACKAGE_CROSSINGS: dict[str, tuple[str, ...]] = {
    "DAC_FAULT": ("U80", "U81", "U116"), "DAC_RST_N": ("U80", "U81", "U116"),
    "+5V_FIB": ("U80", "U81", "U82"), "+5V": ("U116",), "AADC_FMT": ("U82",),
}
# a 5 x 5 VQFN's half (2.5), its escape vias beyond the pin row (about 1.2) and a margin;
# the TSSOP-14 turned 270 degrees is 6.4 mm deep across the line, half 3.2
PACKAGE_CROSSING_HALF_MM = 5.0


def at_package(net: str, y: float, package_y: dict[str, float]) -> bool:
    """Whether a crossing of `net` at y is one of ruling 179 (b), (c)'s package crossings:
    within PACKAGE_CROSSING_HALF_MM of a listed package's centre y (package_y: ref -> y)."""
    return any(abs(y - package_y[u]) <= PACKAGE_CROSSING_HALF_MM
               for u in PACKAGE_CROSSINGS.get(net, ()) if u in package_y)


# K-35 at placement (task 10 fix round 1): an optocoupler's supply pair has its own capacitor,
# on that rail and ground, with both pads within K35_MM of the pins, pad centre to pin centre,
# as judge_layout.py's K-35 measures it. The pairs are K-35's own (the ACSL-6400's 10/9 and
# 15/16) and ruling 136's (the ACSL-6420's 12/9, VDD2 and GND2).
K35_MM = 5.0


def k35_pairs(values: dict[str, str]) -> list[tuple[str, str, str]]:
    """(optocoupler, supply pin, ground pin) for each straddling ACSL-6400 and ACSL-6420."""
    out = []
    for u in sorted(STRADDLERS):
        v = values.get(u, "")
        if v.startswith("ACSL-6400"):
            out += [(u, "10", "9"), (u, "15", "16")]
        elif v.startswith("ACSL-6420"):
            out.append((u, "12", "9"))
    return out


def k35_misses(fps: dict, values: dict[str, str]) -> list[tuple]:
    """The pairs with no capacitor of their own within K35_MM on both pads: (optocoupler,
    supply pin, ground pin, nearest capacitor or None, its rail pad's mm, its ground pad's mm).
    Each capacitor serves one pair, nearest first, as the judge deals them."""
    pairs = []
    for u, v, g in k35_pairs(values):
        pads = {p.num: p for p in fps[u].pads} if u in fps else {}
        if v in pads and g in pads:
            pairs.append((u, v, g, pads[v], pads[g]))
    used, out = set(), []
    for u, v, g, pv, pg in pairs:
        cand = []
        for ref, f in fps.items():
            if not ref.startswith("C") or ref in used or len(f.pads) != 2:
                continue
            by = {q.net: q for q in f.pads}
            if set(by) != {pv.net, pg.net}:
                continue
            dr = math.hypot(by[pv.net].x - pv.x, by[pv.net].y - pv.y)
            dg = math.hypot(by[pg.net].x - pg.x, by[pg.net].y - pg.y)
            cand.append((max(dr, dg), ref, dr, dg))
        cand.sort()
        fits = [c for c in cand if c[0] <= K35_MM]
        if fits:
            used.add(fits[0][1])
        else:
            near = cand[0] if cand else (None, None, math.inf, math.inf)
            out.append((u, v, g, near[1], round(near[2], 2), round(near[3], 2)))
    return out


# Check 11 (task 11, 2026-12-20; ruling 181 (i) amended): room for a straddler pin's escape.
# A straddler's SMD pin may be left only from its outer end, away from its slotted line (B-13,
# routing-brief 4.1; J2 puts the NI outputs' vias on that side too). Ruling 181 (i) anchored
# C131 for K-35, which check 9 held, with its NI_5V pad 0.77 mm beyond U60 pin 14's outer end:
# under N-13 (0.6 mm round EVT_STROBE_NI) that pin had no way out at all. So: for each SMD
# pad of a straddler of a fine-pitch package (STRADDLER_LINE's parts but C162 and U2, two-pad
# and through-hole), on a net, any pad of another part and another net that stands beyond the
# pad's outer end, across the pad's own band widened by the clearance, must leave at least one
# minimum track and its clearance on both sides between itself and that end (0.2 mm plus
# twice the net's clearance, 1.4 mm for an N-13 net and 0.6 mm for any other), or leave a
# track a straight way out past it across the pad's width (escape_room_misses). Scope: the
# straddlers' pins; not every fine-pitch pin on the board (a part that does not straddle may
# be left from any side, and needs a router, not this check, to say whether it can be).
ESCAPE_TRACK_MM = 0.2              # N-8's floor, the narrowest signal track
ESCAPE_CLEAR_MM = 0.2              # the board's clearance
ESCAPE_N13_CLEAR_MM = 0.6          # N-13's, round a panel-side net
ESCAPE_PARTS = tuple(r for r in STRADDLER_LINE if r not in ("C162", "U2"))


def n13_nets(dru_text: str) -> set[str]:
    """The nets N-13's rule names, read from the rules file. Refuses a missing or empty
    rules text, and one with no N-13 rule or no net in it (task 11 fix round 1): check 11
    would otherwise hold every pin to the board's 0.2 mm, N-13's nets included."""
    if not dru_text:
        raise ValueError("check 11 needs the rules file's text (N-13's nets); none was given")
    m = re.search(r'\(rule "N-13 panel-side nets.*?\(condition "(.*?)"\)', dru_text, re.S)
    nets = set(re.findall(r"A\.NetName == '([^']+)'", m.group(1))) if m else set()
    if not nets:
        raise ValueError("the rules file has no N-13 rule naming a net (rule \"N-13 "
                         "panel-side nets\"); check 11 cannot read N-13's clearance")
    return nets


def escape_room_misses(fps: dict, n13: set[str]) -> list[tuple]:
    """(pin, the pads in its way, the least mm from the pin's outer end to them, mm needed)
    for each straddler SMD pin (ESCAPE_PARTS) that no track can leave (check 11). A track
    leaves a pin's outer end straight, its centre anywhere across the pad less half its width,
    and may turn once past every pad nearer than one track and its clearance (`need`); a pad of
    another part and net nearer than that closes the centres within the clearance and half a
    track of it. The pin is a miss when those pads close every centre."""
    out = []
    w = ESCAPE_TRACK_MM
    for ref in ESCAPE_PARTS:
        f = fps.get(ref)
        if f is None:
            continue
        axis, line = STRADDLER_LINE[ref]
        i = 0 if axis == "x" else 1
        for pin in f.pads:
            if pin.kind != "smd" or not pin.net or pin.net.startswith("unconnected-"):
                continue
            c = ESCAPE_N13_CLEAR_MM if pin.net in n13 else ESCAPE_CLEAR_MM
            need = w + 2 * c
            bb = pin.box
            s = 1 if (pin.x, pin.y)[i] > line else -1
            end = bb[i + 2] if s > 0 else bb[i]                # the pin's outer end
            lo, hi = bb[1 - i] + w / 2, bb[3 - i] - w / 2      # the track centre's range
            shut, near = [], []
            for g in fps.values():
                if g.ref == ref:
                    continue
                for q in g.pads:
                    if q.net == pin.net or q.kind == "np_thru_hole" or (
                            g.layer != f.layer and q.kind != "thru_hole"):
                        continue
                    qb = q.box
                    gap = (qb[i] - end) if s > 0 else (end - qb[i + 2])
                    if not -1e-6 <= gap < need - 1e-6:
                        continue
                    a0, a1 = qb[1 - i] - c - w / 2, qb[3 - i] + c + w / 2
                    if a1 <= lo or a0 >= hi:
                        continue
                    shut.append((a0, a1))
                    near.append((gap, f"{g.ref}.{q.num}"))
            x = lo                                     # sweep the centres from lo upward
            for a0, a1 in sorted(shut):
                if a0 > x + 1e-6:
                    break
                x = max(x, a1)
            if shut and x >= hi - 1e-6:
                out.append((f"{ref}.{pin.num}", ", ".join(sorted(n for _g, n in near)),
                            round(min(g for g, _n in near), 3), round(need, 2)))
    return out


# Check 12 (task 11c, USER DECISION 2026-12-21): a filter's own node stays local. A net whose
# every pad is on a two-terminal passive (R, C, L or FB: no IC, no connector) is a filter's
# internal node, the high-impedance one, and its pads stand within LOCAL_NODE_MM of each other
# (the largest distance between two of its pads). Pass 3 had put each Sallen-Key filter's
# feedback capacitor beside whichever IC on the op-amp's output net had the lowest reference
# (owner_of's rule 4), and each filter's input resistor beside the DAC switch that drives it,
# so six SKN nodes ran 42 to 116 mm across the board. The bound is the board's other local
# nets' (16.24 mm at most, A_MIC_SKN, at placement f354a3a8) rounded up [engineering judgment].
# An intended long local node goes in LOCAL_NODE_EXCEPT with its reason; none is.
LOCAL_NODE_MM = 17.0
LOCAL_NODE_EXCEPT: dict[str, str] = {}
_TWO_TERMINAL = re.compile(r"^(R|C|L|FB)\d+$")


def local_node_spans(fps: dict) -> dict[str, float]:
    """{net: span} for every net of two or more pads whose pads are all on two-terminal
    passives (check 12); span is the largest distance between two of its pads, in mm."""
    pads: dict[str, list] = {}
    two = {r for r, f in fps.items() if _TWO_TERMINAL.match(r)
           and len([q for q in f.pads if q.kind != "np_thru_hole"]) == 2}
    other: set[str] = set()
    for r, f in fps.items():
        for q in f.pads:
            if not q.net or q.net.startswith("unconnected-"):
                continue
            (pads.setdefault(q.net, []).append((q.x, q.y)) if r in two else other.add(q.net))
    out = {}
    for net, pts in pads.items():
        if net in other or len(pts) < 2:
            continue
        out[net] = round(max(math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:]), 2)
    return out


def local_node_misses(fps: dict) -> list[tuple]:
    """(net, span, its pads) for each local node over LOCAL_NODE_MM and not excepted."""
    out = []
    for net, span in sorted(local_node_spans(fps).items(), key=lambda kv: -kv[1]):
        if span > LOCAL_NODE_MM + 1e-9 and net not in LOCAL_NODE_EXCEPT:
            on = sorted(f"{r}.{q.num}" for r, f in fps.items() for q in f.pads if q.net == net)
            out.append((net, span, on))
    return out


# Check 13 (task 11c, K-22, USER DECISION 2026-12-21): each audio signal resistor stands beside
# its return partner, so the pair can run side by side from both of them: each pad within
# K22_MM of the partner's like pad (pad n on the same end of both lines). R221 and R275, beside
# each other since ruling 175 (d), are at 3.07 and 3.45 mm; the bound is that, rounded up
# [engineering judgment]. Inside J2's pin field only one track passes between two pins, so the
# pairs are paired up to the field's edge, by their resistors here and by stage 9's routing.
K22_MM = 4.0
K22_PAIRS = {"R286": "R288", "R291": "R293", "R222": "R274", "R221": "R275",
             "R68": "R70", "R74": "R76"}


def k22_misses(fps: dict) -> list[tuple]:
    """(signal, return, pad 1 mm, pad 2 mm) for each K-22 pair with a pad over K22_MM."""
    out = []
    for sig, ret in K22_PAIRS.items():
        if sig not in fps or ret not in fps:
            out.append((sig, ret, None, None))
            continue
        a = {q.num: (q.x, q.y) for q in fps[sig].pads}
        b = {q.num: (q.x, q.y) for q in fps[ret].pads}
        d = [round(math.dist(a[n], b[n]), 2) for n in ("1", "2")]
        if max(d) > K22_MM + 1e-9:
            out.append((sig, ret, *d))
    return out


# Check 14 (task 11c, K-19, USER DECISION 2026-12-21): each buffer's 100 ohm series resistor at
# its op-amp's output pin, not at the connector: the pad on the output's net within K19_MM of
# that pin (the contract's pin type "output"). The board's other 26 K-19 resistors are at 1.87
# to 4.75 mm (R84); the bound is that, rounded up [engineering judgment]. R278, R365 to R368
# had been put beside their connectors (owner_of's rule 3), 36 to 66 mm away.
K19_MM = 5.0
K19_SERIES = tuple([f"R{n}" for n in range(78, 105) if n != 100]
                   + ["R278", "R365", "R366", "R367", "R368"])


def k19_distances(fps: dict, contract: dict) -> dict[str, tuple[str, float]]:
    """{resistor: (driving pin, mm)} for K19_SERIES: its pad on a net an IC's output pin drives,
    to that pin, the nearest one where several drive it."""
    drives = {}
    for net, nodes in contract["nets"].items():
        for nd in nodes:
            if nd[3] == "output" and nd[0].startswith("U"):
                drives.setdefault(net, []).append((nd[0], nd[1]))
    out = {}
    for r in K19_SERIES:
        f = fps.get(r)
        for q in (f.pads if f else ()):
            for u, num in drives.get(q.net, ()):
                o = next((p for p in fps[u].pads if p.num == num), None) if u in fps else None
                if o is None:
                    continue
                mm = round(math.dist((q.x, q.y), (o.x, o.y)), 2)
                if r not in out or mm < out[r][1]:
                    out[r] = (f"{u}.{num}", mm)
    return out


def k19_misses(fps: dict, contract: dict) -> list[tuple]:
    """(resistor, driving pin, mm) over K19_MM, and (resistor, None, None) for one with no
    driving pin found."""
    got = k19_distances(fps, contract)
    out = [(r, None, None) for r in K19_SERIES if r not in got]
    return out + [(r, pin, mm) for r, (pin, mm) in got.items() if mm > K19_MM + 1e-9]


# Check 15 (task 11d, ruling 194): the reward sequencer's timing nodes. A pulse coupled into one
# moves a dose, so each is short (its pads within TIMER_NODE_MM of each other) and stands off
# the button's wires from the panel and the remote, which bring in whatever they pick up (every
# pad TIMER_CLEAR_MM from every pad on them, copper to copper: C295's pads are 7.4 mm long, and
# centre to centre hid 4.5 mm of that). Both bounds are [engineering judgment], a little
# over what the placement holds. C295, LIT2_RC's film capacitor, is 5.7 mm tall and stands clear
# of the IO Board, whose own underside parts nobody has measured there.
TIMER_NODES = ("LIT_RTC", "LIT_CTC", "LIT_RS", "LIT_OSC", "STEP_RTC", "STEP_CTC", "STEP_RS",
               "STEP_OSC", "DARK_RTC", "DARK_CTC", "DARK_RS", "DARK_OSC", "LIT2_RC",
               "BGT_RCEXT", "RWD_EN_TAP", "SEQ_LIT_RC", "SEQ_RUN_DLY")
TIMER_NODE_MM = 8.0
TIMER_WIRES = ("RWD_BTN", "RWD_BTN_COM", "RWD_REM_COM")
TIMER_CLEAR_MM = 5.0
TALL_PARTS = ("C295",)
# The parts soldered by hand after reflow (ruling 193 (j)): an iron comes to a pad from its outer
# edge, the one away from the part's middle, and needs this much clear there.
HAND_SOLDERED = ("C295",)
IRON_MM = 2.0


# Task 5j (ruling 199): BTN_PULSE2, the first pulse's delay at the stop's counter. The shortest tree over its pads leaves
# stage 11 room under its limit (s11_remaining_digital.MAX_TRACK_MM, 100 mm), and it stands off the button's wires as the
# timing nodes do: a pulse coupled into it is a dose counted, so it stops a sequence early, never late.
STOP_NODE, STOP_NODE_MM = "BTN_PULSE2", 60.0


def _tree_mm(pts: list) -> float:
    """The length of the shortest tree that joins the points by straight lines."""
    done, left, total = pts[:1], list(pts[1:]), 0.0
    while left:
        d, q = min((math.dist(a, b), b) for a in done for b in left)
        total += d
        done.append(q)
        left.remove(q)
    return total


def _pad_box(q) -> tuple[float, float, float, float]:
    return (q.x - q.hx, q.y - q.hy, q.x + q.hx, q.y + q.hy)


def _box_gap(a, b) -> float:
    """The distance between two boxes' edges; 0 where they touch or overlap."""
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0.0), max(a[1] - b[3], b[1] - a[3], 0.0))


def iron_faults(fps: dict) -> list[str]:
    """Each HAND_SOLDERED part's pad whose outer edge is under IRON_MM from another part's pad on
    another net or from another part's courtyard."""
    out = []
    for r in HAND_SOLDERED:
        if r not in fps:
            out.append(f"{r}, soldered by hand, is not on the board")
            continue
        f = fps[r]
        for q in f.pads:
            x0, y0, x1, y1 = _pad_box(q)
            if abs(q.x - f.x) > abs(q.y - f.y):
                x0 = x1 = x1 if q.x > f.x else x0
            else:
                y0 = y1 = y1 if q.y > f.y else y0
            edge = (x0, y0, x1, y1)
            near = [(_box_gap(edge, _pad_box(p)), f"{o}.{p.num}") for o, g in fps.items() if o != r
                    for p in g.pads if p.net != q.net]
            near += [(_box_gap(edge, g.crtyd), f"{o}'s courtyard") for o, g in fps.items()
                     if o != r and g.crtyd]
            d, what = min(near)
            if d < IRON_MM - 1e-9:
                out.append(f"{r}.{q.num}, soldered by hand, has {d:.2f} mm for an iron, to {what}, "
                           f"under {IRON_MM} mm")
    return out


def timer_node_faults(fps: dict) -> list[str]:
    """What check 15 finds: a timing net missing, too long, or near a button wire's pad; and a
    TALL_PARTS part under the IO Board."""
    on: dict[str, list] = {}
    for r, f in fps.items():
        for q in f.pads:
            if q.net in TIMER_NODES or q.net == STOP_NODE or q.net in TIMER_WIRES:
                on.setdefault(q.net, []).append((r, q.num, q.x, q.y, _pad_box(q)))
    wires = [p for n in TIMER_WIRES for p in on.get(n, [])]
    out = []
    for net in (*TIMER_NODES, STOP_NODE):
        pads = on.get(net, [])
        if len(pads) < 2:
            out.append(f"{net} has {len(pads)} pads on the board")
            continue
        span = max(math.dist(a[2:4], b[2:4]) for a in pads for b in pads)
        tree = _tree_mm([p[2:4] for p in pads])
        if net == STOP_NODE and tree > STOP_NODE_MM + 1e-9:
            out.append(f"{net}, the stop's clock, needs {tree:.1f} mm of track, over {STOP_NODE_MM} mm")
        if net != STOP_NODE and span > TIMER_NODE_MM + 1e-9:
            out.append(f"{net}, a timing node, spans {span:.2f} mm, over {TIMER_NODE_MM} mm")
        if wires:
            d, a, w = min((_box_gap(a[4], w[4]), a, w) for a in pads for w in wires)
            if d < TIMER_CLEAR_MM - 1e-9:
                out.append(f"{net} at {a[0]}.{a[1]} is {d:.2f} mm from the button wire at "
                           f"{w[0]}.{w[1]}, under {TIMER_CLEAR_MM} mm")
    for r in TALL_PARTS:
        if r in fps and boxes_overlap(fps[r].crtyd, IO_BOARD_OUTLINE):
            out.append(f"{r} is under the IO Board, and too tall for it")
    return out


# Ruling 181 (l): every capacitor an IC (or regulator) owns on one of its supply pins stands
# near it, so a placement change anywhere cannot carry one off unseen. Measured from each
# rail pad of the capacitor (each pad not on a ground) to the owner's supply pin on that pad's
# net, the farther one held to the bound (fix round 3: the nearer pad let a capacitor across
# two supply pins pass on the wrong one, rail_pad_mm). At most 1 uF:
# DECOUPLE_SMALL_MM; a bulk capacitor over 1 uF: DECOUPLE_BULK_MM. The isolated DC-DC
# converters' own capacitors close their switching loop (G-6, P-3), so they are held to
# DECOUPLE_SMALL_MM whatever their value [engineering judgment]. A supply pin is one whose
# contract function is a supply's (SUPPLY_PIN: V+, V-, VCC, VDD, AVDD, AVSS, an output or input
# of a regulator) or whose pin type is power; on an owner that is no IC, also any pin on one of
# SUPPLY_RAILS (ruling 200: an IC's strap or tied input on the rail does not count); a capacitor on a signal pin (a filter,
# a crystal's load) is not bounded here. A capacitor whose place does not matter to its owner
# is held to a bound of its own in DECOUPLE_EXEMPT, with the reason.
#
# Task 11a: check 10 is loud. Every capacitor in decoupler-owners.json ends in one of three
# classes, and one that ends in none fails (decoupler_classes, decoupler_unclassified):
#   (i) measured: each of its pads not on a ground is on a net its owner has a supply pin on,
#       and is measured to that pin (rail_pad_mm); the owner may be any part, a regulator's
#       diode, a filter's inductor or a connector as well as an IC;
#   (ii) signal: each of its pads not on a ground is on a signal net, one that
#       SIGNAL_NET_FAMILIES names (a Sallen-Key or RC filter node, a reference, a regulator's
#       NR / FB / ADJ, a crystal's load, a debounce or timing node);
#   (iii) named: listed in DECOUPLE_EXEMPT, by ref, with its reason.
DECOUPLE_SMALL_MM = 5.0
DECOUPLE_BULK_MM = 10.0
DECOUPLE_LOOP_OWNERS = ("U2", "U62", "U63")
SUPPLY_RAILS = frozenset(SEED_DOMAIN) | {"+3V3_FIB", "+5V_FIB", "+1V1_FIB"}
GROUND_NETS = frozenset({"AGND", "DGND", "NI_GND", "INTAN_GND"})
# What check 10 reads as a ground and as a rail when it measures a capacitor: the fan's return
# is a ground to its filter, and two filtered rails, the fan's and NI's +5V after FB3, are
# rails to the capacitors on them. Not SUPPLY_RAILS itself: the generator's pass 3 reads that.
CAP_GROUND_NETS = GROUND_NETS | {"FAN_RTN"}
MEASURED_RAILS = SUPPLY_RAILS | {"FAN_12V", "NI_5V_FB_FILT"}
# Class (ii): the nets that are signals to a capacitor, by family. A net no family names is no
# signal net, so a capacitor on a supply net no owner pin serves cannot slip through as one.
SIGNAL_NET_FAMILIES: tuple[tuple[str, str], ...] = (
    (r"^A_", "analog chain node: Sallen-Key, RC filter or buffer"),
    (r"^AADC_", "audio ADC input filter, VREF"),
    (r"^DAC\d_REFIO$", "DAC reference"),
    (r"_(NR|NRSS|ADJ|FB|RCEXT|RD)$", "regulator NR / soft-start / ADJ / FB, one-shot RC"),
    (r"^LINK_(RC_\w+|POR)$", "link-valid RC timing"),
    (r"^MCU_X(IN|OSC)$", "crystal load"),
    (r"^RWD_(BTN|EN_N)$", "RC debounce or enable filter"),
    (r"^(LIT|STEP|DARK)_CTC$", "CD4541B timer's oscillator capacitor (rulings 192, 193)"),
    (r"^(LIT|STEP|DARK)_OSC$", "CD4541B timer's oscillator node (rulings 192, 193)"),
    (r"^SEQ_LIT_RC$", "the lit edge's RC delay at U13 (ruling 192)"),
    (r"^LIT2_RC$", "the second lit timer's RC at U126 (ruling 193)"),
    (r"^SEQ_RUN_DLY$", "SEQ_RUN's RC delay at U69 (ruling 193)"),
    (r"^BTN_PULSE2$", "the first pulse's delay at the stop's counter, U130 (ruling 199)"),
    (r"^(RWD_(BTN|REM)_COM|BTN_COM_OR)$", "a button common's debounce RC (ruling 193)"),
)
SUPPLY_PIN = re.compile(r"^(V\+|V-|VCC|\w*VDD\w*|AVSS|[+-]?V(?:OUT|O|IN|I)|OUT|VREG_\w+|VUSB)"
                        r"_\d+$", re.IGNORECASE)
# Capacitors held to a bound of their own, with the reason (ruling 181 (l)). Not a wider limit:
# each is the place's floor plus 0.5 mm, so that the capacitor cannot drift.
#   The ST ports' +5V_FIB 100 nF: the port's VCC (pin 2) is in its pin row 4.31 mm inside the
#   courtyard's inner edge (y 226.8 against 231.11), and its courtyard holds no other part.
#   A top-side 0603 against that edge has its rail pad 5.29 mm from pin 2 at the least (the
#   courtyard gap, then half the part), so 5.0 mm is out of reach; pass 3 puts each 5.45 to
#   5.61 mm off. Bound: 5.29 + 0.5.
_ST_PORT = (5.8, "an ST port's VCC is 4.31 mm inside its courtyard; 5.29 mm is the floor")
#   C138, U63's output 10 uF (fix round 3): both its pads are measured, ISO_5V's against pin 4
#   and ISO_5V_RTN's against pin 6, 5.08 mm apart. Only one row, between U63's courtyard and
#   C142, puts both pads of a capacitor within 5.0 mm of the two pins, and it holds one; C137,
#   the 100 nF, has it. Beside it on end, C138's pads are 7.08 / 6.83 mm off; below U63 they
#   would be 7.21 / 7.01 at the least. Bound: 7.08 + 0.5.
#   (the named class, task 11a: each is still measured when its owner has a pin on its rail)
DECOUPLE_EXEMPT: dict[str, tuple[float, str]] = {
    **{c: _ST_PORT for c in ("C226", "C227", "C228", "C229", "C230", "C231", "C254")},
    "C138": (7.6, "U63's one row within 5 mm of pins 4 and 6 holds C137; 7.08 mm is the floor"),
}
# A capacitor on a rail its IC takes only at tied-off inputs, not at a supply pin: measured to
# those inputs (ruling 200). (capacitor, IC): why. For any other IC the pair does not count.
TIED_INPUTS: dict[tuple[str, str], str] = {
    ("C120", "U54"): "U54's +3V3 pins 4, 6 and 8 are the unused sections' inputs; its supply is +12V",
}
# G-12: U55 must own a capacitor on its supply pin (ruling 200: for a while C120, at U54, was its only one)
NEEDS_OWN_CAPACITOR = ("U55",)
_UNIT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "\u00b5": 1e-6, "\u03bc": 1e-6, "m": 1e-3}


def farads(value: str) -> float | None:
    """A capacitor value's farads ("100nF", "4.7uF/50V", "10u"), or None."""
    m = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([pnu\u00b5\u03bcm])", value)
    return float(m.group(1)) * _UNIT[m.group(2)] if m else None


def supply_pins(contract: dict) -> set[tuple[str, str]]:
    """(part, pin) of every pin whose contract function (SUPPLY_PIN) or pin type is a supply's."""
    return {(u, p) for nodes in contract["nets"].values() for u, p, f, kind, *_ in nodes
            if SUPPLY_PIN.match(f or "") or kind.startswith("power")}


def rail_pad_mm(fps: dict, contract: dict, cap: str, owner: str) -> list[tuple[str, float]]:
    """[(net, mm)] for each of `cap`'s rail pads (each pad not on a ground) that `owner` has a
    supply pin on: the pad's centre to the nearest such pin's centre (ruling 181 (l) as
    corrected in fix round 3). A capacitor across two supply pins (U63's ISO_5V and
    ISO_5V_RTN) has both pads measured, each against its own pin. An IC's pin on a rail that is not
    a supply pin, a strap or a tied-off input, does not count (ruling 200), but for TIED_INPUTS."""
    sup = supply_pins(contract)
    any_pin = not owner.startswith("U") or (cap, owner) in TIED_INPUTS
    out = []
    for q in fps[cap].pads:
        if not q.net or q.net in CAP_GROUND_NETS:
            continue
        pins = [p for p in fps[owner].pads if p.net == q.net
                and ((any_pin and p.net in MEASURED_RAILS) or (owner, p.num) in sup)]
        if pins:
            out.append((q.net, min(math.hypot(q.x - p.x, q.y - p.y) for p in pins)))
    return out


def decoupler_limit(cap: str, owner: str, value: str) -> float | None:
    """The bound ruling 181 (l) holds `cap` to, or None for a value it cannot read."""
    if cap in DECOUPLE_EXEMPT:
        return DECOUPLE_EXEMPT[cap][0]
    f = farads(value or "")
    if f is None:
        return None
    small = f <= 1.0e-6 * (1 + 1e-9) or owner in DECOUPLE_LOOP_OWNERS
    return DECOUPLE_SMALL_MM if small else DECOUPLE_BULK_MM


def signal_family(net: str | None) -> str | None:
    """The SIGNAL_NET_FAMILIES reason `net` is a signal net for, or None."""
    for pattern, why in SIGNAL_NET_FAMILIES:
        if net and re.search(pattern, net):
            return why
    return None


def decoupler_class(fps: dict, contract: dict, cap: str, owner: str,
                    value: str | None = None) -> tuple[str, str]:
    """(class, why) for one capacitor and its owner: "named", "measured", "signal" or
    "unclassified" (task 11a; the three classes are the comment above DECOUPLE_SMALL_MM's)."""
    if cap not in fps or owner not in fps:
        return "unclassified", f"{cap if cap not in fps else owner} is not on the board"
    if len(fps[cap].pads) != 2:
        return "unclassified", f"{cap} has {len(fps[cap].pads)} pads, not 2"
    pads = [q for q in fps[cap].pads if q.net and q.net not in CAP_GROUND_NETS]
    rails = dict(rail_pad_mm(fps, contract, cap, owner))
    if cap in DECOUPLE_EXEMPT:
        # a named capacitor is still measured, against its own bound (decoupler_misses): it
        # needs a rail pad on a net its owner has a supply pin on, or it is in no class
        if rails:
            return "named", DECOUPLE_EXEMPT[cap][1]
        return "unclassified", (f"no class: {cap} is named in DECOUPLE_EXEMPT but has no pad "
                                f"on a net owner {owner} has a supply pin on, so nothing "
                                f"measures its bound")
    if not pads:
        return "unclassified", f"{cap} has no pad off a ground"
    why = []
    for q in pads:
        if q.net in rails:
            why.append(f"{q.net} {rails[q.net]:.2f} mm to {owner}")
        elif signal_family(q.net):
            why.append(f"{q.net}: {signal_family(q.net)}")
        else:
            return "unclassified", (f"no class: its pad on {q.net} is neither measured (owner "
                                    f"{owner} has no supply pin on it) nor on a signal net, "
                                    f"and {cap} is not in DECOUPLE_EXEMPT")
    if rails:
        return "measured", "; ".join(why)
    return "signal", "; ".join(why)


def decoupler_classes(fps: dict, contract: dict,
                      owners: dict[str, str]) -> dict[str, tuple[str, str]]:
    """{capacitor: (class, why)} for every entry of the owner map (task 11a)."""
    return {c: decoupler_class(fps, contract, c, o) for c, o in owners.items()}


def decoupler_unclassified(fps: dict, contract: dict, owners: dict[str, str]) -> list[tuple]:
    """(capacitor, owner, why) for each capacitor of the owner map that is in none of the three
    classes, or is measured and whose value cannot be read for its bound."""
    values = contract["component_values"]
    out = []
    for c, (cls, why) in decoupler_classes(fps, contract, owners).items():
        if cls == "unclassified":
            out.append((c, owners[c], why))
        elif cls == "measured" and decoupler_limit(c, owners[c], values.get(c, "")) is None:
            out.append((c, owners[c], f"no class: its value {values.get(c)!r} cannot be read, "
                                      f"so no bound applies"))
    return out


def decoupler_misses(fps: dict, contract: dict, owners: dict[str, str]) -> list[tuple]:
    """(capacitor, owner, mm, limit mm) for each measured or named capacitor whose farther rail
    pad (rail_pad_mm) stands past its limit (ruling 181 (l)). A capacitor in no class is
    decoupler_unclassified's, not skipped."""
    values = contract["component_values"]
    out = []
    for c, o in owners.items():
        if c not in fps or o not in fps or len(fps[c].pads) != 2:
            continue
        rails = rail_pad_mm(fps, contract, c, o)
        lim = decoupler_limit(c, o, values.get(c, ""))
        if not rails or lim is None:
            continue
        d = max(mm for _n, mm in rails)
        if d > lim:
            out.append((c, o, round(d, 2), lim))
    return out

# ---------------------------------------------------------------------------
# Panel positions: floorplan.md §S.1 and §S.2, panel-elevations.md §S, rulings 163, 164, 169.
# M-2 makes them the panel's: "the panel is drawn from the placed footprints". Recorded in
# hardware/breakout/placement.md §7. ref -> (side, centre along the edge, layer "F" or "B").
# The rack and booth sides run in x, the rack-end and Pi sides in y.
#   BNC: pad 1's position along the edge. MDR68: its contacts' centre. DB37: its shell
#   holes' midpoint. ST (HFBR-1414TZ / -2412TZ): the port's axis, the footprint's y = 0. Versatile
#   Link (AFBR-16xxZ): midway along its pin row, pad 1 + 3.81.
# ---------------------------------------------------------------------------
PANEL_TOL_MM = 0.1  # constraints M-2

PANEL: dict[str, tuple[str, float, str]] = {
    # rack, x increasing (§S.1 RACK_ORDER; ruling 164 (b), (c))
    "J13": ("rack", 13.7, "F"), "J15": ("rack", 31.7, "F"), "J17": ("rack", 49.7, "F"),
    "J5": ("rack", 67.7, "F"), "J3": ("rack", 111.2, "B"), "J45": ("rack", 179.0, "B"),
    "J59": ("rack", 222.5, "F"), "J46": ("rack", 241.4, "F"), "J50": ("rack", 259.4, "F"),
    "J43": ("rack", 277.4, "F"),
    # rack-end, y increasing from the rack corner (§S.1 RACK_END_ORDER)
    "J36": ("rack-end", 36.0, "B"), "J58": ("rack-end", 79.5, "F"),
    "J2": ("rack-end", 123.0, "B"), "J19": ("rack-end", 190.7, "F"),
    # booth, x increasing: ST ports at 16.3 mm, Versatile Link pairs interlocked (ruling 169)
    "U94": ("booth", 10.5, "F"), "U95": ("booth", 26.8, "F"), "U100": ("booth", 43.1, "F"),
    "U96": ("booth", 59.4, "F"), "U97": ("booth", 75.7, "F"), "U101": ("booth", 92.0, "F"),
    "U92": ("booth", 108.3, "F"), "U93": ("booth", 124.6, "F"), "U85": ("booth", 140.9, "F"),
    "U113": ("booth", 157.2, "F"), "U114": ("booth", 173.5, "F"),
    "U109": ("booth", 189.41, "F"), "U110": ("booth", 199.57, "F"),
    "U111": ("booth", 213.73, "F"), "U112": ("booth", 223.89, "F"),
}
# Each side's panel parts in order along it (x for rack and booth, y for rack-end and Pi). The
# rack has two rows (ruling 164 (a)): the top-side parts and the underside MDR68s.
SIDE_ORDERS: dict[str, list[str]] = {
    "rack": ["J13", "J15", "J17", "J5", "J59", "J46", "J50", "J43"],
    "rack-bottom": ["J3", "J45"],
    "rack-end": ["J36", "J58", "J2", "J19"],
    "booth": ["U94", "U95", "U100", "U96", "U97", "U101", "U92", "U93", "U85", "U113", "U114",
              "U109", "U110", "U111", "U112"],
    "pi": [],     # the IO Board's ports, the Pi button and J4's button: panel parts only
}
# What each side's edge crosses, read 0.5 mm inside the edge with the bands dropped
# (floorplan §S.1 SIDE_SEQUENCES, ruling 163 (b)): its grounds in order along the side.
SIDE_SEQUENCES: dict[str, list[str]] = {
    "rack": ["DGND", "NI", "DGND", "INTAN", "AGND"],
    "rack-end": ["AGND"],
    "booth": ["DGND", "AGND"],
    "pi": ["DGND"],
}
# The booth's Versatile Link housings interlock in pairs, so each pair's courtyards overlap by
# design (ruling 169 (c), F-1); no other two panel parts' courtyards may.
INTERLOCKED_PAIRS: list[tuple[str, str]] = [("U109", "U110"), ("U111", "U112")]
BNC_PITCH_MM = 18.0  # panel-elevations.md §2; M-4 rev B
BNC_GROUND_PITCH_MM = 18.9   # M-4 rev B fiber: between bodies of two grounds on one plate
BNC_GROUPS = [
    ["J13", "J15", "J17", "J5"],
    ["J59", "J46", "J50", "J43"],
    ["J58"],
]
# the pitch from each BNC group's first body to its second (the rest are BNC_PITCH_MM)
BNC_FIRST_PITCH = {"J59": BNC_GROUND_PITCH_MM}
ST_PITCH_MM = 16.3            # M-4 rev B fiber: the HFBR-4411Z nut, 14.66 across corners, + 1.64
VL_PAIR_PITCH_MM = 10.16      # ruling 169: the interlocked Versatile Link housings

# The CM5 IO Board's ports on the Pi side, centres along y (ruling 168 (a)), behind blank panel.
IO_BOARD_PORTS: dict[str, float] = {
    "microSD": 38.75, "USB-C": 52.0, "USB3": 67.0, "Ethernet": 86.0, "HDMI1": 112.0,
    "HDMI0": 137.0,
}
PI_PANEL_PARTS: dict[str, float] = {"Pi power button": 185.0, "J4's panel button": 213.0}
# Task 11d (ruling 194): the Pi panel, in (y, height above the board's top): both buttons' axes
# at PI_BUTTON_HEIGHT_MM, and the dose dial SW2 straight above J4's button.
PI_BUTTON_HEIGHT_MM = 15.0
PI_PANEL_DIAL = (213.0, 42.0)

# J4's board pads, the Pi panel button's three wires (§S.1, ruling 79): the mean of its pads.
J4_PAD_CENTRE = (30.0, 196.0)
# The status-LED windows (ruling 171, §S.1): name -> (side, from, to) along the side. The rack's
# Intan sight hole is a 2.5 mm hole centred at x 250.4.
LED_WINDOWS: dict[str, tuple[str, float, float]] = {
    "rack NI": ("rack", 145.5, 150.5),
    "rack Intan": ("rack", 249.15, 251.65),
    "rack-end AGND": ("rack-end", 229.5, 235.5),
    "pi DGND": ("pi", 164.0, 171.0),
}
# The status LEDs (ruling 171): ref -> (x, y, window), each with its long axis perpendicular
# to its edge, each in its own domain's region.
PANEL_LEDS: dict[str, tuple[float, float, str]] = {
    "D48": (148.0, 2.5, "rack NI"),          # NI_5V, NI
    "D47": (250.4, 2.5, "rack Intan"),       # ISO_5V, INTAN
    "D40": (317.5, 231.0, "rack-end AGND"),  # +12V power good, AGND
    "D41": (317.5, 234.0, "rack-end AGND"),  # -12V power good, AGND
    "D42": (3.0, 166.0, "pi DGND"),          # +5V power good, DGND
    "D43": (3.0, 169.0, "pi DGND"),          # heartbeat, DGND (K-10)
}

# How each connector family is located from its own pads, so the check does not depend on
# where a footprint's origin happens to be.
#   BNC: pad 1 is on the body's centreline, 14.45 mm behind the body's FRONT FACE, the
#        face the panel seats on: 5.56 mm from the face to the ground pins, 6.35 mm more
#        to the first signal row and 2.54 mm to the second (Amphenol 31-6575 rev A, side
#        view). Pad 3 is in the row nearer the panel. The jacks stand 20.7 mm beyond that
#        face; the footprint's F.Fab draws them, to 35.15 mm from pad 1.
#   MDR68: contact 36 is in the tail row nearest the edge, 5.10 mm from the PCB EDGE, which
#        is the drawing's datum (MH 3700-0121-01 rev 3.0, "PCB Layout (B)"); contact 1 is
#        in the row farthest in. Contacts 1 and 34 are the ends of the upper mating row,
#        and with the edge up contact 1 is at the right.
#   DB37: the two shell holes are 63.5 mm apart. Ruling 156 (R38, the user's of 2026-12-13):
#        the near contact row (20-37) is 10.22 mm from the PCB edge, the "EDGE OF PCB" line
#        of Wurth 618037231421's Recommended Hole Pattern, and not the stock footprint's 9.90;
#        the shell holes are 1.42 mm in from it (2.84 between the rows, 1.42 from the far
#        one), 11.64 from the edge, and pin 1's row 1.42 mm farther in.
def toml_numbers(section: str) -> dict[str, float]:
    """`key = number` lines of one [section] of hardware/datasheet-params.toml. Not tomllib:
    this module is imported by judge_layout.py under KiCad's Python 3.9, which has none."""
    out: dict[str, float] = {}
    inside = False
    for line in (Path(__file__).resolve().parent.parent / "datasheet-params.toml").read_text().splitlines():
        head = re.match(r"\s*\[([^\]]+)\]\s*(#.*)?$", line)
        if head:
            inside = head.group(1).strip() == section
            continue
        m = re.match(r"\s*([A-Za-z0-9_]+)\s*=\s*(-?[0-9][0-9.]*)\s*(#.*)?$", line) if inside else None
        if m:
            out[m.group(1)] = float(m.group(2))
    assert out, f"datasheet-params.toml: no [{section}] numbers"
    return out


_WURTH_J19 = toml_numbers("wurth_618037231421")
BNC_PAD1_TO_BODY_FACE_MM = 14.45
MDR_ROW1_TO_EDGE_MM = 5.10
DSUB_SHELL_TO_EDGE_MM = round(_WURTH_J19["edge_of_pcb_to_near_row_mm"]
                              + _WURTH_J19["row_spacing_mm"]
                              - _WURTH_J19["harpoon_to_far_row_mm"], 3)
DSUB_SHELL_TO_ROW1_MM = _WURTH_J19["harpoon_to_far_row_mm"]
# Depth, per family, from the manufacturers' drawings (the user, 2026-11-20: "Per family
# from the sources"; ruling R46: drawings in place of samples). Recorded with their sha256
# in hardware/datasheet-params.toml, [mdr68] and [bnc_dual_isolated].
#
#   MDR68: the drawing dimensions its tail rows from the PCB EDGE, so there is nothing to
#        choose: the footprint's y = 0 goes on the board edge. The flange is then 0.30 mm
#        inside the edge and the nose 4.70 mm beyond it.
#   BNC: the drawing gives no board-edge datum. The body's front face runs down to the
#        seating plane, so the board cannot project past it, and the part is a rear-mount
#        bulkhead part whose panel seats on that face. So the face is put ON the board
#        edge. [engineering judgment], inferred from the drawing rather than stated by it.
#   DB37: where Wurth's hole pattern puts the board edge, flush with the flange's front face
#        (ruling 156); until then where the stock footprint put it, 0.32 mm farther out.
#
# Until 2026-11-20 both the BNC and the MDR68 were placed by guesswork (first with a
# "face" on the edge that was the jack's tip and a mis-read datum, then 3.4 mm beyond it).
BNC_BODY_FACE_BEYOND_EDGE_MM = 0.0
#   ST (HFBR-1414TZ, HFBR-2412TZ): the panel's inner face at pin column A + 8.89 (ruling 159 (n),
#        M-9 rev B fiber), the courtyard's own outboard edge.
#   Versatile Link (AFBR-16xxZ): the pin row + 9.55, the housing pins' 7.70 + the 1.85 mm minimum
#        of AV02-4369EN p.4 and AN1035 p.12 (ruling 169 (d)).
ST_COLUMN_A_TO_EDGE_MM = 8.89
VL_PIN_ROW_TO_EDGE_MM = 9.55


def along(side: str, x: float, y: float) -> float:
    """A board point's position along a side: x on the rack and booth, y on the rack-end and Pi."""
    return x if SIDES[side][0] == "y" else y


def depth(side: str, x: float, y: float) -> float:
    """How far a board point is in from a side's edge."""
    axis, c, n = SIDES[side]
    return (y - c) * -n[1] if axis == "y" else (x - c) * -n[0]


def handedness(side: str, a, b) -> float:
    """(a - b) along a side's right-hand direction, seen from the board's top with that edge up:
    for the outward normal n, right is (-n_y, n_x). a, b have .x and .y."""
    n = SIDES[side][2]
    return (a.x - b.x) * -n[1] + (a.y - b.y) * n[0]


def side_runs(side: str, regions=None, step: float = 0.1, inset: float = 0.5):
    """What a side's edge crosses (ruling 163 (b)): sampled every `step` mm, `inset` inside the
    edge, samples in a barrier band or the split's gap dropped, runs of one region collapsed.
    [(region, from, to)] along the side."""
    regions = REGIONS if regions is None else regions
    axis, c, n = SIDES[side]
    length = BOARD_W if axis == "y" else BOARD_H
    gaps = [r for _n, r, _t in BANDS] + [SPLIT_STRIP]
    runs: list[list] = []
    k = 0
    while k * step <= length + 1e-9:
        s = min(k * step, length)
        k += 1
        x, y = (s, c - n[1] * inset) if axis == "y" else (c - n[0] * inset, s)
        if any(g[0] < x < g[2] and g[1] < y < g[3] for g in gaps):
            continue
        doms = sorted(d for d, rects in regions.items()
                      if any(r[0] <= x < r[2] and r[1] <= y < r[3] for r in rects)
                      or (x == BOARD_W or y == BOARD_H)
                      and any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in rects))
        # an island over another region is the island (a control widens one over AGND)
        isl = [d for d in doms if d in ("NI", "INTAN")]
        dom = isl[0] if len(isl) == 1 else doms[0] if len(doms) == 1 else "|".join(doms) or "none"
        if runs and runs[-1][0] == dom:
            runs[-1][2] = s
        else:
            runs.append([dom, s, s])
    return [tuple(r) for r in runs]
PANEL_THICKNESS_MM = 3.0   # d3-panel-thickness.md

# The board's own mounting holes (M-16 rev B fiber, ruling 173 (b), floorplan.md §S.1). At each,
# the keep-out's radius clears every courtyard; none has its keep-out in the NI or Intan island
# or under the IO Board; and an M3 washer's edge (3.5 mm) is 2.5 mm or more (B-7) from island
# copper, since the screw and standoff are chassis metal; none is over an underside body. All
# are in DGND but H5, which holds the booth/rack-end corner. Board frame, mm.
MOUNTING_HOLES: dict[str, tuple[float, float]] = {
    "H3": (95.0, 22.0), "H4": (210.0, 108.0), "H5": (296.0, 232.0), "H6": (8.0, 214.0),
    "H7": (120.0, 120.0), "H8": (180.0, 130.0), "H9": (222.0, 182.0), "H10": (150.0, 205.0),
}
MOUNTING_HOLE_DRILL_MM = 3.2   # M3 clearance, unplated and with no net (M-16)
# [engineering judgment]: an M3 washer is 7 mm across; 3.6 mm is its radius plus margin. The
# keep-out (no track, via or pour on any copper layer) is a polygon whose every edge is at
# least this far from the hole's centre.
MOUNTING_KEEPOUT_R_MM = 3.6
KEEPOUT_R_TOL_MM = 0.05   # how far beyond the radius an edge of the polygon may lie
# A reference text's box, for check 6's text clause, from its font size: KiCad 10.0.5's
# stroke font, measured with pcbnew on the committed rev B board (task 13): at 0.8 mm a text
# is 1.462 mm tall, and 1.661 to 1.890 mm wide for two characters, 3.223 to 3.376 for four.
# Width = REF_TEXT_W_PER_CHAR x font width x characters + REF_TEXT_W_PAD_MM, height =
# REF_TEXT_H_PER_SIZE x font height: a box no smaller than any of those.
REF_TEXT_W_PER_CHAR = 0.96
REF_TEXT_W_PAD_MM = 0.4
REF_TEXT_H_PER_SIZE = 1.83
# The CM5 IO Board (ruling 168 (a), X-2 rev B fiber): its port edge on the Pi side, x = 0, the
# HDMI corner at (0, 160); a drawing on Cmts.User, over DGND only.
IO_BOARD_OUTLINE = (0.0, 0.0, 90.0, 160.0)
# its two inboard standoff holes (ruling 168 (b)), each with ruling 81's keep-out now
IO_BOARD_HOLES: dict[str, tuple[float, float]] = {"H1": (77.0, 27.5), "H2": (77.0, 149.0)}
# Ruling 168 (c): the port-edge standoffs' row, (8.0, 27.5) and (8.0, 149.0), kept clear by the
# same keep-out, so the IO Board's own two port-edge holes can take a standoff.
IO_EDGE_POINTS: dict[str, tuple[float, float]] = {"io_edge_1": (8.0, 27.5),
                                                  "io_edge_2": (8.0, 149.0)}
# Every keep-out disc of MOUNTING_KEEPOUT_R_MM: rule-area name -> centre
KEEPOUT_DISCS: dict[str, tuple[float, float]] = {
    **{f"mh_{r}": xy for r, xy in MOUNTING_HOLES.items()},
    **{f"mh_{r}": xy for r, xy in IO_BOARD_HOLES.items()},
    **IO_EDGE_POINTS,
}
POS_TOL_MM = 0.01

# Three fiducials (ruling 82; ruling 173 (c)): Fiducial_1mm_Mask3mm, no net, off the BOM, not
# on one line. FID1 is under the IO Board's outline, where the board is bare at assembly. No
# courtyard comes within FIDUCIAL_CLEAR_MM of a fiducial's centre (ruling 82: 3 mm). FID2 is in
# DGND, FID3 in the AGND corner. FID2 moved 3.2 mm from ruling 173 (c)'s (138.0, 20.0), off
# the LED column beside U61 (ruling 179 (g)).
FIDUCIALS: dict[str, tuple[float, float]] = {
    "FID1": (5.0, 100.0), "FID2": (135.0, 21.0), "FID3": (310.0, 237.0),
}
FIDUCIAL_CLEAR_MM = 3.0

# the IO Board's two standoff holes, the eight mounting holes and the three fiducials
MECHANICAL = set(IO_BOARD_HOLES) | set(MOUNTING_HOLES) | set(FIDUCIALS)

# Repeated, ordered groups (ruling 110; controller ruling R21, the user's decision of
# 2026-12-09). A group is a set of like parts, each serving one pin of the `served` parts by a
# signal net (a net of no domain's seed: not a rail, not a ground). Two parts whose straight
# segments to the pins they serve cross force their nets to cross: stage 11 of task 11c could
# not lay the inputs' clamp ends for that (one to four of 57 walled in every order tried, and
# PathFinder did not converge in 5.5 hours). Ruling 111 (controller ruling R22): order along
# one axis is not enough, since parts of one group may stand at different depths (task 11d's
# diodes, from y 10.75 to 25.75, passed the 1-D check and walled each other), so the check is
# in 2-D: each part's pad on the served net to the served pin's centre. `axis` is the row's
# direction, kept for order_crossings (the generator's dealing order). The parts are declared
# here once; the generator puts them in order (gen_breakout_pcb.order_groups, place_chain).
ORDERED_GROUPS: dict[str, dict] = {
    # J3's inputs: each series resistor's clamped node runs to its input buffer's pin (U5,
    # U6, U7, one row at y 31.1). J3's own pin order is the panel's and the buffers' the
    # schematic's, and the two differ, so the crossings fall on J3's side, inside J3's escape
    # field, where In2.Cu is offered (rulings 113 and 122).
    "clamp series resistors": {"parts": tuple(f"R{n}" for n in range(5, 24)),
                               "served": ("U5", "U6", "U7"), "axis": "x"},
    "clamp diodes": {"parts": tuple(f"D{n}" for n in range(4, 23)),
                     "served": ("U5", "U6", "U7"), "axis": "x"},
    # each input's pulldown (R239-R246 U5's, R247-R254 U6's, R255-R257 U7's; ruling 111)
    "clamp pulldowns": {"parts": tuple(f"R{n}" for n in range(239, 258)),
                        "served": ("U5", "U6", "U7"), "axis": "x"},
    # The LED resistors' column by the NI line (rulings 108 and 109), north to south, each
    # beside its optocoupler's anode.
    "LED column": {"parts": tuple(f"R{n}" for n in range(122, 153, 2))
                   + ("R168", "R166", "R164", "R162", "R156"),
                   "served": ("U56", "U57", "U58", "U59", "U61", "U60"), "axis": "y"},
}

# An input chain (ruling 111, controller ruling R22): each served pin's way through one part of
# each stage in turn, as the parts stand along it. The input clamps': the buffer pin, then its
# pulldown (north of the pin row), its clamp diode (one row between the pulldowns and the
# series resistors), its series resistor (whose other pad is J3's escape). No two inputs'
# chains, as straight segments from pad to pad, may cross.
INPUT_CHAINS: dict[str, dict] = {
    "input clamps": {"served": ("U5", "U6", "U7"),
                     "stages": ("clamp pulldowns", "clamp diodes", "clamp series resistors")},
}


# Event links (ruling 117, controller ruling R26, the user's decision of 2026-12-10 "Fix the
# order, router picks"): each pair's U_a output pin to the optocoupler LED pin it drives, as a
# straight segment. No two may cross. With the '541 channels in event order, U8's north
# outputs (EVT_D7-D4) served U57 and its south outputs (EVT_D3-D0) U56, north of U57, and the
# two halves walled each other between the pair and the LED column (task 11g's corridor
# trial, 10 of 17; 35 crossings here). The channel map is part of the placement order: the
# schematic generator orders the channels (gen_breakout_taskpc_digital.BUF_CHANNEL_ORDER)
# and this holds it. Only these local links are scored; the long straight lines to J7 and
# J45, whose pin orders are fixed, are not (R26).
EVENT_LINKS: dict[str, dict] = {
    "pair outputs to LED pins": {"drivers": ("U8", "U9", "U10", "U11"),
                                 "served": ("U56", "U57", "U58", "U59", "U60", "U61")},
}


def served_pins(part_pads, served_pads) -> list:
    """The pads of `served_pads` [(ref, num, net, x, y)] on a signal net of `part_pads`
    [(num, net, x, y)] (ORDERED_GROUPS): [(ref, num, x, y)]."""
    nets = {n for _num, n, _x, _y in part_pads if n and n not in SEED_DOMAIN}
    return [(r, num, x, y) for r, num, n, x, y in served_pads if n in nets]


def order_crossings(rows) -> list:
    """rows [(part, its origin along the axis, its served pin's centre along the axis)]: every
    two parts in the reverse order of their pins, as (part, part), the first the one nearer
    the axis's start. [] when the order matches. (1-D: the generator's dealing order.)"""
    out = []
    for i, ra in enumerate(rows):
        for rb in rows[i + 1:]:
            (a, pa, qa), (b, pb, qb) = sorted((ra, rb), key=lambda r: r[1])
            if pa < pb - 1e-9 and qa > qb + 1e-9:
                out.append((a, b))
    return sorted(out)


def segments_cross(a, b, c, d, eps: float = 1e-9) -> bool:
    """Do the segments a-b and c-d cross or touch (2-D)? Sharing an end point is no crossing."""
    if {a, b} & {c, d}:
        return False

    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) <= eps else (1 if v > 0 else -1)

    def on(p, q, r):            # r on p-q, given collinear
        return (min(p[0], q[0]) - eps <= r[0] <= max(p[0], q[0]) + eps
                and min(p[1], q[1]) - eps <= r[1] <= max(p[1], q[1]) + eps)
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 != o2 and o3 != o4 and 0 not in (o1, o2, o3, o4):
        return True
    return ((o1 == 0 and on(a, b, c)) or (o2 == 0 and on(a, b, d))
            or (o3 == 0 and on(c, d, a)) or (o4 == 0 and on(c, d, b)))


def polyline_crossings(lines) -> list:
    """lines {key: [points]}: every two keys whose polylines cross, as sorted (key, key)."""
    keys = sorted(lines)
    out = []
    for i, ka in enumerate(keys):
        sa = list(zip(lines[ka], lines[ka][1:]))
        for kb in keys[i + 1:]:
            sb = list(zip(lines[kb], lines[kb][1:]))
            if any(segments_cross(a, b, c, d) for a, b in sa for c, d in sb):
                out.append((ka, kb))
    return out


# ---------------------------------------------------------------------------
# Reading the board file.
# ---------------------------------------------------------------------------
_REF_RE = re.compile(r'^\(property\s+"Reference"\s+"([^"]*)"')
_PADHEAD_RE = re.compile(r'^\(pad\s+"([^"]*)"\s+(\S+)\s+(\S+)')
_SIZE_RE = re.compile(r'\(size\s+(-?[\d.]+)\s+(-?[\d.]+)\)')
_DRILL_RE = re.compile(r'\(drill\s+(?:oval\s+)?(-?[\d.]+)')
_CRTYD_LAYER_RE = re.compile(r'\(layer\s+"[FB]\.CrtYd"\)')
_LOCAL_PT_RE = re.compile(r'\((?:start|end|mid|center|xy)\s+(-?[\d.]+)\s+(-?[\d.]+)\)')
_NET_RE = re.compile(r'\(net\s+(?:\d+\s+)?"((?:[^"\\]|\\.)*)"\)')
_FP_RE = re.compile(r'\(footprint\s+"([^"]*)"')
_XY_RE = re.compile(r'\(xy\s+(-?[\d.]+)\s+(-?[\d.]+)\)')
_START_END_RE = re.compile(
    r'\(start\s+(-?[\d.]+)\s+(-?[\d.]+)\)\s*\(end\s+(-?[\d.]+)\s+(-?[\d.]+)\)'
)


class Pad:
    __slots__ = ("ref", "num", "kind", "x", "y", "hx", "hy", "net", "drill")

    def __init__(self, ref, num, kind, x, y, hx, hy, net, drill=None):
        self.ref, self.num, self.kind = ref, num, kind
        self.x, self.y, self.hx, self.hy, self.net = x, y, hx, hy, net
        self.drill = drill

    @property
    def box(self) -> tuple[float, float, float, float]:
        return (self.x - self.hx, self.y - self.hy, self.x + self.hx, self.y + self.hy)

    def __repr__(self):
        return f"{self.ref}.{self.num or '(unnumbered)'}@({self.x:.3f},{self.y:.3f})"


class Footprint:
    __slots__ = ("ref", "lib_id", "x", "y", "rot", "pads", "attr", "crtyd", "layer")

    def __init__(self, ref, lib_id, x, y, rot, pads, attr, crtyd=None, layer="F.Cu"):
        self.ref, self.lib_id, self.x, self.y, self.rot = ref, lib_id, x, y, rot
        self.pads, self.attr, self.layer = pads, attr, layer
        # the courtyard's bounding box in board coordinates (F.CrtYd and B.CrtYd), or None:
        # a superset of the courtyard, so a distance to it is never more than the true one
        self.crtyd = crtyd


def read_board(text: str) -> dict:
    """Footprints (with pads in board coordinates), Edge.Cuts shapes, rule areas and the
    count of routed items, out of a .kicad_pcb's text. Works on the generator's own output
    and on the file `kicad-cli pcb upgrade` or pcbnew saves from it."""
    top = _split_children(text.strip())
    footprints: list[Footprint] = []
    edges: list[list[tuple[float, float]]] = []
    zones: list[dict] = []
    routed = 0
    for child in top:
        tag = _child_tag(child)
        if tag == "footprint":
            kids = _split_children(child)
            ref = attr = None
            at = None
            layer = "F.Cu"
            for k in kids:
                t = _child_tag(k)
                if t == "layer":
                    layer = re.match(r'\(layer\s+"([^"]+)"', k).group(1)
                elif t == "property" and ref is None:
                    m = _REF_RE.match(k)
                    if m:
                        ref = m.group(1)
                elif t == "at" and at is None:
                    at = _child_at(k)
                elif t == "attr":
                    attr = k[1:-1].split()[1:]
            assert ref is not None and at is not None, child[:80]
            fx, fy_, rot = at
            pads = []
            for k in kids:
                if _child_tag(k) != "pad":
                    continue
                m = _PADHEAD_RE.match(k)
                lx, ly, ang = _child_at(k)
                sm = _SIZE_RE.search(k)
                w, h = float(sm.group(1)), float(sm.group(2))
                # A placed pad's angle is absolute (kicad_pcb.py, constraint 6).
                turned = round(ang) % 180 == 90
                assert round(ang) % 90 == 0, f"{ref} pad {m.group(1)}: angle {ang}"
                hx, hy = (h / 2, w / 2) if turned else (w / 2, h / 2)
                px, py = place_point(fx, fy_, rot, lx, ly)
                nm = _NET_RE.search(k)
                dm = _DRILL_RE.search(k)
                pads.append(Pad(ref, m.group(1), m.group(2), px, py, hx, hy,
                                nm.group(1) if nm else None,
                                float(dm.group(1)) if dm else None))
            cpts = []
            for k in kids:
                if not _child_tag(k).startswith("fp_") or not _CRTYD_LAYER_RE.search(k):
                    continue
                local = [(float(a), float(b)) for a, b in _LOCAL_PT_RE.findall(k)]
                if _child_tag(k) == "fp_circle":
                    (cx, cy), (ex, ey) = local[:2]
                    r = math.hypot(ex - cx, ey - cy)
                    local = [(cx + sx * r, cy + sy * r) for sx in (-1, 1) for sy in (-1, 1)]
                elif _child_tag(k) == "fp_arc":
                    # an arc's bounding box is within that of its whole circle
                    (sx_, sy_), (mx, my), (ex, ey) = local[:3]
                    ax, ay = mx - sx_, my - sy_
                    bx, by = ex - sx_, ey - sy_
                    d = 2 * (ax * by - ay * bx)
                    ux = (by * (ax * ax + ay * ay) - ay * (bx * bx + by * by)) / d + sx_
                    uy = (ax * (bx * bx + by * by) - bx * (ax * ax + ay * ay)) / d + sy_
                    r = math.hypot(sx_ - ux, sy_ - uy)
                    local = [(ux + qx * r, uy + qy * r) for qx in (-1, 1) for qy in (-1, 1)]
                cpts += [place_point(fx, fy_, rot, x, y) for x, y in local]
            crtyd = bbox(cpts) if cpts else None
            footprints.append(Footprint(ref, _FP_RE.match(child).group(1),
                                        fx, fy_, rot % 360, pads, attr or [], crtyd, layer))
        elif tag in ("gr_rect", "gr_poly", "gr_line") and '(layer "Edge.Cuts")' in child:
            if tag == "gr_rect":
                m = _START_END_RE.search(child)
                x0, y0, x1, y1 = (float(g) for g in m.groups())
                edges.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
            elif tag == "gr_poly":
                edges.append([(float(a), float(b)) for a, b in _XY_RE.findall(child)])
            else:
                raise AssertionError("Edge.Cuts drawn as loose lines: not a shape this "
                                     "check can read as a slot")
        elif tag == "zone":
            name = re.search(r'\(name\s+"([^"]*)"\)', child)
            layers = re.search(r'\(layers\s+([^)]*)\)', child)
            keep = re.search(r'\(keepout(.*?)\)\s*\)', child, re.S)
            poly = child[child.find("(polygon"):]
            zones.append({
                "name": name.group(1) if name else "",
                "layers": set(re.findall(r'"([^"]+)"', layers.group(1))) if layers else set(),
                "keepout": dict(re.findall(r'\((\w+)\s+(\w+)\)', keep.group(1))) if keep else None,
                "pts": [(float(a), float(b)) for a, b in _XY_RE.findall(poly)],
            })
        elif tag in ("segment", "via", "arc"):
            routed += 1
    return {"footprints": footprints, "edges": edges, "zones": zones, "routed": routed}


_REF_TEXT_RE = re.compile(r'^\(property\s+"Reference"\s+"([^"]*)"\s*\(at\s+([^)]*)\)')


def reference_texts(text: str) -> dict[str, tuple[float, float, float, float]]:
    """Each footprint's visible silkscreen reference text, as a box in board coordinates
    (REF_TEXT_*: no smaller than KiCad draws it). A reference's `(at ...)` is the text's
    centre relative to the footprint; its angle is the text's own on the board."""
    out = {}
    for child in _split_children(text.strip()):
        if _child_tag(child) != "footprint":
            continue
        at = None
        for k in _split_children(child):
            t = _child_tag(k)
            if t == "at" and at is None:
                at = _child_at(k)
            if t != "property":
                continue
            m = _REF_TEXT_RE.match(k)
            if not m or "(hide yes)" in k or "SilkS" not in k:
                continue
            ref, loc = m.group(1), [float(v) for v in m.group(2).split()]
            sm = _SIZE_RE.search(k)
            h, w = (float(sm.group(1)), float(sm.group(2))) if sm else (1.0, 1.0)
            x, y = place_point(at[0], at[1], at[2], loc[0], loc[1])
            bw = REF_TEXT_W_PER_CHAR * w * len(ref) + REF_TEXT_W_PAD_MM
            bh = REF_TEXT_H_PER_SIZE * h
            if len(loc) > 2 and round(loc[2]) % 180 == 90:
                bw, bh = bh, bw
            out[ref] = (x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2)
    return out


# ---------------------------------------------------------------------------
# Geometry helpers. Every outline this board draws is rectilinear.
# ---------------------------------------------------------------------------
EPS = 1e-6


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def boxes_overlap(a, b, gap: float = 0.0) -> bool:
    return (a[0] < b[2] + gap - EPS and b[0] < a[2] + gap - EPS
            and a[1] < b[3] + gap - EPS and b[1] < a[3] + gap - EPS)


def dist_to_box(x: float, y: float, b) -> float:
    """From a point to the nearest point of a rectangle (0 inside it)."""
    return math.hypot(max(b[0] - x, 0.0, x - b[2]), max(b[1] - y, 0.0, y - b[3]))


def seg_dist(x: float, y: float, a, b) -> float:
    """From a point to the segment a-b."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    L2 = ex * ex + ey * ey
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - a[0]) * ex + (y - a[1]) * ey) / L2))
    return math.hypot(a[0] + t * ex - x, a[1] + t * ey - y)


def box_in_box(inner, outer) -> bool:
    return (inner[0] >= outer[0] - EPS and inner[1] >= outer[1] - EPS
            and inner[2] <= outer[2] + EPS and inner[3] <= outer[3] + EPS)


def point_in_poly(x: float, y: float, pts) -> bool:
    inside = False
    n = len(pts)
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def box_hits_poly(box, pts) -> bool:
    """True if a rectangle and a rectilinear polygon share any area."""
    if not boxes_overlap(box, bbox(pts)):
        return False
    xs = sorted({box[0], box[2], *[p[0] for p in pts if box[0] < p[0] < box[2]]})
    ys = sorted({box[1], box[3], *[p[1] for p in pts if box[1] < p[1] < box[3]]})
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if point_in_poly((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, pts):
                return True
    return False


def span_across(pts, axis: str, line: float, at: float) -> tuple[float, float] | None:
    """Where a rectilinear polygon lies ACROSS a barrier line, at position `at` along it.
    For a line x = c (axis "x") this is the polygon's x-extent on the scan line y = at; for
    a line y = c, its y-extent on x = at. None if the polygon is not there."""
    hits = []
    n = len(pts)
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        if axis == "x":            # scan along x at y = at; crossing edges are vertical
            if abs(x1 - x2) < EPS and min(y1, y2) - EPS < at < max(y1, y2) + EPS:
                hits.append(x1)
        else:
            if abs(y1 - y2) < EPS and min(x1, x2) - EPS < at < max(x1, x2) + EPS:
                hits.append(y1)
    if len(hits) < 2:
        return None
    lo = max((h for h in hits if h <= line + EPS), default=None)
    hi = min((h for h in hits if h >= line - EPS), default=None)
    return (lo, hi) if lo is not None and hi is not None else None


def region_of_point(x: float, y: float) -> set[str]:
    return {d for d, rects in REGIONS.items()
            if any(r[0] - EPS <= x <= r[2] + EPS and r[1] - EPS <= y <= r[3] + EPS
                   for r in rects)}


def box_in_region(box, domain: str) -> bool:
    """A rectangle lies inside a domain's region if every cell of it does. Regions are
    unions of rectangles, so cut the box at the region's own edges and test each piece."""
    rects = REGIONS[domain]
    xs = sorted({box[0], box[2], *[v for r in rects for v in (r[0], r[2]) if box[0] < v < box[2]]})
    ys = sorted({box[1], box[3], *[v for r in rects for v in (r[1], r[3]) if box[1] < v < box[3]]})
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if not any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in rects):
                return False
    return True


# ---------------------------------------------------------------------------
# Domain derivation (see the module docstring).
# ---------------------------------------------------------------------------
def derive_domains(contract: dict) -> dict:
    nets: dict[str, list[list[str]]] = contract["nets"]
    pins: dict[str, dict[str, str]] = {r: {} for r in contract["component_values"]}
    for net, nodes in nets.items():
        for ref, pin, _fn, _ty in nodes:
            pins[ref][pin] = net

    seed_touch = {r: {SEED_DOMAIN[n] for n in p.values() if n in SEED_DOMAIN}
                  for r, p in pins.items()}
    excluded = set(STRADDLERS) | set(DECLARED_HOME) | {TIE_ON_SPLIT}
    home: dict[str, str] = {r: next(iter(s)) for r, s in seed_touch.items()
                            if len(s) == 1 and r not in excluded}
    undeclared_multi = sorted(r for r, s in seed_touch.items()
                              if len(s) > 1 and r not in excluded)
    net_dom: dict[str, set[str]] = {n: set() for n in nets}
    changed = True
    while changed:
        changed = False
        for net, nodes in nets.items():
            if net in SEED_DOMAIN:
                d = {SEED_DOMAIN[net]}
            else:
                d = {home[r] for r, *_ in nodes if r in home}
            if d - net_dom[net]:
                net_dom[net] |= d
                changed = True
        for ref, p in pins.items():
            if ref in home or ref in excluded or seed_touch[ref]:
                continue
            d = set().union(*[net_dom[n] for n in p.values()]) if p else set()
            if len(d) == 1:
                home[ref] = next(iter(d))
                changed = True
    for ref, (dom, _why) in DECLARED_HOME.items():
        home[ref] = dom
    # A declared part lends its region to the nets only it decides (a feedback node
    # between two declared resistors), but never to a seed net.
    for ref in DECLARED_HOME:
        for net in pins[ref].values():
            if net not in SEED_DOMAIN and not net_dom[net]:
                net_dom[net] = {home[ref]}
    undecided = sorted(r for r in pins
                       if r not in home and r not in STRADDLERS and r != TIE_ON_SPLIT)

    # Which nets have pads in two regions, given where every part is to sit.
    crossing: set[str] = set()
    for net, nodes in nets.items():
        if net in SEED_DOMAIN:
            continue
        sides = set()
        for ref, pin, *_ in nodes:
            if ref in STRADDLERS:
                sides.add(STRADDLERS[ref][pin])
            elif ref in home:
                sides.add(home[ref])
        if len(sides) > 1:
            crossing.add(net)
    # A straddler's own nets are not crossings: the part is the crossing, and each of its
    # nets lives on one side. Take those out by asking whether the net has pads on two
    # sides once each straddler pin is counted on its declared side -- which is what the
    # loop above already did, so nothing more to remove.
    return {"pins": pins, "home": home, "net_dom": net_dom, "crossing": crossing,
            "undeclared_multi": undeclared_multi, "undecided": undecided,
            "seed_touch": seed_touch}


# ---------------------------------------------------------------------------
# The checks.
# ---------------------------------------------------------------------------
def run_checks(pcb_text: str, contract: dict,
               pro_text: str | None = None, dru_text: str | None = None,
               owners: dict[str, str] | None = None,
               nets_back: dict[tuple[str, str], str] | None = None) -> tuple[list[str], dict]:
    """(failures, report). An empty failure list is a pass. `owners`: each capacitor's owner
    (check 10); None reads the committed OWNERS_PATH. `dru_text` None: check 11 reads N-13's
    nets from the committed DRU_PATH, and check 7's rules clause is skipped.
    `nets_back`: {(part, pad): net} given to each pad that carries no net, as the judge reads
    a region copy whose pads were stripped (task 11e)."""
    fails: list[str] = []
    report: dict = {}
    board = read_board(pcb_text)
    fps = board["footprints"]
    by_ref: dict[str, Footprint] = {}
    if nets_back:
        for f in fps:
            for p in f.pads:
                p.net = p.net or nets_back.get((f.ref, p.num))

    # -- 1. every reference placed exactly once ---------------------------------
    seen: dict[str, int] = {}
    for f in fps:
        seen[f.ref] = seen.get(f.ref, 0) + 1
        by_ref[f.ref] = f
    wanted = set(contract["component_values"])
    for ref in sorted(wanted - set(seen)):
        fails.append(f"1: {ref} is in the netlist and not on the board")
    for ref in sorted(set(seen) - wanted - MECHANICAL):
        fails.append(f"1: {ref} is on the board and not in the netlist")
    for ref, n in sorted(seen.items()):
        if n != 1:
            fails.append(f"1: {ref} is placed {n} times")
    for ref in sorted(MECHANICAL):
        f = by_ref.get(ref)
        if f is None:
            fails.append(f"1: mechanical hole {ref} is missing")
        elif "board_only" not in f.attr:
            fails.append(f"1: {ref} is not marked board_only")
    for ref, (fx_, fy_) in FIDUCIALS.items():
        f = by_ref.get(ref)
        if f is None:
            continue
        if abs(f.x - fx_) > POS_TOL_MM or abs(f.y - fy_) > POS_TOL_MM:
            fails.append(f"1: fiducial {ref} is at ({f.x:.3f}, {f.y:.3f}), ruling 82's "
                         f"position is ({fx_}, {fy_})")
        if [p.net for p in f.pads] != [None] or "exclude_from_bom" not in f.attr:
            fails.append(f"1: fiducial {ref} is not one pad with no net, off the BOM (R82)")
        for o in fps:
            if o.ref != ref and o.crtyd is not None:
                d = dist_to_box(f.x, f.y, o.crtyd)
                if d < FIDUCIAL_CLEAR_MM:
                    fails.append(f"1: {o.ref}'s courtyard is {d:.3f} mm from fiducial {ref}, "
                                 f"under {FIDUCIAL_CLEAR_MM} (R82)")
    for ref, (hx, hy) in MOUNTING_HOLES.items():
        f = by_ref.get(ref)
        if f is None:
            continue
        if abs(f.x - hx) > POS_TOL_MM or abs(f.y - hy) > POS_TOL_MM:
            fails.append(f"1: mounting hole {ref} is at ({f.x:.3f}, {f.y:.3f}), M-16's "
                         f"position is ({hx}, {hy})")
        holes = [(p.kind, p.net, p.drill) for p in f.pads]
        if holes != [("np_thru_hole", None, MOUNTING_HOLE_DRILL_MM)]:
            fails.append(f"1: mounting hole {ref} is not one unplated "
                         f"{MOUNTING_HOLE_DRILL_MM} mm hole with no net (M-16): {holes}")
    report["placed"] = len(fps)
    report["netlist_refs"] = len(wanted)

    # -- 2. pad nets equal the contract's ----------------------------------------
    dom = derive_domains(contract)
    pins = dom["pins"]
    n_pads = 0
    for f in fps:
        want = pins.get(f.ref, {})
        got: dict[str, set] = {}
        for p in f.pads:
            if p.num:
                got.setdefault(p.num, set()).add(p.net)
        for pin, net in want.items():
            if pin not in got:
                fails.append(f"2: {f.ref} has no pad {pin} (net {net})")
            elif got[pin] != {net}:
                fails.append(f"2: {f.ref} pad {pin} is on {sorted(map(str, got[pin]))}, "
                             f"contract says {net}")
            else:
                n_pads += 1
        for pin, netset in got.items():
            if pin not in want and netset != {None}:
                fails.append(f"2: {f.ref} pad {pin} carries {sorted(map(str, netset))} "
                             f"and the contract gives that pin no net")
    report["pads_with_contract_net"] = n_pads

    # -- 3. panel positions -----------------------------------------------------
    centres: dict[str, float] = {}
    worst = 0.0
    for ref, (side, cx, layer) in PANEL.items():
        f = by_ref.get(ref)
        if f is None:
            continue
        want_layer = "B.Cu" if layer == "B" else "F.Cu"
        if f.layer != want_layer:
            fails.append(f"3: {ref} is on {f.layer}, the panel puts it on {want_layer}")
        pad = {}
        for p in f.pads:
            pad.setdefault(p.num, []).append(p)

        def al(q, s=side):
            return along(s, q.x, q.y)

        def dp(q, s=side):
            return depth(s, q.x, q.y)
        if f.lib_id.endswith("BNC_Dual_RA_Isolated"):
            got = al(pad["1"][0])
            d = dp(pad["1"][0])
            want_depth = BNC_PAD1_TO_BODY_FACE_MM - BNC_BODY_FACE_BEYOND_EDGE_MM
            outward_ok = dp(pad["3"][0]) < d
        elif f.lib_id.endswith("MDR68_Male_RightAngle"):
            got = (al(pad["1"][0]) + al(pad["34"][0])) / 2
            d = dp(pad["36"][0])
            want_depth = MDR_ROW1_TO_EDGE_MM
            outward_ok = dp(pad["1"][0]) > d
            # Handedness (the drawing's PCB Layout (B)): seen from the component side with
            # the connector's edge up, contact 1 is at the right. Seen from the board's top, a
            # part on the underside is mirrored, so there contact 1 is at the left.
            sense = handedness(side, pad["1"][0], pad["34"][0])
            if (sense <= 0) if layer == "F" else (sense >= 0):
                fails.append(f"3: {ref} is mirrored: contact 1 is on the wrong side for a "
                             f"{'top' if layer == 'F' else 'bottom'}-side part")
        elif "DSUB-37" in f.lib_id:
            sh = pad["SH"]
            got = (al(sh[0]) + al(sh[1])) / 2
            d = dp(sh[0])
            want_depth = DSUB_SHELL_TO_EDGE_MM
            outward_ok = dp(pad["1"][0]) > d
        elif "HFBR_ST" in f.lib_id:
            # ruling 159 (n), 169 (d): the axis is the footprint's y = 0, midway between pins 1
            # and 4 of column A; the edge is column A + 8.89, column B nearer the edge
            got = (al(pad["1"][0]) + al(pad["4"][0])) / 2
            d = dp(pad["1"][0])
            want_depth = ST_COLUMN_A_TO_EDGE_MM
            outward_ok = dp(pad["8"][0]) < d
        elif "AFBR-16" in f.lib_id:
            # ruling 169 (d): the axis midway along the pin row (pad 1 + 3.81), the edge the pin
            # row + 9.55, the housing pins nearer the edge; ruling 179 (d): pad 1 toward the
            # rack-end, the wide (interlock-tab) side with it
            got = (al(pad["1"][0]) + al(pad["4"][0])) / 2
            d = dp(pad["1"][0])
            want_depth = VL_PIN_ROW_TO_EDGE_MM
            outward_ok = dp(pad["8"][0]) < d
            if handedness(side, pad["4"][0], pad["1"][0]) <= 0:
                fails.append(f"3: {ref} is turned the wrong way: its pad 1 is not toward the "
                             f"rack-end (ruling 179 (d))")
        else:
            fails.append(f"3: {ref}: no rule for locating a {f.lib_id}")
            continue
        centres[ref] = got
        err = max(abs(got - cx), abs(d - want_depth))
        worst = max(worst, err)
        if abs(got - cx) > PANEL_TOL_MM:
            fails.append(f"3: {ref} is centred at {got:.3f} along the {side} edge, panel "
                         f"position is {cx:.3f}")
        if abs(d - want_depth) > PANEL_TOL_MM:
            fails.append(f"3: {ref} is {d:.3f} mm in from the {side} edge at its "
                         f"locating pads, expected {want_depth:.3f}")
        if not outward_ok:
            fails.append(f"3: {ref} faces inward: its mating face is toward the board")
    report["panel_connectors"] = len(centres)
    report["panel_worst_error_mm"] = worst
    for name, order in SIDE_ORDERS.items():
        have = [r for r in order if r in centres]
        if sorted(have, key=lambda r: centres[r]) != have:
            fails.append(f"3: the {name} side is out of the floorplan's order: "
                         f"{sorted(have, key=lambda r: centres[r])}")
    for group in BNC_GROUPS:
        for k, (a, b) in enumerate(zip(group, group[1:])):
            want = BNC_FIRST_PITCH.get(a, BNC_PITCH_MM) if k == 0 else BNC_PITCH_MM
            if a in centres and b in centres and abs(centres[b] - centres[a] - want) > PANEL_TOL_MM:
                fails.append(f"3: {a} to {b} is {centres[b] - centres[a]:.3f} mm, pitch is {want}")
    # no two panel parts' courtyards overlap on one side of the board, but the interlocked
    # Versatile Link pairs (ruling 169 (c))
    pairs = {frozenset(p) for p in INTERLOCKED_PAIRS}
    panel_fps = [by_ref[r] for r in PANEL if r in by_ref and by_ref[r].crtyd]
    for i, a in enumerate(panel_fps):
        for b in panel_fps[i + 1:]:
            if a.layer == b.layer and boxes_overlap(a.crtyd, b.crtyd) \
                    and frozenset((a.ref, b.ref)) not in pairs:
                fails.append(f"3: {a.ref}'s and {b.ref}'s courtyards overlap")
    # the rack's two rows (ruling 164 (a)), and the rack-end's: an underside part's through-hole pads come up through
    # the top, and a top part's go down through the bottom, so neither may stand in a courtyard of
    # a part on the other side
    for r in (r for r, (_s, _c, lay) in PANEL.items() if lay == "B"):
        f = by_ref.get(r)
        if f is None:
            continue
        for o in fps:
            if o.ref == r or o.layer == f.layer:
                continue
            for x, y in ((f, o), (o, f)):
                if y.crtyd is None:
                    continue
                hit = [p.num or "(unnumbered)" for p in x.pads if p.drill is not None
                       and boxes_overlap(p.box, y.crtyd)]
                if hit:
                    fails.append(f"3: {x.ref}'s through-hole pads {hit[:4]} are in {y.ref}'s "
                                 f"courtyard on the other side (ruling 164 (a))")

    # -- 4. domains ---------------------------------------------------------------
    for ref in dom["undeclared_multi"]:
        fails.append(f"4: {ref} has pins on the rails of {sorted(dom['seed_touch'][ref])} "
                     f"and is neither a declared straddler nor a declared exception")
    for ref in dom["undecided"]:
        fails.append(f"4: {ref}'s domain cannot be derived and is not declared")
    extra = sorted(dom["crossing"] - set(EXPECTED_CROSSINGS))
    gone = sorted(set(EXPECTED_CROSSINGS) - dom["crossing"])
    for net in extra:
        fails.append(f"4: net {net} crosses between two domains and no constraint allows it")
    for net in gone:
        fails.append(f"4: net {net} is declared as a crossing and does not cross")
    report["crossing_nets"] = len(dom["crossing"])

    wrong_side = 0
    counts = {d: 0 for d in REGIONS}
    for f in fps:
        if f.ref in MECHANICAL:
            continue
        if f.ref in STRADDLERS:
            sides = STRADDLERS[f.ref]
            for p in f.pads:
                if not p.num:
                    continue
                side = sides.get(p.num)
                if side is None:
                    fails.append(f"4: straddler {f.ref} has pad {p.num}, which B-10/B-12 "
                                 f"do not place")
                    continue
                if not box_in_region(p.box, side):
                    wrong_side += 1
                    fails.append(f"4: {p} is declared {side}-side and is not in the "
                                 f"{side} region")
                # the declaration against the netlist, wherever the netlist decides
                nd = dom["net_dom"].get(p.net or "", set())
                if p.net in SEED_DOMAIN and (f.ref, p.num) not in FOREIGN_SEED_PADS:
                    nd = {SEED_DOMAIN[p.net]}
                if len(nd) == 1 and nd != {side} and (f.ref, p.num) not in FOREIGN_SEED_PADS:
                    fails.append(f"4: {f.ref} pin {p.num} is declared {side}-side, but its "
                                 f"net {p.net} belongs to {sorted(nd)}")
            continue
        if f.ref == TIE_ON_SPLIT:
            for p in f.pads:
                want = SEED_DOMAIN.get(p.net or "")
                if want is None or not box_in_region(p.box, want):
                    wrong_side += 1
                    fails.append(f"4: {p} of the star tie is on {p.net} and not in that "
                                 f"net's region")
            continue
        home = dom["home"].get(f.ref)
        if home is None:
            continue
        counts[home] += 1
        for p in f.pads:
            if not box_in_region(p.box, home):
                wrong_side += 1
                fails.append(f"4: {p} belongs to {home} and is in "
                             f"{sorted(region_of_point(p.x, p.y)) or 'no region'}")
            if p.net in SEED_DOMAIN and SEED_DOMAIN[p.net] != home \
                    and (f.ref, p.num) not in FOREIGN_SEED_PADS:
                fails.append(f"4: {p} is on {p.net}, a {SEED_DOMAIN[p.net]} net, in the "
                             f"{home} region, and no constraint allows it")
    report["parts_per_region"] = counts
    report["straddlers"] = len(STRADDLERS)
    report["pads_on_wrong_side"] = wrong_side

    # -- 5. slots and bands ---------------------------------------------------------
    edges = board["edges"]
    outline = [e for e in edges if box_in_box((0, 0, BOARD_W, BOARD_H), bbox(e))]
    if len(outline) != 1 or bbox(outline[0]) != (0.0, 0.0, BOARD_W, BOARD_H):
        fails.append(f"5: the board outline is not {BOARD_W} x {BOARD_H} at the origin")
    slots = [e for e in edges if e not in outline]
    report["slots"] = len(slots)
    if len(slots) != len(SLOTTED_LINES):
        fails.append(f"5: {len(slots)} cutouts on Edge.Cuts, expected {len(SLOTTED_LINES)} "
                     f"(one per slotted line)")
    for s in slots:
        b = bbox(s)
        if not (b[0] > EPS and b[1] > EPS and b[2] < BOARD_W - EPS and b[3] < BOARD_H - EPS):
            fails.append(f"5: a slot reaches a board edge (B-5): {b}")
    in_slot = 0
    in_band = 0
    for f in fps:
        for p in f.pads:
            if any(box_hits_poly(p.box, s) for s in slots):
                in_slot += 1
                fails.append(f"5: {p} has copper in a slot")
            if f.ref in STRADDLERS:
                continue
            for name, rect, _tracks in BANDS:
                if boxes_overlap(p.box, rect):
                    in_band += 1
                    fails.append(f"5: {p} has copper in the barrier band {name} (B-7)")
            if boxes_overlap(p.box, SPLIT_STRIP):
                in_band += 1
                fails.append(f"5: {p} has copper in the AGND/DGND gap (G-9)")
    report["pads_in_slots"] = in_slot
    report["pads_in_bands"] = in_band

    margins: dict[str, float] = {}
    for ref, (axis, line) in STRADDLER_LINE.items():
        f = by_ref.get(ref)
        if f is None:
            continue
        numbered = [p for p in f.pads if p.num]
        extent = [(p.y - p.hy, p.y + p.hy) if axis == "x" else (p.x - p.hx, p.x + p.hx)
                  for p in numbered]
        lo, hi = min(a for a, _ in extent), max(b for _, b in extent)
        want, rule = RULED_SLOT_MM.get(ref, (SLOT_MM, "B-3"))
        gap = math.inf
        for at in (lo, (lo + hi) / 2, hi):
            spans = [sp for s in slots if (sp := span_across(s, axis, line, at)) is not None]
            if not spans:
                fails.append(f"5: no slot under {ref} at {at:.2f} along its barrier line")
                break
            a, b = spans[0]
            width = b - a
            if ref in RULED_SLOT_MM:
                if abs(width - want) > 1e-3:
                    fails.append(f"5: the slot under {ref} is {width:.3f} mm, ruled {want} ({rule})")
            elif width < want - 1e-3:
                fails.append(f"5: the slot under {ref} is {width:.3f} mm, under {want} (B-3)")
            if abs((a + b) / 2 - line) > 1e-3:
                fails.append(f"5: the slot under {ref} is not centred on its barrier line")
            for p in numbered:
                lo_p, hi_p = (p.x - p.hx, p.x + p.hx) if axis == "x" else (p.y - p.hy, p.y + p.hy)
                gap = min(gap, a - hi_p if hi_p <= a + EPS else lo_p - b)
        margins[ref] = gap
        if gap <= 0:
            fails.append(f"5: {ref} has a pad on the slot")
    report["straddler_pad_to_slot_mm"] = {r: round(g, 3) for r, g in margins.items()}

    # -- 6. keep-outs ------------------------------------------------------------------
    zones = {z["name"]: z for z in board["zones"]}
    report["rule_areas"] = sorted(zones)
    for name, rect, tracks_ok in BANDS:
        z = zones.get(name)
        if z is None:
            fails.append(f"6: no rule area {name} (B-7, B-9)")
            continue
        if not set(COPPER_LAYERS) <= z["layers"]:
            fails.append(f"6: rule area {name} is not on every copper layer")
        if not box_in_box(rect, bbox(z["pts"])):
            fails.append(f"6: rule area {name} does not cover its band {rect}")
        k = z["keepout"] or {}
        if k.get("copperpour") != "not_allowed" or k.get("vias") != "not_allowed":
            fails.append(f"6: rule area {name} lets a pour or a via in")
        if (k.get("tracks") == "allowed") != tracks_ok:
            fails.append(f"6: rule area {name}: tracks are {k.get('tracks')}, "
                         f"expected {'allowed (B-17)' if tracks_ok else 'not_allowed'}")
    for i, s in enumerate(slots):
        ok = False
        for z in board["zones"]:
            if not z["name"].endswith("slot_keepout") or not set(COPPER_LAYERS) <= z["layers"]:
                continue
            k = z["keepout"] or {}
            if any(k.get(w) != "not_allowed" for w in ("tracks", "vias", "copperpour")):
                continue
            # every point of the slot, grown by the margin, lies inside the keep-out
            m = KEEPOUT_MARGIN_MM - 1e-6
            if all(point_in_poly(x + dx, y + dy, z["pts"])
                   for x, y in s for dx in (-m, m) for dy in (-m, m)):
                ok = True
        if not ok:
            fails.append(f"6: slot {i} has no keep-out reaching {KEEPOUT_MARGIN_MM} mm "
                         f"beyond it on every copper layer (B-8)")
    z = zones.get("agnd_dgnd_gap")
    if z is None or not set(INNER_LAYERS) <= z["layers"] \
            or not box_in_box(SPLIT_STRIP, bbox(z["pts"])):
        fails.append("6: no rule area agnd_dgnd_gap on every inner layer covering the split (G-9)")
    R = MOUNTING_KEEPOUT_R_MM
    # every keep-out disc: the mounting holes', H1's and H2's (ruling 168 (b)) and the IO Board's
    # port-edge row's (ruling 168 (c))
    for name, (hx, hy) in KEEPOUT_DISCS.items():
        ref = name[3:] if name.startswith("mh_") else name
        z = zones.get(name)
        if z is None:
            fails.append(f"6: no rule area {name} for {'mounting hole ' if ref != name else ''}"
                         f"{ref} (M-16, ruling 168)")
        else:
            if not set(COPPER_LAYERS) <= z["layers"]:
                fails.append(f"6: rule area {name} is not on every copper layer")
            k = z["keepout"] or {}
            if any(k.get(w) != "not_allowed" for w in ("tracks", "vias", "copperpour")):
                fails.append(f"6: rule area {name} lets a track, a via or a pour in")
            pts = z["pts"]
            dists = [seg_dist(hx, hy, a, b) for a, b in zip(pts, pts[1:] + pts[:1])]
            near, far = min(dists, default=0.0), max(dists, default=0.0)
            if not point_in_poly(hx, hy, pts) or near < R - 1e-3:
                fails.append(f"6: rule area {name} does not cover the {R} mm disc about "
                             f"{ref} (its outline comes to {near:.3f} mm)")
            if far > R + KEEPOUT_R_TOL_MM:
                fails.append(f"6: rule area {name} reaches {far:.3f} mm from {ref}'s centre, "
                             f"beyond its {R} mm radius (+{KEEPOUT_R_TOL_MM})")
        for f in fps:
            if f.ref == ref or f.crtyd is None:
                continue
            d = dist_to_box(hx, hy, f.crtyd)
            if d < R:
                fails.append(f"6: {f.ref}'s courtyard is {d:.3f} mm from "
                             f"{'mounting hole ' if ref in MOUNTING_HOLES else ''}{ref}'s "
                             f"centre, inside its {R} mm keep-out")
    for ref, (hx, hy) in MOUNTING_HOLES.items():
        disc = (hx - R, hy - R, hx + R, hy + R)
        for dom in ("NI", "INTAN"):
            if any(boxes_overlap(disc, r) for r in REGIONS[dom]):
                fails.append(f"6: mounting hole {ref}'s keep-out is in the {dom} region")
        if boxes_overlap(disc, IO_BOARD_OUTLINE):
            fails.append(f"6: mounting hole {ref}'s keep-out is under the CM5 IO Board")
        # M-16 rev B fiber: none over an underside body
        for f in fps:
            if f.layer == "B.Cu" and f.crtyd and dist_to_box(hx, hy, f.crtyd) < R:
                fails.append(f"6: mounting hole {ref}'s keep-out is over {f.ref}, an underside "
                             f"body (M-16)")
    # no reference text under a hole's washer either, the IO Board's standoffs included
    # (ruling 143): the label pass keeps courtyards out of the disc, not text. Its own loop,
    # after the per-hole one: H1 and H2 are under the IO Board by design, so the region and
    # IO Board clauses above are the board's mounting holes' alone.
    texts = reference_texts(pcb_text)
    for ref, (hx, hy) in {**MOUNTING_HOLES, **IO_BOARD_HOLES, **IO_EDGE_POINTS}.items():
        for tref, box in texts.items():
            d = dist_to_box(hx, hy, box)
            if tref != ref and d < R:
                fails.append(f"6: {tref}'s reference text is {d:.3f} mm from mounting hole "
                             f"{ref}'s centre, inside its {R} mm keep-out")

    # -- 8. repeated, ordered groups and input chains, in 2-D -------------------------------
    report["ordered_groups"] = {}
    stage_pad = {}               # (group, served net) -> the part's pad on it, (ref, x, y)
    for name, g in ORDERED_GROUPS.items():
        served = [(p.ref, p.num, p.net, p.x, p.y) for r in g["served"] if r in by_ref
                  for p in by_ref[r].pads]
        lines = {}
        for ref in g["parts"]:
            f = by_ref.get(ref)
            if f is None:
                continue
            pads = [(p.num, p.net, p.x, p.y) for p in f.pads]
            pins = served_pins(pads, served)
            if len(pins) != 1:
                fails.append(f"8: {name}: {ref} serves {len(pins)} pins of {g['served']} "
                             f"({[f'{r}.{n}' for r, n, _x, _y in pins]}), not one")
                continue
            net = next(n for r, num, n, _x, _y in served if (r, num) == pins[0][:2])
            own = next(p for p in f.pads if p.net == net)
            stage_pad[(name, net)] = (ref, own.x, own.y)
            lines[ref] = [(own.x, own.y), (pins[0][2], pins[0][3])]
        bad = polyline_crossings(lines)
        for a, b in bad:
            fails.append(f"8: {name}: {a} and {b}: their straight segments to the pins they "
                         f"serve cross, so their nets cross")
        report["ordered_groups"][name] = len(bad)
    report["input_chains"] = {}
    for name, ch in INPUT_CHAINS.items():
        lines = {}
        for u in ch["served"]:
            for p in (by_ref[u].pads if u in by_ref else ()):
                if not p.net or p.net in SEED_DOMAIN:
                    continue
                pts = [stage_pad.get((st, p.net)) for st in ch["stages"]]
                if all(pts):
                    lines[p.net] = [(p.x, p.y)] + [(x, y) for _r, x, y in pts]
        bad = polyline_crossings(lines)
        for a, b in bad:
            fails.append(f"8: {name}: the chains of {a} and {b} (pin, then "
                         f"{', '.join(ch['stages'])}) cross")
        report["input_chains"][name] = len(bad)
    report["event_links"] = {}
    for name, ev in EVENT_LINKS.items():
        served = {}
        for r in ev["served"]:
            for p in (by_ref[r].pads if r in by_ref else ()):
                if p.net and p.net not in SEED_DOMAIN:
                    served.setdefault(p.net, []).append(p)
        lines = {}
        for d in ev["drivers"]:
            for p in (by_ref[d].pads if d in by_ref else ()):
                if p.net in served and len(served[p.net]) == 1:
                    q = served[p.net][0]
                    lines[f"{p.net} ({d}.{p.num})"] = [(p.x, p.y), (q.x, q.y)]
        if not lines:
            fails.append(f"8: {name}: no link found ({ev['drivers']} to {ev['served']})")
        bad = polyline_crossings(lines)
        for a, b in bad:
            fails.append(f"8: {name}: {a} and {b}: their straight links cross, so their nets "
                         f"cross (ruling 117)")
        report["event_links"][name] = len(bad)

    # -- 9. K-35: each optocoupler supply pair's capacitor at both its pins ----------------
    for u, v, g, c, dr, dg in k35_misses(by_ref, contract["component_values"]):
        fails.append(f"9: K-35: {u} pins {v}/{g}: no capacitor with both pads within {K35_MM} mm"
                     + (f" (nearest {c}: {dr:.2f} / {dg:.2f} mm)" if c else ""))

    # -- 11. room for each straddler pin's escape (task 11) --------------------------------
    # None reads the committed rules file (DRU_PATH), as `owners` reads OWNERS_PATH
    n13 = n13_nets(dru_text if dru_text is not None else DRU_PATH.read_text())
    for pin, q, gap, need in escape_room_misses(by_ref, n13):
        fails.append(f"11: {pin} has no way out: {q} {gap:.3f} mm beyond its outer end, "
                     f"under the {need} mm of one track and its clearance (B-13, N-13)")

    # -- 12 to 14 (task 11c): filter nodes local, K-22's pairs together, K-19 at the output --
    for net, span, on in local_node_misses(by_ref):
        fails.append(f"12: {net}, a filter's own node ({', '.join(on)}), spans {span:.2f} mm, "
                     f"over {LOCAL_NODE_MM} mm")
    for sig, ret, d1, d2 in k22_misses(by_ref):
        fails.append(f"13: K-22: {sig} is not beside its return {ret} (pads {d1} / {d2} mm, "
                     f"over {K22_MM} mm)")
    for r, pin, mm in k19_misses(by_ref, contract):
        fails.append(f"14: K-19: {r} is {mm} mm from its op-amp's output {pin}, over {K19_MM} mm"
                     if pin else f"14: K-19: {r} has no op-amp output on its nets")

    # -- 15 (task 11d): the reward sequencer's timing nodes, and the tall capacitor --------
    fails += [f"15: {x} (ruling 194)" for x in timer_node_faults(by_ref) + iron_faults(by_ref)]

    # -- 10. ruling 181 (l): every IC-owned capacitor on a rail near its owner -------------
    if owners is None:
        owners = json.loads(OWNERS_PATH.read_text()) if OWNERS_PATH.exists() else None
    if owners is None:
        fails.append(f"10: no capacitor owner map ({OWNERS_PATH.name}); run gen_breakout_pcb.py")
    else:
        for c, o, d, lim in decoupler_misses(by_ref, contract, owners):
            fails.append(f"10: {c} ({contract['component_values'].get(c)}) is {d:.2f} mm from "
                         f"its owner {o}, over {lim} mm (ruling 181 (l))")
        for u in NEEDS_OWN_CAPACITOR:
            if not any(o == u and c in by_ref and rail_pad_mm(by_ref, contract, c, u) for c, o in owners.items()):
                fails.append(f"10: no capacitor on a supply pin of {u} is its own (G-12, ruling 200)")
        for c, o, why in decoupler_unclassified(by_ref, contract, owners):
            fails.append(f"10: {c} ({contract['component_values'].get(c)}), owner {o}: {why}")
        classes = decoupler_classes(by_ref, contract, owners)
        report["decoupler_classes"] = {k: sum(1 for v, _w in classes.values() if v == k)
                                       for k in ("measured", "signal", "named", "unclassified")}
        report["decouplers_bounded"] = len(owners)

    # -- 7. the project's rules -----------------------------------------------------------
    if pro_text is not None:
        try:
            pro = json.loads(pro_text)
            classes = {c["name"] for c in pro["net_settings"]["classes"]}
            patterns = pro["net_settings"]["netclass_patterns"]
        except (KeyError, ValueError, TypeError):
            classes, patterns = set(), []
        if len(classes) < 2:
            fails.append("7: breakout.kicad_pro carries no net classes; re-run "
                         "gen_breakout_pcb.py (gen_breakout.py rewrites the project as a stub)")
        else:
            assigned = [p["pattern"] for p in patterns]
            if len(assigned) != len(set(assigned)):
                fails.append("7: a net is assigned to two net classes")
            unknown = sorted(set(assigned) - set(contract["nets"]))
            if unknown:
                fails.append(f"7: net classes name nets the contract does not have: {unknown[:5]}")
        report["net_classes"] = sorted(classes)
    if dru_text is not None and "(rule" not in dru_text:
        fails.append("7: breakout.kicad_dru has no rules")

    report["routed_items"] = board["routed"]
    return fails, report


def ignored_rules(pro) -> list[str]:
    """The checks a project file switches off: every DRC (board.design_settings) and ERC
    (erc) rule severity set to "ignore", as "drc:<rule>" or "erc:<rule>". kicad-cli reads the
    project beside the board or schematic, so one such entry silences that check in every
    report without a word (ruling 142). KiCad's own defaults, which the project file does
    not set, are not counted: kicad-cli lists them under "Ignored checks" in each report.

    Not part of run_checks: a board saved by pcbnew rewrites the project with all of KiCad's
    severities, its five default "ignore"s among them, and the generator and the driver must
    still reach their own refusals on such a copy. The committed project is tested instead
    (tests/hardware/test_breakout_placement.py)."""
    if not isinstance(pro, dict):
        return []
    board = pro.get("board") if isinstance(pro.get("board"), dict) else {}
    ds = board.get("design_settings") if isinstance(board.get("design_settings"), dict) else {}
    erc = pro.get("erc") if isinstance(pro.get("erc"), dict) else {}
    out = []
    for where, sev in (("drc", ds.get("rule_severities")), ("erc", erc.get("rule_severities"))):
        if isinstance(sev, dict):
            out += [f"{where}:{rule}" for rule, v in sev.items() if v == "ignore"]
    return sorted(out)


def ignored_dru_rules(text: str | None) -> list[str]:
    """The custom rules a .kicad_dru switches off: the name of every `(rule ...)` that sets
    `(severity ignore)`. A rules file can silence a check as a project file can (ruling 142's
    lesson, carried to the rules file by task 13, ruling 143): kicad-cli reads the
    .kicad_dru beside the board, and an ignored custom rule reports nothing."""
    body = "\n".join(ln for ln in (text or "").splitlines() if not ln.lstrip().startswith("#"))
    out = []
    for child in _split_children(f"(dru\n{body}\n)"):
        if _child_tag(child) != "rule":
            continue
        if re.search(r"\(severity\s+ignore\s*\)", child):
            m = re.match(r'\(rule\s+(?:"([^"]*)"|([^\s)]+))', child)
            out.append((m.group(1) or m.group(2)) if m else child[:40])
    return sorted(out)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    pcb = Path(argv[0]) if argv else PCB_PATH
    contract_path = Path(argv[1]) if len(argv) > 1 else CONTRACT_PATH
    if not pcb.exists():
        print(f"error: {pcb} does not exist; run hardware/gen/gen_breakout_pcb.py")
        return 1
    pro = pcb.with_suffix(".kicad_pro")
    dru = pcb.with_suffix(".kicad_dru")
    fails, report = run_checks(
        pcb.read_text(), json.loads(contract_path.read_text()),
        pro.read_text() if pro.exists() else None,
        dru.read_text() if dru.exists() else None,
    )
    print(f"{pcb.name}: {report.get('placed')} footprints placed, "
          f"{report.get('netlist_refs')} netlist references, "
          f"{report.get('pads_with_contract_net')} pads on their contract net")
    print(f"  panel connectors: {report.get('panel_connectors')}, worst error "
          f"{report.get('panel_worst_error_mm', 0):.4f} mm (tolerance {PANEL_TOL_MM})")
    print(f"  parts per region: {report.get('parts_per_region')}; "
          f"{report.get('straddlers')} straddlers; "
          f"pads on the wrong side: {report.get('pads_on_wrong_side')}")
    print(f"  nets crossing between domains: {report.get('crossing_nets')} "
          f"(declared: {len(EXPECTED_CROSSINGS)})")
    print(f"  slots: {report.get('slots')}; pads in a slot: {report.get('pads_in_slots')}; "
          f"pads in a band or the split gap: {report.get('pads_in_bands')}")
    print(f"  pad-to-slot margin per straddler (mm): {report.get('straddler_pad_to_slot_mm')}")
    print(f"  rule areas: {report.get('rule_areas')}")
    print(f"  net classes: {report.get('net_classes')}")
    print(f"  ordered groups, crossings: {report.get('ordered_groups')}")
    print(f"  input chains, crossings: {report.get('input_chains')}")
    print(f"  event links, crossings: {report.get('event_links')}")
    print(f"  routed items (tracks, vias): {report.get('routed_items')}")
    if fails:
        print(f"FAIL: {len(fails)} problem(s)")
        for f in fails[:200]:
            print("  " + f)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
