# Breakout rev B, three-sided box: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild rev B as a free-standing box with connectors on three sides (rack, booth, Pi), a second microphone, a 20 kHz mic filter and camera-PC copies, through the existing scripted pipeline, to a board that passes the judge, DRC/ERC and the full suite and has PCBWay fab outputs and a three-sided enclosure.

**Architecture:**
- **Pipeline (unchanged):** the sheet generators (`hardware/gen/gen_breakout_*.py`), then the netlist and its contract, then placement (`gen_breakout_pcb.py`, its geometry imported from `check_breakout_placement.py`), then the staged router (`route_breakout.py build|route N`, stage modules `hardware/gen/route/stages/sNN_*.py`, route files `hardware/breakout/routes/stage-NN.json`, hash-locked by `placement_sha256`), then `judge_layout.py`, DRC/ERC, `export_fab.py` and `hardware/enclosure/gen_enclosure.py`.
- **What changes:** four sheets' parts, the placement geometry (three sides, a rack edge in two rows with underside through-hole connectors), every route stage (re-cut for the new outline), and the enclosure.
- **The routing trial:** stages 02–10 are ours. From the same stage-10 board, Arm A (our driver, stages 11–13) and Arm B (KiCadRoutingTools, finished by our driver) are judged, and the spec's §3.4 rule picks one.

**Tech Stack:** Python 3 (stdlib), KiCad 10 `kicad-cli`, KiCad's bundled Python (pcbnew) for the build and the judge, numpy for the route engine, ngspice for simulation, pytest. KiCadRoutingTools v0.24.5 in `~/GitHub/KiCadRoutingTools` with its own `.venv` (Arm B only).

**Spec:** `docs/superpowers/specs/2026-12-13-breakout-rev-b-three-sided-design.md` ("AMD"), approved 2026-12-13. It amends `docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md` ("REVB"), which amends `docs/superpowers/specs/2026-08-13-syncbox-breakout-pcb-design.md` ("SPEC"). Read AMD and REVB before any task. The template for granularity and gates is `docs/superpowers/plans/2026-12-07-breakout-rev-b.md`.

## Global Constraints

