"""Check every number in the paper against the files of this release.

    python src/repro/paper_numbers.py            # reads results/ and encodings/; exit 1 if any number differs
    python src/repro/paper_numbers.py --build    # the same, but reads the freshly reproduced build/ outputs
                                                 # (build/roundtrip, build/profile_check, build/dizi_case,
                                                 # build/verovio, build/fig1, build/verovio_annot_score,
                                                 # build/n1)
                                                 # where they exist

PAPER_NUMBERS.md says where each number comes from and which command reproduces it.
"""

import csv
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results"
MEI = "{http://www.music-encoding.org/ns/mei}"
rows, bad = [], []


def src(name):
    """results/<name>, or build/<name> with --build when it exists."""
    if "--build" in sys.argv and (ROOT / "build" / name).exists():
        return ROOT / "build" / name
    return RES / name


def src_file(build_dir, name):
    """results/<name> (a single file), or build/<build_dir>/<name> with --build when it exists."""
    if "--build" in sys.argv and (ROOT / "build" / build_dir / name).exists():
        return ROOT / "build" / build_dir / name
    return RES / name


def check(where, paper, value, source):
    ok = str(paper) == str(value)
    rows.append((where, str(paper), str(value), "ok" if ok else "DIFFERS", source))
    if not ok:
        bad.append(where)


