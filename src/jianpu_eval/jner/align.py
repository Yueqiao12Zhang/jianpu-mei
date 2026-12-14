"""W-anchor alignment (spec §5.2), used by JNER and the structural diagnostics only.

Monotone dynamic programming over the unmerged anchor sequences. Each path is ranked by a vector, compared
lexicographically (smaller is better):
  1. main cost: a pair costs 0 when kind, rel (notes) and dur are all known and equal, else 1; an insertion
     or deletion costs 1. Two unknown values never make a 0-cost pair.
  2. - number of pairs with the same kind
  3. - number of note pairs with the same known rel
  4. - number of pairs with the same known dur
  5. sum over pairs of |i/max(n,1) - j/max(m,1)| (exact fraction)
Lexicographic order is compatible with addition, so the DP finds the exact minimum of this vector. When
several paths still tie, backtracking prefers pair, then delete-reference, then insert-prediction.

The alignment never looks at written fields (octave dots, accidentals, underlines ...), bar lines or marks,
so it cannot pick the path that hides structural errors (spec §5.2). Ambiguity is reported: how many optimal
paths exist under the main cost alone, and under the full vector (before the operation priority).
"""

from fractions import Fraction

CAP = 10 ** 6  # path counts are capped; only "1 vs more" matters for the report


def _same(a, b):
    kind = a.kind == b.kind
    pitch = kind and a.kind == "note" and a.rel is not None and a.rel == b.rel
    dur = a.dur is not None and a.dur == b.dur
    exact = kind and dur and (a.kind == "rest" or pitch)
    return exact, kind, pitch, dur


def _add(u, v):
    return tuple(x + y for x, y in zip(u, v))


def align(ref, pred):
    """Align two anchor lists. Returns dict(ops, pairs, ambiguous_main, ambiguous_full, cost).

    ops: list of (op, i, j), op in pair/del/ins, i/j indices into ref/pred (None when absent).
    """
    n, m = len(ref), len(pred)
    dn, dm = max(n, 1), max(m, 1)
    zero = (0, 0, 0, 0, Fraction(0))
    gap = (1, 0, 0, 0, Fraction(0))
    pc = {}

    def pair_cost(i, j):
        if (i, j) not in pc:
            exact, kind, pitch, dur = _same(ref[i], pred[j])
            pc[(i, j)] = (0 if exact else 1, -int(kind), -int(pitch), -int(dur),
                          abs(Fraction(i, dn) - Fraction(j, dm)))
        return pc[(i, j)]

    best = [[None] * (m + 1) for _ in range(n + 1)]
    cnt_full = [[0] * (m + 1) for _ in range(n + 1)]
    main = [[0] * (m + 1) for _ in range(n + 1)]
    cnt_main = [[0] * (m + 1) for _ in range(n + 1)]
    best[0][0], cnt_full[0][0], cnt_main[0][0] = zero, 1, 1
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            cands = []
            if i and j:
                cands.append((_add(best[i - 1][j - 1], pair_cost(i - 1, j - 1)), i - 1, j - 1,
                              main[i - 1][j - 1] + pair_cost(i - 1, j - 1)[0]))
            if i:
                cands.append((_add(best[i - 1][j], gap), i - 1, j, main[i - 1][j] + 1))
            if j:
                cands.append((_add(best[i][j - 1], gap), i, j - 1, main[i][j - 1] + 1))
            b = min(c[0] for c in cands)
            best[i][j] = b
            cnt_full[i][j] = min(CAP, sum(cnt_full[pi][pj] for v, pi, pj, _ in cands if v == b))
            mm = min(c[3] for c in cands)
            main[i][j] = mm
            cnt_main[i][j] = min(CAP, sum(cnt_main[pi][pj] for _, pi, pj, mv in cands if mv == mm))
    ops = []
    i, j = n, m
    while i or j:
        b = best[i][j]
        if i and j and _add(best[i - 1][j - 1], pair_cost(i - 1, j - 1)) == b:
            ops.append(("pair", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and _add(best[i - 1][j], gap) == b:
            ops.append(("del", i - 1, None))
            i -= 1
        else:
            ops.append(("ins", None, j - 1))
            j -= 1
    ops.reverse()
    return {"ops": ops, "pairs": [(i, j) for op, i, j in ops if op == "pair"], "cost": best[n][m][0],
            "optimal_paths_main": cnt_main[n][m], "optimal_paths_full": cnt_full[n][m],
            "ambiguous_main": cnt_main[n][m] > 1, "ambiguous_full": cnt_full[n][m] > 1}
