"""Dizi case study: inventory of the 15 annotated dizi excerpts and the 248 controlled technique errors, scored by
every metric (paper: "What Dizi Technique Signs Require" and "Why Encode Relations Explicitly?").

    python src/repro/case_study.py [--out build/dizi_case]        # needs music21 and musicdiff (requirements.txt)

Release copy of the case-study script used for the paper (experiments/dizi_case_v01/src/case_study.py in the
working repository). Changed: only where it reads its inputs (encodings/dizi15/<book>_<page>.w.json, .case.json
and .source.json instead of the annotation folders; the excerpt ids stay <book>/<page>), the vocabulary (encodings/legend/
dizi_marks.json), the scorer paths it hashes (src/...) and the output folder (--out). Writes only under --out.
"""

import copy
import csv
import hashlib
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "mei"))
from jianpu_eval.jner import baselines as BL  # noqa: E402
from jianpu_eval.jner.adapters import CAPS  # noqa: E402
from jianpu_eval.jner.mei import from_mei, to_mei, validate_case  # noqa: E402
from jianpu_eval.jner.model import CATEGORIES, WScore, validate  # noqa: E402
import jianpu_eval.jner.scoring as S  # noqa: E402
from jianpu_eval.jner.scoring import ANCHOR_CATS, anchor_tokens, score_sample  # noqa: E402

ANN = ROOT / "encodings" / "dizi15"
VOCAB = ROOT / "encodings" / "legend" / "dizi_marks.json"
OUT = ROOT / "build" / "dizi_case"
SCORER_FILES = ["src/jianpu_eval/jner/scoring.py", "src/jianpu_eval/jner/align.py", "src/jianpu_eval/jner/model.py",
                "src/jianpu_eval/jner/baselines.py", "src/jianpu_eval/score.py", "src/jianpu_eval/jner/mei.py"]

CORE = list(ANCHOR_CATS) + ["barline"]
V01_MARKS = tuple(c[len("mark:"):] for c in CATEGORIES if c.startswith("mark:"))      # trill, fermata, staccato
CONFUSE = {"上历音": "下历音", "下历音": "上历音", "上滑音": "下滑音", "下滑音": "上滑音", "打音": "叠音", "叠音": "打音",
           "单吐": "双吐", "双吐": "单吐", "吐音": "单吐", "T": "K", "K": "T", "上揉音": "下揉音", "下揉音": "上揉音",
           "单倚音": "复倚音", "复倚音": "单倚音", "slur": "tie", "tie": "slur", "cresc": "decresc", "decresc": "cresc",
           "trill": "prall", "prall": "trill", "accent": "staccato", "staccato": "accent",
           "p": "pp", "pp": "p", "mp": "mf", "mf": "mp", "f": "ff", "ff": "f"}
FAMILIES = ["mark_drop", "mark_retarget", "mark_confuse", "scope_end_shift", "scope_confuse", "scope_drop",
            "grace_retarget", "grace_digit", "grace_drop", "gap_shift", "gap_drop", "core_digit"]
MAJOR = [0, 2, 4, 5, 7, 9, 11]
ALT = {"sharp": 1, "flat": -1, "natural": 0, "double-sharp": 2, "double-flat": -2}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ inputs

def derive(w):
    """The review tool's default content rule (review_tool.html deriveContent), in memory. Returns True when the
    reference had no derived content and it was filled in here; a reference that has some is left as it is."""
    if any(a.rel is not None or a.dur is not None for a in w.anchors):
        return False
    bars, carry = {b.left for b in w.boundaries}, {}
    for a in w.anchors:
        if a.digit is not None:
            u, k, ds = a.underline or 0, a.aug_dots or 0, a.dashes or 0
            a.dur = Fraction(1, 2 ** u) * (1 if k == 0 else Fraction(3, 2) if k == 1 else Fraction(7, 4)) + ds
            if a.digit == 0:
                a.rel = None
            else:
                octv = (a.octave_up or 0) - (a.octave_down or 0)
                if a.accidental in ALT:
                    carry[(a.digit, octv)] = ALT[a.accidental]
                a.rel = 12 * octv + MAJOR[a.digit - 1] + carry.get((a.digit, octv), 0)
        if a.id in bars:
            carry = {}
    return True


