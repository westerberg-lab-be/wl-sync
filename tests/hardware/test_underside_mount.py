"""Underside mounting (rev B, Task 7): `Board.place(..., layer="B.Cu")` and PCBWay's centroid.

AMD1 §3.3 puts some of the rack side's wide connectors (the MDR68s, J19's DB37) right-angle
on the board's underside, "mirrored, and their pin maps proven by test". Three kinds of test:

- pcbnew is the reference for the flip. A footprint placed on B.Cu by the generator must be,
  pad for pad and child for child, what pcbnew's own `Flip`, then `SetPosition` and
  `SetOrientation`, makes of the library footprint. These run KiCad 10's bundled Python.
- The pin maps, read off the generated board with check_breakout_placement.read_board: which
  side contact 1 is on, and which tail row is nearest the edge.
- PCBWay's centroid lists an underside through-hole connector, Layer Bottom (AMD1 §4).
"""
from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
sys.path.insert(0, str(REPO / "hardware" / "gen"))
import check_breakout_placement as chk  # noqa: E402
import export_fab as ef  # noqa: E402
import kicad_pcb as kp  # noqa: E402
from tests.hardware.test_breakout_placement import needs_kicad  # noqa: E402

KICAD_PY = Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/"
                "Versions/Current/bin/python3")
needs_pcbnew = pytest.mark.skipif(not KICAD_PY.exists(), reason="needs KiCad 10's bundled Python")

LIB = REPO / "hardware" / "lib" / "wl-sync.pretty"
MDR = "MDR68_Male_RightAngle"
# J19's footprint (gen_breakout_analog_frontend.FOOTPRINT_DSUB37, ruling 156)
DSUB = ("DSUB-37_Pins_Horizontal_P2.77x2.84mm_EdgePinOffset9.90mm_Housed_"
        "MountingHolesOffset11.32mm_Drill1.1mm")
ROTS = (0, 90, 180, 270)
AT = (80.5, 60.25)          # one placement point for every instance; overlap is harmless here
TOL = 0.001

# The flip, done by pcbnew. TOP_BOTTOM is KiCad 10's default (pcbnew.json
# "flip_left_right": false) and the one matched. LEFT_RIGHT is the same flip and a half
# turn, which SetOrientation overwrites, so for MDR68 and DB37 (whose texts are at angle 0)
# both give one footprint (checked below); a text at another angle is turned upright by the
# half turn, so the synthetic footprint is compared with TOP_BOTTOM alone. The script also
# loads the generator's board, so pcbnew's reading of that file is compared too.
PCBNEW = r'''
import json, sys, pcbnew
lib, gen_path, out_path, at_x, at_y = sys.argv[1:6]
names = json.loads(sys.argv[6])
mm = pcbnew.ToMM

def dump(fp):
    # the courtyard's corners: the outline's own points (GetCourtyard's polygon is grown by
    # the line's width)
    side = pcbnew.B_CrtYd if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_CrtYd
    pts = []
    for it in fp.GraphicalItems():
        if it.GetLayer() != side:
            continue
        shape = it.GetShape()
        assert shape in (pcbnew.SHAPE_T_RECT, pcbnew.SHAPE_T_SEGMENT), it.GetShapeStr()
        pts += list(it.GetRectCorners()) if shape == pcbnew.SHAPE_T_RECT else [it.GetStart(), it.GetEnd()]
    assert pts, fp.GetReference()
    texts = []
    for it in fp.GraphicalItems():
        if isinstance(it, pcbnew.PCB_TEXT):
            p = it.GetTextPos()
            texts.append([it.GetText(), it.GetLayerName(), round(mm(p.x), 4), round(mm(p.y), 4),
                          round(it.GetTextAngle().AsDegrees() % 360, 4), it.IsMirrored(),
                          int(it.GetHorizJustify()), int(it.GetVertJustify())])
    fields = {}
    for f in fp.GetFields():
        if f.GetName() in ("Reference", "Value", "Datasheet", "Description"):
            fields[f.GetName()] = [f.GetLayerName(), f.IsMirrored(),
                                   round(f.GetTextAngle().AsDegrees() % 360, 4)]
    return {"layer": fp.GetLayerName(),
            "pads": sorted([p.GetNumber(), round(mm(p.GetPosition().x), 4),
                            round(mm(p.GetPosition().y), 4),
                            round(p.GetOrientation().AsDegrees() % 360, 4)] for p in fp.Pads()),
            "courtyard": [mm(min(p.x for p in pts)), mm(min(p.y for p in pts)),
                          mm(max(p.x for p in pts)), mm(max(p.y for p in pts))],
            "texts": sorted(texts), "fields": fields}

board = pcbnew.BOARD()
out = {"pcbnew": {}, "gen": {}}
for name in names:
    for rot in (0, 90, 180, 270):
        for direction, tag in ((pcbnew.FLIP_DIRECTION_TOP_BOTTOM, "TB"),
                               (pcbnew.FLIP_DIRECTION_LEFT_RIGHT, "LR")):
            fp = pcbnew.FootprintLoad(lib, name)
            fp.SetReference(f"{name}|{rot}|{tag}")
            board.Add(fp)
            fp.Flip(fp.GetPosition(), direction)
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(float(at_x)), pcbnew.FromMM(float(at_y))))
            fp.SetOrientation(pcbnew.EDA_ANGLE(float(rot), pcbnew.DEGREES_T))
            out["pcbnew"][fp.GetReference()] = dump(fp)
board.Save(out_path)
for fp in pcbnew.LoadBoard(gen_path).GetFootprints():
    out["gen"][fp.GetReference()] = dump(fp)
print(json.dumps(out))
'''


