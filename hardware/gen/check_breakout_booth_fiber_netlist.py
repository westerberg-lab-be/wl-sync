#!/usr/bin/env python3
"""Verify booth-fiber.kicad_sch (rev B three-sided, Task 4) against the exported breakout netlist.

    kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net \\
        hardware/breakout/breakout.kicad_sch
    python3 hardware/gen/check_breakout_booth_fiber_netlist.py [/tmp/breakout.net]

The sheet holds the booth's fiber side: the RP2354A (U78) with its LDO (U79), crystal, core
regulator, SWD header and BOOTSEL; two DAC81404s (U80, U81) driving the eight `<src>_DAC`
labels; the PCM1808 audio ADC (U82) with its OPA4192 difference amplifiers (U83) on task-PC
AO 0 and AO 1; the speaker link's ST transmitter (U85 HFBR-1414TZ); and, since Task 5b item 3
(ruling 162 (d)), the hub link's Versatile Link pair (U109 AFBR-1624Z, U110 AFBR-2624Z), which
replaced U84 and U86 (burned with Q1, R299, R300, R303 and C214). Every IC pin
is pinned here, by its datasheet's pin table, to the net it must be on: a pin moved, swapped
or dropped fails by name. The figures behind the values are in hardware/datasheet-params.toml
([hub_dac], [rp2350], [audio_adc], [hfbr_1414tz], [afbr_1624z], [afbr_2624z], [ld1117_fib]); the rulings
are 159 (a)-(q) in docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md; the analog
consequences (the sentinel margins, the audio gain, the link currents) are tested in
tests/hardware/test_booth_fiber.py. Every check below has a negative control in self_test().
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_mule_netlist import (  # noqa: E402
    CheckFailure,
    Node,
    check,
    parse_component_values,
    parse_netlist,
)
from check_row_pitch_guard import (  # noqa: E402
    check_row_pitch_exceeds_2pin_span,
    self_test_row_pitch,
)
from kicad_sch import (  # noqa: E402
    find_all_instance_paths,
    find_root_uuid,
    find_sheet_instance_path,
)

DEFAULT_NET_PATH = Path("/tmp/breakout.net")
DEFAULT_BREAKOUT_SCH = Path(__file__).resolve().parent.parent / "breakout" / "breakout.kicad_sch"
DEFAULT_SHEET = DEFAULT_BREAKOUT_SCH.parent / "sheets" / "booth-fiber.kicad_sch"
SHEETFILE = "sheets/booth-fiber.kicad_sch"
SHEET_NAME = "booth-fiber.kicad_sch"

NC = None   # a pin that must be on no net (KiCad's "unconnected-(...)")

# TI SLASEH2A pp.3-4 (RHB, 32 pins + thermal pad). OUTx with its SENSEPx (remote sense at the
# part, ruling 159 (c)), SENSENx on AGND, CCOMPx open (no capacitive load over 2 nF, p.8), SDO
# on DAC_MISO, the MCU's SPI0 RX (readback, fix round 3, ruling 159 (o)), CLR to IOVDD ("Connect to IOVDD if unused"), RST pulled up, FAULT
# open-drain to the shared pull-up. Thermal pad: "any internal PCB ground plane" -> AGND.
_DAC_COMMON = {
    "2": NC, "4": "AGND", "5": "AGND", "7": NC, "9": "DAC_MISO", "10": "DAC_SCLK", "11": "DAC_MOSI",
    "13": "DAC_LDAC", "14": "DGND", "15": "+3V3_FIB", "16": "+3V3_FIB", "18": NC,
    "20": "AGND", "21": "AGND", "23": NC, "25": "AGND", "27": "-12V", "28": "+12V",
    "29": "AGND", "30": "+5V_FIB", "31": "DAC_FAULT", "32": "DAC_RST_N", "33": "AGND",
}


def _dac_pins(cs: str, refio: str, a: str, b: str, c: str, d: str, dvdd: str = "+5V_FIB") -> dict[str, str | None]:
    return _DAC_COMMON | {"30": dvdd, "12": cs, "26": refio, "1": a, "3": a, "8": b, "6": b, "17": c, "19": c, "24": d, "22": d}


def _tmux_pins(a: str, b: str, c: str | None, d: str | None) -> dict[str, str | None]:
    """A None channel is unused (Task 5d, U117): S, D and SEL all on GND (SCDS442C p.27, 7.4)."""
    out: dict[str, str | None] = {"15": "AGND", "16": "+12V", "5": "-12V", "6": "AGND"}
    for (sa, sb, dx, sel), src in zip((("2", "4", "3", "1"), ("9", "7", "8", "10"), ("12", "14", "13", "11"),
                                       ("19", "17", "18", "20")), (a, b, c, d)):
        if src is None:
            out |= {sa: "AGND", sb: "AGND", dx: "AGND", sel: "AGND"}
            continue
        out |= {sa: f"{src}_DACO", sb: "SENT_N5V", dx: f"{src}_DAC", sel: "LINK_VALID"}
    return out


# The channel map (ruling 159 (c)): U80 A-D = A_MIC, A_MIC2, A_ACC, A_JOY_X;
# U81 A-D = A_JOY_Y, A_PD1, A_PD2, A_AMB.
IC_PINS: dict[str, tuple[str, dict[str, str | None]]] = {
    # Fix round 2 (ruling 159 (r)): each output reaches its <src>_DAC through the sentinel
    # gate, so the DAC's own pins are on <src>_DACO, the gate's SxA.
    "U80": ("DAC81404RHBT", _dac_pins("DAC_CS0", "DAC0_REFIO", "A_MIC_DACO", "A_MIC2_DACO", "A_ACC_DACO", "A_JOY_X_DACO")),
    "U81": ("DAC81404RHBT", _dac_pins("DAC_CS1", "DAC1_REFIO", "A_JOY_Y_DACO", "A_PD1_DACO", "A_PD2_DACO", "A_AMB_DACO")),
    # TI SLES177B p.3 (PW, 14 pins). Slave mode, I2S 24-bit: MD0, MD1, FMT low (p.20-21).
    "U82": ("PCM1808PW", {
        "1": "AADC_VREF", "2": "AGND", "3": "+5V_FIB", "4": "+3V3_FIB", "5": "DGND",
        "6": "AADC_SCKI", "7": "AADC_LRCK", "8": "AADC_BCLK", "9": "AADC_DOUT",
        "10": "AADC_MD0", "11": "AADC_MD1", "12": "AADC_FMT", "13": "AADC_VINL", "14": "AADC_VINR",
    }),
    # OPA4192 (SOIC-14): units 1, 2 the difference amplifiers, unit 3 the gate's -5.0 V follower
    # (fix round 2), unit 4 tied off as a follower.
    "U83": ("OPA4192IDR", {
        "1": "AADC_L_AMP", "2": "AADC_L_N", "3": "AADC_L_P", "4": "+12V",
        "5": "AADC_R_P", "6": "AADC_R_N", "7": "AADC_R_AMP",
        "8": "SENT_N5V", "9": "SENT_N5V", "10": "SENT_REF", "11": "-12V",
        "12": "AGND", "13": "AADC_SPARE4_FB", "14": "AADC_SPARE4_FB",
    }),
    # LD1117S33 (SOT-223, ST DS0398 pin connections): 1 GND, 2 VOUT (tab), 3 VIN.
    "U79": ("LD1117S33TR_SOT223", {"1": "DGND", "2": "+3V3_FIB", "3": "+5V_FIB"}),
    # Broadcom AV02-0176EN: HFBR-14x4 anode 2, 6, 7; cathode 3; 1, 4, 5, 8 the port (ruling
    # 159 (m): DGND). HFBR-24x2 VCC 2, common 3 and 7, DATA 6 (open collector).
    "U85": ("HFBR-1414TZ", {"1": "DGND", "2": "U85_A", "3": "U85_K", "4": "DGND", "5": "DGND", "6": "U85_A", "7": "U85_A", "8": "DGND"}),
    # Broadcom AV02-4369EN p.6 (Task 5b item 3): AFBR-1624Z 1 VCC, 2 no pin, 3 VEE, 4 Data In;
    # AFBR-2624Z 1 Data Out, 2 VEE, 3 VCC, 4 signal GND (note 4); 5 and 8 the housing (note 3).
    "U109": ("AFBR-1624Z", {"1": "U109_VCC", "2": NC, "3": "DGND", "4": "HUB_TX", "5": "DGND", "8": "DGND"}),
    "U110": ("AFBR-2624Z", {"1": "HUB_RX", "2": "DGND", "3": "U110_VCC", "4": "DGND", "5": "DGND", "8": "DGND"}),
    # AOS AO3400A Rev 3 p.1 (SOT-23): 1 G, 2 S, 3 D.
    "Q2": ("AO3400A", {"1": "SPK_TX", "2": "DGND", "3": "U85_K"}),
    # The sentinel gate (fix round 2, ruling 159 (r)). LM4040 SOT-23 (TI SNOS633N Table 4-1):
    # 1 cathode, 2 anode, 3 "must float or connect to pin 2".
    "U87": ("LM4040AIM3X-5.0/NOPB", {"1": "AGND", "2": "SENT_REF", "3": NC}),
    # TMUX6234 PW (SCDS442C Table 4-1): SxA the DAC, SxB the reference, Dx the stage input;
    # every SELx on LINK_VALID, EN on AGND (enabled), VDD +12V, VSS -12V, GND AGND.
    "U88": ("TMUX6234PWR", _tmux_pins("A_MIC", "A_MIC2", "A_ACC", "A_JOY_X")),
    "U89": ("TMUX6234PWR", _tmux_pins("A_JOY_Y", "A_PD1", "A_PD2", "A_AMB")),
    # Task 5d (ruling 178): the third DAC, A = the lever's position, B = the button's levels,
    # C and D spare (each OUT on its own SENSEP, powered at midscale by the firmware), and its
    # gate switch, channels 3 and 4 unused.
    # Fix round 1 (ruling 178 (i)): U116's DVDD on +5V, not +5V_FIB (F6's spare-fit floor).
    "U116": ("DAC81404RHBT", _dac_pins("DAC_CS2", "DAC2_REFIO", "A_LEVER_DACO", "A_BUTTON_DACO",
                                       "DAC2_C_SPARE", "DAC2_D_SPARE", dvdd="+5V")),
    "U117": ("TMUX6234PWR", _tmux_pins("A_LEVER", "A_BUTTON", None, None)),
    # 74HCT123 SO16 (Nexperia 74HC_HCT123 Rev. 10, Table 2 p.4; Fig 13 p.15): unit 1 on HUB_RX,
    # unit 2 on the heartbeat; A low, B the trigger, RD on the power-up RC, CEXT pins on GND.
    "U90": ("74HCT123D", {
        "1": "DGND", "2": "HUB_RX", "3": "LINK_POR", "4": NC, "13": "LINK_Q_HUB", "14": "DGND", "15": "LINK_RC_HUB",
        "9": "DGND", "10": "MCU_HEARTBEAT", "11": "LINK_POR", "12": NC, "5": "LINK_Q_HB", "6": "DGND", "7": "LINK_RC_HB",
        "8": "DGND", "16": "+5V_FIB",
    }),
    # The AND: one BAT54S section each (BAT54SLT1/D p.1: 1 anode, 3 cathode of that section).
    "D51": ("BAT54S", {"1": "LINK_VALID", "2": NC, "3": "LINK_Q_HUB"}),
    "D52": ("BAT54S", {"1": "LINK_VALID", "2": NC, "3": "LINK_Q_HB"}),
    # Raspberry Pi hardware design guide p.18/p.21: the debug connector, 1 SWCLK, 2 GND, 3 SWDIO.
    "J60": ("SM03B-SRSS-TB", {"1": "MCU_SWCLK", "2": "DGND", "3": "MCU_SWDIO"}),
    "Y1": ("ABM8-272-T3", {"1": "MCU_XIN", "2": "DGND", "3": "MCU_XOSC", "4": "DGND"}),
    "SW1": ("B3U-1000P", {"1": "MCU_BOOTSEL", "2": "DGND"}),
    "L2": ("3.3uH", {"1": "MCU_VREG_LX", "2": "+1V1_FIB"}),
}
# Task 5b item 4 (ruling 162 (e)): the spare positions, every part DNP, wired as the fitted ones.
IC_PINS.update({
    "U111": ("AFBR-1624Z", {"1": "U111_VCC", "2": NC, "3": "DGND", "4": "SPARE_VL_TX", "5": "DGND", "8": "DGND"}),
    "U112": ("AFBR-2624Z", {"1": "SPARE_VL_RX", "2": "DGND", "3": "U112_VCC", "4": "DGND", "5": "DGND", "8": "DGND"}),
    "U113": ("HFBR-1414TZ", {"1": "DGND", "2": "U113_A", "3": "U113_K", "4": "DGND", "5": "DGND", "6": "U113_A", "7": "U113_A", "8": "DGND"}),
    "U114": ("HFBR-2412TZ", {"1": "DGND", "2": "+5V_FIB", "3": "DGND", "4": "DGND", "5": "DGND", "6": "SPARE_ST_RX", "7": "DGND", "8": "DGND"}),
    "Q11": ("AO3400A", {"1": "SPARE_ST_TX", "2": "DGND", "3": "U113_K"}),
})
IC_PINS_T5B_BURNED = ("U84", "U86", "Q1")   # Task 5b item 3: must not reappear

# RP2350 datasheet p.14 (QFN-60, RP2354A). GPIO map (ruling 159 (d)): GPIO0-2 the links (PIO),
# GPIO4/5 I2C0 SDA/SCL (p.541), GPIO10-13 the audio ADC's I2S and its system clock (GPOUT0 on
# GPIO13), GPIO16-22 the DACs' SPI0 (GPIO16 RX, both SDOs: fix round 3) and control. Unused GPIO, USB and the QSPI data lines
# (the flash is in the package) are open (ruling 159 (k)).
_MCU_GPIO = {
    0: "HUB_TX", 1: "HUB_RX", 2: "SPK_TX", 4: "I2C_SDA", 5: "I2C_SCL",
    10: "AADC_BCLK", 11: "AADC_LRCK", 12: "AADC_DOUT", 13: "AADC_SCKI",
    16: "DAC_MISO", 17: "DAC_CS0", 18: "DAC_SCLK", 19: "DAC_MOSI", 20: "DAC_CS1", 21: "DAC_FAULT", 22: "DAC_LDAC",
    6: "MCU_HEARTBEAT",        # fix round 2: the sentinel gate's heartbeat
    3: "RWD_AVAIL_MCU", 7: "PD1_EDGE_MCU", 8: "PD2_EDGE_MCU",   # Task 5b items 2, 6 (U108)
    9: "SPARE_VL_TX", 14: "SPARE_VL_RX", 15: "SPARE_ST_TX", 23: "SPARE_ST_RX",   # Task 5b item 4, DNP
    24: "BARCODE_MCU", 25: "DAC_CS2",   # Task 5d (ruling 178): U108 channel 3; the third DAC's SYNC
    26: "MCU_LIT", 27: "MCU_LIT2", 28: "MCU_SEQ", 29: "MCU_LOCK",   # Task 5h (ruling 193): the reward path's alarm lines, ADC0-3
}
_MCU_GPIO_PIN = {
    0: "2", 1: "3", 2: "4", 3: "5", 4: "7", 5: "8", 6: "9", 7: "10", 8: "12", 9: "13", 10: "14",
    11: "15", 12: "16", 13: "17", 14: "18", 15: "19", 16: "27", 17: "28", 18: "29", 19: "31",
    20: "32", 21: "33", 22: "34", 23: "35", 24: "36", 25: "37", 26: "40", 27: "41", 28: "42", 29: "43",
}
MCU_PINS: dict[str, str | None] = {
    **{_MCU_GPIO_PIN[g]: _MCU_GPIO.get(g, NC) for g in range(30)},
    # IOVDD, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD, VREG_VIN: +3V3_FIB; DVDD and VREG_FB: +1V1_FIB.
    "1": "+3V3_FIB", "11": "+3V3_FIB", "20": "+3V3_FIB", "30": "+3V3_FIB", "38": "+3V3_FIB",
    "44": "+3V3_FIB", "45": "+3V3_FIB", "49": "+3V3_FIB", "53": "+3V3_FIB", "54": "+3V3_FIB",
    "6": "+1V1_FIB", "23": "+1V1_FIB", "39": "+1V1_FIB", "50": "+1V1_FIB",
    "21": "MCU_XIN", "22": "MCU_XOUT", "24": "MCU_SWCLK", "25": "MCU_SWDIO", "26": "MCU_RUN",
    "46": "MCU_VREG_AVDD", "47": "DGND", "48": "MCU_VREG_LX", "60": "MCU_QSPI_SS", "61": "DGND",
    "51": NC, "52": NC, "55": NC, "56": NC, "57": NC, "58": NC, "59": NC,
}
IC_PINS["U78"] = ("RP2354A", MCU_PINS)

# Two-terminal parts: ref -> (value, {the two nets}).
PASSIVES: dict[str, tuple[str, set[str]]] = {
    "R280": ("33", {"+3V3_FIB", "MCU_VREG_AVDD"}),        # guide pp.6-8
    "R281": ("1k", {"MCU_XOUT", "MCU_XOSC"}),             # guide p.14
    "R282": ("1k", {"MCU_QSPI_SS", "MCU_BOOTSEL"}),       # guide pp.11-12
    "R283": ("10k", {"MCU_RUN", "+3V3_FIB"}),
    "R284": ("10k", {"DAC_RST_N", "+3V3_FIB"}),
    "R285": ("10k", {"DAC_FAULT", "+3V3_FIB"}),           # SLASEH2A p.4: 10 k pull-up, <= IOVDD
    "R286": ("100k 0.1%", {"AO_L_TPC", "AADC_L_P"}),
    "R287": ("13.3k 0.1%", {"AADC_L_P", "AGND"}),
    "R288": ("100k 0.1%", {"AO_GND_TPC", "AADC_L_N"}),
    "R289": ("13.3k 0.1%", {"AADC_L_N", "AADC_L_AMP"}),
    "R290": ("1k", {"AADC_L_AMP", "AADC_L_F"}),           # SLES177B p.21
    "R291": ("100k 0.1%", {"AO_R_TPC", "AADC_R_P"}),
    "R292": ("13.3k 0.1%", {"AADC_R_P", "AGND"}),
    "R293": ("100k 0.1%", {"AO_GND_TPC", "AADC_R_N"}),
    "R294": ("13.3k 0.1%", {"AADC_R_N", "AADC_R_AMP"}),
    "R295": ("1k", {"AADC_R_AMP", "AADC_R_F"}),
    "R296": ("10k", {"AADC_MD0", "DGND"}),
    "R297": ("10k", {"AADC_MD1", "DGND"}),
    "R298": ("10k", {"AADC_FMT", "DGND"}),
    "R301": ("43", {"+5V_FIB", "U85_A"}),
    "R302": ("100k", {"SPK_TX", "DGND"}),
    # Task 5b item 3: AV02-4369EN p.7 Figure 2, for each part: 1 uH from the rail, 10 uF and 100 nF
    # at the pin, 10 uF on the rail side; the Tx's Data In 4.7 kohm pull-down.
    "L3": ("1uH", {"+3V3_FIB", "U109_VCC"}),
    "C242": ("10uF", {"U109_VCC", "DGND"}),
    "C243": ("100nF", {"U109_VCC", "DGND"}),
    "C244": ("10uF", {"+3V3_FIB", "DGND"}),
    "R344": ("4.7k", {"HUB_TX", "DGND"}),
    "L4": ("1uH", {"+3V3_FIB", "U110_VCC"}),
    "C245": ("10uF", {"U110_VCC", "DGND"}),
    "C246": ("100nF", {"U110_VCC", "DGND"}),
    "C247": ("10uF", {"+3V3_FIB", "DGND"}),
    # Task 5b item 4: the spares' networks, DNP, as the fitted equivalents above and in Task 5.
    "L5": ("1uH", {"+3V3_FIB", "U111_VCC"}),
    "C248": ("10uF", {"U111_VCC", "DGND"}),
    "C249": ("100nF", {"U111_VCC", "DGND"}),
    "C250": ("10uF", {"+3V3_FIB", "DGND"}),
    "R345": ("4.7k", {"SPARE_VL_TX", "DGND"}),
    "L6": ("1uH", {"+3V3_FIB", "U112_VCC"}),
    "C251": ("10uF", {"U112_VCC", "DGND"}),
    "C252": ("100nF", {"U112_VCC", "DGND"}),
    "C253": ("10uF", {"+3V3_FIB", "DGND"}),
    "R346": ("59", {"+5V_FIB", "U113_A"}),   # fix round 1: an edge/level line's drive, [fiber_spares]
    "R347": ("100k", {"SPARE_ST_TX", "DGND"}),
    "C254": ("100nF", {"+5V_FIB", "DGND"}),
    "R348": ("470", {"SPARE_ST_RX", "+3V3_FIB"}),
    "C188": ("15pF C0G", {"MCU_XIN", "DGND"}),
    "C189": ("15pF C0G", {"MCU_XOSC", "DGND"}),
    "C194": ("150nF", {"DAC0_REFIO", "AGND"}),            # SLASEH2A p.4
    "C199": ("150nF", {"DAC1_REFIO", "AGND"}),
    "C271": ("150nF", {"DAC2_REFIO", "AGND"}),            # Task 5d
    "C202": ("1nF C0G", {"AADC_L_F", "AGND"}),
    "C203": ("1uF", {"AADC_L_F", "AADC_VINL"}),
    "C204": ("1nF C0G", {"AADC_R_F", "AGND"}),
    "C205": ("1uF", {"AADC_R_F", "AADC_VINR"}),
    "C208": ("100nF", {"AADC_VREF", "AGND"}),             # SLES177B p.19, Figure 26
    # The sentinel gate (fix round 2, ruling 159 (r)).
    "R304": ("10k", {"SENT_REF", "-12V"}),                # LM4040 bias, [lm4040] in the TOML
    "R305": ("220k", {"+5V_FIB", "LINK_RC_HUB"}),         # REXT, 74HC_HCT123 p.10 note 2
    "C220": ("22nF C0G", {"LINK_RC_HUB", "DGND"}),        # CEXT
    "R306": ("220k", {"+5V_FIB", "LINK_RC_HB"}),
    "C221": ("22nF C0G", {"LINK_RC_HB", "DGND"}),
    # nRD's RC (p.15, Fig 14). Its rise is itself a trigger with nA low and nB high (Table 3), so
    # the hub one-shot fires at power-up only with the hub's light present (HUB_RX is LOW while the
    # fiber is dark since Task 5b, the AFBR-2624Z); the
    # heartbeat one-shot does not, as MCU_HEARTBEAT is held low (R309; ruling 159 (o)).
    "R307": ("100k", {"+5V_FIB", "LINK_POR"}),
    "C222": ("100nF", {"LINK_POR", "DGND"}),
    "R308": ("47k", {"+5V_FIB", "LINK_VALID"}),           # the AND's pull-up
    "R309": ("100k", {"MCU_HEARTBEAT", "DGND"}),          # heartbeat low from reset until verified (159 (o))
    "C209": ("10uF", {"AADC_VREF", "AGND"}),
    # Fix round 4 (ruling 159 (o)): DAC_MISO's pull-up (an undriven SDO reads all ones, even
    # against the RP2350's 36k pad pull-down) and the SYNC pull-ups (both SYNCs high while the
    # MCU's pads are reset). Sized in tests/hardware/test_booth_fiber.py, [hub_dac].
    "R314": ("18k", {"DAC_MISO", "+3V3_FIB"}),
    "R315": ("10k", {"DAC_CS0", "+3V3_FIB"}),
    "R316": ("10k", {"DAC_CS1", "+3V3_FIB"}),
    "R359": ("10k", {"DAC_CS2", "+3V3_FIB"}),             # Task 5d: the third SYNC's pull-up
}

# Decoupling: (rail, ground) -> the refs on this sheet across it, by value.
DECOUPLING: dict[tuple[str, str], dict[str, int]] = {
    ("+12V", "AGND"): {"100nF": 7, "10uF": 1},      # U80, U81, U116 AVDD, U83, U88, U89, U117; one bulk
    ("-12V", "AGND"): {"100nF": 7, "10uF": 1},
    ("+5V_FIB", "DGND"): {"100nF": 1, "10uF": 1},   # U90; U79 input (U86's C214 burned, Task 5b)
    # Task 9 fix round 2 (ruling 179 (b)): each DAC's DVDD 100 nF returns to AGND, its pin's
    # own ground (pin 29, pad 33), as U82's VCC does.
    ("+5V", "DGND"): {},                            # U116 DVDD's moved to +5V/AGND
    ("+5V", "AGND"): {"100nF": 1},                  # U116 DVDD (ruling 178 (i), 179 (b))
    ("+5V_FIB", "AGND"): {"100nF": 3, "10uF": 1},   # U80, U81 DVDD; U82 VCC
    ("+3V3_FIB", "DGND"): {"100nF": 13, "10uF": 2, "4.7uF": 1},   # Task 5d: + U116 IOVDD
    ("+1V1_FIB", "DGND"): {"100nF": 3, "4.7uF": 1},
    ("MCU_VREG_AVDD", "DGND"): {"4.7uF": 1},
}
SHEET_CAPS = ({f"C{n}" for n in range(171, 223)} - {"C214"}) | {f"C{n}" for n in range(267, 274)}   # C214 burned, Task 5b item 3; C267-C273 Task 5d


def _pinmap(nets: dict[str, list[Node]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for name, nodes in nets.items():
        for n in nodes:
            out.setdefault(n.ref, {})[n.pin] = name
    return out


def _check_ic_pins(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    pm = _pinmap(nets)
    for ref, (value, pins) in IC_PINS.items():
        check(values.get(ref) == value, f"{ref}: expected Value {value!r}, found {values.get(ref)!r}")
        got = pm.get(ref, {})
        check(set(got) == set(pins), f"{ref} ({value}): pins {sorted(set(got) ^ set(pins), key=int)} differ from its datasheet's pin table")
        for pin, want in pins.items():
            net = got[pin]
            if want is NC:
                check(net.startswith("unconnected-"), f"{ref} ({value}) pin {pin} is on {net!r}, expected no connection")
            else:
                check(net == want, f"{ref} ({value}) pin {pin} is on {net!r}, expected {want!r}")
    return f"All {len(IC_PINS)} ICs, connectors and discretes on the sheet have every pin on its datasheet's net."


def _check_passives(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    pm = _pinmap(nets)
    back = [r for r in IC_PINS_T5B_BURNED + ("R299", "R300", "R303", "C214") if r in values]
    check(not back, f"{back}: burned by Task 5b item 3 (ruling 162 (d)), placed again")
    for ref, (value, pair) in PASSIVES.items():
        check(values.get(ref) == value, f"{ref}: expected Value {value!r}, found {values.get(ref)!r}")
        check(len(pm.get(ref, {})) == 2 and set(pm[ref].values()) == pair,
              f"{ref} ({value}) is across {sorted(set(pm.get(ref, {}).values()))}, expected {sorted(pair)}")
    return f"{len(PASSIVES)} role-bearing resistors and capacitors at their values, across their nets."


def _check_decoupling(nets: dict[str, list[Node]], values: dict[str, str]) -> str:
    pm = _pinmap(nets)
    seen: set[str] = set()
    for (rail, gnd), want in DECOUPLING.items():
        got: dict[str, int] = {}
        for ref in SHEET_CAPS:
            if ref in pm and set(pm[ref].values()) == {rail, gnd}:
                got[values[ref]] = got.get(values[ref], 0) + 1
                seen.add(ref)
        check(got == want, f"{rail}/{gnd}: decoupling on this sheet is {got}, expected {want}")
    rest = SHEET_CAPS - seen - set(PASSIVES)
    check(not rest, f"capacitors {sorted(rest)} are in no declared role")
    return f"Decoupling on {len(DECOUPLING)} rail pairs as declared; every one of C171-C222 but the burned C214 has a role."


def _check_no_pi_header(nets: dict[str, list[Node]]) -> str:
    pm = _pinmap(nets)
    sheet_nets = {n for ref in IC_PINS for n in pm.get(ref, {}).values()}
    shared = {"AGND", "DGND", "+12V", "-12V", "I2C_SDA", "I2C_SCL"}
    on_j7 = sorted(n for n in sheet_nets - shared if any(x.ref == "J7" for x in nets[n]))
    check(not on_j7, f"booth-fiber nets on the sync module's header J7: {on_j7} (the MCU takes no Pi GPIO)")
    return "No booth-fiber net reaches the sync module's header J7; the MCU joins only I2C_SDA/I2C_SCL."


def verify(nets: dict[str, list[Node]], values: dict[str, str]) -> list[str]:
    return [
        _check_ic_pins(nets, values),
        _check_passives(nets, values),
        _check_decoupling(nets, values),
        _check_no_pi_header(nets),
    ]


def _assert_fails(nets, values, expect: str, label: str) -> str:
    try:
        verify(nets, values)
    except CheckFailure as e:
        check(expect in str(e), f"self-test {label!r}: wrong complaint: {e}")
        return str(e)
    raise CheckFailure(f"self-test {label!r}: verify() did NOT raise")


def _move(nets, ref: str, pin: str, to: str) -> dict[str, list[Node]]:
    out = copy.deepcopy(nets)
    for name, nodes in out.items():
        hit = [n for n in nodes if n.ref == ref and n.pin == pin]
        if hit:
            out[name] = [n for n in nodes if n not in hit]
            out.setdefault(to, []).extend(hit)
            return out
    raise CheckFailure(f"self-test setup: {ref} pin {pin} not found")


def self_test(nets: dict[str, list[Node]], values: dict[str, str]) -> list[str]:
    results = []
    msg = _assert_fails(_move(nets, "U80", "1", "A_MIC2_DACO"), values, "U80 (DAC81404RHBT) pin 1", "U80 OUTA onto A_MIC2_DACO")
    results.append(f"A DAC output on the wrong channel's label: caught -- {msg}")
    msg = _assert_fails(_move(nets, "U80", "1", "A_MIC_DAC"), values, "U80 (DAC81404RHBT) pin 1", "U80 OUTA around the gate")
    results.append(f"A DAC output wired around the sentinel gate: caught -- {msg}")
    msg = _assert_fails(_move(nets, "U88", "1", "unconnected-(x)"), values, "U88 (TMUX6234PWR) pin 1", "SEL1 left floating")
    results.append(f"A gate select left floating (reads the reference forever): caught -- {msg}")
    msg = _assert_fails(_move(nets, "U88", "4", "A_MIC_DACO"), values, "U88 (TMUX6234PWR) pin 4", "S1B on the DAC")
    results.append(f"The reference and DAC throws swapped on a channel: caught -- {msg}")
    msg = _assert_fails(_move(nets, "U88", "15", "LINK_VALID"), values, "U88 (TMUX6234PWR) pin 15", "EN on LINK_VALID")
    results.append(f"The gate's EN on LINK_VALID (opens every switch when valid): caught -- {msg}")
    msg = _assert_fails(_move(nets, "D52", "3", "LINK_Q_HUB"), values, "D52 (BAT54S) pin 3", "both AND legs on HUB_RX")
    results.append(f"Both AND legs on the hub one-shot (heartbeat ignored): caught -- {msg}")
    msg = _assert_fails(_move(nets, "U90", "11", "+5V_FIB"), values, "U90 (74HCT123D) pin 11", "RD off the power-up RC")
    results.append(f"The heartbeat one-shot's RD tied high (may pulse at power-up, p.15 section 12.2): caught -- {msg}")
    drifted = dict(values) | {"R306": "470k"}
    msg = _assert_fails(nets, drifted, "R306", "REXT 220k -> 470k")
    results.append(f"A one-shot's REXT drifted (220k -> 470k, tW past 5 ms): caught -- {msg}")
    msg = _assert_fails(_move(nets, "U80", "3", "AGND"), values, "pin 3", "U80 SENSEPA to AGND")
    results.append(f"Remote sense left off the output: caught -- {msg}")
    msg = _assert_fails(_move(nets, "U78", "8", "unconnected-(x)"), values, "U78 (RP2354A) pin 8", "MCU off I2C_SCL")
    results.append(f"MCU's I2C SCL dropped: caught -- {msg}")
    msg = _assert_fails(_move(nets, "U78", "5", "DAC_LDAC"), values, "pin 5", "an unused GPIO wired")
    results.append(f"An unused GPIO wired to a net: caught -- {msg}")
    msg = _assert_fails(_move(nets, "U85", "3", "DGND"), values, "U85 (HFBR-1414TZ) pin 3", "LED cathode grounded")
    results.append(f"Transmitter LED cathode on DGND (always lit): caught -- {msg}")
    msg = _assert_fails(_move(nets, "U82", "13", "AADC_VINR"), values, "U82 (PCM1808PW) pin 13", "ADC channels swapped")
    results.append(f"Audio ADC's left input on the right channel: caught -- {msg}")
    msg = _assert_fails(_move(nets, "J60", "1", "MCU_SWDIO"), values, "J60", "SWD pins swapped")
    results.append(f"SWD header pin 1 on SWDIO: caught -- {msg}")
    drifted = dict(values) | {"R301": "22"}
    msg = _assert_fails(nets, drifted, "R301", "LED drive resistor 43 -> 22")
    results.append(f"LED drive resistor drifted (43 -> 22 ohm): caught -- {msg}")
    drifted = dict(values) | {"R289": "13.3k"}
    msg = _assert_fails(nets, drifted, "R289", "0.1 % resistor relaxed to 1 %")
    results.append(f"Difference-amp resistor relaxed from 0.1 %: caught -- {msg}")
    no_cap = copy.deepcopy(nets)
    no_cap["+12V"] = [n for n in no_cap["+12V"] if n.ref != "C190"]
    no_cap["AGND"] = [n for n in no_cap["AGND"] if n.ref != "C190"]
    msg = _assert_fails(no_cap, values, "+12V/AGND: decoupling", "a DAC's AVDD decoupler removed")
    results.append(f"A DAC81404 AVDD decoupler removed: caught -- {msg}")
    on_pi = copy.deepcopy(nets)
    on_pi["HUB_TX"] = list(on_pi["HUB_TX"]) + [Node("J7", "11", "GPIO17", "bidirectional")]
    msg = _assert_fails(on_pi, values, "header J7", "HUB_TX onto the Pi header")
    results.append(f"A fiber net on the Pi header: caught -- {msg}")
    msg = _assert_fails(_move(nets, "U110", "3", "+3V3_FIB"), values, "U110 (AFBR-2624Z) pin 3", "hub Rx VCC around its 1 uH")
    results.append(f"The hub receiver's VCC straight on the rail, past Figure 2's filter: caught -- {msg}")
    back = dict(values) | {"U84": "HFBR-1414TZ"}
    msg = _assert_fails(nets, back, "U84", "a burned hub-link ref back")
    results.append(f"A burned hub-link ref placed again: caught -- {msg}")
    return results


# ---------------------------------------------------------------------------
# The sheet's own text: label collisions, row pitch, instance paths.
# ---------------------------------------------------------------------------
_GLOBAL_LABEL_RE = re.compile(r'\(global_label "([^"]+)"[^\n]*\n\s*\(shape [^)]*\)\s*\n?\s*\(at ([-\d.]+) ([-\d.]+)')


def _check_no_coordinate_collisions(sch_text: str) -> str:
    coords: dict[tuple[float, float], set[str]] = {}
    for m in _GLOBAL_LABEL_RE.finditer(sch_text):
        coords.setdefault((round(float(m.group(2)), 3), round(float(m.group(3)), 3)), set()).add(m.group(1))
    check(len(coords) > 100, f"suspiciously few distinct label coordinates ({len(coords)}) -- is this {SHEET_NAME}?")
    collisions = {k: v for k, v in coords.items() if len(v) > 1}
    check(not collisions, f"{len(collisions)} coordinate(s) in {SHEET_NAME} carry more than one DISTINCT "
                          f"global-label net name -- a real electrical short: {list(collisions.items())[:5]}")
    return f"No coordinate collisions: all {len(coords)} distinct global-label positions in {SHEET_NAME} carry one net name each."


def self_test_collision(good: str) -> str:
    matches = list(_GLOBAL_LABEL_RE.finditer(good))
    first = matches[0]
    victim = next(m for m in matches if m.group(1) != first.group(1))
    bad = good[: victim.start(2)] + first.group(2) + " " + first.group(3) + good[victim.end(3):]
    try:
        _check_no_coordinate_collisions(bad)
    except CheckFailure as e:
        check("DISTINCT global-label net name" in str(e), f"wrong failure message: {e}")
        return str(e)
    raise CheckFailure("coordinate collision reintroduced did NOT raise")


def verify_instance_paths(sheet_text: str, breakout_text: str) -> str:
    root = find_root_uuid(breakout_text)
    check(find_root_uuid(sheet_text) != root, f"{SHEET_NAME}'s own uuid collides with breakout.kicad_sch's root uuid")
    prefix = find_sheet_instance_path(breakout_text, root, SHEETFILE)
    paths = find_all_instance_paths(sheet_text)
    check(len(paths) >= 80, f"only {len(paths)} instance paths in {SHEET_NAME}, expected 80 or more")
    bad = [p for p in paths if p != prefix]
    check(not bad, f"{len(bad)}/{len(paths)} component instance paths in {SHEET_NAME} do not resolve to the real ancestor chain ({prefix!r})")
    return f"All {len(paths)} component instance paths in {SHEET_NAME} resolve to {prefix!r}."


def self_test_instance_paths(sheet_text: str, breakout_text: str) -> str:
    prefix = find_sheet_instance_path(breakout_text, find_root_uuid(breakout_text), SHEETFILE)
    bad = sheet_text.replace(f'(path "{prefix}"', f'(path "/{find_root_uuid(sheet_text)}"', 1)
    check(bad != sheet_text, "self-test setup: no instance path to corrupt")
    try:
        verify_instance_paths(bad, breakout_text)
    except CheckFailure as e:
        check("do not resolve to the real ancestor chain" in str(e), f"wrong failure message: {e}")
        return str(e)
    raise CheckFailure("self-referential instance path did NOT raise")


def main() -> int:
    net_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NET_PATH
    if not net_path.exists():
        print(f"error: {net_path} does not exist. Regenerate with:")
        print("  kicad-cli sch export netlist --format kicadsexpr -o /tmp/breakout.net hardware/breakout/breakout.kicad_sch")
        return 1
    text = net_path.read_text()
    nets, values = parse_netlist(text), parse_component_values(text)
    print(f"parsed {len(nets)} nets, {len(values)} component values from {net_path}")
    sheet_text, breakout_text = DEFAULT_SHEET.read_text(), DEFAULT_BREAKOUT_SCH.read_text()
    steps = [
        ("PASS", lambda: verify(nets, values)),
        ("SELF-TEST PASS (negative controls fired as expected)", lambda: self_test(nets, values)),
        ("PASS", lambda: [_check_no_coordinate_collisions(sheet_text)]),
        ("SELF-TEST PASS", lambda: [f"coordinate collision reintroduced: caught -- {self_test_collision(sheet_text)}"]),
        ("PASS", lambda: [check_row_pitch_exceeds_2pin_span(sheet_text, SHEET_NAME)]),
        ("SELF-TEST PASS", lambda: [f"row-pitch collision reintroduced: caught -- {self_test_row_pitch(sheet_text, SHEET_NAME, min_instances=40)}"]),
        ("PASS", lambda: [verify_instance_paths(sheet_text, breakout_text)]),
        ("SELF-TEST PASS", lambda: [f"self-referential instance path: caught -- {self_test_instance_paths(sheet_text, breakout_text)}"]),
    ]
    for head, run in steps:
        try:
            lines = run()
        except CheckFailure as e:
            print(f"{'SELF-TEST ' if head.startswith('SELF') else ''}FAIL: {e}")
            return 1
        print(f"{head}:")
        for line in lines:
            print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
