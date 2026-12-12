# Breakout board rev B: smaller board, base Intan, off-rack box (design)

Date: 2026-12-07. Status: approved by the user, 2026-12-07.
It supersedes the rev-A board change in `.superpowers/sdd/2026-11-22-breakout-routing/prefab/eco/DESIGN.md` (git-ignored). Every item that design approved is carried into rev B (§5).
The parent spec is `docs/superpowers/specs/2026-08-13-syncbox-breakout-pcb-design.md` ("SPEC"). This document changes SPEC where it says so, and nowhere else.

## 1. Intent

The routed rev-A board (430 × 240 mm, 4 layers, 2U rack chassis) was days from a PCBWay order. Rev A is not ordered. Rev B replaces it, for these reasons:

- **Cost.** Rev A sends 8 analog channels to the Intan, but the Intan RHS base controller takes only 2. The other 6 need Intan's I/O Expander, which the user does not want to buy. Every one of those channels is recorded on the recording NI anyway, and is aligned into Intan time by barcode (SPEC §3.2: "a convenience loss rather than a data loss"). The mux bank, 6 of the 8 Intan difference amplifiers, their BNCs and three Intan digital lines buy nothing the lab will use.
- **A smaller, cheaper, tidier board and box.** The user wants all three. They want lower fab and assembly cost, a smaller enclosure, and less empty copper.
- **No rack dependence.** The box mounts either on the outside of the booth, next to the patch panel that enters it, or on the side of the rack.

## 2. Goals, non-goals, anti-goals

**Goals**

1. The Intan gets exactly what its base controller has room for (§3.1).
2. Rev B removes the parts this frees from the board, rather than leaving them unpopulated. The user chose a smaller, cleaner board over a do-not-place board.
3. The outline shrinks (mainly in depth), with connectors on the front and back edges only (§3.3).
4. All the approved rev-A fixes are carried in (§5).
5. Rev B passes the same gates as rev A: the judge exits 0, DRC is clean except the agreed silk items, there are 0 unconnected items, and the full test suite passes.

**Non-goals**

- Any change to the NI paths: all 16 analog channels and every digital line to the recording NI and the task PC.
- Any change to wl-sync's published contracts: `session-id`, `barcode-codec` and `syncbox-log-header`, all consumed by wl-xpreproc, wl-xcon, wl-xtasks and wl-phantom. Rev B is hardware only.
- Any change to the Pi GPIO map or the board profiles (`--board breakout|kiosk`).

**Anti-goals** (failures even if rev B works)

- Losing any signal that rev A recorded somewhere. Everything dropped from the Intan stays on the recording NI.
- A second switching regulator, or an RF-carrier isolator (SPEC decisions 3 and 10 stand).
- Reopening settled analog design. The front ends, comparators, TIA and NI buffers are kept exactly as approved, including the §5 fixes.

## 3. What the user decided

### 3.1 Intan: base RHS controller only

| Intan port | Signal | Direction |
|---|---|---|
| Digital in 1 | `BARCODE_INTAN`, the barcode | to Intan |
| Digital in 2 | `STIM_TRIG_INTAN`, the stim trigger. **It fires microstimulation on the RHS**, so it must reach the Intan directly | to Intan |
| Digital out 1 | `RHS_STIM_OUT`, stim status. It goes to NI and the task PC as now | from Intan |
| Analog in 1 | `A_PD1`, the task-patch photodiode (stimulus onset) | to Intan |
| Analog in 2 | `A_PD2`, the flip-patch photodiode (frame clock) | to Intan |

- **The analog channels are fixed.** There is no mux, and no software state chooses the routing.
- **Dropped from the Intan:** `EVT_STROBE_INTAN`, `RWD_CMD_INTAN`, `RWD_DLVR_INTAN`, and the other 14 analog sources. All of them remain on the recording NI.

### 3.2 Parts removed

The counts are from `breakout.net` at 72da929.

| Sheet | Removed | Kept |
|---|---|---|
| `mux-intan` (60 parts) | All 8 `ADG1206` muxes (U38, U40 … U52); 6 of the 8 `INA105`s; 6 of the 8 100 Ω series resistors; their decoupling; J37, J39 and J41 | 2 `INA105`s, one each for PD1 and PD2, fed straight from those channels' source nodes, with their 100 Ω resistors and decoupling. One dual BNC body for PD1 and PD2. The sheet should be renamed, e.g. `intan-analog` (builder's call) |
| `control-usb-i2c` | U67 and U68 (the `MCP23017`s), with their decoupling. They only drive mux addresses | U66 `MCP2221A` and the I²C pull-ups. The `MCP4728` comparator DAC still needs the bus |
| `opto-intan` | U64 `ACSL-6400` and its LED and pull-up resistors (strobe, barcode, reward commanded, reward delivered), J46 and J48 | U65 `ACSL-6420`: channel 1 carries barcode out, channel 2 (previously a spare) stim trigger out, channel 3 `RHS_STIM_OUT` in. The `TMR 1-0511` ISO_5V supply and its filter, and the U75 buffer if it still has a job. The channel map is the builder's call, within the ACSL-6420's 2 + 2 direction split |
| Intan BNCs | 7 dual bodies (14 ports) become **3 bodies (5 ports + 1 spare)**: (barcode, stim trigger), (stim status, spare), (PD1, PD2) | — |

