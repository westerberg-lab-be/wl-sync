# Negotiated rip-up and reroute: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the breakout router negotiated congestion (PathFinder), and use it to make
stage 11 converge under all of its conditions. Fall back to re-opening named earlier-stage
nets only if stage 11 alone cannot.

**Architecture:** Negotiation sits on top of the existing grid A* in `hardware/gen/route/`.
1. `Grid` learns soft copper: objects tagged with a negotiation group. They cost instead of
   blocking.
2. `route_connection` accepts per-cell cost multipliers.
3. A new `negotiate.py` runs the rounds: route, find contested cells and the hotspots from
   checks, raise costs, rip up, re-route. It produces a deterministic result or a failure
   report naming the hard copper in the way.
4. Stage 11 is rebuilt on it, from the parked work on `r12-stage11-wip`.

**Tech stack:** Python 3, numpy (the engine), and KiCad 9's Python for the board, fill
and neck measurement. pytest.

**Spec:** `docs/superpowers/specs/2026-12-01-negotiated-router-design.md`, approved by the
user on 2026-12-01. Read it in full, including "Settled after the builder check". The
routing plan it serves is `docs/superpowers/plans/2026-11-22-breakout-routing.md`. Its
Global Constraints and stage protocol still bind stage 11.

## Global Constraints

- **Deterministic.** Same inputs, byte-identical copper. No randomness, no time-based
  stops. Ties are broken by insertion order, then net name.
- **One clearance model.** Soft and hard blocking use the same `Grid` distance fields and
  `Rules.clearance` thresholds. A converged result is exactly as legal as a hard-wall one.
- **No loosening.** No floor lowered, no ruling's keep shrunk, no test allowance added to
  converge (the spec's anti-goals).
- **Stages that don't call `negotiate` come out unchanged.** Stage-02 to stage-10.json
  must be byte-identical after every engine task.
- **Bindings from rulings stay hard:** R13's sites and ways, PROTECT_WAYS, stage 9's
  sites and NO_VIA, C99.2's north end, the J3 field and the +5V hole, the In2 area (for
  U8/U9 inputs only, opened only after outer-layer negotiation stalls), the 0.2 mm site
  clearance, K-33's pair construction, and N-13 with U11's exemption limits (spec,
  settled item 1).
- **Planes:** no piece of ≥ `NECK_PIECE_MM2` (5 mm²) behind a neck < 2.0 mm on +5V, +3V3
  or DGND, measured as the judge measures.
- **Stage-11 runtime ≤ about 2 h.** Tuning is bounded: on the synthetic benchmark, then
  at most 5 recorded tuning runs on stage 11, then the constants are fixed (settled item
  4).
- **Interpreters.** The engine runs under `/opt/anaconda3/bin/python`. KiCad's Python is
  at `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3`.
- Commit lines end with the two attribution lines. No push. Dates are the user's local
  date.

## Review Focus

1. **A net with several connections** (a tree) never contests its own copper. Own-net
   soft copper is free, as hard own-net copper is today.
2. **Rip-up removes exactly the ripped connection's soft copper.** Nothing stale stays on
   the grid, and other connections of the same net keep theirs.
3. **`congestion=None` must be byte-identical to today's search,** including the coarse
   pass and window growth. Every earlier stage relies on it.
4. **The coarse pass with costs stays optimistic** (the pooled minimum multiplier), so a
   coarse failure still proves there is no fine path.
5. **A connection that cannot route even when soft copper is ignored** is reported as
   hard-blocked at once, with its blockers. It is never retried for 40 rounds.

Each of these is pinned by a test in the task that owns the code (marked RF-n).

---

### Task N1: soft copper in `Grid`

**Files:**
- Modify: `hardware/gen/route/grid.py`
- Test: `tests/hardware/test_route_negotiate.py` (new)

