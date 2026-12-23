# Breakout board rev B: three-sided free-standing box, second mic, camera-PC copies (design amendment)

Date: 2026-12-13. Status: approved by the user, 2026-12-13.

This amends `docs/superpowers/specs/2026-12-07-breakout-rev-b-design.md` ("REVB"). It changes REVB only where it says so. REVB in turn amends the parent spec `docs/superpowers/specs/2026-08-13-syncbox-breakout-pcb-design.md` ("SPEC").

## 1. Intent

Rev B is routed and fab-ready at b7ca2e5, but it is not ordered. On 2026-12-13 the PI made four sound and sensing decisions, relayed by the wl-xcon session:

1. The microphone records up to about 20 kHz: vocalizations, licking, rig sounds and disruptive movement.
2. A second microphone, so that the side a sound came from can be told live.
3. Both stereo sound channels are measured.
4. A new behavior-camera PC (wl-xcamacq) gets live copies of both mics and the accelerometer, for live sound and shake detection.

The user put all four on rev B before the order.

**Why the layout changes.** The back panel has no room for the new connectors. So the user made the box free-standing, on a shelf between the booth and the rack, with its connectors on three sides grouped by what they cable to, and let the outline change freely to suit.

**Cost, accepted by the user.** Placement, routing and the enclosure are redone, and the order slips by a week or more.

## 2. Goals, non-goals, anti-goals

**Goals**

1. **Mic 1 bandwidth.**
   - Change: R48 and R49 become 7.32k, R50 and R51 become 14.0k, all 0.1 % thin film. The four C0G capacitors stay as they are.
   - Computed result: f−3dB is 19.9 kHz, the sections' Q stays at 0.548 and 1.306, and passband peaking is 0.05 dB.
   - The OPA4197 (10 MHz, 20 V/µs) has the margin.
2. **Mic 2.**
   - **Circuit:** a second chain identical to mic 1. That means a 1k series resistor with a BAT54S clamp to ±12 V, then the 0.1 % difference receiver, then the same 4th-order Butterworth at the new values. It has its own shield net and 10 Ω shield resistor (G-18).
   - **Where it records:** on the recording NI at **MISC1's channel, AI13 (`J36` pin 26)**. The PI chose this, knowing MISC1 is the only spare input with a comparator option.
3. **MISC1 is removed.** Its BNC port, divider jumper, comparator path and NI buffer input all go. Mic 2's chain and buffer take its place, as REVB goal 2 removed freed parts rather than leaving them unpopulated. MISC2 and MISC3 stay.
4. **Camera-PC copies.**
   - **What is buffered:** `A_MIC`, `A_MIC2` and `A_ACC`, each by its own follower plus 100 Ω, one buffer per cable as `gen_breakout_analog_ni.py:24-27` requires.
   - **How the camera DAQ reads them:** differentially, ±5 V (PI, via wl-xcon).
   - **What goes where:** the signal is on the BNC centre and its return on the shell. The shell is the channel's AGND reference. The camera PC's ground is not tied to the board.
   - **Connectors:** two isolated dual BNCs (`bnc_dual_isolated`) on the rack side, carrying [MIC1, MIC2] and [ACC, BARCODE]. Sharing the second body is allowed (my call, 2026-12-13): each port's shell is isolated from its neighbour, and every body sits on an insulating sub-plate. So the ACC port's AGND shell and the barcode port's DGND shell never touch.
5. **A barcode copy for the camera PC.** One spare `AHCT541` output with 47 Ω, as on the existing `CAM_SYNC` outputs, at 5 V on DGND. It goes on the second port of the [ACC, BARCODE] body, with its shell isolated from ACC's (goal 4).
6. **A free-standing box with three connector sides** (§3.2). No rack width or height limit applies.
7. **Carried in from the current rev B:**
   - J19 on Würth's edge line, with Ø1.1 contact drills (ruling 156).
   - H1 and H2 now get a keep-out like ruling 81's. Ruling 154 deferred that to "the next revision", and this re-layout is that revision. The nylon hardware stays as well.
   - Every finding from the enclosure review (§6) becomes a requirement for the new enclosure.
8. **The same gates as REVB goal 5:**
   - the full judge exits 0;
   - DRC shows only the agreed silk items and 0 unconnected;
   - ERC and parity are clean;
   - the full test suite passes;
   - fab outputs and the enclosure are regenerated.

**Non-goals**

