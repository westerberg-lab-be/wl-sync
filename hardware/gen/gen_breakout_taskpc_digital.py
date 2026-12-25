"""Generator for hardware/breakout/sheets/taskpc-digital.kicad_sch -- Task 8 of
docs/superpowers/plans/2026-08-13-breakout-pcb.md (.superpowers/sdd/2026-08-13-breakout-pcb/
task-8-brief.md): the breakout board's task-PC digital sheet. Both of the task PC's own
68-pin MDR connectors live here (Connector 0/1 split, spec Sec.9.2), the 19-channel inbound
protected/buffered path (task PC -> Pi at 3.3V, and a parallel 5V-buffered copy for Task
11's NI optocouplers), the 4-channel outbound path (board -> task PC), and the reward OR.
Net names are a contract other sheets and hardware/gen/check_taskpc_digital_netlist.py
depend on -- see CONTRACT nets below.

Uses the same label-per-pin technique as gen_mule.py/gen_breakout_power.py
(kicad_sch.py's Sch.place()/label()/no_connect()/power_flag()): every component pin gets
a global label at its exact schematic coordinate, two pins share a net iff their labels
share text, no wires are drawn.

Four stages, matching the brief's own step numbering:

  1. Place both task-PC MDR68 connectors. Connector 0/1 split (which port range rides
     which physical connector) is CONFIRMED, not re-derived here -- spec Sec.9.2 (closed
     2026-08-13, formerly open item 3), restated in a schematic text block per the
     brief's own "record the source in a schematic text field": Connector 0 = AI0-15 +
     P0.0-7 + all sixteen PFI lines (P1 and P2) (analog + AISENSE); Connector 1 = AI16-31
     + P0.8-31 and no PFI -- corrected 2026-10-18 against NI Figure A-5, which this said
     put P2 on Connector 1. This design uses Connector 1's digital range (P0.8-30, 23
     lines) for all 23 of the task PC's own digital lines. Connector 0 was exclusively
     analog until 2026-10-18, when it gained the line-out and PD1_COMP's PFI copy
     (_place_line_out_and_pfi()).

     FIX ROUND 1 (task-8-report.md, finding 2): the PHYSICAL pin assigned to each P0.x
     line on Connector 1, and to each AI channel + AISENSE on Connector 0, is now SOURCED
     -- NI's own "X Series User Manual: NI 632x/634x/635x/636x/637x/638x/639x Devices"
     (National Instruments part number 370784K-01, May 2019 edition, ni.com/manuals),
     Figure A-5 "NI PCIe-6323/6343 Pinout" -- the task PC's own card then. Since 2026-12-23
     the card is the PCIe-6353 (Figure A-18, "NI PCIe-6353 ... Pinout"), whose sockets differ
     only at pin 20 of each (APFI 0, APFI 1; open here): checked pin by pin against the
     PCIe-6353's own specification, Figure 9. This SHEET'S pre-fix-round-1 self, and every
     generator/checker constant below that used to read "sequential (this board's own
     choice)", instead now reads MDR1_PIN_BY_P0/MDR1_DGND_PINS/MDR0_AI_PIN/
     MDR0_AISENSE_PIN, transcribed verbatim from that figure (see those constants' own
     comments for the retrieval method and a cross-check note). Connector 0's 9
     task-PC analog channels (A_EYE_LX/LY/RX/RY, A_JOY_X/Y, A_MISC1/2/3 -- plan.md's own
     net-naming table + Task 10 Step 3, not invented here) and its AISENSE-to-AGND tie
     are wired on THIS sheet too (fix round 1, finding 3): KiCad only lets the file that
     PLACES a symbol instance attach labels to its pins, and Task 10 (which does not
     exist yet) will need Connector 0's AI pins live now that its own generator can name
     them by contract -- see _place_connector0()'s own docstring.
  2. Inbound path -- 19 channels (16 event data + strobe + RWD_CMD + STIM_TRIG), each:
     MDR68 pin -> 100R series -> BAT54S clamp (signal on the series midpoint, low side
     DGND, HIGH SIDE +5V -- never +3V3, see _bidirectional_clamp()'s own docstring for
     why, verbatim from Task 2's mule-board fix) -> fans out in PARALLEL to two
     independent buffer banks sharing that one protected node: SN74LVC541APW on +3V3
     (3 packages, 8ch each) producing the *_PI/RWD_CMD/STIM_TRIG contract nets, and
     SN74AHCT541PW on +5V (3 more packages) producing the *_BUF contract nets Task 11's
     NI optocouplers consume (ruling F2, .superpowers/sdd/2026-08-13-breakout-pcb/
     progress.md -- without this second bank, 22 LED loads would sit directly on the
     task PC's own DAQ pins). AHCT541, not the original HCT541 -- see "OUTPUT DRIVER PART:
     SN74AHCT541PW, NOT SN74HCT541PW" below for why.

     THAT RULING WAS APPLIED INCOMPLETELY, and this sheet's own third AHCT541 package now
     carries the rest of it: the `_BUF` bank named 19 SIGNALS for what is really a 30-LED
     problem, and the 11 unnamed LEDs got doubled onto pins that already had one. See
     SECOND_LEG_CHANNELS below for the full account and the numbers; the short version is
     that one AHCT541 output pin may drive exactly one ACSL-6400 LED (~7.33mA), never two.
  3. Outbound path -- 4 channels (PD1_COMP, PD2_COMP, ACC_TRIG, RHS_STIM_OUT -- each
     produced ELSEWHERE, by Task 10's comparators sheet or Task 11's opto-intan sheet,
     and consumed here BY NAME as this bank's own buffer inputs) through one more
     SN74AHCT541PW on +5V (6 of 8 channels used: those 4, plus 2 more producing
     PD1_COMP_BUF/PD2_COMP_BUF for opto-ni's own LEDs -- see COMPARATOR_OPTO_LEGS below,
     the second half of the same incompletely-applied ruling), driving Connector 1's own
     remaining 4 digital pins back to the task PC. No input protection network here (unlike step 2)
     -- brief Step 3 does not ask for one, and the general principle stated right before
     spec Sec.9 ("every panel input carries series resistance and clamp diodes") is
     specifically about INBOUND (to-the-board) signals; these are OUR OWN buffer's
     push-pull outputs driving INTO the task PC's DAQ input pins, not an externally
     sourced signal this board needs to protect itself against.
  4. Reward OR: RWD_CMD (already produced in stage 2, the LVC541 bank's own 3.3V output,
     ASSUMED active-HIGH -- idle-LOW, pulses HIGH on delivery, this design's other event
     lines' own convention; SN74LVC541APW does not invert) and a manual panel button
     combine in a 74HCT32 OR gate to
     produce RWD_DLVR. Since rev B Task 5g (ruling 192) the button reaches the gate through the
     dose sequencer (SEQ_ICS), and RWD_DLVR reaches the reward's fiber transmitter through the
     lockout, as RWD_DLVR_TX, and since Task 5h (ruling 193) through a second one, as RWD_DLVR_TX2. RWD_DLVR
     itself is what the NI and the Pi record. Since Task 5h the button is a changeover switch into a latch: RWD_BTN,
     its NO wire, is pulled DOWN and goes high only through a button's common. The fix-round text below
     is the first design's record.

     FIX ROUND 1 (task-8-report.md, finding 1 -- CRITICAL): the debounce stage places a
     SINGLE 74HCT14 Schmitt inverter, not the task-8-brief.md-specified "Schmitt inverter
     PAIR" -- that literal brief text was wrong, confirmed by tracing the circuit it
     describes: 10k pull-up to +5V + switch to DGND idles RWD_BTN HIGH/reads LOW while
     pressed; a PAIR of series inversions cancels (net non-inverting), so the debounced
     copy would ALSO idle HIGH/read LOW while pressed -- ORed against an active-HIGH
     RWD_CMD, `HIGH OR anything` is permanently HIGH, so RWD_DLVR would assert
     CONTINUOUSLY (reward driver stuck open, "delivered" stuck true in every recording),
     not pulse on delivery. A SINGLE inversion instead makes the debounced copy idle-LOW/
     active-HIGH -- the polarity an OR combination with an active-HIGH RWD_CMD actually
     needs. See place_debounce_inverter()'s own docstring (singular now, was plural) and
     _place_reward_or()'s own polarity note.

OUTPUT DRIVER PART: SN74AHCT541PW, NOT SN74HCT541PW -- every one of this sheet's own
`_BUF`/outbound octal buffers (5 packages total across this sheet; a 6th, U15, lives on
pi-interface.kicad_sch) is the AHCT variant, not the plain HCT part every one of them
started out as. Each drives exactly one ACSL-6400/6420 LED at ~7.33mA (the SECOND_LEG_
CHANNELS comment above/gen_breakout_opto_ni.py's own derivation -- fixed by the LED's own
7.0mA worst-case switching threshold, not something a driver choice can lower). SN74HCT541
is rated IOL=6mA, so 7.33mA is 22% over -- comfortably inside its own 25mA per-pin absolute
maximum, but out of the datasheet's own guaranteed-VOL condition, and the margin against
that is thinner than treating the 6mA-rated V_OL figure as if it applied at 7.33mA would
suggest: solved self-consistently against the part's own ~55 ohm output impedance (not the
datasheet's single 6mA test point), the real current is closer to ~7.18mA, uncomfortably
close to the LED's own 7.0mA floor before even accounting for VF/VCC tolerance. SN74AHCT541
-- identical pinout, identical TSSOP-20 footprint (FOOTPRINT_TSSOP20 below, unchanged),
same "74xx:74LS541"-derived KiCad symbol family -- is rated IOL=8mA, which makes 7.33mA
fully compliant with margin to spare, and also doubles the part's own absolute maxima
(25mA -> 50mA per pin, 70mA -> 100mA per package), retiring the separate concern that U8/
U9/U10 (58.6mA each, three full/near-full packages) sat at 84% of a 70mA package limit.
Value/MPN edit only, confirmed by regenerating this sheet and diffing its own component
list against the pre-swap commit: same 5 refdes (U8-U11 here, U15 on pi-interface.kicad_
sch), same footprint, same pinout (both symbols extend the same "74LS541" KiCad library
parent -- see kicad_sch.py's own extract_symbol()/_flatten_extends()), zero refdes churn.
AHCT's faster edge rates are a placement-stage consideration (series termination on the
MDR68 cable runs), not a schematic-capture one -- see hardware/breakout/design-review.md.

PANEL-INSTRUMENTATION TASK (2026-08-15) -- Changes A and B, both landing entirely on this
sheet's own reward circuit (`_place_reward_or()`/`place_reward_oneshot()`):

  [Rev B three-sided Task 5g, 2026-12-23, ruling 192: the button now starts a sequence of 1 to 8
  doses, each a short pulse, gated by the Juicer's witness; see REWARD_OR_UNITS and SEQ_ICS. Change A,
  below, is the first design's record, and none of its values is on the board.]

  CHANGE A -- manual reward becomes a one-shot. One Nexperia 74HCT123D dual retriggerable
  monostable (place_reward_oneshot(), minted out of band as U69/R191/C149/C150) now sits
  between the debounce inverter's own output (RWD_BTN_DEB) and the OR gate's second input
  (now RWD_BTN_PULSE, the one-shot's own Q) -- every hand-delivered reward gets a fixed
  ~199ms pulse regardless of hold duration. Debounce capacitor changes from 100nF to 1uF
  (10k x 1uF = 10ms, spec Sec.3.1), covering both switch bounce and the longer remote-BNC
  cable run's own connector-mating transient. See place_reward_oneshot()'s own docstring
  for the full part selection, pin-map verification, and pulse-width derivation.

  CHANGE B -- the three reward positions become real connectors: the manual button (J4)
  is now Switch:SW_Push on a real panel/chassis-mount pushbutton footprint (recessed, spec
  Sec.3.1); the remote reward jack (J5) and reward-driver output (J6) are now real BNCs
  (Connector:Conn_Coaxial / BNC_PanelMountable_Vertical, the same footprint pi-
  interface.kicad_sch's own camera-trigger BNCs use) wired exactly as their Conn_01x02
  placeholders were. This removes the 3.5mm TRS this position's own procurement
  documentation used to describe from the design entirely -- confirmed by grep, no
  generator or committed sheet, past or present, ever placed a TRS symbol/footprint (see
  _place_reward_or()'s own docstring for the full account and why a BNC, not a swap for
  swap's sake, is the point: no mating transient, and a real mechanical lock).
  [Rev B three-sided Task 5, 2026-12-16, ruling 160: J6 is removed; the reward leaves on
  fiber (RWD_DLVR_FIB, booth-fiber's U101), and J5's second port is a spare.]

  Reference designators: J4/J5/J6 keep their EXISTING numbers (in-place symbol/footprint/
  value edits at the same call sites, same position in this file's own next_ref() call
  order) -- constraint 3 (never renumber an existing refdes) is satisfied by construction
  here, not by out-of-band minting, since nothing about WHICH pin gets called moved. U69/
  R191/C149/C150 (the one-shot) ARE minted out of band, against the whole-board baseline
  (#PWR10/C148/D39/F1/FB3/J55/NT2/R190/U68) computed from every sibling sheet's own
  committed text before this task's edits -- see place_reward_oneshot()'s own docstring.

Run directly: `python3 hardware/gen/gen_breakout_taskpc_digital.py` (writes
hardware/breakout/sheets/taskpc-digital.kicad_sch). hardware/breakout/sym-lib-table
gained one new entry at this task's original commit -- Connector_Generic (Conn_01x02,
used for the three placeholder 2-pin connectors this task's own panel-instrumentation
follow-up later replaces with real parts -- see above) -- and two more at the panel-
instrumentation task: `Switch` (sym-lib-table, for Switch:SW_Push) and
`Button_Switch_THT` (fp-lib-table, for the panel pushbutton footprint) -- see
hardware/README.md. `Connector_Coaxial` (fp-lib-table) and `Connector` (sym-lib-table,
for Conn_Coaxial) were both already registered (Task 9), so the two new BNCs here needed
no further library entries.

Requires hardware/breakout/breakout.kicad_sch to already exist on disk (gen_breakout.py's
own output) -- build() reads it to compute this file's real root+sheet-symbol ancestor
path (kicad_sch.py's find_root_uuid()/find_sheet_instance_path(), same discipline
gen_breakout_power.py's own build() established at Task 7 fix round 1) rather than
defaulting to a self-referential one.
"""
from pathlib import Path

import reward_path_model as rpm
from kicad_sch import (
    Sch,
    find_max_refs,
    find_root_uuid,
    find_sheet_instance_path,
    pin_pos,
    write_project_stub,
)
from bnc_dual import (  # noqa: E402
    BNC_DUAL_FOOTPRINT, BNC_DUAL_LIB, BNC_DUAL_SYM, DualBncAllocator,
)

OUT = Path(__file__).resolve().parent.parent / "breakout" / "sheets"
BREAKOUT_ROOT_SCH = OUT.parent / "breakout.kicad_sch"
POWER_SCH = OUT / "power.kicad_sch"  # already-committed sibling sheet -- read to seed
# this sheet's own reference counters (see build()'s own comment, and kicad_sch.py's
# Sch.ref_start docstring, for why: without this, gen_breakout_power.py's own "J1"/"R1"/
# etc. and this sheet's own would collide, confirmed empirically to break
# `kicad-cli sch export netlist` (Warning: annotation errors) and
# check_mule_netlist.parse_component_values()'s own global-uniqueness assertion).
TASKPC_DIGITAL_SHEETFILE = "sheets/taskpc-digital.kicad_sch"  # exactly as breakout.kicad_sch's
# own (sheet ...) block spells its Sheetfile property (gen_breakout.py's SHEET_NAMES/
# f"sheets/{name}.kicad_sch") -- find_sheet_instance_path() matches on this literal string.

# ---------------------------------------------------------------------------
# Contract nets (task-8-brief.md's own net list, as handed down for this task -- every
# other sheet, and check_taskpc_digital_netlist.py, depend on these exact names). Rails
# consumed from Task 7: +5V, +3V3, DGND, AGND (AGND added fix round 1, for AISENSE).
#
# ANALOG_CONTRACT_NETS (fix round 1, finding 3): the 9 task-PC analog channel names are
# NOT this sheet's own invention -- plan.md's own net-naming table ("Analog sources: `A_`
# prefix ... A_EYE_LX, A_EYE_LY, A_EYE_RX, A_EYE_RY, ... A_JOY_X, A_JOY_Y ...  A_MISC1
# ...A_MISC3", "Analog destinations: `_NI`, `_TPC` suffix") plus Task 10 Step 3's own text
# ("Same topology to the task PC's Connector 0. Channels: A_EYE_LX, A_EYE_LY, A_EYE_RX,
# A_EYE_RY, A_JOY_X, A_JOY_Y, A_MISC1, A_MISC2, A_MISC3. AISENSE tied to AGND here too")
# fix the exact 9 base names and the AISENSE instruction; the `_TPC` suffix is this net's
# own domain marker (the buffered copy landing at the task-PC-facing MDR68 pin, same
# convention EVT_D0_TPC etc. already establish for digital).
# ---------------------------------------------------------------------------
# REV B THREE-SIDED, TASK 2: A_MISC1_TPC is gone with MISC1 (AMD1 goal 3). Its pin, AI6 =
# MDR68 pin 25, now carries no net and gets a no-connect marker; AI7 and AI8 keep their
# pins (the AI channel numbers below skip 6 rather than renumber).
# REV B THREE-SIDED, TASK 5D (ruling 178): AI6 (pin 25) carries the lever's position,
# A_LEVER_TPC, and AI9 (pin 66) the button's three levels, A_BUTTON_TPC (370784K Figure A-5:
# Connector 0, "AI 9 (AI 1-)" at pin 66; NRSE against AI SENSE, pin 62, so the primary name holds).
ANALOG_CONTRACT_NETS = (
    [f"A_EYE_{s}_TPC" for s in ("LX", "LY", "RX", "RY")]
    + ["A_JOY_X_TPC", "A_JOY_Y_TPC"]
    + ["A_LEVER_TPC"]
    + [f"A_MISC{n}_TPC" for n in (2, 3)]
    + ["A_BUTTON_TPC"]
)
assert len(ANALOG_CONTRACT_NETS) == 10

