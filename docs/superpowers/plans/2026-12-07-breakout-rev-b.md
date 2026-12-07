# Breakout rev B Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build rev B of the breakout board (base-Intan only, no mux bank, two connector edges, about 425 × 180 mm, every approved fix carried in) through the existing scripted pipeline, to a board that passes the judge, DRC and the full suite and has PCBWay fab outputs and an enclosure drawing.

**Architecture:**
- **Pipeline:** the same scripted pipeline as rev A. Sheet generators (`hardware/gen/gen_breakout_*.py`) produce the schematic, then the netlist, then the netlist contract. Next, the placement generator (`gen_breakout_pcb.py`) places the board, its geometry imported from `check_breakout_placement.py`. Then the route stages (`hardware/gen/route/stages/sNN_*.py`, replayed by `route_breakout.py`) route it, and the judge (`judge_layout.py`) decides.
- **What rev B changes:** the inputs to that pipeline, namely the parts, the geometry constants and the stage plans. It does not change the pipeline itself.
- **Quilter:** it routes the same placed board in parallel (free use only). Whichever routed board passes the judge first is kept.

**Tech Stack:** Python 3 (stdlib), KiCad 9 `kicad-cli`, KiCad's bundled Python (pcbnew) for the build, ngspice 47 for simulation, pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md`, approved 2026-12-07. The parent spec is `docs/superpowers/specs/2026-08-13-syncbox-breakout-pcb-design.md` ("SPEC").

## Global Constraints

