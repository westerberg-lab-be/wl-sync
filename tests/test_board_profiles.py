"""Board profiles: one recorder, more than one board's names for its pins.

The breakout is the default and is today's map, byte for byte. The kiosk is the second
board: wl-touchtrain's docs/superpowers/specs/2026-12-06-wl-touchtrain-kiosk-design.md
§6.2, and its answer of 2026-12-06 on the names it drops. A profile may only rename the
edge slots or leave one unnamed; the code window, strobe, barcode and EDGE_PINS are the
same on every board.
"""

import datetime

import pytest

from wl_sync import cli, pins
from wl_sync.backend import FakeBackend
from wl_sync.cli import main, run
from wl_sync.log import BarcodeEmitted, Edge, SyncBoxLogHeader, read_log, write_log
from wl_sync.pins import (
    BOARDS,
    BREAKOUT,
    DEFAULT_BOARD,
    EDGE_PINS,
    GPIO_MAP,
    KIOSK,
    SPARE_PINS,
    BoardProfile,
    BoardProfileError,
    board_profile,
)
from wl_sync.segment import segment_name

UTC = datetime.timezone.utc

# Today's map, written out, so the default cannot drift with the code that builds it.
TODAYS_MAP = {
    **{f"evt_d{i}": i for i in range(16)},
    "evt_strobe": 16,
    "barcode_out": 17,
    "pd1_comp": 20,
    "pd2_comp": 21,
    "rwd_cmd": 22,
    "rwd_dlvr": 23,
    "stim_trig": 24,
    "acc_trig": 25,
    "cam_frame_eye": 26,
    "cam_frame_beh": 27,
}

# wl-touchtrain spec §6.2. pd2_comp (21) and cam_frame_eye (26) are unwired spares on the
# kiosk carrier and are dropped; 24 and 25 carry lick and scale_drdy.
KIOSK_MAP = {
    **{f"evt_d{i}": i for i in range(16)},
    "evt_strobe": 16,
    "barcode_out": 17,
    "pd1_comp": 20,
    "rwd_cmd": 22,
    "rwd_dlvr": 23,
    "lick": 24,
    "scale_drdy": 25,
    "cam_frame_beh": 27,
}


# --- The two profiles --------------------------------------------------------------


def test_the_default_board_is_the_breakout():
    assert DEFAULT_BOARD == "breakout"
    assert board_profile(DEFAULT_BOARD) is BREAKOUT


def test_the_breakout_profile_is_todays_map_exactly():
    """Equal AND in the same order: the header serialises the dict as given, so the
    deployed box's header stays byte for byte what it was."""
    assert BREAKOUT.gpio_map == TODAYS_MAP
    assert list(BREAKOUT.gpio_map.items()) == list(TODAYS_MAP.items())


def test_gpio_map_is_still_the_breakout_map():
    """wl-phantom imports wl_sync.pins.GPIO_MAP and EDGE_PINS (its lines.py and fake.py)
    and pins wl-sync at a commit; at the next pin it must find the same names."""
    assert GPIO_MAP == TODAYS_MAP
    assert list(GPIO_MAP.items()) == list(TODAYS_MAP.items())
    assert isinstance(GPIO_MAP, dict)


def test_the_kiosk_profile_is_the_touchtrain_spec_map():
    assert KIOSK.name == "kiosk"
    assert KIOSK.gpio_map == KIOSK_MAP


def test_both_boards_are_known_by_name():
    assert set(BOARDS) == {"breakout", "kiosk"}
    assert board_profile("kiosk") is KIOSK


def test_an_unknown_board_is_refused():
    with pytest.raises(BoardProfileError, match="unknown board 'rig9'.*breakout.*kiosk"):
        board_profile("rig9")


def test_spare_pins_are_derived_per_profile_and_exclude_captured_pins():
    """The kiosk leaves 21 and 26 unnamed, but they are still captured (EDGE_PINS), so
    they are not spare: the bench's stamp-machine controls may claim only a pin nothing
    captures (wl_sync/rp1/backend.py's stamp_pin check)."""
    assert BREAKOUT.spare_pins == (18, 19)
    assert KIOSK.spare_pins == (18, 19)
    assert SPARE_PINS == BREAKOUT.spare_pins


def test_the_kiosk_captures_two_edge_pins_it_does_not_name():
    assert BREAKOUT.unnamed_edge_pins == ()
    assert KIOSK.unnamed_edge_pins == (21, 26)


def test_frame_time_lines_follow_the_profile():
    assert BREAKOUT.frame_time_gpio == {"cam_frame_eye": 26, "cam_frame_beh": 27}
    assert KIOSK.frame_time_gpio == {"cam_frame_beh": 27}