CONTRACT_NETS = (
    [f"EVT_D{i}_TPC" for i in range(16)] + ["EVT_STROBE_TPC"]
    + [f"EVT_D{i}_PI" for i in range(16)] + ["EVT_STROBE_PI"]
    + [f"EVT_D{i}_BUF" for i in range(16)] + ["EVT_STROBE_BUF"]
    + ["RWD_CMD", "RWD_CMD_BUF", "RWD_BTN", "RWD_DLVR", "STIM_TRIG", "STIM_TRIG_BUF"]
    + ["PD1_COMP", "PD2_COMP", "ACC_TRIG", "RHS_STIM_OUT"]
    # One optocoupler LED per driver pin (see SECOND_LEG_CHANNELS/COMPARATOR_OPTO_LEGS):
    # 5 second legs off U10's own spare channels + 2 comparator legs off the outbound
    # HCT541's own spares. Every one of these is a net this sheet PRODUCES and the opto
    # sheets consume, exactly like the *_BUF nets above.
    # Rev B (2026-12-07): EVT_STROBE_INTAN_BUF, RWD_CMD_INTAN_BUF and RWD_DLVR_INTAN_BUF
    # left with the Intan LEDs they drove (opto-intan U64); see SECOND_LEG_CHANNELS.
    + ["STIM_TRIG_INTAN_BUF"]
    + ["RWD_DLVR_BUF", "PD1_COMP_BUF", "PD2_COMP_BUF"]
    # Finding F1 (2026-08-16): RHS_STIM_OUT's own optocoupler LED moves onto a buffered
    # leg, like every other opto-ni channel -- see RHS_STIM_OUT_BUF_LEGS. This is a net
    # this sheet PRODUCES and opto-ni.kicad_sch consumes, exactly like the *_BUF nets
    # above; RHS_STIM_OUT itself remains an INPUT here, driven by opto-intan's ACSL-6420.
    + ["RHS_STIM_OUT_BUF"]
    # Rev B three-sided Task 5 (2026-12-16): RWD_DLVR_BNC (finding M3's series-resistor net
    # to J6) is gone with J6; the reward leaves on fiber from RWD_DLVR_FIB (REWARD_FIBER_LEG).
    + ["RWD_DLVR_FIB"]
    # Rev B task 6b (2026-12-07): the reward witness, U7's output to GPIO18 (REWARD_WITNESS).
    # Produced here, consumed by pi-interface.kicad_sch. Since Task 5 its input is the fiber.
    + ["RWD_WIT_PI"]
    # Task 5b item 1: the Juicer status, U7's output to GPIO19 (JUICER_STATUS_CH).
    + ["JUICER_STATUS_PI"]
    + ANALOG_CONTRACT_NETS
)
assert len(CONTRACT_NETS) == 16 + 1 + 16 + 1 + 16 + 1 + 6 + 4 + 4 + 1 + 1 + 1 + 1 + 10 == 79

# ---------------------------------------------------------------------------
# Real physical MDR68 pin assignment, SOURCED (fix round 1; task-8-report.md's own "Fix
# round 1" section documents full retrieval/verification method) -- NOT this sheet's own
# sequential guess, which is what fix round 1 replaces. Source: National Instruments, "X
# Series User Manual: NI 632x/634x/635x/636x/637x/638x/639x Devices", part number
# 370784K-01 (May 2019 edition, ni.com/manuals), Figure A-5 "NI PCIe-6323/6343 Pinout".
# The task PC's card is the PCIe-6353 since 2026-12-23: Figure A-18, the same as A-5 but for
# pin 20 of each connector, which this board leaves open. Every value below is transcribed verbatim from that
# figure's own two 68-pin tables (Connector 0 = "(AI 0-15)", Connector 1 = "(AI 16-31)"),
# cross-checked by two independent parses of the source PDF's extracted text (one by hand,
# one script-driven) that agreed exactly before either was used here.
# ---------------------------------------------------------------------------
MDR1_PIN_BY_P0 = {  # Connector 1: P0.x (x = 8..31) -> physical MDR68 pin, per Figure A-5.
    8: "52", 9: "17", 10: "49", 11: "47", 12: "19", 13: "51", 14: "16", 15: "48",
    16: "11", 17: "10", 18: "43", 19: "42", 20: "41", 21: "6", 22: "5", 23: "38",
    24: "37", 25: "3", 26: "45", 27: "46", 28: "2", 29: "40", 30: "1", 31: "39",
}
assert set(MDR1_PIN_BY_P0) == set(range(8, 32))
# Every physical pin Figure A-5 itself labels "D GND" on Connector 1 -- all 12 tied to
# this design's own DGND net (not an arbitrary 2, this sheet's own PRE-fix-round-1
# choice): a real cable's every ground pin carries return current for the 19 digital
# lines riding the same connector, and there is no reason to leave any of them unused.
MDR1_DGND_PINS = ["4", "7", "9", "12", "13", "15", "18", "35", "36", "44", "50", "53"]
assert len(MDR1_DGND_PINS) == 12

# Connector 0: AIn (n = 0..8, the first 9 of the 16 available -- this design's own 9
# task-PC analog channels use only these; which of the 9 SIGNALS maps to which AI channel
# NUMBER is this sheet's own arbitrary-but-declared choice, same class of decision as
# spec open item 6's mux default -- AI channels are electrically interchangeable ADC mux
# inputs, unlike a P0.x digital line's fixed event-code bit weight, so no source needs to
# fix this the way Finding 2 needed for Connector 1) -> physical MDR68 pin, per Figure
# A-5. NRSE mode (spec Decision 5/Sec.9.2): each AIn is used as an independent
# single-ended channel referenced to AISENSE, so only the PRIMARY "AI n" reading applies
# here -- the parenthetical differential alt-name Figure A-5 also prints for these same
# physical pins (e.g. physical pin 34 reads "AI 8 (AI 0-)") is a DIFFERENTIAL-mode
# alternative this design does not use, not a second physical pin.
MDR0_AI_PIN = {
    0: "68", 1: "33", 2: "65", 3: "30", 4: "28", 5: "60", 6: "25", 7: "57", 8: "34",
    9: "66",   # Task 5d: AI 9 (AI 1-), Figure A-5 Connector 0
}
assert set(MDR0_AI_PIN) == set(range(10))
MDR0_AISENSE_PIN = "62"  # Connector 0's own "AI SENSE" (not "AI SENSE 2", which is
# Connector 0 pins the line-out and the PFI copy use -- NI X Series User Manual
# (370784K-01) Figure A-5: AO 0 = 22, AO 1 = 21, AO GND = 55/54, PFI 7 = 38.
# NO D GND pin, deliberately (decision D3, reversed 2026-10-18): this connector already
# has AISENSE on AGND, so a D GND pin on DGND would make it the second component after
# the star-point net tie to touch both grounds, which check_breakout_power_netlist.py
# exists to forbid. The PFI copy's edge returns through Connector 1's D GND instead.
MDR0_LINE_OUT_AND_PFI_PINS = {
    "22": "AO_L_TPC", "21": "AO_R_TPC",
    "55": "AO_GND_TPC", "54": "AO_GND_TPC",
    "38": "PD1_COMP_PFI",
}
# Connector 1's -- this design uses only Connector 0's analog bank; see spec Decision 5.

# The 9 task-PC analog channels in the fixed order they consume MDR0_AI_PIN's AI0..AI8
# (this sheet's own arbitrary channel-number assignment, declared here once rather than
# implied positionally) -- (contract net name, AI channel number).
MDR0_AI_FREE = ()   # AI6, pin 25, was A_MISC1_TPC's and is A_LEVER_TPC's since Task 5d
ANALOG_CHANNELS = list(zip(ANALOG_CONTRACT_NETS, [i for i in range(10) if i not in MDR0_AI_FREE]))
assert len(ANALOG_CHANNELS) == 10

# ---------------------------------------------------------------------------
# Footprints -- picked from the part actually being ordered (same discipline
# gen_breakout_power.py's own footprint block documents; see task-7-report.md and
# hardware/README.md for the sourcing behind every one of these already established
# elsewhere in this repo).
# ---------------------------------------------------------------------------
FOOTPRINT_TSSOP20 = "Package_SO:Texas_PW0020A_TSSOP-20_4.4x6.5mm_P0.65mm"  # SN74LVC541APW /
# SN74AHCT541PW -- TI's own "PW" package code is literally TSSOP-20 (gen_mule.py's own
# choice), and identical between SN74HCT541PW and SN74AHCT541PW -- see "OUTPUT DRIVER
# PART" above; unchanged by that swap
FOOTPRINT_SOIC14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"  # SN74HCT32D / SN74HCT14D -- TI's
# own "D" package code is the standard 3.9mm-body SOIC-14, JEDEC MS-012
FOOTPRINT_SOT23 = "Package_TO_SOT_SMD:SOT-23"  # BAT54S -- the real part, no stand-in
FOOTPRINT_TESTPOINT_SMD = "TestPoint:TestPoint_Pad_D2.0mm"
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"  # 100nF decoupling/debounce
FOOTPRINT_C_0805 = "Capacitor_SMD:C_0805_2012Metric"    # C149: 22 nF C0G is not stocked in 0603 (ruling 192 (i))
FOOTPRINT_MDR68 = "wl-sync:MDR68_Male_RightAngle"
FOOTPRINT_HDR1X02 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
# Panel-instrumentation task (2026-08-15) -- the three reward positions upgrade from
# Conn_01x02 placeholders to real parts (see _place_reward_or()'s own docstring for the
# full account); the one-shot adds a real 16-pin logic IC. Every footprint below is a real
# stock KiCad entry, same "check the real part's own package" discipline as every other
# footprint in this file.
FOOTPRINT_SOIC16 = "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm"  # Nexperia 74HCT123D -- JEDEC
# MS-012 narrow-body SOIC-16, 1.27mm pitch, identical package class (just two more pins)
# to every other SOIC part already on this board (FOOTPRINT_SOIC14).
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
# Registered in fp-lib-table already; the wl-sync library entry the dual footprint lives in
# was likewise already registered (Task 6), so no new library entry is needed here either.
FOOTPRINT_PANEL_BUTTON = "wl-sync:Button_Changeover_Panel_Wires"  # J4 (Task 5h, ruling 193): three wire holes,
# NO, ground, common, for the panel's changeover button, CIT CH1NASS. Until then SW_PUSH-12mm, two nets on four holes.
FOOTPRINT_C_FILM = "wl-sync:C_Film_4030_10.5x7.6mm"      # C295, the second lit timer's film capacitor

# ---------------------------------------------------------------------------
# Layout grid -- every coordinate an exact multiple of 1.27mm (KiCad's schematic
# connection grid), same GRID() helper as every other generator in this project.
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


# Connector 1 (digital, task PC) -- the hub the inbound/outbound stages both attach to.
X_CONN1, Y_CONN1 = GRID(20), GRID(150)
# Connector 0 (analog + AISENSE) -- placed, entirely unpopulated, for Task 10.
X_CONN0, Y_CONN0 = GRID(20), GRID(560)

# 19 inbound channel rows (16 data + strobe + RWD_CMD + STIM_TRIG).
ROW0 = GRID(38.1)
ROW_PITCH = GRID(10.16)  # channels 0..18 => Y = 38.1 .. 220.98
X_R_IN = GRID(140)
X_CLAMP = GRID(170)

# LVC541 bank (+3V3), 3 packages: data0-7, data8-15, strobe/RWD_CMD/STIM_TRIG (3 of 8).
X_LVC = GRID(220)
Y_LVC1, Y_LVC2, Y_LVC3 = GRID(60.96), GRID(137.16), GRID(213.36)

# HCT541 _BUF bank (+5V), 3 packages, same channel grouping as the LVC541 bank -- each
# package's INPUT pins tap the identical *_CLAMP net the LVC541 bank's own input pins
# use (fan-out at the already-protected node, not a second R/clamp network).
X_HCTBUF = GRID(310)
Y_HCTBUF1, Y_HCTBUF2, Y_HCTBUF3 = GRID(60.96), GRID(137.16), GRID(213.36)

# Outbound HCT541 (+5V), 1 package, 8 of 8 channels used (4 outbound + 2 comparator-opto
# legs -- see COMPARATOR_OPTO_LEGS -- + 2 RHS_STIM_OUT_BUF legs added at F1).
X_OUTBUF, Y_OUTBUF = GRID(220), GRID(260)

# F1 parallel-leg bank (+5V), 4 packages -- the SECOND output of every optocoupler LED
# pair. Its own column, well clear of every existing anchor (the rightmost of those is
# the X_NOTE4 text block at 400; the one-shot occupies 260-320), so nothing here can
# collide with an already-placed part. Same 76.2mm row pitch as the _BUF bank it mirrors.
X_PARALLEL = GRID(560)
Y_PARALLEL = [GRID(60.96), GRID(137.16), GRID(213.36), GRID(289.56)]

# Reward OR block.
X_RWD_BTN, Y_RWD_BTN = GRID(45), GRID(275)
X_RWD_JACK, Y_RWD_JACK = GRID(20), GRID(315)
X_RWD_PULLUP, Y_RWD_PULLUP = GRID(50), GRID(295)
X_RWD_CAP, Y_RWD_CAP = GRID(50), GRID(310)
X_U9, Y_U9 = GRID(90), GRID(295)   # 74HCT14 (debounce inverter pair + 4 unused + power)
GATE_DY = GRID(12.7)
X_U8, Y_U8 = GRID(180), GRID(295)  # 74HCT32 (reward OR + 3 unused gates + power)
X_RWD_BNC, Y_RWD_BNC = GRID(230), GRID(295)


# One-shot block (panel-instrumentation task, 2026-08-15) -- its own column, well clear
# of every existing anchor above (X_RWD_BTN..X_RWD_BNC top out at 230; X_U9 top out at
# 90+7*GATE_DY=~168.9 vertically) and of X_NOTE4=400/Y_NOTE4=15 (a different sheet
# region entirely).
#
# ONESHOT_ROW_DY=50.8mm -- NOT 25.4mm (comparators.kicad_sch's own ROW_DY, tried first
# and WRONG for this part): the 74HCT123's own MAXIMUM local pin reach is +-12.7mm
# (pins 3/8/11/16 -- Clr on units 1/2, GND/VCC on the power unit 3 -- all four sit
# exactly there, confirmed via unit_pins(), not merely the largest of a few candidates
# eyeballed), so two ADJACENT unit rows spaced by exactly 2x12.7=25.4mm put unit N's own
# Clr pin (reaching -12.7 from ITS row) exactly on top of unit (N+1)'s own GND/VCC pin
# (reaching +12.7 from ITS row) -- confirmed the hard way: the FIRST version of this
# sheet used 25.4mm and it silently merged +5V and DGND project-wide (unit 2's Clr,
# wired to DGND, landed on the exact same coordinate as unit 3's VCC, wired to +5V) --
# caught by `kicad-cli sch erc` (`pin_to_pin`, power.kicad_sch's own #PWR3/#PWR5) and by
# the multiple_net_names warning on THIS sheet, not by anything this generator itself
# checks. 50.8mm (4x the 12.7mm max reach, comfortably more than LM339's own ~3.3x
# margin for a smaller reach) leaves a 25.4mm clear gap between any two adjacent units'
# own reach envelopes -- verified empirically after the fix (0 ERC errors, and
# check_row_pitch_exceeds_2pin_span() -- which does not even cover multi-pin ICs, only
# 2-terminal parts -- still passes clean on every 2-pin part on this sheet).
X_ONESHOT, Y_ONESHOT = GRID(290), GRID(480)
ONESHOT_ROW_DY = GRID(50.8)
X_ONESHOT_R, X_ONESHOT_C = GRID(260), GRID(320)  # Rext / Cext columns, either side of U69
X_SEQ, Y_SEQ = GRID(762), GRID(50.8)              # Task 5g's sequencer, right of the parallel buffers
X_STOP = GRID(X_SEQ + 8 * 63.5)                    # Task 5j's stop, right of the sequencer's widest row
X_NOTE6, Y_NOTE6 = GRID(290), GRID(620)  # one-shot note block, below the three unit rows
# (Y_ONESHOT + 2*ONESHOT_ROW_DY = 582.6, comfortably clear at 620)

DECOUPLE_DX = GRID(15.24)

# Text-note anchors.
X_NOTE1, Y_NOTE1 = GRID(20), GRID(15)     # connector split source + P0.x offset
# The task-PC line-out and PD1_COMP's PFI copy (2026-10-18): the free area right of
# Connector 0, which no symbol occupies (x 120-260, y 470+).
X_LINEOUT_R, X_LINEOUT_BNC = GRID(140), GRID(185)
Y_LINEOUT = (GRID(585), GRID(605))
Y_PFI_R = GRID(630)
X_NOTE7, Y_NOTE7 = GRID(120), GRID(650)
X_NOTE2, Y_NOTE2 = GRID(20), GRID(545)    # Connector 0 placeholder
X_NOTE3, Y_NOTE3 = GRID(20), GRID(390)    # reward-OR polarity concern
X_NOTE4, Y_NOTE4 = GRID(400), GRID(15)    # one LED per driver pin -- its own column,
# right of the HCT541 _BUF bank at X=310 (a TSSOP-20 symbol plus its own labels reaches
# well short of X=400), so nothing here overlaps a part or another note block.
NOTE_DY = GRID(5.08)

CHAN_A = {i: str(2 + i) for i in range(8)}   # 74x541 unit-1 pin numbers: A0..A7
CHAN_Y = {i: str(18 - i) for i in range(8)}  # ...and Y0..Y7, paired by channel: Ai+Yi=20


def two_pin(sch, libname, symname, ref_prefix, value, x, y, net1, net2, footprint="", ref=None):
    """Place a 2-pin part between two labeled nets -- same pattern as gen_mule.py's and
    gen_breakout_power.py's own two_pin() (duplicated rather than imported: kicad_sch.py,
    not any one generator, is this project's shared machinery).

    `ref`, when given, is an EXPLICIT out-of-band refdes used instead of next_ref() --
    the same mechanism place_reward_oneshot() already uses for R191/C149/C150, needed
    again for the F1 packages' own decoupling capacitors. See PARALLEL_LEG_PACKAGES.
    """
    ref = ref or sch.next_ref(ref_prefix)
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint)
    x1, y1 = pin_pos(x, y, pins["1"])
    sch.label(net1, x1, y1)
    x2, y2 = pin_pos(x, y, pins["2"])
    sch.label(net2, x2, y2)
    return ref