- **Gates:** judge `judge_layout.py` exits 0; DRC is clean except the accepted silk items (rev A: `ACCEPTED_DRC = {"silk_edge_clearance": 24}`, re-established for rev B in Task 13 and no larger without a ruling); 0 unconnected; `python3 -m pytest -q` passes in full.
- **The netlist is git-ignored and stale netlists fail 43 tests.** Before any test run that reads it, re-export it: `kicad-cli sch export netlist --format kicadsexpr -o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch`
- **Every number comes from its source:** `hardware/datasheet-params.toml` or the maker's drawing, never memory. That includes connector widths, pitches (MDR68 66.0 mm per connector, BNC body pitch 18.0 mm, DB37 69.4 mm), body depths and port heights. A value you add gets a TOML entry citing its document and page.
- **The repo is public.** Vendor datasheets and models are never committed; they live in the git-ignored `.superpowers/sdd/2026-11-22-breakout-routing/prefab/{datasheets,models}`. `hardware/datasheets/` is not git-ignored, so never use it.
- **The rulings and constraints stay in force:** the 66 rulings in `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md` and the constraints in `hardware/breakout/constraints.md`. Where a rule's reason was a rev-A geometry fact, re-derive it, and record the re-derivation as a dated ruling in the rulings file, in the same commit.
- **Fab house:** PCBWay, 5 boards with 1 assembled. JLC is a comparison quote only.
- **Outside router:** Quilter (quilter.ai) only, with no money spent. If it needs an account, the user creates it. DeepPCB is not used.
- **Nothing outward without asking the user:** no pushes, PCBWay or sheet-metal uploads, or orders. Uploading the placed board to Quilter is approved.
- **Dates** are the user's local date (EST).
- **Commit trailers** on every commit:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_01HzkMmx5eGsnfDJsAHTiKrV`
- **Keep rev A's handedness:** DGND at x = 0 (left, with the back edge at the top of the board frame), AGND at the right, and the CM5 IO Board at the back-left. This lets the region code in `check_breakout_placement.py` keep its shape. The design's mockups are illustrative and do not fix handedness.
- **Ref designators:** surviving parts keep their rev-A refs. New parts take the next free number in their class (R225 and C163 onward, as `prefab/eco/DESIGN.md` §1 allocates for the ECO parts). Removed refs are not reused.

## Review Focus

1. **A rev-A geometry constant survives in the judge, a stage or a test** (430, 240, `SPLIT_X = 170`, `INTAN_LINE_Y`, `CORRIDOR_Y`, `FAN_STRIP_X`, `MOUNTING_HOLES`, `MUX_OUT`) and makes a check pass vacuously or for the wrong board. A reviewer expects every geometric check to be about rev B. Pinned by Task 6's `test_no_rev_a_geometry_left`.
2. **Back-panel order mirrored.** The board frame views the back edge from inside, and the panel drawing views it from outside. A reversed `BACK_ORDER` passes every electrical check and machines the panel wrong. Pinned by Task 6 (order tests in the board frame) and Task 15 (the drawing's order is re-read from the placed board, not retyped).
3. **The stim trigger asserts at a power transition or with J3 unplugged.** A person expects no microstimulation they didn't command. Pinned by Task 4's simulation gate and Task 2's pull-down contract test.
4. **The CM5 IO Board's outline crosses into AGND or over an analog connector** (X-2). Pinned by Task 6's `test_io_board_over_dgnd_only`.
5. **A connector shell or the box creates a second chassis bond.** A person expects the ground post, J56 and NT3 to be the only path. Pinned by Task 15's drawing checks (insulated cutouts listed per connector) and the existing `CHASSIS_GND` single-tie netlist check (Task 3 keeps it).

---

### Task 1: Baseline, rev-B ledger and SPEC notes

**Files:**
- Modify: `docs/superpowers/specs/2026-08-13-syncbox-breakout-pcb-design.md` (dated "Rev B (2026-12-07)" notes at §2 decision 7, §3.1, §3.2, §6.2, §6.3, §8, §9.1, §9.4, §9.6, each pointing to the rev-B design)
- Modify: `wl.yaml` (`status:` names rev B under way)

**Interfaces:**
- Produces: a recorded baseline, which is the pass/fail count of `python3 -m pytest -q` on this branch before any change. It goes in the task report; later tasks compare against it.

- [ ] **Step 1:** Re-export the netlist (Global Constraints command), run `python3 -m pytest -q`, and record the counts. Expected: all pass, matching main at a49ee29.
- [ ] **Step 1b:** Run `wlo learn kicad` and `wlo learn pcb` (from a wl-orchestrator checkout) and read what they point to; note anything that bears on rev B in the ledger.
- [ ] **Step 2:** Add the SPEC notes. Each is one or two sentences: what rev B changes in that section, and a link to `docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md`. Do not edit the sections' rev-A text.
- [ ] **Step 3:** Update `wl.yaml` `status`, run `wl-check`. Expected: `wl.yaml: no findings`.
- [ ] **Step 4:** Commit: `SPEC: dated rev-B notes; wl.yaml status`.

### Task 2: Schematic, Intan reduction and the review's digital/power changes

**Files:**
- Modify: `hardware/gen/gen_breakout_mux_intan.py`. Rename it with `git mv` to `gen_breakout_intan_analog.py`, and its sheet to `sheets/intan-analog.kicad_sch`. Update `gen_breakout.py`'s sheet list.
- Modify: `hardware/gen/gen_breakout_control_usb_i2c.py`, `gen_breakout_opto_intan.py`, `gen_breakout_taskpc_digital.py`, `gen_breakout_power.py`, `gen_breakout_comparators.py`
- Modify: the matching `hardware/gen/check_breakout_*_netlist.py`. Rename `check_breakout_mux_intan_netlist.py` with its generator.
- Modify: `hardware/gen/gen_breakout_netlist_contract.py` only if its schema needs it (expected: no). Regenerate `hardware/breakout/netlist-contract.json`.
- Modify: `tests/hardware/test_netlist.py`
- Modify: `hardware/datasheet-params.toml` (new parts' entries)

**Interfaces:**
- Produces, for Tasks 3, 5, 6 and 9: the netlist contract with these nets.
  - `INTAN_AO1` and `INTAN_AO2` are the two Intan analog outputs (rename from `MUX_OUT*`/`INTAN_AO*` as the sheet now names them). They are driven by the two kept INA105s, whose +In inputs are `A_PD1_NI_BUF` and `A_PD2_NI_BUF`.
  - The Intan BNC set is three dual bodies:
    - (`BARCODE_INTAN_BNC`, `STIM_TRIG_INTAN_BNC`);
    - (`RHS_STIM_OUT` in, spare);
    - (`INTAN_AO1`, `INTAN_AO2`).
  - `RWD_CMD_CLAMP`, `STIM_TRIG_CLAMP` and every other task-PC inbound clamp net carry a 100k pull-down to DGND.

The steps below each change one generator, then re-export the netlist and run that sheet's check.

- [ ] **Step 1: Write the failing contract tests** in `tests/hardware/test_netlist.py`:
  - `test_no_mux_bank`: no part's value matches `ADG1206` or `MUX506`, and there are no nets `MUX*_A[0-3]`.
  - `test_intan_has_two_analog_outputs`: exactly two INA105s have an output on an `INTAN_AO*` net, and their +In nets are exactly {`A_PD1_NI_BUF`, `A_PD2_NI_BUF`}.
  - `test_intan_digital_is_barcode_stim_in_stim_out`: the Intan-side optocoupler outputs are exactly the barcode and the stim trigger, and the one inbound channel is `RHS_STIM_OUT`. There is no `EVT_STROBE_INTAN`, `RWD_CMD_INTAN` or `RWD_DLVR_INTAN`.
  - `test_intan_bnc_bodies`: exactly 3 dual BNC parts have shells on `INTAN_GND`.
  - `test_no_mcp23017`.
  - `test_mcp4728_ldac_on_mcp2221a_gpio`: the DAC's LDAC pin net reaches an `MCP2221A` GP pin and not AGND.
  - `test_task_pc_inputs_pulled_down`: every clamp net feeding U7, U10 or U72 inputs has a resistor of 100k (±1 %) to DGND.
  - `test_fan_headers_two`: exactly two fan-header parts on `FAN_RTN`.
  - `test_status_leds`: LEDs exist on `ISO_5V` and on `NI_5V` (each with its series resistor). No part's value is `KT-0603R`.
  - `test_test_points`: a test-point part on each of `AGND`, `DGND`, `NI_GND`, `NI_5V`, `ISO_5V`, `BARCODE_RAW`, `RWD_DLVR` and `STIM_TRIG_INTAN`, on each DAC threshold output net, and on each comparator output net.
  - `test_ih1215d_preload_pads`: a resistor footprint from each IH1215D output to its return. Its value may be DNP, but the part exists.
  - `test_u4_is_not_tps7a3001`.
- [ ] **Step 2: Run them.** `python3 -m pytest tests/hardware/test_netlist.py -q`. Expected: the new tests FAIL; the rest pass.
- [ ] **Step 3: Select U4's replacement.** It must be a negative LDO, stocked at DigiKey or Mouser today (check with the digikey/element14 skills; keys are in the environment, never printed), and meet `[tps7a3001]`'s role in `datasheet-params.toml`: input from −12 V, the output voltage and current the −rail needs, low noise.
  - Record the choice, stock, datasheet document and page numbers in a new TOML entry. Put the datasheet PDF in `prefab/datasheets/`.
  - If no stocked part fits the existing footprint, the new footprint comes from the maker's drawing.
- [ ] **Step 4: Change the generators** to make the Step 1 tests true. Each sheet's `check_breakout_*_netlist.py` is updated in the same edit for the parts and nets it asserts.
  - **Intan-analog:** 2 INA105s with their 100 Ω series resistors and decoupling, and 1 dual BNC body.
  - **Control:** remove U67 and U68; route LDAC to a spare MCP2221A GPIO.
  - **Opto-intan:** remove U64 and its resistors and J46/J48. Remap U65 (ACSL-6420): channel 1 is barcode out, channel 2 is stim trigger out, channel 3 is `RHS_STIM_OUT` in. Two bodies.
  - **Taskpc-digital:** pull-downs; fan headers down to 2.
  - **Power:** U4; preload pads; LEDs.
  - **Comparators:** test points.
  - Then re-export the netlist and run `python3 hardware/gen/gen_breakout_netlist_contract.py`.
- [ ] **Step 5: Run every sheet check and the contract tests.** `for f in hardware/gen/check_breakout_*_netlist.py; do python3 $f || exit 1; done && python3 -m pytest tests/hardware/test_netlist.py tests/hardware/test_netlist_contract_freshness.py -q`. Expected: all PASS.
- [ ] **Step 6: Commit:** `Rev B schematic: Intan to base controller, mux bank and MCP23017s out, review fixes`.

### Task 3: Schematic, analog front-end ECO carry-in

**Files:**
- Modify: `hardware/gen/gen_breakout_analog_frontend.py`, `gen_breakout_taskpc_digital.py` (U69), and their checks
- Modify: `tests/hardware/test_netlist.py`, `hardware/datasheet-params.toml` (`[ina105]` note), `hardware/breakout/frame-time-inputs.md` §4

**Interfaces:**
- Consumes: Task 2's contract.
- Produces: 13 new shield-leg nets (`A_EYE_{LX,LY,RX,RY,LP,RP}_INN`, `A_{AMB,ACC,JOY_X,JOY_Y}_SHLD_IN`, `A_MISC{1,2,3}_SHLD_IN`) and the new net `U69_RD`. `U69_CEXT` is gone. Task 9 (the judge's `SHIELD_NETS`) and the routing tasks use these names.

- [ ] **Step 1: Write the failing tests:**
  - `test_shield_legs`: for each of the 13 channels, the INA105's −In net is a `*_INN`/`*_SHLD_IN` net, reached from the shield net through exactly one 1k resistor.
  - `test_misc_dividers_19k6`: R63, R65, R69, R71, R75 and R77 are `19.6k`, 0.1 %.
  - `test_mic_polarity`: R44 pad 2 is on `A_MIC_DAP`, R46 pad 2 is on `A_MIC_DAN`, and R47 is `11.0k`.
  - `test_mic_caps_c0g`: C54–C57 descriptions contain `C0G` or `NP0`.
  - `test_u69_powerup`: U69 pin 14 is on DGND; pin 3 is on `U69_RD`, which carries a 442k resistor to +5V and a 1 µF capacitor to DGND.
  - `test_d29_d30_bav199`.
  - `test_chassis_single_tie` (keep or add): `CHASSIS_GND` meets DGND only through NT3, and J56 is on `CHASSIS_GND`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** the values and nets from `.superpowers/sdd/2026-11-22-breakout-routing/prefab/eco/DESIGN.md` §1 rows 1–7, which give the exact values and MPNs. Correct the generator docstrings that the SPICE report called wrong (the misc dividers' "negligible" loading; U69 pin 14). Fix the `[ina105]` TOML note (front-end CMRR) and `frame-time-inputs.md` §4 (margin 1.19–1.31 V).
- [ ] **Step 4:** Re-export the netlist, regenerate the contract, run all sheet checks and `tests/hardware/test_netlist.py`. Expected: PASS.
- [ ] **Step 5: Commit:** `Rev B schematic: shield-leg 1ks, misc dividers, mic polarity, C0G, U69 power-up fix, BAV199`.

### Task 4: Stim-trigger fail-safe, simulation gate

**Files:**
- Create: `.superpowers/sdd/2026-11-22-breakout-routing/prefab/spice/revb_stim/` (git-ignored testbench and results)
- Modify, only if the gate fails: `hardware/gen/gen_breakout_opto_intan.py` and its check; `tests/hardware/test_netlist.py`

**Interfaces:**
- Consumes: Task 2's opto-intan topology.
- Produces: a recorded verdict in the task report and the ledger. If the circuit changes, the new topology's nets are asserted by `test_stim_trigger_failsafe_topology`.

- [ ] **Step 1: Write the testbench** in ngspice (the pattern is `prefab/spice/eco/u69_powerup.py`). Model the path from `STIM_TRIG_CLAMP` through U7/U10, U75 (AHCT541) and U65's LED and output to `STIM_TRIG_INTAN_BNC`, with `+5V`, the TMR 1-0511 ISO_5V output (startup delay and hold-up from its datasheet) and their caps. Use behavioural models from datasheet limits where no maker model exists, and label them BEH.
- [ ] **Step 2: Run the scenarios:** power-up (ramps 1 ms and 50 ms); power-down (+5V falling while ISO_5V holds up); J3 unplugged; task PC driving low. **Pass:** `STIM_TRIG_INTAN_BNC` never exceeds the Intan digital-input low threshold (0.8 V) for longer than 1 µs in any scenario.
- [ ] **Step 3: If it fails,** change the topology so that LED-on means trigger (or gate the isolated output with ISO_5V good). Add `test_stim_trigger_failsafe_topology` asserting the new nets. Re-run the simulation. Expected: PASS.
- [ ] **Step 4: Commit** (only if Step 3 changed copper-relevant sources): `Rev B: stim-trigger path fails safe (simulated)`. Otherwise record the PASS in the ledger with the results path.

### Task 5: Floorplan, panel elevations and re-derived rules for rev B

**Files:**
- Modify: `hardware/breakout/floorplan.md`, `hardware/breakout/panel-elevations.md`, `hardware/breakout/constraints.md` (rev-B notes on every geometry-bound rule: S-2, M-4, M-5, M-6, M-16, X-2, X-4, X-5, G-5, B-1, B-2, K-4, K-15)
- Modify: `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md` (new dated rulings for each re-derivation)

**Interfaces:**
- Produces, for Task 6, a "Rev B geometry" table in `floorplan.md` §R, one row per constant, each with its source:
  - `BOARD_W`, `BOARD_H`;
  - `SPLIT_X` (one straight AGND/DGND line, front to back);
  - the NI island (`NI_X`, `NI_BACK_Y`);
  - the Intan island (`INTAN_X0`, `INTAN_X1`, `INTAN_LINE_Y`);
  - `FRONT_ORDER` and `BACK_ORDER` with each connector's centre X;
  - `IO_BOARD_OUTLINE`;
  - the M12 position;
  - `MOUNTING_HOLES`;
  - fiducial positions;
  - the LED window position.

- [ ] **Step 1: Derive the edge lengths** from the TOML pitches. Front: J45, J5, J4, the Pi power-button clearance, the Intan bodies (3), J36. Back: the camera and reward bodies (4), J3, M12 with the ground post, J57, J19, J2, the sensor and misc bodies (5). Include the corner keep-outs (X-4, X-5). Set `BOARD_W` to the larger edge plus keep-outs; the design expects about 425 mm.
  - `BOARD_W` + 2 × wall must stay ≤ 445 mm and the box ≤ 88.9 mm tall (the design's rack-fit rule).
  - If it can't, stop and record the overrun for the user's decision rather than shrinking the pitches.
- [ ] **Step 2: Derive `BOARD_H`** from what the interior must hold. That is the analog front ends and NI buffers on the AGND side, and the optos, Pi interface and task-PC I/O on the DGND side, with the CM5's 160 × 90 mm outline over the DGND back-left. Use rev A's part areas per domain from the placed rev-A board (tag `breakout-rev-a`) less the removed parts. The design expects about 180 mm. Record the arithmetic.
- [ ] **Step 3: Write the geometry table and the rulings.** Each re-derived rule states its old reason, why rev B's geometry changes it, and the new rule. Put the M12 at the AGND/DGND split beside NT1 and NT3 (design §3.3 suggestion; G-5).
- [ ] **Step 4: Self-check:**
  - every BNC and MDR68 keeps its rev-A ground (G-16, G-18, G-22, G-23);
  - the CM5 outline lies wholly in DGND;
  - each edge has exactly one AGND→DGND change.

  Write these as a short checklist in the table's notes.
- [ ] **Step 5: Commit:** `Rev B floorplan, panel elevations and re-derived rules`.

### Task 6: Placement geometry and placed board

**Files:**
- Modify: `hardware/gen/check_breakout_placement.py` (the constants listed in Task 5's table; `PANEL` centres; `BNC_GROUPS`; `FAN_STRIP_X` re-derived or retired; `MECHANICAL`)
- Modify: `hardware/gen/gen_breakout_pcb.py` (`PANEL_CENTRES`, `ANCHORS`, `OWNER_OVERRIDE`; fiducials; the LED placement under the window; remove anchors of deleted parts; the rev-A held positions of passives that no longer apply)
- Modify: `hardware/breakout/placement.md` (§2 panel centres, §7 anchors)
- Modify: `tests/hardware/test_breakout_placement.py`

**Interfaces:**
- Consumes: Task 5's table; Tasks 2–4's contract.
- Produces: `build/route/placed/breakout.kicad_pcb` via `gen_breakout_pcb.py --out build/route/placed`, which passes `run_checks()`. This placed board is the input to Tasks 8–11.

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_breakout_placement.py`:
  - `test_outline_is_rev_b`: `BOARD_W`/`BOARD_H` equal Task 5's table.
  - `test_io_board_over_dgnd_only`: `IO_BOARD_OUTLINE` lies inside the union of `REGIONS["DGND"]`, and no AGND-domain part's courtyard intersects it.
  - `test_each_edge_one_ground_change`: walking `FRONT_ORDER` and `BACK_ORDER`, the connectors' grounds change AGND↔DGND exactly once per edge (islands are ignored).
  - `test_back_order_board_frame`: `BACK_ORDER` equals Task 5's table read in the board frame (x increasing).
  - `test_no_rev_a_geometry_left`: grep `judge_layout.py`, `check_breakout_placement.py`, `gen_breakout_pcb.py` and `hardware/gen/route/stages/*.py` for the literals `430.0`, `240.0` (as board size), `SPLIT_X = 170`, `CORRIDOR_Y = (50.0, 165.0)`, `FAN_STRIP_X = 310` and the rev-A `MOUNTING_HOLES` coordinates. Expected: none.
  - `test_fiducials`: three fiducial footprints, no net, not on the BOM, inside the outline, ≥ 3 mm from every courtyard.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Set the constants and anchors** from Task 5's table. Place ICs and straddlers (pass 2) to the rules in `constraints.md`, recording each anchor's reason in `placement.md` §7 as rev A did. Let pass 3 place the passives.
