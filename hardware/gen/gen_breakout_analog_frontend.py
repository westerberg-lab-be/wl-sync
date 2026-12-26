"""Generator for hardware/breakout/sheets/analog-frontend.kicad_sch -- Task 10a of
docs/superpowers/plans/2026-08-13-breakout-pcb.md (.superpowers/sdd/2026-08-13-breakout-pcb/
task-10-brief.md, Step 1 only -- Task 10 was split into 10a-10d, one sheet each, per
progress.md's own ruling: "Order is forced by data flow: 10a analog-frontend produces the
A_* nets that 10b (NI fan-out), 10c (mux + Intan difference amps) and 10d (comparators) all
consume."). This sheet builds ONLY the 16 front ends -- no NI/task-PC/Intan fan-out, no mux,
no comparators; those are 10b/10c/10d's own child sheets, consuming the 16 `A_*` nets this
file produces by label name, the same cross-sheet-by-global-label convention every sheet in
this project already uses.

THE CORE DESIGN DECISION, stated once here rather than scattered per channel: every one of
the 16 sources is received DIFFERENTIALLY, not with a plain buffer to AGND. Spec Sec.5.6
("The Faraday cage, and why rig-facing inputs are received differentially"): the rig sits in
a Faraday cage sound booth; sensors inside are battery powered so no mains conductor crosses
the cage wall, and whether the bulkhead bonds each cable shield to the cage shell is left
UNDECIDED. If it does, circulating current flows in the shield -- which is also the signal
return -- and a plain AGND-referenced buffer would add that voltage straight to the signal.
A shield cannot simply be lifted instead (it IS the return path), so the fix has to be at the
receiver: sense centre against shield AT THE CONNECTOR, and let a difference amplifier turn
the disturbance into common mode instead of adding it to the signal. This is what lets the
bulkhead decision be made, or reversed, later, without touching this board. The six ACCESIO
eye channels get the identical treatment, sensed against the ACCESIO connector's OWN AGND
pins rather than board AGND -- it sits on a separately-earthed eye-tracker PC, the same class
of ground offset as a bulkhead-bonded BNC shield.

Every one of the 16 front ends shares one COMMON stage before it diverges by source type:
    connector -> 1k series -> BAT54S clamp (COM) to +12V/-12V -> [source-specific back half]
implemented once as `bnc_front_end()` (BNC sources) and inlined identically for the six
ACCESIO channels (`accesio_channel()`, no BNC connector -- the DB37 pin plays that role, and
"shield" becomes the connector's own bonded AGND pins instead of a per-channel 10R node).

Four back-half topologies, by source type (spec Sec.3.2's own "16 sources" table; the exact
channel-to-topology mapping restated in CHANNEL_KIND below):

  1. PLAIN DIFFERENCE RECEIVE (13 of 16: the 6 ACCESIO eye channels, ambient light,
     accelerometer, joystick X/Y, and the 3 misc inputs) -- one INA105KU per channel, TI's
     monolithic precision unity-gain difference amplifier (matched, laser-trimmed internal
     resistor network -- exactly the "4-resistor difference amplifier" the brief allows as an
     integrated part, no external 0.1% resistors needed). The brief's own prose names
     "INA134-class" as the target part family; INA134 itself is an audio-specific part with
     no stock KiCad symbol, and this codebase's own convention (hardware/README.md's
     '541-family Value-substitution precedent) is to use the real, available part that fills
     the same topological role rather than block on the exact named part number -- INA105 IS
     that role (TI's own general-purpose "precision unity-gain difference amplifier", not a
     lesser substitute: current production, SOIC-8, hand-solderable, and its own datasheet
     names ground-loop elimination and differential-to-single-ended recovery as headline
     applications -- literally this stage's job). REF (pin 1) ties to AGND -- this is what
     lands the amplifier's OUTPUT in the AGND domain regardless of what the shield/ACCESIO_AGND
     reference is doing; "+"/"-" (pins 3/2) take signal/shield; SENSE (pin 5) shorts to OUTPUT
     (pin 6) for unity gain, the standard INA105 application-circuit configuration.

  2. PHOTODIODE TRANSIMPEDANCE (2 of 16: A_PD1, A_PD2) -- spec Sec.6.3.1: photodiodes are
     PASSIVE, so the input stage is a TIA, not a difference amplifier. The photodiode itself
     lives at the remote sensor end (not on this board -- like the microphone/accelerometer/
     joystick, only the local half of the circuit is captured here); its cathode rides the
     coax centre conductor into this board's summing junction, its anode rides the shield.
     TIA "-" (the summing junction) takes the clamp node (same role "+"/plain-diff-amp's
     signal input plays elsewhere); TIA "+" is referenced to the LOCAL SHIELD node, not AGND
     -- this is what gives the same shield-disturbance immunity the plain difference-amp
     channels get: negative feedback forces the summing junction (and hence the photodiode's
     cathode) to track the non-inverting input, so BOTH the photodiode's terminals sit at
     whatever the shield's local potential is, at every instant -- true photovoltaic
     (zero-bias) operation is preserved regardless of what the shield is doing relative to
     AGND, rather than a shield excursion appearing as an actual bias voltage across the
     diode (which a naive REF-to-AGND TIA would allow, and which risks forward-biasing a
     "zero bias" photodiode into real conduction under a large enough disturbance -- a
     harder failure than a linear common-mode offset). One OPA2197xD (dual, TI OPA197
     family: e-trim precision, ~10MHz GBW, CMOS input -- pA-range bias current, matching
     what a TIA needs to avoid its own added dark-current-like error) covers both PD1 and
     PD2's TIA stage in one SOIC-8 package. Rf=1M/Cf=3.3pF feedback per spec Sec.6.3.1's own
     worked example ("1 MOhm feedback resistor and a 10 MHz op-amp"), sized here for 6m of
     coax (~600pF, this task's own design point; spec's own worked example used 3-5m/
     300-500pF and landed ~57kHz) via the standard TIA compensation formula
     Cf = sqrt(Cin / (2*pi*Rf*GBW)): sqrt(600pF / (2*pi*1M*10MHz)) = 3.09pF, rounded to the
     standard 3.3pF -- closed-loop bandwidth sqrt(GBW/(2*pi*Rf*Cin)) = sqrt(10MHz/(2*pi*1M*
     600pF)) = ~51.5kHz, comfortably above the ~10kHz these channels need. Followed by a
     single-pole passive RC anti-alias low-pass (1.6k/6.8nF, fc = 1/(2*pi*R*C) = ~14.6kHz) --
     "a low-pass that doubles as anti-aliasing", spec's own phrase; no second active stage is
     needed or budgeted (the dual op-amp's own two channels are both already spoken for by
     the two TIAs).

  3. MICROPHONE: DIFFERENCE RECEIVE + 4TH-ORDER LOW-PASS (1 of 16: A_MIC) -- spec Sec.6.4:
     NI X-series has no anti-alias filter, and the mic is the only broadband source (every
     other channel is inherently band-limited by its own source). The cutoff is set by
     Intan, not NI: Intan samples at 30kHz (Nyquist 15kHz) which is TIGHTER than NI's 20kHz
     at a 40kHz scan, and a 2nd-order section is only ~4dB down at 15kHz -- hence 4th order,
     "two Sallen-Key sections on the buffer already present" (spec's own words). Read
     literally: this channel's own difference-receive stage needs an active device anyway,
     and reusing OTHER SECTIONS OF THAT SAME PACKAGE for the filter (rather than adding a
     second, filter-only part) is what "the buffer already present" and "no new part types"
     both point at. INA105 cannot fill this role (its internal resistor network is fixed --
     there is no way to configure a Sallen-Key filter around one), so A_MIC alone breaks from
     topology 1: one OPA4197xD (quad, same OPA197 family as the TIA, TSSOP/SOIC-14) provides
     (a) a DISCRETE 4-resistor difference amplifier (unit 1; 10.0k 0.1% x4, unity gain -- the
     brief's OTHER allowed topology, used here specifically because it shares a package with
     general-purpose op-amp channels the filter also needs) for the receive stage, referenced
     to AGND the same way as every other channel (R4 returns to AGND, not to a separate REF
     pin -- a plain op-amp diff-amp has no REF pin; the same electrical effect), (b) two
     cascaded unity-gain Sallen-Key low-pass sections (units 2, 3) tuned to a 4th-order
     Butterworth response (12 kHz in rev A and the first rev B; 20 kHz since rev B three-sided Task 2, see mic_channel()) (Q1=0.5412, Q2=1.3066 -- the standard textbook Butterworth
     cascade Q table for a 4-pole filter, "equal-R" Sallen-Key design method: R1=R2=R,
     C1=4*Q^2*C2 -- see _mic_channel()'s own inline derivation for the exact component
     values), and (c) a safely tied-off spare 4th channel (unit 4: "+" to AGND, "-" shorted to
     its own output -- a unity-gain follower with a defined input, the standard way to leave
     an unused op-amp section from going undefined/oscillating).

  4. MISC 1-3: DIFFERENCE RECEIVE + SWITCHABLE /1//2, BOTH LEGS, MECHANICALLY GANGED (3 of
     16: A_MISC1-3) -- spec Sec.6.1: board-wide analog convention is +-5V, and "the three
     misc inputs carry switchable /1//2 attenuation so they accept +-10V". Otherwise
     identical to topology 1 (INA105), with a shunt-selectable divider inserted on BOTH
     legs -- signal (between the clamp node and the amplifier's own "+" input) AND shield
     (between the shield node and the amplifier's own "-" input): two ALWAYS-PRESENT 0.1%
     resistors per leg (10.0k over 19.6k from rev B; see the CORRECTION below, which
     replaces rev A's claim that this load is negligible) form a fixed /2 tap; each leg's own COMMON node (the one that actually reaches the amplifier) is
     bridged by a physical shunt to EITHER the raw node directly (/1) OR the /2 tap (/2) at
     assembly/config time -- which position is populated is not a schematic-level electrical
     fact (same "the file that places a symbol only wires ITS OWN board" discipline this
     project already applies to placeholder connectors), so this generator wires every
     header pin to its own distinct net and leaves the actual bridge to the physical shunt,
     documented on-sheet. Divider resistors built once as `_atten_divider()` and called per
     leg; the jumper header itself is built once as `_atten_leg_pair()` and called ONCE per
     channel, carrying BOTH legs on one physical part (fix round 2, below) -- neither is
     hand-duplicated.

     FIX ROUND 1 (post-review; task-10a-report.md): the version of this sheet that first
     passed architecture review divided ONLY the signal leg, leaving the shield leg wired
     straight into the INA105 "-" input undivided. With signal Vsig and shield disturbance
     Vshield (the shield's own local potential -- spec Sec.5.6's circulating-current
     concern): /1 mode correctly output Vsig (both legs undivided alike, the disturbance
     term cancels the same way it does on every other channel); /2 mode output
     Vsig/2 - Vshield/2 -- HALF the shield disturbance leaked through uncancelled, because
     attenuating one leg of a difference amplifier without the other is a leg-gain
     mismatch, and common-mode rejection only holds when both legs see the same gain.
     Giving the shield leg the IDENTICAL divider structure the signal leg already had
     fixes this: /2 mode now computes (clamp_net/2) - (shield_net/2) =
     (Vsig+Vshield)/2 - Vshield/2 = Vsig/2 exactly -- the same clean cancellation /1 mode
     already had, now in both jumper positions. Resistor tolerance also tightened from the
     original's unstated (1%) to 0.1% on all four divider resistors (both legs): matched-
     leg tolerance now matters here for the same CMRR reason mic_channel()'s own discrete
     diff-amp already uses 0.1% parts, since a leg-to-leg mismatch (not just an individual
     divider's own accuracy) is exactly what this fix exists to close out.

     Fix round 1 left the two per-channel jumpers (signal leg, shield leg) on TWO
     INDEPENDENT `Conn_01x03` headers, documented -- both headers' own description text and
     on-sheet -- as "MUST be set to the SAME position", not enforced by the schematic
     itself: which position a shunt jumper occupies is already a physical/assembly-time
     fact this project's own convention leaves out of schematic capture. Fix round 1's own
     docstring named the residual risk explicitly: "A single mechanically-ganged 2-pole
     part... would remove that residual assembly-discipline risk, but was judged more
     component-library risk than this fix warrants: two of an ALREADY-PROVEN part
     (Connector_Generic:Conn_01x03)... versus a part this project has never used."

     FIX ROUND 2 (post-review; task-10b-report.md): the judgment call fix round 1 made
     turned out wrong the moment a reviewer asked "what happens years from now when someone
     reconfigures one channel's range and forgets the second jumper" -- a genuine
     field-reconfiguration risk, not merely an initial-assembly one, and "documented on two
     headers" does not survive that scenario: nothing on the board stops the two shunts
     from disagreeing, silently re-creating the exact half-cancelled-disturbance defect fix
     round 1 itself closed out. Replaces the two independent `Conn_01x03` headers with ONE
     `Conn_02x03` header (`_atten_leg_pair()`, below) populated with a SINGLE 2-gang
     shorting block spanning both legs at the same column position -- `Conn_02x03` is
     already in the `Connector_Generic` family this exact sheet already uses (`Conn_01x03`),
     so this needed no new symbol or footprint authoring, resolving fix round 1's own
     "more component-library risk than this fix warrants" concern: there IS no new
     component library risk here, only a different member of an already-proven family.
     Both legs' own jumper positions are now the SAME PHYSICAL PART -- disagreement is a
     structural impossibility, not an assembly-discipline hope.

     CORRECTION (rev B, Task 3; SPICE report REPORT.md 2.1, 2026-12-06). The sentence above
     as first written called the dividers' load on the clamp/shield node "negligible"
     and the /2 tap exact. Both were wrong. The divider hangs on a source that already has
     the 1k series resistor, and on the INA105's own input network (25k per input pin: 50k
     on +In, 25k on -In), so the loading is a bridge, not a tap. With rev A's 10.0k lower
     legs, /2 came out at 0.395 (x1 at 0.9345, CMRR 23-25 dB). Rev B puts a 1k in each
     shield leg (so both legs see the same source resistance) and makes all six lower
     resistors 19.6k 0.1 % (R63, R65, R69, R71, R75, R77): /2 = 0.4997 (0.474-0.519 over
     tolerance), x1 = 0.931, CMRR 85-86 dB. The INA105's +-20 % absolute resistor tolerance
     alone moves /2 by about +-2.5 %, so every channel still needs a one-time gain
     calibration at bring-up.

     Placed BEFORE the amplifier (not after), on both legs, same as the original design:
     INA105's own linear common-mode range is comfortably exceeded by a raw +-10V input on
     a +-12V supply, so the divider has to land the signal at +-5V (this board's own
     native convention) before it reaches the amplifier, not after. This fix does not
     change that exposure: the "+" leg sees exactly what it saw before (clamp_net
     undivided at /1, clamp_net/2 at /2, unchanged); the "-" leg's own swing only SHRINKS
     (shield_net undivided at /1, unchanged from before the fix, down to shield_net/2 at
     /2, previously undivided) -- so common-mode margin at the amplifier's own inputs can
     only improve or hold relative to the design that already passed review, never worsen.

     FIX ROUND 3 (post-review; task-10b-report.md, this round): fix round 2's own pin
     assignment turned out to assume the WRONG physical geometry for the footprint it was
     actually paired with. `_atten_leg_pair()` picked `Conn_02x03_Top_Bottom` and reasoned
     that pin N and pin N+3 (e.g. 1 and 4) share one physical column -- confirmed, per that
     version's own docstring, "directly against the raw Connector_Generic library text via
     kicad_sch.py's own extract_symbol()/unit_pins()". That confirmation was real but
     checked the SCHEMATIC SYMBOL's own drawn pin geometry, not the FOOTPRINT
     (`PinHeader_2x03_P2.54mm_Vertical`) actually assigned to the part -- and nothing in
     this toolchain ever cross-checks the two: kicad_sch.py's own extract_symbol()/
     unit_pins() machinery reads ONLY the .kicad_sym library (see that file's own module
     docstring), never the .kicad_mod a symbol happens to be paired with via `footprint=`.
     A reviewer rendered the real .kicad_mod (`kicad-cli fp export svg`, cross-checked pad-
     by-pad against the raw coordinates via `hardware/gen/kicad_pcb.py`'s own
     `footprint_pads()`) and found its true pad layout is COLUMN-paired, not row-paired:
     pads (1,2), (3,4), (5,6) sit 2.54mm apart (the header's own minimum pitch) in a
     straight line, while (1,4), (2,5), (3,6) -- the pairing fix round 2's numbering
     assumed shared a column -- sit 3.59mm apart on the diagonal, not adjacent at all. This
     is a standard "odd column / even column" 2xN pin header (column A = pins 1,3,5, column
     B = pins 2,4,6), not the top/bottom-row layout `Conn_02x03_Top_Bottom`'s own symbol
     art (misleadingly, for THIS footprint) suggests. Under fix round 2's row 1=signal/
     row 2=shield assignment, no shorting-block position on the REAL part achieves "both
     legs at the same divider tap": pins 1-2 (adjacent) are both RAW nodes (no divider
     selection there), pin 3 (signal DIV, the node that actually reaches the amplifier) is
     nowhere near pin 4 (shield DIV) -- every physically reachable shunt position leaves
     one leg's own INA105 input floating, worse than the leg-asymmetry defect fix round 1
     closed out.

     Fixed by swapping the SYMBOL, not the footprint: `Conn_02x03_Odd_Even` (same
     `Connector_Generic` family, confirmed by the same extract_symbol()/unit_pins()
     evidence trail as before -- this time cross-checked against the real footprint's own
     pad coordinates, not just the schematic art) numbers its pins to match this exact
     footprint's real geometry, and `_atten_leg_pair()` now assigns pins INTERLEAVED rather
     than by row: pin1=sig_raw, pin2=shld_raw, pin3=sig_div, pin4=shld_div, pin5=sig_mid,
     pin6=shld_mid -- column A (pins 1,3,5) is the signal leg's own raw/div/mid ladder,
     column B (pins 2,4,6) the shield leg's, each column individually reproducing the exact
     straight-line 2.54mm-pitch adjacency a single-leg `Conn_01x03` header already had pre-
     fix-round-2 (fix round 1's own two independent headers), just placed side by side on
     one physical part instead of as two separate ones. A 2-gang shorting block spanning
     both columns at one row-pair now bridges pins 1-3 AND 2-4 together (x1, both legs
     undivided) or pins 3-5 AND 4-6 together (x2, both legs divided) -- the same x1/x2
     semantics fix round 2 intended, now actually achievable on the real installed part.
     `check_breakout_analog_frontend_netlist.py` gained a new check,
     `verify_footprint_pad_adjacency()`, that reads this exact footprint's real pad
     geometry (via `kicad_pcb.footprint_pads()`) and asserts every pin pair this function
     relies on being physically bridgeable actually sits at the header's own minimum pitch
     -- closing the process gap, not just this one instance: no check in this toolchain
     previously read footprint geometry at all (every existing check, and ERC itself,
     reasons about electrical connectivity, which is orthogonal to physical pad placement
     for a jumper by construction). See that function's own docstring for why it is scoped
     to this one connector rather than generalized to audit every connector this project
     places.

REV B, TASK 3 (2026-12-07): the approved rev-A analog fixes. See the constants block above
SHIELD_LEG_VALUE: a 1k in every INA105 channel's shield leg (R225-R237; 13 new nets
A_EYE_{LX,LY,RX,RY,LP,RP}_INN and A_{AMB,ACC,JOY_X,JOY_Y}_SHLD_IN, A_MISC{1,2,3}_SHLD_IN),
MISC lower dividers 19.6k, the mic's R44/R46 swapped and R47 11.0k, C0G mic capacitors, and
BAV199 for D29/D30. (Rev B three-sided, Task 2 keeps the six eye legs R225-R230 and the 19.6k
dividers on MISC2/MISC3, whose legs are now R221/R222 and R274/R275, 1k each, on the
`{name}_AOG` nets; R231-R237, D29/D30 and R47's 11.0k are gone, see below.)

REV B THREE-SIDED, TASK 2 (2026-12-13; AMD1 goals 1-3, AMD2 goals 2, 3 and 5). The coax side is gone.
Eight stages are driven by on-board DAC outputs (the booth-fiber sheet, plan Task 4) through the
global labels A_MIC_DAC, A_MIC2_DAC, A_ACC_DAC, A_JOY_X_DAC, A_JOY_Y_DAC, A_PD1_DAC, A_PD2_DAC and
A_AMB_DAC: the mics' difference receivers take the label on the + leg (R44, R266) and AGND on the -
leg; the four INA105s take it on + and AGND on -; the photodiode stages keep the 1.6k/6.8nF RC as
the DAC's reconstruction filter (Task 5c: a 10k/15k, 1nF/470pF C0G Sallen-Key around the NI buffer). Removed with them: every BNC body (J20, J22, J24, J26, J29, with
J28 and J57's ports), the 1k series parts, BAT54S/BAV199 clamps, 10 ohm shell bonds and shield
legs, the photodiode TIAs and U22, and MISC1 with U28. Mic 1's Sallen-Key resistors move to 7.32k
and 14.0k (0.1 %) for the PI's 20 kHz; mic 2 is the same chain in MISC1's place (refs from R266,
C165, D50, U77, in `sch.ref_window`). MISC2 and MISC3 are the internal line-out taps: their signal
legs take AO_R_BNC / AO_L_BNC (after R222 / R221) and their shield legs AO_GND_TPC. Every removed
part's ref is burned (`sch.burn_refs`), so every surviving ref keeps its number.

Consumes (Task 7, already committed on power.kicad_sch, same global-label names): `+12V`,
`-12V`, `AGND`. Produces (this task's own net contract, spec Sec.3.2's "16 sources" table):
`A_EYE_LX`, `A_EYE_LY`, `A_EYE_RX`, `A_EYE_RY`, `A_EYE_LP`, `A_EYE_RP`, `A_PD1`, `A_PD2`,
`A_AMB`, `A_ACC`, `A_JOY_X`, `A_JOY_Y`, `A_MIC`, `A_MISC1`, `A_MISC2`, `A_MISC3`.

None of these 16 nets trips kicad-cli sch erc's own `isolated_pin_label` warning ("Label
connected to only one pin"), even though Tasks 10b/10c/10d (NI fan-out, mux+Intan diff-amps,
comparators) -- the sheets that will eventually LOAD each one -- don't exist yet: every net's
OWN driving stage already puts a second pin on it by construction, not as a workaround for
this check specifically. INA105's application circuit shorts SENSE to OUTPUT (both pins carry
the channel's own net); the photodiode AA filter's R and C share their net at the filter's own
midpoint; the MIC channel's final Sallen-Key section shorts its own output to its own inverting
input (unity-gain feedback). Confirmed empirically, not assumed: `kicad-cli sch erc` on the
full hierarchy reports 31 warnings, all pre-existing (Task 8's 9 `A_*_TPC` task-PC-connector
placeholders awaiting THIS task, Tasks 8/9's 19 `*_BUF` outbound-buffer nets awaiting Task 11's
optocouplers, Task 9's 3 `USB_*_PI` nets awaiting Task 12) -- zero of the 31 name any of this
sheet's own 16 `A_*` nets. See check_breakout_analog_frontend_netlist.py and
task-10a-report.md for the full accounting.

Non-negotiables carried over from every prior child-sheet generator (hardware/README.md's own
"KiCad gotchas" -- constraint numbers below match this task's own brief):
  1. lib_symbols handled entirely by kicad_sch.py's own extract_symbol()/ensure_lib_symbol()
     machinery (full lib id keys, bare child-unit names) -- this file never hand-writes
     lib_symbols text, so constraint 1 is satisfied by construction, not by care.
  2. `(instances (path ...))` -- this sheet reads breakout.kicad_sch's own committed text for
     find_root_uuid()/find_sheet_instance_path(), exactly like power/taskpc-digital/
     pi-interface before it.
  3. Refdes seeding clears ALL three already-committed siblings (power, taskpc-digital,
     pi-interface) via merge_max_refs(), not just the most recent one.

Run directly: `python3 hardware/gen/gen_breakout_analog_frontend.py` (writes
hardware/breakout/sheets/analog-frontend.kicad_sch). Requires
hardware/breakout/breakout.kicad_sch and all three sibling sheets to already exist on disk.

hardware/breakout/sym-lib-table gained one new entry for this task: `Amplifier_Difference`
(INA105KU) -- `Amplifier_Operational` (OPA2197xD/OPA4197xD) was already registered at Task 6.
No new fp-lib-table entries were needed (Package_SO, Package_TO_SOT_SMD, Connector_Coaxial,
Connector_Dsub, Connector_PinHeader_2.54mm, Resistor_SMD, Capacitor_SMD were all already
registered by Tasks 7-9).
"""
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
ANALOG_FRONTEND_SHEETFILE = "sheets/analog-frontend.kicad_sch"  # exactly as gen_breakout.py's
# own SHEET_NAMES / f"sheets/{name}.kicad_sch" spells it.

