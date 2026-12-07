"""Generator for hardware/breakout/sheets/intan-analog.kicad_sch -- the Intan's two analog
inputs. Rev B (2026-12-07, docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md §3.1,
§3.2, §4a item 10) replaced rev A's mux bank (this file was gen_breakout_mux_intan.py, Task
10c of docs/superpowers/plans/2026-08-13-breakout-pcb.md) with two fixed channels.

THE SHEET'S JOB: the base RHS controller has two analog inputs, and rev B gives them the two
photodiodes, fixed -- A_PD1 (task patch, stimulus onset) on INTAN_AO1 and A_PD2 (flip patch,
frame clock) on INTAN_AO2. No mux, no software state chooses the routing. Every other A_*
source still reaches the recording NI (analog-ni.kicad_sch); none reaches the Intan.

THE TAP is `A_PD1_NI_BUF`/`A_PD2_NI_BUF`, the U32C/U32D unity-gain followers the NI fan-out
already uses (design §4a item 10; finding M2, 2026-08-16, which moved rev A's mux taps to the
same nodes). The INA105 takes its signal on IN+ against AGND on IN-, so any series
resistance in that leg unbalances its 25k/25k bridge: CMRR falls to 1/(R_series/50k)
(datasheet-params.toml [ina105] note). An op-amp output has ~0.01 ohm of source impedance.
Tapping `A_PD1`/`A_PD2` instead -- behind the 1.6k anti-alias resistor -- would take the
CMRR to ~30 dB and load the 1.6k / 6.8nF filter with 50k, pulling about 3 % off the NI and
comparator copies.

WHY A DIFFERENCE AMPLIFIER: the Intan's analog inputs are single-ended BNC (spec Sec.5.5),
so the shield IS the return, and INTAN_GND is a genuinely isolated domain that can sit at a
different potential than AGND (spec Sec.5.3/8). Each INA105KU is wired as TI's ground-loop
breaker: "+" = the signal (AGND-referenced), "-" = AGND itself (the offset to reject), REF =
INTAN_GND (where the output lands), SENSE = OUT (unity gain), powered from ISO_P12/ISO_N12.
Output = A_PDn_NI_BUF - AGND + INTAN_GND.

ISOLATION: each INA105KU is the one part per channel that straddles the barrier by design --
its "-" pin on AGND, everything else in the INTAN_GND domain. No single PIN sits on both
sides, which is what check_breakout_power_netlist.py's pin-level isolation check (and
check_breakout_intan_analog_netlist.py's) asserts. The BNC shells go directly to INTAN_GND,
never AGND and never through a bond resistor: that shell is the Intan's own return.

REFERENCE DESIGNATORS: surviving parts keep their rev-A refs (design §4 item 5; global
constraints). Rev A's channel 1 and 2 were U39/U41 (INA105KU), R103/R104 (100R) and
C88/C89, C92/C93 (their ISO_P12/ISO_N12 decoupling); those are the parts kept, pinned here
explicitly. The removed refs (U38, U40, U42-U53, R105-R110, C86-C87, C90-C91, C94-C117,
J37-J42, J44) are never reused. The one dual BNC body is J43, the body design §3.2 does not
list as removed (it removes J37, J39 and J41); J44 is its burned second ref, exactly as
before (bnc_dual.py).

INA105KU pin roles (REF=1, "-"=2, "+"=3, V-=4, SENSE=5, OUT=6, V+=7, NC=8) are TI's SOIC-8
pinout, unchanged from rev A.

Run directly: `python3 hardware/gen/gen_breakout_intan_analog.py` (writes
hardware/breakout/sheets/intan-analog.kicad_sch). Requires hardware/breakout/breakout.kicad_sch.
"""
from pathlib import Path

from kicad_sch import (
    Sch,
    find_root_uuid,
    find_sheet_instance_path,
    pin_pos,
    write_project_stub,
)
from bnc_dual import BNC_DUAL_FOOTPRINT, DualBncAllocator  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "breakout" / "sheets"
BREAKOUT_ROOT_SCH = OUT.parent / "breakout.kicad_sch"
INTAN_ANALOG_SHEETFILE = "sheets/intan-analog.kicad_sch"  # exactly as gen_breakout.py's own
# SHEET_NAMES / f"sheets/{name}.kicad_sch" spells it.

