"""What Verovio draws for the technique annots (paper: "Verovio renders only the derived layer, without the printed
signs; the 54 annotated techniques appear at most as generic range markers").

    python src/repro/verovio_annot_score.py [--out build/verovio_annot_score]     # needs verovio==6.4.1 (pip)

Renders the 15 dizi excerpts (encodings/dizi15/*.mei) with Verovio's default options (no option is set), every
page, in two variants:
  orig   the file as released;
  score  the token `score` added at the front of the @type of every annot whose @type has a jp.mark.* or
         jp.scope.* token (Verovio draws an annot whose @type includes `score`); nothing else is changed.
For each of these annots (54 in the release) it records the id, the @type, how the annot points at notes (@plist:
one note; @startid + @endid: a span) and the SVG elements Verovio draws for it: the children of the SVG group whose
id is the annot's, <desc> excluded, over all pages. A glyph (<use>) or <text> in that group would be a drawn sign;
a <polygon> or <rect> is a box. Each file is rendered in its own subprocess so that Verovio's log is kept, as in
verovio_check.py.

Release version (2026-12-14) of a check first run on three excerpts (madi_p0134, madi_p0178, kaoji_p0013, with
the option adjustPageHeight, first page only); here all 15 excerpts, default options, every page.
Writes only under --out: verovio_annot_score.json (summary, one row per annot and variant, logs) and
verovio_annot_score.md (the same as a report); svg/ holds the rendered pages.
"""

import argparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENC = ROOT / "encodings" / "dizi15"
OUT = ROOT / "build" / "verovio_annot_score"
MEI = "{http://www.music-encoding.org/ns/mei}"
SVG = "{http://www.w3.org/2000/svg}"
XID = "{http://www.w3.org/XML/1998/namespace}id"
VARIANTS = ("orig", "score")
ANNOT_TAG = re.compile(r"<annot\b[^>]*>")
TYPE_ATTR = re.compile(r'\btype="([^"]*)"')


def technique(types):
    return any(t.startswith(("jp.mark.", "jp.scope.")) for t in types)


def add_score(text):
    """The `score` variant: `score` put first in the @type of every jp.mark.* / jp.scope.* annot. Returns (text, n)."""
    n = 0

    def tag(m):
        nonlocal n
        t = TYPE_ATTR.search(m.group(0))
        if not t or not technique(t.group(1).split()):
            return m.group(0)
        n += 1
        return m.group(0)[: t.start(1)] + "score " + m.group(0)[t.start(1):]
    return ANNOT_TAG.sub(tag, text), n


def annots(text):
    """[(id, @type, kind, targets)] of the technique annots, from the MEI as parsed (not from the regex)."""
    out = []
    for e in ET.fromstring(text.encode("utf-8")).iter(MEI + "annot"):
        types = (e.get("type") or "").split()
        if not technique(types):
            continue
        if e.get("plist") and not (e.get("startid") or e.get("endid")):
            kind, targets = "plist", e.get("plist").split()
        elif e.get("startid") and e.get("endid") and not e.get("plist"):
            kind, targets = "startid+endid", [e.get("startid"), e.get("endid")]
        else:
            kind, targets = "other", [e.get(a) for a in ("plist", "startid", "endid") if e.get(a)]
        out.append((e.get(XID), " ".join(types), kind, targets))
    return out


def worker(mei_path, variant, svg_dir):
    """Runs in a subprocess: load with default options, render every page. Prints one JSON line on stdout."""
    import verovio
    verovio.enableLog(verovio.LOG_WARNING)
    text = Path(mei_path).read_text(encoding="utf-8")
    if variant == "score":
        text = add_score(text)[0]
    tk = verovio.toolkit()
    ok = tk.loadData(text)
    res = {"version": tk.getVersion(), "loaded": bool(ok), "pages": 0}
    if ok:
        res["pages"] = tk.getPageCount()
        for p in range(1, res["pages"] + 1):
            Path(svg_dir, f"page{p}.svg").write_text(tk.renderToSVG(p), encoding="utf-8")
    sys.stdout.write(json.dumps(res) + "\n")


def render(path, variant, svg_dir):
    svg_dir.mkdir(parents=True, exist_ok=True)
    for old in svg_dir.glob("page*.svg"):
        old.unlink()
    p = subprocess.run([sys.executable, __file__, "--worker", str(path), variant, str(svg_dir)],
                       capture_output=True, text=True, timeout=300)
    res = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {"loaded": False, "pages": 0}
    res["returncode"] = p.returncode
    res["log"] = [line for line in p.stderr.splitlines() if line.strip()]
    return res


def drawn(svg_dir, ids):
    """id -> (number of SVG groups with that id and class annot, Counter of drawn element tags,
    [tag, fill, fill-opacity] of each drawn element)."""
    found = {i: [0, Counter(), []] for i in ids}
    for page in sorted(svg_dir.glob("page*.svg")):
        for g in ET.parse(page).getroot().iter(SVG + "g"):
            if g.get("id") in found and "annot" in (g.get("class") or "").split():
                found[g.get("id")][0] += 1
                for e in g.iter():
                    if e is not g and e.tag != SVG + "desc":
                        found[g.get("id")][1][e.tag.replace(SVG, "")] += 1
                        found[g.get("id")][2].append([e.tag.replace(SVG, ""), e.get("fill"), e.get("fill-opacity")])
    return found