# ---------------------------------------------------------------------------
# Footprints -- same discipline as every other generator: the real part's own package
# where one is already fixed by this task's design, a real stock KiCad footprint otherwise.
# ---------------------------------------------------------------------------
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"
FOOTPRINT_SOT23 = "Package_TO_SOT_SMD:SOT-23"                       # BAT54S
FOOTPRINT_SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"             # INA105KU, OPA2197xD
FOOTPRINT_SOIC14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"           # OPA4197xD
FOOTPRINT_HDR1X03 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
FOOTPRINT_HDR2X03 = "Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical"  # MISC1-3's
# /1//2 shunt header, fix rounds 2-3 -- see _atten_leg_pair()'s own docstring. Same
# Connector_PinHeader_2.54mm family/pitch as FOOTPRINT_HDR1X03 above, already registered.
# The FOOTPRINT itself is unchanged across fix rounds 2 and 3 -- only the SYMBOL
# (Conn_02x03_Top_Bottom -> Conn_02x03_Odd_Even) and pin assignment changed, to match this
# footprint's own real pad geometry (fix round 3 confirmed it column-paired, not
# row-paired -- see _atten_leg_pair()'s own docstring for the full derivation).
FOOTPRINT_DSUB37 = (
    "wl-sync:DSUB-37_Pins_Horizontal_P2.77x2.84mm_EdgePinOffset9.90mm_Housed_"
    "MountingHolesOffset11.32mm_Drill1.1mm"
)  # ruling 156 (R38, 2026-12-13): KiCad's stock footprint below with its 37 contact drills
# 1.1 mm for the Wurth 618037231421 (gen_wl_sync_footprints.build_dsub37). Until then: the
# real, current, stock KiCad DSUB-37 male ("Pins", matching the symbol's own "board
# carries MALE" per hardware/README.md), Housed (panel-lockable) -- like every connector in
# this project not yet locked to a specific ordered MPN, the exact manufacturer part is a
# layout-stage/procurement decision this schematic-capture task does not make (see
# hardware/README.md's "Custom connector footprints" section for the project's convention).

