"""Generator for hardware/breakout/sheets/opto-intan.kicad_sch -- Task 11 (Step 2) of
docs/superpowers/plans/2026-08-13-breakout-pcb.md (.superpowers/sdd/2026-08-13-breakout-pcb/
task-11-brief.md). This is the galvanic barrier between the rig-side (DGND) domain and the
Intan domain's own isolated ground (INTAN_GND): 5 outbound channels (DGND -> INTAN_GND) and
1 inbound channel (INTAN_GND -> DGND, RHS_STIM_OUT, the one signal originating inside the
Intan domain), all six terminating on their own panel BNC.

REV B (2026-12-07, docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md §3.1, §3.2).
The Intan is the base RHS controller, with two digital inputs and one digital output, so
this sheet now carries 2 outbound channels (BARCODE_INTAN, STIM_TRIG_INTAN) and the 1
inbound (RHS_STIM_OUT), all on U65, the ACSL-6420:
  ch1 (1->2) BARCODE_INTAN_BUF -> BARCODE_INTAN     LED R173, pull-up R174, series R205
  ch2 (1->2) STIM_TRIG_INTAN_BUF -> STIM_TRIG_INTAN_N -> U75 (inverting) -> STIM_TRIG_INTAN
                                                    LED R179, pull-up R180, series R208
  ch3 (2->1) RHS_STIM_ISO_BUF -> RHS_STIM_OUT        LED R183, pull-up R184
  ch4 (2->1) spare, OPTO_INTAN_SPARE2_*              LED R185, pull-up R186

STIM TRIGGER FAILS SAFE (rev B Task 4, 2026-12-07). STIM_TRIG_INTAN fires electrical
microstimulation in a live animal, so it must never assert on its own. Channel 2 was wired
like every other channel on the board -- LED anode on +5V, cathode on the buffer output --
which makes "LED OFF" mean "trigger" (ACSL-6xx0 truth table, AV02-0235EN p.4: LED OFF ->
output H). Losing +5V while ISO_5V still held up, or ISO_5V passing through the range
where the detector is unpowered (output off, pulled up to the rising/falling rail), both
put a HIGH on the Intan's input. The Task 4 simulation (prefab/spice/revb_stim, 864 runs
over datasheet corners) showed it in every power-up and power-down corner: up to 5.0 V on
the BNC, above the Intan's 0.8 V VIL for up to 211 us on a 1 ms power-up ramp, 12 ms on a
50 ms one, and 7.5-20 ms at power-down.
So channel 2 alone is turned round:
  - its LED is SOURCED: STIM_TRIG_INTAN_BUF -[R179 274R]-> ANODE2, CATHODE2 on DGND. The LED
    is lit only while the buffer, powered from +5V, actively drives HIGH -- i.e. only
    while the task PC asserts the trigger and +5V is up. "LED on" means "trigger".
  - its output (now STIM_TRIG_INTAN_N, active LOW) is inverted by U75, the ISO_5V buffer,
    which becomes an SN74AHCT540PW (the inverting twin of the '541: same TSSOP-20 pinout,
    TI SCLS268N p.3 and p.7). With the LED dark the open collector is off, R180 holds
    U75's input at its own supply, and an inverter whose input sits at its own VCC cannot
    drive HIGH at any VCC -- so STIM_TRIG_INTAN is LOW whenever the LED is dark, whether
    because the trigger is idle, J3 is unplugged, +5V is gone or ISO_5V is ramping.
  - R263 (10k) pulls STIM_TRIG_INTAN to INTAN_GND, for the one state U75 cannot cover:
    ISO_5V off, where the Intan's own 1 Mohm input (return unspecified) is otherwise all
    that sets the line. See STIM_TRIG_PULLDOWN_REF.
  - The Intan still sees an active-HIGH trigger on the same J46 port.
The inbound RHS_STIM channel keeps its polarity through U75 by going through TWO inverting
stages (ch0, then ch1/ch2 paralleled); its LED and resistors are unchanged.
The 2 + 2 direction split is the part's own (Broadcom AV02-0235EN); the map is the
builder's call within it (design §3.2). Each surviving resistor keeps the ref it had on
its signal in rev A. Removed with U64 (the ACSL-6400 that carried EVT_STROBE, BARCODE,
RWD_CMD and RWD_DLVR): R171-R172, R175-R178 (its other LED and pull-up resistors), C139-C140
(its bypass), R181-R182 (rev A's ch2 spare, which ch2 now uses), R204, R206 and R207 (the
dropped channels' BNC series resistors) and J48 (J49 burned). The Intan BNC set is two
bodies on this sheet: J46 = (BARCODE_INTAN, STIM_TRIG_INTAN) and J50 = (RHS stim status in,
spare). Design §3.2 lists J46 among the removed bodies, but it also requires three Intan
bodies in all, and with intan-analog's J43 these two are the only way to get there.
EVT_STROBE, RWD_CMD and RWD_DLVR still reach the recording NI (opto-ni.kicad_sch).

The paragraphs below are rev A's account (Task 11), kept for its derivations; where they
count channels, packages or ISO_5V loads, the rev-B numbers above and in
hardware/datasheet-params.toml supersede them.

PART MIX -- A CORRECTION FOUND BY THIS TASK'S OWN PIN-LEVEL VERIFICATION, not assumed going
in: one Broadcom ACSL-6400 (quad, all-in-one -- same part opto-ni.kicad_sch uses, 4
channels, all outbound: EVT_STROBE_BUF/BARCODE_PI/RWD_CMD_BUF/RWD_DLVR) PLUS one ACSL-6420
("quad, bi-directional 2/2" -- a DIFFERENT part, not a second ACSL-6400). Why: an all-in-one
part's four channels all share ONE VDD/GND domain on the OUTPUT (detector) side (confirmed
against Broadcom AV02-0235EN's own Figure 4/10 -- see gen_wl_sync_lib.py's own "ACSL-6400"
comment). This sheet's own second package needs ONE outbound channel (STIM_TRIG_BUF) and
ONE inbound channel (RHS_STIM_OUT) SIMULTANEOUSLY -- opposite directions. Forcing both into
a second all-in-one package would put one channel's own isolated-side output on the
non-isolated VDD/GND pins (or vice versa) -- not a tolerance problem, a topology one, the
same "plausible but wrong" failure class this project's own lib_symbols constraint-1 gotcha
warns about, one level up (part-class choice, not pin mislabeling). ACSL-6420's own 2/2
bidirectional split (Broadcom AV02-0235EN Figure 6/12, cross-confirmed the same way -- see
gen_wl_sync_lib.py's own "ACSL-6420" comment) is built for exactly this: 2 channels one
direction (own VDD1/GND1 on the LED side, VDD2/GND2 on the output side), 2 the reverse.
Channel 1 (direction 1->2) carries STIM_TRIG_BUF; channel 3 (direction 2->1) carries
RHS_STIM_OUT; channels 2 and 4 are the genuine spares (one per direction), matching this
task's own "one quad plus two channels of a second package" text once the direction split
is accounted for. Total across both opto sheets: 7xACSL-6400 + 1xACSL-6420 = eight quad
packages, matching the corrected 30-channel count (task-11-brief.md's own "Corrections").

TOPOLOGY -- non-inverting, same reasoning and same technique as opto-ni.kicad_sch's own
(see that generator's own module docstring for the full derivation): the LED's FIXED end
ties to the LOCAL "high" rail on ITS OWN side (the DGND-side +5V for an outbound channel's
LED, or ISO_5V for the inbound channel's own LED, which lives on the Intan side), and the
CATHODE is driven directly from the signal net. Every one of this sheet's 6 real channels
(plus 2 spares) uses this uniformly. (Rev B: except the stim trigger, channel 2 -- see
STIM TRIGGER FAILS SAFE above.)

LED DRIVE CURRENT: TWO values as of finding F1 (2026-08-16) -- 249R (E96) on the LEDs fed
from +5V and 301R (E96) on the two fed from ISO_5V. Was a single 430R, matching
opto-ni.kicad_sch's own then-value; see that generator's own LED DRIVE CURRENT paragraph
for why 430R under-drove every LED on this board, and LED_R_OHMS_MAIN/LED_R_OHMS_ISO below
for why THIS sheet -- the only one with LEDs on both rails -- needs two values rather than
one. Both parts are the SAME Broadcom family with identical LED/detector electrical specs,
confirmed directly against AV02-0235EN, which covers the whole ACSL-6xx0 family in one set
of Electrical/Switching Specification tables, so the rail -- not the part -- is what
differs between the two values.

PULL-UPS: 3.9k -- FIX ROUND 2 (see .superpowers/sdd/2026-08-13-breakout-pcb/
task-11-report.md's own "Fix round 2" section), corrected from this sheet's original 10k.
The original 10k was justified ONLY as "matches the NI-side choice ... for consistency" --
never checked against ACSL-6400/ACSL-6420's own datasheet pull-up maximum, the SAME gap fix
round 1 already found and corrected on opto-ni.kicad_sch (RL-max = 4k). RE-VERIFIED DIRECTLY
against Broadcom AV02-0235EN here, not inferred from that sibling sheet: the datasheet's own
"Recommended Operating Conditions" table (p.10) is ONE SINGLE TABLE covering the WHOLE
ACSL-6xx0 family (ACSL-6210/6300/6310/6400/6410/6420 -- the Device Selection Guide's own
six-part list, p.2) with no per-device split anywhere in the document -- the Electrical/
Switching Specification tables that follow split only by SUPPLY VOLTAGE range (3.0-3.6V vs.
4.5-5.5V), never by part number. The output stage RL-max characterizes (the open-collector
Schottky-clamped transistor fed by the two-stage detector amplifier) is schematically
IDENTICAL across every family member and every channel of every member (datasheet Figures
7-12: the same shield/amplifier/output-transistor block redrawn once per channel, regardless
of which VDD/GND pair feeds it) -- so RL-max = 4k binds ACSL-6420's own VO1-VO4 pins exactly
as it binds ACSL-6400's, on BOTH this sheet's own packages, not only the one opto-ni.kicad_sch
also happens to use. 3.9k (E24) is the largest standard value at or under that 4k limit --
independently re-derived from the same datasheet fact, not copied from opto-ni.kicad_sch's
own already-fixed value (the two sheets landing on the identical number is a consequence of
both drawing on the identical output stage and the identical E24 rounding rule, not an
assumption that one sheet's answer transfers unchecked to the other).

THE NI-SIDE 250mA CONNECTOR BUDGET ARGUMENT DOES NOT TRANSFER HERE, and is deliberately not
reused: this sheet's own output side runs from the board's OWN isolated ISO_5V rail (an
on-board LD1117S50TR_SOT223 LDO, POWER below), never from NI's 250mA-budgeted connector, so
there is no 250mA ceiling on this sheet at all. The reason to move off 10k is purely that a
stated datasheet maximum is a datasheet maximum -- independent of whether the resulting
current happens to fit any particular budget.

ISO_5V/ISO_P12 BUDGET, CHECKED FROM SCRATCH -- not assumed to inherit opto-ni's own headroom
figures, which are computed against a completely different rail with a completely different
channel mix. This sheet's own 6 ISO_5V-referenced pull-ups (Package A's 4 outbound channels
plus Package B's own channel 1/STIM_TRIG_BUF and channel 2/spare -- channels 3/4's own
pull-ups sit on +5V instead, see PART MIX/TOPOLOGY above) cost 6 x 5V/3.9k = ~7.7mA at 3.9k
versus 6 x 5V/10k = ~3.0mA at 10k -- a ~4.7mA delta, this fix's own real marginal cost.
Against ISO_5V's OTHER real loads -- 6 channels' worth of the detector IC's own supply
current (IDDL/IDDH, Broadcom AV02-0235EN's Electrical Specifications table, 4.5-5.5V range:
5.8 typ/10.5 max mA per channel when LOW, 3.8 typ/7.5 max mA when HIGH) drawn through Package
A's shared VDD/GND and Package B's own VDD2/GND2, plus channels 3/4's own LED forward current
(~10.5mA each at F1's 301R, drawn from ISO_5V through their own R_LED -- see LED DRIVE
CURRENT above; it was ~7.33mA each at the pre-F1 430R, and this paragraph's totals are
RE-DERIVED for the new value rather than left stale) when asserted -- worst case (all 6
detector channels LOW and both LEDs on simultaneously) is ~91mA at 3.9k versus ~87mA at 10k;
typical (datasheet typ figures) ~63mA versus ~59mA. That current reaches ISO_P12 through the
LD1117S50TR_SOT223 LDO as approximately the same input current (a linear regulator, no
switching-conversion ratio), where it joins mux-intan.kicad_sch's own 8 INA105KU difference
amplifiers (~2mA each per task-7-report.md's own brief-derived estimate, ~16mA total) on the
SAME TPS7A4901-regulated ISO_P12 rail (150mA rating, gen_breakout_power.py's own
_place_isolated_supply()) -- worst case ~107-122mA total against that 150mA cap, ~28-43mA of
real headroom either way. F1's own marginal cost here is the ~6.3mA the two ISO_5V LEDs gain
(2 x 10.5 vs 2 x 7.33), and the pull-up fix's was the ~4.7mA delta -- neither is the whole
~91mA figure. Note finding F5 proposes replacing this LDO with a second TMA-0505S, which
retires this budget entirely; these numbers describe the board as it stands, not as F5 would
leave it.

Every pull-up on THIS sheet -- 6 ISO_5V-referenced ones (Package A's 4 outbound channels
plus Package B's own channel 1/STIM_TRIG_BUF and channel 2/spare) and 2 +5V-referenced ones
(Package B's own channel 3/RHS_STIM_OUT and channel 4/spare) -- is 3.9k.

POWER -- ISO_5V, a NEW rail this sheet creates: an LD1117S50TR_SOT223 (Regulator_Linear,
the SAME family/package Task 7's own +3V3 stage already uses, just the 5V-fixed sibling)
regulating ISO_P12 down to 5V, referenced to INTAN_GND. ISO_P12/ISO_N12 themselves are
+-12V (Task 7) -- too high for the ACSL-6400/6420 family's own 5.5V absolute-maximum VDD, so
this sheet cannot power its own output stages directly off them the way the Intan
difference amplifiers (mux-intan.kicad_sch) do. Only ISO_P12 is consumed (a single positive
LDO input); ISO_N12 is not needed by this sheet's own digital-only logic supply.

RHS_STIM_OUT'S OWN INBOUND INPUT PROTECTION: a real Intan-domain BNC (this board's own
established isolated-BNC convention), 100R series + BAT54S clamp to ISO_5V/INTAN_GND --
"every panel input carries series resistance and clamp diodes to the rails" (this project's
own global constraint), reused verbatim from gen_breakout_taskpc_digital.py's own
bidirectional_clamp() topology, referenced to THIS sheet's own local rails (ISO_5V/
INTAN_GND) rather than the DGND-domain +5V/DGND those calls use, since this signal enters
the Intan/isolated domain, not the DGND one. Its assumed logic sense (active-HIGH,
TTL/CMOS-compatible, matching this design's other event lines' own convention) is an
on-sheet-flagged ASSUMPTION about real, external, third-party Intan/RHS hardware this
project has no datasheet for -- the same class of residual RWD_CMD's own polarity already
carries elsewhere in this project (taskpc-digital.kicad_sch), stated explicitly rather than
guessed silently.

CROSS-SHEET CONSEQUENCE, NOT A SCOPE OVERRUN (same class Task 8/9/10d already established a
precedent for): taskpc-digital.kicad_sch's own temporary PWR_FLAG on RHS_STIM_OUT -- placed
at Task 8 because nothing drove that net yet -- is deleted HERE (this sheet's own build(),
via a small, explicit, separately-documented edit to gen_breakout_taskpc_digital.py), the
moment this sheet wires a real open_collector driver (ACSL-6420's own VO3 pin) onto it,
exactly as that generator's own docstring already specified this cleanup as required.
check_breakout_pi_interface_netlist.py's own BARCODE_PI fan-out count moves 6->7 here (this
sheet's own real load, following opto-ni.kicad_sch's own 5->6).

Non-negotiables (task-11-brief.md's own numbering):
  1. lib_symbols via kicad_sch.py's own extract_symbol()/ensure_lib_symbol() only.
  2. (instances path ...) read from breakout.kicad_sch's own committed text.
  3. Refdes seeding clears ALL EIGHT already-committed siblings (power, taskpc-digital,
     pi-interface, analog-frontend, analog-ni, mux-intan, comparators, opto-ni) via
     merge_max_refs() -- opto-ni is the newest sibling, committed separately per this
     task's own instruction, and its own real reference usage must be cleared too.
  4. Coordinate collisions -- same independent per-channel row-Y technique opto-ni.kicad_sch
     established (CH_ROW_DY below), not derived from either ACSL package's own internal pin
     geometry -- see that generator's own module comment for the exact collision class this
     avoids (Device:R's own 7.62mm pin span is exactly 3x this package family's 2.54mm row
     pitch).
  5. Every pin map (ACSL-6400, ACSL-6420, BAT54S, LD1117S50TR_SOT223) verified pin-by-pin
     against the real datasheet or, for stock KiCad symbols, cross-checked directly against
     the raw library text -- see above and gen_wl_sync_lib.py's own module comment.
  6. No footprint-pad-adjacency dependency on this sheet.

Run directly: `python3 hardware/gen/gen_breakout_opto_intan.py` (writes
hardware/breakout/sheets/opto-intan.kicad_sch). Requires hardware/breakout/breakout.kicad_sch
and all eight sibling sheets (power, taskpc-digital, pi-interface, analog-frontend,
analog-ni, mux-intan, comparators, opto-ni) to already exist on disk.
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
# The already-committed sibling sheet paths are no longer read: build()'s own
# ref_start is PINNED (F1 task, 2026-08-16 -- see build()), not re-derived live
# from them at generation time. Same treatment, and same reason, as
# gen_breakout_pi_interface.py's own.

OUT = Path(__file__).resolve().parent.parent / "breakout" / "sheets"
BREAKOUT_ROOT_SCH = OUT.parent / "breakout.kicad_sch"
OPTO_INTAN_SHEETFILE = "sheets/opto-intan.kicad_sch"

# ---------------------------------------------------------------------------
# Footprints -- Device/Package_SO/wl-sync/Regulator_Linear/Package_TO_SOT_SMD/Diode/
# Connector_Coaxial all already registered (Task 6/7/8/9/10a); no new sym-lib-table/
# fp-lib-table entries needed for this sheet.
# ---------------------------------------------------------------------------
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"
FOOTPRINT_C_BULK = "Capacitor_SMD:C_1206_3216Metric"
FOOTPRINT_ACSL = "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm"
FOOTPRINT_SOT223 = "Package_TO_SOT_SMD:SOT-223-3_TabPin2"
FOOTPRINT_TSSOP20 = "Package_SO:Texas_PW0020A_TSSOP-20_4.4x6.5mm_P0.65mm"  # U75, the
# inbound stim buffer (finding F2) -- the SAME real stock footprint every other
# SN74AHCT541PW on this board already uses.
FOOTPRINT_NETTIE = "NetTie:NetTie-2_SMD_Pad2.0mm"  # NT4 (finding F5) -- the SAME
# 2.0mm-pad variant power.kicad_sch already uses for NT1/NT2/NT3.
FOOTPRINT_DCDC_SIP6 = "Converter_DCDC:Converter_DCDC_TRACO_TMR-1-xxxx_Single_THT"  # TMR
# 1-0511 (finding F5) -- real stock KiCad footprint for Traco's own SIP-6 outline,
# 17.0 x 11.0 mm, through-hole and hand-solderable like the TMA the NI-side fallback
# already uses. NOT the same footprint as that TMA: the TMR 1 is SIP-6 on a different
# pin pattern (2.54 / 5.08 / 2.54 / 2.54 mm), so they are not interchangeable in layout.
# U63's EN 55032 class A input filter (layout task L1, 2026-11-20) -- the three packages
# Traco's own filter table names for the TMR 1-05xx row: C1 "1210", C2 "1808", L1 "SR0302"
# (TMR 1(SM) Series "EMI Consideration", rev. 2021-12-15, p.1; see place_iso_5v_supply()).
FOOTPRINT_C_1210 = "Capacitor_SMD:C_1210_3225Metric"
FOOTPRINT_C_1808 = "Capacitor_SMD:C_1808_4520Metric"
FOOTPRINT_L_0302 = "Inductor_SMD:L_Ferrocore_DLG-0302"  # stock KiCad land pattern for a
# 3.0 x 2.8 x 2.5 mm "0302" drum inductor: two 1.4 x 3.0 mm pads on 2.2 mm centres. That is
# the Bourns SDR0302 datasheet's own "Recommended Layout" exactly (two 3.0 x 1.4 mm pads,
# 0.8 mm apart -> 2.2 mm centres), and the SDR0302's body is 3.0 x 2.8 x 2.5 mm, so the
# Ferrocore-named footprint is the right one for the Bourns part fitted here. Compared pad
# by pad against both documents, not taken from the name.
FOOTPRINT_SOT23 = "Package_TO_SOT_SMD:SOT-23"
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
# Layout grid -- 1.27mm (KiCad's schematic connection grid), same GRID() helper every
# generator in this project uses.
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


Y0 = GRID(20)
PKG_DY = GRID(50.8)  # same pitch opto-ni.kicad_sch uses; clears both packages' own
# 8-row (+-8.89mm) pin bands with the same margin.

X_LEDR = GRID(20)
X_PKG = GRID(90)     # both ACSL6400 and ACSL6420 share the same build_ic_symbol() own
# half_w (10*2.54=25.4mm), so the same column serves both packages identically.
X_PULLUP = GRID(165)
X_BNC, Y_BNC0 = GRID(230), GRID(20)  # 6 BNCs, one per channel (5 outbound + 1 inbound),
# stacked with LOAD_DY below -- own column, clear of X_PULLUP.
LOAD_DY = GRID(25.4)

X_LDO, Y_LDO = GRID(300), GRID(20)   # ISO_5V regulator block -- own column.
X_CLAMP, Y_CLAMP = GRID(230), GRID(200)  # RHS_STIM_OUT's own inbound protection --
# below the 6 BNCs' own stack (last BNC at Y_BNC0+5*25.4=147, clear of 200).

# Per-channel resistor row Y, independent of either ACSL package's own internal pin
# geometry -- see module docstring / gen_breakout_opto_ni.py's own CH_ROW_DY comment for
# the exact collision class this avoids (Device:R's own 7.62mm span is exactly 3x this
# package family's 2.54mm row pitch).
CH_ROW_DY = GRID(15.24)

DECOUPLE_DX = GRID(15.24)
DECOUPLE_DY = GRID(5.08)

X_NOTE1, Y_NOTE1 = GRID(370), GRID(20)
X_NOTE2, Y_NOTE2 = GRID(370), GRID(110)
X_NOTE3, Y_NOTE3 = GRID(370), GRID(200)
X_NOTE4, Y_NOTE4 = GRID(370), GRID(290)
NOTE_DY = GRID(5.08)

# Rev A's package A (an ACSL-6400) left in rev B; see the module docstring, REV B.

# ACSL-6420 (package B, bi-directional 2/2) -- Broadcom AV02-0235EN Figure 6/12, both
# agree exactly (see gen_wl_sync_lib.py's own "ACSL-6420" comment for the full account).
# Direction "1->2": LED on VDD1/GND1, output (VOx) on VDD2/GND2.
ACSL6420_DIR_1TO2 = {
    1: ("5", "6", "11"),  # ch1: ANODE1, CATHODE1, VO1
    2: ("7", "8", "10"),  # ch2 (rev B: stim trigger): ANODE2, CATHODE2, VO2
}
# Direction "2->1": LED on VDD2/GND2, output (VOx) on VDD1/GND1.
ACSL6420_DIR_2TO1 = {
    3: ("14", "13", "3"),  # ch3: ANODE3, CATHODE3, VO3
    4: ("16", "15", "2"),  # ch4 (spare): ANODE4, CATHODE4, VO4
}
ACSL6420_PIN_GND1 = "1"
ACSL6420_PIN_VDD1 = "4"
ACSL6420_PIN_GND2 = "9"
ACSL6420_PIN_VDD2 = "12"

# FINDING F1 (parametric-audit.md), 2026-08-16 -- TWO values, selected by which rail the
# LED's anode hangs from. See gen_breakout_opto_ni.py's own LED_R_OHMS comment for the
# derivation of the 249R figure; what is specific to THIS sheet is that it is the only one
# with LEDs on BOTH rails, so it is the sheet where a single value is actually wrong:
#
#   +5V     reaches its LEDs through F4 (polyfuse) and D3 (SS14) -- 0.38-0.45V of series
#           drop, so the anode sits at 4.55-4.62V and needs 249R to clear the 8mA floor.
#   ISO_5V  is regulated locally, on the isolated side, with NOTHING in series. The same
#           249R there would deliver 15.1mA best case -- past the 15mA ABSOLUTE maximum
#           (AV02-0235EN Absolute Maximum Ratings, average forward input current per
#           channel). 301R gives 8.8-12.5mA: both bounds clear.
#
# This is exactly the trap the original single 430R hid. One value looked consistent
# across the sheet and was wrong in opposite directions on the two rails -- starving the
# +5V channels while, at any value chosen to fix them, over-driving the ISO_5V ones.
# Rev B three-sided Task 6, fix before review (ruling 161 (l), 2026-12-19): Q10, a PFET, replaced
# D3, so +5V's series drop is 0.03-0.05 V and the two rails want the SAME value: +5V's sunk LEDs
# 249R -> 301R (window 257-323R; 249R would give 15.5 mA best case), and the sourced stim LED
# 237R -> 274R (window 257-291R; 8.5 mA worst case, 14.1 mA best case). [plus5v_budget] holds the
# arithmetic; test_netlist.py checks 15 and 16 and test_plus5v_budget_led_figures derive it.
LED_R_OHMS_MAIN = "301"  # E96 -- LEDs fed from +5V (through F4/Q10)
LED_R_OHMS_ISO = "301"   # E96 -- LEDs fed from ISO_5V (locally regulated, no series drop)
# Rev B Task 4: the stim LED is SOURCED by the U10/U72 pair on +5V, so its loop loses the
# buffer's high-side drop -- VCC - VOH = 4.5 - 3.8 = 0.7 V at -8 mA over temperature (TI
# SCLS269Q p.5) -- where a sunk LED loses VOL, 0.44 V. 249R then gives 7.8 mA worst case,
# under the 8 mA recommended floor (test_netlist.py check 15 caught it). The window with
# +5V at 5.0 V +-2 %, F4 + D3 at 0.37-0.44 V, VF 1.25-1.80 V and 1 % parts is 235-242R;
# 237R (E96) gives 8.2 mA worst case and 14.8 mA best case against the 15 mA absolute
# maximum (AV02-0235EN p.8).
LED_R_OHMS_STIM_SOURCED = "274"
PULLUP_OHMS = "3.9k"  # fix round 2 -- corrected from 10k, which exceeded ACSL-6400/
# ACSL-6420's own shared datasheet RL-max (4k). See module docstring, PULL-UPS.

# ---------------------------------------------------------------------------
# Channel contract -- 5 outbound (DGND -> INTAN_GND) + 1 inbound (INTAN_GND -> DGND).
# (source_net, final_net) -- for the inbound channel, "source_net" is the protected,
# LOCAL Intan-side net (RHS_STIM_RAW, downstream of its own BNC/clamp) and "final_net" is
# RHS_STIM_OUT, the ALREADY-ESTABLISHED bare DGND-domain contract net (Task 8).
# ---------------------------------------------------------------------------
# EVERY SOURCE NET BELOW IS THIS SHEET'S OWN DEDICATED BUFFERED LEG, and it is the
# `_INTAN_BUF` one, never the bare/NI-side name. Before the "one optocoupler LED per
# driver pin" fix, all five outbound channels here shared a source net with their NI
# twin on opto-ni.kicad_sch -- so one 74HCT541 output pin (or, for RWD_DLVR, one 74HCT32
# gate output) drove TWO ACSL LEDs at ~7.33mA each: 14.7mA against a 6mA IOL, and against
# 4mA for the HCT32. See gen_breakout_taskpc_digital.py's own SECOND_LEG_CHANNELS (which
# spends that package's last 5 spare channels producing exactly the three *_INTAN_BUF
# nets below plus both RWD_DLVR legs) and gen_breakout_pi_interface.py's own
# BARCODE_OPTO_LEGS. Nothing on this sheet may share a source net with opto-ni again.
# Rev B: two outbound channels, both on U65's 1->2 half (module docstring, REV B).
# (ACSL-6420 channel, source_net, final_net, LED R, pull-up R)
OUTBOUND_CHANNELS = [
    (1, "BARCODE_INTAN_BUF", "BARCODE_INTAN", "R173", "R174"),
    (2, "STIM_TRIG_INTAN_BUF", "STIM_TRIG_INTAN", "R179", "R180"),
]
assert all(src.endswith("_INTAN_BUF") for _ch, src, _final, _rl, _rp in OUTBOUND_CHANNELS), (
    "every outbound LED on this sheet must be driven by its OWN _INTAN_BUF leg, never by "
    "a net shared with opto-ni.kicad_sch's own LED for the same signal"
)
# FINDING F2, 2026-08-16 -- the inbound channel's LED is driven by a LOCAL BUFFER, not
# by Intan's own output pin.
#
# TWO DEFECTS IN ONE WIRE. First, the 100R panel-protection resistor sat INSIDE the LED
# current path (ISO_5V -> 301R -> LED -> 100R -> Intan's output), so the loop was 401R,
# not 301R: 6.57 mA worst case against the ACSL-6xx0's 7.0 mA I_FH minimum. The channel
# was not guaranteed to switch, and it was the ONLY channel on the board whose protection
# resistor did double duty as a current-setting one.
#
# Second, and worse, it depended on a physical switch nobody documented. The Intan
# Stim/Recording Controller's CONFIG4 selects whether its digital outputs are 3.3 V or
# 5.0 V. With CONFIG4 DOWN the LED anode sits at ISO_5V while its cathode rests at 3.3 V,
# leaking roughly 1.3 mA against a 250 uA I_FL limit -- the channel may never turn cleanly
# OFF. So the as-built design was correct only for one undocumented switch position, and
# silently wrong for the other.
#
# THE BUFFER FIXES BOTH AND RETIRES THE DEPENDENCY. An SN74AHCT541PW on ISO_5V has TTL
# thresholds (V_IH 2.0 V) that are independent of its own supply, so it reads a 3.3 V OR a
# 5.0 V input as a valid HIGH -- CONFIG4 stops mattering to the board. Its output then
# drives the LED rail-to-rail from ISO_5V, so the off-state is a clean 0 V across the LED
# rather than a 1.7 V leak, and the 100R + BAT54S revert to doing protection ONLY. The
# design also stops depending on an output drive capability the Intan guide never
# specifies at all.
#
# CONFIG4 IS STILL WORTH RECORDING, but as a rig-configuration note rather than a
# correctness dependency -- see the on-sheet text and hardware/README.md.
#
# Refdes minted out of band: this sheet's counters are pinned and its range fully spent.
RHS_STIM_BUF_REF = "U75"
RHS_STIM_BUF_CAP = "C158"
RHS_STIM_BUF_NET = "RHS_STIM_ISO_BUF"   # buffer output -> LED cathode
X_STIMBUF, Y_STIMBUF = GRID(300), GRID(120)

# REV B TASK 4 (2026-12-07): U75 is the INVERTING '540, so the stim trigger can be
# inverted on the isolated side (module docstring, STIM TRIGGER FAILS SAFE). Pinout and
# function: TI SCLS268N, Table 3-1 p.3 (A1-A8 on pins 2-9, Y1-Y8 on pins 18-11, OE1/OE2
# on 1/19) and the function table p.7 (OE1 = OE2 = L: Y = NOT A). The stock 74xx:74LS540
# symbol carries the same pin numbers, names A0-A7/Y0-Y7, as the 74AHCT541 it replaces.
U75_VALUE = "SN74AHCT540PW"
U75_SYMBOL = ("74xx", "74LS540")
RHS_STIM_INV_NET = "RHS_STIM_RAW_N"     # U75 ch0 output: RHS_STIM_RAW, inverted once
STIM_TRIG_VO_NET = "STIM_TRIG_INTAN_N"  # U65 VO2: active LOW (LED on = trigger)
STIM_TRIG_FINAL_NET = "STIM_TRIG_INTAN"  # U75 ch3 output: active HIGH, to R208, R263 and TP15
# U75 channel index -> (input net, output net). ch0 then ch1/ch2 (inputs tied, outputs
# paralleled for the LED's ~10.5 mA, finding F1) invert RHS_STIM twice; ch3 inverts the
# stim trigger once. ch4-ch7 are spare: inputs on INTAN_GND, outputs no-connected.
U75_CHANNELS = {
    0: ("RHS_STIM_RAW", RHS_STIM_INV_NET),
    1: (RHS_STIM_INV_NET, RHS_STIM_BUF_NET),
    2: (RHS_STIM_INV_NET, RHS_STIM_BUF_NET),
    3: (STIM_TRIG_VO_NET, STIM_TRIG_FINAL_NET),
}

RHS_STIM_CHANNEL = (RHS_STIM_BUF_NET, "RHS_STIM_OUT")  # inbound: source=the LOCAL BUFFER

# ---------------------------------------------------------------------------
# U63's EN 55032 class A input filter -- layout task L1, 2026-11-20.
#
# SOURCE. The TMR 1 datasheet (rev. 2026-10-08, p.3, "EMC Specifications") claims
# "EN 55032 class A (with external filter)" and points at "External filter proposal:
# www.tracopower.com/tmr1-emc-filter/". That address serves Traco's one-page application
# note "TMR 1(SM) Series -- EMI Consideration", rev. 2021-12-15
# (https://www.tracopower.com/sites/default/files/products/application_notes/
# tmr1_tmr1sm_emc_consideration.pdf). Its figure "Suggested filter to comply with EN 55032
# Conducted Emissions Class A limits -- Single output models" draws:
#
#     + o----+----L1----[+Vin   +Vout]
#            |
#           C1
#            |
#     - o----+----------[-Vin   -Vout]
#            |                    |
#            +---------C2---------+
#
# and its table "Suggested components ..." gives, on the row "TMR 1-05xx":
#     C1 = 4.7 uF / 50 V, 1210 X7R
#     C2 = 220 pF / 2 kV, 1808 X7R
#     L1 = 4.7 uH / 1.2 A, SR0302
# Values, ratings, dielectric and packages below are that row, unaltered. Recorded in
# hardware/datasheet-params.toml [tmr_1_0511] (emc_filter_*).
#
# THREE THINGS THE FIGURE FIXES, AND THIS BLOCK FOLLOWS:
#   - C1 is on the SOURCE side of L1, across the incoming +5V/DGND.
#   - Nothing sits between L1 and +Vin. So the converter's +Vin is a NEW net, alone with
#     L1 and the PWR_FLAG its power_in pin needs (see ISO5V_VIN_FLAG_PRIOR_MAX).
#   - C2 CROSSES THE ISOLATION BARRIER: -Vin to -Vout, DGND to ISO_5V_RTN. That is what
#     Traco draw, it is the common-mode element of the filter, and it is why they rate it
#     2 kV against the converter's own 1500 VDC isolation test voltage. It also raises
#     the coupling between DGND and the Intan reference from about 110 pF to about 330 pF:
#     this converter's 50 pF max and the IH1215D's 60 pF max (U2, power.kicad_sch;
#     datasheet-params.toml [ih_series] and [tmr_1_0511], isolation_capacitance_pf) are
#     already there, and C2 adds 220 pF. RULED 2026-11-20, hardware/breakout/
#     parametric-audit.md "R4": FITTED as Traco publish, and decided at bring-up by
#     measuring Intan-input noise with C162 fitted and removed.
#
# Refdes minted out of band (this sheet's counters are pinned and its ranges spent, same
# mechanism as C155/C156/C158/U75 here): C161/C162 are one and two past the whole board's
# maximum (C160), L1 is the board's first inductor, and #PWR12 is one past the board's
# last PWR_FLAG (#PWR11, power.kicad_sch) -- all read from the committed sheets and
# hardware/breakout/netlist-contract.json as of main 91efdf6.
# ---------------------------------------------------------------------------
ISO5V_FILTER_L_REF = "L1"
ISO5V_FILTER_L_VALUE = "4.7uH/1.2A"
ISO5V_FILTER_C1_REF = "C161"
ISO5V_FILTER_C1_VALUE = "4.7uF/50V"
ISO5V_FILTER_C2_REF = "C162"
ISO5V_FILTER_C2_VALUE = "220pF/2kV"
ISO5V_VIN_FLAG_PRIOR_MAX = 11   # the board's last #PWR before this sheet's own #PWR12
Y_ISO5V_FILTER = GRID(20 + 30.48)  # second satellite row under the converter


# ---------------------------------------------------------------------------
# Low-level helpers -- duplicated from prior generators' own lbl()/two_pin() rather than
# imported (this project's own established discipline).
# ---------------------------------------------------------------------------


def lbl(sch, x, y, pins, pin_num, net):
    px, py = pin_pos(x, y, pins[pin_num])
    sch.label(net, px, py)


def two_pin(sch, libname, symname, ref_prefix, value, x, y, net1, net2, footprint="", dnp=False, ref=None):
    # `ref`, when given, is an EXPLICIT out-of-band refdes used instead of next_ref() --
    # this sheet's counters are pinned and fully spent, so an ordinary mint would collide
    # with a sibling. Same mechanism as U69/U70-U73 elsewhere on this board.
    ref = ref or sch.next_ref(ref_prefix)
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint, dnp=dnp)
    lbl(sch, x, y, pins, "1", net1)
    lbl(sch, x, y, pins, "2", net2)
    return ref


def decouple(sch, x, y, rail, gnd):
    return two_pin(sch, "Device", "C", "C", "100nF", x, y, rail, gnd, footprint=FOOTPRINT_C_SMALL)


def bidirectional_clamp(sch, x, y, net_signal, net_hi, net_lo):
    """BAT54S wired as a genuine two-rail series-pair clamp -- IDENTICAL topology and
    pin map to gen_breakout_taskpc_digital.py's own bidirectional_clamp() (itself
    inherited verbatim from gen_mule.py, validated on the mule board), reused here
    against THIS sheet's own local rails (ISO_5V/INTAN_GND) rather than the DGND-domain
    +5V/DGND those calls use -- see module docstring, RHS_STIM_OUT'S OWN INBOUND INPUT
    PROTECTION."""
    ref = sch.next_ref("D")
    pins = sch.place("Diode", "BAT54S", ref, "BAT54S", x, y, footprint=FOOTPRINT_SOT23)
    lbl(sch, x, y, pins, "1", net_lo)
    lbl(sch, x, y, pins, "3", net_signal)
    lbl(sch, x, y, pins, "2", net_hi)
    return ref


def opto_channel(sch, x_pkg, y_pkg, pkg_pins, ch_pins, row_y, led_hi, led_lo_source, pu_hi, final_net,
                 led_ref=None, pu_ref=None):
    """One optocoupler channel, non-inverting (see module docstring, TOPOLOGY):
    `led_hi` --[R_LED]--> ANODE ; CATHODE --> `led_lo_source` (the driving signal).
    `pu_hi` --[R_PU]--> VOx/`final_net`. `led_hi`/`pu_hi` are the LOCAL "high" rail on
    each pin's OWN side -- same rail for an outbound channel's LED+DGND and different
    rails (ISO_5V for the LED, DGND-side +5V for the pull-up) for the inbound channel,
    since the LED and VOx pins sit on opposite sides of the barrier there."""
    anode_pin, cathode_pin, vo_pin = ch_pins
    anode_net = f"{final_net}_LEDA"
    # Rail-aware, per finding F1 -- see LED_R_OHMS_MAIN/LED_R_OHMS_ISO. `led_hi` is
    # already the rail this LED's anode hangs from, so the selection needs no new
    # parameter and cannot disagree with the wiring it is chosen for.
    r_ohms = LED_R_OHMS_ISO if led_hi == "ISO_5V" else LED_R_OHMS_MAIN
    r_led = two_pin(sch, "Device", "R", "R", r_ohms, X_LEDR, row_y, led_hi, anode_net, footprint=FOOTPRINT_R, ref=led_ref)
    lbl(sch, x_pkg, y_pkg, pkg_pins, anode_pin, anode_net)
    lbl(sch, x_pkg, y_pkg, pkg_pins, cathode_pin, led_lo_source)

    r_pu = two_pin(sch, "Device", "R", "R", PULLUP_OHMS, X_PULLUP, row_y, pu_hi, final_net, footprint=FOOTPRINT_R, ref=pu_ref)
    lbl(sch, x_pkg, y_pkg, pkg_pins, vo_pin, final_net)
    return r_led, r_pu


def stim_trigger_channel(sch, x_pkg, y_pkg, pkg_pins, ch_pins, row_y, source_net, led_ref, pu_ref):
    """U65 channel 2, the stim trigger -- the one channel wired so that "LED on" means
    "trigger" (module docstring, STIM TRIGGER FAILS SAFE; rev B Task 4).

    `source_net` --[R_LED]--> ANODE ; CATHODE --> DGND. The buffer pair behind
    `source_net` (U10/U72 ch5, on +5V) SOURCES the LED current only while it drives HIGH.
    VOx --> STIM_TRIG_INTAN_N, pulled up to ISO_5V, read by U75 (inverting, on ISO_5V).

    R_LED is LED_R_OHMS_STIM_SOURCED (274R), not the sunk LEDs' 301R: see that constant."""
    anode_pin, cathode_pin, vo_pin = ch_pins
    anode_net = f"{STIM_TRIG_FINAL_NET}_LEDA"
    r_led = two_pin(sch, "Device", "R", "R", LED_R_OHMS_STIM_SOURCED, X_LEDR, row_y, source_net, anode_net,
                    footprint=FOOTPRINT_R, ref=led_ref)
    lbl(sch, x_pkg, y_pkg, pkg_pins, anode_pin, anode_net)
    lbl(sch, x_pkg, y_pkg, pkg_pins, cathode_pin, "DGND")
    r_pu = two_pin(sch, "Device", "R", "R", PULLUP_OHMS, X_PULLUP, row_y, "ISO_5V", STIM_TRIG_VO_NET,
                   footprint=FOOTPRINT_R, ref=pu_ref)
    lbl(sch, x_pkg, y_pkg, pkg_pins, vo_pin, STIM_TRIG_VO_NET)
    return r_led, r_pu


