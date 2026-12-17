# Dizi signs and their MEI targets

The 15 selected excerpts contain **91 annotations of 25 types**. The tables separate the two uses of 上滑音, giving 26 rows. Dedicated MEI elements account for 37 annotations. The other 54 use typed `annot` elements. Each count refers to a record, so one grace group or one span counts once.

**Source key** — K denotes the examination collection (Yu et al., 2000), M the method book (Ma, 2004). Numbers identify PDF pages in the source records. For example, M134 corresponds to `encodings/dizi15/madi_p0134.mei` and printed page 124. K13 corresponds to `kaoji_p0013.mei`. The sign descriptions and translations are editorial glosses specific to these excerpts. They do not prescribe performance practice.

**Legend** — A check indicates that the recorded type occurs in the examination collection’s vocabulary (19 of 25). The vocabulary permits a span for the hairpin, while the example uses a single anchor. The MEI column reports the archived encoding. Alternatives in the last column remain proposals.

## Single-note signs (50)

Each typed `annot` uses `jp.mark.TYPE jp.target.single` with `@plist` pointing to the note. The trill and upper mordent use `@startid`. The accent is a child of the note.

| Type and reading | Sign | Count | Sources | Legend | MEI | Interpretation and limits |
|---|---|---:|---|:---:|---|---|
| `吐音` · Tonguing | Filled inverted triangle ▼ | 12 | K25 | ✓ | `annot` | Separated attack. The sign alone does not determine single or double tonguing. |
| `T` · 吐音 · T attack | Letter T | 10 | M75, M78 | — | `annot` | Keep the written syllable distinct from K and the triangle. |
| `叠音` · Dieyin · upper inflection | 又 above digit | 5 | M84, M176 | ✓ | `annot` | Brief finger lift to an upper neighbour. No added note in this record. |
| `打音` · Dayin · finger strike | 扌-like stroke | 5 | M84, M187 | ✓ | `annot` | Brief motion to the second below the marked note. The main note remains the target. |
| `K` · 吐音 · K attack | Letter K | 4 | M75, M78 | — | `annot` | Preserve K even when T and K alternate. |
| `prall` · 上波音 · upper mordent | Short wave above digit | 2 | M176, M187 | — | `mordent form="upper"` | A brief upper-neighbour figure. Placement distinguishes this from the waves in M134. |
| `accent` · 重音 · accent | > | 1 | M187 | ✓ | `artic artic="acc"` | Emphasis on the marked note. |
| `decresc` · 渐弱 · diminuendo | Narrowing hairpin | 1 | M178 | ✓ | `annot` | One note anchors the change. Its internal boundaries remain unspecified. Consider hairpin with verified timing. |
| `f` · 强 · forte | f | 1 | M187 | ✓ | `annot` | Dynamic anchored to the note. A dedicated dynam element is a candidate for a later mapping. |
| `mp` · 中弱 · mezzo piano | mp | 1 | M178 | ✓ | `annot` | The note anchors the dynamic. The end of its effect is unspecified. Consider dynam. |
| `trill` · 颤音 · trill | tr | 1 | M176 | ✓ | `trill` | Alternation above the marked note. Rate and number of alternations remain open. |
| `上历音` · Rising run | Rising stroke | 1 | M79 | ✓ | `annot` | Quick ascending scale leading to the target. Intermediate pitches are unspecified. |
| `上滑音` · Upward slide | Curved upward arrow | 1 | M178 | ✓ | `annot` | The single mark identifies the arrival only. For spans both endpoints are present. A grace note can be the start. |
| `剁音` · Duoyin · accented attack | Short descending arrow | 1 | M83 | ✓ | `annot` | Forceful breath attack with a finger inflection. The small note is recorded separately. |
| `指揉音` · Finger vibrato | Wave above a half-filled circle | 1 | M133 | — | `annot` | Finger motion colours the note. Preserve the method’s own term without inferring a legend subtype. |
| `气震音` · Breath vibrato | Waves in extension positions | 1 | M134 | — | `annot` | The exercise specifies beats 3–4. A note-level link alone omits this timing. See the held-note experiment. |
| `花舌` · Flutter tonguing | Asterisk-like sign | 1 | M178 | ✓ | `annot` | The marked note anchors the effect. No independent end position is encoded. |
| `赠音` · Zengyin · terminal ornament | Hook at end of sustain | 1 | M83 | — | `annot` | The teacher places the hook on the final extension. The archived link selects the sustained note. |

## Spans (23)

Both endpoints use `@startid` and `@endid`. Slide annotations carry `jp.scope.TYPE`. A mapping to `gliss` would require a decision about the musical interpretation of each curve.

| Type and reading | Sign | Count | Sources | Legend | MEI | Interpretation and limits |
|---|---|---:|---|:---:|---|---|
| `slur` · 连奏线 · slur | Arc | 13 | K13, K25, M176, M178 | ✓ | `slur` | Join the indicated notes into a phrase. Preserve both endpoints. |
| `下滑音` · Downward slide | Curved falling arrow | 4 | M81, M135, M178 | ✓ | `annot` | Direction follows the arrowhead. The arch in M135 covers 3–5–3, rising before falling. |
| `tie` · 延音线 · tie | Arc | 3 | K13, M81 | ✓ | `tie` | Continue one pitch across written events. The reading depends on the linked notes. |
| `上滑音` · Upward slide | Curved upward arrow | 3 | M81, M178 | ✓ | `annot` | The single mark identifies the arrival only. For spans both endpoints are present. A grace note can be the start. |

## Grace groups (7)

A `graceGrp` carries `jp.mark.TYPE` and `@attach`. Its member notes have identifiers and can serve as span endpoints.

| Type and reading | Sign | Count | Sources | Legend | MEI | Interpretation and limits |
|---|---|---:|---|:---:|---|---|
| `单倚音` · Single grace note | One small digit | 6 | M79, M81, M83, M178 | ✓ | `graceGrp` | One grace group. The attachment side is recorded without assigning an exact performance duration. |
| `复倚音` · Grace-note group | Several small digits | 1 | M135 | ✓ | `graceGrp` | One group, irrespective of its note count. In M135 a slide also spans the figure. |

## Breath positions (11)

The preceding event is linked through `@startid` for breath and `@plist` for circular breathing. The latter carries `jp.mark.循环换气 jp.gap.after jp.bar.before`.

| Type and reading | Sign | Count | Sources | Legend | MEI | Interpretation and limits |
|---|---|---:|---|:---:|---|---|
| `breath` · 吸气记号 · breath | V-shaped mark | 10 | K13, M78, M81, M83, M84, M178, M187 | ✓ | `breath` | A place to breathe after the linked event. Barline ordering is preserved where specified. |
| `循环换气` · Circular breathing | Circled V | 1 | M145 | ✓ | `annot` | The record places it before the barline. The teacher accepted the meaning but could not see the sign in the review image. |

## The held note in M134

The archived `jp.dash.3` counts the three quarter-note extensions. Their printed forms are a dash and two waves. A comment identifies the last two beats. The original `dur="2"` conflicts with the four-beat reading. The separate `extension/examples/positions.mei` uses `dur="1"` and gives each position an address. These experimental annotations are excluded from the 91 records above.

The counts and source identifiers come from `results/dizi_case/inventory_types.csv`. Compare the corresponding MEI and case files under `encodings/dizi15/` and the vocabulary under `encodings/legend/`.
