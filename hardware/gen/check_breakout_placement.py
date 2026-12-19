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
3. Each panel connector sits at its panel position (PANEL below) within PANEL_TOL_MM, faces
   outward, and the connectors of each face are in the floorplan's order (floorplan.md §R.1).
4. No part is in the wrong domain region. This is the check that matters most: a part on
   the wrong side of a barrier defeats the barrier with a clean netlist and a clean DRC.
5. No copper is in any slot or in any barrier's copper-free band, and the slots themselves
   are where the constraints put them, at the widths they rule.
6. The keep-outs that guard the barriers exist as rule areas on every copper layer, and
   so does each mounting hole's, `mh_<ref>`, a circle of MOUNTING_KEEPOUT_R_MM that no
   courtyard enters, outside the NI and Intan islands and the IO Board's outline. No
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

Coordinates. The board file's frame is KiCad's: x to the right, y DOWN, y = 0 on the back
edge and y = BOARD_H on the front. floorplan.md §R (rev B, 2026-12-07) writes its table in
this frame; its "front Y" (and §1 to §7's Y, rev A's) is measured from the front edge, so
board y = BOARD_H - front Y, and pcbnew shows the board from above with the back at the top,
nothing mirrored. Every number below is in the BOARD frame; `fy()` converts a front-Y figure.

Rev B (task 6 of docs/superpowers/plans/2026-12-07-breakout-rev-b.md). The geometry below is
floorplan.md §R.1's table, with the rulings it cites (73 to 87 of
docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md, "Rn") and the rules
constraints.md §12 re-derives. Rev A's handedness is kept: DGND at x = 0, AGND at the right,
the CM5 IO Board at the back-left, so the regions keep their shape.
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
DRU_PATH = REPO / "hardware" / "breakout" / "breakout.kicad_dru"

BOARD_W, BOARD_H = 425.0, 180.0  # floorplan.md §R.1, §R.2, §R.3; S-2 rev B; R73


def fy(front_y: float) -> float:
    """A front Y (0 at the front edge) as a board-file y (0 at the back edge)."""
    return BOARD_H - front_y


FRONT_Y, BACK_Y = fy(0.0), fy(BOARD_H)  # BOARD_H and 0 in the board frame

# ---------------------------------------------------------------------------
# The floorplan, as geometry. floorplan.md §R.1 (the table) and §R.4 (barriers, islands and
# the split). Rectangles are (x0, y0, x1, y1) in the board frame.
# ---------------------------------------------------------------------------
NI_X = 75.0           # the NI island's right-hand side, and its slotted side line (R76)
NI_BACK_Y = 94.0      # the NI island's back, front Y 86, and U62's slotted back line (R76)
INTAN_X0, INTAN_X1 = 113.0, 192.0   # the Intan island's sides (R77)
INTAN_LINE_Y = 120.0  # the Intan island's back, front Y 60, one straight line with the T on it
SPLIT_X = 172.0       # the AGND/DGND split, from the back edge to the T (B-1, R74)
# G-10's crossing corridor on the split (R75): every G-11 net crosses at y 16 to 70, beside
# the star at the back edge. The judge holds the copper to it (task 7); here it is the one
# definition.
CORRIDOR_Y = (16.0, 70.0)

REGIONS: dict[str, list[tuple[float, float, float, float]]] = {
    "NI": [(0.0, NI_BACK_Y, NI_X, FRONT_Y)],
    "INTAN": [(INTAN_X0, INTAN_LINE_Y, INTAN_X1, FRONT_Y)],
    "DGND": [
        (0.0, BACK_Y, SPLIT_X, NI_BACK_Y),
        (NI_X, NI_BACK_Y, SPLIT_X, INTAN_LINE_Y),
        (NI_X, INTAN_LINE_Y, INTAN_X0, FRONT_Y),
    ],
    "AGND": [
        (SPLIT_X, BACK_Y, BOARD_W, INTAN_LINE_Y),
        (INTAN_X1, INTAN_LINE_Y, BOARD_W, FRONT_Y),
    ],
}