# FINDING M3's OWN CLASS, EXTENDED -- 2026-08-16. M3 lists six panel outputs with no
# series resistance (the five camera triggers and the reward BNC) and states that "every
# Intan output has a series resistor". That is true of the ANALOG Intan outputs --
# mux-intan.kicad_sch's INTAN_AO1-8 each sit behind their own 100R -- and NOT true of these
# five DIGITAL ones, which sat directly on the ACSL-6xx0 output pin. The audit undercounted;
# there were eleven, not six.
#
# Found by the checker written FOR M3 rather than by re-reading the finding, which is the
# argument for stating a rule over every panel output instead of over the nets already
# known to be wrong. 100R, the same value every other panel connection on this board uses,
# and the same value the inbound channel on this very sheet already carries.
#
# It buys mis-plug protection rather than transmission-line matching: the ACSL output is
# open-collector behind a 3.9k pull-up, so the rising edge is already heavily
# source-damped, but a fault voltage applied to the panel connector previously fed
# straight into the output transistor. Refdes minted out of band -- this sheet's counters
# are pinned and its range fully spent.
BNC_SERIES_OHMS = "100"
BNC_SERIES_REFS = {"BARCODE_INTAN": "R205", "STIM_TRIG_INTAN": "R208"}  # rev B; R204,
# R206 and R207 left with the channels they served
ACSL6420_REF = "U65"
ACSL6420_BYPASS_REFS = ("C141", "C142")  # (+5V/DGND at GND1, ISO_5V/INTAN_GND at GND2)
RHS_CHANNEL_REFS = ("R183", "R184")      # ch3 LED (ISO_5V), pull-up (+5V)
SPARE_CHANNEL_REFS = ("R185", "R186")    # ch4 LED (ISO_5V), pull-up (+5V)
RHS_STIM_SERIES_REF = "R187"
RHS_STIM_CLAMP_REF = "D39"
# bnc_dual.py's allocator takes body refs from next_ref("J"); these seeds land the two
# bodies on their rev-A refs (J47 and J51 stay burned, as before).
J_SEED_BEFORE = {"J46": 45, "J50": 49}
X_BNC_SERIES = GRID(205)  # series-R column, between the pull-up column and the BNCs

