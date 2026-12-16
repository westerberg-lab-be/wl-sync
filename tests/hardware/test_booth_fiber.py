"""The booth-fiber sheet (rev B three-sided, Task 4): the ST parts, the microcontroller, the 8
hub DAC channels, the audio ADC and the hub and speaker links.

Everything here reads the committed netlist contract (hardware/breakout/netlist-contract.json)
and hardware/datasheet-params.toml, so it runs in CI without KiCad; the one test that builds a
schematic fragment skips when KiCad's symbol library is absent. Every check is a function with
its own negative control. Rulings: 159 (a) to (q) in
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

CONTRACT = REPO / "hardware" / "breakout" / "netlist-contract.json"
PARAMS = REPO / "hardware" / "datasheet-params.toml"
RULINGS = REPO / "docs" / "superpowers" / "plans" / "2026-11-22-breakout-routing-rulings.md"

DAC_SRCS = ["A_MIC", "A_MIC2", "A_ACC", "A_JOY_X", "A_JOY_Y", "A_PD1", "A_PD2", "A_AMB"]
INTAN_SRCS = ("A_PD1", "A_PD2")         # the channels that also reach the Intan (J43)
DAC_VALUE, ADC_VALUE, MCU_VALUE = "DAC81404RHBT", "PCM1808PW", "RP2354A"
OPAMPS = {"OPA4192IDR", "OPA4197IDR"}
# quad op-amp: + input -> (output, - input)
PLUS_TO_OUT = {"3": ("1", "2"), "5": ("7", "6"), "10": ("8", "9"), "12": ("14", "13")}
DAC_OUT_SENSE = {"1": "3", "8": "6", "17": "19", "24": "22"}   # OUTx -> SENSEPx
GROUNDS = {"AGND", "DGND"}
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
def _check_dac_drives_each_input(nets, values) -> dict[str, tuple[str, str]]:
    dacs = _refs(values, DAC_VALUE)
    assert len(dacs) == 2, f"expected two {DAC_VALUE}, found {dacs}"
    seen: dict[tuple[str, str], str] = {}
    driven = {}
    for src in DAC_SRCS:
        net = f"{src}_DAC"
        assert net in nets, f"no net {net}"
        on_dac = [(r, p) for r, p, _f in nets[net] if r in dacs]
        outs = [(r, p) for r, p in on_dac if p in DAC_OUT_SENSE]
        assert len(outs) == 1, f"{net}: {len(outs)} DAC output pins, expected exactly one: {on_dac}"
        r, p = outs[0]
        assert set(on_dac) == {(r, p), (r, DAC_OUT_SENSE[p])}, (
            f"{net}: the DAC pins are {sorted(on_dac)}, expected {r} OUT {p} and its sense pin "
            f"{DAC_OUT_SENSE[p]} only")
        assert (r, p) not in seen, f"{r} pin {p} drives both {seen[(r, p)]} and {net}"
        seen[(r, p)] = net
        rest = [(rr, pp) for rr, pp, _f in nets[net] if rr not in dacs]
        assert len(rest) == 1, f"{net}: {rest} besides the DAC, expected the stage input alone"
        rr, pp = rest[0]
        ok = (rr.startswith("R")) or (values.get(rr) == "INA105KU" and pp == "3")
        assert ok, f"{net}: {rr} pin {pp} ({values.get(rr)}) is not a stage input"
        driven[src] = (r, p)
    assert len(seen) == 8
    return driven


def test_dac_drives_each_input(nets, values):
    _check_dac_drives_each_input(nets, values)


def test_dac_drives_each_input_fires_on_a_shared_output(nets, values):
    bad = dict(nets)
    extra = [n for n in nets["A_MIC_DAC"] if n[0] in _refs(values, DAC_VALUE)]
    bad["A_MIC2_DAC"] = [n for n in nets["A_MIC2_DAC"] if n[0] not in _refs(values, DAC_VALUE)] + extra
    with pytest.raises(AssertionError, match=r"drives both"):
        _check_dac_drives_each_input(bad, values)


def test_dac_drives_each_input_fires_on_a_part_between(nets, values):
    bad = dict(nets)
    bad["A_ACC_DAC"] = list(nets["A_ACC_DAC"]) + [("R9999", "1", "")]
    with pytest.raises(AssertionError, match=r"besides the DAC"):
        _check_dac_drives_each_input(bad, values)


# ---------------------------------------------------------------------------
# 3. the path from each <src>_DAC to its recording-NI pin, read from the netlist
# ---------------------------------------------------------------------------
def _trace_to_ni(nets, values, src: str, end_ref: str = "J36") -> list[tuple]:
    """Breadth-first from <src>_DAC through series resistors, op-amp + inputs and INA105
    +In pins to a net holding an `end_ref` pin (J36, the recording NI, unless told otherwise).
    Returns the edges taken."""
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


def _worst_readings(nets, values, params) -> dict[str, tuple[float, float]]:
    """Per channel: the least negative reading the recording NI can return for the -5.0 V
    sentinel, and the most negative for a -4.75 V clamped sample."""
    h, ni = params["hub_dac"], params["ni_x_ai"]
    out = {}
    for src in DAC_SRCS:
        m = _stage_model(nets, values, params, _trace_to_ni(nets, values, src))
        drop = h["z_out_negative_fs_ohms"] * abs(h["sentinel_v"]) / m["load"]
        ni_err = _ni_single_reading_uv(ni) * 1e-6
        lo_range = -ni["range_used_v"]
        sent = m["g_min"] * (h["sentinel_v"] + h["dac_error_v"] + drop) + m["offset"] + ni_err
        clamp = m["g_max"] * (h["clamp_floor_v"] - h["dac_error_v"]) - m["offset"] - ni_err
        out[src] = (max(sent, lo_range), max(clamp, lo_range))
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


def _check_acc_trig_defined_at_sentinel(nets, values, params) -> dict:
    """U54 IN4+ (ACC_TRIG_FB) stays >= -0.3 V with A_ACC at the sentinel, from the netlist's
    clamp and R117, and the clamp leaves ACC's trigger range alone."""
    pm = _pinmap(nets)
    h, lm, d = params["hub_dac"], params["lm339"], params["bat54slt1g"]
    (r117,) = [r for r, p, _f in nets["A_ACC"] if r.startswith("R") and _other(pm, r, "A_ACC") == "ACC_TRIG_FB"]
    assert ("U54", "11") in {(r, p) for r, p, _f in nets["ACC_TRIG_FB"]}, "ACC_TRIG_FB is not U54's IN4+"
    # BAT54S: pin 1 anode of the first section, pin 3 its cathode (BAT54SLT1/D p.1).
    clamps = [r for r, p, _f in nets["ACC_TRIG_FB"] if values.get(r) == "BAT54S" and p == "3" and pm[r].get("1") == "AGND"]
    assert len(clamps) == 1, "ACC_TRIG_FB: no BAT54S section from AGND (anode) to the node (cathode)"
    (dc,) = clamps
    assert pm[dc]["2"].startswith("unconnected-"), f"{dc} pin 2 on {pm[dc]['2']}: the second section must carry nothing"
    r_min = _ohms(values[r117]) * (1 - _tol(values[r117]))
    v_src = abs(h["sentinel_v"]) + h["dac_error_v"]
    vf = 0.0
    for _ in range(20):                       # the clamp current and VF settle together
        i_ma = (v_src - vf) / r_min * 1e3
        vf = _vf_max(d["vf_max_rows"], i_ma)
    v_pin = -vf
    assert v_pin >= lm["v_i_range_v"][0], (
        f"U54 IN4+ reaches {v_pin:.3f} V at {i_ma:.2f} mA through {r117}, past the LM339's "
        f"{lm['v_i_range_v'][0]} V")
    assert i_ma < abs(lm["i_k_input_current_ma"]) and i_ma < d["i_f_dc_max_ma"]
    # Normal range: thresholds are U55's VOUTC, 0 V and up, so the comparator decides only at
    # ACC_TRIG_FB >= 0 V, where D50 is reverse biased and passes at most IR. That leakage pulls
    # the node down across R117; it must stay under the hysteresis R117/R118 set from +3V3.
    (r118,) = _bridge(nets, pm, "ACC_TRIG_FB", "ACC_TRIG")
    r117_max = _ohms(values[r117]) * (1 + _tol(values[r117]))
    shift_mv = d["i_r_max_ua"] * 1e-6 * r117_max * 1e3
    hyst_mv = 3.3 * _ohms(values[r117]) / (_ohms(values[r117]) + _ohms(values[r118])) * 1e3
    assert shift_mv < hyst_mv, f"{dc} leakage shifts ACC's trigger {shift_mv:.1f} mV, past its {hyst_mv:.1f} mV hysteresis"
    return {"i_ma": i_ma, "v_pin": v_pin, "shift_mv": shift_mv, "hyst_mv": hyst_mv}


