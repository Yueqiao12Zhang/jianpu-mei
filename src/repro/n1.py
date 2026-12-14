"""The six-output check recomputed from its inputs (paper: "Does the Printed View Locate Real Errors?"): the
annotator's locked labels against the comparison's (JNER, scope core) correspondence and error reports.

    python src/repro/n1.py [--out build/n1]          # standard library only

Inputs, all in this release:
  encodings/n1/manifest.json        the six samples (recognizer, test line, files), the scorer's file hashes
  encodings/n1/<id>.<line>.<recognizer>.w.json
                                    the six recognizer outputs, as converted to the written view W
  encodings/n1/<id>.labels.json     the annotator's labels as locked before any automatic result was shown
                                    (correspondence "map" and differences "diffs"; only "reviewer" anonymized
                                    and the UTC offset removed from "updated_at")
  encodings/gt30/<line>.w.json      the references
  encodings/n1/readings.json        the post-reveal reading of every disagreement (results/n1/report.md §4)

The comparison is score_sample(ref, pred, "core") of the release's scoring code (src/jianpu_eval/jner/scoring.py);
n1.py first checks that the scorer files are byte-identical to the frozen JNER v0.1 recorded in the manifest. The
analysis is the one of the paper's run (the working repository's attribution-audit script), copied function by
function: token keys (side, category, location), multiset TP/FP/FN, the correspondence, the comparison run once
more with its alignment replaced by the annotator's, and category agreement at shared locations.

Checks (exit 1 if one fails):
  - the scorer files equal the frozen JNER v0.1;
  - each output's TP/FP/FN equal the frozen per-output scores of the paper's run (manifest);
  - the recomputed summary equals the recorded one (results/n1/summary.json) in every field but the label hashes
    (the recorded hashes are those of the locked files, which still held the annotator's name; they are compared
    with the manifest instead), and the generated summary.md equals results/n1/summary.md;
  - readings.json has exactly one item per recomputed disagreement, with the same counts; its class 1 (granularity)
    is exactly the units the comparison reports for reference notes the annotator recorded as missing;
  - the paper's numbers: 81/83, 61/61, 60/62, 57, 47, 8 + 2.

Writes only under --out: n1.json (the recomputed summary, the checks, the class counts), summary.md, tokens.csv,
alignment.csv, disagreements.csv (the 59 disagreeing units, one row each, with their reading), disagreements.md,
n1.md. New for the release (2026-12-14); the paper's numbers were computed by the working repository's script.
"""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from jianpu_eval.jner import scoring as SC  # noqa: E402
from jianpu_eval.jner.model import WScore  # noqa: E402

N1 = ROOT / "encodings" / "n1"
RECORDED = ROOT / "results" / "n1"
OUT = ROOT / "build" / "n1"
CATS = ["digit", "octave_up", "octave_down", "accidental", "underline", "aug_dot", "dash", "barline"]
PAPER = {"pairings": "81/83", "kind of every shared error": "61/61", "annotator's errors found": "60/62",
         "further reports": "57", "granularity": "47", "the other ten": "8 + 2"}


def rel(p):
    return str(Path(p).relative_to(ROOT))


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.load(open(ROOT / p, encoding="utf-8"))


def prf(tp, fp, fn):
    p = Fraction(tp, tp + fp) if tp + fp else None
    r = Fraction(tp, tp + fn) if tp + fn else None
    f = Fraction(2 * tp, 2 * tp + fp + fn) if tp + fp + fn else None
    fl = lambda v: None if v is None else round(float(v), 4)  # noqa: E731
    return {"TP": tp, "FP": fp, "FN": fn, "precision": fl(p), "recall": fl(r), "F1": fl(f),
            "note": None if tp + fp + fn else "no tokens on either side"}


# ---------------------------------------------------------------- tokens (as in the paper's run)

def human_tokens(lab):
    """Counter of (side, category, location) from the annotator's difference rows."""
    t = Counter()
    for d in lab["diffs"]:
        n = int(d["count"])
        if d["kind"] in ("missing", "wrong"):
            t[("FN", d["category"], d["ref"])] += n
        if d["kind"] in ("extra", "wrong"):
            t[("FP", d["category"], d["pred"])] += n
    return t


