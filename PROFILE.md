# MEI reference profile jp-mei/0.3

**Revision note.** See the [corrected record and new placement tests](revision/README.md). The following describes the frozen inputs. The archived field `dashes` counts rhythmic extension positions. In M134 two waves occupy positions 2 and 3. The stored duration conflicts with this count in one of 607 records. See the [duration check](results/additional/README.md) and the [separate MEI experiment](extension/README.md). The experimental annotations are outside the archived profile.


jp-mei/0.3 encodes printed jianpu (numbered notation) in **unmodified MEI 5.1**. It keeps what is printed, sign by
sign, beside what it means as Western pitch and duration, and it links each technique sign to the notes it
governs. It uses only MEI's existing vocabulary: an MEI element or attribute where the meaning matches, otherwise a
documented `@type` token. It is a profile, not a schema customization: every file is valid against the standard
`mei-all.rng`, and a separate Schematron checks the profile's own rules (§2).

`MAPPING.md` is the sign-by-sign table. Code: `src/jianpu_eval/jner/mei.py` (writer `to_mei`, reader `from_mei`),
`src/mei/validate.py`, `src/mei/schematron.py`, `schema/jp-mei-0.3.sch`, `src/mei/roundtrip.py`,
`tests/test_mei.py`.

**History.** jp-mei/0.1 (2026-11) → 0.2 (2026-12-03): adds annotation text (§4.1) and the full Schematron run;
the 0.2 writer's output equals 0.1's once the text annots and the profile name are removed → 0.3 (2026-12-11):
fixes the direction of `graceGrp/@attach` (§4.2), nothing else. The reader accepts all three profile names and
reads `@attach` with the map of the file's own version. All files in this release are 0.3.

## 1. What the profile is for

The source record of an excerpt is the **written view W** (schema `jner-w/0.1`, `src/jianpu_eval/jner/model.py`;
the `*.w.json` files in `encodings/`). W separates **written jianpu units** (digit, octave dots, printed accidental,
underlines, augmentation dots, dashes) from **derived content** (`rel`, semitones above the tonic; `dur`, in
crotchets). Relations W cannot hold (spans, grace groups, signs between notes, uncertain targets) are kept in a
**case record** (`jner-case-rel/0.1`, the `*.case.json` files). The first test of the profile is whether MEI can
keep the separation and give everything back. Evaluation runs on W; MEI is the exchange form.

## 2. Pinned version and validation

