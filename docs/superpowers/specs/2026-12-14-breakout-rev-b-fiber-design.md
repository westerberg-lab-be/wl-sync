# Breakout board rev B: the booth side on fiber (design amendment 2)

Date: 2026-12-14. Status: approved by the user, 2026-12-14.

This amends `docs/superpowers/specs/2026-12-13-breakout-rev-b-three-sided-design.md` ("AMD1"). AMD1 in turn amends `2026-12-07-breakout-rev-b-design.md` ("REVB"). It changes AMD1 only where it says so.

**Source survey:** wl-xcon's `/Users/jakewesterberg/GitHub/wl-xcon/.superpowers/pc-specs/booth-fiber.md` ("SURVEY", 2026-12-14), which is built on this board's port list at 4a51540. Its figures are tagged MANUAL, SEARCH, ARITH, INFERENCE or UNVERIFIED. Every part used here is checked against its maker's datasheet before it enters a generator, and nothing tagged SEARCH or UNVERIFIED is relied on unchecked.

## 1. Intent

The PI wants every crossing of the booth wall on fiber except the Intan and Neuropixels cables, which keep their own waveguide. The user confirmed this for the sync box on 2026-12-14 ("Full fiber as relayed").

**Why fiber:**
- Fiber is galvanic isolation. The booth has AC mains inside, isolation unknown, and every copper crossing is a ground path into the booth.
- It removes coax and its capacitance from the analog inputs.

## 2. Goals, non-goals, anti-goals

**Goals.** The booth side of AMD1 §3.2 becomes fiber, as below. Every other part of AMD1 stands: the three sides, the two-row rack side, the 250 × 500 mm limit, the routing trial, the gates.

1. **One digital fiber family:** Broadcom's 820 nm ST, the HFBR-1414TZ transmitter and HFBR-2412TZ receiver, at +5 V. They are threaded ST receptacles through the panel (wall ≤ 2.8 mm).
   - Receivers are open collector with no internal pull-up. Each line's idle and unpowered state is set by the consumer's pull-up, chosen per line for fail-safe behaviour.
   - Transmitters are driven from +5 V by a buffer and resistor, and are dark when the board is off.
   - The Versatile Link 25x1Z/25x2Z parts, with their internal pull-up, are not used on the board.