def _ref(name: str, rot: int) -> str:
    return f"{name}|{rot}|TB"


@pytest.fixture(scope="module")
def flipped(tmp_path_factory):
    """(pcbnew's dumps, the generator's Board, the generator's file text, pcbnew's file
    text) for both footprints at the four rotations."""
    d = tmp_path_factory.mktemp("underside")
    b = kp.Board("underside", 200.0, 150.0)
    for name in (MDR, DSUB):
        for rot in ROTS:
            b.place("wl-sync", name, _ref(name, rot), name, *AT, rot=rot, layer="B.Cu")
    gen = d / "gen.kicad_pcb"
    gen.write_text(b.render())
    ref_board = d / "pcbnew.kicad_pcb"
    p = subprocess.run([str(KICAD_PY), "-c", PCBNEW, str(LIB), str(gen), str(ref_board),
                        str(AT[0]), str(AT[1]), json.dumps([MDR, DSUB])],
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-3000:]
    dumps = json.loads(p.stdout.strip().splitlines()[-1])
    return dumps, b, gen.read_text(), ref_board.read_text()


# ---- the stored children, compared as text --------------------------------------------------
_SIG_TAGS = ("fp_line", "fp_rect", "fp_arc", "fp_circle", "fp_poly", "fp_text", "pad", "point")
_PT_RE = re.compile(r'\((start|end|mid|center|xy|at)\s+(-?[\d.]+)\s+(-?[\d.]+)')
_ANGLE_RE = re.compile(r'\(at\s+-?[\d.]+\s+-?[\d.]+(?:\s+(-?[\d.]+))?\s*\)')
_LAYERS_RE = re.compile(r'\((?:layer|layers)\s+((?:"[^"]*"\s*)+)\)')
_NAME_RE = re.compile(r'^\((?:pad|fp_text\s+\w+)\s+"([^"]*)"')
_JUSTIFY_RE = re.compile(r'\(justify\s+([^)]*)\)')
_WIDTH_RE = re.compile(r'\(width\s+(-?[\d.]+)\)')


def _num(v: str) -> float:
    return round(float(v), 4) + 0.0


