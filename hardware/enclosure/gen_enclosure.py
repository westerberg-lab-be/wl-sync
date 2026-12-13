#!/usr/bin/env python3
"""The rev B breakout's enclosure, drawn from the routed board (rev B plan, task 15).

Run it from anywhere:

    python3 hardware/enclosure/gen_enclosure.py            # writes hardware/enclosure/out/
    python3 hardware/enclosure/gen_enclosure.py --out DIR  # writes DIR instead

It reads the committed board, `hardware/breakout/breakout.kicad_pcb`, with
`check_breakout_placement.read_board` (built on `kicad_pcb.py`'s quote-aware parser), and
`hardware/datasheet-params.toml`. It writes one DXF per face (AutoCAD R12 ASCII, written with
the standard library), one PDF drawing (also the standard library), and the cutout and
hardware lists as CSV. The output is byte-identical from run to run.

**Nothing on the board is retyped.** Every panel connector's cutout is placed from its placed
pads, by the rule check 3 of `check_breakout_placement.py` uses (pad 1 of a BNC; the mean of
contacts 1 and 34 of an MDR68; the mean of a D-sub's two shell holes). Hole sizes come from
the TOML (`[bnc_dual_isolated].panel_hole_dia_mm` and its ruled flat, `[m12_inlet]`,
`[binding_post_ground]`, `[pi_power_button]`, `[mdr68]`, `[ni_shc68_68_epm]`,
`[wurth_618037231421]`, `[cm5_io_board]`). The CM5 IO Board's ports are placed from its two
standoff holes on the board (`H1`, `H2`) and the port chain in `[cm5_io_board]`. The LEDs
under the windows, the standoff holes in the floor and the board's outline and thickness are
read from the board too.

**Three kinds of constant**, kept apart below and printed apart by the README and the PDF:

- *read*: from the board or the TOML at run time;
- *RULED*: panel furniture with no footprint, placed by a ruling of
  `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md` (cited at each);
- *UNSOURCED*: figures no document gives, chiefly the folded-aluminium box's own sheet,
  flanges and fixings, and the CM5 IO Board's port heights. Each is registered with
  `unsourced()`, which records why it has no source; `UNSOURCED` is what the README's open
  items and the PDF's summary print, so that list cannot drift from the code.

**Frames.** The board frame is `check_breakout_placement`'s: x right, y down, y = 0 on the back
edge, `DGND` at x = 0, the board's top surface z = 0. Every face is drawn as seen from
OUTSIDE the box, u to the right and v up, origin at the face's lower-left corner:

- front panel: u = x + (side gap + wall), v up from the box's bottom face;
- back panel: u = (board width + side gap + wall) - x (the back seen from behind is
  mirrored: `J20` is at the left), v as the front;
- lid and floor: seen from above, u = x + (side gap + wall), v = board depth - y (back at
  the top); the floor is drawn from inside, as it is seen when the board is out;
- left wall (x < 0): u = y; right wall: u = board depth - y; v up from the box's bottom.

**The box** (the builder's call, design section 4 item 1; README section 2): a folded
aluminium tray (floor and both side walls, one sheet), two flat machined 3.0 mm panels the
full width and height of the box, and a flat lid on the side walls' top returns. The board
stands on metal M3 standoffs at H3 to H10 and J56 (rulings 81 and 154; G-5); the CM5 IO Board
on nylon standoffs at H1 and H2 (ruling 154) and, at its port edge, on a folded bracket
screwed to the back panel. The box mounts on a flat bracket by four insulated points in the
floor (design section 4 item 3).
"""
from __future__ import annotations

import argparse
import csv
import io
import math
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hardware" / "gen"))
import check_breakout_placement as chk  # noqa: E402

PCB_PATH = REPO / "hardware" / "breakout" / "breakout.kicad_pcb"
TOML_PATH = REPO / "hardware" / "datasheet-params.toml"
OUT_DIR = Path(__file__).resolve().parent / "out"

# ---------------------------------------------------------------------------------------------
# UNSOURCED constants. Each is registered with the reason it has no source.
# ---------------------------------------------------------------------------------------------
UNSOURCED: dict[str, tuple[float | str, str]] = {}


def unsourced(name: str, value, why: str):
    """Register a figure no document gives, and return it. The README and the PDF print the
    registry, so a constant cannot be added here without appearing in the open items."""
    UNSOURCED[name] = (value, why)
    return value


# -- the folded box ---------------------------------------------------------------------------
SHEET_T = unsourced(
    "SHEET_T", 3.0,
    "tray (floor and side walls) and lid sheet, mm. No folded-aluminium drawing exists; "
    "ruling 87 took D3's 3.0 mm panel for the walls, kept here. A 2.0 mm sheet gives 2.0 mm "
    "more rack margin")
BEND_R_INNER = unsourced(
    "BEND_R_INNER", 3.0, "inside bend radius of the tray's folds (1 x sheet), mm; the "
    "fabricator's tooling sets it")
SIDE_WEB = unsourced(
    "SIDE_WEB", 3.0, "aluminium web between a BNC window's outer end and the box's side, mm. "
    "Ruling 87, [engineering judgment]: no thinner than the panel")
FIT = unsourced("FIT", 0.8, "fit tolerance, board edge to box side, mm. Ruling 87, "
                "[engineering judgment]")
END_FLANGE_W = unsourced(
    "END_FLANGE_W", 10.0, "inward end flange of each side wall, from the box's outer face, "
    "carrying the panels' corner screws (PEM nuts), mm")
RETURN_W = unsourced("RETURN_W", 10.0, "inward top return of each side wall, from the box's "
                     "outer face, carrying the lid's screws, mm")
LID_CLEARANCE = unsourced("LID_CLEARANCE", 2.0, "air between the tallest item inside and the "
                          "lid's underside, mm")
FIXING_HOLE = unsourced("FIXING_HOLE", 3.4, "clearance hole for the M3 screws that fix the "
                        "panels and the lid, mm (ISO 273 medium)")
MIN_WEB = unsourced("MIN_WEB", 1.0, "least aluminium left between a fixing hole and any "
                    "other feature when the generator places the fixings, mm")
# -- the BNC sub-plates (ruling R8, panel-elevations.md section 6) ------------------------------
LIP_W = unsourced("SUBPLATE_LIP_W", 6.0, "the G-10 sub-plate's lip beyond its window, on the "
                  "panel's outer face, where room allows (carry L80: lip width unsourced), mm")
LIP_GAP = unsourced("SUBPLATE_LIP_GAP", 1.0, "least gap from a lip's edge to a neighbouring "
                    "feature on the panel's outer face, mm")
LIP_SCREW_MIN = unsourced("SUBPLATE_LIP_SCREW_MIN", 5.0, "least lip that takes an M2.5 "
                          "fixing screw, mm")
PLATE_SCREW_PITCH = unsourced("SUBPLATE_SCREW_PITCH", 40.0, "largest pitch of the M2.5 "
                              "screws along a plate's top lip, mm")
PLATE_SCREW_INSET = unsourced("SUBPLATE_SCREW_INSET", 8.0, "end screws' distance in from "
                              "the window's ends, mm")
PLATE_SCREW_HOLE = unsourced("SUBPLATE_SCREW_HOLE", 2.7, "M2.5 clearance in the plate's "
                             "lip; the aluminium under it is tapped M2.5 (2.05 drill), mm")
# -- the MDR68 fixings and J19 ------------------------------------------------------------------
JACKSOCKET_HOLE = unsourced(
    "JACKSOCKET_HOLE", 5.5, "panel hole at each MDR68 jacksocket, mm: panel-elevations.md "
    "section 8 (R13) gives 'about 5.3 to 5.5 mm for TE' (it passes the 4.75 mm flange)")
MDR68_AXIS_Z = None   # set from the TOML below: the body's mid-height, an assumption
J19_CLEAR = unsourced("J19_CLEARANCE", 0.5, "air round J19's shroud and hex posts in their "
                      "opening, mm (no room for more: J2's jacksocket and the rig-signal "
                      "window are either side)")
J19_HEX_AC = unsourced("J19_HEX_ACROSS_CORNERS", 5.5, "J19's 4-40 hex posts across the "
                       "corners, mm: drawn, not dimensioned, on the Wurth sheet (a 3/16 in "
                       "hex is 5.50)")
J19_POCKET_DEPTH = unsourced("J19_POCKET_DEPTH", 0.5, "pocket milled in the back panel's "
                             "inner face for J19's gasket, mm")
J19_POCKET_MARGIN = unsourced("J19_POCKET_MARGIN", 0.5, "the pocket beyond J19's flange, mm")
J19_GASKET_T = unsourced("J19_GASKET_T", 0.4, "G-10 gasket between J19's flange and the "
                         "pocket, mm")
# -- the M12 inlet ------------------------------------------------------------------------------
M12_PIN_RADIUS = unsourced(
    "M12_PIN_RADIUS", 7.5, "radius of the 1.2 mm anti-rotation pin hole from the inlet's "
    "axis, mm. [m12_inlet] records the pin and its 45 degrees, not its radius: CONFIRM from "
    "Phoenix 1551833's drilling diagram before cutting")
M12_BODY_DEPTH = unsourced("M12_BODY_DEPTH", "unknown", "the inlet's body behind the panel "
                           "(constraints M-13: not in the sources). Not used: the drawing places "
                           "nothing behind the inlet, and the board under it is the board's "
                           "concern. Listed because carry L80 asks for it")
# -- the CM5 IO Board ---------------------------------------------------------------------------
IO_PCB_T = unsourced("IO_PCB_T", 1.6, "CM5 IO Board thickness, mm ([cm5_io_board]: not in "
                     "the datasheet)")
CM5_PORT_CLEAR = unsourced("CM5_PORT_CLEARANCE", 1.0, "air round each IO Board port shell "
                           "in its cutout, mm (design section 4 item 2: no shell touches "
                           "panel metal)")
