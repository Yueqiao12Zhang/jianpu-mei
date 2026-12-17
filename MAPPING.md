# jp-mei/0.3: how each jianpu sign is encoded in MEI 5.1

Every row was checked against the writer (`to_mei` and the functions it calls in `src/jianpu_eval/jner/mei.py`)
and against the released files named in the rows (`encodings/`). `PROFILE.md` gives the full rules.

The profile keeps two views of the page in one MEI file:

- the **printed view**: what is on the page, sign by sign;
- the **derived view**: what it means, as Western pitch and duration.

Status column:

- **native**: an MEI element or attribute whose meaning matches;
- **native, borrowed**: an MEI attribute used for a related but different meaning (stated in the row);
- **token**: an `@type` token `jp.<key>.<value>`, inside valid MEI 5.1;
- **not addressable**: recorded, but the sign itself has no `xml:id` of its own;
- **not recorded**: dropped; the writer warns where it applies.

## 1. Context and structure

| Jianpu sign | Printed view | Derived view | Status |
|---|---|---|---|
| Key header `1=X` (e.g. `1=D`, `1=♭B`) | `staffDef/keySig @pname @accid` (`@accid` only when the tonic is altered), **no `@sig`**. The full printed header line (e.g. `1=F（CF调梆笛，全按作5）`), when the annotator recorded it, is kept as `<annot type="jp.text.header">` in `fileDesc/notesStmt` (`encodings/dizi15/kaoji_p0013.mei`). | Spells every derived pitch (§2) | native; `keySig` without `@sig` is a profile convention (jianpu prints no key signature and states no mode) |
| No key header in the excerpt | no `keySig` | Derived pitches are **not written**: MEI cannot spell a relative pitch without a tonic (declared round-trip loss; 11 of the 15 dizi excerpts) | — |
| Meter (e.g. `2/4`) | `staffDef/meterSig @count @unit` (left out when the excerpt has none) | — | native |
| Staff | `staffDef @n="1" @lines="1" @lines.visible="false"` (MEI's Schematron requires `@lines`; jianpu has no staff) | — | native, convention |
| Barline `\|`, `\|\|`, `\|.`, `.\|:`, `:\|.`, `:\|:` | One `measure` per bar; the barline closing it is `measure/@right` = `single`, `dbl`, `end`, `rptstart`, `rptend`, `rptboth`. The opening barline of the excerpt is the first `measure/@left` (never on later measures). | — | native. A `measure` without `@right` means "barline type unknown", or, for the last measure, "no end barline" (convention); MEI renderers draw a single line there |
| Image position of a note, rest or grace note | `@facs="#z-<id>"` → `facsimile/surface[@xml:id="surface1"]/zone`, rounded outward to whole pixels | — | native; lossy (< 1 px per coordinate) |
| Excerpt id | `fileDesc/titleStmt/title` | — | native |

## 2. Notes and rests

| Jianpu sign | Printed view | Derived view | Status |
|---|---|---|---|
| Digit 1–7 | `note/@deg` (a bare 1–7, no Humdrum approach or alteration suffix) | `@pname @oct @accid.ges`, spelled on the digit's letter in the key; the un-dotted tonic is octave 4 (stated in every file's `projectDesc`) | native, borrowed: `@deg` belongs to MEI's analytical module; here it records the printed digit, not an analysis |
| Rest `0` | `<rest>` (the digit 0 is implied by the element); it carries the same six tokens as a note (`encodings/dizi15/madi_p0083.mei`, `a5`) | `@dur @dots`; no pitch | native |
| Octave dot above / below | `jp.up.N` / `jp.down.N` (count of dots) | enters `@oct` through the derived pitch | token (no MEI element) |
| Printed accidental (♯ ♭ ♮ 𝄪 𝄫 before a digit) | `jp.acc.none\|sharp\|flat\|natural\|double-sharp\|double-flat` | `@accid.ges`, always written when the pitch is known (`n` included) | token. MEI's written `@accid` is **never** used: a jianpu flat lowers a scale degree, so under `1=D`, ♭7 is C natural, not C♭ (`encodings/examples/accidental.mei`) |
| Underline (reduction line) under a digit | `jp.ul.N` (number of lines over this note) | enters `@dur` | token |
| Grouping of underlines (one line across several notes vs separate lines) | not recorded | — | not recorded (MEI `beam` could hold it; not used) |
| Augmentation dot after a digit | `jp.aug.N` | enters `@dur` / `@dots` | token (MEI's `dot` element exists; not used, so that one token scheme carries every note-level printed mark) |
| Extension positions after a digit | `jp.dash.N` | enters `@dur` / `@dots`; e.g. `5 - -` is `@dur="2" @dots="1"` with `jp.aug.0 jp.dash.2` | token. The archived writer assigns no ID to individual positions |
| Duration that is not one Western value (e.g. a triplet note, 2.5 beats) | the printed tokens are kept | `@dur` / `@dots` **not written** (the writer warns) | not recorded (no `tuplet` used) |
| Unknown printed value (e.g. dots unreadable) | `jp.<key>.null`, read back as null, never as 0 | — | token |
| Unknown digit | on a rest or a grace note: `jp.digit.null`; on a **note**: neither `@deg` nor a token, so the file cannot tell it from a lost `@deg` (no current file has such a note) | no derived pitch | token / not recorded |

## 3. Signs related to notes (dizi techniques and other marks)

| Relation | Encoding | Status |
|---|---|---|
| **Sign on one note**, MEI meaning matches: staccato, tenuto, accent | `<artic artic="stacc\|ten\|acc">` inside the note (on a rest, or as a candidate in a `choice`, the "any other" row applies) | native |
| Sign on one note: trill, fermata, breath printed on a note | `<trill>` / `<fermata>` / `<breath>` with `@startid` and `@staff="1"`, in the note's measure | native |
| Sign on one note: prall (short wavy line above a note) | `<mordent form="upper" @startid type="jp.mark.prall">` | native; the mapping is interpretive, so the book's term is kept in `@type` |
| Sign on one note, any other (e.g. 打音, 叠音, 吐音, T, K, 花舌, 气震音, 赠音, f, mp) | `<annot plist="#<note>" type="jp.mark.<book term> jp.target.single">` in the note's measure | token. `annot` is MEI's editorial note; used as a stopgap that claims no notational category until each technique's meaning is checked against `gliss`, `dynam`, `hairpin`, `ornam`, `dir`, or an `artic` value |
| **Sign spanning notes**: slur, tie | `<slur>` / `<tie>` with `@startid @endid` (inclusive) and `@staff="1"` | native. A slur and a tie are the same printed arc; which one is recorded is the annotator's reading (e.g. two equal pitches across a barline) |
| Sign spanning notes, other (上滑音, 下滑音) | `<annot startid="#…" endid="#…" type="jp.scope.<term>">`; an endpoint may be a grace note (`encodings/dizi15/madi_p0178.mei`, `s6`) | token |
| **Grace-note group** (单倚音 for one note, 复倚音 for more) | `<graceGrp xml:id @grace="unknown" @attach type="jp.mark.<term>">` next to the main note in the layer. Printed before the main note: placed just before it, `@attach="post"`; printed after it (the small note following the sustained note in M83): placed just after it, `@attach="pre"` (MEI 5.1: the event the group is attached to; `encodings/dizi15/madi_p0083.mei`, `g1`). Each grace note: `@deg` + `jp.up/down/acc/ul` tokens (+ `@facs`), no derived pitch or duration | native + token |
| **Sign between notes** (breath ∨, 循环换气) | breath: `<breath startid="#<note before the gap>" type="jp.gap.after [jp.bar.before\|jp.bar.after]">`; other types: `<annot plist="#<note before the gap>" type="jp.mark.<term> jp.gap.after [jp.bar.before\|jp.bar.after]">` (`encodings/dizi15/madi_p0145.mei`). The note named is a place, not an attachment; it may be the last note of an after-grace group. `jp.bar.*` says on which side of a barline in that gap the sign is printed | native + token |
| Sign whose target is unknown | `<annot xml:id type="jp.mark.<type> jp.target.unknown">` in `fileDesc/notesStmt` (a control event would need a position; `encodings/fixtures/fx-unknown-target.mei`) | token |
| Uncertain target or span | `cert` other than `high`: the element is wrapped in `<unclear cert="medium\|low\|unknown">`. Several candidate targets: `<choice xml:id>` in the first candidate's measure, holding one `<unclear cert>` per candidate, each with the normal mark element; child ids `<id>-1`, `<id>-2`, … (`encodings/fixtures/fx-candidates.mei`) | native |
| **Sign within one held note** | In M134 the breath vibrato points to the note and a comment gives the interval. In M83 the 赠音 hook points to the main note and a comment specifies its final extension. | **not addressable** within jp-mei/0.3 |
| **Sign on a grace note** (T above a small note) | The source model restricts single-note marks to main notes. MEI can point to a grace note. | not recorded as printed |

The [inventory](TECHNIQUES.md) gives the source keys. In M134, `jp.dash.3` counts a dash followed by two waves. See the [separate experiment](extension/README.md) for a way to address those positions within MEI 5.1.

## 4. Text and metadata

| Item | Encoding | Status |
|---|---|---|
| Annotator's note on a note or mark | `<annot type="jp.text.note" plist="#<owner>">text</annot>` in `fileDesc/notesStmt`, no `xml:id` | token |
| Why a target or span was recorded | `<annot type="jp.text.basis" plist="#<relation>">text</annot>` in `fileDesc/notesStmt`, no `xml:id` | token |
| Printed header line | `<annot type="jp.text.header">text</annot>` in `fileDesc/notesStmt` | token |
| Text with a carriage return or a character XML 1.0 cannot hold | not written; the writer warns | not recorded |
| Provenance, review status, capabilities | one JSON object in `meiHead/extMeta`, starting with `"profile": "jp-mei/0.3"` | opaque |
| Profile name and octave convention | `encodingDesc/projectDesc/p` | native |
| Source token of a note or mark (`src`, used only in reports) | not written; the writer warns | not recorded |

## 5. Validation

Every file is checked by four layers, and a warning counts as a failure:

1. RelaxNG: the pinned MEI 5.1 `mei-all.rng` (URL and sha256 in `schema/fetch_tools.sh` and `PROFILE.md` §2), run with
   `xmllint`;
2. a subset of MEI's Schematron rules re-implemented in Python (`src/mei/validate.py`): an independent check that
   needs no Java, and that fails any file using an element or attribute it was not written for;
3. all Schematron rules embedded in `mei-all.rng` (185 rules), run with SchXslt 1.10.1 on Saxon-HE 9.9.1-8;
4. the profile Schematron `schema/jp-mei-0.3.sch` (13 rules, P1–P13, 60 assertions): the `jp.*` tokens on notes,
   rests and grace notes; `@deg` a bare digit, none on rests; no written `@accid`; derived pitch all or nothing,
   on the digit's letter; `staffDef` and `keySig`; barline values; `graceGrp` attributes and place; the six roles of
   `annot` and the gap form of `breath`; the prall `mordent`; the token form `jp.<key>.<value>` and the elements
   that may carry tokens; ids; candidate sets.

Layers 1–3 check that a file is valid MEI; layer 4 checks that it follows this profile. RelaxNG and MEI's own
Schematron accept any `@type` token, so a file can pass layers 1–3 and still break the profile: of 41 broken
copies made for the self-test, one per rule or more, 38 pass layers 1–3 and are caught only by layer 4.

All 92 jp-mei/0.3 files in this release (15 dizi excerpts, 30 recognizer-test references, 7 fixtures, 4 examples,
36 legend examples) pass all four layers with 0 errors and 0 warnings (`results/profile_check/summary.md`).

What layer 4 cannot check, because it needs the source record: whether the tokens agree with the derived pitch and
duration, whether the right note was chosen for each sign, the `@attach` value when a grace group has a note on
both sides, the content of `extMeta` and of the texts, the rounding of image boxes, and the order of notes and
bars. These are checked by reading every file back and comparing every value with the source record
(`src/repro/roundtrip_v03.py`; 0 undeclared differences).
