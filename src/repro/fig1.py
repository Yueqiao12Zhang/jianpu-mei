"""Figure 1 (audit case T04) recomputed from its inputs: EER, JNER (scope core) and OMR-NED of the reference line
dev10-07 against a prediction (paper: "What a Western Reduction Loses", Figure 1 and its caption).

    python src/repro/fig1.py [--out build/fig1]          # needs music21 and musicdiff (requirements.txt)

Reference: encodings/gt30/dev10-07.w.json. Predictions, in encodings/fig1/:
  dev10-07.renaissance.w.json        the recognizer output compared in Figure 1, as converted to the written view
                                     (its provenance says how); scored only if the file is present
  dev10-07.no-inner-barlines.w.json  a controlled example built by hand: the reference without its five inner
                                     barlines, everything else unchanged
  (in memory) the controlled example with also its end barline, 1= and meter removed, the three things the
              recognizer output lacks besides the inner barlines

The scores use the release's scoring code unchanged: EER and JNER from score_sample(ref, pred, "core")
(src/jianpu_eval/jner/scoring.py), OMR-NED from baselines.omr_ned (the fixed conversion to music21, then musicdiff
5.2 with DecoratedNotesAndRests + Barlines). EER is computed on the prediction's written view; the paper's run used
the recognizer's own event output, which agrees with it here (results/fig1/T04_metrics.json,
W_vs_own_events_edits = 0). musicdiff's own edit list is written as well (as in the paper's audit).

Checks (exit 1 if one fails): the controlled example equals the reference apart from its inner barlines (and side,
review, provenance); the recognizer output's three scores, its unit counts by group and its five missing
boundaries equal the recorded ones in results/fig1/T04_metrics.json.

Writes only under --out: fig1.json (every score, unit count, error and edit) and fig1.md (the same as a table).
New for the release (2026-12-14); the paper's numbers were computed by the working repository's audit script.
"""

import argparse
import copy
import hashlib
import json
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from jianpu_eval.jner import baselines as BL  # noqa: E402
from jianpu_eval.jner.model import WScore  # noqa: E402
from jianpu_eval.jner.scoring import score_sample  # noqa: E402

REF = ROOT / "encodings" / "gt30" / "dev10-07.w.json"
FIG1 = ROOT / "encodings" / "fig1"
REAL = FIG1 / "dev10-07.renaissance.w.json"
CONTROL = FIG1 / "dev10-07.no-inner-barlines.w.json"
RECORDED = ROOT / "results" / "fig1" / "T04_metrics.json"
OUT = ROOT / "build" / "fig1"
PAPER = {"EER": "0/10", "JNER": "5/(27+22)", "OMR-NED": "32/40"}
FIELDS = ("kind", "digit", "octave_up", "octave_down", "accidental", "underline", "aug_dots", "dashes", "rel", "dur")
HEADER = ("start_barline", "end_barline", "tonic", "meter")


def rel(p):
    return str(Path(p).relative_to(ROOT)) if Path(p).is_absolute() else str(p)


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def differences(ref, pred):
    """What the prediction writes differently from the reference, field by field (notes in order)."""
    out = []
    if len(ref.anchors) != len(pred.anchors):
        out.append(f"notes and rests: {len(ref.anchors)} in the reference, {len(pred.anchors)} in the prediction")
    for k, (a, b) in enumerate(zip(ref.anchors, pred.anchors), 1):
        for f in FIELDS:
            x, y = getattr(a, f), getattr(b, f)
            if f == "accidental":                      # null (not output) and "none" both mean no accidental here
                x, y = (None if x in (None, "none") else x), (None if y in (None, "none") else y)
            if x != y:
                out.append(f"note {k} {f}: {x} -> {y}")
    ri, pi = ref.index(), pred.index()
    rb = {(ri[b.left], ri[b.right], b.type) for b in ref.boundaries}
    pb = {(pi[b.left], pi[b.right], b.type) for b in pred.boundaries}
    for i, j, t in sorted(rb - pb):
        out.append(f"inner barline {t} after note {i + 1}: missing")
    for i, j, t in sorted(pb - rb):
        out.append(f"inner barline {t} after note {i + 1}: extra")
    for f in HEADER:
        if getattr(ref, f) != getattr(pred, f):
            out.append(f"{f}: {getattr(ref, f)} -> {getattr(pred, f)}")
    if sorted((m.type, m.target) for m in ref.marks) != sorted((m.type, m.target) for m in pred.marks):
        out.append("marks differ")
    return out