- **Gates (AMD goal 8):** the full judge exits 0; DRC shows only the agreed silk items (`judge_layout.ACCEPTED_DRC = {"silk_edge_clearance": 2 * len(cbp.STRADDLERS)}`, ruling 141; any other count needs a ruling) and 0 unconnected; ERC and parity are clean; the full suite passes; fab outputs and the enclosure are regenerated.
- **The full judge** runs under KiCad's Python: `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 hardware/gen/judge_layout.py hardware/breakout/breakout.kicad_pcb --reference build/route/placed/breakout.kicad_pcb --allow-not-checked G-1,K-23`. The partial judge adds `--complete-nets hardware/breakout/routes/complete.nets`.
- **Netlist before any test that reads it:** `kicad-cli sch export netlist --format kicadsexpr -o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch`, then `python3 hardware/gen/gen_breakout_netlist_contract.py`.
- **Stack-up unchanged:** 6 layers, F / In1 GND / In2 signal / In3 signal / In4 power / B, PCBWay published build no. 2, 1.6 mm, 1 oz/1 oz.
- **Outline ceiling:** PCBWay's maximum assembled board, **250 × 500 mm**; the board's depth (booth to rack) is at most 250 mm; the rack/booth length is targeted near **300 mm**.
- **Fab:** PCBWay, 5 boards, 1 assembled (the lab standard). JLC is a comparison set only.
- **Non-goals hold (AMD §2):** no change to `session-id`, `barcode-codec` or `syncbox-log-header`; none to the Pi GPIO map or the board profiles; none to the Intan assignments or to any front end, comparator, TIA or NI buffer beyond AMD goals 1–5.
- **Every number comes from its source:** `hardware/datasheet-params.toml` or the maker's drawing. A value you add gets a TOML entry citing its document and page. Judgment values are marked `[engineering judgment]` and get a ruling.
- **The repo is public.** Datasheets stay in the git-ignored prefab folder of the main checkout, `/Users/jakewesterberg/GitHub/wl-sync/.superpowers/sdd/2026-11-22-breakout-routing/prefab/`. No downloads without the user's per-file yes (controller ruling R37): list the file, source URL and reason, and the controller asks.
- **Rulings:** every re-derived rule and judgment call is a dated ruling appended to `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md` (next number **157**), in the same commit as the change it rules.
- **Refdes:** surviving parts keep their refs; removed refs are not reused; new parts take explicit out-of-band refs from **R266, C165, D50, U77, J58** upward (the contract's maxima at e7f0248 are R265, C164, D49, U76, J57). A sheet's pinned counters (`ref_start` in each `build()`) never move.
- **Stall rule (AMD §8):** three driver runs on one stage without a clean partial judge means stop and report to the user through the question dialog, with the blocking check IDs and the congested area.
- **KiCadRoutingTools:** nothing from it enters the repository until it wins, and it is never the source of truth for rules (AMD §3.4). It runs from its own venv, in a separate git worktree.
- **Nothing outward without asking:** no pushes, PCBWay or sheet-metal uploads, or orders.
- **Dates** are the user's local date (EST); check `date`.
- **Commit trailers** on every commit:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_01HzkMmx5eGsnfDJsAHTiKrV`
- **Board frame (this plan's choice):** x right, y down. The **rack edge is y = 0**, the **booth edge is y = `BOARD_H`**, the **Pi side is x = 0**. `DGND` stays at the Pi end, `AGND` at the far end, so `check_breakout_placement.py`'s region code keeps its shape.
- **CI-safe check** (Python 3.11 is not installed, and installing it is a download): run the changed test files under system Python 3.13 with `kicad-cli` off `PATH`, and `ast.parse(src, feature_version=(3, 11))` every changed `.py` (the task-15 precedent).

## Review Focus

1. **The [ACC, BARCODE] body puts `AGND` and `DGND` pads on one part.** `NT1` has been the only part with pins on both (constraints §2, G-1), and K-2 keeps every `BARCODE_*` net out of the `AGND` region. A reviewer expects the body's home region, its foreign pads and its crossings to be declared and ruled, not to pass by accident. Pinned by Task 3's `test_cam_copy_bodies` and Task 6's `test_acc_barcode_body_home`.
2. **An underside connector's pin map is mirrored the wrong way.** The cable mates, ERC and DRC are clean, and every pin is swapped. Pinned by Task 4's `test_underside_pads_match_pcbnew_flip` and `test_underside_contact_1_side`.
3. **The two rack rows' through-holes collide.** Top and underside connectors share one edge datum (M-9), so their tail fields occupy the same band, and a through-hole pierces both sides. Pinned by Task 6's `test_rack_rows_through_holes_clear`.
4. **Regeneration renumbers survivors.** Removing MISC1 and adding mic 2 shifts a sheet's counters, so a later part takes a neighbour's ref with a clean netlist (the `bnc_dual.py` history). Pinned by Task 2's `test_revb3_ref_delta`.
5. **A two-edge rev B constant survives** (425.0, 180.0, `SPLIT_X = 172`, `CORRIDOR_Y = (16.0, 70.0)`, `IO_BOARD_OUTLINE = (0.0, 0.0, 160.0, 90.0)`, the H1/H2 and `MOUNTING_HOLES` coordinates, `LOCKUP_AT = (412.0, 104.0)`, `LED_WINDOWS`, `NI_OPTO_Y`) in the judge, a stage or a test, and makes a check pass vacuously. Pinned by Task 6's `test_no_two_edge_geometry_left`.

## File map

| File | Responsibility | Tasks |
|---|---|---|
| `hardware/gen/gen_breakout_analog_frontend.py` (+ `check_breakout_analog_frontend_netlist.py`) | mic 1 values, mic 2 chain, MISC1 out | 2 |
| `hardware/gen/gen_breakout_analog_ni.py` (+ check) | AI13 to mic 2; TPC slot freed; the three camera followers and both camera bodies | 2, 3 |
| `hardware/gen/gen_breakout_taskpc_digital.py` (+ `check_taskpc_digital_netlist.py`) | J2 pin 25 (AI6) free | 2 |
| `hardware/gen/gen_breakout_comparators.py` (+ check) | channel 4 out, its section tied off | 2 |
| `hardware/gen/gen_breakout_pi_interface.py` (+ check) | U74 ch3 → 47 Ω → `BARCODE_CAM` | 3 |
| `hardware/gen/kicad_sch.py`, `bnc_dual.py` | out-of-band ref windows; explicit-ref BNC bodies | 2, 3 |
| `hardware/gen/kicad_pcb.py` | `Board.place(layer="B.Cu")` mirrors like pcbnew | 4 |
| `hardware/gen/check_breakout_placement.py`, `gen_breakout_pcb.py`, `hardware/breakout/placement.md` | three-sided geometry, two rack rows, placement | 6 |
| `hardware/breakout/floorplan.md`, `panel-elevations.md`, `constraints.md` | the amendment's geometry and re-derived rules | 5 |
| `hardware/gen/judge_layout.py` | new nets, recomputed named exceptions | 7, 11 |
| `hardware/gen/route/stages/s02…s13`, `hardware/breakout/routes/` | the re-cut route | 8, 9, 11 |
| `hardware/breakout/bakeoff/bakeoff-report.md` | the trial and its verdict | 10, 11 |
| `hardware/gen/export_fab.py`, `hardware/breakout/fab/` | underside THT in the CPL and README | 4, 13 |
| `hardware/enclosure/gen_enclosure.py`, `README.md`, `tests/hardware/test_enclosure.py` | the three-sided box | 14 |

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

### Task 2: Schematic — mic 1 retuned, mic 2 on AI13, MISC1 removed (standard)

**Files:**
- Modify: `hardware/gen/kicad_sch.py`, `gen_breakout_analog_frontend.py`, `gen_breakout_analog_ni.py`, `gen_breakout_taskpc_digital.py`, `gen_breakout_comparators.py`, and their `check_*_netlist.py`
- Modify: `hardware/gen/check_breakout_placement.py` (drop `A_MISC1_COMP` from `EXPECTED_CROSSINGS`, `R120` and `TP23` from `DECLARED_HOME`)
- Modify: `hardware/breakout/breakout-bom.csv`, `breakout-bom-order.csv`, `hardware/datasheet-params.toml`, `tests/hardware/test_netlist.py`

**Interfaces:**
- Consumes: Task 1's frozen ref map.
- Produces:
  - `Sch.ref_window(self, start: dict[str, int])`, a context manager in `kicad_sch.py`: within it, `next_ref(p)` for each prefix in `start` counts from `start[p]`; on exit those prefixes' counters are restored.
  - `Sch.burn_refs(self, counts: dict[str, int]) -> None`: consumes `counts[p]` refs of each prefix, so removed parts' refs stay holes.
  - `mic_channel(sch, y, name, desc)` builds mic 2 with `name="A_MIC2"`. Its nets follow mic 1's: `A_MIC2_RAW`, `A_MIC2_CLAMP`, `A_MIC2_SHLD`, `A_MIC2_DAP`, `A_MIC2_DAN`, `A_MIC2_DA`, `A_MIC2_S1`, `A_MIC2`.
  - `A_MIC2_NI` on `J36` pin 26 (AI13), through the NI buffer and 100 Ω that served `A_MISC1` (`U34`, `R91`).
  - For Task 3: `buffer_bank(sch, x_buf, x_r, y0, channels, suffix, spare_tag, r_refs=None)`, where `channels: list[str | None]` and `None` is a tied-off unit that still consumes its `next_ref("R")`; `r_refs: dict[int, str]` gives explicit resistor refs by slot.

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_netlist.py`, each with a negative control in the file's `*_fires_on_*` pattern:
  - `test_mic1_values`: R48 and R49 are `7.32k 0.1%`, R50 and R51 are `14.0k 0.1%`; C54–C57 keep their values and `C0G`. Control: `test_mic1_values_fires_on_12k1`.
  - `test_mic2_chain`: `A_MIC2_RAW` reaches `A_MIC2_CLAMP` through one 1k; a BAT54S on `A_MIC2_CLAMP` to `+12V`/`-12V`; `A_MIC2_SHLD` reaches `AGND` through exactly one 10 Ω (G-18) and no other part; one OPA4197 carries the 0.1 % difference receiver (three 10.0k, one 11.0k) and two Sallen-Key sections with 7.32k/7.32k, 1.2nF/1.0nF and 14.0k/14.0k, 1.5nF/220pF C0G; its fourth unit is tied off. Control: `test_mic2_chain_fires_on_a_merged_shield`.
  - `test_mic2_on_ai13`: `J36` pin 26 is on `A_MIC2_NI`, which reaches `A_MIC2` through one 100 Ω and one follower. Control: `test_mic2_on_ai13_fires_on_misc1`.
  - `test_mic2_not_to_task_pc`: no `A_MIC2*` net reaches `J2`; `J2` pin 25 (AI6) is unconnected.
  - `test_misc1_removed`: no net name contains `MISC1`; R60–R65, R100, R120, R121, R190, R235, D36, J28, U28, TP19 and TP23 are absent; `U54`'s fourth section and `U55`'s VOUTD drive nothing.
  - `test_misc2_misc3_kept`: `A_MISC2` and `A_MISC3` still reach `J36`, `J2` and their jumpers, with refs unchanged.
  - `test_revb3_ref_delta`: the contract's refs equal the frozen map's, less the removed set above, plus the new refs (all ≥ R266, C165, D50, U77, J58); every surviving ref keeps its value, except R48–R51 (Step 4) and the parts Task 3 names.
- [ ] **Step 2: Run them.** `python3 -m pytest tests/hardware/test_netlist.py -q`. Expected: the new tests FAIL; the rest pass.
- [ ] **Step 3: Implement `Sch.ref_window` and `Sch.burn_refs`** in `kicad_sch.py`, with a unit test `test_ref_window_restores_counters` in `tests/hardware/test_netlist.py`.
- [ ] **Step 4: Change the generators:**
  - **Analog front end:**
    - `mic_channel()` uses `"7.32k 0.1%"` and `"14.0k 0.1%"` for the two sections. Correct the docstring and the on-sheet note: the cutoff is now the PI's 20 kHz (AMD goal 1), f−3dB 19.9 kHz, Q 0.548 and 1.306, passband peaking 0.05 dB, on the OPA4197 (10 MHz, 20 V/µs); the mic no longer reaches the Intan.
    - In `MISC_MAP`'s first row, place mic 2 instead of MISC1. Call `mic_channel(sch, Y0 + 13 * ROW_DY, "A_MIC2", ...)` inside `sch.ref_window({"R": 265, "C": 164, "D": 49, "U": 76})`. Leave `J` outside the window, so mic 2's port lands on MISC1's (J26 port B). Then call `sch.burn_refs(...)` for what `misc_channel("A_MISC1")` consumed: J28, R60–R65, D36, U28 and U28's two decoupling capacitors (read their refs from the e7f0248 sheet).
    - Drop `A_MISC1` from `BNC_SHIELD_LEG`, `CONTRACT_NETS_PRODUCED` (`A_MIC2` takes its place; still 16).
  - **Analog NI:** `ALL_16_NETS[13]` becomes `A_MIC2`. In `TPC_CHANNEL_NAMES`, `A_MISC1` becomes `None` (U36 unit 3 tied off, R100's ref burned).
  - **Task-PC digital:** `ANALOG_CONTRACT_NETS` drops `A_MISC1_TPC`; `J2` pin 25 gets a no-connect.
  - **Comparators:** remove `CHANNELS`' fourth row, `CHANNEL4_SERIES_REF`, `TP_THR_REFS[4]` and `TP_OUT_REFS[4]`. Tie off the LM339's fourth section per TI SLCS006Z's guidance for unused comparators (read it from `prefab/datasheets/LM339ADR_IC_COMPARATOR_4CH_14-SOIC.pdf`; cite the page in `[lm339]`). `U55` VOUTD gets a no-connect.
  - **Checks:** each `check_*_netlist.py` asserts the new parts and nets, with its own negative controls.
- [ ] **Step 5: Regenerate** the sheets, re-export the netlist, regenerate the contract, and run `for f in hardware/gen/check_breakout_*_netlist.py hardware/gen/check_taskpc_digital_netlist.py; do python3 $f || exit 1; done`. Then `kicad-cli sch erc -o hardware/breakout/erc.rpt hardware/breakout/breakout.kicad_sch`. Expected: every check passes; ERC 0 errors, its warnings only the deliberate ones the Task 12 (rev B) report named.
- [ ] **Step 6: Update both BOM CSVs** for the removed and added refs and R48–R51. Choose MPNs for `7.32k 0.1%` and `14.0k 0.1%` in the Yageo RT0603 0.1 % family that `RT0603BRD0719K6L` and `RT0603BRD0711KL` come from, stocked at DigiKey or Mouser today (digikey and element14 skills; keys never printed). Record them in the TOML with the datasheet's document and page.
- [ ] **Step 6b: Check the ±12 V budget** (controller ruling, 2026-12-13: there is no ±12 V budget source, and mic 2 adds an OPA4197). Trace `+12V` and `-12V` back to their source: `U2` and any post-regulators, read from the netlist. Sum every load's quiescent current from the TOML's or the datasheets' figures: before the change, after Task 2, and after Task 3's three extra followers, whatever rail U37 is on. Compare each sum against the source's rated current. Write the result as a `[pm12v_budget]` table in the TOML, citing each figure. Add `test_pm12v_budget_has_margin`, which fails below 1.5× margin. If the margin is under 1.5×, stop and report.
- [ ] **Step 7: Run** `python3 -m pytest tests/hardware/test_netlist.py tests/hardware/test_bom_matches_netlist.py tests/hardware/test_netlist_contract_freshness.py -q`. Expected: PASS.
- [ ] **Step 8: Commit:** `Rev B three-sided: mic 1 to 19.9 kHz, mic 2 on AI13, MISC1 removed`.

### Task 3: Schematic — camera-PC copies and the barcode copy (standard)

**Files:**
- Modify: `hardware/gen/bnc_dual.py`, `gen_breakout_analog_ni.py`, `gen_breakout_pi_interface.py`, their checks; `tests/hardware/test_netlist.py`; both BOM CSVs
- Modify: `hardware/breakout/constraints.md` (G-1's "only component" note; §5.1's barcode-family list gains `BARCODE_CAM_BUF` and `BARCODE_CAM`), rulings file

**Interfaces:**
- Consumes: Task 2's `buffer_bank(..., channels, ..., r_refs)`.
- Produces, for Tasks 5–7:
  - three copy nets, each `<src>_CAM_BUF` → 100 Ω → `<src>_CAM`, for `A_MIC`, `A_MIC2` and `A_ACC`;
  - `BARCODE_CAM_BUF` (U74 Y3, pin 15, from A3, pin 5, on `BARCODE_RAW`) → 47 Ω → `BARCODE_CAM`;
  - two `bnc_dual_isolated` bodies, refs J58 and J59. J58 carries [`A_MIC_CAM`, `A_MIC2_CAM`], shells `AGND`. J59 carries [`A_ACC_CAM` with an `AGND` shell, `BARCODE_CAM` with a `DGND` shell].
  - `DualBncAllocator.place_port(self, sch, value, x, y, footprint=BNC_DUAL_FOOTPRINT, spare=False, ref: str | None = None)`: a port-1 call with `ref` opens a body under that ref and consumes no `next_ref("J")`; the following port-2 call closes it without consuming one.

- [ ] **Step 1: Write the failing tests:**
  - `test_cam_copies`: for each of `A_MIC`, `A_MIC2` and `A_ACC`, exactly one OPA4192-value follower whose `+` input is the source and whose output reaches `<src>_CAM` through one 100 Ω. No other load is on `<src>_CAM_BUF`, which is one buffer per cable (`gen_breakout_analog_ni.py:24-27`). Control: `test_cam_copies_fire_on_a_shared_follower`.
  - `test_cam_copy_bodies`: J58 and J59 are `BNC_Dual_RA_Isolated`. J58 pads 1/3 are `A_MIC_CAM`/`A_MIC2_CAM` and pads 2/4 `AGND`. J59 pad 1 is `A_ACC_CAM` with pad 2 on `AGND`, and pad 3 is `BARCODE_CAM` with pad 4 on `DGND`. No shell pad is on any other net. Control: `test_cam_copy_bodies_fire_on_shells_swapped`.
  - `test_barcode_cam_copy`: `U74` pin 5 is on `BARCODE_RAW`; pin 15 is on `BARCODE_CAM_BUF`; one 47 Ω joins it to `BARCODE_CAM`; `U74` channels 0–2 are unchanged.
  - `test_only_nt1_and_j59_join_agnd_and_dgnd`: the parts with pins on both `AGND` and `DGND` are exactly {`NT1`, `J59`}. Control: it fires when a third part bridges them.
  - `test_task_pc_bank_refs_kept`: U35–U37 keep their refs; U37's units 2–4 are the three followers (the old `TPC_SPARE9/10/11_FB` nets are gone).
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement:**
  - `place_port(..., ref=)` in `bnc_dual.py`, with `test_bnc_allocator_explicit_ref_consumes_no_j`.
  - **Analog NI:** pass the task-PC bank's slots 9–11 (U37 units 2–4) as `A_MIC`, `A_MIC2` and `A_ACC` with suffix `_CAM`. Their 100 Ω resistors take explicit refs from `r_refs`. The bank's suffix becomes per-slot; keep `buffer_bank`'s `_BUF` naming.
  - **Analog NI:** place J58 and J59 with `ref=`. J59's barcode port is labelled `BARCODE_CAM` and `DGND`; the 47 Ω and U74 stay on pi-interface, joined by global label.
  - **Pi interface:** `place_octal_buffer`'s channel 3 on U74 is (`BARCODE_RAW`, `BARCODE_CAM_BUF`), with a 47 Ω (`CAM_SERIES_OHMS`) at an explicit ref, beside U74 (K-7: at the driver).
- [ ] **Step 4: Write ruling 157** (G-1, K-2): J59 is the second part with pads on `AGND` and `DGND`, by AMD goal 4's sharing of the body. The shells are isolated from each other (`[bnc_dual_isolated]`: "each shell is inherently isolated from the panel and from its neighbour"), and every body sits on an insulating sub-plate. G-1's tie count is unchanged: no copper joins the two pads. Amend constraints §2's sentence and add `BARCODE_CAM_BUF` and `BARCODE_CAM` to §5.1's family. Then `+5V`: add one more '541 output into the camera DAQ's input to `[plus5v_budget]`'s note, with its static draw from the TOML's figures, and state whether F4's 1.50× margin moves.
- [ ] **Step 5:** Regenerate, re-export, run the contract, the sheet checks, ERC and the Step 7 command of Task 2; update both BOM CSVs. Expected: PASS; ERC 0 errors.
- [ ] **Step 6: Commit:** `Rev B three-sided: camera-PC copies (MIC1, MIC2, ACC) and barcode copy`.

### Task 4: Underside mounting — mirrored footprints, pin maps by test, the CPL side (most capable)

**Files:**
- Modify: `hardware/gen/kicad_pcb.py` (`Board.place`)
- Modify: `hardware/gen/export_fab.py` (`pcbway()`; module docstring)
- Create: `tests/hardware/test_underside_mount.py`
- Modify: `tests/hardware/test_export_fab.py`

**Interfaces:**
- Produces: `Board.place(..., layer="B.Cu", ...)` writes the footprint as pcbnew's own flip would. The footprint's layers are swapped F↔B, and its local coordinates and rotations are mirrored the way pcbnew stores a flipped footprint, so `check_breakout_placement.read_board` and `place_point(x, y, rot, lx, ly)` give the true pad positions with no B-side special case. Task 6 places the underside connectors through it.
- Produces: `pcbway()` lists each underside through-hole connector in `breakout-cpl-pcbway.csv` with Layer `Bottom`, and the BOM line's Type `THT`.

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_underside_mount.py` (the pcbnew ones under the `needs_kicad` marker of `test_breakout_placement.py`):
  - `test_underside_pads_match_pcbnew_flip`: for `wl-sync:MDR68_Male_RightAngle` and J19's `wl-sync:DSUB-37_…_Drill1.1mm`, at rotations 0, 90, 180 and 270, every pad's absolute position from `Board.place(..., layer="B.Cu")` equals pcbnew's (load the footprint, `Flip` it with pcbnew's default flip direction, `SetPosition`, `SetOrientation`) within 0.001 mm, and so do the courtyard's corners.
  - `test_underside_contact_1_side`: an underside MDR68 on a horizontal rack edge, viewed from the component side with the edge up, has contact 1 at the **left** end of its row, and contact 36 in the row nearest the edge. The top-side rule is "at the right" (`[mdr68] pin1_side_edge_up = "right"`): turning the part 180° about its mating axis mirrors left and right and keeps depth. The DB37 likewise has contact 1 at the end opposite its top-side position.
  - `test_underside_rows_keep_their_edge_datum`: the underside MDR68's nearest tail row is 5.10 mm (`MDR_ROW1_TO_EDGE_MM`) from the edge, as on the top.
  - In `test_export_fab.py`, `test_pcbway_cpl_lists_underside_tht_as_bottom`: a synthetic position list with one B-side THT connector gives a CPL row with Layer `Bottom` and its BOM line Type `THT`. Control: a top THT part is still absent from the CPL.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** the flip in `Board.place` (mirror, then rotate, as pcbnew does; the footprint's own texts move to B.SilkS/B.Fab with the `mirror` justify pcbnew writes, which the test compares too). In `pcbway()`, add B-side THT rows to the CPL. Write the module docstring's reason: AMD §4 asks the CPL side column to say so, while PCBWay's page asks for SMD parts only, so the THT rows are the only exception and the README names them.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_underside_mount.py tests/hardware/test_export_fab.py -q`. Expected: PASS.
- [ ] **Step 5: Commit:** `Underside through-hole mounting: pcbnew-exact flip, pin-map tests, CPL side`.

### Task 5: Floorplan, panel elevations and re-derived rules (most capable)

**Files:**
- Modify: `hardware/breakout/floorplan.md` (new **§S, "Rev B three-sided geometry (2026-12-13)"**, superseding §R where they differ), `hardware/breakout/panel-elevations.md` (new **§S**), `hardware/breakout/constraints.md` (new **§13** of re-derivations, and rev-B-three-sided notes on each geometry-bound row: S-2, M-2 to M-5, M-7, M-9, M-13, M-16, X-2, X-4, X-5, X-8, G-2, G-5, G-10, K-5, K-17, X-10), rulings file
- Modify: `hardware/datasheet-params.toml` only for new sourced figures

**Interfaces:**
- Produces, for Task 6: §S.1, a table with one row per constant and its source.
  - The outline: `BOARD_W` (rack/booth length) and `BOARD_H` (depth, ≤ 250).
  - The regions: `SPLIT_X`; the NI island; the Intan island; `CORRIDOR_Y`, re-derived as G-10's corridor beside `NT1` at the inlet.
  - The orders: `RACK_TOP_ORDER`, `RACK_BOTTOM_ORDER`, `BOOTH_ORDER` and `PI_ORDER`, each connector with its centre along its edge and its side (F/B).
  - The IO Board: `IO_BOARD_OUTLINE`, its rotation, and `IO_BOARD_HOLES` (H1/H2) with their keep-out radius.
  - The rest: `MOUNTING_HOLES`, fiducials, the LED windows and their LEDs, `J4_PAD_CENTRE`, the M12 and ground-post positions, the star cluster, and the standoff height.

- [ ] **Step 1: Sides.** Assign every connector to the side AMD §3.2 lists, verbatim. Rack: J36, J45, J2, J3, J19, the three Intan bodies, J58, J59, J5, the M12 and the post. Booth: J20, J22, J24, J26, J29, J13, J15, J17, J6, J57. Pi: the IO Board's ports, the Pi power button, J4, the LED window(s). Each side's order puts its `DGND` group at the Pi end. Each edge has exactly one `AGND`/`DGND` change, islands aside.
- [ ] **Step 2: The two rack rows.** The board's through-holes, not the panel, bind here. A top and an underside connector at one edge datum (M-9) have tail fields in the same band (MDR68 rows 5.10–10.8 mm from the edge, `[mdr68]`; DB37 10.22–13.06 mm plus its harpoons, `[wurth_618037231421]`; BNC pads 5.56–14.45 mm, `[bnc_dual_isolated]`). So two connectors on opposite sides may overlap in x only where no hole of one lies within the drill-to-drill clearance of the other's.
  - Compute each candidate's rack length from TOML hole fields and allotments. J36 and J45 stay over their islands (AMD §3.3).
  - Prefer the MDR68s below before J19, because J19's 12.55 mm flange height (`flange_height_mm`) sets a taller standoff than the MDR68's 9.10 mm (`body_height_mm`).
  - Record the arithmetic.
  - **If the best two-row run exceeds 330 mm, stop** before Step 3 and ask the user through the question dialog, with the figures. Options: accept the length (the ceiling is 500); move the M12 and post to the Pi side (AMD §3.3, "about 40 mm"); or another split of connectors.
- [ ] **Step 3: Depth and standoff.** `BOARD_H` must hold the IO Board turned so its 160 mm port edge (`[cm5_io_board] outline_mm`) faces the Pi side, wholly over `DGND` (X-2). It must also hold the NI and Intan straddler lines and the AGND span from booth to `J36`. Set the standoff from the underside bodies' heights plus clearance, and the box height from it. **Report the analog run length** (booth sensors to `J36`) as AMD §3.3 asks.
- [ ] **Step 4: Rulings** (158 onward), each with old reason, new geometry and new rule:
  - the frame (rack y = 0, booth y = `BOARD_H`, Pi x = 0);
  - which connectors go underside, and why;
  - the star cluster and G-10's corridor at the rack-side inlet (G-2, G-5);
  - **J59's home**: in `DGND`, beside the split at the rack edge, because K-2 forbids `BARCODE_CAM` in `AGND`. `A_ACC_CAM` and J59 pad 2's `AGND` cross in G-10's corridor and join G-11's list; pad 2 is a foreign seed pad;
  - H1/H2 keep-outs as ruling 81's (unplated, no net, 3.6 mm, no copper on any layer), closing ruling 154's deferral; nylon hardware stays;
  - each LED is in its own domain's region and visible through a Pi-side window, or else through a lid window (ruling 155's precedent). Name which;
  - K-17/X-10: the mic chains (U23, U77) and PD stages are farthest from the fan headers, the fan pair, U2 and U63. Give the distances;
  - J57's `AO_GND_TPC` trace (G-17) now runs booth to rack. Give its length.
- [ ] **Step 5: Self-check list** under §S.1: every BNC and MDR68 keeps its ground (G-16, G-18, G-21 to G-23); the IO Board outline lies in `DGND`; each edge has one ground change; the outline is inside 250 × 500; nothing on the booth side cables to the rack, or the reverse (AMD anti-goal 3).
- [ ] **Step 6: Commit:** `Rev B three-sided: floorplan, panel elevations, re-derived rules`.

### Task 6: Placement geometry and the placed board (most capable)

**Files:**
- Modify: `hardware/gen/check_breakout_placement.py`:
  - `BOARD_W`, `BOARD_H`, `REGIONS`, `SPLIT_X`, the islands and `CORRIDOR_Y`;
  - `PANEL` becomes `ref -> (side, centre, layer)`, and `FRONT_ORDER`/`BACK_ORDER` become `SIDE_ORDERS: dict[str, list[str]]` with keys `rack_top`, `rack_bottom`, `booth` and `pi`;
  - `BNC_GROUPS`, `LED_WINDOWS`, `FRONT_LEDS` (renamed `PANEL_LEDS`), `J4_PAD_CENTRE`, `IO_BOARD_OUTLINE`, `IO_BOARD_HOLES` (now with keep-outs, as `MOUNTING_HOLES`), `MOUNTING_HOLES`, `FIDUCIALS`;
  - `DECLARED_HOME["J59"]`, `FOREIGN_SEED_PADS[("J59", "2")]`, and `EXPECTED_CROSSINGS` for `A_ACC_CAM` (ruling from Task 5);
  - check 3 (every panel connector on its edge datum, M-9, per side and layer).
- Modify: `hardware/gen/gen_breakout_pcb.py`:
  - `panel_anchor()` handles four edges and the B side;
  - `ANCHORS`, `OWNER_OVERRIDE`, `NI_OPTO_Y`, `LED_COL_X`, `FE_Y`, `LOCKUP_AT` and the IO Board's footprint outline are re-derived;
  - `order_groups()` and `place_chain()` are unchanged in method.
- Modify: `hardware/breakout/placement.md` (§2 panel centres, §7 anchors), `tests/hardware/test_breakout_placement.py`

**Interfaces:**
- Consumes: Task 5's §S.1 table; Task 4's `Board.place(layer="B.Cu")`; Tasks 2–3's contract.
- Produces: `build/route/placed/breakout.kicad_pcb` via `python3 hardware/gen/gen_breakout_pcb.py --out build/route/placed`, which passes `run_checks()`. Tasks 7–10 use it.

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_breakout_placement.py`. Replace the two-edge ones (`test_outline_is_rev_b`, `test_back_order_board_frame`, `test_front_order_board_frame`, `test_each_edge_one_ground_change`, `test_mounting_holes_and_fiducials_are_rev_b`) with:
  - `test_outline_is_three_sided`: `BOARD_W`/`BOARD_H` equal §S.1; `BOARD_H <= 250` and `BOARD_W <= 500`.
  - `test_sides_carry_what_amd_3_2_lists`: the union of `SIDE_ORDERS["rack_top"]` and `["rack_bottom"]` is exactly {J36, J45, J2, J3, J19, the three Intan bodies, J58, J59, J5}; `["booth"]` is exactly {J20, J22, J24, J26, J29, J13, J15, J17, J6, J57}; J4's panel button and the Pi power button are Pi-side (`BUTTONS` in Task 14).
  - `test_each_side_one_ground_change` (islands ignored).
  - `test_every_panel_connector_on_its_edge_datum`: on the placed board, each connector's datum (BNC body face, MDR68 row-1 line, DB37 edge line, as check 3 reads them) is on its own side's edge within `PANEL_TOL_MM`, top or underside alike.
  - `test_rack_rows_through_holes_clear`: no hole or THT pad of any rack connector is within the rules file's hole-to-hole clearance of another's, on either side. Control: move one underside MDR68 5 mm toward its top neighbour and it fails.
  - `test_underside_parts_are_on_b`: exactly the §S.1 underside refs are on `B.Cu`.
  - `test_io_board_ports_face_the_pi_side`: the outline's port edge lies on x = 0, and the outline is inside `DGND` (X-2).
  - `test_h1_h2_keepouts`: H1 and H2 each have a keep-out like `mh_<ref>`, of `MOUNTING_KEEPOUT_R_MM`, entered by no courtyard.
  - `test_acc_barcode_body_home`: J59 is wholly in `DGND`; its only pads on a foreign seed net are the declared ones; `BARCODE_CAM` and `BARCODE_CAM_BUF` pads are all outside `AGND` (K-2).
  - `test_no_two_edge_geometry_left`: grep `judge_layout.py`, `check_breakout_placement.py`, `gen_breakout_pcb.py` and `hardware/gen/route/stages/*.py` for `425.0`, `180.0` (as board size), `SPLIT_X = 172`, `CORRIDOR_Y = (16.0, 70.0)`, `IO_BOARD_OUTLINE = (0.0, 0.0, 160.0, 90.0)`, `(27.5, 77.0)`, `(149.0, 77.0)`, `LOCKUP_AT = (412.0, 104.0)` and every rev B `MOUNTING_HOLES` coordinate. Expected: none.
  - Keep, re-pointed at the new geometry: `test_ordered_groups_stand_in_the_order_they_serve` (connectivity order, ruling 110), `test_leds_under_their_windows`, `test_fiducials`, `test_mounting_holes`, and every `*_fails` negative control.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Set the constants and anchors** from §S.1. Place the ICs and straddlers (pass 2) to `constraints.md`, recording each anchor's reason in `placement.md` §7. Put every repeated, ordered group in pin order (the 2026-12-09 rule: forced crossings are a placement defect). Let pass 3 place the passives.
- [ ] **Step 4: Run** `python3 hardware/gen/gen_breakout_pcb.py --out build/route/placed && python3 hardware/gen/check_breakout_placement.py build/route/placed/breakout.kicad_pcb && python3 -m pytest tests/hardware/test_breakout_placement.py tests/hardware/test_underside_mount.py -q`. Expected: `placement PASS`; all PASS.
- [ ] **Step 5: Commit:** `Rev B three-sided placement: outline, sides, two rack rows, anchors`.

### Task 7: Rules, net classes and the judge for the new layout (standard)

**Files:**
- Modify: `hardware/gen/judge_layout.py`:
  - `SHIELD_NETS` gains `A_MIC2_SHLD` and loses `A_MISC1_SHLD` and `A_MISC1_SHLD_IN`;
  - `CONNECTOR_REFS` gains J58 and J59 (K-19: analog nets driven by 100 Ω);
  - the K-2 family already matches `BARCODE_*`;
  - `S8_LISTED` and `K35_EXCEPTIONS` are emptied, to be recomputed in Task 11;
  - `READINGS` entries whose clause moved by ruling are updated.
- Modify: `gen_breakout_pcb.net_class_of()` and `rules_text()` (`A_MIC2*` and `*_CAM` ANALOG; `BARCODE_CAM*` DIGITAL); `tests/hardware/test_judge_layout.py`

**Interfaces:**
- Consumes: Task 6's placed board.
- Produces: a judge whose partial run on the unrouted placed board PASSes every PLACEMENT, REGION and NET-LISTS gate and reports routed checks PENDING.

- [ ] **Step 1: Write the failing tests:**
  - `test_shield_nets_cover_mic2`;
  - `test_judge_no_misc1`;
  - `test_cam_nets_classed`: `net_class_of("A_MIC_CAM") == "ANALOG"`, `net_class_of("BARCODE_CAM") is None` (DIGITAL by default);
  - `test_s8_and_k35_lists_empty_until_routed`;
  - `test_judge_partial_on_placed_three_sided`: the judge on `build/route/placed/breakout.kicad_pcb` with an empty complete-nets list exits 0, and every gate in `GATE_IDS` that needs no copper PASSes.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Every geometric constant the judge holds is imported from `check_breakout_placement` or computed from the board.
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_judge_layout.py -q`. Expected: PASS.
- [ ] **Step 5: Commit:** `Judge and rules for the three-sided board`.

### Task 8: Stages 02–10 re-cut for the new outline (most capable)

Each stage module keeps its job, its `DUE` list and its order. Its geometry (corridors, fields, keeps, probe points) is re-derived from `check_breakout_placement`, never retyped. A stage the new layout empties becomes a no-op that keeps `DUE`. The protocol is rev B's:
1. `python3 hardware/gen/route_breakout.py route N` searches stage N on top of the stages before it, and builds through N.
2. Its route file reaches `routes/` only if that build succeeds.
3. The partial judge must show every ID in `due.txt` PASS.
4. Earlier stages' copper stays identical unless the stage's ruling says otherwise.

**Files:**
- Modify: `hardware/gen/route/stages/s02_planes.py` … `s10_comparators.py`, and the helpers they use (`escape.py`, `ni_island.py`, `pad_vias.py`, `plane_ways.py`)
- Create/modify (written by the driver): `hardware/breakout/routes/stage-02.json` … `stage-10.json`, `built.json`, `complete.nets`, `touched.nets`, `due.txt`
- Modify: `tests/hardware/test_route_breakout.py` (each `test_stage_NN_*` re-pointed at the new geometry)

**Interfaces:**
- Consumes: Task 6's placement, Task 7's judge.
- Produces: a stage-10 board, `route_breakout.py build --through 10`, from which Tasks 9 and 10 both start. Record its `placement_sha256` in the ledger.

- [ ] **Step 1:** Move `stage-11.json` to `stage-13.json` out of `routes/` (`git rm`), so the stale files are not refused mid-build. Their copper is rev B's.
- [ ] **Step 2:** For each N in 2..10: re-plan `sNN`, update its `test_stage_NN_*` to the new geometry, and run it. Expected: FAIL, then `route N`, the partial judge, and the test PASS. Commit per stage: `Rev B three-sided stage NN: <name>`.
  - Stages 08 and 09 carry mic 2's chain, its shield and the `*_CAM` legs. They are the riskiest (rev A's three capacity walls were there).
  - **Stall rule:** three driver runs on one stage without a clean partial judge means stop and report through the question dialog. Name the options: a placement change, a ruling, or more runs.
- [ ] **Step 3:** `python3 hardware/gen/route_breakout.py build --through 10` and the partial judge. Expected: exit 0; KiCad's unrouted count 0 over `complete.nets`.

### Task 9: Arm A — our driver, stages 11–13 (most capable; runs beside Task 10)

**Files:**
- Modify: `s11_remaining_digital.py`, `s12_rails_fan.py`, `s13_final.py`; `routes/stage-11.json` to `stage-13.json`; their tests in `tests/hardware/test_route_breakout.py`

**Interfaces:**
- Consumes: Task 8's stage-10 board (same `placement_sha256`).
- Produces: Arm A's board, its full-judge output, its `drc.rpt` count, and its finished-net count, which is 0 by the rule's reading: our driver finished nothing for an arm it routed whole. All go in the task report for Task 11.

- [ ] **Step 1:** Stages 11, 12 and 13 as Task 8 Step 2, the stall rule included. After 13, `route_breakout.py build` and the full judge. Expected: the judge exits 0, or a list of failures by check ID; nothing is waived beyond G-1 and K-23.
- [ ] **Step 2:** Run `kicad-cli pcb drc --schematic-parity` on Arm A's board into the task report. Commit per stage.

### Task 10: Arm B — KiCadRoutingTools from the same stage-10 board (most capable; runs beside Task 9)

**Files (all outside the repository until Arm B wins):**
- Create: a git worktree on a local branch `breakout-rev-b-krt-3s-wip` from Task 8's last commit. The working files go there under `hardware/breakout/bakeoff/krt-3s/`.
- Reuse, copied from `git show 29f5616:hardware/breakout/bakeoff/krt6/tools/` (KRT-3's `apply.py`, `heal.py`, `grade.sh` and the chain scripts): adapt the layer costs and keep-outs to the §4 stack.
- Modify (in this repo, at Task 11): `hardware/breakout/bakeoff/bakeoff-report.md`

**Interfaces:**
- Consumes: Task 8's stage-10 board and rules files.
- Produces: Arm B's board, built by our driver from a stage-11 route file whose `fixed()` is KRT's copper (the `ni_island` precedent) and stages 12–13 finishing what KRT left. Also its full-judge output, its DRC count, and **the number of nets our driver had to finish** (every stage-11 to 13 net not completed by KRT's copper). Task 11 compares them.

- [ ] **Step 1:** Build through stage 10 in the worktree, and confirm the `placement_sha256` equals Task 8's.
- [ ] **Step 2: Set up the §4 stack.** F / In1 GND / In2 signal / In3 signal / In4 power / B: In1 and In4 forbidden; In2 and In3 open, with N-17's facing-layer limits checked after. Run with `--no-fix-drc-settings`, so the project's rules are never rewritten. Lay our K-33 legs first, as KRT-3's hybrid did. KRT-3's 139/143 was on another stack and predicts nothing.
- [ ] **Step 3:** Route the stage-11 nets, then as many of stages 12–13 as it takes. Grade each run with the partial judge. Keep at most three routers running at once; kill only processes you started, by PID.
- [ ] **Step 4:** Convert KRT's copper to a stage-11 route file (`apply.py`, `heal.py`), then let our driver finish the open nets of 11 and route 12 and 13 on top, under the stall rule. Run the full judge and DRC.
- [ ] **Step 5:** Commit on the local branch only. Report the figures (connected, nets finished by our driver, DRC outside the accepted set, judge verdict, walled pads, time).

### Task 11: The winner, and the coordinate-bound rulings recomputed (most capable)

**Files:**
- Modify: `hardware/gen/judge_layout.py` (`S8_LISTED`, `K35_EXCEPTIONS`), rulings file, `constraints.md` (S-8, K-35 rows), `hardware/breakout/bakeoff/bakeoff-report.md` (new **§9, "Rev B three-sided (2026-12-13): the fork at stage 11"**), `tests/hardware/test_judge_layout.py`
- Modify, if Arm B wins: `hardware/breakout/routes/stage-11.json` to `stage-13.json` and the stage modules, imported as fixed route files through the driver

**Interfaces:**
- Consumes: Tasks 9 and 10.
- Produces: the committed routed `hardware/breakout/breakout.kicad_pcb` that Task 12 gates.

- [ ] **Step 1: Recompute the named exceptions on each arm's board, not by coordinates.**
  - **S-8 (ruling 131's list):** run S-8 and list each connector pin on thin copper, with its net, layer, measured floor less 0.01 mm, reason and what it feeds.
  - **K-35 (ruling 138's U65 pin 9):** measure every optocoupler supply pin to its bypass. Keep 5.0 mm; a named exception only by ruling, with its measured figure.
  - Write the lists into `S8_LISTED` and `K35_EXCEPTIONS` for the winning arm.
  - Tests: `test_s8_listed_entries_are_used` (every entry is in use; a stale one fails) and `test_k35_exceptions_measured`, each with a control.
- [ ] **Step 2: Apply the winner rule exactly as AMD §3.4:** the full judge must exit 0; then the fewest accepted DRC items; then the fewest nets our driver had to finish for that arm; on a tie, ours.
- [ ] **Step 3: Write §9 of the bake-off report.** Give both arms' figures (judge, DRC, finished nets, connected, time). Name where the losing route is kept: ours under `hardware/breakout/bakeoff/revb-3s/ours/` if it loses; KRT's on the local branch `breakout-rev-b-krt-3s-wip` (AMD §3.4: nothing from it enters the repo unless it wins).
- [ ] **Step 4:** `route_breakout.py build`; the full judge. Expected: exit 0. Commit: `Rev B three-sided: routed board (<arm>), rulings 131/138 recomputed`.

### Task 12: Gates (standard)

**Files:**
- Modify: `hardware/breakout/drc.rpt`, `erc.rpt` (regenerated); rulings file only if a count differs

- [ ] **Step 1: Run every gate:**
  - `kicad-cli pcb drc --schematic-parity -o hardware/breakout/drc.rpt hardware/breakout/breakout.kicad_pcb`;
  - `kicad-cli sch erc -o hardware/breakout/erc.rpt hardware/breakout/breakout.kicad_sch`;
  - the full judge;
  - `python3 -m pytest -q`;
  - the CI-safe check (Global Constraints);
  - `ignored_rules` and `ignored_dru_rules` on the committed project and rules files (rulings 142, 143).

  Expected: DRC shows only `silk_edge_clearance` × `2 * len(STRADDLERS)` and 0 unconnected; parity has 0 errors, and its warnings are only the classes ruling 137 names; ERC has 0 errors; the judge exits 0; the suite passes except the fab and enclosure tests Tasks 13 and 14 own (listed by name in the report).
- [ ] **Step 2: Commit:** `Rev B three-sided: gates pass`.

### Task 13: Fab outputs and BOM (standard)

**Files:**
- Modify: `hardware/breakout/fab/jlc-parts.csv` (rows for `7.32k 0.1%`, `14.0k 0.1%`, mic 2's OPA4197, J58 and J59), `hardware/breakout/fab/` (regenerated by `python3 hardware/gen/export_fab.py`), `hardware/breakout/fab/README.md`, `tests/hardware/test_export_fab.py`

**Interfaces:**
- Consumes: Task 12's board; Task 4's CPL rule.
- Produces: PCBWay's Gerbers, drills, turnkey BOM and centroid; JLC's comparison set.

- [ ] **Step 1: Write the failing tests:**
  - `test_bom_revb3_lines`: the PCBWay BOM carries Task 2's MPNs for R48–R51 and mic 2's twins; no line names `A_MISC1` parts (R60–R65, U28, J28); J58 and J59 are Amphenol RF 031-6575.
  - `test_fab_readme_names_underside_tht`: README §0 names every `B.Cu` THT ref, says "through-hole, body on the underside, soldered from the top", and the CPL lists each with Layer `Bottom`.
  - `test_outline_within_pcbway_assembly_max`: the Edge.Cuts outline from the exported Gerber is at most 250 × 500 mm.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Update the map, run `export_fab.py`,** and add README §0 notes: the underside connectors; the PCBWay quote must confirm the 250 × 500 mm assembled maximum (AMD §4); the board size; the MDR68s PCBWay-sourced (ruling 152).
- [ ] **Step 4: Run** `python3 -m pytest tests/hardware/test_export_fab.py tests/hardware/test_bom_matches_netlist.py -q`, then the full suite. Expected: PASS except Task 14's enclosure tests.
- [ ] **Step 5: Commit:** `Rev B three-sided: fab outputs and BOM`.

### Task 14: Enclosure, three sides (most capable)

**Files:**
- Modify: `hardware/enclosure/gen_enclosure.py`, `hardware/enclosure/README.md`, `hardware/enclosure/out/` (regenerated), `tests/hardware/test_enclosure.py`

**Interfaces:**
- Consumes: the routed board; the TOML.
- Produces: `build(pcb_text=None, params=None) -> dict` with faces `rack`, `booth`, `pi` and the fourth end; `FACE_FILES` renamed to match; the rack panel with two rows; the Pi-side cutouts for the IO Board's ports (`port_centre_from_hdmi_corner_mm`), the Pi power button, J4 and the LED window(s); the standoff from Task 5.

- [ ] **Step 1: Write the failing tests.** Re-point the existing ones (`test_panel_cutouts_match_board`, `test_cm5_ports_cut_out`, `test_shell_insulation_listed`, `test_io_board_standoffs_nylon`, `test_outputs_current`, `test_unsourced_listed_in_readme`) at three sides, and add one per AMD §6 finding:
  - `test_rack_panel_two_rows`: each rack connector's cutout is at its board centre (mirrored for the outside view), the underside row below the board's bottom surface, at the heights the TOML and the standoff give.
  - `test_pi_side_carries_ports_buttons_and_leds`.
  - `test_box_fits_shelf_and_pcbway_board`: the outer box holds the board; there is no rack limit (AMD §4).
  - `test_no_flange_or_return_enters_board_or_io_board` (§6 flanges): no flange or return polygon intersects the board's outline or the IO Board's.
  - `test_no_bare_literals`: every numeric literal in `build()` is a registered `unsourced(...)`, a TOML read or a named ruling constant. An AST scan, with an allow-list of 0, 1, 2 and 0.5.
  - `test_narrow_webs_listed_and_cuttable` (§6 webs): every web under `MIN_WEB` is listed. The M12 anti-rotation pin's web is at least `MIN_WEB`. A lip under `LIP_SCREW_MIN` is drawn as zero and listed.
  - `test_led_windows_see_their_leds`: no body's outline (J4's included) stands between an LED and its window's opening.
  - `test_bnc_insulation_text_bushing_to_metal`: the insulation note states the bushing-to-metal distance (`bushing_to_metal_min_mm`), not 10.7 axis-to-metal.
  - `test_ruled_positions`: the M12, the post, the buttons and each window are where their rulings put them.
  - `test_tray_drawn`: the tray's floor, folds and returns are in the DXF set.
  - `test_build_keeps_no_module_state`: two `build()` calls with different params give independent results, and the module globals are unchanged after.
  - `test_cm5_cooler_stated_once`: the cooler is counted, or its absence is stated exactly once in the README and summary.
- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** The construction stays a folded-aluminium tray and lid (AMD §7). The three connector sides are machined panels on insulating sub-plates (ruling R8). J19 is insulated as ruling 155 has it. The IO Board stands on nylon at H1/H2 (ruling 154). Record any new judgment value with `unsourced(...)`.
- [ ] **Step 4: Run** `python3 hardware/enclosure/gen_enclosure.py && python3 -m pytest tests/hardware/test_enclosure.py -q`, then the full suite. Expected: PASS.
- [ ] **Step 5: Commit:** `Rev B three-sided: enclosure, three sides, review findings as tests`.

### Task 15: Pre-fab check of what changed (standard)

**Files:**
- Create (git-ignored, main checkout): `/Users/jakewesterberg/GitHub/wl-sync/.superpowers/sdd/2026-11-22-breakout-routing/prefab/revb-3s/REPORT.md`, with SPICE decks and results under `prefab/spice/revb-3s/`

- [ ] **Step 1: SPICE the mic filter** (pattern: `prefab/spice/04_mic_filter/`), for mic 1 and mic 2 with the netlist's values and the OPA4197 model (or a BEH model from `[opax197]`, labelled BEH). **Pass:** f−3dB 19.9 kHz, Q 0.548 and 1.306, passband peaking 0.05 dB, each within ±2 %; a control with R48 at 12.1k fails.
- [ ] **Step 2: SPICE the copy buffers:** each follower and 100 Ω into the cable and the camera DAQ's differential input (±5 V) at full swing and 20 kHz. Pass: gain 1.000 ± 0.1 %, stable with the cable's capacitance (no peaking over 0.5 dB to 200 kHz). Also the barcode copy's edge at the BNC through 47 Ω into the cable, as `frame-time-inputs.md`'s camera lines were checked.
- [ ] **Step 3: Footprints against drawings:** check the MDR68 against `prefab/datasheets/mh-3700-0121-01/MH_3700-0121-01.pdf` (sha256 must equal `[mdr68] document_sha256`), J19 against `prefab/datasheets/wurth-618037231421/618037231421.pdf`, and J58/J59 against `[bnc_dual_isolated]`.
- [ ] **Step 4: Underside pin maps:** for each underside connector, read its placed pads from the committed board with pcbnew. Confirm contact 1, 34, 35 and 68 (DB37: 1, 19, 20, 37) against the drawing's view turned 180° about the mating axis, and against the NI cable's pinout (`[ni_shc68_68_epm]`), so the cable still mates pin-for-pin.
- [ ] **Step 5:** Record the verdict in REPORT.md and the ledger. No commit (git-ignored).

### Task 16: Close-out (cheap)

**Files:**
- Modify: `docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md` (a dated "Amended 2026-12-13" line at §2 non-goals and §3.3, pointing to AMD), `wl.yaml` (`status`; `learnings:` if a lesson was paid for, written in `docs/learnings.md` in the same commit; `export-fab`'s `forked_from.commit` if Step 3 lands on wl-pcbr's origin/main), the ledger `.superpowers/sdd/2026-12-07-breakout-rev-b/progress.md`

- [ ] **Step 1:** Write the docs and the ledger's close-out entry, with the rack length, depth, analog run length, the winning arm and every ruling number.
- [ ] **Step 2: Prepare the wl-pcbr fix, and do not push it.** In `~/GitHub/wl-pcbr`, on a local branch, port `copper_layers()` and `check_copper()` from `hardware/gen/export_fab.py` into `wl_pcbr/export_fab.py` (its `LAYERS` and `GERBERS` are four-layer). Port the B-side THT CPL rule too, or record the decision not to. Add tests in `tests/test_export_fab.py`; run its suite and `wl-check`. The user said "Yes, at close-out", meaning prepare it and ask before pushing.
- [ ] **Step 3:** `wl-check` and the full suite here. Expected: `wl.yaml: no findings`; all pass. Commit: `Rev B three-sided: close-out`.
- [ ] **Step 4:** Ask the user through the question dialog: merge `breakout-rev-b` to main, and push wl-sync and the wl-pcbr branch, or not. The PCBWay upload and the order are theirs.
