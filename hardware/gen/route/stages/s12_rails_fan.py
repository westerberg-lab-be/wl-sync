"""Stage 12 (rev B, task 11o): the rail branches and the fan pair, routing-brief §3 step 12 (N-6,
G-24, N-3, P-14). The last copper of the board: after it every net is complete.

Board frame, mm, y down. Every via 0.6 mm on a 0.3 mm drill (N-14), none in or within 0.2 mm of
an SMD pad (N-16); the rails' branches 0.4 mm (N-6), the grounds' 0.2 mm (their class), the fan
pair 0.8 mm (N-3). Nothing crosses stage 7's walls, no via stands in stage 9's NO_VIA areas, and
what stage 11 held for this stage it still keeps clear of (s11.stage12_clear(): U11's fan-out,
the fan pair's way, stage 10's ways, N-17's facing layer, S-8's listed pins).

HAND-PLANNED (fixed()): the ways the earlier stages held, laid as they were held: stage 10's
PROTECT_WAYS of the plane nets, and the fan pair's way from the inlet to J52 (fan_way.FAN_WAY,
ruling 127).

THE ENGINE (route(ctx)):
1. U11's pin stage 11 held a way for (U11_R13: U11.19, N-13's U11 exemption);
2. every rail and ground pad's way to its plane, planned together as stage 11 planned and proved
   them (s11.plane_plan(), plane_ways: a stub of at most 5.0 mm to a via in its own plane's
   fill, or the long way on the signal layers), and held;
3. the fan pair's other pads: its capacitors at the inlet and the second header, clear of those
   ways;
4. the ways planned again on the board with the fan pair laid, and laid.

THE PLANES. S-8 (the judge) holds every contact of every plane to 2.0 mm of copper. Some vias of
this stage would take a plane under that; each is held out of one box (NECK_KEEPS), found by
taking vias away one at a time and measuring again. plane_check() then runs the judge's own S-8
on the finished copper, and the stage fails on what S-8 refuses.

COMPLETE: the nine nets left for this stage. DUE: G-3 (FAN_RTN's one tie, never flooded), which
the fan pair's copper is the first to bear on.
"""
from __future__ import annotations

import math
import time

STAGE = 12
NAME = "rails-fan"
DUE = ["G-3"]

F, B = "F.Cu", "B.Cu"
VIA = {"size": 0.6, "drill": 0.3}
W_FAN = 0.8                           # N-3
FAN = ("FAN_12V", "FAN_RTN")
FAN_POPS = 4_000_000
NETS = sorted(["+12V", "-12V", "+5V", "+3V3", "AGND", "DGND", "INTAN_GND", *FAN])
COMPLETE = NETS

# Where no via but the named plane's own stands: (x0, y0, x1, y1, the plane's net; None: no via
# of any net, where it is the plane's own via that stood too far up a pocket). An edge a via came
# to stand on is set between two 0.05 mm grid steps.
NECK_KEEPS = [
    # C77.2's AGND via at (237.75, 146.40) left C77.1's -12V via 1.31 mm in task 11n's
    # look-ahead; on the final copper, put back, it necks its own AGND contact (1.88 mm)
    (236.7, 145.3, 239.175, 147.5, "-12V"),
    # U14.19's DGND via at (141.60, 81.65) left C32.1's and U14.20's +3V3 vias 1.66 mm
    (141.0, 81.05, 142.2, 82.25, "+3V3"),
    # U70.19's DGND via at (95.35, 100.05) left U70.20's +5V via 1.43 mm
    (94.75, 99.45, 95.95, 100.65, "+5V"),
    # U72.19's DGND via at (96.35, 161.30) left U72.20's +5V via 1.84 mm; with only that via's
    # own place held, it moved to (96.95, 161.30), on 1.29 mm of DGND
    (95.75, 160.7, 97.5, 162.2, "+5V"),
    # C153.1's +5V via at (90.50, 164.00) left C153.2's DGND via 1.87 mm, on a return to NT1
    # (G-8)
    (89.9, 163.4, 91.075, 164.6, "DGND"),
    # R121.1's +3V3 via at (170.95, 31.30), in the corner its plane has beside stage 7's via at
    # (169.25, 32.35), had 1.75 mm; west of that via, 1.65; it goes out of both pockets
    (169.0, 29.3, 173.0, 33.3, None),
]


def _r(v):
    v = round(float(v), 4)
    return 0.0 if v == 0 else v


def _t(net, pts, width, layer=F):
    return {"track": {"net": net, "layer": layer, "width": _r(width),
                      "pts": [[_r(x), _r(y)] for x, y in pts]}}


def _v(net, at):
    return {"via": {"net": net, "at": [_r(at[0]), _r(at[1])], **VIA}}


# ---- the ways the earlier stages held ---------------------------------------------------------
def held() -> dict:
    """{pad key or fan net: [fixed pieces]}: every way an earlier stage held for this one."""
    from hardware.gen.route import fan_way
    from hardware.gen.route.stages import plane_ways as pw
    from hardware.gen.route.stages import s10_comparators as s10
    out = {}
    for key, (net, w, pts, via) in s10.PROTECT_WAYS.items():
        if net in pw.PLANE:
            out[key] = [_t(net, pts, max(w, pw.width(net))), _v(net, via)]
    for net, (tracks, vias) in fan_way.FAN_WAY.items():
        out[net] = [_t(net, pts, fan_way.FAN_W, layer) for layer, pts in tracks] + \
            [_v(net, at) for at in vias]
    return out