def musicdiff_ops(ref, pred):
    """musicdiff's edit list for the same comparison as baselines.omr_ned (prediction edited into the reference)."""
    from musicdiff import DetailLevel
    from musicdiff.annotation import AnnScore
    from musicdiff.comparison import Comparison
    detail = 0
    for name in BL.OMRNED_DETAIL_NAMES:
        detail |= int(getattr(DetailLevel, name))
    ops, cost = Comparison.annotated_scores_diff(AnnScore(BL.to_music21(pred), detail),
                                                 AnnScore(BL.to_music21(ref), detail))
    return cost, [[o[0], str(o[1]) if o[1] is not None else "", str(o[2]) if o[2] is not None else "", o[3]]
                  for o in ops]


def score(ref, pred):
    c = score_sample(ref, pred, "core")
    o = BL.omr_ned(ref, pred)
    cost, ops = musicdiff_ops(ref, pred)
    assert cost == o["cost"], (cost, o["cost"])
    g = c["counts_by_group"]
    return {
        "EER": [c["eer"]["edits"], c["eer"]["n_ref"]],
        "EER_SDI": [c["eer"]["S"], c["eer"]["D"], c["eer"]["I"]],
        "JNER_core": {"errors": c["FP"] + c["FN"], "N_G": c["N_G"], "N_P": c["N_P"],
                      "TP": c["TP"], "FP": c["FP"], "FN": c["FN"]},
        "groups": {k: {kk: v[kk] for kk in ("N_G", "N_P", "TP", "FP", "FN")} for k, v in g.items()},
        "jner_errors": [{k: d.get(k) for k in ("side", "category", "value", "ref", "pred", "reason")}
                        for d in c["diffs"]],
        "OMR_NED": {"cost": o["cost"], "n_ref": o["n_ref"], "n_pred": o["n_pred"]},
        "musicdiff_ops": ops,
        "paper_form": {"EER": "{}/{}".format(c["eer"]["edits"], c["eer"]["n_ref"]),
                       "JNER": f"{c['FP'] + c['FN']}/({c['N_G']}+{c['N_P']})",
                       "OMR-NED": f"{o['cost']}/{o['n_ref'] + o['n_pred']}"},
    }


def check_control(ref_path, ctl_path):
    """The controlled example must be the reference without its inner barlines, and nothing else."""
    r = json.load(open(ref_path, encoding="utf-8"))
    c = json.load(open(ctl_path, encoding="utf-8"))
    changed = sorted(k for k in set(r) | set(c) if r.get(k) != c.get(k))
    problems = [k for k in changed if k not in ("boundaries", "side", "review", "provenance")]
    if c.get("boundaries"):
        problems.append("boundaries not empty")
    if "constructed by hand" not in json.dumps(c.get("provenance", {})):
        problems.append("provenance does not say it was constructed by hand")
    return changed, problems


def check_recorded(res):
    """The recognizer output's recomputed scores against the recorded ones (results/fig1/T04_metrics.json)."""
    t = json.load(open(RECORDED, encoding="utf-8"))
    m = t["metrics"]
    g, groups = res["groups"], m["groups"]
    pairs = [
        ("EER", res["EER"], m["EER"]),
        ("EER S/D/I", res["EER_SDI"], m["EER_SDI"]),
        ("JNER errors, N_G + N_P", [res["JNER_core"]["errors"], res["JNER_core"]["N_G"] + res["JNER_core"]["N_P"]],
         m["JNER_core"]),
        ("N_G, N_P, TP, FP, FN", [res["JNER_core"][k] for k in ("N_G", "N_P", "TP", "FP", "FN")],
         [m[k] for k in ("N_G", "N_P", "TP", "FP", "FN")]),
        ("groups", {k: [g[k][kk] for kk in ("N_G", "N_P", "TP", "FP", "FN")] for k in g},
         {k: [groups[k][kk] for kk in ("N_G", "N_P", "TP", "FP", "FN")] for k in groups}),
        ("OMR-NED cost, symbols", [res["OMR_NED"]["cost"], res["OMR_NED"]["n_ref"] + res["OMR_NED"]["n_pred"]],
         m["OMR_NED"]),
        ("missing boundaries", sorted(e["ref"] for e in res["jner_errors"] if e["category"] == "barline"),
         sorted(o["ref"] for o in t["objects"] if o["kind"] == "boundary" and o["FN"])),
    ]
    return [{"what": w, "recomputed": a, "recorded": b, "same": a == b} for w, a, b in pairs]


