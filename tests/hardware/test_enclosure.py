"""The rev B breakout's enclosure (task 15 of `docs/superpowers/plans/2026-12-07-breakout-rev-b.md`).

`hardware/enclosure/gen_enclosure.py` draws the box from the committed, routed board. These
tests hold it to the board and to `hardware/datasheet-params.toml`, and compute what they
expect from those two sources on their own: the panel connectors are found and located here
with the same rule as check 3 of `check_breakout_placement.py` (pad 1 of a BNC, contacts 1 and
34 of an MDR68, the two shell holes of the D-sub), not read back from the generator. A panel
drawn from a retyped position, or from a stale board, fails here.

They need neither KiCad nor pcbnew: the board is read as text. Python 3.11 or later
(`tomllib`).
"""
from __future__ import annotations

import math
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
sys.path.insert(0, str(REPO / "hardware" / "gen"))
sys.path.insert(0, str(REPO / "hardware" / "enclosure"))
import check_breakout_placement as chk  # noqa: E402
import gen_enclosure as enc  # noqa: E402

PCB = REPO / "hardware" / "breakout" / "breakout.kicad_pcb"
OUT = REPO / "hardware" / "enclosure" / "out"
PARAMS = tomllib.loads((REPO / "hardware" / "datasheet-params.toml").read_text())
TOL = chk.PANEL_TOL_MM   # M-2: panel positions to 0.1 mm


@pytest.fixture(scope="module")
def board_text() -> str:
    return PCB.read_text()


@pytest.fixture(scope="module")
def board(board_text) -> dict:
    return chk.read_board(board_text)


@pytest.fixture(scope="module")
def E() -> dict:
    return enc.build()


def _pads(f) -> dict:
    out: dict[str, list] = {}
    for p in f.pads:
        out.setdefault(p.num, []).append(p)
    return out


def _panel_connectors(board) -> dict[str, tuple[str, str, float, dict]]:
    """ref -> (family, face, x, pads), from the board alone."""
    ys = [p[1] for pts in board["edges"] for p in pts]
    mid = (min(ys) + max(ys)) / 2
    out = {}
    for f in board["footprints"]:
        pad = _pads(f)
        if f.lib_id.endswith("BNC_Dual_RA_Isolated"):
            fam, x, y = "bnc", pad["1"][0].x, pad["1"][0].y
        elif f.lib_id.endswith("MDR68_Male_RightAngle"):
            fam, x, y = "mdr68", (pad["1"][0].x + pad["34"][0].x) / 2, pad["36"][0].y
        elif "DSUB-37" in f.lib_id:
            fam, x, y = "dsub37", (pad["SH"][0].x + pad["SH"][1].x) / 2, pad["SH"][0].y
        else:
            continue
        out[f.ref] = (fam, "back" if y < mid else "front", x, pad)
    return out


def _board_w(board) -> float:
    return max(p[0] for pts in board["edges"] for p in pts)


def _v_board_top(board_text) -> float:
    """The board's top surface in a panel's v: the floor's sheet, the ruled 5 mm standoff
    (floorplan.md 6.5) and the board's own thickness, read from the file."""
    t = float(re.search(r"\(general\s*\(thickness\s+([\d.]+)\)", board_text).group(1))
    return enc.SHEET_T + 5.0 + t


def _u(face: str, x: float, E, board) -> float:
    allow = E["frame"]["allow"]
    return x + allow if face == "front" else (_board_w(board) + allow) - x


