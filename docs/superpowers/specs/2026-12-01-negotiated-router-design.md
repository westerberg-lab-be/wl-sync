# Negotiated rip-up and reroute for the breakout router: design

Date: 2026-12-01. Branch `breakout-routing` (base c4e9b36). The decision is the user's, of
2026-12-01, after stage 11 failed to converge: "Upgrade the router". The scope is also the
user's: "See if the Stage 11 only fix works, if not, apply to lower stages".

## Intent and why

The engine in `hardware/gen/route/` is a grid A*. It routes one connection at a time, and
every net already laid is a hard wall to the next. Stage 11 (task R12, the remaining
digital nets) breaks on that. Two groups of nets cross the same belt round J7, U12, U13 and
U15:

- the 20 inputs from U5–U7 to U8–U10;
- the 22 outputs to J7.

Whichever group goes first takes the room the other needs. Two implementers tried for
about 60 hours: orders, keeps, reserved ways, an In2.Cu crossing, a repair loop. Every
fix moved the failures elsewhere. The last full route (local branch
`r12-stage11-wip`, 477423e) left:

- RWD_DLVR unrouted;
- 8 pads walled off (C27.2, R220.1, U15.1, U15.4–8);
- six plane necks of 0.8–1.9 mm on +5V, +3V3 and DGND, against the 2.0 mm floor.

The user wants AI-driven board layout they can rely on, on this board and on later ones
(wl-shook, wl-juicer). They chose to give the router the standard cure for this failure
over moving U12/U13 or hand-building the crossing. That cure is negotiated congestion:
nets may overlap while they search, contested space grows dearer each round, and nets
re-route until none need the same space. They accepted that it takes several days,
because it should help every later board.

## Goals

1. **Stage 11 converges.** That means all of the following hold at once, as R12's brief,
   the ledger's R12 rulings and the fix ruling of 2026-11-30 require:
   - every stage-11 net is routed;
   - the escape probe walls off no pad;
   - no plane piece of `NECK_PIECE_MM2` (5 mm²) or more sits behind a neck under 2.0 mm
     on +5V, +3V3 or DGND, measured as the judge measures;
   - R13's sites and ways, stage 10's PROTECT_WAYS, stage 9's sites and NO_VIA, and
     C99.2's north end are all held;
   - the judge in partial mode exits 0 with N-4, K-33, K-2 and B-13-ALL PASS;
   - DRC gives only the accepted classes;
   - stage tests 02–11 and the full suite pass;
   - two builds are byte-identical.
2. **A general capability.** It lives in the engine (`search.py`, plus a new module), not
   in stage 11's code. Any stage, and later boards' routers, can call it.
3. **Deterministic.** The same inputs give the same copper, byte for byte. No randomness,
   no wall-clock limits that change results, ties broken by a stated order.

## Non-goals

- Re-routing stages 2–10 in the first phase. Their copper stays exactly as reviewed. See
  "Escalation" for when that changes.
- Moving parts. The user declined that for this problem.
- Replacing the A* search itself, or the grid, rules or clearance model. Negotiation sits
  on top of them.
- Speed for its own sake. A stage-11 run of up to about 2 hours is acceptable. A normal
  run now takes about 5 minutes.

## Anti-goals: what would make it a failure even if it "works"

- Convergence bought by loosening a check: a floor lowered, a keep shrunk, a test
  allowance added.
- Results that depend on luck. Two runs differ, or a tiny input change flips success,
  and nobody can say why.
- Earlier stages' reviewed copper changed silently.
- A capability so tied to stage 11 that the next board can't use it.

## Constraints

- Rules are read at run time from `.kicad_dru`/`.kicad_pro` (`rules.py`). Clearances come
  from `Grid.masks`, which turns each object's distance field into blocked cells per net.
  Negotiation must not create a second, looser clearance model.
- Route files and `built.json` stamps: hashes over placement and rules, copper digests,
  and a refusal of hand edits.
- Zones are filled only by `zone_fill.fill_zones`. Necks are measured by the judge's
  erosion (`plane_necks.py` on the WIP branch).
- The commit attribution lines and the ledger rules stand (`progress.md`).

## Approaches

