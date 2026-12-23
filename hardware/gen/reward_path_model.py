"""A behavioural model of the reward path (rev B three-sided Task 5g), for
tests/hardware/test_reward_path.py: the manual button, the 1 to 8 dose sequence and the lockout.

WHAT IT SIMULATES. `CIRCUIT` is the proposed netlist, by pin, and the simulator is built from it:
each part is instantiated from its pins, so a test's control is a rewired pin or a changed value,
not a different program. New designators are provisional (U120 up); phase 2 mints them. `TODAY`
is the board at ec4897e, for the controls.

TRIGGER RULES, from the datasheets (all in the prefab folder; sha256 in task-5g-report.md):
- 74HCT123 (Nexperia 74HC_HCT123 Rev. 10, Table 3 p.4): the one-shot fires when (A low AND B high AND
  RD high) becomes true by ANY of the three inputs, so also on A falling and on RD rising. RD low
  ends the pulse. It is retriggerable. K is typical only; k_bounds [0.30, 0.60] as [sentinel_gate].
- SN74HC74 (TI SCLS094F p.4-7): D is taken on CLK rising; CLR low overrides CLK. D moving inside
  set-up (25 ns), or CLR released within 6 ns before CLK, gives a random Q.
- SN74HC193 (TI SCLS122D p.2, p.4): counts on UP rising with DOWN high; LOAD low is asynchronous,
  transparent and overrides UP.
- CD4541B (TI SCHS085E p.1-4): single-transition mode. MASTER RESET high clears the counter and
  stops the oscillator; the output moves 2^(N-1) counts after its release and stays. A reset under
  900 ns (25 C) is not guaranteed: taken as 2 us [engineering judgment], and one shorter than that
  either resets it or does nothing, at random. Period = K x RTC x CTC; the datasheet gives K = 2.3
  and no limits. [engineering judgment] 1.85 to 2.50: the oscillator's own equation at a threshold
  of 30 to 70 % of VDD (its VIL and VIH) gives 1.93 (the input clamping, RS = 2 RTC) to 2.36 (no
  clamping), widened for its delay. A bench item.
- SN74HCT14 (TI): VT+ 1.2 to 2.1 V, VT- 0.5 to 1.4 V over 4.5 to 5.5 V.
- Gates: transport delays, so a hazard is passed on, never hidden.
Below 2.0 V on +5V the 74HC parts, and below 3.0 V the CD4541Bs, lose their state: on the way back
every flip-flop, counter and timer takes a random one.

THE ENABLE (ruling 160 (j), (m)) is integrated over each dip: C240 on RWD_EN_N, U102, U105 and U104,
each threshold and delay anywhere in its range. Existing test_booth_fiber.py stays the proof of the
enable alone; this one adds what the lockout's clear sees.

Time is in microseconds.
"""
from __future__ import annotations

import copy
import heapq
import itertools
import math
import random
from collections import defaultdict

MS = 1000.0
INF = math.inf