# Each port: (width, height, centre above the IO Board's top face), mm, of the receptacle as
# seen through the panel. NONE is in the sources: [cm5_io_board] says the datasheet gives no
# height or connector width. Typical figures for the connector families, to be replaced from
# Raspberry Pi's CM5IO KiCad files or a board in hand before the back panel is cut.
CM5_PORTS: dict[str, tuple[float, float, float]] = unsourced(
    "CM5_PORT_GEOMETRY",
    {"hdmi0": (15.0, 5.6, 2.8), "hdmi1": (15.0, 5.6, 2.8), "ethernet": (16.0, 13.5, 6.75),
     "usb3": (14.5, 15.6, 7.8), "usb_c_power": (9.0, 3.3, 1.65), "microsd": (12.0, 2.0, 1.0)},
    "each port's (width, height, centre above the IO Board's top face), mm: typical for the "
    "family, NOT the CM5IO's. Measure on a board or read CM5IO's KiCad files")
BRACKET_T = unsourced("CM5_BRACKET_T", 2.0, "CM5 port-edge bracket sheet, mm")
BRACKET_WEB_H = unsourced("CM5_BRACKET_WEB_H", 7.0, "the bracket's web on the back panel's "
                          "inner face, mm (an M3 countersunk screw's head)")
BRACKET_TAB_DEPTH = unsourced("CM5_BRACKET_TAB_DEPTH", 14.0, "the bracket's tabs under the "
                              "IO Board, from the panel's inner face, mm")
BRACKET_TAB_W = unsourced("CM5_BRACKET_TAB_W", 12.0, "each tab's width, mm")
BRACKET_SCREWS = unsourced("CM5_BRACKET_SCREWS", 4, "M3 countersunk screws through the back "
                           "panel into the web")
NYLON_SPACER_L = unsourced("CM5_NYLON_SPACER_L", 2.0, "nylon M2.5 spacer between each tab and "
                           "the IO Board's underside, mm, clear of its connectors' tails")
# -- vents --------------------------------------------------------------------------------------
VENT_W = unsourced("VENT_W", 4.0, "vent slot width, mm")
VENT_PITCH = unsourced("VENT_PITCH", 8.0, "vent slot pitch, mm")
VENT_SPAN = unsourced("VENT_SPAN", (20.0, 160.0), "the side walls' vent field along the "
                      "depth (y), mm, clear of the end flanges")
VENT_ABOVE_BOARD = unsourced("VENT_ABOVE_BOARD", 3.0, "vents' lower ends above the board's "
                             "top surface, mm (ruling 87: vents above the board)")
VENT_BELOW_TOP = unsourced("VENT_BELOW_TOP", 4.0, "vents' upper ends below the return's "
                           "underside, mm")
LID_VENT_INSET = unsourced("LID_VENT_INSET", 10.0, "the lid's vent field inside the IO "
                           "Board's outline, mm (exhaust over the CM5, design section 4 "
                           "item 4)")
MIN_VENT_AREA = 1640.0   # mm^2 open per side wall: ruling 87 (rev A's 1,640 mm^2, SPEC:877-881)
# -- the status-LED windows in the lid (the builder's call, ruling 80's "cost if wrong") ------
LID_LED_MARGIN = unsourced("LID_LED_MARGIN", 3.0, "lid LED window beyond the outer LEDs, "
                           "mm")
LID_LED_BACK = unsourced("LID_LED_BACK", 5.0, "lid LED window behind the LEDs' centres, mm")
LID_EDGE_WEB = unsourced("LID_EDGE_WEB", 2.0, "lid metal between an LED window and the "
                         "front panel, mm")
# -- mounting (design section 4 item 3: insulated hardware, one bracket for both sites) -------
MOUNT_POINTS = unsourced("MOUNT_POINTS", ((20.0, 30.0), (405.0, 30.0), (20.0, 150.0),
                                          (405.0, 150.0)),
                         "the four insulated mounting points, board frame (x, y), mm: "
                         "flush M4 clinch nuts in the floor, clear of every standoff")
MOUNT_NUT_HOLE = unsourced("MOUNT_NUT_HOLE", 5.4, "floor hole for an M4 flush clinch nut, mm "
                           "(the nut maker's figure governs)")
MOUNT_SHOULDER_HOLE = unsourced("MOUNT_SHOULDER_HOLE", 6.4, "bracket hole for an M4 nylon "
                                "shoulder washer's shoulder, mm (the washer's figure "
                                "governs)")
MOUNT_SPACER_L = unsourced("MOUNT_SPACER_L", 5.0, "nylon spacer between the floor and the "
                           "bracket, mm")
MOUNT_TAB_W = unsourced("MOUNT_TAB_W", 25.0, "the bracket's tabs beyond the box's sides, "
                        "mm (the bracket is not used on a rack shelf)")
MOUNT_SLOT = unsourced("MOUNT_SLOT", (5.5, 12.0), "the bracket tabs' slots (width, length), "
                       "mm, for the site's own screws")
BRACKET_PLATE_T = unsourced("MOUNT_BRACKET_T", 3.0, "the mounting bracket's plate, mm")

# ---------------------------------------------------------------------------------------------
# RULED: panel furniture with no footprint on the board. Positions in the board frame; heights
# above the board's top surface.
# ---------------------------------------------------------------------------------------------
STANDOFF = 5.0          # the main board's standoff: floorplan.md 6.5, the user's ruling of 2026-11-20
PANEL_T = chk.PANEL_THICKNESS_MM          # 3.0, d3-panel-thickness.md (M-10)
M12_Z = 15.0            # ruling 75 (fix round 1); carry L84: the 15.0 is uncited
M12_ALLOT_EXTRA = 3.5   # panel-elevations.md 2: an inlet's allotment is its flange + 3.5 (20.0 = 16.5 + 3.5)
POST_X, POST_Z = 170.0, 45.0      # ruling 75, fix round 1: above the row, beside the inlet
BUTTONS = {"J4": (80.0, 50.0, "reward button, E-Switch PV6F240SS"),        # ruling 79
           "PWR": (108.0, 50.0, "Pi power button, E-Switch PV2F240NNM01")}  # ruling 79, 85
LED_WINDOW_TOP = 8.0    # ruling 80: each front LED window from the board's top to 8.0 mm above it
MDR_OPENING_MARGIN = 1.0  # panel-elevations.md 8 (R12): the hooks' span + 1.0 mm a side

# ---------------------------------------------------------------------------------------------
# Small geometry
# ---------------------------------------------------------------------------------------------
Box = tuple[float, float, float, float]   # (u0, v0, u1, v1)


def box_gap(a: Box, b: Box) -> float:
    """Distance between two boxes; negative when they overlap (the larger overlap depth)."""
    dx = max(b[0] - a[2], a[0] - b[2])
    dy = max(b[1] - a[3], a[1] - b[3])
    if dx < 0 and dy < 0:
        return max(dx, dy)
    return math.hypot(max(dx, 0.0), max(dy, 0.0)) if dx > 0 and dy > 0 else max(dx, dy)


def feature_gap(a: "Feature", b: "Feature") -> float:
    """The aluminium between two cuts: exact for two round holes and for a round hole beside a
    rectangle, the boxes' gap otherwise (conservative for the compound shapes)."""
    ca, cb = a.circle, b.circle
    if ca and cb:
        return math.hypot(ca[0] - cb[0], ca[1] - cb[1]) - ca[2] - cb[2]
    if ca or cb:
        (cu, cv, r), bx = (ca, b.bounds) if ca else (cb, a.bounds)
        dx = max(bx[0] - cu, 0.0, cu - bx[2])
        dy = max(bx[1] - cv, 0.0, cv - bx[3])
        if dx == 0.0 and dy == 0.0:
            return -r
        return math.hypot(dx, dy) - r
    return box_gap(a.bounds, b.bounds)


def grow(b: Box, d: float) -> Box:
    return (b[0] - d, b[1] - d, b[2] + d, b[3] + d)


@dataclass
class Feature:
    """One thing drawn on a face. `shape` is one of
    ('circle', d) | ('rect', w, h) | ('dhole', d, flat, 'top'|'bottom') |
    ('ddhole', d, across_flats) | ('mdr', half_w, half_h, jack_dx, jack_r) |
    ('j19', half_w, top, ear_dx_in, ear_dx_out, ear_z0, ear_z1) | ('outline', w, h),
    placed with its centre at (u, v) (for 'j19' and 'outline', (u, v) is the bottom centre and
    the lower-left corner respectively). `keep` is the box no other feature may enter (its
    allotment), defaulting to the cut's own bounds."""
    kind: str
    ref: str
    u: float
    v: float
    shape: tuple
    layer: str = "CUT"
    note: str = ""
    keep: Box | None = None

    @property
    def bounds(self) -> Box:
        s, u, v = self.shape, self.u, self.v
        k = s[0]
        if k == "circle" or k == "ddhole" or k == "dhole":
            r = s[1] / 2
            return (u - r, v - r, u + r, v + r)
        if k == "rect":
            return (u - s[1] / 2, v - s[2] / 2, u + s[1] / 2, v + s[2] / 2)
        if k == "mdr":
            hw = max(s[1], s[3] + s[4])
            return (u - hw, v - s[2], u + hw, v + s[2])
        if k == "j19":
            hw = max(s[1], s[4])
            return (u - hw, v, u + hw, v + max(s[2], s[6]))
        if k == "outline":
            return (u, v, u + s[1], v + s[2])
        raise ValueError(k)

    @property
    def circle(self) -> tuple[float, float, float] | None:
        """(u, v, r) for a round hole (a D-hole by its full circle), else None."""
        if self.shape[0] in ("circle", "dhole", "ddhole"):
            return (self.u, self.v, self.shape[1] / 2)
        return None

    @property
    def zone(self) -> Box:
        return self.keep if self.keep is not None else self.bounds