def jner_tokens(res, ref, pred):
    """Counter of (side, category, location) from score_sample diffs; also the per-key reasons."""
    pairs = {(ref.anchors[i].id, pred.anchors[j].id) for op, i, j in res["alignment"]["ops"] if op == "pair"}
    p2r = {p: r for r, p in pairs}
    t, why = Counter(), {}
    for d in res["diffs"]:
        c = d["category"]
        if d["side"] == "FN":
            key = ("FN", c, d["ref"])
        elif c == "barline" and d.get("pred"):
            key = ("FP", c, d["pred"])
        elif c == "barline":
            l, r = d["ref"].split("|")
            b = next(b for b in pred.boundaries if p2r.get(b.left) == l and p2r.get(b.right) == r)
            key = ("FP", c, f"{b.left}|{b.right}")
        else:
            key = ("FP", c, d["pred"])
        t[key] += 1
        why.setdefault(key, Counter())[d.get("reason")] += 1
    return t, {k: dict(v) for k, v in why.items()}


def loc_type(key):
    return "gap" if "|" in (key[2] or "") else "anchor"


def compare_tokens(h, j, keep=lambda k: True):
    h = Counter({k: v for k, v in h.items() if keep(k)})
    j = Counter({k: v for k, v in j.items() if keep(k)})
    tp, fn, fp = h & j, h - (h & j), j - (h & j)     # fn: annotator found, comparison did not; fp: comparison only
    out = {"all": prf(sum(tp.values()), sum(fp.values()), sum(fn.values()))}
    for name, sel in ([("category:" + c, lambda k, c=c: k[1] == c) for c in CATS]
                      + [("side:" + s, lambda k, s=s: k[0] == s) for s in ("FN", "FP")]
                      + [("location:" + t, lambda k, t=t: loc_type(k) == t) for t in ("anchor", "gap")]):
        out[name] = prf(*(sum(v for k, v in c.items() if sel(k)) for c in (tp, fp, fn)))
    return out, tp, fp, fn


def category_accuracy(h, j):
    """Within each (side, location), the tokens both sides put there: how many have the same category."""
    groups = {}
    for src, c in (("h", h), ("j", j)):
        for (side, cat, loc), n in c.items():
            groups.setdefault((side, loc), {"h": Counter(), "j": Counter()})[src][cat] += n
    matched = same = 0
    confusions = []
    for (side, loc), g in sorted(groups.items(), key=lambda x: str(x[0])):
        m = min(sum(g["h"].values()), sum(g["j"].values()))
        s = sum((g["h"] & g["j"]).values())
        matched += m
        same += s
        if s < m:
            confusions.append({"side": side, "location": loc, "human": dict(g["h"]), "jner": dict(g["j"])})
    return {"location_matched_tokens": matched, "same_category": same,
            "accuracy": None if not matched else round(same / matched, 4),
            "note": None if matched else "no location-matched tokens"}, confusions


# ---------------------------------------------------------------- alignments

def human_pairs(lab):
    return {(r, p) for p, r in lab["map"].items() if r not in ("", "extra", None)}


def human_alignment(lab, ref, pred):
    """The annotator's correspondence as an align() result; None if it is not monotone."""
    ri, pi = ref.index(), pred.index()
    pairs = sorted((ri[r], pi[p]) for r, p in human_pairs(lab))
    if any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(pairs, pairs[1:])):
        return None
    ops, i, j = [], 0, 0
    for a, b in pairs + [(len(ref.anchors), len(pred.anchors))]:
        ops += [("del", k, None) for k in range(i, a)] + [("ins", None, k) for k in range(j, b)]
        if a < len(ref.anchors):
            ops.append(("pair", a, b))
        i, j = a + 1, b + 1
    return {"ops": ops, "pairs": [(a, b) for op, a, b in ops if op == "pair"], "cost": None,
            "optimal_paths_main": 1, "optimal_paths_full": 1, "ambiguous_main": False, "ambiguous_full": False}


@contextmanager
def alignment_replaced(al):
    orig = SC.align
    SC.align = lambda r, p: al
    try:
        yield
    finally:
        SC.align = orig


