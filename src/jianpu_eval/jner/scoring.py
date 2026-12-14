"""JNER v0.1 and its diagnostics on one reference/prediction pair (spec §6-§9).

Tokens. Each anchor gives a multiset of written tokens (identity, category, value):
  digit (value = 0-7), octave_up / octave_down (one per dot), accidental (value = sign, only when printed),
  underline (one per level), aug_dot (one each), dash (one each)
a boundary gives (gap, "barline", type), or type "*" in a scope whose bar lines are untyped, and a mark gives
(target, "mark:<type>", 1). A reference token's identity is its anchor (or gap). A predicted anchor paired by
jianpu_eval.jner.align takes its reference anchor's identity; an unpaired one keeps a new identity, so its
tokens can never match. A predicted boundary has a reference gap's identity only when both of its anchors are
paired to two adjacent reference anchors.

  TP = multiset intersection;  FN = reference tokens left;  FP = predicted tokens left
  JNER = (FP + FN) / (N_G + N_P),  N_G = TP + FN,  N_P = TP + FP
A wrong category value is one FN and one FP (cost 2); a missing or extra token costs 1. Categories outside the
scope are dropped from both sides before matching. Totals over several samples add the counts (micro); they
are never means of per-sample scores.

Null fields give no token. Under the full scope a category the system does not support therefore costs every
reference token of that category (reason "unsupported"); a null instance costs its tokens too (reason
"unknown"). Neither is filled in as correct.

Also reported, from the same alignment and never added to JNER:
  Boundary-F1 (position, strict), typed boundary F1, and the conditional boundary diagnostic of spec §7
  MarkJoint-F1 (type and target together) for the mark categories of the scope
  EER_core, the legacy round-1 event error rate (jianpu_eval.score.score_pair, rest runs merged)
  pitch / duration agreement on paired notes, with the pairing coverage
"""

from collections import Counter
from fractions import Fraction

from ..events import Score
from ..score import score_pair
from .align import align
from .model import CATEGORIES, FIELD_OF, GROUPS, WScore, events_of

ANCHOR_CATS = ("digit", "octave_up", "octave_down", "accidental", "underline", "aug_dot", "dash")

SCOPES = {
    "core": {"categories": list(ANCHOR_CATS) + ["barline"], "barline_typed": True},
    "full": {"categories": list(CATEGORIES), "barline_typed": True},
}


def scope_of(name_or_dict):
    if isinstance(name_or_dict, dict):
        return name_or_dict
    return {"name": name_or_dict, **SCOPES[name_or_dict]}


def anchor_tokens(a, cats):
    """Counter of (category, value) for one anchor; null fields give nothing."""
    t = Counter()
    if "digit" in cats and a.digit is not None:
        t[("digit", a.digit)] += 1
    for c in ("octave_up", "octave_down", "underline", "aug_dot", "dash"):
        v = getattr(a, FIELD_OF[c])
        if c in cats and v:
            t[(c, 1)] += v
    if "accidental" in cats and a.accidental not in (None, "none"):
        t[("accidental", a.accidental)] += 1
    return t


def empty_prediction(ref, system=None, capabilities=None, status=None):
    return WScore(score_id=ref.score_id, side="prediction", capabilities=capabilities or {},
                  status=status or {"run_status": "missing_prediction"}, provenance={"system": system})


def _f1(tp, fp, fn):
    if tp + fp + fn == 0:
        return None
    return Fraction(2 * tp, 2 * tp + fp + fn)