# REV B TASK 4 (2026-12-07): STIM_TRIG_INTAN's own pull-down to INTAN_GND. U75 holds the
# trigger LOW only while ISO_5V is up. Below that the Intan's digital input -- 1.0 Mohm,
# return unspecified (Intan Stim/Recording Controller user guide p.3) -- is the only
# thing on the line, and if that 1 Mohm returns to the Intan's own 5 V the BNC floats
# above its 0.8 V VIL whenever ISO_5V is off: the Task 4 simulation showed up to 5.0 V
# for up to 136 ms across the power-up/power-down corners without it. 10k against 1 Mohm
# to 5.5 V holds it at 0.054 V; U75 sources 0.5 mA into it at HIGH, against an IOH of
# -8 mA at which VOH is still 3.8 V min (TI SCLS268N p.5). 10k is already on the board.
# Refdes minted out of band: R262 was the board's highest.
STIM_TRIG_PULLDOWN_REF = "R263"
STIM_TRIG_PULLDOWN_OHMS = "10k"
X_STIM_PULLDOWN = GRID(190)  # its own column, between the pull-ups and the series Rs


def place_bnc(sch, y, desc, center_net, refs, series_ref=None):
    """`series_ref`, when given, inserts a 100R between the driven net and the connector,
    so the BNC lands on `<net>_BNC` rather than on the driver's own net."""
    bnc_net = center_net
    if series_ref:
        bnc_net = f"{center_net}_BNC"
        refs.setdefault("bnc_series_r", []).append(two_pin(
            sch, "Device", "R", "R", BNC_SERIES_OHMS, X_BNC_SERIES, y,
            center_net, bnc_net, footprint=FOOTPRINT_R, ref=series_ref,
        ))
    ref, centre, shell = DualBncAllocator.for_sheet(sch).place_port(
        sch, desc, X_BNC, y, footprint=FOOTPRINT_BNC
    )
    sch.label(bnc_net, *pin_pos(X_BNC, y, centre))
    sch.label("INTAN_GND", *pin_pos(X_BNC, y, shell))
    refs.setdefault("bnc", []).append(ref)
    return ref