| Item | Value |
|---|---|
| MEI version | 5.1 (`<mei meiversion="5.1">`) |
| Schema | `mei-all.rng` from <https://music-encoding.org/schema/5.1/mei-all.rng>, generated 2025-01-22, sha256 `24f0d6e53eebdaf6e85f91f38fccc479bf91a200e15177d5284070cafd3b29bc`. Not redistributed: `schema/fetch_tools.sh` downloads it to `schema/mei-all.rng` and checks the hash. |
| Layer 1: grammar | `xmllint --relaxng schema/mei-all.rng`. `validate.py` refuses to run if the schema hash differs. |
| Layer 2: Schematron subset | The RNG embeds 172 Schematron patterns (185 rules, 248 asserts, 1 report, 25 lets); xmllint ignores them. `src/mei/validate.py` re-implements the 14 rules whose context can match what this profile writes (`SCH_RULES`) and **fails any file that uses an element or attribute outside that subset**. An independent second check that needs no Java. |
| Layer 3: full MEI Schematron | `src/mei/schematron.py`: every embedded `sch:ns` and `sch:pattern` is copied, in document order and unchanged, into one `<sch:schema queryBinding="xslt2">` (counts checked against the RNG); SchXslt 1.10.1 (`xslt/2.0/pipeline-for-svrl.xsl`; Maven Central `name.dmaus.schxslt:schxslt:1.10.1`, jar sha256 `4f4f21edab7b37f96ad59ae12a344d3510f1092ac46b6d81a4efa0120b73cb58`) compiles it with Saxon-HE 9.9.1-8 (Maven Central `net.sf.saxon:Saxon-HE:9.9.1-8`, jar sha256 `504ad5c71b55a3fd04c5609419b5e51d51b419f26628b4b6254c38766487abdf`); Saxon runs the compiled stylesheet on each file and writes SVRL. **A file passes only if no assert fires, whatever its role**: MEI marks 99 asserts `role="warning"` (e.g. "@startid should correspond to an @xml:id"), and the profile treats them as failures. If the engine cannot run, the layer fails. |
| Layer 4: profile Schematron | `schema/jp-mei-0.3.sch` (sha256 `37c6da0ff47d1df141a65927bc9ae2344c8896465cac87ab72054c790bb7c4d3`): an ISO Schematron (`queryBinding="xslt2"`) of the profile's **own** conventions, 13 patterns P1–P13 with 60 asserts. RNG and MEI's embedded rules accept any `@type` token, so passing them shows that a file is valid MEI, not that it follows this profile. The rules check: the `jp.*` tokens of anchors (P1) and grace notes (P2); `@deg` a bare digit 1–7, none on rests (P3); no written `@accid` on notes (P4, §3.1); derived pitch all or nothing, with `@deg` and a 1=X, on the digit's letter (P5); `staffDef` and `keySig` (P6); barline values and `@left` on the first measure only (P7); `graceGrp` attributes, children and place next to a main note, and the `jp-mei/0.3` label in `extMeta` (P8); the six roles of `annot` and the gap form of `breath` (P9, §4, §4.1); the prall `mordent` (P10); token form `jp.<key>.<value>` and the elements that carry tokens (P11); ids (P12); candidate sets (P13). Each rule's comment names the section of this document it checks. Rules MEI's Schematron already has (references, `@dots` needs `@dur`, `staffDef/@lines` present, a `graceGrp` has a note) are not repeated. Same toolchain as layer 3, compiled once (cached by the hashes of the .sch, Saxon, SchXslt and the pipeline). Off by default (`--profile`, `validate(path, profile=True)`), because it accepts jp-mei/0.3 files only. The compiled XSLT contains its compile time (`dct:created`), so its hash differs on every compile; the `.sch` hash is the one to compare. |
| Self-test | `python src/mei/validate.py --self-test`: a valid file passes layers 1–3 and eight broken copies are rejected by the layers that should catch them; a hand-authored fixture written by the library writer and `encodings/examples/dev10-01.mei` pass all four layers; and 41 broken copies, at least one per profile rule, are each rejected by layer 4 through that rule only. 38 of the 41 pass layers 1–3 (the other 3 are also caught by RNG or the subset). Output: `results/self_test.txt`. |

Schema facts found while building the profile; each one changed the design:

- Control events (`trill`, `fermata`, `mordent`, `slur`) must have `@startid` or a `@tstamp*` (Schematron). A mark
  whose target is unknown therefore cannot be a bare `<trill>` (§4).
- `@cert` is allowed only on editorial elements (`att.edit`: `unclear`, `supplied`, …), not on `slur` or `annot`.
  Uncertainty is therefore an `<unclear cert>` wrapper (§4).
- `zone` coordinates are `nonNegativeInteger`; W's bounding boxes are decimal pixels (§3, lossy).
- `staffDef` needs `@lines` (Schematron). Jianpu has no staff, so the profile writes `lines="1" lines.visible="false"`.
- The reference checks (`@startid`, `@endid`, `@plist`, `@facs` must name an `xml:id`; `@accid.ges` must not
  repeat `@accid`) are `role="warning"` asserts in MEI 5.1, not errors. The profile still requires them not to fire.

## 3. Field map

*Native* = an MEI element or attribute with matching meaning. *Vocabulary* = a profile convention inside valid MEI
(`@type` tokens). *Opaque* = carried as one JSON object, not as MEI structure. *Not carried* = dropped and
reported by the writer.

