"""Negotiated congestion (task N3): `negotiate()`, PathFinder's loop over the grid A*.

PathFinder (McMurchie and Ebeling, 1995), on the engine's own grid, rules and search. A
group of connections is routed together, its copper soft (`Grid.add_copper(..., group=,
key=)`): a connection may cross another group net's copper at a price instead of being
walled by it, and everything outside the group (pads, keep-outs, earlier copper) stays hard.
Each round:

1. Round 0 routes every connection, in the order given, with congestion
   (`route_connection(..., congestion=)`), and lays each path as soft copper under its key.
   A connection that finds no path is tried once more with soft copper free (no history, no
   present price). If that fails too it is hard-blocked: no amount of negotiating can route
   it, so it is reported with the hard obstacles that wall its terminals in
   (`Grid.blockers`) and never searched again (RF-5).
2. A path is contested where one of its cells (or vias) has occupancy > 0: another group
   net's copper would block it there, by the one clearance model (`Grid.occupancy`). Each
   contested cell's history grows by `h_step`, the present factor `p_fac` by `p_growth`,
   and every contested connection is ripped up (`Grid.remove_soft`) and re-routed, one at
   a time, in the order given, each seeing the others' current copper.
3. When nothing is contested the `checks` run (callables (grid, paths) -> [Hotspot]): the
   congestion that is not overlap, such as a plane neck under its floor. A hotspot adds
   `hot_step` to the history of every layer and of the via array within its radius, and
   rips every connection of the nets it names. The loop goes on.
4. It stops when it has converged (nothing contested and the checks clean), at
   `max_rounds` rounds (round 0 included), or when it has stalled: `stall_rounds` rounds in
   a row without the count of contested cells plus hotspots falling below its least so far.
   On a stop that is not convergence, `blockers` names the hard obstacles walling the
   contested cells.

A cell's price is the search's (task N2): (1 + history) x (1 + p_fac x occupancy), on the
step's length, and the same on `via_cost` for a via. Everything is ordered by the
connections' order (keys are unique), there is no randomness and no clock in any decision,
so a run is repeatable byte for byte; `RoundLog.seconds` is recorded but compared by
nothing.

When it returns, the group's soft copper on the grid is exactly the final paths' (RF-2): a
caller that keeps them removes each key's soft copper and lays the path as hard copper (or
as its stage's result).

Constants: the brief's starting values (p_fac0 0.5, p_growth 1.6, h_step 1.0, hot_step 4.0,
stall_rounds 6). NOT TUNED: no setting tried converges the crossing-bundles benchmark
(tests/hardware/test_route_negotiate.py, `bundles`); see task-N3-report.md (2026-12-01).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np

from .grid import LI, Grid
from .rules import LAYERS
from .search import (Congestion, Path, ViaSite, _terminal_bbox, _terminal_mask,
                     route_connection)

# How far round the contested cells `blockers` looks for the hard copper walling them (mm),
# and how far past its terminals' box a hard-blocked connection's report looks.
WALL_REACH = 1.0
WALL_MARGIN = 1.0
REROUTE_ALL = True
STUCK_ROUNDS = 1
MAX_BUMPS = 6
PROMOTE_LIMIT = 0
STICKY = False
_VIA = len(LAYERS)          # the via array's index in a cell key (layer index, iy, ix)


@dataclass(frozen=True)
class Connection:
    key: str                  # unique in the group; also the soft-copper key
    net: str
    sources: tuple
    goals: tuple
    layers: tuple
    kwargs: tuple = ()        # (name, value) pairs passed to route_connection


@dataclass(frozen=True)
class Hotspot:                # from a check: congestion that is not overlap
    kind: str                 # e.g. "neck:+5V:In2.Cu", "walled:U15.4"
    x: float
    y: float
    radius: float
    nets: tuple               # nets whose copper lies there, to be ripped up


@dataclass
class RoundLog:
    round: int
    contested_cells: int      # distinct contested cells (per layer, and the via array)
    ripped: tuple             # connection keys ripped up and re-routed in this round
    hotspots: tuple           # Hotspot.kind, found after this round's routing
    vias: int
    length_mm: float
    seconds: float = field(default=0.0, compare=False)   # wall time: logged, never decides


@dataclass
class Negotiated:
    paths: dict               # key -> search.Path
    converged: bool
    rounds: list              # [RoundLog]
    contested: list           # [(key, [(layer, x, y)])] at stop
    hard_blocked: list        # [(key, [(netname, origin)])]: unroutable even ignoring soft copper
    blockers: list            # [(netname, origin)] walling the contested cells, sorted
    stop: str = ""            # "converged", "stalled" or "max_rounds"


@dataclass
class _Laid:
    """A path as `Grid.add_copper` reads a RouteResult."""
    tracks: list
    vias: list
    fixed: tuple = ()


def negotiate(grid: Grid, conns: list[Connection], *, group: str = "neg",
              checks: tuple = (),
              max_rounds: int = 40, p_fac0: float = 0.5, p_growth: float = 1.6,
              h_step: float = 1.0, hot_step: float = 4.0, stall_rounds: int = 6
              ) -> Negotiated:
    """Route `conns` together by negotiated congestion (the module docstring). The grid
    keeps the final paths as soft copper of `group`, which must hold none when called."""
    keys = [c.key for c in conns]
    if len(set(keys)) != len(keys):
        dup = sorted({k for k in keys if keys.count(k) > 1})
        raise ValueError(f"connection keys must be unique in the group: {dup} repeat")
    for c in conns:
        if any(name == "congestion" for name, _ in c.kwargs):
            raise ValueError(f"connection {c.key!r} passes congestion; negotiate sets it")
    if any(k[0] == group for k in grid._soft):
        raise ValueError(f"the grid already holds soft copper of group {group!r}")
    if max_rounds < 1 or stall_rounds < 1:
        raise ValueError("max_rounds and stall_rounds must be at least 1")

    # history over the whole grid (N2's Congestion asks for it), on the layers in play only;
    # soft copper free is no history at all and no present price
    shape = (grid.ny, grid.nx)
    hist = {L: np.zeros(shape, dtype=np.float32)
            for L in sorted({LI[l] for c in conns for l in c.layers})}
    vhist = np.zeros(shape, dtype=np.float32)
    free = Congestion(group, {}, None, 0.0)
    p_fac = float(p_fac0)
    paths: dict[str, Path] = {}
    hard: list = []
    blocked: set = set()
    by_key = {c.key: c for c in conns}

    def search(c, cg):
        return route_connection(grid, c.net, list(c.sources), list(c.goals), c.layers,
                                **dict(c.kwargs), congestion=cg)

    def lay(c):
        """Route c at the current prices, or soft-free if that fails, and lay it soft; or
        report it hard-blocked."""
        p = search(c, Congestion(group, hist, vhist, p_fac))
        if p is None:
            p = search(c, free)
        if p is None:
            paths.pop(c.key, None)
            blocked.add(c.key)
            hard.append((c.key, _walled_in(grid, c, group)))
            return
        paths[c.key] = p
        grid.add_copper(_Laid(p.tracks(), p.vias()), group=group, key=c.key)

    rounds: list[RoundLog] = []
    stuck = {c.key: 0 for c in conns}                # rounds contested in a row
    bumps = {c.key: 0 for c in conns}                # times it has gone first
    prio: list = []                                  # keys that have gone first, latest last
    t0 = time.perf_counter()
    for c in conns:
        lay(c)
    ripped: tuple = ()
    best, since = math.inf, 0
    rnd = 0
    while True:
        contested = []                               # [(key, [(layer, x, y)])]
        cells = set()                                # {(layer index or _VIA, iy, ix)}
        for c in conns:
            if c.key in paths:
                named, keyed = _contested(grid, group, c, paths[c.key])
                if named:
                    contested.append((c.key, named))
                    cells |= keyed
        hot = []
        if not cells:
            view = {c.key: paths[c.key] for c in conns if c.key in paths}
            for chk in checks:
                hot.extend(chk(grid, view))
        rounds.append(RoundLog(rnd, len(cells), ripped, tuple(h.kind for h in hot),
                               sum(len(p.vias()) for p in paths.values()),
                               round(sum(_length(p) for p in paths.values()), 4),
                               round(time.perf_counter() - t0, 3)))
        if not cells and not hot:
            return Negotiated(paths, True, rounds, [], hard, [], "converged")
        metric = len(cells) + len(hot)
        if metric < best:
            best, since = metric, 0
        else:
            since += 1
        stop = ("stalled" if since >= stall_rounds else
                "max_rounds" if len(rounds) >= max_rounds else None)
        if stop:
            return Negotiated(paths, False, rounds, contested, hard,
                              _walling(grid, group, by_key, paths, contested), stop)
        # raise the prices, then rip up and re-route in the connections' order
        _charge(grid, hist, vhist, cells, h_step)
        for h in hot:
            _heat(grid, hist, vhist, h, hot_step)
        p_fac *= p_growth
        was = {k for k, _ in contested}
        if REROUTE_ALL:
            rip = set(paths)
        else:
            rip = {k for k, _ in contested}
        hot_nets = {n for h in hot for n in h.nets}
        rip |= {c.key for c in conns if c.net in hot_nets and c.key in paths}
        t0 = time.perf_counter()
        rnd += 1
        for c in conns:
            if c.key in paths:
                stuck[c.key] = stuck[c.key] + 1 if c.key in was else 0
        done = [c for c in conns if c.key in rip and c.key not in blocked]
        # the deadlock breaker: a connection contested STUCK_ROUNDS rounds running goes
        # first, takes the room it wants (soft copper free, history kept), and rips the
        # connections whose copper is in that room; they re-route round it. Bounded by
        # MAX_BUMPS per connection, so it cannot cycle.
        first = [c for c in done if stuck[c.key] >= STUCK_ROUNDS and bumps[c.key] < MAX_BUMPS]
        if PROMOTE_LIMIT:
            first = first[:PROMOTE_LIMIT]
        for c in first:
            if c.key in prio:
                prio.remove(c.key)
            prio.append(c.key)
        gone = set()
        bumped = {c.key for c in first}
        if STICKY:
            first = [by_key[k] for k in prio if k in rip and k not in blocked]
        for c in first:
            grid.remove_soft(group, c.net, c.key)
            paths.pop(c.key, None)
            gone.add(c.key)
            if c.key not in bumped:
                lay(c)
                continue
            bumps[c.key] += 1
            want = search(c, Congestion(group, hist, vhist, 0.0))
            if want is not None:
                for k in _holders(grid, group, c, want):
                    if k not in gone:
                        q = by_key[k]
                        grid.remove_soft(group, q.net, k)
                        paths.pop(k, None)
                        gone.add(k)
            lay(c)
        firsts = {c.key for c in first}
        rest = [c for c in conns if (c.key in rip or c.key in gone) and c.key not in firsts
                and c.key not in blocked]
        for c in rest:                               # one at a time: each sees the others
            if c.key not in gone:
                grid.remove_soft(group, c.net, c.key)
                paths.pop(c.key, None)
            lay(c)
        ripped = tuple(c.key for c in first) + tuple(c.key for c in rest)


def _holders(grid: Grid, group: str, c: Connection, path: Path) -> list:
    """The keys of the group's other connections whose soft copper would block `path`
    (its cells, and its vias in the via array), by the one clearance model; in order of
    first meeting, then sorted by nothing else (the caller orders by conn order)."""
    vias = path.vias()
    q = grid._query(path.net, path.width, c.layers, _via_of(c, path) if vias else None)
    pts = [(LI[lay], x, y) for lay, x, y in path.cells] + \
        [(_VIA, v["at"][0], v["at"][1]) for v in vias]
    out = []
    seen = set()
    for L, x, y in pts:
        ix, iy = grid.ix(x), grid.iy(y)
        for i in grid.objs_in((ix, iy, ix, iy)):
            o = grid.objs[i]
            if o.key in seen or not grid._is_soft(o, q, group):
                continue
            trk, vt = grid._limits(q, o)
            t = vt if L == _VIA else next((t for LL, t in trk if LL == L), None)
            if t is None:
                continue
            oy0, _, ox0, _ = o.rect
            if grid.field_of(int(i))[iy - oy0, ix - ox0] < t:
                seen.add(o.key)
                out.append(o.key)
    return out


def _length(p: Path) -> float:
    return sum(math.hypot(b[0] - a[0], b[1] - a[1])
               for t in p.tracks() for a, b in zip(t["pts"], t["pts"][1:]))


def _via_of(c: Connection, path: Path):
    """The via the search asked about for c: the rules' via, if c may use one."""
    kw = dict(c.kwargs)
    return path.via if (kw.get("allow_via", True)
                        or any(isinstance(g, ViaSite) for g in c.goals)) else None