def _signature(child: str) -> tuple:
    """What a footprint child stores, independent of how the file lays it out: its tag, pad
    number or text, layers, every point in order, its own angle, justification and stroke."""
    tag = kp._child_tag(child)
    name = _NAME_RE.match(child)
    layers = tuple(sorted(re.findall(r'"([^"]*)"', " ".join(_LAYERS_RE.findall(child)))))
    pts = tuple((m.group(1), _num(m.group(2)), _num(m.group(3))) for m in _PT_RE.finditer(child))
    ang = _ANGLE_RE.search(child)
    angle = _num(ang.group(1) or "0") % 360 if ang and tag in ("pad", "fp_text") else None
    just = _JUSTIFY_RE.search(child)
    width = _WIDTH_RE.search(child)
    return (tag, name.group(1) if name else None, layers, pts, angle,
            tuple(sorted(just.group(1).split())) if just else (),
            _num(width.group(1)) if width else None)


def _footprint_children(text: str, ref: str) -> list[str]:
    for m in re.finditer(r'\(footprint "', text):
        block = kp._find_balanced(text, m.start())
        if f'(property "Reference" "{ref}"' in block:
            return kp._split_children(block)
    raise AssertionError(f"{ref}: not in the file")


def _signatures(text: str, ref: str) -> list[tuple]:
    return sorted(_signature(c) for c in _footprint_children(text, ref)
                  if kp._child_tag(c) in _SIG_TAGS)


def _layer(text: str, ref: str) -> list[str]:
    return [c for c in _footprint_children(text, ref) if kp._child_tag(c) == "layer"]


# ---- 1. the flip is pcbnew's --------------------------------------------------------------
@needs_kicad
@needs_pcbnew
@pytest.mark.parametrize("name", [MDR, DSUB])
def test_underside_pads_match_pcbnew_flip(flipped, name):
    """Every pad's absolute position, read off the generated file by read_board (no B-side
    case: place_point on the stored local point) and from Board's own bookkeeping, is where
    pcbnew's flip puts it, within 0.001 mm; so are the courtyard's corners. pcbnew reading
    the generated file agrees, and the stored children (layers, points, angles, the texts'
    `mirror` justify) are those pcbnew writes for its own flip."""
    dumps, b, gen_text, ref_text = flipped
    placed = {f.ref: f for f in chk.read_board(gen_text)["footprints"]}
    for rot in ROTS:
        ref = _ref(name, rot)
        want = dumps["pcbnew"][ref]
        assert want["layer"] == "B.Cu"
        # the flip direction does not matter once the orientation is set
        lr = dumps["pcbnew"][f"{name}|{rot}|LR"]
        assert (lr["pads"], lr["texts"], lr["fields"]) == (want["pads"], want["texts"],
                                                          want["fields"])
        want_pads = sorted((p[0], p[1], p[2]) for p in want["pads"])
        got = sorted((p.num, p.x, p.y) for p in placed[ref].pads)
        own = sorted((num, x, y) for (r, num), pts in b.pad_positions.items() if r == ref
                     for x, y in pts)
        assert len(got) == len(own) == len(want_pads) == (70 if name == MDR else 39)
        for g, o, w in zip(got, own, want_pads):
            assert g[0] == o[0] == w[0], (rot, g, o, w)
            assert max(abs(g[1] - w[1]), abs(g[2] - w[2]),
                       abs(o[1] - w[1]), abs(o[2] - w[2])) < TOL, (rot, g, o, w)
        for box in (b.courtyard(ref), placed[ref].crtyd):
            assert max(abs(a - c) for a, c in zip(box, want["courtyard"])) < TOL, (rot, box)
        # pcbnew's own reading of the generated footprint
        seen = dumps["gen"][ref]
        assert seen["layer"] == "B.Cu", f"pcbnew reads {ref} on {seen['layer']}"
        assert seen["pads"] == want["pads"]
        assert seen["texts"] == want["texts"]
        assert max(abs(a - c) for a, c in zip(seen["courtyard"], want["courtyard"])) < TOL
        for f in ("Value", "Reference", "Datasheet", "Description"):
            assert seen["fields"][f] == want["fields"][f], (f, seen["fields"][f], want["fields"][f])
        # the file, as stored
        pcbnew_ref = _footprint_children(ref_text, ref)
        assert _signatures(gen_text, ref) == _signatures(ref_text, ref), rot
        assert [kp._child_tag(c) for c in pcbnew_ref].count("layer") == 1
        assert {c for c in _layer(gen_text, ref)} == {'(layer "B.Cu")'}


