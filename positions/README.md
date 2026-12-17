# Where a sign falls on a held note

This experiment uses modified copies of four archived dizi excerpts. The question is whether two distinct choices of a region or onset survive exchange. The examples can test consistency and preservation. They cannot establish the correct performance from page coordinates alone.

## Three paired checks

Each pair of input trees differs in exactly one attribute. The script verifies this by replacing that attribute and comparing the trees. For each pair it inspects the default Verovio export and also tests a separate path from the original input through the existing jp-mei/0.3 reader and writer.

| Source | Single difference | Result |
|---|---|---|
| M83, 赠音 | The same hook region plus either the third or the second extension region in the mark’s `@facs` | Both inputs pass all four checks. Verovio preserves the difference. The profile reader and writer drop the mark’s region links, yielding identical XML. |
| M134, 气震音 | The two waves versus the dash and first wave in `@facs` | Both inputs pass all four checks. Verovio preserves the difference. The profile cycle again gives identical XML. |
| M178, diminuendo | A native `hairpin` starting at beat 3.5 or 4, with the same end and image region | Both pass Relax NG and full MEI Schematron. The local subset excludes this construct. Verovio retains the two onsets and draws two different wedge geometries. The profile reader omits the hairpin. |

The archive remains unchanged. The first two pairs illustrate a gap between passing the implemented checks and being preserved by a specific reader. They do not show that the profile promised to support mark-level image links. The third pair is intentionally outside the reader’s supported vocabulary. See recorded/pairs.csv for the output digest for each pair and recorded/results.csv for individual results.

## Source readings and design

M numbers are PDF page indices in the archived Ma method records. Coordinates are approximate image pixels from the upper left. The source images are not distributed. Page dimensions are 2142 × 3053 (M83), 1856 × 3030 (M134), 1862 × 3028 (M145), and 1804 × 3030 (M178). Zone h bounds a hook or wedge, and e1, e2 and e3 follow the digit in reading order.

- M83 retains the separate after-grace note. The archived comment places the hook on the final extension. The experimental list of regions identifies the hook and a dash, with the role of each supplied by our local convention. The musical target remains a1. Swapping the third dash for the second is a deliberate control.
- M134 uses the corrected four-beat duration in all modified copies. The archived input retains its original two-beat duration. Both alternatives keep the comment and the main note unchanged.
- M145 shows a long wedge spanning most of the sustain. The archived excerpt records circular breathing but lacks a separate wedge mark. The region variant adds a single experimental mark. This addition is outside the paper’s count of 91.
- M178 has a shorter wedge toward the end of a held note. Neither beat 3.5 nor beat 4 is a verified onset. Both are constructed to isolate timing. A synthetic rest measure provides the next downbeat for the end timestamp. That measure occurs in both timing variants.

## Validation and rendering

Of 19 files (four archived and 15 modified), all 19 passed the MEI 5.1 Relax NG and full embedded Schematron checks. Eleven passed all four release checks. Four cases with `@corresp` and two native hairpins fell outside the local subset’s coverage. This is a limitation of that checker. The two experiments with separate numbered position annotations failed the profile Schematron’s role constraint, and M134 also failed the single-target rule. Both triggered a missing-target error on re-encoding. These experimental constructs must not be described as jp-mei/0.3 support.

Verovio 6.4.1-fbe8f46 loaded all 19 inputs without a logged warning. The test compares the original attributes on the specified mark, extension annotations and added zones by ID. It does not validate the exported MEI or assert whole-file preservation. The two native hairpins each produced an SVG polyline. Shape inspection concerns the specified mark only. Generic annotations did not render equivalent wedges.

## Reproduction

Use the parent review package with its pinned dependencies and schema tools. From this folder with that Python environment active and assertions enabled, run

```sh
python -B run.py .. build
diff -u recorded/pairs.csv build/pairs.csv
diff -u recorded/results.csv build/results.csv
```

The recorded directory includes the generated MEI files. Columns report counts of issues at each layer. Blank export_changes means all inspected original fields matched. reader_writer_changes lists missing elements, changed attributes or a caught target error. XML hashes refer to the profile cycle. SVG coordinates may vary with the rendering environment.

Code is MIT. Encodings, results and documentation follow CC BY 4.0 as in the review release.