def test_a_profiles_map_cannot_be_changed_through_what_it_hands_out():
    handed = KIOSK.gpio_map
    handed["lick"] = 5
    assert KIOSK.gpio_map["lick"] == 24


# --- Validation: one negative control per rule ---------------------------------------


def _slots(**changes):
    """The breakout's slots, with names changed (a value of None drops the name)."""
    mapping = dict(TODAYS_MAP)
    for name, pin in changes.items():
        if pin is None:
            del mapping[name]
        else:
            mapping[name] = pin
    return tuple(mapping.items())


def test_a_valid_profile_is_accepted():
    """The positive control the refusals below are measured against."""
    profile = BoardProfile("test", _slots(stim_trig=None, acc_trig=None, lick=24))
    assert profile.gpio_map["lick"] == 24
    assert profile.unnamed_edge_pins == (25,)


@pytest.mark.parametrize("pin", [18, 19, 28, -1, 40])
def test_a_name_outside_the_capture_pins_is_refused(pin):
    """18 and 19 are spare and uncaptured; nothing above 27 exists on the bank."""
    with pytest.raises(BoardProfileError, match=f"GPIO{pin}"):
        BoardProfile("test", _slots(stim_trig=None, lick=pin))


@pytest.mark.parametrize("pin", [True, 24.0, "24"])
def test_a_pin_that_is_not_an_int_is_refused(pin):
    with pytest.raises(BoardProfileError, match="not a GPIO number"):
        BoardProfile("test", _slots(stim_trig=None, lick=pin))


def test_a_name_given_twice_is_refused():
    with pytest.raises(BoardProfileError, match="'lick' is given twice"):
        BoardProfile("test", (*_slots(stim_trig=None, acc_trig=None), ("lick", 24),
                              ("lick", 25)))


def test_two_names_on_one_pin_are_refused():
    with pytest.raises(BoardProfileError, match="GPIO24 is named both 'stim_trig' and 'lick'"):
        BoardProfile("test", _slots(lick=24))


@pytest.mark.parametrize("name", ["", "has space", "Lick", 24])
def test_a_name_that_is_not_a_plain_identifier_is_refused(name):
    with pytest.raises(BoardProfileError, match="name"):
        BoardProfile("test", (*_slots(stim_trig=None), (name, 24)))


@pytest.mark.parametrize("changes, message", [
    ({"evt_d3": 4, "evt_d4": 3}, "evt_d3 must be on GPIO3"),
    ({"evt_d15": None}, "evt_d15 must be on GPIO15"),
    ({"evt_strobe": None}, "evt_strobe must be on GPIO16"),
    ({"barcode_out": None}, "barcode_out must be on GPIO17"),
    ({"barcode_out": 24, "stim_trig": None}, "barcode_out must be on GPIO17"),
])
def test_the_code_strobe_and_barcode_pins_are_fixed(changes, message):
    with pytest.raises(BoardProfileError, match=message):
        BoardProfile("test", _slots(**changes))


def test_a_renamed_code_bit_is_refused():
    """The code window's names are the recorder's, not a board's: a profile renaming one
    would put a word bit under a name wl-preproc does not decode."""
    with pytest.raises(BoardProfileError):
        BoardProfile("test", _slots(evt_d7=None, trig7=7))


@pytest.mark.parametrize("slots", [
    (("lick", 24, "extra"),),  # a slot that is not a pair
    (("lick",),),
    (24,),                     # a slot that is not a sequence at all
    {"lick": 24},              # a dict, not pairs: iterating it gives the names
    24,                        # not a collection of slots
])
def test_malformed_slots_are_refused_as_a_board_profile_error(slots):
    """Not a bare TypeError or ValueError from unpacking: the caller catches one error."""
    with pytest.raises(BoardProfileError, match="slot"):
        BoardProfile("test", slots)


def test_a_profile_needs_a_name():
    with pytest.raises(BoardProfileError, match="board name"):
        BoardProfile("", _slots())


# --- The recorder takes the profile ---------------------------------------------------


def _clock_from(start, step_s=1):
    state = {"n": 0}

    def now_fn():
        value = start + datetime.timedelta(seconds=step_s * state["n"])
        state["n"] += 1
        return value

    return now_fn


@pytest.fixture(autouse=True)
def _host_probes_answer_nothing(monkeypatch):
    """As tests/test_cli.py's fixture: the host's NTP and serial are not under test."""
    monkeypatch.setattr(cli, "probe_ntp_synchronized", lambda: None)
    monkeypatch.setattr(cli, "probe_kernel_ntp", lambda: None)
    monkeypatch.setattr(cli, "probe_board_serial", lambda: "test-serial")


