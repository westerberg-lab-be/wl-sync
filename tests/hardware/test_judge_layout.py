"""hardware/gen/judge_layout.py, the automatic layout judge (task J1, 2026-11-21).

The judge runs under the Python that ships inside KiCad (it needs `pcbnew`) and calls
`kicad-cli`, so these tests are skipped where KiCad is not installed, which includes CI.
Each runs the judge in a subprocess, as a person would.

1. The placed, unrouted board gives the unrouted result: the gates pass in partial mode
   with nothing listed, and in full mode fail on DRC's unconnected items and connectivity
   (and the rules are proved loaded); every layer-2 check is PASS or N/A except the two
   that cannot be checked on it (G-1's mounting hardware, and FIXED, given the board itself
   as its reference), which are NOT CHECKED and say why. FIXED's default reference, the
   board on the local main, has a test of its own.
2. NEGATIVE CONTROLS, in pairs (fix round 1): a BASE scratch board on which the clause under
   test passes, and a CONTROL that changes one thing in it. The control must FAIL that clause
   with the planted violation named in its evidence, and every other check must report the
   same status on both boards, so a control cannot pass by failing for some other reason.
   The boards are made from the placed board with pcbnew in one subprocess; DRC is skipped
   (--skip-drc), since what is under test is layer 2.
3. The reviewer's three reproductions (fix round 1, C-1 and I-2): n1, n10 and b13.
4. Region mode, and --allow-not-checked.

Rev B (task 7 of docs/superpowers/plans/2026-12-07-breakout-rev-b.md, 2026-12-07). The
committed board and route files were rev A's until task 12, so "the board" here is no longer
the committed board less its copper: it is rev B's placed board, built FRESH by the generator
into a temporary directory, as tests/hardware/test_breakout_placement.py builds it (the
netlist exported from the committed schematic, then `gen_breakout_pcb.py --net --out`). It
carries no copper. Every coordinate below is rev B's (floorplan.md §R; check_breakout_
placement.py): board 425 x 180, the split at x = 172 from the back edge to the Intan island
at y = 120, the NI island x < 75 and y > 94, the Intan island x 113 to 192 and y > 120.

Rev B fiber (task 10 of docs/superpowers/plans/2026-12-13-breakout-rev-b-three-sided.md,
2026-12-19). Task 9 re-placed the board, so every scratch board was re-cut for its geometry,
read from check_breakout_placement.py: board 320 x 240; the AGND/DGND split at x = 232, its
corridor y 74 to 126 at NT1 (232, 82); the NI island x 145 to 213 and y 0 to 90; the Intan
island x 232 to 286.5 and y 0 to 70; AGND x > 232 below the Intan island and x > 286.5 beside
it; DGND the rest.

Task 11e (2026-12-25). A part placed since task 10 stood where a control's track was planted, and
the driver stopped at it, so 118 tests had no board. Planted copper now starts from a part's pads
or asks spot() for open board; the driver names the pad a track or via lands on; and a case whose
board cannot be made fails alone. A control's evidence must be missing from its base's evidence.
"""
from __future__ import annotations

import atexit
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
JUDGE = REPO / "hardware" / "gen" / "judge_layout.py"
GEN = REPO / "hardware" / "gen" / "gen_breakout_pcb.py"
HW = REPO / "hardware" / "breakout"
COMMITTED = HW / "breakout.kicad_pcb"
FPROOT = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
# Rev B's placed board, built by the autouse fixture `placed` before any test runs; its
# directory is removed at exit.
BOARD = Path(tempfile.mkdtemp(prefix="judge-placed-")) / "breakout.kicad_pcb"
atexit.register(shutil.rmtree, BOARD.parent, True)
sys.path.insert(0, str(REPO / "hardware" / "gen"))
import check_breakout_placement as cbp  # noqa: E402

KICAD_PY = Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/"
                "Versions/Current/bin/python3")

pytestmark = pytest.mark.skipif(
    not KICAD_PY.exists() or shutil.which("kicad-cli") is None or not FPROOT.exists(),
    reason="needs KiCad 10's bundled Python, kicad-cli and its footprint libraries")

OK = {"PASS", "N/A"}


@pytest.fixture(scope="session", autouse=True)
def placed():
    """BOARD: rev B's placed board, built fresh from the committed schematic (task 7)."""
    if not BOARD.exists():
        net = BOARD.parent / "breakout.net"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr",
                        "-o", str(net), str(HW / "breakout.kicad_sch")],
                       check=True, capture_output=True, text=True, timeout=300)
        p = subprocess.run([sys.executable, str(GEN), "--net", str(net), "--out",
                            str(BOARD.parent)], capture_output=True, text=True, timeout=1800)
        assert p.returncode == 0, p.stdout[-4000:] + p.stderr[-4000:]
    return BOARD


# Helpers the mutation snippets are written against. Coordinates in mm.
PRELUDE = r'''
import json, sys, pcbnew
F = pcbnew.FromMM
def V(x, y): return pcbnew.VECTOR2I(F(x), F(y))
LAYER = {"F.Cu": pcbnew.F_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu,
         "In3.Cu": pcbnew.In3_Cu, "In4.Cu": pcbnew.In4_Cu, "B.Cu": pcbnew.B_Cu}
def net(name):
    n = b.FindNet(name)
    assert n is not None, name
    return n
def pad(ref, num):
    return b.FindFootprintByReference(ref).FindPadByNumber(num)
def pad_xy(ref, num):
    p = pad(ref, num)
    return pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
def track(name, layer, pts, w=0.25):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(x1, y1)); t.SetEnd(V(x2, y2)); t.SetWidth(F(w))
        t.SetLayer(LAYER[layer]); t.SetNet(net(name)); b.Add(t); ADDED.append((t, name))
def via(name, x, y):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(V(x, y)); v.SetWidth(F(0.6)); v.SetDrill(F(0.3))
    v.SetNet(net(name)); b.Add(v); ADDED.append((v, name))
def zonepoly(name, layer, pts, zname=None):
    z = pcbnew.ZONE(b)
    z.SetLayer(LAYER[layer]); z.SetNet(net(name))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)   # solid, as the trial boards' planes
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(F(x), F(y))
    z.SetZoneName(zname or f"test_{name}_{layer}"); b.Add(z)
def zone(name, layer, x0, y0, x1, y1):
    zonepoly(name, layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
def move(ref, x, y):
    b.FindFootprintByReference(ref).SetPosition(V(x, y))
def fpid(ref, lib, name):
    b.FindFootprintByReference(ref).SetFPID(pcbnew.LIB_ID(lib, name))
def set_pad_net(ref, num, name):
    pad(ref, num).SetNet(net(name))
def nudge_area(name, dx):
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetZoneName() == name:
            z.Outline().Move(V(dx, 0))
def rule_area(zname, x0, y0, x1, y1):   # a keep-out on every copper layer
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for l in LAYER.values():
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        o.Append(F(x), F(y))
    z.SetZoneName(zname); b.Add(z)
def fp_xy(ref):
    p = b.FindFootprintByReference(ref).GetPosition()
    return pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
def blank_xy(ref):   # the leftmost pad with no number: a connector's post
    return min((pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y))
               for p in b.FindFootprintByReference(ref).Pads() if not p.GetNumber())
PADS = None
def _pads():
    """(footprint, pad, bounding box) of every pad; each case starts afresh (DRIVER)."""
    global PADS
    if PADS is None:
        PADS = [(f.GetReference(), p, p.GetBoundingBox()) for f in b.GetFootprints()
                for p in f.Pads()]
    return PADS
def _on(p, layer):   # does the pad stand in the way on this layer ("all": on any)?
    return layer == "all" or p.IsOnLayer(LAYER[layer]) or p.GetDrillSizeX() > 0
def spot(w, h, region, layer="F.Cu", clear=0.5):
    """The top left corner (x, y) of the first free box of w x h mm in a region of the
    placement check, on a 1 mm grid from the region's back left corner: `clear` mm from every
    pad and hole on the layer and from the copper this case has already added, outside every
    keep-out for tracks, and 1.5 mm inside the region. No box: it says so."""
    lids = list(LAYER.values()) if layer == "all" else [LAYER[layer]]
    boxes = [q for _r, p, q in _pads() if _on(p, layer)]
    boxes += [t.GetBoundingBox() for t, _n in ADDED
              if layer == "all" or t.IsOnLayer(LAYER[layer])]
    boxes = [tuple(map(pcbnew.ToMM, (q.GetLeft(), q.GetTop(), q.GetRight(), q.GetBottom())))
             for q in boxes]
    areas = [z.Outline() for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowTracks()
             and any(z.GetLayerSet().Contains(l) for l in lids)]
    for x0, y0, x1, y1 in REGIONS[region]:
        for j in range(int(y1 - y0 - 3 - h) + 1):
            for i in range(int(x1 - x0 - 3 - w) + 1):
                x, y = x0 + 1.5 + i, y0 + 1.5 + j
                a = (x - clear, y - clear, x + w + clear, y + h + clear)
                if any(a[0] < q[2] and q[0] < a[2] and a[1] < q[3] and q[1] < a[3] for q in boxes):
                    continue
                box = pcbnew.SHAPE_POLY_SET(); box.NewOutline()
                for px, py in ((a[0], a[1]), (a[2], a[1]), (a[2], a[3]), (a[0], a[3])):
                    box.Append(F(px), F(py))
                if any(_meet(box, o) for o in areas):
                    continue
                return x, y
    raise AssertionError(f"no free spot of {w} x {h} mm, {clear} mm clear, on {layer} in {region}")
def _meet(p, q):
    c = pcbnew.SHAPE_POLY_SET(p); c.BooleanIntersection(q)
    return c.Area() > 0
def may_touch(*names):   # the pads ("J2.61", "H1.") a control lands on on purpose
    MAY_TOUCH.update(names)
def landings():
    """Every added track and via that touches a pad or hole of another net, but for those the
    case declares: such copper tests something else, or nothing."""
    out = []
    for item, name in ADDED:
        bb = item.GetBoundingBox()
        for ref, p, q in _pads():
            tag = f"{ref}.{p.GetNumber()}"
            if p.GetNetname() == name or tag in MAY_TOUCH or "*" in MAY_TOUCH \
                    or not bb.Intersects(p.GetBoundingBox()):
                continue
            for lname, l in LAYER.items():
                if item.IsOnLayer(l) and _on(p, lname) and \
                        item.GetEffectiveShape(l).Collide(p.GetEffectiveShape(l), 0):
                    out.append(f"{name} on {lname} lands on {tag} ({p.GetNetname() or 'no net'})")
                    break
    return out
def strip_all(*keep):   # every pad netless but those on `keep`: a region copy listing them;
    for f in b.GetFootprints():        # with nothing listed, clean on every gate
        for p in f.Pads():
            if p.GetNetname() not in keep:
                p.SetNetCode(0)
def via_in_pads(refs_pins):
    for ref, num in refs_pins:
        x, y = pad_xy(ref, num)
        via(pad(ref, num).GetNetname(), x, y)
SMD_CU = None
def _smd_cu():
    global SMD_CU
    if SMD_CU is None:
        SMD_CU = []
        for f in b.GetFootprints():
            for p in f.Pads():
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.IsOnLayer(pcbnew.F_Cu):
                    SMD_CU.append((p, p.GetEffectivePolygon(pcbnew.F_Cu, pcbnew.ERROR_OUTSIDE),
                                   pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)))
    return SMD_CU
def _gap(poly, x, y):
    return pcbnew.ToMM(int(poly.SquaredDistance(V(x, y)) ** 0.5))
def via_beside_pads(refs_pins, web=0.25):
    """Join each pad to a via of its own net beside it, by an L-shaped 0.2 mm F.Cu stub
    (along x, then along y). The via is `web` mm clear of every SMD pad (N-16 asks 0.2),
    0.75 mm from the vias already added, and the stub touches no other net's pad. A
    straddler's pad is left from its outer end, away from its line, as B-13 asks (rev B fiber:
    STRADDLER_LINE, the placement check's, written in below the prelude)."""
    global SMD_CU
    SMD_CU = None
    placed = []
    for ref, num in refs_pins:
        pd_ = pad(ref, num); name = pd_.GetNetname()
        px, py = pad_xy(ref, num)
        bb = pd_.GetBoundingBox()
        straddler = ref in STRADDLER_LINE
        out = 0
        if straddler:
            axis, line = STRADDLER_LINE[ref]
            assert axis == "x", (ref, axis)
            out = 1 if px > line else -1
        sx = (pcbnew.ToMM(bb.GetRight()) - 0.1 if out > 0 else pcbnew.ToMM(bb.GetLeft()) + 0.1
              if out < 0 else px)
        near = [(q, poly) for q, poly, qx, qy in _smd_cu() if abs(qx - px) < 4 and abs(qy - py) < 4]
        cands = sorted(((abs(i * 0.05) + abs(j * 0.05), i, j) for i in range(-40, 41)
                        for j in range(-40, 41)), key=lambda t: (t[0], t[1], t[2]))
        for _d, i, j in cands:
            vx, vy = round(sx + i * 0.05, 3), round(py + j * 0.05, 3)
            if straddler and (vx - sx) * out < 0.25:
                continue
            if any(abs(vx - ax) < 0.75 and abs(vy - ay) < 0.75 and
                   (vx - ax) ** 2 + (vy - ay) ** 2 < 0.75 ** 2 for ax, ay in placed):
                continue
            if any(_gap(poly, vx, vy) < 0.3 + web for q, poly in near):
                continue
            pts = [(sx, py), (vx, py), (vx, vy)]
            samples = [(a[0] + (c[0] - a[0]) * t / 20, a[1] + (c[1] - a[1]) * t / 20)
                       for a, c in zip(pts, pts[1:]) for t in range(21)]
            if any(q.GetNetname() != name and _gap(poly, x, y) < 0.15
                   for q, poly in near for x, y in samples):
                continue
            break
        else:
            raise AssertionError(f"no via site beside {ref}.{num}")
        track(name, 'F.Cu', [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]], 0.2)
        via(name, vx, vy)
        placed.append((vx, vy))
'''

# the straddlers' lines, for via_beside_pads (rev B fiber: the NI straddlers' island is east)
PRELUDE += f"STRADDLER_LINE = {dict(cbp.STRADDLER_LINE)!r}\n"
# the placement check's regions, for spot()
PRELUDE += f"REGIONS = {dict(cbp.REGIONS)!r}\n"

DRIVER = PRELUDE + r'''
cases = json.loads(open(sys.argv[2]).read())
FAILED = {}                        # board -> why it could not be made
for dst, code in cases:
    b = pcbnew.LoadBoard(sys.argv[1])
    ADDED, EDIT, MAY_TOUCH, PADS, SMD_CU = [], [], set(), None, None
    try:
        exec(code)
        PADS = None                # a case may have moved a part
        hit = landings()
        assert not hit, "; ".join(hit)
        # pcbnew gives a track the net of a foreign pad it lands on; a control that did so
        # would test something else, so refuse it
        b.BuildConnectivity()
        for item, name in ADDED:
            assert item.GetNetname() == name, (name, item.GetNetname())
        pcbnew.SaveBoard(dst, b)
        if EDIT:                   # a change to the file itself: (text, text, how many)
            s = open(dst).read()
            for old, new, n in EDIT:
                assert old in s, old
                s = s.replace(old, new, n)
            open(dst, "w").write(s)
    except Exception as e:         # this case only: the others' boards are still made
        FAILED[dst] = f"{type(e).__name__}: {e}"
open(sys.argv[3], "w").write(json.dumps(FAILED))
'''


def say(text: str) -> re.Pattern:
    """A control's evidence whose numbers follow the board: each # stands for one number."""
    return re.compile(r"-?\d+(?:\.\d+)?".join(map(re.escape, text.split("#"))))


def cites(evidence, text: str) -> bool:
    return bool(evidence.search(text)) if isinstance(evidence, re.Pattern) else evidence in text


# ---- bases -------------------------------------------------------------------------------
# Task 11e: a planted fault that needs only open board asks spot() for it, and one that belongs
# to a part starts from the part's own pads, so both follow a placement that changes. What
# belongs to a line (the split, the islands' sides) or to a plane keeps its coordinates. The
# driver refuses any track or via that lands on a pad of another net, by the pad's name, unless
# the case says may_touch(); such a case fails alone.
TRIVIAL = ("tx, ty = spot(3, 0, 'DGND');"
           "track('RWD_BTN', 'F.Cu', [(tx, ty), (tx + 3, ty)])")   # makes the copy differ
# two G-11 nets across x = 232 inside the corridor (y 74 to 126), 2 mm apart, south of NT1
G10 = ("track('PD1_COMP_PFI', 'F.Cu', [(230, 86), (234, 86)]);"
       "track('I2C_SCL', 'F.Cu', [(230, 88), (234, 88)])")
BC = "x, y = spot(5, 0, '{}', 'B.Cu'); track('BARCODE_BUF', 'B.Cu', [(x, y), (x + 5, y)])"
# U80 (DAC_FAULT's and DAC_RST_N's package, PACKAGE_CROSSINGS) stands at y = 147 on the split:
# a B.Cu crossing 4 mm south of its centre is within the package's 5 mm
G10_AT_U80 = ";track('{net}', 'B.Cu', [(230, 151), (234, 151)])"
G10_PKG = G10 + G10_AT_U80.format(net="DAC_FAULT")
# Fix round 2: U80, U81 and U116 stand at y = 147, 160 and 173. DAC_FAULT and DAC_RST_N span
# all three (ruling 179 (b)), so each crosses once at each: DAC_FAULT 4 mm south of each
# centre and DAC_RST_N 4 mm north, as the review built it (rr1_g10.py)
G10_THREE = G10 + "".join(f";track('DAC_FAULT', 'B.Cu', [(230, {y + 4}), (234, {y + 4})])"
                          f";track('DAC_RST_N', 'B.Cu', [(230, {y - 4}), (234, {y - 4})])"
                          for y in (147, 160, 173))
BNI = "nx, ny = spot(5, 0, 'NI'); track('BARCODE_NI', 'F.Cu', [(nx, ny), (nx + 5, ny)])"
BNI_OUT = "x, y = spot(5, 0, 'DGND'); track('BARCODE_NI', 'F.Cu', [(x, y), (x + 5, y)])"
# K-4 asks 2.5 mm of the Intan barcode to the INA105s' and INTAN_AO*'s pads: 4 x 7 mm, 3 clear
BINTAN = ("bx, by = spot(4, 7, 'INTAN', clear=3.0);"
          "track('BARCODE_INTAN', 'F.Cu', [(bx, by), (bx + 4, by)])")
G1 = "zone('AGND', 'In1.Cu', 300, 100, 310, 110); zone('DGND', 'In2.Cu', 190, 95, 200, 105)"
H1 = "hx, hy = fp_xy('H1'); track('DGND', 'F.Cu', [(hx + {}, hy), (hx + 5.5, hy)])"   # 2.7 mm hole
FANF = "zone('FAN_RTN', 'F.Cu', 100, 40, 110, 50)"
# J56's pad 1 to NT3's, up J56's column and along NT3's row; the cut leaves a gap in the column
CHASSIS_AT = "a, c = pad_xy('J56', '1'), pad_xy('NT3', '1');"
CHASSIS = CHASSIS_AT + "track('CHASSIS_GND', 'F.Cu', [a, (a[0], c[1]), c])"
CHASSIS_CUT = (CHASSIS_AT + "track('CHASSIS_GND', 'F.Cu', [a, (a[0], a[1] - 6)]);"
               "track('CHASSIS_GND', 'F.Cu', [(a[0], a[1] - 8), (a[0], c[1]), c])")
G16 = "x, y = pad_xy('J2', '62'); track('AGND', 'F.Cu', [(x, y), (x, y - 1.0)])"   # 60 is 2.54 mm off
POUR_ZONE = "x, y = spot(5, 5, 'AGND'); zone('{net}', 'F.Cu', x, y, x + 5, y + 5)"


def routed(net):   # a protected net with a little copper of its own, so G-17 to G-20 apply
    return f"x, y = spot(3, 0, 'AGND'); track('{net}', 'F.Cu', [(x, y), (x + 3, y)])"


S7 = "zone('NI_GND', 'In1.Cu', 160, 50, 170, 60)"
# J5's left post-mount pad, 3.5 mm wide: a track 2.52 mm from its centre clears it by 0.645 mm,
# one 1.92 mm from it by 0.045
X6 = "jx, jy = blank_xy('J5'); track('RWD_BTN', 'F.Cu', [(jx - {0}, jy - 1.56), (jx - {0}, jy + 2.44)])"
P5 = "track('U3_FB', 'F.Cu', [pad_xy('C13', '1'), pad_xy('U3', '2')], 0.2)"
P8 = "track('U63_VIN', 'F.Cu', [pad_xy('L1', '2'), pad_xy('U63', '2')], 0.5)"
# Task 11e fix round 1: C14 turned round and stood off U3's PowerPAD, ground pad towards it (5.4 mm)
# and rail pad away (9.5 mm from OUT); R2 likewise off U3's GND, pin 4; R1 0.5 mm further west
AT_GROUND = ("f = b.FindFootprintByReference('C14'); f.SetOrientationDegrees(270.0);"
             "x, y = pad_xy('U3', '9'); move('C14', x + 2, y - 5.95)")
R2_AT_GROUND = ("f = b.FindFootprintByReference('R2'); f.SetOrientationDegrees(180.0);"
                "x, y = pad_xy('U3', '4'); move('R2', x + 6.3, y)")
R1_AT_OUT = "x, y = fp_xy('R1'); move('R1', x - 0.5, y)"
# P-5/no-via (R6 fix round 1; task 10 fix round 3, ruling 181 (l): C15, the 100 nF, now has
# the place over U3's pin 1 and C14, the 10 uF, the place north of it): C15.1 to U3.1,
# straight on F.Cu; and the same join through two vias west of C15 and a B.Cu leg under it (the
# vias clear every SMD pad by 0.2 mm)
P5_OUT = "track('ISO_P12', 'F.Cu', [pad_xy('C15', '1'), pad_xy('U3', '1')], 0.5)"
P5_OUT_VIA = ("c, u = pad_xy('C15', '1'), pad_xy('U3', '1');"
              "v, w = (c[0] - 2.2, c[1]), (u[0] - 0.925, u[1] - 1.18);"
              "track('ISO_P12', 'F.Cu', [c, v], 0.5); via('ISO_P12', *v);"
              "track('ISO_P12', 'B.Cu', [v, w], 0.5); via('ISO_P12', *w);"
              "track('ISO_P12', 'F.Cu', [w, u], 0.5)")
# R7 fix round 1 (N-2 of R6's re-review), as swapped: C14.1, the other output capacitor, north
# of C15, to C15.1 on F.Cu round the two capacitors' INTAN_GND pads by 1.4 mm; and the same
# join through a B.Cu hop, its vias clear of every SMD pad by N-16's 0.2
P5_C15_AT = "c, e = pad_xy('C15', '1'), pad_xy('C14', '1');"
P5_C15 = (P5_C15_AT + "track('ISO_P12', 'F.Cu', [e, (e[0] - 1.4, e[1]), (e[0] - 1.4, c[1]), c], 0.5)")
P5_C15_VIA = (P5_C15_AT + "v, w = (e[0] - 2.2, e[1]), (e[0] - 2.2, c[1]);"
              "track('ISO_P12', 'F.Cu', [e, v], 0.5); via('ISO_P12', *v);"
              "track('ISO_P12', 'B.Cu', [v, w], 0.5); via('ISO_P12', *w);"
              "track('ISO_P12', 'F.Cu', [w, c], 0.5)")
# the NI island's planes, 1 mm inside its region (145, 0, 213, 90), and every NI bypass
# capacitor and optocoupler supply pin joined to them by a via beside it
NI_VIAS = ("via_beside_pads([(f'C{n}', p) for n in range(121, 135) for p in ('1', '2')]"
           " + [(f'U{u}', p) for u in range(56, 62) for p in ('9', '10', '15', '16')])")
NI_PLANES = ("zone('NI_GND', 'In1.Cu', 146, 1, 212, 89); zone('NI_5V', 'In4.Cu', 146, 1, 212, 89);"
             + NI_VIAS)
# J45's pin 53 (180.905, 7.005) cut out of the NI_GND plane by a notch from the back edge
NI_GND_NOTCH = ("zonepoly('NI_GND', 'In1.Cu', [(146, 1), (178.8, 1), (178.8, 8.7), (183.0, 8.7),"
                " (183.0, 1), (212, 1), (212, 89), (146, 89)]);"
                "zone('NI_5V', 'In4.Cu', 146, 1, 212, 89);" + NI_VIAS)
# K-35's base: the NI planes. Since fix round 1 the placement puts every optocoupler's
# capacitor within 5.0 mm of both its pins (C131 2.30 / 4.22 mm from U60 pins 15/16;
# check_breakout_placement's check 9), so the placed board is the base as it stands
K35_BASE = NI_PLANES
N4_STUBS = ("zone('NI_GND', 'In1.Cu', 146, 1, 212, 89);"
            "x, y = pad_xy('J45', '8'); track('NI_5V', 'F.Cu', [(x, y), (x, y - 2.0)], 0.6);"
            "x, y = pad_xy('J45', '14'); track('NI_5V', 'F.Cu', [(x, y), (x, y - 2.0)], 0.6)")
N4_ONE = ("zone('NI_GND', 'In1.Cu', 146, 1, 212, 89);"
          "x, y = pad_xy('J45', '8'); track('NI_5V', 'F.Cu', [(x, y), (x, y - 2.0)], 0.6)")


# +5V leaves Q10's source, pin 3 (ruling 161 (l), D3's replacement), north to a via 2.46 mm off,
# between C5 (DGND, west), R342 and F6 (north) and Q10's gate (east)
Q10_AT = "q = pad_xy('Q10', '3'); v = (q[0], q[1] - 2.46);"