# ---------------------------------------------------------------------------
# The circuit. type, value or None, {pin: net}. "nc" pins are left out.
# ---------------------------------------------------------------------------
CIRCUIT: dict[str, tuple[str, dict[str, str]]] = {
    # already on the board; the pins marked * change
    "U10": ("SN74AHCT541", {"5": "RWD_DLVR_TX",                       # * was RWD_DLVR
                            "15": "RWD_DLVR_FIB",
                            "6": "RWD_WIT_CLAMP", "14": "RWD_WIT_DARK"}),   # * was DGND, nc
    "U12": ("SN74HCT32", {"1": "RWD_CMD", "2": "RWD_BTN_PULSE", "3": "RWD_DLVR",
                          "4": "RWD_WIT_DARK", "5": "RWD_EN_BAD", "6": "SEQ_LIT_MR",       # *
                          "9": "RWD_BTN_PULSE", "10": "SEQ_RUN_N", "8": "SEQ_STEP_MR",     # *
                          "12": "SEQ_LIT_OK", "13": "SEQ_RUN", "11": "SEQ_D"}),            # *
    "U13": ("SN74HCT14", {"1": "RWD_BTN", "2": "RWD_BTN_DEB",
                          "3": "RWD_EN_OK", "4": "RWD_EN_BAD",        # *
                          "5": "SEQ_DONE", "6": "SEQ_DONE_N",         # *
                          "9": "SEQ_LIT_OK", "8": "SEQ_LIT_N",        # *
                          "11": "SEQ_LIT_RC", "10": "SEQ_LIT_DLY",    # *
                          "13": "DGND"}),
    "U69": ("74HCT123", {"1": "SEQ_DONE", "2": "SEQ_LIT_DLY", "3": "SEQ_RUN",   # * DGND, BTN_DEB, RD RC
                         "13": "RWD_BTN_PULSE", "14": "DGND", "15": "U69_RCEXT"}),
    "R191": ("R", {"1": "+5V", "2": "U69_RCEXT"}),
    "C149": ("C", {"1": "U69_RCEXT", "2": "DGND"}),                   # * 22 nF, was 1 uF
    "R24": ("R", {"1": "+5V", "2": "RWD_BTN"}),                       # * 100k, was 10k
    "C29": ("C", {"1": "RWD_BTN", "2": "DGND"}),
    # new
    "U120": ("SN74HC74", {"1": "RWD_EN_OK", "2": "+5V", "3": "RWD_DLVR", "4": "+5V", "5": "RWD_LOCK_Q",
                          "13": "SEQ_CLR_N", "12": "SEQ_D", "11": "RWD_BTN_DEB", "10": "+5V",
                          "9": "SEQ_RUN", "8": "SEQ_RUN_N"}),
    "U121": ("SN74HC193", {"15": "DOSE_1", "1": "DOSE_2", "10": "DOSE_4", "9": "DGND",
                           "11": "SEQ_RUN", "5": "SEQ_LIT_OK", "4": "+5V", "14": "DGND",
                           "7": "SEQ_DONE"}),
    "U122": ("SN74HC08", {"1": "RWD_LOCK_Q", "2": "RWD_DLVR", "3": "RWD_DLVR_TX",
                          "4": "RWD_EN_OK", "5": "SEQ_STEP_N", "6": "SEQ_CLR_A",
                          "9": "SEQ_CLR_A", "10": "SEQ_DONE_N", "8": "SEQ_CLR_N",
                          "12": "DGND", "13": "DGND"}),
    "U123": ("CD4541B", {"1": "LIT_RTC", "2": "LIT_CTC", "3": "LIT_RS", "5": "+5V", "6": "SEQ_LIT_MR",
                         "8": "SEQ_LIT_OK", "9": "DGND", "10": "DGND", "12": "DGND", "13": "DGND"}),
    "R369": ("R", {"1": "LIT_RTC", "2": "LIT_OSC"}),
    "R370": ("R", {"1": "LIT_RS", "2": "LIT_OSC"}),
    "C282": ("C", {"1": "LIT_CTC", "2": "LIT_OSC"}),
    "U124": ("CD4541B", {"1": "STEP_RTC", "2": "STEP_CTC", "3": "STEP_RS", "5": "+5V", "6": "SEQ_STEP_MR",
                         "8": "SEQ_STEP_N", "9": "+5V", "10": "DGND", "12": "DGND", "13": "DGND"}),
    "R371": ("R", {"1": "STEP_RTC", "2": "STEP_OSC"}),
    "R372": ("R", {"1": "STEP_RS", "2": "STEP_OSC"}),
    "C283": ("C", {"1": "STEP_CTC", "2": "STEP_OSC"}),
    "R373": ("R", {"1": "SEQ_LIT_N", "2": "SEQ_LIT_RC"}),
    "C284": ("C", {"1": "SEQ_LIT_RC", "2": "DGND"}),
    "SW2": ("DIAL", {"C": "DGND", "1": "DOSE_1", "2": "DOSE_2", "4": "DOSE_4"}),
    "R374": ("R", {"1": "+5V", "2": "DOSE_1"}),
    "R375": ("R", {"1": "+5V", "2": "DOSE_2"}),
    "R376": ("R", {"1": "+5V", "2": "DOSE_4"}),
    # the enable's clear: U102's spare section D (IN- already on the 2.048 V reference)
    "U102": ("LM339B_D", {"9": "RWD_EN_TAP", "8": "RWD_EN_REF", "14": "RWD_EN_OK"}),   # * was DGND, nc
    "R377": ("R", {"1": "+5V", "2": "RWD_EN_OK"}),
    "R378": ("R", {"1": "RWD_EN_N", "2": "RWD_EN_TAP"}),
    "R339": ("R", {"1": "RWD_EN_TAP", "2": "RWD_EN_ON"}),             # * 80.6k, was 100k from RWD_EN_N
    "R340": ("R", {"1": "RWD_EN_ON", "2": "DGND"}),
}
VALUES = {                      # nominal, relative tolerance
    "R191": (442e3, 0.01), "C149": (22e-9, 0.05),
    "R24": (100e3, 0.01), "C29": (1e-6, 0.30),      # X7R: 10 %, temperature, bias [engineering judgment]
    "R369": (15.4e3, 0.01), "R370": (30.9e3, 0.01), "C282": (3.3e-9, 0.05),
    "R371": (82.5e3, 0.01), "R372": (165e3, 0.01), "C283": (3.3e-9, 0.05),
    "R373": (10e3, 0.01), "C284": (1e-9, 0.05),
    "R374": (10e3, 0.01), "R375": (10e3, 0.01), "R376": (10e3, 0.01), "R377": (10e3, 0.01),
    "R378": (20e3, 0.01), "R339": (80.6e3, 0.01), "R340": (100e3, 0.01),
}

