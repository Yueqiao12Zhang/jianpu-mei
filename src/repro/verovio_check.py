"""Load, render and re-export the jp-mei/0.3 encodings with Verovio (paper: "Verovio 6.4.1 loaded all 45 files
without a warning, and re-importing its MEI export ... recovered every recorded value").

    python src/repro/verovio_check.py [--out build/verovio]      # needs verovio==6.4.1 (pip)

Reads encodings/{dizi15,gt30,fixtures}/*.mei (45 + 7 fixtures); each file is loaded in its own subprocess so that
Verovio's log (written to stderr) is kept verbatim. Two conditions: default options, and
preserveAnalyticalMarkup. Release copy of the Verovio run used for the paper
(experiments/mei_fix_v03/src/run_verovio_v03.py in the working repository); changed: input and output paths, and
no PNG figures are written. Writes only under --out: load_render.csv, inventory.csv, reader.csv, summary.json,
log/, svg/.
"""

import csv
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "mei"))

ENC = ROOT / "encodings"
OUT = ROOT / "build" / "verovio"
SETS = {"dizi15": ENC / "dizi15", "gt30": ENC / "gt30", "fixtures": ENC / "fixtures"}
CONDITIONS = {"C1_default": {}, "C2_preserve": {"preserveAnalyticalMarkup": True}}
LOOK_AT = ["dizi15/madi_p0083", "dizi15/madi_p0135", "dizi15/kaoji_p0013", "gt30/dev10-01"]

MEI = "http://www.music-encoding.org/ns/mei"
XID = "{http://www.w3.org/XML/1998/namespace}id"
SVG_CLASSES = ["note", "rest", "barLine", "slur", "tie", "trill", "mordent", "breath", "artic", "annot", "keySig",
               "meterSig", "graceGrp"]
MEI_FOR_SVG = {"note": "note", "rest": "rest", "barLine": "measure", "slur": "slur", "tie": "tie",
               "trill": "trill", "mordent": "mordent", "breath": "breath", "artic": "artic", "annot": "annot",
               "keySig": "keySig", "meterSig": "meterSig", "graceGrp": "graceGrp"}
CONTROL = ("slur", "tie", "trill", "mordent", "breath", "fermata", "artic", "annot")
DERIVED = ("pname", "oct", "accid.ges", "dur", "dots")


def q(tag):
    return f"{{{MEI}}}{tag}"


def local(tag):
    return tag.split("}")[1] if "}" in tag else tag


# --------------------------------------------------------------------------------------------- worker

def worker(path, cond, out_dir):
    """Runs in a subprocess: load, render every page, export. Prints one JSON line on stdout."""
    import verovio
    verovio.enableLog(verovio.LOG_WARNING)
    tk = verovio.toolkit()
    tk.setOptions(CONDITIONS[cond])
    text = Path(path).read_text(encoding="utf-8")
    ok = tk.loadData(text)
    res = {"version": tk.getVersion(), "loaded": bool(ok), "pages": 0}
    if ok:
        pages = tk.getPageCount()
        res["pages"] = pages
        svgs = [tk.renderToSVG(p) for p in range(1, pages + 1)]
        Path(out_dir, "page.svg").write_text(svgs[0] if svgs else "", encoding="utf-8")
        Path(out_dir, "all.svg.json").write_text(json.dumps(svgs), encoding="utf-8")
        Path(out_dir, "export.mei").write_text(tk.getMEI(), encoding="utf-8")
    sys.stdout.write(json.dumps(res) + "\n")


