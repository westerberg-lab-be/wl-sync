# Rev B breakout enclosure

The box for the rev B breakout board, drawn from the committed, routed board
(rev B plan, task 15; ruling 155). Nothing here is drawn by hand.

    python3 hardware/enclosure/gen_enclosure.py      # rewrites out/
    python3 -m pytest tests/hardware/test_enclosure.py -q

The generator reads `hardware/breakout/breakout.kicad_pcb` with
`check_breakout_placement.read_board` and `hardware/datasheet-params.toml` with
`tomllib`, and writes with the standard library only. It needs neither KiCad nor
pcbnew. `test_outputs_current` fails when `out/` is not what the generator writes
from the committed board, so a board change shows up as a stale drawing.

## 1. Where every number comes from

- **Read from the board:** the outline (425 x 180) and thickness (1.61848), every
  panel connector's position (by check 3's rule: pad 1 of a BNC, the mean of
  contacts 1 and 34 of an MDR68, the mean of the D-sub's shell holes), the status
  LEDs, the standoff holes `H3` to `H10` and `J56`, and `H1`/`H2`, which locate
  the CM5 IO Board.
- **Read from the TOML:** BNC D-holes (`[bnc_dual_isolated]`: 12.83 with the ruled
  5.56 flat, ports at 7.0 and 23.0), sub-plate windows (`[bnc_sub_plate]`: 10.7
  beyond the end axes), MDR68 openings (`[mdr68]`, `[ni_shc68_68_epm]`: 53.3 x
  14.0, jacksockets 57.93 apart), J19 (`[wurth_618037231421]`, added by this task
  from Würth's sheet, page 1), the M12 inlet (`[m12_inlet]`), the ground post
  (`[binding_post_ground]`), the buttons (`[pi_power_button]`), the IO Board's
  port centres (`[cm5_io_board].port_centre_from_hdmi_corner_mm`) and case
  ceiling (`[cm5_io_case]`).
- **Ruled:** the M12 at 15.0 above the board (ruling 75), the ground post at
  x 170.0, 45.0 up (ruling 75), the buttons at x 80.0 and 108.0, 50.0 up
  (ruling 79), the front LED windows 0 to 8.0 up (ruling 80), the 5.0 mm
  standoff (floorplan 6.5), the 3.0 panel (D3, M-10), ruling 87's 3.0 web and
  0.8 fit.
- **UNSOURCED:** everything else; section 6.

## 2. Construction (ruling 155, engineering judgment)

A folded aluminium tray (floor and both side walls in one sheet, with inward end
flanges that take the panels' corner screws and top returns that take the lid's),
two flat machined panels the full width and height of the box, and a flat lid.
The panels' inner faces sit on the board's edges (M-9).

- Outside: **441.0 wide x 186.0 deep x 85.3 tall** (221.4 deep over the BNC jacks).
- Rack fit: 4.0 mm inside 445 (8.0 a side; break-even 10.0 a side, carry L80's
  "0 mm" figure). 3.6 mm inside 88.9 (2U).
- The tallest thing inside is the CM5 IO Board in its 28 mm case ceiling, on its
  port-edge bracket 42.7 above the board's top. **A CM5 cooler is not counted:
  its height is not in the sources.** 3.6 mm is all the room there is for one.
- The board stands on metal M3 standoffs at `H3` to `H10` (ruling 81) and at
  `J56`, the chassis bond (G-5). The IO Board stands on nylon at `H1` and `H2`
  (ruling 154) and, at its port edge, on the folded bracket's tabs through nylon
  spacers.
- The box mounts on a flat bracket through four insulated points (nylon shoulder
  washers and spacers on flush M4 nuts in the floor), so the box reaches ground
  only through `J56` and `NT3` (design section 4 item 3). On a rack shelf, no
  bracket.
- Air in through the right wall (analog end), out through the left wall and the
  lid over the CM5 (design section 4 item 4): 4,264 mm² open in each wall
  (ruling 87 asks 1,640), 4,760 mm² in the lid. Nothing but vents is on the side
  walls. No fan is drawn (open item).

## 3. Outputs (`out/`)

| File | What |
|---|---|
| `front.dxf`, `back.dxf` | panels, seen from outside (the back is mirrored: `J20` at the left) |
| `lid.dxf`, `floor.dxf` | seen from above / from inside, back edge at the top |
| `left.dxf`, `right.dxf` | side walls, vents only |
| `cm5_bracket.dxf`, `mount_bracket.dxf` | flat patterns, nominal (the shop applies its bend deduction) |
| `enclosure.pdf` | every face, the summary, the cutout, insulation and hardware lists |
| `cutouts.csv`, `hardware.csv` | the same lists as data |

DXF layers: `CUT` through the aluminium; `SUBPLATE` and `SUBPLATE_CUT` the G-10
plates and their D-holes and screws; `POCKET_INNER` milled in the back panel's
inner face; `BEND_PART` the bracket's web and tabs; `OUTLINE`; `NOTES`. Units mm.
The PDF is not to scale; cut from the DXFs.

## 4. Cutouts

The cutout lists, with every hole's position, are on the PDF's last pages and in
`cutouts.csv`. In outside-view order:

- **Front:** `J45` (MDR68), LED window L, `J5` (BNC pair), `J46` `J50` `J43`
  (one window), LED window R, `J36` (MDR68); above the row, the reward button
  `J4` and the Pi power button.
- **Back:** `J20` to `J29` (one window), `J19` (DB37), `J2` (MDR68), `J57`, the
  M12 inlet, `J3` (MDR68), `J6` to `J13` (one window); above the row, the ground
  post, the bracket's four screws and the IO Board's six ports (HDMI0, HDMI1,
  Ethernet, USB3, USB-C, microSD).

BNCs go through five stepped G-10 sub-plates in windows of the aluminium (R7,
R8); `[bnc_sub_plate].plates_per_box` says 4, which was rev A's count.

## 5. Insulation and hardware

No connector shell touches the box except the M12 inlet, which is bonded on
purpose (R1). BNCs: G-10 sub-plates. MDR68s: clearance, with their eight TE
786585-2 jacksockets through 5.5 mm holes (ruling 152 makes them panel
hardware). `J19`: a G-10 gasket in a pocket and clearance (ruling 155). IO Board
ports: clearance, the board held only by nylon. The ground post: its nylon body,
its stud wired to `J56`. `H1` and `H2` take nylon standoffs, nylon screws and
nylon washers on both faces of the breakout (ruling 154: copper under `H2`'s
seat, behind mask only). The full list, with quantities, is `hardware.csv`.

## 6. Open items

### UNSOURCED constants

Each is registered in the generator with `unsourced()`, and the PDF's summary
page prints the table with each one's reason; `test_unsourced_listed_in_readme`
holds this list to it.

| Constant | Value | What it is |
|---|---|---|
| `SHEET_T` | 3.0 | tray and lid sheet; 2.0 would give 2 mm more rack margin |
| `BEND_R_INNER` | 3.0 | the tray's inside bend radius |
| `SIDE_WEB` | 3.0 | web beyond a BNC window's end (ruling 87, judgment) |
| `FIT` | 0.8 | board edge to box side (ruling 87, judgment) |
| `END_FLANGE_W` | 10.0 | side walls' end flanges |
| `RETURN_W` | 10.0 | side walls' top returns |
| `LID_CLEARANCE` | 2.0 | air under the lid |
| `FIXING_HOLE` | 3.4 | M3 clearance |
| `MIN_WEB` | 1.0 | least web round a placed fixing |
| `SUBPLATE_LIP_W` | 6.0 | sub-plate lip, where room allows (carry L80) |
| `SUBPLATE_LIP_GAP` | 1.0 | lip to a neighbouring feature |
| `SUBPLATE_LIP_SCREW_MIN` | 5.0 | least lip that takes a screw |
| `SUBPLATE_SCREW_PITCH` | 40.0 | lip screw pitch |
| `SUBPLATE_SCREW_INSET` | 8.0 | end screws from the window's ends |
| `SUBPLATE_SCREW_HOLE` | 2.7 | M2.5 clearance in the lip |
| `JACKSOCKET_HOLE` | 5.5 | MDR68 jacksocket hole (PE 8: "about 5.3 to 5.5") |
| `MDR68_AXIS_Z` | 4.55 | MDR68 axis above the board: the body's mid-height |
| `J19_CLEARANCE` | 0.5 | air round J19's shroud and posts |
| `J19_HEX_ACROSS_CORNERS` | 5.5 | J19's hex posts (drawn, not dimensioned) |
| `J19_HEX_Z` | 6.275 | J19's post axis: the flange's mid-height |
| `J19_POCKET_DEPTH` | 0.5 | gasket pocket depth |
| `J19_POCKET_MARGIN` | 0.5 | pocket beyond the flange |
| `J19_GASKET_T` | 0.4 | G-10 gasket |
| `M12_PIN_RADIUS` | 7.5 | M12 anti-rotation pin radius: **confirm before cutting** |
| `M12_BODY_DEPTH` | unknown | M12 body behind the panel (M-13); not used |
| `IO_PCB_T` | 1.6 | CM5 IO Board thickness |
| `CM5_PORT_CLEARANCE` | 1.0 | air round each IO Board port |
| `CM5_PORT_GEOMETRY` | per port | each port's width, height and centre above the IO Board: **typical, not the CM5IO's** |
| `CM5_BRACKET_T` | 2.0 | port-edge bracket sheet |
| `CM5_BRACKET_WEB_H` | 7.0 | its web on the back panel |
| `CM5_BRACKET_TAB_DEPTH` | 14.0 | its tabs under the IO Board |
| `CM5_BRACKET_TAB_W` | 12.0 | each tab's width |
| `CM5_BRACKET_SCREWS` | 4 | screws through the back panel |
| `CM5_NYLON_SPACER_L` | 2.0 | spacer, tab to IO Board |
| `VENT_W` | 4.0 | vent slot width |
| `VENT_PITCH` | 8.0 | vent slot pitch |
| `VENT_SPAN` | 20 to 160 | side vents along the depth |
| `VENT_ABOVE_BOARD` | 3.0 | vents' lower ends above the board |
| `VENT_BELOW_TOP` | 4.0 | vents' upper ends below the return |
| `LID_VENT_INSET` | 10.0 | lid vents inside the IO Board's outline |
| `LID_LED_MARGIN` | 3.0 | lid LED window beyond the outer LEDs |
| `LID_LED_BACK` | 5.0 | lid LED window behind the LEDs |
| `LID_EDGE_WEB` | 2.0 | lid metal in front of an LED window |
| `MOUNT_POINTS` | four | the insulated mounting points |
| `MOUNT_NUT_HOLE` | 5.4 | flush M4 nut hole (the nut's figure governs) |
| `MOUNT_SHOULDER_HOLE` | 6.4 | shoulder washer hole (the washer's figure governs) |
| `MOUNT_SPACER_L` | 5.0 | nylon spacer, floor to bracket |
| `MOUNT_TAB_W` | 25.0 | the bracket's tabs |
| `MOUNT_SLOT` | 5.5 x 12.0 | the tabs' slots |
| `MOUNT_BRACKET_T` | 3.0 | the bracket's plate |

### Drawings this needs and does not have

- Raspberry Pi's CM5IO KiCad files, or a board in hand: the port-edge
  receptacles' widths, heights and the IO Board's thickness. **The back panel's
  six port cutouts are not to be cut until these replace `CM5_PORT_GEOMETRY`.**
  With the typical figures, USB-C to microSD leaves 0.75 mm of web.
- Phoenix 1551833's panel drilling diagram: the anti-rotation pin's radius.
- MH Connectors' drawing of the MDR68's jackscrew axis height.
- The CM5 cooler's height, if one is fitted.
- Würth's 618037231421 hex posts' size and axis height (or a part in hand).

### Other open items

- `J57`'s sub-plate has no lip to speak of (top 1.7, ends 0.3 and 0.75; PE R.2
  foresaw 2.7 under the post and none at the M12 end), so no screw and no strap
  point: it is held by its two BNC nuts alone.
- Narrow webs: `J19`'s opening to `J2`'s jacksocket hole 0.98 mm; `J3`'s
  jacksocket hole to the camera window 1.09 mm (PE 8's 1.05 mm); front `J5`'s
  window 3.3 mm from LED window L and 3.6 mm from the Intan window (carry L84),
  so their plates' end lips are 1 to 2 mm.
- `J19`'s flange position is read from its near pin row on the board. Since
  ruling 156 (the user's R38, 2026-12-13), the row is at Würth's 10.22 mm, so the
  flange is flush with the board edge (0.00 mm proud) and the 0.5 mm pocket leaves
  0.10 mm of air over the 0.4 mm gasket (the PDF's summary prints both figures).
  Before the move it stood 0.32 mm proud, and the panel bore on the gasket.
- No fan is drawn. The board carries two fan headers, `J52` and `J53`, by the
  left wall (placement.md; design section 4 item 8), and the left wall is where
  rev A's exhaust fans went. A fan there must clear the IO Board, whose left edge
  is over the board's left edge from 42.7 mm above the board's top: a 60 mm fan's
  65 mm cutout (PE section 2) does not fit under it. Fans wait on the box's first
  thermal run.
- The status LEDs' lid windows are the builder's call (ruling 80); delete them
  from `lid.dxf` if the front's windows are enough.