# The board at ec4897e: the button straight into the one-shot, RWD_DLVR straight to the transmitter.
TODAY = {
    "U10": ("SN74AHCT541", {"5": "RWD_DLVR", "15": "RWD_DLVR_FIB"}),
    "U12": ("SN74HCT32", {"1": "RWD_CMD", "2": "RWD_BTN_PULSE", "3": "RWD_DLVR"}),
    "U13": ("SN74HCT14", {"1": "RWD_BTN", "2": "RWD_BTN_DEB"}),
    "U69": ("74HCT123", {"1": "DGND", "2": "RWD_BTN_DEB", "3": "+5V", "13": "RWD_BTN_PULSE", "15": "U69_RCEXT"}),
    "R191": CIRCUIT["R191"], "C149": CIRCUIT["C149"], "R24": CIRCUIT["R24"], "C29": CIRCUIT["C29"],
}
TODAY_VALUES = {"R191": (442e3, 0.01), "C149": (1e-6, 0.10), "R24": (10e3, 0.01), "C29": (1e-6, 0.30)}

K_123 = (0.30, 0.60)            # [sentinel_gate] k_bounds
K_4541 = (1.85, 2.50)           # [engineering judgment], the module docstring
STAGE_4541 = {(0, 0): 13, (0, 1): 10, (1, 0): 8, (1, 1): 16}    # (A pin 12, B pin 13), SCHS085E p.2
MR_MIN_US = 2.0                 # 900 ns at 25 C, SCHS085E p.4; doubled for temperature [eng. judgment]
VTP_HCT14 = (1.2, 2.1)
VTM_HCT14 = (0.5, 1.4)

# gate delays, us (min, max): datasheet maxima at 4.5 V, -40..85 C, rounded up; the minima
# are [engineering judgment], a tenth of the maximum
D_GATE = (0.003, 0.040)         # HCT32 30 ns, HCT14 40 ns, HC08 25 ns, AHCT541 10 ns
D_FF = (0.005, 0.050)           # HC74
D_123 = (0.007, 0.064)
D_193 = (0.007, 0.065)
D_4541 = (0.5, 18.0)            # clock to Q, 2^16; the reset's delay is not given, taken as the same
TSU_74, TREC_74 = 0.025, 0.006


def rewire(circuit: dict, moves: dict[tuple[str, str], str], drop=()) -> dict:
    """A copy with (ref, pin) moved to another net, for the controls."""
    c = copy.deepcopy({r: v for r, v in circuit.items() if r not in drop})
    for (ref, pin), net in moves.items():
        c[ref][1][pin] = net
    return c


class Corner:
    """Each uncertain figure's place in its range: 0 to 1, by name; random where not pinned."""

    def __init__(self, rng: random.Random, pinned: dict[str, float] | None = None, default: float | None = None):
        self.rng, self.pinned, self.default, self.seen = rng, pinned or {}, default, {}

    def at(self, name: str, lo: float, hi: float) -> float:
        if name not in self.seen:
            u = self.pinned.get(name, self.default)
            self.seen[name] = self.rng.choice((0.0, 1.0, self.rng.random())) if u is None else u
        return lo + self.seen[name] * (hi - lo)


class Engine:
    def __init__(self):
        self.t, self.heap, self.n = 0.0, [], itertools.count()
        self.v: dict[str, int] = defaultdict(int, {"+5V": 1, "DGND": 0})
        self.listen = defaultdict(list)
        self.log: list[tuple[float, str, int]] = []
        self.dead = False                   # +5V too low for logic

    def at(self, t: float, fn, *a) -> None:
        heapq.heappush(self.heap, (t, next(self.n), fn, a))

    def after(self, dt: float, fn, *a) -> None:
        self.at(self.t + dt, fn, *a)

    def set(self, net: str, val: int) -> None:
        if net in ("+5V", "DGND") or self.v[net] == val:
            return
        self.v[net] = val
        self.log.append((self.t, net, val))
        for fn in self.listen[net]:
            fn(net, val)

    def run(self, until: float) -> None:
        while self.heap and self.heap[0][0] <= until:
            self.t, _, fn, a = heapq.heappop(self.heap)
            fn(*a)
        self.t = until

    def edges(self, net: str, val: int = 1) -> list[float]:
        return [t for t, n, v in self.log if n == net and v == val]

    def pulses(self, net: str) -> list[tuple[float, float]]:
        out, up = [], None
        for t, n, v in self.log:
            if n == net and v:
                up = t
            elif n == net and up is not None:
                out.append((up, t))
                up = None
        return out + ([(up, self.t)] if up is not None else [])