def _record(tmp_path, **kwargs):
    folder = run(
        out=tmp_path,
        backend=FakeBackend(),
        now_fn=_clock_from(datetime.datetime(2026, 12, 6, 9, 0, tzinfo=UTC)),
        duration_s=2,
        tick_fn=lambda _s: None,
        **kwargs,
    )
    header, _ = read_log(folder / segment_name(0))
    return header


def test_the_header_carries_the_breakout_map_by_default(tmp_path):
    header = _record(tmp_path)
    assert header.gpio_map == TODAYS_MAP
    assert list(header.gpio_map) == list(TODAYS_MAP)


def test_the_header_carries_the_chosen_profiles_map(tmp_path):
    header = _record(tmp_path, board=KIOSK)
    assert header.gpio_map == KIOSK_MAP


def test_a_kiosk_run_rolls_with_the_kiosks_map(tmp_path):
    """A roll builds its segment's header too (cli._segment_factory); a board chosen at
    start must reach every segment, not only the first."""
    import queue
    from concurrent.futures import Future

    from wl_sync.sessions import SessionRequest

    requests = queue.SimpleQueue()
    opening = SessionRequest("open", "r1", Future())

    def tick_fn(_seconds, state={"n": 0}):
        state["n"] += 1
        if state["n"] == 1:
            requests.put(opening)

    folder = run(
        out=tmp_path,
        backend=FakeBackend(),
        now_fn=_clock_from(datetime.datetime(2026, 12, 6, 9, 0, tzinfo=UTC)),
        duration_s=4,
        tick_fn=tick_fn,
        requests=requests,
        board=KIOSK,
    )
    assert folder == tmp_path / "2026-12-06_01" / "syncbox"
    unassigned = tmp_path / "unassigned" / "2026-12-06" / "syncbox"
    paths = sorted(unassigned.glob("*.log")) + sorted(folder.glob("*.log"))
    assert len(paths) == 2
    assert all(read_log(path)[0].gpio_map == KIOSK_MAP for path in paths)


def test_the_kiosk_still_captures_every_edge_pin(tmp_path):
    """EDGE_PINS is the same on every board: an edge on a pin the kiosk leaves unnamed is
    recorded, under its GPIO number, rather than lost."""
    backend = FakeBackend()
    folder = run(
        out=tmp_path,
        backend=backend,
        now_fn=_clock_from(datetime.datetime(2026, 12, 6, 9, 0, tzinfo=UTC)),
        duration_s=2,
        tick_fn=_injecting_once(backend),
        board=KIOSK,
    )
    _, records = read_log(folder / segment_name(0))
    seen = {r.gpio for r in records if isinstance(r, Edge)}
    assert seen == set(EDGE_PINS)


def _injecting_once(backend):
    """A tick_fn that puts one rising edge on every edge pin at its first call, and does
    nothing after. Its state is its own, so no other test's backend can share it."""
    done = []

    def tick_fn(_seconds):
        if done:
            return
        done.append(True)
        for gpio in EDGE_PINS:
            backend.inject_edge(gpio, 1, backend.now_us())

    return tick_fn


def test_record_takes_the_board_on_the_command_line(tmp_path, monkeypatch):
    seen = {}

    def fake_run(**kwargs):
        seen.update(kwargs)
        return tmp_path

    monkeypatch.setattr(cli, "run", fake_run)
    main(["record", "--out", str(tmp_path), "--fake", "--board", "kiosk"])
    assert seen["board"] is KIOSK

    seen.clear()
    main(["record", "--out", str(tmp_path), "--fake"])
    assert seen["board"] is BREAKOUT


def test_record_refuses_an_unknown_board(tmp_path, monkeypatch, capsys):
    """run() is replaced, so a refusal that broke fails at once rather than recording
    with no end."""
    ran = []
    monkeypatch.setattr(cli, "run", lambda **kwargs: ran.append(kwargs) or tmp_path)
    with pytest.raises(SystemExit) as exit_info:
        main(["record", "--out", str(tmp_path), "--fake", "--board", "rig9"])
    assert exit_info.value.code == 2
    assert ran == []
    error = capsys.readouterr().err
    assert "unknown board 'rig9'" in error
    assert "breakout" in error and "kiosk" in error


def test_record_help_says_how_to_pick_a_board(capsys):
    with pytest.raises(SystemExit):
        main(["record", "--help"])
    out = capsys.readouterr().out
    assert "--board" in out
    assert "breakout" in out and "kiosk" in out


def test_a_kiosk_record_writes_the_kiosk_map_end_to_end(tmp_path):
    assert main(["record", "--out", str(tmp_path), "--fake", "--duration", "1",
                 "--board", "kiosk"]) == 0
    segments = sorted(tmp_path.glob("unassigned/*/syncbox/*.log"))
    assert segments
    assert read_log(segments[0])[0].gpio_map == KIOSK_MAP


