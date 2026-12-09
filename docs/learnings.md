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
logger on `negotiate()` before a long run.

**Run the driver, not a harness and then the driver.** The search is deterministic, so a
scratch harness that mirrors `route()` costs a full second run once it passes. On a loaded
machine (load average about 300 on 2026-12-08) that is hours. Use the harness only to try
one piece in isolation. Then run `route_breakout.py route N` itself: a failed run leaves its
partial result in `build/`.
