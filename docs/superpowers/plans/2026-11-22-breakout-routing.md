# Breakout Board Routing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Route `hardware/breakout/breakout.kicad_pcb` completely, by script, in the order of
`routing-brief.md` §3, with every stage gated by the automatic judge.

**Architecture:** A grid maze router grown from the Opus NI-island trial router
(`git show trial-ni-opus:hardware/breakout/trial_route_ni.py`), with its rasterisation and
search moved to numpy. KiCad's Python (which has no numpy) only reads the placed board and
writes the routed one. Each stage of §3 is a module that produces a committed route file.
The routed board is a build product: `gen_breakout_pcb.py` places the board into a build
directory, and the driver replays every stage's route file onto it. A placement nudge
therefore costs a rebuild, not a re-route by hand. The judge gains a partial mode, so that
a board routed through stage N can be judged on the nets routed so far.

**Tech Stack:** KiCad 10.0.5 (`pcbnew` Python, `kicad-cli`); Python ≥ 3.11 with numpy for the
engine (`/opt/anaconda3/bin/python`, 3.13); pytest.

**Spec:** `hardware/breakout/routing-brief.md` (all of it) and the rules it cites in
`hardware/breakout/constraints.md`, which wins where the two differ. The parent plan is
`docs/superpowers/plans/2026-08-13-breakout-pcb.md` Task 14, which marked the routing
`[human-led]` because `kicad-cli` has no Specctra export. These decisions replace that
marking:
- the user's choice of scripted routing, after the NI trial (2026-11-21, "Routing trial
  (NI island)"; Opus routed the better board);
- "Our router, sped up" (2026-11-22);
- the judge's 27 readings, accepted as written (2026-11-22,
  `.superpowers/sdd/2026-11-07-one-clock/judge-readings-2026-11-22.md`).

**Runs after:** task J3 (pin-16 bypass loops; branch `pin16-escape`) is merged. Task J4,
which records the accepted readings in the judge, is folded into Task R2 here.

## Global Constraints

- Every rule is `constraints.md`'s, cited by ID. This plan changes no rule.
- **Widths** (minimums, `breakout.kicad_dru`):
  - `INLET` 1.0 mm;
  - `INLET_N12` 0.8;
  - `FAN` 0.8;
  - `NI_PWR` 0.6;
  - `ISO_PWR` 0.5;
  - `RAIL_BRANCH` 0.4;
  - `ANALOG` 0.25;
  - `USB` 0.2;
  - `Default` 0.2.
- **Partial-net widths that DRC can't see:** `+5V` from `D3` to its plane 1.0 mm (N-1);
  `-12V` from `D2` to its plane 0.8 mm (N-2).
- **Clearances and vias:** every class has 0.2 mm clearance and a 0.6 mm via on a 0.3 mm
  drill (N-11, N-14).
  - N-12: 0.6 mm on the outer layers between the ±15 V nets.
  - N-13: 0.6 mm on the outer layers from each of the 129 panel-connector nets to any
    other net (except between `U11`'s own pads).
  - S-5: 0.15 mm only inside `U55`, `U3` and `U4`.
  - N-16: no via in, or within 0.2 mm of, an SMD pad on any net. The exceptions are `U3`
    and `U4` pad 9.
- **Stack-up** (S-1, S-6, S-7): L1 signal, L2 (In1.Cu) the four grounds, L3 (In2.Cu) the
  rails, L4 signal.
  - Signal copper on In1.Cu is a cost, and the trial's better board had none.
  - Signal copper on In2.Cu is allowed only where a stage names it.
- **Prohibitions** (`routing-brief.md` §5, verbatim in substance):
  - no copper, via or pour in a slot, a slot keep-out or across a barrier line (B-5 to B-9);
  - `AGND`–`DGND` joined only at `NT1`; no flooding `FAN_RTN`, `CHASSIS_GND` or
    `ISO_5V_RTN` (G-1, G-3);
  - x = 170 crossed only by G-11 nets, once each (G-10);
  - no barcode-family net in, over or under `AGND` (K-2);
  - no pour on the §5 list of nets;
  - no via on `A_PD1_CLAMP`, `A_PD2_CLAMP` or `U63_VIN` (K-11, P-8);
  - no new DRC class: only the 24 `silk_edge_clearance` are accepted.
- **Must not:**
  - move a panel connector, a straddler (`U56`–`U62`, `U64`, `U65`, `U63`, `C162`,
    `U2`), a slot, `NT1` or `J1`;
  - change a net, a footprint's pads or the schematic.
- **Judge readings, accepted 2026-11-22:**
  - SHORT ≤ 1.5 × the octilinear MST;
  - matching within 1.0 mm (N-4, B-18, N-9, K-33, K-23);
  - G-10 corridor y 50 to 165, with no gap over 5 mm;
  - N-9 coupled for 80 % of its length within a 0.4 mm gap;
  - the rest as in `READINGS`.
- **Copper comes only from the route files.** Nobody edits copper in pcbnew. A hand fix is
  written into the stage module's `fixed()`, and the route file carries it (`route N`
  writes it there; route files are generated and never edited by hand, and `build`
  refuses one whose `fixed` differs from its module's).
- **Placement nudges** follow tasks J2 and J3:
  - move only a by-rule part (`placement.md` §7);
  - add it to `ANCHORS` in `gen_breakout_pcb.py`, with the task and the rule each new
    position meets;
  - placement check PASS, judge `FIXED` PASS against the previous main;
  - record it in `placement.md` §7.
- **Commits** end with the session's two attribution lines. Dates are the user's local
  date (`date`, America/Indianapolis). No push without the user.

## Review Focus

1. **Stale replay.** A route file recorded against an older placement is replayed after a
   nudge, and its copper lands on moved pads. The driver must refuse a route file whose
   `placement_sha256` differs from the build's (Task R1b test
   `test_replay_refuses_stale_placement`).
2. **Rules drift.** The engine's clearances come from `breakout.kicad_dru` and
   `breakout.kicad_pro`. If they are copied by hand, they drift when a rule changes (N-16
   was added yesterday). Task R1a's `test_rules_match_dru` parses both files, and the
   engine reads them at run time.
3. **Vacuous partial PASS.** On a partly routed board, a requirement check such as N-4's
   "both pins used" passes trivially when its nets carry no copper. The partial judge must
   say PENDING for it (Task R2 test `test_partial_requirement_pending`).
4. **Lost hand edits.** Someone fixes a track in pcbnew, and the next rebuild silently
   discards it. The driver must refuse to overwrite a committed board whose copper differs
   from the replay of its route files (Task R1b test `test_refuses_unreplayed_copper`).
5. **Non-deterministic builds.** Random uuids or zone-fill order make two rebuilds differ,
   so every rebuild shows a diff and reviews can't see what changed. Task R1b's
   `test_rebuild_is_byte_identical` builds twice and compares.

---

## File structure

```
hardware/gen/route/__init__.py
hardware/gen/route/rules.py       Rules.load(breakout_dir) -> Rules  (no pcbnew, no numpy)
hardware/gen/route/board_io.py    KiCad Python only: extract(), apply()
hardware/gen/route/grid.py        numpy: Grid, rasterisation, occupancy per clearance case
hardware/gen/route/search.py      numpy: route_connection()
hardware/gen/route/stage.py       Stage, RouteResult, the route-file schema
hardware/gen/route/stages/sNN_<name>.py   one per stage of routing-brief §3
hardware/gen/route_breakout.py    the driver (python with numpy; calls KiCad Python, kicad-cli)
hardware/breakout/routes/stage-NN.json    committed route files
hardware/breakout/routes/complete.nets    the stage contract (R2 fix round 1), each the union over
hardware/breakout/routes/touched.nets       the stages built: the nets completed, the nets with
hardware/breakout/routes/due.txt            copper, and the judge's checks/clauses that must PASS
tests/hardware/test_route_engine.py       numpy only; runs in CI
tests/hardware/test_route_ni_targets.py   numpy only; pins the tuned NI-island metrics (R1d)
tests/hardware/test_route_breakout.py     needs KiCad; skipped in CI
```

Route-file schema (`stage.py`, written by the driver, sorted, 4 decimal places):

```json
{"stage": 3, "name": "star-inlet", "placement_sha256": "...", "rules_sha256": "...",
 "nets": ["P12_RAW", "..."],
 "tracks": [{"net": "P12_RAW", "layer": "F.Cu", "width": 1.0, "pts": [[170.0, 81.5], [172.0, 81.5]]}],
 "vias":   [{"net": "P12_RAW", "at": [172.0, 81.5], "size": 0.6, "drill": 0.3}],
 "zones":  [{"net": "DGND", "layer": "In1.Cu", "outline": [[x, y], "..."], "priority": 0,
             "connect": "thermal", "min_width": 0.25, "name": "DGND_L2"}],
 "fixed":  []}
```

`fixed` holds hand-specified tracks and vias, in the same shapes, which the stage replays
verbatim before it searches.

---

### Task R0: the board's mounting holes

The user's decision, 2026-11-22: "Use these 8"; then (5, 20), which lies under the CM5 IO Board (x 0 to 160,
y 0 to 90), moved to (165.5, 12) ("Move to (165.5, 12)"). The positions are proposals
measured on the placed board. At each, a 3.6 mm radius clears every courtyard by at least 0.3 mm, and none
is in the NI or Intan island.

**Files:**
- Modify: `hardware/gen/gen_breakout_pcb.py` (beside `CM5_HOLES`),
  `hardware/gen/check_breakout_placement.py`, `tests/hardware/test_breakout_placement.py`,
  `hardware/breakout/{breakout.kicad_pcb,breakout.kicad_pro,breakout.kicad_dru,drc.rpt}`,
  `constraints.md` (M-16's row: the positions and the user's decision),
  `floorplan.md` (the "Corner radius, mounting holes" row), `placement.md` §7,
  `routing-brief.md` §6

**Interfaces:**
- Produces: footprints `H3` to `H10`, unplated 3.2 mm holes with no net, at (165.5, 12),
  (212.5, 16.5), (425, 41.5), (83, 125.5), (287, 120), (100, 220.5), (300, 223.5) and
  (425, 225) mm. Each has a circular keep-out rule area `mh_H<n>` of radius 3.6 mm on all
  four copper layers, with no tracks, vias or pours; the radius is [engineering judgment],
  an M3 washer of 7 mm plus margin. R1b's `extract()` reads them like any other rule
  area.

- [ ] **Step 1: Write the failing test** `test_mounting_holes` in
  `tests/hardware/test_breakout_placement.py`. It asserts:
  - the eight footprints are at those positions (±0.01 mm), with no net and an unplated
    3.2 mm drill;
  - each has its keep-out;
  - no courtyard comes within 3.6 mm of a hole centre;
  - no hole lies in the NI or INTAN region, or under the IO Board outline
    (User.Comments, x 0 to 160, y 0 to 90).
- [ ] **Step 2: Run it and see it fail.**
- [ ] **Step 3: Add the holes and keep-outs to the generator**, and teach the placement
  check the same assertions. Then regenerate (`routing-brief.md` §1) and keep the J2 uuids
  (the transplant method). Expected:
  - placement PASS;
  - DRC 499 `unconnected_items` + 24 `silk_edge_clearance`, nothing else;
  - connectivity 1791;
  - the board diff shows only the holes and the keep-outs.
- [ ] **Step 4: Run the judge** with `--reference` set to the main version: `FIXED` PASS.
  Then run `python -m pytest -q`.
