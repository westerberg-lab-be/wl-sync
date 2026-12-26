"""The probes' sync input's copper (task 5l, ruling 201): recorded, laid at the head of stage 10 beside hub2.py.

Board frame, mm, y down. From J63 pin 1 (the panel BNC's header) to R416, and from R416 round J36's front row to its
pin 48 (P0.7). L1 only, 0.25 mm, no via and no hole, so no plane, pour or supply way changes. Both tracks keep N-13's
0.6 mm to every other net. arrangement() fails if a part has moved.

Not a stage module: the driver loads only sNN_<name>.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub2  # noqa: E402

COMPLETE = ["PROBE_SYNC_IN", "PROBE_SYNC_NI"]
# net: ([(layer, width, points)], [via]), as hub2.PIECES
PIECES: dict[str, tuple] = {
    "PROBE_SYNC_IN": ([(hub2.F, 0.25, [(308.475, 8.55), (310.35, 8.55), (312.425, 10.625), (312.425, 11.0)])], []),
    "PROBE_SYNC_NI": ([(hub2.F, 0.25, [(314.075, 11.0), (316.9, 13.825), (316.9, 29.55), (314.9, 31.55)])], []),
}


def fixed() -> list[dict]:
    arrangement()
    return [{"track": {"net": net, "layer": la, "width": w, "pts": [list(q) for q in pts]}}
            for net, (tracks, _vias) in PIECES.items() for la, w, pts in tracks]


def arrangement() -> None:
    bad = hub2.loose_ends(PIECES)
    assert not bad, f"probe_sync: a part has moved: these ends stand on nothing: {bad}"
