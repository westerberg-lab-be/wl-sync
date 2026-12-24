"""Keep-out areas that more than one stage holds (task 11 batch 2, fix round 1). Stage 6's
camera syncs and stage 7's frame clamps both keep out of ruling 112's clamp-chain box; it
lived in stage 7's module, so stage 6 imported stage 7, and a change there could shift stage
6's copper with nothing in stage 6 changed. Here neither stage owns it.

Not a stage module: the driver loads only sNN_<name>.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402

FB = ("F.Cu", "B.Cu")


def chain_box():
    """Ruling 112 (controller ruling R23): the input clamps' rows and their buffers (the
    placement check's INPUT_CHAINS, rows by ruling 111), from J3's courtyard south to the
    buffers', across the rows' whole extent, as their courtyards stand on the placed board.
    The frame clamps (CLAMPS) keep out of it on both outer layers: run straight through it, as
    they did, each of the 19 inputs' diode-to-resistor links had to cross both of them by a
    via beside its diode, and the clamp trial laid 51 of 57 (57 with them left out)."""
    from hardware.gen.route.search import rect_area
    ch = chk.INPUT_CHAINS["input clamps"]
    refs = [r for st in ch["stages"] for r in chk.ORDERED_GROUPS[st]["parts"]]
    cs = [placed.footprint(r).crtyd for r in refs + list(ch["served"])]
    j3 = placed.footprint("J3").crtyd
    return [rect_area(min(c[0] for c in cs), j3[3], max(c[2] for c in cs),
                      max(c[3] for c in cs), FB)]


# ---- the -12V tree's via rules (ruling 189 (d)); stage 8 laid them down, later stages hold them ----
# S-8 (NECK_FLOOR 2.0 mm): another net's via in the -12V plane voids a disc of about
# NEG12_VOID_R round its centre on In4. In a rectangle W wide (stage 2's tree: every one a
# bridge), vias along one edge only, their centres within W - NEG12_SIDE of it, leave the far
# side at least NEG12_SIDE - NEG12_VOID_R = 2.15 mm wherever they stand, and two of them
# cannot close both sides (driver run 1's and the first band's lesson: one via near each edge
# at the same x). So in a rectangle under 2 * NEG12_SIDE wide, no other net's via from W -
# NEG12_SIDE off its north (a row) or west (a column) edge to NEG12_VOID_R past its far edge.
NEG12_VOID_R = 0.6
NEG12_SIDE = 2.0 + NEG12_VOID_R + 0.15


# ruling 189 (d): a via-free lane down the middle of a wider -12V rectangle, and of the
# +12V strip between two parallel -12V rectangles under STRIP_MAX apart; 3.6 mm leaves 2.4 mm
# of plane past the 0.6 mm voids of vias on both sides of it (driver run 2: U89's escapes
# across the -12V column, and four vias across the +12V strip at x 265 to 268.5, each left
# its plane 1.9 mm, under stage 2's NECK floor of 2.0)
NEG12_LANE = 3.6
STRIP_MAX = 12.0


def neg12_via_bands():
    """Where another net's via may not stand in the -12V tree (neg12_rects()) and the +12V
    strips between its parallel rectangles, on In4: [Area]."""
    from hardware.gen.route.search import rect_area
    from hardware.gen.route.stages.s02_planes import neg12_rects
    out = []
    rects = [tuple(r[:4]) for r in neg12_rects()]
    half = NEG12_LANE / 2
    for x0, y0, x1, y1 in rects:
        w, h = x1 - x0, y1 - y0
        W = min(w, h)
        if W >= 2 * NEG12_SIDE:     # wide: a lane down its middle
            if h <= w:
                c = (y0 + y1) / 2
                out.append(rect_area(x0, c - half, x1, c + half, FB))
            else:
                c = (x0 + x1) / 2
                out.append(rect_area(c - half, y0, c + half, y1, FB))
            continue
        lo = max(W - NEG12_SIDE, 0.0)
        if h <= w:      # a row: vias only along its north edge
            out.append(rect_area(x0, y0 + lo, x1, y1 + NEG12_VOID_R, FB))
        else:           # a column: only along its west edge
            out.append(rect_area(x0 + lo, y0, x1 + NEG12_VOID_R, y1, FB))
    for a in rects:
        for b in rects:
            ax0, ay0, ax1, ay1 = a
            bx0, by0, bx1, by1 = b
            # +12V between a row a and the row b south of it, where they overlap in x
            gap = by0 - ay1
            lx0, lx1 = max(ax0, bx0), min(ax1, bx1)
            if ax1 - ax0 >= ay1 - ay0 and bx1 - bx0 >= by1 - by0 and 0 < gap < STRIP_MAX \
                    and lx1 > lx0:
                c = (ay1 + by0) / 2
                out.append(rect_area(lx0, c - half, lx1, c + half, FB))
            # and between a column a and the column b east of it, where they overlap in y
            gap = bx0 - ax1
            ly0, ly1 = max(ay0, by0), min(ay1, by1)
            if ay1 - ay0 > ax1 - ax0 and by1 - by0 > bx1 - bx0 and 0 < gap < STRIP_MAX \
                    and ly1 > ly0:
                c = (ax1 + bx0) / 2
                out.append(rect_area(c - half, ly0, c + half, ly1, FB))
    return out