def score_sample(ref, pred, scope="full", pred_events=None):
    """Score one pair. pred may be an empty W (failed run). pred_events: the system's own event output
    (jianpu_eval.events.Score) for EER_core; when None, EER uses the prediction's W content view."""
    sc = scope_of(scope)
    cats = set(sc["categories"])
    typed = sc.get("barline_typed", True)
    al = align(ref.anchors, pred.anchors)
    r_of_p = {j: i for i, j in al["pairs"]}
    p_of_r = {i: j for i, j in al["pairs"]}
    R, P = ref.anchors, pred.anchors
    rid = [a.id for a in R]

    g_tok, p_tok = Counter(), Counter()
    for i, a in enumerate(R):
        for (c, v), k in anchor_tokens(a, cats).items():
            g_tok[(("a", a.id), c, v)] += k
    for j, a in enumerate(P):
        ident = ("a", rid[r_of_p[j]]) if j in r_of_p else ("p", a.id)
        for (c, v), k in anchor_tokens(a, cats).items():
            p_tok[(ident, c, v)] += k

    # boundaries
    ridx, pidx = ref.index(), pred.index()

    def pred_gap(b):
        i, j = pidx[b.left], pidx[b.right]
        if i in r_of_p and j in r_of_p and r_of_p[j] == r_of_p[i] + 1:
            return ("g", rid[r_of_p[i]], rid[r_of_p[j]])
        return ("pg", b.left, b.right)

    if "barline" in cats:
        for b in ref.boundaries:
            g_tok[(("g", b.left, b.right), "barline", b.type if typed else "*")] += 1
        for b in pred.boundaries:
            if typed and b.type is None:
                continue  # position seen, type unknown: no typed token
            p_tok[(pred_gap(b), "barline", b.type if typed else "*")] += 1

    # marks
    mark_cats = sorted(c for c in cats if c.startswith("mark:"))
    for m in ref.marks:
        c = "mark:" + m.type
        if c in cats:
            g_tok[(("a", m.target), c, 1)] += 1
    for m in pred.marks:
        c = "mark:" + m.type
        if c not in cats:
            continue
        if m.target is None:
            ident = ("pm", m.id)
        else:
            j = pidx[m.target]
            ident = ("a", rid[r_of_p[j]]) if j in r_of_p else ("p", m.target)
        p_tok[(ident, c, 1)] += 1

    tp = g_tok & p_tok
    fn = g_tok - tp
    fp = p_tok - tp

    per = {}
    for c in sc["categories"]:
        t = sum(k for (_, cc, _), k in tp.items() if cc == c)
        n = sum(k for (_, cc, _), k in fn.items() if cc == c)
        p = sum(k for (_, cc, _), k in fp.items() if cc == c)
        per[c] = {"TP": t, "FP": p, "FN": n, "N_G": t + n, "N_P": t + p,
                  "pred_support": pred.capability(c) if not c.startswith("barline") else pred.capability("barline")}

    diffs = _attribute(ref, pred, fn, fp, al, r_of_p, p_of_r, typed, cats)

    # boundary F1 (position) from untyped tokens, whatever the scope's typing
    bpos = None
    if "barline" in cats:
        g = Counter(("g", b.left, b.right) for b in ref.boundaries)
        p = Counter(pred_gap(b) for b in pred.boundaries)
        t = sum((g & p).values())
        bpos = {"TP": t, "FP": sum(p.values()) - t, "FN": sum(g.values()) - t}
        bpos["F1"] = _f1(bpos["TP"], bpos["FP"], bpos["FN"])
        bt = per["barline"]
        btyped = {"TP": bt["TP"], "FP": bt["FP"], "FN": bt["FN"], "F1": _f1(bt["TP"], bt["FP"], bt["FN"])} \
            if typed else None
        # conditional diagnostic: reference gaps whose two anchors are paired to two adjacent predicted anchors
        gset = {(b.left, b.right) for b in ref.boundaries}
        pset = {(b.left, b.right) for b in pred.boundaries}
        elig = ct = cfp = cfn = 0
        for k in range(len(R) - 1):
            if k in p_of_r and k + 1 in p_of_r and p_of_r[k + 1] == p_of_r[k] + 1:
                elig += 1
                has_g = (R[k].id, R[k + 1].id) in gset
                has_p = (P[p_of_r[k]].id, P[p_of_r[k + 1]].id) in pset
                ct += has_g and has_p
                cfn += has_g and not has_p
                cfp += has_p and not has_g
        cond = {"eligible_gaps": elig, "reference_gaps": max(len(R) - 1, 0), "TP": ct, "FP": cfp, "FN": cfn,
                "F1": _f1(ct, cfp, cfn)}
    else:
        btyped = cond = None

    mj = None
    if mark_cats:
        t = sum(per[c]["TP"] for c in mark_cats)
        p = sum(per[c]["FP"] for c in mark_cats)
        n = sum(per[c]["FN"] for c in mark_cats)
        mj = {"TP": t, "FP": p, "FN": n, "F1": _f1(t, p, n)}

    # EER_core (legacy definition, unchanged) and paired-note field diagnostics
    ref_score = Score(events_of(ref))
    if pred_events is None:
        pred_events = Score(events_of(pred)) if pred.anchors else None
    eer_counts, _ = score_pair(ref_score, pred_events)
    note_pairs = [(R[i], P[j]) for i, j in al["pairs"] if R[i].kind == P[j].kind == "note"]
    diag = {
        "paired_anchors": len(al["pairs"]), "ref_anchors": len(R), "pred_anchors": len(P),
        "paired_notes": len(note_pairs), "ref_notes": sum(a.kind == "note" for a in R),
        "pitch_ok": sum(a.rel is not None and a.rel == b.rel for a, b in note_pairs),
        "dur_ok": sum(a.dur is not None and a.dur == b.dur for a, b in note_pairs),
        "kind_mismatch_pairs": sum(R[i].kind != P[j].kind for i, j in al["pairs"]),
        "unknown_fields": sum(getattr(a, FIELD_OF[c]) is None for a in P for c in ANCHOR_CATS
                              if pred.capability(c) == "known"),
    }
    out = {
        "score_id": ref.score_id, "scope": sc.get("name"), "categories": sc["categories"],
        "barline_typed": typed, "run_status": pred.status.get("run_status", "success"),
        "per_category": per, "diffs": diffs, "boundary": bpos, "boundary_typed": btyped,
        "boundary_conditional": cond, "mark_joint": mj,
        "alignment": {"ops": al["ops"], "cost": al["cost"], "optimal_paths_main": al["optimal_paths_main"],
                      "optimal_paths_full": al["optimal_paths_full"], "ambiguous_full": al["ambiguous_full"]},
        "eer": {"edits": eer_counts["edits"], "n_ref": eer_counts["n_ref"], "S": eer_counts["S"],
                "D": eer_counts["D"], "I": eer_counts["I"],
                "EER": Fraction(eer_counts["edits"], eer_counts["n_ref"]) if eer_counts["n_ref"] else None},
        "diagnostics": diag,
        "metadata": {"tonic": [ref.tonic, pred.tonic], "meter": [ref.meter, pred.meter]},
    }
    out.update(totals(out))
    return out


