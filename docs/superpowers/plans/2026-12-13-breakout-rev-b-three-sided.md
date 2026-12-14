# Breakout rev B, three-sided box with the booth side on fiber: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild rev B as a free-standing box with connectors on three sides (rack, booth, Pi), and put its booth side on fiber. The analog channels are driven from 8 on-board DAC outputs fed by the booth hub's fiber link, and the booth side's digital lines become ST ports. Mic 1 gets a 20 kHz filter, mic 2 is added, and the camera-PC copies are added. All of it goes through the existing scripted pipeline to a board that passes the judge, DRC/ERC and the full suite, with PCBWay fab outputs and a three-sided enclosure.

**Architecture:**
- **Pipeline (unchanged):** the sheet generators (`hardware/gen/gen_breakout_*.py`), then the netlist and its contract, then placement (`gen_breakout_pcb.py`, its geometry imported from `check_breakout_placement.py`), then the staged router (`route_breakout.py build|route N`, stage modules `hardware/gen/route/stages/sNN_*.py`, route files `hardware/breakout/routes/stage-NN.json`, hash-locked by `placement_sha256`), then `judge_layout.py`, DRC/ERC, `export_fab.py` and `hardware/enclosure/gen_enclosure.py`.
- **What changes:**
  - The analog front ends lose their coax inputs, and the DAC nets drive them.
  - A new eleventh sheet, `booth-fiber`, holds:
    - the ST family;
    - the microcontroller, the 8 DAC channels and the audio ADC;
    - the single-line ST ports;
    - the Juicer's USB-UART;
    - a separately fused +5 V branch.
  - The placement geometry: three sides, and a rack edge in two rows with underside through-hole connectors.
  - Every route stage, and the enclosure.
- **The routing trial:** stages 02–10 are ours. From the same stage-10 board, Arm A (our driver, stages 11–13) and Arm B (KiCadRoutingTools, finished by our driver) are judged, and AMD1 §3.4's rule picks one.
- **Out of scope:** the microcontroller's firmware is a separate later plan (AMD2 §8). Rev B's gates test hardware only: footprints, nets, fail-safe pull-ups and budgets.

**Tech Stack:** Python 3 (stdlib), KiCad 10 `kicad-cli`, KiCad's bundled Python (pcbnew) for the build and the judge, numpy for the route engine, ngspice for simulation, pytest. KiCadRoutingTools v0.24.5 in `~/GitHub/KiCadRoutingTools` with its own `.venv` (Arm B only).

**Specs:**
- `docs/superpowers/specs/2026-12-14-breakout-rev-b-fiber-design.md` ("AMD2"), approved 2026-12-14.
- It amends `docs/superpowers/specs/2026-12-13-breakout-rev-b-three-sided-design.md` ("AMD1"), approved 2026-12-13.
- AMD1 amends `docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md` ("REVB").
- Read AMD2, AMD1 and REVB before any task. AMD2's source survey is `/Users/jakewesterberg/GitHub/wl-xcon/.superpowers/pc-specs/booth-fiber.md` ("SURVEY"). Nothing it tags SEARCH or UNVERIFIED is used unchecked.
- The template for granularity and gates is `docs/superpowers/plans/2026-12-07-breakout-rev-b.md`.

## Global Constraints

- **Gates (AMD1 goal 8):**
  - the full judge exits 0;
  - DRC shows only the agreed silk items (`judge_layout.ACCEPTED_DRC = {"silk_edge_clearance": 2 * len(cbp.STRADDLERS)}`, ruling 141; any other count needs a ruling) and 0 unconnected;
  - ERC and parity are clean;
  - the full suite passes;
  - fab outputs and the enclosure are regenerated.
