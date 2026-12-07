"""The board's GPIO allocation, in one place.

Transcribed from spec Sec.4's own table. A bare pin number at a call site survives a
board change silently, which is this project's named recurring failure -- right about
the model, wrong about the board.

TWO LAYERS, and only one of them is per board (2026-12-06, the user: "Yes, now").

  * THE ALLOCATION IS FIXED, on every board this recorder runs on: event-code data on
    GPIO0-15 with the strobe on 16 (the PIO program hard-codes `in pins, 16`), the
    barcode on 17, and edge capture on EDGE_PINS, 20-27. Capture and PIO never change
    with the board.
  * THE NAMES ARE THE BOARD'S. A `BoardProfile` names the edge slots, or leaves a slot it
    does not wire unnamed; it may do nothing else. The chosen profile's map is what every
    segment header's `gpio_map` records, so a log says which names it was written under
    and no header field was added for the board.

The breakout (hardware/breakout) is the default and is the map this module has always
had, byte for byte. The second board is wl-touchtrain's cage-side kiosk:
wl-touchtrain docs/superpowers/specs/2026-12-06-wl-touchtrain-kiosk-design.md §6.2. See
docs/boards.md.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

CODE_DATA_BASE = 0
CODE_DATA_COUNT = 16
CODE_STROBE_PIN = 16
BARCODE_PIN = 17

# Individually-captured input transitions: everything above the contiguous capture
# window. GPIO18/19 are spare here. The same on every board: a profile names these pins, it
# does not choose them. (The rev-B breakout, 2026-12-07, wires GPIO18 to the reward
# witness from J5B, ruling R15; capturing it is a separate change, so 18 stays spare in
# this table until then.)
EDGE_PINS: tuple[int, ...] = (20, 21, 22, 23, 24, 25, 26, 27)

# Every pin the recorder drives or captures, on every board. rp1/backend.py sizes the
# GPIO bank it accepts from this, so the board does not change which chip is accepted.
ALLOCATED_PINS: tuple[int, ...] = (
    *range(CODE_DATA_BASE, CODE_DATA_BASE + CODE_DATA_COUNT),
    CODE_STROBE_PIN,
    BARCODE_PIN,
    *EDGE_PINS,
)

# The names the recorder itself gives the fixed pins. Every profile carries all of them,
# on exactly these pins: wl-preproc decodes code words by these names, and a board that
# renamed a code bit would put it under a name nothing reads.
FIXED_SLOTS: dict[str, int] = {
    **{f"evt_d{i}": CODE_DATA_BASE + i for i in range(CODE_DATA_COUNT)},
    "evt_strobe": CODE_STROBE_PIN,
    "barcode_out": BARCODE_PIN,
}

# The names that mean "a camera's exposure strobe": FALLING edges are frame times
# (wl_sync.service.frame_times). A board names the ones it wires.
FRAME_TIME_NAMES: tuple[str, ...] = ("cam_frame_eye", "cam_frame_beh")

# Pins in a Raspberry Pi's GPIO0-27 bank.
_BANK = range(28)

# A slot name: lower-case, starting with a letter. The header is JSON and wl-preproc
# reads these as keys, so a name with spaces or capitals is a typo to refuse at start.
_NAME = re.compile(r"[a-z][a-z0-9_]*")


class BoardProfileError(ValueError):
    """A board profile that breaks the fixed allocation, or a board nobody defined."""


def frame_time_gpio(gpio_map: Mapping[str, int]) -> dict[str, int]:
    """The camera frame-time lines a map names, name -> GPIO, in the map's order.

    Takes a profile's map or a segment header's, so a reader of a log finds the
    cameras under the names the log was written with."""
    return {name: pin for name, pin in gpio_map.items() if name in FRAME_TIME_NAMES}


def _pairs(slots: object, where: str) -> tuple[tuple[str, int], ...]:
    """`slots` as a tuple of 2-tuples, or BoardProfileError: a malformed slot is a profile
    fault like any other, not a TypeError or ValueError from unpacking it."""
    if isinstance(slots, (str, bytes, Mapping)) or not isinstance(slots, Iterable):
        raise BoardProfileError(
            f"{where}: slots must be (name, GPIO) pairs, not {type(slots).__name__}"
        )
    pairs = []
    for pair in slots:
        if isinstance(pair, (str, bytes)) or not isinstance(pair, Iterable):
            raise BoardProfileError(f"{where}: slot {pair!r} is not a (name, GPIO) pair")
        pair = tuple(pair)
        if len(pair) != 2:
            raise BoardProfileError(f"{where}: slot {pair!r} is not a (name, GPIO) pair")
        pairs.append(pair)
    return tuple(pairs)


@dataclass(frozen=True)
class BoardProfile:
    """One board's names for the fixed allocation, checked when it is made.

    `slots` is (name, GPIO) pairs, in the order the header writes them. Pairs rather than
    a dict so that a name given twice is seen and refused rather than silently kept once.

    THE RULES, each refused with BoardProfileError:
      * every name is a plain lower-case identifier, given once;
      * every pin is an int in ALLOCATED_PINS: never a spare (18, 19), never off the bank;
      * no two names share a pin;
      * FIXED_SLOTS are all present, each on its own pin, so the code window, strobe and
        barcode are the same on every board;
      * so anything else names one of EDGE_PINS, and an edge pin may be left unnamed.
    """

    name: str
    slots: tuple[tuple[str, int], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not _NAME.fullmatch(self.name):
            raise BoardProfileError(
                f"board name {self.name!r} must be a lower-case identifier"
            )
        where = f"board {self.name!r}"
        object.__setattr__(self, "slots", _pairs(self.slots, where))
        by_name: dict[str, int] = {}
        by_pin: dict[int, str] = {}
        for slot, pin in self.slots:
            if not isinstance(slot, str) or not _NAME.fullmatch(slot):
                raise BoardProfileError(
                    f"{where}: slot name {slot!r} must be a lower-case identifier"
                )
            if slot in by_name:
                raise BoardProfileError(f"{where}: {slot!r} is given twice")
            if type(pin) is not int:
                raise BoardProfileError(
                    f"{where}: {slot!r} -> {pin!r} is not a GPIO number"
                )
            if pin not in ALLOCATED_PINS:
                raise BoardProfileError(
                    f"{where}: {slot!r} is on GPIO{pin}, which the recorder does not "
                    f"capture; names go on GPIO0-17 as fixed, or on an edge pin "
                    f"(GPIO{EDGE_PINS[0]}-{EDGE_PINS[-1]})"
                )
            if pin in by_pin:
                raise BoardProfileError(
                    f"{where}: GPIO{pin} is named both {by_pin[pin]!r} and {slot!r}"
                )
            by_name[slot] = pin
            by_pin[pin] = slot
        for slot, pin in FIXED_SLOTS.items():
            if by_name.get(slot) != pin:
                raise BoardProfileError(
                    f"{where}: {slot} must be on GPIO{pin} on every board "
                    f"(found {'nothing' if slot not in by_name else f'GPIO{by_name[slot]}'})"
                )

    @property
    def gpio_map(self) -> dict[str, int]:
        """The map every segment header records: a fresh dict, in slot order."""
        return dict(self.slots)

    @property
    def unnamed_edge_pins(self) -> tuple[int, ...]:
        """Edge pins this board leaves unnamed. Still captured: an edge on one is recorded
        under its GPIO number, so a stray wire is seen rather than lost."""
        named = {pin for _, pin in self.slots}
        return tuple(pin for pin in EDGE_PINS if pin not in named)

    @property
    def spare_pins(self) -> tuple[int, ...]:
        """What the board leaves free in GPIO0-27, and nothing captures. The bench's
        stamp-machine controls claim one of these: claiming an allocated pin would take it
        from its owner (the check at wl_sync/rp1/backend.py:456-463). An unnamed edge pin
        is not spare, because edge capture still holds it."""
        named = {pin for _, pin in self.slots}
        return tuple(pin for pin in _BANK if pin not in named and pin not in EDGE_PINS)

    @property
    def frame_time_gpio(self) -> dict[str, int]:
        return frame_time_gpio(self.gpio_map)


def _profile(name: str, mapping: Mapping[str, int] | Iterable[tuple[str, int]]) -> BoardProfile:
    pairs = mapping.items() if isinstance(mapping, Mapping) else mapping
    return BoardProfile(name, tuple(pairs))


# Camera frame-time inputs, one exposure strobe per camera group. These were spare
# until 2026-08-16; the cameras free-run, so this box records when they exposed rather
# than telling them when to. See hardware/breakout/frame-time-inputs.md. The breakout's.
FRAME_TIME_GPIO = {"cam_frame_eye": 26, "cam_frame_beh": 27}

BREAKOUT = _profile("breakout", {
    **FIXED_SLOTS,
    # Spec Sec.4's table, rows 20-25. The netlist-checked primary source is
    # hardware/gen/gen_breakout_pi_interface.py's GPIO_PIN_SPEC, which carries these in
    # this order; the transposition risk here is silent (swapping pd1/pd2, rwd_cmd/
    # rwd_dlvr or stim_trig/acc_trig changes no pin COUNT and no test that checks
    # membership), so tests/test_pins.py asserts the whole dict rather than the keys.
    "pd1_comp": 20,
    "pd2_comp": 21,
    "rwd_cmd": 22,
    "rwd_dlvr": 23,
    "stim_trig": 24,
    "acc_trig": 25,
    **FRAME_TIME_GPIO,
})

# wl-touchtrain's kiosk carrier (its spec §6.2, approved by the PI). 24 and 25 carry the
# lick sensor and the scale ADC's data-ready; pd2_comp (21) and cam_frame_eye (26) are
# unwired spares on that carrier, so they have no name here (wl-touchtrain, 2026-12-06).
KIOSK = _profile("kiosk", {
    **FIXED_SLOTS,
    "pd1_comp": 20,
    "rwd_cmd": 22,
    "rwd_dlvr": 23,
    "lick": 24,
    "scale_drdy": 25,
    "cam_frame_beh": 27,
})

BOARDS: dict[str, BoardProfile] = {profile.name: profile for profile in (BREAKOUT, KIOSK)}

# What the deployed unit runs, with no flag: the breakout.
DEFAULT_BOARD = BREAKOUT.name


def board_profile(name: str) -> BoardProfile:
    """The profile called `name`, or BoardProfileError naming the boards there are."""
    try:
        return BOARDS[name]
    except (KeyError, TypeError):
        raise BoardProfileError(
            f"unknown board {name!r}; the boards are {', '.join(sorted(BOARDS))}"
        ) from None


# THE DEFAULT BOARD'S, under the names this module has always exported. wl-phantom pins
# wl-sync and reads GPIO_MAP and EDGE_PINS by name (its wl_phantom/lines.py and fake.py),
# so these stay importable and equal to the breakout's.
GPIO_MAP: dict[str, int] = BREAKOUT.gpio_map
SPARE_PINS: tuple[int, ...] = BREAKOUT.spare_pins