def n1(w):
    return (Q10_AT + f"track('+5V', 'F.Cu', [q, v], {w}); via('+5V', *v);"
            "zone('+5V', 'In4.Cu', v[0] - 4.1, v[1] - 1.5, v[0] + 3.9, v[1] + 2.5)")


# D2 pad 2 to a via between C4 and TP2, and -12V's plane round it
def n2(w):
    return ("d = pad_xy('D2', '2'); v = (d[0] + 2.5, d[1] + 1.5);"
            f"track('-12V', 'F.Cu', [d, v], {w}); via('-12V', *v);"
            "zone('-12V', 'In4.Cu', v[0] - 2, v[1] - 1, v[0] + 4, v[1] + 5)")


def rv_n1(w):   # the reviewer's n1 (j1-review/mutate.py), with the track width varied
    return (Q10_AT + "y = v[1] + 0.1; e = (v[0] + 7.28, y);"
            "zone('+5V', 'F.Cu', v[0] - 0.8, v[1] - 0.6, v[0] + 0.8, v[1] + 3.6);"
            f"track('+5V', 'F.Cu', [(v[0], y), e], {w}); via('+5V', *e);"
            "zone('+5V', 'In4.Cu', e[0] - 5, e[1] - 4.1, e[0] + 0.6, e[1] + 3.9)")


# N-10's paths to R122 pad 1: up from Q10 to its via, along B.Cu down Q10's column and west by
# TP3's row (south of J56's pad and through TP3, +5V's own), up the DGND strip west of the NI
# island to a via beside R124, then a stub into R122's pad
N10_AT = Q10_AT + ("r = pad_xy('R122', '1'); lane = pad_xy('TP3', '1')[1];"
                   "far = (r[0] - 1.575, r[1] + 2.94);")
# the stub runs down the far via's column, west of the LED resistors' (R126, R124, R122, each
# pad 1 on +5V), to R122 pad 1's row, and east into that pad alone
N10_STUB = "track('+5V', 'F.Cu', [far, (far[0], r[1]), r], 0.5)"


def rv_n10(half):   # the reviewer's n10, with the strip's half width varied
    return (N10_AT + "track('+5V', 'F.Cu', [q, v], 1.0); via('+5V', *v);"
            "track('+5V', 'B.Cu', [v, (v[0], lane)], 2.0);"
            f"zone('+5V', 'B.Cu', far[0] + 0.5, lane - {half}, v[0] + 0.98, lane + {half});"
            "track('+5V', 'B.Cu', [(far[0] + 1, lane), (far[0], lane), far], 2.0);"
            "via('+5V', *far);" + N10_STUB)


def n10_tracks(w):
    return (N10_AT + "track('+5V', 'F.Cu', [q, v], 2.0); via('+5V', *v);"
            f"track('+5V', 'B.Cu', [v, (v[0], lane), (far[0], lane), far], {w});"
            "via('+5V', *far);" + N10_STUB)


# B-13: C162 pad 1 and U63 pad 1, both on the DGND side of the Intan line (x = 232); a pad's
# outer end is its end away from the line, its west end
B13_AT = "c, u = pad_xy('C162', '1'), pad_xy('U63', '1');"


def rv_b13(dx):   # the reviewer's b13, with where the track starts in C162 pad 1 varied
    return (B13_AT + f"track('DGND', 'F.Cu', [(c[0] + {dx}, c[1]), (u[0] + 0.18, u[1] + 1.75), u],"
            " 0.25)")


B13_DIRECT = B13_AT + ("track('DGND', 'F.Cu', [(c[0] - 0.325, c[1]), (u[0], u[1] + 2.75), u],"
                       " 0.25)")
B13_DETOUR = B13_AT + ("track('DGND', 'F.Cu', [(c[0] - 0.325, c[1]), (c[0] - 1.925, c[1] - 1.1),"
                       " (c[0] - 6.925, c[1] - 1.1), (c[0] - 6.925, u[1] + 2.75),"
                       " (u[0], u[1] + 0.75)], 0.25)")
# U56 pad 2 on the DGND side of the NI side line (x = 145): its outer end is 0.975 mm west
B13A = ("x, y = pad_xy('U56', '2');"
        "track('EVT_D0_BUF', 'F.Cu', [(x + {dx}, y), (x - 3.025, y)])")
B16 = "x, y = pad_xy('U63', '1'); track('ISO_5V', 'B.Cu', [(x - {a}, y), (x - {b}, y)])"
# U2 pad 1 (228.19, 49.28) is its primary DGND pin; its secondary pins are east, pad 2 on the
# same row at x = 243.43
B16S = "x, y = pad_xy('U2', '1'); track('DGND', 'B.Cu', [(x, y), ({x2}, y)])"
# B-17: the Intan line's AGND-facing stretch is y = 70, x 232 to 286.5; two AGND crossings
# (one sense trace per B-17 signal) are allowed, a third is not
AGND2 = ";".join(f"track('AGND', 'F.Cu', [({x}, 68), ({x}, 71.5)])" for x in (240.0, 240.8))
AGND3 = AGND2 + ";track('AGND', 'F.Cu', [(241.6, 68), (241.6, 71.5)])"
# B-18: A_PD2_NI_BUF joined whole (U32 pins 14 and 13, C51 pad 2 and R85 pad 1, so its
# length decides), and from R85 pad 1 to a via, south on In2.Cu in the AGND east of the Intan
# island (x = 300.6) and west by y = 73.5 to a via below U41, and up x = 271.635 into U41 pin
# 3, across y = 70 once; its AGND sense trace from U41 pin 2 down x =
# 270.365 to a via, then on In3.Cu east by y = 74.5 and up x = 290 to a via and pour beside U32
B18_SIG = ("p3 = pad_xy('U41', '3'); p2 = pad_xy('U41', '2'); s = pad_xy('R85', '1');"
           "u14 = pad_xy('U32', '14'); u13 = pad_xy('U32', '13'); c51 = pad_xy('C51', '2');"
           "JOIN = [[u13, u14, (c51[0], u14[1]), c51], [(c51[0], u14[1]), (s[0], 21.4), s]];"
           "SIG = [[s, (300.6, 18.8)], [(300.6, 18.8), (300.6, 73.5), (p3[0], 73.5)], [(p3[0], 73.5), p3]];"
           "[track('A_PD2_NI_BUF', 'F.Cu', j) for j in JOIN];"
           "track('A_PD2_NI_BUF', 'F.Cu', SIG[0]); via('A_PD2_NI_BUF', 300.6, 18.8);"
           "track('A_PD2_NI_BUF', 'In2.Cu', SIG[1]); via('A_PD2_NI_BUF', p3[0], 73.5);"
           "track('A_PD2_NI_BUF', 'F.Cu', SIG[2]);"
           "L = lambda pts: sum(((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2) ** 0.5"
           " for a, c in zip(pts, pts[1:]));"
           "Lm = sum(L(j) for j in JOIN + SIG);"
           "track('AGND', 'F.Cu', [p2, (p2[0], 74.5)]); via('AGND', p2[0], 74.5);")


def b18_sense(dy):   # the sense trace, dy shorter than A_PD2_NI_BUF
    # east by y = 74.5 with a jog south (x 280 to 283) that takes up the length, then north
    # up x = 290 to a via and pour at (291.5, 32), 8.1 mm from U32
    return (B18_SIG + "SEN0 = [(p2[0], 74.5), (290.0, 74.5), (290.0, 32.0), (291.5, 32.0)];"
            f"h = (Lm - L([p2, (p2[0], 74.5)]) - L(SEN0) - {dy}) / 2;"
            "SEN = [(p2[0], 74.5), (280.0, 74.5), (280.0, 74.5 + h), (283.0, 74.5 + h),"
            " (283.0, 74.5)] + SEN0[1:];"
            "track('AGND', 'In3.Cu', SEN); via('AGND', 291.5, 32.0);"
            "zone('AGND', 'In1.Cu', 290.1, 30.0, 292.9, 34.0)")


B18_FAR = (B18_SIG + "track('AGND', 'In3.Cu', [(p2[0], 74.5), (250.0, 74.5)]);"
           "via('AGND', 250.0, 74.5); zone('AGND', 'In1.Cu', 248, 72.5, 252, 76.5)")
B18_NOSENSE = (B18_SIG.replace("track('AGND', 'F.Cu', [p2, (p2[0], 74.5)]); via('AGND', p2[0], 74.5);", "")
               + "zone('AGND', 'In1.Cu', 288.6, 22, 291.4, 28)")


# N-9: the USB pair, 10 mm long and 0.45 mm apart, over a 14 x 5 mm DGND pour in open DGND board
def n9(dm_len=10.0, dm_off=0.45, pour_w=14, vbus=False):
    return ("x0, y0 = spot(14, 5, 'DGND', 'all'); ux, uy = x0 + 2, y0 + 2;"
            "track('USB_DP_PI', 'F.Cu', [(ux, uy), (ux + 10, uy)], 0.2);"
            f"track('USB_DM_PI', 'F.Cu', [(ux, uy + {dm_off}), (ux + {dm_len}, uy + {dm_off})], 0.2);"
            f"zone('DGND', 'In1.Cu', x0, y0, x0 + {pour_w}, y0 + 5)"
            + (";x, y = pad_xy('J18', '1'); track('USB_VBUS_PI', 'F.Cu', [(x, y), (x - 2, y)])"
               if vbus else ""))


# K-33: EVT_D0_BUF's pins on U8, U70 and U56, read from the board's own nets: ruling 117 moved
# the pair's channel (pin 18 to 14), and the pins typed here went on naming another net's pads
PIN_OF = ("pin_of = lambda ref, n: next(p.GetNumber() for p in"
          " b.FindFootprintByReference(ref).Pads() if p.GetNetname() == n);")


# S-8 judges what a plane feeds (ruling 126 as amended, R29), so each board has vias of the
# plane's net. NI_GND's plane pinched to `w` mm at x = 188 by two notches, with a via on each
# side; 0 cuts it in two. These probes stand in the NI island's open middle, x 158 to 212 and
# y 40 to 60, clear of its parts (fix round 1: rev B's x 10 to 62, y 140 to 160, moved by
# (+148, -100), the same shapes)
NECK_VIAS = "; via('NI_GND', 163, 50); via('NI_GND', 203, 50)"


def necked(w):
    return necked_plane(w) + NECK_VIAS


def necked_plane(w):
    y0, y1 = 50 - w / 2, 50 + w / 2
    if not w:
        return "zone('NI_GND', 'In1.Cu', 158, 40, 187, 60); zone('NI_GND', 'In1.Cu', 189, 40, 208, 60)"
    return ("zonepoly('NI_GND', 'In1.Cu', [(158, 40), (186, 40), (186, %s), (190, %s), (190, 40),"
            " (208, 40), (208, 60), (190, 60), (190, %s), (186, %s), (186, 60), (158, 60)])"
            % (y0, y0, y1, y1))


# The review's three S-8 probes (task 11m fix round 1), each with what makes it a fault: a 30
# mm strip with a via at one end; a plane with a 30 mm finger 1.0 mm wide, a via in the plane
# and, with `tip`, one at the finger's end; and a 4 x 3 mm lobe with a via in it, on a neck
def strip(w):
    return f"zone('NI_GND', 'In1.Cu', 158, {50 - w / 2}, 188, {50 + w / 2}); via('NI_GND', 160, 50)"


def finger(tip):
    return ("zonepoly('NI_GND', 'In1.Cu', [(158, 40), (180, 40), (180, 49.5), (210, 49.5),"
            " (210, 50.5), (180, 50.5), (180, 60), (158, 60)]); via('NI_GND', 160, 50)"
            + ("; via('NI_GND', 209.4, 50)" if tip else ""))


def lobe(w):
    y0, y1 = 50 - w / 2, 50 + w / 2
    return (f"zonepoly('NI_GND', 'In1.Cu', [(158, 40), (188, 40), (188, {y0}), (190, {y0}),"
            f" (190, 48.5), (194, 48.5), (194, 51.5), (190, 51.5), (190, {y1}), (188, {y1}),"
            " (188, 60), (158, 60)]); via('NI_GND', 160, 50); via('NI_GND', 192, 50)")


# What S-8 leaves out, a pad's own relief, must not hide a neck: +12V's plane with a 3.6 mm
# neck whose middle is TP1 (2.0 mm, at (253.25, 80.5)), joined solid, then by thermal spokes.
# The spokes leave 0.4 mm of copper on each side of the relief, all that feeds the far via.
# (The plane stops at x = 242, clear of J1's pins, and at y = 72, below the Intan band.)
def relieved(thermal):
    return ("zonepoly('+12V', 'In4.Cu', [(242, 72), (251, 72), (251, 78.7), (255.5, 78.7),"
            " (255.5, 72), (270, 72), (270, 89), (255.5, 89), (255.5, 82.3), (251, 82.3),"
            " (251, 89), (242, 89)]); via('+12V', 244, 74.5); via('+12V', 267, 86.5)"
            + ("; [(q.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL),"
               " q.SetThermalReliefGap(F(0.4)), q.SetThermalReliefSpokeWidth(F(0.6)))"
               " for q in b.Zones() if q.GetZoneName() == 'test_+12V_In4.Cu']" if thermal else ""))


# J45's pin field on NI_GND's plane, poured as stage 2 pours it but for the clearance, with a
# via in the plane south of it (the NI island, 1 mm inside its region). At 0.2 mm the web beside
# J45.4 (listed at 0.70 mm, ruling 131) is 0.73 mm; at 0.25 it is 0.63
def j45_field(clearance=0.2, net="NI_GND", layer="In1.Cu"):
    return (f"zone('{net}', '{layer}', 146, 1, 212, 89); via('{net}', 196, 60);"
            f"[(q.SetLocalClearance(F({clearance})),"
            " q.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL), q.SetThermalReliefGap(F(0.4)),"
            " q.SetThermalReliefSpokeWidth(F(0.6)))"
            f" for q in b.Zones() if q.GetZoneName() == 'test_{net}_{layer}']")


# NI_5V's field cut across at y = 20, 11 mm south of J45's pin rows, by RWD_BTN on In4.Cu
# from beyond one edge of the plane to beyond the other, but for a gap at x = 180
NI5V_GAP = (j45_field(net="NI_5V", layer="In4.Cu")
            + ";track('RWD_BTN', 'In4.Cu', [(145.6, 20), (180, 20)], 0.25)"
            ";track('RWD_BTN', 'In4.Cu', [(180 + {}, 20), (212.4, 20)], 0.25)")


# N-17: a victim on In2.Cu, 5 mm long in open AGND board, and RWD_BTN on In3.Cu along `pts`,
# from the victim's start
def xt(victim, pts):
    return ("x, y = spot(5, 8, 'AGND', 'all'); y += 2;"
            f"track('{victim}', 'In2.Cu', [(x, y), (x + 5, y)]);"
            f"track('RWD_BTN', 'In3.Cu', [(x + i, y + j) for i, j in {pts}], 0.2)")


# the witness's node, 100 mm of it, and its aggressors from 30 mm along it
XT_WIT = ("wx, wy = spot(100, 6, 'DGND', 'all'); wy += 3;"
          "track('RWD_WIT_CLAMP', 'In3.Cu', [(wx, wy), (wx + 100, wy)], 0.2)")


def xt_run(mm):
    return f"track('EVT_D0_BUF', 'In2.Cu', [(wx + 30, wy), (wx + 30 + {mm}, wy)], 0.2)"


# The review's two N-17 probes (task 11m fix round 1): a wide aggressor `off` mm from the
# victim's centre line, centre to centre. FAN_12V, 0.8 mm, beside an internal analog net for
# 30 mm; P5_FUSED, 1.0 mm, beside the witness for 15 mm
def xt_fan(off):
    return ("x, y = spot(30, 4, 'AGND', 'all');"
            "track('A_PD1', 'In2.Cu', [(x, y), (x + 30, y)]);"
            f"track('FAN_12V', 'In3.Cu', [(x, y + {off}), (x + 30, y + {off})], 0.8)")


def xt_fused(off):
    return (XT_WIT + f";track('P5_FUSED', 'In2.Cu', [(wx + 30, wy + {off}), (wx + 45, wy + {off})],"
            " 1.0)")


def xt_beside(*offs, mm=6):   # EVT_D0_BUF along the witness at each offset
    return XT_WIT + "".join(f";track('EVT_D0_BUF', 'In2.Cu', [(wx + 30, wy + {y}),"
                            f" (wx + 30 + {mm}, wy + {y})], 0.2)" for y in offs)


# the witness's margin, from the source the judge reads it from, not from the judge
_WIT = cbp.toml_numbers("reward_witness_pullup")
WIT_MV = f"{1000 * (_WIT['v_dark_worst_v'] - _WIT['v_ih_v'] - _WIT['guard_v']):.0f} mV"


def k33(jx):
    # rev B fiber: U70 stands 9 mm west of U8, so the junction is jx mm west of U8's pin
    return (PIN_OF + "a, c, l = (pad_xy(r, pin_of(r, 'EVT_D0_BUF')) for r in ('U8', 'U70', 'U56'));"
            "via('EVT_D0_BUF', *a); via('EVT_D0_BUF', *c); via('EVT_D0_BUF', *l);"
            f"j = (a[0] - {jx}, a[1]);"
            "track('EVT_D0_BUF', 'B.Cu', [a, j]); track('EVT_D0_BUF', 'B.Cu', [j, c]);"
            "track('EVT_D0_BUF', 'B.Cu', [j, l])")


def k23(shld_len=5, shld_via=False):   # MISC2's pair (MISC1 went with ruling 157)
    return ("kx, ky = spot(8, 2, 'AGND');"
            "track('A_MISC2_MID', 'F.Cu', [(kx, ky), (kx + 5, ky)]);"
            f"track('A_MISC2_SHLD_MID', 'F.Cu', [(kx, ky + 2), (kx + {shld_len}, ky + 2)])"
            + (";via('A_MISC2_SHLD_MID', kx, ky + 2)" if shld_via else ""))


# N-16: a via on C29 pad 1's own net (RWD_BTN), 0.25 mm right of the pad (its edge is 0.475 mm
# from its centre). The controls put one in the pad, and one 0.10 mm from it.
N16_VIA = "x, y = pad_xy('C29', '1'); via('RWD_BTN', x + {}, y)"
N16_BASE = N16_VIA.format(1.025)
# For the U3 cases: an INTAN_GND via in open island too, so that B-16 (which looks at
# INTAN_GND copper) is not N/A on the base and PASS on the board with the U3 via.
N16_INTAN = N16_BASE + ";via('INTAN_GND', *spot(0, 0, 'INTAN', 'all', clear=1.0))"
# R7 fix round 1 (M-5): K-4/clear grows the Intan barcode's vias as well as its tracks, and
# tests INTAN_AO* pads on every part, not only the INA105s'. The base: the barcode track and
# an INTAN_AO1 track 7 mm apart, and N16_BASE's via so N-16 is judged on both boards
K4_VIA_BASE = (BINTAN + ";track('INTAN_AO1', 'F.Cu', [(bx, by + 7), (bx + 4, by + 7)]);" + N16_BASE)
# FIXED's clause names carry the fiber board's counts: the panel connectors, the eleven
# straddlers, NT1 and J1; and the placed board's rule areas
FIXED_PARTS, RULE_AREAS = "46 fixed parts", "the 24 rule areas"


# EVT_D0_BUF's two driver pins as the netlist contract has them (ruling 117: U8.14, U70.14)
D0_PINS = [f"{r}.{n}" for u in ("U8", "U70") for r, n, *_ in json.loads(
    (HW / "netlist-contract.json").read_text())["nets"]["EVT_D0_BUF"] if r == u]