# ---------------------------------------------------------------------------
# Layout grid -- 1.27mm (KiCad's schematic connection grid), same GRID() helper every
# generator in this project uses.
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


Y0 = GRID(20)
ROW_DY = GRID(22.86)  # 0.9in -- comfortable room for a row's own satellite passives

X_SRC = GRID(20)          # BNC connector (BNC-fronted channels) / unused for ACCESIO rows
X_R1K = GRID(45)          # series 1k
X_CLAMP = GRID(65)        # BAT54S
X_SHELLR = GRID(45)       # shell-bond 10R (BNC channels only) -- offset below the row
SHELLR_DY = GRID(10.16)
X_DIFFAMP = GRID(95)      # INA105 (plain channels, ACCESIO channels)
DECOUPLE_DX = GRID(15.24)
DECOUPLE_DY = GRID(5.08)  # NOT 7.62: Device:C's own pins sit +-3.81mm local from its origin,
# so a decoupling pair at row_y -+ DECOUPLE_DY reaches as far as row_y -+ (DECOUPLE_DY+3.81).
# ROW_DY=22.86 is exactly 2x11.43 -- 7.62+3.81 -- so at DECOUPLE_DY=7.62 every row's own
# far decoupling pin (AGND, on the -12V cap's pin 2) lands EXACTLY on the NEXT row's own
# near decoupling pin (+12V, on that row's +12V cap's pin 1): a real short between two
# entire nets, not a cosmetic overlap -- caught by kicad-cli sch erc's own
# `multiple_net_names` ("Both +12V and AGND are attached to the same items"; confirmed
# independently by tracing every Sch.label() call in-process and finding 10 coordinates
# with 2 distinct net names, all explained by this one systematic off-by-exactly-half-a-row
# collision). 5.08+3.81=8.89mm reach, comfortably inside half a row (11.43mm) with margin.

X_DIV = GRID(80)          # MISC only: /1//2 divider resistors (SIGNAL leg)
X_JUMPER = GRID(80)       # MISC only: the /1//2 shunt header (BOTH legs, fix round 2 --
# see _atten_leg_pair()'s own docstring), offset below the SIGNAL leg's own divider.
JUMPER_DY = GRID(11.43)
X_DIV_SHLD = GRID(99)     # MISC only: mirrored /1//2 divider resistors (SHIELD leg, fix
# round 1) -- a FRESH X column, deliberately not X_DIV: this sheet's own history
# (task-10a-report.md, Concern 2) already hit a real rail short from two rows' own Y
# arithmetic coinciding exactly, and the same trap is live here too -- (X_DIV, row_y -
# JUMPER_DY) for row i lands EXACTLY on (X_DIV, row_y + JUMPER_DY) for row i-1 (both MISC
# rows; JUMPER_DY is exactly half of ROW_DY), so mirroring the shield leg's own divider at
# the signal leg's own X with a flipped-sign Y offset would silently short row i's own
# shield-leg divider onto row (i-1)'s own signal-leg jumper header. A distinct X sidesteps
# the question by construction; confirmed empirically collision-free (not merely reasoned
# about) by this task's own coordinate-collision scan and by `kicad-cli sch erc` reporting
# zero new violations -- see task-10a-report.md. (Fix round 2 removed the shield leg's own
# SEPARATE jumper-header X column, X_JUMPER_SHLD == X_DIV_SHLD pre-fix-round-2: there is
# now only ONE merged header, placed at X_JUMPER, carrying both legs -- see
# _atten_leg_pair()'s own docstring. X_DIV_SHLD remains, unchanged, for the shield leg's
# own divider RESISTORS, which fix round 2 does not touch.)
X_DIFFAMP_MISC = GRID(118)

# ---------------------------------------------------------------------------
# REV B THREE-SIDED, TASK 2 (2026-12-13): the photodiode TIAs are gone (AMD2 goal 5). The
# hub amplifies the photodiodes inside the booth and the board's DAC outputs A_PD1_DAC and
# A_PD2_DAC arrive here; R39/C49 and R41/C51 stay as the DAC's reconstruction filter
# (1.6k/6.8nF, 14.6 kHz; since Task 5c a Sallen-Key, PD_SK_RA below), so the A_PD1 and A_PD2 nets, and everything downstream of them,
# are unchanged. Removed with them: U22 (OPA2197) and its two decoupling capacitors, Rf
# (R38, R40), Cf (C48, C50), the DNP trim positions (R196, R197), the 1k series parts
# (R34, R36), the 10 ohm shell bonds (R35, R37), the BAV199 clamps (D29, D30) and J20.
# ---------------------------------------------------------------------------
X_AAR = GRID(112)         # anti-alias RC low-pass
X_AAC = GRID(128)

X_MIC_DA = GRID(95)       # MIC discrete diff-amp op-amp unit
X_MIC_DA_R = GRID(80)     # MIC discrete diff-amp's own 4 resistors
X_MIC_SK1 = GRID(140)     # Sallen-Key section 1 op-amp unit
X_MIC_SK1_R = GRID(125)
X_MIC_SK2 = GRID(185)     # Sallen-Key section 2 op-amp unit
X_MIC_SK2_R = GRID(170)
X_MIC_SPARE = GRID(225)   # spare 4th quad channel, tied off

X_ACCESIO = GRID(20)
Y_ACCESIO = GRID(410)
X_ACCESIO_BONDR = GRID(70)
DB37_SHELL_PIN = "SH"  # the stock DSUB-37 footprint's own name for its two shell pads --
# stated here rather than imported from gen_wl_sync_lib.py, the same per-generator
# independence every pin map on this sheet already follows.
# RULING R2 (parametric-audit.md, "R2 -- J19 DB37 shell floats"), built 2026-11-20: one
# resistor POSITION between the DB37's metal shell and AGND, DNP by default.
#
# Refdes minted out of band, the same way as TIA_TRIM_REFS above and for the same reason:
# this sheet's counters are pinned and its R range (R27-R77) is fully spent, so an
# ordinary next_ref("R") would collide with a sibling. R224 is one past the whole board's
# maximum (R223, hardware/breakout/netlist-contract.json as of main 91efdf6).
ACCESIO_SHELL_NET = "ACCESIO_SHELL"
ACCESIO_SHELL_R_REF = "R224"
ACCESIO_SHELL_R_VALUE = "0R/10R"  # the ruling's two populate options; the part is DNP
Y_ACCESIO_SHELLR = GRID(Y_ACCESIO + 15.24)  # below the AGND-bundle bond resistor, same column

