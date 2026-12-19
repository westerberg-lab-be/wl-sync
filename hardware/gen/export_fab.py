"""Fabrication and assembly outputs for the breakout board, for PCBWay and JLCPCB (plan Task 15
Step 3; PCBWay's files added 2026-12-06, when the user asked for both quotes; rev B, task 13).
Rev B is ordered from PCBWay, 5 boards with 1 assembled (the lab standard): PCBWay's files
are the order, JLCPCB's a comparison set only.

    python hardware/gen/export_fab.py [--board BOARD] [--schematic SCH] [--out DIR]

Writes, from the routed board and its schematic, into hardware/breakout/fab/ by default:

    gerber/breakout-*.g*         13 Gerbers: the six copper layers (F.Cu, In1.Cu to In4.Cu,
                                 B.Cu), both pastes, both silkscreens, both masks, Edge.Cuts
                                 (outline and the isolation slots), Protel extensions; and
                                 the job file. A board whose copper layers are not those six
                                 stops the run (check_copper()).
    gerber/breakout-PTH.drl      Excellon, plated holes; breakout-NPTH.drl, unplated holes
    gerber/breakout-*-drl_map.gbr  the drill maps (Gerber X2)
    breakout-gerber-jlc.zip      gerber/ zipped, for JLCPCB's upload
    breakout-pos.csv             KiCad's position file, every placed footprint (mm)
    breakout-bom-jlc.csv         JLCPCB's BOM: Comment, Designator, Footprint, LCSC Part #
    breakout-cpl-jlc.csv         JLCPCB's CPL: Designator, Mid X, Mid Y, Layer, Rotation,
                                 only the BOM's designators
    breakout-sourcing-jlc.csv    every part of the schematic: who places it and why
    breakout-bom-pcbway.csv      PCBWay's turnkey BOM: Line#, Qty, Designator, MPN,
                                 Manufacturer, Description, Package, Type (SMD/THT),
                                 Substitutes (Yes/No); every fitted part, connectors and
                                 through-hole parts included, but the map's `PCBWay` "off"
                                 rows (J56)
    breakout-cpl-pcbway.csv      PCBWay's centroid: Designator, Mid X, Mid Y, Layer,
                                 Rotation (mm), the BOM's SMD parts and its underside
                                 through-hole parts (Layer Bottom), measured from the
                                 outline's lower-left corner, x right and y up (ruling 144)

The settings follow JLCPCB's KiCad guide ("How to generate Gerber and drill files in KiCad
8", jlcpcb.com/help, read 2026-12-05): copper, paste, silkscreen, mask and Edge.Cuts, the
inner layers too; Protel filename extensions; soldermask subtracted from silkscreen;
Excellon in mm, decimal zeros, absolute origin, alternate drill mode for oval holes, PTH and
NPTH in separate files, with a map. One departure, on purpose: the guide asks to "check zone
fills before plotting". The board's fills are the routing driver's (fab-look.md A4): a
refill rewrites them, so this never refills and plots the fills as committed.

The parts come from hardware/breakout/fab/jlc-parts.csv, the hand-kept map from each part
(Value and Footprint, each an fnmatch pattern, first row that matches) to its LCSC part and
who places it: `jlc` (in the BOM and CPL), `hand-fit` (through-hole and panel parts, bought
and fitted by hand), `dnp`, or `no-part` (a bare pad or a net tie). A part of the schematic
that no row matches stops the run, as does a part the schematic marks DNP that the map
would place: the map never decides population. A `jlc` row with no LCSC number stays in the
BOM with the cell empty, so JLCPCB's tool shows it unmatched. A row's `JLC MPN`, when set,
is the part JLCPCB places in place of `MPN` (rev B: the SN74AHCT541 row, whose PCBWay part,
the PWRG3 reel, LCSC does not list); its BOM comment and the sourcing CSV name it.

PCBWay buys every part itself by its MPN (turnkey), so its BOM is every part the map places
(`jlc` and `hand-fit`), DNP and `no-part` references left off, one line per MPN, from the
map's Manufacturer and MPN: the design's part, never the `JLC MPN`. That is the same source
the JLCPCB list is matched from: the schematic itself carries no MPN or manufacturer field
(its symbols hold Reference, Value, Footprint, Datasheet and, for a few, Description), and
the map's locked parts are breakout-bom-order.csv's order codes. A part with no MPN in the
map keeps its line with the MPN cell empty and its Description beginning "NO MPN", so
PCBWay's quote flags it rather than guessing; an MPN of "NO MPN" is read as none, and a
PENDING marker (in MPN, or a `Status` of pending) stops the run (fixes from wl-shook fe8cb53,
carried through wl-pcbr). Type is the footprint's own: SMD or through
hole (KiCad's footprint attribute; one with neither, J56's stud pad, by its pads). PCBWay's
centroid lists "only surface mounting parts" (its assembly file requirements page,
pcbway.com/assembly-file-requirements.html, read 2026-12-06), and one exception is made to
that on purpose: rev B mounts some through-hole connectors on the underside (the MDR68s or
J19's DB37, AMD1 §3.3), and AMD1 §4 asks the CPL's side column to say so. So each through-hole
part the position file puts on the bottom is listed too, with Layer Bottom; its BOM line's
Type stays THT, and a through-hole part on the top stays off, as PCBWay's page asks. The
centroid is measured from the board's lower-left corner: "The board's origin is defined as
the (0, 0) value" and "Even the reverse side of the board uses the lower left corner as the
origin's reference point" (help center, "How to create a Centroid File", as wl-shook's
exporter quotes it, read there 2026-12-07). The Gerbers, drill files and KiCad's position
file keep the board's own frame: the committed board sets no drill/place origin, and the
board does not change for its exports (ruling 144).

Three more map columns serve PCBWay alone (the user's decisions of 2026-12-06). PCBWay asks
for "a column of substitutes (Yes or No) in BOM", with "detailed specification of
components" (its help page "Will you recommend substitutes when you quote?", read
2026-12-06): `Substitutes` is that column, Yes or No on every row the BOM uses, and a Yes
row's `Spec` is the specification a substitute must meet, which becomes the line's
Description (a No row's Spec, when set, describes the part the same way: J19's). Two rows on
one MPN line must give the same Spec, or the run stops (a fix from wl-shook 22a401d: the
first row's was kept and the other's dropped silently). `PCBWay` "off" leaves a fitted part
off the turnkey order (J56, the chassis stud: hardware chosen with the panel); JLCPCB's
files do not read it. The rule that sets Substitutes is in fab/README.md §1b.

The KiCad tools stamp each file with the time it was written; this rewrites those stamps to
a fixed one (STAMP), so the same board gives the same bytes and a stale output shows in a
diff. Needs kicad-cli on PATH (KiCad 10.0.5). Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import io
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BREAKOUT = ROOT / "hardware" / "breakout"
BOARD = BREAKOUT / "breakout.kicad_pcb"
SCHEMATIC = BREAKOUT / "breakout.kicad_sch"
OUT = BREAKOUT / "fab"
PARTS = BREAKOUT / "fab" / "jlc-parts.csv"
NAME = "breakout"

# Rev B is six copper layers (the user's change of 2026-12-12; constraints.md S-3): every
# copper layer the board declares must have its Gerber, or the run stops (copper_layers()).
COPPER = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
LAYERS = COPPER + ["F.Paste", "B.Paste", "F.Silkscreen", "B.Silkscreen", "F.Mask", "B.Mask",
                   "Edge.Cuts"]
# what kicad-cli names each layer's file, with Protel extensions
GERBERS = {"F.Cu": "F_Cu.gtl", "In1.Cu": "In1_Cu.g1", "In2.Cu": "In2_Cu.g2",
           "In3.Cu": "In3_Cu.g3", "In4.Cu": "In4_Cu.g4", "B.Cu": "B_Cu.gbl",
           "F.Paste": "F_Paste.gtp", "B.Paste": "B_Paste.gbp",
           "F.Silkscreen": "F_Silkscreen.gto", "B.Silkscreen": "B_Silkscreen.gbo",
           "F.Mask": "F_Mask.gts", "B.Mask": "B_Mask.gbs", "Edge.Cuts": "Edge_Cuts.gm1"}
DRILLS = ["PTH.drl", "NPTH.drl", "PTH-drl_map.gbr", "NPTH-drl_map.gbr"]
STAMP = "2000-01-01T00:00:00"    # what every write-time stamp is rewritten to
NO_MPN = "NO MPN"                # the parts map's marker for a part no source could fill

GERBER_FILES = [f"{NAME}-{g}" for g in GERBERS.values()] + [f"{NAME}-job.gbrjob"]
DRILL_FILES = [f"{NAME}-{d}" for d in DRILLS]
TOP_FILES = [f"{NAME}-gerber-jlc.zip", f"{NAME}-pos.csv", f"{NAME}-bom-jlc.csv",
             f"{NAME}-cpl-jlc.csv", f"{NAME}-sourcing-jlc.csv", f"{NAME}-bom-pcbway.csv",
             f"{NAME}-cpl-pcbway.csv"]


def expected_files() -> list[str]:
    """Every file this writes, relative to the output directory."""
    return sorted([f"gerber/{f}" for f in GERBER_FILES + DRILL_FILES] + TOP_FILES)


class FabError(Exception):
    pass


def kicad_cli(*args: str) -> None:
    p = subprocess.run(["kicad-cli", *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise FabError(f"kicad-cli {' '.join(args[:3])} failed ({p.returncode}):\n"
                       f"{p.stdout[-2000:]}{p.stderr[-2000:]}")


# ---- fixed stamps ----------------------------------------------------------------------
_STAMPS = [
    # the Gerber comment and attribute, the drill-file header, the job file
    (re.compile(r"(G04 Created by KiCad \([^)]*\) date )[0-9-]+ [0-9:]+"),
     r"\g<1>" + STAMP.replace("T", " ")),
    (re.compile(r"(TF\.CreationDate,)[^*\n]*"), r"\g<1>" + STAMP),
    (re.compile(r"(; DRILL file .* date )\S+"), r"\g<1>" + STAMP),
    (re.compile(r'("CreationDate":\s*")[^"]*(")'), r"\g<1>" + STAMP + r"\g<2>"),
]


def fix_stamps(path: Path) -> None:
    text = path.read_text()
    for pat, rep in _STAMPS:
        text = pat.sub(rep, text)
    path.write_text(text)


# ---- the board ---------------------------------------------------------------------------
def copper_layers(board_text: str) -> list[str]:
    """The copper layers the board declares, in its layer table's order: every `(N "X.Cu"
    signal|power|mixed|jumper)` entry of its top-level (layers ...) list."""
    m = re.search(r"^\t\(layers\n(.*?)^\t\)", board_text, re.M | re.S)
    if not m:
        raise FabError("the board has no layer table")
    return re.findall(r'\(\d+ "([^"]+\.Cu)" (?:signal|power|mixed|jumper)', m.group(1))


def check_copper(board_text: str) -> None:
    """Refuse a board whose copper layers are not exactly the ones plotted (COPPER): a copper
    layer with no Gerber would be fabricated as bare laminate, or not at all (task 13: rev B's
    six layers once went out as four)."""
    have = copper_layers(board_text)
    if sorted(have) != sorted(COPPER):
        raise FabError(f"the board's copper layers are {have}; this plots {COPPER}")


def outline_lower_left(board_text: str) -> tuple[float, float]:
    """The board outline's lower-left corner in KiCad's frame (y down): its least x and
    greatest y over every Edge.Cuts graphic. PCBWay's centroid is measured from it."""
    xs, ys = [], []
    for m in re.finditer(r"\((gr_rect|gr_line|gr_poly|gr_arc|gr_circle)\b", board_text):
        depth, i = 0, m.start()
        while True:
            c = board_text[i]
            depth += (c == "(") - (c == ")")
            i += 1
            if depth == 0:
                break
        block = board_text[m.start():i]
        if '(layer "Edge.Cuts")' not in block:
            continue
        for a, b in re.findall(r"\((?:start|end|mid|xy|center) (-?[\d.]+) (-?[\d.]+)\)", block):
            xs.append(float(a))
            ys.append(float(b))
    if not xs:
        raise FabError("the board has no Edge.Cuts outline")
    return min(xs), max(ys)


# ---- the steps -------------------------------------------------------------------------
def gerbers(board: Path, out: Path) -> None:
    kicad_cli("pcb", "export", "gerbers", "--output", str(out) + "/", "--layers",
              ",".join(LAYERS), "--subtract-soldermask", "--no-x2", "--no-netlist", str(board))
    for f in GERBER_FILES:
        if not (out / f).exists():
            raise FabError(f"kicad-cli wrote no {f}")
        fix_stamps(out / f)


def drills(board: Path, out: Path) -> None:
    kicad_cli("pcb", "export", "drill", "--output", str(out) + "/", "--format", "excellon",
              "--drill-origin", "absolute", "--excellon-zeros-format", "decimal",
              "--excellon-oval-format", "alternate", "--excellon-units", "mm",
              "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
              str(board))
    for f in DRILL_FILES:
        if not (out / f).exists():
            raise FabError(f"kicad-cli wrote no {f}")
        fix_stamps(out / f)


def zip_gerbers(gdir: Path, dest: Path) -> None:
    """The Gerbers and drill files, in a zip with fixed member times and order."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(GERBER_FILES + DRILL_FILES):
            info = zipfile.ZipInfo(f, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, (gdir / f).read_bytes())


def positions(board: Path, dest: Path) -> list[dict]:
    kicad_cli("pcb", "export", "pos", "--output", str(dest), "--format", "csv", "--units",
              "mm", "--side", "both", str(board))
    return list(csv.DictReader(io.StringIO(dest.read_text())))


def schematic_parts(sch: Path) -> list[dict]:
    """One row per placed symbol: Reference, Value, Footprint (lib:name), DNP."""
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "bom.csv"
        kicad_cli("sch", "export", "bom", "--output", str(f), "--fields",
                  "Reference,Value,Footprint,${DNP}", "--labels",
                  "Reference,Value,Footprint,DNP", "--group-by", "", str(sch))
        return list(csv.DictReader(io.StringIO(f.read_text())))


def read_map(path: Path) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(path.read_text())))
    for r in rows:
        if r["Placement"] not in ("jlc", "hand-fit", "dnp", "no-part"):
            raise FabError(f"{path.name}: placement {r['Placement']!r} for {r['Value']!r}")
        if r.get("PCBWay", "") not in ("", "off"):
            raise FabError(f"{path.name}: PCBWay {r['PCBWay']!r} for {r['Value']!r}")
        if r.get("Substitutes", "") not in ("", "Yes", "No"):
            raise FabError(f"{path.name}: Substitutes {r['Substitutes']!r} for {r['Value']!r}")
        # a fix from wl-shook fe8cb53 (wl-pcbr 087101a): a part still being chosen is never
        # ordered by its marker
        if "PENDING" in r.get("MPN", "").upper() or r.get("Status", "").lower() == "pending":
            raise FabError(f"{path.name}: {r['Value']!r} is PENDING; write {NO_MPN!r} or a part")
    return rows


def _key(ref: str):
    m = re.match(r"([A-Za-z]+)(\d+)$", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def assign(parts: list[dict], pmap: list[dict]) -> dict[str, dict]:
    """Each reference's map row; refuses a part no row matches."""
    out, missing = {}, []
    for p in parts:
        fp = p["Footprint"].split(":", 1)[-1]
        row = next((r for r in pmap if fnmatch.fnmatchcase(p["Value"], r["Value"])
                    and fnmatch.fnmatchcase(fp, r["Footprint"])), None)
        if row is None:
            missing.append(f"{p['Reference']} ({p['Value']!r}, {fp})")
            continue
        if row["Placement"] == "dnp" and not p["DNP"]:
            raise FabError(f"{p['Reference']}: the map says DNP, the schematic fits it")
        out[p["Reference"]] = row
    if missing:
        raise FabError("no row of jlc-parts.csv matches: " + "; ".join(missing))
    return out


def placement(part: dict, row: dict) -> str:
    return "dnp" if part["DNP"] else row["Placement"]


def _mpn(row: dict) -> str:
    """The row's MPN for PCBWay's files, or "" for none: an empty cell or the map's NO MPN
    marker (a fix from wl-shook fe8cb53, wl-pcbr 087101a and ca60f10: the marker was
    otherwise ordered as if it were a part number). JLCPCB's files order by LCSC number."""
    mpn = row["MPN"]
    return "" if mpn in ("", NO_MPN) or (row["Value"] == "*" and not mpn) else mpn


def jlc_mpn(row: dict) -> str:
    """The part JLCPCB places for a map row: its `JLC MPN` if set, else its MPN."""
    return row.get("JLC MPN") or row["MPN"]


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    path.write_text(buf.getvalue())


def bom_cpl(parts: list[dict], pmap: list[dict], pos: list[dict], out: Path) -> dict:
    rows = assign(parts, pmap)
    by_ref = {p["Reference"]: p for p in parts}
    groups = defaultdict(list)       # (placement, map row index, value, footprint) -> refs
    for ref, row in rows.items():
        p = by_ref[ref]
        fp = p["Footprint"].split(":", 1)[-1]
        groups[(placement(p, row), pmap.index(row), p["Value"], fp)].append(ref)
    order = sorted(groups, key=lambda k: (_key(sorted(groups[k], key=_key)[0])))

    # JLCPCB's BOM: one line per LCSC part (fab fix round 1). Two schematic values can map
    # to one part (rev B: "10.0k" and "10k", both C25804; rev A also had U67 and U68's
    # MCP23017s, both C47023): their lines are merged, the values joined by " / ".
    lines = {}                       # LCSC part -> [values, refs, footprint, MPN]
    sourcing = []
    for k in order:
        how, i, value, fp = k
        refs = sorted(groups[k], key=_key)
        r = pmap[i]
        if how == "jlc":
            # an unmatched part (an empty LCSC cell; rev B: C54, C56, C57, C162, R47) keeps a
            # line of its own
            line = lines.setdefault(r["LCSC Part #"] or k,
                                    [[], [], fp, "" if r["Value"] == "*" else jlc_mpn(r)])
            if line[2] != fp:
                raise FabError(f"{r['LCSC Part #']}: one part on two footprints, "
                               f"{line[2]} and {fp}")
            line[0].append(value)
            line[1] += refs
        why = r["Note"] if how != "dnp" or r["Placement"] == "dnp" else \
            "DNP in the schematic: not fitted"
        sourcing.append([",".join(refs), len(refs), value[:80], fp, how,
                         r["LCSC Part #"] if how != "no-part" else "", r["Library"],
                         r["Manufacturer"], jlc_mpn(r) if how == "jlc" else r["MPN"],
                         r["Rotation check"], why])
    bom = []
    for key, (values, refs, fp, mpn) in lines.items():
        value = " / ".join(dict.fromkeys(values))
        comment = f"{value} {mpn}" if mpn else value
        bom.append([comment, ",".join(sorted(refs, key=_key)), fp,
                    key if isinstance(key, str) else ""])
    write_csv(out / f"{NAME}-bom-jlc.csv", ["Comment", "Designator", "Footprint",
                                            "LCSC Part #"], bom)
    write_csv(out / f"{NAME}-sourcing-jlc.csv",
              ["Designators", "Qty", "Value", "Footprint", "Placement", "LCSC Part #",
               "Library", "Manufacturer", "MPN", "Rotation check", "Note"], sourcing)

    placed = {ref for row in bom for ref in row[1].split(",")}
    at = {p["Ref"]: p for p in pos}
    lost = sorted(placed - set(at), key=_key)
    if lost:
        raise FabError(f"in the BOM but not in the position file: {lost}")
    cpl = [[ref, f"{float(at[ref]['PosX']):.4f}mm", f"{float(at[ref]['PosY']):.4f}mm",
            "Top" if at[ref]["Side"] == "top" else "Bottom", f"{float(at[ref]['Rot']):g}"]
           for ref in sorted(placed, key=_key)]
    write_csv(out / f"{NAME}-cpl-jlc.csv", ["Designator", "Mid X", "Mid Y", "Layer",
                                            "Rotation"], cpl)
    count = defaultdict(int)
    for s in sourcing:
        count[s[4]] += s[1]
    return {"bom_lines": len(bom), "placed": len(placed), "by_placement": dict(count)}


# ---- PCBWay ------------------------------------------------------------------------------
KINDS = {"C": "Capacitor", "R": "Resistor", "L": "Inductor", "FB": "Ferrite bead",
         "D": "Diode", "F": "PTC resettable fuse", "U": "IC", "J": "Connector",
         "SW": "Switch", "Q": "Transistor",
         "JP": "Jumper", "RV": "Trimmer"}    # a fix from wl-shook 0f58962 (wl-pcbr 2512e60)


def footprint_types(board_text: str) -> dict[str, str]:
    """Each footprint's mounting type, "SMD" or "THT", by reference: KiCad's footprint
    attribute (smd or through_hole), else by its pads (any plated or unplated hole: THT)."""
    out = {}
    starts = [m.start() for m in re.finditer(r"^\t\(footprint ", board_text, re.M)]
    for a, b in zip(starts, starts[1:] + [len(board_text)]):
        block = board_text[a:b]
        ref = re.search(r'\(property "Reference" "([^"]*)"', block).group(1)
        attr = re.search(r"\(attr ([^)]*)\)", block)
        words = attr.group(1).split() if attr else []
        if "smd" in words:
            out[ref] = "SMD"
        elif "through_hole" in words or re.search(r"\(pad \S+ (np_)?thru_hole", block):
            out[ref] = "THT"
        else:
            out[ref] = "SMD"
    return out


def pcbway(parts: list[dict], pmap: list[dict], pos: list[dict], types: dict[str, str],
           out: Path, origin: tuple[float, float] = (0.0, 0.0)) -> dict:
    """PCBWay's turnkey BOM and its centroid (see the module docstring). `origin` is the
    outline's lower-left corner in KiCad's frame (outline_lower_left()): the centroid is
    measured from it, x right and y up."""
    rows = assign(parts, pmap)
    by_ref = {p["Reference"]: p for p in parts}
    lines: dict = {}           # (MPN, Manufacturer) or (row, value, fp) -> [refs, values, fp, row]
    off = []                   # fitted, but left off the turnkey order (the map's `PCBWay`)
    for ref in sorted(rows, key=_key):
        p, r = by_ref[ref], rows[ref]
        if placement(p, r) not in ("jlc", "hand-fit"):
            continue
        if r.get("PCBWay") == "off":
            off.append(ref)
            continue
        fp = p["Footprint"].split(":", 1)[-1]
        mpn = _mpn(r)
        k = (mpn, r["Manufacturer"]) if mpn else (pmap.index(r), p["Value"], fp)
        line = lines.setdefault(k, [[], [], fp, r])
        if line[2] != fp:
            raise FabError(f"{mpn}: one part on two footprints, {line[2]} and {fp}")
        if line[3].get("Substitutes") != r.get("Substitutes"):
            raise FabError(f"{mpn}: one part, Substitutes both Yes and No")
        # a fix from wl-shook 22a401d (wl-pcbr e821ff0): the first row's Spec became the
        # line's Description and the other's was dropped silently
        if line[3].get("Spec", "") != r.get("Spec", ""):
            raise FabError(f"{mpn}: one part, two Specs: {line[3].get('Spec', '')!r} and "
                           f"{r.get('Spec', '')!r}")
        line[0].append(ref)
        if p["Value"] not in line[1]:
            line[1].append(p["Value"])
    bom, missing = [], []
    for refs, values, fp, r in sorted(lines.values(), key=lambda v: _key(v[0][0])):
        kinds = {types[x] for x in refs}
        if len(kinds) != 1:
            raise FabError(f"{refs}: SMD and THT on one line")
        prefix = re.match(r"[A-Za-z]+", refs[0]).group(0)
        sub, spec = r.get("Substitutes", ""), r.get("Spec", "")
        if sub not in ("Yes", "No"):
            raise FabError(f"{refs}: Substitutes must be Yes or No, not {sub!r}")
        if sub == "Yes" and not spec:
            raise FabError(f"{refs}: Substitutes Yes needs the Spec a substitute must meet")
        desc = f"{KINDS.get(prefix, 'Part')}, {spec or ' / '.join(values)}"
        mpn = _mpn(r)
        if not mpn:
            desc = f"NO MPN in the sources: {desc}. {r['Note']}"
            missing += refs
        bom.append([len(bom) + 1, len(refs), ",".join(refs), mpn, r["Manufacturer"], desc, fp,
                    kinds.pop(), sub])
    write_csv(out / f"{NAME}-bom-pcbway.csv", ["Line#", "Qty", "Designator", "MPN",
                                               "Manufacturer", "Description", "Package",
                                               "Type", "Substitutes"], bom)
    at = {p["Ref"]: p for p in pos}
    smd = sorted((x for row in bom if row[7] == "SMD" for x in row[2].split(",")), key=_key)
    lost = [x for x in smd if x not in at]
    if lost:
        raise FabError(f"in PCBWay's BOM but not in the position file: {lost}")
    # AMD1 §4: the underside's through-hole connectors are listed too, Layer Bottom, so the
    # side column says which parts go underneath (a THT part the position file leaves out
    # has no side to give, and stays off, as a top one does)
    under = sorted((x for row in bom if row[7] == "THT" for x in row[2].split(",")
                    if x in at and at[x]["Side"] == "bottom"), key=_key)
    # KiCad's position file is in its own frame with y turned up (PosY = -y); PCBWay's is
    # the outline's lower-left corner, x right and y up (ruling 144)
    ox, oy = origin
    cpl = [[x, f"{float(at[x]['PosX']) - ox:.4f}mm", f"{float(at[x]['PosY']) + oy:.4f}mm",
            "Top" if at[x]["Side"] == "top" else "Bottom", f"{float(at[x]['Rot']):g}"]
           for x in sorted(smd + under, key=_key)]
    for row in cpl:
        if float(row[1][:-2]) < 0 or float(row[2][:-2]) < 0:
            raise FabError(f"{row[0]}: centroid {row[1]}, {row[2]} is off the board's "
                           f"lower-left quadrant")
    write_csv(out / f"{NAME}-cpl-pcbway.csv", ["Designator", "Mid X", "Mid Y", "Layer",
                                               "Rotation"], cpl)
    return {"pcbway_lines": len(bom), "pcbway_parts": sum(r[1] for r in bom),
            "pcbway_smd": len(smd), "pcbway_underside_tht": under, "pcbway_no_mpn": missing,
            "pcbway_off": off}


def export(board: Path = BOARD, sch: Path = SCHEMATIC, out: Path = OUT,
           parts_map: Path = PARTS) -> dict:
    board_text = board.read_text()
    check_copper(board_text)
    out.mkdir(parents=True, exist_ok=True)
    gdir = out / "gerber"
    if gdir.exists():
        shutil.rmtree(gdir)
    gdir.mkdir()
    gerbers(board, gdir)
    drills(board, gdir)
    extra = sorted(set(f.name for f in gdir.iterdir()) - set(GERBER_FILES + DRILL_FILES))
    if extra:
        raise FabError(f"unexpected files from kicad-cli: {extra}")
    zip_gerbers(gdir, out / f"{NAME}-gerber-jlc.zip")
    pos = positions(board, out / f"{NAME}-pos.csv")
    parts, pmap = schematic_parts(sch), read_map(parts_map)
    summary = bom_cpl(parts, pmap, pos, out)
    summary.update(pcbway(parts, pmap, pos, footprint_types(board_text), out,
                          outline_lower_left(board_text)))
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--board", type=Path, default=BOARD)
    ap.add_argument("--schematic", type=Path, default=SCHEMATIC)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--parts", type=Path, default=PARTS)
    a = ap.parse_args(argv)
    try:
        s = export(a.board, a.schematic, a.out, a.parts)
    except FabError as e:
        print(f"FAILED: {e}")
        return 1
    print(f"wrote {len(expected_files())} files into {a.out}: {s['bom_lines']} BOM lines, "
          f"{s['placed']} parts placed by JLCPCB; by placement {s['by_placement']}; PCBWay: "
          f"{s['pcbway_lines']} lines, {s['pcbway_parts']} parts ({s['pcbway_smd']} SMD), "
          f"underside THT in the CPL: {','.join(s['pcbway_underside_tht']) or 'none'}; "
          f"no MPN: {','.join(s['pcbway_no_mpn']) or 'none'}; off the turnkey order: "
          f"{','.join(s['pcbway_off']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