- [ ] **Step 5: Update the docs** listed above, and commit:
  `hw: eight board mounting holes with keep-outs (task R0)`.

### Task R1a: the routing engine

**Files:**
- Create: `hardware/gen/route/{__init__,rules,grid,search,stage}.py`,
  `tests/hardware/test_route_engine.py`
- Modify: `pyproject.toml` (a new extra `hw = ["numpy>=1.26"]`); `.github/workflows/ci.yml`
  (install `.[dev,hw]`); `wl.yaml` (`third_party` numpy, with a `why`; check with
  `/opt/anaconda3/bin/wl-check`)

**Interfaces:**
- Produces:
  - `Rules.load(breakout_dir: Path) -> Rules`
  - `Rules.width(net: str) -> float`
  - `Rules.clearance(a: str, b: str, layer: str) -> float`, outer-layer N-12/N-13 included
  - `Rules.via -> (0.6, 0.3)`
  - `Rules.panel_nets: frozenset[str]`
  - `Rules.sha256: str`
  - `Grid(window: tuple[float, float, float, float], pitch: float = 0.05)`
  - `Grid.add_obstacles(obstacles: dict)`, where the dict is `extract()`'s JSON (R1b)
  - `Grid.add_copper(result: RouteResult)`
  - `route_connection(grid, net: str, sources: list[Pad], goals: list[Pad], layers: tuple[str, ...], via_cost: float = 3.0, bend_cost: float = 0.2) -> Path | None`
  - `RouteResult` with `tracks`, `vias` and `zones`, and `to_json` / `from_json` in the
    schema above

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_route_engine.py`
  (`pytest.importorskip("numpy")`):
  - `test_rules_match_dru`: the N-13 net list equals the one in `breakout.kicad_dru` (129
    nets). `clearance(n, "DGND", "F.Cu") == 0.6` for `n` the first net of the N-13 list, and `0.2`
    on `In1.Cu`. `width("P12_RAW") == 1.0`.
  - `test_route_two_pads_straight`: two pads 10 mm apart on one layer, with no obstacle,
    give one path within 1.05× their distance and no via.
  - `test_route_respects_clearance`: a foreign pad across the line forces a detour, and
    every path cell lies at least clearance + width/2 from it.
  - `test_route_takes_via_when_blocked`: a wall across F.Cu forces exactly one layer change
    through a 0.6/0.3 via.
  - `test_n16_via_web`: no via is placed within 0.2 mm of an SMD pad's copper, including
    its own net's.
  - `test_deterministic`: the same inputs, routed twice, give equal `to_json()`.
- [ ] **Step 2: Run them and see them fail.**
  `/opt/anaconda3/bin/python -m pytest tests/hardware/test_route_engine.py -q`. Expected:
  ImportError on `hardware.gen.route`.
- [ ] **Step 3: Port the trial router into these modules.**
  - Read first, for ideas only: wl-shook's router (`~/GitHub/wl-shook/hardware/gen/shook_router.py`,
    read-only) and its `docs/lessons-for-future-projects.md`. Borrow only what fits:
    - its route-then-measure assertions (`assert_switching_nets_stayed_local`);
    - its power-first, shortest-first order.
    Do not import from it or copy its board-specific constants.
  - Rasterisation becomes numpy: a distance field per pad shape, thresholded per
    clearance case. Net ids are `uint16`, since there are 747 nets.
  - The A* stays a heap search. Its window is the pads' bounding box plus 5 mm, doubled on
    failure up to the whole board.
  - Clearances come only from `Rules`.
  - Copper is held 0.5 mm from the board edge and 0.25 mm from holes, as in the trial.
- [ ] **Step 4: Run the tests until they pass.** Same command. Expected: 6 passed.
- [ ] **Step 5: The NI island regression.** Do this in the scratchpad, not the repo.
  1. Build the NI island copy of the post-J3 board (as J2 did, staged as
     `breakout.kicad_pcb`).
  2. Write a scratch stage that routes its 144 connections and the two planes (NI_GND on
     In1.Cu, NI_5V on In2.Cu).
  3. Run the judge in island mode (`--nets`, `--region 0,100,70,240`).
  Expected:
  - judge exit 0;
  - N-16 0, signal copper on In1.Cu 0 mm;
  - wall-clock ≤ 5 min (the trial took about 15).
  Paste the judge's summary in the report.
- [ ] **Step 6: Commit.** `hw: routing engine (numpy) from the NI trial router (task R1a)`.

### Task R1b: the driver, route files and replay

**Files:**
- Create: `hardware/gen/route/board_io.py`, `hardware/gen/route_breakout.py`,
  `tests/hardware/test_route_breakout.py`
- Modify:
  - `hardware/gen/gen_breakout_pcb.py`: add `--out DIR`, which writes the three files there
    instead of `hardware/breakout/`.
  - `hardware/gen/kicad_pcb.py`: add `seed_uuids(seed: str)`, so that `uid()` gives
    `uuid5` values from a counter. Only `gen_breakout_pcb.py` calls it, with
    `seed="breakout"`. `gen_mule_pcb.py` is unchanged.
  - `hardware/breakout/routing-brief.md` §1 and §5: the "never run `gen_breakout_pcb.py`
    again" rule becomes "the generator writes only to the build directory; copper comes
    only from `routes/`; rebuild with the driver". Every other line stays.

**Interfaces:**
- Consumes: R1a's `Rules`, `Grid`, `RouteResult`.
- Produces:
  - `board_io.extract(board: Path, out_json: Path) -> None`, run in KiCad Python. It
    writes pads (shape polygon, net, layers, SMD flag), holes, the outline, keep-out rule
    areas and slots.
  - `board_io.apply(placed: Path, route_files: list[Path], out: Path) -> None`, run in
    KiCad Python. It adds tracks, vias and zones, fills every zone and saves.
  - CLI: `route_breakout.py build [--through N]`, which rebuilds from the route files with
    no search.
  - CLI: `route_breakout.py route N`, which searches stage N on top of stages before N,
    writes `routes/stage-NN.json`, then builds.
  - Both commands write `hardware/breakout/breakout.kicad_pcb`, `routes/routed.nets` and
    print the connectivity count over the routed nets and over the whole board.
    *(Amended in R2 fix round 1, 2026-11-24: `routed.nets` listed every touched net, zones
    included, which made a plane net look complete. It is retired for `routes/complete.nets`,
    `routes/touched.nets` and `routes/due.txt`; see the stage interface below.)*
  - Build directory: `build/route/` (git-ignored).

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_route_breakout.py`
  (skipped without KiCad):
  - `test_build_with_no_stages_is_placement`: `build --through 0` gives a board whose
    connectivity count is 1791, and whose footprints equal the generator's.
  - `test_rebuild_is_byte_identical`: two `build` runs produce identical bytes.
  - `test_replay_refuses_stale_placement`: change one anchor, and `build` exits 1 naming
    the stale stage file.
  - `test_refuses_unreplayed_copper`: add a track to the committed board by hand, and
    `build` exits 1 without writing.
  - `test_route_file_roundtrip`: a hand-written one-track stage file is replayed, and the
    track is in the board with its net, layer and width.
- [ ] **Step 2: Run them and see them fail.**
  `python -m pytest tests/hardware/test_route_breakout.py -q`.
- [ ] **Step 3: Implement** `--out`, `seed_uuids`, `board_io` and the driver.
  - Regenerate once with seeded uuids. This changes every uuid on the board, and only
    uuids.
  - Prove it: placement check PASS; DRC 499 + 24 `silk_edge_clearance`; connectivity
    1791; `--schematic-parity` 30 warnings and no error, as before.
- [ ] **Step 4: Run the tests until they pass**, then the whole suite with
  `python -m pytest -q`.
- [ ] **Step 5: Commit.**
  `hw: route driver, route files, replayable breakout build (task R1b)`.

### Task R1c: router bake-off on the NI island

The user's decision, 2026-11-22: "Yes, all three". Our engine (R1a), Quilter and DeepPCB
each route the NI island of the post-J3, post-R0 board, and the judge grades them. The
result decides which router carries which stages. Possibly a mix: an external router for
the ordinary nets of R12, with ours for the constrained stages.

**Files:**
- Create: `hardware/breakout/bakeoff/` holding:
  - `ni-island/`, the package: `breakout.kicad_pcb` (the island copy), `breakout.kicad_pro`,
    `breakout.kicad_dru`, `fp-lib-table`, `sym-lib-table`, the island's footprints, and
    `RULES.md`, the island's rules in plain words for a tool's own rule entry;
  - `results/<tool>/`, each tool's returned board;
  - `bakeoff-report.md`.

**Steps:**
- [ ] **Step 1: Build the package.** Check that it opens with `kicad-cli pcb drc` in place,
  with the rules loaded, and that connectivity is 144.
- [ ] **Step 2: The user creates the Quilter and DeepPCB accounts.** The controller uploads
  the package to each and downloads every candidate it returns.
  - API keys are never printed or committed.
  - Each tool gets the same package and the same plain-words rules, entered as far as that
    tool's own rule entry allows. What it could not take is recorded.
- [ ] **Step 3: Grade every candidate**, and R1a's own island result, with the judge in
  island mode (`--nets`, `--region 0,100,70,240`). The report compares:
  - every gate and check;
  - the metrics table of the stage protocol;
  - wall-clock and cost per candidate.

  The tool names stay hidden until the scoring is done, as in the model trial.
- [ ] **Step 4: Recommend which router carries which stages**, with the evidence, for the
  user's decision. If an external router is chosen, the plan gains a task wiring its
  returned board into route files (an importer to `stage-NN.json`), so that replay and
  determinism still hold.