- **Load-bearing numbers to recompute, not to copy:**
  - the `+5V` optocoupler LED budget: it drops from 29 lit LEDs to 26 (§4a item 11), and the barcode moves off U64;
  - the F4 fuse rating;
  - the external supply's +5 V current requirement;
  - the Intan-domain (ISO) load: 2 INA105s instead of 8.

  SPEC §8.2's numbers are rev-A numbers.
- **Unchanged:** the isolated ±12 V DC-DC for the Intan domain. It is still the only switcher, and it still gets the whole filtering budget.

### 3.3 The box and its edges

- **Mounting:** the box is no longer a 2U rack chassis. It mounts on the booth exterior beside the patch panel, or on the side of the rack, as a flat box with the board parallel to the mounting surface.
- **A two-edge board** (user, 2026-12-07). Connectors sit on the front and back edges only, as on rev A, and the two side edges carry none. With the box on the rack side, "front" faces the rack's front.

```
                              FRONT edge (rack front)
  Rec NI analog J36 · Intan ×3 bodies · Rec NI digital J45 · reward jack J5 · reward button J4 · Pi power button
     ┌───────────────────────────────┬────────────────────────────────────┐
     │  AGND region                  │  DGND region                       │
     │  (front ends, NI buffers)     │  (opto, Pi interface, task-PC I/O) │
     │                               │   CM5 IO Board above, port edge    │
     │                               │   on the back edge                 │
     └───────────────────────────────┴────────────────────────────────────┘
                              BACK edge (rack back)
  sensors + misc ×5 bodies · task PC analog J2 · eye tracker J19 · line-out J57 · M12 inlet + ground post · task PC digital J3 · cameras + reward ×4 bodies
```

| Edge | Connectors, analog end first | Length from sourced pitches |
|---|---|---|
| **Front** | J36 (AGND); the 3 Intan bodies (INTAN island); J45 (NI island); J5 reward remote and J4 reward button (DGND); **the Pi's power button** (§4 item 2) | 2 × 66.0 + 3 × 18.0 + 18.0 + J4 + button ≈ **240 mm**, leaving room for the status-LED window |
| **Back** | rig sensors (photodiodes ×2, ambient, accelerometer, joystick X/Y, microphone) and misc ×3 = 5 bodies; J2; J19 (DB37, eye-tracker PC in the rack); J57 line-out; **the M12 supply inlet, with the panel ground post beside it** (user, 2026-12-07: power off the front; back rather than a side wall, so the box still fits a rack); J3; camera sync ×5, frame-time ×2 and reward driver = 4 bodies (J13, J15, J17, J6). The CM5 IO Board's USB-C, Ethernet and USB-A ports sit above J3 and the camera bodies, as in rev A | 5 × 18.0 + 2 × 66.0 + 69.4 + 18.0 + M12 + 4 × 18.0 ≈ **410 mm** |