def load_excerpts():
    out, pending = [], []
    for gt in sorted(ANN.glob("*_p*.w.json")):
        name = gt.name[: -len(".w.json")]
        ex_id = name.replace("_", "/", 1)
        w = WScore.load(gt)
        cp = gt.with_name(f"{name}.case.json")
        case = json.load(open(cp, encoding="utf-8")) if cp.exists() else {"relations": []}
        sp = gt.with_name(f"{name}.source.json")
        src = json.load(open(sp, encoding="utf-8")) if sp.exists() else {}
        status = w.review.get("status")
        errs = validate(w) + validate_case(case, w)
        row = {"id": ex_id, "status": status, "errors": errs, "disputes": [x.get("text") for x in w.review.get("disputes", [])],
               "files": {p.name: sha(p) for p in (gt, cp) if p.exists()}}
        if status != "checked" or errs:
            pending.append(row)
            continue
        derived = derive(w)
        out.append({**row, "w": w, "case": case, "source": src, "derived": derived})
    return out, pending


def vocabulary():
    """type -> how the vocabulary records it; a scope type with also_mark may also be a mark (D22)."""
    d = json.load(open(VOCAB, encoding="utf-8"))
    return {t["type"]: t["record_as"] + ("|mark" if t.get("also_mark") else "") for r in d["rows"] for t in r["types"]}


# ------------------------------------------------------------------ part A: inventory

def core_units(w):
    c = Counter()
    for a in w.anchors:
        for (cat, _), k in anchor_tokens(a, set(CORE)).items():
            c[cat] += k
    c["barline"] += len(w.boundaries)
    return c


def techniques(w, case):
    """(recorded as, type) for every technique object: W marks, then case relations."""
    return [("mark", m.type) for m in w.marks] + [(r["kind"], r["type"]) for r in case.get("relations", [])]


def adapter_output(rec, t):
    if rec != "mark" or t not in V01_MARKS:
        return "none"
    return ", ".join(s for s, caps in CAPS.items() if caps.get("mark:" + t) != "unsupported") or "none"


# ------------------------------------------------------------------ part B: controlled errors

def clone(w, case):
    p = copy.deepcopy(w)
    p.side = "prediction"
    return p, copy.deepcopy(case)


def main_of(case, gid):
    """Main anchor of a grace note id (or the id itself)."""
    for r in case.get("relations", []):
        if r["kind"] == "grace" and any(n["id"] == gid for n in r["notes"]):
            return r["target"]
    return gid


def has_bar_after(w, aid):
    k = w.index()[aid]
    return any(b.left == aid for b in w.boundaries) if k + 1 < len(w.anchors) else w.end_barline is not None