- Any change to wl-sync's published contracts: `session-id`, `barcode-codec` and `syncbox-log-header`.
- Any change to the Pi GPIO map or the board profiles.
- Any change to the Intan assignments (REVB §3.1), or to the other front ends, comparators, TIA and NI buffers, beyond goals 1–5.
- The right-channel audio tap. It needs no board change: J57B (AO 1) is patched into J29A (`A_MISC2`), with J30 at ÷1. It is recorded on recording-NI AI14 and task-PC AI7.
- The recording NI's scan rate. wl-xcon configures it, at about 75 kS/s.

**Anti-goals** (failures even if the board works)

- Losing any recorded signal other than MISC1, which the PI gave up.
- A ground loop between the camera PC and the board's AGND, through the copies' shells.
- A booth cable reaching the rack side, or a rack cable reaching the booth side, other than as §3.2 lists.
- Another hard-to-reach panel: the Pi side faces the person at the shelf.

## 3. What the user decided

### 3.1 Where the box sits

> **Amended 2026-12-23 (the user): the box sits on top of the rack**, not on a shelf beside it. The sides stay as they are.
> `docs/breakout-rev-b-followups.md`, "Rigs, boxes and NI cards".

The box sits on a shelf between the booth and the rack:

- the **booth side** faces the booth wall;
- the **rack side**, opposite it, faces the rack;
- the **Pi side** is an end, facing the person at the shelf.

### 3.2 Which side carries what (user, 2026-12-13: "Yes, as proposed")

| Side | Carries |
|---|---|
| **Rack** (PCs and instruments, plus power) | Recording NI `J36` (analog) and `J45` (digital); task-PC NI `J2` and `J3`; eye-tracker DB37 `J19`; the three Intan bodies; the camera-PC copies and barcode (goals 4–5); reward jack `J5`; M12 supply inlet and ground post |
| **Booth** (to the animal booth) | Sensors: PD1, PD2, ambient, ACC, joystick X/Y, mic 1, mic 2. Misc 2 and 3. Camera sync `J13`, `J15`, `J17` (frame-time in on `J17B`). Reward driver `J6` (frame-time in on `J6B`). Line-out `J57` |
| **Pi** (faces the user) | The CM5 IO Board's ports: HDMI ×2, Ethernet, USB3, USB-C and microSD. The Pi power button, reward button `J4`, and the status-LED window(s) |

### 3.3 Outline (user, 2026-12-13)

- **The user wants a squarish box, not a ~500 mm one.** The shelf gives up to about 550 mm, but "500 seems huge for a squarish board".
- **Rack connectors in two rows (user: "Two rows, underside").**
  - The rack side's wide connectors are J36, J45, J2, J3 (the MDR68s, about 66 mm each with jacksockets) and J19 (the DB37, about 70 mm).
  - In one row they need about 440 mm. So some are mounted right-angle on the board's **underside**, at the same rack edge, and the rack panel carries two rows.
  - Which connectors go below is the builder's call. Constraints on the choice:
    - J36 (recording-NI analog, AGND) and J45 (recording-NI digital, NI island) stay with their islands.
    - Underside footprints are mirrored, and their pin maps are proven by test.
    - The bottom-side bodies need clearance under the board, which sets the standoff height and the box height.
- **Size ceiling: PCBWay's maximum assembled board, 250 × 500 mm.** The board's depth (booth to rack) is therefore at most 250 mm. The target is a rack/booth length near 300 mm, which the builder sets from the two-row run.
- **If the rack side still doesn't fit:** the M12 inlet and ground post move to the Pi side (user: option 1). That frees about 40 mm.
- **Analog run length:** with the booth and rack sides facing each other, the board's depth is the length of the analog runs from the booth-side sensors to `J36`. Report it.

### 3.4 Routing approach (user: "Ours + judged trial")

1. Our generator places the board, keeping ordered and repeated groups in pin order (the placement rule of 2026-12-09).
2. Our staged driver (`route_breakout.py`) routes stages 02–10 on the new outline: the planes, power and the analog legs.
3. **The trial forks at stage 11** (my call, 2026-12-13, from bake-off report §8.2). That is the only mode in which KiCadRoutingTools has carried this board: it routed the 143 stage-11 nets on top of our locked stages 02–10. From the same stage-10 board:
   - **Arm A:** our driver routes stages 11–13.
   - **Arm B:** KiCadRoutingTools (~/GitHub/KiCadRoutingTools, its own venv) routes the stage-11 nets and as many of stages 12–13 as it takes, on **this** document's §4 stack. Its earlier 139/143 was on a different stack (F / GND / power / signal / GND / B), so it predicts nothing here. Whatever Arm B leaves unrouted is finished by our driver, and counted against Arm B.
4. **Winner rule, as REVB's bake-off rule:**
   - the full judge must exit 0;
   - then the fewest accepted DRC items;
   - then the fewest nets our driver had to finish for that arm;
   - on a tie, ours.
