"""The breakout board's routing driver (task R1b, 2026-11-24): the routed board is a build.

    python hardware/gen/route_breakout.py build [--through N]
    python hardware/gen/route_breakout.py route N
    python hardware/gen/route_breakout.py relock OLD_PLACED [--added]

`build` places the board (gen_breakout_pcb.py --out build/route/placed), replays every
committed route file hardware/breakout/routes/stage-NN.json (through stage N, if given) onto
it with no search, fills the zones, and writes hardware/breakout/breakout.kicad_pcb,
hardware/breakout/routes/built.json (the stamp, below) and the stage contract the judge
reads (task R2, fix round 1), each the union over the stages replayed:

- routes/complete.nets: the nets the stages complete, one per line. A stage module may
  declare COMPLETE (a list, or a function complete(nets) given the nets the stage touched);
  the default is the nets the stage routes with tracks or vias of its own (the default loop,
  route(ctx) or fixed()). A zone never completes a net.
- routes/touched.nets: every net with copper of the stages, zones included.
- routes/due.txt: the judge's check IDs, or check/clause keys (G-1/overlap), that must PASS
  from that stage on: each stage module's DUE.

The route file records its stage's `complete` and `due`; a route file whose record is not
its module's (when the module is there) is refused, as `fixed` is. The judge
runs `judge_layout.py BOARD --complete-nets routes/complete.nets`, and reads touched.nets
and due.txt beside it. (routes/routed.nets, R1b's list of every touched net, is retired: a
zone listed there made a plane net look complete.) The generator's breakout.kicad_pro
and breakout.kicad_dru are written beside the board if they differ from the committed ones.
`route N` searches stage N, whose plan is the module hardware/gen/route/stages/sNN_<name>.py,
on top of the stages before N, and builds through N; its route file reaches routes/ only
once that build has succeeded. Both print KiCad's unrouted-connection count over the
complete nets and over the whole board.

So a placement nudge costs a rebuild, not a hand re-route: change ANCHORS in the generator,
then `build`. Copper comes only from the route files, and route files are generated: a
hand fix is written into its stage module's fixed(), which `route N` carries into the
route file (the routing plan's Global Constraints). Nobody edits copper in pcbnew. Hence
three refusals, each before anything is written:

- STALE PLACEMENT OR RULES (Review Focus 1, 2). Each route file records the sha256 of the
  placed board it was routed on (the generator's bytes, uuids seeded) and Rules.sha256 (the
  parsed .kicad_dru, the .kicad_pro's net_settings and its board-level rules after KiCad's
  defaults). A file whose hashes differ from this build's is refused, by name: its copper
  would land on moved pads or against changed clearances. Re-route that stage.
- A HAND-EDITED ROUTE FILE. A route file whose `fixed` differs from its stage module's
  fixed() is refused (when the module is there; a module that is there and does not import
  is refused itself): the fix belongs in the module. And a route file that is not the one
  the board was last built from (built.json's digest of it, for a file of the same name) is
  refused: route files are written by `route N`, which builds at once, so a route file that
  changed since the last build was edited by hand. (A file the stamp has never listed has
  nothing to be compared with; `build --through N` keeps the digests of the files after N
  that the previous stamp held.)
- HAND EDITS ON THE BOARD (Review Focus 4). The committed board must be what the driver
  last wrote: built.json holds digests of its tracks, vias, pours (fills aside), copper
  drawings and text, footprints and everything else, taken from the file's own top-level
  blocks, and the board is compared with it. Anything else (a track drawn in pcbnew, a
  moved footprint, a filled rectangle on B.Cu) is a hand edit that a rebuild would
  silently discard, and is refused. A board with no stamp is accepted only if its copper
  equals the route files' through some stage.

`relock OLD_PLACED` is for a changed part value (Task 5i, ruling 197). The placed board holds
each part's value as text, so a new value makes every route file stale though nothing has moved.
OLD_PLACED is a copy of build/route/placed/breakout.kicad_pcb from before the change (place()
overwrites it, so copy it first). The route files must have been routed on it, and the new
placement must be the same file but for the text of Value properties; then only
placement_sha256 is rewritten in each route file, all are replayed with no search, and nothing
is written unless every digest of the built board but the footprints' is the old stamp's.
It does not judge the part: "DNP" or another part's name passes as a new value too. The files are
moved into place one by one, so if it is cut off there, restore them with git and run it again.

`relock OLD_PLACED --added` is for parts put on the board after its stages were routed (Task 5j,
ruling 199). The new placement may differ from the old one by more than values, but only by: whole
footprints that were not there, with surface-mounted pads only; new nets; and an old pad's net, if
no route file has copper of the old net or of the new one. (Net numbers are compared as names. The
schematic path of a part of several gates may name another of its gates: KiCad's export picks one,
and another after any change of the sheet.) Every other block must be the same, in the same order,
so the generator writes the new parts last. Each new pad, and each pad whose net changed, must
stand off every track and via of the route files by the board's rules, its own net's included. The
rest is as above: no search, and the built board's tracks, vias, pours, copper drawings and
everything else but the footprints must have the old stamp's digests.

A stage module defines STAGE (int), NAME (str), nets(board_nets) -> [net], zones() ->
[zone dict], layers(net) -> (layer, ...), order(nets) -> [net] and fixed() -> [{"track": ...}
| {"via": ...}] (the plan's stage interface), and may define COMPLETE and DUE (above). The
driver lays `fixed` first, adds the zones, then routes each net in `order`: pad by pad,
nearest unjoined pad first, from the pads and copper already joined, starting from the
net's fixed copper if it has some. A module may instead define route(ctx) to route its nets
itself (ctx: grid, result, nets, obstacles, rules, route_net, failed, earlier_nets,
earlier: the earlier stages' RouteResults, for a stage that searches on a grid of its own,
task R5, and placed: the placed board the obstacles were extracted from). The result is
pruned of dangling copper, with every earlier stage's copper and the extracted board's as
`existing`.

It runs under a Python with numpy (the engine's search); pcbnew work runs in KiCad's own
Python (board_io.py, in a subprocess; $WL_KICAD_PYTHON overrides its path). The build
directory build/route/ is git-ignored.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from hardware.gen.route.rules import Rules  # noqa: E402
from hardware.gen.route.stage import (RouteResult, norm_track, norm_via,  # noqa: E402
                                      norm_zone, prune_dangling)

BREAKOUT = ROOT / "hardware" / "breakout"
BOARD = BREAKOUT / "breakout.kicad_pcb"
ROUTES = BREAKOUT / "routes"
COMPLETE_NETS = ROUTES / "complete.nets"
TOUCHED_NETS = ROUTES / "touched.nets"
DUE = ROUTES / "due.txt"
RETIRED = ROUTES / "routed.nets"          # R1b's list; removed by the next build
STAMP = ROUTES / "built.json"
GENERATOR = ROOT / "hardware" / "gen" / "gen_breakout_pcb.py"
STAGES = ROOT / "hardware" / "gen" / "route" / "stages"
BUILD = ROOT / "build" / "route"
PLACED = BUILD / "placed"
KICAD_PY = Path(os.environ.get(
    "WL_KICAD_PYTHON",
    "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/"
    "bin/python3"))
STAGE_FILE = re.compile(r"stage-(\d\d)\.json")


class Refused(Exception):
    """The driver will not build: the message says why and what to do."""


def say(*a):
    print(*a, flush=True)


# ---- the pieces -----------------------------------------------------------------------------
def kicad(*args: str) -> str:
    """board_io's command line in KiCad's Python; its stdout."""
    p = subprocess.run([str(KICAD_PY), "-m", "hardware.gen.route.board_io", *args],
                       cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "PYTHONPATH": str(ROOT)})
    if p.returncode == 3:           # board_io's BoardError: a board the engine cannot model
        msg = [l for l in p.stderr.splitlines() if l.startswith("BoardError: ")]
        raise Refused((msg[-1][len("BoardError: "):] if msg else p.stderr[-2000:]))
    if p.returncode != 0:
        err = "\n".join(l for l in p.stderr.splitlines()
                        if "Debug" not in l and "assert" not in l)
        raise SystemExit(f"board_io {args[0]} failed:\n{err[-4000:]}")
    return p.stdout


def place() -> tuple[str, str]:
    """Run the generator into build/route/placed. Returns (placement_sha256, rules_sha256)."""
    PLACED.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([sys.executable, str(GENERATOR), "--out", str(PLACED)],
                       cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0:
        raise Refused(f"the generator failed:\n{p.stdout[-4000:]}{p.stderr[-4000:]}")
    placed = PLACED / BOARD.name
    return (hashlib.sha256(placed.read_bytes()).hexdigest(), Rules.load(PLACED).sha256)


def route_files() -> dict[int, Path]:
    """The committed route files, by stage."""
    out = {}
    for f in sorted(ROUTES.glob("stage-*.json")) if ROUTES.exists() else []:
        m = STAGE_FILE.fullmatch(f.name)
        if not m:
            raise Refused(f"{f.relative_to(ROOT)}: not named stage-NN.json")
        n = int(m.group(1))
        d = json.loads(f.read_text())
        if d.get("stage") != n:
            raise Refused(f"{f.relative_to(ROOT)} holds stage {d.get('stage')}, not {n}")
        out[n] = f
    return out


def module_of(n: int):
    """Stage n's module, or None if there is none (a route file of a stage no module plans,
    such as a test's). A module that is there but does not import, or does not meet the stage
    interface, is refused: it would switch off the checks of its route file's `fixed` and
    contract, and stage modules import each other, so one broken module can switch them off
    for several stages (final review, Minor 4)."""
    found = sorted(STAGES.glob(f"s{n:02d}_*.py")) if STAGES.exists() else []
    if not found:
        return None
    try:
        return stage_module(n)
    except Refused:
        raise
    except Exception as e:                                   # noqa: BLE001
        raise Refused(f"stage {n}'s module {found[0].name} does not import ({type(e).__name__}: "
                      f"{e}); its route file's `fixed` and contract cannot be checked against "
                      f"it. Fix the module, then build.") from e


def module_fixed(n: int):
    """Stage n's module's fixed(), as a route file holds it, or None if there is no module."""
    mod = module_of(n)
    if mod is None:
        return None
    return RouteResult(fixed=_norm_fixed(mod.fixed())).as_dict()["fixed"]


def declared_complete(mod, touched) -> list | None:
    """A stage module's COMPLETE, resolved: a list, or complete(nets) called with the nets
    the stage touched; None when the module declares none (the default applies)."""
    c = getattr(mod, "COMPLETE", None)
    if c is None:
        return None
    return sorted(set(c(sorted(touched)) if callable(c) else c))


def bad_due(due) -> list[str]:
    """DUE entries that are neither a judge check ID nor a check/clause key, from the
    judge's own CLASSES (judge_layout imports without pcbnew; fix round 2)."""
    sys.path.insert(0, str(ROOT / "hardware" / "gen"))
    import judge_layout as jl
    keys = set(jl.CLASSES) | {k for rid in jl.CLASSES for k in jl.clause_keys(rid)}
    return sorted(d for d in set(due) if d not in keys)


