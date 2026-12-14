"""Validation and round trip of the jp-mei/0.3 encodings: dizi15, gt30 and the 7 fixtures (paper: "Do the
Encodings Come Back Intact?").

    python src/repro/roundtrip_v03.py [--out build/roundtrip] [--no-profile]

For every file: the library writer (to_mei) must reproduce the released MEI byte for byte from its inputs; the
released file is validated (RNG mei-all, the Schematron subset, MEI 5.1's full Schematron and, unless --no-profile,
the profile Schematron); then it is read back (from_mei) and every value is compared with the input. A difference
is "declared" only for the losses the profile states (boxes rounded to whole pixels, rel/dur not written, src not
carried, text XML 1.0 cannot hold); anything else is an undeclared DIFF.

Release copy of the round-trip script used for the paper (experiments/mei_fix_v03/src/run_v03.py in the working
repository). Removed: the comparison with the earlier jp-mei/0.1 writer (it needs the repository history) and the
check of the frozen scorer. The fourth (profile) layer is added. Comparisons and tables are unchanged; "0.2" in
table labels is the old wording for the current writer.
Writes only under --out: validation.csv, roundtrip_rows.csv, relation_components.csv, summary.json, breakdown.md,
env.json, svrl/.
"""

import argparse
import csv
import datetime
import hashlib
import json
import math
import platform
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "mei"))
sys.path.insert(0, str(ROOT / "src" / "repro"))
from jianpu_eval.jner.mei import PROFILE, from_mei, to_mei  # noqa: E402
from roundtrip import compare, same_value  # noqa: E402
import schematron  # noqa: E402
from validate import validate_files  # noqa: E402
import encode  # noqa: E402

ENC = ROOT / "encodings"
TEXT_FIELDS = {"anchor.note": "anchor note", "mark.note": "mark note", "case.basis": "relation basis",
               "case.header_text": "header text"}
GROUP_DIR = {"dizi": "dizi15", "gt30": "gt30", "fixtures": "fixtures"}


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def sha(b):
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------------------------------- comparisons

def bbox_rounded(a, b):
    return isinstance(a, list) and isinstance(b, list) and len(a) == len(b) == 4 and \
        b == [math.floor(a[0]), math.floor(a[1]), math.ceil(a[2]), math.ceil(a[3])]


def classify(rows, warn):
    """compare rows -> [(field, item, orig, back, status)], status equal / declared:<why> / DIFF."""
    lost = {m.groups() for m in (re.match(r"(\S+): (rel|dur) .*; lost$", x) for x in warn) if m}
    refused = {m.group(1) for m in (re.match(r"(\S+): jp\.text\.note: .*; text not carried$", x) for x in warn) if m}
    out = []
    for f, item, a, b in rows:
        if same_value(a, b):
            st = "equal"
        elif f in ("anchor.bbox",) and bbox_rounded(a, b):
            st = "declared:bbox rounded outward to integer pixels"
        elif f == "case.grace.bbox" and isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and \
                all(x == y or bbox_rounded(x, y) for x, y in zip(a, b)):
            st = "declared:grace bbox rounded outward to integer pixels"
        elif f in ("anchor.rel", "anchor.dur") and (item, f.split(".")[1]) in lost and b is None:
            st = f"declared:{f.split('.')[1]} not written (profile §3: no 1= tonic, no single Western value, ...)"
        elif f in ("anchor.src", "mark.src"):
            st = "declared:src not carried"
        elif f in ("anchor.note", "mark.note") and item in refused and b in ("", None):
            st = "declared:text XML 1.0 cannot hold, refused with a warning"
        else:
            st = "DIFF"
        out.append((f, item, a, b, st))
    return out


def relation_checks(case, case_back):
    """Per relation and component: (kind, type, cert, component, equal)."""
    out = []
    got = {r["id"]: r for r in (case_back or {}).get("relations", [])}
    for r in (case or {}).get("relations", []):
        b = got.get(r["id"], {})
        comps = {"scope": ("type", "start", "end", "cert"), "gap": ("type", "after", "bar", "cert"),
                 "grace": ("type", "target", "side", "cert", "notes"), "attachment": ("type", "candidates", "cert")}
        for c in comps[r["kind"]]:
            x, y = r.get(c), b.get(c)
            if c == "notes":
                strip = lambda ns: [{k: v for k, v in n.items() if k != "bbox"} for n in ns or []]
                x, y = strip(x), strip(y)
            out.append((r["kind"], r["type"], r.get("cert", "high"), c, same_value(x, y)))
        out.append((r["kind"], r["type"], r.get("cert", "high"), "basis", same_value(r.get("basis"), b.get("basis"))))
    return out


