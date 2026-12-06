"""hardware/gen/silk_art.py and the lab's mark on the breakout's back silkscreen (fab,
2026-12-06). No KiCad needed: the artwork is read from the vendored SVG, the board from its
committed text."""
from __future__ import annotations

import hashlib
import math
import random
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))
import silk_art as sa  # noqa: E402
import gen_breakout_pcb as gen  # noqa: E402
from kicad_pcb import read_placed_pads  # noqa: E402

SVG = ROOT / "hardware" / "breakout" / "art" / "westerberg-lab-domain-black.svg"
BOARD = ROOT / "hardware" / "breakout" / "breakout.kicad_pcb"


@pytest.fixture(scope="module")
def art():
    return sa.parse(SVG.read_text(), 0.025)


def test_the_art_is_wl_styles_outlined_one_color_domain_lockup_unchanged():
    """Copied from wl-style 01-logo/svg/outlined/ at 8235b0a, byte for byte."""
    assert hashlib.sha256(SVG.read_bytes()).hexdigest() == (
        "99ecf8d65e738480a357d679292bd916de0aeb83febb6241d724573bde79ba53")
    text = SVG.read_text()
    assert "one color" in text and "#C9187B" not in text.upper()


def test_the_mark_is_brand_md_s_one_color_ring(art):
    """BRAND.md §1: eight of ten ring positions (0 and 324 degrees cleared), the singleton
    at 144 degrees an open circle, the target square at 252 degrees, items d = 22, R = 66."""
    assert (art.width, art.height) == (669.42, 147.54)
    assert len(art.disks) == 6 and len(art.rings) == 1 and len(art.rects) == 1
    r_ring, d = 66, 22
    cx0 = r_ring + d / 2                                      # the ring's centre: x 77,
    cy0 = next(y for x, y, _r in art.disks if x == d / 2)    # and the 180-degree item's y

    def angle(x, y):
        return round(math.degrees(math.atan2(cy0 - y, x - cx0))) % 360
    disks = sorted(angle(x, y) for x, y, _r in art.disks)
    (rx, ry, rr, rw), = art.rings
    sx, sy, sw, sh = art.rects[0]
    assert angle(rx, ry) == 144 and rr + rw / 2 == pytest.approx(11)
    assert angle(sx + sw / 2, sy + sh / 2) == 252 and sw == sh == 22
    assert disks == [36, 72, 108, 180, 216, 288]
    assert all(r == 11 for *_c, r in art.disks)


def test_curves_are_flattened_within_the_tolerance():
    p0, p1, p2 = (0.0, 0.0), (5.0, 10.0), (10.0, 0.0)
    pts = [p0] + sa._quad(p0, p1, p2, 0.01)
    for a, b in zip(pts, pts[1:]):
        # the curve's point half way between the chord's ends, by parameter
        t0 = a[0] / 10
        t1 = b[0] / 10
        t = (t0 + t1) / 2
        mid = (10 * t, 20 * t * (1 - t))
        chord = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        assert math.dist(mid, chord) <= 0.01 + 1e-12


def test_counters_are_cut_and_overlaps_merged_as_nonzero_fill_paints_them(art):
    """The glyphs' contours overlap and cross themselves (a variable font's instance); what
    silk_art writes, each outline with its counters cut in, read even-odd, must paint
    exactly what SVG's nonzero rule paints, at every sampled point."""
    rng = random.Random(7)
    checked = 0
    for g in art.glyphs:
        regs = [sa.fracture(o, h) for o, h in sa.fill_regions(g)]
        xs = [p[0] for c in g for p in c]
        ys = [p[1] for c in g for p in c]
        for _ in range(400):
            p = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
            want = sa.winding(p, g) != 0
            got = any(sa.inside(p, r) for r in regs)
            assert got == want, p
            checked += want
    assert checked > 2000


def test_a_self_crossing_contour_is_painted_by_nonzero():
    """A bow tie wound one way, and a square with a same-way square over it: their union."""
    bow = [(0, 0), (2, 2), (2, 0), (0, 2)]
    loops = sa.nonzero_loops([bow])
    assert len(loops) == 2 and all(abs(sa.area(c)) == pytest.approx(1) for c in loops)
    a = [(0, 0), (2, 0), (2, 2), (0, 2)]
    b = [(1, 1), (3, 1), (3, 3), (1, 3)]
    (u,) = sa.nonzero_loops([a, b])
    assert sa.area(u) == pytest.approx(7)
    hole = [(0.5, 0.5), (0.5, 1.5), (1.5, 1.5), (1.5, 0.5)]
    (reg,) = sa.fill_regions([[(0, 0), (2, 0), (2, 2), (0, 2)], hole])
    assert len(reg[1]) == 1
    f = sa.fracture(*reg)
    assert not sa.inside((1, 1), f) and sa.inside((0.25, 1), f)


def test_the_back_reads_from_the_back():
    """Mirrored: art x runs toward smaller board x."""
    assert sa.to_board((10, 5), (100, 50), 0.2, mirror=True) == (98.0, 51.0)
    assert sa.to_board((10, 5), (100, 50), 0.2, mirror=False) == (102.0, 51.0)


def test_the_smallest_strokes_print_at_015_mm():
    """LOCKUP_SCALE x the art's thinnest stroke (0.94 units) and narrowest gap (0.83)."""
    assert gen.LOCKUP_SCALE * 0.94 >= 0.15 and gen.LOCKUP_SCALE * 0.83 >= 0.15
    assert gen.CAPTION_SIZE >= 1.0


# ---- on the committed board ---------------------------------------------------------------
def _clear_box():
    x0, y0, x1, y1 = gen.lockup_box()
    c = 22 * gen.LOCKUP_SCALE                       # BRAND.md §1: one item diameter
    return x0 - c, y0 - c, x1 + c, y1 + c + gen.CAPTION_SIZE + 0.5


def test_the_lockup_and_its_clear_space_hold_no_pad_or_via():
    text = BOARD.read_text()
    x0, y0, x1, y1 = _clear_box()
    assert 0 < x0 and x1 < gen.BOARD_W and 0 < y0 and y1 < gen.BOARD_H
    at = re.findall(r"\(via\s+\(at ([-\d.]+) ([-\d.]+)\)", text)
    vias = [(float(a), float(b)) for a, b in at]
    assert len(vias) > 1000
    near = [v for v in vias if x0 - 0.8 < v[0] < x1 + 0.8 and y0 - 0.8 < v[1] < y1 + 0.8]
    assert not near, near
    pads = read_placed_pads(text)
    inside = [k for k, (x, y) in pads.items() if x0 - 1 < x < x1 + 1 and y0 - 1 < y < y1 + 1]
    assert not inside, inside
    for hx, hy in gen.chk.MOUNTING_HOLES.values():
        dx = max(x0 - hx, 0, hx - x1)
        dy = max(y0 - hy, 0, hy - y1)
        assert math.hypot(dx, dy) > gen.chk.MOUNTING_KEEPOUT_R_MM


def test_the_board_carries_the_lockup_and_caption_on_the_back():
    text = BOARD.read_text()
    back = re.findall(r'\(gr_(poly|circle|rect|text)\b[^\n]*(?:\n\t\t[^\n]*)*?'
                      r'\(layer "B\.SilkS"\)', text)
    assert sorted(set(back)) == ["circle", "poly", "rect", "text"]
    assert f'(gr_text "{gen.CAPTION}"' in text
    assert "(justify left top mirror)" in text