def module_contract(n: int, r: RouteResult):
    """(due, complete) as stage n's module gives them for its route file `r`, or None if
    there is no module."""
    mod = module_of(n)
    if mod is None:
        return None
    c = declared_complete(mod, r.nets)
    return (sorted(set(getattr(mod, "DUE", []))),
            sorted(r.track_nets()) if c is None else c)


def _norm_fixed(fixed) -> list:
    return [{"track": norm_track(f["track"])} if "track" in f else {"via": norm_via(f["via"])}
            for f in fixed]


def check_fresh(files: dict[int, Path], placement: str, rules: str,
                check_fixed: bool = True) -> list[RouteResult]:
    """Refuse a route file recorded against another placement or other rules, or whose
    `fixed` is not its stage module's fixed()."""
    out = []
    for n in sorted(files):
        f = files[n]
        r = RouteResult.from_json(f.read_text())
        rel = f.relative_to(ROOT)
        if r.placement_sha256 != placement:
            raise Refused(
                f"stale placement: {rel} was routed on placement {r.placement_sha256[:12]}, "
                f"and the generator now places {placement[:12]}. Its copper would land on "
                f"moved pads. Re-route it: route_breakout.py route {n}")
        if r.rules_sha256 != rules:
            raise Refused(
                f"stale rules: {rel} was routed under rules {r.rules_sha256[:12]}, and "
                f"breakout.kicad_dru / net_settings are now {rules[:12]}. Re-route it: "
                f"route_breakout.py route {n}")
        want = module_fixed(n) if check_fixed else None
        if want is not None and r.as_dict()["fixed"] != want:
            raise Refused(
                f"{rel}'s `fixed` is not what stage {n}'s module's fixed() gives. Route "
                f"files are generated and never edited by hand: put the fix in the "
                f"module's fixed(), then route_breakout.py route {n}")
        contract = module_contract(n, r) if check_fixed else None
        if contract is not None:
            due, complete = contract
            got = (sorted(set(r.due)), r.complete_nets())
            if got != (due, complete):
                what = [k for k, a, b in (("DUE", got[0], due), ("COMPLETE", got[1], complete))
                        if a != b]
                raise Refused(
                    f"{rel}'s {' and '.join(what)} is not what stage {n}'s module now "
                    f"declares (route file: due {got[0]}, complete {got[1]}; module: due "
                    f"{due}, complete {complete}). The route file records the stage's "
                    f"contract; route it again: route_breakout.py route {n}")
        out.append(r)
    return out