**Interfaces:**
- Produces:
  - `Grid.add_copper(result, *, group: str | None = None, origin: str = "")`. It tags each
    added object with `group` and `origin`. `origin` is the stage name, used by the
    blocker report.
  - `Grid.remove_soft(group: str, net: str, key: str)` removes the soft objects added
    under that connection `key`. Soft adds also take `key`:
    `add_copper(result, group=..., key=...)`.
  - `Grid.masks(net, width, box, layers, via, *, soft: str | None = None)` returns, as
    today, `(blk, vblk)`. When `soft` is given, objects of that group are left out of
    `blk`/`vblk`.
  - `Grid.occupancy(net, width, box, layers, via, soft: str)` returns
    `({layer index: uint8 array}, uint8 array | None)`. It counts, per cell, the distinct
    *other* nets in group `soft` whose copper would block this net's track centre (or via
    centre) there. It uses the same thresholds as `masks`.
  - `Grid.blockers(cells: list[tuple[str, float, float]], net: str, width: float) -> list[tuple[str, str]]`
    returns the sorted `(netname, origin)` of the hard objects that block those cells for
    `net`.
- Removed objects are tombstoned, not deleted, so object indices stay stable. `_rects()`
  skips them.

- [ ] **Step 1: Write the failing tests**, on fixtures built like those in
  `test_route_engine.py` (`obstacles()`, `grid_for()`):
  - `test_soft_copper_is_not_a_wall`: a track added with `group="g"` blocks a foreign
    net's cells in `masks(...)` but not in `masks(..., soft="g")`.
  - `test_occupancy_matches_masks_thresholds`: for that track,
    `occupancy(...)[L] > 0` equals `masks(...)[0][L]` minus `masks(..., soft="g")[0][L]`,
    on every layer, with the via array checked likewise.
  - `test_own_net_soft_copper_is_free` (RF-1): the track's own net has occupancy 0
    everywhere.
  - `test_remove_soft_removes_only_that_key` (RF-2): two keys on one net, one removed;
    occupancy then reflects only the other.
  - `test_blockers_name_hard_copper`: a hard track added with `origin="stage-07"` blocking
    a cell is returned as `[(net, "stage-07")]`.
- [ ] **Step 2: Run them and see them fail.**
  `/opt/anaconda3/bin/python -m pytest tests/hardware/test_route_negotiate.py -q`. They fail
  on the missing keyword or attribute.
- [ ] **Step 3: Implement.** Factor the per-object threshold code in `masks` into one
  helper, so `masks` and `occupancy` cannot drift apart.
- [ ] **Step 4: Run the new tests and `tests/hardware/test_route_engine.py`.** All pass.
- [ ] **Step 5: Show nothing else moved.** `route_breakout.py build` reproduces stage-02 to
  stage-10.json and the board byte for byte: `git status` is clean except the code and
  the test.
- [ ] **Step 6: Commit.**

### Task N2: per-cell costs in the search

**Files:**
- Modify: `hardware/gen/route/search.py`
- Test: `tests/hardware/test_route_negotiate.py`

**Interfaces:**
- Consumes: N1's `masks(..., soft=)` and `occupancy`.
- Produces: `route_connection(..., congestion: Congestion | None = None)`.
  - `Congestion` is a dataclass in `search.py` with these fields:
    - `group: str`;
    - `history: dict[int, np.ndarray]`: full-grid float32, per layer index;
    - `via_history: np.ndarray`;
    - `p_fac: float`.
  - With `congestion` given, the window's free cells come from
    `masks(..., soft=group)`.
  - Each step into cell c on layer L costs
    `length × layer_mult × (1 + history[L][c]) × (1 + p_fac × occ[L][c])`. A via at c
    costs `via_cost × (1 + via_history[c]) × (1 + p_fac × vocc[c])`.
  - `Path.cost` is that total.
  - The heuristic stays the plain distance, which is admissible because every multiplier
    is ≥ 1.
  - The coarse pass pools each block's *minimum* multiplier (RF-4).