def bidirectional_clamp(sch, x, y, net_signal, net_hi, net_lo, ref=None):
    """Place a BAT54S wired as a genuine two-rail series-pair clamp -- IDENTICAL topology
    to gen_mule.py's own bidirectional_clamp(), validated on the mule board through two
    fix rounds (Task 2 fix rounds 1-2) and reused here VERBATIM per this task's own
    explicit instruction ("Exactly as validated on the mule").

    pin 1 "A" (anode only) -> net_lo (DGND); pin 3 "COM" (the genuine series midpoint,
    KiCad's own description: "Dual schottky barrier diode, in series") -> net_signal;
    pin 2 "K" (cathode only) -> net_hi. D1 = anode(1)->cathode(3=COM) conducts when DGND
    exceeds signal (low-side clamp); D2 = anode(3=COM)->cathode(2) conducts when signal
    exceeds net_hi (high-side clamp).

    net_hi MUST be +5V, never +3V3 (task-8-brief.md, Step 2, and see Task 2 for the full
    derivation this repeats): the '541 family here is chosen specifically because LVC
    inputs tolerate 5.5V independent of the device's own 3.3V supply -- clamping the high
    side to +3V3 instead would put every normal 5V logic high (the signal's OWN normal
    level, not a fault) into forward conduction, sinking ~13.5mA per line (over half the
    DAQ pin's 24mA rating) and ~230mA across the 17-line mule/19-line breakout-scale
    fan-in into a 3.3V rail with no way to sink it -- continuously, on every code the task
    PC emits, not just during a fault. Referenced to +5V (the signal's own normal high
    rail) the diode sees ~0V forward bias in normal operation and only genuinely
    overvoltage conditions (still safely under the LVC part's 6.5V absolute maximum) turn
    it on.

    `ref`, when given, is an EXPLICIT out-of-band refdes used instead of next_ref() -- the
    same mechanism two_pin() has, needed by the reward-witness channel (REWARD_WITNESS).
    """
    ref = ref or sch.next_ref("D")
    pins = sch.place("Diode", "BAT54S", ref, "BAT54S", x, y, footprint=FOOTPRINT_SOT23)
    px, py = pin_pos(x, y, pins["1"])
    sch.label(net_lo, px, py)
    px, py = pin_pos(x, y, pins["3"])
    sch.label(net_signal, px, py)
    px, py = pin_pos(x, y, pins["2"])
    sch.label(net_hi, px, py)
    return ref


def place_octal_buffer(sch, libname, symname, value, x, y, rail, channels, refs, role_key,
                       footprint, ref=None, cap_ref=None):
    """Place one 74x541-family octal buffer (LVC541 on +3V3, or HCT541 on +5V -- same
    physical pinout either way, see CHAN_A/CHAN_Y: input Ai at KiCad pin 2+i, tri-state
    output Yi at pin 18-i, so Ai+Yi=20 for every channel of every instance -- the
    invariant check_taskpc_digital_netlist.py's own end-to-end walk depends on, exactly
    as check_mule_netlist.py's _walk_channel() already established for the mule).
    `channels` maps local channel index (0-7) -> (input_net, output_net) for USED
    channels; channels not present are tied off safely (input -> DGND, output ->
    no-connect) -- gen_mule.py's own place_541() precedent, never leave a CMOS buffer
    input floating even when its output drives nothing.

    Two channels MAY name the same output_net deliberately: that is finding F1's
    paralleling, and it needs nothing special here because a net is a net -- what makes
    it safe is that both channels also name the same INPUT net, which
    PARALLEL_LEG_PACKAGES constructs by mirroring rather than by re-listing, and which
    tests/hardware/test_netlist.py asserts independently.

    `ref`/`cap_ref`, when given, are EXPLICIT out-of-band refdes used instead of
    next_ref() -- see PARALLEL_LEG_PACKAGES for why F1's four new packages must be
    minted that way.
    """
    ref = ref or sch.next_ref("U")
    pins = sch.place(
        libname, symname, ref, value, x, y,
        footprint=footprint,
        extra_props={"Description": "8-bit buffer/line driver, 3-state outputs"},
    )
    for i in range(8):
        a_pin, y_pin = pins[CHAN_A[i]], pins[CHAN_Y[i]]
        if i in channels:
            a_net, y_net = channels[i]
            ax, ay = pin_pos(x, y, a_pin)
            sch.label(a_net, ax, ay)
            yx, yy = pin_pos(x, y, y_pin)
            sch.label(y_net, yx, yy)
        else:
            ax, ay = pin_pos(x, y, a_pin)
            sch.label("DGND", ax, ay)
            yx, yy = pin_pos(x, y, y_pin)
            sch.no_connect(yx, yy)
    for oe_pin in ("1", "19"):
        px, py = pin_pos(x, y, pins[oe_pin])
        sch.label("DGND", px, py)  # active-low output enable, tied permanently enabled
    gx, gy = pin_pos(x, y, pins["10"])
    sch.label("DGND", gx, gy)
    vx, vy = pin_pos(x, y, pins["20"])
    sch.label(rail, vx, vy)
    cap_ref = two_pin(sch, "Device", "C", "C", "100nF", x - DECOUPLE_DX, y, rail, "DGND",
                      footprint=FOOTPRINT_C_SMALL, ref=cap_ref)
    refs.setdefault(role_key, []).append(ref)
    refs.setdefault(role_key + "_decouple_c", []).append(cap_ref)
    return ref


# ---------------------------------------------------------------------------
# THE REWARD PATH (rev B three-sided Task 5g, ruling 192; simulated in reward_path_model.py, whose
# netlist test_reward_path.py compares with this one, pin by pin). One press gives the dial's 1 to 8
# doses, each but the first waiting for the Juicer's "armed" light to return, and after a power dip a command
# that was already high is not passed on: only the next rising edge is. Designators above the board's maxima (U119, R368, C281,
# SW1, TP24), explicit, so no counter moves. R238, C163 and the net U69_RD are retired, never reused.
#
# Each table is unit -> {pin: net}; None is a no-connect.
# ---------------------------------------------------------------------------
REWARD_OR_UNITS = {                                                  # U12, SN74HCT32D
    1: {"1": "RWD_CMD", "2": "BTN_PULSE2", "3": "RWD_DLVR"},         # the task PC's command never waits; the stop on pin 2
    2: {"4": "RWD_WIT_DARK", "5": "RWD_EN_BAD", "6": "SEQ_LIT_MR"},  # dark, or the enable not good: the lit timer restarts
    3: {"9": "RWD_BTN_PULSE", "10": "SEQ_RUN_N", "8": "SEQ_STEP_MR"},   # each dose restarts the step timer
    4: {"12": "SEQ_LIT_OK", "13": "SEQ_RUN", "11": "SEQ_D"},         # start only when armed; stay running once on
    5: {"14": "+5V", "7": "DGND"},
}
REWARD_INV_UNITS = {                                                 # U13, SN74HCT14D
    1: {"1": "BTN_NO_IN", "2": "BTN_NO_N"},                          # the button's NO wire (Task 5h)
    2: {"3": "RWD_EN_OK", "4": "RWD_EN_BAD"},
    3: {"5": "SEQ_DONE", "6": "SEQ_DONE_N"},
    4: {"9": "SEQ_LIT_OK", "8": "SEQ_LIT_N"},
    5: {"11": "SEQ_LIT_RC", "10": "SEQ_LIT_DLY"},                    # the count settles before the pulse
    6: {"13": "BTN_COM_IN", "12": "BTN_COM_N"},                      # either button's common
    7: {"14": "+5V", "7": "DGND"},
}
REWARD_ONESHOT_UNITS = {                                             # U69, 74HCT123D
    1: {"1": "SEQ_HOLD", "2": "SEQ_LIT_DLY", "3": "SEQ_RUN", "4": "SEQ_PULSE_N", "13": "SEQ_PULSE",
        "14": "DGND", "15": "U69_RCEXT"},                            # pin 14 grounded: Nexperia Fig 13 note
    2: {"9": "SEQ_RUN_DLY", "10": "RWD_BTN_DEB", "11": "+5V", "5": None, "12": "BGT_LOAD_N", "6": "DGND", "7": "BGT_RCEXT"},
    3: {"16": "+5V", "8": "DGND"},
}
# ref: (library, symbol, value, footprint key, decoupler, {unit: pins})
SEQ_ICS = {
    "U120": ("74xx", "74HC74", "SN74HC74DR", 14, "C285", {           # the lockout; the run flip-flop
        1: {"1": "RWD_EN_OK", "2": "+5V", "3": "RWD_DLVR", "4": "+5V", "5": "RWD_LOCK_Q", "6": None},
        2: {"13": "SEQ_CLR_N", "12": "SEQ_D", "11": "RWD_BTN_DEB", "10": "+5V", "9": "SEQ_RUN", "8": "SEQ_RUN_N"},
        3: {"14": "+5V", "7": "DGND"}}),
    "U121": ("74xx", "74HC193", "SN74HC193DR", 16, "C286", {         # the first limit: returns of the light
        1: {"15": "DOSE_1", "1": "DOSE_2", "10": "DOSE_4", "9": "DGND", "11": "SEQ_RUN", "5": "SEQ_LIT_OK",
            "4": "+5V", "14": "DGND", "7": "SEQ_DONE", "2": None, "3": None, "6": None, "12": None, "13": None,
            "16": "+5V", "8": "DGND"}}),
    "U122": ("74xx", "74LS08", "SN74HC08DR", 14, "C287", {
        1: {"1": "RWD_LOCK_Q", "2": "RWD_DLVR", "3": "RWD_DLVR_TX"},
        2: {"4": "RWD_EN_OK", "5": "SEQ_STEP_N", "6": "SEQ_CLR_A"},
        3: {"9": "SEQ_CLR_A", "10": "SEQ_DONE_N", "8": "SEQ_CLR_N"},
        4: {"12": "SEQ_PULSE", "13": "BGT_LEFT", "11": "RWD_BTN_PULSE"},
        5: {"14": "+5V", "7": "DGND"}}),
    "U123": ("Timer", "CD4541BM", "CD4541BM96", 14, "C288", {        # the lit timer: armed for long enough
        1: {"1": "LIT_RTC", "2": "LIT_CTC", "3": "LIT_RS", "4": None, "5": "+5V", "6": "SEQ_LIT_MR", "7": "DGND",
            "8": "SEQ_LIT_OK", "9": "DGND", "10": "DGND", "11": None, "12": "DGND", "13": "DGND", "14": "+5V"}}),
    "U124": ("Timer", "CD4541BM", "CD4541BM96", 14, "C289", {        # the step timer: a dose that was not seen
        1: {"1": "STEP_RTC", "2": "STEP_CTC", "3": "STEP_RS", "4": None, "5": "+5V", "6": "SEQ_STEP_MR", "7": "DGND",
            "8": "SEQ_STEP_N", "9": "+5V", "10": "DGND", "11": None, "12": "DGND", "13": "DGND", "14": "+5V"}}),
    "U125": ("74xx", "74HC193", "SN74HC193DR", 16, "C290", {         # the second limit: N pulses per press
        1: {"15": "DOSE_1", "1": "DOSE_2", "10": "DOSE_4", "9": "+5V", "11": "BGT_LOAD_N", "5": "SEQ_PULSE_N",
            "4": "BGT_LEFT", "14": "BGT_CLR", "7": "BGT_LEFT", "2": None, "3": None, "6": None, "12": None,
            "13": None, "16": "+5V", "8": "DGND"}}),
    # Task 5h (ruling 193)
    "U126": ("74xx", "74HC14", "SN74HCT14D", 14, "C298", {
        1: {"1": "BTN_NO_N", "2": "BTN_NO_B"},
        2: {"3": "BTN_COM_N", "4": "BTN_COM_B"},
        3: {"5": "RWD_EN_N", "6": "EN_BAD2"},                        # the second lockout's own view of the enable
        4: {"9": "LIT2", "8": "LIT2_N"},
        5: {"11": "LIT2_RC", "10": "LIT2"},                          # the second lit timer's threshold
        6: {"13": "EN_BAD2", "12": "EN_OK2"},
        7: {"14": "+5V", "7": "DGND"}}),
    "U127": ("74xx", "74LS32", "SN74HCT32D", 14, "C299", {
        1: {"1": "BTN_NO_N", "2": "BTN_COM_N", "3": "BTN_SET_N"},    # pressed: both wires high
        2: {"4": "BTN_NO_B", "5": "BTN_COM_B", "6": "BTN_RST_N"},    # released: both low
        3: {"9": "SEQ_DONE", "10": "SEQ_WAIT", "8": "SEQ_HOLD"},
        4: {"12": "RWD_EN_BAD", "13": "DARK_LONG", "11": "BGT_CLR"},
        5: {"14": "+5V", "7": "DGND"}}),
    "U128": ("74xx", "74HC74", "SN74HC74DR", 14, "C300", {           # the button's latch; the second lockout
        1: {"1": "BTN_RST_N", "2": "DGND", "3": "DGND", "4": "BTN_SET_N", "5": "RWD_BTN_DEB", "6": None},
        2: {"13": "LOCK2_CLR_N", "12": "+5V", "11": "RWD_DLVR", "10": "+5V", "9": "RWD_LOCK2_Q", "8": None},
        3: {"14": "+5V", "7": "DGND"}}),
    "U129": ("Timer", "CD4541BM", "CD4541BM96", 14, "C301", {        # the dark timer: no steady light for this long
        1: {"1": "DARK_RTC", "2": "DARK_CTC", "3": "DARK_RS", "4": None, "5": "+5V", "6": "LIT2", "7": "DGND",
            "8": "DARK_LONG", "9": "DGND", "10": "DGND", "11": None, "12": "DGND", "13": "DGND", "14": "+5V"}}),
}
# (ref, value, net 1, net 2)
SEQ_PASSIVES = [
    ("R369", "15.4k", "LIT_RTC", "LIT_OSC"), ("R370", "30.9k", "LIT_RS", "LIT_OSC"),
    ("C282", "3.3nF C0G", "LIT_CTC", "LIT_OSC"),
    ("R371", "82.5k", "STEP_RTC", "STEP_OSC"), ("R372", "165k", "STEP_RS", "STEP_OSC"),
    ("C283", "3.3nF C0G", "STEP_CTC", "STEP_OSC"),
    ("R373", "10k", "SEQ_LIT_N", "SEQ_LIT_RC"), ("C284", "1nF C0G", "SEQ_LIT_RC", "DGND"),
    ("R374", "10k", "+5V", "DOSE_1"), ("R375", "10k", "+5V", "DOSE_2"), ("R376", "10k", "+5V", "DOSE_4"),
    ("R379", "10k", "+5V", "BGT_RCEXT"), ("C291", "1nF C0G", "BGT_RCEXT", "DGND"),
    # Task 5h (ruling 193). The button: each common pulled up, RWD_BTN (R24, C29) pulled down
    ("C292", "1uF", "RWD_BTN_COM", "DGND"), ("R380", "2.2k", "+5V", "RWD_BTN_COM"),
    ("R381", "2.2k", "+5V", "RWD_REM_COM"), ("C293", "1uF", "RWD_REM_COM", "DGND"),
    ("R382", "30.9k", "BTN_COM_OR", "DGND"), ("C297", "1uF", "BTN_COM_OR", "DGND"),
    ("R401", "1k", "RWD_BTN", "BTN_NO_IN"), ("R402", "1k", "BTN_COM_OR", "BTN_COM_IN"),
    # the second lit timer, and what it gates
    ("R385", "1k", "WIT_DARK2", "LIT2_CHG"), ("R386", "97.6k", "LIT2_RC", "DGND"),
    ("C295", "2.2uF PET film", "LIT2_RC", "DGND"), ("R383", "10k", "SEQ_WAIT", "DGND"),
    ("R384", "10k", "SEQ_RUN", "SEQ_RUN_DLY"), ("C294", "1nF C0G", "SEQ_RUN_DLY", "DGND"),
    # the dark timer
    ("R387", "82.5k", "DARK_RTC", "DARK_OSC"), ("R388", "165k", "DARK_RS", "DARK_OSC"),
    ("C296", "3.3nF C0G", "DARK_CTC", "DARK_OSC"),
    # the second lockout
    ("R390", "20.0k", "EN_OK2", "LOCK2_CLR_N"), ("R389", "2.2k", "RWD_DLVR_TX", "RWD_DLVR_TX2"),
    # the alarm lines to the board MCU (U78, booth-fiber): dividers only, each under 0.5 V, U78's limit when it is off
    ("R391", "100k", "SEQ_LIT_OK", "MCU_LIT"), ("R392", "4.7k", "MCU_LIT", "DGND"),
    ("R393", "100k", "LIT2", "MCU_LIT2"), ("R394", "4.7k", "MCU_LIT2", "DGND"),
    ("R395", "100k", "SEQ_RUN", "MCU_SEQ"), ("R396", "100k", "DARK_LONG", "MCU_SEQ"), ("R397", "4.7k", "MCU_SEQ", "DGND"),
    ("R398", "100k", "RWD_LOCK_Q", "MCU_LOCK"), ("R399", "100k", "RWD_LOCK2_Q", "MCU_LOCK"),
    ("R400", "4.7k", "MCU_LOCK", "DGND"),
]
# (ref, part, {pin: net}): BAV70 is two anodes (1, 2) onto one cathode (3), an OR; BAT54S one section, an AND, its
# pin 2 open: on +5V or ground it would clamp the line
SEQ_DIODES = [
    ("D61", "BAV70", {"1": "RWD_BTN_COM", "2": "RWD_REM_COM", "3": "BTN_COM_OR"}),
    ("D55", "BAV70", {"1": "LIT2_N", "2": "SEQ_RUN_N", "3": "SEQ_WAIT"}),
    ("D58", "BAV70", {"1": "LIT2_CHG", "2": "LIT2_CHG", "3": "LIT2_RC"}),
    ("D56", "BAT54S", {"1": "RWD_DLVR_TX2", "2": None, "3": "RWD_LOCK2_Q"}),
    ("D57", "BAT54S", {"1": "LOCK2_CLR_N", "2": None, "3": "RWD_EN_OK"}),
]
# Task 5j (ruling 199): the board's own stop, U130, on the way from RWD_BTN_PULSE to U12; and the last two counts on the
# alarm lines. Tables of their own, on a free part of the sheet, so nothing drawn before them moves.
STOP_ICS = {
    "U130": ("74xx", "74HC193", "SN74HC193DR", 16, "C303", {         # the third limit: 8 pulses a sequence, whatever comes
        1: {"15": "DGND", "1": "DGND", "10": "DGND", "9": "+5V", "11": "SEQ_RUN", "5": "+5V", "4": "BTN_PULSE2",
            "14": "DGND", "13": "MAX_LEFT", "2": None, "3": None, "6": None, "7": None, "12": None,
            "16": "+5V", "8": "DGND"}}),
}
STOP_PASSIVES = [
    ("R403", "2.2k", "RWD_BTN_PULSE", "BTN_PULSE2"), ("C302", "27pF C0G", "BTN_PULSE2", "DGND"),
    ("R404", "200k", "BGT_LEFT", "MCU_LIT2"), ("R405", "200k", "MAX_LEFT", "MCU_LIT"),
]
STOP_DIODES = [
    ("D62", "BAT54S", {"1": "BTN_PULSE2", "2": None, "3": "MAX_LEFT"}),
    ("D63", "BAT54S", {"1": "BTN_PULSE2", "2": None, "3": "SEQ_RUN"}),
]
SEQ_DIAL_REF, SEQ_DIAL_VALUE = "SW2", "Dose dial 1-8 (panel, BCD rotary)"
SEQ_DIAL = {"C": "DGND", "1": "DOSE_1", "2": "DOSE_2", "4": "DOSE_4"}
SEQ_TEST_POINTS = [("TP25", "SEQ_DONE"), ("TP26", "BGT_LEFT")]   # each dose limit on its own (the first-board checks)