# A footprint with what MDR68 and DB37 lack: texts at eight angles with three
# justifications, angled SMD and oval pads, a circle and a polygon. It proves the text and
# pad angle rules (kicad_pcb.py, above _flip_child) beyond the angle-0 texts of the real parts.
SYN_ANGLES = (0, 30, 90, 120, 150, 180, 210, 270, 300)


def _synthetic() -> str:
    texts = "".join(
        f'\t(fp_text user "A{a}J{j}"\n\t\t(at {i} {j + 1} {a})\n\t\t(layer "F.SilkS")\n'
        f'\t\t(effects (font (size 1 1) (thickness 0.15)){just})\n\t)\n'
        for i, a in enumerate(SYN_ANGLES)
        for j, just in enumerate(("", " (justify left)", " (justify right top)")))
    return ('(footprint "SYN"\n\t(version 20260206)\n\t(generator "test")\n'
            '\t(layer "F.Cu")\n\t(attr smd)\n' + texts +
            '\t(fp_circle (center 1 2) (end 2 2) (stroke (width 0.1) (type solid)) '
            '(fill no) (layer "F.Fab"))\n'
            '\t(fp_poly (pts (xy 0 0) (xy 3 1) (xy 1 4)) (stroke (width 0.1) (type solid)) '
            '(fill yes) (layer "F.SilkS"))\n'
            '\t(fp_rect (start -2 -3) (end 4 5) (stroke (width 0.05) (type solid)) '
            '(fill no) (layer "F.CrtYd"))\n'
            '\t(pad "1" smd rect (at 1 2 30) (size 1 2) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
            '\t(pad "2" smd roundrect (at -1 2 90) (size 1 2) (roundrect_rratio 0.25) '
            '(layers "F.Cu" "F.Paste" "F.Mask"))\n'
            '\t(pad "3" thru_hole oval (at -1 -2 45) (size 1 2) (drill 0.8) '
            '(layers "*.Cu" "*.Mask"))\n)\n')


@needs_kicad
@needs_pcbnew
def test_underside_text_and_pad_angles_match_pcbnew_flip(tmp_path, monkeypatch):
    lib = tmp_path / "syn.pretty"
    lib.mkdir()
    (lib / "SYN.kicad_mod").write_text(_synthetic())
    monkeypatch.setitem(kp._FOOTPRINT_CACHE, "syn:SYN", _synthetic().strip())
    b = kp.Board("syn", 200.0, 150.0)
    for rot in ROTS:
        b.place("syn", "SYN", _ref("SYN", rot), "SYN", *AT, rot=rot, layer="B.Cu")
    gen = tmp_path / "gen.kicad_pcb"
    gen.write_text(b.render())
    ref_board = tmp_path / "pcbnew.kicad_pcb"
    p = subprocess.run([str(KICAD_PY), "-c", PCBNEW, str(lib), str(gen), str(ref_board),
                        str(AT[0]), str(AT[1]), json.dumps(["SYN"])],
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-3000:]
    dumps = json.loads(p.stdout.strip().splitlines()[-1])
    gen_text, ref_text = gen.read_text(), ref_board.read_text()
    for rot in ROTS:
        ref = _ref("SYN", rot)
        want, seen = dumps["pcbnew"][ref], dumps["gen"][ref]
        assert len(want["texts"]) == 3 * len(SYN_ANGLES)
        assert (seen["layer"], seen["pads"], seen["texts"]) == \
            (want["layer"], want["pads"], want["texts"]), rot
        assert _signatures(gen_text, ref) == _signatures(ref_text, ref), rot
        assert max(abs(a - c) for a, c in zip(b.courtyard(ref), want["courtyard"])) < TOL