def totals(*samples):
    """Micro totals over one or more score_sample results (same scope): JNER, per category and per group."""
    per = {}
    for s in samples:
        for c, v in s["per_category"].items():
            d = per.setdefault(c, Counter())
            d.update({k: v[k] for k in ("TP", "FP", "FN", "N_G", "N_P")})
    tot = Counter()
    for v in per.values():
        tot.update(v)
    groups = {}
    for c, v in per.items():
        groups.setdefault(GROUPS[c], Counter()).update(v)

    def ratio(v):
        den = v["N_G"] + v["N_P"]
        return Fraction(v["FP"] + v["FN"], den) if den else None

    return {"TP": tot["TP"], "FP": tot["FP"], "FN": tot["FN"], "N_G": tot["N_G"], "N_P": tot["N_P"],
            "JNER": ratio(tot),
            "JNER_by_category": {c: ratio(v) for c, v in per.items()},
            "JNER_by_group": {g: ratio(v) for g, v in groups.items()},
            "counts_by_group": {g: dict(v) for g, v in groups.items()}}


def jsonable(x):
    """A score_sample/totals result with fractions as floats (and the exact value kept as a string)."""
    if isinstance(x, Fraction):
        return float(x)
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    return x


def _attribute(ref, pred, fn, fp, al, r_of_p, p_of_r, typed, cats):
    """One readable record per unmatched token, with the best-supported reason (spec §8)."""
    R, P = ref.anchors, pred.anchors
    ridx, pidx = ref.index(), pred.index()
    by_rid = {a.id: a for a in R}
    by_pid = {a.id: a for a in P}
    paired_ref = {R[i].id: P[j] for i, j in al["pairs"]}
    paired_pred = {P[j].id: R[i] for i, j in al["pairs"]}
    out = []

    def counts_at(ident, c, side):
        bag = fn if side == "ref" else fp
        return {v: k for (idt, cc, v), k in bag.items() if idt == ident and cc == c}

    # wrong targets: an unmatched reference mark and an unmatched predicted mark of the same type, both on
    # paired anchors, are paired in reading order
    wrong_target_ref, wrong_target_pred = set(), set()
    for c in {cc for _, cc, _ in list(fn) + list(fp) if cc.startswith("mark:")}:
        g = sorted((ridx[idt[1]], idt) for (idt, cc, _), k in fn.items() if cc == c and idt[0] == "a"
                   and idt[1] in paired_ref for _ in range(k))
        p = sorted((ridx[idt[1]], idt) for (idt, cc, _), k in fp.items() if cc == c and idt[0] == "a"
                   for _ in range(k))
        for (_, gi), (_, pi) in zip(g, p):
            wrong_target_ref.add((gi, c))
            wrong_target_pred.add((pi, c))

    for (ident, c, v), k in sorted(fn.items(), key=lambda x: str(x[0])):
        for _ in range(k):
            rec = {"side": "FN", "category": c, "value": v, "cost": 1}
            if c == "barline":
                _, l, r = ident
                rec["ref"] = f"{l}|{r}"
                pl, pr = paired_ref.get(l), paired_ref.get(r)
                if pl is None or pr is None:
                    rec["reason"] = "anchor_missing"
                elif pidx[pr.id] != pidx[pl.id] + 1:
                    rec["reason"] = "gap_changed"
                elif any(b.left == pl.id and b.right == pr.id for b in pred.boundaries):
                    rec["reason"] = "wrong_type"
                else:
                    rec["reason"] = "missing" if pred.capability("barline") == "known" else "unsupported"
            elif c.startswith("mark:"):
                rec["ref"] = ident[1]
                if ident[1] not in paired_ref:
                    rec["reason"] = "anchor_missing"
                elif (ident, c) in wrong_target_ref:
                    rec["reason"] = "wrong_target"
                elif pred.capability(c) == "unsupported":
                    rec["reason"] = "unsupported"
                else:
                    rec["reason"] = "mark_missing"
            else:
                a = by_rid[ident[1]]
                rec["ref"] = a.id
                b = paired_ref.get(a.id)
                rec["pred"] = b.id if b else None
                if b is None:
                    rec["reason"] = "anchor_missing"
                elif pred.capability(c) == "unsupported":
                    rec["reason"] = "unsupported"
                elif getattr(b, FIELD_OF[c]) is None:
                    rec["reason"] = "unknown"
                elif counts_at(("a", a.id), c, "pred"):
                    rec["reason"] = "wrong_value"
                else:
                    rec["reason"] = "missing"
            out.append(rec)
    for (ident, c, v), k in sorted(fp.items(), key=lambda x: str(x[0])):
        for _ in range(k):
            rec = {"side": "FP", "category": c, "value": v, "cost": 1}
            if c == "barline":
                rec["pred"] = f"{ident[1]}|{ident[2]}" if ident[0] == "pg" else None
                rec["ref"] = f"{ident[1]}|{ident[2]}" if ident[0] == "g" else None
                if ident[0] == "pg":
                    rec["reason"] = "not_between_paired_neighbours"
                elif counts_at(ident, c, "ref"):
                    rec["reason"] = "wrong_type"
                else:
                    rec["reason"] = "extra"
            elif c.startswith("mark:"):
                rec["ref"] = ident[1] if ident[0] == "a" else None
                if ident[0] == "pm":
                    rec["reason"] = "target_unknown"
                elif ident[0] == "p":
                    rec["reason"] = "anchor_extra"
                elif (ident, c) in wrong_target_pred:
                    rec["reason"] = "wrong_target"
                else:
                    rec["reason"] = "mark_extra"
            else:
                rec["ref"] = ident[1] if ident[0] == "a" else None
                if ident[0] == "p":
                    rec["pred"] = ident[1]
                    rec["reason"] = "anchor_extra"
                else:
                    rec["pred"] = paired_ref[ident[1]].id
                    rec["reason"] = "wrong_value" if counts_at(ident, c, "ref") else "extra"
            out.append(rec)
    return out