class Circuit:
    """The netlist, live on an Engine. Inputs set by the caller: RWD_CMD, RWD_WIT_CLAMP, RWD_EN_OK,
    U104_ON, `press()`, `release()`, `dial()`. Output: LIGHT (Q4 and U104 both on)."""

    def __init__(self, eng: Engine, circuit: dict, values: dict, corner: Corner, rng: random.Random):
        self.e, self.c, self.val, self.k, self.rng = eng, circuit, values, corner, rng
        self.outs: list = []                # re-evaluated when power returns
        self.state: list = []               # randomised when power is lost
        self.closed = {b: False for b in "124"}
        self.line_fault: dict[str, int] = {}
        for ref, (typ, pins) in circuit.items():
            build = getattr(self, "_" + typ.lower(), None)
            if build:
                build(ref, pins)
        self._light()

    # -- helpers
    def rc(self, r: str, c: str) -> float:
        """R x C, us, at this corner."""
        out = 1e6
        for ref in (r, c):
            nom, tol = self.val[ref]
            out *= nom * self.k.at(ref, 1 - tol, 1 + tol)
        return out

    def on_net(self, net: str, kind: str, other: str | None = None) -> str:
        """The one R or C between `net` and `other`."""
        got = [r for r, (t, p) in self.c.items() if t == kind and net in p.values()
               and (other is None or other in p.values())]
        assert len(got) == 1, f"{net}: {kind} {got}"
        return got[0]

    def gate(self, name: str, ins: list[str], out: str, fn, delay=D_GATE) -> None:
        d = self.k.at("d:" + name, *delay)

        def ev(*_):
            if not self.e.dead:
                self.e.after(d, lambda x: None if self.e.dead else self.e.set(out, x), fn(*(self.e.v[i] for i in ins)))
        for i in set(ins):
            self.e.listen[i].append(ev)
        self.outs.append((out, ev))
        ev()

    def _units(self, ref, pins, units, fn, delay=D_GATE):
        for *i, o in units:
            if o in pins:
                self.gate(f"{ref}.{o}", [pins[p] for p in i], pins[o], fn, delay)

    # -- parts
    def _sn74hct32(self, ref, pins):
        self._units(ref, pins, (("1", "2", "3"), ("4", "5", "6"), ("9", "10", "8"), ("12", "13", "11")), lambda a, b: a | b)

    def _sn74hc08(self, ref, pins):
        self._units(ref, pins, (("1", "2", "3"), ("4", "5", "6"), ("9", "10", "8"), ("12", "13", "11")), lambda a, b: a & b)

    def _sn74ahct541(self, ref, pins):
        self._units(ref, pins, [(str(a), str(20 - a)) for a in range(2, 10)], lambda a: a)

    def _sn74hct14(self, ref, pins):
        for i, o in (("1", "2"), ("3", "4"), ("5", "6"), ("9", "8"), ("11", "10"), ("13", "12")):
            if o not in pins:
                continue
            src = pins[i]
            r = [x for x, (t, p) in self.c.items() if t == "R" and src in p.values()]
            if src == "RWD_BTN":
                self._button(src, pins[o])
            elif src == "SEQ_LIT_RC" and r:
                self._rc_inverter(ref, src, pins[o], r[0])
            else:
                self.gate(f"{ref}.{o}", [src], pins[o], lambda a: 1 - a)

    def _button(self, net, out):
        """A closed contact empties C29 at once; an open one lets R24 charge it to VT+."""
        tau = self.rc(self.on_net(net, "R"), self.on_net(net, "C"))
        self.t_open_us = tau * -math.log(1 - self.k.at("vtp_btn", *VTP_HCT14) / 5.0)
        self.contact, self._gen = 0, 0
        self.btn_out = out
        self.outs.append((out, lambda *_: self.e.set(out, self.contact)))

    def press(self):
        self.contact, self._gen = 1, self._gen + 1
        if not self.e.dead:
            self.e.set(self.btn_out, 1)

    def release(self):
        self.contact, self._gen = 0, self._gen + 1
        g = self._gen
        self.e.after(self.t_open_us, lambda: self.e.set(self.btn_out, 0) if g == self._gen else None)

    def _rc_inverter(self, ref, node, out, r):
        """R373 / C284 into a Schmitt inverter: the node carried as a voltage."""
        src = next(n for n in self.c[r][1].values() if n != node)
        tau = self.rc(r, self.on_net(node, "C"))
        vp, vm = self.k.at("vtp_rc", *VTP_HCT14), self.k.at("vtm_rc", *VTM_HCT14)
        vm = min(vm, vp - 0.4)                              # hysteresis, 0.4 V min
        st = {"v": 0.0, "t": 0.0, "gen": 0, "to": 0.0}

        def volt():
            return st["to"] + (st["v"] - st["to"]) * math.exp(-(self.e.t - st["t"]) / tau)

        def ev(*_):
            st.update(v=volt(), t=self.e.t, gen=st["gen"] + 1)
            st["to"] = 5.0 * self.e.v[src]
            th, val = (vp, 0) if st["to"] else (vm, 1)
            g = st["gen"]
            if (st["v"] < th) == bool(st["to"]):
                dt = tau * math.log((st["v"] - st["to"]) / (th - st["to"]))
                self.e.after(dt, lambda: self.e.set(out, val) if g == st["gen"] and not self.e.dead else None)
            else:
                self.e.set(out, val)
        self.e.listen[src].append(ev)
        self.outs.append((out, ev))
        ev()

    def _sn74hc74(self, ref, pins):
        for clr, d, clk, q, qn in (("1", "2", "3", "5", "6"), ("13", "12", "11", "9", "8")):
            if clk in pins:
                self._ff(f"{ref}.{q}", pins[clr], pins[d], pins[clk], pins.get(q), pins.get(qn))

    def _ff(self, name, clr, d, clk, q, qn):
        e, dly = self.e, self.k.at("d:" + name, *D_FF)
        st = {"q": 0, "td": -INF, "tc": -INF}

        def put(x):
            st["q"] = x
            for net, val in ((q, x), (qn, 1 - x)):
                if net:
                    e.after(dly, lambda net=net, val=val: None if e.dead else e.set(net, val))

        def on_clk(_n, v):
            if e.dead or not v or not e.v[clr]:
                return
            x = e.v[d]
            if d not in ("+5V", "DGND") and e.t - st["td"] < TSU_74 or e.t - st["tc"] < TREC_74:
                x = self.rng.randint(0, 1)
            put(x)

        def on_clr(_n, v):
            st["tc"] = e.t
            if not v and not e.dead:
                put(0)
        e.listen[clk].append(on_clk)
        e.listen[clr].append(on_clr)
        e.listen[d].append(lambda *_: st.update(td=e.t))
        self.state.append(lambda: st.update(q=self.rng.randint(0, 1)))
        self.outs.append((q, lambda *_: put(st["q"] if e.v[clr] else 0)))
        put(0)

    def _74hct123(self, ref, pins):
        e = self.e
        a, b, rd, q = (pins[p] for p in ("1", "2", "3", "13"))
        tw = self.k.at("k123", *K_123) * self.rc(self.on_net(pins["15"], "R"), self.on_net(pins["15"], "C"))
        self.tw_us, dly = tw, self.k.at("d:" + ref, *D_123)
        st = {"trig": 0, "gen": 0}

        def q_to(val, gen):
            if gen == st["gen"] and not e.dead:
                e.set(q, val)

        def ev(*_):
            if e.dead:
                return
            trig = int(not e.v[a] and e.v[b] and e.v[rd])
            if not e.v[rd]:
                st["gen"] += 1
                e.after(dly, lambda: None if e.dead else e.set(q, 0))
            elif trig and not st["trig"]:
                st["gen"] += 1
                e.after(dly, q_to, 1, st["gen"])
                e.after(dly + tw, q_to, 0, st["gen"])
            st["trig"] = trig
        for n in {a, b, rd}:
            e.listen[n].append(ev)
        self.outs.append((q, ev))
        ev()

    def _sn74hc193(self, ref, pins):
        e, dly = self.e, self.k.at("d:" + ref, *D_193)
        data, load, up, qd = [pins[p] for p in ("15", "1", "10", "9")], pins["11"], pins["5"], pins["7"]
        st = {"n": 0}
        self.counter = st

        def put():
            bit = st["n"] >> 3 & 1
            e.after(dly, lambda: None if e.dead else e.set(qd, bit))

        def ld(*_):
            if not e.v[load] and not e.dead:
                st["n"] = sum(e.v[p] << i for i, p in enumerate(data))
                put()

        def count(_n, v):
            if v and e.v[load] and not e.dead:
                st["n"] = (st["n"] + 1) % 16
                put()
        for n in {load, *data}:
            e.listen[n].append(ld)
        e.listen[up].append(count)
        self.state.append(lambda: st.update(n=self.rng.randrange(16)))
        self.outs.append((qd, lambda *_: (ld(), put())))
        ld()

    def _cd4541b(self, ref, pins):
        e = self.e
        mr, q, first = pins["6"], pins["8"], int(pins["9"] == "+5V")
        assert pins["10"] == "DGND" and pins["5"] == "+5V", f"{ref}: not single-transition, or AUTO RESET on"
        n = STAGE_4541[int(pins["12"] == "+5V"), int(pins["13"] == "+5V")]
        r, c = self.on_net(pins["1"], "R"), self.on_net(pins["2"], "C")
        time = 2 ** (n - 1) * self.k.at("k4541:" + ref, *K_4541) * self.rc(r, c)
        dly = self.k.at("d:" + ref, *D_4541)
        st = {"gen": 0, "up": -INF, "fired": False, "zero": -INF}
        self.timer_us = getattr(self, "timer_us", {}) | {ref: time}

        def expire(gen):
            if gen == st["gen"] and not e.dead:
                st["fired"] = True
                e.set(q, 1 - first)

        def start(t0):
            st.update(gen=st["gen"] + 1, fired=False, zero=t0)
            e.at(max(e.t, t0 + time), expire, st["gen"])

        def ev(_n, v):
            if e.dead:
                return
            if v:
                st["up"] = e.t
                g = st["gen"]
                st["was"] = (st["fired"], st["zero"], g)
                st["gen"] += 1                              # the oscillator stops
                e.after(dly, reset_out, st["gen"])
            else:
                fired, zero, _g = st["was"]
                if e.t - st["up"] >= MR_MIN_US or self.rng.random() < 0.5:
                    start(e.t)
                    e.after(dly, lambda: None if e.dead or st["fired"] else e.set(q, first))
                else:                                       # too short a reset: it did nothing
                    st.update(gen=st["gen"] + 1, fired=fired, zero=zero)
                    if not fired:
                        e.at(max(e.t, zero + time), expire, st["gen"])

        def reset_out(gen):
            if gen == st["gen"] and not e.dead:
                st["fired"] = False
                e.set(q, first)

        def upset():                                        # power lost: any count, any output
            st.update(fired=self.rng.random() < 0.5, zero=e.t - self.rng.random() * time, was=(False, e.t, 0), up=e.t)

        def resume(*_):
            if e.v[mr]:
                st.update(gen=st["gen"] + 1, up=e.t, was=(st["fired"], st["zero"], 0))
                e.after(dly, reset_out, st["gen"])
            elif not st["fired"]:
                start(st["zero"])
            e.set(q, 1 - first if st["fired"] else first)
        e.listen[mr].append(ev)
        self.state.append(upset)
        self.outs.append((q, resume))
        e.v[q] = first
        if e.v[mr]:
            ev(mr, 1)
        else:
            start(e.t)

    def _dial(self, ref, pins):
        self.dial_pins = pins
        self.dial_code(3)

    def dial_code(self, code: int):
        """Closed contacts: bit b of `code` ties its terminal to common (Grayhill 26ASD, truth table)."""
        self.closed = {b: bool(code & int(b)) for b in "124"}
        self._lines()

    def _lines(self):
        for b in "124":
            level = 1 - self.closed[b]                      # a pull-up; closed is DGND
            self.e.set(self.dial_pins[b], self.line_fault.get(b, level))

    def dial(self, doses: int):
        self.dial_code(doses - 1)

    def _light(self):
        def ev(*_):
            self.e.set("LIGHT", int(self.e.v["RWD_DLVR_FIB"] and self.e.v["U104_ON"]))
        self.e.listen["RWD_DLVR_FIB"].append(ev)
        self.e.listen["U104_ON"].append(ev)

    # -- power
    def power_lost(self):
        """+5V under the logic's minimum: every output low (Q4 dark), every state forgotten."""
        self.e.dead = True
        for out, _ in self.outs:
            self.e.v[out] = 0
            self.e.log.append((self.e.t, out, 0))
        self.e.set("RWD_DLVR_FIB", 0)
        self.e.set("LIGHT", 0)

    def power_back(self):
        self.e.dead = False
        for f in self.state:
            f()
        order = list(self.outs)
        self.rng.shuffle(order)
        for _out, ev in order:
            ev()