def _contested(grid: Grid, group: str, c: Connection, path: Path):
    """The cells of `path` that another group net's copper would block, as
    ([(layer, x, y)], {(layer index or _VIA, iy, ix)}). A via is contested at its centre
    in the via array; its cells on each layer are tested as track cells too."""
    ixs = [grid.ix(x) for _, x, _ in path.cells]
    iys = [grid.iy(y) for _, _, y in path.cells]
    box = (max(0, min(ixs) - 1), max(0, min(iys) - 1),
           min(grid.nx - 1, max(ixs) + 1), min(grid.ny - 1, max(iys) + 1))
    vias = path.vias()
    via = _via_of(c, path) if vias else None
    occ, vocc = grid.occupancy(path.net, path.width, box, c.layers, via, group)
    named, keyed = [], set()
    for (lay, x, y), ix, iy in zip(path.cells, ixs, iys):
        L = LI[lay]
        if occ[L][iy - box[1], ix - box[0]] and (L, iy, ix) not in keyed:
            keyed.add((L, iy, ix))
            named.append((lay, x, y))
    for v in vias:
        x, y = v["at"]
        ix, iy = grid.ix(x), grid.iy(y)
        if vocc[iy - box[1], ix - box[0]] and (_VIA, iy, ix) not in keyed:
            keyed.add((_VIA, iy, ix))
            named.append(("via", x, y))
    return named, keyed