**Outcome (2026-11-24).** DeepPCB was dropped before it routed ("deeppcb doesnt have any
academic discount", the user). Quilter routed twice, the user's one retry included; neither
board passes the judge, and ours does. The user's decision: "Our router, Quilter's numbers
as targets (Recommended)". Our engine routes R3 to R13, so no importer is needed.
Quilter's run-2 numbers become Task R1d's targets. The evidence is
`hardware/breakout/bakeoff/bakeoff-report.md`.

### Task R1d: tune the engine to Quilter's targets on the NI island

The controller's ruling, after the bake-off (2026-11-24). Quilter's run 2 routed the NI
island with fewer vias, no signal on In2.Cu, shorter tracks and wider plane necks than our
engine (`bakeoff-report.md` §5). It failed the judge, chiefly on rules it was never given.
R1d tunes our engine toward those numbers on the same island, before any stage is routed,
so that R3 to R13 inherit the tuning.

**Targets** (NI island, judge in island mode; `bakeoff-report.md` §6):

| Metric | Target | Engine at R1c |
|---|---|---|
| vias | ≤ 102 (≤ 0.708 per routed connection) | 138 (0.958) |
| signal copper on In2.Cu outside J45's inner rows (y < 226) | 0 mm | 0 mm |
| the same at J45's inner rows (y ≥ 226) | exempt: reported separately, never a miss | 60.5 mm |
| routed length / MST | ≤ 1.153 | 1.232 |
| plane narrowest neck, NI_GND and NI_5V | ≥ 10 mm | 5.5 / 3 mm |

**The In2.Cu target, the controller's ruling (2026-11-24):** 0 mm, except where N-13 leaves
no outer-layer path, which is J45's inner rows, y ≥ 226, as the NI trial found.
- The metric is In2.Cu signal mm outside y ≥ 226 (`bakeoff/count_drc.py`,
  `inner_signal_mm.In2.Cu.outside_j45`).
- The J45 residue (y ≥ 226) is reported separately and is never a miss.
- Quilter reached 0 mm there by escaping J45's inner rows on the outer layers at 0.2 mm.
  **That is forbidden by N-13 and is not a way to meet the target** (`bakeoff-report.md`
  §3). Nothing in R1d may route J45's panel nets on the outer layers closer than N-13's
  0.6 mm; the judge's DRC gate would fail it anyway.

**The judge stays the gate.** A target is a goal, reported. A target miss never fails R1d
or a stage. A judge miss always does.

**Files:**
- Modify: `hardware/gen/route/search.py` and `grid.py` (cost weights, search order),
  `stage.py` (plane shapes, if a stage helper is the place);
  `hardware/breakout/bakeoff/engine/stage_ni.py` (the NI-island stage approach);
  `hardware/breakout/bakeoff/results/engine/` (the re-routed candidate: board, route file,
  stage log, `meta.json`)
- Create: `tests/hardware/test_route_ni_targets.py`;
  `hardware/breakout/bakeoff/results/engine/metrics.json` (the judge's metrics block for
  the tuned candidate, as `judge.json` writes it)

**Interfaces:**
- Consumes:
  - the package `hardware/breakout/bakeoff/ni-island/`;
  - `engine/run.sh`;
  - `bakeoff/count_drc.py`, for the In2.Cu split at y = 226 and the clearance counts;
  - the judge in island mode (`--nets ni-island/island.nets.txt --region 0,100,70,240`).
- Produces:
  - tuned defaults in `route_connection` and `Grid`, keyword parameters only, so that
    existing calls keep working;
  - any plane-shaping helper the stages can reuse (R3 draws every plane);
  - the tuned `results/engine/` and its `metrics.json`.

- [ ] **Step 1: Write the regression test** `tests/hardware/test_route_ni_targets.py`
  (`pytest.importorskip("numpy")`; no KiCad, so it runs in CI). Without KiCad it reads the
  committed `results/engine/route-ni.json` and `metrics.json`, and asserts:
  - vias, In2.Cu signal mm outside y ≥ 226 and routed length / MST are no worse than the
    values R1d ends with, pinned as constants in the test. The pins only ever tighten. The
    J45 residue (In2.Cu signal mm at y ≥ 226) is exempt, so it is not pinned as a bound;
    the test only checks that `metrics.json` records it;
  - `metrics.json`'s plane necks are no narrower than pinned;
  - the route file's own counts agree with `metrics.json` (vias, In2.Cu track length, both
    sides of y = 226), so the two cannot drift apart.

  Pin R1c's values first: 138 vias; In2.Cu 0 mm outside y ≥ 226 (its 60.5 mm is all at
  J45); 1.232; necks 5.5 / 3. The test passes at once and guards against getting worse while tuning.
- [ ] **Step 2: Measure before tuning.** Re-run `engine/run.sh` and the judge. Record the
  four metrics and where each loss arises, in the report:
  - which nets take the vias;
  - which escapes use In2.Cu, and why, split at y = 226 (J45's exempt rows against the
    rest);
  - the worst length / MST nets;
  - where each plane's neck is.
- [ ] **Step 3: Tune, one change at a time.**
  - The levers: via and layer costs, bend cost, the `prefer` directions, net order, escape
    targets and corridors in the stage, and plane outlines (a plane is the island's whole
    copper-allowed area less what must be cut, not a rectangle cut by stubs).
  - After each change: `engine/run.sh`, the judge, the four metrics, and
    `/opt/anaconda3/bin/python -m pytest tests/hardware/test_route_engine.py -q`.
  - Keep a change only if the judge still exits 0 and no target metric worsens. Record
    every change tried, kept or not, in the report.
  - Stop when every target is met, or when the misses plateau. For each miss, give its
    cause. In2.Cu signal at J45's inner rows (y ≥ 226) is exempt, so it is never a reason to
    keep tuning, and never to be cut by escaping those rows on the outer layers (N-13). A
    shorter J45 residue is welcome only if N-13 still holds.
- [ ] **Step 4: Pin the tuned numbers.** Write `metrics.json` from the final judge run,
  with `count_drc.py`'s In2.Cu split beside it. Tighten the test's constants to the tuned
  values for the four targets. Record the J45 residue in `metrics.json` and the report; it
  is not pinned. Run it, and run the engine tests on
  CPython 3.11 with numpy 1.26 (the declared floor) as R1a did.
- [ ] **Step 5: Run the full suite** (`/opt/anaconda3/bin/python -m pytest -q`). Confirm
  that `engine/run.sh` run twice gives byte-identical route files.
- [ ] **Step 6: Commit.**
  `hw: engine tuned to Quilter's NI-island targets (task R1d)`.

**Pass line:** the judge still exits 0 on the island, in island mode, and each target is met
or its shortfall is reported with its cause.

**From R3 on, every stage reports the targets** in its Step 4 metrics table, beside the
stage's own numbers:
- vias per routed connection against 0.708;
- signal mm on the inner layers against 0, outside the areas where N-13 leaves no
  outer-layer path. On the NI island that is J45's inner rows (y ≥ 226), the one such area
  the trial and the bake-off found. A stage that finds another names it, with its geometry,
  in its report. Each area's residue is reported separately and is not a miss. Escaping
  such rows on the outer layers below N-13's 0.6 mm is forbidden, not a way to meet the
  target;
- routed length / MST against 1.153;
- each plane's narrowest neck against 10 mm.

A miss is reported, never a failure; the row's own bounds and the judge still gate.

### Task R2: the judge's partial mode and the accepted readings (folds J4)

**Files:**
- Modify: `hardware/gen/judge_layout.py`, `tests/hardware/test_judge_layout.py`,
  `hardware/breakout/routing-brief.md` §7 ("The automatic judge")

**Interfaces:**
- Consumes: `routes/routed.nets` (R1b).
- Produces: `judge_layout.py BOARD --routed-nets FILE`, and a status `PENDING`. These
  keep their meanings:
  - exit 0: gates and checks PASS, N/A or PENDING, or named waivers;
  - exit 2: a bad argument.
- *Amended in fix round 1 (2026-11-24):* the judge takes the stage contract,
  `--complete-nets routes/complete.nets` (`--routed-nets` is kept as its old name) with
  `touched.nets` and `due.txt` beside it; see the stage interface under "The stage tasks".

- [ ] **Step 1: Write the failing tests:**
  - `test_partial_connectivity_counts_listed_nets`: on the placed board, with one net
    routed and listed, CONNECTIVITY passes, and the whole-board count is still printed.
  - `test_partial_drc_accepts_only_unlisted_unconnected`: an `unconnected_items` entry
    between two pads of a listed net FAILs DRC; between unlisted nets it is accepted.
  - `test_partial_requirement_pending`: with N-4's nets unlisted, N-4 is PENDING, not
    PASS.
  - `test_partial_prohibition_still_fails`: a track across x = 170 on a listed non-G-11
    net FAILs G-10.
  - `test_pending_not_allowed_without_routed_nets`: without the flag, no check may print
    PENDING.
  - `test_readings_accepted`: every key of `READINGS` is in `ACCEPTED_READINGS`, dated
    2026-11-22. The summary prints `[reading accepted 2026-11-22]`, and the JSON carries
    `"reading_accepted": "2026-11-22"`.
- [ ] **Step 2: Run them and see them fail.**
  `<kicad python> -m pytest tests/hardware/test_judge_layout.py -q -k "partial or readings"`.
- [ ] **Step 3: Implement.**
  - Classify every layer-2 check as a *prohibition*, which is judged on the copper present,
    or a *requirement*, which is PENDING until all its nets are listed.
  - Record the class beside each check, and print it.
- [ ] **Step 4: Run the judge tests and the suite until they pass.**
- [ ] **Step 5: Document** `--routed-nets` and PENDING in `routing-brief.md` §7, with one
  line on the readings' acceptance.
- [ ] **Step 6: Commit.**
  `hw: judge partial mode (--routed-nets, PENDING); readings accepted 2026-11-22 (task R2)`.

---

## The stage tasks (R3 to R13)

Every stage task follows the same protocol. Only the table row below differs.

**Files:**
- Create: `hardware/gen/route/stages/sNN_<name>.py`, `hardware/breakout/routes/stage-NN.json`
- Modify: `hardware/breakout/breakout.kicad_pcb`, `hardware/breakout/drc.rpt`,
  `routes/complete.nets`, `routes/touched.nets`, `routes/due.txt`; on a nudge,
  `gen_breakout_pcb.py` `ANCHORS` and `placement.md` §7

**Interfaces:** a stage module defines:
- `STAGE: int`, `NAME: str`;
- `nets(board_nets: list[str]) -> list[str]`;
- `zones() -> list[dict]`;
- `layers(net: str) -> tuple[str, ...]`;
- `order(nets) -> list[str]`;
- `fixed() -> list[dict]`;
- optionally `route(ctx)`, to route its nets itself;
- `COMPLETE`, a list or a function `complete(nets)` of the nets the stage touched: the nets
  this stage completes, every pad joined. The default is the nets the stage routes with
  tracks or vias of its own (the default loop, `route(ctx)` or `fixed()`); a zone never
  completes a net. A stage that only extends a net (R4 joining `D3` to the `+5V` plane)
  declares it, leaving that net out;
- `DUE`: exactly the IDs of the row's "The judge must PASS" column, as check IDs (`S-7`)
  or check/clause keys (`G-1/overlap`; the judge prints each clause's key).

*(The contract amended in R2 fix round 1, 2026-11-24.)* The driver records `COMPLETE` and
`DUE` in the route file and writes `routes/complete.nets`, `routes/touched.nets` (every net
with copper) and `routes/due.txt`, each the union over the stages built. The judge, run as
`judge_layout.py BOARD --complete-nets routes/complete.nets` (touched.nets and due.txt read
beside it): CONNECTIVITY and DRC's `unconnected_items` count the complete nets only; a due
check or clause is judged on the copper present and anything but PASS fails the run; a
requirement that is not due waits, PENDING, until its nets are complete; prohibitions are
always judged on all the copper; copper on a net in neither list fails. A due item stays due
at every later stage. R13 runs the judge with no flags, so nothing can stay PENDING.

The driver does the rest. Later stages see earlier copper only as obstacles. They never rip
it up.

- [ ] **Step 1: Write the stage's acceptance test** in
  `tests/hardware/test_route_breakout.py`, named `test_stage_NN_<name>`. It asserts, on the
  committed board:
  - the stage module's `DUE` is exactly the row's "The judge must PASS" column;
  - the connectivity over `routes/complete.nets` is 0;
  - the judge with `--complete-nets routes/complete.nets --allow-not-checked W` exits 0,
    which holds every entry of `routes/due.txt` at PASS (a due item that is anything else
    fails the run). W is `G-1` for R3 to R8, and `G-1,K-23` for R9 to R12 (fix round 2):
    - G-1, because its mounting-hardware clause is NOT CHECKED on any board (its plane
      clause, `G-1/overlap`, is due from R3);
    - K-23, from R9 on, because R9 completes K-23's nets, and its `K-23/block` (a 2-gang
      block moved by hand) is then judged, and is NOT CHECKED on any board.

    R13 keeps its own list, what routing-brief §7 names;
  - the row's metric bounds hold.
- [ ] **Step 2: Run it and see it fail** (no stage file yet).
- [ ] **Step 3: Write the stage module**, then run `route_breakout.py route NN`. Iterate
  until the test passes.
  - If a net can't be routed, nudge by-rule parts under the nudge protocol in Global
    Constraints.
  - If only a fixed part or a rule change would free it, stop with `BLOCKED`, naming the
    net, the part and the rule.