# REV B, TASK 3 (2026-12-07): the approved rev-A analog fixes ("the ECO",
# .superpowers/sdd/2026-11-22-breakout-routing/prefab/eco/DESIGN.md §1 rows 1-5 and 7,
# SPICE in ../spice/eco/). Row 6 (MUX506) does not apply: rev B has no mux bank.
#
# SHIELD LEGS (row 1). Every INA105 channel had 1k in the signal leg (the series resistor
# ahead of the clamp) and nothing in the shield leg, so the two legs of the 25k/25k bridge
# were unbalanced: gain 0.980 and CMRR 34 dB, the part's own 72-86 dB gone (SPICE, REPORT.md
# §2.2). One 1k in the shield leg, between the shield net and the INA105's -In pin, brings
# it to 86 dB (min 65.7 over a Monte Carlo of 1k +-1 %, INA105 +-20 % absolute). Rev B
# three-sided, Task 2: this now holds on the ACCESIO eyes (R225-R230) and on the two line-out
# taps, where the signal leg's 1k is R221/R222 (re-valued from 100 ohm) and the shield leg's is
# R274/R275 (new); see MISC_SHIELD_LEG below.
# Refdes are the ECO's own allocation, minted out of band: this sheet's R counter is pinned
# and its range spent. Rev A's 23 refs above R224 are free in rev B except R239 onward.
SHIELD_LEG_VALUE = "1k"
EYE_SHIELD_LEG = {  # channel -> (refdes, -In net). The shield net is ACCESIO_AGND.
    "A_EYE_LX": ("R225", "A_EYE_LX_INN"), "A_EYE_LY": ("R226", "A_EYE_LY_INN"),
    "A_EYE_RX": ("R227", "A_EYE_RX_INN"), "A_EYE_RY": ("R228", "A_EYE_RY_INN"),
    "A_EYE_LP": ("R229", "A_EYE_LP_INN"), "A_EYE_RP": ("R230", "A_EYE_RP_INN"),
}
# REV B THREE-SIDED, TASK 2: R231-R237, the shield legs of the seven BNC-fed INA105
# channels, are gone with the coax side (BNC_SHIELD_LEG is removed). The eye channels'
# R225-R230 stay: the ACCESIO cable is still copper.
X_SHIELD_LEG = GRID(55)   # beside the series 1k (X_R1K) and the shell bond (X_SHELLR)
# MISC divider lower legs. 19.6k, not 10.0k, once the shield 1k is in: the divider then
# comes out at /2 (SPICE 0.4997, 0.474-0.519 over tolerance), where rev A's 10.0k gave
# 0.395 and the ECO's first-pass 18.7k/16.5k gave 0.4979 only without the shield 1k.
# RT0603BRD0719K6L, 0.1 %. The upper legs stay 10.0k.
DIVIDER_LOWER_VALUE = "19.6k 0.1%"
# MIC (rows 3, 4). C0G because X7R moved the 15 kHz attenuation to 4.6 dB at the
# temperature extreme (rev A's 12 kHz resistors: C0G held f_c to 11.25-12.32 kHz; the 20 kHz
# resistors below keep the same capacitors and scale f_c by 12.1/7.32, see mic_channel()).
# R47 was 11.0k (RT0603BRD0711KL) while the 1k series resistor ahead of the clamp was in the +
# leg's divider: 1k + 10.0k + 11.0k put the + leg at exactly 1/2, matching the - leg's gain of
# 2 for an overall 1.000. Rev B three-sided, Task 2 removed that 1k, which left 11.0k / (10.0k +
# 11.0k) = 0.5238 and a gain of 1.048 (controller ruling, task 2 fix round 1: a +-10 V DAC would
# overrun the NI's +-10 V range), so R47 and mic 2's twin R269 are 10.0k 0.1 % again: 10.0k / 20.0k = 1/2,
# gain 2 x 1/2 = 1.000. No part on the board is 11.0k any more.
MIC_R47_VALUE = "10.0k 0.1%"
MIC_CAP_SUFFIX = " C0G"
# REV B THREE-SIDED, TASK 2 (AMD1 goal 1): the PI wants the microphone to 20 kHz. The two
# Sallen-Key sections' resistors move from 12.1k/23.2k to 7.32k/14.0k, 0.1 % thin film,
# with the four C0G capacitors unchanged (1.2nF/1.0nF and 1.5nF/220pF). See mic_channel().
MIC_SK1_R = "7.32k 0.1%"
MIC_SK2_R = "14.0k 0.1%"
# Mic 2 is MISC1's row, on the refs MISC1 freed the use of (they are never reused): the
# window starts every counter at the board-wide maximum at e7f0248 (R265, C164, D49, U76).
MIC2_REF_WINDOW = {"R": 265, "C": 164, "D": 49, "U": 76}
# What misc_channel("A_MISC1") consumed at e7f0248, burned in its place so every ref after
# it holds: the BNC port (J27) and its /1//2 header (J28), the 1k and 10 ohm (R60, R61),
# the two divider pairs (R62-R65), the clamp (D36), U28 and its two decouplers (C-refs
# are minted in sequence, so burning two keeps every later C where it was).
MISC1_BURN = {"J": 2, "R": 6, "D": 1, "U": 1, "C": 2}
# One BNC front end consumed one J (the port), two R (1k, 10 ohm) and one D (the clamp).
BNC_FRONT_END_BURN = {"J": 1, "R": 2, "D": 1}
# Rev B task 5b item 5 (ruling 162 (f)): the hub channels' reconstruction filters. Their parts
# take out-of-band refs from the board-wide maximum at 51afc11 (U114, R348, C254), through
# ref_window(), so no counter here or on another sheet moves.
TASK5B_REF_START = {"U": 114, "R": 348, "C": 254}
# ACC, JOY_X, JOY_Y, AMB: a unity-gain Sallen-Key on one OPA4192 quad (the NI buffers' part,
# TI SBOS620E), between `{name}_DAC` and the INA105's +In (`{name}_RCF`). Equal 10k, Ca (to the
# output) 2.2nF, Cb (to AGND) 1nF: f0 = 1/(2 pi R sqrt(Ca Cb)) = 10.7 kHz, Q = sqrt(Ca/Cb)/2 =
# 0.742. f0 is set by the sentinel, not the passbands: the step to -5.0 V must reach -4.90 V at
# the NI inside the gate's 5 ms less the 4.58 ms already spent ([hub_reconstruction]).
RCF_R = "10k"
RCF_CA = "2.2nF C0G"
RCF_CB = "1nF C0G"
X_RCF_OP = GRID(62)       # the Sallen-Key unit, in the plain rows' free front-end space
X_RCF_R = GRID(30)
X_RCF_PWR = GRID(30)      # the quad's power unit, above the first plain row
# A_PD1/A_PD2 (Task 5c, ruling 174): a unity-gain Sallen-Key around the NI buffer's follower
# (U32C/U32D): R39/R41 (PD_SK_RA) from `{name}_DAC` to `{name}_RC1`, Ca C49/C51 (PD_SK_CA) from
# `{name}_RC1` to the follower's output `{name}_NI_BUF`, R357/R358 (PD_POLE2_R) on to `name`, the
# + input, and Cb C265/C266 (PD_POLE2_C) to AGND: f0 = 1 / (2 pi sqrt(10k 15k 1n 470p)) = 19.0 kHz,
# Q = sqrt(10k 15k 1n 470p) / (25k 470p) = 0.715. Task 5b's RC-RC (1.6k / 6.8 nF X7R, 15k / 470 pF)
# drooped 3.12 dB at 10 kHz at the slow corner; this one 0.35 dB, and with the firmware's 19-tap
# half-band and the hold the PD path is within 0.50 dB of DC to 10 kHz ([hub_reconstruction]).
PD_SK_RA = "10k"
PD_SK_CA = "1nF C0G"
PD_POLE2_R = "15k"
PD_POLE2_C = "470pF C0G"
X_PD2R = GRID(144)
X_PD2C = GRID(160)
# Rev B task 5d (ruling 178): the lever's position and the button's levels, two more hub
# channels from the third DAC (U116, booth-fiber). Each takes the joysticks' unity-gain
# Sallen-Key (RCF_R/RCF_CA/RCF_CB) on a new OPA4192 quad, U118, units 1 and 2 (3 and 4 tied off
# as followers of AGND), from `{name}_DAC` straight to `name`: there is no INA105 behind them,
# since nothing on a BNC ever fed them. Refs out of band after Task 5d's booth-fiber and
# pi-interface parts (U117, R360, C273).
TASK5D_REF_START = {"U": 117, "R": 360, "C": 273}
TASK5D_SK = {"A_LEVER": (1, "3", "2", "1"), "A_BUTTON": (2, "5", "6", "7")}
# Task 5k (ruling 200): the pulse and the breath on U118's units 3 and 4, the two that were tied
# off, with the same four values. Refs out of band after Task 5j's (R405, C303).
TASK5K_REF_START = {"R": 405, "C": 303}
TASK5K_SK = {"A_PULSE": (3, "10", "9", "8"), "A_BREATH": (4, "12", "13", "14")}
X_T5D_OP, X_T5D_R, Y_T5D = GRID(330), GRID(298), GRID(60)
# Unit pins of the quad, in row order: (unit, +, -, out).
RCF_UNITS = {"A_AMB": (1, "3", "2", "1"), "A_ACC": (2, "5", "6", "7"),
             "A_JOY_X": (3, "10", "9", "8"), "A_JOY_Y": (4, "12", "13", "14")}
# The eight DAC input nets Task 4 drives (the DAC sheet does not exist yet).
DAC_INPUT_NETS = (
    "A_MIC_DAC", "A_MIC2_DAC", "A_ACC_DAC", "A_JOY_X_DAC", "A_JOY_Y_DAC",
    "A_PD1_DAC", "A_PD2_DAC", "A_AMB_DAC",
)
# The line-out taps that MISC2 (right, AO 1) and MISC3 (left, AO 0) now receive, after
# R222 and R221 (taskpc-digital). The nets keep their _BNC names: the J57 body is gone,
# but renaming nets belongs to the placement and routing tasks (net classes, rules).
MISC_TAP = {"A_MISC2": "AO_R_BNC", "A_MISC3": "AO_L_BNC"}
AO_GND_NET = "AO_GND_TPC"
# The line-out taps' two legs must see the same source resistance (REV B THREE-SIDED, TASK 2,
# fix round 1). The signal leg's is R222 (MISC2, AO 1) / R221 (MISC3, AO 0), on taskpc-digital;
# the shield leg's was 0 ohm once the BNC side left, which unbalanced the INA105's bridge (nodal
# model that reproduces the old SPICE 0.4997 / 0.931: /2 gain 0.5213, /1 gain 0.9947, CMRR about
# 47.6 dB / 45.4 dB against the AO GND to AGND offset the task PC's cable carries). R221/R222 were
# 100 ohm to protect the AO from a shorted cable and to isolate coax capacitance
# (line-out-and-pfi-copy.md section 2); with no cable that purpose is gone. They are 1k now, a 1k
# is added in the shield leg, and the unchanged 10.0k/19.6k dividers give the old SPICE figures:
# /2 = 0.4997, /1 = 0.931, balanced legs. Out-of-band refs, minted above every ref on the board.
MISC_SHIELD_LEG = {"A_MISC2": "R274", "A_MISC3": "R275"}  # AO_GND_TPC -> {name}_AOG

X_NOTE1, Y_NOTE1 = GRID(240), GRID(20)
X_NOTE2, Y_NOTE2 = GRID(240), GRID(90)
X_NOTE3, Y_NOTE3 = GRID(240), GRID(160)
X_NOTE4, Y_NOTE4 = GRID(240), GRID(230)
X_NOTE5, Y_NOTE5 = GRID(240), GRID(320)
NOTE_DY = GRID(5.08)

# ---------------------------------------------------------------------------
# Channel contract -- spec Sec.3.2's "16 sources" table, this task's own net names.
# ---------------------------------------------------------------------------
ACCESIO_MAP = [  # (DB37 pin number carrying this DAC channel, contract net, description)
    ("20", "A_EYE_LX", "Eye X, left (ACCESIO DAC0)"),
    ("21", "A_EYE_LY", "Eye Y, left (ACCESIO DAC1)"),
    ("22", "A_EYE_RX", "Eye X, right (ACCESIO DAC2)"),
    ("23", "A_EYE_RY", "Eye Y, right (ACCESIO DAC3)"),
    ("24", "A_EYE_LP", "Eye pupil, left (ACCESIO DAC4)"),
    ("25", "A_EYE_RP", "Eye pupil, right (ACCESIO DAC5)"),
]
ACCESIO_SPARE_PINS = tuple(str(n) for n in range(26, 36)) + ("36", "37")  # DAC6-DAC15 (pins
# 26-35): the symbol models the connector's full 16-channel DB37 pin map (it is the SAME
# physical pinout as the USB-AO16-16A, per gen_wl_sync_lib.py's own SYM_ACCESIO docstring --
# "the -8A this board actually uses is the same connector/pinout, populated to DAC0-DAC7 of
# the 16 available"), and only 6 of those populated 8 (DAC0-DAC5) carry this task's own 16
# sources -- DAC6/DAC7 (pins 26/27) are populated-but-unused, DAC8-DAC15 (pins 28-35) are
# simply absent on the -8A card. Plus A_IN0/A_IN1 (36/37, the ACCES card's own auxiliary
# inputs -- not part of this task's 16-source contract). All 12 marked no_connect.

PLAIN_BNC_MAP = [  # (contract net, description) -- now DAC-fed, kept under the old name
    ("A_AMB", "Ambient light level (hub, via the DAC)"),
    ("A_ACC", "Accelerometer motion energy (hub, via the DAC)"),
    ("A_JOY_X", "Joystick X (hub, via the DAC)"),
    ("A_JOY_Y", "Joystick Y (hub, via the DAC)"),
]
MISC_MAP = [  # MISC1 is removed; MISC2/3 are the internal line-out taps (AMD2 goal 3)
    # The description text is the headers' Value (J30, J32). It keeps its rev A wording on
    # purpose: a surviving ref keeps its value (plan Task 2, test_revb3_ref_delta), and the
    # BOMs key on it. The line-out role is in the on-sheet notes.
    ("A_MISC2", "Misc analog input 2 (panel BNC, /1//2 selectable)"),
    ("A_MISC3", "Misc analog input 3 (panel BNC, /1//2 selectable)"),
]

CONTRACT_NETS_PRODUCED = (
    [net for _, net, _ in ACCESIO_MAP]
    + ["A_PD1", "A_PD2", "A_MIC", "A_MIC2"]
    + [net for net, _ in PLAIN_BNC_MAP]
    + [net for net, _ in MISC_MAP]
)
assert len(CONTRACT_NETS_PRODUCED) == 16
assert len(set(CONTRACT_NETS_PRODUCED)) == 16
CONTRACT_NETS_CONSUMED = ["+12V", "-12V", "AGND"]


# ---------------------------------------------------------------------------
# Low-level helpers -- duplicated from prior generators' own two_pin()/bidirectional_clamp()
# rather than imported: kicad_sch.py, not any one generator, is this project's shared
# machinery (same convention every generator here follows).
# ---------------------------------------------------------------------------


def lbl(sch, x, y, pins, pin_num, net):
    """Label one pin of an already-placed instance. `pins` is what place() returned;
    `x, y` its own placement origin. Collapses the pin_pos()+label() pair used at nearly
    every call site below into one line."""
    px, py = pin_pos(x, y, pins[pin_num])
    sch.label(net, px, py)


def two_pin(sch, libname, symname, ref_prefix, value, x, y, net1, net2, footprint="", dnp=False, ref=None):
    """Place a 2-pin part between two labeled nets -- same pattern as every other
    generator in this project's own two_pin().

    `ref`, when given, is an EXPLICIT out-of-band refdes used instead of next_ref() --
    this sheet's counters are pinned and its range fully spent, so an ordinary mint
    would collide with a sibling. Same mechanism as U69/U70-U73 elsewhere on this board.
    """
    ref = ref or sch.next_ref(ref_prefix)
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint, dnp=dnp)
    lbl(sch, x, y, pins, "1", net1)
    lbl(sch, x, y, pins, "2", net2)
    return ref