2. **The sensor hub link.** Mic 1, mic 2, Shook's accelerometer, joystick X and joystick Y arrive from a new lab-built battery hub inside the booth, as do photodiode 1's and photodiode 2's waveforms (~10 kHz) and the ambient level (goal 5). The hub is not wl-sync's device.
   - The board has one ST transmitter (sample clock and commands to the hub) and one ST receiver (data from the hub).
   - A board microcontroller decodes the stream into **8 DAC channels**: mic 1, mic 2, ACC, joy X, joy Y, PD1, PD2 and AMB. They drive the existing channels' stages: the mics through their difference receivers and 20 kHz filters (AMD1 goals 1–2), the rest into their existing NI and Intan paths. The NI keeps recording every channel on the lab clock.
   - Low-latency converters (SAR-class DACs) are preferred, and their latency is recorded as a ruling. The joystick is task-facing.
   - **Link lost** (my call, 2026-12-14, replacing SURVEY §4's "0 V"): every hub DAC output goes to a fixed **sentinel**, −5.0 V, which no photodiode or ambient channel produces in normal use. Because the NI records all 8 channels on the lab clock, the loss is recorded in-band, timed, with no pin-map or contract change. The microcontroller also reports link state to the CM5 over I²C, as status only, not timed.
   - 2 ST ports replace 8 analog BNC ports (the 5 sensors plus PD1, PD2 and ambient).
3. **The speaker link.**
   - An audio ADC on the board digitizes line-out L and R (task-PC AO 0 and AO 1) on the board's clock.
   - The microcontroller frames the samples onto one ST transmitter to a new lab-built speaker box inside the booth.
   - **Board off or fiber dark:** the box must mute. That is a requirement on the box, recorded here.
   - The audio taps (A_MISC2 right, A_MISC3 left) become internal: the ADC's inputs are the same AO nets. AMD1's patch cables are dropped, and J29's two ports are freed or reused as below.
4. **The microcontroller (user, 2026-12-14: "Small MCU").**
   - One RP2350-class part. PIO does the fiber framing for both links, SPI drives the DACs, and I²S reads the audio ADC. It is clocked from the board.
   - The link formats live in its firmware, so the board can be ordered before the hub and the speaker box exist.
   - It runs from a **local crystal** (my call, 2026-12-14). Every stream ends as analog sampled by the NI, so a free-running clock adds only fixed latency, and the CM5 pin map stays frozen.
   - It needs a programming and debug header (SWD), a boot-select, and I²C to the CM5 for status. It must not take any GPIO the published pin map uses.
   - Its firmware is real-time code, so it is written in a compiled language (Rust preferred, per the lab rule), in this repository, as a later plan.
5. **Photodiodes 1, 2 and ambient, through the hub** (PI via wl-xcon, 2026-12-14; this replaces the light guides SURVEY §3.1 proposed). The photodiodes and ambient sensor are amplified inside the booth by the hub, which also holds the photodiode comparators.
   - **Edges:** each photodiode's "light on" edge arrives on its own ST receiver (PD1, PD2). It replaces the board's photodiode comparator outputs wherever those go today: NI, task PC, Intan and the CM5. The added fixed delay is about 50–140 ns plus 5 ns/m.
   - **Waveforms:** the PD1 and PD2 waveforms and the ambient level arrive in the hub stream and come out on DAC channels (goal 2) into the existing `A_PD1`, `A_PD2` and `A_AMB` paths, including Intan analog in 1 and 2.
   - **Parts removed:** the board's photodiode TIAs and comparators for PD1 and PD2. The threshold DAC stays only if another channel still uses it; the builder confirms.
   - **"Not measured", never a wrong onset.** A dark edge fiber reads "no light". A lost hub link drives the PD waveform channels to the sentinel (goal 2), so the recording distinguishes "no stimulus" (waveform live, no edge) from "not measured" (sentinel). A test checks each edge receiver's dark/unpowered level, and that the sentinel is reachable on the PD channels.
6. **Juicer, fiber only (user, 2026-12-14).**
   - **Reward command:** an ST transmitter driven from `RWD_DLVR`, **light = dose**. Since 2026-12-23 (ruling 192) it is driven from `RWD_DLVR_TX`: `RWD_DLVR` behind a lockout, so that a rail dip cannot send one command twice.
   - **Manual button (the user, 2026-12-23, ruling 192):** one press gives 1 to 8 doses, as a dial on the panel is set (4 as shipped). It works only while the witness is lit, and each further dose waits for the witness to go dark and come back. Since ruling 193, the same day, the button and its remote are changeover switches with a latch behind them, and a second timer, a dark timer and a second lockout back up the first ones. The remote's common is on `J5`'s second port, which needs a shorting cap when no remote is fitted.
   - **Witness:** an ST receiver onto rev B's existing `RWD_WIT` net (2.2 kΩ pull-up to +3V3 since Task 5, ruling 160; 15 kΩ before, BAT54S, LVC541, GPIO18). **Light = healthy idle**; dark, unpowered or pulled reads HIGH, a fault.
   - **Status UART:** an ST receiver with a pull-up, then LVC541 (U7) to CM5 GPIO19, PIO UART (since Task 5b, ruling 162 (b)); the USB-UART and its USB port are gone. **Dark = idle mark.**
   - J6's reward-driver port and J5B's witness input are **removed**. There is no electrical fallback.
   - **Senses are not final.** The juicer mounts outside the booth, and all three lines are fiber (user, 2026-12-14; wl-juicer agrees). SURVEY §3.6's senses are the proposal. wl-juicer confirms them in a draft interface change after checking its witness-state table and power-up. Until then, the three ST positions are laid out with their footprints and panel holes, and the parts that set each sense (pull-up, driver polarity) are chosen only once the senses are confirmed. The fault table is then a requirement, with a test for each row the board controls.
   - **The Juicer's side and the PI's welfare review are outside this board,** and the box cannot dose until the Juicer has its fiber side.
7. **Cameras and the eye box (wl-xcon, 2026-12-14).** The camera cards sit in the rack: the eye-camera card is in the tracker PC, the behaviour-camera card in the camera PC. The cameras reach those cards over their own fiber.
   - **Rack side, electrical:** `CAM_SYNC_EYE` and `CAM_SYNC_BEH1–4` (the barcode timebase) stay electrical BNC outputs and move to the rack side, to the cards. `J13`, `J15` and `J17A` move there.
   - **Eye box, on ST:** the eye box sits inside the booth and triggers the cameras. It gets two ST lines:
     - **barcode out:** an ST transmitter from a spare `AHCT541` output on `BARCODE_RAW`;
     - **exposure (frame-time) in:** an ST receiver onto `CAM_FRAME_EYE`, replacing `J17B`. Its pull-up and sense follow the existing frame-time input. Unpowered or dark reads the line's idle level, which the builder confirms from `frame-time-inputs.md`.
   - **`CAM_FRAME_BEH`, reserved:** its source is at the behaviour cameras inside the booth, which are not chosen yet. It gets **one reserved ST receiver position**, footprint and panel hole, which may be left unpopulated and capped, replacing `J6B`.
8. **The power budget.** The +5 V and ±12 V budgets (`[plus5v_budget]`, and the new `[pm12v_budget]` of plan Task 2) take every added load. These include:
   - each ST transmitter (~60 mA lit);
   - each ST receiver (6.2–10 mA lit);
   - the microcontroller, the DACs and the audio ADC. (The USB-UART is gone: the status goes LVC541 (U7) to CM5 GPIO19, PIO UART, since Task 5b, ruling 162 (b).)

   **Power (user, 2026-12-14: "Bigger supply, own branch").** The external supply is respecified with more +5 V current. The fiber parts, the microcontroller and the converters get **their own fused +5 V branch**, so the existing +5 V rail, F4, and the optocoupler LED drive window stay as they are. The builder sizes the branch and its fuse from the summed loads at ≥ 1.5× margin, and states the new external supply rating.

**Non-goals**
- The hub's and the speaker box's own design and firmware. They are new lab devices.
- The Juicer's fiber side.
- The display, which waits for a UHBR20 fiber cable.
- The lamps, which run on booth mains (SURVEY §3.10).
- wl-sync's published contracts and the CM5 GPIO pin map.

**Anti-goals**
- A dose from any fault the board controls. That covers board off, power-up, a dead LED driver, a pulled fiber, and ambient light into an open port (SURVEY §3.6). A cap or always-fitted cable is the user's practice; the board side's coding is "light = dose".
- A link loss that leaves a stale analog value on the NI, instead of the −5.0 V sentinel (goal 2).
- Copper crossing the booth wall from the booth side of this box, other than Intan and Neuropixels, which do not pass through it.

## 3. The booth side after this amendment

| Port (today) | Becomes | Fiber parts on the board |
|---|---|---|
| `J20A`, `J20B` (PD1, PD2) | 2 ST edge receivers; waveforms via the hub | 2412TZ ×2 |
| `J22A`, `J22B`, `J24A`, `J24B`, `J26A`, `J26B` (mic 1, ambient, ACC, joy X, joy Y, mic 2) | hub link: 2 ST ports (Versatile Link since task 5b, ruling 162 (d)) | 1414TZ + 2412TZ (AFBR-1624Z + AFBR-2624Z since task 5b), MCU, 8 DAC channels |
| `J57A`, `J57B` (line-out L, R) | speaker link: 1 ST port | 1414TZ, audio ADC, MCU |
| `J6A` (reward) | 1 ST port | 1414TZ |
| `J5B` (witness, rack side today) | 1 ST port, on the booth side | 2412TZ |
| (new) Juicer status | 1 ST port | 2412TZ; LVC541 (U7) to CM5 GPIO19, PIO UART (since Task 5b, ruling 162 (b)) |
| `J29A`, `J29B` (misc 2, 3) | internal audio taps, or freed: builder's call | none |
| `J13`, `J15`, `J17A` (camera sync ×5) | electrical BNC, **moved to the rack side** | none |
| (new) eye-box barcode | 1 ST port | 1414TZ |
| `J17B` (eye frame-time) | 1 ST port | 2412TZ |
| `J6B` (behaviour frame-time) | 1 reserved ST position, may be unpopulated | 2412TZ footprint |

**Panel length.**
- ST ports are about 15 mm a port (12.7 mm housing plus the nut; the builder confirms it from the HFBR-4411Z nut), and POF housings about 10 mm.
- The booth side carries 11 ST positions: hub ×2, PD1 edge, PD2 edge, speaker, reward, witness, status, eye barcode, eye frame-time, and the reserved behaviour frame-time. That is about 165 mm.
- That fits the ~300 mm booth side of AMD1 §3.3.
- The rack side gains three camera-sync dual BNCs (`J13`, `J15`, `J17A` as one port), about 54 mm. The builder rechecks the two-row arithmetic against AMD1's 330 mm stop.

## 4. Constraints added

- **Front ends:** the analog input stages that the DACs now drive keep their filters and NI buffers. Their BNC-side protection (the 1k series resistor, the BAT54S clamp, the 10 Ω shield legs) is removed where no cable reaches them. The builder keeps only what a DAC output needs.
- **Optical ports:** ST and POF receptacles are metal. They bond to the panel, or are isolated from it, by the same rule as AMD1's sub-plates. The builder decides by the ground each part sits on.
- **Ambient light:** every unused optical port takes a cap. The fab README and the hardware list say so.
- **Part checks:** each part is checked against its maker's datasheet before use:
  - the HFBR-1414TZ and the HFBR-2412TZ;
  - the RP2350;
  - the DAC;
  - the audio ADC;
  - the status line: LVC541 (U7) to CM5 GPIO19, PIO UART (since Task 5b, ruling 162 (b); a USB-UART before).

  The datasheets go in the git-ignored prefab folder. Each download needs the user's per-file yes.

## 5. Approaches

**How the board makes the hub and speaker links.** The user chose (1).
1. **Small microcontroller, firmware-defined.** *Chosen.* The board can be ordered before the hub and the speaker box exist.
2. **CPLD/FPGA.** Fixed latency, but a heavier toolchain and more parts.
3. **Fixed-function serializer and codec chips.** Firmware is simplest, but the hub and the box must match the chips' formats exactly.

**The Juicer.** The user chose fiber only, over fiber with the electrical path kept behind a jumper. They reaffirmed it on 2026-12-14, after hearing the juicer may mount outside.

**The photodiodes.** SURVEY proposed passive light guides with the TIA on the board. The PI chose the hub with edges on fiber instead (via wl-xcon, 2026-12-14), which removes the ~10× gain question.

## 6. Open, before the floorplan

1. **Cameras:** settled (goal 7).

## 7. What is left to the builder

- The exact DAC (8 channels, bipolar, reaching the −5.0 V sentinel, into the existing stages, or with a level stage), the audio ADC, the status path (LVC541 (U7) to CM5 GPIO19, PIO UART, since Task 5b, ruling 162 (b)), the microcontroller's support parts, and their places on the sheets.
- Whether J29's freed ports are dropped or kept as spare analog inputs.
- The order of the fiber ports along the booth side.

## 8. Effect on the plan

- Plan Tasks 2–3 change. Mic 2 and the ACC copy now start at DAC outputs, not coax. MISC1's removal stands. The camera copies stand, and their sources are the same nets.
- A new schematic task adds goals 1–6 and 8.
- Task 4 (underside rack connectors) is unaffected.
- Task 5 (floorplan) waits on §6 item 1.
- The microcontroller's firmware is a separate later plan. Rev B's gates test the hardware only: footprints, nets, fail-safe pull-ups and budgets.
- The order slips further, by roughly one to two weeks for the extra schematic, placement and routing. This is an estimate, and routing has overrun before.