def place_nets(sch, libname, symname, ref, value, x, y, nets, unit=1, footprint="", extra_props=None):
    """Place one unit and label every pin of it from `nets` (None: a no-connect). A pin of the symbol that
    `nets` leaves out, or the reverse, is an error."""
    pins = sch.place(libname, symname, ref, value, x, y, unit=unit, footprint=footprint, extra_props=extra_props)
    assert set(pins) == set(nets), f"{ref} unit {unit}: symbol pins {sorted(pins)}, nets for {sorted(nets)}"
    for num, net in nets.items():
        px, py = pin_pos(x, y, pins[num])
        if net is None:
            sch.no_connect(px, py)
        else:
            sch.label(net, px, py)


def place_reward_or_gate(sch, x, y, dy, refs):
    """The quad 2-input OR gate, SN74HCT32D (REWARD_OR_UNITS). KiCad has no 74HCT32 symbol, so this places
    74xx:74LS32, the pin-compatible one with real pin geometry, with the real part as its Value: units 1-4
    the gates, unit 5 the supply. Unit 1 joins the task PC's command and the button's pulse onto RWD_DLVR;
    units 2-4, spares until Task 5g, belong to the dose sequencer."""
    ref = sch.next_ref("U")
    for unit, nets in REWARD_OR_UNITS.items():
        place_nets(sch, "74xx", "74LS32", ref, "SN74HCT32D", x, y + (unit - 1) * dy, nets, unit, FOOTPRINT_SOIC14,
                   {"Description": "Quad 2-input OR gate"} if unit == 1 else None)
    cap_ref = two_pin(sch, "Device", "C", "C", "100nF", x - DECOUPLE_DX, y, "+5V", "DGND", footprint=FOOTPRINT_C_SMALL)
    refs["reward_or_u"] = ref
    refs["reward_or_decouple_c"] = cap_ref
    return ref


def place_debounce_inverter(sch, x, y, dy, refs):
    """The hex Schmitt inverter, SN74HCT14D (REWARD_INV_UNITS), on 74xx:74HC14 (no 74HCT14 symbol exists):
    units 1-6 the inverters, unit 7 the supply.

    Units 1 and 6 read the button's two wires (Task 5h, ruling 193): RWD_BTN, its NO wire, and BTN_COM_OR, either
    button's common, each through 1k. U126 inverts both again, and U127 and U128A make the latch: RWD_BTN_DEB rises
    when both wires are high, falls when both are low, and else holds. So it still idles LOW and rises at a press,
    which is what U120's clock and U69's section B want; check_taskpc_digital_netlist.py checks it. Units 2-5 serve the
    sequencer since Task 5g."""
    ref = sch.next_ref("U")
    for unit, nets in REWARD_INV_UNITS.items():
        place_nets(sch, "74xx", "74HC14", ref, "SN74HCT14D", x, y + (unit - 1) * dy, nets, unit, FOOTPRINT_SOIC14,
                   {"Description": "Hex Schmitt-trigger inverter"} if unit == 1 else None)
    cap_ref = two_pin(sch, "Device", "C", "C", "100nF", x - DECOUPLE_DX, y, "+5V", "DGND", footprint=FOOTPRINT_C_SMALL)
    refs["debounce_u"] = ref
    refs["debounce_decouple_c"] = cap_ref
    return ref


def place_reward_oneshot(sch, x, y, dy, r_x, c_x, ic_ref, r_ref, c_ref, cdec_ref, refs):
    """U69, a Nexperia 74HCT123D dual retriggerable monostable (REWARD_ONESHOT_UNITS).

    SECTION A gives each dose of a sequence its pulse: 953k and 22 nF C0G, 0.45 x R x C (its limits:
    rpm.corners()["pulse"]). Until Task 5g it was 1 uF and fired by the button; the Juicer acts on the light's
    rising edge, and a short pulse is over before a dose can be interrupted. Until Task 5i it was 442k: wl-juicer's new
    pump counts a pulse only from 3.1 ms on (ruling 197). 1000k is the most the 74HCT123 may have (Table 7). The
    first pulse fires as RD-bar (SEQ_RUN) rises at the press. The others fire when SEQ_LIT_DLY rises, one R373,
    C284 delay after the lit timer passes, so that U121 has counted that return and, at the last one, SEQ_DONE
    already holds A high. Since Task 5h A is SEQ_HOLD: SEQ_DONE, or the second lit timer not yet passed (U127C).
    RD-bar is SEQ_RUN, so nothing fires outside a sequence and the power-up trigger state (Nexperia
    12.2) is covered by the run flip-flop's clear; rev B's own RC on RD-bar (R238, C163) is retired.

    SECTION B, the spare until Task 5g, loads the second limit (U125) for about 5 us at each press of the
    button, from the press edge alone (10k, 1 nF C0G). Since Task 5h its A is SEQ_RUN a moment late, so a press inside
    a sequence grants no new budget.

    PIN MAP, checked pin by pin against Nexperia's datasheet (Rev. 03 Table 3 and Fig. 5; Rev. 10 agrees)
    and against KiCad's own 74xx:74HCT123: 1 1A, 2 1B, 3 1RD, 4 1Q-bar, 5 2Q, 6 2CEXT, 7 2REXT/CEXT, 8 GND,
    9 2A, 10 2B, 11 2RD, 12 2Q-bar, 13 1Q, 14 1CEXT, 15 1REXT/CEXT, 16 VCC. Pins 6 and 14 go to ground
    externally (its Fig 13 note). Rext from +5V to REXT/CEXT, Cext from there to ground. TI's
    CD74HCT123M/MT is obsolete; Nexperia's part is current.

    REFDES out of band (explicit), as R190/F1/J52-55 are: an ordinary next_ref() here would renumber later
    parts."""
    for unit, nets in REWARD_ONESHOT_UNITS.items():
        place_nets(sch, "74xx", "74HCT123", ic_ref, "74HCT123D", x, y + (unit - 1) * dy, nets, unit, FOOTPRINT_SOIC16,
                   {"Description": "Dual retriggerable monostable multivibrator with reset"} if unit == 1 else None)
    two_pin(sch, "Device", "R", "R", rpm.PASSIVES[r_ref][0], r_x, y, "+5V", "U69_RCEXT", footprint=FOOTPRINT_R, ref=r_ref)
    two_pin(sch, "Device", "C", "C", rpm.PASSIVES[c_ref][0], c_x, y, "U69_RCEXT", "DGND", footprint=FOOTPRINT_C_0805, ref=c_ref)
    two_pin(sch, "Device", "C", "C", "100nF", x - DECOUPLE_DX, y + 2 * dy, "+5V", "DGND",
            footprint=FOOTPRINT_C_SMALL, ref=cdec_ref)
    refs["oneshot_u"] = ic_ref
    refs["oneshot_rext"] = r_ref
    refs["oneshot_cext"] = c_ref
    refs["oneshot_decouple_c"] = cdec_ref


