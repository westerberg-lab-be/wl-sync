# Lessons paid for in this repository

Each entry: what happened, what it cost, and what to do instead. Newest last.

## Routing the breakout board (rev B, task 11c, 2026-12-08)

**A rule can live in a test, not in the constraints.** Rev A's stage-12 test held the fan
pair to crossing the camera-sync lanes square (`CROSS_TOL_DEG`). The rule is the user's
decision of 2026-11-29, recorded only in the routing brief's "Closed during routing" list,
not in `constraints.md`. The first rev-B fan probe found a way that crossed the lanes at 45
degrees, and the probe had to be redesigned and run again. Before re-planning a stage, read
its rev-A acceptance test and trace every assertion to its source.

**Reordering does not route nets that cross, and negotiating did not either.** The clamp
ends (each input's pin, pulldown, series resistor and diode) cross one another on rev B.
Laid one at a time, every order tried left one to four of the 57 connections walled. The
group's failures-first retry (`group()`) re-runs the whole group, at about ten minutes a
round under load, and each retry walled a different set. PathFinder (`negotiate.py`, task
N3) had not converged after about 130 rounds and 5.5 hours. It also logs nothing while it
runs, so there was no contested-cell count to watch. Before running either on a crossing
group, count the crossings the placement forces: by comparing the order of the pins along
one end with the order of the series resistors and diodes along the other. Put a round
logger on `negotiate()` before a long run. The cure was the placement: see the next entry.

**Run the driver, not a harness and then the driver.** The search is deterministic, so a
scratch harness that mirrors `route()` costs a full second run once it passes. On a loaded
machine (load average about 300 on 2026-12-08) that is hours. Use the harness only to try
one piece in isolation. Then run `route_breakout.py route N` itself: a failed run leaves its
partial result in `build/`.

## Placement decides what crosses (rev B, task 11d, 2026-12-09)

**Forced crossings are a placement defect, not a routing problem.** Rev B's 19 input
clamps (series resistors `R5` to `R23`, diodes `D4` to `D22`) stood in the order of `J3`'s
pins, which pass 3 had placed them beside, while their nets run on to the input buffers'
pins (`U5` to `U7`) in another order. On the placed board that was 56 pairs of series
resistors and 52 pairs of diodes in the reverse order of the pins they serve. Three routers
failed on those nets: the engine's own sequential order and its failures-first retries,
KiCadRoutingTools (task 11), and 5.5 hours of `negotiate()` (task 11c). The user's ruling
(2026-12-09, controller ruling R21) was to reorder the parts, not to route harder.

What to do instead: when placing a repeated, ordered group (the parts of N identical
channels between two pin rows), put the parts in the order of the pins they serve along
the row, and leave the one unavoidable reorder to the end where layers are offered (here
`J3`'s escape field, where In2.Cu is). Check it before routing:
`check_breakout_placement.py` check 8 (`ORDERED_GROUPS`, `INPUT_CHAINS`) fails any two
parts of a declared group, or two inputs' chains, whose straight segments cross, and
`gen_breakout_pcb.order_groups()` and `place_chain()` put the groups in order. A new board's
repeated groups belong in `ORDERED_GROUPS` before its first route.

**One axis is not enough; check the whole chain in 2-D** (task 11d, ruling 111). The first
reorder put each clamp row in pin order along x, and the check (then 1-D) passed. The clamp
trial still walled 7 to 9 of the 57 connections. Two causes, both invisible to a 1-D order:
the inputs' pulldowns (`R239` to `R257`), a group nobody had declared, stood scrambled round
the buffers' pin rows; and the diodes stood at depths from y 10.75 to 25.75, so straight
segments to their pins crossed while their x order held. Check 8 now draws each part's straight
segment to the pin it serves, and each input's whole chain (pin, pulldown, diode, series
resistor), and fails any two that cross. `place_chain()` lays each stage out as one row in
pin order, so the chains cannot cross. When a channel has several parts, declare every one of
them and the order its net passes through them, before placing.