- [ ] **Step 4: Run the full judge in partial mode and the suite.** Paste into the report:
  - the gates;
  - every check's status;
  - the metrics table: vias; signal mm on In1.Cu and In2.Cu; plane islands and narrowest
    neck; routed length / MST; vias in pads;
  - beside them, Task R1d's targets: 0.708 vias per routed connection; 0 mm of inner-layer
    signal outside the areas where N-13 leaves no outer-layer path (J45's inner rows,
    y ≥ 226, and any the stage names), with each area's residue reported separately; 1.153
    length / MST; and 10 mm plane necks. A miss is reported with its cause, never failed.
- [ ] **Step 5: Run `route_breakout.py build` twice and confirm the bytes are identical.**
  Then commit the stage module, the route file, the board, `drc.rpt` and the three contract
  files:
  `hw: route stage NN <name> (task RK)`.

The "The judge must PASS" column is the stage module's `DUE`, verbatim (amended to clause
level in R2 fix round 1, so that every row can pass).

| Task | Stage (§3) | Nets and rules | The judge must PASS | Bounds |
|---|---|---|---|---|
| R3 | 1–2, fences and planes | every plane net, on In1.Cu (the four grounds, S-6) and In2.Cu (rails, S-7); G-9 | `S-7` (all three clauses: layer, region, and every plane poured), `G-1/overlap`, `G-3` | each plane fill one piece; narrowest neck ≥ 2.0 mm [engineering judgment; the trial's better board had 2.5] |
| R4 | 3, star and inlet | G-1 to G-8, G-14, G-15, P-1, P-2, N-1 to N-3; `P5_RAW`, `FAN_12V_RAW` across the split | `G-1/overlap`, `G-3`, `G-4`, `G-5`, `G-6`, `N-1`, `N-2`, `G-10/foreign`, `G-10/once`, `G-10/stretch` | nothing narrower than 2 mm joins `NT1` (G-8, by measurement in the report) |
| R5 | 4, the barrier parts | B-12, B-13, P-3, P-7 to P-10, K-34, K-35, G-6; J2's and J3's escapes | `B-13`, `B-13-ALL`, `K-35/joined`, `P-8` | vias in pads 0; every opto output by its J2 window |
| R6 | 5, the Intan supply chain | P-4 to P-6, `ISO_PWR` nets, N-12 | P-5, `P-5/no-via`, P-8 | P-6's vias under `U3`/`U4` pad 9 present |
| R7 | 6, the barcode family | K-1 to K-10 | K-2, K-4 | each barcode net ≤ 1.5× MST |
| R8 | 7, the split crossings | G-10, G-11 (46 nets), B-17, B-18 (16 mux/sense traces) | `G-10` (whole: G-11's list is its `G-10/all-cross` clause, every G-11 net crossing), `B-16`, `B-18` | one corridor; every G-11 net crosses once |
| R9 | 8, the analog front ends | K-11 to K-23; guard rings; the BNC pairs | `K-23/length`, `K-23/vias` | no via on `A_PD*_CLAMP` |
| R10 | 9, the analog distribution | K-18 to K-22, G-16, G-17; the 16 `A_*` nets, AISENSE, audio | `G-16`, `G-17` | |
| R11 | 10, comparators, thresholds, I²C, USB | K-24 to K-31, N-9 | `N-9` | USB pair matched within 1.0 mm, coupled 80 % |
| R12 | 11, the remaining digital nets | K-32 to K-37, G-23; the `J3` escapes; the optocouplers' LED sides, and four Intan outputs from their pull-ups on (J45's escapes were laid at R5: Notes from R5) | `N-4`, `K-33` (`K-2` is due from R7 and stays due) | record the K-32 buffer lengths (Open question 9) |
| R13 | 12–13, rails, fan, silkscreen, final | N-6, G-24, N-3, P-14, M-20; then `routing-brief.md` §7 items 1 to 6 | the judge **without** `--complete-nets`: exit 0 with `--allow-not-checked` limited to what §7 names | connectivity 0; DRC 0 + 24 `silk_edge_clearance`; parity 30 warnings and no error; renders for V-4 |

Notes on the column (R2 fix round 1):

- G-1 is never due whole: its mounting-hardware clause is NOT CHECKED on any board, so
  every stage run waives G-1 (`--allow-not-checked G-1`), and its plane clause
  `G-1/overlap` is due from R3.
- R5's K-35 is `K-35/joined` only. Its other clause, `K-35/other-part` (U65, an ACSL-6420,
  whose isolated supply pins K-35 does not name and no source pairs), is NOT CHECKED once
  judged. It is not due, and its nets (the opto supplies, plane nets) are complete only on
  the final board, so it stays PENDING through R12 and needs no waiver there. R13 waives
  K-35 by name (`--allow-not-checked G-1,K-23,K-35,N-10`, routing-brief §7).
- R9's K-23 leaves out `K-23/block` (a 2-gang block moved by hand), NOT CHECKED on any
  board. Once R9 completes K-23's nets the clause is judged, so R9 to R12 waive K-23 with
  G-1 (Step 1), and R13 waives it in its own list.
- K-33 is due at R12, not R9: the LED-driver outputs are routed with the remaining digital
  nets (routing-brief §3 step 11, K-32 to K-37). This was moved from R9 by the controller's
  ruling of 2026-11-24, after R2 fix round 2. It is due whole: its joined clause is written
  when it holds as well as when it fails (fix round 2), so `K-33` due can PASS.
- A due requirement holds for every net it names: one with no copper FAILs it (fix round 2),
  so a row's DUE is met only when the stage has routed all of that check's nets.
- G-10 at R4 is its three prohibitions; at R8 it is whole, the corridor and every G-11
  crossing included, on the copper present.

Notes from R3 (stage 2, the planes; controller's rulings in R3 fix round 1, 2026-11-25):

- R5 and R12: stage 2 already draws the NI planes (`ni_island.plane_zones()`), so the NI
  island is laid with `NiIsland(...).route(planes=False)`. A second NI_GND or NI_5V pour
  fails `test_stage_02_planes`, which allows one pour per plane net on In1.Cu/In2.Cu.
  (R5 laid the whole island, so R12 does not lay it again: Notes from R5.)
- R6 checks P-6 ("No other net's copper passes under either part") under `U3` and `U4` on
  all four layers, where "other net" is any net that is not one of the part's own (ruling,
  M-5). Today's planes comply: under `U3` In2.Cu is `ISO_P12`, under `U4` `ISO_N12`, each
  the part's own output, and In1.Cu is `INTAN_GND`, pad 9's net.
- R6 owns the `ISO_PWR` branches (N-5) that stage 2's planes do not reach: `ISO_5V` to
  `D39` pad 2 (44.5 mm through the Intan island), `U75` pin 20 (17.6 mm) and `C158` pad 1
  (17.2 mm), and `ISO_N12` to the INA105 bypass capacitors `C93` to `C117` (4.4 to 7.2 mm).
- R9 routes the `-12V` branches to the clamp diodes `D23` to `D38` (pad 1, 7.5 to 14.9 mm
  from the `-12V` plane) together with the clamps (ruling, M-2). They are partial `-12V`:
  `-12V` is not complete until R13.
- Every stage's test must keep passing at later stages: it asserts what its copper and
  contract leave true (its DUE within due.txt, its nets within touched.nets, its own copper
  on the board), and judges with the waiver W of the stage actually built
  (`stage_waiver(built_through())` in `test_route_breakout.py`), never its own.

Notes from R4 (stage 3, the star and the inlet; controller's rulings in R4 fix round 1,
2026-11-25):

- R12 and R13: stage 3's DGND bar joins NT2.2 and NT3.2 to NT1.2 on 2 mm copper, so G-8's
  "no connection narrower than the tie's own 2 mm bridge" holds at NT2.2 and NT3.2 too.
  Later DGND copper reaches the star by a via into the DGND plane, or at 2 mm wide.
  `test_stage_03_star_inlet` walks every F.Cu shape that overlaps the star (any net), and
  refuses a narrower one.
- R8: stage 3 keeps its copper out of the corridor's western approach (x 160 to 170,
  y 50 to 165, both outer layers), except at the star box (x 160 to 170, y 92 to 103) and
  where its pads are: CHASSIS_GND leaves J56 (6.4 mm, centred at (165, 55)) due west, then
  runs on B.Cu at x 159.45 (copper to x 159.95); the inlet chain P5_FUSED/P5_RAW on
  y 85.08 and FAN_12V_RAW's crossing on y 81.3 are fixed by F4, D3, D44 and J1.
- Every stage: the driver fills zones one at a time, highest priority first
  (`board_io.fill_zones`). One fill over every zone was not deterministic, and gave a
  board whose plane fills differed between builds with no source changed.

Notes from R5 (stage 4, the parts on the barriers; controller's rulings in R5 fix round 1,
2026-11-25):