def test_the_start_journal_line_names_the_board(tmp_path, caplog):
    import logging

    with caplog.at_level(logging.INFO):
        _record(tmp_path, board=KIOSK)
    lines = [m for m in caplog.messages if m.startswith("board ")]
    assert lines == ["board kiosk: GPIO21, GPIO26 captured with no name"]
    # After the start line, which stays the run's first (tests/test_cli.py reads it so).
    cli_lines = [r.getMessage() for r in caplog.records if r.name == "wl_sync.cli"]
    assert cli_lines[0].startswith("recording ")
    assert cli_lines[1] == lines[0]


# --- The bench and the service pick up the profile's names -----------------------------


def _loop_segment(tmp_path, gpio_map, gpio):
    """Two barcode frames on `gpio`, under a header carrying `gpio_map`."""
    from wl_sync.barcode import encode

    header = SyncBoxLogHeader(
        schema_version=1, session_id="2026-12-06_01", rig="rig0", boot_id="",
        written_at=datetime.datetime(2026, 12, 6, 9, 0, tzinfo=UTC), gpio_map=gpio_map,
    )
    records, level = [], 0
    for k in range(3):
        tick = 1_000 + k * 1_000_000
        records.append(BarcodeEmitted(tick_us=tick, value=214_507_817 + k))
        t = tick + 60
        for pulse_level, duration in encode(214_507_817 + k):
            if pulse_level != level:
                records.append(Edge(tick_us=t, gpio=gpio, level=pulse_level))
                level = pulse_level
            t += duration
        if level:
            records.append(Edge(tick_us=t, gpio=gpio, level=0))
            level = 0
    path = tmp_path / "seg-000.log"
    write_log(path, header, records)
    return path


def test_the_loopback_reads_pd1_comp_from_the_segments_own_header(tmp_path):
    """No --gpio: the line is the one the header names pd1_comp, so a kiosk segment and a
    breakout segment are each read on their own board's line."""
    from wl_sync.bench import loopback

    moved = {**{k: v for k, v in KIOSK_MAP.items() if k != "pd1_comp"},
             "pd1_comp": 21}  # a board that put the photodiode elsewhere
    report = loopback(_loop_segment(tmp_path, moved, 21))
    assert report.gpio == 21
    assert report.passed


def test_the_loopback_on_a_kiosk_segment_reads_gpio20(tmp_path):
    from wl_sync.bench import loopback

    report = loopback(_loop_segment(tmp_path, KIOSK_MAP, 20))
    assert report.gpio == 20
    assert report.passed


def test_the_loopback_without_pd1_comp_asks_for_gpio(tmp_path, capsys):
    from wl_sync.bench import main as bench_main

    unnamed = {k: v for k, v in KIOSK_MAP.items() if k != "pd1_comp"}
    path = _loop_segment(tmp_path, unnamed, 20)
    with pytest.raises(SystemExit) as exit_info:
        bench_main(["loopback", str(path)])
    assert exit_info.value.code == 2
    assert "--gpio" in capsys.readouterr().err
    assert bench_main(["loopback", str(path), "--gpio", "20"]) == 0


def test_the_service_names_the_frame_time_lines_from_a_map():
    """A header's or a profile's map: the kiosk has one camera line, the breakout two."""
    from wl_sync.service import frame_time_gpio

    assert frame_time_gpio(TODAYS_MAP) == {"cam_frame_eye": 26, "cam_frame_beh": 27}
    assert frame_time_gpio(KIOSK_MAP) == {"cam_frame_beh": 27}


def test_kiosk_frame_times_come_from_its_named_line():
    from wl_sync.service import Recorder, frame_time_gpio, frame_times

    backend = FakeBackend()
    recorder = Recorder(backend)
    recorder.capture_edges(EDGE_PINS)
    backend.inject_edge(26, 0, 900)  # unwired on the kiosk; recorded, not a frame time
    backend.inject_edge(27, 0, 1_000)
    lines = frame_time_gpio(KIOSK.gpio_map)
    assert {name: frame_times(recorder.records(), gpio) for name, gpio in lines.items()} == {
        "cam_frame_beh": [1_000]
    }


def test_the_bank_size_the_backend_needs_does_not_depend_on_the_board():
    """rp1/backend.py sizes the chip it accepts from the fixed allocation, 0-27, which
    every profile shares."""
    assert max(pins.ALLOCATED_PINS) + 1 == 28
    assert all(max(p.gpio_map.values()) < 28 for p in BOARDS.values())