# ---------------------------------------------------------------------------------------------
def test_panel_cutouts_match_board(E, board, board_text):
    """Every panel connector on the board has exactly one cutout, at its X and its port heights,
    and each panel lists them in the order seen from outside: the front in FRONT_ORDER, the
    back in BACK_ORDER reversed (seen from behind, J20 is at the left)."""
    conns = _panel_connectors(board)
    assert set(conns) == set(chk.FRONT_ORDER) | set(chk.BACK_ORDER), sorted(conns)
    bnc, mdr = PARAMS["bnc_dual_isolated"], PARAMS["mdr68"]
    v0 = _v_board_top(board_text)
    lower, upper = bnc["lower_port_height_mm"], bnc["lower_port_height_mm"] + bnc["port_pitch_mm"]
    for face, order in (("front", chk.FRONT_ORDER), ("back", list(reversed(chk.BACK_ORDER)))):
        cut = E["cutouts"][face]
        count = Counter(c["ref"] for c in cut)
        want = {r for r, c in conns.items() if c[1] == face}
        assert set(count) == want, (face, sorted(count), sorted(want))
        assert all(n == 1 for n in count.values()), count
        for c in cut:
            fam, _, x, pad = conns[c["ref"]]
            u = _u(face, x, E, board)
            assert abs(c["u"] - u) <= TOL, (c["ref"], c["u"], u)
            if fam == "bnc":
                vs = sorted(h[1] for h in c["holes"])
                assert [abs(h[0] - u) <= TOL for h in c["holes"]] == [True, True], c
                assert abs(vs[0] - (v0 + lower)) <= TOL and abs(vs[1] - (v0 + upper)) <= TOL, (c["ref"], vs)
                assert all(h[2] == bnc["panel_hole_dia_mm"] for h in c["holes"])
            elif fam == "mdr68":
                # the two jacksocket holes stand on the connector's own #2-56 bracket holes
                fixings = sorted(_u(face, p.x, E, board) for p in pad[""])
                jacks = sorted(h[0] for h in c["holes"][1:])
                assert len(fixings) == 2 and all(abs(a - b) <= TOL for a, b in zip(fixings, jacks)), (fixings, jacks)
                assert abs(abs(jacks[1] - jacks[0]) - mdr["mounting_hole_span_mm"]) <= TOL
                assert all(abs(h[1] - (v0 + enc.MDR68_AXIS_Z)) <= TOL for h in c["holes"])
                w, h = c["holes"][0][2]
                assert (w, h) == (mdr["hook_span_mm"] + 2 * enc.MDR_OPENING_MARGIN,
                                  PARAMS["ni_shc68_68_epm"]["backshell_height_mm"])
            else:
                shells = sorted(_u(face, p.x, E, board) for p in pad["SH"])
                posts = sorted(h[0] for h in c["holes"][1:])
                assert all(abs(a - b) <= TOL for a, b in zip(shells, posts)), (shells, posts)
                assert abs(c["holes"][0][1] - v0) <= TOL          # the opening starts at the board's top
        got = [c["ref"] for c in sorted(cut, key=lambda c: c["u"])]
        assert got == order, (face, got)
        for c in cut:
            assert 0.0 < c["u"] < E["faces"][face].width


def test_cm5_ports_cut_out(E, board):
    """The IO Board's six port-edge ports are cut out of the back panel at the centres
    `[cm5_io_board].port_centre_from_hdmi_corner_mm` gives, from the HDMI corner that the
    board's own standoff holes H1 and H2 locate (11.00 and 132.50 mm along the port edge)."""
    cm5 = PARAMS["cm5_io_board"]
    fps = {f.ref: f for f in board["footprints"]}
    hx = sorted((fps["H1"].x, fps["H2"].x))
    along = cm5["mounting_holes_along_port_edge_mm"]
    assert abs((hx[1] - hx[0]) - (along[1] - along[0])) < 0.01
    corner = hx[1] + along[0]
    assert corner - cm5["outline_mm"][0] >= -0.01 and abs(fps["H1"].y - cm5["mounting_holes_from_port_edge_mm"][1]) < 0.01
    want = cm5["port_centre_from_hdmi_corner_mm"]
    assert set(want) == {"hdmi0", "hdmi1", "ethernet", "usb3", "usb_c_power", "microsd"}
    back = E["faces"]["back"]
    ports = Counter(f.ref for f in back.of("cm5_port"))
    assert ports == Counter(set(want)), ports
    win_top = max(f.bounds[3] for f in back.of("window"))
    bracket_top = max(f.bounds[3] for f in back.of("bracket_screw"))
    for f in back.of("cm5_port"):
        u = _u("back", corner - want[f.ref], E, board)
        assert abs(f.u - u) <= TOL, (f.ref, f.u, u)
        b = f.bounds
        assert b[1] > win_top and b[1] > bracket_top, (f.ref, "port cutout down in the connector row")
        # inside the IO Board's own port edge
        assert _u("back", corner, E, board) <= b[0] and b[2] <= _u("back", corner - cm5["outline_mm"][0], E, board)


