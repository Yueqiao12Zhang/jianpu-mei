# Every number in the paper: where it comes from and how to reproduce it

`python src/repro/paper_numbers.py` checks each number below against the files of this release and exits 1 if one
differs (`results/paper_numbers.txt` is its output; `--build` makes it read freshly reproduced outputs in `build/`).
"Recomputed" means a command in this release produces the number from released inputs. "Recorded" means the number
needs material this release does not contain (a recognizer's output); the file holds the recorded result.

Commands are run from the release folder after the installation steps in `README.md`; `PY=.venv/bin/python`.

**Update of 2026-12-14.** The dizi sign readings were checked with a dizi teacher (a consultation). One record was
removed (`madi_p0135`: the technique name 装饰性滑音, which has no printed sign; the teacher reads the figure as grace
notes with a slide) and three notes were added (`madi_p0083`, `madi_p0134`, `madi_p0135`, each beginning
"经笛子老师核对，2026-12-14"). The dizi numbers below are those of the updated paper: 92 → 91 annotations, 51 → 50
single-note marks, 26 → 25 sign types, 55 → 54 `annot`, 248 → 247 controlled errors, 143 → 142 single-note errors.

## Figure 1 (What a Western Reduction Loses)

| Paper | Number | Source | Status |
|---|---|---|---|
| Fig. 1 caption | EER 0/10 reference events | `results/fig1/T04_metrics.json` (`metrics.EER`) | recorded |
| Fig. 1 caption | JNER 5/(27+22): 5 errors over 27 reference and 22 output signs | same file: `FP + FN` = 0 + 5, `N_G` = 27, `N_P` = 22 | recorded |
| Fig. 1 caption | 27 = 10 digits + 10 octave dots + 2 dashes + 5 inner barlines (header and outer barlines excluded) | same file, `metrics.groups` | recorded |
| Fig. 1 caption, text | OMR-NED 32/40 converted symbols | same file (`metrics.OMR_NED`) | recorded |
| Text | "drops the five barlines inside the line" | same file, `objects` (5 missed boundaries) | recorded |

The reference is `encodings/gt30/dev10-07.w.json` (and `.mei`). The recognizer's output it was compared with is not
distributed (README, "Not included"), so these numbers cannot be recomputed here.

## Does the Printed View Locate Real Errors? (six real outputs)

| Paper | Number | Source | Status |
|---|---|---|---|
| "81 of 83 cases" | note correspondence: TP 81, FN 2 | `results/n1/summary.json` → `totals.alignment_pairs` | recorded |
| "on the kind of every shared error" | 61/61 categories at shared locations | `totals.category_accuracy` | recorded |
| "60 of the annotator's 62 errors" | error tokens TP 60, FN 2 | `totals.tokens_end_to_end.all` | recorded |
| "Its 57 further reports" | FP 57 (reported by the comparison only) | same | recorded |
| "(47 reports)" | units of notes the recognizer dropped: 21 (N1-05) + 26 (N1-06) | `samples[].token_rows` with reason `anchor_missing`; class 1 of `results/n1/report.md` §4 | recorded |
| "eight annotator omissions or slips, two declared counting rules" | 8 = 6 dashes hung on another note + 1 half-covered barline + 1 misplaced sharp; 2 = rest re-spelling + tie-break among identical rests | `results/n1/report.md` §4, classes 2–4 and 5–6 (counts also in `token_rows`) | recorded |

The counts are recomputed by `paper_numbers.py` from `summary.json`; the classification into "omission" and
"declared rule" is the reading in `report.md` §4. The six outputs and the locked label files are not distributed.

## What Dizi Technique Signs Require

| Paper | Number | Source | Command | Status |
|---|---|---|---|---|
| "15 short excerpts" | 15 | `encodings/dizi15/*.w.json` | — | recomputed |
| "91 technique annotations … 50 … 23 … 7 … 11" | marks on one note 50, spans 23, grace groups 7, between notes 11 | `encodings/dizi15/*.w.json` (marks) and `*.case.json` (relations); also `results/dizi_case/inventory_types.csv` | `$PY src/repro/case_study.py --out build/dizi_case` | recomputed |
| "covers only 19 of our 25 sign types" | 25 distinct type names (上滑音 occurs both as a single-note mark and as a span), 19 of them in the examination book's legend | `results/dizi_case/inventory_types.csv` (`type`, `in_vocabulary`) | same | recomputed |
| (supporting) | 20 of 26 (recording kind, type) pairs (27 before the update, as worded in `results/dizi_case/report.md` §3) | same | same | recomputed |
| "37 annotations use MEI elements" | slur 13, breath 10, graceGrp 7, tie 3, mordent 2, trill 1, artic 1 | `encodings/dizi15/*.mei` | `$PY src/repro/paper_numbers.py` | recomputed |
| "The other 54 … typed annot" | `annot` with `jp.mark.*` or `jp.scope.*` | same | same | recomputed |
| Listing 1 | `madi_p0178`, printed page 168 (PDF page 178 − 10), 1=A, `a12` `a19` `a13` `s6` as shown | `encodings/dizi15/madi_p0178.mei` (lines 92–103) | — | recomputed |

## Why Encode Relations Explicitly?

| Paper | Number | Source | Command | Status |
|---|---|---|---|---|
| "247 technique errors, one per excerpt copy" | 247 perturbations (the 15 digit controls excluded) | `results/dizi_case/perturbations.csv` | `$PY src/repro/case_study.py --out build/dizi_case` | recomputed |
| "Note comparisons caught almost none: EER 0/247, OMR-NED 6/247" | EER 0 of 247 (JNER core also 0 of 247); OMR-NED after conversion 6 of 247 | same (`jner_core_edits`, `eer_edits`, `omr_ned_cost`) | same | recomputed |
| "caught the 142 errors in single-note signs" | 50 deleted + 47 moved + 45 type confused, all charged by the note-by-note technique comparison (`jner_dizi_edits`) | same | same | recomputed |
| "none of the 105 in spans, grace groups, and breaths" | 68 span + 16 grace + 21 gap perturbations, none charged | same | same | recomputed |
| "caught all 247" | `joint_fp_fn` (type + target) or a relation count (`rel_*_fp_fn`) is non-zero for every one | same | same | recomputed |

`perturbations.csv` produced by this release is byte-identical to the file of the paper's run (line endings aside),
and differs from the run before the update only by the row `madi/p0135,mark_drop,m1`.

## Do the Encodings Come Back Intact?

| Paper | Number | Source | Command | Status |
|---|---|---|---|---|
| "the 15 exported excerpts … All passed" | 15/15 pass RNG, the subset and full MEI Schematron, 0 warnings | `results/roundtrip/summary.json` → `by_group.dizi` | `$PY src/repro/roundtrip_v03.py --out build/roundtrip` | recomputed |
| "the only losses were declared: image boxes rounded to whole pixels, derived pitches omitted without a 1= header" | dizi15: 2,584 values, 2,374 equal, 210 declared (148 + 6 boxes rounded; 56 `rel` not written without 1=), 0 undeclared | same | same | recomputed |
| "in the 30 recognizer-test references, which also passed, report-only source tokens" | 30/30 pass; 6,990 values, 0 undeclared; declared: 457 boxes and 515 `src` tokens | `by_group.gt30` | same | recomputed; see note 1 |
| "loaded all 45 files without a warning" | 15 + 30 files loaded, 0 with a log line (both option sets) | `results/verovio/summary.json` | `$PY src/repro/verovio_check.py --out build/verovio` | recomputed |
| "Verovio 6.4.1" | 6.4.1-fbe8f46 | same (`verovio`) | same | recomputed |
| "re-importing its MEI export … recovered every recorded value" | `reader_ok` 15 + 30, no reader errors | same | same | recomputed |
| "declared MEI 6.0-dev" | the `meiversion` of all 52 exports | `results/verovio/summary.json` (`export_meiversion`) | same | recomputed |
| "our earlier profile reversed grace-group @attach" | jp-mei/0.1 and 0.2 | `PROFILE.md` §4.2 | — | documented |

## What Does Not Fit Yet

| Paper | Number | Source | Status |
|---|---|---|---|
| "Some signs could not be recorded as printed. Three act along one held note's dashes … Another, a sign on a grace note" | breath vibrato along dashes (`madi_p0134`), a hairpin under one held note (`madi_p0145`), the after-note (赠音) hook on the last dash (`madi_p0083`, the teacher's reading in the note of mark `m1`); a sign on a grace note (`madi_p0079`) | `results/dizi_case/report.md` §3, item 4 (before the update, the 赠音 hook counted as a sign on a grace note); `encodings/dizi15/madi_p0083.w.json` | documented |
| "the 54 annotated techniques" | as above | `encodings/dizi15/*.mei` | recomputed |
| "six outputs", "15 dizi excerpts from two books" | as above | — | — |
| "with sign readings checked by a dizi teacher" | the 27 sign readings of the earlier annotation version (printed form, reading, recorded note(s)), checked in a consultation on 2026-12-14; two readings revised (装饰性滑音, the 赠音 hook) | notes beginning "经笛子老师核对，2026-12-14" in `encodings/dizi15/madi_p0083`, `_p0134`, `_p0135` and four rows of `encodings/legend/dizi_marks.json` | documented |

## Profile Schematron (task A; for the planned revision of the text)

| Number | Source | Command | Status |
|---|---|---|---|
| 13 rules (P1–P13), 60 assertions | `schema/jp-mei-0.3.sch` | — | recomputed |
| 92/92 files of this release pass all four layers, 0 errors, 0 warnings | `results/profile_check/summary.md`, `results.json` | `$PY src/repro/profile_check.py --out build/profile_check` | recomputed |
| 41 broken copies, each rejected through its own rule; 38 of them valid MEI 5.1 | `results/self_test.txt` | `$PY src/mei/validate.py --self-test` | recomputed |

The working repository's run checked 101 files: these 92 plus 9 files written by the annotation tool that have the
same content as 9 of the dizi excerpts (not part of this release). Both counts pass with 0 errors and 0 warnings.

## Notes

1. **The two groups have different declared losses.** The excerpts lose rounded image boxes and the derived pitch
   of the 11 excerpts without a 1= header (the profile spells a pitch only from the header). The 30 references all
   have a 1= header, so no pitch is lost; instead the round trip drops their 515 `src` source tokens (the
   recognizer-side text a reference note came from, used only in reports; `PROFILE.md` §3, "not carried"). The
   excerpts have empty `src`, so that loss does not show there. Both are declared, so "0 undeclared differences" holds
   for both. (The paper's text before 2026-12-14 listed the excerpts' two losses for both groups; it now lists them
   separately.)
2. Numbers that are citations, not results of this work, are not listed ("hundreds of thousands of jianpu scores",
   the 2025 national standard).
3. The statement that one recognizer's MusicXML export writes C♭ for ♭7 under 1=D is a finding on that
   recognizer's output, which is not distributed. `encodings/examples/accidental.mei` shows how the profile encodes
   the case.
4. No number in the text was left without a source.