def decouple(sch, x, y, rail):
    return two_pin(sch, "Device", "C", "C", "100nF", x, y, rail, "AGND", footprint=FOOTPRINT_C_SMALL)


def bidirectional_clamp(sch, x, y, net_signal, net_hi, net_lo, value="BAT54S"):
    """Place a BAT54S wired as a genuine two-rail series-pair clamp -- IDENTICAL topology
    to gen_breakout_taskpc_digital.py's own bidirectional_clamp() (itself reused verbatim
    from gen_mule.py, validated on the mule board), just against +-12V instead of DGND/+5V:
    every front end on this sheet clamps to the SAME dual rails its own active device is
    powered from (the standard "clamp to the supply rails" input-protection pattern), rather
    than to some other reference.

    pin 1 "A" (anode only) -> net_lo (-12V); pin 3 "COM" (the genuine series midpoint) ->
    net_signal; pin 2 "K" (cathode only) -> net_hi (+12V). D1 = anode(1)->cathode(3=COM)
    conducts when net_lo exceeds signal by more than a diode drop (low-side clamp); D2 =
    anode(3=COM)->cathode(2) conducts when signal exceeds net_hi by more than a diode drop
    (high-side clamp). Confirmed against Diode:BAT54S's own extracted pin table (pin1=A,
    pin2=K, pin3=COM) -- same derivation gen_breakout_taskpc_digital.py's own docstring
    gives, not re-guessed here.
    """
    ref = sch.next_ref("D")
    pins = sch.place("Diode", "BAT54S", ref, value, x, y, footprint=FOOTPRINT_SOT23)
    lbl(sch, x, y, pins, "1", net_lo)
    lbl(sch, x, y, pins, "3", net_signal)
    lbl(sch, x, y, pins, "2", net_hi)
    return ref


def burn_bnc_front_end(sch):
    """Consume what one BNC front end used to mint (the port's J, the 1k and the 10 ohm
    shell bond, the clamp) so every later ref on the sheet keeps its number. Rev B three-
    sided, Task 2: no cable reaches these channels any more (AMD2 goal 2), so the coax
    side -- isolated BNC, 1k series, BAT54S clamp to +-12V, 10 ohm shell bond -- is gone.
    The 1k and the clamp protected a cable input; a DAC output on the same board needs
    neither (AMD2 section 4: the builder keeps only what a DAC output needs)."""
    sch.burn_refs(BNC_FRONT_END_BURN)


def diffamp_ina105(sch, x, y, plus_net, minus_net, out_net):
    """INA105KU wired as a unity-gain difference receiver -- the standard application
    circuit straight from TI's own datasheet: SENSE (5) shorted to OUTPUT (6), REF (1) tied
    to the reference the output should land relative to (AGND, here, for every caller --
    this is what puts the output back in the AGND domain regardless of whatever minus_net
    is doing). "+"/"-" (3/2) take the signal/shield pair.
    """
    ref = sch.next_ref("U")
    pins = sch.place("Amplifier_Difference", "INA105KU", ref, "INA105KU", x, y, footprint=FOOTPRINT_SOIC8)
    lbl(sch, x, y, pins, "1", "AGND")
    lbl(sch, x, y, pins, "2", minus_net)
    lbl(sch, x, y, pins, "3", plus_net)
    lbl(sch, x, y, pins, "4", "-12V")
    lbl(sch, x, y, pins, "5", out_net)
    lbl(sch, x, y, pins, "6", out_net)
    lbl(sch, x, y, pins, "7", "+12V")
    # pin 8 (NC) is typed no_connect in the library itself -- no explicit marker needed
    # (unlike a genuinely passive/unused pin), same as every other symbol in this project
    # whose library already types a pin no_connect.
    decouple(sch, x - DECOUPLE_DX, y - DECOUPLE_DY, "+12V")
    decouple(sch, x - DECOUPLE_DX, y + DECOUPLE_DY, "-12V")
    return ref


# ---------------------------------------------------------------------------
# Per-source-type channel builders
# ---------------------------------------------------------------------------


def _shield_leg(sch, y, ref, shield_net, inn_net):
    """The 1k in one channel's shield leg (rev B, Task 3; see SHIELD_LEG_VALUE): shield_net
    -> R -> inn_net, which is what the INA105's -In pin (or, on MISC, the shield-leg divider
    and the /1//2 header) now hangs off. Returns inn_net."""
    two_pin(
        sch, "Device", "R", "R", SHIELD_LEG_VALUE, X_SHIELD_LEG, y + SHELLR_DY,
        shield_net, inn_net, footprint=FOOTPRINT_R, ref=ref,
    )
    return inn_net


def plain_bnc_channel(sch, y, name, desc):
    """ACC, JOY_X, JOY_Y and AMB (rev B three-sided, Task 2): one INA105 whose + input is
    the stage's DAC net `{name}_DAC` and whose - input is AGND. The BNC, 1k, clamp, 10 ohm
    shell bond and the shield leg (R231-R234) are removed. `{name}_DAC` is driven by the
    booth-fiber sheet (Task 4). Task 5b item 5: the +In is `{name}_RCF`, the reconstruction
    filter's output (`_task5b_reconstruction`), which takes `{name}_DAC`."""
    burn_bnc_front_end(sch)
    diffamp_ina105(sch, X_DIFFAMP, y, f"{name}_RCF", "AGND", name)


def _atten_divider(sch, x_div, y, raw_net, tag):
    """One leg's own ALWAYS-PRESENT /2-tap divider -- unchanged in substance from fix round
    1's own single-leg `_atten_leg()`, factored out separately now that the JUMPER header
    itself is shared between both legs (see `_atten_leg_pair()`) rather than placed once per
    leg. Two 10.0k 0.1% resistors form a fixed /2 tap from raw_net to AGND (0.1%: leg-to-leg
    matching matters here, the same CMRR reason mic_channel()'s own discrete diff-amp
    already uses 0.1% parts for). Returns (mid_net, div_net) -- div_net is NOT yet wired to
    anything (the header doesn't exist until the caller places it); it is simply this leg's
    own reserved "COMMON, to the amplifier" net name.
    """
    mid_net = f"{tag}_MID"   # the /2 tap (always present, whether or not selected)
    div_net = f"{tag}_DIV"   # what the amplifier's own "+"/"-" input actually sees
    two_pin(
        sch, "Device", "R", "R", "10.0k 0.1%", x_div, y - GRID(6.35), raw_net, mid_net,
        footprint=FOOTPRINT_R,
    )
    two_pin(
        sch, "Device", "R", "R", DIVIDER_LOWER_VALUE, x_div, y + GRID(6.35), mid_net, "AGND",
        footprint=FOOTPRINT_R,
    )
    return mid_net, div_net


def _atten_leg_pair(sch, x_div_sig, x_div_shld, y, x_jum, y_jum, sig_raw_net, shld_raw_net, tag, desc):
    """FIX ROUND 2 (post-review; task-10b-report.md): replaces fix round 1's own TWO
    INDEPENDENT `Conn_01x03` shunt headers (one per leg, each its own physically separate
    jumper -- see task-10a-report.md's own "Fix round 1") with ONE `Conn_02x03` header
    carrying BOTH legs, so a single mechanically-ganged 2-GANG SHORTING BLOCK (never two
    independent 1-gang shunts -- see this header's own Description property and the
    on-sheet note below) bridges both legs' identical divider position simultaneously. This
    is what upgrades "both jumpers MUST be set to the same position" from a documentation-
    only requirement -- fix round 1's own residual risk, named explicitly in its own
    docstring: "A single mechanically-ganged 2-pole part... would remove that residual
    assembly-discipline risk, but was judged more component-library risk than this fix
    warrants" -- to a PHYSICAL IMPOSSIBILITY: a 2-gang shorting block spanning two adjacent
    divider positions cannot be placed with one gang at one position and the other gang at
    a different position, because it is one mechanical part. `Connector_Generic:Conn_02x03`
    is already a registered, already-used symbol family on this sheet (Conn_01x03), so this
    needs no new footprint authoring -- see hardware/README.md.

    FIX ROUND 3 (post-review; task-10b-report.md, this round) corrected which VARIANT of
    that family, and which pin assignment: fix round 2 originally used
    `Conn_02x03_Top_Bottom` with row 1 (pins 1-3) = signal leg, row 2 (pins 4-6) = shield
    leg, reasoning -- from that symbol's own SCHEMATIC drawing, confirmed directly against
    the raw Connector_Generic library text via kicad_sch.py's own extract_symbol()/
    unit_pins() -- that pin N and pin N+3 share a physical column. A reviewer rendered the
    REAL footprint (`PinHeader_2x03_P2.54mm_Vertical`, via `kicad-cli fp export svg`,
    cross-checked pad-by-pad against `hardware/gen/kicad_pcb.py`'s own `footprint_pads()`)
    and found its true pad geometry is COLUMN-paired, not row-paired: pads (1,2)/(3,4)/
    (5,6) sit 2.54mm apart (the header's own minimum pitch, i.e. genuinely adjacent), while
    (1,4)/(2,5)/(3,6) -- what the Top_Bottom assignment needed to be adjacent for a
    shorting block to gang both legs -- sit 3.59mm apart on the diagonal. Nothing in this
    toolchain had ever checked a symbol's assumed pin adjacency against its paired
    footprint's real pad geometry before (kicad_sch.py's own extract_symbol()/unit_pins()
    read ONLY the .kicad_sym; see that file's own module docstring), so this mismatch was
    invisible to ERC and to every netlist-topology checker in this project -- all of them
    reason about electrical connectivity, which a jumper header's pins deliberately lack
    until a shunt is added. On the real part, fix round 2's row 1/row 2 assignment left NO
    shorting-block position achieving "both legs at the same tap": pins 1-2 (the adjacent
    pair) are both RAW nodes, and pin 3 (signal DIV) sits nowhere near pin 4 (shield DIV)
    -- every physically reachable position leaves one leg's own INA105 input floating,
    worse than the leg-asymmetry defect fix round 1 closed out.

    Fixed by using `Conn_02x03_Odd_Even` instead (same family, no new footprint -- only the
    SYMBOL and pin ASSIGNMENT change) with pins INTERLEAVED rather than row-grouped: column
    A (pins 1,3,5, confirmed 2.54mm-pitch adjacent on the real footprint) carries the
    SIGNAL leg's own raw/div/mid ladder, column B (pins 2,4,6, same real adjacency) the
    SHIELD leg's -- pin1=sig_raw pin2=shld_raw pin3=sig_div(common,to amp)
    pin4=shld_div(common,to amp) pin5=sig_mid pin6=shld_mid. Electrically this is fix round
    1's own two independent per-leg ladders (pin1=raw/pin2=common/pin3=mid) placed side by
    side on ONE physical part instead of two, not a new topology. A 2-gang shorting block
    spanning both columns at one row-pair bridges pins 1-3 AND 2-4 together (x1, both legs
    undivided) or pins 3-5 AND 4-6 together (x2, both legs divided) -- the same x1/x2
    semantics fix round 2 intended, now actually achievable on the real installed part.
    `check_breakout_analog_frontend_netlist.py`'s new `verify_footprint_pad_adjacency()`
    reads this exact footprint's real pad geometry and asserts these four pairs (and not
    the discarded 1-4/2-5/3-6 pairing) sit at the header's own minimum pitch, so a future
    edit that drifts the pin assignment and the footprint apart from each other fails a
    check that actually reads physical geometry, not just connectivity.

    Returns (sig_div_net, shld_div_net) -- what the amplifier's own "+"/"-" inputs wire to.
    """
    sig_mid, sig_div = _atten_divider(sch, x_div_sig, y, sig_raw_net, tag)
    shld_mid, shld_div = _atten_divider(sch, x_div_shld, y, shld_raw_net, f"{tag}_SHLD")

    jref = sch.next_ref("J")
    jpins = sch.place(
        "Connector_Generic", "Conn_02x03_Odd_Even", jref,
        f"{desc} -- /1//2 shunt header, BOTH legs (fix round 3, task-10b-report.md): "
        f"column A (pins 1,3,5) = SIGNAL leg raw/div/mid, column B (pins 2,4,6) = SHIELD "
        f"leg raw/div/mid -- confirmed 2.54mm-pitch adjacent pairs on the REAL "
        f"PinHeader_2x03_P2.54mm_Vertical footprint (kicad-cli fp export svg + "
        f"kicad_pcb.footprint_pads(), not just the schematic symbol -- fix round 2's "
        f"Conn_02x03_Top_Bottom/row assignment assumed a pin adjacency this footprint "
        f"does not actually have). Populate with ONE 2-GANG SHORTING BLOCK spanning both "
        f"columns at the same row-pair -- pins 1-3 + 2-4 for x1 (direct), pins 3-5 + 4-6 "
        f"for x2 (divider tap) -- NEVER two independent 1-gang shunts: that is the exact "
        f"defect this header replaces (fix round 1 left it physically possible for the "
        f"two legs' own jumpers to disagree; a mechanically-ganged 2-gang block makes "
        f"disagreement physically impossible instead of merely documented against).",
        x_jum, y_jum, footprint=FOOTPRINT_HDR2X03,
    )
    lbl(sch, x_jum, y_jum, jpins, "1", sig_raw_net)
    lbl(sch, x_jum, y_jum, jpins, "2", shld_raw_net)
    lbl(sch, x_jum, y_jum, jpins, "3", sig_div)
    lbl(sch, x_jum, y_jum, jpins, "4", shld_div)
    lbl(sch, x_jum, y_jum, jpins, "5", sig_mid)
    lbl(sch, x_jum, y_jum, jpins, "6", shld_mid)
    return sig_div, shld_div