def fixed() -> list[dict]:
    return [f for _key, pieces in sorted(held().items()) for f in pieces]


def zones() -> list[dict]:
    return []


def nets(board_nets):
    """None for the driver's default loop: route(ctx) lays the stage's nets."""
    return []


def layers(net):
    return (F, B)


def order(nets):
    return []


# ---- what the stage's own vias keep clear of --------------------------------------------------
def neck_keep(net):
    """keep(net) of NECK_KEEPS: ([], [Area no via of `net` stands in])."""
    from hardware.gen.route.search import rect_area
    return [], [rect_area(*b[:4], (F, B)) for b in NECK_KEEPS if b[4] != net]


# ---- the fan pair's other pads ------------------------------------------------------------------
def fan(ctx, ways, say=print) -> None:
    """FAN_WAY joins D44.1 and NT2.1 to J52. Each other pad of the pair joins its net's copper,
    nearest first, on the outer layers at N-3's 0.8 mm, clear of `ways(net)`."""
    from hardware.gen.route.search import Copper, route_connection
    from hardware.gen.route.stages import plane_ways as pw
    from hardware.gen.route.stages import s07_split_crossings as s7
    from hardware.gen.route.stages import s09_analog_distribution as s9
    from hardware.gen.route.stages import s11_remaining_digital as s11
    g = ctx.grid
    for net in FAN:
        at = [q for n, q in pw.ends(ctx) if n == net]
        left = [p for p in g.pads if p.net == net and not any(
            p.bbox[0] <= q[0] <= p.bbox[2] and p.bbox[1] <= q[1] <= p.bbox[3] for q in at)]
        while left:
            left.sort(key=lambda p: (min(math.dist(p.at, q) for q in at), p.key))
            goal = left.pop(0)
            a, v = ways(net)
            path = route_connection(g, net, [Copper(net, layers=(F, B))], [goal], (F, B),
                                    width=W_FAN, avoid=s11.on_inner(s7.walls() + a),
                                    via_avoid=s9.no_via(net) + v, max_pops=FAN_POPS)
            say(f"  {net} -> {goal.key}: {'ok' if path else 'FAILED'}", flush=True)
            if path is None:
                ctx.failed.setdefault(net, []).append(goal.key)
                continue
            ctx.result.add_path(path)
            g.add_copper(ctx.result, origin=f"stage-{STAGE:02d}")
            at.append(goal.at)


# ---- the planes ---------------------------------------------------------------------------------
def plane_check(ctx, say=print) -> list:
    """The judge's S-8 on the board with this stage's copper as the driver will write it
    (pruned): what it refuses. Logs all it says."""
    from hardware.gen.route import plane_necks
    from hardware.gen.route.stage import prune_dangling
    from hardware.gen.route.stages import s11_remaining_digital as s11
    pruned, _ = prune_dangling(ctx.result, ctx.grid.pads,
                               existing=list(ctx.earlier) + [ctx.obstacles])
    status, lines, bad = plane_necks.s8(s11.placed_board(ctx), list(ctx.earlier) + [pruned])
    for line in lines:
        say(f"  S-8: {line}", flush=True)
    say(f"S-8: {status}, {len(bad)} refused", flush=True)
    return bad if status == "FAIL" else []


# ---- the stage ----------------------------------------------------------------------------------
def route(ctx) -> None:
    from hardware.gen.route.stages import plane_ways as pw
    from hardware.gen.route.stages import s10_comparators as s10
    from hardware.gen.route.stages import s11_remaining_digital as s11
    from hardware.gen.route.stages.pad_vias import hold_removed
    from hardware.gen.route.stages.s04_barrier_parts import LINES, IntanLine
    say, t0 = print, time.time()
    origin = f"stage-{STAGE:02d}"
    hold_removed(ctx, say)
    u11, clear = s11.stage12_clear(ctx, s11.remaining(ctx))
    keep = s11.all_of([clear, neck_keep])
    line = IntanLine(ctx.grid, ctx.result, ctx.rules, log=say)
    line.add_fences(sorted(LINES))
    P = {p.key: p for p in ctx.grid.pads}
    for key, end in sorted(u11.items()):
        if end is not None:                     # stage12_clear() fails the stage on a None
            ctx.result.add_track(P[key].net, F, ctx.rules.width(P[key].net),
                                 [list(P[key].at), list(end)])
            ctx.result.add_via(P[key].net, list(end), VIA["size"], VIA["drill"])
    ctx.grid.add_copper(ctx.result, origin=origin)
    done = set(s11.U11_R13) | set(s10.PROTECT_WAYS)

    def plan(when):
        got, none, n = s11.plane_plan(ctx, line, keep, done, say=say)
        say(f"stage 12, {when}: {len(got)} of {n} pads have a way to their plane; none for "
            f"{none} ({time.time() - t0:.0f} s)", flush=True)
        return got, none
    ways, _none = plan("before the fan pair")
    fan(ctx, s11.held_keep(pw.items(ctx, ways), ctx.rules), say)
    ways, none = plan("with the fan pair laid")
    for key in none:
        ctx.failed[f"way-{key}"] = [key]
    for key in sorted(ways):
        ctx.result.add_path(ways[key])
    ctx.grid.add_copper(ctx.result, origin=origin)
    for fault in plane_check(ctx, say):
        ctx.failed.setdefault("S-8", []).append(fault)
    say(f"stage 12: {time.time() - t0:.0f} s, {len(ctx.failed)} failed", flush=True)
