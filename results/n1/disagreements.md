# The six-output check: every disagreement

59 disagreeing units between the annotator's locked labels and the comparison (JNER, scope core), recomputed by `src/repro/n1.py`; one row per unit in `disagreements.csv`. FN: a unit missing from or wrong in the output, at its reference location (`a#`; `a#|a#+1` for a barline); FP: an extra or wrong unit, at its output location (`p#`). The reading (class and text) was made after the comparison's results were shown, from the references, the line images and the outputs (`encodings/n1/readings.json`; `results/n1/report.md` §4).

| Class | Group | Comparison only | Annotator only |
|---|---|---:|---:|
| 1. units of a dropped note not listed | granularity | 47 | 0 |
| 2. dashes counted on another note | annotator omission or slip | 6 | 0 |
| 3. printed barline missed | annotator omission or slip | 1 | 0 |
| 4. location slip | annotator omission or slip | 1 | 1 |
| 5. rest re-spelling | declared counting rule | 1 | 0 |
| 6. which identical rest is extra (tie-break) | declared counting rule | 1 | 1 |
| total | | 57 | 2 |

- **granularity**: The annotator recorded each dropped note by its digit only; under the declared units a dropped note also loses its octave dots, underlines and dashes, which the comparison lists, one report each. Paper: "(47 reports)".
- **annotator omission or slip**: A unit the declared counting rules prescribe that the annotator did not record, or recorded at the wrong place; the comparison is right. Paper: "eight annotator omissions or slips" (the comparison-only units).
- **declared counting rule**: The two sides differ because of a rule the comparison declares (equal unit weights for a re-spelt rest; a fixed tie-break among identical notes), not because either misread the page. Paper: "two declared counting rules" (the comparison-only units).

## The ten further reports that are not granularity, and the annotator's two

| Units | Output | Recognizer | Side | Category | Location | Reported by | Class | Reading |
|---:|---|---|---|---|---|---|---|---|
| 1 | N1-01 (test20-12) | dolce | FN | dash | `a19` | comparison only | 5 | dolce writes the final '0 -' (a rest held by one dash) as '0 0'. The annotator counted one extra rest (note: 休止符语义规则问题, 'question of the rest rule'); the declared units count the extra digit and the lost dash, two units at equal weight. This is the dash. |
| 1 | N1-01 (test20-12) | dolce | FP | digit | `p18` | comparison only | 6 | The output ends '0 0 0' for the reference's '0 0 -'. Three alignments have the same cost; the declared tie-break names p18 as the extra rest, the annotator p20 (see the item at p20). The counts are the same either way; this choice is also the 2 of 83 pairings on which the two sides differ. |
| 1 | N1-01 (test20-12) | dolce | FP | digit | `p20` | annotator only | 6 | The annotator's extra rest; the comparison's is p18 (see the item at p18). |
| 1 | N1-03 (test20-06) | renaissance-t0.70 | FN | accidental | `a4` | annotator only | 4 | a4 is a rest. The annotator's missing sharp is the one on a7 (see the item at a7), written at the wrong note. |
| 1 | N1-03 (test20-06) | renaissance-t0.70 | FN | accidental | `a7` | comparison only | 4 | The printed sharp is on a7 (sharp 4); the output has no sharp there. The annotator recorded this missing sharp at a4 (see the item at a4). |
| 1 | N1-04 (test20-04) | renaissance-t0.70 | FN | barline | `a17\|a18` | comparison only | 3 | The barline before the final rest a18 is printed, partly covered by the end of the hairpin and the fff. Reference and comparison have it missing from the output; the annotator did not record it. |
| 6 | N1-05 (test20-16) | orpheus-cnn | FP | dash | `p3` | comparison only | 2 | Output p3, paired with reference a2 (a rest with three dashes), carries nine dashes. The six beyond a2's three match in number the dashes of the dropped notes a10 and a11 (three each), which OrpheusNet wrote after its last detected note. A dash counts on its note, so these are six extra dashes at p3 (the six missing at a10 and a11 are class 1). The annotator did not list them. |

## Granularity: the units of dropped notes (class 1)

| Output | Reference note | Units the comparison lists | Count |
|---|---|---|---:|
| N1-05 (test20-16) | `a3` | octave_up 1 | 1 |
| N1-05 (test20-16) | `a4` | octave_up 1, underline 1 | 2 |
| N1-05 (test20-16) | `a5` | octave_up 1, underline 1 | 2 |
| N1-05 (test20-16) | `a6` | octave_up 1, underline 1 | 2 |
| N1-05 (test20-16) | `a7` | octave_up 1, underline 1 | 2 |
| N1-05 (test20-16) | `a8` | octave_up 1, underline 1 | 2 |
| N1-05 (test20-16) | `a9` | octave_up 1, underline 1 | 2 |
| N1-05 (test20-16) | `a10` | octave_up 1, dash 3 | 4 |
| N1-05 (test20-16) | `a11` | octave_up 1, dash 3 | 4 |
| N1-06 (test20-11) | `a5` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a6` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a7` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a8` | octave_up 2, underline 1 | 3 |
| N1-06 (test20-11) | `a9` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a10` | octave_up 2, underline 1 | 3 |
| N1-06 (test20-11) | `a11` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a12` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a13` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a15` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a16` | octave_up 1, underline 1 | 2 |
| N1-06 (test20-11) | `a17` | octave_up 1, underline 1 | 2 |
| | | total | 47 |
