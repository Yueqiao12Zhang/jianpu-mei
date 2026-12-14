# Dizi case study v01: report

> **Update of 2026-12-14.** This report describes the run of 2026-11-27, before the dizi sign readings were
> checked with a dizi teacher. The CSV and JSON files in this folder come from the rerun after that check, in which
> one record is gone: the technique name 装饰性滑音 on the main note of `madi/p0135` (the teacher reads the figure as
> grace notes with a slide; its printed parts, the grace group and the one arched slide line, stay recorded). So read
> 92 → 91 technique objects, 51 → 50 marks on notes, 27 → 26 (kind, type) pairs (20 of them in the kaoji legend), and
> 248 → 247 perturbations (51 → 50 marks deleted; the 143 mark errors become 142). Every other count, and every
> statement about how the metrics respond, is unchanged. The teacher also placed the 赠音 hook of `madi/p0083` on the
> last beat's dash, not on the after-grace note (§3, item 4), and the question of §3, item 5 is settled for
> 装饰性滑音: its name, which has no printed sign of its own, is no longer recorded as a mark.

- **Date:** 2026-11-27.
- **Protocol:** `README.md`, written before the run.
- **Numbers:** `out/summary.md`, `out/inventory_*.csv`, `out/perturbations.csv`, `out/mei_check.json` and
  `out/inputs.json` (the input file hashes). They are all produced by one run of `src/case_study.py`.
- **Scope:** this is a case study (CLAUDE.md E4), not a statistical sample, and no OMR system was run.

## 1. Material

- **Excerpts:** 15, chosen by the author to cover techniques.
  - Two come from 《中国笛子考级曲集》 (kaoji p0013, p0025).
  - Thirteen come from 马迪《笛子基础教程》 (madi p0075–p0187). Page numbers are PDF pages.
  - Most madi excerpts are the tutorial's own examples. Five are a single note: p0079, p0133, p0134, p0135
    and p0145.
  - Two excerpts join two snippets of the same page that are not adjacent (p0083, p0084). The bar line
    between the snippets is the one printed after the first snippet. This does not matter for the controlled
    errors here; real system output would have to be cut the same way.
- **Annotation:** by the author in the review tool. All 15 are `checked`.
- **Size:**
  - 150 anchors: 145 notes and 5 rests.
  - 29 bar lines.
  - 422 `core` units: 150 digits, 29 upper and 28 lower octave dots, 2 accidentals, 155 underlines,
    8 augmentation dots, 21 dashes and 29 bar lines.
  - 92 technique objects: 51 marks on notes, 23 scopes, 7 grace groups (8 grace notes) and 11 gap marks.
- **Derived pitch and duration:** 13 references carry them (the author used 重算 rel/dur). For p0178 and p0187
  the analysis derived them in memory with the tool's default rule. The GT files were not changed.

## 2. The general jianpu scoring applies

- **No tonic needed.** The `core` tokens come from the written fields only, so scoring them needs no tonic.
  11 of the 15 excerpts have no 1= header in their annotation.
- **Derived content is needed by three parts:** EER, the OMR-NED conversion, and the content preference of
  the alignment. All three were run on content derived from the written fields.
- **Control: one wrong digit** (15 excerpts).
  - JNER `core` charges 2 edits, as specified: one FN and one FP.
  - SER_written charges 1 and EER charges 1.
  - OMR-NED after conversion costs 4–8 musicdiff edits, with one exception.
- **The exception, madi p0075.** The excerpt is two identical bars, `7̣7̣7̣7̣ | 7̣7̣7̣7̣`.
  - Changing the first note cost 24.
  - musicdiff 5.2 deleted the edited bar and inserted a reference bar (12 + 12) instead of editing one note.
    The two reference bars are identical, so the unchanged bar can be paired with either of them.
  - This is observed behaviour of the pinned baseline on a repeated bar. It was not investigated further.
- **Normalized scores of very short excerpts are coarse.** The same single digit error gives JNER `core` 1.000
  on p0135 (its only unit is the digit) and 0.012 on p0013 (86 units). For the one-note examples, the edit
  counts are the meaningful numbers.

