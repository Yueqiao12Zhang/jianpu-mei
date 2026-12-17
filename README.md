# Digits, Dots, and Dashes: Encoding Printed Jianpu and Dizi Technique Relations in MEI 5.1

Anonymous review materials for MEC 2027. The archived jp-mei/0.3 data and its 37 numerical checks are unchanged. The following additions document the revised manuscript.

- [Revision guide](revision/README.md) covers the manuscript's [Table 1](revision/audit.csv), [corrected duration](revision/recorded/madi_p0134.mei), [timed example](revision/recorded/timed.mei), and the three placement tests. [Figure 1 checks](revision/sign_counts.py) verify the musicdiff denominators and the effect of changing only the tonic header. [Box counts](revision/box_counts.py) give the 612 rounded bounding boxes and 515 omitted source tokens per box; the round-trip summaries count 611 changed records. For replication of the original results, use the frozen encodings. For the corrected exercise use revision/recorded.
- [Technique coverage](results/additional/table1.csv) gives the cumulative detection counts for the 247 controlled changes. The script excludes 15 digit controls. An optional first argument selects a regenerated perturbations CSV.
- [Paired tests](positions/README.md) compare two choices of image regions for each of two held notes. The first two pairs are reused in revision/check.py with an additional onset test. The additional timing pair and exploratory encodings are documented separately.
- [Technique inventory](TECHNIQUES.md) covers 25 types, 26 type–target combinations and 91 annotations.
- [Held-note experiment](extension/README.md) includes six constructed examples, three controls and an XML field comparison after Verovio export.
- [Additional checks](results/additional/README.md) cover duration consistency and technique comparisons under copying and identifier changes.

After installation, run these commands from this directory.

```sh
.venv/bin/python -B src/repro/table1.py
.venv/bin/python -B positions/run.py . build/positions
diff -u positions/recorded/pairs.csv build/positions/pairs.csv
diff -u positions/recorded/results.csv build/positions/results.csv
.venv/bin/python -B src/repro/check_durations.py .
.venv/bin/python -B src/repro/check_technique_controls.py .
.venv/bin/python -B extension/probe.py build/extension
```

## Archived profile and reproduction materials

| File or folder | What it is |
|---|---|
| `PROFILE.md` | the profile: field map, marks and relations, annotation text, validation, round-trip results, open issues |
| `MAPPING.md` | sign-by-sign table: how each jianpu sign is encoded (1=X, rests, facsimile, ties and slurs, underlines, …) |
| `PAPER_NUMBERS.md` | archived profile results → its file, the command that reproduces it, and whether it is recomputed here |
| `ANONYMITY_CHECK.md` | what was changed for anonymity, and the scan of this folder |
| `schema/jp-mei-0.3.sch` | the profile's own ISO Schematron (13 rules) |
| `schema/fetch_tools.sh` | downloads the MEI 5.1 RelaxNG and the Schematron toolchain (not redistributed) and checks their sha256 |
| `src/jianpu_eval/` | the written view W (`jner/model.py`), the MEI writer and reader (`jner/mei.py`), the evaluation code used by the case study (`jner/scoring.py`, `align.py`, `baselines.py`, …) |
| `src/mei/` | `validate.py` (four validation layers), `schematron.py` (Saxon + SchXslt), `roundtrip.py` (value comparison) |
| `src/repro/` | the reproduction scripts (one per result; see below) |
| `tests/test_mei.py` | tests of the writer, reader and validation (31 tests) |
| `encodings/dizi15/` | 15 dizi excerpts from two books: `<name>.mei`, their source records `<name>.w.json` (written view) and `<name>.case.json` (relations), and `<name>.source.json` (page and technique hint) |
| `encodings/gt30/` | 30 recognizer-test references (lines rendered from public-domain scores): `<name>.mei` and `<name>.w.json` |
| `encodings/fixtures/` | 7 hand-authored fixtures for uncertainty and text edge cases (`.mei` and `.json`) |
| `encodings/examples/` | 4 profile examples |
| `encodings/legend/` | the examination book's technique legend as a vocabulary (`dizi_marks.json`, 36 types) and one two-note MEI example per type |
| `encodings/fig1/` | Figure 1's prediction: the recognizer output as converted to the written view (`dev10-07.renaissance.w.json`), and a controlled example made by hand, the reference without its five inner barlines (`dev10-07.no-inner-barlines.w.json`) |
| `encodings/n1/` | the six-output check: the six recognizer outputs as converted to the written view (`<id>.<line>.<recognizer>.w.json`), the annotator's locked labels (`<id>.labels.json`: correspondence and differences), `manifest.json` (samples, references, the scorer's hashes) and `readings.json` (the reading of every disagreement) |
| `results/` | the outputs of the commands below, as run for this release (no images) |

