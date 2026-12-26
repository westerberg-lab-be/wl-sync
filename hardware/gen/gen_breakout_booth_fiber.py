"""Generator for hardware/breakout/sheets/booth-fiber.kicad_sch -- rev B three-sided, Tasks 4 and 5
(docs/superpowers/plans/2026-12-13-breakout-rev-b-three-sided.md; AMD2,
docs/superpowers/specs/2026-12-14-breakout-rev-b-fiber-design.md).

The booth side of the fiber hub, on the breakout board:

  * the microcontroller (U78, RP2354A: an RP2350A with 2 MB of stacked flash), its LD1117
    3.3 V regulator (U79, +5V_FIB -> +3V3_FIB), its core regulator's inductor and
    capacitors, crystal, BOOTSEL button, RUN pull-up and SWD header, all to Raspberry Pi's
    "Hardware design with RP2350" ([rp2350] in hardware/datasheet-params.toml);
  * the eight hub DAC channels (U80, U81, DAC81404, +-5 V range), each output driving one of
    Task 2's `<src>_DAC` labels through the sentinel gate, with its remote sense tied at the
    part ([hub_dac]);
  * the sentinel gate (fix round 2, ruling 159 (r)): two TMUX6234 (U88, U89) that put a
    buffered LM4040 -5.0 V (U87, U83 unit 3) on every `<src>_DAC` unless LINK_VALID, the AND
    of two 74HCT123 one-shots (U90) on HUB_RX and the MCU's heartbeat, is high ([lm4040],
    [tmux6234], [sentinel_gate]);
  * the audio ADC (U82, PCM1808, I2S slave) on the task PC's AO 0 and AO 1 against
    AO_GND_TPC, through an attenuating difference amplifier (U83, OPA4192) ([audio_adc]);
  * the hub link (HUB_TX into an AFBR-1624Z, HUB_RX from an AFBR-2624Z, Task 5b item 3) and the speaker
    link (SPK_TX through an HFBR-1414TZ), on MCU PIO pins ([hfbr_1414tz], [hfbr_2412tz]).

`st_transmitter()` and `st_receiver()` are the single-line ST blocks Task 5 places again
(`_task5()`, ruling 160):

  * PD1 and PD2 (U92, U93), 4.7k to +5V, inverted by U98 (SN74AHCT540) onto PD1_LIT/PD2_LIT,
    which U14 on pi-interface buffers onto PD1_COMP/PD2_COMP: dark reads "no light", LOW;
  * the eye and behaviour frame-time receivers (U94; U95 DNP, its pull-up fitted), 4.7k to
    +5V, onto CAM_FRAME_EYE_FIB/CAM_FRAME_BEH_FIB for U14: dark reads idle, HIGH;
  * the eye-box barcode transmitter (U100) from BARCODE_EYE_BUF (U74 channel 4);
  * the Juicer: the reward transmitter (U101) from RWD_DLVR_FIB (U10 channel 3), its anode
    fed through a load switch (U104 TPS22918) that a rail monitor (U102 LM339B, U103 LM4040
    2.048 V, U105 TLV803E) holds off at every level of +5V, +5V_FIB and +3V3 under its valid
    level (fix round 1, ruling 160 (j)); the witness receiver (U96) onto RWD_WIT_CLAMP; the
    status receiver (U97, 2.2k to +3V3) onto JUICER_STATUS, which U7 (taskpc-digital) buffers
    to the CM5's GPIO19 (Task 5b item 1; U99, J61, Q7, Q8, R336-R338, U106, U107, C233 and
    C234, its former USB adapter, are burned).

Task 5's refs start at TASK5_REF_START, past every maximum after Task 4 (inside
`Sch.ref_window`), so no survivor moves and no removed ref (U76, J6, R203, R209-R220, R264,
D45, D46, C159, C160; since fix round 1 also Q5, Q6, R334, R335, C238, C239, D54) is reused.

Every part's supply is +5V_FIB, or +3V3_FIB from U79 (or +-12 V for the analog halves of the
DACs and the audio front end, AMD2 section 8). +5V_FIB comes from its own fused branch on
power.kicad_sch (P5_RAW -> F6 -> Q9; Task 6, ruling 161), which also carries its PWR_FLAG. The rulings are 159 (a) to (r) and 160 in
docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md.

Refdes: the sheet pins its own `ref_start` at the board-wide maxima measured from the netlist
on 2026-12-16 (C170, J59, L1, R279, U77, D49; no Q, Y or SW existed), so the first new parts
are C171, J60, L2, R280, U78, Q1, Y1 and SW1 and no survivor elsewhere moves. Fix round 2
appends the gate after every earlier part (R304-R309, C215-C222, U87-U90) and starts D at 50,
past comparators.kicad_sch's out-of-band D50, so its diodes are D51 and D52.

Task 5d (ruling 178): the lever's position and the button's three levels are two more hub DAC
channels on a third DAC81404 (U116, channels A and B; C and D spare, each closed on its own
SENSEP; since Task 5k the pulse and the breath) behind a third TMUX6234 (U117; channels 3 and 4 the same two,
SCDS442C p.27), selected by DAC_CS2 (GPIO25, its own 10k pull-up R359). The barcode reaches GPIO24
through U74 channel 5 (pi-interface), a 47 ohm and U108 channel 3 (BARCODE_MCU). Refs from
TASK5D_REF_START, past every board-wide maximum after Task 5c.
"""
from __future__ import annotations

from pathlib import Path

from kicad_sch import (
    Sch,
    find_root_uuid,
    find_sheet_instance_path,
    pin_pos,
    write_project_stub,
)

OUT = Path(__file__).resolve().parent.parent / "breakout" / "sheets"
BREAKOUT_ROOT_SCH = OUT.parent / "breakout.kicad_sch"
SHEETFILE = "sheets/booth-fiber.kicad_sch"   # as gen_breakout.py's SHEET_NAMES spells it

REF_START = {"#PWR": 12, "C": 170, "R": 279, "U": 77, "J": 59, "L": 1, "D": 50,
             "Q": 0, "Y": 0, "SW": 0}

# ---------------------------------------------------------------------------
# Footprints
# ---------------------------------------------------------------------------
FP_R = "Resistor_SMD:R_0603_1608Metric"
FP_R2010 = "Resistor_SMD:R_2010_5025Metric"
FP_C = "Capacitor_SMD:C_0603_1608Metric"
FP_C_BULK = "Capacitor_SMD:C_0805_2012Metric"
FP_SOIC14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"
FP_SOT223 = "Package_TO_SOT_SMD:SOT-223-3_TabPin2"
FP_SOT23 = "Package_TO_SOT_SMD:SOT-23"
FP_SOIC16 = "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm"
FP_TSSOP20 = "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm"
# TI's own PW land pattern, as U75 (the same SN74AHCT540PW, opto-intan) and every 74x541 use.
FP_TSSOP20_TI = "Package_SO:Texas_PW0020A_TSSOP-20_4.4x6.5mm_P0.65mm"
FP_QFN60 = "Package_DFN_QFN:QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm"
FP_DAC = "Package_DFN_QFN:Texas_RHB0032E_VQFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm"
FP_PCM = "Package_SO:TSSOP-14_4.4x5mm_P0.65mm"
FP_XTAL = "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm"
FP_L = "Inductor_SMD:L_Murata_DFE201610P"     # 2.0 x 1.6 mm, the AOTA-B201610's case (ruling 159 (k))
FP_SW = "Button_Switch_SMD:SW_SPST_B3U-1000P"
FP_SWD = "Connector_JST:JST_SH_SM03B-SRSS-TB_1x03-1MP_P1.00mm_Horizontal"
FP_ST_TX = "wl-sync:HFBR_ST_Tx"
FP_ST_RX = "wl-sync:HFBR_ST_Rx"
# Task 5b item 3 (ruling 162 (d)): KiCad's own Versatile Link land pattern, checked against
# AV02-4369EN p.4 in check_footprint_geometry.py; and the SDR0302 drum L1 already uses.
FP_AFBR = "OptoDevice:Broadcom_AFBR-16xxZ_Horizontal"
FP_L0302 = "Inductor_SMD:L_Ferrocore_DLG-0302"

G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


# ---------------------------------------------------------------------------
# Nets
# ---------------------------------------------------------------------------
P5 = "+5V_FIB"
P3 = "+3V3_FIB"
P1V1 = "+1V1_FIB"
DGND, AGND = "DGND", "AGND"
# The sentinel gate (fix round 2, ruling 159 (r)): the LM4040's anode, its buffered copy, the select line.
SENT_REF, SENT = "SENT_REF", "SENT_N5V"
LINK_VALID = "LINK_VALID"

# The eight DAC channels, Task 2's labels (ruling 159 (c)): (ref index, channel) -> source.
DAC_CHANNELS = {
    0: ["A_MIC", "A_MIC2", "A_ACC", "A_JOY_X"],
    1: ["A_JOY_Y", "A_PD1", "A_PD2", "A_AMB"],
}
# Task 5d (ruling 178): the third DAC (U116) and its gate (U117), placed by _task5d. None would be a
# spare channel: on the DAC, OUT and SENSEP on their own net; on the gate, every pin on AGND.
# Task 5k (ruling 200): channels C and D, spares until then, carry the pulse and the breath.
DAC2_CHANNELS = ["A_LEVER", "A_BUTTON", "A_PULSE", "A_BREATH"]
# DAC81404 channel pins: (OUT, CCOMP, SENSEP, SENSEN), SLASEH2A p.3-4.
DAC_CH_PINS = {"A": ("1", "2", "3", "4"), "B": ("8", "7", "6", "5"),
               "C": ("17", "18", "19", "20"), "D": ("24", "23", "22", "21")}