| W field | Carried by | Class | Round trip (30 recognizer-test references, 457 anchors, 58 marks) |
|---|---|---|---|
| `score_id` | `titleStmt/title` | native | kept |
| `tonic` (1=X) | `staffDef/keySig @pname @accid`, no `@sig` | native | kept |
| `meter` | `staffDef/meterSig @count @unit` | native | kept |
| `start_barline`, `end_barline` | first `measure/@left`, last `measure/@right` | native | kept |
| `boundaries` | one `measure` per bar; `measure/@right` = type | native | kept |
| anchor `id`, order, `kind` | `@xml:id`, document order, `note` / `rest` | native | kept |
| `digit` | `note/@deg` (1–7, no alteration suffix); rest: implied 0 | local use of analytical degree | kept |
| `octave_up`, `octave_down` | `@type` tokens `jp.up.N`, `jp.down.N` | vocabulary | kept |
| `accidental` (printed) | `@type` token `jp.acc.none\|sharp\|flat\|natural\|double-sharp\|double-flat` | vocabulary | kept |
| `underline`, `aug_dots`, `dashes` | `@type` tokens `jp.ul.N`, `jp.aug.N`, `jp.dash.N` | vocabulary | kept |
| `rel` (derived) | `@pname @oct @accid.ges`, spelled on the digit's letter; octave by convention (§3.1) | native | kept |
| `dur` (derived) | `@dur @dots`, the Western value of the derived duration | native | kept |
| `bbox` | `@facs` → `facsimile/surface/zone`, rounded outward to whole pixels | native | **lossy** (457/457 boxes differ; each coordinate by < 1 px) |
| anchor `note` | `<annot type="jp.text.note" plist="#<anchor id>">` in `notesStmt` (§4.1) | vocabulary | kept (empty in all 30 references; 17/17 non-empty notes of the 15 dizi excerpts kept) |
| anchor `src` | — | not carried | **lost** (457/457) |
| mark `type`, `target` | §4 | native / vocabulary | kept |
| mark `note` | `<annot type="jp.text.note" plist="#<mark id>">` in `notesStmt` (§4.1) | vocabulary | kept |
| mark `src` | — | not carried | **lost** (58/58) |
| `side`, `capabilities`, `status`, `provenance`, `review` | JSON in `meiHead/extMeta` | opaque | kept |

A null written field is written as `jp.<key>.null` and read back as null, never as 0. **One exception:** a null
digit on an anchor *note* is written with neither `@deg` nor `jp.digit.null` (rests and grace notes do get
`jp.digit.null`), so the file cannot tell it from a lost `@deg`. None of the 683 anchor notes in the files of
this release has a null digit (`results/profile_check/summary.md`). A derived value that cannot be written (no tonic, no digit, more than a double accidental
on the letter, or a duration that is not one Western value) is left out, and the writer warns. The reader never
fills it in.

### 3.1 Printed accidental vs derived pitch

MEI's written `@accid` is **never** used on notes. In jianpu, a sign alters the scale degree, not a letter: in
1=D, ♭7 sounds C natural, so `pname="c" accid="f"` would mean C♭. One recognizer's MusicXML export makes exactly
this mistake. The profile keeps the printed sign in `jp.acc.*` and the sounding result in `@accid.ges`, which is
always written (`n` included) when `rel` is known (`encodings/examples/accidental.mei`).

`@oct` follows a convention: **the un-dotted tonic is in octave 4** (1=B♭ → 1 is B♭4, 6̇ is G6). W stores no
absolute register, so `@oct` is not the source register. The convention is stated in `encodingDesc/projectDesc`
of every file.

Similarly, jianpu dashes are not Western dots. `5 - -` is `@dur="2" @dots="1"` (derived) with `jp.aug.0 jp.dash.2`
(written).

### 3.2 Conventions an MEI consumer would not assume

- A measure without `@right` means "barline type unknown" or, for the last measure, "no end barline". Standard MEI
  renderers draw a single barline there.
- `keySig` without `@sig` stands for the printed 1=X. Jianpu prints no key signature and does not state the
  mode.
- `@deg` belongs to MEI's analytical module. Here it holds the printed digit, not an analysis.
- The `projectDesc` text of every file names the profile document as `docs/mei_profile.md`; in this release that
  document is this file.

## 4. Marks and relations