- R12 owns the LED sides of all eight optocouplers: `U56` to `U61` pins 1 to 8, `U64`
  pins 1 to 8, and `U65` pins 3, 5, 6, 7, 13, 14 and 16, 63 pads in all. Each anode goes to
  its LED resistor, and each cathode to its buffer (K-33's paralleled outputs among them).
  On every part the anodes alternate with the cathodes, and an anode's resistor and its
  neighbour cathode's buffer lie on opposite sides, so the two contend and are routed
  together. Stage 4 left each of the 63 pads able to leave its outer end (its escape
  probe). B-13-ALL stays due at every later stage, so R12's copper on these pads is judged
  by it. `U11.14` (`PD1_COMP_BUF`) cannot be reached on F.Cu, even on the stage-3 board;
  `U61.6` to `U73.18` does route.
  - *Carved out at R7 (controller's ruling, R7 fix round 1, 2026-11-26):* the barcode
    channel of two of these parts, `U60.3`/`U60.4` and `U64.3`/`U64.4`, was routed at R7
    (`BARCODE_NI_LEDA`, `BARCODE_BUF`, `BARCODE_INTAN_LEDA`, `BARCODE_INTAN_BUF`: the barcode
    family, routing-brief §3 step 6 and K-9). Each leaves its pad's outer end, and B-13-ALL
    judges them (77 straddler pads under it, up from 73). R12 owns the remaining 59 LED-side
    pads.
- R12: stage 4 laid the whole NI island, the `J45` escapes and joins included
  (`NiIsland(...).route(planes=False)` on its own grid over `ni_island.WIN`), and N-4, R12's
  due item, already PASSes. R12 must not call NiIsland again.
- R7 and R12: five Intan outputs are routed only from their optocoupler pins to their
  pull-ups. `BARCODE_INTAN` (`U64.13` to `R174.2`) is extended by R7 (K-4); `RWD_DLVR_INTAN`,
  `RWD_CMD_INTAN`, `EVT_STROBE_INTAN` and `STIM_TRIG_INTAN` by R12. Each is extended in the
  stage's own `route(ctx)`, building on the copper already there (the default loop refuses
  a net with earlier copper; `prune_dangling` takes it as `existing=`).
- Every stage, P-10 (`U63`'s +5V feed "from the +5V plane entry as its own branch"): on a
  plane design the branch's entry is its own plane vias. The converter's outer-layer +5V
  copper (`C155.1`, `C156.1`, `C161.1`, `L1.1`) reaches the +5V plane only through its own
  two vias at x 147.6 (y 153.225 and 154.4), and joins no other pad. No later +5V copper,
  an LED resistor's least of all, may join it. `test_stage_04_barrier_parts` walks it at
  every stage and refuses a shared branch (negative control
  `test_stage_04_p10_sees_a_shared_branch`).

Notes from R6 (stage 5, the Intan supply chain; the user's decision and the controller's
rulings in R6 fix round 1, 2026-11-26):

- P-5 gains its source's no-via sentence (the user, 2026-11-26): TI SBVS121E §9.1.3, "do not
  use vias between the capacitor and the pin". The judge's clause `P-5/no-via`
  (requirement) holds each input and output capacitor (`C11`, `C14` on `U3`; `C17`, `C20` on
  `U4`) joined to its IN (pin 8) or OUT (pin 1) pin by tracks and pads alone. It is due from
  R6 (the row above). R7 fix round 1 added the 100 nF output capacitors `C15` (`U3`) and
  `C21` (`U4`), C_OUT under §11.1 too (R6 re-review N-2); both pass, at 8.42 and 2.80 mm.
- "Move the caps" (the user, 2026-11-26): `C14`, `C15`, `C20`, `C21` and `R1` are anchored
  north of their LDO (`placement.md` §7), so that OUT reaches the output capacitors on F.Cu
  (1.4 mm, no via). `C12`, `C13`, `R3` and `R4` are held where pass 3 had them. The
  placement hash moved, so stages 2 to 5 were routed again: stages 2 to 4 gave the same
  copper.
- Fab look (M-3): the four vias under each of `U3`/`U4` pad 9 sit under the footprint's paste
  apertures. The back side is tented (`setup.tenting back yes`); at assembly they need
  tenting, plugging or fill (TI's land-pattern note: "It is recommended that vias under
  paste be filled, plugged or tented"), or the 0.3 mm holes can take the paste printed over
  them.

Notes from R7 (stage 6, the barcode family; the controller's ruling in R7 fix round 1,
2026-11-26: the `_BUF` legs stay as routed, and their costs are recorded here). The
counts are the task review's engine probes on 3aeccd8, against dbe41b4:

- R12, north of J7: the event nets from `U5`/`U6` to `J7.3`, `J7.5`, `J7.7` and `J7.8` take
  2 vias each, and `J7.10` takes 3: 11 in all (0 on dbe41b4). Every one routes; F.Cu alone
  needs 235 to 257 mm detours. The cause is twofold:
  - `BARCODE_BUF`'s B.Cu threads J7's pin field. It runs (106.7, 93.05) to (106.7, 94.95) to
    (105.05, 95.8) to (104.2, 96.65) to (104.2, 98.2): between `J7.3` and `J7.4` at y 95.8,
    and west of `J7.3` at x 104.2.
  - `BARCODE_RAW`'s B.Cu run (y 82.375, x 108.6 to 122.35) closes the north.

  The pins to the east (`J7.15` to `J7.36`) are unaffected.
- R8 to R11, across the strip: `BARCODE_INTAN_BUF` on F.Cu at x 120 (y 99 to 161.65) and
  `BARCODE_BUF` on B.Cu at x 101 (y 101.4 to 165.55) are one wall on each layer, between the
  strip's parts (`U10`, `U11`, `U72`, `U73`, x 81 to 96) and the east. The nets that cross
  both, probed alone, take:

  | Net | Vias |
  |---|---|
  | `ACC_TRIG` | 1 |
  | `PD1_COMP` | 2 |
  | `PD2_COMP` | 1 |
  | `RHS_STIM_OUT` | 2 |
  | `RWD_DLVR` | 2 |

  That is 8 in all (0 on dbe41b4); F.Cu alone needs 345 to 412 mm detours. K-24's "without
  detours" (PD1_COMP, PD2_COMP) is not broken by a via pair.
- R12, `U64.2` (`EVT_STROBE_INTAN_BUF`, west to `U10`/`U72`): a via pair, about 36.1 mm (0
  vias, 38.2 mm on dbe41b4). F.Cu alone needs a 422 mm detour. The other 11 LED-side pads
  of `U60` and `U64` route as on dbe41b4.
- K-3 material, for when Open question 2 is decided: `BARCODE_BUF`'s B.Cu at x 101 crosses
  the In2.Cu `+5V`/`+3V3` split twice, at about y 145.4 and y 150.1, with about 4.5 mm over
  a `+3V3` neck between. It breaks no K-rule: K-2 is met, and K-3 allows either DGND-domain
  rail. It is the only place where a long barcode run's adjacent-plane return is
  interrupted.
- Fab look: `BARCODE_BUF` on B.Cu between J7's through-hole pins clears their pads by about
  0.25 mm on the solder side. That passes DRC; look at it if J7 is hand- or wave-soldered.

Notes from R8 (stage 7, the split crossings; the controller's rulings in R8 fix round 1,
2026-11-27). The counts are the task review's engine probes, each net routed alone with
x = 170 walled, on the fixed board:

- **Costs that remain for later stages.**
  - R11, U55's four threshold outputs to U54 (at 0.2 mm, see S-5 below):
    - routed alone, 0 vias each, all F.Cu, 12.8 to 17.2 mm, as on stage 6 (8 vias on
      a6de934);
    - routed together, in all 24 orders (fix round 1 re-review, N-1), about 4 vias at best,
      and only 5 of the 24 orders finish (stage 6: 0 vias, 14 orders on F.Cu alone). The
      +3V3 feed's runs at x 191.05 and y 46.4 close U55's east column on two sides, so all
      four must leave west through U55's body, which the engine fits one net at a time but
      not four;
    - a hand-planned fan-out of the four through U55's body, which is free of other copper
      now, might still reach 0 vias. That is R11's to attempt.
  - R12, J7's ten event pins north to U5-U7 (J7.19, .21, .23, .24, .26, .29, .31, .32,
    .33, .36): 0 vias in all, as on stage 6. Fix round 1 restored it from 20.
  - R11, the comparator outputs' legs to the buffer strip:
    - `PD1_COMP` to J7.38: 0 vias, 14.3 mm. To U11, U73 and R113: 2 vias, 95-102 mm.
    - `PD2_COMP` to U11, U73 and R116: 2 vias, 87-94 mm (1 on stage 6, 3 before fix round 1).
    - `ACC_TRIG` to U11.4 and R119.2: 3 vias, 76-83 mm.
    - Part of this cost is the barcode walls of the Notes from R7.
  - R11, I2C: `I2C_SCL`/`I2C_SDA` on to R188/R189, U67, U68: 0 vias, 10-46 mm.
- **The -12V neck hazard (R13, and any stage that joins the mux caps).**
  - The -12V strip under the mux caps (In2.Cu y 143-149.5) is pinched by the bus's MUX5
    via-ups. Its narrowest passage is about 2.36 mm, south of `MUX5_A0`'s via (202.8,
    146.635). R3's 2.0 mm bound (`test_stage_02_planes`) holds by about 0.36 mm.
  - An AGND via at C99.2's north end would break it and fail `test_stage_02_planes`. C99.2's
    centre is (202.2, 149.43) and its north edge is at about y 148.95. Later stages must
    not put a via on the pad's north side; take C99.2 to AGND from its south or west side.
  - R9's clamp diodes D23-D38 reach -12V at the plane's north part (y 17.5-44), not this
    strip.
- **The other plane necks after stage 7** (the reviews' fine erosion; the judge's necks are
  unchanged by fix round 1):
  - +12V 2.65 mm, caused by MUX6 and MUX7's bus via-ups at x 211-226, y 137.7-142.2;
  - +5V 2.60 mm, at the DGND-side hop vias near J52/J53;
  - +3V3 3.30 mm (on 60f23a1), at the bus via columns: the strip at x 87.7-154.7,
    y 147.2-148.5 beside MUX8's via column at x 155.75. (a6de934's 3.15 mm came from an
    engine via of `CAM_FRAME_EYE` at (160.5, 98.3), which fix round 1 removed.)
  All stay above 2.0 mm.
- **Fab look:** the A0/A1 address-line pairs in the 1.0 mm gaps between the muxes sit at
  exactly 0.2 mm from each other and from both muxes' pads. DRC passes them with no margin.