def main():
    global OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    OUT = ap.parse_args().out.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    ref = WScore.load(REF)
    failures = []

    preds = []
    if REAL.exists():
        preds.append(("recognizer output (Figure 1)", REAL, WScore.load(REAL)))
    ctl = WScore.load(CONTROL)
    preds.append(("controlled example: reference without its inner barlines", CONTROL, ctl))
    bare = copy.deepcopy(ctl)
    bare.end_barline = bare.tonic = bare.meter = None
    preds.append(("controlled example, also without end barline, 1= and meter (in memory)", None, bare))

    changed, problems = check_control(REF, CONTROL)
    if problems:
        failures.append(f"controlled example: {problems}")

    out = {"reference": {"file": rel(REF), "sha256": sha256(REF)},
           "versions": {"python": sys.version.split()[0], "music21": metadata.version("music21"),
                        "musicdiff": metadata.version("musicdiff")},
           "paper": PAPER,
           "controlled_example_check": {"fields_different_from_reference": changed, "problems": problems},
           "predictions": []}
    for what, path, w in preds:
        res = score(ref, w)
        entry = {"prediction": what, "file": rel(path) if path else None, "sha256": sha256(path) if path else None,
                 "differences_from_reference": differences(ref, w), **res,
                 "same_as_paper": res["paper_form"] == PAPER}
        if path == REAL:
            entry["recorded_comparison"] = check_recorded(res)
            bad = [c["what"] for c in entry["recorded_comparison"] if not c["same"]]
            if bad or not entry["same_as_paper"]:
                failures.append(f"recognizer output differs from the recorded scores: {bad or res['paper_form']}")
        out["predictions"].append(entry)
    out["failures"] = failures
    (OUT / "fig1.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    md = ["# Figure 1 recomputed", "",
          f"Reference `{rel(REF)}`; scored with the release's code (`python src/repro/fig1.py`); "
          f"music21 {out['versions']['music21']}, musicdiff {out['versions']['musicdiff']}.", "",
          "| Prediction | EER | JNER | OMR-NED | Same as the paper | Differences from the reference |",
          "|---|---|---|---|---|---|",
          f"| (paper, Figure 1) | {PAPER['EER']} | {PAPER['JNER']} | {PAPER['OMR-NED']} | | |"]
    for e in out["predictions"]:
        name = f"`{e['file']}`" if e["file"] else e["prediction"]
        pf = e["paper_form"]
        diffs = "; ".join(e["differences_from_reference"]).replace("|", "\\|")
        md.append(f"| {name} | {pf['EER']} | {pf['JNER']} | {pf['OMR-NED']} | "
                  f"{'yes' if e['same_as_paper'] else 'no'} | {diffs} |")
    md.append("")
    first = out["predictions"][0]
    same = all(e[k] == first[k] for e in out["predictions"] for k in ("jner_errors", "groups", "musicdiff_ops"))
    for e in (out["predictions"][:1] if same else out["predictions"]):
        md += [("Every prediction above has the same JNER errors, unit counts and musicdiff edits:" if same
                else f"{e['prediction']}:"), "",
               "- JNER errors: " + "; ".join(f"{d['side']} {d['category']} `{d['value']}` at {d['ref'] or d['pred']}"
                                             for d in e["jner_errors"]),
               "- JNER units by group (reference / prediction): " + ", ".join(
                   f"{k} {v['N_G']}/{v['N_P']}" for k, v in e["groups"].items()),
               "- musicdiff edits, OMR-NED cost {} over {} + {} symbols (`insbar`: a reference measure inserted, "
               "`notedel`: a predicted note deleted): ".format(e["OMR_NED"]["cost"], e["OMR_NED"]["n_ref"],
                                                               e["OMR_NED"]["n_pred"])
               + "; ".join(f"{op} {a or b} ({c})" for op, a, b, c in e["musicdiff_ops"]), ""]
    if REAL.exists():
        rc = out["predictions"][0]["recorded_comparison"]
        md += ["Recognizer output against the recorded scores (`results/fig1/T04_metrics.json`): "
               + ("all equal" if all(c["same"] for c in rc) else "DIFFER: " + ", ".join(c["what"] for c in rc
                                                                                    if not c["same"])) + ".", ""]
    else:
        md += [f"`{rel(REAL)}` is not present: the recognizer output was not scored.", ""]
    md += ["Checks: " + ("all passed." if not failures else "FAILED: " + "; ".join(failures)), ""]
    (OUT / "fig1.md").write_text("\n".join(md), encoding="utf-8")

    for e in out["predictions"]:
        pf = e["paper_form"]
        print(f"{e['prediction']}: EER {pf['EER']}, JNER {pf['JNER']}, OMR-NED {pf['OMR-NED']}"
              f" ({'same as the paper' if e['same_as_paper'] else 'differs from the paper'})")
    print("checks: " + ("all passed" if not failures else "FAILED: " + "; ".join(failures)))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