def excluded_keys_fn(lab):
    """Locations touched by an ambiguous row or an uncertain difference."""
    amb_p = set(lab.get("ambiguous", {}))
    amb_r = {lab["map"].get(p) for p in amb_p} | {v.get("alt") for v in lab.get("ambiguous", {}).values()}
    amb_r -= {None, "", "extra"}
    unc = set()
    for d in lab["diffs"]:
        if d.get("uncertain"):
            if d["kind"] in ("missing", "wrong"):
                unc.add(("FN", d["category"], d["ref"]))
            if d["kind"] in ("extra", "wrong"):
                unc.add(("FP", d["category"], d["pred"]))

    def keep(k):
        ids = set((k[2] or "").split("|"))
        return k not in unc and not (ids & amb_p) and not (ids & amb_r)
    return keep


def classify(k, nh, nj, why, hmap, jmap, lab):
    """The automatic first label of the paper's run (kept so that the summary compares); the reading is
    readings.json."""
    if nh == nj:
        return "agree"
    ids = (k[2] or "").split("|")
    if any(i.startswith("p") and (lab["map"].get(i) or "extra") != jmap.get(i, "extra") for i in ids) or \
            any(i.startswith("a") and hmap_inv(hmap).get(i) != hmap_inv(jmap).get(i) for i in ids):
        return "alignment differs here"
    if k[1] == "barline" and why and set(why) & {"not_between_paired_neighbours", "gap_changed", "anchor_missing"}:
        return "strict bar-line rule"
    return "content / counting (to explain)"


def hmap_inv(m):
    return {r: p for p, r in m.items()}


# ---------------------------------------------------------------- one sample

def analyse(x):
    lab = load(x["labels"])
    ref, pred = WScore.load(ROOT / x["reference"]), WScore.load(ROOT / x["output"])
    status = load(x["output"])["status"]["run_status"]
    res = SC.score_sample(ref, pred, "core")
    frozen = x["frozen_core_counts"]
    consistent = all(int(frozen[k]) == res[k] for k in ("TP", "FP", "FN"))
    R, P = ref.anchors, pred.anchors
    jp = {(R[i].id, P[j].id) for op, i, j in res["alignment"]["ops"] if op == "pair"}
    hp = human_pairs(lab)
    alt_ok = {(v["alt"], p) for p, v in lab.get("ambiguous", {}).items() if v.get("alt") not in (None, "", "extra")}
    amb = set(lab.get("ambiguous", {}))
    al = {"pairs": prf(len(hp & jp), len(jp - hp), len(hp - jp)),
          "pairs_alt_accepted": prf(len(hp & jp) + len((jp - hp) & alt_ok), len((jp - hp) - alt_ok), len(hp - jp)),
          "pairs_without_ambiguous": prf(len({q for q in hp & jp if q[1] not in amb}),
                                         len({q for q in jp - hp if q[1] not in amb}),
                                         len({q for q in hp - jp if q[1] not in amb})),
          "deleted": {"human": sorted({a.id for a in R} - {r for r, _ in hp}, key=ref.index().get),
                      "jner": sorted({a.id for a in R} - {r for r, _ in jp}, key=ref.index().get)},
          "inserted": {"human": sorted({a.id for a in P} - {p for _, p in hp}, key=pred.index().get),
                       "jner": sorted({a.id for a in P} - {p for _, p in jp}, key=pred.index().get)},
          "jner_ambiguous_full": res["alignment"]["ambiguous_full"],
          "jner_optimal_paths_main": res["alignment"]["optimal_paths_main"]}
    rows = []
    hmap = {p: r for r, p in hp}
    jmap = {p: r for r, p in jp}
    for a in P:
        rows.append({"pred": a.id, "human": lab["map"].get(a.id), "jner": jmap.get(a.id, "extra"),
                     "agree": (lab["map"].get(a.id) or "extra") == jmap.get(a.id, "extra"),
                     "ambiguous": a.id in amb, "alt": lab.get("ambiguous", {}).get(a.id, {}).get("alt")})
    ht = human_tokens(lab)
    jt, why = jner_tokens(res, ref, pred)
    keep = excluded_keys_fn(lab)
    e2e, tp, fp, fn = compare_tokens(ht, jt)
    e2e_clean, *_ = compare_tokens(ht, jt, keep)
    tokens = []

    def order(k):   # reading order: first id of the location (a before p), then anchor before gap, then category
        first = (k[2] or "z0").split("|")[0]
        return (first[0], int(first[1:]) if first[1:].isdigit() else 0, "|" in (k[2] or ""), k[0],
                CATS.index(k[1]) if k[1] in CATS else 99)
    for k in sorted(set(ht) | set(jt), key=order):
        tokens.append({"side": k[0], "category": k[1], "location": k[2], "human": ht.get(k, 0), "jner": jt.get(k, 0),
                       "jner_reason": why.get(k), "excluded_ambiguous": not keep(k),
                       "provisional_class": classify(k, ht.get(k, 0), jt.get(k, 0), why.get(k), hmap, jmap, lab)})
    under = None
    hal = human_alignment(lab, ref, pred)
    if hal is not None:
        with alignment_replaced(hal):
            res_h = SC.score_sample(ref, pred, "core")
        jt_h, _ = jner_tokens(res_h, ref, pred)
        u, *_ = compare_tokens(ht, jt_h)
        acc, conf = category_accuracy(ht, jt_h)
        under = {"tokens": u, "category_accuracy": acc, "confusions": conf,
                 "jner_counts_under_human_alignment": {k: res_h[k] for k in ("TP", "FP", "FN")}}
    return {"id": x["id"], "system": x["system"], "frag": x["fragment"], "arm": "A=B", "run_status": status,
            "label_sha256": sha256(ROOT / x["labels"]),
            "frozen_counts_reproduced": consistent, "jner_counts": {k: res[k] for k in ("TP", "FP", "FN", "N_G", "N_P")},
            "jner": float(res["JNER"]) if res["JNER"] is not None else None,
            "alignment": al, "alignment_rows": rows, "tokens_end_to_end": e2e, "tokens_without_ambiguous": e2e_clean,
            "under_human_alignment": under if hal is not None else {"skipped": "human correspondence is not monotone"},
            "token_rows": tokens, "human_units": sum(ht.values()), "jner_units": sum(jt.values())}, lab