def test_front_has_buttons_and_window(E, board, board_text):
    """The front panel carries the reward button J4 and the Pi's power button (16 mm cutouts,
    ruling 79), and the status-LED windows (ruling 80), each over the board's own LEDs. The lid
    has a window over every one of them too."""
    front, lid = E["faces"]["front"], E["faces"]["lid"]
    dia = PARAMS["pi_power_button"]["panel_cutout_dia_mm"]
    buttons = {f.ref: f for f in front.of("button")}
    assert set(buttons) == {"J4", "PWR"}
    assert all(f.shape == ("circle", dia) for f in buttons.values())
    win_top = max(f.bounds[3] for f in front.of("window"))
    bezel = PARAMS["pi_power_button"]["bezel_dia_mm"] / 2
    assert all(f.v - bezel > win_top for f in buttons.values()), "a button's bezel is down in the row"
    windows = front.of("led_window")
    assert len(windows) == 2, windows
    v0 = _v_board_top(board_text)
    fps = {f.ref: f for f in board["footprints"]}
    allow = E["frame"]["allow"]
    H = max(p[1] for pts in board["edges"] for p in pts)
    for ref in chk.FRONT_LEDS:
        x, y = fps[ref].x, fps[ref].y
        hit = [w for w in windows if w.bounds[0] < x + allow < w.bounds[2]]
        assert len(hit) == 1, (ref, "not under exactly one front window")
        assert abs(hit[0].bounds[1] - v0) <= TOL, "the window does not start at the board's top"
        over = [w for w in lid.of("led_window") if w.bounds[0] < x + allow < w.bounds[2]
                and w.bounds[1] < H - y < w.bounds[3]]
        assert len(over) == 1, (ref, "no lid window over it")


def test_back_has_m12_and_ground_post(E, board):
    """The M12 inlet (13.5 mm hole and its 1.2 mm pin at 45 degrees, `[m12_inlet]`) sits in the
    row at the split, between J3 and J57's window (ruling 75); the ground post's double-D
    (`[binding_post_ground]`) is above the row, beside it."""
    back = E["faces"]["back"]
    m12, post = back.of("m12"), back.of("ground_post")
    pin = back.of("m12_pin")
    assert len(m12) == 1 and len(post) == 1 and len(pin) == 1
    p = PARAMS["m12_inlet"]
    assert m12[0].shape == ("circle", p["panel_hole_dia_mm"])
    assert pin[0].shape == ("circle", p["panel_antirotation_pin_dia_mm"])
    # 45 degrees on the outside view, up and to the right of the axis
    assert abs(math.degrees(math.atan2(pin[0].v - m12[0].v, pin[0].u - m12[0].u)) - 45.0) < 1e-6
    gp = PARAMS["binding_post_ground"]
    assert post[0].shape == ("ddhole", gp["panel_hole_dia_mm"], gp["panel_hole_flats_mm"])
    conns = _panel_connectors(board)
    x_m12 = E["checks"]["m12_x"]
    r = p["panel_front_flange_dia_mm"] / 2
    j3_end = conns["J3"][2] + PARAMS["ni_shc68_68_epm"]["backshell_width_mm"] / 2
    j57_win = conns["J57"][2] - PARAMS["bnc_sub_plate"]["window_margin_mm"]
    assert j3_end < x_m12 - r and x_m12 + r <= j57_win + 1e-9, (j3_end, x_m12, j57_win)
    assert x_m12 - r > chk.SPLIT_X - 20 and x_m12 < chk.SPLIT_X < x_m12 + r, "not at the split"
    win_top = max(f.bounds[3] for f in back.of("window"))
    assert post[0].zone[1] > win_top, "the post's allotment is down in the row"
    for f in back.features:
        if f is not post[0] and f.layer == "CUT":
            assert enc.box_gap(post[0].zone, f.bounds) > 0, ("in the post's wrench room", f.kind, f.ref)