def place_package_b(sch, refs):
    """U65, the ACSL-6420, bi-directional 2/2. Rev B: ch1 and ch2 (1->2) carry the barcode
    and the stim trigger to the Intan; ch3 (2->1) carries RHS_STIM_OUT back; ch4 (2->1) is
    the one spare. See the module docstring, REV B."""
    y_pkg = GRID(Y0 + PKG_DY)
    ref = ACSL6420_REF
    pkg_pins = sch.place("wl-sync", "ACSL6420", ref, "ACSL-6420-00TE", X_PKG, y_pkg, footprint=FOOTPRINT_ACSL)
    refs["acsl6420"] = ref

    # Outbound: LED on +5V (249R), cathode driven by the channel's own _INTAN_BUF leg;
    # VO pulled to ISO_5V. Both ports land on one body, J46.
    sch.ref_counters["J"] = J_SEED_BEFORE["J46"]
    for i, (ch, source, final, led_ref, pu_ref) in enumerate(OUTBOUND_CHANNELS):
        row_y = GRID(Y0 + (4 + i) * CH_ROW_DY)
        if final == STIM_TRIG_FINAL_NET:
            r_led, r_pu = stim_trigger_channel(
                sch, X_PKG, y_pkg, pkg_pins, ACSL6420_DIR_1TO2[ch], row_y, source,
                led_ref=led_ref, pu_ref=pu_ref,
            )
        else:
            r_led, r_pu = opto_channel(
                sch, X_PKG, y_pkg, pkg_pins, ACSL6420_DIR_1TO2[ch], row_y,
                "+5V", source, "ISO_5V", final, led_ref=led_ref, pu_ref=pu_ref,
            )
        refs.setdefault("led_r", []).append(r_led)
        refs.setdefault("pullup_r", []).append(r_pu)
        bnc = place_bnc(sch, GRID(Y_BNC0 + i * LOAD_DY), f"Intan opto out: {final} (BNC)",
                        final, refs, series_ref=BNC_SERIES_REFS[final])
        assert bnc == "J46", f"{final} landed on {bnc}, expected J46"
        if final == STIM_TRIG_FINAL_NET:
            refs["stim_pulldown_r"] = two_pin(
                sch, "Device", "R", "R", STIM_TRIG_PULLDOWN_OHMS, X_STIM_PULLDOWN,
                GRID(Y_BNC0 + i * LOAD_DY), STIM_TRIG_FINAL_NET, "INTAN_GND",
                footprint=FOOTPRINT_R, ref=STIM_TRIG_PULLDOWN_REF,
            )

    # Channel 3 (dir 2->1): RHS_STIM_OUT inbound. LED on the Intan side (ISO_5V, 301R),
    # cathode driven by U75's buffered copy; VO3 pulled to +5V on the DGND side.
    row_y3 = GRID(Y0 + 6 * CH_ROW_DY)
    source3, final3 = RHS_STIM_CHANNEL
    r_led3, r_pu3 = opto_channel(
        sch, X_PKG, y_pkg, pkg_pins, ACSL6420_DIR_2TO1[3], row_y3, "ISO_5V", source3, "+5V", final3,
        led_ref=RHS_CHANNEL_REFS[0], pu_ref=RHS_CHANNEL_REFS[1],
    )
    refs.setdefault("led_r", []).append(r_led3)
    refs.setdefault("pullup_r", []).append(r_pu3)

    # Channel 4 (dir 2->1): the one spare, populated, on its own uniquely-named nets.
    row_y4 = GRID(Y0 + 7 * CH_ROW_DY)
    r_led4, r_pu4 = opto_channel(
        sch, X_PKG, y_pkg, pkg_pins, ACSL6420_DIR_2TO1[4], row_y4,
        "ISO_5V", "OPTO_INTAN_SPARE2_ISO", "+5V", "OPTO_INTAN_SPARE2_OUT",
        led_ref=SPARE_CHANNEL_REFS[0], pu_ref=SPARE_CHANNEL_REFS[1],
    )
    refs.setdefault("spare_r", []).extend([r_led4, r_pu4])

    lbl(sch, X_PKG, y_pkg, pkg_pins, ACSL6420_PIN_GND1, "DGND")
    lbl(sch, X_PKG, y_pkg, pkg_pins, ACSL6420_PIN_VDD1, "+5V")
    lbl(sch, X_PKG, y_pkg, pkg_pins, ACSL6420_PIN_GND2, "INTAN_GND")
    lbl(sch, X_PKG, y_pkg, pkg_pins, ACSL6420_PIN_VDD2, "ISO_5V")
    # One bypass per side, each at its own side's GND pin.
    g1x, g1y = pin_pos(X_PKG, y_pkg, pkg_pins[ACSL6420_PIN_GND1])
    c1 = two_pin(sch, "Device", "C", "C", "100nF", X_PKG - DECOUPLE_DX, g1y, "+5V", "DGND",
                 footprint=FOOTPRINT_C_SMALL, ref=ACSL6420_BYPASS_REFS[0])
    g2x, g2y = pin_pos(X_PKG, y_pkg, pkg_pins[ACSL6420_PIN_GND2])
    c2 = two_pin(sch, "Device", "C", "C", "100nF", X_PKG + DECOUPLE_DX, g2y, "ISO_5V", "INTAN_GND",
                 footprint=FOOTPRINT_C_SMALL, ref=ACSL6420_BYPASS_REFS[1])
    refs.setdefault("bypass_c", []).extend([c1, c2])