def sum_prf(blocks):
    out = {}
    for b in blocks:
        for k, v in b.items():
            c = out.setdefault(k, Counter())
            c.update({z: v[z] for z in ("TP", "FP", "FN")})
    return {k: prf(c["TP"], c["FP"], c["FN"]) for k, c in out.items()}


def totals(per):
    tot = {}
    for name in ("tokens_end_to_end", "tokens_without_ambiguous"):
        tot[name] = sum_prf([p[name] for p in per])
    tot["alignment_pairs"] = sum_prf([{"all": p["alignment"]["pairs"]} for p in per])["all"]
    tot["alignment_pairs_alt_accepted"] = sum_prf([{"all": p["alignment"]["pairs_alt_accepted"]} for p in per])["all"]
    hu = [p["under_human_alignment"] for p in per if "tokens" in p["under_human_alignment"]]
    tot["under_human_alignment"] = sum_prf([u["tokens"] for u in hu]) if hu else None
    m = sum(u["category_accuracy"]["location_matched_tokens"] for u in hu)
    s = sum(u["category_accuracy"]["same_category"] for u in hu)
    tot["category_accuracy"] = {"location_matched_tokens": m, "same_category": s,
                                "accuracy": round(s / m, 4) if m else None}
    return tot


# ---------------------------------------------------------------- summary.md (as in the paper's run)

def fmt(b):
    if b is None:
        return "—"
    f = lambda v: "null" if v is None else f"{v:.3f}"  # noqa: E731
    return f"TP {b['TP']} · FP {b['FP']} · FN {b['FN']} · P {f(b['precision'])} · R {f(b['recall'])} · F1 {f(b['F1'])}"


