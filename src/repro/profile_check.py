"""All four validation layers (RNG, Schematron subset, MEI 5.1's full Schematron, the profile Schematron) on every
jp-mei/0.3 file of the release, with a census of the files.

    python src/repro/profile_check.py [--out build/profile_check]

Groups: encodings/{dizi15, gt30, fixtures, examples, legend}/*.mei (15 + 30 + 7 + 4 + 36 = 92 files).
Release copy of the run for the profile Schematron (experiments/mei_profile_sch_v01/run.py in the working
repository). That run also checked 9 gt.mei files written by the annotation tool; they have the same content as 9
of the dizi15 files and are not part of this release, so the release checks 92 files, not 101.
Writes only under --out: results.json, validation.csv, summary.md, env.json, svrl_profile/.
"""

import csv
import hashlib
import json
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import argparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "mei"))
import schematron  # noqa: E402
from validate import validate_files  # noqa: E402

ENC = ROOT / "encodings"
GROUPS = {                                               # group -> (files, expected count)
    "dizi15": (sorted((ENC / "dizi15").glob("*.mei")), 15),
    "gt30": (sorted((ENC / "gt30").glob("*.mei")), 30),
    "fixtures7": (sorted((ENC / "fixtures").glob("*.mei")), 7),
    "examples4": (sorted((ENC / "examples").glob("*.mei")), 4),
    "legend36": (sorted((ENC / "legend").glob("*.mei")), 36),
}
LAYERS = ("rng", "sch_subset", "sch_full", "sch_profile")
MEI = "{http://www.music-encoding.org/ns/mei}"
SVRL = "{http://purl.oclc.org/dsdl/svrl}"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):
    return str(Path(p).relative_to(ROOT))


def svrl_name(p):
    return rel(p).replace("/", "__") + ".svrl"


def census(path):
    """Counts read from the file itself (ElementTree, not Schematron): the profile label in extMeta, anchor notes
    without @deg (P3: a null digit and a missing @deg look the same), and the null-digit tokens."""
    root = ET.parse(path).getroot()
    grace = {n for g in root.iter(MEI + "graceGrp") for n in g.iter(MEI + "note")}
    notes = [n for n in root.iter(MEI + "note") if n not in grace]
    rests = list(root.iter(MEI + "rest"))
    toks = lambda e: (e.get("type") or "").split()
    return {"profile": json.loads(root.find(f"{MEI}meiHead/{MEI}extMeta").text).get("profile"),
            "anchor_notes": len(notes), "anchor_notes_without_deg": sum(1 for n in notes if n.get("deg") is None),
            "anchor_rests": len(rests), "rests_digit_null": sum(1 for r in rests if "jp.digit.null" in toks(r)),
            "grace_notes": len(grace), "grace_digit_null": sum(1 for n in grace if "jp.digit.null" in toks(n)),
            "grace_without_deg": sum(1 for n in grace if n.get("deg") is None)}