def _charge(grid: Grid, hist: dict, vhist: np.ndarray, cells: set, step: float) -> None:
    """Add `step` to the history of each contested cell (per layer, and in the via array),
    once a round however many paths contest it."""
    for L, iy, ix in sorted(cells):
        a = vhist if L == _VIA else hist[L]
        a[iy, ix] += step


def _heat(grid: Grid, hist: dict, vhist: np.ndarray, h: Hotspot, step: float) -> None:
    """Add `step` to the history of every layer and of the via array within h's radius."""
    r = h.radius
    ix0, iy0 = max(0, grid.ix(h.x - r) - 1), max(0, grid.iy(h.y - r) - 1)
    ix1, iy1 = min(grid.nx - 1, grid.ix(h.x + r) + 1), min(grid.ny - 1, grid.iy(h.y + r) + 1)
    if ix1 < ix0 or iy1 < iy0:
        return
    X = (grid.x0 + np.arange(ix0, ix1 + 1) * grid.pitch)[None, :]
    Y = (grid.y0 + np.arange(iy0, iy1 + 1) * grid.pitch)[:, None]
    inside = np.hypot(X - h.x, Y - h.y) <= r
    sl = (slice(iy0, iy1 + 1), slice(ix0, ix1 + 1))
    for a in hist.values():
        a[sl][inside] += step
    vhist[sl][inside] += step