def place_rhs_stim_input(sch, refs):
    """RHS_STIM_OUT's own inbound BNC + 100R series + BAT54S clamp to ISO_5V/INTAN_GND,
    then a LOCAL BUFFER driving the LED -- see module docstring and RHS_STIM_BUF_REF for
    finding F2's full account.

    The 100R and the BAT54S now do protection ONLY. Before F2 that resistor sat inside the
    LED's own current loop, which is what took the branch to 401R and 6.57 mA -- below the
    ACSL-6xx0's 7.0 mA switching minimum.
    """
    sch.ref_counters["J"] = J_SEED_BEFORE["J50"]
    y_rhs = GRID(Y_BNC0 + 2 * LOAD_DY)
    bnc_ref = place_bnc(sch, y_rhs, "Intan RHS stim status in (BNC)", "RHS_STIM_BNC", refs)
    assert bnc_ref == "J50", f"RHS stim status landed on {bnc_ref}, expected J50"
    # J50's second port: the Intan set's one spare (design §3.2), no-connected, shell on
    # INTAN_GND like every Intan port.
    y_spare = GRID(Y_BNC0 + 3 * LOAD_DY)
    spare_ref, spare_centre, spare_shell = DualBncAllocator.for_sheet(sch).place_port(
        sch, "Spare Intan panel BNC (2nd port of the stim-status body)", X_BNC, y_spare,
        footprint=FOOTPRINT_BNC, spare=True,
    )
    assert spare_ref == "J50", f"spare port landed on {spare_ref}, expected J50"
    sch.no_connect(*pin_pos(X_BNC, y_spare, spare_centre))
    sch.label("INTAN_GND", *pin_pos(X_BNC, y_spare, spare_shell))
    r_ref = two_pin(sch, "Device", "R", "R", "100", X_CLAMP, Y_CLAMP, "RHS_STIM_BNC", "RHS_STIM_RAW",
                    footprint=FOOTPRINT_R, ref=RHS_STIM_SERIES_REF)
    sch.ref_counters["D"] = int(RHS_STIM_CLAMP_REF[1:]) - 1
    d_ref = bidirectional_clamp(sch, X_CLAMP + GRID(20.32), Y_CLAMP, "RHS_STIM_RAW", "ISO_5V", "INTAN_GND")
    assert d_ref == RHS_STIM_CLAMP_REF, d_ref
    refs["rhs_stim_series_r"] = r_ref
    refs["rhs_stim_clamp_d"] = d_ref

    # The buffer itself. One channel used; the other seven are the isolated domain's ONLY
    # spare logic, which it previously had none of. Every unused input is tied to
    # INTAN_GND -- this domain's own ground, NOT DGND, which is the whole point of the
    # barrier and the one thing a copy-paste from the DGND-side buffer helpers would get
    # wrong. Unused outputs are no-connected, never left floating.
    pins = sch.place(
        *U75_SYMBOL, RHS_STIM_BUF_REF, U75_VALUE, X_STIMBUF, Y_STIMBUF,
        footprint=FOOTPRINT_TSSOP20,
        extra_props={"Description": "8-bit INVERTING buffer/line driver, 3-state outputs"},
    )
    # TWO channels in parallel, from tied inputs -- finding F1's rule, which applies to
    # this LED the moment F2 makes it buffer-driven for the first time. At 301R it draws
    # ~10.5 mA, over one output's 7.5 mA budget, exactly as every other LED on this board
    # does. Caught by the F1 checkers rather than reasoned about in advance: they failed
    # the moment this buffer appeared, which is the behaviour they exist for.
    #
    # Rev B Task 4: U75 inverts, so RHS_STIM goes through two stages (ch0, then the
    # ch1/ch2 pair) and arrives at the LED with its rev-A polarity; ch3 inverts the stim
    # trigger once. See U75_CHANNELS.
    for i in range(8):
        a_pin, y_pin = str(2 + i), str(18 - i)
        ax, ay = pin_pos(X_STIMBUF, Y_STIMBUF, pins[a_pin])
        yx, yy = pin_pos(X_STIMBUF, Y_STIMBUF, pins[y_pin])
        if i in U75_CHANNELS:
            in_net, out_net = U75_CHANNELS[i]
            sch.label(in_net, ax, ay)
            sch.label(out_net, yx, yy)
        else:
            sch.label("INTAN_GND", ax, ay)
            sch.no_connect(yx, yy)
    for oe_pin in ("1", "19"):
        px, py = pin_pos(X_STIMBUF, Y_STIMBUF, pins[oe_pin])
        sch.label("INTAN_GND", px, py)  # active-low OE, permanently enabled
    gx, gy = pin_pos(X_STIMBUF, Y_STIMBUF, pins["10"])
    sch.label("INTAN_GND", gx, gy)
    vx, vy = pin_pos(X_STIMBUF, Y_STIMBUF, pins["20"])
    sch.label("ISO_5V", vx, vy)
    cap = two_pin(sch, "Device", "C", "C", "100nF", X_STIMBUF - DECOUPLE_DX, Y_STIMBUF,
                  "ISO_5V", "INTAN_GND", footprint=FOOTPRINT_C_SMALL, ref=RHS_STIM_BUF_CAP)
    refs["rhs_stim_buf"] = RHS_STIM_BUF_REF
    refs["rhs_stim_buf_cap"] = cap