- [ ] **Step 4: Run** `python3 hardware/gen/gen_breakout_pcb.py --out build/route/placed && python3 hardware/gen/check_breakout_placement.py build/route/placed/breakout.kicad_pcb && python3 -m pytest tests/hardware/test_breakout_placement.py -q`. Expected: `placement PASS` and all tests PASS.
- [ ] **Step 5: Commit:** `Rev B placement: outline, regions, panel order, anchors`.

### Task 7: Rules, net classes and the judge for rev B

**Files:**
- Modify: `hardware/gen/judge_layout.py`:
  - `SHIELD_NETS` gains the 13 new nets from Task 3;
  - `MUX_OUT` is removed;
  - `CORRIDOR_Y` and the other geometry come from `check_breakout_placement` or Task 5's table;
  - `READINGS` entries whose clause changed by ruling are updated, and `READINGS_EXTENDED_BY` names this task.
- Modify: `gen_breakout_pcb.py`'s `net_class_of()` and `rules_text()` for the new nets (ANALOG class).
- Modify: `tests/hardware/test_judge_layout.py`.

**Interfaces:**
- Consumes: Task 6's placed board.
- Produces: a judge that, run on the unrouted placed board in partial mode, reports PASS on every PLACEMENT/REGION/NET-LISTS gate and PENDING on routed checks.

