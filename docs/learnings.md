# Lessons paid for in this repository

Each entry: what happened, what it cost, and what to do instead. Newest last.

## Routing the breakout board (rev B, task 11c, 2026-12-08)

**A rule can live in a test, not in the constraints.** Rev A's stage-12 test held the fan
pair to crossing the camera-sync lanes square (`CROSS_TOL_DEG`). The rule is the user's
decision of 2026-11-29, recorded only in the routing brief's "Closed during routing" list,
not in `constraints.md`. The first rev-B fan probe found a way that crossed the lanes at 45
degrees, and the probe had to be redesigned and run again. Before re-planning a stage, read
its rev-A acceptance test and trace every assertion to its source.

**Reordering does not route nets that cross, and negotiating did not either.** The clamp
ends (each input's pin, pulldown, series resistor and diode) cross one another on rev B.
Laid one at a time, every order tried left one to four of the 57 connections walled. The
group's failures-first retry (`group()`) re-runs the whole group, at about ten minutes a
round under load, and each retry walled a different set. PathFinder (`negotiate.py`, task
N3) had not converged after about 130 rounds and 5.5 hours. It also logs nothing while it
runs, so there was no contested-cell count to watch. Before running either on a crossing
group, count the crossings the placement forces: by comparing the order of the pins along
one end with the order of the series resistors and diodes along the other. Put a round
logger on `negotiate()` before a long run. The cure was the placement: see the next entry.

**Run the driver, not a harness and then the driver.** The search is deterministic, so a
scratch harness that mirrors `route()` costs a full second run once it passes. On a loaded
machine (load average about 300 on 2026-12-08) that is hours. Use the harness only to try
one piece in isolation. Then run `route_breakout.py route N` itself: a failed run leaves its
partial result in `build/`.

## Placement decides what crosses (rev B, task 11d, 2026-12-09)

**Forced crossings are a placement defect, not a routing problem.** Rev B's 19 input
clamps (series resistors `R5` to `R23`, diodes `D4` to `D22`) stood in the order of `J3`'s
pins, which pass 3 had placed them beside, while their nets run on to the input buffers'
pins (`U5` to `U7`) in another order. On the placed board that was 56 pairs of series
resistors and 52 pairs of diodes in the reverse order of the pins they serve. Three routers
failed on those nets: the engine's own sequential order and its failures-first retries,
KiCadRoutingTools (task 11), and 5.5 hours of `negotiate()` (task 11c). The user's ruling
(2026-12-09, controller ruling R21) was to reorder the parts, not to route harder.

What to do instead: when placing a repeated, ordered group (the parts of N identical
channels between two pin rows), put the parts in the order of the pins they serve along
the row, and leave the one unavoidable reorder to the end where layers are offered (here
`J3`'s escape field, where In2.Cu is). Check it before routing:
`check_breakout_placement.py` check 8 (`ORDERED_GROUPS`, `INPUT_CHAINS`) fails any two
parts of a declared group, or two inputs' chains, whose straight segments cross, and
`gen_breakout_pcb.order_groups()` and `place_chain()` put the groups in order. A new board's
repeated groups belong in `ORDERED_GROUPS` before its first route.

**One axis is not enough; check the whole chain in 2-D** (task 11d, ruling 111). The first
reorder put each clamp row in pin order along x, and the check (then 1-D) passed. The clamp
trial still walled 7 to 9 of the 57 connections. Two causes, both invisible to a 1-D order:
the inputs' pulldowns (`R239` to `R257`), a group nobody had declared, stood scrambled round
the buffers' pin rows; and the diodes stood at depths from y 10.75 to 25.75, so straight
segments to their pins crossed while their x order held. Check 8 now draws each part's straight
segment to the pin it serves, and each input's whole chain (pin, pulldown, diode, series
resistor), and fails any two that cross. `place_chain()` lays each stage out as one row in
pin order, so the chains cannot cross. When a channel has several parts, declare every one of
them and the order its net passes through them, before placing.

## Two parallel tracks on F.Cu and B.Cu are a wall (rev B, task 11d, 2026-12-09)

**Two nets run side by side, one on each outer layer, wall everything that has to cross
them on a two-layer search.** Ruling 112 sent stage 7's two frame clamps round the input
rows' south, and the engine laid them along y 38.0 from x 71.5 to 148.7, one on F.Cu and one
on B.Cu, just south of the buffers' courtyards. Every net between the buffers and `J7` has
to cross there, and task 11b's J7 probe, which had laid 23 of 23, lost its first two legs.
Keeping the pair on one layer (B.Cu, ruling 112's second clause, `s07.chain_strip()`) gave
23 of 23 on stages 2 to 7. Before routing a long net across a field that later stages must
cross, decide which layer the crossings will use and keep the long net off it. After
re-routing an early stage, re-run the probes of the stages that cross its copper: the
partial judge cannot see a wall, because it checks only what has been laid. Nor does it
hold the plane-neck floor: the same re-route's layer changes then necked +3V3's In2.Cu
finger to 1.9 mm with the partial judge at exit 0, and only `test_stage_02_planes` caught
it (ruling 112's third clause). Check necks with that test after every re-route.

## A leg's source must not hold its own goal (rev B, task 11d, 2026-12-09)

**A search from all of a net's copper (`Copper(net)`) to one of its pads "succeeds" with
nothing laid when a fixed piece already sits on that pad.** Stage 11's rev-B rewrite joined
each input to its pair's pins from `own(net)`, and the pairs' fixed in-body stubs (`Pair`)
touch those pins, so every pair leg logged "ok" in a second and the stage ended with 68 nets
in pieces. Rev A had guarded this with `terms()`: each piece its own terminal, a fixed
piece entered only at its exit. Stage 11's rewrite (parked on `breakout-rev-b-11d-wip`
until stage 11 lands) now joins pieces (`join()`: `_groups()` for the pieces, `Pair.exits`
for the fixed ones) and fails a leg that leaves the count of pieces unchanged. When a rewrite drops a helper that looks like bookkeeping, find out what it
guarded before deleting it; and check a stage's legs by its pieces, not by its log.


## DRC on copper applied over a built board names the wrong items (rev B, task 11g, 2026-12-10)

**`board_io apply` seeds KiCad's uuid generator, so copper applied onto a board it has
already built gets the same uuids as that board's own items, and KiCad's DRC report then
names the wrong ones.** Checking stage 11's restored LED-branch fan-out, applied onto the
stage-10 board, gave six errors on stage 4's `EVT_D13_NI` and `EVT_D11_NI` tracks at x 43 to
68, "inside" `H10`'s keep-out at (84, 166). The board held 330 repeated uuids, and the
errors were the fan-out's own items, reported under the uuids they shared. Apply every
stage's route file and the new copper onto the placed board in one call, as the driver's
build does (0 repeated uuids). Then the report is true, and at `U10` it named the real
fault: rev A's east turns short to `C153`'s DGND pad and to stage 6's `BARCODE_BUF` on
B.Cu. Before trusting a DRC item's name, count the board's repeated uuids.

## The pin and channel map is part of placement order (rev B, task 11h, 2026-12-10)

**Which buffer channel carries which signal decides whether a pair's outputs can reach
their LEDs without crossing, as much as where the parts stand.** With the '541 channels in
event order, U8's north half served the optocoupler south of the one its south half served.
No placement or fan-out could fix that, and the corridor trial walled 4 to 7 of 17 in every
order. Channels that share an enable are interchangeable, so reorder them in the schematic
(ruling 117) and hold the result with a crossing check on the local links (check 8's
`EVENT_LINKS`, with a negative control). Score only local links. A straight line to a
connector whose pin order is fixed crosses everything and says nothing about routability:
gate those with a probe instead.

## A track doubled along its own net is dangling, wherever its ends are (rev B, task 11j, 2026-12-10)

**KiCad reports a track that runs along another track of its own net as track_dangling,
even when both of its ends lie on that track's centre line.** On ruling 119's board, two
stage-10 legs left stage 7's diagonal comparator runs, which lie 0.035 mm off the 0.05 mm
grid, and ran back along them to vias beside them. DRC gave 2 track_dangling. Moving the
legs' ends onto the centre line, the obvious fix, left the same 2 errors. Dropping the
doubled pieces cleared them (`s10.undouble()`, ruling 120), because their vias already
stood inside the earlier tracks. Stage 11's `undouble()` had recorded the same behaviour
for its own fixed copper. When DRC calls a track dangling and its ends look connected,
check whether it lies along copper of its own net before moving its ends.

## A distance between tracks must know about crossing (rev B, task 11m, 2026-12-12)

**The least of the four end-to-segment distances is not the distance between two segments:
where they cross, it reads millimetres and the answer is 0.** The tests' `_seg_seg()` took
that shortcut because "DRC holds that two nets never cross". But it also judged ways held for
a later stage, which are not copper, so DRC never saw them. The fan pair's held way crossed
two of stage 7's tracks 6 mm and more from every end, and its test passed for two tasks
(ruling 127). Test a distance helper on a crossing first. When a helper leaves a case to
another check, list who calls it, and ask whether that check sees every caller's input.

## A pressed prepreg is as thick as its neighbours' copper lets it be (rev B, task 11m, 2026-12-12)

**A fab's stack-up table gives each prepreg's thickness for one inner copper ratio, and a board
with bare signal layers between solid planes does not have that ratio.** PCBWay's six-layer
build gives 0.161 mm between L3 and L4 at 50 % copper. Its figures are the raw ply less 35 um
for the bare part of each 1 oz face, so two nearly bare faces leave about 0.127 mm. Derive a
crosstalk limit from the pressed gap, and ask the fab for it with the order (ruling 122).

## A measure in steps reads the step, not the value (rev B, task 11m, 2026-12-12)

**The judge's neck is the first 0.1 mm erosion step that splits a plane, so "2.0" means over
1.9 and up to 2.0.** A check on the 2.0 mm floor written as "greater than" failed a plane that
has exactly 2.0, and "at least" would pass one that has 1.91. Measure once more just inside
the limit (1.99 mm, the erosion's own error) and decide on that (ruling 126).

## An erosion that counts pieces cannot see what it erodes away (rev B, task 11m fix round 1, 2026-12-12)

**A neck check that erodes a plane and counts the pieces left passes a strip, a finger or a
lobe that vanishes whole.** Nothing is left to count, so the judge called a 1.0 mm strip
">12 mm" wide. The three controls all pinched a plane between two big halves, the one shape
the method sees. Ask what the copper feeds instead: erode, grow back, and test whether each
pad and via still meets the plane (ruling 126). The same round found a coupling table for
0.25 mm tracks used for 1.0 mm ones. For any check built on a table or a count, write the
control that steps outside what it was made for: wider, thinner, or gone.

## A reserved way must be the way the next stage will lay (rev B, task 11n, 2026-12-12)

**An escape probe that asks for less than the next stage lays passes pads that have no way.**
Stage 11's probe took a track at the net's class width to a via anywhere, one pad at a time.
Stage 12 lays 0.4 mm on a rail, to a via that must stand in its own plane's fill, for all 485
pads together, and found five with none. Give both stages one function for the way, plan all of
them at once, and run that plan as the earlier stage's last check (ruling 133).

## Reservations should move, and so should copper (rev B, task 11n, 2026-12-12)

**Holding every later way for good walls the stage that holds them, and trying a group's
connections in other orders only changes which one is walled.** Two changes closed 143 nets in
one run where a day of re-ordering had not. A held way is planned again round a connection that
needs its room, and the connection is refused only if a pad would lose its way. A connection
with no way crosses other runs at a price, takes them up, and they are laid again (ruling 133).

## A router that frees a net's own copper lets its holes meet (rev B, task 11n, 2026-12-12)

**Same-net copper is no obstacle to the engine, so two pads of one net each took a via at
nearly the same spot, 0.05 mm apart, which no drill can make.** The clearance model is per pair
of nets and says nothing here. Keep hole-to-hole distance as a rule of its own, for a net
against itself too. The same round: a part with two pads of one number (a regulator and its
tab) was looked up by number, so both pads' ways started on one pad and the other got none.

## Count against a bound where it is spent (rev B, task 11n fix round 1, 2026-12-13)

Stage 11's rip-up loop had a limit on rips, and its docstring said a run stops there. The
limit was read only after an item failed. Two items that each succeed by ripping up the other
never fail, so the loop never read it: a stub pair was still running after 5000 lays. Check a
bound at the line that uses it up, and test it with the case that never fails.

## A control that expects nothing must also be shown to see something (rev B, task 11n fix round 1, 2026-12-13)

The N-13 test at `U11` laid a track on pad 14 and expected no DRC item. Its net was written in
the test, and ruling 117 had moved that net to pin 12. DRC named the shorted track by the
pad's net, the reader matched the written one, and the result was empty with or without the
rule under test. Read nets from the placed pads, and for each "no violation" control remove
the rule and assert that the violation appears.

## Find a neck by taking vias away, then hold one box (rev B, task 11o, 2026-12-13)

**All eight plane necks of the look-ahead came from a freely placed via, and none needed an
exception.** Delete each via near a neck in turn, refill, and measure again: the one that
matters shows at once. Keep it out of a box and plan again, and do it for all the necks
together at the end: the first box tried at `U72` moved the via 0.6 mm and made a worse neck
in the other plane. Only then ask for an exception.

## "NOT CHECKED" hides both answers (rev B, task 11o, 2026-12-13)

Two checks had been waived since rev A as unsettled. Measured at last, one passes with a
bound that can be proved, and the other fails by 0.3 mm. A waiver that says "the judge cannot
tell" should name what would let it, so someone builds that before the board is finished.
A check on resistance that has only a lower bound can fail a board and never pass one; the
flow on cells wholly inside the copper is the upper bound, and needs no library.

## A filter for a region copy must grow with the checks it filters (rev B, task 11o, 2026-12-13)

**Five of the judge's waiver tests had been failing on PLACEMENT, not on the waivers they test.**
Their board is a region copy: every pad of an unlisted net is stripped. The judge sets aside
the placement findings that stripping causes, but only for the sections that existed when the
filter was written. Rev B added placement section 8, which reads the board's pad nets, and its
79 findings on the stripped board made the gate fail. The tests still failed, but on the wrong
thing. When a check that reads nets is added, find every mode that strips nets and give it a
case, and a control that lists one of the stripped nets.

## A probe written for one placement can touch parts on the next (rev B, task 11o, 2026-12-13)

N-10's reach probe ran a stub from its via to `R122` down the LED resistors' column. On rev A
that was open board. On rev B the stub passed through `R124`'s pad and clipped `R126`'s by
0.01 mm, so the test expected 1 resistor reached and the judge found 2, with KiCad joining a
third. Aim a probe at the pads read from the placed board, take the route round the parts
beside them, and assert that KiCad joins no other pad.

## An exporter's layer list goes stale when the board gains layers (rev B, task 13, 2026-12-13)

The board went from four copper layers to six on 2026-12-12. The fab exporter still plotted a
fixed list of four, and its test asserted "four copper layers", so it would have sent PCBWay a
six-layer board with In3 and In4 missing, and every check would have passed. A list of what to
plot is a copy of the board's layer table. Read the board's layers and refuse any copper layer
you do not plot, and keep a control that adds a seventh layer and expects a refusal.

## A part's figures come from the sheet for the part you order (rev B, task 13, 2026-12-13)

F4's hold at 35 °C was interpolated from rev A's 1206L110-C entry, whose older sheet has a
23 °C derating column. The BOMs order 1206L110THYR, and its 2022 sheet has columns at 20 and
40 °C, which gives 0.965 A rather than 0.973 A. The headline ratings were identical, so the
test passed while grading the wrong document. Read the sheet for the part number on the BOM,
not the schematic Value, and test the written figure against the table it came from.

## The judge's imports run under KiCad's Python 3.9 (rev B, J19 move, 2026-12-13)

`check_breakout_placement.py` gained `import tomllib` so that it could read J19's depth from the
TOML. Its own check, the generator and pytest all passed under anaconda's Python 3.12. Stage 11
then crashed after 12 s: its plane helper runs `judge_layout.py` in KiCad's bundled 3.9, which
has no `tomllib`, and the judge imports the placement check. Before a module that
`judge_layout.py` or `plane_necks.py` imports takes a new import or syntax, run
`import judge_layout` once in KiCad's Python (`/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3`).
The same read also broke 34 of `test_route_breakout.py`'s tests. They drive the generator on a
copy of the tree that `make_tree()` lists file by file, and the TOML was not in that list. A
new file the generator reads goes into `make_tree()` in the same commit.

## Two quads one row apart collide at their decouplers (rev B three-sided, task 2, 2026-12-13)

Mic 2 was to take MISC1's row, 13. A mic's OPA4197 puts its power unit and decoupling pair half a
row above its row, at the same x as the INA105 decouplers of the row above. Row 12's INA105 had
its decoupler's AGND pin at (80.01, 293.37), and mic 2's +12V decoupler pin landed on it:
`+12V` and `AGND` merged under one name, and ERC said nothing, because a label on a pin is a
legal net. The netlist showed `R46` on `+12V`. After any change that moves a block on a sheet,
scan the rendered labels for one coordinate with two net names
(`check_breakout_analog_ni_netlist._check_no_coordinate_collisions` does it for its sheet), and
diff every surviving pin's net against the previous contract: the diff was 42 lines, all intended.

## A checker that already fails hides everything after it (rev B three-sided, task 2, 2026-12-13)

`check_taskpc_digital_netlist.py` had failed on every netlist since ruling 117 (9ebabac) permuted
the '541 channels and its "same local channel position" assertion went stale. It stops at its
first failure, so the Connector 0 and line-out checks, which this task edits, were never reached.
Run each checker against the baseline netlist before editing it, and expect a failure there to
be someone else's until proven otherwise.

## A second part named "GPIOn" breaks a check that keyed on the name (rev B three-sided, task 4, 2026-12-16)

`test_netlist.py` found the sync module's header by its pin functions alone: kicad-cli writes
"{pin name}_{pin number}", and only the header had pins named `GPIOn`, so `^GPIO\d+_\d+$` meant
"the module". The booth-fiber RP2354A names its pins `GPIOn` too. Its +5V_FIB-fed fiber drivers and
its DAC81404s' FAULT line then read as hazards on module pins, and the rail check asked for
voltages for every MCU-side net. The fix sets the MCU aside by its own core-regulator pins
(`VREG_*`), not by its ref. A check that identifies a part by a pin name holds only while no
other symbol shares the name: when a sheet adds a microcontroller, an FPGA or a second header,
grep the checks for the pin-name patterns they key on. Two smaller costs of the same task:
`Sch.text()` refuses a newline (one call per line), and the pin functions of a symbol with
stacked supply pins arrive as `DVDD_6`, `DVDD_23`, so a test matching a pin's function must strip
the `_<number>` suffix.

## A second instance of a part breaks a check that found "the" part (rev B three-sided, task 5, 2026-12-16)

Task 5 adds a second MCP2221A (the Juicer's status UART), a second LM339 (the reward enable) and
more AO3400A, HFBR and 43 ohm parts. `check_breakout_control_usb_i2c_netlist.py` found its USB-I2C
bridge as "the one MCP2221A", and `check_breakout_comparators_netlist.py` expected two LM339s, so
both failed on a correct netlist; the fix finds each by what it is wired to (the bridge is the
MCP2221A whose URx is not on `JUICER_STATUS`) and adds a control with a third instance. A check
that names a value to find a part holds only while the board has one: when a task places a part
the board already has, grep every checker and test for that value. Two smaller costs: KiCad's
`Connector:USB_B` makes GND a `power_out` pin, so with a `#PWR` symbol on the same net ERC reports
pin_to_pin; a receptacle with every pin passive (`wl-sync:USB_B_Receptacle`) is the fix. And
`check_*_netlist.py` read `/tmp/breakout.net` when given no argument, so a stale file there makes
every checker "fail" on a correct board: pass `hardware/breakout/breakout.net`.

## A hold made of time is not a level guard (rev B three-sided, task 5 fix round 1, 2026-12-16)

Task 5's reward enable kept the LED dark below the comparator's working supply with an RC on a
MOSFET's gate: it held for ramps of 10 ms or less, on a 30 mV margin to VGS(th) at 25 C. Review
rejected it: a rail that stalls at 1.5 V, or a hot junction (VGS(th) toward 0.45 V), lets the RC
recharge and the LED light with nothing wrong in the netlist, and the simulation passed because it
only tried the ramps the design assumed and counted failure against a floor, not the rail's valid
level. The fix is a guard that depends on levels: a load switch whose ON is a divider from +5V,
sunk by open-collector comparators and by a supervisor valid from 0.7 V, so the LED is statically
level-held at every level of every rail. Statically is the word: fix round 2's review found the
dynamic hole, a falling +5V on which the comparator leaves its common-mode range up to 50 us
before the supervisor's propagation delay ends, so for that long no part is specified to sink;
a release-only filter (slow rise, sink-fast fall) closes it without delaying the kill. A level
guard built from parts with delays is level-held only between their delays, so a simulation of
it must carry those delays as state. Two lessons: simulate stalls
and slow ramps, not only the ramps the design was sized for, and count failure against the level
the downstream part needs; and a darkness bound comes from the source's maximum output (the
brightest LED into the best fiber), not its minimum, which is the bound for a link that works. Two
smaller costs: KiCad's `TPS22917DBV` (the TPS22918's pinout) types QOD open collector, and QOD is tied to
VOUT's power output, so a custom symbol types it passive rather than join two drivers; and a stock library the project has
never used (`Power_Protection`) must be added to `hardware/breakout/sym-lib-table`, or ERC warns
`lib_symbol_issues`.

## An ESD array's VBUS pin is a diode path from every line (rev B three-sided, task 5 fix round 2, 2026-12-16)

Fix round 1 put a USBLC6-2SC6 on J61 as ST's Figure 13 draws it, VBUS pin on the connector's VBUS.
That VBUS also drove the gate of U99's reset stage. The array is rail to rail: each I/O pin reaches
the VBUS pin through a steering diode. With the cable out, U99's D+ pull-up (1.5k to 3.3 V) lifted
STATUS_VBUS to 2.17 V or more through I/O1's upper diode, over the reset FET's 1.45 V maximum
threshold, so U99 never re-entered reset and drove the host's VBUS. The check had excused the
part as "150 nA of leakage", which is its reverse current, not its forward path. When a net is
sensed as a level, list every part on it and ask what each can source, forward-biased as well
as reverse. The fix keeps the array on D+ and D- with its VBUS pin on +3V3_FIB (DS4260 2.2, "the
pin VBUS to VCC") and gives STATUS_VBUS its own Transil to ground; the test now fails on any
steering diode from a line into STATUS_VBUS.

## A reverse-polarity PFET's body diode carries a load short (rev B three-sided, task 6, 2026-12-16)

Q9, an AO3401A, protects +5V_FIB from a reversed supply: drain toward the fuse, source on the
rail, gate to ground. Its steady state is easy (27 mW at 0.54 A). The case that sizes it is a
short on the rail it protects: the source falls to 0 V, so VGS is 0 and the channel is off, and
the whole fault current flows in the body diode until the fuse trips. A 1206 PPTC guarantees only
0.1 s at 8 A, and near its trip current takes seconds: 8 to 10 W for 0.1 s, or 2 W for 2.6 s,
against a SOT-23's 3 to 4 W single-pulse rating at 0.1 s and a 2 A body-diode rating. Check a
series protection FET's body diode against the fuse's whole time-current curve, not the channel
against the load. The same PFET, once on, conducts both ways: with the supply gone the protected
rail back-feeds every sibling branch on the inlet (here +5V, through F4 and D3), which changes the
rail's fall slew; a Schottky like D3 does neither.

## `export $(grep ... file | xargs)` prints the environment when the file is missing (rev B three-sided, task 6, 2026-12-16)

With no arguments `export` lists every exported variable, values included. A secrets loader
written as `export $(grep -v '^#' ~/.config/x.env | xargs)` therefore prints the whole
environment, API keys among them, whenever the file is absent or empty. Load keys with the
tool's own loader, or test the file first and never pipe `export` output into a log.


## Removing a series drop re-sizes everything that was sized against it (rev B three-sided, task 6 fix, 2026-12-19)

Replacing D3, +5V's Schottky, with a PFET looked like a power-path change: one part, a better
supply window. But the optocoupler LED resistors on +5V had been sized (finding F1) against the
0.38-0.45 V D3 dropped. Without it, 249 R gives 15.5 mA best case, over the ACSL's 15 mA absolute
maximum, and R179's 237 R 16.3 mA; the rail's top rose from 4.72 to 5.10 V, which moved the
pull-up windows, the reward enable's simulation envelope and its kill time. Before removing a
drop, list every figure derived from the rail's window (grep its old bounds) and re-derive each,
and let the tests compute the drop from the parts in the path rather than carry it as a number.

## A checker's default input in /tmp can fail on a file nothing keeps current (rev B three-sided, task 6 fix, 2026-12-19)

`check_footprint_geometry.py` read `/tmp/breakout.net` when run without an argument. A copy from
an earlier session lacked parts added since, so the checker failed, and the failure was reported
as the board's, while the same checker passed on `hardware/breakout/breakout.net`. A default
input should be the repository's own artifact; when two runs of one checker disagree, compare
their inputs before their logic.

## Derive a gate's threshold from the load it gates, not from a neighbour's range (rev B three-sided, task 6 fix, 2026-12-19)

The reward enable's +5V_FIB level was set at 4.75 V, the bottom of the fiber receivers' supply
range, because they share the rail. The enable gates only the reward LED, so that level bound
nothing the enable controls; it pushed the trip window up until a standard 5.0 V +-2 % supply
could no longer clear it, and the first answer was to tighten the supply to +-1 %. Re-deriving
the level from the gated load (the LED's 60 mA, reached at 4.65 V with a 39 ohm resistor) let
the trip move down 107 mV with two resistor values already on the board. When a threshold
constrains a supply, ask which load it protects, and keep each other part's range as its own,
separately stated, requirement.

## A filter in a signal path inherits every timing promise the path makes (rev B three-sided, task 5b, 2026-12-19)

The hub channels' reconstruction filters looked like a passband question: ACC is about 10 Hz and
the joystick 200 Hz, so a corner near 1 kHz would have suppressed the DAC's images by a wide
margin. But the same path carries the -5.0 V sentinel, which must reach -4.90 V at the NI within
the gate's 5 ms, and a POR already spends 4.58 ms of that. A 1 kHz Sallen-Key needs about 1.2 ms
to settle into the 39 mV margin; the 10.7 kHz one needs 46 us. Before choosing a filter's corner,
list every contract the filtered signal carries (latency, sentinel levels, DC accuracy) and let a
test compute each one from the netlist's own R and C values, not from the design note's corner.

## Page numbers in a datasheet's text extraction are not always its printed pages (rev B three-sided, task 5b, 2026-12-19)

In the RP2350 datasheet the printed page is one less than the PDF page (the cover is unnumbered),
while TI's datasheets print the PDF page number. A citation copied from a text extraction carried
the wrong one. Count form feeds to get the PDF page, read the footer to get the printed one, and
when they differ, write both ("PDF p.713 / printed 712").

## KiCad ERC wants a PWR_FLAG on a supply node behind an inductor (rev B three-sided, task 5b, 2026-12-19)

The AFBR parts' VCC sits behind Figure 2's 1 uH, on a net that only passives drive, so ERC
reported power_pin_not_driven on each one even though the rail itself is flagged. A power_in
pin's net needs its own flag once anything in series separates it from the flagged rail. Place
`power_flag()` on the filtered node in the generator, and do not leave it to a waiver.

## Images start at the slowest rate in the chain, and the interpolator is part of the filter (rev B three-sided, task 5b fix round 1, 2026-12-19)

The hub DACs update at 100 kS/s, so the first image analysis put images at n x 100 kHz +- f and
the ZOH's sinc against them. But the samples arrive in 50 kS/s frames, and the 2x step from 50 to
100 kS/s is firmware: images of the frame content sit at m x 50 kHz +- f, and the odd ones are
removed only by that interpolator. Sample repetition leaves the photodiodes 35.6 dB down, under
the 40 dB target; linear interpolation reaches it only once the second pole moved from 10k to 15k.
Even the review missed one image: it took 60 kHz as the worst for PD, but with the 10k pole
70 kHz (50 + 20 kHz, folding to the passband's 10 kHz edge) was about 6.1 dB worse: 39.08 dB
nominal against 45.22. Model images from the rate the data is born at. Put every rate change,
firmware included, in the model as a stated obligation. Then let the test sweep every image, not
the one you expect.

## A check that asserts a shortfall entrenches it (rev B three-sided, task 5b fix round 1, 2026-12-19)

`test_fib_spares_fitted` first asserted that fitting every spare put F6 under its 1.5x floor, to
keep a note accurate. It kept the note true, but it also made the shortfall the specified
behaviour. The fix cost one resistor value: the spare ST transmitter carries an edge line, not the
reward, so it needs AV02-0176EN p.15's 43 mA design point, not the 60 mA rows. 59 ohm gives
44 mA and F6 1.51x. When a check finds a floor missed, write the check to require the floor, and
size the part for the job it actually does.

## Read a flipped footprint off pcbnew, not off the geometry (rev B three-sided, task 7, 2026-12-19)

Underside placement had to match pcbnew's own `Flip`, and three things about it were not what
the geometry suggests. First, a text's flipped angle depends on the flip direction once the
text is not at angle 0. Top/bottom (KiCad 10's default) stores `180 - a` with its justification
kept; left/right is the same flip plus a half turn, and that turn sets the text upright (180
more, justification turned). The first rule, read off a left/right flip, was wrong for every
angled text. Second, `GetCourtyard(...).BBox()` is the outline grown by the line width, 0.045 mm
wider than the corners. Third, an `fp_arc` keeps its sense by swapping its start and end. A
test against angle-0 texts alone would not have seen the first. So compare the stored children
and pcbnew's in-memory reading together. Use a synthetic footprint for what the real parts lack
(tests/hardware/test_underside_mount.py).

## Two rows of connectors do not shorten the edge (rev B three-sided, task 8, 2026-12-19)

The plan's hope was that putting the MDR68s under the board would let them overlap the
top-side BNCs and the DB37, and so shorten the rack edge. A search over orders and sides with a
holes-only rule (no hole within the hole-to-hole clearance of another) found 375.5 mm, and 442.7
mm in the order the grounds allow. Neither is buildable. The best came from a BNC standing over
an underside MDR68's boardlock. Three things stop it, and the hole rule sees none of them.
First, a top part and an underside part share one edge datum (M-9), so their through-hole
fields share the same 2 to 16 mm of board. Second, a through-hole tail does not stop at the
board: an MDR68's tails are 3.40 mm below its seating plane (MH 3700-0121-01), so through 1.6
mm they stand 1.8 mm out of the other face, under the other side's body. Third, on the panel,
an underside MDR68's opening and jacksocket holes sit at the height of a top BNC window's
lower margin, 3.7 mm below the board's top. With the tails kept from under the other side's
body, the same search gave 467.9 to 485.0 mm. With the panel's web added, an MDR68-to-BNC
adjacency is 43.5 mm, against 39.3 on the board alone. A second row relieves the panel's height,
not the board's edge. The edge came down only by moving connectors to a fourth side. Check
any "overlap them on the other side" layout against the other side's bodies and the panel,
not just the holes.

## A passband budget counts every block between the data and the pin (rev B three-sided, task 5c, 2026-12-19)

Task 5b stated the photodiodes' droop at 10 kHz as the board filter's, −3.12 dB at the slow
corner. The PI's waveform also passes the firmware's 2x interpolator and the DAC's hold, and the
linear interpolator alone drooped 0.87 dB at 10 kHz, the hold 0.14: the path was −4.13 dB. The
check that now enforces "within 1 dB" (`_check_pd_flatness`) multiplies interpolator, hold and
filter across the whole band at every tolerance corner, the same product the image check already
used. If the rejection check models a block, the passband check must model it too. A second
lesson from the same task: once the interpolator was sharp, every channel's worst image moved to
the DAC's own 100 kHz family, which no interpolator reaches; past that point only the analog
filter buys rejection, so size the interpolator to where it stops mattering (19 taps here), not
longer.

## List a split's crossings by propagation, not from the rulings you remember (rev B three-sided, task 8 fix round 1, 2026-12-19)

The first issue of ruling 166 (d) listed the corridor's crossings from the earlier rulings
and from what the new geometry obviously added. The review found three nets it missed: `+12V`
to `U2` (in G-11's list since rev A, but carried by rev B's checker as a foreign seed pad, not
a crossing), `+5V_FIB` to `U82`'s analog VCC (flagged open in a checker comment by Task 4), and
the PD edge to `J2`, whose crossing moved when ruling 160 moved its driver to the Pi side. A
short propagation finds all of them: give each part the region of its ground pins, or else the
region most of its nets' other parts are in, read the straddlers pin by pin, and list every
net with pins in two regions. It also found four nets that cross only because a fuse or a
diode was assumed on the wrong side, which a ruling then fixes by naming each small part's side.
Run the propagation whenever a driver, a connector or a region moves, and rule each net it
returns, rather than diffing against the last list. A second lesson from the same review: an
edge's ground rule written "islands ignored" contradicted the split it was meant to describe.
State such a rule as the sequence of regions the edge actually passes through, islands
included, so a test can read it.

## A shared firmware filter inherits every channel's latency target (rev B three-sided, task 5c fix round 1, 2026-12-19)

The half-band that flattened the photodiodes was first written as the obligation for all eight hub
channels. On the joysticks its 90 us group delay, and the 180 us a step takes to settle through
it, broke wl-xhub's 100 us sample-to-DAC target, which lives in another repository's design
(§5.3), not in this one's TOML. The review caught it; no check here did. Before making a
processing step common to channels, list each channel's latency and flatness targets, including
the ones other repositories own, and give each channel the cheapest step that meets its own.
`_check_joystick_latency` now sums the budget, term by term, and its control is the half-band
on the joysticks.

## A margin left at the floor binds every later task on that rail (rev B three-sided, task 5d, 2026-12-19)

Task 5b sized the spare fiber positions so that, all fitted, F6 held 1.510x against its 1.5x
floor, and the controller ruled a spare must fit without a re-budget. Task 5d's third DAC adds
8.44 mA to +5V_FIB and leaves that case at 1.490x: a ruling made against a 0.7 % margin had
quietly become a limit on every later load on the branch, and the brief for the next task did
not say so. When a check passes by less than a few percent, record the headroom left in
milliamps next to the figure, and read it before adding anything to that rail. Two smaller
lessons from the same task: the brief called A_MISC2/A_MISC3 "spare inputs" when they were the
task PC's line-out taps, which one read of their nets showed (read a net's ends before reusing
it); and the wl-xhub commit named in the brief predated the frame change it was cited for (cite
the commit whose text you read, here 8028b95, not the one you were given).
Fix round 1 resolved it by moving the third DAC's DVDD to the other branch (+5V, F4 1.581x ->
1.560x), which costs nothing the review could find, because DVDD has no sequencing requirement
and the gate already isolates an unpowered DAC's outputs. Before adding a part to a rail at its
floor, ask whether any of its supply pins can come from a rail with headroom. And split a check
that asserts both "the recorded figures" and "the floor": the review could not tell a stale
number from a broken floor while one strict-xfail test held both.

## Read a QFN's pin map before promising it straddles a line (rev B three-sided, task 9, 2026-12-19)

Ruling 166 (d) said the DACs' control lines "do not cross the split on a trace": each DAC81404
would straddle x = 232 with its digital pins on `DGND`. The datasheet's pin table lists eleven
digital pins, which reads as "one side". The package drawing does not: three of them (DVDD,
FAULT, RST) sit on the top edge between two analog pins, with the analog thermal pad between
them and the bottom row, so no line puts all eleven on one side, and three nets cross at the
package (ruling 179 (b)). Before ruling that a part straddles a line, place it on the line and
list each pad's side from the footprint, not from the pin table's grouping.
`STRADDLERS` now holds the per-pin map (`_dac81404`), so the check reads the same thing.

Two cheaper lessons from the same task. Turning a whole group (the optocouplers, their LED
column and the driver pairs) a half turn about the line it serves kept every event link's
order without re-deriving one position: when a side moves, turn the group, don't re-place it.
And the generator's label pass, not the courtyard pass, was where most of the new board's
failures were. A fixed text position copied with its group lands on whatever the new
neighbours are. Drop the fixed position and let the free-spot search choose, and fix it only
where the search has nowhere to go.

## A rail the domain table does not seed is still a rail (rev B three-sided, task 9 fix round 1, 2026-12-19)

`owner_of` took "is this net a supply?" from `SEED_DOMAIN`, the table that gives each region its
seed nets. The fiber sheet's `+3V3_FIB`, `+5V_FIB` and `+1V1_FIB` are not seeds (their parts'
region follows from their grounds), so the placer read them as signals and dealt every
decoupler on them to the first IC on the net: fourteen to the MCU, twelve to one fiber
transmitter, and none to any converter. The placement check passed, because it checks
regions, order and crossings, not decoupling. Two lessons. Do not reuse a table built for
one question (which region seeds a domain) to answer another (which nets are rails). And a
placement that passes every structural check can still put a bypass capacitor 150 mm from
its pin: check it directly, pin to cap, with a stated distance
(`test_every_converter_supply_pin_is_decoupled`).

Fix round 2 added a third lesson. A decoupler is measured by its loop, not by its distance:
the DACs' DVDD caps were ruled "near" at 6.6 mm on the DGND side, but they returned to DGND
while the pin's own ground (pin 29 beside it, and the exposed pad) is AGND, so each loop
closed through NT1. When a supply pin sits across a split, decouple it to the ground pin
beside it, on its own side, and make the check require that return, not only the distance.

## A datasheet's single-channel rate is not its aggregate (rev B three-sided, task 5e, 2026-12-19)

The 2026-08-13 design sized the recording NI by the PXIe-6353's "1.25 MS/s" and the rev B work then
ran 18 inputs at 60 kS/s (1.08 MS/s). The spec's p.9 gives 1.25 MS/s for a single channel and
**1.00 MS/s** multichannel aggregate; the settling (p.10) needs 1 µs a conversion on top. Nothing
caught it for four months because no test held the card's limit: the rate was an input to the
image check, never checked against the card. When a part has a "maximum rate", read the line
for the case you use (multichannel, all channels), and put its limit in the TOML with a test that
multiplies it out against the netlist (`test_recording_ni_rate_fits_the_aggregate`, ruling 180).
A second, smaller lesson: when a rate changes, a control built on one folded frequency (the 70 kHz
image) can stop firing or fold out of band; re-derive controls, do not copy their strings.


## A geometry flip turns a filter into a blindfold (rev B three-sided, task 10, 2026-12-19)

The judge's G-10 looked for split crossings at `0 <= y < INTAN_LINE_Y`: on rev B the split ran
from the rack edge to the Intan island, so the filter was right. The fiber board turned the
floorplan over (the Intan island at the rack edge, the split below it), the constant moved from
120 to 70, and the filter silently came to mean "only the Intan island's own side", where no
G-11 net crosses. G-10 saw no crossing in the corridor at all, so its prohibitions (a foreign
net, a second crossing, a crossing outside the corridor) could never fire there; no test failed,
because the controls were still written in rev B's coordinates and did not build. Re-cutting
the negative controls for the new geometry is what exposed it: the G-10 controls "passed" with
"nothing crosses x = 232". Two lessons. A region bound written as an inequality on one constant
encodes which side the region is on, and a re-placement can flip that without touching the
constant's name: derive such extents from the region table (`SPLIT_Y` from `REGIONS["AGND"]`).
And a negative-control suite written in absolute coordinates protects nothing after a
re-placement until every case is rebuilt and seen to fail for the stated reason; budget that
re-cut as its own task (here 99 cases, most of a day), and treat a control that "passes" as a
finding about the check, not about the case. The same re-cut found B-13-ALL double-judging
B-13's pads once both read `STRADDLER_LINE`, and two decouplers past K-35's 5 mm on the placed
board (C131, C142), which no placement check measures.


## Anchoring one part can re-deal its peers (rev B three-sided, task 10 fix round 1, 2026-12-20)

To bring C131 within K-35's 5 mm of U60, it was anchored in the generator. The rebuilt board
then had C132, U61's capacitor, 16 mm from U61. A capacitor with no owner by name is dealt to
an IC by its index in the list of its peers (same sheet, value and nets), and that list leaves
out anchored parts. Taking C131 out moved C132 down one place, so the deal gave it to U60. One
fix exposed the next fault, and no test caught it. The reviewer's K-35 metric did, because it
measures every optocoupler pair and not just the one being moved. Two lessons. When you anchor
a part that pass 3 used to place, name an owner for each peer that follows it in the deal, or
check them. And after any placement change, diff every part's position against the board
before (17 parts moved here, not 2), then measure the rule across the whole board, not only at
the part you changed. `check_breakout_placement.py` check 9 now does that for K-35.

Fix round 2 (2026-12-19) paid for it again, from the other side. Round 1's C142 anchor had
carried C138, U63's own output capacitor, from 4.2 mm to 7.0 mm, and nothing measured it. Then,
moving decouplers back inside a 5 mm bound, anchoring C181 beside U78 moved 57 parts and left two
others of U78's ring past 5 mm. An anchor is placed before pass 3, so pass 3 re-deals and
re-flows round it: an anchor changes the ownership and the positions of its neighbours, not
only its own. Where the neighbours must not move, put the part down AFTER pass 3 instead
(`SETTLE` in the generator: C181 and C176 changed places and nothing else moved). Where an
anchor is right, re-measure every capacitor's owner distance after it, which check 10 now does
on every build: the generator will not write a board with a decoupler past its bound.

Fix round 3 (2026-12-19): a nearest-pad metric can be met by the wrong pad. Check 10 first
measured a capacitor's nearer pad to its owner. C138 sits across U63's ISO_5V and ISO_5V_RTN
pins; round 2 moved it so its RTN pad was 4.18 mm from pin 6 and the check passed, while its
ISO_5V pad had gone from 7.2 to 9.3 mm from pin 4. The measure chose the easy pad. A bound on a
part with two jobs has to name which pad does which job: check 10 now measures each rail pad
against the pin on its own net and holds the farther one. When you write a distance check, ask
which pad an improvement on the metric could come from without improving the circuit.

## A paren scanner that ignores strings fails silently (rev B three-sided, task 5f, 2026-12-20)

`kicad_sch._find_balanced` counted every parenthesis, quoted or not. KiCad 10.0.5's stock
TPS65131RGE has a Description that ends `1950mA typ),), 2.7-5.5V`; the scan closed the symbol
one paren early, the flattened sheet loaded as empty, and ERC reported no violations. wl-xhub
found it (Task 12, from its asks file) and worked round it by drawing the part from its own
library. The failure is silent twice over: the sheet is wrong and the tool that should say so
reports a clean pass on nothing. `kicad_pcb._find_balanced` had been string-aware since the
board generator; the schematic one was never brought level. Both now skip from `"` to the next
unescaped `"`, honouring `\"` and `\\`. `tests/hardware/test_kicad_sch_balanced.py` holds the
cases and runs the old algorithm on them as the control.

Two things from checking that the fix changed no sheet. The child generators mint fresh UUIDs
on every run, so a regenerated sheet is never byte-identical to the committed one; compare
with UUIDs masked (identical here), and compare the netlist contract and ERC body, which are
(identical). And do not run `kicad-cli sch upgrade` on the sheets before comparing: the
committed sheets are the generator's own output (`generator "wl-sync-gen"`, version 20231120),
and an upgrade rewrites every one of them. When a copy of a scanner exists in two files, grep
for its twin when you fix one.

## One placed board, whoever runs the generator (rev B three-sided, task 11a fix round 1, 2026-12-20)

A reviewer reported that `python3 hardware/gen/gen_breakout_pcb.py` under the anaconda python3
gave sha 1bc3caf7... against d8bead67... under KiCad's python, with the decoupler anchors
(C10, C16, C131, C134) apparently dropped. From this tree it does not reproduce: the anaconda
3.13.9, the framework 3.13.12, /usr/bin's 3.9.6 and KiCad's 3.9.13, with four different
PYTHONHASHSEEDs, all write d8bead67... for the same commit. 1bc3caf7... is the byte-for-byte
sha of an older board (task 10's round-1 baseline, built 2026-12-19 19:21), so the board the
reviewer hashed was a stale file or a stale checkout, not a different interpreter's output.
The generator reads only the standard library, the schematic's netlist, the contract and the
lock-up SVG. What can differ between two people's runs is the netlist: `hardware/breakout/
breakout.net` is gitignored, so the default `--net` is whatever someone last exported (the
generator refuses one that disagrees with `netlist-contract.json` on components or nets, but
not one from an older commit that happens to agree). Before blaming an interpreter, hash the
file you think you built, check its mtime, and run with `--net` from a fresh export.
The generator now writes its files as UTF-8 with "\n" whatever the locale, and
`test_placement_is_the_same_board_under_another_interpreter` builds with KiCad's python and a
fixed hash seed and compares the bytes.

## A part that meets its own bound can still wall in its neighbour (rev B three-sided, task 11, 2026-12-20)

Ruling 181 (i) anchored C131 to bring U60's barcode supply pair within K-35's 5 mm, and check 9
passed. The anchor put C131's NI_5V pad 0.775 mm beyond the outer end of U60 pin 14, the pin
beside the pair. That pin carries EVT_STROBE_NI. N-13 keeps a panel-side net 0.6 mm from every
other net on the outer layers, so one 0.2 mm track out of that pin needs 1.4 mm. Pin 14 had no
legal way out at all: no track, and no site for J2's via on its line. Stage 4's router found
this as a 0.0 s failure, after stages 2 and 3 had already been routed on that placement. The
fix was 0.8 mm of placement (the user's decision, 181 (i) amended), and stages 2 and 3 were
routed again. The check measured what the anchor was for (the capacitor to its pins) and
nothing about what the anchor stood in front of. When you place a part beside a fine-pitch
pin that can be left only one way, measure that way out at the pin's own net clearance, not
the board's. Check 11 of `check_breakout_placement.py` (`escape_room_misses`) now does this
for every straddler's SMD pins. Its control puts C131 back and is caught.

## A rule kept because it costs nothing stops being free when the board moves (rev B three-sided, task 11 stage 4, 2026-12-20)

Three failures in J45's escapes, each found only after a run, came from something carried
over from rev B unexamined.
- **A guard outlived its reason.** Rev B's In2.Cu lanes from J45's NI_5V pins protected a
  thermal on a plane that ruling 122 had since moved to In4.Cu. The code said the lane stayed
  "because it costs them nothing". On the fiber board it walled two escapes in. When you port a
  constraint, check that its reason still holds, not just that it once did no harm.
- **Pin order is not geometry.** R1d's escape order, "by pin number", ran from the far side
  toward the side line on rev B. On the fiber board J45 is on B.Cu, mirrored, so the same
  numbers run the other way. A tuned order is a statement about the geometry it was tuned on.
- **The prune and KiCad disagreed about a T.** A join that retraced part of its own escape left
  a segment wholly inside another. Its free end lay inside the longer one, so the prune
  counted it joined, and KiCad's DRC counted it dangling. The prune now drops such segments.

Also: a sweep of orders on the search alone (no judge, about a minute each) found in three
tries what four one-at-a-time stage runs had not found.

## A hand-planned piece written in a part's old frame routes cleanly and shorts (rev B three-sided, task 11 stage 5, 2026-12-20)

Stage 5's `fixed()` tied U3's pin 4 into pad 9 with a track laid "along pin 4's own line" from
the pin's east end. That was right while U3's pin rows ran north-south. Task 11 turned U3, and
the same arithmetic laid the tie across pins 1 to 3, shorting ISO_P12 to INTAN_GND. The search
treats fixed copper as given and routed around it, so the driver reported success. Only the
judge's DRC saw the short. A fixed piece computed from pad positions must assert the
orientation it was planned for, and say which way it leaves the pad. The tie now checks which
way pin 4's pad is long and goes due north when the rows run east-west.

The tie had also, by accident, blocked a channel east of U3. Once the tie was fixed, the
channel opened and a later join took it, round U3's east side, walling in pins 5 to 8. A
fixed piece that is wrong can still be holding up the search's choices. When you correct one,
run the search alone again before spending a stage run on it.

The same turn broke both P-6 negative controls without failing them for the right reason. Each
laid a probe track at a fixed offset from a pad. On the turned parts, each probe now crossed
own-net copper: an ISO_P15_FILT run under U3, and U4.1's plane via. The built board carried
each probe on that net, so the control found nothing foreign. A control placed by offset
needs re-checking whenever the part it probes is turned.

## Saving a board can change what net its copper is on (rev B three-sided, task 11 fix round 1, 2026-12-20)

`pcbnew.SaveBoard` runs `BuildConnectivity`. Copper that reaches its own net only through a
zone, or does not reach it at all, takes the net of the pads in its cluster. The replay writes
each item's net, and the saved file can still hold another. Nothing compared the two. A probe
written as BARCODE_HB_LED was saved as ISO_P15_FILT, and the P-6 controls passed without
testing anything. Once an item has been renamed, DRC sees it on the wrong net: a short reads as
a same-net overlap. The judge's own test boards already guarded against this
(`test_judge_layout.py`'s ADDED check), and the driver did not. The build now reads the saved
copper back and refuses any segment or via whose net is not its route file's.

## The escape probe cannot leave a 0.4 mm QFN (rev B three-sided, task 11 batch 2, 2026-12-20)

Stage 6's first run with `BARCODE_MCU` routed reported 33 of `U78`'s pads walled off. None of
them was walled by stage 6. Probed on the board as stages 2 to 5 left it, no `U78` pad reached
a via site by the shared probe's F.Cu stub, even with the cost limit raised from 5 to 8; the
hand-planned escape from pin 36 shows the pin can leave. Before reading a probe failure as a
wall the stage built, probe the same pads on the board without the stage's copper.

Corrected in fix round 1: a part that fails both times is a probe that cannot measure it, not
a part to skip. A 0.2 mm track on a 0.4 mm pitch pad has exactly 0.2 mm to each neighbour,
legal, but the grid holds every clearance 0.01 mm wider, so its search cannot take the first
step out of any such pad. Skipping `U78` hid a real wall: the first cut's escape via stood on
pin 34's row and walled pins 33 to 35. Fix the probe (`escape.fanout`: the first step laid
exactly, the grid search after it), check it on the bare board (every signal pad escapes),
and test it with a control that must fail. Each probe result has to be a measurement; a
result that is the same on every board is not one. The same holds for a rail pad narrower
than its rail's track (`U78`'s 0.2 mm pads, N-6's 0.4 mm): probe it at its own width
(`escape.probe_width`), or it reads walled on every board.

The search also hopped layers where nothing asked it to. With F.Cu priced at 5 x and vias at
3, the three nets crossing `J8`-`J12`'s pin-1 row (B.Cu) and `BARCODE_CAM`'s B.Cu run took
four vias each, dropping back to B.Cu for 2 mm between them. Pricing F.Cu at 3 x and a via at
8 mm let each cross both on F.Cu with one via.

## Check the placement's keep-outs before planning a crossing on a ruled layer (rev B three-sided, task 11 batch 2b, 2026-12-20)

Ruling 179 (k) and B-24 put J45's trio on L3 up to and across the AGND/DGND split (rulings 176
(c) to (e) and 179 (j) put J59's shell and A_ACC_CAM on L1, not L3), and G-9's text allows L3
and L4 there. The placed board's `agnd_dgnd_gap` keep-out forbids
tracks and vias on In1 to In4 along the whole split from the Intan band down, so none of
the trio's ruled crossing could exist. The scratch checker found it only when a hand-planned piece hit
it. Before planning any crossing, list the keep-outs and their layers on the placed board
and check each ruled layer against them; a ruling's layer is a request, the keep-out is the
placement.

Three smaller ones from the same stage:

- The engine's grid does not read the .kicad_dru's custom exceptions. U11's east row carries
  N-13 panel nets at 0.6 mm, and the .kicad_dru excepts U11's own pads
  (`memberOfFootprint('U11')`); the grid applies the 0.6 mm and no pad of the row can step
  off it. A pad that cannot leave at any length on the bare board is a model gap, not a wall.
- A fixed via that only marks where the engine should start dangles when the engine joins
  the copper on the via's own layer (DRC `via_dangling`). Lay the via only where something
  needs the layer change; let the engine start from the track's end.
- A crossing that turns into a diagonal near the split can cross it off its row: the
  button's L6 diagonal crossed x = 232 at y 85.95, not 85.4, and G-10's "between, within
  1.5 mm" no longer held. Keep each crossing straight across the split.

## A guard that nothing calls, and a total that hides which parts count (rev B three-sided, task 11 stage 07 fix round 1, 2026-12-20)

Stage 7's `arrangement()` held the parts its hand-planned pieces were drawn against, and no code
called it, so it guarded nothing; its tests passed because nothing ran it. Call the guard
from the function whose output it protects (`fixed()`), and give it a control that moves a
part and expects `fixed()` to fail.

P-16's thermal-via count read 9 for Q10, at the floor, and the report attributed all nine to
the wrong stage. Six of the nine were stage 7's and three were stage 3's; stage 7's other three
stood 0.1 mm outside the L1 pour's edge and joined nothing. A count that meets its floor says
nothing about which items make it up. When a total is the evidence, list the items it counts,
and write a control that removes one stage's items and expects the total to fall by exactly
that many.

## Reserve a later net's way out, and check S-8 before a driver run (rev B three-sided, task 11 stage 08, 2026-12-20)

Stage 8 routes 86 nets through one dense block: three DACs, three switches, two filter ICs and
twelve receivers. Most of its probes failed the same way. A net routed early walled the pad
of a net routed later in the same stage: U89's photodiode output pin, U115's filter outputs,
U24's pin 3 and its capacitor, the eye legs' 1k pads. The end-of-stage escape probe only
names later stages' pads, and a net of the stage itself that cannot leave its pad simply
fails. The fix that held was the probe's own tool: reserve each such pad's way out
(`escape.ways`, an F.Cu stub to a via site) while the earlier nets are laid. Each late net
then keeps out of every way but its own. A reservation round only the join between two
pads (U24.3 to its capacitor) is not enough; the pair needs its way out to the rest of its
net.

The -12V plane is a tree of 3 to 4.6 mm rows, and S-8 floors every neck at 2.0 mm. One via
of another net mid-row cuts a row under the floor. Two vias near opposite edges at the same x
do it too, which a ban on the middle band alone does not prevent. Keep other nets' vias to
one edge of each narrow row. Then run the judge's S-8 (`plane_necks.s8`) on a search-only
probe before spending a driver run: the first driver run cost one because S-8 was read only
on the built board.

The second driver run cost one more for the same reason one level up. S-8 judges each
plane contact by contact, and it passed. Stage 2's own test reads each plane's whole-pour
neck, and it failed: two fences of vias, one across a wide -12V column and one across the
+12V strip between two -12V rows, each left a dead-end piece of plane on 1.9 mm. Both
readings come from `plane_necks.measure()`. A probe check should read every acceptance an
earlier stage will re-run on the new board, not only the stage's own DUE list.

## A passive-only node has no IC of its own, and a text is bigger than its part (rev B three-sided, task 11c, 2026-12-21)

Six Sallen-Key nodes ran 42 to 116 mm across the board (A_MIC2_SKN 116 mm), and no check saw
it. Pass 3's owner rule 4 sends a part to "the IC on its least-shared signal net". A filter's
feedback capacitor sits between its node, which no IC touches, and the op-amp's output, which
every downstream buffer touches. Rule 4 therefore picks the lowest-numbered IC on the output
net, a load tens of millimetres away, never the op-amp that drives it. The input resistor
likewise went to the DAC switch on its other net. Any part whose other pad is on a node of
passives only is exposed to the same hazard; it is a known hazard of rule 4, not fixed there.
Changing rule 4 for all parts re-flowed 29 to 37 others. The fix was a hand-placed table
after pass 3, when nothing else moves, held by check 12 (a passive-only node within 17 mm,
the board's other local nodes' spread rounded up), whose control puts the old places back
and names the eight nets (the six, and the audio ADC's two input nodes).

The blocks fitted, courtyard to courtyard, at the first try. Their reference texts took most
of the work. A four-character text reserves 3.6 x 1.2 mm, larger than the 0603 it names, and
the generator keeps every text off every courtyard and every other text. Dense hand layouts
left no text place for the part in the middle, and the texts of neighbours already standing
had nowhere else to go. A beam search that placed texts after the parts failed at the last
step, and so did backtracking over 33 texts. What worked: lay the parts out with a text line
planned between rows (a row of 0603s at a 3.2 mm pitch, a 1.2 mm text line, the next row),
then solve every text in the area at once as an integer program. Each text takes exactly one
of its candidate places, no grid cell holds two texts, and moving a neighbour's text costs
more than any other choice. HiGHS (scipy.optimize.milp) solved the 33-text area in minutes;
fixing all but a few texts at a known solution re-solves a corner in seconds. Plan a dense
block with a place for every text before measuring a single trace.

The generator's text rule knows courtyards and texts, not silk. A pin-1 mark stands outside its
part's courtyard, so a text can satisfy the rule and still lie on the mark. The placement check
passed; the judge's DRC gate failed it, after five stages had been routed on that placement.
Run `kicad-cli pcb drc` on the placed board and compare its counts with the last placement's
before routing anything on it (2026-12-23).

## "Any commodity part" still needs one real order code (rev B three-sided, task 5g, 2026-12-23)

The board's 22 nF C0G 0603 capacitors (C220, C221) were left generic as "a stocked commodity (Murata
GRM1885C1H223J class)". Task 5g reused the part for C149. On 2026-12-23 DigiKey returned no result for that number,
nor for the TDK and KEMET numbers tried: the row named a part nobody had looked up. All three parts became 0805. The KEMET
0805 number that two web searches gave as stocked had none on the live page; TDK's and Murata's had thousands. **Before a value goes into a generic row, find one order code in stock for its dielectric,
package and tolerance together, on the distributor's live page.** If there is none, change the value or the package while it is still cheap.

## Text on a schematic is part of the design, and no netlist check reads it (rev B three-sided, task 5g, 2026-12-23)

The reward path's netlist matched its simulation pin by pin, while five of the notes drawn beside it were wrong. The lit
timer read 33 to 49 ms (it is 362 to 552), the step timer 0.2 s (1.94 to 2.96), the release 43 ms (19 at the shortest), and
a broken dial wire was said to give more doses (it gives fewer; a grounded one gives more). The author had typed the three
figures while writing the generator, with no calculation behind them. Every check passed, and a person at the bench would have
trusted the sheet. **Never type a derived figure into a note: format it from the model or the parameter file, and have a
test read it back from the committed sheet,** with a control that puts a wrong figure in. Statements of direction ("more",
"fewer") need the same care. KiCad does not keep the order of text lines in the file, so keep each fact on one line.

## A new number can collide with one that was retired between two reviews (rev B three-sided, task 5h, 2026-12-23)

Task 5h numbered a diode D54, the next free number in the netlist. A fix round in Task 5 had used D54 and retired it a
day later, so no netlist on the main line ever held it; only comments said so. The test that lists retired numbers did not
have it either. **Before minting a number, search the generators and tests for it as text, not only the netlist,** and when a
number is retired, add it to the test's list in the same commit.

## A part can move because its net changed, not its place in the list (rev B three-sided, task 11d, 2026-12-23)

The automatic placer puts each small part beside the IC it serves, found from its nets. When the reward circuit was
redrawn, five parts nobody had touched (C29, R24, C150, R191, R340) were about to move: two sat on a net that now ends
elsewhere, and three lost a neighbour that had pushed them where they were. A guard that compares each neighbour with the place the
hand table was planned against stopped the build and named them. **After a netlist change, compare every part's place
with the last board's, not only the parts the change names,** and hold by table what must not move.

A new check earns its place on its first run: check 15 (timing nodes off the button's wires) failed the first complete
layout, where the second lit timer's bleed resistor stood 3 mm from the button's capacitor. By eye it had looked fine.

**Measure a clearance copper to copper, not pad centre to pad centre.** The same check first passed a film capacitor whose
7.4 mm pad stood 1.08 mm from the button's wire, because the centres were 5.5 mm apart. A review found it. And a part that
is soldered by hand needs room for the iron beyond each pad, which no courtyard says: that is a check of its own.

The committed board must be written by the routing driver, also when it has no copper yet
(`route_breakout.py build --through 0`). The generator with `--force` writes the same placement but not
`routes/built.json`, and the driver then refuses every build as a hand edit.

## Give parallel runs lanes, in the order they leave (rev B three-sided, task 11d stage 08, 2026-12-23)

Six eye inputs had to run up to 79 mm within 1.6 mm of one return. A corridor round the return and a routing order did not
do it: whichever nets went first spread over the corridor, and two or three of the six could not get in, whatever the order. It looked
like a wall and was not one. **Before trying more orders, write down where each run joins the bundle and where it leaves,
and give each a lane so that none crosses another.** One net that crosses in every order goes on the other layer. Then fix the lanes and
let the engine make only the ends. Offsets start from the via, not the track: a lane 0.5 mm off a return is walled by that
return's first via.

**Measure the pair the rule names.** The old check read the 1 mm legs at the receivers and passed while the runs went
their own ways. A check whose bound is met exactly, everywhere, at the first try deserves a look at what it measures.

**After each stage, measure the short joins the later ones still owe.** A clean judge and an escape probe with no pad walled off
both passed a board on which a 3 mm feedback joint had only an 84 mm way left on its layer. This was the second stage
running to do it. Compare every close same-net pad pair before and after the stage.

## A stage that passes alone can still leave the next one no way (rev B three-sided, task 11d stage 09, 2026-12-24)

Several full layouts of the analog distribution closed with every net routed, the escape probe
clean and the judge passing. Each time but the last, laying stage 12's 317 rail and ground vias
**all together** on the result showed something the pad-by-pad probe had not: a pad walled in
(`U36` pin 11, then `U20` pin 1), a supply pour cut to 1.81 mm once two far-apart gaps were both
used, a capacitor whose pocket of ground plane had only 1.65 mm exits. A pour with two ways round
passes until the later stage's vias close the other one. Before a stage is accepted, lay the next
plane stage's vias on it in one go and run the plane check on that board, not on the stage's own.

Two smaller lessons from the same day. A limit given as a number of millimetres hid the worst
node: a noise figure worked out per net from the netlist (`hardware/gen/route/quiet_nodes.py`)
put it at 2.3 steps, where a hand list of "sensitive" nets had said 1.8. (It read L4 alone: see the next section.) And `numpy`'s complex
matrix inverse hung for good in a background job on a machine with every core busy, though the
same call took milliseconds in the foreground; small systems are now solved in plain Python.

## A noise check that reads one layer says nothing about the others (rev B three-sided, task 11d fix round 1, 2026-12-24)

Stage 9 opened L4 to analog tracks, so its noise check read L4 against L3 and reported "worst node 0.38 steps". The same
copper had 13 steps on an audio input and 10 on a photodiode node, from tracks beside them on L1 and L3. No test said so,
because the question had been "what does the new layer add?" and the answer was given as the stage's figure.

- **Name the scope with the figure,** and compute the total: every layer, vias and pads too, summed over all aggressors.
  A limit per pair lets two neighbours at 1.3 steps each pass a limit of 2.
- **Write a control for each kind of copper the check must see** (via, plated pad, same layer, two aggressors). Four of ours
  returned nothing on the first try.
- **An exception goes on a list with its present figure,** not under a looser limit. Otherwise each later stage takes the
  limit as its own allowance.

A scratch file named `M2.json` overwrote `m2.json`: this disk ignores case. The board then lacked one net, and DRC did not
show it, since its list of open connections stops at 499. The judge's connectivity check did.

## A changed part value is a changed placement (rev B three-sided, task 5i, 2026-12-24)

The placed board holds each part's value as text, so 442k to 953k on one resistor changed the hash that every route file is
locked to, and `build` told us to route all eight stages again. No pad had moved. `route_breakout.py relock OLD_PLACED` now
proves that (the two placed boards may differ only in Value text) and replays the same copper. **Copy
`build/route/placed/breakout.kicad_pcb` before you change a value:** any `build` overwrites it, and `relock` needs it.
**New parts can go in the same way** (`relock OLD_PLACED --added`, task 5j): the old parts must stand where they stood, and each new
pad, and each old pad that changed its net, must clear all routed copper by the rules. Two things made that possible: the generator emits the new
footprints last, so no earlier uuid moves, and the places were searched against the routed board, not the placed one.

**A spare gate that gets a job keeps its copper** (task 5k). The loop on a spare op-amp or converter output is the same loop when the part is
used; only its net's name changes. `relock --added` renames a net if every pad of it goes to one new net, and refuses anything less.
Take such a net out of the stage's `COMPLETE`: it has new pads now.
Every other pad that changes its net, and every new pad inside another net's pour, must be listed in `hardware/breakout/relock-listed.json`.

**Hand-laid way points skip the search's clearance check.** A via moved by hand to satisfy one rule landed on another signal's inner
track. Only the design rule check saw it. Run `kicad-cli pcb drc` (10 s) after every hand change, before the judge (over a minute).

**A waiting rule hides a loss.** The judge calls a requirement PENDING while a net it needs is incomplete, and exits 0, so another
net's lost crossing passed unseen. Give the judge the nets that are known to be late, and let it fail on any other. A test that reads the waiting line guards only those who run
the tests.

**Before adding two repositories' delays, list the terms each one holds.** Our first figure for the pulse counted the hub's conversion,
which the hub's own figure already held.

**Lay the supply pins first.** Signals laid round a small chip shut in three supply pads that had looked free. A check that reads only the
finished nets passes such a board, so probe every open pad before and after.

**A sheet edit can change the schematic path of parts you did not touch.** For a part with several gates, KiCad's netlist export takes one gate's
uuid as the part's, and which one changes with any edit of the sheet. Four footprints differed in their `(path ...)` line only. It has
no geometry, so `relock` leaves it out and says so. Compare placed boards by reference and net name.

**Regenerating a sheet can rewrite all of it.** The generator gives new uuids and another order, a diff of 18,000 lines for
three. For a text change, edit the committed sheet and check it equals the generated one with uuids and order left out.

**A pulse limit belongs to both ends.** Our button's pulse was sized against the old pump's 1 ms; the new one needs 3 ms, and
about one press in four would have come up short, with no error. When the other side of an interface is redesigned, run
its new figures against ours before either is ordered.

## A claim about a sweep is only as wide as what the sweep left out (rev B three-sided, task 5i, 2026-12-24)

"No pair is newly wrong" was true of the 8,121 pairs we ran, and those were only faults that show nothing alone. Eight pairs outside
them give doses with nobody pressing. Write the filter into the sentence, and run the worst outcome alone (here "never stops")
over **all** pairs: one press and a look a minute later is so cheap that 60,238 pairs, eight draws each, take minutes.

**Test a counter on the healthy case first.** The function that says how many doses were allowed counted the latch's own edge at
power-up as a press, so every figure of that scenario was one press too low, for two tasks. One healthy press had to count as one.

**A half that runs "in some draws" hides a cause.** The eight ran in half the draws, which looked like a corner of the timers. It was
the state after power-up: after one long dark they run in every draw.

## One bad site must not stop every test (rev B three-sided, task 11e, 2026-12-25)

One part placed after the judge's tests were written stood under one planted track. The script that made all 172 test boards
stopped there, so 118 tests had no board, and for two days nothing proved that the judge catches anything. Make each case's board on
its own, report the one that failed, and ask the board for a free spot instead of typing one.

**A planted track can cross a foreign pad and keep its own net,** so a check of the net alone missed five of them. Test
each track and via against every pad's shape, and let a case that wants the contact say so.

**Words that the healthy board prints too prove nothing.** Seven controls looked for text (a part's name, a limit) that the base
board's evidence also held. Assert that the text is there with the fault and absent without it.

**The region copy's filter fell behind again.** Placement checks 10, 14 and 15 now read pad nets, and the judge set aside
only what checks 2, 4 and 8 find, so every `--nets` run failed PLACEMENT. The list it printed stopped at 40 findings, which hid
one of the three: count all of them before you say what a gate fails on. The judge now gives the stripped pads their nets back
and runs the checks again, and that run is the verdict of every check but 2: what is then gone was the stripping's, and what is
still there, or shows only then, is a fault.

**Fix the filter for every check, not for the ones that failed.** The first repair covered 10, 14 and 15 alone and called them
"the checks that read nets". Checks 4, 8, 9, 11 and 12 read them too: 8 still raised false alarms when a ground was listed, and
8, 11 and 12 said nothing about real faults. A clean copy is one control; a copy with a fault for each check is the other.

**A distance taken over any shared net measures the ground.** P-5 took the nearest pads of a capacitor and its regulator on any
net they share. Both have a ground pad, so a capacitor turned round, its rail pad 9.57 mm from the pin it serves, passed a
6.0 mm limit at 5.43 mm, and the control that proved the check quoted the ground pad. Name the pad and the pin. Measured that
way, one part (`R1`) turned out to be over the limit, and is now a listed exception.

## A test's own process pool is not counted by the runner that made room for it (2026-12-26)

`labrun -j 4 -- pytest -n 4` reserves four slots, but one test opened a `ProcessPoolExecutor` with one process for each
core, 14 more, and a Mac that several sessions share reached a load of 179. Size a pool from what the run was given
(`LABRUN_HELD`, divided by `PYTEST_XDIST_WORKER_COUNT` inside a parallel pytest), never from the core count by default.