def _place_seq_parts(sch, x0, y, ics, passives, diodes, refs) -> float:
    """One set of the sequencer's tables from (x0, y) down: the ICs with their decouplers, the passives seven to a row,
    the diodes. Returns the diodes' row."""
    for ref, (lib, sym, value, pins, cdec, units) in ics.items():
        fp = {14: FOOTPRINT_SOIC14, 16: FOOTPRINT_SOIC16}[pins]
        for unit, nets in units.items():
            place_nets(sch, lib, sym, ref, value, GRID(x0 + (unit - 1) * 63.5), y, nets, unit, fp)
        two_pin(sch, "Device", "C", "C", "100nF", GRID(x0 - 38.1), y, "+5V", "DGND", footprint=FOOTPRINT_C_SMALL, ref=cdec)
        refs["seq_u"].append(ref)
        refs["seq_c"].append(cdec)
        y = GRID(y + 50.8)
    for i, (ref, value, n1, n2) in enumerate(passives):
        two_pin(sch, "Device", ref[0], ref[0], value, GRID(x0 - 38.1 + (i % 7) * 20.32), GRID(y + (i // 7) * 25.4),
                n1, n2, footprint=FOOTPRINT_R if ref[0] == "R" else FOOTPRINT_C_FILM if ref == "C295" else FOOTPRINT_C_SMALL,
                ref=ref)
    y = GRID(y + (len(passives) // 7 + 1) * 25.4)
    for i, (ref, part, nets) in enumerate(diodes):
        place_nets(sch, "Diode", part, ref, part, GRID(x0 + i * 38.1), y, nets, footprint=FOOTPRINT_SOT23)
    return y


def _place_reward_sequencer(sch, refs):
    """Task 5g's new parts (SEQ_ICS, SEQ_PASSIVES, the dial and the two test points), in the free area right
    of the parallel buffers, and Task 5j's stop right of them. Every ref is explicit."""
    refs["seq_u"], refs["seq_c"] = [], []
    y = _place_seq_parts(sch, X_SEQ, Y_SEQ, SEQ_ICS, SEQ_PASSIVES, SEQ_DIODES, refs)
    y = GRID(y + 38.1)
    place_nets(sch, "wl-sync", "Dial_BCD_Panel", SEQ_DIAL_REF, SEQ_DIAL_VALUE, X_SEQ, y, SEQ_DIAL,
               footprint="wl-sync:Dial_BCD_Panel_Wires")
    for i, (ref, net) in enumerate(SEQ_TEST_POINTS):
        place_nets(sch, "Connector", "TestPoint", ref, net, GRID(X_SEQ + 63.5 + i * 25.4), y, {"1": net},
                   footprint=FOOTPRINT_TESTPOINT_SMD)
    for i, line in enumerate(SEQ_NOTES):
        sch.text(line, GRID(X_SEQ - 38.1), GRID(y + 25.4) + i * NOTE_DY)
    y = _place_seq_parts(sch, X_STOP, Y_SEQ, STOP_ICS, STOP_PASSIVES, STOP_DIODES, refs)
    for i, line in enumerate(STOP_NOTES):
        sch.text(line, GRID(X_STOP - 38.1), GRID(y + 25.4) + i * NOTE_DY)


# The alarm lines at their highest, V.
ALARM_TOP_V = max(v for x in rpm.alarm_levels(rpm.CIRCUIT, rpm.VALUES).values() for _least, v in x)

# Every time here is the model's own (rpm.limits), and test_reward_path.py reads them back from the sheet. One
# fact to a line: KiCad does not keep the lines' order in the file.
SEQ_NOTES = [
    "THE DOSE SEQUENCER AND THE LOCKOUTS (Tasks 5g and 5h, rulings 192 and 193; simulated in hardware/gen/reward_path_model.py).",
    "",
    "One press gives the dial's N doses (SW2: 1 to 8, shipped at 4). U120B (SEQ_RUN) starts at a press only if SEQ_LIT_OK",
    "is high: the Juicer's witness lit, and the reward enable good, without a break for the lit timer's time.",
    f"THE LIT TIMER U123: {rpm.limits('lit')}. Any dark, or a bad enable, starts it again.",
    f"U69A's pulse: {rpm.limits('pulse')}, one at the press, and one at each return of the light but the Nth.",
    "THE FIRST LIMIT: each return of the light (SEQ_LIT_OK rising) counts U121 up from 8 - N; at 8, SEQ_DONE ends the sequence.",
    f"THE SECOND LIT TIMER, R386 and C295: {rpm.limits('lit2')}. It has its own copy of the witness (U72) and another kind of timer.",
    "Each pulse needs both timers (SEQ_WAIT, SEQ_HOLD), so 'ready' stuck on in one of them gives nothing while the Juicer is disarmed.",
    "Nothing on this board can see RWD_WIT_CLAMP itself stuck low: then each press sends one command, armed or not.",
    f"THE DARK TIMER U129: {rpm.limits('dark', 's')} without a steady light (LIT2) empties U125, so no dose is left to give after a disarm.",
    "THE SECOND LIMIT: at each press that finds no sequence open U69B loads U125 from the dial with N pulses to spend. Each pulse of U69A spends one, and",
    "U122D passes a pulse only while BGT_LEFT is high. Either limit alone stops at N, so no single failed counter, load or",
    "timer gives more than the N that the dial's lines ask for.",
    "TP25 (SEQ_DONE) and TP26 (BGT_LEFT) let each limit be checked alone on the first board.",
    f"THE STEP TIMER U124: {rpm.limits('step', 's')} after a pulse ends with no new one, the sequence ends.",
    "So after a jam, a disarm or a dead fiber the rest of the doses are dropped, not kept for later.",
    "THE LOCKOUT: U120A is cleared while the enable is not good (RWD_EN_OK, U102 section D on booth-fiber) and set by the",
    "next RISING edge of RWD_DLVR; U122A passes RWD_DLVR to the transmitter only then. A command held high through a power",
    "dip cannot light the Juicer again when power returns.",
    "THE SECOND LOCKOUT: U128B does the same after it, on R389 and D56, with its own view of RWD_EN_N (U126) for its clear.",
    "RWD_EN_N, U102, U105 and their dividers are ahead of both: a fault there can still give one extra dose if a rail dips",
    "during a command. Accepted by the user, 2026-12-23. Pin 2 of D56, D57, D62 and D63 stays open: tied to a rail, it clamps the line.",
    "THE ALARM LINES, dividers only, to the board MCU's ADC (U78 on booth-fiber): MCU_LIT and MCU_LIT2, the two lit timers,",
    "and at half the weight (200k) a dose counter each: MAX_LEFT on MCU_LIT, BGT_LEFT on MCU_LIT2;",
    "MCU_SEQ, a sequence open or a dark timer that has run out; MCU_LOCK, the two lockouts. NOTHING READS THEM YET.",
    f"READ THEM BY ADC ONLY, about 0.2 V for each 100k source that is high and 0.1 V for each 200k one, at most {ALARM_TOP_V:.2f} V: a digital input always reads low. So U78 can be",
    "off while +5V is up: its pins' limit is then 0.5 V. Keep the 200k, 100k and 4.7k values.",
    "THE DIAL SW2: a closed line is at ground, and position 8 closes all three (1, 2, 4).",
    "An open dial line gives the same or FEWER doses than set;",
    "a line shorted to ground gives the same or MORE, up to 8. Check its wires for shorts to ground at the bench.",
    "Fit its stop pin between 8 and 1. A turn during a sequence acts at the next press that starts a sequence.",
]


STOP_NOTES = [
    "THE STOP (Task 5j, ruling 199; simulated in hardware/gen/reward_path_model.py): U130, a third dose counter, holds 8 while no sequence is open.",
    "In a sequence it counts each pulse at U12's input, BTN_PULSE2, down. When the 8th has ended, its borrow, MAX_LEFT, goes low and",
    "holds that node low through D62 until the sequence ends. So one press gives at most 8 doses, whatever the parts before it do.",
    "D63 holds the node low while no sequence is open. The task PC's command is on U12's other input: the stop never touches it.",
    "R403 and C302 keep the first pulse clear of U130's load. KEEP C302 AS IT IS and the node short: BTN_PULSE2 is U130's clock, and with",
    "a larger capacitor or a long track its edge is too slow (SCLS122D).",
    "RWD_BTN_PULSE stuck high, or U122 with its outputs high, is not seen until the next press: then the reward line stays high for good.",
]


# ---------------------------------------------------------------------------
# The 19 inbound channels: (channel index, raw/MDR-side net, clamp/buffer-input net,
# LVC541-bank output net, HCT541-_BUF-bank output net). The first 17 (event data +
# strobe) carry the net-naming table's own explicit "_PI"/"_BUF" domain suffixes; the
# last two (RWD_CMD, STIM_TRIG) are named BARE at the LVC541 bank's own output -- the
# delegator's own contract net list gives these two no "_PI" variant at all, unlike
# every EVT_* channel -- so this sheet's inbound '541 output pin for RWD_CMD/STIM_TRIG
# IS the final contract net directly, not an internal name a downstream sheet would
# need to know to re-derive.
# ---------------------------------------------------------------------------
def _inbound_channel_specs():
    specs = []
    for i in range(16):
        specs.append((i, f"EVT_D{i}_TPC", f"EVT_D{i}_CLAMP", f"EVT_D{i}_PI", f"EVT_D{i}_BUF"))
    specs.append((16, "EVT_STROBE_TPC", "EVT_STROBE_CLAMP", "EVT_STROBE_PI", "EVT_STROBE_BUF"))
    specs.append((17, "RWD_CMD_TPC", "RWD_CMD_CLAMP", "RWD_CMD", "RWD_CMD_BUF"))
    specs.append((18, "STIM_TRIG_TPC", "STIM_TRIG_CLAMP", "STIM_TRIG", "STIM_TRIG_BUF"))
    return specs


INBOUND_CHANNELS = _inbound_channel_specs()
assert len(INBOUND_CHANNELS) == 19

# The 4 outbound channels: (raw/MDR-side output net (this sheet's own naming -- no other
# sheet needs to reference it by name), input net this sheet CONSUMES from elsewhere by
# name -- PD1_COMP/PD2_COMP/ACC_TRIG from Task 10's comparators sheet, RHS_STIM_OUT from
# Task 11's opto-intan sheet).
OUTBOUND_CHANNELS = [
    ("PD1_COMP", "PD1_COMP_TPC"),
    ("PD2_COMP", "PD2_COMP_TPC"),
    ("ACC_TRIG", "ACC_TRIG_TPC"),
    ("RHS_STIM_OUT", "RHS_STIM_OUT_TPC"),
]

# ---------------------------------------------------------------------------
# ONE OPTOCOUPLER LED PER DRIVER PIN -- the second leg of each doubled load.
#
# THE DEFECT THIS FIXES: the 19-channel `_BUF` bank above names 19 signals, but the board
# carries 30 optocoupler LEDs. The 11 unnamed ones ended up doubled onto driver pins that
# already had a leg: EVT_STROBE_BUF, RWD_CMD_BUF and STIM_TRIG_BUF each fed BOTH an NI
# ACSL-6400 LED and an Intan one from a single HCT541 output, and bare RWD_DLVR fed both
# of ITS optocouplers straight off the reward-OR gate. Each ACSL-6400 LED draws
# (5V - VOL - VF)/430R ~ 7.33mA (gen_breakout_opto_ni.py's own derivation), so a doubled
# pin sinks 14.7mA -- against SN74HCT541's own 6mA IOL, and against SN74HCT32's 4mA. The
# 74HCT32 case was the dangerous one: its LOW level is read by U14 (SN74LVC541APW,
# V_IL,max 0.8V), and an HCT gate's VOL at 3.7x its rated sink plausibly exceeds that,
# leaving RWD_DLVR_PI stuck HIGH -- the sync module recording reward-delivered
# continuously. That is the same failure signature as the reward-OR polarity defect this
# sheet already caught once at fix round 1.
#
# THE FIX: U10 (the _BUF bank's own third package, 3 of 8 channels used) has exactly 5
# spare channels, and this table spends all 5 of them -- one dedicated buffer pin per LED.
# The three *_INTAN_BUF legs tap the SAME *_CLAMP node their NI twin already taps (the
# established fan-out point: one protection network, N independent buffered copies -- see
# _place_inbound()), so they are genuinely parallel copies, not a re-derived signal. The
# two RWD_DLVR legs tap RWD_DLVR itself, which afterwards drives only CMOS inputs and a
# panel header -- ~0mA DC out of the 74HCT32.
#
# REV B (2026-12-07, design §3.1/§3.2): the Intan no longer receives EVT_STROBE, RWD_CMD
# or RWD_DLVR, so opto-intan's U64 and its three LEDs are gone, and with them the legs on
# U10 channels 3, 4 and 7 (EVT_STROBE_INTAN_BUF, RWD_CMD_INTAN_BUF, RWD_DLVR_INTAN_BUF).
# Channel 7 is a spare, tied off by place_octal_buffer() (input -> DGND, output -> no-connect);
# channels 3 and 4 carry the reward path (REWARD_FIBER_LEG, REWARD_WITNESS_LEG). U72 has 3 as a spare and 4 as the witness's second copy (Task 5h). The barcode's Intan LED moved
# from U64 to U65 channel 1, but its leg was never on this sheet (pi-interface's
# BARCODE_OPTO_LEGS); the stim trigger's moved from U65 channel 1 to channel 2.
#
# (channel index on U10, input net, output net, which optocoupler it drives)
# Ruling 117 (2026-12-10): RWD_DLVR's leg takes channel 2 and STIM_TRIG's own channel 6
# (BUF_CHANNEL_ORDER), so that U10's outputs stand in the order of the LED pins they drive.
SECOND_LEG_CHANNELS = [
    (5, "STIM_TRIG_CLAMP", "STIM_TRIG_INTAN_BUF", "opto-intan U65 channel 2"),
    (2, "RWD_DLVR", "RWD_DLVR_BUF", "opto-ni U60 channel 4"),
]
assert len(SECOND_LEG_CHANNELS) == 2
assert {c[0] for c in SECOND_LEG_CHANNELS} == {2, 5}, "U10 channels 2 and 5; 3 and 4 are the reward path's, 7 is spare"

# RULING 117 (2026-12-10; the user's decision "Fix the order, router picks", controller
# ruling R26): THE _BUF BANK'S CHANNEL ORDER FOLLOWS THE OPTOCOUPLERS' LED PINS. A '541's
# eight channels share one output enable, so which channel carries which signal is free;
# the signal names, the clamp nets, the LVC541 bank (and so J7's pins) and the optocoupler
# channels do not change. On the board each pair's U_a outputs (pins 11 to 18, north to
# south) leave toward the optocouplers' LED pins, and with the channels in event order
# U8's north half (EVT_D7-D4) served U57, south of U56, which its south half (EVT_D3-D0)
# served: the two halves had to cross (task 11g's corridor trial, 10 of 17). Each bank's
# events take the channel BUF_CHANNEL_ORDER[bank] gives (default: their own); the
# parallel legs mirror it (_place_parallel_legs), so both buffers of a pair swap alike.
# U8 and U9: halves swapped. U10: STIM_TRIG (local 2) and RWD_DLVR's leg trade channels 2
# and 6. check_breakout_placement.py's check 8 holds the result (EVENT_CHAINS).
_HALF_SWAP = {i: (i + 4) % 8 for i in range(8)}
BUF_CHANNEL_ORDER = {0: _HALF_SWAP, 1: _HALF_SWAP, 2: {2: 6}}


def buf_channel(bank: int, local: int) -> int:
    """The _BUF bank channel that inbound local `local` of `bank` takes (ruling 117)."""
    return BUF_CHANNEL_ORDER.get(bank, {}).get(local, local)

# REV B (2026-12-07, design §4a item 1): A 47k PULL-DOWN TO DGND ON EVERY TASK-PC INPUT,
# at the clamp node. With J3 unplugged (or the task PC's DIO lines tri-stated at its own
# boot), a clamp node carried only the 100R series resistor, the BAT54S and CMOS inputs,
# so it floated: RWD_CMD ORs into the reward driver, and STIM_TRIG fires microstimulation
# on the RHS. The design asked for "about 100k"; 100k fails at worst-case leakage (11 uA
# x 100k = 1.1 V, over the LVC541's 0.8 V V_IL), so the controller ruled 47k 1%
# (2026-12-07): 0.52 V worst case low, and the task PC's high still reaches the buffers
# at ~4.2 V against V_IH 2.0 V -- both calculations in datasheet-params.toml
# [task_pc_input_pulldown]. Refs R239-R257, one per INBOUND_CHANNELS entry in order,
# minted out of band (Task 3's ECO holds R225-R238).
INPUT_PULLDOWN_OHMS = "47k"
INPUT_PULLDOWN_REF0 = 239
X_PULLDOWN = GRID(155)  # between the series R (X_R_IN) and the clamp (X_CLAMP)

# REV B TASK 6b (2026-12-07, the user's decision; controller ruling R15, wl-juicer R-L73):
# J5B, the spare second port of the FRONT reward-remote dual BNC, is wl-juicer's "reward
# delivered" WITNESS input, read by the sync box on GPIO18. The same front end as the
# RWD_CMD inbound channel -- 100R series, a BAT54S on the inbound channels' own rails
# (+5V/DGND, bidirectional_clamp()), one FREE input of the third LVC541 (U7, +3V3: channels
# 3-7 were spare) -- with two differences:
#   - a 15k 1% PULL-UP to +3V3 in place of the 47k pull-down. wl-juicer idles LOW (it
#     sinks), so every fault, an unplugged cable included, must read HIGH. +3V3 and not
#     +5V because the node's only reader, U7, is on +3V3 (datasheet-params.toml
#     [reward_witness_pullup]).
#   - no AHCT541 leg and no NI/Intan optocoupler copy: all 24 NI opto channels are used.
# Its row is one below the 19 inbound rows. Refdes minted out of band, above the board's
# maxima (R263, D48), so no next_ref() call anywhere moves.
# (row, panel net, clamp net, U7 local channel, U7 output net, series R, clamp D, pull-up R)
#
# REV B THREE-SIDED, TASK 5 (2026-12-16; ruling 160, wl-juicer's draft at 8750b11 §2.2): the
# witness arrives on fiber. An HFBR-2412TZ on the booth-fiber sheet drives RWD_WIT_CLAMP
# directly (open collector: lit = LOW = "armed, idle"; dark, pulled or unpowered = HIGH =
# fault), so J5B and its 100R (R264) are gone and R265 is 2.2k 1 %, the draft's pull-up rule
# against the receiver's 250 uA dark leakage ([reward_witness_pullup]). D49 and U7 stay.
# (row, clamp net, U7 local channel, U7 output net, clamp D, pull-up R)
REWARD_WITNESS = (19, "RWD_WIT_CLAMP", 3, "RWD_WIT_PI", "D49", "R265")
REWARD_WITNESS_PULLUP_OHMS = "2.2k"
# Rev B three-sided Task 5b item 1 (2026-12-19): the Juicer's status line. booth-fiber's U97
# (HFBR-2412TZ) drives JUICER_STATUS, pulled up there by R321 2.2k to +3V3; U7's spare channel 4
# buffers it onto JUICER_STATUS_PI, to the CM5's GPIO19 (pi-interface). GPIO19 is not an RP1
# UART RX, so software reads the 115200-baud line with a PIO UART. It replaces U99, a second
# MCP2221A with its own USB-B (J61). No clamp: the line is on the board, from a receiver whose
# only pull-up is to +3V3. (U7 local channel, input net, output net)
JUICER_STATUS_CH = (4, "JUICER_STATUS", "JUICER_STATUS_PI")
# The reward's fiber transmitter (rev B three-sided Task 5, ruling 160): U10's spare channel 3
# buffers RWD_DLVR onto RWD_DLVR_FIB, the gate of the booth-fiber sheet's reward LED switch.
# Only on U10: its U72 mirror drives LEDs, and this leg drives one MOSFET gate.
# Task 5g (ruling 192): its input is RWD_DLVR_TX, RWD_DLVR behind the lockout (U122A). Channel 4 carries the
# witness line onto +5V logic for the sequencer: RWD_WIT_DARK, HIGH = dark.
# Task 5h (ruling 193): RWD_DLVR_TX2, behind the second lockout too (U128B, R389, D56).
# (channel index on U10, input net, output net)
REWARD_FIBER_LEG = (3, "RWD_DLVR_TX2", "RWD_DLVR_FIB")
REWARD_WITNESS_LEG = (4, "RWD_WIT_CLAMP", "RWD_WIT_DARK")
# The second lit timer's own copy of the witness, on U72, so that one buffer cannot fail both (Task 5h, ruling 193)
REWARD_WITNESS_LEG2 = (4, "RWD_WIT_CLAMP", "WIT_DARK2")

# The two comparator outputs whose NI optocoupler LED used to hang directly off the LM339
# -- a SECOND, independent defect on the same nets, and the one that survives even with
# the LM339's own supply rail correct. PD1_COMP/PD2_COMP wire DIRECTLY into the sync
# module's GPIO20/GPIO21 (pi-interface.kicad_sch, kind="direct"), and opto-ni.kicad_sch
# hung an ACSL-6400 LED on each of them whose anode sits on +5V through 430R. With the LED
# off, that node idles at ~3.6-3.8V (the LED's own leakage against the 10k pull-up to
# +3V3) -- ABOVE the 3.3V rail, held only by the module's ESD clamp; and with this board
# powered while the sync box is off, ~7mA is injected into an unpowered pad. These were
# the only 2 of the 24 NI optocoupler LEDs not driven from a buffered leg. They are now,
# from 2 of the outbound HCT541's own 4 spare channels -- the same package that already
# buffers these exact two nets toward the task PC, so no new part and no new protection
# network is involved. (output-only: no MDR68 pin, unlike OUTBOUND_CHANNELS.)
#
# (channel index on the outbound HCT541, input net, output net)
# Ruling 117 (2026-12-10): channels 6 and 7, was 4 and 5, and RHS_STIM_OUT_BUF's two legs
# 4 and 5, was 6 and 7: U11's pins 11 to 14, north to south, then carry PD2_COMP_BUF,
# PD1_COMP_BUF and RHS_STIM_OUT_BUF twice, the order of U61's LED pins 8, 6 and 4.
COMPARATOR_OPTO_LEGS = [
    (6, "PD1_COMP", "PD1_COMP_BUF"),
    (7, "PD2_COMP", "PD2_COMP_BUF"),
]

# ---------------------------------------------------------------------------
# FINDING F1(b) -- TWO BUFFER OUTPUTS PER OPTOCOUPLER LED (parametric-audit.md,
# 2026-08-16).
#
# The other half of F1. The resistor half alone (430R -> 249R, so the LED actually clears
# its 7-8mA switching floor) was implemented once, verified, and REVERTED, because it is
# not shippable on its own: 249R draws ~12.7mA, and one SN74AHCT541 output is budgeted at
# 7.5mA. Neither value works alone -- 430R starves the LED below its switching threshold,
# 249R overloads the driver -- so the two halves land together or not at all.
#
# Paralleling two outputs per LED halves the per-pin load to ~6.3mA and, just as
# importantly, fixes a PACKAGE-level limit that no per-pin check could see: the AHCT541's
# GND-pin absolute maximum is 75mA (SCLS269Q Sec.4.1) and U8/U9 each drive EIGHT LEDs.
# The drive is active-low and the event bus idles at 0x0000, so sixteen LEDs are lit
# CONTINUOUSLY -- a steady state, not a transient. At 249R unparalleled that is ~101mA
# through one ground pin.
#
# THE MIRRORS ARE COMPUTED, NOT RE-LISTED. Each new package takes the (input, output)
# pairs of the package it doubles, straight from the same tables that built the original
# -- so a channel cannot be added to one leg and forgotten on the other, and the "both
# outputs must share one input net" safety property (two tri-state outputs disagreeing is
# a short across the die, not a marginal load) holds by construction rather than by
# review. tests/hardware/test_netlist.py checks it independently anyway.
#
# REFDES ARE MINTED OUT OF BAND, exactly as U69/R191/C149-C150 already are on this sheet
# (see place_reward_oneshot()'s own REFDES note) and for the identical reason: an
# ordinary next_ref() call here would renumber every part this file places AFTER it, and
# every downstream sibling sheet seeded its own counters from this file's committed
# maxima. U70-U73 and C151-C154 sit above the whole board's current maximum (U69, C150),
# so they collide with nothing and move nothing.
#
# COUNT: this takes the board from 5 AHCT541 packages to 9. The audit estimated 9 from
# "30 LEDs plus ~12 other outputs"; the figure derived from the real netlist is the same
# 9 but for slightly different reasons -- 2 of those 30 LEDs are not buffer-driven at all
# (RHS_STIM_OUT's LED is driven by an ACSL-6420 output, and OPTO_INTAN_SPARE1_IN is an
# unpopulated spare), there are 8 rather than ~12 other outputs, and F1 itself adds a
# 29th buffer-driven LED by moving RHS_STIM_OUT's LED onto a buffered leg (see
# RHS_STIM_OUT_BUF_LEGS). 29 LEDs x 2 + 8 others = 66 channels = 9 packages, with 6
# spare -- which is also what finding F4 needs when the camera triggers are respread.
# The line-out taps' out-of-band parts: (raw AO net, tap net, series R, former J57 unit).
LINE_OUT_CHANNELS = (
    ("AO_L_TPC", "AO_L_BNC", "R221", 1),
    ("AO_R_TPC", "AO_R_BNC", "R222", 2),
)
# R221/R222 were 100 ohm: protection against a shorted cable and isolation from coax capacitance.
# The taps are internal now (no cable), and each tap's receiver needs equal source resistance in its
# signal leg (this resistor) and its shield leg (R274/R275 on analog-frontend) to keep the INA105's
# bridge balanced and /2 at 0.4997 on the existing 10.0k/19.6k dividers: 1k each (rev B three-sided,
# Task 2 fix round 1). R223, the PFI copy's resistor, stays 100 ohm.
LINE_OUT_SERIES_VALUE = "1k"
PFI_SERIES_REF = "R223"
PARALLEL_LEG_REFS = [("U70", "C151"), ("U71", "C152"), ("U72", "C153"), ("U73", "C154")]

# RHS_STIM_OUT's own LED needs a buffered leg, which it did not have before F1. Its
# driver is an ACSL-6420 output (opto-intan's inbound channel), NOT a buffer, so it
# cannot be paralleled -- and at 249R its LED alone draws ~12.7mA, which with the 3.9k
# pull-up already on that net is ~13.9mA against the ACSL's own 13mA I_OL budget. It was
# the ONE channel of opto-ni's 24 whose LED hung directly on a non-buffer output; at 430R
# that was comfortably inside spec (8.6mA) and gen_breakout_opto_ni.py's own
# NI_CHANNELS comment records it as a deliberate, checked exception. The resistor change
# retires that exception, so the LED moves to a buffered leg like every other channel and
# the ACSL output is left driving only its pull-up (~1.2mA). U11's channel 3 already
# takes RHS_STIM_OUT as an input, so both legs sit on the package that already has it.
RHS_STIM_OUT_BUF_LEGS = [(4, "RHS_STIM_OUT", "RHS_STIM_OUT_BUF"),
                         (5, "RHS_STIM_OUT", "RHS_STIM_OUT_BUF")]   # ruling 117: was 6, 7


def _place_connector0(sch, refs):
    """Step 1, Connector 0: analog + AISENSE, per spec Sec.9.2's own confirmed split
    (AI0-15 + P0.0-7 + P1.0-7).

    FIX ROUND 1 (task-8-report.md, finding 3): pre-fix-round-1, this placed Connector 0
    with EVERY pin no_connect, reasoning that Task 10 (which owns the front-end/buffer
    circuitry the 9 task-PC analog channels need) should wire it. That is wrong division
    of labour, not just incomplete: KiCad only lets the .kicad_sch file that PLACES a
    symbol instance attach labels to its own pins, so if this sheet leaves Connector 0's
    AI pins unlabelled, Task 10's own generator (a DIFFERENT file) can never name them --
    the same constraint _place_connector1() already has to respect for Connector 1.
    Since this project's connectivity is entirely label-based (module docstring), the fix
    is straightforward: attach the 9 task-PC analog channels' own GLOBAL LABELS to
    Connector 0's AI pins HERE, now, using the plan's own fixed contract names
    (ANALOG_CONTRACT_NETS/ANALOG_CHANNELS above) -- Task 10 simply drives the same names
    from its own buffer outputs when it exists, exactly like every other cross-sheet net
    in this design already works. This sheet still does not build any analog circuitry
    (no op-amps, no series R, no clamps -- that is genuinely Task 10's own front-end/
    buffer work, per plan.md Task 10 Steps 1-3); it only makes the 10 pins Task 10 will
    need (9 AI channels + AISENSE) nameable from outside this file.

    Also ties AISENSE (MDR0_AISENSE_PIN, physical pin 62) directly to AGND -- spec
    Decision 5 and Task 10 Step 3's own text ("AISENSE tied to AGND here too"): this
    single wire is what makes NRSE work on the NI side (every AI channel reads against
    this one shared reference instead of needing 16 dedicated differential pairs), and is
    named in the finding as "the easiest thing on the board to omit by accident" --
    checked explicitly by check_taskpc_digital_netlist.py's own verify().

    Every one of Connector 0's other 58 pins (P0.0-7/P1.0-7/P2.x-on-this-connector, the
    7 spare AI channels AI9-AI15, D GND, +5V, AO0/AO1/AOGND, NC -- see MDR1_PIN_BY_P0's
    sibling table in this file's own "Fix round 1" report section for the full Connector
    0 pinout) stays no_connect, unchanged: none of them are in this task's own contract,
    and reaching for them now would be inventing wiring nobody has asked this sheet to
    carry. If Task 10 later needs one of those (say, a second DGND reference), it will
    hit the identical "only the placing file can label this pin" constraint this fix
    round resolves for the analog channels -- flagged here for whoever hits it next.
    """
    ref = sch.next_ref("J")
    pins = sch.place(
        "wl-sync", "MDR68_Male", ref,
        "Connector 0 (analog + AISENSE, task PC NI)",
        X_CONN0, Y_CONN0, footprint=FOOTPRINT_MDR68,
    )
    refs["conn0"] = ref
    used = set()

    for net_name, ai_chan in ANALOG_CHANNELS:
        pin_num = MDR0_AI_PIN[ai_chan]
        x, y = pin_pos(X_CONN0, Y_CONN0, pins[pin_num])
        sch.label(net_name, x, y)
        used.add(pin_num)

    x, y = pin_pos(X_CONN0, Y_CONN0, pins[MDR0_AISENSE_PIN])
    sch.label("AGND", x, y)
    used.add(MDR0_AISENSE_PIN)

    # The task-PC line-out and PD1_COMP's PFI copy (2026-10-18,
    # hardware/breakout/line-out-and-pfi-copy.md); _place_line_out_and_pfi() draws the
    # parts behind these labels. AO GND gets its OWN net, never DGND or AGND: NI ties
    # it to D GND on the card already, so a board plane on it would carry the
    # amplifier's return current.
    for pin, net in MDR0_LINE_OUT_AND_PFI_PINS.items():
        x, y = pin_pos(X_CONN0, Y_CONN0, pins[pin])
        sch.label(net, x, y)
        used.add(pin)

    for n in range(1, 69):
        num = str(n)
        if num not in used:
            x, y = pin_pos(X_CONN0, Y_CONN0, pins[num])
            sch.no_connect(x, y)

    for line_idx, line in enumerate([
        "Connector 0 (analog + AISENSE): 10 task-PC analog channels + AISENSE wired here",
        "(fix round 1, finding 3); Task 10 drives these SAME contract net names from its",
        "own front-end/buffer outputs (plan.md Task 10 Step 3) -- no buffer/series-R/",
        "clamp circuitry lives on THIS sheet, only the labelled connection point does.",
        "Physical pins sourced from NI's X Series User Manual (370784K-01), Figure A-18",
        "(the PCIe-6353), same source as Connector 1 below -- see this",
        "generator's own MDR0_AI_PIN/MDR0_AISENSE_PIN and task-8-report.md \"Fix round 1\".",
        "AI0=pin68=A_EYE_LX_TPC  AI1=pin33=A_EYE_LY_TPC  AI2=pin65=A_EYE_RX_TPC",
        "AI3=pin30=A_EYE_RY_TPC  AI4=pin28=A_JOY_X_TPC   AI5=pin60=A_JOY_Y_TPC",
        "AI6=pin25=A_LEVER_TPC (Task 5d)  AI7=pin57=A_MISC2_TPC  AI8=pin34=A_MISC3_TPC",
        "AI9=pin66=A_BUTTON_TPC (Task 5d, ruling 178; NRSE, so AI 9, not AI 1-)",
        "AISENSE=pin62 -> AGND (NRSE reference -- spec Decision 5; the easiest wire on",
        "this board to omit by accident, so check_taskpc_digital_netlist.py asserts it).",
        "Line-out and PFI copy (2026-10-18): AO0=pin22=AO_L_TPC  AO1=pin21=AO_R_TPC",
        "AO GND=pins55,54=AO_GND_TPC (own net, no board plane)  PFI7=pin38=PD1_COMP_PFI",
        "No D GND pin here: AISENSE is already on AGND, and one connector on both grounds",
        "breaks the single star point. All 16 PFI lines are on THIS connector (NI A-5).",
        "Remaining 51 pins (spare AI10-15, P0.0-7, other PFI, D GND, +5V, NC) stay",
        "no_connect -- see _place_connector0()'s own docstring.",
    ]):
        sch.text(line, X_NOTE2, Y_NOTE2 + line_idx * NOTE_DY)


def _place_connector1(sch, refs):
    """Step 1, Connector 1: digital, per spec Sec.9.2's own confirmed split (AI16-31 +
    P0.8-31; no PFI line is on this connector -- NI Figure A-5, corrected 2026-10-18).
    This design's own 23 task-PC digital lines (19 out + 4 in, spec Sec.3.1) all ride
    here, on the P0.8-P0.30 range of the 24 available on P0.8-31 -- leaving P0.31 spare.

    FIX ROUND 1 (task-8-report.md, finding 2): physical MDR68 pin assignment is now
    SOURCED, not this sheet's own PRE-fix-round-1 sequential guess (pins "1".."23" for
    the 23 signals, "24"/"25" for two arbitrary DGND references) -- that guess was
    flagged, correctly, as a real risk: "wrong means the cable delivers every event-code
    bit to the wrong DAQ line, and it would pass ERC, pass the channel-walk checker, and
    fail only on a bench." NI's own device pinout DOES exist and does fix this: "X Series
    User Manual: NI 632x/634x/635x/636x/637x/638x/639x Devices" (National Instruments
    370784K-01, May 2019, ni.com/manuals), Figure A-5 "NI PCIe-6323/6343 Pinout",
    the task PC's card until 2026-12-23; for its PCIe-6353, Figure A-18, the same here. Every P0.x position and every D GND
    position below (MDR1_PIN_BY_P0/MDR1_DGND_PINS, module-level above) is transcribed
    verbatim from that figure, cross-checked by two independent parses of the source
    PDF's own extracted text that agreed exactly -- see task-8-report.md's "Fix round 1"
    for the retrieval method. This is no longer an open item needing bench confirmation
    before cabling; it is sourced from the same manual spec Sec.9.2/9.3 already cites for
    the connector-level split, just extended to the individual pin level.
    """
    ref = sch.next_ref("J")
    pins = sch.place(
        "wl-sync", "MDR68_Male", ref, "Connector 1 (digital, task PC NI)",
        X_CONN1, Y_CONN1, footprint=FOOTPRINT_MDR68,
    )
    refs["conn1"] = ref
    used = set()
    for line_idx, line in enumerate([
        "Connector 0/Connector 1 split confirmed from NI's own device specifications",
        "(PCIe-6353 task-PC card, NI 370784K-01 Figure A-18; pin 20, APFI, is open;",
        "spec Sec.9.3): Connector 0 = AI0-15 + P0.0-7 + P1.0-7 (analog+AISENSE).",
        "Connector 1 = AI16-31 + P0.8-31, NO PFI (digital). See spec Sec.9.2, closed",
        "2026-08-13 (formerly open item 3).",
        "All 23 task-PC digital lines (19 out + 4 in) ride Connector 1, P0.8-P0.30 of",
        "the 24 available on P0.8-31. Event data bits occupy P0.8-P0.23, NOT P0.0-",
        "P0.15 -- MonkeyLogic must be configured for this non-zero-based line range.",
        "Physical MDR68 pin per P0.x line is SOURCED (fix round 1, finding 2), not",
        "sequential -- NI's own X Series User Manual (370784K-01), Figure A-18",
        "(NI PCIe-6353): P0.8=pin52 P0.9=pin17 P0.10=pin49 P0.11=pin47",
        "P0.12=pin19 P0.13=pin51 P0.14=pin16 P0.15=pin48 P0.16=pin11 P0.17=pin10",
        "P0.18=pin43 P0.19=pin42 P0.20=pin41 P0.21=pin6 P0.22=pin5 P0.23=pin38",
        "P0.24=pin37(STROBE) P0.25=pin3(RWD_CMD) P0.26=pin45(STIM_TRIG)",
        "P0.27=pin46(PD1_COMP) P0.28=pin2(PD2_COMP) P0.29=pin40(ACC_TRIG)",
        "P0.30=pin1(RHS_STIM_OUT) P0.31=pin39 (spare, no_connect). D GND (all 12 real",
        "pins tied, not an arbitrary 2): 4,7,9,12,13,15,18,35,36,44,50,53.",
        "See this generator's own MDR1_PIN_BY_P0/MDR1_DGND_PINS and",
        "task-8-report.md \"Fix round 1\" for the full retrieval/cross-check method.",
    ]):
        sch.text(line, X_NOTE1, Y_NOTE1 + line_idx * NOTE_DY)

    for ch_idx, raw_net, _clamp, _pi, _buf in INBOUND_CHANNELS:
        pin_num = MDR1_PIN_BY_P0[8 + ch_idx]
        x, y = pin_pos(X_CONN1, Y_CONN1, pins[pin_num])
        sch.label(raw_net, x, y)
        used.add(pin_num)

    for i, (_in_net, raw_out_net) in enumerate(OUTBOUND_CHANNELS):
        pin_num = MDR1_PIN_BY_P0[27 + i]
        x, y = pin_pos(X_CONN1, Y_CONN1, pins[pin_num])
        sch.label(raw_out_net, x, y)
        used.add(pin_num)

    for gnd_pin in MDR1_DGND_PINS:
        x, y = pin_pos(X_CONN1, Y_CONN1, pins[gnd_pin])
        sch.label("DGND", x, y)
        used.add(gnd_pin)

    for n in range(1, 69):
        num = str(n)
        if num not in used:
            x, y = pin_pos(X_CONN1, Y_CONN1, pins[num])
            sch.no_connect(x, y)

    return pins


def _place_inbound(sch, refs):
    """Step 2: 19 inbound channels, each MDR68 pin -> 100R -> BAT54S clamp (high side
    +5V) -> fans out in parallel to the LVC541 (+3V3) bank's own input pin AND the
    HCT541 _BUF bank's own input pin -- one protection network serving two independent
    buffered copies, not two separate R/clamp networks. See INBOUND_CHANNELS for the
    exact net names each of the 19 channels carries at every hop.
    """
    refs["inbound_r"] = []
    refs["inbound_clamp_d"] = []

    for ch_idx, raw_net, clamp_net, _pi_net, _buf_net in INBOUND_CHANNELS:
        y = ROW0 + ch_idx * ROW_PITCH
        r_ref = two_pin(sch, "Device", "R", "R", "100", X_R_IN, y, raw_net, clamp_net, footprint=FOOTPRINT_R)
        refs["inbound_r"].append(r_ref)
        d_ref = bidirectional_clamp(sch, X_CLAMP, y, clamp_net, "+5V", "DGND")
        refs["inbound_clamp_d"].append(d_ref)
        pd_ref = two_pin(sch, "Device", "R", "R", INPUT_PULLDOWN_OHMS, X_PULLDOWN, y, clamp_net, "DGND",
                         footprint=FOOTPRINT_R, ref=f"R{INPUT_PULLDOWN_REF0 + ch_idx}")
        refs.setdefault("inbound_pulldown_r", []).append(pd_ref)

    # The reward-witness channel (REWARD_WITNESS): the clamp and a pull-UP; the fiber
    # receiver on booth-fiber drives the clamp node (Task 5: R264 and J5B are gone).
    w_row, w_clamp, w_local, w_pi, w_d, w_pu = REWARD_WITNESS
    y = ROW0 + w_row * ROW_PITCH
    refs["witness_clamp_d"] = bidirectional_clamp(sch, X_CLAMP, y, w_clamp, "+5V", "DGND", ref=w_d)
    refs["witness_pullup_r"] = two_pin(sch, "Device", "R", "R", REWARD_WITNESS_PULLUP_OHMS, X_PULLDOWN, y,
                                       w_clamp, "+3V3", footprint=FOOTPRINT_R, ref=w_pu)

    # LVC541 bank (+3V3): U1 data0-7, U2 data8-15, U3 strobe/RWD_CMD/STIM_TRIG (3 of 8),
    # + the reward witness on channel 3 (4 of 8).
    lvc_channels = [{}, {}, {}]
    for ch_idx, _raw, clamp_net, pi_net, _buf in INBOUND_CHANNELS:
        bank, local = divmod(ch_idx, 8)
        lvc_channels[bank][local] = (clamp_net, pi_net)
    assert w_local not in lvc_channels[2], f"witness channel {w_local} collides with an inbound channel"
    lvc_channels[2][w_local] = (w_clamp, w_pi)
    s_local, s_in, s_pi = JUICER_STATUS_CH
    assert s_local not in lvc_channels[2], f"status channel {s_local} collides"
    lvc_channels[2][s_local] = (s_in, s_pi)
    for bank_idx, (x, y) in enumerate([(X_LVC, Y_LVC1), (X_LVC, Y_LVC2), (X_LVC, Y_LVC3)]):
        place_octal_buffer(
            sch, "74xx", "74LS541", "SN74LVC541APW", x, y, "+3V3",
            lvc_channels[bank_idx], refs, "lvc541", FOOTPRINT_TSSOP20,
        )

    # HCT541 _BUF bank (+5V): U4 data0-7_BUF, U5 data8-15_BUF, U6 strobe/RWD_CMD/
    # STIM_TRIG _BUF + the 5 second legs (8 of 8) -- same channel grouping, input taps the
    # SAME *_CLAMP net.
    buf_channels = [{}, {}, {}]
    for ch_idx, _raw, clamp_net, _pi, buf_net in INBOUND_CHANNELS:
        bank, local = divmod(ch_idx, 8)
        buf_channels[bank][buf_channel(bank, local)] = (clamp_net, buf_net)   # ruling 117
    # One LED per driver pin -- see SECOND_LEG_CHANNELS' own comment for the defect these
    # channels fix. Rev B: two of them, so the third package uses 5 of 8.
    for local, in_net, out_net, _dest in SECOND_LEG_CHANNELS:
        assert local not in buf_channels[2], f"second-leg channel {local} collides with an inbound channel"
        buf_channels[2][local] = (in_net, out_net)
    for f_local, f_in, f_out in (REWARD_FIBER_LEG, REWARD_WITNESS_LEG):
        assert f_local not in buf_channels[2], f"the reward path's channel {f_local} is taken"
        buf_channels[2][f_local] = (f_in, f_out)
    assert sorted(buf_channels[2]) == [0, 1, 2, 3, 4, 5, 6], f"third _BUF package channels: {sorted(buf_channels[2])}"
    for bank_idx, (x, y) in enumerate([(X_HCTBUF, Y_HCTBUF1), (X_HCTBUF, Y_HCTBUF2), (X_HCTBUF, Y_HCTBUF3)]):
        place_octal_buffer(
            sch, "74xx", "74AHCT541", "SN74AHCT541PW", x, y, "+5V",
            buf_channels[bank_idx], refs, "hct541_buf", FOOTPRINT_TSSOP20,
        )

    for line_idx, line in enumerate([
        "ONE OPTOCOUPLER LED PER DRIVER PIN.",
        "",
        "Each ACSL-6400/6420 LED on this board is fed from +5V through 249R and draws",
        "~12.7mA as of finding F1 (2026-08-16; it was 430R/~7.33mA when this note was",
        "written, which under-drove every LED on the board -- see the F1 note block).",
        "The value cannot simply be reduced: it is pinned between the part's 7-15mA",
        "recommended band and its 7.0mA worst-case switching threshold. A driver pin",
        "with TWO LEDs on it sinks double, which is what this note block is about; F1",
        "separately gives each SINGLE LED two outputs, which is the opposite thing.",
        "",
        "The _BUF bank names 19 SIGNALS, but the board carries 30 LEDs. The 11 unnamed",
        "ones were doubled up: EVT_STROBE_BUF, RWD_CMD_BUF and STIM_TRIG_BUF each fed",
        "an NI LED AND an Intan LED from one HCT541 output (14.7mA vs 6mA IOL), and",
        "bare RWD_DLVR fed both of its optocouplers straight off the 74HCT32 reward-OR",
        "gate (14.7mA vs 4mA IOL). That last one was the dangerous one: RWD_DLVR's LOW",
        "is read by the LVC541 level-shifter (V_IL,max 0.8V), and an HCT gate's VOL at",
        "3.7x its rated sink plausibly exceeds that -- leaving RWD_DLVR_PI stuck HIGH,",
        "the sync module recording reward-delivered continuously. Same failure",
        "signature as the reward-OR polarity defect caught here at fix round 1.",
        "",
        "Second legs on the third _BUF package, one LED per pin (rev B, 2026-12-07):",
        "  ch5 STIM_TRIG_CLAMP  -> STIM_TRIG_INTAN_BUF    (opto-intan U65 ch2)",
        "  ch6 RWD_DLVR         -> RWD_DLVR_BUF           (opto-ni    U60 ch4)",
        "Rev A also drove EVT_STROBE_INTAN_BUF (ch3), RWD_CMD_INTAN_BUF (ch4) and",
        "RWD_DLVR_INTAN_BUF (ch7) for opto-intan's U64, which rev B removes. Ch3 and ch4 now",
        "carry RWD_DLVR_TX to the reward transmitter and the witness to the sequencer; ch7 is spare.",
        "",
        "STIM_TRIG_INTAN_BUF taps the SAME *_CLAMP node its NI twin already taps --",
        "the established fan-out point, one protection network with N buffered copies",
        "hanging off it. RWD_DLVR_BUF taps RWD_DLVR itself, which afterwards drives",
        "only CMOS inputs and a panel header: ~0mA DC out of the 74HCT32.",
        "",
        "47k PULL-DOWNS (rev B, design Sec.4a item 1): every inbound clamp node has",
        "47k 1% to DGND (R239-R257), so an unplugged J3 reads LOW. Before, RWD_CMD and",
        "STIM_TRIG floated: one ORs into the reward driver, the other fires",
        "microstimulation on the RHS.",
        "",
        "REWARD WITNESS (rev B three-sided Task 5, ruling 160): the booth-fiber sheet's",
        "HFBR-2412TZ DATA -> RWD_WIT_CLAMP (D49 BAT54S to +5V/DGND, R265 2.2k 1% PULL-UP",
        "to +3V3) -> U7 A3 -> Y3 -> RWD_WIT_PI -> GPIO18. Lit = LOW = armed and idle; dark,",
        "a pulled fiber or the receiver unpowered = HIGH = fault. The witness left J5B; R264 is gone.",
        "",
        "JUICER STATUS (Task 5b item 1): booth-fiber's HFBR-2412TZ DATA -> JUICER_STATUS",
        "(R321 2.2k 1% to +3V3 there) -> U7 A4 -> Y4 -> JUICER_STATUS_PI -> GPIO19 (J7 pin 35).",
        "GPIO19 is not an RP1 UART RX: software reads it with a PIO UART. Dark = HIGH = mark.",
        "",
        "DRIVER PART IS SN74AHCT541PW, NOT SN74HCT541PW (Value/MPN only -- identical",
        "pinout and TSSOP-20 footprint, both symbols extend the same 74LS541 KiCad",
        "part). Each LED is 7.33mA, fixed by the LED's own 7.0mA worst-case switching",
        "threshold, not a driver choice. HCT541's own rated IOL is 6mA (7.33mA is 22%",
        "over, and self-consistently against the part's own ~55ohm output impedance --",
        "not the single 6mA datasheet test point -- closer to 7.18mA against that same",
        "7.0mA floor). AHCT541's rated IOL is 8mA: 7.33mA is fully compliant, and both",
        "absolute maxima double (25mA->50mA/pin, 70mA->100mA/package), retiring the",
        "separate 58.6mA-of-70mA concern on U8/U9/U10 too.",
    ]):
        sch.text(line, X_NOTE4, Y_NOTE4 + line_idx * NOTE_DY)


def _place_outbound(sch, refs):
    """Step 3: 4 outbound channels through one more SN74AHCT541PW on +5V (4 of 8
    channels), driving Connector 1's own pins 20-23 back to the task PC. Input nets
    (PD1_COMP, PD2_COMP, ACC_TRIG, RHS_STIM_OUT) are produced ELSEWHERE (Task 10's
    comparators sheet; Task 11's opto-intan sheet) and consumed here by name -- this
    sheet does not need to know how they're generated, only that these names are the
    contract. No series-R/clamp input protection (unlike Step 2): these are OUR OWN
    push-pull buffer outputs driving INTO the task PC's DAQ input pins, not an
    externally sourced signal needing protection on ITS way in (see module docstring).

    TEMPORARY SCAFFOLDING, flagged loudly rather than left silent: as of this task,
    Tasks 10/11 (the real drivers of these 4 nets) do not exist yet, so
    kicad-cli sch erc's own `pin_not_driven` check correctly reports U7's own A0-A3 as
    undriven (confirmed empirically -- this is a genuine, not a false, finding on the
    CURRENT, incomplete project). A `sch.power_flag()` per net (same "assert this net IS
    driven, even though ERC can't see why from here" mechanism gen_breakout_power.py's
    own build() uses for ISO_P15_FILT/ISO_N15_FILT) clears it.

    UNLIKE the power sheet's own permanent flags, these four were NOT meant to survive
    Tasks 10/11: confirmed empirically (a throwaway test schematic, not guessed) that a
    PWR_FLAG (a `power_out`-typed pin) landing on the SAME net as an LM339 comparator's
    own `open_collector`-typed output pin -- Task 10's own named part for
    PD1_COMP/PD2_COMP/ACC_TRIG -- trips ERC's `pin_to_pin` rule: "Pins of type Open
    collector and Power output are connected". So whoever implements Task 10 (for
    PD1_COMP/PD2_COMP/ACC_TRIG) and Task 11 (for RHS_STIM_OUT, an optocoupler output
    task-11-brief.md itself describes as "totem-pole or open-collector") MUST delete
    that net's own `sch.power_flag()` call below the moment their own real driving pin
    is wired to it -- left in place, it will not merely be redundant, it will actively
    break their own sheet's ERC. Flagged again in this task's own report.

    TASK 10D UPDATE (comparators.kicad_sch, task-10d-report.md): PD1_COMP/PD2_COMP/
    ACC_TRIG now have exactly the real driver this docstring predicted -- one LM339's
    own open_collector output pin per net, wired on that sheet -- so their own three
    PWR_FLAGs are deleted below, precisely as instructed above. Confirmed empirically
    by regenerating this file against the real, now-committed comparators.kicad_sch and
    reading kicad-cli sch erc's own output, not assumed from the docstring's own
    prediction alone: before this fix, the whole-project ERC reported exactly the 3
    predicted `pin_to_pin` errors (plus one unrelated `pin_not_driven` on the DAC's own
    SCL pin, awaiting Task 12) -- 3 errors total; after, 0.

    TASK 11 UPDATE (opto-intan.kicad_sch): RHS_STIM_OUT -- the one net this docstring's
    own STILL_PENDING_OUTBOUND set was still tracking -- now ALSO has its own real
    driver (ACSL-6420's own VO3 open_collector pin, opto-intan.kicad_sch's own inbound
    channel), so its PWR_FLAG is deleted below too, by the identical mechanism and for
    the identical reason. Confirmed the same way: regenerated against the real,
    committed opto-intan.kicad_sch and read kicad-cli sch erc's own output (0 errors
    both before and after this specific deletion in isolation, since RHS_STIM_OUT's
    flag was the LAST one remaining and nothing else in this project's own current
    state depends on it) rather than assumed from the docstring's own prediction alone.
    STILL_PENDING_OUTBOUND is now empty -- all 4 outbound channels have a real driver.
    """
    channels = {i: (in_net, out_net) for i, (in_net, out_net) in enumerate(OUTBOUND_CHANNELS)}
    # Plus, at F1, this package's own last 2 spare channels: BOTH legs of
    # RHS_STIM_OUT_BUF. See RHS_STIM_OUT_BUF_LEGS for why that LED needed a buffered leg
    # at all once the resistor changed. Both legs land here rather than one here and one
    # on the parallel bank because channel 3 already takes RHS_STIM_OUT as its input, so
    # the whole pair sits on the package that already has the signal -- and a package
    # carrying both legs of one LED still only sinks that LED's ~12.7mA, nowhere near the
    # 75mA ground-pin limit. 8 of 8 channels used after this.
    for local, in_net, out_net in RHS_STIM_OUT_BUF_LEGS:
        assert local not in channels, f"RHS_STIM_OUT_BUF leg {local} collides with an outbound channel"
        channels[local] = (in_net, out_net)
    # Plus the 2 comparator-optocoupler legs -- see COMPARATOR_OPTO_LEGS' own comment.
    # These take the same 2 input nets channels 0/1 already take (PD1_COMP/PD2_COMP) and
    # produce a SECOND buffered copy each, for opto-ni.kicad_sch's own U61 LEDs, so that
    # nothing hangs an LED (and, through it, +5V) on a net that wires straight into the
    # sync module's own 3.3V-only GPIO. 6 of 8 channels used after this.
    for local, in_net, out_net in COMPARATOR_OPTO_LEGS:
        assert local not in channels, f"comparator-opto leg {local} collides with an outbound channel"
        channels[local] = (in_net, out_net)
    # STILL_PENDING_OUTBOUND -- the subset of OUTBOUND_CHANNELS' own input nets that
    # genuinely have no real driver yet. Empty as of Task 11 (see "TASK 11 UPDATE"
    # above) -- kept as a named, empty set rather than removing the loop entirely, so a
    # later edit that reintroduces an undriven outbound net has an obvious place to add
    # it back, matching this project's own established idiom for this exact situation
    # (gen_breakout_power.py's own ISO_P15_FILT/ISO_N15_FILT, this file's own PD1_COMP/
    # PD2_COMP/ACC_TRIG before Task 10d).
    STILL_PENDING_OUTBOUND = set()
    for flag_i, (in_net, _out_net) in enumerate(OUTBOUND_CHANNELS):
        if in_net not in STILL_PENDING_OUTBOUND:
            continue  # DELETED at Task 10d (PD1_COMP/PD2_COMP/ACC_TRIG) or Task 11
            # (RHS_STIM_OUT) -- see the docstring above.
        sch.power_flag(in_net, GRID(X_OUTBUF - 40.64), GRID(Y_OUTBUF + flag_i * 5.08))
    place_octal_buffer(
        sch, "74xx", "74AHCT541", "SN74AHCT541PW", X_OUTBUF, Y_OUTBUF, "+5V",
        channels, refs, "outbound_hct541", FOOTPRINT_TSSOP20,
    )
    for line_idx, line in enumerate([
        "All 4 outbound channels (PD1_COMP, PD2_COMP, ACC_TRIG, RHS_STIM_OUT) now have",
        "a real driver elsewhere in this project (Task 10d's LM339 for the first three,",
        "Task 11's ACSL-6420 for RHS_STIM_OUT) -- no PWR_FLAGs remain on this sheet for",
        "any of them. See _place_outbound()'s own docstring ('TASK 11 UPDATE') for the",
        "deletion history.",
        "",
        "CHANNELS 4/5 (PD1_COMP_BUF, PD2_COMP_BUF) ARE NOT OUTBOUND -- they do not reach",
        "Connector 1 at all. They exist so opto-ni's own U61 LEDs are driven from a",
        "buffered leg instead of hanging directly on PD1_COMP/PD2_COMP, which wire",
        "STRAIGHT into the sync module's GPIO20/GPIO21 (3.3V, not 5V tolerant). An LED",
        "there means +5V through 430R and the LED reaches that pin: idling ~3.6-3.8V",
        "with the LED off (above the 3.3V rail, held only by the module's ESD clamp),",
        "and injecting ~7mA into an unpowered pad whenever this board is on and the sync",
        "box is not. These were the only 2 of 24 NI optocoupler LEDs not driven from a",
        "buffered leg. Same input net as channels 0/1 -- a second buffered copy, not a",
        "re-derived signal.",
    ]):
        sch.text(line, GRID(X_OUTBUF - 40.64), GRID(Y_OUTBUF + 30 + line_idx * 5.08))


def _place_parallel_legs(sch, refs):
    """Finding F1(b): the SECOND buffer output of every optocoupler LED pair, on four new
    SN74AHCT541PW packages. See PARALLEL_LEG_REFS for the full account of why this exists
    and why its refdes are minted out of band.

    Every channel map below is DERIVED by mirroring the package it doubles, from the same
    tables that built the original -- never re-listed. That is what makes the "both
    outputs of a pair share one input net" property hold by construction: there is only
    one list of pairs, used twice.

    U73's own remaining 6 channels are genuine spares, tied off exactly as
    place_octal_buffer() ties off any unused channel (input -> DGND, output ->
    no-connect). They are the headroom finding F4 needs when the four camera triggers are
    given one buffer channel each.
    """
    # Mirror of the three-package _BUF bank -- rebuilt here by the identical arithmetic
    # _place_inbound() uses, so the two legs cannot drift apart.
    buf_channels = [{}, {}, {}]
    for ch_idx, _raw, clamp_net, _pi, buf_net in INBOUND_CHANNELS:
        bank, local = divmod(ch_idx, 8)
        buf_channels[bank][buf_channel(bank, local)] = (clamp_net, buf_net)   # ruling 117
    for local, in_net, out_net, _dest in SECOND_LEG_CHANNELS:
        buf_channels[2][local] = (in_net, out_net)
    w_local, w_in, w_out = REWARD_WITNESS_LEG2                       # not a mirror: its own output net
    assert w_local not in buf_channels[2], f"U72 channel {w_local} is taken"
    buf_channels[2][w_local] = (w_in, w_out)

    # Mirror of the outbound package's LED-driving channels ONLY. Its other four outputs
    # (PD1_COMP_TPC, PD2_COMP_TPC, ACC_TRIG_TPC, RHS_STIM_OUT_TPC) go to Connector 1's
    # own DAQ input pins and drive no LED at all, so they need no second leg -- and
    # paralleling them would be actively wrong, doubling the parts on a net for no load.
    # RHS_STIM_OUT_BUF's two legs both live on U11 (see _place_outbound), so it does not
    # appear here either.
    outbound_led_mirror = {i: (in_net, out_net) for i, (_l, in_net, out_net)
                           in enumerate(COMPARATOR_OPTO_LEGS)}

    banks = buf_channels + [outbound_led_mirror]
    assert len(banks) == len(PARALLEL_LEG_REFS) == len(Y_PARALLEL) == 4
    for (u_ref, c_ref), channels, y in zip(PARALLEL_LEG_REFS, banks, Y_PARALLEL):
        place_octal_buffer(
            sch, "74xx", "74AHCT541", "SN74AHCT541PW", X_PARALLEL, y, "+5V",
            channels, refs, "hct541_parallel", FOOTPRINT_TSSOP20, ref=u_ref, cap_ref=c_ref,
        )

    for line_idx, line in enumerate([
        "TWO BUFFER OUTPUTS PER OPTOCOUPLER LED (finding F1b, 2026-08-16).",
        "",
        "These four packages carry the SECOND output of every LED pair. They exist",
        "because the LED series resistor had to fall from 430R to 249R -- at 430R the",
        "LEDs were never guaranteed to switch (~5mA worst case against a 7.0mA I_FH",
        "minimum, because the +5V rail reaches them through F4 and D3 and the original",
        "sizing used a nominal 5.00V and a TYPICAL V_F) -- and 249R draws ~12.7mA,",
        "which one AHCT541 output cannot sink. Neither value is shippable alone.",
        "",
        "It also fixes a PACKAGE limit no per-pin check can see. AHCT541's GND-pin",
        "absolute maximum is 75mA; U8 and U9 drive eight LEDs each; the drive is",
        "active-low and the event bus idles at 0x0000, so sixteen LEDs are lit",
        "CONTINUOUSLY. At 249R unparalleled that is ~101mA through one ground pin.",
        "Paralleled it is ~51mA, and each output pin sees ~6.3mA of a 7.5mA budget.",
        "",
        "  U70  doubles U8   -- EVT_D0_BUF .. EVT_D7_BUF",
        "  U71  doubles U9   -- EVT_D8_BUF .. EVT_D15_BUF",
        "  U72  doubles U10  -- strobe/RWD_CMD/STIM_TRIG _BUF + the 2 second legs",
        "  U73  doubles U11's two LED channels -- PD1_COMP_BUF, PD2_COMP_BUF",
        "       (6 spare channels, the headroom finding F4's camera triggers need)",
        "",
        "Each pair shares ONE input net, and that is a safety requirement rather than",
        "tidiness: two tri-state outputs on one net are safe only while both are",
        "guaranteed to drive the same direction. If their inputs ever differed, one",
        "would source while the other sinks, limited by nothing but the two output",
        "stages. The channel maps here are MIRRORED from the tables that built the",
        "first leg rather than retyped, so the two cannot drift apart.",
        "",
        "REFDES U70-U73/C151-C154 are minted OUT OF BAND (explicit strings, never",
        "next_ref()), above the whole board's current maximum -- the same mechanism",
        "U69/R191/C149-C150 already use here. An ordinary next_ref() would renumber",
        "every part placed after it AND every downstream sibling sheet.",
    ]):
        sch.text(line, X_PARALLEL, GRID(380) + line_idx * NOTE_DY)


def _place_reward_or(sch, refs):
    """Step 4: RWD_CMD (already produced in stage 2) and the debounced-then-one-shot
    manual reward button combine in a 74HCT32 OR gate to produce RWD_DLVR.

    PANEL-INSTRUMENTATION TASK (2026-08-15), CHANGES A+B -- this function's own
    reward-position connectors and reward-button signal path both change here; see the
    module docstring's own "PANEL-INSTRUMENTATION TASK" section for the full account.
    Summary:

    TASK 5g (ruling 192, 2026-12-23) puts the dose sequencer between the two: RWD_BTN_DEB clocks the run
    flip-flop, and RWD_BTN_PULSE is U69's pulse behind the second limit (SEQ_ICS, REWARD_ONESHOT_UNITS).
    TASK 5h (ruling 193, 2026-12-23) makes the button a changeover switch into a latch, and the remote uses both ports of J5.
    What follows about RWD_BTN's pull-up and debounce is the first design's record.

    CHANGE B (real connectors, replacing three Conn_01x02 placeholders):
      - RWD_BTN (J4; three wire holes since Task 5h): Switch:SW_Push, a real 2-terminal panel/chassis-mount momentary
        pushbutton footprint (SW_PUSH-12mm) -- RECESSED per spec Sec.3.1 ("Panel button is
        recessed so a sleeve or cable cannot dispense fluid"), a bezel/mounting detail this
        schematic-capture step records as a requirement (on-sheet, below) rather than a
        fact the SYMBOL/FOOTPRINT choice can encode; the exact recessed-bezel manufacturer
        part remains a layout-stage/procurement decision, same status as every BNC's own
        MPN on this board.
      - Remote reward jack (J5): now a real BNC (Connector:Conn_Coaxial /
        BNC_PanelMountable_Vertical -- the SAME footprint pi-interface.kicad_sch's own 5
        camera-trigger BNCs use), wired in PARALLEL with J4 onto the identical RWD_BTN
        node -- unchanged electrically from the prior placeholder's own wiring, only the
        connector class changes. BNC IS THE POINT, not an arbitrary swap: unlike the 3.5mm
        TRS this position used to represent (spec Sec.9.6: "the reward remote became a
        BNC, which was its last use" -- see module docstring), a BNC's own center pin does
        not transiently short to the shield during mating the way a TRS tip/ring/sleeve
        does while sliding past the jack's own switching contacts -- so plugging in the
        handheld remote cannot itself fire a reward, and the coupling is a lock (a real
        TRS jack has none), not friction. THIS REMOVES THE 3.5MM TRS FROM THE DESIGN
        ENTIRELY -- confirmed by grep across every hardware/gen/*.py and every
        hardware/breakout/sheets/*.kicad_sch, past and present: no generator ever placed a
        TRS footprint or symbol (the position was always a generic Conn_01x02 placeholder
        that PROCUREMENT DOCUMENTATION described as "eventually a 3.5mm TRS" -- see
        hardware/procurement-check.md and hardware/breakout/design-review.md, both updated
        alongside this change), so there is no schematic-side component to delete, only
        the placeholder's own real-world referent to correct.
      - Reward driver out (J6): now a real BNC, same footprint/symbol as J5, wiring
        unchanged (RWD_DLVR / DGND).

    RWD_BTN wiring (until Task 5h; unchanged in substance from before this task): J4 and J5 both land on
    the same RWD_BTN node (spec Sec.9.1's own "panel momentary button + remote jack, 1+1"
    -- either shorts the node to DGND when actuated), 10k pull-up to +5V, 1uF debounce cap
    to DGND (was 100nF -- see CHANGE A above).

    POLARITY -- FIX ROUND 1 (task-8-report.md, finding 1, CRITICAL), as it stood until Task 5h
    (RWD_BTN_DEB still idles LOW and rises at a press, now from the latch U128A): the debounce stage places a SINGLE Schmitt inversion
    (place_debounce_inverter()). Traced: RWD_BTN idles HIGH (10k pull-up to +5V) and reads
    LOW while pressed; ONE inversion makes RWD_BTN_DEB idle-LOW and read HIGH while pressed
    -- active-HIGH, which is what the new one-shot's own B trigger input wants (see
    place_reward_oneshot()'s own docstring). RWD_BTN_PULSE (the one-shot's own Q output)
    inherits that SAME active-HIGH polarity unchanged (Q is HIGH during the pulse, LOW at
    rest) -- so the OR gate's own polarity requirement (both inputs active-HIGH, unchanged
    from before this task) is still satisfied, just through one more stage. RWD_CMD is
    still ASSUMED ACTIVE-HIGH (idle-LOW, pulses HIGH on delivery) -- this design's other
    event lines' own convention, and SN74LVC541APW does not invert; still unverified
    against MonkeyLogic independently, still enforced by check_taskpc_digital_netlist.py's
    own same-polarity structural check, now extended to also confirm the one-shot's own
    Q output (not RWD_BTN_DEB) is what actually reaches the OR gate.

    RWD_DLVR also drove the reward-driver BNC (J6; since Task 5, ruling 160, U10 channel 3
    onto RWD_DLVR_FIB and the booth-fiber reward transmitter instead) and is available by name (no further
    buffering needed: the OR gate already runs on +5V, the same native logic level Task
    11's NI/Intan optocouplers consume elsewhere on this design, e.g. via the *_BUF bank
    above) for Task 11's opto-ni/opto-intan sheets to pick up directly.
    """
    btn_ref = sch.next_ref("J")
    place_nets(sch, "wl-sync", "Button_Changeover_Panel", btn_ref, "Manual reward button (panel, changeover)",
               X_RWD_BTN, Y_RWD_BTN, {"1": "RWD_BTN", "2": "DGND", "3": "RWD_BTN_COM"}, footprint=FOOTPRINT_PANEL_BUTTON)

    # FINDING F6: BNCs become dual right-angle bodies (see bnc_dual.py). THIS SHEET IS THE
    # ONE PLACE THE TWO PORTS OF A BODY MUST NOT BE PAIRED WITH EACH OTHER.
    #
    # Spec Sec.9.6 splits the reward group across BOTH faces on purpose: "The hardware
    # connection follows the animal -- the driver output goes to the back, toward the booth.
    # The human controls face the person operating the rig", so the remote jack sits on the
    # FRONT beside the recording equipment and the driver output on the BACK. A dual body is
    # one piece of plastic through one panel; two ports of it cannot be on two faces.
    #
    # So each reward BNC gets its OWN body, and each body's second port was left as a
    # deliberate, wired spare (J5's carries the remote's common since Task 5h). Cost: one extra connector against the 16 a pure per-sheet
    # pairing would need. It buys keeping a spec decision that was made for real ergonomic
    # reasons, and a labelled spare BNC on each face is useful rather than waste -- worth
    # colour-coding along with the reward group itself (spec Sec.9.6's own note).
    #
    # Refdes are undisturbed either way: this sheet consumed J5 and J6 for its two BNCs
    # before F6 and consumes exactly the same two now, one per body. The spare ports take no
    # reference at all (bnc_dual.take_spare()).
    bnc = DualBncAllocator.for_sheet(sch)
    jack_ref, jack_centre, jack_shell = bnc.place_port(
        sch,
        "Remote reward button, its NO lead",
        X_RWD_JACK, Y_RWD_JACK, footprint=FOOTPRINT_BNC,
    )
    x, y = pin_pos(X_RWD_JACK, Y_RWD_JACK, jack_centre)
    sch.label("RWD_BTN", x, y)
    x, y = pin_pos(X_RWD_JACK, Y_RWD_JACK, jack_shell)
    sch.label("DGND", x, y)

    # J5's second port carries the remote's common (Task 5h, ruling 193); the remote's NC closes it to the shell at
    # rest. With no remote it needs a shorting cap: without one the panel button works once and is then dead. It was the witness input in
    # rev B task 6b and a spare from Task 5 to 5g. spare=True: it consumes no refdes, so no later J moves.
    y_com_jack = GRID(315 + 10)
    _r, com_centre, com_shell = bnc.place_port(
        sch, "its common, shorting cap when no remote",
        X_RWD_JACK, y_com_jack, footprint=FOOTPRINT_BNC, spare=True,
    )
    sch.label("RWD_REM_COM", *pin_pos(X_RWD_JACK, y_com_jack, com_centre))
    sch.label("DGND", *pin_pos(X_RWD_JACK, y_com_jack, com_shell))

    pulldown_ref = two_pin(
        sch, "Device", "R", "R", "30.9k", X_RWD_PULLUP, Y_RWD_PULLUP, "RWD_BTN", "DGND",
        footprint=FOOTPRINT_R,
    )
    debounce_c_ref = two_pin(
        sch, "Device", "C", "C", "1uF", X_RWD_CAP, Y_RWD_CAP, "RWD_BTN", "DGND",
        footprint=FOOTPRINT_C_SMALL,
    )

    # Call order matches the X_U8/X_U9 constant naming deliberately: next_ref("U")
    # hands out references in CALL order (U1-U3 the LVC541 bank, U4-U6 the HCT541 _BUF
    # bank, U7 the outbound HCT541 -- see _place_inbound()/_place_outbound()), so the OR
    # gate has to be placed BEFORE the debounce inverters for it to actually become "U8"
    # (matching X_U8/Y_U8's own name) rather than "U9" -- confirmed against a real
    # kicad-cli sch export netlist run, not assumed; the reversed order was tried first
    # and produced exactly this mismatch (debounce inverters silently became U8, the OR
    # gate U9), harmless electrically (a component's real identity is its Value/pins,
    # never its bare reference number) but confusing for anyone reading this file
    # against the real output, so fixed here rather than left as a footgun. UNCHANGED by
    # this task -- the one-shot is minted entirely out of band (see its own docstring),
    # never through next_ref(), specifically so it cannot disturb this ordering or any
    # already-committed reference anywhere on the board.
    place_reward_or_gate(sch, X_U8, Y_U8, GATE_DY, refs)
    place_debounce_inverter(sch, X_U9, Y_U9, GATE_DY, refs)
    place_reward_oneshot(sch, X_ONESHOT, Y_ONESHOT, ONESHOT_ROW_DY, X_ONESHOT_R, X_ONESHOT_C,
                         ic_ref="U69", r_ref="R191", c_ref="C149", cdec_ref="C150", refs=refs)

    # REV B THREE-SIDED, TASK 5 (2026-12-16; ruling 160): J6, the reward-driver-out dual BNC
    # (A: RWD_DLVR_BNC through R203 100R; B: the behaviour camera's frame time), is gone. The
    # reward leaves on fiber (U10 channel 3 -> RWD_DLVR_FIB -> the booth-fiber sheet's
    # HFBR-1414TZ), and the frame time arrives on fiber. J6's number is burned, not reused,
    # so every later J on this sheet keeps its number; R203 was out of band.
    sch.burn_refs({"J": 1})
    bnc_ref = None

    refs["reward_btn_hdr"] = btn_ref
    refs["reward_jack_hdr"] = jack_ref
    refs["reward_bnc_hdr"] = bnc_ref
    refs["reward_pulldown_r"] = pulldown_ref
    refs["reward_debounce_c"] = debounce_c_ref

    for line_idx, line in enumerate([
        "THE BUTTON (Task 5h, ruling 193): a changeover switch at J4 (CIT CH1NASS), and the same at J5 for a remote. Each",
        "common is pulled UP (R380, R381) and rests on ground through its own NC; RWD_BTN, the NO wire, is pulled DOWN",
        "(R24). Pressed, the common rises and takes RWD_BTN with it. The latch U128A sets RWD_BTN_DEB when both wires are high,",
        "clears it when both are low, and else holds: while it is not held, no short to ground, break or bounce in the leads looks like a press.",
        "WHILE IT IS HELD, a live wire that touches ground and lets go is a release and a press: the dial's doses again. Accepted by the user.",
        "J4's HOLES: NO, ground, common, in that order. A reversed plug then gives a button that dies, not one that rests as pressed.",
        "Go by the names, not the numbers: CIT terminal 2 (NO) to hole 1, 3 (NC) to hole 2, 1 (COM) to hole 3.",
        "Number to number is the order that looks dead and is unsafe.",
        "J5: the remote's NO on J5A's centre, its common on J5B's centre, its NC on J5B's shell. An ordinary two-wire button does not work.",
        "WITH NO REMOTE, J5B NEEDS A SHORTING CAP. Without one the panel button works once and is then dead.",
        "CHECK EACH BUTTON AND REMOTE when it is fitted or replaced: hold it down, twice. The doses must start while it is held, both times.",
        "RWD_BTN_DEB idles LOW and rises at a press. It clocks the run flip-flop (U120B) and loads the second dose limit (U69B).",
        "The sequencer's pulses, RWD_BTN_PULSE, active-HIGH, are what reaches the OR gate.",
        "RWD_CMD polarity is ASSUMED ACTIVE-HIGH",
        "(idle-LOW, pulses HIGH on delivery -- this design's other event lines' own",
        "convention, and SN74LVC541APW does not invert): stated explicitly because this",
        "sheet cannot verify the task PC/MonkeyLogic side independently. VERIFY RWD_CMD's",
        "actual polarity against MonkeyLogic before commissioning (MonkeyLogic's own",
        "RewardPolarity setting must be HIGH to match this board -- hardware/README.md):",
        "an OR gate cannot correctly combine one active-HIGH and one active-LOW input.",
    ]):
        sch.text(line, X_NOTE3, Y_NOTE3 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "THE REWARD ONE-SHOT, U69 (Nexperia 74HCT123D; Task 5g, ruling 192). It gives the",
        "Juicer a rising edge per dose, not a dose's length: the Juicer sets that.",
        "",
        f"Section A: {rpm.PASSIVES['R191'][0]} x 22 nF C0G, 0.45 x R x C: {rpm.limits('pulse')} at the corners.",
        "RD-bar = SEQ_RUN, whose rise fires the first pulse; B = SEQ_LIT_DLY, a",
        "return of the armed light, fires the rest; A = SEQ_HOLD waits for the second lit timer and stops the last.",
        "Nothing fires outside a sequence (R238 and C163, RD-bar's own RC, are retired).",
        "",
        "Section B: 10k x 1 nF C0G, a few microseconds, at a press that finds no sequence open: loads the second limit, U125.",
        "",
        "Pins 6 and 14 (CEXT) on DGND: Nexperia Fig 13 note. Rext from +5V to REXT/CEXT, Cext",
        "from there to DGND. The sequencer itself is the block right of the parallel buffers.",
    ]):
        sch.text(line, X_NOTE6, Y_NOTE6 + line_idx * NOTE_DY)


def _place_line_out_and_pfi(sch, refs):
    """The task-PC line-out taps and PD1_COMP's PFI copy -- hardware/breakout/line-out-and-
    pfi-copy.md, approved and drawn 2026-10-18 for wl-xcon (XC-327), spec Sec.12 item 11.

    LINE-OUT TAPS (rev B three-sided, Task 2; AMD2 goal 3): AO 0 / AO 1 -> 1k each (100 ohm until fix round 1) ->
    the AO_L_BNC / AO_R_BNC nets. They used to end at J57's two BNC jacks. J57 is gone: the
    nets now end at the analog front end's MISC3 (AO 0, left, after R221) and MISC2 (AO 1,
    right, after R222) receivers, which measure them against AO_GND_TPC through R274/R275 (1k, so both legs see 1k). The net names keep
    their `_BNC` suffix: renaming a net is a placement and routing matter (net classes,
    rules), not a schematic one. AO_GND_TPC stays its own net, now J2's pins 54/55 and the two
    receivers' shield legs; NI connects AO GND to D GND on the card, and nothing here joins it
    to a board plane. No clamp diodes, which would join the card's AO domain to this board's
    AGND through the rails.

    PFI COPY: PD1_COMP_PFI_BUF (pi-interface's level shifter, channel 1) -> 100 ohm ->
    PD1_COMP_PFI, Connector 0 pin 38 = PFI 7. PFI 7 because PFI 12-15 are the default
    counter OUTPUTS, which a counter task would drive against this resistor. The
    resistor sits on this sheet, beside the connector, for the same reason the
    frame-time inputs' protection does (frame-time-inputs.md Sec.9).

    REFDES OUT OF BAND (R221-R223), above the board-wide maximum R220, and this is called
    last in build() -- exactly as _place_parallel_legs() is, so no counter on this sheet or
    any sibling moves.
    """
    for (raw, bnc_net, r_ref, _), y in zip(LINE_OUT_CHANNELS, Y_LINEOUT):
        two_pin(sch, "Device", "R", "R", LINE_OUT_SERIES_VALUE, X_LINEOUT_R, y, raw, bnc_net,
                footprint=FOOTPRINT_R, ref=r_ref)
    two_pin(sch, "Device", "R", "R", "100", X_LINEOUT_R, Y_PFI_R, "PD1_COMP_PFI_BUF",
            "PD1_COMP_PFI", footprint=FOOTPRINT_R, ref=PFI_SERIES_REF)
    refs["line_out_r"] = [c[2] for c in LINE_OUT_CHANNELS]
    refs["pfi_r"] = PFI_SERIES_REF
    for line_idx, line in enumerate([
        "Task-PC line-out taps and PD1_COMP's PFI copy -- see",
        "hardware/breakout/line-out-and-pfi-copy.md. Rev B three-sided: J57 is gone. R221/R222",
        "feed AO_L_BNC / AO_R_BNC, which the analog front end's MISC3 / MISC2 receivers take",
        "against AO_GND_TPC (J2 pins 54/55). NI ties AO GND to D GND on the card, so no board",
        "plane may carry the return. PD1_COMP_PFI_BUF comes from pi-interface's SN74LVC541A",
        "channel 1 (3.3 V out against the card's 2.2 V V_IH); PFI 7, not PFI 12-15, the",
        "default counter outputs. Place R221-R223 beside Connector 0. Refdes out of band.",
    ]):
        sch.text(line, X_NOTE7, Y_NOTE7 + line_idx * NOTE_DY)


def build() -> tuple[Sch, dict]:
    """Returns (sch, refs) -- `refs` maps a role name to the reference designator(s)
    that play it, same convention every generator in this project follows.

    `ref_start` (kicad_sch.py's Sch, added at this task): this is this project's SECOND
    real child sheet, after power.kicad_sch -- the first time two sheets' own
    independently-started reference counters can actually collide (both start "J"/"R"/
    "C"/"D"/"U" at 1). Originally seeded here by reading power.kicad_sch's own
    already-committed text (find_max_refs()) at Task 8's own generation time.

    PINNED, NOT RE-READ LIVE, as of the panel-instrumentation task (2026-08-15) -- see
    constraint 3 (never renumber an existing refdes). power.kicad_sch's own committed
    text has SINCE DIVERGED from what it was at Task 8: the fan-header addition (spec
    Sec.9.5, landing well after this file's own original commit) minted J52-55/C147-148
    out of band on power.kicad_sch, which moves ITS OWN find_max_refs() result for J from
    1 to 55 and for C from 21 to 148 (R/D/U are genuinely unaffected -- the fan headers
    only ever touch J/C/NT/#PWR/F, confirmed empirically: regenerating power.kicad_sch
    fresh reproduces R4/D3/U4 unchanged). Reading POWER_SCH.read_text() live at THIS
    point would recompute ref_start={'J':55,'C':148,...} and renumber every one of this
    sheet's OWN existing J- and C-prefixed components (5 connectors, 10 capacitors) the
    next time this file is regenerated for ANY reason, including a change that touches
    neither prefix -- confirmed empirically before this fix (an unmodified copy of this
    generator, run against the current power.kicad_sch, reproduces R24/D22/U13 exactly
    but J60/C158 instead of the historically-correct J6/C31). {'J':1,'C':21,'R':4,'D':3,
    'U':4} below is power.kicad_sch's own PRE-fan-header per-prefix maximum (J=1 is just
    J1, the M12 inlet; C=21 is Task 7's own original capacitor count, before the fan
    header's own out-of-band C147/C148) -- verified to reproduce this file's own
    committed reference counters {'J':6,'R':24,'D':22,'U':13,'C':31} exactly. Pinned here
    for the identical reason R190/F1/J52-55/C147-148/#PWR9-10 are all minted out of band
    elsewhere on this board: this is the same hazard, just arriving through a stale
    ref_start rather than through next_ref() directly, and pinning it is this task's own
    "pin generator seeds" instruction, applied at the point the hazard actually lives.
    """
    breakout_text = BREAKOUT_ROOT_SCH.read_text()
    breakout_root_uuid = find_root_uuid(breakout_text)
    instance_path = find_sheet_instance_path(breakout_text, breakout_root_uuid, TASKPC_DIGITAL_SHEETFILE)
    ref_start = {"J": 1, "C": 21, "R": 4, "D": 3, "U": 4}

    sch = Sch(project="breakout", instance_path_prefix=instance_path, ref_start=ref_start)
    refs: dict = {}

    _place_connector0(sch, refs)
    _place_connector1(sch, refs)
    _place_inbound(sch, refs)
    _place_outbound(sch, refs)
    _place_reward_or(sch, refs)
    # LAST, and after every next_ref()-using call above, deliberately: this places only
    # out-of-band refdes (U70-U73/C151-C154), so its position cannot shift any counter --
    # but keeping it last means that stays true even if it ever gains a next_ref() call.
    _place_parallel_legs(sch, refs)
    # Out-of-band refdes only (J57, R221-R223), so last for the same reason.
    _place_line_out_and_pfi(sch, refs)
    _place_reward_sequencer(sch, refs)      # Task 5g: explicit refs only

    return sch, refs


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "taskpc-digital.kicad_sch"
    sch_path.write_text(sch.render(paper="A2"))
    write_project_stub(OUT.parent / "breakout.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