def main():
    # Figure 1: audit case T04 (reference dev10-07 against one recognizer's output), recomputed by
    # src/repro/fig1.py from encodings/fig1/ when the output is there; otherwise the recorded scores
    recorded = json.load(open(RES / "fig1/T04_metrics.json", encoding="utf-8"))
    fig1 = json.load(open(src("fig1") / "fig1.json", encoding="utf-8"))
    by_file = {p["file"]: p for p in fig1["predictions"]}
    real = by_file.get("encodings/fig1/dev10-07.renaissance.w.json")
    f = f"{src('fig1').relative_to(ROOT)}/fig1.json"
    if real:
        e, j, o, g = real["EER"], real["JNER_core"], real["OMR_NED"], real["groups"]
        t = {"EER": e, "FP": j["FP"], "FN": j["FN"], "N_G": j["N_G"], "N_P": j["N_P"],
             "OMR_NED": [o["cost"], o["n_ref"] + o["n_pred"]], "groups": g}
        f += " (recognizer output, recomputed)"
    else:
        t = recorded["metrics"]
        f = "results/fig1/T04_metrics.json (recorded)"
    check("Fig. 1 EER", "0/10", "{}/{}".format(*t["EER"]), f)
    check("Fig. 1 JNER", "5/(27+22)", f"{t['FP'] + t['FN']}/({t['N_G']}+{t['N_P']})", f)
    check("Fig. 1 OMR-NED", "32/40", "{}/{}".format(*t["OMR_NED"]), f)
    g = t["groups"]
    check("Fig. 1: 27 = digits + octave dots + dashes + inner barlines", "27 = 10 + 10 + 2 + 5",
          f"{t['N_G']} = {g['digit']['N_G']} + {g['octave']['N_G']} + {g['rhythm']['N_G']} + {g['boundary']['N_G']}", f)
    if real:
        check("Fig. 1: recomputed scores equal the recorded ones", "all equal",
              "all equal" if all(c["same"] for c in real["recorded_comparison"]) else "differ",
              f"{src('fig1').relative_to(ROOT)}/fig1.json vs results/fig1/T04_metrics.json")
    ctl = by_file["encodings/fig1/dev10-07.no-inner-barlines.w.json"]
    check("Fig. 1 controlled example (reference without its 5 inner barlines): EER, JNER, OMR-NED",
          "0/10, 5/(27+22), 32/40", ", ".join(ctl["paper_form"][k] for k in ("EER", "JNER", "OMR-NED")),
          f"{src('fig1').relative_to(ROOT)}/fig1.json")

    # N1: the six recognizer outputs against the annotator's locked labels, recomputed by src/repro/n1.py from
    # encodings/n1/ and encodings/gt30/ (n1.json: the recomputed summary, its comparison with the recorded
    # results/n1/summary.json, and the disagreements counted by the classes of encodings/n1/readings.json)
    r1 = json.load(open(src("n1") / "n1.json", encoding="utf-8"))
    n1 = r1["summary"]
    f = f"{src('n1').relative_to(ROOT)}/n1.json"
    p = n1["totals"]["alignment_pairs"]
    check("N1 note correspondence", "81/83", f"{p['TP']}/{p['TP'] + p['FN']}", f)
    tk = n1["totals"]["tokens_end_to_end"]["all"]
    check("N1 annotator's errors found", "60/62", f"{tk['TP']}/{tk['TP'] + tk['FN']}", f)
    check("N1 further reports (JNER only)", "57", tk["FP"], f)
    ca = n1["totals"]["category_accuracy"]
    check("N1 'the kind of every shared error'", "61/61", f"{ca['same_category']}/{ca['location_matched_tokens']}", f)
    g1 = r1["groups"]
    check("N1 units of dropped notes (granularity)", "47", g1["granularity"]["comparison_only"],
          f + " (classes of encodings/n1/readings.json)")
    check("N1 'the other ten': omissions or slips + declared rules", "8 + 2",
          f"{g1['annotator omission or slip']['comparison_only']} + {g1['declared counting rule']['comparison_only']}",
          f + " (classes of encodings/n1/readings.json)")
    rc = r1["recorded_comparison"]
    same = (not rc["differing_paths"] and rc["summary_md_identical"]
            and all(h["same"] for h in rc["label_hashes_of_the_locked_files"]))
    check("N1: n1.py checks; recomputed summary equals the recorded one", "passed; equal",
          f"{'passed' if not r1['failures'] else 'FAILED'}; {'equal' if same else 'differ'}",
          f + " vs results/n1/summary.json")

    # Dizi: 91 technique annotations in 15 excerpts (from the inputs themselves)
    enc = ROOT / "encodings" / "dizi15"
    kinds = Counter()
    for w in sorted(enc.glob("*.w.json")):
        kinds["mark"] += len(json.load(open(w, encoding="utf-8"))["marks"])
        c = w.with_name(w.name.replace(".w.json", ".case.json"))
        if c.exists():
            kinds.update(r["kind"] for r in json.load(open(c, encoding="utf-8"))["relations"])
    f = "encodings/dizi15/*.w.json, *.case.json"
    check("Dizi excerpts", "15", len(list(enc.glob("*.w.json"))), f)
    check("Dizi 91 = one note + spans + grace groups + between notes", "91 = 50 + 23 + 7 + 11",
          f"{sum(kinds.values())} = {kinds['mark']} + {kinds['scope']} + {kinds['grace']} + {kinds['gap']}", f)
    inv = list(csv.DictReader(open(src("dizi_case") / "inventory_types.csv", encoding="utf-8")))
    names = {r["type"] for r in inv}
    in_vocab = {r["type"] for r in inv if r["in_vocabulary"] == "True"}
    f = f"{src('dizi_case').relative_to(ROOT)}/inventory_types.csv"
    check("Dizi: kaoji legend covers 19 of 25 sign types", "19/25", f"{len(in_vocab)}/{len(names)}", f)
    check("(pairs, recording kind × type, as in the case-study report)", "20/26",
          f"{sum(r['in_vocabulary'] == 'True' for r in inv)}/{len(inv)}", f)
    native, annot = Counter(), 0
    for m in sorted(enc.glob("*.mei")):
        for e in ET.parse(m).getroot().iter():
            tag = e.tag.replace(MEI, "")
            toks = (e.get("type") or "").split()
            if tag in ("slur", "tie", "breath", "graceGrp", "trill", "mordent", "artic", "fermata"):
                native[tag] += 1
            elif tag == "annot" and any(x.startswith(("jp.mark.", "jp.scope.")) for x in toks):
                annot += 1
    check("Dizi annotations as MEI elements / as annot", "37/54", f"{sum(native.values())}/{annot}",
          "encodings/dizi15/*.mei (" + ", ".join(f"{k} {v}" for k, v in sorted(native.items())) + ")")

    # 247 controlled technique errors
    pert = [r for r in csv.DictReader(open(src("dizi_case") / "perturbations.csv", encoding="utf-8"))
            if r["family"] != "core_digit"]
    f = f"{src('dizi_case').relative_to(ROOT)}/perturbations.csv"
    single = [r for r in pert if r["family"].startswith("mark_")]
    multi = [r for r in pert if not r["family"].startswith("mark_")]
    check("Technique errors = single-note + spans/grace/breaths", "247 = 142 + 105",
          f"{len(pert)} = {len(single)} + {len(multi)}", f)
    seen = lambda r, k: float(r[k]) > 0  # noqa: E731
    check("Note comparison (JNER core / EER) catches", "0 of 247",
          f"{sum(seen(r, 'jner_core_edits') or seen(r, 'eer_edits') for r in pert)} of {len(pert)}", f)
    check("Converted comparison (OMR-NED) catches ('almost all' missed)", "6 of 247",
          f"{sum(seen(r, 'omr_ned_cost') for r in pert)} of {len(pert)}", f)
    check("Technique signs note by note: single-note / others caught", "142 / 0",
          f"{sum(seen(r, 'jner_dizi_edits') for r in single)} / {sum(seen(r, 'jner_dizi_edits') for r in multi)}", f)
    rel = [k for k in pert[0] if k.startswith("rel_")]
    check("Type + encoded target or endpoints catches", "247",
          sum(seen(r, "joint_fp_fn") or any(seen(r, k) for k in rel) for r in pert), f)

    # Round trip
    rt = json.load(open(src("roundtrip") / "summary.json", encoding="utf-8"))["by_group"]
    f = f"{src('roundtrip').relative_to(ROOT)}/summary.json"
    for g, n in (("dizi", 15), ("gt30", 30)):
        b = rt[g]
        check(f"Round trip {g}: files passing RNG + MEI Schematron (0 warnings)", f"{n}/{n}",
              f"{min(b['rng_pass'], b['subset_pass'], b['full_pass'])}/{b['files']}", f)
        check(f"Round trip {g}: undeclared differences", "0", len(b["DIFF"]), f)
    check("Round trip dizi: declared losses (paper: boxes; relative pitches without 1=)",
          "bbox, grace bbox, rel not written",
          ", ".join(sorted(k.split(" (")[0].replace("bbox rounded outward to integer pixels", "bbox")
                           .replace("grace bbox", "grace bbox").replace("rel not written", "rel not written")
                           for k in rt["dizi"]["declared"])), f)
    check("Round trip gt30: declared losses (paper: 'So did the 30')", "bbox, src not carried",
          ", ".join(sorted(k.replace("bbox rounded outward to integer pixels", "bbox") for k in rt["gt30"]["declared"])),
          f + " — gt30 has no rel loss but loses src tokens; see PAPER_NUMBERS.md")
    check("Files in the round trip", "45", rt["dizi"]["files"] + rt["gt30"]["files"], f)

    # Verovio
    v = json.load(open(src("verovio") / "summary.json", encoding="utf-8"))
    f = f"{src('verovio').relative_to(ROOT)}/summary.json"
    check("Verovio version", "6.4.1", v["verovio"].split("-")[0], f)
    s = [v["sets"][f"C1_default/{k}"] for k in ("dizi15", "gt30")]
    check("Verovio: files loaded without a log line", "45", sum(x["loaded"] for x in s) - sum(x["files_with_log"] for x in s), f)
    check("Verovio: export read back with every value", "45", sum(x["reader_ok"] for x in s), f)

    # Verovio and the 54 technique annots: "appear at most as generic range markers"
    va = json.load(open(src_file("verovio_annot_score", "verovio_annot_score.json"), encoding="utf-8"))["summary"]
    b = va["by_variant_and_kind"]
    f = str(src_file("verovio_annot_score", "verovio_annot_score.json").relative_to(ROOT))
    check("Verovio, annots as encoded: technique annots drawn (of all)", "0/54",
          f"{sum(x['drawn'] for k, x in b.items() if k.startswith('orig/'))}/{va['technique_annots']}", f)
    check("Verovio, annots typed score: spans drawn as a box; single-note annots drawn; glyph or text",
          "7/7 polygon, rect; 0/47; 0",
          f"{b['score/startid+endid']['drawn']}/{b['score/startid+endid']['annots']} "
          f"{', '.join(b['score/startid+endid']['drawn_elements'])}; "
          f"{b['score/plist']['drawn']}/{b['score/plist']['annots']}; "
          f"{sum(x['glyph_or_text'] for x in b.values())}", f)

    # Profile Schematron (task A)
    pc = json.load(open(src("profile_check") / "results.json", encoding="utf-8"))["groups"]
    f = f"{src('profile_check').relative_to(ROOT)}/results.json"
    n = sum(b["files"] for b in pc.values())
    check("Profile Schematron: files passing all four layers", f"{n}/{n}", f"{sum(b['pass_all'] for b in pc.values())}/{n}", f)
    check("Profile Schematron: errors + warnings", "0", sum(b[f"{k}_{e}"] for b in pc.values()
                                                          for k in ("rng", "sch_subset", "sch_full", "sch_profile")
                                                          for e in ("errors", "warnings")), f)

    w = [max(len(r[i]) for r in rows) for i in range(4)]
    for r in rows:
        print(f"{r[3]:8} {r[0]:<{w[0]}}  paper {r[1]:<{w[1]}}  here {r[2]:<{w[2]}}  [{r[4]}]")
    print(f"\n{len(rows) - len(bad)}/{len(rows)} numbers agree" + (f"; differ: {bad}" if bad else ""))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
