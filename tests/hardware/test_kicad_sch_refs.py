"""Sch.ref_window and Sch.burn_refs (rev B three-sided plan, Task 2 Step 3)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "hardware" / "gen"))
from kicad_sch import Sch  # noqa: E402


def _sch(**start) -> Sch:
    return Sch(project="t", instance_path_prefix="/x", ref_start=start or None)


def test_ref_window_restores_counters():
    s = _sch(R=10, C=5)
    assert s.next_ref("R") == "R11"
    with s.ref_window({"R": 265, "U": 76}):
        assert s.next_ref("R") == "R266"
        assert s.next_ref("R") == "R267"
        assert s.next_ref("U") == "U77"
        assert s.next_ref("C") == "C6"  # prefixes not in the window are untouched
    assert s.next_ref("R") == "R12"  # restored to 11, not 267
    assert s.next_ref("U") == "U1"   # U had no counter before; it has none again
    assert s.next_ref("C") == "C7"


def test_ref_window_restores_on_exception():
    s = _sch(R=10)
    with pytest.raises(RuntimeError):
        with s.ref_window({"R": 99}):
            s.next_ref("R")
            raise RuntimeError
    assert s.next_ref("R") == "R11"


def test_burn_refs_consumes_and_keeps_survivors():
    s = _sch(R=10, J=18)
    s.burn_refs({"R": 3, "J": 1})
    assert s.next_ref("R") == "R14"
    assert s.next_ref("J") == "J20"
    s.burn_refs({})
    assert s.next_ref("R") == "R15"