- **R11, K-24** (controller's ruling): "routed directly, without detours" is read by its own
  rationale (PA:587, 595-600): a rise under 1 µs into an estimated 100 pF that includes the
  trace.
  - Length forced by other rules, such as G-10's corridor, is not a detour.
  - R11 reports each comparator output's estimated trace capacitance (about 0.1 pF/mm)
    against the 100 pF budget.
- **R11, S-5 at U55** (controller's ruling, amended after the fix round 1 re-review): R11 may
  hand-draw neck-downs as `fixed()` copper strictly inside U55's courtyard, where
  `.kicad_dru`'s S-5 already allows 0.15 mm.
  - DRC cannot prove "strictly inside": the S-5 rule fires on any track that merely
    intersects the courtyard (`intersectsCourtyard`).
  - So every R11 neck-down must end inside U55's courtyard, and R11's own stage test must
    verify those endpoints.
  - U55.7-9 escape at 0.2 mm, so a neck from 0.25 mm to 0.2 mm inside the courtyard is
    enough.
  - Stage 7's probe excuses those three pads by name (`PRE_STUCK`).

Notes from R9 (stage 8, the analog front ends; the user's decisions of 2026-11-28). The
counts are R9's engine probes, each net routed alone with the engine's defaults (F.Cu and
B.Cu), on the board through stage 7 and through stage 8:

- **K-23, "Move the 3 resistors".** `R64`, `R70` and `R76` (the shield legs' top resistors)
  now mirror `R62`, `R68` and `R74` across their headers (`placement.md` §7, "Divider
  resistors moved by task R9"). `R70` is 3.4 mm south of its mirror place, which is `R74`'s.
  Stages 2 to 7 were routed again on the new placement and gave the same copper. Every
  divider leg is now 4.0 to 4.4 mm (mid nets) or 17.6 to 17.7 mm (header legs), with 0 vias.
  - The mid twins are within 0.27 mm with no serpentine.
  - Each `_DIV` takes a 2-bump serpentine of 0.65 mm to match its `_SHLD_DIV`, within
    0.04 mm.
- **K-12, "Accept as drawn".** K-12 is read as limited by N-13 (constraints.md K-12's
  reading, "[as limited by N-13, the user, 2026-11-28]").
  - **Why no closed ring.** The shield nets are panel nets, held 0.6 mm from every other
    net. `U22.3`/`U22.5` can be left only from their inner ends, and every junction part has
    its other pad within 0.85 mm of the junction. So a closed ring is impossible.
  - **The guards drawn** (`s08_analog_front_ends.guards()`):
    - one in U22's body for each junction, between the "-" pin and the opposite column's
      rail pin;
    - a loop between `R38.2` and the -12V `C47.1`.
  - **The junction tracks keep 1.0 mm from the rails** (R9 fix round 1, I-1; the
    controller's ruling). Every junction track is held 1.0 mm or more from every ±12V pad
    round U22, and the D29/D30 -12V branches 1.0 mm or more from the junction copper.
    - **Before** (3e3e752): `A_PD2_CLAMP`'s track passed `U22.8` (+12V) at 0.225 mm,
      `C46.1` (+12V) at 0.25 mm, `D30.2` (+12V) at 0.325 mm and `D30.1` (-12V) at 0.725 mm.
    - **Now**, its nearest rail items: `D30.2` 1.025 mm, `C46.1` 1.265 mm, `D30.1` 1.363 mm,
      `U22.8` 1.883 mm. It is 21.37 mm long against a 22.28 mm MST (was 18.00).
    - **It now passes between `R41`'s pads**, 0.25 mm from `R41.1` and `C50.1`
      (`A_PD2_RAWOUT`, the TIA output) and 0.21 mm from `R41.2` (`A_PD2`, its 1.6 kΩ filter
      node). Neither is a rail or a high-impedance node.
    - **`A_PD1_CLAMP`'s tracks** were already 1.6 mm or more from every rail item and are
      unchanged.
  - **For the user's look before fab, the remaining exposures to a rail:**
    - **The clamp diodes' own rail pads.** `D29.3` and `D30.3` are 0.655 mm (copper to
      copper) from their pads 1 (-12V) and 2 (+12V). That is the part's footprint;
      0.4 mm is only the x gap between the pads' bounding boxes. No ring could exclude
      them.
    - **`R38.2` (PD1's junction) to `U22.4` (-12V): 0.844 mm**, pad to pad, unguarded. N-13
      leaves no room for a guard between them (placement).
    - **The ~11 mm junction runs** from `R34`/`D29` and from `R36`/`D30` to the feedback groups
      (`R38`, `C48`, `R196`; `R40`, `C50`, `R197`). Every guard gap there is under N-13's
      1.45 mm. Their nearest rail copper is now at 1.0 mm or more.
    - **R13 keeps its ±12V copper** (the drops for `U22.4`, `U22.8`, `C46.1`, `C47.1`,
      `D29.2`, `D30.2`) **1.0 mm or more from the junctions**, as stage 8 did.
- **K-15, for a person to look at.** Most centre-and-shield pairs are broadside: the shield
  on B.Cu under the F.Cu centre, with two planes between.
  - Each shield was routed inside a 1.6 mm corridor round its centre.
  - 44 to 89 % of each shield's length lies within 1.6 mm of it.
  - Only the MISC pairs are side by side on one layer, for about half their length.
  - The judge does not implement K-15.
- **R10, the 16 `A_*` distribution nets (cost after the move).** Every net still routes
  alone. In all: 172 vias against 143 on the stage-7 board (+29), and 6022.7 mm against
  5917.6 (+105.1 mm, +1.8 %).
  - **The cause** (corrected after the task review's probes, R9 fix round 1, I-2).
    - On the stage-7 board every output leaves west along F.Cu at y ≈ 27.9.
    - Stage 8 crosses that lane with each channel's two-layer input pair: the centre and
      clamp node on F.Cu (y 17-35), and the shield on B.Cu.
    - South of the amplifiers, each MISC divider is a second wall from y 21 to 57 (its
      DIV legs on F.Cu, its CLAMP and SHLD on B.Cu down to the header).
    - So an output changes layer once per channel it crosses.
    - The -12V branches are not the cause. With them forced back to B.Cu hops, the probe
      gives 172 and 173 vias.
  - **A trade, not a wall.** With vias forbidden in the front-end window (x 255-430, y 0-70),
    the outputs route at their stage-7 via counts with longer paths: A_JOY_X +33 mm,
    A_JOY_Y +32, A_MISC3 +49, A_MISC1 +29, A_AMB +1.3, A_ACC +3.7. R10 chooses between vias
    and those detours (or a lane south under the headers) by its routing order.
  - **A_PD1, 2 to 6 vias, is forced by placement.** `R39` and `C49` sit inside PD1's input
    loop: the F.Cu junction (K-11, no via) on one side, the B.Cu shield on the other.
    `R39.2` needs a via pair out of the loop; with no front-end via it cannot be reached.
  - **Per net:** A_JOY_X 9 to 15, A_JOY_Y 9 to 14, A_MISC3 8 to 12, A_MISC1 13 to 15; the others
    gain 0 to 2 each. These figures were re-measured after fix round 1, unchanged: 172 vias
    and 6022.4 mm.
  - R10 routes them together, so its figure may differ.
- **The In2.Cu residue at J19, the area stage 8 names.**
  - J19's second row (pins 20-25, y 9.9) is fenced by the first row's `ACCESIO_AGND` pins,
    1.17 mm apart against N-13's 1.45 mm.
  - Five eye inputs (`A_EYE_LY/RX/RY/LP/RP_DAC`) therefore run 15.75 mm on In2.Cu, from their
    pins to a via at y 13.8. `A_EYE_LX_DAC` goes round the row's east end on F.Cu.
  - That 4.02 mm gap holds four tracks at N-13's spacing (0.85n + 0.6 ≤ 4.02), so three more
    besides `A_EYE_LX_DAC`'s; each would cost about 20-25 mm.
  - Reported, like J45's inner rows; never escaped at under 0.6 mm.
- **The eye area is dense.** The eye clamps cross by placement: LP and RP run east to
  `U20`/`U21`, the other four west.
  - The six clamps take 20 vias.
  - `D24` and `D25`'s -12V branches run 21-25 mm to vias east of `U21`, and three of the eye
    branches take a via and B.Cu.
  - If R10 finds an eye output (`U16`-`U21` pins 5/6) hard to bring out, the cause is more
    likely the input pairs and clamp nets crossing its lane (as the review's probes found for
    the other channels) than the -12V branches. No probe has tested the eye branches. Any
    re-route of stage-8 copper is a ruling, since copper is never ripped up later.
- **Fab look.**
  - The eye inputs' up-vias at y 13.8 stand 0.616 mm from J19's first-row ground pins (N-13
    holds).
  - `ACCESIO_SHELL` runs on F.Cu along the board edge north of J19 (one straight run at
    y 8.35 since fix round 1, 0.6 mm or more from the second row's pins), inside J19's body
    outline.
  - **R13's silkscreen pass (M-20).** "R71" sits at (345.18, 55.75), directly under `R70` and
    2.4 mm from `R71`. "R70" sits below it, 4.25 mm from its part. A reader will pair them
    wrongly.

Notes from R10 (stage 9, the analog distribution; the user's decision of 2026-11-28 and the
controller's rulings in R10 fix rounds 1 and 2). The necks are fine erosion, 0.02 mm steps,
on the board as built and with the reserved sites laid on a copy:

- **The mux bank's pin 27** goes to -12V on L2 (S-6's and K-18's exception, "-12V on ground
  layer"). There are eight In1.Cu branches, `s09_analog_distribution.branch_points()`.
  `U38`'s continues by a B.Cu hop (`U38_HOP`). `check_in1_exception` holds the board to them
  segment for segment, and no later stage adds In1.Cu copper.
- **R13's reserved sites.** These are kept free and laid by R13:
  - every mux's pins 1, 12 and 18 (`rail_sites()`);
  - all 32 bank bypass pads (`cap_sites()`). Each pad has a stub to its own via, 1.07–1.29 mm
    from the pad centre (`C99.2`'s is 2.55 mm, below). Each -12V pad 1 has its via south of
    the pad and a 0.4 mm B.Cu riser to a -12V via in the strip.

  `test_stage_09_rail_and_cap_sites_stay_free` fails if any stage puts other-net copper
  within 0.2 mm of one. R11 and R12 must keep them free. The test also keeps every site off
  `C99.2`'s north end (Notes from R8).
- **Two bypass sites cost a neck below R3's 2.0 mm bound.** The controller ruled them in (R10
  fix round 2), and re-confirmed in fix round 3 on what each neck feeds: the bypass loop
  outranks the bound, which is the controller's. With every site laid:
  - **`C114.2`** (U52's +12V pair, AGND), north site at (229.1, 148.4): **-12V 1.90 mm**. The
    neck is between that via and stage 7's `MUX8_A2` via (230.7, 146.0), across the In2.Cu
    -12V strip, whose west part (x 177–230, y 144–148.6) it joins. That part feeds the muxes'
    pin-27 branches and -12V bypass pads, a few mA.
  - **`C99.2`** (U44's -12V pair, AGND), south site: a 0.25 mm track down the pair's east
    side to a via at (202.9, 151.88). U44's -12V pad then takes the inner column: via at
    (201.9, 151.926), B.Cu riser to a strip via at (200.0, 148.4), west of `C99.2`'s north
    end. This gives:
    - **AGND 1.70 mm**, U44's body (x 198–203.7, y 153–162), at its north-east exit beside
      those two south vias. It is a 14.6 mm² piece of plane under one mux, a few mA.
    - **+12V 1.70 mm**, the In2.Cu band between the -12V strip (y 149.5) and those two
      vias. It joins the bank's part of the +12V plane (x 171–243, y 1.4–163) to the rest.
    - **What the +12V neck feeds** (the re-review's split at 1.72 mm). It is one of the
      links between two sides of the +12V plane:
      - the source side: `D1` and `TP1` after the fuse, with U35–U42 and U54/U76;
      - the side that holds all 15 front ends U16–U30, the NI buffers U31–U34, the clamp
        diodes D23–D38 and U46–U52.

      Those draw tens of mA in all, well under 0.2 A. An In2.Cu neck of 1.70 mm and a few mm
      long (35 µm copper) carries amps with a negligible drop, and each part's decoupling is
      local to it. As built, with no sites laid, that link is 2.6 mm or more.
- **Pockets under 5 mm² that hang on a neck: accepted** (R10 fix round 2). They carry no
  plane current between regions, which is what the bound protects. The judge's NECK counts
  only pieces of `NECK_PIECE_MM2` = 5.0 mm² or more (`judge_layout.py`). The pockets:
  - **`U38`'s south-west corner**, x 170.9–174.3, y 160.3–163.3, about 4 mm². It is walled
    by the bank's vias against the plane's west and south edges: `U38`'s pin-27 via, the
    `A_PD1_NI_BUF` and `A_PD2_NI_BUF` vias, and the four southern lines' west vias.
    - AGND 0.88 mm (1.56 mm with no branch at all);
    - +12V 1.56 mm, the same corner on In2.Cu, there since the bank was laid.
  - **R13's pin-1 rail sites** (`rail_sites()`, via at (xc + 2.863, 162.44)). Each closes a
    3.6 mm² piece of the AGND south strip, between that via and the next mux's pin-27 via, at
    x xc + 3.5 to xc + 7.3, y 161.7–163.2, for each of U38–U50. They are joined by
    **1.06 mm**; the same pieces' 1.3 mm² cores (y 162.05–162.9) by 1.70 mm. U38's corner
    reads 1.06 too with the sites laid.
- **K-18 against the fill.** No `A_*` track lies over either AISENSE notch in the AGND plane
  (J2.62's from the back edge, J36.62's from the front edge, 1.45 mm round each pin).
  - The engine holds every `A_*` net 0.15 mm outside both (`notch_keep()`), and the stage
    test's AGND region has both notches.
  - J36.62's notch cuts J36's whole front strip. So the NI outputs of J36's east half no
    longer run west along it, and the In2.Cu cost for J36's outputs is 1.2 (3.0 elsewhere).
  - The cost of the re-route: `A_MISC2_NI` 200.9 mm (was 45.4), `A_EYE_LY_NI`
    196.7 mm (was 76.3), and 32 more vias on the complete nets (373).
  - **Accepted as drawn** (controller, R10 fix round 3). K-18 is met end to end. Length/MST
    1.197 is a reported target (R1d's 1.153), not a gate.
  - **Why, from the re-review's 47-run probe** (`task-R10-fix-rereview.md`, "Long-net
    Probe"). The notch closes the front strip, and the nets that must cross its line run both
    ways:
    - `A_MISC2_NI` and `A_MISC1_NI` west to east (to R92 and R91);
    - `A_EYE_LY_NI`, `A_EYE_RY_NI` and `A_MIC_NI` east to west (to R79 and R81).

    All of them must leave through the pin field on In2.Cu (INNER_AREAS) or the strip north
    of row 1, and that capacity is the limit. Order, the In2 cost, NO_VIA, the notch margin
    and rip-up all left a complete board only at 200.9 / 196.7 mm. Every run that brought
    the two under 100 mm left two or more connections unrouted or walled a later pad.
  - **What is left lies outside stage 9's parameters:**
    - In2.Cu beyond J36's INNER_AREAS (R1d's ruling);
    - a placement change of the resistors across the notch line from their pins (R91 and R92
      east, R79 and R81 west);
    - a K-18 allowance at J36.62 (the user's).
- **K-22, read as same layer, side by side** (controller's ruling, R10 fix round 1).
  - AO_L runs on AO_GND_TPC's outer side, AO_R on its inner side, both on F.Cu.
  - AO_R_BNC crosses under AO_GND_TPC and AO_L once at J57, 3.4 mm of B.Cu.
  - The TPC halves' In2.Cu escapes also cross AO_GND_TPC in plan at J2. Both are forced by
    the escape geometry (AO_L outside, AO_R inside, and N-13 in J2's inner rows):
    - `AO_L_TPC`'s run (219.015, 5.85–1.5) passes under AO_GND's channel lane (y 2.65);
    - `AO_R_TPC`'s (222.19, 6.05)–(221.555, 5.1) passes under AO_GND's J2.55–J2.54 link.
  - Same-layer shares within 1.2 mm: AO_L_TPC 0.79, AO_L_BNC 0.52, AO_R_TPC 0.67, AO_R_BNC
    0.49. The rest is forced: the In2.Cu escapes from J2's inner rows, R222 east of
    AO_GND's descent, and J57.3 north of J57.1 and J57.4.
- **In2.Cu on outer-row pins**, reported (not N-13 traps):
  - `J2.60` (`A_JOY_Y_TPC`): north of J2's first row is the audio channel;
  - `J2.21` (`AO_R_TPC`): K-22's plan surfaces it in the channel's south lane;
  - J36's front-row and back-row outputs: the front strip and the back row's escapes.
- **For R11–R13: stage 9's NO_VIA does not reach them.** The rectangles live only in
  `s09_analog_distribution.NO_VIA`, the engine's `via_avoid` for stage 9. The later stages must
  keep their own vias out of these areas, and the necks are the only check that would show a
  breach. Above all:
  - **x 236.0–246.0, y 150.0–212.0**, the +12V plane's passage south of the bank. That is
    the In2.Cu band x 239.25–244, between the Intan island's edge and the -12V spine, from
    y 163.75 to the spine's foot at 211.5. In fix round 2, a row of vias at y 175.05 and two
    at y 206–210 split +12V there at 1.00 mm.
  - The others:
    - x 175.5–244.5, y 142.5–150.0: the -12V strip under the mux caps;
    - x 209–228, y 136–143: the +12V passage beside the MUX6/MUX7 via-ups;
    - x 250–300, y 235.6–240.0: the AGND strip between J36's front row and the front edge.
- **Fab look.**
  - The three necks above (-12V 1.90 at `C114.2`, AGND and +12V 1.70 at `C99.2`).
  - The pockets.
  - 8 F.Cu `A_EYE_LX` stub to `A_EYE_LY` via pairs at exactly 0.200 mm.
  - The bank's gap vias at 0.2019 mm from the SMD pads on both sides.

Notes from R11 (stage 10, comparators, thresholds, I²C and USB; the task review and the
controller's fix round 1, 2026-11-29). The counts are the task review's single-net probes
(`route_net`, x = 170 walled), on the board without stage 10's copper and with it:

- **R12's via cost: about +6.** Single-net probes are order-sensitive, so these are
  estimates.

  | Net | Without stage 10 | With stage 10 |
  |---|---|---|
  | `EVT_D7_PI` | 2 vias | 4 vias |
  | `EVT_D9_PI` | 4 | 5 |
  | `EVT_STROBE_PI` | 0 | 2 (63.7 mm) |
  | `STIM_TRIG` | 4 | 5 |
  | `PD2_COMP_BUF` | 0 | 2 |
  | `RWD_DLVR` | 8 | 7 |
  | `RWD_DLVR_PI` | fails at `U14.18` | routes, 28.8 mm, 2 vias |

  - No pad that routes without stage 10 fails with it.
  - The J3 outputs (`U11.15` to `.18`) and `PD1_COMP_BUF` fail on both boards. `U11.14`
    cannot be reached on F.Cu (Notes from R5).
- **R12, `RHS_STIM_OUT` at U11.**
  - It routes completely at 2 vias, both at the barcode walls (x 113.95, 132.25). It joins
    `U11.5`, `.8` and `.9` with no local via, through U11's body at x 84.45, west of
    PD2_COMP's inner-side join.
  - `s10_comparators.R12_SITES` keeps two via sites east of pin 5 (88.3, 157.325) and east of
    pins 8/9 (88.25, 154.9). They are a fallback, and no other net takes them.
  - What stage 10 did do: `ACC_TRIG` comes down x 88.95 to `U11.4` and runs north-west past
    `U11.10` at y 153.7. That closes the outer ends of `U11.5` to `.10` into a pocket. Their
    ways out are U11's body and those two sites.
- **R13: the ways that only stage 10 holds** (`s10_comparators.PROTECT_WAYS`).
  - `test_stage_10_protect_ways_stay_free` fails if any other net's copper comes within
    0.2 mm of a way's stub or its via site.
  - Each is the one way out the search finds for that pad as stage 10 routes, and R13 should
    lay each pad's rail or ground along it:

    | Pad | Net | Stub | Via site |
    |---|---|---|---|
    | `U76.9` | AGND | (181.35, 68.45) to (182.0, 68.45), 0.2 mm | **(182.0, 68.45)**: its only way out |
    | `U76.12` | AGND | (179.85, 64.5) to (179.05, 63.7) to (179.05, 63.0) | (179.05, 63.0) |
    | `U76.3` | +12V | (174.65, 64.9) to (174.2, 65.35), 0.4 mm | (174.2, 65.35) |
    | `U11.1` | DGND | (86.25, 160.05) to (85.8, 160.5) | (85.8, 160.5) |
    | `U73.20` | +5V | (89.45, 160.05) to (89.0, 160.5), 0.4 mm | (89.0, 160.5) |
    | `U68.9` | +3V3 | (158.3, 148.0) to (158.9, 148.0), 0.4 mm, in U68's body | (158.9, 148.0) |
    | `U68.10` | DGND | (158.3, 149.0) to (158.9, 149.0), in U68's body | (158.9, 149.0) |

  - U76.9 is an unused comparator input. U76.8 and U76.10 carry stage 7's `CAM_FRAME_THR`
    inward, and R219 and `CAM_FRAME_BEH` close the east. So its slot south of the pin is its
    one way.
  - No R12 net has a pad within 10 mm of U76.9; only R13's own rail copper could take it.
  - Stage 9's rail and bypass sites, and its `NO_VIA` areas, are untouched by stage 10.
- **R13, the fan pair** (the user's decision, 2026-11-29, `floorplan.md` Open question 6).
  - `J54`/`J55` stay at the left edge (P-14).
  - R13 routes `FAN_12V`/`FAN_RTN` to them in DGND, outside the AGND region (G-24), and
    crosses the barcode strip at right angles. It reports the crossing's length and where it
    lies.
- **Fab look.**
  - **`PD2_COMP_FB`** (U54's PD2 hysteresis node, K-26) is 26.4 mm, because R115 lies north
    of U54. What runs beside it is the exposure, not its length:
    - 12.7 mm within 1.0 mm (edge) of `PD1_COMP`, another channel's full-swing output;
    - 8.8 mm at 0.3 mm or less from `ACC_TRIG_THR`;
    - 6.5 mm at 0.3 mm or less from `PD1_COMP_FB`.

    By the reviewer's rough estimate, a `PD1_COMP` edge couples a few mV to about 20 mV into
    the roughly 10 kΩ node, against about 33 mV of hysteresis. Shorter is possible: 23.7 mm
    on F.Cu, or about 18.5 mm with two vias.
  - The comparator corridor's 0.2005 mm least gap, between three 0.25 mm tracks.
  - U55's internal 0.2 mm gaps: pin 7's 0.15 mm neck between pin 8's via and pin 6's pad.
  - The USB pair at 0.25 mm from NT3.

Notes from R12 (stage 11, the remaining digital nets; the controller's rulings of 2026-11-29
to 2026-12-01, tasks R12, R12 fix round 1 and R12c):

- **Stage 6 re-planned (task R12c, the controller's ruling of 2026-12-01; commit 894c6b6).**
  Stage 11 did not converge for three rounds. The R12 placement probe found the cause in two
  stage-6 F.Cu runs, not in any part's position:
  - `CAM_SYNC_BEH1` ran on F.Cu south of J8-J12 along y 89.8 (x 80 to 114.6), then up x 78;
  - `BARCODE_PI` ran on F.Cu along the J8-J12 pin-1 row (y 79.9 to 82.5, x 82 to 112.8).

  Together they walled the F.Cu way west of J7, so 12 of the 20 buffer inputs crossed through
  J7's pin rows. J7's north row has 19 gaps; the inputs and the outputs that reach the south
  row from the north asked for 22. Both nets now run on B.Cu, and no part moved:

  | Net | Before | After | How |
  |---|---|---|---|
  | `BARCODE_PI` | 36.92 mm, 0 vias, 1.087 x MST | 37.15 mm, 1 via, 1.094 x MST | `fixed()`: out of U15's top to `PI_VIA` (112.8, 79.9), then B.Cu along the header row |
  | `CAM_SYNC_BEH1` | 160.57 mm, 0 vias, 1.165 x MST | 161.27 mm, 5 vias, 1.170 x MST | B.Cu at F.Cu cost 5, like the other camera syncs; its riser is the column beside J12 (`BEH1_RISER_X`, x 103.4-105.2) up to its lane at y 65.3. The vias: one at R199, and two F.Cu hops, over `BARCODE_BUF`'s and `BARCODE_PI`'s B.Cu runs |

  - Stages 06 to 10 were routed again from their modules, in order. Stage 6 changed only
    these two nets (18 identical). Stages 07 to 10 are identical net by net (55, 68, 74 and
    20 nets).
  - Stage 6's escape probe walls 0 pads. K-2, K-4 and the 1.5 x MST bound still PASS, and
    every earlier due item too (stage tests 02 to 10). DRC still gives 24
    `silk_edge_clearance`.
  - The Notes from R7 describe `CAM_SYNC_BEH1` on F.Cu and the event nets' via costs north
    of J7. Both are superseded by this re-plan.
- **What stage 11 holds for itself, and why** (`s11_remaining_digital.py`; each constant says
  what it fixed and how it was found):
  - **U11's four J3 outputs go first, before the outputs to J7** (`TPC_ORDER`). Their lanes
    end side by side beside J7's west end (`TPC_TOP`), where the outputs wrap round to J7's
    south row. Laid after those outputs, a lane top was walled in every order. Laid first and
    free, they crossed the outputs' field and the outputs' group did not join. So three go
    west of the field (`TPC_GO_WEST`, `TPC_WEST`: B.Cu north-west, F.Cu north west of U5, in
    along J3's north edge, which holds three panel nets), and `PD2_COMP_TPC` goes north-east
    across it on F.Cu, as the inputs do. The outputs' group then starts with `PI_FIRST`, the
    order it joined in on the probe's E2 board.
  - **The outputs' field starts at y 67.3** (`OUT_FIELD`), below `CAM_SYNC_BEH1`'s new lane.
  - **No via of the stage in the +5V band north of J3** (`NORTH_BAND`), its south edge
    included: the west TPC runs' vias stand at y 4.1.
  - **U6's input lanes reach down to y 66** (`LANE_BOTTOM`), across stages 6 and 7's B.Cu
    rows, so that the outputs' F.Cu hops there no longer wall U9's inputs off their columns.
  - **Pads whose ways are reserved** (`PROTECT`, from the start): the earlier list, plus
    C28.1, R158.1, R160.1 and U11.20 (walled by `RWD_DLVR` once it had a way), R179.1, C27.2
    and R220.1.
  - **The escape probe** (`escape.probe_near`, shared with stages 6 to 10) now counts a pad
    whose own net's track runs through its centre as joined: stage 6's `BARCODE_RAW` runs
    along U15's pins 2 to 9, and the probe had flagged pins 4 to 8. Stages 06 to 10 route
    byte-identical with the change.
  - **Runs laid again last** (`late_relay`, `LATE_RELAY`): the part of a run inside a window
    is taken up and its two ends joined again.
    - `EVT_D15_CLAMP` and `RWD_CMD_CLAMP` ran up U15's body, across U15.1's only way. U15.1
      is R13's, `LATE_WAYS`. They are laid again off it.
    - `EVT_D10_CLAMP`'s In2.Cu hop via cut a 1 mm2 DGND island off beside J10.2. It is laid
      again with no via there.
    - Held from the start instead, U15.1's way moved the U9 inputs, and their In2.Cu hops
      round U15 left +5V/DGND necks of 1.0 to 1.7 mm in every variant tried.
- **The In2.Cu areas** (the controller's rulings, task R12):
  - J3's escape field, `J3_AREAS`: the same polygon as stage 2's hole in +5V
    (`s02_planes.J3_FIELD`), J3's pin field and, east of x 104.5, the escapes' via rows.
  - U8's and U9's inputs, `INPUTS_IN2_AREA` (x 92-118, y 38-104), taken only by a pair whose
    group fails on the outer layers (`Joiner.in2_group`). U8's eight join on the outer layers;
    all eight of U9's take the crossing.
  - A run laid again last (`late_relay`) keeps its In2.Cu out of `RELAY_IN2_KEEP` (x
    105.5-113.5, y 78-94, under U15 and between it and J12).
  - FAN_RTN's hop, `FAN_RTN_IN2_AREA` (x 160.5-162, y 89.5-97): R13's copper, held by stage 11
    (below).
  - No In1.Cu signal anywhere.
- **The planes' necks after stage 11** (`plane_check`, the judge's erosion and its 5 mm2
  floor; the stage fails on a split at 2.0 mm or less, or on a second island). None of +5V
  (In2.Cu), +3V3 (In2.Cu) or DGND (In1.Cu) splits at 2.0 mm or less; each is one island. The
  judge reads every pour's neck as 2.5 mm. What splits at 2.5 mm (a neck of 2.0 to 2.5 mm),
  for R13 to know:

  | Plane | Piece, mm2 | Box (x0, y0, x1, y1) | Where |
  |---|---|---|---|
  | +5V | 42.6 | 114.1, 81.7, 124.1, 92.5 | east of U15, round U74 |
  | +5V | 22.0 | 108.6, 27.7, 116.8, 32.5 | U6's north, under its clamp ends (there since R12 fix round 1) |
  | +5V | 7.7 | 73.3, 131.5, 77.2, 140.8 | the LED canyon by U58/U59 |
  | +5V | 6.6 | 104.8, 99.2, 108.0, 102.8 | between the TPC lanes' tops and J7.1 |
  | +5V | 6.4 | 73.3, 111.1, 77.3, 117.5 | the LED canyon by U56/U57 |
  | +3V3 | 27.2 | 87.3, 146.8, 104.5, 148.8 | the strip south of the U9 pair |
  | DGND | 7.7 | 73.3, 131.5, 77.2, 140.8 | the LED canyon by U58/U59 |
  | DGND | 7.4 | 115.5, 12.7, 119.3, 16.1 | under J3's escape field |
  | DGND | 7.3 | 104.8, 99.2, 109.3, 102.8 | between the TPC lanes' tops and J7.1 |
  | DGND | 6.4 | 73.3, 111.1, 77.3, 117.5 | the LED canyon by U56/U57 |

  The keeps that brought the 1.6 to 1.9 mm necks over 2.0 are `NECK_VIA_KEEPS` (U65, U6's
  west strip, south-west of U15) and `J3_NECK_KEEPS` (under and south of J3's escape field,
  held once J3's escapes are in). Each was found by taking the vias out of a full route one
  at a time and measuring again.
- **R13's rail and ground pads** (each SMD pad of a rail or ground net with no copper: an F.Cu
  stub of at most 5 mm to a via site, inside its own In2.Cu fill for +5V and +3V3), as at stage
  10: +5V 86 of 86; +3V3 26, with the same five stuck (C7.1, R113.1, R116.1, R121.1, R220.1);
  DGND 142, with U11.19 (N-13's exemption, `r13_sites`); +12V 83, with the mux bank's pin
  18s, stage 9's reserved `rail_sites()`; AGND, -12V, INTAN_GND and ISO_P12 all.
- **The nets left for R13:** `+12V`, `+3V3`, `+5V`, `-12V`, `AGND`, `DGND`, `FAN_12V`,
  `FAN_RTN` and `INTAN_GND`. Every other net of two or more pins is complete (438 nets, 0
  unconnected).
- **R13's ways, held free by stage 11, 0.2 mm edge to edge** (`test_stage_11_r13_sites_stay_free`,
  `test_stage_11_fan_way_stays_free`, `test_stage_11_fan_hop_stays_free`,
  `test_stage_10_protect_ways_stay_free`):
  - `r13_sites()`: each driver pair's rail pins, U11.10 and U11.19 (N-13's exemption), the
    clamp diodes' rail pins by J3 and the others in `R13_WAYS`, and U15.1's way into U15's
    body (`LATE_WAYS`, held from the stage's last step).
  - Stage 10's `PROTECT_WAYS` and stage 9's rail and bypass sites.
  - `FAN_HOP`, FAN_RTN's hop from NT2.1 under stage 7's wall (below), and `FAN_WAY`, its
    west way out of the pocket (F.Cu to a via at (148.6, 104.05), B.Cu west along y 104.05 to a
    via at (117.95, 104.05)), a dead end now kept as a spare.
- **FAN_RTN's way to NT2.1: a hop under stage 7's wall on In2.Cu** (the controller's ruling,
  R12 fix round 1, on the fan probe's option 1, `fan-rtn-probe.md`). `FAN_WAY` ends in a dead
  end: stage 11's copper closes every way on round J7's west end. North of NT2.1's pocket,
  stage 7's `PD2_COMP`, `ACC_TRIG` and `CAM_FRAME_BEH` (y 93.2 to 95.8, layers alternating)
  leave no room for a via between them. So R13 lays (`FAN_HOP`, held by stage 11, 0.2 mm edge
  to edge):
  - F.Cu, 0.8 mm, from NT2.1 (162.85, 97.85) to a via at (161.45, 96.45) in the pocket;
  - **In2.Cu, 1.0 mm** (`FAN_HOP_W`), north along x 161.6 to a via at (161.6, 90.0): 6.51 mm,
    in the +3V3 pour of the DGND region. It runs 0.3 mm clear of stage 7's wall vias at
    (160.5, 95.8) and (160.5, 93.6). Its via stands 0.3 mm clear of U1's tab (pad 2, N-16).
  - From there, outer layers to C148: the fan probe's way is F.Cu and B.Cu, 14.7 mm, 2 vias.
    NT2.1's whole leg is 23.2 mm with 4 vias.
  - **N-3:** 1.0 mm inner against the curve fit's 0.78 mm at F1's 1.0 A trip; one via at each
    end of the hop.
  - **The named area** `FAN_RTN_IN2_AREA` is x 160.5-162, y 89.5-97, a third named In2.Cu area
    besides J3's field and the U8/U9 crossing. The probe's area ran from y 92.3. Its 6.51 mm
    counts in the In2 metric.
  - **Measured:**
    - with the hop laid, the fan probe joins FAN_RTN to NT2.1;
    - with the hop and that way on laid, DRC adds nothing (no clearance, hole or N-16 item);
    - with the hop laid, +5V, +3V3 and DGND first split at 2.5 mm, one island each.
  - **Tests:** `test_stage_11_fan_hop_stays_free`, `test_stage_11_fan_probe_joins_nt2_through_the_hop`
    and `test_stage_11_planes_hold_with_the_fan_hop`.
  - `FAN_WAY` stays held as R13's spare.
- **For R13, the planes beyond what the stage checks** (R12 fix round 1, the review's M-2 and
  M-6):
  - **Slivers that island removal deletes.** Refilled with removal off, +5V (In2.Cu) has 8
    pieces: the plane and 7 slivers of 0.33 to 1.49 mm2, 4.83 mm2 in all. +3V3 has 6: the
    pour and 5 slivers of 0.35 to 0.59 mm2, 2.51 mm2 in all; one of them was there before
    stage 11.
    - They lie round J7.1, U15, the output fan's via rows (y 38.9 to 40) and BARCODE_PI's
      header row.
    - The board's island removal deletes them, so they hold no copper. The judge's island
      count and stage 11's check (after removal) cannot see them.
    - They are under NECK_PIECE_MM2 (the class the Notes from R10 accept).
  - **U11.19's ground via** (the review's measurement, 0.05 mm steps). R13's way via for U11.19 (DGND, at (79.75, 159.275), `r13_sites`)
    alone hangs about 3,120 mm2 of +5V on a neck of 2.20 to 2.25 mm. That piece is the plane's
    south part, x 72 to 153, y 151 to 238: the U10 pair and the Intan side's +5V. It is above
    the 2.0 floor. No other R13 site moves a +5V piece over 100 mm2.
- **K-3 material: stage 6's two re-planned nets changed their reference plane** (R12 fix round
  1, the review's M-7).
  - `BARCODE_PI` ran on F.Cu over DGND (In1.Cu), with 10.8 mm of its 36.9 mm over no plane
    (the header pins' antipads). It now runs on B.Cu over +5V (In2.Cu), with 15.4 mm of its
    31.9 mm of B.Cu over no plane; the new gaps are at x 105.6-107.5 and x 90.9-94.6.
  - `CAM_SYNC_BEH1` ran 160.6 mm over DGND. It now runs 156.6 mm of B.Cu over +5V, unbroken
    but at its vias.
  - Both are K-3-compatible: DGND-domain rails, no +/-12V under them. The other four camera
    syncs already ran this way (as the Notes from R7 recorded for `BARCODE_BUF`).

R13 also updates `placement.md` (every nudge), the `hardware/README.md` counts, and
`routing-brief.md` §6 (closed items). It records which "by eye" items of §7 item 5 the
judge now covers and which still need the user's one look before fab. It does not sign the
board off.

**Before R12, the user decides** the fan headers `J54`/`J55`, `floorplan.md` Open question 6:
route a 160 mm `FAN` pair across the barcode strip, or move the headers. The controller asks
when R11 completes. *(Decided 2026-11-29: the headers stay, and R13 routes the pair. See
Notes from R11.)*