def misc_channel(sch, y, name, desc):
    """Adds a /1//2 selectable divider on BOTH legs -- signal (clamp_net) and shield --
    between the clamp/shield nodes and the amplifier's own "+"/"-" inputs, the two legs'
    own dividers matched resistor-for-resistor and their own jumper positions now
    MECHANICALLY GANGED on one `Conn_02x03` header (fix round 2 -- see
    `_atten_leg_pair()`'s own docstring), so common-mode shield disturbance still cancels
    at the INA105 output regardless of which position the (now physically inseparable)
    2-gang shorting block is set to. See module docstring, topology 4 ("FIX ROUND 1"), for
    the full derivation of why the shield leg needs its own divider at all -- the original
    version of this channel divided the signal leg only, which left half the shield
    disturbance uncancelled in /2 mode; fix round 2 (this version) closes the RESIDUAL risk
    fix round 1 left open, that the two legs' own separately-settable jumpers could still
    be left in disagreeing positions by an assembly or field-reconfiguration mistake.
    """
    # REV B THREE-SIDED, TASK 2 (AMD2 goal 3): MISC2 and MISC3 are the internal line-out
    # taps. The BNC side (J29, R66/R72, D37/D38, R67/R73, R236/R237) is gone; the signal leg
    # takes the AO net after the 100 ohm (R222 for MISC2 = AO 1, right; R221 for MISC3 = AO
    # 0, left) and the shield leg takes AO_GND_TPC through its own 1k (R274/R275). The dividers, the /1//2 header and the
    # INA105 are unchanged.
    burn_bnc_front_end(sch)
    aog = f"{name}_AOG"
    two_pin(
        sch, "Device", "R", "R", SHIELD_LEG_VALUE, X_SHIELD_LEG, y + SHELLR_DY, AO_GND_NET, aog,
        footprint=FOOTPRINT_R, ref=MISC_SHIELD_LEG[name],
    )
    sig_div, shld_div = _atten_leg_pair(
        sch, X_DIV, X_DIV_SHLD, y, X_JUMPER, y + JUMPER_DY, MISC_TAP[name], aog, name, desc,
    )
    diffamp_ina105(sch, X_DIFFAMP_MISC, y, sig_div, shld_div, name)


def place_accesio_block(sch):
    """Places the ACCESIO connector ONCE (it carries all 6 eye channels), ties its 19 AGND
    pins together into one local net and bonds THAT to AGND through ~10R -- the identical
    "shield" role a BNC's own shell plays elsewhere on this sheet, just applied to a
    multi-pin ground bundle instead of a coax shield (module docstring: "the six ACCESIO
    eye channels get the same treatment... it sits on a separately-earthed eye-tracker PC,
    the same class of ground offset"). Spare DAC6/DAC7 and the card's own A_IN0/A_IN1 are
    genuinely unused by this task's 16-source contract and are marked no_connect --
    ACCESIO_AO16_DB37M's pins are typed passive (a generic connector), so (unlike INA105's
    own library-typed NC pin) an explicit marker IS needed here or ERC flags them unconnected.

    THE SHELL (ruling R2, built 2026-11-20). The connector's metal shell -- footprint pads
    "SH", symbol pin "SH" (gen_wl_sync_lib.py's own DB37_SHELL_PIN) -- carried no net at
    all, while every BNC shell on this board lands deliberately. It now lands on its own
    net, ACCESIO_SHELL, with ONE resistor position (R224) from there to AGND. The position
    is DNP: the ruling is "0 ohm / 10 ohm / DNP, populated at bring-up", because the cable
    runs to a separate mains-powered eye-tracker PC and whether to bond its shield here is
    a decision the bench makes, not the drawing. The shell is a SEPARATE net from the
    19-pin ACCESIO_AGND bundle on purpose: that bundle is the DAC's signal return and is
    already bonded through its own 10R above; the shell is the cable's screen. Joining
    them on the board would decide the question the ruling leaves open.
    """
    ref = sch.next_ref("J")
    pins = sch.place(
        "wl-sync", "ACCESIO_AO16_DB37M", ref,
        "ACCES I/O USB-AO16-8A mating DB37 -- six eye channels (spec Sec.3.2)",
        X_ACCESIO, Y_ACCESIO, footprint=FOOTPRINT_DSUB37,
    )
    for n in range(1, 20):
        lbl(sch, X_ACCESIO, Y_ACCESIO, pins, str(n), "ACCESIO_AGND")
    for pin_num, net, _desc in ACCESIO_MAP:
        lbl(sch, X_ACCESIO, Y_ACCESIO, pins, pin_num, f"{net}_DAC")
    for pin_num in ACCESIO_SPARE_PINS:
        px, py = pin_pos(X_ACCESIO, Y_ACCESIO, pins[pin_num])
        sch.no_connect(px, py)
    two_pin(
        sch, "Device", "R", "R", "10", X_ACCESIO_BONDR, Y_ACCESIO, "ACCESIO_AGND", "AGND",
        footprint=FOOTPRINT_R,
    )
    lbl(sch, X_ACCESIO, Y_ACCESIO, pins, DB37_SHELL_PIN, ACCESIO_SHELL_NET)
    two_pin(
        sch, "Device", "R", "R", ACCESIO_SHELL_R_VALUE, X_ACCESIO_BONDR, Y_ACCESIO_SHELLR,
        ACCESIO_SHELL_NET, "AGND", footprint=FOOTPRINT_R, dnp=True, ref=ACCESIO_SHELL_R_REF,
    )
    for line_idx, line in enumerate([
        f"{ACCESIO_SHELL_R_REF}: DB37 shell to AGND -- DNP. Ruling R2 (parametric-audit.md):",
        "fit 0R or 10R at bring-up, or leave open. The shell is the cable's screen and",
        "is NOT the ACCESIO_AGND bundle, which has its own 10R bond above.",
    ]):
        sch.text(line, X_ACCESIO_BONDR + GRID(12.7), Y_ACCESIO_SHELLR + line_idx * NOTE_DY)
    return ref


def accesio_channel(sch, y, name, desc):
    """One eye channel's own 1k series + BAT54S clamp + INA105 receive stage -- identical
    back half to plain_bnc_channel()'s, front end is the ACCESIO connector's own DACn pin
    (labelled by place_accesio_block()) instead of a BNC, and the "shield"/reference is the
    shared ACCESIO_AGND net instead of a per-channel 10R shell node.
    """
    dac_net = f"{name}_DAC"
    clamp_net = f"{name}_CLAMP"
    two_pin(sch, "Device", "R", "R", "1k", X_R1K, y, dac_net, clamp_net, footprint=FOOTPRINT_R)
    bidirectional_clamp(sch, X_CLAMP, y, clamp_net, "+12V", "-12V")
    shield_ref, inn_net = EYE_SHIELD_LEG[name]
    _shield_leg(sch, y, shield_ref, "ACCESIO_AGND", inn_net)
    diffamp_ina105(sch, X_DIFFAMP, y, clamp_net, inn_net, name)


def _pd_reconstruction_filter(sch, y, name):
    """One photodiode channel's DAC reconstruction filter, the first half of a Sallen-Key
    (Task 5c, ruling 174): `{name}_DAC` -> Ra 10k (R39/R41) -> `{name}_RC1`, and Ca 1nF C0G
    (C49/C51) from `{name}_RC1` to the NI buffer's follower output `{name}_NI_BUF` (analog-ni,
    U32C/U32D). Until Task 5c these were the survivors of the old anti-alias stage, 1.6k and
    6.8nF to AGND. The ref counters step over the TIA's Rf and Cf (R38/R40, C48/C50), which are
    removed, so R39/C49 and R41/C51 hold their numbers."""
    sch.burn_refs({"R": 1, "C": 1})
    # Task 5b item 5: the node after R39 is `{name}_RC1`; `_task5b_reconstruction` takes it on to
    # `name` through Rb, with Cb to AGND.
    two_pin(sch, "Device", "R", "R", PD_SK_RA, X_AAR, y, f"{name}_DAC", f"{name}_RC1", footprint=FOOTPRINT_R)
    two_pin(sch, "Device", "C", "C", PD_SK_CA, X_AAC, y, f"{name}_RC1", f"{name}_NI_BUF", footprint=FOOTPRINT_C_SMALL)


def _task5b_reconstruction(sch):
    """Rev B task 5b item 5 (ruling 162 (f)): the hub channels' reconstruction filters.

    The DACs update at 100 kS/s (a zero-order hold) and the NI samples every channel at 60 kS/s,
    so the image of a 20 kHz frame component at 120 kHz folds onto DC with only the hold's own
    16 dB against it. ACC, JOY_X, JOY_Y and AMB each get a unity-gain Sallen-Key (one OPA4192
    quad, U115 in row order) between `{name}_DAC` and the INA105's +In; the photodiodes get Rb and
    Cb behind R39 and R41, into the NI buffers' + inputs, which with Ca (C49/C51, to the buffers'
    outputs) make each a Sallen-Key around its buffer (Task 5c, ruling 174)."""
    y_first = Y0 + 9 * ROW_DY
    ref = sch.next_ref("U")
    y_pwr = y_first - GRID(15.24)
    pinsp = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4192IDR", X_RCF_PWR, y_pwr,
                      unit=5, footprint=FOOTPRINT_SOIC14)
    lbl(sch, X_RCF_PWR, y_pwr, pinsp, "4", "+12V")
    lbl(sch, X_RCF_PWR, y_pwr, pinsp, "11", "-12V")
    decouple(sch, X_RCF_PWR - DECOUPLE_DX, y_pwr - DECOUPLE_DY, "+12V")
    decouple(sch, X_RCF_PWR - DECOUPLE_DX, y_pwr + DECOUPLE_DY, "-12V")
    for i, (name, _desc) in enumerate(PLAIN_BNC_MAP):
        y = Y0 + (9 + i) * ROW_DY
        unit, plus, minus, out = RCF_UNITS[name]
        pins = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4192IDR", X_RCF_OP, y,
                         unit=unit, footprint=FOOTPRINT_SOIC14)
        _sallen_key_unity(sch, X_RCF_OP, y, X_RCF_R, pins, plus, minus, out,
                          f"{name}_DAC", f"{name}_RCF", RCF_R, RCF_R, RCF_CA, RCF_CB)
    for i, name in enumerate(("A_PD1", "A_PD2")):
        y = Y0 + (6 + i) * ROW_DY
        two_pin(sch, "Device", "R", "R", PD_POLE2_R, X_PD2R, y, f"{name}_RC1", name, footprint=FOOTPRINT_R)
        two_pin(sch, "Device", "C", "C", PD_POLE2_C, X_PD2C, y, name, "AGND", footprint=FOOTPRINT_C_SMALL)