def _copper_key(cu: dict) -> dict:
    """A copper set as sorted, comparable lists: tracks split into segments."""
    segs = []
    for t in cu["tracks"]:
        t = norm_track(t)
        for a, b in zip(t["pts"], t["pts"][1:]):
            segs.append(json.dumps([t["net"], t["layer"], t["width"], a, b]))
    vias = [json.dumps(norm_via(v), sort_keys=True) for v in cu["vias"]]
    zones = []
    for z in cu["zones"]:
        z = norm_zone(z)
        zones.append(json.dumps([z["net"], z["layer"], z["name"], z["outline"], z["priority"],
                                 z["connect"], z["min_width"]]
                                + ([z["holes"]] if z.get("holes") else [])))
    return {"tracks": sorted(segs), "vias": sorted(vias), "zones": sorted(zones)}


def _unnetted(cu: dict) -> dict:
    """{geometry: net} over a copper set's segments and vias, from _copper_key's entries with
    the net taken out: ("track", layer, width, a, b) or ("via", at, size, drill)."""
    k, out = _copper_key({"tracks": cu["tracks"], "vias": cu["vias"], "zones": []}), {}
    for e in k["tracks"]:
        net, *geo = json.loads(e)
        out[json.dumps(["track", *geo])] = net
    for e in k["vias"]:
        v = json.loads(e)
        out[json.dumps(["via", v["at"], v["size"], v["drill"]])] = v["net"]
    return out


def net_changes(files: list[Path], saved: dict) -> list[str]:
    """Every segment and via of the route files whose net on the saved board is not the one
    the route file gives it, or that is not on the saved board at all, named with its file.
    pcbnew.SaveBoard runs BuildConnectivity, which gives copper that reaches its own net
    only through a zone, or not at all, the net of the pads in its cluster (fix round 1 of
    task 11, the review of 5e2166c..fe581a0); a renamed item is mislabelled to the DRC, or
    missed by it."""
    have = _unnetted(saved)
    out = []
    for f in files:
        for geo, net in _unnetted(_copper_of(RouteResult.from_json(Path(f).read_text()))).items():
            got = have.get(geo)
            if got != net:
                kind, *rest = json.loads(geo)
                where = (f"{rest[0]} {rest[2]} to {rest[3]}" if kind == "track"
                         else f"at {rest[0]}")
                out.append(f"{Path(f).name}: {net} {kind} {where} "
                           + (f"came out as {got}" if got is not None else "is not on the board"))
    return out


def _copper_of(r: RouteResult) -> dict:
    return {"tracks": r.tracks + [f["track"] for f in r.fixed if "track" in f],
            "vias": r.vias + [f["via"] for f in r.fixed if "via" in f], "zones": r.zones}


# ---- the stamp: what the driver last wrote ----------------------------------------------------
_COPPER = re.compile(r'\(layers? [^()]*"(F|B|In\d+)\.Cu"')
REPLAYABLE = {"segment": "tracks", "via": "vias", "zone": "zones"}


def _top_blocks(text: str) -> list[str]:
    """The top-level children of a (kicad_pcb ...) file, quote-aware."""
    out, depth, start, i, inq, n = [], 0, 0, 0, False, len(text)
    while i < n:
        c = text[i]
        if inq:
            if c == "\\":
                i += 1
            elif c == '"':
                inq = False
        elif c == '"':
            inq = True
        elif c == "(":
            depth += 1
            if depth == 2:
                start = i
        elif c == ")":
            if depth == 2:
                out.append(text[start:i + 1])
            depth -= 1
        i += 1
    return out


