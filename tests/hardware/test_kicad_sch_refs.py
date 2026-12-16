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


# --- DualBncAllocator.place_port(ref=) (rev B three-sided plan, Task 3 Step 3) --------------

from bnc_dual import DualBncAllocator  # noqa: E402


class _FakeSch:
    """Just enough of Sch for place_port: a J counter, `place`, `body` and `values`."""

    def __init__(self, j=57):
        self.j = j
        self.body: list[str] = []
        self.values: dict[str, str] = {}
        self.placed: list[tuple[str, int]] = []

    def next_ref(self, prefix):
        assert prefix == "J"
        self.j += 1
        return f"J{self.j}"

    def place(self, lib, sym, ref, value, x, y, unit=1, footprint=""):
        self.body.append(f'(symbol (property "Value" "{value}"))')
        self.placed.append((ref, unit))
        return {"1": object(), "2": object(), "3": object(), "4": object()}


def test_bnc_allocator_explicit_ref_consumes_no_j():
    s = _FakeSch(j=57)
    a = DualBncAllocator()
    r1, _, _ = a.place_port(s, "one", 0, 0, ref="J58")
    r2, _, _ = a.place_port(s, "two", 0, 1)
    r3, _, _ = a.place_port(s, "three", 0, 2, ref="J59")
    r4, _, _ = a.place_port(s, "four", 0, 3)
    assert (r1, r2, r3, r4) == ("J58", "J58", "J59", "J59")
    assert s.placed == [("J58", 1), ("J58", 2), ("J59", 1), ("J59", 2)]
    assert s.j == 57, "an explicit-ref body must consume no next_ref('J'), on either port"
    assert a.bodies == ["J58", "J59"] and a.ports == 4 and a.spare_port is None
    assert s.values["J58"] == "Dual panel BNC: one | two"


def test_bnc_allocator_without_ref_still_consumes_j():
    """The control: the same four ports without ref= use up four J numbers and land on the
    first of each pair, so the test above fails if ref= silently fell back to this path."""
    s = _FakeSch(j=57)
    a = DualBncAllocator()
    refs = [a.place_port(s, str(i), 0, i)[0] for i in range(4)]
    assert refs == ["J58", "J58", "J60", "J60"] and s.j == 61


def test_bnc_allocator_rejects_a_ref_for_a_body_that_is_open_under_another():
    s = _FakeSch()
    a = DualBncAllocator()
    a.place_port(s, "one", 0, 0, ref="J58")
    with pytest.raises(AssertionError, match="is open"):
        a.place_port(s, "two", 0, 1, ref="J59")