BAND_MM = 2.5        # B-7: the copper-free band along every barrier line
SLOT_MM = 2.5        # B-3: the slot under each straddler, at least, except the two below
SLOT_OPTO_MM = 2.0   # B-11, ruling R6 (2026-11-20): under the eight SOIC-16 optocouplers
SLOT_C162_MM = 1.5   # B-14, ruling R5 (2026-11-20): under C162 only
KEEPOUT_MARGIN_MM = 1.0  # B-8: the keep-out beyond each cutout
SPLIT_GAP_MM = 1.0   # G-9: the AGND/DGND gap on L2 and L3
_H = BAND_MM / 2

# Each barrier segment: (name, band rectangle, whether tracks may cross it).
# B-17: the AGND-facing part of the Intan line is crossed by the INA105s' 16 traces.
BANDS: list[tuple[str, tuple[float, float, float, float], bool]] = [
    ("ni_band_side", (NI_X - _H, NI_BACK_Y - _H, NI_X + _H, FRONT_Y), False),
    ("ni_band_back", (0.0, NI_BACK_Y - _H, NI_X + _H, NI_BACK_Y + _H), False),
    ("intan_band_dgnd", (INTAN_X0 - _H, INTAN_LINE_Y - _H, SPLIT_X, INTAN_LINE_Y + _H), False),
    ("intan_band_agnd", (SPLIT_X, INTAN_LINE_Y - _H, INTAN_X1 + _H, INTAN_LINE_Y + _H), True),
    ("intan_band_left", (INTAN_X0 - _H, INTAN_LINE_Y - _H, INTAN_X0 + _H, FRONT_Y), False),
    ("intan_band_right", (INTAN_X1 - _H, INTAN_LINE_Y - _H, INTAN_X1 + _H, FRONT_Y), False),
]
SPLIT_STRIP = (SPLIT_X - SPLIT_GAP_MM / 2, BACK_Y, SPLIT_X + SPLIT_GAP_MM / 2, INTAN_LINE_Y - _H)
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


def _dac81404() -> dict[str, str]:
    """TI SLASEH2A p.3-4: pins 9-16 (SDO, SCLK, SDIN, SYNC, LDAC, GND, IOVDD, CLR), 30 DVDD,
    31 FAULT and 32 RST are the digital side; the outputs, sense pins, AVDD, AVSS, REFIO,
    REFGND, AGND and the thermal pad (33) the analog."""
    digital = {9, 10, 11, 12, 13, 14, 15, 16, 30, 31, 32}
    return {str(p): ("DGND" if p in digital else "AGND") for p in range(1, 34)}


