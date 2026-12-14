"""Event-sequence scoring for round 1 (rules: experiments/omr_round1/rules.md).

Main number: event error rate, EER = (S + D + I) / N_ref, the Levenshtein distance between the reference and
predicted event sequences with unit costs, over tokens that compare kind, pitch (`rel`) and duration. It can
exceed 1. An empty or failed prediction scores exactly 1.

Before comparison both sides go through the same rule (core_events), never informed by the other side:
  merge_rests  a run of consecutive rests becomes one rest of the summed duration (default on). jianpu writes a
               long silence either as `0 0 0` or, as jianpu-ly does, as `0 - -`; both are one silence here.
  merge_ties   a note tied to the next note of the same pitch absorbs it (default off: each written digit is an
               event, and ties are relations, not scored in round 1). Used for the "sounding" variant.

Among alignments of minimal Levenshtein cost, the one kept pairs events that agree on more fields (secondary
cost), then prefers substitution, then deletion, then insertion when backtracking, so it is deterministic.
Diagnostics (pitch, duration and onset agreement, rest detection) are read from that alignment's pairs.
"""

from fractions import Fraction


def token_full(e):
    return (e.kind, e.rel, e.dur) if e.kind == "note" else (e.kind, None, e.dur)


def token_pitch(e):
    return e.rel


def token_rhythm(e):
    return (e.kind, e.dur)


def mismatch(a, b):
    """Secondary cost of pairing a with b: fields that differ (note/rest confusion counts 3)."""
    if a.kind != b.kind:
        return 3
    if a.kind == "rest":
        return int(a.dur != b.dur)
    return int(a.rel != b.rel) + int(a.dur != b.dur)


ERROR_TYPES = ["octave", "accidental", "pitch", "duration", "pitch+dur", "note_rest", "rest", "deleted", "inserted"]


def classify_op(op, a, b):
    """Error type of one non-matching alignment step (a: reference event, b: predicted event)."""
    if op == "del":
        return "deleted"
    if op == "ins":
        return "inserted"
    if a.kind != b.kind:
        return "note_rest"
    if a.kind == "rest":
        return "rest"
    if a.rel != b.rel and a.dur != b.dur:
        return "pitch+dur"
    if a.rel != b.rel:
        d = abs(a.rel - b.rel)
        return "octave" if d % 12 == 0 else "accidental" if d == 1 else "pitch"
    return "duration"