- [ ] **Step 1: Write the failing tests.**
  - `test_congestion_none_is_identical` (RF-3): on three fixtures from
    `test_route_engine.py` (straight, clearance, via-when-blocked), `route_connection` with
    `congestion=None` and with no keyword gives equal `cells` and `cost`.
  - `test_soft_track_is_crossed_at_a_price`: a soft foreign track walls the only straight
    way, with a detour available.
    - At `p_fac=0` the path crosses it.
    - At `p_fac=100` it detours.
  - `test_history_steers`: a high `history` band moves the path off it.
  - `test_coarse_with_costs_never_loses_a_path` (RF-4): a fixture with a narrow gap where
    costs are high. The search must still find the path, and the coarse pass must not
    report `_Miss(False)`.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
  - `_astar` takes optional `cmult: {L: float32 array (H, W)}` and `vmult: float32 array`,
    and `None` keeps today's arithmetic exactly. `_route_in` builds them from
    `congestion` over its box.
- [ ] **Step 4: Run the new tests and `test_route_engine.py`.** All pass.
- [ ] **Step 5: Re-search stages 02–10.** `build` only replays route files, so delete
  stage-03 to stage-10.json and run `route 2` to `route 10` in order (about 7 minutes).
  Every route file, the board and the contract files must match HEAD byte for byte
  (corrected at N1).
- [ ] **Step 6: Commit.**

### Task N3: `negotiate()`

**Files:**
- Create: `hardware/gen/route/negotiate.py`
- Modify: `hardware/gen/route/__init__.py` (export)
- Test: `tests/hardware/test_route_negotiate.py`

**Interfaces:**
- Consumes: N1, N2.
- Produces:

```python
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
    contested_cells: int
    ripped: tuple             # connection keys
    hotspots: tuple           # Hotspot.kind
    vias: int
    length_mm: float

@dataclass
class Negotiated:
    paths: dict               # key -> search.Path
    converged: bool
    rounds: list              # [RoundLog]
    contested: list           # [(key, [(layer, x, y)])] at stop
    hard_blocked: list        # [(key, [(netname, origin)])]: unroutable even ignoring soft copper
    blockers: list            # [(netname, origin)] walling the contested cells, sorted

def negotiate(grid, conns: list[Connection], *, group: str = "neg",
              checks: tuple = (),          # callables (grid, paths) -> list[Hotspot]
              max_rounds: int = 40, p_fac0: float = 0.5, p_growth: float = 1.6,
              h_step: float = 1.0, hot_step: float = 4.0, stall_rounds: int = 6
              ) -> Negotiated
```

- The loop, in conn order:
  1. Round 0 routes every connection with congestion and adds each path as soft copper
     under its key.
  2. A connection that finds no path is re-tried once with `soft` copper ignored. If it
     still fails, it goes to `hard_blocked` with `grid.blockers` of its terminals' window,
     and is not retried (RF-5).
  3. After each round:
     - a path is contested if any of its cells has `occupancy > 0`;
     - contested cells get `history += h_step`;
     - `p_fac *= p_growth`;
     - contested connections are ripped (`remove_soft`) and re-routed in the order of
       `conns`.
  4. When no cell is contested, `checks` run. Their hotspots add `hot_step` to history
     within `radius`, on every layer and the via array, and rip every connection of the
     named nets. The loop continues.
  5. The loop stops:
     - converged: nothing is contested and the checks return nothing;
     - at `max_rounds`;
     - stalled: no fall in contested cells plus hotspots for `stall_rounds` rounds.
  6. On a non-converged stop, `blockers` is `grid.blockers` over the contested cells.
- Every orders and tie is fixed by conn order, then key.

- [ ] **Step 1: Write the failing tests (the synthetic benchmark).**
  - `test_crossing_bundles_sequential_fails_both_orders`: the fixture is two bundles of
    4 nets that must swap sides through one channel on two layers. Its width fits 8
    tracks only when each layer carries one bundle. Plain `route_connection` in bundle-A
    -first order and in bundle-B-first order each leaves ≥ 1 connection unrouted. This
    proves the benchmark is hard.
  - `test_negotiation_solves_crossing_bundles`: `negotiate` on the same fixture gives
    `converged`, all 8 paths, and no cell with occupancy > 0.
  - `test_converged_is_legal`: each converged path's cells are free under
    `grid.masks(net, ...)` with every *other* path added as hard copper. That is the
    legality proof against the one clearance model.
  - `test_impossible_is_reported`: a fixture where only 3 of 4 nets fit gives
    `not converged`, a non-empty `contested`, and `blockers` naming the hard wall's net
    and origin.
  - `test_hard_blocked_is_not_retried` (RF-5): a sealed-off pad lands in `hard_blocked`
    after round 0, and its key is never in any later `RoundLog.ripped`.
  - `test_hotspot_rips_and_steers`: a check returns one hotspot over the first converged
    path's via. The final paths avoid the radius, and the log shows the rip.
  - `test_negotiate_deterministic`: two runs give equal `paths` (cells and cost) and equal
    `rounds`.
  - `test_no_conflict_equals_sequential`: two nets far apart give the same paths as
    sequential `route_connection`.