W v0.1 has `Mark(id, type, target)` with **one** target or null. The profile writes:

| W mark | MEI | Class |
|---|---|---|
| trill, fermata | `<trill>` / `<fermata>` with `@startid`, in the target's measure | native |
| breath (∨) printed **on** a note | `<breath @startid>` | native |
| staccato, tenuto, accent | `<artic artic="stacc\|ten\|acc">` inside the target note | native |
| prall | `<mordent form="upper" @startid type="jp.mark.prall">`. The mapping is interpretive, so the W name is kept in `@type`. | native + vocabulary |
| any other type | `<annot plist="#target" type="jp.mark.<type> jp.target.single">` | vocabulary |
| target null (seen, target unknown) | `<annot type="jp.mark.<type> jp.target.unknown">` in `fileDesc/notesStmt`. It has no musical position, because a control event needs `@startid`. | vocabulary |

**Relations W cannot hold** go in the case record (JSON). W's schema is unchanged, and nothing here claims that W
round-trips them:

```json
{"schema": "jner-case-rel/0.1", "score_id": "...", "relations": [
  {"id": "s1", "kind": "scope", "type": "slur", "start": "a9", "end": "a10", "cert": "high", "basis": "..."},
  {"id": "u1", "kind": "attachment", "type": "trill", "candidates": ["a12", "a13"], "cert": "low", "basis": "..."},
  {"id": "b1", "kind": "gap", "type": "breath", "after": "a8", "bar": "before", "cert": "high", "basis": "..."}]}
```

| Case relation | MEI | Class |
|---|---|---|
| scope, type slur or tie | `<slur>` / `<tie>` with `@startid @endid` (inclusive endpoints). When `cert` is not `high`, it is wrapped in `<unclear cert="…">`. | native |
| scope, other type | `<annot @startid @endid type="jp.scope.<type>">`, wrapped the same way. An endpoint may be a grace note's `xml:id` (e.g. 上滑音 from a grace note to its main note). | vocabulary |
| attachment with candidate targets | `<choice xml:id>` holding one `<unclear cert>` per candidate, each with the normal mark element (`<trill startid="#a12">` …; an `artic` type becomes an `annot` there). Child ids are `<id>-1`, `<id>-2`, …. | native |
| gap mark (`kind: gap`): a mark printed in the gap after anchor `after`, attached to no note, e.g. a breath ∨ between two notes or before a barline. `after` may also be the last note of an after-grace group, when the mark is printed after the grace notes (a breath after a 赠音). `bar` is `before`/`after` when that gap has a barline (the end barline counts for the last anchor), else null. | breath: `<breath @startid="#<after>" @type="jp.gap.after [jp.bar.before\|jp.bar.after]">`; other types: `<annot @plist="#<after>" @type="jp.mark.<type> jp.gap.after [jp.bar.before\|jp.bar.after]">`. The note named is a place, not an attachment; `unclear/@cert` wrapper as for scopes | native + vocabulary |
| grace (`kind: grace`): the small notes of 单倚音/复倚音, `{"target": <main note>, "side": "before"\|"after", "notes": [{id, digit, octave_up, octave_down, accidental, underline, bbox}]}`. Type `单倚音` for one note, `复倚音` for more. | `<graceGrp xml:id @attach @grace="unknown" @type="jp.mark.<type>">` placed next to the main note in its layer (side `before`: just before it, `attach="post"`; side `after`: just after it, `attach="pre"`; §4.2), with one `<note @deg @type="jp.up.N jp.down.N jp.acc.X jp.ul.N" [@facs]>` per grace note. `@grace="unknown"` makes no claim about which note the grace notes take time from. Grace notes have no derived pitch or duration, and they are not anchors. `unclear/@cert` wrapper as for scopes. | native + vocabulary |
| `basis` (why the target, scope, place or certainty was recorded) | `<annot type="jp.text.basis" plist="#<relation id>">` in `notesStmt` (§4.1); the relation id is on the slur / tie / breath / annot / choice / graceGrp element | vocabulary |
| `header_text` (the printed header line, e.g. `1=F（CF调梆笛，全按作5）`) | `<annot type="jp.text.header">` in `notesStmt` (§4.1) | vocabulary |