# Each case: (check, clause prefix, base, control, evidence the control must print,
#             clause status on the base [PASS unless stated]).
CASES = {
    "G-10/foreign": ("G-10", "only G-11 nets cross", G10,
                     G10 + ";track('RWD_BTN', 'F.Cu', [(230, 90), (234, 90)])", "RWD_BTN on F.Cu"),
    "G-10/twice": ("G-10", "each G-11 net crosses once", G10,
                   G10 + ";track('PD1_COMP_PFI', 'B.Cu', [(230, 87), (234, 87)])",
                   "PD1_COMP_PFI crosses 2 times"),
    "G-10/corridor-y": ("G-10", "every crossing at y", G10,
                        "track('PD1_COMP_PFI', 'F.Cu', [(230, 86), (234, 86)]);"
                        "track('I2C_SCL', 'F.Cu', [(230, 190), (234, 190)])",
                        "I2C_SCL on F.Cu at (232, 190.00)"),
    "G-10/one-corridor": ("G-10", "one corridor", G10,
                          "track('PD1_COMP_PFI', 'F.Cu', [(230, 86), (234, 86)]);"
                          "track('I2C_SCL', 'F.Cu', [(230, 96), (234, 96)])",
                          "gap of 10.00 mm between y = 86.00 and 96.00"),
    # ruling 179 (b), (c): a PACKAGE_CROSSINGS net crosses at its own converter, outside the
    # corridor (G10_PKG: DAC_FAULT on B.Cu at y = 151, 4 mm from U80's centre). Any other net
    # there, the same net far from its package, a net at a package not its own, and a package
    # net that also crosses in the corridor each fail
    "G-10/pkg-foreign": ("G-10", "only G-11 nets cross", G10_PKG, G10 + G10_AT_U80.format(net="RWD_BTN"),
                         "RWD_BTN on B.Cu at (232, 151.00)"),
    "G-10/pkg-far": ("G-10", "every crossing at y", G10_PKG,
                     G10 + ";track('DAC_FAULT', 'B.Cu', [(230, 200), (234, 200)])",
                     "DAC_FAULT on B.Cu at (232, 200.00)"),
    "G-10/pkg-wrong": ("G-10", "every crossing at y", G10_PKG, G10 + G10_AT_U80.format(net="AADC_FMT"),
                       "AADC_FMT on B.Cu at (232, 151.00)"),
    "G-10/pkg-twice": ("G-10", "each G-11 net crosses once", G10_PKG,
                       G10_PKG + ";track('DAC_FAULT', 'F.Cu', [(230, 90), (234, 90)])",
                       "DAC_FAULT crosses 2 times"),
    # fix round 2: once at each of its three packages passes (the base); twice at one fails
    "G-10/pkg-again": ("G-10", "each G-11 net crosses once", G10_THREE,
                       G10_THREE + ";track('DAC_FAULT', 'B.Cu', [(230, 151.8), (234, 151.8)])",
                       "2 at U80"),
    # fix round 3: complete, a package net crosses at every one of its packages; DAC_FAULT at
    # U80 and U81 only (G10_THREE without its U116 crossing) fails
    "G-10/pkg-short": ("G-10", "each package net crosses at each of its packages", G10_THREE,
                       G10_THREE.replace(";track('DAC_FAULT', 'B.Cu', [(230, 177), (234, 177)])", ""),
                       "DAC_FAULT crosses at U80, U81 of its packages, not at U116"),
    "K-2": ("K-2", "no barcode copper in AGND", BC.format("DGND"), BC.format("AGND"),
            say("track BARCODE_BUF B.Cu w0.25 (#,#)-(#,#) on B.Cu: # mm2 inside AGND")),
    "K-4/island": ("K-4", "inside its own island", BNI, BNI_OUT, "outside the NI island"),
    # SHORT on a net not yet joined (a stub): NOT CHECKED on the base, never PASS (R2 fix
    # round 1, M-1); the control's detour is over 1.5x already, a FAIL
    "K-4/short": ("K-4", "the shortest path", BNI,
                  BNI + ";x, y = spot(40, 9, 'NI'); track('BARCODE_NI', 'F.Cu',"
                  " [(x + 40 * (k % 2), y + 3 * (k // 2)) for k in range(8)])",
                  "over 1.5x", "NOT CHECKED"),
    "K-4/clear": ("K-4", "Intan barcode clear", BINTAN,
                  BINTAN + ";track('INTAN_AO1', 'F.Cu', [(bx, by + 1), (bx + 4, by + 1)])",
                  "within 2.5 mm of track INTAN_AO1"),
    # R7 fix round 1 (M-5): a barcode via 1.7 mm from INTAN_AO1's track (the tracks stay
    # 7 mm apart), and a barcode track 1.35 mm from R103.2, an INTAN_AO1 pad on a part
    # that is not an INA105
    "K-4/clear-via": ("K-4", "Intan barcode clear", K4_VIA_BASE,
                      K4_VIA_BASE + ";via('BARCODE_INTAN', bx + 2, by + 5)",
                      say("via BARCODE_INTAN (#,#) within 2.5 mm of track INTAN_AO1")),
    "K-4/clear-aopad": ("K-4", "Intan barcode clear", BINTAN,
                        BINTAN + ";x, y = pad_xy('R103', '2'); track('BARCODE_INTAN', 'F.Cu',"
                        " [(x - 0.725, y + 1.95), (x - 0.225, y + 1.95)])",
                        "within 2.5 mm of R103.2"),
    # ruling 158: J59 and the converters on the split have pads on both too, and are named
    "G-1/pads": ("G-1", "only NT1 has pads on both", G1, G1 + ";set_pad_net('C9', '1', 'AGND')",
                 "pads on both, and not named: ['C9']"),
    "G-1/overlap": ("G-1", "no AGND/DGND pour overlap", G1,
                    "zone('AGND', 'In1.Cu', 300, 100, 310, 110);"
                    "zone('DGND', 'In2.Cu', 305, 105, 315, 115)", "pour overlap"),
    "G-1/H1": ("G-1", "the 13 holes of MECHANICAL", H1.format(3.5), "may_touch('H1.');" + H1.format(0.5),
               "copper touches H1"),
    "G-3/tie": ("G-3", "only its tie joins", FANF, FANF + ";set_pad_net('C161', '1', 'FAN_RTN')",
                "FAN_RTN: parts joining it to DGND"),
    "G-3/plane": ("G-3", "not poured on an inner layer", FANF,
                  "zone('FAN_RTN', 'In1.Cu', 100, 40, 110, 50)", "FAN_RTN poured on an inner layer"),
    "G-3/power-layer": ("G-3", "not poured on an inner layer", FANF,
                        "zone('FAN_RTN', 'In4.Cu', 100, 40, 110, 50)",
                        "FAN_RTN poured on an inner layer"),
    "G-4": ("G-4", "NT2 within", TRIVIAL, TRIVIAL + ";move('NT2', 150.0, 98.5)", "NT2 at (150.00,98.50)"),
    "G-5/distance": ("G-5", "NT3 within", CHASSIS, CHASSIS + ";move('NT3', 145.0, 101.5)",
                     "NT3 at (145.00,101.50)"),
    "G-5/pour": ("G-5", "no CHASSIS_GND pour", CHASSIS,
                 CHASSIS + ";zone('CHASSIS_GND', 'B.Cu', 155, 70, 160, 75)", "CHASSIS_GND poured"),
    "G-5/trace": ("G-5", "J56 reaches NT3 by tracks", CHASSIS, CHASSIS_CUT,
                  "does not reach NT3 pad 1"),
    "G-6/distance": ("G-6", "NT4 within", TRIVIAL, TRIVIAL + ";move('NT4', 125.0, 160.0)",
                     say("NT4 pad 1 NT4.1 (125.00,#) is # mm from U63 pad 6")),
    "G-6/pins": ("G-6", "ISO_5V_RTN has exactly its five pins", TRIVIAL,
                 TRIVIAL + ";set_pad_net('TP7', '1', 'ISO_5V_RTN')", "('TP7', '1')"),
    "G-7": ("G-7", "the four ties as drawn", TRIVIAL,
            TRIVIAL + ";fpid('NT3', 'NetTie', 'NetTie-2_SMD_Pad0.5mm')", "NT3 is NetTie-2_SMD_Pad0.5mm"),
    "G-16/bare": ("G-16", "unused pins bare", G16,
                  "may_touch('J2.61'); track('AGND', 'F.Cu', [pad_xy('J2', '62'), pad_xy('J2', '61')])",
                  "(unconnected-(J2-Pad61)) touched"),
    "G-16/pin62": ("G-16", "pin 62 on AGND", TRIVIAL, TRIVIAL + ";set_pad_net('J2', '62', 'DGND')",
                   "J2 pad 62 is on DGND"),
    "G-17": ("G-17", "no pour on the net", routed("AO_GND_TPC"),
             routed("AO_GND_TPC") + ";" + POUR_ZONE.format(net="AO_GND_TPC"), "on AO_GND_TPC"),
    # ruling 181 (c): the line-out taps' shield legs, R274's and R275's, are held as the
    # eye tracker's are (the *_SHLD nets went with the rig's BNC inputs, ruling 157)
    "G-18": ("G-18", "no pour on the net", routed("A_MISC2_AOG"),
             routed("A_MISC2_AOG") + ";" + POUR_ZONE.format(net="A_MISC2_AOG"), "on A_MISC2_AOG"),
    # ruling 88: the shield legs task 3 added are held as the shields are
    "G-18/leg": ("G-18", "no pour on the net", routed("A_EYE_LX_INN"),
                 routed("A_EYE_LX_INN") + ";" + POUR_ZONE.format(net="A_EYE_LX_INN"),
                 "on A_EYE_LX_INN"),
    "G-19": ("G-19", "no pour on the net", routed("ACCESIO_AGND"),
             routed("ACCESIO_AGND") + ";" + POUR_ZONE.format(net="ACCESIO_AGND"), "on ACCESIO_AGND"),
    "G-20/pour": ("G-20", "no pour on the net", routed("ACCESIO_SHELL"),
                  routed("ACCESIO_SHELL") + ";" + POUR_ZONE.format(net="ACCESIO_SHELL"),
                  "on ACCESIO_SHELL"),
    "G-20/R224": ("G-20", "R224 within", TRIVIAL, TRIVIAL + ";move('R224', 280.0, 228.0)",
                  say("R224.1 (280.00,#) to J19.SH")),
    "S-7/layer": ("S-7", "each plane net on its plane layer", S7,
                  S7 + ";zone('NI_GND', 'In4.Cu', 180, 50, 190, 60)", "S-6/S-7 put NI_GND on In1.Cu"),
    # ruling 123: one ground plane, so no ground and no rail on a layer the stack added (the
    # rail on L5 is right, the same rail on L2 is not)
    "S-7/rail-layer": ("S-7", "each plane net on its plane layer",
                       "zone('NI_5V', 'In4.Cu', 160, 40, 170, 50)",
                       "zone('NI_5V', 'In4.Cu', 160, 40, 170, 50);"
                       "zone('NI_5V', 'In1.Cu', 180, 40, 190, 50)", "S-6/S-7 put NI_5V on In4.Cu"),
    # the flood check on the two signal layers: a signal net's pour (a ground's would fail the
    # clause above too), on each of them
    "S-7/flood-L3": ("S-7", "no pour on L3 or L4", S7,
                     S7 + ";zone('RWD_BTN', 'In2.Cu', 100, 40, 110, 50)", "RWD_BTN on In2.Cu"),
    "S-7/flood-L4": ("S-7", "no pour on L3 or L4", S7,
                     S7 + ";zone('RWD_BTN', 'In3.Cu', 100, 40, 110, 50)", "RWD_BTN on In3.Cu"),
    # ruling 124: the stack as the board file has it. The controls change the placed board's
    # own file after it is saved: two layers' names swapped in the stack-up, and a stack whose
    # thick prepreg is moved beside L2, so L3's nearest plane is L5
    "S-1/layers": ("S-1", "six copper layers", TRIVIAL, TRIVIAL + ";b.SetCopperLayerCount(4)",
                   "S-1 asks for"),
    "S-1/nearest": ("S-1", "each signal layer's nearest plane", TRIVIAL,
                    TRIVIAL + ";EDIT.append(('(thickness 0.43)', '(thickness 1.43)', 1))",
                    "In2.Cu: In1.Cu at 1.430 mm, In4.Cu at 0.626 mm"),
    # ruling 126: a plane necked to 1.8 mm by two notches against one necked to 2.6, a via on
    # each side, and a plane in two pieces
    "S-8/neck": ("S-8", "every plane feeds its contacts", necked(2.6), necked(1.8),
                 "NI_GND on In1.Cu: via (203.00, 50.00) is reached only through copper 1.79"),
    # at the floor: 2.0 mm holds, 1.96 does not, though NECK's 0.1 mm steps read both as 2.0
    "S-8/at-floor": ("S-8", "every plane feeds its contacts", necked(2.0), necked(1.96),
                     "is reached only through copper 1.9"),
    "S-8/cut": ("S-8", "every plane feeds its contacts", necked(2.6), necked(0),
                "NI_GND on In1.Cu: in 2 pieces"),
    # the review's three probes: copper that erodes away raises no count of pieces
    "S-8/strip": ("S-8", "every plane feeds its contacts", strip(2.6), strip(1.0),
                  "NI_GND on In1.Cu: no copper in it is 2.0 mm wide"),
    "S-8/finger": ("S-8", "every plane feeds its contacts", finger(False), finger(True),
                   "via (209.40, 50.00) is reached only through copper "),
    "S-8/lobe": ("S-8", "every plane feeds its contacts", lobe(2.4), lobe(1.5),
                 "via (192.00, 50.00) is reached only through copper 1."),
    # ruling 131: a listed pin is held to its own floor (fix round 1: ten of its entries hold
    # on the fiber board, ruling 181 (h)); task 11: J45.4's is ruling 185's 0.48. A 0.25 mm
    # clearance leaves it 0.63, over that floor; 0.30 mm thins it to 0.28, under it (task 11
    # fix round 1: a web that is there but too thin, which only the floor can fail)
    "S-8/listed": ("S-8", "every plane feeds its contacts", j45_field(), j45_field(0.30),
                   say("J45.4 at (#, #) is reached only through copper 0.28 mm wide, "
                   "under its listed 0.48 mm")),
    # and 0.35 mm closes J45.4's web altogether
    "S-8/listed-cut": ("S-8", "every plane feeds its contacts", j45_field(), j45_field(0.35),
                       say("J45.4 at (#, #) is cut off from the plane, under its listed "
                       "0.48 mm")),
    # ruling 132: and only near the pin. NI_5V's field with no via beside J45, so the listed
    # J45.8 and .14 are its only contacts there, against the same with a 1.0 mm gap in the
    # plane 11 mm south of them (RWD_BTN, 0.25 mm, in a 1.65 mm opening at 0.2 mm clearance)
    "S-8/listed-far": ("S-8", "every plane feeds its contacts", NI5V_GAP.format(5.0),
                       NI5V_GAP.format(1.65), say("J45.8 at (#, #) is reached only "
                       "through copper 0.73 mm wide; its listed 0.70 mm holds only near the pin")),
    # and the exclusion's own: a neck through a pad's thermal relief is a neck
    "S-8/relief": ("S-8", "every plane feeds its contacts", relieved(False), relieved(True),
                   "+12V on In4.Cu: via (244.00, 74.50) is reached only through copper 0.40 mm wide"),
    # N-17 (ruling 125), each victim class: an internal analog net and RWD_BTN on the other
    # signal layer 2 mm away, then crossing it; a comparator input the same; a connector-side
    # analog net crossed at 90 degrees, then run along for 3 mm; the witness's 100 mm node
    # faced over 3 mm, then over 12 mm
    "N-17/none": ("N-17", "no aggressor faces", xt("A_PD1", "[(0, 2), (0, 6)]"),
                  xt("A_PD1", "[(2, -2), (2, 2)]"), "RWD_BTN faces A_PD1"),
    # rev B fiber: U54, the accelerometer's trigger comparator, is the one comparator left;
    # its threshold input ACC_TRIG_THR is the victim
    "N-17/comparator": ("N-17", "no aggressor faces", xt("ACC_TRIG_THR", "[(0, 2), (0, 6)]"),
                        xt("ACC_TRIG_THR", "[(2, -2), (2, 2)]"), "RWD_BTN faces ACC_TRIG_THR"),
    # AGND is no victim, though U54's unused pins are tied to it (ruling 132); an input is
    "N-17/ground": ("N-17", "no aggressor faces", xt("AGND", "[(2, -2), (2, 2)]"),
                    xt("ACC_TRIG_THR", "[(2, -2), (2, 2)]"), "RWD_BTN faces ACC_TRIG_THR"),
    "N-17/crossing": ("N-17", "an aggressor only crosses",
                      xt("A_ACC_NI", "[(2, -2), (2, 2)]"),
                      xt("A_ACC_NI", "[(1, 0.2), (4, 0.2)]"),
                      "over a 45 degree crossing's 0.116 pF"),
    "N-17/logic": ("N-17", "a logic node's dip", XT_WIT + ";" + xt_run(3), XT_WIT + ";" + xt_run(12),
                   f"RWD_WIT_CLAMP: 578 mV of {WIT_MV}", "NOT CHECKED"),
    # the review's two probes, each against the same track 3 mm away; then one net on both
    # sides of the witness against one side, and a track past 0.75 mm for 95 mm (the tail)
    "N-17/wide": ("N-17", "no aggressor faces", xt_fan(3.0), xt_fan(0.8), "FAN_12V faces A_PD1"),
    "N-17/wide-logic": ("N-17", "a logic node's dip", xt_fused(3.0), xt_fused(0.5),
                        f"RWD_WIT_CLAMP: 677 mV of {WIT_MV}", "NOT CHECKED"),
    # (the fiber board's witness holds about 0.5 V, not rev B's 230 mV (ruling 160 (c)): these
    # run longer, and the tail is a track past 0.75 mm on each side)
    "N-17/both-sides": ("N-17", "a logic node's dip", xt_beside(0.3, mm=12), xt_beside(0.3, -0.3, mm=12),
                        f"RWD_WIT_CLAMP: 590 mV of {WIT_MV}", "NOT CHECKED"),
    "N-17/tail": ("N-17", "a logic node's dip", xt_beside(2.5, -2.5, mm=65), xt_beside(0.8, -0.8, mm=65),
                  f"RWD_WIT_CLAMP: 595 mV of {WIT_MV}", "NOT CHECKED"),
    # one pour on each, so that S-8 (a plane in two pieces) passes both
    "S-7/region": ("S-7", "each plane-net pour inside", S7,
                   "zone('NI_GND', 'In1.Cu', 102, 125, 110, 133)", "outside the NI region"),
    "X-6": ("X-6", "post-mount pads clear", X6.format(2.52), X6.format(1.92),
            say("J5.(unnumbered) (#,#) (no net) touched")),
    "P-5/pin7": ("P-5", "pin 7 gets no copper", P5,
                 P5 + ";x, y = pad_xy('U3', '7'); track('unconnected-(U3-DNC-Pad7)', 'F.Cu',"
                 " [(x, y), (x, y - 1.5)])", say("U3.7 (#,#) (DNC) touched")),
    "P-5/short": ("P-5", "FB and NR/SS on short traces", P5,
                  P5 + ";x, y = spot(4, 9, 'INTAN');"
                  "track('U3_FB', 'F.Cu', [(x, y), (x + 4, y), (x + 4, y + 9)])",
                  "over 1.5x", "NOT CHECKED"),
    "P-5/caps": ("P-5", "input and output capacitors", P5, P5 + ";move('C14', 262.0, 40.0)",
                 say("C14.1 (262.00,#) to U3.1 (#,#)")),
    # task 11e fix round 1 (I-1): the ground pads side by side (5.4 mm, under the limit) and the
    # rail pad 9.57 mm off: the clause measured the nearest pads on any shared net, and passed
    "P-5/caps-ground": ("P-5", "input and output capacitors", P5, P5 + "; " + AT_GROUND,
                        say("C14.1 (#,#) to U3.1 (#,#): 9.# mm")),
    "P-5/caps-C15": ("P-5", "input and output capacitors", P5, P5 + ";move('C15', 262.0, 40.0)",
                     say("C15.1 (262.00,#) to U3.1 (#,#)")),
    "P-5/caps-C21": ("P-5", "input and output capacitors", P5, P5 + ";move('C21', 276.0, 40.0)",
                     say("C21.1 (276.00,#) to U4.5 (#,#)")),
    # the same fault among the FB parts: R2's ground pad beside U3's PowerPAD, its FB pad not at
    # the FB pin; and R1, the one listed exception, past its own 7 mm with its other pad at OUT
    "P-5/fbnr-ground": ("P-5", "FB and NR/SS parts", P5, P5 + "; " + R2_AT_GROUND,
                        say("R2.1 (#,#) to U3.2 (#,#): 8.# mm")),
    "P-5/fbnr-R1": ("P-5", "FB and NR/SS parts", P5, P5 + "; " + R1_AT_OUT,
                    say("R1.2 (#,#) to U3.2 (#,#): 7.# mm")),
    # rev B (ruling 89): U4 is the ADP7182, its input capacitor C17 at VIN, pin 2
    "P-5/caps-U4": ("P-5", "input and output capacitors", P5, P5 + ";move('C17', 276.0, 40.0)",
                    say("C17.1 (276.00,#) to U4.2 (#,#)")),
    # R6 fix round 1: C14.1 to U3's OUT pin by one F.Cu track, against the same join through
    # a via hop on B.Cu (both carry N16_BASE's via, so N-16 is PASS on both)
    # (R7 fix round 1: C15 is judged too, and shares C14's net, so both boards join it)
    "P-5/no-via": ("P-5", "each input and output capacitor joins its pin with no via",
                   P5 + ";" + P5_OUT + ";" + P5_C15 + ";" + N16_BASE,
                   P5 + ";" + P5_OUT_VIA + ";" + P5_C15 + ";" + N16_BASE,
                   say("C15.1 (#,#) reaches U3.1 (#,#) only through a via")),
    # R7 fix round 1 (N-2): the second output capacitor (since fix round 3 C14, north of C15)
    # joined to U3's OUT only through a B.Cu hop
    "P-5/no-via-C15": ("P-5", "each input and output capacitor joins its pin with no via",
                       P5 + ";" + P5_OUT + ";" + P5_C15 + ";" + N16_BASE,
                       P5 + ";" + P5_OUT + ";" + P5_C15_VIA + ";" + N16_BASE,
                       say("C14.1 (#,#) reaches U3.1 (#,#) only through a via")),
    # the four cases whose control adds or drops the only via carry N16_BASE's via on both
    # boards, so that N-16 is PASS on both and not N/A on one
    "P-8/via": ("P-8", "no via", P8 + ";" + N16_BASE,
                P8 + ";via('U63_VIN', *spot(0, 0, 'DGND', 'all', clear=1.0));" + N16_BASE,
                "via on U63_VIN"),
    "P-8/layer": ("P-8", "F.Cu only", P8, P8 + ";x, y = spot(1, 0, 'DGND', 'B.Cu');"
                  "track('U63_VIN', 'B.Cu', [(x, y), (x + 0.3, y)])",
                  "U63_VIN off F.Cu"),
    "P-8/pins": ("P-8", "two pins only", P8, P8 + ";set_pad_net('TP1', '1', 'U63_VIN')", "('TP1', '1')"),
    "P-8/short": ("P-8", "short (SHORT)", P8,
                  P8 + ";x, y = spot(9, 0, 'DGND'); track('U63_VIN', 'F.Cu', [(x, y), (x + 9, y)])",
                  "over 1.5x"),
    # K-11's clamp nets went with the PD BNCs (task 5): the check is N/A on the fiber board,
    # and has no case until a board carries them again
    "K-35/joined": ("K-35", "a capacitor at each pin pair", K35_BASE,
                    K35_BASE.replace("for p in ('1', '2')]", "for p in ('1', '2') if (n, p) != (127, '2')]"),
                    say("U56 pins 15/16: C127 at # / # mm, NOT joined")),
    "K-35/at": ("K-35", "a capacitor at each pin pair", K35_BASE,
                K35_BASE + ";move('C127', 190.0, 40.0)", "no capacitor with both pads within 5.0 mm"),
    "N-4/symmetric": ("N-4", "symmetric copper", NI_PLANES,
                      NI_PLANES + ";x, y = pad_xy('J45', '8'); track('NI_5V', 'F.Cu', [(x, y), (x, y - 2.0)], 0.6)",
                      "pin 8: pour on ['In4.Cu'], 2.0 mm"),
    "N-4/nipin": ("N-4", "both NI_5V pins", N4_STUBS, N4_ONE, "J45 pin 14 (NI_5V) has no copper"),
    "N-4/gndpin": ("N-4", "all twelve NI_GND pins used", NI_PLANES, NI_GND_NOTCH, "['53']"),
    "N-1/width": ("N-1", "every track before the In4.Cu plane", n1(1.0), n1(0.5), "0.50 mm track"),
    "N-1/reviewer-n1": ("N-1", "every track before the In4.Cu plane", rv_n1(1.0), rv_n1(0.4),
                        say("0.40 mm track (#,#)-(#,#)")),
    "N-2/width": ("N-2", "every track before the In4.Cu plane", n2(0.8), n2(0.4), "0.40 mm track"),
    "N-10/tracks": ("N-10", "at most 83 squares", n10_tracks(3.0), n10_tracks(1.0),
                    say("R122 pad 1: # squares (# in tracks) | a pour crossing is counted at its "
                        "lower bound, so these are proved over")),
    "N-10/reviewer-n10": ("N-10", "at most 83 squares", rv_n10(4.0), rv_n10(0.5),
                          "proved over", "NOT CHECKED"),
    "B-13/reviewer-b13": ("B-13", "each trace leaves its pad from the outer end", rv_b13(-0.325),
                          rv_b13(0.275), say("leaves C162.1 (#,#) from its inner end")),
    "B-13/shortest": ("B-13", "C162.1 to U63.1 by the shortest trace", B13_DIRECT, B13_DETOUR,
                      say("C162.1 (#,#) to U63.1 (#,#): 14.# mm of track")),
    "B-13-ALL": ("B-13-ALL", "every straddler pad left from its outer end", B13A.format(dx=-0.525),
                 B13A.format(dx=0.275), say("leaves U56.2 (#,#) from its inner end")),
    "B-16/primary": ("B-16", "no Intan copper within", B16.format(a=6.0, b=5.0),
                     B16.format(a=3.5, b=2.2), "Intan copper within 2.5 mm of primary U63.1"),
    "B-16/secondary": ("B-16", "no DGND copper under a secondary pin", B16S.format(x2="x - 2.0"),
                       "may_touch('U2.2');" + B16S.format(x2="pad_xy('U2', '2')[0]"), "DGND copper under secondary U2.2"),
    "B-17/foreign": ("B-17", "only the B-17 signals and AGND cross",
                     AGND2 + ";track('RWD_BTN', 'F.Cu', [(250, 66), (250, 69)])",
                     AGND2 + ";track('RWD_BTN', 'F.Cu', [(250, 68), (250, 72)])",
                     "RWD_BTN crosses at (250.00, 70)"),
    "B-17/agnd": ("B-17", "AGND crosses at most 2", AGND2, AGND3, "AGND crosses 3 times"),
    "B-18/beside": ("B-18", "an AGND crossing beside it", b18_sense(0.0) + ";" + N16_BASE,
                    B18_NOSENSE + ";" + N16_BASE,
                    say("A_PD2_NI_BUF at x = #; neighbours []")),
    "B-18/length": ("B-18", "each B-17 signal and its sense trace within", b18_sense(0.0),
                    b18_sense(3.0), "A_PD2_NI_BUF 99.19 mm, its sense trace 96.19 mm"),
    "B-18/at-source": ("B-18", "the sense trace taken from the pour", b18_sense(0.0), B18_FAR,
                       "sense meets the pour at (250.00,74.50), 67.5 mm from U32, its source"),
    # n9()'s and k23()'s tracks join no pads: a length so far decides nothing, NOT CHECKED
    # (R2 fix round 2); the controls are out of tolerance already, a FAIL
    "N-9/length": ("N-9", "lengths within 1.0 mm", n9(), n9(dm_len=11.5), "D- 11.50 mm",
                   "NOT CHECKED"),
    "N-9/coupled": ("N-9", "coupled", n9(), n9(dm_off=2.0), "USB_DP_PI: 0% of its length"),
    "N-9/plane": ("N-9", "over unbroken DGND", n9(), n9(pour_w=7), "samples not over a DGND fill"),
    "N-9/vbus": ("N-9", "J18 pin 1", n9(), n9(vbus=True), "J18 pin 1 touched"),
    "K-33": ("K-33", "legs at most 10 mm", k33(4.5), k33(1.5), f"legs 1.50 mm ({D0_PINS[0]})"),
    "K-23/length": ("K-23", "each leg's twin within 1.0 mm", k23(), k23(shld_len=7),
                    "A_MISC2_SHLD_MID 7.00 mm", "NOT CHECKED"),
    "K-23/vias": ("K-23", "each leg's twin with as many vias", k23() + ";" + N16_BASE,
                  k23(shld_via=True) + ";" + N16_BASE,
                  "A_MISC2_SHLD_MID 1 vias"),
    "N-16/in-pad": ("N-16", "no via's hole or annulus overlaps", N16_BASE,
                    N16_VIA.format(0), "(RWD_BTN) on F.Cu: the via overlaps the pad"),
    "N-16/web": ("N-16", "every via 0.2 mm from every SMD pad", N16_BASE,
                 N16_VIA.format(0.875), "(RWD_BTN) on F.Cu: under 0.2 mm apart"),
    # N-16's exemption is pad 9 of U3 only (ruling 89): a via in U3's pad 4, on the same net
    # as pad 9 and beside it, still fails
    "N-16/near-U3": ("N-16", "no via's hole or annulus overlaps", N16_INTAN,
                     N16_INTAN + ";via('INTAN_GND', *pad_xy('U3', '4'))",
                     say("and U3.4 (#,#) (INTAN_GND) on F.Cu: the via overlaps the pad")),
    "FIXED/J1": ("FIXED", FIXED_PARTS, TRIVIAL, TRIVIAL + ";move('J1', 240.5, 82.0)", "J1 moved"),
    "FIXED/straddler": ("FIXED", FIXED_PARTS, TRIVIAL, TRIVIAL + ";move('U60', 145.0, 19.5)",
                        "U60 moved"),
    "FIXED/rule-area": ("FIXED", RULE_AREAS, TRIVIAL,
                        TRIVIAL + ";nudge_area('agnd_dgnd_gap', 0.3)", "rule area agnd_dgnd_gap differs"),
    # task R0: an added rule area FAILs; only a mounting hole's own keep-out may be added
    "FIXED/added-area": ("FIXED", RULE_AREAS, TRIVIAL,
                         TRIVIAL + ";rule_area('extra_keepout', 300, 200, 302, 202)",
                         "rule area extra_keepout is not in the reference"),
}


# N-16's exemption (fix round 2): a via under pad 9 of U3, as P-6 asks (rev B's U4, the
# ADP7182, has no exposed pad: ruling 89). A pair that must AGREE, not a negative control:
# the via board is judged like the base.
N16_POWERPAD = N16_INTAN + ";via('INTAN_GND', *pad_xy('U3', '9'))"


def key(code: str) -> str:
    return hashlib.sha1(code.encode()).hexdigest()[:12]


def run_judge(board: Path, *extra: str, json_out: Path) -> tuple[int, dict, str]:
    p = subprocess.run([str(KICAD_PY), str(JUDGE), str(board), "--json", str(json_out), *extra],
                       capture_output=True, text=True, timeout=900)
    assert json_out.exists(), p.stdout[-2000:] + p.stderr[-2000:]
    return p.returncode, json.loads(json_out.read_text()), p.stdout


