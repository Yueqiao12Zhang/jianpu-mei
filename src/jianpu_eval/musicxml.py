"""MusicXML (or a music21 stream) -> core note events.

Used for the source MusicXML of each label and for OMR outputs written as MusicXML. Events are read in
document order from the first part. Onsets are the running sum of durations, as for labels, so a measure
whose durations do not add up shortens the sequence instead of leaving a gap. Grace notes are skipped. A
chord becomes one note with its highest pitch (counted in info["chords"]). Chord symbols are
ignored; unpitched notes are skipped and counted.

`rel` needs the tonic and octave convention the producing system used to write absolute pitches; callers
pass them (each system's convention is read from its code, never from the label).
"""

from fractions import Fraction

from .events import Event, Score, with_onsets


def stream_events(part, elements=None):
    """Events of one part; if `elements` is a list, the music21 element behind each event is appended to it."""
    from music21 import chord, harmony, note
    events, info = [], {"grace_skipped": 0, "chords": 0, "parts": 1, "unpitched_skipped": 0}
    for el in part.recurse().notesAndRests:
        if isinstance(el, harmony.ChordSymbol):  # chord names above the staff, not notes
            continue
        if isinstance(el, note.Unpitched) or (isinstance(el, chord.Chord) and not el.pitches):
            info["unpitched_skipped"] += 1
            continue
        if el.duration.isGrace:
            info["grace_skipped"] += 1
            continue
        if elements is not None:
            elements.append(el)
        ql = Fraction(el.duration.quarterLength).limit_denominator(1024)
        tie = el.tie is not None and el.tie.type in ("start", "continue")
        if isinstance(el, note.Rest):
            events.append(Event("rest", Fraction(0), ql, src="rest"))
        elif isinstance(el, chord.Chord):
            info["chords"] += 1
            p = max(el.pitches, key=lambda p: p.midi)
            events.append(Event("note", Fraction(0), ql, midi=int(round(p.midi)), tie=tie, src=p.nameWithOctave))
        elif isinstance(el, note.Note):
            events.append(Event("note", Fraction(0), ql, midi=int(round(el.pitch.midi)), tie=tie,
                                src=el.pitch.nameWithOctave))
    return with_onsets(events), info


def read_musicxml(path):
    from music21 import converter
    s = converter.parse(str(path), forceSource=True)
    parts = list(s.parts) or [s]
    events, info = stream_events(parts[0])
    info["parts"] = len(parts)
    meters = [f"{ts.numerator}/{ts.denominator}" for ts in parts[0].recurse().getElementsByClass("TimeSignature")]
    return Score(events, None, meters, info)


def set_rel(score, tonic, tonic_midi):
    """Fill rel from midi, given the tonic and the MIDI pitch the system gives an undotted 1."""
    score.tonic = tonic
    for e in score.events:
        if e.kind == "note":
            e.rel = e.midi - tonic_midi
    return score