def _pcm1808() -> dict[str, str]:
    """TI SLES177B p.3: VREF, AGND, VCC, VINL, VINR analog (1-3, 13, 14); VDD, DGND and the
    clock, data and mode pins digital (4-12)."""
    return {str(p): ("AGND" if p in (1, 2, 3, 13, 14) else "DGND") for p in range(1, 15)}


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
    # Rev B three-sided, Task 4 (ruling 159 (q)): the converters whose datasheets give them
    # separate analog and digital grounds sit across the AGND/DGND split, pin by pin. Task 9
    # places them, gives them their line and decides the crossings their supplies make
    # (+5V_FIB reaches U82's VCC, an analog pin decoupled to AGND, TI SLES177B p.19).
    # Task 5d (ruling 178 (e)): U116, the third DAC81404, in the same slot (floorplan §S, Task 5d).
    **{u: _dac81404() for u in ("U80", "U81", "U116")},
    "U82": _pcm1808(),
}
# The barrier line each straddler is on: ("x" or "y", coordinate). Rev B: U62 is on the NI
# island's back line, not its side (B-2 rev B, ruling 76): the side line holds the six
# optocouplers and has 77.5 mm for the 78.6 U62 would need there too.
STRADDLER_LINE: dict[str, tuple[str, float]] = {
    **{f"U{n}": ("x", NI_X) for n in range(56, 62)},
    "U62": ("y", NI_BACK_Y),
    **{r: ("y", INTAN_LINE_Y) for r in ("U65", "U63", "U2", "C162")},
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
    "C120": ("AGND", "G-12: directly across U55's VDD and VSS"),
    "C9": ("DGND", "P-3: at U2's primary pins, +12V to DGND"),
    # Rev B three-sided, Task 2: R112 and R115 (PD1/PD2 hysteresis) and R120 (the DNP fourth
    # channel's) are removed with their comparator sections.
    "R118": ("AGND", "K-26: hysteresis network at the comparator pins"),
    "R213": ("AGND", "K-26; G-13: U76's passives at U76"),
    "R214": ("AGND", "K-26"),
    "R218": ("AGND", "K-26; G-13"),
    "R219": ("AGND", "K-26"),
    "R223": ("AGND", "K-21: R221 to R223 beside J2"),
    "F4": ("DGND", "[engineering judgment], after P-2 and G-14: the +5V chain is kept "
                   "together on the DGND side of NT1; no row says which side F4 is on"),
    "D44": ("DGND", "G-24: the fan pair stays out of the AGND region"),
    # Ruling 86: the test points on the comparator outputs touch nets that cross the split,
    # so the derivation gives them no home. AGND, beside the comparators, where the nets start.
    **{tp: ("AGND", "ruling 86; K-25, G-11: on a comparator output, beside the comparator")
       for tp in ("TP20", "TP21", "TP22")},  # TP23 left with A_MISC1_COMP
    # Task 5d fix round 1 (ruling 178 (c), constraints.md §16 B-24): J45 is wholly in the NI island,
    # with pin 62 (AI SENSE 2) on AGND and pins 68, 33 (AI16, AI17) on AGND-domain nets. It is not a
    # STRADDLERS entry: a straddler's pads must lie in the region of their side, and every J45 pad
    # lies in the island. Declared as U39/U41 are (B-17): home NI, the AGND pad a foreign seed pad,
    # the two signals declared crossings.
    "J45": ("NI", "B-24 (ruling 178 (c)): the recording NI's Connector 1, AI16/AI17 NRSE against "
                  "AI SENSE 2 on AGND; its other pins on NI_GND or NI-domain nets"),
}
# A seed-net pad that is, by a named constraint, in another domain's region.
FOREIGN_SEED_PADS: dict[tuple[str, str], str] = {
    **{(u, "2"): "B-17 rev B (ruling 83)" for u in ("U39", "U41")},
    ("J45", "62"): "B-24 (ruling 178 (c)): AI SENSE 2's AGND sense trace",
    ("U55", "1"): "G-12", ("C120", "1"): "G-12",
    ("U2", "3"): "P-3", ("C9", "1"): "P-3",
}
TIE_ON_SPLIT = "NT1"  # G-1, G-2

# The nets that cross between two domains' regions, and why each may.
EXPECTED_CROSSINGS: dict[str, str] = {
    **{n: "G-11: comparator output, LM339 on AGND, loads on DGND"
       for n in ("PD1_COMP", "PD2_COMP", "ACC_TRIG", "CAM_FRAME_EYE", "CAM_FRAME_BEH")},
    "I2C_SCL": "G-11: to U55", "I2C_SDA": "G-11: to U55",
    "CAM_FRAME_EYE_CLAMP": "G-11: frame-time input into U76",
    "CAM_FRAME_BEH_CLAMP": "G-11: frame-time input into U76",
    "CAM_FRAME_THR": "G-11",
    "PD1_COMP_PFI_BUF": "G-11 (PD1_COMP_PFI to J2 pin 38); the net that crosses is the "
                        "buffer's output, because R223 is beside J2 (K-21)",
    # B-17 rev B (ruling 83): the mux bank is gone; U39 and U41 tap the NI buffers' outputs.
    "A_PD1_NI_BUF": "B-17 rev B (ruling 83): U32's output to U39 pin 3, across y = 120",
    "A_PD2_NI_BUF": "B-17 rev B (ruling 83): U32's output to U41 pin 3, across y = 120",
    # B-24 (ruling 178 (c), Task 5d fix round 1): the trio into the NI island, with the AGND sense
    # trace to J45 pin 62 between them, across x = 213 at y 18 to 20.
    "A_LEVER_NI": "B-24 (ruling 178 (c)): R366 to J45 pin 68, across x = 213 at y 18-20",
    "A_BUTTON_NI": "B-24 (ruling 178 (c)): R367 to J45 pin 33, across x = 213 at y 18-20",
    # G-11 as amended 2026-11-20. J1's two ground pins are both AGND (G-15), so J1 is on
    # the AGND side of the star and the digital side's supply crosses beside NT1.
    "P5_RAW": "G-11 as amended: J1 pin 3 to F4, crossing at NT1 (G-15, P-2)",
    "FAN_12V_RAW": "G-11 as amended: F1 to D44, crossing at NT1 (G-24, P-2)",
}