def plant(d: Path, codes) -> tuple[dict[str, Path], dict[str, str]]:
    """({code: its scratch board}, {code: why its board could not be made})."""
    cases = [(str(d / f"{key(c)}.kicad_pcb"), c) for c in dict.fromkeys(codes)]
    (d / "cases.json").write_text(json.dumps(cases))
    (d / "driver.py").write_text(DRIVER)
    p = subprocess.run([str(KICAD_PY), str(d / "driver.py"), str(BOARD), str(d / "cases.json"),
                        str(d / "failed.json")], capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, p.stderr[-3000:]
    failed = json.loads((d / "failed.json").read_text())
    return ({c: Path(dst) for dst, c in cases if dst not in failed},
            {c: failed[dst] for dst, c in cases if dst in failed})


def make_boards(d: Path, codes) -> dict[str, Path]:
    boards, failed = plant(d, codes)
    assert not failed, "\n".join(f"{why}\n    in {c[:200]}" for c, why in failed.items())
    return boards


class Judged:
    """The control boards, all made once, each judged when first asked for (keyed by its code).
    A board that could not be made fails the test that asks for it, with the reason, and no
    other (until task 11e, one bad site stopped 118 tests)."""

    def __init__(self, d: Path, codes):
        self.boards, self.failed = plant(d, codes)
        self.out = {}

    def __getitem__(self, code: str):
        if code in self.failed:
            pytest.fail(f"this board could not be made: {self.failed[code]}\n    in {code}")
        if code not in self.out:
            path = self.boards[code]
            self.out[code] = run_judge(path, "--skip-drc", "--reference", str(BOARD),
                                       json_out=path.with_suffix(".json"))
        return self.out[code]

    def items(self):   # every board that could be made; the others fail in their own tests
        return [(code, self[code]) for code in self.boards]


@pytest.fixture(scope="module")
def judged(tmp_path_factory):
    """Every base and control board."""
    codes = [c for case in CASES.values() for c in (case[2], case[3])] + [N16_POWERPAD]
    return Judged(tmp_path_factory.mktemp("controls"), codes)


def checks(js) -> dict:
    return {c["id"]: c for c in js["checks"]}


def clause(check: dict, prefix: str) -> dict:
    found = [c for c in check.get("clauses", []) if c["clause"].startswith(prefix)]
    assert found, (prefix, [c["clause"] for c in check.get("clauses", [])], check)
    bad = [c for c in found if c["status"] == "FAIL"]
    return (bad or found)[0]


@pytest.mark.parametrize("name", list(CASES))
def test_negative_control(name, judged):
    rid, prefix, base, control, evidence, *rest = CASES[name]
    base_status = rest[0] if rest else "PASS"
    _, bj, bout = judged[base]
    rc, cj, cout = judged[control]
    bc, cc = checks(bj), checks(cj)
    # the base passes the clause under test (or, where the rule allows no pass on the
    # judge's bound, reports NOT CHECKED), and the control fails it, naming the violation in
    # words the base's evidence does not have
    b = clause(bc[rid], prefix)
    assert b["status"] == base_status, (name, bc[rid], bout[-3000:])
    assert not cites(evidence, " | ".join(b["evidence"])), (name, evidence, b["evidence"])
    c = clause(cc[rid], prefix)
    assert c["status"] == "FAIL", (name, cc[rid], cout[-3000:])
    assert cites(evidence, " | ".join(c["evidence"])), (name, evidence, c["evidence"])
    assert cc[rid]["status"] == "FAIL"
    # the control changes one thing: no other check moves
    moved = {k: (bc[k]["status"], cc[k]["status"]) for k in bc
             if k != rid and bc[k]["status"] != cc[k]["status"]}
    assert not moved, (name, moved)
    assert rc == 1


def test_p5_measures_each_part_to_its_named_pin(judged):
    """Task 11e, I-1: the pairs P-5 measures are the rail or FB pad and the pin the rule names,
    none of them a ground; every distance is printed; and R1 is the one part past 6.0 mm, said
    to be an exception, at no more than 7.0."""
    _, js, stdout = judged[P5]
    p5 = checks(js)["P-5"]
    text = " ; ".join(e for c in p5["clauses"] if "within" in c["clause"] for e in c["evidence"])
    got = re.findall(r"(\w+\.\w+) \([^)]*\) to (\w+\.\w+) \([^)]*\): ([\d.]+) mm", text)
    assert {(a, b) for a, b, _ in got} == {
        ("C11.1", "U3.8"), ("C14.1", "U3.1"), ("C15.1", "U3.1"), ("C17.1", "U4.2"),
        ("C20.1", "U4.5"), ("C21.1", "U4.5"), ("R1.2", "U3.2"), ("R2.1", "U3.2"),
        ("C13.1", "U3.2"), ("C12.1", "U3.6"), ("R3.2", "U4.4"), ("R4.1", "U4.4"),
        ("C164.2", "U4.4"), ("R262.1", "U4.5")}, got
    assert [a for a, _, mm in got if float(mm) > 6.0] == ["R1.2"], got
    assert "a listed exception, at most 7.0 mm" in text
    for a, _, _ in got:
        assert re.search(rf"{re.escape(a)} \([^)]*\) to ", stdout), a


def test_a_bad_site_is_said_and_stops_no_other_case(tmp_path):
    """Task 11e: the driver names the pad a planted track or via lands on, though KiCad would
    keep the net it was given (a track that only crosses a pad), and says so when the board has
    no free spot; and the case beside them is still made. A landing a case declares is let
    through."""
    x_over = "x, y = pad_xy('C30', '1'); track('U63_VIN', 'F.Cu', [(x - 3, y), (x + 3, y)])"
    via_on = "via('RWD_BTN', *pad_xy('TP7', '1'))"
    full = "spot(60, 60, 'NI')"
    # H1's hole has no net, so the track keeps its own and only the landing guard can stop it
    allowed = "may_touch('H1.'); " + H1.format(0.5)
    refused = H1.format(0.5)
    boards, failed = plant(tmp_path, [x_over, via_on, full, allowed, refused, TRIVIAL])
    assert "U63_VIN on F.Cu lands on C30.1 (" in failed.pop(x_over)
    assert "RWD_BTN on F.Cu lands on TP7.1 (" in failed.pop(via_on)
    assert "no free spot of 60 x 60 mm, 0.5 mm clear, on F.Cu in NI" in failed.pop(full)
    assert "DGND on F.Cu lands on H1. (" in failed.pop(refused)
    assert not failed and boards[TRIVIAL].exists() and boards[allowed].exists()
    with pytest.raises(AssertionError, match="lands on C30.1"):
        make_boards(tmp_path, [x_over])


def test_n16_exempts_the_powerpads(judged):
    """P-6 asks for vias under pad 9 of U3 (rev B: U3 only, ruling 89); N-16 exempts exactly
    that pad. With a via in it, N-16 still passes, and no check differs from the base."""
    _, bj, _ = judged[N16_INTAN]
    _, pj, pout = judged[N16_POWERPAD]
    bc, pc = checks(bj), checks(pj)
    assert bc["N-16"]["status"] == pc["N-16"]["status"] == "PASS", (pc["N-16"], pout[-2000:])
    assert "3 vias" in " | ".join(pc["N-16"]["clauses"][0]["evidence"])
    moved = {k: (bc[k]["status"], pc[k]["status"]) for k in bc if bc[k]["status"] != pc[k]["status"]}
    assert not moved, moved


def test_ni_planes_bases_pass_n16(judged):
    """J2 fix round 2 (m-3): the NI_PLANES boards join each pad to its plane by a via beside
    it, not in it, so N-16 passes there and the "no other check moves" guard covers N-16 on
    every K-35 and N-4 control too."""
    for code in (NI_PLANES, NI_GND_NOTCH):
        n16 = checks(judged[code][1])["N-16"]
        assert n16["status"] == "PASS", n16


# A check with no control, and why: each holds only while its nets are off the board, so the
# exemption expires (and this test fails) the day they return
NO_CONTROL = {"K-11": ("A_PD1_CLAMP", "A_PD2_CLAMP")}   # the PD clamps went with the PD BNCs


def test_every_layer2_check_has_a_control():
    declared = set(re.findall(r'\bA\("([^"]+)"', JUDGE.read_text()))
    covered = {case[0] for case in CASES.values()}
    assert declared == covered | set(NO_CONTROL), (declared ^ (covered | set(NO_CONTROL)))
    for rid, nets in NO_CONTROL.items():
        assert rid not in covered and not set(nets) & set(CONTRACT["nets"]), rid


# ---- rev B (task 7) ------------------------------------------------------------------------
CONTRACT = json.loads((HW / "netlist-contract.json").read_text())
# G-18's shield legs on the fiber board (ruling 181 (c)): the eye tracker's six 1k legs into
# U16 to U21's -In, and the line-out taps' two 1k legs (ruling 157), R274 and R275
SHIELD_LEG = re.compile(r"A_\w+_(SHLD_IN|INN|AOG)")


def test_shield_nets_follow_the_netlist():
    """Rev B fiber (task 10): G-18's no-pour set names only nets the contract has. The ten
    *_SHLD nets and seven of the 13 legs went with the rig's BNC inputs (task 2); every shield
    leg the netlist has is in the set, so a new leg cannot be left out unnoticed."""
    j = _judge_module()
    nets = set(CONTRACT["nets"])
    assert set(j.SHIELD_NETS) <= nets, sorted(set(j.SHIELD_NETS) - nets)
    assert not [n for n in nets if n.endswith("_SHLD")], "a *_SHLD net is back: G-18 must hold it"
    legs = {n for n in nets if SHIELD_LEG.fullmatch(n)}
    assert set(j.SHIELD_NETS) == legs, sorted(set(j.SHIELD_NETS) ^ legs)
    assert len(j.SHIELD_NETS) == 8
    # each is a 1k leg: one of its pins is a 1k resistor's
    for n in j.SHIELD_NETS:
        assert any(CONTRACT["component_values"].get(r) == "1k" for r, *_ in CONTRACT["nets"][n]), n
    assert 'A("G-18", f"The {len(SHIELD_NETS)} shield legs' in JUDGE.read_text()


def test_g10_returns_ruling_187():
    """Rev B fiber (task 11 batch 2b, ruling 187 (b)): G-10 sets aside two AGND returns. J59's
    shell crosses within 2.0 mm of A_ACC_CAM's crossing on any layer (stage 7 lays it on L6
    under A_ACC_CAM's L1); J45's sense crosses between A_LEVER_NI's and A_BUTTON_NI's on
    their layer, within 1.5 mm of each. Controls: a shell 2.1 or 2.5 mm off, a sense on another
    layer or outside the pair, and a third AGND crossing are not set aside."""
    j = _judge_module()
    acc, shell = ("A_ACC_CAM", "F.Cu", 74.15, "track"), ("AGND", "B.Cu", 74.3, "track")
    lev, btn = ("A_LEVER_NI", "B.Cu", 82.9, "track"), ("A_BUTTON_NI", "B.Cu", 85.4, "track")
    sense = ("AGND", "B.Cu", 84.15, "track")
    assert j.return_crossings([acc, shell, lev, sense, btn]) == {1, 3}
    # the shell on any layer, within 2.0 mm; not 2.5 mm off
    assert j.return_crossings([acc, ("AGND", "F.Cu", 76.1, "track")]) == {1}
    assert j.return_crossings([acc, ("AGND", "B.Cu", 76.65, "track")]) == set()
    # just past the bound: 2.1 mm off is not set aside either
    assert j.return_crossings([acc, ("AGND", "B.Cu", 76.25, "track")]) == set()
    # the sense on the pair's layer and between them only
    assert j.return_crossings([lev, ("AGND", "In2.Cu", 84.15, "track"), btn]) == set()
    assert j.return_crossings([lev, ("AGND", "B.Cu", 81.9, "track"), btn]) == set()
    # one each: a third AGND crossing counts
    third = ("AGND", "B.Cu", 74.9, "track")
    assert j.return_crossings([acc, shell, third, lev, sense, btn]) == {1, 4}


def test_judge_no_misc1():
    """Rev B fiber (task 2, ruling 157): MISC1's channel and its /1-/2 header J28 are gone.
    Nothing in the judge names it, and K-23's pairs are MISC2's and MISC3's, every net of
    them in the contract."""
    j = _judge_module()
    assert "MISC1" not in JUDGE.read_text()
    assert not [n for n in CONTRACT["nets"] if "MISC1" in n]
    pairs = j.Judge.K23_PAIRS
    assert {n for p in pairs for n in p} <= set(CONTRACT["nets"])
    assert pairs == [("A_MISC2_MID", "A_MISC2_SHLD_MID"), ("A_MISC2_DIV", "A_MISC2_SHLD_DIV"),
                     ("A_MISC3_MID", "A_MISC3_SHLD_MID"), ("A_MISC3_DIV", "A_MISC3_SHLD_DIV")]


# what a name in the judge's source may be that is no net: a prefix or a pcbnew type
NOT_NETS = re.compile(r"(A_|A_EYE_|BARCODE_|CAM_SYNC_|INTAN_AO|PCB_\w+|JOY_[XY]|-C)")


def stale_names(source: str, contract: dict) -> tuple[list, list]:
    """The net-like and part-like string literals of `source` that `contract` lacks."""
    import ast
    nets, refs = set(contract["nets"]), set(contract["component_values"])
    bad_nets, bad_refs = set(), set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            v = node.value
            if (re.fullmatch(r"[+\-]?[A-Z][A-Z0-9_+]*", v) and ("_" in v or v[0] in "+-")
                    and v not in nets and not NOT_NETS.fullmatch(v)):
                bad_nets.add(v)
            if re.fullmatch(r"(U|R|C|J|D|Q|NT|TP|F|L)\d+", v) and v not in refs:
                bad_refs.add(v)
    return sorted(bad_nets), sorted(bad_refs)


def test_judge_names_only_what_the_netlist_has():
    """Every net and part the judge names as a literal is on the fiber board: rev B's D3,
    U76, the PD clamp nets and the frame-time clamps are gone, and a check that names one
    reports N/A for ever. K-11's two clamp nets are the one exception: the rule stands in
    constraints.md, and its parts went with the PD BNCs (task 5), so it is N/A by design.
    The control: the same scan over the source with one stale name added finds it."""
    src = JUDGE.read_text()
    nets, refs = stale_names(src, CONTRACT)
    assert nets == ["A_PD1_CLAMP", "A_PD2_CLAMP"], nets
    assert refs == [], refs
    assert stale_names(src + "\nX = ('A_MISC1_SHLD', 'D3')\n", CONTRACT) == \
        (sorted(nets + ["A_MISC1_SHLD"]), ["D3"])


def test_p5_source_is_q10():
    """N-1 and N-10 start where +5V starts (ruling 161 (l)): Q10's source, pin 3, the PFET
    that replaced D3. The pad is on +5V in the contract, and D3 is gone."""
    j = _judge_module()
    assert j.P5_SOURCE == ("Q10", "3")
    assert ["Q10", "3"] in [n[:2] for n in CONTRACT["nets"]["+5V"]]
    assert "D3" not in CONTRACT["component_values"]
    assert CONTRACT["component_values"]["Q10"] == "SQD50P04-09L"


def test_xtalk_logic_nodes_are_resistor_held():
    """N-17's logic nodes are the nets held by a resistor alone in one state: each has an
    open-collector driver and a pull-up resistor on a rail in the contract. U14 drives
    PD1_COMP, PD2_COMP and the frame times now, so they are not in the list; the control is
    PD1_COMP, which the same test rejects."""
    j = _judge_module()
    rails = {"+3V3", "+5V", "+3V3_FIB", "+5V_FIB"}

    def held(net):
        nodes = CONTRACT["nets"][net]
        oc = [r for r, _p, _f, t in nodes if t == "open_collector"]
        pull = [r for r, *_ in nodes if r.startswith("R") and any(
            r == r2 for rail in rails for r2, *_ in CONTRACT["nets"][rail])]
        return bool(oc) and bool(pull)
    assert set(j.XTALK_LOGIC) == {"RWD_WIT_CLAMP", "JUICER_STATUS", "PD1_FIB", "PD2_FIB",
                                  "CAM_FRAME_EYE_FIB", "CAM_FRAME_BEH_FIB", "ACC_TRIG"}
    for net, (same, margin, why) in j.XTALK_LOGIC.items():
        assert held(net), net
        assert all(n in CONTRACT["nets"] for n in same) and 0 < margin < 2 and why, net
    assert not held("PD1_COMP")
    assert j.XTALK_LOGIC["PD1_FIB"][1] == pytest.approx(3.244 - 2.0 - 0.15)
    assert j.COMPARATOR_REFS == ("U54",) and not hasattr(j, "FRAME_CLAMPS")


def test_judge_no_mux_out():
    """Ruling 83: the mux bank is gone. B-17's crossings are A_PD1_NI_BUF and A_PD2_NI_BUF
    into U39 and U41 pin 3, driven by U32; nothing in the judge names a mux output, and
    G-11's nets are the placement check's crossings less B-17's."""
    j = _judge_module()
    c = json.loads((HW / "netlist-contract.json").read_text())
    assert "MUX_OUT" not in JUDGE.read_text()
    assert not hasattr(j, "MUX_OUT")
    assert set(j.B17_NETS) == {"A_PD1_NI_BUF", "A_PD2_NI_BUF"}
    # each is the net on pin 3 of an Intan-side INA105, and is driven by U32
    inas = sorted(r for r, (home, _) in j.cbp.DECLARED_HOME.items()
                  if home == "INTAN" and c["component_values"][r].startswith("INA105"))
    assert inas == ["U39", "U41"]
    pin3 = {net for net, nodes in c["nets"].items() for ref, pin, *_ in nodes
            if ref in inas and pin == "3"}
    assert pin3 == set(j.B17_NETS)
    for net in j.B17_NETS:
        assert [(r, p) for r, p, _f, t in c["nets"][net] if t == "output"] in \
            ([("U32", "8")], [("U32", "14")]), net
    assert not set(j.B17_NETS) & j.G11_NETS
    assert j.G11_NETS == (set(j.cbp.EXPECTED_CROSSINGS) - set(j.B17_NETS)) | {"+12V", "+3V3"}
    assert all(n in c["nets"] for n in j.G11_NETS)
    # the geometry is the placement check's, not a copy
    assert (j.SPLIT_X, j.INTAN_LINE_Y, j.INTAN_X1, j.CORRIDOR_Y) == \
        (j.cbp.SPLIT_X, j.cbp.INTAN_LINE_Y, j.cbp.INTAN_X1, j.cbp.CORRIDOR_Y)
    assert j.N16_EXEMPT_PARTS == ("U3",)      # rev B's U4 is a TSOT-23-5 (task 2)


def test_judge_rules_are_the_generators():
    """The judge grades against the rules the generator writes from today's sources, not the
    committed files (equal to them since task 12, ruling 142): its .kicad_pro and .kicad_dru
    are byte for byte the ones the generator wrote beside the placed board."""
    j = _judge_module()
    c = json.loads((HW / "netlist-contract.json").read_text())
    pro, dru = j.rules_texts(c)
    assert pro == (BOARD.parent / "breakout.kicad_pro").read_text()
    assert dru == (BOARD.parent / "breakout.kicad_dru").read_text()


def test_judge_partial_on_placed_board(tmp_path):
    """Task 10's gate: the judge on the fiber board's placed board, in partial mode with
    nothing complete, exits 0. Every gate PASSes (REGION is N/A: partial mode takes no
    region; the region run below PASSes it), DRC included, with only the findings the
    design makes on purpose; no rule check FAILs; the routed requirements are PENDING; and
    the two NOT CHECKED that no unrouted board can settle (G-1's hardware, FIXED against
    itself) are named and waived."""
    f = write_contract(tmp_path / "c", complete=(), touched=(), due=())
    code, out, stdout = run_judge(BOARD, "--complete-nets", str(f), "--reference", str(BOARD),
                                  "--allow-not-checked", "G-1,FIXED", json_out=tmp_path / "p.json")
    g = {x["id"]: x["status"] for x in out["gates"]}
    j = _judge_module()
    assert set(g) == set(j.GATE_IDS)
    assert g == {"DRC-RULES": "PASS", "DRC": "PASS", "CONNECTIVITY": "PASS",
                 "NET-LISTS": "PASS", "PLACEMENT": "PASS", "REGION": "N/A"}, \
        (g, stdout[-4000:])
    st = {x["id"]: x["status"] for x in out["checks"]}
    assert "FAIL" not in st.values(), {k: v for k, v in st.items() if v == "FAIL"}
    assert {k for k, v in st.items() if v == "NOT CHECKED"} <= {"G-1", "FIXED"}
    for rid in ("G-10", "S-7", "N-10", "B-18", "N-4", "K-33", "K-23"):
        assert st[rid] == "PENDING", (rid, st[rid])
    assert out["not_passing"] == [] and code == 0, (out["not_passing"], stdout[-3000:])
    # G-1's pads: NT1, and the parts ruling 158 names, which are no tie
    g1 = clause(checks(out)["G-1"], "only NT1 has pads on both")
    assert g1["status"] == "PASS" and "['J59', 'NT1', 'U116', 'U80', 'U81', 'U82']" in \
        g1["evidence"][0], g1
    # the DRC's accepted findings are the design's, each on its own parts
    drc = next(x for x in out["gates"] if x["id"] == "DRC")
    assert drc["evidence"][0] == ("every class: courtyards_overlap 2, silk_edge_clearance 41, "
                                  "silk_over_copper 2, silk_overlap 8"), drc["evidence"]
    assert len(j.cbp.STRADDLER_LINE) == 11
    # the REGION gate, given the whole board as its region and no net: PASS on no copper
    code, out, stdout = run_judge(BOARD, "--skip-drc", "--reference", str(BOARD),
                                  "--region", f"0,0,{j.cbp.BOARD_W:g},{j.cbp.BOARD_H:g}",
                                  "--nets", str(write_nets(tmp_path / "none.nets", ())),
                                  json_out=tmp_path / "r.json")
    rg = gates_of(out)
    assert rg["REGION"]["status"] == "PASS" and rg["PLACEMENT"]["status"] == "PASS", rg


def write_nets(path: Path, nets) -> Path:
    path.write_text("".join(n + "\n" for n in nets))
    return path


def connections() -> int:
    """The connections an unrouted board lacks: each net's pads less one, counted from the
    board's own text and not by KiCad. (2112 when task 10 wrote the number down; each part
    added since moved it.)"""
    pads = Counter(p.net for f in cbp.read_board(BOARD.read_text())["footprints"]
                   for p in f.pads if p.net)
    assert len(pads) > 500, len(pads)
    return sum(n - 1 for n in pads.values())


def test_unrouted_placed_board(tmp_path):
    # rev B's placed board (task 7; it was the committed rev-A board less its copper), as its
    # own reference: FIXED's NOT CHECKED path, on any branch or clone
    code, out, stdout = run_judge(BOARD, "--reference", str(BOARD), json_out=tmp_path / "u.json")
    gates = {g["id"]: g for g in out["gates"]}
    assert code == 1
    # the rules are proved loaded by the control track, not assumed
    assert gates["DRC-RULES"]["status"] == "PASS", gates["DRC-RULES"]
    assert "N-1 INLET track width" in gates["DRC-RULES"]["evidence"][0]
    # rev B fiber: the DRC exceptions by part (B-21's straddlers, X-8's booth ports, ruling
    # 169 (c)'s interlocked converters), and DRC's own cap of 499 unconnected items
    assert gates["DRC"]["evidence"][0] == ("every class: courtyards_overlap 2, silk_edge_clearance"
                                           " 41, silk_over_copper 2, silk_overlap 8,"
                                           " unconnected_items 499")
    assert gates["DRC"]["evidence"][1:] == \
        ["unconnected_items: 499, accepted 0 (DRC lists at most 499)"]
    assert f"= {connections()} " in gates["CONNECTIVITY"]["evidence"][0]
    assert gates["PLACEMENT"]["status"] == "PASS"
    assert gates["REGION"]["status"] == "N/A"
    st = {c["id"]: c["status"] for c in out["checks"]}
    # G-1's mounting hardware is not on the board, and FIXED's reference is this very
    # file: both NOT CHECKED, printed with their reasons
    assert {k for k, v in st.items() if v not in OK} == {"G-1", "FIXED"}, st
    assert st["G-1"] == st["FIXED"] == "NOT CHECKED"
    assert out["not_passing"] == ["DRC", "CONNECTIVITY", "G-1", "FIXED"]
    assert "[NOT CHECKED] no mounting-hardware path" in stdout
    assert "is this board itself; give --reference" in stdout
    assert "NOT CHECKED, counted: G-1, FIXED" in stdout
    for rid in ("G-3", "G-4", "G-5", "G-6", "G-7", "G-20", "P-5"):
        assert st[rid] == "PASS", rid
    for rid in ("G-10", "K-2", "N-4", "N-10", "B-18", "N-9", "K-33", "K-35", "N-16"):
        assert st[rid] == "N/A", rid
    assert out["metrics"]["connections"] == connections()


@pytest.fixture(scope="module")
def stripped(tmp_path_factory):
    """Fix round 2. A copy of the board with every pad's net removed, judged as a region
    copy listing no net: every gate passes (DRC is run) and every rule check is N/A, so the
    exit code turns on the waiver alone. Plus the same copy with J1 moved (FIXED FAILs)."""
    d = tmp_path_factory.mktemp("stripped")
    # (J1 moved into open AGND board, clear of every part and its silk: FIXED fails, DRC
    # does not)
    clean, moved = "strip_all()", "strip_all(); move('J1', 266.0, 104.0)"
    boards = make_boards(d, [clean, moved])
    nets = d / "none.txt"
    nets.write_text("NO_SUCH_NET\n")

    def run(which, *extra):
        board = boards[clean if which == "clean" else moved]
        out = d / f"{which}-{key(' '.join(extra))}.json"
        return run_judge(board, "--nets", str(nets), *extra, json_out=out)
    return run, boards[clean]


def test_waiver_base_is_clean(stripped):
    run, _ = stripped
    code, out, _ = run("clean", "--reference", str(BOARD))
    assert out["not_passing"] == [] and code == 0
    assert {g["id"]: g["status"] for g in out["gates"]}["DRC"] == "PASS"


def test_region_copy_sets_aside_only_unlisted_groups(stripped, tmp_path):
    """Ruling 140: on a region copy, a part of an ordered group (placement section 8) that
    serves no pin, or a group that finds no link to the pins it drives, because the nets
    joining them were stripped, is set aside, as a stripped pad is. List one of R5's joining
    nets and every net the buffer pairs' link to the optocouplers runs on, and the same board
    fails PLACEMENT on R5 and on the link, and on no other clamp part. (Until task 11e's fix
    round 1 one net of U56 was enough: the other links are now read with their nets back, and
    stand, so only the stripped pads of that one net are named, by check 2.)"""
    _, board = stripped
    c = json.loads((REPO / "hardware/breakout/netlist-contract.json").read_text())
    pin_net = {(u, p): n for n, nodes in c["nets"].items() for u, p, *_ in nodes}
    served = ("U5", "U6", "U7")
    join = sorted({n for (u, _p), n in pin_net.items() if u == "R5"}
                  & {n for (u, _p), n in pin_net.items() if u in served})
    assert join, "R5 is no longer joined to U5 to U7 in the contract"
    ev = cbp.EVENT_LINKS["pair outputs to LED pins"]
    link = sorted({n for (u, _p), n in pin_net.items() if u in ev["drivers"]}
                  & {n for (u, _p), n in pin_net.items() if u in ev["served"]})
    nets = write_nets(tmp_path / "one.txt", [join[0], *link])
    code, out, _ = run_judge(board, "--nets", str(nets), "--reference", str(BOARD),
                             json_out=tmp_path / "one.json")
    pl = {g["id"]: g for g in out["gates"]}["PLACEMENT"]
    assert pl["status"] == "FAIL" and code == 1, pl
    assert any(e.startswith("8: ") and " R5 serves 0 pins" in e for e in pl["evidence"]), pl
    assert not any(" R6 serves 0 pins" in e for e in pl["evidence"]), pl
    assert any(e.startswith("8: pair outputs to LED pins: no link found") for e in pl["evidence"]), pl


# Task 11e part 2 and fix round 1: one real fault of each placement check that reads pad nets, a
# part moved off: C14 from its owner U3 (check 10), R85 from its op-amp (14), R370 from U123,
# LIT_RS's other end (15), C49 and C202 from the other ends of their local nodes (12), U57 onto
# U56's side of its row, so a straddler pin has no way out (11), R5 and R6 in each other's
# place, so their nets cross (8)
REGION_MOVES = ("move('C14', 262.0, 40.0); move('R85', 300.0, 232.0); move('R370', 20.0, 120.0);"
                "x, y = fp_xy('C49'); move('C49', x + 30, y + 30);"
                "x, y = fp_xy('C202'); move('C202', x + 30, y + 30);"
                "x, y = fp_xy('U57'); move('U57', x, y + 3);"
                "p, q = fp_xy('R5'), fp_xy('R6'); move('R5', *q); move('R6', *p)")
REGION_FAULTS = {"8": re.compile(r"^8: [^:]*: R5 and R6: "),
                 "10": say("10: C14 (10uF) is # mm from its owner U3, over #"),
                 "11": re.compile(r"^11: .*U57"),
                 "12-C49": re.compile(r"^12: .*C49"),
                 "12-C202": re.compile(r"^12: .*C202"),
                 "14": say("14: K-19: R85 is # mm from its op-amp's output U32.#, over #"),
                 "15": say("15: LIT_RS, a timing node, spans # mm, over #")}
REGION_NETS = ("ISO_P12", "INTAN_GND", "A_PD2_NI", "A_PD2_NI_BUF", "LIT_RS")
GROUNDS = ("AGND", "DGND")
RESTORED = " [read with the stripped pads' nets restored]"
# what only the stripping causes, on a copy that lists nothing
STRIPPED_ONLY = re.compile(r"has no pad off a ground|has no op-amp output on its nets|"
                           r"has [01] pads on the board|nothing measures its bound|"
                           r"serves 0 pins|no link found")


@pytest.fixture(scope="module")
def region_faults(tmp_path_factory):
    """The PLACEMENT gate, with its printed text, on region copies with REGION_MOVES' faults:
    "kept", which keeps and lists some of the faults' nets, and "bare", which lists nothing and
    keeps no net; on two with no part moved whose listed nets were stripped all the same:
    "wrong" lists R85's two, "many" all of REGION_NETS; and on "clean", with no part moved, which
    keeps and lists the two ground nets every part shares. "full" is what the placement check
    finds on the whole board with the same parts moved."""
    d = tmp_path_factory.mktemp("region-faults")
    codes = {"kept": f"strip_all(*{REGION_NETS!r}); {REGION_MOVES}",
             "bare": f"strip_all(); {REGION_MOVES}", "wrong": "strip_all()", "many": "strip_all()",
             "clean": f"strip_all(*{GROUNDS!r})"}
    lists = {"kept": REGION_NETS, "bare": ["NO_SUCH_NET"], "many": REGION_NETS,
             "wrong": ("A_PD2_NI", "A_PD2_NI_BUF"), "clean": GROUNDS}
    boards = make_boards(d, [*codes.values(), REGION_MOVES])
    out = {}
    for name, code in codes.items():
        nets = write_nets(d / f"{name}.nets", lists[name])
        _, js, stdout = run_judge(boards[code], "--skip-drc", "--nets", str(nets), "--reference",
                                  str(BOARD), json_out=d / f"{name}.json")
        out[name] = {**gates_of(js)["PLACEMENT"], "stdout": stdout}
    contract = json.loads(cbp.CONTRACT_PATH.read_text())
    out["full"], _ = cbp.run_checks(boards[REGION_MOVES].read_text(), contract,
                                    *_judge_module().rules_texts(contract))
    return out


def set_aside_by_nets(evidence) -> int:
    m = [re.match(r"(\d+) findings of the other checks set aside", e) for e in evidence]
    return sum(int(x.group(1)) for x in m if x)


def findings(evidence) -> list[str]:
    return sorted(e.replace(RESTORED, "") for e in evidence if re.match(r"\d+: ", e))


@pytest.mark.parametrize("check", sorted(REGION_FAULTS))
def test_region_copy_shows_a_real_fault(region_faults, check):
    """A real fault that the full board has is printed on a region copy too, whether the pads
    it is read from kept their nets or were stripped: on the bare copy the copy itself reads
    only "no net" there, and the finding is marked."""
    assert [e for e in region_faults["full"] if REGION_FAULTS[check].match(e)]
    for copy in ("kept", "bare"):
        pl = region_faults[copy]
        assert pl["status"] == "FAIL"
        hit = [e for e in pl["evidence"] if REGION_FAULTS[check].match(e)]
        assert hit, (copy, pl["evidence"])
        assert copy == "kept" or all(e.endswith(RESTORED) for e in hit), hit


@pytest.mark.parametrize("copy", ["kept", "bare"])
def test_region_copy_finds_what_the_full_board_has(region_faults, copy):
    """No more and no less than the full board, beside the hundreds of findings that only the
    stripping causes, which are counted and not printed."""
    pl = region_faults[copy]
    assert findings(pl["evidence"]) == sorted(region_faults["full"])
    assert set_aside_by_nets(pl["evidence"]) > 200, pl


def test_a_clean_region_copy_that_lists_the_grounds_passes(region_faults):
    """Fix round 1 (I-2): AGND and DGND join nearly every part, so the old filter took any part
    that served no pin for a fault of the listed nets."""
    pl = region_faults["clean"]
    assert pl["status"] == "PASS" and not findings(pl["evidence"]), pl


def test_region_copy_sets_aside_no_pad_of_a_listed_net(region_faults):
    """A listed net's pads should have kept their nets: where they did not, what the checks
    find is the copy's fault, and stands."""
    pl = region_faults["wrong"]
    assert pl["status"] == "FAIL"
    assert "14: K-19: R85 has no op-amp output on its nets" in pl["evidence"], pl
    assert not [e for e in pl["evidence"] if STRIPPED_ONLY.search(e) and "R85" not in e], pl


def test_the_screen_says_when_it_leaves_findings_out(region_faults):
    """Fix round 1 (M-2): the counts come first, so they are among the lines a screen shows,
    and the last line says how many more the JSON holds, which has every one."""
    pl = region_faults["many"]
    n = len(findings(pl["evidence"]))
    assert pl["status"] == "FAIL" and n > 40
    assert pl["evidence"][0] == f"{n} findings count, all of them in the JSON"
    assert all("set aside" in e for e in pl["evidence"][1:3]), pl["evidence"][:4]
    for e in pl["evidence"][:12]:
        assert f"      {e}\n" in pl["stdout"], e
    assert f"      ... {len(pl['evidence']) - 12} more lines in the JSON\n" in pl["stdout"]


def test_unnamed_not_checked_counts(stripped):
    run, board = stripped
    # FIXED against the board itself: NOT CHECKED. Naming another rule does not waive it.
    code, out, stdout = run("clean", "--reference", str(board), "--allow-not-checked", "G-1")
    assert out["not_passing"] == ["FIXED"] and code == 1
    assert "NOT CHECKED, counted: FIXED" in stdout
    assert "named in --allow-not-checked but N/A, so not waived: G-1" in stdout


def test_named_not_checked_is_waived(stripped):
    run, board = stripped
    code, out, stdout = run("clean", "--reference", str(board), "--allow-not-checked", "FIXED")
    assert out["not_passing"] == [] and out["not_checked_allowed"] == ["FIXED"] and code == 0
    assert "WAIVED by --allow-not-checked: FIXED" in stdout
    assert "against a reference: the reference (--reference" in stdout   # its reason, printed


def test_waiver_never_covers_a_fail(stripped):
    run, _ = stripped
    code, out, stdout = run("moved", "--reference", str(BOARD), "--allow-not-checked", "FIXED")
    assert out["not_passing"] == ["FIXED"] and code == 1
    assert {c["id"]: c["status"] for c in out["checks"]}["FIXED"] == "FAIL"
    assert "named in --allow-not-checked but FAIL, so not waived: FIXED" in stdout


def test_skip_drc_never_exits_0(stripped):
    run, board = stripped
    code, out, stdout = run("clean", "--skip-drc", "--reference", str(board),
                            "--allow-not-checked", "FIXED")
    assert out["not_passing"] == ["DRC"] and code == 1
    assert out["not_checked_allowed"] == ["FIXED"]
    assert "DRC was skipped (--skip-drc): this run cannot exit 0" in stdout


def test_gates_cannot_be_named(stripped):
    run, _ = stripped
    for gate in ("DRC", "CONNECTIVITY", "REGION"):
        p = subprocess.run([str(KICAD_PY), str(JUDGE), str(BOARD), "--skip-drc",
                            "--allow-not-checked", f"G-1,{gate}"],
                           capture_output=True, text=True, timeout=300)
        assert p.returncode == 2 and "can never be waived" in p.stdout, (gate, p.stdout[-500:])
    p = subprocess.run([str(KICAD_PY), str(JUDGE), str(BOARD), "--allow-not-checked"],
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 2   # a blanket waiver is not accepted: it needs a list of IDs


def test_allow_not_checked(tmp_path):
    code, out, stdout = run_judge(BOARD, "--skip-drc", "--reference", str(BOARD),
                                  "--allow-not-checked", "G-1,FIXED", json_out=tmp_path / "a.json")
    # the gates are never waived: the skipped DRC and the failing connectivity both stand
    assert out["not_passing"] == ["DRC", "CONNECTIVITY"]
    assert out["not_checked_allowed"] == ["G-1", "FIXED"]
    assert "WAIVED by --allow-not-checked: G-1" in stdout
    assert "no mounting-hardware path: the screws and standoffs" in stdout
    assert code == 1


def _local_main() -> str | None:
    p = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "--quiet", "--short",
                        "refs/heads/main"], capture_output=True, text=True)
    return p.stdout.strip() or None