- [ ] **Step 2: Run them and see them fail** (the module is missing).
- [ ] **Step 3: Implement `negotiate.py`.**
- [ ] **Step 4: Run the tests.** All pass. Then tune `p_fac0`, `p_growth`, `h_step`,
  `hot_step` and `stall_rounds` on the benchmark only. Record the chosen values and the
  rounds-to-converge in the module docstring.
- [ ] **Step 5: Re-search stages 02–10.** `build` only replays route files, so delete
  stage-03 to stage-10.json and run `route 2` to `route 10` in order (about 7 minutes).
  Every route file, the board and the contract files must match HEAD byte for byte
  (corrected at N1). `test_route_engine.py` passes.
- [ ] **Step 6: Commit.**

### Task N4: plane and escape checks as hotspot sources

**Files:**
- Create: `hardware/gen/route/plane_necks.py`. Take it from
  `git show r12-stage11-wip:hardware/gen/route/plane_necks.py` and keep its CLI and
  `measure()`.
- Create: `hardware/gen/route/checks.py`
- Test: `tests/hardware/test_route_negotiate.py`

**Interfaces:**
- Consumes: N3's `Hotspot`, and plane_necks' `measure()`.
- Produces:
  - `plane_check(stage_ctx, nets_layers: tuple[tuple[str, str], ...], floor: float = 2.0) -> Callable[[Grid, dict], list[Hotspot]]`.
    - It writes the paths as a temporary route file beside the earlier stages' files.
    - It measures through `plane_necks.measure()`, which fills with `zone_fill.fill_zones`.
    - It returns one `Hotspot` per piece of ≥ 5 mm² that splits off at a width ≤ `floor`.
      The hotspot's centre is the neck's location (the narrowest joint between the
      piece and the rest, as `plane_necks` names it). Its `nets` are the group nets with
      vias or In2.Cu copper within `radius` (2.0 mm).
  - `escape_connections(grid, pads: list[Pad], plane_fill: dict[str, list[polygon]]) -> list[Connection]`.
    - One placeholder `Connection` per pad: `key="esc:" + ref.num`. It runs on F.Cu, from
      the pad, with `goals=(ViaSite(),)`, `within` the pad's own plane's fill, and
      `max_cost` equal to 5 mm of track (settled item 2).
  - `escape_ways(negotiated, keys) -> dict[str, dict]` returns each placeholder's stub and
    via site, in the WIP's `R13_WAYS` shape, for the stage to emit as binding.
  - `stage_ctx` is what the stage driver already passes to stage modules. Reuse it, and
    don't add a new context type.

- [ ] **Step 1: Write the failing tests.**
  - `test_plane_check_finds_a_planted_neck`: a fixture board (KiCad Python; skip if KiCad
    is absent, as the other KiCad tests do) with a +5V pour that a row of vias pinches to
    1.0 mm. It gives one hotspot at the row, whose nets are the vias' nets.
  - `test_plane_check_quiet_on_a_whole_pour`: the same board without the vias gives `[]`.
  - `test_escape_connection_reaches_own_plane`: a pad beside its plane's fill gets a path
    with an end via inside the fill. Beside another plane's fill, there is no path.
- [ ] **Step 2: Run them and see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the tests.** They pass.
- [ ] **Step 5: Commit.**

### Task N5: stage 11, phase 1 (task R12)