# The MCU's GPIO map (ruling 159 (d)): GPIO -> net. RP2354A QFN-60 pin numbers come from the
# stock symbol (MCU_RaspberryPi:RP2354A); functions from the RP2350 datasheet p.541.
MCU_GPIO = {
    0: "HUB_TX", 1: "HUB_RX", 2: "SPK_TX",
    4: "I2C_SDA", 5: "I2C_SCL",                        # I2C0, target
    10: "AADC_BCLK", 11: "AADC_LRCK", 12: "AADC_DOUT",  # PIO I2S
    13: "AADC_SCKI",                                   # CLOCK GPOUT0
    16: "DAC_MISO",                                    # SPI0 RX: both DACs' SDO (fix round 3)
    17: "DAC_CS0", 18: "DAC_SCLK", 19: "DAC_MOSI",     # SPI0 CSn / SCK / TX
    20: "DAC_CS1", 21: "DAC_FAULT", 22: "DAC_LDAC",
    6: "MCU_HEARTBEAT",                                # the sentinel gate's heartbeat (fix round 2)
    # Task 5b items 2 and 6 (ruling 162 (c)): through U108 (SN74LVC541A on +3V3_FIB).
    3: "RWD_AVAIL_MCU",                                # reward available (RWD_TX_VOUT), read over I2C by the CM5
    # Task 5b item 4 (ruling 162 (e)): the spare fiber positions, all DNP; FT GPIOs (p.1335).
    9: "SPARE_VL_TX", 14: "SPARE_VL_RX", 15: "SPARE_ST_TX", 23: "SPARE_ST_RX",
    7: "PD1_EDGE_MCU", 8: "PD2_EDGE_MCU",              # the PD edge receivers' DATA (LOW = light)
    # Task 5d (ruling 178): the third DAC's SYNC, and the barcode through U108 channel 3.
    24: "BARCODE_MCU", 25: "DAC_CS2",
    # Task 5h (ruling 193): the reward path's alarm lines, ADC0-3, from resistor dividers on taskpc-digital
    # (R391-R400), under 0.5 V. Firmware reads these four by ADC only, no pull; nothing reads them yet.
    26: "MCU_LIT", 27: "MCU_LIT2", 28: "MCU_SEQ", 29: "MCU_LOCK",
}
MCU_GPIO_PIN = {0: "2", 1: "3", 2: "4", 3: "5", 4: "7", 5: "8", 6: "9", 7: "10", 8: "12",
                9: "13", 10: "14", 11: "15", 12: "16", 13: "17", 14: "18", 15: "19",
                16: "27", 17: "28", 18: "29", 19: "31", 20: "32", 21: "33", 22: "34",
                23: "35", 24: "36", 25: "37", 26: "40", 27: "41", 28: "42", 29: "43"}
MCU_FIXED = {
    "1": P3,          # IOVDD (pins 11, 20, 30, 38 and 45 are stacked on it)
    "6": P1V1,        # DVDD (23, 39 stacked)
    "44": P3,         # ADC_AVDD
    "46": "MCU_VREG_AVDD",
    "47": DGND,       # VREG_PGND
    "48": "MCU_VREG_LX",
    "49": P3,         # VREG_VIN
    "50": P1V1,       # VREG_FB
    "53": P3,         # USB_OTP_VDD
    "54": P3,         # QSPI_IOVDD: 3.3 V on an RP2354 (datasheet p.1342)
    "61": DGND,       # GND (exposed pad)
    "21": "MCU_XIN", "22": "MCU_XOUT",
    "24": "MCU_SWCLK", "25": "MCU_SWDIO", "26": "MCU_RUN",
    "60": "MCU_QSPI_SS",
}
MCU_NC = ["51", "52", "55", "56", "57", "58", "59"]    # USB D-/D+ and the QSPI data/clock (ruling 159 (k))
I2C_ADDRESS = 0x2A   # [rp2350] i2c_address_7bit; firmware sets it (ruling 159 (e))


# ---------------------------------------------------------------------------
# Placement helpers
# ---------------------------------------------------------------------------
def lbl(sch: Sch, x: float, y: float, pins: dict, num: str, net: str) -> None:
    px, py = pin_pos(x, y, pins[num])
    sch.label(net, px, py)


def nc(sch: Sch, x: float, y: float, pins: dict, num: str) -> None:
    px, py = pin_pos(x, y, pins[num])
    sch.no_connect(px, py)


def two_pin(sch: Sch, lib: str, sym: str, prefix: str, value: str, x: float, y: float,
            net1: str, net2: str, footprint: str, ref: str | None = None, dnp: bool = False) -> str:
    ref = ref or sch.next_ref(prefix)
    pins = sch.place(lib, sym, ref, value, x, y, footprint=footprint, dnp=dnp)
    lbl(sch, x, y, pins, "1", net1)
    lbl(sch, x, y, pins, "2", net2)
    return ref


def notes(sch: Sch, lines: list[str], x: float, y: float) -> None:
    for i, line in enumerate(lines):
        sch.text(line, GRID(x), GRID(y + 2.54 * i))


class Row:
    """Two-pin parts in a horizontal row, 7.62 mm apart: no two pin ends can meet."""

    def __init__(self, x: float, y: float, dx: float = 7.62):
        self.x, self.y, self.dx = GRID(x), GRID(y), dx

    def next(self) -> tuple[float, float]:
        x = self.x
        self.x = GRID(self.x + self.dx)
        return x, self.y


def R(sch, row, value, n1, n2, fp=FP_R, ref=None, dnp=False):
    x, y = row.next()
    return two_pin(sch, "Device", "R", "R", value, x, y, n1, n2, fp, ref=ref, dnp=dnp)


def C(sch, row, value, n1, n2, fp=FP_C):
    x, y = row.next()
    return two_pin(sch, "Device", "C", "C", value, x, y, n1, n2, fp)


# ---------------------------------------------------------------------------
# The single-line ST blocks (Task 5 places these again)
# ---------------------------------------------------------------------------
def st_transmitter(sch: Sch, x: float, y: float, ref: str, in_net: str, r_ref: str, r_value: str,
                   *, vcc: str = P5, gnd: str = DGND, gate_pulldown: str = "100k",
                   enables: tuple[str, ...] = (), dnp: bool = False) -> list[str]:
    """An HFBR-1414TZ at (x, y) lit by `in_net` (ruling 159 (h); [hfbr_1414tz]).

    vcc -> r_ref (r_value) -> anode (pins 2, 6, 7; net `{ref}_A`); cathode (pin 3, `{ref}_K`)
    -> an AO3400A's drain, source to gnd, gate on `in_net` with `gate_pulldown` to gnd. The
    LED is dark when `in_net` is low, when the driver of `in_net` is unpowered, and when vcc
    is off. The pull-down is mandatory (fix round 1, ruling 159 (h)): Task 5 drives the
    Juicer's reward LED with this block, which must stay dark while its driver is unpowered. Port pins 1, 4, 5 and 8 go to gnd (AV02-0176EN p.4: conductive on the C/M options;
    ruling 159 (m)). The MOSFET and the pull-down take the next Q and R refs.

    `enables` (Task 5, ruling 160): one more AO3400A per net, in series below the switch
    (drain on the one above, source on the next; the last source on gnd), each gated by its
    net. The LED then lights only while the switch AND every enable conduct. They take the
    next Q refs, in order. Returns the Q refs, the switch first.

    `dnp` (Task 5b item 4): the transmitter, its resistor, MOSFET(s) and pull-down all unfitted,
    a spare position wired as the fitted ones are."""
    if not gate_pulldown:    # before anything is placed, so a refused call leaves the sheet alone
        raise ValueError(f"{ref}: st_transmitter's gate pull-down is mandatory (ruling 159 (h))")
    x, y = GRID(x), GRID(y)
    pins = sch.place("wl-sync", "HFBR-1414TZ", ref, "HFBR-1414TZ", x, y, footprint=FP_ST_TX, dnp=dnp)
    for num in ("2", "6", "7"):
        lbl(sch, x, y, pins, num, f"{ref}_A")
    lbl(sch, x, y, pins, "3", f"{ref}_K")
    for num in ("1", "4", "5", "8"):
        lbl(sch, x, y, pins, num, gnd)
    rx, ry = GRID(x - 22.86), GRID(y - 15.24)
    two_pin(sch, "Device", "R", "R", r_value, rx, ry, vcc, f"{ref}_A", FP_R2010, ref=r_ref, dnp=dnp)
    qx, qy = GRID(x - 22.86), GRID(y + 12.7)
    q = sch.next_ref("Q")
    qp = sch.place("Transistor_FET", "Q_NMOS_GSD", q, "AO3400A", qx, qy, footprint=FP_SOT23, dnp=dnp)
    lbl(sch, qx, qy, qp, "1", in_net)
    lbl(sch, qx, qy, qp, "3", f"{ref}_K")
    below = [f"{ref}_S{i + 1}" for i in range(len(enables))] + [gnd]
    lbl(sch, qx, qy, qp, "2", below[0])
    two_pin(sch, "Device", "R", "R", gate_pulldown, GRID(qx - 12.7), GRID(qy + 2.54),
            in_net, gnd, FP_R, dnp=dnp)
    qs = [q]
    for i, en in enumerate(enables):
        ex, ey = qx, GRID(qy + 12.7 * (i + 1))
        qe = sch.next_ref("Q")
        ep = sch.place("Transistor_FET", "Q_NMOS_GSD", qe, "AO3400A", ex, ey, footprint=FP_SOT23, dnp=dnp)
        lbl(sch, ex, ey, ep, "1", en)
        lbl(sch, ex, ey, ep, "3", below[i])
        lbl(sch, ex, ey, ep, "2", below[i + 1])
        qs.append(qe)
    return qs


def st_receiver(sch: Sch, x: float, y: float, ref: str, out_net: str, pullup_ref: str | None,
                pullup_value: str | None, pullup_rail: str | None, *, vcc: str = P5,
                gnd: str = DGND, external_pullup: bool = False, dnp: bool = False) -> None:
    """An HFBR-2412TZ at (x, y) driving `out_net` (ruling 159 (i); [hfbr_2412tz]).

    VCC (pin 2) on vcc with 100 nF to COMMON (pins 3 and 7, on gnd); DATA (pin 6, open
    collector) on `out_net` with a pull-up to `pullup_rail`. `pullup_ref=None` leaves the
    pull-up position unfitted (a DNP resistor on the next R ref, value `pullup_value` or
    "DNP"), for a line whose far end already pulls up (Task 5's Juicer gate). Port pins 1,
    4, 5 and 8 go to gnd.

    Task 5 (ruling 160): `external_pullup=True` places no pull-up position at all, for a
    line whose pull-up is another sheet's part (the witness: R265 on taskpc-digital).
    `dnp=True` leaves the receiver and its 100 nF unfitted (a reserved position); the
    pull-up stays fitted, so the line reads its dark level."""
    x, y = GRID(x), GRID(y)
    pins = sch.place("wl-sync", "HFBR-2412TZ", ref, "HFBR-2412TZ", x, y, footprint=FP_ST_RX, dnp=dnp)
    lbl(sch, x, y, pins, "2", vcc)
    for num in ("3", "7"):
        lbl(sch, x, y, pins, num, gnd)
    lbl(sch, x, y, pins, "6", out_net)
    for num in ("1", "4", "5", "8"):
        lbl(sch, x, y, pins, num, gnd)
    two_pin(sch, "Device", "C", "C", "100nF", GRID(x - 22.86), GRID(y - 15.24), vcc, gnd, FP_C, dnp=dnp)
    if external_pullup:
        return
    if pullup_ref is None:
        two_pin(sch, "Device", "R", "R", pullup_value or "DNP", GRID(x - 22.86), GRID(y + 12.7),
                out_net, pullup_rail, FP_R, dnp=True)
    else:
        two_pin(sch, "Device", "R", "R", pullup_value, GRID(x - 22.86), GRID(y + 12.7),
                out_net, pullup_rail, FP_R, ref=pullup_ref)