def test_fixed_defaults_to_main(tmp_path):
    """With no --reference or --baseline, FIXED's reference is the board as committed on the
    local `main` (J2 review, I-2), named in the evidence. BOARD is rev B's freshly placed
    board (task 7), so it never equals main's text: FIXED really compares. Until rev B
    merges, main's board is rev A's and FIXED FAILs on it, loudly (ruling 92): a rev-B router
    passes --reference build/route/placed/breakout.kicad_pcb. (The case of a board that is its own reference, NOT CHECKED, is
    test_unrouted_committed_board's, with --reference BOARD; the branch that tested it here
    could no longer run and was removed in R3 fix round 1.)"""
    sha = _local_main()
    if sha is None:
        pytest.skip("no local main branch (a clone with only origin/main)")
    code, out, stdout = run_judge(BOARD, "--skip-drc", json_out=tmp_path / "m.json")
    fixed = checks(out)["FIXED"]
    evidence = " | ".join(e for c in fixed["clauses"] for e in c["evidence"])
    # FIXED really compares; where nothing fixed has moved it names its reference
    assert fixed["status"] in ("PASS", "FAIL"), fixed
    if fixed["status"] != "FAIL":
        assert f"main ({sha}):hardware/breakout/breakout.kicad_pcb" in evidence, fixed
    assert code == 1


def test_reviewer_n10_reach_is_not_a_pass(judged):
    """C-1: N-10 once passed with 1 of 30 LED resistors reached (rev A). The unreached ones are now
    NOT CHECKED, and the check as a whole cannot PASS. The probe's copper touches R122's pad
    alone, and KiCad connects no other LED resistor to Q10 (D3 before ruling 161 (l)); the
    count of LED resistors is the contract's (N-10's reading: a +5V resistor whose other net
    reaches an optocoupler's anode on the DGND side)."""
    j = _judge_module()
    c = json.loads((REPO / "hardware/breakout/netlist-contract.json").read_text())
    optos = {u for u, v in c["component_values"].items() if v.startswith("ACSL-")}
    pin_net = {(u, p): n for n, nodes in c["nets"].items() for u, p, *_ in nodes}
    anodes = {(u, p) for nodes in c["nets"].values() for u, p, fn, *_ in nodes
              if u in optos and fn.startswith("ANODE") and j.cbp.STRADDLERS[u].get(p) == "DGND"}
    leds = {r for r, p, *_ in c["nets"]["+5V"] if r.startswith("R") and any(
        (u, q) in anodes for (rr, pp), n in pin_net.items() if rr == r and pp != p
        for u, q, *_ in c["nets"][n])}
    assert "R122" in leds and len(leds) > 1, leds
    _, js, stdout = judged[n10_tracks(3.0)]
    n10 = checks(js)["N-10"]
    assert clause(n10, "at most 83 squares")["status"] == "PASS"
    reach = clause(n10, "every LED resistor reached")
    assert reach["status"] == "NOT CHECKED"
    assert f"1 of {len(leds)} reached" in reach["evidence"][0], reach
    assert "KiCad does not connect them to Q10 either" in reach["evidence"][1], reach
    assert n10["status"] == "NOT CHECKED"
    assert "[NOT CHECKED] every LED resistor reached" in stdout


def test_reviewer_n1_outer_pour_is_not_passed(judged):
    """C-1: with a 1.0 mm track, the reviewer's n1 board still crosses an outer-layer +5V
    area whose width the judge does not measure, so N-1 does not PASS."""
    _, js, _ = judged[rv_n1(1.0)]
    n1c = checks(js)["N-1"]
    assert clause(n1c, "pours of +5V on the way")["status"] == "NOT CHECKED"
    assert n1c["status"] == "NOT CHECKED"


def test_region_mode(tmp_path):
    # (the fiber board's NI island is the region: x 145 to 213, y 0 to 90)
    boards = make_boards(tmp_path, [BNI + ";" + BNI_OUT + ";x, y = spot(5, 0, 'NI');"
                                    "track('RWD_BTN', 'F.Cu', [(x, y), (x + 5, y)])"])
    src = next(iter(boards.values()))
    nets = tmp_path / "nets.txt"
    nets.write_text("BARCODE_NI\nNI_5V\nNI_GND\n")
    code, out, stdout = run_judge(src, "--skip-drc", "--nets", str(nets),
                                  "--region", "145,0,213,90", json_out=tmp_path / "r.json")
    gates = {g["id"]: g for g in out["gates"]}
    assert gates["REGION"]["status"] == "FAIL"
    ev = " ".join(gates["REGION"]["evidence"])
    assert "BARCODE_NI" in ev and "outside the region" in ev
    assert "RWD_BTN" in ev and "net not listed" in ev
    st = {c["id"]: c["status"] for c in out["checks"]}
    # nets not listed are absent from a region copy: N/A, never PASS
    for rid in ("G-1", "G-3", "G-10", "N-1", "B-18", "K-23", "G-16", "X-6", "P-5"):
        assert st[rid] == "N/A", (rid, st[rid])
    assert st["K-2"] == "PASS"          # BARCODE_NI is listed and routed, outside AGND
    assert st["K-4"] == "FAIL"          # but a piece of it lies outside the NI island
    assert code == 1


# ---- partial mode (task R2): --routed-nets FILE, PENDING, and the accepted readings -------
# A board routed through stage N is judged on the nets routed so far (routes/routed.nets,
# one net per line). A PROHIBITION is judged on the copper present, listed or not; a
# REQUIREMENT is PENDING until every net it needs is listed.
G10_FOREIGN = CASES["G-10/foreign"][3]      # G10 plus RWD_BTN across x = 232


def gates_of(js) -> dict:
    return {g["id"]: g for g in js["gates"]}


ALL_NETS = sorted(json.loads((REPO / "hardware/breakout/netlist-contract.json").read_text())["nets"])


def write_contract(d: Path, complete=(), touched=None, due=()) -> Path:
    """The stage contract the driver writes (R2 fix round 1): complete.nets, touched.nets
    and due.txt in one directory. touched defaults to every net, so the NET-LISTS gate stays
    out of a test that is not about it."""
    d.mkdir(parents=True, exist_ok=True)
    for name, xs in (("complete.nets", complete), ("touched.nets", ALL_NETS if touched is None
                                                    else touched), ("due.txt", due)):
        (d / name).write_text("".join(x + "\n" for x in xs))
    return d / "complete.nets"


@pytest.fixture(scope="module")
def partial(tmp_path_factory):
    """Scratch boards for partial mode, and a runner that writes the contract files and
    passes --complete-nets (touched.nets and due.txt are read beside it)."""
    d = tmp_path_factory.mktemp("partial")
    boards = make_boards(d, [P8, NI_PLANES, G10, G10_FOREIGN])

    def run(board: Path, *names: str, extra=(), touched=None, due=()):
        tag = key("|".join([str(board), " ".join(names), " ".join(extra), str(touched),
                            " ".join(due)]))
        f = write_contract(d / f"c-{tag}", names, touched, due)
        return run_judge(board, "--complete-nets", str(f), *extra,
                         json_out=d / f"out-{tag}.json")
    return boards, run


NO_DRC = ("--skip-drc", "--reference", str(BOARD))


def test_partial_connectivity_counts_listed_nets(partial):
    boards, run = partial
    # base: U63_VIN routed (L1.2 to U63.2) and listed; the gate counts the listed nets only
    _, out, stdout = run(boards[P8], "U63_VIN", extra=NO_DRC)
    g = gates_of(out)["CONNECTIVITY"]
    ev = " | ".join(g["evidence"])
    assert g["status"] == "PASS", g
    assert "listed nets: 0 unconnected over 1 complete net" in ev, ev
    # the whole-board count is still printed
    # the board's connections (test_unrouted_placed_board) less the one P8 makes
    whole = f"GetUnconnectedCount(False) = {connections() - 1} "
    assert whole in ev and whole in stdout
    # control: the same net listed on the unrouted board FAILs, and names the net
    _, out, _ = run(BOARD, "U63_VIN", extra=NO_DRC)
    g = gates_of(out)["CONNECTIVITY"]
    ev = " | ".join(g["evidence"])
    assert g["status"] == "FAIL", g
    assert "listed nets: 1 unconnected over 1 complete net" in ev and "U63_VIN 1" in ev, ev
    assert f"GetUnconnectedCount(False) = {connections()} " in ev


def test_partial_drc_accepts_only_unlisted_unconnected(partial):
    _, run = partial
    # base: nothing listed. Every unconnected_items entry is on an unlisted net and is set
    # aside; the other classes keep their exceptions (rev B fiber: by part, task 10)
    code, out, stdout = run(BOARD, extra=("--reference", str(BOARD),
                                          "--allow-not-checked", "G-1,FIXED"))
    g = gates_of(out)["DRC"]
    assert g["status"] == "PASS", g
    assert g["evidence"][0] == ("every class: courtyards_overlap 2, silk_edge_clearance 41,"
                                " silk_over_copper 2, silk_overlap 8"), g["evidence"]
    assert g["data"]["unconnected_set_aside"] == 499, g["data"]
    assert g["data"]["unconnected_on_listed"] == 0
    # a partial run passes with requirements PENDING: exit 0
    assert out["not_passing"] == [] and code == 0, (out["not_passing"], stdout[-2000:])
    assert checks(out)["N-4"]["status"] == "PENDING"
    # control: list a net DRC reported unconnected; its entries now count, and are named
    net = g["data"]["set_aside_nets"][0]
    code, out, _ = run(BOARD, net, extra=("--reference", str(BOARD),
                                          "--allow-not-checked", "G-1,FIXED"))
    g = gates_of(out)["DRC"]
    ev = " | ".join(g["evidence"])
    assert g["status"] == "FAIL", g
    assert f"[{net}]" in ev and "on a listed net" in ev, ev
    assert g["data"]["unconnected_on_listed"] >= 1
    assert g["data"]["unconnected_on_listed"] + g["data"]["unconnected_set_aside"] == 499
    assert "DRC" in out["not_passing"] and code == 1


def test_partial_requirement_pending(partial):
    boards, run = partial
    # base: the NI planes board, where N-4 PASSes; with both its nets listed it still does
    _, out, _ = run(boards[NI_PLANES], "NI_5V", "NI_GND", extra=NO_DRC)
    assert checks(out)["N-4"]["status"] == "PASS", checks(out)["N-4"]
    # control: N-4's nets unlisted. N-4 is PENDING, not PASS, and says what it waits on
    _, out, stdout = run(boards[NI_PLANES], "U63_VIN", extra=NO_DRC)
    n4 = checks(out)["N-4"]
    assert n4["status"] == "PENDING", n4
    assert n4["class"] == "requirement"
    for c in n4["clauses"]:
        assert c["status"] == "PENDING" and c["so_far"] == "PASS", c
        assert c["class"] == "requirement" and c["pending_on"], c
    assert "[PENDING] all twelve NI_GND pins used" in stdout
    assert "so far PASS" in stdout
    # per clause: with NI_5V listed and NI_GND not, only the NI_GND clause waits
    _, out, _ = run(boards[NI_PLANES], "NI_5V", extra=NO_DRC)
    n4 = checks(out)["N-4"]
    st = {c["clause"]: c["status"] for c in n4["clauses"]}
    assert st == {"all twelve NI_GND pins used": "PENDING", "both NI_5V pins (8, 14) used": "PASS",
                  "symmetric copper": "PASS"}, st
    assert n4["status"] == "PENDING"
    # and on the unrouted board, where N-4 has no copper at all: PENDING, not N/A
    _, out, _ = run(BOARD, extra=NO_DRC)
    assert checks(out)["N-4"]["status"] == "PENDING", checks(out)["N-4"]


def test_partial_prohibition_still_fails(partial):
    boards, run = partial
    nets = ("PD1_COMP_PFI", "I2C_SCL", "RWD_BTN")
    # base: two G-11 nets cross x = 232 and are listed: the prohibitions PASS, the corridor
    # (a requirement on all of G-11's nets) waits
    _, out, _ = run(boards[G10], *nets, extra=NO_DRC)
    g10 = checks(out)["G-10"]
    assert clause(g10, "only G-11 nets cross")["status"] == "PASS", g10
    assert clause(g10, "only G-11 nets cross")["class"] == "prohibition"
    assert clause(g10, "one corridor")["status"] == "PENDING", g10
    assert g10["status"] == "PENDING" and g10["class"] == "prohibition+requirement"
    # control: a track across x = 232 on a listed non-G-11 net FAILs G-10
    code, out, stdout = run(boards[G10_FOREIGN], *nets, extra=NO_DRC)
    g10 = checks(out)["G-10"]
    c = clause(g10, "only G-11 nets cross")
    assert c["status"] == "FAIL" and "RWD_BTN on F.Cu" in " | ".join(c["evidence"]), c
    assert g10["status"] == "FAIL" and "G-10" in out["not_passing"] and code == 1
    # judged on the copper present: unlisted, the same copper still FAILs
    _, out, _ = run(boards[G10_FOREIGN], extra=NO_DRC)
    assert clause(checks(out)["G-10"], "only G-11 nets cross")["status"] == "FAIL"


def test_pending_not_allowed_without_routed_nets(judged):
    """Without --routed-nets nothing is PENDING: every board of the controls, judged whole."""
    assert judged
    for code, (rc, js, stdout) in judged.items():
        assert "PENDING" not in stdout, code[:80]
        for c in js["checks"]:
            assert c["status"] != "PENDING", (code[:80], c["id"])
            assert all(cl["status"] != "PENDING" for cl in c.get("clauses", [])), (code[:80], c)
        assert js["complete_nets_file"] is None