# ------------------------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "roundtrip")
    ap.add_argument("--no-profile", action="store_true", help="skip the profile Schematron layer")
    args = ap.parse_args()
    OUT = args.out
    LOGS = OUT
    started = now()
    groups = {"dizi": encode.dizi15(), "gt30": encode.gt30(), "fixtures": encode.fixtures()}
    assert len(groups["dizi"]) == 15 and len(groups["gt30"]) == 30, {k: len(v) for k, v in groups.items()}
    OUT.mkdir(parents=True, exist_ok=True)

    items, not_reproduced = [], []
    for g, lst in groups.items():
        for name, w, case, meta in lst:
            path = ENC / GROUP_DIR[g] / f"{name}.mei"
            text = path.read_text(encoding="utf-8")
            written, warn = to_mei(w, case)
            if written != text:
                not_reproduced.append(f"{g}/{name}")
            items.append({"group": g, "name": name, "w": w, "case": case, "meta": meta, "text": text, "warn": warn,
                          "path": path})
    if not_reproduced:
        sys.exit(f"the writer does not reproduce these released files: {not_reproduced}")

    paths = [it["path"] for it in items]
    names = {str(it["path"]): f"{it['group']}__{it['name']}.svrl" for it in items}
    profile = not args.no_profile
    val = validate_files(paths, full=True, svrl_dir=LOGS / "svrl", svrl_names=names, profile=profile)

    rows_out, checks, per_file = [], [], []
    for it in items:
        v = val[str(it["path"])]
        svrl = LOGS / "svrl" / names[str(it["path"])]
        fired = schematron.parse_svrl(svrl.read_text(encoding="utf-8"))[2] if svrl.exists() else 0
        back, case_back, warn_back = from_mei(it["text"])
        rows = classify(compare(it["w"], back, it["case"], case_back), it["warn"])
        for f, item, a, b, st in rows:
            rows_out.append({"group": it["group"], "name": it["name"], "field": f, "item": item,
                             "orig": json.dumps(a, ensure_ascii=False, default=str),
                             "back": json.dumps(b, ensure_ascii=False, default=str), "status": st})
        rc = relation_checks(it["case"], case_back)
        checks += [{"group": it["group"], "name": it["name"], "kind": k, "type": t, "cert": c, "component": comp,
                    "equal": eq} for k, t, c, comp, eq in rc]
        st = Counter(r[4] for r in rows)
        per_file.append({"group": it["group"], "name": it["name"], "sha256": sha(it["path"].read_bytes()),
                         "anchors": len(it["w"].anchors),
                         "marks": len(it["w"].marks), "relations": len((it["case"] or {}).get("relations", [])),
                         "rng": "pass" if not v["rng"] else "FAIL", "sch_subset": "pass" if not v["sch_subset"] else "FAIL",
                         "sch_full_errors": sum(not x.startswith("warning:") for x in v["sch_full"]),
                         "sch_full_warnings": sum(x.startswith("warning:") for x in v["sch_full"]),
                         "sch_profile": ("pass" if not v.get("sch_profile") else "FAIL") if profile else "not run",
                         "fired_rule_contexts": fired, "compared": len(rows), "equal": st["equal"],
                         "declared_loss": sum(n for k, n in st.items() if k.startswith("declared:")),
                         "DIFF": st["DIFF"], "writer_warnings": len(it["warn"]),
                         "read_warnings": len([x for x in warn_back if "no W field" not in x])})

    def write_csv(name, rows):
        with open(OUT / name, "w", encoding="utf-8", newline="") as f:
            wr = csv.DictWriter(f, list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)

    write_csv("validation.csv", per_file)
    write_csv("roundtrip_rows.csv", rows_out)
    write_csv("relation_components.csv", checks)
    summary = summarize(items, per_file, rows_out, checks)
    json.dump(summary, open(OUT / "summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_breakdown(summary, items, OUT)
    xmllint = subprocess.run(["xmllint", "--version"], capture_output=True, text=True).stderr.splitlines()[0]
    json.dump({"started": started, "finished": now(), "profile": PROFILE, "python": platform.python_version(),
               "xmllint": xmllint, "schematron": schematron.info(),
               "profile_schematron": schematron.profile_info() if profile else None},
              open(OUT / "env.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary["headline"], ensure_ascii=False, indent=1))
    bad = [p for p in per_file if p["rng"] != "pass" or p["sch_subset"] != "pass" or p["sch_full_errors"]
           or p["sch_full_warnings"] or p["sch_profile"] == "FAIL" or p["DIFF"]]
    sys.exit(1 if bad else 0)


def summarize(items, per_file, rows_out, checks):
    s = {"headline": {}, "by_group": {}}
    for g in ("dizi", "gt30", "fixtures"):
        pf = [p for p in per_file if p["group"] == g]
        rows = [r for r in rows_out if r["group"] == g]
        s["by_group"][g] = {
            "files": len(pf), "rng_pass": sum(p["rng"] == "pass" for p in pf),
            "subset_pass": sum(p["sch_subset"] == "pass" for p in pf),
            "full_pass": sum(p["sch_full_errors"] == 0 and p["sch_full_warnings"] == 0 for p in pf),
            "full_errors": sum(p["sch_full_errors"] for p in pf), "full_warnings": sum(p["sch_full_warnings"] for p in pf),
            "compared": len(rows), "equal": sum(r["status"] == "equal" for r in rows),
            "declared": dict(Counter(r["status"][len("declared:"):] for r in rows if r["status"].startswith("declared:"))),
            "DIFF": [r for r in rows if r["status"] == "DIFF"],
            "fields": {f: {"compared": n, "equal": sum(r["status"] == "equal" for r in rows if r["field"] == f),
                           "declared": sum(r["status"].startswith("declared:") for r in rows if r["field"] == f),
                           "DIFF": sum(r["status"] == "DIFF" for r in rows if r["field"] == f)}
                       for f, n in sorted(Counter(r["field"] for r in rows).items())},
        }
        s["by_group"][g]["profile_pass"] = sum(p["sch_profile"] == "pass" for p in pf)
    # D15 breakdowns
    dz = [it for it in items if it["group"] == "dizi"]
    rows = [r for r in rows_out if r["group"] == "dizi"]
    by_mark = defaultdict(lambda: Counter())
    mark_type = {(it["name"], m.id): m.type for it in dz for m in it["w"].marks}
    for r in rows:
        if r["field"] in ("mark.type", "mark.target", "mark.note"):
            t = mark_type[(r["name"], r["item"])]
            by_mark[t][r["field"] + ".compared"] += 1
            by_mark[t][r["field"] + ".equal"] += r["status"] == "equal"
            if r["field"] == "mark.note":
                by_mark[t]["note.nonempty"] += json.loads(r["orig"]) not in (None, "")
    s["dizi_marks_by_type"] = {t: dict(c) for t, c in sorted(by_mark.items())}
    rel = defaultdict(lambda: Counter())
    for c in checks:
        if c["group"] != "dizi":
            continue
        key = f"{c['kind']}:{c['type']}"
        rel[key][c["component"] + ".compared"] += 1
        rel[key][c["component"] + ".equal"] += c["equal"]
    s["dizi_relations_by_kind_type"] = {k: dict(v) for k, v in sorted(rel.items())}
    fx_rel = defaultdict(lambda: Counter())
    for c in checks:
        if c["group"] == "fixtures":
            key = f"{c['kind']}:{c['type']}:{c['cert']}"
            fx_rel[key][c["component"] + ".compared"] += 1
            fx_rel[key][c["component"] + ".equal"] += c["equal"]
    s["fixture_relations"] = {k: dict(v) for k, v in sorted(fx_rel.items())}
    txt = {}
    for g in ("dizi", "fixtures", "gt30"):
        for f, label in TEXT_FIELDS.items():
            rr = [r for r in rows_out if r["group"] == g and r["field"] == f]
            ne = [r for r in rr if json.loads(r["orig"]) not in (None, "")]
            txt.setdefault(g, {})[label] = {"items": len(rr), "nonempty": len(ne),
                                            "nonempty_equal": sum(r["status"] == "equal" for r in ne),
                                            "nonempty_declared_refusal": sum(r["status"].startswith("declared:") for r in ne)}
    s["text"] = txt
    s["dizi_uncertainty_present"] = {
        "relations_cert_not_high": sum(1 for it in dz for r in (it["case"] or {}).get("relations", [])
                                       if r.get("cert", "high") != "high"),
        "candidate_attachments": sum(1 for it in dz for r in (it["case"] or {}).get("relations", [])
                                     if r["kind"] == "attachment"),
        "relations_with_basis": sum(1 for it in dz for r in (it["case"] or {}).get("relations", []) if r.get("basis")),
        "marks_target_unknown": sum(1 for it in dz for m in it["w"].marks if m.target is None)}
    bg = s["by_group"]
    s["headline"] = {g: {k: bg[g][k] for k in ("files", "rng_pass", "subset_pass", "full_pass", "full_errors",
                                                "full_warnings", "compared", "equal")} | {
        "declared": bg[g]["declared"], "DIFF": len(bg[g]["DIFF"]), "profile_pass": bg[g]["profile_pass"]} for g in bg}
    s["headline"]["dizi_text"] = txt["dizi"]
    s["headline"]["dizi_uncertainty_present"] = s["dizi_uncertainty_present"]
    return s


def write_breakdown(s, items, OUT):
    L = ["# Round-trip tables (generated by src/repro/roundtrip_v03.py; do not edit by hand)", ""]
    L += ["## Validation and round trip per group", "",
          "| group | files | RNG pass | subset pass | full Schematron pass (0 err, 0 warn) | profile Schematron pass | compared values | equal | declared losses | undeclared DIFF |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---|---:|"]
    for g, b in s["by_group"].items():
        dec = "; ".join(f"{k}: {n}" for k, n in sorted(b["declared"].items())) or "—"
        L.append(f"| {g} | {b['files']} | {b['rng_pass']}/{b['files']} | {b['subset_pass']}/{b['files']} | "
                 f"{b['full_pass']}/{b['files']} | {b['profile_pass']}/{b['files']} | {b['compared']} | {b['equal']} | {dec} | {len(b['DIFF'])} |")
    L += ["", "## D15 fields (15 checked dizi excerpts)", "", "| field | compared | equal | declared loss | DIFF |",
          "|---|---:|---:|---:|---:|"]
    for f, c in s["by_group"]["dizi"]["fields"].items():
        L.append(f"| `{f}` | {c['compared']} | {c['equal']} | {c['declared']} | {c['DIFF']} |")
    L += ["", "## D15 annotation text", "", "| text | items | non-empty | non-empty read back equal |", "|---|---:|---:|---:|"]
    for k, c in s["text"]["dizi"].items():
        L.append(f"| {k} | {c['items']} | {c['nonempty']} | {c['nonempty_equal']}/{c['nonempty']} |")
    u = s["dizi_uncertainty_present"]
    L += ["", f"D15 contains {u['relations_cert_not_high']} relations with cert other than high, "
          f"{u['candidate_attachments']} candidate-target attachments, {u['relations_with_basis']} relations with a "
          f"basis and {u['marks_target_unknown']} marks with unknown target: those are tested on fixtures only (below)."]
    L += ["", "## D15 marks by technique type (W single-target marks)", "",
          "| type | marks | type equal | target equal | note non-empty | note equal |", "|---|---:|---:|---:|---:|---:|"]
    for t, c in s["dizi_marks_by_type"].items():
        L.append(f"| {t} | {c['mark.type.compared']} | {c['mark.type.equal']} | {c['mark.target.equal']} | "
                 f"{c.get('note.nonempty', 0)} | {c['mark.note.equal']} |")
    L += ["", "## D15 relations by kind and type (case record)", "",
          "| kind:type | n | components equal (equal/compared) |", "|---|---:|---|"]
    for k, c in s["dizi_relations_by_kind_type"].items():
        comps = sorted({x.rsplit(".", 1)[0] for x in c})
        n = c["type.compared"]
        L.append(f"| {k} | {n} | " + ", ".join(f"{x} {c[x + '.equal']}/{c[x + '.compared']}" for x in comps) + " |")
    L += ["", "## Fixtures (hand-authored; not in any D15 denominator)", "",
          "| kind:type:cert | n | components equal (equal/compared) |", "|---|---:|---|"]
    for k, c in s["fixture_relations"].items():
        comps = sorted({x.rsplit(".", 1)[0] for x in c})
        L.append(f"| {k} | {c['type.compared']} | " + ", ".join(f"{x} {c[x + '.equal']}/{c[x + '.compared']}"
                                                              for x in comps) + " |")
    L += ["", "| text (fixtures) | items | non-empty | equal | refused with warning (expected) |", "|---|---:|---:|---:|---:|"]
    for k, c in s["text"]["fixtures"].items():
        L.append(f"| {k} | {c['items']} | {c['nonempty']} | {c['nonempty_equal']} | {c['nonempty_declared_refusal']} |")
    for g in ("dizi", "gt30", "fixtures"):
        d = s["by_group"][g]["DIFF"]
        L += ["", f"Undeclared differences ({g}): {len(d)}" + ("" if not d else "")]
        L += [f"- {r['name']} `{r['field']}` {r['item']}: {r['orig']} → {r['back']}" for r in d[:50]]
    (OUT / "breakdown.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