def perturbations(w, case):
    """Yield (family, object id, detail, prediction W, prediction case) or (family, object id, skip reason)."""
    ids = [a.id for a in w.anchors]
    notes = [a.id for a in w.anchors if a.kind == "note"]
    rels = case.get("relations", [])
    for k, m in enumerate(w.marks):
        p, pc = clone(w, case)
        del p.marks[k]
        yield "mark_drop", m.id, f"{m.type}@{m.target} deleted", p, pc
        if len(notes) < 2 or m.target not in notes:
            yield "mark_retarget", m.id, "fewer than two notes" if len(notes) < 2 else "target is not a note"
        else:
            i = notes.index(m.target)
            new = notes[i + 1] if i + 1 < len(notes) else notes[i - 1]
            p, pc = clone(w, case)
            p.marks[k].target = new
            yield "mark_retarget", m.id, f"{m.type}@{m.target} -> @{new}", p, pc
        if m.type not in CONFUSE:
            yield "mark_confuse", m.id, f"no counterpart for {m.type}"
        else:
            p, pc = clone(w, case)
            p.marks[k].type = CONFUSE[m.type]
            yield "mark_confuse", m.id, f"{m.type} -> {CONFUSE[m.type]}@{m.target}", p, pc
    for k, r in enumerate(rels):
        rid, kind = r["id"], r["kind"]
        if kind == "scope":
            p, pc = clone(w, case)
            s = pc["relations"][k]
            if s["end"] in ids and ids.index(s["end"]) + 1 < len(ids):
                s["end"] = ids[ids.index(s["end"]) + 1]
            elif s["start"] in ids and ids.index(s["start"]) > 0:
                s["start"] = ids[ids.index(s["start"]) - 1]
            else:
                s = None
            if s is None or validate_case(pc, p):
                yield "scope_end_shift", rid, "no anchor to move an endpoint to" if s is None else "invalid after the move"
            else:
                yield "scope_end_shift", rid, f"{r['type']} {r['start']}..{r['end']} -> {s['start']}..{s['end']}", p, pc
            if r["type"] in CONFUSE:
                p, pc = clone(w, case)
                pc["relations"][k]["type"] = CONFUSE[r["type"]]
                yield "scope_confuse", rid, f"{r['type']} -> {CONFUSE[r['type']]}", p, pc
            else:
                yield "scope_confuse", rid, f"no counterpart for {r['type']}"
            p, pc = clone(w, case)
            del pc["relations"][k]
            yield "scope_drop", rid, f"{r['type']} {r['start']}..{r['end']} deleted", p, pc
        elif kind == "grace":
            i = notes.index(r["target"])
            order = [i + 1, i - 1] if r["side"] == "before" else [i - 1, i + 1]
            new = next((notes[j] for j in order if 0 <= j < len(notes)), None)
            p, pc = clone(w, case)
            if new is not None:
                pc["relations"][k]["target"] = new
            if new is None or validate_case(pc, p):
                yield "grace_retarget", rid, "no neighbouring note" if new is None else "invalid after the move"
            else:
                yield "grace_retarget", rid, f"{r['type']} ({r['side']}) {r['target']} -> {new}", p, pc
            p, pc = clone(w, case)
            g = pc["relations"][k]["notes"][0]
            if g.get("digit") is None:
                yield "grace_digit", rid, "first grace digit unknown"
            else:
                old, g["digit"] = g["digit"], g["digit"] % 7 + 1
                yield "grace_digit", rid, f"grace {g['id']} {old} -> {g['digit']}", p, pc
            p, pc = clone(w, case)
            gone = {n["id"] for n in pc["relations"][k]["notes"]}
            del pc["relations"][k]
            if any(x.get("start") in gone or x.get("end") in gone or x.get("after") in gone for x in pc["relations"]):
                # a scope or gap that names a grace note goes with it: the prediction cannot point at a note it lacks
                pc["relations"] = [x for x in pc["relations"]
                                   if not (x.get("start") in gone or x.get("end") in gone or x.get("after") in gone)]
            yield "grace_drop", rid, f"{r['type']} on {r['target']} deleted ({len(gone)} notes)", p, pc
        elif kind == "gap":
            main = main_of(case, r["after"])
            j = ids.index(main)
            new = ids[j - 1] if j > 0 else ids[j + 1] if j + 1 < len(ids) else None
            p, pc = clone(w, case)
            if new is not None:
                g = pc["relations"][k]
                g["after"] = new
                g["bar"] = (r.get("bar") or "before") if has_bar_after(p, new) else None
            if new is None or validate_case(pc, p):
                yield "gap_shift", rid, "only one anchor" if new is None else "invalid after the move"
            else:
                yield "gap_shift", rid, f"{r['type']} after {r['after']} -> after {new}", p, pc
            p, pc = clone(w, case)
            del pc["relations"][k]
            yield "gap_drop", rid, f"{r['type']} after {r['after']} deleted", p, pc
    if notes:
        p, pc = clone(w, case)
        a = p.anchors[ids.index(notes[0])]
        old = a.digit
        a.digit = old % 7 + 1
        if a.rel is not None:
            a.rel += MAJOR[a.digit - 1] - MAJOR[old - 1]
        yield "core_digit", a.id, f"{old} -> {a.digit}", p, pc


# ------------------------------------------------------------------ metrics

def relation_tuples(case, mapping):
    """Counter of relation tuples, anchors mapped into the reference's id space (unpaired ids map to themselves
    with a marker, so they never match)."""
    rels = case.get("relations", [])
    m = lambda aid: mapping.get(aid, ("unpaired", aid))  # noqa: E731
    gaddr = {}
    for r in rels:
        if r["kind"] == "grace":
            for i, n in enumerate(r["notes"]):
                gaddr[n["id"]] = ("grace", m(r["target"]), r["side"], i)
    M = lambda aid: gaddr.get(aid, m(aid))  # noqa: E731
    out = Counter()
    for r in rels:
        k = r["kind"]
        if k == "scope":
            out[(k, r["type"], M(r["start"]), M(r["end"]))] += 1
        elif k == "grace":
            notes = tuple((n.get("digit"), n.get("octave_up"), n.get("octave_down"), n.get("accidental"),
                           n.get("underline")) for n in r["notes"])
            out[(k, r["type"], r["side"], m(r["target"]), notes)] += 1
        elif k == "gap":
            out[(k, r["type"], M(r["after"]), r.get("bar"))] += 1
        elif k == "attachment":
            out[(k, r["type"], frozenset(m(c) for c in r.get("candidates", [])))] += 1
    return out