# ---------------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------------
def _mcu(sch: Sch, refs: dict) -> None:
    x, y = GRID(330.2), GRID(190.5)
    u = sch.next_ref("U")
    refs["mcu"] = u
    pins = sch.place("MCU_RaspberryPi", "RP2354A", u, "RP2354A", x, y, footprint=FP_QFN60)
    for num, net in MCU_FIXED.items():
        lbl(sch, x, y, pins, num, net)
    for num in MCU_NC:
        nc(sch, x, y, pins, num)
    for gpio, num in MCU_GPIO_PIN.items():
        if gpio in MCU_GPIO:
            lbl(sch, x, y, pins, num, MCU_GPIO[gpio])
        else:
            nc(sch, x, y, pins, num)

    # The 3.3 V regulator for the branch (ruling 159 (f)).
    ux, uy = GRID(76.2), GRID(50.8)
    ldo = sch.next_ref("U")
    refs["ldo"] = ldo
    lp = sch.place("Regulator_Linear", "LD1117S33TR_SOT223", ldo, "LD1117S33TR_SOT223", ux, uy,
                   footprint=FP_SOT223)
    for num, net in {"3": P5, "1": DGND, "2": P3}.items():
        lbl(sch, ux, uy, lp, num, net)
    row = Row(101.6, 50.8)
    refs["ldo_caps"] = [C(sch, row, "10uF", P5, DGND, FP_C_BULK),
                        C(sch, row, "10uF", P3, DGND, FP_C_BULK),
                        C(sch, row, "100nF", P3, DGND)]

    # Decoupling, one 100 nF per power pin (guide p.9): IOVDD x6, DVDD x3, ADC_AVDD x1, and
    # USB_OTP_VDD with QSPI_IOVDD sharing one, as the guide's own layout does.
    row = Row(254.0, 106.68)
    refs["mcu_decoupling"] = ([C(sch, row, "100nF", P3, DGND) for _ in range(6)]
                              + [C(sch, row, "100nF", P1V1, DGND) for _ in range(3)]
                              + [C(sch, row, "100nF", P3, DGND) for _ in range(2)])
    # The core regulator (guide p.6-8): 4.7 uF on VREG_VIN, on the 1.1 V output and on
    # VREG_AVDD, 33 ohm into VREG_AVDD, and the 3.3 uH inductor from VREG_LX to the output.
    row = Row(254.0, 132.08)
    refs["vreg"] = [C(sch, row, "4.7uF", P3, DGND, FP_C_BULK),
                    C(sch, row, "4.7uF", P1V1, DGND, FP_C_BULK),
                    C(sch, row, "4.7uF", "MCU_VREG_AVDD", DGND, FP_C_BULK),
                    R(sch, row, "33", P3, "MCU_VREG_AVDD")]
    lx, ly = row.next()
    l_ref = sch.next_ref("L")
    lpins = sch.place("Device", "L", l_ref, "3.3uH", lx, ly, footprint=FP_L)
    lbl(sch, lx, ly, lpins, "1", "MCU_VREG_LX")
    lbl(sch, lx, ly, lpins, "2", P1V1)
    refs["inductor"] = l_ref

    # Crystal (guide p.14): ABM8-272-T3, two 15 pF, 1 k in series with XOUT.
    yx, yy = GRID(254.0), GRID(266.7)
    y_ref = sch.next_ref("Y")
    yp = sch.place("Device", "Crystal_GND24", y_ref, "ABM8-272-T3", yx, yy, footprint=FP_XTAL)
    lbl(sch, yx, yy, yp, "1", "MCU_XIN")
    lbl(sch, yx, yy, yp, "3", "MCU_XOSC")
    lbl(sch, yx, yy, yp, "2", DGND)
    row = Row(271.78, 266.7)
    refs["crystal"] = [y_ref, C(sch, row, "15pF C0G", "MCU_XIN", DGND),
                       C(sch, row, "15pF C0G", "MCU_XOSC", DGND),
                       R(sch, row, "1k", "MCU_XOUT", "MCU_XOSC")]

    # Boot, reset, debug (guide p.11-12, p.18; datasheet p.18).
    row = Row(254.0, 297.18)
    refs["bootsel_r"] = R(sch, row, "1k", "MCU_QSPI_SS", "MCU_BOOTSEL")
    sx, sy = row.next()
    sw = sch.next_ref("SW")
    swp = sch.place("Switch", "SW_Push", sw, "B3U-1000P", GRID(sx + 5.08), sy, footprint=FP_SW)
    lbl(sch, GRID(sx + 5.08), sy, swp, "1", "MCU_BOOTSEL")
    lbl(sch, GRID(sx + 5.08), sy, swp, "2", DGND)
    refs["bootsel"] = sw
    row.next()
    row.next()
    refs["run_pullup"] = R(sch, row, "10k", "MCU_RUN", P3)
    jx, jy = row.next()
    jx = GRID(jx + 10.16)
    j = sch.next_ref("J")
    jp = sch.place("Connector_Generic", "Conn_01x03", j, "SM03B-SRSS-TB", jx, jy, footprint=FP_SWD)
    lbl(sch, jx, jy, jp, "1", "MCU_SWCLK")
    lbl(sch, jx, jy, jp, "2", DGND)
    lbl(sch, jx, jy, jp, "3", "MCU_SWDIO")
    refs["swd"] = j

    notes(sch, ['MCU (U78, RP2354A): hub link HUB_TX GPIO0 / HUB_RX GPIO1, speaker SPK_TX GPIO2 (PIO);',
          'I2C0 target on GPIO4 SDA / GPIO5 SCL, address 0x2A (ruling 159 (e)); DAC SPI0 on',
          'GPIO16-19 (RX: both SDOs) + CS1 GPIO20, FAULT GPIO21, LDAC GPIO22; PCM1808 I2S on GPIO10-12, SCKI on',
          'GPIO13 (GPOUT0). Firmware obligations: ruling 159 (a), (o).',
          'GPIO26-29 (ADC0-3): the reward path alarm lines MCU_LIT, MCU_LIT2, MCU_SEQ, MCU_LOCK, dividers on',
          'taskpc-digital (Task 5h, ruling 193). By ADC only: they stay under 0.5 V, always a digital low. Input',
          'buffer and pulls off, never outputs. Nothing reads them yet.'],
          GRID(254.0), GRID(330.2))


# Fix round 4 (ruling 159 (o)): explicit refs, past comparators.kicad_sch's out-of-band R310-R313.
DAC_MISO_PULLUP = ("R314", "18k")
DAC_CS_PULLUPS = (("R315", "10k"), ("R316", "10k"))


def _dacs(sch: Sch, refs: dict) -> None:
    refs["dac"] = []
    for i, srcs in DAC_CHANNELS.items():
        _dac(sch, refs, i, srcs)
    _dacs_shared(sch, refs)


def _dac(sch: Sch, refs: dict, i: int, srcs: list, at: tuple[float, float] | None = None,
         dvdd: str = P5) -> str:
    """One DAC81404 at slot i: channel k drives srcs[k] (None: a spare); DVDD (pin 30) on dvdd,
    with its decoupler. Returns its ref."""
    x, y = (GRID(at[0]), GRID(at[1])) if at else (GRID(520.7), GRID(76.2 + i * 101.6))
    u = sch.next_ref("U")
    refs["dac"].append(u)
    pins = sch.place("wl-sync", "DAC81404", u, "DAC81404RHBT", x, y, footprint=FP_DAC)
    fixed = {
        "10": "DAC_SCLK", "11": "DAC_MOSI", "12": f"DAC_CS{i}", "13": "DAC_LDAC",
        "16": P3, "32": "DAC_RST_N", "31": "DAC_FAULT",
        "15": P3, "30": dvdd, "14": DGND,
        "28": "+12V", "27": "-12V", "26": f"DAC{i}_REFIO", "25": AGND, "29": AGND, "33": AGND,
    }
    for num, net in fixed.items():
        lbl(sch, x, y, pins, num, net)
    # SDO (fix round 3, ruling 159 (o)): both DACs on DAC_MISO, SPI0 RX. Separate SYNCs, and
    # SDO is Hi-Z while SYNC is high (SLASEH2A p.31, 8.5.1; tSDOZ <= 20 ns, p.15), so the two
    # never drive at once; SDO-EN is 1 from reset (p.36), so a DAC the POR has reset still
    # answers, and its SPICONFIG and DACPWDWN read back at their reset values. Fix round 4:
    # DAC_MISO has its own pull-up and each SYNC its own (DAC_MISO_PULLUP, DAC_CS_PULLUPS).
    lbl(sch, x, y, pins, "9", "DAC_MISO")
    for (ch, (out, ccomp, sensep, sensen)), src in zip(DAC_CH_PINS.items(), srcs):
        # Task 5d: a spare channel (src None) closes its loop at the part on its own net.
        onet = f"{src}_DACO" if src else f"DAC{i}_{ch}_SPARE"
        lbl(sch, x, y, pins, out, onet)      # to the gate's SxA (fix round 2)
        lbl(sch, x, y, pins, sensep, onet)
        lbl(sch, x, y, pins, sensen, AGND)
        nc(sch, x, y, pins, ccomp)              # CCOMPx floating: loads under 2 nF (p.8)
    row = Row(x - 38.1, y + 33.02)
    refs.setdefault("dac_caps", []).extend([
        C(sch, row, "100nF", "+12V", AGND),
        C(sch, row, "100nF", AGND, "-12V"),
        # Task 9 fix round 2 (ruling 179 (b)): DVDD's 100 nF returns to AGND, the pin's own
        # ground (pin 29 beside it, the exposed pad 33), as U82's VCC does: on the board it
        # stands beside pins 29/30 on the package's AGND side; a DGND return there would
        # close its loop through NT1 and decouple nothing.
        C(sch, row, "100nF", dvdd, AGND),
        C(sch, row, "100nF", P3, DGND),
        C(sch, row, "150nF", f"DAC{i}_REFIO", AGND),
    ])
    return u


