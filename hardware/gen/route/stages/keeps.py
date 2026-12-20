"""Keep-out areas that more than one stage holds (task 11 batch 2, fix round 1). Stage 6's
camera syncs and stage 7's frame clamps both keep out of ruling 112's clamp-chain box; it
lived in stage 7's module, so stage 6 imported stage 7, and a change there could shift stage
6's copper with nothing in stage 6 changed. Here neither stage owns it.

Not a stage module: the driver loads only sNN_<name>.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import check_breakout_placement as chk  # noqa: E402
import placed  # noqa: E402

FB = ("F.Cu", "B.Cu")


def chain_box():
    """Ruling 112 (controller ruling R23): the input clamps' rows and their buffers (the
    placement check's INPUT_CHAINS, rows by ruling 111), from J3's courtyard south to the
    buffers', across the rows' whole extent, as their courtyards stand on the placed board.
    The frame clamps (CLAMPS) keep out of it on both outer layers: run straight through it, as
    they did, each of the 19 inputs' diode-to-resistor links had to cross both of them by a
    via beside its diode, and the clamp trial laid 51 of 57 (57 with them left out)."""
    from hardware.gen.route.search import rect_area
    ch = chk.INPUT_CHAINS["input clamps"]
    refs = [r for st in ch["stages"] for r in chk.ORDERED_GROUPS[st]["parts"]]
    cs = [placed.footprint(r).crtyd for r in refs + list(ch["served"])]
    j3 = placed.footprint("J3").crtyd
    return [rect_area(min(c[0] for c in cs), j3[3], max(c[2] for c in cs),
                      max(c[3] for c in cs), FB)]
