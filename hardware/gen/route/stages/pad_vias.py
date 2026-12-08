"""A stage's vias beside its own plated pads, taken out (fab fix round 1, 2026-12-05). Shared
by stages 10 and 11, whose searches laid the board's only three: J7.22 (ACC_TRIG, stage 10),
J3.1 (RHS_STIM_OUT_TPC) and J3.46 (PD1_COMP_TPC, stage 11).

JLCPCB's capabilities page gives "Pad Hole-to-Hole Spacing 0.45mm" beside "Via Hole-to-Hole
Spacing 0.2mm" (https://jlcpcb.com/capabilities/pcb-capabilities, read 2026-12-05). The
engine holds a via only the board's own min_hole_to_hole (0.25 mm) from every drill, its own
net's included, so a search that ends a run at a plated pad may put its via in the pad's ring,
0.26 mm from the pad's hole. Such a via joins nothing the pad does not: a plated pad is on
every copper layer, and the via's copper overlaps the pad's. So it goes, with the stage's
tracks that only joined it to the pad, and any of the stage's track ends that the via alone
joined to the pad is carried into the pad along its own line.

The later stages' searches run on the board the routing was planned on: hold_removed() puts
each removed via, and its stub, back into a later stage's search grid (never into its copper),
so their place stays taken and the later stages lay exactly what they laid before. Without
it, the space ACC_TRIG's via left at J7.22 reshuffled stage 11's outputs to J7 and stage 11
failed (fab fix round 1, first try). REMOVED records what each stage's pass takes out, and the
pass fails the stage if what it finds is not that.

Not a stage module: the driver loads only sNN_<name>.py.
"""
from __future__ import annotations

import math

PAD_HOLE_TO_HOLE = 0.45     # JLCPCB, pad hole to hole (mm), edge to edge
STEP = 0.05                 # the extension's step, along its own line, on the grid's pitch

# What each stage's pass removes: {stage: [(net, via at, [stub track pts on In2.Cu])]}. Vias
# 0.6 mm on 0.3 mm drills, stubs 0.2 mm, as the engine laid them.
REMOVED = {
    10: [],                 # rev B (task 10): stage 10 lays no via in its own pad
    11: [("PD1_COMP_TPC", (113.6, 4.35), [[[113.75, 4.5], [113.6, 4.35]]]),
         ("RHS_STIM_OUT_TPC", (128.3, 10.05), [[[128.3, 10.2], [128.3, 10.05]]])],
}


def hold_removed(ctx, say=print) -> int:
    """Put the earlier stages' removed vias and stubs (REMOVED) into this stage's search grid
    as hard copper, origin "stage-NN-removed": obstacles only, never copper of the result.
    Returns how many pieces were held."""
    from hardware.gen.route.stage import RouteResult
    n = 0
    for stage, items in sorted(REMOVED.items()):
        if stage >= ctx.result.stage:
            continue
        ghost = RouteResult(stage=stage)
        for net, at, stubs in items:
            ghost.add_via(net, list(at), 0.6, 0.3)
            for pts in stubs:
                ghost.add_track(net, "In2.Cu", 0.2, pts)
        ctx.grid.add_copper(ghost, origin=f"stage-{stage:02d}-removed")
        n += len(ghost.vias) + len(ghost.tracks)
    say(f"hold_removed: {n} removed pieces of earlier stages held in the grid", flush=True)
    return n


def _end_in_pad(q, w, pad, in_poly, poly_dist) -> bool:
    """Is a track end at q, of width w, wholly inside the pad's copper (its round end too)?"""
    return in_poly(q[0], q[1], pad.polygon) and poly_dist(q[0], q[1], pad.polygon) >= w / 2


def _touches(q, w, pad, in_poly, poly_dist) -> bool:
    """Does a track end at q, of width w, reach the pad's copper (the round end within w/2 of
    the pad)? Used only for an earlier stage's end, which this pass cannot move."""
    return in_poly(q[0], q[1], pad.polygon) or poly_dist(q[0], q[1], pad.polygon) <= w / 2 + 1e-6


def _carry_in(e, o, w, pad, in_poly, poly_dist):
    """Where the end e of segment o-e goes so that it lies wholly inside the pad: on along its
    own line (at most 3 mm), else back along the segment toward o (the track already crosses
    the pad). In STEP steps of x or y, or both. None if neither reaches."""
    d = math.dist(o, e)
    ux, uy = (e[0] - o[0]) / d, (e[1] - o[1]) / d
    s = STEP / max(abs(ux), abs(uy))
    for sign, kmax in ((1, 60), (-1, int(d / s))):
        for k in range(1, kmax + 1):
            c = [round(e[0] + sign * ux * s * k, 4), round(e[1] + sign * uy * s * k, 4)]
            if _end_in_pad(c, w, pad, in_poly, poly_dist):
                return c
    return None