def _judge_module():
    import importlib.util
    import sys
    sys.path.insert(0, str(JUDGE.parent))
    spec = importlib.util.spec_from_file_location("judge_layout_under_test", JUDGE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_readings_accepted(judged):
    """The user accepted all 27 READINGS there were on 2026-11-22
    (judge-readings-2026-11-22.md). The reading stays marked [judge's reading], so a reader
    can still tell it from a sourced value, with the acceptance beside it. Two readings have
    been added since, S-8 and N-17 (rulings 126 and 125), which the user has not been asked
    about: they carry no acceptance."""
    j = _judge_module()
    new = {"S-8", "N-17"}
    assert len(j.READINGS) == 27 + len(new)
    assert set(j.READINGS) - set(j.ACCEPTED_READINGS) == new
    assert len(j.ACCEPTED_READINGS) == 27 and set(j.ACCEPTED_READINGS.values()) == {"2026-11-22"}
    _, js, stdout = judged[TRIVIAL]
    assert "[judge's reading] [reading accepted 2026-11-22]" in stdout
    with_reading = [c for c in js["checks"] if c.get("judges_reading")]
    assert with_reading
    assert all(c.get("reading_accepted") == (None if c["id"] in new else "2026-11-22")
               for c in with_reading), with_reading
    assert new <= {c["id"] for c in with_reading}
    assert js["readings_accepted"] == {k: None if k in new else "2026-11-22"
                                       for k in j.READINGS}
    # G-1's and FIXED's readings grew after the ruling (task R0, mounting holes): said so
    # and K-4's (task R7 fix round 1, M-5: the barcode's vias and every INTAN_AO* pad), and
    # rev B's task 7 moved five whose words named rev A's geometry or parts (rulings 75, 77,
    # 83, 89, 91)
    assert set(j.READINGS_EXTENDED_SINCE_RULING) == {"G-1", "FIXED", "K-4", "G-10", "B-13",
                                                     "B-18", "N-10", "P-5",
                                                     # task 11m, six layers (rulings 122-124)
                                                     "S-7", "G-3", "N-1", "N-9", "REF",
                                                     "K-35",          # task 11o (ruling 136)
                                                     # rev B fiber, task 10
                                                     "K-2", "B-13-ALL"}
    assert set(j.READINGS_EXTENDED_BY) == set(j.READINGS_EXTENDED_SINCE_RULING)
    # rev B fiber's task 10 moved seven whose words named rev B's geometry or parts
    assert {k for k, v in j.READINGS_EXTENDED_BY.items() if v == "rev B fiber task 10"} == \
        {"G-10", "K-2", "N-1", "N-10", "B-13", "B-13-ALL", "K-35"}
    fixed = checks(js)["FIXED"]
    assert "task R0" in fixed["reading_extended_since_ruling"]
    assert "[extended since the ruling, task R7]" in stdout
    assert "[extended since the ruling, rev B task 7]" in stdout
    assert "[extended since the ruling, task 11m]" in stdout


def test_s8_lists_thin_copper_that_feeds_nothing(judged):
    """The controller's R29: a finger with no contact on it does not fail, and is listed; and
    neither S-8 nor the metrics call a plane with thin copper in it ">12 mm" wide."""
    _, js, stdout = judged[finger(False)]
    s8 = checks(js)["S-8"]
    assert s8["status"] == "PASS"
    listed = [e for e in s8["clauses"][0]["evidence"] if "under 2.0 mm wide" in e]
    assert len(listed) == 1 and "(180.0,49.5)-(210.0,50.5)" in listed[0], s8
    assert [p["neck_mm"] for p in js["metrics"]["pours"]] == [">12"]     # NECK sees no split
    assert ">12 mm" not in stdout and "29." in listed[0], listed


def s8_evidence(js) -> tuple[str, str]:
    c = checks(js)["S-8"]["clauses"][0]
    return c["status"], " | ".join(c["evidence"])


S8_LIST = {("J3.4", "DGND", "In1.Cu"): 0.70, ("J3.18", "DGND", "In1.Cu"): 0.70,
           ("J3.53", "DGND", "In1.Cu"): 0.70, ("J3.12", "DGND", "In1.Cu"): 0.50,
           ("J45.8", "NI_5V", "In4.Cu"): 0.70, ("J45.14", "NI_5V", "In4.Cu"): 0.70,
           ("J45.12", "NI_GND", "In1.Cu"): 0.45,
           # ruling 185 (task 11, the user's decisions of 2026-12-20)
           ("J45.4", "NI_GND", "In1.Cu"): 0.48, ("J45.18", "NI_GND", "In1.Cu"): 0.48,
           ("J45.53", "NI_GND", "In1.Cu"): 0.48, ("J45.7", "NI_GND", "In1.Cu"): 1.44,
           ("J45.9", "NI_GND", "In1.Cu"): 1.44, ("J45.15", "NI_GND", "In1.Cu"): 1.64,
           ("J45.50", "NI_GND", "In1.Cu"): 1.49, ("J45.44", "NI_GND", "In1.Cu"): 1.49}
# ruling 132's reach, 4.0 mm, but for five of ruling 185's, each as measured on stage 4's board
S8_REACH = {"J45.4": 4.5, "J45.18": 4.5, "J45.53": 6.0, "J45.44": 5.75, "J45.50": 12.25}
# ruling 185's contacts that only stage 4's escape vias cut: on a bare J45 field they are
# reached through 2.0 mm, and the judge calls them stale
S8_VIA_CUT = {"J45.7", "J45.9", "J45.15", "J45.44", "J45.50"}


def test_s8_list_is_the_ruled_one(judged):
    """Ruling 131 (the controller's R30) as the fiber board keeps it: ten contacts as ruling
    181 (h) kept them, J45.4, .18 and .53 at 0.48 mm, and J45's NI_GND contacts that stage 4's
    escape vias cut, J45.7, .9, .15, .44 and .50 (ruling 185, the user's decisions of
    2026-12-20), each with its floor, its reach, its reason and what it feeds, and no more. On
    J45's bare field the listed pins of ruling 181 (h) pass at their own floors, and only the
    five that stage 4's vias cut are stale there."""
    j = _judge_module()
    assert {e[:3]: e[3] for e in j.S8_LISTED} == S8_LIST and len(j.S8_LISTED) == 15
    assert all(why and feeds for *_, why, feeds in j.S8_LISTED)
    assert {e[0]: e[4] for e in j.S8_LISTED} == {c: S8_REACH.get(c, 4.0) for c, *_ in S8_LIST}
    status, ev = s8_evidence(judged[j45_field()][1])
    assert status == "PASS"
    for n, w in (("4", "0.73"), ("12", "0.53"), ("18", "0.73"), ("53", "0.73")):
        assert re.search(rf"J45\.{n} at \([^)]*\) is reached only through copper {w} mm wide; listed", ev), ev
    assert set(re.findall(r"STALE: (J45\.\d+) ", ev)) == S8_VIA_CUT, ev


@pytest.fixture(scope="module")
def s8_boards(tmp_path_factory):
    """J45's field with one pin's net changed on the board: pin 22, unlisted and in pin 4's
    row, put on NI_GND; and pin 4, listed on NI_GND, put on NI_5V with that plane poured.
    Neither has a neighbour on its new net, so each has the row's whole web."""
    d = tmp_path_factory.mktemp("s8-listed")
    codes = {"unlisted": "set_pad_net('J45', '22', 'NI_GND');" + j45_field(),
             "net": "set_pad_net('J45', '4', 'NI_5V');" + j45_field(net="NI_5V", layer="In4.Cu"),
             "base": j45_field()}
    boards = make_boards(d, list(codes.values()))
    return d, {n: boards[c] for n, c in codes.items()}


def test_s8_unlisted_pin_on_the_same_connector_fails(s8_boards):
    """J45.22 at 0.73 mm, as wide as its listed neighbour J45.4 has: it is not on the list.
    (J45.22 is unconnected on the fiber board; put on NI_GND it is a contact like J45.4.)"""
    d, boards = s8_boards
    _, js, _ = run_judge(boards["unlisted"], "--skip-drc", json_out=d / "unlisted.json")
    status, ev = s8_evidence(js)
    assert status == "FAIL"
    assert re.search(r"J45\.22 at \([^)]*\) is reached only through copper 0\.73 mm wide( \||$)", ev), ev
    assert "J45.4 at (161.85, 8.91) is reached only through copper 0.73 mm wide; listed" in ev, ev


def test_s8_listed_pin_on_the_wrong_net_fails(s8_boards):
    """J45.4 is listed on NI_GND at 0.48 mm. On NI_5V, at 0.73, its entry does not cover it,
    and is itself wrong."""
    d, boards = s8_boards
    _, js, _ = run_judge(boards["net"], "--skip-drc", json_out=d / "net.json")
    status, ev = s8_evidence(js)
    assert status == "FAIL"
    assert re.search(r"NI_5V on In4\.Cu: J45\.4 at \([^)]*\) is reached only through copper "
                     r"0\.73 mm wide( \||$)", ev), ev
    assert "S8_LISTED has J45.4 as NI_GND on In1.Cu: the pad is on NI_5V" in ev, ev


@pytest.mark.parametrize("change, fault", [
    ("(c, n, 'In4.Cu' if c == 'J45.4' else ln, *q)", "S8_LISTED has J45.4 as NI_GND on In4.Cu"),
    ("(c, 'DGND' if c == 'J45.4' else n, ln, *q)", "S8_LISTED has J45.4 as DGND on In1.Cu"),
    ("('J45.99' if c == 'J45.4' else c, n, ln, *q)", "S8_LISTED has J45.99 as NI_GND on In1.Cu"),
])
def test_s8_entry_on_the_wrong_net_or_layer_fails(s8_boards, change, fault):
    """The same board, with J45.4's entry changed: the entry no longer covers the pin, which
    fails at 0.73 mm, and the entry itself is refused."""
    d, boards = s8_boards
    out = d / f"{key(change)}.json"
    code = (f"import sys; sys.path.insert(0, {str(JUDGE.parent)!r}); import judge_layout as j;"
            f"j.S8_LISTED = tuple({change} for c, n, ln, *q in j.S8_LISTED);"
            f"j.main([{str(boards['base'])!r}, '--skip-drc', '--json', {str(out)!r}])")
    p = subprocess.run([str(KICAD_PY), "-c", code], capture_output=True, text=True, timeout=600)
    assert out.exists(), p.stdout[-2000:] + p.stderr[-2000:]
    status, ev = s8_evidence(json.loads(out.read_text()))
    assert status == "FAIL" and fault in ev, ev
    assert re.search(r"J45\.4 at \([^)]*\) is reached only through copper 0\.73 mm wide( \||$)", ev), ev


# Ruling 134 (the controller's R31): a plane of NI_GND with a via in it, and a via 3 mm off its
# east end, inside the NI island (rev B's stood 10 mm off; the island ends at x = 213)
OFF_VIA = necked(10) + ";via('NI_GND', 211, 50)"
OFF_TRACK = ";track('NI_GND', 'F.Cu', [(211, 50), ({}, 50)], 0.4)"
SCRAP = ";zone('NI_GND', 'In1.Cu', 210, 49, 212, 51)"         # 4 mm2 of fill of its own


def test_s8_via_off_its_plane(tmp_path):
    """A via its plane's fill does not touch is no contact where a track joins it to one that
    passes, and is listed with it; so is one on a scrap of fill of its own, and one whose track
    only overlaps the other's end. Controls: with no track it fails; joined only to a contact
    that itself fails S-8 (the lobe's via, on a 1.0 mm neck) it fails as well; and a second
    piece of 5 mm2 or more is a split plane, whatever joins it."""
    bad_lobe = lobe(1.0) + ";via('NI_GND', 211, 50)" + OFF_TRACK.format(192)
    codes = {"track": OFF_VIA + OFF_TRACK.format(203), "scrap": OFF_VIA + SCRAP + OFF_TRACK.format(203),
             "touch": OFF_VIA + OFF_TRACK.format(208)
             + ";track('NI_GND', 'F.Cu', [(207.85, 50), (203, 50)], 0.4)",
             "none": OFF_VIA, "short": OFF_VIA + OFF_TRACK.format(208), "lobe": bad_lobe,
             "piece": OFF_VIA + ";zone('NI_GND', 'In1.Cu', 209.5, 46, 212.5, 54)" + OFF_TRACK.format(203)}
    boards = make_boards(tmp_path, list(codes.values()))
    got = {}
    for n, c in codes.items():
        _, js, _ = run_judge(boards[c], "--skip-drc", json_out=tmp_path / f"{n}.json")
        got[n] = s8_evidence(js)
    for n in ("track", "scrap", "touch"):
        assert got[n][0] == "PASS", (n, got[n])
        assert re.search(r"via \(211\.00, 50\.00\) is no contact: .* joins it to via "
                         r"\(203\.00, 50\.00\) \(ruling 134\)", got[n][1]), got[n]
    for n in ("none", "short", "lobe"):
        assert got[n][0] == "FAIL", (n, got[n])
        assert ("via (211.00, 50.00) is cut off from the plane, and no track joins it to a "
                "contact that passes") in got[n][1], got[n]
    assert "via (192.00, 50.00) is reached only through copper 0.99" in got["lobe"][1], got["lobe"]
    assert got["piece"][0] == "FAIL" and "in 2 pieces" in got["piece"][1], got["piece"]


# U65's supply pair on the Intan island's planes: a via in each pin and in each of C142's pads,
# INTAN_GND on In1.Cu and ISO_5V on In4.Cu, 1 mm inside the island (232, 0, 286.5, 70)
K35_U65_POUR = ("[via(n, *pad_xy(r, p)) for r, p, n in (('U65', '12', 'ISO_5V'), ('U65', '9', "
                "'INTAN_GND'), ('C142', '1', 'ISO_5V'), ('C142', '2', 'INTAN_GND'))];"
                "zone('INTAN_GND', 'In1.Cu', 233, 1, 285.5, 69);"
                "zone('ISO_5V', 'In4.Cu', 233, 1, 285.5, 69)")


def k35_c142_at(mm):
    """C142 slid along the line from U65 pin 9 through its own pad 2 until that pad stands
    `mm` from the pin, then the pour."""
    return ("cx, cy = pad_xy('C142', '2'); px, py = pad_xy('U65', '9');"
            f"d = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5; k = ({mm} - d) / d;"
            "f = b.FindFootprintByReference('C142').GetPosition();"
            "move('C142', pcbnew.ToMM(f.x) + (cx - px) * k, pcbnew.ToMM(f.y) + (cy - py) * k);"
            + K35_U65_POUR)


def test_k35_judges_the_acsl_6420(tmp_path):
    """Ruling 136: U65, the ACSL-6420, has one isolated supply pair, VDD2 12 and GND2 9, judged
    as the others are, in a clause of its own. Ruling 138's exception (pin 9 within 5.5 mm) is
    withdrawn on the fiber board until task 14, so pin 9 is held to 5.0 mm as every other
    supply pin is: with C142 slid until its pad 2 stands 4.8 mm from pin 9 the pair PASSes;
    at 5.3 mm, which ruling 138 let through on rev B, it FAILs. As placed (fix round 1), C142
    stands 2.85 / 3.39 mm from pins 12 / 9."""
    j = _judge_module()
    nets = json.loads((REPO / "hardware/breakout/netlist-contract.json").read_text())["nets"]
    fn = {p: (n, f) for n, nodes in nets.items() for u, p, f, *_ in nodes if u == "U65"}
    assert fn["12"] == ("ISO_5V", "VDD2_12") and fn["9"] == ("INTAN_GND", "GND2_9"), fn
    assert j.K35_EXCEPTIONS == {}
    near, far = k35_c142_at(4.8), k35_c142_at(5.3)
    boards = make_boards(tmp_path, [near, far])
    for code, want, dist in ((near, "PASS", "/ 4.80 mm, joined to both pins"),
                             (far, "FAIL", "/ 5.30 mm)")):
        _, js, _ = run_judge(boards[code], "--skip-drc", json_out=tmp_path / f"{want}.json")
        c = clause(checks(js)["K-35"], "the ACSL-6420's supply pair")
        ev = " ".join(c["evidence"])
        assert c["status"] == want and "U65 pins 12/9" in ev and dist in ev, c
        assert c["clause"] == "the ACSL-6420's supply pair (both pads within 5.0 mm, joined)", c
        assert "ruling 138" not in ev, c


def test_k35_every_supply_pin_at_5mm():
    """With ruling 138 withdrawn, every supply pin of every optocoupler on the board, from the
    contract, is held to K-35's 5.0 mm, U65 pin 9 among them."""
    j = _judge_module()
    c = json.loads((REPO / "hardware/breakout/netlist-contract.json").read_text())
    optos = sorted(u for u, v in c["component_values"].items() if v.startswith("ACSL-6"))
    pins = {(u, p) for nodes in c["nets"].values() for u, p, *_ in nodes if u in optos}
    supply = [(u, p) for u in optos for p in
              (("10", "9", "15", "16") if c["component_values"][u].startswith("ACSL-6400")
               else ("12", "9"))]
    assert len(optos) == 7 and set(supply) <= pins and len(supply) == 26, (optos, supply)
    assert {j.k35_limit(u, p) for u, p in supply} == {5.0}


def test_k35_unnamed_optocoupler_is_not_checked():
    """K-35 names the ACSL-6400's supply pins and ruling 136 the ACSL-6420's. Any other
    optocoupler in U65's place is NOT CHECKED, not judged on the ACSL-6420's pins 12/9; the
    ACSL-6420 itself, with no capacitor, FAILs. A fake board: U65's two supply nets routed, no
    capacitor in the contract."""
    from types import SimpleNamespace
    j = _judge_module()
    rail, gnd = "ISO_5V", "INTAN_GND"

    def judge(value):
        fake = SimpleNamespace(
            dom={"pins": {"U65": {"12": rail, "9": gnd}}}, optos=["U65"],
            contract={"component_values": {"U65": value}}, present={rail, gnd},
            m=SimpleNamespace(copper_nets={rail, gnd}, pad_by={}), verdict=j.Judge.verdict)
        r = j.Result("K-35", "K-35", 2)
        j.Judge.k35(fake, r)
        return r.finish()

    r = judge("ACSL-6430-00TE")
    assert r.status == "NOT CHECKED" and len(r.clauses) == 1, r.clauses
    name = r.clauses[0]["clause"]
    assert name == "U65 (ACSL-6430-00TE) supply pins", name
    key = [k for k, rx, *_ in j.CLASSES["K-35"] if re.search(rx, name)]
    assert key == ["other-part"], key
    r = judge("ACSL-6420-00TE")
    assert r.status == "FAIL" and "U65 pins 12/9" in r.clauses[0]["evidence"][0], r.clauses


# a plane of +5V on In4.Cu from Q10's via (near (224, 97)) to a via beside R122 ((137, 74)): a
# block over the via (x 190 to 228, y 92 to 112), a stretch 25 mm long and `w` mm wide (x 165
# to 190, from y = 103, clear of U62's pins at x = 180, y 82 to 95), and a block over the far
# via (x 130 to 165, y 70 to 112); then N-10's F.Cu stub into R122 pad 1
def n10_plane(w):
    return (N10_AT + "track('+5V', 'F.Cu', [q, v], 2.0); via('+5V', *v);"
            "zonepoly('+5V', 'In4.Cu', [(130, 70), (165, 70), (165, 103), (190, 103), (190, 92),"
            f" (228, 92), (228, 112), (190, 112), (190, {103 + w}), (165, {103 + w}), (165, 112),"
            " (130, 112)]);"
            "via('+5V', *far);" + N10_STUB)


def test_n10_upper_bound(judged, tmp_path):
    """Ruling 136: a path through the +5V plane passes N-10 on an upper bound. On copper: a wide
    plane passes; the same plane with a 25 mm stretch 0.6 mm wide does not (no 1 mm cell fits it,
    so no bound is found), and neither does B.Cu's strip, entered by a track and not a via. In
    the arithmetic: a bar one cell wide is its length in squares, a slab at least its length over
    its width, and cells that do not meet give no bound."""
    j = _judge_module()
    boards = make_boards(tmp_path, [n10_plane(8.0), n10_plane(0.6)])
    for w, want in ((8.0, "PASS"), (0.6, "NOT CHECKED")):
        _, js, _ = run_judge(boards[n10_plane(w)], "--skip-drc", json_out=tmp_path / f"n{w}.json")
        c = clause(checks(js)["N-10"], "at most 83 squares")
        assert c["status"] == want, (w, c)
        if want == "PASS":
            top, low = map(float, re.search(r"at most ([\d.]+) squares.*at least ([\d.]+)",
                                            c["evidence"][0]).groups())
            assert 10 < low < top <= 83, c
    c = clause(checks(judged[rv_n10(4.0)][1])["N-10"], "at most 83 squares")
    assert c["status"] == "NOT CHECKED" and "no upper bound found" in " ".join(c["evidence"]), c
    bar = {(i, 0) for i in range(31)}
    assert abs(j.sheet_network(bar, (0, 0), (30, 0)) - 30) < 1e-6
    slab = {(i, k) for i in range(41) for k in range(5)}
    assert 40 / 5 < j.sheet_network(slab, (0, 2), (40, 2)) < 40 / 5 + 1.5
    assert j.sheet_network(bar - {(15, 0)}, (0, 0), (30, 0)) is None
    box = [((0, 0), (10.2, 0)), ((10.2, 0), (10.2, 4)), ((10.2, 4), (0, 4)), ((0, 4), (0, 0))]
    assert j.Judge.clean_cells(box, 0.1, 0.1) == {(i, k) for i in range(10) for k in range(3)}


# (victim's width, aggressor's width, distance between centre lines), mm
FACING_PROBES = [(.25, .25, 0), (.25, .25, .75), (.25, .25, 1.5), (.2, .2, .3), (.25, .3, 0),
                 (.25, .5, .4), (.25, .8, .8), (.25, 1., 0), (.25, 1., .5), (.25, 1., 1.2),
                 (.25, 2., 1.1), (.25, 4., 2.), (.5, 1., .6), (.6, .25, .3)]


def test_n17_coupling_never_under_reads(monkeypatch):
    """The judge's tables (KiCad's Python) against the solver itself (this one, which has
    numpy), for tracks of every width in use and wider: never more than 2% under it, the
    tables' interpolation and rounding. The first reading gave 0.028 for the 1.0 mm track at
    0.5 mm, which is 0.110."""
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(JUDGE.parent))
    from facing_capacitance import solve
    p = subprocess.run([str(KICAD_PY), "-c", f"import sys; sys.path.insert(0, {str(JUDGE.parent)!r});"
                        f"import judge_layout as j; print('GOT', [j.facing_pf_per_mm(d, w, v) "
                        f"for v, w, d in {FACING_PROBES}])"], capture_output=True, text=True, timeout=300)
    got = json.loads(re.search(r"GOT (\[.*\])", p.stdout).group(1))
    assert len(got) == len(FACING_PROBES), p.stderr[-2000:]
    for (v, w, d), c in zip(FACING_PROBES, got):
        want = solve(d, w=v, wa=w, half=5.0)[1]
        assert c >= 0.98 * want - 5e-5, (v, w, d, c, want)
    assert abs(got[FACING_PROBES.index((.25, 1., .5))] - 0.110) < 0.001


def test_n17_tables_are_this_stacks(monkeypatch):
    """N-17's figures are a solution of one cross-section, the board's. Each dimension the
    solver uses is STACKUP's own, so a change to the L3-L4 prepreg, a core or the inner copper
    fails here until facing_capacitance.py is corrected, and the two tables' middles are then
    that solution's (ruling 132)."""
    pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(JUDGE.parent))
    import facing_capacitance as fc
    p = subprocess.run([str(KICAD_PY), "-c", f"import sys; sys.path.insert(0, {str(JUDGE.parent)!r});"
                        "import judge_layout as j, gen_breakout_pcb as g, json;"
                        "print('GOT', json.dumps([g.STACKUP, j.FACING_PF_PER_MM[0],"
                        " dict(j.FACING_WIDE_PF_PER_MM)[0.0]]))"],
                       capture_output=True, text=True, timeout=300)
    stack, aligned, wide = json.loads(re.search(r"GOT (\[.*\])", p.stdout).group(1))
    layers = re.findall(r'\(layer "([^"]+)" \(type "[^"]+"\) \(thickness ([\d.]+)\)'
                        r'(?: \(material "[^"]+"\) \(epsilon_r ([\d.]+)\))?', stack)
    at = {n: k for k, (n, _, _) in enumerate(layers)}
    a, b = at["In2.Cu"], at["In3.Cu"]
    assert (at["In1.Cu"], at["In4.Cu"], b) == (a - 2, b + 2, a + 2), layers
    assert [tuple(map(float, layers[k][1:])) for k in (a - 1, a + 1, b + 1)] == [
        (fc.CORE, fc.CORE_DK), (fc.PUBLISHED, fc.PP_DK), (fc.CORE, fc.CORE_DK)], layers
    assert {float(layers[k][1]) for k in (a, b)} == {fc.CU}
    assert abs(fc.GAP - (fc.PUBLISHED - fc.CU)) <= fc.H / 2
    assert aligned == [0.0, round(fc.solve(0.0, half=fc.WIDE_HALF)[1], 4)]
    assert wide == round(fc.solve(fc.WIDE / 2, wa=fc.WIDE, half=fc.WIDE_HALF, tol=1e-8)[1], 4)


def test_every_clause_is_classified(judged):
    """Each check, and each of its clauses, is a prohibition or a requirement (task R2), so
    partial mode knows which to judge on the copper present and which to hold PENDING."""
    j = _judge_module()
    declared = set(re.findall(r'\bA\("([^"]+)"', JUDGE.read_text()))
    assert set(j.CLASSES) == declared, set(j.CLASSES) ^ declared
    seen = set()
    for code, (rc, js, stdout) in judged.items():
        for c in js["checks"]:
            assert c["class"] in ("prohibition", "requirement", "prohibition+requirement"), c
            for cl in c.get("clauses", []):
                if cl["clause"] == "the check ran":
                    continue
                assert cl["class"] in ("prohibition", "requirement"), (c["id"], cl)
                assert cl["key"] in j.clause_keys(c["id"]), (c["id"], cl)   # its DUE key
                seen.add((c["id"], cl["class"]))
    assert ("N-4", "requirement") in seen and ("G-10", "prohibition") in seen
    # each check's keys are unique to one class, and every pattern compiles
    for rid, specs in j.CLASSES.items():
        kinds = {}
        for key_, pat, kind, nets, why in specs:
            re.compile(pat)
            assert kinds.setdefault(key_, kind) == kind, (rid, key_)
            assert (nets is None) == (kind == "prohibition"), (rid, key_)


