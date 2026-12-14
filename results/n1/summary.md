# N1 attribution audit — summary (generated)

Locked outputs: 6 of 6. JNER freeze `jner-v0.1-f84cffdddac1`. FP = reported by JNER but not by the annotator; FN = found by the annotator but not reported by JNER. Author diagnostic on a small sample; not a preference study.


## Totals (micro over locked outputs)

- Correspondence (pairs): TP 81 · FP 2 · FN 2 · P 0.976 · R 0.976 · F1 0.976
- Correspondence, human alternatives accepted: TP 81 · FP 2 · FN 2 · P 0.976 · R 0.976 · F1 0.976
- Error tokens end to end: TP 60 · FP 57 · FN 2 · P 0.513 · R 0.968 · F1 0.670
- Error tokens without ambiguous/uncertain locations: TP 60 · FP 57 · FN 2 · P 0.513 · R 0.968 · F1 0.670
- Error tokens under the human correspondence: TP 61 · FP 56 · FN 1 · P 0.521 · R 0.984 · F1 0.682
- Category accuracy under the human correspondence: 61/61 = 1.0

## End-to-end tokens by category / side / location

| block | TP | FP | FN | P | R | F1 |
|---|---|---|---|---|---|---|
| all | 60 | 57 | 2 | 0.513 | 0.968 | 0.670 |
| category:digit | 23 | 1 | 1 | 0.958 | 0.958 | 0.958 |
| category:octave_up | 6 | 23 | 0 | 0.207 | 1.000 | 0.343 |
| category:octave_down | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| category:accidental | 2 | 1 | 1 | 0.667 | 0.667 | 0.667 |
| category:underline | 1 | 18 | 0 | 0.053 | 1.000 | 0.100 |
| category:aug_dot | 0 | 0 | 0 | null | null | null |
| category:dash | 0 | 13 | 0 | 0.000 | null | 0.000 |
| category:barline | 27 | 1 | 0 | 0.964 | 1.000 | 0.982 |
| side:FN | 58 | 50 | 1 | 0.537 | 0.983 | 0.695 |
| side:FP | 2 | 7 | 1 | 0.222 | 0.667 | 0.333 |
| location:anchor | 33 | 56 | 2 | 0.371 | 0.943 | 0.532 |
| location:gap | 27 | 1 | 0 | 0.964 | 1.000 | 0.982 |

## Per output

| id | system | frag | frozen counts reproduced | pairs | tokens end to end | under human alignment |
|---|---|---|---|---|---|---|
| N1-01 | dolce | test20-12 | True | TP 17 · FP 2 · FN 2 · P 0.895 · R 0.895 · F1 0.895 | TP 1 · FP 2 · FN 1 · P 0.333 · R 0.500 · F1 0.400 | TP 2 · FP 1 · FN 0 · P 0.667 · R 1.000 · F1 0.800 |
| N1-02 | dolce | test20-17 | True | TP 20 · FP 0 · FN 0 · P 1.000 · R 1.000 · F1 1.000 | TP 6 · FP 0 · FN 0 · P 1.000 · R 1.000 · F1 1.000 | TP 6 · FP 0 · FN 0 · P 1.000 · R 1.000 · F1 1.000 |
| N1-03 | renaissance-t0.70 | test20-06 | True | TP 19 · FP 0 · FN 0 · P 1.000 · R 1.000 · F1 1.000 | TP 13 · FP 1 · FN 1 · P 0.929 · R 0.929 · F1 0.929 | TP 13 · FP 1 · FN 1 · P 0.929 · R 0.929 · F1 0.929 |
| N1-04 | renaissance-t0.70 | test20-04 | True | TP 18 · FP 0 · FN 0 · P 1.000 · R 1.000 · F1 1.000 | TP 9 · FP 1 · FN 0 · P 0.900 · R 1.000 · F1 0.947 | TP 9 · FP 1 · FN 0 · P 0.900 · R 1.000 · F1 0.947 |
| N1-05 | orpheus-cnn | test20-16 | True | TP 2 · FP 0 · FN 0 · P 1.000 · R 1.000 · F1 1.000 | TP 14 · FP 27 · FN 0 · P 0.342 · R 1.000 · F1 0.509 | TP 14 · FP 27 · FN 0 · P 0.342 · R 1.000 · F1 0.509 |
| N1-06 | orpheus-cnn | test20-11 | True | TP 5 · FP 0 · FN 0 · P 1.000 · R 1.000 · F1 1.000 | TP 17 · FP 26 · FN 0 · P 0.395 · R 1.000 · F1 0.567 | TP 17 · FP 26 · FN 0 · P 0.395 · R 1.000 · F1 0.567 |

## Disagreements (provisional automatic class; final reading in report.md)

- N1-01 FN dash @ a19: annotator 0, JNER 1 ({'missing': 1}) → alignment differs here
- N1-01 FP digit @ p18: annotator 0, JNER 1 ({'anchor_extra': 1}) → alignment differs here
- N1-01 FP digit @ p20: annotator 1, JNER 0 (—) → alignment differs here
- N1-03 FN accidental @ a4: annotator 1, JNER 0 (—) → content / counting (to explain)
- N1-03 FN accidental @ a7: annotator 0, JNER 1 ({'unsupported': 1}) → content / counting (to explain)
- N1-04 FN barline @ a17|a18: annotator 0, JNER 1 ({'missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a3: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a4: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN underline @ a4: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a5: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN underline @ a5: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a6: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN underline @ a6: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a7: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN underline @ a7: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a8: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN underline @ a8: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a9: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN underline @ a9: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN octave_up @ a10: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN dash @ a10: annotator 0, JNER 3 ({'anchor_missing': 3}) → content / counting (to explain)
- N1-05 FN octave_up @ a11: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-05 FN dash @ a11: annotator 0, JNER 3 ({'anchor_missing': 3}) → content / counting (to explain)
- N1-05 FP dash @ p3: annotator 0, JNER 6 ({'extra': 6}) → content / counting (to explain)
- N1-06 FN octave_up @ a5: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a5: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a6: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a6: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a7: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a7: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a8: annotator 0, JNER 2 ({'anchor_missing': 2}) → content / counting (to explain)
- N1-06 FN underline @ a8: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a9: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a9: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a10: annotator 0, JNER 2 ({'anchor_missing': 2}) → content / counting (to explain)
- N1-06 FN underline @ a10: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a11: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a11: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a12: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a12: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a13: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a13: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a15: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a15: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a16: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a16: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN octave_up @ a17: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
- N1-06 FN underline @ a17: annotator 0, JNER 1 ({'anchor_missing': 1}) → content / counting (to explain)