def summary_md(out):
    L = ["# N1 attribution audit — summary (generated)", "",
         f"Locked outputs: {out['locked']} of {out['of']}. JNER freeze `{out['jner_freeze']}`. "
         "FP = reported by JNER but not by the annotator; FN = found by the annotator but not reported by JNER. "
         "Author diagnostic on a small sample; not a preference study.", ""]
    L += [f"Left out as unannotatable: {x['id']} ({x['system']} {x['frag']}): {x['reason']}" for x in out["left_out"]]
    L += ["", "## Totals (micro over locked outputs)", ""]
    t = out["totals"]
    L += [f"- Correspondence (pairs): {fmt(t['alignment_pairs'])}",
          f"- Correspondence, human alternatives accepted: {fmt(t['alignment_pairs_alt_accepted'])}",
          f"- Error tokens end to end: {fmt(t['tokens_end_to_end'].get('all') if t['tokens_end_to_end'] else None)}",
          "- Error tokens without ambiguous/uncertain locations: "
          f"{fmt(t['tokens_without_ambiguous'].get('all') if t['tokens_without_ambiguous'] else None)}",
          "- Error tokens under the human correspondence: "
          f"{fmt(t['under_human_alignment']['all']) if t['under_human_alignment'] else '—'}",
          f"- Category accuracy under the human correspondence: {t['category_accuracy']['same_category']}/"
          f"{t['category_accuracy']['location_matched_tokens']} = {t['category_accuracy']['accuracy']}", ""]
    if t["tokens_end_to_end"]:
        L += ["## End-to-end tokens by category / side / location", "", "| block | TP | FP | FN | P | R | F1 |",
              "|---|---|---|---|---|---|---|"]
        for k, b in t["tokens_end_to_end"].items():
            f = lambda v: "null" if v is None else f"{v:.3f}"  # noqa: E731
            L.append(f"| {k} | {b['TP']} | {b['FP']} | {b['FN']} | {f(b['precision'])} | {f(b['recall'])} | {f(b['F1'])} |")
        L.append("")
    L += ["## Per output", "",
          "| id | system | frag | frozen counts reproduced | pairs | tokens end to end | under human alignment |",
          "|---|---|---|---|---|---|---|"]
    for p in out["samples"]:
        u = p["under_human_alignment"]
        L.append(f"| {p['id']} | {p['system']} | {p['frag']} | {p['frozen_counts_reproduced']} | "
                 f"{fmt(p['alignment']['pairs'])} | {fmt(p['tokens_end_to_end']['all'])} | "
                 f"{fmt(u['tokens']['all']) if 'tokens' in u else u.get('skipped')} |")
    L += ["", "## Disagreements (provisional automatic class; final reading in report.md)", ""]
    for p in out["samples"]:
        for r in p["token_rows"]:
            if r["human"] != r["jner"]:
                L.append(f"- {p['id']} {r['side']} {r['category']} @ {r['location']}: annotator {r['human']}, "
                         f"JNER {r['jner']} ({r['jner_reason'] or '—'}) → {r['provisional_class']}"
                         f"{' [ambiguous/uncertain]' if r['excluded_ambiguous'] else ''}")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- checks

def diff_paths(a, b, path="", skip=("label_sha256",)):
    """Paths at which two JSON values differ (keys in skip are left out)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k in skip:
                continue
            if k not in a or k not in b:
                out.append(f"{path}/{k} (only in {'recorded' if k in b else 'recomputed'})")
            else:
                out += diff_paths(a[k], b[k], f"{path}/{k}", skip)
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path} (length {len(a)} vs {len(b)})"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff_paths(x, y, f"{path}[{i}]", skip)]
    return [] if a == b else [f"{path}: {a!r} vs {b!r}"]


def readings_check(out, labels, readings, failures):
    """Each reading item must be one recomputed disagreement (same key and counts), and the reverse; class 1 must be
    exactly the comparison's units of reference notes the annotator recorded as missing."""
    dis = {}
    for p in out["samples"]:
        for r in p["token_rows"]:
            if r["human"] != r["jner"]:
                dis[(p["id"], r["side"], r["category"], r["location"])] = (r["human"], r["jner"], r["jner_reason"])
    items = {(i["id"], i["side"], i["category"], i["location"]): i for i in readings["items"]}
    if len(items) != len(readings["items"]):
        failures.append("readings.json: duplicate items")
    for k in sorted(set(dis) - set(items)):
        failures.append(f"disagreement without a reading: {k}")
    for k in sorted(set(items) - set(dis)):
        failures.append(f"reading for no recomputed disagreement: {k}")
    for k in sorted(set(dis) & set(items)):
        h, j, why = dis[k]
        i = items[k]
        if (i["annotator"], i["comparison"]) != (h, j):
            failures.append(f"reading {k}: counts {i['annotator']}/{i['comparison']}, recomputed {h}/{j}")
        dropped = {d["ref"] for d in labels[k[0]]["diffs"] if d["category"] == "digit" and d["kind"] == "missing"}
        rule = k[1] == "FN" and h == 0 and why == {"anchor_missing": j} and k[3] in dropped
        if rule != (i["class"] == "1"):
            failures.append(f"reading {k}: class {i['class']}, but the granularity rule says {rule}")
    by = Counter()
    for k, i in items.items():
        if k in dis:
            h, j, _ = dis[k]
            side = "comparison only" if j > h else "annotator only"
            by[(i["class"], side)] += abs(j - h)
    classes = []
    for c, d in readings["classes"].items():
        classes.append({"class": c, "name": d["name"], "group": d["group"],
                        "comparison_only": by[(c, "comparison only")], "annotator_only": by[(c, "annotator only")]})
    groups = {}
    for c in classes:
        g = groups.setdefault(c["group"], {"comparison_only": 0, "annotator_only": 0})
        g["comparison_only"] += c["comparison_only"]
        g["annotator_only"] += c["annotator_only"]
    return classes, groups, items, dis