- [ ] **Step 1: Write the failing tests:**
  - `test_shield_nets_cover_new_legs`;
  - `test_judge_no_mux_out`;
  - `test_judge_partial_on_placed_rev_b`: run the judge on `build/route/placed/breakout.kicad_pcb` with an empty complete-nets list. Expected: exit 0, and every gate in `GATE_IDS` that needs no copper PASSes.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Every geometric constant the judge holds is imported from `check_breakout_placement` or computed from the board; none is retyped.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_judge_layout.py -q`. Expected: PASS.
- [ ] **Step 5: Commit:** `Judge and rules for rev B`.

### Task 8: Quilter arm (runs in parallel with Tasks 9–11)

**Files:**
- Create: `hardware/breakout/bakeoff/revb/` (the package and the result, as `bakeoff/results/quilter-*` were). `bakeoff/bakeoff-report.md` gets a rev-B section.
- Reuse: `hardware/breakout/bakeoff/make_package.py`, `grade_all.py`, and the UI steps in `bakeoff-log/quilter-run*.md` if present, or the report's account.

**Interfaces:**
- Consumes: Task 6's placed board, and Task 7's project rules.
- Produces: `bakeoff/revb/quilter/breakout.kicad_pcb` and a judge verdict. Task 12 compares it with ours.

- [ ] **Step 1:** Build the package from the placed board (the whole board, not an island). Expected: a zip with the board, project and rules.
- [ ] **Step 2:** Upload through Quilter's web UI in the browser. **Free tier only:** if any step asks for payment, a plan or a card, stop, record it, and drop this arm. If it needs an account or a sign-in, ask the user with the question dialog and wait; never enter credentials.
- [ ] **Step 3:** Download the result, run `judge_layout.py` on it with `--complete-nets` from its own connectivity, and record every FAIL by check ID in the report.
- [ ] **Step 4: Commit:** `Rev B: Quilter routing trial and its judge verdict`.

### Tasks 9–11: Our router, stages re-planned for rev B

Each stage module in `hardware/gen/route/stages/` is re-planned for rev B's geometry, keeping its job, its `DUE` list and its order (s02 to s13). A stage that rev B makes empty is reduced to a no-op with `DUE` kept; for example, s05's Intan supply shrinks with two INA105s. The protocol is rev A's:

1. `python3 hardware/gen/route_breakout.py route N` searches stage N on top of the stages before it, and builds through N.
2. The route file reaches `routes/` only if that build succeeds.
3. The judge's partial verdict must show every check in `due.txt` PASS.
4. Copper from earlier stages stays identical unless the stage's ruling says otherwise.

Each task's test step is the judge run below; its failing state is that stage's checks reading PENDING or FAIL before routing.

**Files (each of Tasks 9–11):**
- Modify: the stage modules named.
- Create or modify: `hardware/breakout/routes/stage-NN.json`, plus `built.json`, `complete.nets`, `touched.nets` and `due.txt` (all written by the driver).
- Modify: `tests/hardware/test_route_breakout.py` (the expected stage set and per-stage completes).

**Interfaces:**
- Consumes: Task 6's placement and Task 7's judge.
- Produces: routed stages; after Task 11, a fully routed `hardware/breakout/breakout.kicad_pcb`.

- [ ] **Task 9: Stages s02–s07** (planes, star and inlet, barrier parts, Intan supply, barcode, split crossings). For each N in 2..7:
  - Run `python3 hardware/gen/route_breakout.py route N` then `python3 hardware/gen/judge_layout.py hardware/breakout/breakout.kicad_pcb --complete-nets hardware/breakout/routes/complete.nets`.
  - Expected: every ID in `due.txt` PASS.
  - Commit per stage: `Rev B stage NN: <name>`.
- [ ] **Task 10: Stages s08–s09** (analog front ends and distribution, including the 13 shield legs and `MIC_INT`'s changed nets). Same commands, same expectation, commit per stage.
  - This is the riskiest step (rev A's three capacity walls were here).
  - **Stall rule:** if a stage has no clean judge result after one working day, stop and report the blocking check IDs and congested area to the user through the question dialog. Name options there: a placement change, a ruling, or taking Quilter's routing for that region.
- [ ] **Task 11: Stages s10–s13** (comparators, remaining digital including U69's RC and the pull-downs, rails and fan, final). Same commands; after s13, `python3 hardware/gen/route_breakout.py build` and the judge with no partial flags. Expected: exit 0. Commit per stage.

### Task 12: Choose the routed board and pass every gate

**Files:**
- Modify: `hardware/gen/judge_layout.py` (`ACCEPTED_DRC` re-established for rev B, with a ruling if the count differs from 24)
- Modify: `hardware/breakout/drc.rpt`, `erc.rpt` (regenerated)
- Modify: `hardware/breakout/bakeoff/bakeoff-report.md` (the verdict)

**Interfaces:**
- Consumes: Tasks 8 and 11.
- Produces: the committed routed `hardware/breakout/breakout.kicad_pcb` that Task 13 exports.

- [ ] **Step 1: Pick the board.** Judge both candidates. Keep the one with judge exit 0, the fewest accepted DRC items and 0 unconnected; on a tie, keep ours, which is reproducible from route files. If Quilter's is chosen, it is imported as a fixed route file through the driver (the `ni_island` precedent), so `route_breakout.py build` still rebuilds it.
- [ ] **Step 2: Run every gate:**
  - `kicad-cli pcb drc --schematic-parity -o hardware/breakout/drc.rpt hardware/breakout/breakout.kicad_pcb`;
  - `kicad-cli sch erc -o hardware/breakout/erc.rpt hardware/breakout/breakout.kicad_sch`;
  - the judge;
  - `python3 -m pytest -q`.

  Expected: DRC shows only the accepted silk items and 0 unconnected; ERC has no errors; the judge exits 0; the full suite passes.
- [ ] **Step 3: Commit:** `Rev B routed board: gates pass`.

### Task 13: Fab outputs and BOM

**Files:**
- Modify: `hardware/breakout/breakout-bom.csv`, `breakout-bom-order.csv`, `hardware/breakout/fab/` (regenerated by `hardware/gen/export_fab.py`), `hardware/breakout/fab/README.md`
- Modify: `tests/hardware/test_export_fab.py`, `test_bom_matches_netlist.py`

**Interfaces:**
- Consumes: Task 12's board.
- Produces: PCBWay's gerbers, drill, position file and turnkey BOM; JLC's comparison set.

- [ ] **Step 1: Write the failing tests:**
  - `test_bom_revb_lines`. The BOM carries:
    - the packaging twins (TPS7A4901DGNT, SN74LVC541APWT, SN74AHCT541PWRG3);
    - `BAT54SLT1G`;
    - F4 `1206L110THYR`, or its re-rated part from Task 2's +5 V budget at 26 LEDs, whose arithmetic is written in the TOML;
    - the C0G MPNs, `RT0603BRD0719K6L`, `RT0603BRD0711KL` and BAV199;
    - Würth `618037231421` for J19;
    - U4's replacement.
  - No line is `ADG1206`, `MUX506`, `MCP23017`, `ACSL-6400` or `KT-0603R`.
  - Every line has a non-blank Substitutes column (export_fab's rule).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Update and run `export_fab.py`.** The fab README gains rev B's notes:
  - LED orientation by the cathode mark;
  - plug the thermal-pad vias under U3 and U4;
  - the fiducials;
  - the MDR68's source: the user's MH Connectors quote, or "consigned" if it isn't in hand.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_export_fab.py tests/hardware/test_bom_matches_netlist.py -q`, then the full suite. Expected: PASS.