class Juicer:
    """wl-juicer at d0b9144 (docs/fiber-interface-draft.md 2.3, 3, 4, 6): a queue of 15 filled by the lit
    edge of each command that outlasts its filter, one dose at a time, a witness lit only when armed
    and idle, disarms that hold the queue, and the configuration frame before every arm."""

    def __init__(self, eng: Engine, corner: Corner, turns: int = 1, *, stall_at: int | None = None,
                 witness_cut=False, reward_cut=False, witness_stuck_lit=False, armed=True):
        self.e, self.k, self.turns, self.stall_at = eng, corner, turns, stall_at
        self.cut, self.rcut, self.stuck = witness_cut, reward_cut, witness_stuck_lit
        self.armed, self.queue, self.active, self.left = armed, 0, False, 0.0
        self.doses: list[float] = []        # onsets
        self.requests: list[float] = []
        self.max_queue, self.gen, self.ready = 0, 0, -INF
        self.dark_dose_us = 297.0 * MS * turns              # 1188 ms at four turns
        self.filter = corner.at("filter", 54.9, 238.0)
        self.gap = corner.at("inhibit", 49.6, 51.1) * MS
        self.onset = corner.at("onset", 0.1, 3.0) * MS
        eng.listen["LIGHT"].append(self._light)
        self._wit(not armed)

    def _wit(self, dark: bool):
        self.dark = dark
        if self.stuck:
            dark = False
        elif self.cut:
            dark = True
        self.e.set("RWD_WIT_CLAMP", int(dark))

    def _light(self, _n, v):
        t0 = self.e.t
        if v and not self.rcut:
            self.e.after(self.filter, self._request, t0)

    def _request(self, t0):
        ups = [t for t in self.e.edges("LIGHT", 0) if t > t0]
        if ups:                                             # went dark inside the filter
            return
        self.requests.append(self.e.t)
        self.queue = min(15, self.queue + 1)
        self.max_queue = max(self.max_queue, self.queue)
        self._start()

    def _start(self):
        if not self.armed or self.active or not self.queue or self.e.t < self.ready:
            return
        self.queue -= 1
        self.active, self.gen = True, self.gen + 1
        stalled = self.stall_at == len(self.doses) + 1
        self.e.after(143.7 * MS if stalled else self.onset, self._dark, self.gen, stalled)

    def _dark(self, gen, stalled):
        if gen != self.gen:
            return
        self.doses.append(self.e.t)
        self._wit(True)
        if stalled:
            self.armed, self.active = False, False          # the hold: dark until PRIME
            return
        self.t_end = self.e.t + self.dark_dose_us
        self.e.at(self.t_end, self._end, gen)

    def _end(self, gen):
        if gen != self.gen:
            return
        self.active = False
        self._wit(False)
        self.ready = self.e.t + self.gap
        self.e.at(self.ready, self._start)

    def disarm(self, *, prime: bool = True):
        """PRIME, PURGE or a stall ends the dose in flight; ARM_SW freezes it (prime=False)."""
        self.left = 0.0 if prime or not self.active or not self.dark else self.t_end - self.e.t
        self.armed, self.active, self.gen = False, False, self.gen + 1
        self._wit(True)

    def rearm(self):
        """The frame: 1420.9 ms dark, four fields of 20 ms lit pulses, 1420.9 ms dark; then the lit
        terminator, 100 to 176 ms, then ARM."""
        t = self.e.t + 1420.9 * MS
        for _ in range(14):
            self.e.at(t, self._wit, False)
            self.e.at(t + 20 * MS, self._wit, True)
            t += 41 * MS
        t += 1420.9 * MS
        self.e.at(t, self._wit, False)
        self.e.at(t + self.k.at("terminator", 100, 176) * MS, self._arm)

    def _arm(self):
        self.armed, self.ready = True, self.e.t
        if self.left:
            self.active, self.gen = True, self.gen + 1
            self._wit(True)
            self.t_end = self.e.t + self.left
            self.e.at(self.t_end, self._end, self.gen)
        else:
            self._start()


