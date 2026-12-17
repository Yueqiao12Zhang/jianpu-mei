# Addressing two waves within one sustained note

Ma (2004), printed p. 124, PDF p. 134, gives a 4/4 teaching exercise. A digit, a dash and two waves fill four beats. Breath vibrato begins on beat 3 and ends at the next downbeat. In the archived record `encodings/dizi15/madi_p0134.mei`, the comment gives this timing in prose. The technique points to the whole note. The token `jp.dash.3` counts extension positions. Only one position contains a literal dash.

## What the six examples test

All examples use a single whole note (`dur="1"`) with degree 5. The second measure is a placeholder for the end of the interval. The full measure corrects the archived two-beat duration for this experiment only. No archived input is changed. The examples are stand-alone MEI 5.1 documents. The experimental types and links are outside the jp-mei/0.3 reader contract.

| File in examples/ | What the technique addresses | Result of the default Verovio export |
|---|---|---|
| [note.mei](examples/note.mei) | One note via `@plist` | Note link retained. The onset remains unspecified. |
| [time.mei](examples/time.mei) | Note plus `tstamp="3"` and `tstamp2="1m+1"` | Both timestamps retained. |
| [regions.mei](examples/regions.mei) | Note and two wave regions via `facs="#z2 #z3"` | Both region links retained. No explicit interval. |
| [combined.mei](examples/combined.mei) | Note, interval and wave regions | Links and timing retained. |
| [zones.mei](examples/zones.mei) | As above, with types and ordinals on three zones linked from the note | All three zone ordinals disappeared. The zone IDs, types, coordinates and ordered references survived. |
| [positions.mei](examples/positions.mei) | Three numbered annotations each link a zone and the note. The vibrato selects `#p2 #p3` | All inspected attributes survived, including ordinals, types, timestamps and links. |

The surface uses approximate pixel coordinates on an 1856 × 3030 page, measured from the upper left. No image is distributed. Position numbers begin after the digit. In this example, positions 1, 2 and 3 begin at beats 2, 3 and 4. The local types `extension dash`, `extension wave` and `breath-vibrato` express an editorial reading. MEI validation does not assign them that meaning.

## Controls

The three controls each vary one attribute in the last example. Both MEI checks accepted [early.mei](examples/early.mei) with onset 2 and [mislinked.mei](examples/mislinked.mei) with targets `#p1 #p2`. The second target list still resolves but includes the dash and omits the last wave. [dangling.mei](examples/dangling.mei) passed Relax NG and produced one Schematron warning for the unresolved `#bad` reference. The fixture-specific comparison catches all three because the intended reading is supplied in advance.

## Reproduction

Follow the installation section of the release README, then run from the release root with assertions enabled.

```sh
.venv/bin/python -B extension/probe.py build/extension
```

Compare `build/extension/results.json` with [the archived results](examples/results.json). The script checks all nine inputs with the pinned [MEI 5.1 schema](https://music-encoding.org/schema/5.1/mei-all.rng) and its embedded Schematron rules. The six positive examples passed without errors or warnings. The script loads only those six in Verovio 6.4.1 (tested build 6.4.1-fbe8f46), then compares selected XML attributes and inspects the SVG groups. The groups for the annotations contained only descriptive elements. The tool did not draw the waves from these annotations.

The exported MEI 6.0-dev files were not schema-validated. The comparison checks named fields, not document equality. It makes no inference about playback, broader software support, or whether the coordinates match an unseen image. A single exercise tests feasibility. It cannot establish coverage across the corpus.