## 3. Technique vocabulary requirements

27 (recording kind, type) pairs occur (`out/inventory_types.csv`):

| recorded as | types (count) | in the kaoji-legend vocabulary? |
|---|---|---|
| mark on a note (51) | 吐音 12, T 10, K 4, 打音 5, 叠音 5, prall 2, 上历音, 剁音, 花舌, 指揉音, 气震音, 装饰性滑音, 赠音, 上滑音, trill, accent, f, mp, decresc | all except T, K, prall, 指揉音, 气震音, 装饰性滑音, 赠音 |
| scope (23) | slur 13, 下滑音 4, tie 3, 上滑音 3 | yes |
| grace group (7) | 单倚音 6, 复倚音 1 | yes |
| gap mark (11) | breath 10, 循环换气 1 | yes |

What the excerpts show:

1. **Four kinds of record are needed, and v0.1 scores almost none of them.**
   - The four kinds are marks on a note, scopes, grace groups and gap marks.
   - JNER v0.1 scores only marks of three Western types. Of the 92 technique objects, one is in a v0.1
     category: the `trill` in p0176.
   - The OMR-NED conversion keeps the same one.
   - None of the three adapters declares any of these types, and none outputs relations.
2. **A vocabulary from one book's legend does not cover another book.**
   - The kaoji legend (36 types, D22) covers 20 of the 27 pairs. Twenty of the 92 objects fall outside it.
   - Madi has its own notation:
     - tonguing syllables **T / K** where kaoji prints ▼;
     - a hook under the after-grace for **赠音**;
     - ⊖ with a wavy line for **指揉音** (the book defines this sign);
     - wavy lines in place of prolongation dashes for **气震音**;
     - grace notes plus a slide arrow for **装饰性滑音**.
   - Each new source needs its own legend check before annotation.
3. **The printed shape alone does not fix the technique.**
   - Within madi, a short wavy line above a note is recorded as `prall` (上波音 in general theory; the author
     hears it as close to a short trill, D31). A wavy line in place of dashes is 气震音 (p0134). The shapes are
     alike; only the position tells them apart.
   - Across the two books, tonguing is ▼ in kaoji, where single or double is often undetermined (`吐音`, D22),
     but explicit T / K syllables in madi.
   - The evaluation therefore needs the printed class as the unit. The interpretation goes in a separate field.
     The vocabulary keeps the two apart: `type` is the printed class, and `src` and the note carry the reading.
4. **Representation limits found, not fixed:**
   - **Marks on grace notes.** The T above the grace note in p0079 cannot be recorded. The 赠音 hook belongs to
     the after-grace in p0083 but is recorded on the main note.
   - **A technique on part of a sustained note.** In p0134, 气震音 is printed on beats 3–4, on dashes 2 and 3.
     It is recorded on the note; the position stays in the author's description only.
   - **A hairpin under one note with dashes** (p0145). A scope needs two notes.
   - **Scopes that leave the excerpt.** The slur over the second snippet of p0084 is not recorded.
   - **Fixed during the study (D31):** a gap mark after after-grace notes (the breath after the 赠音, p0083), and
     循环换气 as a gap mark (p0145).
5. **A rule is needed for technique names whose print is already recorded.**
   - In p0135, 装饰性滑音 is recorded as a mark on the main note, and its printed parts are recorded as well:
     two grace notes and a 下滑音 scope.
   - If the mark has no printed sign of its own, a recognizer that reads the grace notes and the arrow
     correctly would still be charged for not naming the technique.
   - Compare 上历音 in p0079: its "/" stroke is a sign of its own.
   - Whether a technique name without its own sign counts as a unit is a question for v0.2.

## 4. Which metric sees which technique error

Each technique error was injected once per object, with everything else unchanged: 248 perturbations, plus
15 digit controls. The cells give how many perturbations the metric charges, and the costs it charges.

