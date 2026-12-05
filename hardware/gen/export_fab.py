"""Fabrication and assembly outputs for the breakout board, for JLCPCB (plan Task 15 Step 3).

    python hardware/gen/export_fab.py [--board BOARD] [--schematic SCH] [--out DIR]

Writes, from the routed board and its schematic, into hardware/breakout/fab/ by default:

    gerber/breakout-*.g*         13 Gerbers: F.Cu, In1.Cu, In2.Cu, B.Cu, both pastes, both
                                 silkscreens, both masks, Edge.Cuts (outline and the two
                                 isolation slots), Protel extensions; and the job file
    gerber/breakout-PTH.drl      Excellon, plated holes; breakout-NPTH.drl, unplated holes
    gerber/breakout-*-drl_map.gbr  the drill maps (Gerber X2)
    breakout-gerber-jlc.zip      gerber/ zipped, for JLCPCB's upload
    breakout-pos.csv             KiCad's position file, every placed footprint (mm)
    breakout-bom-jlc.csv         JLCPCB's BOM: Comment, Designator, Footprint, LCSC Part #
    breakout-cpl-jlc.csv         JLCPCB's CPL: Designator, Mid X, Mid Y, Layer, Rotation,
                                 only the BOM's designators
    breakout-sourcing-jlc.csv    every part of the schematic: who places it and why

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
BOM with the cell empty, so JLCPCB's tool shows it unmatched.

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

LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu", "F.Paste", "B.Paste", "F.Silkscreen",
          "B.Silkscreen", "F.Mask", "B.Mask", "Edge.Cuts"]
# what kicad-cli names each layer's file, with Protel extensions
GERBERS = {"F.Cu": "F_Cu.gtl", "In1.Cu": "In1_Cu.g1", "In2.Cu": "In2_Cu.g2",
           "B.Cu": "B_Cu.gbl", "F.Paste": "F_Paste.gtp", "B.Paste": "B_Paste.gbp",
           "F.Silkscreen": "F_Silkscreen.gto", "B.Silkscreen": "B_Silkscreen.gbo",
           "F.Mask": "F_Mask.gts", "B.Mask": "B_Mask.gbs", "Edge.Cuts": "Edge_Cuts.gm1"}
DRILLS = ["PTH.drl", "NPTH.drl", "PTH-drl_map.gbr", "NPTH-drl_map.gbr"]
STAMP = "2000-01-01T00:00:00"    # what every write-time stamp is rewritten to

GERBER_FILES = [f"{NAME}-{g}" for g in GERBERS.values()] + [f"{NAME}-job.gbrjob"]
DRILL_FILES = [f"{NAME}-{d}" for d in DRILLS]
TOP_FILES = [f"{NAME}-gerber-jlc.zip", f"{NAME}-pos.csv", f"{NAME}-bom-jlc.csv",
             f"{NAME}-cpl-jlc.csv", f"{NAME}-sourcing-jlc.csv"]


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
    # to one part ("10.0k" and "10k", both C25804; U67 and U68's MCP23017s, told apart by
    # their I2C address, both C47023): their lines are merged, the values joined by " / ".
    lines = {}                       # LCSC part -> [values, refs, footprint, MPN]
    sourcing = []
    for k in order:
        how, i, value, fp = k
        refs = sorted(groups[k], key=_key)
        r = pmap[i]
        if how == "jlc":
            # an unmatched part (empty LCSC cell: C162, F4) keeps a line of its own
            line = lines.setdefault(r["LCSC Part #"] or k,
                                    [[], [], fp, "" if r["Value"] == "*" else r["MPN"]])
            if line[2] != fp:
                raise FabError(f"{r['LCSC Part #']}: one part on two footprints, "
                               f"{line[2]} and {fp}")
            line[0].append(value)
            line[1] += refs
        why = r["Note"] if how != "dnp" or r["Placement"] == "dnp" else \
            "DNP in the schematic: not fitted"
        sourcing.append([",".join(refs), len(refs), value[:80], fp, how,
                         r["LCSC Part #"] if how != "no-part" else "", r["Library"],
                         r["Manufacturer"], r["MPN"], r["Rotation check"], why])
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


def export(board: Path = BOARD, sch: Path = SCHEMATIC, out: Path = OUT,
           parts_map: Path = PARTS) -> dict:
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
    summary = bom_cpl(schematic_parts(sch), read_map(parts_map), pos, out)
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
          f"{s['placed']} parts placed by JLCPCB; by placement {s['by_placement']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