def _joined_layers(ctx, v) -> set:
    """The layers on which tracks of the via's net meet its copper, this stage's (fixed
    included) and the earlier stages', as prune_dangling counts them: a via joined on fewer
    than two is the engine's leftover, which the driver's prune removes (ACC_TRIG_TPC's by
    J3.40, whose run stays on In2.Cu)."""
    from hardware.gen.route.stage import _pt_seg
    x, y = v["at"]
    r = v["size"] / 2
    tracks = list(ctx.result.tracks) + [f["track"] for f in ctx.result.fixed if "track" in f]
    for e in getattr(ctx, "earlier", []):
        d = e.as_dict()
        tracks += d["tracks"] + [f["track"] for f in d["fixed"] if "track" in f]
    out = set()
    for t in tracks:
        if t["net"] != v["net"]:
            continue
        for a, b in zip(t["pts"], t["pts"][1:]):
            if (_pt_seg(x, y, *a, *b)[0] <= t["width"] / 2 + 1e-6
                    or math.dist(a, (x, y)) <= r + 1e-6 or math.dist(b, (x, y)) <= r + 1e-6):
                out.add(t["layer"])
    return out


def drop_pad_vias(ctx, say=print) -> list[dict]:
    """Remove each of this stage's vias (ctx.result.vias) whose hole is under
    PAD_HOLE_TO_HOLE from a plated pad hole of its own net and whose copper overlaps that
    pad's. Then, for each of the stage's tracks of the net with an end in the via's copper:
    a track whose every point lies in the via's copper or the pad's goes (the via's stub to
    the pad); an end already wholly inside the pad stays; any other end is moved along its
    own last segment's line until it is (_carry_in: KiCad's join, and the stage's islands(),
    take a track to a pad by its end inside the pad). An earlier stage's track end that the
    via alone joined to the pad, an end that cannot be carried in, or a pass that removes
    other than REMOVED[stage], is a failure (ctx.failed). Returns what was done."""
    from hardware.gen.route.stage import _in_poly, _poly_dist
    r = ctx.result
    holes = [h for h in ctx.obstacles["holes"] if h["plated"] and h["net"]]
    pads = [p for p in ctx.grid.pads if not p.smd and p.net]
    done = []
    for v in list(r.vias):
        vr = v["size"] / 2
        near = [h for h in holes if h["net"] == v["net"] and
                math.dist(h["at"], v["at"]) - h["diameter"] / 2 - v["drill"] / 2
                < PAD_HOLE_TO_HOLE - 1e-9]
        if not near:
            continue
        if len(_joined_layers(ctx, v)) < 2:
            continue                     # prune_dangling takes it (a via on one layer)
        h = min(near, key=lambda h: math.dist(h["at"], v["at"]))
        own = [p for p in pads if p.net == v["net"] and _in_poly(h["at"][0], h["at"][1], p.polygon)]
        if not own or _poly_dist(v["at"][0], v["at"][1], own[0].polygon) >= vr and not \
                _in_poly(v["at"][0], v["at"][1], own[0].polygon):
            continue                     # not in the pad's ring: a real via, left for the test
        pad = own[0]
        gap = math.dist(h["at"], v["at"]) - h["diameter"] / 2 - v["drill"] / 2

        def in_via(q):
            return math.dist(q, v["at"]) <= vr + 1e-6

        def covered(q):
            return in_via(q) or _in_poly(q[0], q[1], pad.polygon)

        rec = {"net": v["net"], "via": list(v["at"]), "pad": pad.key, "gap": round(gap, 3),
               "stubs": [], "moved": [], "kept": []}
        r.vias.remove(v)
        keep = []
        for t in r.tracks:
            pts = [list(q) for q in t["pts"]]
            if t["net"] != v["net"] or not (in_via(pts[0]) or in_via(pts[-1])):
                keep.append(t)
                continue
            if all(covered(q) for q in pts):
                rec["stubs"].append(f"{t['layer']} {pts}")
                continue
            for end, prev in ((len(pts) - 1, len(pts) - 2), (0, 1)):
                e, o = pts[end], pts[prev]
                if not in_via(e):
                    continue
                if _end_in_pad(e, t["width"], pad, _in_poly, _poly_dist):
                    rec["kept"].append(f"{t['layer']} end {e}")
                    continue
                q = _carry_in(e, o, t["width"], pad, _in_poly, _poly_dist)
                if q is None:
                    ctx.failed.setdefault(v["net"], []).append(
                        f"pad via at {v['at']}: {t['layer']} end {e} cannot reach {pad.key}")
                    continue
                rec["moved"].append(f"{t['layer']} {e} -> {q} ({math.dist(e, q):.3f} mm)")
                pts[end] = q
            keep.append(dict(t, pts=pts))
        r.tracks[:] = keep
        # an earlier stage's end that only this via joined to the pad cannot be moved here
        for e in ctx.earlier:
            for t in e.as_dict()["tracks"]:
                if t["net"] != v["net"]:
                    continue
                for q in (t["pts"][0], t["pts"][-1]):
                    if in_via(q) and not _touches(q, t["width"], pad, _in_poly, _poly_dist):
                        ctx.failed.setdefault(v["net"], []).append(
                            f"pad via at {v['at']}: stage {e.stage}'s {t['layer']} end {q} "
                            f"joined to {pad.key} only by it")
        say(f"  pad via {v['net']} at {v['at']}, {gap:.3f} mm from {pad.key}'s hole: removed; "
            f"stubs {rec['stubs']}, ends moved {rec['moved']}, ends in the pad "
            f"{rec['kept']}", flush=True)
        done.append(rec)
    say(f"pad vias: {len(done)} removed", flush=True)
    want = sorted((n, tuple(at)) for n, at, _ in REMOVED.get(r.stage, []))
    got = sorted((d["net"], tuple(d["via"])) for d in done)
    if got != want:
        ctx.failed.setdefault("pad-vias", []).append(f"removed {got}, REMOVED says {want}")
    return done
