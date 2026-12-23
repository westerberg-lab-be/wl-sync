"""The GPIO map written on the pi-interface sheet, against wl_sync/pins.py and the sheet's own wiring."""
import json
import re
from pathlib import Path

import pytest

from wl_sync import pins

REPO = Path(__file__).parents[2]
SHEET = REPO / "hardware" / "breakout" / "sheets" / "pi-interface.kicad_sch"
CONTRACT = REPO / "hardware" / "breakout" / "netlist-contract.json"
# What the note says of each name in the breakout profile
WORDS = {"evt_strobe": "Event strobe", "barcode_out": "Barcode", "pd1_comp": "Photodiode comparators",
         "pd2_comp": "Photodiode comparators", "rwd_cmd": "Reward commanded", "rwd_dlvr": "Reward delivered",
         "stim_trig": "Stim trigger", "acc_trig": "Accelerometer", "cam_frame_eye": "Eye camera frame time",
         "cam_frame_beh": "Behavior camera frame time"} | {f"evt_d{i}": "Event code data" for i in range(16)}
UNCAPTURED = {18: ("Reward witness", "RWD_WIT_PI", "12"), 19: ("Juicer status", "JUICER_STATUS_PI", "35")}


def _rows(text: str) -> dict[int, str]:
    out: dict[int, str] = {}
    for spec, _dir, what in re.findall(r'\(text "  (\d+(?:-\d+|(?:, \d+)*))\s+(in|out|--)\s+([^"]*)"', text):
        lo_hi = [int(x) for x in re.findall(r"\d+", spec)]
        for n in range(lo_hi[0], lo_hi[1] + 1) if "-" in spec else lo_hi:
            assert n not in out, f"GPIO{n} is listed twice"
            out[n] = what
    return out


def _check(text: str) -> None:
    rows = _rows(text)
    assert set(rows) == set(range(28)), f"GPIOs missing from the note: {sorted(set(range(28)) - set(rows))}"
    for name, pin in pins.BREAKOUT.gpio_map.items():
        assert WORDS[name] in rows[pin], f"GPIO{pin} is {name} in pins.py, and the sheet says {rows[pin]!r}"
    assert set(pins.BREAKOUT.spare_pins) == set(UNCAPTURED)
    nets = json.loads(CONTRACT.read_text())["nets"]
    for pin, (what, net, j7) in UNCAPTURED.items():
        assert what in rows[pin] and "does not capture" in rows[pin], f"GPIO{pin}: the sheet says {rows[pin]!r}"
        assert ("J7", j7) in {tuple(x[:2]) for x in nets[net]}, f"{net} is not on J7.{j7}"


def test_sheet_gpio_map():
    _check(SHEET.read_text())


@pytest.mark.parametrize("was,now,match", [
    (r"Juicer status, a serial line\. Wired; the recorder does not capture it", "spare", "GPIO19: the sheet says"),
    (r"  26        in", "  26, 27    in", "GPIO27 is listed twice"),
    (r"  22        in    Reward commanded", "  22        in    Reward delivered", "GPIO22 is rwd_cmd"),
    (r"  24        in", "  24        no", "missing from the note")])
def test_sheet_gpio_map_fires(was, now, match):
    text = SHEET.read_text()
    bad = re.sub(was, now, text)
    assert bad != text
    with pytest.raises(AssertionError, match=match):
        _check(bad)