@dataclass
class Face:
    name: str
    width: float
    height: float
    title: str
    features: list[Feature] = field(default_factory=list)

    def add(self, f: Feature) -> Feature:
        self.features.append(f)
        return f

    def of(self, *kinds: str) -> list[Feature]:
        return [f for f in self.features if f.kind in kinds]


# ---------------------------------------------------------------------------------------------
# Reading the board and the TOML
# ---------------------------------------------------------------------------------------------
@dataclass
class PanelConnector:
    ref: str
    family: str        # 'bnc' | 'mdr68' | 'dsub37'
    face: str          # 'front' | 'back'
    x: float           # centre along the edge, board frame
    crtyd: Box | None  # board-frame courtyard box
    pads: dict


def family_of(lib_id: str) -> str | None:
    if lib_id.endswith("BNC_Dual_RA_Isolated"):
        return "bnc"
    if lib_id.endswith("MDR68_Male_RightAngle"):
        return "mdr68"
    if "DSUB-37" in lib_id:
        return "dsub37"
    return None


def read_inputs(pcb_text: str, params: dict) -> dict:
    """What the box is drawn from: the board's outline, thickness, panel connectors, IO Board
    holes, LEDs and standoff holes."""
    b = chk.read_board(pcb_text)
    outline = max(b["edges"], key=lambda pts: (max(p[0] for p in pts) - min(p[0] for p in pts))
                  * (max(p[1] for p in pts) - min(p[1] for p in pts)))
    xs = [p[0] for p in outline]
    ys = [p[1] for p in outline]
    assert (min(xs), min(ys)) == (0.0, 0.0), "the board frame's origin is its back-left corner"
    m = re.search(r"\(general\s*\(thickness\s+([\d.]+)\)", pcb_text)
    assert m, "the board file gives no thickness"
    fps = {f.ref: f for f in b["footprints"]}
    conns: list[PanelConnector] = []
    H = max(ys)
    for f in b["footprints"]:
        fam = family_of(f.lib_id)
        if fam is None:
            continue
        pad: dict[str, list] = {}
        for p in f.pads:
            pad.setdefault(p.num, []).append(p)
        if fam == "bnc":
            x, y = pad["1"][0].x, pad["1"][0].y
        elif fam == "mdr68":
            x = (pad["1"][0].x + pad["34"][0].x) / 2
            y = pad["36"][0].y
        else:
            sh = pad["SH"]
            x, y = (sh[0].x + sh[1].x) / 2, sh[0].y
        conns.append(PanelConnector(f.ref, fam, "back" if y < H / 2 else "front", x, f.crtyd, pad))
    leds = {ref: (fps[ref].x, fps[ref].y) for ref in chk.FRONT_LEDS}
    holes = {}
    for f in b["footprints"]:
        if f.lib_id.startswith("MountingHole:"):
            p = f.pads[0]
            holes[f.ref] = (f.x, f.y, p.drill, p.net)
    return {"W": max(xs), "H": H, "pcb_t": float(m.group(1)), "connectors": conns,
            "leds": leds, "holes": holes, "footprints": fps}


def load_params() -> dict:
    return tomllib.loads(TOML_PATH.read_text())