Breath marks in printed jianpu usually sit in a gap (end of a bar, or before a note), not on a pitch, so they are
recorded as gap marks. MEI's own `<breath>` can also be placed by `@tstamp`, a beat position in the bar. That needs
every duration in the bar and a known bar start, so it is not used.

Grace notes are kept out of W on purpose: as anchors they would enter every count (digit, octave and rhythm units)
of the evaluation. Their bounding boxes are integer zones, lossy the same way as anchor boxes.

Read back, scopes, candidate sets, gap marks and grace notes come out **only** in the case record. A choice of
candidates is not a list of discrete multiple targets (a mark that applies to several notes at once). That case is
not encoded yet; it would use `@plist` on one element and must not be read as start/end.

### 4.1 Annotation text

Each non-empty text becomes one `<annot>` in `meiHead/fileDesc/notesStmt`, after any target-unknown mark annots:

```xml
<notesStmt>
 <annot type="jp.text.note" plist="#a1">气震音在小节后两拍</annot>          <!-- anchor note -->
 <annot type="jp.text.note" plist="#m1">review tool</annot>                 <!-- mark note -->
 <annot type="jp.text.basis" plist="#u1">tr printed between a1 and a2</annot> <!-- relation basis -->
 <annot type="jp.text.header">1=F（CF调梆笛，全按作5）</annot>               <!-- case header_text -->
</notesStmt>
```

| Rule | Why |
|---|---|
| The owner is named by `@plist` (one `#id`); the kind of text by `@type` (`jp.text.note` / `jp.text.basis` / `jp.text.header`). The reader decides between anchor and mark by the id. | `annot` with `@plist` is valid MEI 5.1 and the full Schematron checks every `@plist` reference. One mechanism serves all owners, including marks with unknown target, candidate sets and grace groups. |
| Text is element content, never an attribute; the annot has no `xml:id`. | Keeps whitespace, line breaks, CJK and XML special characters exactly (tested: `< & > " '`, `]]>`, comment markup, tabs, leading/trailing spaces, a character outside the BMP). No new ids, so nothing can collide with anchor, mark or relation ids. |
| Empty or missing text writes nothing; it reads back as `""` (W) or no `basis` / `header_text` key (case record). | "" and null both mean "no text". |
| Text containing a carriage return or a character XML 1.0 cannot hold is **not written**, and the writer warns. | An XML parser would read `\r\n` back as `\n`, and control characters cannot be stored; no silent change. |
| The reader warns, quoting the text, for an annot whose owner is not in the file and for a second text of the same kind on one owner (the first one is used). | Hand-edited or foreign MEI should not lose text silently. |
| No `@resp`. | W does not record who wrote each note; nothing is invented. |
| `unclear/@reason` is not used for `basis`. | `basis` also exists on relations with `cert="high"` (no `unclear` wrapper), and a candidate set has one `unclear` per candidate, which would repeat the text. |

The profile carries the texts as text and makes no claim about their content.

### 4.2 Grace groups: `@attach`

MEI 5.1 `att.graceGrp.log/@attach` "records whether the grace note group is attached to the following event or to
the preceding one": `pre` = attached to the **preceding** event (*Nachschlag*), `post` = attached to the
**following** event, `unknown` = ambiguous. The value names the event the group belongs to, not the side on which
it is printed.

| Case record `side` | Printed | Place in the layer | jp-mei/0.3 | jp-mei/0.1, 0.2 (wrong) |
|---|---|---|---|---|
| `before` | small notes before the main note (单倚音/复倚音 as usually printed) | just before the main note | `attach="post"` | `"pre"` |
| `after` | small notes after the main note (e.g. the notes of a 赠音) | just after the main note | `attach="pre"` | `"post"` |

- The place in the layer was always right; only the attribute value was reversed. Writer and reader used the same
  map and both values are valid, so neither the round trip nor RNG/Schematron could catch it. The profile
  Schematron (P8) now catches a reversed value when the group is at the start or end of a layer or next to a
  rest; with a note on both sides, only the round trip against the case record can.