def _dacs_shared(sch: Sch, refs: dict) -> None:
    row = Row(436.88, 256.54)
    refs["dac_bulk"] = [C(sch, row, "10uF", "+12V", AGND, FP_C_BULK),
                        C(sch, row, "10uF", AGND, "-12V", FP_C_BULK)]
    refs["dac_pullups"] = [R(sch, row, "10k", "DAC_RST_N", P3), R(sch, row, "10k", "DAC_FAULT", P3)]
    # Fix round 4 (ruling 159 (o); [hub_dac] miso_pullup_*, cs_pullup_*), out of band after R313:
    # DAC_MISO's pull-up, so an SDO that is not driving (a DAC in its POR delay, or unpowered)
    # reads all ones, DEV-PWDWN = 1, even against the RP2350 pad's reset pull-down; and a pull-up
    # on each SYNC, so through MCU reset, RUN low, BOOTSEL and an SWD halt (pads reset to input
    # with the pull-down on, RP2350 datasheet p.713) both SYNCs read high: no SDO drives the
    # shared line and no stray frame is clocked in.
    ref, value = DAC_MISO_PULLUP
    refs["dac_miso_pullup"] = R(sch, row, value, "DAC_MISO", P3, ref=ref)
    refs["dac_cs_pullups"] = [R(sch, row, value, f"DAC_CS{i}", P3, ref=ref)
                              for i, (ref, value) in enumerate(DAC_CS_PULLUPS)]
    notes(sch, ['Hub DACs (U80, U81, DAC81404, +-5 V range, internal reference). Remote sense at the',
          'part: SENSEPx on OUTx, SENSENx on AGND. Each output reaches its <src>_DAC through the',
          'sentinel gate (U88, U89); the MCU also writes -5.0 V on link loss (ruling 159 (a), (r)).'],
          GRID(436.88), GRID(281.94))


def _audio(sch: Sch, refs: dict) -> None:
    # The attenuating difference amplifier, one per channel (ruling 159 (g); [audio_adc]).
    ax, ay = GRID(76.2), GRID(406.4)
    u_adc = sch.next_ref("U")
    u_amp = sch.next_ref("U")
    refs["aadc_amp"], refs["aadc"] = u_amp, u_adc
    units = {1: ("1", "3", "2", "L", "AO_L_TPC"), 2: ("7", "5", "6", "R", "AO_R_TPC")}
    for unit, (o, p, n, side, src) in units.items():
        ux = GRID(ax + (unit - 1) * 76.2)
        pins = sch.place("Amplifier_Operational", "OPA4197xD", u_amp, "OPA4192IDR", ux, ay,
                         unit=unit, footprint=FP_SOIC14)
        lbl(sch, ux, ay, pins, p, f"AADC_{side}_P")
        lbl(sch, ux, ay, pins, n, f"AADC_{side}_N")
        lbl(sch, ux, ay, pins, o, f"AADC_{side}_AMP")
        row = Row(ux - 7.62, ay + 25.4)
        refs.setdefault("aadc_net", []).extend([
            R(sch, row, "100k 0.1%", src, f"AADC_{side}_P"),
            R(sch, row, "13.3k 0.1%", f"AADC_{side}_P", AGND),
            R(sch, row, "100k 0.1%", "AO_GND_TPC", f"AADC_{side}_N"),
            R(sch, row, "13.3k 0.1%", f"AADC_{side}_N", f"AADC_{side}_AMP"),
            R(sch, row, "1k", f"AADC_{side}_AMP", f"AADC_{side}_F"),
            C(sch, row, "1nF C0G", f"AADC_{side}_F", AGND),
            C(sch, row, "1uF", f"AADC_{side}_F", f"AADC_VIN{side}"),
        ])
    # Unit 3 buffers the gate's -5.0 V reference (fix round 2, ruling 159 (r)); unit 4 is tied off.
    for unit, (o, p, n), (p_net, fb_net) in ((3, ("8", "10", "9"), (SENT_REF, SENT)),
                                             (4, ("14", "12", "13"), (AGND, "AADC_SPARE4_FB"))):
        ux = GRID(ax + (unit - 1) * 76.2)
        pins = sch.place("Amplifier_Operational", "OPA4197xD", u_amp, "OPA4192IDR", ux, ay,
                         unit=unit, footprint=FP_SOIC14)
        lbl(sch, ux, ay, pins, p, p_net)
        lbl(sch, ux, ay, pins, n, fb_net)
        lbl(sch, ux, ay, pins, o, fb_net)
    px = GRID(ax + 4 * 76.2)
    pp = sch.place("Amplifier_Operational", "OPA4197xD", u_amp, "OPA4192IDR", px, ay,
                   unit=5, footprint=FP_SOIC14)
    lbl(sch, px, ay, pp, "4", "+12V")
    lbl(sch, px, ay, pp, "11", "-12V")
    row = Row(px + 12.7, ay)
    refs["aadc_amp_caps"] = [C(sch, row, "100nF", "+12V", AGND), C(sch, row, "100nF", AGND, "-12V")]

    # The ADC (TI SLES177B; ruling 159 (g)).
    x, y = GRID(457.2), GRID(406.4)
    pins = sch.place("wl-sync", "PCM1808", u_adc, "PCM1808PW", x, y, footprint=FP_PCM)
    for num, net in {"13": "AADC_VINL", "14": "AADC_VINR", "1": "AADC_VREF", "2": AGND,
                     "3": P5, "4": P3, "5": DGND, "6": "AADC_SCKI", "7": "AADC_LRCK",
                     "8": "AADC_BCLK", "9": "AADC_DOUT", "10": "AADC_MD0", "11": "AADC_MD1",
                     "12": "AADC_FMT"}.items():
        lbl(sch, x, y, pins, num, net)
    row = Row(x - 38.1, y + 33.02)
    refs["aadc_caps"] = [C(sch, row, "100nF", "AADC_VREF", AGND),
                         C(sch, row, "10uF", "AADC_VREF", AGND, FP_C_BULK),
                         C(sch, row, "100nF", P5, AGND),
                         C(sch, row, "10uF", P5, AGND, FP_C_BULK),
                         C(sch, row, "100nF", P3, DGND),
                         C(sch, row, "10uF", P3, DGND, FP_C_BULK)]
    refs["aadc_mode"] = [R(sch, row, "10k", f"AADC_{m}", DGND) for m in ("MD0", "MD1", "FMT")]
    notes(sch, ['Audio ADC (U82, PCM1808, slave, I2S 24-bit) on task-PC AO 0 (left) and AO 1 (right)',
          'against AO_GND_TPC: difference amplifier gain 13.3k/100k, 1k + 1nF anti-alias,',
          '1 uF coupling (ruling 159 (g)).'],
          GRID(76.2), GRID(469.9))


# The HFBR-1414TZ drive resistor (fix round 1, ruling 159 (h)): 43 ohm keeps IF >= 60 mA, where
# every guaranteed output-power row and the 8.0 dB OPB are specified, at the worst corner.
LED_DRIVE_OHMS = "43"
# The reward LED's resistor (Task 6, ruling 161 (m), 2026-12-19): 39 ohm, so that IF >= 60 mA down
# to +5V_FIB's valid level, 4.57 V, which a 5.0 V +-2 % supply needs ([reward_tx]); up to 94.8 mA
# at 5.10 V, under the HFBR-1414TZ's 100 mA absolute maximum.
REWARD_DRIVE_OHMS = "39"


def _links(sch: Sch, refs: dict) -> None:
    # Task 5b item 3 (ruling 162 (d)): the hub link's HFBR parts are gone, their refs burned where
    # they were minted -- the Tx U84 with its 43 ohm R299, AO3400A Q1 and 100k R300; the Rx U86
    # with its 470 ohm R303 and 100 nF C214. The AFBR pair takes their places on the sheet
    # (_task5b_hub_link), with Task 5b refs.
    sch.burn_refs({"U": 1, "R": 2, "Q": 1})
    refs["spk_tx"] = sch.next_ref("U")
    st_transmitter(sch, 76.2, 228.6, refs["spk_tx"], "SPK_TX", sch.next_ref("R"), LED_DRIVE_OHMS)
    sch.burn_refs({"U": 1, "R": 1, "C": 1})
    notes(sch, ['Speaker link (SPK_TX): HFBR-1414TZ at 61-89 mA (43 ohm), ruling 159 (h).',
                'Hub link: AFBR-1624Z / AFBR-2624Z since Task 5b (ruling 162 (d)), above.'],
          GRID(38.1), GRID(340.36))


# ---------------------------------------------------------------------------
# The hardware sentinel gate (fix round 2, ruling 159 (r))
# ---------------------------------------------------------------------------
# TMUX6234 (TI SCDS442C Table 4-1, p.3): channel -> (SxA, SxB, Dx). SxA is selected with SELx
# high, SxB with SELx low, floating or unpowered (Table 7-1 and 7.4, p.27).
TMUX_CH = {1: ("2", "4", "3"), 2: ("9", "7", "8"), 3: ("12", "14", "13"), 4: ("19", "17", "18")}
TMUX_SEL = {1: "1", 2: "10", 3: "11", 4: "20"}
TMUX_FIXED = {"15": AGND, "16": "+12V", "5": "-12V", "6": AGND}     # EN, VDD, VSS, GND
# 74HCT123 timing (Nexperia 74HC_HCT123 Rev. 10, p.10 note 2: tW = K x REXT x CEXT, CEXT > 10 nF).
GATE_REXT, GATE_CEXT = "220k", "22nF C0G"       # CEXT in 0805: C0G 22 nF is not stocked in 0603 (ruling 192 (i))


def _gate_switch(sch: Sch, refs: dict, i: int, srcs: list, at: tuple[float, float] | None = None) -> str:
    """One TMUX6234 of the gate: channel k carries srcs[k]; a None channel is unused, every one
    of its pins on GND (AGND), as SCDS442C p.27, 7.4 asks (Task 5d)."""
    x, y = (GRID(at[0]), GRID(at[1])) if at else (GRID(660.4), GRID(76.2 + i * 101.6))
    u = sch.next_ref("U")
    refs["gate_sw"].append(u)
    pins = sch.place("wl-sync", "TMUX6234", u, "TMUX6234PWR", x, y, footprint=FP_TSSOP20)
    for ch, src in zip(TMUX_CH, srcs):
        a, b, d = TMUX_CH[ch]
        if src is None:
            for num in (a, b, d, TMUX_SEL[ch]):
                lbl(sch, x, y, pins, num, AGND)
            continue
        lbl(sch, x, y, pins, a, f"{src}_DACO")
        lbl(sch, x, y, pins, b, SENT)
        lbl(sch, x, y, pins, d, f"{src}_DAC")
        lbl(sch, x, y, pins, TMUX_SEL[ch], LINK_VALID)
    for num, net in TMUX_FIXED.items():
        lbl(sch, x, y, pins, num, net)
    row = Row(x - 7.62, y + 33.02)
    refs["gate_sw_caps"] += [C(sch, row, "100nF", "+12V", AGND), C(sch, row, "100nF", AGND, "-12V")]
    return u