def main():
    global OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    OUT = ap.parse_args().out.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    rows, files, version = [], [], None
    for path in sorted(ENC.glob("*.mei")):
        text = path.read_text(encoding="utf-8")
        found = annots(text)
        n_typed = add_score(text)[1]
        for variant in VARIANTS:
            res = render(path, variant, OUT / "svg" / variant / path.stem)
            version = version or res.get("version")
            files.append({"file": path.name, "variant": variant, "loaded": res["loaded"], "pages": res["pages"],
                          "log": res["log"], "technique_annots": len(found),
                          "annots_given_score": n_typed if variant == "score" else 0})
            d = drawn(OUT / "svg" / variant / path.stem, [a[0] for a in found])
            for aid, types, kind, targets in found:
                groups, tags, shapes = d[aid]
                rows.append({"file": path.name, "variant": variant, "id": aid,
                             "type": ("score " + types) if variant == "score" else types, "kind": kind,
                             "targets": targets, "svg_groups": groups,
                             "drawn": dict(sorted(tags.items())), "shapes": shapes,
                             "glyph_or_text": bool(tags.get("use") or tags.get("text") or tags.get("tspan"))})

    summary = {"verovio": version, "options": "default (none set)", "files": len(files) // len(VARIANTS),
               "loaded": {v: sum(f["loaded"] for f in files if f["variant"] == v) for v in VARIANTS},
               "files_with_log": {v: sum(bool(f["log"]) for f in files if f["variant"] == v) for v in VARIANTS},
               "technique_annots": sum(f["technique_annots"] for f in files if f["variant"] == "orig"),
               "annots_given_score": sum(f["annots_given_score"] for f in files),
               "by_variant_and_kind": {}}
    for v in VARIANTS:
        for kind in sorted({r["kind"] for r in rows}):
            sel = [r for r in rows if r["variant"] == v and r["kind"] == kind]
            sig = Counter(", ".join(sorted(r["drawn"])) or "nothing" for r in sel)
            summary["by_variant_and_kind"][f"{v}/{kind}"] = {
                "annots": len(sel), "with_svg_group": sum(r["svg_groups"] > 0 for r in sel),
                "drawn": sum(bool(r["drawn"]) for r in sel),
                "glyph_or_text": sum(r["glyph_or_text"] for r in sel),
                "drawn_elements": dict(sorted(sig.items()))}
    out = {"summary": summary, "files": files, "annots": rows}
    (OUT / "verovio_annot_score.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")

    s = summary
    md = ["# Verovio and the technique annots", "",
          f"Verovio {s['verovio']}, {s['options']}, every page; the {s['files']} dizi excerpts "
          f"(`encodings/dizi15/*.mei`); `python src/repro/verovio_annot_score.py`.", "",
          f"- Loaded: orig {s['loaded']['orig']}/{s['files']}, score {s['loaded']['score']}/{s['files']}; files "
          f"with a log line: orig {s['files_with_log']['orig']}, score {s['files_with_log']['score']}.",
          f"- Technique annots (`@type` with `jp.mark.*` or `jp.scope.*`): {s['technique_annots']}; "
          f"`score` added to {s['annots_given_score']} in the `score` variant.", "",
          "| Variant | Points at notes by | Annots | SVG group present | Something drawn | Glyph or text | "
          "Drawn elements |", "|---|---|---:|---:|---:|---:|---|"]
    for key, b in s["by_variant_and_kind"].items():
        v, kind = key.split("/")
        md.append(f"| {v} | `@{kind.replace('+', '` + `@')}` | {b['annots']} | {b['with_svg_group']} | "
                  f"{b['drawn']} | {b['glyph_or_text']} | "
                  + "; ".join(f"{k}: {n}" for k, n in b["drawn_elements"].items()) + " |")
    kinds = Counter(json.dumps(r["shapes"]) for r in rows if r["shapes"])
    md += ["", "Shapes drawn ([element, fill, fill-opacity]): " + ("none." if not kinds else "; ".join(
        f"{k} in {n} annots" for k, n in kinds.items()) + " (the same for every technique type)."
        if len(kinds) == 1 else "; ".join(f"{k} in {n} annots" for k, n in kinds.items()) + "."), "",
           "## Every annot", "",
           "| File | Variant | id | @type | Kind | Targets | Drawn |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['file']} | {r['variant']} | {r['id']} | `{r['type']}` | {r['kind']} | "
                  f"{' '.join(r['targets'])} | "
                  + (", ".join(f"{k} {n}" for k, n in r["drawn"].items()) or "nothing") + " |")
    logs = [f for f in files if f["log"]]
    md += ["", "## Log", "", "No log line." if not logs else
           "\n".join(f"- {f['file']} ({f['variant']}): " + " / ".join(f["log"]) for f in logs), ""]
    (OUT / "verovio_annot_score.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        main()