def test_acc_trig_defined_at_sentinel(nets, values, params):
    r = _check_acc_trig_defined_at_sentinel(nets, values, params)
    assert r["v_pin"] == pytest.approx(-0.294, abs=1e-3) and r["shift_mv"] == pytest.approx(20.2, abs=0.1)


def test_acc_trig_fires_without_the_clamp(nets, values, params):
    bad = dict(nets)
    bad["ACC_TRIG_FB"] = [n for n in nets["ACC_TRIG_FB"] if values.get(n[0]) != "BAT54S"]
    with pytest.raises(AssertionError, match=r"no BAT54S section"):
        _check_acc_trig_defined_at_sentinel(bad, values, params)


def test_acc_trig_fires_on_a_resistor_too_small(nets, values, params):
    """4.7k lets about 1 mA through the clamp, where VF reaches 0.32 V."""
    with pytest.raises(AssertionError, match=r"U54 IN4\+ reaches -0\.3"):
        _check_acc_trig_defined_at_sentinel(nets, dict(values) | {"R117": "4.7k"}, params)


def test_acc_trig_fires_on_a_resistor_too_large(nets, values, params):
    """22k with a 4.7M feedback: 2 uA of leakage shifts the trigger 44 mV, past 15 mV of hysteresis."""
    with pytest.raises(AssertionError, match=r"leakage shifts ACC's trigger"):
        _check_acc_trig_defined_at_sentinel(nets, dict(values) | {"R117": "22k", "R118": "4.7M"}, params)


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


