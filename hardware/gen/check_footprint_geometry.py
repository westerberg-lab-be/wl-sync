"""Parametric footprint-geometry checks -- audit step 5's own row in
`hardware/breakout/parametric-audit.md` §5 ("Footprint axis orientation against the face
each connector is assigned to", F6), plus the MDR68 and dual-BNC rebuilds.

WHY THIS FILE EXISTS AND WHY IT IS DIFFERENT FROM EVERY OTHER CHECKER HERE.

Every other checker in this directory asks a question the netlist can answer. This one asks
questions the netlist **structurally cannot**: a footprint with the wrong drill, the wrong
pitch, or an axis pointing at the chassis lid produces a perfectly clean netlist, passes
ERC, and passes all 120 tests. That is not hypothetical on this project -- `build_minidin()`
once shipped an even contact ring where the manufacturer's diagrams show a clustered layout,
"a real topology defect that would very likely fail to mate as fabbed"
(`gen_wl_sync_footprints.py`'s own docstring). It was caught in review, by a person, because
no tool in this toolchain read footprint geometry at all.

`check_breakout_analog_frontend_netlist.py`'s own `verify_footprint_pad_adjacency()` is the
precedent -- it reads the real `.kicad_mod` from disk rather than trusting the generator that
wrote it. This file generalises that discipline to the connectors.

WHAT IT READS. The real `.kicad_mod` files on disk (via `kicad_pcb.extract_footprint()`, the
same reader KiCad's own placement path uses) and the limits in
`hardware/datasheet-params.toml` -- never a number re-typed here. A datasheet revision is a
one-line change there that propagates into these assertions, exactly as every parametric
check on this board already works.

It also reads the netlist, but only to answer "which footprint is each connector actually
assigned?" -- the geometry claims themselves are made against the library masters.

THE F6 CHECK, AND WHY IT IS EXPRESSED AS A DRILL LIMIT. A footprint cannot encode an axis
directly. What it *can* encode -- and what `BNC_PanelMountable_Vertical` encoded -- is a
9.65 mm barrel pass-through hole, which exists only because the connector's axis is
perpendicular to the board and the barrel goes *through* it. A right-angle part has contact-
sized drills and nothing else. So "no panel connector may have a signal pad drilled larger
than a contact" is the executable form of "no panel connector's axis points at the lid", and
it is the form that would have caught F6 on the day it was introduced.

Regenerate the netlist this reads via:
    kicad-cli sch export netlist --format kicadsexpr -o hardware/breakout/breakout.net \\
        hardware/breakout/breakout.kicad_sch

Usage:
    python3 hardware/gen/check_footprint_geometry.py [path/to/breakout.net]

With no argument it reads the repository's hardware/breakout/breakout.net. (Until 2026-12-19 it
read /tmp/breakout.net, a copy nothing kept current: a stale one there made the checker fail on
parts the stale copy did not have, while the same checker passed on the repository's netlist.)

Exits 0 and prints a summary if every check (including the self-tests) passes; exits 1 with
a description of the first failure otherwise.
"""
from __future__ import annotations

import math
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_mule_netlist import CheckFailure, check, parse_component_values, parse_netlist  # noqa: E402
from kicad_pcb import (  # noqa: E402
    LOCAL_FPROOT,
    _child_tag,
    _find_balanced,
    _split_children,
    extract_footprint,
)

DEFAULT_NET_PATH = Path(__file__).resolve().parent.parent / "breakout" / "breakout.net"
PARAMS_PATH = Path(__file__).resolve().parent.parent / "datasheet-params.toml"

# A panel connector's contacts are contact-sized. Anything materially larger is a barrel
# pass-through, i.e. an axis perpendicular to the board -- finding F6's own signature. The
# largest legitimate NUMBERED contact drill on this board is the dual BNC's 2.01 mm ground
# terminal; 3.0 mm leaves headroom for a larger contact without admitting a 9.65 mm barrel.
MAX_PANEL_CONTACT_DRILL_MM = 3.0

# Footprints that must NOT exist on disk any more, with the reason, so a re-add is loud.
RETIRED_FOOTPRINTS = {
    "M12A_5_Panel": (
        "ruling R1: the Phoenix 1551833 is a PANEL-mount part with flying leads, not a "
        "board-mount one. The board carries a 5-way header instead and this custom "
        "footprint was deleted -- see hardware/breakout/parametric-audit.md's R1 entry."
    ),
}