**Files:**
- Create: `hardware/gen/route/stages/s11_remaining_digital.py`, from the parked module
  (`git show r12-stage11-wip:...`), rebuilt on `negotiate`.
- Modify: `tests/hardware/test_route_breakout.py`. Take the stage-11 tests from
  `r12-stage11-wip`.
- Generated: `hardware/breakout/routes/stage-11.json`, the board, `drc.rpt`, `built.json`
  and the contract files.

**Interfaces:**
- Consumes: N3 and N4.
- Produces: the stage module's `COMPLETE`, `DUE` (`N-4`, `K-33`, and `K-2` still due),
  `route()`, and `fixed()`, as every stage has. Also `R13_WAYS`, which now includes the
  escape ways from `escape_ways`.

- [ ] **Step 1: Bring the parked stage-11 tests over.** Add three tests:
  - `test_stage_11_negotiated_converged`: the route log records `converged`, and the
    round count is within the cap.
  - `test_stage_11_in2_only_for_stalled_inputs`: In2.Cu copper outside J3's field
    belongs only to U8/U9 input nets, and the log shows outer-layer negotiation stalled
    before In2 opened.
  - `test_stage_11_escape_ways_held`: every R13 pad's escape way is free of other-net
    copper.

  Run them red. There is no route file yet.
- [ ] **Step 2: Rebuild the module.** Keep exactly the binding pieces in the spec's
  settled item 1, and drop or make negotiable the free ones.
  - The group is at least every net crossing the J7/U12/U13/U15 belt and the J3 escapes,
    plus the R13 escape placeholders.
  - `checks` are `plane_check` on (+5V, In2.Cu), (+3V3, In2.Cu) and (DGND, In1.Cu).
  - In2 is two-phase. First negotiate with `layers` excluding In2.Cu for the U8/U9
    inputs. If that stalls, open the named In2 area (`within`) to the inputs still
    contested only, then negotiate again.
- [ ] **Step 3: Route, then tune.** Run `route 11`. Up to 5 tuning runs are allowed, each
  recorded in the report with its constants, rounds, contested cells and hotspots. Then
  fix the constants in the module.
- [ ] **Step 4: Branch on the result.**
  - **If converged:** run stage tests 02–11, the judge in partial mode (exit 0; N-4,
    K-33, K-2 and B-13-ALL PASS), DRC (24 silk + unconnected on incomplete nets), the
    escape probe (0 pads walled), the fanprobe (FAN_RTN routes to NT2.1), two byte-identical builds, and the full suite.
    Measure every remaining plane neck < 2.5 mm by location.
  - **If not:** stop. Do not commit stage 11. Report `blockers` and `hard_blocked` by net
    and origin, as the input to N6.
- [ ] **Step 5: Commit (when converged).** Write the report
  `.superpowers/sdd/2026-11-22-breakout-routing/task-R12-report.md`, rewritten for the
  final state, with the router's round log, the metrics and R13's downstream costs.

### Task N6 (only if N5 does not converge): phase 2, the named earlier nets

**Files:**
- Modify: the stage modules that own the nets N5's `blockers` names, and s11.

**Interfaces:**
- Consumes: N5's failure report.

- [ ] **Step 1: Check eligibility.** Split the blockers using the spec's settled item 4.
  If any blocker is a hand-built or specially constrained piece (stage 9's bank and In1
  branches, the NI island, stage 10's USB pair, K-24's comparator outputs, U55's S-5
  fan-out, stage 8's K-23 dividers), stop. The controller goes to the user.
- [ ] **Step 2: Re-open the eligible nets.** Remove them from their stage's route and add
  them to stage 11's group as connections from their own terminals. They keep their
  stage's `kwargs` (layers, avoid, within, via_avoid).
  - The builder chooses which route file their copper lives in, and says why.
  - Their stage's tests and due judge items must still pass (for example G-10's corridor,
    K-4 and N-13).
- [ ] **Step 3: Re-run N5's steps 3 and 4.** Name each re-opened net in the plan's Notes
  and in the report.
- [ ] **Step 4: Commit (when converged).**