def _gate(sch: Sch, refs: dict) -> None:
    """Each <src>_DAC is the D of a TMUX6234 channel: SxA is the DAC's output, SxB a -5.0 V
    reference (LM4040 A grade, 5.0 V, buffered by U83 unit 3). SELx is LINK_VALID, the AND of
    two 74HCT123 one-shots, one retriggered by HUB_RX activity and one by the MCU's heartbeat.
    With either quiet for one pulse width, or the logic unpowered, every channel reads the
    reference, whatever the DACs or the MCU are doing."""
    # The reference: cathode on AGND, anode at -5.0 V, biased from -12V (SNOS633N p.3, p.26).
    rx, ry = GRID(660.4), GRID(304.8)
    u = sch.next_ref("U")
    refs["sent_ref"] = u
    pins = sch.place("Reference_Voltage", "LM4040DBZ-5", u, "LM4040AIM3X-5.0/NOPB", rx, ry, footprint=FP_SOT23)
    lbl(sch, rx, ry, pins, "1", AGND)
    lbl(sch, rx, ry, pins, "2", SENT_REF)
    nc(sch, rx, ry, pins, "3")                  # "must float or connect to pin 2" (Table 4-1)
    row = Row(rx + 15.24, ry)
    refs["sent_bias"] = R(sch, row, "10k", SENT_REF, "-12V")

    # The switches.
    refs["gate_sw"], refs["gate_sw_caps"] = [], []
    for i, srcs in DAC_CHANNELS.items():
        _gate_switch(sch, refs, i, srcs)

    # The one-shots: unit 1 on HUB_RX, unit 2 on the heartbeat. A low, B the trigger (rising
    # edge), RD on an RC (p.15, Fig 14), CEXT pins on GND with CEXT from REXT/CEXT to GND (p.15,
    # Fig 13). nRD's rise is itself a trigger with nA low and nB high (Table 3). Since Task 5b
    # item 3 HUB_RX is LOW while the fiber is dark (the AFBR-2624Z, AV02-4369EN p.10 note 10), so
    # unit 1 fires at power-up only if the hub's light (idle is lit) is already there; either way
    # LINK_VALID needs unit 2 as well. Unit 2 does not fire, because MCU_HEARTBEAT is held low
    # (R309, and the firmware from reset until the link is served and the DACs are verified,
    # ruling 159 (o)), and LINK_VALID needs both.
    ox, oy = GRID(762.0), GRID(304.8)
    u = sch.next_ref("U")
    refs["gate_oneshot"] = u
    units = {1: ("1", "2", "3", "4", "13", "14", "15", "HUB_RX", "LINK_Q_HUB", "LINK_RC_HUB"),
             2: ("9", "10", "11", "12", "5", "6", "7", "MCU_HEARTBEAT", "LINK_Q_HB", "LINK_RC_HB")}
    for unit, (a, b, rd, qn, q, cext, rcext, trig, q_net, rc_net) in units.items():
        uy = GRID(oy + (unit - 1) * 38.1)
        pins = sch.place("74xx", "74HCT123", u, "74HCT123D", ox, uy, unit=unit, footprint=FP_SOIC16)
        for num, net in {a: DGND, b: trig, rd: "LINK_POR", q: q_net, cext: DGND, rcext: rc_net}.items():
            lbl(sch, ox, uy, pins, num, net)
        nc(sch, ox, uy, pins, qn)
    pp = sch.place("74xx", "74HCT123", u, "74HCT123D", GRID(ox + 25.4), GRID(oy + 76.2), unit=3, footprint=FP_SOIC16)
    lbl(sch, GRID(ox + 25.4), GRID(oy + 76.2), pp, "8", DGND)
    lbl(sch, GRID(ox + 25.4), GRID(oy + 76.2), pp, "16", P5)
    row = Row(ox - 15.24, oy + 99.06)
    refs["gate_oneshot_cap"] = C(sch, row, "100nF", P5, DGND)
    refs["gate_timing"] = [R(sch, row, GATE_REXT, P5, "LINK_RC_HUB"), C(sch, row, GATE_CEXT, "LINK_RC_HUB", DGND, FP_C_BULK),
                           R(sch, row, GATE_REXT, P5, "LINK_RC_HB"), C(sch, row, GATE_CEXT, "LINK_RC_HB", DGND, FP_C_BULK)]
    refs["gate_por"] = [R(sch, row, "100k", P5, "LINK_POR"), C(sch, row, "100nF", "LINK_POR", DGND)]

    # The AND: one BAT54S section per one-shot, anode on LINK_VALID, cathode on Q, and a
    # pull-up; either Q low pulls LINK_VALID low.
    refs["gate_pullup"] = R(sch, row, "47k", P5, LINK_VALID)
    refs["gate_and"] = []
    for i, q_net in enumerate(("LINK_Q_HUB", "LINK_Q_HB")):
        dx, dy = GRID(ox + 25.4 + i * 12.7), GRID(oy + 130.81)
        d = sch.next_ref("D")
        refs["gate_and"].append(d)
        dp = sch.place("Diode", "BAT54S", d, "BAT54S", dx, dy, footprint=FP_SOT23)
        lbl(sch, dx, dy, dp, "1", LINK_VALID)
        lbl(sch, dx, dy, dp, "3", q_net)
        nc(sch, dx, dy, dp, "2")
    # The heartbeat is low while the MCU is in reset or booting.
    refs["gate_hb_pulldown"] = R(sch, row, "100k", "MCU_HEARTBEAT", DGND)
    notes(sch, ['Sentinel gate (ruling 159 (r)): each <src>_DAC is a TMUX6234 D (U88, U89). SELx = LINK_VALID:',
          'high selects the DAC (SxA); low, floating or unpowered selects SENT_N5V (SxB), -5.0 V from',
          'U87 (LM4040 A grade) buffered by U83 unit 3. LINK_VALID is the AND (D51, D52, 47k) of two',
          '74HCT123 one-shots (U90): HUB_RX edges and the MCU heartbeat (GPIO6), 220k / 22 nF each.'],
          GRID(635.0), GRID(469.9))


# ---------------------------------------------------------------------------
# Rev B three-sided, Task 5 (ruling 160): the single-line ST ports
# ---------------------------------------------------------------------------
# Refs: out of band above the board's maxima at Task 4's end (R316, C225, D53, U91, Q2, J60),
# through ref_window(), so no counter here or on another sheet moves.
TASK5_REF_START = {"R": 316, "C": 225, "D": 53, "U": 91, "Q": 2, "J": 60}
FP_SOIC14_LM339 = FP_SOIC14
P5V, P3V3 = "+5V", "+3V3"

# The receivers (ruling 160 (a)-(e)). DATA is an open collector that sinks while lit and is
# off while dark or with its VCC absent (AV02-0176EN p.25; VO to 18 V over VCC's 7 V, p.26).
# (role, DATA net, pull-up value, pull-up rail, reserved/DNP)
# - PD1/PD2 and the frame times: 4.7k 1 % to +5V (not +5V_FIB, so the line keeps its dark
#   level with the fiber branch off): R <= (4.454 - 2.0 - 0.15) / 255 uA = 9.14k and
#   R >= 5.10 / 8 mA = 638 ohm ([st_rx_pullups]; 590 ohm at D3's 4.724 V before ruling 161 (l)).
# - the status line (Task 5b item 1): 2.2k 1 % to +3V3, read by U7 (taskpc-digital, SN74LVC541A
#   on +3V3, VIH 2.0 V, II 5 uA) and buffered to the CM5's GPIO19: wl-juicer draft 2.2's rule,
#   R <= (3.235 - 2.0 - 0.15) / 255 uA = 4.25k and R >= 3.365 / 8 mA = 421 ohm; its own row for
#   an LVC541 at 3.3 V names 2.2k ([juicer_status_pullup]). On +3V3, not +3V3_FIB, so with the
#   fiber branch off the line still reads HIGH, the idle mark. Was 1.8k to +3V3_FIB into U99.
# - the witness: R265 (taskpc-digital) 2.2k 1 % to +3V3, on RWD_WIT_CLAMP.
ST_RX_PULLUP = "4.7k"
STATUS_PULLUP = "2.2k"
RX_POSITIONS = [
    ("pd1", "PD1_FIB", ST_RX_PULLUP, P5V, False),
    ("pd2", "PD2_FIB", ST_RX_PULLUP, P5V, False),
    ("frame_eye", "CAM_FRAME_EYE_FIB", ST_RX_PULLUP, P5V, False),
    ("frame_beh", "CAM_FRAME_BEH_FIB", ST_RX_PULLUP, P5V, True),     # reserved: receiver DNP
    ("witness", "RWD_WIT_CLAMP", None, None, False),                 # R265 on taskpc-digital
    ("status", "JUICER_STATUS", STATUS_PULLUP, P3V3, False),
]
# The PD inverter (ruling 160 (a)): an SN74AHCT540 on +5V, so PD*_LIT is HIGH while lit and
# U14 (pi-interface) carries it onto PD*_COMP with today's sense. A1/A2 (pins 2/3) -> Y1/Y2
# (pins 18/17): '540 pinout = '541's, Y = NOT A (SCLS268N p.3, p.7).
PD_INVERTER = {"2": ("PD1_FIB", "18", "PD1_LIT"), "3": ("PD2_FIB", "17", "PD2_LIT")}