| error | n | JNER `core`, EER | OMR-NED | JNER `core+dizi`, SER_written | mark presence | MarkJoint | relation F1 |
|---|---:|---|---|---|---|---|---|
| mark deleted | 51 | 0 | 1 (trill) | 51 (1) | 51 (1) | 51 (1) | 0 |
| mark on the wrong note | 47 | 0 | 1 (trill) | 47 (2) | **0** | 47 (2) | 0 |
| mark type confused | 45 | 0 | 4 (trill/prall, accent→staccato) | 45 (2; SER 1–2) | 45 (2) | 45 (2) | 0 |
| scope endpoint / type / deleted | 22 / 23 / 23 | 0 | 0 | 0 | 0 | 0 | all (2 / 2 / 1) |
| grace group moved / digit / deleted | 2 / 7 / 7 | 0 | 0 | 0 | 0 | 0 | all (2 / 2 / 1) |
| gap mark moved / deleted | 10 / 11 | 0 | 0 | 0 | 0 | 0 | all (2 / 1) |
| control: one digit | 15 | all (JNER 2, EER 1) | all (4–24) | all (2; SER 1) | 0 | 0 | 0 |

- **JNER `core` and EER charge none of the 248 technique errors.** This is by definition: `core` has no
  technique category.
- **OMR-NED after the Western conversion charges 6 of the 248.** All six involve `trill` or `staccato`, the
  only marks the conversion keeps:
  - in p0176, the trill deleted or moved, and trill ↔ prall;
  - in p0187, prall → trill and accent → staccato.

  Every dizi-specific error is lost in the conversion, as `LOST_IN_CONVERSION` declares.
- **A technique-aware token score sees all 143 mark errors but none of the 105 scope, grace and gap errors.**
  This covers the exploratory `core+dizi` scope and SER_written on the same categories. Its count cannot tell
  a misread mark from a misplaced one: both cost 2.
- **Mark presence and MarkJoint separate recognition from attachment.**
  - A mark on the wrong note costs 0 in presence and 2 in MarkJoint.
  - A confused type costs 2 in both.

  Reporting the two together tells "recognised but misplaced" from "misread" (spec §7.2). A single token score
  does not.
- **The relation F1 is the only measure of the 105 relation errors.** It is a new diagnostic in this
  experiment, not part of JNER.
  - Costs: a moved endpoint 2, a changed type 2, a deleted relation 1.
  - Grace notes are not anchors, so a wrong grace digit is not a `core` error. It is visible only here, as a
    changed grace relation.
  - Deleting a grace group also deletes the slides and the breath that name its notes, so those are charged
    too: 3 scopes and 1 gap mark.
- **No alignment was ambiguous.** The perturbations keep every anchor, so the mapping is the identity.

What this does not show:

- **Real OMR behaviour.** No available system outputs these techniques, so on real output today every
  technique object would count as missing under any technique-aware scope.
- **Independent evidence.** The counts agree with the injected edits by construction. They check the
  implementation against the specification on authentic material; they are not evidence of musical validity.

## 5. MEI profile

- **Validity:** all 15 excerpts pass RNG and the Schematron subset.
- **Read-back:** equal to the input, apart from declared losses:
  - bbox rounding;
  - notes and `src`;
  - `rel` for the 11 excerpts without a 1= header. The profile spells a derived pitch only from the header
    (`docs/mei_profile.md` §3).
- **D31:** the breath after the after-grace in p0083 reads back.
- **Tool fix:** the review tool listed the `rel` losses as read-back differences. It now lists them as declared
  losses, as the profile states.
- **Still paused:** the table of how each technique type is preserved (D25).

## 6. Limits

- **The material:**
  - 15 excerpts, from 2 books, with 1 annotator, chosen for coverage;
  - mostly tutorial examples, some of them a single note;
  - not a sample of dizi repertoire.
- **The interpretations** (prall vs 颤音, the meaning of T / K, 装饰性滑音) are the author's reading of the
  books. No dizi specialist has checked them.
- **Exploratory choices.** The counterpart table, the `core+dizi` scope and the relation F1 are choices of this
  experiment. They are not JNER v0.1 and not a v0.2 proposal.
  - The relation F1 has no unit tests of its own.
  - Its checks in the script: every reference scores 0 against itself, and each prediction is a valid case
    record.
