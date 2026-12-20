"""kicad_sch._find_balanced is string-aware (Task 5f (a)): parentheses inside a quoted string
never change nesting depth. The real case is KiCad 10.0.5's stock TPS65131RGE, whose Description
ends `1950mA typ),), 2.7-5.5V`."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "hardware" / "gen"))
from kicad_sch import _find_balanced  # noqa: E402


def _old_find_balanced(text: str, start: int) -> str:
    """The algorithm before Task 5f, kept as the control: it counts every paren."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    raise AssertionError("unbalanced parens")


# (block, why it is hard). Each is followed by trailing text the scan must not reach.
CASES = {
    "stray closers": '(symbol "X" (property "Description" "1950mA typ),), 2.7-5.5V") (pin 1))',
    "stray opener": '(symbol "X" (property "Description" "a ( b") (pin 1))',
    "escaped quote then paren": r'(symbol "X" (property "Description" "say \") now") (pin 1))',
    "escaped backslash then closing quote": '(symbol "X" (property "D" "ends with \\\\") (pin 1))',
}


@pytest.mark.parametrize("name", CASES)
def test_find_balanced_is_string_aware(name):
    block = CASES[name]
    assert _find_balanced(block + " (tail)", 0) == block


@pytest.mark.parametrize("name", ["stray closers", "stray opener", "escaped quote then paren"])
def test_the_old_scan_cut_wrong(name):
    """The control: the old algorithm on the same input does not return the whole block."""
    block = CASES[name]
    try:
        got = _old_find_balanced(block + " (tail)", 0)
    except AssertionError:
        return  # failed loudly, also wrong
    assert got != block


def test_unbalanced_still_raises():
    with pytest.raises(AssertionError):
        _find_balanced('(a "b)"', 0)