def place_iso_5v_supply(sch, refs):
    """ISO_5V: a TMR 1-0511 isolated DC/DC, 5 V in from +5V/DGND, 5 V out referenced
    INTAN_GND -- FINDING F5, 2026-08-16. This replaced an LD1117S50TR_SOT223 that
    regulated ISO_P12 down to 5 V.

    WHY THE LDO HAD TO GO. A linear regulator passes its output current straight to its
    input, so the whole ISO_5V digital branch -- 63 mA typ / 91-96 mA max of detector
    supply, pull-ups and inbound LEDs -- was drawn THROUGH the isolated +-12 V module.
    The IH1215D is rated 66 mA per rail, so ISO_P12 sat at 114-170% of rating while
    ISO_N12 carried only the 12-16 mA of INA105 quiescent current. Two separate defects
    in one: an over-rating, and an imbalance so large that the module's own +-5%
    cross-regulation figure -- characterised only with the lighter rail at 25-100% -- did
    not describe this board at all. Afterwards both rails carry 12-16 mA and match.

    It also retires 0.37-0.58 W of LDO dissipation inside a sealed 2U chassis.

    WHY *THIS* PART, NOT THE TMA-0505S THE AUDIT NAMED. The audit picked the TMA because
    it is already on this board (U62, the DNP NI-side fallback) and so costs no new part
    number. Pinning it -- which the handoff required before that recommendation could be
    final -- is what ruled it out: THE TMA SERIES IS UNREGULATED. ISO_5V would sit at
    31-46% of its rating, and an unregulated module's output rises at light load (the
    audit records the IH1215D itself doing +10% at ~20%). At +10% ISO_5V reaches 5.50 V,
    EXACTLY the ACSL-6xx0's VDD absolute maximum with zero headroom, and it would drive
    the 301 ohm ISO_5V LED resistors finding F1 had just sized for a +-2% rail to 14.3 mA
    against a 15 mA absolute maximum. Fixing one finding would have broken another.

    TMR 1-0511 is fully regulated: +-1% set accuracy, 0.2% line, 0.5% load. ISO_5V stays
    5.0 V, so both of those problems disappear. It also isolates to 1500 VDC rather than
    1000, needs no minimum load, and is more efficient (76% vs 71%). Cost: one new part
    number. See datasheet-params.toml's own [tmr_1_0511].

    IT IS A SWITCHER, AND THAT IS THE HONEST COST. Spec Sec.8 permits exactly one
    on-board switcher (the IH1215D) and this is a second, so it is recorded rather than
    absorbed. What makes it acceptable: the rail it creates powers ONLY optocoupler
    output stages, never analog; the Intan-domain INA105s keep their ferrite pi filter
    and both low-noise LDOs, and -- the actual improvement -- they stop sharing ISO_P12
    with a 57+ mA digital branch; and its primary sits on +5V/DGND, the digital ground
    already switching 30 optocoupler LEDs, not on the analog +12V/AGND. What remains, and
    belongs to layout rather than to schematic capture: its secondary return shares
    INTAN_GND with those INA105s across 50 pF of barrier capacitance, it is PFM so the
    switching spectrum spreads with load rather than sitting at one filterable tone, and
    its 80 mAp-p reflected ripple goes back into +5V (Traco claim EN 55032 class A only
    WITH an external filter).

    THAT EXTERNAL FILTER IS NOW DRAWN (layout task L1, 2026-11-20): L1, C161 and C162,
    Traco's own published network for the TMR 1-05xx. See the ISO5V_FILTER_* block at the
    top of this file. The 50 pF and the PFM spectrum remain layout's problem. Whether
    C162 STAYS fitted is a bring-up measurement -- parametric-audit.md, ruling R4.

    PIN MAP VERIFIED pin-by-pin against the datasheet's own Pinout table (TMR 1 series,
    rev. 2019-10-07, p.4): 1 = -Vin (GND), 2 = +Vin (Vcc), 4 = +Vout, 5 = no pin,
    6 = -Vout. The stock KiCad symbol agrees; both were checked, neither assumed.
    RE-CHECKED 2026-11-20 against the revision now at the same URL, rev. 2026-10-08 --
    the one the ISO5V_FILTER_* block at the top of this file cites for the EMC claim. The
    Pinout table (still p.4) is unchanged; see datasheet-params.toml [tmr_1_0511]'s note.

    REFDES: the converter reuses the LDO's own reference, so no refdes moves. Its two new
    INPUT capacitors are minted OUT OF BAND (C155/C156) -- this sheet's C counter is
    pinned and its range is fully spent, so an ordinary next_ref() would collide with
    control-usb-i2c.kicad_sch. Same mechanism as U69/U70-U73 elsewhere on this board.
    """
    ref = sch.next_ref("U")
    pins = sch.place(
        "Converter_DCDC_Isolated", "TMR_1-0511", ref, "TMR 1-0511", X_LDO, Y_LDO,
        footprint=FOOTPRINT_DCDC_SIP6,
    )
    vin_net = f"{ref}_VIN"  # +Vin, downstream of the filter inductor -- see below
    lbl(sch, X_LDO, Y_LDO, pins, "2", vin_net)       # +Vin (Vcc), non-isolated side, via L1
    lbl(sch, X_LDO, Y_LDO, pins, "1", "DGND")        # -Vin (GND), non-isolated side
    lbl(sch, X_LDO, Y_LDO, pins, "4", "ISO_5V")      # +Vout, Intan side
    lbl(sch, X_LDO, Y_LDO, pins, "6", "ISO_5V_RTN")  # -Vout, Intan side -- see NT4 below

    # NT4: the converter's own secondary return joined to INTAN_GND at EXACTLY ONE
    # POINT, the same NetTie_2 idiom power.kicad_sch already uses three times (NT1
    # AGND<->DGND, NT2 FAN_RTN<->DGND, NT3 CHASSIS_GND<->DGND).
    #
    # ERC FORCED THE QUESTION AND THE ANSWER IMPROVES THE DESIGN. Wiring -Vout straight
    # to INTAN_GND put TWO power_output pins on that net -- this converter's and the
    # IH1215D's own 0V -- which kicad-cli sch erc reports as a real `pin_to_pin` error
    # ("Pins of type Power output and Power output are connected"). Tying two isolated
    # secondaries' RETURNS together is correct and necessary (the Intan domain needs one
    # reference, or its +-12V analog and its 5V digital would float apart), so the fix is
    # not to change the topology but to make the join explicit -- which is precisely what
    # this board already decided for FAN_RTN: gen_breakout_power.py's own
    # _place_fan_headers() keeps FAN_RTN a distinct net "so ERC still treats them as
    # distinct everywhere else on the board, and a future plane-split mistake between
    # them is a rule violation for a checker to catch, not noise buried in a recording".
    #
    # It also directly answers this part's own residual noise concern. A switching
    # converter's return current is the half that actually radiates; forcing it to reach
    # INTAN_GND through one controlled tie instead of anywhere across a plane keeps it out
    # of the eight INA105s' own reference by construction rather than by layout luck.
    nt = sch.place("Device", "NetTie_2", "NT4", "NetTie_2", X_LDO + GRID(60.96), Y_LDO, footprint=FOOTPRINT_NETTIE)
    nx, ny = pin_pos(X_LDO + GRID(60.96), Y_LDO, nt["1"])
    sch.label("ISO_5V_RTN", nx, ny)
    nx, ny = pin_pos(X_LDO + GRID(60.96), Y_LDO, nt["2"])
    sch.label("INTAN_GND", nx, ny)
    refs["iso5v_nettie"] = "NT4"

    # Output decoupling -- unchanged from the LDO block in value, and still correct (10uF
    # is far inside the converter's own 1680uF maximum capacitive load), but returned to
    # ISO_5V_RTN rather than INTAN_GND so the converter's own HF loop closes locally,
    # at the part, instead of through NT4.
    c1 = two_pin(sch, "Device", "C", "C", "100nF", X_LDO, Y_LDO + GRID(15.24), "ISO_5V", "ISO_5V_RTN", footprint=FOOTPRINT_C_SMALL)
    c2 = two_pin(sch, "Device", "C", "C", "10uF", X_LDO + GRID(15.24), Y_LDO + GRID(15.24), "ISO_5V", "ISO_5V_RTN", footprint=FOOTPRINT_C_BULK)
    # INPUT decoupling -- NEW, and not optional. A linear regulator draws smooth input
    # current; this part draws it in 220 kHz pulses and pushes 80 mAp-p of reflected
    # ripple back into +5V. Local bulk plus HF bypass on the primary side is the minimum
    # the datasheet's own external-filter note implies.
    #
    # As of the filter below (2026-11-20) these two sit on the SOURCE side of L1, in
    # parallel with the filter's own C1 -- they are still netted +5V/DGND, and +Vin is no
    # longer +5V. Left where they were on purpose: Traco's figure draws no capacitor
    # between L1 and +Vin, and moving these there would turn the published L-C into a
    # C-L-C that Traco did not test. Upstream they only add to C1.
    c3 = two_pin(sch, "Device", "C", "C", "10uF", X_LDO + GRID(30.48), Y_LDO + GRID(15.24), "+5V", "DGND", footprint=FOOTPRINT_C_BULK, ref="C155")
    c4 = two_pin(sch, "Device", "C", "C", "100nF", X_LDO + GRID(45.72), Y_LDO + GRID(15.24), "+5V", "DGND", footprint=FOOTPRINT_C_SMALL, ref="C156")

    # EN 55032 class A INPUT FILTER -- Traco's own, for the TMR 1-05xx. See the
    # ISO5V_FILTER_* block at the top of this file for the source, the figure and the
    # table row; nothing here is chosen, only placed.
    #   C1: across the incoming supply, on the source side of L1.
    #   L1: in series, +5V -> +Vin.
    #   C2: -Vin to -Vout, ACROSS THE BARRIER (DGND <-> ISO_5V_RTN). On ISO_5V_RTN, the
    #       converter's own -Vout net, not on INTAN_GND: Traco draw it at the converter's
    #       pins, and NT4 exists precisely so this part's HF currents close at the part.
    fc1 = two_pin(sch, "Device", "C", "C", ISO5V_FILTER_C1_VALUE, X_LDO + GRID(15.24), Y_ISO5V_FILTER,
                  "+5V", "DGND", footprint=FOOTPRINT_C_1210, ref=ISO5V_FILTER_C1_REF)
    fl1 = two_pin(sch, "Device", "L", "L", ISO5V_FILTER_L_VALUE, X_LDO, Y_ISO5V_FILTER,
                  "+5V", vin_net, footprint=FOOTPRINT_L_0302, ref=ISO5V_FILTER_L_REF)
    fc2 = two_pin(sch, "Device", "C", "C", ISO5V_FILTER_C2_VALUE, X_LDO + GRID(30.48), Y_ISO5V_FILTER,
                  "DGND", "ISO_5V_RTN", footprint=FOOTPRINT_C_1808, ref=ISO5V_FILTER_C2_REF)
    # PWR_FLAG on the new +Vin net: Device:L's pins are passive, so nothing on this net is
    # power_out-typed and ERC's power_pin_not_driven fires on the converter's +Vin
    # (power_in). The identical situation, and the identical answer, as ISO_P15_FILT /
    # ISO_N15_FILT behind their ferrites in gen_breakout_power.py's build().
    assert sch.ref_counters.get("#PWR", 0) == 0, (
        f"this sheet had no PWR_FLAG before the filter's; found "
        f"{sch.ref_counters.get('#PWR', 0)} -- re-derive the out-of-band mint below"
    )
    sch.ref_counters["#PWR"] = ISO5V_VIN_FLAG_PRIOR_MAX
    sch.power_flag(vin_net, X_LDO + GRID(45.72), Y_ISO5V_FILTER)
    for line_idx, line in enumerate([
        "U63 INPUT FILTER (EN 55032 class A) -- Traco 'TMR 1(SM) Series, EMI Consideration',",
        "rev. 2021-12-15, row TMR 1-05xx: C1 4.7uF/50V 1210 X7R (C161), L1 4.7uH/1.2A",
        "SR0302 (L1), C2 220pF/2kV 1808 X7R (C162). C2 CROSSES THE BARRIER, -Vin to -Vout",
        "(DGND to ISO_5V_RTN), as Traco draw it. Place all three at the converter's pins.",
        "C162: FITTED. Ruling R4 (parametric-audit.md): at bring-up, measure Intan-input",
        "noise with C162 fitted and removed, and keep the quieter.",
    ]):
        sch.text(line, X_LDO, Y_ISO5V_FILTER + GRID(12.7) + line_idx * NOTE_DY)

    refs["iso5v_supply"] = ref
    refs["iso5v_cap"] = [c1, c2]
    refs["iso5v_input_cap"] = [c3, c4]
    refs["iso5v_input_filter"] = {"C1": fc1, "L1": fl1, "C2": fc2, "vin_net": vin_net}


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------