# ---------------------------------------------------------------------------
# Footprints -- Amplifier_Difference/Connector_Coaxial/Device/Package_SO/wl-sync all
# already registered (Task 6/10a); no sym-lib-table/fp-lib-table changes needed.
# ---------------------------------------------------------------------------
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"
FOOTPRINT_SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"          # INA105KU
FOOTPRINT_BNC = BNC_DUAL_FOOTPRINT  # FINDING F6, 2026-08-15.
# Was Connector_Coaxial:BNC_PanelMountable_Vertical, whose connector axis is PERPENDICULAR
# to the PCB -- a 9.65 mm barrel hole straight through the board. On a 430 x 240 mm board
# lying flat in a 2U chassis those BNCs point at the lid, not at the panels all 31 are
# supposed to emerge from. It also cost ~5,650 mm2 of pad and ~2,270 mm2 of removed copper
# on EVERY layer, punched through a mixed-signal board carrying five ground domains.
#
# Now a right-angle DUAL jack with independently isolated shells (Amphenol RF 031-6575),
# two ports per body. See hardware/gen/bnc_dual.py for the pairing and why no refdes moved,
# and check_footprint_geometry.py for the assertions that keep the four signal pads
# independent -- which is what the ten separately-routed per-connector shields depend on.

# ---------------------------------------------------------------------------
# Layout grid -- 1.27mm (KiCad's schematic connection grid), the GRID() helper every
# generator in this project uses.
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


Y0 = GRID(40)
ROW_DY = GRID(63.5)  # rev A's pitch, kept: it was sized for the 38.1mm-tall ADG1206 and
# leaves the INA105KU/resistor/BNC rows far apart.

X_DIFFAMP = GRID(120)     # INA105KU column
X_R_OUT = GRID(150)       # 100R series (diffamp output -> BNC)
X_BNC = GRID(175)         # Intan analog-out BNC column
DECOUPLE_DX = GRID(15.24)
DECOUPLE_DY = GRID(5.08)  # Device:C's pins reach +-3.81mm locally: 8.89mm of Y-reach

X_NOTE1, Y_NOTE1 = GRID(210), GRID(20)
X_NOTE2, Y_NOTE2 = GRID(210), GRID(110)
NOTE_DY = GRID(5.08)

# ---------------------------------------------------------------------------
# Channel contract -- design §3.1: Intan analog in 1 = A_PD1, analog in 2 = A_PD2, each
# tapped at its NI buffer (design §4a item 10).
# ---------------------------------------------------------------------------
CHANNELS = [
    # (n, source net, INA105, 100R, +rail cap, -rail cap)
    (1, "A_PD1_NI_BUF", "U39", "R103", "C88", "C89"),
    (2, "A_PD2_NI_BUF", "U41", "R104", "C92", "C93"),
]
BNC_BODY = "J43"

# INA105 pin roles -- TI's SOIC-8 pinout.
INA105_REF = "1"
INA105_MINUS = "2"
INA105_PLUS = "3"
INA105_VNEG = "4"
INA105_SENSE = "5"
INA105_OUT = "6"
INA105_VPOS = "7"


# ---------------------------------------------------------------------------
# Low-level helpers -- duplicated from prior generators' own lbl()/two_pin() rather than
# imported: kicad_sch.py, not any one generator, is this project's shared machinery.
# ---------------------------------------------------------------------------


def lbl(sch, x, y, pins, pin_num, net):
    px, py = pin_pos(x, y, pins[pin_num])
    sch.label(net, px, py)


def two_pin(sch, libname, symname, ref, value, x, y, net1, net2, footprint=""):
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint)
    lbl(sch, x, y, pins, "1", net1)
    lbl(sch, x, y, pins, "2", net2)
    return ref


def decouple(sch, ref, x, y, rail, gnd):
    """`gnd` is required, not defaulted: every IC on this sheet lives in the INTAN_GND
    domain, and a hardcoded AGND default is exactly the mistake the isolation check exists
    to catch."""
    return two_pin(sch, "Device", "C", ref, "100nF", x, y, rail, gnd, footprint=FOOTPRINT_C_SMALL)


# ---------------------------------------------------------------------------
# One difference-amplifier + output stage
# ---------------------------------------------------------------------------


