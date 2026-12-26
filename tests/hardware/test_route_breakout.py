"""hardware/gen/route_breakout.py, the breakout's routing driver (task R1b, 2026-11-24).

The routed board is a build product. `gen_breakout_pcb.py --out build/route/placed` places
the board into the build directory, and the driver replays every committed route file
(`hardware/breakout/routes/stage-NN.json`) onto it, then writes
`hardware/breakout/breakout.kicad_pcb`. These tests hold the driver to the plan's Review
Focus items 1, 4 and 5: a route file recorded against another placement is refused, copper
on the committed board that no route file holds is refused, and two builds are
byte-identical.

Every test runs the driver as a person would, in a subprocess, on a copy of the hardware
tree (hardware/gen, hardware/lib and the breakout's sources) in a temporary directory, so
the committed board is never written. The driver needs KiCad 10's bundled Python (pcbnew)
and kicad-cli, so these tests are skipped where KiCad is not installed, which includes CI.
The one test that searches (`route N`) also needs numpy.
"""
from __future__ import annotations

import ast
import atexit
import collections
import copy
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).parents[2]
KICAD_PY = Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/"
                "Versions/Current/bin/python3")

pytestmark = pytest.mark.skipif(
    not KICAD_PY.exists() or shutil.which("kicad-cli") is None,
    reason="needs KiCad 10's bundled Python and kicad-cli")

# What the tree copy needs: the generator and the driver, the local footprints, and the
# breakout's sources (the netlist, the contract, the committed board and rule files).
BREAKOUT_FILES = ("breakout.kicad_pcb", "breakout.kicad_pro", "breakout.kicad_dru",
                  "breakout.net", "netlist-contract.json", "relock-listed.json", "fp-lib-table", "sym-lib-table")

# A two-pad net in open space on F.Cu (R195 pad 2 at (118.0, 87.325), D43 pad 2 at
# (120.875, 88.5)), for the hand-written route files.
NET = "BARCODE_HB_LED"
TRACK = {"net": NET, "layer": "F.Cu", "width": 0.25,
         "pts": [[118.0, 87.325], [118.0, 88.5], [120.875, 88.5]]}


def make_tree(dst: Path, stages: bool = True) -> Path:
    """A copy of the tree the driver needs. With `stages` False, the committed route files
    (routes/stage-NN.json) are left out, so a test drives the driver on the bare placement
    (from task R3 on, a committed stage would otherwise be built over, or refuse `route 1`
    as a stage before it)."""
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(REPO / "hardware" / "gen", dst / "hardware" / "gen", ignore=ignore)
    shutil.copytree(REPO / "hardware" / "lib", dst / "hardware" / "lib", ignore=ignore)
    # J19's depth from the board edge is read from [wurth_618037231421] (ruling 156, R38)
    shutil.copy2(REPO / "hardware" / "datasheet-params.toml", dst / "hardware" / "datasheet-params.toml")
    (dst / "hardware" / "breakout").mkdir(parents=True)
    for f in BREAKOUT_FILES:
        shutil.copy2(REPO / "hardware" / "breakout" / f, dst / "hardware" / "breakout" / f)
    # the lab's mark, which the generator puts on the back silkscreen (fab, 2026-12-06)
    shutil.copytree(REPO / "hardware" / "breakout" / "art", dst / "hardware" / "breakout" / "art")
    if (REPO / "hardware" / "breakout" / "routes").exists():
        shutil.copytree(REPO / "hardware" / "breakout" / "routes",
                        dst / "hardware" / "breakout" / "routes",
                        ignore=None if stages else shutil.ignore_patterns("stage-*.json"))
    return dst


def drive(tree: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(tree / "hardware" / "gen" / "route_breakout.py"),
                           *args], cwd=tree, capture_output=True, text=True, timeout=1800)


def kicad(code: str, *args: str) -> str:
    """Run `code` in KiCad's Python with `args` as sys.argv[1:]; its stdout."""
    p = subprocess.run([str(KICAD_PY), "-c", code, *args], capture_output=True, text=True,
                       timeout=600)
    assert p.returncode == 0, p.stderr[-3000:]
    return p.stdout


BOARD_PCB = Path("hardware/breakout/breakout.kicad_pcb")
# the stage contract the driver writes for the judge (task R2, fix round 1)
CONTRACT = ("complete.nets", "touched.nets", "due.txt")
PLACED_PCB = Path("build/route/placed/breakout.kicad_pcb")

FOOTPRINTS = r'''
import json, sys, pcbnew
mm = pcbnew.ToMM
out = []
b = pcbnew.LoadBoard(sys.argv[1])
for fp in b.GetFootprints():
    pads = sorted((p.GetNumber(), p.GetNetname(), round(mm(p.GetPosition().x), 4),
                   round(mm(p.GetPosition().y), 4)) for p in fp.Pads())
    out.append([fp.GetReference(), fp.GetFPIDAsString(), round(mm(fp.GetPosition().x), 4),
                round(mm(fp.GetPosition().y), 4), round(fp.GetOrientationDegrees(), 4),
                b.GetLayerName(fp.GetLayer()), pads])
copper = [t.GetClass() for t in b.GetTracks()] + [z.GetZoneName() for z in b.Zones()
                                                  if not z.GetIsRuleArea()]
print(json.dumps({"footprints": sorted(out), "copper": copper}))
'''

TRACKS = r'''
import json, sys, pcbnew
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
out = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_TRACK":
        out.append({"net": t.GetNetname(), "layer": b.GetLayerName(t.GetLayer()),
                    "width": round(mm(t.GetWidth()), 4),
                    "pts": [[round(mm(t.GetStart().x), 4), round(mm(t.GetStart().y), 4)],
                            [round(mm(t.GetEnd().x), 4), round(mm(t.GetEnd().y), 4)]]})
print(json.dumps(out))
'''

VIAS = r'''
import json, sys, pcbnew
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
print(json.dumps([[round(mm(t.GetPosition().x), 4), round(mm(t.GetPosition().y), 4)]
                  for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]))
'''

# KiCad's unrouted-connection count of a board as it stands (no zones on a placed board), the
# figure the driver prints for the whole board
UNCONNECTED = r'''
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
b.BuildConnectivity()
print(b.GetConnectivity().GetUnconnectedCount(False))
'''


def placed_unconnected(tree: Path) -> int:
    """The connections the tree's placed board needs, read from it by KiCad."""
    return int(kicad(UNCONNECTED, str(tree / PLACED_PCB)))


def placed_refs() -> set[str]:
    """Every footprint the placed board should hold: the contract's parts and the
    mechanical ones the generator adds (check_breakout_placement.MECHANICAL)."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import check_breakout_placement as chk
    c = json.loads((REPO / "hardware" / "breakout" / "netlist-contract.json").read_text())
    return set(c["component_values"]) | set(chk.MECHANICAL)


ADD_TRACK = r'''
import sys, pcbnew
F = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
t = pcbnew.PCB_TRACK(b)
t.SetStart(pcbnew.VECTOR2I(F(118.0), F(87.325))); t.SetEnd(pcbnew.VECTOR2I(F(118.0), F(88.5)))
t.SetWidth(F(0.25)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet("BARCODE_HB_LED"))
b.Add(t)
b.Save(sys.argv[1])
'''


# ---- the placed board a tree's route files were routed on ---------------------------------
# The stage tests measure the committed copper against the placed board (its pads, its
# obstacles, the planes as filled on it). That board is a build product in the git-ignored
# build/route/, which only the driver writes and nothing holds to the tree, so it is not read
# from there (final review, Important 1): placement(root) runs `root`'s own generator into a
# directory of its own, extracts the obstacles from what it wrote, and refuses the pair unless
# every committed route file of `root` was routed on that very placement (placement_sha256).
# Once per tree per session. Needs what the driver needs: the exported breakout.net.
_PLACEMENTS: dict = {}


def placement(root: Path = REPO) -> SimpleNamespace:
    """`root`'s placed board, checked: .board (the .kicad_pcb), .dir (it, the generator's
    .kicad_pro and .kicad_dru: Rules.load(.dir)), .sha256, and .obstacles (board_io.extract's
    JSON of it, as the driver's `route N` extracts it)."""
    key = Path(root).resolve()
    if key in _PLACEMENTS:
        return _PLACEMENTS[key]
    work = Path(tempfile.mkdtemp(prefix="wl-placed-"))
    atexit.register(shutil.rmtree, work, True)
    out = work / "placed"
    p = subprocess.run([sys.executable, str(key / "hardware" / "gen" / "gen_breakout_pcb.py"),
                        "--out", str(out)], cwd=key, capture_output=True, text=True,
                       timeout=600)
    assert p.returncode == 0, (p.stdout + p.stderr)[-3000:]
    board = out / "breakout.kicad_pcb"
    sha = hashlib.sha256(board.read_bytes()).hexdigest()
    stale = []
    for f in sorted((key / "hardware" / "breakout" / "routes").glob("stage-*.json")):
        routed_on = json.loads(f.read_text())["placement_sha256"]
        if routed_on != sha:
            stale.append(f"{f.name} ({routed_on[:12]})")
    assert not stale, (f"the tree's generator places {sha[:12]}, and these route files were "
                       f"routed on another placement: {stale}")
    obs_path = work / "obstacles.json"
    q = subprocess.run([str(KICAD_PY), "-m", "hardware.gen.route.board_io", "extract",
                        str(board), str(obs_path)], cwd=key, capture_output=True, text=True,
                       timeout=600, env={**os.environ, "PYTHONPATH": str(key)})
    assert q.returncode == 0, q.stderr[-3000:]
    obs = json.loads(obs_path.read_text())
    assert obs["placement_sha256"] == sha, "the obstacles are not the placed board's"
    _PLACEMENTS[key] = SimpleNamespace(board=board, dir=out, sha256=sha, obstacles=obs)
    return _PLACEMENTS[key]


def placed_ctx(root: Path = REPO) -> SimpleNamespace:
    """A stage's ctx as far as s11.placed_board() reads it, for `root`'s placement."""
    pl = placement(root)
    return SimpleNamespace(placed=pl.board, obstacles=pl.obstacles)


def check_routed_on_placement(root: Path, n: int) -> None:
    """Task 11: stage n's route file was routed on the placement `root`'s generator builds
    now (the frozen four-sided board), not on an earlier one (placement() refuses a tree with
    any stale route file; this names the stage)."""
    got = json.loads((root / "hardware" / "breakout" / "routes" / f"stage-{n:02d}.json")
                     .read_text())["placement_sha256"]
    want = placement(root).sha256
    assert got == want, f"stage-{n:02d}.json was routed on placement {got[:12]}, not {want[:12]}"


def inside_polygon(poly, x: float, y: float) -> bool:
    """Whether (x, y) is inside the polygon `poly` ([[x, y], ...]), by the even-odd rule."""
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def connectivity(out: str) -> tuple[int, int]:
    m = re.search(r"connectivity: complete nets (\d+) unconnected .*; whole board (\d+) "
                  r"unconnected", out)
    assert m, out
    return int(m.group(1)), int(m.group(2))


def hashes(tree: Path) -> tuple[str, str]:
    """(placement_sha256, rules_sha256) of the tree's last build, as a route file needs."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.rules import Rules
    placed = tree / PLACED_PCB
    return (hashlib.sha256(placed.read_bytes()).hexdigest(),
            Rules.load(placed.parent).sha256)


def pad_centre(tree: Path, ref: str, num: str) -> tuple[float, float]:
    """Pad `ref`.`num`'s centre on the tree's placed board (rev B, task 9: the probes read
    the pads they aim at rather than carry rev A's coordinates)."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import check_breakout_placement as chk
    b = chk.read_board((tree / PLACED_PCB).read_text())
    p = [p for fp in b["footprints"] for p in fp.pads if p.ref == ref and p.num == num][0]
    return (round(p.x, 4), round(p.y, 4))


def write_stage(tree: Path, n: int, complete=None, due=(), **copper) -> Path:
    place, rules = hashes(tree)
    d = {"stage": n, "name": "test", "placement_sha256": place, "rules_sha256": rules,
         "nets": sorted({c["net"] for k in ("tracks", "vias", "zones")
                         for c in copper.get(k, [])}),
         "tracks": copper.get("tracks", []), "vias": copper.get("vias", []),
         "zones": copper.get("zones", []), "fixed": [], "due": list(due)}
    if complete is not None:
        d["complete"] = list(complete)
    p = tree / "hardware" / "breakout" / "routes" / f"stage-{n:02d}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    return p


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """A tree copy with no route files, built once: (tree, the driver's result)."""
    tree = make_tree(tmp_path_factory.mktemp("route") / "wt", stages=False)
    p = drive(tree, "build", "--through", "0")
    return tree, p


@pytest.fixture(scope="module")
def full(tmp_path_factory):
    """A tree copy with the committed route files, built in full: (tree, the result)."""
    tree = make_tree(tmp_path_factory.mktemp("full") / "wt")
    p = drive(tree, "build")
    return tree, p


@pytest.fixture
def tree(base, tmp_path):
    """A fresh copy of the base tree, its build directory included."""
    src, _ = base
    dst = tmp_path / "wt"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


def test_build_with_no_stages_is_placement(base):
    tree, p = base
    assert p.returncode == 0, p.stdout + p.stderr
    need = placed_unconnected(tree)
    assert need > 0 and connectivity(p.stdout) == (0, need)
    built = json.loads(kicad(FOOTPRINTS, str(tree / BOARD_PCB)))
    placed = json.loads(kicad(FOOTPRINTS, str(tree / PLACED_PCB)))
    refs = [f[0] for f in built["footprints"]]
    assert len(refs) == len(set(refs)) and set(refs) == placed_refs()
    assert built["footprints"] == placed["footprints"]
    assert built["copper"] == [] and placed["copper"] == []
    routes = tree / "hardware" / "breakout" / "routes"
    for f in CONTRACT:
        assert (routes / f).read_text() == ""
    assert not (routes / "routed.nets").exists()


def test_committed_board_is_the_build(full):
    """The committed board is what the driver builds from the committed sources and route
    files: a generator or route-file change that was not rebuilt shows here."""
    tree, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    assert (tree / BOARD_PCB).read_bytes() == (REPO / BOARD_PCB).read_bytes()
    for f in CONTRACT + ("built.json",):
        committed = REPO / "hardware" / "breakout" / "routes" / f
        assert committed.read_text() == (tree / "hardware/breakout/routes" / f).read_text()
    assert not (REPO / "hardware" / "breakout" / "routes" / "routed.nets").exists()


def test_rebuild_is_byte_identical(tree):
    # a track, a via and a filled zone, so that the zone fill's order is under test too
    write_stage(tree, 1, tracks=[TRACK],
                vias=[{"net": NET, "at": [120.875, 90.5], "size": 0.6, "drill": 0.3}],
                zones=[{"net": "DGND", "layer": "In1.Cu", "name": "test_DGND",
                        "outline": [[100.0, 20.0], [140.0, 20.0], [140.0, 40.0], [100.0, 40.0]],
                        "priority": 0, "connect": "thermal", "min_width": 0.25}])
    p1 = drive(tree, "build")
    assert p1.returncode == 0, p1.stdout + p1.stderr
    first = (tree / BOARD_PCB).read_bytes()
    assert b"test_DGND" in first and b"(filled_polygon" in first
    p2 = drive(tree, "build")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert (tree / BOARD_PCB).read_bytes() == first


def test_replay_refuses_stale_placement(tree):
    stage = write_stage(tree, 1, tracks=[TRACK])
    gen = tree / "hardware" / "gen" / "gen_breakout_pcb.py"
    text = gen.read_text()
    m = re.search(r'^ANCHORS\["J56"\] = \(([\d.]+), ([\d.]+), (\d+)\)', text, re.M)
    assert m, "J56's anchor is not a literal in the generator"
    x, y, rot = m.groups()
    gen.write_text(text.replace(m.group(0), f'ANCHORS["J56"] = ({x}, {float(y) + 0.05}, {rot})'))
    before = (tree / BOARD_PCB).read_bytes()
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert stage.name in p.stdout + p.stderr
    assert "placement" in (p.stdout + p.stderr).lower()
    assert (tree / BOARD_PCB).read_bytes() == before


def test_replay_refuses_stale_rules(tree):
    """A board-level rule in the .kicad_pro (copper to edge) is a rule the engine reads, so
    a route file recorded under the old value is refused (Review Focus 2; fix round 1, C-1).
    The generator merges the committed .kicad_pro, so the edit reaches the build."""
    stage = write_stage(tree, 1, tracks=[TRACK])
    pro = tree / "hardware" / "breakout" / "breakout.kicad_pro"
    d = json.loads(pro.read_text())
    d["board"]["design_settings"]["rules"]["min_copper_edge_clearance"] = 0.6
    pro.write_text(json.dumps(d, indent=2) + "\n")
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert stage.name in p.stdout and "stale rules" in p.stdout


def test_a_comment_in_the_rules_is_not_stale(tree):
    """A comment in breakout.kicad_dru changes no rule: the route file still replays."""
    write_stage(tree, 1, tracks=[TRACK])
    gen = tree / "hardware" / "gen" / "gen_breakout_pcb.py"
    line = '"# N-8: 0.2 mm is the floor for every net.",'
    text = gen.read_text()
    assert line in text
    gen.write_text(text.replace(line, '"# N-8: 0.2 mm is the floor for every net (sic).",'))
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "(sic)" in (tree / "hardware" / "breakout" / "breakout.kicad_dru").read_text()


def test_refuses_unreplayed_copper(tree):
    kicad(ADD_TRACK, str(tree / BOARD_PCB))
    before = (tree / BOARD_PCB).read_bytes()
    nets = (tree / "hardware" / "breakout" / "routes" / "complete.nets").read_bytes()
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "REFUSED: hand edits" in p.stdout and "tracks (0 -> 1)" in p.stdout
    assert (tree / BOARD_PCB).read_bytes() == before
    assert (tree / "hardware" / "breakout" / "routes" / "complete.nets").read_bytes() == nets


EDITS = {
    # a filled rectangle drawn on B.Cu (fix round 1, I-2: was discarded unseen)
    "rectangle": r'''
s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_RECT)
s.SetStart(pcbnew.VECTOR2I(F(200), F(100))); s.SetEnd(pcbnew.VECTOR2I(F(205), F(104)))
s.SetFilled(True); s.SetLayer(pcbnew.B_Cu); s.SetWidth(F(0.2)); b.Add(s)
''',
    # copper text on F.Cu
    "text": r'''
t = pcbnew.PCB_TEXT(b); t.SetText("HAND"); t.SetPosition(pcbnew.VECTOR2I(F(200), F(100)))
t.SetLayer(pcbnew.F_Cu); b.Add(t)
''',
    # an arc track (the driver cannot replay one; was a traceback, M-8)
    "arc": r'''
a = pcbnew.PCB_ARC(b); a.SetStart(pcbnew.VECTOR2I(F(200), F(100)))
a.SetMid(pcbnew.VECTOR2I(F(201), F(101))); a.SetEnd(pcbnew.VECTOR2I(F(202), F(100)))
a.SetWidth(F(0.25)); a.SetLayer(pcbnew.F_Cu); a.SetNet(b.FindNet("DGND")); b.Add(a)
''',
    # a footprint moved by hand (fix round 1, M-1)
    "moved": r'''
fp = b.FindFootprintByReference("R195")
fp.SetPosition(pcbnew.VECTOR2I(fp.GetPosition().x + F(0.5), fp.GetPosition().y))
''',
}
WANT = {"rectangle": ("copper drawings (0 -> 1)", "a gr_rect on B.Cu"),
        "text": ("copper drawings (0 -> 1)", "a gr_text on F.Cu"),
        "arc": ("tracks (0 -> 1)", "an arc track"),
        "moved": ("footprints ({n} -> {n})", "")}     # n: the board's own count


@pytest.mark.parametrize("edit", sorted(EDITS))
def test_refuses_every_hand_edit(tree, edit):
    code = ("import sys, pcbnew\nF = pcbnew.FromMM\nb = pcbnew.LoadBoard(sys.argv[1])\n"
            + EDITS[edit] + "\nb.Save(sys.argv[1])\n")
    n = len(json.loads(kicad(FOOTPRINTS, str(tree / BOARD_PCB)))["footprints"])
    kicad(code, str(tree / BOARD_PCB))
    before = (tree / BOARD_PCB).read_bytes()
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "REFUSED: hand edits" in p.stdout and "Traceback" not in p.stdout + p.stderr
    for w in WANT[edit]:
        assert w.format(n=n) in p.stdout, p.stdout
    assert (tree / BOARD_PCB).read_bytes() == before


def test_route_file_roundtrip(tree):
    """A route file's track is replayed exactly, and completes its net. The track joins
    NET's two pads where the placed board has them (rev B moved D43; TRACK, rev A's L from
    R195 to D43, now ends in open board). Its L crosses other nets' copper: nothing here
    runs DRC, and KiCad's connectivity is per net."""
    a, b = pad_centre(tree, "R195", "2"), pad_centre(tree, "D43", "2")
    track = dict(TRACK, pts=[list(a), [a[0], b[1]], list(b)])
    write_stage(tree, 1, tracks=[track])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    got = json.loads(kicad(TRACKS, str(tree / BOARD_PCB)))
    want = [{"net": NET, "layer": "F.Cu", "width": 0.25, "pts": [a, b]}
            for a, b in zip(track["pts"], track["pts"][1:])]
    assert sorted(got, key=json.dumps) == sorted(want, key=json.dumps)
    routes = tree / "hardware/breakout/routes"
    assert (routes / "complete.nets").read_text() == NET + "\n"   # a track completes it
    assert (routes / "touched.nets").read_text() == NET + "\n"
    assert (routes / "due.txt").read_text() == ""
    routed, _board = connectivity(p.stdout)
    assert routed == 0


PROBE_STAGE = '''"""A one-net stage for test_route_breakout.py: route BARCODE_HB_LED on F.Cu."""
STAGE = 1
NAME = "probe"


def nets(board_nets):
    return [n for n in board_nets if n == "BARCODE_HB_LED"]


def zones():
    return ZONES


def layers(net):
    return LAYERS


def order(nets):
    return sorted(nets)


def fixed():
    return FIXED


ZONES = []
LAYERS = ("F.Cu",)
FIXED = []
'''
FIXED_VIA = {"via": {"net": NET, "at": [116.5, 90.0], "size": 0.6, "drill": 0.3}}
FIXED_TRACK = {"track": {"net": NET, "layer": "F.Cu", "width": 0.25,
                         "pts": [[118.0, 87.325], [118.0, 88.5]]}}


def probe(tree: Path, **kw) -> Path:
    """Write the probe stage module, with ZONES, LAYERS or FIXED replaced."""
    text = PROBE_STAGE
    for k, v in kw.items():
        old = {"zones": "ZONES = []", "layers": 'LAYERS = ("F.Cu",)', "fixed": "FIXED = []"}[k]
        text = text.replace(old, f"{k.upper()} = {v!r}")
    stages = tree / "hardware" / "gen" / "route" / "stages"
    stages.mkdir(exist_ok=True)
    f = stages / "s01_probe.py"
    f.write_text(text)
    return f


STAGE_01 = Path("hardware/breakout/routes/stage-01.json")


def test_reroute_with_changed_copper(tree):
    """Route, change the plan, route again: the normal loop (fix round 1, C-2). Then the
    board builds, through 0 and in full."""
    pytest.importorskip("numpy")
    probe(tree)
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    probe(tree, zones=[{"net": "DGND", "layer": "In1.Cu", "name": "probe_DGND",
                        "outline": [[100.0, 20.0], [140.0, 20.0], [140.0, 40.0],
                                    [100.0, 40.0]],
                        "priority": 0, "connect": "thermal", "min_width": 0.25}])
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads((tree / STAGE_01).read_text())["zones"][0]["name"] == "probe_DGND"
    assert b"probe_DGND" in (tree / BOARD_PCB).read_bytes()
    for args in (("build",), ("build", "--through", "0"), ("build",)):
        p = drive(tree, *args)
        assert p.returncode == 0, p.stdout + p.stderr


def test_failed_route_leaves_the_tree_buildable(tree):
    """A stage that cannot route (its pads are on F.Cu, it may use In1.Cu only) writes
    nothing, and the tree still builds."""
    pytest.importorskip("numpy")
    probe(tree, layers=("In1.Cu",))
    before = (tree / BOARD_PCB).read_bytes()
    p = drive(tree, "route", "1")
    assert p.returncode == 1 and "not routed" in p.stdout, p.stdout + p.stderr
    assert not (tree / STAGE_01).exists()
    assert (tree / BOARD_PCB).read_bytes() == before
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (tree / BOARD_PCB).read_bytes() == before


def test_fixed_via_is_replayed_and_edits_go_through_the_module(tree):
    """A fixed() via reaches the route file and the board. A route file's `fixed` edited by
    hand is refused, pointing at the module; editing fixed() and routing carries the edit
    (fix round 1, I-3)."""
    pytest.importorskip("numpy")
    probe(tree, fixed=[FIXED_VIA])
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads((tree / STAGE_01).read_text())["fixed"] == [FIXED_VIA]
    assert len(json.loads(kicad(VIAS, str(tree / BOARD_PCB)))) == 1
    # a hand edit to the route file is refused
    d = json.loads((tree / STAGE_01).read_text())
    moved = {"via": dict(FIXED_VIA["via"], at=[116.5, 91.0])}
    d["fixed"] = [moved]
    (tree / STAGE_01).write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "stage-01.json's `fixed`" in p.stdout and "module's fixed()" in p.stdout, p.stdout
    # the same edit made in the module, then routed, goes through
    probe(tree, fixed=[moved])
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads((tree / STAGE_01).read_text())["fixed"] == [moved]
    assert json.loads(kicad(VIAS, str(tree / BOARD_PCB))) == [[116.5, 91.0]]
    assert drive(tree, "build").returncode == 0


def test_a_net_with_fixed_copper_routes_onto_it(tree):
    """The default loop starts from the stage's own fixed copper of a net instead of
    refusing the net (fix round 1, I-3)."""
    pytest.importorskip("numpy")
    probe(tree, fixed=[FIXED_TRACK])
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    assert connectivity(p.stdout) == (0, placed_unconnected(tree) - 1)   # NET's one
    got = json.loads(kicad(TRACKS, str(tree / BOARD_PCB)))
    assert {"net": NET, "layer": "F.Cu", "width": 0.25,
            "pts": [[118.0, 87.325], [118.0, 88.5]]} in got


def test_route_writes_a_stage_and_builds(tree):
    pytest.importorskip("numpy")
    stages = tree / "hardware" / "gen" / "route" / "stages"
    stages.mkdir(exist_ok=True)
    (stages / "s01_probe.py").write_text(PROBE_STAGE)
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    f = tree / "hardware" / "breakout" / "routes" / "stage-01.json"
    d = json.loads(f.read_text())
    place, rules = hashes(tree)
    assert (d["stage"], d["name"], d["nets"]) == (1, "probe", [NET])
    assert (d["placement_sha256"], d["rules_sha256"]) == (place, rules)
    assert d["tracks"] and all(t["net"] == NET and t["layer"] == "F.Cu" for t in d["tracks"])
    assert connectivity(p.stdout) == (0, placed_unconnected(tree) - 1)   # NET's one
    got = json.loads(kicad(TRACKS, str(tree / BOARD_PCB)))
    assert got and {t["net"] for t in got} == {NET}
    # and the stage file replays: a plain build gives the same board
    before = (tree / BOARD_PCB).read_bytes()
    p2 = drive(tree, "build")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert (tree / BOARD_PCB).read_bytes() == before


EXTRACT = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from hardware.gen.route import board_io
from hardware.gen.route.stage import validate_obstacles
board_io.extract(Path(sys.argv[2]), Path(sys.argv[3]))
d = json.load(open(sys.argv[3]))
validate_obstacles(d)
import pcbnew
b = pcbnew.LoadBoard(sys.argv[2])
plated = sum(1 for f in b.GetFootprints() for p in f.Pads()
             if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH)
print(json.dumps({"pads": len(d["pads"]), "board_pads": plated, "holes": len(d["holes"]),
                  "cutouts": len(d["outline"]["holes"]), "design": d["design"],
                  "keepouts": sorted({k["name"] for k in d["keepouts"]}),
                  "ties": sorted(p["ref"] for p in d["pads"] if p["num"] == "~shape"),
                  "sha": d["placement_sha256"],
                  "mh": sum(1 for h in d["holes"] if not h["plated"] and h["diameter"] == 3.2)}))
'''


def test_extract_writes_the_obstacle_schema(base, tmp_path):
    tree, p = base
    assert p.returncode == 0, p.stdout + p.stderr
    placed = tree / PLACED_PCB
    d = json.loads(kicad(EXTRACT, str(REPO), str(placed), str(tmp_path / "obs.json")))
    assert d["sha"] == hashlib.sha256(placed.read_bytes()).hexdigest()
    assert d["design"] == {"min_copper_edge_clearance": 0.5, "min_hole_clearance": 0.25,
                           "min_hole_to_hole": 0.25}
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import check_breakout_placement as chk
    assert d["cutouts"] == len(chk.SLOTTED_LINES)           # a slot on each barrier line
    slots = [k for k in d["keepouts"] if k.endswith("_slot_keepout")]
    assert len(slots) == len(chk.SLOTTED_LINES), d["keepouts"]
    assert set(d["keepouts"]) - set(slots) == ({name for name, _r, _t in chk.BANDS}
                                               | {"agnd_dgnd_gap"}
                                               | {f"mh_{h}" for h in chk.MOUNTING_HOLES})
    assert d["mh"] == len(chk.MOUNTING_HOLES)               # M-16
    assert d["ties"] == ["NT1", "NT2", "NT3", "NT4"]        # the net ties' copper bars
    assert d["pads"] == d["board_pads"] > 0                 # every pad but the NPTH holes


DGND_ZONE = {"net": "DGND", "layer": "In1.Cu", "name": "test_DGND",
             "outline": [[100.0, 20.0], [140.0, 20.0], [140.0, 40.0], [100.0, 40.0]],
             "priority": 0, "connect": "thermal", "min_width": 0.25}
RWD = {"net": "RWD_BTN", "layer": "F.Cu", "width": 0.25, "pts": [[28.0, 28.0], [31.0, 28.0]]}


def contract_files(tree: Path) -> dict:
    routes = tree / "hardware" / "breakout" / "routes"
    return {f: (routes / f).read_text().split() for f in CONTRACT}


def test_the_stage_contract_for_two_stages(tree):
    """R2 fix round 1: complete.nets, touched.nets and due.txt are the union over the stages
    replayed. Stage 1 track-routes NET (complete by default) and pours DGND (a zone never
    completes a net); stage 99 declares its RWD_BTN track complete and adds two DUE entries.
    (Stage 99, a number no stage module has: a route file of a stage whose module exists,
    such as s02_planes.py from task R3, is checked against that module's contract.)"""
    write_stage(tree, 1, tracks=[TRACK], zones=[DGND_ZONE], due=["S-7"])
    write_stage(tree, 99, tracks=[RWD], complete=["RWD_BTN"], due=["G-1/overlap", "S-7"])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    assert contract_files(tree) == {"complete.nets": sorted([NET, "RWD_BTN"]),
                                    "touched.nets": sorted([NET, "DGND", "RWD_BTN"]),
                                    "due.txt": ["G-1/overlap", "S-7"]}
    assert "complete.nets (2 nets), touched.nets (3 nets) and due.txt (2 entries)" in p.stdout
    p = drive(tree, "build", "--through", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    assert contract_files(tree) == {"complete.nets": [NET], "touched.nets": sorted([NET, "DGND"]),
                                    "due.txt": ["S-7"]}
    # a stage that only pours: nothing complete (stage 98: a new file, not stage-01.json
    # rewritten, which the stamp would refuse as a hand edit)
    for f in (tree / "hardware/breakout/routes").glob("stage-*.json"):
        f.unlink()
    write_stage(tree, 98, zones=[DGND_ZONE])
    assert drive(tree, "build").returncode == 0
    assert contract_files(tree) == {"complete.nets": [], "touched.nets": ["DGND"], "due.txt": []}


def test_build_refuses_a_stage_module_that_does_not_import(tree):
    """A stage module that is there and does not import is a refusal, not a note: it would
    switch off the checks of its route file's `fixed` and contract (final review, Minor 4).
    The control: the same module importing, the same route file builds."""
    write_stage(tree, 1, tracks=[TRACK])
    f = probe(tree)
    f.write_text(f.read_text() + "\nraise ImportError('broken on purpose')\n")
    before = (tree / BOARD_PCB).read_bytes()
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "REFUSED: stage 1's module s01_probe.py does not import (ImportError: broken on " \
           "purpose)" in p.stdout, p.stdout
    assert (tree / BOARD_PCB).read_bytes() == before
    probe(tree)
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr


def test_build_refuses_a_hand_edited_route_file(tree):
    """A route file that is not the one the board was last built from (built.json's digest)
    was edited by hand: its tracks or vias, which no module holds, would be built and
    stamped (final review, Minor 5). Refused, by name, with the board untouched; the file
    restored, the build goes through. `route N` replaces stage N's file and is not refused
    for it (test_fixed_via_is_replayed_and_edits_go_through_the_module)."""
    stage = write_stage(tree, 1, tracks=[TRACK])
    assert drive(tree, "build").returncode == 0
    good = stage.read_bytes()
    stamp = json.loads((tree / "hardware/breakout/routes/built.json").read_text())
    assert stamp["route_files"]["stage-01.json"] == hashlib.sha256(good).hexdigest()
    d = json.loads(good)
    d["tracks"][0]["pts"][-1] = [120.875, 88.6]
    stage.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    before = (tree / BOARD_PCB).read_bytes()
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "REFUSED: hand-edited route file: hardware/breakout/routes/stage-01.json" in \
        p.stdout, p.stdout
    assert (tree / BOARD_PCB).read_bytes() == before
    stage.write_bytes(good)
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (tree / BOARD_PCB).read_bytes() == before


def _a_new_value(tree: Path, ref: str = "R195", was: str = "390", now: str = "392") -> None:
    """`ref`'s value changed in the tree's netlist and contract, as a schematic change does it."""
    net = tree / "hardware/breakout/breakout.net"
    text, n = re.subn(rf'(\(ref "{ref}"\)\s*\(value ")' + re.escape(was) + '"', rf'\g<1>{now}"', net.read_text())
    assert n == 1
    net.write_text(text)
    contract = tree / "hardware/breakout/netlist-contract.json"
    d = json.loads(contract.read_text())
    assert d["component_values"][ref] == was
    d["component_values"][ref] = now
    contract.write_text(json.dumps(d))


def test_relock_after_a_value_change_keeps_the_copper(tree, tmp_path):
    """Task 5i: a value is text in the placed board, so `build` refuses the route files; `relock` with the old placed board
    changes their placement hash and nothing else, and the board's value and nothing else."""
    stage = write_stage(tree, 1, tracks=[TRACK])
    assert drive(tree, "build").returncode == 0
    old = tmp_path / "old.kicad_pcb"
    shutil.copy2(tree / PLACED_PCB, old)
    file, board = stage.read_text(), (tree / BOARD_PCB).read_text()
    stamp = json.loads((tree / "hardware/breakout/routes/built.json").read_text())
    _a_new_value(tree)
    p = drive(tree, "build")
    assert p.returncode == 1 and "stale placement" in p.stdout, p.stdout + p.stderr
    p = drive(tree, "relock", str(old))
    assert p.returncode == 0, p.stdout + p.stderr
    assert (tree / BOARD_PCB).read_text() == board.replace('(property "Value" "390"', '(property "Value" "392"')
    assert stage.read_text() == file.replace(hashlib.sha256(old.read_bytes()).hexdigest(), hashes(tree)[0]) != file
    new = json.loads((tree / "hardware/breakout/routes/built.json").read_text())
    assert {k for k in new["digests"] if new["digests"][k] != stamp["digests"][k]} == {"footprints"}
    assert drive(tree, "build").returncode == 0


def test_relock_refuses_a_move_and_the_wrong_board(tree, tmp_path):
    """Its controls: an old board with a part 0.1 mm away, and one the route files were not routed on. Nothing is written."""
    stage = write_stage(tree, 1, tracks=[TRACK])
    assert drive(tree, "build").returncode == 0
    old = tmp_path / "old.kicad_pcb"
    text = (tree / PLACED_PCB).read_text()
    at = re.search(r'\n\t\(footprint .*?\n\t\t\(at ([\d.]+) ', text, re.S)
    old.write_text(text[:at.start(1)] + f"{float(at.group(1)) + 0.1:g}" + text[at.end(1):])
    before, good = (tree / BOARD_PCB).read_bytes(), stage.read_text()
    p = drive(tree, "relock", str(old))
    assert p.returncode == 1 and "were not routed on" in p.stdout, p.stdout + p.stderr
    # the same old board, and a route file and a stamp that say it was routed there
    sha = hashlib.sha256((tree / PLACED_PCB).read_bytes()).hexdigest()
    stage.write_text(good.replace(sha, hashlib.sha256(old.read_bytes()).hexdigest()))
    stamp = tree / "hardware/breakout/routes/built.json"
    stamp.write_text(stamp.read_text().replace(hashlib.sha256(good.encode()).hexdigest(),
                                               hashlib.sha256(stage.read_bytes()).hexdigest()))
    p = drive(tree, "relock", str(old))
    assert p.returncode == 1 and "in more than part values" in p.stdout, p.stdout + p.stderr
    assert (tree / BOARD_PCB).read_bytes() == before


def _drop(text: str, refs) -> str:
    """A placed board without the footprints `refs`."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    for ref in refs:
        block, = [b for b in rb._top_blocks(text) if b.startswith("(footprint") and f'(property "Reference" "{ref}"' in b]
        assert text.count(block) == 1, ref
        text = text.replace(block, "")
    return text


def _routed_before(tree: Path, stage: Path, old: Path, refs) -> None:
    """`old` as the placed board of before `refs` were added, and a route file and a stamp that say it was routed on it."""
    good, placed = stage.read_text(), (tree / PLACED_PCB).read_text()
    old.write_text(_drop(placed, refs))
    stage.write_text(good.replace(hashlib.sha256(placed.encode()).hexdigest(), hashlib.sha256(old.read_bytes()).hexdigest()))
    stamp = tree / "hardware/breakout/routes/built.json"
    stamp.write_text(stamp.read_text().replace(hashlib.sha256(good.encode()).hexdigest(),
                                               hashlib.sha256(stage.read_bytes()).hexdigest()))


def test_relock_added_keeps_the_copper(tree, tmp_path):
    """Task 5j (ruling 199): two parts that were not there when a stage was routed. Without --added `relock` refuses; with it the
    route file gets the new placement's hash and nothing else, and the copper is what it was."""
    stage = write_stage(tree, 1, tracks=[TRACK])
    assert drive(tree, "build").returncode == 0
    good, board = stage.read_text(), (tree / BOARD_PCB).read_bytes()
    old = tmp_path / "old.kicad_pcb"
    _routed_before(tree, stage, old, ["U130", "R404"])
    p = drive(tree, "relock", str(old))
    assert p.returncode == 1 and "in more than part values" in p.stdout, p.stdout + p.stderr
    p = drive(tree, "relock", str(old), "--added")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "2 part(s) added (R404, U130), 0 old pad(s)" in p.stdout and "18 pads clear of all copper" in p.stdout, p.stdout
    assert stage.read_text() == good and (tree / BOARD_PCB).read_bytes() == board
    assert drive(tree, "build").returncode == 0


def test_relock_added_refuses_a_crowded_pad(tree, tmp_path):
    """Its control on the real driver: the stage's track passes 0.1 mm from R404's pad 1, or over it. Nothing is written."""
    x, y = pad_centre(tree, "R404", "1")
    for dy, why in ((0.0, "R404.1 is -"), (0.475 + 0.125 + 0.1, "R404.1 is 0.1")):     # half the pad, half the track
        stage = write_stage(tree, 1, tracks=[TRACK, {"net": "BGT_LEFT" if dy else "RWD_BTN", "layer": "F.Cu", "width": 0.25,
                                                     "pts": [[x - 3.0, y + dy], [x + 0.2, y + dy]]}])
        for f in (tree / "hardware/breakout/routes/built.json", tree / BOARD_PCB):
            f.unlink(missing_ok=True)
        assert drive(tree, "build").returncode == 0
        old, before = tmp_path / "old.kicad_pcb", (tree / BOARD_PCB).read_bytes()
        _routed_before(tree, stage, old, ["R404"])
        was = stage.read_bytes()
        p = drive(tree, "relock", str(old), "--added")
        assert p.returncode == 1 and "a new pad crowds copper" in p.stdout and why in p.stdout, p.stdout + p.stderr
        assert (tree / BOARD_PCB).read_bytes() == before and stage.read_bytes() == was


def test_relock_added_allows_only_what_it_says(tree):
    """The comparison itself: U130 and C302 are new, and U12's pin 2 may go to another net (whether copper touches it, the driver
    measures). A reference text may move. Each other difference is named."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    new = (tree / PLACED_PCB).read_text()
    old = _drop(new, ["U130", "C302"])

    def got(a, b, routed=()):
        d = rb.only_parts_added(a, b, set(routed))
        return d["added"], d["pads"], d["bad"]
    assert got(old, new) == (["C302", "U130"], [], [])

    def u12(text, a, b):
        at = text.index('(property "Reference" "U12"')
        i = text.index(a, at)
        return text[:i] + b + text[i + len(a):]
    pad = re.search(r'\(net \d+ "BTN_PULSE2"\)', new[new.index('(property "Reference" "U12"'):]).group(0)
    was = u12(old, pad, re.search(r'\(net \d+ "RWD_BTN_PULSE"\)', new).group(0))
    for routed in ((), ("RWD_BTN_PULSE",), ("BTN_PULSE2",)):
        assert got(was, new, routed) == (["C302", "U130"], [("U12", "2", "RWD_BTN_PULSE", "BTN_PULSE2")], [])
    at = re.search(r'\n\t\t\(at ([\d.]+) ', old[old.rindex("\n\t(footprint", 0, old.index('(property "Reference" "U12"')):])
    moved = old.replace(at.group(0), at.group(0).replace(at.group(1), f"{float(at.group(1)) + 0.1:g}"))
    assert "U12 is not as it was" in got(moved, new)[2]
    assert "U12 is not as it was" in got(u12(old, "(pad ", "(pad_ "), new)[2]
    assert any("old blocks" in b for b in got(new, _drop(new, ["R404"]))[2])
    art = re.search(r'\n\t\(gr_text "[^"]*"\s*\(at ([\d.]+) ', old)
    assert got(old[:art.start(1)] + "1" + old[art.start(1):], new)[2]
    odd = new.replace(re.search(r'\(pad "1" smd', new[new.index('(property "Reference" "C302"'):]).group(0), '(pad "1" np_thru_hole')
    assert any(b.startswith("C302 has a pad that is neither") for b in got(old, odd)[2])
    # a reference text may stand elsewhere, a value text may not
    ref = u12(old, "(at ", "(at 1")
    d = rb.only_parts_added(ref, new, set())
    assert d["texts"] == ["U12"] and d["bad"] == []
    k = old.index('(property "Value"', old.index('(property "Reference" "U12"'))
    k = old.index("(at ", k) + 4
    assert "U12 is not as it was" in got(old[:k] + "1" + old[k:], new)[2]


def test_relock_added_takes_a_rename_only_whole(tree):
    """Task 5k (ruling 200): a net with copper may be gone if every pad of it is on one net that was not there. Its controls: its
    pads now on two nets; on a net that was there already; two nets joined under one new name; no pad left."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    new = (tree / PLACED_PCB).read_text()

    def names(a, b, routed):
        d = rb.only_parts_added(a, b, set(routed))
        return d["renamed"], d["pads"], d["bad"]
    old = new.replace('"BTN_PULSE2"', '"OLD_STOP"')
    assert names(old, new, {"OLD_STOP"}) == ({"OLD_STOP": "BTN_PULSE2"}, [], [])
    num = re.search(r'\n\t\(net (\d+) "BTN_PULSE2"\)', new).group(1)
    k = new.rindex(f'(net {num} "BTN_PULSE2")')
    split = new[:k] + '(net 0 "BTN_PULSE")' + new[k + len(f'(net {num} "BTN_PULSE2")'):]
    assert any("no rename" in b for b in names(old, split, {"OLD_STOP"})[2])
    assert any("no rename" in b for b in names(old, new.replace('"BTN_PULSE2"', '"RWD_BTN"'), {"OLD_STOP"})[2])
    two = new.replace('"BTN_PULSE2"', '"OLD_STOP"').replace('"RWD_BTN_PULSE"', '"OLD_PULSE"')
    assert two.count('"OLD_PULSE"') > 1
    assert any("no rename" in b for b in names(two, new.replace('"RWD_BTN_PULSE"', '"BTN_PULSE2"'), {"OLD_STOP", "OLD_PULSE"})[2])
    gone = re.sub(r'\n\t+\(net \d+ "BTN_PULSE2"\)', "", new)
    assert any("its pads are on no net" in b or "is not as it was" in b for b in names(old, gone, {"OLD_STOP"})[2])


def _under_an_old_name(tree: Path, stage: Path, old: Path, name: str, was: str) -> None:
    """The tree as it was routed when the net `name` was called `was`: the old placed board, the route file, the committed board
    and the stamp all say the old name."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    placed, good = (tree / PLACED_PCB).read_text(), stage.read_text()
    old.write_text(placed.replace(f'"{name}"', f'"{was}"'))
    stage.write_text(good.replace(f'"{name}"', f'"{was}"').replace(hashlib.sha256(placed.encode()).hexdigest(),
                                                                hashlib.sha256(old.read_bytes()).hexdigest()))
    board = tree / BOARD_PCB
    board.write_text(board.read_text().replace(f'"{name}"', f'"{was}"'))
    path = tree / "hardware/breakout/routes/built.json"
    stamp = json.loads(path.read_text())
    stamp["digests"] = rb.board_digests(board.read_text())[0]
    stamp["route_files"][stage.name] = hashlib.sha256(stage.read_bytes()).hexdigest()
    path.write_text(json.dumps(stamp))


def test_relock_added_renames_a_net_and_nothing_else(tree, tmp_path):
    """On the real driver: a routed net's name changes; its track stands where it stood. The control: a track moved by hand on the
    committed board, which the new build does not repeat, is refused and nothing is written."""
    wire = dict(TRACK, net="BTN_PULSE2")
    stage = write_stage(tree, 1, tracks=[wire])
    assert drive(tree, "build").returncode == 0
    good, board = stage.read_text(), (tree / BOARD_PCB).read_text()
    old = tmp_path / "old.kicad_pcb"
    _under_an_old_name(tree, stage, old, "BTN_PULSE2", "OLD_STOP")
    was, before = stage.read_text(), (tree / BOARD_PCB).read_text()
    p = drive(tree, "relock", str(old))
    assert p.returncode == 1 and "in more than part values" in p.stdout, p.stdout + p.stderr
    moved = re.sub(r'\(end 118 88\.5\)', "(end 118 88.6)", before)
    assert moved != before
    stamp = tree / "hardware/breakout/routes/built.json"
    kept = stamp.read_text()
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    (tree / BOARD_PCB).write_text(moved)
    stamp.write_text(json.dumps(json.loads(kept) | {"digests": rb.board_digests(moved)[0]}))
    p = drive(tree, "relock", str(old), "--added")
    assert p.returncode == 1 and "are not the committed" in p.stdout, p.stdout + p.stderr
    assert stage.read_text() == was and (tree / BOARD_PCB).read_text() == moved
    (tree / BOARD_PCB).write_text(before)
    stamp.write_text(kept)
    p = drive(tree, "relock", str(old), "--added")
    assert p.returncode == 0 and "net(s) renamed (OLD_STOP -> BTN_PULSE2)" in p.stdout, p.stdout + p.stderr
    a, b = json.loads(stage.read_text()), json.loads(good)
    assert {k: v for k, v in a.items() if k != "complete"} == {k: v for k, v in b.items() if k != "complete"}
    ids = re.compile(r'\(uuid "[^"]*"\)')
    assert ids.sub("", (tree / BOARD_PCB).read_text()) == ids.sub("", board)


def test_relock_added_refuses_a_pad_that_copper_touches(tree, tmp_path):
    """Task 5k: U12's pin 2 changes its net. Its controls on the real driver: a track of the new net on the pad, laid when the pad was
    not yet of that net, and a pour of the old net over it. With neither it goes through."""
    x, y = pad_centre(tree, "U12", "2")
    box = [[x - 2, y - 2], [x + 2, y - 2], [x + 2, y + 2], [x - 2, y + 2]]
    pour = {"name": "T", "net": "RWD_BTN_PULSE", "layer": "F.Cu", "outline": box, "priority": 1}
    for copper, why in (({"tracks": [dict(RWD, net="BTN_PULSE2", pts=[[x - 3, y], [x, y]])]}, "a new pad crowds copper"),
                        ({"zones": [pour]}, "is in or too near stage 1's RWD_BTN_PULSE pour on F.Cu"),
                        ({"tracks": [TRACK]}, "relock-listed.json does not say so"), ({"tracks": [TRACK]}, None)):
        stage = write_stage(tree, 1, **copper)
        for f in (tree / "hardware/breakout/routes/built.json", tree / BOARD_PCB):
            f.unlink(missing_ok=True)
        p = drive(tree, "build")
        assert p.returncode == 0, p.stdout + p.stderr
        old = tmp_path / "old.kicad_pcb"
        _routed_before(tree, stage, old, [])
        text = old.read_text()
        k = text.index('(property "Reference" "U12"')
        pad = re.search(r'\(net \d+ "BTN_PULSE2"\)', text[k:]).group(0)
        k = text.index(pad, k)
        new = text[:k] + re.search(r'\(net \d+ "RWD_BTN_PULSE"\)', text).group(0) + text[k + len(pad):]
        sha = hashlib.sha256(old.read_bytes()).hexdigest()
        old.write_text(new)
        first = hashlib.sha256(stage.read_bytes()).hexdigest()
        stage.write_text(stage.read_text().replace(sha, hashlib.sha256(old.read_bytes()).hexdigest()))
        stamp = tree / "hardware/breakout/routes/built.json"
        stamp.write_text(stamp.read_text().replace(first, hashlib.sha256(stage.read_bytes()).hexdigest()))
        was = stage.read_bytes()
        _relock_listed(tree, old_pads={} if why and "listed" in why else {
            "U12.2": {"from": "RWD_BTN_PULSE", "to": "BTN_PULSE2", "ruling": 199}})
        p = drive(tree, "relock", str(old), "--added")
        if why:
            assert p.returncode == 1 and why in p.stdout and stage.read_bytes() == was, p.stdout + p.stderr
        else:
            assert p.returncode == 0 and "1 old pad(s) on another net (U12.2: RWD_BTN_PULSE -> BTN_PULSE2)" in p.stdout, p.stdout + p.stderr


def test_crowded_pads_sees_a_through_hole_on_every_layer(base):
    """Task 5k: a plated pad is copper on all six layers, and its hole keeps N-15's web. The control: the same pad, surface-mounted on
    F.Cu, sees nothing of an inner track."""
    sys.path[:0] = [str(REPO), str(REPO / "hardware" / "gen")]
    import route_breakout as rb
    from hardware.gen.route.rules import Rules
    from hardware.gen.route.stage import RouteResult
    tree, _ = base
    rules = Rules.load((tree / PLACED_PCB).parent)
    six = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
    tht = {"ref": "J62", "num": "1", "net": "A_PULSE_CAM", "layers": six, "smd": False, "at": [0.0, 0.0], "hole": 0.75,
           "polygon": [[-0.6, -0.6], [0.6, -0.6], [0.6, 0.6], [-0.6, 0.6]]}
    smd = tht | {"layers": ["F.Cu"], "smd": True, "hole": None}

    def bad(pad, layer, y):
        r = RouteResult.from_json(json.dumps({
            "stage": 1, "name": "t", "placement_sha256": "", "rules_sha256": "", "nets": ["A_PD1"], "vias": [], "zones": [], "fixed": [],
            "due": [], "tracks": [{"net": "A_PD1", "layer": layer, "width": 0.25, "pts": [[-3, y], [3, y]]}]}))
        return rb.crowded_pads([pad], [r], rules)[0]
    for layer in six:
        assert bad(tht, layer, 0.8), layer
        assert not bad(tht, layer, 3.0), layer
        assert bool(bad(smd, layer, 0.8)) == (layer == "F.Cu"), layer
    assert any("hole" in b for b in bad(tht, "In2.Cu", 0.55))


def _relock_listed(tree: Path, **change) -> None:
    """The tree's list of allowed changes (relock-listed.json) with whole sections replaced."""
    path = tree / "hardware/breakout/relock-listed.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | change))


def test_relock_added_refuses_copper_drawn_in_a_new_part(tree):
    """Task 5j's review, 2 (a): a new footprint may bring pads, and no other copper: a line, a text on *.Cu, a zone. The footprint's own
    layer and its silkscreen are no copper."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    new = (tree / PLACED_PCB).read_text()
    old = _drop(new, ["C302"])
    assert rb.only_parts_added(old, new, set())["bad"] == []
    k = new.index("(pad ", new.index('(property "Reference" "C302"'))
    line = '(fp_line (start 0 0) (end 1 0) (stroke (width 0.2) (type solid)) (layer "{}"))\n\t\t'
    for drawn in (line.format("F.Cu"), line.format("In2.Cu"), '(fp_text user "x" (at 0 0) (layers "*.Cu"))\n\t\t',
                  '(zone (net 0) (net_name "") (layers "F&B.Cu"))\n\t\t'):
        bad = rb.only_parts_added(old, new[:k] + drawn + new[k:], set())["bad"]
        assert any("C302 brings copper that is no pad" in b for b in bad), (drawn, bad)
    assert rb.only_parts_added(old, new[:k] + line.format("F.SilkS") + new[k:], set())["bad"] == []


def test_relock_added_refuses_a_new_pad_in_anothers_pour(tree, tmp_path):
    """Task 5j's review, 2 (b): the pour would change shape, and the digests leave the fills out. The controls on the real driver: a
    pour over R404's pad 1, and one whose edge passes 0.1 mm from it; with the pour 3 mm away it goes through. A pad that is listed for
    that pour's net goes through too, and no other net's."""
    x, y = pad_centre(tree, "R404", "1")
    for lo, ok, listed in ((y - 0.2, False, {}), (y + 0.475 + 0.1, False, {}), (y + 3.0, True, {}),
                           (y - 0.2, True, {"R404.1": {"nets": ["RWD_BTN"], "ruling": 0}}),
                           (y - 0.2, False, {"R404.1": {"nets": ["BGT_LEFT"], "ruling": 0}})):
        pour = {"name": "T", "net": "RWD_BTN", "layer": "F.Cu", "priority": 1,
                "outline": [[x - 0.4, lo], [x + 0.4, lo], [x + 0.4, lo + 4], [x - 0.4, lo + 4]]}
        stage = write_stage(tree, 1, tracks=[TRACK], zones=[pour])
        for f in (tree / "hardware/breakout/routes/built.json", tree / BOARD_PCB):
            f.unlink(missing_ok=True)
        assert drive(tree, "build").returncode == 0
        old = tmp_path / "old.kicad_pcb"
        _routed_before(tree, stage, old, ["R404"])
        _relock_listed(tree, pads_in_pours=listed)
        was = stage.read_bytes()
        p = drive(tree, "relock", str(old), "--added")
        if ok:
            assert p.returncode == 0, p.stdout + p.stderr
        else:
            assert p.returncode == 1 and "R404.1 is in or too near stage 1's RWD_BTN pour on F.Cu" in p.stdout, p.stdout + p.stderr
            assert stage.read_bytes() == was


def test_relock_added_takes_an_old_pads_new_net_only_if_listed(tree):
    """Task 5j's review: an old pad that goes from one net to another without copper on either is refused unless relock-listed.json
    names the pad with both nets. Its controls: U12's pin 2 unlisted, and listed with another net."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    changed = [("U12", "2", "RWD_BTN_PULSE", "BTN_PULSE2")]
    entry = {"from": "RWD_BTN_PULSE", "to": "BTN_PULSE2", "ruling": 199}
    assert rb.unlisted_pads(changed, {"U12.2": entry}) == []
    for listed in ({}, {"U12.1": entry}, {"U12.2": entry | {"to": "RWD_BTN"}}, {"U12.2": entry | {"from": "RWD_BTN"}}):
        assert rb.unlisted_pads(changed, listed) == ["U12.2 goes from RWD_BTN_PULSE to BTN_PULSE2, and relock-listed.json does not say so"]
    ours = json.loads((REPO / "hardware/breakout/relock-listed.json").read_text())
    contract = json.loads((REPO / "hardware/breakout/netlist-contract.json").read_text())
    text = (tree / PLACED_PCB).read_text()
    on = {(rb._REF.search(b).group(1), num): net for b in rb._top_blocks(text) if b.startswith("(footprint") and rb._REF.search(b)
          for num, net in rb._pad_nets(b)}
    assert contract and {k: v["to"] for k, v in ours["old_pads"].items()} == {k: on[tuple(k.split("."))] for k in ours["old_pads"]}
    assert set(ours["pads_in_pours"]) == {"J62.1", "J62.2", "J62.3", "J62.4"}


def test_relock_added_takes_an_old_parts_new_value_only_if_listed(tree, tmp_path):
    """Task 5k's review, m-2: with parts added, an old part's changed value is printed, and refused unless relock-listed.json names the
    part with both values. Its controls on the real driver: R195 unlisted, and listed with another value; nothing is written."""
    stage = write_stage(tree, 1, tracks=[TRACK])
    assert drive(tree, "build").returncode == 0
    old = tmp_path / "old.kicad_pcb"
    _routed_before(tree, stage, old, ["R404"])
    _a_new_value(tree)
    was, before = stage.read_bytes(), (tree / BOARD_PCB).read_bytes()
    entry = {"from": "390", "to": "392", "ruling": 0}
    for listed in ({}, {"R196": entry}, {"R195": entry | {"to": "39.2k"}}, {"R195": entry | {"from": "392"}}):
        _relock_listed(tree, old_values=listed)
        p = drive(tree, "relock", str(old), "--added")
        assert p.returncode == 1 and "R195's value was 390, now 392" in p.stdout, p.stdout + p.stderr
        assert "R195's value goes from 390 to 392, and relock-listed.json does not say so" in p.stdout, p.stdout
        assert stage.read_bytes() == was and (tree / BOARD_PCB).read_bytes() == before
    _relock_listed(tree, old_values={"R195": entry})
    p = drive(tree, "relock", str(old), "--added")
    assert p.returncode == 0 and "1 value(s) changed, listed (R195: 390 -> 392)" in p.stdout, p.stdout + p.stderr


def test_relock_carries_a_due_list_only_if_listed(full, tmp_path):
    """Ruling 200 (j): stage 7's module gives another due list (B-18 left out). `relock` refuses it unless relock-listed.json names the
    stage with the old list and the new one; then it prints both and changes that list alone. Its last control: listed, but a track of
    the committed board stands elsewhere: refused, and nothing is written."""
    tree = tmp_path / "wt"
    shutil.copytree(full[0], tree, ignore=shutil.ignore_patterns("__pycache__"))
    old, routes, board = tmp_path / "old.kicad_pcb", tree / "hardware/breakout/routes", tree / BOARD_PCB
    shutil.copy2(tree / PLACED_PCB, old)
    mod = next((tree / "hardware/gen/route/stages").glob("s07_*.py"))
    text = mod.read_text()
    assert text.count('"B-16", "B-18"]') == 1
    mod.write_text(text.replace('"B-16", "B-18"]', '"B-16"]'))
    was = json.loads((routes / "stage-07.json").read_text())["due"]
    now = [d for d in was if d != "B-18"]
    files = {f.name: f.read_bytes() for f in routes.glob("*")}
    copper = board.read_bytes()
    for listed in ({}, {"8": {"from": was, "to": now, "ruling": 0}}, {"7": {"from": was, "to": was, "ruling": 0}},
                   {"7": {"from": now, "to": now, "ruling": 0}}):
        _relock_listed(tree, due=listed)
        p = drive(tree, "relock", str(old))
        assert p.returncode == 1 and f"stage 7's due list goes from {was} to {now}, and relock-listed.json does not say so" in p.stdout, \
            p.stdout + p.stderr
        assert {f.name: f.read_bytes() for f in routes.glob("*")} == files and board.read_bytes() == copper
    _relock_listed(tree, due={"7": {"from": was, "to": now, "ruling": 0}})
    # other copper on the committed board, its stamp in step
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    end = re.search(r"\n\t\(segment\n\t\t\(start [^)]*\)\n\t\t\(end ([-\d.]+) ", copper.decode())
    moved = copper.decode()[:end.start(1)] + f"{float(end.group(1)) + 0.1:g}" + copper.decode()[end.end(1):]
    board.write_text(moved)
    stamp = json.loads(files["built.json"])
    (routes / "built.json").write_text(json.dumps(stamp | {"digests": rb.board_digests(moved)[0]}))
    p = drive(tree, "relock", str(old))
    assert p.returncode == 1 and "tracks are not the committed" in p.stdout, p.stdout + p.stderr
    assert (routes / "stage-07.json").read_bytes() == files["stage-07.json"] and board.read_text() == moved
    board.write_bytes(copper)
    (routes / "built.json").write_bytes(files["built.json"])
    p = drive(tree, "relock", str(old))
    assert p.returncode == 0 and f"was {was}, now {now}" in p.stdout, p.stdout + p.stderr
    a, b = json.loads((routes / "stage-07.json").read_text()), json.loads(files["stage-07.json"])
    assert a.pop("due") == now and b.pop("due") == was and a == b
    assert board.read_bytes() == copper
    assert all((routes / n).read_bytes() == raw for n, raw in files.items() if n.startswith("stage-") and n != "stage-07.json")


def test_relock_added_holds_the_old_nets_rules(tree, tmp_path):
    """Task 5k: the rule files may gain the new nets' entries only. Its controls: an old net's class changed, and a clearance."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import route_breakout as rb
    now, was = (tree / PLACED_PCB).parent, tmp_path / "was"
    shutil.copytree(now, was)
    fresh = {"A_PULSE_NI", "A_PULSE_CAM"}
    pro = json.loads((was / "breakout.kicad_pro").read_text())
    pats = pro["net_settings"]["netclass_patterns"]
    pro["net_settings"]["netclass_patterns"] = [p for p in pats if p["pattern"] not in fresh]
    (was / "breakout.kicad_pro").write_text(json.dumps(pro))
    dru = (was / "breakout.kicad_dru").read_text()
    for n in fresh:
        dru = re.sub(rf"[AB]\.NetName == '{n}' \|\| | \|\| [AB]\.NetName == '{n}'(?=[ )])", "", dru)
    (was / "breakout.kicad_dru").write_text(dru)
    assert dru != (now / "breakout.kicad_dru").read_text()
    assert rb.rules_moved(was, now, {}, fresh) == []
    assert rb.rules_moved(was, now, {}, set()) != []
    pro["net_settings"]["netclass_patterns"][0]["netclass"] = "INLET"
    (was / "breakout.kicad_pro").write_text(json.dumps(pro))
    (was / "breakout.kicad_dru").write_text(dru.replace("0.6mm", "0.5mm", 1))
    assert rb.rules_moved(was, now, {}, fresh)[:2] == ["the .kicad_dru", "the net class patterns"]


def test_stage_11_holds_the_stop_nodes_track():
    """Ruling 199: s11 refuses BTN_PULSE2 over MAX_TRACK_MM, all branches together, and says nothing of a shorter one."""
    sys.path.insert(0, str(REPO))
    from types import SimpleNamespace

    from hardware.gen.route.stages import s11_remaining_digital as s11
    def laid(mm):
        return SimpleNamespace(tracks=[{"net": "BTN_PULSE2", "pts": [[0, 0], [60, 0]]}, {"net": "SEQ_RUN", "pts": [[0, 0], [900, 0]]},
                                       {"net": "BTN_PULSE2", "pts": [[10, 0], [10, 20], [10, mm - 60]]}])
    assert s11.long_nets(laid(100)) == {} and s11.long_nets(laid(101)) == {"BTN_PULSE2": 101.0}


def test_stage_11_keeps_fast_tracks_off_the_stop_node():
    """Ruling 199: a clock beside BTN_PULSE2 fails it, on its layer and on the facing one, in this stage's copper or an earlier
    one's. A crossing, the other side of a plane, 1.0 mm and a slow net do not."""
    sys.path.insert(0, str(REPO))
    from types import SimpleNamespace

    from hardware.gen.route.stages import s11_remaining_digital as s11

    def near(net, layer, pts, node="In2.Cu"):
        stop = {"net": "BTN_PULSE2", "layer": node, "pts": [[0, 0], [40, 0]]}
        other = {"net": net, "layer": layer, "pts": pts}
        old = SimpleNamespace(as_dict=lambda: {"tracks": [], "fixed": [{"track": other}, {"via": {}}]})
        got = s11.near_fast([stop, other])
        assert s11.near_fast(s11.all_tracks(SimpleNamespace(result=SimpleNamespace(tracks=[stop]), earlier=[old]))) == got
        return got
    beside = [[10, 0.9], [20, 0.9]]
    for layer in ("In2.Cu", "In3.Cu"):
        (pair, mm), = near("DAC_SCLK", layer, beside).items()
        assert pair == ("BTN_PULSE2", "DAC_SCLK") and 10 < mm < 11.5
        assert near("DAC_SCLK", layer, [[10, 1.0], [20, 1.0]]) == {} == near("DAC_SCLK", layer, [[10, -9], [10, 9]])
    assert near("DAC_SCLK", "F.Cu", beside) == {} == near("DAC_SCLK", "B.Cu", beside, node="F.Cu") == near("SEQ_RUN", "In2.Cu", beside)
    assert near("I2C_SCL", "F.Cu", beside, node="F.Cu")
    nets = json.loads((REPO / "hardware/breakout/netlist-contract.json").read_text())["nets"]
    assert s11.FAST_NETS <= set(nets)


def test_partial_build_keeps_the_later_route_files_digests(tree):
    """`build --through N` keeps the digests of the route files after N in the stamp (final
    fix re-review, N3): a hand edit to one of them after the partial build is refused by the
    next full build, by name, with the board untouched, not stamped by it. The control: the
    file restored, the full build goes through."""
    write_stage(tree, 1, tracks=[TRACK])
    later = write_stage(tree, 99, tracks=[RWD], complete=["RWD_BTN"])
    assert drive(tree, "build").returncode == 0
    good = later.read_bytes()
    p = drive(tree, "build", "--through", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    stamp = json.loads((tree / "hardware/breakout/routes/built.json").read_text())
    assert stamp["through"] == 1
    assert stamp["route_files"]["stage-99.json"] == hashlib.sha256(good).hexdigest()
    d = json.loads(good)
    d["tracks"][0]["pts"][-1] = [31.0, 28.5]
    later.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    before = (tree / BOARD_PCB).read_bytes()
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "REFUSED: hand-edited route file: hardware/breakout/routes/stage-99.json" in \
        p.stdout, p.stdout
    assert (tree / BOARD_PCB).read_bytes() == before
    later.write_bytes(good)
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    stamp = json.loads((tree / "hardware/breakout/routes/built.json").read_text())
    assert stamp["through"] == 99


def test_route_records_the_module_contract(tree):
    """`route N` records the module's DUE and COMPLETE in the route file; a module whose
    DUE has changed since is refused at build, by name, until the stage is routed again."""
    pytest.importorskip("numpy")
    f = probe(tree)
    f.write_text(f.read_text() + '\nDUE = ["K-2", "G-1/overlap"]\nCOMPLETE = []\n')
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    d = json.loads((tree / STAGE_01).read_text())
    assert (d["due"], d["complete"]) == (["G-1/overlap", "K-2"], [])
    assert contract_files(tree) == {"complete.nets": [], "touched.nets": [NET],
                                    "due.txt": ["G-1/overlap", "K-2"]}
    f.write_text(f.read_text().replace('DUE = ["K-2", "G-1/overlap"]', 'DUE = ["K-2"]'))
    p = drive(tree, "build")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "stage-01.json's DUE is not what stage 1's module now declares" in p.stdout, p.stdout
    p = drive(tree, "route", "1")
    assert p.returncode == 0, p.stdout + p.stderr
    assert contract_files(tree)["due.txt"] == ["K-2"]


# Fix round 1 of task 11 (the review of 5e2166c..fe581a0): pcbnew.SaveBoard runs
# BuildConnectivity, which gives copper that reaches its own net only through a zone, or not
# at all, the net of the pads in its cluster. Each case lies on stage 4's P5_RAW run beside
# the converter. "iso": a BARCODE_HB_LED track touching nothing of its own; "via": a DGND via
# joined to its net only by the In1.Cu fill; "padded": a P5_G track from its own pad, R342.1,
# which keeps its net (a short the DRC reports, not a rename).
RENAME_CASES = {
    "iso": {"tracks": [{"net": "BARCODE_HB_LED", "layer": "F.Cu", "width": 0.2,
                        "pts": [[234.5, 93.6], [234.5, 96.4]]}]},
    "via": {"vias": [{"net": "DGND", "at": [227.0, 94.9875], "size": 0.6, "drill": 0.3}]},
    "padded": {"tracks": [{"net": "P5_G", "layer": "F.Cu", "width": 0.2,
                           "pts": [[222.75, 94.325], [226.6, 94.325], [226.6, 95.0]]}]},
}


@pytest.mark.parametrize("case", sorted(RENAME_CASES))
def test_build_refuses_copper_pcbnew_renames(full, tmp_path, case):
    """The build reads the saved board's copper back and refuses any segment or via whose
    net is not its route file's, naming it, with the board untouched. Pad-joined copper
    keeps its net and builds."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    tree = tmp_path / "wt"
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns("__pycache__"))
    write_stage(tree, 99, complete=[], **RENAME_CASES[case])
    before = (tree / BOARD_PCB).read_bytes()
    p = drive(tree, "build")
    if case == "padded":
        assert p.returncode == 0, p.stdout + p.stderr
        return
    assert p.returncode == 1, p.stdout + p.stderr
    assert "REFUSED: the built board does not carry the route files' nets: 1 item(s)" \
        in p.stdout, p.stdout
    what = {"iso": "stage-99.json: BARCODE_HB_LED track F.Cu [234.5, 93.6] to [234.5, 96.4] "
                   "came out as P5_RAW",
            "via": "stage-99.json: DGND via at [227.0, 94.9875] came out as P5_RAW"}[case]
    assert what in p.stdout, p.stdout
    assert (tree / BOARD_PCB).read_bytes() == before


def test_route_refuses_a_due_typo_before_the_search(tree):
    """R2 fix round 2: a DUE entry that is neither a judge check ID nor a check/clause key is
    refused by `route N` before it searches, naming the entry; nothing is written."""
    f = probe(tree)
    f.write_text(f.read_text() + '\nDUE = ["G-1/overlapp", "S-7"]\n')
    p = drive(tree, "route", "1")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "REFUSED: stage 1: DUE names ['G-1/overlapp']" in p.stdout, p.stdout
    assert "searched" not in p.stdout and "placed:" not in p.stdout
    assert not (tree / STAGE_01).exists()


# ---- the stages (R3 on): each stage's acceptance test, on the committed board ------------
# A stage's test must keep passing at every later stage (each stage runs the full suite), so
# it asserts what must stay true once later stages have added their copper: its DUE inside
# due.txt, its nets inside touched.nets, its own copper still on the board, and the judge's
# exit 0 with the waiver of the stage actually built (stage_waiver), never this stage's.
JUDGE = REPO / "hardware" / "gen" / "judge_layout.py"
PLANE_NETS = ["AGND", "DGND", "NI_GND", "INTAN_GND", "+12V", "-12V", "+5V", "+3V3", "NI_5V",
              "ISO_P12", "ISO_N12", "ISO_5V"]
GROUNDS = ("AGND", "DGND", "NI_GND", "INTAN_GND")


def stage_module(n: int, root: Path = REPO):
    import importlib.util
    found = sorted((root / "hardware" / "gen" / "route" / "stages").glob(f"s{n:02d}_*.py"))
    assert len(found) == 1, f"stage {n}: {[f.name for f in found]}"
    spec = importlib.util.spec_from_file_location(f"test_stage_{n:02d}", found[0])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def built_through(root: Path = REPO) -> int:
    """The highest stage on the board as last built (routes/built.json)."""
    return json.loads((root / "hardware/breakout/routes/built.json").read_text())["through"]


FINAL_STAGE = 13


def plan_through(root: Path = REPO) -> int:
    """The highest plan stage with a route file: built_through less a probe stage (99) on
    top. Rev B (task 9): the probes' boards are judged, and their stage-dependent checks
    read, as the plan stages beneath the probe (rev A's probes sat on stage 13, where the
    two agree)."""
    plan = [int(f.stem.split("-")[1])
            for f in (root / "hardware" / "breakout" / "routes").glob("stage-*.json")]
    plan = [n for n in plan if n < 99]
    return max(plan) if plan else built_through(root)


def stage_waiver(stage: int) -> str:
    """The plan's Step 1 waiver W for the board built through `stage` (stage N is
    routing-brief §3 step N: R3 is stage 2, R4 stage 3, ..., R12 stage 11): G-1 for R3 to
    R8, G-1,K-23 from R9 on (R2 fix round 2), R13 (stages 12 and 13) included: routing-brief
    §7's own list, less K-35 and N-10, which the judge measures from ruling 136 on. A probe
    stage (99) above the last plan stage takes the last stage's."""
    if 2 <= stage <= 7:
        return "G-1"
    if stage >= 8:
        return "G-1,K-23"
    raise ValueError(f"stage {stage}: no Step 1 waiver")



def placement_reference() -> Path:
    """FIXED's reference, the unrouted placement (routing-brief §7). Rev B (task 9,
    2026-12-07; ruling 92): until the branch merges there is no committed unrouted rev-B
    board, and the judge's default (main's board) is rev A's, so FIXED is judged against the
    generator's placed board, which the driver writes to build/route/placed on every build
    (rev A's tests read the unrouted placement at commit 96a7d50 from git instead)."""
    ref = REPO / PLACED_PCB
    assert ref.exists(), f"{ref} is missing: run route_breakout.py build first"
    return ref


def judge_board(root: Path, out: Path, waive: str, partial: bool | None = None,
                due: Path | None = None) -> tuple[int, dict, str]:
    """The judge on `root`'s board and contract, as the stage protocol runs it: in partial
    mode (--complete-nets) until the last stage is built; on the board built through it
    (R13), without --complete-nets, as routing-brief §7 runs it (task R3's carry-over).
    `partial` True forces partial mode, where the judge reads due.txt (or `due`). FIXED is
    judged against the unrouted placement (placement_reference())."""
    routes = root / "hardware" / "breakout" / "routes"
    if partial is None:
        # a probe stage (99) is not a plan stage: the board under it is judged as the plan
        # stages beneath it are (rev B, task 9: on a board routed through stage N < 13, the
        # probes' boards are partial, as rev A's, built through stage 13, were not)
        partial = plan_through(root) < FINAL_STAGE
    partial = (["--complete-nets", str(routes / "complete.nets")]
               + (["--due", str(due)] if due is not None else []) if partial else [])
    p = subprocess.run([str(KICAD_PY), str(JUDGE), str(root / BOARD_PCB), *partial,
                        "--reference", str(placement_reference()),
                        "--allow-not-checked", waive, "--json", str(out)],
                       capture_output=True, text=True, timeout=1800)
    assert out.exists(), p.stdout[-3000:] + p.stderr[-3000:]
    return p.returncode, json.loads(out.read_text()), p.stdout


# Each zone refilled with island removal off. Under the board's own setting ("always") a
# piece of plane cut off from every pad and via of its net is deleted without a trace, so
# the judge's island count cannot see it (TP2, TP5 and TP6 are each their plane's only
# through-hole contact). Argument 2: "never" (removal off) or "board" (the zones' own
# setting). Prints {net: {layer: [island areas, mm2]}}.
RAW_ISLANDS = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
for z in b.Zones():
    if not z.GetIsRuleArea() and sys.argv[2] == "never":
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
out = {}
for z in b.Zones():
    if z.GetIsRuleArea():
        continue
    for l in z.GetLayerSet().Seq():
        p = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(l))
        p.Unfracture()
        out.setdefault(z.GetNetname(), {}).setdefault(b.GetLayerName(l), []).extend(
            round(p.Outline(k).Area() / 1e12, 2) for k in range(p.OutlineCount()))
print(json.dumps(out))
"""


# task 11 (ruling 185): from stage 4, J45's escape vias neck the NI planes (NI_GND 1.5 mm at
# the rack-edge strip, NI_5V 1.5), which NECK's whole-pour reading cannot excuse; S-8 judges
# them contact by contact, with ruling 185's floors. Their whole-pour neck is held to 1.5 mm
# from stage 4 (fix round 1), every other plane's to 2.0 mm
NECK_PLANE_MM = 2.0
NECK_NI_FROM_STAGE_4_MM = 1.5


def check_plane_neck(net: str, pour: dict, through: int) -> None:
    """A stage 2 plane's NECK reading (the judge's metrics.pours entry) against its floor."""
    floor = (NECK_NI_FROM_STAGE_4_MM if through >= 4 and net in ("NI_GND", "NI_5V")
             else NECK_PLANE_MM)
    assert pour["neck_mm"] == ">12" or pour["neck_mm"] >= floor - 1e-9, (net, floor, pour)


def test_plane_neck_floor_control():
    """check_plane_neck's control: the NI planes hold 1.5 mm from stage 4 and 2.0 before it;
    any other plane 2.0 throughout."""
    check_plane_neck("NI_GND", {"neck_mm": 1.5}, 4)
    check_plane_neck("NI_5V", {"neck_mm": ">12"}, 5)
    for net, neck, through in (("NI_GND", 1.4, 4), ("NI_5V", 1.4, 5), ("NI_GND", 1.5, 3),
                               ("DGND", 1.5, 5), ("INTAN_GND", 1.9, 4)):
        with pytest.raises(AssertionError):
            check_plane_neck(net, {"neck_mm": neck}, through)


def check_stage_02(root: Path, tmp: Path, waive: str) -> None:
    """Stage 2's acceptance (task R3), on `root`'s board as built through any later stage."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(2, root)
    assert sorted(mod.DUE) == sorted(["S-7", "G-1/overlap", "G-3"])
    route = json.loads((routes / "stage-02.json").read_text())
    assert route["complete"] == [] and sorted(route["due"]) == sorted(mod.DUE)
    assert not route["tracks"] and not route["vias"] and not route["fixed"]
    # task 11: routed on the four-sided board as placed now
    check_routed_on_placement(root, 2)
    zone = {(z["net"], z["layer"]): z for z in route["zones"]}
    # K-20 (task 11): J2 and J36 stand on the rack-end edge x = BOARD_W, and the AGND plane is
    # notched round each pin 62 from that edge: neither the pad's centre nor the edge beside
    # it is inside the AGND outline
    agnd = zone[("AGND", "In1.Cu")]["outline"]
    sys.path.insert(0, str(root / "hardware" / "gen"))
    import check_breakout_placement as chk
    x_edge = chk.BOARD_W - 0.01                 # just inside the rack-end edge
    for ref in ("J2", "J36"):
        x, y = pad_centre(root, ref, "62")
        assert not inside_polygon(agnd, x, y) and not inside_polygon(agnd, x_edge, y), \
            (ref, agnd)
        assert inside_polygon(agnd, x_edge, y + 3.0), (ref, agnd)
    # B-24 (task 11, ruling 184 (a)): no NI plane where the trio runs, from J45's pins 62, 68
    # and 33 to its crossing of the island's right side at y 18 to 20
    for net, layer in (("NI_GND", "In1.Cu"), ("NI_5V", "In4.Cu")):
        out = zone[(net, layer)]["outline"]
        for ref, pin in (("J45", "62"), ("J45", "68"), ("J45", "33")):
            assert not inside_polygon(out, *pad_centre(root, ref, pin)), (net, ref, pin)
        assert not inside_polygon(out, 211.0, 19.0), (net, out)
        assert inside_polygon(out, 150.0, 19.0), (net, out)
    # the contract: nothing of stage 2's lost from the union over the stages built
    assert set(mod.DUE) <= set((routes / "due.txt").read_text().split())
    assert set(PLANE_NETS) <= set((routes / "touched.nets").read_text().split())
    code, js, stdout = judge_board(root, tmp / "judge.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    assert checks["S-7"]["status"] == "PASS"
    assert {cl["key"]: cl["status"] for cl in checks["S-7"]["clauses"]} == {
        "S-7/layer": "PASS", "S-7/signal": "PASS", "S-7/region": "PASS", "S-7/poured": "PASS"}
    assert checks["S-8"]["status"] == "PASS"
    assert [cl["status"] for cl in checks["G-1"]["clauses"]
            if cl["key"] == "G-1/overlap"] == ["PASS"]
    assert checks["G-3"]["status"] == "PASS"
    # each plane net: one pour on the plane layers, stage 2's own on its layer (a second,
    # such as a NiIsland laid with planes=True, fails), one island, a neck of 2.0 mm or more
    plane = {}
    for p in js["metrics"]["pours"]:
        if p["net"] in PLANE_NETS and p["layer"].startswith("In"):
            plane.setdefault(p["net"], []).append(p)
    mine = {z["net"]: z["name"] for z in route["zones"]}
    assert sorted(plane) == sorted(PLANE_NETS), sorted(plane)
    # one piece is one piece of 5 mm2 or more, S-8's and NECK's reading (task 11): the four-
    # sided board's ST ports hold 2x4 through-hole pin fields with DGND pins, and the plane
    # leaves a pocket of 2 to 3 mm2 between four pins, which touches its DGND pins and which
    # island removal therefore keeps
    pieces = plane_pieces(root, "board")
    for net, ps in plane.items():
        layer = "In1.Cu" if net in GROUNDS else "In4.Cu"
        assert [(p["zone"], p["layer"]) for p in ps] == [(mine[net], layer)], ps
        if plan_through(root) < 12:
            assert len(pieces[net]) == 1, (net, pieces[net], ps[0])
            check_plane_neck(net, ps[0], plan_through(root))
        # from stage 12 a via may stand on a scrap of fill of its own (ruling 134) and dead
        # copper may hang on a thinner neck (R29); S-8 above judges both, contact by contact
    # and no piece of plane deleted unseen: with island removal off, still one piece of
    # 5 mm2 or more (the NECK reading's piece) per plane
    raw = plane_pieces(root, "never")
    for net in PLANE_NETS:
        assert len(raw[net]) == 1, (net, raw[net])


def plane_pieces(root: Path, mode: str) -> dict:
    """Each plane net's islands of 5 mm2 or more on its plane layer, refilled with island
    removal off ("never") or as the board sets it ("board")."""
    raw = json.loads(kicad(RAW_ISLANDS, str(root / BOARD_PCB), mode))
    return {net: [a for a in raw[net]["In1.Cu" if net in GROUNDS else "In4.Cu"] if a >= 5.0]
            for net in PLANE_NETS}


def test_stage_02_planes(tmp_path):
    """Task R3, routing-brief §3 steps 1-2: the fences and the planes. The four grounds on
    In1.Cu (S-6) and the eight rails on In4.Cu (S-7), each inside its domain, clear of the
    bands, slots, the AGND/DGND gap (G-9) and the mounting-hole keep-outs. A zone completes
    no net, so stage 2 completes nothing and touches every plane net. The judge must PASS
    S-7 (all four clauses), S-8, G-1/overlap and G-3; each plane fill is one piece with a
    narrowest neck of at least 2.0 mm. Judged on the committed board as built through its
    latest stage, with that stage's waiver."""
    check_stage_02(REPO, tmp_path, stage_waiver(built_through()))


# The probe stage's copper (task R12 fix round 1, M-1): new copper of a net no stage has
# touched, FAN_RTN between the fan headers' pins 1 (J52.1 to J53.1, its class width, F.Cu along
# y 65.0, 0.7 mm or more from stage 7's clamp runs beside it). Only R13 lays FAN_RTN, and
# R13's own copper there is the same net, so no later stage crosses it. Declared complete
# with nothing (the net stays incomplete), it must land in touched.nets and not in
# complete.nets. (Until R12, TRACK on BARCODE_HB_LED, along y 88.5; stage 11 crosses that.)
PROBE_99_NET = "FAN_RTN"


def probe_99_track(tree: Path) -> dict:
    """A FAN_RTN track from C147.2 east, then down to NT2.1, both ends in a pad, so it dangles
    nowhere (rev B, task 9: rev A's probe at y 65 was in free board; on rev B's partial board a
    free end is a track_dangling the partial judge counts). Task 11: the four-sided board puts
    C148, D44 and C147 in one column on x = 218.5, so task 9's probe (C148.2 down that column
    to C147.2) ran over FAN_12V's pads; this one runs from C147.2 to NT2.1, beside it on the
    row. The pads are read from the placed board."""
    (ax, ay), (bx, by) = pad_centre(tree, "C147", "2"), pad_centre(tree, "NT2", "1")
    return {"net": PROBE_99_NET, "layer": "F.Cu", "width": 0.8,
            "pts": [[ax, ay], [bx, ay], [bx, by]]}


def test_stage_02_survives_a_later_stage(full, tmp_path):
    """Stage 2's test holds on a board with a later stage's copper on top: a probe stage 99
    that lays new copper of a net no stage has touched (probe_99_track), declared complete
    with nothing, so it is touched and not complete. Stage 99 is a probe, not a plan stage,
    so it is judged with the waiver of the committed stages beneath it."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    tree = tmp_path / "wt"
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns("__pycache__"))
    routes = tree / "hardware" / "breakout" / "routes"
    before = set((routes / "complete.nets").read_text().split())   # the committed stages'
    touched = set((routes / "touched.nets").read_text().split())
    # (until R13 lays FAN_RTN, the probe is its only copper: touched.nets gains it here)
    write_stage(tree, 99, complete=[], tracks=[probe_99_track(tree)])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (routes / "complete.nets").read_text().split() == sorted(before)
    assert (routes / "touched.nets").read_text().split() == sorted(touched | {PROBE_99_NET})
    assert built_through(tree) == 99
    # the waiver of the plan stages under the probe (Notes from R3): G-1, and K-23 once
    # stage 8 has completed K-23's nets (its K-23/block is then NOT CHECKED)
    check_stage_02(tree, tmp_path, stage_waiver(built_through()))


def test_stage_02_sees_a_severed_plane(full, tmp_path):
    """The negative control for the raw-island check: a probe stage 99 lays a closed ring of
    In4.Cu track (on a non-plane net, complete declared empty) inside ISO_N12's U4 band (rev
    A's at x 129-133, y 191-196; rev B's read from stage 2's band), where the plane has no
    pad or via of its own. The board's own island
    removal deletes the piece inside the ring and the plane still fills as one island; with
    removal off it is two pieces, which check_stage_02 refuses. (Until task R6 one In2.Cu cut
    across the INA105 strip at x = 200 did this, because the strip's east half had no
    contact. Stage 5 gives every INA105's pin 4 a via in the strip, so a cut across it now
    leaves two contacted pieces, which island removal keeps and the judge sees.) Task 11: the
    ring is in ISO_N12's spine south of TP6, where no stage puts a via."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    tree = tmp_path / "wt"
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns("__pycache__"))
    # task 11: the ring in ISO_N12's spine (ison12_rects()[3]), 0.8 to 4.2 mm in from its
    # west side and 5 to 10 mm south of TP6's row, read from stage 2's module and the pad (a
    # piece over 5 mm2 inside)
    bx0, by0, bx1, by1 = stage_module(2, tree).ison12_rects()[3]
    ty = pad_centre(tree, "TP6", "1")[1]
    x0, x1, y0, y1 = bx0 + 0.8, bx0 + 4.2, ty + 5.0, ty + 10.0
    ring = {"net": NET, "layer": "In4.Cu", "width": 0.25,
            "pts": [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]}
    write_stage(tree, 99, complete=[], tracks=[ring])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    assert len(plane_pieces(tree, "board")["ISO_N12"]) == 1      # deleted unseen
    never = plane_pieces(tree, "never")
    assert len(never["ISO_N12"]) == 2, never["ISO_N12"]
    assert all(len(v) == 1 for k, v in never.items() if k != "ISO_N12"), never


# ---- stage 3 (task R4): the star and the inlet -----------------------------------------
STAGE_03_DUE = ["G-1/overlap", "G-3", "G-4", "G-5", "G-6", "N-1", "N-2", "G-10/foreign",
                "G-10/once", "G-10/stretch"]
# the nets stage 3 finishes: the fuse and diode chains of P-2 (less the fan pair FAN_12V and
# FAN_RTN, R13's), and CHASSIS_GND from J56 to NT3 (G-5). The plane nets it extends (AGND,
# DGND, +12V, -12V, +5V) are touched, not complete. Task 11 (ruling 184 (b)): the PFET chains'
# own nets (Q10's gate P5_G; F6 -> Q9, P5_FIB_FUSED, and Q9's gate P5_FIB_G) are stage 3's.
STAGE_03_COMPLETE = ["CHASSIS_GND", "FAN_12V_RAW", "N12_FUSED", "N12_RAW", "P12_FUSED",
                     "P12_RAW", "P5_FIB_FUSED", "P5_FIB_G", "P5_FUSED", "P5_G", "P5_RAW"]
STAGE_03_TOUCHED = STAGE_03_COMPLETE + ["+12V", "+5V", "-12V", "AGND", "DGND"]

# G-8: the F.Cu copper joined to NT1 without passing a via or another part's pad, walked
# from NT1's two pads through the star's own tie pads (NT1.*, NT2.2 and NT3.2), with each
# track's width; and the vias and pads where that copper ends. "Joined" is any overlap of
# copper shapes, of any net (fix round 1, M-6): a track that only clips a pad's edge, with
# neither end inside it, is joined to it. Prints JSON.
NT1_COPPER = r"""
import json, sys, pcbnew
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
F = b.GetLayerID("F.Cu")
STAR = {("NT1", "1"), ("NT1", "2"), ("NT2", "2"), ("NT3", "2")}
items = [("track", t) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetLayer() == F]
items += [("via", v) for v in b.GetTracks() if v.GetClass() == "PCB_VIA"]
items += [("pad", p) for p in b.GetPads() if p.IsOnLayer(F)]
def poly(it):
    s = pcbnew.SHAPE_POLY_SET()
    it.TransformShapeToPolygon(s, F, 0, pcbnew.FromMM(0.001), pcbnew.ERROR_INSIDE)
    return s
polys = [poly(it) for _, it in items]
boxes = [it.GetBoundingBox() for _, it in items]
def touch(i, j):
    if not boxes[i].Intersects(boxes[j]):
        return False
    a = polys[i].CloneDropTriangulation()
    a.BooleanIntersection(polys[j])
    return a.OutlineCount() > 0
def key(it):
    return (it.GetParentFootprint().GetReference(), it.GetNumber())
start = [i for i, (k, it) in enumerate(items) if k == "pad" and key(it) in {("NT1", "1"), ("NT1", "2")}]
seen, todo = set(start), list(start)
while todo:
    i = todo.pop()
    k, it = items[i]
    if k == "via" or (k == "pad" and key(it) not in STAR):
        continue                      # the walk ends at a via or another part's pad
    for j in range(len(items)):
        if j not in seen and touch(i, j):
            seen.add(j)
            todo.append(j)
def pt(v):
    return [round(mm(v.x), 3), round(mm(v.y), 3)]
out = {"tracks": [], "vias": [], "pads": []}
for i in sorted(seen):
    k, it = items[i]
    if k == "track":
        out["tracks"].append({"net": it.GetNetname(), "layer": "F.Cu",
                              "width": round(mm(it.GetWidth()), 4),
                              "pts": [pt(it.GetStart()), pt(it.GetEnd())]})
    elif k == "via":
        out["vias"].append({"net": it.GetNetname(), "at": pt(it.GetPosition()),
                            "drill": round(mm(it.GetDrillValue()), 3)})
    else:
        out["pads"].append("%s.%s" % key(it))
out["pads"].sort()
print(json.dumps(out))
"""


def nt1_copper(root: Path) -> dict:
    return json.loads(kicad(NT1_COPPER, str(root / BOARD_PCB)))


def check_stage_03(root: Path, tmp: Path, waive: str) -> None:
    """Stage 3's acceptance (task R4), on `root`'s board as built through any later stage."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(3, root)
    assert sorted(mod.DUE) == sorted(STAGE_03_DUE)
    route = json.loads((routes / "stage-03.json").read_text())
    assert route["complete"] == sorted(STAGE_03_COMPLETE)
    assert sorted(route["due"]) == sorted(STAGE_03_DUE)
    nets = {c["net"] for c in route["tracks"] + route["vias"]} | \
        {(f.get("track") or f.get("via"))["net"] for f in route["fixed"]}
    assert nets == set(STAGE_03_TOUCHED), sorted(nets)
    assert not route["zones"]
    # the two forced crossings (G-11, ruling R45) are F.Cu tracks with no via, and no copper of
    # this stage is on a plane layer
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    assert all(t["layer"] in ("F.Cu", "B.Cu") for t in cu)
    assert not [v for v in vias if v["net"] in ("P5_RAW", "FAN_12V_RAW")]
    assert all(t["layer"] == "F.Cu" for t in cu if t["net"] in ("P5_RAW", "FAN_12V_RAW"))
    # task 11: routed on the four-sided board as placed now
    check_routed_on_placement(root, 3)
    # the via rule: each of P5_FUSED's and P5_FIB_FUSED's layer changes is three vias (1.1 A
    # of fuse hold at 0.5 A a via), and P5_RAW, which carries both fuses' 2.2 A of hold, is at
    # least the IPC-2221 outer-layer width for it, 0.89 mm (ruling 184 (b))
    for net in ("P5_FUSED", "P5_FIB_FUSED"):
        assert len([v for v in vias if v["net"] == net]) == 6, net
    assert min(t["width"] for t in cu if t["net"] == "P5_RAW") >= 0.89
    # the contract: nothing of stage 3's lost from the union over the stages built
    assert set(STAGE_03_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(STAGE_03_COMPLETE) <= set((routes / "complete.nets").read_text().split())
    assert set(STAGE_03_TOUCHED) <= set((routes / "touched.nets").read_text().split())
    code, js, stdout = judge_board(root, tmp / "judge03.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    for d in STAGE_03_DUE:
        cid, _, key = d.partition("/")
        if key:
            got = [cl["status"] for cl in checks[cid]["clauses"] if cl["key"] == d]
            assert got == ["PASS"], (d, checks[cid])
        else:
            assert checks[cid]["status"] == "PASS", (d, checks[cid])
    # N-1 and N-2 reached their planes (not merely no narrow track)
    for cid in ("N-1", "N-2", "G-5"):
        assert all(cl["status"] == "PASS" for cl in checks[cid]["clauses"]), checks[cid]
    # the row's bound, G-8: nothing narrower than NT1's own 2 mm bridge joins it, on either
    # side, and each side reaches its ground
    g8 = nt1_copper(root)
    assert g8["tracks"], g8
    narrow = [t for t in g8["tracks"] if t["width"] < 2.0 - 1e-6]
    assert not narrow, narrow
    assert {t["net"] for t in g8["tracks"]} == {"AGND", "DGND"}, g8
    assert {"J1.4", "J1.5"} <= set(g8["pads"]), g8          # G-15: both AGND pins
    assert len([v for v in g8["vias"] if v["net"] == "DGND"]) >= 4, g8


def test_stage_03_star_inlet(tmp_path):
    """Task R4, routing-brief §3 step 3: the star and the inlet. The fuse and diode chains
    of P-2 at J1 (N-1 to N-3 widths), the two forced split crossings P5_RAW and
    FAN_12V_RAW (G-10, G-11), the star at NT1 with NT2 and NT3 beside it (G-1 to G-8, G-15),
    J56 to NT3 by its own trace (G-5), Q10's source to the +5V plane at 1.0 mm (N-1; D3's
    place, ruling 161 (l)), D2 to the -12V
    plane at 0.8 mm (N-2), and the entry capacitors to their own sides' grounds (G-14).
    The judge must PASS the R4 row's column; nothing narrower than 2 mm joins NT1 (G-8).
    Judged on the committed board as built through its latest stage, with that stage's
    waiver."""
    check_stage_03(REPO, tmp_path, stage_waiver(built_through()))


def test_stage_03_g8_walk_sees_a_clipping_track(tree):
    """The negative control for G-8's walk (fix round 1, M-6): a probe stage on the bare
    placement lays one 0.2 mm DGND track that only clips NT1 pad 2's west edge (0.9 mm west
    of the round pad's centre; neither end inside the pad, the centre not on it). The walk
    must find it, and the width check refuse it. Rev B (task 9): NT1 pad 2 is read from the
    placed board."""
    x, y = pad_centre(tree, "NT1", "2")
    probe = {"net": "DGND", "layer": "F.Cu", "width": 0.2,
             "pts": [[round(x - 0.9, 4), y - 2.0], [round(x - 0.9, 4), y + 2.0]]}
    write_stage(tree, 99, complete=[], tracks=[probe])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    g8 = nt1_copper(tree)
    assert [t["width"] for t in g8["tracks"]] == [0.2], g8
    assert "NT1.2" in g8["pads"], g8
    assert [t for t in g8["tracks"] if t["width"] < 2.0 - 1e-6], "G-8 would pass a 0.2 mm join"


# ---- stage 4 (task R5): the parts on the barriers ------------------------------------------
STAGE_04_DUE = ["B-13", "B-13-ALL", "K-35/joined", "P-8"]
# the nets stage 4 finishes: the NI island's (laid whole by NiIsland, its two planes stage
# 2's), U63's input node and its secondary return (P-8, G-6, B-13), and U65's spare channel,
# whose pull-up is the net's only other pin. Rev B (task 9): U64 is gone, and with it
# OPTO_INTAN_SPARE1_ISO; PGOOD_D48 (the NI_5V power-good LED's node, R261 to D48) is new.
NI_ISLAND_NETS = (["BARCODE_NI", "EVT_STROBE_NI", "NI_5V", "NI_5V_FB_FILT", "NI_5V_FB_RAW",
                   "NI_GND", "PD1_COMP_NI", "PD2_COMP_NI", "PGOOD_D48", "RHS_STIM_OUT_NI",
                   "RWD_CMD_NI", "RWD_DLVR_NI", "STIM_TRIG_NI"]
                  + [f"EVT_D{k}_NI" for k in range(16)])
STAGE_04_COMPLETE = NI_ISLAND_NETS + ["ISO_5V_RTN", "OPTO_INTAN_SPARE2_OUT", "U63_VIN"]
# routing-brief §6: each output's via on its own line, in a window 1.475 to 1.725 mm outward of
# the pin's centre, away from the side line (rev A's 65.80 to 66.05 for pins at x 67.525;
# rev B, task 9, reads the pin; task 11: outward is east, the island's side of x = NI_X0)
J2_WINDOW = (1.725, 1.475)
LINE_TOL = 0.1                      # two grid cells, inside the pin's 0.6 mm pad

# The NI optocouplers' output pins (11-14 of U56-U61): {"U56.11": [net, x, y], ...}.
OPTO_OUTPUTS = r"""
import json, sys, pcbnew
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
out = {}
for fp in b.GetFootprints():
    if fp.GetReference() in ("U56", "U57", "U58", "U59", "U60", "U61"):
        for p in fp.Pads():
            if p.GetNumber() in ("11", "12", "13", "14"):
                q = p.GetPosition()
                out["%s.%s" % (fp.GetReference(), p.GetNumber())] = [
                    p.GetNetname(), round(mm(q.x), 4), round(mm(q.y), 4)]
print(json.dumps(out))
"""


def j2_escapes(root: Path, route: dict) -> dict:
    """Each NI optocoupler output's escape, from the route file: its F.Cu track out of the
    pin's outer (west) end along the pin's own line, and the via (if any) that track ends
    at. "On the pin's own line" is within LINE_TOL of the pin's centre, inside its 0.6 mm
    pad: the engine's 0.05 mm grid puts the pin at y 110.905 on the line y 110.85.
    {pin: (outer end x of the on-line track, via x or None, faults)}. Task 11: "outer" is
    away from the side line x = NI_X0 (east on the four-sided board: s = +1), read from
    check_breakout_placement."""
    pins = json.loads(kicad(OPTO_OUTPUTS, str(root / BOARD_PCB)).strip().splitlines()[-1])
    line = cbp_line(root, "U56")
    out = {}
    for key, (net, px, py) in sorted(pins.items()):
        s = 1 if px > line else -1
        segs = [(a, b) for t in route["tracks"] if t["net"] == net and t["layer"] == "F.Cu"
                for a, b in zip(t["pts"], t["pts"][1:])]
        faults = []
        win = sorted((px + s * J2_WINDOW[0], px + s * J2_WINDOW[1]))
        vias = [v for v in route["vias"] if v["net"] == net
                and -1.225 <= s * (v["at"][0] - px) <= 3.025 and abs(v["at"][1] - py) < 1.0]
        # the track that starts in the pad (its outer half, 0.975 mm out from the centre to
        # the centre: B-13)
        on_line = [(a, b) for a, b in segs if abs(a[1] - py) <= LINE_TOL
                   and abs(b[1] - py) <= LINE_TOL
                   and -1e-3 <= min(s * (a[0] - px), s * (b[0] - px)) <= 0.975]
        if not on_line:
            out[key] = (None, None, ["no F.Cu track leaves the pin on its own line"])
            continue
        outer = s * max(s * c[0] for a, b in on_line for c in (a, b))
        for v in vias:
            x, y = v["at"]
            if not (win[0] - 1e-3 <= x <= win[1] + 1e-3 and abs(y - py) <= LINE_TOL):
                faults.append(f"via at {v['at']} off the window")
        if s * (outer - px) < J2_WINDOW[1] - 1e-3:
            faults.append(f"the on-line track stops at x {outer}, short of the window")
        out[key] = (outer, vias[0]["at"][0] if vias else None, faults)
    return out


def cbp_line(root: Path, ref: str) -> float:
    """The barrier line `ref` straddles, from `root`'s check_breakout_placement."""
    sys.path.insert(0, str(root / "hardware" / "gen"))
    import importlib
    cbp = importlib.import_module("check_breakout_placement")
    return cbp.STRADDLER_LINE[ref][1]


# P-10 (fix round 1, M-1): the converter's +5V branch, walked on the outer layers from the
# pads it feeds (C155.1, C156.1, C161.1, L1.1) through +5V copper that touches (tracks,
# vias, pads and any outer-layer +5V pour, by shape overlap on a shared layer), never
# through an inner-layer plane. Prints the pads and vias it reaches.
P10_BRANCH = r"""
import json, sys, pcbnew
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
NET = "+5V"
OUTER = [b.GetLayerID("F.Cu"), b.GetLayerID("B.Cu")]
items = []
for t in b.GetTracks():
    if t.GetNetname() == NET:
        items.append(("via" if t.GetClass() == "PCB_VIA" else "track", t))
for p in b.GetPads():
    if p.GetNetname() == NET:
        items.append(("pad", p))
for z in b.Zones():
    if not z.GetIsRuleArea() and z.GetNetname() == NET:
        items.append(("zone", z))
def shape(kind, it, l):
    if kind == "zone":
        return pcbnew.SHAPE_POLY_SET(it.GetFilledPolysList(l)) if it.IsOnLayer(l) else None
    if not it.IsOnLayer(l):
        return None
    s = pcbnew.SHAPE_POLY_SET()
    it.TransformShapeToPolygon(s, l, 0, pcbnew.FromMM(0.001), pcbnew.ERROR_INSIDE)
    return s
polys = [{l: shape(k, it, l) for l in OUTER} for k, it in items]
def touch(i, j):
    for l in OUTER:
        a, c = polys[i][l], polys[j][l]
        if a is None or c is None or a.OutlineCount() == 0 or c.OutlineCount() == 0:
            continue
        x = a.CloneDropTriangulation()
        x.BooleanIntersection(c)
        if x.OutlineCount() > 0:
            return True
    return False
def key(it):
    return "%s.%s" % (it.GetParentFootprint().GetReference(), it.GetNumber())
start = [i for i, (k, it) in enumerate(items) if k == "pad" and key(it) in
         ("C155.1", "C156.1", "C161.1", "L1.1")]
seen, todo = set(start), list(start)
while todo:
    i = todo.pop()
    for j in range(len(items)):
        if j not in seen and touch(i, j):
            seen.add(j)
            todo.append(j)
out = {"pads": [], "vias": [], "zones": 0}
for i in sorted(seen):
    k, it = items[i]
    if k == "pad":
        out["pads"].append(key(it))
    elif k == "via":
        q = it.GetPosition()
        out["vias"].append([round(mm(q.x), 3), round(mm(q.y), 3)])
    elif k == "zone":
        out["zones"] += 1
out["pads"].sort(); out["vias"].sort()
print(json.dumps(out))
"""
P10_PADS = ["C155.1", "C156.1", "C161.1", "L1.1"]


def p10_vias(root: Path) -> list:
    """The converter's two plane vias: stage 4's fixed +5V vias (rev B, task 9: read from
    the route file rather than carried as rev A's coordinates)."""
    r = json.loads((root / "hardware" / "breakout" / "routes" / "stage-04.json").read_text())
    return sorted([round(f["via"]["at"][0], 3), round(f["via"]["at"][1], 3)]
                  for f in r["fixed"] if "via" in f and f["via"]["net"] == "+5V")


def p10_branch(root: Path) -> dict:
    return json.loads(kicad(P10_BRANCH, str(root / BOARD_PCB)).strip().splitlines()[-1])


def check_p10(root: Path) -> None:
    """P-10: "Take U63's +5V feed (to C161 and L1) from the +5V plane entry as its own
    branch, separate from the branch that feeds the optocoupler LED resistors." Reading
    (controller, R5 fix round 1): on a plane design, the converter's branch from the plane
    entry is its own plane vias. Its outer-layer copper reaches the +5V plane only through
    its own two vias (stage 4's fixed +5V vias) and joins no pad but its own four, so no LED resistor (nor
    anything else on +5V) shares it. Later copper elsewhere on +5V leaves this true."""
    got = p10_branch(root)
    assert got["pads"] == P10_PADS, got
    assert got["vias"] == p10_vias(root), got
    assert got["zones"] == 0, got


def in_b24_corner(c: dict, bx: float, by: float) -> bool:
    """Whether a route file's track or via has copper in B-24's corner {x > bx, y < by}
    (ni_island.b24_cut): any part of any segment, its half-width included, not only its
    vertices (fix round 1 of task 11); a via by its pad's radius."""
    if "at" in c:
        x, y = c["at"]
        return x + c["size"] / 2 > bx and y - c["size"] / 2 < by
    h = c["width"] / 2
    for (ax, ay), (qx, qy) in zip(c["pts"], c["pts"][1:]):
        lo, hi = 0.0, 1.0                    # the t in [0, 1] with x(t) > bx - h, y(t) < by + h
        for a, d, bound, above in ((ax, qx - ax, bx - h, True), (ay, qy - ay, by + h, False)):
            if abs(d) < 1e-12:
                if (a > bound) != above:
                    lo, hi = 1.0, 0.0
                continue
            t = (bound - a) / d
            if (d > 0) == above:
                lo = max(lo, t)
            else:
                hi = min(hi, t)
        if lo < hi:
            return True
    return False


def test_b24_corner_control():
    """in_b24_corner's control: a segment through the corner with both ends outside it, a
    track whose edge alone enters, and a via whose pad alone enters are caught; copper
    clear of it is not."""
    bx, by = 10.0, 5.0
    t = lambda *pts, w=0.2: {"width": w, "pts": [list(q) for q in pts]}   # noqa: E731
    assert in_b24_corner(t((9.0, 3.0), (12.0, 6.0)), bx, by)      # crosses the corner
    assert in_b24_corner(t((9.95, 0.0), (9.95, 4.0)), bx, by)     # its edge, 0.05 west
    assert in_b24_corner({"at": [9.8, 6.0], "size": 0.6}, bx, by) is False
    assert in_b24_corner({"at": [9.8, 5.2], "size": 0.6}, bx, by)
    assert not in_b24_corner(t((9.0, 3.0), (9.0, 8.0), (12.0, 8.0)), bx, by)
    assert not in_b24_corner(t((8.0, 6.0), (11.0, 9.0)), bx, by)


def check_stage_04(root: Path, tmp: Path, waive: str) -> None:
    """Stage 4's acceptance (task R5), on `root`'s board as built through any later stage."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(4, root)
    assert sorted(mod.DUE) == sorted(STAGE_04_DUE)
    route = json.loads((routes / "stage-04.json").read_text())
    assert route["complete"] == sorted(STAGE_04_COMPLETE)
    assert sorted(route["due"]) == sorted(STAGE_04_DUE)
    assert not route["zones"]                   # the NI planes are stage 2's (Notes from R3)
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    # task 11: routed on the four-sided board as placed now; no island copper in B-24's
    # corner (ruling 184 (a), (c))
    check_routed_on_placement(root, 4)
    sys.path.insert(0, str(root / "hardware" / "gen"))
    from hardware.gen.route.stages import ni_island
    bx, by = ni_island.b24_cut()
    # signal on In2.Cu only under J45, to ruling 15's depth beyond its row nearest the island
    # (rev A's y >= 226 against its row at 229.185: 3.185 mm), where N-13 leaves no outer-layer
    # way out. The depth is the stage's own (ni_island's in2_lim, from TUNED["in2_depth"]), not
    # retyped: task 11's controller ruling; this test's 3.0 predated task 11. J45's pin 1 is on
    # that row, and the island is south of it
    j45_y = pad_centre(root, "J45", "1")[1]
    depth = ni_island.TUNED["in2_depth"]
    assert depth == 3.185                       # ruling 15
    inner = [t for t in cu if t["layer"] not in ("F.Cu", "B.Cu")]
    assert all(t["layer"] == "In2.Cu" and max(q[1] for q in t["pts"]) <= j45_y + depth + 1e-6
               for t in inner), inner
    ni = set(NI_ISLAND_NETS)
    inside = [c for c in cu + vias if c["net"] in ni and in_b24_corner(c, bx, by)]
    assert not inside, ("NI copper in B-24's corner", inside)
    # P-8: U63_VIN is F.Cu track only, no via
    assert {t["layer"] for t in cu if t["net"] == "U63_VIN"} == {"F.Cu"}
    assert not [v for v in vias if v["net"] == "U63_VIN"]
    # the contract: nothing of stage 4's lost from the union over the stages built
    assert set(STAGE_04_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(STAGE_04_COMPLETE) <= set((routes / "complete.nets").read_text().split())
    assert nets <= set((routes / "touched.nets").read_text().split())
    code, js, stdout = judge_board(root, tmp / "judge04.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    for d in STAGE_04_DUE:
        cid, _, key = d.partition("/")
        if key:
            got = [cl["status"] for cl in checks[cid]["clauses"] if cl["key"] == d]
            assert got == ["PASS"], (d, checks[cid])
        else:
            assert checks[cid]["status"] == "PASS", (d, checks[cid])
    # B-13 whole: both of C162's shortest traces, the outer ends, pad 2 off the plane
    assert {cl["key"]: cl["status"] for cl in checks["B-13"]["clauses"]} == {
        "B-13/c162-1": "PASS", "B-13/c162-2": "PASS", "B-13/outer-end": "PASS",
        "B-13/pad2": "PASS"}, checks["B-13"]
    # the row's bounds: vias in pads 0 (N-16, both clauses), and every NI opto output by
    # its J2 window (routing-brief §6)
    assert {cl["key"]: cl["status"] for cl in checks["N-16"]["clauses"]} == {
        "N-16/in-pad": "PASS", "N-16/web": "PASS"}, checks["N-16"]
    esc = j2_escapes(root, route)
    assert len(esc) == 24, esc
    bad = {k: v for k, v in esc.items() if v[2]}
    assert not bad, bad
    # P-10 (fix round 1): the converter's +5V branch is its own, to its own two plane vias
    check_p10(root)


def test_stage_04_barrier_parts(tmp_path):
    """Task R5, routing-brief §3 step 4: the parts on the barriers. The NI island whole
    (NiIsland, task R1d's, on stage 2's planes), and on the Intan line U63's input loop and
    secondary return (P-7 to P-10, G-6), C162 (B-13), C9 at U2's primary (P-3), and U64's and
    U65's bypasses (K-35), pull-ups and output escapes. The judge must PASS the R5 row's
    column (B-13, B-13-ALL, K-35/joined, P-8); no via in a pad; every NI output by its J2
    window; the converter's +5V branch reaches the plane only by its own two vias (P-10, read
    as its own plane vias: R5 fix round 1). Judged on the committed board as built through
    its latest stage, with that stage's waiver."""
    check_stage_04(REPO, tmp_path, stage_waiver(built_through()))


def test_stage_04_p10_sees_a_shared_branch(full, tmp_path):
    """The negative control for P-10's walk: a probe stage 99 lays one +5V F.Cu track from
    an LED resistor's +5V pad (rev A's R181.1, U65.7's; rev B's R173.1, U65.5's, task 9) to
    the converter's lower plane via. The walk must reach the resistor's pad, and check_p10
    refuse it."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    tree = tmp_path / "wt"
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns("__pycache__"))
    led = {"net": "+5V", "layer": "F.Cu", "width": 0.4,
           "pts": [list(pad_centre(tree, "R173", "1")), p10_vias(tree)[-1]]}
    write_stage(tree, 99, complete=[], tracks=[led])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "R173.1" in p10_branch(tree)["pads"]
    with pytest.raises(AssertionError):
        check_p10(tree)


# ---- stage 5 (task R6): the Intan supply chain ----------------------------------------------
STAGE_05_DUE = ["P-5", "P-5/no-via", "P-8"]
# the nets stage 5 finishes: U2's secondary through both pi filters (P-4), the LDOs' FB and
# NR/SS nets (P-5), and the ISO_PWR plane nets whose far branches it routes (N-5; Notes from
# R3). INTAN_GND (P-6's vias, the ground pads) is touched, not complete.
# Rev B (ruling 89): U4 is the ADP7182, whose ADJ divider and NR pair are U4_ADJ and U4_NR.
STAGE_05_COMPLETE = ["ISO_5V", "ISO_N12", "ISO_N15_FILT", "ISO_N15_RAW", "ISO_P12",
                     "ISO_P15_FILT", "ISO_P15_RAW", "U3_FB", "U3_NRSS", "U4_ADJ", "U4_NR"]
STAGE_05_TOUCHED = STAGE_05_COMPLETE + ["INTAN_GND"]
ISO_PWR = ("ISO_P15_RAW", "ISO_N15_RAW", "ISO_P15_FILT", "ISO_N15_FILT", "ISO_P12",
           "ISO_N12", "ISO_5V", "ISO_5V_RTN", "U63_VIN")
N12_POS, N12_NEG = ("ISO_P15_RAW", "ISO_P15_FILT"), ("ISO_N15_RAW", "ISO_N15_FILT")

# P-6 (ruling of R3 fix round 1): "No other net's copper passes under either part", on all
# four layers, "other net" being any net that is not one of the part's own. For U3 and U4:
# every track, via, other footprint's pad and zone fill whose copper overlaps the part's
# courtyard (F.CrtYd), per copper layer, with its net; the nets each plane layer's fill there
# carries; and the vias whose centre lies in pad 9, with whether each sits in an In1.Cu
# INTAN_GND fill. Reads the board's stored fills (the driver's ordered fill). Prints JSON.
P6_UNDER = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
def shape(it, l):
    s = pcbnew.SHAPE_POLY_SET()
    it.TransformShapeToPolygon(s, l, 0, pcbnew.FromMM(0.001), pcbnew.ERROR_INSIDE)
    return s
def hit(a, c):
    x = a.CloneDropTriangulation()
    x.BooleanIntersection(c)
    return x.OutlineCount() > 0 and x.Area() > 0
out = {}
for ref in ("U3", "U4"):
    fp = b.FindFootprintByReference(ref)
    cy = pcbnew.SHAPE_POLY_SET(fp.GetCourtyard(pcbnew.F_CrtYd))
    # the part's own nets: its pads' nets, not '' (the paste-only pads have no net; R6 fix
    # round 1, M-4: with '' counted as its own, copper with no net would pass under it)
    own = sorted({p.GetNetname() for p in fp.Pads() if p.GetNetname()})
    bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    items, fills = [], {}
    for lname in LAYERS:
        l = b.GetLayerID(lname)
        for t in b.GetTracks():
            if t.IsOnLayer(l) and t.GetBoundingBox().Intersects(bb) and hit(shape(t, l), cy):
                items.append([lname, "via" if t.GetClass() == "PCB_VIA" else "track",
                              t.GetNetname()])
        for p in b.GetPads():
            if p.GetParentFootprint().GetReference() != ref and p.IsOnLayer(l) and \
                    p.GetBoundingBox().Intersects(bb) and hit(shape(p, l), cy):
                items.append([lname, "pad", p.GetNetname()])
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(l):
                continue
            f = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(l))
            if f.OutlineCount() and hit(f, cy):
                items.append([lname, "fill", z.GetNetname()])
                fills.setdefault(lname, []).append(z.GetNetname())
    pad9 = [p for p in fp.Pads() if p.GetNumber() == "9"]
    if not pad9:      # rev B's U4, the ADP7182 (ruling 89), has no PowerPAD
        out[ref] = {"own": own, "items": sorted(items), "fills": {k: sorted(set(v)) for k, v
                    in fills.items()}, "pad9_vias": None}
        continue
    p9 = shape(pad9[0], b.GetLayerID("F.Cu"))
    gnd = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "INTAN_GND"
           and z.IsOnLayer(b.GetLayerID("In1.Cu"))]
    vias = []
    for v in b.GetTracks():
        if v.GetClass() == "PCB_VIA" and p9.Contains(v.GetPosition()):
            plane = any(pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(b.GetLayerID("In1.Cu")))
                        .Contains(v.GetPosition()) for z in gnd)
            vias.append([v.GetNetname(), round(pcbnew.ToMM(v.GetPosition().x), 3),
                         round(pcbnew.ToMM(v.GetPosition().y), 3), plane])
    out[ref] = {"own": own, "items": sorted(items), "fills": {k: sorted(set(v)) for k, v
                in fills.items()}, "pad9_vias": sorted(vias)}
print(json.dumps(out))
"""

# N-12: the least distance on each outer layer between the copper (tracks, vias, pads and
# fills) of the +15 V nets and that of the -15 V nets, from outline vertices to outline
# edges (copper outlines to 1 um). Prints {layer: mm}.
N12_GAP = r"""
import json, math, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
POS, NEG = set(sys.argv[2].split(",")), set(sys.argv[3].split(","))
def outlines(nets, l):
    polys = []
    items = [t for t in b.GetTracks() if t.GetNetname() in nets and t.IsOnLayer(l)]
    items += [p for p in b.GetPads() if p.GetNetname() in nets and p.IsOnLayer(l)]
    for it in items:
        s = pcbnew.SHAPE_POLY_SET()
        it.TransformShapeToPolygon(s, l, 0, pcbnew.FromMM(0.001), pcbnew.ERROR_INSIDE)
        polys.append(s)
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() in nets and z.IsOnLayer(l):
            polys.append(pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(l)))
    out = []
    for s in polys:
        for k in range(s.OutlineCount()):
            c = s.COutline(k)
            out.append([(pcbnew.ToMM(c.CPoint(j).x), pcbnew.ToMM(c.CPoint(j).y))
                        for j in range(c.PointCount())])
    return out
def seg(p, a, q):
    vx, vy = q[0] - a[0], q[1] - a[1]
    ll = vx * vx + vy * vy
    t = 0 if ll == 0 else max(0, min(1, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / ll))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)
def gap(A, B):
    best = 1e9
    for P, Q in ((A, B), (B, A)):
        for pa in P:
            xs = [q[0] for q in pa]; ys = [q[1] for q in pa]
            for pb in Q:
                bx = [q[0] for q in pb]; by = [q[1] for q in pb]
                if min(xs) - max(bx) > best or min(bx) - max(xs) > best or \
                        min(ys) - max(by) > best or min(by) - max(ys) > best:
                    continue
                for p in pa:
                    for j in range(len(pb)):
                        best = min(best, seg(p, pb[j], pb[(j + 1) % len(pb)]))
    return round(best, 3)
out = {}
for name in ("F.Cu", "B.Cu"):
    l = b.GetLayerID(name)
    out[name] = gap(outlines(POS, l), outlines(NEG, l))
print(json.dumps(out))
"""

# Every track on the board: net, layer, width and length, for the class widths. Prints JSON.
ALL_TRACKS = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
print(json.dumps([[t.GetNetname(), b.GetLayerName(t.GetLayer()),
                   round(pcbnew.ToMM(t.GetWidth()), 4), round(pcbnew.ToMM(t.GetLength()), 4)]
                  for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]))
"""


def p6_under(root: Path) -> dict:
    return json.loads(kicad(P6_UNDER, str(root / BOARD_PCB)).strip().splitlines()[-1])


def check_p6(root: Path) -> dict:
    """P-6 on the board: four vias under each pad 9, each in the In1.Cu INTAN_GND fill, and
    under each part's courtyard no copper, on any of the four layers, of a net that is not
    one of the part's own (ruling, R3 fix round 1). Rev B (ruling 89): U4, the ADP7182, has
    no pad 9; U3's must have its vias, and the courtyard reading holds for both. Returns the
    reading."""
    got = p6_under(root)
    assert got["U3"]["pad9_vias"] is not None and got["U4"]["pad9_vias"] is None, got
    for ref, r in got.items():
        if r["pad9_vias"] is None:
            r = dict(r, pad9_vias=[])
        else:
            assert len(r["pad9_vias"]) >= 4, (ref, r["pad9_vias"])
        assert all(v[0] == "INTAN_GND" and v[3] for v in r["pad9_vias"]), (ref, r["pad9_vias"])
        foreign = [i for i in r["items"] if i[2] not in r["own"]]
        assert not foreign, (ref, foreign)
        assert r["fills"].get("In1.Cu") == ["INTAN_GND"], (ref, r["fills"])
    assert got["U3"]["fills"].get("In4.Cu") == ["ISO_P12"], got["U3"]["fills"]
    assert got["U4"]["fills"].get("In4.Cu") == ["ISO_N12"], got["U4"]["fills"]
    return got


def n12_gap(root: Path) -> dict:
    return json.loads(kicad(N12_GAP, str(root / BOARD_PCB), ",".join(N12_POS),
                            ",".join(N12_NEG)).strip().splitlines()[-1])


def check_stage_05(root: Path, tmp: Path, waive: str) -> None:
    """Stage 5's acceptance (task R6), on `root`'s board as built through any later stage."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(5, root)
    assert sorted(mod.DUE) == sorted(STAGE_05_DUE)
    route = json.loads((routes / "stage-05.json").read_text())
    assert route["complete"] == sorted(STAGE_05_COMPLETE)
    assert sorted(route["due"]) == sorted(STAGE_05_DUE)
    assert not route["zones"]                   # every plane is stage 2's
    # task 11: routed on the four-sided board as placed now
    check_routed_on_placement(root, 5)
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    assert nets == set(STAGE_05_TOUCHED), sorted(nets)
    # no signal on a plane layer; P-8 kept (no U63_VIN copper here at all)
    assert all(t["layer"] in ("F.Cu", "B.Cu") for t in cu)
    assert "U63_VIN" not in nets
    # N-5: every ISO_PWR track of this stage 0.5 mm, none narrower than its class (so S-5's
    # 0.15 mm courtyard relaxation is never used: no U3/U4 pad needed it)
    assert all(t["width"] >= 0.5 - 1e-9 for t in cu if t["net"] in ISO_PWR), \
        [t for t in cu if t["net"] in ISO_PWR and t["width"] < 0.5 - 1e-9]
    assert all(t["width"] >= 0.2 - 1e-9 for t in cu)
    # the contract: nothing of stage 5's lost from the union over the stages built
    assert set(STAGE_05_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(STAGE_05_COMPLETE) <= set((routes / "complete.nets").read_text().split())
    assert set(STAGE_05_TOUCHED) <= set((routes / "touched.nets").read_text().split())
    code, js, stdout = judge_board(root, tmp / "judge05.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    for d in STAGE_05_DUE:
        cid, _, key = d.partition("/")
        if key:
            got = [cl["status"] for cl in checks[cid]["clauses"] if cl["key"] == d]
            assert got == ["PASS"], (d, checks[cid])
        else:
            assert checks[cid]["status"] == "PASS", (d, checks[cid])
    # P-5 whole: pin 7 bare, FB and NR/SS short (SHORT, on complete nets), the capacitors and
    # the FB/NR parts at the pins, and (R6 fix round 1) each input and output capacitor
    # joined to its IN or OUT pin with no via, on all six: C11, C14, C15 (U3), C17, C20, C21
    # (U4); C15 and C21, the 100 nF output capacitors, were added in R7 fix round 1 (N-2)
    assert {cl["status"] for cl in checks["P-5"]["clauses"]} == {"PASS"}, checks["P-5"]
    assert any(cl["key"] == "P-5/short" for cl in checks["P-5"]["clauses"]), checks["P-5"]
    nv = [cl for cl in checks["P-5"]["clauses"] if cl["key"] == "P-5/no-via"]
    assert len(nv) == 1 and len(nv[0]["evidence"]) == 6, nv
    assert {e.split()[0] for e in nv[0]["evidence"]} == \
        {"C11.1", "C14.1", "C15.1", "C17.1", "C20.1", "C21.1"}, nv
    assert all("mm of track, no via" in e for e in nv[0]["evidence"]), nv
    # every ISO_PWR track on the board 0.5 mm or wider (N-5)
    tracks = json.loads(kicad(ALL_TRACKS, str(root / BOARD_PCB)).strip().splitlines()[-1])
    narrow = [t for t in tracks if t[0] in ISO_PWR and t[2] < 0.5 - 1e-9]
    assert not narrow, narrow
    # the row's bound: P-6's vias under U3/U4 pad 9, in the L2 INTAN_GND plane, and no other
    # net's copper under either part on any layer
    check_p6(root)
    # N-12: 0.6 mm on the outer layers between the +15 V and -15 V nets
    gap = n12_gap(root)
    assert gap["F.Cu"] >= 0.6 - 1e-3 and gap["B.Cu"] >= 0.6 - 1e-3, gap


def test_stage_05_intan_supply(tmp_path):
    """Task R6, routing-brief §3 step 5: the Intan supply chain. U2's secondary through the
    two pi filters to U3 and U4 in line (P-4), the LDOs' FB and NR/SS parts on short traces
    and pin 7 bare (P-5), each PowerPAD soldered to INTAN_GND and tied to the L2 plane by
    vias under the pad with no other net's copper under either part on any layer (P-6), and
    the ISO_PWR branches stage 2's planes do not reach (N-5), N-12 between the +-15 V nets.
    The judge must PASS the R6 row's column (P-5, P-8). Judged on the committed board as
    built through its latest stage, with that stage's waiver."""
    check_stage_05(REPO, tmp_path, stage_waiver(built_through()))


def test_stage_05_p6_sees_foreign_copper(full, tmp_path):
    """The negative control for P-6's four-layer check: a probe stage 99 lays one B.Cu track
    of a net that is not U3's (BARCODE_HB_LED, complete declared empty) across U3's
    courtyard. check_p6 must refuse it."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    tree = tmp_path / "wt"
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns("__pycache__"))
    x, y = pad_centre(tree, "U3", "9")       # rev B (task 9): across pad 9, from the pad
    # task 11: from 1.2 mm north of pad 9's centre, not 2.0. U3 turned, and stage 5's B.Cu
    # ISO_P15_FILT run under its pin row at y - 2.08 now lies across the old start; the
    # built board carried the probe on that net, and the control saw nothing foreign
    probe = {"net": NET, "layer": "B.Cu", "width": 0.2,
             "pts": [[x + 1.0, y - 1.2], [x + 1.0, y + 2.6]]}
    write_stage(tree, 99, complete=[], tracks=[probe])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    got = p6_under(tree)
    assert ["B.Cu", "track", NET] in got["U3"]["items"], got["U3"]
    with pytest.raises(AssertionError):
        check_p6(tree)


def test_stage_05_p6_sees_copper_with_no_net(full, tmp_path):
    """The negative control for M-4 (R6 fix round 1): a probe stage 99 lays one B.Cu track
    with no net across U4's courtyard. The part's paste-only pads have no net either, and
    check_p6 once counted '' among the part's own nets; it must refuse this track."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    tree = tmp_path / "wt"
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns("__pycache__"))
    # task 11: U4 turned, its pin rows east-west. Rev B's probe, between pins 2 and 5, now
    # runs through U4.1's plane via (INTAN_GND, between the rows), and the built board
    # carried it on that net. Under pins 3 and 4 instead, from row to row on B.Cu
    (x0, y3), (_, y4) = pad_centre(tree, "U4", "3"), pad_centre(tree, "U4", "4")
    probe = {"net": "", "layer": "B.Cu", "width": 0.2,
             "pts": [[x0, min(y3, y4) - 0.5], [x0, max(y3, y4) + 0.5]]}
    write_stage(tree, 99, complete=[], tracks=[probe])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    got = p6_under(tree)
    assert ["B.Cu", "track", ""] in got["U4"]["items"], got["U4"]
    assert "" not in got["U4"]["own"], got["U4"]["own"]
    with pytest.raises(AssertionError):
        check_p6(tree)


# ---- stage 6 (task R7): the barcode family ---------------------------------------------------
STAGE_06_DUE = ["K-2", "K-4"]
# constraints.md §5.1's family, as the judge reads K-2 (fix round 1 of R2; ruling 158 (c)):
# every net named BARCODE_* or CAM_SYNC_*, 27 on the fiber board (task 11: the camera PC's,
# the eye tracker's and the MCU's copies joined rev B's 21). BARCODE_NI is stage 4's (the NI
# island, R5); stage 6 completes the other 26, BARCODE_INTAN extended from stage 4's copper.
BARCODE_FAMILY = sorted([
    "BARCODE_RAW", "BARCODE_BUF", "BARCODE_INTAN_BUF", "BARCODE_PI", "BARCODE_HB",
    "BARCODE_HB_LED", "BARCODE_NI", "BARCODE_NI_LEDA", "BARCODE_INTAN", "BARCODE_INTAN_LEDA",
    "BARCODE_INTAN_BNC", "CAM_SYNC_EYE", "CAM_SYNC_EYE_BUF", "CAM_SYNC_BEH1",
    "CAM_SYNC_BEH1_BUF", "CAM_SYNC_BEH2", "CAM_SYNC_BEH2_BUF", "CAM_SYNC_BEH3",
    "CAM_SYNC_BEH3_BUF", "CAM_SYNC_BEH4", "CAM_SYNC_BEH4_BUF",
    "BARCODE_CAM", "BARCODE_CAM_BUF", "BARCODE_EYE_BUF", "BARCODE_MCU", "BARCODE_MCU_BUF",
    "BARCODE_MCU_IN"])
STAGE_06_COMPLETE = [n for n in BARCODE_FAMILY if n != "BARCODE_NI"]
BARCODE_BOUND = 1.5                 # the R7 row: each barcode net at most 1.5 x its MST
# Ruling 186: CAM_SYNC_BEH1_BUF (U15 pin 16 to R199.1), whose resistor stands on pin 11's
# row, runs round U15's body, about 9.3 mm against a 4.4 mm MST; held to this instead.
BARCODE_BOUND_EXCEPT = {"CAM_SYNC_BEH1_BUF": 2.2}

# Every net's routed track length (KiCad's own, segments only) and its pads' positions, for
# the nets named in argv[2] (comma-separated). Prints JSON {net: [length_mm, [[x, y], ...]]}.
NET_LENGTHS = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
want = set(sys.argv[2].split(","))
out = {n: [0.0, []] for n in want}
for t in b.GetTracks():
    if t.GetClass() == "PCB_TRACK" and t.GetNetname() in want:
        out[t.GetNetname()][0] += pcbnew.ToMM(t.GetLength())
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() in want:
            q = p.GetPosition()
            out[p.GetNetname()][1].append([pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)])
print(json.dumps(out))
"""


def barcode_lengths(root: Path) -> dict:
    """Each barcode-family net's routed length against its octilinear MST (the judge's own
    mst_length, SHORT's lower bound): {net: (length, mst, ratio)}."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import judge_layout as jl
    got = json.loads(kicad(NET_LENGTHS, str(root / BOARD_PCB),
                           ",".join(BARCODE_FAMILY)).strip().splitlines()[-1])
    out = {}
    for n, (length, pads) in got.items():
        m = jl.mst_length([tuple(p) for p in pads])
        out[n] = (round(length, 2), round(m, 2), round(length / m, 3) if m else None)
    return out


def check_stage_06(root: Path, tmp: Path, waive: str) -> dict:
    """Stage 6's acceptance (task R7), on `root`'s board as built through any later stage.
    Returns the lengths."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(6, root)
    assert sorted(mod.DUE) == sorted(STAGE_06_DUE)
    route = json.loads((routes / "stage-06.json").read_text())
    assert route["complete"] == STAGE_06_COMPLETE
    assert sorted(route["due"]) == sorted(STAGE_06_DUE)
    assert not route["zones"]
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    assert nets == set(STAGE_06_COMPLETE), sorted(nets)
    # outer layers only (no inner-layer signal: R1d's target, met), and no narrower track
    assert all(t["layer"] in ("F.Cu", "B.Cu") for t in cu)
    assert all(t["width"] >= 0.2 - 1e-9 for t in cu)
    # the contract: nothing of stage 6's lost from the union over the stages built
    assert set(STAGE_06_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(BARCODE_FAMILY) <= set((routes / "complete.nets").read_text().split())
    assert set(BARCODE_FAMILY) <= set((routes / "touched.nets").read_text().split())
    code, js, stdout = judge_board(root, tmp / "judge06.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    for d in STAGE_06_DUE:
        assert checks[d]["status"] == "PASS", (d, checks[d])
    # K-2: all 27 nets judged, no copper in AGND
    k2 = {cl["key"]: cl for cl in checks["K-2"]["clauses"]}
    assert k2["K-2/agnd"]["status"] == "PASS", k2
    assert any("27 nets checked" in e for e in k2["K-2/agnd"]["evidence"]), k2
    # K-4: all three clauses judged and PASS, SHORT on the three isolated nets
    k4 = {cl["key"]: cl for cl in checks["K-4"]["clauses"]}
    assert sorted(k4) == ["K-4/clear", "K-4/island", "K-4/short"], sorted(k4)
    assert {cl["status"] for cl in k4.values()} == {"PASS"}, k4
    short = " ".join(k4["K-4/short"]["evidence"])
    for n in ("BARCODE_NI", "BARCODE_INTAN", "BARCODE_INTAN_BNC"):
        assert f"{n}:" in short, short
    # the row's bound: every barcode-family net at most 1.5 x its MST
    lengths = barcode_lengths(root)
    over = {n: v for n, v in lengths.items()
            if v[2] is None or v[2] > BARCODE_BOUND_EXCEPT.get(n, BARCODE_BOUND) + 1e-9}
    assert not over, over
    return lengths


def test_stage_06_barcode(tmp_path):
    """Task R7, routing-brief §3 step 6: the barcode family (K-1 to K-10), inside its strip
    in DGND and its two islands, before the rest of the digital nets. Every BARCODE_* and
    CAM_SYNC_* net is complete; none has copper in, over or under AGND (K-2); the isolated
    nets stay in their islands, short, and the Intan one clear of INTAN_AO* and the INA105s
    (K-4); each barcode net is at most 1.5 x its MST (the row's bound). The judge must PASS
    the R7 row's column (K-2, K-4). Judged on the committed board as built through its
    latest stage, with that stage's waiver."""
    check_stage_06(REPO, tmp_path, stage_waiver(built_through()))


def _u78_escapes_through(through: int, extra=()) -> dict:
    """Every U78 pad on a net of two or more pads with no copper of its own net ending in it,
    on the committed board through stage `through`, with `extra` vias ((net, (x, y))) added:
    {pad: True if it reaches a via site by an F.Cu stub of at most 5 mm (escape.escapes: the
    grid search, or escape.fanout's exact first step out of a 0.4 mm pitch pad; a rail pad,
    +3V3_FIB or +1V1_FIB, at its own 0.2 mm width, escape.probe_width)}."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.grid import Grid
    from hardware.gen.route.rules import Rules
    from hardware.gen.route.stage import RouteResult
    from hardware.gen.route.stages import escape
    pl = placement(REPO)
    obs = pl.obstacles
    outer = obs["outline"]["outer"]
    rules = Rules.load(pl.dir)
    g = Grid((min(q[0] for q in outer), min(q[1] for q in outer),
              max(q[0] for q in outer), max(q[1] for q in outer)), rules=rules)
    g.add_obstacles(obs)
    ends = []
    for f in sorted((REPO / "hardware" / "breakout" / "routes").glob("stage-*.json")):
        if int(f.stem.split("-")[1]) <= through:
            r = RouteResult.from_json(f.read_text())
            g.add_copper(r)
            d = r.as_dict()
            for t in d["tracks"] + [x["track"] for x in d["fixed"] if "track" in x]:
                ends += [(t["net"], t["pts"][0]), (t["net"], t["pts"][-1])]
            for v in d["vias"] + [x["via"] for x in d["fixed"] if "via" in x]:
                ends.append((v["net"], v["at"]))
    if extra:
        r = RouteResult()
        for net, at in extra:
            r.add_via(net, at, *rules.via)
        g.add_copper(r)
    count = collections.Counter(p.net for p in g.pads)
    out = {}
    for p in g.pads:
        if p.ref != "U78" or not p.smd or count[p.net] < 2:
            continue
        if any(n == p.net and escape._inside(q[0], q[1], list(p.polygon)) for n, q in ends):
            continue
        out[p.key] = escape.escapes(g, p)
    return out


def test_stage_06_u78_keeps_its_escapes():
    """Fix round 1 (task 11 batch 2), ruling 186 (c) as amended: stage 6's BARCODE_MCU escape
    leaves every other U78 pad its way out. Before stage 6 every pad probed has one; after it
    every pad but U78.36 (BARCODE_MCU's own) still has. The first cut left pin 36 by its outer
    end and dropped to a via on pin 34's row, 0.6 mm out, walling pins 33 to 35; the negative
    control puts another net's via there and sees pin 34 walled."""
    if built_through() < 6:
        pytest.skip("stage 6 is not built")
    before = _u78_escapes_through(5)
    assert "U78.36" in before and "U78.34" in before
    assert all(before.values()), sorted(k for k, v in before.items() if not v)
    after = _u78_escapes_through(6)
    assert "U78.36" not in after
    assert set(after) == set(before) - {"U78.36"}
    assert all(after.values()), sorted(k for k, v in after.items() if not v)
    walled = _u78_escapes_through(6, [("BARCODE_MCU", (216.45, 196.6))])
    assert walled["U78.34"] is False, walled


def test_probe_width_necks_only_the_listed_pads():
    """Controller's minor (stage 06 re-review): escape.probe_width probes a pad at its own width
    only for NECKED (U78's +3V3_FIB and +1V1_FIB pads, pending stage 12's neck ruling). The
    control: an unlisted pad narrower than its net's track is still probed at the track's
    width, and a listed pad's net on another part is too."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.rules import Rules
    from hardware.gen.route.stage import Pad
    from hardware.gen.route.stages import escape
    rules = Rules.load(placement(REPO).dir)
    g = SimpleNamespace(rules=rules)
    poly = ((0.0, 0.0), (0.8, 0.0), (0.8, 0.2), (0.0, 0.2))
    rail = rules.width("+3V3_FIB")
    assert rail > 0.2 + 1e-9
    assert escape.probe_width(g, Pad("U78", "38", "+3V3_FIB", ("F.Cu",), True, (0.4, 0.1),
                                     poly)) == 0.2
    assert escape.probe_width(g, Pad("U99", "1", "+3V3_FIB", ("F.Cu",), True, (0.4, 0.1),
                                     poly)) == rail
    assert escape.probe_width(g, Pad("U78", "36", "BARCODE_MCU", ("F.Cu",), True, (0.4, 0.1),
                                     poly)) == rules.width("BARCODE_MCU")


def _turned(placed_mod, ref: str, how: str):
    """placed.at and placed.box with footprint `ref`'s pads turned 180 degrees about its
    pads' centre ("turn") or moved 1 mm north ("north")."""
    at0, box0 = placed_mod.at, placed_mod.box
    keys = {k for k in placed_mod._board()["pads"] if k.split(".")[0] == ref}
    pts = [at0(k) for k in keys]
    cx = sum(q[0] for q in pts) / len(pts)
    cy = sum(q[1] for q in pts) / len(pts)

    def at(key):
        x, y = at0(key)
        if key not in keys:
            return (x, y)
        return (2 * cx - x, 2 * cy - y) if how == "turn" else (x, y - 1.0)

    def box(key):
        x0, y0, x1, y1 = box0(key)
        if key not in keys:
            return (x0, y0, x1, y1)
        if how == "turn":
            return (2 * cx - x1, 2 * cy - y1, 2 * cx - x0, 2 * cy - y0)
        return (x0, y0 - 1.0, x1, y1 - 1.0)
    return at, box


@pytest.mark.parametrize("ref, how", [("U15", "turn"), ("U74", "turn"), ("R199", "north"),
                                      ("U78", "turn")])
def test_stage_06_arrangement_sees_a_moved_part(monkeypatch, ref, how):
    """Fix round 1 (task 11 batch 2): stage 6's arrangement() holds the part arrangement its
    hand-planned pieces were planned for. It passes on the placed board, and raises when
    U15, U74 or U78 is turned 180 degrees or R199 moved 1 mm north (off pin 11's row)."""
    mod = stage_module(6, REPO)
    mod.arrangement()
    at, box = _turned(mod.placed, ref, how)
    monkeypatch.setattr(mod.placed, "at", at)
    monkeypatch.setattr(mod.placed, "box", box)
    with pytest.raises(AssertionError):
        mod.arrangement()


# ---- stage 7 (task R8; rev B fiber, task 11 batch 2b): the split crossings ----------------
STAGE_07_DUE = ["G-10/foreign", "G-10/once", "G-10/stretch", "G-10/each-pkg", "B-16", "B-18"]
# the two G-11 nets that cross with stage 10's recorded copper (hub2.py, ruling 200)
CROSS_AT_10 = {"A_PULSE_NI", "A_BREATH_NI"}


def g10_waits(checks: dict, through: int) -> None:
    """G-10 on a board built through `through` (ruling 200 (j)). From stage 10 on every clause is judged and PASS. Before it,
    "every G-11 net crosses" and "one corridor" wait, for A_PULSE_NI and A_BREATH_NI and no other net: the judge knows the two and
    fails on any other from stage 7 on (task 5k's review, m-1); the tests of stages 7, 8 and 9 read its line too."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import judge_layout as jl
    g10 = {cl["key"]: cl for cl in checks["G-10"]["clauses"]}
    assert sorted(g10) == ["G-10/all-cross", "G-10/corridor", "G-10/each-pkg", "G-10/foreign",
                           "G-10/once", "G-10/stretch"], sorted(g10)
    assert CROSS_AT_10 <= set(jl.G11_NETS) and jl.CROSS_AT_10 == CROSS_AT_10
    whole, corridor = g10.pop("G-10/all-cross"), g10.pop("G-10/corridor")
    assert {cl["status"] for cl in g10.values()} == {"PASS"}, g10
    if through >= 10:
        assert whole["status"] == corridor["status"] == "PASS", (whole, corridor)
        assert f"all {len(jl.G11_NETS)} G-11 nets on the board cross" in whole["evidence"], whole
        return
    assert whole["status"] == "PENDING" and f"2 G-11 net(s) do not cross: {', '.join(sorted(CROSS_AT_10))}" in whole["evidence"], \
        f"G-10/all-cross waits for other nets than {sorted(CROSS_AT_10)}: {whole}"
    assert corridor["status"] == "PENDING" and not [e for e in corridor["evidence"] if e.startswith("gap of")], corridor
# Rev B (task 9): no mux bank (ruling 83), so no address lines and no MUX_OUTn; the B-17
# signals are U32's two buffer outputs into U39 and U41 (ruling 83)
B17_SIGNALS = ["A_PD1_NI_BUF", "A_PD2_NI_BUF"]
# Rev B fiber (task 11 batch 2b): the panel's three analog inputs (J59's A_ACC_CAM, J45's
# lever and button) and the pairs, laid whole; PD1_COMP_PFI, AADC_FMT and DAC_RST_N joined
# whole by the engine
STAGE_07_COMPLETE = sorted(B17_SIGNALS + [
    "A_ACC_CAM", "A_LEVER_NI", "A_BUTTON_NI", "PD1_COMP_PFI", "AADC_FMT", "DAC_RST_N"])
# touched, not complete: each crossing net's two ends taken to a pad of it on each side; the
# returns' AGND; the rails; P-16's drain pours and thermal vias
STAGE_07_PARTIAL = ["+12V", "ACC_TRIG", "+3V3", "I2C_SCL", "I2C_SDA", "LINK_VALID",
                    "DAC_FAULT", "+5V_FIB", "+5V", "AGND", "P5_FUSED", "P5_FIB_FUSED"]
CORRIDOR_GAP = 5.0
RAILS_07 = ("+3V3", "+12V", "+5V_FIB", "+5V")
ANALOG_07 = B17_SIGNALS + ["A_ACC_CAM", "A_LEVER_NI", "A_BUTTON_NI"]

# Every track segment that crosses x = argv[2] (the AGND/DGND split) at y in argv[3] to
# argv[4] (the judge's SPLIT_Y), any layer: prints JSON [[net, layer, y], ...].
SPLIT_CROSSINGS = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
X, Y0, Y1 = (float(v) for v in sys.argv[2:5])
out = []
for t in b.GetTracks():
    if t.GetClass() != "PCB_TRACK":
        continue
    a, c = t.GetStart(), t.GetEnd()
    x1, y1, x2, y2 = (pcbnew.ToMM(v) for v in (a.x, a.y, c.x, c.y))
    if (x1 > X) == (x2 > X):
        continue
    y = y1 + (X - x1) / (x2 - x1) * (y2 - y1)
    if Y0 <= y <= Y1:
        out.append([t.GetNetname(), t.GetLayerName(), round(y, 3)])
print(json.dumps(sorted(out, key=lambda c: c[2])))
"""


def split_crossings(root: Path) -> list:
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import judge_layout as jl
    return json.loads(kicad(SPLIT_CROSSINGS, str(root / BOARD_PCB), str(jl.SPLIT_X),
                            *(str(v) for v in jl.SPLIT_Y)).strip().splitlines()[-1])


# P-16 (the user, 2026-12-20): each PFET tab's drain copper on the built board, per outer
# layer: the filled pour islands of its net joined to the tab (through the net's tracks, vias
# and pads), and the vias joining an F.Cu island of them to a B.Cu one (thermal vias). argv:
# board, then zone names to leave out, fill and all, and "via@x,y" for vias to leave out (the
# controls). Prints JSON {net: {...}}.
P16_COPPER = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
ZONES = [z for z in b.Zones() if z.GetZoneName() not in sys.argv[2:]]    # less the dropped
DROP_V = [tuple(pcbnew.FromMM(float(v)) for v in a[4:].split(",")) for a in sys.argv[2:]
          if a.startswith("via@")]
TABS = {"P5_FUSED": ("Q10", "2"), "P5_FIB_FUSED": ("Q9", "2")}
EPS = pcbnew.FromMM(0.01)
OUTER = (pcbnew.F_Cu, pcbnew.B_Cu)
out = {}
for net, (ref, num) in TABS.items():
    parent = {}
    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    def join(a, c):
        parent[find(a)] = find(c)
    isl = []
    for z in ZONES:
        if z.GetIsRuleArea() or z.GetNetname() != net:
            continue
        for lay in OUTER:
            if z.IsOnLayer(lay):
                ps = z.GetFilledPolysList(lay)
                for i in range(ps.OutlineCount()):
                    a = abs(ps.Outline(i).Area()) - sum(abs(ps.Hole(i, h).Area())
                                                        for h in range(ps.HoleCount(i)))
                    isl.append(("z%d" % len(isl), lay, ps, i, a / 1e12))
    def inside(lay, pt):
        return [k for k, l, ps, i, a in isl if l == lay and ps.Contains(pt, i)]
    pads = [(p, "%s.%s" % (p.GetParentFootprint().GetReference(), p.GetNumber()))
            for p in b.GetPads() if p.GetNetname() == net]
    for p, key in pads:
        for lay in OUTER:
            if p.IsOnLayer(lay):
                for k in inside(lay, p.GetPosition()):
                    join(k, key)
    vias = [("v%d" % n, t.GetPosition()) for n, t in enumerate(
        t for t in b.GetTracks() if t.GetNetname() == net and t.GetClass() == "PCB_VIA")]
    vias = [(k, vp) for k, vp in vias
            if not any(abs(vp.x - x) < EPS and abs(vp.y - y) < EPS for x, y in DROP_V)]
    for vk, vp in vias:
        for lay in OUTER:
            for k in inside(lay, vp):
                join(vk, k)
    ends = []
    for n, t in enumerate(b.GetTracks()):
        if t.GetNetname() != net or t.GetClass() != "PCB_TRACK":
            continue
        for e in (t.GetStart(), t.GetEnd()):
            ends.append(("t%d" % n, e))
            if t.GetLayer() in OUTER:
                for k in inside(t.GetLayer(), e):
                    join("t%d" % n, k)
            for vk, vp in vias:
                if (vp - e).EuclideanNorm() < EPS:
                    join("t%d" % n, vk)
            for p, pk in pads:
                if p.IsOnLayer(t.GetLayer()) and p.HitTest(e):
                    join("t%d" % n, pk)
    for i, (k1, e1) in enumerate(ends):
        for k2, e2 in ends[i + 1:]:
            if (e1 - e2).EuclideanNorm() < EPS:
                join(k1, k2)
    root = find("%s.%s" % (ref, num))
    area = {"F.Cu": 0.0, "B.Cu": 0.0}
    for k, lay, ps, i, a in isl:
        if find(k) == root:
            area[b.GetLayerName(lay)] += a
    thermal = sum(1 for vk, vp in vias
                  if [k for k in inside(pcbnew.F_Cu, vp) if find(k) == root]
                  and [k for k in inside(pcbnew.B_Cu, vp) if find(k) == root])
    out[net] = {"tab": "%s.%s" % (ref, num), "F.Cu": round(area["F.Cu"], 1),
                "B.Cu": round(area["B.Cu"], 1), "thermal_vias": thermal}
print(json.dumps(out))
"""


def p16_copper(root: Path, drop=()) -> dict:
    return json.loads(kicad(P16_COPPER, str(root / BOARD_PCB), *drop).strip().splitlines()[-1])


def p16_short(cu: dict, mod) -> list:
    """The tabs short of P-16 on the measured copper `cu`: under P16_MIN_MM2 on either outer
    layer, or under P16_MIN_VIAS thermal vias."""
    return [(net, d) for net, d in sorted(cu.items())
            if min(d["F.Cu"], d["B.Cu"]) < mod.P16_MIN_MM2 or d["thermal_vias"] < mod.P16_MIN_VIAS]


def check_stage_07(root: Path, tmp: Path, waive: str) -> dict:
    """Stage 7's acceptance (task R8; rev B fiber task 11 batch 2b), on `root`'s board as
    built through any later stage. Returns the crossings and the judge's checks."""
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import check_breakout_placement as cbp
    import judge_layout as jl
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(7, root)
    assert sorted(mod.DUE) == sorted(STAGE_07_DUE)
    route = json.loads((routes / "stage-07.json").read_text())
    assert route["complete"] == STAGE_07_COMPLETE
    assert sorted(route["due"]) == sorted(STAGE_07_DUE)
    # P-16's four pours, each tab's net on L1 and L6, and nothing else
    assert sorted((z["net"], z["layer"]) for z in route["zones"]) == sorted(
        (n, la) for n in ("P5_FUSED", "P5_FIB_FUSED") for la in ("F.Cu", "B.Cu"))
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    assert nets == set(STAGE_07_COMPLETE) | set(STAGE_07_PARTIAL), sorted(nets)
    # no track under its class's width
    assert all(t["width"] >= 0.2 - 1e-9 for t in cu)
    assert all(t["width"] >= 0.25 - 1e-9 for t in cu if t["net"] in ANALOG_07)
    assert all(t["width"] >= 0.4 - 1e-9 for t in cu if t["net"] in RAILS_07)
    # the contract: nothing of stage 7's lost from the union over the stages built
    assert set(STAGE_07_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(STAGE_07_COMPLETE) <= set((routes / "complete.nets").read_text().split())
    assert nets <= set((routes / "touched.nets").read_text().split())
    # measured on the board itself: every crossing of the split on an outer layer (ruling
    # 188 (a): agnd_dgnd_gap keeps In1 to In4 clear from the Intan band down); every G-11 net
    # across, once, or once at each of its packages; AGND only as its two returns (ruling
    # 187); the corridor's crossings in its stretch with no gap over 5 mm
    xs = split_crossings(root)
    assert {la for _, la, _ in xs} <= {"F.Cu", "B.Cu"}, xs
    per = {}
    for net, layer, y in xs:
        per.setdefault(net, []).append(y)
    pkg = cbp.PACKAGE_CROSSINGS
    late = set() if built_through(root) >= 10 else CROSS_AT_10
    want = (set(jl.G11_NETS) | {"AGND"} | set(pkg)) - late
    assert CROSS_AT_10 <= set(jl.G11_NETS) and set(per) == want, sorted(set(per) ^ want)
    assert len(per.pop("AGND")) == 2, xs
    assert {n: len(v) for n, v in per.items()} == {n: len(pkg.get(n, "x")) for n in per}, per
    corridor = sorted(y for n, _, y in xs if n != "AGND" and n not in pkg)
    assert jl.CORRIDOR_Y[0] <= corridor[0] and corridor[-1] <= jl.CORRIDOR_Y[1], corridor
    assert max(b - a for a, b in zip(corridor, corridor[1:])) <= CORRIDOR_GAP, corridor
    # P-16, on the built board: each tab's drain copper on L1 and on L6, and its thermal vias
    p16 = p16_copper(root)
    assert set(p16) == {"P5_FUSED", "P5_FIB_FUSED"}, p16
    assert not p16_short(p16, mod), p16
    # the judge, partial mode
    code, js, stdout = judge_board(root, tmp / "judge07.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    clauses = {cl["key"]: cl for c in js["checks"] for cl in c.get("clauses", [])}
    for d in STAGE_07_DUE:
        assert (checks.get(d) or clauses[d])["status"] == "PASS", d
    # G-10: its clauses judged and PASS, both returns set aside, the two late nets waiting and no other
    g10_waits(checks, built_through(root))
    g10 = {cl["key"]: cl for cl in checks["G-10"]["clauses"]}
    assert len([e for e in g10["G-10/foreign"]["evidence"] if "ruling 187" in e]) == 2, \
        g10["G-10/foreign"]
    # B-18: every clause judged and PASS for both signals (no NOT CHECKED length)
    b18 = {cl["key"]: cl for cl in checks["B-18"]["clauses"]}
    assert sorted(b18) == ["B-18/at-source", "B-18/beside", "B-18/length", "B-18/once",
                           "B-18/sense"], sorted(b18)
    assert {cl["status"] for cl in b18.values()} == {"PASS"}, b18
    for k in b18:
        assert len(b18[k]["evidence"]) == len(B17_SIGNALS), b18[k]
    # B-16 both clauses judged and PASS; B-17 (the four traces the only crossings) holds
    b16 = {cl["key"]: cl for cl in checks["B-16"]["clauses"]}
    assert sorted(b16) == ["B-16/primary", "B-16/secondary"], sorted(b16)
    assert {cl["status"] for cl in b16.values()} == {"PASS"}, b16
    assert checks["B-17"]["status"] == "PASS", checks["B-17"]
    return {"crossings": xs, "checks": checks, "p16": p16}


def _tree_through(full, dst: Path, n: int) -> Path:
    """A copy of the full tree, its board built through stage n and no later route file in it."""
    shutil.copytree(full[0], dst, ignore=shutil.ignore_patterns("__pycache__"))
    routes = dst / "hardware/breakout/routes"
    for f in routes.glob("stage-*.json"):
        if int(f.stem[6:]) > n:
            f.unlink()
    for f in (routes / "built.json", dst / BOARD_PCB):
        f.unlink()
    p = drive(dst, "build")
    assert p.returncode == 0 and built_through(dst) == n, p.stdout + p.stderr
    return dst


def _drop_crossing(tree: Path, net: str) -> None:
    """The board as if stage 7 had never laid `net`: its tracks and vias of that route file taken off. (A crossing merely cut leaves
    a loose end, and the DRC gate fails on that already.)"""
    r = json.loads((tree / "hardware/breakout/routes/stage-07.json").read_text())
    tracks = r["tracks"] + [f["track"] for f in r["fixed"] if "track" in f]
    vias = r["vias"] + [f["via"] for f in r["fixed"] if "via" in f]
    ends = {frozenset((tuple(a), tuple(b))) for c in tracks if c["net"] == net for a, b in zip(c["pts"], c["pts"][1:])}
    ats = {tuple(v["at"]) for v in vias if v["net"] == net}
    board, n = tree / BOARD_PCB, 0
    text = board.read_text()

    def xy(block, key):
        return tuple(map(float, re.search(rf"\({key} ([-\d.]+) ([-\d.]+)", block).groups()))
    for b in re.findall(r"\n\t\((?:segment|via)\n.*?\n\t\)", text, re.S):
        if f'"{net}"' in b and (xy(b, "at") in ats if b.startswith("\n\t(via") else frozenset((xy(b, "start"), xy(b, "end"))) in ends):
            text, n = text.replace(b, "", 1), n + 1
    assert n == len(ends) + len(ats), (net, n, len(ends), len(ats))
    board.write_text(text)


@pytest.mark.parametrize("stage", [7, 9])
def test_g10_waits_for_two_nets_and_no_other(full, tmp_path, stage):
    """Ruling 200 (j)'s control: +3V3 loses its crossing on the board built through stage 7, and through stage 9. Its copper is not
    complete, and still the judge fails, on G-10 alone, and names the net (task 5k's review, m-1); the stage's test fails too."""
    tree = _tree_through(full, tmp_path / "wt", stage)
    code, js, _ = judge_board(tree, tmp_path / "whole.json", stage_waiver(stage))
    assert code == 0
    g10_waits({c["id"]: c for c in js["checks"]}, stage)
    _drop_crossing(tree, "+3V3")
    code, js, out = judge_board(tree, tmp_path / "less.json", stage_waiver(stage))
    assert code == 1 and js["not_passing"] == ["G-10"] and "missing too: +3V3" in out, (js["not_passing"], out[-3000:])
    with pytest.raises(AssertionError, match=r"waits for other nets.*\+3V3"):
        g10_waits({c["id"]: c for c in js["checks"]}, stage)
    check, why = {7: (check_stage_07, r"\+3V3"), 9: (check_stage_09, r"\+3V3")}[stage]
    with pytest.raises(AssertionError, match=why):
        check(tree, tmp_path, stage_waiver(stage))


def test_g10_is_whole_at_stage_10(full, tmp_path):
    """Stage 10 makes G-10 due whole. A stage 10 of hub2's copper alone, on the board through stage 9: G-10 PASS. The control: without
    A_PULSE_NI's recorded copper it fails, though that net is not listed complete."""
    assert "G-10" in stage_module(10, REPO).DUE
    for less in (False, True):
        tree = _tree_through(full, tmp_path / f"wt{less:d}", 9)
        stages = tree / "hardware/gen/route/stages"
        cut = """
hub2.PIECES["A_PULSE_NI"] = ([], [])
COMPLETE = [n for n in COMPLETE if n != "A_PULSE_NI"]
""" if less else ""
        next(stages.glob("s10_*.py")).write_text(f"""import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub2
STAGE, NAME, DUE, COMPLETE = 10, "hub2-alone", ["G-10"], hub2.COMPLETE
{cut}
def fixed(): return hub2.fixed()
def zones(): return []
def nets(b): return [n for n in b if n in hub2.COMPLETE]
def layers(n): return ("F.Cu", "B.Cu")
def order(n): return []
def route(ctx): pass
""")
        p = drive(tree, "route", "10")
        assert p.returncode == 0, p.stdout + p.stderr
        code, js, out = judge_board(tree, tmp_path / "judge.json", stage_waiver(10))
        checks = {c["id"]: c for c in js["checks"]}
        if less:
            assert code == 1 and js["not_passing"] == ["G-10"], (js["not_passing"], out[-2000:])
            with pytest.raises(AssertionError):
                g10_waits(checks, 10)
        else:
            assert code == 0, out[-3000:]
            g10_waits(checks, 10)


def test_stage_07_split_crossings(tmp_path):
    """Task R8, routing-brief §3 step 7 (rev B fiber, task 11 batch 2b): the split crossings
    (G-10, G-11), then the four traces into the Intan INA105s (B-17, B-18), and P-16's drain
    copper. Every G-11 net crosses the split once (a package net once at each of its DACs and
    U82, ruling 179 (b), (c)) on L1 or L6 (ruling 188 (a)), in one corridor y 74 to 126 with
    no gap over 5 mm; AGND only as J59's shell and J45's sense (ruling 187); A_PD1_NI_BUF and
    A_PD2_NI_BUF each cross the Intan line beside their own AGND sense trace, the two the same
    length (ruling 83); each PFET tab has at least P16_MIN_MM2 of its drain net on L1 and on
    L6 and P16_MIN_VIAS thermal vias (P-16, the user's decision of 2026-12-20). The judge must
    PASS the row's column (G-10 whole, B-16, B-18). Judged on the committed board as built
    through its latest stage, with that stage's waiver."""
    check_stage_07(REPO, tmp_path, stage_waiver(built_through()))


def test_stage_07_p16_control():
    """P-16's measurement fails a board without its L6 pours: the committed board with the two
    "... L6 (P-16)" zones deleted leaves each tab no B.Cu drain copper (and so no thermal
    via), and p16_short names both."""
    mod = stage_module(7, REPO)
    names = [z["name"] for z in mod.zones() if z["layer"] == "B.Cu"]
    assert len(names) == 2, names
    cu = p16_copper(REPO, names)
    assert all(d["B.Cu"] < mod.P16_MIN_MM2 for d in cu.values()), cu
    assert [net for net, _ in p16_short(cu, mod)] == ["P5_FIB_FUSED", "P5_FUSED"], cu


@pytest.mark.parametrize("net", ["P5_FUSED", "P5_FIB_FUSED"])
def test_stage_07_p16_via_control(net):
    """Fix round 1 (task 11 batch 3): P-16's via clause alone. On the committed board every
    one of stage 7's nine vias by a tab counts (Q10's three at x 229.45 stood outside the L1
    pour until the pour was taken to x 230.3), so each tab counts 12 with stage 3's three;
    with that tab's nine stage-7 vias left out, its copper is unchanged and the via clause
    alone fails it."""
    mod = stage_module(7, REPO)
    base = p16_copper(REPO)
    assert base[net]["thermal_vias"] == 12, base
    cu = p16_copper(REPO, [f"via@{x},{y}" for x, y in mod.P16_VIAS[net]])
    assert base[net]["thermal_vias"] - cu[net]["thermal_vias"] == len(mod.P16_VIAS[net]) == 9
    assert min(cu[net]["F.Cu"], cu[net]["B.Cu"]) >= mod.P16_MIN_MM2, cu
    assert cu[net]["thermal_vias"] < mod.P16_MIN_VIAS, cu
    assert [n for n, _ in p16_short(cu, mod)] == [net], cu


@pytest.mark.parametrize("ref, how", [
    ("F4", "turn"), ("C200", "turn"), ("NT1", "turn"), ("D44", "north"), ("U65", "turn"),
    ("C49", "turn"), ("R84", "north"), ("C51", "turn"), ("R85", "north"), ("R284", "north"),
    ("R285", "north"), ("C6", "north"), ("TP24", "north"), ("R341", "turn"), ("J45", "north"),
    ("C148", "north"), ("J59", "north"), ("R278", "north"), ("R366", "turn"),
    ("R367", "turn")])
def test_stage_07_arrangement_sees_a_moved_part(monkeypatch, ref, how):
    """Fix round 1 (task 11 batch 3): fixed() calls arrangement() first, and arrangement()
    holds every part a hand-planned piece of stage 7 is laid tightly against. It passes on
    the placed board, and fixed() raises when any of them is turned 180 degrees or moved
    1 mm north."""
    mod = stage_module(7, REPO)
    mod.fixed()
    at, box = _turned(mod.placed, ref, how)
    monkeypatch.setattr(mod.placed, "at", at)
    monkeypatch.setattr(mod.placed, "box", box)
    with pytest.raises(AssertionError):
        mod.fixed()


def _dist_to_polyline(p, pts):
    best = float("inf")
    for a, b in zip(pts, pts[1:]):
        ax, ay, bx, by = *a, *b
        L2 = (bx - ax) ** 2 + (by - ay) ** 2
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / L2))
        best = min(best, math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay))))
    return best


# N-13's 0.6 mm edge to edge between two 0.25 mm tracks, centre to centre. Written here, not read
# from the stage: the floor must hold whatever SHELL_D says.
SHELL_FLOOR = 0.85
SHELL_CEIL = 1.25


def shell_faults(mod, pieces) -> list[str]:
    """What is wrong with J59's shell in `pieces` (acc_cam()'s): off F.Cu, not one via within
    3 mm past the split, or west of the split nearer A_ACC_CAM's centre line than SHELL_FLOOR
    or farther than SHELL_CEIL."""
    sig = [f["track"] for f in pieces if "track" in f and f["track"]["net"] == "A_ACC_CAM"]
    shell = [f["track"] for f in pieces if "track" in f and f["track"]["net"] == "AGND"]
    vias = [f["via"]["at"] for f in pieces if "via" in f]
    out = []
    if len(sig) != 1 or not shell or {t["layer"] for t in sig + shell} != {"F.Cu"}:
        return ["layer"]
    if len(vias) != 1 or not mod.SPLIT_X + 0.8 <= vias[0][0] <= mod.SPLIT_X + 3.0:
        out.append("via")
    line = sig[0]["pts"]
    if line[-1][0] <= mod.SPLIT_X + 0.5:
        out.append("end")
    run = [p for t in shell for p in t["pts"]][2:]        # from the bend under J59.2 on
    d = [_dist_to_polyline(q, line) for a, b in zip(run, run[1:]) for k in range(11)
         for q in [(a[0] + (b[0] - a[0]) * k / 10, a[1] + (b[1] - a[1]) * k / 10)]
         if q[0] < mod.SPLIT_X]
    if min(d) < SHELL_FLOOR - 0.001:
        out.append("near")
    if max(d) > SHELL_CEIL:
        out.append("far")
    return out


def test_stage_07_shell_beside_acc_cam(monkeypatch):
    """Task 11c (ruling 191, amending 187): with R278 and R366 moved off the corridor's north
    end, J59's shell is back on L1 beside A_ACC_CAM (ruling 176 (c) to (e)): on F.Cu, from J59
    to the split no nearer than SHELL_FLOOR (N-13) and no farther than 1.25 mm, the distance
    ruling 188 (b) keeps the trio's sense from each signal (a mitred corner stands 1.41 times
    off), and one via into L2's AGND within 3 mm past the split. A_ACC_CAM's fixed piece ends
    east of the split; the engine takes it on to R278.2 on F.Cu (ruling 179 (j)). The
    controls: a shell 0.2 mm off, one 1.15 mm off, its via 3.5 mm past the split, and L6."""
    mod = stage_module(7, REPO)
    good = mod.acc_cam()
    assert shell_faults(mod, good) == []
    far_via = json.loads(json.dumps(good))
    for f in far_via:
        if "via" in f:
            f["via"]["at"][0] = mod.SPLIT_X + 3.5
    assert shell_faults(mod, far_via) == ["via"]
    low = json.loads(json.dumps(good))
    for f in low:
        if "track" in f and f["track"]["net"] == "AGND":
            f["track"]["layer"] = "B.Cu"
    assert shell_faults(mod, low) == ["layer"]
    monkeypatch.setattr(mod, "SHELL_D", 0.45)
    assert "near" in shell_faults(mod, mod.acc_cam())
    monkeypatch.setattr(mod, "SHELL_D", 1.4)
    assert "far" in shell_faults(mod, mod.acc_cam())


# The two joins stage 9 makes from the trio's buffers to their 100 ohm (K-19): A_LEVER_NI_BUF and
# A_BUTTON_NI_BUF, each from the resistor to an output pin of U119.
TRIO_JOINS = (("R366.1", "U119.1"), ("R367.1", "U119.7"))
JOIN_MM = 5.0                       # the placement's bound for K-19 (check 14, K19_MM)
# LINK_VALID as 7c83f14 had it, between R367 and U119
LINK_VALID_CUT = ((244.5, 132.5), (244.5, 134.2), (246.05, 135.75), (246.05, 136.75),
                  (243.95, 138.85))


def _via_free(through: int, joins, extra=()) -> dict:
    """{(a, b): the F.Cu way's length without a via, or None} for each same-net pad pair, on the
    placed board with the committed copper of the stages through `through`, at the rules'
    clearances (N-13's among them); `extra`: F.Cu tracks added, (net, points)."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.grid import Grid
    from hardware.gen.route.rules import Rules
    from hardware.gen.route.search import route_connection
    from hardware.gen.route.stage import RouteResult
    pl = placement(REPO)
    outer = pl.obstacles["outline"]["outer"]
    rules = Rules.load(pl.dir)
    g = Grid((min(q[0] for q in outer), min(q[1] for q in outer),
              max(q[0] for q in outer), max(q[1] for q in outer)), rules=rules)
    g.add_obstacles(pl.obstacles)
    for f in sorted((REPO / "hardware" / "breakout" / "routes").glob("stage-*.json")):
        if int(f.stem.split("-")[1]) <= through:
            g.add_copper(RouteResult.from_json(f.read_text()))
    if extra:
        r = RouteResult()
        for net, pts in extra:
            r.add_track(net, "F.Cu", rules.width(net), pts)
        g.add_copper(r)
    pads = {p.key: p for p in g.pads}
    out = {}
    for a, b in joins:
        assert pads[a].net == pads[b].net, (a, b)
        p = route_connection(g, pads[a].net, [pads[a]], [pads[b]], ("F.Cu",), allow_via=False)
        out[a, b] = None if p is None else sum(
            math.dist(u, v) for t in p.tracks() for u, v in zip(t["pts"], t["pts"][1:]))
    return out


def test_stage_07_leaves_the_trios_joins_open():
    """Fix round 1 of task 11d part B1 (K-19, ruling 191 (b)): stage 7's copper leaves R366 and
    R367 each a short F.Cu way with no via to its op-amp's output. The control: LINK_VALID's
    path at 7c83f14, between R367 and U119, leaves R367 only a 31 mm way round, and R366's
    open."""
    if built_through() < 7:
        pytest.skip("stage 7 is not built")
    got = _via_free(7, TRIO_JOINS)
    assert all(v is not None and v <= JOIN_MM for v in got.values()), got
    cut = _via_free(7, TRIO_JOINS, [("LINK_VALID", LINK_VALID_CUT)])
    far = [k for k, v in cut.items() if v is None or v > JOIN_MM]
    assert far == [("R367.1", "U119.7")], cut


# ---- stage 8 (task R9; rev B fiber, task 11 batch 3): the analog front ends -------------
STAGE_08_DUE = ["K-23/length", "K-23/vias"]
_EYE = ["LX", "LY", "RX", "RY", "LP", "RP"]
_MISC = ["MISC2", "MISC3"]
K23_NETS = [f"A_{m}_{s}" for m in _MISC for s in ("MID", "SHLD_MID", "DIV", "SHLD_DIV")]
# Rev B fiber (ruling 189 (a)): every net between a DAC output and a receiver's or filter's
# input. The coax side is gone (ruling 157): no BNC centre, shield, clamp or shield leg, no
# photodiode TIA, no MISC1. What stage 8 completes now:
# - J19's eye inputs as before: each A_EYE_*_DAC, _CLAMP and _INN, and ACCESIO_AGND/_SHELL;
# - the hub chain (rulings 159, 172, 178): each DAC channel's output and sense (*_DACO), the
#   gate switch's output to its filter or receiver (*_DAC), the four Sallen-Key filters on
#   U115 (*_RCF, *_RCF_SKN, *_RCF_SKP) into AMB/ACC/JOY_X/JOY_Y's INA105s, the lever's and
#   the button's filter nodes on U118 (*_SKN, *_SKP), the photodiodes' RC nodes at U32
#   (A_PD1_RC1, A_PD2_RC1). Four links it laid as spares are the pulse's and the breath's
#   since Task 5k (ruling 200), touched and not complete here: hub2 in stage 10 is;
# - the two microphone chains' inner nets (U23, U77);
# - MISC2 and MISC3's dividers (K-23).
_HUB = ["MIC", "MIC2", "ACC", "JOY_X", "AMB", "JOY_Y", "PD1", "PD2", "LEVER", "BUTTON"]
_RCF = ["AMB", "ACC", "JOY_X", "JOY_Y"]
_MIC_INT = ["DA", "DAN", "DAP", "S1", "S1_SKN", "S1_SKP", "SKN", "SKP", "SPARE_FB"]
STAGE_08_COMPLETE = sorted(
    [f"A_EYE_{e}_{s}" for e in _EYE for s in ("DAC", "CLAMP", "INN")]
    + ["ACCESIO_AGND", "ACCESIO_SHELL"]
    + [f"A_{c}_{s}" for c in _HUB for s in ("DACO", "DAC")]
    + [f"A_{c}_RCF{s}" for c in _RCF for s in ("", "_SKN", "_SKP")]
    + [f"A_{c}_{s}" for c in ("LEVER", "BUTTON") for s in ("SKN", "SKP")]
    + ["A_PD1_RC1", "A_PD2_RC1"]
    # the op-amps' spare sections' feedback links (ruling 190 (d))
    + ["NI5D_SPARE4_FB", "AADC_SPARE4_FB"]
    + [f"A_{m}_{s}" for m in ("MIC", "MIC2") for s in _MIC_INT]
    + K23_NETS)
# touched, not complete: -12V, to the eye clamp diodes D23-D28 (Notes from R3, ruling M-2);
# D29-D38 went with the coax side
# task 5k: the hub's two outputs and two amplifiers keep their loops and have more pads now
STAGE_08_PARTIAL = ["-12V", "A_BREATH", "A_BREATH_DACO", "A_PULSE", "A_PULSE_DACO"]
CLAMP_DIODES = [f"D{k}" for k in range(23, 29)]
# ruling 172 (b): the analog run keeps x >= 236 (B-7's band and 1.5 mm more inside AGND),
# but where a DAC's own pins stand in the straddler slot; there its output joins its sense
# east of the split (ruling 189 (b))
LANE_X = 236.0
DAC_REFS = ("U80", "U81", "U116")


def lane_faults(route: dict, mod) -> list:
    """Ruling 172 (b) and 189 (b) on stage 8's route file: [(net, layer, point)] for each A_*
    track point or via off the lane: on a layer other than F.Cu or In2.Cu (L1, L3, each over
    L2's AGND), or west of LANE_X, but for a DAC's own outputs (*_DACO) in its column (its
    pads' box, 2.6 mm north and south, from 0.15 mm east of the split, as the route rule has
    it)."""
    pl = mod.placed
    boxes = []
    for u in DAC_REFS:
        ps = [pl.box(f"{q.ref}.{q.num}") for q in pl.pads_of(u)]
        boxes.append((232.15, min(b[1] for b in ps) - 2.6, LANE_X, max(b[3] for b in ps) + 2.6))

    def ok(q, net):
        return q[0] >= LANE_X - 1e-9 or (net.endswith("_DACO") and any(
            b[0] <= q[0] <= b[2] and b[1] <= q[1] <= b[3] for b in boxes))
    bad = []
    for t in route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]:
        if not t["net"].startswith("A_"):
            continue
        if t["layer"] not in ("F.Cu", "In2.Cu"):
            bad.append((t["net"], t["layer"], t["pts"][0]))
        bad += [(t["net"], t["layer"], q) for q in t["pts"] if not ok(q, t["net"])]
    for v in route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]:
        if v["net"].startswith("A_") and not ok(v["at"], v["net"]):
            bad.append((v["net"], "via", v["at"]))
    return bad


# Every pad of the footprints named in argv[2] (comma-separated): {"REF.NUM": [x, y]}.
PAD_AT = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
want = set(sys.argv[2].split(","))
out = {}
for fp in b.GetFootprints():
    if fp.GetReference() in want:
        for p in fp.Pads():
            q = p.GetPosition()
            out[f"{fp.GetReference()}.{p.GetNumber()}"] = [pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)]
print(json.dumps(out))
"""


def _on_seg(p, a, b, tol):
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    ll = vx * vx + vy * vy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - ax) * vx + (p[1] - ay) * vy) / ll))
    return math.hypot(p[0] - ax - t * vx, p[1] - ay - t * vy) <= tol


def neg12_branches(route: dict, pads: dict) -> dict:
    """Each clamp diode's pad 1 (-12V) followed along this stage's -12V copper (tracks
    joined end to end, end to segment, or through a via) to a via inside the -12V plane's
    outline (stage 2's, the union of its neg12_rects(); rev A's NEG12_OUTLINE literal is
    gone, task 9), at least 0.5 mm in: {diode: that via, or None}."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.stage import _in_poly, _poly_dist
    from hardware.gen.route.stages.placed import rect_union
    from hardware.gen.route.stages.s02_planes import neg12_rects
    NEG12_OUTLINE = rect_union(neg12_rects())
    segs = []
    for t in route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]:
        if t["net"] == "-12V":
            segs += [(a, b, t["width"] / 2) for a, b in zip(t["pts"], t["pts"][1:])]
    vias = [v["at"] for v in route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
            if v["net"] == "-12V"]

    def joined(i, j):
        (a, b, w), (c, d, u) = segs[i], segs[j]
        return (any(_on_seg(q, c, d, u + 0.01) for q in (a, b))
                or any(_on_seg(q, a, b, w + 0.01) for q in (c, d)))
    out = {}
    for d in CLAMP_DIODES:
        pad = pads[f"{d}.1"]
        # a segment ending at the pad, or passing through it (a later branch's track merged
        # with this one's, as D25's runs through D27.1 on the fiber board)
        todo = [i for i, (a, b, w) in enumerate(segs) if _seg_d(pad, a, b) <= 0.8]
        seen, found = set(todo), None
        while todo and found is None:
            i = todo.pop()
            a, b, _ = segs[i]
            for v in vias:
                if min(math.dist(v, a), math.dist(v, b)) <= 0.31:
                    if (_in_poly(v[0], v[1], NEG12_OUTLINE)
                            and _poly_dist(v[0], v[1], NEG12_OUTLINE) >= 0.5):
                        found = v
                    for k, (c, e, _) in enumerate(segs):      # through the via
                        if k not in seen and min(math.dist(v, c), math.dist(v, e)) <= 0.31:
                            seen.add(k)
                            todo.append(k)
            for k in range(len(segs)):
                if k not in seen and joined(i, k):
                    seen.add(k)
                    todo.append(k)
        out[d] = found
    return out


# K-15 (constraints.md; ruling 195 (a), in place of 189 (c)'s measure of the 1 mm legs alone):
# each eye input runs from J19 to its receiver beside its return. The run is A_EYE_*_CLAMP, the
# return J19's ground ACCESIO_AGND and, past the shield's 1k at the receiver, the shield leg
# A_EYE_*_INN (ruling 86). Every point of the run lies within K15_R of the return's copper or
# pads; and, by itself, at least K15_AGND_SHARE of it lies within K15_R of ACCESIO_AGND's
# tracks and vias, the legs and all pads left out (measured on the built board: 0.95 least).
K15_R = 1.6
K15_SHARE = 1.0
K15_AGND_SHARE = 0.94
K15_STEP = 0.02
K15_TOL = 0.05     # the engine's grid pitch: it holds a path's cells, not the lines between, to
#                    a corridor or bridge, so a diagonal or a corner can pass it by under a pitch


def _seg_d(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    ll = vx * vx + vy * vy
    t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / ll))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def _box_d(p, b):
    return math.hypot(max(b[0] - p[0], 0.0, p[0] - b[2]), max(b[1] - p[1], 0.0, p[1] - b[3]))


def _samples(cu, net):
    """(point, length) samples along net's tracks, K15_STEP apart."""
    out = []
    for t in cu:
        if t["net"] != net:
            continue
        for a, b in zip(t["pts"], t["pts"][1:]):
            n = max(1, int(math.dist(a, b) / K15_STEP))
            for i in range(n):
                f = (i + 0.5) / n
                out.append(((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f),
                             math.dist(a, b) / n))
    return out


def k15_shares(route: dict, mod) -> dict:
    """{eye: (the share of its A_EYE_*_CLAMP run within K15_R of its return, legs and pads
    counted; the share within K15_R of ACCESIO_AGND's tracks and vias alone; its length)}."""
    pl = mod.placed
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]

    def near(nets, pads):
        segs = [(a, b) for t in cu if t["net"] in nets for a, b in zip(t["pts"], t["pts"][1:])]
        segs += [(v["at"], v["at"]) for v in vias if v["net"] in nets]
        boxes = [pl.box(f"{q.ref}.{q.num}") for n in nets for q in pl.net_pads(n)] if pads else []
        r = K15_R + K15_TOL
        return lambda q: (any(_seg_d(q, a, b) <= r for a, b in segs)
                          or any(_box_d(q, b) <= r for b in boxes))
    out = {}
    for e in mod.EYE:
        sm = _samples(cu, f"A_EYE_{e}_CLAMP")
        tot = sum(L for _, L in sm)
        assert tot, e
        out[e] = tuple(sum(L for q, L in sm if ok(q)) / tot for ok in (
            near(["ACCESIO_AGND", f"A_EYE_{e}_INN"], True), near(["ACCESIO_AGND"], False))) + (tot,)
    return out


def k15_faults(route: dict, mod) -> list:
    """The eyes whose run from J19 to the receiver is not beside its return (K-15)."""
    return [e for e, (pair, agnd, _) in k15_shares(route, mod).items()
            if pair < K15_SHARE - 1e-9 or agnd < K15_AGND_SHARE]


def _return_moved(route: dict, dx: float, dy: float) -> dict:
    """The route with ACCESIO_AGND's tracks and vias moved; the pads stay where they are."""
    moved = copy.deepcopy(route)
    for c in (moved["tracks"] + moved["vias"]
              + [f.get("track") or f["via"] for f in moved["fixed"]]):
        if c["net"] == "ACCESIO_AGND":
            if "at" in c:
                c["at"] = [c["at"][0] + dx, c["at"][1] + dy]
            else:
                c["pts"] = [[x + dx, y + dy] for x, y in c["pts"]]
    return moved


def test_stage_08_k15_pairs():
    """K-15 on the committed route file: every eye's run from J19 to its receiver beside its
    return. The controls: the same pads with the return moved 3 mm off the runs, north and
    west of them, fail every one; and one run alone moved 3 mm fails alone."""
    mod = stage_module(8)
    route = json.loads((REPO / "hardware/breakout/routes/stage-08.json").read_text())
    assert k15_faults(route, mod) == [], k15_shares(route, mod)
    d = 3.0 / math.sqrt(2)
    assert k15_faults(_return_moved(route, -d, -d), mod) == mod.EYE
    for e in mod.EYE:
        moved = copy.deepcopy(route)
        for t in moved["tracks"] + [f["track"] for f in moved["fixed"] if "track" in f]:
            if t["net"] == f"A_EYE_{e}_CLAMP":
                t["pts"] = [[x + d, y - d] for x, y in t["pts"]]
        assert k15_faults(moved, mod) == [e], e


def test_stage_08_eye_arrangement_sees_a_moved_part(monkeypatch):
    """fixed() holds every pad the hand-laid ACCESIO_AGND and the clamp lanes were planned
    against: it passes on the placed board and raises when any of their parts moves 1 mm, or
    0.05 mm."""
    mod = stage_module(8)
    pieces = mod.fixed()
    assert {(f.get("track") or f["via"])["net"] for f in pieces} == (
        {"ACCESIO_AGND"} | {f"A_EYE_{e}_CLAMP" for e in mod.EYE if e != "RY"})
    refs = {k.split(".")[0] for k in mod.EYE_PLANNED_AT}
    # every part with a pad a piece ends in, and the clamp diodes and capacitors beside them
    assert refs == ({"J19", "C34", "C42"} | {f"R{k}" for k in (*range(28, 34), *range(225, 231))}
                    | {f"D{k}" for k in range(23, 29)} | {f"U{k}" for k in range(16, 22)})
    at0 = mod.placed.at
    for ref in sorted(refs):
        for by in (1.0, 0.05):
            def at(key, ref=ref, by=by):
                x, y = at0(key)
                return (x, y - by) if key.split(".")[0] == ref else (x, y)
            monkeypatch.setattr(mod.placed, "at", at)
            with pytest.raises(AssertionError):
                mod.fixed()
            monkeypatch.setattr(mod.placed, "at", at0)


@pytest.mark.parametrize("key, dx, dy", [
    ("J19.1", 1.0, 0.0), ("J19.19", 1.0, 0.0), ("J19.20", 1.0, 0.0), ("J19.37", 1.0, 0.0),
    ("J19.1", 0.0, -60.0), ("J19.20", 0.0, -60.0),
    ("SH north", 0.0, 10.0), ("SH south", 0.0, -10.0),
    ("R224.1", 1.5, 0.0), ("R224.1", 0.0, -6.0)])
def test_stage_08_shell_run_sees_a_moved_pad(monkeypatch, key, dx, dy):
    """shell_run() holds J19's rows, its two shells and R224 as it was planned for them: it
    passes on the placed board and raises when one of them is out of its place."""
    from types import SimpleNamespace
    mod = stage_module(8)
    mod.shell_run()
    pl = mod.placed
    if key.startswith("SH"):
        fp = pl.footprint("J19")
        sh = sorted((p for p in fp.pads if p.num == "SH"), key=lambda p: p.y)
        it = sh[0] if key == "SH north" else sh[1]

        def moved(p):
            b = p.box
            return SimpleNamespace(num=p.num, x=p.x + dx, y=p.y + dy,
                                   box=(b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy))
        fake = SimpleNamespace(pads=[moved(p) if p is it else p for p in fp.pads])
        fp0 = pl.footprint
        monkeypatch.setattr(pl, "footprint", lambda ref: fake if ref == "J19" else fp0(ref))
    else:
        at0 = pl.at
        monkeypatch.setattr(pl, "at", lambda k: (at0(k)[0] + dx, at0(k)[1] + dy)
                            if k == key else at0(k))
    with pytest.raises(AssertionError):
        mod.shell_run()


# Every 100 ohm still to be joined to its op-amp's output after stage 8 (K-19)
K19_JOINS = (
    ("R78", "U31.1"), ("R79", "U31.7"), ("R80", "U31.8"), ("R81", "U31.14"), ("R82", "U32.1"),
    ("R83", "U32.7"), ("R86", "U33.1"), ("R87", "U33.7"), ("R88", "U33.8"), ("R89", "U33.14"),
    ("R90", "U34.1"), ("R91", "U34.7"), ("R92", "U34.8"), ("R93", "U34.14"), ("R94", "U35.1"),
    ("R95", "U35.7"), ("R96", "U35.8"), ("R97", "U35.14"), ("R98", "U36.1"), ("R99", "U36.7"),
    ("R101", "U36.14"), ("R102", "U37.1"), ("R103", "U39.6"), ("R104", "U41.6"),
    ("R278", "U37.14"), ("R365", "U36.8"), ("R366", "U119.1"), ("R367", "U119.7"),
    ("R368", "U119.8"))


def test_stage_08_leaves_the_later_joins_open():
    """K-19 (ruling 195 (h)): stage 8's copper leaves every 100 ohm resistor a short F.Cu way
    with no via to its op-amp's output, and the audio amplifier's feedback resistor and two
    buffers' capacitors one to theirs. The control: one track across each of LATER_JOINS
    leaves none of them a short way."""
    if built_through() < 8:
        pytest.skip("stage 8 is not built")
    mod = stage_module(8)
    pads = {f"{p.ref}.{p.num}": p for p in mod.placed._board()["pads"].values()}
    joins = [(next(f"{r}.{k}" for k in "12" if pads[f"{r}.{k}"].net == pads[u].net), u)
             for r, u in K19_JOINS]
    joins += [j for j in mod.LATER_JOINS if j not in joins]
    assert len(joins) == len(K19_JOINS) + 4
    got = _via_free(8, joins)
    far = {k: v for k, v in got.items() if v is None or v > JOIN_MM}
    assert far == {}, far
    cuts = []
    for a, b in mod.LATER_JOINS:
        p, q = pads[a], pads[b]
        d = math.dist((p.x, p.y), (q.x, q.y))
        n = ((q.y - p.y) / d, -(q.x - p.x) / d)
        m = ((p.x + q.x) / 2, (p.y + q.y) / 2)
        cuts.append(("AGND", [(m[0] - 4 * n[0], m[1] - 4 * n[1]),
                              (m[0] + 4 * n[0], m[1] + 4 * n[1])]))
    cut = _via_free(8, mod.LATER_JOINS, cuts)
    assert all(v is None or v > JOIN_MM for v in cut.values()), cut


def test_stage_08_shell_has_no_specks():
    """No track of J19's shell or ground is as short as a grid cell (the engine's 0.05 mm joins
    inside a pad that a hand-laid track already ends in)."""
    route = json.loads((REPO / "hardware/breakout/routes/stage-08.json").read_text())
    length = {}
    for t in route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]:
        if t["net"].startswith("ACCESIO_"):
            length.setdefault(t["net"], []).append(
                sum(math.dist(a, b) for a, b in zip(t["pts"], t["pts"][1:])))
    for net in ("ACCESIO_SHELL", "ACCESIO_AGND"):
        assert min(length[net]) > 0.08, (net, sorted(length[net])[:4])


# ---- the -12V tree's via rules (ruling 189 (d), stages/keeps.py) ---------------------------
def _band_hits(areas, x, y) -> bool:
    return any(_inside(x, y, a.polygon) for a in areas)


def vias_in_no_via(s9, vias) -> list:
    """The vias whose centre stands in stage 9's no_via() of their own net. The areas' own outlines:
    one of them is half an octagon, whose bounding box holds corners a via may stand in (task 11,
    m-2). The -12V tree's bands bind other nets' vias, which cut it (ruling 189 (d)), not its own."""
    def areas(net):
        own = s9.neg12_via_bands() if net == "-12V" else []
        return [a for a in s9.no_via(net) if a not in own]
    return [v for v in vias if _band_hits(areas(v["net"]), *v["at"])]


def test_no_via_is_read_by_its_outline():
    """vias_in_no_via(): AADC_L_N's via at (304.4, 161.75) stands in a corner of the bounding box
    of quiet_mouths()'s half octagon at J19 and is allowed; one moved into the octagon, one in
    mouths() and one in the rectangle round it are seen, and none of them for +12V itself."""
    s9 = stage_module(9)
    ring = s9.quiet_mouths()[1].polygon
    box = [f(q[k] for q in ring) for f in (min, max) for k in (0, 1)]
    x, y = 304.4, 161.75
    assert box[0] < x < box[2] and box[1] < y < box[3]

    def seen(net, *ats):
        return [v["at"] for v in vias_in_no_via(s9, [{"net": net, "at": list(q)} for q in ats])]
    assert seen("ACC_TRIG", (x, y)) == []
    bad = [(305.5, 160.0), (306.0, 130.0), (261.8, 144.0)]
    assert seen("ACC_TRIG", *bad) == [list(q) for q in bad]
    assert seen("+12V", *bad) == []
    band = (245.35, 172.35)                   # one of hub2.py's three -12V vias in the tree's bands
    assert seen("ACC_TRIG", band) == [list(band)] and seen("+12V", band) == [list(band)]
    assert seen("-12V", band) == [] and seen("-12V", *bad) == [list(q) for q in bad]


def test_neg12_via_bands_geometry():
    """keeps.neg12_via_bands() against stage 2's -12V rectangles: in each narrow one the side
    a via may not take leaves 2.0 mm of plane past a via's void at the band's edge; each wide
    one, and each +12V strip between two parallel ones, has a via-free lane of 3.6 mm down its
    middle. It bands strips between two rows or two columns only, so the board must hold no
    +12V strip under 12 mm between a row and a column. One definition, in keeps.py."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.stages import keeps
    from hardware.gen.route.stages.s02_planes import neg12_rects
    areas = keeps.neg12_via_bands()
    rects = [tuple(q[:4]) for q in neg12_rects()]
    assert keeps.NEG12_SIDE - keeps.NEG12_VOID_R >= 2.0
    for x0, y0, x1, y1 in rects:
        row = y1 - y0 <= x1 - x0
        W = min(x1 - x0, y1 - y0)
        mid = ((x0 + x1) / 2, (y0 + y1) / 2)

        def at(t):                   # t mm in from the edge vias may keep to
            return (mid[0], y0 + t) if row else (x0 + t, mid[1])
        if W >= 2 * keeps.NEG12_SIDE:
            assert _band_hits(areas, *mid)
            assert (W - keeps.NEG12_LANE) / 2 > 0
            for k in (-1, 1):
                assert _band_hits(areas, *at(W / 2 + k * (keeps.NEG12_LANE / 2 - 0.01)))
        else:
            lo = max(W - keeps.NEG12_SIDE, 0.0)
            for t in (lo + 0.01, (lo + W) / 2, W - 0.01):
                assert _band_hits(areas, *at(t)), (x0, y0, x1, y1, t)
    strips = 0
    for a in rects:
        for b in rects:
            if a[2] - a[0] >= a[3] - a[1] and b[2] - b[0] >= b[3] - b[1]:
                gap, x0, x1 = b[1] - a[3], max(a[0], b[0]), min(a[2], b[2])
                if 0 < gap < keeps.STRIP_MAX and x1 > x0:
                    strips += 1
                    for k in (-1, 0, 1):
                        assert _band_hits(areas, (x0 + x1) / 2, (a[3] + b[1]) / 2
                                          + k * (keeps.NEG12_LANE / 2 - 0.01)), (a, b)
    assert strips >= 2, strips
    # no +12V strip under STRIP_MAX between a row and a column, side by side or one above the
    # other (the nearest: the west spine to the comb's fingers, 12.7 mm)
    mixed = []
    for a in rects:
        for b in rects:
            if (a[2] - a[0] >= a[3] - a[1]) == (b[2] - b[0] >= b[3] - b[1]):
                continue
            for k in (0, 1):         # k: the axis of the gap
                gap = b[k] - a[k + 2]
                over = min(a[3 - k], b[3 - k]) - max(a[1 - k], b[1 - k])
                if 0 < gap < keeps.STRIP_MAX and over > 0:
                    mixed.append((a, b, round(gap, 2)))
    assert mixed == [], mixed
    mod = stage_module(8)
    assert not hasattr(mod, "neg12_via_bands")


def test_neg12_via_bands_are_needed():
    """The bands' control: driver run 1's two vias in the first op-amp row (ruling 189 (d)),
    near opposite edges at one x, stand in a band, and S-8 refuses the board with them. The
    committed board's own vias pass (test_stage_02_planes). Measured with the route files of
    stages 2 to 8 alone, so that the control runs whatever stage the board is built through."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route import plane_necks
    from hardware.gen.route.stage import RouteResult
    from hardware.gen.route.stages import keeps
    vias = [(281.7, 187.9), (281.8, 189.8)]
    areas = keeps.neg12_via_bands()
    assert _band_hits(areas, *vias[1])
    r = RouteResult(stage=99, name="mid-row")
    for q in vias:
        r.add_via("A_EYE_RX", list(q), 0.6, 0.3)
    files = [REPO / f"hardware/breakout/routes/stage-{n:02d}.json" for n in range(2, 9)]
    status, lines, bad = plane_necks.s8(placement(REPO).board, files + [r])
    assert status == "FAIL" and any("-12V" in str(b) for b in bad), (status, bad)
    status, lines, bad = plane_necks.s8(placement(REPO).board, files)
    assert status == "PASS", bad


def test_stage_08_lane_sees_copper_off_it():
    """Ruling 172 (b)'s lane on the committed stage-8 route file: no A_* copper off F.Cu and
    In2.Cu, none west of x 236 but inside a DAC's box; and the controls: a hub-chain track
    moved onto B.Cu, and one moved 6 mm west, each fail it."""
    mod = stage_module(8)
    route = json.loads((REPO / "hardware/breakout/routes/stage-08.json").read_text())
    assert lane_faults(route, mod) == []
    net = "A_AMB_RCF"
    for how in ("layer", "west"):
        moved = copy.deepcopy(route)
        t = [t for t in moved["tracks"] if t["net"] == net][0]
        if how == "layer":
            t["layer"] = "B.Cu"
        else:
            t["pts"] = [[230.0, y] for _, y in t["pts"]]
        assert {f[0] for f in lane_faults(moved, mod)} == {net}, how


def check_stage_08(root: Path, tmp: Path, waive: str) -> dict:
    """Stage 8's acceptance (task R9; rev B fiber, task 11 batch 3), on `root`'s board as
    built through any later stage. Returns the judge's checks."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(8, root)
    check_routed_on_placement(root, 8)
    assert sorted(mod.DUE) == sorted(STAGE_08_DUE)
    route = json.loads((routes / "stage-08.json").read_text())
    assert route["complete"] == STAGE_08_COMPLETE
    assert sorted(route["due"]) == sorted(STAGE_08_DUE)
    assert not route["zones"]
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    assert nets == set(STAGE_08_COMPLETE) | set(STAGE_08_PARTIAL), sorted(
        nets ^ (set(STAGE_08_COMPLETE) | set(STAGE_08_PARTIAL)))
    # widths: no track under its class's (ANALOG 0.25 for every A_* net, RAIL_BRANCH 0.4)
    assert all(t["width"] >= 0.2 - 1e-9 for t in cu)
    assert all(t["width"] >= 0.25 - 1e-9 for t in cu if t["net"].startswith("A_"))
    assert all(t["width"] >= 0.4 - 1e-9 for t in cu if t["net"] == "-12V")
    # inner layers: In2.Cu only (L3, over L2's AGND; ruling 172 (b)), never In1.Cu, In3.Cu
    # or In4.Cu (the planes, and L4's facing layer, N-17)
    inner = [t for t in cu if t["layer"] not in ("F.Cu", "B.Cu")]
    assert all(t["layer"] == "In2.Cu" for t in inner), inner
    # the analog run's lane (ruling 172 (b)): every A_* net on L1 or L3, east of x 236
    assert lane_faults(route, mod) == [], lane_faults(route, mod)[:10]
    # K-23/vias' own reading: the dividers on F.Cu with no via
    assert not [v for v in vias if v["net"] in K23_NETS]
    assert all(t["layer"] == "F.Cu" for t in cu if t["net"] in K23_NETS)
    # the -12V branches (Notes from R3): every eye clamp diode's pad 1 reaches the -12V plane
    obs = json.loads(kicad(PAD_AT, str(root / BOARD_PCB), ",".join(CLAMP_DIODES))
                     .strip().splitlines()[-1])
    branches = neg12_branches(route, obs)
    assert all(branches.values()), branches
    # K-15 (ruling 195 (a)): the eye inputs beside their return, J19 to the receivers
    assert k15_faults(route, mod) == [], k15_shares(route, mod)
    # the contract: nothing of stage 8's lost from the union over the stages built
    assert set(STAGE_08_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(STAGE_08_COMPLETE) <= set((routes / "complete.nets").read_text().split())
    assert nets <= set((routes / "touched.nets").read_text().split())
    # the judge, partial mode
    code, js, stdout = judge_board(root, tmp / "judge08.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    g10_waits(checks, built_through(root))
    k23 = {cl["key"]: cl for cl in checks["K-23"]["clauses"]}
    for d in STAGE_08_DUE:
        assert k23[d]["status"] == "PASS", (d, k23[d])
        assert len(k23[d]["evidence"]) == 4, k23[d]        # all four pairs judged
    return {"checks": checks}


def test_stage_08_analog_front_ends(tmp_path):
    """Task R9, routing-brief §3 step 8, re-cut for the fiber board (task 11 batch 3, ruling
    189): the eye inputs from J19 with their clamps and grounds as pairs (K-15); the hub
    chain from each DAC output through its gate switch and filter to its receiver or filter
    input, on L1 and L3 east of x 236 (ruling 172 (b)); the microphone chains' inner nets;
    MISC2 and MISC3's dividers laid out symmetrically (K-23: each signal-leg net within
    1.0 mm of its shield-leg twin, with as many vias); and the -12V branches to the clamp
    diodes D23-D28. The judge must PASS the R9 row's column (K-23/length, K-23/vias). Judged
    on the committed board as built through its latest stage, with that stage's waiver."""
    check_stage_08(REPO, tmp_path, stage_waiver(built_through()))


# ---- stage 9 (task R10; rev B, task 10; rev B fiber, task 11d part B3): the distribution ----
STAGE_09_DUE = ["G-16", "G-17"]
# Rev B fiber (ruling 190 (a)): no coax front end, no mux bank, no MISC1 (rulings 83, 157,
# task 2). From each receiver's output on: the eighteen A_* distribution nets to their NI
# buffers (U31-U34, U119), task-PC buffers (U35-U37) and A_ACC's comparator resistor R117;
# each buffer output through its own 100 Ohm (K-19) to J36 (*_NI), J2 (*_TPC) or J58 (*_CAM,
# the camera PCs' copies); the audio: AO_GND_TPC and the J2 halves beside it (K-22, G-17), the
# line-out taps beside their shield legs to J30 and J32; the audio inputs' ADC side (AADC_*)
# and the Intan's two copies (INTAN_AO1, INTAN_AO2). Not stage 7's A_LEVER_NI,
# A_BUTTON_NI, A_ACC_CAM, A_PD1_NI_BUF, A_PD2_NI_BUF or PD1_COMP_PFI.
_CH18 = ["EYE_LX", "EYE_LY", "EYE_RX", "EYE_RY", "EYE_LP", "EYE_RP", "AMB", "ACC", "JOY_X",
         "JOY_Y", "MISC2", "MISC3", "MIC", "MIC2", "LEVER", "BUTTON", "PD1", "PD2"]
_TPC10 = ["EYE_LX", "EYE_LY", "EYE_RX", "EYE_RY", "JOY_X", "JOY_Y", "MISC2", "MISC3", "LEVER",
          "BUTTON"]
AO_NETS = ["AO_L_TPC", "AO_L_BNC", "AO_R_TPC", "AO_R_BNC"]
STAGE_09_COMPLETE = sorted(
    [f"A_{c}" for c in _CH18]
    + [f"A_{c}_NI_BUF" for c in _CH18 if c not in ("PD1", "PD2")]
    + [f"A_{c}_NI" for c in _CH18 if c not in ("LEVER", "BUTTON")]
    + [f"A_{c}_TPC{s}" for c in _TPC10 for s in ("", "_BUF")]
    + ["A_ACC_CAM_BUF", "A_MIC_CAM_BUF", "A_MIC2_CAM_BUF", "A_MIC_CAM", "A_MIC2_CAM"]
    + AO_NETS + ["AO_GND_TPC", "A_MISC2_AOG", "A_MISC3_AOG", "AADC_VREF"]
    + [f"AADC_{c}_{k}" for c in "LR" for k in ("P", "N", "AMP", "F")] + ["AADC_VINL", "AADC_VINR"]
    + [f"INTAN_AO{k}{s}" for k in "12" for s in ("", "_BUF")])
# touched, not complete: AGND (AISENSE's two dedicated traces, K-20)
STAGE_09_PARTIAL = ["AGND"]
# the AGND region, for K-18: stage 2's AGND plane on In1.Cu (s02_planes.agnd_l2_outline(),
# the AGND domain less the K-20 notches round J2.62 and J36.62), read from the module


def agnd_region(root: Path = REPO) -> list:
    return [tuple(q) for q in stage_module(2, root).agnd_l2_outline()]


# K-20: where each AISENSE trace may meet the plane, the buffer bank it senses for (J2's
# the task-PC buffers, J36's the NI buffers): the bank's pad centres, AISENSE_REACH mm wider
# all round, from the board's pads (rev B, task 10)
AISENSE_BANKS = {"J2": ("U35", "U36", "U37"), "J36": ("U31", "U32", "U33", "U34")}
AISENSE_REACH = 4.0
# K-21 (rev B fiber, §15): PD1_COMP_PFI on L6 at constant y to J2 pin 38, "3 mm from every J2
# AI or AO trace outside the pin field, crossing the lane at right angles"
K21_GAP = 3.0
K21_SQUARE_DEG = 80.0       # a crossing within this of square is a right-angle crossing
K21_FIELD_M = 1.0           # J2's pin field: its pad centres, this much wider
# K-22: each audio signal beside its return (ruling 190 (d)): AO_L_TPC and AO_R_TPC beside
# AO_GND_TPC from J2; the line-out taps beside their shield legs (ruling 157 (h)) to J30/J32
K22_PAIRS = {"AO_L_TPC": "AO_GND_TPC", "AO_R_TPC": "AO_GND_TPC",
             "AO_R_BNC": "A_MISC2_AOG", "AO_L_BNC": "A_MISC3_AOG"}
K22_BESIDE = 1.2            # centre to centre (s09.K22_R)
# free round the signal's own pads: the hand-laid runs leave their return for the last 3.61 mm
# (AO_R_TPC at R222) and 3.75 mm (AO_L_BNC at R221) of the way, 1.2 mm of run each past 3.0
K22_ENTRY = 4.0
K22_TOL = 0.05              # the engine's grid pitch
# the share of each signal's whole run within K22_BESIDE of its return on the return's own layer:
# no lower than rev B's floors (0.75, 0.6, 0.5, 0.45), and just under what is laid
K22_SHARE = {"AO_L_TPC": 0.88, "AO_R_TPC": 0.80, "AO_L_BNC": 0.88, "AO_R_BNC": 0.93}
LANE_X = 236.0
# ruling 196 (a) (the user, 2026-12-24): the fifteen long distribution nets and the sixteen NI
# outputs may use L4 (In3.Cu), over L5's +/-12 V; no other net of the stage
L4_ALLOWED = sorted([f"A_{c}" for c in _CH18 if c not in ("BUTTON", "PD1", "PD2")]
                    + [f"A_{c}_NI" for c in _CH18 if c not in ("LEVER", "BUTTON")])


def _segs(route: dict, nets, layers=None) -> list:
    out = []
    for t in route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]:
        if t["net"] in nets and (layers is None or t["layer"] in layers):
            out += [(t["net"], t["layer"], t["width"], a, b) for a, b in zip(t["pts"], t["pts"][1:])]
    return out


def _vias(route: dict) -> list:
    return route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]


def _seg_seg(a, b, c, d) -> float:
    """Least distance between segments ab and cd, 0 where they cross. (Until task 11m it took
    the four end-to-segment distances only: "DRC holds that copper of two nets never crosses".
    A held way is no copper yet, so DRC never sees it, and stage 11's FAN_WAY crossed two of
    stage 7's tracks at 6 to 12 mm from every end. test_seg_seg_sees_a_crossing.)"""
    def ps(p, q, r):
        vx, vy = r[0] - q[0], r[1] - q[1]
        ll = vx * vx + vy * vy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - q[0]) * vx + (p[1] - q[1]) * vy) / ll))
        return math.hypot(p[0] - q[0] - t * vx, p[1] - q[1] - t * vy)

    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0.0
    return min(ps(a, c, d), ps(b, c, d), ps(c, a, b), ps(d, a, b))


def _inside(x, y, poly) -> bool:
    inside = False
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


def beside_share(route: dict, net: str, other: str, gap: float) -> float:
    """The share of `net`'s routed length whose points (every 0.1 mm) lie within `gap`,
    centre to centre, of `other`'s copper on the same layer (K-22)."""
    mine = _segs(route, [net])
    theirs = _segs(route, [other])
    tot = near = 0.0
    for _, layer, _, a, b in mine:
        L = math.dist(a, b)
        n = max(1, int(L / 0.1))
        for k in range(n):
            q = (a[0] + (b[0] - a[0]) * (k + 0.5) / n, a[1] + (b[1] - a[1]) * (k + 0.5) / n)
            tot += L / n
            if any(l2 == layer and _seg_seg(q, q, c, d) <= gap for _, l2, _, c, d in theirs):
                near += L / n
    return near / tot if tot else 0.0


def aisense_ends(route: dict, pads: dict) -> dict:
    """K-20: from J2.62 and J36.62, this stage's AGND copper followed (tracks end to end or
    end to segment, through vias) to its vias: {connector: [via, ...]}."""
    segs = [(a, b, w / 2) for _, _, w, a, b in _segs(route, ["AGND"])]
    vias = [v["at"] for v in route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
            if v["net"] == "AGND"]
    out = {}
    for j in ("J2", "J36"):
        pad = pads[f"{j}.62"]
        todo = [i for i, (a, b, w) in enumerate(segs) if min(math.dist(a, pad),
                                                              math.dist(b, pad)) <= 0.75]
        seen, found = set(todo), []
        while todo:
            i = todo.pop()
            a, b, w = segs[i]
            for v in vias:
                if min(math.dist(v, a), math.dist(v, b)) <= 0.31 and v not in found:
                    found.append(v)
            for k, (c, d, u) in enumerate(segs):
                if k not in seen and (any(_on_seg(q, c, d, u + 0.01) for q in (a, b))
                                      or any(_on_seg(q, a, b, w + 0.01) for q in (c, d))):
                    seen.add(k)
                    todo.append(k)
        out[j] = found
    return out


# In1.Cu carries no track (S-6, K-18). Rev A's one exception, each mux's -12V branch from
# its pin-27 via to the -12V strip (the user, 2026-11-28), went with the mux bank: ruling 94
# retired it, and this check replaces rev A's check of the branches (rev B, task 10). Prints
# JSON: every In1.Cu track segment and arc, any net.
IN1_COPPER = r"""
import json, sys, pcbnew
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
segs, arcs = [], []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA" or t.GetLayer() != b.GetLayerID("In1.Cu"):
        continue
    a, c = t.GetStart(), t.GetEnd()
    row = [t.GetNetname(), round(mm(t.GetWidth()), 4), [mm(a.x), mm(a.y)], [mm(c.x), mm(c.y)]]
    (arcs if t.GetClass() == "PCB_ARC" else segs).append(row)
print(json.dumps({"segs": segs, "arcs": arcs}))
"""


# The arc control: a copy of the board with one -12V In1.Cu arc, 0.4 mm, from a point
# (argument 3, JSON) 1 mm east and back through a point 0.5 mm north.
ADD_IN1_ARC = r"""
import json, sys, pcbnew
F = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
x, y = json.loads(sys.argv[3])
a = pcbnew.PCB_ARC(b)
a.SetStart(pcbnew.VECTOR2I(F(x), F(y)))
a.SetMid(pcbnew.VECTOR2I(F(x + 0.5), F(y - 0.5)))
a.SetEnd(pcbnew.VECTOR2I(F(x + 1.0), F(y)))
a.SetWidth(F(0.4))
a.SetLayer(b.GetLayerID("In1.Cu"))
a.SetNet(b.GetNetsByName()["-12V"])
b.Add(a)
b.Save(sys.argv[2])
"""


def in1_copper(root: Path) -> dict:
    return json.loads(kicad(IN1_COPPER, str(root / BOARD_PCB)).strip().splitlines()[-1])


def in1_check(d: dict) -> None:
    """In1.Cu carries no track and no arc, of any net."""
    assert not d["segs"] and not d["arcs"], (d["segs"][:6], d["arcs"][:6])


def k22_faults(route: dict, pads: dict) -> list:
    """K-22 (ruling 190 (d)) on stage 9's route file: [(signal, what, value)] for each audio
    signal with a point neither within K22_BESIDE of its return's copper or pads (any layer)
    nor within K22_ENTRY of its own pads, or beside its return on the same layer for less
    than its K22_SHARE of its length. `pads`: {"REF.NUM": [x, y]} with each net's pads,
    as {net: [[x, y], ...]}."""
    bad = []
    for sig, ret in K22_PAIRS.items():
        rs = [(a, b) for _, _, _, a, b in _segs(route, [ret])]
        rs += [(v["at"], v["at"]) for v in _vias(route) if v["net"] == ret]
        rs += [(q, q) for q in pads[ret]]
        own = pads[sig]
        off = []
        for _, _, _, a, b in _segs(route, [sig]):
            n = max(1, int(math.dist(a, b) / 0.1))
            for k in range(n + 1):
                q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                if not (any(_seg_d(q, c, d) <= K22_BESIDE + K22_TOL for c, d in rs)
                        or any(math.dist(q, o) <= K22_ENTRY + K22_TOL for o in own)):
                    off.append(q)
        if off:
            bad.append((sig, "off its return", off[:3]))
        share = beside_share(route, sig, ret, K22_BESIDE + K22_TOL)
        if share < K22_SHARE[sig]:
            bad.append((sig, "same-layer share", round(share, 3)))
    return bad


def k21_faults(route: dict, pfi: list, field: tuple) -> list:
    """K-21 on stage 9's J2 AI and AO copper (the *_TPC nets, the AO_*_TPC pair and
    AO_GND_TPC): [(net, point)] for each point outside J2's pin field `field` within K21_GAP
    of PD1_COMP_PFI's copper `pfi` ([(a, b)]) whose own segment does not cross PFI within
    K21_SQUARE_DEG of square."""
    nets = [n for n in STAGE_09_COMPLETE if n.endswith("_TPC") and n.startswith("A_")] \
        + ["AO_L_TPC", "AO_R_TPC", "AO_GND_TPC"]
    x0, y0, x1, y1 = field

    def square(a, b):
        for c, d in pfi:
            if _seg_seg(a, b, c, d) > 1e-9:
                continue
            u = (b[0] - a[0], b[1] - a[1])
            v = (d[0] - c[0], d[1] - c[1])
            lu, lv = math.hypot(*u), math.hypot(*v)
            if lu and lv:
                cos = abs(u[0] * v[0] + u[1] * v[1]) / lu / lv
                if math.degrees(math.acos(min(1.0, cos))) >= K21_SQUARE_DEG:
                    return True
        return False
    bad = []
    for net, _, _, a, b in _segs(route, nets):
        n = max(1, int(math.dist(a, b) / 0.1))
        ok = None
        for k in range(n + 1):
            q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            if x0 <= q[0] <= x1 and y0 <= q[1] <= y1:
                continue
            if min(_seg_d(q, c, d) for c, d in pfi) < K21_GAP:
                if ok is None:
                    ok = square(a, b)
                if not ok:
                    bad.append((net, q))
                    break
    return bad


def pfi_copper(root: Path) -> list:
    """PD1_COMP_PFI's segments east of the split, from stage 7's route file."""
    r = json.loads((root / "hardware/breakout/routes/stage-07.json").read_text())
    return [(a, b) for _, _, _, a, b in _segs(r, ["PD1_COMP_PFI"]) if max(a[0], b[0]) > 232.0]


def lane9_faults(route: dict, mod) -> list:
    """Ruling 172 (b), 190 (b), 196 (a) on stage 9's route file: [(net, layer, point)] for each
    track point or via off the lane: on a layer other than F.Cu or In2.Cu (or In3.Cu, for the
    nets of L4_ALLOWED), or west of LANE_X but inside one of its own net's windows
    (mod.lane_windows()). The AADC_* and INTAN_* nets are not the analog run's: any x."""
    def ok(q, net):
        return net.startswith(("AADC_", "INTAN_")) or q[0] >= LANE_X - 1e-9 or any(
            w[0] <= q[0] <= w[2] and w[1] <= q[1] <= w[3] for w in mod.lane_windows(net))
    bad = []
    for t in route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]:
        if t["layer"] not in ("F.Cu", "In2.Cu") + (("In3.Cu",) if t["net"] in L4_ALLOWED else ()):
            bad.append((t["net"], t["layer"], t["pts"][0]))
        bad += [(t["net"], t["layer"], q) for q in t["pts"] if not ok(q, t["net"])]
    for v in route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]:
        if not ok(v["at"], v["net"]):
            bad.append((v["net"], "via", v["at"]))
    return bad


def net_pad_points(root: Path, nets) -> dict:
    """{net: [[x, y], ...]} of each net's pads on `root`'s board, from the contract."""
    contract = json.loads((root / "hardware/breakout/netlist-contract.json").read_text())
    refs = sorted({r for n in nets for r, *_ in contract["nets"][n]})
    obs = json.loads(kicad(PAD_AT, str(root / BOARD_PCB), ",".join(refs)).strip().splitlines()[-1])
    return {n: [obs[f"{r}.{p}"] for r, p, *_ in contract["nets"][n]] for n in nets}


def k19_faults(route: dict, pads: dict) -> list:
    """K-19 on stage 9's own copper: [(net, what)] for each buffer output that is not joined,
    from the op-amp's output pin to its 100 Ohm, on F.Cu alone, or whose shortest such way is
    over JOIN_MM. `pads`: {net: (resistor pad, op-amp pad, the net's pads' boxes)}. Two tracks
    that end in one pad of the net (the op-amp's feedback pin) are joined by it, at the distance
    between them."""
    def hop(s1, s2, boxes):
        d = _seg_seg(*s1, *s2)
        if d <= 0.13:
            return 0.0
        return d if any(min(_box_d(q, x) for q in s1) <= 1e-6
                        and min(_box_d(q, x) for q in s2) <= 1e-6 for x in boxes) else None
    bad = []
    for net, (a, b, boxes) in pads.items():
        segs = [(p, q) for _, _, _, p, q in _segs(route, [net], ("F.Cu",))]
        # distances along the copper, by the segments' touching ends
        best, todo = {}, []
        for i, (p, q) in enumerate(segs):
            if min(_seg_d(a, p, q), math.dist(a, p), math.dist(a, q)) <= 1.1:
                best[i] = math.dist(p, q)
                todo.append(i)
        while todo:
            i = todo.pop()
            for k, (c, d) in enumerate(segs):
                h = None if k == i else hop(segs[i], (c, d), boxes)
                if h is not None:
                    L = best[i] + h + math.dist(c, d)
                    if L < best.get(k, 1e9) - 1e-9:
                        best[k] = L
                        todo.append(k)
        ends = [L for i, L in best.items() if _seg_d(b, *segs[i]) <= 1.1]
        if not ends:
            bad.append((net, "no F.Cu join"))
        elif min(ends) > JOIN_MM:
            bad.append((net, round(min(ends), 2)))
    return bad


def k19_pads(root: Path = REPO) -> dict:
    """{buffer output net: (its 100 Ohm's pad, its op-amp's output pad, its pads' boxes)} for
    stage 9's own."""
    pads = {f"{p.ref}.{p.num}": p for p in stage_module(9, root).placed._board()["pads"].values()}
    out = {}
    for r, u in K19_JOINS:
        net = pads[u].net
        if net in STAGE_09_COMPLETE:
            k = next(f"{r}.{i}" for i in "12" if pads[f"{r}.{i}"].net == net)
            out[net] = ((pads[k].x, pads[k].y), (pads[u].x, pads[u].y),
                        [p.box for p in pads.values() if p.net == net])
    return out


def check_stage_09(root: Path, tmp: Path, waive: str) -> dict:
    """Stage 9's acceptance (task R10; rev B fiber, task 11d part B3), on `root`'s board as
    built through any later stage. Returns the measured K-18 to K-22 evidence and the judge's
    checks."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(9, root)
    check_routed_on_placement(root, 9)
    assert sorted(mod.DUE) == sorted(STAGE_09_DUE)
    route = json.loads((routes / "stage-09.json").read_text())
    assert route["complete"] == STAGE_09_COMPLETE
    assert sorted(route["due"]) == sorted(STAGE_09_DUE)
    assert not route["zones"]
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    assert nets == set(STAGE_09_COMPLETE) | set(STAGE_09_PARTIAL), sorted(
        nets ^ (set(STAGE_09_COMPLETE) | set(STAGE_09_PARTIAL)))
    # widths: ANALOG 0.25 for the A_* nets and the audio pair (N-7), else 0.2
    assert all(t["width"] >= 0.2 - 1e-9 for t in cu)
    assert all(t["width"] >= 0.25 - 1e-9 for t in cu
               if t["net"].startswith(("A_", "AADC_", "INTAN_")) or t["net"] in AO_NETS)
    # the lane (ruling 172 (b), 190 (b)): L1 and L3, east of x 236 but each pad's window; and
    # L4 for the nets of ruling 196;
    # and In1.Cu carries no track, here or on the board (S-6, K-18; ruling 94)
    assert lane9_faults(route, mod) == [], lane9_faults(route, mod)[:10]
    in1_check(in1_copper(root))
    # K-18: every track and via of the stage over the AGND region, its whole length; the Intan's
    # two outputs (INTAN_AO*, past U39 and U41 on the island) over the island's INTAN_GND
    region = agnd_region(root)
    island = [tuple(q) for q in stage_module(2, root).INTAN_OUTLINE]

    def over(net):
        return island if net.startswith("INTAN_") else region
    out_of = []
    for net, layer, w, a, b in _segs(route, [n for n in nets if n != "AGND"]):
        n = max(1, int(math.dist(a, b) / 0.1))
        for k in range(n + 1):
            q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            if not _inside(*q, over(net)):
                out_of.append((net, layer, q))
                break
    out_of += [(v["net"], "via", v["at"]) for v in vias
               if v["net"] != "AGND" and not _inside(*v["at"], over(v["net"]))]
    assert not out_of, out_of[:10]
    # K-19: each buffer output joined to its own 100 Ohm at the op-amp, on F.Cu
    assert k19_faults(route, k19_pads(root)) == []
    # K-20: each AISENSE pin (J2.62, J36.62) reaches AGND by its own trace to a via at its
    # buffer bank, and this stage's AGND copper is those two traces only
    refs = ["J2", "J36"] + [r for rs in AISENSE_BANKS.values() for r in rs]
    obs = json.loads(kicad(PAD_AT, str(root / BOARD_PCB), ",".join(refs)).strip().splitlines()[-1])
    ends = aisense_ends(route, obs)
    for j, bank in AISENSE_BANKS.items():
        ps = [q for k, q in obs.items() if k.split(".")[0] in bank]
        x0, y0 = min(q[0] for q in ps) - AISENSE_REACH, min(q[1] for q in ps) - AISENSE_REACH
        x1, y1 = max(q[0] for q in ps) + AISENSE_REACH, max(q[1] for q in ps) + AISENSE_REACH
        assert ends[j] and all(x0 <= v[0] <= x1 and y0 <= v[1] <= y1 for v in ends[j]), (j, ends)
    agnd_vias = [v["at"] for v in vias if v["net"] == "AGND"]
    assert sorted(map(tuple, agnd_vias)) == sorted(tuple(v) for j in ends for v in ends[j])
    # K-21: the J2 AI and AO traces 3 mm off PD1_COMP_PFI outside J2's pin field, but where
    # they cross it square
    j2 = [q for k, q in obs.items() if k.startswith("J2.")]
    field = (min(q[0] for q in j2) - K21_FIELD_M, min(q[1] for q in j2) - K21_FIELD_M,
             max(q[0] for q in j2) + K21_FIELD_M, max(q[1] for q in j2) + K21_FIELD_M)
    pfi = pfi_copper(root)
    assert pfi
    k21 = k21_faults(route, pfi, field)
    assert not k21, k21[:10]
    # K-22: each audio signal beside its return
    pads = net_pad_points(root, sorted(set(K22_PAIRS) | set(K22_PAIRS.values())))
    k22 = k22_faults(route, pads)
    assert not k22, k22
    shares = {n: round(beside_share(route, n, r, K22_BESIDE + K22_TOL), 3)
              for n, r in K22_PAIRS.items()}
    # the contract: nothing of stage 9's lost from the union over the stages built
    assert set(STAGE_09_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(STAGE_09_COMPLETE) <= set((routes / "complete.nets").read_text().split())
    assert nets <= set((routes / "touched.nets").read_text().split())
    # the judge, partial mode: G-16 and G-17 PASS (and every other due item, by exit 0)
    code, js, stdout = judge_board(root, tmp / "judge09.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    g10_waits(checks, built_through(root))
    for d in STAGE_09_DUE:
        assert checks[d]["status"] == "PASS", (d, checks[d])
    g16 = {cl["key"]: cl["status"] for cl in checks["G-16"]["clauses"]}
    assert g16 == {"G-16/pin62": "PASS", "G-16/bare": "PASS"}, g16
    g17 = {cl["key"]: cl["status"] for cl in checks["G-17"]["clauses"]}
    assert g17 == {"G-17/own-pour": "PASS", "G-17/touch": "PASS"}, g17
    return {"checks": checks, "k22": shares, "aisense": ends}


def test_stage_09_analog_distribution(tmp_path):
    """Task R10, routing-brief §3 step 9, re-cut for the fiber board (task 11d part B3,
    rulings 190, 196): the distribution from each receiver to its buffers (K-18 to K-22, G-16,
    G-17), on L1 and L3 over AGND east of x 236 (ruling 172 (b)); each buffer output through
    its own 100 Ohm to its own connector pin (K-19); AISENSE (J2.62, J36.62) by its own trace
    to a via at its buffer bank (K-20); the J2 AI and AO traces 3 mm off PD1_COMP_PFI but
    where they cross it square (K-21); each audio signal beside its return (K-22), AO_GND_TPC
    a trace with no pour (G-17); no copper on J2's and J36's unused pins (G-16). The judge
    must PASS the R10 row's column (G-16, G-17). Judged on the committed board as built
    through its latest stage, with that stage's waiver."""
    check_stage_09(REPO, tmp_path, stage_waiver(built_through()))


def test_stage_09_controls():
    """The negative controls for stage 9's own readings, on the committed route file: the
    lane (an A_EYE_LX track moved onto B.Cu, one moved 10 mm west), K-21 (a J2 AI trace laid
    along PD1_COMP_PFI 1.5 mm off it) and K-22 (AO_R_BNC moved 3 mm off its shield leg)."""
    if not (REPO / "hardware/breakout/routes/stage-09.json").exists():
        pytest.skip("stage 9 is not routed")
    mod = stage_module(9)
    route = json.loads((REPO / "hardware/breakout/routes/stage-09.json").read_text())
    assert lane9_faults(route, mod) == []
    joins = k19_pads()
    assert k19_faults(route, joins) == []
    cut = copy.deepcopy(route)                           # K-19: one output's copper taken off
    cut["tracks"] = [t for t in cut["tracks"] if t["net"] != "A_LEVER_NI_BUF"]
    assert {f[0] for f in k19_faults(cut, joins)} == {"A_LEVER_NI_BUF"}
    l4 = copy.deepcopy(route)                            # ruling 196 (a): a net not on its list
    next(t for t in l4["tracks"] if t["net"] == "A_EYE_LX_TPC")["layer"] = "In3.Cu"
    assert {f[0] for f in lane9_faults(l4, mod)} == {"A_EYE_LX_TPC"}
    for how in ("layer", "west"):
        moved = copy.deepcopy(route)
        t = max((t for t in moved["tracks"] if t["net"] == "A_EYE_LX"),
                key=lambda t: math.dist(t["pts"][0], t["pts"][-1]))
        if how == "layer":
            t["layer"] = "B.Cu"
        else:
            t["pts"] = [[x - 70.0, y] for x, y in t["pts"]]
        assert {f[0] for f in lane9_faults(moved, mod)} == {"A_EYE_LX"}, how
    pfi = pfi_copper(REPO)
    field = mod.pin_field("J2")
    assert k21_faults(route, pfi, field) == []
    (a, b) = max(pfi, key=lambda s: math.dist(*s))       # PFI's long run at constant y
    along = copy.deepcopy(route)
    along["tracks"].append({"net": "A_JOY_X_TPC", "layer": "F.Cu", "width": 0.25,
                            "pts": [[a[0] + 5.0, a[1] + 1.5], [a[0] + 15.0, a[1] + 1.5]]})
    assert {f[0] for f in k21_faults(along, pfi, field)} == {"A_JOY_X_TPC"}
    pads = net_pad_points(REPO, sorted(set(K22_PAIRS) | set(K22_PAIRS.values())))
    assert k22_faults(route, pads) == []
    off = copy.deepcopy(route)
    for t in off["tracks"]:
        if t["net"] == "AO_R_BNC":
            t["pts"] = [[x + 3.0, y] for x, y in t["pts"]]
    for f in off["fixed"]:
        if "track" in f and f["track"]["net"] == "AO_R_BNC":
            f["track"]["pts"] = [[x + 3.0, y] for x, y in f["track"]["pts"]]
    assert "AO_R_BNC" in {f[0] for f in k22_faults(off, pads)}


@pytest.mark.parametrize("ref, how", [("J2", "north"), ("J36", "turn"), ("U20", "north"),
                                      ("R274", "turn"), ("J30", "north")])
def test_stage_09_arrangement_sees_a_moved_part(monkeypatch, ref, how):
    """fixed() calls arrangement() first, which holds every part a hand-laid piece of stage 9
    starts from or passes tightly (PLANNED_AT). It passes on the placed board; one of them
    turned 180 degrees or moved 1 mm north stops the stage."""
    mod = stage_module(9)
    mod.fixed()
    at, box = _turned(mod.placed, ref, how)
    monkeypatch.setattr(mod.placed, "at", at)
    monkeypatch.setattr(mod.placed, "box", box)
    with pytest.raises(AssertionError):
        mod.fixed()


N13_MM = 0.6


def n13_faults(routes: list, nets: set) -> list:
    """N-13, copper to copper between tracks and vias: [(net, other, layer, gap)] where an
    outer-layer track or via of `nets` (panel nets) stands under N13_MM from another net's."""
    def pieces(net_ok):
        out = []
        for r in routes:
            for t in r["tracks"] + [f["track"] for f in r["fixed"] if "track" in f]:
                if t["layer"] in ("F.Cu", "B.Cu") and net_ok(t["net"]):
                    out += [(t["net"], (t["layer"],), a, b, t["width"] / 2)
                            for a, b in zip(t["pts"], t["pts"][1:])]
            for v in r["vias"] + [f["via"] for f in r["fixed"] if "via" in f]:
                if net_ok(v["net"]):
                    out.append((v["net"], ("F.Cu", "B.Cu"), v["at"], v["at"], v["size"] / 2))
        return out
    bad = []
    everything = pieces(lambda n: True)
    for n, ls, a, b, h in pieces(lambda n: n in nets):
        for m, ms, c, d, k in everything:
            on = set(ls) & set(ms)
            r = h + k + N13_MM
            if m == n or not on or min(c[0], d[0]) > max(a[0], b[0]) + r or \
                    max(c[0], d[0]) < min(a[0], b[0]) - r or \
                    min(c[1], d[1]) > max(a[1], b[1]) + r or max(c[1], d[1]) < min(a[1], b[1]) - r:
                continue
            gap = _seg_seg(a, b, c, d)
            if gap - h - k < N13_MM - 1e-3:
                bad.append((n, m, sorted(on)[0], round(gap - h - k, 3)))
    return bad


def test_stage_09_keeps_n13():
    """N-13, unchanged by ruling 196: 0.6 mm on the outer layers round every panel net stage 9
    lays (J2's, J36's and J58's). The controls: another net's track 0.5 mm beside one of them,
    and a via."""
    files = sorted((REPO / "hardware/breakout/routes").glob("stage-*.json"))
    routes = [json.loads(f.read_text()) for f in files]
    if not any(r["stage"] == 9 for r in routes):
        pytest.skip("stage 9 is not routed")
    mod = stage_module(9)
    panel = set(mod.CONN) | set(mod.AO_TPC) | {"AO_GND_TPC"}
    assert n13_faults(routes, panel) == []
    t = max((t for r in routes for t in r["tracks"] if t["net"] in panel
             and t["layer"] == "F.Cu"), key=lambda t: math.dist(t["pts"][0], t["pts"][1]))
    a, b = t["pts"][:2]
    L = math.dist(a, b)
    n = ((a[1] - b[1]) / L, (b[0] - a[0]) / L)
    d = t["width"] / 2 + 0.125 + 0.5
    near = {"net": "A_CONTROL", "layer": "F.Cu", "width": 0.25,
            "pts": [[q[0] + d * n[0], q[1] + d * n[1]] for q in (a, b)]}
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    e = t["width"] / 2 + 0.3 + 0.5
    via = {"net": "A_CONTROL", "at": [m[0] + e * n[0], m[1] + e * n[1]], "size": 0.6, "drill": 0.3}
    for extra in ({"tracks": [near], "vias": [], "fixed": []},
                  {"tracks": [], "vias": [via], "fixed": []}):
        got = n13_faults(routes + [extra], panel)
        assert (t["net"], "A_CONTROL", "F.Cu", 0.5) in got, got


# Stage 10's and 11's short joins in stage 9's lane: same-net pads within 5 mm of each other that
# F.Cu joins with no via once stage 8 is laid (the accelerometer's comparator and clamp, the
# DACs' reference capacitors, the -5V sentry, the power-good LEDs, the stimulation trigger)
LATER_JOINS_09 = (
    ("D50.3", "R312.1"), ("D50.3", "U91.4"), ("R310.2", "U91.3"), ("D50.1", "U91.1"),
    ("C225.2", "D53.2"), ("C225.2", "R313.1"), ("C225.2", "U91.2"), ("R118.1", "TP22.1"),
    ("R118.1", "U54.13"), ("C223.1", "R117.2"), ("C223.1", "R118.2"), ("C223.1", "U54.11"),
    ("C194.1", "U80.26"), ("C271.1", "U116.26"), ("D40.2", "R192.2"), ("D41.2", "R193.2"),
    ("D39.3", "U75.2"), ("R187.2", "U75.2"), ("U83.8", "U83.9"), ("U88.4", "U88.7"),
    ("U88.14", "U88.17"), ("U89.4", "U89.7"), ("U89.14", "U89.17"), ("U117.4", "U117.7"),
    ("R304.1", "U83.10"), ("R263.1", "U75.15"), ("TP15.1", "U75.15"))


def test_stage_09_leaves_the_later_joins_open():
    """Stage 9's copper cuts none of the later stages' short joins off: each of LATER_JOINS_09 has
    after it the F.Cu way it had before, within 0.3 mm. The control: a track across R118.2 to
    U54.11's way (through C223.1's join) lengthens or closes it."""
    if built_through() < 9:
        pytest.skip("stage 9 is not built")
    before, after = _via_free(8, LATER_JOINS_09), _via_free(9, LATER_JOINS_09)
    assert all(v is not None for v in before.values()), before
    worse = {k: (before[k], v) for k, v in after.items() if v is None or v > before[k] + 0.3}
    assert worse == {}, worse
    pads = {f"{p.ref}.{p.num}": p for p in stage_module(9).placed._board()["pads"].values()}
    pair = ("C223.1", "U54.11")
    p, q = pads[pair[0]], pads[pair[1]]
    d = math.dist((p.x, p.y), (q.x, q.y))
    n = ((q.y - p.y) / d, -(q.x - p.x) / d)
    m = ((p.x + q.x) / 2, (p.y + q.y) / 2)
    cut = _via_free(9, [pair], [("AGND", [(m[0] - 4 * n[0], m[1] - 4 * n[1]),
                                          (m[0] + 4 * n[0], m[1] + 4 * n[1])])])
    assert cut[pair] is None or cut[pair] > after[pair] + 0.3, cut


def test_stage_09_leaves_the_planes_whole():
    """S-8 with stage 9's copper on the board: no plane split, every contact through 2.0 mm (the
    judge's own reading). The control: eight vias of another net in a ring round one AISENSE via
    (K-20), 1.6 mm off it, leave that contact too little copper, and it is refused by name."""
    if built_through() < 9:
        pytest.skip("stage 9 is not built")
    status, _, refused = plane_s8(REPO)
    assert status == "PASS", refused[:10]
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.stage import RouteResult
    route = json.loads((REPO / "hardware/breakout/routes/stage-09.json").read_text())
    x, y = next(v["at"] for v in route["vias"] if v["net"] == "AGND")
    r = RouteResult()
    for k in range(8):
        a = 2 * math.pi * k / 8
        r.add_via("A_BUTTON", (x + 1.6 * math.cos(a), y + 1.6 * math.sin(a)), 0.6, 0.3)
    status, _, refused = plane_s8(REPO, [r])
    assert status == "FAIL" and any(
        e.startswith("AGND on In1.Cu") and f"({x:.2f}, {y:.2f})" in e for e in refused), refused


def quiet_nodes(root: Path = REPO):
    sys.path.insert(0, str(root))
    from hardware.gen.route import quiet_nodes as q
    return q


def contract_of_board(root: Path = REPO) -> dict:
    return json.loads((root / "hardware/breakout/netlist-contract.json").read_text())


def test_quiet_nodes_model(monkeypatch):
    """Ruling 196 (c)'s model against values worked out by hand from the schematic's parts: a
    difference amplifier's input node (10k and 10k, noise gain 2), a summing junction (its 13.3k
    feedback), an RC's middle node, an op-amp's output, a net behind 100 Ohm; and its facing
    table is the judge's, the one-layer tables facing_capacitance.py's."""
    q = quiet_nodes()
    z = q.transimpedance(contract_of_board())
    for net, ohm in (("A_MIC2_DAP", 10e3), ("AADC_R_N", 13.3e3), ("AADC_R_P", 13.3e3),
                     ("A_PD2_RC1", 10.6e3), ("A_PD2", 25.9e3), ("A_EYE_LX_CLAMP", 980.0)):
        assert z[net] == pytest.approx(ohm, rel=0.02), (net, z[net])
    assert max(z[n] for n in ("A_EYE_LX", "A_MIC2", "A_EYE_LX_NI", "A_JOY_X_RCF")) < 100.0
    text = (REPO / "hardware/gen/judge_layout.py").read_text()
    m = re.search(r"^FACING_PF_PER_MM = (\(.*?\)\))$", text, re.M | re.S)
    assert ast.literal_eval(m[1]) == q.FACING_PF_PER_MM
    monkeypatch.syspath_prepend(str(REPO / "hardware/gen"))
    fc = pytest.importorskip("facing_capacitance")
    for table, outer in ((q.BESIDE_INNER, False), (q.BESIDE_OUTER, True)):
        assert tuple(d for d, _ in table) == fc.BESIDE
        assert dict(table)[0.45] == pytest.approx(fc.beside(0.45, outer, tol=1e-6)[1], abs=2e-4)
    assert max(z[n] for n in ("A_ACC_RCF_SKP", "A_ACC_RCF_SKN")) < 50e3        # U91 left out
    # a fuse conducts (ruling 200): FAN_12V_RAW is +12V through F1, no node. The control: F1 as an unknown part
    assert z.get("FAN_12V_RAW", 0.0) < 1.0
    monkeypatch.setattr(q, "FUSE_OHM", 1e12)
    assert q.transimpedance(contract_of_board())["FAN_12V_RAW"] > 1e4
    assert q.steps(z["AADC_R_N"], 0.333) == pytest.approx(9.1, abs=0.1)


OLD_LY_NI = [[294.1, 17.05], [298.65, 21.6], [298.65, 24.35], [298.25, 24.75], [298.1, 24.75],
             [296.5, 26.35], [296.5, 28.7]]


def quiet_pads(root: Path = REPO) -> list:
    """[(net, box, None if plated through)] of the placed board's pads, for quiet_nodes."""
    pads = stage_module(9, root).placed._board()["pads"].values()
    return [(p.net, (p.box[:2], p.box[2:]), ("F.Cu",) if p.kind == "smd" else None)
            for p in pads if p.net]


def test_quiet_nodes_stay_under_two_steps():
    """Ruling 196 (c) (the user, 2026-12-24: "about 2 steps" at worst), on every route file built
    and every layer: from all other analog signals together, at 10 V and 10 kHz, no node takes
    more than MAX_STEPS once a stage's copper is in; and no L4 track of an analog net comes within
    KEEP_MM of a high-impedance node. The five eye clamps are listed by name with their totals."""
    q = quiet_nodes()
    assert (q.KEEP_MM, q.MAX_STEPS, q.FULL_SCALE, q.FREQ) == (1.0, 2.0, 10.0, 10e3)
    assert set(q.LISTED) == {f"A_EYE_{e}_CLAMP" for e in ("LX", "LY", "LP", "RX", "RP")}
    assert q.LISTED_ADD == 0.1
    files = sorted((REPO / "hardware/breakout/routes").glob("stage-*.json"))
    routes = [json.loads(f.read_text()) for f in files]
    contract, pads = contract_of_board(), quiet_pads()
    for k, r in enumerate(routes):
        assert q.faults(routes[:k], r, contract, pads) == [], r["stage"]
    built = q.sums(routes, contract, pads)
    for node, steps in q.LISTED.items():        # the list is the board's, not a wider licence
        assert steps - 0.02 <= built[node][0] <= steps + q.LISTED_ADD, node


def _copper(*pieces) -> dict:
    """A route file of (net, layer, a, b) tracks and (net, at) vias."""
    return {"fixed": [], "tracks": [{"net": p[0], "layer": p[1], "width": 0.25, "pts": [*p[2:]]}
                                    for p in pieces if len(p) == 4],
            "vias": [{"net": p[0], "at": p[1], "size": 0.6, "drill": 0.3}
                     for p in pieces if len(p) == 2]}


def test_quiet_nodes_refuse_a_pad_in_another_form():
    """Ruling 202 (g): a pad's box is two corners. Four plain numbers, which the model once read as
    a thin track across the pad, are refused, and so are corners the wrong way round and one
    layer's name in place of a tuple of them."""
    q, contract = quiet_nodes(), contract_of_board()
    copper = [_copper(("A_PD2", "F.Cu", [0, 0], [4, 0]))]
    good = ("A_EYE_RY", ((1.0, 0.5), (2.0, 1.5)), ("F.Cu",))
    assert q.sums(copper, contract, [good]) and q.faults([], copper[0], contract, [good]) is not None
    for bad in [("A_EYE_RY", (1.0, 0.5, 2.0, 1.5), ("F.Cu",)),
                ("A_EYE_RY", ((2.0, 1.5), (1.0, 0.5)), ("F.Cu",)),
                ("A_EYE_RY", ((1.0, 0.5), (2.0, 1.5)), "F.Cu")]:
        for call in (lambda: q.sums(copper, contract, [bad]),
                     lambda: q.faults([], copper[0], contract, [bad])):
            with pytest.raises(ValueError, match="is not a pad"):
                call()


def test_quiet_nodes_controls():
    """What the rule must see, one control each, on copper of its own."""
    q = quiet_nodes()
    contract = contract_of_board()
    F, L3, L4, L6 = "F.Cu", "In2.Cu", "In3.Cu", "B.Cu"

    def faults(*pieces, pads=()):
        return {(b[0], b[2] if b[0] == "faces" else b[1])
                for b in q.faults([], _copper(*pieces), contract, list(pads))}

    def beside(node, layer, d, L=10.0, on=L4):
        return faults((node, layer, [0, 0], [L, 0]), ("A_EYE_RY", on, [0, d], [L, d]))
    # an L4 track along a node on L3: both; 0.9 mm beside it, the distance; 3 mm, nothing
    both = {("faces", "A_PD2"), ("steps", "A_PD2")}
    assert beside("A_PD2", L3, 0.0) == both
    assert ("faces", "A_PD2") in beside("A_PD2", L3, 0.9)
    assert beside("A_PD2", L3, 3.0) == set()
    # a node's via, with no L3 track at it; a plated pad
    assert faults(("A_PD2", [0, 0]), ("A_EYE_RY", L4, [-5, 0.63], [5, 0.63])) == both
    assert faults(("A_PD2", [0, 0]), ("A_EYE_RY", L4, [-5, 2.5], [5, 2.5])) == set()
    pad = ("A_MISC2_SHLD_DIV", ((-0.85, -0.85), (0.85, 0.85)), None)
    assert ("faces", pad[0]) in faults(("A_EYE_RY", L4, [-5, 1.3], [5, 1.3]), pads=[pad])
    # a node on L4; two on one layer, L3, L1 and L6
    assert beside("A_PD2", L4, 0.45) == both
    for layer in (L3, F, L6):
        assert beside("A_PD2", layer, 0.45, on=layer) == {("steps", "A_PD2")}, layer
    assert beside("A_PD2", F, 0.45, on=L3) == set()             # L2 stands between
    # the jumper headers' nets are nodes
    for net in (f"A_MISC{k}_{x}" for k in "23" for x in ("DIV", "MID", "SHLD_DIV", "SHLD_MID")):
        assert ("faces", net) in beside(net, L3, 0.3), net
    # several aggressors on one node: each alone passes, two do not
    hop = ("A_PD2", L3, [0, 0], [4, 0])
    one, two = ("A_EYE_RY", L4, [0, 1.0], [4, 1.0]), ("A_EYE_LX", L4, [0, -1.0], [4, -1.0])
    assert faults(hop, one) == faults(hop, two) == set()
    assert faults(hop, one, two) == {("steps", "A_PD2")}
    # a listed node has its figure and LISTED_ADD, no 2.0 on top
    def clamp(L):
        return faults(("A_EYE_LX_CLAMP", L3, [0, 0], [L, 0]), ("A_EYE_LP", L3, [0, 0.45], [L, 0.45]))
    per = q.sums([_copper(("A_EYE_LX_CLAMP", L3, [0, 0], [50, 0]),
                          ("A_EYE_LP", L3, [0, 0.45], [50, 0.45]))], contract)["A_EYE_LX_CLAMP"][0] / 50
    assert clamp(5.2 / per) == set() and clamp(5.5 / per) == {("steps", "A_EYE_LX_CLAMP")}
    # a signal beside itself is no crosstalk
    assert faults(hop, ("A_PD2_DAC", L3, [0, 0.45], [4, 0.45])) == set()
    # stage 9's first copper (c2baf73): A_EYE_LY_NI round A_PD2's hop on L3
    old = q.faults([], _copper(
        ("A_PD2", [298.0, 21.85]), ("A_PD2", [298.0, 24.1]),
        ("A_PD2", L3, [298.0, 21.85], [298.0, 24.1]),
        *[("A_EYE_LY_NI", L3, a, b) for a, b in zip(OLD_LY_NI, OLD_LY_NI[1:])]), contract)
    assert [(b[0], b[1]) for b in old] == [("steps", "A_PD2")] and 5.0 < old[0][2] < 10.0, old


def test_stage_09_in1_check_refuses_in1_copper(full, tmp_path):
    """The negative controls for "In1.Cu carries no track" (rev B, task 10; ruling 94 retired
    rev A's -12V branches). On the committed board in1_check admits its In1.Cu copper (none).
    It refuses, on that copper with one change each: an A_MIC track on In1.Cu (othernet); a
    -12V track, the net rev A's exception admitted (neg12); an In1.Cu arc drawn on a copy of
    the board (arc: the extraction reads PCB_ARC as well as PCB_TRACK); and, built by the
    driver from a probe stage 99, a -12V In1.Cu run."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    if built_through(src) < 9:
        pytest.skip("stage 9 is not built")
    d = in1_copper(src)
    in1_check(d)
    at = list(stage_module(2, src).agnd_l2_outline()[0])
    at = [at[0] + 10.0, at[1] + 10.0]
    controls = {
        "othernet": [["A_MIC", 0.25, at, [at[0] + 5.0, at[1]]]],
        "neg12": [["-12V", 0.4, at, [at[0] + 2.0, at[1]]]],
    }
    for name, segs in controls.items():
        with pytest.raises(AssertionError):
            in1_check(dict(d, segs=d["segs"] + segs))
    arc = tmp_path / "arc"
    (arc / BOARD_PCB).parent.mkdir(parents=True)
    kicad(ADD_IN1_ARC, str(src / BOARD_PCB), str(arc / BOARD_PCB), json.dumps(at))
    da = in1_copper(arc)
    assert len(da["arcs"]) == 1, da["arcs"]
    with pytest.raises(AssertionError):
        in1_check(da)
    tree = tmp_path / "wt"
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns("__pycache__"))
    extra = {"net": "-12V", "layer": "In1.Cu", "width": 0.4, "pts": [at, [at[0] + 1.7, at[1]]]}
    write_stage(tree, 99, complete=[], tracks=[extra])
    p = drive(tree, "build")
    assert p.returncode == 0, p.stdout + p.stderr
    with pytest.raises(AssertionError):
        in1_check(in1_copper(tree))


# ---- stage 10 (task R11; rev B, task 10): comparators, thresholds, I2C and USB -----------
STAGE_10_DUE = ["N-9", "G-10"]
THR_NETS = ["ACC_TRIG_THR"]
CLAMP_NETS = ["ACC_CLAMP_FB", "ACC_CLAMP_LVL", "ACC_CLAMP_OUT", "ACC_CLAMP_VN"]
USB_NETS = ["USB_DP_PI", "USB_DM_PI"]
# the event lines (K-24), the accelerometer's threshold (K-25), hysteresis node (K-26) and clamp,
# I2C (K-29) and the USB pair (N-9): ruling 202
STAGE_10_OWN = sorted(["PD1_COMP", "PD2_COMP", "ACC_TRIG", "ACC_TRIG_FB"] + THR_NETS + CLAMP_NETS
                      + ["I2C_SCL", "I2C_SDA"] + USB_NETS)
STAGE_10_COMPLETE = sorted(STAGE_10_OWN
                           # the pulse and the breath, recorded in hub2.py (task 5k, ruling 200)
                           + [f"A_{c}{s}" for c in ("PULSE", "BREATH")
                              for s in ("", "_DACO", "_DAC", "_SKN", "_SKP", "_NI", "_CAMF", "_CAM")]
                           # the probes' sync input, recorded in probe_sync.py (task 5l, ruling 201)
                           + ["PROBE_SYNC_IN", "PROBE_SYNC_NI"])
# hub2's supply ways and the two lines its switch shares
STAGE_10_PARTIAL = ["AGND", "+12V", "-12V", "+3V3", "LINK_VALID", "SENT_N5V"]


def hub2_module(root: Path = REPO):
    stage_module(10, root)
    import hub2
    return hub2


def _hub2_result(mod, pieces=None):
    """hub2's copper, as laid at the head of stage 10, on its own."""
    from hardware.gen.route.stage import RouteResult
    r = RouteResult(stage=10, name="hub2")
    for net, (tracks, vias) in (mod.PIECES if pieces is None else pieces).items():
        for la, w, pts in tracks:
            r.add_track(net, la, w, [list(p) for p in pts])
        for at in vias:
            r.add_via(net, list(at), mod.VIA["size"], mod.VIA["drill"])
    return r


def hub2_crossings(mod, x: float = 213.0) -> dict:
    """{net: [(layer, y)]} where hub2's copper crosses the NI barrier's middle line (B-24)."""
    out = {}
    for net, (tracks, _vias) in mod.PIECES.items():
        for la, _w, pts in tracks:
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                if (ax - x) * (bx - x) < 0:
                    out.setdefault(net, []).append((la, ay if ay == by else (ay, by)))
    return out


def test_hub2_copper_stands_on_the_placed_pads():
    """Task 5k: every end of a recorded piece is in a pad of its net, on its via or on another piece. The controls: a via taken away, a
    track's end moved 0.5 mm."""
    mod = hub2_module()
    assert mod.loose_ends() == []
    tracks, vias = mod.PIECES["A_PULSE_NI"]
    assert mod.loose_ends({"A_PULSE_NI": (tracks, vias[1:])})
    la, w, pts = tracks[0]
    assert mod.loose_ends({"A_PULSE_NI": ([(la, w, [(pts[0][0] + 0.5, pts[0][1] + 0.5), *pts[1:]]), *tracks[1:]], vias)})


def test_hub2_crosses_the_ni_barrier_as_b24_says():
    """B-24 as ruling 200 amends it: two tracks more, on L6, each once, straight across x = 213 at y 18 to 20, no via in B-7's band, and
    2.5 mm from the NI planes' edge at y 22.5 inside the island."""
    mod = hub2_module()
    assert hub2_crossings(mod) == {"A_PULSE_NI": [("B.Cu", 18.3)], "A_BREATH_NI": [("B.Cu", 19.8)]}
    for net, (tracks, vias) in mod.PIECES.items():
        assert not [v for v in vias if 211.75 - 0.3 < v[0] < 214.25 + 0.3 and v[1] < 90], net
        for _la, w, pts in tracks:
            assert all(22.5 - y - w / 2 >= 2.5 for x, y in pts if x < 214.25 and y < 90), net


def test_hub2_copper_leaves_the_quiet_nodes_and_planes_alone():
    """No quiet node over its limit (ruling 196 (c)), and every plane still feeds its contacts through 2.0 mm (S-8). The control for S-8: the two
    camera vias where the design had them, 1 mm further down, cut the -12 V plane (the review's C-2)."""
    mod, q = hub2_module(), quiet_nodes()
    files = sorted((REPO / "hardware/breakout/routes").glob("stage-0*.json"))
    before = [json.loads(f.read_text()) for f in files]
    r = _hub2_result(mod)
    assert q.faults(before, json.loads(r.to_json()), contract_of_board(), quiet_pads()) == []
    if built_through() >= 10:
        return                          # stage 10's own route file carries it, and its tests measure S-8
    status, _, refused = plane_s8(REPO, [r])
    assert (status, refused) == ("PASS", []), refused
    low = {n: (t, [(x, y + 1.0) if y in (88.75, 89.15) else (x, y) for x, y in v]) for n, (t, v) in mod.PIECES.items()}
    status, _, refused = plane_s8(REPO, [_hub2_result(mod, low)])
    assert status == "FAIL" and any(e.startswith("-12V") for e in refused), refused


def test_probe_sync_copper_is_short_and_apart():
    """Task 5l (ruling 201): the probes' sync input's recorded copper stands on its pads, lies on L1 alone with no via, keeps N-13's
    0.6 mm to every other net's pads, tracks and vias on L1, and loads no quiet node (N-19). The controls: an end moved 0.5 mm, and
    J36's side run through its front row."""
    hub2_module()
    import probe_sync as mod
    import hub2
    assert hub2.loose_ends(mod.PIECES) == [] and sorted(mod.PIECES) == mod.COMPLETE
    (la, w, pts), = mod.PIECES["PROBE_SYNC_NI"][0]
    assert hub2.loose_ends({"PROBE_SYNC_NI": ([(la, w, [(pts[0][0] + 0.5, pts[0][1] + 0.5), *pts[1:]])], [])})
    assert all(t[0] == "F.Cu" for tracks, vias in mod.PIECES.values() for t in tracks) and not any(v for _t, v in mod.PIECES.values())
    files = sorted((REPO / "hardware/breakout/routes").glob("stage-0*.json"))
    before = [json.loads(f.read_text()) for f in files]
    before.append(json.loads(_hub2_result(hub2).to_json()))
    cu = [(t["net"], a, b, t["width"] / 2) for f in before for t in f["tracks"] + [x["track"] for x in f["fixed"] if "track" in x]
          if t["layer"] == "F.Cu" for a, b in zip(t["pts"], t["pts"][1:])]
    cu += [(v["net"], v["at"], v["at"], v.get("size", 0.6) / 2) for f in before for v in f["vias"] + [x["via"] for x in f["fixed"] if "via" in x]]
    for net, ((x0, y0), (x1, y1)), _layers in quiet_pads():
        ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        cu += [(net, c, d, 0.0) for c, d in zip(ring, ring[1:])]

    def near(pieces) -> float:
        return min(_seg_seg(a, b, c, d) - w / 2 - h for net, (tracks, _v) in pieces.items() for _la, w, pts in tracks
                   for a, b in zip(pts, pts[1:]) for n, c, d, h in cu if n != net)

    assert near(mod.PIECES) >= 0.6 - 1e-6, near(mod.PIECES)
    assert near({"PROBE_SYNC_NI": ([("F.Cu", 0.25, [pts[0], (314.9, 15.0), pts[-1]])], [])}) < 0.6
    q = quiet_nodes()
    assert q.faults(before, json.loads(_hub2_result(hub2, mod.PIECES).to_json()), contract_of_board(), quiet_pads()) == []


COURTYARD = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
fp = b.FindFootprintByReference(sys.argv[2])
c = fp.GetCourtyard(pcbnew.F_CrtYd)
o = c.Outline(0)
print(json.dumps([[o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6] for i in range(o.PointCount())]))
"""


def courtyard(root: Path, ref: str) -> list:
    return json.loads(kicad(COURTYARD, str(root / BOARD_PCB), ref).strip().splitlines()[-1])


def _edge_dist(q, poly) -> float:
    return min(_seg_seg(q, q, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def neck_faults(tracks: list, poly: list) -> list:
    """S-5 at U55 (the controller's ruling, R8 fix round 1): every threshold-net track
    narrower than its class (0.25 mm, N-7) is a neck-down, at least 0.15 mm wide, and ENDS
    strictly inside U55's courtyard: its copper, not only its centreline (R11 fix round 1).
    Both its ends, and every point along it (0.02 mm steps), lie inside the courtyard and more
    than half the track's width from its edge. DRC cannot see this (S-5's rule fires on any
    track that merely intersects the courtyard). Returns the faults; [] when every neck holds."""
    bad = []
    for t in tracks:
        if t["net"] not in THR_NETS or t["width"] >= 0.25 - 1e-9:
            continue
        if t["width"] < 0.15 - 1e-9:
            bad.append((t["net"], "width", t["width"]))
        h = t["width"] / 2
        for a, b in zip(t["pts"], t["pts"][1:]):
            for q in (a, b):
                if not _inside(q[0], q[1], poly) or _edge_dist(q, poly) < h + 1e-6:
                    bad.append((t["net"], "end", q))
            n = max(1, int(math.dist(a, b) / 0.02))
            for k in range(1, n):
                q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                if not _inside(q[0], q[1], poly) or _edge_dist(q, poly) < h + 1e-6:
                    bad.append((t["net"], "along", q))
                    break
    return bad


def protect_conflicts(root: Path, extra=(), ways=None) -> list:
    """Stage 10's PROTECT_WAYS (the later stages' pads that stage 10's legs walled in
    development, each with its one way out): every piece of other-net copper in any route file
    of `root`, and in `extra` [(net, layer or None for a via, a, b, half width)], that comes
    within 0.2 mm (edge to edge, on a shared layer; a via is on every layer) of a way's F.Cu
    stub or its via site. []: they are all still free."""
    mod = stage_module(10, root)
    items = []
    for pad, (net, w, pts, via) in (mod.PROTECT_WAYS if ways is None else ways).items():
        items += [(pad, net, "F.Cu", a, b, w / 2) for a, b in zip(pts, pts[1:])]
        items.append((pad, net, None, via, via, 0.3))
    cu = list(extra)
    for f in sorted((root / "hardware" / "breakout" / "routes").glob("stage-*.json")):
        r = json.loads(f.read_text())
        for t in r["tracks"] + [x["track"] for x in r["fixed"] if "track" in x]:
            cu += [(t["net"], t["layer"], a, b, t["width"] / 2)
                   for a, b in zip(t["pts"], t["pts"][1:])]
        for v in r["vias"] + [x["via"] for x in r["fixed"] if "via" in x]:
            cu.append((v["net"], None, v["at"], v["at"], v.get("size", 0.6) / 2))
    bad = []
    for pad, net, layer, a, b, h in items:
        for net2, layer2, c, d, h2 in cu:
            if net2 == net or (layer and layer2 and layer != layer2):
                continue
            if _seg_seg(a, b, c, d) - h - h2 < 0.2 - 1e-6:
                bad.append((pad, net, net2, layer2, c, d))
    return bad


R12_REACH = 3.0     # a via of RHS_STIM_OUT's this near one of its U11 input pins is its way out


def r12_site_faults(root: Path, extra=()) -> list:
    """RHS_STIM_OUT's two via sites at U11 (s10.r12_sites()), held clear so that a later stage
    can bring the net out of U11's input pins: every piece of another net's copper within
    0.2 mm (edge to edge) of a via there, as (stage, net, layer, a, b, site). Stages 2 to 10
    always count. A later stage's copper counts until RHS_STIM_OUT has a via of its own beside
    its pins, which is what the sites are for (ruling 130: stage 11 takes neither site on rev
    B's pin order, where the net's three pins are side by side; it lays its via 0.5 mm east of
    the first one). `extra`: more copper, as _route_copper(stages=True) gives it."""
    mod = stage_module(10, root)
    pins = [mod._u11(n) for n in mod._u11_inputs("RHS_STIM_OUT")]
    cu = _route_copper(root, stages=True) + list(extra)
    out = any(net == "RHS_STIM_OUT" and layer is None and n > 10
              and min(math.dist(a, q) for q in pins) <= R12_REACH for n, net, layer, a, _, _ in cu)
    return [(n, net, layer, tuple(a), tuple(b), site) for site in mod.r12_sites()
            for n, net, layer, a, b, h in cu if net != "RHS_STIM_OUT" and not (out and n > 10)
            and _seg_seg(site, site, a, b) - h - 0.3 < 0.2 - 1e-6]


def check_stage_10(root: Path, tmp: Path, waive: str) -> dict:
    """Stage 10's acceptance (task R11), on `root`'s board as built through any later stage.
    Returns the measured evidence (N-9's pair, the necks, the judge's checks)."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(10, root)
    assert sorted(mod.DUE) == sorted(STAGE_10_DUE)
    route = json.loads((routes / "stage-10.json").read_text())
    assert route["complete"] == STAGE_10_COMPLETE
    assert sorted(route["due"]) == sorted(STAGE_10_DUE)
    assert not route["zones"]
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    assert nets == set(STAGE_10_COMPLETE) | set(STAGE_10_PARTIAL), sorted(
        nets ^ (set(STAGE_10_COMPLETE) | set(STAGE_10_PARTIAL)))
    # its own nets on the outer layers only; widths: 0.2 mm, the threshold and the clamp 0.25 mm
    # (N-7) but S-5's necks
    own = [t for t in cu if t["net"] in STAGE_10_OWN]
    assert {t["net"] for t in own} == set(STAGE_10_OWN)
    assert all(t["layer"] in ("F.Cu", "B.Cu") for t in own)
    assert all(t["width"] >= 0.2 - 1e-9 for t in own)
    assert all(t["width"] >= 0.25 - 1e-9 for t in own if t["net"] in CLAMP_NETS)
    poly = courtyard(root, "U55")
    necks = [t for t in cu if t["net"] in THR_NETS and t["width"] < 0.25 - 1e-9]
    assert sorted({t["net"] for t in necks}) == sorted(THR_NETS)      # each pin has its neck
    assert neck_faults(cu, poly) == []
    # N-9: the pair on F.Cu, no via (B.Cu's neighbour is In4.Cu, a rail, not DGND)
    assert {t["layer"] for t in cu if t["net"] in USB_NETS} == {"F.Cu"}
    assert not [v for v in vias if v["net"] in USB_NETS]
    # no via of this stage in stage 9's no_via() areas (Notes from R10), and RHS_STIM_OUT's way
    # out of U11's inputs (R12's sites) open
    s9 = stage_module(9, root)
    assert vias_in_no_via(s9, vias) == []
    assert r12_site_faults(root) == []
    # the contract: nothing of stage 10's lost from the union over the stages built
    assert set(STAGE_10_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(STAGE_10_COMPLETE) <= set((routes / "complete.nets").read_text().split())
    assert nets <= set((routes / "touched.nets").read_text().split())
    # the judge, partial mode: N-9 PASS, every clause (and every other due item, by exit 0)
    code, js, stdout = judge_board(root, tmp / "judge10.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    assert checks["N-9"]["status"] == "PASS", checks["N-9"]
    n9 = {cl["key"]: cl["status"] for cl in checks["N-9"]["clauses"]}
    assert n9 == {"N-9/vbus": "PASS", "N-9/length": "PASS", "N-9/coupled": "PASS",
                  "N-9/dgnd": "PASS"}, n9
    return {"checks": checks, "n9": checks["N-9"], "necks": necks}


def test_stage_10_r12_sites_see_a_crowded_site():
    """The negative controls for r12_site_faults, at the first site: a track 0.13 mm from its
    centre is seen while RHS_STIM_OUT has no via beside its pins, and not once it has one; an
    earlier stage's is seen, that via or no. So is stage 7's ACC_TRIG via, at the place ruling 117's
    first offset gives on this board (1.4 mm straight in from the pin)."""
    mod = stage_module(10, REPO)
    (x, y), _ = mod.r12_sites()
    px, py = mod._u11(mod._u11_inputs("RHS_STIM_OUT")[0])
    own = (11, "RHS_STIM_OUT", None, (px + 1.4, py + 0.5), (px + 1.4, py + 0.5), 0.3)
    far = (11, "RHS_STIM_OUT", None, (px + 8.0, py), (px + 8.0, py), 0.3)

    def near(stage):
        return (stage, "PD2_COMP", "F.Cu", (x - 1.0, y + 0.23), (x + 1.0, y + 0.23), 0.1)
    built = built_through() >= 11
    assert r12_site_faults(REPO) == []
    if not built:
        assert "PD2_COMP" in {f[1] for f in r12_site_faults(REPO, [near(11), far])}
    assert r12_site_faults(REPO, [near(11), own]) == []
    assert {f[0] for f in r12_site_faults(REPO, [near(10), own])} == {10}
    was = (px + 1.4, py)
    assert [n for _, n, layer, a, b, h in _route_copper(REPO, stages=True)
            if layer is None and n != "RHS_STIM_OUT" and _seg_seg(was, was, a, b) < 0.8] == ["ACC_TRIG"]


def test_stage_10_comparators(tmp_path):
    """Task R11, routing-brief §3 step 10, on the fiber board (ruling 202): the accelerometer's
    comparator, threshold and clamp, the photodiode event lines, I2C and USB (K-24 to K-30, N-9).
    ACC_TRIG, PD1_COMP and PD2_COMP on to U11, U73, J7 and their test points (K-24); U55's one
    threshold to U54 on an S-5 neck-down that ends inside its courtyard (K-25, S-5); the
    hysteresis node (K-26); I2C on to its pull-ups and the MCU (K-29); the USB pair from J18 to U66
    (N-9, K-30); the pulse and the breath (hub2.py) and the probes' sync input (probe_sync.py). The
    judge must PASS the R11 row's column (N-9: the pair within 1.0 mm and 80 % coupled, over DGND,
    J18 pin 1 bare) and G-10 whole. Judged on the committed board as built through its latest stage,
    with that stage's waiver."""
    check_stage_10(REPO, tmp_path, stage_waiver(built_through()))


def test_stage_10_neck_check_sees_an_end_outside():
    """The negative control for neck_faults: the committed stage-10 necks pass; each of four
    changes fails, a neck carried 0.1 mm past the courtyard's east edge (an end outside), one
    ending exactly on the edge, one ending 0.05 mm inside it (its copper still pokes out: R11
    fix round 1), and one 0.12 mm wide."""
    route = json.loads((REPO / "hardware/breakout/routes/stage-10.json").read_text())
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    poly = courtyard(REPO, "U55")
    assert neck_faults(cu, poly) == []
    neck = [t for t in cu if t["net"] == "ACC_TRIG_THR" and t["width"] < 0.25][0]
    xs = [q[0] for q in poly]
    for change, dx in (("past", 0.1), ("edge", 0.0), ("poke", -0.05), ("thin", None)):
        t = json.loads(json.dumps(neck))
        if change == "thin":
            t["width"] = 0.12
        else:
            y = t["pts"][-1][1]
            t["pts"].append([max(xs) + dx, y])
        assert neck_faults([t], poly), change


def _u11_fanout_through(through: int, extra=()):
    """s10 u11_fanout on the committed board through stage `through`, with `extra` vias
    ((net, (x, y))) added: {pin: way or None}."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.grid import Grid
    from hardware.gen.route.rules import Rules
    from hardware.gen.route.stage import RouteResult
    mod = stage_module(10, REPO)
    pl = placement(REPO)
    obs = pl.obstacles
    outer = obs["outline"]["outer"]
    rules = Rules.load(pl.dir)
    g = Grid((min(q[0] for q in outer), min(q[1] for q in outer),
              max(q[0] for q in outer), max(q[1] for q in outer)), rules=rules)
    g.add_obstacles(obs)
    for f in sorted((REPO / "hardware" / "breakout" / "routes").glob("stage-*.json")):
        if int(f.stem.split("-")[1]) <= through:
            g.add_copper(RouteResult.from_json(f.read_text()))
    if extra:
        r = RouteResult()
        for net, at in extra:
            r.add_via(net, at, *rules.via)
        g.add_copper(r)
    return mod.u11_fanout(g, rules)


def test_stage_10_u11_fanout():
    """Ruling 104 (task 10 fix round 1): U11's output column, probed by stage 11's fan-out under
    N-13's U11 exemption. On the bare placed board every pin has a way (PRE_STUCK is empty), and
    stage 9's and stage 10's copper leave every pin its way. The negative control: another net's
    via at U11.16's way's via site walls U11.16."""
    if built_through() < 10:
        pytest.skip("stage 10 is not built")
    mod = stage_module(10, REPO)
    assert mod.PRE_STUCK == frozenset()
    for through in (0, 9, 10):
        got = _u11_fanout_through(through)
        assert sorted(got) == sorted(mod.U11_PINS)
        assert {k for k, w in got.items() if w is None} == mod.PRE_STUCK, (through, got)
    via = got["U11.16"]
    assert _u11_fanout_through(10, [("PD2_COMP", via)])["U11.16"] is None


def test_stage_10_protect_ways_stay_free():
    """Stage 10's PROTECT_WAYS, the later stages' signal pads that its legs would wall in with the
    way reserved for each, stay free of every other net's copper in every route file (R11 fix round
    1). None is needed on the fiber board (ruling 202), and the escape probe fails the stage if a
    pad is walled in. The controls, on a way of the test's own: a track across its stub and a via
    0.5 mm from its via site are each seen."""
    if built_through() < 10:
        pytest.skip("stage 10 is not built")
    mod = stage_module(10, REPO)
    assert sorted(mod.PROTECT_WAYS) == sorted(mod.PROTECT)
    assert protect_conflicts(REPO) == []
    ways = mod.PROTECT_WAYS or {"U54.12": ("AGND", 0.2, [[244.47, 102.73], [242.8, 102.73]], (242.8, 102.73))}
    for pad, (net, w, pts, via) in ways.items():
        mx, my = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
        across = ("ACC_TRIG_FB", "F.Cu", (mx, my), (mx, my + 1.0), 0.1)
        assert [c for c in protect_conflicts(REPO, [across], ways) if c[0] == pad], pad
        near = ("ACC_TRIG_FB", None, (via[0] + 0.5, via[1]), (via[0] + 0.5, via[1]), 0.3)
        assert [c for c in protect_conflicts(REPO, [near], ways) if c[0] == pad], pad


# ---- zone fills (task R4, fix round 1): one at a time, highest priority first -------------
# A KiCad script on a tree's placed board with its route files applied. Mode "order": the
# fill order board_io uses, and whether each zone is higher than every one after it. Mode
# "alone NET": NET's fill digest filled with every other zone unfilled, then with the zones
# above it filled first. Mode "repeat N": N refills by board_io.fill_zones, the distinct
# fill digests per zone.
FILLS = r"""
import collections, hashlib, json, sys
from pathlib import Path
root = Path(sys.argv[1]); sys.path.insert(0, str(root))
import pcbnew
from hardware.gen.route import board_io
b = board_io._load(root / "build/route/placed/breakout.kicad_pcb")
board_io.apply_to(b, sorted((root / "hardware/breakout/routes").glob("stage-*.json")))
zones = board_io.fill_order(list(b.Zones()))
def unfill():
    for z in zones:
        z.UnFill()
        for l in z.GetLayerSet().Seq():
            z.SetFillFlag(l, False)
def digest(z):
    h = hashlib.sha256()
    for l in z.GetLayerSet().Seq():
        p = z.GetFilledPolysList(l)
        for i in range(p.OutlineCount()):
            for c in [p.COutline(i)] + [p.CHole(i, k) for k in range(p.HoleCount(i))]:
                for j in range(c.PointCount()):
                    q = c.CPoint(j)
                    h.update(b"%d,%d;" % (q.x, q.y))
    return h.hexdigest()
mode = sys.argv[2]
if mode == "order":
    print(json.dumps({"order": [z.GetNetname() for z in zones],
                      "total": all(a.HigherPriority(c) for k, a in enumerate(zones)
                                   for c in zones[k + 1:])}))
elif mode == "alone":
    k = [z.GetNetname() for z in zones].index(sys.argv[3])     # (ZONE == compares shapes)
    z = zones[k]
    unfill(); pcbnew.ZONE_FILLER(b).Fill([z]); first = digest(z)
    unfill()
    for o in zones[:k + 1]:
        pcbnew.ZONE_FILLER(b).Fill([o])
    print(json.dumps({"alone": first, "after_higher": digest(z),
                      "higher": [o.GetNetname() for o in zones[:k]]}))
elif mode == "repeat":
    seen = collections.defaultdict(set)
    for _ in range(int(sys.argv[3])):
        unfill()
        board_io.fill_zones(b)
        for z in zones:
            seen[z.GetNetname()].add(digest(z))
    print(json.dumps({n: len(v) for n, v in seen.items()}))
"""


def fills(root: Path, *args: str) -> dict:
    return json.loads(kicad(FILLS, str(root), *args).strip().splitlines()[-1])


def test_fill_order_is_kicads_priority_order(full):
    """board_io fills zones in KiCad's own priority order (ZONE.HigherPriority: priority,
    then uuid), a strict total order over the committed planes."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    got = fills(src, "order")
    assert got["total"], got
    assert len(got["order"]) == 12 and got["order"][-1] == "DGND", got


def test_a_zone_fill_depends_on_the_fills_above_it(full):
    """Why one Fill over every zone is not deterministic: DGND's fill, made with the three
    other grounds unfilled, differs from DGND's fill made after them (KiCad knocks out a
    higher zone's fill when it has one, its outline when not, and does not wait for it
    across the barrier bands). Filled one by one, highest first, DGND always sees them
    filled."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    got = fills(src, "alone", "DGND")
    assert set(got["higher"]) >= {"AGND", "NI_GND", "INTAN_GND"}, got
    assert got["alone"] != got["after_higher"], got


def test_zone_fills_repeat_exactly(full):
    """Thirty refills of the committed stages by board_io.fill_zones give one fill per
    zone. Before fix round 1, one Fill over every zone gave a second DGND fill in 6 of 450
    refills (and a second +12V/-12V fill in one build of twelve)."""
    src, p = full
    assert p.returncode == 0, p.stdout + p.stderr
    got = fills(src, "repeat", "30")
    assert len(got) == 12 and set(got.values()) == {1}, got


# ---- N-13 at U11 (task R12, the controller's ruling of 2026-11-29) -------------------------
# KiCad's DRC on a copy of the committed board with four test tracks added (0.2 mm, F.Cu),
# placed from U11's placed pads and courtyard (rev B, ruling 114). One is U11's fan-out: a
# track of pad 14's own net leaving its pad into the body (east). The exemption admits it,
# though it is 0.325 mm from pad 15, a panel net's, against N-13's 0.6; with that rule taken
# out of the .kicad_dru, DRC must flag it, or the control would see nothing. Its net is read
# from the placed pad: written here it went stale when ruling 117 moved PD1_COMP_BUF to pad 12,
# and DRC then named the track by the pad's net and the control matched nothing. Three are negative
# controls, each of which DRC must still flag under N-13:
# - another net's track 0.5 mm off U11.18's tip (EVT_D3_BUF has no pin on U11);
# - a U11-net track that does not reach the courtyard, 0.15 mm outside it, beside U11.14's
#   tip and between the two stubs that leave west past it (pads 13's and 15's);
# - a U11-net track near another U11 pad, outside the fan-out: north of U11.11, 0.15 mm
#   outside the courtyard.
# The board's own fan-outs are the positive controls in place (no DRC item, test below).


def u11_tracks(root: Path = REPO) -> dict:
    """{name: (net, a, b)}: the test tracks above, from U11's placed pads and courtyard."""
    box, nets = {}, {}
    for p in placement(root).obstacles["pads"]:
        if p["ref"] == "U11":
            nets[p["num"]] = p["net"]
            xs = [q[0] for q in p["polygon"]]
            ys = [q[1] for q in p["polygon"]]
            box[p["num"]] = (min(xs), min(ys), max(xs), max(ys))
    cy = courtyard(root, "U11")
    cx0 = min(q[0] for q in cy)

    def mid(n):
        return round((box[n][1] + box[n][3]) / 2, 4)
    x14 = box["14"][2] - 0.25
    top = max(q[1] for q in cy if q[0] <= box["11"][0] + 1e-6 and q[1] < box["11"][1])
    assert "EVT_D3_BUF" not in nets.values()
    assert {"ACC_TRIG_TPC", "RHS_STIM_OUT_TPC"} <= set(nets.values())
    return {
        "fan-14-east": (nets["14"], (round(x14, 4), mid("14")),
                        (round(x14 + 1.25, 4), mid("14"))),
        # 0.15 mm north of pad 18's middle (task 11o): centred, it came 0.115 mm from stage
        # 12's DGND via at (137.10, 55.775), and DRC named the netclass rule beside N-13
        "other-net": ("EVT_D3_BUF", (round(box["18"][0] - 0.5, 4), round(mid("18") - 0.35, 4)),
                      (round(box["18"][0] - 0.5, 4), round(mid("18") + 0.05, 4))),
        "off-courtyard": ("ACC_TRIG_TPC", (round(cx0 - 0.15, 4), round(mid("14") - 0.1, 4)),
                          (round(cx0 - 0.15, 4), round(mid("14") + 0.2, 4))),
        "beside-pad-11": ("RHS_STIM_OUT_TPC", (round(box["11"][0] + 0.25, 4), round(top - 0.15, 4)),
                          (round(box["11"][0] + 1.25, 4), round(top - 0.15, 4))),
    }


U11_ADD = r"""
import json, sys, pcbnew
F = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
for name, (net, a, c) in json.loads(sys.argv[2]).items():
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(F(a[0]), F(a[1]))); t.SetEnd(pcbnew.VECTOR2I(F(c[0]), F(c[1])))
    t.SetWidth(F(0.2)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet(net)); b.Add(t)
b.Save(sys.argv[1])
"""


U11_FANOUT_RULE = re.compile(r'^\(rule "N-13 exemption, U11 pad fan-out"\n(?:[ \t]+.*\n)+', re.M)


def u11_clearances(tmp: Path, tracks: dict, exempt: bool = True) -> dict:
    """{test track: [the rule of each clearance violation it is in]} from kicad-cli's DRC;
    with `exempt` False, with the fan-out's exemption taken out of the rules."""
    for f in ("breakout.kicad_pcb", "breakout.kicad_pro", "breakout.kicad_dru"):
        shutil.copy2(REPO / "hardware" / "breakout" / f, tmp / f)
    if not exempt:
        dru = tmp / "breakout.kicad_dru"
        text, n = U11_FANOUT_RULE.subn("", dru.read_text())
        assert n == 1 and "U11 pad fan-out" not in text and "U11 own pads" in text
        dru.write_text(text)
    kicad(U11_ADD, str(tmp / "breakout.kicad_pcb"), json.dumps(tracks))
    out = tmp / "drc.json"
    subprocess.run([shutil.which("kicad-cli"), "pcb", "drc", "--format", "json",
                    "--severity-error", "-o", str(out), str(tmp / "breakout.kicad_pcb")],
                   capture_output=True, text=True, timeout=1200)
    got = {k: [] for k in tracks}
    for v in json.loads(out.read_text())["violations"]:
        if v["type"] != "clearance":
            continue
        for it in v["items"]:
            for k, (net, a, c) in tracks.items():
                if f"[{net}]" in it["description"] and it["description"].startswith("Track") \
                        and min(math.dist((it["pos"]["x"], it["pos"]["y"]), q) for q in (a, c)) < 0.05:
                    got[k].append(v["description"].split("rule '")[-1].split("'")[0])
    return got


def test_n13_u11_fanout_exemption_admits_exactly_the_fanout(tmp_path):
    """N-13's U11 exemption, extended to the pads' fan-out (constraints.md N-13, [extended
    since the ruling, task R12, 2026-11-29]): DRC admits the fan-out track and flags each of
    the three controls under N-13 (u11_tracks(), from U11's placed pads). With the exemption
    taken out, DRC flags the fan-out track too, so its clean result is the exemption's and not
    a track the reader cannot see. In place, the board's own fan-out tracks from U11's pads
    give no DRC item."""
    tracks = u11_tracks()
    got = u11_clearances(tmp_path, tracks)
    assert got["fan-14-east"] == [], got
    def control(it):
        return it["description"].startswith("Track") and any(
            f"[{net}]" in it["description"] and min(
                math.dist((it["pos"]["x"], it["pos"]["y"]), q) for q in (a, c)) < 0.05
            for net, a, c in tracks.values())
    own = [v for v in json.loads((tmp_path / "drc.json").read_text())["violations"]
           if any(" of U11 " in it["description"] for it in v["items"])
           and not any(control(it) for it in v["items"])]
    assert own == [], own
    for k in ("other-net", "off-courtyard", "beside-pad-11"):
        assert got[k] and all(r.startswith("N-13 panel-side nets") for r in got[k]), (k, got)
    bare = tmp_path / "bare"
    bare.mkdir()
    fan = u11_clearances(bare, {"fan-14-east": tracks["fan-14-east"]}, exempt=False)["fan-14-east"]
    assert fan and all(r.startswith("N-13 panel-side nets") for r in fan), fan


# ---- stage 11 (task R12): the remaining digital nets --------------------------------------
STAGE_11_DUE = ["K-33", "N-4"]
# The nets stage 11 leaves for R13 (rails, grounds and the fan pair: the controller's ruling
# on scope, 2026-11-29), of those with two or more pads not complete through stage 10.
STAGE_11_R13 = ["+12V", "+3V3", "+5V", "-12V", "AGND", "DGND", "FAN_12V", "FAN_RTN",
                "INTAN_GND"]


def multi_pad_nets(root: Path) -> set:
    """Every net of the netlist contract with two or more pins."""
    c = json.loads((root / "hardware" / "breakout" / "netlist-contract.json").read_text())
    return {n for n, nodes in c["nets"].items() if len(nodes) >= 2
            and not n.startswith("unconnected-")}


def _route_copper(root: Path, upto: int | None = None, stages: bool = False):
    """Every track segment and via of `root`'s route files (through stage `upto`), as (net,
    layer or None for a via, a, b, half width); with `stages`, the stage first."""
    cu = []
    for f in sorted((root / "hardware" / "breakout" / "routes").glob("stage-*.json")):
        n = int(f.stem.split("-")[1])
        if upto is not None and n > upto:
            continue
        r = json.loads(f.read_text())
        pre = (n,) if stages else ()
        for t in r["tracks"] + [x["track"] for x in r["fixed"] if "track" in x]:
            cu += [pre + (t["net"], t["layer"], a, b, t["width"] / 2)
                   for a, b in zip(t["pts"], t["pts"][1:])]
        for v in r["vias"] + [x["via"] for x in r["fixed"] if "via" in x]:
            cu.append(pre + (v["net"], None, v["at"], v["at"], v.get("size", 0.6) / 2))
    return cu


def fan_way_conflicts(root: Path, extra=(), way=None) -> list:
    """The fan pair's way (route/fan_way.py's FAN_WAY, held for stage 12; ruling 127): every
    piece of copper of any other net in any route file of `root`, and in `extra`, within 0.2 mm
    (edge to edge) of the way's 0.8 mm tracks on their layers or of its vias (every layer), as
    (stage, net, layer or None for a via, a, b), the stage None for `extra`. The pair's own two
    nets are not each other's conflicts. []: the way is free. `way`: another way to judge."""
    from hardware.gen.route import fan_way
    items = []
    for net, layer, pts, w in fan_way.fan_way_items(way):
        items += [(layer, a, b, w / 2) for a, b in zip(pts, pts[1:])]
    bad = []
    for n, net2, layer2, c, d, h2 in (_route_copper(root, stages=True)
                                      + [(None,) + tuple(e) for e in extra]):
        if net2 in ("FAN_12V", "FAN_RTN"):
            continue
        if any((not layer or not layer2 or layer == layer2)
               and _seg_seg(a, b, c, d) - h - h2 < 0.2 - 1e-6 for layer, a, b, h in items):
            bad.append((n, net2, layer2, tuple(c), tuple(d)))
    return bad


def panel_nets(root: Path) -> set:
    """N-13's panel-side nets, as the DRU lists them ("N-13 panel-side nets, outer layers")."""
    dru = (root / "hardware" / "breakout" / "breakout.kicad_dru").read_text()
    rule = dru.split('(rule "N-13 panel-side nets, outer layers"')[1].split("(rule ")[0]
    return set(re.findall(r"A\.NetName == '([^']+)'", rule))


def _poly_seg_d(poly, a, b) -> float:
    """Edge-to-centreline distance from a polygon (0 if the segment enters it) to a-b."""
    n = max(1, int(math.dist(a, b) / 0.05))
    pts = [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
    if any(_inside(q[0], q[1], poly) for q in pts):
        return 0.0
    return min(_seg_seg(c, d, a, b) for c, d in zip(poly, poly[1:] + poly[:1]))


def u11_exposures(root: Path, extra=()) -> list:
    """N-13 at U11 (the controller's ruling, task R12): U11's pads may stand closer than N-13's
    0.6 mm only to a track continuing a pad, the pads' immediate fan-out. The DRU exempts any
    track of a U11 pad net that touches U11's courtyard, at 0.2 mm from any U11 pad; this is
    the measurement the DRU cannot make (task R12 fix round 1, I-1).

    For every U11 pad and every F.Cu copper item of another net within 0.6 mm of it, edge to
    edge, where either net is a panel net (N-13 does not hold between two other nets): the
    item must be a track segment of a U11 pad net, on the stub that leaves a U11 pad of its
    own net: the segment from that pad, then the next ones along its track while they stay
    inside U11's courtyard grown by 0.6 mm. A via, a passing track, or a track of any other
    net is a fault. Route files'
    copper and `extra` [(net, layer or None for a via, a, b, half width)] are measured.
    Returns the faults []."""
    obs = placement(root).obstacles
    u11 = [p for p in obs["pads"] if p["ref"] == "U11"]
    u11_nets = {p["net"] for p in u11}
    panel = panel_nets(root)
    cy = courtyard(root, "U11")

    def near(q):                                   # inside the courtyard grown by 0.6 mm
        return _inside(q[0], q[1], cy) or _edge_dist(q, cy) <= 0.6 + 1e-6

    def in_own_pad(net, q):
        return any(p["net"] == net and _inside(q[0], q[1], p["polygon"]) for p in u11)
    # the stub segments: from a track end inside an own-net U11 pad, segment by segment,
    # while each segment lies in the grown courtyard
    stub = set()
    items = []
    for f in sorted((root / "hardware" / "breakout" / "routes").glob("stage-*.json")):
        r = json.loads(f.read_text())
        for t in r["tracks"] + [x["track"] for x in r["fixed"] if "track" in x]:
            if t["layer"] != "F.Cu":
                continue
            segs = [(tuple(a), tuple(b)) for a, b in zip(t["pts"], t["pts"][1:])]
            items += [(t["net"], "F.Cu", a, b, t["width"] / 2) for a, b in segs]
            for seq in (segs, [(b, a) for a, b in reversed(segs)]):
                if seq and in_own_pad(t["net"], seq[0][0]):
                    for k, (a, b) in enumerate(seq):
                        if k and not (near(a) and near(b)):
                            break
                        stub.add((t["net"], frozenset((a, b))))
        for v in r["vias"] + [x["via"] for x in r["fixed"] if "via" in x]:
            items.append((v["net"], None, tuple(v["at"]), tuple(v["at"]), v["size"] / 2))
    items += [(n, la, tuple(a), tuple(b), h) for n, la, a, b, h in extra]
    bad = []
    for p in u11:
        for net, layer, a, b, h in items:
            if net == p["net"] or not (net in panel or p["net"] in panel):
                continue
            if _poly_seg_d(p["polygon"], a, b) - h >= 0.6 - 1e-6:
                continue
            if layer is None or net not in u11_nets or (net, frozenset((a, b))) not in stub:
                bad.append((f"U11.{p['num']}", p["net"], net, "via" if layer is None else "track",
                            a, b))
    return bad


def check_stage_11(root: Path, tmp: Path, waive: str) -> dict:
    """Stage 11's acceptance (task R12), on `root`'s board as built through any later stage.
    Returns the judge's checks and the measured evidence."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(11, root)
    assert sorted(mod.DUE) == STAGE_11_DUE
    route = json.loads((routes / "stage-11.json").read_text())
    assert sorted(route["due"]) == STAGE_11_DUE
    assert not route["zones"]
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    nets = {c["net"] for c in cu + vias}
    # every net it touches it completes, and none of them is R13's
    assert route["complete"] == sorted(nets) and not nets & set(mod.R13_NETS), sorted(
        nets & set(mod.R13_NETS))
    # after it, every net of two or more pins is complete but R13's
    left = multi_pad_nets(root) - set((routes / "complete.nets").read_text().split())
    assert left <= set(STAGE_11_R13), sorted(left - set(STAGE_11_R13))
    # layers: F.Cu, L3, L4 and B.Cu; none on a plane's layer (S-1, ruling 122)
    assert {t["layer"] for t in cu} == {"F.Cu", "In2.Cu", "In3.Cu", "B.Cu"}
    # the reward witness's clamp net runs on the outer layers only (N-17 (c), ruling 133)
    assert {t["layer"] for t in cu if t["net"] == mod.LAST_J7} <= {"F.Cu", "B.Cu"}
    assert mod.LAST_J7 == "RWD_WIT_CLAMP" and mod.LAST_J7 in nets
    # widths: 0.2 mm, the ANALOG INTAN_AO nets 0.25 (N-7)
    assert all(t["width"] >= 0.2 - 1e-9 for t in cu)
    assert all(t["width"] >= 0.25 - 1e-9 for t in cu if t["net"].startswith("INTAN_AO"))
    # no via in stage 9's no_via() areas (Notes from R10)
    s9 = stage_module(9, root)
    assert vias_in_no_via(s9, vias) == []
    # the fan pair's way (fan_way.FAN_WAY, held for stage 12) stays free; U11's fan-out stays in
    # its region (N-13)
    assert fan_way_conflicts(root) == []
    assert u11_exposures(root) == []
    # the contract: nothing of stage 11's lost from the union over the stages built
    assert set(STAGE_11_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(route["complete"]) <= set((routes / "complete.nets").read_text().split())
    assert nets <= set((routes / "touched.nets").read_text().split())
    # the judge, partial mode: N-4 and K-33 PASS (and every other due item, by exit 0)
    code, js, stdout = judge_board(root, tmp / "judge11.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    for d in STAGE_11_DUE + ["K-2", "B-13-ALL", "N-17", "S-8"]:
        assert checks[d]["status"] == "PASS", (d, checks[d])
    k33 = {cl["key"]: cl["status"] for cl in checks["K-33"]["clauses"]}
    assert k33 == {"K-33/joined": "PASS", "K-33/legs": "PASS"}, k33
    # the planes stage 11's copper crosses (the controller's ruling, fix round 1): the judge
    # reads no neck under 2.5 mm on +5V, +3V3 or DGND (a split at 2.0 is a neck under 2.0)
    pours = {p["net"]: p for p in js["metrics"]["pours"]
             if (p["net"], p["layer"]) in (("+5V", "In4.Cu"), ("+3V3", "In4.Cu"),
                                           ("DGND", "In1.Cu"))}
    # (from stage 12 the planes are judged by S-8 alone, above: ruling 134)
    if built_through(root) < 12:
        for net, p in pours.items():
            assert p["islands"] == 1 and (p["neck_mm"] == ">12" or p["neck_mm"] > 2.0), p
    return {"checks": checks, "k33": checks["K-33"]}


def test_stage_11_remaining_digital(tmp_path):
    """Task R12, routing-brief §3 step 11: the remaining digital nets (K-32 to K-37, G-23),
    J3's escapes, the optocouplers' LED sides, the Intan outputs from their pull-ups on, and every other net
    that is not a rail, a ground or the fan pair. The judge must PASS the R12 row's column
    (N-4; K-33, every paralleled pair's two legs at most 10 mm and within 1.0 mm), with K-2,
    B-13-ALL, N-17 and S-8 still PASS. Judged on the committed board as built through its latest
    stage, with that stage's waiver."""
    check_stage_11(REPO, tmp_path, stage_waiver(built_through()))


# The way held for rev B's four-sided board (task 11m), which the fiber board's stage 4 copper crosses
OLD_FAN_WAY = {"FAN_12V": ([("F.Cu", [(154.8, 23.15), (152.75, 25.2), (151.1, 25.2), (132.35, 43.95)]),
                            ("B.Cu", [(132.35, 43.95), (70.05, 43.95)])], []),
               "FAN_RTN": ([("F.Cu", [(149.45, 38.9), (145.55, 35.0), (145.5, 35.0), (135.35, 45.15)]),
                            ("B.Cu", [(135.35, 45.15), (70.55, 45.15)])], [])}


def test_seg_seg_sees_a_crossing():
    """The helper behind every held-way and via-site check, on the case it missed: FAN_12V's
    old diagonal against CAM_FRAME_EYE_CLAMP's run. And what it always saw: two ends apart, a
    touch, and parallel tracks."""
    assert _seg_seg((146.45, 25.05), (127.55, 43.95), (148.7, 37.95), (71.45, 37.95)) == 0.0
    assert _seg_seg((0, 0), (1, 0), (2, 0), (3, 0)) == 1.0
    assert _seg_seg((0, 0), (2, 0), (1, 0), (1, 5)) == 0.0
    assert _seg_seg((0, 0), (9, 0), (3, 0.5), (6, 0.5)) == 0.5


def test_fan_way_is_free():
    """The fan pair's way (route/fan_way.py: found on the board through stage 10 and held for
    stage 12, rulings 127 and 202) is free of every other net's copper, 0.2 mm edge to edge, on
    every route file there is. Negative controls: the way held for the board before crosses stage
    4's copper, some of it with every end over 1 mm away (the case the old _seg_seg passed); a
    0.2 mm track 0.1 mm off the pair's longest L4 segment and a via as near are each seen; an F.Cu
    track across that segment is not."""
    from hardware.gen.route import fan_way
    assert set(fan_way.FAN_WAY) == {"FAN_12V", "FAN_RTN"}
    assert fan_way_conflicts(REPO) == []
    old = fan_way_conflicts(REPO, way=OLD_FAN_WAY)
    ends = [p for tracks, _ in OLD_FAN_WAY.values() for _, pts in tracks for p in pts]
    assert [c for c in old if c[0] == 4 and all(math.dist(p, q) > 1.0 for p in ends for q in c[3:])], old
    a, b = max(((a, b) for tracks, _ in fan_way.FAN_WAY.values() for la, pts in tracks
                if la == "In3.Cu" for a, b in zip(pts, pts[1:])), key=lambda s: math.dist(*s))
    ll = math.dist(a, b)
    u, n = ((b[0] - a[0]) / ll, (b[1] - a[1]) / ll), ((a[1] - b[1]) / ll, (b[0] - a[0]) / ll)
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)

    def at(along, off):
        return (m[0] + along * u[0] + off * n[0], m[1] + along * u[1] + off * n[1])
    for extra in (("EVT_D5_PI", "In3.Cu", at(0, 0.6), at(1, 0.6), 0.1),
                  ("EVT_D5_PI", None, at(0, 0.8), at(0, 0.8), 0.3)):
        assert [c for c in fan_way_conflicts(REPO, [extra]) if c[0] is None], extra
    over = ("EVT_D5_PI", "F.Cu", at(0, 0.6), at(0, -0.6), 0.1)
    assert not fan_way_conflicts(REPO, [over])


def test_stage_11_u11_exposures_see_what_is_no_fanout():
    """N-13 at U11 (task R12 fix round 1, I-1): on the committed board every U11 pad's
    neighbours within 0.6 mm, where a panel net is involved, are the adjacent pads' own
    fan-out stubs (u11_exposures). The negative controls, placed from U11's pads (rev B, ruling
    110): a panel net's track of one of U11's own nets passing through the courtyard inside
    U11's body, 0.45 mm from the west pads' inner ends along pins 12 and 13 (no end in its own
    pad), and a via of one of U11's nets 0.6 mm (centre) off pin 15's outer end, are each
    seen."""
    if built_through() < 11:
        pytest.skip("stage 11 is not built")
    assert u11_exposures(REPO) == []
    pads = {f"U11.{p['num']}": p for p in placement(REPO).obstacles["pads"] if p["ref"] == "U11"}

    def box(k):
        xs = [q[0] for q in pads[k]["polygon"]]
        ys = [q[1] for q in pads[k]["polygon"]]
        return min(xs), min(ys), max(xs), max(ys)
    x = round(box("U11.12")[2] + 0.45, 3)
    passing = ("RHS_STIM_OUT_TPC", "F.Cu", (x, box("U11.12")[1]), (x, box("U11.13")[3]), 0.1)
    got = u11_exposures(REPO, [passing])
    assert got and all(g[2] == "RHS_STIM_OUT_TPC" and g[3] == "track" for g in got), got
    assert {"U11.12", "U11.13"} <= {g[0] for g in got}, got
    b15 = box("U11.15")
    via = ("ACC_TRIG_TPC", None, (b15[0] - 0.6, (b15[1] + b15[3]) / 2),
           (b15[0] - 0.6, (b15[1] + b15[3]) / 2), 0.3)
    got = u11_exposures(REPO, [via])
    assert got and all(g[2] == "ACC_TRIG_TPC" and g[3] == "via" for g in got), got


def stage_files(upto: int, root: Path = REPO) -> list:
    """The committed route files of stages up to `upto`: what a stage's own conditions are
    judged on, once later stages have laid copper (stage 12's forced necks, task R13, are
    not stage 11's)."""
    return [f for f in sorted((root / "hardware" / "breakout" / "routes").glob("stage-*.json"))
            if int(f.stem.split("-")[1]) <= upto]


def test_stage_11_plane_check_sees_a_pocket():
    """The negative control for stage 11's plane check (plane_necks, the judge's erosion and
    NECK_PIECE_MM2): on the committed board +5V, +3V3 and DGND split nowhere at 2.0 mm or
    less; a probe ring of vias of a signal net, 5.6 mm square at 0.8 mm pitch round
    (40, 72) to (45.6, 77.6) in the open DGND/+5V field, with one side's middle two vias left
    out (a door of 1.4 mm of copper), makes a pocket the check finds on both planes, split
    off at 1.5 mm or less, with its door among the necks it names."""
    if built_through() < 11:
        pytest.skip("stage 11 is not built")
    sys.path.insert(0, str(REPO))
    from hardware.gen.route import plane_necks
    from hardware.gen.route.stage import RouteResult
    mod = stage_module(11, REPO)
    files = stage_files(11)
    got = plane_necks.measure(mod.placed_board(placed_ctx()), files, list(mod.NECK_NETS))
    assert all(not v["splits"] or v["splits"][0]["width"] > mod.NECK_FLOOR
               for v in got.values()), got
    ring = RouteResult(stage=99, name="ring")
    x0, y0, n = 40.0, 72.0, 7
    pts = {(x0 + 0.8 * i, y0 + 0.8 * j) for i in range(n + 1) for j in range(n + 1)
           if i in (0, n) or j in (0, n)}
    door = {(x0 + 0.8 * 3, y0), (x0 + 0.8 * 4, y0)}
    for q in sorted(pts - door):
        ring.add_via("EVT_D5_PI", [round(q[0], 4), round(q[1], 4)], 0.6, 0.3)
    got = plane_necks.measure(mod.placed_board(placed_ctx()), files + [ring], ["+5V:In4.Cu", "DGND:In1.Cu"])
    for spec, v in got.items():
        sp = v["splits"][0]
        assert sp["width"] <= 1.5, (spec, sp)
        box = sp["pieces"][0]["box"]
        assert x0 < box[0] and box[2] < x0 + 0.8 * n and y0 < box[1] and box[3] < y0 + 0.8 * n
        # the door among the necks named while the pocket hangs on it (at its first split,
        # or a 0.1 mm step later: where the erosion first closes it, what it takes away can
        # be under plane_necks' 0.002 mm2 floor; task R12c)
        named = [q for s in v["splits"] if s["width"] <= 1.5 for pc in s["pieces"]
                 if pc["box"][0] > x0 and pc["box"][2] < x0 + 0.8 * n for q in pc["necks"]]
        assert any(abs(q[0] - (x0 + 2.8)) < 1.0 and abs(q[1] - y0) < 1.0
                   for q in named), (spec, v["splits"][:2])


# ---- stage 12 (task R13): the rail branches and the fan pair -----------------------------
STAGE_12_DUE = ["G-3"]
STAGE_12_COMPLETE = sorted(STAGE_11_R13)
FAN = ("FAN_12V", "FAN_RTN")
RAIL_NETS = ("+12V", "-12V", "+5V", "+3V3")
# The barcode family's strip of B.Cu lanes south of the buffers (CAM_SYNC_* to J13, J15 and
# J17), which the fan pair crosses; and how far from square a crossing may be.
CROSS_TOL_DEG = 10.0


def fan_crossings(route_files) -> list:
    """Every crossing in plan of a fan-pair segment with a barcode-family segment (any layers):
    (fan net, its layer, barcode net, its layer, point, angle between them in degrees)."""
    fan, bar = [], []
    for f in route_files:
        r = json.loads(Path(f).read_text())
        for t in r["tracks"] + [x["track"] for x in r["fixed"] if "track" in x]:
            segs = [(t["net"], t["layer"], a, b) for a, b in zip(t["pts"], t["pts"][1:])]
            if t["net"] in FAN:
                fan += segs
            elif t["net"] in BARCODE_FAMILY:
                bar += segs
    out = []
    for n1, l1, a, b in fan:
        for n2, l2, c, d in bar:
            r = (b[0] - a[0], b[1] - a[1])
            s = (d[0] - c[0], d[1] - c[1])
            den = r[0] * s[1] - r[1] * s[0]
            if abs(den) < 1e-12:
                continue
            t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
            u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
            if 0 <= t <= 1 and 0 <= u <= 1:
                cosv = abs(r[0] * s[0] + r[1] * s[1]) / (math.hypot(*r) * math.hypot(*s))
                ang = math.degrees(math.acos(min(1.0, cosv)))
                out.append((n1, l1, n2, l2, (round(a[0] + t * r[0], 2), round(a[1] + t * r[1], 2)),
                            round(ang, 1)))
    return out


_S8: dict = {}


def plane_s8(root: Path, extra=()) -> tuple:
    """(status, evidence, refused): the judge's S-8 on `root`'s placed board with every
    committed route file of `root` applied, and the RouteResults of `extra`; once per tree per
    session without `extra`. What stage 12's plane_check runs, on the committed copper."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route import plane_necks
    key = Path(root).resolve()
    if extra or key not in _S8:
        files = sorted((root / "hardware" / "breakout" / "routes").glob("stage-*.json"))
        got = plane_necks.s8(placement(root).board, files + list(extra))
        if extra:
            return got
        _S8[key] = got
    return _S8[key]


def check_stage_12(root: Path, tmp: Path, waive: str) -> dict:
    """Stage 12's acceptance (task R13), on `root`'s board as built through any later stage."""
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(12, root)
    assert sorted(mod.DUE) == STAGE_12_DUE
    route = json.loads((routes / "stage-12.json").read_text())
    assert sorted(route["due"]) == STAGE_12_DUE
    assert route["complete"] == STAGE_12_COMPLETE
    assert not route["zones"]
    cu = route["tracks"] + [f["track"] for f in route["fixed"] if "track" in f]
    vias = route["vias"] + [f["via"] for f in route["fixed"] if "via" in f]
    assert {c["net"] for c in cu + vias} == set(STAGE_12_COMPLETE)
    # after it every net of two or more pins is complete
    assert multi_pad_nets(root) <= set((routes / "complete.nets").read_text().split())
    # the ways the earlier stages held are laid as they were held (fixed): stage 10's
    # PROTECT_WAYS and the fan pair's way (fan_way.FAN_WAY, ruling 127)
    from hardware.gen.route import fan_way
    s9, s10 = stage_module(9, root), stage_module(10, root)
    fixed_tracks = [json.dumps(f["track"], sort_keys=True) for f in route["fixed"] if "track" in f]
    def q(v):                     # as the route file holds a point (the driver's rounding)
        return (round(v[0], 4), round(v[1], 4))
    fixed_vias = {q(f["via"]["at"]) for f in route["fixed"] if "via" in f}
    # (STIM_TRIG_INTAN_LEDA's two in PROTECT_WAYS are stage 11's, which completed that net)
    mine = set(STAGE_12_COMPLETE)
    assert {n for n, *_ in s10.PROTECT_WAYS.values()} - mine == {"STIM_TRIG_INTAN_LEDA"}
    assert "STIM_TRIG_INTAN_LEDA" in json.loads((routes / "stage-11.json").read_text())["complete"]
    held_vias = ({q(v) for n, _, _, v in s10.PROTECT_WAYS.values() if n in mine}
                 | {q(v) for _, vs in fan_way.FAN_WAY.values() for v in vs})
    assert held_vias <= fixed_vias, sorted(held_vias - fixed_vias)
    for net, (tracks, _) in fan_way.FAN_WAY.items():
        for layer, pts in tracks:
            assert json.dumps({"layer": layer, "net": net, "pts": [list(q) for q in pts],
                               "width": fan_way.FAN_W}, sort_keys=True) in fixed_tracks
    # layers: no track on a plane's layer (S-1, ruling 122: In1.Cu the grounds, In4.Cu the rails)
    assert not [t for t in cu if t["layer"] in ("In1.Cu", "In4.Cu")]
    # widths: rails 0.4 (N-6), the fan pair 0.8 (N-3), the grounds their class's 0.2
    for t in cu:
        need = 0.8 if t["net"] in FAN else 0.4 if t["net"] in RAIL_NETS else 0.2
        assert t["width"] >= need - 1e-9, t
    # no via of the stage's own in stage 9's no_via() or its NECK_KEEPS (but the plane's own)
    assert vias_in_no_via(s9, route["vias"]) == []
    assert not [(v["net"], v["at"], b) for v in route["vias"] for b in mod.NECK_KEEPS
                if b[0] <= v["at"][0] <= b[2] and b[1] <= v["at"][1] <= b[3]
                and not (len(b) > 4 and b[4] == v["net"])]
    # G-24: the fan pair is in DGND, never across or over the AGND region (x < 170)
    fan_pts = [q for t in cu if t["net"] in FAN for q in t["pts"]] + \
        [v["at"] for v in vias if v["net"] in FAN]
    assert fan_pts and max(q[0] for q in fan_pts) < 169.0, max(q[0] for q in fan_pts)
    # it crosses the barcode family's lanes square (to CROSS_TOL_DEG)
    cross = fan_crossings(sorted(routes.glob("stage-*.json")))
    assert cross and all(abs(c[5] - 90.0) <= CROSS_TOL_DEG for c in cross), cross
    # every earlier stage's held ways stay free of other nets' copper, this stage's included
    assert protect_conflicts(root) == []
    assert fan_way_conflicts(root) == []
    assert u11_exposures(root) == []
    # the contract
    assert set(STAGE_12_DUE) <= set((routes / "due.txt").read_text().split())
    assert set(route["complete"]) <= set((routes / "complete.nets").read_text().split())
    # the judge: connectivity 0 on the whole board, G-3 PASS
    code, js, stdout = judge_board(root, tmp / "judge12.json", waive)
    assert code == 0, stdout[-6000:]
    conn = [g for g in js["gates"] if g["id"] == "CONNECTIVITY"][0]
    assert conn["status"] == "PASS", conn
    checks = {c["id"]: c for c in js["checks"]}
    assert checks["G-3"]["status"] == "PASS", checks["G-3"]
    # N-10: every LED resistor on +5V within its 83 squares of D3, on an upper bound (ruling 136)
    assert checks["N-10"]["status"] == "PASS", checks["N-10"]
    # the planes (S-8): every contact through 2.0 mm, but ruling 131's 13 connector pins, each
    # in use and at its own floor; every via off its plane joined by a track to a contact that
    # passes (ruling 134); no plane in two pieces. This stage forces no neck (ruling 135)
    assert checks["S-8"]["status"] == "PASS", checks["S-8"]
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import judge_layout as jl
    ev = checks["S-8"]["clauses"][0]["evidence"]
    assert not [e for e in ev if e.startswith("STALE")], ev
    for c, n, ln, own, *_ in jl.S8_LISTED:
        assert [e for e in ev if e.startswith(f"{n} on {ln}: {c} at") and "(ruling 131)" in e], c
    assert len([e for e in ev if "; listed at" in e]) == len(jl.S8_LISTED) == 13
    return {"checks": checks, "cross": cross}


def test_stage_12_rails_fan(tmp_path):
    """Task R13, routing-brief §3 step 12: the rail branches (N-6) and the fan pair (G-24,
    N-3, P-14). Every rail and ground pad reaches its plane; the earlier stages' held ways are
    laid as held; FAN_12V and FAN_RTN run as a pair at 0.8 mm from the inlet to J52 to J55 in
    DGND, square across the barcode lanes, FAN_RTN tied to DGND at NT2 only (G-3, the R13
    row's PASS column for this stage). After it every net is complete: the judge's
    connectivity is 0 on the whole board. Judged on the committed board as built through its
    latest stage, with that stage's waiver."""
    check_stage_12(REPO, tmp_path, stage_waiver(built_through()))


# Vias that were in the planes' way until NECK_KEEPS (task 11o): (net, at), the contact each
# one takes under 2.0 mm, its net and layer
NECK_PROBES = [
    ("DGND", (141.6, 81.65), "via (142.15, 80.20)", "+3V3 on In4.Cu"),
    ("DGND", (95.35, 100.05), "via (95.20, 101.00)", "+5V on In4.Cu"),
    ("DGND", (96.35, 161.3), "via (96.20, 162.25)", "+5V on In4.Cu"),
    ("+5V", (90.5, 164.0), "via (88.90, 163.95)", "DGND on In1.Cu"),
    ("+3V3", (170.95, 31.3), "via (170.95, 31.30)", "+3V3 on In4.Cu"),
    # C77.2's: on the final copper it necks its own AGND, not C77.1's -12V (task 11n's look-ahead)
    ("AGND", (237.75, 146.4), "via (237.75, 146.40)", "AGND on In1.Cu"),
]


@pytest.mark.parametrize("net, at, contact, plane", NECK_PROBES, ids=lambda v: str(v))
def test_stage_12_neck_keeps_are_needed(net, at, contact, plane):
    """The negative control for the planes, on the committed copper: one via put back where
    NECK_KEEPS holds it out, and S-8 refuses the contact behind it. Each stands in a box of
    NECK_KEEPS."""
    if built_through() < 12:
        pytest.skip("stage 12 is not built")
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.stage import RouteResult
    mod = stage_module(12, REPO)
    assert [b for b in mod.NECK_KEEPS if b[0] <= at[0] <= b[2] and b[1] <= at[1] <= b[3]
            and b[4] != net], at
    assert plane_s8(REPO)[0] == "PASS" and plane_s8(REPO)[2] == []
    probe = RouteResult(stage=99, name="neck")
    probe.add_via(net, list(at), 0.6, 0.3)
    status, _, bad = plane_s8(REPO, [probe])
    assert status == "FAIL", bad
    hit = [b for b in bad if b.startswith(f"{plane}: {contact} is reached only through copper 1.")]
    assert hit, bad


def test_stage_12_cut_via_is_refused():
    """The negative control for ruling 134 on the board: a +5V via ringed by another net's, with
    no track, is cut off from its plane and S-8 refuses it by name."""
    if built_through() < 12:
        pytest.skip("stage 12 is not built")
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.stage import RouteResult
    probe = RouteResult(stage=99, name="ring")
    x, y = 42.8, 74.8                              # open plane (the ring control of stage 11)
    probe.add_via("+5V", [x, y], 0.6, 0.3)
    for k in range(8):
        probe.add_via("EVT_D5_PI", [round(x + 1.05 * math.cos(k * math.pi / 4), 4),
                                    round(y + 1.05 * math.sin(k * math.pi / 4), 4)], 0.6, 0.3)
    status, _, bad = plane_s8(REPO, [probe])
    assert status == "FAIL"
    assert [b for b in bad if "via (42.80, 74.80) is cut off from the plane, and no track" in b], bad


# ---- stage 13 (task R13): silkscreen and the final checks --------------------------------
FINAL_WAIVER = "G-1,K-23"                    # routing-brief §7: what the board cannot settle
PORT_LABELS = {"J5B RWD WITNESS", "J17B CAM FRAME EYE", "J6B CAM FRAME BEH"}  # J5B: task 6b, ruling R15
# The schematic parity warnings of rev B's board, placed or routed (placement.md §9, ruling
# 137): the parts whose library footprint is "exclude from BOM", and the ICs whose footprint
# has no Description. Rev A had 30, without TP8 to TP23.
PARITY = {("footprint_symbol_mismatch", "warning"):
          sorted(["J56", "NT1", "NT2", "NT3", "NT4"] + [f"TP{n}" for n in range(1, 24)]),
          ("footprint_symbol_field_mismatch", "warning"):
          sorted([f"U{n}" for n in (*range(5, 16), *range(69, 76))])}
WASHER_R = 3.6                               # an M3 washer's 3.5 mm radius and a margin

SILK = r"""
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
mm = pcbnew.ToMM
def box(bb):
    return [mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())]
out = {"texts": [], "refs": {}}
for d in b.GetDrawings():
    if d.GetClass() == "PCB_TEXT" and d.GetLayer() == pcbnew.F_SilkS:
        out["texts"].append(d.GetText())
for fp in b.GetFootprints():
    c = fp.GetCourtyard(pcbnew.F_CrtYd)
    out["refs"][fp.GetReference()] = {
        "text": box(fp.Reference().GetBoundingBox()),
        "crtyd": box(c.BBox()) if c.OutlineCount() else None}
print(json.dumps(out))
"""


def _box_gap(a, b) -> float:
    return math.hypot(max(a[0] - b[2], 0.0, b[0] - a[2]), max(a[1] - b[3], 0.0, b[1] - a[3]))


def silk(root: Path) -> dict:
    return json.loads(kicad(SILK, str(root / BOARD_PCB)))


def final_judge(root: Path, tmp: Path) -> tuple[int, dict, str]:
    """The judge as routing-brief §7 runs it on the routed board: no --complete-nets, against
    the unrouted placement, waiving only §7's two."""
    ref = placement_reference()
    out = tmp / "judge-final.json"
    p = subprocess.run([str(KICAD_PY), str(JUDGE), str(root / BOARD_PCB), "--reference",
                        str(ref), "--allow-not-checked", FINAL_WAIVER, "--json", str(out)],
                       capture_output=True, text=True, timeout=1800)
    assert out.exists(), p.stdout[-3000:] + p.stderr[-3000:]
    return p.returncode, json.loads(out.read_text()), p.stdout


def due_faults(js: dict, due) -> list:
    """The judge's JSON `js` against DUE entries: [(entry, status)] for each check ID whose
    check is not PASS and each check/clause key whose clause is not PASS (or not there)."""
    checks = {c["id"]: c for c in js["checks"]}
    clauses = {}                                  # a key's clauses, all of which must PASS
    for c in js["checks"]:
        for cl in c["clauses"]:
            clauses.setdefault(cl.get("key"), []).append(cl["status"])
    out = []
    for d in sorted(set(due)):
        if d in checks:
            st = checks[d]["status"]
        else:
            got = clauses.get(d, ["missing"])
            st = "PASS" if set(got) == {"PASS"} else next(x for x in got if x != "PASS")
        if st != "PASS":
            out.append((d, st))
    return out


def check_stage_13(root: Path, tmp: Path) -> dict:
    routes = root / "hardware" / "breakout" / "routes"
    mod = stage_module(13, root)
    sys.path.insert(0, str(REPO / "hardware" / "gen"))
    import judge_layout as jl
    # DUE: every check of the judge that the routed board can settle, and the settled
    # clauses of the two it cannot (FIXED is judged against the placement, below)
    waived = set(FINAL_WAIVER.split(","))
    want = sorted([c for c in jl.CLASSES if c not in waived | {"FIXED"}]
                  + ["G-1/pads", "G-1/overlap", "G-1/holes", "K-23/length", "K-23/vias"])
    assert sorted(mod.DUE) == want
    route = json.loads((routes / "stage-13.json").read_text())
    assert sorted(route["due"]) == want and route["complete"] == []
    assert not (route["tracks"] or route["vias"] or route["zones"] or route["fixed"])
    assert set(want) <= set((routes / "due.txt").read_text().split())
    # M-20: the panel's three labels on the board's silkscreen
    s = silk(root)
    assert PORT_LABELS <= set(s["texts"]), s["texts"]
    # the silkscreen pass: no reference text under a mounting hole's washer, and R70's and
    # R71's each nearer its own part than the other (Notes from R9)
    bad = []
    for ref, d in s["refs"].items():
        for h in jl.cbp.MOUNTING_HOLES:              # where they stand on this board
            x0, y0, x1, y1 = s["refs"][h]["crtyd"]
            c = ((x0 + x1) / 2, (y0 + y1) / 2)
            if ref != h and _box_gap([*c, *c], d["text"]) < WASHER_R:
                bad.append((ref, h))
    assert not bad, bad
    for a, b in (("R70", "R71"), ("R71", "R70")):
        assert _box_gap(s["refs"][a]["text"], s["refs"][a]["crtyd"]) < \
            _box_gap(s["refs"][a]["text"], s["refs"][b]["crtyd"]), (a, s["refs"][a])
    # the judge, full mode (routing-brief §7)
    code, js, stdout = final_judge(root, tmp)
    assert code == 0, stdout[-8000:]
    gates = {g["id"]: g["status"] for g in js["gates"]}
    for g in ("DRC-RULES", "DRC", "CONNECTIVITY", "PLACEMENT"):
        assert gates[g] == "PASS", (g, gates)
    checks = {c["id"]: c for c in js["checks"]}
    assert not [c for c, v in checks.items() if v["status"] not in ("PASS", "N/A")
                and c not in waived], {c: v["status"] for c, v in checks.items()}
    assert checks["FIXED"]["status"] == "PASS"
    # DUE (final review, Important 2): a full run has no DUE and lets a check be N/A, so every
    # DUE ID and clause must read PASS in it, and the partial run, the one that reads due.txt
    # (a due check N/A, or a due clause NOT CHECKED or missing, is a FAIL there), exits 0 too
    assert due_faults(js, want) == [], due_faults(js, want)
    code, pjs, pout = judge_board(root, tmp / "judge13-partial.json", FINAL_WAIVER, partial=True)
    assert code == 0, pout[-8000:]
    assert set(want) <= set(pjs["due"]), sorted(set(want) - set(pjs["due"]))
    assert due_faults(pjs, want) == [], due_faults(pjs, want)
    # DRC: nothing but the 22 accepted silk_edge_clearance, and the schematic parity of
    # placement.md §9: PARITY's 46 warnings, by part, and no error
    # (in place: the project, its rules, library tables and schematic are beside the board;
    # kicad-cli writes only the report)
    rpt = tmp / "drc.json"
    subprocess.run(["kicad-cli", "pcb", "drc", "--severity-all", "--schematic-parity",
                    "--format", "json", "-o", str(rpt), str(root / BOARD_PCB)],
                   cwd=root, capture_output=True, text=True, timeout=1800)
    d = json.loads(rpt.read_text())
    kinds = {}
    for v in d["violations"]:
        kinds[v["type"]] = kinds.get(v["type"], 0) + 1
    assert kinds == {"silk_edge_clearance": 2 * len(jl.cbp.STRADDLERS)} == {"silk_edge_clearance": 22}, kinds
    assert not d.get("unconnected_items"), len(d["unconnected_items"])
    par = {}
    for v in d.get("schematic_parity", []):
        ref = v["items"][0]["description"].split()[-1]
        par.setdefault((v["type"], v["severity"]), []).append(ref)
    assert {k: sorted(v) for k, v in par.items()} == PARITY, par
    return {"checks": checks, "gates": gates}


def test_stage_13_partial_judge_sees_an_unmet_due_item(tmp_path):
    """The negative control for stage 13's partial run (final review, Important 2): with one
    DUE item the board cannot meet added to the committed due.txt (G-1/hardware, a property of
    hardware, NOT CHECKED at every stage), the partial run with the same waiver exits non-zero,
    with that clause a FAIL, though the waiver names G-1."""
    if built_through() < 13:
        pytest.skip("stage 13 is not built")
    due = tmp_path / "due.txt"
    due.write_text((REPO / "hardware/breakout/routes/due.txt").read_text() + "G-1/hardware\n")
    code, js, stdout = judge_board(REPO, tmp_path / "judge.json", FINAL_WAIVER, partial=True,
                                   due=due)
    assert code != 0, stdout[-4000:]
    assert ("G-1/hardware", "FAIL") in due_faults(js, ["G-1/hardware"]), due_faults(
        js, ["G-1/hardware"])
    assert [d for d, _ in due_faults(js, js["due"])] == ["G-1/hardware"]


def test_stage_13_final(tmp_path):
    """Task R13, routing-brief §3 step 13 and §7 items 1 to 6: the silkscreen (M-20's three
    port labels; no reference text under a washer; R70 and R71 each labelled at its own part),
    and the routed board as a whole. The judge without --complete-nets, against the unrouted
    placement, exits 0 waiving only §7's two (G-1, K-23): DRC 0 and the 22
    silk_edge_clearance, connectivity 0, placement PASS, FIXED PASS, and every DUE item of
    stage 13 PASS; the judge in partial mode, the run that reads due.txt, exits 0 with the
    same waiver and every DUE item PASS; DRC with schematic parity gives PARITY's 46 warnings
    and no error."""
    if built_through() < 13:
        pytest.fail(f"the board is built through stage {built_through()}, not 13")
    check_stage_13(REPO, tmp_path)


# ---- stage 12's pads, all together (task R13's pairs, the controller's ruling of 2026-12-02;
# rewritten for rev B, task 11n, ruling 133) -------------------------------------------------
# An escape probe tries one pad at a time, so pads whose only ways cross each pass it: in rev A
# R113.1 and C154.2 at U73, in task 11k's two-signal trial R220.1, D12.2, U72.20 and U10.1. This
# check lays every plane pad's way at once, as wide as stage 12 draws it and into its own
# plane's fill, and judges them pair by pair.
def stage_12_ways(root: Path, extra=None) -> tuple:
    """(ctx, {pad key: Path}, [pad keys with no way], how many pads): the rail and ground pads'
    ways to their planes, found together (stage 11's plane_plan()) on the board through stage
    11, with `extra`, a RouteResult, laid on it first."""
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.grid import Grid
    from hardware.gen.route.rules import Rules
    from hardware.gen.route.stage import RouteResult
    from hardware.gen.route.stages.s04_barrier_parts import LINES, IntanLine
    s10, s11 = stage_module(10, root), stage_module(11, root)
    pl = placement(root)
    rules = Rules.load(pl.dir)
    outer = pl.obstacles["outline"]["outer"]
    g = Grid((min(q[0] for q in outer), min(q[1] for q in outer),
              max(q[0] for q in outer), max(q[1] for q in outer)), rules=rules)
    g.add_obstacles(pl.obstacles)
    earlier = [RouteResult.from_json(f.read_text()) for f in stage_files(11, root)]
    for r in earlier + ([extra] if extra else []):
        g.add_copper(r)
    ctx = SimpleNamespace(placed=pl.board, obstacles=pl.obstacles, rules=rules, grid=g,
                          earlier=earlier, failed={},
                          result=extra or RouteResult(stage=12, name="ways"))
    _, keep = s11.stage12_clear(ctx, s11.remaining(ctx))
    line = IntanLine(g, ctx.result, rules)
    line.add_fences(sorted(LINES))
    ways, none, n = s11.plane_plan(ctx, line, keep, set(s11.U11_R13) | set(s10.PROTECT_WAYS))
    assert not ctx.failed, ctx.failed
    return ctx, ways, none, n


def way_conflicts(root: Path, ways: dict) -> list:
    """Every two of `ways` of different nets within 0.2 mm of each other, edge to edge, on a
    layer they share, and every way as near other-net copper of any route file through stage
    11: measured here, not asked of the engine."""
    items = []
    for key, path in ways.items():
        items += [(key, t["net"], t["layer"], a, b, t["width"] / 2) for t in path.tracks()
                  for a, b in zip(t["pts"], t["pts"][1:])]
        items += [(key, v["net"], None, tuple(v["at"]), tuple(v["at"]), v["size"] / 2)
                  for v in path.vias()]
    cu = [("copper", *c) for c in _route_copper(root, upto=11)]
    bad = []
    for i, (k1, n1, l1, a, b, h1) in enumerate(items):
        x0, x1 = min(a[0], b[0]) - 1.5, max(a[0], b[0]) + 1.5
        y0, y1 = min(a[1], b[1]) - 1.5, max(a[1], b[1]) + 1.5
        for k2, n2, l2, c, d, h2 in items[i + 1:] + cu:
            if n1 == n2 or (l1 and l2 and l1 != l2) or max(c[0], d[0]) < x0 \
                    or min(c[0], d[0]) > x1 or max(c[1], d[1]) < y0 or min(c[1], d[1]) > y1:
                continue
            if _seg_seg(a, b, c, d) - h1 - h2 < 0.2 - 1e-6:
                bad.append((k1, n1, k2, n2, l1, c, d))
    return bad


def test_stage_11_r13_pads_pairwise():
    """Every rail and ground pad stage 12 has to lay has a way to its plane on the board through
    stage 11, all of them at once (the controller's ruling, task R13, and ruling 133): none is
    without one, no two are closer than 0.2 mm, none is that close to other copper, and each
    ends in its own plane's fill or on its own net's via (test_..._see_a_walled_pad: the
    negative control)."""
    if built_through() < 11:
        pytest.skip("stage 11 is not built")
    ctx, ways, none, n = stage_12_ways(REPO)
    from hardware.gen.route.stages import plane_ways
    assert none == [] and n > 400 and len(ways) == n, (none, n, len(ways))
    assert way_conflicts(REPO, ways) == []
    fills = plane_ways.fills(ctx)
    misses = []
    for key, path in ways.items():
        at = path.cells[-1][1:]
        spec = plane_ways.spec(path.net)
        own = any(v["net"] == path.net and math.dist(v["at"], at) < 1.0 for r in ctx.earlier
                  for v in r.as_dict()["vias"])
        # the hole's own copper in the fill: the engine asks for more (FILL_MARGIN), on a
        # raster up to 0.18 mm off the site
        if not own and not plane_ways.fill_ok(fills[spec], *at, 0.0, margin=0.15)[2].all():
            misses.append((key, spec, at))
    assert misses == []


def test_stage_11_r13_pads_see_a_walled_pad():
    """The negative control: a ring of a signal net's F.Cu round one +5V pad, 0.3 mm off it and
    clear of every other pad, leaves that pad with no way, and no other."""
    if built_through() < 11:
        pytest.skip("stage 11 is not built")
    sys.path.insert(0, str(REPO))
    from hardware.gen.route.stage import RouteResult
    boxes = []
    for p in placement(REPO).obstacles["pads"]:
        xs, ys = [q[0] for q in p["polygon"]], [q[1] for q in p["polygon"]]
        boxes.append((f"{p['ref']}.{p['num']}", p["net"], min(xs), min(ys), max(xs), max(ys)))

    def gap(a, b):
        return math.hypot(max(a[2] - b[4], b[2] - a[4], 0), max(a[3] - b[5], b[3] - a[5], 0))
    cu = _route_copper(REPO, upto=11)

    def bare(p):
        mid = ((p[2] + p[4]) / 2, (p[3] + p[5]) / 2)
        return all(_seg_seg(mid, mid, c, d) > 4.0 for net, la, c, d, _ in cu if net == p[1]
                   and la in (None, "F.Cu"))
    pad = next(p for p in sorted(boxes) if p[1] == "+5V" and p[0][0] in "CR" and bare(p)
               and all(gap(p, o) > 0.8 for o in boxes if o[0] != p[0]))
    _, x0, y0, x1, y1 = pad[1:]
    e = 0.4                                          # the ring's centre line, off the pad
    ring = RouteResult(stage=99, name="ring")
    ring.add_track("EVT_D5_PI", "F.Cu", 0.2, [[x0 - e, y0 - e], [x1 + e, y0 - e],
                                              [x1 + e, y1 + e], [x0 - e, y1 + e],
                                              [x0 - e, y0 - e]])
    _, ways, none, _ = stage_12_ways(REPO, ring)
    assert none == [pad[0]] and pad[0] not in ways, (pad, none)


# ---- S-5 and N-6 hold everywhere (task R13: the exception for R113.1's branch dropped) --------
ADD_NARROW = r"""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
F = pcbnew.FromMM
for spec in sys.argv[3:]:
    net, layer, w, x0, y0, x1, y1 = spec.split(",")
    t = pcbnew.PCB_TRACK(b)
    t.SetNet(b.FindNet(net))
    t.SetLayer(b.GetLayerID(layer))
    t.SetWidth(F(float(w)))
    t.SetStart(pcbnew.VECTOR2I(F(float(x0)), F(float(y0))))
    t.SetEnd(pcbnew.VECTOR2I(F(float(x1)), F(float(y1))))
    b.Add(t)
b.Save(sys.argv[2])
"""


def narrow_width_faults(root: Path, tmp: Path, extra=()) -> list:
    """DRC's track_width items on `root`'s board, with `extra` tracks added first
    ("net,layer,width,x0,y0,x1,y1"), on a copy beside the project's rules: [description]."""
    stage = tmp / "drc-copy"
    stage.mkdir(exist_ok=True)
    for name in BREAKOUT_FILES:
        src = root / "hardware" / "breakout" / name
        if src.exists():
            shutil.copy(src, stage / name)
    kicad(ADD_NARROW, str(root / BOARD_PCB), str(stage / "breakout.kicad_pcb"), *extra)
    rpt = stage / "drc.json"
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "-o", str(rpt),
                    str(stage / "breakout.kicad_pcb")], capture_output=True, text=True,
                   timeout=1800)
    d = json.loads(rpt.read_text())
    return [" / ".join(i["description"] for i in v["items"]) for v in d["violations"]
            if v["type"] == "track_width"]


def test_s5_n6_hold_with_no_exception(tmp_path):
    """S-5's 0.15 mm and N-6's 0.4 mm hold on every track, with no exception: the S-5/N-6
    exception for R113.1's branch (3439158) was dropped once stage 11's corner gave R113.1 a
    0.4 mm way (the controller's ruling, task R13-corner), so the committed board has no
    track_width item, and the DRU names no rule area. The negative controls, +3V3 tracks at
    0.15 and 0.2 mm in the open DGND field and at 0.15 mm where the branch's areas were (by
    R184, west of R113), are each flagged."""
    if built_through() < 12:
        pytest.skip("stage 12 is not built")
    dru = (REPO / "hardware" / "breakout" / "breakout.kicad_dru").read_text()
    assert "insideArea" not in dru and "r113_branch" not in dru
    assert narrow_width_faults(REPO, tmp_path) == []
    controls = ["+3V3,F.Cu,0.15,30.0,60.0,31.0,60.0",
                "+3V3,F.Cu,0.2,30.0,62.0,31.0,62.0",
                "+3V3,B.Cu,0.15,72.25,168.0,72.25,169.0"]
    got = narrow_width_faults(REPO, tmp_path, controls)
    assert len(got) == 3, got
