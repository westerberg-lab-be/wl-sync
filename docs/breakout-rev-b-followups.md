# After breakout rev B: what is still owed

*2026-12-23.* Work that rev B creates and its plan
(`superpowers/plans/2026-12-13-breakout-rev-b-three-sided.md`) does not do. Until today most of it was
recorded only in a git-ignored ledger. Remove a line when it is done, or when it moves to a plan of its own.

## Needed before a rev B board can run a session

1. **The board MCU's firmware (U78, RP2354A), in Rust.** No plan yet. The board ships unprogrammed.
   - Inputs: the hub, wl-xmultitap (wl-xhub until 2026-12-23), merged at its main 8b21049: design §8 (format v1.2,
     `docs/superpowers/specs/2026-12-19-wl-xmultitap-design.md`) and `golden/link-v1.2/` (394 cases, the same bytes we
     confirmed at its ebb8856); rulings 159 (o), 177, 178. Our dated files keep the old name.
   - Why the lever is not measured, as that merge words it: reason 1, no lever seen (unplugged, or its presence or return
     wire broken); 2, a lever is plugged in but its line is faulty; 4, no reading. The hub's channel 2 is now called Tilt.
     The animal's button opens its contact when pressed, inside the hub only: bit 1 set is still "pressed".
   - Covers: hub and speaker framing, the eleven DAC channels and the not-measured level, lever and button,
     reward available, the photodiode cross-check, threshold relay and read-back, and I2C to the CM5.
   - From the hub's final review (relayed by wl-xcon, 2026-12-23; link format v1.2 unchanged): a lasting `0x8000` in
     slow-word sub-slots 11 and 12 means "hub threshold not confirmed". Report it as that, never as a default: light onsets
     may be timed at the wrong level. If the hub's converter stops, the button stays measured; its channels and the lever do not.
   - **Link versions** (agreed with wl-xmultitap, 2026-12-25; its design 8.8): accept major 1 with a minor of 2 or more, refuse
     `0x01` and every other major. **A refused version, and the time before the first sub-slot 0, read "not measured" everywhere:**
     outputs at -5.0 V, the link's bits marked too, with the reason and the version byte reported. A number read by the wrong rule is
     worse than none. The golden cases of v1.2 and v1.3 are the decoder's tests.
   - v1.3 (air temperature and humidity, door, the hub's slow bus; sub-slots 18 and 29 to 35) needs nothing from the decoder. Merged at
     its main b5bdb7a (2026-12-25), cases in `golden/link-v1.3/`. A link drop is five or more ticks in a row without a good frame.
   - All 64 raw slow words go to wl-xcon, each with its frame count and age, and the link's state, by a read-only Booth route. The
     box does not interpret them (wl-xcon asked for this and the status shape by 2027-01-31).
   - **Pulse and breath** (the user, 2026-12-25): two outputs more, on `U116` C and D. The firmware chooses which hub channel drives
     which output. The hub is to send a new value every 160 us, every 8th frame: draw the line between two values over 160 us, starting
     on the frame counter, so that the delay is constant. Never a line across a change of source. Built since ruling 200; the
     camera computer's two outputs are BNCs on the rack panel.
   - **Start the line and the converters' update at a fixed time after the start of the link's frame, later than the slowest decode; never
     free-running** (a requirement, 2026-12-25; the same rule as for the photodiodes' waveform). The hub and this board run on two clocks:
     a free-running 100 kS/s update drifts through the whole 0 to 10 us, and the 8.0 us for decode and writes is an allowance, not a
     fixed time. The delays below hold only with this.
   - Input to output, calculated: pulse 1.23 to 1.25 ms to the card and 1.26 to 1.28 to the camera computer, breath 1.53 to 1.55 and
     1.56 to 1.58. Of that the hub's add-on takes 1.02 and 1.32, its own conversion included, up to its tick; the hub 0 to 0.02 from
     the tick to the frame's first bit, likely 0.01 to 0.02; and this board 0.21 and 0.24 (`[pulse_breath]`), plus the slot.
   - **Lock the converter updates to the hub's tick** (a requirement, 2026-12-25): the same phase after every link-up. Else every hub signal's
     delay moves by up to 10 us from one link-up to the next, and a delay measured once does not hold.
   - **The joystick's delay is 94.5 us of the 100 allowed** (98.1 in the 12.5 MBd fallback), since the hub's building of the frame counts too.
     That term, 9.9 us, is a requirement on wl-xmultitap: tick to first bit within 20 us, its bring-up step 2.10. Not proven yet.
   - **Planned for link v1.4** (on paper at wl-xmultitap; its text comes to us first): channels 9 to 15, each named and scaled by its own
     slow word (45 to 63), never by its place, and opcode 5 to choose the sources.
     - Only the box sends opcode 5. wl-xcon gives the choice when a session is opened; the box saves it with the session and refuses a
       change during one.
     - After any loss of the link the box compares the words with the session's choice and sends the choice again if they
       differ. While they differ the channels read "not measured" and the box reports it. Each such event is logged with its time.
     - At 12.5 MBd the frame has no channels 9 to 15: the box holds those outputs at "not measured" by itself.
   - Low priority: `SLOW_BUS` (opcode 4), a service command a person sends to look for noise, refused during a session.
   - Pass "not measured" on as it is and never hold the last value. Until the hub's board changes, a booth cable fault can
     look like a button press for 3 to 11 ms. The box itself never rewards a press; wl-xcon was told (2026-12-23).
2. **The sync box software for rev B.** No design yet.
   - The Juicer's status line on GPIO19 (PIO UART), logged and passed on. 115200 8N1; a line is 500 bytes at
     most, for a buffer of 1024, at least every 250 ms in a run and every second otherwise. Its first word tells the pump:
     `XREWARD` the fast one, `JUICER` the parked slow one (wl-juicer, 2026-12-24).
   - Only the preset `q250` is supported (wl-juicer, 2026-12-24): flag any other preset in the status line's `cfg`.
   - Reward available, read from U78 over I2C, logged and reported to wl-xcon.
   - The stall warning: witness dark for `T_fault` while armed, and every unexpected disarm with its reason. `T_fault` is a
     fixed 500 ms (wl-juicer, 2026-12-24): it is no longer announced on the witness light, which carries no message now.
   - One status shape for wl-xcon (its XC-747, XC-750 and XC-755). Carry the Juicer's `armed` and `why` in it, not
     only witness-dark and reward-unavailable, which cannot tell the reasons apart. **`why=gate` is no longer a jam**
     (wl-juicer, 2026-12-24): it means PRIME or PURGE only, dark for up to 13.0 s a press (about 14.4 s after
     the weighing) plus at least 3.4 s. A missing dose reads `armed=0 why=retry warn=miss`, and the pump gets
     ready again by itself, after 5, 10, 20, 40 and then 60 s. No missing dose needs a person any more; `stall` is gone.
   - **"Ready, but the light can't be seen"** (wl-xreward main 8c07a94, `docs/fast-interface.md` 8.5): the light dark for 3 s without a break,
     while every complete line that came in that time, at least two, says `armed=1`. The board passes task requests on, the staff
     button gives nothing. The box reports the state once at its start and once at its end, apart from a stall, stops nothing, and
     marks such doses "confirmed by the totals, time not seen". **Rewards may go on only under these conditions, which the sender
     keeps, not the box** (wl-xcon, and at the kiosk wl-xarcade):
     - One reward at a time, started only on a line proved new that says `armed=1` and `queued=0`, pulses at least 70 ms apart. The
       next only when the last is settled.
     - Stop and alert if the status line falls silent, if a reward does not settle, or while `encoder` is run anyway.
     - **Until the programs can do this they send no requests, and alert.** The page describes none of it as built.
     - State on 2026-12-25: the pump's owner decided that rewards go on with an alert; agreed on paper by wl-xcon, wl-sync and
       wl-xarcade. The kiosk needs a new kind of request for it, whose design goes to the owner first.
   - The pump's new words pass unchanged: `ports`, `input` and `switch` in `warn`, `test` in `why` (its 4.3; `ports` and `input` are agreed on paper only). `ports`: the supply of the pump's
     fiber ports reads wrong, or did; if it was really gone, light and line were dark meanwhile. `input`: three requests came and the dose logic heard none, so
     the light says ready and no juice comes. `switch`: a switch to the motor is half on and heats. `test`: about 5 s of dark
     for a supply test, no fault.
   - **A stop from wl-xcon** (its 8.6, the fourth fiber, which does not pass our box; it sees the status line alone): steady light on that fiber for at least 3 s, then 1 s of dark,
     never more than 3 s, and again until the line shows `why=stop` with a `lock` number. wl-xcon has not answered yet on the 1 s and on `test`.
     - **Our simulation of repeated stops during one press** (2026-12-25; simulated, not reviewed by anyone else): at most **4** doses a
       press in a healthy box, **5** with one fault, **6** with the 206 pairs of faults, and none in the last 20 s of a run. The pump's lock was
       assumed never to act. The first stop came within 1.5 s of the press.
     - Two sets, the same maxima: stops at random times, and wl-xreward's 3 s and 1 s. In the second the pump never gets ready between
       two stops: in the model it needs 3.4 to 5 s (its page says at least 4.4 s). In the random set it can.
   - Lit is not "idle" any more: the new pump is lit for 22.5 ms between two doses of a run. Idle is 200 ms of steady light
     with nothing outstanding.
   - **The status line's uL are nominal** (`dose=65nom`). Record them as nominal, never as the volume given.
   - `RWD_CMD` (GPIO22) high for over 100 ms: reported on its own, apart from the next alarm (asked by wl-xcon, 2026-12-24;
     its commands are 12.5 ms). The Juicer gives one dose for such a line, then stops until it has been low for 1 s.
   - `rwd_dlvr` high for longer than any command or button pulse (13.3 ms at most, ruling 197): an alarm of its own. A failed
     one-shot part can hold it high (the reward design's review, 2026-12-23). With the new pump that is one dose, then dark, and
     the line falls again after 3 to 4 s, so later commands are given. It was also the first of two
     failures that together gave about 11 doses a minute with nobody pressing (ruling 197 (e)). The board's own stop now ends that
     (ruling 199). Still report every such pulse at once, not only a line that stays high.
   - After reward power returns, send no command for at least 1 ms: the lockout releases just after
     `RWD_AVAIL` first reads available, and a command in between is blocked.
   - Status line silent for 2500 ms: an alarm of its own, since the stall warning needs `armed=1` to count.
   - **Compare rewards commanded with doses witnessed, and flag every difference,** extra or missing. A dead reward
     fiber leaves the Juicer lit and `armed=1`, so no other report fires and water is counted that was never given
     (wl-xcon, 2026-12-23).
     - Compare the Juicer's totals **only when its line says `queued=0`:** `queued` counts the running dose too.
     - For wl-xcon (2026-12-24): the confirmed count within about 1 s of the last dose; commands and confirmed doses kept
       apart, and a difference reported as "unknown", never settled by a guess; rewards of up to 255 doses.
     - The board's schematic now prevents two causes of extra doses (the user, 2026-12-23; ruling 192): a lockout, so
       that a rail dip cannot send a command twice, and a manual button that works only while the witness is lit.
       Ruling 193 (the same day) adds a second lockout, a second lit timer, a dark timer and a button that a noisy wire
       cannot press. **The software comparison stays:** the user accepted three residuals by name (193 (f)), and a dead
       guard is silent until the alarm lines are read.
     - **Two checks that only software can make** (wl-juicer, 2026-12-23): a command with no dark on GPIO18 after it, and
       GPIO18 lit while the Juicer's status says disarmed. The second is the only sign of a witness line stuck low. The present
       Juicer would then save each press, up to 15, and give them all at the re-arm (193 (g)); the new pump refuses a
       press while it is not ready, and keeps none (ruling 197). GPIO18 is not captured yet.
   - **The reward path's four alarm lines** (ruling 193 (h)), in U78's firmware, reported over I2C. Nothing reads them today.
     - Pins 40 to 43 are `MCU_LIT`, `MCU_LIT2`, `MCU_SEQ` and `MCU_LOCK`. **They can be read by ADC only:** they never pass
       0.46 V, so a digital input always reads low. That keeps them inside U78's limit when it is off and +5V is up (0.5 V).
       Input buffer and pulls off, never outputs: the RP2350's erratum E9 (stepping A2) leaks into an enabled input.
     - Levels of pins 42 and 43 (`MCU_SEQ`, `MCU_LOCK`), worst case: no source high, under 0.02 V; one, 0.19 to 0.24 V; two, 0.38 to
       0.46 V. A step is about 270 counts of 4096. Compare with 0.10 and 0.31 V.
     - **Pins 40 and 41 (`MCU_LIT`, `MCU_LIT2`) carry two unequal sources each since ruling 199.** Their levels, worst case:

       | High | Pin 40 | Pin 41 | V |
       |---|---|---|---|
       | none | | | 0 to 0.011 |
       | the 200k source | `MAX_LEFT` | `BGT_LEFT` | 0.096 to 0.123 |
       | the 100k source | `SEQ_LIT_OK` | `LIT2` | 0.196 to 0.235 |
       | both | both | both | 0.296 to 0.347 |

       Compare with 0.05, 0.16 and 0.265 V. `MAX_LEFT` is high at rest, so pin 40 under 0.05 V with no sequence open means that +5V
       is off, or that the stop's counter has failed while the light is off.
     - `SEQ_LIT_OK` (pin 40 over 0.16 V) and `LIT2` (pin 41 over 0.16 V) differ for over about 0.7 s: one lit timer has failed.
       Compare these two decoded bits, no longer the two voltages. `MCU_SEQ` counts SEQ_RUN and DARK_LONG, and
       one step does not say which: with `LIT2` high it is SEQ_RUN. No step at all after 3 s without light is a fault.
     - **Time from the last light return (GPIO18) to the end of SEQ_RUN:** 0.36 to 0.55 s in health,
       1.9 to 2.9 s with a lost dose count (`U121`) or a first lit timer that always says "ready" (ruling 197 (e)). Over 0.7 s is a
       fault: take the box out of use. That is a first failure, before it does harm. **Judge only a sequence that ends with the
       light back and had no pump stop, disarm or task command in it, and skip every other.** A healthy box is over 0.7 s each time the
       pump stops during a button's sequence, and sometimes when a close train of commands runs into one. A sequence open past 30 s is the run
       itself: alarm at once. Holding `RWD_CMD` high would end it (below), but whether software may do that is not decided.
     - **`BGT_LEFT` still high (pin 41's 200k source) after a sequence has ended:** `U125`'s limit has failed. It shows 10 of its 11 faults.
     - **`MAX_LEFT` at a press at dial 8:** it must fall 0.4 to 0.7 s before `SEQ_RUN` does. If it does not, the board's own stop
       has failed. At dials 1 to 7 it never falls, so nothing is learned there.
     - The time from the last light return does not show `U125`'s limit, and at dial 1 it misses four of the lit timer's faults (named in the ruling).
     - **The next point is history since ruling 199: no pair of faults runs on any more, so nothing has to hold the line.** Tell
       wl-xreward and wl-xcon that too.
     - `RWD_CMD` held high for 5 s or more ended a run of the 198 fast pairs, if nobody pressed during the hold. A press in about
       its last 1.6 s, with a hold of 3 s or more, can start the run again as the light returns, with nobody pressing then. The
       same holds for the pump switched off and on: no press until the light is back, and none after. Neither ended the
       8 slow pairs: they started again by themselves after every dark. **Since ruling 199 a slow pair does nothing without a press;** one press at
       dial 8 then takes about 38 s for its 8 doses and stops, so it only looks like a run. Simulated, not measured. wl-xreward (its page, 8.3) and
       wl-xcon have the claim without these exceptions: to be told.
     - Read `MCU_LOCK` **before the enable first releases** after power-up. A lockout stuck high shows only then.
     - One press of the button gives 1 to 8 doses, set by a dial on the box (4 as shipped). The comparison has to
       expect these: wl-xcon did not command them.
   - **Staff rule, if doses come that nobody asked for, or go on** (ruling 197 (e); the lab's sheet for the rig). In this order:
     1. Switch the juicer off at its front.
     2. Unplug the reward fiber from the juicer before switching it on again.
     3. Press no reward button on that box, also not while the juicer is off or dark.
     4. The box is out of use until it is repaired.
     In the model steps 1 to 3 ended every pair that never stopped. Since ruling 199 a press gives at most 8 doses and then stops by itself,
     but a third failure can bring the run back, so the rule stays.
     Added by wl-xreward (2026-12-25): if the pump doesn't go off at its switch, take its battery packs off; and
     put the cap on its open reward port before switching it on again.
   - **The new pump's status line** (wl-xreward main 8c07a94, `docs/fast-interface.md` 4 and 6; its review is closed, the pump is on paper):
     - Longest line 500 bytes, a buffer of 1024 on the box. Pass every word on unchanged, also words the box does not know.
     - Any `lock` other than 0 needs a person. The locking words are `limit`, `extra`, `stop` and `stuck`.
     - "Possibly one dose more than counted" goes with `extra`, `moved`, `count`, `clock`, `logic` and `short`, in `why` or `warn`; not with
       `current` or `phase`.
     - With `clock` or `logic` the totals may stand still: `up` shows how old they are.
     - `fill` in `warn`: PRIME and PURGE wait for CLEAR, rewards go on.
     - A warning is over only when no line has named it for 15 s.
   - **A dial wire shorted to ground** (ruling 197 (f), not accepted): one press gives more doses than the dial shows, up to 8 in
     all, and eight presses in a row gave up to 8 more than they should (simulated). No line shows it. So for each press compare the doses
     witnessed with the number set on the dial, which a person has to enter: the box cannot read the dial. **Decided by the user,
     2026-12-25:** no dial read on the board, so that all four spare fiber channels stay free. This compare is the only check there is.
   - Report each manual button command to wl-xcon as its own event (wl-juicer, 2026-12-23): it delays wl-xcon's own
     doses and belongs in the animal's total. The box already captures `rwd_cmd` and `rwd_dlvr` apart, so a
     `rwd_dlvr` edge with no `rwd_cmd` edge is the button. A command that overlaps the button's pulse merges with it
     and comes out one dose short; the comparison must show that.
     A button pulse wholly inside a command does not show on either pin: the manual dose is lost, unseen.
   - What we accepted from wl-juicer's draft (agreed at `02098ba`, 2026-12-23): relay every valid status line, with `ovf` and
     `seq`, and its arrival time at the CM5 on the clock that stamps `rwd_cmd`; `T_fault` (a fixed 500 ms since 2026-12-24);
     report a command whose witness is still lit 350 ms later; report each cause as its own numbered event, with the
     raw counts and every write-off, since opposite errors cancel in a total. wl-xcon holds any latch.
   - Agreed with wl-xcon (2026-12-23): it latches the pause and holds the staff acknowledgement; none comes back to
     the box. Every regular report carries the latest event number, so a lost event shows as a gap, and an id that
     changes when the box's recorder restarts (the log header's `process_uuid` may serve).
   - Still to set with wl-xcon and wl-juicer: how often the box reports, what gap means lost, the message format.
   - Give wl-xcon the witnessed dose count, and the Juicer's `cfg=<N>rev` field unchanged.
   - **OPEN, for the user:** who copies the recorder's logs and both clock files ("Lab time on the box", below) off the box.
     Nothing does today. wl-xpreproc needs every file that overlaps a session listed in the sync box's DONE file, the clock
     files under a name that is not one of our logs'.
   - Whether the box is recording, answerable at session close (wl-xcon's XC-740), in place of a person's tick.
   - Fix `wl_sync/rp1/harness.py` `SPARE_PINS` **before any rev B board is connected**: GPIO18 and GPIO19 are
     driven inputs on rev B, and the harness would drive against them.
   - Update the pin map, then tell wl-phantom and wl-xpreproc.
3. **The Booth page's side of the box**, asked by wl-xcon on 2026-12-19: `GET /status`,
   `POST /hub/thresholds`, a trace stream, and the flash-check edges. To be designed with the user. One status
   shape should serve this and item 2.

## Owed to other repositories

- **wl-juicer:** its fiber draft is agreed at `02098ba` (2026-12-23, on paper). Its new pump's page (2026-12-24, on paper)
  counts a pulse of 3.1 ms or more, unbroken; the button's is 5.9 to 13.3 ms (ruling 197). Still owed: the button timers'
  real minimum and maximum, and word if the button, dial or lockout design cannot meet what the draft says of them.
- **wl-pcbr:** the six-layer exporter fix and the quote-aware `kicad_sch` fix (`c723ac2`).
- **wl-xtilt (was wl-shook), wl-juicer:** the `kicad_sch` fix, once it is on `origin/main` (`wlo forks --of wl-sync`).

- **The pulse's and the breath's outputs (ruling 200), to tell when they are agreed:**
  - The recording card runs 20 inputs: `J45` pin 65 is the pulse (AI18), pin 30 the breath (AI19), both NRSE.
  - The camera computer's card: read -4.90 V or less as "not measured", or use its +-10 V range. On +-5 V the marker sits at the
    edge. A box without power gives about 0 V, which looks like a value.
  - wl-xsavefile (wl-xpreproc): its rate check allows 50 Hz from 50,000. Every slower rate to fall back on trips it.
- **The photodiode traces' delay, for wl-xsavefile** (2026-12-25; calculated, nothing measured; link v1.4):
  - **Time onsets from the edges on P0.30 and P0.31, not from the traces.** The edge comes about 4.5 us after the light (a 2 V step, the
    threshold at 1.0 V; about 3.2 to 7.5 us for steps of 4 to 1.2 V). A step under the threshold gives no edge.
  - The trace passes 50 % about 186 us after the light (176 to 196), 171 to 191 us after the edge. Unknown until measured: the hub's building of the
    frame (0 to 9.9 us) and the wait for our converter (0 to 10 us).
  - A ripple of up to 2 % comes 120 to 150 us after the light, before the step: never time from the first movement. The step overshoots by
    12 % and is within 5 % at 219 us and within 1 % at 260 us, each plus 0 to 20.
  - Intan gets the trace 0.15 us later than NI. On the NI card PD1 and PD2 (AI6 and AI7) are read about 6 and 7 us after the digital lines, if it
    scans in order at 1 us a channel.
- **The probe sync input (ruling 201), to tell when it is agreed:**
  - wl-xsavefile: **the wave is on P0.7,** bit 7 of the first digital word. Told on 2026-12-26; its main reads by port line
    since `8415bab1`. With no cable the line reads a steady 0: the PXIe-6353 pulls each digital input down by 50 kΩ (20 kΩ least;
    its specifications of 2026-01-12, and the X Series manual, "Programmable Power-Up States"), so no resistor of ours is
    needed. With the base station off but connected, its output decides, and nobody has measured that: bring-up.
  - wl-xcon's rig sheet: SpikeGLX XD lines `7:31`, Sync tab NI digital bit 7. One cable, from the SMA of one module of the chassis
    only. Never more than 5.25 V on the BNC.
  - Both: a steady 1 or a steady 0 on that bit is a fault. Look for two edges a second at the start of each run.
  - The barcode to the probes would take the place of the wave: one SMA a chassis, one sync bit a probe stream.

## Rigs, boxes and NI cards (2026-12-23)

- **20 inputs at 50 kS/s is exactly the recording card's limit** and has not been tried on a card. If it does not run: 49,505 S/s,
  the last step over 40 dB (ruling 200 (e)).
- **Three rigs in the first year, so three sync boxes** (the owner, relayed by wl-orchestrator and wl-xcon): rig 1, then a
  training rig, then rig 2. The training rig has no neural recording at first but has both NI cards, so all four NI
  sockets are used on every box: 12 SHC68-68-EPM cables, listed by wl-xcon. The 2026-08-13 design and plan count two rigs.
- **Board assembly** (the user, 2026-12-23): PCBWay makes 5 and assembles 1; two more are assembled once that one passes.
- **No NI card is ordered** (the owner, relayed by wl-xcon). The 2026-08-13 plan's Task 1 Step 1 is still open.
- **The task PC's card is the PCIe-6353 (781049-01), in all three rigs** (the owner, 2026-12-23, relayed by wl-xcon). It
  replaces the PCIe-6343; the recording card stays the PXIe-6353. **No board change;** the parameters, tests, generators
  and sheet notes name it since Task 5h. NI 370784K-01's Figures A-5 and A-18
  differ only at pin 20 of each connector (NC on the 6343, APFI 0 and 1 on the 6353), which `J2` and `J3` leave open.
- **No margin gets worse.** The PXIe versions' specifications of 2026-01-12 and the PCIe-6353's own (NI, 2024-04-25, in
  the prefab folder) agree on every figure below.
  - P0's worst high-level curve (55 C, 4.5 V) reads the same in both, so the event inputs' 2.24 V margin stands.
  - One analog reading at +-5 V: 1.20 mV worst case, against 1.53 mV.
  - AO 0/1: the same +-10 V and 0.2 ohm.
  - Switched off, an analog input is 820 ohm to ground, against 1,200 ohm. No margin of ours uses that figure.
  - The analog outputs' power-on glitch is 1.5 V for 200 ms, against 2 V for 500 ms.
- **+5 V:** the PCIe-6353 without its disk-drive power plug gives at most 0.59 A, digital lines included. This board takes no
  +5 V from the task card (`J2` and `J3` pins 8 and 14 are open). `NI_5V` comes from the recording card, on `J45`.
- **The box sits on top of the rack** (the user, 2026-12-23), not on a shelf between the booth and the rack (AMD1 3.1) and
  not inside the rack. An SHC68-68-EPM needs about 150 mm beside the panel: a 67.3 mm plug and a 76.2 mm bend radius (NI
  drawing 192061-XX). With cables on all four sides the box therefore needs about 480 mm of width at its narrowest, against
  a 450 mm opening. The 480 is an estimate: about 250 mm of box, 150 for the NI side and 80 for the fiber side.
- **The NI cables are 2 m** (192061-02; the owner, relayed by wl-xcon). Measure the route from each computer's card up to the
  top of the rack, bends included, before they are ordered. It depends on where the computers sit in the rack.

## At close-out

- The rename to **wl-xtick** (the user, 2026-12-23; it was to be wl-xsync), in the order agreed with wl-orchestrator, after
  this branch merges. Its plan: wl-orchestrator `docs/renames.md`. Before starting, list what must not change: the
  barcode, the codec, the log format, and any name written into recordings.
- The board prints "wl-xtick breakout" (the user, 2026-12-23). The caption changes with the next placement
  (`hardware/gen/gen_breakout_pcb.py`, `CAPTION`), the enclosure's titles with Task 16. Both before the order.
- Then wl-phantom to **wl-xghost** right after it, planned together so that wl-phantom is touched once (relayed by
  wl-orchestrator, 2026-12-23; confirm with the user before starting). Also changing: wl-juicer to wl-xreward, wl-xpreproc to wl-xsavefile (last). Our files name them.
- wl-xhub is now wl-xmultitap (its 8b21049, 2026-12-23). Citations in the rulings, learnings and `datasheet-params.toml` name
  the commit they were read at and stay.
- wl-touchtrain is already wl-xarcade (its 41cc115, 2026-12-23). Update our undated mentions (`git grep wl-touchtrain`).
  Its kiosk design keeps its old file name, so citations of that path stay.
- wl-shook is now **wl-xtilt** (its e020127, 2026-12-23), its package `wl_xtilt`, its signal "Tilt" and its
  `hardware/shook/` `hardware/tilt/`. Rev B's nets, sheets, board text and log format have no "Shook" (checked
  2026-12-23). Update our undated mentions: `git grep -i shook`.
- The box's own rename, which the user approves and runs.
- `wl.yaml`: declare `hub-link-format` under `consumes` when the firmware implements it.

- **Stage 12: 13 supply pads have no way out by the plane stage's own search,** before and after ruling 200: `U80`, `U81` and `U116` pins 27 and
  28 (-12V and +12V; at 0.25 mm they have one, at the rails' 0.4 mm not, so a neck needs a ruling), `U116.30`, `C200.2`, `C218.2`, `R331.1`,
  `U11.19`, `U78.47` and `U89.16`.
- Stage 10's search has not been run round the recorded copper of rulings 200 and 201 yet.
- Tasks 16 and 17: three insulated-BNC holes are not in the enclosure generator (`panel-elevations.md` S.2): the camera's two on the rack
  panel (x 293 and 311, 42 mm up) and the probe sync input's on the rack-end panel (y 36, 42 mm up). The third one's label is
  "PROBE SYNC IN 0-5 V".
- **Tests that fail on 2d6cc82 and since:** `test_extract_writes_the_obstacle_schema`, `test_fan_way_is_free`,
  `test_fill_order_is_kicads_priority_order`, `test_zone_fills_repeat_exactly`, `test_rules_match_dru` (it wants 121 nets), nine in
  `test_enclosure.py` (`FRONT_LEDS` is gone from the placement checker), and stages 10 to 13's own, which are not routed.
- Before the order: `J62`'s contact, JST SPH-002T-P0.5S: DigiKey stocks reels of 8,000; the cut strip looked discontinued.

## Separate from rev B

- Bench day for the recorder: `next-session.md`, Step B.
- First board, reward path (rulings 192, 193 and 199, `hardware/gen/reward_path_model.py`; placed). These
  failures are silent in normal use, so only a check finds them:
  - **Wire the button by the names on the switch, not its numbers:** CIT terminal 2 (NO) to hole 1, 3 (NC) to hole 2, 1 (COM) to hole 3.
    Number to number is the order that looks dead and is unsafe.
  - **Hold each button and each remote down, twice. On every new board, and again whenever a button or a remote is
    replaced or rewired.** Dial at 2, the Juicer armed and disconnected from the animal. Hold the button 5 s, let go, wait, and do it again.
    Both times two doses must start within about 0.1 s, while it is held, and none may come when it is let go.
    - Doses when it is let go: its NO and NC wires are exchanged. **Do not use the box:** a loose wire can then give
      doses with nobody pressing (14 to 18 in 18 s at dial 2, simulated). It gives the right number per press, so counting doses does not find it.
    - Works on the first hold and not on the second: NO and common are exchanged, or the cap on `J5`'s second port is missing.
    - Nothing at all: another wrong order. One of them, NO on ground with NC on the common's hole, is as unsafe as the
      first case. Rewire it; do not leave it as "just dead".
  - **Dip each rail and see both lockouts clear.** Hold `RWD_CMD` high, take one rail 0.5 V under its trip for 1 ms and
    back, and see `RWD_LOCK_Q` and `RWD_LOCK2_Q` both low and no light. Do +5V, +5V_FIB and +3V3. A lost clear defeats both
    lockouts, and no alarm shows it. A dead +5V trip, or U105 dead, still passes: each hides the other.
  - Measure the three CD4541B timers (U123, U124, U129) and the second lit timer against ruling 193 (d): the CD4541B's
    datasheet gives no tolerance. The step timer must stay under 3.4 s, wl-juicer's hard ceiling: past it, a disarm and
    re-arm could pass as a dose.
  - Press while the Juicer is disarmed, then re-arm: no dose may come. With the present Juicer, a witness line stuck low would
    queue every press.
  - **Measure the button's pulse at `RWD_DLVR` on the first board, before the pump is connected:** 5.9 to 13.3 ms
    (ruling 197). `R191`, 953k, is near the 74HCT123's 1000k limit, so leakage at that pin counts for more than before; under
    4 ms the new pump could miss doses.
  - Press at 4, disarm during the first dose, re-arm: at most one dose may follow. A dead step timer and a dead dark timer together give more.
  - **The board's own stop (`U130`, ruling 199). It is silent when it fails, so check it on every new board:** the meter readings, the button's
    pulse (above) and `RWD_BTN_PULSE` at rest first, before the pump is connected; the dial 8 press last.
    - One press at dial 8, Juicer armed and disconnected from the animal: 8 doses, and `U130` pin 13 (`MAX_LEFT`) falls 0.4 to 0.7 s before
      `SEQ_RUN` does. If it stays high, the counter does not count. Repeat it now and then: about 0.5 mL.
    - Power off, with a meter: a diode drop from `BTN_PULSE2` (`C302`) to `MAX_LEFT` (`D62` pin 3), another to `SEQ_RUN` (`D63` pin 3), and
      2.2k across `R403`. Nothing else finds `D62` or `D63` open or `R403` shorted.
    - `RWD_BTN_PULSE` (`U122` pin 11) low at rest. Stuck high it does nothing until the first press, and then (at dial 2
      and up) holds the reward line high for good, with `SEQ_RUN` open. So read it before that press.
  - Check each of the two dose limits alone, at its test point: `TP25` (`SEQ_DONE`) and `TP26` (`BGT_LEFT`).
  - **Before the order:** confirm `C295`'s solder profile, land and height against the maker's drawing (KYOCERA AVX,
    cb-petht.pdf). Its land in our library is an estimate, and two sellers give different heights, 4.50 and 5.7 mm. Until
    then it is soldered by hand after reflow, since its cracks are put down to reflow heat (`hardware/breakout/fab/README.md` §0 item 13).
- First board, the pulse's and the breath's outputs (ruling 200):
  - **Before the two camera BNCs are wired, measure each shell to the panel with an ohmmeter: open.** The drawing does not name the
    flange's material.
  - **Put no supply on the two camera BNCs.** They are outputs. 24 V left on one burns its 1 kΩ and its 330 Ω (0.48 W and 0.16 W in 0603
    parts, calculated); the recorded copy moves 13.5 mV for 71 us (ruling 200 (a)). Look at what is on the cable's far end before it is plugged in.
  - With the link off, both BNCs and `J45` pins 65 and 30 read -4.90 V or less.
- **First rig, the photodiode's delay, with a fast LED on the real sensor:** 1,000 steps at random times. Scope the LED's drive, `J36` pin 25
  (PD1; pin 57 PD2), the Intan BNC, and `J45` pin 1 (PD1; pin 39 PD2), and record it on the NI card too. Once per box and hub, and
  again after every change of firmware or link. In every session the trace's 50 % less the edge is one number: a move of over about 1 us means
  something changed.
- First rig with probes, PROBE SYNC IN 0-5 V (ruling 201):
  - With an ohmmeter first, as `hardware/assembly-checklist.md` has it. At the base station: the SMA's shell to the chassis.
  - **Measure the SMA's high and low level with the cable on, and its drive.** imec states neither. The card needs 2.31 V at the SMA.
  - Sync on: bit 7 toggles every 0.5 s. Cable out: a steady 0. Sync off: a steady 1. Our box switched off: the wave is still recorded.
  - **Count bit 7's edges over 10 minutes: two a second, no pair closer than 0.4 s.** A pair would mean noise or a loose cable. If
    one is, switch on NI's line filter for it (160 ns or 10.24 µs, specification p.17).
  - **Record `J36`'s 16 analog inputs for 10 minutes with the wave on, and again with the cable out.** Average each on the wave's
    edges: the step should be under one count. This is the first digital line in that cable.
- **Measure the ripple on +12 V and -12 V, at `TP1` and `TP2`, with `U2` loaded** (rulings 196 (d), 198). The analog tracks on
  L4 were allowed on an assumed 50 mV peak at 300 kHz; about 62 mV would reach 2 steps of the recording card in the worst case.
- First rig, `J45`'s cable (ruling 178; asked by wl-xcon, 2026-12-23): measure how much the digital lines disturb the lever
  and the button (AI16, AI17) inside the shared SHC68-68-EPM. Record both with the digital lines idle, then with event
  codes and barcodes running. Nothing we have read gives this figure. wl-xcon looks at the lever's noise from its side.
- First board, port caps: with the chosen cap on each open ST receiver, shine the room's light and a bright lamp on it and
  see that its output stays dark. No maker found publishes a cap's opacity at 820 nm (wl-juicer, 2026-12-23), and an open
  witness port can read room light as "armed". The cap in the design is L-com DSTCP-RSTADPTN.
- Clock sync over PTP on the CM5. **Unverified:** these come from a satpulse.net article of 2026-11-29 on CM4/CM5
  PTP. We have not measured any of them, and each must be checked at its source before use.
  - Comparing the network chip's clock (BCM54210PE) with the system clock by `PTP_SYS_OFFSET_EXTENDED`'s midpoint
    reads about 31 us early, three times our bar. `clock.cross_check_ns` would need the correction.
  - Reading that clock over MDIO takes about 2.27 ms on the Raspberry Pi kernel, about 861 us on mainline.
  - About 265 ns of ingress delay is not compensated; PPS timestamps are polled every 0.25 s; the clock does not run
    without a network carrier; our note also says "ptp_minor_version 0", without the reason.
  - `SYNC_OUT` only, and the IO Board's silkscreen says pin 9 for what is pin 6.
- The boxes' addresses on the isolated lab network are not assigned yet. Do not pick one: `wlo learn network`.
- **What the box needs from the lab network** (asked by wl-works and wl-stack, 2026-12-23): one port per box, copper RJ45, 1 Gb/s
  (the CM5 IO Board's only port), with PTP; no power over Ethernet. About 40 KB/s of recording. A copper SFP module in a 25G
  switch is untested with the box: the port and module must run at 1 Gb/s and still timestamp PTP in hardware.
  **Use unshielded cable:** a shield could join the board's ground to the switch's, a second path beside `J56` [engineering
  judgment, not measured].
- Lab time on the box, agreed on paper with wl-time (2026-12-23; nothing built or measured, and any change to the box
  is the user's to approve):
  - The barcode and systemd-timesyncd stay, with the lab clock as the only NTP source. `ptp4l` sets only the network
    port's clock.
  - The recorder saves, once a frame, the tick against the system clock. It already reads both
    (`wl_sync/rp1/backend.py`, `_set_bracketed`) and does not save them. A separate file, not the log.
  - The system clock against the network port's clock, at least once a second, raw readings, in its own process:
    wl-time's `wl-clock` does this, in its own file (settled 2026-12-23). Both files' shapes are agreed with wl-time and
    wl-xpreproc before anyone builds. Compare barcode jitter and edge delay with and without it.
  - wl-time's file is settled (its `docs/wl-clock-port.md`, schema 1, 2026-12-24): 1 to 3 readings a second from .90 of it,
    each `raw_before`, `sys_before`, `phc`, `sys_after`, `raw_after`, all written. The two files are joined on
    `CLOCK_MONOTONIC_RAW`, and both carry the `boot_id`. They go in `clock/port` and `clock/tick` under the output folder, by
    UTC date.
  - **We owe wl-time our tick file's exact shape before we build it.**
  - The jitter comparison on the bench: without it, and with 1 and 3 readings a second, with the `pmc` query it starts every
    5 s at no fixed phase, and with its restarts. It stops under 1 GiB free or after 10 s without the port's clock, and its
    service starts it again.
  - The PIO rate is measured against the box's NTP clock. While the lab clock catches up after an outage it may run 1 ppm
    off, all of our target; leave those hours out.
  - Its tests on our box come after the recorder's bench day.