- `@grace="unknown"` is unchanged: the profile makes no claim about which note the grace notes take their time
  from.
- Verovio 6.4.1 draws 0.2 and 0.3 files identically, so a rendering cannot show the difference either.

## 5. Round-trip results

`src/repro/roundtrip_v03.py` (outputs in `results/roundtrip/`) reads every released file back and compares every
value with its source record. Every file passes all four validation layers with 0 errors and 0 warnings.

| Set | Files | Values compared | Equal | Declared losses | Undeclared differences |
|---|---:|---:|---:|---|---:|
| dizi15 (15 checked dizi excerpts) | 15 | 2,584 | 2,374 | 210: 148 anchor and 6 grace-note boxes rounded to whole pixels; 56 `rel` values not written because the excerpt has no 1= header | 0 |
| gt30 (30 recognizer-test references) | 30 | 6,990 | 6,018 | 972: 457 boxes rounded; 515 `src` source tokens not carried | 0 |
| fixtures (7 hand-authored) | 7 | 559 | 557 | 2: texts XML 1.0 cannot hold, refused with a warning | 0 |

- In the dizi excerpts, all 16 non-empty anchor notes, 4 non-empty mark notes, 1 relation `basis` and 4 header texts
  read back equal; 50 marks (18 technique types), 23 scopes, 11 gap marks and 7 grace groups read back equal in every
  component. The excerpts contain no `cert` other than `high` and no candidate set; those, and more `basis` texts,
  are covered by the 7 hand-authored fixtures, never counted with the excerpts.
- The 30 references exercise only barlines `|`, `||`, `|.`, durations that are single Western values, and the mark
  types accent, tenuto, staccato, trill, fermata and prall. Null fields, unknown targets, other barline types,
  inexpressible durations, a missing tonic and colliding ids are covered by `tests/test_mei.py` only.

## 6. Not done / open

- **Dizi techniques.** Each type of the examination book's legend (`encodings/legend/dizi_marks.json`, 36 types)
  is encoded in a two-note example (`encodings/legend/`); all pass the four layers and read back equal. They go
  through the `annot … jp.mark.<term>` / `jp.scope.<term>` path, keeping the book's own term (NMTOKEN allows CJK).
  Hairpins (`cresc`, `decresc`) are candidates for native `<hairpin>`, and dynamics for `<dynam>`; neither is
  adopted yet. Whether some techniques deserve a native element (e.g. `ornam`, `gliss`) should be decided per
  technique after the meaning is checked, not by mapping to Western ornaments in advance.
- **Scopes in W.** Whether W gets a scope field or scopes stay in case records is open.
- **Discrete multiple targets** (one mark on several notes at once, `@plist` with several ids) are not encoded;
  real uncertainty (cert other than high, candidate sets, basis text) has not yet occurred in the dizi excerpts,
  so it is tested on fixtures only.
- **Rendering.** Verovio 6.4.1 loads all files and passes the profile through unchanged, but draws only the derived
  staff-notation view (`results/verovio/`). Other MEI tools are untested. The profile does not aim for native
  jianpu rendering.
- **What the profile Schematron cannot check** (it needs W or the case record, and stays with the round trip):
  whether the written tokens agree with the derived `@pname @oct @accid.ges @dur @dots` (they are kept apart on
  purpose, and the derived values depend on the tonic, the octave convention and the bar's carried signs); whether
  the right note was chosen (mark target, scope ends, gap place, grace main note, and the `@attach` value when a
  grace group has a note on both sides); the content of the `extMeta` JSON (only the label is checked: XPath 2.0
  cannot parse JSON) and of the texts; bbox rounding; anchor order and measure division; and the null digit on an
  anchor note (§3). Checkable but not added: the gap mark's `jp.bar.*` against the measure structure, and scope end
  after start.
- **bbox precision.** Integer zones are lossless only if coordinates are stored at whole-pixel precision.
  Scaling the surface (e.g. tenths of a pixel) is possible but is a convention MEI tools would not know about.