def test_underside_texts_go_to_the_back_layers_mirrored():
    """No KiCad needed: the flip moves the footprint's own texts and the fields Board writes
    to B.SilkS / B.Fab and gives every one the `mirror` justify pcbnew writes; a top-side
    placement keeps its layers and no mirror."""
    b = kp.Board("t", 200.0, 150.0)
    b.place("wl-sync", DSUB, "J1", "DB37", *AT, rot=90, layer="B.Cu")
    b.place("wl-sync", DSUB, "J2", "DB37", *AT, rot=90)
    text = b.render()
    for ref, side in (("J1", "B"), ("J2", "F")):
        kids = _footprint_children(text, ref)
        texts = [c for c in kids if kp._child_tag(c) in ("property", "fp_text")]
        assert texts
        for c in texts:
            layer = re.search(r'\(layer\s+"([^"]*)"\)', c).group(1)
            assert layer in (f"{side}.SilkS", f"{side}.Fab"), (ref, c[:80])
            mirrored = "mirror" in (_JUSTIFY_RE.search(c).group(1).split()
                                    if _JUSTIFY_RE.search(c) else [])
            assert mirrored == (side == "B"), (ref, c[:80])
        graphics = [c for c in kids if kp._child_tag(c).startswith("fp_")]
        assert all(f'"{side}.' in c for c in graphics)


# ---- 2. the pin maps ----------------------------------------------------------------------
# A test board 200 x 150 mm. A rack edge is horizontal: the top edge (y = 0) or the bottom
# edge (y = 150). Each part goes at the edge (INSET below), and the rotation is the one
# that keeps its contacts on the board: on B.Cu, the MDR68 (library +y inward) takes 180 at
# the top edge and 0 at the bottom; the DB37 (library +y toward its mating face, outward)
# takes 0 at the top edge and 180 at the bottom.
W, H = 200.0, 150.0
EDGES = {"top": 0.0, "bottom": H}
ROT_ON_EDGE = {(MDR, "top"): 180, (MDR, "bottom"): 0, (DSUB, "top"): 0, (DSUB, "bottom"): 180}


# The MDR68's footprint origin is on the PCB edge (its drawing's datum); the DB37's is its
# contact 1, which stands back from the edge, so it goes 15 mm in (only the side matters).
INSET = {MDR: 0.0, DSUB: 15.0}


def _underside(name: str, edge: str) -> dict[str, list[chk.Pad]]:
    b = kp.Board("t", W, H)
    y = EDGES[edge] + (INSET[name] if edge == "top" else -INSET[name])
    b.place("wl-sync", name, "J1", name, 100.0, y, rot=ROT_ON_EDGE[(name, edge)],
            layer="B.Cu")
    (fp,) = chk.read_board(b.render())["footprints"]
    pads: dict[str, list[chk.Pad]] = {}
    for p in fp.pads:
        pads.setdefault(p.num, []).append(p)
    return pads


def _edge_up(edge: str, x: float, y: float) -> tuple[float, float]:
    """A board point in a view of the board's top face turned so that `edge` is up: the top
    edge is up as KiCad draws the board, the bottom edge after a half turn."""
    return (x, y) if edge == "top" else (W - x, H - y)


def _from_edge(edge: str, p: chk.Pad) -> float:
    return abs(p.y - EDGES[edge])


@pytest.mark.parametrize("form", [
    '(fp_text user "X" (at 0 0) (layer "F.SilkS" knockout) (effects (font (size 1 1))))',
    '(fp_line (start 0 0) (end 1 0) (layer F.SilkS) (width 0.12))',
    '(pad "1" smd rect (at 0 0) (size 1 1) (layers F.Cu "F.Mask"))',
])
def test_flip_refuses_a_layer_form_it_would_miss(form):
    """Carry 1 (task 9): a sided layer form the flip's pattern does not match (a trailing
    keyword, an unquoted name, a list mixing both) is refused, not left on the wrong side."""
    with pytest.raises(AssertionError, match="layer form the flip does not handle"):
        kp._flip_layers(form)