1. **Negotiated congestion on the existing grid A* (chosen).** This is PathFinder
   (McMurchie and Ebeling, 1995), the method FPGA routers and most PCB autorouters use.
   - The nets in a negotiation group are routed allowing overlap with each other. Each
     cell's cost is `(base + history) × present`.
   - After each round, cells that two or more group nets claim become dearer
     (`present` grows within the round, `history` across rounds).
   - The nets crossing contested cells are ripped up and re-routed, until no cell is
     shared.
   - Plane necks join the same loop as a second kind of congestion. A neck under the
     floor raises the history cost of vias and In2.Cu cells round it, for the nets whose
     copper made it.
   - It reuses everything the engine has and keeps the rules model. It is general.
2. **A global formulation (ILP or SAT over channels), then detailed routing.** It is
   exact in principle, but needs a channel abstraction the engine doesn't have. It is
   slow at this size on a 0.05 mm grid, and a second model of clearance would drift from
   the rules. Rejected.
3. **External routers** (Quilter, DeepPCB). The bake-off ran them, and both failed the
   judge (N-13, pours, K-4). DeepPCB has no academic discount. Rejected.

Placement moves and hand-built crossings were the other options the user declined.

## The design

### The negotiation group
- A stage hands `negotiate()` a list of connections to route together. Each connection
  has its terminals, layers, width, costs, avoid and within areas, and via_avoid. That
  is the same argument set as `route_connection`.
- Everything not in the group is hard, exactly as now:
  - earlier stages' copper;
  - copper this stage laid before the group;
  - pads, keeps, holes, edges.
- In stage 11, the group is at least every net that crosses the J7, U12, U13 and U15 belt
  and the J3 escapes. The builder may make the whole stage one group if runtime allows.

### Soft obstacles
- `Grid` gains the idea of group copper: objects tagged with the group's round.
- `Grid.masks` keeps computing hard blocks from non-group objects only.
- A new per-layer cost array counts, for each cell, how many other group nets' copper
  would forbid this net's track centre there. The same goes for via centres. It uses the
  same distance fields and the same `rules.clearance` thresholds, so a clean result is
  exactly as legal as a hard-wall result.

### Cost
- Step cost: `length × layer_mult × (1 + history[c]) × (1 + p_fac × occupancy[c])`.
- Via cost is the same form on the via array.
- `p_fac` starts low and grows each round, by a factor of about 1.5–2.
- `history[c]` grows by a fixed step for each round a cell stays contested.
- The A* heuristic stays admissible: the minimum multiplier is 1.

### Rounds
- Round 0 routes every group connection with soft overlap allowed.
- Each later round rips up and re-routes only the connections that touch a contested
  cell, in a fixed order: the stage's stated order, then net name.
- The loop stops in one of three ways:
  - it converges: no contested cell, and the plane check passes;
  - it reaches a round limit (stage-set; 40 is a starting point);
  - it stalls: no fall in contested cells for some number of rounds.

### Planes in the loop
- After a round with no contested cells, the plane check runs: fill, erode, and the
  judge's floor.
- Each neck under 2.0 mm names its location. The vias and In2.Cu cells within a radius of
  it gain history cost for the nets whose copper lies there, and those nets are ripped
  up.
- The loop continues. Convergence needs both kinds of congestion clear.

### Reporting
- Each round logs: contested cells, nets ripped, the plane necks, and total vias and
  length.
- On failure it names the cells still contested and the nets that hold them. It also
  names the hard (non-group) copper that walls them in, by net and stage. That copper is
  the input to escalation.

### Determinism
- Fixed orders everywhere.
- Floating-point cost ties are broken by insertion order, as `_astar` does now.
- No time-based stops. Only round and pop counts stop a search.

## Escalation: "if not, apply to lower stages"

Phase 1 negotiates within stage 11 only. If it fails to converge, the failure report names
the earlier-stage nets whose copper walls the contested cells.

Phase 2 adds exactly those nets, re-routed from their own stage's terminals, to stage 11's
negotiation group. Their copper moves into stage 11's route file, or stays in their own
stage's file, re-routed; the builder decides which, and says why. Constraints:

- Each re-opened net must still pass its own stage's checks: its stage test and its due
  judge items, for example G-10's corridor for split crossings, K-4 and N-13.
- Every earlier stage test must still pass.
- The re-opened nets are listed in the plan's Notes and the ledger, and the review covers
  them as changed copper.