def align(ref, pred, token=token_full):
    """Return (ops, S, D, I); ops is a list of (op, i, j) with op in match/sub/del/ins."""
    n, m = len(ref), len(pred)
    rt = [token(e) for e in ref]
    pt = [token(e) for e in pred]
    INF = (10 ** 9, 10 ** 9)
    cost = [[INF] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = (0, 0)
    for i in range(1, n + 1):
        cost[i][0] = (i, 0)
    for j in range(1, m + 1):
        cost[0][j] = (j, 0)
    for i in range(1, n + 1):
        ci, cp = cost[i], cost[i - 1]
        for j in range(1, m + 1):
            if rt[i - 1] == pt[j - 1]:
                diag = cp[j - 1]
            else:
                d = cp[j - 1]
                diag = (d[0] + 1, d[1] + mismatch(ref[i - 1], pred[j - 1]))
            up = (cp[j][0] + 1, cp[j][1])
            left = (ci[j - 1][0] + 1, ci[j - 1][1])
            ci[j] = min(diag, up, left)
    ops = []
    i, j = n, m
    S = D = I = 0
    while i > 0 or j > 0:
        c = cost[i][j]
        if i > 0 and j > 0:
            same = rt[i - 1] == pt[j - 1]
            d = cost[i - 1][j - 1]
            want = d if same else (d[0] + 1, d[1] + mismatch(ref[i - 1], pred[j - 1]))
            if want == c:
                ops.append(("match" if same else "sub", i - 1, j - 1))
                S += not same
                i, j = i - 1, j - 1
                continue
        if i > 0 and (cost[i - 1][j][0] + 1, cost[i - 1][j][1]) == c:
            ops.append(("del", i - 1, None))
            D += 1
            i -= 1
            continue
        ops.append(("ins", None, j - 1))
        I += 1
        j -= 1
    ops.reverse()
    return ops, S, D, I


def core_events(events, merge_rests=True, merge_ties=False):
    from .events import Event
    out = []
    tie_open = False
    for e in events:
        prev = out[-1] if out else None
        if prev is not None and merge_rests and e.kind == "rest" and prev.kind == "rest":
            prev.dur += e.dur
        elif prev is not None and merge_ties and tie_open and e.kind == "note" and prev.kind == "note" \
                and prev.rel == e.rel:
            prev.dur += e.dur
            prev.tie = e.tie
        else:
            out.append(Event(e.kind, e.onset, e.dur, e.rel, e.midi, e.tie, e.src))
        tie_open = e.kind == "note" and e.tie
    return out


def score_pair(ref, pred, merge_rests=True, merge_ties=False):
    """Per-sample counts. ref and pred are jianpu_eval.events.Score; pred may be None (failed run)."""
    R = core_events(ref.events, merge_rests, merge_ties)
    P = core_events(pred.events, merge_rests, merge_ties) if pred is not None else []
    out = {"n_ref": len(R), "n_pred": len(P),
           "n_ref_notes": sum(e.kind == "note" for e in R), "n_pred_notes": sum(e.kind == "note" for e in P),
           "n_ref_rests": sum(e.kind == "rest" for e in R), "n_pred_rests": sum(e.kind == "rest" for e in P)}
    ops, S, D, I = align(R, P)
    out.update(S=S, D=D, I=I, edits=S + D + I)
    for t in ERROR_TYPES:
        out[f"err_{t}"] = 0
    for op, i, j in ops:
        if op != "match":
            out[f"err_{classify_op(op, R[i] if i is not None else None, P[j] if j is not None else None)}"] += 1
    # notes only (rests removed from both sides, onsets unchanged)
    Rn = [e for e in R if e.kind == "note"]
    Pn = [e for e in P if e.kind == "note"]
    _, s, d, i = align(Rn, Pn)
    out.update(notes_edits=s + d + i)
    # pitch-only on notes, and rhythm-only (kind + duration) on all events
    _, s, d, i = align(Rn, Pn, token_pitch)
    out.update(pitch_seq_edits=s + d + i)
    _, s, d, i = align(R, P, token_rhythm)
    out.update(rhythm_seq_edits=s + d + i)
    # diagnostics on the pairs of the main alignment
    pairs = [(R[i], P[j]) for op, i, j in ops if op in ("match", "sub")]
    nn = [(a, b) for a, b in pairs if a.kind == b.kind == "note"]
    rr = [(a, b) for a, b in pairs if a.kind == b.kind == "rest"]
    out.update(
        paired_notes=len(nn),
        paired_pitch_ok=sum(a.rel == b.rel for a, b in nn),
        paired_octave_only=sum(a.rel != b.rel and (a.rel - b.rel) % 12 == 0 for a, b in nn),
        paired_semitone=sum(abs(a.rel - b.rel) == 1 for a, b in nn),
        paired_dur_ok=sum(a.dur == b.dur for a, b in nn),
        paired_onset_ok=sum(a.onset == b.onset for a, b in nn),
        paired_midi_known=sum(a.midi is not None and b.midi is not None for a, b in nn),
        paired_midi_ok=sum(a.midi is not None and a.midi == b.midi for a, b in nn),
        paired_rests=len(rr),
        paired_rest_dur_ok=sum(a.dur == b.dur for a, b in rr),
        note_rest_confusions=sum(a.kind != b.kind for a, b in pairs),
        ref_total_dur=str(sum((e.dur for e in R), Fraction(0))),
        pred_total_dur=str(sum((e.dur for e in P), Fraction(0))),
    )
    return out, ops