def test_contract_bad_argument(tmp_path):
    """Exit 2 on a bad contract: a name that is not a net, a missing file (the sibling
    touched.nets included), a --due entry that is neither a check ID nor a clause key,
    --touched-nets or --due without --complete-nets, and partial mode with --nets."""
    good = write_contract(tmp_path / "good", ["U63_VIN"], ["U63_VIN"], ["G-1/overlap", "S-7"])
    unknown = write_contract(tmp_path / "unknown", ["U63_VIN", "NO_SUCH_NET"])
    baddue = write_contract(tmp_path / "baddue", due=["G-1/no-such-clause"])
    lonely = tmp_path / "lonely"
    lonely.mkdir()
    (lonely / "complete.nets").write_text("U63_VIN\n")       # no touched.nets beside it
    for extra, said in (
            (["--complete-nets", str(unknown)], "NO_SUCH_NET"),
            (["--routed-nets", str(unknown)], "NO_SUCH_NET"),        # the old name
            (["--complete-nets", str(tmp_path / "missing.nets")], "cannot read"),
            (["--complete-nets", str(lonely / "complete.nets")], "--touched-nets: cannot read"),
            (["--complete-nets", str(baddue)], "G-1/no-such-clause"),
            (["--due", str(good.parent / "due.txt")], "give --complete-nets too"),
            (["--complete-nets", str(good), "--nets", str(good)], "Give one or the other")):
        p = subprocess.run([str(KICAD_PY), str(JUDGE), str(BOARD), "--skip-drc", *extra],
                           capture_output=True, text=True, timeout=300)
        assert p.returncode == 2, (extra, p.stdout[-800:], p.stderr[-800:])
        assert said in p.stdout, (extra, p.stdout[-800:])


# ---- the stage contract (R2 fix round 1): complete, touched and due ----------------------
PLANE_NETS = ["AGND", "DGND", "NI_GND", "INTAN_GND", "+12V", "-12V", "+5V", "+3V3", "NI_5V",
              "ISO_P12", "ISO_N12", "ISO_5V"]
# The reviewer's scratch R3 (task-R2-review.md, C-1), re-cut for the fiber board's regions
# (task 10): rectangles for the 12 plane nets, grounds on In1.Cu and rails on In4.Cu, each 1 mm
# inside its region; no track or via. DGND's and AGND's regions are not rectangles, so each is
# drawn as rectangles that touch, and fills in pieces. DGND's rails split at y = 109: +5V
# behind (Q10's TP3 and U62), +3V3 in front (TP4); AGND's at y = 89, +12V behind and beside the
# Intan island (TP1), -12V in front (TP2); the Intan island's three rails side by side, each
# over its test point (TP5, TP6) or U63.4.
RV_R3 = ";".join([
    "zone('NI_GND','In1.Cu',146,1,212,89)", "zone('INTAN_GND','In1.Cu',233,1,285.5,69)",
    "zone('DGND','In1.Cu',1,1,144,239)", "zone('DGND','In1.Cu',144,91,231,239)",
    "zone('DGND','In1.Cu',214,1,231,91)", "zone('AGND','In1.Cu',233,71,319,239)",
    "zone('AGND','In1.Cu',287.5,1,319,71)", "zone('NI_5V','In4.Cu',146,1,212,89)",
    "zone('ISO_5V','In4.Cu',233,1,262,69)", "zone('ISO_P12','In4.Cu',264,1,276.5,69)",
    "zone('ISO_N12','In4.Cu',278.5,1,285.5,69)", "zone('+5V','In4.Cu',1,1,144,108)",
    "zone('+5V','In4.Cu',144,91,231,108)", "zone('+5V','In4.Cu',214,1,231,91)",
    "zone('+3V3','In4.Cu',1,110,231,239)", "zone('+12V','In4.Cu',233,71,319,88)",
    "zone('+12V','In4.Cu',287.5,1,319,71)", "zone('-12V','In4.Cu',233,90,319,239)"])
# The same planes as a DRC-clean R3 would draw them: one outline per domain, no two zones of
# a net touching (the reviewer's touch, zones_intersect), islands removed. On the fiber board
# every rail has a through-hole pin of its own inside its outline (TP1 to TP6, U62.1, U63.4),
# so none needs the via rev B gave C75 and C144.
R3_OUTLINES = [
    ("DGND", "In1.Cu", [(1, 1), (144, 1), (144, 91), (214, 91), (214, 1), (231, 1), (231, 239),
                        (1, 239)]),
    ("AGND", "In1.Cu", [(287.5, 1), (319, 1), (319, 239), (233, 239), (233, 71), (287.5, 71)]),
    ("NI_GND", "In1.Cu", [(146, 1), (212, 1), (212, 89), (146, 89)]),
    ("INTAN_GND", "In1.Cu", [(233, 1), (285.5, 1), (285.5, 69), (233, 69)]),
    ("+5V", "In4.Cu", [(1, 1), (144, 1), (144, 91), (214, 91), (214, 1), (231, 1), (231, 108),
                       (1, 108)]),
    ("+3V3", "In4.Cu", [(1, 110), (231, 110), (231, 239), (1, 239)]),
    ("+12V", "In4.Cu", [(287.5, 1), (319, 1), (319, 88), (233, 88), (233, 71), (287.5, 71)]),
    ("-12V", "In4.Cu", [(233, 90), (319, 90), (319, 239), (233, 239)]),
    ("NI_5V", "In4.Cu", [(146, 1), (212, 1), (212, 89), (146, 89)]),
    ("ISO_5V", "In4.Cu", [(233, 1), (262, 1), (262, 69), (233, 69)]),
    ("ISO_P12", "In4.Cu", [(264, 1), (276.5, 1), (276.5, 69), (264, 69)]),
    ("ISO_N12", "In4.Cu", [(278.5, 1), (285.5, 1), (285.5, 69), (278.5, 69)]),
]


def r3_planes(skip=()):
    # stage 2's own pour settings (routes/stage-02.json: 0.2 mm clearance, thermal pads, 0.4
    # mm gap, 0.6 mm spokes). At KiCad's default clearance and solid pads the 68-pin
    # connectors cut pockets off, or leave them on a 0.8 mm neck, and S-8 fails the plane
    z = [f"zonepoly('{n}', '{ln}', {pts}); [(q.SetLocalClearance(F(0.2)), "
         f"q.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL), q.SetThermalReliefGap(F(0.4)), "
         f"q.SetThermalReliefSpokeWidth(F(0.6)), q.SetIslandRemovalMode("
         f"pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)) for q in b.Zones() "
         f"if q.GetZoneName() == 'test_{n}_{ln}']" for n, ln, pts in R3_OUTLINES if n not in skip]
    return ";".join(z)


R3 = r3_planes()
R3_NO_ISO_N12 = r3_planes(skip=("ISO_N12",))
R3_DUE = ["S-7", "G-1/overlap", "G-3"]
# M-1: U3_FB (4 pads) joined U3.2 to C13.1 only (the reviewer's probe ran to R1.2; on the fiber
# board that line crosses U3.1 and R1.1, ISO_P12's)
HALF_FB = "track('U3_FB','F.Cu',[pad_xy('U3','2'), pad_xy('C13','1')], 0.2)"


def g11_all(drop=()):
    """A 0.8 mm F.Cu track across x = 232 for every G-11 net, inside the split's gap, 1.5 mm
    apart from y = 85, just in front of NT1 (y about 81 to 83; a pad there would take the
    track's net), inside the fiber board's corridor (y 74 to 126)."""
    ys = [85 + 1.5 * k for k in range(20)]
    nets = [n for n in sorted(_judge_module().G11_NETS) if n not in drop]
    assert len(nets) <= len(ys)
    return ";".join(f"track('{n}', 'F.Cu', [(231.6, {y}), (232.4, {y})])"
                    for n, y in zip(nets, ys))


@pytest.fixture(scope="module")
def contract(tmp_path_factory):
    d = tmp_path_factory.mktemp("contract")
    codes = {"rv": RV_R3, "r3": R3, "r3-no-iso-n12": R3_NO_ISO_N12, "half": HALF_FB,
             "g11": g11_all(), "g11-less": g11_all(drop=("+3V3",)),
             "g11-late": g11_all(drop=("A_PULSE_NI", "A_BREATH_NI")),
             "g11-late-less": g11_all(drop=("A_PULSE_NI", "A_BREATH_NI", "+3V3"))}
    boards = make_boards(d, list(codes.values()))
    boards = {k: boards[c] for k, c in codes.items()}

    def run(which, complete=(), touched=None, due=(), extra=("--skip-drc",)):
        tag = key("|".join([which, " ".join(complete), str(touched), " ".join(due),
                            " ".join(extra)]))
        f = write_contract(d / f"c-{tag}", complete, touched, due)
        return run_judge(boards[which], "--complete-nets", str(f), "--reference", str(BOARD),
                         *extra, json_out=d / f"out-{tag}.json")
    return run


def test_contract_r3_planes_pass(contract):
    """R3's shape: the plane nets touched, none complete, DUE = S-7, the G-1 plane clause and
    G-3. The DRC-clean planes exit 0, DRC run, G-1 waived for its hardware clause, S-8 passing
    with the ten MDR68 contacts ruling 181 (h) keeps listed held at their floors (without the
    list they are the S-8 failures); the reviewer's own board (which DRC faults for
    zones_intersect and isolated_copper, its own drawing) fails on the skipped DRC and on S-8
    (ruling 126), and passes S-7."""
    code, out, stdout = contract("r3", touched=PLANE_NETS, due=R3_DUE,
                                 extra=("--allow-not-checked", "G-1"))
    assert out["not_passing"] == [] and code == 0, (out["not_passing"], stdout[-3000:])
    s8 = checks(out)["S-8"]
    assert s8["status"] == "PASS", s8
    held = dict(re.findall(r"(J\d+\.\d+) at \([^)]*\) is reached only through copper "
                           r"([\d.]+) mm wide; listed", "\n".join(s8["clauses"][0]["evidence"])))
    assert held == {"J3.4": "0.73", "J3.12": "0.53", "J3.18": "0.73", "J3.53": "0.73",
                    "J45.4": "0.73", "J45.8": "0.73", "J45.12": "0.53", "J45.14": "0.73",
                    "J45.18": "0.73", "J45.53": "0.73"}, held
    g = gates_of(out)
    assert g["CONNECTIVITY"]["status"] == g["NET-LISTS"]["status"] == g["DRC"]["status"] == "PASS"
    st = checks(out)
    s7 = st["S-7"]
    assert s7["status"] == "PASS" and {c["key"]: c["status"] for c in s7["clauses"]} == \
        {"S-7/layer": "PASS", "S-7/signal": "PASS", "S-7/region": "PASS",
         "S-7/poured": "PASS"}, s7
    assert all(c["due"] == "S-7" for c in s7["clauses"])
    assert clause(st["G-1"], "no AGND/DGND pour overlap")["due"] == "G-1/overlap"
    assert st["G-3"]["status"] == "PASS"
    for rid in ("K-35", "N-10", "N-1", "B-18"):        # the reviewer's due-too-early checks
        assert st[rid]["status"] == "PENDING", st[rid]
    code, out, _ = contract("rv", touched=PLANE_NETS, due=R3_DUE,
                            extra=("--skip-drc", "--allow-not-checked", "G-1"))
    # and S-8 since ruling 126: its planes are rectangles side by side, at KiCad's default
    # clearance, and fill in pieces
    assert out["not_passing"] == ["DRC", "S-8"], out["not_passing"]
    assert "AGND on In1.Cu: in 2 pieces" in " | ".join(checks(out)["S-8"]["clauses"][0]["evidence"])
    assert checks(out)["S-7"]["status"] == "PASS"


def test_contract_r3_missing_plane_fails_s7(contract):
    code, out, _ = contract("r3-no-iso-n12", touched=PLANE_NETS, due=R3_DUE)
    s7 = checks(out)["S-7"]
    c = clause(s7, "every plane net poured")
    assert c["status"] == "FAIL" and c["class"] == "requirement", c
    assert "ISO_N12: 0 mm2 of fill on In4.Cu inside the INTAN region" in c["evidence"], c
    assert s7["status"] == "FAIL" and "S-7" in out["not_passing"] and code == 1
    # not due, the same missing plane waits: S-7's requirement is PENDING, so far FAIL
    _, out, _ = contract("r3-no-iso-n12", touched=PLANE_NETS)
    c = clause(checks(out)["S-7"], "every plane net poured")
    assert c["status"] == "PENDING" and c["so_far"] == "FAIL", c


def test_contract_due_not_met_fails(contract):
    """A DUE check that is not met FAILs the run, N/A included: N-1 on the R3 planes (Q10
    has no copper) and K-35 (the bypass capacitors are not joined)."""
    code, out, stdout = contract("r3", touched=PLANE_NETS, due=R3_DUE + ["N-1", "K-35/joined"])
    st = checks(out)
    assert st["N-1"]["status"] == "FAIL", st["N-1"]
    ev = " | ".join(e for c in st["N-1"]["clauses"] for e in c["evidence"])
    assert "DUE (N-1): N/A, not PASS" in ev, ev
    k35 = clause(st["K-35"], "a capacitor at each pin pair")
    assert k35["status"] == "FAIL" and k35["due_was"] == "FAIL" and "NOT joined" in \
        " | ".join(k35["evidence"]), k35
    assert {"N-1", "K-35"} <= set(out["not_passing"]) and code == 1
    assert "DUE (K-35/joined)" in stdout


def test_contract_requirement_not_due_is_pending(contract):
    """On the R3 planes K-35 is not due and its nets are touched, not complete: PENDING, with
    what it found so far (FAIL: not joined) kept; it does not count against the exit code."""
    _, out, stdout = contract("r3", touched=PLANE_NETS, due=R3_DUE)
    c = clause(checks(out)["K-35"], "a capacitor at each pin pair")
    assert c["status"] == "PENDING" and c["so_far"] == "FAIL" and c["pending_on"], c
    assert "K-35" not in out["not_passing"]
    assert "(K-35/joined; requirement; so far FAIL" in stdout


def test_contract_copper_on_an_unlisted_net_fails(contract):
    code, out, _ = contract("r3", touched=[n for n in PLANE_NETS if n != "DGND"], due=R3_DUE)
    g = gates_of(out)["NET-LISTS"]
    assert g["status"] == "FAIL" and g["data"]["stray"] == ["DGND"], g
    assert "copper on 1 net(s) in neither list: DGND" in g["evidence"][0]
    assert "NET-LISTS" in out["not_passing"] and code == 1
    # listed complete instead, it is accounted for (and CONNECTIVITY then counts it)
    _, out, _ = contract("r3", complete=["DGND"], touched=[n for n in PLANE_NETS if n != "DGND"],
                         due=R3_DUE)
    assert gates_of(out)["NET-LISTS"]["status"] == "PASS"
    assert gates_of(out)["CONNECTIVITY"]["status"] == "FAIL"


def test_short_on_an_unjoined_net_never_passes(contract):
    """M-1: U3_FB joined U3.2 to C13.1 only (routed for less than the MST of its four pads) is not
    a SHORT PASS, in partial mode with its nets complete, due, or in full mode. Rev B's U4 FB and NR nets are U4_ADJ and U4_NR
    (ruling 89)."""
    fb = ["U3_FB", "U3_NRSS", "U4_ADJ", "U4_NR"]
    _, out, _ = contract("half", complete=fb)
    c = clause(checks(out)["P-5"], "FB and NR/SS on short traces")
    # NOT CHECKED on U3_FB (M-1), and FAIL once the three other nets are listed complete
    # with no copper at all (fix round 2, NB-1). In full mode the clause is NOT CHECKED: the
    # P-5/short control's base.
    assert c["status"] == "FAIL" and c["no_copper"] == ["U3_NRSS", "U4_ADJ", "U4_NR"], c
    assert c["evidence"][0].startswith("NOT CHECKED on the nets with copper, but 3 net(s)")
    m = re.search(r"U3_FB: ([\d.]+) mm routed against ([\d.]+) mm MST; the net is not fully joined",
                  c["evidence"][1])
    assert m, c
    # the routed copper is the one join, and shorter than the MST, so the net cannot be complete
    at = {(f.ref, p.num): (p.x, p.y) for f in cbp.read_board(BOARD.read_text())["footprints"]
          if f.ref in ("U3", "C13") for p in f.pads}
    joined = math.dist(at["U3", "2"], at["C13", "1"])
    assert float(m.group(1)) == pytest.approx(joined, abs=0.01) and joined < float(m.group(2)), c
    assert checks(out)["P-5"]["status"] != "PASS"
    _, out, _ = contract("half", due=["P-5/short"])
    c = clause(checks(out)["P-5"], "FB and NR/SS on short traces")
    assert c["status"] == "FAIL" and c["no_copper"] == ["U3_NRSS", "U4_ADJ", "U4_NR"], c
    assert "DUE (P-5/short): FAIL, not PASS" in c["evidence"][0], c


def test_every_g11_net_crosses(contract):
    """M-3: G-11 lists the nets that must cross x = 232, so each crosses at least once.
    Base: all 18 cross (1.5 mm apart: one corridor; rev A had 48, 32 of them the mux address
    lines; the fiber board's 18 are ruling 166's, 179's and 200's). Control: +3V3 left out."""
    _, out, _ = contract("g11", due=["G-10"])
    g10 = checks(out)["G-10"]
    assert clause(g10, "every G-11 net crosses x = 232")["status"] == "PASS", g10
    assert "all 18 G-11 nets on the board cross" in \
        clause(g10, "every G-11 net crosses x = 232")["evidence"]
    _, out, _ = contract("g11-less", due=["G-10"])
    c = clause(checks(out)["G-10"], "every G-11 net crosses x = 232")
    assert c["status"] == "FAIL" and "1 G-11 net(s) do not cross: +3V3" in c["evidence"][-1], c
    # not due and +3V3 not complete: PENDING
    _, out, _ = contract("g11-less")
    c = clause(checks(out)["G-10"], "every G-11 net crosses x = 232")
    assert c["status"] == "PENDING" and c["so_far"] == "FAIL", c


def test_only_stage_10s_two_nets_may_wait_to_cross(contract):
    """Task 5k's review, m-1: from stage 7 on (its due list names G-10/each-pkg) the judge itself lets A_PULSE_NI and A_BREATH_NI
    wait for stage 10 and no other net. Controls: +3V3 missing, alone and beside the two, is a FAIL. (The exit code is
    test_g10_waits_for_two_nets_and_no_other's, on the real board: here the package nets miss their packages, so G-10 fails anyway.)"""
    due, seen = ["G-10/each-pkg"], {}
    assert _judge_module().CROSS_AT_10 == {"A_PULSE_NI", "A_BREATH_NI"}
    for which in ("g11-late", "g11-late-less", "g11-less"):
        _, out, _ = contract(which, due=due)
        seen[which] = clause(checks(out)["G-10"], "every G-11 net crosses x = 232")
    assert seen["g11-late"]["status"] == "PENDING" and seen["g11-late"]["so_far"] == "FAIL", seen
    for which in ("g11-late-less", "g11-less"):
        assert seen[which]["status"] == "FAIL" and seen[which]["evidence"][0].endswith("missing too: +3V3"), seen


# ---- R2 fix round 2: the DUE seams ---------------------------------------------------------
CONTRACT_JSON = REPO / "hardware" / "breakout" / "netlist-contract.json"
# every K-33 leg pair joined: a via at each pad, B.Cu tracks to the midpoint of the two driver
# pins, and from it to the LED's pad
K33_ALL = f'''
NETS = json.load(open({str(CONTRACT_JSON)!r}))["nets"]
LEGS = []
for a, c in (("U8", "U70"), ("U9", "U71"), ("U11", "U73"), ("U10", "U72")):
    for n, nodes in sorted(NETS.items()):
        fa = [pin for ref, pin, fn, _ in nodes if ref == a and fn.startswith("Y")]
        fc = [pin for ref, pin, fn, _ in nodes if ref == c and fn.startswith("Y")]
        if fa and fc:
            LEGS.append((n, (a, fa[0]), (c, fc[0])))
for n, pa, pc in LEGS:
    A, C = pad_xy(*pa), pad_xy(*pc)
    j = ((A[0] + C[0]) / 2, (A[1] + C[1]) / 2)
    via(n, *A); via(n, *C); track(n, 'B.Cu', [A, j]); track(n, 'B.Cu', [j, C])
    for ref, pin, *_ in NETS[n]:
        if (ref, pin) not in (pa, pc):
            L = pad_xy(ref, pin); via(n, *L); track(n, 'B.Cu', [j, (j[0], L[1]), L])
'''
# every K-23 divider net joined as a star from its header pin, and the shorter twin of each
# pair lengthened by a dangling stub to the other's length (the pads are not symmetric)
K23_ALL = r'''
import math
may_touch('*')      # the stars run straight from pad to pad, over whatever is between
K23_PADS = {}
for f in b.GetFootprints():
    for p in f.Pads():
        n = p.GetNetname()
        if n.startswith("A_MISC") and (n.endswith("_MID") or n.endswith("_DIV")):
            K23_PADS.setdefault(n, []).append((f.GetReference(), p.GetNumber()))
def star(net):
    ps = sorted(K23_PADS[net], key=lambda q: (not q[0].startswith("J"), q))
    hub = pad_xy(*ps[0]); L = 0.0
    for q in ps[1:]:
        e = pad_xy(*q); track(net, 'F.Cu', [hub, e]); L += math.dist(hub, e)
    return L, hub
for m in ("A_MISC2", "A_MISC3"):          # MISC1 went with ruling 157
    for a, c in ((m + "_MID", m + "_SHLD_MID"), (m + "_DIV", m + "_SHLD_DIV")):
        la, ha = star(a); lc, hc = star(c)
        short, h, d = (a, ha, lc - la) if la < lc else (c, hc, la - lc)
        if d > 0.05:
            track(short, 'F.Cu', [h, (h[0], h[1] + d)])
'''
K23_NETS = [f"A_MISC{k}_{s}" for k in (2, 3) for s in ("MID", "SHLD_MID", "DIV", "SHLD_DIV")]


@pytest.fixture(scope="module")
def seams(tmp_path_factory):
    d = tmp_path_factory.mktemp("seams")
    codes = {"b18-one": b18_sense(0.0), "k23-one": k23(), "k33-one": k33(4.5),
             "ni-planes": K35_BASE, "k33-all": K33_ALL, "k23-all": K23_ALL}
    boards = make_boards(d, list(codes.values()))
    boards = {k: boards[c] for k, c in codes.items()}

    def run(which, complete=(), due=(), extra=("--skip-drc",)):
        tag = key("|".join([which, " ".join(complete), " ".join(due), " ".join(extra)]))
        f = write_contract(d / f"c-{tag}", complete, None, due)
        return run_judge(boards[which], "--complete-nets", str(f), "--reference", str(BOARD),
                         *extra, json_out=d / f"out-{tag}.json")
    return run


# (board, DUE, check, a net it needs that has no copper there)
SUBSET = {
    "B-18": ("b18-one", ["B-18"], "B-18", "A_PD1_NI_BUF"),
    "K-23": ("k23-one", ["K-23/length", "K-23/vias"], "K-23", "A_MISC3_MID"),
    "K-33": ("k33-one", ["K-33"], "K-33", "EVT_D1_BUF"),
    "K-35": ("ni-planes", ["K-35/joined"], "K-35", "INTAN_GND"),
}


@pytest.mark.parametrize("name", sorted(SUBSET))
def test_due_requirement_needs_every_net(seams, name):
    """NB-1: a due requirement is not met by the subset of its nets that has copper. Each
    board routes one net or pair (B-18: A_PD2_NI_BUF; K-23: A_MISC2_MID's pair, A_MISC3's bare; K-33: EVT_D0_BUF;
    K-35: the NI planes only, K35_BASE), on which the clause alone would PASS."""
    which, due, rid, bare = SUBSET[name]
    _, base, _ = seams(which)                     # not due: PENDING, so far PASS on the subset
    assert checks(base)[rid]["status"] == "PENDING", checks(base)[rid]
    code, out, stdout = seams(which, due=due)
    chk = checks(out)[rid]
    assert chk["status"] == "FAIL", chk
    hit = [c for c in chk["clauses"] if bare in c.get("no_copper", [])]
    assert hit, chk
    assert any("PASS on the nets with copper, but" in c["evidence"][1] for c in hit), hit
    assert rid in out["not_passing"] and code == 1


def test_complete_requirement_needs_every_net(seams):
    """NB-1, the complete-gated case: B-18 not due, but every net it needs listed complete,
    with only A_PD2_NI_BUF routed, FAILs (and CONNECTIVITY with it)."""
    _, out, _ = seams("b18-one", complete=B17_ALL + ["AGND"])
    b18 = checks(out)["B-18"]
    assert b18["status"] == "FAIL" and any("A_PD1_NI_BUF" in c.get("no_copper", [])
                                           for c in b18["clauses"]), b18
    assert gates_of(out)["CONNECTIVITY"]["status"] == "FAIL"


# B-17's signals (ruling 83), in place of rev A's eight mux outputs
B17_ALL = ["A_PD1_NI_BUF", "A_PD2_NI_BUF"]