def build() -> tuple[Sch, dict]:
    breakout_text = BREAKOUT_ROOT_SCH.read_text()
    breakout_root_uuid = find_root_uuid(breakout_text)
    instance_path = find_sheet_instance_path(breakout_text, breakout_root_uuid, OPTO_INTAN_SHEETFILE)
    # PINNED IN FULL -- see gen_breakout_opto_ni.py's own identical comment for the full
    # reasoning; this sheet sits one link further down the same chain and had the same
    # hazard, confirmed the same way (an F1-free run against the CURRENT siblings moved
    # U63-U65 -> U70-U72, C137-C142 -> C151-C156, D39 -> D44, J46-J51 -> J57-J62).
    #
    # "R" = 170 specifically (the original pin, reasoning preserved): comparators.
    # kicad_sch's own R190 (channel 4's series resistor, explicit refdes above the whole
    # board's prior "R" range) must not shift this sheet's own resistor numbering. 170 is
    # opto-ni.kicad_sch's own true resistor count (24 LED-series + 24 pull-up + 1 fallback
    # bridge = 49, seeded at 121) -- the correct seed for THIS sheet regardless of what
    # comparators.kicad_sch's own text now also contains.
    ref_start = {"C": 136, "D": 38, "J": 45, "R": 170, "U": 62}

    sch = Sch(project="breakout", instance_path_prefix=instance_path, ref_start=ref_start)
    refs: dict = {}

    place_iso_5v_supply(sch, refs)
    place_package_b(sch, refs)
    place_rhs_stim_input(sch, refs)

    for line_idx, line in enumerate([
        "Opto-Intan (rev B, 2026-12-07) -- the base RHS controller's digital I/O: 2",
        "outbound (DGND -> INTAN_GND: BARCODE_INTAN, STIM_TRIG_INTAN) and 1 inbound",
        "(INTAN_GND -> DGND: RHS_STIM_OUT), all on U65, one ACSL-6420 (bi-directional",
        "2/2): ch1 barcode, ch2 stim trigger, ch3 stim status in, ch4 spare. Panel BNCs:",
        "J46 = barcode | stim trigger; J50 = stim status in | spare (isolated shells).",
        "",
        "Rev A's U64 (ACSL-6400: EVT_STROBE, BARCODE, RWD_CMD, RWD_DLVR to the Intan),",
        "its resistors and bypass, and J48 are gone; EVT_STROBE, RWD_CMD and RWD_DLVR",
        "still reach the recording NI (design Sec.3.1).",
    ]):
        sch.text(line, X_NOTE1, Y_NOTE1 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "TOPOLOGY: non-inverting, same technique as opto-ni.kicad_sch's own -- the LED's",
        "fixed end ties to the LOCAL high rail on its OWN side (+5V for an outbound",
        "channel's LED, ISO_5V for the inbound channel's own LED, which lives on the",
        "Intan side), cathode driven directly by the signal net.",
        "EXCEPT ch2, THE STIM TRIGGER (rev B Task 4): LED SOURCED from STIM_TRIG_INTAN_BUF",
        "through R179 (274R), cathode on DGND, so LED ON = TRIGGER; VO2 (STIM_TRIG_INTAN_N) is",
        "inverted by U75 (SN74AHCT540PW on ISO_5V) back to an active-HIGH STIM_TRIG_INTAN,",
        "which R263 (10k) holds to INTAN_GND while ISO_5V is off.",
        "Losing +5V, J3 or ISO_5V leaves the LED dark and the BNC LOW (simulated:",
        "prefab/spice/revb_stim). RHS_STIM passes U75 twice and keeps its polarity.",
        "",
        "LED DRIVE: 301R on +5V and ISO_5V, 274R on the sourced stim LED (E96, 1%), since",
        "2026-12-19 (ruling 161 (l)): Q10 replaced D3, and +5V's drop fell to 0.03-0.05V.",
        "History, at 249R on +5V with D3 -- FINDING F1, 2026-08-16. Was a",
        "single 430R, which under-drove every LED (~5mA worst case against a 7.0mA I_FH",
        "minimum). This is the only sheet with LEDs on BOTH rails, so it is the only one",
        "where one value is actually wrong: +5V arrives through F4 and D3 (0.38-0.45V of",
        "drop) while ISO_5V is regulated locally with nothing in series, so 249R there",
        "would give 15.1mA -- past the 15mA ABSOLUTE maximum. Each +5V LED is driven by",
        "TWO paralleled buffer outputs (F1b); the two ISO_5V LEDs have no board driver.",
        "PULL-UPS: 3.9k throughout -- FIX ROUND 2: ACSL-6400/ACSL-6420 share ONE",
        "datasheet RL-max (4k, Broadcom AV02-0235EN's family-wide table), which the",
        "original 10k exceeded (same violation fix round 1 corrected on opto-ni.kicad_sch).",
        "NI's 250mA budget does NOT apply here (this sheet runs off the board's own",
        "isolated ISO_5V rail); ISO_5V/ISO_P12's own budget was checked from scratch --",
        "~34-49mA of headroom against the shared TPS7A4901's 150mA cap either way.",
        "",
        "Channel 4 of the ACSL-6420 (2->1) is the genuine spare -- real LED+pull-up",
        "resistors populated, wired to its own uniquely-named, currently-unused nets",
        "(OPTO_INTAN_SPARE2_*), same 'populate option, ready if needed' convention the",
        "mule's own OPTO_SPARE1/2 channels already established. (Rev A's ch2 spare now",
        "carries the stim trigger.)",
    ]):
        sch.text(line, X_NOTE2, Y_NOTE2 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "POWER: ISO_5V, a NEW rail -- LD1117S50TR_SOT223 (same family/package as Task",
        "7's own +3V3 stage) regulating ISO_P12 down to 5V, referenced INTAN_GND.",
        "ISO_P12/ISO_N12 are +-12V (Task 7), too high for the ACSL-6400/6420 family's own",
        "5.5V absolute-maximum VDD -- unlike mux-intan.kicad_sch's own difference",
        "amplifiers, this sheet's digital logic cannot run directly off them. Only",
        "ISO_P12 is consumed (a single positive LDO input); ISO_N12 is not needed.",
        "",
        "RHS_STIM_OUT'S OWN INBOUND PROTECTION: a real Intan-domain BNC, 100R series +",
        "BAT54S clamp to ISO_5V/INTAN_GND -- 'every panel input carries series",
        "resistance and clamp diodes to the rails' (this project's own global",
        "constraint), the SAME BAT54S topology gen_breakout_taskpc_digital.py's own",
        "bidirectional_clamp() already validates, referenced to THIS sheet's own local",
        "rails since the signal enters the Intan/isolated domain. Its assumed logic",
        "sense (active-HIGH, TTL/CMOS-compatible) is an ASSUMPTION about real,",
        "external, third-party Intan/RHS hardware this project has no datasheet for --",
        "flagged here explicitly, the same class RWD_CMD's own polarity already",
        "carries elsewhere in this project, needing bench confirmation before",
        "commissioning.",
    ]):
        sch.text(line, X_NOTE3, Y_NOTE3 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "CROSS-SHEET CONSEQUENCE, NOT A SCOPE OVERRUN: taskpc-digital.kicad_sch's own",
        "temporary PWR_FLAG on RHS_STIM_OUT (Task 8, placed because nothing drove that",
        "net yet) is deleted by this sheet's own build() -- see",
        "gen_breakout_taskpc_digital.py's own _place_outbound(), which already flagged",
        "this exact deletion as required the moment a real driver existed. Same class",
        "Task 10d's own comparators.kicad_sch cleanup already established a precedent",
        "for (PD1_COMP/PD2_COMP/ACC_TRIG's own flags, deleted there for the identical",
        "reason).",
        "",
        "PIN MAP VERIFICATION: ACSL-6400/ACSL-6420 against Broadcom AV02-0235EN (see",
        "gen_wl_sync_lib.py's own module comment); BAT54S/LD1117S50TR_SOT223 are real",
        "stock KiCad symbols, cross-checked directly against the raw library text via",
        "extract_symbol()/unit_pins() (same technique this project uses for every",
        "stock-symbol pin map, not assumed from the symbol name alone).",
    ]):
        sch.text(line, X_NOTE4, Y_NOTE4 + line_idx * NOTE_DY)

    return sch, refs


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "opto-intan.kicad_sch"
    sch_path.write_text(sch.render(paper="A2"))
    write_project_stub(OUT.parent / "breakout.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