- **The full judge** runs under KiCad's Python: `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 hardware/gen/judge_layout.py hardware/breakout/breakout.kicad_pcb --reference build/route/placed/breakout.kicad_pcb --allow-not-checked G-1,K-23`. The partial judge adds `--complete-nets hardware/breakout/routes/complete.nets`.
- **Netlist before any test that reads it:** `kicad-cli sch export netlist --format kicadsexpr -o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch`, then `python3 hardware/gen/gen_breakout_netlist_contract.py`.
- **Stack-up unchanged:** 6 layers, F / In1 GND / In2 signal / In3 signal / In4 power / B, PCBWay published build no. 2, 1.6 mm, 1 oz/1 oz.
- **Outline ceiling:** PCBWay's maximum assembled board is **250 × 500 mm**. The board's depth (booth to rack) is at most 250 mm, and the rack/booth length is targeted near **300 mm**.
- **Fab:** PCBWay, 5 boards, 1 assembled (the lab standard). JLC is a comparison set only.
- **Non-goals hold (AMD1 §2, AMD2 §2):**
  - no change to `session-id`, `barcode-codec` or `syncbox-log-header`, the CM5 GPIO pin map (J7's pins as at 4a51540), the board profiles or the Intan assignments;
  - the hub, the speaker box and the Juicer's fiber side are not this board's.
- **Fiber family (AMD2 goal 1):** Broadcom HFBR-1414TZ transmitters and HFBR-2412TZ receivers, at +5 V, as threaded ST receptacles. Versatile Link parts are not used.
  - **Every receiver's line has a pull-up chosen for its fail-safe level.** A dark, unpowered or pulled fiber reads that level.
  - **Every transmitter is dark when the board is off.**
- **Every number comes from its source:** `hardware/datasheet-params.toml` or the maker's drawing. A value you add gets a TOML entry citing its document and page. Judgment values are marked `[engineering judgment]` and get a ruling.
- **The repo is public.** Datasheets stay in the git-ignored prefab folder of the main checkout, `/Users/jakewesterberg/GitHub/wl-sync/.superpowers/sdd/2026-11-22-breakout-routing/prefab/`.
  - No downloads without the user's per-file yes (controller ruling R37). List the file, its source URL and the reason; **stop**, and the controller asks.
  - None of the new fiber, MCU, DAC or audio-ADC datasheets are in the folder today. MCP2221A's is (`MCP2221AT-I_SL_IC_USB_TO_I2C_UART_14SOIC.pdf`).
- **Rulings:** every re-derived rule and judgment call is a dated ruling appended to `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md` (next number **157**), in the same commit as the change it rules.
- **Refdes:**
  - Surviving parts keep their refs, and removed refs are not reused.
  - New parts on existing sheets take explicit out-of-band refs from **R266, C165, D50, U77, J58** upward (the maxima at e7f0248 are R265, C164, D49, U76, J57).
  - The new `booth-fiber` sheet pins its own `ref_start` above the board-wide maxima after Task 3.
  - A sheet's pinned counters (`ref_start` in each `build()`) never move.
  - Fuses start at **F6**: F5 was rev A's, per `[plus5v_budget]`'s note.
- **Juicer senses (AMD2 goal 6):** the parts that set the reward, witness and status senses (pull-ups, driver polarity) are fitted only after wl-juicer's draft interface change confirms the senses. Until then the three positions carry their footprints, nets and panel holes only.
- **Stall rule (AMD1 §8):** three driver runs on one stage without a clean partial judge means stop. Report to the user through the question dialog, with the blocking check IDs and the congested area.
- **KiCadRoutingTools:** nothing from it enters the repository until it wins, and it is never the source of truth for rules (AMD1 §3.4). It runs from its own venv, in a separate git worktree.
- **Nothing outward without asking:** no pushes, PCBWay or sheet-metal uploads, or orders.
- **Dates** are the user's local date (EST); check `date`.
- **Commit trailers** on every commit:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_01HzkMmx5eGsnfDJsAHTiKrV`
- **Board frame (this plan's choice):** x right, y down. The **rack edge is y = 0**, the **booth edge is y = `BOARD_H`**, and the **Pi side is x = 0**.
- **CI-safe check** (Python 3.11 is not installed, and installing it is a download):
  - run the changed test files under system Python 3.13 with `kicad-cli` off `PATH`;
  - run `ast.parse(src, feature_version=(3, 11))` on every changed `.py` (the task-15 precedent).

## Review Focus

1. **A dark, unpowered or pulled fiber reads the safe level.** A sense error on any ST line passes ERC and every net test. The safe levels:
   - a PD edge reads "no light";
   - the witness reads HIGH, which is a fault;
   - the Juicer status reads the idle mark;
   - a frame-time line reads its idle level;
   - a reward transmitter is dark, so no dose, off and at power-up.

   The HFBR-2412TZ's output polarity is not yet read from its datasheet. Pinned by Task 5's `test_st_receivers_dark_and_unpowered_levels` and `test_reward_tx_dark_when_off`.
2. **The −5.0 V link-lost sentinel.** It must:
   - reach every NI pin through each stage's gain, distinct from normal use and inside the NI's range;
   - stay inside the Intan path's input limits on PD1 and PD2;
   - leave `ACC_TRIG` defined, because A_ACC reaches the LM339 below its V− = AGND.

   Pinned by Task 4's `test_dac_sentinel_reachable` and Task 18 Step 2.
3. **New AGND/DGND crossings:** J59 [ACC, BARCODE]; the DACs and the audio ADC as straddlers; the MCU's I²C on a bus powered from the other rail. Each must be declared and ruled (G-1, G-10, K-2), with no back-powering path. Pinned by Task 3's `test_only_nt1_and_j59_join_agnd_and_dgnd`, Task 6's `test_fiber_branch_off_does_not_load_i2c` and Task 9's crossing tests.
4. **An underside connector's pin map is mirrored the wrong way.** The cable mates, ERC and DRC are clean, and every pin is swapped. Pinned by Task 7's `test_underside_pads_match_pcbnew_flip` and `test_underside_contact_1_side`.
5. **Leftovers and renumbering:** a coax-era part survives (a clamp, a 10 Ω shield leg, a comparator section, a BNC body), a survivor is renumbered, or a two-edge rev B constant survives in the judge, a stage or a test. Pinned by Task 2's `test_revb3_ref_delta`, `test_no_coax_protection_on_dac_fed_channels` and Task 9's `test_no_two_edge_geometry_left`.

## File map

| File | Responsibility | Tasks |
|---|---|---|
| `hardware/gen/gen_breakout_analog_frontend.py` (+ check) | mic 1 values, mic 2 chain, MISC1 out; DAC-fed inputs; PD TIAs out; audio taps internal | 2 |
| `hardware/gen/gen_breakout_analog_ni.py` (+ check) | AI13 to mic 2; TPC slot freed; camera followers and bodies | 2, 3 |
| `hardware/gen/gen_breakout_taskpc_digital.py` (+ `check_taskpc_digital_netlist.py`) | J2 pin 25 free; J57 and J6 out | 2, 5 |
| `hardware/gen/gen_breakout_comparators.py` (+ check) | PD1, PD2 and MISC1 sections tied off; U76 frame-time out | 2, 5 |
| `hardware/gen/gen_breakout_pi_interface.py` (+ check) | U74 ch3 → 47 Ω → `BARCODE_CAM`; ch4 → eye-box Tx; J17B, J5B out | 3, 5 |
| `hardware/gen/gen_breakout_power.py` (+ check) | the fused +5 V fiber branch | 6 |
| Create: `hardware/gen/gen_breakout_booth_fiber.py`, `hardware/gen/check_breakout_booth_fiber_netlist.py` | the eleventh sheet | 4–6 |
| `hardware/gen/gen_breakout.py` | `SHEET_NAMES` gains `"booth-fiber"` | 4 |
| `hardware/gen/gen_wl_sync_footprints.py`, `check_footprint_geometry.py`, `hardware/lib/` | the ST footprints | 4 |
| `hardware/gen/kicad_sch.py`, `bnc_dual.py` | ref windows; explicit-ref BNC bodies | 2, 3 |
| `hardware/gen/kicad_pcb.py`, `export_fab.py` | B.Cu flip; underside THT in the CPL | 7 |
| `hardware/breakout/floorplan.md`, `panel-elevations.md`, `constraints.md` | the geometry and rules of AMD1 and AMD2 | 8 |
| `hardware/gen/check_breakout_placement.py`, `gen_breakout_pcb.py`, `hardware/breakout/placement.md` | placement | 9 |
| `hardware/gen/judge_layout.py` | new nets; recomputed named exceptions | 10, 14 |
| `hardware/gen/route/stages/s02…s13`, `hardware/breakout/routes/` | the re-cut route | 11, 12, 14 |
| `hardware/breakout/bakeoff/bakeoff-report.md` | the trial and its verdict | 13, 14 |
| `hardware/breakout/fab/` | outputs, README | 16 |
| `hardware/enclosure/gen_enclosure.py`, `README.md`, `tests/hardware/test_enclosure.py` | the three-sided box | 17 |

---

### Task 1: Baseline (cheap)

**Files:**
- Create: `tests/hardware/data/contract-refs-e7f0248.json` (ref → value of `hardware/breakout/netlist-contract.json` at the baseline, written once from `git show`)

**Interfaces:**
- Produces: the baseline suite counts (in the task report), and the frozen ref map Task 2's `test_revb3_ref_delta` reads.

- [ ] **Step 1:** Confirm the J19 follow-up is committed. The working tree must show no change to `docs/learnings.md` or `tests/hardware/test_route_breakout.py` (another agent's). If they are still uncommitted, stop and ask the controller; do not commit them yourself.
- [ ] **Step 2:** Re-export the netlist and contract, run `python3 -m pytest -q`, and record the counts. Expected: all pass, as at e7f0248 or the follow-up.
- [ ] **Step 3:** Regenerate the four sheets this plan edits (`gen_breakout_analog_frontend.py`, `gen_breakout_analog_ni.py`, `gen_breakout_comparators.py`, `gen_breakout_pi_interface.py`, plus `gen_breakout_taskpc_digital.py`), re-export, regenerate the contract, and `git diff --exit-code hardware/breakout/netlist-contract.json`. Expected: no diff, which proves each generator still reproduces its committed sheet. If one does not, stop and report which nets differ; restore the sheets with `git checkout`.
- [ ] **Step 4:** Write the frozen ref map. Run `wlo learn kicad` and `wlo learn pcb` from a wl-orchestrator checkout, and note in the ledger anything bearing on this plan.
- [ ] **Step 5: Commit:** `Rev B three-sided: baseline ref map`.

### Task 2: Schematic — analog channels onto DAC inputs, mic 1 retuned, mic 2 on AI13, MISC1 and the coax side removed (standard)

**Files:**
- Modify:
  - `hardware/gen/kicad_sch.py`;
  - `gen_breakout_analog_frontend.py`, `gen_breakout_analog_ni.py`, `gen_breakout_taskpc_digital.py` and `gen_breakout_comparators.py`, each with its `check_*_netlist.py`;
  - `hardware/gen/check_breakout_placement.py`: drop `A_MISC1_COMP` from `EXPECTED_CROSSINGS`, and `R120` and `TP23` from `DECLARED_HOME`;
  - `hardware/breakout/breakout-bom.csv`, `breakout-bom-order.csv`, `hardware/datasheet-params.toml` (adds `[pm12v_budget]`), `tests/hardware/test_netlist.py`.

**Interfaces:**
- Consumes: Task 1's frozen ref map.
- Produces, for Task 4: **eight DAC-input global labels**, `A_MIC_DAC`, `A_MIC2_DAC`, `A_ACC_DAC`, `A_JOY_X_DAC`, `A_JOY_Y_DAC`, `A_PD1_DAC`, `A_PD2_DAC` and `A_AMB_DAC`. Each is the only input to its existing stage and is AGND-referenced; Task 4 drives them.
  - **The mics:** each difference receiver's `+` leg (R44, and its mic 2 twin) takes `<src>_DAC`, and its `−` leg (R46) goes to AGND.
  - **ACC, JOY_X, JOY_Y, AMB:** each INA105's `+` input takes `<src>_DAC`, and its `−` input goes to AGND.
  - **PD1 and PD2:** the existing R39/C49 (R41/C51) RC stays as the DAC's reconstruction filter, `A_PD1_DAC` → R39 → `A_PD1`.
- Produces:
  - `Sch.ref_window(self, start: dict[str, int])`, a context manager: within it, `next_ref(p)` for each prefix in `start` counts from `start[p]`, and on exit those prefixes' counters are restored.
  - `Sch.burn_refs(self, counts: dict[str, int]) -> None`, which consumes `counts[p]` refs of each prefix.
  - `buffer_bank(sch, x_buf, x_r, y0, channels, suffix, spare_tag, r_refs=None)`, where `channels: list[str | None]` and `None` is a tied-off unit that still consumes its `next_ref("R")`.
  - `A_MIC2_NI` on `J36` pin 26 (AI13), through the NI buffer and 100 Ω that served `A_MISC1` (`U34`, `R91`).
  - `[pm12v_budget]`, the ±12 V rails' load.

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_netlist.py`, each with a negative control in the file's `*_fires_on_*` pattern:
  - `test_mic1_values`: R48 and R49 are `7.32k 0.1%`; R50 and R51 are `14.0k 0.1%`; C54–C57 keep their values and `C0G`. Control: `test_mic1_values_fires_on_12k1`.
  - `test_mic2_chain`:
    - one OPA4197 carries a 0.1 % difference receiver (three 10.0k, one 11.0k) whose `+` leg is on `A_MIC2_DAC` and `−` leg on AGND;
    - it has two Sallen-Key sections: 7.32k/7.32k with 1.2nF/1.0nF, and 14.0k/14.0k with 1.5nF/220pF C0G;
    - its fourth unit is tied off;
    - its output is `A_MIC2`.
  - `test_mic2_on_ai13`: `J36` pin 26 is on `A_MIC2_NI`, which reaches `A_MIC2` through one 100 Ω and one follower. Control: `test_mic2_on_ai13_fires_on_misc1`.
  - `test_mic2_not_to_task_pc`: no `A_MIC2*` net reaches `J2`, and `J2` pin 25 (AI6) is unconnected.
  - `test_dac_inputs_are_the_only_inputs`: for each of the eight `<src>_DAC` labels, the stage's input node carries no other part's pin than the stage's own input part.
  - `test_no_coax_protection_on_dac_fed_channels` (AMD2 §4):
    - no BAT54S, BAV199 or 1k series part on any `<src>_DAC` or former `<src>_CLAMP` node;
    - no `<src>_SHLD` or `<src>_SHLD_IN` net remains for the eight sources;
    - J20, J22, J24 and J26 are absent.

    Control: it fires when one clamp is put back.
  - `test_pd_tia_and_comparators_removed`:
    - U22 (OPA2197) and the PD TIA parts are absent: R34–R38, R40, C48, C50, D29, its PD2 twin, R196 and R197;
    - `U54`'s PD1 and PD2 sections (pins 2, 1, 4, 5, 6, 7) and their R111–R116 are absent or tied off;
    - `U55` VOUTA/VOUTB drive nothing, and TP16/TP17 are absent;
    - `ACC_TRIG` (`U54` section 3, `U55` VOUTC) is unchanged.
  - `test_misc1_removed`:
    - no net name contains `MISC1`;
    - R60–R65, R100, R120, R121, R190, R235, D36, J28, U28, TP19 and TP23 are absent;
    - `U54`'s fourth section and `U55` VOUTD drive nothing.
  - `test_audio_taps_internal` (AMD2 goal 3):
    - `A_MISC2`'s receiver (`U29`) takes AO 1 (right) and `A_MISC3`'s (`U30`) takes AO 0 (left), each against `AO_GND_TPC`;
    - J29 and J57 are absent;
    - the `/1//2` headers J30 and J32 stay;
    - `A_MISC2_NI`, `A_MISC3_NI`, `A_MISC2_TPC` and `A_MISC3_TPC` keep their pins.
  - `test_revb3_ref_delta`: the contract's refs equal the frozen map's, less the removed sets above, plus the new refs (all at or above R266, C165, D50, U77, J58). Every surviving ref keeps its value except R48–R51.
- [ ] **Step 2: Run them.** `python3 -m pytest tests/hardware/test_netlist.py -q`. Expected: the new tests FAIL; the rest pass.
- [ ] **Step 3: Implement `Sch.ref_window` and `Sch.burn_refs`,** with `test_ref_window_restores_counters`.
- [ ] **Step 4: Change the generators:**
  - **Analog front end:**
    - `mic_channel()` uses `"7.32k 0.1%"` and `"14.0k 0.1%"` for the two sections. Its docstring and on-sheet note give the PI's 20 kHz (AMD1 goal 1): f−3dB 19.9 kHz, Q 0.548 and 1.306, passband peaking 0.05 dB, on the OPA4197 (10 MHz, 20 V/µs).
    - The mic's input becomes `<name>_DAC`, with the R42/D31/R43 coax side removed.
    - Mic 2 is placed in MISC1's row inside `sch.ref_window({"R": 265, "C": 164, "D": 49, "U": 76})`. Then call `sch.burn_refs(...)` for what `misc_channel("A_MISC1")` consumed: J28, R60–R65, D36, U28 and U28's two decoupling capacitors (read their refs at e7f0248).
    - Bodies J22, J24 and J26 are removed. Burn their `J` consumption so `J` refs after them hold.
    - **ACC, JOY_X, JOY_Y and AMB:** replace `bnc_front_end`, `_shield_leg` and the `plain_bnc_channel`/`accesio_channel` BNC side with a `+` input on `<src>_DAC` and a `−` input on AGND. Keep each INA105 and its decoupling, the ACCES block and the NI buffers.
    - **`photodiode_channels`:** remove the TIA, keep R39/C49 and R41/C51 fed from `A_PD1_DAC`/`A_PD2_DAC`, and remove J20.
    - **MISC2/MISC3:** the BNC side (J29, R66, R72, D37, D38, R67, R73, R236, R237) goes. Their receivers' signal legs take the AO nets after R222/R221, and the shield legs take `AO_GND_TPC`.
    - `CONTRACT_NETS_PRODUCED` and `BNC_SHIELD_LEG` follow.
  - **Analog NI:** `ALL_16_NETS[13]` becomes `A_MIC2`. In `TPC_CHANNEL_NAMES`, `A_MISC1` becomes `None` (U36 unit 3 tied off, R100's ref burned).
  - **Task-PC digital:** `ANALOG_CONTRACT_NETS` drops `A_MISC1_TPC`. `J2` pin 25 gets a no-connect. J57 is removed; R221 and R222 stay as the AO taps' series resistors. `AO_GND_TPC` now reaches J2 pins 54/55 and the internal receivers.
  - **Comparators:**
    - Remove `CHANNELS` rows 1, 2 and 4, `CHANNEL4_SERIES_REF`, and the matching `TP_THR_REFS`/`TP_OUT_REFS` entries; TP20/TP21 stay on `PD1_COMP`/`PD2_COMP`.
    - Tie off the freed LM339 sections per TI's guidance for unused comparators. Read it from `prefab/datasheets/LM339ADR_IC_COMPARATOR_4CH_14-SOIC.pdf` and cite the page in `[lm339]`.
    - `PD1_COMP` and `PD2_COMP` keep every consumer. Task 5 drives them.
  - **Checks:** each `check_*_netlist.py` asserts the new parts and nets, with its own negative controls.
- [ ] **Step 5: Write `[pm12v_budget]`.** List each ±12 V load from its datasheet section: the OPA4197s (mic 1, mic 2), the OPA4192s, the INA105s, the LM339s and the comparators. Removed loads come off: U22, U28, U76's and U54's freed sections. Task 6 adds the DACs. Check against F2/F3 (`[polyfuse_1206l050]`), and add `test_pm12v_budget_within_fuses` reading it.
- [ ] **Step 6: Regenerate** the sheets, re-export, regenerate the contract, then run every sheet check and ERC (`kicad-cli sch erc -o hardware/breakout/erc.rpt hardware/breakout/breakout.kicad_sch`).
  - Expected: the checks pass.
  - ERC's only errors are the transitional ones, which Tasks 4–5 resolve: the eight undriven `<src>_DAC` labels, and `PD1_COMP`, `PD2_COMP`, `CAM_FRAME_*` without a driver. List them by name in the report.
- [ ] **Step 7: Update both BOM CSVs.** Choose MPNs for `7.32k 0.1%` and `14.0k 0.1%` in the Yageo RT0603 0.1 % family that `RT0603BRD0711KL` comes from, stocked at DigiKey or Mouser today (digikey and element14 skills; keys never printed). Record them in the TOML with the datasheet's document and page.
- [ ] **Step 8: Run** `python3 -m pytest tests/hardware/test_netlist.py tests/hardware/test_bom_matches_netlist.py tests/hardware/test_netlist_contract_freshness.py -q`. Expected: PASS.
- [ ] **Step 9: Commit:** `Rev B fiber: analog channels onto DAC inputs, mic 1 to 19.9 kHz, mic 2 on AI13, MISC1 and the coax side removed`.

### Task 3: Schematic — camera-PC copies and the barcode copy (standard)

**Files:**
- Modify: `hardware/gen/bnc_dual.py`, `gen_breakout_analog_ni.py`, `gen_breakout_pi_interface.py`, their checks; `tests/hardware/test_netlist.py`; both BOM CSVs
- Modify: `hardware/breakout/constraints.md` (G-1's "only component" note; §5.1's barcode family gains `BARCODE_CAM_BUF` and `BARCODE_CAM`), rulings file

**Interfaces:**
- Consumes: Task 2's `buffer_bank(..., channels, ..., r_refs)`.
- Produces, for Tasks 8–10:
  - three copy nets, each `<src>_CAM_BUF` → 100 Ω → `<src>_CAM`, for `A_MIC`, `A_MIC2` and `A_ACC`. The sources are the same nets as in AMD1; they are now DAC-fed.
  - `BARCODE_CAM_BUF` (U74 Y3, pin 15, from A3, pin 5, on `BARCODE_RAW`) → 47 Ω → `BARCODE_CAM`.
  - two `bnc_dual_isolated` bodies. J58 carries [`A_MIC_CAM`, `A_MIC2_CAM`], with `AGND` shells. J59 carries [`A_ACC_CAM` with an `AGND` shell, `BARCODE_CAM` with a `DGND` shell].
  - `DualBncAllocator.place_port(self, sch, value, x, y, footprint=BNC_DUAL_FOOTPRINT, spare=False, ref: str | None = None)`: a port-1 call with `ref` opens a body under that ref and consumes no `next_ref("J")`.
- Reserves: U74 Y4 (A4 pin 6) for Task 5's eye-box barcode transmitter. Y5–Y7 stay spare.

- [ ] **Step 1: Write the failing tests:**
  - `test_cam_copies`: for each of `A_MIC`, `A_MIC2` and `A_ACC`, exactly one OPA4192 follower takes the source on `+` and reaches `<src>_CAM` through one 100 Ω. Nothing else is on `<src>_CAM_BUF`, which is one buffer per cable (`gen_breakout_analog_ni.py:24-27`). Control: `test_cam_copies_fire_on_a_shared_follower`.
  - `test_cam_copy_bodies`: J58 and J59 are `BNC_Dual_RA_Isolated`. J58: pads 1 and 3 are `A_MIC_CAM`/`A_MIC2_CAM`, pads 2 and 4 are `AGND`. J59: pad 1 is `A_ACC_CAM`, pad 2 `AGND`, pad 3 `BARCODE_CAM`, pad 4 `DGND`. Control: `test_cam_copy_bodies_fire_on_shells_swapped`.
  - `test_barcode_cam_copy`: `U74` pin 5 is on `BARCODE_RAW`, pin 15 on `BARCODE_CAM_BUF`, and one 47 Ω joins it to `BARCODE_CAM`. `U74` channels 0–2 are unchanged.
  - `test_only_nt1_and_j59_join_agnd_and_dgnd`: the parts with pins on both `AGND` and `DGND` are exactly {`NT1`, `J59`}, plus the straddlers Task 4 declares (the DACs and the audio ADC, whose AGND and DGND pins are separate pins by their datasheets). Control: it fires on any other part.
  - `test_task_pc_bank_refs_kept`: U35–U37 keep their refs, and U37's units 2–4 are the three followers.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement:**
  - `place_port(..., ref=)`, with `test_bnc_allocator_explicit_ref_consumes_no_j`.
  - The task-PC bank's slots 9–11 (U37 units 2–4) become the `_CAM` followers, with explicit `r_refs`.
  - Place J58 and J59 on analog-ni with `ref=`.
  - On pi-interface: U74 channel 3, with a 47 Ω (`CAM_SERIES_OHMS`) at an explicit ref beside U74 (K-7).
- [ ] **Step 4: Write ruling 157** (G-1, K-2). J59 is a second part with pads on AGND and DGND (AMD1 goal 4). Its shells are isolated (`[bnc_dual_isolated]`), and no copper joins the two pads. Amend constraints §2's sentence and §5.1's family. In `[plus5v_budget]`'s note, add the '541 output into the camera DAQ.
- [ ] **Step 5:** Regenerate, re-export, run the checks and Task 2 Step 8's command, and update both BOM CSVs. Expected: PASS; ERC errors only Task 2's transitional list.
- [ ] **Step 6: Commit:** `Rev B: camera-PC copies (MIC1, MIC2, ACC) and barcode copy`.

### Task 4: Schematic — ST family, microcontroller, the 8 DAC channels, the hub and speaker links (most capable)

**Files:**
- Create:
  - `hardware/gen/gen_breakout_booth_fiber.py`, with `build() -> tuple[Sch, dict]` like `gen_breakout_comparators.build()`;
  - `hardware/gen/check_breakout_booth_fiber_netlist.py`;
  - `tests/hardware/test_booth_fiber.py`.
- Modify:
  - `hardware/gen/gen_breakout.py` (`SHEET_NAMES` gains `"booth-fiber"`; `assert len(SHEET_NAMES) == 11`);
  - `hardware/gen/gen_wl_sync_footprints.py` (Create: `build_hfbr_st(kind: str)` for `"tx"` and `"rx"`);
  - `hardware/gen/check_footprint_geometry.py` (Create: `verify_hfbr_st(params: dict, footprints: Path) -> None`);
  - `hardware/lib/wl-sync.pretty`;
  - `hardware/datasheet-params.toml`, with new sections `[hfbr_1414tz]`, `[hfbr_2412tz]`, `[hfbr_st_nut]`, `[rp2350]`, `[hub_dac]` and `[audio_adc]`;
  - both BOM CSVs.

**Interfaces:**
- Consumes: Task 2's eight `<src>_DAC` labels; the existing `I2C_SCL`/`I2C_SDA` bus (U66 MCP2221A, whose USB goes to the CM5 on `USB_DP_PI`/`USB_DM_PI`); `AO_L`/`AO_R` after R221/R222 and `AO_GND_TPC`.
- Produces, for Task 5:
  - `st_transmitter(sch, x, y, ref, in_net, r_ref, r_value) -> None` (a +5 V-fed LED, a driver and a current-setting resistor; dark when `in_net` is low or the board is off);
  - `st_receiver(sch, x, y, ref, out_net, pullup_ref: str | None, pullup_value: str | None, pullup_rail: str) -> None` (`None` values leave the position unfitted, for the Juicer gate).
- Produces, for Task 6: every new part's supply on `+5V_FIB` (or the MCU's `+3V3_FIB` from its own regulator), and its typical and maximum current in the task report.
- Produces nets:
  - `HUB_TX` and `HUB_RX` (the hub link: one Tx, one Rx);
  - `SPK_TX` (the speaker link);
  - `DAC_SCLK`, `DAC_MOSI`, `DAC_CS*` and `DAC_LDAC` (SPI);
  - `AADC_BCLK`, `AADC_LRCK` and `AADC_DOUT` (I²S);
  - `MCU_SWDIO`, `MCU_SWCLK`, `MCU_RUN` and `MCU_BOOTSEL`.

- [ ] **Step 1: Datasheets. STOP and ask.** List, for the controller to put to the user, file by file:
  - HFBR-1414TZ and HFBR-2412TZ (Broadcom);
  - the ST panel nut (HFBR-4411Z, AMD2 §3);
  - RP2350 (Raspberry Pi), and its hardware design guide;
  - the chosen DAC and audio ADC (Step 2).

  For each, give the source URL and the reason. MCP2221A is already in the folder. Do not continue past Step 2 until each is in the prefab folder.
- [ ] **Step 2: Choose the converters, and record each in the TOML with the page it rests on.**
  - **The DAC:** 8 channels in total, SPI, and a low-latency SAR-class part. It needs a bipolar output range whose span includes **−5.0 V** (the link-lost sentinel, AMD2 goal 2), so that it can drive the existing ±5 V stages with no level stage. Settling and update latency go in a ruling.
  - **The audio ADC:** stereo, I²S, clocked from the MCU. Its full-scale input covers the task-PC AO's configured range against `AO_GND_TPC`; add an attenuator if it does not.
  - Prefer parts on PCBWay's sourcing list. Check stock with the distributor skills.
- [ ] **Step 3: Write the failing tests** in `tests/hardware/test_booth_fiber.py`:
  - `test_hfbr_footprints_match_datasheet`: `verify_hfbr_st` passes on both footprints (pin pitch, drills, the ST nose to the board's edge datum, and the panel-thread length against the ≤ 2.8 mm wall, AMD2 goal 1). Control: one drill moved 0.2 mm fails.
  - `test_dac_drives_each_input`: each of the 8 `<src>_DAC` labels is on exactly one DAC output pin, with nothing else between them.
  - `test_dac_sentinel_reachable`: `[hub_dac]`'s output range contains −5.0 V on every channel. For each channel, the stage gain from `<src>_DAC` to its NI pin (from netlist values) maps −5.0 V inside the NI's ±10 V input range (from the NI X-Series spec in the prefab folder, recorded in a new `[ni_x_ai]` entry) and outside the channel's normal-use span in `[hub_dac]`. PD1 and PD2 also land inside `[intan_rhs]`'s analog-in limits after U39's path. Control: a unipolar 0–5 V range fails.
  - `test_acc_trig_defined_at_sentinel`: with `A_ACC` at the sentinel, `R117` limits the LM339 input current to under `[lm339]`'s permitted current below V−. `ACC_TRIG`'s level is the "no trigger" state, from `[lm339]`'s input-below-V− behaviour. If the datasheet does not define it, the test is an explicit ruling-backed requirement for the firmware plan, and the ruling says so.
  - `test_mcu_support`: one RP2350-class MCU, with:
    - a crystal at its XIN/XOUT and the load capacitors from `[rp2350]`;
    - its core regulator's parts per the hardware design guide;
    - QSPI flash, or the internal-flash variant;
    - a SWD header (SWDIO, SWCLK, GND);
    - a BOOTSEL button;
    - a RUN pull-up.
  - `test_mcu_takes_no_pi_gpio`: no MCU pin and no new net touches any `J7` pin.
  - `test_mcu_on_cm5_i2c`: the MCU's I²C pins are on `I2C_SCL`/`I2C_SDA` as a target. Its 7-bit address is not `[mcp4728]`'s.
  - `test_hub_and_speaker_links`: `HUB_TX` and `SPK_TX` each reach an HFBR-1414TZ through `st_transmitter`, and `HUB_RX` comes from an HFBR-2412TZ through `st_receiver`. All three are on MCU PIO-capable pins.
  - `test_audio_adc_on_ao_nets`: the ADC's left and right inputs are AO 0 and AO 1 (after R221/R222, and any attenuator) against `AO_GND_TPC`, and its I²S pins reach the MCU.
  - `test_converters_straddle_declared`: each DAC's and the audio ADC's AGND and DGND pins are separate pins, listed by pin in `check_breakout_placement.STRADDLERS` (Task 9 places them).
- [ ] **Step 4: Run them.** Expected: FAIL.
- [ ] **Step 5: Implement** the footprints (`build_hfbr_st`, `verify_hfbr_st`), `st_transmitter`, `st_receiver`, the MCU block, the DACs, the audio ADC and the two links.
  - **Drive:** each transmitter's drive circuit and current come from the HFBR-1414TZ datasheet's recommended drive and the link budget. The receivers' pull-ups come from the HFBR-2412TZ's output data. Task 18 checks both.
  - **The MCU and the I²C bus:** decide whether an unpowered fiber branch can back-power or load the I²C bus through the MCU's pins (RP2350 pad behaviour, `[rp2350]`). If it can, add an I²C isolator or buffer. Rule the choice.
- [ ] **Step 6:** Regenerate, export, run the contract, every sheet check, ERC and the tests. Expected: PASS. ERC shows no `<src>_DAC` error; only `PD1_COMP`, `PD2_COMP` and `CAM_FRAME_*` remain from the transitional list.
- [ ] **Step 7: Commit:** `Rev B fiber: booth-fiber sheet, MCU, 8 DAC channels, hub and speaker links`.

### Task 5: Schematic — the single-line ST ports: PD edges, frame-time, eye-box barcode, Juicer (standard)

**Files:**
- Modify: `gen_breakout_booth_fiber.py`, `gen_breakout_comparators.py` (U76's frame-time block out), `gen_breakout_pi_interface.py` (J17B out; U74 ch4), `gen_breakout_taskpc_digital.py` (J6 out; R203 out), and the sheet that places J5 (J5B out); their checks; `tests/hardware/test_booth_fiber.py`; both BOM CSVs

**Interfaces:**
- Consumes: Task 4's `st_transmitter` and `st_receiver`.
- Produces:
  - **PD1 and PD2 edges:** two HFBR-2412TZ positions driving `PD1_COMP` and `PD2_COMP`, which keep every consumer (J7 pins 38/40, U11, U73, U14). An inverter follows each receiver if the 2412TZ pulls low on light, so that dark reads "no light" (`PD*_COMP` low). Read the polarity from the datasheet.
  - **Eye frame-time:** an HFBR-2412TZ position onto `CAM_FRAME_EYE`, replacing J17B and U76's EYE section (R211–R215, D45). Its pull-up and sense follow `frame-time-inputs.md` and `[flir_bfs_gpio]`, so that dark or unpowered reads the line's idle level.
  - **Behaviour frame-time, reserved:** an HFBR-2412TZ position onto `CAM_FRAME_BEH` (DNP allowed), replacing J6B and U76's BEH section (R216–R220, D46). Its pull-up is fitted, so a DNP receiver reads idle. U76, R209, R210 and C160 go when both sections are gone.
  - **Eye-box barcode:** U74 Y4 (pin 14, from A4 pin 6 on `BARCODE_RAW`) → `BARCODE_EYE_BUF` → `st_transmitter`. K-2's family covers it.
  - **Juicer:**
    - reward Tx from `RWD_DLVR`, light = dose. It is gated from a spare U10 channel (A-inputs tied to DGND today), and J6A and R203 go;
    - witness Rx onto `RWD_WIT_CLAMP`, the existing 15 kΩ R265 to +3V3, D49 and U7 → GPIO18. R264 and J5B go; J5A stays (J5's port B becomes a spare);
    - status Rx → pull-up → a second MCP2221A's URx. That part's USB goes to a new rack-side USB receptacle (`J60`), for the task PC.

- [ ] **Step 1: Write the failing tests:**
  - `test_st_receivers_dark_and_unpowered_levels`: for each receiver position, model the output both dark (off) and with `+5V_FIB` absent (high impedance), with the pull-ups and any inverter from the netlist. Assert each line's level against a table:

    | Line | Dark or unpowered reads |
    |---|---|
    | PD1, PD2 | LOW ("no light") |
    | `CAM_FRAME_EYE`, `CAM_FRAME_BEH` | the idle level from `frame-time-inputs.md` |
    | `HUB_RX` | the MCU's link-lost state (the firmware plan reads it) |
    | witness | HIGH (fault) |
    | status | HIGH (idle mark) |

    Controls: a missing pull-up fails; an inverted sense fails.
  - `test_reward_tx_dark_when_off`: with the board unpowered, or `RWD_DLVR` low, or the driver's input floating, the reward LED carries no current (its driver's off state is pulled by a fitted part).
  - `test_eye_barcode_tx`: `U74` pin 6 is on `BARCODE_RAW`, pin 14 on `BARCODE_EYE_BUF`, and an HFBR-1414TZ is driven from it. Channels 0–3 are unchanged.
  - `test_removed_electrical_paths`: J6, J20, J57 and U76 are absent; J17 and J5 have exactly one used port each; no net named `*_BNC` remains for the reward, witness or frame-time lines.
  - `test_juicer_positions_present`: three ST positions, on `RWD_DLVR`, `RWD_WIT_CLAMP` and the status UART. The second MCP2221A's USB pins reach J60.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** everything except the Juicer's sense-setting parts. Fit the reward driver's off-state pull-down now; it is "dark = no dose" in any sense. Rule each pull-up value and each inverter.
- [ ] **Step 4: The Juicer senses. STOP if wl-juicer's draft interface change has not arrived.** Ask the controller whether it has; the repository is `/Users/jakewesterberg/GitHub/wl-juicer`.
  - When it has, fit the witness and status pull-ups and the reward driver polarity it confirms.
  - Write the fault table (board off, power-up, a dead LED driver, a pulled fiber, ambient light into an open port; AMD2 anti-goal 1) into `constraints.md`, with `test_juicer_fault_table` covering every row the board controls.
  - Until then, the tests in Step 1 for the witness and status rows are marked `xfail(strict=True, reason="awaiting wl-juicer senses")`, and the plan continues with Task 6.
- [ ] **Step 5:** Regenerate, export, run the contract, the checks, ERC (Expected: 0 errors; the transitional list is empty) and `python3 -m pytest tests/hardware -q`.
- [ ] **Step 6: Commit:** `Rev B fiber: PD edges, frame-time, eye-box barcode and Juicer on ST`.

### Task 6: Schematic — the fused +5 V fiber branch and the budgets (standard)

**Files:**
- Modify: `hardware/gen/gen_breakout_power.py` (+ check), `gen_breakout_booth_fiber.py`, `hardware/datasheet-params.toml` (`[plus5v_budget]`, `[pm12v_budget]`, new `[plus5v_fib_budget]`, `[m12_inlet]` note), `tests/hardware/test_netlist.py`, both BOM CSVs, rulings file

**Interfaces:**
- Consumes: Task 4's and Task 5's load lists.
- Produces: `+5V_FIB`, fed from `P5_RAW` (J1 pin 3) through a new fuse **F6** and a reverse-protection diode like D3. F4, the existing `+5V` rail and R179's LED window are unchanged (AMD2 goal 8). Also the external supply's new +5 V rating, stated in the TOML and the fab README.

- [ ] **Step 1: Write the failing tests:**
  - `test_fib_branch_isolated_from_plus5v`: no part has pins on both `+5V` and `+5V_FIB` other than the branch's own fuse and diode path from `P5_RAW`. Every ST part, the MCU's regulator, the DACs' digital supply, the audio ADC and the second MCP2221A are on `+5V_FIB` or its derived rail.
  - `test_fib_fuse_margin`: F6's hold current is at least 1.5× `[plus5v_fib_budget]`'s maximum, summed from:
    - each lit transmitter (`[hfbr_1414tz]`, at its drive current);
    - each lit receiver (`[hfbr_2412tz]`);
    - the MCU, the DAC digital side, the audio ADC and the MCP2221A, each at its datasheet maximum.

    The voltage drop at that current keeps each part inside its supply range.
  - `test_m12_contact_current`: the +5 V contact's total (`[plus5v_budget]` max + `[plus5v_fib_budget]` max) is below `[m12_inlet] rated_current_a` (4.0 A) with the stated margin. Otherwise the test names the second contact the pinout must give +5 V.
  - `test_plus5v_budget_unchanged`: `[plus5v_budget]`'s figures, F4 and R179's window are unchanged except Task 3's '541 output.
  - `test_pm12v_budget_within_fuses`: now includes the DACs' analog supplies.
  - `test_fiber_branch_off_does_not_load_i2c`: with `+5V_FIB` absent, every pin on `I2C_SCL`/`I2C_SDA` from the fiber branch is high impedance by `[rp2350]` (or by Task 4's isolator).
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** F6, the diode, a test point, and the MCU's 3.3 V regulator on `+5V_FIB`. State the new external supply rating (+5 V current) and check the M12 pinout against `[m12_inlet]`. Write the ruling.
- [ ] **Step 4:** Regenerate, export, contract, checks, ERC and `python3 -m pytest tests/hardware -q`. Expected: PASS (bar Task 5's strict xfails).
- [ ] **Step 5: Commit:** `Rev B fiber: fused +5 V fiber branch, budgets, supply rating`.

### Task 7: Underside mounting — mirrored footprints, pin maps by test, the CPL side (most capable)

**Files:**
- Modify: `hardware/gen/kicad_pcb.py` (`Board.place`), `hardware/gen/export_fab.py` (`pcbway()`, module docstring)
- Create: `tests/hardware/test_underside_mount.py`
- Modify: `tests/hardware/test_export_fab.py`

**Interfaces:**
- Produces: `Board.place(..., layer="B.Cu", ...)` writes the footprint as pcbnew's own flip would. The layers are swapped F↔B, and the local coordinates and rotations are mirrored as pcbnew stores them. So `check_breakout_placement.read_board` and `place_point(x, y, rot, lx, ly)` give true pad positions with no B-side special case.
- Produces: `pcbway()` lists each underside through-hole connector in `breakout-cpl-pcbway.csv` with Layer `Bottom` and BOM Type `THT`.

- [ ] **Step 1: Write the failing tests** (pcbnew ones under `test_breakout_placement.py`'s `needs_kicad` marker):
  - `test_underside_pads_match_pcbnew_flip`: for `wl-sync:MDR68_Male_RightAngle` and J19's DSUB-37 footprint, at rotations 0/90/180/270, every pad's absolute position from `Board.place(..., layer="B.Cu")` equals pcbnew's `Flip` with its default direction, then `SetPosition` and `SetOrientation`, within 0.001 mm. The courtyard corners must match too.
  - `test_underside_contact_1_side`: an underside MDR68 on a horizontal rack edge, viewed from the component side with the edge up, has contact 1 at the **left** (`[mdr68] pin1_side_edge_up = "right"` on top, mirrored), and contact 36 in the row nearest the edge. The DB37 likewise.
  - `test_underside_rows_keep_their_edge_datum`: the nearest tail row is 5.10 mm (`MDR_ROW1_TO_EDGE_MM`) from the edge.
  - `test_pcbway_cpl_lists_underside_tht_as_bottom`, with the control that a top THT part is absent from the CPL.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement** the flip (the footprint's texts move to B.SilkS/B.Fab with the `mirror` justify pcbnew writes, which the test compares too) and the CPL rows. The docstring says AMD1 §4 asks for the side column, and PCBWay's page asks for SMD parts only.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_underside_mount.py tests/hardware/test_export_fab.py -q`. Expected: PASS.
- [ ] **Step 5: Commit:** `Underside through-hole mounting: pcbnew-exact flip, pin-map tests, CPL side`.

### Task 8: Floorplan, panel elevations and re-derived rules (most capable)

**Files:**
- Modify:
  - `hardware/breakout/floorplan.md`: new **§S, "Rev B three-sided, booth on fiber (2026-12-14)"**, superseding §R where they differ;
  - `hardware/breakout/panel-elevations.md`: new **§S**;
  - `hardware/breakout/constraints.md`: new **§13**, and notes on S-2, M-2–M-5, M-7, M-9, M-13, M-16, X-2, X-4, X-5, X-8, G-2, G-5, G-10, G-11, G-17, K-5, K-17 and X-10;
  - the rulings file; `hardware/datasheet-params.toml` only for new sourced figures.

**Interfaces:**
- Produces, for Task 9: §S.1, a table with one row per constant and its source:
  - the outline, `BOARD_W` and `BOARD_H` (≤ 250);
  - the regions and `SPLIT_X`; the NI and Intan islands; `CORRIDOR_Y`;
  - the side orders: `RACK_TOP_ORDER`, `RACK_BOTTOM_ORDER`, `BOOTH_ORDER` and `PI_ORDER`, each connector with its centre and side (F/B);
  - the IO Board's outline, rotation, holes (H1/H2) and keep-out;
  - `MOUNTING_HOLES`, the fiducials, the LED windows and LEDs, `J4_PAD_CENTRE`, the M12, the post, the star cluster and the standoff.

- [ ] **Step 1: Sides** (AMD1 §3.2 as amended by AMD2 §3):
  - **Rack side:**
    - J36, J45, J2, J3 and J19;
    - the three Intan bodies;
    - J58, J59 and J5;
    - **J13, J15 and J17** (camera sync ×5, moved from the booth side);
    - **J60** (Juicer status USB);
    - the M12 and the post.
  - **Booth side: 11 ST positions, all on +5 V/DGND parts:**
    - hub ×2;
    - the PD1 and PD2 edges;
    - speaker, reward, witness and status;
    - eye barcode and eye frame-time;
    - the reserved behaviour frame-time.

    Choose their order along the side (AMD2 §7), grouped so each line's driver or consumer is nearest its port (the 2026-12-09 rule).
  - **Pi side:** the IO Board's ports, the Pi power button, J4 and the LED window(s).
  - The booth edge is now wholly DGND, and the analog region need not reach it. Re-derive the ground-change-per-edge rule: each edge has exactly one change, or none.
- [ ] **Step 2: The two rack rows.**
  - Top and underside connectors share one edge datum (M-9). Their tail fields therefore share a band: MDR68 rows 5.10–10.8 mm (`[mdr68]`); DB37 10.22–13.06 mm (`[wurth_618037231421]`); BNC pads 5.56–14.45 mm (`[bnc_dual_isolated]`).
  - Two connectors on opposite sides may overlap in x only where no hole of one lies within the hole-to-hole clearance of the other's.
  - Compute the rack length from the TOML, now with the three extra dual BNCs (about 54 mm, AMD2 §3) and J60.
  - J36 and J45 stay over their islands. Prefer the MDR68s underside before J19 (12.55 mm `flange_height_mm` against 9.10 mm `body_height_mm`).
  - **If the best run exceeds 330 mm, stop** and ask the user through the question dialog, with the figures. Options: accept it (the ceiling is 500); move the M12 and the post to the Pi side (AMD1 §3.3); or another split.
- [ ] **Step 3: Booth length.** 11 ST positions at the pitch the HFBR nut and the ST housing allow (`[hfbr_st_nut]`, `[hfbr_1414tz]`; AMD2 §3 estimates about 15 mm). State the panel wall: the ST thread allows ≤ 2.8 mm, against `PANEL_THICKNESS_MM = 3.0`. Choose a thinner booth panel or a counterbore, and rule it.
- [ ] **Step 4: Depth and standoff.**
  - `BOARD_H` holds:
    - the IO Board, turned so its 160 mm port edge faces the Pi side, wholly over DGND (X-2);
    - the NI and Intan straddler lines;
    - the DAC and audio-ADC straddlers;
    - the analog region.
  - Set the standoff from the underside bodies' heights.
  - Report the analog run length (DACs to `J36`; it replaces AMD1's booth-to-`J36` figure).
- [ ] **Step 5: Rulings** (158 onward), each with old reason, new geometry and new rule:
  - the frame;
  - the underside connectors;
  - the star cluster and G-10's corridor (G-2, G-5);
  - G-11's crossing list: the DACs' SPI and the ADC's I²S cross at their straddlers, or in the corridor;
  - **J59's home** in DGND beside the split at the rack edge (K-2), with `A_ACC_CAM` and its AGND shell crossing in the corridor;
  - G-17: `AO_GND_TPC` now runs from J2 to the internal receivers and the ADC;
  - the H1/H2 keep-outs per ruling 81, closing ruling 154's deferral;
  - the LEDs and their windows;
  - K-17/X-10: the mic filters (U23 and mic 2's OPA4197) farthest from the fans, U2 and U63, with the distances;
  - **the optical ports' bonding** (AMD2 §4): bonded to, or isolated from, the panel by the ground the part sits on and by what the HFBR datasheet says the metal port connects to, by the same rule as AMD1's sub-plates;
  - **caps on unused optical ports** (AMD2 §4), named for Tasks 16 and 17.
- [ ] **Step 6: Self-check list** under §S.1:
  - every BNC and MDR68 keeps its ground;
  - the IO Board is in DGND;
  - each edge's ground changes are as ruled;
  - the outline is inside 250 × 500;
  - no copper crosses the booth side (AMD2 anti-goal 3).
- [ ] **Step 7: Commit:** `Rev B fiber: floorplan, panel elevations, re-derived rules`.

### Task 9: Placement geometry and the placed board (most capable)

**Files:**
- Modify: `hardware/gen/check_breakout_placement.py`:
  - `BOARD_W`, `BOARD_H`, `REGIONS`, `SPLIT_X`, the islands and `CORRIDOR_Y`;
  - `PANEL` becomes `ref -> (side, centre, layer)`, and `FRONT_ORDER`/`BACK_ORDER` become `SIDE_ORDERS: dict[str, list[str]]`;
  - `BNC_GROUPS`, `LED_WINDOWS`, `FRONT_LEDS` → `PANEL_LEDS`, `J4_PAD_CENTRE`, `IO_BOARD_OUTLINE`, `IO_BOARD_HOLES` (with keep-outs), `MOUNTING_HOLES` and `FIDUCIALS`;
  - `STRADDLERS` gains the DACs and the audio ADC; `DECLARED_HOME`, `FOREIGN_SEED_PADS` and `EXPECTED_CROSSINGS` follow from Task 8's rulings;
  - check 3: every panel connector (BNC, MDR68, DB37, ST) on its edge datum, M-9.
- Modify:
  - `hardware/gen/gen_breakout_pcb.py`: `panel_anchor()` handles four edges, the B side and the ST datum; `ANCHORS`, `OWNER_OVERRIDE`, `NI_OPTO_Y`, `LED_COL_X`, `FE_Y`, `LOCKUP_AT` and the IO Board outline are re-derived;
  - `hardware/breakout/placement.md`; `tests/hardware/test_breakout_placement.py`.

**Interfaces:**
- Consumes: Task 8's §S.1; Task 7's `Board.place(layer="B.Cu")`; the contract after Task 6.
- Produces: `build/route/placed/breakout.kicad_pcb`, which passes `run_checks()`.

- [ ] **Step 1: Write the failing tests.** Replace the two-edge tests (`test_outline_is_rev_b`, `test_back_order_board_frame`, `test_front_order_board_frame`, `test_each_edge_one_ground_change`, `test_mounting_holes_and_fiducials_are_rev_b`) with:
  - `test_outline_is_three_sided`;
  - `test_sides_carry_what_amd2_lists`: the exact sets per side from Task 8 Step 1;
  - `test_booth_side_is_fiber_only`: every booth-side panel part is an HFBR-1414TZ or HFBR-2412TZ position, and no copper-cable connector stands on it;
  - `test_each_side_ground_changes_as_ruled`;
  - `test_every_panel_connector_on_its_edge_datum`;
  - `test_rack_rows_through_holes_clear`, with a control that moves an underside MDR68 5 mm and fails;
  - `test_underside_parts_are_on_b`;
  - `test_io_board_ports_face_the_pi_side`;
  - `test_h1_h2_keepouts`;
  - `test_acc_barcode_body_home` (K-2);
  - `test_converters_straddle_the_split`: each DAC's and the audio ADC's AGND pins are in AGND and DGND pins in DGND;
  - `test_mic_filters_far_from_fans` (K-17/X-10, which the judge marks "not implemented");
  - `test_no_two_edge_geometry_left`: grep `judge_layout.py`, `check_breakout_placement.py`, `gen_breakout_pcb.py` and `hardware/gen/route/stages/*.py` for the rev B two-edge literals (425.0, the 180.0 board size, `SPLIT_X = 172`, `CORRIDOR_Y = (16.0, 70.0)`, `IO_BOARD_OUTLINE = (0.0, 0.0, 160.0, 90.0)`, `(27.5, 77.0)`, `(149.0, 77.0)`, `LOCKUP_AT = (412.0, 104.0)`, every rev B `MOUNTING_HOLES` coordinate). Expected: none.
  - Kept, re-pointed: `test_ordered_groups_stand_in_the_order_they_serve` (ruling 110), `test_leds_under_their_windows`, `test_fiducials`, `test_mounting_holes`, and every `*_fails` control.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Set the constants and anchors.**
  - Place the ICs and straddlers to `constraints.md`, with each anchor's reason in `placement.md` §7.
  - Every ST line's driver or consumer sits beside its port, and the MCU sits between the hub/speaker ports and the DACs.
  - Put every repeated, ordered group in pin order (the 2026-12-09 rule).
- [ ] **Step 4: Run** `python3 hardware/gen/gen_breakout_pcb.py --out build/route/placed && python3 hardware/gen/check_breakout_placement.py build/route/placed/breakout.kicad_pcb && python3 -m pytest tests/hardware/test_breakout_placement.py tests/hardware/test_underside_mount.py -q`. Expected: `placement PASS`; all PASS.
- [ ] **Step 5: Commit:** `Rev B fiber placement: outline, sides, two rack rows, booth on ST, anchors`.

### Task 10: Rules, net classes and the judge for the new layout (standard)

**Files:**
- Modify: `hardware/gen/judge_layout.py`:
  - `SHIELD_NETS` loses every `*_SHLD`/`*_SHLD_IN` net Task 2 removed;
  - `CONNECTOR_REFS` gains J58 and J59 (K-19);
  - the K-2 family (`BARCODE_*`/`CAM_SYNC_*`) already covers `BARCODE_CAM*` and `BARCODE_EYE_BUF`;
  - `S8_LISTED` and `K35_EXCEPTIONS` are emptied until Task 14;
  - `READINGS` entries whose clause moved are updated.
- Modify: `gen_breakout_pcb.net_class_of()` and `rules_text()` (the `*_DAC` and `*_CAM` nets ANALOG; the ST drive loops given the width their current needs; the SPI and I²S nets DIGITAL); `tests/hardware/test_judge_layout.py`

**Interfaces:**
- Produces: a judge whose partial run on the placed board PASSes every PLACEMENT, REGION and NET-LISTS gate.

- [ ] **Step 1: Write the failing tests:**
  - `test_shield_nets_follow_the_netlist`: every `SHIELD_NETS` entry exists in the contract;
  - `test_judge_no_misc1`;
  - `test_new_nets_classed`;
  - `test_st_drive_width`: each transmitter loop's class width carries `[hfbr_1414tz]`'s drive current at the rules file's current density;
  - `test_s8_and_k35_lists_empty_until_routed`;
  - `test_judge_partial_on_placed_three_sided`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Every geometric constant is imported from `check_breakout_placement` or computed.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_judge_layout.py -q`. Expected: PASS.
- [ ] **Step 5: Commit:** `Judge and rules for the three-sided fiber board`.

### Task 11: Stages 02–10 re-cut for the new outline (most capable)

Each stage module keeps its job, its `DUE` list and its order. Its geometry is re-derived from `check_breakout_placement`, never retyped. A stage the new layout empties becomes a no-op that keeps `DUE`. New nets (the SPI and I²S buses, the ST lines) go in the stage whose job they share: stage 06 for `BARCODE_EYE_BUF` with the barcode, stage 07 for crossings, and stage 08/09 for the `*_DAC` nets.

The protocol is rev B's:
1. `python3 hardware/gen/route_breakout.py route N`.
2. The route file reaches `routes/` only if the build succeeds.
3. The partial judge shows every ID in `due.txt` PASS.
4. Earlier stages' copper stays identical unless the stage's ruling says otherwise.

**Files:**
- Modify: `hardware/gen/route/stages/s02_planes.py` … `s10_comparators.py` and their helpers (`escape.py`, `ni_island.py`, `pad_vias.py`, `plane_ways.py`); `hardware/breakout/routes/stage-02.json` … `stage-10.json`, `built.json`, `complete.nets`, `touched.nets`, `due.txt`; `tests/hardware/test_route_breakout.py`

**Interfaces:**
- Consumes: Tasks 9 and 10.
- Produces: the stage-10 board (`route_breakout.py build --through 10`), from which Tasks 12 and 13 both start. Its `placement_sha256` goes in the ledger.

- [ ] **Step 1:** `git rm` `routes/stage-11.json` to `stage-13.json`; they are rev B's copper.
- [ ] **Step 2:** For each N in 2..10:
  - re-plan `sNN`;
  - update its `test_stage_NN_*` (FAIL);
  - `route N`; the partial judge; the test (PASS);
  - commit `Rev B fiber stage NN: <name>`.

  Stages 08 and 09 are the riskiest (rev A's capacity walls). **Stall rule:** three driver runs without a clean partial judge means stop and report through the question dialog. Name the options: a placement change, a ruling, or more runs.
- [ ] **Step 3:** `build --through 10` and the partial judge. Expected: exit 0; unrouted 0 over `complete.nets`.

### Task 12: Arm A — our driver, stages 11–13 (most capable; runs beside Task 13)

**Files:** `s11_remaining_digital.py`, `s12_rails_fan.py`, `s13_final.py`; `routes/stage-11.json` to `stage-13.json`; their tests. `s12_rails_fan` carries `+5V_FIB`.

**Interfaces:** Consumes Task 11's stage-10 board. Produces Arm A's board, its full-judge output, its DRC count and its finished-net count (0).

- [ ] **Step 1:** Route stages 11–13 as in Task 11 Step 2, stall rule included. Then `build` and the full judge. Expected: exit 0, or failures listed by ID; nothing is waived beyond G-1 and K-23.
- [ ] **Step 2:** Run DRC with parity into the report. Commit per stage.

### Task 13: Arm B — KiCadRoutingTools from the same stage-10 board (most capable; runs beside Task 12)

**Files (outside the repository until Arm B wins):**
- a worktree on local branch `breakout-rev-b-krt-3s-wip` from Task 11's last commit, working in `hardware/breakout/bakeoff/krt-3s/`;
- KRT-3's tools copied from `git show 29f5616:hardware/breakout/bakeoff/krt6/tools/` (`apply.py`, `heal.py`, `grade.sh`, the chain scripts).

**Interfaces:** Consumes Task 11's stage-10 board and rules. Produces Arm B's board (KRT's copper as stage 11's `fixed()`, the `ni_island` precedent, with our driver finishing 11–13), its full-judge output, its DRC count, and **the number of nets our driver had to finish**.

- [ ] **Step 1:** Build through stage 10 in the worktree, and confirm the `placement_sha256` equals Task 11's.
- [ ] **Step 2:** Use the §4 stack: In1 and In4 forbidden; In2 and In3 open, with N-17's facing-layer limits checked after. Run with `--no-fix-drc-settings`, laying our K-33 legs first. KRT-3's 139/143 predicts nothing.
- [ ] **Step 3:** Route, and grade each run with the partial judge. Keep at most three routers at once; kill only your own PIDs.
- [ ] **Step 4:** Convert the copper (`apply.py`, `heal.py`), let our driver finish under the stall rule, then run the full judge and DRC.
- [ ] **Step 5:** Commit on the local branch only, and report the figures.

### Task 14: The winner, and the coordinate-bound rulings recomputed (most capable)

**Files:** `judge_layout.py` (`S8_LISTED`, `K35_EXCEPTIONS`), rulings file, `constraints.md` (S-8, K-35), `hardware/breakout/bakeoff/bakeoff-report.md` (new **§9, "Rev B three-sided fiber (2026-12-14): the fork at stage 11"**), `tests/hardware/test_judge_layout.py`; and, if Arm B wins, `routes/stage-11.json` to `stage-13.json`, imported through the driver.

**Interfaces:** Consumes Tasks 12 and 13. Produces the committed routed `hardware/breakout/breakout.kicad_pcb`.

- [ ] **Step 1: Recompute on each arm's board.**
  - **S-8 (ruling 131):** list each connector pin on thin copper, with its net, layer, measured floor less 0.01 mm, reason and what it feeds.
  - **K-35 (ruling 138):** measure every optocoupler supply pin to its bypass. Keep 5.0 mm; any named exception needs a ruling with its measured figure.
  - Tests: `test_s8_listed_entries_are_used` and `test_k35_exceptions_measured`, each with a control.
- [ ] **Step 2: Apply AMD1 §3.4 exactly:**
  1. the full judge must exit 0;
  2. then the fewest accepted DRC items;
  3. then the fewest nets our driver had to finish;
  4. on a tie, ours.
- [ ] **Step 3: Write §9:** both arms' figures, and where the loser is kept. If ours loses, under `hardware/breakout/bakeoff/revb-3s/ours/`. If KRT loses, it stays on its local branch.
- [ ] **Step 4:** `build`; the full judge. Expected: exit 0. Commit: `Rev B fiber: routed board (<arm>), rulings 131/138 recomputed`.

### Task 15: Gates (standard)

- [ ] **Step 1: Run every gate.**
  - DRC with parity, into `hardware/breakout/drc.rpt`;
  - ERC, into `erc.rpt`;
  - the full judge;
  - `python3 -m pytest -q`;
  - the CI-safe check;
  - `ignored_rules` and `ignored_dru_rules` (rulings 142, 143).

  Expected:
  - DRC: only `silk_edge_clearance` × `2 * len(STRADDLERS)` (the DAC and ADC straddlers raise the count, which follows the formula), and 0 unconnected;
  - parity: 0 errors, and warnings only of the classes ruling 137 names;
  - ERC: 0 errors; the judge exits 0;
  - the suite passes, except the fab and enclosure tests Tasks 16 and 17 own (listed by name) and Task 5's strict xfails if the Juicer senses are still pending.
- [ ] **Step 2: Commit:** `Rev B fiber: gates pass`.

### Task 16: Fab outputs and BOM (standard)

**Files:** `hardware/breakout/fab/jlc-parts.csv` (rows for every new MPN), `hardware/breakout/fab/` (by `python3 hardware/gen/export_fab.py`), `hardware/breakout/fab/README.md`, `tests/hardware/test_export_fab.py`

- [ ] **Step 1: Write the failing tests:**
  - `test_bom_revb3_lines`:
    - Task 2's MPNs for R48–R51 and mic 2's twins;
    - the HFBR-1414TZ and HFBR-2412TZ by Broadcom MPN, with the reserved behaviour receiver marked DNP if unfitted;
    - the MCU, the DACs, the audio ADC, the second MCP2221A, F6 and J60;
    - J58 and J59 as Amphenol RF 031-6575;
    - no removed part (J6, J20, J22, J24, J26, J29, J57, U22, U28, U76).
  - `test_fab_readme_names_underside_tht`.
  - `test_fab_readme_caps_unused_optical_ports`: README §0 says every unused optical port takes a dust cap, naming the DNP position(s) and the cap part.
  - `test_fab_readme_states_supply_and_firmware`: README §0 states the external supply's new +5 V rating, and that the MCU ships unprogrammed (its firmware is a later plan).
  - `test_outline_within_pcbway_assembly_max`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Update the map and run `export_fab.py`.** README §0 notes:
  - the underside connectors;
  - the 250 × 500 mm maximum, which the quote confirms;
  - the board size;
  - the MDR68s are PCBWay-sourced (ruling 152);
  - the caps;
  - the supply rating;
  - the MCU is unprogrammed.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_export_fab.py tests/hardware/test_bom_matches_netlist.py -q`, then the full suite. Expected: PASS, bar Task 17's tests.
- [ ] **Step 5: Commit:** `Rev B fiber: fab outputs and BOM`.

### Task 17: Enclosure, three sides (most capable)

**Files:** `hardware/enclosure/gen_enclosure.py`, `hardware/enclosure/README.md`, `hardware/enclosure/out/`, `tests/hardware/test_enclosure.py`

**Interfaces:**
- Produces: `build(pcb_text=None, params=None) -> dict`, with faces `rack`, `booth`, `pi` and the fourth end, and `FACE_FILES` to match.
  - **The rack panel:** two rows, including J13, J15, J17 and J60.
  - **The booth panel:** 11 ST holes at the thread and anti-rotation size from `[hfbr_st_nut]`, in a wall ≤ 2.8 mm or with counterbores (Task 8's ruling).
  - **The Pi side:** cutouts for the IO Board's ports, the Pi button, J4 and the LED window(s).

- [ ] **Step 1: Write the failing tests.** Re-point `test_panel_cutouts_match_board`, `test_cm5_ports_cut_out`, `test_shell_insulation_listed`, `test_io_board_standoffs_nylon`, `test_outputs_current` and `test_unsourced_listed_in_readme`, and add:
  - `test_rack_panel_two_rows`;
  - `test_booth_panel_st_holes`: each ST hole is at its board centre, and the booth wall (or counterbore) is ≤ 2.8 mm at each;
  - `test_optical_port_bonding_as_ruled` (AMD2 §4);
  - `test_hardware_list_caps_unused_optical_ports`;
  - `test_pi_side_carries_ports_buttons_and_leds`;
  - `test_box_fits_shelf_and_pcbway_board`;
  - **one test per AMD1 §6 finding:**
    - `test_no_flange_or_return_enters_board_or_io_board`;
    - `test_no_bare_literals` (an AST scan; the allow-list is 0, 1, 2, 0.5);
    - `test_narrow_webs_listed_and_cuttable` (`MIN_WEB`; the M12 anti-rotation web; a lip under `LIP_SCREW_MIN` zeroed and listed);
    - `test_led_windows_see_their_leds`;
    - `test_bnc_insulation_text_bushing_to_metal`;
    - `test_ruled_positions`;
    - `test_tray_drawn`;
    - `test_build_keeps_no_module_state`;
    - `test_cm5_cooler_stated_once`.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** The construction:
  - a folded-aluminium tray and lid (AMD1 §7);
  - the rack panel on insulating sub-plates (ruling R8), with J19 per ruling 155;
  - the IO Board on nylon at H1/H2 (ruling 154);
  - the optical ports bonded or isolated per Task 8.

  Record new judgment values with `unsourced(...)`, and keep the PDF colours in the lab hex values.
- [ ] **Step 4: Run** `python3 hardware/enclosure/gen_enclosure.py && python3 -m pytest tests/hardware/test_enclosure.py -q`, then the full suite. Expected: PASS.
- [ ] **Step 5: Commit:** `Rev B fiber: enclosure, three sides, review findings as tests`.

### Task 18: Pre-fab check of what changed (standard)

**Files:** Create (git-ignored, main checkout) `/Users/jakewesterberg/GitHub/wl-sync/.superpowers/sdd/2026-11-22-breakout-routing/prefab/revb-3s/REPORT.md`, with decks under `prefab/spice/revb-3s/`

- [ ] **Step 1: SPICE the mic filter** (pattern: `prefab/spice/04_mic_filter/`), for mic 1 and mic 2, driven from an ideal source in place of the DAC.
  - **Pass:** f−3dB 19.9 kHz, Q 0.548 and 1.306, passband peaking 0.05 dB, each within ±2 %.
  - **Control:** R48 at 12.1k fails.
- [ ] **Step 2: The sentinel and the stages.** For each of the 8 channels, simulate or calculate the NI pin's voltage at −5.0 V, at DAC full scale, and through the step between them. The step must settle within one NI sample at the recording rate, with no overshoot past the NI's range. Also check:
  - PD1 and PD2 at `[intan_rhs]`'s analog in;
  - `ACC_TRIG`'s state from the LM339 model with its input below V−.

  Use the DAC model or a BEH model from `[hub_dac]`, labelled as such.
- [ ] **Step 3: SPICE the copy buffers:** each follower and its 100 Ω into the cable and the camera DAQ's differential ±5 V input, at full swing and 20 kHz. **Pass:** gain 1.000 ± 0.1 %, and no peaking over 0.5 dB to 200 kHz. Also check the barcode copy's edge through 47 Ω into the cable.
- [ ] **Step 4: ST drive and pull-ups.**
  - **Each transmitter:** drive current from the supply's minimum to maximum, the LED's V_F range and the driver's on-voltage, against `[hfbr_1414tz]`'s recommended current and absolute maximum. Also the optical power at the link's worst-case fiber length against the receiver's sensitivity.
  - **Each receiver:** pull-up against the output's sink current and the consumer's V_IL/V_IH, and the rise time with the trace and input capacitance at the line's rate. The hub link's rate is set by the firmware plan; state the maximum this pull-up allows, against `[hfbr_2412tz]`'s data rate.
  - Calculation is enough where SPICE adds nothing.
- [ ] **Step 5: Footprints against drawings:**
  - the MDR68 against `prefab/datasheets/mh-3700-0121-01/MH_3700-0121-01.pdf` (sha256 = `[mdr68] document_sha256`);
  - J19 against `prefab/datasheets/wurth-618037231421/618037231421.pdf`;
  - J58 and J59 against `[bnc_dual_isolated]`;
  - **each new part** against its datasheet: HFBR-1414TZ, HFBR-2412TZ, the MCU, the DACs, the audio ADC, the MCP2221A's package, the crystal, F6 and J60.
- [ ] **Step 6: Underside pin maps.** For each underside connector, read its placed pads with pcbnew. Confirm contacts 1, 34, 35 and 68 (DB37: 1, 19, 20, 37) against the drawing turned 180° about the mating axis, and against `[ni_shc68_68_epm]`.
- [ ] **Step 7:** Record the verdict in REPORT.md and the ledger. No commit (git-ignored).

### Task 19: Close-out (cheap)

**Files:** `docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md` (dated "Amended 2026-12-13 and 2026-12-14" lines at §2 and §3.3, pointing to AMD1 and AMD2), `wl.yaml` (`status`; `learnings:` with `docs/learnings.md` if a lesson was paid for; `export-fab`'s `forked_from.commit` if Step 3 lands), the ledger `.superpowers/sdd/2026-12-07-breakout-rev-b/progress.md`

- [ ] **Step 1:** Write the docs and the ledger's close-out entry. Include:
  - the rack length, depth and analog run;
  - the winning arm;
  - every ruling number;
  - the Juicer senses' state;
  - the supply rating.
- [ ] **Step 2: Record the firmware plan as the next piece of work.** The MCU's firmware covers the hub and speaker framing, the DAC sentinel on link loss, and the I²C status. It is real-time code, so it is in Rust per the lab rule, in this repository, as a separate later plan (AMD2 goals 2 and 4). The board ships with the MCU unprogrammed.
- [ ] **Step 3: Prepare the wl-pcbr fix, and do not push it.** In `~/GitHub/wl-pcbr`, on a local branch:
  - port `copper_layers()` and `check_copper()` into `wl_pcbr/export_fab.py`, whose `LAYERS` and `GERBERS` are four-layer;
  - port the B-side THT CPL rule, or record the decision not to;
  - add tests in `tests/test_export_fab.py`, and run its suite and `wl-check`.
- [ ] **Step 4:** `wl-check` and the full suite here. Expected: `wl.yaml: no findings`; all pass. Commit: `Rev B fiber: close-out`.
- [ ] **Step 5:** Ask the user through the question dialog whether to merge `breakout-rev-b` to main and push wl-sync and the wl-pcbr branch. If the Juicer senses are still pending, say so in the question: the box cannot dose until they land, per AMD2 goal 6. The PCBWay upload and the order are theirs.