def _check_hub_and_speaker_links(nets, values, params) -> None:
    pm = _pinmap(nets)
    tx, rx = params["hfbr_1414tz"], params["hfbr_2412tz"]
    for net in ("HUB_TX", "SPK_TX"):
        _gpio_of(nets, values, net)
        gates = [r for r, p, _f in nets[net] if r.startswith("Q") and p == "1" and values[r] == "AO3400A"]
        assert len(gates) == 1, f"{net}: no AO3400A gate"
        (q,) = gates
        assert pm[q]["2"] == "DGND"
        k = pm[q]["3"]
        leds = [r for r, p, _f in nets[k] if values.get(r) == "HFBR-1414TZ" and p == tx["cathode_pin"]]
        assert len(leds) == 1, f"{net}: the MOSFET's drain {k} reaches no HFBR-1414TZ cathode"
        (u,) = leds
        anode = {pm[u][p] for p in tx["anode_pins"]}
        assert len(anode) == 1, f"{u}: anode pins on {anode}"
        (a,) = anode
        (rd,) = _bridge(nets, pm, a, "+5V_FIB")
        # The LED current from the netlist's resistor and the datasheet's VF range (AV02-0176EN
        # p.20), +5V_FIB's window and R's tolerance: not the TOML's own results.
        r_ohm, tol = _ohms(values[rd]), tx["r_tol"]
        lo, hi = tx["supply_v"]
        i_max = (hi - tx["vf_min_v"]) / (r_ohm * (1 - tol)) * 1e3
        i_min = (lo - tx["vf_max_v"]) / (r_ohm * (1 + tol)) * 1e3
        assert i_min >= tx["if_guaranteed_ma"], (
            f"{u}: {rd} ({values[rd]}) gives {i_min:.1f} mA at the worst corner, under the "
            f"{tx['if_guaranteed_ma']:g} mA at which the output power and OPB are guaranteed")
        assert i_max < tx["if_dc_abs_max_ma"], f"{u}: up to {i_max:.1f} mA, over the {tx['if_dc_abs_max_ma']:g} mA absolute maximum"
        p_w = (i_max / 1e3) ** 2 * r_ohm * (1 - tol)
        assert p_w <= tx["r_drive_dissipation_max_w"] + 5e-4 and p_w < 0.5, f"{rd}: {p_w:.3f} W"
        i_typ = (5.0 - tx["vf_typ_v"]) / r_ohm * 1e3
        assert (round(i_typ, 1), round(i_max, 1), round(i_min, 1)) == (tx["if_typ_ma"], tx["if_max_ma"], tx["if_min_ma"]), (
            "[hfbr_1414tz]'s currents are stale against the netlist")
        assert {pm[u][p] for p in tx["port_pins"]} == {"DGND"}
        assert _bridge(nets, pm, net, "DGND"), f"{net}: no gate pull-down, the LED could light with the MCU off"
    _gpio_of(nets, values, "HUB_RX")
    outs = [r for r, p, _f in nets["HUB_RX"] if values.get(r) == "HFBR-2412TZ" and p == rx["data_pin"]]
    assert len(outs) == 1, "HUB_RX: no HFBR-2412TZ DATA pin"
    (u,) = outs
    assert pm[u][rx["vcc_pin"]] == "+5V_FIB" and {pm[u][p] for p in rx["common_pins"]} == {"DGND"}
    assert _bridge(nets, pm, "+5V_FIB", "DGND", "C")
    (rp_,) = _bridge(nets, pm, "HUB_RX", rx["pullup_rail"])
    i = 3.465 / (_ohms(values[rp_]) * 0.99) * 1e3
    assert _ohms(values[rp_]) == rx["pullup_ohms"] and i <= rx["vol_test_current_ma"], f"HUB_RX pull-up sinks {i:.2f} mA"
    assert rx["vol_max_v"] < params["rp2350"]["vil_max_v"]


def test_hub_and_speaker_links(nets, values, params):
    _check_hub_and_speaker_links(nets, values, params)


def test_hub_and_speaker_links_fire_at_56_ohms(nets, values, params):
    """The original 56 ohm: 47.0 mA at the worst corner, under the guaranteed 60 mA."""
    pm = _pinmap(nets)
    drives = [r for r in values if r.startswith("R") and "+5V_FIB" in pm.get(r, {}).values()
              and any(n.endswith("_A") and values.get(n[:-2]) == "HFBR-1414TZ" for n in pm[r].values())]
    assert len(drives) == 2
    with pytest.raises(AssertionError, match=r"47\.0 mA at the worst corner"):
        _check_hub_and_speaker_links(nets, dict(values) | {d: "56" for d in drives}, params)


def test_hub_and_speaker_links_fire_without_the_gate_pulldown(nets, values, params):
    bad = dict(nets)
    pm = _pinmap(nets)
    (pd,) = _bridge(nets, pm, "HUB_TX", "DGND")
    bad["HUB_TX"] = [n for n in nets["HUB_TX"] if n[0] != pd]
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