- [ ] **Step 5: Commit:** `Rev B fab outputs and BOM`.

### Task 14: Pre-fab checks on rev B

**Files:**
- Create: `.superpowers/sdd/2026-11-22-breakout-routing/prefab/revb/REPORT.md` (git-ignored), with 1:1 prints and a STEP. The panel connectors get box proxies from the TOML dimensions, so the STEP finally shows them.

- [ ] **Step 1:** Run the kicad-happy analyzers (schematic, PCB `--full`, cross, EMC, thermal, gerbers) and triage them as rev A's `kicad-happy-triage.md` did.
- [ ] **Step 2:** Re-run the rev-A SPICE benches whose circuits changed: front end with the shield legs, misc ÷2, mic, U69, the U4 replacement's startup and load step. Expected: the ECO design's numbers (±2 %).
- [ ] **Step 3:** Produce the 1:1 prints (scripts in `prefab/mech/scripts/`, with the +25 mm Y shift) and a fit-check list for U2, J19 (Würth) and the MDR68 against parts in hand.
- [ ] **Step 4:** Record the verdict. No commit (git-ignored); log it in the ledger.

### Task 15: Enclosure drawing

**Files:**
- Create: `hardware/enclosure/gen_enclosure.py`, `hardware/enclosure/README.md`, and `hardware/enclosure/out/` (DXF per panel and a PDF drawing, generated)
- Test: `tests/hardware/test_enclosure.py`

