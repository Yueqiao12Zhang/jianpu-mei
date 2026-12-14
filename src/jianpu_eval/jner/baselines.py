"""Baselines computed on the same W pairs as JNER (spec §13.2): two token SERs and OMR-NED after conversion.

SER = Levenshtein(reference tokens, predicted tokens) / number of reference tokens, unit costs, not truncated.
  SER_content   one token per anchor: (kind, rel, dur). No rest merging, so it differs from EER_core.
  SER_written   the scope's written tokens in a fixed order, so attachment is encoded by position:
                per anchor  [accidental] digit up* down* underline* aug* dash* [marks, sorted]
                then a bar-line token when a boundary follows the anchor. Same categories as the JNER scope.
OMR-NED = MusicDiff edit cost / (symbols in both scores) (Martinez-Sevilla et al. 2025, §3; musicdiff 5.2)
  after a fixed conversion of each W to a music21 score (to_music21). The conversion keeps pitch (from rel,
  with 1 = C4, so the key plays no part, as in EER), duration, printed accidentals (displayStatus), bar lines
  and their type, trill/fermata/staccato. It loses what Western notation has no slot for: upper and lower
  octave dots become one octave number, and underlines, augmentation dots and dashes become one duration
  (and type/dots chosen by music21; a duration no single note can show, e.g. 2.5 beats, becomes tied notes, as
  a MusicXML export would write it). LOST_IN_CONVERSION names these; the comparison table reports them.
"""

from fractions import Fraction

from .model import FIELD_OF

OMRNED_DETAIL_NAMES = ("DecoratedNotesAndRests", "Barlines")
LOST_IN_CONVERSION = ["octave_up/octave_down (net octave only)", "underline/aug_dot/dash (one duration)",
                      "marks other than trill/fermata/staccato"]
STEPS = "CDEFGAB"
MAJOR = [0, 2, 4, 5, 7, 9, 11]


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def content_tokens(w):
    return [(a.kind, a.rel if a.kind == "note" else None, a.dur) for a in w.anchors]


def written_tokens(w, categories):
    cats = set(categories)
    marks = {}
    for m in w.marks:
        if "mark:" + m.type in cats and m.target is not None:
            marks.setdefault(m.target, []).append("mk:" + m.type)
    bars = {b.left: b.type for b in w.boundaries}
    out = []
    for a in w.anchors:
        if "accidental" in cats and a.accidental not in (None, "none"):
            out.append("acc:" + a.accidental)
        if "digit" in cats:
            out.append(f"d:{a.digit}" if a.digit is not None else "d:?")
        for c in ("octave_up", "octave_down", "underline", "aug_dot", "dash"):
            v = getattr(a, FIELD_OF[c])
            if c in cats and v:
                out += [c] * v
        out += sorted(marks.get(a.id, []))
        if "barline" in cats and a.id in bars:
            out.append(f"bar:{bars[a.id]}")
    return out


def ser(ref_tokens, pred_tokens):
    if not ref_tokens:
        return None
    return Fraction(levenshtein(ref_tokens, pred_tokens), len(ref_tokens))


def to_music21(w):
    """The fixed W -> music21 conversion used for OMR-NED (see module docstring)."""
    from music21 import articulations, bar, expressions, meter, note, pitch, stream
    part = stream.Part()
    starts = {b.right: b.type for b in w.boundaries}
    m = stream.Measure(number=1)
    if w.meter:
        try:
            m.insert(0, meter.TimeSignature(w.meter))
        except Exception:  # noqa: BLE001  a meter string music21 cannot read is left out
            pass
    marks = {}
    for mk in w.marks:
        marks.setdefault(mk.target, []).append(mk.type)
    for a in w.anchors:
        if a.id in starts:
            m.rightBarline = bar.Barline({"||": "double", "|.": "final"}.get(starts[a.id], "regular"))
            part.append(m)
            m = stream.Measure(number=m.number + 1)
        ql = float(a.dur) if a.dur is not None and a.dur > 0 else 1.0
        if a.kind == "rest" or a.digit in (None, 0):
            n = note.Rest(quarterLength=ql)
        else:
            octv = (a.octave_up or 0) - (a.octave_down or 0)
            alter = 0 if a.rel is None else a.rel - 12 * octv - MAJOR[a.digit - 1]
            p = pitch.Pitch(STEPS[a.digit - 1] + str(4 + octv))
            if alter:
                p.accidental = pitch.Accidental(alter)
            if p.accidental is not None or a.accidental not in (None, "none"):
                if p.accidental is None:
                    p.accidental = pitch.Accidental(0)
                p.accidental.displayStatus = a.accidental not in (None, "none")
            n = note.Note(p, quarterLength=ql)
            for t in marks.get(a.id, []):
                if t == "trill":
                    n.expressions.append(expressions.Trill())
                elif t == "fermata":
                    n.expressions.append(expressions.Fermata())
                elif t == "staccato":
                    n.articulations.append(articulations.Staccato())
        if n.duration.type in ("complex", "inexpressible"):
            # as a MusicXML export would write it: tied notes of notatable durations, marks on the first
            parts = n.splitAtDurations()
            for q in parts[1:]:
                if q.isNote:
                    q.expressions, q.articulations = [], []
            for q in parts:
                m.append(q)
        else:
            m.append(n)
    m.rightBarline = bar.Barline({"||": "double", "|.": "final"}.get(w.end_barline, "regular")) \
        if w.end_barline else None
    part.append(m)
    sc = stream.Score()
    sc.insert(0, part)
    return sc


def omr_ned(ref, pred):
    """dict(cost, n_ref, n_pred, omr_ned) from musicdiff on the converted scores."""
    from musicdiff import DetailLevel
    from musicdiff.annotation import AnnScore
    from musicdiff.comparison import Comparison
    from musicdiff.visualization import Visualization
    detail = 0
    for name in OMRNED_DETAIL_NAMES:
        detail |= int(getattr(DetailLevel, name))
    # musicdiff's OMR-NED report treats its first score as the prediction and the second as ground truth
    a_pred = AnnScore(to_music21(pred), detail)
    a_ref = AnnScore(to_music21(ref), detail)
    _, cost = Comparison.annotated_scores_diff(a_pred, a_ref)
    out = Visualization.get_omr_ned_output(cost, a_pred, a_ref)
    n_ref, n_pred = int(out["numSymbolsInGroundTruth"]), int(out["numSymbolsInPredicted"])
    return {"cost": cost, "n_ref": n_ref, "n_pred": n_pred,
            "omr_ned": Fraction(cost, n_ref + n_pred) if n_ref + n_pred else None}