## Requirements

- Python 3.11 or later (this release was run with Python 3.12.4, and its update of 2026-12-14 with 3.11.13; the
  paper's runs used 3.11.13);
- `xmllint` (libxml2; run here with libxml 2.9.13);
- Java 8 or later for the two Schematron layers (run here with OpenJDK 21.0.1, the update with Java 12.0.1; the
  paper's runs used Java 12.0.1);
- `curl`, `unzip`, and `shasum` or `sha256sum`, for `schema/fetch_tools.sh`.

## Install

```sh
sh schema/fetch_tools.sh                  # schema/mei-all.rng, tools/saxon-he-9.9.1-8.jar, tools/schxslt-1.10.1/
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
PY=.venv/bin/python
```

The validation, the round trip and the tests use only the Python standard library; `requirements.txt` adds
music21 10.5.0, musicdiff 5.2 and converter21 4.0.1 (case study, Figure 1), Verovio 6.4.1 (Verovio checks) and
pytest.
`schema/fetch_tools.sh` stops if a download does not match its pinned sha256:

| File | Source | sha256 |
|---|---|---|
| `schema/mei-all.rng` | <https://music-encoding.org/schema/5.1/mei-all.rng> (MEI 5.1, generated 2025-01-22) | `24f0d6e53eebdaf6e85f91f38fccc479bf91a200e15177d5284070cafd3b29bc` |
| `tools/saxon-he-9.9.1-8.jar` | Maven Central `net.sf.saxon:Saxon-HE:9.9.1-8` | `504ad5c71b55a3fd04c5609419b5e51d51b419f26628b4b6254c38766487abdf` |
| `tools/schxslt-1.10.1.jar` | Maven Central `name.dmaus.schxslt:schxslt:1.10.1` | `4f4f21edab7b37f96ad59ae12a344d3510f1092ac46b6d81a4efa0120b73cb58` |

## Validate, test, read back

```sh
$PY src/mei/validate.py --profile encodings/dizi15/*.mei     # four layers on some files; exit 1 if one fails
$PY -m pytest -q tests/test_mei.py                           # 31 passed
$PY src/mei/validate.py --self-test                          # broken copies must be rejected by the right layer
$PY src/repro/encode.py --check                              # the writer reproduces every released MEI file
$PY src/repro/profile_check.py --out build/profile_check     # four layers on all 92 files
$PY src/repro/roundtrip_v03.py --out build/roundtrip         # validation + read back, every value compared
```

The four layers: (1) RelaxNG `mei-all.rng`; (2) a subset of MEI's Schematron rules re-implemented in Python (no
Java); (3) every Schematron rule embedded in `mei-all.rng`, warnings counted as failures; (4) the profile
Schematron `schema/jp-mei-0.3.sch`. `validate.py` without `--profile` runs layers 1–3 (any MEI 5.1 file);
`--no-full` runs layers 1–2 only.

## Reproduce the paper's numbers

```sh
$PY src/repro/fig1.py                                # Figure 1: EER 0/10, JNER 5/(27+22), OMR-NED 32/40 (build/fig1)
$PY src/repro/n1.py                                  # six real outputs: 81/83, 61/61, 60/62, 57, 47, 8 + 2 (build/n1)
$PY src/repro/case_study.py --out build/dizi_case    # 91 technique annotations, 19/25, the 247 controlled errors
$PY src/repro/verovio_check.py --out build/verovio   # Verovio 6.4.1: load, render, export, read back
$PY src/repro/verovio_annot_score.py                 # what Verovio draws for the 54 technique annots
$PY src/repro/paper_numbers.py --build               # archived numerical checks (37/37)
```

`paper_numbers.py` without `--build` checks the same numbers against `results/`. `PAPER_NUMBERS.md` lists each
number with its source. Figure 1 is recomputed from the recognizer output in `encodings/fig1/`; `fig1.py` also
scores the controlled example (same three scores) and checks the result against the recorded one
(`results/fig1/T04_metrics.json`). The six-output check is recomputed from `encodings/n1/` (outputs and the
annotator's locked labels) and the references in `encodings/gt30/`; `n1.py` checks that its scoring code is the
frozen comparison of the paper's run and that the result equals the recorded one (`results/n1/summary.json`), and
writes every disagreement with its reading (`results/n1/disagreements.md`, `.csv`).

## Results of this release (run 2026-12-13, rerun 2026-12-14)

Every command above was run exactly as written, in a new virtual environment, on the files of this folder; their
outputs are in `results/` (absolute paths removed).

**Update of 2026-12-14.** After the dizi sign readings were checked with a dizi teacher, three dizi excerpts changed
(one technique-name record removed, three notes added; `PAPER_NUMBERS.md`), and every command was run again in a new
virtual environment. On that machine pip found no Verovio 6.4.1 package for Python 3.11 and could not build one, so
`verovio_check.py` ran with the same Verovio build (6.4.1-fbe8f46) from another environment. The table gives the
results of the rerun; the third column now compares them with the working repository's rerun after the check.

**Second update of 2026-12-14 (the paper's draft 9.5).** Added: Figure 1's prediction and a controlled example
(`encodings/fig1/`), `src/repro/fig1.py`, which recomputes Figure 1 from them, and `src/repro/verovio_annot_score.py`,
which records what Verovio draws for the technique annots (a check first run on three excerpts, now on all 15).
`paper_numbers.py` now checks 36 numbers. `fig1.py` and `paper_numbers.py` (with and without `--build`) were run in a
new virtual environment made from `requirements.txt` without Verovio (Python 3.11.13); `verovio_annot_score.py` ran
with the same Verovio build as above (6.4.1-fbe8f46). The other commands were not run again: none of their inputs
changed, and none of them reads `encodings/fig1/`.

**Third update of 2026-12-14.** Added: the six recognizer outputs of the six-output check and the annotator's locked
labels (`encodings/n1/`), and `src/repro/n1.py`, which recomputes that section of the paper from them;
`paper_numbers.py` now checks 37 numbers and reads the N1 numbers from `n1.py`'s output. `n1.py` and
`paper_numbers.py` (with and without `--build`) were run in a new virtual environment made from `requirements.txt`
without Verovio (Python 3.11.13); `encode.py --check` (100/100 identical) and `pytest` (31 passed) were run again
there as well, with the same results as before. The other commands were not run again: none of their inputs
changed, and none of them reads `encodings/n1/`.

| Command | Result | Compared with the paper's run |
|---|---|---|
| `pytest` | 31 passed, 0 skipped (`results/pytest.txt`) | — |
| `validate.py --self-test` | exit 0: layers 1–3 reject 8 broken copies as intended; 41 broken copies each rejected by layer 4 through their own rule only, 38 of them valid MEI (`results/self_test.txt`) | same lines as the working repository's run |
| `encode.py --check` | 100 files written, 100 identical to `encodings/` (`results/encode_check.txt`) | — |
| `profile_check.py` | 92/92 files pass all four layers, 0 errors, 0 warnings (`results/profile_check/summary.md`) | the working repository's run: 101/101 (the same 92 plus 9 duplicates of dizi excerpts written by the annotation tool) |
| `roundtrip_v03.py` | dizi15 15/15, gt30 30/30, fixtures 7/7 pass all four layers; 0 undeclared differences (dizi15: 2,584 values, 210 declared losses; gt30: 6,990 values, 972 declared; fixtures: 559 values, 2 declared) (`results/roundtrip/`) | identical headline figures; the 10,133 compared rows differ only in the values of `provenance` and `review` (anonymized), with the same status |
| `case_study.py` | 15 excerpts, 91 technique annotations, 247 perturbations (`results/dizi_case/`) | `perturbations.csv`, `inventory_types.csv`, `inventory_excerpts.csv`, `skipped.csv`, `summary.md` and `mei_check.json` identical (line endings aside). `report.md` is the report of the first run (2026-11-27), with a note on what the update changed |
| `verovio_check.py` | Verovio 6.4.1-fbe8f46: 52/52 files loaded without a log line, export read back with every value, in both option sets (`results/verovio/`) | every count in `summary.json` identical |
| `fig1.py` | recognizer output and controlled example both: EER 0/10, JNER 5/(27+22), OMR-NED 32/40; the controlled example differs from the reference only in its inner barlines; checks passed (`results/fig1/fig1.json`, `fig1.md`) | the recognizer output's scores, unit counts by group, five missing barlines and musicdiff edit list equal the paper's recorded run (`results/fig1/T04_metrics.json`) |
| `verovio_annot_score.py` | Verovio 6.4.1-fbe8f46, default options: 15/15 files loaded in both variants, no log line; of the 54 technique annots, none drawn as encoded; with `score` in `@type`, the 7 spans (`@startid`/`@endid`) drawn as a box (`polygon` + `rect`), the 47 single-note annots (`@plist`) not drawn; no glyph or text (`results/verovio_annot_score.md`, `.json`) | the first run's three excerpts (option `adjustPageHeight`, first page only): the same result for each of their 16 annot rows |
| `n1.py` | the scorer files byte-identical to the frozen comparison (6/6); every output's TP/FP/FN as in the paper's run; 81/83 pairings, 61/61 kinds, 60/62 errors found, 57 further reports, of which 47 granularity, 8 annotator omissions or slips, 2 declared counting rules (`results/n1/n1.json`, `n1.md`; every disagreement in `disagreements.md`, `.csv`) | the recomputed summary equals the recorded `results/n1/summary.json` in every field but the label files' hashes (the recorded hashes are those of the locked files, which held the annotator's name); the generated `summary.md` is identical |
| `paper_numbers.py` | 37/37 numbers agree (`results/paper_numbers.txt`; also with `--build`) | — |

The compiled profile Schematron (`tools/build/jp-mei-0.3.sch.xsl`) contains its compile time, so its sha256
changes on every compile; compare the hash of `schema/jp-mei-0.3.sch`
(`37c6da0ff47d1df141a65927bc9ae2344c8896465cac87ab72054c790bb7c4d3`).

## How this release was made from the working files

- **Encodings.** The source records (`*.w.json`, `*.case.json`, `*.source.json`, `dizi_marks.json`) were copied and
  anonymized (`ANONYMITY_CHECK.md`), and every MEI file was then written from them by the unchanged writer
  (`src/repro/encode.py`). Compared with the files used for the paper, the MEI files differ only in the `extMeta`
  line (dizi15: 15 files, gt30: 30 files, examples: 3 files); the 7 fixtures are byte-identical; the 36 legend
  files differ from their jp-mei/0.1 copies only in the profile name and two `@attach` values, as documented for
  0.3. The anonymized files were validated and read back against the anonymized source records (results above).
  `encodings/fig1/` (2026-12-14, no MEI files): the recognizer output is the written view our adapter wrote in the
  paper's run, with only its `provenance` rewritten (it held no path or name); the controlled example was made from
  the reference by removing its five inner barlines.
  `encodings/n1/` (2026-12-14, no MEI files): the six outputs are the written views our adapters wrote in the paper's
  run, with only their `provenance` rewritten (they held no path or name; the sha256 of each file as used is in
  `manifest.json`); the label files are the locked files with only `reviewer` replaced by "anonymous" and the UTC
  offset removed from their lock time (their locked sha256 is in `manifest.json`); `manifest.json` and
  `readings.json` were written for the release, the readings from `results/n1/report.md` §4.
- **Code.** Our own code only, copied unchanged except for paths: where the scripts find the schema
  (`schema/`), the jars (`tools/`), the code (`src/`), the examples and the legend (`encodings/`), and one comment
  that named a local folder. The reproduction scripts in `src/repro/` are copies of the scripts used for the paper
  with their input and output paths changed; `roundtrip_v03.py` also drops two checks that need the working
  repository (a comparison with the earlier 0.1 writer from the version history, and a check of the frozen scorer)
  and adds the fourth validation layer. Each script's docstring says what changed. Three scripts were written for the
  release (2026-12-14): `fig1.py` scores Figure 1 with the released scoring code, `verovio_annot_score.py` extends
  a three-file Verovio check to all 15 excerpts, and `n1.py` recomputes the six-output check with the analysis of the
  paper's run, copied function by function.
- **Not included.**
  - Page scans, crops, screenshots and PDFs of the two dizi books (under copyright); there are no image files in
    this release. `box` values in `dizi_marks.json` and `@facs` zones refer to those scans.
  - The rendered page images of the 30 references, and the score labels they were rendered from.
  - Third-party recognizers: their code, our patches to them and their models.
  - The recognizers' raw outputs and the line images they read. The recognizer outputs behind the paper's numbers
    are included as their written views, converted by our adapters and not edited: Figure 1's in `encodings/fig1/`
    and the six of the six-output check in `encodings/n1/`, with the annotator's locked labels (both since
    2026-12-14). dolce and OrpheusNet are MIT-licensed; the Renaissance pipeline's repository has no licence file;
    none of them says anything about its outputs.
  - The annotation tool's log, the draft (unlocked) label files, and the protocol document of the six-output check
    (`encodings/n1/manifest.json` summarizes the protocol).
  - The MEI schema and the Schematron jars (downloaded by `schema/fetch_tools.sh`).
- `encodings/*/` texts (`jp.text.note`, `jp.text.basis`, `jp.text.header`, `source.json`) are the annotator's notes as
  written, mostly in Chinese; those that begin "经笛子老师核对，2026-12-14" record a dizi teacher's reading of the
  sign; `projectDesc` in every MEI file names the profile document `docs/mei_profile.md`, which is
  `PROFILE.md` here.

## Licence

Code (`src/`, `tests/`): MIT, see `LICENSE`. Encodings, results, the profile
Schematron and documentation: CC BY 4.0, see `LICENSE-CC-BY-4.0.md`. The
fetched MEI schema, Saxon-HE and SchXslt keep their own licences.