def run_one(path, cond, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([sys.executable, __file__, "--worker", str(path), cond, str(out_dir)],
                       capture_output=True, text=True, timeout=300)
    res = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {"loaded": False, "pages": 0}
    res["returncode"] = p.returncode
    res["log"] = [line for line in p.stderr.splitlines() if line.strip()]
    return res


# ---------------------------------------------------------------------------------------------- render

def svg_counts(svgs, orig_ids):
    """Drawn elements by class; for notes, which original ids are drawn with a glyph (a <use> inside)."""
    counts, drawn_notes = Counter(), set()
    for svg in svgs:
        root = ET.fromstring(svg)
        for g in root.iter("{http://www.w3.org/2000/svg}g"):
            classes = (g.get("class") or "").split()
            for c in SVG_CLASSES:
                if c in classes:
                    counts[c] += 1
            if "note" in classes and g.get("id") in orig_ids:
                if any(local(e.tag) == "use" for e in g.iter()):
                    drawn_notes.add(g.get("id"))
    return counts, drawn_notes


def mei_counts(root):
    music = root.find(q("music"))
    c = Counter(local(e.tag) for e in music.iter())
    c["annot"] = sum(1 for e in music.iter(q("annot")))
    return c


# ----------------------------------------------------------------------------------------- inventory

def by_id(root):
    return {e.get(XID): e for e in root.iter() if e.get(XID)}


def inventory(orig, exp):
    """[(feature, item, original, export)] for every profile feature listed in PROTOCOL.md §2 Q3(b)."""
    rows = []
    o_ids, e_ids = by_id(orig), by_id(exp)

    def get(eid):
        return e_ids.get(eid)

    # notes and rests
    for eid, e in o_ids.items():
        tag = local(e.tag)
        if tag not in ("note", "rest"):
            continue
        x = get(eid)
        if tag == "note" and e.get("deg") is not None:
            rows.append(("note/@deg", eid, e.get("deg"), x.get("deg") if x is not None else "<missing>"))
        if e.get("type") is not None:
            rows.append((f"{tag}/@type (printed tokens)", eid, e.get("type"),
                         x.get("type") if x is not None else "<missing>"))
        for a in DERIVED:
            if e.get(a) is not None:
                rows.append((f"{tag}/@{a} (derived)", eid, e.get(a), x.get(a) if x is not None else "<missing>"))
        if e.get("facs") is not None:
            rows.append((f"{tag}/@facs", eid, e.get("facs"), x.get("facs") if x is not None else "<missing>"))
    # facsimile zones
    for eid, e in o_ids.items():
        if local(e.tag) == "zone":
            x = get(eid)
            o = [e.get(k) for k in ("ulx", "uly", "lrx", "lry")]
            rows.append(("facsimile/zone", eid, o, [x.get(k) for k in ("ulx", "uly", "lrx", "lry")]
                         if x is not None else "<missing>"))
    # measures, in order
    om, em = list(orig.iter(q("measure"))), list(exp.iter(q("measure")))
    rows.append(("measure count", "", len(om), len(em)))
    for k, m in enumerate(om):
        x = em[k] if k < len(em) else None
        for a in ("left", "right"):
            if m.get(a) is not None:
                rows.append((f"measure/@{a}", str(k + 1), m.get(a), x.get(a) if x is not None else "<missing>"))
    # scoreDef: staffDef, keySig, meterSig (first of each)
    for tag, attrs in (("staffDef", ("lines", "lines.visible")), ("keySig", ("pname", "accid", "sig")),
                       ("meterSig", ("count", "unit"))):
        o, x = orig.find(f".//{q('scoreDef')}//{q(tag)}"), exp.find(f".//{q('scoreDef')}//{q(tag)}")
        if o is None:
            continue
        for a in attrs:
            if o.get(a) is not None or (x is not None and x.get(a) is not None):
                rows.append((f"{tag}/@{a}", "", o.get(a), x.get(a) if x is not None else "<missing>"))
    # control events, artic, annot in the music
    music_o = orig.find(q("music"))
    for e in music_o.iter():
        tag = local(e.tag)
        if tag not in CONTROL or not e.get(XID):
            continue
        x = get(e.get(XID))
        rows.append((f"{tag} present", e.get(XID), tag, local(x.tag) if x is not None else "<missing>"))
        for a in ("startid", "endid", "plist", "type", "artic", "form"):
            if e.get(a) is not None:
                rows.append((f"{tag}/@{a}", e.get(XID), e.get(a), x.get(a) if x is not None else "<missing>"))
    # grace groups
    for e in music_o.iter(q("graceGrp")):
        x = get(e.get(XID))
        for a in ("attach", "grace", "type"):
            rows.append((f"graceGrp/@{a}", e.get(XID), e.get(a), x.get(a) if x is not None else "<missing>"))
        rows.append(("graceGrp notes", e.get(XID), [n.get(XID) for n in e.iter(q("note"))],
                     [n.get(XID) for n in x.iter(q("note"))] if x is not None else "<missing>"))
    # editorial wrappers
    for tag in ("unclear", "choice"):
        o, x = list(music_o.iter(q(tag))), list(exp.find(q("music")).iter(q(tag)))
        if o:
            rows.append((f"{tag} count", "", len(o), len(x)))
            rows.append((f"{tag}/@cert", "", [u.get("cert") for u in o], [u.get("cert") for u in x]))
    # header annotations and metadata
    def ns_annots(root):
        st = root.find(f".//{q('fileDesc')}/{q('notesStmt')}")
        return [] if st is None else [(a.get("type"), a.get("plist"), a.text) for a in st.iter(q("annot"))]
    o_ann, e_ann = ns_annots(orig), ns_annots(exp)
    if o_ann:
        rows.append(("notesStmt/annot (texts, unknown targets)", "", o_ann, e_ann))
    for path, name in ((f"{q('meiHead')}/{q('extMeta')}", "extMeta"),
                       (f".//{q('projectDesc')}/{q('p')}", "projectDesc")):
        o, x = orig.find(path), exp.find(path)
        rows.append((name, "", o.text if o is not None else None, x.text if x is not None else "<missing>"))
    return rows


def same(a, b):
    return a == b


# -------------------------------------------------------------------------------------------- reader

def reader_rows(orig_text, exp_text):
    from jianpu_eval.jner.mei import from_mei
    from roundtrip import compare, same_value
    w0, c0, _ = from_mei(orig_text)
    try:
        w1, c1, warn = from_mei(exp_text)
    except Exception as ex:                                       # noqa: BLE001 - recorded, not hidden
        return None, f"{type(ex).__name__}: {ex}"
    rows = compare(w0, w1, c0, c1)
    return [(f, i, a, b, same_value(a, b)) for f, i, a, b in rows], None


# ---------------------------------------------------------------------------------------------- main

def main():
    import verovio
    OUT.mkdir(parents=True, exist_ok=True)
    lr_rows, inv_rows, rd_rows, summary = [], [], [], {"verovio": None, "conditions": CONDITIONS, "sets": {}}
    for cond in CONDITIONS:
        for set_name, folder in SETS.items():
            for path in sorted(folder.glob("*.mei")):
                name = path.stem
                odir = OUT / "svg" / cond / set_name / name
                res = run_one(path, cond, odir)
                summary["verovio"] = summary["verovio"] or res.get("version")
                logf = OUT / "log" / cond / set_name / f"{name}.txt"
                logf.parent.mkdir(parents=True, exist_ok=True)
                logf.write_text("\n".join(res["log"]) + ("\n" if res["log"] else ""), encoding="utf-8")
                orig_text = path.read_text(encoding="utf-8")
                orig = ET.fromstring(orig_text.encode("utf-8"))
                mc = mei_counts(orig)
                note_ids = {n.get(XID) for n in orig.iter(q("note"))}
                no_pitch = {n.get(XID) for n in orig.iter(q("note")) if n.get("pname") is None}
                row = {"condition": cond, "set": set_name, "file": name, "loaded": res["loaded"],
                       "pages": res["pages"], "log_lines": len(res["log"]),
                       "log_warnings": sum("[Warning]" in l for l in res["log"]),
                       "log_errors": sum("[Error]" in l for l in res["log"]),
                       "notes_in_file": len(note_ids), "notes_without_pname": len(no_pitch)}
                if res["loaded"]:
                    svgs = json.loads((odir / "all.svg.json").read_text(encoding="utf-8"))
                    sc, drawn = svg_counts(svgs, note_ids)
                    row["notes_drawn_with_glyph"] = len(drawn)
                    row["notes_without_pname_drawn"] = len(drawn & no_pitch)
                    for c in SVG_CLASSES:
                        row[f"svg_{c}"] = sc.get(c, 0)
                        row[f"mei_{c}"] = mc.get(MEI_FOR_SVG[c], 0)
                    exp_text = (odir / "export.mei").read_text(encoding="utf-8")
                    exp = ET.fromstring(exp_text.encode("utf-8"))
                    row["export_meiversion"] = exp.get("meiversion")
                    for feat, item, a, b in inventory(orig, exp):
                        inv_rows.append({"condition": cond, "set": set_name, "file": name, "feature": feat,
                                         "item": item, "original": json.dumps(a, ensure_ascii=False),
                                         "export": json.dumps(b, ensure_ascii=False), "same": same(a, b)})
                    rrows, err = reader_rows(orig_text, exp_text)
                    row["reader"] = "ok" if err is None else err
                    for f, i, a, b, s in rrows or []:
                        rd_rows.append({"condition": cond, "set": set_name, "file": name, "field": f, "item": i,
                                        "original": json.dumps(a, ensure_ascii=False, default=str),
                                        "export": json.dumps(b, ensure_ascii=False, default=str), "same": s})
                    (odir / "all.svg.json").unlink()
                lr_rows.append(row)

    def write(rows, path):
        keys = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 999)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)

    write(lr_rows, OUT / "load_render.csv")
    write(inv_rows, OUT / "inventory.csv")
    if rd_rows:
        write(rd_rows, OUT / "reader.csv")

    # summary by condition and set
    for cond in CONDITIONS:
        for set_name in SETS:
            rows = [r for r in lr_rows if r["condition"] == cond and r["set"] == set_name]
            s = {"files": len(rows), "loaded": sum(r["loaded"] for r in rows),
                 "files_with_log": sum(r["log_lines"] > 0 for r in rows),
                 "reader_ok": sum(r.get("reader") == "ok" for r in rows),
                 "reader_errors": sorted({r.get("reader") for r in rows if r.get("reader") not in (None, "ok")}),
                 "export_meiversion": sorted({r.get("export_meiversion") for r in rows if r.get("export_meiversion")})}
            for c in SVG_CLASSES:
                s[f"drawn/in_file {c}"] = [sum(r.get(f"svg_{c}", 0) for r in rows),
                                           sum(r.get(f"mei_{c}", 0) for r in rows)]
            s["notes drawn with glyph / notes"] = [sum(r.get("notes_drawn_with_glyph", 0) for r in rows),
                                                  sum(r["notes_in_file"] for r in rows)]
            s["notes without pname: drawn / total"] = [sum(r.get("notes_without_pname_drawn", 0) for r in rows),
                                                       sum(r["notes_without_pname"] for r in rows)]
            feats = defaultdict(lambda: [0, 0])
            for r in inv_rows:
                if r["condition"] == cond and r["set"] == set_name:
                    feats[r["feature"]][0] += r["same"]
                    feats[r["feature"]][1] += 1
            s["inventory same/compared"] = {k: v for k, v in sorted(feats.items())}
            rfeats = defaultdict(lambda: [0, 0])
            for r in rd_rows:
                if r["condition"] == cond and r["set"] == set_name:
                    rfeats[r["field"]][0] += r["same"]
                    rfeats[r["field"]][1] += 1
            s["reader same/compared"] = {k: v for k, v in sorted(rfeats.items())}
            logs = Counter()
            for r in lr_rows:
                if r["condition"] == cond and r["set"] == set_name:
                    for line in (OUT / "log" / cond / set_name / f"{r['file']}.txt").read_text().splitlines():
                        logs[re.sub(r"'[^']*'|\"[^\"]*\"|#\S+|\b\w*\d\w*\b", "…", line)] += 1
            s["log messages (normalized)"] = dict(logs.most_common())
            summary["sets"][f"{cond}/{set_name}"] = s
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("files", "loaded", "reader_ok", "reader_errors",
                                                                     "files_with_log")}
                      for k, v in summary["sets"].items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        if len(sys.argv) == 3 and sys.argv[1] == "--out":
            OUT = Path(sys.argv[2]).resolve()
        elif len(sys.argv) != 1:
            sys.exit("usage: python src/repro/verovio_check.py [--out DIR]")
        main()