**Interfaces:**
- Consumes: the routed board file. Panel cutouts are computed from the placed connectors' positions and the TOML hole sizes (e.g. `bnc_dual_isolated.panel_hole_dia_mm` and its flat), never retyped.
- Produces: the front and back panel cutout lists, the box's outer dimensions, the CM5 port-edge bracket, the side-wall vents, and the insulated mounting points.

- [ ] **Step 1: Write the failing tests:**
  - `test_panel_cutouts_match_board`: every panel connector on the board has exactly one cutout at its X and port heights, in outside-view order. That is, the back panel's order is the reverse of `BACK_ORDER`.
  - `test_cm5_ports_cut_out`: cutouts at the IO Board's port centres (`port_centre_from_hdmi_corner_mm` in the TOML), for HDMI0, HDMI1, Ethernet, USB3, USB-C and microSD.
  - `test_front_has_buttons_and_window`: the reward button, the Pi power button and the LED window.
  - `test_back_has_m12_and_ground_post`.
  - `test_rack_fit`: outer width ≤ 445 mm, height ≤ 88.9 mm, nothing on the side walls but vents.
  - `test_shell_insulation_listed`: every connector with a metal shell (BNC, MDR68 jacksockets, J19, the CM5 ports) is listed with its insulation method.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement `gen_enclosure.py`**, which reads the board with the existing `kicad_pcb.py` helpers and writes the DXFs with the standard library.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_enclosure.py -q`. Expected: PASS.
- [ ] **Step 5: Commit:** `Rev B enclosure drawing, generated from the board`.

### Task 16: Close-out

**Files:**
- Modify: `wl.yaml` (status; `learnings:` if a lesson was paid for, written in this repo's learnings file in the same commit), `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md` (final rulings)

- [ ] **Step 1:** Run `wl-check` and the full suite. Expected: no findings; all pass.
- [ ] **Step 2: Commit:** `Rev B: close-out`.
- [ ] **Step 3:** Ask the user, through the question dialog, about merging to main and pushing. The PCBWay upload and order are theirs.
