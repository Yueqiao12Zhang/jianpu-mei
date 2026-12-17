# Six-output audit and held-note tests

Run the commands below from the package root after following the installation instructions in the main README. Use the supplied dependency versions, enable Python assertions, and install the schema and validator tools. The checked source records, scoring code, and locked labels in the parent package stay frozen.

## Table 1 and Figure 1

```sh
.venv/bin/python -B src/repro/n1.py --out build/n1
.venv/bin/python -B revision/audit.py build/n1/n1.json > build/audit.csv
diff -u revision/audit.csv build/audit.csv
.venv/bin/python -B src/repro/fig1.py
```

[Table 1 data](audit.csv) include all six outputs. [The manifest](../encodings/n1/manifest.json) records the draw, seed 20261203, exclusions, and lock hashes. Each system contributed two different rendered lines with at least one counted discrepancy. The systems saw different samples. These rows cannot rank systems. The paired events are unmerged notes and rests. EER merges adjacent rests. Its denominator can therefore differ from the event column. The EER, JNER, and OMR-NED numerators and denominators are provided for transparency. For JNER divide unmatched by the sum of reference and output sign counts. The 30 input references are rendered fragments (jianpu-ly 1.891, LilyPond 2.24.4, 150 dpi). The rendered lines and recognizers are not included. Reproduction starts from archived transcriptions.

The Renaissance runs used commit eac23f5 and a 0.70 digit threshold. See the provenance in each output. Figure 1 uses dev10-07, outside the six-output audit. It redraws the two written records with the header and outer barlines suppressed. Our music21 conversion in src/jianpu_eval/jner/baselines.py retains the supplied measure boundaries. Changing that conversion can change OMR-NED. The same file names the information lost during conversion.

### Symbol counts and a header-only change

The fixed conversion uses music21 10.5.0 and musicdiff 5.2 with DecoratedNotesAndRests and Barlines. The printed barlines separate six reference measures. The prediction has one measure. In this example, musicdiff ignores plain, unadorned regular barlines at measure boundaries as separate symbols (see M21Utils in m21utils.py). Each converted note contributes one pitch unit and one notehead unit (AnnNote.notation_size in annotation.py). Both lines have ten such notes. The five inserted measures contain eight notes in total and cost 16. Deleting eight predicted notes costs another 16. This gives 32/(20+20). JNER counts the five internal barlines directly.

Run `.venv/bin/python -B revision/sign_counts.py` to check both denominators and change only the Figure 1 reference tonic from C to D in memory. The 27 signs still match and JNER is zero. The test holds the written notes and derived relative pitches fixed. No input record is overwritten.

### Bounding boxes and source tokens

Run `.venv/bin/python -B revision/box_counts.py` to count, per box, what the MEI export changed in the 15 excerpts and 30 references (fixtures excluded). It finds 612 bounding boxes rounded outward (457 reference notes, 148 dizi notes, 7 grace notes) and 515 omitted source tokens (457 note and 58 mark tokens in the references). The round-trip summaries in results/roundtrip count changed records instead. They give 6 grace-group records, and one of them (madi_p0135, g1) holds two boxes, so 611 records contain 612 boxes. The script only reads results/roundtrip/roundtrip_rows.csv.

For alignment, 81 event pairs belong to both sets of 83. For the error audit, one unit has a side (reference omission or prediction insertion), category, and location. A substitution contributes one unit on each side. Multiset intersection gives 60 shared units, 57 additional reports, and two missed labels. The locked labels remain unchanged after attributing disagreements. The post hoc classification by the metric designer provides no independent estimate of correctness. The post hoc classifications and all six lines are in [the audit](../results/n1/n1.md).

## Revision 1 of the held-note example

```sh
.venv/bin/python -B revision/check.py build/revision
diff -ru revision/recorded build/revision
```

[Corrected MEI](recorded/madi_p0134.mei) and [corrected written record](recorded/madi_p0134.w.json) replace the older duration in the revision only. Use them with the original case record. One digit plus three extension positions occupies four quarter notes. The generator checks that the only MEI change is dur on a1, then repeats the duration check on a temporary copy of the 45 inputs. All 607 main notes and rests agree. No pitches, targets, or labels changed. The archived 37 checks continue to refer to the original release.

[The timed example](recorded/timed.mei) derives from M134 with the corrected duration, wave regions, a 4/4 meter, and a synthetic following measure solely to anchor the next downbeat. The original prose annotation remains in both copies. The control starts one beat early and deliberately conflicts with it. The generated interval and approximate rectangles are an editorial reading. The added measure and control are excluded from all corpus counts. The earlier exploratory hairpin pair in positions/ is separate from this experiment.

| Pair | Attribute varied | Fixed information |
|---|---|---|
| M83, zengyin | Hook and final dash versus hook and preceding dash in @facs | Same note target and after-grace group |
| M134, breath vibrato | Both waves versus dash and first wave in @facs | Same corrected duration and note target |
| M134, breath vibrato | Beat 3 versus beat 2 in @tstamp | Same wave links, note, and @tstamp2 at the next downbeat |

[Field checks](recorded/fields.csv) compare three independent paths from each input. The Verovio path checks the named links and timestamps after default export. It does not validate MEI 6.0-dev or check every output field. The archived reader and writer produce identical XML within each pair. The experimental adapter adds a structured record per single-note technique annotation. It preserves the ordered references, linked rectangles, target, type, and timestamps. Only those fields are compared. It does not copy the source tree. Unreferenced zones may disappear. The adapter requires stable identifiers, rectangular zones on one surface, and the supported local annotation type. The script rejects an unresolved reference. This is a regression test of six examples with two source excerpts. It cannot establish the correct musical interpretation or general software interoperability.

[Checks](recorded/checks.csv) report issue counts on inputs and adapter outputs. All pass the MEI 5.1 grammar and embedded Schematron. The timing examples exceed the local subset's attribute list at @tstamp and @tstamp2. They do not qualify as passing all four archived checks. The two region pairs do pass all four. No changes were made to the archived validators.

## Vocabulary and locations

[The inventory](../TECHNIQUES.md) maps Chinese and other local labels to source contexts and targets. UTF-8 tokens avoid translating two different printed labels to the same generic sign. Consumers need this vocabulary for interpretation. A grace group uses graceGrp and both upper mordents use mordent. The reader interprets jp.acc.none as a known absence, zero as an observed count, and null as unknown. @deg alone cannot recover chromatic alterations. The header gives a tonic, with an assumed octave for playback. Fingering headers, lyrics, chords, and joined underlines are outside this evaluation.

[Source index](sources.csv) lists source PDF page numbers for all 15 excerpts and available rectangles for 148 of 150 main notes and rests. Two M83 entries (a5 and a6) have no rectangle and are left blank. They locate the annotated material even where one page contributes several disjoint examples. Coordinates are in the supplied record's pixel system. No invented printed line numbers or source images are included.