def _strip_fills(block: str) -> str:
    """A zone without its (filled_polygon ...) children: a refill is no hand edit."""
    out, k = [], 0
    while True:
        j = block.find("(filled_polygon", k)
        if j < 0:
            out.append(block[k:])
            return "".join(out)
        out.append(block[k:j])
        depth, m = 0, j
        while True:
            if block[m] == "(":
                depth += 1
            elif block[m] == ")":
                depth -= 1
                if depth == 0:
                    break
            m += 1
        k = m + 1


def board_digests(text: str) -> tuple[dict, dict, list[str]]:
    """Digests of a board file's top-level blocks by kind: tracks (segments and arcs), vias,
    zones (fills aside), copper drawings (any other item on a copper layer: shapes, text,
    dimensions), footprints, other. Returns (digests, counts, the copper items the driver
    cannot replay, as kind and layer)."""
    groups = {k: [] for k in ("tracks", "vias", "zones", "copper drawings", "footprints",
                              "other")}
    odd = []
    for b in _top_blocks(text):
        kind = re.match(r"\(([A-Za-z_]+)", b).group(1)
        if kind == "footprint":
            groups["footprints"].append(b)
        elif kind in REPLAYABLE:
            groups[REPLAYABLE[kind]].append(_strip_fills(b) if kind == "zone" else b)
        elif kind == "arc":
            groups["tracks"].append(b)
            odd.append("an arc track")
        elif _COPPER.search(b) and kind not in ("version", "generator", "generator_version",
                                                 "general", "paper", "layers", "setup",
                                                 "net", "embedded_fonts"):
            groups["copper drawings"].append(b)
            layer = _COPPER.search(b).group(0).split('"')[1]
            odd.append(f"a {kind} on {layer}")
        else:
            groups["other"].append(b)
    dig = {k: hashlib.sha256("\0".join(sorted(v)).encode()).hexdigest()
           for k, v in groups.items()}
    return dig, {k: len(v) for k, v in groups.items()}, odd


def write_stamp(board: Path, files: dict[int, Path], through: int) -> None:
    """The stamp of the board just built from `files`. A route file the build did not use
    (after stage `through`, as `build --through N` leaves them) keeps its digest from the
    previous stamp, which check_route_files() held it to before this build: so a hand edit to
    it is still refused by the next build, not stamped by it."""
    dig, counts, _ = board_digests(board.read_text())
    old = json.loads(STAMP.read_text()).get("route_files", {}) if STAMP.exists() else {}
    used = {files[n].name: _sha(files[n]) for n in sorted(files)}
    kept = {name: d for name, d in old.items()
            if name not in used and (ROUTES / name).exists()}
    STAMP.write_text(json.dumps({
        "schema": "wl-sync-route-built", "version": 1, "board": board.name,
        "through": through, "route_files": kept | used,
        "digests": dig, "counts": counts}, indent=1, sort_keys=True) + "\n")


