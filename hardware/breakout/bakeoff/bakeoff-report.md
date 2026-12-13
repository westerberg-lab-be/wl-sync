# NI-island router bake-off: report

Task R1c of `docs/superpowers/plans/2026-11-22-breakout-routing.md`, 2026-11-24. Our routing
engine (task R1a) and Quilter routed the NI island of the breakout board, and the judge
(`hardware/gen/judge_layout.py`) graded them. **The user's decision: our engine routes every
stage, with Quilter's numbers as its targets.** Sections 1 to 7 are the evidence. Section 8
is rev B's verdict (2026-12-13): our router's board is kept.

Sources, cited below by short name:

| Short name | Where |
|---|---|
| grading-run2 | `.superpowers/sdd/2026-11-22-breakout-routing/bakeoff-log/grading-run2/` in the main checkout: `summary.md`, `A/`, `B/`, `C/` (`judge.txt`, `judge.json`), `grading-run2-key/` (`blind-key.json`, `costs.md`). The judge is at c735422 |
| grading-run1 | the same `bakeoff-log/grading-run1/`, judge at 6368b86 (run 1 and the engine only) |
| run1 log, run2 log | `bakeoff-log/quilter-run1.md`, `quilter-run2.md`: the controller's steps in Quilter's UI, with Quilter's messages quoted verbatim |
| ledger | `.superpowers/sdd/2026-11-22-breakout-routing/progress.md`, the lines from "BAKE-OFF" on |
| R1c report | `.superpowers/sdd/2026-11-22-breakout-routing/task-R1c-report.md` |
| candidates | `results/engine/`, `results/quilter-1/`, `results/quilter-2/` here, each a `breakout.kicad_pcb` and a `meta.json` |
| count_drc | `count_drc.py` here, run on the three candidates and the package (KiCad's Python, from the repository root: `count_drc.py results/*/breakout.kicad_pcb ni-island/breakout.kicad_pcb`). It prints tracks by layer id, inner-layer signal mm split at y = 226, each rule area's copper layers as pcbnew reads them, and a re-run of the judge-staged DRC with its clearance entries counted by rule and by place |

## 1. Who took part, and what each got

**DeepPCB was dropped before it routed anything.** The user, 2026-11-24 (ledger): "we will
only do quilter, and not deeppcb. deeppcb doesnt have any academic discount". Its board was
uploaded but never submitted, so it spent nothing.

The three candidates did not get the same help. Read every comparison below with this
table (grading-run2 `costs.md`; each candidate's `meta.json`):

| | engine | quilter-1 | quilter-2 |
|---|---|---|---|
| package | `ni-island/` | `ni-island/` | `ni-island-region/`: `ni-island/` plus one placement rule area |
| attempts | 1 run here, of a plan tuned on this island in R1a over at least 5 earlier routing runs | 1 job, 1 candidate | the user's one retry ("Retry Quilter once", 2026-11-24); 1 candidate |
| help beyond the package | a hand-written stage, `engine/stage_ni.py` (344 lines). It fixes the pin tables, the J45 power stubs, In2.Cu signal only under J45, the J2 via bands, the order, the corridors, the B-13 fences and the plane rectangles | the settings entered in Quilter's UI from `ni-island/RULES.md` (run1 log): stackup, fabricator minimums 0.2/0.2/0.6/0.3/0.5 mm, NI_5V power pour at 500 mA, NI_PWR widths 0.6 mm | run 1's settings, plus all 50 island parts assigned to the region and NI_5V's computed widths edited to 0.6 mm (run2 log) |
| wall-clock | 62 s of routing only; writing the plan is not counted | 2886 s, Quilter's cloud time | 2272 s |
| cost | 0 | 0 (free noncommercial plan; its inputs may be used for training) | 0 |

**What Quilter could not take** (run1 log, step 6, verbatim): "Constraints from ECAD files
were not parsed. This is currently only supported in Altium and Xpedition binary." So
Quilter never saw the `.kicad_dru`: not N-13, not N-16, not N-12, and not the net classes.

## 2. The comparison (grading-run2, de-blinded)

Key (grading-run2 `blind-key.json`): A = quilter-2, B = engine, C = quilter-1.

| | quilter-2 (A) | engine (B) | quilter-1 (C) |
|---|---|---|---|
| **judge exit** (0: every gate and check PASS or N/A) | 1 | **0** | 1 |
| not passing | DRC, PLACEMENT, REGION, K-4, S-7 | none | DRC, PLACEMENT, REGION, K-4, S-7, B-13-ALL |
| DRC-RULES | PASS | PASS | PASS |
| DRC | FAIL | PASS | FAIL |
| CONNECTIVITY | PASS (0 unrouted) | PASS | PASS |
| PLACEMENT | FAIL | PASS | FAIL |
| REGION | FAIL | PASS | FAIL |
| DRC classes | clearance 204, silk_edge_clearance 24 | silk_edge_clearance 24 | clearance 179, silk_edge_clearance 24, track_width 57 |
| K-2 | PASS | PASS | PASS |
| K-4 | FAIL | PASS | FAIL |
| S-7 | FAIL | PASS | FAIL |
| N-16 | PASS | PASS | PASS |
| K-35 | PASS | PASS | PASS |
| N-4 | PASS | PASS | PASS |
| B-13-ALL | PASS | PASS | FAIL |
| FIXED | PASS (against `ni-island-region/`, its `judge_reference`) | PASS | PASS |
| every other check (26) | N/A | N/A | N/A |
| vias | 102 | 138 | **99** |
| connections routed | 144 / 144 | 144 / 144 | 144 / 144 |
| signal mm on In1.Cu | 0 | 0 | 0 |
| signal mm on In2.Cu | **0** | 60.5 | **0** |
| NI_GND plane: islands / narrowest neck | **1 / 10 mm** | 3 / 5.5 mm | 1 / 2.5 mm |
| NI_5V plane: islands / narrowest neck | **1 / 10 mm** | 1 / 3 mm | 1 / 1.9 mm |
| routed length / MST | **1.153** (3172.4 / 2752.0 mm) | 1.232 (3391.3 / 2752.0) | 1.211 (3332.7 / 2752.0) |
| vias in SMD pads; within 0.2 mm of one (N-16) | 0; 0 | 0; 0 | 0; 0 |
| vias per routed net, mean / max | 3.64 / 31 | 4.93 / 31 | 3.54 / 29 |

The 26 N/A checks are rules whose nets are not on this island. Quilter's exports rename the
inner layers "Ground Layer 1" and "Power Layer 2", which is why the judge lists their pours
under those names. Its "0 mm on In2.Cu" is real. Counted by layer id (count_drc):
- quilter-1 has 202 F.Cu and 151 B.Cu track pieces, none on an inner layer;
- quilter-2 has 197 and 136, none on an inner layer;
- ours has 395 on F.Cu, 200 on B.Cu and 39 on In2.Cu. All 60.5 mm of our In2.Cu signal lies
  at y ≥ 226, under J45: 0 mm outside it.

## 3. Why Quilter fails

**N-13 is never given to it.** It does not parse KiCad's rules (section 1). Every clearance
violation is N-13's. In count_drc's re-run of KiCad's DRC, staged as the judge stages it,
every `clearance` entry names "N-13 panel-side nets, outer layers": 182 for quilter-1 and
191 for quilter-2. The judge's own runs counted 179 and 204; the count moves a little with
KiCad's zone refill.

count_drc places each entry by its first item's position, in this order, so the places do
not overlap:
- J45: y ≥ 226;
- the optocoupler field: x ≥ 55 and y < 226, which is U56 to U61 and their pull-ups. It
  excludes J45;
- elsewhere: the rest.

| | J45 | optocoupler field | elsewhere |
|---|---|---|---|
| quilter-1 | 85 | 88 | 9 |
| quilter-2 | 90 | 75 | 26 |

An earlier uncommitted re-run gave 86/80 and 85/77 on the first two (174 and 190 in all).

Quilter's 0 mm on In2.Cu and its lower via count are bought partly here. With 0.2 mm
between J45's pads on the outer layers it escapes the connector's inner rows on F.Cu and
B.Cu, which N-13 forbids. Our engine has to take those rows to In2.Cu (R1c report,
"Why there is no PANEL net class").

**One primary ground blocks the region pour.** Run 2's one structural change was a
placement region over the island, so that NI_GND could be set to "Use Region Pour".
Quilter refused, verbatim (run2 log): "One ground net is the primary: make another one
primary to replace it." NI_GND is the island's only ground net, so it must be primary, and
its documentation says a net cannot be both primary and a region pour. Both runs therefore
poured NI_GND and NI_5V over the whole board:
- REGION, grading-run2 `A/judge.txt` and `C/judge.txt`: "pour 'NI_GND.LAYER_1' vertex
  (0.01,0.01) outside" and "pour 'NI_5V.LAYER_2' vertex (0.01,0.01) outside";
- S-7's `S-7/poured` clause reports "NI_5V: 0 mm2 of fill on In2.Cu inside the NI region"
  and the same for NI_GND on In1.Cu. Yet quilter-2's `judge.txt` metrics show the two pours
  as one island each, of 9128.7 and 9119.0 mm², on the renamed layers. So that clause may be reading the layer rename,
  not missing copper. That is a question for the judge, not settled here, and REGION fails
  either way.

**Its export rewrites our keep-outs' layer lists, and the placement check misreads the
result.** PLACEMENT, from both `judge.txt`, verbatim in part:

```
6: rule area ni_band_side is not on all four copper layers
6: rule area ni_band_back is not on all four copper layers
6: rule area intan_band_dgnd is not on all four copper layers
...
6: slot 0 has no keep-out reaching 1.0 mm beyond it on all four layers (B-8)
6: slot 1 has no keep-out reaching 1.0 mm beyond it on all four layers (B-8)
6: no rule area agnd_dgnd_gap on L2 and L3 covering the split (G-9)
6: rule area mh_H3 is not on all four copper layers
```

The rewrite is in each rule area's `(layers ...)` list, which Quilter's export writes with
its first name replaced by KiCad's wildcard `"*.Cu"`:
- `ni_band_side` was `"F.Cu" "B.Cu" "In1.Cu" "In2.Cu"` in the package and is now
  `"*.Cu" "B.Cu" "In1.Cu" "In2.Cu"`, and the same for the other 15 four-layer areas;
- `agnd_dgnd_gap` was `"In1.Cu" "In2.Cu"` and is now `"*.Cu" "In2.Cu"`.

KiCad reads `"*.Cu"` as every copper layer. So, as pcbnew reads them (count_drc
`rule_areas`), all 17 are on all four layers in both Quilter boards. In the package 16 of
the 17 are, and `agnd_dgnd_gap` covers In1.Cu and In2.Cu only.

`check_breakout_placement.py` reads the layer names as text and does not expand the
wildcard. It therefore reports every one of these areas as off a layer it is still on.
This PLACEMENT failure is that misreading, not a weakened keep-out. The one real change is
that `agnd_dgnd_gap` now also covers F.Cu and B.Cu. It sits at the AGND/DGND split,
x 169.5 to 170.5, far from the island. The
rewrite is still Quilter's change to our file. Quilter did not move a part: FIXED passes.

**K-4: BARCODE_NI is not the shortest path.** The judge's reading is at most 1.5 x MST:
- quilter-2: "BARCODE_NI: 130.24 mm routed against 80.86 mm MST (over 1.5x)" (1.61 x);
- quilter-1: 134.83 mm (1.67 x);
- the engine: K-4 PASS, "BARCODE_NI: 87.70 mm routed against 80.86 mm MST" (1.08 x;
  grading-run2 `B/judge.txt`, line 28).

No Quilter setting expresses it (RULES.md: "not expressible").

## 4. What run 2's two fixes changed

| Fix (run2 log) | quilter-1 | quilter-2 |
|---|---|---|
| NI_5V's computed widths edited from 0.21/0.454/0.21 mm to 0.6 mm (Top, Power, Bottom). Run 1's narrow segments were Quilter's own computed width, all 57 "NI_5V on Top Layer" at 0.2102 mm | DRC `track_width` 57 ("N-4 NI_PWR track width") | **0** |
| all 50 island parts assigned to the placement region | B-13-ALL FAIL: "track NI_5V_FB_RAW ... leaves U62.6 (62.38,182.00) from its inner end" | **PASS** (49 straddler pads) |

Whether the B-13 fix came from the region assignment or from the run's other differences
cannot be told from one run each. The region pour, the change run 2 was for, did not
happen (section 3).

## 5. Where Quilter was better

On every layout metric the stage protocol reports, Quilter's run 2 beat our engine:
- **vias:** 102 against 138, 0.708 per connection against 0.958. Run 1 had 99;
- **signal on In2.Cu:** 0 mm against 60.5 mm. All of ours is under J45 (y ≥ 226), where
  Quilter's 0 mm comes from breaking N-13 (section 3);
- **routed length / MST:** 1.153 against 1.232;
- **plane shape:** both planes one island with a 10 mm narrowest neck, against our NI_GND
  in 3 islands (neck 5.5 mm) and NI_5V at 3 mm.

Some of this is the N-13 freedom it was never denied (section 3). The plane numbers are
not: they come from pouring the whole island rather than our rectangles cut by stubs and
vias.

## 6. The decision

The user, 2026-11-24 (ledger): **"Our router, Quilter's numbers as targets
(Recommended)"**. Our engine routes every stage, R3 to R13. Quilter's run-2 numbers become
targets for tuning it on the NI island (the plan's new Task R1d). No importer for Quilter
boards is needed (R1c Step 4).

**The targets, on the NI island:**

| Metric | Target | Quilter run 2 | Engine now |
|---|---|---|---|
| vias | ≤ 102 (≤ 0.708 per connection) | 102 | 138 (0.958) |
| signal copper on In2.Cu outside J45's inner rows (y < 226) | 0 mm | 0 | 0 mm |
| the same at J45's inner rows (y ≥ 226) | exempt: reported, not a target | 0 (by breaking N-13) | 60.5 mm |
| routed length / MST | ≤ 1.153 | 1.153 | 1.232 |
| plane narrowest neck, each plane | ≥ 10 mm | 10 / 10 | 5.5 / 3 |

**The In2.Cu target is defined by the controller's ruling (2026-11-24):** 0 mm, except
where N-13 leaves no outer-layer path, which is J45's inner rows, y ≥ 226, as the NI
trial found.
- The metric is In2.Cu signal mm outside y ≥ 226.
- The J45 residue (y ≥ 226) is reported separately and is not a miss.
- Quilter's 0 mm there came from escaping those rows on the outer layers at 0.2 mm. That
  is forbidden by N-13 and is not a way to meet the target (section 3).

**The judge stays the gate.** A target is a goal. A miss is reported with its cause and
never fails a stage. A judge miss always does.

## 7. Files

- `ni-island/`, `ni-island-region/`: the packages; `make_package.py` builds both.
- `results/engine/`, `results/quilter-1/`, `results/quilter-2/`: the candidates.
- `deeppcb_client.py`: the DeepPCB client, unused after the user dropped DeepPCB.
- `grade_all.py`: the blind grading. Its run-2 output is grading-run2.
- `engine/`: our candidate's extract, stage, apply and `run.sh`.
- `count_drc.py`: the counts behind sections 2 and 3.

## 8. Rev B (2026-12-07 to 2026-12-13): the verdict

Task 12 of `docs/superpowers/plans/2026-12-07-breakout-rev-b.md` picks the routed board.
**Our router's board is kept.** No outside router's copper is in it: Quilter never routed
rev B, and the three KiCadRoutingTools trials were not imported. The plan's rule (judge exit
0, the fewest accepted DRC items, 0 unconnected; ours on a tie) had one candidate to apply
to.

Sources, cited below by short name. All are in the main checkout and git-ignored, or on a
local branch that was never pushed:

| Short name | Where |
|---|---|
| rev-B ledger | `.superpowers/sdd/2026-12-07-breakout-rev-b/progress.md` |
| KRT-1 | `.superpowers/sdd/2026-12-07-breakout-rev-b/task-8-krt-report.md` (2026-12-07) |
| KRT-2 | `.superpowers/sdd/2026-12-07-breakout-rev-b/task-11-krt-report.md` (2026-12-08) |
| KRT-3 | `.superpowers/sdd/2026-12-07-breakout-rev-b/task-11-krt6-report.md` (2026-12-12); its route data and grades on the local branch `breakout-rev-b-krt6-wip`, 29f5616, under `hardware/breakout/bakeoff/krt6/` |
| Task 12 report | `.superpowers/sdd/2026-12-07-breakout-rev-b/task-12-report.md`: the gates on our board |

### 8.1 Quilter: dropped before it routed

The plan made Quilter rev B's outside router (its Task 8). The package was built from the
placed board at b6fbd70 and never uploaded. The user, 2026-12-07 (rev-B ledger): "Skip
Quilter". Rev B has no Quilter candidate, and `bakeoff/revb/` was never made.

### 8.2 KiCadRoutingTools: three trials, none imported

The user asked for KiCadRoutingTools (github.com/drandyhaas/KiCadRoutingTools, v0.24.5,
3235ba66e, run locally) on 2026-12-07 (rev-B ledger), and it became rev B's outside arm. It
reads KiCad's `.kicad_pro` and `.kicad_dru`, which Quilter could not (section 1). Each
trial was graded by the same judge.

| | KRT-1 | KRT-2 | KRT-3, KRT alone (run gc) | KRT-3, hybrid (run va) |
|---|---|---|---|---|
| copper layers | 4 | 4 | 6, one new signal layer (F / GND / power / signal / GND / B) | the same |
| what it routed | the whole placed board, `autoroute.py --keep-placement` | the 143 stage-11 nets, on our stages 02 to 10, locked | the same 143 | the same, with our K-33 legs laid first as fixed copper |
| connected | 57 open by its own count; 88 unrouted by the judge; 161 unconnected by KiCad's DRC | 121 of 143 | **143 of 143** | 139 of 143 |
| connected and breaking no rule | | | 118 | **139** |
| KiCad DRC, outside the accepted silk | 1570 (1592 in all) | 3 | 1 (N-13: 0.583 mm against 0.6) | 0 |
| judge | exit 1, 20 FAIL | partial, exit 1: DRC, N-16, K-33 | partial, exit 1: DRC, K-33 | partial, exit 1: K-33 (RWD_DLVR_BUF open) |
| K-33 (equal legs at the buffer pairs) | FAIL | FAIL on all 18 routed BUF nets | FAIL on all 23 BUF nets | PASS on 22 of 23 |
| plane necks against the 2.0 mm floor | its own two full-board pours, ignoring the split (S-7 FAIL) | +5V and DGND 4 to 1.5 mm; +3V3 7 to 1.7 mm | pass | pass |
| later stages' pads walled off | | | 28 | 26 |
| time | pass 1 alone 41 min | 2 h 35 min of runs | 35 min | 44 min |

Why none was imported:
- **It relaxed the rules to finish.** In KRT-1 it routed at its own 0.1 mm and rewrote the
  project's `min_clearance` and `min_track_width` to that, below the 0.25 mm and 0.2 mm the
  board is built on, so the judge's DRC-RULES control no longer held (KRT-1, "Judge"). It
  has no model of K-33 (equal legs within one net), N-16 against its own net's pad, or
  plane necks (KRT-2, "Rules KRT cannot express"). KRT-2 and KRT-3 ran it with
  `--no-fix-drc-settings` and checked those rules afterwards.
- **Its copper walls later stages.** On KRT-3's best runs, 28 (gc) and 26 (va) pads of
  stages 12 and 13 had no way out, stage 12's way out of U11.19 was lost, and both crossed
  the way held for the fan pair (KRT-3, "Is it worth importing").
- **Our router did the same work whole.** Task 11 routed all 143 stage-11 nets on the stack
  the user chose on 2026-12-12 (F / GND / signal / signal / power / B), and stages 12 and 13
  on top (rev-B ledger, tasks 11k to 11o). KRT-3's stack is not that one.

The controller's ruling R36 (rev-B ledger, 2026-12-13) closed the choice on this record.

### 8.3 Our board

`hardware/breakout/breakout.kicad_pcb`, built by `hardware/gen/route_breakout.py build`
from the route files `routes/stage-02.json` to `stage-13.json` at 83a1a33. Rebuilt on
2026-12-13, it is byte-identical to the committed file. The gates (Task 12 report):

| | our board |
|---|---|
| judge, full (no partial mode), `--reference build/route/placed/breakout.kicad_pcb --allow-not-checked G-1,K-23` | **exit 0**: gates DRC-RULES, DRC, CONNECTIVITY, PLACEMENT PASS (NET-LISTS and REGION N/A); 35 checks PASS; G-1 and K-23 NOT CHECKED, waived (neither can be read from a board file) |
| KiCad DRC (`drc.rpt`) | 22 violations, all `silk_edge_clearance`, two per straddler (the accepted set, rulings 90 and 141) |
| unconnected | 0 (KiCad DRC; the driver's build: 0 over all 401 complete nets and the whole board) |
| schematic parity | 46 warnings, 0 errors, the parts ruling 137 names |
| vias; connections routed | 1483; 1515 of 1515 |
| signal track against an octilinear MST | 19690.8 mm against 17130.0 mm, ratio 1.149 |
| signal copper on the inner layers | In2.Cu 2224.2 mm, In3.Cu 1448.3 mm (the two signal layers); In1.Cu and In4.Cu 0 mm |

Rev B therefore has one candidate. The plan's rule picks it. Its fallback on a tie (ours,
because a route file rebuilds it) would pick it too.
