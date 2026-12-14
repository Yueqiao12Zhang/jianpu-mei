# Figure 1 recomputed

Reference `encodings/gt30/dev10-07.w.json`; scored with the release's code (`python src/repro/fig1.py`); music21 10.5.0, musicdiff 5.2.

| Prediction | EER | JNER | OMR-NED | Same as the paper | Differences from the reference |
|---|---|---|---|---|---|
| (paper, Figure 1) | 0/10 | 5/(27+22) | 32/40 | | |
| `encodings/fig1/dev10-07.renaissance.w.json` | 0/10 | 5/(27+22) | 32/40 | yes | inner barline \| after note 2: missing; inner barline \| after note 3: missing; inner barline \| after note 5: missing; inner barline \| after note 7: missing; inner barline \| after note 9: missing; end_barline: \| -> None; tonic: C -> None; meter: 2/4 -> None |
| `encodings/fig1/dev10-07.no-inner-barlines.w.json` | 0/10 | 5/(27+22) | 32/40 | yes | inner barline \| after note 2: missing; inner barline \| after note 3: missing; inner barline \| after note 5: missing; inner barline \| after note 7: missing; inner barline \| after note 9: missing |
| controlled example, also without end barline, 1= and meter (in memory) | 0/10 | 5/(27+22) | 32/40 | yes | inner barline \| after note 2: missing; inner barline \| after note 3: missing; inner barline \| after note 5: missing; inner barline \| after note 7: missing; inner barline \| after note 9: missing; end_barline: \| -> None; tonic: C -> None; meter: 2/4 -> None |

Every prediction above has the same JNER errors, unit counts and musicdiff edits:

- JNER errors: FN barline `|` at a2|a3; FN barline `|` at a3|a4; FN barline `|` at a5|a6; FN barline `|` at a7|a8; FN barline `|` at a9|a10
- JNER units by group (reference / prediction): digit 10/10, octave 10/10, accidental 0/0, rhythm 2/2, boundary 5/0
- musicdiff edits, OMR-NED cost 32 over 20 + 20 symbols (`insbar`: a reference measure inserted, `notedel`: a predicted note deleted): insbar ['[G5]2'] (2); insbar ['[A5]4', '[A5]4'] (4); insbar ['[G5]4', '[G5]4'] (4); insbar ['[C5]4', '[C5]4'] (4); insbar ['[D5]2'] (2); notedel [D5]2 (2); notedel [C5]4 (2); notedel [C5]4 (2); notedel [G5]4 (2); notedel [G5]4 (2); notedel [A5]4 (2); notedel [A5]4 (2); notedel [G5]2 (2)

Recognizer output against the recorded scores (`results/fig1/T04_metrics.json`): all equal.

Checks: all passed.