def _sha(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest()


def check_route_files(files: dict[int, Path], skip=()) -> None:
    """Refuse a route file that is not the one the board was last built from (built.json's
    digest of the file of that name): route files are generated, and `route N` builds at
    once, so a route file that differs from its stamped digest was edited by hand (its tracks
    or vias, which nothing else holds to the module). Stages in `skip` (the one `route N` is
    replacing) and files the stamp does not list are not compared (write_stamp() keeps the
    digests of files a `build --through N` did not use)."""
    if not STAMP.exists():
        return
    stamped = json.loads(STAMP.read_text()).get("route_files", {})
    for n in sorted(files):
        f = files[n]
        if n in skip or f.name not in stamped or _sha(f) == stamped[f.name]:
            continue
        raise Refused(
            f"hand-edited route file: {f.relative_to(ROOT)} is not the file the board was last "
            f"built from ({STAMP.relative_to(ROOT)} holds its sha256 {stamped[f.name][:12]}, "
            f"the file is now {_sha(f)[:12]}). Route files are generated and never edited by "
            f"hand: put the fix in stage {n}'s module, then route_breakout.py route {n}; or "
            f"restore the file with git.")


def check_committed(files: dict[int, Path], skip=()) -> None:
    """Refuse a route file edited since the last build (check_route_files; stages in `skip`
    aside) and a committed board that is not what the driver last wrote (built.json); with
    no stamp, one whose copper no prefix of the route files holds."""
    check_route_files(files, skip)
    if not BOARD.exists():
        return
    dig, counts, odd = board_digests(BOARD.read_text())
    if STAMP.exists():
        stamp = json.loads(STAMP.read_text())
        changed = [k for k in dig if stamp["digests"].get(k) != dig[k]]
        if not changed:
            say(f"committed board: as the driver last wrote it (through stage "
                f"{stamp['through']}); no hand edits")
            return
        delta = ", ".join(f"{k} ({stamp['counts'].get(k)} -> {counts[k]})" for k in changed)
        why = (f" It holds copper the driver cannot replay: {', '.join(sorted(set(odd)))}."
               if odd else "")
        raise Refused(
            f"hand edits: {BOARD.relative_to(ROOT)} is not what the driver last wrote "
            f"({STAMP.relative_to(ROOT)}); these differ: {delta}.{why} A rebuild would "
            f"discard them. Put a copper fix in its stage module's fixed() and route that "
            f"stage; move a part in the generator's ANCHORS; or restore the board with git. "
            f"Then rebuild.")
    if odd:
        raise Refused(f"{BOARD.relative_to(ROOT)} holds copper the driver cannot replay: "
                      f"{', '.join(sorted(set(odd)))}")
    got = BUILD / "committed-copper.json"
    kicad("copper", str(BOARD), str(got))
    have = _copper_key(json.loads(got.read_text()))
    acc = {"tracks": [], "vias": [], "zones": []}
    cands = [(0, _copper_key(acc))]
    for n in sorted(files):
        cu = _copper_of(RouteResult.from_json(files[n].read_text()))
        for k in acc:
            acc[k] = acc[k] + cu[k]
        cands.append((n, _copper_key(acc)))
    for n, want in cands:
        if want == have:
            say(f"committed board: no stamp; its copper is the route files' through stage {n}")
            return
    n, want = min(cands, key=lambda c: sum(len(set(c[1][k]) ^ set(have[k])) for k in have))
    extra = {k: len(set(have[k]) - set(want[k])) for k in have}
    missing = {k: len(set(want[k]) - set(have[k])) for k in have}
    raise Refused(
        f"unreplayed copper: {BOARD.relative_to(ROOT)} has no stamp ({STAMP.name}), and its "
        f"copper is not the route files' through any stage (nearest: through {n}; on the "
        f"board only {extra}; in the route files only {missing}). Restore the board with "
        f"git, or rebuild from a clean board.")


def contract_of(results: list[RouteResult]) -> dict[str, list[str]]:
    """The stage contract of the stages replayed: complete, touched and due, each the union
    over the stages."""
    return {"complete": sorted({n for r in results for n in r.complete_nets()}),
            "touched": sorted({n for r in results for n in r.copper_nets()}),
            "due": sorted({d for r in results for d in r.due})}


def _lines(xs) -> str:
    return "".join(x + "\n" for x in xs)


def write_outputs(built: Path, contract: dict, files: dict[int, Path], through: int) -> None:
    ROUTES.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(built, BOARD)
    COMPLETE_NETS.write_text(_lines(contract["complete"]))
    TOUCHED_NETS.write_text(_lines(contract["touched"]))
    DUE.write_text(_lines(contract["due"]))
    if RETIRED.exists():
        RETIRED.unlink()
        say(f"removed {RETIRED.relative_to(ROOT)} (retired: see complete.nets)")
    write_stamp(BOARD, files, through)
    for name in ("breakout.kicad_pro", "breakout.kicad_dru"):
        src, dst = PLACED / name, BREAKOUT / name
        if not dst.exists() or src.read_bytes() != dst.read_bytes():
            shutil.copyfile(src, dst)
            say(f"wrote {dst.relative_to(ROOT)} (the generator's changed)")


def replay(files: dict[int, Path], placement: str, rules: str, through: int | None,
           promote: dict[Path, Path] | None = None, keep: dict | None = None) -> int:
    """Replay the route files through `through` onto the placed board and write the
    outputs, after the refusals. `promote` (new route files' build paths, each with its place
    in routes/) is moved into routes/ only once the apply has succeeded, and only if the built
    board's digests are those of `keep` (relock), if given."""
    promote = promote or {}
    use = {n: f for n, f in files.items() if through is None or n <= through}
    results = check_fresh(use, placement, rules)
    # the stage `route N` has just searched is new, not edited
    check_committed(files, skip={n for n, f in files.items() if f in promote})
    contract = contract_of(results)
    nets_file = BUILD / "complete.nets"
    nets_file.write_text(_lines(contract["complete"]))
    built = BUILD / "out" / BOARD.name
    t = time.time()
    got = json.loads(kicad("apply", str(PLACED / BOARD.name), str(built), str(nets_file),
                           *[str(use[n]) for n in sorted(use)]).strip().splitlines()[-1])
    # the saved board's nets, read back: an item pcbnew renamed on save is refused
    saved = BUILD / "built-copper.json"
    kicad("copper", str(built), str(saved))
    bad = net_changes([use[n] for n in sorted(use)], json.loads(saved.read_text()))
    if bad:
        raise Refused(f"the built board does not carry the route files' nets: {len(bad)} "
                      f"item(s) renamed by pcbnew on save, which joins copper that reaches "
                      f"its own net only through a zone, or not at all, to the pads of its "
                      f"cluster: {'; '.join(bad[:12])}"
                      + (f"; and {len(bad) - 12} more" if len(bad) > 12 else ""))
    if keep is not None:
        dig, _, _ = board_digests(built.read_text())
        moved = sorted(k for k in keep if dig[k] != keep[k])
        if moved:
            raise Refused(f"relock: the built board's {', '.join(moved)} are not the committed "
                          f"board's. Nothing written")
    for new, dst in promote.items():
        os.replace(new, dst)
        say(f"wrote {dst.relative_to(ROOT)}")
    use = {n: promote.get(f, f) for n, f in use.items()}
    write_outputs(built, contract, use, max(use, default=0))
    stages = ", ".join(use[n].name for n in sorted(use)) or "none"
    say(f"replayed {len(use)} route file(s) ({stages}) in {time.time() - t:.0f} s; "
        f"wrote {BOARD.relative_to(ROOT)}, {COMPLETE_NETS.name} "
        f"({len(contract['complete'])} nets), {TOUCHED_NETS.name} "
        f"({len(contract['touched'])} nets) and {DUE.name} ({len(contract['due'])} entries)")
    say(f"connectivity: complete nets {got['routed']} unconnected over {got['nets']} nets; "
        f"whole board {got['board']} unconnected")
    return 0


# ---- build ----------------------------------------------------------------------------------
def build(through: int | None) -> int:
    placement, rules = place()
    say(f"placed: {PLACED.relative_to(ROOT)}/{BOARD.name} sha256 {placement[:12]}; "
        f"rules {rules[:12]}")
    return replay(route_files(), placement, rules, through)


# ---- route ----------------------------------------------------------------------------------
def stage_module(n: int):
    found = sorted(STAGES.glob(f"s{n:02d}_*.py")) if STAGES.exists() else []
    if len(found) != 1:
        raise Refused(f"stage {n}: expected one module {STAGES.relative_to(ROOT)}/"
                      f"s{n:02d}_<name>.py, found {[f.name for f in found]}")
    spec = importlib.util.spec_from_file_location(f"wl_route_stage_{n:02d}", found[0])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if getattr(mod, "STAGE", None) != n:
        raise Refused(f"{found[0].name}: STAGE is {getattr(mod, 'STAGE', None)}, not {n}")
    for name in ("NAME", "nets", "zones", "layers", "order", "fixed"):
        if not hasattr(mod, name):
            raise Refused(f"{found[0].name}: no {name} (the stage interface)")
    return mod


def route_net(grid, result: RouteResult, net: str, layers: tuple, earlier=frozenset(),
              **kw) -> list[str]:
    """Join `net`'s pads on `layers`: the nearest unjoined pad each time, from the pads and
    copper joined so far. A net with fixed copper of this stage starts from that copper
    (every pad is then a goal); otherwise from its first pad by name. Returns the pads it
    failed to reach. Refuses a net in `earlier` (copper from an earlier stage), which this
    simple loop cannot tell joined from not."""
    from hardware.gen.route.search import Copper, route_connection
    if net in earlier:
        raise Refused(f"net {net} has copper from an earlier stage; the default loop joins "
                      f"only nets new to this stage (define route(ctx) in the stage module)")
    pads = sorted((p for p in grid.pads if p.net == net),
                  key=lambda p: (p.ref, len(p.num), p.num))

    def laid():
        return [i for i in grid.copper_objs(net) if grid.objs[i].kind != "pad"]
    anchors = []                    # where this stage's fixed copper of the net lies
    for f in result.fixed:
        if "track" in f and f["track"]["net"] == net:
            anchors += [tuple(q) for q in f["track"]["pts"]]
        if "via" in f and f["via"]["net"] == net:
            anchors.append(tuple(f["via"]["at"]))
    if len(pads) < 2 and not anchors:
        return []
    if anchors:
        joined, left = [], list(pads)
    else:
        joined, left = [pads[0]], pads[1:]
    failed = []
    while left:
        left.sort(key=lambda p: (min(math.dist(p.at, q) for q in
                                     [j.at for j in joined] + anchors), p.ref,
                                 len(p.num), p.num))
        goal = left.pop(0)
        sources = list(joined) + ([Copper(net, layers=tuple(layers))]
                                  if laid() else [])
        path = route_connection(grid, net, sources, [goal], tuple(layers), **kw)
        if path is None:
            failed.append(goal.key)
            continue
        result.add_path(path)
        grid.add_copper(result, origin=f"stage-{result.stage:02d}")
        joined.append(goal)
    return failed


def search(n: int, mod, placement: str, rules: Rules, earlier: list[RouteResult]):
    from hardware.gen.route.grid import Grid
    obs_path = BUILD / "obstacles.json"
    kicad("extract", str(PLACED / BOARD.name), str(obs_path))
    obs = json.loads(obs_path.read_text())
    if obs["placement_sha256"] != placement:
        raise Refused("the extracted board is not the placed board")
    outer = obs["outline"]["outer"]
    window = (min(q[0] for q in outer), min(q[1] for q in outer),
              max(q[0] for q in outer), max(q[1] for q in outer))
    grid = Grid(window, rules=rules)
    # origins name who laid each piece of hard copper, for Grid.blockers (task N3): the
    # board's own copper, then each stage's; they decide nothing else
    grid.add_obstacles(obs, origin="board")
    earlier_nets = set()
    for r in earlier:
        grid.add_copper(r, origin=f"stage-{r.stage:02d}")
        cu = _copper_of(r)
        earlier_nets |= {c["net"] for c in cu["tracks"] + cu["vias"]}
    res = RouteResult(stage=n, name=mod.NAME, placement_sha256=placement,
                      rules_sha256=rules.sha256)
    res.fixed = _norm_fixed(mod.fixed())
    for f in res.fixed:
        res._net((f.get("track") or f.get("via"))["net"])
    grid.add_copper(res, origin=f"stage-{n:02d}")
    for z in mod.zones():
        res.add_zone(**z)
    board_nets = sorted({p.net for p in grid.pads if p.net})
    nets = list(mod.nets(board_nets))
    for net in nets:
        res._net(net)
    failed = {}
    t = time.time()
    if hasattr(mod, "route"):
        ctx = SimpleNamespace(grid=grid, result=res, nets=nets, obstacles=obs, rules=rules,
                              route_net=route_net, failed=failed, earlier_nets=earlier_nets,
                              earlier=list(earlier), placed=PLACED / BOARD.name)
        mod.route(ctx)
    else:
        for net in mod.order(nets):
            bad = route_net(grid, res, net, tuple(mod.layers(net)), earlier_nets)
            if bad:
                failed[net] = bad
    say(f"stage {n} {mod.NAME}: {len(nets)} nets searched in {time.time() - t:.0f} s")
    pruned, gone = prune_dangling(res, grid.pads, existing=list(earlier) + [obs])
    say(f"pruned: {gone}")
    # the stage contract (task R2, fix round 1), recorded in the route file
    c = declared_complete(mod, pruned.nets)
    unknown = sorted(set(c or []) - set(board_nets))
    if unknown:
        raise Refused(f"stage {n}: COMPLETE names {unknown}, which are not nets of the board")
    pruned.complete = c
    pruned.due = sorted(set(getattr(mod, "DUE", [])))
    return pruned, failed


def route(n: int) -> int:
    mod = stage_module(n)
    wrong = bad_due(getattr(mod, "DUE", []))
    if wrong:                            # before the search, not after it (fix round 2)
        raise Refused(f"stage {n}: DUE names {wrong}, which are neither a check ID nor a "
                      f"check/clause key of judge_layout.py (it prints each clause's key)")
    placement, rules_sha = place()
    files = route_files()
    later = sorted(k for k in files if k > n)
    if later:
        raise Refused(f"stage files after {n} exist ({[files[k].name for k in later]}): they "
                      f"were routed on the old stage {n}'s copper. Delete them, route {n}, "
                      f"then re-route them after it.")
    earlier = check_fresh({k: f for k, f in files.items() if k < n}, placement, rules_sha)
    check_committed(files, skip={n})          # stage n's file is about to be replaced
    rules = Rules.load(PLACED)
    result, failed = search(n, mod, placement, rules, earlier)
    if failed:
        part = BUILD / f"stage-{n:02d}.partial.json"
        part.write_text(result.to_json())
        raise Refused(f"stage {n}: {sum(map(len, failed.values()))} connection(s) not "
                      f"routed, in {len(failed)} net(s): "
                      + "; ".join(f"{k}: {', '.join(v)}" for k, v in sorted(failed.items()))
                      + f". Nothing written; the partial result is {part.relative_to(ROOT)}")
    ROUTES.mkdir(parents=True, exist_ok=True)
    new = BUILD / f"stage-{n:02d}.json"
    new.write_text(result.to_json())
    say(f"routed stage {n}: {len(result.tracks)} tracks, {len(result.vias)} vias, "
        f"{len(result.zones)} zones, {len(result.fixed)} fixed")
    files = dict(files)
    files[n] = new
    return replay(files, placement, rules_sha, n, promote={new: ROUTES / new.name})


# ---- relock ---------------------------------------------------------------------------------
_VALUE = re.compile(r'(\(property "Value" )"(?:[^"\\]|\\.)*"')


def only_values_differ(old: str, new: str) -> bool:
    """Whether two board files are the same but for the text of Value properties."""
    return _VALUE.sub(r"\1", old) == _VALUE.sub(r"\1", new)


_NET = re.compile(r'\(net (?:\d+ )?("(?:[^"\\]|\\.)*")\)')
_PATH = re.compile(r'\(path "[^"]*"\)')
_REF = re.compile(r'\(property "Reference" "((?:[^"\\]|\\.)*)"')


def _pad_nets(block: str) -> list[tuple[str, str]]:
    """(pad number, net) of each pad of a footprint block, in file order."""
    out = []
    for part in re.split(r'\n\s*(?=\(pad ")', block)[1:]:
        net = _NET.search(part)
        out.append((re.match(r'\(pad "([^"]*)"', part).group(1), json.loads(net.group(1)) if net else ""))
    return out


def only_parts_added(old: str, new: str, routed: set) -> tuple[list[str], list[tuple], list[str]]:
    """Two placed boards compared for `relock --added`: ([a new footprint's reference], [(an old
    part, its pad, the old net, the new one)], [what else differs]). `routed` is the nets that
    have copper in the route files: a pad may neither leave nor join one."""
    def split(text):
        nets, rest = [], []
        for b in _top_blocks(text):
            n = _NET.fullmatch(b)
            nets.append(n.group(1)) if n else rest.append(b)
        return nets, rest

    def bare(b):
        return _PATH.sub("(path)", _NET.sub("(net)", _VALUE.sub(r"\1", b)))

    def ref(b):
        m = _REF.search(b) if b.startswith("(footprint") else None
        return m.group(1) if m else ""
    (nets0, was), (nets1, now) = split(old), split(new)
    have = {ref(b) for b in was} - {""}
    added = [ref(b) for b in now if ref(b) and ref(b) not in have]
    kept = [b for b in now if ref(b) not in added]
    bad, changed = [], []
    gone = sorted(set(nets0) - set(nets1))
    if gone:
        bad.append(f"nets gone: {', '.join(gone)}")
    for b in now:
        if ref(b) in added and re.search(r'\(pad "[^"]*" (?!smd)', b):
            bad.append(f"{ref(b)} has a pad that is not surface-mounted")
    if len(was) != len(kept):
        bad.append(f"{len(was)} old blocks, {len(kept)} now")
    for a, b in zip(was, kept):
        if bare(a) != bare(b):
            bad.append(f"{ref(a) or a.split(chr(10))[0][:60]} is not as it was")
            continue
        for (num, n0), (_num, n1) in zip(_pad_nets(a), _pad_nets(b)):
            if n0 != n1:
                changed.append((ref(a), num, n0, n1))
                on = sorted({n0, n1} & routed)
                if on:
                    bad.append(f"{ref(a)}.{num} goes from {n0} to {n1}, and {', '.join(on)} has copper")
    return added, changed, bad


def _seg_gap(a, b, c, d) -> float:
    """The distance between segments ab and cd; 0 where they cross."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def to(p, q, r):
        ll = (r[0] - q[0]) ** 2 + (r[1] - q[1]) ** 2
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - q[0]) * (r[0] - q[0]) + (p[1] - q[1]) * (r[1] - q[1])) / ll))
        return math.dist(p, (q[0] + t * (r[0] - q[0]), q[1] + t * (r[1] - q[1])))
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0.0
    return min(to(a, c, d), to(b, c, d), to(c, a, b), to(d, a, b))


def _poly_gap(poly, a, b) -> float:
    """The distance from segment ab to a filled polygon."""
    inside, j = False, len(poly) - 1
    for i, (x, y) in enumerate(poly):
        px, py = poly[j]
        if (y > a[1]) != (py > a[1]) and a[0] < (px - x) * (a[1] - y) / (py - y) + x:
            inside = not inside
        j = i
    return 0.0 if inside else min(_seg_gap(a, b, poly[i - 1], poly[i]) for i in range(len(poly)))


def crowded_pads(pads: list[dict], results: list[RouteResult], rules: Rules) -> tuple[list[str], tuple]:
    """([what stands too near], (mm over what is asked, pad, copper) of the nearest) for `pads`
    (board_io's obstacles) against every track and via of the route files. A pad's own net's
    copper is held off as another's is: a new pad joins it by a later stage's track, not by lying on it."""
    bad, best = [], (math.inf, "", "")
    for p in pads:
        item = rules.item(p["net"], "Pad", footprint=p["ref"], pad_number=p["num"], pad_type="SMD",
                          layers=frozenset(p["layers"]))
        web = rules.via_pad_web(True, p["ref"], p["num"], p["net"], p["layers"])
        for r in results:
            cu = _copper_of(r)
            segs = [(t["net"], t["layer"], t["width"] / 2, a, b, "Track") for t in cu["tracks"]
                    if t["layer"] in p["layers"] for a, b in zip(t["pts"], t["pts"][1:])]
            segs += [(v["net"], la, v["size"] / 2, v["at"], v["at"], "Via") for v in cu["vias"] for la in p["layers"]]
            for net, layer, half, a, b, kind in segs:
                need = max(rules.clearance(p["net"], net, layer, item, rules.item(net, kind)),
                           rules.netclasses[rules.netclass(net)]["clearance"], web if kind == "Via" else 0.0)
                gap = _poly_gap(p["polygon"], a, b) - half
                what = f"stage {r.stage}'s {net} {kind.lower()} at ({a[0]:g}, {a[1]:g})"
                best = min(best, (gap - need, f"{p['ref']}.{p['num']}", what))
                if gap < need - 1e-6:
                    bad.append(f"{p['ref']}.{p['num']} is {gap:.3f} mm from {what}, under {need:g} mm")
    return bad, best


def _check_added(was: str, results: list[RouteResult]) -> str:
    """Refuse a new placement that is not the old one with parts added (`relock --added`); what was found."""
    routed = {x["net"] for r in results for k in ("tracks", "vias", "zones") for x in _copper_of(r)[k]}
    added, changed, bad = only_parts_added(was, (PLACED / BOARD.name).read_text(), routed)
    if bad or not added:
        raise Refused("relock --added: " + ("; ".join(bad[:12]) if bad else "no part was added; relock without --added")
                      + ". Nothing written")
    obs = BUILD / "relock-obstacles.json"
    kicad("extract", str(PLACED / BOARD.name), str(obs))
    moved = {(r, n) for r, n, _a, _b in changed}
    pads = [p for p in json.loads(obs.read_text())["pads"] if p["ref"] in added or (p["ref"], p["num"]) in moved]
    bad, best = crowded_pads(pads, results, Rules.load(PLACED))
    if bad:
        raise Refused(f"relock --added: {len(bad)} place(s) where a new pad crowds copper: {'; '.join(bad[:12])}. "
                      f"Move the new part. Nothing written")
    return (f"{len(added)} part(s) added ({', '.join(added)}), "
            f"{len(changed)} old pad(s) on another net ({'; '.join(f'{r}.{n}: {a} -> {b}' for r, n, a, b in changed)}), "
            f"{len(pads)} pads clear of all copper, the nearest {best[1]} with {best[0]:.3f} mm over the rule, to {best[2]}")


def relock(old: Path, added: bool = False) -> int:
    files = route_files()
    if not files or not STAMP.exists():
        raise Refused("relock: no route files, or no stamp to hold the copper to")
    check_committed(files)
    was = old.read_bytes()
    sha = hashlib.sha256(was).hexdigest()
    texts = {n: f.read_text() for n, f in files.items()}
    other = [files[n].name for n, t in sorted(texts.items())
             if RouteResult.from_json(t).placement_sha256 != sha]
    if other:
        raise Refused(f"relock: {other} were not routed on {old} ({sha[:12]})")
    placement, rules = place()
    what = "part values only"
    if added:
        what = _check_added(was.decode(), [RouteResult.from_json(t) for _n, t in sorted(texts.items())])
    elif not only_values_differ(was.decode(), (PLACED / BOARD.name).read_text()):
        raise Refused(f"relock: the new placement ({placement[:12]}) differs from {old.name} "
                      f"({sha[:12]}) in more than part values. Re-route")
    stamp = json.loads(STAMP.read_text())
    promote, new_files = {}, {}
    (BUILD / "relock").mkdir(parents=True, exist_ok=True)
    for n, t in texts.items():
        new = BUILD / "relock" / files[n].name
        new.write_text(t.replace(f'"placement_sha256": "{sha}"',
                                 f'"placement_sha256": "{placement}"'))
        promote[new], new_files[n] = files[n], new
    say(f"relock: {sha[:12]} -> {placement[:12]}, {what}")
    return replay(new_files, placement, rules, None, promote=promote,
                  keep={k: v for k, v in stamp["digests"].items() if k != "footprints"})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="replay the route files onto a fresh placement")
    b.add_argument("--through", type=int, default=None, help="replay stages <= N only")
    r = sub.add_parser("route", help="search stage N, write its route file, then build")
    r.add_argument("stage", type=int)
    k = sub.add_parser("relock", help="after a value change: same copper, new placement hash")
    k.add_argument("old", type=Path, help="a copy of the placed board from before the change")
    k.add_argument("--added", action="store_true", help="parts were added too: hold their pads off all copper")
    a = ap.parse_args(argv)
    try:
        return (build(a.through) if a.cmd == "build" else relock(a.old, a.added) if a.cmd == "relock"
                else route(a.stage))
    except Refused as e:
        print(f"REFUSED: {e}", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
