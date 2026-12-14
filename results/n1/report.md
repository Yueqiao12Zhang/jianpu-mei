# N1 — independent error-attribution audit of JNER v0.1 core: report

Protocol `PROTOCOL.md` 1.0 (locked before the draw, sha256 `a195f2277f34…`); decision D35; frozen scorer
`jner-v0.1-f84cffdddac1` (`freeze.py --check` OK when sampling and when analysing). Generated tables:
`results/summary.md`, `results/tokens.csv`, `results/alignment.csv`, `results/per_sample/`. Report drafted by Claude
from the locked labels and the generated results; the classification of disagreements (§4) was made after the
reveal and is not blind.

**Claim boundary.** Six outputs, one annotator who also designed the metric: an author diagnostic of attribution,
not a preference study, not an estimate of inter-annotator agreement, and no evidence that JNER is better than
SER / EER / OMR-NED. JNER v0.1 is unchanged.

## 1. Sample and procedure

Seed 20261203, once (`sample.py --check` reproduces it). test20 outputs whose fragment was not in the earlier
metric audit and whose JNER attribution or counts the author had not seen (B1 checklist, A7 reveals). All six are
B = A.

| id | system | fragment | predicted / reference anchors |
|---|---|---|---|
| N1-01 | dolce | test20-12 | 20 / 19 |
| N1-02 | dolce | test20-17 | 20 / 20 |
| N1-03 | Renaissance | test20-06 | 19 / 19 |
| N1-04 | Renaissance | test20-04 | 18 / 18 |
| N1-05 | OrpheusNet | test20-16 | 3 / 11 |
| N1-06 | OrpheusNet | test20-11 | 6 / 17 |

The author annotated in the review tool (tab 归因审计 N1) from 16:21 and locked the six label files between 16:25
and 16:41 on 2026-12-03 (`labels/log.jsonl`, hashes in `labels/lock_index.json`). No row was marked ambiguous and
no difference uncertain. The JNER results were first shown by the 更新汇总 button at 16:50:57 (time of the first
`results/summary.json`); the per-item "显示自动归因" button was not used, so the log has no `reveal` record. Every
label was locked before that moment. All six outputs reproduce their frozen per_sample TP/FP/FN.

## 2. Results as locked (primary)

FP = reported by JNER but not by the annotator; FN = found by the annotator but not reported by JNER. Micro over
the six outputs.

| measure | TP | FP | FN | P | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| correspondence (pairs) | 81 | 2 | 2 | 0.976 | 0.976 | 0.976 |
| error tokens, each side with its own alignment | 60 | 57 | 2 | 0.513 | 0.968 | 0.670 |
| error tokens, JNER run under the annotator's correspondence | 61 | 56 | 1 | 0.521 | 0.984 | 0.682 |

Category accuracy under the annotator's correspondence: **61/61** (wherever both put a token at the same side and
location, the category agreed). By category (end to end): digit F1 0.958, bar line 0.982, octave_up 0.343,
underline 0.100, dash 0.000 (13 JNER-only), accidental 0.667, octave_down 1.0; no augmentation-dot errors (null,
no tokens).