def fired(svrl_text):
    """(pattern, rule context) -> number of nodes the rule fired on, from one SVRL report."""
    c, pattern = Counter(), None
    for e in ET.fromstring(svrl_text):
        if e.tag == SVRL + "active-pattern":
            pattern = e.get("id")
        elif e.tag == SVRL + "fired-rule":
            c[(pattern, e.get("context"))] += 1
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "profile_check")
    OUT = LOGS = ap.parse_args().out
    files, group_of = [], {}
    for g, (fs, n) in GROUPS.items():
        if len(fs) != n:
            sys.exit(f"{g}: {len(fs)} files, expected {n}; stopped")
        files += fs
        group_of.update({str(f): g for f in fs})
    xsl = schematron.build_profile()
    svrl_dir = LOGS / "svrl_profile"
    res = validate_files(files, full=True, profile=True, profile_svrl_dir=svrl_dir,
                         svrl_names={str(f): svrl_name(f) for f in files})

    rows, by_group, rule_fired = [], defaultdict(Counter), defaultdict(Counter)
    for f in files:
        g, r, c = group_of[str(f)], res[str(f)], census(f)
        layers = {k: {"errors": sum(1 for x in r[k] if not x.startswith("warning:")),
                      "warnings": sum(1 for x in r[k] if x.startswith("warning:")), "lines": r[k]} for k in LAYERS}
        ok = not any(r[k] for k in LAYERS)
        rows.append({"group": g, "file": rel(f), "sha256": sha(f), "pass_all": ok, **c,
                     **{f"{k}_errors": layers[k]["errors"] for k in LAYERS},
                     **{f"{k}_warnings": layers[k]["warnings"] for k in LAYERS}, "layers": layers})
        b = by_group[g]
        b["files"] += 1
        b["pass_all"] += ok
        for k in LAYERS:
            b[f"{k}_pass"] += not r[k]
            b[f"{k}_errors"] += layers[k]["errors"]
            b[f"{k}_warnings"] += layers[k]["warnings"]
        for k in ("anchor_notes", "anchor_notes_without_deg", "anchor_rests", "rests_digit_null", "grace_notes",
                  "grace_digit_null", "grace_without_deg"):
            b[k] += c[k]
        b["label_0.3"] += c["profile"] == "jp-mei/0.3"
        rule_fired[g] += fired((svrl_dir / svrl_name(f)).read_text(encoding="utf-8"))

    OUT.mkdir(parents=True, exist_ok=True)
    info = schematron.profile_info()
    env = {"command": "python src/repro/profile_check.py", "python": platform.python_version(),
           "java": schematron.java_version(), "profile_schematron": info,
           "full_schematron": {k: v for k, v in schematron.info().items() if k != "problems"},
           "validate_py_sha256": sha(ROOT / "src" / "mei" / "validate.py"),
           "schematron_py_sha256": sha(ROOT / "src" / "mei" / "schematron.py"),
           "writer_mei_py_sha256": sha(ROOT / "src" / "jianpu_eval" / "jner" / "mei.py"), "compiled_xsl": rel(xsl)}
    LOGS.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "env.json").write_text(json.dumps(env, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "results.json").write_text(json.dumps(
        {"env": env, "groups": {g: dict(b) for g, b in by_group.items()},
         "rule_contexts_fired": {g: {f"{p} | {ctx}": n for (p, ctx), n in sorted(c.items())}
                                 for g, c in rule_fired.items()},
         "files": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    cols = [k for k in rows[0] if k != "layers"]
    with open(OUT / "validation.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for row in rows:
            w.writerow({k: row[k] for k in cols})

    md = ["# Validation summary, four layers (generated by src/repro/profile_check.py)", "",
          f"Profile Schematron `{info['sch']}` sha256 `{info['sch_sha256']}`; compiled XSLT sha256 "
          f"`{info['compiled_xsl_sha256']}`.", "",
          "| Group | Files | jp-mei/0.3 label | rng | sch_subset | sch_full | sch_profile | all four | errors | warnings |",
          "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    tot = Counter()
    for g in GROUPS:
        b = by_group[g]
        tot.update(b)
        md.append(f"| {g} | {b['files']} | {b['label_0.3']} | " + " | ".join(
            f"{b[f'{k}_pass']}/{b['files']}" for k in LAYERS) + f" | {b['pass_all']}/{b['files']} | "
            f"{sum(b[f'{k}_errors'] for k in LAYERS)} | {sum(b[f'{k}_warnings'] for k in LAYERS)} |")
    md.append(f"| **total** | {tot['files']} | {tot['label_0.3']} | " + " | ".join(
        f"{tot[f'{k}_pass']}/{tot['files']}" for k in LAYERS) + f" | {tot['pass_all']}/{tot['files']} | "
        f"{sum(tot[f'{k}_errors'] for k in LAYERS)} | {sum(tot[f'{k}_warnings'] for k in LAYERS)} |")
    md += ["", "## P3: anchor notes without @deg (a null digit cannot be told from a missing @deg)", "",
           "| Group | anchor notes | without @deg | anchor rests | rests with jp.digit.null | grace notes | "
           "grace jp.digit.null | grace without @deg |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for g in [*GROUPS, "total"]:
        b = tot if g == "total" else by_group[g]
        md.append(f"| {g} | {b['anchor_notes']} | {b['anchor_notes_without_deg']} | {b['anchor_rests']} | "
                  f"{b['rests_digit_null']} | {b['grace_notes']} | {b['grace_digit_null']} | {b['grace_without_deg']} |")
    md += ["", "## Rule contexts fired (nodes checked, summed over the files of each group)", "",
           "| Pattern | Rule context | " + " | ".join(GROUPS) + " | total |",
           "|---|---|" + "---:|" * (len(GROUPS) + 1)]
    keys = sorted({k for c in rule_fired.values() for k in c}, key=lambda k: (int(k[0][1:]), k[1]))
    pats = {p.get("id"): [r.get("context") for r in p.iter("{http://purl.oclc.org/dsdl/schematron}rule")]
            for p in ET.parse(schematron.PROFILE_SCH).getroot().iter("{http://purl.oclc.org/dsdl/schematron}pattern")}
    keys += [(p, ctx) for p, ctxs in pats.items() for ctx in ctxs if (p, ctx) not in keys]
    keys.sort(key=lambda k: (int(k[0][1:]), pats[k[0]].index(k[1])))
    for p, ctx in keys:
        ns = [rule_fired[g][(p, ctx)] for g in GROUPS]
        shown = (ctx if len(ctx) <= 70 else ctx[:67] + "...").replace("|", "\\|")
        md.append(f"| {p} | `{shown}` | " + " | ".join(map(str, ns))
                  + f" | {sum(ns)} |")
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:13]))
    bad = [r for r in rows if not r["pass_all"]]
    for r in bad:
        print("FAIL", r["file"], {k: v["lines"] for k, v in r["layers"].items() if v["lines"]})
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