def test_k33_due_whole_passes(seams):
    """NB-2: K-33 due as a whole PASSes on correct legs: its joined clause is written when it
    holds, not only when it fails."""
    _, out, _ = seams("k33-all", due=["K-33"])
    k33 = checks(out)["K-33"]
    assert k33["status"] == "PASS", k33
    assert {c["key"]: c["status"] for c in k33["clauses"]} == {"K-33/joined": "PASS",
                                                                "K-33/legs": "PASS"}
    assert f"EVT_D0_BUF: {D0_PINS[0]} and {D0_PINS[1]} joined to the LED" in \
        clause(k33, "both outputs joined")["evidence"]


def test_r9_waiver(seams):
    """NB-3: an R9-shaped contract, K-23's twelve nets complete and DUE K-23/length,
    K-23/vias. K-23/block is NOT CHECKED on every board, so from R9 the stage run waives
    K-23 too: with G-1 alone K-23 counts; with G-1,K-23 nothing else fails. (Eight nets on
    the fiber board: MISC1's went with ruling 157.) (DRC is skipped,
    and so the one failure left: the hand-drawn stars cross other copper; what is under test
    is the waiver.)"""
    due = ["K-23/length", "K-23/vias"]
    _, out, _ = seams("k23-all", complete=K23_NETS, due=due,
                      extra=("--skip-drc", "--allow-not-checked", "G-1"))
    assert out["not_passing"] == ["DRC", "K-23"], out["not_passing"]
    k23c = {c["key"]: c["status"] for c in checks(out)["K-23"]["clauses"]}
    assert k23c == {"K-23/length": "PASS", "K-23/vias": "PASS", "K-23/block": "NOT CHECKED"}
    assert gates_of(out)["CONNECTIVITY"]["status"] == "PASS"
    _, out, _ = seams("k23-all", complete=K23_NETS, due=due,
                      extra=("--skip-drc", "--allow-not-checked", "G-1,K-23"))
    assert out["not_passing"] == ["DRC"], out["not_passing"]
    assert out["not_checked_allowed"] == ["G-1", "K-23"]


# ---- the judge's fill (task R4, fix round 1, the controller's ruling) --------------------
# The committed board as routed (not BOARD, which has no pours), refilled by the judge's
# model and compared with the fill the driver stored in it: {zone: [island areas, mm2]}.
MODEL_FILL = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import judge_layout as jl
def areas(m):
    out = {}
    for i in m.islands:
        out.setdefault(f"{i.net} {i.layer}", []).append(round(i.area, 3))
    return {k: sorted(v) for k, v in out.items()}
stored = areas(jl.Model(jl.Path(sys.argv[2]), fill=False))
refilled = areas(jl.Model(jl.Path(sys.argv[2])))
print(json.dumps({"stored": stored, "refilled": refilled}))
'''


def test_judge_refills_as_the_driver_fills():
    """The judge's model refills a board with the driver's ordered fill
    (zone_fill.fill_zones), so on the committed board it reproduces the fill the driver
    stored, zone for zone. With one ZONE_FILLER.Fill over every zone, as before fix round
    1, it did not: DGND read 24886.4 mm2 against the stored 24883.4, and INTAN_GND and
    -12V differed too."""
    p = subprocess.run([str(KICAD_PY), "-c", MODEL_FILL, str(JUDGE.parent), str(COMMITTED)],
                       capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, p.stderr[-3000:]
    got = json.loads(p.stdout.strip().splitlines()[-1])
    assert got["stored"] and got["refilled"] == got["stored"], got


def test_judge_plane_readings_repeat(tmp_path):
    """Ten judgements of the committed board give the same plane readings: every pour's
    islands, area and narrowest neck (NECK), and S-7's clauses. DRC is skipped
    (--skip-drc), so the exit code is not 0; the readings are what is compared."""
    runs = []
    for k in range(10):
        _, out, _ = run_judge(COMMITTED, "--skip-drc", json_out=tmp_path / f"r{k}.json")
        s7 = [c for c in out["checks"] if c["id"] == "S-7"][0]
        runs.append(json.dumps({"pours": out["metrics"]["pours"],
                                "S-7": [(cl["key"], cl["status"], cl["evidence"])
                                        for cl in s7["clauses"]]}, sort_keys=True))
    assert len(set(runs)) == 1, [r[:300] for r in set(runs)]
    assert json.loads(runs[0])["pours"], runs[0][:300]


# ---- rev B fiber (task 10 of 2026-12-13-breakout-rev-b-three-sided.md) -----------------------
def test_s8_list_cut_and_k35_exception_withdrawn():
    """Ruling 181 (h), as fix round 1 amends it, and ruling 185. S-8: ten of ruling 131's
    thirteen contacts stay listed, the MDR68 pin field's webs, which are the connector's and the
    pour's and measure on the fiber board as on rev B; J45.9, .13 and .15, which stood behind
    rev B's stage 4 vias, waited for task 14, and task 11's stage 4 lists J45.9 and .15 with the
    rest its vias cut (ruling 185); J45.13 needs no floor of its own. K-35: ruling 138's
    exception (U65 pin 9 at 5.5 mm) was measured on rev B's routed copper and is withdrawn, so
    every optocoupler supply pin is held to 5.0 mm, U65 pin 9 included."""
    j = _judge_module()
    assert len(j.S8_LISTED) == 15 and {"J45.9", "J45.15"} <= {e[0] for e in j.S8_LISTED}
    assert "J45.13" not in {e[0] for e in j.S8_LISTED}
    assert j.K35_EXCEPTIONS == {}
    assert j.k35_limit("U65", "9") == j.k35_limit("U65", "12") == j.K35_MM == 5.0
    assert "fifteen: ten of them as ruling 181 (h) kept" in j.READINGS["S-8"]
    assert "ruling 185" in j.READINGS["S-8"]
    assert "withdrawn on the fiber board" in j.READINGS["K-35"]


# Every net the fiber board added (tasks 2 to 5e, against the contract of 4a51540, the plan's
# base), by the class constraints.md §4 and ruling 181 (a) give it. Written out, not derived,
# so a change to net_class_of() that moves one is seen here.
_FIBER_NEW = {
    "INLET": "P5_FIB_FUSED",
    "RAIL_BRANCH": "+1V1_FIB +3V3_FIB +5V_FIB",
    "FIBER_TX": "RWD_TX_VOUT U100_A U100_K U101_A U101_K U109_VCC U111_VCC U113_A U113_K "
                "U85_A U85_K",
    # N-7: the A_ nets (the DAC outputs, *_DAC/*_DACO, and the camera copies, *_CAM), and the
    # sheet's analog nets that carry no A_ prefix
    "ANALOG": "AADC_L_AMP AADC_L_F AADC_L_N AADC_L_P AADC_R_AMP AADC_R_F AADC_R_N AADC_R_P "
              "AADC_SPARE4_FB AADC_VINL AADC_VINR AADC_VREF ACC_CLAMP_FB ACC_CLAMP_LVL "
              "ACC_CLAMP_OUT ACC_CLAMP_VN A_ACC_CAM A_ACC_CAM_BUF A_ACC_DAC A_ACC_DACO A_ACC_RCF "
              "A_ACC_RCF_SKN A_ACC_RCF_SKP A_AMB_DAC A_AMB_DACO A_AMB_RCF A_AMB_RCF_SKN "
              "A_AMB_RCF_SKP A_BUTTON A_BUTTON_DAC A_BUTTON_DACO A_BUTTON_NI A_BUTTON_NI_BUF "
              "A_BUTTON_SKN A_BUTTON_SKP A_BUTTON_TPC A_BUTTON_TPC_BUF A_JOY_X_DAC A_JOY_X_DACO "
              "A_JOY_X_RCF A_JOY_X_RCF_SKN A_JOY_X_RCF_SKP A_JOY_Y_DAC A_JOY_Y_DACO A_JOY_Y_RCF "
              "A_JOY_Y_RCF_SKN A_JOY_Y_RCF_SKP A_LEVER A_LEVER_DAC A_LEVER_DACO A_LEVER_NI "
              "A_LEVER_NI_BUF A_LEVER_SKN A_LEVER_SKP A_LEVER_TPC A_LEVER_TPC_BUF A_MIC2 "
              "A_MIC2_CAM A_MIC2_CAM_BUF A_MIC2_DA A_MIC2_DAC A_MIC2_DACO A_MIC2_DAN A_MIC2_DAP "
              "A_MIC2_NI A_MIC2_NI_BUF A_MIC2_S1 A_MIC2_S1_SKN A_MIC2_S1_SKP A_MIC2_SKN "
              "A_MIC2_SKP A_MIC2_SPARE_FB A_MIC_CAM A_MIC_CAM_BUF A_MIC_DAC A_MIC_DACO "
              "A_MISC2_AOG A_MISC3_AOG A_PD1_DAC A_PD1_DACO A_PD1_RC1 A_PD2_DAC A_PD2_DACO "
              "A_PD2_RC1 DAC0_REFIO DAC1_REFIO DAC2_REFIO "
              "NI5D_SPARE4_FB RWD_EN_REF RWD_SNS_3V3 RWD_SNS_5V "
              # task 5k (ruling 200): the pulse and the breath, four of them once the spares' loops
              "A_BREATH A_BREATH_CAM A_BREATH_CAMF A_BREATH_DAC A_BREATH_DACO A_BREATH_NI A_BREATH_SKN "
              "A_BREATH_SKP A_PULSE A_PULSE_CAM A_PULSE_CAMF A_PULSE_DAC A_PULSE_DACO A_PULSE_NI "
              "A_PULSE_SKN A_PULSE_SKP "
              "RWD_SNS_FIB SENT_N5V SENT_REF",
    # N-8: the SPI bus to the DACs, the I2S and mode lines to the audio ADC, the barcode
    # family's new copies (K-2), the fiber lines and the MCU's own
    None: "AADC_BCLK AADC_DOUT AADC_FMT AADC_LRCK AADC_MD0 AADC_MD1 AADC_SCKI BARCODE_CAM "
          "BARCODE_CAM_BUF BARCODE_EYE_BUF BARCODE_MCU BARCODE_MCU_BUF BARCODE_MCU_IN "
          "CAM_FRAME_BEH_FIB CAM_FRAME_EYE_FIB DAC_CS0 DAC_CS1 DAC_CS2 DAC_FAULT DAC_LDAC "
          "DAC_MISO DAC_MOSI DAC_RST_N DAC_SCLK HUB_RX HUB_TX JUICER_STATUS JUICER_STATUS_PI "
          "LINK_POR LINK_Q_HB LINK_Q_HUB LINK_RC_HB LINK_RC_HUB LINK_VALID MCU_BOOTSEL "
          "MCU_HEARTBEAT MCU_QSPI_SS MCU_RUN MCU_SWCLK MCU_SWDIO MCU_VREG_AVDD MCU_VREG_LX "
          "MCU_XIN MCU_XOSC MCU_XOUT P5_FIB_G P5_G PD1_EDGE_MCU PD1_FIB PD1_LIT PD2_EDGE_MCU "
          "PD2_FIB PD2_LIT RWD_AVAIL_IN RWD_AVAIL_MCU RWD_DLVR_FIB RWD_EN_N RWD_EN_ON "
          "SPARE_ST_RX SPARE_ST_TX SPARE_VL_RX SPARE_VL_TX SPK_TX U110_VCC U112_VCC",
}
FIBER_NEW = {n: cls for cls, names in _FIBER_NEW.items() for n in names.split()}


def _gen():
    sys.path.insert(0, str(GEN.parent))
    import gen_breakout_pcb
    return gen_breakout_pcb


def test_new_nets_classed():
    """Every net the fiber board added (178, tasks 2 to 5e: the hub's DACs and ADC, the SPI
    and I2S buses, the fiber links and their spares, U115's and U32C/D's Sallen-Keys, the
    lever and button chains, DAC_CS2, the barcode tap into U78) is in the class the table
    above gives it: the *_DAC and *_CAM nets ANALOG, the SPI and I2S nets DIGITAL, the
    transmitters' drive loops FIBER_TX. Each is in the contract, and the project file the
    generator writes carries the same class for it."""
    gen = _gen()
    assert len(FIBER_NEW) == 190
    nets = set(CONTRACT["nets"])
    assert set(FIBER_NEW) <= nets, sorted(set(FIBER_NEW) - nets)
    got = {n: gen.net_class_of(n) for n in FIBER_NEW}
    assert got == FIBER_NEW, {n: (got[n], FIBER_NEW[n]) for n in FIBER_NEW if got[n] != FIBER_NEW[n]}
    # the brief's three families, by name
    assert all(got[n] == "ANALOG" for n in FIBER_NEW if n.endswith(("_DAC", "_CAM")) and
               n.startswith("A_"))
    assert got["BARCODE_CAM"] is None and got["BARCODE_CAM_BUF"] is None   # K-2's, not analog
    assert all(got[n] is None for n in FIBER_NEW if n.startswith(("DAC_", "AADC_")) and
               n.split("_", 1)[1] in ("SCLK", "MOSI", "MISO", "CS0", "CS1", "CS2", "LDAC",
                                       "BCLK", "LRCK", "DOUT", "SCKI", "FMT", "MD0", "MD1"))
    # what the board's rules carry: each net's pattern in the project file
    pro, _dru = gen.rules_for(CONTRACT)
    pats = {p["pattern"]: p["netclass"] for p in json.loads(pro)["net_settings"]["netclass_patterns"]}
    assert {n: pats.get(n) for n in FIBER_NEW} == FIBER_NEW


# constraints.md §4: I = k * dT^0.44 * A^0.725 (A in square mils), k = 0.024 inner, 10 C, 35 um
def _ipc_inner_mm(i_a: float) -> float:
    area = (i_a / (0.024 * 10.0 ** 0.44)) ** (1 / 0.725)
    return area / (35.0 / 25.4) * 0.0254


def _drive_loops(contract) -> dict:
    """Each optical transmitter's drive loop and its own current, from the contract and its
    own TOML table: {net: (amps, why)}. An HFBR-1414TZ by its drive resistor's value: 43 ohm
    [hfbr_1414tz], 39 ohm [reward_tx] (with its switched supply), 59 ohm the spare's
    [fiber_spares].st_tx; an AFBR-1624Z by its VCC's [afbr_1624z].icc_max_ma."""
    import tomllib
    t = tomllib.loads((REPO / "hardware" / "datasheet-params.toml").read_text())
    by_ohms = {"43": (t["hfbr_1414tz"]["if_max_ma"], "[hfbr_1414tz]"),
               "39": (t["reward_tx"]["if_max_ma"], "[reward_tx]"),
               "59": (t["fiber_spares"]["st_tx"]["if_max_ma"], "[fiber_spares].st_tx")}
    vals, nets = contract["component_values"], contract["nets"]
    pins = {}
    for n, nodes in nets.items():
        for r, p, *_ in nodes:
            pins.setdefault(r, {})[p] = n
    out = {}
    for u, v in vals.items():
        if v == "HFBR-1414TZ":
            anode, cathode = pins[u]["2"], pins[u]["3"]
            res = [r for r, *_ in nets[anode] if r.startswith("R")]
            assert len(res) == 1, (u, res)
            ma, why = by_ohms[vals[res[0]]]
            supply = [n for n in pins[res[0]].values() if n != anode][0]
            for n in (anode, cathode) + ((supply,) if supply != "+5V_FIB" else ()):
                out[n] = (ma / 1000, f"{u} {why}")
        elif v == "AFBR-1624Z":
            out[pins[u]["1"]] = (t["afbr_1624z"]["icc_max_ma"] / 1000, f"{u} [afbr_1624z]")
    # the rail every ST loop shares: [plus5v_fib_budget]'s fitted maximum (N-1, G-8)
    out["+5V_FIB"] = (t["plus5v_fib_budget"]["p5v_fib_max_ma"] / 1000, "[plus5v_fib_budget]")
    return out


def _class_widths(pro_text: str, dru_text: str) -> dict:
    """{net: (class width, the DRC's minimum for it)} from the rules files' text."""
    pro = json.loads(pro_text)["net_settings"]
    width = {c["name"]: c["track_width"] for c in pro["classes"]}
    cls = {p["pattern"]: p["netclass"] for p in pro["netclass_patterns"]}
    mins = {m.group(1): float(m.group(2)) for m in re.finditer(
        r"A\.NetClass == '(\w+)'\"\)\s*\(constraint track_width \(min ([\d.]+)mm", dru_text)}
    floor = float(re.search(r'"N-8 default track width".*?\(min ([\d.]+)mm', dru_text, re.S).group(1))
    return {n: (width[c], max(floor, mins.get(c, floor))) for n, c in cls.items()} | \
        {"*": (width["Default"], floor)}


def _under_width(loops: dict, widths: dict) -> list:
    out = []
    for n, (amps, why) in sorted(loops.items()):
        w, dmin = widths.get(n, widths["*"])
        need = _ipc_inner_mm(amps)
        if min(w, dmin) < need:
            out.append(f"{n} ({why}, {amps * 1000:.1f} mA): class {w} mm, DRC min {dmin} mm, "
                       f"needs {need:.3f} mm")
    return out


def test_st_drive_width():
    """Each optical transmitter's drive loop carries its own current at the rules file's
    current density (constraints.md §4's IPC-2221 fit, inner layers, the worse): the
    HFBR-1414TZs at 89.6 mA ([hfbr_1414tz]), the reward transmitter at 98.7 mA ([reward_tx],
    39 ohm) with its switched supply, the spare ST at 65.3 mA (R346, 59 ohm), the AFBR-1624Zs'
    VCC at 31 mA, and the rail they share, +5V_FIB, at 498.7 mA. The width is read from the
    project file's net class and the DRC rules the generator writes. The control: the same
    loops at a current their class cannot carry fail."""
    gen = _gen()
    pro, dru = gen.rules_for(CONTRACT)
    loops = _drive_loops(CONTRACT)
    assert {n for n in loops if n.startswith(("U", "RWD"))} == set(gen.FIBER_TX_NETS)
    widths = _class_widths(pro, dru)
    assert _under_width(loops, widths) == [], _under_width(loops, widths)
    assert widths["U85_A"][0] == gen.NET_CLASS_WIDTH_MM["FIBER_TX"] >= 0.2
    assert widths["+5V_FIB"][0] == 0.4                          # RAIL_BRANCH, N-6
    # control: four times the reward transmitter's current is more than 0.2 mm carries inner
    hot = {n: (a * 4, w) if n in ("U101_A", "U101_K") else (a, w) for n, (a, w) in loops.items()}
    bad = _under_width(hot, widths)
    assert [b.split(" ")[0] for b in bad] == ["U101_A", "U101_K"], bad


def test_n13_leaves_out_the_optical_ports():
    """N-13's 0.6 mm guards a net that reaches a panel connector against a mis-plug voltage.
    The booth's fiber ports pass light, not a conductor (ruling 181 (b)): a net that reaches
    only them is not N-13's, and a net that also reaches an electrical connector still is. The
    control: HUB_TX given a pin on J59 is back in the list."""
    gen = _gen()
    nets, pin_nets = {}, {}
    for n, nodes in CONTRACT["nets"].items():
        for r, p, *_ in nodes:
            nets.setdefault(n, []).append((r, p))
            pin_nets.setdefault(r, {})[p] = n
    every, _direct = gen.panel_side_nets(pin_nets, nets)
    assert gen.OPTICAL_PORTS == {r for r, (side, *_x) in gen.chk.PANEL.items() if side == "booth"}
    optical_only = [n for n in nets if any(r in gen.OPTICAL_PORTS for r, _ in nets[n])
                    and not any(r in gen.PANEL_REFS - gen.OPTICAL_PORTS for r, _ in nets[n])
                    and n not in gen.chk.SEED_DOMAIN]
    assert {"HUB_TX", "PD1_FIB", "+5V_FIB", "U85_A"} <= set(optical_only)
    assert not set(optical_only) & set(every)
    assert {n for n in nets if n not in gen.chk.SEED_DOMAIN and not n.startswith("unconnected-")
            and any(r in gen.N13_PANEL_REFS for r, _ in nets[n])} == set(every)
    # J62 (ruling 200) and J63 (201): headers, but their wires end in panel BNCs, so their nets are in; no other part inside the box is
    assert gen.N13_PANEL_REFS - (gen.PANEL_REFS - gen.OPTICAL_PORTS) == {"J62", "J63"}
    assert {"A_PULSE_CAM", "A_BREATH_CAM", "PROBE_SYNC_IN", "PROBE_SYNC_NI"} <= set(every)
    nets2 = dict(nets, HUB_TX=nets["HUB_TX"] + [("J59", "9")])
    assert "HUB_TX" in gen.panel_side_nets(pin_nets, nets2)[0]


def _v(kind, *items):
    return {"type": kind, "items": [{"description": d} for d in items]}


def test_drc_exceptions_are_scoped():
    """The DRC gate accepts a finding only on the parts its exception names: two
    silk_edge_clearance on each slotted straddler (B-21), one on each ST port and two on each
    Versatile Link (X-8), and the interlocked pairs' courtyard, outline and pad overlaps
    (ruling 169 (c), F-1). The same finding on other parts counts. The converters on the
    split, which have no slot, are owed none."""
    j = _judge_module()
    ex = j.DRC_EXCEPTIONS
    assert j.ACCEPTED_DRC == {"silk_edge_clearance": 2 * 11 + 11 + 2 * 4, "courtyards_overlap": 2,
                              "silk_overlap": 8, "silk_over_copper": 2}
    assert not any(k[1] in (("U80",), ("U81",), ("U82",), ("U116",)) for k in ex)
    good = [_v("courtyards_overlap", "Footprint U110", "Footprint U109"),
            _v("silk_over_copper", "Segment of U109 on F.Silkscreen", "PTH pad 4 [DGND] of U110"),
            _v("silk_edge_clearance", "Rectangle on Edge.Cuts", "Rectangle of U94 on F.Silkscreen"),
            _v("silk_edge_clearance", "Polygon on Edge.Cuts", "Segment of U63 on F.Silkscreen")]
    got, other = j.drc_classify(good)
    assert other == {} and got == {("courtyards_overlap", ("U109", "U110")): 1,
                                   ("silk_over_copper", ("U109", "U110")): 1,
                                   ("silk_edge_clearance", ("U94",)): 1,
                                   ("silk_edge_clearance", ("U63",)): 1}
    # controls: a VL overlap across two pairs, a converter's silk on the edge, a clearance
    bad = [_v("silk_overlap", "Segment of U110 on F.Silkscreen", "Segment of U111 on F.Silkscreen"),
           _v("silk_edge_clearance", "Rectangle on Edge.Cuts", "Segment of U80 on F.Silkscreen"),
           _v("clearance", "Pad 1 [HUB_TX] of U78 on F.Cu", "Pad 2 [HUB_RX] of U78 on F.Cu")]
    got, other = j.drc_classify(bad)
    assert got == {} and sorted(other) == ["clearance", "silk_edge_clearance", "silk_overlap"]


# Fix round 1: what the DRC gate's own controls do on the placed board. A track across the
# Intan barrier, x = 232 at y = 60 (B-6: nothing crosses a barrier line but its straddlers),
# against the same track stopping in DGND 2.75 mm short of the line; and the pair U109/U110
# with U110 gone, so each of the pair's exceptions finds fewer than it accepts
X232_BASE = "track('RWD_BTN', 'In3.Cu', [(220, 60), (229.25, 60)])"
X232_CROSS = "track('RWD_BTN', 'In3.Cu', [(220, 60), (240, 60)])"
NO_U110 = "b.Remove(b.FindFootprintByReference('U110'))"


def test_drc_gate_catches_a_barrier_crossing_and_a_changed_count(tmp_path):
    """B-6 on the Intan barrier, x = 232 at y < 70, where G-10 does not look (its split runs
    y 70 to 240): the keep-out band and slot rule areas (B-7, B-8) make a crossing track a
    DRC items_not_allowed, which no exception names, so the DRC gate FAILs; the same track
    stopping in DGND is not one. And an exception's count is exact: the interlocked pair
    U109/U110 with U110 removed finds 0 of each of its four accepted findings, and FAILs."""
    boards = make_boards(tmp_path, [X232_BASE, X232_CROSS, NO_U110])
    got = {}
    for code in (X232_BASE, X232_CROSS, NO_U110):
        _, js, _ = run_judge(boards[code], json_out=tmp_path / f"{key(code)}.json")
        g = gates_of(js)["DRC"]
        got[code] = " | ".join(g["evidence"])
        assert g["status"] == "FAIL", g          # unconnected_items: an unrouted board
    assert "items_not_allowed" not in got[X232_BASE], got[X232_BASE]
    assert ("items_not_allowed: 1 on parts no exception names, accepted 0: Track [RWD_BTN] "
            "on In3.Cu, length 20.0000 mm") in got[X232_CROSS], got[X232_CROSS]
    for t, n in (("courtyards_overlap", 1), ("silk_over_copper", 1), ("silk_overlap", 4),
                 ("silk_edge_clearance on U110", 2)):
        line = f"{t} on U109/U110: 0, accepted {n}" if " on " not in t else f"{t}: 0, accepted {n}"
        assert line in got[NO_U110], (line, got[NO_U110])
    assert "U109/U110" not in got[X232_BASE]


def test_g1_names_the_shared_parts():
    """G-1 as ruling 158 amends it: J59's isolated shells, and the converters that straddle
    the split pin by pin, have pads on AGND and DGND and are no tie. They are named, from the
    placement check's STRADDLERS, not found on the board; the control is CASES["G-1/pads"],
    another part with a pad moved onto the other ground, which FAILs naming it."""
    j = _judge_module()
    assert j.G1_SHARED == {"J59", "U80", "U81", "U82", "U116"}
    for u in j.G1_SHARED:
        grounds = {n for n in ("AGND", "DGND") if any(r == u for r, *_ in CONTRACT["nets"][n])}
        assert grounds == {"AGND", "DGND"}, (u, grounds)