| id | pairs P / R | tokens P / R (end to end) | tokens P / R (annotator's alignment) |
|---|---|---|---|
| N1-01 dolce | 0.895 / 0.895 | 0.333 / 0.500 | 0.667 / 1.000 |
| N1-02 dolce | 1 / 1 | 1 / 1 | 1 / 1 |
| N1-03 Renaissance | 1 / 1 | 0.929 / 0.929 | 0.929 / 0.929 |
| N1-04 Renaissance | 1 / 1 | 0.900 / 1.000 | 0.900 / 1.000 |
| N1-05 OrpheusNet | 1 / 1 | 0.342 / 1.000 | 0.342 / 1.000 |
| N1-06 OrpheusNet | 1 / 1 | 0.395 / 1.000 | 0.395 / 1.000 |

## 3. Reading

The correspondence matched the annotator's everywhere except in one run of identical rests. Recall was high: of
the two tokens only the annotator recorded, one was a slip (a rest given an accidental) and the other is the same
extra rest that JNER places one position earlier.
Precision was low because JNER reported many units the annotator did not list, and 53 of the 57 come from the
two OrpheusNet outputs, which drop most notes.

## 4. Every disagreement (59 tokens: 57 JNER-only, 2 annotator-only)

Checked against the GT, the page image and the outputs after the reveal.

| # | class | where | JNER-only | annotator-only | reading |
|---|---|---|---:|---:|---|
| 1 | units of deleted notes not listed | N1-05 (21), N1-06 (26) | 47 | 0 | The annotator recorded each missing note by its digit only. Under the declared units (PROTOCOL §5.2) a missing note also loses its octave dots, underlines and dashes, which JNER lists (`anchor_missing`). Annotator omission (or a "one missing note = one error" view; cf. A7). |
| 2 | dashes attached to another note | N1-05 p3 | 6 | 0 | OrpheusNet hangs the 6 dashes of the dropped notes a10/a11 on the last detected note p3 (paired with a2, which has none). A dash is a field of its note, so this is 6 extra at p3 (their 6 missing at a10/a11 are in class 1). Not listed by the annotator. |
| 3 | printed bar line missed | N1-04 a17\|a18 | 1 | 0 | The bar line before the final 0 is printed but partly covered by the end of the hairpin and *fff*. GT and JNER are right; annotator omission. |
| 4 | location slip | N1-03 | 1 (a7) | 1 (a4) | The annotator wrote the missing sharp at a4, which is a rest; the printed ♯ is on a7 (♯4). JNER is right. |
| 5 | rest re-spelling (declared rule) | N1-01 a19 | 1 | 0 | dolce writes `0 –` as `0 0`. The annotator counted one extra rest ("休止符语义规则问题"); v0.1 counts the extra digit and the lost dash (2 units, equal weights). The known T03/A7 issue; a v0.2 question. |
| 6 | which identical rest is extra (tie-break) | N1-01 p18 vs p20 | 1 | 1 | The output ends `0 0 0` for `0 0–`: three optimal main-cost paths; the §5.2 index-offset criterion names p18, the annotator p20. Same counts either way; also the 2 correspondence FP/FN. Same behaviour as N2 scenario S3. |

*Note for the release (2026-12-14).* Class 2 above is imprecise: a2, the reference rest paired with p3, has three
dashes, not none, and p3 has nine; the six extra dashes are those beyond a2's three. The count, six, is unchanged.
Every disagreement, one unit per row with its reading, is in `disagreements.md` and `disagreements.csv`, written by
`src/repro/n1.py` from `encodings/n1/readings.json`.

Classes 1–4 (55 JNER-only, 1 annotator-only) are units the declared counting rules prescribe; the disagreement is
on the annotator's side. Classes 5–6 (2 JNER-only, 1 annotator-only, 2 pairs) are declared v0.1 rules. **No
implementation error was found.**

## 5. Post-reveal reconciliation (secondary, not blind)

If classes 1–4 are taken as annotation errors (the locked labels are not changed): end to end TP 115, JNER-only 2,
annotator-only 1 → P 0.983, R 0.991; under the annotator's correspondence TP 116, JNER-only 1 (the a19 dash of
class 5), annotator-only 0 → P 0.991, R 1.000. Correspondence 81/83, or 83/83 up to which identical rest is named.
These figures were decided after seeing JNER's output and are reported only next to the primary table.

## 6. What this supports

- At the level of correspondence and category, JNER's attribution on these six real outputs agreed with the
  annotator: one disagreement in pairing (a tie among identical rests), 61/61 categories at shared locations.
- JNER's object list was more complete than a careful manual enumeration under the same unit rules: listing every
  unit of every dropped note by hand is laborious and was not done (47 units on two outputs).
- What remains is rule-level, not implementation-level: rest re-spelling under equal unit weights and the tie-break
  among identical notes, the same two issues found by A7 and N2. They stay v0.2 questions.

## 7. Limits

- Six outputs from one engraving style; one annotator who designed the metric; no second annotator.
- The two OrpheusNet outputs contribute 53 of the 57 JNER-only tokens; per-output numbers are given for that reason.
- Classification and reconciliation were done after the reveal (by Claude from the GT, image and outputs, for the
  author to confirm).
- The author had seen other test20 material (GT review, the earlier audit of other fragments, model-study
  outputs); exposure of these six outputs' JNER results was excluded by rule (PROTOCOL §3.4) but not every
  possible prior impression.
- The first reveal was the 更新汇总 button rather than the logged per-item reveal (§1).