- Phase 2 widens only as far as the failure report points. It never re-routes a whole
  earlier stage wholesale.

## Testing

- **Synthetic benchmark first.** A small board where sequential A* fails for every
  order, and negotiation must succeed. Two crossing bundles in a channel that fits them
  only if they interleave is the classic case. It also needs a case negotiation must
  correctly report as impossible.
- **Equivalence.** A group with no conflicts comes out identical to the sequential
  result, so stages that don't use negotiation are unchanged.
- **Legality.** Every converged result passes DRC with the project rules. Negotiated
  copper is never looser than hard-wall copper.
- **Determinism.** Two runs give byte-identical output.
- **Stage 11.** Goal 1's whole list.

## Settled after the builder check (the controller's calls, 2026-12-01)

1. **What in the stage-11 work in progress binds, and what may go.**
   - **Binding:** whatever traces to a ruling or a constraint. That is:
     - R13's sites and ways;
     - stage 10's PROTECT_WAYS;
     - stage 9's sites and NO_VIA;
     - C99.2's north end;
     - the J3 field and the +5V hole;
     - the named In2 area for U8/U9's inputs;
     - the 0.2 mm site clearance;
     - the K-33 pair construction, which meets legs ≤ 10 mm within 1.0 mm;
     - N-13 and the limits of U11's exemption.
   - **Free:** everything else in the WIP is scaffolding the earlier implementers built
     round the sequential engine. It may be dropped, or its connections made negotiable:
     - `out_field`, `j7_b_keep`, `shared_keeps`, `fan_lanes`, the LED-side `lanes()`,
       `CANYON_KEEPS`, `NORTH_BAND`, `tpc_keep`;
     - the trial-found `PROTECT` and `PROTECT_LATE`;
     - the F.Cu/B.Cu split of inputs and outputs;
     - hand-drawn fixed() pieces such as `buffer_fans`, `out_fan`, the join lanes,
       `TPC_PLAN` and `u10_inputs`.
   - Dropping these is not "a keep shrunk" in the anti-goal's sense. That phrase means a
     check or a ruling loosened to pass.
   - Stage 11's own fixed via clusters belong in the group where they cause necks.
2. **Walled pads are a third kind of congestion.**
   - Each R13 pad's escape is added to the group as a placeholder connection, negotiated
     like a net: an F.Cu stub to a via site inside its own plane's fill, at most 5 mm, as
     the probe defines it today.
   - The ways it finds are emitted as binding R13 ways, like the WIP's `R13_WAYS`, with
     the stage's sites test holding them.
   - Convergence needs all three clear: no contested cell, no plane neck under the floor,
     and every placeholder escape routed.
   - The escape probe also runs after convergence, as a check.
3. **In2 "only if needed" keeps two phases, as ruled.**
   - Negotiate on the outer layers first.
   - Open the named In2 area only to the U8/U9 inputs still contested when that stalls,
     then negotiate again.
   - No other net uses that area. A cost premium alone is not the ruling.
4. **When phase 1 has failed, and what phase 2 may re-open.**
   - Phase 1 has failed when the loop stalls with the constants fixed after tuning, and
     the failure report names hard earlier-stage copper walling the contested cells.
     Tuning is bounded:
     - constants are tuned on the synthetic benchmark;
     - then at most five tuning runs on stage 11, each recorded;
     - then they are fixed.
   - The user's "if not, apply to lower stages" is the approval for phase 2. No further
     question is needed for single engine-routed nets.
   - **Not eligible for re-opening:** hand-built or specially constrained pieces. These
     are stage 9's bank construction and its In1 branches, the NI island, stage 10's USB
     pair, stage 10's comparator outputs under K-24's reading, U55's S-5 fan-out, and
     stage 8's K-23 dividers.
   - If the failure report names one of those, the controller goes back to the user.

## What's left to the builder

- The data structures for soft occupancy (cached distance fields per group object,
  incremental updates on rip-up).
- The constants (`p_fac` growth, history step, round limit, stall rule), tuned on the
  benchmark and on stage 11, then fixed and recorded.
- How to group stage 11's nets, within "at least the belt and J3".
- Whether stage 11's existing WIP module (r12-stage11-wip) is the starting point. It
  probably is: its keeps, ways, In2 crossing area and plane check are all still wanted.
- The speed work needed to keep a run within about 2 hours.
