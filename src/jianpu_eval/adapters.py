"""Turn each OMR system's raw output into core events (jianpu_eval.events.Score).

Every adapter recovers `rel` (the digit, its octave dots and its alteration) by undoing the system's own
digit -> pitch mapping, read from the system's code. None of them looks at the label: a wrong key, octave or
rhythm in the output stays wrong.

  dolce       123 text -> dolce's own parse123 (scripts/omr_round1/dolce_dump.mjs) -> per-note degree, octave
              dots, printed accidental and duration (48 divisions per crotchet). An accidental holds for that
              digit, in every octave, to the end of the bar, as dolce reads 123 (checked on dolce c15c764), and
              raises or lowers the scale degree. dolce's MusicXML export is not used for pitch: it applies the
              accidental to the letter, so in 1=D a flat 7 becomes C-flat (see omr_audit.md).
              For the diagnostic absolute pitch, undotted 1 lies in B3..A4 (src/score/jppitch.ts).
  renaissance MusicXML from relation-new. Always fifths=0 and digit 1 = C4, digits map to C D E F G A B with
              no accidentals (core/domain/converters/note_processor.py).
  orpheusnet  output/score/output<index>.txt, one "pitch quarterLength" line per note or rest, written by
              Kanade.py: scale.MajorScale(key) from the key in octave 4, so undotted 1 = key letter in octave 4.
"""

import re
from fractions import Fraction

from .events import STEP_PC, Event, Score, with_onsets
from .musicxml import stream_events


def tonic_midi(step, alter, octave):
    return 12 * (octave + 1) + STEP_PC[step] + alter


def dolce_tonic_midi(step, alter):
    return tonic_midi(step, alter, 3 if step == "B" else 4)


def octave4_tonic_midi(step, alter):
    return tonic_midi(step, alter, 4)


def tonic_name(step, alter):
    return step + {1: "#", -1: "b", 0: ""}.get(alter, "?")


def read_musicxml_rel(path, tonic_rule):
    """MusicXML -> Score, with rel computed per note from the key signature in force at that note."""
    from music21 import converter, key
    s = converter.parse(str(path), forceSource=True)
    parts = list(s.parts) or [s]
    events, info = [], {"parts": len(parts), "grace_skipped": 0, "chords": 0, "unpitched_skipped": 0}
    tonics = []
    for part in parts:  # a page split into several songs is read in order
        kept = []
        evs, inf = stream_events(part, kept)
        for k in ("grace_skipped", "chords", "unpitched_skipped"):
            info[k] += inf[k]
        for e, el in zip(evs, kept):
            ks = el.getContextByClass(key.KeySignature)
            tonic = (ks.asKey("major").tonic if ks is not None else None)
            step = tonic.step if tonic is not None else "C"
            alter = int(tonic.accidental.alter) if tonic is not None and tonic.accidental else 0
            name = tonic_name(step, alter)
            if not tonics or tonics[-1] != name:
                tonics.append(name)
            if e.kind == "note":
                e.rel = e.midi - tonic_rule(step, alter)
        events += evs
    info["tonics"] = tonics
    return Score(with_onsets(events), tonics[0] if tonics else None, [], info)


def read_dolce(musicxml_path):
    """dolce via its MusicXML export (kept for comparison; see read_dolce_doc)."""
    return read_musicxml_rel(musicxml_path, dolce_tonic_midi)


def _spelling(sp):
    """dolce key spelling ("bB", "#F", "D") -> "Bb", "F#", "D"."""
    if not sp:
        return "C"
    if sp[0] in "#b":
        return sp[1].upper() + sp[0]
    return sp[0].upper() + sp[1:]


def read_dolce_doc(json_path):
    import json
    from .events import MAJOR, tonic_pc
    d = json.load(open(json_path, encoding="utf-8"))
    alter_of = {"sharp": 1, "flat": -1, "natural": 0, "double-sharp": 2, "double-flat": -2}
    events, info = [], {"songs": len(d["songs"]), "grace_skipped": 0, "chords": 0, "diagnostics": d["diagnostics"]}
    tonics = []
    for song in d["songs"]:
        tonic = _spelling((song.get("key") or {}).get("spelling"))
        for part in song["parts"]:
            for m in part["measures"]:
                if m.get("key") and m["key"].get("spelling"):
                    tonic = _spelling(m["key"]["spelling"])
                if not tonics or tonics[-1] != tonic:
                    tonics.append(tonic)
                state = {}
                for el in m["elements"]:
                    if el["grace"]:
                        info["grace_skipped"] += 1
                        continue
                    dur = Fraction(el["divisions"], 48)
                    if el["rest"] or not el["notes"]:
                        events.append(Event("rest", Fraction(0), dur, src="0"))
                        continue
                    best = None
                    for n in el["notes"]:
                        deg = n["degree"]
                        if not deg or not 1 <= deg["number"] <= 7:
                            continue
                        num = deg["number"]
                        acc = deg.get("accidental") or n.get("accidental")
                        if acc in alter_of:
                            state[num] = alter_of[acc]
                        rel = 12 * deg["octaveShift"] + MAJOR[num - 1] + state.get(num, 0)
                        if best is None or rel > best[0]:
                            best = (rel, n, num)
                    if len(el["notes"]) > 1:
                        info["chords"] += 1
                    if best is None:
                        events.append(Event("rest", Fraction(0), dur, src="?"))
                        continue
                    rel, n, num = best
                    base = dolce_tonic_midi(tonic[0], {"#": 1, "b": -1}.get(tonic[1:], 0))
                    events.append(Event("note", Fraction(0), dur, rel=rel, midi=base + rel,
                                        tie=bool((n.get("tie") or {}).get("start")), src=str(num)))
    info["tonics"] = tonics
    return Score(with_onsets(events), tonics[0] if tonics else None, [], info)


def read_renaissance(musicxml_path):
    return read_musicxml_rel(musicxml_path, octave4_tonic_midi)


def read_orpheus(score_txt, key_name):
    """Kanade's score text. key_name is the key OrpheusNet used (MetaNet's reading, or the fallback we passed)."""
    from music21 import pitch
    tonic = pitch.Pitch(key_name + "4")
    t_midi = int(tonic.midi)
    events = []
    for line in open(score_txt, encoding="utf-8"):
        parts = line.split()
        if len(parts) != 2:
            continue
        name, ql = parts
        dur = Fraction(ql).limit_denominator(1024)
        if name == "rest":
            events.append(Event("rest", Fraction(0), dur, src=line.strip()))
        else:
            m = int(pitch.Pitch(name).midi)
            events.append(Event("note", Fraction(0), dur, rel=m - t_midi, midi=m, src=line.strip()))
    tn = re.sub("-", "b", key_name)
    return Score(with_onsets(events), tn, [], {"key_used": key_name})