def main():
    global OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    OUT = ap.parse_args().out.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = load("encodings/n1/manifest.json")
    readings = load("encodings/n1/readings.json")
    failures = []

    # the scorer must be the frozen JNER v0.1
    scorer = {f: {"frozen": h, "here": sha256(ROOT / f)} for f, h in manifest["scorer"]["files_sha256"].items()}
    changed = [f for f, v in scorer.items() if v["frozen"] != v["here"]]
    if changed:
        failures.append(f"scorer files differ from the frozen JNER v0.1: {changed}")
    freeze = manifest["scorer"]["version"] if not changed else "changed: " + ", ".join(changed)

    per, labels = [], {}
    for x in manifest["sample"]:
        p, lab = analyse(x)
        per.append(p)
        labels[x["id"]] = lab
        if not p["frozen_counts_reproduced"]:
            failures.append(f"{x['id']}: TP/FP/FN differ from the paper's run {x['frozen_core_counts']}")
    out = {"jner_freeze": freeze, "locked": len(per), "of": len(manifest["sample"]), "left_out": [],
           "totals": totals(per), "samples": per}

    # against the recorded summary of the paper's run
    rec = json.load(open(RECORDED / "summary.json", encoding="utf-8"))
    differs = diff_paths(out, rec)
    lock_hashes = [{"id": x["id"], "recorded": r["label_sha256"], "manifest": x["labels_sha256_locked"],
                    "same": r["label_sha256"] == x["labels_sha256_locked"]}
                   for x, r in zip(manifest["sample"], rec["samples"])]
    if differs:
        failures.append(f"recomputed summary differs from results/n1/summary.json at {len(differs)} paths")
    if not all(h["same"] for h in lock_hashes):
        failures.append("recorded label hashes differ from the manifest")
    md_summary = summary_md(out)
    md_same = md_summary == (RECORDED / "summary.md").read_text(encoding="utf-8")
    if not md_same:
        failures.append("generated summary.md differs from results/n1/summary.md")

    # readings: classes of the disagreements
    classes, groups, items, dis = readings_check(out, labels, readings, failures)

    t = out["totals"]
    pairs, tok, ca = t["alignment_pairs"], t["tokens_end_to_end"]["all"], t["category_accuracy"]
    g = lambda name, side: groups.get(name, {}).get(side, 0)  # noqa: E731
    here = {"pairings": f"{pairs['TP']}/{pairs['TP'] + pairs['FN']}",
            "kind of every shared error": f"{ca['same_category']}/{ca['location_matched_tokens']}",
            "annotator's errors found": f"{tok['TP']}/{tok['TP'] + tok['FN']}",
            "further reports": str(tok["FP"]),
            "granularity": str(g("granularity", "comparison_only")),
            "the other ten": f"{g('annotator omission or slip', 'comparison_only')} + "
                             f"{g('declared counting rule', 'comparison_only')}"}
    for k, v in PAPER.items():
        if here[k] != v:
            failures.append(f"paper number '{k}': paper {v}, recomputed {here[k]}")
    if sum(c["comparison_only"] for c in classes) != tok["FP"] or sum(c["annotator_only"] for c in classes) != tok["FN"]:
        failures.append("class counts do not add up to the comparison-only and annotator-only units")

    result = {"inputs": {"manifest": "encodings/n1/manifest.json", "readings": "encodings/n1/readings.json",
                         "files": {rel(ROOT / f): sha256(ROOT / f) for x in manifest["sample"]
                                   for f in (x["reference"], x["output"], x["labels"])}},
              "python": sys.version.split()[0],
              "scorer_files": scorer,
              "paper": PAPER, "recomputed": here,
              "recorded_comparison": {"file": "results/n1/summary.json", "differing_paths": differs,
                                      "label_hashes_of_the_locked_files": lock_hashes,
                                      "summary_md_identical": md_same},
              "classes": classes, "groups": groups,
              "failures": failures,
              "summary": out}
    (OUT / "n1.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "summary.md").write_text(md_summary, encoding="utf-8")
    with open(OUT / "tokens.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "system", "side", "category", "location", "human", "jner", "jner_reason",
                    "excluded_ambiguous", "provisional_class"])
        for p in per:
            for r in p["token_rows"]:
                w.writerow([p["id"], p["system"], r["side"], r["category"], r["location"], r["human"], r["jner"],
                            json.dumps(r["jner_reason"]) if r["jner_reason"] else "", r["excluded_ambiguous"],
                            r["provisional_class"]])
    with open(OUT / "alignment.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "system", "pred", "human", "jner", "agree", "ambiguous", "alt"])
        for p in per:
            for r in p["alignment_rows"]:
                w.writerow([p["id"], p["system"], r["pred"], r["human"], r["jner"], r["agree"], r["ambiguous"],
                            r["alt"] or ""])
    write_disagreements(per, items, dis, readings)
    write_md(result)

    for k, v in here.items():
        print(f"{k}: {v} (paper {PAPER[k]})")
    print(f"against results/n1/summary.json: {'identical' if not differs else f'{len(differs)} paths differ'} "
          "(label hashes aside); summary.md " + ("identical" if md_same else "differs"))
    print("checks: " + ("all passed" if not failures else "FAILED: " + "; ".join(failures)))
    sys.exit(1 if failures else 0)


# ---------------------------------------------------------------- the disagreement table

def write_disagreements(per, items, dis, readings):
    frag = {p["id"]: p["frag"] for p in per}
    rows, n = [], 0
    for p in per:          # reading order of the summary's token rows
        for r in p["token_rows"]:
            k = (p["id"], r["side"], r["category"], r["location"])
            if k not in dis:
                continue
            i = items[k]
            c = readings["classes"][i["class"]]
            by = "comparison only" if r["jner"] > r["human"] else "annotator only"
            for u in range(abs(r["jner"] - r["human"])):
                n += 1
                rows.append([n, p["id"], p["system"], frag[p["id"]], r["side"], r["category"], r["location"], by,
                             next(iter(r["jner_reason"])) if r["jner_reason"] else "", i["class"], c["name"],
                             c["group"], i["reading"]])
    with open(OUT / "disagreements.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["no", "id", "recognizer", "line", "side", "category", "location", "reported_by",
                    "comparison_reason", "class", "class_name", "group", "reading"])
        w.writerows(rows)
    L = ["# The six-output check: every disagreement", "",
         f"{len(rows)} disagreeing units between the annotator's locked labels and the comparison (JNER, scope "
         "core), recomputed by `src/repro/n1.py`; one row per unit in `disagreements.csv`. FN: a unit missing from "
         "or wrong in the output, at its reference location (`a#`; `a#|a#+1` for a barline); FP: an extra or wrong "
         "unit, at its output location (`p#`). The reading (class and text) was made after the comparison's "
         "results were shown, from the references, the line images and the outputs (`encodings/n1/readings.json`; "
         "`results/n1/report.md` §4).", "",
         "| Class | Group | Comparison only | Annotator only |", "|---|---|---:|---:|"]
    cnt = Counter((r[9], r[7]) for r in rows)
    for c, d in readings["classes"].items():
        L.append(f"| {c}. {d['name']} | {d['group']} | {cnt[(c, 'comparison only')]} | {cnt[(c, 'annotator only')]} |")
    L += [f"| total | | {sum(v for (c, b), v in cnt.items() if b == 'comparison only')} | "
          f"{sum(v for (c, b), v in cnt.items() if b == 'annotator only')} |", ""]
    for gname, gtext in readings["groups"].items():
        L += [f"- **{gname}**: {gtext}"]
    L += ["", "## The ten further reports that are not granularity, and the annotator's two", "",
          "| Units | Output | Recognizer | Side | Category | Location | Reported by | Class | Reading |",
          "|---:|---|---|---|---|---|---|---|---|"]
    seen = Counter()
    for r in rows:
        if r[9] != "1":
            seen[tuple(r[1:10])] += 1
    for key, v in seen.items():
        sid, system, line, side, cat, loc, by, why, cls = key
        reading = items[(sid, side, cat, loc)]["reading"].replace("|", "\\|")
        L.append(f"| {v} | {sid} ({line}) | {system} | {side} | {cat} | `{loc.replace('|', chr(92) + '|')}` | {by} | "
                 f"{cls} | {reading} |")
    L += ["", "## Granularity: the units of dropped notes (class 1)", "",
          "| Output | Reference note | Units the comparison lists | Count |", "|---|---|---|---:|"]
    notes = {}
    for r in rows:
        if r[9] == "1":
            notes.setdefault((r[1], r[3], r[6]), Counter())[r[5]] += 1
    for (sid, line, loc), c in notes.items():
        L.append(f"| {sid} ({line}) | `{loc}` | " + ", ".join(f"{k} {v}" for k, v in c.items())
                 + f" | {sum(c.values())} |")
    L += [f"| | | total | {sum(sum(c.values()) for c in notes.values())} |", ""]
    (OUT / "disagreements.md").write_text("\n".join(L), encoding="utf-8")


