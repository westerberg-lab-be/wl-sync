"""Stage 13 (task R13): the silkscreen (M-20) and the checks of routing-brief §7, §3 step 13. It
lays no copper: stage 12 completed every net.

THE SILKSCREEN is the generator's (gen_breakout_pcb.py: silk is placement, not copper, and the
driver's copper comes only from route files):
- PORT_LABELS, M-20: the panel's labels for the three ports whose use differs from their
  body's, J5B "RWD WITNESS" (front; "spare" until task 6b, 2026-12-07), J17B "CAM FRAME
  EYE" and J6B "CAM FRAME BEH" (back), behind their bodies (panel-elevations.md §4);
- LABEL_MOVED: the reference texts the routing tasks deferred to this pass, C25, J4, R101 and
  R142 out of the mounting holes' washer circles (task R0's review, M-3), and R70 and R71 each
  at its own part (Notes from R9).

DUE: the R13 row's column, "the judge without --complete-nets: exit 0 with --allow-not-checked
limited to what §7 names". As check IDs: every layer-2 check of the judge but the four §7
waives (G-1, K-23, K-35, N-10), whose settled clauses are due instead (G-1's pads, overlap and
holes; K-23's length and vias; K-35's joined; N-10's reached, every LED resistor joined to D3
on +5V: final review, Minor 10), and FIXED, which only a run against the unrouted placement
(--reference) judges. What stays NOT CHECKED is what the board cannot settle: G-1/hardware,
K-23/block, K-35/other-part and N-10/squares (a path through a pour). With every net complete,
a partial run judges all of it, as the full run does; the stage's test runs both, since only
the partial run reads this list (a full run has no DUE).
"""
from __future__ import annotations

STAGE = 13
NAME = "final"
WAIVED = ("G-1", "K-23", "K-35", "N-10")         # routing-brief §7
DUE = sorted(["G-10", "K-2", "K-4", "G-3", "G-4", "G-5", "G-6", "G-7", "G-16", "G-17", "G-18",
              "G-19", "G-20", "S-7", "X-6", "P-5", "P-8", "K-11", "N-16", "N-4", "N-1", "N-2",
              "B-13", "B-13-ALL", "B-16", "B-17", "B-18", "N-9", "K-33",
              "G-1/pads", "G-1/overlap", "G-1/holes", "K-23/length", "K-23/vias",
              "K-35/joined", "N-10/reached"])
COMPLETE = []


def nets(board_nets):
    return []


def zones() -> list[dict]:
    return []


def layers(net):
    return ("F.Cu", "B.Cu")


def order(nets):
    return []


def fixed() -> list[dict]:
    return []


def route(ctx) -> None:
    """Nothing to lay: every net is complete after stage 12."""
    return None