def diffamp_channel(sch, y, n, source, da_ref, r_ref, c_pos, c_neg):
    """INA105KU ("+"=source, "-"=AGND, REF=INTAN_GND, SENSE=OUT, ISO_P12/ISO_N12) -> 100R ->
    INTAN_AO{n} -> one port of the J43 body (shell to INTAN_GND). Returns the BNC ref."""
    apins = sch.place(
        "Amplifier_Difference", "INA105KU", da_ref, "INA105KU", X_DIFFAMP, y, footprint=FOOTPRINT_SOIC8,
    )
    buf_net = f"INTAN_AO{n}_BUF"
    lbl(sch, X_DIFFAMP, y, apins, INA105_REF, "INTAN_GND")   # output lands in INTAN_GND
    lbl(sch, X_DIFFAMP, y, apins, INA105_MINUS, "AGND")      # the offset being rejected
    lbl(sch, X_DIFFAMP, y, apins, INA105_PLUS, source)       # the photodiode, at its NI buffer
    lbl(sch, X_DIFFAMP, y, apins, INA105_VNEG, "ISO_N12")
    lbl(sch, X_DIFFAMP, y, apins, INA105_SENSE, buf_net)     # unity gain: SENSE=OUT
    lbl(sch, X_DIFFAMP, y, apins, INA105_OUT, buf_net)
    lbl(sch, X_DIFFAMP, y, apins, INA105_VPOS, "ISO_P12")
    # pin 8 (NC) typed no_connect in the library itself -- no marker needed.
    decouple(sch, c_pos, X_DIFFAMP - DECOUPLE_DX, y - DECOUPLE_DY, "ISO_P12", "INTAN_GND")
    decouple(sch, c_neg, X_DIFFAMP - DECOUPLE_DX, y + DECOUPLE_DY, "ISO_N12", "INTAN_GND")

    final_net = f"INTAN_AO{n}"
    two_pin(sch, "Device", "R", r_ref, "100", X_R_OUT, y, buf_net, final_net, footprint=FOOTPRINT_R)
    bnc_ref, centre, shell = DualBncAllocator.for_sheet(sch).place_port(
        sch, f"Intan analog output {n} (BNC)", X_BNC, y, footprint=FOOTPRINT_BNC,
    )
    sch.label(final_net, *pin_pos(X_BNC, y, centre))
    sch.label("INTAN_GND", *pin_pos(X_BNC, y, shell))
    return bnc_ref


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------


def build() -> tuple[Sch, dict]:
    breakout_text = BREAKOUT_ROOT_SCH.read_text()
    breakout_root_uuid = find_root_uuid(breakout_text)
    instance_path = find_sheet_instance_path(breakout_text, breakout_root_uuid, INTAN_ANALOG_SHEETFILE)
    # Every ref on this sheet is pinned explicitly (CHANNELS, BNC_BODY), so nothing here
    # depends on a counter. The J counter alone is seeded, because bnc_dual.py's allocator
    # takes the body ref from next_ref("J"): 42 makes it J43 (and burns J44, as rev A did).
    sch = Sch(project="breakout", instance_path_prefix=instance_path, ref_start={"J": 42})
    refs: dict = {"diffamp": [], "bnc": []}

    for i, (n, source, da_ref, r_ref, c_pos, c_neg) in enumerate(CHANNELS):
        y = GRID(Y0 + i * ROW_DY)
        bnc_ref = diffamp_channel(sch, y, n, source, da_ref, r_ref, c_pos, c_neg)
        assert bnc_ref == BNC_BODY, f"channel {n} landed on {bnc_ref}, expected {BNC_BODY}"
        refs["diffamp"].append(da_ref)
        refs["bnc"].append(bnc_ref)

    for line_idx, line in enumerate([
        "Intan analog inputs (rev B, 2026-12-07) -- the base RHS controller's two analog",
        "inputs, fixed: INTAN_AO1 = A_PD1 (task patch, stimulus onset), INTAN_AO2 = A_PD2",
        "(flip patch, frame clock). No mux; no software state chooses the routing (design",
        "Sec.3.1). Every other A_* source reaches the recording NI only.",
        "",
        "Each channel taps A_PDn_NI_BUF, the U32 follower the NI fan-out already uses, not",
        "A_PDn: the INA105's 25k/25k bridge loses CMRR to any series R in its + leg, and",
        "tapping behind the 1.6k anti-alias resistor would also load that filter with 50k",
        "(design Sec.4a item 10). INA105KU -> 100R -> INTAN_AOn -> one port of J43.",
    ]):
        sch.text(line, X_NOTE1, Y_NOTE1 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "EACH INA105KU STRADDLES THE ISOLATION BARRIER BY DESIGN -- its '-' pin reads AGND",
        "(the offset it rejects) while its power (ISO_P12/ISO_N12), REF and SENSE/OUT sit",
        "in INTAN_GND. Checked PIN-level: no single pin is on both sides. REF is never on",
        "AGND. Output = A_PDn_NI_BUF - AGND + INTAN_GND: TI's ground-loop-breaker circuit.",
        "",
        "J43's shells go DIRECTLY to INTAN_GND, never AGND and never through a bond",
        "resistor: the Intan's single-ended BNC input uses its shield as its return.",
    ]):
        sch.text(line, X_NOTE2, Y_NOTE2 + line_idx * NOTE_DY)

    return sch, refs


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "intan-analog.kicad_sch"
    sch_path.write_text(sch.render(paper="A2"))
    write_project_stub(OUT.parent / "breakout.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