def _task5d_reconstruction(sch):
    """Rev B task 5d (ruling 178): U118's two Sallen-Keys, `A_LEVER_DAC` -> `A_LEVER` and
    `A_BUTTON_DAC` -> `A_BUTTON`, the joysticks' values (f0 10.7 kHz, Q 0.742); and Task 5k's two
    (ruling 200) on units 3 and 4, the pulse and the breath."""
    ref = sch.next_ref("U")
    y_pwr = Y_T5D - GRID(15.24)
    pinsp = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4192IDR", X_T5D_OP, y_pwr,
                      unit=5, footprint=FOOTPRINT_SOIC14)
    lbl(sch, X_T5D_OP, y_pwr, pinsp, "4", "+12V")
    lbl(sch, X_T5D_OP, y_pwr, pinsp, "11", "-12V")
    decouple(sch, X_T5D_OP - DECOUPLE_DX, y_pwr - DECOUPLE_DY, "+12V")
    decouple(sch, X_T5D_OP - DECOUPLE_DX, y_pwr + DECOUPLE_DY, "-12V")
    def section(name, unit, plus, minus, out):
        y = Y_T5D + (unit + (unit > 2)) * ROW_DY
        pins = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4192IDR", X_T5D_OP, y,
                         unit=unit, footprint=FOOTPRINT_SOIC14)
        _sallen_key_unity(sch, X_T5D_OP, y, X_T5D_R, pins, plus, minus, out,
                          f"{name}_DAC", name, RCF_R, RCF_R, RCF_CA, RCF_CB)
    for name, pins_of in TASK5D_SK.items():
        section(name, *pins_of)
    with sch.ref_window(TASK5K_REF_START):
        for name, pins_of in TASK5K_SK.items():
            section(name, *pins_of)
    return ref


def photodiode_channels(sch, y_pd1, y_pd2):
    """A_PD1 and A_PD2 (rev B three-sided, Task 2; AMD2 goal 5): the TIAs are gone. The hub
    amplifies the photodiodes in the booth and the DAC drives `A_PD1_DAC`/`A_PD2_DAC`,
    through the reconstruction filter (R39/C49, R41/C51 and, since Task 5b, R357/C265 and
    R358/C266: a Sallen-Key around the NI buffer since Task 5c) into the A_PD1/A_PD2 nets.

    Removed: J20, R34-R38, R40, C48, C50, D29, D30, R196, R197, U22 and U22's two
    decoupling capacitors. Burned here, in the order the parts were minted, so that every
    survivor keeps its ref."""
    burn_bnc_front_end(sch)
    burn_bnc_front_end(sch)
    sch.burn_refs({"U": 1, "C": 2})  # U22 and its +12V/-12V decouplers
    _pd_reconstruction_filter(sch, y_pd1, "A_PD1")
    _pd_reconstruction_filter(sch, y_pd2, "A_PD2")


def _sallen_key_unity(sch, x, y, x_r, unit_pins, plus_pin, minus_pin, out_pin, in_net, out_net, ra, rb, ca, cb):
    """One unity-gain Sallen-Key low-pass section, standard non-inverting topology:
        in_net -> Ra -> n1 -> Rb -> "+"
        n1 -> Ca -> output (feedback cap)
        "+" -> Cb -> AGND
        output -> "-" directly (100% feedback -> unity gain)
        output = out_net
    `unit_pins`/`plus_pin`/`minus_pin`/`out_pin` select which op-amp unit/pins to use, so
    this one function serves both Sallen-Key sections in _mic_channel() below.
    """
    n1 = f"{out_net}_SKN"
    two_pin(sch, "Device", "R", "R", ra, x_r, y - GRID(6.35), in_net, n1, footprint=FOOTPRINT_R)
    plus_net = f"{out_net}_SKP"
    two_pin(sch, "Device", "R", "R", rb, x_r, y + GRID(6.35), n1, plus_net, footprint=FOOTPRINT_R)
    lbl(sch, x, y, unit_pins, plus_pin, plus_net)
    lbl(sch, x, y, unit_pins, out_pin, out_net)
    two_pin(sch, "Device", "C", "C", ca, x_r + GRID(12.7), y - GRID(6.35), n1, out_net, footprint=FOOTPRINT_C_SMALL)
    two_pin(sch, "Device", "C", "C", cb, x_r + GRID(12.7), y + GRID(6.35), plus_net, "AGND", footprint=FOOTPRINT_C_SMALL)
    lbl(sch, x, y, unit_pins, minus_pin, out_net)  # unity-gain follower feedback


def mic_channel(sch, y, name, desc, burn_front_end=True):
    """A_MIC / A_MIC2: difference receive (discrete 4R network, unit 1 of a quad) + two
    cascaded Sallen-Key sections (units 2, 3) = 4th-order 20 kHz Butterworth low-pass, all
    on ONE OPA4197xD -- "two Sallen-Key sections on the buffer already present" (spec
    Sec.6.4). See module docstring, topology 3, for why INA105 can't fill this role.

    REV B THREE-SIDED, TASK 2. The input is the stage's DAC net `{name}_DAC` on the +
    leg (R44 and its twin); the - leg (R46) goes to AGND. The coax side (BNC, 1k, BAT54S,
    10 ohm shell bond) is gone. Both mics share this function: mic 2 is placed by build()
    inside `sch.ref_window(MIC2_REF_WINDOW)`, in MISC1's row.

    20 kHz (AMD1 goal 1, the PI's figure). Equal-R Sallen-Key, Q = 0.5*sqrt(C1/C2) and
    f0 = 1/(2*pi*R*sqrt(C1*C2)), keeping the capacitors and re-solving R for f0 ~ 20 kHz:
      Section 1: C1 = 1.2nF, C2 = 1.0nF  ->  Q = 0.548;  R = 7.32k gives f0 = 19.85 kHz.
      Section 2: C1 = 1.5nF, C2 = 220pF  ->  Q = 1.306;  R = 14.0k gives f0 = 19.8  kHz.
    Both sections' Q stay at the Butterworth targets (0.5412, 1.3066) within 1.2 %. The
    cascade, evaluated numerically, is f-3dB = 19.93 kHz, 0.34 dB down at 15 kHz, with
    0.053 dB of passband peaking (at 9.4 kHz). The OPA4197 (10 MHz GBW, 20 V/us slew) has
    the margin: GBW is 500 x f0, and a 10 V peak at 20 kHz needs 1.26 V/us, 6 % of the
    slew rate. The resistors are 0.1 % thin film.

    GAIN. The 1k series resistor that sat ahead of the + leg left with the coax side. With R47
    still 11.0k the + leg's divider would be 11.0k / (10.0k + 11.0k) = 0.5238 and the stage gain
    2 x 0.5238 = 1.048, which puts a +-10 V DAC past the NI's +-10 V range (controller ruling,
    task 2 fix round 1). R47 and mic 2's R269 are therefore 10.0k 0.1 %: 10.0k / 20.0k = 1/2 and the
    stage gain is exactly 2 x 1/2 = 1.000 (within the four 0.1 % resistors' error).
    """
    if burn_front_end:
        burn_bnc_front_end(sch)
    dac_net = f"{name}_DAC"

    ref = sch.next_ref("U")
    pins1 = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4197IDR", X_MIC_DA, y, unit=1, footprint=FOOTPRINT_SOIC14)
    pins2 = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4197IDR", X_MIC_SK1, y, unit=2, footprint=FOOTPRINT_SOIC14)
    pins3 = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4197IDR", X_MIC_SK2, y, unit=3, footprint=FOOTPRINT_SOIC14)
    pins4 = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4197IDR", X_MIC_SPARE, y - GRID(15.24), unit=4, footprint=FOOTPRINT_SOIC14)
    pinsp = sch.place("Amplifier_Operational", "OPA4197xD", ref, "OPA4197IDR", X_MIC_DA, y - GRID(15.24), unit=5, footprint=FOOTPRINT_SOIC14)
    lbl(sch, X_MIC_DA, y - GRID(15.24), pinsp, "4", "+12V")
    lbl(sch, X_MIC_DA, y - GRID(15.24), pinsp, "11", "-12V")
    decouple(sch, X_MIC_DA - DECOUPLE_DX, y - GRID(15.24) - DECOUPLE_DY, "+12V")
    decouple(sch, X_MIC_DA - DECOUPLE_DX, y - GRID(15.24) + DECOUPLE_DY, "-12V")

    # -- Discrete unity-gain difference amplifier (unit 1): R1/R2 set the inverting side,
    # R3/R4 the non-inverting side; R1=R2=R3=R4 (0.1%, matched) gives unity gain and good
    # CMRR the same way INA105's own internal network does, just built from four discrete
    # precision resistors instead of one trimmed IC network (brief's OTHER allowed topology).
    node_minus = f"{name}_DAN"
    node_plus = f"{name}_DAP"
    da_out = f"{name}_DA"
    # REV B (Task 3, ECO row 4): the signal (clamp) side drives the "+" node (DAP) and the
    # shield side the "-" node (DAN). Rev A had them the other way round, which made A_MIC
    # -0.909 x the microphone (SPICE, phase +177 deg at 200 Hz); every other channel is
    # non-inverting. R44 and R46 keep their refs and swap only the far pad's net. Rev B
    # three-sided: R44's far pad is the DAC net and R46's is AGND (the - leg of a difference
    # receiver with nothing to reject); R47 is 10.0k, so the gain is 1.000 -- see the
    # docstring, GAIN.
    two_pin(sch, "Device", "R", "R", "10.0k 0.1%", X_MIC_DA_R, y - GRID(6.35), dac_net, node_plus, footprint=FOOTPRINT_R)
    two_pin(sch, "Device", "R", "R", "10.0k 0.1%", X_MIC_DA_R, y - GRID(19.05), node_minus, da_out, footprint=FOOTPRINT_R)
    two_pin(sch, "Device", "R", "R", "10.0k 0.1%", X_MIC_DA_R, y + GRID(6.35), "AGND", node_minus, footprint=FOOTPRINT_R)
    two_pin(sch, "Device", "R", "R", MIC_R47_VALUE, X_MIC_DA_R, y + GRID(19.05), node_plus, "AGND", footprint=FOOTPRINT_R)
    lbl(sch, X_MIC_DA, y, pins1, "2", node_minus)
    lbl(sch, X_MIC_DA, y, pins1, "3", node_plus)
    lbl(sch, X_MIC_DA, y, pins1, "1", da_out)

    # -- Sallen-Key sections 1 and 2 --
    sk1_out = f"{name}_S1"
    _sallen_key_unity(sch, X_MIC_SK1, y, X_MIC_SK1_R, pins2, "5", "6", "7", da_out, sk1_out, MIC_SK1_R, MIC_SK1_R, "1.2nF" + MIC_CAP_SUFFIX, "1.0nF" + MIC_CAP_SUFFIX)
    _sallen_key_unity(sch, X_MIC_SK2, y, X_MIC_SK2_R, pins3, "10", "9", "8", sk1_out, name, MIC_SK2_R, MIC_SK2_R, "1.5nF" + MIC_CAP_SUFFIX, "220pF" + MIC_CAP_SUFFIX)

    # -- Spare 4th channel: safely tied off (unity-gain follower, "+" defined to AGND) --
    spare_fb = f"{name}_SPARE_FB"
    lbl(sch, X_MIC_SPARE, y - GRID(15.24), pins4, "12", "AGND")
    lbl(sch, X_MIC_SPARE, y - GRID(15.24), pins4, "13", spare_fb)
    lbl(sch, X_MIC_SPARE, y - GRID(15.24), pins4, "14", spare_fb)


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------