# ---------------------------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------------------------
def build(pcb_text: str | None = None, params: dict | None = None) -> dict:
    """The whole enclosure as data: faces with their features, the cutout list per panel
    connector, the box's dimensions, the hardware and insulation lists and the checks."""
    global MDR68_AXIS_Z
    pcb_text = PCB_PATH.read_text() if pcb_text is None else pcb_text
    P = load_params() if params is None else params
    B = read_inputs(pcb_text, P)
    bnc, mdr, wur = P["bnc_dual_isolated"], P["mdr68"], P["wurth_618037231421"]
    plate, cm5 = P["bnc_sub_plate"], P["cm5_io_board"]
    W, H, pcb_t = B["W"], B["H"], B["pcb_t"]

    MDR68_AXIS_Z = unsourced(
        "MDR68_AXIS_Z", mdr["body_height_mm"] / 2,
        "the MDR68 jackscrew axis above the board's top, mm: MH's drawing does not dimension "
        "it (panel-elevations.md 8); taken at the 9.10 mm body's mid-height")
    J19_HEX_Z = unsourced(
        "J19_HEX_Z", wur["flange_height_mm"] / 2,
        "J19's hex-post axis above the board's top, mm: not dimensioned on the Wurth sheet "
        "(its views are of a generic 9-way part); taken at the flange's mid-height")

    # -- heights, the board frame's z = 0 at the board's top -------------------------------
    lower = bnc["lower_port_height_mm"]
    upper = lower + bnc["port_pitch_mm"]
    margin = plate["window_margin_mm"]
    win_z0, win_z1 = lower - margin, upper + margin          # -3.7, 33.7 (PE 6)
    board_top = STANDOFF + pcb_t                             # above the floor's inner face
    io_underside = win_z1 + BRACKET_WEB_H + NYLON_SPACER_L   # above the board's top
    io_top = io_underside + IO_PCB_T
    io_stack_top = io_underside + P["cm5_io_case"]["overall_height_mm"]
    post_nut = P["binding_post_ground"]["panel_nut_across_corners_mm"] / 2
    bezel = P["pi_power_button"]["bezel_dia_mm"] / 2
    port_tops = {k: io_top + c + h / 2 for k, (w, h, c) in CM5_PORTS.items()}
    tallest = {
        "CM5 IO Board assembly (the 28 mm IO Case ceiling, no cooler)": io_stack_top,
        "front buttons' bezels": BUTTONS["J4"][1] + bezel,
        "ground post's nut": POST_Z + post_nut,
        "tallest IO Board port": max(port_tops.values()),
        "BNC sub-plate windows": win_z1,
    }
    interior = board_top + max(tallest.values()) + LID_CLEARANCE
    outer_h = SHEET_T + interior + SHEET_T
    v0 = SHEET_T + board_top           # the board's top surface, in a panel's v

    # -- widths ------------------------------------------------------------------------------
    conns = sorted(B["connectors"], key=lambda c: (c.face, c.x))
    bncs = [c for c in conns if c.family == "bnc"]
    pitch = chk.BNC_PITCH_MM
    groups: list[list[PanelConnector]] = []
    for c in bncs:
        if groups and groups[-1][-1].face == c.face and abs(c.x - groups[-1][-1].x - pitch) <= chk.PANEL_TOL_MM:
            groups[-1].append(c)
        else:
            groups.append([c])
    windows = [(g[0].face, g[0].x - margin, g[-1].x + margin, g) for g in groups]
    overhang = max(max(0.0 - w[1], w[2] - W) for w in windows)
    side_gap = overhang + SIDE_WEB + FIT
    allow = side_gap + SHEET_T
    outer_w = W + 2 * allow
    outer_d = H + 2 * PANEL_T

    def u_of(face: str, x: float) -> float:
        return x + allow if face in ("front", "lid", "floor") else (W + allow) - x

    def v_of(z: float) -> float:
        return v0 + z

    faces = {
        "front": Face("front", outer_w, outer_h, "Front panel, seen from outside"),
        "back": Face("back", outer_w, outer_h, "Back panel, seen from behind (mirrored: J20 left)"),
    }
    cutouts: dict[str, list[dict]] = {"front": [], "back": []}

    # -- panel connectors ----------------------------------------------------------------------
    hole_d = bnc["panel_hole_dia_mm"]
    flat = bnc["panel_hole_flat_ruled_mm"]
    for c in conns:
        F = faces[c.face]
        u = u_of(c.face, c.x)
        if c.family == "bnc":
            hu = F.add(Feature("bnc_hole", c.ref + "A", u, v_of(upper), ("dhole", hole_d, flat, "top"),
                               "SUBPLATE_CUT", "port A, upper (R11)"))
            hl = F.add(Feature("bnc_hole", c.ref + "B", u, v_of(lower), ("dhole", hole_d, flat, "bottom"),
                               "SUBPLATE_CUT", "port B, lower (R11)"))
            holes = [(hu.u, hu.v, hole_d), (hl.u, hl.v, hole_d)]
            kind = "bnc_pair"
        elif c.family == "mdr68":
            hw = mdr["hook_span_mm"] / 2 + MDR_OPENING_MARGIN
            hh = P["ni_shc68_68_epm"]["backshell_height_mm"] / 2
            dx = mdr["mounting_hole_span_mm"] / 2
            f = F.add(Feature("mdr68", c.ref, u, v_of(MDR68_AXIS_Z),
                              ("mdr", hw, hh, dx, JACKSOCKET_HOLE / 2), "CUT",
                              "opening 53.3 x 14.0 (R12) with a jacksocket hole at each fixing (R13)"))
            holes = [(u, f.v, (2 * hw, 2 * hh)), (u - dx, f.v, JACKSOCKET_HOLE), (u + dx, f.v, JACKSOCKET_HOLE)]
            kind = "mdr68"
        else:
            hw = wur["shroud_width_top_mm"] / 2 + J19_CLEAR
            top = wur["shroud_top_above_seating_mm"] + J19_CLEAR
            dx = wur["screw_spacing_mm"] / 2
            e = J19_HEX_AC / 2 + J19_CLEAR
            f = F.add(Feature("dsub37", c.ref, u, v_of(0.0),
                              ("j19", hw, top, dx - e, dx + e, J19_HEX_Z - e, J19_HEX_Z + e), "CUT",
                              "shroud and both hex posts in one opening, nothing touching"))
            fw = wur["flange_width_mm"] / 2 + J19_POCKET_MARGIN
            F.add(Feature("j19_pocket", c.ref, u, v_of(wur["flange_height_mm"] / 2),
                          ("rect", 2 * fw, wur["flange_height_mm"] + 2 * J19_POCKET_MARGIN),
                          "POCKET_INNER",
                          f"inner face, {J19_POCKET_DEPTH} deep, for a {J19_GASKET_T} mm G-10 gasket"))
            holes = [(u, f.v, "shroud"), (u - dx, v_of(J19_HEX_Z), J19_HEX_AC), (u + dx, v_of(J19_HEX_Z), J19_HEX_AC)]
            kind = "dsub37"
        cutouts[c.face].append({"ref": c.ref, "kind": kind, "x": c.x, "u": u, "holes": holes})

    # -- BNC windows (aluminium) and their sub-plates ------------------------------------------
    plates = []
    for face, x0, x1, g in windows:
        F = faces[face]
        ua, ub = sorted((u_of(face, x0), u_of(face, x1)))
        w = F.add(Feature("window", "+".join(c.ref for c in g), (ua + ub) / 2,
                          (v_of(win_z0) + v_of(win_z1)) / 2, ("rect", ub - ua, win_z1 - win_z0), "CUT",
                          "sub-plate window (R8): 10.7 mm from each end port's axis"))
        plates.append((F, w, g))

    # -- panel furniture ------------------------------------------------------------------------
    m12 = P["m12_inlet"]
    # The inlet's allotment ends where the first AGND-side window begins (ruling 75; PE R.2:
    # "the inlet (20.0) takes 154.3 to 174.3"), so its axis is half an allotment left of it.
    first_agnd = min((c for c in conns if c.face == "back" and c.x > chk.SPLIT_X), key=lambda c: c.x)
    m12_x = first_agnd.x - margin - (m12["panel_front_flange_dia_mm"] + M12_ALLOT_EXTRA) / 2
    back, front = faces["back"], faces["front"]
    mu, mv = u_of("back", m12_x), v_of(M12_Z)
    fr_ = m12["panel_front_flange_dia_mm"] / 2
    fm = back.add(Feature("m12", "M12", mu, mv, ("circle", m12["panel_hole_dia_mm"]),
                          "CUT", f"Phoenix 1551833, x = {m12_x:.2f} (R75)",
                          keep=(mu - fr_, mv - fr_, mu + fr_, mv + fr_)))
    a = math.radians(45.0)
    back.add(Feature("m12_pin", "M12", fm.u + M12_PIN_RADIUS * math.cos(a), fm.v + M12_PIN_RADIUS * math.sin(a),
                     ("circle", m12["panel_antirotation_pin_dia_mm"]), "CUT",
                     "anti-rotation pin at 45 degrees; radius UNSOURCED"))
    gp = P["binding_post_ground"]
    allot = gp["panel_allotment_mm"]
    pu, pv = u_of("back", POST_X), v_of(POST_Z)
    back.add(Feature("ground_post", "POST", pu, pv, ("ddhole", gp["panel_hole_dia_mm"], gp["panel_hole_flats_mm"]),
                     "CUT", "Cinch 111-0104-001, CHASSIS_GND only (R85)",
                     keep=(pu - allot / 2, pv - allot / 2, pu + allot / 2, pv + allot / 2)))
    btn = P["pi_power_button"]
    for ref, (bx, bz, what) in BUTTONS.items():
        r = btn["bezel_dia_mm"] / 2
        front.add(Feature("button", ref, u_of("front", bx), v_of(bz), ("circle", btn["panel_cutout_dia_mm"]),
                          "CUT", what + " (R79), cutout +0.2/-0",
                          keep=(u_of("front", bx) - r, v_of(bz) - r, u_of("front", bx) + r, v_of(bz) + r)))
    for name, (lx0, lx1) in chk.LED_WINDOWS.items():
        front.add(Feature("led_window", "LED" + name, (u_of("front", lx0) + u_of("front", lx1)) / 2,
                          (v_of(0.0) + v_of(LED_WINDOW_TOP)) / 2, ("rect", lx1 - lx0, LED_WINDOW_TOP), "CUT",
                          "clear insert bonded inside (R80)"))

    # -- the CM5 IO Board's ports and its bracket -------------------------------------------------
    holes = B["holes"]
    hx = sorted((holes["H1"][0], holes["H2"][0]))
    along = cm5["mounting_holes_along_port_edge_mm"]
    assert abs((hx[1] - hx[0]) - (along[1] - along[0])) < 0.01, "H1 and H2 are not the IO Board's holes"
    corner = hx[1] + along[0]          # the HDMI corner: H2 is 11.0 mm from it (ruling 154's H2)
    io_x0 = corner - cm5["outline_mm"][0]
    port_edge_y = holes["H1"][1] - cm5["mounting_holes_from_port_edge_mm"][1]
    ports = {}
    for name, d in cm5["port_centre_from_hdmi_corner_mm"].items():
        w, h, c = CM5_PORTS[name]
        x = corner - d
        f = back.add(Feature("cm5_port", name, u_of("back", x), v_of(io_top + c),
                             ("rect", w + 2 * CM5_PORT_CLEAR, h + 2 * CM5_PORT_CLEAR), "CUT",
                             f"x = {x:.2f}: {d} mm from the HDMI corner ([cm5_io_board])"))
        ports[name] = {"x": x, "u": f.u, "v": f.v}
    edge_holes_x = [corner - a_ for a_ in along]
    web_x0 = min(edge_holes_x) - BRACKET_TAB_W
    web_x1 = max(edge_holes_x) + BRACKET_TAB_W / 2 + 2.0
    web_v0, web_v1 = v_of(win_z1), v_of(win_z1 + BRACKET_WEB_H)

    # -- sub-plate lips and screws (after every opening is on its panel) -------------------------
    plate_rows = []
    for F, w, g in plates:
        u0, v0w, u1, v1w = w.bounds
        others = [f for f in F.features if f is not w
                  and f.kind not in ("bnc_hole", "subplate", "plate_screw", "j19_pocket")]
        # top lip: up to the first feature above that overlaps the window in u
        top = LIP_W
        for f in others:
            z = f.zone
            if z[2] > u0 and z[0] < u1 and z[1] >= v1w - 1e-9:
                top = min(top, z[1] - v1w - LIP_GAP)
        ends = []
        for side in (-1, 1):
            edge = u0 if side < 0 else u1
            room = (edge - 0.0) if side < 0 else (F.width - edge)
            for f in others:
                z = f.zone
                if z[3] > v0w and z[1] < v1w + top:
                    gap = (edge - z[2]) if side < 0 else (z[0] - edge)
                    if gap > -1e-9:
                        share = 2 if f.kind == "window" else 1
                        room = min(room, gap / share - (LIP_GAP if share == 1 else LIP_GAP / 2))
            ends.append(max(0.0, min(LIP_W, room)))
        lip_l, lip_r = ends
        top = max(0.0, top)
        outline = Feature("subplate", w.ref, u0 - lip_l, v0w, ("outline", (u1 - u0) + lip_l + lip_r, (v1w - v0w) + top),
                          "SUBPLATE", f"G-10, 3.0 in the window, {plate['lip_thickness_mm']} lip")
        F.add(outline)
        screws = []
        if top >= LIP_SCREW_MIN:
            span = u1 - u0 - 2 * PLATE_SCREW_INSET
            n = 1 if span < PLATE_SCREW_PITCH / 2 else math.ceil(span / PLATE_SCREW_PITCH) + 1
            for i in range(n):
                su = (u0 + u1) / 2 if n == 1 else u0 + PLATE_SCREW_INSET + i * span / (n - 1)
                s = F.add(Feature("plate_screw", w.ref, su, v1w + top / 2, ("circle", PLATE_SCREW_HOLE),
                                  "SUBPLATE_CUT", "M2.5 through the lip, tapped in the aluminium"
                                  + ("; STRAP POINT (R9), unfitted" if i == 0 else "")))
                screws.append(s)
        plate_rows.append({"face": F.name, "refs": [c.ref for c in g], "window_u": (u0, u1),
                           "lip_top": top, "lip_left": lip_l, "lip_right": lip_r, "screws": len(screws),
                           "strap_point": bool(screws)})

    # -- the bracket's screws in the back panel (above the windows, under the IO Board) ---------
    # The screws go where the panel's outer face is free at the web's height: right of the
    # camera window, whose sub-plate lip covers the face above it.
    cam_x1 = max(g[-1].x for (F, w, g) in plates if F.name == "back" and g[0].x < corner) + margin
    sx0, sx1 = cam_x1 + 8.0, web_x1 - 6.0
    bracket_screws = []
    for i in range(BRACKET_SCREWS):
        x = sx0 + i * (sx1 - sx0) / (BRACKET_SCREWS - 1)
        bracket_screws.append(x)
        back.add(Feature("bracket_screw", "CM5BKT", u_of("back", x), (web_v0 + web_v1) / 2, ("circle", FIXING_HOLE),
                         "CUT", "M3 countersunk into the CM5 bracket's web"))

    # -- the panels' corner screws (into the side walls' end flanges) ---------------------------
    flange_in = -allow + END_FLANGE_W      # board-frame x of the left flange's inner edge
    corner_screws = []
    for F in (front, back):
        for side in ("left", "right"):
            x = -side_gap + (flange_in - (-side_gap)) / 2 if side == "left" else W + side_gap - (flange_in + side_gap) / 2
            # the flange inside may not meet a connector's body: above the tallest one it spans
            span = (-side_gap, flange_in) if side == "left" else (W - flange_in, W + side_gap)
            body_top = 0.0
            for c in conns:
                if c.face != F.name or c.crtyd is None:
                    continue
                if c.crtyd[2] > span[0] and c.crtyd[0] < span[1]:
                    body_top = max(body_top, {"bnc": bnc["body_height_mm"], "mdr68": mdr["body_height_mm"],
                                              "dsub37": wur["flange_height_mm"]}[c.family])
            u = u_of(F.name, x)
            placed = []
            for want in ("low", "high"):
                v_try = (v_of(body_top) + FIXING_HOLE) if body_top else (SHEET_T + FIXING_HOLE + 4.0)
                v_try = max(v_try, SHEET_T + FIXING_HOLE)
                if want == "high":
                    v_try = outer_h - SHEET_T - 6.0
                step = 0.5 if want == "low" else -0.5
                while 0 < v_try < outer_h:
                    hb = (u - FIXING_HOLE / 2, v_try - FIXING_HOLE / 2, u + FIXING_HOLE / 2, v_try + FIXING_HOLE / 2)
                    if all(box_gap(hb, f.zone) >= MIN_WEB for f in F.features) and \
                            all(abs(v_try - p) >= 10.0 for p in placed):
                        break
                    v_try += step
                else:
                    raise AssertionError(f"no room for a corner screw at {F.name} {side}")
                placed.append(v_try)
                F.add(Feature("corner_screw", f"{side}", u, v_try, ("circle", FIXING_HOLE), "CUT",
                              "M3 into a PEM nut on the side wall's end flange"))
            corner_screws.append((F.name, side, placed))

    # -- lid ----------------------------------------------------------------------------------------
    lid = Face("lid", outer_w, H, "Lid, seen from above (back edge at the top)")
    floor = Face("floor", outer_w, H, "Floor of the tray, seen from inside (back edge at the top)")
    faces["lid"], faces["floor"] = lid, floor

    def lv(y: float) -> float:
        return H - y

    by_window: dict[str, list] = {}
    for ref, (x, y, win) in chk.FRONT_LEDS.items():
        bx, by_ = B["leds"][ref]
        by_window.setdefault(win, []).append((ref, bx, by_))
    for win, leds in sorted(by_window.items()):
        x0 = min(l[1] for l in leds) - LID_LED_MARGIN
        x1 = max(l[1] for l in leds) + LID_LED_MARGIN
        y0 = min(l[2] for l in leds) - LID_LED_BACK
        y1 = H - LID_EDGE_WEB
        lid.add(Feature("led_window", "LED" + win, (u_of("lid", x0) + u_of("lid", x1)) / 2, (lv(y0) + lv(y1)) / 2,
                        ("rect", x1 - x0, y1 - y0), "CUT",
                        "clear insert over " + ", ".join(sorted(l[0] for l in leds))))
    io_box = (io_x0, port_edge_y, corner, port_edge_y + cm5["outline_mm"][1])
    lid_vent_len = (io_box[3] - io_box[1]) - 2 * LID_VENT_INSET
    n = int(((io_box[2] - io_box[0]) - 2 * LID_VENT_INSET) // VENT_PITCH)
    lid_area = 0.0
    for i in range(n):
        x = io_box[0] + LID_VENT_INSET + VENT_PITCH / 2 + i * VENT_PITCH
        lid.add(Feature("vent", f"L{i + 1}", u_of("lid", x), lv((io_box[1] + io_box[3]) / 2),
                        ("rect", VENT_W, lid_vent_len), "CUT", "exhaust over the CM5"))
        lid_area += VENT_W * lid_vent_len
    ret_x = -allow + (RETURN_W) / 2 + SHEET_T / 2
    lid_screws = []
    for side_x in (ret_x, W + allow - (RETURN_W / 2 + SHEET_T / 2)):
        for y in (H * 0.15, H * 0.5, H * 0.85):
            lid.add(Feature("lid_screw", "LID", u_of("lid", side_x), lv(y), ("circle", FIXING_HOLE), "CUT",
                            "M3 into a PEM nut on the side wall's top return"))
            lid_screws.append((side_x, y))

    # -- floor: the board's standoffs and the mounting points ----------------------------------
    floor_holes = []
    for ref, (x, y, drill, net) in sorted(holes.items()):
        if ref in ("H1", "H2"):
            continue      # the IO Board's nylon standoffs stand on the board, not on the floor
        kind = "bond" if net else "standoff"
        floor.add(Feature("floor_" + kind, ref, u_of("floor", x), lv(y), ("circle", FIXING_HOLE), "CUT",
                          ("M3 countersunk from below into the metal standoff; " +
                           ("the chassis bond, CHASSIS_GND (G-5)" if net else "chassis metal (ruling 81)"))))
        floor_holes.append((ref, x, y, net))
    for i, (x, y) in enumerate(MOUNT_POINTS):
        floor.add(Feature("mount_nut", f"M{i + 1}", u_of("floor", x), lv(y), ("circle", MOUNT_NUT_HOLE), "CUT",
                          "M4 flush clinch nut, insulated mounting point"))

    # -- side walls: vents only --------------------------------------------------------------------
    wall_h = outer_h - SHEET_T
    vent_v0 = v_of(VENT_ABOVE_BOARD)
    vent_v1 = wall_h - SHEET_T - VENT_BELOW_TOP
    vent_len = vent_v1 - vent_v0
    side_area = {}
    for name, title in (("left", "Left side wall (DGND end), seen from outside: front at the right"),
                        ("right", "Right side wall (AGND end), seen from outside: back at the right")):
        Fw = Face(name, H, wall_h, title)
        faces[name] = Fw
        y = VENT_SPAN[0] + VENT_PITCH / 2
        area = 0.0
        i = 0
        while y + VENT_W / 2 <= VENT_SPAN[1]:
            u = y if name == "left" else H - y
            Fw.add(Feature("vent", f"V{i + 1}", u, (vent_v0 + vent_v1) / 2, ("rect", VENT_W, vent_len), "CUT",
                           "intake" if name == "right" else "exhaust"))
            area += VENT_W * vent_len
            y += VENT_PITCH
            i += 1
        side_area[name] = area

    # -- the CM5 port-edge bracket and the mounting bracket (flat patterns, nominal) -------------
    bk = Face("cm5_bracket", web_x1 - web_x0, BRACKET_WEB_H + BRACKET_TAB_DEPTH,
              "CM5 port-edge bracket, flat (web below, tabs above the bend), seen from inside the box")
    bk.add(Feature("outline_web", "web", 0.0, 0.0, ("outline", web_x1 - web_x0, BRACKET_WEB_H), "BEND_PART",
                   f"{BRACKET_T} mm aluminium; bend line at the web's top"))
    for x in edge_holes_x:
        bk.add(Feature("outline_tab", "tab", x - web_x0 - BRACKET_TAB_W / 2, BRACKET_WEB_H,
                       ("outline", BRACKET_TAB_W, BRACKET_TAB_DEPTH), "BEND_PART", "tab, folded 90 deg inward"))
        bk.add(Feature("tab_hole", "IO", x - web_x0, BRACKET_WEB_H + cm5["mounting_holes_from_port_edge_mm"][0],
                       ("circle", 2.7), "CUT", "M2.5 nylon screw into a nylon spacer (IO Board port-edge hole)"))
    for x in bracket_screws:
        bk.add(Feature("web_nut", "M3", x - web_x0, BRACKET_WEB_H / 2, ("circle", FIXING_HOLE), "CUT",
                       "M3 PEM nut (or tap M3) for the panel's countersunk screw"))
    # The camera plate's lip screws are tapped into the panel where the web lies behind it:
    # the web takes a relief hole at each, so a screw longer than lip + panel cannot bear on it.
    for f in back.of("plate_screw"):
        x = (W + allow) - f.u
        if web_x0 < x < web_x1 and web_v0 <= f.v <= web_v1:
            bk.add(Feature("web_relief", "R", x - web_x0, f.v - web_v0, ("circle", FIXING_HOLE), "CUT",
                           "relief for a sub-plate screw's tip"))
    faces["cm5_bracket"] = bk

    mb_w, mb_d = outer_w + 2 * MOUNT_TAB_W, outer_d
    mb = Face("mount_bracket", mb_w, mb_d, "Mounting bracket, seen from the box side")
    mb.add(Feature("outline", "plate", 0.0, 0.0, ("outline", mb_w, mb_d), "CUT", f"{BRACKET_PLATE_T} mm aluminium"))
    for i, (x, y) in enumerate(MOUNT_POINTS):
        mb.add(Feature("shoulder_hole", f"M{i + 1}", x + allow + MOUNT_TAB_W, (H + PANEL_T) - y,
                       ("circle", MOUNT_SHOULDER_HOLE), "CUT", "M4 nylon shoulder washer, then the nylon spacer"))
    for su in (MOUNT_TAB_W / 2, mb_w - MOUNT_TAB_W / 2):
        for sv in (mb_d * 0.25, mb_d * 0.75):
            mb.add(Feature("wall_slot", "S", su, sv, ("rect", MOUNT_SLOT[0], MOUNT_SLOT[1]), "CUT",
                           "slot for the site's screw (booth wall or rack side)"))
    faces["mount_bracket"] = mb

    # -- checks ---------------------------------------------------------------------------------------
    webs = {}
    for name in ("front", "back"):
        F = faces[name]
        cuts = [f for f in F.features if f.layer == "CUT"]
        worst = []
        for i, a_ in enumerate(cuts):
            for b_ in cuts[i + 1:]:
                if a_.kind == b_.kind == "bnc_hole":
                    continue
                worst.append((feature_gap(a_, b_), a_.kind + " " + a_.ref, b_.kind + " " + b_.ref))
        worst.sort()
        webs[name] = worst[:6]
    j19_proud = 0.0
    for c in conns:
        if c.family == "dsub37":
            rows = sorted(p[0].y for n, p in c.pads.items() if n.isdigit())
            near = rows[0] if c.face == "back" else H - rows[-1]
            j19_proud = max(j19_proud, wur["flange_front_to_near_row_mm"] - near)
    checks = {
        "rack_width_margin": 445.0 - outer_w,
        "rack_height_margin": 88.9 - outer_h,
        "wall_allowance_break_even": (445.0 - W) / 2,
        "side_vent_area": side_area,
        "lid_vent_area": lid_area,
        "webs": webs,
        "bend_clear_of_board": STANDOFF - BEND_R_INNER,
        "m12_x": m12_x,
        # behind the back panel: the inlet's flange top under the bracket's web, and the
        # ground post's wrench room beside the web's end and the IO Board's corner
        "m12_below_bracket_web": win_z1 - (M12_Z + m12["panel_front_flange_dia_mm"] / 2),
        "post_beside_bracket_web": (POST_X - allot / 2) - web_x1,
        "post_nut_beside_io_board": (POST_X - post_nut) - corner,
        "io_underside": io_underside,
        # J19's flange front face, from its near pin row on the board and Wurth's 10.22: how
        # far it stands proud of the board edge into the back panel's datum (M-9), and the air
        # left in the gasket's pocket (negative: the panel would bear on the gasket)
        "j19_flange_proud": j19_proud,
        "j19_pocket_air": J19_POCKET_DEPTH - J19_GASKET_T - j19_proud,
        "mount_point_to_standoff": min(math.hypot(mx - x, my - y) for (mx, my) in MOUNT_POINTS
                                       for (_, x, y, _) in floor_holes),
    }

    insulation = insulation_list(conns, ports, P, plate_rows)
    n_led = len(front.of("led_window")) + len(lid.of("led_window"))
    hardware = hardware_list(conns, plates, plate_rows, holes, corner_screws, lid_screws, bracket_screws, P,
                             io_underside, n_led)
    return {
        "board": {"W": W, "H": H, "pcb_t": pcb_t},
        "outer": {"width": outer_w, "depth": outer_d, "height": outer_h,
                  "depth_over_bnc_jacks": H + 2 * bnc["face_to_tip_mm"]},
        "frame": {"allow": allow, "side_gap": side_gap, "overhang": overhang, "v_board_top": v0,
                  "interior": interior, "board_top_above_floor": board_top},
        "heights": {"window": (win_z0, win_z1), "io_underside": io_underside, "io_top": io_top,
                    "io_stack_top": io_stack_top, "tallest": tallest, "port_tops": port_tops},
        "faces": faces, "cutouts": cutouts, "ports": ports, "plates": plate_rows,
        "io": {"corner": corner, "x0": io_x0, "port_edge_y": port_edge_y, "edge_holes_x": edge_holes_x,
               "web": (web_x0, web_x1)},
        "insulation": insulation, "hardware": hardware, "checks": checks,
        "u_of": u_of, "v_of": v_of,
    }


def insulation_list(conns, ports, P, plate_rows) -> list[dict]:
    """Every connector with a metal shell, and how it is kept off the box (design section 4
    item 3; constraints Open question 19). The M12 inlet is listed too: it is bonded on
    purpose (ruling R1)."""
    out = []
    plate_of = {r: row for row in plate_rows for r in row["refs"]}
    for c in conns:
        if c.family == "bnc":
            out.append({"ref": c.ref, "shell": "BNC bushing (ZAMAC, the shell)",
                        "method": "G-10 sub-plate in a window of the aluminium (R7, R8): bushing "
                                  f"{P['bnc_sub_plate']['window_margin_mm']} mm from window metal, nuts 2.5 mm",
                        "plate": "+".join(plate_of[c.ref]["refs"])})
        elif c.family == "mdr68":
            out.append({"ref": c.ref, "shell": "MDR68 shell, bracket and two TE 786585-2 jacksockets",
                        "method": f"clearance: flange 0.30 mm behind the panel's inner face (MH); each "
                                  f"jacksocket through a {JACKSOCKET_HOLE} hole (flange "
                                  f"{P['te_786585_2']['flange_diameter_mm']}); the cable's backshell held "
                                  "0.8-1.7 mm off the outer face (R12, R13). Gated on the coupon test-fit"})
        else:
            out.append({"ref": c.ref, "shell": "J19 DB37 flange, shroud and 4-40 hex posts (steel)",
                        "method": f"G-10 gasket {J19_GASKET_T} mm in a {J19_POCKET_DEPTH} mm pocket in the "
                                  f"panel's inner face under the flange; shroud and hex posts in one opening "
                                  f"with {J19_CLEAR} mm all round; the panel does not clamp it "
                                  "(Open question 19)"})
    for name, p in ports.items():
        out.append({"ref": "CM5 " + name, "shell": "IO Board port shell",
                    "method": f"clearance: cutout {CM5_PORT_CLEAR} mm round the shell; the IO Board is "
                              "held only by nylon (H1, H2 ruling 154; the bracket's tabs on nylon spacers)"})
    out.append({"ref": "M12", "shell": "zinc die-cast, nickel-plated inlet",
                "method": "BONDED on purpose: the shell bonds to the panel, chassis earth (ruling R1)"})
    out.append({"ref": "POST", "shell": "ground post stud (brass)",
                "method": "insulated body, nylon 6/6 ([binding_post_ground]); stud to J56 only by its "
                          "ring-lug wire"})
    return out


def hardware_list(conns, plates, plate_rows, holes, corner_screws, lid_screws, bracket_screws, P,
                  io_underside, n_led) -> list[dict]:
    """Everything bought or made for the box, with the reason for each insulating part."""
    n_bnc = sum(c.family == "bnc" for c in conns)
    n_mdr = sum(c.family == "mdr68" for c in conns)
    standoffs = [r for r, h in holes.items() if r not in ("H1", "H2") and not h[3]]
    bonds = [r for r, h in holes.items() if h[3]]
    rows = [
        ("Tray: floor and both side walls, folded, with end flanges and top returns", 1,
         f"{SHEET_T} mm aluminium", "this drawing (floor, left, right)"),
        ("Lid", 1, f"{SHEET_T} mm aluminium", "lid.dxf"),
        ("Front panel, machined", 1, f"{PANEL_T} mm aluminium", "front.dxf (D3)"),
        ("Back panel, machined, with J19's gasket pocket", 1, f"{PANEL_T} mm aluminium", "back.dxf (D3)"),
        ("BNC sub-plate, stepped (3.0 in the window, 1.6 lip)", len(plates), "G-10/FR-4", "R8; one per window"),
        ("Amphenol 31-5652 BNC hex nut", 2 * n_bnc, "as supplied", "one per port (PE 6)"),
        ("M2.5 screw, sub-plate lip to panel", sum(r["screws"] for r in plate_rows), "steel", "PE 6"),
        ("TE 786585-2 jacksocket (RAF 4500A-256-SS-20 fallback)", 2 * n_mdr, "stainless",
         "R13; chassis furniture bought with the panel hardware (ruling 152)"),
        ("J19 gasket, flange outline + pocket margin", 1, f"G-10, {J19_GASKET_T} mm",
         "keeps J19's flange off the panel (Open question 19)"),
        ("Phoenix 1551833 M12 inlet, with its flat nut", 1, "as supplied", "[m12_inlet]"),
        ("Cinch 111-0104-001 ground post, with its nut", 1, "as supplied", "ruling 85"),
        ("Ring-lug wire, ground post to J56", 1, "", "design section 4 item 3"),
        ("E-Switch PV6F240SS reward button (J4), wired to J4's pads", 1, "as supplied", "ruling 79"),
        ("E-Switch PV2F240NNM01 Pi power button, wired to the IO Board's button input", 1, "as supplied",
         "ruling 85"),
        ("Clear LED window insert, front and lid", n_led, "polycarbonate",
         "ruling 80 (front); the lid's are this drawing's (ruling 80's cost-if-wrong)"),
        (f"M3 x {STANDOFF} mm hex standoff, F-F, at {', '.join(sorted(standoffs, key=_refkey))}", len(standoffs),
         "metal (aluminium or brass)", "ruling 81: chassis metal, unplated holes with a keep-out"),
        (f"M3 x {STANDOFF} mm hex standoff, F-F, at {', '.join(bonds)} (the chassis bond)", len(bonds), "metal",
         "G-5, M-15: the one CHASSIS_GND bond, NT3 beside it"),
        ("M3 countersunk screw, floor to standoff", len(standoffs) + len(bonds), "steel", "from below"),
        ("M3 pan screw and 7 mm washer, board to standoff", len(standoffs) + len(bonds), "steel",
         "ruling 81's 7 mm washer"),
        (f"Nylon M2.5 standoff, F-F, {io_underside:.1f} mm, breakout to IO Board at H1, H2", 2, "NYLON",
         "ruling 154: copper under H2's seat behind mask only; metal not allowed"),
        ("Nylon M2.5 washer, both faces of the breakout at H1 and H2", 4, "NYLON", "ruling 154"),
        ("Nylon M2.5 screw at H1, H2 (below the breakout) and through the IO Board above them", 4, "NYLON",
         "ruling 154"),
        ("CM5 port-edge bracket, folded", 1, f"{BRACKET_T} mm aluminium", "cm5_bracket.dxf"),
        ("M3 countersunk screw, back panel to the bracket's web", len(bracket_screws), "steel", "back.dxf"),
        (f"Nylon M2.5 spacer, {NYLON_SPACER_L} mm, bracket tab to IO Board", 2, "NYLON",
         "the IO Board's mounting holes may be on its ground: not in the sources (floorplan 6.5)"),
        ("Nylon M2.5 screw and washer at the bracket's tabs", 4, "NYLON", "as above"),
        ("M3 screw, panel corner to end flange, with PEM nut", sum(len(p) for *_, p in corner_screws), "steel", ""),
        ("M3 screw, lid to top return, with PEM nut", len(lid_screws), "steel", ""),
        ("Mounting bracket", 1, f"{BRACKET_PLATE_T} mm aluminium", "mount_bracket.dxf; not used on a rack shelf"),
        ("M4 flush clinch nut in the floor", len(MOUNT_POINTS), "steel", "insulated mounting point"),
        (f"Nylon M4 spacer, {MOUNT_SPACER_L} mm, floor to bracket", len(MOUNT_POINTS), "NYLON",
         "design section 4 item 3: the box reaches ground only through J56 and NT3"),
        ("Nylon M4 shoulder washer in the bracket", len(MOUNT_POINTS), "NYLON", "as above"),
        ("M4 screw, bracket to floor nut", len(MOUNT_POINTS), "steel", "isolated from the bracket by the shoulder"),
    ]
    return [{"item": a, "qty": b, "material": c, "why": d} for a, b, c, d in rows]


def _refkey(r: str):
    m = re.match(r"([A-Z]+)(\d+)", r)
    return (m.group(1), int(m.group(2))) if m else (r, 0)


# ---------------------------------------------------------------------------------------------
# Drawing primitives, shared by the DXF and the PDF
# ---------------------------------------------------------------------------------------------
def primitives(f: Feature) -> list[tuple]:
    """('line', u1, v1, u2, v2) | ('circle', cu, cv, r) | ('arc', cu, cv, r, a0, a1) (degrees,
    counter-clockwise from a0 to a1)."""
    s, u, v = f.shape, f.u, f.v
    k = s[0]
    if k == "circle":
        return [("circle", u, v, s[1] / 2)]
    if k in ("rect", "outline"):
        if k == "rect":
            u0, v0, u1, v1 = f.bounds
        else:
            u0, v0, u1, v1 = u, v, u + s[1], v + s[2]
        return [("line", u0, v0, u1, v0), ("line", u1, v0, u1, v1), ("line", u1, v1, u0, v1), ("line", u0, v1, u0, v0)]
    if k == "dhole":
        r, fl = s[1] / 2, s[2]
        a = math.degrees(math.asin(fl / r))
        c = math.sqrt(r * r - fl * fl)
        if s[3] == "top":
            return [("arc", u, v, r, 180 - a, a), ("line", u - c, v + fl, u + c, v + fl)]
        return [("arc", u, v, r, 360 - a, 180 + a), ("line", u - c, v - fl, u + c, v - fl)]
    if k == "ddhole":
        r, h = s[1] / 2, s[2] / 2
        b = math.degrees(math.acos(h / r))
        y = math.sqrt(r * r - h * h)
        return [("arc", u, v, r, b, 180 - b), ("arc", u, v, r, 180 + b, 360 - b),
                ("line", u + h, v - y, u + h, v + y), ("line", u - h, v - y, u - h, v + y)]
    if k == "mdr":
        hw, hh, dx, jr = s[1], s[2], s[3], s[4]
        if dx - jr >= hw:      # the jacksocket holes stand apart
            return primitives(Feature("", "", u, v, ("rect", 2 * hw, 2 * hh))) + [
                ("circle", u - dx, v, jr), ("circle", u + dx, v, jr)]
        assert jr < hh, "a jacksocket hole taller than the opening"
        yi = math.sqrt(jr * jr - (hw - dx) ** 2)
        phi = math.degrees(math.acos((hw - dx) / jr))   # angle at which the circle meets x = hw
        out = [("line", u - hw, v - hh, u + hw, v - hh), ("line", u + hw, v + hh, u - hw, v + hh),
               ("line", u + hw, v - hh, u + hw, v - yi), ("line", u + hw, v + yi, u + hw, v + hh),
               ("line", u - hw, v + hh, u - hw, v + yi), ("line", u - hw, v - yi, u - hw, v - hh),
               ("arc", u + dx, v, jr, 360 - phi, phi), ("arc", u - dx, v, jr, 180 - phi, 180 + phi)]
        return out
    if k == "j19":
        hw, top, xi, xo, z0, z1 = s[1:]
        assert xi < hw < xo and 0.0 < z0 < top < z1, "J19's opening is not the shape drawn here"
        right = [(hw, 0.0), (hw, z0), (xo, z0), (xo, z1), (xi, z1), (xi, top)]
        pts = right + [(-x, y) for x, y in reversed(right)]
        pts = [(u + a, v + b) for a, b in pts]
        return [("line", *pts[i], *pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    raise ValueError(k)


def face_primitives(F: Face) -> list[tuple[str, tuple]]:
    """(layer, primitive) for the face's outline and every feature."""
    out = []
    if F.name not in ("cm5_bracket", "mount_bracket"):
        out += [("OUTLINE", p) for p in primitives(Feature("outline", "", 0.0, 0.0, ("outline", F.width, F.height)))]
    for f in F.features:
        out += [(f.layer, p) for p in primitives(f)]
    return out


# ---------------------------------------------------------------------------------------------
# DXF (AutoCAD R12 ASCII), standard library only
# ---------------------------------------------------------------------------------------------
LAYERS = {"OUTLINE": 7, "CUT": 1, "SUBPLATE": 3, "SUBPLATE_CUT": 4, "POCKET_INNER": 6, "BEND_PART": 5, "NOTES": 8}


def _n(x: float) -> str:
    s = f"{x:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def dxf_text(F: Face, notes: list[str]) -> str:
    """One face as an R12 DXF, millimetres, the face's outside-view frame."""
    o = io.StringIO()

    def g(code, val):
        o.write(f"{code}\n{val}\n")

    g(999, f"wl-sync rev B enclosure: {F.title}. Units: millimetres. Generated by gen_enclosure.py")
    g(0, "SECTION"); g(2, "HEADER"); g(9, "$ACADVER"); g(1, "AC1009")
    g(9, "$EXTMIN"); g(10, _n(-5)); g(20, _n(-5 - 6 * len(notes))); g(30, 0)
    g(9, "$EXTMAX"); g(10, _n(F.width + 5)); g(20, _n(F.height + 5)); g(30, 0)
    g(0, "ENDSEC")
    g(0, "SECTION"); g(2, "TABLES")
    g(0, "TABLE"); g(2, "LTYPE"); g(70, 1)
    g(0, "LTYPE"); g(2, "CONTINUOUS"); g(70, 0); g(3, "Solid line"); g(72, 65); g(73, 0); g(40, 0.0)
    g(0, "ENDTAB")
    g(0, "TABLE"); g(2, "LAYER"); g(70, len(LAYERS))
    for name, colour in LAYERS.items():
        g(0, "LAYER"); g(2, name); g(70, 0); g(62, colour); g(6, "CONTINUOUS")
    g(0, "ENDTAB")
    g(0, "ENDSEC")
    g(0, "SECTION"); g(2, "ENTITIES")
    for layer, p in face_primitives(F):
        if p[0] == "line":
            g(0, "LINE"); g(8, layer)
            g(10, _n(p[1])); g(20, _n(p[2])); g(30, 0); g(11, _n(p[3])); g(21, _n(p[4])); g(31, 0)
        elif p[0] == "circle":
            g(0, "CIRCLE"); g(8, layer); g(10, _n(p[1])); g(20, _n(p[2])); g(30, 0); g(40, _n(p[3]))
        else:
            g(0, "ARC"); g(8, layer); g(10, _n(p[1])); g(20, _n(p[2])); g(30, 0); g(40, _n(p[3]))
            g(50, _n(p[4] % 360)); g(51, _n(p[5] % 360))
    for i, line in enumerate(notes):
        g(0, "TEXT"); g(8, "NOTES"); g(10, 0); g(20, _n(-6 - 6 * i)); g(30, 0); g(40, 3.5); g(1, _ascii(line))
    g(0, "ENDSEC")
    g(0, "EOF")
    return o.getvalue()


def _ascii(s: str) -> str:
    return (s.replace("×", "x").replace("–", "-").replace("—", "-").replace("°", " deg")
            .replace("≤", "<=").replace("ü", "u").encode("ascii", "replace").decode())


# ---------------------------------------------------------------------------------------------
# PDF, standard library only: A3 landscape pages of lines, arcs and Helvetica text
# ---------------------------------------------------------------------------------------------
PT = 72 / 25.4
PAGE_W, PAGE_H = 420 * PT, 297 * PT
# Westerberg Lab colours (wl-style BRAND.md section 2), on white paper
INK = (0x16, 0x20, 0x2E)        # body ink
QUIET = (0x55, 0x60, 0x6F)      # captions, metadata
TEAL = (0x0A, 0x6E, 0x6B)       # signal teal, on paper
HAIR = (0x88, 0x94, 0xA6)       # rules only
MAGENTA = (0xC9, 0x18, 0x7B)    # the one accent: the insulated parts' layers
LAYER_COLOUR = {"OUTLINE": INK, "CUT": INK, "SUBPLATE": TEAL, "SUBPLATE_CUT": TEAL, "POCKET_INNER": MAGENTA,
                "BEND_PART": HAIR, "NOTES": QUIET}


def _rgb(c) -> str:
    return " ".join(_n(x / 255) for x in c)


def _pdf_str(s: str) -> str:
    return _ascii(s).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class Page:
    def __init__(self):
        self.ops: list[str] = []

    def text(self, x: float, y: float, s: str, size: float = 9.0, colour=INK):
        self.ops.append(f"BT {_rgb(colour)} rg /F1 {_n(size)} Tf {_n(x)} {_n(y)} Td ({_pdf_str(s)}) Tj ET")

    def lines(self, pts_list, colour=INK, width=0.5):
        self.ops.append(f"{_rgb(colour)} RG {_n(width)} w")
        for pts in pts_list:
            self.ops.append(" ".join(f"{_n(x)} {_n(y)} {'m' if i == 0 else 'l'}" for i, (x, y) in enumerate(pts)) + " S")


def draw_face(F: Face, notes: list[str]) -> Page:
    pg = Page()
    margin = 15 * PT
    top_band, bottom_band = 20 * PT, (14 + 4.2 * len(notes)) * PT
    s = min((PAGE_W - 2 * margin) / F.width, (PAGE_H - top_band - bottom_band - margin) / F.height)
    ox = (PAGE_W - F.width * s) / 2
    oy = bottom_band + (PAGE_H - top_band - bottom_band - F.height * s) / 2
    pg.text(margin, PAGE_H - 12 * PT, F.title, 13, INK)
    pg.text(margin, PAGE_H - 17 * PT, f"{F.width:.2f} x {F.height:.2f} mm. Drawn at {s / PT:.3f}:1, NOT for "
            "measurement: cut from the DXF.", 8, QUIET)
    by_colour: dict[tuple, list] = {}
    for layer, p in face_primitives(F):
        if p[0] == "line":
            pts = [(p[1], p[2]), (p[3], p[4])]
        else:
            a0, a1 = (0.0, 360.0) if p[0] == "circle" else (p[4], p[5])
            if p[0] == "arc" and a1 <= a0:
                a1 += 360
            n = max(8, int((a1 - a0) / 6))
            pts = [(p[1] + p[3] * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                    p[2] + p[3] * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        by_colour.setdefault(LAYER_COLOUR[layer], []).append([(ox + x * s, oy + y * s) for x, y in pts])
    for colour, pl in by_colour.items():
        pg.lines(pl, colour, 0.5)
    for f in F.features:
        if f.kind in ("vent", "subplate", "corner_screw", "lid_screw", "plate_screw", "bnc_hole", "j19_pocket",
                      "outline_web", "outline_tab"):
            continue
        b = f.bounds
        pg.text(ox + b[0] * s, oy + b[3] * s + 2, f.ref, 6, QUIET)
    for i, line in enumerate(notes):
        pg.text(margin, bottom_band - (10 + 4.2 * i) * PT, line, 7.5, QUIET)
    return pg


def text_page(title: str, lines: list[str]) -> list[Page]:
    pages = []
    per = 62
    for k in range(0, max(1, len(lines)), per):
        pg = Page()
        pg.text(15 * PT, PAGE_H - 12 * PT, title + (" (continued)" if k else ""), 13, INK)
        for i, line in enumerate(lines[k:k + per]):
            pg.text(15 * PT, PAGE_H - (22 + 4.2 * i) * PT, line, 7.5, INK if not line.startswith("  ") else QUIET)
        pages.append(pg)
    return pages


def pdf_bytes(pages: list[Page]) -> bytes:
    objs: list[bytes] = []
    n_pages = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n_pages))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    for i, pg in enumerate(pages):
        content = "\n".join(pg.ops).encode()
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_n(PAGE_W)} {_n(PAGE_H)}] "
                    f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>".encode())
        objs.append(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, ob in enumerate(objs):
        offsets.append(len(out))
        out += f"{i + 1} 0 obj\n".encode() + ob + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# ---------------------------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------------------------
FACE_FILES = ["front", "back", "lid", "floor", "left", "right", "cm5_bracket", "mount_bracket"]


def summary_lines(E: dict) -> list[str]:
    o, c, fr, h = E["outer"], E["checks"], E["frame"], E["heights"]
    L = [
        f"Board {E['board']['W']} x {E['board']['H']} mm, {E['board']['pcb_t']} mm thick, read from breakout.kicad_pcb.",
        f"Box outside: {o['width']:.2f} wide x {o['depth']:.2f} deep (over the panels) x {o['height']:.2f} tall, mm; "
        f"{o['depth_over_bnc_jacks']:.1f} deep over the BNC jacks.",
        f"Rack fit: width margin {c['rack_width_margin']:.2f} mm to 445 (break-even at "
        f"{c['wall_allowance_break_even']:.2f} mm a side, this box {fr['allow']:.2f}); "
        f"height margin {c['rack_height_margin']:.2f} mm to 88.9.",
        f"Side gap {fr['side_gap']:.2f} mm = window overhang {fr['overhang']:.2f} + web {SIDE_WEB} + fit {FIT}; "
        f"wall sheet {SHEET_T}.",
        f"Board top {fr['board_top_above_floor']:.3f} mm above the floor's inner face (standoff {STANDOFF}); "
        f"IO Board underside {h['io_underside']:.2f} above the board's top; stack top {h['io_stack_top']:.2f}.",
        f"Vents: {c['side_vent_area']['left']:.0f} mm2 left, {c['side_vent_area']['right']:.0f} mm2 right "
        f"(ruling 87 asks {MIN_VENT_AREA:.0f}); lid {c['lid_vent_area']:.0f} mm2.",
        f"Clearances behind the back panel: M12 flange {c['m12_below_bracket_web']:.2f} below the CM5 bracket's "
        f"web; post's wrench room {c['post_beside_bracket_web']:.2f} beside the web; post's nut "
        f"{c['post_nut_beside_io_board']:.2f} beside the IO Board; mounting points {c['mount_point_to_standoff']:.2f} "
        "from the nearest standoff.",
        f"J19's flange stands {c['j19_flange_proud']:.2f} mm proud of the board edge (its near pin row on the "
        f"board, Wurth's 10.22); air left in its gasket pocket {c['j19_pocket_air']:.2f} mm"
        + (" (NEGATIVE: the panel bears on the gasket)." if c['j19_pocket_air'] < 0 else "."),
        "",
        "Tallest items above the board's top (mm):",
    ]
    for k, v in sorted(h["tallest"].items(), key=lambda kv: -kv[1]):
        L.append(f"  {v:7.2f}  {k}")
    L += ["", "Narrowest aluminium webs between cuts (mm):"]
    for face, ws in c["webs"].items():
        for gap, a, b in ws[:4]:
            L.append(f"  {face:5s} {gap:6.2f}  {a} / {b}")
    L += ["", "UNSOURCED constants (README section 6):"]
    for k, (v, why) in UNSOURCED.items():
        L.append(f"  {k} = {v}: {why}")
    return L


def list_lines(E: dict) -> list[str]:
    L = ["Cutouts, panel connectors (outside view; u from the left edge, v from the box's bottom, mm):"]
    for face in ("front", "back"):
        L.append(f"{face.upper()} (outside-view order):")
        for c in sorted(E["cutouts"][face], key=lambda c: c["u"]):
            hs = "; ".join(f"({h[0]:.2f}, {h[1]:.2f}) {h[2] if isinstance(h[2], str) else h[2]}" for h in c["holes"])
            L.append(f"  {c['ref']:4s} {c['kind']:8s} x={c['x']:.2f} u={c['u']:.2f}  {hs}")
    L += ["", "CM5 IO Board ports (back):"]
    for k, p in E["ports"].items():
        L.append(f"  {k:12s} x={p['x']:.2f} u={p['u']:.2f} v={p['v']:.2f}")
    L += ["", "Shell insulation:"]
    for r in E["insulation"]:
        L.append(f"  {r['ref']:16s} {r['method']}")
    L += ["", "Hardware:"]
    for r in E["hardware"]:
        L.append(f"  {r['qty']:3d} x {r['item']} [{r['material']}] {r['why']}")
    return L


def face_notes(E: dict, name: str) -> list[str]:
    n = {
        "front": ["Layers: CUT through the aluminium; SUBPLATE / SUBPLATE_CUT the G-10 plates and their D-holes "
                  "(flat 5.56 from centre, R10); NOTES.",
                  "BNC D-holes are in the plates, NOT the aluminium (R7, R8). LED windows take clear inserts."],
        "back": ["Mirrored: seen from behind. POCKET_INNER is milled 0.5 deep in the INNER face (J19's gasket).",
                 "CM5 port cutouts: positions from [cm5_io_board]; sizes and heights UNSOURCED - measure first.",
                 "M12 anti-rotation pin radius UNSOURCED: confirm from Phoenix 1551833's drilling diagram."],
        "lid": ["Vents over the CM5 (exhaust). LED windows over D40-D43, D47, D48 take clear inserts."],
        "floor": ["Seen from inside. Standoff holes from the board's H3-H10 and J56; M1-M4 flush M4 clinch nuts."],
        "left": ["Vents only (exhaust, CM5 side)."],
        "right": ["Vents only (intake, analog side)."],
        "cm5_bracket": ["Nominal flat pattern: the shop applies its own bend deduction. Tab holes 8.0 mm from the "
                        "panel's inner face after bending ([cm5_io_board])."],
        "mount_bracket": ["Box to bracket: M4 screw, nylon shoulder washer, nylon spacer, flush nut in the floor."],
    }
    return n[name]


def write(out: Path, E: dict | None = None) -> dict:
    E = build() if E is None else E
    out.mkdir(parents=True, exist_ok=True)
    pages = text_page("wl-sync rev B breakout enclosure: summary", summary_lines(E))
    for name in FACE_FILES:
        F = E["faces"][name]
        notes = face_notes(E, name)
        (out / f"{name}.dxf").write_text(dxf_text(F, notes))
        pages.append(draw_face(F, notes))
    pages += text_page("Cutouts, insulation and hardware", list_lines(E))
    (out / "enclosure.pdf").write_bytes(pdf_bytes(pages))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["face", "kind", "ref", "u_mm", "v_mm", "shape", "layer", "note"])
    for name in FACE_FILES:
        for f in E["faces"][name].features:
            w.writerow([name, f.kind, f.ref, _n(f.u), _n(f.v), " ".join(str(_n(x)) if isinstance(x, float) else str(x)
                                                                      for x in f.shape), f.layer, _ascii(f.note)])
    (out / "cutouts.csv").write_text(buf.getvalue())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["qty", "item", "material", "why"])
    for r in E["hardware"]:
        w.writerow([r["qty"], _ascii(r["item"]), r["material"], _ascii(r["why"])])
    w.writerow([])
    w.writerow(["shell", "ref", "method", ""])
    for r in E["insulation"]:
        w.writerow(["insulation", r["ref"], _ascii(r["method"]), ""])
    (out / "hardware.csv").write_text(buf.getvalue())
    return E


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    a = ap.parse_args(argv)
    E = write(a.out)
    for line in summary_lines(E)[:6]:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