# ---------------------------------------------------------------------------
# Panel positions: floorplan.md §R.1 and §R.2 (the order, x increasing in the board frame,
# and each centre), panel-elevations.md §R.2. M-2 makes them the panel's: "the panel is
# drawn from the placed footprints". Recorded in hardware/breakout/placement.md §2.
# ref -> (face, centre X along the edge)
# ---------------------------------------------------------------------------
PANEL_TOL_MM = 0.1  # constraints M-2

PANEL: dict[str, tuple[str, float]] = {
    # front (§R.1; ruling 78, confirmed by the user 2026-12-07: "J45 first")
    "J45": ("front", 34.5), "J5": ("front", 100.0),
    "J46": ("front", 125.0), "J50": ("front", 143.0), "J43": ("front", 161.0),
    "J36": ("front", 238.5),
    # back (§R.1, §R.2; J13 to J3 are rev A's, so the IO Board keeps its place over them)
    "J13": ("back", 9.5), "J15": ("back", 27.5), "J17": ("back", 45.5), "J6": ("back", 63.5),
    "J3": ("back", 107.0), "J57": ("back", 185.0), "J2": ("back", 228.7),
    "J19": ("back", 296.4),
    "J29": ("back", 343.5), "J26": ("back", 361.5), "J24": ("back", 379.5),
    "J22": ("back", 397.5), "J20": ("back", 415.5),
}
# J4 is not in the front's order (ruling 79): the button is on the panel above the row, and
# J4's pads are the wire's, at J4_PAD_CENTRE in DGND, on no edge.
FRONT_ORDER = ["J45", "J5", "J46", "J50", "J43", "J36"]
BACK_ORDER = ["J13", "J15", "J17", "J6", "J3", "J57", "J2", "J19",
              "J29", "J26", "J24", "J22", "J20"]
BNC_PITCH_MM = 18.0  # panel-elevations.md §2; M-4 rev B
BNC_GROUPS = [
    ["J46", "J50", "J43"],
    ["J13", "J15", "J17", "J6"],
    ["J29", "J26", "J24", "J22", "J20"],
]
# Rev A's FAN_STRIP_X (M-6, the front fan strip) is retired with the front fans (ruling 84).