def prf(g, p):
    tp = sum((g & p).values())
    return {"TP": tp, "FP": sum(p.values()) - tp, "FN": sum(g.values()) - tp}


def f1(c):
    d = 2 * c["TP"] + c["FP"] + c["FN"]
    return Fraction(2 * c["TP"], d) if d else None


def metrics(ref, rcase, pred, pcase, dizi_scope):
    core = score_sample(ref, pred, "core")
    dz = score_sample(ref, pred, dizi_scope)
    pairs = {pred.anchors[j].id: ref.anchors[i].id for op, i, j in dz["alignment"]["ops"] if op == "pair"}
    rel_g = relation_tuples(rcase, {a.id: a.id for a in ref.anchors})
    rel_p = relation_tuples(pcase, pairs)
    by_kind = {}
    for kind in ("scope", "grace", "gap", "attachment"):
        by_kind[kind] = prf(Counter({t: n for t, n in rel_g.items() if t[0] == kind}),
                            Counter({t: n for t, n in rel_p.items() if t[0] == kind}))
    on = BL.omr_ned(ref, pred)
    cats = dizi_scope["categories"]
    rt, pt = BL.written_tokens(ref, cats), BL.written_tokens(pred, cats)
    return {
        "jner_core": core["JNER"], "jner_core_edits": core["FP"] + core["FN"],
        "jner_dizi": dz["JNER"], "jner_dizi_edits": dz["FP"] + dz["FN"],
        "ser_dizi": BL.ser(rt, pt), "ser_dizi_edits": BL.levenshtein(rt, pt),
        "omr_ned": on["omr_ned"], "omr_ned_cost": on["cost"],
        "eer_edits": core["eer"]["edits"],
        "presence": prf(Counter(m.type for m in ref.marks), Counter(m.type for m in pred.marks)),
        "joint": {k: dz["mark_joint"][k] for k in ("TP", "FP", "FN")} if dz["mark_joint"] else {"TP": 0, "FP": 0, "FN": 0},
        "relations": by_kind,
        "ambiguous_alignment": dz["alignment"]["ambiguous_full"],
    }


# ------------------------------------------------------------------ part C: MEI profile

EXPECTED_LOSS = ("anchor.bbox", "anchor.src", "anchor.note", "mark.src", "mark.note", "case.basis", "case.grace.bbox")


def mei_check(w, case):
    """Write the excerpt with the MEI profile in a temporary directory, validate it and read it back (as the review
    tool's 保存并检查 MEI does, without writing into the annotation folder). Declared losses: the fields of
    EXPECTED_LOSS (bbox rounding, src/note/basis) and derived rel/dur the writer leaves out with a warning."""
    from roundtrip import compare
    from validate import validate as validate_mei
    text, warn = to_mei(w, case)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "x.mei"
        f.write_text(text, encoding="utf-8")
        v = validate_mei(f)
    back, case_back, _ = from_mei(text)
    lost = {m.groups() for m in (re.match(r"(\S+): (rel|dur) .*; lost$", x) for x in warn) if m}
    declared, diffs = Counter(), []
    for fld, item, a, b in compare(w, back, case, case_back):
        if a == b or (a in (None, "", []) and b in (None, "", [])):   # 0 is a value, not "nothing"
            continue
        if fld in EXPECTED_LOSS:
            declared[fld] += 1
        elif fld in ("anchor.rel", "anchor.dur") and (item, fld[len("anchor."):]) in lost and b is None:
            declared[fld + " (not written)"] += 1
        else:
            diffs.append(f"{fld} {item}: {a!r} -> {b!r}")
    return {"rng_ok": not v["rng"], "schematron_subset_ok": not v["sch_subset"], "diffs": diffs,
            "declared_losses": dict(declared)}


# ------------------------------------------------------------------ main

