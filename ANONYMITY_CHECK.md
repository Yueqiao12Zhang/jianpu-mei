# Anonymity check

Run on 2026-12-13 over every file of this folder that git will see (237 files including this one; `.venv/`, `tools/`,
`build/` and the downloaded `schema/mei-all.rng` are excluded by `.gitignore`), both file contents and file names,
case-insensitive. **The words themselves are not listed here, because listing them would identify the authors**;
the author holds the list.

## What was changed (in the release copies only; the working files are unchanged)

| Where | Change |
|---|---|
| `review.checked_by`, `review.disputes[].by`, `source.json` `added_by` (every key `by` or `*_by`) | replaced by `"anonymous"` (W JSON, and therefore the `extMeta` of every MEI file) |
| `provenance.image`, `provenance.label_jly`, `source.json` `page_image` | removed (paths to internal files not in the release) |
| `provenance.source_pdf`, `dizi_marks.json` `source.pdf` | replaced by the book title (`source_book` / `book`), without the local path |
| `dizi_marks.json` `source.image_note` | rewritten: crops not distributed |
| example `note-rest`: `provenance.spec` | a pointer to an internal planning file replaced by "hand-authored: one note and one rest" |
| one code comment (`src/jianpu_eval/jner/adapters.py`) | a local folder name removed |
| program outputs in `results/` | the absolute path of the folder removed |
| `encodings/fig1/dev10-07.renaissance.w.json` (2026-12-14) | `provenance` rewritten: system name and counts kept, the recognizer and the conversion described in words (the working file held no path or name) |
| `encodings/n1/*.w.json` (2026-12-14) | the same for the six outputs of the six-output check (the working files held no path or name) |
| `encodings/n1/*.labels.json` (2026-12-14) | `reviewer` (the annotator's given name) replaced by `"anonymous"`; the UTC offset removed from `updated_at`, which keeps the local time (an offset would hint at a location; the release held none before) |
| `encodings/n1/manifest.json` (2026-12-14) | written for the release: relative paths only; times without UTC offset; the recognizers named as in the paper's text, without the GitHub user names of their repositories |

After the change every MEI file was written again from the anonymized source records, validated in all four layers
and read back against those records (`README.md`, "Results of this release"): 92/92 valid, 0 undeclared
differences.

## Scan: identifying terms (all must be 0)

| Category | Hits |
|---|---:|
| author's name: given name and surname in Latin script, both orders | 0 |
| author's surname in Chinese characters | 0 |
| author's e-mail address and its domain | 0 |
| user name on the other machine where the work was done | 0 |
| university name; laboratory names; research centre and faculty names; city and province | 0 |
| course code and number; the Chinese word for "course" | 0 |
| the word for the thesis advisor (English and Chinese); the laboratory director's names | 0 |
| local user name; computer and host names | 0 |
| name of the file-synchronization software | 0 |
| name of the working repository | 0 |
| absolute paths (macOS and Linux home folders, temporary and system folders) | 0 |
| GitHub user names of the two cited recognizer repositories | 0 |

The author's Chinese given name, the advisor's name and the author's GitHub user name were not available to
the scan; the author searched the folder for them on 2026-12-13 and found 0 hits.

**Rerun on 2026-12-14** after the update for the dizi teacher's check (`PAPER_NUMBERS.md`), over the same 237
files, with the same categories: 0 hits in every category (the word for the advisor occurs only in this file's own
description of the scan, twice). The text added by the update is three annotation notes, four vocabulary notes
(each beginning "经笛子老师核对，2026-12-14"), the update notes in `README.md`, `PAPER_NUMBERS.md` and
`results/dizi_case/report.md`, and regenerated results; it names no person or place. The three words above that
the scan cannot know should be searched again by the author before the next push.

**Second rerun on 2026-12-14**, after the update for the paper's draft 9.5 (Figure 1's prediction and controlled
example in `encodings/fig1/`, `src/repro/fig1.py`, `src/repro/verovio_annot_score.py`, their outputs in `results/`, and
changes to `README.md`, `PAPER_NUMBERS.md`, `paper_numbers.py` and `.gitignore`): over the 245 files git will see
(237 + 8 new), same categories, case-insensitive, contents and file names. The 13 new or changed files: 0 hits in
every category. The whole folder: 0 hits in every category apart from this file's own description of the scan (the
word for the advisor). `.gitignore` now excludes `.DS_Store` files. The three words the scan cannot know should again
be searched by the author before the next push.

**Third rerun on 2026-12-14**, after adding the six-output check (`encodings/n1/`: six outputs, six label files,
`manifest.json`, `readings.json`; `src/repro/n1.py`; six new files in `results/n1/`; changes to `README.md`,
`PAPER_NUMBERS.md`, `paper_numbers.py`, `results/paper_numbers.txt` and `results/n1/report.md`): over the 266 files git
will see (245 + 21 new), same categories, case-insensitive, contents and file names. The 28 new or changed files: 0
hits in every category. The whole folder: 0 hits in every category apart from this file's own description of the
scan (the word for the advisor). This time the author's GitHub user name (from the working repository's remote) was
in the scan as well: 0 hits. The label files' only free text is two notes in Chinese (休止符语义规则问题, 整音多余),
which name no one; the annotator's given name, in their `reviewer` field, was replaced (table above). No timestamp in
the folder carries a UTC offset. The advisor's name (given name and surname) was in the scan as well: 0 hits, in the
folder and in its version history. The author's Chinese given name should again be searched by the author before the
next push.

## Informational (not identifying, left as they are)

- 33 references to internal decision numbers (a "D" and a number) and 6 to internal file names, in code comments, the
  Schematron header comment, the vocabulary notes and a copied report. They name working documents that are not
  in the release; they do not identify anyone.
- 340 mentions of working-repository folders (`experiments/`, `docs/`, `data/`, `scripts/`, `projects/`) in
  docstrings, comments and copied reports. Relative paths only.
- The annotator's free-text notes in the encodings (mostly Chinese) were read; they contain no names.
