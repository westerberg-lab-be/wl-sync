"""The booth-fiber sheet (rev B three-sided, Task 4): the ST parts, the microcontroller, the 8
hub DAC channels, the audio ADC and the hub and speaker links.

Everything here reads the committed netlist contract (hardware/breakout/netlist-contract.json)
and hardware/datasheet-params.toml, so it runs in CI without KiCad; the one test that builds a
schematic fragment skips when KiCad's symbol library is absent. Every check is a function with
its own negative control. Rulings: 159 (a) to (r) in
docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md.
"""
from __future__ import annotations

import itertools
import json
import math
import re
import sys
import tomllib
from collections import deque
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
GEN = REPO / "hardware" / "gen"
sys.path.insert(0, str(GEN))
import check_breakout_placement as cbp  # noqa: E402
import check_footprint_geometry as cfg  # noqa: E402
import acc_clamp_model as acm  # noqa: E402

CONTRACT = REPO / "hardware" / "breakout" / "netlist-contract.json"
PARAMS = REPO / "hardware" / "datasheet-params.toml"
RULINGS = REPO / "docs" / "superpowers" / "plans" / "2026-11-22-breakout-routing-rulings.md"

DAC_SRCS = ["A_MIC", "A_MIC2", "A_ACC", "A_JOY_X", "A_JOY_Y", "A_PD1", "A_PD2", "A_AMB",
            "A_LEVER", "A_BUTTON",       # Task 5d (ruling 178): the lever and the button, a third DAC
            "A_PULSE", "A_BREATH"]       # Task 5k (ruling 200): its other two channels
# Task 5d (ruling 178): the recording NI pin each channel is traced to. The eight analog channels
# land on J36 (Connector 0); the lever and the button on J45 (Connector 1) AI16 and AI17, NRSE
# against AI SENSE 2. Each also reaches the task PC (J2) where TPC_PIN names its pin.
NI_REF = {"A_LEVER": "J45", "A_BUTTON": "J45", "A_PULSE": "J45", "A_BREATH": "J45"}
NI_PIN = {"A_LEVER": "68", "A_BUTTON": "33", "A_PULSE": "65", "A_BREATH": "30"}     # PXIe-6353 spec p.4: AI 16 to AI 19
TPC_PIN = {"A_LEVER": "25", "A_BUTTON": "66"}         # 370784K Figure A-5 (PDF p.214): AI 6, AI 9
J45_AI_SENSE_2, J45_AI_GND = "62", ("24", "27", "29", "32", "56", "59", "64", "67")
INTAN_SRCS = ("A_PD1", "A_PD2")         # the channels that also reach the Intan (J43)
DAC_VALUE, ADC_VALUE, MCU_VALUE = "DAC81404RHBT", "PCM1808PW", "RP2354A"
OPAMPS = {"OPA4192IDR", "OPA4197IDR"}
# quad op-amp: + input -> (output, - input)
PLUS_TO_OUT = {"3": ("1", "2"), "5": ("7", "6"), "10": ("8", "9"), "12": ("14", "13")}
DAC_OUT_SENSE = {"1": "3", "8": "6", "17": "19", "24": "22"}   # OUTx -> SENSEPx
GROUNDS = {"AGND", "DGND"}
# The sentinel gate (fix round 2, ruling 159 (r)). TMUX6234 channels: (SxA, SxB, Dx, SELx),
# TI SCDS442C Table 4-1 p.3.
TMUX_VALUE, REF_VALUE, ONESHOT_VALUE = "TMUX6234PWR", "LM4040AIM3X-5.0/NOPB", "74HCT123D"
TMUX_CHANNELS = (("2", "4", "3", "1"), ("9", "7", "8", "10"), ("12", "14", "13", "11"), ("19", "17", "18", "20"))
TMUX_EN = "15"
SENT_NET, SENT_REF_NET, LINK_VALID = "SENT_N5V", "SENT_REF", "LINK_VALID"
# 74HCT123 units (Nexperia 74HC_HCT123 Table 2 p.4): A, B, RD, Q, CEXT, REXT/CEXT.
ONESHOT_UNITS = (("1", "2", "3", "13", "14", "15"), ("9", "10", "11", "5", "6", "7"))
RAILS = {"+12V", "-12V", "+5V", "+3V3", "+5V_FIB", "+3V3_FIB", "+1V1_FIB"}


# ---------------------------------------------------------------------------
# fixtures and small helpers
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def contract() -> dict:
    return json.loads(CONTRACT.read_text())


@pytest.fixture(scope="module")
def nets(contract) -> dict[str, list[tuple[str, str, str]]]:
    """{net: [(ref, pin, pin name)]}. The export spells a pin's function "<name>_<number>"
    where a symbol repeats names (the RP2354A's stacked supplies); the suffix is dropped."""
    def name(f: str, p: str) -> str:
        return f[: -len(p) - 1] if f.endswith(f"_{p}") else f
    return {n: [(r, p, name(f, p)) for r, p, f, _t in nodes] for n, nodes in contract["nets"].items()}


@pytest.fixture(scope="module")
def values(contract) -> dict[str, str]:
    return dict(contract["component_values"])


@pytest.fixture(scope="module")
def params() -> dict:
    return tomllib.loads(PARAMS.read_text())


def _pinmap(nets) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for net, nodes in nets.items():
        for r, p, _f in nodes:
            out.setdefault(r, {})[p] = net
    return out


def _refs(values, value: str) -> list[str]:
    return sorted((r for r, v in values.items() if v == value), key=lambda r: int(r[1:]))


def _one(values, value: str) -> str:
    refs = _refs(values, value)
    assert len(refs) == 1, f"expected one {value}, found {refs}"
    return refs[0]


def _ohms(value: str) -> float:
    v = value.split()[0]
    mult = {"k": 1e3, "M": 1e6}.get(v[-1:], 1.0)
    return float(v[:-1] if v[-1:] in ("k", "M") else v) * mult


def _tol(value: str) -> float:
    m = re.search(r"([\d.]+)%", value)
    return float(m.group(1)) / 100 if m else 0.01


def _farads(value: str) -> float:
    m = re.match(r"([\d.]+)\s*([pnu])F", value)
    assert m, value
    return float(m.group(1)) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[m.group(2)]


def _bridge(nets, pm, a: str, b: str, prefix: str = "R") -> list[str]:
    """Two-terminal parts with one pin on net a and the other on net b."""
    out = []
    for r, _p, _f in nets.get(a, []):
        if r.startswith(prefix) and set(pm[r].values()) == {a, b} and len(pm[r]) == 2:
            out.append(r)
    return sorted(set(out))


def _other(pm, ref: str, net: str) -> str:
    (o,) = [n for n in pm[ref].values() if n != net] or [net]
    return o


# ---------------------------------------------------------------------------
# 1. the ST footprints
# ---------------------------------------------------------------------------
def test_hfbr_footprints_match_datasheet(params):
    msg = cfg.verify_hfbr_st(params, cfg.HFBR_DIR)
    assert "8 pins on 2.54 mm" in msg


def test_hfbr_footprints_fire_on_a_drill_moved_0p2mm(params, tmp_path):
    msg = cfg.self_test_hfbr_drill_moved(params, tmp_path)
    assert "pad 6 at" in msg


def test_hfbr_thread_fires_on_a_thicker_wall(params):
    p = dict(params) | {"hfbr_st_nut": dict(params["hfbr_st_nut"]) | {"max_wall_mm": 3.2}}
    with pytest.raises(cfg.CheckFailure, match=r"over the 5.1 mm thread"):
        cfg.verify_hfbr_st(p, cfg.HFBR_DIR)


# ---------------------------------------------------------------------------
# 2. each DAC channel drives its stage input and nothing else
# ---------------------------------------------------------------------------
def _tmux_channel(pin: str) -> tuple[str, str, str, str]:
    (ch,) = [c for c in TMUX_CHANNELS if pin in c]
    return ch


def _check_dac_drives_each_input(nets, values, params) -> dict[str, tuple[str, str]]:
    """Each DAC channel drives its stage input through one sentinel-gate channel: the DAC's OUT and
    SENSEP on <src>_DACO with that channel's high-select throw and nothing else, the channel's D on
    <src>_DAC with the stage input and nothing else, and its low-select throw on the reference."""
    dacs = _refs(values, DAC_VALUE)
    assert len(dacs) == 3, f"expected three {DAC_VALUE}, found {dacs}"
    sws = set(_refs(values, TMUX_VALUE))
    tm = params["tmux6234"]
    pm = _pinmap(nets)
    seen: dict[tuple[str, str], str] = {}
    driven = {}
    for src in DAC_SRCS:
        net, dnet = f"{src}_DAC", f"{src}_DACO"
        assert net in nets and dnet in nets, f"no net {net} or {dnet}"
        on_dac = [(r, p) for r, p, _f in nets[dnet] if r in dacs]
        outs = [(r, p) for r, p in on_dac if p in DAC_OUT_SENSE]
        assert len(outs) == 1, f"{dnet}: {len(outs)} DAC output pins, expected exactly one: {on_dac}"
        r, p = outs[0]
        assert set(on_dac) == {(r, p), (r, DAC_OUT_SENSE[p])}, (
            f"{dnet}: the DAC pins are {sorted(on_dac)}, expected {r} OUT {p} and its sense pin "
            f"{DAC_OUT_SENSE[p]} only")
        assert (r, p) not in seen, f"{r} pin {p} drives both {seen[(r, p)]} and {net}"
        seen[(r, p)] = net
        throws = [(rr, pp) for rr, pp, _f in nets[dnet] if rr not in dacs]
        assert len(throws) == 1 and throws[0][0] in sws, f"{dnet}: {throws} besides the DAC, expected one gate throw"
        sw, a_pin = throws[0]
        sa, sb, d, _sel = _tmux_channel(a_pin)
        low, high = (sb, sa) if tm["sel_low_throw"] == "B" else (sa, sb)
        assert a_pin == high, f"{sw} pin {a_pin}: the DAC is on the throw a low or floating select connects"
        assert pm[sw][low] == SENT_NET, f"{sw} pin {low} on {pm[sw][low]}: the reference is not on the low-select throw"
        assert pm[sw][d] == net, f"{sw} D pin {d} is on {pm[sw][d]}, not {net}"
        rest = [(rr, pp) for rr, pp, _f in nets[net] if (rr, pp) != (sw, d)]
        assert len(rest) == 1, f"{net}: {rest} besides the gate, expected the stage input alone"
        rr, pp = rest[0]
        ok = (rr.startswith("R")) or (values.get(rr) == "INA105KU" and pp == "3")
        assert ok, f"{net}: {rr} pin {pp} ({values.get(rr)}) is not a stage input"
        driven[src] = (r, p)
    assert len(seen) == len(DAC_SRCS)
    # Task 5d: a channel that drives no source is a spare: OUT and SENSEP alone on their own net
    # (the amplifier's loop closed at the part), SENSEN on AGND, CCOMP open.
    pm = _pinmap(nets)
    for u in dacs:
        for out, sensep in DAC_OUT_SENSE.items():
            if (u, out) in seen:
                continue
            net = pm[u][out]
            assert {(r, p) for r, p, _f in nets[net]} == {(u, out), (u, sensep)}, (
                f"{u} OUT pin {out} ({net}) is neither a channel's _DACO nor a spare closed on its own SENSEP: "
                f"{sorted((r, p) for r, p, _f in nets[net])}")
            sensen = {"1": "4", "8": "5", "17": "20", "24": "21"}[out]
            assert pm[u][sensen] == "AGND", f"{u} spare channel: SENSEN pin {sensen} on {pm[u][sensen]}"
    return driven


def test_dac_drives_each_input(nets, values, params):
    _check_dac_drives_each_input(nets, values, params)


def test_dac_drives_each_input_fires_on_a_shared_output(nets, values, params):
    bad = dict(nets)
    extra = [n for n in nets["A_MIC_DACO"] if n[0] in _refs(values, DAC_VALUE)]
    bad["A_MIC2_DACO"] = [n for n in nets["A_MIC2_DACO"] if n[0] not in _refs(values, DAC_VALUE)] + extra
    with pytest.raises(AssertionError, match=r"drives both"):
        _check_dac_drives_each_input(bad, values, params)


def test_dac_drives_each_input_fires_on_a_part_between(nets, values, params):
    bad = dict(nets)
    bad["A_ACC_DAC"] = list(nets["A_ACC_DAC"]) + [("R9999", "1", "")]
    with pytest.raises(AssertionError, match=r"besides the gate"):
        _check_dac_drives_each_input(bad, values, params)


def test_dac_drives_each_input_fires_on_swapped_throws(nets, values, params):
    """The DAC on SxB and the reference on SxA: a dead or unpowered select would pass the DAC."""
    p = dict(params) | {"tmux6234": dict(params["tmux6234"]) | {"sel_low_throw": "A"}}
    with pytest.raises(AssertionError, match=r"the DAC is on the throw a low or floating select connects"):
        _check_dac_drives_each_input(nets, values, p)


# ---------------------------------------------------------------------------
# 3. the path from each <src>_DAC to its recording-NI pin, read from the netlist
# ---------------------------------------------------------------------------
def _trace_to_ni(nets, values, src: str, end_ref: str | None = None) -> list[tuple]:
    """Breadth-first from <src>_DAC through series resistors, op-amp + inputs and INA105
    +In pins to a net holding an `end_ref` pin (the recording NI's connector, NI_REF, unless told
    otherwise: J36, or J45 for the lever and the button). Returns the edges taken."""
    end_ref = end_ref or NI_REF.get(src, "J36")
    pm = _pinmap(nets)
    dacs = set(_refs(values, DAC_VALUE))
    start = f"{src}_DAC"
    prev: dict[str, tuple | None] = {start: None}
    q = deque([start])
    end = None
    while q:
        net = q.popleft()
        if any(r == end_ref for r, _p, _f in nets[net]):
            end = net
            break
        for r, p, _f in nets[net]:
            if r in dacs:
                continue
            v = values.get(r, "")
            edges = []
            if r.startswith("R") and len(pm[r]) == 2:
                o = _other(pm, r, net)
                if o not in GROUNDS and o not in RAILS:
                    edges.append((o, ("R", r, net, o)))
            elif v in OPAMPS and p in PLUS_TO_OUT:
                o = pm[r][PLUS_TO_OUT[p][0]]
                edges.append((o, ("OP", r, p, net, o)))
            elif v == "INA105KU" and p == "3":
                edges.append((pm[r]["6"], ("INA", r, net, pm[r]["6"])))
            for o, e in edges:
                if o not in prev:
                    prev[o] = e
                    q.append(o)
    assert end is not None, f"{src}: no path from {start} to {end_ref}"
    path = []
    n = end
    while prev[n] is not None:
        path.append(prev[n])
        n = prev[n][2] if prev[n][0] in ("R", "INA") else prev[n][3]
    return list(reversed(path))


def _stage_model(nets, values, params, path) -> dict:
    """Nominal, minimum and maximum DC gain along `path`, the offset the stages add at worst
    (V), and the DC load the <src>_DAC net puts on the DAC (ohms)."""
    pm = _pinmap(nets)
    h, ina = params["hub_dac"], params["ina105"]
    dt = h["temp_excursion_c"]
    g_nom = g_min = g_max = 1.0
    offset = 0.0
    series_r = 0.0
    for i, e in enumerate(path):
        if e[0] == "R":
            series_r += _ohms(values[e[1]])
            continue
        if e[0] == "INA":
            ge = ina["gain_error_max_pct"] / 100
            g_min *= 1 - ge
            g_max *= 1 + ge
            offset += (h["ina105_vos_max_uv"] + h["ina105_vos_drift_uv_per_c"] * dt) * 1e-6
            series_r = 0.0
            continue
        _, ref, plus, plus_net, out_net = e
        minus_net = pm[ref][PLUS_TO_OUT[plus][1]]
        v = values[ref]
        if v == "OPA4192IDR":
            vos, ib = h["opa4192_vos_max_uv"] * 1e-6, h["opa4192_ib_max_na"] * 1e-9
        else:
            vos = (h["opa4197_vos_max_uv"] + h["opa4197_vos_drift_uv_per_c"] * dt) * 1e-6
            ib = h["opa4197_ib_max_na"] * 1e-9
        if minus_net == out_net:                      # follower
            offset += vos + ib * series_r
        else:                                         # difference stage: the R before it is R_in
            assert path[i - 1][0] == "R", f"{ref}: a difference stage with no input resistor"
            rin = path[i - 1][1]
            (rgnd,) = _bridge(nets, pm, plus_net, "AGND")
            (rg,) = _bridge(nets, pm, minus_net, "AGND")
            (rfb,) = _bridge(nets, pm, minus_net, out_net)
            parts = [rin, rgnd, rg, rfb]
            nom = [_ohms(values[x]) for x in parts]

            def gain(a, b, c, d):
                return (1 + d / c) * b / (a + b)
            gains = [gain(*[n * (1 + s * _tol(values[x])) for n, s, x in zip(nom, signs, parts)])
                     for signs in itertools.product((-1, 1), repeat=4)]
            g = gain(*nom)
            g_nom *= g
            g_min *= min(gains)
            g_max *= max(gains)
            offset += vos * (1 + nom[3] / nom[2]) + ib * series_r
        series_r = 0.0
    first = path[0]
    if first[0] == "INA":
        load = 2 * params["ina105"]["internal_resistor_kohm"] * 1e3
    else:
        nxt = first[3]
        to_gnd = _bridge(nets, pm, nxt, "AGND")
        load = (_ohms(values[first[1]]) + _ohms(values[to_gnd[0]])) if to_gnd else float("inf")
    return {"g": g_nom, "g_min": g_min, "g_max": g_max, "offset": offset, "load": load}


def _ni_single_reading_uv(ni) -> float:
    """The PXIe-6353's absolute accuracy at full scale on the +-5 V range for ONE reading: the
    p.12 equation with the p.12-13 example's temperatures, and 3 sigma of one sample's noise in
    place of the 10,000-point average the table's figure assumes."""
    fs = ni["range_used_v"] * 1e6
    gain = ni["residual_gain_error_ppm_5v"] + ni["gain_tempco_ppm_per_c"] * 1 + ni["reference_tempco_ppm_per_c"] * 10
    offset = ni["residual_offset_error_ppm_5v"] + ni["offset_tempco_ppm_per_c_5v"] * 1 + ni["inl_error_ppm"]
    averaged = fs * (gain + offset) * 1e-6 + 3 * ni["random_noise_uvrms_5v"] / 100
    assert abs(averaged - ni["accuracy_fs_uv_5v"]) < 10, f"{averaged:.0f} uV against the table's {ni['accuracy_fs_uv_5v']:g}"
    single = fs * (gain + offset) * 1e-6 + 3 * ni["random_noise_uvrms_5v"]
    assert round(single) == ni["accuracy_single_reading_uv_5v"], single
    return single


def _reference_error_v(params) -> float:
    """The gate's -5.0 V source at its worst magnitude error (V): the LM4040 A grade's tolerance
    over its whole range, dVR/dIR inside IRMIN..1 mA, thermal hysteresis and long-term drift, and
    the U83 unit 3 follower's offset and bias current through the reference's dynamic impedance."""
    lm, h = params["lm4040"], params["hub_dac"]
    mv = (lm["tol_full_range_mv"] + lm["dvr_dir_max_mv"] + lm["thermal_hysteresis_pct"] / 100 * lm["v_r_v"] * 1e3
          + lm["long_term_ppm"] * 1e-6 * lm["v_r_v"] * 1e3
          + h["opa4192_vos_max_uv"] * 1e-3 + h["opa4192_ib_max_na"] * 1e-9 * lm["z_r_max_ohms"] * 1e3)
    assert mv == pytest.approx(lm["source_error_mv"], abs=0.01), f"[lm4040] source_error_mv: the figures give {mv:.2f}"
    return mv * 1e-3


def _worst_readings(nets, values, params) -> dict[str, tuple[float, float]]:
    """Per channel: the least negative reading the recording NI can return for the -5.0 V
    sentinel, from either source (the gate's reference with the link lost, or the DAC writing
    code 0 through the closed gate), and the most negative for a -4.75 V clamped sample. Both
    paths cross a TMUX6234 channel: its on-resistance into the stage's load and its on-leakage."""
    h, ni, tm = params["hub_dac"], params["ni_x_ai"], params["tmux6234"]
    ref_err = _reference_error_v(params)
    out = {}
    for src in DAC_SRCS:
        m = _stage_model(nets, values, params, _trace_to_ni(nets, values, src))
        s = abs(h["sentinel_v"])
        leak = tm["r_on_max_ohms"] * tm["i_on_leak_max_na"] * 1e-9
        drop_dac = (h["z_out_negative_fs_ohms"] + tm["r_on_max_ohms"]) * s / m["load"] + leak
        drop_ref = tm["r_on_max_ohms"] * s / m["load"] + leak
        ni_err = _ni_single_reading_uv(ni) * 1e-6
        lo_range = -ni["range_used_v"]
        sent_dac = m["g_min"] * (h["sentinel_v"] + h["dac_error_v"] + drop_dac) + m["offset"] + ni_err
        sent_ref = m["g_min"] * (h["sentinel_v"] + ref_err + drop_ref) + m["offset"] + ni_err
        clamp = m["g_max"] * (h["clamp_floor_v"] - h["dac_error_v"] - leak) - m["offset"] - ni_err
        out[src] = (max(sent_dac, sent_ref, lo_range), max(clamp, lo_range))
    return out


def _check_dac_sentinel_reachable(nets, values, params) -> None:
    h, ni, intan = params["hub_dac"], params["ni_x_ai"], params["intan_rhs"]
    lo, hi = h["range_v"]
    assert lo <= h["sentinel_v"] <= hi, f"[hub_dac] range {h['range_v']} does not contain the sentinel {h['sentinel_v']} V"
    assert ni["range_used_v"] in ni["ranges_v"]
    for src in DAC_SRCS:
        m = _stage_model(nets, values, params, _trace_to_ni(nets, values, src))
        v = h["sentinel_v"] * m["g"]
        assert abs(v) <= ni["max_working_v"], f"{src}: the sentinel puts {v:.2f} V on the NI, over its {ni['max_working_v']} V working limit"
        reading = max(v, -ni["range_used_v"])        # manual p.45: beyond the range the signal clips
        assert reading <= h["threshold_v"], f"{src}: the sentinel reads {reading:.3f} V, above the {h['threshold_v']} V threshold"
        lo_span, hi_span = h["normal_span_v"]
        assert not (lo_span <= v <= hi_span), f"{src}: the sentinel {v:.3f} V is inside the normal-use span {h['normal_span_v']}"
        assert -ni["range_used_v"] < lo_span and hi_span < ni["range_used_v"], "the normal-use span is not inside the NI range"
    # PD1 and PD2 also reach the Intan's analog inputs (J43) through U39 / U41: traced from the
    # DAC with the same stage model, at the gain and offset corner that pushes the furthest.
    for pd in INTAN_SRCS:
        path = _trace_to_ni(nets, values, pd, end_ref="J43")
        assert any(e[0] == "INA" for e in path), f"{pd}: the path to J43 crosses no INA105"
        m = _stage_model(nets, values, params, path)
        v = m["g_max"] * (h["sentinel_v"] - h["dac_error_v"]) - m["offset"]
        assert abs(v) <= intan["analog_in_range_v"], f"{pd}: {v:.3f} V at the Intan, over +-{intan['analog_in_range_v']} V"


def test_dac_sentinel_reachable(nets, values, params):
    _check_dac_sentinel_reachable(nets, values, params)


def test_dac_sentinel_reachable_fires_on_a_unipolar_range(nets, values, params):
    p = dict(params) | {"hub_dac": dict(params["hub_dac"]) | {"range_v": [0.0, 5.0]}}
    with pytest.raises(AssertionError, match=r"does not contain the sentinel"):
        _check_dac_sentinel_reachable(nets, values, p)


def test_dac_sentinel_reachable_fires_past_the_intan_range(nets, values, params):
    p = dict(params) | {"intan_rhs": dict(params["intan_rhs"]) | {"analog_in_range_v": 4.9}}
    with pytest.raises(AssertionError, match=r"A_PD1: -5\.0\d\d V at the Intan"):
        _check_dac_sentinel_reachable(nets, values, p)


def test_pd_reaches_the_intan_through_the_ina105s(nets, values, params):
    for pd, ina in zip(INTAN_SRCS, ("U39", "U41")):
        path = _trace_to_ni(nets, values, pd, end_ref="J43")
        assert [e[1] for e in path if e[0] == "INA"] == [ina], (pd, path)
        assert _stage_model(nets, values, params, path)["g"] == pytest.approx(1.0, abs=1e-9)


def test_every_channel_reaches_the_ni_at_unity(nets, values, params):
    """Task 2 made every channel's DC gain from its DAC to its NI pin 1; the model reads it so."""
    for src in DAC_SRCS:
        m = _stage_model(nets, values, params, _trace_to_ni(nets, values, src))
        assert m["g"] == pytest.approx(1.0, abs=1e-9), (src, m)


def _check_sentinel_threshold_margins(nets, values, params) -> dict[str, tuple[float, float]]:
    h = params["hub_dac"]
    worst = _worst_readings(nets, values, params)
    for src, (sent, clamp) in worst.items():
        assert sent <= h["threshold_v"], (
            f"{src}: the -5.0 V sentinel can read {sent:.4f} V, above the {h['threshold_v']} V threshold")
        assert clamp > h["threshold_v"], (
            f"{src}: a {h['clamp_floor_v']} V sample can read {clamp:.4f} V, at or below the {h['threshold_v']} V threshold")
    s = max(v[0] for v in worst.values())
    c = min(v[1] for v in worst.values())
    assert h["sentinel_worst_reading_v"] == pytest.approx(s, abs=0.001), f"[hub_dac] sentinel_worst_reading_v: the netlist gives {s:.4f}"
    assert h["clamp_worst_reading_v"] == pytest.approx(c, abs=0.001), f"[hub_dac] clamp_worst_reading_v: the netlist gives {c:.4f}"
    return worst


def test_sentinel_threshold_margins(nets, values, params):
    """The controller's ruling (159 (a)): -5.0 V lands <= -4.90 V and -4.75 V stays > -4.90 V at
    the recording NI, with DAC offset and gain error, the 0.1 % parts, the op-amp offsets and
    the NI's own accuracy all at their worst."""
    _check_sentinel_threshold_margins(nets, values, params)


def test_sentinel_threshold_margins_fire_when_the_error_eats_the_margin(nets, values, params):
    p = dict(params) | {"hub_dac": dict(params["hub_dac"]) | {"dac_error_v": 0.2}}
    with pytest.raises(AssertionError, match=r"sentinel can read|sample can read"):
        _check_sentinel_threshold_margins(nets, values, p)


def test_sentinel_threshold_margins_fire_on_a_b_grade_reference(nets, values, params):
    """An LM4040 C grade (+-1.15 % over temperature, 57.5 mV at 5 V, SNOS633N p.26 note 3) with
    a 1 % switch-to-load drop eats the margin; the A grade's 38 mV is what the stack assumes."""
    lm = dict(params["lm4040"]) | {"tol_full_range_mv": 85.0, "source_error_mv": 91.08}
    with pytest.raises(AssertionError, match=r"sentinel can read"):
        _check_sentinel_threshold_margins(nets, values, dict(params) | {"lm4040": lm})


def test_sentinel_threshold_margins_fire_on_a_slow_switch(nets, values, params):
    """With 2 kohm on, the reference loses 0.2 V into a 50 k load."""
    tm = dict(params["tmux6234"]) | {"r_on_max_ohms": 2000.0}
    with pytest.raises(AssertionError, match=r"sentinel can read"):
        _check_sentinel_threshold_margins(nets, values, dict(params) | {"tmux6234": tm})


# ---------------------------------------------------------------------------
# 3b. the sentinel gate (fix round 2, ruling 159 (r))
# ---------------------------------------------------------------------------
def _check_sentinel_reference(nets, values, params) -> dict:
    """U87 (LM4040, 5.0 V) with its cathode on AGND and anode on SENT_REF, biased from -12V inside
    the current range its regulation figure covers over the whole -12V window; SENT_N5V an OPA4192
    follower of SENT_REF and the only thing on every switch's low-select throw."""
    pm = _pinmap(nets)
    lm = params["lm4040"]
    u = _one(values, REF_VALUE)
    assert pm[u]["1"] == "AGND" and pm[u]["2"] == SENT_REF_NET, f"{u}: cathode {pm[u]['1']}, anode {pm[u]['2']}"
    assert pm[u]["3"].startswith("unconnected-") or pm[u]["3"] == SENT_REF_NET, f"{u} pin 3 on {pm[u]['3']}"
    (rb,) = _bridge(nets, pm, SENT_REF_NET, "-12V")
    r, tol = _ohms(values[rb]), _tol(values[rb])
    lo_v, hi_v = lm["n12_window_v"]
    tol_v = lm["tol_full_range_mv"] * 1e-3
    i_lo = (lo_v - (lm["v_r_v"] + tol_v)) / (r * (1 + tol)) * 1e3
    i_hi = (hi_v - (lm["v_r_v"] - tol_v)) / (r * (1 - tol)) * 1e3
    assert i_lo >= lm["i_rmin_max_ua"] * 1e-3, f"{rb}: {i_lo * 1e3:.0f} uA at the low rail, under IRMIN {lm['i_rmin_max_ua']} uA"
    assert i_hi <= lm["i_r_regulation_max_ma"], f"{rb}: {i_hi:.3f} mA at the high rail, past the {lm['i_r_regulation_max_ma']} mA the 1.4 mV figure covers"
    assert lm["i_bias_ma"] == pytest.approx([i_lo, i_hi], abs=5e-4), f"[lm4040] i_bias_ma: the netlist gives {i_lo:.3f}, {i_hi:.3f}"
    fol = [(ref, plus) for ref, plus, _f in nets[SENT_REF_NET] if values.get(ref) in OPAMPS and plus in PLUS_TO_OUT]
    assert len(fol) == 1, f"{SENT_REF_NET}: {fol}, expected one op-amp + input"
    ref, plus = fol[0]
    out, minus = PLUS_TO_OUT[plus]
    assert pm[ref][out] == pm[ref][minus] == SENT_NET, f"{ref}: SENT_N5V is not a follower of {SENT_REF_NET}"
    others = {(x, y) for x, y, _f in nets[SENT_NET]} - {(ref, out), (ref, minus)}
    assert all(values.get(x) == TMUX_VALUE and _tmux_channel(y)[1] == y for x, y in others), (
        f"{SENT_NET}: {sorted(others)} besides the follower, expected switch SxB throws only")
    assert len(others) == len(DAC_SRCS), f"{SENT_NET} reaches {len(others)} throws, not {len(DAC_SRCS)}"
    return {"i_ma": (i_lo, i_hi)}


def test_sentinel_reference(nets, values, params):
    _check_sentinel_reference(nets, values, params)


def test_sentinel_reference_fires_on_a_starved_bias(nets, values, params):
    """100k gives 58 uA at the low rail, under IRMIN's 80 uA."""
    with pytest.raises(AssertionError, match=r"under IRMIN"):
        _check_sentinel_reference(nets, dict(values) | {"R304": "100k"}, params)


def test_sentinel_reference_fires_on_an_overdriven_bias(nets, values, params):
    """4.7k gives 1.6 mA at the high rail, where dVR/dIR is 12 mV, not 1.4."""
    with pytest.raises(AssertionError, match=r"past the 1.0 mA"):
        _check_sentinel_reference(nets, dict(values) | {"R304": "4.7k"}, params)


def _check_gate_defaults_to_reference(nets, values, params) -> None:
    """Every switch: EN on AGND (enabled, its pull-down agreeing), every SELx on LINK_VALID, and
    the low-select throw is the reference (checked per channel by _check_dac_drives_each_input).
    LINK_VALID holds only the switches' selects, the AND's two anodes and one pull-up, so with the
    one-shots quiet, or +5V_FIB off, it is low and the switches' 4 Mohm pull-downs agree."""
    pm = _pinmap(nets)
    tm = params["tmux6234"]
    assert tm["en_low_enables"] and tm["sel_low_throw"] == "B"
    sws = _refs(values, TMUX_VALUE)
    assert len(sws) == 3, f"expected three {TMUX_VALUE}, found {sws}"
    sels, used = set(), 0
    for sw in sws:
        assert pm[sw][TMUX_EN] == "AGND", f"{sw} EN on {pm[sw][TMUX_EN]}: a high EN opens every switch"
        for ch in TMUX_CHANNELS:
            if pm[sw][ch[2]] in {f"{s}_DAC" for s in DAC_SRCS}:
                assert pm[sw][ch[3]] == LINK_VALID, f"{sw} SEL pin {ch[3]} on {pm[sw][ch[3]]}, not {LINK_VALID}"
                sels.add((sw, ch[3]))
                used += 1
            else:
                # Task 5d: an unused channel, every pin on GND (SCDS442C p.27, 7.4).
                got = {pm[sw][x] for x in ch}
                assert got == {"AGND"}, f"{sw} unused channel {ch}: on {sorted(got)}, not AGND (SCDS442C 7.4)"
    assert used == len(DAC_SRCS), f"{used} gate channels carry a source, not {len(DAC_SRCS)}"
    members = {(r, p) for r, p, _f in nets[LINK_VALID]}
    rest = members - sels
    anodes = {(r, p) for r, p in rest if values.get(r) == "BAT54S" and p == "1"}
    pullups = {(r, p) for r, p in rest if r in _bridge(nets, pm, LINK_VALID, "+5V_FIB")}
    assert rest == anodes | pullups and len(anodes) == 2 and len(pullups) == 1, (
        f"{LINK_VALID}: {sorted(rest)} besides the selects, expected two BAT54S anodes and one pull-up to +5V_FIB")


def test_gate_defaults_to_reference(nets, values, params):
    _check_gate_defaults_to_reference(nets, values, params)


def test_gate_defaults_fire_on_a_select_tied_high(nets, values, params):
    bad = dict(nets)
    bad[LINK_VALID] = [n for n in nets[LINK_VALID] if n[:2] != ("U89", "20")]
    bad["+5V_FIB"] = list(nets["+5V_FIB"]) + [("U89", "20", "SEL4")]
    with pytest.raises(AssertionError, match=r"U89 SEL pin 20 on \+5V_FIB"):
        _check_gate_defaults_to_reference(bad, values, params)


def test_gate_defaults_fire_on_a_driver_on_link_valid(nets, values, params):
    """An MCU GPIO on LINK_VALID could hold the gate open with the hub link dead."""
    bad = dict(nets)
    bad[LINK_VALID] = list(nets[LINK_VALID]) + [("U78", "10", "GPIO7")]
    with pytest.raises(AssertionError, match=r"besides the selects"):
        _check_gate_defaults_to_reference(bad, values, params)


def _oneshot_of(pm, values, q_net) -> tuple[str, tuple[str, ...]]:
    hits = [(u, unit) for u in _refs(values, ONESHOT_VALUE) for unit in ONESHOT_UNITS if pm[u].get(unit[3]) == q_net]
    assert len(hits) == 1, f"{q_net}: {hits}, expected one 74HCT123 Q output"
    return hits[0]


def _check_link_valid_needs_both(nets, values, params) -> dict[str, str]:
    """LINK_VALID is high only while both one-shots' Q are high: each anode's cathode is a
    different one-shot's Q; one is triggered (B, rising edge, A low) by HUB_RX and the other by
    MCU_HEARTBEAT; neither is held in reset, and both RD sit on a power-up RC from +5V_FIB. The
    AND's levels clear the TMUX6234's thresholds."""
    pm = _pinmap(nets)
    g, d, tm = params["sentinel_gate"], params["bat54slt1g"], params["tmux6234"]
    anodes = [r for r, p, _f in nets[LINK_VALID] if values.get(r) == "BAT54S" and p == "1"]
    assert len(anodes) == 2, f"{LINK_VALID}: {anodes}, expected two BAT54S anodes"
    seen, trig = set(), {}
    for dref in anodes:
        q_net = pm[dref]["3"]
        u, unit = _oneshot_of(pm, values, q_net)
        assert (u, unit) not in seen, f"both AND legs read the same one-shot ({u} Q pin {unit[3]}): LINK_VALID needs both one-shots"
        seen.add((u, unit))
        a, b, rd, _q, cext, _rc = unit
        assert pm[u][a] == "DGND" and pm[u][cext] == "DGND", f"{u}: A on {pm[u][a]}, CEXT on {pm[u][cext]}"
        trig[pm[u][b]] = u
        por = pm[u][rd]
        assert _bridge(nets, pm, por, "+5V_FIB") and _bridge(nets, pm, por, "DGND", "C"), (
            f"{u} RD pin {rd} on {por}: not the power-up RC (p.15 Fig 14)")
    assert set(trig) == {"HUB_RX", "MCU_HEARTBEAT"}, f"the one-shots trigger on {sorted(trig)}, expected HUB_RX and MCU_HEARTBEAT"
    assert _bridge(nets, pm, "MCU_HEARTBEAT", "DGND"), "MCU_HEARTBEAT has no pull-down: it floats while the MCU is in reset"
    assert any(values.get(r) == MCU_VALUE for r, _p, _f in nets["MCU_HEARTBEAT"]), "no MCU GPIO drives MCU_HEARTBEAT"
    # levels: low = VOL + VF at the pull-up's current, cold; high = +5V_FIB low end less 8 x IIH
    (rp,) = _bridge(nets, pm, LINK_VALID, "+5V_FIB")
    r, tol = _ohms(values[rp]), _tol(values[rp])
    i_ma = (g["p5v_fib_max_v"] - g["vol_max_v"]) / (r * (1 - tol)) * 1e3
    low = g["vol_max_v"] + _vf_max(d["vf_max_rows"], i_ma) + g["vf_cold_add_v"]
    assert low < tm["v_il_max_v"], f"{LINK_VALID} low reaches {low:.2f} V, over the switch's VIL {tm['v_il_max_v']} V"
    n_sel = len([1 for x, _p, _f in nets[LINK_VALID] if values.get(x) == TMUX_VALUE])
    high = g["p5v_fib_min_v"] - n_sel * tm["i_ih_max_ua"] * 1e-6 * r * (1 + tol)
    assert high > tm["v_ih_min_v"], f"{LINK_VALID} high is {high:.2f} V, under VIH {tm['v_ih_min_v']} V"
    assert g["rp2350_voh_min_v"] > g["v_ih_hct_v"], "the heartbeat GPIO's VOH is under the 74HCT123's VIH"
    return {"low_v": low, "high_v": high, "hub": trig["HUB_RX"], "heartbeat": trig["MCU_HEARTBEAT"]}


def test_link_valid_needs_both(nets, values, params):
    r = _check_link_valid_needs_both(nets, values, params)
    assert r["low_v"] < 0.8 and r["high_v"] > 1.3


def test_link_valid_fires_when_both_legs_read_one_oneshot(nets, values, params):
    bad = dict(nets)
    bad["LINK_Q_HB"] = [n for n in nets["LINK_Q_HB"] if n[0] != "D52"]
    bad["LINK_Q_HUB"] = list(nets["LINK_Q_HUB"]) + [("D52", "3", "")]
    with pytest.raises(AssertionError, match=r"LINK_VALID needs both one-shots"):
        _check_link_valid_needs_both(bad, values, params)


def test_link_valid_fires_without_the_heartbeat(nets, values, params):
    """The second one-shot triggered by HUB_RX too: the MCU could hang with the gate open."""
    bad = dict(nets)
    bad["MCU_HEARTBEAT"] = [n for n in nets["MCU_HEARTBEAT"] if n[:2] != ("U90", "10")]
    bad["HUB_RX"] = list(nets["HUB_RX"]) + [("U90", "10", "B")]
    with pytest.raises(AssertionError, match=r"expected HUB_RX and MCU_HEARTBEAT"):
        _check_link_valid_needs_both(bad, values, params)


def test_link_valid_fires_on_one_leg(nets, values, params):
    bad = dict(nets)
    bad[LINK_VALID] = [n for n in nets[LINK_VALID] if n[0] != "D52"]
    with pytest.raises(AssertionError, match=r"expected two BAT54S anodes"):
        _check_link_valid_needs_both(bad, values, params)


def _trtrig_ns(r_kohm: float, c_pf: float) -> float:
    """74HC_HCT123 p.10 note 3, VCC = 5.0 V, typical."""
    return 30 + 0.19 * r_kohm * c_pf ** 0.9 + 13 * r_kohm ** 1.05


def _check_oneshot_timeout(nets, values, params) -> dict[str, tuple[float, float]]:
    """Each one-shot's REXT (from +5V_FIB) and CEXT (to DGND) on its REXT/CEXT pin, read from the
    netlist: tW = K x REXT x CEXT at the K bounds and the parts' tolerances is <= 5 ms, CEXT is
    over the formula's 10 nF floor, and the window between the retrigger time and the shortest
    pulse holds the heartbeat's and the hub's longest gap between rising edges."""
    pm = _pinmap(nets)
    g = params["sentinel_gate"]
    k_lo, k_hi = g["k_bounds"]
    out = {}
    for u in _refs(values, ONESHOT_VALUE):
        for unit in ONESHOT_UNITS:
            rc = pm[u].get(unit[5], "")
            if not rc.startswith("LINK_RC"):
                continue
            (rx,) = _bridge(nets, pm, rc, "+5V_FIB")
            (cx,) = _bridge(nets, pm, rc, "DGND", "C")
            r, rt = _ohms(values[rx]) / 1e3, _tol(values[rx])
            c, ct = _farads(values[cx]) * 1e12, g["cext_tol"]
            assert "C0G" in values[cx], f"{cx} ({values[cx]}): the timing capacitor is not C0G"
            assert c * (1 - ct) > 10_000, f"{cx}: {values[cx]} is under the formula's 10 nF floor (p.10 note 2)"
            t_max = k_hi * r * (1 + rt) * c * (1 + ct) * 1e-6
            t_min = k_lo * r * (1 - rt) * c * (1 - ct) * 1e-6
            rtrig = g["t_rtrig_factor"] * _trtrig_ns(r * (1 + rt), c * (1 + ct)) * 1e-6
            assert t_max <= g["t_w_limit_ms"], f"{u} unit on {rc}: tW reaches {t_max:.2f} ms, past {g['t_w_limit_ms']} ms"
            gap = max(g["heartbeat_gap_max_ms"], g["hub_gap_max_ms"])
            assert t_min - rtrig >= gap, (
                f"{u} unit on {rc}: {t_min:.2f} ms shortest pulse less {rtrig:.2f} ms retrigger leaves "
                f"{t_min - rtrig:.2f} ms, under the {gap} ms longest edge gap")
            out[rc] = (t_min, t_max)
    assert len(out) == 2, f"found {sorted(out)} one-shot timing nets, expected two"
    return out


def test_oneshot_timeout(nets, values, params):
    r = _check_oneshot_timeout(nets, values, params)
    assert all(lo == pytest.approx(1.366, abs=0.01) and hi == pytest.approx(3.08, abs=0.01) for lo, hi in r.values())


def test_oneshot_timeout_fires_on_a_slow_rc(nets, values, params):
    """470k: tW up to 6.6 ms, past 5 ms."""
    with pytest.raises(AssertionError, match=r"past 5.0 ms"):
        _check_oneshot_timeout(nets, dict(values) | {"R306": "470k"}, params)


def test_oneshot_timeout_fires_on_a_fast_rc(nets, values, params):
    """100k: the shortest pulse no longer outlasts the retrigger time plus a heartbeat gap."""
    with pytest.raises(AssertionError, match=r"longest edge gap"):
        _check_oneshot_timeout(nets, dict(values) | {"R305": "100k"}, params)


# ---------------------------------------------------------------------------
# 3c. the hub channels' reconstruction filters (Task 5b item 5, ruling 162 (f))
# ---------------------------------------------------------------------------
def _solve(a: list[list[complex]], b: list[complex]) -> list[complex]:
    """Gaussian elimination with partial pivoting; the filter networks are 3 nodes at most."""
    n = len(b)
    m = [list(row) + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        assert abs(m[p][c]) > 1e-30, "singular filter network"
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            k = m[r][c] / m[c][c]
            for j in range(c, n + 1):
                m[r][j] -= k * m[c][j]
    x = [0j] * n
    for r in reversed(range(n)):
        x[r] = (m[r][n] - sum(m[r][j] * x[j] for j in range(r + 1, n))) / m[r][r]
    return x


def _part_value(values, params, ref: str, corner) -> float:
    """A resistor's ohms or a capacitor's farads, at its tolerance edge when `corner` is -1 or +1:
    resistors at their marked tolerance (1 % unmarked, `_tol`), C0G capacitors at [hub_reconstruction]
    c0g_tol and any other capacitor at cap_tol_unmarked. `corner` may be a {ref: -1/0/+1} map (a
    mixed corner, Task 5c fix round 1); a part it does not name is nominal."""
    v, hr = values[ref], params["hub_reconstruction"]
    corner = corner.get(ref, 0) if isinstance(corner, dict) else corner
    if ref.startswith("R"):
        return _ohms(v) * (1 + corner * _tol(v))
    tol = hr["c0g_tol"] if "C0G" in v else hr["cap_tol_unmarked"]
    return _farads(v) * (1 + corner * tol)


def _filter_stages(nets, values, params, path, corner=0) -> list[dict]:
    """The traced path cut into its passive stages, each ended by an active part (an op-amp's +
    input or an INA105's +In) or by the NI pin. Per stage: the nodes between the stage's driven
    input and that active input, the R and C parts among them read from the netlist, and the one
    node the stage hands on. A part from a stage node to the op-amp's output is a Sallen-Key
    feedback path, allowed only on a follower (output = + input). An INA105's +In loads its node
    with 2 x 25 kohm ([ina105] internal_resistor_kohm). A part from a stage node to any other net is
    a branch the model does not see, and fails."""
    pm = _pinmap(nets)
    ina_load = 2 * params["ina105"]["internal_resistor_kohm"] * 1e3
    stages, start, region = [], path[0][2] if path[0][0] in ("R", "INA") else path[0][3], []
    for e in path + [("END",)]:
        if e[0] == "R":
            region.append(e[3])
            continue
        if e[0] == "OP":
            _, ref, plus, plus_net, out_net = e
            follower = pm[ref][PLUS_TO_OUT[plus][1]] == out_net
            hand_on = plus_net
        elif e[0] == "INA":
            _, ref, plus_net, out_net = e
            follower, hand_on = False, plus_net
        else:
            ref, out_net, follower, hand_on = None, None, False, (region[-1] if region else start)
        nodes = [n for n in dict.fromkeys(region) if n != start]
        idx = {n: i for i, n in enumerate(nodes)}
        size = len(nodes)
        g = [[0.0] * size for _ in range(size)]
        c = [[0.0] * size for _ in range(size)]
        gs, cs = [0.0] * size, [0.0] * size
        seen = set()
        for n in nodes:
            for r, _p, _f in nets[n]:
                if r in seen or r[0] not in "RC" or len(pm[r]) != 2:
                    continue
                seen.add(r)
                a, b = pm[r].values()
                if a not in idx:
                    a, b = b, a
                y = _part_value(values, params, r, corner)
                mat, src = (g, gs) if r[0] == "R" else (c, cs)
                y = 1 / y if r[0] == "R" else y
                for x, other in ((a, b), (b, a)):
                    if x not in idx:
                        continue
                    i = idx[x]
                    mat[i][i] += y
                    if other in idx:
                        mat[i][idx[other]] -= y
                    elif other == start:
                        src[i] += y
                    elif other == out_net:
                        assert follower, f"{r}: a part to {ref}'s output, which is not a follower"
                        mat[i][idx[hand_on]] -= y
                    else:
                        assert other in GROUNDS, f"{r}: {x} reaches {other}, a branch the filter model does not see"
        if e[0] == "INA" and hand_on in idx:
            g[idx[hand_on]][idx[hand_on]] += 1 / ina_load
        stages.append({"nodes": nodes, "g": g, "c": c, "gs": gs, "cs": cs, "parts": sorted(seen),
                       "out": idx.get(hand_on), "active": e[0] if e[0] != "END" else None, "ref": ref})
        start, region = out_net, []
        if e[0] == "END":
            break
    return stages


def _stage_h(st, f: float) -> complex:
    """One stage's transfer from its driven input to the node it hands on, at f (Hz)."""
    if st["out"] is None:
        return 1.0
    s = 2j * math.pi * f
    n = len(st["nodes"])
    a = [[st["g"][i][j] + s * st["c"][i][j] for j in range(n)] for i in range(n)]
    b = [st["gs"][i] + s * st["cs"][i] for i in range(n)]
    return _solve(a, b)[st["out"]]


def _path_h(stages, f: float) -> complex:
    """The path's transfer at f, each stage normalised to its own DC gain: the DC gain of the
    whole path is `_stage_model`'s business (it is 1, test_every_channel_reaches_the_ni_at_unity)."""
    h = 1.0
    for st in stages:
        h *= _stage_h(st, f) / _stage_h(st, 0.0)
    return h


def _zoh(f: float, fs: float) -> float:
    x = math.pi * f / fs
    return 1.0 if x == 0 else abs(math.sin(x) / x)


def _image_bands(params, band_hz: float):
    """Every image m x f_frame +- f (f inside the hub frame's band, 0 .. frame/2; m odd the 2x
    interpolator's images at 50 kHz +- f, m even the DAC's at n x 100 kHz +- f) that folds,
    sampled at the NI's rate, to within `band_hz` of DC: yields the image frequencies (Hz) on a
    grid across each such interval, ends included."""
    hr = params["hub_reconstruction"]
    ff, fn, fmax = hr["frame_hz"], hr["ni_rate_hz"], hr["frame_hz"] / 2
    for m in range(1, 2 * hr["image_orders"] + 1):
        for k in range(0, int((m * ff + fmax) / fn) + 2):
            for sign in (1, -1):
                # sign = +1: image m*ff + f near k*fn  -> f in [k*fn - m*ff - B, k*fn - m*ff + B]
                # sign = -1: image m*ff - f near k*fn  -> f in [m*ff - k*fn - B, m*ff - k*fn + B]
                mid = sign * (k * fn - m * ff)
                lo, hi = max(0.0, mid - band_hz), min(fmax, mid + band_hz)
                if lo > hi:
                    continue
                for i in range(hr["grid_points"] + 1):
                    f = lo + (hi - lo) * i / hr["grid_points"]
                    yield m * ff + sign * f


def _interpolator_taps(params, src: str) -> list[float]:
    """The firmware obligation's taps for one hub channel (Task 5c, rulings 174 and 177):
    [hub_reconstruction] interpolator_of names the channel's FIR, interpolator_taps_q15 holds it,
    over interpolator_q15_one."""
    hr = params["hub_reconstruction"]
    return [t / hr["interpolator_q15_one"] for t in hr["interpolator_taps_q15"][hr["interpolator_of"][src]]]


def _interpolator(f: float, params, taps=None, src: str | None = None) -> float:
    """The firmware's 2x interpolator at f (Hz): zero insertion then the FIR `taps` at the DAC's
    rate, normalised to its DC gain. Without `taps`, `src`'s obligation (ruling 177): the 19-tap
    half-band on the photodiodes and the mics, ruling 162 (f)'s linear [0.5, 1, 0.5] on ACC,
    JOY and AMB. Sample repetition is [1, 1]. Periodic in the DAC's rate."""
    hr = params["hub_reconstruction"]
    taps = _interpolator_taps(params, src) if taps is None else taps
    w = 2 * math.pi * f / hr["dac_update_hz"]
    h = sum(t * complex(math.cos(w * k), -math.sin(w * k)) for k, t in enumerate(taps))
    return abs(h) / abs(sum(taps))


def _image_attenuation_db(nets, values, params, src: str, corner: int = -1, taps=None) -> tuple[float, float]:
    """The least attenuation (dB, the interpolator, the ZOH sinc and the path's filter) of any
    image that folds into `src`'s passband, and the image frequency where it falls. Corner -1:
    every R and C at the low edge of its tolerance, which lifts every pole of these all-pole
    low-passes."""
    hr = params["hub_reconstruction"]
    stages = _filter_stages(nets, values, params, _trace_to_ni(nets, values, src), corner)
    worst = (math.inf, 0.0)
    for fi in _image_bands(params, hr["passband_hz"][src]):
        mag = _interpolator(fi, params, taps, src) * _zoh(fi, hr["dac_update_hz"]) * abs(_path_h(stages, fi))
        db = -20 * math.log10(max(mag, 1e-30))
        worst = min(worst, (db, fi))
    return worst


def _check_hub_reconstruction(nets, values, params, taps=None) -> dict[str, float]:
    hr = params["hub_reconstruction"]
    out, bad = {}, []
    for src in DAC_SRCS:
        db, fi = _image_attenuation_db(nets, values, params, src, taps=taps)
        if db < hr["target_db"]:
            bad.append(f"{src}: the image at {fi / 1e3:.2f} kHz folds into the {hr['passband_hz'][src]:g} Hz passband "
                       f"only {db:.1f} dB down (interpolator, ZOH and filter), under the {hr['target_db']} dB target")
        out[src] = db
    assert not bad, "; ".join(bad)
    if taps is not None:
        return out
    for src, db in out.items():
        assert hr["worst_image_db"][src] == pytest.approx(db, abs=0.05), (
            f"[hub_reconstruction] worst_image_db.{src}: the netlist gives {db:.2f}")
    return out


def test_hub_reconstruction_image_attenuation(nets, values, params):
    """Ruling 162 (f): every image m x 50 kHz +- f of the hub's 50 kS/s frames (m odd, the 2x
    interpolator's; m even, the 100 kS/s DAC's n x 100 kHz) that the NI's 50 kS/s sampling folds
    into a hub channel's passband is >= 40 dB down: the stated interpolator, the ZOH's sinc and
    the netlist's own filter together, with every R and C at the tolerance edge that lifts the
    poles (fix round 1)."""
    _check_hub_reconstruction(nets, values, params)


def test_hub_reconstruction_fires_on_sample_repetition(nets, values, params):
    """Fix round 1: a 2x interpolator that repeats each frame sample fails the photodiodes (and,
    since Task 5c, the mics): the images at 50 kHz + f meet only |cos(pi f / 100 kHz)|."""
    with pytest.raises(AssertionError, match=r"A_PD1: the image at 40\.00 kHz .* only 2\d\.\d dB down"):
        _check_hub_reconstruction(nets, values, params, taps=[1.0, 1.0])


def test_hub_reconstruction_fires_on_a_too_short_fir(nets, values, params):
    """Task 5c (ruling 174), re-derived at 50 kS/s (Task 5e, ruling 180): the 3-tap linear
    interpolator, ruling 162 (f)'s obligation, is too short for the Sallen-Key photodiode filter.
    At 60 kS/s the control was the 70 kHz image (39.56 dB); at 50 kS/s every image folds onto f
    itself, 70 kHz folds to 20 kHz, outside the PD's 10 kHz band, and the worst is the 40 kHz image
    (50 kHz - 10 kHz, folding to the 10 kHz edge), 34.96 dB down at the corner, under 40."""
    with pytest.raises(AssertionError, match=r"A_PD1: the image at 40\.00 kHz .* only 35\.0 dB down"):
        _check_hub_reconstruction(nets, values, params, taps=[0.5, 1.0, 0.5])


def _fir_shape(q: list[int], one: int, name: str) -> None:
    """One interpolator FIR as an implementable obligation: Q15 integers, a symmetric half-band of
    4K - 1 taps; the centre tap is exactly one (the even phase copies each frame sample through)
    and every other even-offset tap is zero; the odd phase (the new mid-points) sums to exactly
    one, so the two phases have the same DC gain and a DC level carries no 50 kHz tone. Symmetric
    means linear phase: one group delay, (N - 1) / 2 updates."""
    n = len(q)
    m = (n - 1) // 2
    assert n % 4 == 3, f"interpolator {name}: {n} taps is not a half-band's 4K - 1"
    assert all(isinstance(t, int) for t in q), f"interpolator {name}: the taps are not integers"
    assert q == q[::-1], f"interpolator {name}: the taps are not symmetric (not linear phase)"
    assert q[m] == one, f"interpolator {name}: the centre tap is {q[m]}, not {one}"
    assert all(q[i] == 0 for i in range(n) if (i - m) % 2 == 0 and i != m), f"interpolator {name}: a non-zero even-phase tap"
    odd = [q[i] for i in range(n) if (i - m) % 2]
    assert sum(odd) == one, f"interpolator {name}: the odd phase sums to {sum(odd)}, not {one} (a 50 kHz tone on DC)"


def _check_interpolator_obligation(params, taps_q15=None) -> dict:
    """Task 5c (rulings 174, 177): the firmware's 2x interpolators as exact obligations, one FIR
    per hub channel (interpolator_of). Each FIR has `_fir_shape`; its tap count and group delay are
    checked keys. The cost counts the half-band channels only: 50,000 mid-points/s each times the
    odd phase's non-zero taps, at a stated cycles-per-tap, against one 150 MHz Cortex-M33. The
    linear channels' mid-point is (a + b) / 2, an add and a shift, and is not counted.
    `taps_q15` replaces the half-band (controls)."""
    hr = params["hub_reconstruction"]
    one = hr["interpolator_q15_one"]
    sets = dict(hr["interpolator_taps_q15"]) | ({} if taps_q15 is None else {"half_band": taps_q15})
    assert set(hr["interpolator_of"]) == set(DAC_SRCS), f"interpolator_of names {sorted(hr['interpolator_of'])}"
    assert set(hr["interpolator_of"].values()) <= set(sets), "interpolator_of names an FIR the TOML does not hold"
    out = {}
    for name, q in sets.items():
        _fir_shape(q, one, name)
        out[name] = {"taps": len(q), "group_delay_us": (len(q) - 1) / 2 / hr["dac_update_hz"] * 1e6}
    hb = sets["half_band"]
    m = (len(hb) - 1) // 2
    n_hb = sum(1 for v in hr["interpolator_of"].values() if v == "half_band")
    out["mac_per_s"] = n_hb * hr["frame_hz"] * sum(1 for i, t in enumerate(hb) if (i - m) % 2 and t)
    out["cpu_fraction"] = out["mac_per_s"] * hr["interpolator_cycles_per_tap"] / hr["mcu_clock_hz"]
    if taps_q15 is not None:
        return out
    for name in sets:
        assert hr["interpolator_taps"][name] == out[name]["taps"], f"[hub_reconstruction] interpolator_taps.{name}: the FIR has {out[name]['taps']}"
        assert hr["interpolator_group_delay_us"][name] == pytest.approx(out[name]["group_delay_us"], abs=0.005), (
            f"[hub_reconstruction] interpolator_group_delay_us.{name}: the taps give {out[name]['group_delay_us']:.2f}")
    assert hr["interpolator_mac_per_s"] == pytest.approx(out["mac_per_s"]), (
        f"[hub_reconstruction] interpolator_mac_per_s: the taps give {out['mac_per_s']:.0f}")
    assert hr["interpolator_cpu_fraction"] == pytest.approx(out["cpu_fraction"], abs=0.0005), (
        f"[hub_reconstruction] interpolator_cpu_fraction: the taps give {out['cpu_fraction']:.4f}")
    assert out["cpu_fraction"] <= hr["interpolator_cpu_limit"], (
        f"interpolator: {out['cpu_fraction']:.1%} of one core, over {hr['interpolator_cpu_limit']:.0%}")
    return out


def test_interpolator_obligation(params):
    _check_interpolator_obligation(params)


def test_interpolator_obligation_fires_on_a_phase_gain_mismatch(params):
    """One LSB off the odd phase's sum: the mid-points' DC gain is not the copied samples', and a
    DC level would carry a 50 kHz tone."""
    q = list(params["hub_reconstruction"]["interpolator_taps_q15"]["half_band"])
    m = len(q) // 2
    q[m - 1] += 1
    q[m + 1] += 1
    with pytest.raises(AssertionError, match=r"odd phase sums to 32770"):
        _check_interpolator_obligation(params, q)


def test_interpolator_obligation_fires_on_an_asymmetric_fir(params):
    q = list(params["hub_reconstruction"]["interpolator_taps_q15"]["half_band"])
    q[0] += 2
    q[2] -= 2
    with pytest.raises(AssertionError, match=r"not symmetric"):
        _check_interpolator_obligation(params, q)


def test_interpolator_obligation_fires_on_a_stale_group_delay(params):
    hr = dict(params["hub_reconstruction"])
    hr["interpolator_group_delay_us"] = dict(hr["interpolator_group_delay_us"]) | {"half_band": 10.0}
    with pytest.raises(AssertionError, match=r"interpolator_group_delay_us\.half_band"):
        _check_interpolator_obligation(dict(params) | {"hub_reconstruction": hr})


def test_interpolator_obligation_fires_on_an_unaffordable_fir(params):
    """The cost check bites: at 80 cycles a tap the half-band on four channels would take 107 % of
    a core."""
    hr = dict(params["hub_reconstruction"]) | {"interpolator_cycles_per_tap": 80.0, "interpolator_cpu_fraction": 1.0667}
    with pytest.raises(AssertionError, match=r"of one core, over"):
        _check_interpolator_obligation(dict(params) | {"hub_reconstruction": hr})


def _settle_updates(taps: list[float], tol: float) -> int:
    """Updates (at the DAC's rate) from a full-scale step's first frame sample entering the causal
    FIR, zero-stuffed, to the last output more than `tol` of the step away from its final value."""
    dc = sum(taps) / 2
    n = 4 * len(taps)
    u = [1.0 if k % 2 == 0 else 0.0 for k in range(n)]
    y = [sum(t * u[k - j] for j, t in enumerate(taps) if k - j >= 0) / dc for k in range(n)]
    late = [k for k, v in enumerate(y) if abs(v - 1) > tol]
    return late[-1] + 1 if late else 0


def _check_joystick_latency(params, of=None) -> dict[str, float]:
    """Ruling 177 (Task 5c fix round 1): the joystick channels' target, sample instant to the
    board's DAC output settled, <= 100 us at the 99.9th percentile (wl-xhub design, e30ca1b, §5.3,
    TARGET). The terms ([joystick_latency]): the hub's conversion and readout, tick to the sample
    in the hub's MCU (Task 5f: 10.1 us, SBAS642A p.9, wl-xhub XH-021); the hub's building of the frame, to its first bit
    (a requirement of wl-xmultitap's: 20 us from the tick, the conversion included); the ADS8588S's own
    third-order low-pass, the joystick and lever anti-alias since wl-xhub's Task 13 (22.1 us, its
    group delay with the cutoff 10 % low, XH-032; 19.9 us typical; no separate hub filter); the
    whole frame on the wire, CRC included, which the board needs before it may write (§8.3); the
    board's decode, CRC check and the DAC's SPI write ([engineering judgment]); the interpolator,
    from the frame sample to its settled output (`_settle_updates` x 10 us) plus up to one update
    period waiting for the next DAC slot; and the DAC's own settling on its 10-V span ([hub_dac] settling_10v_us).
    `of` replaces interpolator_of (the control)."""
    hr, jl = params["hub_reconstruction"], params["joystick_latency"]
    of = hr["interpolator_of"] if of is None else of
    period_us = 1e6 / hr["dac_update_hz"]
    out = {}
    assert "A_LEVER" in jl["scope"] and set(jl["scope"]) <= set(DAC_SRCS), f"[joystick_latency] scope {jl['scope']}"
    for src in jl["scope"]:
        taps = [t / hr["interpolator_q15_one"] for t in hr["interpolator_taps_q15"][of[src]]]
        interp_us = _settle_updates(taps, jl["settle_tol"]) * period_us + period_us
        terms = {"hub conversion": jl["hub_convert_us"], "hub frame build": jl["hub_frame_build_us"], "ADC filter": jl["hub_adc_filter_us"],
                 "wire": jl["frame_wire_us"], "board decode": jl["board_decode_us"],
                 "interpolator": interp_us, "DAC settling": params["hub_dac"]["settling_10v_us"]}
        total = sum(terms.values())
        assert total <= jl["target_us"], (
            f"{src}: {total:.1f} us from sample instant to DAC settled, over the {jl['target_us']:g} us target "
            f"({', '.join(f'{k} {v:.1f}' for k, v in terms.items())})")
        out[src], out[f"{src}.interpolator"] = total, interp_us
    if of is hr["interpolator_of"]:
        assert jl["total_us"] == pytest.approx(out["A_JOY_X"], abs=0.05), f"[joystick_latency] total_us: the terms give {out['A_JOY_X']:.2f}"
        assert jl["interpolator_us"] == pytest.approx(out["A_JOY_X.interpolator"], abs=0.05), (
            f"[joystick_latency] interpolator_us: the taps give {out['A_JOY_X.interpolator']:.2f}")
    return out


def test_joystick_latency(params):
    out = _check_joystick_latency(params)
    jl = params["joystick_latency"]
    assert "hub_antialias_us" not in jl, "the separate hub anti-alias filter is gone (Task 5f, wl-xhub Task 13)"
    assert jl["hub_adc_filter_us"] >= jl["hub_adc_filter_typ_us"], "the budget carries the filter's corner, not its typical value"
    for src in jl["scope"]:
        assert out[src] == pytest.approx(94.5, abs=0.05), f"{src}: {out[src]:.2f} us"
    assert jl["hub_convert_us"] + jl["hub_frame_build_us"] == pytest.approx(params["pulse_breath"]["hub_tick_to_first_bit_us"][1])


def test_joystick_latency_fallback(params):
    """Ruling 182 (b), amending 178 (h): at 12.5 MBd the frame is 7 + 2 n_ch bytes in either fallback
    layout (wl-xhub design 8.3: flag 10 slow word only, 11 digital word only), the lever's position
    (channel 8) is among the nine channels of every frame, and the position's latency is the 25 MBd
    total with the wire term swapped. The pressed bit and the button ride layout 11 only. Channels 9 to 15 (v1.4)
    don't fit the fallback, so the pulse and the breath read "not measured" there (ruling 200)."""
    jl = params["joystick_latency"]
    nbytes = 7 + 2 * jl["fallback_n_ch"]
    wire = nbytes * 10 / jl["fallback_baud_mbd"]
    assert jl["fallback_frame_bytes"] == nbytes and jl["fallback_frame_wire_us"] == pytest.approx(wire, abs=0.005)
    total = _check_joystick_latency(params)["A_JOY_X"] - jl["frame_wire_us"] + wire
    assert jl["fallback_total_us"] == pytest.approx(total, abs=0.05), f"the fallback total is {total:.2f}"
    assert total <= jl["target_us"]


def test_joystick_latency_fires_on_a_slower_adc_filter(params):
    """Control: an ADC filter group delay of 60 us (its cutoff about 3x low) puts the total over 100."""
    jl = dict(params["joystick_latency"]) | {"hub_adc_filter_us": 60.0}
    with pytest.raises(AssertionError, match=r"A_JOY_X: 1\d\d\.\d us from sample instant to DAC settled, over the 100 us target"):
        _check_joystick_latency(dict(params) | {"joystick_latency": jl})


def test_joystick_latency_fires_on_a_total_without_the_frame_build(params):
    """Control: the hub's building of the frame at zero, as the budget had it, does not give the total that is written."""
    jl = dict(params["joystick_latency"]) | {"hub_frame_build_us": 0.0}
    with pytest.raises(AssertionError, match=r"total_us: the terms give 84\.60"):
        _check_joystick_latency(dict(params) | {"joystick_latency": jl})


def test_joystick_latency_fires_on_the_half_band(params):
    """The 19-tap half-band on the joysticks: 17 updates to settle plus the slot, 180 us of
    interpolator alone and 254.5 us in all, past the 100 us target (why ruling 177 splits the
    obligation)."""
    of = dict(params["hub_reconstruction"]["interpolator_of"]) | {"A_JOY_X": "half_band", "A_JOY_Y": "half_band"}
    with pytest.raises(AssertionError, match=r"A_JOY_X: 2\d\d\.\d us from sample instant to DAC settled, over the 100 us target"):
        _check_joystick_latency(params, of)


def _unfiltered(nets, values, src: str) -> dict:
    """`src`'s netlist with its reconstruction filter taken out: the INA105's +In moved onto
    `<src>_DAC` and the filter's parts dropped (the Task 4 netlist)."""
    pm = _pinmap(nets)
    path = _trace_to_ni(nets, values, src)
    ina = next(e for e in path if e[0] == "INA")
    dac = f"{src}_DAC"
    head = path[: path.index(ina)]
    filt = {e[1] for e in head if e[0] == "R"}
    filt |= {r for n in {e[3] for e in head if e[0] == "R"} for r, _p, _f in nets[n] if r[0] == "C"}
    ops = {(e[1], n) for e in head if e[0] == "OP" for n in (e[3], e[4])}     # this unit's pins only
    bad = {n: [x for x in nodes if x[0] not in filt and (x[0], n) not in ops and not (x[0] == ina[1] and x[1] == "3")]
           for n, nodes in nets.items()}
    bad[dac] = bad[dac] + [(ina[1], "3", "+In")]
    assert pm[ina[1]]["3"] != dac
    return bad


def test_hub_reconstruction_unfiltered_acc_no_longer_fires(nets, values, params):
    """Task 5e (ruling 180): the old control, the INA105 straight on A_ACC_DAC (16 dB at 60 kS/s,
    the 120 kHz image onto DC), does not fire at 50 kS/s: every image folds onto f itself, the
    50 kHz linear null and the 100 kHz sinc null leave the 10-200 Hz band 80 dB down with no
    filter at all. Pinned so a rate change back is seen; the firing controls are the PD and mic
    ones above."""
    db, _fi = _image_attenuation_db(_unfiltered(nets, values, "A_ACC"), values, params, "A_ACC")
    assert db == pytest.approx(80.0, abs=0.1)
    assert db >= params["hub_reconstruction"]["target_db"]


def _pd_filter_as(nets, values, kind: str) -> tuple[dict, dict]:
    """The photodiode channels' netlist with their filter put back as an earlier task left it,
    from today's Sallen-Key (Task 5c: `R39` `<pd>_DAC` -> `<pd>_RC1`, Ca `C49` `<pd>_RC1` ->
    `<pd>_NI_BUF`, `R357` -> `<pd>`, Cb `C265` to AGND; R41/C51/R358/C266 on PD2). "rc_rc" is
    Task 5b's (fix round 1): Ca's far end back on AGND, 1.6k / 6.8 nF then 15k / 470 pF. "single"
    is Task 2's: 1.6k / 6.8 nF alone, the buffer's + input on R39's node."""
    pm = _pinmap(nets)
    bad, vals = dict(nets), dict(values)
    for pd in INTAN_SRCS:
        path = _trace_to_ni(nets, values, pd)
        r1, r2 = [e for e in path if e[0] == "R"][:2]
        rc1, buf = r1[3], f"{pd}_NI_BUF"
        (ca,) = [r for r, _p, _f in nets[rc1] if r[0] == "C"]
        (cb,) = [r for r, _p, _f in nets[r2[3]] if r[0] == "C"]
        (pin,) = [p for p, n in pm[ca].items() if n == buf]
        bad[buf] = [x for x in bad[buf] if x[0] != ca]
        bad["AGND"] = [x for x in bad["AGND"] if x[0] != cb or kind == "rc_rc"] + [(ca, pin, "")]
        vals |= {r1[1]: "1.6k", ca: "6.8nF", r2[1]: "15k"}
        if kind == "single":
            bad[rc1] = [x for x in bad[rc1] if x[0] != r2[1]] + [x for x in nets[r2[3]] if x[0] not in (r2[1], cb)]
            bad[r2[3]] = []
    return bad, vals


def test_hub_reconstruction_fires_on_a_single_pole_pd(nets, values, params):
    """The photodiode channels as Task 2 left them, 1.6k / 6.8 nF alone (14.6 kHz): the image of
    25 kHz at 125 kHz folds to 5 kHz, 33 dB down at nominal, short of 40 (why the second pole)."""
    bad, vals = _pd_filter_as(nets, values, "single")
    with pytest.raises(AssertionError, match=r"A_PD1: the image at \d+\.\d\d kHz .* only 3\d\.\d dB down"):
        _check_hub_reconstruction(bad, vals, params)


def _step_response(stages, dt_s: float, horizon_s: float) -> list[float]:
    """The path's response to a unit step at t = 0, backward Euler at dt, stage by stage: each
    stage's handed-on node drives the next stage as an ideal source, every stage normalised to
    its own DC gain."""
    steps = int(round(horizon_s / dt_s))
    u = [0.0] + [1.0] * steps
    for st in stages:
        if st["out"] is None:
            continue
        n = len(st["nodes"])
        a = [[st["g"][i][j] + st["c"][i][j] / dt_s for j in range(n)] for i in range(n)]
        inv = [_solve(a, [1.0 if r == j else 0.0 for r in range(n)]) for j in range(n)]   # columns
        dc = _stage_h(st, 0.0).real
        v, y = [0.0] * n, [0.0]
        for k in range(1, steps + 1):
            rhs = [sum(st["c"][i][j] * v[j] for j in range(n)) / dt_s + st["gs"][i] * u[k]
                   + st["cs"][i] * (u[k] - u[k - 1]) / dt_s for i in range(n)]
            v = [sum((inv[j][i] * rhs[j]).real for j in range(n)) for i in range(n)]
            y.append(v[st["out"]] / dc)
        u = y
    return u


def _check_sentinel_settling(nets, values, params, latency_ms: float | None = None) -> dict[str, float]:
    """Ruling 162 (f): from the moment the gate's one-shot selects the reference, each channel's
    NI pin must reach the -4.90 V threshold inside the gate's 5 ms with the exposure already spent
    (the POR's 4.58 ms, test_dac_readback). The step starts at the DAC's +5 V through the path's
    largest gain and ends at that channel's worst sentinel reading (test_sentinel_threshold_margins),
    the two combined although the 4.58 ms case starts from 0 V (conservative). On top of the
    filter's settling: the switch's transition time and, for every active stage on the path, the
    whole step at its slew rate."""
    hr, h, g = params["hub_reconstruction"], params["hub_dac"], params["sentinel_gate"]
    if latency_ms is None:
        latency_ms = _check_dac_readback(nets, values, params)
    worst = _worst_readings(nets, values, params)
    out = {}
    for src in DAC_SRCS:
        path = _trace_to_ni(nets, values, src)
        m = _stage_model(nets, values, params, path)
        start = h["range_v"][1] * m["g_max"] + m["offset"]
        final = worst[src][0]
        need = (start - h["threshold_v"]) / (start - final)
        y = _step_response(_filter_stages(nets, values, params, path), hr["sim_dt_us"] * 1e-6, hr["sim_horizon_us"] * 1e-6)
        late = [k for k, yk in enumerate(y) if yk < need]
        settle_us = (late[-1] + 1) * hr["sim_dt_us"] if late else 0.0
        assert settle_us < hr["sim_horizon_us"], f"{src}: still above {h['threshold_v']} V at the {hr['sim_horizon_us']} us horizon"
        slew_us = sum((start - final) / hr["slew_v_per_us"][values[e[1]]] for e in path if e[0] in ("OP", "INA"))
        total = latency_ms + (hr["tmux_t_tran_max_us"] + settle_us + slew_us) * 1e-3
        assert total <= g["t_w_limit_ms"], (
            f"{src}: the sentinel reaches {h['threshold_v']} V at the NI {total:.3f} ms after a POR "
            f"({latency_ms:.2f} ms exposure, {settle_us:.0f} us filter, {slew_us:.1f} us slew), past {g['t_w_limit_ms']} ms")
        out[src] = total
    for src, t in out.items():
        assert hr["sentinel_reached_ms"][src] == pytest.approx(t, abs=0.002), (
            f"[hub_reconstruction] sentinel_reached_ms.{src}: the netlist gives {t:.3f}")
    return out


def test_sentinel_settles_within_the_gate_budget(nets, values, params):
    _check_sentinel_settling(nets, values, params)


def test_sentinel_settling_fires_on_a_slow_filter(nets, values, params):
    """The Sallen-Key resistors at 100k (fc 1 kHz): the sentinel takes about 1.2 ms to settle."""
    path = _trace_to_ni(nets, values, "A_ACC")
    sk = {e[1]: "100k" for e in path[: next(i for i, e in enumerate(path) if e[0] == "OP")] if e[0] == "R"}
    with pytest.raises(AssertionError, match=r"A_ACC: the sentinel reaches -4\.9 V at the NI 5\.\d+ ms after a POR"):
        _check_sentinel_settling(nets, dict(values) | sk, params)


def _check_hub_passband(nets, values, params) -> dict[str, float]:
    """Each channel's droop at its passband edge with every R and C at the tolerance edge that
    lowers the poles (corner +1), and the accelerometer's DC error at its 0.25 V level: the
    path's worst gain error and offset (`_stage_model`), well under the 25 mV the levels are
    told apart by."""
    hr = params["hub_reconstruction"]
    out = {}
    for src in DAC_SRCS:
        stages = _filter_stages(nets, values, params, _trace_to_ni(nets, values, src), corner=1)
        d = 20 * math.log10(abs(_path_h(stages, hr["passband_hz"][src])))
        assert hr["droop_db"][src] == pytest.approx(d, abs=0.01), f"[hub_reconstruction] droop_db.{src}: the netlist gives {d:.3f}"
        out[src] = d
    m = _stage_model(nets, values, params, _trace_to_ni(nets, values, "A_ACC"))
    lvl = hr["acc_level_v"]
    err_mv = (max(abs(m["g_max"] - 1), abs(1 - m["g_min"])) * lvl + m["offset"]) * 1e3
    assert hr["acc_dc_error_mv"] == pytest.approx(err_mv, abs=0.005), f"[hub_reconstruction] acc_dc_error_mv: the netlist gives {err_mv:.3f}"
    assert err_mv <= hr["acc_dc_error_limit_mv"], f"A_ACC: {err_mv:.2f} mV of DC error at {lvl} V, over {hr['acc_dc_error_limit_mv']} mV"
    out["acc_dc_error_mv"] = err_mv
    return out


def test_hub_passband(nets, values, params):
    _check_hub_passband(nets, values, params)


def test_hub_passband_fires_on_a_stale_droop(nets, values, params):
    hr = dict(params["hub_reconstruction"]) | {"droop_db": dict(params["hub_reconstruction"]["droop_db"]) | {"A_PD1": -1.67}}
    with pytest.raises(AssertionError, match=r"droop_db\.A_PD1"):
        _check_hub_passband(nets, values, dict(params) | {"hub_reconstruction": hr})


def _band_response_db(nets, values, params, src: str, corner, taps=None) -> tuple[float, float]:
    """The least and the greatest gain (dB) over `src`'s passband, 0 .. passband_hz on
    flat_grid_points + 1 points, of everything between the hub's frames and the NI pin: the
    firmware's interpolator, the DAC's zero-order hold and the netlist's filter. `corner` is
    `_part_value`'s: -1, 0, +1 for every part, or a {ref: -1/0/+1} map."""
    hr = params["hub_reconstruction"]
    stages = _filter_stages(nets, values, params, _trace_to_ni(nets, values, src), corner)
    band, k = hr["passband_hz"][src], hr["flat_grid_points"]
    db = []
    for i in range(k + 1):
        f = band * i / k
        db.append(20 * math.log10(_interpolator(f, params, taps, src) * _zoh(f, hr["dac_update_hz"]) * abs(_path_h(stages, f))))
    return min(db), max(db)


def _filter_parts(nets, values, params, src: str) -> list[str]:
    """The R and C parts of `src`'s filter stages (the stages that hold a capacitor), in
    natural order: the parts whose tolerance moves the response."""
    stages = _filter_stages(nets, values, params, _trace_to_ni(nets, values, src))
    parts = {r for st in stages if any(any(row) for row in st["c"]) or any(st["cs"]) for r in st["parts"]}
    return sorted(parts, key=lambda r: (r[0], int(r[1:])))


def _corner_name(corner: dict) -> str:
    return ", ".join(f"{r} {'+' if v > 0 else '-'}1" for r, v in corner.items())


def _check_pd_flatness(nets, values, params, taps=None) -> dict:
    """Task 5c (the user's decision of 2026-12-19, ruling 174; fix round 1): each photodiode
    channel's response from the hub's frames to the NI pin stays within pd_flatness_limit_db of DC
    over 0 .. 10 kHz, with the interpolator's ripple and droop, the hold's sinc and the filter all
    counted, at nominal and at every one of the 2^n mixed tolerance corners of the filter's n parts
    (16 for the Sallen-Key's Ra, Rb, Ca, Cb): the all-low and all-high corners are not the worst
    for a two-pole section whose Q moves with the R and C ratios."""
    hr = params["hub_reconstruction"]
    lim = hr["pd_flatness_limit_db"]
    out, bad = {}, []
    for src in INTAN_SRCS:
        parts = _filter_parts(nets, values, params, src)
        lo_n, hi_n = _band_response_db(nets, values, params, src, 0, taps)
        worst, peak = (lo_n, "nominal"), (hi_n, "nominal")
        slow = _band_response_db(nets, values, params, src, 1, taps)[0]
        for signs in itertools.product((-1, 1), repeat=len(parts)):
            corner = dict(zip(parts, signs))
            lo, hi = _band_response_db(nets, values, params, src, corner, taps)
            worst = min(worst, (lo, _corner_name(corner)))
            peak = max(peak, (hi, _corner_name(corner)))
        if worst[0] < -lim or peak[0] > lim:
            bad.append(f"{src} (worst corner {worst[1]}): {worst[0]:.2f} .. {peak[0]:+.2f} dB over 0 .. "
                       f"{hr['passband_hz'][src] / 1e3:g} kHz, outside +-{lim} dB")
        out[src] = {"nominal": lo_n, "slow": slow, "worst": worst[0], "worst_corner": worst[1],
                    "peak": peak[0], "corners": 2 ** len(parts)}
    assert not bad, "; ".join(bad)
    if taps is not None:
        return out
    got = out["A_PD1"]
    for name in ("nominal", "slow", "worst"):
        assert hr["pd_response_db"][name] == pytest.approx(got[name], abs=0.005), (
            f"[hub_reconstruction] pd_response_db.{name}: the netlist gives {got[name]:.3f}")
    assert hr["pd_response_worst_corner"] == got["worst_corner"], (
        f"[hub_reconstruction] pd_response_worst_corner: the netlist gives {got['worst_corner']!r}")
    assert out["A_PD2"]["worst"] == pytest.approx(got["worst"], abs=0.001), "A_PD2's worst corner differs from A_PD1's"
    assert hr["pd_response_peak_db"] == pytest.approx(max(o["peak"] for o in out.values()), abs=0.005), (
        f"[hub_reconstruction] pd_response_peak_db: the netlist gives {max(o['peak'] for o in out.values()):.4f}")
    assert got["corners"] == 16, f"A_PD1: {got['corners']} corners, expected the Sallen-Key's 16"
    return out


def test_pd_flatness(nets, values, params):
    _check_pd_flatness(nets, values, params)


def test_pd_flatness_fires_on_the_linear_interpolator(nets, values, params):
    """Ruling 162 (f)'s linear interpolator droops 0.87 dB at 10 kHz on its own (cos^2(pi/10)):
    with the hold and today's filter the slow corner is -1.37 dB, the worst mixed corner -1.53."""
    with pytest.raises(AssertionError, match=r"A_PD1 \(worst corner .*\): -1\.\d\d"):
        _check_pd_flatness(nets, values, params, taps=[0.5, 1.0, 0.5])


def test_pd_flatness_fires_on_task_5bs_filter(nets, values, params):
    """The half-band cannot rescue Task 5b's RC-RC (1.6k / 6.8 nF, 15k / 470 pF): -3.12 dB of
    filter at the slow corner, -3.26 with the hold."""
    bad, vals = _pd_filter_as(nets, values, "rc_rc")
    with pytest.raises(AssertionError, match=r"A_PD1 \(worst corner .*\): -3\.\d\d"):
        _check_pd_flatness(bad, vals, params, taps=_interpolator_taps(params, "A_PD1"))


def _hub_sk_corners(hp: dict) -> list[tuple[str, float, float]]:
    """(name, f0, Q) of the hub's Sallen-Key at nominal and at each of the 16 mixed corners of its
    parts (R1, R2 at +-r_tol, the two capacitors at +-c_tol). The table's f0 and Q are scaled by each
    corner's ratio to the parts' nominal, so a control that changes f0 or Q moves every corner."""
    def fq(r1, r2, c1, c2):
        g = math.sqrt(r1 * r2 * c1 * c2)
        return 1 / (2 * math.pi * g), g / (c2 * (r1 + r2))
    r, c1, c2 = hp["sk_r_ohm"], hp["sk_c_out_nf"] * 1e-9, hp["sk_c_gnd_nf"] * 1e-9
    f_nom, q_nom = fq(r, r, c1, c2)
    out = [("hub nominal", hp["f0_hz"], hp["q"])]
    for a, b, cc, d in itertools.product((-1, 1), repeat=4):
        rt, ct = hp["sk_r_tol"], hp["sk_c_tol"]
        f, q = fq(r * (1 + a * rt), r * (1 + b * rt), c1 * (1 + cc * ct), c2 * (1 + d * ct))
        name = f"hub R1 {a:+d}, R2 {b:+d}, C_out {cc:+d}, C_gnd {d:+d}"
        out.append((name, hp["f0_hz"] * f / f_nom, hp["q"] * q / q_nom))
    return out


def _hub_pd_db(hp: dict, f: float, f0: float, q: float, adc_scale: float = 1.0) -> float:
    """The hub's photodiode path (dB, to DC): TIA pole, Sallen-Key (f0, Q), the ADC's own
    Butterworth low-pass at its typical cutoff x `adc_scale`. [hub_pd_filter]."""
    tia = 1 / abs(1 + 1j * f * 2 * math.pi * hp["tia_rf_ohm"] * hp["tia_cf_pf"] * 1e-12)
    x = f / f0
    sk = 1 / abs(1 - x * x + 1j * x / q)
    fc = hp["adc_filter_fc_typ_hz"] * adc_scale
    adc = 1 / math.sqrt(1 + (f / fc) ** (2 * hp["adc_filter_order"]))
    return 20 * math.log10(tia * sk * adc)


def _check_pd_end_to_end(nets, values, params, hub=None, adc_scale: float = 1.0) -> dict:
    """Task 5f (c): hub plus board, over 0 .. 10 kHz, within pd_flatness_limit_db of DC. The hub's
    path ([hub_pd_filter]) times the board's (interpolator, hold and netlist filter), every board
    corner (nominal and the filter's 16 mixed corners) against every hub corner (nominal and the
    Sallen-Key's 16). `hub` replaces the table (the control). Returns each channel's worst point."""
    hr = params["hub_reconstruction"]
    hp = params["hub_pd_filter"] if hub is None else hub
    lim = hr["pd_flatness_limit_db"]
    hubs = _hub_sk_corners(hp)
    out, bad = {}, []
    for src in INTAN_SRCS:
        parts = _filter_parts(nets, values, params, src)
        corners = [0] + [dict(zip(parts, sg)) for sg in itertools.product((-1, 1), repeat=len(parts))]
        band, k = hr["passband_hz"][src], hr["flat_grid_points"]
        freqs = [band * i / k for i in range(k + 1)]
        worst = (0.0, 0.0, "", "")
        for corner in corners:
            stages = _filter_stages(nets, values, params, _trace_to_ni(nets, values, src), corner)
            board = [20 * math.log10(_interpolator(f, params, None, src) * _zoh(f, hr["dac_update_hz"]) * abs(_path_h(stages, f)))
                     for f in freqs]
            for name, f0, q in hubs:
                for f, bdb in zip(freqs, board):
                    tot = bdb + _hub_pd_db(hp, f, f0, q, adc_scale)
                    if abs(tot) > abs(worst[0]):
                        worst = (tot, f, _corner_name(corner) if corner else "board nominal", name)
        if abs(worst[0]) > lim:
            bad.append(f"{src} (worst corner {worst[2]}; {worst[3]}): {worst[0]:+.2f} dB at {worst[1] / 1e3:g} kHz, "
                       f"outside +-{lim} dB end to end")
        out[src] = {"worst_db": worst[0], "at_hz": worst[1], "board_corner": worst[2], "hub_corner": worst[3],
                    "board_corners": len(corners) - 1, "hub_corners": len(hubs) - 1}
    assert not bad, "; ".join(bad)
    return out


def test_pd_end_to_end(nets, values, params):
    out = _check_pd_end_to_end(nets, values, params)
    assert out["A_PD1"]["board_corners"] == 16 and out["A_PD1"]["hub_corners"] == 16
    assert out["A_PD1"]["worst_db"] == pytest.approx(out["A_PD2"]["worst_db"], abs=0.001)
    # wl-xhub's -0.56 dB (hub +0.10, board -0.66 at 10 kHz): ours is the least gain over the whole band
    assert out["A_PD1"]["worst_db"] == pytest.approx(params["hub_pd_filter"]["xhub_end_to_end_db"], abs=0.05)
    # and with the ADC's cutoff 10 % low, wl-xhub's -0.77 dB: still inside the limit
    low = 1 - params["hub_pd_filter"]["adc_filter_fc_tol"]
    out_low = _check_pd_end_to_end(nets, values, params, adc_scale=low)
    assert out_low["A_PD1"]["worst_db"] == pytest.approx(-0.77, abs=0.05)
    # the ADC's passband shape is inferred (see [hub_pd_filter]): its droop at 10 kHz as modeled, and how
    # much more the 1 dB limit tolerates, pinned so a change of model shows
    hp, lim = params["hub_pd_filter"], params["hub_reconstruction"]["pd_flatness_limit_db"]
    droop = lambda sc: -10 * math.log10(1 + (1e4 / (hp["adc_filter_fc_typ_hz"] * sc)) ** (2 * hp["adc_filter_order"]))
    assert hp["adc_droop_10k_db"]["typical"] == pytest.approx(droop(1), abs=0.0006)
    assert hp["adc_droop_10k_db"]["low_cutoff"] == pytest.approx(droop(low), abs=0.0006)
    assert hp["adc_droop_tolerance_db"]["typical"] == pytest.approx(lim - abs(out["A_PD1"]["worst_db"]), abs=0.005)
    assert hp["adc_droop_tolerance_db"]["low_cutoff"] == pytest.approx(lim - abs(out_low["A_PD1"]["worst_db"]), abs=0.005)


def test_hub_pd_sallen_key_parts_give_the_stated_f0_and_q(params):
    hp = params["hub_pd_filter"]
    g = math.sqrt(hp["sk_r_ohm"] ** 2 * hp["sk_c_out_nf"] * 1e-9 * hp["sk_c_gnd_nf"] * 1e-9)
    f0, q = 1 / (2 * math.pi * g), g / (hp["sk_c_gnd_nf"] * 1e-9 * 2 * hp["sk_r_ohm"])
    assert f0 == pytest.approx(hp["f0_hz"], rel=0.005), f"the parts give f0 {f0:.0f} Hz"
    assert q == pytest.approx(hp["q"], rel=0.005), f"the parts give Q {q:.3f}"
    tia_hz = 1 / (2 * math.pi * hp["tia_rf_ohm"] * hp["tia_cf_pf"] * 1e-12)
    assert tia_hz == pytest.approx(88.4e3, rel=0.005)


def test_pd_end_to_end_fires_on_a_hub_filter_at_q_half(nets, values, params):
    """Control: the hub's Sallen-Key at Q 0.5 droops the 10 kHz point 1.5 dB on its own."""
    hub = dict(params["hub_pd_filter"]) | {"q": 0.5}
    with pytest.raises(AssertionError, match=r"A_PD1 \(worst corner .*\): -[12]\.\d\d dB at 10 kHz, outside"):
        _check_pd_end_to_end(nets, values, params, hub)


def test_pd_end_to_end_fires_on_a_hub_filter_at_10_khz(nets, values, params):
    """Control: f0 10 kHz puts the hub's -3 dB near the band's top (the end-to-end response is -2.35 dB at
    10 kHz), well outside +-1 dB."""
    hub = dict(params["hub_pd_filter"]) | {"f0_hz": 10000.0}
    with pytest.raises(AssertionError, match=r"A_PD1 \(worst corner .*\): -2\.\d\d dB at 10 kHz, outside"):
        _check_pd_end_to_end(nets, values, params, hub)


def _group_delay_us(stages, f: float, df: float = 1.0) -> float:
    """-d(phase)/d(omega) of the path at f (us), a central difference over +-df Hz."""
    p1, p2 = (math.atan2(h.imag, h.real) for h in (complex(_path_h(stages, f - df)), complex(_path_h(stages, f + df))))
    dp = (p2 - p1 + math.pi) % (2 * math.pi) - math.pi
    return -dp / (2 * math.pi * 2 * df) * 1e6


def _check_pd_delay(nets, values, params) -> dict[str, float]:
    """Task 5c (ruling 174): each photodiode board path's fixed delay at 10 kHz, the group delay
    from a DAC update to the NI pin: the filter's, from the netlist at the nominal and the slow
    corner, plus the zero-order hold's half an update period (5 us at 100 kS/s). The firmware
    interpolator's delay is separate (`_check_interpolator_obligation`)."""
    hr = params["hub_reconstruction"]
    hold_us = 0.5 / hr["dac_update_hz"] * 1e6
    out = {}
    for src in INTAN_SRCS:
        for corner, name in ((0, "nominal"), (1, "slow")):
            st = _filter_stages(nets, values, params, _trace_to_ni(nets, values, src), corner)
            d = out[f"{src}.{name}"] = _group_delay_us(st, hr["passband_hz"][src]) + hold_us
            assert hr["pd_delay_us"][name] == pytest.approx(d, abs=0.05), (
                f"[hub_reconstruction] pd_delay_us.{name}: {src}'s netlist gives {d:.2f}")
    return out


def test_pd_delay(nets, values, params):
    _check_pd_delay(nets, values, params)


def test_pd_delay_fires_on_task_5bs_filter(nets, values, params):
    """Task 5b's RC-RC has a different delay (13.06 us of filter nominal, 18.06 with the hold)."""
    bad, vals = _pd_filter_as(nets, values, "rc_rc")
    with pytest.raises(AssertionError, match=r"pd_delay_us\.nominal: A_PD1's netlist gives 18\.06"):
        _check_pd_delay(bad, vals, params)


def test_filter_model_fires_on_an_unseen_branch(nets, values, params):
    """A resistor from a filter node to +12V is a branch the model would otherwise drop."""
    path = _trace_to_ni(nets, values, "A_ACC")
    node = path[0][3]
    bad = dict(nets) | {node: list(nets[node]) + [("R9999", "1", "")], "+12V": list(nets["+12V"]) + [("R9999", "2", "")]}
    with pytest.raises(AssertionError, match=r"R9999: .* reaches \+12V"):
        _filter_stages(bad, dict(values) | {"R9999": "10k"}, params, path)


# ---------------------------------------------------------------------------
# 4. ACC_TRIG at the sentinel
# ---------------------------------------------------------------------------
def _vf_max(rows, i_ma: float) -> float:
    """VF max at i_ma, log-linear between the datasheet's adjacent max rows ([bat54slt1g]
    vf_interpolation, engineering judgment); below the first row the first row bounds it."""
    if i_ma <= rows[0][0]:
        return rows[0][1]
    for (i0, v0), (i1, v1) in itertools.pairwise(rows):
        if i_ma <= i1:
            return v0 + (v1 - v0) * (math.log10(i_ma) - math.log10(i0)) / (math.log10(i1) - math.log10(i0))
    raise AssertionError(f"{i_ma:.1f} mA is past the datasheet's last row")


def _check_acc_trig_defined_at_sentinel(nets, values, params, *, members=None) -> dict:
    """U54 IN4+ (ACC_TRIG_FB) stays >= -0.25 V over 0..50 C with A_ACC anywhere down to the
    sentinel, from the netlist's active clamp (fix rounds 2-3, ruling 159 (p)): an OPA192 whose
    -IN (ACC_CLAMP_FB) reaches the node through an isolation resistor, holding it at
    ACC_CLAMP_LVL (a divider from -12V) through a BAV199 section, with a capacitor on the node
    for the amplifier's recovery and V- on a shallow rail. Checked, in order: the level against
    -0.25 V and against the lowest threshold (0 V) less the LM339's offset; the steady clamp at
    the sentinel; the leakage shift against the hysteresis; the loop's phase margin in every
    member of the macro-model family ([acc_clamp], hardware/gen/acc_clamp_model.py), whose
    conservative members are confirmed against TI's own Table 3; and the step to the sentinel,
    simulated in every member: its minimum, a flat tail and no cut-off after the clamp engages
    (a relaxation)."""
    pm = _pinmap(nets)
    h, a = params["hub_dac"], params["acc_clamp"]
    bav, ina, ref = params["bav199lt1g"], params["ina105"], params["lm4040"]
    fb = "ACC_TRIG_FB"
    (r117,) = [r for r, p, _f in nets["A_ACC"] if r.startswith("R") and _other(pm, r, "A_ACC") == fb]
    (r118,) = _bridge(nets, pm, fb, "ACC_TRIG")
    assert ("U54", "11") in {(r, p) for r, p, _f in nets[fb]}, "ACC_TRIG_FB is not U54's IN4+"
    amps = sorted(r for r in pm if values.get(r) == a["amp_mpn"])
    assert len(amps) == 1, f"no {a['amp_mpn']} (the clamp amplifier) on the board: {amps}"
    (u,) = amps
    out, vneg, lvl, x = pm[u]["1"], pm[u]["2"], pm[u]["3"], pm[u]["4"]
    assert pm[u]["5"] == "+12V", f"{u} V+ on {pm[u]['5']}"
    diodes = [r for r, p, _f in nets[x] if values.get(r) == "BAV199" and p == "3" and pm[r].get("1") == out]
    assert len(diodes) == 1, f"{x}: no BAV199 section from {u}'s output (anode) to its -IN (cathode)"
    if x == fb:
        riso_ohm, riso_tol = 0.0, 0.0       # fix round 2's topology: the node's capacitor in the loop
    else:
        risos = _bridge(nets, pm, x, fb)
        assert len(risos) == 1, f"{x}: expected one resistor to {fb}, found {risos}"
        riso_ohm, riso_tol = _ohms(values[risos[0]]), _tol(values[risos[0]])
    lo_v, hi_v = ref["n12_window_v"]
    if vneg == "-12V":
        rail_negs = [-hi_v, -lo_v]
    else:
        vd = [r for r, p, _f in nets[vneg] if values.get(r) == "BAT54S" and p == "2" and pm[r].get("1") == "AGND"]
        assert len(vd) == 1, f"{u} V- on {vneg}, which is neither -12V nor a BAT54S pair below AGND"
        rail_negs = list(a["vn_v"])
        (rvn,) = _bridge(nets, pm, vneg, "-12V")
        i_bias_min = (lo_v - abs(a["vn_v"][0])) / (_ohms(values[rvn]) * (1 + _tol(values[rvn]))) * 1e3
        assert i_bias_min > a["opa192_iq_max_ma"], (
            f"{rvn} carries {i_bias_min:.2f} mA at the least, under {u}'s {a['opa192_iq_max_ma']} mA: {vneg} would rise")
    assert lo_v + max(rail_negs) >= 0 and lo_v - max(rail_negs) >= a["opa192_vs_min_v"]
    (rt,) = _bridge(nets, pm, lvl, "-12V")
    (rb,) = _bridge(nets, pm, lvl, "AGND")
    (cn,) = _bridge(nets, pm, fb, "AGND", "C")
    assert "C0G" in values[cn], f"{cn} ({values[cn]}) is not C0G"
    vos = a["opa192_vos_max_uv"] * 1e-6
    t_r, t_b = _ohms(values[rt]), _ohms(values[rb])
    k_max = t_b * (1 + _tol(values[rb])) / (t_b * (1 + _tol(values[rb])) + t_r * (1 - _tol(values[rt])))
    k_min = t_b * (1 - _tol(values[rb])) / (t_b * (1 - _tol(values[rb])) + t_r * (1 + _tol(values[rt])))
    lvl_lo = -hi_v * k_max - vos                     # the most negative the node is held at
    lvl_hi = -lo_v * k_min + vos                     # the least negative
    assert lvl_lo >= a["requirement_v"], f"U54 IN4+ is held at {lvl_lo:.3f} V, under {a['requirement_v']} V"
    assert lvl_hi < -lm_vio(a), (
        f"the clamp holds the node at {lvl_hi * 1e3:.1f} mV, within the LM339's {a['lm339_vio_max_mv']} mV "
        f"offset of the lowest threshold (0 V): a negative A_ACC could read as over it")
    # the steady clamp: the sentinel's current through R117 also crosses the isolation resistor
    v_src = ((abs(h["sentinel_v"]) + max(h["dac_error_v"], ref["source_error_mv"] * 1e-3)) * (1 + ina["gain_error_max_pct"] / 100)
             + (h["ina105_vos_max_uv"] + h["ina105_vos_drift_uv_per_c"] * h["temp_excursion_c"]) * 1e-6)
    r117_min = _ohms(values[r117]) * (1 - _tol(values[r117]))
    r117_max = _ohms(values[r117]) * (1 + _tol(values[r117]))
    r118_min = _ohms(values[r118]) * (1 - _tol(values[r118]))
    riso_max = riso_ohm * (1 + riso_tol)
    n_ss = (lvl_lo - riso_max * v_src / r117_min) / (1 + riso_max / r117_min)
    assert n_ss >= a["requirement_v"], f"the steady clamp holds U54 IN4+ at {n_ss:.3f} V, under {a['requirement_v']} V"
    # leakage with the node at or above the level: the diode reverse biased, the amplifier's -IN
    shift_mv = (bav["i_r_max_150c_na"] + a["opa192_ib_max_na"]) * 1e-9 * r117_max * 1e3
    hyst_mv = 3.3 * _ohms(values[r117]) / (_ohms(values[r117]) + _ohms(values[r118])) * 1e3
    assert shift_mv < hyst_mv, f"the clamp's leakage shifts ACC's trigger {shift_mv:.1f} mV, past its {hyst_mv:.1f} mV hysteresis"
    # the loop, D50 conducting: every member of the family, every operating point
    fam = acm.family(a) if members is None else members
    c_nom, c_tol = _farads(values[cn]), a["cap_tol"]
    r_node = r117_min * r118_min / (r117_min + r118_min)
    c_x = (a["opa192_zic_pf"] + a["opa192_zid_pf"]) * 1e-12
    pms = []
    for m in fam:
        for i_d in a["pm_currents_a"]:
            for nvt in a["diode_nvt_v"]:
                for c in (c_nom * (1 - c_tol), c_nom * (1 + c_tol)):
                    pm_deg = acm.phase_margin(a=m, rd=nvt / i_d, riso=riso_ohm * (1 - riso_tol), c_node=c,
                                              r_node=r_node, c_d=a["bav199_cd_max_pf"] * 1e-12, c_x=c_x)
                    assert pm_deg >= a["pm_min_deg"], (
                        f"the clamp loop's phase margin is {pm_deg:.1f} deg (under {a['pm_min_deg']:g}) in {m} at "
                        f"{i_d * 1e6:g} uA, n VT {nvt * 1e3:g} mV, {c * 1e9:.2f} nF")
                    pms.append(pm_deg)
    # Fix round 4: the 45 deg criterion holds from D50 at pm_currents_a's floor (10 uA) up. Below
    # it the loop need only be stable, and is: a positive margin in every member. And there the
    # clamp supplies less than the floor current, so with it gone entirely the node would sit
    # no lower than the level less that current across R312 and R117 || R118; whatever the loop
    # does at such currents, U91 reaches the node only through D50 (it can only source) and R312.
    pm_low = []
    for m in fam:
        for i_d in a["pm_currents_low_a"]:
            for nvt in a["diode_nvt_v"]:
                for c in (c_nom * (1 - c_tol), c_nom * (1 + c_tol)):
                    pm_deg = acm.phase_margin(a=m, rd=nvt / i_d, riso=riso_ohm * (1 - riso_tol), c_node=c,
                                              r_node=r_node, c_d=a["bav199_cd_max_pf"] * 1e-12, c_x=c_x)
                    assert pm_deg > a["pm_low_min_deg"], (
                        f"the clamp loop is unstable ({pm_deg:.1f} deg) in {m} at {i_d * 1e6:g} uA, under the criterion's floor")
                    pm_low.append(pm_deg)
    i_floor = min(a["pm_currents_a"])
    r118_max = _ohms(values[r118]) * (1 + _tol(values[r118]))
    n_unclamped = lvl_lo - i_floor * (riso_max + r117_max * r118_max / (r117_max + r118_max))
    assert n_unclamped >= a["requirement_v"], (
        f"below {i_floor * 1e6:g} uA, where the 45 deg criterion is not applied, the node with no clamp at all "
        f"could sit at {n_unclamped:.3f} V, under {a['requirement_v']} V")
    optimism = {m: acm.table3_optimism(m, a["table3_rows"]) for m in fam}
    conservative = [m for m, o in optimism.items() if o <= a["calibrated_optimism_max_deg"]]
    assert conservative, "no member of the family is as conservative as TI's own Table 3: the family is not anchored"
    # the step to the sentinel, in every member (the output impedance's corner is a
    # small-signal term only), from the most negative rail, the lowest level, the smallest
    # capacitor and the derated recovery
    sims = []
    for fp2, ro in sorted({(m.fp2_hz, m.ro_ohm) for m in fam}):
        for nvt, vf in zip(a["diode_nvt_v"], a["diode_vf_1ma_v"]):
            tr = acm.simulate(a=acm.Amp(a["gbw_hz"], fp2, math.inf, ro), riso=riso_ohm * (1 + riso_tol),
                              c_node=c_nom * (1 - c_tol), r117=r117_min, r118=r118_min, v_trig=0.0,
                              lvl=lvl_lo, v_src=-v_src, rail_pos=lo_v, rail_neg=min(rail_negs),
                              sr=a["opa192_sr_v_per_us"] / a["recovery_derate"] * 1e6,
                              t_or=a["opa192_t_or_ns"] * a["recovery_derate"] * 1e-9,
                              nvt=nvt, vf_1ma=vf, fb_on_node=(x == fb), t_end=a["t_end_us"] * 1e-6)
            s = acm.summarize(tr)
            where = f"(fp2 {fp2 / 1e6:g} MHz, Ro {ro:g} ohm, n VT {nvt * 1e3:g} mV)"
            assert s["n_min"] >= a["requirement_v"], (
                f"U54 IN4+ falls to {s['n_min']:.3f} V in the step to the sentinel {where}, under {a['requirement_v']} V")
            assert not s["cut_off_again"], f"D50 cuts off again after the clamp engages {where}: the clamp relaxes"
            assert s["tail_pp"] * 1e3 <= a["tail_pp_max_mv"], f"the clamped node still moves {s['tail_pp'] * 1e3:.2f} mV {where}"
            assert s["n_min"] >= max(rail_negs) - a["opa192_vcm_below_vneg_v"], f"{x} leaves {u}'s input range {where}"
            sims.append(s)
    i_ma = (v_src - abs(lvl_lo)) / r117_min * 1e3
    assert i_ma < bav["vf_max_mv_rows"][0][0], f"the clamp current {i_ma:.2f} mA is past the BAV199's first VF row"
    return {"lvl": (lvl_lo, lvl_hi), "n_ss": n_ss, "shift_mv": shift_mv, "hyst_mv": hyst_mv,
            "pm_min": min(pms), "pm_low_min": min(pm_low), "n_unclamped": n_unclamped, "n_min": min(s["n_min"] for s in sims), "n_end": min(s["n_end"] for s in sims),
            "conservative": len(conservative), "i_ma": i_ma}


def lm_vio(a) -> float:
    return a["lm339_vio_max_mv"] * 1e-3


def _rewire(nets, moves: dict) -> dict:
    """A copy of nets with (ref, pin) nodes moved: {(ref, pin): new_net}."""
    out = {n: [x for x in nodes if (x[0], x[1]) not in moves] for n, nodes in nets.items()}
    for nodes in nets.values():
        for x in nodes:
            if (x[0], x[1]) in moves:
                out.setdefault(moves[(x[0], x[1])], []).append(x)
    return out


def test_acc_trig_defined_at_sentinel(nets, values, params):
    r = _check_acc_trig_defined_at_sentinel(nets, values, params)
    a = params["acc_clamp"]
    assert r["lvl"] == pytest.approx(a["level_v"], abs=5e-4)
    assert r["n_ss"] == pytest.approx(a["steady_min_v"], abs=5e-4)
    assert r["n_min"] == pytest.approx(a["transient_min_v"], abs=5e-4)
    assert r["pm_min"] == pytest.approx(a["pm_min_result_deg"], abs=0.1)
    assert r["shift_mv"] == pytest.approx(a["leak_shift_mv"], abs=0.01)
    assert r["pm_low_min"] == pytest.approx(a["pm_low_result_deg"], abs=0.1)
    assert r["n_unclamped"] == pytest.approx(a["unclamped_floor_v"], abs=5e-4)


def test_acc_trig_fires_on_a_criterion_floor_too_high(nets, values, params):
    """Scoping the 45 deg criterion to 20 uA and up: with the clamp gone below that, the node could
    sit near -0.26 V, so the scope no longer covers what is left out."""
    a = dict(params["acc_clamp"]) | {"pm_currents_a": [20e-6, 100e-6, 0.5e-3, 1e-3]}
    with pytest.raises(AssertionError, match=r"below 20 uA, .* could sit at -0\.26"):
        _check_acc_trig_defined_at_sentinel(nets, values, dict(params) | {"acc_clamp": a})


def test_phase_margin_refuses_a_crossing_outside_the_band():
    """Fix round 4: a loop already under unity at 1 Hz used to read 90 deg."""
    m = acm.Amp(10e6, 15e6, math.inf, 1000.0)
    with pytest.raises(acm.OutOfBand, match=r"below the band"):
        acm.phase_margin(a=m, rd=1e15, riso=200.0, c_node=6.8e-9, r_node=9.9e3)


def test_acc_trig_fires_without_the_clamp(nets, values, params):
    bad = {n: [x for x in nodes if values.get(x[0]) != params["acc_clamp"]["amp_mpn"]] for n, nodes in nets.items()}
    with pytest.raises(AssertionError, match=r"no OPA192IDBVR \(the clamp amplifier\)"):
        _check_acc_trig_defined_at_sentinel(bad, values, params)


def test_acc_trig_fires_on_a_level_too_low(nets, values, params):
    """4.7k under the 100k holds the node near -0.57 V."""
    with pytest.raises(AssertionError, match=r"is held at -0\.5"):
        _check_acc_trig_defined_at_sentinel(nets, dict(values) | {"R311": "4.7k"}, params)


def test_acc_trig_fires_on_a_level_too_close_to_the_threshold(nets, values, params):
    """47 ohm holds the node at about -5 mV, inside the LM339's 9 mV offset of a 0 V threshold."""
    with pytest.raises(AssertionError, match=r"within the LM339's 9.0 mV"):
        _check_acc_trig_defined_at_sentinel(nets, dict(values) | {"R311": "47"}, params)


def test_acc_trig_fires_on_a_large_isolation_resistor(nets, values, params):
    """1k: the sentinel's 0.5 mA across it puts the steady clamp near -0.55 V."""
    with pytest.raises(AssertionError, match=r"the steady clamp holds U54 IN4\+ at -0\.5"):
        _check_acc_trig_defined_at_sentinel(nets, dict(values) | {"R312": "1k"}, params)


def test_acc_trig_fires_on_a_leaky_diode(nets, values, params):
    """A BAT54's 27 uA at 85 C and 5 V (Nexperia Fig. 2, typical) in the BAV199's place."""
    bav = dict(params["bav199lt1g"]) | {"i_r_max_150c_na": 27000.0}
    with pytest.raises(AssertionError, match=r"leakage shifts ACC's trigger"):
        _check_acc_trig_defined_at_sentinel(nets, values, dict(params) | {"bav199lt1g": bav})


def test_acc_trig_fires_on_fix_round_2s_loop(nets, values, params):
    """The review's finding: U91's -IN and D50's cathode on the node itself, so C223 is inside the
    loop. Every member of the family gives a few degrees of phase margin."""
    bad = _rewire(nets, {("U91", "4"): "ACC_TRIG_FB", ("D50", "3"): "ACC_TRIG_FB"})
    with pytest.raises(AssertionError, match=r"phase margin is [0-9.]+ deg \(under 45\)"):
        _check_acc_trig_defined_at_sentinel(bad, values, params)


def test_acc_trig_fires_on_a_small_capacitor(nets, values, params):
    """1 nF: the loop's margin falls under 45 deg and the node falls below -0.25 V in the step."""
    with pytest.raises(AssertionError, match=r"phase margin|falls to"):
        _check_acc_trig_defined_at_sentinel(nets, dict(values) | {"C223": "1nF C0G"}, params)


def test_acc_trig_fires_on_a_deep_negative_rail(nets, values, params):
    """U91's V- back on -12V: recovering from -12.6 V, the node falls below -0.25 V."""
    bad = _rewire(nets, {("U91", "2"): "-12V"})
    with pytest.raises(AssertionError, match=r"falls to -0\.2[6-9]"):
        _check_acc_trig_defined_at_sentinel(bad, values, params)


def test_acc_trig_fires_on_an_unanchored_family(nets, values, params):
    """A family with only optimistic members (Ro 375 ohm with a 3 MHz roll-off, up to 38 deg
    over TI's Table 3) is refused rather than trusted."""
    a = params["acc_clamp"]
    fam = [acm.Amp(a["gbw_hz"], fp2, 3.0e6, 375.0) for fp2 in a["model_fp2_hz"]]
    with pytest.raises(AssertionError, match=r"no member of the family is as conservative"):
        _check_acc_trig_defined_at_sentinel(nets, values, params, members=fam)


# ---------------------------------------------------------------------------
# 5. the microcontroller
# ---------------------------------------------------------------------------
def _mcu_pin_net(nets, values, fn: str) -> str:
    mcu = _one(values, MCU_VALUE)
    hits = sorted({n for n, nodes in nets.items() for r, _p, f in nodes if r == mcu and f == fn})
    assert len(hits) == 1, f"{mcu} {fn}: on {hits}"
    return hits[0]


def _check_mcu_support(nets, values, params) -> None:
    rp = params["rp2350"]
    pm = _pinmap(nets)
    assert values[_one(values, MCU_VALUE)] == rp["mpn"] and rp["internal_flash"], "not the internal-flash RP2354"
    xin, xout = _mcu_pin_net(nets, values, "XIN"), _mcu_pin_net(nets, values, "XOUT")
    xtal = _one(values, rp["crystal_mpn"])
    a, b = pm[xtal]["1"], pm[xtal]["3"]
    assert {pm[xtal]["2"], pm[xtal]["4"]} == {"DGND"}
    assert a == xin, f"crystal pin 1 on {a}, not XIN's {xin}"
    (rs,) = _bridge(nets, pm, xout, b)
    assert _ohms(values[rs]) == rp["crystal_series_r_ohms"], f"{rs} {values[rs]} in series with XOUT"
    for node in (a, b):
        caps = _bridge(nets, pm, node, "DGND", "C")
        assert len(caps) == 1 and _farads(values[caps[0]]) == pytest.approx(rp["crystal_cap_pf"] * 1e-12), (
            f"crystal node {node}: load capacitors {[(c, values[c]) for c in caps]}, expected one "
            f"{rp['crystal_cap_pf']:g} pF")
    lx, fb = _mcu_pin_net(nets, values, "VREG_LX"), _mcu_pin_net(nets, values, "VREG_FB")
    assert _mcu_pin_net(nets, values, "DVDD") == fb, "DVDD is not on VREG_FB's net"
    (l1,) = _bridge(nets, pm, lx, fb, "L")
    assert values[l1] == f"{rp['inductor_uh']:g}uH"
    vin, avdd = _mcu_pin_net(nets, values, "VREG_VIN"), _mcu_pin_net(nets, values, "VREG_AVDD")
    for node in (vin, fb, avdd):
        caps = [c for c in _bridge(nets, pm, node, "DGND", "C") if _farads(values[c]) == pytest.approx(rp["vreg_cap_uf"] * 1e-6)]
        assert caps, f"no {rp['vreg_cap_uf']} uF on {node}"
    (ravdd,) = _bridge(nets, pm, vin, avdd)
    assert _ohms(values[ravdd]) == rp["vreg_avdd_r_ohms"]
    ss = _mcu_pin_net(nets, values, "~{QSPI_SS}")
    (rb,) = [r for r, _p, _f in nets[ss] if r.startswith("R")]
    assert _ohms(values[rb]) == rp["bootsel_series_r_ohms"]
    bootsel = _other(pm, rb, ss)
    assert bootsel == "MCU_BOOTSEL"
    sws = [r for r, _p, _f in nets[bootsel] if r.startswith("SW")]
    assert len(sws) == 1 and _other(pm, sws[0], bootsel) == "DGND", "no BOOTSEL button to DGND"
    swclk, swdio = _mcu_pin_net(nets, values, "SWCLK"), _mcu_pin_net(nets, values, "SWDIO")
    js = {r for r, _p, _f in nets[swclk] if r.startswith("J")} & {r for r, _p, _f in nets[swdio] if r.startswith("J")}
    assert len(js) == 1, f"no single SWD header on {swclk} and {swdio}"
    (j,) = js
    assert pm[j] == {"1": swclk, "2": "DGND", "3": swdio}, f"{j}: {pm[j]}"
    run = _mcu_pin_net(nets, values, "RUN")
    assert _bridge(nets, pm, run, "+3V3_FIB"), "RUN has no pull-up to +3V3_FIB"
    for fn in ("IOVDD", "ADC_AVDD", "USB_OTP_VDD", "QSPI_IOVDD", "VREG_VIN"):
        assert _mcu_pin_net(nets, values, fn) == "+3V3_FIB", fn
    n_dec = len([c for c in _bridge(nets, pm, "+3V3_FIB", "DGND", "C") if values[c] == "100nF"])
    n_dec_core = len([c for c in _bridge(nets, pm, fb, "DGND", "C") if values[c] == "100nF"])
    assert n_dec_core >= 3, f"{n_dec_core} x 100 nF on DVDD, the guide puts one per DVDD pin (3)"
    assert n_dec >= 8, f"{n_dec} x 100 nF on +3V3_FIB"


def test_mcu_support(nets, values, params):
    _check_mcu_support(nets, values, params)


def test_mcu_support_fires_without_a_load_capacitor(nets, values, params):
    bad = dict(nets)
    bad["MCU_XIN"] = [n for n in nets["MCU_XIN"] if not n[0].startswith("C")]
    with pytest.raises(AssertionError, match=r"load capacitors"):
        _check_mcu_support(bad, values, params)


def _booth_nets(nets, values) -> set[str]:
    new = {r for r in _refs(values, MCU_VALUE) + _refs(values, DAC_VALUE) + _refs(values, ADC_VALUE)}
    new |= set(_refs(values, "HFBR-1414TZ") + _refs(values, "HFBR-2412TZ"))
    out = {n for n, nodes in nets.items() if any(r in new for r, _p, _f in nodes)}
    out |= {n for n in nets if re.match(r"(HUB_|SPK_|DAC_|DAC\d_|AADC_|MCU_|U8\d_)", n)}
    return out - GROUNDS - RAILS - {"I2C_SCL", "I2C_SDA"} - {f"{s}_DAC" for s in DAC_SRCS} - {
        "AO_L_TPC", "AO_R_TPC", "AO_GND_TPC"}


def _check_mcu_takes_no_pi_gpio(nets, values) -> None:
    touched = sorted(n for n in _booth_nets(nets, values) if any(r == "J7" for r, _p, _f in nets[n]))
    assert not touched, f"booth-fiber nets on the Pi header J7: {touched}"


def test_mcu_takes_no_pi_gpio(nets, values):
    _check_mcu_takes_no_pi_gpio(nets, values)


def test_mcu_takes_no_pi_gpio_fires_on_a_j7_pin(nets, values):
    bad = dict(nets)
    bad["HUB_TX"] = list(nets["HUB_TX"]) + [("J7", "11", "")]
    with pytest.raises(AssertionError, match=r"on the Pi header J7"):
        _check_mcu_takes_no_pi_gpio(bad, values)


def _pullup(nets, pm, values, line: str, what: str) -> tuple[str, float, float]:
    ups = _bridge(nets, pm, line, "+3V3_FIB")
    assert len(ups) == 1, f"{line} has {len(ups) or 'no'} pull-up to +3V3_FIB {ups}: {what}"
    (r,) = ups
    return r, _ohms(values[r]), _tol(values[r])


def _check_miso_pullup(nets, values, params, line: str) -> dict:
    """Fix round 4 (ruling 159 (o)): DAC_MISO's pull-up to the DACs' IOVDD (+3V3_FIB), read from
    the netlist. (1) It loads SDO within the 0.2 mA its VOL is specified at (SLASEH2A p.11), at
    the rail's top. (2) An undriven line (a DAC in its POR delay, or not driving) holds over the
    RP2350's VIH with GPIO16's pad pull-down on (it is on from reset, p.713) at its 36 kohm and
    every pin's leakage sunk, at the rail's bottom. (3) The line charges to VIH, pull-down on or
    off, before DEV-PWDWN (bit 5) of the first reply is sampled: a reply frame always follows the
    read-command frame to the same DAC, so 24 + 18.5 SCLK periods at the read SCLK."""
    h, rp = params["hub_dac"], params["rp2350"]
    pm = _pinmap(nets)
    ref, r, tol = _pullup(nets, pm, values, line, "an SDO that is not driving reads the pad pull-down's zeros")
    v_lo, v_hi = h["iovdd_window_v"]
    vih = rp["vih_min_v"]
    i_sink = (v_hi - h["sdo_vol_max_v"]) / (r * (1 - tol)) * 1e3
    assert i_sink <= h["sdo_iol_spec_ma"], (
        f"{ref} ({values[ref]}) loads SDO with {i_sink:.3f} mA when it drives low, past the "
        f"{h['sdo_iol_spec_ma']} mA its VOL is specified at")
    r_max = r * (1 + tol)
    rpd = rp["rpd_kohm"][0] * 1e3
    n_sdo = len([1 for x, p, _f in nets[line] if values.get(x) == DAC_VALUE and p == h["sdo_pin"]])
    i_leak = (rp["i_in_leak_max_ua"] + n_sdo * h["sdo_hiz_leak_ua"]) * 1e-6
    r_th = r_max * rpd / (r_max + rpd)
    v_off = v_lo - i_leak * r_max                                   # pad pull-down off
    v_on = v_lo * rpd / (r_max + rpd) - i_leak * r_th               # pad pull-down on, at its minimum
    assert v_on >= vih, (
        f"with GPIO16's pull-down on, an undriven {line} sits at {v_on:.3f} V through {ref} ({values[ref]}), "
        f"under the RP2350's VIH {vih} V: it would read zeros")
    c = (n_sdo * h["dac_out_pin_pf"] + h["mcu_pad_pf"] + h["trace_pf"]) * 1e-12
    t_off = r_max * c * math.log(v_off / (v_off - vih))
    t_on = r_th * c * math.log(v_on / (v_on - vih))
    t_avail = (24 + (23 - h["miso_reply_bit"]) + 0.5) / (h["f_sclk_read_max_mhz"] * 1e6)
    assert max(t_off, t_on) <= t_avail, (
        f"an undriven {line} takes {max(t_off, t_on) * 1e6:.2f} us to reach VIH through {ref} ({values[ref]}), "
        f"past the {t_avail * 1e6:.3f} us before DEV-PWDWN is sampled")
    return {"ref": ref, "i_sink_ma": i_sink, "v_on": v_on, "v_off": v_off, "t_on_us": t_on * 1e6,
            "t_off_us": t_off * 1e6, "t_avail_us": t_avail * 1e6}


def _check_dac_sync_pullups(nets, values, params) -> dict[str, float]:
    """Fix round 4 (ruling 159 (o)): through MCU reset, RUN low, BOOTSEL and an SWD halt the
    RP2350's pads are inputs with the pull-down on (p.713), and SDO-EN resets to 1 (SLASEH2A
    p.36), so two SYNCs pulled low would put both SDOs on DAC_MISO. Each SYNC has its own pull-up
    to the DACs' IOVDD that holds it over the DAC's VIH (0.7 x IOVDD, p.11) plus a margin against
    the pad's 36 kohm and the pins' leakage, at both ends of +3V3_FIB; and the MCU still drives
    it under the DAC's VIL. Returns each SYNC's lowest held level."""
    h, rp = params["hub_dac"], params["rp2350"]
    pm = _pinmap(nets)
    rpd = rp["rpd_kohm"][0] * 1e3
    i_leak = (h["dac_input_leak_ua"] + rp["i_in_leak_max_ua"]) * 1e-6
    out = {}
    for u in _refs(values, DAC_VALUE):
        sync = pm[u]["12"]
        ref, r, tol = _pullup(nets, pm, values, sync, "the RP2350's reset pull-down holds this SYNC low")
        r_max = r * (1 + tol)
        r_th = r_max * rpd / (r_max + rpd)
        lows = []
        for v in params["hub_dac"]["iovdd_window_v"]:
            held = v * rpd / (r_max + rpd) - i_leak * r_th
            need = h["dac_vih_frac"] * v + h["cs_margin_v"]
            assert held >= need, (
                f"{ref} ({values[ref]}) holds {sync} at {held:.3f} V against the RP2350's {rpd / 1e3:g} kohm pull-down, "
                f"under the DAC's VIH {h['dac_vih_frac'] * v:.3f} V plus {h['cs_margin_v']} V")
            lows.append(held - h["dac_vih_frac"] * v)
        assert rp["vol_max_v"] <= h["dac_vil_frac"] * h["iovdd_window_v"][0], f"the MCU cannot drive {sync} under the DAC's VIL"
        out[sync] = min(lows)
    assert len(out) == 3, f"expected three SYNCs, found {sorted(out)}"
    assert h["syncs_never_both_low"], "ruling 159 (o) no longer forbids both SYNCs low at once"
    return out


def _check_dac_readback(nets, values, params) -> float:
    """Fix round 3 (ruling 159 (o)): every DAC's SDO reaches the MCU's SPI0 RX, so the firmware
    can see a POR that has powered the channels down behind a valid-looking link. The SDOs share
    one line only because each DAC has its own SYNC and SDO is Hi-Z while SYNC is high
    (SLASEH2A p.31). Fix round 4: the line has a pull-up (`_check_miso_pullup`), and the bound
    counts the POR's 1 ms delay (p.30), inside which a reply may pass whatever it holds. Returns
    the longest a POR can leave the channels at 0 V before the gate selects the reference: the
    POR delay, plus the readback period N (start of one verification to the end of the next),
    plus the heartbeat one-shot's longest pulse."""
    h = params["hub_dac"]
    pm = _pinmap(nets)
    mcu = _one(values, MCU_VALUE)
    dacs = _refs(values, DAC_VALUE)
    assert len(dacs) == 3, dacs
    sdo = {pm[u].get(h["sdo_pin"]) for u in dacs}
    assert len(sdo) == 1 and None not in sdo, f"the DACs' SDOs are on {sorted(map(str, sdo))}, not one line to the MCU"
    (line,) = sdo
    gpio = f"GPIO{h['mcu_miso_gpio']}"
    members = {(r, p) for r, p, _f in nets[line]}
    mcu_pins = [(r, p) for r, p, f in nets[line] if r == mcu and f == gpio]
    assert mcu_pins, f"{line} does not reach the MCU's {gpio} (SPI0 RX)"
    ups = set(_bridge(nets, pm, line, "+3V3_FIB"))
    others = members - {(u, h["sdo_pin"]) for u in dacs} - set(mcu_pins) - {(r, p) for r, p in members if r in ups}
    assert not others, f"{line} also reaches {sorted(others)}"
    syncs = [pm[u]["12"] for u in dacs]
    assert len(set(syncs)) == len(dacs), f"the DACs share SYNC {syncs}: their SDOs would drive {line} together"
    for s in syncs:
        assert any(r == mcu for r, _p, _f in nets[s]), f"SYNC {s} is not an MCU pin"
    assert h["sdo_hiz_while_sync_high"], "SDO is not Hi-Z while SYNC is high: a shared line would contend"
    _check_miso_pullup(nets, values, params, line)
    t_w_max = max(hi for _lo, hi in _check_oneshot_timeout(nets, values, params).values())
    latency = h["t_por_delay_ms"] + h["readback_period_ms"] + t_w_max
    limit = params["sentinel_gate"]["t_w_limit_ms"]
    assert latency <= limit, (
        f"a POR can leave the channels at 0 V for {latency:.2f} ms (its {h['t_por_delay_ms']} ms delay, readback "
        f"every {h['readback_period_ms']} ms, and the heartbeat one-shot's {t_w_max:.2f} ms), past the gate's {limit} ms")
    return latency


def test_dac_readback(nets, values, params):
    assert _check_dac_readback(nets, values, params) == pytest.approx(4.58, abs=0.01)


def test_dac_readback_fires_on_an_open_sdo(nets, values, params):
    bad = {n: [x for x in nodes if not (x[0] == "U81" and x[1] == "9")] for n, nodes in nets.items()}
    with pytest.raises(AssertionError, match=r"not one line to the MCU"):
        _check_dac_readback(bad, values, params)


def test_dac_readback_fires_on_sdo_at_j7(nets, values, params):
    line = _pinmap(nets)["U80"]["9"]
    bad = dict(nets) | {line: list(nets[line]) + [("J7", "21", "")]}
    with pytest.raises(AssertionError, match=r"also reaches \[\('J7', '21'\)\]"):
        _check_dac_readback(bad, values, params)


def test_dac_readback_fires_on_a_shared_sync(nets, values, params):
    cs1 = _pinmap(nets)["U81"]["12"]
    cs0 = _pinmap(nets)["U80"]["12"]
    bad = _rewire_pin(nets, "U81", "12", cs0, cs1)
    with pytest.raises(AssertionError, match=r"share SYNC"):
        _check_dac_readback(bad, values, params)


def test_dac_readback_fires_on_round_3s_period(nets, values, params):
    """Every 1 ms (fix round 3): 1 ms POR delay + 1 + 3.08 ms = 5.08 ms, past the gate's 5 ms."""
    h = dict(params["hub_dac"]) | {"readback_period_ms": 1.0}
    with pytest.raises(AssertionError, match=r"for 5\.08 ms .* past the gate's 5.0 ms"):
        _check_dac_readback(nets, values, dict(params) | {"hub_dac": h})


def test_dac_readback_fires_without_the_miso_pullup(nets, values, params):
    bad = {n: [x for x in nodes if x[0] != "R314"] for n, nodes in nets.items()}
    with pytest.raises(AssertionError, match=r"DAC_MISO has no pull-up to \+3V3_FIB"):
        _check_dac_readback(bad, values, params)


def test_miso_pullup(nets, values, params):
    r = _check_miso_pullup(nets, values, params, "DAC_MISO")
    assert r["ref"] == "R314"
    assert r["i_sink_ma"] == pytest.approx(0.166, abs=0.001)
    assert r["v_on"] == pytest.approx(2.065, abs=0.001)   # Task 5d: three SDOs' leakage (2.089 V with two)
    assert max(r["t_on_us"], r["t_off_us"]) < r["t_avail_us"]


def test_miso_pullup_fires_when_too_strong(nets, values, params):
    """4.7k: 0.63 mA into SDO, past the 0.2 mA its VOL is specified at."""
    with pytest.raises(AssertionError, match=r"loads SDO with 0\.6\d\d mA"):
        _check_miso_pullup(nets, dict(values) | {"R314": "4.7k"}, params, "DAC_MISO")


def test_miso_pullup_fires_when_too_weak(nets, values, params):
    """100k against the pad's 36k pull-down: an undriven line sits at 0.72 V."""
    with pytest.raises(AssertionError, match=r"under the RP2350's VIH"):
        _check_miso_pullup(nets, dict(values) | {"R314": "100k"}, params, "DAC_MISO")


def test_miso_pullup_fires_on_a_heavy_line(nets, values, params):
    """100 pF of trace: the line no longer reaches VIH before DEV-PWDWN is sampled."""
    h = dict(params["hub_dac"]) | {"trace_pf": 100.0}
    with pytest.raises(AssertionError, match=r"before DEV-PWDWN is sampled"):
        _check_miso_pullup(nets, values, dict(params) | {"hub_dac": h}, "DAC_MISO")


def test_dac_sync_pullups(nets, values, params):
    r = _check_dac_sync_pullups(nets, values, params)
    assert set(r) == {"DAC_CS0", "DAC_CS1", "DAC_CS2"}
    assert min(r.values()) == pytest.approx(0.238, abs=0.001)


def test_dac_sync_pullups_fire_without_one(nets, values, params):
    bad = {n: [x for x in nodes if x[0] != "R316"] for n, nodes in nets.items()}
    with pytest.raises(AssertionError, match=r"DAC_CS1 has no pull-up"):
        _check_dac_sync_pullups(bad, values, params)


def test_dac_sync_pullups_fire_when_too_weak(nets, values, params):
    """22k against the RP2350's 36 kohm minimum: 1.96 V, under the DAC's 2.26 V VIH."""
    with pytest.raises(AssertionError, match=r"holds DAC_CS0 at 1\.9\d\d V .* under the DAC's VIH"):
        _check_dac_sync_pullups(nets, dict(values) | {"R315": "22k"}, params)


def test_dac_sync_pullups_fire_inside_the_margin(nets, values, params):
    """12k: over VIH, but by less than the 0.2 V margin."""
    with pytest.raises(AssertionError, match=r"plus 0.2 V"):
        _check_dac_sync_pullups(nets, dict(values) | {"R316": "12k"}, params)


# What a valid reply is (ruling 159 (o), fix round 4; SLASEH2A Table 8-3 p.31).
def _reply_ok(prev_addr: int, frame: int, h: dict) -> bool:
    """The firmware's rule: the reply's bits 23-16 echo the previous frame's read command (RW 1,
    bit 22 as sent, A[5:0]), and its data equals the expected word under the mask."""
    expect = {a: (m, e) for a, m, e in h["reply_expect"]}
    echo = frame >> 16
    if (echo >> 7) & 1 != h["reply_echo_rw"] or (echo >> 6) & 1 != h["reply_echo_bit22"] or echo & 0x3F != prev_addr:
        return False
    mask, want = expect[prev_addr]
    return frame & 0xFFFF & mask == want


def _reply_ok_round_3(prev_addr: int, frame: int, h: dict) -> bool:
    """Fix round 3's rule, for the control: DEV-PWDWN, REF-PWDWN, DACPWDWN[3:0] and TEMP-ALM read 0."""
    bits = {0x03: 1 << 5, 0x04: 1 << 14, 0x09: 0xF, 0x02: 1}
    return frame & bits[prev_addr] == 0


def _check_reply_rule(rule, h: dict) -> int:
    """The rule accepts every register's expected reply; rejects every pattern an undriven line
    can make (monotone: charging through a pull-up, discharging through a pull-down, at any bit,
    including all zeros and all ones); and rejects the reset values a POR leaves behind."""
    reset = {0x03: 0x0AA4, 0x04: 0x4000, 0x09: 0xFFFF}
    n = 0
    for addr, mask, want in h["reply_expect"]:
        echo = (h["reply_echo_rw"] << 7) | (h["reply_echo_bit22"] << 6) | addr
        assert rule(addr, (echo << 16) | want, h), f"the rule refuses register {addr:02X}h's expected reply"
        for k in range(25):
            for frame in ((1 << (24 - k)) - 1, ((1 << k) - 1) << (24 - k)):   # 0^k 1^(24-k), 1^k 0^(24-k)
                assert not rule(addr, frame, h), f"the rule accepts {frame:06X}h, an undriven line, for register {addr:02X}h"
                n += 1
        if addr in reset:
            assert not rule(addr, (echo << 16) | reset[addr], h), f"the rule accepts register {addr:02X}h's POR value"
    return n


def test_reply_rule_rejects_an_undriven_line(params):
    assert _check_reply_rule(_reply_ok, params["hub_dac"]) == 5 * 25 * 2


def test_reply_rule_fires_on_round_3s_rule(params):
    """Round 3 read STATUS, SPICONFIG, GENCONFIG and DACPWDWN (not DEVICEID) and checked bits for 0."""
    h = dict(params["hub_dac"])
    h["reply_expect"] = [row for row in h["reply_expect"] if row[0] != 0x01]
    with pytest.raises(AssertionError, match=r"accepts 000000h, an undriven line, for register 02h"):
        _check_reply_rule(_reply_ok_round_3, h)


def _rewire_pin(nets, ref: str, pin: str, new: str, old: str) -> dict:
    out = dict(nets)
    node = [x for x in nets[old] if x[0] == ref and x[1] == pin]
    out[old] = [x for x in nets[old] if not (x[0] == ref and x[1] == pin)]
    out[new] = list(nets[new]) + node
    return out


def _check_mcu_on_cm5_i2c(nets, values, params) -> None:
    rp, mcp = params["rp2350"], params["mcp4728"]
    assert _mcu_pin_net(nets, values, f"GPIO{rp['i2c_sda_gpio']}") == "I2C_SDA"
    assert _mcu_pin_net(nets, values, f"GPIO{rp['i2c_scl_gpio']}") == "I2C_SCL"
    assert rp["i2c_sda_gpio"] in (0, 4, 8, 12, 16, 20, 24) and rp["i2c_scl_gpio"] == rp["i2c_sda_gpio"] + 1, (
        "not an I2C0 SDA/SCL pair (datasheet p.541)")
    assert "target" in rp["i2c_role"]
    addr = int(rp["i2c_address_7bit"], 16)
    assert 0x08 <= addr <= 0x77, f"0x{addr:02X} is a reserved I2C address"
    assert addr != int(mcp["i2c_address_default"], 16), f"0x{addr:02X} is the MCP4728's address"


def test_mcu_on_cm5_i2c(nets, values, params):
    _check_mcu_on_cm5_i2c(nets, values, params)


def test_mcu_on_cm5_i2c_fires_on_the_dacs_address(nets, values, params):
    p = dict(params) | {"rp2350": dict(params["rp2350"]) | {"i2c_address_7bit": "0x60"}}
    with pytest.raises(AssertionError, match=r"MCP4728's address"):
        _check_mcu_on_cm5_i2c(nets, values, p)


# ---------------------------------------------------------------------------
# 6. the hub and speaker links
# ---------------------------------------------------------------------------
def _gpio_of(nets, values, net: str) -> int:
    mcu = _one(values, MCU_VALUE)
    fns = [f for r, _p, f in nets[net] if r == mcu]
    assert len(fns) == 1, f"{net}: MCU pins {fns}"
    m = re.match(r"GPIO(\d+)", fns[0])
    assert m and 0 <= int(m.group(1)) <= 29, f"{net}: {fns[0]} is not a PIO-capable GPIO (p.541)"
    return int(m.group(1))


def _check_st_tx(nets, values, params, net: str, *, enables: int = 0, if_min_ma: float | None = None,
                 vcc: str = "+5V_FIB", r_extra_ohm: float = 0.0, v_lo: float | None = None,
                 figs: dict | None = None, i_floor: float | None = None) -> tuple[str, str, list[str]]:
    """One HFBR-1414TZ transmitter lit by `net` (ruling 159 (h); Task 5 adds `enables`, ruling 160):
    an AO3400A gated by `net`, its drain on the LED's cathode, then `enables` more AO3400A in
    series below it down to DGND, the LED's anode through the drive resistor to +5V_FIB, a gate
    pull-down on `net`, and the LED current inside its window with every FET's RDS(on) in series.
    Fix round 1: the reward's anode resistor is fed from `vcc`, its load switch's output, whose
    RON `r_extra_ohm` adds to i_min's R. Returns (LED ref, drive resistor, [switch, enables...])."""
    pm = _pinmap(nets)
    tx = params["hfbr_1414tz"]
    gates = [r for r, p, _f in nets[net] if r.startswith("Q") and p == "1" and values[r] == "AO3400A"]
    assert len(gates) == 1, f"{net}: no AO3400A gate"
    (q,) = gates
    chain, s = [q], pm[q]["2"]
    while s != "DGND":
        nxt = [r for r, p, _f in nets[s] if r.startswith("Q") and p == "3" and values[r] == "AO3400A"]
        assert len(nxt) == 1, f"{net}: {chain[-1]}'s source {s} reaches no AO3400A drain and not DGND"
        chain.append(nxt[0])
        s = pm[nxt[0]]["2"]
    assert len(chain) - 1 == enables, (
        f"{net}: {len(chain) - 1} series enable(s) below the switch {chain[1:]}, expected {enables}")
    k = pm[q]["3"]
    leds = [r for r, p, _f in nets[k] if values.get(r) == "HFBR-1414TZ" and p == tx["cathode_pin"]]
    assert len(leds) == 1, f"{net}: the MOSFET's drain {k} reaches no HFBR-1414TZ cathode"
    (u,) = leds
    anode = {pm[u][p] for p in tx["anode_pins"]}
    assert len(anode) == 1, f"{u}: anode pins on {anode}"
    (a,) = anode
    (rd,) = _bridge(nets, pm, a, vcc)
    # The LED current from the netlist's resistor and the datasheet's VF range (AV02-0176EN
    # p.20), +5V_FIB's window and R's tolerance plus its TCR over the element's excursion
    # ([yageo_ac2010], fix round 2 cont.): not the TOML's own results. Every FET in the chain
    # adds its RDS(on) to i_min's R (Task 5: the reward's two enables).
    ac = params["yageo_ac2010"]
    r_ohm = _ohms(values[rd])
    tol = tx["r_tol"] + ac["tcr_ppm_per_c"] * 1e-6 * ac["tcr_span_c"]
    # Task 6 (ruling 161 (m)): the reward passes `v_lo`, +5V_FIB's valid level, the lowest level
    # at which its enable can have it lit, and `figs`, its own section's figures ([reward_tx]).
    lo, hi = tx["supply_v"]
    lo = lo if v_lo is None else v_lo
    figs = tx if figs is None else figs
    i_max = (hi - tx["vf_min_v"]) / (r_ohm * (1 - tol)) * 1e3
    i_min = (lo - tx["vf_max_v"]) / (r_ohm * (1 + tol) + len(chain) * tx["q_rds_on_max_ohm"] + r_extra_ohm) * 1e3
    # Fix round 1: the spare ST transmitter passes `i_floor`, p.15's 43 mA design point for an
    # edge or level line ([fiber_spares]); every other transmitter is held to the 60 mA rows.
    floor = tx["if_guaranteed_ma"] if i_floor is None else i_floor
    assert i_min >= floor, (
        f"{u}: {rd} ({values[rd]}) gives {i_min:.1f} mA at the worst corner, under the "
        f"{floor:g} mA at which the output power and OPB are guaranteed (+5V_FIB at {lo:g} V)")
    assert i_max < tx["if_dc_abs_max_ma"], f"{u}: up to {i_max:.1f} mA, over the {tx['if_dc_abs_max_ma']:g} mA absolute maximum"
    p_w = (i_max / 1e3) ** 2 * r_ohm * (1 - tol)
    assert p_w <= figs["r_drive_dissipation_max_w"] + 5e-4, f"{rd}: {p_w:.3f} W, over its section's figure"
    # The AC2010's rating at the board's hottest ambient, from p.9 Fig. 10's straight line.
    t_amb = ac["board_ambient_max_c"]
    frac = min(1.0, (ac["derating_zero_c"] - t_amb) / (ac["derating_zero_c"] - ac["derating_knee_c"]))
    rated = ac["rated_power_w"] * frac
    assert round(rated, 3) == ac["rated_at_board_max_w"], "[yageo_ac2010] rated_at_board_max_w is stale"
    assert p_w < rated, f"{rd}: {p_w:.3f} W, over the AC2010's {rated:.3f} W at {t_amb:g} C ambient"
    v_r = i_max / 1e3 * r_ohm * (1 - tol)
    assert v_r < min(ac["max_working_v"], (ac["rated_power_w"] * r_ohm) ** 0.5), f"{rd}: {v_r:.2f} V"
    i_typ = (5.0 - tx["vf_typ_v"]) / r_ohm * 1e3
    want_min = figs["if_min_ma"] if if_min_ma is None else if_min_ma
    assert (round(i_typ, 1), round(i_max, 1), round(i_min, 1)) == (figs["if_typ_ma"], figs["if_max_ma"], round(want_min, 1)), (
        f"{rd}: the currents in its section are stale against the netlist: typ {i_typ:.1f}, max {i_max:.1f}, min {i_min:.2f} mA")
    assert {pm[u][p] for p in tx["port_pins"]} == {"DGND"}
    assert _bridge(nets, pm, net, "DGND"), f"{net}: no gate pull-down, the LED could light with the MCU off"
    return u, rd, chain


AFBR_TX, AFBR_RX = "AFBR-1624Z", "AFBR-2624Z"


def _afbr_supply(nets, pm, values, part: dict, u: str, rail: str) -> tuple[str, str]:
    """AV02-4369EN p.7 Figure 2: the part's VCC pin on its own node, with 10 uF and 100 nF to DGND
    there and 1 uH from the rail; nothing else on the node. Returns (node, inductor)."""
    node = pm[u][part["pins"]["VCC"]]
    assert node != rail, f"{u}: VCC (pin {part['pins']['VCC']}) straight on {rail}, not through Figure 2's 1 uH"
    ls = _bridge(nets, pm, node, rail, "L")
    assert len(ls) == 1 and values[ls[0]] == part["inductor"], (
        f"{u}: VCC node {node} reaches {rail} through {[(x, values[x]) for x in ls]}, not one {part['inductor']}")
    caps = _bridge(nets, pm, node, "DGND", "C")
    assert sorted(values[c] for c in caps) == sorted(part["local_caps"]), (
        f"{u}: {node} carries {sorted(values[c] for c in caps)} to DGND, Figure 2 has {sorted(part['local_caps'])}")
    assert {r for r, _p, _f in nets[node]} == {u, ls[0], *caps}, f"{u}: {node} has other parts on it"
    return node, ls[0]


def _check_afbr_hub_link(nets, values, params) -> dict:
    """Task 5b item 3 (ruling 162 (d)): the hub link on an AFBR-1624Z / AFBR-2624Z pair on +3V3_FIB,
    U78's IOVDD, with Figure 2's supply filter and Tx pull-down. HUB_TX straight from GPIO0;
    HUB_RX straight to GPIO1 and the 74HCT123's B input, which keeps LINK_VALID as it was."""
    pm = _pinmap(nets)
    t, r, rp, g = params["afbr_1624z"], params["afbr_2624z"], params["rp2350"], params["sentinel_gate"]
    guard = params["st_rx_pullups"]["guard_v"]
    rail = params["mcu_status_inputs"]["buffer_rail"]           # U78's IOVDD, +3V3_FIB
    v_lo, v_hi = params["st_rx_pullups"]["rail_v"][rail]
    _gpio_of(nets, values, "HUB_TX")
    _gpio_of(nets, values, "HUB_RX")
    # Each part's VCC: the rail less its 1 uH's RDC drop at the part's ICC max, inside p.8's range.
    l_drop = params["sdr0302_1r0"]["rdc_max_ohm"] * max(t["icc_max_ma"], r["icc_max_ma"]) / 1e3
    for part in (t, r):
        assert part["vcc_v"][0] <= v_lo - l_drop and v_hi <= part["vcc_v"][1], (
            f"{rail} {v_lo}-{v_hi} V (less {l_drop * 1e3:.1f} mV in the 1 uH) is outside the AFBR's {part['vcc_v']} V")
    left = [x for net in ("HUB_TX", "HUB_RX") for x, _p, _f in nets[net] if values.get(x) in (TX_VALUE, RX_VALUE)]
    assert not left, f"{left}: an HFBR part is still on the hub link"
    # The transmitter.
    txs = [u for u, p, _f in nets["HUB_TX"] if values.get(u) == AFBR_TX and p == t["pins"]["DIN"]]
    assert len(txs) == 1, f"HUB_TX: no {AFBR_TX} Data In (pin {t['pins']['DIN']})"
    (tx,) = txs
    assert pm[tx][t["pins"]["VEE"]] == "DGND" and {pm[tx][h] for h in t["pins"]["HOUSING"]} == {"DGND"}
    assert pm[tx].get(t["pins"]["NC"], "unconnected-").startswith("unconnected-"), f"{tx}: pin 2 (no pin) is wired"
    _afbr_supply(nets, pm, values, t, tx, rail)
    pds = _bridge(nets, pm, "HUB_TX", "DGND")
    assert len(pds) == 1 and values[pds[0]] == t["data_in_pulldown"], (
        f"HUB_TX: pull-down {[(x, values[x]) for x in pds]}, Figure 2 has {t['data_in_pulldown']}")
    # GPIO0's load: the pull-down at -1 % in parallel with RIN's 2 kohm minimum, at IOVDD's top.
    r_load = 1 / (1 / (_ohms(values[pds[0]]) * 0.99) + 1 / (t["rin_min_kohm"] * 1e3))
    i_ma = v_hi / r_load * 1e3
    assert i_ma <= rp["drive_default_ma"], (
        f"HUB_TX: {i_ma:.2f} mA into {pds[0]} and RIN, over GPIO0's {rp['drive_default_ma']} mA drive")
    assert round(i_ma, 2) == t["din_load_max_ma"], f"[afbr_1624z] din_load_max_ma is stale: {i_ma:.2f}"
    assert rp["voh_min_v"] >= t["vih_min_v"] + guard and rp["vol_max_v"] <= t["vil_max_v"] - guard
    # The GPIO is on the same rail as VCCT, so VIN never exceeds VCCT + 0.5 V (p.8).
    assert v_hi - v_lo <= t["vin_abs_over_vcc_v"]
    # The receiver.
    rxs = [u for u, p, _f in nets["HUB_RX"] if values.get(u) == AFBR_RX and p == r["pins"]["DOUT"]]
    assert len(rxs) == 1, f"HUB_RX: no {AFBR_RX} Data Out (pin {r['pins']['DOUT']})"
    (rx,) = rxs
    assert pm[rx][r["pins"]["VEE"]] == "DGND" and pm[rx][r["pins"]["SPARE"]] == "DGND", (
        f"{rx}: VEER or pin 4 not on DGND (p.6 note 4: pin 4 to signal GND)")
    assert {pm[rx][h] for h in r["pins"]["HOUSING"]} == {"DGND"}
    _afbr_supply(nets, pm, values, r, rx, rail)
    others = [(x, p) for x, p, _f in nets["HUB_RX"] if x != rx]
    passives = [x for x, _p in others if x[0] in "RC"]
    assert not passives, f"HUB_RX: {passives} on the line; the AFBR-2624Z drives it push-pull, dark LOW"
    readers = {x: values.get(x) for x, _p in others}
    assert sorted(readers.values()) == sorted([MCU_VALUE, ONESHOT_VALUE]), f"HUB_RX readers {readers}"
    vih = max(rp["vih_min_v"], g["v_ih_hct_v"])
    vil = min(rp["vil_max_v"], g["v_il_hct_v"])
    assert r["voh_min_v"] >= vih + guard, f"HUB_RX: VOH {r['voh_min_v']} V under VIH {vih} + {guard} V"
    assert r["vol_max_v"] <= vil - guard, f"HUB_RX: VOL {r['vol_max_v']} V over VIL {vil} - {guard} V"
    # VOH max is VCCR + 0.3 V with VCCR on U78's IOVDD rail: under IOVDD + 0.5 V (Table 1680, p.1335).
    voh_max = v_hi + r["voh_max_over_vcc_v"]
    assert r["voh_max_over_vcc_v"] <= rp["vpin_abs_over_iovdd_v"] and voh_max <= rp["vpin_ft_abs_max_v"], (
        f"HUB_RX: VOH up to {voh_max:.2f} V, over U78's IOVDD + {rp['vpin_abs_over_iovdd_v']} V (Table 1680, p.1335)")
    assert 2 * 1.0e-3 <= r["io_abs_max_ma"]                     # two inputs' leakage, 1 uA each
    assert r["dark_level"] == 0
    return {"tx": tx, "rx": rx, "pulldown": pds[0], "gpio0_ma": i_ma}


def _check_hub_and_speaker_links(nets, values, params) -> None:
    _gpio_of(nets, values, "SPK_TX")
    _check_st_tx(nets, values, params, "SPK_TX")
    _check_afbr_hub_link(nets, values, params)


def test_hub_and_speaker_links(nets, values, params):
    _check_hub_and_speaker_links(nets, values, params)


@pytest.mark.parametrize("pulldown", ["", None])
def test_st_transmitter_refuses_no_pulldown(pulldown):
    """The gate pull-down is mandatory (ruling 159 (h)): st_transmitter raises before placing
    anything, so the sheet object is never touched (None stands in for it)."""
    import gen_breakout_booth_fiber as gbf
    with pytest.raises(ValueError, match=r"U99: st_transmitter's gate pull-down is mandatory"):
        gbf.st_transmitter(None, 0.0, 0.0, "U99", "X_TX", "R999", "43", gate_pulldown=pulldown)


def test_hub_and_speaker_links_fire_at_56_ohms(nets, values, params):
    """The original 56 ohm: 46.5 mA at the worst corner (1 % and the AC2010's TCR), under the
    guaranteed 60 mA. Since Task 5b item 3 only the speaker link has an HFBR drive."""
    pm = _pinmap(nets)
    leds = {pm[q]["3"][:-2] for q, p, _f in nets["SPK_TX"] if p == "1" and q.startswith("Q")}
    drives = [r for r in values if r.startswith("R") and "+5V_FIB" in pm.get(r, {}).values()
              and any(n.endswith("_A") and n[:-2] in leds for n in pm[r].values())]
    assert len(drives) == 1
    with pytest.raises(AssertionError, match=r"46\.5 mA at the worst corner"):
        _check_hub_and_speaker_links(nets, dict(values) | {d: "56" for d in drives}, params)


def test_hub_and_speaker_links_fire_on_a_hot_board(nets, values, params):
    """At 125 C ambient the AC2010's rating is 0.265 W (p.9 Fig. 10), under the 0.338 W loading."""
    ac = dict(params["yageo_ac2010"]) | {"board_ambient_max_c": 125.0, "rated_at_board_max_w": 0.265}
    with pytest.raises(AssertionError, match=r"over the AC2010's 0\.265 W at 125 C ambient"):
        _check_hub_and_speaker_links(nets, values, dict(params) | {"yageo_ac2010": ac})


def test_hub_and_speaker_links_fire_on_a_drifting_resistor(nets, values, params):
    """A +-300 ppm/C part over the same 110 C: i_min falls to 59.4 mA."""
    ac = dict(params["yageo_ac2010"]) | {"tcr_ppm_per_c": 300.0}
    with pytest.raises(AssertionError, match=r"59\.\d mA at the worst corner"):
        _check_hub_and_speaker_links(nets, values, dict(params) | {"yageo_ac2010": ac})


def test_hub_and_speaker_links_fire_without_the_gate_pulldown(nets, values, params):
    bad = dict(nets)
    pm = _pinmap(nets)
    (pd,) = _bridge(nets, pm, "SPK_TX", "DGND")
    bad["SPK_TX"] = [n for n in nets["SPK_TX"] if n[0] != pd]
    with pytest.raises(AssertionError, match=r"no gate pull-down"):
        _check_hub_and_speaker_links(bad, values, params)


def test_hub_and_speaker_links_fire_without_the_mcu(nets, values, params):
    mcu = _one(values, MCU_VALUE)
    bad = dict(nets)
    bad["SPK_TX"] = [n for n in nets["SPK_TX"] if n[0] != mcu]
    with pytest.raises(AssertionError, match=r"SPK_TX: MCU pins"):
        _check_hub_and_speaker_links(bad, values, params)


# ---------------------------------------------------------------------------
# 7. the audio ADC
# ---------------------------------------------------------------------------
def _check_audio_adc_on_ao_nets(nets, values, params) -> None:
    pm = _pinmap(nets)
    a = params["audio_adc"]
    adc = _one(values, ADC_VALUE)
    for vin_pin, ao_net, j2_pin in (("13", "AO_L_TPC", "22"), ("14", "AO_R_TPC", "21")):
        assert ("J2", j2_pin) in {(r, p) for r, p, _f in nets[ao_net]}, f"{ao_net} is not J2 pin {j2_pin}"
        vin = pm[adc][vin_pin]
        (cc,) = [r for r, _p, _f in nets[vin] if r.startswith("C")]
        assert _farads(values[cc]) == pytest.approx(a["coupling_cap_uf"] * 1e-6)
        f_node = _other(pm, cc, vin)
        (raa,) = [r for r, _p, _f in nets[f_node] if r.startswith("R")]
        assert _ohms(values[raa]) == a["aa_r_ohms"]
        caa = _bridge(nets, pm, f_node, "AGND", "C")
        assert caa and _farads(values[caa[0]]) == pytest.approx(a["aa_c_nf"] * 1e-9)
        amp_out = _other(pm, raa, f_node)
        ops = [(r, p) for r, p, _f in nets[amp_out] if values.get(r) in OPAMPS]
        assert len(ops) == 1, f"{vin}: {amp_out} has op-amp pins {ops}"
        u, o = ops[0]
        (plus,) = [p for p, (oo, _m) in PLUS_TO_OUT.items() if oo == o]
        pnet, nnet = pm[u][plus], pm[u][PLUS_TO_OUT[plus][1]]
        rin_p = _bridge(nets, pm, ao_net, pnet)
        assert len(rin_p) == 1, f"ADC pin {vin_pin} is not fed from {ao_net} (AO {'0' if j2_pin == '22' else '1'})"
        rin_n = _bridge(nets, pm, "AO_GND_TPC", nnet)
        assert len(rin_n) == 1, f"ADC pin {vin_pin}: the - leg is not AO_GND_TPC"
        (rg,) = _bridge(nets, pm, pnet, "AGND")
        (rf,) = _bridge(nets, pm, nnet, amp_out)
        vals = [_ohms(values[x]) for x in (rin_p[0], rg, rin_n[0], rf)]
        assert vals[0] == vals[2] == a["r_in_ohms"] and vals[1] == vals[3] == a["r_g_ohms"], vals
        gain = vals[3] / vals[2] * a["input_impedance_kohm"] * 1e3 / (a["input_impedance_kohm"] * 1e3 + a["aa_r_ohms"])
        assert gain == pytest.approx(a["gain"], abs=1e-4)
        used = 2 * a["ao_range_v"] * gain
        avail = a["full_scale_vpp_per_vcc"] * a["vcc_v"][0]
        assert used <= avail, f"AO full scale {used:.2f} Vpp over the ADC's {avail:.2f} Vpp"
    for pin, fn in (("6", "AADC_SCKI"), ("7", "AADC_LRCK"), ("8", "AADC_BCLK"), ("9", "AADC_DOUT")):
        assert pm[adc][pin] == fn
        _gpio_of(nets, values, fn)


def test_audio_adc_on_ao_nets(nets, values, params):
    _check_audio_adc_on_ao_nets(nets, values, params)


def test_audio_adc_fires_on_swapped_channels(nets, values, params):
    pm = _pinmap(nets)
    adc = _one(values, ADC_VALUE)
    bad = dict(nets)
    left, right = pm[adc]["13"], pm[adc]["14"]
    bad[left] = [n for n in nets[left] if n[0] != adc] + [(adc, "14", "VINR")]
    bad[right] = [n for n in nets[right] if n[0] != adc] + [(adc, "13", "VINL")]
    with pytest.raises(AssertionError, match=r"is not fed from AO_L_TPC"):
        _check_audio_adc_on_ao_nets(bad, values, params)


# ---------------------------------------------------------------------------
# 8. the converters straddle AGND and DGND, pin by pin
# ---------------------------------------------------------------------------
def _check_converters_straddle_declared(nets, values, straddlers) -> None:
    pm = _pinmap(nets)
    for ref in _refs(values, DAC_VALUE) + _refs(values, ADC_VALUE):
        on = {d: {p for p, n in pm[ref].items() if n == d} for d in ("AGND", "DGND")}
        assert on["AGND"] and on["DGND"] and not (on["AGND"] & on["DGND"]), f"{ref}: AGND {on['AGND']}, DGND {on['DGND']}"
        assert ref in straddlers, f"{ref} is not in check_breakout_placement.STRADDLERS"
        decl = straddlers[ref]
        assert set(decl) == set(pm[ref]), f"{ref}: STRADDLERS declares pins {sorted(set(decl) ^ set(pm[ref]))} wrongly"
        for d in ("AGND", "DGND"):
            wrong = sorted(p for p in on[d] if decl[p] != d)
            assert not wrong, f"{ref}: pins {wrong} are on {d} and declared otherwise"


def test_converters_straddle_declared(nets, values):
    _check_converters_straddle_declared(nets, values, cbp.STRADDLERS)


def test_converters_straddle_declared_fires_on_a_wrong_side(nets, values):
    dac = _refs(values, DAC_VALUE)[0]
    bad = dict(cbp.STRADDLERS)
    bad[dac] = dict(bad[dac]) | {"14": "AGND"}
    with pytest.raises(AssertionError, match=r"are on DGND and declared otherwise"):
        _check_converters_straddle_declared(nets, values, bad)


# ---------------------------------------------------------------------------
# 9. st_receiver's unfitted pull-up (Task 5's Juicer gate)
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols").exists(),
                    reason="needs KiCad's stock symbol library")
def test_st_receiver_leaves_the_pullup_unfitted():
    from kicad_sch import Sch
    import gen_breakout_booth_fiber as g

    s = Sch(project="t", instance_path_prefix="/x", ref_start={"R": 10, "C": 10})
    g.st_receiver(s, 50.8, 50.8, "U900", "JUICER_GATE", None, None, "+3V3_FIB")
    assert s.values["R11"] == "DNP"
    body = "\n".join(s.body)
    block = body[body.index('"R11"') - 400: body.index('"R11"')]
    assert "(dnp yes)" in block
    s2 = Sch(project="t", instance_path_prefix="/x", ref_start={"R": 10, "C": 10})
    g.st_receiver(s2, 50.8, 50.8, "U900", "HUB_RX", "R500", "470", "+3V3_FIB")
    assert s2.values["R500"] == "470" and "R11" not in s2.values


# ---------------------------------------------------------------------------
# 10. Task 5 (ruling 160): the single-line ST ports and what they replace
# ---------------------------------------------------------------------------
CONSTRAINTS = REPO / "hardware" / "breakout" / "constraints.md"
RX_VALUE, TX_VALUE = "HFBR-2412TZ", "HFBR-1414TZ"
LM339B_VALUE, VREF2_VALUE, INV_VALUE = "LM339BIDR", "LM4040AIM3X-2.0/NOPB", "SN74AHCT540PW"
# Every logic reader the receivers' lines meet: (V_IH, input leakage uA), from the TOML sections
# the tests read. A 74x54x passes Ai -> Y(20 - i); the '540 inverts (SCLS268N p.7).
BUFFERS = {"SN74AHCT540PW": True, "SN74LVC541APW": False, "SN74AHCT541PW": False}
# role -> (DATA net, the net the reading is observed on, expected dark level). Ruling 160 (a)-(e).
RX_ROLES = {
    "PD1": ("PD1_FIB", "PD1_COMP", 0),
    "PD2": ("PD2_FIB", "PD2_COMP", 0),
    "CAM_FRAME_EYE": ("CAM_FRAME_EYE_FIB", "CAM_FRAME_EYE", 1),
    "CAM_FRAME_BEH": ("CAM_FRAME_BEH_FIB", "CAM_FRAME_BEH", 1),
    "witness": ("RWD_WIT_CLAMP", "RWD_WIT_PI", 1),
    "status": ("JUICER_STATUS", "JUICER_STATUS_PI", 1),     # Task 5b item 1: U7 A4 -> GPIO19
}
# What each role reads with its receiver unpowered (+5V_FIB absent), the board's rails otherwise up:
# the same leakage bound (ruling 160 (c), [reward_witness_pullup]) on lines pulled up from +5V or
# +3V3; on a line pulled up from +3V3_FIB the reader is unpowered with it.
UNPOWERED: dict[str, str] = {}    # Task 5b item 3: HUB_RX left (AFBR-2624Z, test_afbr_hub_link)


def _reader_figures(params, value: str) -> tuple[float, float] | None:
    """(V_IH as a function of the rail, input leakage in uA) for a reader value, or None."""
    if value in ("SN74AHCT540PW", "SN74AHCT541PW"):
        return 2.0, 1.0                                    # SCLS268N / SCLS269Q p.4-5
    if value == "SN74LVC541APW":
        return params["sn74lvc541a"]["v_ih_min_v"], 5.0    # SCAS298O p.6-7
    if value == MCU_VALUE:
        return params["rp2350"]["vih_min_v"], params["rp2350"]["i_in_leak_max_ua"]
    if value == "BAT54S":
        return None, 2.0                                   # onsemi BAT54SLT1/D p.2
    if value == ONESHOT_VALUE:
        return params["sentinel_gate"]["v_ih_hct_v"], 1.0  # Nexperia 74HC_HCT123 Rev. 10 p.7, II 1.0 uA (VCC 5.5 V)
    return None


def _rx_dark_level(nets, values, params, data_net: str) -> dict:
    """The dark (or unpowered) level on one receiver's DATA net: its pull-up, the leakage of the
    receiver and every reader, and the margin over the strictest reader's V_IH + guard."""
    pm = _pinmap(nets)
    st = params["st_rx_pullups"]
    rxs = [r for r, p, _f in nets[data_net] if values.get(r) == RX_VALUE and p == "6"]
    assert len(rxs) == 1, f"{data_net}: expected one {RX_VALUE} DATA pin, found {rxs}"
    pus = [r for rail in st["rail_v"] for r in _bridge(nets, pm, data_net, rail)]
    assert len(pus) == 1, f"{data_net}: no pull-up to a rail ({pus}): a dark receiver's DATA floats"
    (pu,) = pus
    assert not _bridge(nets, pm, data_net, "DGND"), f"{data_net}: a pull-down: dark would read LOW"
    rail = _other(pm, pu, data_net)
    r = _ohms(values[pu]) * (1 + _tol(values[pu]))
    leak, vih = st["rx_ioh_max_ua"], []
    v_lo, v_hi = st["rail_v"][rail]
    for ref, _p, _f in nets[data_net]:
        if ref in (pu, rxs[0]):
            continue
        fig = _reader_figures(params, values.get(ref, ""))
        assert fig is not None, f"{data_net}: {ref} ({values.get(ref)}) is not a known reader"
        leak += fig[1]
        if fig[0] is not None:
            vih.append(fig[0])
    v_dark = v_lo - r * leak * 1e-6
    need = max(vih) + st["guard_v"]
    assert v_dark >= need, (f"{data_net}: dark reads {v_dark:.3f} V through {pu} ({values[pu]}) at "
                            f"{leak:.1f} uA, under {need:.3f} V: a dark or cut fiber could read lit")
    i_lit = v_hi / (_ohms(values[pu]) * (1 - _tol(values[pu]))) * 1e3
    assert i_lit <= st["vol_test_current_ma"], f"{data_net}: {pu} sinks {i_lit:.2f} mA lit, over the 8 mA of VOL's row"
    return {"pullup": pu, "rail": rail, "v_dark": v_dark, "need": need, "leak_ua": leak}


def _propagate(nets, values, net: str, level: int, target: str) -> int:
    """Carry a logic level from `net` through 74x54x buffers to `target`."""
    pm = _pinmap(nets)
    seen, todo = {net: level}, deque([net])
    while todo:
        n = todo.popleft()
        if n == target:
            return seen[n]
        for ref, p, _f in nets[n]:
            inv = BUFFERS.get(values.get(ref, ""))
            if inv is None or not (2 <= int(p) <= 9):
                continue
            out = pm[ref].get(str(20 - int(p)))
            if out and out not in seen and not out.startswith("unconnected-"):
                seen[out] = seen[n] ^ int(inv)
                todo.append(out)
    raise AssertionError(f"{net} does not reach {target} through the buffers")


def _check_st_receivers_dark_and_unpowered_levels(nets, values, params) -> dict:
    out = {}
    for role, (data, seen_on, want) in RX_ROLES.items():
        lv = _rx_dark_level(nets, values, params, data)
        got = _propagate(nets, values, data, 1, seen_on)
        assert got == want, (f"{role}: a dark receiver makes {seen_on} read {'HIGH' if got else 'LOW'}, "
                             f"expected {'HIGH' if want else 'LOW'} (ruling 160)")
        unpowered = UNPOWERED.get(role) if lv["rail"] == "+3V3_FIB" else ("HIGH" if got else "LOW")
        out[role] = {**lv, "dark": "HIGH" if got else "LOW", "unpowered": unpowered}
    # The witness with +5V_FIB absent and +3V3 present (ruling 160 (c)): AV02-0176EN p.25-26, no
    # clamp from DATA to VCC; the IOH bound taken unpowered, [engineering judgment].
    w = params["reward_witness_pullup"]
    v_juicer = w["v_unpowered_worst_v"]
    r = _ohms(values[out["witness"]["pullup"]]) * 1.01
    assert round(3.135 - r * out["witness"]["leak_ua"] * 1e-6, 3) == v_juicer, "[reward_witness_pullup] is stale"
    assert v_juicer >= w["v_ih_v"] + w["guard_v"], f"RWD_WIT unpowered reads {v_juicer} V: not HIGH"
    return out


def test_st_receivers_dark_and_unpowered_levels(nets, values, params):
    lv = _check_st_receivers_dark_and_unpowered_levels(nets, values, params)
    assert lv["witness"]["unpowered"] == "HIGH" and lv["PD1"]["unpowered"] == "LOW"
    assert lv["CAM_FRAME_EYE"]["dark"] == lv["CAM_FRAME_BEH"]["dark"] == "HIGH"
    assert lv["status"]["dark"] == "HIGH"
    # Task 5b item 1: the status pull-up is on +3V3, so with the fiber branch off it reads HIGH (mark).
    assert lv["status"]["rail"] == "+3V3" and lv["status"]["unpowered"] == "HIGH"
    js = params["juicer_status_pullup"]
    assert round(lv["status"]["v_dark"], 3) == js["v_dark_worst_v"], "[juicer_status_pullup] v_dark_worst_v is stale"
    _check_status_dark_corners(values, params)
    st = params["st_rx_pullups"]
    lo, hi = st["rail_v"]["+3V3"]
    assert round((lo - params["sn74lvc541a"]["v_ih_min_v"] - st["guard_v"]) / (st["rx_ioh_max_ua"] + js["reader_leak_ua"]) * 1e6) == js["r_max_ohm"]
    assert js["r_min_ohm"] <= _ohms(values["R321"]) <= js["r_max_ohm"] and round(hi / 8e-3) == js["r_min_ohm"]


def _check_status_dark_corners(values, params) -> dict:
    """Fix round 1: the status line's dark level at two named corners, R321 at +1 % in both.
    The board's: its own +3V3 minimum, 3.235 V ([st_rx_pullups] rail_v), with the receiver's
    250 uA and U7's 5 uA. wl-juicer draft 2.2's (section 2.2, "dark >= 2.58 V"): its 3.3 V +-5 %,
    3.135 V, with the receiver's 250 uA alone. Both over V_IH 2.0 V + the 0.15 V guard."""
    js, st = params["juicer_status_pullup"], params["st_rx_pullups"]
    r = _ohms(values["R321"]) * 1.01
    leak = st["rx_ioh_max_ua"] * 1e-6
    got = {"board": st["rail_v"]["+3V3"][0] - r * (leak + js["reader_leak_ua"] * 1e-6),
           "draft": js["draft_rail_min_v"] - r * leak}
    assert round(got["board"], 3) == js["v_dark_worst_v"], f"[juicer_status_pullup] v_dark_worst_v: {got['board']:.3f}"
    assert round(got["draft"], 2) == js["v_dark_draft_corner_v"], (
        f"[juicer_status_pullup] v_dark_draft_corner_v is stale: the draft's corner gives {got['draft']:.3f} V")
    floor = params["sn74lvc541a"]["v_ih_min_v"] + st["guard_v"]
    assert min(got.values()) >= floor, f"JUICER_STATUS dark at {min(got.values()):.3f} V, under {floor} V"
    return got


def test_status_dark_corners(values, params):
    got = _check_status_dark_corners(values, params)
    assert got["board"] > got["draft"] > 2.15


def test_status_dark_corners_fire_on_the_board_figure_quoted_as_the_drafts(values, params):
    """The report's first figure, 2.67 V, quoted at the draft's corner: the draft's corner gives 2.5795 V."""
    p = dict(params) | {"juicer_status_pullup": dict(params["juicer_status_pullup"]) | {"v_dark_draft_corner_v": 2.67}}
    with pytest.raises(AssertionError, match=r"the draft's corner gives 2\.579 V"):
        _check_status_dark_corners(values, p)


def test_st_receivers_fire_without_a_pullup(nets, values, params):
    bad = dict(nets)
    bad["PD1_FIB"] = [n for n in nets["PD1_FIB"] if n[0] != "R317"]
    with pytest.raises(AssertionError, match=r"PD1_FIB: no pull-up to a rail"):
        _check_st_receivers_dark_and_unpowered_levels(bad, values, params)


def test_st_receivers_fire_on_an_inverted_sense(nets, values, params):
    """The PD inverter replaced by a non-inverting '541: a dark PD fiber would read as light."""
    with pytest.raises(AssertionError, match=r"PD1: a dark receiver makes PD1_COMP read HIGH"):
        _check_st_receivers_dark_and_unpowered_levels(nets, dict(values) | {"U98": "SN74AHCT541PW"}, params)


def test_st_receivers_fire_on_a_status_pullup_over_the_drafts_bound(nets, values, params):
    """Task 5b item 1: the draft's rule on +3V3 (3.235 V minimum) with U7's 5 uA bounds R321 at 4.25k
    ([juicer_status_pullup]); 4.7k reads 2.02 V dark, under V_IH 2.0 V + 0.15 V."""
    with pytest.raises(AssertionError, match=r"JUICER_STATUS: dark reads"):
        _check_st_receivers_dark_and_unpowered_levels(nets, dict(values) | {"R321": "4.7k"}, params)


def test_st_receivers_fire_on_the_old_witness_pullup(nets, values, params):
    with pytest.raises(AssertionError, match=r"RWD_WIT_CLAMP: dark reads"):
        _check_st_receivers_dark_and_unpowered_levels(nets, dict(values) | {"R265": "15k"}, params)


# --- the reward transmitter ----------------------------------------------------------------
REWARD_VOUT, EN_N, EN_ON = "RWD_TX_VOUT", "RWD_EN_N", "RWD_EN_ON"
SWITCH_VALUE, SUPERVISOR_VALUE, ESD_VALUE = "TPS22918DBVR", "TLV803EA42RDBZR", "USBLC6-2SC6"
U10_VALUE = "SN74AHCT541PW"


RWD_LOCK_OUT, RWD_TX_IN = "RWD_DLVR_TX", "RWD_DLVR_TX2"


def _lockout_gate(nets, values, pm) -> str:
    """The one driver of RWD_DLVR_TX (Task 5g, ruling 192): an SN74HC08 on +5V, RWD_DLVR AND the lockout. Then
    the second lockout (Task 5h, ruling 193): one resistor to RWD_DLVR_TX2, which U10 reads, and D56, a diode that
    can only pull that net down, to the second lockout's output. Nothing else is on RWD_DLVR_TX2."""
    (u,) = [r for r, p, _f in nets[RWD_LOCK_OUT] if values.get(r) == "SN74HC08DR"] or [None]
    assert u, f"{RWD_LOCK_OUT}: no SN74HC08 drives it"
    assert (pm[u]["1"], pm[u]["2"], pm[u]["3"], pm[u]["14"]) == ("RWD_LOCK_Q", "RWD_DLVR", RWD_LOCK_OUT, "+5V"), (
        f"{u}: {RWD_LOCK_OUT} is not RWD_DLVR AND RWD_LOCK_Q")
    ser = _bridge(nets, pm, RWD_LOCK_OUT, RWD_TX_IN)
    assert [values[r] for r in ser] == ["2.2k"], f"{RWD_TX_IN}: its resistor from {RWD_LOCK_OUT} is {ser}"
    rest = [(r, p) for r, p, _f in nets[RWD_TX_IN] if r not in ser and values.get(r) != U10_VALUE]
    assert len(rest) == 1 and values[rest[0][0]] == "BAT54S" and rest[0][1] == "1", (
        f"{RWD_TX_IN}: {rest} could light the LED, or the second lockout is gone")
    d = rest[0][0]
    assert pm[d]["3"] == "RWD_LOCK2_Q" and pm[d]["2"].startswith("unconnected-"), f"{d}: {pm[d]}"
    return u


def _reward_chain(nets, values, params) -> tuple[str, str, list[str]]:
    """The reward LED: one AO3400A (Q4) on RWD_DLVR_FIB, its anode resistor fed from the load
    switch's output (fix round 1, ruling 160 (j)), the switch's RON in i_min's R."""
    return _check_st_tx(nets, values, params, "RWD_DLVR_FIB", enables=0, if_min_ma=params["reward_tx"]["if_min_ma"],
                        vcc=REWARD_VOUT, r_extra_ohm=params["tps22918"]["ron_max_ohm"],
                        v_lo=params["reward_enable"]["valid_level_v"]["+5V_FIB"], figs=params["reward_tx"])


def _on_series(nets, values, pm, on: str) -> tuple[list[str], str | None]:
    """The series part of ON's divider, from RWD_EN_N: one resistor, or since Task 5g (ruling 192) two
    with the lockout's tap between them. ([refs, top first], the tap's net or None)."""
    one = _bridge(nets, pm, EN_N, on)
    if one:
        return one, None
    for top in [r for r, _p, _f in nets[EN_N] if r.startswith("R")]:
        tap = _other(pm, top, EN_N)
        low = _bridge(nets, pm, tap, on)
        if low:
            return [top, *low], tap
    return [], None


def _check_reward_tx_dark_when_off(nets, values, params) -> dict:
    """Off three ways, each held by a fitted part (ruling 160 (b), (j)): the board unpowered,
    RWD_DLVR low, and the data switch's driver unpowered or in high-Z. Every net that can turn
    the LED on is checked member by member (fix round 1: only the defined driver and pull-down
    qualify, not any resistor):
    - RWD_DLVR_FIB, Q4's gate: U10 (on +5V), its pull-down to DGND, and the gate;
    - RWD_EN_ON, the switch's ON: the series resistor from RWD_EN_N, the pull-down, and ON;
    - RWD_EN_N: one pull-up, to +5V only, the series resistor, open-collector or open-drain
      outputs, which can only sink, and (fix round 2) its filter, capacitors to DGND only."""
    pm = _pinmap(nets)
    rt, en = params["reward_tx"], params["reward_enable"]
    _u, _rd, (q_data,) = _reward_chain(nets, values, params)
    gate = pm[q_data]["1"]
    # (1) The data gate: its driver, its pull-down and the gate itself, nothing else.
    (drv,) = [r for r, p, _f in nets[gate] if values.get(r) == U10_VALUE] or [None]
    assert drv, f"{gate}: no {U10_VALUE} drives the gate"
    assert pm[drv]["20"] == "+5V", f"{drv} is not on +5V"
    pds = _bridge(nets, pm, gate, "DGND")
    assert pds, f"{gate}: no pull-down: the LED could light with U10 unpowered"
    (pd,) = pds
    for ref, p, _f in nets[gate]:
        assert ref in (drv, pd) or (ref, p) == (q_data, "1"), f"{gate}: {ref} could source the gate"
    # (2) and (3): the pull-down is fitted, and holds the gate against the driver's leakage, at
    # the hot junction's threshold too.
    assert values[pd] != "DNP" and _ohms(values[pd]) == rt["gate_pulldown_ohm"], f"{pd} is {values[pd]!r}"
    v_float = rt["driver_ioz_ua"] * 1e-6 * _ohms(values[pd]) * 1.01
    assert v_float < en["vgs_th_hot_v"], f"{pd}: {v_float:.2f} V against U10's IOZ, over VGS(th)"
    a_pin = str(20 - int(next(p for r, p, _f in nets[gate] if r == drv)))
    # Task 5g (ruling 192): RWD_DLVR behind the lockout, an AND gate, so a low RWD_DLVR still means dark.
    assert pm[drv][a_pin] == RWD_TX_IN, f"{drv} channel feeding the reward is on {pm[drv][a_pin]}, not {RWD_TX_IN}"
    _lockout_gate(nets, values, pm)
    assert params["sn74ahct541"]["v_ol_max_v"] < en["vgs_th_hot_v"]
    # The switch's ON and the node that drives it.
    sw = _reward_switch(nets, values, params)
    on = pm[sw]["3"]
    ser, tap = _on_series(nets, values, pm, on)
    assert ser, f"{on}: no series resistor from {EN_N}"
    r_on, r_top = ser[-1], ser[0]
    for ref, p, _f in nets[tap] if tap else ():        # Task 5g: only section D's input on the tap
        assert ref in ser or _pin_type(nets, ref, p) == "input", f"{tap}: {ref} could source ON"
    on_pds = _bridge(nets, pm, on, "DGND")
    assert on_pds and all(values[r] != "DNP" for r in on_pds), f"{on}: no fitted pull-down: ON could float"
    for ref, p, _f in nets[on]:
        assert ref in (r_on, *on_pds) or (ref, p) == (sw, "3"), f"{on}: {ref} could source ON"
    ups = [r for rail in RAILS for r in _bridge(nets, pm, EN_N, rail)]
    assert ups and {_other(pm, r, EN_N) for r in ups} == {"+5V"}, f"{EN_N}: pulled up to {ups}, not +5V only"
    sinks = []
    filt = _bridge(nets, pm, EN_N, "DGND", "C")
    for ref, p, _f in nets[EN_N]:
        if ref in ups or ref == r_top or ref in filt:
            continue
        if values.get(ref) == "SN74HCT14D" and _pin_type(nets, ref, p) == "input":
            continue                                    # Task 5h (ruling 193): U126, the second lockout's view of it
        assert values.get(ref) in (LM339B_VALUE, SUPERVISOR_VALUE) and _pin_type(nets, ref, p) == "open_collector", (
            f"{EN_N}: {ref} could source the gate")
        sinks.append(ref)
    return {"pulldown": pd, "v_float": v_float, "driver": drv, "switch": sw, "sinks": sinks}


def _pin_type(nets, ref: str, pin: str) -> str:
    return _PIN_TYPES[(ref, pin)]


_PIN_TYPES = {(r, p): t for nodes in json.loads(CONTRACT.read_text())["nets"].values() for r, p, _f, t in nodes}


def test_reward_tx_dark_when_off(nets, values, params):
    _check_reward_tx_dark_when_off(nets, values, params)


def test_reward_tx_dark_fires_without_the_pulldown(nets, values, params):
    bad = dict(nets)
    bad["RWD_DLVR_FIB"] = [n for n in nets["RWD_DLVR_FIB"] if n[0] != "R325"]
    with pytest.raises(AssertionError, match=r"no gate pull-down|no pull-down"):
        _check_reward_tx_dark_when_off(bad, values, params)


def test_reward_tx_dark_fires_on_an_unfitted_pulldown(nets, values, params):
    with pytest.raises(AssertionError, match=r"R325 is 'DNP'"):
        _check_reward_tx_dark_when_off(nets, dict(values) | {"R325": "DNP"}, params)


def test_reward_tx_dark_fires_on_a_resistor_from_the_fiber_rail_to_the_gate(nets, values, params):
    """The review's minor: any resistor used to qualify. A 10k from +5V_FIB onto Q4's gate is a
    source with +5V off, and fires."""
    bad = dict(nets)
    bad["RWD_DLVR_FIB"] = list(nets["RWD_DLVR_FIB"]) + [("R999", "2", "")]
    bad["+5V_FIB"] = list(nets["+5V_FIB"]) + [("R999", "1", "")]
    with pytest.raises(AssertionError, match=r"RWD_DLVR_FIB: R999 could source the gate"):
        _check_reward_tx_dark_when_off(bad, dict(values) | {"R999": "10k"}, params)


def test_reward_tx_dark_fires_on_a_resistor_from_the_fiber_rail_to_on(nets, values, params):
    bad = dict(nets)
    bad[EN_ON] = list(nets[EN_ON]) + [("R999", "2", "")]
    bad["+5V_FIB"] = list(nets["+5V_FIB"]) + [("R999", "1", "")]
    with pytest.raises(AssertionError, match=r"RWD_EN_ON: R999 could source ON"):
        _check_reward_tx_dark_when_off(bad, dict(values) | {"R999": "10k"}, params)


def test_reward_tx_dark_fires_on_an_enable_pulled_up_from_the_fiber_rail(nets, values, params):
    """RWD_EN_N's pull-up moved to +5V_FIB: with +5V off, ON would follow +5V_FIB."""
    pm = _pinmap(nets)
    (rg,) = _bridge(nets, pm, EN_N, "+5V")
    bad = dict(nets)
    bad["+5V"] = [n for n in nets["+5V"] if n[0] != rg]
    bad["+5V_FIB"] = list(nets["+5V_FIB"]) + [(rg, "1", "")]
    with pytest.raises(AssertionError, match=r"RWD_EN_N: pulled up to"):
        _check_reward_tx_dark_when_off(bad, values, params)


def test_reward_tx_dark_fires_on_a_capacitor_from_5v_onto_the_enable(nets, values, params):
    """Fix round 2: only a capacitor to DGND may sit on RWD_EN_N. C240 moved to +5V would couple
    +5V's rise onto the enable and could hold it up against nothing."""
    bad = dict(nets)
    bad["DGND"] = [n for n in nets["DGND"] if n[0] != "C240"]
    bad["+5V"] = list(nets["+5V"]) + [("C240", "2", "")]
    with pytest.raises(AssertionError, match=r"RWD_EN_N: C240 could source the gate"):
        _check_reward_tx_dark_when_off(bad, values, params)


def test_reward_tx_dark_fires_on_an_inverter_output_on_the_enable(nets, values, params):
    """Control (Task 5h): only an input of U126 may sit on RWD_EN_N. Its pin 6, an output, could drive it high."""
    bad = _rewire_pin(nets, "U126", "6", EN_N, "EN_BAD2")
    with pytest.raises(AssertionError, match=r"RWD_EN_N: U126 could source the gate"):
        _check_reward_tx_dark_when_off(bad, values, params)


def test_reward_tx_fires_at_one_enable_too_many(nets, values, params):
    """The chain is counted, not assumed: asked for one series enable where the board has none
    (fix round 1 removed Q5 and Q6), it fires."""
    with pytest.raises(AssertionError, match=r"series enable"):
        _check_st_tx(nets, values, params, "RWD_DLVR_FIB", enables=1, vcc=REWARD_VOUT,
                     r_extra_ohm=params["tps22918"]["ron_max_ohm"])


def _check_reward_light(nets, values, params) -> dict:
    """Task 6 (ruling 161 (m), 2026-12-19): the reward LED is dark or fully lit, never dim. Lit,
    the enable has +5V_FIB at or over its valid level, where R324 gives IF >= 60 mA
    (_reward_chain: the worst corner at the valid level); AV02-0176EN p.22 guarantees PT50
    >= -19.8 dBm at 60 mA over -40..85 C. At the top of +5V_FIB's envelope (5.25 V, VF at its
    minimum, R low) IF stays under 100 mA, the absolute maximum (p.20) and p.22's 100 mA row,
    PT50 <= -10.8 dBm [engineering judgment: output rises with IF, p.24 Figure 10]. Both lie inside
    the receiver's lit window, PRL -24.0 to -10.0 dBm (p.26, -40..85 C), the top with no link loss
    at all. Off, the switch passes at most ISD, under the dark row (_check_reward_switch)."""
    tx, rt, sup = params["hfbr_1414tz"], params["reward_tx"], params["external_supply_5v"]
    ac = params["yageo_ac2010"]
    _u, rd, _chain = _reward_chain(nets, values, params)
    r_ohm = _ohms(values[rd])
    assert r_ohm == rt["r_drive_ohms"], f"[reward_tx] r_drive_ohms {rt['r_drive_ohms']} but {rd} is {values[rd]}"
    tol = tx["r_tol"] + ac["tcr_ppm_per_c"] * 1e-6 * ac["tcr_span_c"]
    i_top = {v: (v - tx["vf_min_v"]) / (r_ohm * (1 - tol)) * 1e3 for v in (sup["v_v"][1], tx["supply_v"][1])}
    assert round(i_top[sup["v_v"][1]], 1) == rt["if_max_at_rating_ma"], (
        f"[reward_tx] if_max_at_rating_ma is stale: {i_top[sup['v_v'][1]]:.1f}")
    i_max = max(i_top.values())
    assert i_max < rt["pt50_row_if_ma"] <= tx["if_dc_abs_max_ma"], (
        f"{rd}: up to {i_max:.1f} mA, past the {rt['pt50_row_if_ma']:g} mA row that bounds the light")
    assert rt["if_min_ma"] >= tx["if_guaranteed_ma"]
    lo_dbm, hi_dbm = rt["prl_dbm"]
    assert rt["pt50_min_dbm_full_temp_60ma"] >= lo_dbm, (
        f"lit at 60 mA the LED couples as little as {rt['pt50_min_dbm_full_temp_60ma']} dBm, under PRL's {lo_dbm} dBm")
    assert rt["pt50_max_dbm_full_temp_100ma"] <= hi_dbm, (
        f"lit at up to {i_max:.1f} mA the LED couples up to {rt['pt50_max_dbm_full_temp_100ma']} dBm, "
        f"over the receiver's {hi_dbm} dBm")
    return {"i_min": rt["if_min_ma"], "i_top": i_top}


def test_reward_light(nets, values, params):
    got = _check_reward_light(nets, values, params)
    assert got["i_min"] >= 60.0 and max(got["i_top"].values()) < 100.0


def test_reward_light_fires_on_43_ohm(nets, values, params):
    """R324 at the other transmitters' 43 ohm: 56.3 mA at +5V_FIB's valid level, 4.57 V."""
    with pytest.raises(AssertionError, match=r"R324 \(43\) gives 56\.\d mA at the worst corner.*\+5V_FIB at 4\.57 V"):
        _check_reward_light(nets, dict(values) | {"R324": "43"}, params)


def test_reward_light_fires_on_33_ohm(nets, values, params):
    """R324 at 33 ohm: up to 116.7 mA at 5.25 V, over the 100 mA absolute maximum."""
    with pytest.raises(AssertionError, match=r"up to 116\.\d mA, over the 100 mA absolute maximum"):
        _check_reward_light(nets, dict(values) | {"R324": "33"}, params)


def test_reward_light_fires_on_a_receiver_that_saturates_lower(nets, values, params):
    """A receiver whose lit window stopped at -11.0 dBm: the 100 mA row's -10.8 dBm is over it."""
    p = dict(params) | {"reward_tx": dict(params["reward_tx"]) | {"prl_dbm": [-24.0, -11.0]}}
    with pytest.raises(AssertionError, match=r"couples up to -10\.8 dBm, over the receiver's -11\.0 dBm"):
        _check_reward_light(nets, values, p)


# --- the reward LED's anode switch (fix round 1, ruling 160 (j)) ---------------------------
def _reward_switch(nets, values, params) -> str:
    pm = _pinmap(nets)
    sw_pins = params["tps22918"]["pins"]
    outs = [r for r, p, _f in nets.get(REWARD_VOUT, []) if values.get(r) == SWITCH_VALUE and p == sw_pins["VOUT"]]
    assert len(outs) == 1, f"{REWARD_VOUT}: fed by {outs}, not one {SWITCH_VALUE}"
    (sw,) = outs
    assert pm[sw][sw_pins["VIN"]] == "+5V_FIB" and pm[sw][sw_pins["GND"]] == "DGND", f"{sw}: VIN/GND on {pm[sw]}"
    return sw


def _vout_taps(nets, pm, values) -> set[str]:
    """Task 5b item 2: resistors on RWD_TX_VOUT whose other end reaches only SN74LVC541A inputs."""
    return {r for r, _p, _f in nets[REWARD_VOUT] if r.startswith("R") and len(pm[r]) == 2
            and (far := _other(pm, r, REWARD_VOUT)) and any(x != r for x, _q, _f in nets[far])
            and all(values.get(x) == "SN74LVC541APW" and 2 <= int(q) <= 9 for x, q, _f in nets[far] if x != r)}


def _check_reward_switch(nets, values, params) -> dict:
    """The switch's off state and its edges (SLVSD76C): with VIN present and ON low it leaks at
    most ISD into the LED, which must stay under the dark threshold; QOD is tied to VOUT, so the
    anode is discharged on turn-off; nothing on the anode supply holds the LED lit after ON
    falls for as long as the Juicer's 54.9 us filter; CIN >= 1 uF; the turn-on slew from CT."""
    pm = _pinmap(nets)
    t, rt, en, tx = params["tps22918"], params["reward_tx"], params["reward_enable"], params["hfbr_1414tz"]
    u, rd, _chain = _reward_chain(nets, values, params)
    sw = _reward_switch(nets, values, params)
    pins = t["pins"]
    assert pm[sw][pins["ON"]] == EN_ON, f"{sw}: ON on {pm[sw][pins['ON']]}"
    # QOD tied to VOUT (8.3.2.2, Table 4): off, VOUT goes to GND through RPD.
    assert pm[sw][pins["QOD"]] == REWARD_VOUT, f"{sw}: QOD on {pm[sw][pins['QOD']]}, not tied to VOUT: no discharge"
    # The anode supply carries the switch and the LED's resistor, and capacitors at most; since Task
    # 5b item 2 also the 'reward available' tap, a resistor to an SN74LVC541A input and nothing else
    # (its fault current is test_mcu_status_inputs').
    members = {r for r, _p, _f in nets[REWARD_VOUT]}
    caps = sorted(r for r in members if r.startswith("C"))
    taps = _vout_taps(nets, pm, values)
    assert members - set(caps) - taps == {sw, rd}, f"{REWARD_VOUT}: {sorted(members)}"
    c_out = sum(_farads(values[c]) for c in caps)
    assert c_out * 1e6 <= t["qod_max_cl_uf"]
    # Decay after ON falls: VOUT = VIN e^(-t / RPD C) (Equation 2), lit until under led_emit_min_v
    # (the LED's own draw only shortens it); with no capacitance the switch's tF.
    v0 = tx["supply_v"][1]
    t_dark = max(t["tf_us"], t["rpd_max_ohm"] * c_out * 1e6 * math.log(v0 / en["led_emit_min_v"]))
    assert t_dark < en["juicer_reject_us"], (
        f"{REWARD_VOUT}: {c_out * 1e6:.3g} uF holds the LED lit {t_dark:.0f} us after ON falls, "
        f"over the Juicer's {en['juicer_reject_us']} us filter")
    # CIN on +5V_FIB.
    cin = sum(_farads(values[c]) for c in _bridge(nets, pm, "+5V_FIB", "DGND", "C"))
    assert cin * 1e6 >= t["cin_min_uf"], f"+5V_FIB: {cin * 1e6:.2f} uF, under CIN {t['cin_min_uf']} uF"
    # Off with VIN present and ON low: everything VIN passes is <= ISD, against the dark threshold.
    i_dark = 60.0 * 10 ** ((rt["rx_dark_dbm"] - rt["pt50_max_dbm_full_temp_60ma"]) / 10)
    assert round(i_dark, 3) == rt["i_dark_ma"], f"[reward_tx] i_dark_ma is stale: {i_dark:.4f}"
    assert v0 <= t["vin_recop_v"][1]
    assert t["isd_max_ua_5v5"] / 1e3 < i_dark, (
        f"{sw}: up to {t['isd_max_ua_5v5']} uA off, over the {i_dark * 1e3:.0f} uA that keeps {u} dark")
    # The turn-on slew: CT open is Table 2's CT = 0 row; a capacitor, Equation 3.
    ct_net = pm[sw][pins["CT"]]
    ct_caps = [] if ct_net.startswith("unconnected") else _bridge(nets, pm, ct_net, "DGND", "C")
    assert ct_net.startswith("unconnected") or ct_caps, f"{sw}: CT on {ct_net}, neither open nor a capacitor"
    if ct_caps:
        ct_pf = sum(_farads(values[c]) for c in ct_caps) * 1e12
        rise = (t["slew_us_per_v"][0] * ct_pf + t["slew_us_per_v"][1]) * v0
    else:
        rise = t["rise_ct0_us"]
    assert rise <= t["rise_max_us"], f"{sw}: VOUT rises in {rise:.0f} us, over {t['rise_max_us']:g} us"
    i_max = (v0 - tx["vf_min_v"]) / (_ohms(values[rd]) * 0.979) + c_out * v0 / (rise * 1e-6)
    assert i_max < t["imax_a"], f"{sw}: {i_max:.2f} A on turn-on"
    return {"switch": sw, "t_dark_us": t_dark, "i_dark_ma": i_dark, "rise_us": rise, "c_out_uf": c_out * 1e6}


def test_reward_switch(nets, values, params):
    _check_reward_switch(nets, values, params)


def test_reward_switch_fires_with_qod_floating(nets, values, params):
    bad = dict(nets)
    bad[REWARD_VOUT] = [n for n in nets[REWARD_VOUT] if n[:2] != ("U104", "5")]
    bad["unconnected-(U104-QOD-Pad5)"] = [("U104", "5", "QOD")]
    with pytest.raises(AssertionError, match=r"QOD on unconnected.*no discharge"):
        _check_reward_switch(bad, values, params)


def test_reward_switch_fires_on_the_bypass_after_the_switch(nets, values, params):
    """C235 (10 uF) moved from +5V_FIB onto the anode supply: about 0.5 ms lit after ON falls (RPD 30 ohm)."""
    bad = dict(nets)
    bad["+5V_FIB"] = [n for n in nets["+5V_FIB"] if n[0] != "C235"]
    bad[REWARD_VOUT] = list(nets[REWARD_VOUT]) + [("C235", "1", "")]
    with pytest.raises(AssertionError, match=r"10 uF holds the LED lit 49\d us after ON falls"):
        _check_reward_switch(bad, values, params)


def test_reward_switch_fires_on_a_leaky_switch(nets, values, params):
    """A switch leaking 200 uA off would light the LED past the dark threshold (114 uA)."""
    p = dict(params) | {"tps22918": dict(params["tps22918"]) | {"isd_max_ua_5v5": 200.0}}
    with pytest.raises(AssertionError, match=r"up to 200.0 uA off, over the 114 uA"):
        _check_reward_switch(nets, values, p)


def test_reward_switch_fires_on_a_slow_rise(nets, values, params):
    """100 nF on CT: about 0.29 s to turn on, over the 1 ms bound."""
    bad = {k: [n for n in v if n[:2] != ("U104", "4")] for k, v in nets.items()}
    bad = {k: v for k, v in bad.items() if v}
    bad["RWD_SW_CT"] = [("U104", "4", "CT"), ("C999", "1", "")]
    bad["DGND"] = bad["DGND"] + [("C999", "2", "")]
    with pytest.raises(AssertionError, match=r"VOUT rises in 2889\d\d us"):
        _check_reward_switch(bad, dict(values) | {"C999": "100nF"}, params)


# --- the eye-box barcode transmitter -------------------------------------------------------
U74_BASELINE = {"2": "BARCODE_RAW", "3": "BARCODE_RAW", "4": "BARCODE_RAW", "5": "BARCODE_RAW",
                "18": "CAM_SYNC_BEH2_BUF", "17": "CAM_SYNC_BEH3_BUF", "16": "CAM_SYNC_BEH4_BUF", "15": "BARCODE_CAM_BUF"}


def _check_eye_barcode_tx(nets, values, params) -> str:
    pm = _pinmap(nets)
    (u74,) = [r for r, p, _f in nets["BARCODE_CAM_BUF"] if values.get(r) == "SN74AHCT541PW"]
    assert u74 == "U74", f"BARCODE_CAM_BUF is driven by {u74}"
    for p, n in U74_BASELINE.items():
        assert pm[u74][p] == n, f"U74 pin {p} on {pm[u74][p]}, expected {n} (channels 0-3 unchanged)"
    assert pm[u74]["6"] == "BARCODE_RAW", f"U74 pin 6 (A4) on {pm[u74]['6']}, not BARCODE_RAW"
    assert pm[u74]["14"] == "BARCODE_EYE_BUF", f"U74 pin 14 (Y4) on {pm[u74]['14']}, not BARCODE_EYE_BUF"
    u, _rd, _q = _check_st_tx(nets, values, params, "BARCODE_EYE_BUF")
    assert values[u] == TX_VALUE
    return u


def test_eye_barcode_tx(nets, values, params):
    _check_eye_barcode_tx(nets, values, params)


def test_eye_barcode_tx_fires_on_channel_4_off_barcode_raw(nets, values, params):
    bad = dict(nets)
    bad["BARCODE_RAW"] = [n for n in nets["BARCODE_RAW"] if (n[0], n[1]) != ("U74", "6")]
    bad["DGND"] = list(nets["DGND"]) + [("U74", "6", "A4")]
    with pytest.raises(AssertionError, match=r"U74 pin 6 \(A4\) on DGND"):
        _check_eye_barcode_tx(bad, values, params)


def test_eye_barcode_tx_fires_on_a_moved_camera_channel(nets, values, params):
    bad = dict(nets)
    bad["BARCODE_CAM_BUF"] = [n for n in nets["BARCODE_CAM_BUF"] if (n[0], n[1]) != ("U74", "15")] + [("U74", "14", "Y4")]
    bad["BARCODE_EYE_BUF"] = [n for n in nets["BARCODE_EYE_BUF"] if (n[0], n[1]) != ("U74", "14")] + [("U74", "15", "Y3")]
    with pytest.raises(AssertionError, match=r"U74 pin 15 on BARCODE_EYE_BUF"):
        _check_eye_barcode_tx(bad, values, params)


# --- the removed electrical paths ----------------------------------------------------------
REMOVED_REFS_T5 = ("J6", "J20", "J57", "U76")
REMOVED_BNC_NETS = ("RWD_DLVR_BNC", "RWD_WIT_BNC", "CAM_FRAME_EYE_BNC", "CAM_FRAME_BEH_BNC")


def _check_removed_electrical_paths(nets, values) -> None:
    back = [r for r in REMOVED_REFS_T5 if r in values]
    assert not back, f"{back} are back: Task 5 (and Task 2 for J20, J57) removed them"
    # J5's second port is the remote's common since Task 5h (ruling 193): two wires of one switch, no signal out
    for j, want in (("J5", ["1", "3"]), ("J17", ["1"])):
        used = [pad for pad in ("1", "3")
                if any(r == j and p == pad for n, nl in nets.items() if not n.startswith("unconnected-") for r, p, _f in nl)]
        assert used == want, f"{j}: centre pads {used} used, expected {want}"
    j5b = [n for n, nl in nets.items() for r, p, _f in nl if (r, p) == ("J5", "3")]
    assert j5b == ["RWD_REM_COM"], f"J5B is on {j5b}, expected the remote's common"
    left = [n for n in nets if n.endswith("_BNC") and (n in REMOVED_BNC_NETS or n.startswith(("RWD_", "CAM_FRAME_")))]
    assert not left, f"{left}: a *_BNC net remains for the reward, witness or frame time"


def test_removed_electrical_paths(nets, values):
    _check_removed_electrical_paths(nets, values)


def test_removed_electrical_paths_fire_on_j6_back(nets, values):
    with pytest.raises(AssertionError, match=r"\['J6'\] are back"):
        _check_removed_electrical_paths(nets, dict(values) | {"J6": "Dual panel BNC"})


def test_removed_electrical_paths_fire_on_a_witness_bnc(nets, values):
    bad = {k: v for k, v in nets.items() if not (k == "RWD_REM_COM")}
    bad["RWD_WIT_BNC"] = [("J5", "3", "B_In"), ("R264", "1", "")]
    with pytest.raises(AssertionError, match=r"J5B is on \['RWD_WIT_BNC'\]"):
        _check_removed_electrical_paths(bad, values)


# --- the Juicer positions ------------------------------------------------------------------
PI_HEADER, STATUS_GPIO, STATUS_HDR_PIN = "J7", 19, "35"     # CM5 40-pin header: GPIO19 is pin 35


def _check_juicer_positions_present(nets, values, params) -> dict:
    """The reward out, the witness in and (Task 5b item 1) the status in: JUICER_STATUS through an
    SN74LVC541A on +3V3 to the CM5's GPIO19 (J7 pin 35), read there with a PIO UART."""
    pm = _pinmap(nets)
    u_rwd, _rd, chain = _reward_chain(nets, values, params)
    (drv,) = [r for r, p, _f in nets["RWD_DLVR_FIB"] if values.get(r) == "SN74AHCT541PW"]
    y = next(p for r, p, _f in nets["RWD_DLVR_FIB"] if r == drv)
    assert pm[drv][str(20 - int(y))] == RWD_TX_IN, f"RWD_DLVR_FIB is not {RWD_TX_IN}'s buffered copy"
    _lockout_gate(nets, values, pm)
    (u_wit,) = [r for r, p, _f in nets["RWD_WIT_CLAMP"] if values.get(r) == RX_VALUE and p == "6"]
    (u_sts,) = [r for r, p, _f in nets["JUICER_STATUS"] if values.get(r) == RX_VALUE and p == "6"]
    bufs = [(r, p) for r, p, _f in nets["JUICER_STATUS"] if values.get(r) == "SN74LVC541APW" and 2 <= int(p) <= 9]
    assert len(bufs) == 1, f"JUICER_STATUS reaches no SN74LVC541A input: {nets['JUICER_STATUS']}"
    (buf, a), = bufs
    assert pm[buf]["20"] == "+3V3", f"{buf} is on {pm[buf]['20']}, not +3V3: its output would not be 3.3 V logic"
    out = pm[buf][str(20 - int(a))]
    hdr = [p for r, p, _f in nets.get(out, []) if r == PI_HEADER]
    assert hdr == [STATUS_HDR_PIN], (
        f"JUICER_STATUS's buffered copy ({out}) reaches {PI_HEADER} pins {hdr}, expected {STATUS_HDR_PIN} (GPIO{STATUS_GPIO})")
    left = [r for n in ("JUICER_STATUS", out) for r, _p, _f in nets.get(n, []) if values.get(r) == "MCP2221A"]
    assert not left, f"{left}: an MCP2221A still reads the status line (Task 5b item 1 removed U99)"
    for u in (u_rwd, u_wit, u_sts):
        assert {pm[u][p] for p in ("1", "4", "5", "8")} == {"DGND"}, f"{u}: port pins not on DGND"
    return {"reward": u_rwd, "witness": u_wit, "status": u_sts, "buffer": buf, "status_pi": out}


def test_juicer_positions_present(nets, values, params):
    got = _check_juicer_positions_present(nets, values, params)
    assert (got["buffer"], got["status_pi"]) == ("U7", "JUICER_STATUS_PI")


def test_juicer_positions_fire_on_the_wrong_header_pin(nets, values, params):
    bad = dict(nets)
    bad["JUICER_STATUS_PI"] = [("J7", "36", "GPIO16_36") if r == "J7" else (r, p, f) for r, p, f in nets["JUICER_STATUS_PI"]]
    with pytest.raises(AssertionError, match=r"reaches J7 pins \['36'\], expected 35"):
        _check_juicer_positions_present(bad, values, params)


def test_juicer_positions_fire_without_the_buffer(nets, values, params):
    bad = dict(nets)
    bad["JUICER_STATUS"] = [n for n in nets["JUICER_STATUS"] if values.get(n[0]) != "SN74LVC541APW"]
    with pytest.raises(AssertionError, match=r"JUICER_STATUS reaches no SN74LVC541A input"):
        _check_juicer_positions_present(bad, values, params)


def test_juicer_positions_fire_on_the_old_status_adapter(nets, values, params):
    bad = dict(nets)
    bad["JUICER_STATUS"] = list(nets["JUICER_STATUS"]) + [("U99", "5", "URx_5")]
    with pytest.raises(AssertionError, match=r"\['U99'\]: an MCP2221A still reads the status line"):
        _check_juicer_positions_present(bad, dict(values) | {"U99": "MCP2221A"}, params)


# --- the reward enable through power edges (fix round 1: level-based, ruling 160 (j)) ------
LM339_UNITS = {"1": ("4", "5", "2"), "2": ("6", "7", "1"), "3": ("10", "11", "13"), "4": ("8", "9", "14")}  # IN-, IN+, OUT
EDGE_RAILS = ("+5V", "+5V_FIB", "+3V3")


def _enable_model(nets, values, params) -> dict:
    """The enable read from the netlist: which comparator section watches which rail through
    which divider, the supervisor on RWD_EN_N, ON's divider, and RWD_EN_N's release-only filter
    (fix round 2, ruling 160 (m)): a capacitor to DGND that only R333 charges."""
    pm = _pinmap(nets)
    en = params["reward_enable"]
    sw = _reward_switch(nets, values, params)
    on = pm[sw][params["tps22918"]["pins"]["ON"]]
    comp = _one(values, LM339B_VALUE)
    vref = _one(values, VREF2_VALUE)
    assert pm[comp]["3"] == "+5V" and pm[comp]["12"] == "DGND", f"{comp} supply {pm[comp]['3']}/{pm[comp]['12']}"
    ref_net = pm[vref]["1"]
    assert pm[vref]["2"] == "DGND"
    (r_bias,) = _bridge(nets, pm, ref_net, "+5V")
    sections = {}
    for minus, plus, out in LM339_UNITS.values():
        assert pm[comp][minus] == ref_net, f"{comp} pin {minus} on {pm[comp][minus]}, not the 2.048 V reference"
        if pm[comp][out] == EN_N:
            sns = pm[comp][plus]
            (rt,) = [r for rail in EDGE_RAILS for r in _bridge(nets, pm, sns, rail)]
            (rb,) = _bridge(nets, pm, sns, "DGND")
            sections[_other(pm, rt, sns)] = (_ohms(values[rt]), _ohms(values[rb]))
    assert set(sections) == set(EDGE_RAILS), f"{EN_N} watches {sorted(sections)}, expected {EDGE_RAILS}: no enable for the rest"
    sv = params["tlv803e"]
    sups = [r for r, p, _f in nets[EN_N] if values.get(r) == SUPERVISOR_VALUE and p == sv["pins"]["RESET"]]
    sup = None
    if sups:
        (sup,) = sups
        assert pm[sup][sv["pins"]["VDD"]] == "+5V" and pm[sup][sv["pins"]["GND"]] == "DGND", f"{sup}: on {pm[sup]}"
    (r_n,) = _bridge(nets, pm, EN_N, "+5V") or [None]
    assert r_n, f"{EN_N}: no pull-up to +5V"
    r_series, _tap = _on_series(nets, values, pm, on)
    r_pd = _bridge(nets, pm, on, "DGND")
    assert len(r_series) <= 2 and len(r_pd) == 1, f"{on}: series {r_series}, pull-down {r_pd}"
    t = en["on_divider_tol"]
    top, ser, bot = _ohms(values[r_n]), sum(_ohms(values[r]) for r in r_series), _ohms(values[r_pd[0]])
    tol = en["divider_tol"]
    err = (en["vref_err_mv"] + en["lm339b_vio_mv"]) / 1e3
    trips = {}
    for rail, (rt, rb) in sections.items():
        lo = (en["vref_v"] - err) * (1 + rt * (1 - tol) / (rb * (1 + tol)))
        hi = (en["vref_v"] + err) * (1 + rt * (1 + tol) / (rb * (1 - tol)))
        trips[rail] = (lo, hi)
    caps = [c for c in _bridge(nets, pm, EN_N, "DGND", "C") if values.get(c) != "DNP"]
    c_nom = sum(_farads(values[c]) for c in caps)
    ct = en["en_filter_c_tol"]
    low = ser + bot                                       # RWD_EN_N's load, R339 + R340
    return {"kind": "level", "trips": trips, "sections": sections, "supervisor": sup, "filter": caps,
            # ON = k x +5V unsunk; ON = d x VN sunk (the worst corners)
            "k_max": bot * (1 + t) / ((top + ser) * (1 - t) + bot * (1 + t)),
            "k_min": bot * (1 - t) / ((top + ser) * (1 + t) + bot * (1 - t)),
            "d_max": bot * (1 + t) / (ser * (1 - t) + bot * (1 + t)),
            # RWD_EN_N unsunk: a x +5V through R333 || (R339 + R340), into the filter
            "a_max": low * (1 + t) / (top * (1 - t) + low * (1 + t)),
            "tau_min_us": 1 / (1 / (top * (1 - t)) + 1 / (low * (1 - t))) * c_nom * (1 - ct) * 1e6,
            "tau_max_us": 1 / (1 / (top * (1 + t)) + 1 / (low * (1 + t))) * c_nom * (1 + ct) * 1e6,
            "c_max_nf": c_nom * (1 + ct) * 1e9,
            "r_top": top, "r_bias": _ohms(values[r_bias])}


def _rc_hold_model() -> dict:
    """Ruling 160 (g)'s design at 809342d, for the controls only: sections A-C on RWD_EN_K (the
    first enable's gate, 100k to +5V), section D holding RWD_EN_G (1M / 100 nF to +5V) until
    RWD_EN_M (1M / 100 nF from RWD_EN_K) passes the reference. Its trips, from its dividers."""
    return {"kind": "rc_hold", "tau_m": 0.1, "tau_g": 0.1,
            "sections": {"+5V": (14.0e3, 13.3e3), "+5V_FIB": (12.7e3, 10.0e3), "+3V3": (7.32e3, 14.0e3)},
            "trips": {"+5V": (4.145, 4.263), "+5V_FIB": (4.583, 4.715), "+3V3": (3.078, 3.160)}}


def _waveforms(params) -> list[tuple[str, dict]]:
    """Every case: (label, {rail: [(t_ms, V), ...]}) piecewise linear, each rail ending at the top
    of its window on the way up. Ramps in every order and stagger, up and down; each rail falling
    at its design slew with the others up (fix round 2); and each rail stalled at each stall level
    for stall_hold_ms with the others up, down or ramping with it."""
    en = params["reward_enable"]
    top = {r: en["valid_v"][r][1] for r in EDGE_RAILS}
    cases = []
    for ramp in en["ramps_ms"]:
        for order in itertools.permutations(EDGE_RAILS):
            for st in en["staggers_ms"]:
                t0 = {r: i * st for i, r in enumerate(order)}
                up = {r: [(0.0, 0.0), (t0[r], 0.0), (t0[r] + ramp, top[r])] for r in EDGE_RAILS}
                dn = {r: [(0.0, top[r]), (t0[r], top[r]), (t0[r] + ramp, 0.0)] for r in EDGE_RAILS}
                cases += [(f"up {ramp} ms {order} +{st}", up), (f"down {ramp} ms {order} +{st}", dn)]
    for r in EDGE_RAILS:
        slew = en["fall_slew_v_per_ms"][r]
        w = {o: [(0.0, top[o])] for o in EDGE_RAILS}
        w[r] = [(0.0, top[r]), (0.1, top[r]), (0.1 + top[r] / slew, 0.0)]
        cases.append((f"{r} down at {slew} V/ms, others up", w))
    hold = en["stall_hold_ms"]
    for r in EDGE_RAILS:
        for v in en["stall_v"]:
            for others in ("up", "down", "with"):
                w = {r: [(0.0, 0.0), (1.0, v), (1.0 + hold, v), (2.0 + hold, top[r])]}
                for o in EDGE_RAILS:
                    if o == r:
                        continue
                    w[o] = {"up": [(0.0, top[o])], "down": [(0.0, 0.0)],
                            "with": [(0.0, 0.0), (1.0, v), (1.0 + hold, v), (2.0 + hold, top[o])]}[others]
                cases.append((f"{r} stalled at {v} V, others {others}", w))
    return cases


def _at(points, t: float) -> float:
    if t <= points[0][0]:
        return points[0][1]
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0) if t1 > t0 else v1
    return points[-1][1]


def _section_valid(en, v5: float, sns: float) -> bool:
    """The LM339B's output state is defined only with VS >= 2 V, the reference regulating, and one
    input inside the common mode range (to V+ - 2 V)."""
    return (v5 >= en["lm339b_vs_v"][0] and v5 >= en["vref_regulates_above_v"]
            and min(sns, en["vref_v"]) <= v5 - en["lm339b_cm_headroom_v"])


def _supervisor(sv, st: dict, v5: float, t: float) -> bool:
    """U105's RESET, every uncertainty against the design, as state (fix round 2). Below VPOR it
    cannot be determined (no sink), and on the way up it is asserted from VPOR (power-on reset,
    SLVSES2J 8.4.2). At or over VIT-'s minimum it may have released. Falling from there, it is
    asserted only tPD_HL after +5V reaches 90 % of VIT-'s minimum (7.6's 10 % overdrive), and
    stays asserted until +5V is back at VIT-'s minimum."""
    vit_lo = sv["vit_minus_v"] * (1 - sv["vit_acc_pct"] / 100)
    if v5 < sv["vpor_max_v"]:
        st.update(por=True, asserted=False, t_od=None)
        return False
    if v5 >= vit_lo:
        st.update(por=False, asserted=False, t_od=None)
        return False
    if st["por"] or st["asserted"]:
        st["asserted"] = True
        return True
    if v5 <= vit_lo * (1 - sv["tpd_overdrive_pct"] / 100):
        if st["t_od"] is None:
            st["t_od"] = t
        if t - st["t_od"] >= sv["tpd_hl_max_us"] / 1e3:
            st["asserted"] = True
    return st["asserted"]


def _sink(model, params, v: dict, st: dict, t: float) -> tuple[float, float] | None:
    """What sinks RWD_EN_N at one instant: (the level it is held at or under, V; the current that
    discharges the filter, A), or None. A section sinks only if valid and its rail is under its
    trip's low end; the supervisor as `_supervisor` has it."""
    en, sv = params["reward_enable"], params["tlv803e"]
    v5 = v["+5V"]
    out = None
    for r, (rt, rb) in model["sections"].items():
        if _section_valid(en, v5, v[r] * rb / (rt + rb)) and v[r] < model["trips"][r][0]:
            out = (en["lm339b_vol_max_v"], en["lm339b_isink_at_vol_ma"] / 1e3)
    if model["supervisor"] and _supervisor(sv, st, v5, t):
        i = max(ma for vdd, ma in sv["vol_sink_ma"] if v5 >= vdd) / 1e3
        out = (min(out[0], sv["vol_max_v"]), max(out[1], i)) if out else (sv["vol_max_v"], i)
    return out


def _step(wave: dict, t: float) -> float:
    """The next time step: 1/500 of the shortest moving segment at t, else up to the next corner."""
    moving, nxt = [], math.inf
    for pts in wave.values():
        for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
            if t0 <= t < t1:
                if v1 != v0:
                    moving.append((t1 - t0) / 500)
                nxt = min(nxt, t1 - t)
            elif t < t0:
                nxt = min(nxt, t0 - t)
    if moving:
        return max(min(moving), 1e-5)
    return max(min(0.5, nxt), 1e-5)


def _simulate(model, params, wave: dict, vgs_th: float) -> tuple[float | None, bool]:
    """One case. Returns (the first time the LED fails, or None; whether it can be lit at the end).
    A failure is the LED going from dark to lit while any rail is under its valid level (a new
    pulse), or staying lit for more than t_kill after a rail passes under its level (fix round 2:
    the accepted tail extends a lit pulse, never starts one). The level model carries RWD_EN_N's
    voltage (the filter) and the supervisor's delay as state; ON = d x RWD_EN_N and the switch is
    on whenever ON is over VIL (not VIH); the data switch (Q4) is taken as on. The RC-hold model
    (controls) is integrated as ruling 160 (g) described it."""
    en, sw = params["reward_enable"], params["tps22918"]
    lvl = en["valid_level_v"]
    t_kill = en["t_kill_us"] / 1e3
    t_end = max(p[-1][0] for p in wave.values()) + 1.0
    k = m = g = vn = None
    st = {"por": True, "asserted": False, "t_od": None}   # the box came up from off
    t, lit, was_lit, t_under = 0.0, False, False, None
    while t <= t_end:
        dt = _step(wave, t)
        v = {r: _at(wave[r], t) for r in EDGE_RAILS}
        v5 = v["+5V"]
        if model["kind"] == "level":
            vth = model["a_max"] * v5
            sink = _sink(model, params, v, st, t)
            if vn is None:                                # the steady state at t = 0
                vn = sink[0] if sink else vth
            if st["t_od"] is not None and not st["asserted"]:
                dt = min(dt, 0.002)                       # the supervisor's delay is running
            if model["tau_min_us"] <= 0:                  # no filter (065661e): RWD_EN_N follows at once
                vn = sink[0] if sink else vth
            elif sink:
                floor, i = sink
                if vn > floor:
                    dt = min(dt, 2e-4)
                    vn = max(floor, vn - i / (model["c_max_nf"] * 1e-9) * dt * 1e-3)
                else:
                    vn = min(floor, vn + (vth - vn) * (1 - math.exp(-dt * 1e3 / model["tau_min_us"])))
            else:
                if model["d_max"] * vn < sw["vil_on_max_v"] < model["d_max"] * vth:
                    dt = min(dt, 0.002)                   # rising toward VIL: resolve it
                tau = model["tau_min_us"] if vth > vn else model["tau_max_us"]
                vn += (vth - vn) * (1 - math.exp(-dt * 1e3 / tau))
            lit = model["d_max"] * vn > sw["vil_on_max_v"] and v["+5V_FIB"] > en["led_emit_min_v"]
        else:
            vol = en["lm339b_vol_max_v"]
            if k is None:
                k = m = g = v5
            sink = any(_section_valid(en, v5, v[r] * rb / (rt + rb)) and v[r] < model["trips"][r][0]
                       for r, (rt, rb) in model["sections"].items())
            k = vol if sink else v5
            m += (k - m) * min(1.0, dt / (model["tau_m"] * 1e3))
            m = min(m, k + 0.40)
            if _section_valid(en, v5, m) and m < en["vref_v"] - (en["vref_err_mv"] + en["lm339b_vio_mv"]) / 1e3:
                g = min(g, vol)
            else:
                g += (v5 - g) * min(1.0, dt / (model["tau_g"] * 1e3))
            lit = v["+5V_FIB"] > en["led_emit_min_v"] and min(v5, k, g) > vgs_th
        under = any(v[r] < lvl[r] for r in EDGE_RAILS)
        t_under = (t_under if t_under is not None else t) if under else None
        if lit and under and (not was_lit or t - t_under > t_kill):
            return t, lit
        was_lit = lit
        t += dt
    return None, lit


def _filter_rise_us(model, params, v5: float, target: str = "vil") -> float:
    """RWD_EN_N's rise from the sunk level (the LM339B's VOL) until ON reaches VIL (or VIH), at a
    steady +5V, at the fastest corner; inf if ON never gets there. Task 6 (ruling 161, the
    Task 5 record fix (a)): the switch can begin to turn on once ON passes VIL, not VIH, so VIL
    is the level the filter must hold ON under while the supervisor's delay runs."""
    en, sw = params["reward_enable"], params["tps22918"]
    lvl = sw["vil_on_max_v"] if target == "vil" else sw["vih_on_min_v"]
    vth, v0, v1 = model["a_max"] * v5, en["lm339b_vol_max_v"], lvl / model["d_max"]
    return model["tau_min_us"] * math.log((vth - v0) / (vth - v1)) if vth > v1 else math.inf


def _filter_gap_v5_max(params) -> float:
    """The highest +5V at which the supervisor's delay can be running with nothing else
    sinking RWD_EN_N: 90 % of VIT-'s minimum, where the simulation starts tPD_HL."""
    sv = params["tlv803e"]
    return sv["vit_minus_v"] * (1 - sv["vit_acc_pct"] / 100) * (1 - sv["tpd_overdrive_pct"] / 100)


def _t_kill_us(model, params) -> float:
    """tresponse, C240's discharge by the LM339B, ON's RC, tOFF. Task 6 (the Task 5 record fix
    (b)): the discharge is taken at the 4 mA the VOL row is specified at over -40 to 85 C, all
    the way down; the 6 mA over 1.5 V (IOL) is a 25 C figure."""
    en, sw = params["reward_enable"], params["tps22918"]
    v0, v_off = model["a_max"] * en["valid_v"]["+5V"][1], sw["vil_on_max_v"] / model["d_max"]
    c = model["c_max_nf"] * 1e-9
    dis = c * max(0.0, v0 - v_off) / (en["lm339b_isink_at_vol_ma"] / 1e3)
    return en["lm339b_tresponse_ns"] / 1e3 + dis * 1e6 + 1.5 + sw["toff_us"]


def _check_reward_enable_through_power_edges(nets, values, params, *, model=None, vgs_th=None, cases=None) -> dict:
    en, sv, sw = params["reward_enable"], params["tlv803e"], params["tps22918"]
    own_model = model is None
    model = model or _enable_model(nets, values, params)
    vgs_th = en["vgs_th_min_v"] if vgs_th is None else vgs_th
    got = {}
    if model["kind"] == "level":
        t_kill = _t_kill_us(model, params)
        assert t_kill <= en["t_kill_us"], f"the kill takes {t_kill:.2f} us, over t_kill_us {en['t_kill_us']}"
        for r in EDGE_RAILS:
            lo, hi = model["trips"][r]
            assert [round(lo, 3), round(hi, 3)] == en["trip_v"][r], f"[reward_enable] trip_v for {r} is stale: {lo:.3f}-{hi:.3f}"
            assert lo >= en["valid_level_v"][r], f"{r}: trips as low as {lo:.3f} V, under its valid level {en['valid_level_v'][r]} V"
            assert (lo - en["valid_level_v"][r]) * 1e3 >= en["trip_margin_mv"], (
                f"{r}: trips {1e3 * (lo - en['valid_level_v'][r]):.1f} mV over its valid level, under {en['trip_margin_mv']} mV")
            assert hi < en["valid_v"][r][1], f"{r}: trips as high as {hi:.3f} V, over its window"
            lag = max(0.0, en["t_kill_us"] - (lo - en["valid_level_v"][r]) / en["fall_slew_v_per_ms"][r] * 1e3)
            # Task 6 (the Task 5 record fix (b), ruling 161): the tail extends a pulse a valid
            # command lit; it never starts one. Bounded by half the Juicer's lit-width filter
            # [engineering judgment], which leaves the filter a factor of two; lag <= t_kill at
            # any slew, so the bound holds for a collapse at any rate.
            assert lag < en["juicer_reject_us"] / en["tail_filter_fraction_inv"], (
                f"{r}: lit up to {lag:.1f} us under its level on a fall")
            # Task 5b item 0: the lit tail the TOML states, by its own rounded figures.
            stated = en["t_kill_us"] - (en["trip_v"][r][0] - en["valid_level_v"][r]) / en["fall_slew_v_per_ms"][r] * 1e3
            assert abs(max(0.0, stated) - en["lit_tail_us"][r]) <= 0.01, (
                f"[reward_enable] lit_tail_us for {r} is stale: {stated:.3f}")
            got[r] = lag
        bias = ((en["valid_v"]["+5V"][0] - en["vref_v"] - en["vref_err_mv"] / 1e3) / (model["r_bias"] * 1.01) * 1e6,
                (en["valid_v"]["+5V"][1] - en["vref_v"] + en["vref_err_mv"] / 1e3) / (model["r_bias"] * 0.99) * 1e6)
        assert bias[0] >= en["vref_irmin_ua"] and bias[1] <= 1000.0, f"the reference's bias {bias} uA"
        # ON over VIH once every rail is over its trip; sunk, under VIL; the supervisor's sink
        # inside its spec.
        k_on = model["k_min"] * model["trips"]["+5V"][1]
        assert k_on > sw["vih_on_min_v"], f"ON reaches only {k_on:.2f} V at +5V's trip"
        on_sunk = model["d_max"] * en["lm339b_vol_max_v"]
        assert on_sunk < sw["vil_on_max_v"], f"sunk, ON is up to {on_sunk:.3f} V, over VIL"
        i_por = sv["vdd_min_v"] / (model["r_top"] * (1 - en["on_divider_tol"])) * 1e6
        assert i_por <= sv["vpor_sink_ua"], f"{EN_N}'s pull-up asks {i_por:.1f} uA of the supervisor at 1.7 V"
        rel = sv["vit_minus_v"] * (1 + sv["vit_acc_pct"] / 100) * (1 + sv["vhys_pct"][1] / 100)
        assert rel < model["trips"]["+5V"][0], f"the supervisor releases at up to {rel:.3f} V, over +5V's trip"
        # The release-only filter (ruling 160 (m); Task 6, the Task 5 record fix (a)): from the
        # sunk level, ON reaches VIL no sooner than en_filter_margin x tPD_HL at any +5V in the
        # supervisor's gap, up to 90 % of VIT-'s minimum (above it U102's +5V section is valid).
        need = en["en_filter_margin"] * sv["tpd_hl_max_us"]
        top = _filter_gap_v5_max(params)
        grid = [i / 1000 for i in range(0, int(top * 1000) + 1)]
        fastest = min((_filter_rise_us(model, params, v5), v5) for v5 in grid)
        assert fastest[0] >= need, (
            f"ON reaches VIL {fastest[0]:.0f} us after release at +5V {fastest[1]:.3f} V, under {need:.0f} us "
            f"({en['en_filter_margin']} x tPD_HL): the filter does not cover the supervisor's delay")
        if own_model and values.get("C240") == "3.3nF C0G":
            assert round(fastest[0], 1) == en["en_filter_vil_rise_us"], (
                f"[reward_enable] en_filter_vil_rise_us is stale: {fastest[0]:.1f}")
        got |= {"t_kill_us": t_kill, "rise_us": fastest, "on_sunk": on_sunk}
    fails, dark_at_end = [], []
    for label, wave in (cases or _waveforms(params)):
        t, lit_end = _simulate(model, params, wave, vgs_th)
        if t is not None:
            fails.append((label, round(t, 4)))
        elif model["kind"] == "level" and label.startswith("up") and not lit_end:
            dark_at_end.append(label)
    assert not fails, f"the reward LED can light while a rail is under its valid level: {fails[:3]} ({len(fails)} cases)"
    assert not dark_at_end, f"the reward LED never lights with every rail up: {dark_at_end[:2]} ({len(dark_at_end)} cases)"
    return {"trips": model["trips"], "cases": len(cases or _waveforms(params))} | got


def test_reward_enable_through_power_edges(nets, values, params):
    _check_reward_enable_through_power_edges(nets, values, params)


def test_reward_enable_fires_on_task_6s_stale_tail(nets, values, params):
    """Task 5b item 0: the 5.48 us the comment carried after Task 6's fix round 1."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["reward_enable"]["lit_tail_us"] = dict(params["reward_enable"]["lit_tail_us"]) | {"+5V_FIB": 5.48}
    with pytest.raises(AssertionError, match=r"lit_tail_us for \+5V_FIB is stale: 5\.505"):
        _check_reward_enable_through_power_edges(nets, values, bad)


def test_reward_enable_at_the_hot_threshold(nets, values, params):
    """VGS(th) 0.45 V (the hot junction): the level-based enable uses no threshold and holds."""
    _check_reward_enable_through_power_edges(nets, values, params, vgs_th=params["reward_enable"]["vgs_th_hot_v"])


def test_reward_enable_fires_on_the_rc_hold_on_a_stalled_rail(nets, values, params):
    """Ruling 160 (g)'s RC hold, run through the same cases: +5V stalled at 1.5 V for 100 ms lets
    its 1M / 100 nF recharge past VGS(th) with the comparator not valid."""
    stalls = [c for c in _waveforms(params) if c[0] == "+5V stalled at 1.5 V, others up"]
    with pytest.raises(AssertionError, match=r"can light while a rail is under its valid level"):
        _check_reward_enable_through_power_edges(nets, values, params, model=_rc_hold_model(), cases=stalls)


def test_reward_enable_fires_on_the_rc_hold_at_the_hot_threshold(nets, values, params):
    """The RC hold on a 10 ms fall, inside the ramps it claimed to hold: at VGS(th) 0.65 V it
    holds; at the hot junction's 0.45 V its gate's 1M / 100 nF recharges past the threshold while
    +5V falls through the comparator's working range, and it fails."""
    case = [c for c in _waveforms(params) if c[0] == "down 10.0 ms ('+3V3', '+5V', '+5V_FIB') +1.0"]
    assert len(case) == 1
    _check_reward_enable_through_power_edges(nets, values, params, model=_rc_hold_model(), cases=case)
    with pytest.raises(AssertionError, match=r"can light while a rail is under its valid level"):
        _check_reward_enable_through_power_edges(nets, values, params, model=_rc_hold_model(),
                                                 vgs_th=params["reward_enable"]["vgs_th_hot_v"], cases=case)


def test_reward_enable_fires_without_an_enable(nets, values, params):
    """+3V3's section taken off RWD_EN_N: nothing keeps the LED dark while +3V3 is low."""
    bad = dict(nets)
    bad[EN_N] = [n for n in nets[EN_N] if (n[0], n[1]) != ("U102", "13")]
    bad["unconnected-(U102-Pad13)"] = [("U102", "13", "")]
    with pytest.raises(AssertionError, match=r"RWD_EN_N watches \['\+5V', '\+5V_FIB'\]"):
        _check_reward_enable_through_power_edges(bad, values, params)


def test_reward_enable_fires_without_the_supervisor(nets, values, params):
    """U105 off RWD_EN_N: with +5V between 1.73 V and the comparator's 2.72 V, ON passes VIL."""
    bad = dict(nets)
    bad[EN_N] = [n for n in nets[EN_N] if n[0] != "U105"]
    bad["unconnected-(U105-Pad1)"] = [("U105", "1", "")]
    with pytest.raises(AssertionError, match=r"can light while a rail is under its valid level"):
        _check_reward_enable_through_power_edges(bad, values, params)


def test_reward_enable_fires_on_a_trip_under_the_valid_level(nets, values, params):
    """+5V_FIB's divider at 10.0k / 8.06k: the enable releases at about 4.52 V, under its valid level
    4.57 V (ruling 161 (m) fix round 1; 10.7k / 8.06k at 4.699 V was this control under 4.75 V)."""
    bad = dict(values) | {"R330": "8.06k 0.1%"}
    p = dict(params) | {"reward_enable": dict(params["reward_enable"]) | {"trip_v": {
        **params["reward_enable"]["trip_v"], "+5V_FIB": [4.524, 4.654]}}}
    with pytest.raises(AssertionError, match=r"\+5V_FIB: trips as low as 4\.524 V, under its valid level"):
        _check_reward_enable_through_power_edges(nets, bad, p)


def test_reward_enable_fires_on_a_trip_without_margin(nets, values, params):
    """The +5V divider of fix round 1 (10.7k / 8.87k): its low end, 4.455 V, is 0.8 mV over the
    valid level, which rests on a VIO the LM339B specifies only from VS = 5 V."""
    bad = dict(values) | {"R327": "10.7k 0.1%", "R328": "8.87k 0.1%"}
    p = dict(params) | {"reward_enable": dict(params["reward_enable"]) | {"trip_v": {
        **params["reward_enable"]["trip_v"], "+5V": [4.455, 4.583]}}}
    with pytest.raises(AssertionError, match=r"\+5V: trips 0\.8 mV over its valid level, under 10\.0 mV"):
        _check_reward_enable_through_power_edges(nets, bad, p)


def _no_filter(nets) -> dict:
    return {k: [n for n in v if n[0] != "C240"] for k, v in nets.items()}


def test_reward_enable_fires_without_the_filter(nets, values, params):
    """065661e's enable, without C240 (ruling 160 (m)): on a falling +5V, U102's +5V section leaves
    its common-mode range at 3.65 V and U105 asserts up to tPD_HL (50 us) after +5V reaches 3.70 V;
    in between nothing is specified to sink RWD_EN_N, and ON = 0.29 x +5V passes VIL, a new
    pulse with +5V under its level, at the design slew (23.0 V/ms since Q10, ruling 161 (l); 24.23
    with D3) and at a 0.1 ms ramp. With
    tPD_HL taken as 0 the gap closes and the same design passes, so the delay is what fails it."""
    model = _enable_model(_no_filter(nets), values, params)
    assert model["filter"] == [] and model["tau_min_us"] == 0.0
    slew = params["reward_enable"]["fall_slew_v_per_ms"]["+5V"]
    want = (f"+5V down at {slew} V/ms, others up", "down 0.1 ms ('+5V', '+3V3', '+5V_FIB') +1.0")
    cases = [c for c in _waveforms(params) if c[0] in want]
    assert len(cases) == 2
    vgs = params["reward_enable"]["vgs_th_min_v"]
    for label, wave in cases:
        assert _simulate(model, params, wave, vgs)[0] is not None, f"{label}: the unfiltered enable held"
    no_delay = dict(params) | {"tlv803e": dict(params["tlv803e"]) | {"tpd_hl_max_us": 0.0}}
    for label, wave in cases:
        assert _simulate(model, no_delay, wave, vgs)[0] is None, f"{label}: fails even without the delay"
    with pytest.raises(AssertionError, match=r"the filter does not cover the supervisor's delay"):
        _check_reward_enable_through_power_edges(_no_filter(nets), values, params)


def test_reward_enable_fires_on_a_filter_too_fast(nets, values, params):
    """C240 at 470 pF: ON reaches VIL about 12 us after release, under 1.5 x 50 us, and in the
    simulation the LED lights inside the supervisor's delay on a 0.1 ms fall."""
    bad = dict(values) | {"C240": "470pF C0G"}
    with pytest.raises(AssertionError, match=r"ON reaches VIL \d\d us after release .* the filter does not cover"):
        _check_reward_enable_through_power_edges(nets, bad, params)
    model = _enable_model(nets, bad, params)
    ((_label, wave),) = [c for c in _waveforms(params) if c[0] == "down 0.1 ms ('+5V', '+3V3', '+5V_FIB') +1.0"]
    assert _simulate(model, params, wave, params["reward_enable"]["vgs_th_min_v"])[0] is not None


def test_reward_enable_fires_on_a_filter_under_50_us_to_vil(nets, values, params):
    """Task 6 (the Task 5 record fix (a)): C240 at 1.8 nF reaches VIL in about 47 us, under 50 us
    and so under 1.5 x tPD_HL; measured to VIH (the old check) it would take about 115 us and pass."""
    bad = dict(values) | {"C240": "1.8nF C0G"}
    model = _enable_model(nets, bad, params)
    top = _filter_gap_v5_max(params)
    vil = min(_filter_rise_us(model, params, i / 1000) for i in range(0, int(top * 1000) + 1))
    vih = min(_filter_rise_us(model, params, i / 100, "vih") for i in range(0, 551))
    assert vil < 50.0 and vih >= 2 * params["tlv803e"]["tpd_hl_max_us"], (vil, vih)
    with pytest.raises(AssertionError, match=r"ON reaches VIL 4\d us after release .* the filter does not cover"):
        _check_reward_enable_through_power_edges(nets, bad, params)


def test_reward_enable_fires_on_a_long_tail(nets, values, params):
    """Task 6 (the Task 5 record fix (b)): a t_kill of 40 us leaves a lit tail of about 39.5 us
    under +5V's level, over half the Juicer's 54.9 us filter."""
    bad = dict(params) | {"reward_enable": dict(params["reward_enable"]) | {"t_kill_us": 40.0}}
    with pytest.raises(AssertionError, match=r"\+5V: lit up to 39\.5 us under its level on a fall"):
        _check_reward_enable_through_power_edges(nets, values, bad, cases=[])


def test_reward_enable_fires_on_a_slow_kill(nets, values, params):
    """C240 at 33 nF: the comparator's 4 mA (its VOL row) takes about 16 us to empty it, so the kill is counted
    from the filter, not assumed, and exceeds t_kill_us."""
    with pytest.raises(AssertionError, match=r"the kill takes \d\d\.\d\d us, over t_kill_us"):
        _check_reward_enable_through_power_edges(nets, dict(values) | {"C240": "33nF C0G"}, params)


def test_reward_enable_fires_without_on_s_divider(nets, values, params):
    """R378 and R339 at 0 ohm (ON = RWD_EN_N): the comparator's VOL, 0.55 V, is over the switch's VIL 0.5 V,
    so a sinking section no longer holds the switch off."""
    with pytest.raises(AssertionError, match=r"sunk, ON is up to 0\.550 V, over VIL"):
        _check_reward_enable_through_power_edges(nets, dict(values) | {"R378": "0", "R339": "0"}, params)


def test_reward_enable_fires_without_a_pullup(nets, values, params):
    bad = {k: [n for n in v if n[0] != "R333"] for k, v in nets.items()}
    with pytest.raises(AssertionError, match=r"no pull-up to \+5V"):
        _check_reward_enable_through_power_edges(bad, values, params)


def test_reward_enable_fires_when_on_never_reaches_vih(nets, values, params):
    """R333 at 1M: ON is 0.08 x +5V, under VIH at every level: safe, and useless."""
    with pytest.raises(AssertionError, match=r"ON reaches only 0\.\d\d V at \+5V's trip"):
        _check_reward_enable_through_power_edges(nets, dict(values) | {"R333": "1M"}, params)


def test_reward_enable_fires_when_it_never_releases(nets, values, params):
    """The end-state check on its own: a model whose ON never passes VIL, run through the ramps."""
    model = _enable_model(nets, values, params) | {"a_max": 0.05}
    ups = [c for c in _waveforms(params) if c[0].startswith("up 1.0 ms")][:2]
    with pytest.raises(AssertionError, match=r"never lights with every rail up"):
        _check_reward_enable_through_power_edges(nets, values, params, model=model, cases=ups)


# --- the fault table -----------------------------------------------------------------------
FAULT_ROWS = ("Board off", "Power-up", "Power-down", "Dead LED driver", "Pulled fiber",
              "Ambient light into an open port")


def _fault_table(text: str) -> dict[str, str]:
    i = text.index("## 13. Juicer fiber links: the fault table")
    rows = {}
    for line in text[i:].splitlines()[1:]:
        if line.startswith("## "):
            break
        if line.startswith("| ") and not line.startswith("| Case") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            rows[cells[0].strip("*")] = line
    return rows


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _check_juicer_fault_table(nets, values, params, text: str) -> None:
    rows = _fault_table(text)
    missing = [r for r in FAULT_ROWS if r not in rows]
    assert not missing, f"constraints.md's fault table lacks rows {missing}"
    # Fix round 1: every row has the header's cells (a merged cell empties the last column).
    i = text.index("## 13. Juicer fiber links: the fault table")
    header = next(line for line in text[i:].splitlines() if line.startswith("| Case"))
    width = len(_cells(header))
    short = {case: len(_cells(line)) for case, line in rows.items() if len(_cells(line)) != width}
    assert not short, f"fault-table rows with a cell count other than the header's {width}: {short}"
    lv = _check_st_receivers_dark_and_unpowered_levels(nets, values, params)
    # Board off: the reward dark, held by fitted parts.
    _check_reward_tx_dark_when_off(nets, values, params)
    # Power-up and power-down: the enable, in every rail order; the receivers read their dark levels.
    _check_reward_enable_through_power_edges(nets, values, params)
    assert lv["witness"]["dark"] == lv["status"]["dark"] == "HIGH"
    # Dead LED driver: the LED has one path: anode only through its resistor, cathode only to the switch.
    pm = _pinmap(nets)
    u, rd, chain = _reward_chain(nets, values, params)
    assert {r for r, _p, _f in nets[pm[u]["2"]]} == {u, rd}, f"{u}'s anode has another source"
    assert {r for r, _p, _f in nets[pm[u]["3"]]} == {u, chain[0]}, f"{u}'s cathode has another path"
    sw = _check_reward_switch(nets, values, params)["switch"]
    taps = _vout_taps(nets, pm, values)       # Task 5b item 2: the 47k to U108, 72 uA at most
    assert {r for r, _p, _f in nets[_other(pm, rd, pm[u]["2"])]} - taps == {rd, sw}, f"{rd}'s supply has another source"
    assert all("72 µA" in rows["Dead LED driver"] for _ in taps), "the reward-available tap's bound is not stated"
    assert "one dose" in rows["Dead LED driver"], "the stuck-on switch's single dose is not stated"
    # Pulled fiber: every receiver reads its dark level.
    assert lv["PD1"]["dark"] == "LOW" and lv["CAM_FRAME_EYE"]["dark"] == "HIGH"
    assert params["afbr_2624z"]["dark_level"] == 0 and "`HUB_RX` LOW" in rows["Pulled fiber"], (
        "the hub receiver's dark level (AFBR-2624Z, LOW) is not the fault table's")
    # Ambient light: not the board's to control; the row must say to cap the ports.
    assert "cap" in rows["Ambient light into an open port"].lower()


def test_juicer_fault_table(nets, values, params):
    _check_juicer_fault_table(nets, values, params, CONSTRAINTS.read_text())


def test_juicer_fault_table_fires_on_a_missing_row(nets, values, params):
    text = CONSTRAINTS.read_text()
    rows = _fault_table(text)
    with pytest.raises(AssertionError, match=r"lacks rows \['Pulled fiber'\]"):
        _check_juicer_fault_table(nets, values, params, text.replace(rows["Pulled fiber"] + "\n", ""))


def test_juicer_fault_table_fires_on_a_merged_cell(nets, values, params):
    """The Board off row with its Witness and Status cells run together: 4 cells for 5."""
    text = CONSTRAINTS.read_text()
    line = _fault_table(text)["Board off"]
    c = _cells(line)
    merged = "| " + " | ".join(c[:2] + [c[2] + " " + c[3]] + c[4:]) + " |"
    with pytest.raises(AssertionError, match=r"cell count other than the header's 5: \{'Board off': 4\}"):
        _check_juicer_fault_table(nets, values, params, text.replace(line, merged))


def test_juicer_fault_table_fires_on_a_second_path_to_the_led(nets, values, params):
    bad = dict(nets)
    bad["U101_K"] = list(nets["U101_K"]) + [("Q999", "3", "D")]
    with pytest.raises(AssertionError, match=r"U101's cathode has another path"):
        _check_juicer_fault_table(bad, values, params, CONSTRAINTS.read_text())


# --- Task 5b item 1: the status USB adapter is gone ------------------------------------------
# U99 (MCP2221A) and its caps C233/C234, J61 (USB-B), U106/U107 (USBLC6-2SC6), the reset stage
# Q7, Q8, R336-R338: burned, never reused. Their nets go with them.
REMOVED_REFS_T5B_STATUS = ("U99", "C233", "C234", "J61", "U106", "U107", "Q7", "Q8", "R336", "R337", "R338")
REMOVED_NETS_T5B_STATUS = ("STATUS_VBUS", "STATUS_RST_G", "STATUS_RST", "STATUS_USB_DP", "STATUS_USB_DM")


def _check_status_usb_removed(nets, values) -> None:
    back = [r for r in REMOVED_REFS_T5B_STATUS if r in values]
    assert not back, f"{back} are back: Task 5b item 1 burned them"
    left = [n for n in REMOVED_NETS_T5B_STATUS if n in nets]
    assert not left, f"{left}: a net of the removed status adapter remains"


def test_status_usb_removed(nets, values):
    _check_status_usb_removed(nets, values)


def test_status_usb_removed_fires_on_j61_back(nets, values):
    with pytest.raises(AssertionError, match=r"\['J61'\] are back"):
        _check_status_usb_removed(nets, dict(values) | {"J61": "USB-B1HSW6"})


def test_status_usb_removed_fires_on_a_left_net(nets, values):
    with pytest.raises(AssertionError, match=r"\['STATUS_VBUS'\]: a net of the removed status adapter"):
        _check_status_usb_removed(dict(nets) | {"STATUS_VBUS": [("R9", "1", "")]}, values)


# --- Task 5b items 2 and 6: reward available and the PD edge lines into U78 ------------------
# RP2354A QFN-60 pins of the GPIOs used here (datasheet p.14 pinout, as check_breakout_booth_fiber's
# _MCU_GPIO_PIN): GPIO3 pin 5, GPIO7 pin 10, GPIO8 pin 12.
MCU_REF = "U78"
MCU_PIN_OF_GPIO = {3: "5", 7: "10", 8: "12", 9: "13", 14: "18", 15: "19", 23: "35", 24: "36", 25: "37"}
LVC = "SN74LVC541APW"


def _mcu_input_chain(nets, values, gpio: int) -> tuple[str, str, str, str]:
    """(U78's net, the buffer, its input net, its VCC net) for one U78 GPIO fed by an SN74LVC541A."""
    pm = _pinmap(nets)
    net = pm[MCU_REF][MCU_PIN_OF_GPIO[gpio]]
    assert not net.startswith("unconnected-"), f"GPIO{gpio} (U78 pin {MCU_PIN_OF_GPIO[gpio]}) is unconnected"
    others = [(r, p) for r, p, _f in nets[net] if r != MCU_REF]
    bufs = [(r, p) for r, p in others if values.get(r) == LVC and 11 <= int(p) <= 18]
    assert len(bufs) == 1 and len(others) == 1, (
        f"GPIO{gpio} ({net}) is driven by {others}, not by one {LVC} output alone")
    (buf, y), = bufs
    assert pm[buf]["1"] == pm[buf]["19"] == pm[buf]["10"] == "DGND", f"{buf}: OE1/OE2/GND not on DGND"
    return net, buf, pm[buf][str(20 - int(y))], pm[buf]["20"]


def _check_mcu_status_inputs(nets, values, params) -> dict:
    """Items 2 and 6 (ruling 162 (c)): 'reward available' (RWD_TX_VOUT, the reward switch's output)
    and the PD edge receivers' DATA (PD1_FIB, PD2_FIB) reach U78 GPIO3, 7 and 8 through an
    SN74LVC541A on U78's own IOVDD rail, so U78 never sees more than its IOVDD and nothing drives
    it while it is unpowered."""
    m, rp, lvc = params["mcu_status_inputs"], params["rp2350"], params["sn74lvc541a"]
    pm = _pinmap(nets)
    iovdd = {pm[MCU_REF][p] for p in m["mcu_iovdd_pins"]}
    assert iovdd == {m["buffer_rail"]}, f"U78's IOVDD pins are on {iovdd}"
    v_cc = params["st_rx_pullups"]["rail_v"][m["buffer_rail"]]
    assert v_cc[1] <= rp["iovdd_abs_max_v"]     # the buffer's highest output is IOVDD's own highest
    guard = params["st_rx_pullups"]["guard_v"]
    out = {}
    for role, gpio in m["gpio"].items():
        net, buf, a_net, vcc = _mcu_input_chain(nets, values, gpio)
        assert vcc == m["buffer_rail"], (
            f"{role}: {buf} is on {vcc}, not U78's IOVDD {m['buffer_rail']}: its output could exceed IOVDD "
            f"or drive U78 unpowered")
        # The buffer's output into U78: VOH >= VCC - 0.2 V and VOL <= 0.2 V at 100 uA (SCAS298O p.7).
        assert v_cc[0] - m["lvc_voh_drop_v"] >= rp["vih_min_v"] + guard and m["lvc_vol_v"] <= rp["vil_max_v"] - guard
        src = m["sources"][role]
        if a_net == src:
            series = None
        else:
            rs = _bridge(nets, pm, a_net, src)
            assert len(rs) == 1 and {r for r, _p, _f in nets[a_net]} == {buf, rs[0]}, (
                f"{role}: {buf}'s input {a_net} does not reach {src} through one resistor")
            series = rs[0]
        out[role] = {"buffer": buf, "net": net, "input": a_net, "series": series}
    # Reward available: the switch's output, through the series resistor.
    ra = out["RWD_AVAIL"]
    assert ra["series"], "RWD_AVAIL: no series resistor between the reward LED's anode supply and the buffer"
    r = _ohms(values[ra["series"]])
    en, sw = params["reward_enable"], params["tps22918"]
    v_on = en["valid_level_v"]["+5V_FIB"] - sw["ron_max_ohm"] * params["reward_tx"]["if_max_ma"] / 1e3 - r * 1.01 * lvc["ii_max_ua"] * 1e-6
    v_off = r * 1.01 * lvc["ii_max_ua"] * 1e-6 + sw["rpd_max_ohm"] * sw["isd_max_ua_5v5"] * 1e-6
    i_fault = v_cc[1] / (r * 0.99) * 1e6
    assert v_on >= lvc["v_ih_min_v"] + guard, f"RWD_AVAIL reads {v_on:.3f} V with the switch on: under VIH"
    assert v_off <= lvc["v_il_max_v"] - guard, f"RWD_AVAIL reads {v_off:.3f} V with the switch off: over VIL"
    assert i_fault <= params["reward_tx"]["i_dark_ma"] * 1e3, (
        f"RWD_AVAIL: {ra['series']} ({values[ra['series']]}) lets {i_fault:.0f} uA from a failed buffer input into "
        f"the reward LED's supply, over the {params['reward_tx']['i_dark_ma'] * 1e3:.0f} uA that keeps it dark")
    assert params["external_supply_5v"]["envelope_v"][1] <= lvc["v_i_max_v"]
    assert abs(v_on - m["rwd_on_min_v"]) <= 6e-4 and abs(v_off - m["rwd_off_max_v"]) <= 6e-4 \
        and abs(i_fault - m["rwd_fault_ua"]) <= 0.06, "[mcu_status_inputs] rwd figures are stale"
    # The PD taps: straight from the DATA nets, which stay 5.5 V-safe for the buffer (5.10 V).
    for role in ("PD1_EDGE", "PD2_EDGE"):
        assert out[role]["series"] is None, f"{role}: a series part on the edge tap"
        lv = _rx_dark_level(nets, values, params, out[role]["input"])
        assert lv["rail"] == "+5V" and params["st_rx_pullups"]["rail_v"]["+5V"][1] <= lvc["v_i_max_v"]
        # With +3V3_FIB off (+5V up): the buffer is in Ioff, 10 uA at most from the line.
        rpu = _ohms(values[lv["pullup"]]) * 1.01
        v_unp = params["st_rx_pullups"]["rail_v"]["+5V"][0] - rpu * (lv["leak_ua"] - lvc["ii_max_ua"] + lvc["ioff_max_ua"]) * 1e-6
        assert v_unp >= lv["need"], f"{role}: dark {v_unp:.3f} V with U78's rail off"
        # The added load on the PD line's rising edge (Ci, SCAS298O p.7, typical) to the AHCT540's VIH.
        lo, _hi = params["st_rx_pullups"]["rail_v"]["+5V"]
        tau = rpu * m["lvc_ci_pf"] * 1e-12 * 1e9
        dt = tau * math.log((lo - params["hfbr_2412tz"]["vol_max_v"]) / (lo - 2.0))
        assert dt <= m["pd_added_delay_max_ns"], f"{role}: the tap adds {dt:.1f} ns to the line's rising edge"
        assert [round(tau, 1), round(dt, 1)] == [m["pd_added_tau_ns"], m["pd_added_delay_ns"]], "[mcu_status_inputs] PD figures are stale"
    assert [out[r]["net"] for r in ("RWD_AVAIL", "PD1_EDGE", "PD2_EDGE")] == ["RWD_AVAIL_MCU", "PD1_EDGE_MCU", "PD2_EDGE_MCU"]
    return out


def test_mcu_status_inputs(nets, values, params):
    got = _check_mcu_status_inputs(nets, values, params)
    assert len({v["buffer"] for v in got.values()}) == 1


def test_mcu_status_inputs_fire_on_a_buffer_on_plus5v_fib(nets, values, params):
    pm = _pinmap(nets)
    buf = [r for r, p, _f in nets["PD1_EDGE_MCU"] if values.get(r) == LVC][0]
    bad = {k: [n for n in v if n[:2] != (buf, "20")] for k, v in nets.items()}
    bad["+5V_FIB"] = bad["+5V_FIB"] + [(buf, "20", "VCC")]
    with pytest.raises(AssertionError, match=r"is on \+5V_FIB, not U78's IOVDD"):
        _check_mcu_status_inputs(bad, values, params)


def test_mcu_status_inputs_fire_on_a_pd_line_straight_into_u78(nets, values, params):
    """PD1_FIB (pulled to +5V) on U78's GPIO7 directly: 5 V on a pin whose IOVDD may be off."""
    bad = {k: [n for n in v if n[:2] != ("U78", "10")] for k, v in nets.items()}
    bad["PD1_FIB"] = bad["PD1_FIB"] + [("U78", "10", "GPIO7")]
    bad["unconnected-(U78-GPIO7)"] = []
    with pytest.raises(AssertionError, match=r"GPIO7 \(PD1_FIB\) is driven by .*not by one SN74LVC541APW output"):
        _check_mcu_status_inputs(bad, values, params)


def test_mcu_status_inputs_fire_on_a_small_series_resistor(nets, values, params):
    ra = [r for r, _p, _f in nets["RWD_TX_VOUT"] if r.startswith("R") and values[r] == "47k"][0]
    with pytest.raises(AssertionError, match=r"lets 3\d\d\d uA from a failed buffer input"):
        _check_mcu_status_inputs(nets, dict(values) | {ra: "1k"}, params)


def test_mcu_status_inputs_fire_on_a_slow_pd_tap(nets, values, params):
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["mcu_status_inputs"]["lvc_ci_pf"] = 50.0
    with pytest.raises(AssertionError, match=r"PD1_EDGE: the tap adds 1\d\d\.\d ns"):
        _check_mcu_status_inputs(nets, values, bad)


# --- Task 5b item 3: the hub link on AFBR-1624Z / AFBR-2624Z ----------------------------------
def test_afbr_hub_link(nets, values, params):
    got = _check_afbr_hub_link(nets, values, params)
    assert got["gpio0_ma"] < 3.0


def test_afbr_hub_link_fires_on_a_receiver_without_its_filter(nets, values, params):
    pm = _pinmap(nets)
    rx = [u for u, p, _f in nets["HUB_RX"] if values.get(u) == AFBR_RX][0]
    node = pm[rx][params["afbr_2624z"]["pins"]["VCC"]]
    bad = {k: [n for n in v if n[:2] != (rx, params["afbr_2624z"]["pins"]["VCC"])] for k, v in nets.items()}
    bad["+3V3_FIB"] = bad["+3V3_FIB"] + [(rx, params["afbr_2624z"]["pins"]["VCC"], "VCCR")]
    with pytest.raises(AssertionError, match=r"straight on \+3V3_FIB, not through Figure 2's 1 uH"):
        _check_afbr_hub_link(bad, values, params)


def test_afbr_hub_link_fires_on_a_pulled_up_receiver(nets, values, params):
    """The HFBR-era 470 ohm to +3V3_FIB left on HUB_RX."""
    bad = dict(nets)
    bad["HUB_RX"] = list(nets["HUB_RX"]) + [("R9303", "1", "")]
    bad["+3V3_FIB"] = list(nets["+3V3_FIB"]) + [("R9303", "2", "")]
    with pytest.raises(AssertionError, match=r"HUB_RX: \['R9303'\] on the line"):
        _check_afbr_hub_link(bad, dict(values) | {"R9303": "470"}, params)


def test_afbr_hub_link_fires_on_a_stiff_pulldown(nets, values, params):
    """1k on Data In: 3.365 V over 1k || 2k draws 5.1 mA, over GPIO0's 4 mA drive."""
    pm = _pinmap(nets)
    (pd,) = _bridge(nets, pm, "HUB_TX", "DGND")
    with pytest.raises(AssertionError, match=r"HUB_TX: pull-down"):
        _check_afbr_hub_link(nets, dict(values) | {pd: "1k"}, params)


def test_afbr_hub_link_fires_on_a_5v_receiver_supply(nets, values, params):
    """VCCR on +5V_FIB: VOH could reach 5.4 V, over U78's IOVDD + 0.5 V."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["afbr_2624z"]["voh_max_over_vcc_v"] = 5.25 + 0.3 - 3.235
    with pytest.raises(AssertionError, match=r"HUB_RX: VOH up to 5\.68 V, over U78's IOVDD \+ 0\.5 V"):
        _check_afbr_hub_link(nets, values, bad)


def _check_hub_optical_budget(params) -> float:
    t, r, o = params["afbr_1624z"], params["afbr_2624z"], params["hub_link_optical"]
    budget = t["pn_min_dbm"] - r["pin_min_dbm"]
    loss = o["length_max_m"] * o["pof_loss_db_per_m"] + o["inline_matings"] * o["mating_loss_db"]
    margin = budget - loss
    assert margin >= o["margin_floor_db"], (
        f"hub link: {budget:.2f} dB budget less {loss:.2f} dB loss leaves {margin:.2f} dB, under the {o['margin_floor_db']} dB floor")
    assert t["pn_max_dbm"] <= r["pin_max_dbm"], "a zero-length link overloads the receiver"
    assert t["ps_off_max_dbm"] <= r["pin_off_dbm"], "the transmitter's off state can read as light"
    assert round(margin, 2) == o["margin_db"], f"[hub_link_optical] margin_db is stale: {margin:.2f}"
    return margin


def test_hub_optical_budget(params):
    assert _check_hub_optical_budget(params) > 10.0


def test_hub_optical_budget_fires_at_50_m(params):
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["hub_link_optical"]["length_max_m"] = 50.0
    with pytest.raises(AssertionError, match=r"leaves -\d+\.\d\d dB, under the 3\.0 dB floor"):
        _check_hub_optical_budget(bad)


def _hub_pwd(t: dict, r: dict, length_m: float) -> tuple[float, float]:
    """How late a transition can open a bit and how early one can close it, against the falling
    start edge: both parts' 1st-pulse PWD (Tx p.9, Rx p.10) and the Rx's +-0.1 ns per 10 m of
    fiber (note 11) on both sides (fix round 2: the model is symmetric)."""
    spread = length_m / 10 * r["pwd_per_10m_ns"]
    return (t["pwd_first_ns"][1] + r["pwd_init_ns"][1] + spread,
            -(t["pwd_first_ns"][0] + r["pwd_init_ns"][0]) + spread)


def _hub_sampling(o: dict, t: dict, r: dict, length_m: float, line_rate_mbd: float) -> tuple[float, int, str]:
    """Fix round 1 (the controller's ruling: the PIO UART receiver resyncs on the start bit only).
    Every sample of a character is timed from the start bit's falling edge, so the receiver's
    sample clock walks against the sender's bit clock across all `bits_per_char` bits (start, 8
    data, stop) at the two crystals' summed tolerance. Times from the start edge at the receiver:
    the PIO sees it up to one sample late (its 2-cycle input synchroniser delays the edge and the
    samples alike, so it cancels), and samples bit k (sample_after_edge + oversample x k) samples
    later. Bit k's sample must fall after the transition that opens it and before the one that
    closes it. Falling edges are the reference; rising edges move against them by the pulse-width
    distortion, the 1st-pulse figures on both parts (Tx p.9, Rx p.10) and the length term, so a
    transition that opens a bit may come up to `late` ns late and one that closes it up to `early`
    ns early. Returns (worst margin in ns, the bit, which side)."""
    bit = 1e3 / line_rate_mbd
    div = o["pio_clock_mhz"] / (line_rate_mbd * o["oversample"])
    assert abs(div - round(div)) < 1e-9 and div >= 1, f"PIO divider {div:.3f} is not an integer"
    ts = bit / o["oversample"]
    late, early = _hub_pwd(t, r, length_m)
    worst = (math.inf, -1, "")
    # Both directions: the sender's crystal sets the bit, the receiver's the sample (board -> hub
    # ticks and commands, hub -> board data), each end off by up to its tolerance either way.
    for k, (tx_ppm, rx_ppm) in itertools.product(range(o["bits_per_char"]), (
            (o["crystal_ppm_board"], o["crystal_ppm_hub"]), (o["crystal_ppm_hub"], o["crystal_ppm_board"]))):
        et, er = tx_ppm * 1e-6, rx_ppm * 1e-6
        n = o["sample_after_edge"] + o["oversample"] * k
        first = n * ts * (1 - er)                    # detected at once, a fast receiver
        last = (n + 1) * ts * (1 + er)               # detected one sample late, a slow receiver
        opens = k * bit * (1 + et) + (late if k else 0.0)   # the start edge itself is the reference
        closes = (k + 1) * bit * (1 - et) - early
        for m, side in ((first - opens, f"bit {k}: the PIO samples as early as {first:.2f} ns, before the bit opens ({opens:.2f} ns)"),
                        (closes - last, f"bit {k}: the PIO samples up to {last:.2f} ns after the start edge, past the bit's end ({closes:.2f} ns)")):
            if m < worst[0]:
                worst = (m, k, side)
    return worst


def _check_hub_timing(params) -> float:
    """The hub link's bit timing at 25 MBd and at the 12.5 MBd fallback (wl-xhub
    docs/superpowers/specs/2026-12-19-wl-xhub-design.md section 8, format v1.1: `LINK_BAUD` a
    named constant in both firmwares, 12.5 MBd the fallback), with start-bit-only resync over a
    whole 8N1 character (_hub_sampling)."""
    t, r, o = params["afbr_1624z"], params["afbr_2624z"], params["hub_link_timing"]
    l = params["hub_link_optical"]["length_max_m"]
    assert o["resync"] == "start bit only", f"[hub_link_timing] resync {o['resync']!r}: the model is start-bit-only"
    late, early = _hub_pwd(t, r, l)
    assert (round(late, 2), round(early, 2)) == (o["pwd_late_ns"], o["pwd_early_ns"]), (
        f"[hub_link_timing] pwd_late_ns / pwd_early_ns are stale: {late:.2f} / {early:.2f}")
    got = {}
    for rate in (o["line_rate_mbd"], o["fallback_rate_mbd"]):
        assert rate <= min(t["data_rate_max_mbd"], 50.0)
        margin, k, why = _hub_sampling(o, t, r, l, rate)
        assert margin >= o["margin_floor_ns"], f"hub link at {rate:g} MBd, {why}"
        got[rate] = margin
    assert round(got[o["line_rate_mbd"]], 2) == o["margin_ns"], (
        f"[hub_link_timing] margin_ns is stale: {got[o['line_rate_mbd']]:.2f}")
    assert round(got[o["fallback_rate_mbd"]], 2) == o["fallback_margin_ns"], (
        f"[hub_link_timing] fallback_margin_ns is stale: {got[o['fallback_rate_mbd']]:.2f}")
    return got[o["line_rate_mbd"]]


def test_hub_timing(params):
    assert _check_hub_timing(params) > 3.0


def test_hub_timing_fires_at_4x_oversampling_late(params):
    """Sampling 5 of 6 samples after the edge: every bit fails; the stop bit's sample, up to
    400.04 ns (400.03 with the hub at +-65 ppm), is past its 389.92 ns end by the most."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["hub_link_timing"]["sample_after_edge"] = 5
    with pytest.raises(AssertionError, match=r"at 25 MBd, bit 9: the PIO samples up to 400\.04 ns after the start edge, past the bit's end \(389\.92 ns\)"):
        _check_hub_timing(bad)


def test_hub_timing_fires_on_a_one_percent_clock(params):
    """A hub on a +-1 % clock (a free-running oscillator, no crystal): by the stop bit its samples
    have walked about 4 ns, past the bit's end. The break-even is about 8,200 ppm for the pair."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["hub_link_timing"]["crystal_ppm_hub"] = 10000.0
    with pytest.raises(AssertionError, match=r"at 25 MBd, bit 9: the PIO samples up to 3\d\d\.\d\d ns after the start edge, past the bit's end"):
        _check_hub_timing(bad)


def test_hub_timing_fires_on_a_one_sided_length_term(params):
    """Fix round 2: the length term on the early side only (late 11.00 ns) is the old model."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["hub_link_timing"]["pwd_late_ns"] = 11.0
    with pytest.raises(AssertionError, match=r"pwd_late_ns / pwd_early_ns are stale: 11\.05 / 10\.05"):
        _check_hub_timing(bad)


def test_hub_timing_needs_start_bit_only_resync(params):
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["hub_link_timing"]["resync"] = "every edge"
    with pytest.raises(AssertionError, match=r"the model is start-bit-only"):
        _check_hub_timing(bad)


def test_afbr_hub_link_fires_on_a_rail_too_low(nets, values, params):
    """+3V3_FIB's low end at 3.10 V: under the parts' 3.135 V minimum (p.8)."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["st_rx_pullups"]["rail_v"] = dict(bad["st_rx_pullups"]["rail_v"]) | {"+3V3_FIB": [3.10, 3.365]}
    with pytest.raises(AssertionError, match=r"\+3V3_FIB 3\.1-3\.365 V \(less 1\.9 mV in the 1 uH\) is outside"):
        _check_afbr_hub_link(nets, values, bad)


# --- Task 5b item 4: the spare fiber positions, DNP ---------------------------------------------
BOOTH_SHEET = REPO / "hardware" / "breakout" / "sheets" / "booth-fiber.kicad_sch"
SPARES = {   # net -> (U78 GPIO, part)
    "SPARE_VL_TX": (9, "AFBR-1624Z"), "SPARE_VL_RX": (14, "AFBR-2624Z"),
    "SPARE_ST_TX": (15, TX_VALUE), "SPARE_ST_RX": (23, RX_VALUE),
}
SUPPLY_NETS = {"DGND", "AGND", "+3V3_FIB", "+5V_FIB"}
TASK5_DNP = {"U95", "C229"}     # Task 5's reserved behaviour frame-time receiver (ruling 160 (a))


def _sheet_dnp_refs(text: str) -> set[str]:
    out = set()
    for m in re.finditer(r'\n\t\(symbol\n\t\t\(lib_id "[^"]+"\)(.*?)\(property "Reference" "([^"]+)"', text, re.S):
        if "(dnp yes)" in m.group(1):
            out.add(m.group(2))
    return out


@pytest.fixture(scope="module")
def dnp_refs() -> set[str]:
    return _sheet_dnp_refs(BOOTH_SHEET.read_text())


def _spare_network(nets, pm, values, net: str, part: str, mcu: str) -> tuple[set[str], set[str]]:
    """Everything on the spare line and behind it, U78 aside: walked over non-supply nets (the
    spare net, a VCC node, an LED's anode and cathode nets). The spare part itself is walked
    through; any other IC met is returned as foreign and not walked."""
    seen, todo, foreign = set(), [net], set()
    done_nets = set()
    while todo:
        n = todo.pop()
        if n in done_nets or n in SUPPLY_NETS or n.startswith("unconnected-"):
            continue
        done_nets.add(n)
        for r, _p, _f in nets[n]:
            if r == mcu or r in seen or r in foreign:
                continue
            if r.startswith("U") and values.get(r) != part:
                foreign.add(r)
                continue
            seen.add(r)
            todo.extend(pm[r].values())
    return seen, foreign


def _check_fiber_spares(nets, values, params, dnp: set[str]) -> dict:
    """Item 4 (ruling 162 (e)): one AFBR-1624Z, one AFBR-2624Z, one HFBR-1414TZ and one HFBR-2412TZ
    wired to spare U78 GPIOs as their fitted equivalents are, every part and its network DNP. With
    nothing fitted a spare net holds only U78's pad: from reset that pad has its input buffer off
    and its pull-down on ([rp2350] pad_reset, PADS_BANK0 Table 898 p.713), so it neither floats nor
    toggles, and with IE clear RP2350-E9 (p.1358) does not arise."""
    pm = _pinmap(nets)
    rp, sp = params["rp2350"], params["fiber_spares"]
    mcu = _one(values, MCU_VALUE)
    assert rp["pad_reset"]["IE"] == 0 and rp["pad_reset"]["PDE"] == 1 and rp["pad_reset"]["PUE"] == 0, (
        f"[rp2350] pad_reset {rp['pad_reset']}: an unfitted spare line rests on IE 0, PDE 1, PUE 0")
    found: set[str] = set()
    used = {g for n, (g, _v) in SPARES.items()}
    for net, (gpio, part) in SPARES.items():
        assert net in nets, f"{net}: no such net"
        got = _gpio_of(nets, values, net)
        assert got == gpio and gpio <= rp["ft_gpio_max"], f"{net}: on GPIO{got}, expected the FT GPIO{gpio}"
        net_parts, foreign = _spare_network(nets, pm, values, net, part, mcu)
        assert not foreign, f"{net}: {sorted(foreign)} read or drive the spare line"
        parts = [r for r in net_parts if values.get(r) == part]
        assert len(parts) == 1, f"{net}: {len(parts)} {part}"
        live = sorted(r for r in net_parts if r not in dnp)
        assert not live, f"{net}: {live} fitted; a spare and its whole network are DNP"
        found |= net_parts
    # The walk cannot reach a rail-side capacitor (C250, C253, C254: both its ends on supplies), so
    # the list is checked against the sheet's DNP flags too: every DNP part but Task 5's U95 and
    # C229 is a spare's, and every part the walk found is on the list.
    assert found <= set(sp["refs"]), f"[fiber_spares] refs lack {sorted(found - set(sp['refs']))}"
    assert set(sp["refs"]) == dnp - TASK5_DNP, (
        f"[fiber_spares] refs {sorted(set(sp['refs']) ^ (dnp - TASK5_DNP))} differ from the sheet's DNP parts")
    rest = set(sp["refs"]) - found
    assert all(r.startswith("C") and set(pm[r].values()) <= SUPPLY_NETS for r in rest), rest
    assert len(used) == 4 and not used & set(sp["gpio_left"]), "a spare GPIO is reused"
    # As their fitted equivalents are: the AFBR pair through Figure 2's filter; the ST Tx with its
    # drive, MOSFET and gate pull-down; the ST Rx with its pull-up to U78's rail and its 100 nF.
    vl_tx = [r for r, _p, _f in nets["SPARE_VL_TX"] if values.get(r) == "AFBR-1624Z"][0]
    vl_rx = [r for r, _p, _f in nets["SPARE_VL_RX"] if values.get(r) == "AFBR-2624Z"][0]
    _afbr_supply(nets, pm, values, params["afbr_1624z"], vl_tx, "+3V3_FIB")
    _afbr_supply(nets, pm, values, params["afbr_2624z"], vl_rx, "+3V3_FIB")
    (pd,) = _bridge(nets, pm, "SPARE_VL_TX", "DGND")
    assert values[pd] == params["afbr_1624z"]["data_in_pulldown"]
    sp_tx = params["hfbr_1414tz"]
    _check_st_tx(nets, values, params, "SPARE_ST_TX", figs=sp["st_tx"], i_floor=sp["st_tx_if_min_ma"],
                 v_lo=min(sp_tx["supply_v"][0], sp["all_fitted_r1max_corner_v"]))
    st_rx = [r for r, _p, _f in nets["SPARE_ST_RX"] if values.get(r) == RX_VALUE][0]
    rx = params["hfbr_2412tz"]
    assert pm[st_rx][rx["vcc_pin"]] == "+5V_FIB"
    (pu,) = _bridge(nets, pm, "SPARE_ST_RX", "+3V3_FIB")
    assert _ohms(values[pu]) == rx["pullup_ohms"], f"SPARE_ST_RX: pull-up {values[pu]}"
    return {"refs": found}


def _check_spare_st_tx_drive(nets, values, params) -> dict:
    """Fix round 1 (the controller's ruling on concern 8): the spare ST transmitter is sized for an
    edge or level line, not the reward's 60 mA, so that F6 holds 1.5x with every spare fitted
    (test_netlist test_fib_spares_fitted). Its resistor, read from the netlist, gives IF >= p.15's
    43 mA design point at the worst corner: the lower of the HFBR envelope's 4.75 V and +5V_FIB's
    all-fitted R_1max corner, VF at its 60 mA maximum (p.20; lower at 43 mA), R high by its
    tolerance and TCR, the AO3400A's RDS(on) in series. The light then reaches the far receiver
    over the spare's stated reach (fix round 2, the controller's ruling: 100 m of 50/125 and at
    most ONE inline mating, [fiber_spares] spare_reach_m, spare_max_inline_matings): PT50 min at
    60 mA (p.22) less p.15's -1.55 dB at 43 mA (Figure 10, typical), Figure 5's 2.7 dB/km, p.15's
    1.5 dB of aging and 0.75 dB per mated ST pair (the TIA-568 connector-loss bound, not a
    datasheet figure), at or over the receiver's -24 dBm (p.26). [juicer_fiber]'s 2 matings do
    not fit: a link that needs them is a redesign, not a fit."""
    sp, tx, rt, ac = params["fiber_spares"], params["hfbr_1414tz"], params["reward_tx"], params["yageo_ac2010"]
    pm = _pinmap(nets)
    u = sp["st_tx_ref"]
    assert values.get(u) == "HFBR-1414TZ", f"[fiber_spares] st_tx_ref {u} is {values.get(u)}"
    (rd,) = [r for r, _p, _f in nets[pm[u]["2"]] if r.startswith("R")]
    r_ohm = _ohms(values[rd])
    tol = tx["r_tol"] + ac["tcr_ppm_per_c"] * 1e-6 * ac["tcr_span_c"]
    v_low = min(tx["supply_v"][0], sp["all_fitted_r1max_corner_v"])
    i_min = (v_low - tx["vf_max_v"]) / (r_ohm * (1 + tol) + tx["q_rds_on_max_ohm"]) * 1e3
    i_max = (tx["supply_v"][1] - tx["vf_min_v"]) / (r_ohm * (1 - tol)) * 1e3
    assert i_min >= sp["st_tx_if_min_ma"], (
        f"{rd} ({values[rd]}) gives the spare ST transmitter {i_min:.1f} mA at {v_low} V, under p.15's "
        f"{sp['st_tx_if_min_ma']:g} mA design point")
    assert i_max < tx["if_dc_abs_max_ma"], f"{rd}: up to {i_max:.1f} mA, over the {tx['if_dc_abs_max_ma']:g} mA absolute maximum"
    n = sp["spare_max_inline_matings"]
    pr = (rt["pt50_min_dbm_full_temp_60ma"] + sp["st_tx_power_at_if_min_db"]
          - sp["fiber_db_per_km"] * sp["spare_reach_m"] / 1e3 - tx["led_aging_loss_db"]
          - n * sp["mating_loss_db"])
    margin = pr - rt["prl_dbm"][0]
    assert margin >= 0, (f"the spare ST link delivers {pr:.2f} dBm over {sp['spare_reach_m']:g} m and {n} inline "
                         f"mating(s), under the receiver's {rt['prl_dbm'][0]} dBm")
    assert sp["st_tx_i_min_ma"] == pytest.approx(i_min, abs=0.05), f"[fiber_spares] st_tx_i_min_ma: the netlist gives {i_min:.2f}"
    assert sp["st_tx_link_margin_db"] == pytest.approx(margin, abs=0.01), f"[fiber_spares] st_tx_link_margin_db: {margin:.2f}"
    return {"i_min": i_min, "i_max": i_max, "margin": margin}


def test_spare_st_tx_drive(nets, values, params):
    got = _check_spare_st_tx_drive(nets, values, params)
    assert got["i_min"] >= 43.0 and got["margin"] >= 0


def test_spare_st_tx_drive_fires_on_two_matings(nets, values, params):
    """[juicer_fiber]'s 2 inline matings at 0.75 dB each: -24.62 dBm, under the receiver's -24.0."""
    p = dict(params) | {"fiber_spares": dict(params["fiber_spares"]) | {"spare_max_inline_matings": 2}}
    with pytest.raises(AssertionError, match=r"delivers -24\.62 dBm over 100 m and 2 inline mating\(s\), under the receiver's -24\.0 dBm"):
        _check_spare_st_tx_drive(nets, values, p)


def test_spare_st_tx_drive_fires_on_a_weak_drive(nets, values, params):
    """75 ohm: about 35 mA at the corner, under the 43 mA design point."""
    with pytest.raises(AssertionError, match=r"R346 \(75\) gives the spare ST transmitter 3\d\.\d mA"):
        _check_spare_st_tx_drive(nets, dict(values) | {"R346": "75"}, params)


def test_fiber_spares(nets, values, params, dnp_refs):
    got = _check_fiber_spares(nets, values, params, dnp_refs)
    assert len(got["refs"]) >= 4


def test_fiber_spares_fire_on_a_fitted_part(nets, values, params, dnp_refs):
    """The spare ST receiver's pull-up fitted: a live part in a spare network."""
    pm = _pinmap(nets)
    (pu,) = _bridge(nets, pm, "SPARE_ST_RX", "+3V3_FIB")
    with pytest.raises(AssertionError, match=rf"SPARE_ST_RX: \['{pu}'\] fitted"):
        _check_fiber_spares(nets, values, params, dnp_refs - {pu})


def test_fiber_spares_fire_on_a_shared_line(nets, values, params, dnp_refs):
    """A spare line also wired to the gate's one-shot (U90 pin 2)."""
    bad = dict(nets)
    bad["SPARE_VL_RX"] = list(nets["SPARE_VL_RX"]) + [("U90", "2", "B")]
    with pytest.raises(AssertionError, match=r"SPARE_VL_RX: \['U90'\] read or drive the spare line"):
        _check_fiber_spares(bad, values, params, dnp_refs)


def test_fiber_spares_fire_on_a_pulled_up_pad(nets, values, params, dnp_refs):
    """A pad whose reset state were pull-up: the check rests on PDE = 1, PUE = 0."""
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["rp2350"]["pad_reset"] = dict(bad["rp2350"]["pad_reset"]) | {"PUE": 1, "PDE": 0}
    with pytest.raises(AssertionError, match=r"an unfitted spare line rests on IE 0, PDE 1, PUE 0"):
        _check_fiber_spares(nets, values, bad, dnp_refs)


def test_sheet_dnp_refs_reads_the_flag():
    text = BOOTH_SHEET.read_text()
    got = _sheet_dnp_refs(text)
    assert "U95" in got and "U78" not in got


# ---------------------------------------------------------------------------
# Task 5d (ruling 178): the lever and the button, and the barcode into U78
# ---------------------------------------------------------------------------
LEVER_BUTTON = ("A_LEVER", "A_BUTTON")
AHCT541 = "SN74AHCT541PW"


def _buffered_pin(nets, values, src: str, conn: str, pin: str, suffix: str) -> str:
    """`conn` pin `pin` is `<src><suffix>`, which holds only that pin and one 100 ohm from
    `<src><suffix>_BUF`, an op-amp follower of `src`. Returns the follower's ref."""
    pm = _pinmap(nets)
    net = f"{src}{suffix}"
    got = pm.get(conn, {}).get(pin)
    assert got == net, f"{conn} pin {pin} is on {got}, not {net}"
    members = {(r, p) for r, p, _f in nets[net]}
    others = members - {(conn, pin)}
    assert len(others) == 1 and next(iter(others))[0].startswith("R"), (
        f"{net}: {sorted(members)}, expected {conn} pin {pin} and one series resistor")
    ((r, _rp),) = others
    assert _ohms(values[r]) == 100.0, f"{r} ({values[r]}) in series with {net}, not 100 ohm"
    buf = _other(pm, r, net)
    assert buf == f"{net}_BUF", f"{r} reaches {buf}, not {net}_BUF"
    fol = [(x, p) for x, p, _f in nets[buf] if values.get(x) in OPAMPS]
    outs = [(x, p) for x, p in fol if p in {o for o, _m in PLUS_TO_OUT.values()}]
    assert len(outs) == 1, f"{buf}: {fol}, expected one op-amp output"
    (u, out), = outs
    (plus,) = [pl for pl, (o, _m) in PLUS_TO_OUT.items() if o == out]
    assert pm[u][PLUS_TO_OUT[plus][1]] == buf and pm[u][plus] == src, (
        f"{u} unit at pin {out}: not a follower of {src} (+ on {pm[u][plus]}, - on {pm[u][PLUS_TO_OUT[plus][1]]})")
    return u


def _check_lever_button_paths(nets, values, params) -> dict:
    """Revision 1 items 1, 3 and 4: each of the lever and the button is a hub DAC channel through
    the sentinel gate and a Sallen-Key (`_check_dac_drives_each_input`, `_trace_to_ni`) to its own
    follower and 100 ohm at the recording NI's Connector 1 (J45 AI16 pin 68, AI17 pin 33; PXIe-6353
    specification p.4) and at the task PC's Connector 0 (J2 AI6 pin 25, AI9 pin 66; 370784K Figure
    A-5, PDF p.214). J45 is read NRSE: AI SENSE 2 (pin 62) on AGND, as G-16 ties J36's and J2's pin
    62, and every AI GND pin of J45 unconnected (G-16); its D GND pins stay on NI_GND. AI18 and AI19
    are the pulse's and the breath's (`_check_pulse_breath`); the other AI pins stay unconnected."""
    pm = _pinmap(nets)
    _check_dac_drives_each_input(nets, values, params)
    out = {}
    for src in LEVER_BUTTON:
        path = _trace_to_ni(nets, values, src)
        m = _stage_model(nets, values, params, path)
        assert m["g"] == pytest.approx(1.0, abs=1e-9), f"{src}: DC gain {m['g']} to J45"
        assert not any(e[0] == "INA" for e in path), f"{src}: an INA105 on the path"
        out[src] = {"ni": _buffered_pin(nets, values, src, "J45", NI_PIN[src], "_NI"),
                    "tpc": _buffered_pin(nets, values, src, "J2", TPC_PIN[src], "_TPC")}
        tp = _trace_to_ni(nets, values, src, end_ref="J2")
        assert _stage_model(nets, values, params, tp)["g"] == pytest.approx(1.0, abs=1e-9)
    assert pm["J45"][J45_AI_SENSE_2] == "AGND", f"J45 AI SENSE 2 (pin 62) on {pm['J45'][J45_AI_SENSE_2]}, not AGND: NRSE needs it"
    grounds = {p: pm["J45"].get(p, "") for p in J45_AI_GND}
    tied = {p: n for p, n in grounds.items() if not n.startswith("unconnected-")}
    assert not tied, f"J45 AI GND pins {tied} are connected: G-16 leaves every AI GND pin open"
    dgnd = {pm["J45"][p] for p in ("4", "7", "9", "12", "13", "15", "18", "35", "36", "44", "50", "53")}
    assert dgnd == {"NI_GND"}, f"J45's D GND pins are on {sorted(dgnd)}"
    ai_pins = {"68", "33", "65", "30", "28", "60", "25", "57", "34", "66", "31", "63", "61", "26", "58", "23"}
    stray = {p: pm["J45"][p] for p in ai_pins - set(NI_PIN.values())
             if not pm["J45"][p].startswith("unconnected-")}
    assert not stray, f"J45 AI pins {stray} carry a net: only AI16 to AI19 are used"
    assert not any(r == "J45" and p != J45_AI_SENSE_2 for r, p, _f in nets["AGND"]), "J45 has another AGND pin"
    return out


def test_lever_button_paths(nets, values, params):
    got = _check_lever_button_paths(nets, values, params)
    assert set(got) == set(LEVER_BUTTON)


def test_lever_button_paths_fire_on_ai_sense_2_on_ni_gnd(nets, values, params):
    bad = _rewire_pin(nets, "J45", "62", "NI_GND", "AGND")
    with pytest.raises(AssertionError, match=r"AI SENSE 2 \(pin 62\) on NI_GND"):
        _check_lever_button_paths(bad, values, params)


def test_lever_button_paths_fire_on_an_ai_gnd_pin_tied(nets, values, params):
    old = _pinmap(nets)["J45"]["67"]
    bad = _rewire_pin(nets, "J45", "67", "AGND", old)
    with pytest.raises(AssertionError, match=r"AI GND pins \{'67': 'AGND'\} are connected"):
        _check_lever_button_paths(bad, values, params)


def test_lever_button_paths_fire_on_the_differential_partner(nets, values, params):
    """The lever on AI24 (pin 34), AI16's differential partner, instead of AI16 (pin 68)."""
    old = _pinmap(nets)["J45"]["34"]
    bad = _rewire_pin(nets, "J45", "68", old, "A_LEVER_NI")
    bad = _rewire_pin(bad, "J45", "34", "A_LEVER_NI", old)
    with pytest.raises(AssertionError, match=r"J45 pin 68 is on unconnected"):
        _check_lever_button_paths(bad, values, params)


# ---------------------------------------------------------------------------
# Task 5k (ruling 200): the pulse and the breath, each to the recording NI and to the camera computer
# ---------------------------------------------------------------------------
PULSE_BREATH = {"A_PULSE": "1", "A_BREATH": "3"}       # J62: 1 pulse, 3 breath, 2 and 4 AGND


def _check_pulse_breath(nets, values, params) -> dict:
    """Each signal has one amplifier (U118, the filter's follower) and two ways out: 100 ohm to J45
    (AI18 pin 65, AI19 pin 30), and 1k, a C0G capacitor to AGND and 330 ohm to its pin of J62. The
    capacitor keeps what a cable picks up, and a fault on it, from the amplifier and so from the recorded
    copy; without it the review found 5 mV at 1 MHz to give two steps. [pulse_breath] holds the camera
    path's corner, its loss and delay at the passband edge, and a shorted cable's current and heat."""
    pm, pb = _pinmap(nets), params["pulse_breath"]
    _check_dac_drives_each_input(nets, values, params)
    out = {}
    for src, pin in PULSE_BREATH.items():
        ni, cam, mid = f"{src}_NI", f"{src}_CAM", f"{src}_CAMF"
        assert pm["J45"][NI_PIN[src]] == ni, f"J45 pin {NI_PIN[src]} is on {pm['J45'][NI_PIN[src]]}, not {ni}"
        assert pm["J62"][pin] == cam, f"J62 pin {pin} is on {pm['J62'][pin]}, not {cam}"
        rs = {k: _bridge(nets, pm, a, b) for k, a, b in (("ni", src, ni), ("in", src, mid), ("out", mid, cam))}
        assert all(len(v) == 1 for v in rs.values()), f"{src}: resistors {rs}"
        r = {k: _ohms(values[v[0]]) for k, v in rs.items()}
        assert r["ni"] == 100.0, f"{src}: {r['ni']:g} ohm to the recording NI"
        cs = _bridge(nets, pm, mid, "AGND", "C")
        assert len(cs) == 1, f"{mid}: no one capacitor to AGND: a fault on the camera cable reaches the recorded copy"
        assert "C0G" in values[cs[0]], f"{cs[0]} is {values[cs[0]]}, not C0G"
        assert len(nets[mid]) == 3 and len(nets[ni]) == len(nets[cam]) == 2, f"{src}: another part on {mid}, {ni} or {cam}"
        amp = [(u, p) for u, p, _f in nets[src] if values.get(u) in OPAMPS]
        assert len({u for u, _p in amp}) == 1 and len(amp) == 2, f"{src}: {amp}, not one follower"
        tau, i = r["in"] * _farads(values[cs[0]]), 5.0 / (r["in"] + r["out"])
        w = 2 * math.pi * params["hub_reconstruction"]["passband_hz"][src]
        out[src] = {"corner_hz": 1 / (2 * math.pi * tau), "loss_db": 10 * math.log10(1 + (w * tau) ** 2),
                    "delay_us": math.atan(w * tau) / w * 1e6, "short_ma": i * 1e3,
                    "short_mw": [i * i * r["in"] * 1e3, i * i * r["out"] * 1e3]}
        for k, v in out[src].items():
            assert pb[f"cam_{k}"] == pytest.approx(v, rel=0.01), f"[pulse_breath] cam_{k}: {src}'s netlist gives {v}"
    assert pm["J62"]["2"] == pm["J62"]["4"] == "AGND", "the camera BNCs' shells are not on AGND"
    return out


def test_pulse_breath(nets, values, params):
    got = _check_pulse_breath(nets, values, params)
    assert got["A_PULSE"]["loss_db"] < 0.01 and max(got["A_PULSE"]["short_mw"]) < 100


def test_pulse_breath_fires_without_the_camera_capacitor(nets, values, params):
    (c,) = _bridge(nets, _pinmap(nets), "A_PULSE_CAMF", "AGND", "C")
    bad = {n: [x for x in v if x[0] != c] for n, v in nets.items()}
    with pytest.raises(AssertionError, match=r"A_PULSE_CAMF: no one capacitor to AGND"):
        _check_pulse_breath(bad, values, params)


def test_pulse_breath_fires_on_an_x7r_capacitor(nets, values, params):
    (c,) = _bridge(nets, _pinmap(nets), "A_BREATH_CAMF", "AGND", "C")
    with pytest.raises(AssertionError, match=r"not C0G"):
        _check_pulse_breath(nets, dict(values) | {c: "33nF"}, params)


def test_pulse_breath_fires_on_swapped_card_pins(nets, values, params):
    bad = _rewire_pin(nets, "J45", "65", "A_BREATH_NI", "A_PULSE_NI")
    bad = _rewire_pin(bad, "J45", "30", "A_PULSE_NI", "A_BREATH_NI")
    with pytest.raises(AssertionError, match=r"J45 pin 65 is on A_BREATH_NI"):
        _check_pulse_breath(bad, values, params)


def _check_pulse_breath_delay(params) -> dict:
    """The fixed delay, link frame to output: [pulse_breath] delay_terms_us, with the terms other tables hold
    read from them; and with the hub's add-on board before it, whose figure holds its own conversion and ends at the hub's tick,
    and the 0 to 20 us from there to the frame's first bit, so each total is a range. The update slot's 0 to 10 us must be made constant by the firmware."""
    pb, jl, hr = params["pulse_breath"], params["joystick_latency"], params["hub_reconstruction"]
    t = pb["delay_terms_us"]
    assert set(t) == {"frame", "decode", "line", "hold", "filter"}, "the hub's own delay is addon_delay_ms, not a term here"
    same = {"frame": jl["frame_wire_us"],
            "decode": jl["board_decode_us"], "hold": 0.5e6 / hr["dac_update_hz"]}
    for k, v in same.items():
        assert t[k] == pytest.approx(v, abs=0.05), f"[pulse_breath] delay_terms_us.{k} is {t[k]}, not {v}"
    assert t["line"] == pytest.approx(1e6 / pb["hub_value_hz"]), "a line between two values is one value late"
    card = sum(t.values())
    assert pb["delay_card_us"] == pytest.approx(card, abs=0.05), f"[pulse_breath] delay_card_us: the terms give {card:.1f}"
    assert pb["delay_camera_us"] == pytest.approx(card + pb["cam_delay_us"], abs=0.05)
    for who, hub in pb["addon_delay_ms"].items():
        for key, us in (("total_card_ms", card), ("total_camera_ms", card + pb["cam_delay_us"])):
            want = [hub + (us + first) / 1000 for first in pb["hub_tick_to_first_bit_us"]]
            assert pb[key][who] == pytest.approx(want, abs=0.006), f"[pulse_breath] {key}.{who}: the sums are {want[0]:.3f} and {want[1]:.3f}"
    return {"card": card}


def test_pulse_breath_delay(params):
    _check_pulse_breath_delay(params)


def test_pulse_breath_delay_fires_on_a_stale_decode_term(params):
    pb = dict(params["pulse_breath"])
    pb["delay_terms_us"] = dict(pb["delay_terms_us"]) | {"decode": 5.0}
    with pytest.raises(AssertionError, match=r"delay_terms_us\.decode is 5\.0"):
        _check_pulse_breath_delay(dict(params) | {"pulse_breath": pb})
    # the hub's conversion counted twice, as the first sum did
    pb["delay_terms_us"] = params["pulse_breath"]["delay_terms_us"] | {"hub_convert": 10.1}
    with pytest.raises(AssertionError, match="the hub's own delay"):
        _check_pulse_breath_delay(dict(params) | {"pulse_breath": pb})
    # the time from the tick to the first bit left out, as until 2026-12-25
    pb = dict(params["pulse_breath"]) | {"hub_tick_to_first_bit_us": [0.0, 0.0]}
    with pytest.raises(AssertionError, match=r"total_card_ms\.pulse: the sums are 1\.229 and 1\.229"):
        _check_pulse_breath_delay(dict(params) | {"pulse_breath": pb})


def _check_decode_allowance(values, params) -> float:
    """What the converters' writes take of board_decode_us: every hub channel once, 24 bits each, one
    after another on the one SPI bus ([hub_dac] f_sclk_max_mhz and the SYNC gaps, p.13)."""
    h, jl = params["hub_dac"], params["joystick_latency"]
    n = 4 * len(_refs(values, DAC_VALUE))
    us = n * (24 / h["f_sclk_max_mhz"] + h["sync_gap_ns"] / 1e3)
    assert jl["dac_writes_us"] == pytest.approx(us, abs=0.05), f"[joystick_latency] dac_writes_us: {n} writes take {us:.2f}"
    assert jl["board_decode_us"] >= us + jl["decode_firmware_us"] - 0.05, (
        f"[joystick_latency] board_decode_us {jl['board_decode_us']}: {n} writes take {us:.1f} us of it")
    return us


def test_decode_allowance(values, params):
    assert _check_decode_allowance(values, params) == pytest.approx(6.3, abs=0.01)


def test_decode_allowance_fires_on_the_old_five_us(values, params):
    jl = dict(params["joystick_latency"]) | {"board_decode_us": 5.0}
    with pytest.raises(AssertionError, match=r"12 writes take 6\.3 us of it"):
        _check_decode_allowance(values, dict(params) | {"joystick_latency": jl})


def test_card_rate_fallbacks(nets, values, params):
    """Ruling 200 (e): the image figures at each step under 50 kS/s the card's 100 MHz clock allows, and which
    of them stay over the 40 dB target."""
    for ticks, mic, pd in params["pulse_breath"]["rate_steps"]:
        p = dict(params) | {"hub_reconstruction": dict(params["hub_reconstruction"]) | {"ni_rate_hz": 100e6 / ticks}}
        got = [_image_attenuation_db(nets, values, p, x)[0] for x in ("A_MIC", "A_PD1")]
        assert got == pytest.approx([mic, pd], abs=0.06), f"{ticks} ticks: {got[0]:.2f}, {got[1]:.2f}"
        assert (min(got) >= 40) == (ticks <= 2020), f"{ticks} ticks: {min(got):.1f} dB"


def _reader_accuracy_v(params, reader: str) -> float:
    """One reading's worst error at +-5 V: the recording NI (PXIe-6353, [ni_x_ai]) or the task
    PC (PCIe-6353, [lever_button] tpc_accuracy_single_reading_uv_5v, recomputed here from the
    PCIe-6353 specification's Table 1, p.6, the same equation as `_ni_single_reading_uv`)."""
    if reader == "J45":
        return _ni_single_reading_uv(params["ni_x_ai"]) * 1e-6
    lb = params["lever_button"]
    fs = 5.0e6
    gain = lb["tpc_residual_gain_error_ppm_5v"] + lb["tpc_gain_tempco_ppm_per_c"] * 1 + lb["tpc_reference_tempco_ppm_per_c"] * 10
    offset = lb["tpc_residual_offset_error_ppm_5v"] + lb["tpc_offset_tempco_ppm_per_c_5v"] * 1 + lb["tpc_inl_error_ppm"]
    averaged = fs * (gain + offset) * 1e-6 + 3 * lb["tpc_random_noise_uvrms_5v"] / 100
    assert abs(averaged - lb["tpc_accuracy_fs_uv_5v"]) < 10, f"{averaged:.0f} uV against Table 1's {lb['tpc_accuracy_fs_uv_5v']:g}"
    single = fs * (gain + offset) * 1e-6 + 3 * lb["tpc_random_noise_uvrms_5v"]
    assert single == pytest.approx(lb["tpc_accuracy_single_reading_uv_5v"], abs=0.5)
    return single * 1e-6


def _reading_window(nets, values, params, src: str, reader: str, level_v: float) -> tuple[float, float]:
    """The lowest and highest reading `reader` (J45 or J2) can return for a DAC level `level_v` on
    `src`: the DAC's error, the path's gain and offset at their worst (`_stage_model`), and the
    reader's one-reading accuracy."""
    h = params["hub_dac"]
    m = _stage_model(nets, values, params, _trace_to_ni(nets, values, src, end_ref=reader))
    err = _reader_accuracy_v(params, reader)
    vals = [g * (level_v + s * h["dac_error_v"]) for g in (m["g_min"], m["g_max"]) for s in (-1, 1)]
    return min(vals) - m["offset"] - err, max(vals) + m["offset"] + err


def _sentinel_reading(nets, values, params, src: str, reader: str) -> float:
    """The least negative reading of the -5.0 V sentinel at `reader`, from either source (the gate's
    reference, or the DAC writing code 0 through the closed gate), as `_worst_readings` does for J36."""
    h, tm = params["hub_dac"], params["tmux6234"]
    m = _stage_model(nets, values, params, _trace_to_ni(nets, values, src, end_ref=reader))
    s = abs(h["sentinel_v"])
    leak = tm["r_on_max_ohms"] * tm["i_on_leak_max_na"] * 1e-9
    drop_dac = (h["z_out_negative_fs_ohms"] + tm["r_on_max_ohms"]) * s / m["load"] + leak
    drop_ref = tm["r_on_max_ohms"] * s / m["load"] + leak
    err = _reader_accuracy_v(params, reader)
    return max(m["g_min"] * (h["sentinel_v"] + h["dac_error_v"] + drop_dac),
               m["g_min"] * (h["sentinel_v"] + _reference_error_v(params) + drop_ref)) + m["offset"] + err


def _check_button_levels(nets, values, params, *, levels=None) -> dict:
    """Revision 1 item 2: the button is three levels on its own DAC channel. Not measured is the
    hub channels' sentinel, -5.0 V, which the hardware forces whatever U78 does: the channel sits on
    the sentinel gate (`_check_dac_drives_each_input`), whose selects are LINK_VALID alone
    (`_check_gate_defaults_to_reference`), which falls with U78's heartbeat or the hub's link
    (`_check_link_valid_needs_both`); the firmware writes it for hub bit 9. Released and pressed are
    two positive levels. At both readers (J45 and J2), with the DAC's, the path's and the reader's
    errors at their worst, each level's window lies inside its band by `guard_v`; the sentinel reads
    under `not_measured_max_v`; an unpowered board (every output at 0 V within a diode drop,
    `board_off_max_v`) reads as not measured, never released; and pressed stays inside the DAC's and
    the readers' +-5 V. The transit a pressed -> not-measured edge makes through the released band
    (the linear interpolator's mid-point and the Sallen-Key's step, slow corner) is shorter than one
    sample at the recording NI's 50 kS/s (20 us), so the engine's two-sample rule never accepts it.
    `levels` replaces [lever_button]'s levels (controls)."""
    lb, h, ni = params["lever_button"], params["hub_dac"], params["ni_x_ai"]
    lv = dict(lb["button_levels_v"]) | (levels or {})
    t_nm, t_pr, guard = lb["threshold_not_measured_v"], lb["threshold_pressed_v"], lb["guard_v"]
    assert lv["not_measured"] == h["sentinel_v"], "the button's not-measured level is not the hub sentinel"
    assert lb["not_measured_max_v"] == h["threshold_v"], "not_measured_max_v is not the hub channels' -4.90 V"
    drv = _check_dac_drives_each_input(nets, values, params)
    assert "A_BUTTON" in drv and "A_LEVER" in drv, "the lever or the button is not a gated DAC channel"
    _check_gate_defaults_to_reference(nets, values, params)
    lo_r, hi_r = h["range_v"]
    assert lo_r <= min(lv.values()) and max(lv.values()) <= hi_r, f"a level outside the DAC's {h['range_v']} V"
    out = {}
    for reader in ("J45", "J2"):
        sent = _sentinel_reading(nets, values, params, "A_BUTTON", reader)
        assert sent <= lb["not_measured_max_v"], f"{reader}: the sentinel reads {sent:.4f} V, above {lb['not_measured_max_v']} V"
        assert sent <= t_nm - guard
        rel = _reading_window(nets, values, params, "A_BUTTON", reader, lv["released"])
        pre = _reading_window(nets, values, params, "A_BUTTON", reader, lv["pressed"])
        off = lb["board_off_max_v"] + _reader_accuracy_v(params, reader)
        assert off <= t_nm - guard, (
            f"{reader}: an unpowered board reads up to {off:.3f} V, not under the not-measured threshold "
            f"{t_nm} V by {guard} V: it could read as released")
        assert rel[0] >= t_nm + guard and rel[1] <= t_pr - guard, (
            f"{reader}: released reads {rel[0]:.3f} to {rel[1]:.3f} V, not inside {t_nm} .. {t_pr} V by {guard} V")
        assert pre[0] >= t_pr + guard, f"{reader}: pressed reads down to {pre[0]:.3f} V, not over {t_pr} V by {guard} V"
        assert pre[1] < ni["range_used_v"], f"{reader}: pressed reads up to {pre[1]:.3f} V, past the +-{ni['range_used_v']} V range"
        out[reader] = {"sentinel": sent, "released": rel, "pressed": pre, "off": off}
    # The transit through the released band on a pressed -> not-measured edge, slow corner.
    hr = params["hub_reconstruction"]
    path = _trace_to_ni(nets, values, "A_BUTTON")
    dt = 0.1e-6
    y = _step_response(_filter_stages(nets, values, params, path, corner=1), dt, 200e-6)
    period = round(1e6 / hr["dac_update_hz"] / 0.1)
    a, b = lv["pressed"], lv["not_measured"]
    mid = (a + b) / 2                         # the linear interpolator's one mid-point
    v = [a + (mid - a) * y[k] + (b - mid) * (y[k - period] if k >= period else 0.0) for k in range(len(y))]
    inside = [k for k, x in enumerate(v) if t_nm < x < t_pr]
    transit_us = (inside[-1] - inside[0] + 1) * dt * 1e6 if inside else 0.0
    sample_us = 1e6 / hr["ni_rate_hz"]
    assert transit_us < sample_us, (
        f"a pressed -> not-measured edge spends {transit_us:.1f} us in the released band, not under one "
        f"{sample_us:.2f} us sample: two samples could read released")
    out["transit_us"] = transit_us
    return out


def test_button_levels(nets, values, params):
    got = _check_button_levels(nets, values, params)
    lb = params["lever_button"]
    for reader, key in (("J45", "ni"), ("J2", "tpc")):
        r = got[reader]
        assert [round(r["released"][0], 3), round(r["released"][1], 3), round(r["pressed"][0], 3),
                round(r["pressed"][1], 3), round(r["sentinel"], 3)] == lb[f"{key}_windows_v"], f"[lever_button] {key}_windows_v"
    assert got["transit_us"] == pytest.approx(lb["transit_us"], abs=0.15)


def test_button_levels_fire_on_released_at_the_board_off_level(nets, values, params):
    """Released at 0.5 V: an unpowered board (0 V within a diode drop) would read as released."""
    with pytest.raises(AssertionError, match=r"released reads .* not inside"):
        _check_button_levels(nets, values, params, levels={"released": 0.5})


def test_button_levels_fire_on_pressed_too_close(nets, values, params):
    with pytest.raises(AssertionError, match=r"pressed reads down to 3\.\d+ V"):
        _check_button_levels(nets, values, params, levels={"pressed": 3.4})


def test_button_levels_fire_on_pressed_past_the_range(nets, values, params):
    with pytest.raises(AssertionError, match=r"a level outside the DAC's"):
        _check_button_levels(nets, values, params, levels={"pressed": 5.5})


def test_button_levels_fire_when_the_button_skips_the_gate(nets, values, params):
    """The button's gate select on DAC_CS2, a U78 pin: U78 in reset could hold it released."""
    pm = _pinmap(nets)
    (sw, sel), = [(r, ch[3]) for r in _refs(values, TMUX_VALUE) for ch in TMUX_CHANNELS if pm[r][ch[2]] == "A_BUTTON_DAC"]
    bad = _rewire_pin(nets, sw, sel, "DAC_CS2", LINK_VALID)
    with pytest.raises(AssertionError, match=rf"{sw} SEL pin {sel} on DAC_CS2"):
        _check_button_levels(bad, values, params)


def test_button_levels_fire_on_a_slow_filter(nets, values, params):
    """The button's Sallen-Key at 100k (f0 about 1 kHz): the edge lingers in the released band."""
    path = _trace_to_ni(nets, values, "A_BUTTON")
    sk = {e[1]: "100k" for e in path[: next(i for i, e in enumerate(path) if e[0] == "OP")] if e[0] == "R"}
    with pytest.raises(AssertionError, match=r"spends \d+\.\d us in the released band"):
        _check_button_levels(nets, dict(values) | sk, params)


def _check_frame_length(params) -> float:
    """Revision 1 item 1: the hub frame is 9 + 2 x n_ch bytes (wl-xhub design §8.3); link v1.4 (planned;
    ruling 200) sends 16 channels, the lever still at channel 8; at 25 MBd and 10 bits a byte, [joystick_latency] frame_wire_us."""
    jl = params["joystick_latency"]
    assert jl["n_ch"] == 16 and jl["frame_bytes"] == 9 + 2 * jl["n_ch"], f"[joystick_latency] frame {jl['frame_bytes']} B, n_ch {jl['n_ch']}"
    wire = jl["frame_bytes"] * 10 / jl["baud_mbd"]
    assert jl["frame_wire_us"] == pytest.approx(wire, abs=0.005), f"[joystick_latency] frame_wire_us: {jl['frame_bytes']} bytes give {wire:.2f}"
    return wire


def test_frame_length(params):
    assert _check_frame_length(params) == pytest.approx(16.4)


def test_frame_length_fires_on_v1_2s_frame(params):
    jl = dict(params["joystick_latency"]) | {"frame_wire_us": 10.8}
    with pytest.raises(AssertionError, match=r"41 bytes give 16\.40"):
        _check_frame_length(dict(params) | {"joystick_latency": jl})


def _check_barcode_tap(nets, values, params) -> dict:
    """Revision 1 item 5 (original requirement 4): the barcode reaches U78 GPIO24 through a spare
    channel of the existing barcode bank (U74, an SN74AHCT541 on +5V, A5 on BARCODE_RAW), a 47 ohm
    source termination and a spare channel of U108 (the SN74LVC541A on +3V3_FIB that Task 5b put
    in front of U78). U108's output never exceeds U78's IOVDD and is off while U78's rail is
    (`_check_mcu_status_inputs`); its input takes 5.5 V at any VCC with Ioff 10 uA, so the 5 V
    channel cannot back-power +3V3_FIB. The tap adds one '541 input to BARCODE_RAW and nothing to
    any existing barcode output."""
    m, lvc, ah = params["mcu_status_inputs"], params["sn74lvc541a"], params["sn74ahct541"]
    pm = _pinmap(nets)
    lo, hi = params["st_rx_pullups"]["rail_v"]["+5V"]
    assert hi <= lvc["v_i_max_v"], f"BARCODE: +5V at {hi} V is over the buffer's {lvc['v_i_max_v']} V input limit"
    tap = _check_mcu_status_inputs(nets, values, params)["BARCODE"]
    assert tap["series"], "BARCODE: no source termination between the '541 and U108"
    src = m["sources"]["BARCODE"]
    drv = [(r, p) for r, p, _f in nets[src] if values.get(r) == AHCT541 and 11 <= int(p) <= 18]
    assert len(drv) == 1 and {r for r, _p, _f in nets[src]} == {drv[0][0], tap["series"]}, (
        f"{src}: {sorted((r, p) for r, p, _f in nets[src])}, not one {AHCT541} output and the series resistor")
    (u, y), = drv
    a_pin = str(20 - int(y))
    assert pm[u][a_pin] == "BARCODE_RAW", f"{u} pin {a_pin} (the input of {src}) is on {pm[u][a_pin]}, not BARCODE_RAW"
    assert pm[u]["20"] == "+5V" and pm[u]["1"] == pm[u]["19"] == pm[u]["10"] == "DGND", f"{u}: not a +5V '541 with OE on DGND"
    r = _ohms(values[tap["series"]])
    assert r == m["barcode_series_ohms"], f"{tap['series']} is {values[tap['series']]}"
    guard = params["st_rx_pullups"]["guard_v"]
    v_oh = lo - (ah["vcc_min_v"] - m["ahct_voh_50ua_v"]) - r * 1.01 * lvc["ii_max_ua"] * 1e-6
    v_ol = m["ahct_vol_50ua_v"] + r * 1.01 * lvc["ii_max_ua"] * 1e-6
    assert v_oh >= lvc["v_ih_min_v"] + guard, f"BARCODE: high reaches U108 at {v_oh:.3f} V, under VIH"
    assert v_ol <= lvc["v_il_max_v"] - guard, f"BARCODE: low reaches U108 at {v_ol:.3f} V, over VIL"
    # The added load is one '541 input on BARCODE_RAW; every existing barcode output net is untouched.
    loads = sorted(x for x, p, _f in nets["BARCODE_RAW"] if values.get(x) == AHCT541)
    n_inputs = len(loads)
    assert n_inputs == m["barcode_raw_inputs"], f"BARCODE_RAW feeds {n_inputs} '541 inputs, [mcu_status_inputs] says {m['barcode_raw_inputs']}"
    assert [round(v_oh, 3), round(v_ol, 3)] == m["barcode_levels_v"], "[mcu_status_inputs] barcode_levels_v is stale"
    return {"v_oh": v_oh, "v_ol": v_ol, "buffer": u, "channel": a_pin, "inputs": n_inputs}


def test_barcode_tap(nets, values, params):
    got = _check_barcode_tap(nets, values, params)
    assert got["buffer"] == "U74" and got["channel"] == "7"


def test_barcode_tap_fires_on_barcode_raw_straight_into_u78(nets, values, params):
    """BARCODE_RAW wired to GPIO24 directly: the Pi's 3.3 V line on a pin whose IOVDD may be off."""
    old = _pinmap(nets)["U78"]["36"]
    bad = _rewire_pin(nets, "U78", "36", "BARCODE_RAW", old)
    with pytest.raises(AssertionError, match=r"GPIO24 \(BARCODE_RAW\) is driven by .*not by one SN74LVC541APW"):
        _check_barcode_tap(bad, values, params)


def test_barcode_tap_fires_on_a_hot_rail(nets, values, params):
    bad = {k: dict(v) if isinstance(v, dict) else v for k, v in params.items()}
    bad["st_rx_pullups"]["rail_v"] = dict(bad["st_rx_pullups"]["rail_v"]) | {"+5V": [4.454, 5.6]}
    with pytest.raises(AssertionError, match=r"over the buffer's 5\.5 V input limit"):
        _check_barcode_tap(nets, values, bad)


def test_barcode_tap_fires_on_another_input(nets, values, params):
    """U74 A5 on DGND, as before Task 5d: the tap would carry nothing."""
    bad = _rewire_pin(nets, "U74", "7", "DGND", "BARCODE_RAW")
    with pytest.raises(AssertionError, match=r"U74 pin 7 .* is on DGND, not BARCODE_RAW"):
        _check_barcode_tap(bad, values, params)


def _check_mcu_gpio_budget(nets, values, params) -> dict:
    """Revision 1 item 5 (original requirement 5): U78's GPIOs after Task 5d. DAC_CS2 is GPIO25 and
    the barcode tap GPIO24, both FT pins ([rp2350] ft_gpio_max); GPIO26-29, the ADC pins, take
    the reward path's alarm lines since Task 5h (ruling 193): each a divider from +5V logic that stays under
    0.5 V, the pad's limit with U78 off (Table 1680: IOVDD + 0.5 V), with +5V at its top and every source high."""
    rp, m = params["rp2350"], params["mcu_status_inputs"]
    mcu = _one(values, MCU_VALUE)
    on = {}
    for n, nodes in nets.items():
        for r, _p, f in nodes:
            hit = re.fullmatch(r"GPIO(\d+)(/ADC\d)?", f) if r == mcu else None
            if hit:
                on[int(hit.group(1))] = n
    spare = sorted(g for g, n in on.items() if n.startswith("unconnected-"))
    assert on[25] == "DAC_CS2" and on[24] == "BARCODE_MCU", f"GPIO24 {on.get(24)}, GPIO25 {on.get(25)}"
    assert max(24, 25) <= rp["ft_gpio_max"]
    assert spare == m["spare_gpio"], f"spare GPIOs {spare}, [mcu_status_inputs] spare_gpio {m['spare_gpio']}"
    assert {str(g): on[g] for g in range(26, 30)} == m["alarm_gpio"], f"alarm lines {[on[g] for g in range(26, 30)]}"
    v_max, top = 0.0, params["external_supply_5v"]["plus5v_v"][1]
    for net in m["alarm_gpio"].values():
        rs = {r: _ohms(values[r]) for r, _p, _f in nets[net] if r != mcu}
        down = [v for r, v in rs.items() if _other(_pinmap(nets), r, net) == "DGND"]
        up = [v for r, v in rs.items() if _other(_pinmap(nets), r, net) != "DGND"]
        assert len(down) == 1 and up, f"{net}: {rs}"
        g = sum(1 / (v * 0.99) for v in up)
        v = top * g / (g + 1 / (down[0] * 1.01))
        assert v <= m["alarm_off_limit_v"], f"{net} reaches {v:.3f} V, over {m['alarm_off_limit_v']} V, U78's limit when it is off"
        assert down[0] <= 8200, f"{net}: {down[0]:g} ohm to ground does not hold erratum E9's leakage"
        v_max = max(v_max, v)
    assert m["alarm_v_max"] == pytest.approx(v_max, abs=1e-3), f"[mcu_status_inputs] alarm_v_max {m['alarm_v_max']}: the netlist gives {v_max:.4f}"
    return {"spare": spare}


def test_mcu_gpio_budget(nets, values, params):
    assert _check_mcu_gpio_budget(nets, values, params)["spare"] == []


def test_mcu_gpio_budget_fires_on_a_moved_alarm(nets, values, params):
    old = _pinmap(nets)["U78"]["40"]
    bad = _rewire_pin(nets, "U78", "40", "DAC_FAULT", old)
    with pytest.raises(AssertionError, match=r"alarm lines \['DAC_FAULT', 'MCU_LIT2'"):
        _check_mcu_gpio_budget(bad, values, params)


@pytest.mark.parametrize("ref, ohms, match", [
    ("R392", "47k", r"MCU_LIT reaches 2\.13\d V"), ("R393", "39k", r"MCU_LIT2 reaches 0\.65\d V"),
    ("R397", "5.6k", r"MCU_SEQ reaches 0\.52\d V"), ("R398", "47k", r"MCU_LOCK reaches 0\.6\d\d V")])
def test_mcu_gpio_budget_fires_on_a_high_alarm_line(nets, values, params, ref, ohms, match):
    with pytest.raises(AssertionError, match=match):
        _check_mcu_gpio_budget(nets, dict(values) | {ref: ohms}, params)


def test_reward_tx_dark_fires_without_the_second_lockout(nets, values, params):
    """Control (Task 5h): D56's anode off RWD_DLVR_TX2, so the second lockout cannot hold the light off."""
    bad = _rewire_pin(nets, "D56", "1", "DGND", RWD_TX_IN)
    with pytest.raises(AssertionError, match=r"the second lockout is gone"):
        _check_reward_tx_dark_when_off(bad, values, params)


def _recording_ni_ai_channels(nets) -> list[str]:
    """The recording NI's analog inputs the netlist uses: every J36 and J45 pad on an `A_*_NI` net
    (J36's 16; J45's AI16 to AI19). J45's other pads are digital lines
    (`EVT_*_NI`) and grounds."""
    pm = _pinmap(nets)
    return sorted(f"{ref}.{pad}" for ref in ("J36", "J45") for pad, net in pm[ref].items()
                  if net.startswith("A_") and net.endswith("_NI"))


def _check_ni_aggregate(nets, params, rate_hz: float | None = None) -> dict:
    """Task 5e (ruling 180): the PXIe-6353's multichannel limits against the rate the recording NI
    runs. N analog inputs at `rate_hz` each must fit the spec's aggregate (p.9, 1.00 MS/s; the
    1.25 MS/s is a single channel's), and the conversion interval 1 / (N x rate) must be at least
    the multichannel settling to +-4 LSB at +-5 V (p.10, 1 us). `rate_hz` replaces ni_rate_hz
    (controls)."""
    ni, hr = params["ni_x_ai"], params["hub_reconstruction"]
    rate = hr["ni_rate_hz"] if rate_hz is None else rate_hz
    chans = _recording_ni_ai_channels(nets)
    n = len(chans)
    agg, conv_us = n * rate, 1e6 / (n * rate)
    assert agg <= ni["aggregate_max_sps"], (
        f"{n} recording-NI analog inputs at {rate / 1e3:g} kS/s are {agg / 1e6:.3f} MS/s, over the "
        f"{ni['aggregate_max_sps'] / 1e6:.2f} MS/s aggregate")
    assert conv_us >= ni["settling_4lsb_us"], (
        f"{n} inputs at {rate / 1e3:g} kS/s leave {conv_us:.3f} us a conversion, under the "
        f"{ni['settling_4lsb_us']:g} us multichannel settling")
    return {"channels": n, "aggregate_sps": agg, "conversion_us": conv_us}


def test_recording_ni_rate_fits_the_aggregate(nets, params):
    got = _check_ni_aggregate(nets, params)
    assert got["channels"] == 20, "the recording NI reads 16 on J36 and AI16 to AI19 on J45"
    assert got["aggregate_sps"] == pytest.approx(1.0e6)      # exactly the limit: no margin (ruling 200)
    assert got["conversion_us"] == pytest.approx(1.0, abs=1e-9)


def test_recording_ni_rate_fires_on_a_twenty_first_input(nets, params):
    """Control (ruling 200): one input more at 50 kS/s is over the aggregate."""
    old = _pinmap(nets)["J45"]["28"]
    bad = _rewire_pin(dict(nets) | {"A_EXTRA_NI": []}, "J45", "28", "A_EXTRA_NI", old)
    with pytest.raises(AssertionError, match=r"21 recording-NI analog inputs at 50 kS/s are 1\.050 MS/s"):
        _check_ni_aggregate(bad, params)


def test_recording_ni_rate_fires_at_60_ks_per_s(nets, params):
    """The old rate: 20 x 60 kS/s = 1.20 MS/s, over the 1.00 MS/s aggregate (and 0.833 us a
    conversion, under the 1 us settling)."""
    with pytest.raises(AssertionError, match=r"20 recording-NI analog inputs at 60 kS/s are 1\.200 MS/s, over the 1\.00 MS/s aggregate"):
        _check_ni_aggregate(nets, params, rate_hz=60000.0)


def test_recording_ni_settling_fires_on_its_own(nets, params):
    """The settling limit alone: with the aggregate raised past 1.2 MS/s, 60 kS/s still leaves
    0.833 us a conversion."""
    ni = dict(params["ni_x_ai"]) | {"aggregate_max_sps": 1.3e6}
    with pytest.raises(AssertionError, match=r"0\.833 us a conversion, under the 1 us multichannel settling"):
        _check_ni_aggregate(dict(nets), dict(params) | {"ni_x_ai": ni}, rate_hz=60000.0)