# The reward enable, level-based since fix round 1 (ruling 160 (j); it replaces (g)'s two series
# enables and RC hold). The LED's anode is fed from +5V_FIB through U(TPS22918), a load switch
# whose ON pin sits on a divider from +5V: +5V -> 150k -> RWD_EN_N -> 100k (two parts since Task 5g) -> RWD_EN_ON -> 100k
# -> DGND, so ON = 0.29 x +5V while nothing sinks RWD_EN_N. Three things sink it, all open-drain
# or open-collector, none able to source:
# - U(LM339B) sections A-C, each comparing a rail, divided, with an LM4040 2.048 V reference:
#   OUT low while the rail is under its trip;
# - U(TLV803EA42R) on +5V: RESET low from VPOR (0.7 V) up to its 4.2 V threshold, below which
#   the comparator may not be valid;
# - nothing else: below VPOR, ON <= 0.29 x 0.7 V = 0.2 V, under the switch's VIL 0.5 V.
# RWD_EN_N's divider halves the comparator's VOL (0.55 V max) to 0.28 V at ON. Section D (a spare
# until Task 5g, ruling 192) says whether the enable is good: the series 100k is split, 20.0k and
# 80.6k, and IN+ on the tap, RWD_EN_TAP, against the same reference. RWD_EN_OK, 3.3k to +5V, falls before ON
# reaches the switch's threshold, and clears the lockout and the dose sequencer (taskpc-digital).
# Fix round 2 (ruling 160 (m)): a release-only filter, 3.3 nF C0G from RWD_EN_N to DGND. The
# sinks discharge it at once (milliamps, open collector and open drain); only R333 charges it, so
# ON's rise to VIH takes 0.21 ms or more at any +5V up to 5.5 V, over the TLV803E's 50 us tPD_HL, the gap in
# which, on a falling +5V, U102's +5V section has left its common-mode range and U105 has not yet
# asserted. It is on RWD_EN_N, not ON: a diode-fast fall on ON would stop at VOL + VF, over VIL.
# LM339_UNIT_PINS (gen_breakout_comparators.py, TI SLCS006Z Table 5-1): unit -> (IN-, IN+, OUT).
LM339_UNIT_PINS = {1: ("4", "5", "2"), 2: ("6", "7", "1"), 3: ("10", "11", "13"), 4: ("8", "9", "14")}
LM339_VPOS, LM339_VNEG = "3", "12"
EN_N, EN_ON, EN_REF = "RWD_EN_N", "RWD_EN_ON", "RWD_EN_REF"
EN_TAP, EN_OK = "RWD_EN_TAP", "RWD_EN_OK"      # Task 5g
RWD_VOUT = "RWD_TX_VOUT"
# (LM339 unit -> (rail, top R, bottom R, sense net)). Trips ([reward_enable] trip_v): +5V
# 4.466-4.594 V (fix round 2: 8.87k / 7.32k, 11.7 mV over its valid level), +5V_FIB
# 4.584-4.717 V (Task 6, ruling 161 (m) and its fix round 1: 10.0k / 7.87k, was 10.7k / 7.87k at
# 4.764-4.902 V, so a 5.0 V +-2 % supply keeps the reward available with F6 at its R_1max),
# +3V3 3.078-3.160 V.
RAIL_SENSE = {
    1: (P5V, "8.87k 0.1%", "7.32k 0.1%", "RWD_SNS_5V"),
    2: (P5, "10.0k 0.1%", "7.87k 0.1%", "RWD_SNS_FIB"),
    3: ("+3V3", "7.32k 0.1%", "14.0k 0.1%", "RWD_SNS_3V3"),
}
EN_VALUES = {"r_ref": "10k", "r_n": "150k", "r_tap": "20.0k", "r_on": "80.6k", "r_on_pd": "100k", "c_filter": "3.3nF C0G",
             "r_ok": "3.3k"}


def _task5_receivers(sch: Sch, refs: dict) -> None:
    refs["t5_rx"] = {}
    for i, (role, net, pu, rail, dnp) in enumerate(RX_POSITIONS):
        x, y = GRID(76.2 + i * 76.2), GRID(571.5)
        u = sch.next_ref("U")
        refs["t5_rx"][role] = u
        if role == "witness":
            st_receiver(sch, x, y, u, net, None, None, None, external_pullup=True)
        else:
            st_receiver(sch, x, y, u, net, sch.next_ref("R"), pu, rail, dnp=dnp)
    notes(sch, ['Task 5 receivers (ruling 160): HFBR-2412TZ, DATA open collector, LOW while lit.',
                'PD1_FIB, PD2_FIB, CAM_FRAME_EYE_FIB, CAM_FRAME_BEH_FIB (reserved, receiver DNP): 4.7k to +5V.',
                'RWD_WIT_CLAMP: R265 2.2k to +3V3 (taskpc-digital). JUICER_STATUS: 2.2k to +3V3 -> U7 A4 -> GPIO19.',
                'Dark, pulled or unpowered, every line reads HIGH; PD*_LIT then reads LOW (U98).'],
          GRID(38.1), GRID(609.6))


def _task5_pd_inverter(sch: Sch, refs: dict) -> None:
    x, y = GRID(558.8), GRID(571.5)
    u = sch.next_ref("U")
    refs["t5_pd_inv"] = u
    pins = sch.place("74xx", "74LS540", u, "SN74AHCT540PW", x, y, footprint=FP_TSSOP20_TI)
    used = set()
    for a, (a_net, y_pin, y_net) in PD_INVERTER.items():
        lbl(sch, x, y, pins, a, a_net)
        lbl(sch, x, y, pins, y_pin, y_net)
        used |= {a, y_pin}
    for a in ("4", "5", "6", "7", "8", "9"):          # unused inputs tied, outputs open
        lbl(sch, x, y, pins, a, DGND)
    for yp in ("16", "15", "14", "13", "12", "11"):
        nc(sch, x, y, pins, yp)
    for num, net in {"1": DGND, "19": DGND, "10": DGND, "20": P5V}.items():
        lbl(sch, x, y, pins, num, net)
    refs["t5_pd_inv_c"] = two_pin(sch, "Device", "C", "C", "100nF", GRID(x - 22.86), GRID(y + 30.48),
                                  P5V, DGND, FP_C)


def _task5_status_usb(sch: Sch, refs: dict) -> None:
    """Task 5b item 1: the status line no longer has its own USB adapter. JUICER_STATUS goes to
    U7 (taskpc-digital) channel 4 and on to the CM5's GPIO19 (J7 pin 35). U99 (MCP2221A), its
    caps C233/C234 and J61 (USB-B) are burned here, in their old place, so no later ref moves."""
    sch.burn_refs({"U": 1, "C": 2, "J": 1})
    notes(sch, ['Juicer status (Task 5b item 1): HFBR-2412TZ -> JUICER_STATUS (2.2k to +3V3) -> U7 A4 (taskpc-digital)',
                '-> JUICER_STATUS_PI -> CM5 GPIO19 (J7 pin 35). GPIO19 is not an RP1 UART RX: software reads',
                'it with a PIO UART (115200 baud). Dark (idle, pulled fiber, fiber branch off) = HIGH = mark.',
                'U99, C233, C234, J61, Q7, Q8, R336-R338, U106 and U107 are burned (the status USB is gone).'],
          GRID(647.7), GRID(622.3))


def _task5_transmitters(sch: Sch, refs: dict) -> None:
    refs["t5_eye_tx"] = sch.next_ref("U")
    refs["t5_eye_tx_q"] = st_transmitter(sch, 76.2, 698.5, refs["t5_eye_tx"], "BARCODE_EYE_BUF",
                                         sch.next_ref("R"), LED_DRIVE_OHMS)
    refs["t5_rwd_tx"] = sch.next_ref("U")
    refs["t5_rwd_tx_q"] = st_transmitter(sch, 228.6, 698.5, refs["t5_rwd_tx"], "RWD_DLVR_FIB",
                                         sch.next_ref("R"), REWARD_DRIVE_OHMS, vcc=RWD_VOUT)
    sch.burn_refs({"Q": 2})     # Q5, Q6: ruling 160 (g)'s series enables, gone in fix round 1
    # wl-juicer draft 8750b11 2.1: 10 uF and 100 nF from +5 V to GND at the resistor. Since fix
    # round 1 they sit on the load switch's input (+5V_FIB), its CIN (SLVSD76C: 1 uF minimum),
    # not after it: on RWD_TX_VOUT they would hold the LED lit for about 0.4 ms after ON falls.
    row = Row(152.4, 673.1)
    refs["t5_rwd_tx_caps"] = [C(sch, row, "10uF", P5, DGND, FP_C_BULK), C(sch, row, "100nF", P5, DGND)]
    notes(sch, ['Eye-box barcode (U74 Y4 -> BARCODE_EYE_BUF) and Juicer reward (U10 Y3 -> RWD_DLVR_FIB):',
                'HFBR-1414TZ, 43 ohm (reward 39 ohm, 161 (m)), AO3400A. The reward LED\'s anode is fed through U104 (TPS22918),',
                'on only while +5V, +5V_FIB and +3V3 are at or above their valid levels (ruling 160 (j)).'],
          GRID(38.1), GRID(749.3))


def _task5_reward_enable(sch: Sch, refs: dict) -> None:
    x0, y0 = GRID(406.4), GRID(673.1)
    u = sch.next_ref("U")
    refs["t5_en_comp"] = u
    for unit in (1, 2, 3, 4):
        uy = GRID(y0 + (unit - 1) * 25.4)
        cp = sch.place("Comparator", "LM339", u, "LM339BIDR", x0, uy, unit=unit, footprint=FP_SOIC14_LM339)
        minus, plus, out = LM339_UNIT_PINS[unit]
        if unit in RAIL_SENSE:
            lbl(sch, x0, uy, cp, plus, RAIL_SENSE[unit][3])
            lbl(sch, x0, uy, cp, minus, EN_REF)
            lbl(sch, x0, uy, cp, out, EN_N)
        else:                                          # section D: the enable is good (Task 5g)
            lbl(sch, x0, uy, cp, plus, EN_TAP)
            lbl(sch, x0, uy, cp, minus, EN_REF)
            lbl(sch, x0, uy, cp, out, EN_OK)
    pp = sch.place("Comparator", "LM339", u, "LM339BIDR", GRID(x0 + 30.48), GRID(y0 + 101.6), unit=5,
                   footprint=FP_SOIC14_LM339)
    lbl(sch, GRID(x0 + 30.48), GRID(y0 + 101.6), pp, LM339_VPOS, P5V)
    lbl(sch, GRID(x0 + 30.48), GRID(y0 + 101.6), pp, LM339_VNEG, DGND)
    rx, ry = GRID(482.6), GRID(673.1)
    v = sch.next_ref("U")
    refs["t5_en_ref"] = v
    vp = sch.place("Reference_Voltage", "LM4040DBZ-2.0", v, "LM4040AIM3X-2.0/NOPB", rx, ry, footprint=FP_SOT23)
    lbl(sch, rx, ry, vp, "1", EN_REF)
    lbl(sch, rx, ry, vp, "2", DGND)
    nc(sch, rx, ry, vp, "3")                           # "must float or connect to pin 2" (SNOS633N Table 4-1)
    row = Row(x0 - 7.62, y0 + 127.0)
    refs["t5_en_decouple"] = C(sch, row, "100nF", P5V, DGND)
    refs["t5_en_ref_bias"] = R(sch, row, EN_VALUES["r_ref"], P5V, EN_REF)
    refs["t5_en_dividers"] = []
    for unit in (1, 2, 3):
        rail, top, bot, sns = RAIL_SENSE[unit]
        refs["t5_en_dividers"].append((R(sch, row, top, rail, sns), R(sch, row, bot, sns, DGND)))
    row = Row(x0 - 7.62, y0 + 139.7)
    refs["t5_en_n_pullup"] = R(sch, row, EN_VALUES["r_n"], P5V, EN_N)
    # R334, C238, R335, C239 and D54: ruling 160 (g)'s RC hold, gone in fix round 1.
    sch.burn_refs({"R": 2, "C": 2, "D": 1})
    notes(sch, ['Reward enable (ruling 160 (j)): LM339B sections A-C (rails / 2.048 V) and U105 (TLV803E on',
                '+5V) sink RWD_EN_N; ON = 0.5 x RWD_EN_N. Trips: +5V 4.466-4.594 V, +5V_FIB 4.584-4.717 V,',
                '+3V3 3.078-3.160 V ([reward_enable]). Section D: RWD_EN_OK, high while',
                'RWD_EN_TAP (RWD_EN_N through R378 20.0k) is over 2.048 V: the lockout (Task 5g, ruling 192).'],
          GRID(533.4), GRID(749.3))