5. The losing route and the judge's figures for both go into the bake-off report. This is the planned fair external-router trial.

Nothing from KiCadRoutingTools enters the repository until it wins, and it is never used as the source of truth for rules.

## 4. Constraints

- **Stack-up unchanged:** 6 layers, F / In1 GND / In2 signal / In3 signal / In4 power / B, PCBWay published build no. 2, 1.6 mm, 1 oz/1 oz.
- **Every judge rule stands:** the S-8 plane necks, the N-17 crosstalk between the two facing signal layers, K-35 bypass distance, N-10, K-33, and the rest. The ruling-131 neck list and the ruling-138 U65 pin-9 exception are recomputed for the new layout, not carried over by coordinates.
- **Ground domains and islands** (AGND, DGND, INTAN, NI, IO Board) keep their rules: G-x, the barriers, and the CHASSIS_GND star. Their positions follow the new sides.
  - The recording-NI analog connector `J36` is on the rack side, and the sensors are on the booth side. AGND must therefore span the board's depth.
  - The mic chains and photodiode stages stay farthest from the fans, `U2` and `U63` (K-17, X-10).
- **Panel datum:** each panel connector's datum sits on its own board edge (M-9). The CM5 IO Board's ports must reach the Pi-side panel. That sets its position and orientation, and H1 and H2 move with it.
- **Placement respects connectivity:** forced crossings are a placement defect.
- **PCBWay:** 5 boards, 1 assembled. PCBWay's assembly capabilities page gives a maximum assembled board of **250 × 500 mm** (read 2026-12-13). That is a hard ceiling on the outline, and the quote must confirm it. A rack side near 500 mm sits on that limit (§3.3).
- **Underside through-hole parts:** PCBWay assembles both sides. The underside MDR68s or DB37 are through-hole, soldered from the top. The fab README, the CPL side column and the assembly notes must say so.
- **Rules that no longer apply:** the rack limits (445 mm width, 88.9 mm height). The enclosure's earlier 0 mm margin concern disappears with them.
- **Public repository:** datasheets stay in the git-ignored prefab folder.

## 5. Approaches considered

1. **Our staged router alone.** It is proven on this board's rules, but it is the slowest; the last route hit three capacity walls.
2. **Ours plus a judged KiCadRoutingTools trial from the same placement.** *Chosen.* It costs more tokens. It is also the fair external-router trial already planned, and the user values reliable AI layout enough to spend on it.
3. **An outside router first, with ours for the critical nets only.** It might be fastest, but it bets on a tool that has never carried a whole board here. Rejected.

## 6. Carried into the enclosure

The enclosure is redrawn for three sides from the new board, generated as before. The 2026-12-13 enclosure review's findings are requirements:

- **Flanges and returns:** no flange or return may enter the board's or the IO Board's outline, and a test checks it.
- **Unsourced literals:** every unsourced figure is registered, with none left as a bare literal.
- **Narrow webs:**
  - The M12 anti-rotation pin's web must be cuttable.
  - Every narrow web is listed.
  - A lip under a usable minimum is zeroed and listed.
- **LED windows:** each LED window must see its LEDs.
- **BNC insulation text:** it gives the right distance (bushing to metal, not axis to metal).
- **Tests:** ruled positions are tested.
- **Tray geometry:** the tray is drawn.
- **State:** `build()` keeps no module state.
- **Cooler:** the CM5 cooler is counted, or its absence stated once.

## 7. What is left to the builder

- **Outline and layout:**
  - the outline's dimensions (§3.3);
  - which end is the Pi side;
  - the order of connectors along each side;
  - the island arrangement;
  - the stage cuts.
- **New circuit details:**
  - the exact parts for mic 2's chain and the copies' buffers, from parts already on the board where possible;
  - which spare `AHCT541` output feeds the barcode copy.
- **Box construction:** a folded-aluminium tray and lid remains the default.

**Mic 2's other destinations: recording NI only.** Mic 1 does not reach the task PC (`gen_breakout_analog_ni.py` docstring), so mic 2 doesn't either. MISC1's task-PC input (AI6, `J2` pin 25) is left free.

## 8. Effort and order

This is a re-layout, not an ECO. The expected sequence:

1. Schematic changes (goals 1–5).
2. Floorplan and placement.
3. The two routes and the judge's choice.
4. Gates.
5. Fab outputs, BOM and the enclosure.
6. A pre-fab check of what changed.

**Effort:** a week or more. Any stage that stalls through three driver runs is reported at once, not ground through.

The fab-ready b7ca2e5 stays on the branch's history as the fall-back, if the user decides to order it instead.