def test_flip_layers_control():
    """The control: the quoted forms pcbnew writes are flipped, and a form naming no side
    (a through-hole pad's "*.Cu") is left as it is."""
    assert kp._flip_layers('(fp_line (layer "F.SilkS"))') == '(fp_line (layer "B.SilkS"))'
    assert kp._flip_layers('(pad (layers "F.Cu" "F.Paste" "F.Mask"))') == \
        '(pad (layers "B.Cu" "B.Paste" "B.Mask"))'
    assert kp._flip_layers('(pad (layers "*.Cu" "*.Mask"))') == '(pad (layers "*.Cu" "*.Mask"))'


@pytest.mark.parametrize("edge", ["top", "bottom"])
def test_underside_contact_1_side(edge):
    """An underside MDR68 on a horizontal rack edge, viewed with the edge up: contact 1 is
    at the LEFT seen from the board's top face (its primary component side), where a top
    MDR68 has it at the right (`[mdr68] pin1_side_edge_up = "right"`, the drawing's PCB
    Layout (B)); seen from the underside, where its body is, it is at the right, as the
    drawing draws the part. Contact 36 is in the tail row nearest the edge. The DB37
    likewise: contact 1 at the left from the top face, and its second row (20-37) nearer
    the edge than its first (1-19)."""
    mdr = _underside(MDR, edge)
    contacts = [ps[0] for num, ps in mdr.items() if num.isdigit()]
    assert len(contacts) == 68
    x1 = _edge_up(edge, mdr["1"][0].x, mdr["1"][0].y)[0]
    x34 = _edge_up(edge, mdr["34"][0].x, mdr["34"][0].y)[0]
    # (seen from the underside the view is mirrored, so this puts contact 1 at the right)
    assert x1 < x34, f"{edge}: contact 1 is not at the left seen from the top face"
    nearest = min(_from_edge(edge, p) for p in contacts)
    assert abs(_from_edge(edge, mdr["36"][0]) - nearest) < 1e-9
    # rows from the edge inward: 36..68 even, 35..67 odd, 2..34 even, 1..33 odd
    rows = sorted({round(_from_edge(edge, p), 4) for p in contacts})
    assert len(rows) == 4
    want = [set(range(36, 69, 2)), set(range(35, 68, 2)), set(range(2, 35, 2)),
            set(range(1, 34, 2))]
    for depth, nums in zip(rows, want):
        assert {int(p.num) for p in contacts if round(_from_edge(edge, p), 4) == depth} == nums
    # every contact on the board side of the edge
    assert all(0 < p.y < H for p in contacts)

    db = _underside(DSUB, edge)
    x1 = _edge_up(edge, db["1"][0].x, db["1"][0].y)[0]
    x19 = _edge_up(edge, db["19"][0].x, db["19"][0].y)[0]
    assert x1 < x19, f"{edge}: DB37 contact 1 is not at the left seen from the top face"
    assert _from_edge(edge, db["20"][0]) < _from_edge(edge, db["1"][0])
    assert all(0 < p.y < H for num, ps in db.items() for p in ps)


@pytest.mark.parametrize("edge", ["top", "bottom"])
def test_underside_rows_keep_their_edge_datum(edge):
    """The MDR68's drawing dimensions its nearest tail row 5.10 mm from the PCB edge
    (MDR_ROW1_TO_EDGE_MM); the flipped footprint keeps that datum on either edge."""
    mdr = _underside(MDR, edge)
    contacts = [ps[0] for num, ps in mdr.items() if num.isdigit()]
    nearest = min(_from_edge(edge, p) for p in contacts)
    assert abs(nearest - chk.MDR_ROW1_TO_EDGE_MM) < 1e-9
    assert abs(_from_edge(edge, mdr["36"][0]) - chk.MDR_ROW1_TO_EDGE_MM) < 1e-9
    # inboard of the edge
    assert all(0 < p.y < H for p in contacts)