class Enable:
    """RWD_EN_N, U104 and the lockout's clear through a dip, stepped (ruling 160 (j), (m))."""

    def __init__(self, eng: Engine, circ: Circuit | None, params: dict, corner: Corner, circuit: dict, values: dict):
        en, sv, sw = params["reward_enable"], params["tlv803e"], params["tps22918"]
        self.e, self.c = eng, circ
        at = corner.at
        self.trip = {r: at("trip" + r, *en["trip_v"][r]) for r in en["trip_v"]}
        self.tresp = {r: at("resp" + r, 0.3, 2.0) for r in (*en["trip_v"], "D")}   # 1 us typical [eng. judgment]
        self.vol, self.isink = en["lm339b_vol_max_v"], at("isink", en["lm339b_isink_at_vol_ma"], 16.0) * 1e-3
        self.vref_on, self.cm = en["vref_regulates_above_v"], en["lm339b_cm_headroom_v"]
        self.vref = en["vref_v"] + at("vref", -1, 1) * (en["vref_err_mv"] + en["lm339b_vio_mv"]) * 1e-3
        self.sv, self.vit = sv, sv["vit_minus_v"] * (1 + at("vit", -1, 1) * sv["vit_acc_pct"] / 100)
        t = en["on_divider_tol"]
        tapped = "R378" in circuit
        r1 = values["R378"][0] * at("R378", 1 - t, 1 + t) if tapped else 0.0
        r2 = values["R339"][0] * at("R339", 1 - t, 1 + t) if tapped else 100e3 * at("R339", 1 - t, 1 + t)
        r3, rt = 100e3 * at("R340", 1 - t, 1 + t), 150e3 * at("R333", 1 - t, 1 + t)
        low = r1 + r2 + r3
        self.d, self.tap = r3 / low, (r2 + r3) / low
        self.a = low / (low + rt)
        self.cap = 3.3e-9 * at("C240", 0.95, 1.05)
        self.tau = 1e6 * self.cap * low * rt / (low + rt)
        self.von = at("von", sw["vil_on_max_v"], sw["vih_on_min_v"])
        self.toff, self.ton = sw["toff_us"], at("ton", 10.0, 135.0)
        self.clear = None                   # a control's clear threshold on RWD_EN_N, V
        self.v = {"+5V": 5.0, "+5V_FIB": 5.0, "+3V3": 3.3}
        self.top = dict(self.v)
        self.vn, self.under = self.a * 5.0, {}
        self.t_sup, self.sup = None, False
        self.sw_t, self.want = None, 1
        self.led_min = at("ledmin", en["led_emit_min_v"], 3.5)      # where the LED is dark on +5V_FIB
        self.cmd_min = at("cmdmin", 1.0, 2.7)                       # where U7 stops passing RWD_CMD
        self.cmd = 0

    def set_cmd(self, val: int):
        self.cmd = val
        self._cmd()

    def _cmd(self):
        self.e.set("RWD_CMD", int(self.cmd and self.v["+3V3"] >= self.cmd_min))

    def dip(self, waves: dict[str, list[tuple[float, float]]], tail_us: float = 2500.0):
        """Each rail's (time, V) points from now; stepped to `tail_us` past the last."""
        t0 = self.e.t
        end = t0 + max(p[-1][0] for p in waves.values()) + tail_us
        self._step(t0, end, waves)

    def _step(self, t0, end, waves):
        e, v, dt = self.e, self.v, 0.25
        for r, pts in waves.items():
            x = e.t - t0
            v[r] = pts[-1][1] if x >= pts[-1][0] else self.top[r]
            for (ta, va), (tb, vb) in zip(pts, pts[1:]):
                if ta <= x < tb:
                    v[r] = va + (vb - va) * (x - ta) / (tb - ta)
                    break
        v5 = v["+5V"]
        ref = self.vref if v5 >= self.vref_on else max(0.0, v5 - 0.67)
        sink = 0.0
        for r, trip in self.trip.items():
            sns = v[r] * self.vref / trip
            low = v5 >= self.vref_on and min(sns, ref) <= v5 - self.cm and v[r] < trip
            self.under[r] = self.under.get(r, 0.0) + dt if low else 0.0
            if self.under[r] >= self.tresp[r]:
                sink = max(sink, self.isink)
        if v5 < self.sv["vpor_max_v"]:
            self.t_sup, self.sup = e.t - self.sv["tpd_hl_max_us"], False    # asserted from VPOR on the way up
        elif v5 < self.vit * 0.9 or (self.sup and v5 < self.vit):
            self.t_sup = e.t if self.t_sup is None else self.t_sup
            self.sup = self.sup or e.t - self.t_sup >= self.sv["tpd_hl_max_us"]
        else:
            self.t_sup, self.sup = None, False
        if self.sup:
            sink = max(sink, max(ma for vdd, ma in self.sv["vol_sink_ma"] if v5 >= vdd) * 1e-3)
        vth = self.a * v5
        self.vn += (vth - self.vn) * (1 - math.exp(-dt / self.tau))
        if sink:
            self.vn = max(min(self.vn, self.vol), self.vn - sink / self.cap * dt * 1e-6)
        want = int(self.d * self.vn > self.von and v["+5V_FIB"] > self.led_min)
        if want != self.want:
            self.want, self.sw_t = want, e.t
        if self.sw_t is not None and e.t - self.sw_t >= (self.ton if want else self.toff):
            e.set("U104_ON", want)
            self.sw_t = None
        if v["+5V_FIB"] <= self.led_min:
            e.set("U104_ON", 0)
        if self.clear is not None:
            ok = int(self.vn > self.clear)
        else:
            valid = v5 >= 2.0 and min(self.tap * self.vn, ref) <= v5 - self.cm
            ok = int(self.tap * self.vn > ref) if valid else 1      # undefined: taken as released
        self.under["D"] = self.under.get("D", 0.0) + dt if ok != e.v["RWD_EN_OK"] else 0.0
        if self.under["D"] >= self.tresp["D"]:
            e.set("RWD_EN_OK", ok)
        if v5 < 2.0 and not e.dead:
            self.c.power_lost()
        elif v5 >= 2.0 and e.dead:
            self.c.power_back()
        self._cmd()
        if e.t < end:
            e.after(dt, self._step, t0, end, waves)