# ---- reports: the hard copper in the way ----------------------------------------------------
def _dilate8(a: np.ndarray) -> np.ndarray:
    b = a.copy()
    b[1:, :] |= a[:-1, :]
    b[:-1, :] |= a[1:, :]
    b[:, 1:] |= b[:, :-1].copy()
    b[:, :-1] |= b[:, 1:].copy()
    return b


def _flood(seed: np.ndarray, free: np.ndarray) -> np.ndarray:
    """The cells of `free` 8-connected to `seed`'s free cells."""
    cur = seed & free
    while True:
        nxt = _dilate8(cur) & free
        if np.array_equal(nxt, cur):
            return cur
        cur = nxt


def _width(grid: Grid, c: Connection) -> float:
    w = dict(c.kwargs).get("width")
    return grid.rules.width(c.net) if w is None else w


def _walled_in(grid: Grid, c: Connection, group: str) -> list:
    """What walls a hard-blocked connection's terminals in: within its terminals' box
    (grown by WALL_MARGIN), the cells reachable from each side's terminals on any of its
    layers, ignoring soft copper; the hard-blocked cells bordering a side that is sealed
    off (reaches no edge of the box), or both sides' if neither is; and `Grid.blockers`
    there."""
    goal_terms = [t for t in c.goals if not isinstance(t, ViaSite)]
    boxes = [b for b in (_terminal_bbox(grid, t) for t in list(c.sources) + goal_terms)
             if b is not None]
    if not boxes:
        return []
    m = WALL_MARGIN
    box = (max(0, grid.ix(min(b[0] for b in boxes) - m)),
           max(0, grid.iy(min(b[1] for b in boxes) - m)),
           min(grid.nx - 1, grid.ix(max(b[2] for b in boxes) + m)),
           min(grid.ny - 1, grid.iy(max(b[3] for b in boxes) + m)))
    w = _width(grid, c)
    lay = sorted(LI[l] for l in c.layers)
    blk, _ = grid.masks(c.net, w, box, c.layers, None, soft=group)
    free = np.zeros_like(blk[lay[0]])
    for L in lay:
        free |= ~blk[L]
    sides = []
    for terms in (list(c.sources), goal_terms):
        if not terms:
            continue
        seed = np.zeros_like(free)
        for t in terms:
            for a in _terminal_mask(grid, t, box, lay, c.net).values():
                seed |= a
        reach = _flood(seed, free)
        if reach.any():
            ring = _dilate8(reach) & ~free
            sealed = not (reach[1, :].any() or reach[-2, :].any()
                          or reach[:, 1].any() or reach[:, -2].any())
        else:
            ring, sealed = seed, True                 # its own cells are walled
        sides.append((sealed, ring))
    rings = [r for s, r in sides if s] or [r for _, r in sides]
    edge = np.zeros_like(free)
    for r in rings:
        edge |= r
    return grid.blockers(_cells(grid, box, edge, blk, lay), c.net, w)