def _task5_status_reset(sch: Sch, refs: dict) -> None:
    """Task 5b item 1: U99's reset stage (R336-R338, Q7, Q8) is gone with U99; burned in place."""
    sch.burn_refs({"R": 3, "Q": 2})


def _task5_reward_switch(sch: Sch, refs: dict) -> None:
    """Fix round 1 (ruling 160 (j)): the reward LED's anode switch and its ON drive. U(TPS22918)
    VIN on +5V_FIB (C235/C236 its CIN), VOUT on RWD_TX_VOUT (R324 only), QOD tied to VOUT so
    the anode is discharged through RPD on turn-off (SLVSD76C 8.3.2, Table 4), CT open (the
    fastest rise, Table 2's CT = 0 row). U(TLV803EA42R) on +5V sinks RWD_EN_N. Placed after
    every earlier Task 5 part so none of their refs moves."""
    x, y = GRID(609.6), GRID(723.9)
    u = sch.next_ref("U")
    refs["t5_rwd_switch"] = u
    pins = sch.place("wl-sync", "TPS22918", u, "TPS22918DBVR", x, y, footprint="Package_TO_SOT_SMD:SOT-23-6")
    for num, net in {"1": P5, "2": DGND, "3": EN_ON, "5": RWD_VOUT, "6": RWD_VOUT}.items():
        lbl(sch, x, y, pins, num, net)
    nc(sch, x, y, pins, "4")
    sx, sy = GRID(685.8), GRID(723.9)
    v = sch.next_ref("U")
    refs["t5_en_supervisor"] = v
    vp = sch.place("wl-sync", "TLV803E_R", v, "TLV803EA42RDBZR", sx, sy, footprint=FP_SOT23)
    for num, net in {"1": EN_N, "2": DGND, "3": P5V}.items():
        lbl(sch, sx, sy, vp, num, net)
    row = Row(x - 22.86, y + 30.48)
    refs["t5_en_on_divider"] = [R(sch, row, EN_VALUES["r_on"], EN_TAP, EN_ON),
                                R(sch, row, EN_VALUES["r_on_pd"], EN_ON, DGND)]
    notes(sch, ['Reward anode switch (ruling 160 (j)): U104 TPS22918, VIN +5V_FIB, VOUT -> R324, QOD = VOUT,',
                'CT open. ON = RWD_EN_N / 2; RWD_EN_N = 150k from +5V, sunk by U102 A-C and U105 (TLV803E).'],
          GRID(584.2), GRID(777.24))


def _task5_status_esd(sch: Sch, refs: dict) -> None:
    """Task 5b item 1: J61's ESD clamp U106 is gone with J61; burned in place."""
    sch.burn_refs({"U": 1})


def _task5_fix2(sch: Sch, refs: dict) -> None:
    """Fix round 2 (ruling 160 (m)). Placed after every earlier Task 5 part so none of their refs
    moves: RWD_EN_N's release-only filter. (U107, STATUS_VBUS's clamp, is burned: Task 5b item 1.)"""
    row = Row(GRID(609.6) - 22.86 + 2 * 7.62, GRID(723.9) + 30.48)
    refs["t5_en_filter"] = C(sch, row, EN_VALUES["c_filter"], EN_N, DGND)
    sch.burn_refs({"U": 1})     # U107, STATUS_VBUS's clamp: gone with J61 (Task 5b item 1)
    notes(sch, ['Fix round 2: C240 3.3nF C0G on RWD_EN_N, release-only (sinks discharge it, 150k charges it):',
                'ON reaches VIH no sooner than 0.21 ms, over U105 tPD_HL 50 us.'],
          GRID(584.2), GRID(797.56))


def _task5(sch: Sch, refs: dict) -> None:
    with sch.ref_window(TASK5_REF_START):
        _task5_receivers(sch, refs)
        _task5_pd_inverter(sch, refs)
        _task5_status_usb(sch, refs)
        _task5_transmitters(sch, refs)
        _task5_reward_enable(sch, refs)
        _task5_status_reset(sch, refs)
        _task5_reward_switch(sch, refs)
        _task5_status_esd(sch, refs)
        _task5_fix2(sch, refs)


def _task5g(sch: Sch, refs: dict) -> None:
    """Task 5g (ruling 192): section D's two resistors, explicit refs above every maximum after Task 5d."""
    row = Row(GRID(609.6) - 22.86 + 4 * 7.62, GRID(723.9) + 30.48)
    refs["t5g_ok_pullup"] = R(sch, row, EN_VALUES["r_ok"], P5V, EN_OK, ref="R377")
    refs["t5g_tap_top"] = R(sch, row, EN_VALUES["r_tap"], EN_N, EN_TAP, ref="R378")


# ---------------------------------------------------------------------------
# Rev B three-sided, Task 5b (ruling 162, 2026-12-19)
# ---------------------------------------------------------------------------
# Refs: out of band above every maximum and burned number at Task 5's end (R342, C240, U107, Q10,
# J61, D54 burned, L2), through ref_window(), so no counter here or on another sheet moves.
# Fix round 1 (the controller's ruling on concern 8): the spare ST transmitter is sized for an edge
# or level line, not the reward's 60 mA: 59 ohm gives IF >= 43 mA (AV02-0176EN p.15's design point)
# at the worst corner, so F6 holds 1.5x with every spare fitted ([fiber_spares]).
SPARE_ST_DRIVE_OHMS = "59"
TASK5B_REF_START = {"R": 342, "C": 240, "U": 107, "Q": 10, "J": 61, "D": 54, "L": 2}   # the last used: next is +1
# Items 2 and 6 ([mcu_status_inputs]): U108 A-input -> (source net, series R or None, Y net).
MCU_TAP_BUFFER = {
    "2": ("RWD_TX_VOUT", "47k", "RWD_AVAIL_MCU"),     # A0 (pin 2) -> Y0 (pin 18) -> GPIO3
    "3": ("PD1_FIB", None, "PD1_EDGE_MCU"),            # A1 (pin 3) -> Y1 (pin 17) -> GPIO7
    "4": ("PD2_FIB", None, "PD2_EDGE_MCU"),            # A2 (pin 4) -> Y2 (pin 16) -> GPIO8
}
# Task 5d (ruling 178 (d)): A3 (pin 5) <- BARCODE_MCU_IN (U74 Y5 through R360 47 ohm on
# pi-interface) -> Y3 (pin 15) -> BARCODE_MCU -> GPIO24.
MCU_TAP_BARCODE = ("5", "BARCODE_MCU_IN", "BARCODE_MCU")


def _task5b_mcu_taps(sch: Sch, refs: dict) -> None:
    """Items 2 and 6: 'reward available' and the PD edge lines into U78 through an SN74LVC541A on
    +3V3_FIB, U78's own IOVDD, so its output never exceeds IOVDD and it drives nothing while U78
    is unpowered (Ioff). RWD_TX_VOUT reaches it through 47k, so a failed input cannot light the
    reward LED (72 uA at most, under [reward_tx] i_dark_ma). Unused inputs on DGND, outputs open."""
    x, y = GRID(711.2), GRID(571.5)
    u = sch.next_ref("U")
    refs["t5b_mcu_buf"] = u
    pins = sch.place("74xx", "74LS541", u, "SN74LVC541APW", x, y, footprint=FP_TSSOP20_TI)
    row = Row(x - 22.86, y + 33.02)
    refs["t5b_mcu_buf_c"] = C(sch, row, "100nF", P3, DGND)
    refs["t5b_rwd_avail_r"] = None
    for a, (src, series, y_net) in MCU_TAP_BUFFER.items():
        a_net = src
        if series:
            a_net = "RWD_AVAIL_IN"
            refs["t5b_rwd_avail_r"] = R(sch, row, series, src, a_net)
        lbl(sch, x, y, pins, a, a_net)
        lbl(sch, x, y, pins, str(20 - int(a)), y_net)
    a, a_net, y_net = MCU_TAP_BARCODE
    lbl(sch, x, y, pins, a, a_net)
    lbl(sch, x, y, pins, str(20 - int(a)), y_net)
    for a in ("6", "7", "8", "9"):
        lbl(sch, x, y, pins, a, DGND)
    for yp in ("14", "13", "12", "11"):
        nc(sch, x, y, pins, yp)
    for num, net in {"1": DGND, "19": DGND, "10": DGND, "20": P3}.items():
        lbl(sch, x, y, pins, num, net)
    notes(sch, ['Task 5b items 2, 6 (ruling 162 (c)): U108 SN74LVC541A on +3V3_FIB (U78 IOVDD).',
                'RWD_TX_VOUT -> 47k -> A0 -> RWD_AVAIL_MCU -> GPIO3 (reward available; CM5 reads it over I2C).',
                'PD1_FIB, PD2_FIB -> A1, A2 -> PD1_EDGE_MCU, PD2_EDGE_MCU -> GPIO7, GPIO8 (LOW = light).',
                'Task 5d (ruling 178 (d)): BARCODE_MCU_IN (U74 Y5, R360 47R) -> A3 -> BARCODE_MCU -> GPIO24.'],
          GRID(647.7), GRID(660.4))


def afbr_tx(sch: Sch, x: float, y: float, ref: str, in_net: str, *, rail: str = P3,
            dnp: bool = False) -> dict:
    """An AFBR-1624Z at (x, y) lit by `in_net` (logic 1 = light, AV02-4369EN p.6 note 1), wired as
    p.7 Figure 2: Data In (4) with a 4.7 kohm pull-down, so the LED is dark while its driver is
    unpowered or reset; VCC (1) on `{ref}_VCC`, fed from `rail` through 1 uH with 10 uF and 100 nF
    at the pin and 10 uF on the rail side; VEE (3) and the housing pins (5, 8) on DGND; pin 2, which
    the part does not have, open. `dnp` leaves the part and its whole network unfitted (item 4)."""
    x, y = GRID(x), GRID(y)
    node = f"{ref}_VCC"
    pins = sch.place("wl-sync", "AFBR-1624Z", ref, "AFBR-1624Z", x, y, footprint=FP_AFBR, dnp=dnp)
    for num, net in {"1": node, "3": DGND, "4": in_net, "5": DGND, "8": DGND}.items():
        lbl(sch, x, y, pins, num, net)
    nc(sch, x, y, pins, "2")
    return _afbr_network(sch, x, y, rail, node, dnp, pulldown=in_net)