def fmt(x):
    if x is None:
        return "—"
    if isinstance(x, Fraction):
        return f"{float(x):.3f}"
    return str(x)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    excerpts, pending = load_excerpts()
    vocab = vocabulary()
    seen_marks = {m.type for e in excerpts for m in e["w"].marks}
    mark_types = sorted({t for t, rec in vocab.items() if "mark" in rec.split("|")} | seen_marks
                        | {CONFUSE[t] for t in seen_marks if t in CONFUSE})
    dizi_scope = {"name": "core+dizi (exploratory)", "categories": CORE + [f"mark:{t}" for t in mark_types],
                  "barline_typed": True}
    # the frozen totals() looks every category up in its group table, which knows only the v0.1 categories: add
    # the exploratory mark categories, all in group "mark", in memory (the scorer's files are not changed)
    S.GROUPS = {**S.GROUPS, **{c: "mark" for c in dizi_scope["categories"] if c.startswith("mark:")}}

    json.dump({"excerpts": {e["id"]: e["files"] for e in excerpts}, "pending": pending,
               "vocabulary": sha(VOCAB), "scorer": {f: sha(ROOT / f) for f in SCORER_FILES},
               "dizi_scope": dizi_scope, "derived_in_memory": [e["id"] for e in excerpts if e["derived"]]},
              open(OUT / "inputs.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # part A
    types = defaultdict(lambda: {"n": 0, "excerpts": set()})
    with open(OUT / "inventory_excerpts.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["excerpt", "technique_hint", "notes", "rests", "core_units", *CORE, "w_marks", "scopes", "graces",
                     "gaps", "attachments", "derived_content_in_memory"])
        for e in excerpts:
            w, case = e["w"], e["case"]
            cu = core_units(w)
            kinds = Counter(r["kind"] for r in case.get("relations", []))
            wr.writerow([e["id"], e["source"].get("technique_hint", ""), sum(a.kind == "note" for a in w.anchors),
                         sum(a.kind == "rest" for a in w.anchors), sum(cu.values()), *[cu[c] for c in CORE],
                         len(w.marks), kinds["scope"], kinds["grace"], kinds["gap"], kinds["attachment"], e["derived"]])
            for key in techniques(w, case):
                types[key]["n"] += 1
                types[key]["excerpts"].add(e["id"])
    with open(OUT / "inventory_types.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["recorded_as", "type", "count", "excerpts", "in_vocabulary", "vocabulary_record_as",
                     "same_record", "scored_by_jner_v01", "kept_by_omrned_conversion", "adapter_output"])
        for (rec, t), v in sorted(types.items(), key=lambda kv: (kv[0][0], -kv[1]["n"], kv[0][1])):
            vr = vocab.get(t)
            v01 = rec == "mark" and t in V01_MARKS
            wr.writerow([rec, t, v["n"], " ".join(sorted(v["excerpts"])), vr is not None, vr or "",
                         vr is not None and rec in vr.split("|"),
                         v01, v01, adapter_output(rec, t)])

    # part B
    rows, skips = [], []
    for e in excerpts:
        w, case = e["w"], e["case"]
        base = metrics(w, case, *clone(w, case), dizi_scope)
        assert base["jner_dizi_edits"] == 0 and base["ser_dizi_edits"] == 0 and base["omr_ned_cost"] == 0, e["id"]
        assert all(v["FP"] == v["FN"] == 0 for v in base["relations"].values()), e["id"]
        for item in perturbations(w, case):
            if len(item) == 3:
                skips.append({"excerpt": e["id"], "family": item[0], "object": item[1], "reason": item[2]})
                continue
            fam, obj, detail, p, pc = item
            assert not validate(p) and not validate_case(pc, p), (e["id"], fam, obj)
            m = metrics(w, case, p, pc, dizi_scope)
            rel = {k: v for k, v in m["relations"].items()}
            rows.append({"excerpt": e["id"], "family": fam, "object": obj, "detail": detail,
                         "jner_core": m["jner_core"], "jner_core_edits": m["jner_core_edits"],
                         "jner_dizi": m["jner_dizi"], "jner_dizi_edits": m["jner_dizi_edits"],
                         "ser_dizi": m["ser_dizi"], "ser_dizi_edits": m["ser_dizi_edits"],
                         "omr_ned": m["omr_ned"], "omr_ned_cost": m["omr_ned_cost"], "eer_edits": m["eer_edits"],
                         "presence_fp_fn": m["presence"]["FP"] + m["presence"]["FN"],
                         "joint_fp_fn": m["joint"]["FP"] + m["joint"]["FN"],
                         **{f"rel_{k}_fp_fn": v["FP"] + v["FN"] for k, v in rel.items()},
                         "ambiguous_alignment": m["ambiguous_alignment"]})
    cols = list(rows[0].keys())
    with open(OUT / "perturbations.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        for r in rows:
            wr.writerow({k: fmt(v) if isinstance(v, Fraction) else v for k, v in r.items()})
    with open(OUT / "skipped.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=["excerpt", "family", "object", "reason"])
        wr.writeheader()
        wr.writerows(skips)

    # part C
    mei = {e["id"]: mei_check(e["w"], e["case"]) for e in excerpts}
    json.dump(mei, open(OUT / "mei_check.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # summary
    metric_cols = [("jner_core_edits", "JNER core"), ("jner_dizi_edits", "JNER core+dizi"),
                   ("ser_dizi_edits", "SER_written"), ("omr_ned_cost", "OMR-NED"), ("eer_edits", "EER"),
                   ("presence_fp_fn", "Mark presence"), ("joint_fp_fn", "MarkJoint"),
                   ("rel_scope_fp_fn", "Rel. scope"), ("rel_grace_fp_fn", "Rel. grace"), ("rel_gap_fp_fn", "Rel. gap")]
    md = ["# Dizi case study v01: summary (generated by `src/case_study.py`)", "",
          f"Excerpts analysed: {len(excerpts)}; pending or excluded: {len(pending)}. "
          f"Content derived in memory for {sum(e['derived'] for e in excerpts)}. "
          f"Exploratory scope `core+dizi`: {len(dizi_scope['categories'])} categories.", ""]
    if pending:
        md += ["## Pending or excluded", "", "| excerpt | status | errors | disputes |", "|---|---|---|---|"]
        md += [f"| {p['id']} | {p['status']} | {'; '.join(p['errors'])} | {'; '.join(x or '' for x in p['disputes'])} |"
               for p in pending] + [""]
    md += ["## Response to one injected error", "",
           "Each cell: in how many perturbations the metric's edit count is non-zero, and the edit counts seen "
           "(JNER, MarkJoint, presence, relations: FP + FN; SER: Levenshtein; OMR-NED: musicdiff cost; EER: S + D + I).", "",
           "| family | n | " + " | ".join(name for _, name in metric_cols) + " |",
           "|---|---:|" + "---|" * len(metric_cols)]
    for fam in FAMILIES:
        rs = [r for r in rows if r["family"] == fam]
        if not rs:
            continue
        cells = []
        for col, _ in metric_cols:
            vals = [r[col] for r in rs]
            nz = sum(v != 0 for v in vals)
            vs = sorted(set(vals))
            cells.append(f"{nz}/{len(rs)}" + (f" ({', '.join(map(str, vs))})" if nz else ""))
        md.append(f"| {fam} | {len(rs)} | " + " | ".join(cells) + " |")
    sk = Counter((s["family"], s["reason"]) for s in skips)
    md += ["", "## Skipped (error not applicable)", "", "| family | reason | n |", "|---|---|---:|"]
    md += [f"| {f} | {r} | {n} |" for (f, r), n in sorted(sk.items())]
    md += ["", "## MEI profile check (in memory)", "", "| excerpt | RNG | Schematron subset | read-back differences | declared losses |",
           "|---|---|---|---|---|"]
    md += [f"| {k} | {'ok' if v['rng_ok'] else 'FAIL'} | {'ok' if v['schematron_subset_ok'] else 'FAIL'} | "
           f"{'; '.join(v['diffs']) or 'none'} | {', '.join(f'{a} {n}' for a, n in sorted(v['declared_losses'].items()))} |"
           for k, v in mei.items()]
    md += ["", "Per-perturbation values: `perturbations.csv`; inventories: `inventory_excerpts.csv`, `inventory_types.csv`; "
           "MEI: `mei_check.json`."]
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--out":
        OUT = Path(sys.argv[2]).resolve()
    elif len(sys.argv) != 1:
        sys.exit("usage: python src/repro/case_study.py [--out DIR]")
    main()