# ---------------------------------------------------------------------------
# Pad geometry reader -- richer than kicad_pcb.footprint_pads(), which returns
# positions only. Drill and size are exactly what this file exists to assert on.
# ---------------------------------------------------------------------------
_PAD_HEAD_RE = re.compile(r'^\(pad\s+"([^"]*)"\s+(\S+)\s+(\S+)')
_AT_RE = re.compile(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)")
_SIZE_RE = re.compile(r"\(size\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
_DRILL_RE = re.compile(r"\(drill\s+(?:oval\s+(-?[\d.]+)\s+(-?[\d.]+)|(-?[\d.]+))")


class Pad:
    __slots__ = ("number", "kind", "shape", "x", "y", "w", "h", "drill")

    def __init__(self, number, kind, shape, x, y, w, h, drill):
        self.number, self.kind, self.shape = number, kind, shape
        self.x, self.y, self.w, self.h, self.drill = x, y, w, h, drill

    @property
    def numbered(self) -> bool:
        return self.number != ""

    def __repr__(self) -> str:
        return f"Pad({self.number!r},{self.kind},at=({self.x},{self.y}),drill={self.drill})"


def footprint_pad_geometry(libname: str, modname: str) -> list[Pad]:
    """Every pad in a library master, with its drill and size -- the properties this file
    asserts on and `kicad_pcb.footprint_pads()` deliberately does not carry."""
    pads: list[Pad] = []
    for child in _split_children(extract_footprint(libname, modname)):
        if _child_tag(child) != "pad":
            continue
        head = _PAD_HEAD_RE.match(child)
        check(head is not None, f"{libname}:{modname}: malformed pad block: {child[:60]!r}")
        at = _AT_RE.search(child)
        size = _SIZE_RE.search(child)
        drill = _DRILL_RE.search(child)
        check(at is not None and size is not None, f"{libname}:{modname}: pad missing at/size")
        d = None
        if drill:
            d = float(drill.group(3)) if drill.group(3) else float(drill.group(1))
        pads.append(
            Pad(
                head.group(1), head.group(2), head.group(3),
                float(at.group(1)), float(at.group(2)),
                float(size.group(1)), float(size.group(2)), d,
            )
        )
    return pads


def footprint_descr(libname: str, modname: str) -> str:
    m = re.search(r'\(descr\s+"((?:[^"\\]|\\.)*)"', extract_footprint(libname, modname))
    return m.group(1) if m else ""


def footprint_layer_extent(libname: str, modname: str, layer: str):
    """(min_x, min_y, max_x, max_y) of every graphic drawn on `layer`, or None."""
    xs: list[float] = []
    ys: list[float] = []
    coord = re.compile(r"\((?:start|end|center|xy)\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
    for child in _split_children(extract_footprint(libname, modname)):
        if _child_tag(child) not in ("fp_line", "fp_rect", "fp_circle", "fp_poly", "fp_arc"):
            continue
        if f'"{layer}"' not in child:
            continue
        for m in coord.finditer(child):
            xs.append(float(m.group(1)))
            ys.append(float(m.group(2)))
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def load_params() -> dict:
    with PARAMS_PATH.open("rb") as fh:
        return tomllib.load(fh)


def netlist_footprints(text: str) -> dict[str, str]:
    """{reference: footprint} straight out of the exported netlist."""
    out: dict[str, str] = {}
    for m in re.finditer(
        r'\(comp\s*\(ref "([^"]+)"\)\s*\(value "(?:[^"\\]|\\.)*"\)\s*\(footprint "([^"]*)"\)',
        text, re.S,
    ):
        out[m.group(1)] = m.group(2)
    return out


def _approx(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


# ---------------------------------------------------------------------------
# 1. Retired footprints must be gone from disk AND unreferenced
# ---------------------------------------------------------------------------
def verify_retired_footprints(footprints: dict[str, str]) -> str:
    for mod, reason in RETIRED_FOOTPRINTS.items():
        path = LOCAL_FPROOT / "wl-sync.pretty" / f"{mod}.kicad_mod"
        check(not path.exists(), f"{mod}.kicad_mod is back on disk at {path}. It was deleted: {reason}")
        users = sorted(r for r, fp in footprints.items() if fp.endswith(f":{mod}"))
        check(not users, f"{users} still reference the retired footprint {mod!r}. {reason}")
    return f"Retired footprints: {len(RETIRED_FOOTPRINTS)} gone from disk and unreferenced ({', '.join(RETIRED_FOOTPRINTS)})."


# ---------------------------------------------------------------------------
# 2. F6 -- no panel connector may carry a barrel pass-through drill
# ---------------------------------------------------------------------------
def verify_no_perpendicular_axis_panel_connectors(footprints: dict[str, str]) -> str:
    """A panel connector's numbered pads are contacts. A drill materially larger than a
    contact is a barrel passing THROUGH the board, which is only ever true when the
    connector's axis is perpendicular to it -- finding F6 exactly.

    Stated over every connector on the board rather than over the 31 BNCs by name, which is
    the lesson M3 taught: it named six bare panel outputs and there were eleven. A check
    stated over the population finds the members its author did not know about.
    """
    offenders: list[tuple[str, str, str, float]] = []
    inspected = 0
    contacts_seen = 0
    for ref, fp in sorted(footprints.items()):
        if not ref.startswith("J") or ":" not in fp:
            continue
        lib, mod = fp.split(":", 1)
        if lib == "MountingHole":
            continue  # a mounting hole IS a big hole; it carries no connector axis
        try:
            pads = footprint_pad_geometry(lib, mod)
        except (AssertionError, FileNotFoundError):
            continue
        inspected += 1
        for p in pads:
            # Only a NUMERIC pad number is a signal contact. A D-sub's "SH" shell pads and
            # any unnumbered mechanical pad are legitimately M3-sized and say nothing about
            # which way the connector points -- excluding them is what keeps this check
            # specific to the F6 signature rather than to "large hole".
            if not p.number.isdigit() or p.drill is None:
                continue
            contacts_seen += 1
            if p.drill > MAX_PANEL_CONTACT_DRILL_MM:
                offenders.append((ref, mod, p.number, p.drill))
    check(inspected >= 20, f"self-integrity: only {inspected} connector footprints resolved -- expected the board's full J population")
    check(contacts_seen >= 200, f"self-integrity: only {contacts_seen} numbered contacts inspected -- this check would be near-vacuous")
    check(
        not offenders,
        f"{len(offenders)} connector pad(s) are drilled larger than "
        f"{MAX_PANEL_CONTACT_DRILL_MM} mm, the signature of a connector whose axis is "
        f"PERPENDICULAR to the board (finding F6 -- a barrel passing through it, pointing "
        f"at the chassis lid rather than at the panel): {offenders[:6]}",
    )
    return (
        f"F6 axis check: {inspected} connector footprints inspected, no numbered pad drilled "
        f"over {MAX_PANEL_CONTACT_DRILL_MM} mm (no barrel pass-through, so no connector axis "
        f"perpendicular to the board)."
    )


# ---------------------------------------------------------------------------
# 3. MDR68 -- rebuilt from MH drawing 3700-0121-01 rev 3.0
# ---------------------------------------------------------------------------
MDR68_LIB, MDR68_MOD = "wl-sync", "MDR68_Male_RightAngle"


def verify_mdr68(params: dict) -> str:
    p = params["mdr68"]
    pads = footprint_pad_geometry(MDR68_LIB, MDR68_MOD)
    contacts = [q for q in pads if q.numbered]
    mounts = [q for q in pads if not q.numbered]

    check(len(contacts) == 68, f"MDR68: {len(contacts)} numbered contacts, expected 68")
    check(
        sorted(int(q.number) for q in contacts) == list(range(1, 69)),
        "MDR68: numbered contacts are not exactly 1..68",
    )

    # (a) THE FAB-STOPPER: contact drill.
    want_drill = p["contact_hole_dia_mm"]
    bad = [(q.number, q.drill) for q in contacts if not _approx(q.drill or 0, want_drill, 0.001)]
    check(
        not bad,
        f"MDR68: {len(bad)} contact(s) not drilled {want_drill} mm per "
        f"mdr68.contact_hole_dia_mm -- the pins do not fit: {bad[:6]}",
    )

    # (b) Four staggered rows at the drawing's own row spacing.
    row_offsets = p["row_offsets_from_edge_mm"]
    ys = sorted({round(q.y, 4) for q in contacts})
    check(len(ys) == 4, f"MDR68: contacts occupy {len(ys)} distinct rows, expected 4 (row_offsets_from_edge_mm has {len(row_offsets)} entries)")
    spacings = [round(ys[i + 1] - ys[i], 4) for i in range(3)]
    want_spacing = row_offsets[1]
    check(
        all(_approx(s, want_spacing, 0.001) for s in spacings),
        f"MDR68: row spacings {spacings} -- expected uniform {want_spacing} mm "
        f"(mdr68.row_offsets_from_edge_mm[1]; the alternative reading, four ABSOLUTE "
        f"offsets, would put two rows 0.615 mm apart with {want_drill} mm holes)",
    )
    per_row = {y: [q for q in contacts if _approx(q.y, y, 0.001)] for y in ys}
    sizes = sorted(len(v) for v in per_row.values())
    check(sizes == [17, 17, 17, 17], f"MDR68: contacts per row {sizes}, expected 17 each (68 / 4 rows)")

    # (c) Within-row X pitch is the stagger; the array spans the drawing's own width.
    stagger = p["contact_stagger_mm"]
    for y, members in per_row.items():
        xs = sorted(q.x for q in members)
        gaps = [round(xs[i + 1] - xs[i], 4) for i in range(len(xs) - 1)]
        check(
            all(_approx(g, stagger, 0.002) for g in gaps),
            f"MDR68: row at y={y} has X gaps {sorted(set(gaps))}, expected uniform "
            f"{stagger} mm (mdr68.contact_stagger_mm)",
        )
    all_x = [q.x for q in contacts]
    width = round(max(all_x) - min(all_x), 4)
    check(
        _approx(width, p["contact_array_width_mm"], p["contact_array_tol_mm"]),
        f"MDR68: contact array spans {width} mm, expected {p['contact_array_width_mm']} "
        f"+/- {p['contact_array_tol_mm']} (mdr68.contact_array_width_mm)",
    )

    # (d) Adjacent rows are offset by half the stagger -- what makes an 0.85 mm drill
    #     manufacturable at a 1.27 mm mating pitch in the first place.
    #
    #     Phase is computed as an INTEGER index on the 1.27 mm mating grid, not as a float
    #     modulo. `x % stagger` on this geometry returns 0.0 and 2.5399999999999996 for the
    #     same phase depending on the accumulated error in x, so a modulo-based version of
    #     this check reports two phases where there is one. Found by it failing on a
    #     footprint that was correct.
    pitch = p["contact_pitch_mm"]
    x0 = min(all_x)

    def _grid_index(x: float) -> int:
        k = (x - x0) / pitch
        check(
            abs(k - round(k)) < 0.02,
            f"MDR68: contact at x={x} is not on the {pitch} mm mating grid (index {k:.4f})",
        )
        return round(k)

    row_phase: dict[float, int] = {}
    for y, members in per_row.items():
        phases_here = {_grid_index(q.x) % 2 for q in members}
        check(len(phases_here) == 1, f"MDR68: row at y={y} mixes X phases {phases_here} -- every contact in a tail row must sit on one phase of the {pitch} mm grid")
        row_phase[y] = next(iter(phases_here))
    check(
        sorted(row_phase.values()) == [0, 0, 1, 1],
        f"MDR68: tail-row X phases {[row_phase[y] for y in ys]}, expected two rows on each "
        f"phase of the {pitch} mm mating grid (mdr68.contact_pitch_mm) -- the stagger that "
        f"makes {want_drill} mm drills fit at a {pitch} mm mating pitch",
    )

    # (e) Nearest-neighbour clearance actually survives the drill.
    pts = [(q.x, q.y) for q in contacts]
    nearest = min(
        math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:]
    )
    max_pad = max(max(q.w, q.h) for q in contacts)
    check(
        nearest - max_pad > 0.15,
        f"MDR68: nearest contact centres are {nearest:.3f} mm apart with {max_pad} mm "
        f"pads -- only {nearest - max_pad:.3f} mm of copper between lands",
    )

    # (f) Mounting holes -- the drawing dimensions both diameter and span.
    check(len(mounts) == 2, f"MDR68: {len(mounts)} unnumbered mounting holes, expected 2")
    md = [q.drill for q in mounts]
    check(
        all(_approx(d or 0, p["mounting_hole_dia_mm"], 0.01) for d in md),
        f"MDR68: mounting hole drills {md}, expected {p['mounting_hole_dia_mm']} mm "
        f"(mdr68.mounting_hole_dia_mm)",
    )
    span = round(abs(mounts[0].x - mounts[1].x), 4)
    check(
        _approx(span, p["mounting_hole_span_mm"], 0.02),
        f"MDR68: mounting hole span {span} mm, expected {p['mounting_hole_span_mm']} mm "
        f"(mdr68.mounting_hole_span_mm)",
    )

    # (g) The tail map and the handedness, as read from the drawing on 2026-11-20 (ruling
    #     R46; hardware/datasheet-params.toml [mdr68], hardware/breakout/d3-panel-thickness.md).
    #     Until then this asserted only that a "PIN MAP UNVERIFIED" note was present.
    by_num = {int(q.number): q for q in contacts}
    want_rows = {
        ys[0]: list(range(36, 69, 2)), ys[1]: list(range(35, 68, 2)),
        ys[2]: list(range(2, 35, 2)), ys[3]: list(range(1, 34, 2)),
    }
    check(p["tail_rows_from_edge"] == "B_even,B_odd,A_even,A_odd",
          "MDR68: datasheet-params.toml no longer records the drawing's tail-row map")
    for y, want in want_rows.items():
        got = sorted(n for n, q in by_num.items() if _approx(q.y, y, 0.001))
        check(got == want,
              f"MDR68: the tail row at y={y} holds contacts {got[:4]}.., the drawing puts "
              f"{want[:4]}.. there (PCB Layout (B): rows from the PCB edge inward are "
              f"36..68 even, 35..67 odd, 2..34 even, 1..33 odd)")
    check(
        _approx(ys[0], p["row_offsets_from_edge_mm"][0], 0.001),
        f"MDR68: the first tail row is at y={ys[0]}, not {p['row_offsets_from_edge_mm'][0]} "
        f"mm from y=0, which is the PCB EDGE on the drawing",
    )
    # Handedness. y grows away from the edge, so the footprint is the drawing's
    # component-side view with the edge up, and contact 1 must be at the RIGHT (larger x).
    check(
        by_num[1].x > by_num[34].x and _approx(by_num[1].x - by_num[34].x, 33 * pitch, 0.001),
        "MDR68: contact 1 is not at the right-hand end of its row with the PCB edge up -- "
        "the footprint is the mirror image of the drawing's PCB Layout (B)",
    )
    check(
        _approx(by_num[35].x, by_num[1].x, 0.001) and _approx(by_num[68].x, by_num[34].x, 0.001),
        "MDR68: contact 35 is not behind contact 1, or 68 not behind 34 (front view)",
    )
    # Boardlock holes on the second tail row's line.
    check(
        all(_approx(q.y, ys[1], 0.001) for q in mounts),
        f"MDR68: boardlock holes at y={[q.y for q in mounts]}, the drawing draws them on "
        f"the second tail row's line, y={ys[1]}",
    )
    descr = footprint_descr(MDR68_LIB, MDR68_MOD)
    check(
        "PIN MAP READ FROM THE DRAWING" in descr and "PCB EDGE" in descr,
        "MDR68: the footprint's descr no longer says where its pin map and datum come from",
    )
    return (
        f"MDR68 (MH 3700-0121-01 rev 3.0): 68 contacts, {want_drill} mm drill, 4 rows at "
        f"{want_spacing} mm x 17, {stagger} mm within-row pitch on two {pitch} mm phases, "
        f"array {width} mm, 2 mounting holes {p['mounting_hole_dia_mm']} mm at {span} mm, "
        f"{nearest - max_pad:.2f} mm minimum copper gap, tail map and handedness as the drawing."
    )


# ---------------------------------------------------------------------------
# 4. Dual BNC -- built from Amphenol customer outline drawing 31-6575 rev A
# ---------------------------------------------------------------------------
BNC_LIB, BNC_MOD = "wl-sync", "BNC_Dual_RA_Isolated"


def verify_bnc_dual(params: dict) -> str:
    """The four signal tails must stay four INDEPENDENT pads.

    That is the assertion this whole footprint exists for. KiCad ships two footprints with
    this identical 6-hole pattern -- `BNC_Amphenol_031-6575_Horizontal` and
    `BNC_Win_364A2x95_Horizontal` -- and they differ in exactly one way: the Winchester one
    numbers four of its pads "3", commoning both shells with the ground terminals, because
    it models a FRONT-isolated part. The 031-6575 is INDEPENDENTLY isolated
    (`bnc_dual_isolated.note`), and ten channels on this board carry a separately-routed
    shield per connector (A_PD1_SHLD, A_MIC_SHLD, A_MISC1_SHLD and friends), each landing
    on its own resistor position.

    Adopting the Winchester numbering would short those shields together in pairs and
    produce a completely clean netlist while doing it. Hence this check.
    """
    p = params["bnc_dual_isolated"]
    pads = footprint_pad_geometry(BNC_LIB, BNC_MOD)
    signal = [q for q in pads if q.numbered]
    ground = [q for q in pads if not q.numbered]

    # (a) Four independent signal pads -- NOT three, and not four sharing numbers.
    check(
        len(signal) == p["pcb_signal_hole_count"],
        f"BNC dual: {len(signal)} numbered signal pads, expected {p['pcb_signal_hole_count']} "
        f"(bnc_dual_isolated.pcb_signal_hole_count)",
    )
    numbers = sorted(q.number for q in signal)
    check(
        numbers == ["1", "2", "3", "4"],
        f"BNC dual: signal pad numbers {numbers}, expected four DISTINCT pads 1-4. Repeated "
        f"numbers would common two shells -- the BNC_Win_364A2x95_Horizontal topology, which "
        f"models a FRONT-isolated part, not the independently-isolated 031-6575 this board "
        f"needs for its per-connector shields.",
    )
    bad = [(q.number, q.drill) for q in signal if not _approx(q.drill or 0, p["pcb_signal_hole_dia_mm"], 0.001)]
    check(not bad, f"BNC dual: signal pads not drilled {p['pcb_signal_hole_dia_mm']} mm: {bad}")

    # (b) Two ground/retention terminals, symmetric about the centreline.
    check(
        len(ground) == p["pcb_ground_hole_count"],
        f"BNC dual: {len(ground)} ground/retention terminals, expected {p['pcb_ground_hole_count']}",
    )
    gbad = [q.drill for q in ground if not _approx(q.drill or 0, p["pcb_ground_hole_dia_mm"], 0.001)]
    check(not gbad, f"BNC dual: ground terminals not drilled {p['pcb_ground_hole_dia_mm']} mm: {gbad}")
    gy = {round(q.y, 4) for q in ground}
    check(
        len(gy) == 1,
        f"BNC dual: the two ground terminals sit at different Y {sorted(gy)} -- they must be "
        f"symmetric. KiCad's own BNC_Amphenol_031-6575_Horizontal has them at -8.89 and "
        f"-8.79, a 0.1 mm asymmetry this footprint deliberately does not reproduce.",
    )
    gx = sorted(round(q.x, 4) for q in ground)
    check(
        _approx(gx[0], -gx[1], 0.001),
        f"BNC dual: ground terminals not symmetric in X: {gx}",
    )

    # (c) Every spacing the drawing dimensions must appear in the real geometry.
    want = sorted(p["pcb_spacings_mm"])
    sig_by = {q.number: q for q in signal}
    present = {
        round(abs(gx[1] - gx[0]), 4),                                   # ground to ground
        round(abs(sig_by["4"].x - sig_by["2"].x), 4),                   # shell to shell
        round(abs(sig_by["1"].x - sig_by["2"].x), 4),                   # centre to shell
        round(abs(sig_by["3"].y - ground[0].y), 4),                     # signal row to ground row
    }
    missing = [s for s in want if not any(_approx(s, q, 0.002) for q in present)]
    check(
        not missing,
        f"BNC dual: drawing spacings {missing} absent from the footprint (found {sorted(present)}) "
        f"-- bnc_dual_isolated.pcb_spacings_mm",
    )

    # (d) Body envelope -- the Amphenol drawing's, NOT the Winchester part's 15.0 x 39.1.
    fab = footprint_layer_extent(BNC_LIB, BNC_MOD, "F.Fab")
    check(fab is not None, "BNC dual: no F.Fab body outline drawn")
    w, d = round(fab[2] - fab[0], 3), round(fab[3] - fab[1], 3)
    check(
        _approx(w, p["body_width_mm"], 0.05) and _approx(d, p["body_depth_mm"], 0.05),
        f"BNC dual: body outline {w} x {d} mm, expected {p['body_width_mm']} x "
        f"{p['body_depth_mm']} (bnc_dual_isolated.body_width_mm/body_depth_mm). "
        f"BNC_Win_364A2x95_Horizontal draws 15.00 x 39.10 -- a different manufacturer's "
        f"body, which is why its outline was not copied.",
    )

    # (e) F6 itself: nothing here may be a barrel pass-through.
    biggest = max(q.drill or 0 for q in pads)
    check(
        biggest <= MAX_PANEL_CONTACT_DRILL_MM,
        f"BNC dual: largest drill {biggest} mm exceeds {MAX_PANEL_CONTACT_DRILL_MM} mm -- "
        f"this is supposed to be the RIGHT-ANGLE part that fixes F6",
    )
    return (
        f"BNC dual (Amphenol 031-6575 rev A): 4 independent signal pads 1-4 at "
        f"{p['pcb_signal_hole_dia_mm']} mm, 2 symmetric ground terminals at "
        f"{p['pcb_ground_hole_dia_mm']} mm, all {len(want)} drawing spacings present, body "
        f"{w} x {d} mm, largest drill {biggest} mm (right-angle, no barrel pass-through)."
    )


# ---------------------------------------------------------------------------
# Self-tests -- every assertion above needs one proving it fires.
# ---------------------------------------------------------------------------
DSUB37_LIB = "wl-sync"
DSUB37_STOCK = ("DSUB-37_Pins_Horizontal_P2.77x2.84mm_EdgePinOffset9.90mm_Housed_"
                "MountingHolesOffset11.32mm")


def verify_dsub37(params: dict, footprints: dict[str, str]) -> str:
    """J19 (Wurth 618037231421, ruling 156, the user's R38 of 2026-12-13): the project copy
    of KiCad's stock DB37 must hold the drill datasheet-params.toml records for its 37
    contacts, no smaller than Wurth's recommended hole, in the stock 1.6 mm pads, and keep
    its two 3.2 mm harpoon holes and its pad positions exactly as the stock part has them;
    and the netlist must place that copy, not the stock part with its 1.0 mm holes."""
    w = params["wurth_618037231421"]
    drill = w["board_pin_drill_mm"]
    mod = f"{DSUB37_STOCK}_Drill{drill:g}mm"
    placed = sorted(r for r, fp in footprints.items() if "DSUB-37" in fp)
    check(placed and all(footprints[r] == f"{DSUB37_LIB}:{mod}" for r in placed),
          f"DB37: the netlist places {[footprints[r] for r in placed]}, not {DSUB37_LIB}:{mod}")
    check(drill >= w["recommended_pin_hole_mm"],
          f"DB37: the board's drill {drill} is under Wurth's recommended "
          f"{w['recommended_pin_hole_mm']}")
    ours = footprint_pad_geometry(DSUB37_LIB, mod)
    stock = footprint_pad_geometry("Connector_Dsub", DSUB37_STOCK)
    contacts = [p for p in ours if p.number.isdigit()]
    harpoons = [p for p in ours if p.number == "SH"]
    check(sorted(int(p.number) for p in contacts) == list(range(1, 38)),
          f"DB37: contacts {sorted(p.number for p in contacts)}, expected 1 to 37")
    bad = [p for p in contacts if not (_approx(p.drill, drill, 1e-6)
                                       and _approx(p.w, 1.6, 1e-6) and _approx(p.h, 1.6, 1e-6))]
    check(not bad, f"DB37: contact holes not {drill} mm in 1.6 mm pads: {bad[:3]}")
    check(len(harpoons) == 2 and all(_approx(p.drill, w["harpoon_hole_mm"], 1e-6)
                                     for p in harpoons),
          f"DB37: harpoon holes {harpoons}, expected two of {w['harpoon_hole_mm']} mm")
    check(sorted((p.number, p.x, p.y) for p in ours) == sorted((p.number, p.x, p.y) for p in stock),
          "DB37: a pad has moved from the stock footprint's position")
    return (f"DB37 (Wurth 618037231421, ruling 156): {DSUB37_LIB}:{mod} on {', '.join(placed)}, "
            f"37 contacts at {drill:g} mm in 1.6 mm pads (Wurth recommends "
            f"{w['recommended_pin_hole_mm']:g}), 2 harpoon holes {w['harpoon_hole_mm']:g} mm, "
            f"pad positions as KiCad's stock part.")


def self_test_dsub37_drill(params: dict, footprints: dict[str, str]) -> str:
    """Restore the stock 1.0 mm hole on one contact and confirm verify_dsub37() rejects it."""
    import kicad_pcb

    mod = f"{DSUB37_STOCK}_Drill{params['wurth_618037231421']['board_pin_drill_mm']:g}mm"
    key = f"{DSUB37_LIB}:{mod}"
    good = extract_footprint(DSUB37_LIB, mod)
    kicad_pcb._FOOTPRINT_CACHE[key] = _corrupt_pad(good, "20", "drill", "1")
    try:
        verify_dsub37(params, footprints)
    except CheckFailure as e:
        check("contact holes not" in str(e), f"self-test 'dsub37 drill': wrong failure: {e}")
        return str(e)
    finally:
        kicad_pcb._FOOTPRINT_CACHE[key] = good
    raise CheckFailure("self-test 'dsub37 drill' did NOT raise -- the drill assertion is vacuous")


def _corrupt_pad(text: str, pad_number: str, field: str, new: str) -> str:
    """Rewrite one field of one numbered pad in a footprint's raw text."""
    start = text.find(f'(pad "{pad_number}"')
    assert start != -1, f"self-test setup: pad {pad_number!r} not found"
    block = _find_balanced(text, start)
    patched = re.sub(rf"\({field}\s+[^)]*\)", f"({field} {new})", block, count=1)
    assert patched != block, f"self-test setup: {field} rewrite changed nothing"
    return text[:start] + patched + text[start + len(block):]


def self_test_mdr68_drill(params: dict) -> str:
    """The fab-stopper's own negative control: restore the as-built 0.5 mm drill and
    confirm verify_mdr68() rejects it. Asserts on the INVARIANT part of the message, not on
    the number -- this project has had two controls rot by quoting a value the change was
    about to move (connector-handoff.md §4)."""
    import kicad_pcb

    key = f"{MDR68_LIB}:{MDR68_MOD}"
    good = extract_footprint(MDR68_LIB, MDR68_MOD)
    kicad_pcb._FOOTPRINT_CACHE[key] = _corrupt_pad(good, "1", "drill", "0.5")
    try:
        verify_mdr68(params)
    except CheckFailure as e:
        check("the pins do not fit" in str(e), f"self-test 'mdr68 drill': wrong failure: {e}")
        return str(e)
    finally:
        kicad_pcb._FOOTPRINT_CACHE[key] = good
    raise CheckFailure("self-test 'mdr68 drill' did NOT raise -- the drill assertion is vacuous")


def self_test_mdr68_row_count(params: dict) -> str:
    """Collapse row 4 onto row 3 and confirm the 4-row assertion fires -- the other half of
    the as-built defect (2 rows at 2.84 mm against a 4-row staggered arrangement)."""
    import kicad_pcb

    key = f"{MDR68_LIB}:{MDR68_MOD}"
    good = extract_footprint(MDR68_LIB, MDR68_MOD)
    pads = footprint_pad_geometry(MDR68_LIB, MDR68_MOD)
    ys = sorted({round(q.y, 4) for q in pads if q.numbered})
    victim = next(q for q in pads if q.numbered and _approx(q.y, ys[3], 0.001))
    corrupted = _corrupt_pad(good, victim.number, "at", f"{victim.x} {ys[2]}")
    kicad_pcb._FOOTPRINT_CACHE[key] = corrupted
    try:
        verify_mdr68(params)
    except CheckFailure as e:
        check(
            "contacts per row" in str(e) or "distinct rows" in str(e),
            f"self-test 'mdr68 rows': wrong failure: {e}",
        )
        return str(e)
    finally:
        kicad_pcb._FOOTPRINT_CACHE[key] = good
    raise CheckFailure("self-test 'mdr68 rows' did NOT raise -- the row assertion is vacuous")


def self_test_f6_axis(footprints: dict[str, str]) -> str:
    """Reintroduce the as-built vertical BNC on one connector and confirm the F6 axis check
    fires. Uses a REAL footprint that really carries a 9.65 mm barrel drill, not a synthetic
    one, so the control exercises the same path production does."""
    victim = next(r for r in sorted(footprints) if r.startswith("J"))
    corrupted = dict(footprints)
    corrupted[victim] = "Connector_Coaxial:BNC_PanelMountable_Vertical"
    try:
        verify_no_perpendicular_axis_panel_connectors(corrupted)
    except CheckFailure as e:
        check("PERPENDICULAR to the board" in str(e), f"self-test 'f6 axis': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'f6 axis' did NOT raise -- the axis assertion is vacuous")


def self_test_bnc_shells_commoned(params: dict) -> str:
    """THE control that matters for the dual BNC: renumber one shell pad to match the other
    -- the exact BNC_Win_364A2x95_Horizontal topology the audit's own handoff recommended
    -- and confirm verify_bnc_dual() rejects it. Without this, the four-independent-pads
    assertion could pass vacuously and ten per-connector shields would be silently paired."""
    import kicad_pcb

    key = f"{BNC_LIB}:{BNC_MOD}"
    good = extract_footprint(BNC_LIB, BNC_MOD)
    start = good.find('(pad "4"')
    check(start != -1, "self-test setup: pad 4 not found in the dual BNC footprint")
    kicad_pcb._FOOTPRINT_CACHE[key] = good[:start] + good[start:].replace('(pad "4"', '(pad "2"', 1)
    try:
        verify_bnc_dual(params)
    except CheckFailure as e:
        check("four DISTINCT pads" in str(e), f"self-test 'bnc shells commoned': wrong failure: {e}")
        return str(e)
    finally:
        kicad_pcb._FOOTPRINT_CACHE[key] = good
    raise CheckFailure(
        "self-test 'bnc shells commoned' did NOT raise -- the independent-shell assertion is vacuous"
    )


def self_test_bnc_body_envelope(params: dict) -> str:
    """Widen the body to the Winchester part's 15.0 mm and confirm the envelope check fires
    -- the other half of the same wrong prescription, and the half that would have put a
    2.9 mm-deeper connector on a 16-position panel."""
    import kicad_pcb

    key = f"{BNC_LIB}:{BNC_MOD}"
    good = extract_footprint(BNC_LIB, BNC_MOD)
    kicad_pcb._FOOTPRINT_CACHE[key] = good.replace("-7.2 1.05", "-7.5 1.05", 1).replace("-7.2 -35.15", "-7.5 -35.15", 1)
    try:
        verify_bnc_dual(params)
    except CheckFailure as e:
        check("body outline" in str(e), f"self-test 'bnc body': wrong failure: {e}")
        return str(e)
    finally:
        kicad_pcb._FOOTPRINT_CACHE[key] = good
    raise CheckFailure("self-test 'bnc body' did NOT raise -- the body envelope assertion is vacuous")


def self_test_retired_footprint(footprints: dict[str, str]) -> str:
    """Put a reference back on the deleted M12 footprint and confirm the retirement check
    fires -- so deleting the file and forgetting a generator cannot both pass."""
    corrupted = dict(footprints)
    corrupted["J1"] = "wl-sync:M12A_5_Panel"
    try:
        verify_retired_footprints(corrupted)
    except CheckFailure as e:
        check("retired footprint" in str(e), f"self-test 'retired footprint': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'retired footprint' did NOT raise -- the retirement check is vacuous")


# ---------------------------------------------------------------------------
# 6. HFBR_ST_Tx / HFBR_ST_Rx -- Broadcom threaded ST, AV02-0176EN p.10 ([hfbr_st_nut])
# ---------------------------------------------------------------------------
HFBR_MODS = ("HFBR_ST_Tx", "HFBR_ST_Rx")
HFBR_DIR = Path(__file__).resolve().parent.parent / "lib" / "wl-sync.pretty"


def _pads_of_text(text: str, where: str) -> list[Pad]:
    start = text.find("(footprint ")
    check(start != -1, f"{where}: not a footprint file")
    pads: list[Pad] = []
    for child in _split_children(_find_balanced(text, start)):
        if _child_tag(child) != "pad":
            continue
        head = _PAD_HEAD_RE.match(child)
        at, size, drill = _AT_RE.search(child), _SIZE_RE.search(child), _DRILL_RE.search(child)
        check(head is not None and at is not None and size is not None, f"{where}: malformed pad")
        d = (float(drill.group(3)) if drill.group(3) else float(drill.group(1))) if drill else None
        pads.append(Pad(head.group(1), head.group(2), head.group(3), float(at.group(1)),
                        float(at.group(2)), float(size.group(1)), float(size.group(2)), d))
    return pads


def verify_hfbr_st(params: dict, footprints: Path) -> str:
    """Both ST footprints against the drawing (AV02-0176EN p.10) and the panel hardware (p.4,
    p.13): eight pins on the 2.54 mm grid with column A 3.81 mm from the body's back face, every
    hole at least the drawing's 1.02 mm, the edge datum drawn at the body's front face, and a
    thread long enough to carry the HFBR-4411Z washer and nut through the thickest wall the
    datasheet allows (2.8 mm). `footprints` is the .pretty directory, so a control can hand in a
    corrupted copy."""
    p = params["hfbr_st_nut"]
    pitch, col_b = p["pin_pitch_mm"], p["row_spacing_mm"]
    ys = [-1.5 * pitch, -0.5 * pitch, 0.5 * pitch, 1.5 * pitch]
    want = {str(i + 1): (0.0, y) for i, y in enumerate(ys)}
    want.update({str(8 - i): (col_b, y) for i, y in enumerate(ys)})
    datum = p["column_a_to_body_front_mm"]
    check(_approx(datum, p["body_depth_mm"] - p["back_face_to_column_a_mm"], 1e-6),
          f"HFBR: the edge datum {datum} is not the body depth less the back-face offset")
    stack = p["max_wall_mm"] + p["washer_thickness_mm"] + p["nut_thickness_mm"]
    check(stack <= p["thread_length_mm"],
          f"HFBR: wall {p['max_wall_mm']} + washer + nut = {stack:.2f} mm, over the "
          f"{p['thread_length_mm']} mm thread")
    for mod in HFBR_MODS:
        path = footprints / f"{mod}.kicad_mod"
        check(path.exists(), f"HFBR: {path} is missing")
        text = path.read_text()
        pads = _pads_of_text(text, mod)
        got = {q.number: q for q in pads}
        check(sorted(got) == sorted(want), f"{mod}: pads {sorted(got)}, expected 1 to 8")
        for num, (x, y) in want.items():
            q = got[num]
            check(_approx(q.x, x, 0.01) and _approx(q.y, y, 0.01),
                  f"{mod}: pad {num} at ({q.x}, {q.y}), the drawing puts it at ({x:g}, {y:g})")
            check(q.drill is not None and q.drill >= p["finished_hole_min_mm"]
                  and _approx(q.drill, p["board_drill_mm"], 1e-6),
                  f"{mod}: pad {num} hole {q.drill}, expected {p['board_drill_mm']} "
                  f"(at least {p['finished_hole_min_mm']})")
        se = re.compile(r"\((start|end)\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
        datum_lines = [
            c for c in _split_children(_find_balanced(text, text.find("(footprint ")))
            if _child_tag(c) == "fp_line" and '"Dwgs.User"' in c
            and all(_approx(float(m.group(2)), datum, 1e-6) for m in se.finditer(c))
        ]
        check(len(datum_lines) == 1, f"{mod}: no edge-datum line on Dwgs.User at x = {datum:g}")
    return (f"HFBR ST (AV02-0176EN p.10): {', '.join(HFBR_MODS)}, 8 pins on {pitch:g} mm, "
            f"holes {p['board_drill_mm']:g} mm (>= {p['finished_hole_min_mm']:g}), edge datum "
            f"{datum:g} mm from column A, thread {p['thread_length_mm']:g} mm >= wall "
            f"{p['max_wall_mm']:g} + washer + nut = {stack:.2f} mm.")


def self_test_hfbr_drill_moved(params: dict, tmp: Path | None = None) -> str:
    """Move pad 6's hole 0.2 mm in a copy of the transmitter and confirm the check fails."""
    import shutil
    import tempfile

    work = Path(tempfile.mkdtemp(dir=tmp))
    try:
        for mod in HFBR_MODS:
            shutil.copy(HFBR_DIR / f"{mod}.kicad_mod", work / f"{mod}.kicad_mod")
        f = work / "HFBR_ST_Tx.kicad_mod"
        text = f.read_text()
        start = text.find('(pad "6"')
        block = _find_balanced(text, start)
        m = _AT_RE.search(block)
        moved = block.replace(m.group(0), f"(at {float(m.group(1)) + 0.2:g} {m.group(2)}", 1)
        f.write_text(text[:start] + moved + text[start + len(block):])
        try:
            verify_hfbr_st(params, work)
        except CheckFailure as e:
            check("pad 6 at" in str(e), f"self-test 'hfbr drill moved': wrong failure: {e}")
            return str(e)
        raise CheckFailure("self-test 'hfbr drill moved' did NOT raise -- the position check is vacuous")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# 6b. The hub link's Versatile Link pair (Task 5b item 3, ruling 162 (d)): KiCad's
#     OptoDevice:Broadcom_AFBR-16xxZ_Horizontal against AV02-4369EN p.4 ([afbr_1624z]).
# ---------------------------------------------------------------------------
AFBR_VALUES = ("AFBR-1624Z", "AFBR-2624Z")
AFBR_LIB, AFBR_MOD = "OptoDevice", "Broadcom_AFBR-16xxZ_Horizontal"


def _afbr_pads_fit(params: dict, pads: list[Pad], where: str) -> str:
    """Pins 1-4 in a row on the 2.54 mm pitch; housing pins 8 and 5 behind pins 1 and 4, 7.62 mm
    from the row (to the stated tolerance); every hole at least the drawing's 1.01 mm and no more
    than hole_over_max_mm over it, and wider than the lead."""
    a = params["afbr_1624z"]
    pitch, off, tol = a["pin_pitch_mm"], a["housing_offset_mm"], a["position_tol_mm"]
    got = {q.number: q for q in pads if q.numbered}
    check(sorted(got) == ["1", "2", "3", "4", "5", "8"], f"{where}: pads {sorted(got)}, expected 1-4, 5 and 8")
    p1 = got["1"]
    for i in range(4):
        q = got[str(i + 1)]
        want = (p1.x, p1.y + i * pitch)
        check(_approx(q.x, want[0], 0.01) and _approx(q.y, want[1], 0.01),
              f"{where}: pad {q.number} at ({q.x}, {q.y}), the drawing puts it at ({want[0]:g}, {want[1]:g})")
    for num, row_pin in (("8", "1"), ("5", "4")):
        q, r = got[num], got[row_pin]
        want = (r.x + off, r.y)
        check(_approx(q.x, want[0], tol) and _approx(q.y, want[1], 0.01),
              f"{where}: pad {num} at ({q.x}, {q.y}), the drawing puts it at ({want[0]:g}, {want[1]:g}) +- {tol:g}")
    check(_approx(got["5"].y - got["8"].y, a["housing_pitch_mm"], 0.01), f"{where}: housing pins not {a['housing_pitch_mm']} apart")
    for q in got.values():
        check(q.drill is not None and a["hole_dia_mm"] <= q.drill <= a["hole_dia_mm"] + a["hole_over_max_mm"]
              and q.drill > a["lead_max_mm"],
              f"{where}: pad {q.number} hole {q.drill}, expected {a['hole_dia_mm']} to "
              f"{a['hole_dia_mm'] + a['hole_over_max_mm']:g} mm")
    worst = max(abs(got[n].x - got[r].x - off) for n, r in (("8", "1"), ("5", "4")))
    return (f"AFBR Versatile Link on {where} (AV02-4369EN p.4): pins 1-4 on {pitch:g} mm, housing "
            f"pins {off:g} mm behind (off by {worst:.2f} <= {tol:g}), holes {got['1'].drill:g} mm.")


def verify_afbr(params: dict, footprints: dict[str, str], values: dict[str, str]) -> str:
    refs = sorted(r for r, v in values.items() if v in AFBR_VALUES)
    check(refs, "no AFBR-1624Z / AFBR-2624Z in the netlist")
    mods = {footprints.get(r) for r in refs}
    check(mods == {f"{AFBR_LIB}:{AFBR_MOD}"}, f"{', '.join(refs)}: footprints {mods}, expected {AFBR_LIB}:{AFBR_MOD}")
    return _afbr_pads_fit(params, footprint_pad_geometry(AFBR_LIB, AFBR_MOD), AFBR_MOD) + f" ({', '.join(refs)})"


def self_test_afbr_pad_moved(params: dict) -> str:
    """Move pad 3 by 0.2 mm along the row in a copy: the check must name it."""
    pads = footprint_pad_geometry(AFBR_LIB, AFBR_MOD)
    moved = [Pad(q.number, q.kind, q.shape, q.x, q.y + (0.2 if q.number == "3" else 0.0), q.w, q.h, q.drill)
             for q in pads]
    try:
        _afbr_pads_fit(params, moved, "a moved copy")
    except CheckFailure as e:
        check("pad 3 at" in str(e), f"self-test 'afbr pad moved': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'afbr pad moved' did NOT raise -- the position check is vacuous")


def self_test_afbr_housing_far(params: dict) -> str:
    """The housing pins 0.2 mm further back (7.9 mm): past the 0.10 mm tolerance."""
    pads = footprint_pad_geometry(AFBR_LIB, AFBR_MOD)
    moved = [Pad(q.number, q.kind, q.shape, q.x + (0.2 if q.number in ("5", "8") else 0.0), q.y, q.w, q.h, q.drill)
             for q in pads]
    try:
        _afbr_pads_fit(params, moved, "a moved copy")
    except CheckFailure as e:
        check("+- 0.1" in str(e), f"self-test 'afbr housing far': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'afbr housing far' did NOT raise -- the tolerance is vacuous")


# ---------------------------------------------------------------------------
# 7. The HFBR-1414TZ drive resistors (R301; Task 5's R322 and R324, ruling 160 (b); R299 burned
#    with the hub's HFBR-1414TZ, Task 5b item 3): Yageo AC2010 on R_2010_5025Metric
#    ([yageo_ac2010], p.4 Table 1; fix round 2 cont.)
# ---------------------------------------------------------------------------
AC2010_REFS = ("R301", "R322", "R324", "R346")   # R346: the spare ST Tx's, DNP (Task 5b item 4)


def _ac2010_pads_fit(params: dict, pads: list[Pad], where: str) -> str:
    """The AC2010's bottom terminations land wholly on the two pads at every tolerance corner
    (shortest and longest body, shortest and longest termination), with a toe beyond the body's
    end, and the widest body is no wider than the pads. The datasheet's own land is the RC
    series' ("Chip resistors mounting", p.9), which is not on hand; this is the check that stands
    in for it."""
    a = params["yageo_ac2010"]
    numbered = sorted((q for q in pads if q.numbered), key=lambda q: q.x)
    check(len(numbered) == 2, f"{where}: {len(numbered)} pads, expected 2")
    left, right = numbered
    check(_approx(left.x, -right.x, 1e-6) and left.y == right.y == 0,
          f"{where}: the pads are not symmetric about the origin")
    pad_in, pad_out = right.x - right.w / 2, right.x + right.w / 2
    toe_min = heel_min = None
    for length in a["body_l_mm"]:
        for term in a["bottom_term_mm"]:
            end, inner = length / 2, length / 2 - term
            check(inner >= pad_in - 1e-9,
                  f"{where}: a {length:g} mm body with {term:g} mm terminations puts copper "
                  f"{pad_in - inner:.3f} mm inside the pad's inner edge ({pad_in:.4f} mm)")
            check(end < pad_out,
                  f"{where}: a {length:g} mm body ends at {end:.3f} mm, past the pad's outer edge {pad_out:.4f} mm")
            toe, heel = pad_out - end, inner - pad_in
            toe_min = toe if toe_min is None else min(toe_min, toe)
            heel_min = heel if heel_min is None else min(heel_min, heel)
    w_max = a["body_w_mm"][1]
    check(w_max <= right.h + 1e-9, f"{where}: the AC2010 is up to {w_max:g} mm wide, over the {right.h:g} mm pad")
    return (f"AC2010 on {where} (Yageo AC V.11 p.4): pads {right.w:g} x {right.h:g} mm at +-{right.x:g}; "
            f"terminations on the pads at every corner, toe >= {toe_min:.3f} mm, heel >= {heel_min:.3f} mm, "
            f"width {w_max:g} <= {right.h:g} mm.")


def verify_ac2010_land(params: dict, footprints: dict[str, str]) -> str:
    mods = {footprints.get(r) for r in AC2010_REFS}
    check(mods == {"Resistor_SMD:R_2010_5025Metric"},
          f"{', '.join(AC2010_REFS)}: footprints {mods}, expected Resistor_SMD:R_2010_5025Metric")
    pads = footprint_pad_geometry("Resistor_SMD", "R_2010_5025Metric")
    return _ac2010_pads_fit(params, pads, "R_2010_5025Metric")


def self_test_ac2010_land(params: dict) -> str:
    """Shift both pads 0.3 mm outward: the longest terminations of the shortest body then stop
    short of the pads' inner edges, and the check must say so."""
    pads = footprint_pad_geometry("Resistor_SMD", "R_2010_5025Metric")
    moved = [Pad(q.number, q.kind, q.shape, q.x + (0.3 if q.x > 0 else -0.3), q.y, q.w, q.h, q.drill)
             for q in pads]
    try:
        _ac2010_pads_fit(params, moved, "a moved copy")
    except CheckFailure as e:
        check("inside the pad's inner edge" in str(e), f"self-test 'ac2010 land': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'ac2010 land' did NOT raise -- the land check is vacuous")


# ---------------------------------------------------------------------------
# 8. Q9 and Q10, +5V_FIB's and +5V's reverse-polarity PFETs (Task 6 fix before review, ruling 161
#    (e), (l)): the SQD50P04-09L on KiCad's TO-252-2, against Vishay's TO-252AA outline
#    ([sqd50p04] outline_mm). Fix round 1: Q10 added, and the tab pad's position checked.
# ---------------------------------------------------------------------------
DPAK_REFS = ("Q9", "Q10")


def _dpak_pads_fit(params: dict, pads: list[Pad], where: str) -> str:
    """The outer leads (G pad 1, S pad 3) sit at +-e1/2 and are at least as wide as a lead and as
    long as its foot; the tab (D, pad 2) is at least as wide as the tab and as long as its exposed
    length; and the land spans the part's overall length H. The centre lead is a stub (L4) with
    no pad. Unnumbered pads are the tab's paste windows."""
    o = params["sqd50p04"]["outline_mm"]
    num = {q.number: q for q in pads if q.numbered}
    check(sorted(num) == ["1", "2", "3"], f"{where}: numbered pads {sorted(num)}, expected 1, 2, 3")
    g, d, s_ = num["1"], num["2"], num["3"]
    check(_approx(g.x, s_.x, 1e-6) and _approx(g.y, -s_.y, 1e-6) and _approx(s_.y - g.y, o["e1"], 1e-3),
          f"{where}: pads 1 and 3 at y {g.y:g} and {s_.y:g}, not +-e1/2 = +-{o['e1'] / 2:g} mm")
    check(_approx(d.y, 0.0, 1e-6) and d.x > g.x, f"{where}: the tab pad 2 is not on the axis beyond the leads")
    for q, nm in ((g, "1"), (s_, "3")):
        check(q.h >= o["b_max"] and q.w >= o["l_max"],
              f"{where}: pad {nm} is {q.w:g} x {q.h:g} mm, under a lead's {o['l_max']:g} x {o['b_max']:g}")
    check(d.h >= o["b3_max"] and d.w >= o["d1_min"],
          f"{where}: the tab pad is {d.w:g} x {d.h:g} mm, under the tab's {o['d1_min']:g} x {o['b3_max']:g}")
    span = (d.x + d.w / 2) - (g.x - g.w / 2)
    # The tab's position (fix round 1). With the lead tips on the lead pads' outer edge, the tab
    # ends H from them, H in [h_min, h_max], and at least D1 of it is exposed inward of that end.
    # The tab pad must reach the end of the longest part and cover D1 of the shortest:
    # outer edge >= tip + H max, inner edge <= tip + H min - D1 min.
    tip = g.x - g.w / 2
    inner, outer = d.x - d.w / 2, d.x + d.w / 2
    check(outer >= tip + o["h_max"] - 1e-6,
          f"{where}: the tab pad's outer edge, {outer - tip:.2f} mm from the lead tips, is short of the tab's end at H max {o['h_max']:g} mm")
    check(inner <= tip + o["h_min"] - o["d1_min"] + 1e-6,
          f"{where}: the tab pad's inner edge, {inner - tip:.2f} mm from the lead tips, leaves D1 {o['d1_min']:g} mm of the "
          f"shortest part's tab (H {o['h_min']:g} mm) uncovered: it must be at most {o['h_min'] - o['d1_min']:.2f} mm")
    check(span >= o["h_max"], f"{where}: the land spans {span:.2f} mm, under the part's {o['h_max']:g} mm H")
    return (f"SQD50P04-09L on {where} (Vishay TO-252AA 64424): leads {g.w:g} x {g.h:g} at +-{s_.y:g}, "
            f"tab {d.w:g} x {d.h:g} from {inner - tip:.2f} to {outer - tip:.2f} mm off the lead tips "
            f"(needs <= {o['h_min'] - o['d1_min']:.2f} and >= {o['h_max']:g}), span {span:.2f} >= H {o['h_max']:g} mm.")


def verify_dpak_land(params: dict, footprints: dict[str, str]) -> str:
    mods = {footprints.get(r) for r in DPAK_REFS}
    check(mods == {"Package_TO_SOT_SMD:TO-252-2"},
          f"{', '.join(DPAK_REFS)}: footprints {mods}, expected Package_TO_SOT_SMD:TO-252-2")
    return _dpak_pads_fit(params, footprint_pad_geometry("Package_TO_SOT_SMD", "TO-252-2"), "TO-252-2")


def self_test_dpak_pitch(params: dict) -> str:
    """Move pad 3 0.3 mm outward: the outer leads no longer sit at +-e1/2."""
    pads = footprint_pad_geometry("Package_TO_SOT_SMD", "TO-252-2")
    moved = [Pad(q.number, q.kind, q.shape, q.x, q.y + (0.3 if q.number == "3" else 0.0), q.w, q.h, q.drill)
             for q in pads]
    try:
        _dpak_pads_fit(params, moved, "a moved copy")
    except CheckFailure as e:
        check("not +-e1/2" in str(e), f"self-test 'dpak pitch': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'dpak pitch' did NOT raise -- the pitch check is vacuous")


def _shift_tab(pads: list[Pad], dx: float) -> list[Pad]:
    return [Pad(q.number, q.kind, q.shape, q.x + (dx if q.number == "2" or not q.numbered else 0.0), q.y, q.w, q.h, q.drill)
            for q in pads]


def self_test_dpak_tab_inward(params: dict) -> str:
    """Move the tab pad (and its paste windows) 0.5 mm toward the leads: it stops short of the
    longest part's tab end."""
    try:
        _dpak_pads_fit(params, _shift_tab(footprint_pad_geometry("Package_TO_SOT_SMD", "TO-252-2"), -0.5), "a tab-in copy")
    except CheckFailure as e:
        check("short of the tab's end" in str(e),
              f"self-test 'dpak tab inward': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'dpak tab inward' did NOT raise -- the tab position check is vacuous")


def self_test_dpak_tab_outward(params: dict) -> str:
    """Move the tab pad 1.2 mm away from the leads: the span still passes, but the shortest
    part's exposed tab is left partly off the pad."""
    try:
        _dpak_pads_fit(params, _shift_tab(footprint_pad_geometry("Package_TO_SOT_SMD", "TO-252-2"), 1.2), "a tab-out copy")
    except CheckFailure as e:
        check("uncovered" in str(e), f"self-test 'dpak tab outward': wrong failure: {e}")
        return str(e)
    raise CheckFailure("self-test 'dpak tab outward' did NOT raise -- the tab's inner-edge check is vacuous")


def main() -> int:
    net_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NET_PATH
    if not net_path.exists():
        print(
            f"netlist not found: {net_path}\n"
            "  kicad-cli sch export netlist --format kicadsexpr -o hardware/breakout/breakout.net "
            "hardware/breakout/breakout.kicad_sch",
            file=sys.stderr,
        )
        return 1
    text = net_path.read_text()
    parse_netlist(text)  # structural sanity on the file before anything reads it
    footprints = netlist_footprints(text)
    values = parse_component_values(text)
    params = load_params()

    try:
        results = [
            verify_retired_footprints(footprints),
            verify_no_perpendicular_axis_panel_connectors(footprints),
            verify_mdr68(params),
            verify_bnc_dual(params),
            verify_dsub37(params, footprints),
            verify_hfbr_st(params, HFBR_DIR),
            verify_afbr(params, footprints, values),
            verify_ac2010_land(params, footprints),
            verify_dpak_land(params, footprints),
        ]
        controls = [
            self_test_retired_footprint(footprints),
            self_test_f6_axis(footprints),
            self_test_mdr68_drill(params),
            self_test_mdr68_row_count(params),
            self_test_bnc_shells_commoned(params),
            self_test_bnc_body_envelope(params),
            self_test_dsub37_drill(params, footprints),
            self_test_hfbr_drill_moved(params),
            self_test_afbr_pad_moved(params),
            self_test_afbr_housing_far(params),
            self_test_ac2010_land(params),
            self_test_dpak_pitch(params),
            self_test_dpak_tab_inward(params),
            self_test_dpak_tab_outward(params),
        ]
    except CheckFailure as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1

    for r in results:
        print(f"  OK  {r}")
    print(f"  OK  {len(controls)} negative controls all fired.")
    print(f"check_footprint_geometry: {len(results)} checks + {len(controls)} controls passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