def afbr_rx(sch: Sch, x: float, y: float, ref: str, out_net: str, *, rail: str = P3,
            dnp: bool = False) -> dict:
    """An AFBR-2624Z at (x, y) driving `out_net` push-pull (TTL output, p.10 note 1; dark LOW, note
    10), wired as Figure 2: VCC (3) on `{ref}_VCC` through 1 uH with 10 uF and 100 nF at the pin and
    10 uF on the rail side; VEE (2), pin 4 (signal GND, p.6 note 4) and the housing pins on DGND."""
    x, y = GRID(x), GRID(y)
    node = f"{ref}_VCC"
    pins = sch.place("wl-sync", "AFBR-2624Z", ref, "AFBR-2624Z", x, y, footprint=FP_AFBR, dnp=dnp)
    for num, net in {"1": out_net, "2": DGND, "3": node, "4": DGND, "5": DGND, "8": DGND}.items():
        lbl(sch, x, y, pins, num, net)
    return _afbr_network(sch, x, y, rail, node, dnp)


def _afbr_network(sch: Sch, x: float, y: float, rail: str, node: str, dnp: bool,
                  pulldown: str | None = None) -> dict:
    row = Row(x - 38.1, y + 20.32)
    got = {}
    xx, yy = row.next()
    got["l"] = two_pin(sch, "Device", "L", "L", "1uH", xx, yy, rail, node, FP_L0302, dnp=dnp)
    for key, value, n1, fp in (("c_bulk", "10uF", node, FP_C_BULK), ("c_hf", "100nF", node, FP_C),
                               ("c_rail", "10uF", rail, FP_C_BULK)):
        xx, yy = row.next()
        got[key] = two_pin(sch, "Device", "C", "C", value, xx, yy, n1, DGND, fp, dnp=dnp)
    if pulldown:
        xx, yy = row.next()
        got["pulldown"] = two_pin(sch, "Device", "R", "R", "4.7k", xx, yy, pulldown, DGND, FP_R, dnp=dnp)
    return got


def _task5b_hub_link(sch: Sch, refs: dict) -> None:
    """Item 3 (ruling 162 (d)): the hub link on an AFBR-1624Z / AFBR-2624Z pair on +3V3_FIB, U78's
    IOVDD, so HUB_TX drives Data In straight from GPIO0 and HUB_RX reaches GPIO1 and the gate's
    one-shot (U90 pin 2) with no pull-up. Placed where U84 and U86 were."""
    refs["hub_tx"] = sch.next_ref("U")
    refs["hub_tx_net"] = afbr_tx(sch, 76.2, 152.4, refs["hub_tx"], "HUB_TX")
    refs["hub_rx"] = sch.next_ref("U")
    refs["hub_rx_net"] = afbr_rx(sch, 76.2, 304.8, refs["hub_rx"], "HUB_RX")
    # Each VCC node is fed through its 1 uH, a passive, so KiCad's ERC sees no power output there.
    for i, ref in enumerate((refs["hub_tx"], refs["hub_rx"])):
        sch.power_flag(f"{ref}_VCC", GRID(114.3 + i * 12.7), GRID(25.4))
    notes(sch, ['Task 5b item 3 (ruling 162 (d)): hub link AFBR-1624Z (HUB_TX, GPIO0) / AFBR-2624Z',
                '(HUB_RX, GPIO1 and U90), 1 mm POF, on +3V3_FIB through 1 uH each (AV02-4369EN Fig. 2).',
                'HUB_RX reads LOW while the fiber is dark (p.10 note 10).'],
          GRID(38.1), GRID(355.6))


def _task5b_spares(sch: Sch, refs: dict) -> None:
    """Item 4 (ruling 162 (e)): one spare of each fiber part on a spare U78 FT GPIO, wired as the
    fitted ones are, every part of it DNP ("spare, DNP"). Unfitted, a spare net holds only U78's
    pad, which from reset has its input buffer off and its pull-down on (PADS_BANK0, p.713)."""
    x0, y0 = 1016.0, 152.4
    refs["spare_vl_tx"] = sch.next_ref("U")
    afbr_tx(sch, x0, y0, refs["spare_vl_tx"], "SPARE_VL_TX", dnp=True)
    refs["spare_vl_rx"] = sch.next_ref("U")
    afbr_rx(sch, x0, y0 + 76.2, refs["spare_vl_rx"], "SPARE_VL_RX", dnp=True)
    refs["spare_st_tx"] = sch.next_ref("U")
    st_transmitter(sch, x0, y0 + 152.4, refs["spare_st_tx"], "SPARE_ST_TX", sch.next_ref("R"),
                   SPARE_ST_DRIVE_OHMS, dnp=True)
    refs["spare_st_rx"] = sch.next_ref("U")
    st_receiver(sch, x0, y0 + 228.6, refs["spare_st_rx"], "SPARE_ST_RX", None, "470", P3, dnp=True)
    for i, ref in enumerate((refs["spare_vl_tx"], refs["spare_vl_rx"])):
        sch.power_flag(f"{ref}_VCC", GRID(139.7 + i * 12.7), GRID(25.4))
    notes(sch, ['Task 5b item 4 (ruling 162 (e)): spare fiber positions, spare, DNP (every part below).',
                f'{refs["spare_vl_tx"]} AFBR-1624Z on SPARE_VL_TX (GPIO9), {refs["spare_vl_rx"]} AFBR-2624Z on '
                f'SPARE_VL_RX (GPIO14),',
                f'{refs["spare_st_tx"]} HFBR-1414TZ on SPARE_ST_TX (GPIO15), {refs["spare_st_rx"]} HFBR-2412TZ on '
                f'SPARE_ST_RX (GPIO23).',
                'Unfitted, each line is U78 pad only: input off, pull-down on from reset (RP2350 p.713).',
                f'{refs["spare_st_tx"]} reach (fix round 2): 100 m of 50/125, at most ONE inline mating; '
                '2 matings is a redesign, not a fit ([fiber_spares]).'],
          GRID(x0 - 38.1), GRID(y0 - 30.48))


def _task5b(sch: Sch, refs: dict) -> None:
    with sch.ref_window(TASK5B_REF_START):
        _task5b_mcu_taps(sch, refs)
        _task5b_hub_link(sch, refs)
        _task5b_spares(sch, refs)


# ---------------------------------------------------------------------------
# Rev B three-sided, Task 5d (ruling 178): the lever and the button
# ---------------------------------------------------------------------------
# Refs: out of band above every maximum after Task 5c (U115, R358, C266), through ref_window().
TASK5D_REF_START = {"U": 115, "R": 358, "C": 266}   # the last used: next is +1
DAC_CS2_PULLUP = "10k"
DAC2_DVDD = "+5V"


def _task5d(sch: Sch, refs: dict) -> None:
    """The third DAC81404 (U116) and its gate switch (U117), wired as U80/U81 and U88/U89 are:
    channel A the lever's position, channel B the button's three levels, C the pulse and D the
    breath (Task 5k), all through the gate to `<src>_DAC`. SYNC is DAC_CS2 (GPIO25) with its own 10k pull-up (R359), as
    DAC_CS0/1 have (ruling 159 (o)); SDO joins DAC_MISO."""
    with sch.ref_window(TASK5D_REF_START):
        # A free corner of the sheet (x 850 to 950, y 50 to 250), clear of every earlier part.
        # Fix round 1 (ruling 178 (i)): U116's DVDD on +5V, not +5V_FIB. Its 8 mA held F6 under
        # the 1.5x floor with every fiber spare fitted (1.490x); on +5V, F4 goes 1.581x -> 1.560x.
        # DVDD has no sequencing requirement against IOVDD or AVDD (SLASEH2A p.43), and the
        # outputs reach the readers only through U117, which LINK_VALID holds on the sentinel.
        refs["dac2"] = _dac(sch, refs, 2, DAC2_CHANNELS, at=(889.0, 76.2), dvdd=DAC2_DVDD)
        refs["gate_sw2"] = _gate_switch(sch, refs, 2, DAC2_CHANNELS, at=(889.0, 177.8))
        row = Row(850.9, 142.24)
        refs["dac_cs2_pullup"] = R(sch, row, DAC_CS2_PULLUP, "DAC_CS2", P3)
    notes(sch, ['Task 5d (ruling 178): U116 (DAC81404) ch A = A_LEVER, ch B = A_BUTTON (released +2.0 V,',
                'pressed +4.5 V, not measured -5.0 V); Task 5k (ruling 200): ch C = A_PULSE, ch D = A_BREATH.',
                'DVDD (pin 30) on +5V, not +5V_FIB (fix round 1, 178 (i)). U117 (TMUX6234) ch 1 to 4 gate them on LINK_VALID.',
                'SYNC = DAC_CS2 (GPIO25), R359 10k to +3V3_FIB; SDO on DAC_MISO.'],
          GRID(850.9), GRID(236.22))


def build() -> tuple[Sch, dict]:
    root = BREAKOUT_ROOT_SCH.read_text()
    instance_path = find_sheet_instance_path(root, find_root_uuid(root), SHEETFILE)
    sch = Sch(project="breakout", instance_path_prefix=instance_path, ref_start=dict(REF_START))
    refs: dict = {}
    _mcu(sch, refs)
    _dacs(sch, refs)
    _audio(sch, refs)
    _links(sch, refs)
    _gate(sch, refs)
    _task5(sch, refs)
    _task5b(sch, refs)
    _task5d(sch, refs)
    _task5g(sch, refs)
    # +1V1_FIB is made through L2 from VREG_LX; MCU_VREG_AVDD through the 33 ohm (ruling 159
    # (j)). +5V_FIB's flag, transitional since Task 4, moved to power.kicad_sch with the fused
    # branch that feeds it (Task 6, ruling 161); these two keep their places.
    for i, net in ((1, P1V1), (2, "MCU_VREG_AVDD")):
        sch.power_flag(net, GRID(38.1 + i * 12.7), GRID(25.4))
    return sch, refs


def main() -> dict:
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "booth-fiber.kicad_sch"
    path.write_text(sch.render(paper="A0"))
    write_project_stub(OUT.parent / "breakout.kicad_pro")
    print(f"wrote {path} ({path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