- **Grounds:** each edge runs AGND at one end and DGND at the other, so one straight AGND/DGND line runs from front to back (G-1, B-1). Every connector stays in its rev-A ground (G-16, G-18, G-22, G-23). The order within each domain is the builder's.
- **The user's moves (2026-12-07):** sensors, misc, cameras and reward driver to the back; the M12 power inlet to the back; a Pi power button on the front.
- **Suggested M12 position (builder's call):** at the AGND/DGND split, between J57 and J3. That puts the inlet beside the star cluster (NT1, and NT3 per G-5), and with J3 and the camera bodies it gives the CM5 about 160 mm of digital-end back edge.
- **Size consequence:** the back edge sets the width at about **425 mm**, close to rev A's 430. The saving comes from depth: about **425 × 180 mm**, roughly three quarters of rev A's area.
- **Rack fit is kept** (user, 2026-12-07): the box stays at most about 445 mm wide (the rack's 450 mm opening, for a shelf) and at most 2U (88.9 mm) tall, and no connector leaves a side wall. The builder sets the depth from what the interior needs.
- **J19 is Würth 618037231421,** which is stocked. The Amphenol L717SDC37P1BCH4F is stocked nowhere. The footprint is drawn to Würth's own drawing (user, 2026-12-07).

### 3.4 Routing

The user chose to run **our router and an outside autorouter in parallel**, on the same placement. Whichever result first passes `judge_layout.py` (exit 0) and DRC cleanly is used.

- **Ours:** `hardware/gen/route/` and `route_breakout.py`, with the stage scripts re-planned for the new floorplan.
- **Outside: Quilter (quilter.ai) only, and no money spent** (user, 2026-12-07). DeepPCB is not used. Uploading the design to Quilter is approved by that answer. If Quilter's free use needs an account, the user creates it; if it needs payment, the outside arm is dropped and our router carries rev B alone.

This is also the "fair external-router trial next board" that was promised after rev A.

### 3.5 Layers (added 2026-12-12)

Rev B has **six copper layers: signal / GND / signal / signal / power / signal** (user, 2026-12-12, shown task 11k's routing trials; rulings file, ruling 122). Rev A had four, and rev B was placed and first routed on four. The remaining digital nets (stage 11) do not fit two signal layers: the two new ones are for them. The board keeps its size, its placement, 1.6 mm, and 1 oz copper on every layer. PCBWay makes it on its published six-layer build (`constraints.md` S-3).

The two new signal layers face each other with no plane between, so rule N-17 limits what may run beside a sensitive net there. There is still one ground plane, on layer 2.

## 4. My calls (the user can override any of these)

1. **Enclosure: a custom folded-aluminium box** (base tray plus lid), cut to the board, with flanges or a bracket that suit both the booth wall and the rack side. The drawing comes from the board, as SPEC §9.4 already requires. Sheet-metal fab can go to PCBWay with the board, or to a local shop.
2. **The CM5 IO Board stays above the breakout,** as rev A ruled on 2026-11-20 (floorplan §6.5). It sits over the DGND region only (X-2), with its port edge on the back edge above J3 and the camera and reward bodies, held by the port-edge bracket.
   - **The ports stay reachable from outside the closed box** (user, 2026-12-07). The back panel carries a cutout for every port on the IO Board's port edge: at least USB-C power (the box's own 5 V / 5 A supply, SPEC §8), Ethernet and USB-A, which SPEC §9.1 already lists. My call is to also cut out the remaining port-edge ports, such as HDMI, so a console is available for recovery without opening the box. The builder checks the full port list, port positions and heights against Raspberry Pi's IO Board mechanical drawing.
   - The bracket holds the port edge flush to the panel within the cutouts' tolerance (floorplan §6.5; M-2's ±0.1 mm). The back panel is tall enough for both rows: the breakout's connectors below and the IO Board's ports above.
   - The cutouts leave clearance around every shell, so no port shell touches panel metal (item 3).
   - **Pi power button on the front panel** (user, 2026-12-07): a panel momentary switch wired to the CM5 IO Board's power-button input. Press to start, press for a clean shutdown, hold to force off. It switches only the Pi; the external ±12 V / +5 V supply keeps its own switch. The builder takes the IO Board's button connection point and its wiring from Raspberry Pi's IO Board datasheet, and the switch is panel-mounted and wired, with no breakout copper.
3. **Mounting and grounding:** the box mounts on insulated hardware (nylon shoulder washers or insulating standoffs), so its metal reaches ground only through the J56 earth stud and NT3, exactly as in rev A. One bracket design serves both sites. Depth off the wall is not limited at either site (user, 2026-12-07).
   - **External ground terminal (user, 2026-12-07):** a panel-mounted 4 mm binding post (takes a banana plug, spade lug or bare wire) on the back panel beside the M12 inlet. A short ring-lug wire joins it to J56. It is on `CHASSIS_GND` only; there is no terminal for `AGND`, `INTAN_GND` or `NI_GND`. It is where the rig's one deliberate cage-to-rack bond (SPEC §5.6) is made, or not, at installation.
   - **No second chassis path:** this only holds if no connector shell touches the box metal. That covers the J19 shell, the MDR68 jacksockets and the CM5's USB and Ethernet shells, as well as the BNCs, which are already insulated. The builder resolves constraints Open question 19 and floorplan Open question 2 for rev B: insulating panel inserts, or cutouts with clearance.
4. **Airflow:** intake and exhaust go on the two connector-free side walls and the lid. The CM5 and NVMe sit downstream of the analog section (SPEC §9.4). Any fan stays away from the microphone and photodiode front ends.
5. **Rev B replaces rev A in place** (same directory, same generators, same refs where a part survives). Tag the rev-A commit before starting, e.g. `breakout-rev-a`.
6. **The eye-channel 100 Ω fallback in the rev-A design is retired.** The shield-leg resistors are placed from the start.
7. **SPEC is amended, not rewritten.** Add a dated "Rev B (2026-12-07)" note at each section rev B changes: §2 decision 7, §3.1, §3.2, §6.2, §6.3, §8, §9.1, §9.4 and §9.6. `panel-elevations.md` and `floorplan.md` are re-derived for rev B.

## 4a. Changes from the design review (2026-12-07), folded in

These come from a review of this draft against the netlist, constraints and pre-fab reports. Each claim below was checked by the controller.

1. **Pull-downs on every task-PC input,** about 100k to DGND at the clamp node. Today `RWD_CMD_CLAMP` and `STIM_TRIG_CLAMP` carry only the series resistor, a BAT54S and CMOS inputs (`breakout.net`). With J3 unplugged they float: `RWD_CMD` ORs into the reward driver, and `STIM_TRIG` fires stimulation on the RHS.
2. **A fail-safe stim-trigger path.** `STIM_TRIG_INTAN` must not assert at power-up, at power-down, or when `+5V` drops before `ISO_5V`. The opto LED is driven on-low, so a lost LED drive reads as "trigger". Simulate it the way U69 was simulated. If it fails, invert the sense or gate the output, so that LED-on means trigger.
3. **Replace U4 (TPS7A3001).** It has zero stock at all three distributors and a 26-week lead time (`prefab/stock/REPORT.md` line 55). Choose a stocked negative LDO and draw the footprint to it.
4. **Preload-resistor pads on the IH1215D outputs.** With 2 INA105s, the isolated load falls to a few mA, about 5–6 % of rating, and cross-regulation is specified only from 25 % (`datasheet-params.toml` `[ih_series]`).
5. **Fit-check the unverified footprints with parts in hand before placement freezes:** U2 IH1215D (top or bottom view), the MDR68, and J19 (Würth). The user gets MH Connectors' MDR68 quote and lead time; that part is at no distributor (SPEC §12 item 4).
6. **Test points** beyond the rail TPs (TP1–TP7):
   - ground posts on AGND, DGND and NI_GND;
   - `NI_5V` and `ISO_5V`;
   - the DAC threshold outputs and the comparator outputs;
   - `BARCODE_RAW`, `RWD_DLVR` and `STIM_TRIG_INTAN`.
7. **Status LEDs visible through the box:** D40–D43, placed under a window, which settles constraints Open question 15. Add LEDs for `ISO_5V` and `NI_5V`. Replace KT-0603R, which is LCSC-only and has pin 1 on the anode, with a distributor-stocked 0603 LED.
8. **Fan headers: two instead of four** (J52–J55).
9. **The MCP4728's LDAC goes to a spare MCP2221A GPIO instead of AGND.** Without it the DAC's address can never be reprogrammed, which blocks SPEC §12 item 9's second DAC.
10. **The Intan photodiode amplifiers tap `A_PD1_NI_BUF` and `A_PD2_NI_BUF`,** the U32 outputs rev A's muxes tapped. Tapping `A_PD1`/`A_PD2` would load the 1.6 kΩ / 6.8 nF filter with 50 kΩ and pull about 3 % off the NI and comparator copies.
11. **`+5V` LED count:** 26 lit worst case (24 NI + 2 Intan). Use this to re-rate F4 and the external supply's +5 V requirement.
12. **Later is fine:** TVS on panel I/O (series R, clamps and insulated shells exist already), the U62 fallback block, a fourth comparator channel.

## 5. Rev-A board changes carried into rev B

All of these are from `prefab/eco/DESIGN.md`, approved by the user on 2026-12-07:

- **Shield-leg 1 kΩ resistors** on the analog front ends:
  - 6 eye channels;
  - AMB, ACC, JOY_X and JOY_Y;
  - MISC1–3, where pad 2 takes the J28/J30/J32 pin 2 and R64/R70/R76 pad 1 connections.
- **Misc dividers** R63, R65, R69, R71, R75 and R77 become **19.6k 0.1 %**, which supersedes 18.7k/16.5k.
- **Mic filter:** C54–C57 become **C0G 5 %**.
- **Mic polarity:** swap the pad-2 nets of R44 and R46, and set **R47 to 11.0k 0.1 %**.
- **U69:** pin 14 goes to DGND, and nRD gets an RC (442k from +5V, 1 µF to DGND) to suppress the power-up reward pulse.
- **D29/D30** become **BAV199**.
- **Fiducials:** three (Fiducial_1mm_Mask3mm), placed for the new outline.
- **MUX506 is moot:** rev B has no muxes.
- **The rev-A BOM fixes still apply:**
  - packaging twins (TPS7A4901DGNT, SN74LVC541APWT, SN74AHCT541PWRG3);
  - BAT54S → BAT54SLT1G;
  - F4 1206L110THYR, re-rated per §3.2;
  - the LED orientation note for PCBWay;
  - plugged thermal-pad vias under U3 and U4.
- **Documentation fixes:**
  - `frame-time-inputs.md` §4 margin 1.19–1.31 V;
  - the generator docstrings (the misc dividers' "negligible" loading; U69 pin 14);
  - the `[ina105]` TOML note.
- **Bring-up requirement:** a one-time gain calibration per analog channel, because INA105's ±20 % absolute-resistance tolerance alone moves the gains by about ±1 %, and ÷2 to 0.474–0.519.

## 6. Constraints the builder must keep

- **The ruled layout constraints keep their force wherever their reason survives:**
  - the 66 rulings in `docs/superpowers/plans/2026-11-22-breakout-routing-rulings.md`;
  - `hardware/breakout/constraints.md`: isolation islands, keep-outs, `INTAN_GND`, `NI_GND` and `AGND`/`DGND` handling, and barcode routing away from the Intan analog outputs (K-4).
  - A rule whose reason was a rev-A geometry fact (an edge, a face assignment) is re-derived, and the re-derivation is recorded as a ruling.
- **Every number comes from its source:** `hardware/datasheet-params.toml`, or the maker's drawing, never memory. That includes connector widths, body depths and set-backs.
- **The public repo carries no vendor datasheets or models.** They stay in the git-ignored `.superpowers/sdd/…/prefab/`.
- **The netlist is re-exported before any test run:**
  `kicad-cli sch export netlist --format kicadsexpr -o hardware/breakout/breakout.net hardware/breakout/breakout.kicad_sch`
- **The fab house is PCBWay: 5 boards, 1 assembled.** JLC is a comparison quote only.
- **Nothing outward without asking the user:** no pushes, PCBWay uploads, orders or sheet-metal orders.

## 7. Left to the builder

- The exact outline, connector order along each edge, and placement.
- The re-planned stage scripts (s02–s13 or their replacements), and the outside router's setup and conversion.
- The enclosure drawing, panel cutouts and the CM5 bracket, all against the final board.
- The renamed `mux-intan` sheet, and pruning the tests that assert rev-A parts (`tests/hardware/test_netlist.py`, `test_route_breakout.py` and `test_judge_layout.py` reference the mux bank) and the netlist contract.
- `wl.yaml`'s `status`, once rev B is under way.

## 8. Effort

About **2–3 weeks**:

- schematic, parts and placement: 3–4 days;
- routing: 1–2 weeks with our router;
- gates, fab outputs and the enclosure drawing: 2–3 days.

The outside router may shorten the routing step, which is why it runs in parallel. Routing has been the step that overran before (three capacity walls on rev A), so a stall will be flagged as soon as it shows rather than ground through.

## Addendum, 2026-12-07: `J5B` is the reward-witness input (ruling R15)

The user decided on 2026-12-07 to record wl-juicer's "reward delivered" witness on the sync
box, through `J5B`, the spare second port of the front reward-remote dual BNC (controller
ruling R15; wl-juicer accepted it as their R-L73). It is wired like the `RWD_CMD` inbound
channel, with two differences:

- `J5` pad 3 → `RWD_WIT_BNC` → `R264` 100 Ω → `RWD_WIT_CLAMP` (`D49` BAT54S to +5V/DGND, as on
  every inbound channel) → `U7` A3 (pin 5; `U7`'s channels 3 to 7 were spare) → Y3 (pin 15) →
  `RWD_WIT_PI` → `J7` pin 12, GPIO18.
- **A 15 kΩ 1 % pull-up (`R265`) to +3V3, not the 47 kΩ pull-down.** wl-juicer idles LOW by
  sinking, and every fault, an unplugged cable included, must read HIGH. 15 kΩ is inside their
  10–18 kΩ requirement for +3V3 (`datasheet-params.toml` `[reward_witness_pullup]`).
- **No AHCT541 leg and no NI/Intan optocoupler copy:** all 24 NI optocoupler channels are used.

GPIO18 is now the witness and GPIO19 the last spare; rev B's one spare panel port is `J50B`. The
three parts are placed where the placement rules put them: `R264` and `D49` behind `J5`, `R265`
beside `U7`; nothing else on the board moves. The box's software does not capture GPIO18 yet;
that is a separate change. Rulings file, ruling 93.