def test_rack_fit(E, board):
    """The box fits a 445 mm rack opening and 2U (design section 3.3): width from the board and
    the windows' overhang, as ruling 87 derives it; height from the tallest thing inside; and
    nothing on the side walls but vents, with ruling 87's 1,640 mm^2 open on each."""
    W = _board_w(board)
    conns = _panel_connectors(board)
    m = PARAMS["bnc_sub_plate"]["window_margin_mm"]
    xs = [c[2] for c in conns.values() if c[0] == "bnc"]
    overhang = max(0.0 - (min(xs) - m), (max(xs) + m) - W)
    width = W + 2 * (overhang + enc.SIDE_WEB + enc.FIT + enc.SHEET_T)
    o = E["outer"]
    assert abs(o["width"] - width) < 1e-9, (o["width"], width)
    assert o["width"] <= 445.0, o
    assert o["height"] <= 88.9, o
    tallest = E["heights"]["io_underside"] + PARAMS["cm5_io_case"]["overall_height_mm"]
    assert o["height"] >= enc.SHEET_T * 2 + E["frame"]["board_top_above_floor"] + tallest, "the IO stack is not inside"
    for name in ("left", "right"):
        F = E["faces"][name]
        kinds = {f.kind for f in F.features}
        assert kinds == {"vent"}, (name, kinds)
        area = sum(f.shape[1] * f.shape[2] for f in F.features)
        assert area >= enc.MIN_VENT_AREA, (name, area)
        assert all(f.bounds[1] > E["frame"]["v_board_top"] for f in F.features), "a vent below the board's top"
    for face in ("front", "back"):
        F = E["faces"][face]
        for f in F.features:
            b = f.bounds
            assert 0.0 <= b[0] and b[2] <= F.width and 0.0 <= b[1] and b[3] <= F.height, (face, f.kind, f.ref)


def test_shell_insulation_listed(E, board):
    """Every connector with a metal shell (the BNCs, the MDR68s with their jacksockets, J19 and
    the IO Board's ports) is listed with the way it is kept off the box (design section 4
    item 3), and none of them is bonded."""
    conns = _panel_connectors(board)
    listed = {r["ref"]: r["method"] for r in E["insulation"]}
    need = set(conns) | {"CM5 " + p for p in PARAMS["cm5_io_board"]["port_centre_from_hdmi_corner_mm"]}
    missing = need - set(listed)
    assert not missing, sorted(missing)
    for ref in need:
        method = listed[ref]
        assert method and "BONDED" not in method, (ref, method)
        fam = conns.get(ref, ("cm5",))[0]
        word = {"bnc": "sub-plate", "mdr68": "jacksocket", "dsub37": "gasket", "cm5": "nylon"}[fam]
        assert word in method, (ref, method)
    assert "BONDED" in listed["M12"]     # the one shell bonded on purpose (ruling R1)


def test_io_board_standoffs_nylon(E):
    """Ruling 154: H1 and H2 take nylon standoffs and nylon washers on both faces, never metal,
    and the hardware list says why."""
    rows = E["hardware"]
    at = [r for r in rows if "H1" in r["item"] and "H2" in r["item"]]
    assert at and all(r["material"] == "NYLON" for r in at), at
    assert any("standoff" in r["item"] and "154" in r["why"] for r in at)
    washers = [r for r in at if "washer" in r["item"] and "both faces" in r["item"]]
    assert washers and washers[0]["qty"] == 4
    for r in rows:
        if r["material"] != "NYLON":
            assert not re.search(r"\bH[12]\b", r["item"]), r


def test_outputs_current(tmp_path):
    """The committed drawings are what the generator writes from the committed board."""
    enc.write(tmp_path)
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == sorted(p.name for p in OUT.iterdir()), names
    for n in names:
        assert (tmp_path / n).read_bytes() == (OUT / n).read_bytes(), f"{n} is stale: run gen_enclosure.py"


def test_unsourced_listed_in_readme():
    """Every UNSOURCED constant the generator registers is an open item in the README."""
    enc.build()
    readme = (REPO / "hardware" / "enclosure" / "README.md").read_text()
    missing = [k for k in enc.UNSOURCED if f"`{k}`" not in readme]
    assert not missing, missing