def write_md(r):
    t = r["summary"]["totals"]
    L = ["# The six-output check recomputed", "",
         "`python src/repro/n1.py`: the annotator's locked labels against the comparison (JNER v0.1, scope core) "
         "on the six recognizer outputs in `encodings/n1/`, references in `encodings/gt30/`. "
         f"Python {r['python']}; scorer `{r['summary']['jner_freeze']}` (files byte-identical to the freeze: "
         f"{sum(v['frozen'] == v['here'] for v in r['scorer_files'].values())}/{len(r['scorer_files'])}).", "",
         "| Paper | Recomputed | Same |", "|---|---|---|"]
    for k, v in r["paper"].items():
        L.append(f"| {k}: {v} | {r['recomputed'][k]} | {'yes' if r['recomputed'][k] == v else 'NO'} |")
    L += ["", "| id | recognizer | line | pairs (TP/FP/FN) | error units end to end (TP/FP/FN) | TP/FP/FN as in the "
          "paper's run |", "|---|---|---|---|---|---|"]
    for p in r["summary"]["samples"]:
        a, e = p["alignment"]["pairs"], p["tokens_end_to_end"]["all"]
        L.append(f"| {p['id']} | {p['system']} | {p['frag']} | {a['TP']}/{a['FP']}/{a['FN']} | "
                 f"{e['TP']}/{e['FP']}/{e['FN']} | {'yes' if p['frozen_counts_reproduced'] else 'NO'} |")
    u = t["under_human_alignment"]["all"]
    L += ["", f"Under the annotator's correspondence: error units TP {u['TP']}, FP {u['FP']}, FN {u['FN']}; "
          f"category agreement at shared locations {t['category_accuracy']['same_category']}/"
          f"{t['category_accuracy']['location_matched_tokens']}.", "",
          "Against the recorded results of the paper's run (`results/n1/summary.json`): "
          + ("every field identical" if not r["recorded_comparison"]["differing_paths"]
             else f"{len(r['recorded_comparison']['differing_paths'])} paths differ")
          + " apart from the label hashes (the recorded ones are those of the locked files, which held the "
          "annotator's name, and equal the manifest's: "
          + ("yes" if all(h["same"] for h in r["recorded_comparison"]["label_hashes_of_the_locked_files"]) else "NO")
          + "); the generated `summary.md` is "
          + ("identical to" if r["recorded_comparison"]["summary_md_identical"] else "different from")
          + " `results/n1/summary.md`.", "",
          "Disagreements by group (units): " + "; ".join(
              f"{g} {v['comparison_only']} comparison only, {v['annotator_only']} annotator only"
              for g, v in r["groups"].items()) + ". Every unit with its reading: `disagreements.md`, `.csv`.", "",
          "Checks: " + ("all passed." if not r["failures"] else "FAILED: " + "; ".join(r["failures"])), ""]
    (OUT / "n1.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