def test_top_side_placement_is_unchanged_by_the_layer_keyword():
    """Control: layer="F.Cu", the default, writes what it always has. A top MDR68 at the top
    edge takes rotation 0 (library +y inward), and has contact 1 at the right."""
    kp.seed_uuids("t7")
    a = kp.Board("t", W, H)
    a.place("wl-sync", MDR, "J1", "m", 100.0, 0.0, rot=0)
    kp.seed_uuids("t7")
    b = kp.Board("t", W, H)
    b.place("wl-sync", MDR, "J1", "m", 100.0, 0.0, rot=0, layer="F.Cu")
    kp.seed_uuids(None)
    assert a.render() == b.render()
    (fp,) = chk.read_board(a.render())["footprints"]
    pads = {p.num: p for p in fp.pads if p.num}
    assert pads["1"].x > pads["34"].x          # the drawing: contact 1 at the right on top
    assert all(0 < p.y < H for p in pads.values())


# ---- 3. PCBWay's centroid -----------------------------------------------------------------
def _rows(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(path.read_text())))


def _map_row(value: str, fp: str, placement: str, mpn: str) -> dict:
    return {"Value": value, "Footprint": fp, "Placement": placement, "MPN": mpn,
            "Manufacturer": "M", "Note": "", "PCBWay": "", "Substitutes": "No", "Spec": ""}


def test_pcbway_cpl_lists_underside_tht_as_bottom(tmp_path):
    """AMD1 §4: the CPL's side column must say which connectors are on the underside, so an
    underside through-hole connector is listed, Layer Bottom, and its BOM line is THT. The
    control: a through-hole part on the top is not in the CPL (PCBWay's page asks for SMD
    parts only)."""
    parts = [{"Reference": "J2", "Value": "MDR68", "Footprint": f"wl-sync:{MDR}", "DNP": ""},
             {"Reference": "J3", "Value": "MDR68 top", "Footprint": f"wl-sync:{MDR}", "DNP": ""},
             {"Reference": "R1", "Value": "10k", "Footprint": "L:R_0603_1608Metric", "DNP": ""}]
    pmap = [_map_row("MDR68", "MDR68*", "hand-fit", "3700-0121-01"),
            _map_row("MDR68 top", "MDR68*", "hand-fit", "3700-0121-02"),
            _map_row("10k", "R_0603*", "jlc", "0603WAF1002T5E")]
    pos = [{"Ref": "J2", "PosX": "100", "PosY": "-10", "Side": "bottom", "Rot": "180"},
           {"Ref": "J3", "PosX": "200", "PosY": "-10", "Side": "top", "Rot": "180"},
           {"Ref": "R1", "PosX": "50", "PosY": "-50", "Side": "top", "Rot": "90"}]
    types = {"J2": "THT", "J3": "THT", "R1": "SMD"}
    got = ef.pcbway(parts, pmap, pos, types, tmp_path, origin=(0.0, 150.0))
    cpl = {r["Designator"]: r for r in _rows(tmp_path / "breakout-cpl-pcbway.csv")}
    assert list(cpl) == ["J2", "R1"]
    assert (cpl["J2"]["Layer"], cpl["J2"]["Mid X"], cpl["J2"]["Mid Y"], cpl["J2"]["Rotation"]) \
        == ("Bottom", "100.0000mm", "140.0000mm", "180")
    assert cpl["R1"]["Layer"] == "Top"
    bom = {r["Designator"]: r for r in _rows(tmp_path / "breakout-bom-pcbway.csv")}
    assert bom["J2"]["Type"] == bom["J3"]["Type"] == "THT"
    assert got["pcbway_smd"] == 1 and got["pcbway_underside_tht"] == ["J2"]