# J4's board pads, the panel button's wire (§R.1, ruling 79): the mean of its four pads.
J4_PAD_CENTRE = (92.0, 146.0)
# The status LEDs under the front panel's two LED windows (ruling 80, §R.1): ref -> (x, y,
# window), and each window's x extent. Each LED in its own domain's region.
LED_WINDOWS = {"L": (69.0, 86.0), "R": (180.0, 202.0)}
FRONT_LEDS: dict[str, tuple[float, float, str]] = {
    "D48": (71.0, 177.0, "L"),    # NI_5V, NI
    "D42": (79.0, 177.0, "L"),    # +5V power good, DGND
    "D43": (82.0, 177.0, "L"),    # heartbeat, DGND (K-10)
    "D47": (188.0, 177.0, "R"),   # ISO_5V, INTAN
    "D40": (196.0, 177.0, "R"),   # +12V power good, AGND
    "D41": (199.0, 177.0, "R"),   # -12V power good, AGND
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
def _toml_numbers(section: str) -> dict[str, float]:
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


_WURTH_J19 = _toml_numbers("wurth_618037231421")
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
PANEL_THICKNESS_MM = 3.0   # d3-panel-thickness.md

# The board's own mounting holes (M-16 rev B, ruling 81, floorplan.md §R.1). Rev A's eight
# (the user's, 2026-11-22) are off rev B's board or on its connectors. At each, the keep-out's
# radius clears every courtyard; none has its keep-out in the NI or Intan island or under
# the IO Board; and an M3 washer's edge (3.5 mm) is 2.5 mm or more (B-7) from island copper,
# since the screw and standoff are chassis metal. Board frame, mm.
MOUNTING_HOLES: dict[str, tuple[float, float]] = {
    "H3": (200.0, 26.0), "H4": (419.0, 26.0), "H5": (419.0, 174.0), "H6": (300.0, 92.0),
    "H7": (285.0, 174.0), "H8": (105.5, 150.0), "H9": (215.0, 92.0), "H10": (84.0, 166.0),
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
IO_BOARD_OUTLINE = (0.0, 0.0, 160.0, 90.0)   # the CM5 IO Board, User.Comments (§R.1, §6.3)
# its two inboard standoff holes (floorplan §6.6, unchanged in §R.1)
IO_BOARD_HOLES: dict[str, tuple[float, float]] = {"H1": (27.5, 77.0), "H2": (149.0, 77.0)}
POS_TOL_MM = 0.01

# Three fiducials (ruling 82, §R.1): Fiducial_1mm_Mask3mm, no net, off the BOM, not on one
# line. FID1 is under the IO Board's outline, where the board is bare at assembly. No
# courtyard comes within FIDUCIAL_CLEAR_MM of a fiducial's centre (ruling 82: 3 mm).
FIDUCIALS: dict[str, tuple[float, float]] = {
    "FID1": (5.0, 80.0), "FID2": (420.0, 100.0), "FID3": (380.0, 176.0),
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
    __slots__ = ("ref", "lib_id", "x", "y", "rot", "pads", "attr", "crtyd")

    def __init__(self, ref, lib_id, x, y, rot, pads, attr, crtyd=None):
        self.ref, self.lib_id, self.x, self.y, self.rot = ref, lib_id, x, y, rot
        self.pads, self.attr = pads, attr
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
            for k in kids:
                t = _child_tag(k)
                if t == "property" and ref is None:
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
                                        fx, fy_, rot % 360, pads, attr or [], crtyd))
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
               pro_text: str | None = None, dru_text: str | None = None) -> tuple[list[str], dict]:
    """(failures, report). An empty failure list is a pass."""
    fails: list[str] = []
    report: dict = {}
    board = read_board(pcb_text)
    fps = board["footprints"]
    by_ref: dict[str, Footprint] = {}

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
    for ref, (face, cx) in PANEL.items():
        f = by_ref.get(ref)
        if f is None:
            continue
        edge = FRONT_Y if face == "front" else BACK_Y
        inward = -1.0 if face == "front" else 1.0   # +y is toward the front edge
        pad = {}
        for p in f.pads:
            pad.setdefault(p.num, []).append(p)
        if f.lib_id.endswith("BNC_Dual_RA_Isolated"):
            got_x = pad["1"][0].x
            depth = (pad["1"][0].y - edge) * inward
            want_depth = BNC_PAD1_TO_BODY_FACE_MM - BNC_BODY_FACE_BEYOND_EDGE_MM
            outward_ok = (pad["3"][0].y - pad["1"][0].y) * inward < 0
        elif f.lib_id.endswith("MDR68_Male_RightAngle"):
            got_x = (pad["1"][0].x + pad["34"][0].x) / 2
            depth = (pad["36"][0].y - edge) * inward
            want_depth = MDR_ROW1_TO_EDGE_MM
            outward_ok = (pad["1"][0].y - pad["36"][0].y) * inward > 0
            # Handedness (the drawing's PCB Layout (B)): seen from the component side with
            # the connector's edge up, contact 1 is at the right. At the back edge that is
            # +x; at the front edge the part is turned half round and it is -x.
            if (pad["1"][0].x - pad["34"][0].x) * inward <= 0:
                fails.append(f"3: {ref} is mirrored: contact 1 is on the wrong side")
        elif "DSUB-37" in f.lib_id:
            sh = pad["SH"]
            got_x = (sh[0].x + sh[1].x) / 2
            depth = (sh[0].y - edge) * inward
            want_depth = DSUB_SHELL_TO_EDGE_MM
            outward_ok = (pad["1"][0].y - sh[0].y) * inward > 0
        else:
            fails.append(f"3: {ref}: no rule for locating a {f.lib_id}")
            continue
        centres[ref] = got_x
        err = max(abs(got_x - cx), abs(depth - want_depth))
        worst = max(worst, err)
        if abs(got_x - cx) > PANEL_TOL_MM:
            fails.append(f"3: {ref} is centred at X = {got_x:.3f}, panel position is {cx:.3f}")
        if abs(depth - want_depth) > PANEL_TOL_MM:
            fails.append(f"3: {ref} is {depth:.3f} mm in from the {face} edge at its "
                         f"locating pads, expected {want_depth:.3f}")
        if not outward_ok:
            fails.append(f"3: {ref} faces inward: its mating face is toward the board")
    report["panel_connectors"] = len(centres)
    report["panel_worst_error_mm"] = worst
    for order, name in ((FRONT_ORDER, "front"), (BACK_ORDER, "back")):
        have = [r for r in order if r in centres]
        if sorted(have, key=lambda r: centres[r]) != have:
            fails.append(f"3: {name} face is out of the floorplan's order: "
                         f"{sorted(have, key=lambda r: centres[r])}")
    for group in BNC_GROUPS:
        for a, b in zip(group, group[1:]):
            if a in centres and b in centres and abs(centres[b] - centres[a] - BNC_PITCH_MM) > PANEL_TOL_MM:
                fails.append(f"3: {a} to {b} is {centres[b] - centres[a]:.3f} mm, "
                             f"pitch is {BNC_PITCH_MM}")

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
        along = [(p.y - p.hy, p.y + p.hy) if axis == "x" else (p.x - p.hx, p.x + p.hx)
                 for p in numbered]
        lo, hi = min(a for a, _ in along), max(b for _, b in along)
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
    for ref, (hx, hy) in MOUNTING_HOLES.items():
        name = f"mh_{ref}"
        disc = (hx - R, hy - R, hx + R, hy + R)
        z = zones.get(name)
        if z is None:
            fails.append(f"6: no rule area {name} for mounting hole {ref} (M-16)")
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
                fails.append(f"6: {f.ref}'s courtyard is {d:.3f} mm from mounting hole "
                             f"{ref}'s centre, inside its {R} mm keep-out")
        for dom in ("NI", "INTAN"):
            if any(boxes_overlap(disc, r) for r in REGIONS[dom]):
                fails.append(f"6: mounting hole {ref}'s keep-out is in the {dom} region")
        if boxes_overlap(disc, IO_BOARD_OUTLINE):
            fails.append(f"6: mounting hole {ref}'s keep-out is under the CM5 IO Board")
    # no reference text under a hole's washer either, the IO Board's standoffs included
    # (ruling 143): the label pass keeps courtyards out of the disc, not text. Its own loop,
    # after the per-hole one: H1 and H2 are under the IO Board by design, so the region and
    # IO Board clauses above are the board's mounting holes' alone.
    texts = reference_texts(pcb_text)
    for ref, (hx, hy) in {**MOUNTING_HOLES, **IO_BOARD_HOLES}.items():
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