def build() -> tuple[Sch, dict]:
    breakout_text = BREAKOUT_ROOT_SCH.read_text()
    breakout_root_uuid = find_root_uuid(breakout_text)
    instance_path = find_sheet_instance_path(breakout_text, breakout_root_uuid, ANALOG_FRONTEND_SHEETFILE)
    # PINNED IN FULL, not re-derived live -- the F1/F7 task, 2026-08-16.
    #
    # `ref_start` used to be recomputed here by reading every already-committed sibling
    # sheet at generation time. That is a latent renumbering bomb: the moment ANY sibling
    # gains a refdes above its old maximum, every counter this sheet seeds moves, and
    # regenerating this file for an unrelated one-line reason silently renumbers all of
    # its own parts -- and, transitively, everything downstream that seeded past THEM.
    #
    # It was not hypothetical by the time this was written. taskpc-digital.kicad_sch had
    # gained U69/R191/C149-C150 (the panel-instrumentation one-shot) and then U70-U73/
    # C151-C154 (finding F1's parallel buffer legs), and power.kicad_sch had gained D44
    # (finding F7's fan-branch diode). Running this generator UNMODIFIED against the
    # current siblings was confirmed to rewrite this sheet's whole refdes space.
    #
    # The values below are this sheet's own committed minima minus one (U16-U30, C34-C71, D23-D38, J19-J32, R27-R77).
    # Verified the way the whole family was: pin, regenerate, re-export the netlist and
    # confirm netlist-contract.json is byte-identical. Do NOT verify by diffing the
    # .kicad_sch -- several sheets were last written by KiCad rather than by their
    # generator, so the file reformats even when nothing electrical changes.
    ref_start = {"C": 33, "D": 22, "J": 18, "R": 26, "U": 15}

    sch = Sch(project="breakout", instance_path_prefix=instance_path, ref_start=ref_start)
    refs: dict = {}

    place_accesio_block(sch)
    for i, (_pin, name, desc) in enumerate(ACCESIO_MAP):
        accesio_channel(sch, Y0 + i * ROW_DY, name, desc)

    photodiode_channels(sch, Y0 + 6 * ROW_DY, Y0 + 7 * ROW_DY)
    mic_channel(sch, Y0 + 8 * ROW_DY, "A_MIC", "Microphone 1 (hub, via the DAC)")

    for i, (name, desc) in enumerate(PLAIN_BNC_MAP):
        plain_bnc_channel(sch, Y0 + (9 + i) * ROW_DY, name, desc)

    # Mic 2 takes MISC1's place in the contract (its NI channel, its comparator-free slot).
    # Its parts take refs from R266, C165, D50 and U77 up inside the window (the counters are
    # restored on exit), and what MISC1 would have consumed is burned right after, so MISC2
    # and MISC3 keep every ref they had. MISC2 and MISC3 move up into rows 13 and 14 and mic 2
    # sits in row 15: in MISC1's own row (13) the mic's decoupling pair (which sits half a
    # row above its row) lands on row 12's INA105 decouplers, label for label, and joins +12V
    # to AGND. Row 15 has nothing above it that reaches that far.
    with sch.ref_window(MIC2_REF_WINDOW):
        mic_channel(sch, Y0 + 15 * ROW_DY, "A_MIC2", "Microphone 2 (hub, via the DAC)", burn_front_end=False)
    sch.burn_refs(MISC1_BURN)

    for i, (name, desc) in enumerate(MISC_MAP):
        misc_channel(sch, Y0 + (13 + i) * ROW_DY, name, desc)

    with sch.ref_window(TASK5B_REF_START):
        _task5b_reconstruction(sch)
    with sch.ref_window(TASK5D_REF_START):
        _task5d_reconstruction(sch)

    for line_idx, line in enumerate([
        "Analog front end (Task 10a) -- 16 sources, every one received DIFFERENTIALLY.",
        "Consumes +12V/-12V/AGND (Task 7). Produces the 16 A_* nets below; Tasks 10b/10c/",
        "10d (NI fan-out, mux+Intan diff-amps, comparators) consume them by this same",
        "global-label name -- neither exists yet, but each net's own driving stage",
        "already puts 2 pins on it (SENSE=OUTPUT / filter R+C midpoint / SK follower",
        "feedback), so kicad-cli sch erc's isolated_pin_label check does not fire here",
        "even without a downstream load -- see check_breakout_analog_frontend_netlist.py",
        "and task-10a-report.md for the full ERC accounting.",
        "",
        "WHY DIFFERENTIAL (spec Sec.5.6): the rig sits in a Faraday cage sound booth.",
        "Sensors inside are battery powered so no mains conductor crosses the cage wall --",
        "only signal, through a BNC shield. Whether the bulkhead bonds that shield to the",
        "cage shell is UNDECIDED. If it does, circulating current in the shield (which is",
        "also the signal return) would add straight onto the signal through a plain AGND-",
        "referenced buffer. The shield cannot simply be lifted -- it IS the return path.",
        "So every front end senses centre against shield AT THE CONNECTOR and a difference",
        "amplifier turns the disturbance into common mode instead. This is what lets the",
        "bulkhead decision be made, or reversed, later, without touching this board.",
        "The six ACCESIO eye channels get the identical treatment against the ACCESIO's",
        "own AGND pins (bonded to board AGND through ~10R, same as a BNC shell) -- it sits",
        "on a separately-earthed eye-tracker PC, the same class of ground offset.",
    ]):
        sch.text(line, X_NOTE1, Y_NOTE1 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "Common front end, every one of the 16 sources: isolated BNC (or ACCESIO DB37",
        "pin) -> 1k series -> BAT54S clamp to +12V/-12V (protects the receiving op-amp's",
        "own supply rails) -> source-specific back half below.",
        "",
        "13 of 16 (6 ACCESIO eyes, ambient, accelerometer, joystick X/Y, misc x3): one",
        "INA105KU per channel -- TI's monolithic precision unity-gain difference",
        "amplifier (matched internal resistor network, REF pin lands the output on AGND",
        "regardless of what the shield/ACCESIO_AGND reference is doing). Named",
        "'INA134-class' in the brief; INA134 itself has no stock KiCad symbol and is an",
        "audio-specific part -- INA105 fills the identical topological role and is a",
        "real, current, hand-solderable TI part (same Value-substitution discipline as",
        "the mule's SN74LVC541APW-on-74LS541-symbol precedent, hardware/README.md).",
    ]):
        sch.text(line, X_NOTE2, Y_NOTE2 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "REV B (Task 3): the 6 ACCESIO INA105 channels (R225-R230, A_EYE_xx_INN) and, since",
        "Task 2, the 2 line-out taps (R274/R275, A_MISC2/3_AOG) have a 1k in the SHIELD leg",
        "too, matching the signal leg's 1k (R221/R222 for the taps): CMRR 34 dB -> 86 dB. MISC lower dividers 19.6k 0.1% (/2 = 0.4997,",
        "not 0.395). Mic: R44/R46 pad 2 swapped (non-inverting), R47 10.0k (11.0k with the removed 1k), C0G.",
        "D29/D30 BAV199 (gone, Task 2). Gain on every channel still wants a one-time bring-up calibration.",
    ]):
        sch.text(line, X_NOTE2, Y_NOTE2 + (13 + line_idx) * NOTE_DY)

    for line_idx, line in enumerate([
        "Photodiodes (A_PD1/A_PD2), REV B THREE-SIDED (AMD2 goal 5): the TIAs, U22 and the",
        "coax side are gone. The hub amplifies both photodiodes in the booth and the board's",
        "DAC drives A_PD1_DAC / A_PD2_DAC, which reach A_PD1 / A_PD2 through the DAC's",
        "reconstruction filter, since task 5c a unity-gain Sallen-Key around the NI buffer",
        "(U32C/U32D): R39/R41 10k, Ca C49/C51 1nF C0G to A_PDx_NI_BUF, R357/R358 15k, Cb C265/C266",
        "470pF C0G (19.0 kHz, Q 0.71). The hub's interpolator is ruling 174's 19-tap half-band.",
        "ACC, JOY_X, JOY_Y, AMB (task 5b item 5): a unity-gain Sallen-Key on U115 (OPA4192),",
        "10k/10k, 2.2nF/1nF C0G (10.7 kHz, Q 0.74), between <src>_DAC and the INA105's +In.",
        "",
        "Every *_DAC net on this sheet is driven by the booth-fiber sheet (plan Task 4).",
        "The eight inputs: A_MIC_DAC, A_MIC2_DAC, A_ACC_DAC, A_JOY_X_DAC, A_JOY_Y_DAC,",
        "A_PD1_DAC, A_PD2_DAC, A_AMB_DAC. Each is the only input to its stage, AGND-referenced.",
        "No clamp, series 1k or shield leg: no cable reaches these inputs.",
        "",
        "The six ACCESIO eye channels keep their 1k, BAT54S clamp and shield leg: that cable",
        "is still copper, from a separately-earthed PC.",
    ]):
        sch.text(line, X_NOTE3, Y_NOTE3 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "Microphones (A_MIC, A_MIC2): the DAC drives the difference receiver's + leg (R44 and",
        "its twin), the - leg (R46) is AGND. Two Sallen-Key sections follow, 4th-order",
        "Butterworth at the PI's 20 kHz (AMD1 goal 1): 7.32k/7.32k with 1.2nF/1.0nF C0G",
        "(Q 0.548) and 14.0k/14.0k with 1.5nF/220pF C0G (Q 1.306), 0.1 % thin film.",
        "f-3dB 19.9 kHz, passband peaking 0.05 dB, on the OPA4197 (10 MHz, 20 V/us).",
        "Gain 1.000: R47 is 10.0k (11.0k was sized for the 1k series resistor that is gone).",
        "Unit 4 of each quad is tied off. Mic 2 records at AI13 (J36 pin 26), not at the task PC.",
    ]):
        sch.text(line, X_NOTE4, Y_NOTE4 + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "REV B THREE-SIDED: MISC1 is removed (mic 2 takes its row and its NI channel). MISC2",
        "and MISC3 are now the internal line-out taps (AMD2 goal 3): MISC2 receives AO 1",
        "(right, after R222) and MISC3 AO 0 (left, after R221), each against AO_GND_TPC through",
        "R274/R275. R221/R222 and R274/R275 are 1k, so both legs match: /2 0.4997, /1 0.931.",
        "Their BNC side is gone. The /1//2 headers J30 and J32 and the INA105s are unchanged.",
        "",
    ]):
        sch.text(line, X_NOTE5, Y_NOTE5 - 6 * NOTE_DY + line_idx * NOTE_DY)

    for line_idx, line in enumerate([
        "Misc 1-3 (A_MISC1-3, spec Sec.6.1): board-wide analog convention is +-5V; misc",
        "inputs additionally accept +-10V via switchable /1//2 attenuation, on BOTH legs",
        "(fix round 1 -- task-10a-report.md: dividing the signal leg alone left half the",
        "shield disturbance uncancelled in /2 mode). Each leg (signal = clamp node,",
        "shield = shield node) gets its OWN matched pair of ALWAYS-PRESENT 10.0k 0.1%",
        "resistors forming a fixed /2 tap to AGND.",
        "",
        "FIX ROUND 2 (task-10b-report.md): both legs' own COMMON node (wired to the",
        "amplifier) is bridged by a physical shunt to EITHER the raw node (direct = /1)",
        "OR the /2 tap (/2) at assembly/field-reconfiguration time -- not a schematic-",
        "level electrical fact, so every header pin is wired to its own distinct net here",
        "and the bridge is left to the physical shunt. BOTH LEGS NOW SHARE ONE PHYSICAL",
        "Conn_02x03 HEADER, populated with a SINGLE 2-GANG SHORTING BLOCK -- replacing",
        "fix round 1's own two INDEPENDENT Conn_01x03 headers, which left it physically",
        "possible (not just against instructions) for the two legs to disagree: a real",
        "risk years from now when someone reconfigures a channel's range and forgets the",
        "second jumper, silently re-creating the exact half-cancelled-shield-disturbance",
        "defect fix round 1 closed out. NEVER populate this header with two independent",
        "1-gang shunts -- that reintroduces the identical defect on a 2-column footprint.",
        "",
        "FIX ROUND 3 (task-10b-report.md, this round): fix round 2's own PIN ASSIGNMENT",
        "assumed the wrong physical geometry for the real PinHeader_2x03_P2.54mm_Vertical",
        "footprint (row-paired, pin N adjacent to pin N+3) -- the real part is COLUMN-",
        "paired instead (confirmed via kicad-cli fp export svg + kicad_pcb.py's own",
        "footprint_pads()), which left NO shunt position on the real part achieving",
        "'both legs at the same tap'. Symbol changed to Conn_02x03_Odd_Even, pins now",
        "INTERLEAVED: column A (pins 1,3,5) = SIGNAL raw/div/mid, column B (pins 2,4,6) =",
        "SHIELD raw/div/mid. Bridge pins 1-3 + 2-4 for x1 (direct), pins 3-5 + 4-6 for x2",
        "(divider tap) -- STILL NEVER two independent 1-gang shunts.",
        "Both dividers sit BEFORE the amplifier: INA105's own linear common-mode range",
        "does not want a raw +-10V swing directly.",
    ]):
        sch.text(line, X_NOTE5, Y_NOTE5 + line_idx * NOTE_DY)

    return sch, refs


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "analog-frontend.kicad_sch"
    sch_path.write_text(sch.render(paper="A2"))
    write_project_stub(OUT.parent / "breakout.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
