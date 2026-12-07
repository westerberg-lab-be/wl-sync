"""The placed board's pads, for the stage modules (rev B, task 9, 2026-12-07).

Rev A's stage modules typed every pad centre they planned against. Rev B moved most parts, so
a plan written that way would carry rev A's geometry; and a placement nudge would mean
retyping it again. The rev-B modules read pad centres here instead, from the board the
driver has just placed (build/route/placed/breakout.kicad_pcb, gen_breakout_pcb.py's output,
which route_breakout.py writes before it calls any module's fixed() or zones()). Every hand
plan is then written relative to the pads it joins, and a route file still records the
placement it was routed on, so a moved pad still refuses the old file.

Not a stage module: the driver loads only sNN_<name>.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PLACED = ROOT / "build" / "route" / "placed" / "breakout.kicad_pcb"

_CACHE: dict = {}


def _board():
    """{'REF.NUM': check_breakout_placement.Pad} of the placed board, read once per file
    version."""
    if not PLACED.exists():
        raise FileNotFoundError(
            f"{PLACED} is missing: the stage modules plan against the placed board, which "
            f"`route_breakout.py build` (or `route N`) writes first")
    st = PLACED.stat()
    key = (st.st_mtime_ns, st.st_size)
    if _CACHE.get("key") != key:
        sys.path.insert(0, str(ROOT / "hardware" / "gen"))
        import check_breakout_placement as chk
        b = chk.read_board(PLACED.read_text())
        pads = {}
        for fp in b["footprints"]:
            for p in fp.pads:
                if p.num:
                    pads.setdefault(f"{p.ref}.{p.num}", p)
        _CACHE.update(key=key, pads=pads,
                      fps={fp.ref: fp for fp in b["footprints"]})
    return _CACHE


def pad(key: str):
    """The pad 'REF.NUM' (x, y, hx, hy, net, box)."""
    return _board()["pads"][key]


def at(key: str) -> tuple[float, float]:
    """Pad 'REF.NUM''s centre, rounded to 0.1 um."""
    p = pad(key)
    return (round(p.x, 4), round(p.y, 4))


def box(key: str) -> tuple[float, float, float, float]:
    return tuple(round(v, 4) for v in pad(key).box)


def pads_of(ref: str) -> list:
    """Every numbered pad of a footprint."""
    return [p for k, p in _board()["pads"].items() if k.split(".")[0] == ref]


def net_pads(net: str) -> list:
    return [p for p in _board()["pads"].values() if p.net == net]


def footprint(ref: str):
    return _board()["fps"][ref]


def rect_union(rects) -> list[tuple[float, float]]:
    """The outline of a union of axis-aligned rectangles (x0, y0, x1, y1), as one polygon
    without holes, its points in order and collinear points dropped. A plane's tree of
    fingers is drawn as rectangles and poured as one zone, whose outline must be one polygon.
    Raises ValueError if the union is not one simply connected piece, or two of its cells
    meet only at a corner."""
    xs = sorted({v for r in rects for v in (r[0], r[2])})
    ys = sorted({v for r in rects for v in (r[1], r[3])})
    ix = {v: i for i, v in enumerate(xs)}
    iy = {v: i for i, v in enumerate(ys)}
    cov = set()
    for x0, y0, x1, y1 in rects:
        for i in range(ix[x0], ix[x1]):
            for j in range(iy[y0], iy[y1]):
                cov.add((i, j))
    # boundary edges, directed so the covered cell is on the left (grid indices)
    nxt = {}
    for i, j in cov:
        for (di, dj), a, b in (((0, -1), (i, j), (i + 1, j)), ((1, 0), (i + 1, j), (i + 1, j + 1)),
                               ((0, 1), (i + 1, j + 1), (i, j + 1)), ((-1, 0), (i, j + 1), (i, j))):
            if (i + di, j + dj) not in cov:
                if a in nxt:
                    raise ValueError(f"rect_union: cells meet at a corner near "
                                     f"({xs[a[0]]}, {ys[a[1]]})")
                nxt[a] = b
    start = min(nxt)
    loop, p = [start], nxt[start]
    while p != start:
        loop.append(p)
        p = nxt[p]
    if len(loop) != len(nxt):
        raise ValueError("rect_union: the rectangles are not one piece without holes")
    pts = [(xs[i], ys[j]) for i, j in loop]
    out = []
    for k, q in enumerate(pts):
        a, b = pts[k - 1], pts[(k + 1) % len(pts)]
        if not ((a[0] == q[0] == b[0]) or (a[1] == q[1] == b[1])):
            out.append(q)
    return out