class Rig:
    """The circuit, a Juicer and the enable together, powered up and settled (armed and lit for 1.2 s)."""

    def __init__(self, circuit=None, values=None, *, seed=0, pinned=None, default=None, params=None, doses=4,
                 turns=1, settle_ms=1200.0, **juicer):
        self.rng = random.Random(seed)
        k = Corner(self.rng, pinned, default)
        self.e, self.k = Engine(), k
        circuit, values = circuit or CIRCUIT, values or VALUES
        self.e.v["RWD_WIT_CLAMP"] = 1
        self.c = Circuit(self.e, circuit, values, k, self.rng)
        if "SW2" in circuit:
            self.c.dial(doses)
        self.j = Juicer(self.e, k, turns, **juicer)
        self.en = Enable(self.e, self.c, params, k, circuit, values) if params else None
        self.at(10.0, self.e.set, "U104_ON", 1)
        self.at(10.0, self.e.set, "RWD_EN_OK", 1)
        self.run(settle_ms)
        self.t0 = self.e.t

    def at(self, ms: float, fn, *a):
        self.e.at(self.e.t + ms * MS, fn, *a)

    def run(self, ms: float):
        self.e.run(self.e.t + ms * MS)

    def tap(self, at_ms: float = 0.0, hold_ms: float = 80.0):
        self.at(at_ms, self.c.press)
        self.at(at_ms + hold_ms, self.c.release)

    def command(self, at_ms: float, width_ms: float = 1.0):
        self.at(at_ms, self.e.set, "RWD_CMD", 1)
        self.at(at_ms + width_ms, self.e.set, "RWD_CMD", 0)

    def button_pulses(self) -> list[tuple[float, float]]:
        return [p for p in self.e.pulses("RWD_BTN_PULSE") if p[0] >= self.t0]

    def lights(self) -> list[tuple[float, float]]:
        return [p for p in self.e.pulses("LIGHT") if p[0] >= self.t0]


def corners(circuit=None, values=None) -> dict[str, tuple[float, float]]:
    """The timers' ranges, us: every figure at its low end, then at its high end."""
    out = {}
    for u in (0.0, 1.0):
        c = Circuit(Engine(), circuit or CIRCUIT, values or VALUES, Corner(random.Random(0), default=u), random.Random(0))
        for name, t in (("lit", c.timer_us["U123"]), ("step", c.timer_us["U124"]), ("pulse", c.tw_us),
                        ("button_open", c.t_open_us)):
            out.setdefault(name, []).append(t)
    return {k: tuple(v) for k, v in out.items()}


def dip_wave(top: float, depth: float, fall_v_per_ms: float, low_us: float, rise_v_per_ms: float, start_us=20.0):
    """One dip: from `top` to `depth`, held, and back."""
    t1 = start_us + (top - depth) / fall_v_per_ms * MS
    t2 = t1 + low_us
    return [(0.0, top), (start_us, top), (t1, depth), (t2, depth), (t2 + (top - depth) / rise_v_per_ms * MS, top)]