def _cells(grid, box, edge, blk, lay) -> list:
    """[(layer, x, y)] of the `edge` cells, on each layer where they are blocked."""
    ys, xs = np.nonzero(edge)
    out = []
    for iy, ix in zip(ys.tolist(), xs.tolist()):
        x, y = grid.x(ix + box[0]), grid.y(iy + box[1])
        out += [(LAYERS[L], x, y) for L in lay if blk[L][iy, ix]]
    return out


def _walling(grid: Grid, group: str, by_key: dict, paths: dict, contested: list) -> list:
    """The hard obstacles walling the contested cells: per contested connection, the
    hard-blocked cells within WALL_REACH of its contested cells that border a free one (on
    the same layer, or in the via array), named by `Grid.blockers`. Sorted, once each."""
    out = set()
    r = int(math.ceil(WALL_REACH / grid.pitch))
    for key, named in contested:
        c, p = by_key[key], paths[key]
        w = _width(grid, c)
        ixs = [grid.ix(x) for _, x, _ in named]
        iys = [grid.iy(y) for _, _, y in named]
        box = (max(0, min(ixs) - r - 2), max(0, min(iys) - r - 2),
               min(grid.nx - 1, max(ixs) + r + 2), min(grid.ny - 1, max(iys) + r + 2))
        has_via = any(lay == "via" for lay, _, _ in named)
        blk, vblk = grid.masks(c.net, w, box, c.layers, p.via if has_via else None,
                               soft=group)
        H, W = box[3] - box[1] + 1, box[2] - box[0] + 1
        seeds: dict = {}
        for (lay, _, _), ix, iy in zip(named, ixs, iys):
            a = seeds.setdefault(lay, np.zeros((H, W), dtype=bool))
            a[iy - box[1], ix - box[0]] = True
        cells = []
        for lay, seed in seeds.items():
            b = vblk if lay == "via" else blk[LI[lay]]
            near = seed
            for _ in range(r):
                near = _dilate8(near)
            edge = near & b & _dilate8(~b)
            ys, xs = np.nonzero(edge)
            cells += [(lay, grid.x(ix + box[0]), grid.y(iy + box[1]))
                      for iy, ix in zip(ys.tolist(), xs.tolist())]
        out.update(grid.blockers(cells, c.net, w))
    return sorted(out)
